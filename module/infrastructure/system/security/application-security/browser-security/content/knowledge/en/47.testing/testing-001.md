# Browser security test

## Lesson objectives

After this lesson, you can:

- Build a security testing strategy for applications running in a browser based on a threat model and trust boundaries.
- Distinguish unit tests, integration tests, browser automation, and manual testing on a real browser.
- Design test cases for Same-Origin Policy, CORS, cookies, CSRF, XSS, CSP, Trusted Types, and clickjacking.
- Test storage partitioning, service workers, cache, `Referrer-Policy`, MIME types, downloads, and security headers.
- Use Playwright to verify actual browser behavior rather than only checking server configuration.
- Create multi-origin, HTTPS, and isolated-account test fixtures for repeatable cross-site testing.
- Integrate browser security tests into CI, handle differences across browser engines, and report results with evidence.

## 1. Why do we need browser security tests?

An application can pass unit tests and API tests yet still have vulnerabilities when running in a browser. Browsers enforce many client-side policies: Same-Origin Policy (SOP), CORS, cookie `SameSite`, CSP, mixed content, MIME handling, storage partitioning, iframe sandboxing, navigation, and download policy. Final behavior also depends on the browser engine, version, privacy configuration, and top-level site context.

For example, the backend may return a valid response, yet the browser prevents JavaScript from reading it due to CORS. A cookie may exist on the server side, yet the browser does not send it due to `SameSite`, `Secure`, third-party cookie restrictions, or the partition key. A response with an incorrect `Content-Type` may be handled differently by the browser than expected. A page with a correct `frame-ancestors` directive may be overridden by CDN configuration. Simply checking headers in source code does not prove the browser receives and enforces that policy.

Browser security tests verify security properties at the exact points where users interact: documents, frames, requests, responses, cookies, storage, navigation, and script execution. Tests should answer the question: "What can an untrusted page or script read, modify, or trigger in this browser context?".

The goal is not to create lots of disconnected test cases. Identify the assets to protect, the participating origins and frames, and which boundaries data can cross, then write tests proving those boundaries are enforced by the browser.

## 2. Start from a threat model and security invariants

Before writing tests, describe the assets, attacker capabilities, and conditions that must hold true.

| Asset | Boundary to verify | Sample security invariant |
| --- | --- | --- |
| Session cookie | Browser ↔ application origin | Authentication cookies have appropriate `Secure`, `HttpOnly`, `SameSite` and are only sent in the expected context. |
| Private API data | Origin A ↔ origin B | Disallowed origins cannot read the response through the browser. |
| State-changing actions | Cross-site form/navigation ↔ application | Requests without valid CSRF proof do not modify state. |
| User content | Data ↔ HTML/JavaScript parser | Untrusted payloads render as data and do not execute scripts. |
| Account pages | Document ↔ untrusted iframe | Pages cannot be embedded in frames outside the allowlist. |
| Access tokens and URLs | Document ↔ navigation/referrer/telemetry | Credentials do not appear in referrers, logs, or telemetry. |
| Private responses | Browser cache/CDN/service worker | User A's data is never served again to User B. |
| File upload/download | Client ↔ parser/browser | MIME types and contents are validated; untrusted files do not run in the application origin. |
| Extension bridge | Page ↔ content script/service worker | Pages cannot use forged messages to call privileged extension APIs. |

A security invariant should describe observable behavior and the expected outcome. For example, "CORS is secure" is too vague. A better invariant is "JavaScript at `https://attacker.test` cannot read the body of `/api/private` on `https://api.example.test` when the server does not grant CORS to the attacker origin".

### 2.1. Classifying attacker capabilities

Browser tests should state clearly which capability the attacker has:

- The user visits a malicious website in another tab.
- A third-party page is embedded in an iframe.
- Same-origin script suffers from XSS or a compromised dependency.
- A user uploads a file with untrusted content.
- An extension has permission to read pages or interact with tabs.
- A client sends HTTP requests directly without being subject to browser restrictions.

Do not mix these models. CORS protects whether JavaScript can read a cross-origin response, but it does not prevent non-browser clients from calling the endpoint. CSRF validates requests sent with browser credentials, but does not replace authorization. An extension's isolated world does not make the DOM trustworthy.

## 3. Testing layers

Multiple layers should be combined because each layer catches a different class of bugs.

| Layer | What it checks | Examples |
| --- | --- | --- |
| Unit tests | Policy builders, parsers, URL allowlists, and schema validation. | A function rejects `javascript:` URLs or a cookie config missing `Secure`. |
| Server integration tests | Middleware, response headers, CSRF validation, authorization, and cache policy. | An API returns `Cache-Control: no-store` and rejects requests missing a CSRF token. |
| Browser automation | Browser enforcement of SOP/CORS, cookies, CSP, iframes, navigation, storage, and downloads. | A page from another origin cannot read a response; an iframe is blocked by `frame-ancestors`. |
| Cross-browser tests | Differences across Chromium, Firefox, and WebKit/Safari. | `SameSite`, third-party storage, partitioning, and permission behavior. |
| Manual security tests | Complex flows, privacy configurations, extensions, permission prompts, and real UI. | Testing the Storage Access API prompt or an extension content script on target browsers. |
| Production monitoring | Policy drift and post-deploy errors. | CSP reports, CORS failure rates, blocked-cookie metrics, and browser error telemetry. |

Unit tests can prove a header-building function returns the right string, but they cannot prove a CDN does not overwrite the header or that the browser actually blocks an iframe. Browser automation must verify behavior from pages loaded over real HTTP/HTTPS in a test environment.

## 4. Setting up a multi-origin test environment

Cross-origin tests require at least two different origins. To test `SameSite`, third-party cookies, and storage partitioning, you also need to distinguish same-site from cross-site.

Example hostname layout for local/staging environments:

```text
https://app.example.test       Main application
https://api.example.test       API: different origin but same site as app
https://attacker.test          Untrusted page: different site
https://widget.vendor.test     Third-party iframe/widget
https://cdn.example.test       Simulated static resources/CDN
```

`app.example.test` and `api.example.test` are different origins because their hosts differ, but they are typically same schemeful site because they share the scheme and registrable domain `example.test`. `attacker.test` is a different site. Use HTTPS with valid test certificates to test `Secure` cookies, `SameSite=None`, mixed content, and APIs requiring a secure context.

Do not rely on `localhost` for all cross-site tests. `localhost` has special secure-context rules and does not fully represent cookie/site behavior on production domains. Use dedicated test DNS/hosts entries and certificates with appropriate SANs, and never point test hostnames at production.

### 4.1. Isolating state between tests

Each test should have its own browser context or intentionally created storage state. Do not share sessions between unrelated tests. When a test switches accounts, prove that User A's data no longer appears in User B's session.

Principles:

- Create a new context for independent tests.
- Create dedicated user/tenant fixtures and clean up test data after completion.
- Do not use production cookies, tokens, or personal data.
- Set expiration times and cleanup for signed URLs, files, and test jobs.
- Disable or control service workers when tests are unrelated; enable them explicitly when testing service workers.
- Pin browser versions in CI while also scheduling runs on the latest stable browser.

## 5. Configuring Playwright for browser security tests

Playwright lets you run tests on Chromium, Firefox, and WebKit. Each project can use its own browser engine and configuration. An engine name does not cover every browser brand/version; test on the exact browsers your product supports whenever privacy or policy behavior differs.

Example `playwright.config.ts`:

```ts
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/browser-security",
  timeout: 30_000,
  expect: { timeout: 5_000 },
  fullyParallel: true,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "html" : "list",
  use: {
    baseURL: "https://app.example.test",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "off"
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } }
  ]
});
```

In CI, install browser dependencies and trust the test CA certificate according to your environment's administration standards. Do not enable `ignoreHTTPSErrors: true` for the entire security suite because that masks certificate errors. If a test needs an invalid certificate to check warnings, isolate that setting in that specific test.

Traces, screenshots, and videos can contain URLs, cookies, form values, and personal content. Only enable necessary artifacts, use test accounts, restrict access and retention, and never attach raw artifacts to public tickets.

### 5.1. Browser context and API requests

Playwright's `browser.newContext()` creates an isolated browser environment for cookies and storage. `page.request` or `context.request` can share a cookie jar with the context as defined by Playwright, but `APIRequestContext` does not fully simulate JavaScript security policies in the browser. When testing SOP/CORS, call `fetch()` from `page.evaluate()` inside a page with the appropriate origin.

Do not use `request.get()` to conclude that CORS is enforced by the browser. Direct API requests are not restricted by CORS in the same way JavaScript inside a document is.

## 6. Testing Same-Origin Policy and CORS

### 6.1. Testing SOP

SOP restricts one document from reading data from another document/origin. A test should prove that an attacker page cannot read the contents of a cross-origin app window.

Playwright example:

```ts
import { test, expect } from "@playwright/test";

test("cross-origin page cannot read the app document", async ({ page }) => {
  await page.goto("https://attacker.test/blank");

  const result = await page.evaluate(() => new Promise<string>((resolve) => {
    const frame = document.createElement("iframe");
    frame.onload = () => {
      try {
        resolve(frame.contentWindow!.document.body.textContent ?? "");
      } catch (error) {
        resolve(error instanceof DOMException ? error.name : "unexpected-error");
      }
    };
    frame.src = "https://app.example.test/private";
    document.body.append(frame);
  }));

  expect(result).toBe("SecurityError");
});
```

The test uses an iframe to avoid popup-blocker dependencies. The app fixture must be loadable inside a frame; if the app intentionally blocks framing with CSP, test SOP using a separate fixture document without `frame-ancestors` to separate the two policies. The result must demonstrate the attacker cannot read cross-origin DOM; navigating to another page or sending a request does not mean permission to read the response.

### 6.2. CORS deny test

When the server does not grant CORS to the attacker origin, JavaScript `fetch` in default `cors` mode must be rejected when attempting to read the response. The request may still reach the server; CORS is not a firewall.

```ts
test("untrusted origin cannot read private API response", async ({ page }) => {
  await page.goto("https://attacker.test/blank");

  const outcome = await page.evaluate(async () => {
    try {
      const response = await fetch("https://api.example.test/private");
      await response.text();
      return "readable";
    } catch (error) {
      return error instanceof TypeError ? "cors-blocked" : "other-error";
    }
  });

  expect(outcome).toBe("cors-blocked");
});
```

Ensure the test endpoint does not return `Access-Control-Allow-Origin: https://attacker.test`. Do not use `mode: "no-cors"` in this test because opaque responses cannot have their body inspected and test a different behavior.

### 6.3. CORS allow test and credentialed CORS

When an origin is allowlisted, the browser can let JavaScript read the response. For credentialed CORS, the server must return the specific origin, `Access-Control-Allow-Credentials: true`, and the required headers/methods; a wildcard origin cannot be used.

```ts
test("approved origin can read credentialed API response", async ({ page, context }) => {
  await context.addCookies([{
    name: "api_session",
    value: "test-session-only",
    url: "https://api.example.test",
    httpOnly: true,
    secure: true,
    sameSite: "Lax"
  }]);

  await page.goto("https://app.example.test/test-harness");

  const result = await page.evaluate(async () => {
    const response = await fetch("https://api.example.test/private", {
      credentials: "include"
    });
    return {
      status: response.status,
      body: await response.json()
    };
  });

  expect(result.status).toBe(200);
  expect(result.body).toMatchObject({ owner: "test-user" });
});
```

The API fixture server must return `Access-Control-Allow-Origin: https://app.example.test`, `Access-Control-Allow-Credentials: true`, and `Vary: Origin`. `app.example.test` and `api.example.test` are different origins on the same site, so this example reduces dependency on third-party cookie blocking. Tests must use synthetic data.

### 6.4. Preflight

Verify both the `OPTIONS` preflight and the actual request. A test can monitor requests:

```ts
test("preflight permits only the expected method and headers", async ({ page }) => {
  const methods: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/report")) methods.push(request.method());
  });

  await page.goto("https://app.example.test/test-harness");
  await page.evaluate(async () => {
    await fetch("https://api.example.test/api/report", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Report-Mode": "test"
      },
      body: JSON.stringify({ sample: true })
    });
  });

  expect(methods).toContain("OPTIONS");
  expect(methods).toContain("POST");
});
```

This test assumes the API allows `POST` and the `X-Report-Mode` header from the app origin. Add negative tests for disallowed methods/headers; confirm the browser does not send the actual request after preflight fails. Server configuration must restrict origins, methods, and headers rather than reflecting every requested value.

## 7. Testing cookies and sessions

Cookie tests must verify both the attributes issued by the server and the browser's cookie-sending behavior in each context.

### 7.1. Cookie attributes

Example logging into a fixture and inspecting the session cookie:

```ts
test("session cookie has required security attributes", async ({ page, context }) => {
  await page.goto("https://app.example.test/login");
  await page.getByLabel("Username").fill("browser-test-user");
  await page.getByLabel("Password").fill("test-password");
  await page.getByRole("button", { name: "Sign in" }).click();

  const cookies = await context.cookies("https://app.example.test");
  const session = cookies.find((cookie) => cookie.name === "__Host-session");

  expect(session).toBeDefined();
  expect(session?.httpOnly).toBe(true);
  expect(session?.secure).toBe(true);
  expect(session?.sameSite).toBe("Lax");

  const visibleToPage = await page.evaluate(() => document.cookie);
  expect(visibleToPage).not.toContain("__Host-session=");
});
```

`context.cookies()` is used to inspect cookie metadata in tests; do not log cookie values to reports. The `SameSite` value must match the login/SSO flow design. If `SameSite=None` is used, the cookie must be `Secure`, though browsers may still restrict third-party cookies according to policy.

### 7.2. SameSite and cross-site navigation

Test cookies across contexts:

- Same-origin requests from the app to the API.
- Cross-origin but same-site requests between two HTTPS subdomains.
- Cross-site form POST or Fetch from `attacker.test`.
- Top-level GET navigation from another site.
- Third-party iframes.

Do not conclude solely from `document.cookie`: `HttpOnly` cookies do not appear there, yet the browser may still send them. Use the Network panel or a test endpoint that logs only a boolean "cookie received" rather than logging the value.

### 7.3. Session rotation and logout

Login tests must verify that the session ID rotates after authentication or privilege changes as designed. Logout must revoke the session server-side, expire the cookie, and cause subsequent requests to be rejected. Test other tabs and Back/Forward restore as well.

Do not assert only that the cookie was deleted in the browser. An old cookie could have been copied or a request already sent; the server must reject revoked sessions.

## 8. Testing CSRF

CSRF tests must simulate another site causing the browser to send a credentialed request to the application. Choose a test endpoint with a synthetic side effect, such as changing a test user's preference.

Layers to verify:

- Unpredictable CSRF token bound to the session and verified server-side.
- `Origin`/`Referer` validation for state-changing requests where appropriate.
- Fetch Metadata such as `Sec-Fetch-Site` as an additional defensive signal.
- `SameSite` cookies reduce some cross-site requests but do not replace tokens and authorization.
- GET does not perform state-changing operations.
- CORS is not CSRF protection; cross-site forms can still send certain requests even if the attacker cannot read the response.

Overview test example: log in a test user with a `SameSite=None; Secure` cookie to ensure the browser can send the cookie in a cross-site lab, open a page on `attacker.test` with a POST form targeting the preference-change endpoint, then confirm the server rejects it for lacking CSRF proof and the state remains unchanged. Intentionally using `SameSite=None` in the fixture lets you test the token/Origin layer independently; production cookies can use a stricter policy.

```ts
test("cross-site form cannot change account preference", async ({ page, context }) => {
  await context.addCookies([{
    name: "csrf-lab-session",
    value: "test-session-only",
    url: "https://app.example.test",
    secure: true,
    httpOnly: true,
    sameSite: "None"
  }]);

  await page.goto("https://attacker.test/csrf-form");
  await page.getByRole("button", { name: "Submit test form" }).click();

  await expect(page).toHaveURL(/csrf-rejected/);
  await expect(page.getByText("Request rejected")).toBeVisible();
});
```

The `csrf-form` fixture submits a POST form to the app endpoint. The server must return a rejection page and not change state. Verify state via an authorized test request or a database assertion in an integration test. Do not use real payments, data deletion, or real account modifications as CSRF fixtures.

## 9. Testing XSS and DOM injection

Browser tests should check the rendered output, not just sanitizer functions. Test payloads use benign sentinels to detect whether script executes.

Example:

```ts
test("user content is rendered as text, not executable HTML", async ({ page }) => {
  await page.addInitScript(() => {
    (window as any).__xssExecuted = false;
  });

  await page.goto("https://app.example.test/comments");
  const payload = '<img src="/missing" onerror="window.__xssExecuted=true">';

  await page.getByLabel("Comment").fill(payload);
  await page.getByRole("button", { name: "Post comment" }).click();

  const comment = page.locator("[data-testid='comment']").last();
  await expect(comment).toHaveText(payload);
  await expect(comment.locator("img")).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__xssExecuted)).toBe(false);
});
```

This test assumes the application displays comments as text. If the business logic supports rich text, define an explicit HTML allowlist and verify allowed elements/attributes; do not merely assert that all HTML is stripped.

Sinks to review:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`.
- `eval`, `new Function`, string-based timers, and dynamic script URLs.
- URLs in `href`, `src`, `action`, CSS, and navigation.
- Template rendering, Markdown renderers, SVG, and content from third-party APIs.

Tests must cover reflected, stored, and DOM-based XSS along real data flows. Browser automation does not prove the absence of XSS across all inputs; combine static analysis, code review, sanitizer tests, and security regression tests.

## 10. Testing CSP and Trusted Types

### 10.1. CSP enforcement

Create a test endpoint returning HTML with an inline script lacking a nonce, while the response includes a CSP disallowing inline scripts. Use `addInitScript` to set a sentinel and listen for `securitypolicyviolation` before the page runs.

```ts
test("CSP blocks an inline script without an approved nonce", async ({ page }) => {
  await page.addInitScript(() => {
    (window as any).__inlineRan = false;
    (window as any).__cspViolation = false;
    document.addEventListener("securitypolicyviolation", () => {
      (window as any).__cspViolation = true;
    });
  });

  await page.goto("https://app.example.test/security/csp-inline-fixture");

  expect(await page.evaluate(() => (window as any).__inlineRan)).toBe(false);
  expect(await page.evaluate(() => (window as any).__cspViolation)).toBe(true);
});
```

The fixture must contain an inline script setting `window.__inlineRan = true` and a CSP header disallowing that script. Do not use `unsafe-inline` in the fixture. If testing nonces, verify the nonce is freshly generated per response and only scripts granted the nonce run.

### 10.2. Report-Only and enforcing policies

`Content-Security-Policy-Report-Only` is used to observe violations without blocking content yet. Tests must distinguish report-only from enforcing policies. During rollout, verify reports reach the right endpoint, do not contain sensitive data beyond what is necessary, and are not spammed by unrelated resources.

### 10.3. Trusted Types

Trusted Types help protect certain DOM injection sinks in supporting browsers. With `require-trusted-types-for 'script'`, sinks such as `innerHTML` require a `TrustedHTML` value rather than an arbitrary string. This is a DOM XSS risk-reduction layer and does not replace sanitizers and safe DOM APIs.

Example test running only on engines supporting Trusted Types:

```ts
test("Trusted Types rejects a raw string at an HTML injection sink", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "Trusted Types support is checked in Chromium project");
  await page.goto("https://app.example.test/security/trusted-types-fixture");

  const result = await page.evaluate(() => {
    try {
      document.body.innerHTML = "<p>untrusted</p>";
      return "accepted";
    } catch (error) {
      return error instanceof TypeError ? "rejected" : "other-error";
    }
  });

  expect(result).toBe("rejected");
});
```

Do not mark Trusted Types tests as passed on unsupported browsers simply because the test was skipped. Report "unsupported/skipped" separately and maintain equivalent safe DOM handling tests across all target browsers.

## 11. Testing clickjacking and iframe policies

Sensitive pages can set `Content-Security-Policy: frame-ancestors 'none'` or an allowlist of specific ancestors. Tests should attempt to embed the page from a disallowed origin and verify sensitive content is not displayed in the frame.

Example test:

```ts
test("account page cannot be framed by an untrusted site", async ({ page }) => {
  await page.goto("https://attacker.test/frame-lab");

  const protectedFrame = page.frameLocator("iframe#target");
  await expect(protectedFrame.locator("[data-testid='account-balance']")).toHaveCount(0);
});
```

The `frame-lab` fixture embeds `https://app.example.test/account` in an iframe. The app response must return CSP `frame-ancestors 'none'` or a policy disallowing the attacker origin. If the app intentionally renders an error page in the iframe, the test must confirm no account data is present in that document.

Additional tests:

- Allowlisted origins can embed if the product requires it.
- Non-allowlisted origins are blocked.
- Redirects to sensitive pages do not drop the frame policy.
- Legacy `X-Frame-Options` does not conflict unexpectedly with CSP `frame-ancestors`.
- Sensitive action buttons are not overlaid or spoofed by fake UI in app flows.

Do not check only the header string. Confirm the browser actually does not render protected content inside a disallowed frame.

## 12. Testing postMessage and opener isolation

`postMessage` is a legitimate API for communicating between browsing contexts, but messages can be forged or sent to the wrong origin if code uses a wildcard.

Tests should verify:

- The receiver checks `event.origin` and `event.source`.
- Payloads are validated by schema, type, length, and message-type allowlist.
- Messages from disallowed origins do not trigger actions.
- Tokens or secrets are never sent with `targetOrigin: "*"`.
- Popup/opener behavior aligns with COOP and `noopener`.
- When the opener is severed, the application falls back safely instead of assuming `window.opener` always exists.

Bridge test example: open the app and a test popup, send a valid message from an allowed origin, and send a message with the same schema from `attacker.test`; only messages from the valid origin/source are processed. Do not use a string field such as `source: "trusted-app"` as proof of authenticity because an attacker can supply the same value.

## 13. Testing storage partitioning and third-party state

Storage partitioning means the same third-party origin can receive separate storage depending on the top-level site. Tests should use one browser context and two different top-level sites, each embedding the same widget origin.

```text
Top-level site A: https://shop.example.test
  └── iframe https://widget.vendor.test

Top-level site B: https://news.other.test
  └── iframe https://widget.vendor.test
```

The test writes a non-sensitive marker into the iframe's storage on site A, then opens site B and checks whether the marker appears. Expected results depend on the API, browser engine/version, and privacy settings: the browser may partition storage or block the API in a third-party context. Do not enforce one identical expectation across every browser if specification support does not mandate it.

Record:

- Browser/version and privacy settings.
- Top-level site, iframe origin, and storage API tested.
- Whether the API is available, blocked, or partitioned.
- Behavior of standard cookies and CHIPS (`Partitioned`) cookies.
- Whether `document.hasStorageAccess()`/`requestStorageAccess()` is supported and requires user activation/prompts.

Do not use real account data. For partitioning tests, a harmless random marker is enough. Do not auto-grant Storage Access API permissions just to make a test pass; also test the case where the user denies access.

## 14. Testing cache, service workers, and logout

Sensitive responses need appropriate HTTP policies and must not be written into Cache Storage by a service worker unless permitted by the application.

Key test cases:

1. Private APIs return `Cache-Control: no-store`.
2. Test CDNs do not cache session-authenticated endpoints.
3. Service workers do not call `cache.put()` for `/api/private/*`.
4. User A logs out and User B logs into the same browser profile; User A's data does not appear.
5. Back/Forward restore does not display stale data after the session has been revoked.
6. `304` responses are returned only after the server validates the current session and permissions.
7. Offline mode does not serve private data outside approved policies.

Example checking response headers:

```ts
test("private API response is not stored by HTTP caches", async ({ page }) => {
  const responsePromise = page.waitForResponse((item) =>
    item.url().includes("/api/private/profile")
  );
  await page.goto("https://app.example.test/account");
  const response = await responsePromise;

  expect(response.headers()["cache-control"]).toContain("no-store");
});
```

This test only verifies the header on the response the page received. Test CDN cache status and service worker Cache Storage separately. Browser HTTP cache and BFCache are different mechanisms; test logout/back navigation via rendered UI behavior and session revalidation, not only via `Cache-Control`.

## 15. Testing Referrer-Policy and URL leaks

Create a synthetic callback URL containing markers in the query and fragment. Do not use real tokens.

With `Referrer-Policy: no-referrer`, requests from the source page must have no `Referer`. With `strict-origin-when-cross-origin`, cross-origin requests at the same security level receive only the origin, without path/query. Fragments are already omitted from `Referer`, yet JavaScript can still read `location.hash`.

Tests should verify:

- The document's actual response header policy is correct.
- Cross-origin navigation/subresource requests send the right amount of referrer information.
- `document.referrer` on the destination page matches the policy.
- Analytics/error tracking does not collect sensitive `location.href`, query, or fragment values.
- Callbacks clean up the URL after processing and do not log tokens to the console.

Do not conclude a URL is safe just because `Referer` omits fragments. Browser history, same-origin scripts, telemetry, and server logs of request URLs can still retain data.

## 16. Testing MIME types, uploads, and downloads

MIME tests must check both headers and content bytes. A `Content-Type` header sent by the client during upload is not proof of the file's format.

Cases to include:

- JSON APIs return `application/json` and `X-Content-Type-Options: nosniff`.
- Scripts/styles have appropriate MIME types; mismatched types are blocked by the browser when `nosniff` is present.
- Uploaded files with spoofed MIME types are rejected by the server after checking signatures/parsers.
- User-uploaded HTML/SVG does not execute in the application origin.
- Sensitive downloads use `Content-Disposition: attachment` and appropriate cache policies.
- Filenames do not cause header injection or path traversal.
- Archive uploads enforce limits on decompressed bytes, entry count, depth, and processing time.

Browser automation can confirm response headers, download events, and rendered outcomes. Testing archive bombs, parser crashes, and malware scanning requires separate integration tests inside isolated workers/containers with bounded fixtures; do not generate resource-exhausting files in standard CI.

## 17. Testing WebSockets and browser extensions

### 17.1. WebSockets

WebSocket tests should verify:

- Handshakes use only `wss://` in production.
- The server checks `Origin` against an allowlist.
- Sessions are authenticated at handshake time and permissions are checked per channel/action.
- Message schema, size, rate, and close codes are handled properly.
- Reconnect/backoff does not create request loops or replay duplicate actions.
- Tokens are not written into URLs, console output, or logs.

A successful handshake does not prove subsequent messages are valid. Use a fixture server and test messages containing no real data.

### 17.2. Browser extensions

If the product includes an extension, test separately:

- Content scripts run only on granted match patterns.
- Isolated worlds separate globals, yet the DOM is still treated as untrusted input.
- Forged `postMessage`/CustomEvents cannot invoke privileged APIs.
- Service workers verify `sender.id`, URL, tab, and frame.
- Message schemas are narrow, with no arbitrary actions.
- Host permissions and optional permissions follow least privilege.
- The extension does not expose secrets into the DOM, bundle, or web-accessible resources.

Extension tests often require a persistent browser context and browser-specific extension loading; do not assume one Playwright configuration works across Chromium, Firefox, and WebKit. Add manual testing on the browsers where the extension is distributed.

## 18. Browser and environment matrix

Not all browsers ship privacy features at the same time or in the same way. Define your product's support matrix and document which tests are mandatory and which are feature-dependent.

| Category | Chromium | Firefox | WebKit/Safari | Notes |
| --- | --- | --- | --- | --- |
| SOP/CORS | Mandatory | Mandatory | Mandatory | Test real origins; do not substitute direct API requests for browser fetch. |
| Cookie Secure/HttpOnly/SameSite | Mandatory | Mandatory | Mandatory | May differ regarding privacy/tracking protection and third-party contexts. |
| CSP | Mandatory | Mandatory | Mandatory | Verify both enforcement and report-only. |
| Trusted Types | Feature-specific | Feature-specific | Feature-specific | Assert only on supporting engines/versions; track support matrix. |
| Storage partitioning | Per browser policy/version | Per browser policy/version | Per browser policy/version | Record whether APIs are partitioned or blocked. |
| CHIPS | Feature-specific | Feature-specific | Feature-specific | Verify actual support; do not assume global third-party cookies. |
| BFCache | Mandatory | Mandatory | Mandatory | Test `pageshow`/restore and post-logout state. |
| Download behavior | Mandatory | Mandatory | Mandatory | Filenames, prompts, and auto-download policies may differ. |
| Extension | Chromium-based per product | Per product | Per product | Test per specific manifest/API and distribution channel. |

In CI, use pinned browser versions to reduce flaky tests. Outside CI, run a smoke suite against the latest stable releases before release. For privacy features that evolve across browser releases, record results by browser/version and update expected behavior based on official documentation and product requirements.

## 19. Organizing test suites and CI

Split suites by runtime and environmental dependencies:

| Suite | Contents | When to run |
| --- | --- | --- |
| Fast security smoke | Security headers, CORS deny/allow, cookie flags, basic CSP, XSS rendering. | Every pull request. |
| Browser integration | CSRF forms, frame policy, referrer, cache/logout, MIME/downloads. | Significant pull requests or nightly. |
| Cross-browser | Chromium, Firefox, WebKit on core tests. | Nightly and pre-release. |
| Privacy/partition | Third-party cookies, CHIPS, Storage Access API, partitioned storage. | Nightly or browser compatibility cycle. |
| Manual/controlled | Permission prompts, extensions, privacy settings, certificates, and UX. | Pre-release or on policy changes. |

CI principles:

- Use dedicated test domains and trusted HTTPS certificates.
- Never call production APIs or use production credentials.
- Each test creates independent state; clean up users, cookies, files, and jobs.
- Do not run tests in parallel if they share the same account or mutable resources.
- Use retries only for flaky infrastructure, never to mask security failures.
- Keep traces/screenshots bounded; sanitize before storing or sharing.
- Record browser/version, commit, build ID, and test fixture version in reports.
- Distinguish `passed`, `failed`, `skipped`, and `unsupported`; do not treat skipped as passed.
- Test failures caused by browser policy must include explanatory logs and links to expected behavior.

## 20. Avoiding false positives and flaky security tests

Security tests easily flake if they depend on timing, prompts, networking, or profile state. Ways to reduce noise:

- Wait on specific conditions using locators/responses/events instead of fixed `waitForTimeout()`.
- Use a fixture server with controllable response headers and latency.
- Use separate test accounts per worker.
- Specify cookie domain, path, `SameSite`, and `Secure` accurately.
- Do not rely on a Console message whose wording varies across browser versions when you can test actual behavior.
- For CORS, assert both the promise outcome and server request logs to distinguish browser blocks from network failures.
- For CSP, check that the script sentinel did not run and the violation event/report occurred.
- For iframes, assert protected content is not displayed; do not merely assert the header exists.
- For storage partitioning, determine feature support beforehand and accept that "blocked" differs from "partitioned".
- For downloads, wait for the download event and inspect filename/status; do not assume a file was saved just because the click handler ran.

A test failing because the fixture server is down is not proof of an application vulnerability. Reports must distinguish product failures, environment failures, and unsupported features.

## 21. Reporting test results

Each finding should include:

- Security invariant name.
- Browser engine/version, OS, and relevant configuration.
- Build/commit and environment.
- Preconditions and test account/tenant fixture.
- Minimal reproduction steps.
- Expected and actual results.
- Sanitized evidence: status/headers, console category, request ID, assertion output.
- Severity/impact and scope.
- Other browsers/versions tested and their results.
- Remediation guidance along with regression tests to add.

Do not include cookies, `Authorization` headers, tokens, passwords, signed URLs, personal data, or sensitive response bodies in reports. Traces, HARs, screenshots, and videos must be handled as artifacts that may contain credentials. Use test markers and request IDs instead of real values.

## 22. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking headers only with unit tests | Unknown whether browsers/CDNs enforce the policy properly. | Add browser tests over HTTPS and verify actual behavior. |
| Using `APIRequestContext` to conclude on CORS | Bypasses browser JavaScript enforcement. | Use `fetch()` from a page with a specific origin. |
| Testing only one browser | Misses differences in cookies, privacy, storage, and navigation. | Run a browser engine/version matrix matching support levels. |
| Using `localhost` for all cross-site tests | Does not fully model site and cookie behavior. | Use dedicated test domains, HTTPS, and trusted certificates. |
| Testing CSRF with `Lax` cookies and assuming tokens were checked | The browser may withhold cookies so the request fails auth, not CSRF defense. | Use a fixture that sends cross-site cookies to test token/Origin checks independently. |
| Checking only the CSP header string | The header may be overwritten or the browser may not enforce as expected. | Assert the script is blocked and the violation is recorded. |
| Treating skipped tests as passed | Unknown whether the feature went untested on that engine. | Report skipped/unsupported separately and maintain fallback tests. |
| Sharing sessions across tests | Tests become order-dependent and mask cross-account bugs. | Use isolated contexts and separate account fixtures. |
| Storing traces/HARs without controls | Leaks cookies, tokens, or personal data in CI artifacts. | Use synthetic data, limit artifacts, sanitize, and keep retention short. |
| Retrying all security tests | Vulnerabilities/flaky behavior get masked by subsequent runs. | Investigate root causes; retry only for classified infrastructure faults. |

## 23. Hands-on lab

Create a staging lab with hosts `app.example.test`, `api.example.test`, `attacker.test`, and `widget.vendor.test`. Use HTTPS, two test accounts, and synthetic data.

1. Configure Playwright to run Chromium, Firefox, and WebKit with pinned browser versions.
2. Write tests proving the attacker page cannot read cross-origin documents or API responses without a CORS allowlist.
3. Write credentialed CORS tests for different-origin same-site app/API; verify preflight methods/headers.
4. Log in a test user, verify session cookie security attributes, and ensure it cannot be read via `document.cookie`.
5. Send a cross-site form POST from the attacker origin and confirm CSRF token/Origin validation rejects it and state does not change.
6. Submit a benign XSS payload into a comment; confirm it renders as text and the sentinel does not run.
7. Test CSP blocking inline scripts without a nonce; test Trusted Types on supporting engines.
8. Embed the account page inside an attacker iframe and confirm the browser does not display protected content.
9. Verify `Referrer-Policy`, `no-store` responses, logout/account switching, and Back/Forward restore.
10. Test storage partitioning/CHIPS inside a third-party iframe; record clearly whether the browser blocks or partitions state.
11. Test MIME `nosniff`, MIME-spoofed uploads, attachment downloads, and untrusted files.
12. Export sanitized reports/traces, recording browser/version, evidence, skipped tests, and differences requiring handling.

The lab is complete when every security invariant has at least one browser test or a clear explanation of why manual testing is required; tests run independently, are repeatable, use no production data, and prove the browser enforces the intended security boundaries.
