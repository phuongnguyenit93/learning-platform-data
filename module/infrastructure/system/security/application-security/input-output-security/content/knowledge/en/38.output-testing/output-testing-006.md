# Testing CORS, CSP, and Browser Rendering

An application may have unit tests for validators and inspect headers with an HTTP client yet still suffer security bugs when running in a browser. Browsers enforce the same-origin policy, CORS, Content Security Policy, cookie rules, HTML parsing, URL handling, and distinct DOM mechanisms. Therefore, output security testing must run in real browsers or browser automation, observing response headers, the final DOM, network requests, the console, and server-side side effects.

CORS determines whether JavaScript from another origin may read a response under browser policy. CSP restricts which sources and behaviors a page is permitted to load or execute. Browser rendering determines whether output data is interpreted as text, HTML, attributes, URLs, CSS, or JavaScript. These three areas are related but do not substitute for one another: a response with proper CORS can still contain XSS; a strict CSP still does not fix an over-sharing response DTO; and a CORS error in the console does not prove the server rejected the request.

This lesson sits within application output testing. Its focus is designing test matrices for CORS, CSP, and rendering; verifying browser enforcement rather than merely reading headers; confirming untrusted data cannot become markup or code; and ensuring misconfigurations do not cause side effects or data leaks.

## Expected Outcomes

After this lesson, developers can:

- Distinguish CORS, CSP, and browser rendering testing.
- Set up a multi-origin test environment with accurate schemes, hosts, and ports.
- Test CORS allowlists, wildcards, credentials, preflights, and cache variations.
- Confirm whether requests cause side effects when the browser is blocked from reading responses.
- Test CSP enforcement, report-only mode, nonces, hashes, and per-resource-type directives.
- Verify browsers block out-of-policy scripts, frames, objects, or resources.
- Test data across text, HTML, attribute, URL, CSS, and JavaScript contexts.
- Observe DOM, network, console, CSP violations, and response headers.
- Test browser matrices, cookie behavior, iframes, and redirects.
- Create automated regression tests and capture reproducible testing evidence.

## 1. Why Test in a Browser?

HTTP clients such as `curl` or integration tests calling the server directly can verify status codes, bodies, and headers. However, they do not enforce same-origin policy, CORS enforcement, CSP, HTML parsing, or cookie policies the way a browser does.

A `curl` test may receive a response when sending an Origin disallowed by CORS. That does not mean JavaScript on that origin can read the response. Conversely, the browser console may display a CORS error even though the server processed the request and wrote data.

Comprehensive testing must verify:

- Which requests the server receives.
- Whether the browser sends the actual request or only a preflight.
- Whether JavaScript can read the response.
- Whether cookies or `Authorization` headers are sent per configuration.
- Whether the response body contains unauthorized fields.
- Whether CSP blocks expected resources or behaviors.
- Whether the final DOM contains text or HTML nodes.
- That no unintended scripts, event handlers, or navigations occur.
- That caches, redirects, and error responses preserve policy.

### 1.1 Three Testing Layers

| Layer | Primary Verification | Appropriate Tools |
|---|---|---|
| Server/API | Status, CORS/CSP headers, authorization, DTOs, side effects | Integration tests, HTTP clients |
| Browser | Same-origin, CORS, CSP, cookies, rendering, navigation | Playwright, WebDriver, or browser automation |
| Build/release | Proxy headers, source maps, assets, CSP config, dependencies | Deployment smoke tests, artifact scans |

Do not use one layer to replace the other two. Server integration tests must prove the API protects data; browser tests prove the browser enforces policies; release tests prove the actual deployed configuration is right.

## 2. Setting Up a Multi-Origin Test Environment

To test CORS, you need at least two distinct origins. You can run test servers on two ports or two hostnames:

~~~text
https://app.test.local
https://api.test.local
https://evil.test.local
~~~

Using the same hostname on a different port still constitutes a different origin. Test environments should use HTTPS when testing `Secure` cookies, `SameSite=None`, HSTS, and behaviors dependent on a secure context.

### 2.1 Assign Clear Origin Roles

- App origin: frontend page permitted to call the API.
- API origin: server hosting the endpoints under test.
- Untrusted origin: test page not permitted to read responses.
- Optional partner origin: second origin permitted by contract.
- Optional preview origin: simulates a preview environment or unapproved subdomain.

Do not use random public websites as test origins. Dedicated test origins make reproduction, logging, and data control reliable.

### 2.2 Checking the Origin Tuple

An origin consists of scheme, host, and port. Tests must distinguish:

- HTTP vs. HTTPS.
- Different hosts.
- Different ports.
- Different subdomains.
- Look-alike hostnames.
- `null` origin in sandboxed/opaque contexts.

Never use substring matching to determine valid origins. Test spoofed hostnames carrying a valid domain suffix as well as subdomains outside the allowlist.

### 2.3 Isolating Test Data

Use synthetic fixtures and sentinel values, for example:

~~~text
CORS_PRIVATE_SENTINEL_81A2
INTERNAL_FIELD_SENTINEL_42B7
~~~

Do not use personal data or real tokens in tests. Sentinels help detect sensitive content appearing in bodies, logs, the DOM, or caches.

## 3. Testing the CORS Allowlist

CORS tests must confirm approved origins receive proper headers, unapproved origins are denied response-reading permission, and the server still enforces authentication and authorization independently.

Basic matrix:

| Request Origin | Expected CORS Result |
|---|---|
| Approved app origin | Matching `Access-Control-Allow-Origin` present |
| Approved partner origin | `ACAO` present if endpoint allows partners |
| Unapproved origin | No `ACAO` permitting read access |
| Spoofed origin with matching domain suffix | Not accepted |
| Origin with different scheme | Not accepted unless explicitly allowlisted |
| Origin with different port | Not accepted unless explicitly allowlisted |
| `null` origin | Rejected unless separately approved for a specific use case |
| Missing `Origin` | Handled per API contract; do not infer caller identity |

### 3.1 Checking Exact Origin Matching

For approved origins, assert:

- `Access-Control-Allow-Origin` matches the request origin exactly.
- No path, query, or fragment appears in the value.
- Scheme, host, and port match.
- `Vary: Origin` is set when the response varies by `Origin`.
- No duplicate or conflicting CORS headers exist.

For unapproved origins, assert the server does not return headers allowing browsers to read the response. Do not merely check the `ACAO` string; verify browser JavaScript is actually denied.

### 3.2 Testing Origin Reflection

Send requests from unapproved origins and inspect responses. If the server blindly echoes the `Origin` into `Access-Control-Allow-Origin`, the test must fail.

Do not test only one unknown origin. Test:

- Hostnames with a valid suffix that are not approved domains.
- Preview subdomains.
- Origins with a different port.
- Insecure schemes.
- `null` origin.
- Malformed `Origin` headers.
- Duplicate `Origin` values if the stack permits sending multiple headers.

Tests must confirm no code path reflects `Origin` before checking the allowlist.

### 3.3 Wildcards and Sensitive Data

For public endpoints, a wildcard may be appropriate if the data is genuinely public and does not depend on credentials. For endpoints containing private data, wildcards are unsafe.

Tests must confirm:

- Public endpoints return only public DTOs.
- Private endpoints do not use `Access-Control-Allow-Origin: *`.
- Credentialed responses use specific origins.
- Unapproved origins receive no permissive CORS headers on error responses.
- No unrelated endpoint accidentally inherits overly broad CORS middleware.

## 4. Testing Credentialed Requests and Cookies

Cross-origin requests can send cookies when the client selects the matching credentials mode and cookie policies allow it. The browser Fetch API generally requires `credentials: "include"` to send cookies cross-origin.

Tests should cover:

- Requests without credentials.
- Requests with session cookies.
- Requests with an `Authorization` header.
- `SameSite=Lax` cookies.
- `SameSite=Strict` cookies.
- `SameSite=None; Secure` cookies.
- Expired or revoked cookies.
- Third-party cookies blocked by browser settings.
- Approved and unapproved origins.

### 4.1 `Access-Control-Allow-Credentials`

If JavaScript needs to read the response of a credentialed request, the server must return a specific origin and `Access-Control-Allow-Credentials: true` per CORS rules.

Never combine a wildcard origin with credentialed CORS. Browsers forbid wildcard `ACAO` from granting read access to credentialed responses.

Test:

- Specific origin + `credentials: "include"` + `ACA-Credentials: true`: readable when all other conditions hold.
- Unapproved origin + credentials: response unreadable.
- Wildcard `ACAO` + credentials: browser refuses to expose the response.
- Missing or wrong `ACA-Credentials` value: browser does not expose credentialed response.
- Cookies suppressed by `SameSite`/third-party policies: server must not treat the request as authenticated.

### 4.2 Checking Server-Side Authorization

CORS does not replace authentication and authorization. Even when the browser blocks JavaScript from reading the response, a simple request may still reach the server. A request without a preflight can still trigger side effects.

Tests must check server state:

1. An untrusted origin sends a simple request to an endpoint with side effects.
2. The browser may block the script from reading the response.
3. The test reads database/event/audit state to verify whether the server executed the action per authorization and CSRF policy.
4. Results must match server policy, independent of the CORS error.

Never conclude a request was blocked simply because `fetch` rejected or the console logged a CORS error.

## 5. Testing Preflight `OPTIONS`

Browsers send preflight requests for certain cross-origin requests prior to the actual request. The preflight asks the server whether the intended origin, method, and request headers are permitted.

Example:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.test.local
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

Responses must be checked against policy:

- `Access-Control-Allow-Origin`.
- `Access-Control-Allow-Methods`.
- `Access-Control-Allow-Headers`.
- `Access-Control-Allow-Credentials` if needed.
- `Access-Control-Max-Age`.
- `Vary: Origin` when policy varies by origin.
- Appropriate status code and body.

### 5.1 Preflight Matrix

| Case | Expected Result |
|---|---|
| Approved origin, allowed method | Preflight succeeds |
| Approved origin, disallowed method | Browser does not send the actual request |
| Header in allowlist | Preflight succeeds if other conditions hold |
| Header outside allowlist | Browser does not send the actual request |
| Unapproved origin | No valid permission granted |
| `OPTIONS` to unsupported route | Does not expose extra methods beyond policy |
| Credentials required but policy missing | Browser does not expose credentialed response |

Inspect both browser network logs and server request logs to confirm whether the actual request was sent after the preflight.

### 5.2 Do Not Confuse Preflight with Authorization

Preflights normally do not authenticate users the way actual requests do. A server may handle `OPTIONS` before authentication to advertise CORS policy, but the actual request must still verify tokens/cookies, object permissions, tenant scope, and CSRF protections.

Tests must prove a passing preflight does not let `PATCH`/`DELETE` succeed when the caller lacks permissions.

### 5.3 Preflight Caching

`Access-Control-Max-Age` lets browsers cache preflight outcomes for a duration. When policy changes, browsers may continue using cached results until expiration per browser rules.

Test:

- Change the allowlist in the test environment.
- Send requests before and after preflight cache expiration.
- Confirm actual requests remain governed by server authorization.
- Do not rely on preflight caching to protect data or prevent side effects.

## 6. Testing `Vary` and Cache Isolation

If `Access-Control-Allow-Origin` varies by request `Origin`, responses must be cached per `Origin` or carry an appropriate non-caching policy.

Test through CDN/reverse proxy:

1. Request the same URL from approved origin A.
2. Request the same URL from unapproved origin B.
3. Reverse the request order.
4. Request using two different users/sessions.
5. Check `ACAO`, body, `ETag`, and cache status.

The outcome must not depend on which request warmed the cache first.

For personalized responses, check `Cache-Control: private` or `no-store` per policy. `Vary: Origin` does not separate users or tenants. Never use `Origin` as a cache key in place of identity.

### 6.1 Checking `ETag` and Conditional Requests

Test `If-None-Match` and `304` responses:

- User A receives a representation containing permitted fields.
- User A's permissions change or the request is sent by user B.
- Browser/proxy must not serve a stale representation outside current permissions.
- `ETag` must not leak sensitive data in its value.
- `304` must not cause clients to reuse stale bodies when policy requires revalidation or `no-store`.

## 7. Testing CSP Enforcement and Report-Only

Content Security Policy is a browser mechanism enforcing restrictions on resource origins and execution behaviors. CSP can reduce the impact of XSS, but it does not replace output encoding or sanitizers.

Distinguish the two modes:

- `Content-Security-Policy`: browser enforces the policy.
- `Content-Security-Policy-Report-Only`: browser reports violations without blocking them under that policy.

Report-only tests verify only violation telemetry. Never treat report-only as enforcement.

### 7.1 Inspecting Actual Headers

Read response headers from a production-like page, not just configuration files. Verify:

- CSP is delivered on every HTML document requiring protection.
- No duplicate conflicting CSP headers exist.
- Reverse proxies do not overwrite or strip the policy.
- Policy does not accidentally include `unsafe-inline` or `unsafe-eval`.
- Nonces/hashes match the HTML response.
- Directives apply to the intended resource types.
- Error pages and alternate routes carry appropriate policies.

If the application uses a CSP meta tag, check the limitations of meta-delivered policies. Directives such as `frame-ancestors` are not enforced from meta tags the way HTTP response headers are; prefer HTTP headers.

### 7.2 Testing `script-src`

Test script sources:

- Same-origin permitted scripts.
- Cross-origin disallowed scripts.
- Inline scripts without a valid nonce/hash.
- Inline scripts with a valid nonce.
- Wrong or stale nonces.
- Handler attributes like `onclick` when policy disallows inline handlers.
- `eval` or `Function` when `unsafe-eval` is disallowed.
- Dynamic scripts created from disallowed sources.

Observe browser console, network requests, and CSP violations. Tests must confirm actual execution behavior rather than merely asserting the header string contains `script-src`.

### 7.3 Nonces Must Be Generated Properly

If CSP uses nonces:

- Nonces must be unpredictable and freshly generated per response by design.
- The value in the CSP header matches the `nonce` attribute on permitted scripts.
- Nonces are not reused outside policy.
- Caching does not cause header and HTML nonces to drift out of sync.
- Nonces are not written into unnecessary logs or telemetry.

Send multiple requests and verify the nonce rotates per policy. Never hardcode a static nonce in production to make tests easier.

### 7.4 Hash-Based CSP

If using hashes, test:

- The hash matches the exact bytes of the inline script/style per CSP rules.
- Changing whitespace or content invalidates the hash.
- The build pipeline computes hashes from the final artifact.
- CDNs/minifiers do not alter content after hashes are generated.
- Scripts outside the hashes remain blocked.

Hashes and nonces have different semantics. Never compute hashes from source text that differs from the bytes the browser executes.

## 8. Testing Key CSP Directives

| Directive | Behavior to Test |
|---|---|
| `default-src` | Fallback for resource types without a dedicated directive |
| `script-src` | Script sources, inline scripts, nonces/hashes, `eval` |
| `style-src` | Stylesheets, inline styles, nonces/hashes |
| `img-src` | Images from permitted and disallowed origins |
| `connect-src` | `fetch`, XHR, WebSocket, EventSource |
| `font-src` | Font resources |
| `media-src` | Audio/video |
| `object-src` | Plugins/objects; typically should be `'none'` |
| `base-uri` | Blocks changing the base URL outside policy |
| `frame-ancestors` | Controls who may embed the page |
| `form-action` | Restricts where forms may submit |
| `upgrade-insecure-requests` | Behavior upgrading insecure requests if enabled |
| `trusted-types` | Permitted policy names |
| `require-trusted-types-for` | Trusted Types enforcement for supported sinks |

Test each directive with its corresponding resource or action. A CSP with a tight `script-src` but overly broad `connect-src` can still let a page exfiltrate data to unintended endpoints.

### 8.1 `frame-ancestors` and Clickjacking

Use browser tests to try embedding the page in an iframe from:

- Permitted same-site origin.
- Specifically permitted origin, if configured.
- Disallowed origin.
- Completely external origin.

When `frame-ancestors` denies framing, the browser must block rendering in the frame per policy. Do not rely solely on `X-Frame-Options` when CSP `frame-ancestors` is the primary policy.

### 8.2 `form-action` and `base-uri`

Test form submissions to allowed and disallowed origins. Test injecting or modifying a `<base>` tag to confirm `base-uri` prevents changing the base URL outside policy.

CSP does not fix a wrong form action in code; it only restricts the browser per policy. Application URLs and business behavior must still be verified.

## 9. Testing Browser Rendering by Context

The same input can be interpreted differently depending on output placement. Tests must confirm data stays within its intended context and creates no unintended structures or behaviors.

| Context | Example API/Sink | Key Checks |
|---|---|---|
| HTML text | Text nodes, `textContent` | Data displays as text |
| HTML attribute | `setAttribute` or template attribute | Cannot break out of attribute |
| URL | `href`, `src`, redirects | Scheme/host match allowlist |
| JavaScript | Script data or inline state | No string concatenation into code |
| CSS | Style values | Properties/values match allowlist |
| DOM HTML sink | `innerHTML`, `insertAdjacentHTML` | Sanitizer/Trusted Types when required |

### 9.1 HTML Text

Use sentinel input containing markup characters, for example:

~~~text
<render-test>VALUE</render-test>
~~~

When an endpoint intends to display text, the browser DOM must contain a text node with the exact encoded content. No `render-test` element created from input may appear.

Test:

- `querySelector` for the sentinel element must find zero input-created nodes.
- `textContent` contains the expected content.
- No new scripts or event handlers exist.
- No unintended network requests occur.
- Screenshots or DOM snapshots confirm accurate rendering.

### 9.2 HTML Attribute

Verify input placed in attributes such as `title`, `alt`, or `data-*`:

- The value remains inside the intended attribute.
- No extra attributes are created.
- No event handlers are created.
- `href`/`src` cannot be changed outside the allowlist.
- Values are not truncated or mis-decoded.

Prefer DOM APIs like `setAttribute` for suitable attributes and avoid putting data into event-handler attributes. Certain attributes like `href`, `src`, and `style` have special semantics; `setAttribute` alone does not validate URL schemes or CSS values.

### 9.3 URL Context

Test URLs:

- Permitted HTTPS host.
- HTTP if disallowed.
- `javascript:` or `data:` if disallowed.
- URLs with userinfo.
- Spoofed hosts with a valid domain suffix.
- Protocol-relative URLs.
- URLs containing control characters or whitespace.
- Redirects to other origins.
- Encoded schemes or delimiters.

Verify parsed URLs using the URL API and scheme/host allowlists. Browser rendering tests must confirm clicking/navigating does not take users to out-of-policy destinations.

### 9.4 JavaScript Context

Never concatenate user data into JavaScript source. Prefer passing data via JSON responses or DOM APIs. If the application must serialize state into HTML, use the framework's script-safe serialization mechanism and test strings with quotes, script-closing tags, backslashes, newlines, and Unicode separators.

Verify:

- Payloads create no additional script nodes.
- No event handlers execute.
- No unintended requests or navigations occur.
- Values are restored accurately in the application.
- CSP is never loosened just to make a test pass.

### 9.5 CSS Context

Never insert raw user input into style strings or CSS source. If colors, sizes, or classes must be customizable, use enums/allowlists and DOM style APIs with fixed property names.

Test valid values, invalid tokens, URL-like values, and delimiter strings. Inspect computed styles and network requests. CSP `style-src` is an extra layer, not a substitute for validating CSS values.

## 10. Testing DOM-Based XSS and Sinks

Browser tests must monitor DOM sinks and runtime behavior. Dangerous input might not appear in the initial HTML response, instead being read by JavaScript from query strings, fragments, local storage, or messages and passed to a sink.

Test common sources:

- URL queries and fragments.
- `window.name`.
- `postMessage`.
- `localStorage`/`sessionStorage`.
- API responses.
- WebSocket messages.
- Client-side route parameters.
- Data attributes or DOM nodes.
- Third-party widget data.

Test sinks:

- `innerHTML` and `outerHTML`.
- `insertAdjacentHTML`.
- `document.write`.
- `eval` and `Function`.
- `setTimeout`/`setInterval` with strings.
- Dynamic script `src`.
- Framework raw HTML APIs.

### 10.1 Observing Execution Instead of Just Searching Strings

Use harmless test markers to detect execution, such as a test-only callback that increments a counter or writes a marker to the DOM. Never use destructive payloads or exfiltrate data.

Assertions should confirm:

- Execution markers do not trigger.
- No nodes outside the allowlist are created.
- No dangerous event listeners or attributes exist.
- Console shows no CSP bypasses or unexpected exceptions.
- Network logs show no requests to disallowed hosts.
- The DOM displays text or sanitized markup per contract.

Tests must run in an isolated browser context with dedicated fixtures and origins.

## 11. Testing Trusted Types When Enabled

If the application uses Trusted Types, test:

- CSP includes `require-trusted-types-for 'script'`.
- Policy names appear in the `trusted-types` allowlist.
- Plain strings assigned to protected sinks are blocked in supporting browsers.
- `TrustedHTML` from a valid policy is accepted.
- The policy runs a real sanitizer rather than an identity pass-through.
- `TrustedScriptURL` values originate strictly from manifests/allowlists.
- No pass-through `default` policy exists.
- Unsupported browsers still rely on sanitizers and safe DOM APIs.

Do not assert merely that the `trustedTypes` API exists. Test actual sinks and policy callbacks. A weak policy can pass enforcement checks while still allowing XSS.

## 12. Browser Automation: Playwright Example

The example below illustrates a browser CORS test. The page opens on the app origin and calls the API origin. The test API server needs a route returning the matching CORS policy.

~~~ts
import { test, expect } from "@playwright/test";

test("allowed origin can read the API response", async ({ page }) => {
  await page.goto("https://app.test.local");

  const result = await page.evaluate(async () => {
    const response = await fetch(
      "https://api.test.local/public-profile",
      { credentials: "omit" }
    );

    return {
      status: response.status,
      body: await response.json()
    };
  });

  expect(result.status).toBe(200);
  expect(result.body.displayName).toBe("Test User");
  expect(result.body).not.toHaveProperty("internalNote");
});
~~~

Tests for unapproved origins should open a page from the untrusted origin and confirm `fetch` does not expose the response to script:

~~~ts
test("untrusted origin cannot read the private response", async ({ page }) => {
  await page.goto("https://evil.test.local");

  const result = await page.evaluate(async () => {
    try {
      const response = await fetch(
        "https://api.test.local/private-profile",
        { credentials: "include" }
      );

      return { readable: true, status: response.status };
    } catch {
      return { readable: false };
    }
  });

  expect(result.readable).toBe(false);
});
~~~

Do not stop at asserting `readable=false`. Inspect server-side state to determine whether the request was processed and verify that authorization/CSRF prevented side effects as required.

### 12.1 Observing Network and Console

Playwright/WebDriver can monitor:

- Requests/responses.
- Statuses and headers.
- Failed requests.
- Console errors.
- Page errors.
- Frame navigations.
- DOM snapshots.
- Downloads.
- Cookie states.

Collect sufficient evidence to distinguish browser response-read blocks, preflight failures, network errors, and genuine server errors.

## 13. Testing CSP with a Browser

A CSP test should verify both permitted and blocked resources.

Example scenario:

1. Page loads a permitted same-origin script.
2. Page attempts to load a script from a disallowed origin.
3. Page contains an inline script without a valid nonce/hash.
4. Page contains an inline script with a valid nonce.
5. Page opens a WebSocket/fetch to a host outside the allowlist.
6. Page is embedded in an iframe from a disallowed origin.
7. Browser emits CSP violations per policy.

Assertions must test actual behavior rather than console text alone. Console message strings can vary across browser versions; use request events, DOM markers, and report endpoints to confirm.

### 13.1 Report-Only Tests

In report-only mode:

- Violation reports are sent as configured.
- Resources may still load/execute because the policy is not enforced yet.
- Tests must not assert that behaviors were blocked.
- Do not send raw payloads or personal data in reports.
- Report endpoints need size limits and spam protection.

When switching to enforcement, re-run tests and confirm behaviors are actually blocked.

### 13.2 CSP Report Endpoints

If using `report-uri` or `report-to` per policy and browser support:

- Endpoint accepts only reports matching the expected schema.
- Limit request size and rate.
- Never reflect reports into HTML.
- Escape data when displaying in dashboards.
- Redact URLs/queries containing tokens.
- Never treat browser-sent reports as strictly trusted data.
- Store reports with proper retention and access policies.

CSP reports are client-side telemetry; they can be missing, delayed, or spoofed. Never use them as sole proof that an application has no XSS.

## 14. Testing Iframes, Sandboxes, and Cross-Origin Embedding

Browser rendering also depends on frame context. Check:

- `frame-ancestors` allows or blocks origins accurately.
- `iframe` `sandbox` restricts scripts, navigation, and form submissions as needed.
- `allow-scripts` and `allow-same-origin` are not combined to grant unintended broad privileges.
- `postMessage` validates `event.origin` and message schemas.
- Child frames cannot send messages causing the parent to execute HTML/scripts.
- Parents send only minimal data to child frames.
- Avoid wildcard target origins when messages contain sensitive data.

For `postMessage`, test messages from approved and unapproved origins, `null` origins, and malformed message structures. Test both sender and receiver. Do not check `event.origin` alone; validate payload structure and authorization for the action.

## 15. Testing Cookies, CSRF, and Browser Privacy Behavior

CORS tests should include cookies because behavior varies across browsers and privacy settings.

- `Secure` cookies are sent only over secure transports.
- `SameSite` governs cross-site requests.
- `SameSite=None` generally requires `Secure`.
- Third-party cookie policies may block cookies even when CORS permits the origin.
- Partitioned cookies or storage partitioning can change behavior.
- Browser privacy modes may differ from default profiles.

Test on the browser versions and configurations supported by the product. Never assume cookies were sent just because `credentials: "include"` was used. Inspect request headers and server-side session identity.

CSRF tests must verify write operations cannot succeed solely through browser-attached cookies. CORS success does not prove a request is legitimate; CORS failure is not a CSRF defense either.

## 16. Testing Redirects and Navigation

CORS and CSP can interact with redirects and navigation.

Test:

- Cross-origin fetch without redirects.
- Same-origin redirects.
- Redirects to approved origins.
- Redirects to unapproved origins.
- Link navigation.
- Form submissions.
- Script/image/frame redirects.
- Redirects carrying tokens or sensitive data in queries.
- Redirect loops or long chains.

Check final responses, network chains, referrer behavior, and server side effects. Never put secrets into URLs just because browsers follow redirects.

CSP directives correspond to request types; `connect-src`, `img-src`, `script-src`, `frame-src`, `form-action`, and others are not interchangeable. Test the exact directive matching each real request.

## 17. Testing Response Filtering Alongside CORS

An approved origin does not mean every field may be returned. Combine CORS tests with response DTO/authorization tests.

For each role and origin:

- Public origin receives public DTOs.
- User's app origin receives fields matching user permissions.
- Partner origin receives only integration-contract fields.
- Admin origin receives administrative fields per permissions.
- Unapproved origins cannot read responses in the browser.
- Users in other tenants receive no data even from approved origins.

Use sentinel fields in fixtures and assert they never appear in response bodies, nested objects, error responses, or headers.

Never use a CORS allowlist as a field-level authorization mechanism. The server must filter data prior to serialization.

## 18. Testing Headers and Real Deployments

Application configurations can be altered by reverse proxies, CDNs, or ingress controllers. Smoke tests should hit the public URL of the test/staging environment:

- `Content-Security-Policy`.
- `Access-Control-Allow-Origin`.
- `Access-Control-Allow-Credentials`.
- `Access-Control-Allow-Methods`.
- `Access-Control-Allow-Headers`.
- `Access-Control-Expose-Headers`.
- `Vary`.
- `Cache-Control`.
- `X-Content-Type-Options`.
- `Referrer-Policy`.
- `Strict-Transport-Security`.
- `X-Frame-Options` if still used per policy.
- `Permissions-Policy` if configured by the application.

Check for duplicate headers, headers stripped by proxies, report-only CSP instead of enforcement, reflected `ACAO`, and improper response caching. Do not rely solely on reading source-code configurations.

### 18.1 Headers on Error Responses

Test status 400, 401, 403, 404, 429, 500, and dependency failures. Error responses also need appropriate policies. Never let default error pages drop CSP or expose framework versions.

CORS error responses must be evaluated per contract: browsers may need CORS headers to read error codes from approved origins, whereas unapproved origins must not receive permissive headers. Never add broad CORS headers to all errors merely for debugging convenience.

## 19. Browser and Device Matrix

Behavior can vary by browser engine and version. Define a browser support matrix:

- Chromium-based desktop.
- Firefox.
- Safari/WebKit.
- Mobile Safari.
- Chrome Android.
- Embedded WebViews if supported by the product.
- Enterprise-managed browsers.

Every test does not need to run on every browser on every commit. You can tier testing:

- Critical smoke tests on all supported browsers.
- Full security suite on a representative browser per engine.
- Regression tests for browser-specific historical bugs.
- Release testing on real devices or WebViews if the application depends on them.

Record browser version, OS, viewport, cookie/privacy settings, and CSP policy when saving evidence. If tests ran only on Chromium, do not claim Safari/Firefox verification.

## 20. Analyzing Results and Common Failures

A CORS error can stem from multiple causes:

- Missing `ACAO` or origin mismatch.
- Disallowed preflight method/header.
- Incorrect credentials policy.
- Invalid redirect chain.
- TLS/network error.
- Server returned a response, yet browser refused to expose it.
- Extensions or privacy settings interfering with requests.

A CSP violation can result from:

- Missing source in a directive.
- Nonce/hash mismatch.
- Blocked inline handler.
- Disallowed dynamic script or `eval`.
- CDN/proxy modifying HTML or headers.
- Browser lacking expected support for a directive.

A rendering bug can stem from:

- Data encoded for the wrong context.
- Overly permissive or overly restrictive sanitizer configuration.
- Framework raw HTML APIs.
- Client-side routes passing queries into sinks.
- DOM updates occurring after hydration.
- Browser parser recovering malformed markup differently.

Never fix issues by relaxing wildcards, adding `unsafe-inline`/`unsafe-eval`, or allowing all origins before diagnosing the root cause.

## 21. Example Testing Pipeline

~~~mermaid
flowchart TD
    A["Build test fixtures and sentinel data"] --> B["API integration: auth, DTO, CORS/CSP headers"]
    B --> C["Browser test from allowed origin"]
    C --> D["Browser test from untrusted origin"]
    D --> E["Preflight, credentials, redirects, and caching"]
    E --> F["CSP enforcement and violation reports"]
    F --> G["Render input in HTML, URL, JS, and CSS contexts"]
    G --> H["Observe DOM, network, console, and server side effects"]
    H --> I["Save evidence and add regression cases"]
~~~

Each step needs explicit assertions. For example, a browser blocked from reading a response must be paired with server-state assertions; CSP blocking a script must be paired with checking the marker did not execute; safe rendering must verify input stays text or sanitized markup per contract.

## 22. Common Implementation Mistakes

- **Testing CORS only with `curl`:** fails to verify browser enforcement.
- **Assuming CORS errors mean blocked requests:** simple requests may still reach the server.
- **Skipping server side-effect checks:** misses CSRF or authorization bugs.
- **Testing only valid origins:** misses wildcards, suffix matching, and `null` origins.
- **Ignoring credentials:** misses cookie exposure.
- **Skipping preflights:** out-of-policy methods/headers may be permitted.
- **Skipping cache tests:** CDNs may serve CORS responses to the wrong origin.
- **Asserting only the CSP header string:** policy may not enforce as expected.
- **Concluding report-only means blocked:** report-only does not enforce.
- **Not checking nonces/hashes:** CSP may block legitimate scripts or permit wrong ones.
- **Testing only initial HTML responses:** DOM sinks may trigger after hydration or route changes.
- **Checking only payload strings:** misses DOM inspection and execution verification.
- **Weakening CSP to make tests pass:** degrades security instead of fixing code.
- **Testing in a single browser:** misses engine and cookie policy differences.
- **Skipping error responses:** errors may leak stack traces or omit headers.
- **Skipping response DTO checks:** approved origins may still receive sensitive fields.

## 23. Pre-Release Checklist

- [ ] Test environment includes at least one allowed and one untrusted origin.
- [ ] Origins are compared strictly by scheme, host, and port.
- [ ] Spoofed origins, subdomains, alternate ports, and `null` origins are tested.
- [ ] Arbitrary origins are never reflected.
- [ ] Wildcards are not used for sensitive data or credentialed responses.
- [ ] Credentialed requests are tested with cookies/`SameSite` and `Authorization`.
- [ ] Preflight method/header allowlists are tested.
- [ ] Actual requests still verify authentication, authorization, and CSRF.
- [ ] Server-side side effects are checked when browsers report CORS failures.
- [ ] `Vary: Origin`, `Cache-Control`, `ETag`, and CDN behavior are tested.
- [ ] CSP enforcement is tested in browsers; report-only is not treated as blocking.
- [ ] Nonces/hashes are verified against actual HTML bytes.
- [ ] `script-src`, `connect-src`, `frame-ancestors`, `form-action`, and `base-uri` directives are tested per use case.
- [ ] Browsers block out-of-policy resources and navigations.
- [ ] Text, HTML, attribute, URL, JavaScript, and CSS contexts have dedicated tests.
- [ ] DOM sinks and client-side routes are tested after hydration.
- [ ] Zero marker executions, out-of-allowlist nodes, or unintended network requests occur.
- [ ] Trusted Types are tested when enforcement is enabled.
- [ ] Response DTOs and field-level authorization are tested by role, tenant, and origin.
- [ ] Error responses and response headers comply with policy.
- [ ] Browser matrix covers supported engines and devices.
- [ ] Smoke tests run through the public ingress/CDN of the deployed environment.
- [ ] Evidence records browser version, headers, DOM, network, and server state.
- [ ] Every fixed security bug has a corresponding regression test.

## Conclusion

Testing CORS, CSP, and browser rendering must verify actual browser behavior alongside server-side security decisions. CORS tests check origins, credentials, preflights, caching, and response readability; CSP tests verify resources, scripts, and frames are blocked per policy; rendering tests verify data remains text or sanitized markup in the right context. Always check server-side authorization and side effects because a CORS error does not prove a request went unprocessed. Combine browser automation, API integration, deployment smoke tests, and sentinel data to catch leaks across bodies, headers, DOM, logs, and caches. Never loosen policies just to pass tests; fix the data source, response contract, or misconfiguration and keep regression tests in place.
