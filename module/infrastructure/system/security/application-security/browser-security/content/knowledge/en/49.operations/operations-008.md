# Browser compatibility

Browser compatibility in security operations is the process of ensuring an application maintains its security properties across the browsers, versions, operating systems, and embedded environments that real users use. A security header configured properly on the server does not guarantee identical behavior across every browser. An API may be unsupported, partially supported, disabled by privacy settings, or behave differently inside WebViews and enterprise browsers.

Therefore, operations must know which security features are supported per client group, test behavior in real browsers, choose bounded fallbacks, and monitor changes after every upgrade. The goal is to maintain consistent protection without breaking legitimate user flows.

In this module, browser compatibility directly relates to the Same-Origin Policy, CORS, cookies, CSP, Trusted Types, security headers, service workers, the Reporting API, and isolation mechanisms. These mechanisms span multiple layers: some are enforced by the browser, some require server configuration, and some are JavaScript APIs. No single check can prove that all of them work.

## Why is browser compatibility a security operations concern?

Differences between browsers can affect security in several ways:

- **Unsupported APIs:** an application relies on a DOM or storage protection API that older browsers lack.
- **Varying support:** the same header or directive may have different levels of support across versions and engines.
- **Default differences:** cookies, privacy controls, tracking prevention, third-party storage, and resource loading policies can differ by browser or user settings.
- **Embedded environments:** WebViews, in-app browsers, kiosks, and enterprise devices may run older engines or versions than standalone browsers.
- **Version changes:** a browser update can alter how cookies, CSP, popups, storage, certificates, or cross-origin requests are handled.
- **Organizational configurations:** extensions, enterprise policies, TLS inspection proxies, and endpoint security software can cause behaviors that developers do not see on personal machines.

Do not merely ask "Does the page open?". Also ask: is the policy enforced, what data is sent, which cookies are attached, which scripts are allowed to run, can the page be embedded improperly, and does a fallback accidentally weaken protection?

## Building a supported browser matrix

A compatibility matrix is an operational document recording which clients are supported, priority levels, and verified security controls. The matrix should be based on actual usage data, business requirements, and application risk level.

An initial matrix might include:

| Client group | Examples | How to test |
|---|---|---|
| Chromium desktop | Chrome, Edge, and organization-approved Chromium builds | Test on the current stable version and the lowest supported version |
| Firefox desktop | Firefox Release and ESR if used by the organization | Check CSP, cookies, CORS, storage, and popup behavior |
| Safari on macOS | Safari on supported macOS versions | Check cookies, Intelligent Tracking Prevention, storage, and WebKit behavior |
| Mobile browsers | Chrome Android, Firefox Android, Safari iOS | Check viewport, cookies, navigation, permissions, and background lifecycle |
| WebView or in-app browsers | Android WebView, WKWebView, and embedded in-app browsers | Identify engine/version, host app configuration, and native bridges |
| Enterprise browsers | Policy-managed browsers or browsers running on VDI/kiosks | Check enterprise policies, proxies, extensions, and update cycles |

You do not need to support every browser or every version. Clearly publish minimum versions, supported client groups, transition periods, and how unsupported clients are handled. For administrative applications or sensitive data, you may require browsers with specific security features and deny sensitive flows if requirements are not met.

The matrix should record at least:

- Browser name, engine, version, and operating system.
- Desktop/mobile form factor, normal/private mode, and embedded environment type.
- Security features supported, tested, or limited.
- Required test cases and latest results.
- Known risks, active fallbacks, and accountable owner.
- Test date, result expiration, and triggers requiring re-testing.

Auto-updating browser versions can quickly make a matrix stale. Tie results to specific versions and re-test upon major browser updates, security header changes, or when telemetry shows a client group starting to fail.

## Distinguishing feature detection from security verification

Feature detection tells you whether an API or property exists, not whether the browser enforces all necessary security behaviors. User agent sniffing based on browser name strings is error-prone because strings can be altered, reduced, or shared across browsers.

Prefer direct capability detection:

~~~javascript
const browserCapabilities = {
  secureContext: window.isSecureContext === true,
  serviceWorker: 'serviceWorker' in navigator,
  trustedTypes: 'trustedTypes' in window,
  reportingObserver: 'ReportingObserver' in window,
  credentialManagement: 'credentials' in navigator,
  crossOriginIsolated: window.crossOriginIsolated === true
};

console.info('Browser capability summary', browserCapabilities);
~~~

This is an example of client-side capability inventory. Do not send raw user agent strings or detailed fingerprints to the server without a clear need. If telemetry is needed, collect only the minimal required feature flags and versions, with appropriate notice and retention limits.

For security headers, inspect responses and browser behavior rather than relying solely on JavaScript API checks. For example, `frame-ancestors` is enforced by the browser upon receiving a response; checking whether `window` has a property does not prove the header was sent. Similarly, SameSite cookies must be tested via actual requests, and CORS must verify both preflights and responses.

A three-layer verification process:

1. **Configuration check:** confirm the server sends the correct headers, cookie attributes, and policies.
2. **Behavior check:** confirm the browser permits or blocks the exact actions in a test fixture.
3. **Operational check:** confirm real flows work across versions and devices in the support matrix.

## CSP compatibility and XSS defenses

CSP is delivered via response headers and enforced by the browser. Support for directives, nonces, hashes, `strict-dynamic`, reporting, and newer CSP features can vary across engines and versions. When deploying a policy, do not assume every client understands the exact same directive set.

Operational steps to take:

- Use `Content-Security-Policy-Report-Only` to observe the new policy across target browser groups before enforcing.
- Test enforced CSP on each client group; confirm legitimate scripts still run and unauthorized scripts are blocked.
- Prefer nonces or hashes for necessary inline scripts; never add `'unsafe-inline'` or `'unsafe-eval'` just to make legacy browsers work.
- Check `frame-ancestors`, `base-uri`, `object-src`, `form-action`, `connect-src`, `worker-src`, and any directives the application uses.
- Maintain bounded compatibility fallbacks for older clients, while explicitly assessing the missing protection level.

`X-Frame-Options` can be retained as a compatibility layer for older browsers in simple cases like `DENY` or `SAMEORIGIN`, alongside CSP `frame-ancestors` for supporting browsers. However, `X-Frame-Options` cannot flexibly express a list of multiple ancestor origins. If the application needs embedding by multiple partners, do not broaden the policy to everyone just to support one legacy browser; define which embedding flows can be supported and the residual risks.

Trusted Types is a mechanism to reduce DOM XSS risk by controlling data entering dangerous sinks. Support for Trusted Types varies across browsers. Feature detection such as `'trustedTypes' in window` only indicates API presence. You must test the CSP directive `require-trusted-types-for 'script'`, created policies, and actual sinks. If a browser lacks support, the application must still use text APIs, proper sanitizers, template controls, and avoid assigning untrusted data to `innerHTML` or similar sinks. Polyfills cannot turn a browser lacking native enforcement into an equivalent security boundary.

### Example: testing framing fallbacks

If the application permits embedding by no origin, you can configure both CSP and the compatibility header:

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

Test with a cross-origin fixture page that creates an iframe pointing to the application. Confirm the browser blocks the frame and that the application does not depend on JavaScript detecting that it is framed to protect itself. Headers must be sent on responses for all pages requiring protection, including sensitive routes.

## Cookie compatibility, SameSite, and privacy

Cookies are an area with significant differences across browsers, private modes, and third-party cookie blocking policies. Inspect the attributes emitted by the server and verify whether cookies are actually sent in required requests.

Attributes should be explicitly declared:

~~~http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `Secure` restricts cookies to secure connections.
- `HttpOnly` prevents JavaScript from accessing cookies via `document.cookie`; it does not prevent the browser from sending cookies on matching requests.
- `SameSite` controls cookie transmission in same-site and cross-site contexts. `Strict`, `Lax`, and `None` behave differently.
- `SameSite=None` must be paired with `Secure` in modern browsers enforcing this rule.
- `Path` and `Domain` define cookie scope; do not set `Domain` broader than needed.

Cookie testing should cover login, top-level navigation, cross-site form POSTs, cross-site iframes, OAuth popups, logout, and private browsing modes. A login flow might succeed in one browser and fail in another due to blocked third-party cookies or partitioned storage. Never resolve failures by removing `Secure`, removing `HttpOnly`, or loosening `SameSite` without evaluating CSRF and authentication flows.

Some browsers implement partitioned storage or cookie partitioning under privacy policies. If the application uses `Partitioned` cookies (CHIPS) or embeds third-party content, verify support, attributes, and behavior in each target browser. Do not assume third-party cookies will work merely because the browser accepts the `Set-Cookie` header.

If a feature depends on third-party cookies, consider first-party architectures, controlled redirects, backend-for-frontend patterns, or the Storage Access API when appropriate. The Storage Access API involves user interaction and browser-specific conditions; it is not a way to unconditionally enable cross-site cookie access.

## CORS, Fetch Metadata, and cross-origin requests

CORS is a browser mechanism controlling whether JavaScript can read cross-origin responses. It is not a user authentication mechanism and does not replace server-side authorization checks. Browsers can send simple requests before deciding whether to let JavaScript read the response; thus servers must still protect state-changing operations against CSRF.

When operating CORS, check:

- `Access-Control-Allow-Origin` returns only explicitly allowed origins; do not reflect arbitrary `Origin` values.
- When using credentials, do not use wildcard `*` for `Access-Control-Allow-Origin`; return a specific origin and `Access-Control-Allow-Credentials: true` only when genuinely required.
- `Vary: Origin` is configured properly if responses vary by origin, preventing caches from serving the wrong response across origins.
- `OPTIONS` preflights allow only the required methods and headers; avoid over-permissiveness.
- Cookies and credentials interact properly with `SameSite`, third-party cookie policies, and browser fetch settings.
- CORS errors do not leak data via secondary endpoints or verbose error messages.

Fetch Metadata headers such as `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`, and `Sec-Fetch-User` can give the server additional signals about browser-sent request context. Support and header transmission should be checked per client. If headers are absent, the server must still enforce CSRF tokens, SameSite cookies, appropriate Origin/Referer checks, and endpoint authorization.

Do not treat the browser blocking a CORS response as proof that a request cannot cause side effects. Tests must verify server-side effects, not just `fetch()` outcomes in JavaScript.

## COOP, COEP, CORP, and cross-origin isolation

Cross-origin isolation headers affect relationships between browsing contexts, resource loading behavior, and eligibility for certain sensitive APIs.

| Mechanism | Purpose | Compatibility points to test |
|---|---|---|
| COOP (`Cross-Origin-Opener-Policy`) | Separates browsing context groups to reduce coupling between cross-origin windows | OAuth popups, `window.opener`, new-window logins, and payment flows |
| COEP (`Cross-Origin-Embedder-Policy`) | Requires cross-origin resources to explicitly opt in so a document can achieve cross-origin isolation | Scripts, images, workers, iframes, and third-party resources |
| CORP (`Cross-Origin-Resource-Policy`) | Allows resource owners to specify which cross-origin contexts may load a resource under CORP | Public assets, same-site resources, and CDNs |
| `crossOriginIsolated` | Indicates whether the current document meets cross-origin isolation conditions | Runtime check alongside COOP/COEP headers and dependencies |

Do not enable COOP/COEP site-wide without testing popups and third-party resources. A single change can sever `window.opener`, breaking legacy OAuth callbacks or causing browsers to block CDN scripts/workers lacking proper headers.

If the application needs APIs requiring cross-origin isolation, check `window.crossOriginIsolated` in target browsers and verify response headers on the actual document. If conditions are not met, the application must provide an appropriate alternative flow or selectively disable features depending on that API. Do not assume checking API existence alone is sufficient.

## Service worker and storage compatibility

Service workers require a secure context and vary in support, lifecycle, quota, eviction, and behavior when browsers enter battery-saving modes or background states. Browsers can terminate idle workers; data in Cache Storage or IndexedDB can be evicted under storage pressure or when users clear site data.

Test across target browsers:

- Whether `navigator.serviceWorker` exists and registration succeeds over HTTPS.
- Whether scope, script MIME types, redirects, and `Service-Worker-Allowed` are valid.
- Whether workers activate, intercept fetch events, and control pages per lifecycle rules.
- Whether Cache Storage and IndexedDB respect quotas and handle data eviction gracefully.
- Whether offline fallbacks avoid corrupting API responses or leaking stale session data.
- Whether worker updates remain compatible with older pages and browsers cache scripts as expected.
- Push, Background Sync, and notifications should be tested separately since support and permissions vary by browser, OS, and device.

Do not treat offline caches as durable storage or secret vaults. For critical data, the server remains the primary source of truth; the application must handle cache eviction, denied storage, or fresh browser profiles cleanly.

## Reporting API and observability

The Reporting API, `Reporting-Endpoints`, and `ReportingObserver` vary in support by browser and version. An endpoint receiving no reports does not prove there are no violations. Reports may be unsupported by the browser, delayed, lost offline, or dropped by privacy policies.

Operations should:

- Test the report endpoint across target browsers and verify content types, batching, and schemas.
- Use `ReportingObserver` with feature detection when client-side observation is needed; prevent app errors when the API is absent.
- Maintain direct checks via DevTools and automated tests; never rely on reports as sole evidence.
- Minimize URLs, query strings, source samples, and user data before storing reports.
- Track report rates by browser/version to spot behavioral changes after updates.

If older browsers do not support newer reporting mechanisms, another telemetry mechanism or active testing may be needed. Never weaken CSP enforcement merely because a client subset cannot send reports.

## Progressive enhancement and safe fallbacks

Progressive enhancement is a design approach where core functionality keeps working when an optional API is absent, while enhanced features activate only when the browser meets requirements. For security, clearly distinguish convenience features from mandatory controls.

| Capability type | Handling when unsupported |
|---|---|
| Non-sensitive UI feature | Use a simpler UI alternative or notify of limitations |
| Offline storage API | Fall back to network-only or show unsupported status; do not store sensitive data in weaker alternatives |
| ReportingObserver | Omit client-side telemetry or rely on report endpoints/other monitoring where supported |
| Trusted Types enforcement | Maintain secure coding rules, sanitizers, and sink controls; do not pretend a polyfill provides equivalent enforcement |
| Cross-origin isolation | Selectively disable dependent features if isolation is unavailable; keep remaining secure flows operational |
| Critical CSP directive | Use a verified compatible protection layer or disallow sensitive flows on that client |
| Secure context or WebAuthn | Do not downgrade to weaker authentication flows without dedicated risk assessment and authentication policy |

A safe fallback must be intentionally engineered. If a critical protection mechanism is missing, you may deny the sensitive feature, require a supported browser, or route the user to a server-protected flow. Never silently downgrade to `http`, strip cookie attributes, allow all origins, or enable `'unsafe-inline'` for compatibility.

Polyfills can supply utility APIs, but they cannot create a security mechanism that the browser does not enforce. For example, a JavaScript library cannot replace CSP enforcement or cause the browser to check Trusted Types at every sink if the browser lacks native support.

## Compatibility testing in CI and pre-release

Automation helps catch regressions quickly, but one browser engine does not represent every browser sharing that name or platform. Playwright supports running on Chromium, Firefox, and WebKit; WebKit in Playwright is a Playwright-supplied WebKit build, not a full replacement for testing real Safari on macOS/iOS. Critical flows require additional testing on real browsers and devices.

Example capability inventory in Playwright:

~~~javascript
import { test, expect } from '@playwright/test';

test('records security-related browser capabilities', async ({ page }, testInfo) => {
  await page.goto('/compatibility-check');

  const capabilities = await page.evaluate(() => ({
    secureContext: window.isSecureContext,
    serviceWorker: 'serviceWorker' in navigator,
    trustedTypes: 'trustedTypes' in window,
    reportingObserver: 'ReportingObserver' in window,
    crossOriginIsolated: window.crossOriginIsolated === true
  }));

  console.info({
    project: testInfo.project.name,
    capabilities
  });

  expect(capabilities.secureContext).toBe(true);
});
~~~

This example only collects capabilities and asserts a secure context for the test route. Do not expect every browser to expose every API if the support matrix defines certain features as optional. Instead, map each capability to feature requirements and test the corresponding behavior.

Test layers should include:

1. **Static/configuration tests:** verify response headers, `Set-Cookie`, CSP directives, CORS allowlists, and endpoint configuration.
2. **Browser behavior tests:** test scripts blocked by CSP, rejected iframes, cookies sent per context, CORS blocking response reads, and service workers controlling only valid scopes.
3. **Cross-browser tests:** run tests on Chromium, Firefox, and WebKit; supplement with real Safari, mobile browsers, and WebViews if in support scope.
4. **Regression tests:** re-run after updating browser baselines, frameworks, CDNs, proxies, cookie policies, or security headers.
5. **Manual exploratory tests:** use DevTools on real browsers to inspect popups, redirects, permission prompts, private mode, extensions, and complex login flows.

Do not check only whether tests pass. Record browser/version, operating system, test case, outcome, and relevant console/network errors for comparison across releases.

## Rolling out compatibility changes safely

When a security header or API must change, deploy incrementally:

1. Identify affected features and client groups; check real usage data.
2. Verify support requirements and browser differences using compatibility documentation and testing on target versions.
3. Build test fixtures reproducing both expected behavior and behavior that must be blocked.
4. Deploy to staging or a small client cohort; use Report-Only if the mechanism supports an observation mode.
5. Monitor errors by browser/version, route, and feature; distinguish configuration bugs from out-of-scope clients.
6. Adjust fallbacks within safe bounds and confirm server-side controls remain intact.
7. Expand rollout, version configuration, and prepare rollback if critical functionality is affected.
8. Set a review date for legacy fallbacks; remove them once those client groups no longer require support.

Do not retain legacy compatibility code indefinitely. Fallbacks can become the weakest path if left unmonitored. Every exception must have a rationale, scope, owner, and review deadline.

## Post-release monitoring

Operations must monitor both technical metrics and user experience:

- Login success rates, OAuth callback failures, and authentication errors by browser/version.
- Request block rates caused by CSP, CORS, or resource policies.
- Service worker registration, update, offline fallback, and cache miss errors.
- Storage, quota, permission prompt, and unsupported API errors.
- CSP, deprecation, and intervention reports when browsers send them.
- JavaScript errors, network errors, and routes showing elevated failure rates after a browser update.

When analyzing, use browser information at the minimal required granularity. User agents can be reduced or spoofed; never rely on them as authentication evidence. If grouping is needed, combine application version, detected capabilities, and operational telemetry while respecting privacy policies.

Set alert thresholds against per-client-group baselines. A sudden error spike on mobile Safari after a cookie change warrants different investigation than rising CSP errors on Chromium after a CDN update. During incidents, compare response headers, cookies, network traces, and browser versions before and after the change.

## Browser compatibility operations checklist

- [ ] Maintain a matrix of supported browsers, versions, operating systems, mobile, and WebViews.
- [ ] Every critical security feature has both configuration tests and real behavior tests.
- [ ] Avoid user agent sniffing whenever feature detection can be used.
- [ ] Evaluate CSP and Trusted Types based on actual enforcement capability.
- [ ] Maintain appropriate framing fallbacks without broadening ancestors beyond need.
- [ ] Test cookie `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` across real flows.
- [ ] Test CORS, credentials, preflights, and Fetch Metadata across target browsers.
- [ ] Test COOP/COEP/CORP with popups, OAuth, iframes, and third-party resources.
- [ ] Test service workers, Cache Storage, storage quotas, and offline behavior.
- [ ] Never rely on the Reporting API as the sole source of violation evidence.
- [ ] Run CI across multiple engines and conduct real-browser testing for critical flows.
- [ ] Ensure fallbacks have an owner, rationale, bounds, and review deadline.
- [ ] Maintain telemetry by browser/version and a rollback procedure if regressions occur.

## Self-check questions

1. Why is feature detection insufficient to prove a security header is enforced by the browser?
2. Why should you not loosen CSP or cookie attributes solely to support legacy browsers?
3. When third-party cookies are blocked, which flows need to be re-tested?
4. Why does CORS not replace server-side CSRF protection?
5. How does Playwright WebKit differ from testing real Safari?
6. When a browser does not support Trusted Types enforcement, which defense layers must still be maintained?
7. Why do compatibility fallbacks need an owner and a review deadline?

Browser compatibility is part of continuous security operations. Clearly define supported clients, verify both configuration and behavior across each engine, keep fallbacks within safe limits, and monitor changes after release. Whenever browsers or platforms evolve, your test matrix and support decisions must be updated alongside the application.
