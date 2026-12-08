# Testing Browser Security

## Objectives

Browser security testing is the process of verifying the trust boundaries that a browser enforces between web pages, origins, cookies, storage, embedded resources, and server-side applications. This exercise combines multiple mechanisms into an end-to-end testing pass, from preparing the environment, building a threat model, verifying browser behavior, to collecting evidence and evaluating results.

A web application can use HTTPS and still suffer browser-layer security flaws: unsafe JavaScript writing data into the DOM, CORS permitting unknown origins to read credentialed responses, cookies sent in unintended requests, admin pages embedded in iframes, Service Workers storing personal data, or caches serving responses across sessions. Therefore, you must verify how these mechanisms work together across a single user journey.

After this lesson, you will be able to:

- Define the scope and test matrix for browser security testing of a web application.
- Test origins, Same-Origin Policy (SOP), CORS, cookies, and CSRF across authentication flows.
- Detect DOM XSS by tracing source, transformation, and sink; verify CSP and Trusted Types.
- Test clickjacking, security headers, storage, HTTP cache, and Service Workers.
- Automate appropriate test cases using Playwright or equivalent tools.
- Collect reproducible evidence, classify findings, and propose remediation measures.

## 1. Scope and Testing Model

### 1.1. Layers to Test

| Layer | Core Question | Related Mechanisms |
|---|---|---|
| Origin and resources | Can the page read data from another origin unexpectedly? | SOP, CORS, iframe, postMessage |
| Session and requests | In what contexts are cookies/credentials sent? Are state-changing requests protected? | Secure, HttpOnly, SameSite, CSRF token, Origin validation |
| DOM and scripts | Does untrusted data reach dangerous sinks? | Output encoding, CSP, Trusted Types |
| UI and frames | Can sensitive pages be embedded and manipulated via overlays? | frame-ancestors, X-Frame-Options |
| Storage and cache | Does data persist after logout, account switching, or privilege revocation? | localStorage, sessionStorage, IndexedDB, Cache API, HTTP cache, bfcache |
| Resources and connections | Does the browser load resources, open connections, or send referrers unexpectedly? | CSP, Referrer-Policy, CORP, COOP, COEP, Permissions-Policy |
| Observability and operations | Are policy errors and post-release regressions detected? | CSP Reporting, browser telemetry, DevTools, server logs |

### 1.2. Sample Environment Model

Use three mock origins in staging:

- Main application: `https://app.example.test`
- API: `https://api.example.test`
- Untrusted origin for testing: `https://attacker.example.test`

You can add an approved partner origin to test CORS allowlists. These domains are examples; replace them with hostnames from your lab environment.

Flow model:

~~~mermaid
flowchart LR
  U[User] --> A[Browser: app.example.test]
  A -->|Cookie / API request| API[api.example.test]
  A -->|Load scripts, images, frames| R[Static resources]
  X[attacker.example.test] -->|Cross-origin request / iframe| A
  X -->|Request with browser credentials, if allowed| API
  A -->|CSP reports / telemetry| T[Telemetry collector]
  API --> L[Auth and access logs]
  R --> C[CDN / shared cache]
~~~

In this model, the browser enforces SOP, CORS, CSP, cookie policies, and framing policies. The API must still authenticate and authorize independently; access control decisions must never be delegated to client-side JavaScript.

### 1.3. Preparing Test Data

Create two mock accounts A and B with distinct identifying data, e.g., display names TEST-A and TEST-B. Prepare:

- A profile page with an API to read data.
- A state-changing action such as updating display name.
- A search field or note field reflecting user-supplied input.
- A sensitive page such as admin or payment confirmation to test framing.
- A cacheable public static asset.
- A test telemetry endpoint.

Never use real accounts, customer data, production session cookies, or payloads affecting anything outside the permitted environment. Use separate browser profiles to isolate sessions; also run a switch from A to B in the same profile to detect leftover data.

## 2. Preparing Tools and Evidence

### 2.1. DevTools

In Chrome or Edge:

1. Open DevTools before starting the test run.
2. In Network, enable Preserve log to keep requests across navigations.
3. Inspect document, fetch/XHR, OPTIONS, script, and frame requests along with response headers.
4. In Application, check Cookies, Local Storage, Session Storage, IndexedDB, Cache Storage, and Service Workers.
5. In Console, record CSP, CORS, Trusted Types, and JavaScript errors.
6. Use the Security tab to check connection state and certificates when needed.

Use the Disable cache option only during separate comparison runs. When testing whether caching occurs, keep Disable cache unchecked and record the test conditions. Never share raw HAR exports if they contain cookies, Authorization headers, query strings, or sensitive response bodies.

### 2.2. Command-Line Tools

`curl` helps observe response headers and test server responses:

~~~bash
curl -sS -D - -o /dev/null https://app.example.test/
curl -sS -D - -o /dev/null https://api.example.test/api/profile
~~~

`curl` does not enforce SOP, CORS, cookie policies, or CSP. It cannot replace testing on a real browser. When using curl to probe CORS, conclude only which headers the server returns:

~~~bash
curl -i \
  -H 'Origin: https://attacker.example.test' \
  https://api.example.test/api/profile
~~~

### 2.3. Recording Rules

Every piece of evidence must include:

- Test case ID and UTC timestamp.
- Browser family, version, operating system, and relevant privacy settings.
- Source origin, destination URL with sensitive data stripped, and login state.
- Request method, status, relevant headers, and response source.
- Expected result, actual result, and reproduction steps.
- Screenshots or logs with cookies, tokens, and personal data redacted.
- Confidence level and observation limitations.

Never use a single Console screenshot alone to conclude a flaw is exploitable. Combine request/response traces, browser state, and business outcome.

## 3. Testing Origin, SOP, and CORS

### 3.1. Verifying Origin Boundaries

An origin is formed by scheme, hostname, and port. URLs differing in scheme or port are different origins, even with the same hostname. Two subdomains are also two distinct origins.

Steps:

1. Open the app at the primary origin.
2. Issue requests to the same-origin API and a cross-origin API.
3. Attempt to read a cross-origin resource without CORS permission.
4. Send a request to an API with a CORS allowlist.
5. Observe Network and Console to determine whether requests were sent and whether responses were exposed to JavaScript.

Expected result: the page can read cross-origin responses only when the server permits it via CORS. Never infer that the browser did not send a request merely because the Console shows a CORS error; simple requests may have already reached the server.

### 3.2. CORS Matrix

| Case | Expected Result |
|---|---|
| Allowlisted primary origin | JavaScript reads response per API contract |
| Approved partner origin | Permitted on exact required routes and methods |
| Untrusted origin | No response headers permitting reading |
| Lookalike origin via suffix, wrong scheme, or port | Rejected |
| Null origin | Rejected unless an approved special use case exists |
| Request with `credentials: "include"` | ACAO is specific origin; ACAC is true if credentials are truly needed |
| Request requiring preflight | OPTIONS allows only required origin, methods, and headers |
| State-changing simple request | Server-side CSRF protection still rejects invalid requests |

For responses varying dynamically by Origin, verify `Vary: Origin`. For personal responses, apply an appropriate cache policy, typically `private` or `no-store`; `Vary: Origin` does not isolate data between two users on the same origin.

### 3.3. Testing Preflight and Actual Requests

Use a test request requiring method `PATCH` and header `X-CSRF-Token`. Observe:

1. Does the browser send `OPTIONS`?
2. Does `Access-Control-Allow-Origin` match the exact origin?
3. Does `Access-Control-Allow-Methods` include `PATCH`?
4. Does `Access-Control-Allow-Headers` list the required headers?
5. When preflight is rejected, does the browser stop before sending `PATCH`?
6. When preflight succeeds, is the actual request authenticated and authorized?

Preflight does not send the actual request's credentials. The server must never treat a successful `OPTIONS` response as user authentication. Browsers may cache preflight results per `Access-Control-Max-Age`; when testing policy changes, use a fresh browser profile or wait for cache expiration.

### 3.4. postMessage and Iframes

If the application exchanges data with iframes or popups:

- Verify `event.origin` before processing messages.
- Verify `event.source` when confirming the expected window/iframe.
- Use exact origin lists; never use substring matching.
- Avoid sending tokens, personal data, or sensitive commands in messages unless required.
- Use a specific `targetOrigin` when dispatching messages; avoid wildcards for sensitive data.
- Validate message types and schemas before taking action.

Example of safer message handling:

~~~javascript
const trustedOrigin = "https://app.example.test";

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== window.parent) return;

  const data = event.data;
  if (!data || data.type !== "resize" || typeof data.height !== "number" || !Number.isFinite(data.height)) {
    return;
  }

  const height = Math.max(100, Math.min(data.height, 1200));
  document.documentElement.style.setProperty("--frame-height", height + "px");
});
~~~

This example runs inside a child iframe and accepts messages only from the parent. For popups, verify `window.opener` or the corresponding source. This snippet illustrates checking a single simple message; for real messages, implement full schema validation, rate limiting, and authorization checks before performing impactful actions.

## 4. Testing Cookies, Sessions, and CSRF

### 4.1. Inspecting Cookie Attributes

In DevTools Application → Cookies, check the session cookie:

| Attribute | Expected Result |
|---|---|
| Secure | Session cookie sent only over HTTPS |
| HttpOnly | JavaScript cannot directly read the session cookie |
| SameSite | Strict, Lax, or None chosen per product flows; None requires Secure |
| Domain | Prefer host-only cookies when subdomain sharing is unnecessary |
| Path | Limit to needed scope; do not treat Path as a strong security boundary |
| Expires/Max-Age | Appropriate lifetime; session rotation and revocation still enforced server-side |
| Prefix | Consider `__Host-` for host-only cookies: Secure, Path=/, and no Domain |

`HttpOnly` reduces direct cookie reading by JavaScript but does not stop XSS from making requests inside the user's session. `SameSite` reduces some cross-site cookie requests, yet does not replace CSRF tokens or server-side checks. Two same-site subdomains can still be different origins.

### 4.2. Testing Session Lifecycle

Using test account A:

1. Log in and record cookie attributes without saving the cookie value.
2. Open the profile page and call a protected API.
3. Log out.
4. Try calling the API again with the old session in the same browser context.
5. Log in again and verify the session ID rotates per design.
6. Revoke the session server-side and retry with the old credential.
7. Repeat with account B in the same browser profile.

Expected result: the API rejects expired or revoked credentials; logout invalidates the server-side session as designed; A's data never appears in B's session.

### 4.3. Testing CSRF

Choose a harmless state-changing operation, such as updating a test account's display name.

Execute these cases:

- Valid request with a proper CSRF token.
- Request missing the token.
- Request with an incorrect token or a token from another session.
- Request with an invalid `Origin`.
- Simple form POST request from another origin.
- GET request to read-only endpoints; confirm GET never alters state.

Expected result: only valid requests are accepted. The server must check session-bound tokens and business authorization. `Origin`/`Referer` validation and `SameSite` are supplementary layers. CORS does not block all cross-origin requests, especially simple requests.

Never perform tests changing passwords, making payments, deleting data, or affecting production. Use restorable fixtures.

## 5. Testing XSS, CSP, and Trusted Types

### 5.1. Source-to-Sink Tracing

For every input field that is rendered back, identify:

- **Source:** query string, fragment, form input, postMessage, API response, storage, or URL data.
- **Transformation:** decoding, parsing, template rendering, sanitization, formatting, or string concatenation.
- **Sink:** `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `setTimeout` with strings, or script/style creation APIs.

Check each context: HTML text, HTML attribute, URL, JavaScript, CSS, and DOM. Encoding rules depend on context; HTML encoding does not automatically protect JavaScript, URL, or CSS sinks.

Prefer safe DOM APIs like `textContent`, `createElement`, and `setAttribute` for attributes confirmed to be non-executing; for URLs, styles, or behavior-triggering attributes, validate values against separate allowlists. When rendering rich text, use a maintained sanitizer configured with allowlists and test malicious input cases.

### 5.2. Safe DOM XSS Testing

On the lab page, input harmless marker strings to determine whether data renders as text or HTML. You can use a test payload with a page-confined side effect such as:

~~~html
<img src=x onerror="document.documentElement.dataset.xssTest='triggered'">
~~~

Use only in authorized local/staging fixtures. Never use payloads that exfiltrate data, read cookies, hijack sessions, or run commands. Observe:

1. Does the string appear as text or create an element?
2. Does the event handler execute?
3. Which DOM sink receives the data?
4. Does the sanitizer strip dangerous attributes and URLs?
5. Do results vary across routes or browsers?

Pass criterion: untrusted data is displayed as text or passed through a sanitizer with an explicit policy; no unintended scripts/event handlers execute.

### 5.3. Testing CSP

Inspect actual headers across routes and document responses. A starting policy may include:

~~~http
Reporting-Endpoints: csp="https://telemetry.example.test/reports/csp"
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; report-to csp; report-uri https://telemetry.example.test/reports/csp
~~~

This is a structural example and must be tailored to real resources. Nonces must be generated randomly per HTML response, never reused across responses, and matched exactly to allowed scripts. If using a CDN to cache HTML, ensure header and HTML nonces remain synchronized.

Inspect the directives:

| Directive | What to Verify |
|---|---|
| default-src | Fallback does not inadvertently open broad sources |
| script-src / script-src-elem | Permits only legitimate scripts; avoid unsafe-inline and unsafe-eval without justification |
| object-src | Usually set to none |
| base-uri | Prevents unintended changes to base URL |
| frame-ancestors | Restricts which origins may embed the page |
| form-action | Restricts where forms may be submitted |
| connect-src | Restricts fetch, XHR, WebSocket, and EventSource |
| img-src / style-src / font-src | Permits only necessary sources |
| upgrade-insecure-requests | Consider when app can transition all HTTP resources to HTTPS |

Workflow:

1. Deploy `Content-Security-Policy-Report-Only` in staging.
2. Exercise core flows, collect violations, and triage false positives.
3. Fix legitimate resource sources or code relying on legacy behavior.
4. Switch to enforce and verify scripts outside the policy are blocked.
5. Test routes, error pages, login pages, iframes, and CDN resources.
6. Monitor CSP reports by route and release version.

Report-Only only reports; it does not block behaviors. `report-uri` is a legacy mechanism that can be kept for compatibility with browsers lacking Reporting API support; the endpoint must handle each mechanism's report format properly. CSP reports can be missing or spoofed, so never use a single report as proof of successful exploitation.

### 5.4. Testing Trusted Types

If the application supports it and has DOM sinks requiring protection, test a policy:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app
~~~

Check sinks like `innerHTML` and script creation APIs. When enforcement is active, assigning plain strings to protected sinks must be rejected in supporting browsers.

Trusted Types does not sanitize data automatically. A policy creating `TrustedHTML` must invoke an evaluated sanitizer and must not blindly convert arbitrary strings into trusted values. Test:

- Valid flows use approved policies.
- Untrusted flows cannot create arbitrary policies.
- Policies have no pass-through bypass returning raw strings.
- Browsers without Trusted Types support still enforce proper output encoding and sanitizers.

## 6. Testing Clickjacking and Framing

### 6.1. Inspecting Anti-Framing Headers

On sensitive pages, check:

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

If the product requires embedding a page from a specific origin, use `frame-ancestors` with an exact list. `X-Frame-Options` is an older mechanism; CSP `frame-ancestors` is the modern choice. `frame-ancestors` must be delivered via response headers and has no effect inside meta tags.

### 6.2. Testing with an Iframe

From an untrusted test origin, create a page containing an iframe pointing to a sensitive route. Observe:

- Does the page load inside the frame?
- Do Console/Network report `frame-ancestors` or `X-Frame-Options` violations?
- Are headers consistent across different routes?
- Are login pages, error pages, and redirect pages protected?
- Are any legitimate integration flows blocked unexpectedly?

Pass criterion: routes cannot be embedded from origins outside the list. Where embedding is permitted, specify allowed origins clearly and test sensitive operations inside the frame.

Do not test only the homepage. Attackers can target sub-routes, confirmation pages, or UI endpoints with state-changing impact.

## 7. Testing Storage, HTTP Cache, and Service Workers

### 7.1. Auditing Browser Storage

In DevTools Application, check:

| Storage | Risk |
|---|---|
| localStorage | Data persists long-term and is readable by same-origin JavaScript |
| sessionStorage | Data persists per tab/session; still readable by same-origin scripts |
| IndexedDB | Can hold large datasets, API copies, or personal info |
| Cache Storage | Service Workers can explicitly store responses |
| Cookies | Automatically sent per domain/path/SameSite and protective attributes |

Avoid storing long-lived access tokens or high-value secrets anywhere same-origin JavaScript can read them when architecture permits. On logout or account switch, explicitly define which data must be cleared, which may remain, and what re-authentication conditions apply before reuse.

### 7.2. Testing HTTP Cache

For personal responses, check appropriate `Cache-Control`, typically `private, no-store`. For versioned public content, long `max-age` with hashed filenames can be used.

Steps:

1. Log in as A, load the profile page, and record the response source.
2. Log out A, log in as B in the same browser profile.
3. Re-open the profile URL, press Back, and try reloading.
4. Inspect displayed data, Network source, `Age`, `ETag`, and `Cache-Control`.
5. Repeat in a clean browser profile.

Pass criterion: A's data is never shown to B or logged-out sessions. Test `bfcache` separately because it restores a document snapshot and is distinct from the HTTP cache. When a page is restored, the app must re-verify session/permission state before permitting sensitive actions.

### 7.3. Testing Cache API and Service Workers

In Application → Service Workers and Cache Storage:

- Identify which worker controls the page and the worker's scope.
- Check the script URL, version, and update flow.
- List requests stored in Cache Storage.
- Determine whether private APIs or credentialed responses are stored.
- Verify data is cleared or refreshed after logout, account switches, and privilege revocation.
- Test whether offline flows return stale data without checking session state.

The Cache API does not apply `Cache-Control` automatically the way HTTP caches do; Service Worker code must manage cache entries itself. Never store private responses in caches shared across accounts. When caching static assets, tightly scope paths and public content types.

You can list cache entries in the same-origin Console:

~~~javascript
async function inspectCacheStorage() {
  const names = await caches.keys();
  const entries = [];

  for (const name of names) {
    const cache = await caches.open(name);
    const requests = await cache.keys();

    for (const request of requests) {
      entries.push({
        cacheName: name,
        method: request.method,
        url: new URL(request.url).pathname,
      });
    }
  }

  console.table(entries);
}

inspectCacheStorage();
~~~

The example prints only pathnames to avoid printing query strings that might contain identifiers. Never copy cache listings containing sensitive URLs into broadly shared reports.

## 8. Testing Security Headers and Isolation

Inspect headers on HTML responses and relevant APIs. Not every header needs the same value on every route.

| Header | Purpose | Check |
|---|---|---|
| Strict-Transport-Security | Forces browser to use HTTPS after receiving policy | Enable only over HTTPS; consider includeSubDomains/preload after verifying all subdomains |
| X-Content-Type-Options: nosniff | Prevents MIME sniffing in applicable contexts | Verify accurate Content-Type for scripts/styles |
| Referrer-Policy | Restricts referrer information sent elsewhere | Choose suitable policy, often considering strict-origin-when-cross-origin |
| Permissions-Policy | Restricts browser features like camera, microphone, geolocation | Enable only features needed per route |
| Cross-Origin-Opener-Policy | Isolates browsing context groups where appropriate | Test popups, OAuth, and payment integrations |
| Cross-Origin-Resource-Policy | Restricts how other origins load resources | Verify valid embedded images, fonts, and assets |
| Cross-Origin-Embedder-Policy | Requires resource embedding conditions for cross-origin isolation | Test all dependent resources and APIs before enabling |
| X-Frame-Options | Legacy compatibility mechanism restricting framing | Pair with matching frame-ancestors policy |

Never roll out COEP, COOP, or HSTS preload across the board without testing impacts on OAuth popups, payments, CDN assets, subdomains, and embedded apps. The goal is choosing architecture-fit policies and verifying actual behavior.

## 9. Automating Browser Security Testing

### 9.1. Automation Principles

Automate stable, reproducible behaviors:

- Security headers per route.
- CORS allowlists and preflight.
- Cookie attributes.
- CSRF rejections.
- Framing policies.
- Logout and account switching flows.
- CSP violations in test fixtures.
- Cache isolation between two users.

Some behaviors depend on browser version, privacy settings, extensions, or third-party cookie policies. For those cases, maintain a browser matrix and supplementary manual testing.

### 9.2. Playwright Example Checking Headers

Illustrative test snippet; adjust routes and headers to your actual policy:

~~~javascript
import { test, expect } from "@playwright/test";

test("sensitive page has browser security headers", async ({ request }) => {
  const response = await request.get("https://app.example.test/account");
  expect(response.ok()).toBeTruthy();

  const headers = response.headers();

  expect(headers["content-security-policy"]).toBeTruthy();
  expect(headers["x-content-type-options"]).toBe("nosniff");
  expect(headers["referrer-policy"]).toBeTruthy();
  expect(headers["strict-transport-security"]).toBeTruthy();
});
~~~

Playwright's `request` API does not fully simulate browser enforcement of CSP, CORS, SameSite cookies, or bfcache. Use a browser page/context for cases depending on browser policies.

### 9.3. Example Testing Account Isolation

~~~javascript
import { test, expect } from "@playwright/test";

test("account data is isolated after switching users", async ({ browser }) => {
  const context = await browser.newContext();
  const page = await context.newPage();

  await page.goto("https://app.example.test/test-login?user=A");
  await page.goto("https://app.example.test/account/profile");
  await expect(page.getByTestId("display-name")).toHaveText("TEST-A");

  await page.getByRole("button", { name: "Sign out" }).click();
  await page.goto("https://app.example.test/test-login?user=B");
  await page.goto("https://app.example.test/account/profile");

  await expect(page.getByTestId("display-name")).toHaveText("TEST-B");
  await expect(page.getByText("TEST-A")).toHaveCount(0);

  await context.close();
});
~~~

The login route in the example is solely for staging fixtures. Tests should also verify server state and API responses, not only text visible in the DOM. You can add assertions for post-logout requests and responses using stale sessions.

### 9.4. Example Testing Framing

~~~javascript
import { test, expect } from "@playwright/test";

test("sensitive page declares a framing restriction", async ({ request }) => {
  const response = await request.get("https://app.example.test/admin");
  expect(response.ok()).toBeTruthy();

  const csp = response.headers()["content-security-policy"] || "";
  expect(csp).toContain("frame-ancestors 'none'");
});
~~~

This test verifies that the header is emitted. Add a real browser test from an untrusted origin attempting to embed the route and confirming sensitive content cannot render in the frame; Playwright's `request` API does not enforce framing policies.

### 9.5. Example Testing CORS in a Browser Context

~~~javascript
import { test, expect } from "@playwright/test";

test("untrusted origin cannot read private API response", async ({ browser }) => {
  const context = await browser.newContext();
  const page = await context.newPage();

  // This login route exists only in staging fixtures and sets a test session cookie.
  await page.goto("https://api.example.test/test-login?user=A");
  await page.goto("https://attacker.example.test/");

  const result = await page.evaluate(async () => {
    try {
      const response = await fetch("https://api.example.test/api/profile", {
        credentials: "include",
      });
      await response.text();
      return "readable";
    } catch {
      return "blocked";
    }
  });

  expect(result).toBe("blocked");
  await context.close();
});
~~~

This test is meaningful only if the fixture actually establishes the needed session and the request runs in a browser with defined cookie settings. A positive case from a valid origin is also needed to prove the endpoint works. Do not treat a `blocked` result as proof the API never received the request; inspect access logs to determine whether the request reached the server.

## 10. Consolidated Test Matrix

| ID | Group | Test Case | Pass Criterion |
|---|---|---|---|
| BS-01 | Origin/SOP | Read resource from another origin without CORS | JavaScript cannot read response |
| BS-02 | CORS | Untrusted origin calls API with credentials | Cannot read private data |
| BS-03 | CORS | Preflight with disallowed method/header | Browser does not send actual request |
| BS-04 | Cookie | Check Secure, HttpOnly, SameSite, and Domain | Attributes match session model |
| BS-05 | Session | Replay credentials after logout/revoke | API rejects |
| BS-06 | CSRF | State-changing request missing token | Server rejects |
| BS-07 | XSS | Untrusted data reaches DOM sink | No unintended script execution |
| BS-08 | CSP | Attempt script outside policy under enforce | Browser blocks and logs violation |
| BS-09 | Trusted Types | Assign plain string to protected sink | Supporting browsers reject operation |
| BS-10 | Clickjacking | Embed sensitive page from unknown origin | Page does not render inside frame |
| BS-11 | Storage | Log out then switch accounts | No private data from previous user remains |
| BS-12 | Cache | Same URL across two accounts | No cross-user response delivery |
| BS-13 | Service Worker | Inspect Cache Storage and offline | Does not store/reuse personal data outside policy |
| BS-14 | Headers | Inspect CSP, HSTS, nosniff, Referrer-Policy | Appropriate headers on protected routes |
| BS-15 | Telemetry | Trigger CSP violation in fixture | Collector receives data-minimized event |
| BS-16 | Browser matrix | Run core flows across target browsers | No unexpected security discrepancies |

The status of each case should be PASS, FAIL, BLOCKED, or NOT APPLICABLE. BLOCKED must record unmet prerequisites; NOT APPLICABLE requires justification and confirmation.

## 11. Classifying Findings and Prioritizing Remediation

Assess severity based on impact, exploitability, prerequisites, data scope, and existing mitigating layers.

| Level | Example |
|---|---|
| Critical | Untrusted origin reads credentialed sensitive data broadly; XSS executes in admin origin enabling privileged actions |
| High | CSRF executes high-impact operations; session cookie leaked or stale session remains usable; clickjacking performs unconfirmed financial actions |
| Medium | CSP lacks critical directives without a demonstrated exploit path; cache or storage retains personal data under limited conditions |
| Low | Missing header on low-sensitivity route, referrer info exceeds need, or inconsistent policy without creating significant access paths |

Never assign severity from bug titles alone. For example, missing HSTS on a subdomain holding no data has different impact than missing HSTS on an authentication origin. Record evidence, exploitation prerequisites, and constraints.

## 12. Reporting Results

Each finding should follow this structure:

- **Finding ID and title:** concise, describing the behavior.
- **Severity:** rating and rationale.
- **Affected route/origin:** confirmed scope.
- **Preconditions:** login state, browser, cookies, and network conditions.
- **Steps to reproduce:** reproduction steps in staging with mock data.
- **Expected vs actual:** expected and observed behavior.
- **Evidence:** response/request headers, redacted screenshots, logs, and test outputs.
- **Impact:** data or operations potentially affected.
- **Root cause:** code, configuration, process, or missing control.
- **Remediation:** specific changes and owner.
- **Retest criteria:** verification criteria after the fix.

Example finding:

| Field | Content |
|---|---|
| ID | BS-02 |
| Title | Profile API reflects untrusted origin with credentials enabled |
| Severity | High if personal data is readable under a valid session; confirm scope |
| Evidence | Browser context from test origin read fixture response; API returned ACAO matching origin and ACAC true |
| Root cause | Middleware does not use an allowlist |
| Remediation | Allowlist by scheme/host/port, restrict routes/methods/headers, and add Vary when response varies by Origin |
| Retest | Valid origin can read; invalid origin cannot read; state-changing requests still pass CSRF protection |

Never include tokens, cookies, personal data, or full payloads in broadly accessible descriptions.

## 13. End-to-End Practical Workflow

Follow this sequence:

1. **Scope:** select routes, origins, mock accounts, and target browsers.
2. **Baseline:** capture response headers, cookie attributes, storage, and Service Worker state.
3. **Origin/CORS:** test valid origins, invalid origins, preflight, and credentials.
4. **Session/CSRF:** test logout, revoke, account switching, and state-changing requests.
5. **DOM/XSS:** trace source-to-sink, test harmless fixtures, and verify CSP/Trusted Types.
6. **Framing:** attempt embedding sensitive routes from external origins.
7. **Storage/cache:** inspect HTTP cache, bfcache, Cache Storage, and leftover data.
8. **Headers/isolation:** verify policies across responses and integration flows.
9. **Automation:** run regression tests and browser matrix.
10. **Report:** classify findings, store redacted evidence, assign owners, and define retest criteria.

After fixes, re-run all related cases and potentially affected flows. Never close a finding merely because a header now appears; verify browser and API behavior changed as expected.

## 14. Completion Checklist

- [ ] Scope, origins, routes, and test accounts defined.
- [ ] Tested SOP and CORS in a real browser.
- [ ] Tested preflight, credentials, and Origin variants.
- [ ] Verified cookie attributes, logout, rotation, and revocation.
- [ ] Tested CSRF on state-changing requests.
- [ ] Traced DOM source-to-sink and tested XSS in safe fixtures.
- [ ] Verified CSP Report-Only and enforce.
- [ ] Verified Trusted Types in supporting browsers.
- [ ] Tested `frame-ancestors` and framing resistance on sensitive routes.
- [ ] Audited `localStorage`, `sessionStorage`, `IndexedDB`, and `Cache Storage`.
- [ ] Tested HTTP cache, bfcache, and account switching.
- [ ] Audited Service Worker scope, updates, and offline behavior.
- [ ] Verified security headers and appropriate isolation policies.
- [ ] Ran browser matrix and regression tests.
- [ ] Evidence redacts cookies, tokens, sensitive URLs, and personal data.
- [ ] Each finding has severity, owner, remediation, and retest criteria.

Browser security testing is complete when origin and session boundaries hold, untrusted data cannot execute unintended scripts, state-changing requests are protected, sensitive pages resist unauthorized embedding, caches/storage do not leak data across sessions, and policies are verified across the browsers supported by the product.
