# Cross-browser test

**Cross-browser testing** is the activity of verifying that a web application functions properly and preserves security controls across multiple browsers, engines, versions, and user configurations. In authentication, browser differences can alter how cookies are sent, how redirects are handled, how sessions are stored, how WebAuthn/passkeys interact with authenticators, how third-party storage is restricted, and how users complete MFA or recovery.

A login flow working well on one browser does not prove it is safe on others. For example, `SameSite` cookies can affect cross-site callbacks; browser privacy controls can block third-party cookies; WebAuthn requires matching origins and RP IDs; popups/redirects can be blocked unless initiated by user gestures; and autofill or password managers can alter form behavior. Cross-browser testing must verify both **compatibility** and **consistency of security boundaries**.

This lesson belongs to module **SECURITY_AUTHENTICATION_FUNDAMENTALS**. The module teaches identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery, as well as modeling trust boundaries, defending against phishing, replay, and login abuse, and designing secure authentication flows. Within the **Testing** chapter, this lesson focuses on cross-browser testing for authentication flows.

## 1. Learning objectives

After this lesson, learners can:

1. Build a browser support matrix by engine, version, operating system, and device class.
2. Distinguish cross-browser functional tests, compatibility tests, security regression tests, and visual tests.
3. Test cookie attributes, `SameSite`, storage, session lifecycles, and CSRF across browsers.
4. Test OAuth/OIDC redirects, Authorization Code + PKCE, popups, and callbacks.
5. Test WebAuthn/passkeys, platform/cross-platform authenticators, and origin/RP ID rules.
6. Test password managers, autofill, MFA, and account recovery without weakening policies.
7. Detect differences caused by browser privacy controls, third-party cookie blocking, tracking protection, and private browsing.
8. Design test data, browser profiles, and isolated environments to prevent leaking real credentials.
9. Automate with WebDriver/Playwright or equivalent tools while supplementing with real-device testing.
10. Establish pass/fail criteria, coverage reporting, and browser regression triage processes.

## 2. Why does authentication need cross-browser testing?

The browser is part of the trust boundary. It decides when to send cookies, how to handle redirects, storage permissions, popup behavior, authenticator integration, and how login UIs render. Browsers may run different engines, yet even two browsers sharing an engine can differ in version, policies, extensions, privacy settings, or OS integrations.

Common categories of differences:

- **Cookies:** `SameSite`, `Secure`, `HttpOnly`, `Domain`, `Path`, expiry, cookie prefixes, and cookie limits.
- **Navigation:** top-level redirects, popups, iframes, back/forward cache, redirect URIs, and custom schemes.
- **Storage:** cookie jars, local/session storage, IndexedDB, partitioning, and private browsing.
- **Privacy:** third-party cookie restrictions, tracking prevention, anti-fingerprinting, and storage eviction.
- **WebAuthn:** platform authenticators, roaming security keys, passkey providers, user verification, and conditional UI.
- **Form behavior:** password managers, autofill, input types, validation, virtual keyboards, and focus.
- **Network/security:** TLS behavior, certificate validation, CORS, CSP, mixed content, and service workers.
- **Accessibility:** screen readers, keyboard navigation, zoom, focus order, and error announcements.

Do not assume every difference is an application bug. Some are intentional browser security controls. Testing aims to verify the application stays secure and provides a designed fallback when a browser lacks a capability.

### 2.1. Cross-browser tests vs. cross-device tests

Cross-browser testing focuses on browser/engine/version and how browsers implement the web platform. Cross-device testing additionally covers screen sizes, input methods, OS integration, hardware authenticators, network transitions, and app lifecycles.

Examples:
- Desktop Chrome and desktop Edge may share an engine yet differ in policies/extensions.
- Safari on macOS and Safari on iOS share a brand yet differ in OS environment and lifecycle.
- Chrome on Android may integrate passkeys with Android's credential provider.
- Browsers on iOS are subject to WebKit and OS constraints.

Therefore, the matrix should record browser, engine, version, OS, and device class—not just browser name.

## 3. Building a browser support matrix

Testing every combination of browser/version/device is impossible. Select the matrix based on target users, authentication risk, telemetry, and support policies.

### 3.1. Matrix dimensions

| Dimension | Values to record | Rationale |
| --- | --- | --- |
| Browser | Chrome, Edge, Firefox, Safari, and product-supported browsers | Differences in behavior and release cadence. |
| Engine | Chromium/Blink, Gecko, WebKit | Execution layer for web APIs and cookie/storage behavior. |
| Version | Current stable and versions within support policy | Catch regressions after updates. |
| OS | Windows, macOS, Linux, iOS, Android | Authenticator integration, key stores, browser policies. |
| Device class | Desktop, laptop, tablet, phone | Input, popups, camera, biometrics, and responsive behavior. |
| Profile | Standard, private/incognito, managed profiles | Storage lifetimes and enterprise policies. |
| Privacy mode | Default, strict tracking protection, third-party cookies blocked | Impacts SSO and cross-site flows. |
| Authenticator | Platform passkey, roaming key, password manager, TOTP app | Differing capabilities and auth flows. |
| Network | Normal, high latency, offline/online transitions | Redirects, timeouts, and recovery. |
| Locale/accessibility | Primary locales, keyboard, screen reader, zoom | Ensures login works without introducing security errors. |

### 3.2. Priority tiers

A practical matrix can be divided into:
- **Tier 1:** browsers/versions covering the majority of users and officially supported browsers; run the full critical authentication suite.
- **Tier 2:** important browsers/OSes with lower share; run smoke suites and relevant security regressions.
- **Tier 3:** older browsers or niche environments still within support policy; test capability/fallback and minimum flows.
- **Unsupported:** display compatibility notices and proper upgrade paths; never silently weaken security controls to make them work.

Do not rely on market share alone. A low-share browser used by admins or enterprise environments may merit high priority due to risk.

### 3.3. Example project matrix

| Browser / environment | OS / device | Tier | Focus areas |
| --- | --- | --- | --- |
| Chrome Stable | Windows/macOS desktop | 1 | Password, MFA, OAuth redirect, cookies, passkeys, logout. |
| Edge Stable | Windows managed desktop | 1 or 2 per telemetry | Enterprise SSO, conditional access, cookies, and password manager. |
| Firefox Stable | Windows/macOS/Linux | 1 or 2 per user base | Cookies, storage, redirects, WebAuthn, and privacy controls. |
| Safari Stable | macOS desktop | 1 | ITP/privacy, passkeys, popups/redirects, cookies. |
| Safari on iOS | iPhone/iPad | 1 | Universal links, passkey providers, biometric handoff, app/browser transitions. |
| Chrome on Android | Android phone/tablet | 1 | Passkeys, autofill, secure contexts, app links, and lifecycles. |
| Browser private mode | Desktop/mobile | 2 | Storage lifetimes, cookie restrictions, and clean logout. |
| Browsers with strict tracking protection | Supported browsers/OSes | 2 | Cross-site SSO, third-party storage, and fallbacks. |

This matrix is illustrative. Teams should base tiers on real telemetry, support policies, release channels, and contractual requirements.

## 4. Defining scope and test oracles

Before running tests, define what proves a flow succeeded and what constitutes a security failure.

### 4.1. Test oracle

For authentication, the oracle is not merely “the dashboard page appeared.” Verify:
- The right principal is bound to the session.
- Authentication method and assurance level comply with policy.
- Session/token is created exactly once per semantics.
- Cookie flags and scope are accurate.
- Tokens do not appear in URLs, consoles, logs, or browser storage outside design.
- Redirects go only to registered URIs.
- CSRF protection remains active.
- Logout/revocation causes old credentials to be rejected.
- If a browser lacks a capability, the flow halts safely or uses an approved fallback.
- No account enumeration via content or distinguishable timing outside policy.

### 4.2. Distinguishing functional tests from security regressions

| Test type | Example | Result to check |
| --- | --- | --- |
| Functional | Successful password login | User enters the right account. |
| Compatibility | Cookies stored and sent properly in Safari | Session works per policy. |
| Security regression | Cookie missing `HttpOnly` | Test must fail. |
| Protocol | OAuth callback with valid `state` and PKCE | Code exchanged for the right transaction. |
| Negative | Unregistered redirect URI | Request rejected. |
| Recovery | Third-party cookies blocked | Recovery/login stays on a designed secure flow. |
| Accessibility | MFA dialog usable via keyboard/screen reader | Focus, labels, and error announcements accurate. |

A passing functional test cannot substitute for a security regression test. For example, login succeeding with an unnecessary `SameSite=None` cookie is still a regression that must be caught.

## 5. Testing cookies and sessions across browsers

Cookies are one of the biggest sources of divergence in web authentication.

### 5.1. Verifying `Set-Cookie`

For each Tier 1 browser, inspect login responses and refresh/session endpoints:
- Authentication cookies have `Secure`.
- Sensitive cookies have `HttpOnly`.
- `SameSite` matches the flow and is not relaxed unnecessarily.
- `Domain` is omitted when host-only cookies are needed.
- `Path` matches scope without being treated as authorization.
- `Max-Age`/`Expires` align with policy; server-side expiry remains enforced.
- `__Host-` or `__Secure-` prefixes are used correctly where conditions are met.
- No duplicate cookie names across overlapping scopes causing parser ambiguity.
- No session identifiers in URLs or fragments.

Do not merely read headers using an HTTP test client. Verify that browsers actually store the cookie and transmit it on subsequent requests per browser behavior.

### 5.2. `SameSite` and cross-site navigation

Test scenarios:
1. User visits the app directly.
2. User opens the app from a link on another site.
3. OIDC redirects from RP to OP and back.
4. Callback via top-level GET or POST depending on response mode.
5. Login popup if supported by the product.
6. Embedded/iframe flows if present and allowed by policy.
7. Third-party cookies blocked or partitioned.
8. Strict tracking protection enabled.

Do not assume `SameSite=Lax` behaves identically across all callback types. Browsers can handle top-level navigations, POSTs, and iframes differently. Test against actual response modes and supported browser versions. If a flow requires cross-site cookies, identify exactly which cookies need `SameSite=None; Secure` and why.

### 5.3. Cookie expiry, restarts, and private browsing

Verify:
- Session cookies lack client-side expiry yet server-side idle/absolute timeouts remain enforced.
- Persistent cookies expire per `Max-Age`/`Expires`.
- Browser restarts or session restores do not resurrect expired server-side sessions.
- Private/incognito mode does not share cookies with normal profiles.
- Closing private windows may wipe storage; apps must not rely on that as a revocation mechanism.
- Client-deleted cookies still leave old copies rejected server-side after logout.
- Modified cookie domain/path cannot cross session boundaries.

### 5.4. Session rotation and logout

After login, MFA step-up, or credential changes, verify session IDs rotate per policy. After logout:
- Responses clear cookies matching exact name/path/domain scope.
- Server-side sessions are revoked.
- Replaying old cookies is rejected.
- Back/forward navigation does not display cached sensitive data.
- Logging out one device does not accidentally revoke other devices if policy supports independent sessions.
- Caches/service workers do not serve account data post-logout.

## 6. Testing OAuth 2.0 and OpenID Connect

OAuth/OIDC often redirects across multiple origins and browser contexts, requiring thorough testing of navigation, cookies, `state`, `nonce`, and PKCE.

### 6.1. Authorization Code + PKCE

Test:
- Authorization requests include `state`, `nonce` (if OIDC), and PKCE challenge.
- PKCE method uses `S256` per policy.
- Callbacks accept only registered redirect URIs.
- `state` binds to the browser transaction and is one-time use.
- Authorization codes are exchanged at the right issuer's token endpoint.
- Code verifiers never appear in URLs, logs, or telemetry.
- Replayed codes or mismatched `state` are rejected.
- Closing tabs/popups or restarting the browser mid-flow does not leave old callbacks acceptable.
- Browser privacy settings do not drop transaction cookies without a safe fallback.

### 6.2. Redirects, popups, and openers

Popups may be blocked unless triggered directly by a user gesture. Cross-Origin-Opener-Policy or browser privacy behavior can affect cross-window communication. Test:
- Popups open after real clicks/taps.
- When popups are blocked, the UI offers a safe top-level redirect path.
- `window.opener` is never trusted as an authentication channel without origin/message checks.
- `postMessage` validates origin, message schema, and transaction ID.
- Never use wildcard target origins for sensitive data.
- Callbacks never pass tokens via URLs or `postMessage` to untrusted origins.
- Opening multiple tabs does not let one transaction's state overwrite another's.

### 6.3. SSO and third-party cookie restrictions

Some legacy SSO integrations rely on cookies in iframes or third-party contexts. Browsers may block third-party cookies or restrict storage. Test:
- Top-level redirect flows.
- Silent authentication/iframes if still supported.
- Storage partitioning and third-party cookie blocking.
- Logout across RP/OP.
- Callbacks when a user holds multiple accounts at the IdP.
- Behavior when the OP session persists after the RP session logs out.

When browsers block third-party cookies, apps must display clear login/redirect steps or use supported flows. Never tell users to disable browser protections as a standard workaround; never widen cookie domains or weaken CSRF protections just to keep iframes working.

## 7. Testing WebAuthn and passkeys

WebAuthn requires testing both browser APIs and authenticator/platform integrations.

### 7.1. Core conditions

- Pages run in a secure context (HTTPS; localhost has development exceptions depending on browser).
- RP ID is valid and within origin scope.
- Origin is verified accurately server-side.
- Challenges are random, bound to transactions, and one-time use.
- Servers verify `clientDataJSON`, challenge, origin, RP ID hash, signature, and user verification per policy.
- Credential IDs and public keys are stored for the right accounts.
- Avoid logging assertions containing sensitive data or raw credential responses unnecessarily.

### 7.2. Authenticator types

| Authenticator | Tests |
| --- | --- |
| Platform authenticator | On-device passkey, biometrics/PIN, user verification, account selection. |
| Roaming security key | USB/NFC/Bluetooth if supported by browser and OS; PIN/touch. |
| Synced passkey | Credential providers, account sync, and device-change behavior. |
| Cross-device authentication | QR/handoff and verifying the right relying party. |
| No authenticator available | Clear message and registered fallback without automatically dropping strong auth. |

Not every browser/OS supports the same authenticator types or conditional UI. Test capability detection and graceful fallbacks. Never use user-agent sniffing as a security mechanism; feature detection and server-side verification decide.

### 7.3. Negative WebAuthn tests

- Wrong origin.
- RP ID mismatch.
- Expired or replayed challenge.
- Invalid signature or non-existent credential ID.
- Required user verification unmet by authenticator.
- User cancels or closes browser prompt.
- Credential revoked/deleted mid-flow.
- Callback directed to wrong tab or transaction.
- Browser lacks WebAuthn support or API disabled by policy.

Expected result is server rejection of invalid assertions, safe event logging, and no session creation. UI may offer other registered methods per policy.

## 8. Testing passwords, autofill, and MFA

### 8.1. Password forms and password managers

Test:
- Proper `autocomplete` semantics, e.g., `username`/`current-password`/`new-password`.
- Input types and labels do not confuse password managers into filling wrong fields.
- Password pasting works; never block pasting arbitrarily.
- Autofill does not populate hidden fields or wrong fields.
- Form submission does not send passwords via query strings.
- Passwords never appear in consoles, analytics, DOM snapshots, or screenshot artifacts.
- Error messages do not reveal account existence outside policy.
- Keyboards/virtual keyboards do not obscure submit buttons or MFA controls.

Password manager behavior varies across browsers and extensions. Never rely on external extensions to prove security; test both built-in browser password managers and manual entry.

### 8.2. MFA

For TOTP:
- Entering a valid code within the time window.
- Wrong, expired, and used codes per replay policy.
- Clock skew within supported bounds.
- Resend/attempt rate limits.
- Never log OTPs or write them to browser telemetry.

For push:
- Challenge pending, approve, deny, timeout, and duplicate notifications.
- Rejecting approvals from other transactions.
- UI accurately displays numbers/challenge context if number matching is used.
- Browser refresh/back does not infinitely spawn new challenges.

For email/SMS:
- Never treat successful delivery as authentication success.
- Links/codes expire and are one-time use per policy.
- Deep links/callbacks match origin and transaction.
- Never put secrets into referrers, analytics, or URL logs.

### 8.3. Step-up authentication

Test sensitive actions such as changing recovery email, adding passkeys, exporting data, or changing roles:
- Current browser holds a valid session with an old `auth_time`.
- Policy requires step-up.
- Successful step-up elevates assurance and session/token context by design.
- Failed/canceled step-up does not perform the action.
- Other tabs do not automatically receive elevated privileges unless sharing the same transaction/session semantics.
- Browser back does not replay committed actions.

## 9. Storage, privacy controls, and browser lifecycles

Browser privacy controls can change state persistence across origins and sessions. Tests must reflect realistic user configurations.

### 9.1. Storage APIs

Test behavior of:
- Cookies.
- `sessionStorage`.
- `localStorage`.
- IndexedDB.
- Cache Storage/service workers.
- `BroadcastChannel` or `storage` events if used for tab synchronization.
- Partitioned storage where applicable.

Never store long-lived bearer tokens in web storage merely for convenience. If the application uses a BFF, the browser should hold a protected session cookie while the backend manages OAuth tokens. Even then, XSS can still call same-origin APIs; CSP, output encoding, authorization, and CSRF defenses remain essential.

### 9.2. Private browsing and storage eviction

Test:
- Storage cleared upon closing private profiles.
- IndexedDB/cookies hitting size limits or eviction.
- Browser restarts mid-enrollment or mid-recovery.
- Multiple open tabs firing storage events.
- Storage write failures or quota exceeded.
- User clearing site data while signed in.

When storage is lost, apps should transition to a signed-out state or safe recovery, never fabricating fake sessions from cached UI data.

### 9.3. Tracking protection and third-party cookie blocking

Test under:
- Default privacy settings.
- Strict tracking prevention.
- Blocked third-party cookies.
- Browsers with storage partitioning.
- Enterprise managed browser policies.

Record capabilities and behaviors without excessive device fingerprinting. Never require users to disable privacy features as a general login condition. If SSO flows need adaptation, prefer top-level redirects and safe transaction state.

## 10. CORS, CSP, TLS, and browser security policies

Cross-browser testing must also inspect web platform security policies:
- CORS permits exact origins/methods/headers; credentialed requests never use wildcard origins.
- CSP restricts scripts, frames, form actions, `connect-src`, and trusted origins.
- `frame-ancestors` or `X-Frame-Options` prevents clickjacking per policy.
- HSTS and HTTPS; zero mixed content.
- Valid certificate chains, matching hostnames, and expiry checked.
- `Referrer-Policy` reduces leakage of URLs holding sensitive data.
- `Permissions-Policy` restricts unnecessary APIs.
- `Cross-Origin-Opener-Policy`/`Cross-Origin-Embedder-Policy` if used; verify popup/OIDC impact.
- Service worker scopes and caches do not expose account data after logout.

Never pass browser flags disabling same-origin policy, certificate validation, or web security to force tests green. Run tests close to real user environments; when mocking dependencies, mock at controlled boundaries while keeping the browser security model intact.

## 11. Accessibility and localization of authentication UI

An authentication flow that cannot be completed due to keyboard/focus bugs is still a quality failure. Test:
- All fields, buttons, dialogs, and errors have accessible names/roles.
- Keyboard-only navigation follows a logical tab order.
- Focus moves into MFA/passkey dialogs and returns appropriately when closed.
- Errors are announced to screen readers.
- Color alone is never used to indicate errors or states.
- 200% zoom and text scaling do not obscure buttons/OTP inputs.
- RTL, locales, and number/date formatting do not break OTP/TOTP inputs.
- Mobile virtual keyboards do not cover critical content.
- Timeouts announce warnings and offer safe continuation paths.
- Recovery codes can be copied/pasted, without keeping secrets on the clipboard longer than needed if controls exist.

Accessibility testing must not be treated separately from security: users unable to complete MFA may be pushed toward weaker recovery paths if UX is poorly designed.

## 12. Automation strategy and manual testing

No single tool covers every browser/authenticator. Combine automation, CI browser matrices, real devices, and exploratory testing.

### 12.1. Automation

Tools may include:
- Playwright for browser automation across multiple engines/browser projects.
- WebDriver/Selenium for matching browser/driver ecosystems.
- BrowserStack/Sauce Labs or equivalent device farms for cloud devices/browsers.
- Native iOS/Android tests when flows hand off between apps and system browsers.
- Contract/API tests for issuers, token endpoints, and session services.

Automation excels at repeatable regressions: cookie flags, redirect validation, CSRF, login/logout, form behavior, and negative tests. Capabilities such as biometric prompts, roaming security keys, synced passkeys, and enterprise browser policies may require real hardware/devices or dedicated managed environments.

### 12.2. Browser profile isolation

Each test should use a separate browser context/profile:
- Never use personal profiles holding real cookies or passwords.
- Create dedicated test accounts and credentials for the environment.
- Destroy contexts after tests.
- Never share storage state across unrelated tests.
- Disable unnecessary extensions in baselines; run separate tests with extensions/managed policies if within support scope.
- Retain redacted screenshots/videos/traces; never store passwords, OTPs, or tokens in artifacts.
- Restrict access to CI artifacts.

### 12.3. Example Playwright project matrix

~~~typescript
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/auth",
  projects: [
    {
      name: "chromium-desktop",
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "firefox-desktop",
      use: { ...devices["Desktop Firefox"] },
    },
    {
      name: "webkit-desktop",
      use: { ...devices["Desktop Safari"] },
    },
  ],
  use: {
    baseURL: process.env.AUTH_TEST_BASE_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
});
~~~

This is a starter configuration example. Pin Playwright versions and browser binaries in CI. WebKit projects do not fully replace Safari on Apple devices; passkey/OS integration tests require real Safari/OS when within support scope. Trace/screenshot artifacts may contain sensitive data; use test credentials, redaction, and access controls.

### 12.4. Example verifying cookie flags

~~~typescript
import { test, expect } from "@playwright/test";

test("session cookie has required security attributes", async ({ page, context }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill(process.env.AUTH_TEST_USER!);
  await page.getByLabel("Password").fill(process.env.AUTH_TEST_PASSWORD!);
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page).toHaveURL(/dashboard/);

  const cookies = await context.cookies();
  const session = cookies.find((cookie) => cookie.name === "__Host-sid");

  expect(session).toBeTruthy();
  expect(session?.secure).toBe(true);
  expect(session?.httpOnly).toBe(true);
  expect(session?.sameSite).toBe("Lax");
  expect(session?.domain).not.toContain("example.test");
  expect(session?.path).toBe("/");
});
~~~

Tests must adjust labels, cookie names, and expected `SameSite` to match the application. For `__Host-`, browsers must enforce prefix rules; beyond cookie APIs, inspect response headers to confirm `Domain` is absent. Never print cookie values into test output. Use CI secret injection, never commit credentials into repositories.

### 12.5. Example testing logout/replay

~~~typescript
test("revoked session cookie is rejected after logout", async ({ page, context, request }) => {
  await signInWithTestAccount(page);

  const cookies = await context.cookies();
  const session = cookies.find((cookie) => cookie.name === "__Host-sid");
  expect(session).toBeTruthy();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/login/);

  const response = await request.get("/api/account", {
    headers: {
      Cookie: "__Host-sid=" + session.value,
    },
  });

  expect([401, 403]).toContain(response.status());
});
~~~

This example illustrates a replay test in an isolated test environment. In real suites, keep tokens/cookies out of reports or traces. Replay requests must use test cookies and verify server-side sessions are revoked; merely checking that the browser cookie disappeared is insufficient.

## 13. Managing test data and environments

Authentication tests need synthetic yet production-like credentials:
- Dedicated test accounts per role, tenant, and assurance level.
- Random passwords; never reuse personal passwords.
- Passkeys/test authenticators provisioned in the appropriate test environment.
- MFA test providers with protected sandboxes or test-only seeds.
- OAuth/OIDC sandbox issuers with dedicated redirect URIs.
- Short token TTLs, revoked/reset after tests.
- Test data cleaned via audited admin APIs.
- Never use production accounts/tokens in browser automation.
- Never write credentials into test fixtures, snapshots, consoles, or CI artifacts.

Segregate environments along trust boundaries. Never grant untrusted pull requests access to production secrets. Never expose authentication-bypass test endpoints in production. If MFA or IdP mocks are needed, enable them solely in isolated test environments and verify they cannot be activated from production configurations.

### 13.1. Deterministic tests and clocks

Time-dependent tests include:
- Access token expiry.
- TOTP time windows.
- Session idle/absolute timeouts.
- Recovery link expiry.
- WebAuthn challenge timeouts.

Use controllable clocks in services/test harnesses where possible; never alter the OS clock of shared CI runners. For TOTP, use test seeds and clock fixtures in sandboxes. For browser cookie expiry, verify server-side expiry separately since browser clocks and cookie engines may differ.

### 13.2. Network conditions

Simulate:
- High latency.
- Request timeouts.
- Connection resets.
- Offline then online transitions.
- Slow redirect responses.
- Token endpoint 429/5xx.
- Delayed MFA provider responses.
- Browser tabs closed mid-callback.
- Duplicate callbacks or out-of-order callbacks.

Ensure tests distinguish server-committed responses from responses lost on the network. For refresh token rotation, a timeout does not mean the request went unprocessed; never automatically retry old tokens expecting success.

## 14. Authentication test matrix

The table below provides a baseline for teams to select from based on risk and support scope.

| Group | Test case | Expected result |
| --- | --- | --- |
| Login | Valid password | Logs into right account, new session created. |
| Login | Wrong password | Generic failure, no account existence leaked. |
| Login | Disabled account | Rejected per policy, no session created. |
| Cookie | Missing `Secure` | Security regression fails. |
| Cookie | Missing `HttpOnly` | Security regression fails for session cookies. |
| Cookie | Wrong `SameSite` for flow | Compatibility/security test fails. |
| Cookie | Unnecessarily broad `Domain` | Scope test fails. |
| Session | Session ID not rotated after login | Security regression fails. |
| Session | Old cookie replayed after logout | Server rejects. |
| Session | Idle/absolute expiry | Server rejects even if browser still sends cookie. |
| CSRF | POST missing token | Rejected. |
| CSRF | Cross-site form submit | No unauthorized state mutation occurs. |
| OAuth | `state` mismatch | Callback rejected. |
| OAuth | Wrong PKCE verifier | Code exchange fails. |
| OAuth | Unregistered redirect URI | Authorization server rejects. |
| OAuth | Popup blocked | Safe top-level redirect fallback available. |
| OAuth | Multi-tab login | Transactions do not overwrite or mix states. |
| OIDC | Issuer/nonce mismatch | ID token/callback rejected. |
| SSO | Third-party cookies blocked | Flow uses supported fallback or clear notice; no bypass. |
| Passkey | Wrong origin/RP ID | Assertion rejected. |
| Passkey | Challenge replay | Assertion rejected. |
| Passkey | Required user verification unmet | No session created. |
| Passkey | No authenticator | Enrolled fallback used or safe halt. |
| MFA | Wrong/expired/replayed OTP | MFA does not complete. |
| MFA | Push deny/timeout | Never counted as success. |
| MFA | Challenge spam | Rate limits/cooldowns and alerts per policy. |
| Recovery | Expired or used link | Rejected. |
| Recovery | Private mode loses state | Recovery requires a safe new transaction. |
| Storage | `localStorage`/IndexedDB cleared | App transitions safely; no fake session created. |
| Privacy | Strict tracking protection | Does not widen cookie scope beyond design. |
| Browser lifecycle | Back/forward after logout | Cached sensitive account data not exposed. |
| Accessibility | Keyboard/screen reader MFA | Completable and errors understandable. |
| Network | Token endpoint timeout | Does not replay old refresh tokens against semantics. |
| Security headers | Broken CSP/CORS/HSTS | Regression tests catch. |
| Logging | Tokens/passwords in console/traces | Test fails; artifacts must be redacted. |

## 15. Evaluating results and handling regressions

A test report should record:
- Test ID, requirements, and related risks.
- Browser name, engine, version, OS, and device class.
- Profile/privacy settings and authenticator type.
- App build, environment, issuer, and policy version.
- Outcomes, timestamps, durations, and failure categories.
- Redacted screenshots/traces when needed.
- Severity, reproduction steps, and owner.

Defect classification:
- **Functional regression:** users cannot complete valid flows.
- **Security regression:** browser-specific behavior weakens or bypasses controls.
- **Compatibility issue:** unsupported capability lacks proper fallback.
- **Environment/test issue:** provider sandbox, test data, or CI browser binary defect.
- **Intermittent/flaky:** timing, races, or network; root cause must be found rather than retrying until green.

Security regressions can be severe even when occurring on only one browser. For instance, cookies unexpectedly sent cross-site or unchecked callback states are security vulnerabilities, not cosmetic bugs.

### 15.1. Release gates

A release may require:
- All Tier 1 smoke and critical auth tests pass.
- Zero unresolved critical/high security regressions.
- Cookie/header/redirect contract tests pass.
- Passkey/MFA tests pass on defined supported environments.
- Logout/revocation tests pass.
- Browser version matrix is up to date.
- Flaky tests have owners and do not mask failures.
- Test artifacts are redacted.
- Unsupported browser behaviors have approved notices and fallbacks.

Never use an aggregate pass rate to hide a critical security bug. One failing CSRF test on Safari cannot be offset by hundreds of passing visual tests on Chromium.

## 16. Practice exercise: Cross-browser testing for StudyHub

**Context:** StudyHub has a web app and an admin portal. Users sign in with passwords or passkeys; instructor/admin accounts require MFA for sensitive actions. The web app uses session cookie `__Host-sid`, OIDC SSO with an external IdP, and the Course API. Users log in across Chrome, Edge, Firefox, Safari desktop, and Safari/Chrome mobile. Some browsers enable strict tracking protection or block third-party cookies.

### 16.1. Tasks

Design a cross-browser test plan:
1. Define the browser/engine/version/OS/device support matrix and tiers.
2. Select full suites, smoke suites, and manual hardware tests.
3. Verify cookie flags, host-only scope, `SameSite`, and server-side session expiry.
4. Test OAuth/OIDC redirects, `state`, `nonce`, PKCE, and multiple tabs.
5. Test passkeys on platform authenticators, roaming keys, and unsupported browsers.
6. Test password managers/autofill, TOTP, push MFA, and recovery.
7. Test third-party cookie blocking, private browsing, and storage partitioning.
8. Test logout, cookie replay, back/forward cache, and service workers.
9. Test CORS, CSP, HSTS, popups, and `postMessage` origin validation.
10. Test accessibility and localization.
11. Define test data, secret injection, redaction, and artifact retention.
12. Set release gates and regression triage procedures.

### 16.2. Sample test run table

| Browser | Version | OS/device | Privacy mode | Auth method | Result | Issue |
| --- | --- | --- | --- | --- | --- | --- |
| Chrome | Stable pinned | Windows desktop | Default | Password + TOTP | Pending | — |
| Firefox | Stable pinned | macOS desktop | Strict | OIDC + passkey | Pending | — |
| Safari | Stable pinned | macOS desktop | Default | Passkey | Pending | — |
| Safari | Current supported | iPhone | Default | Passkey + biometric | Pending | — |
| Chrome | Current supported | Android phone | Default | Password manager + TOTP | Pending | — |
| Edge | Managed stable | Windows desktop | Enterprise policy | SSO + MFA | Pending | — |

The table is a recording template; replace `Pending` with results from real test runs. Never mark tests as passed based on browser emulation when real OS authenticators or privacy policies are required.

### 16.3. Acceptance test suite

1. Password login succeeds across all Tier 1 browsers.
2. Wrong passwords do not disclose account existence in the UI.
3. Session cookies carry `Secure`, `HttpOnly`, `SameSite`, and host-only scope per policy.
4. `__Host-` cookies are rejected by browsers if configuration violates prefix rules.
5. Session IDs rotate after login and step-up.
6. Old session cookies are rejected after logout across all browsers.
7. `SameSite` callbacks work across supported OIDC response modes.
8. Third-party cookie blocking does not cause `state`/`nonce`/PKCE bypasses.
9. `state` mismatch, `nonce` mismatch, and PKCE mismatch are all rejected.
10. Blocked popups have a safe top-level redirect fallback.
11. WebAuthn origin/RP ID/challenge are verified server-side.
12. Browsers lacking authenticators do not automatically downgrade assurance.
13. Wrong/expired/replayed TOTP does not complete MFA.
14. Push MFA deny/timeout is never recorded as success.
15. Password manager autofill populates the right fields without exposing passwords.
16. Private browsing does not reuse sessions from normal profiles.
17. Clearing browser storage does not recreate fake sessions.
18. Back/forward cache does not display sensitive data after logout.
19. Cross-site CSRF requests are rejected.
20. CSP/CORS/HSTS and certificate validation work across supported browsers.
21. Keyboard/screen readers can complete login/MFA.
22. Network timeouts during token refresh do not replay old refresh tokens.
23. Screenshots/traces/consoles contain no raw passwords, OTPs, tokens, or cookies.
24. Browser version updates do not introduce silent security regressions.

### 16.4. Self-assessment questions

1. Why does authentication need cross-browser testing rather than testing a single browser?
2. How do browser engine, browser version, and OS/device differ?
3. Why must `SameSite` behavior be tested by callback type?
4. How can third-party cookie blocking affect SSO?
5. How does WebAuthn depend on origin, RP ID, and challenges?
6. Why must passkeys be tested on real devices?
7. What fallback should blocked popups use to stay secure?
8. Why does checking only that a cookie disappeared from the browser fail to prove safe logout?
9. How do you test refresh token timeouts without accidentally replaying old tokens?
10. Why do private browsing and normal profiles need separate browser contexts?
11. What data must never appear in screenshots, traces, or consoles?
12. How do you determine tiers and release gates based on risk?
13. Why should browser privacy protections never be disabled to make tests pass?
14. When a browser lacks a capability, which fallbacks are permitted?

**Completion criteria:** Learners can build a browser support matrix, test authentication protocols and browser behaviors across supported engines/OSes, detect security regressions caused by cookies/redirects/storage/WebAuthn, manage test credentials safely, and make risk- and evidence-based release decisions.

## 17. Common design mistakes

- **Testing only on Chromium:** misses WebKit/Gecko and differing privacy behaviors.
- **Recording only browser names:** failing to pin versions, OSes, and devices prevents reproducing bugs.
- **Using user-agent sniffing for security:** error-prone and fails to prove capabilities.
- **Testing only happy paths:** misses state mismatches, replays, timeouts, and browser privacy settings.
- **Relaxing `SameSite` or `Domain` to make SSO work:** widens cross-site/cross-subdomain exposure.
- **Disabling tracking protection:** masks compatibility bugs and diverges from real environments.
- **Using embedded WebViews arbitrarily for login:** weakens trust boundaries and SSO integration.
- **Checking only post-login UI:** skips cookies, tokens, principals, and server-side sessions.
- **Mocking passkeys everywhere:** skips platform authenticator/OS integrations.
- **Using personal profiles in CI:** risks leaking cookies/passwords and causes flaky tests.
- **Saving unredacted traces/screenshots:** turns artifacts into credential stores.
- **Retrying flaky tests indefinitely:** hides real races or regressions.
- **Checking only client-side cookie deletion:** fails to prove server-side session revocation.
- **Ignoring back/forward caches/service workers:** account data can remain visible after logout.
- **Skipping keyboard/accessibility testing:** traps users and pushes them toward weaker fallback paths.
- **Aggregating all browsers into one pass rate:** conceals security bugs occurring on a single engine.
- **Not testing browser updates:** new releases can alter cookie/privacy/WebAuthn behavior.
- **Not isolating test accounts:** parallel tests can contaminate each other's sessions/tokens.

## 18. Operating browser compatibility and periodic updates

Browser release cadences are fast; test matrices need regular upkeep:
- Track stable/beta releases of browsers in the support policy.
- Pin binaries in CI for reproducible results.
- Run smoke suites on new browser releases before traffic expands.
- Run security regressions when browsers change cookie, storage, WebAuthn, or privacy behavior.
- Maintain real devices for passkeys, biometrics, and app/browser handoffs.
- Monitor error telemetry by browser/version while minimizing user identifiers.
- Assign owners to each browser tier and establish deprecation processes for unsupported versions.
- Document unsupported browsers/OSes and approved fallbacks.
- Review extensions/enterprise policies if user groups run managed devices.
- Retest after changing IdPs, cookie policies, CSP, SDKs, or auth libraries.

Running the full suite on every commit is unnecessary if cost is prohibitive. Run fast smoke tests on pull requests, critical security suites on schedules or pre-release, and the full device matrix on release candidates. However, changes to auth/cookies/redirects/WebAuthn must trigger tests matching the impact scope.

## 19. References and further reading

- **MDN Web Docs — Browser compatibility data (BCD):** tracks web API support and behavior across browsers/versions.
- **Playwright documentation:** browser projects, contexts, tracing, and test isolation.
- **WebDriver specification:** standardized browser automation.
- **Web Authentication: An API for accessing Public Key Credentials (WebAuthn):** origin, RP ID, challenges, and authenticator behavior.
- **RFC 8252 — OAuth 2.0 for Native Apps:** external user-agents and native app redirect flows.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** securing OAuth flows and tokens.
- **OpenID Connect Core:** authorization responses, `state`, `nonce`, and token validation.
- **OWASP Web Security Testing Guide:** testing sessions, authentication, authorization, and client-side behavior.
- **OWASP ASVS:** verification requirements for authentication, sessions, CSRF, and security configuration.
- **MDN — Cookies / SameSite:** cookie attributes and browser behavior.
- **Apple Platform Security / passkeys documentation:** passkey and authenticator integration on Apple platforms.
- **Android Credential Manager documentation:** passkey/password credential selection on Android.

During implementation, verify against current browser versions and documentation. Compatibility data assists planning, not substituting for testing on real browsers/OSes. Any changes to cookies, redirects, passkeys, or privacy behavior must be retested against the product's support matrix.

**Conclusion:** Cross-browser testing for authentication must prove that the exact same security policy holds across supported browsers, engines, versions, and devices. Test matrices must span cookies/`SameSite`, OAuth/OIDC redirects, PKCE, WebAuthn/passkeys, MFA, storage, privacy controls, logout, accessibility, and network failures. Automation catches repeatable regressions; real browsers/OSes verify authenticator and privacy integrations. Release decisions must rest on per-browser evidence and never ignore a security regression simply because other browsers passed.
