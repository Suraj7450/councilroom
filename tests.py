"""Browser entrypoint checks. All external requests intercepted; no network credentials."""
import functools, hashlib, base64, json, threading, os
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs, urlencode
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parent
MODEL='openai/gpt-5.4-nano'
FAKE='sk_mock_no_actual_access'
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{server.server_port}/'
checks=0
def check(condition, name):
    global checks
    assert condition,name
    checks+=1
    print('PASS',name,flush=True)
def await_idle(page):
    expect(page.locator('#council')).to_have_attribute('aria-busy','false',timeout=10000)

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('TEST_CHROMIUM'),args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(viewport={'width':1440,'height':1020})
    page=context.new_page()
    calls=[]; held=[]; policy={'paid_only':False,'fail':None,'slow':False}
    auth={}
    errors=[];unexpected=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    def external(route):
        req=route.request
        url=urlsplit(req.url)
        if url.hostname=='127.0.0.1':
            route.continue_();return
        if req.method=='OPTIONS':
            route.fulfill(status=204,headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Methods':'POST,GET,OPTIONS','Access-Control-Allow-Headers':'Authorization,Content-Type'});return
        if url.hostname=='enter.pollinations.ai' and url.path=='/authorize':
            auth.update({k:v[0] for k,v in parse_qs(url.query).items()})
            route.fulfill(status=200,content_type='text/html',body='<h1>Mock Pollinations authorization</h1>');return
        if url.hostname=='enter.pollinations.ai' and url.path=='/api/oauth/token':
            params={k:v[0] for k,v in parse_qs(req.post_data).items()}
            auth['token_request']=params
            # Verify PKCE challenge and redirect before returning synthetic key.
            derived=base64.urlsafe_b64encode(hashlib.sha256(params['code_verifier'].encode()).digest()).decode().rstrip('=')
            assert derived==auth['code_challenge']
            assert params['redirect_uri']==URL and params['grant_type']=='authorization_code'
            route.fulfill(status=200,json={'access_token':FAKE,'expires_in':86400},headers={'Access-Control-Allow-Origin':'*'});return
        if url.hostname=='gen.pollinations.ai' and url.path=='/v1/models':
            calls.append(('catalog',None))
            route.fulfill(status=200,json={'data':[{'id':MODEL,'paid_only':policy['paid_only'],'supported_endpoints':['/v1/chat/completions']}]},headers={'Access-Control-Allow-Origin':'*'});return
        if url.hostname=='gen.pollinations.ai' and url.path=='/v1/chat/completions':
            body=req.post_data_json
            assert body['model']==MODEL and body['stream'] is False
            assert req.headers['authorization']=='Bearer '+FAKE
            sys=body['messages'][0]['content']
            role=next((v for v in ('Strategist','Humanist','Skeptic') if 'You are The '+v in sys),'summary')
            calls.append((role,body))
            if policy['slow']:
                held.append(route)
                return  # Keep mocked request pending until browser aborts.
            if policy['fail']==role:
                route.fulfill(status=503,json={'error':'mock failure'},headers={'Access-Control-Allow-Origin':'*'});return
            if role=='summary':
                data=json.loads(body['messages'][1]['content'])
                assert len(data['perspectives'])==3
                assert all('mock' in x['answer'] for x in data['perspectives'])
            route.fulfill(status=200,json={'choices':[{'message':{'content':f'{role} mock response: Test a small alternative and evaluate the tradeoffs.'}}]},headers={'Access-Control-Allow-Origin':'*'});return
        unexpected.append(req.url);route.abort()
    context.route('**/*',external)
    page.goto(URL)
    expect(page.locator('#summary')).to_contain_text('All three voices')
    check(not calls,'sample first paint uses zero API calls')
    check(page.evaluate('document.documentElement.scrollWidth <= innerWidth'),'desktop no horizontal overflow')
    page.screenshot(path=str(ROOT/'councilroom-desktop.png'),full_page=True)
    page.get_by_role('button',name='Career change').click()
    expect(page.locator('#question')).to_have_value('Should I change careers or grow in my current role?')
    check(not calls,'starter question inserts without API call')
    page.locator('#run').click()
    expect(page.locator('#notice')).to_contain_text('Connect Pollinations first')
    check(not calls,'signed out is blocked before catalog or generation')
    page.locator('#auth').click()
    expect(page.get_by_role('heading',name='Mock Pollinations authorization')).to_be_visible()
    check(auth.get('models')==MODEL and auth.get('response_type')=='code' and auth.get('code_challenge_method')=='S256' and auth.get('budget')=='1' and auth.get('expiry')=='7' and 'client_id' not in auth,'OAuth authorization restricts model, budget, expiry and PKCE')
    page.goto(URL+'?'+urlencode({'code':'mock_code','state':auth['state']}))
    expect(page.locator('#auth')).to_have_text('Disconnect')
    check(page.url==URL and 'token_request' in auth,'validated callback exchanges code and removes URL parameters')
    check(page.locator('#question').input_value()=='Should I change careers or grow in my current role?','draft preserved across callback')
    page.locator('#run').click()
    expect(page.locator('#summary')).to_contain_text('summary mock response',timeout=10000)
    await_idle(page)
    check([x[0] for x in calls].count('catalog')==1 and len(calls)==5,'one catalog + three independent role requests + one synthesis')
    check(all(page.locator('#voice'+str(i)).inner_text().startswith(v) for i,v in enumerate(('Strategist','Humanist','Skeptic'))),'all three perspectives rendered')
    check(len({x[1]['messages'][0]['content'] for x in calls if x[0] in ('Strategist','Humanist','Skeptic')})==3,'role instructions differ')
    page.screenshot(path=str(ROOT/'councilroom-live-mock.png'),full_page=True)
    calls.clear();policy['fail']='Skeptic'
    page.locator('#question').fill('How do I improve my study schedule?')
    page.locator('#run').click();await_idle(page)
    expect(page.locator('#voice2')).to_contain_text('HTTP 503')
    check([x[0] for x in calls].count('summary')==0 and len(calls)==4,'partial failure skips synthesis, completed voices preserved')
    policy['fail']=None;calls.clear();page.locator('#run').click()
    expect(page.locator('#summary')).to_contain_text('summary mock response',timeout=10000);await_idle(page)
    check([x[0] for x in calls]==['catalog','Skeptic','summary'],'retry sends only missing perspective plus summary')
    calls.clear();policy['paid_only']=True;page.locator('#question').fill('What is a reliable way to build a skill?')
    page.locator('#run').click();await_idle(page)
    expect(page.locator('#notice')).to_contain_text('no longer verified Quest-eligible')
    check([x[0] for x in calls]==['catalog'],'paid-only catalog change blocks every generation request')
    policy['paid_only']=False;calls.clear()
    policy['fail']='summary'
    page.locator('#question').fill('How should I choose a new hobby?')
    page.locator('#run').click();await_idle(page)
    expect(page.locator('#summary')).to_contain_text('HTTP 503')
    check(len(calls)==5,'synthesis error retains all three successful perspectives')
    policy['fail']=None;calls.clear();page.locator('#run').click()
    expect(page.locator('#summary')).to_contain_text('summary mock response',timeout=10000);await_idle(page)
    check([x[0] for x in calls]==['catalog','summary'],'synthesis retry does not repeat the voices')
    page.set_viewport_size({'width':390,'height':844})
    calls.clear();policy['slow']=True
    page.locator('#question').fill('How should I plan the upcoming month?')
    page.locator('#run').click()
    expect(page.locator('#voice0')).to_contain_text('Considering the question')
    check(page.evaluate('document.documentElement.scrollWidth <= innerWidth'),'mobile busy state no horizontal overflow')
    page.locator('#cancel').click();await_idle(page)
    expect(page.locator('#summary')).to_contain_text('Stopped.')
    check(not any(x[0]=='summary' for x in calls),'stop cancels pending requests and never starts synthesis')
    policy['slow']=False
    for pending_route in held:
        try: pending_route.abort()
        except Exception: pass
    held.clear()
    page.locator('#auth').click();expect(page.locator('#auth')).to_have_text('Connect Pollinations')
    check(page.evaluate("sessionStorage.getItem('councilroom.v1.token')") is None,'disconnect clears tab key')
    page.set_viewport_size({'width':390,'height':844});page.locator('#demo').click()
    expect(page.locator('#mode')).to_have_text('Sample · no credits used')
    check(page.evaluate('document.documentElement.scrollWidth <= innerWidth'),'mobile no horizontal overflow')
    check(page.evaluate("getComputedStyle(document.querySelector('.grid')).gridTemplateColumns.split(' ').length===1"),'mobile stacks all voices')
    page.screenshot(path=str(ROOT/'councilroom-mobile.png'),full_page=True)
    # New auth flow, wrong callback state: never exchange.
    auth.clear();page.locator('#auth').click();expect(page.get_by_role('heading',name='Mock Pollinations authorization')).to_be_visible()
    page.goto(URL+'?'+urlencode({'code':'mock_code','state':'wrong'}))
    expect(page.locator('#notice')).to_contain_text('state expired or did not match')
    check('token_request' not in auth,'wrong state rejects callback without token exchange')
    check(not unexpected and not errors,'no unexpected external requests or JS errors')
    browser.close()
server.shutdown()
print(f'{checks} browser checks passed')
