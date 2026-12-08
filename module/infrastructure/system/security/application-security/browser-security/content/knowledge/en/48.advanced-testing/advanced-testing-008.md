# Cross-browser test

Cross-browser testing verifies that a web application preserves its security requirements across the browsers, engines, versions, and platforms supported by the product. The same web standard can be implemented with differences in update timing, privacy policies, third-party storage, device permissions, and API lifecycles. Passing a test on Chrome is not sufficient to conclude the application is safe on Firefox or Safari.

This lesson belongs to module <code>SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY</code>, focusing on security boundaries between the browser, origin, cookies, and web applications. Test cases connect directly to the Same-Origin Policy (SOP), CORS, and isolation mechanisms; they also verify how CSP, Trusted Types, and security headers support XSS, CSRF, and clickjacking defenses across different browser environments.

## Objectives

After this lesson, you will be able to:

- Build a test matrix across browser engines, browsers, versions, operating systems, and privacy configurations.
- Distinguish browser implementation differences from security flaws in the application.
- Test security invariants of SOP, CORS, cookies, CSP, iframe sandboxing, `postMessage`, storage, and service workers.
- Automate the same test suite across Chromium, Firefox, and WebKit using Playwright.
- Supplement testing on real browsers and physical devices when emulated environments do not fully reflect production behavior.
- Record reproducible results accompanied by sufficient evidence to pinpoint root causes.

## 1. What does cross-browser testing verify?

Each browser has multiple layers to distinguish:

- **Browser:** the product installed by users, such as Chrome, Edge, Firefox, or Safari.
- **Browser engine:** the component processing HTML, CSS, JavaScript, and many platform policies. Common engines include Chromium/Blink, Firefox/Gecko, and WebKit.
- **Version:** the browser and engine versions at the time of testing.
- **Platform:** Windows, macOS, Linux, Android, or iOS.
- **Configuration:** private mode, third-party cookie blocking, tracking policies, granted permissions, extensions, and enterprise policies.
- **Execution context:** standard tab, iframe, popup, webview, or in-app embedded browser.

Multiple browsers may share the same engine yet still differ in permission UIs, default configurations, update mechanisms, OS integrations, and privacy policies. Therefore, testing by brand name alone is insufficient; record the actual engine and configuration.

Security cross-browser testing focuses on **observable security outcomes**. For example, cross-origin pages must not read private DOM; CORS responses must be exposed only to valid origins; cookies must be sent only in policy-compliant contexts; iframes must be restricted strictly per sandbox; scripts blocked by CSP must not execute. Console messages, exception wording, dialog presentation, or timing may differ across browsers.

Do not require every browser to emit identical error messages or UI. Define the security behavior the application must uphold, then verify each engine with appropriate assertions.

## 2. Building a browser matrix

### Scoping by risk

Start with the list of browsers and versions the product officially supports. A baseline matrix typically includes:

| Group | Representative environment | Purpose |
|---|---|---|
| Chromium desktop | Current stable Chrome or Edge | Verify primary flows on the Chromium engine |
| Firefox desktop | Current stable Firefox | Verify the Gecko engine and distinct policies |
| Safari desktop | Real Safari on macOS | Verify WebKit inside the Safari product |
| Chromium mobile | Chrome on Android or supported Android devices | Verify viewport, permissions, and mobile policies |
| Safari mobile | Safari on supported iOS/iPadOS | Verify WebKit on Apple devices |
| WebView | Android WebView or WKWebView if embedded apps are used | Verify container and host app policies |

Playwright can run Chromium, Firefox, and WebKit projects. Playwright's WebKit build is helpful for catching many engine differences, but should not be treated as a full replacement for release Safari on macOS or iOS. For products supporting Safari, perform at least one verification pass on real Safari. If the application runs inside a WebView, test the exact WebView and supported OS versions.

For each engine, test the latest stable version and the minimum version committed to by the product. Beta or preview builds can be added for critical security flows to detect breaking changes early. You do not need to run every combination of version, device, and setting on every build; select combinations based on risk and user prevalence.

### Configuration dimensions to record

| Dimension | Example values | Why record |
|---|---|---|
| Browser and engine | Chrome/Chromium, Firefox/Gecko, Safari/WebKit | Defines implementation scope |
| Version | Current version, minimum version | Detects policy shifts or missing APIs |
| Operating system | Windows, macOS, Android, iOS | System permissions and platform integrations may differ |
| Third-party cookies | Allowed, blocked by default, exceptions | Impacts embedded login flows and tracking |
| Privacy mode | Normal profile, private/incognito | May alter storage and data lifetime |
| Device permissions | Granted, denied, prompt, policy-blocked | Affects camera, microphone, clipboard, geolocation |
| Extensions/policies | Clean profile, enterprise profile | May interfere with requests or permissions |

Keep a clean profile as a baseline. When investigating bugs, create additional profiles matching the exact privacy policy or extension needed to reproduce. Do not mix results from extension-loaded profiles with clean-profile results.

### Reducing combinations while preserving coverage

Do not multiply every configuration dimension together into a massive matrix. Take a risk-based approach:

1. Run the security smoke suite on all three primary engines after every major change.
2. Run platform-specific cases on the real operating systems and devices the product supports.
3. Prioritize combinations affected by changes to third-party cookies, permissions, storage partitioning, or service workers.
4. Use pairwise testing for lower-risk configuration dimensions.
5. Re-run all related cases whenever changing CSP, CORS, cookies, authentication, iframes, or login flows.

Explicitly document which combinations were tested and which were not. Never extrapolate Chrome desktop results to all mobile browsers.

## 3. Preparing a safe test environment

### Create team-controlled origins

Use dedicated test hosts, such as:

| Role | Example origin | Data or behavior |
|---|---|---|
| Main application | <code>https://app.example.test</code> | Account pages and mock private marker |
| API | <code>https://api.example.test</code> | Endpoint with CORS allowlist |
| Trusted portal | <code>https://portal.example.test</code> | Client permitted to read the API |
| Untrusted page | <code>https://attacker.test</code> | Attempts cross-origin access |
| Embedded content | <code>https://preview.example.test</code> | Sandboxed iframe and preview |
| Test HTTP host | <code>http://legacy.example.test</code> | Mixed content or HTTPS redirect cases |

Hosts must point to a local/QA environment controlled by the team. Use HTTPS with browser-trusted certificates when testing `Secure` cookies, service workers, the Permissions API, or secure context behavior. Create HTTP endpoints only when testing specific scenarios such as mixed content or HTTPS upgrades.

Lab data must be synthetic. Create markers such as <code>APP-PRIVATE-MARKER-001</code>, mock cookies, and dedicated test accounts. Never put production tokens, real session cookies, or personal data into test fixtures.

### Keep fixtures deterministic

Each fixture should have deterministic, easily observable behavior:

- CORS endpoint returns the same mock payload; only the allowlist varies per test case.
- Preflight endpoint supports exact required methods and headers.
- CSP page has one inline script expected to be blocked and one external allowed script to observe the outcome.
- Sandboxed iframe has a dedicated marker, route, and fixed set of sandbox tokens.
- Cookie endpoint logs whether a request carried the cookie without logging cookie values.
- Service worker has an explicit cache version and a route to check controller state.
- Every test can create and clean up its own data.

Do not depend on an external website as a fixture. External website policies can change and make results irreproducible.

### Pin execution conditions

Before comparing results, confirm:

- All browsers hit the exact same build and fixture data.
- Clocks, timezones, and login states do not alter outcomes.
- Caches, service workers, and storage are freshly created or cleaned per test workflow.
- HTTPS certificates are valid; do not enable options that ignore certificate errors to mask configuration issues.
- Requests and responses are observable in Network or server logs.
- Every run logs browser, engine, version, operating system, and privacy configuration.

Use a dedicated browser context for each test or test group. This prevents cookies, `localStorage`, IndexedDB, and service workers from an earlier case from skewing subsequent cases.

## 4. Testing security invariants across browsers

### Origin and Same-Origin Policy

Create a page on <code>attacker.test</code> embedding a page from <code>app.example.test</code>. Attempt to read markers in the application's DOM and storage. The expected result is that scripts on another origin cannot read that data. Repeat with a same-origin page to confirm the fixture works.

Test at least these cases:

- Same scheme, host, and port, different path: same origin.
- Different scheme, host, or port: cross-origin.
- Different subdomains: cross-origin, even when same-site.
- Sandboxed iframe without <code>allow-same-origin</code>: document has an opaque origin.
- Popup or window opened from another origin: accesses only properties permitted by SOP.

Do not compare exact exception wording across browsers. You may verify that the read operation was denied and record the exception name if present, but the primary assertion must describe data access rights.

### CORS and preflight

CORS must be tested on both allowed and denied paths:

| Test case | Expected result |
|---|---|
| Allowlisted origin, valid response | JavaScript can read the response per configuration |
| Origin not in allowlist | JavaScript cannot read the response |
| Preflight requests disallowed method/header | Browser does not send the main request after preflight fails |
| Simple request needs no preflight, response not exposed | Server may receive the request; JavaScript still cannot read the response |
| Credentials combined with wildcard origin | Browser refuses to expose response per CORS rules |
| Server reflects arbitrary Origin | Test catches unsafe allowlist configuration |
| Response varies by Origin | Cache handles <code>Vary: Origin</code> properly when needed |

Distinguish **request sent** from **response read by JavaScript**. CORS primarily governs whether the browser exposes responses to scripts. A simple request can still reach the server even when scripts cannot read the response. Therefore, for side-effecting endpoints, check server logs and data state too; never assume a request did not happen merely because <code>fetch()</code> rejected.

CORS error messages in the Console can differ across Chromium, Firefox, and WebKit. Verify preflight status, main request, response headers, and body readability rather than matching a single error string.

### Cookies and privacy policies

Test cookies in the following contexts:

- Host-only cookies and cookies with a `Domain` attribute.
- <code>Secure</code>, <code>HttpOnly</code>, <code>Path</code>, and expiration.
- <code>SameSite=Strict</code>, <code>Lax</code>, and <code>None; Secure</code>.
- Top-level navigations, fetch requests, and cross-site iframes.
- Normal profiles, private modes, and third-party cookie blocking settings.
- Partitioned cookies if the product uses them and target browsers support them.

Browsers may enforce third-party cookie restrictions by default or via distinct tracking prevention mechanisms. Accordingly, clarify which flows the product must support: top-level login, iframe login, SSO, redirect checkout, or embedded content. Write expectations per product policy and supported browsers; do not assume every browser sends cookies inside cross-site iframes.

Use a test endpoint that records whether cookies appeared in requests. Never log cookie values into logs or reports. For `HttpOnly` cookies, verify JavaScript cannot read them via <code>document.cookie</code> while the browser still attaches them to valid requests.

If a flow requires third-party cookies yet browsers block them by default, test the top-level login fallback or alternative mechanism designed by the product. Never disable browser protections to force a test to pass.

### CSP, Trusted Types, and security headers

For each browser, verify returned headers and enforcement behavior:

- Does <code>Content-Security-Policy</code> block inline scripts, external script sources, and frames per intended policy?
- Does <code>Content-Security-Policy-Report-Only</code> log violations without blocking content?
- Does <code>frame-ancestors</code> prevent the page from being embedded by unauthorized origins?
- Is <code>X-Frame-Options</code> configured appropriately for legacy browsers or systems requiring support?
- Is <code>X-Content-Type-Options: nosniff</code> sent on responses needing protection?
- Does <code>Referrer-Policy</code> restrict referrer data as required?
- Is Trusted Types enforced on supporting target browsers?

Do not check only whether headers appear in Network. Verify actual behavior: unauthorized scripts do not run, unauthorized frames do not display application content, and violations are reported per the configured mechanism.

Trusted Types support varies across browsers. If the application relies on it, include support conditions in the matrix and define safe behavior when the API is absent. Feature detection can tell whether the API exists; it does not replace testing that dangerous sinks are protected. Do not rely solely on Trusted Types to defend against XSS across all browsers.

CSP Console messages are not a stable interface for assertions. Use markers, requests, DOM state, and CSP reports as evidence.

### Iframe sandbox and postMessage

For iframes, test the exact same set of URLs and sandbox tokens across all engines:

- Scripts inside the iframe gain no capabilities beyond the granted tokens.
- Opaque-origin sandboxed documents cannot have their DOM directly accessed by the parent page.
- Forms, popups, downloads, and navigations work only when corresponding tokens allow them.
- Toggling <code>allow-same-origin</code> produces the expected origin difference.
- The parent page accepts messages only from the expected origin and expected window.

For <code>postMessage</code>, listeners must verify <code>event.origin</code>, <code>event.source</code>, and the structure of <code>event.data</code>. Test messages from unknown origins, other same-origin windows, malformed payload types, and payloads with extra fields outside the schema.

Opaque origins may serialize to the string <code>null</code>. Do not use this string alone as an allowlist because many distinct opaque-origin documents serialize the same way. Record behavior per browser and design communication channels suited to the sandbox.

### Storage and service workers

Test isolation and lifecycle of:

- <code>localStorage</code> and <code>sessionStorage</code> by origin and browsing context.
- IndexedDB and Cache API.
- Service worker registration, activation, controller, and updates.
- Storage in third-party iframes and private mode.
- Data persistence across reloads, tab closures, or new contexts.

Some privacy policies partition storage by top-level site or restrict storage in third-party contexts. Test the exact context your product uses. Do not assume data inside an iframe is always shared with a top-level tab.

Service workers require a secure context in standard web environments. When automating, wait on actual events or states such as <code>navigator.serviceWorker.ready</code> and <code>navigator.serviceWorker.controller</code>; avoid fixed sleeps because installation and activation timing varies across runners.

### Permissions API and secure context

Camera, microphone, geolocation, notification, and clipboard permissions depend on browser, OS, user gesture, HTTPS origin, and device management policies.

Test states handled by the product: `granted`, `denied`, `prompt`, and unsupported API. Do not compare pixels or exact phrasing of permission prompts across browsers; those UIs are managed by the browser or OS. Confirm the application handles API results properly and halts sensitive operations when permission is denied.

Some permissions work only in secure contexts or require direct user interaction. Document those conditions in the fixture. If automation grants permissions via a tool-specific API, mark that as a pre-granted permission test; a manual test pass is still needed for real prompts and denials on physical devices.

### Mixed content and navigation

Use an HTTPS fixture referencing an HTTP resource to test mixed content. Confirm the resource is blocked or upgraded according to browser policy and product configuration. Verify HTTP-to-HTTPS redirects, final destination URLs, and post-redirect security headers.

For these cases, record the entire request chain in Network. Do not conclude based solely on the final page rendering; a subresource, script, or API request may have been blocked.

## 5. Automating with Playwright

Playwright provides projects for Chromium, Firefox, and WebKit. A basic configuration can run the same test suite across all three engines:

~~~ts
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/security",
  timeout: 30_000,
  expect: {
    timeout: 5_000
  },
  use: {
    baseURL: "https://attacker.test",
    ignoreHTTPSErrors: false,
    trace: "retain-on-failure",
    screenshot: "only-on-failure"
  },
  projects: [
    {
      name: "chromium",
      use: { browserName: "chromium" }
    },
    {
      name: "firefox",
      use: { browserName: "firefox" }
    },
    {
      name: "webkit",
      use: { browserName: "webkit" }
    }
  ]
});
~~~

The hosts in this example must be configured in the test environment to resolve cleanly to the fixtures. Never enable <code>ignoreHTTPSErrors</code> in regular security tests; if certificates are invalid, fix the environment or write a dedicated test case for certificate errors.

### SOP check example

The current page runs on <code>attacker.test</code> while the iframe loads a document from <code>app.example.test</code>:

~~~ts
import { test, expect } from "@playwright/test";

test("cross-origin page cannot read the private marker", async ({ page }) => {
  await page.goto("/fixtures/iframe-check");

  const result = await page.evaluate(async () => {
    const frame = document.createElement("iframe");
    frame.src = "https://app.example.test/fixtures/private-marker";
    document.body.append(frame);

    await new Promise<void>((resolve, reject) => {
      const timeout = window.setTimeout(() => {
        reject(new Error("iframe load timeout"));
      }, 5_000);

      frame.addEventListener("load", () => {
        window.clearTimeout(timeout);
        resolve();
      }, { once: true });
    });

    try {
      return frame.contentWindow?.document
        .querySelector("#private-marker")
        ?.textContent ?? "missing";
    } catch (error) {
      return error instanceof DOMException ? error.name : "unexpected-error";
    }
  });

  expect(result).toBe("SecurityError");
});
~~~

This case confirms cross-origin pages cannot read the marker. Add a same-origin positive case to ensure the marker exists and the selector is valid. In real suites, include timeouts and log URLs to avoid confusing fixture or network failures with SOP behavior.

### Unexposed CORS response check example

A page running on an origin outside the allowlist calls an API with credentials:

~~~ts
test("untrusted origin cannot read the API response", async ({ page }) => {
  await page.goto("/fixtures/cors-check");

  const result = await page.evaluate(async () => {
    try {
      const response = await fetch("https://api.example.test/private", {
        credentials: "include"
      });

      return {
        readable: true,
        status: response.status
      };
    } catch {
      return {
        readable: false
      };
    }
  });

  expect(result.readable).toBe(false);
});
~~~

This test only asserts that JavaScript cannot read the response. It does not prove the server never received the request. For side-effecting endpoints, check server logs or server state to determine whether the request reached the server. Also create a positive case from <code>portal.example.test</code> to verify allowlisted origins can read the expected response.

### Checking CSP using markers

Create a fixture returning header <code>Content-Security-Policy: default-src 'self'; script-src 'self'</code>. In HTML, place an inline script that alters a marker variable and an allowed same-origin external script that reads the marker and writes the result to a visible element. Expected result: the inline script is blocked, the external script runs, and it confirms the marker remained unchanged.

This tests real behavior instead of depending on Console message strings. You can attach console and pageerror listeners to aid debugging, but never rely on them as the sole assertion.

### Test organization and state isolation

- Use a fresh browser context for each test requiring clean cookies or storage state.
- Create per-test mock data and clean up after completion.
- Use dedicated routes or endpoints per CORS/CSP policy so results are easy to interpret.
- Wait on real events such as `load`, `response`, `controllerchange`, or DOM state instead of arbitrary sleeps.
- Save traces, screenshots, and request/response metadata on test failures.
- Tag tests by security area so affected groups can be run rapidly.

Never treat a passing test on Chromium as justification to skip Firefox and WebKit. The project's goal is to run the same assertion suite on every engine.

## 6. Verification on real browsers and physical devices

Automation shortens feedback loops but does not emulate every policy of release browsers. Manual or real-device verification is needed when test cases involve:

- Safari on macOS/iOS and release WebKit policies.
- Third-party cookies, tracking prevention, and storage partitioning.
- Browser- or OS-managed permission dialogs.
- Camera, microphone, geolocation, clipboard, and user gestures.
- WebViews or in-app embedded browsers.
- Downloads, popups, navigations, and OS integrations.
- Enterprise policies or extensions affecting requests.

When testing Safari, record the Safari version and OS version. When testing WebView, record the WebView or host app version. When testing mobile, confirm tests actually run on real hardware or an appropriate cloud device lab; desktop viewport emulation does not represent all mobile policies.

Test profiles must have their configurations documented. If testing third-party cookie blocking, run both the default profile and a profile with that configuration enabled, then document the differences.

## 7. Analyzing discrepancies across browsers

When a test fails on only one browser, investigate in order:

1. **Verify environment:** are browser, version, engine, OS, URL, certificates, and fixtures as expected?
2. **Verify state:** were cookies, storage, service workers, permissions, and caches initialized cleanly?
3. **Observe requests:** was the request sent, was there a preflight, where did redirects go, and what were the response headers?
4. **Observe behavior:** was the DOM readable, did scripts execute, were cookies sent, were messages processed?
5. **Classify root cause:** fixture bug, configuration difference, unsupported API, browser policy change, or application bug?
6. **Reproduce:** re-run on a clean profile and another version of the same engine to determine scope.

Do not use User-Agent sniffing as a default fix. When feature checks are needed, use feature detection and define a safe fallback. When a browser lacks support for an API, the application must handle that state per product requirements; never inadvertently bypass security controls.

Never lower security protections just to make all browsers produce identical results. If one browser enforces a stricter policy that breaks an application flow, adjust the design or interaction flow while preserving security invariants.

### Misleading conclusions to avoid

| Observation | Conclusion to avoid | Proper verification |
|---|---|---|
| Console shows a CORS error | Request definitely did not reach the server | Check Network and server logs |
| Cookie missing from iframe request | CORS blocked the cookie | Check `SameSite`, third-party cookies, and request context |
| Playwright WebKit passes | Real Safari definitely passes | Run an additional pass on release Safari |
| Permission dialog looks different | Permission API is broken | Check API state and application behavior |
| A browser lacks Trusted Types | All XSS controls can be skipped | Verify fallbacks and output handling |
| Test passes in normal profile | Test also passes in private mode | Run dedicated privacy profiles and configurations |

## 8. Sample cross-browser test matrix

The table below is a template adaptable to supported features and browsers:

| ID | Category | Scenario | Expected result |
|---|---|---|---|
| CB-01 | SOP | Cross-origin page reads application DOM | Blocked |
| CB-02 | SOP | Same-origin page reads test marker | Allowed |
| CB-03 | CORS | Allowlisted origin reads API | Allowed per configuration |
| CB-04 | CORS | Non-allowlisted origin reads API | Response not exposed |
| CB-05 | CORS | Preflight requests disallowed header | Main request is not executed |
| CB-06 | Cookie | `HttpOnly` cookie | JavaScript cannot read; matching requests still send cookie |
| CB-07 | Cookie | Cross-site iframe with third-party cookies blocked | App handles missing-cookie state safely |
| CB-08 | CSP | Unauthorized inline script | Script does not execute |
| CB-09 | CSP | Unauthorized origin embeds page | Frame blocked per policy |
| CB-10 | Trusted Types | Supporting browser with policy enabled | Sinks protected per policy |
| CB-11 | Sandbox | Iframe lacks `allow-same-origin` | Document has opaque origin |
| CB-12 | postMessage | Message from untrusted origin or source | Listener rejects |
| CB-13 | Storage | Storage on different origin or top-level site | No data leaks out of scope |
| CB-14 | Service worker | Secure-context page registers worker | Worker operates per expected lifecycle |
| CB-15 | Permissions | User denies device permission | App halts permission-dependent action and notifies clearly |
| CB-16 | Mixed content | HTTPS page loads disallowed HTTP resource | Resource is not used in violation of policy |

For each case, record browser/engine/version, OS, profile configuration, source and target URLs, mock login state, related requests/responses, expected result, actual result, and evidence. Clearly mark which cases have not yet been run on real devices.

## 9. Reporting cross-browser bugs

A good report contains enough detail for others to reproduce in the exact environment:

| Field | Information to record |
|---|---|
| Bug ID | Unique ID and linked test case |
| Browser | Name, version, and engine |
| Platform | Operating system, version, and device if applicable |
| Configuration | Profile, permissions, third-party cookies, extensions, or policies |
| Fixture | Build, URL, and mock data |
| Reproduction steps | Specific, repeatable actions |
| Expected | Security invariant that must hold |
| Actual | Observed behavior |
| Evidence | Trace, Network, headers, server logs, redacted screenshots |
| Scope | Single browser, single engine, or multiple environments |
| Impact | Exposed data, unauthorized action, or broken legitimate flow |

When attaching traces or screenshots, redact cookies, tokens, personal information, and account data. Never write secrets into test output. If a discrepancy cannot be reproduced, record the conditions tested and mark it inconclusive rather than assuming the bug is fixed.

## 10. Practice

Build a lab with three origins:

- <code>https://app.example.test</code> containing a private marker and mock account page.
- <code>https://api.example.test</code> providing an endpoint with a CORS allowlist.
- <code>https://attacker.test</code> containing a cross-origin test page.

Run the test suite on Chromium, Firefox, and WebKit using Playwright. Then select a real Safari release if the product supports Safari.

Complete these tasks:

1. Verify that a page on <code>attacker.test</code> cannot read the marker in the DOM of <code>app.example.test</code>.
2. Verify that non-allowlisted origins cannot read API responses; use server logs to check whether the request reached the server.
3. Verify that allowlisted origins read responses strictly per CORS configuration.
4. Check `HttpOnly` and `SameSite` cookies in top-level navigations and cross-site iframes.
5. Verify CSP blocks inline scripts and prevents unauthorized origins from embedding the page.
6. Verify sandboxed iframes and `postMessage` listeners reject untrusted sources.
7. Record any differences in storage, service workers, or permissions if the product uses those features.

Complete a results table with columns: browser/engine/version, platform, configuration, test ID, expected, actual, evidence, and status. Re-run failing cases on a clean profile to distinguish application bugs from leftover state from prior runs. Finally, clear markers, cookies, and mock data from browser contexts.

## Key takeaways

- Cross-browser testing must verify security invariants across all browsers and platforms the product supports.
- Record engine, version, operating system, and privacy configuration; browser name alone is insufficient to describe an environment.
- Chromium, Firefox, and WebKit form a solid automation engine set, though Playwright WebKit does not completely replace release Safari or real WebViews.
- Test both permitted and blocked paths for SOP, CORS, cookies, CSP, sandboxing, storage, and permissions.
- CORS does not guarantee a request never reaches the server; cookies and CORS are distinct mechanisms.
- Differences in Console messages or permission UIs are not automatically security vulnerabilities.
- Use team-controlled fixtures, mock data, isolated profiles, and reproducible evidence.
- When a browser lacks support for an API, the application needs a safe fallback per product requirements.
