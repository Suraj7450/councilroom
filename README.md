# Councilroom

Three different perspectives, one thoughtful next step. Councilroom is a browser-only decision-support app built for [Pollinations Quest #23940](https://github.com/pollinations/pollinations/issues/23940).

[![Made with pollinations.ai](https://raw.githubusercontent.com/pollinations/pollinations/main/packages/ui/src/brand/badge-made-with.svg)](https://pollinations.ai/)

## Try it

Open the deployed HTTPS URL (or run `python3 -m http.server 8000` and open `http://localhost:8000`). No build, environment variables, server, or API key setup is needed.

- **Try sample** shows a fixed illustrative example, with no API use.
- **Connect Pollinations** uses [Pollinations Pay](https://github.com/pollinations/pollinations/blob/main/BRING_YOUR_OWN_POLLEN.md), OAuth authorization code + PKCE in the browser. Users approve a default $1 key budget and seven-day expiry, and only one requested model ID. No app key or earnings markup is configured. Generation doesn't require account profile or usage scopes.
- Three distinct role prompts are sent independently using the same disclosed model. A fourth call synthesizes completed perspectives, their differences and one clear next step. A partial failure preserves successes; retry sends only the missing requests.
- Before each generation attempt, we require the current public catalog to explicitly confirm `openai/gpt-5.4-nano` supports chat completions and has `paid_only: false`. No other model or paid-only fallback is available. This makes the full default experience Quest-credit eligible, not necessarily zero-cost; generation draws from each user's authorized Pollinations balance.
- The app never places keys in a URL, local storage, analytics or source code. OAuth state, verifier, draft and scoped user key are held in the current tab's session storage. Disconnect clears this app's session; users can revoke the key in the Pollinations dashboard.
- The app is AI-assisted decision support, not professional advice or independent expert consensus.

## Deployment

Host `index.html` and `favicon.svg` unchanged in any HTTPS static hosting service, e.g. GitHub Pages. Pollinations is the sole application backend. OAuth uses the current page's exact origin and path as its callback; no app key is required. Only create a public repository and submit the app when the owner approves. Include the public website, repository, screenshot and `#23940` in the Pollinations app submission form.

## Verification

Public model catalog: https://gen.pollinations.ai/v1/models (GPT-5.4 Nano, `paid_only: false`, chat completions). No real model generation or real authorization is performed during tests. `tests.py` exercises the browser using intercepted OAuth and generation responses.

For local browser regression checks, install Python Playwright and its browser, then run `python3 tests.py`. An existing standalone Chromium can be specified with `TEST_CHROMIUM=/path/to/chromium`. Tests intercept external requests and fail on unexpected requests. Browser previews are illustrative, not live AI output.
