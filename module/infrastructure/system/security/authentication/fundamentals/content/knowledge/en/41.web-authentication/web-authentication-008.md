# Web authentication test

> **Chapter:** Web Authentication  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — covers identity authentication principles from credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, identity federation, and account recovery. Learners learn to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.  
>
> **Focus:** Designing and executing an authentication testing strategy for web applications; verifying login, MFA, passkeys, IdP federation, sessions, logout, and recovery flows; testing trust boundaries across browser, server, and API; evaluating resilience against brute force, credential stuffing, phishing, CSRF, session fixation, replay, and account enumeration.

## Learning objectives

After this lesson, learners can:

1. Define the scope, assets, trust boundaries, and threat model of a web authentication system.
2. Translate security requirements into test cases with preconditions, steps, expected results, and evidence.
3. Test authentication across passwords, MFA, passkeys/WebAuthn, and identity federation.
4. Verify session cookies, session rotation, timeouts, logout, and session revocation.
5. Detect CSRF, redirect validation flaws, account enumeration, brute force weaknesses, and recovery bypasses.
6. Test OIDC/SAML callbacks, `state`, `nonce`, PKCE, issuer, audience, and signature validation.
7. Build automated tests for positive, negative, boundary, concurrency, and failure scenarios.
8. Evaluate security telemetry, auditing, privacy, and incident investigation capabilities.
9. Conduct testing in authorized environments using synthetic accounts and data without collecting real user secrets.
10. Report risks by impact, exploitability, and reproducible evidence.

## 1. What is web authentication testing?

**Web authentication testing** is the practice of verifying that a web application accurately identifies users, accepts valid proof, rejects invalid proof, and securely manages login state throughout the session lifecycle.

Testing involves far more than submitting valid and invalid username/password pairs. A system may handle normal logins properly while failing in secondary flows such as:

- Account creation, activation, and email verification.
- Signing in from a new browser or device.
- Completing MFA or step-up authentication.
- Registering, replacing, and deleting passkeys.
- Password resets and account recovery.
- SSO via OIDC or SAML.
- Session renewal, logout, and revocation.
- Concurrent requests, retries, and network failures.
- Login alerts and authenticator change notifications.

The goal is to prove authentication rules are enforced consistently on the server and supporting components. A UI hiding a button or redirecting to the login page is not proof that the backend invalidated the session.

### Authentication vs. authorization

- **Authentication:** verifies the identity or accessing principal.
- **Authorization:** decides what the principal is permitted to do on specific resources.
- **Session management:** maintains and terminates authenticated state.
- **Identity lifecycle:** manages credentials, identity linking, recovery, suspension, and deprovisioning.

Web authentication tests focus on authentication and sessions, yet must check intersections with authorization because a successful login must never grant privileges beyond policy.

## 2. Scope, assets, and trust boundaries

Before testing, map every component participating in the authentication flow.

~~~mermaid
flowchart LR
    U["User"] --> B["Browser / device"]
    B --> W["Web application / RP"]
    W --> I["Identity Provider"]
    W --> S["Session store"]
    W --> A["Authentication service"]
    A --> C["Credential store"]
    W --> API["Backend API"]
    I --> E["Email / SMS / authenticator"]
    B -. "Cookie / token" .-> W
~~~

### Assets to protect

- Password hashes, passkey public keys, and authenticator metadata.
- MFA seeds, recovery codes, and enrollment secrets.
- Session IDs, refresh tokens, access tokens, and authorization codes.
- OIDC `state`/`nonce`/PKCE verifiers and SAML requests/responses.
- Email/phone recovery channels.
- Account identifiers, tenant memberships, and authentication history.
- Signing keys, TLS certificates, IdP metadata, and trust configurations.
- Audit logs and security events.

### Trust boundaries to verify

- The browser must never be trusted as the source of truth for account status or roles.
- The server trusts sessions/tokens only after verification.
- Callbacks trust only registered issuers and endpoints.
- Email/SMS delivery traverses external channels; possession of message contents is not standalone proof unless properly verified.
- Reverse proxies/gateways have identity headers trusted only when hops and configurations are authenticated.
- Session stores, key stores, and credential databases are high-privilege components.

### Defining scope

Document domains, subdomains, tenants, roles, authentication methods, browsers/devices, environments, and endpoints in scope. Never test against production or real user accounts without explicit approval and a safety plan.

## 3. Threat model and test categories

A useful threat model starts by asking what an attacker can control and which component trusts what data.

| Threat | Objective | Test category |
| --- | --- | --- |
| Password guessing | Guess or retry passwords. | Rate limiting, throttling, lockout, and alerting. |
| Credential stuffing | Reuse breached credentials from elsewhere. | Risk signals, MFA/passkeys, and detection. |
| Phishing/AiTM | Trick users into handing over credentials or sessions. | Origin binding, passkeys, UX, and session response. |
| Account enumeration | Probe whether an account exists. | Response bodies, status codes, timing, and recovery endpoints. |
| Session fixation/theft | Force or hijack a session ID. | Session rotation, cookie attributes, and revocation. |
| CSRF | Use victim's browser to execute unintended actions. | CSRF tokens, `SameSite`, and `Origin` validation. |
| OAuth/OIDC flow abuse | Forge callbacks or mix transactions. | `state`, `nonce`, PKCE, issuer, audience, and redirect URIs. |
| SAML response replay | Reuse an already accepted assertion. | Signatures, `InResponseTo`, conditions, and replay caches. |
| Recovery abuse | Take over accounts via reset or helpdesk. | Single-use tokens, identity proofing, and recovery policies. |
| MFA downgrade | Shift to a weaker factor. | Factor enrollment/removal and step-up policies. |

Not every test applies to every endpoint. Prioritize based on asset value, sensitivity, assurance level, and takeover impact.

## 4. Designing a safe test environment

A well-designed environment detects flaws without impacting real users.

### Test fixtures

Provision synthetic accounts representing:

- Active user with verified email.
- Unactivated user.
- Suspended or disabled user.
- User with a password but no MFA enrolled.
- User with TOTP or test push authenticator.
- User with a test passkey.
- User holding multiple sessions and devices.
- User belonging to another tenant.
- Administrator with scoped privileges.
- Test client/IdP for federation.

Use dedicated test email domains, sandbox phone numbers, or approved internal mailboxes. Never use real user OTPs or recovery codes.

### Data and state

Each test needs known initial state—such as whether a password is set, MFA is enabled, which sessions exist, and tenant assignment. Afterward, restore fixtures to baseline or create disposable test records.

### Environment controls

- Use staging/local environments with sandboxed IdPs and email/SMS sinks.
- Protect test credentials and keep them out of source repositories.
- Disable or restrict outbound email/SMS delivery.
- Maintain separate test tenants and test signing keys.
- Synchronize clocks to verify expiry and skew handling.
- Cap load and concurrency to environment capacity.
- Record build, configuration, and policy versions.

## 5. Test matrix and evidence

A solid test case is repeatable and produces objective outcomes.

| Field | What to record |
| --- | --- |
| Test ID | Unique, stable identifier. |
| Requirement | Security requirement or policy under test. |
| Preconditions | Initial account state, browser, credentials, and session. |
| Steps | Ordered sequence of requests/actions. |
| Expected result | Expected state and response. |
| Actual result | Observed outcome. |
| Evidence | Request ID, redacted response, screenshot, or audit event. |
| Severity | Impact if the test fails. |
| Cleanup | How sessions are revoked, fixtures reset, and test data purged. |

### Positive and negative tests

- **Positive:** valid proof, legitimate flow, eligible user.
- **Negative:** wrong credentials, forged tokens, wrong issuer, missing `state`, or disabled account.
- **Boundary:** tokens near expiry, clock skew, retry thresholds, cookie path/domain edges.
- **Concurrency:** two simultaneous callbacks, concurrent resets, or parallel challenge consumptions.
- **Failure:** IdP timeout, session store outage, email delays, or closing browser mid-flow.
- **Regression:** verifying fixed flaws do not reappear.

Checking only HTTP status `200` is insufficient. Verify the session was properly created, claims/identity were correctly bound, and the backend rejects requests once the session is revoked.

## 6. Testing password-based login

### Positive cases

- Valid username and password for an active account.
- Identifiers in all supported formats.
- Passwords with Unicode, special characters, and boundary lengths.
- Login after completing account activation.
- Login under tenant and authentication method policies.

### Negative cases

- Incorrect password.
- Nonexistent username.
- Unactivated account.
- Suspended/disabled account.
- Reset password or revoked credential.
- Requests missing fields, wrong types, or oversized inputs.
- Inconsistent encoding/normalization.
- Login via legacy endpoints bypassing current policies.

### What must be verified

- No authenticated session created upon authentication failure.
- Responses do not over-disclose account status.
- Passwords never appear in logs, URLs, analytics, or error reports.
- No SQL/stack traces or internal details leak in responses.
- Server enforces published password hashing and policy rules.
- Successful authentication creates a new session or rotates the session ID.
- Login never grants client-supplied roles or tenants.

Never include real passwords in test reports or screenshots. Use fixture secrets only and redact request bodies containing credentials.

## 7. Testing account enumeration and response consistency

Account enumeration happens when attackers infer account existence from responses, status codes, timing, or side effects.

### Endpoints to compare

- Login.
- Forgot password.
- Password reset request.
- Resend activation.
- Email/phone verification.
- MFA enrollment or recovery.
- Username lookup.

### How to test

Use one existing test account and one nonexistent identifier. Send identically structured requests under identical network conditions and compare:

- HTTP status and response schema.
- Messages, error codes, and response lengths.
- Redirect behavior.
- Response timing across multiple samples.
- Email/SMS side effects and UI messaging.
- Rate-limiting behavior.

Expected result: unauthenticated responses do not reliably reveal whether an account exists. Support flows shown after proving identity may give more specific guidance.

Timing does not have to be strictly identical down to nanoseconds, yet should avoid consistent, exploitable gaps revealing account presence.

## 8. Testing MFA and step-up authentication

MFA tests must verify both the requirement of a second factor and that factor's lifecycle.

### TOTP/SMS/email OTP

- Valid OTP within the accepted time window succeeds.
- Invalid or expired OTP is rejected.
- Used OTP cannot be replayed when single-use policy applies.
- Failed attempt counts are capped.
- OTP is bound to the exact account and transaction.
- User A's OTP cannot authenticate User B.
- Resending an OTP does not leave old codes valid beyond policy.
- OTPs are never written to logs or analytics.

### Push approval

- Pushes trigger only from valid login transactions.
- Users can deny and report unrecognized prompts.
- Rate limits mitigate MFA fatigue.
- Number matching/context is validated if implemented.
- Stale pushes or expired transactions cannot be approved.
- No session is granted when a push is denied or times out.

### Step-up

- Sensitive actions demand fresh authentication per policy.
- Authentication context meets recency and assurance rules.
- Step-up for one tenant or transaction does not authorize another.
- Step-up cannot be bypassed via secondary APIs or legacy routes.
- Authenticator changes require verification commensurate with risk.

## 9. Testing passkeys and WebAuthn

Passkey testing must cover both registration and authentication ceremonies.

### Registration

- Challenges are server-generated, random, and time-limited.
- Registration binds to the verified account/session.
- RP ID and origin are accurate.
- Attestation is handled per policy; not all attestations are trusted identically by default.
- Credential ID/public key are stored under the right account.
- Duplicate credentials or malformed formats are handled properly.
- Unauthenticated callers cannot register passkeys onto other accounts.
- Notifications/audits trigger when new authenticators enroll.

### Authentication

- Challenge is valid, fresh, and unused.
- Origin and RP ID hash match.
- Credential belongs to the right user or discoverable credentials follow policy.
- Assertion signature is valid.
- User presence/user verification satisfy policy requirements.
- Replayed or expired challenges are rejected.
- Revoked credentials cannot sign in.
- User handle and account mappings cannot be swapped.

### Recovery

- Device loss neither leaks secrets nor bypasses all verification.
- Deleting passkeys requires sufficiently strong authentication.
- Registering a new passkey may revoke old sessions per policy.
- A signature counter of `0` is not automatically treated as cloning; interpret per authenticator/profile.

## 10. Testing session cookies and session lifecycle

After successful login, sessions are credentials vulnerable to theft or reuse. Verify browser and server coordination.

### Cookie attributes

Verify session cookies carry appropriate attributes:

- `Secure`: sent over HTTPS only.
- `HttpOnly`: JavaScript cannot read via `document.cookie`.
- `SameSite`: limits certain cross-site requests; `Lax`/`Strict`/`None` per flow.
- `Path`/`Domain`: minimal cookie scope.
- `__Host-` or `__Secure-` prefix if supported and conditions are met.

Illustrative header example:

~~~http
Set-Cookie: __Host-session=TEST_SESSION_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Cookie values in tests must be synthetic. Never put real session IDs in documentation, logs, or reports.

### Session behavior

- Session IDs rotate after login and relevant step-up events.
- Old session IDs are rejected after rotation.
- Idle timeouts and absolute timeouts are enforced.
- Revoked sessions are rejected by the backend.
- Logout clears cookies and invalidates server-side sessions.
- Account suspension or password resets handle sessions per policy.
- Sessions never leak across tenants or browser profiles.
- Session cookies never appear in URLs or `Referer` headers.

### Session fixation test

Create an anonymous session prior to login, then sign in. Verify the authenticated session ID differs from the anonymous ID and the old session cannot access authenticated endpoints.

## 11. Testing CSRF, Origin, and CORS

CSRF exploits browsers automatically sending cookies/sessions on requests initiated by other websites. CORS governs cross-origin JavaScript response reading; CORS never replaces CSRF protection.

### Testing CSRF

- State-changing requests enforce CSRF tokens or equivalent controls.
- Tokens bind to sessions/forms and are validated server-side.
- Missing, wrong, or expired tokens are rejected.
- `GET` performs no sensitive state-changing actions.
- `Origin`/`Referer` checks apply per policy.
- `SameSite` cookies are properly configured without being treated as the lone safeguard.
- OAuth/SAML callbacks follow `state`/correlation rules rather than skipping validation because they are callbacks.

### Testing CORS

- Specific origin allowlist; never reflect arbitrary `Origin` headers.
- Never pair wildcard origins with credentials.
- Preflights permit only required methods/headers.
- `Origin: null` and unexpected origins follow strict policy.
- Access tokens and sensitive data are not exposed to untrusted origins.

Even when the browser blocks JavaScript from reading the response, the request itself may have been sent. Verify CSRF enforcement on the server rather than relying only on CORS console errors.

## 12. Testing redirects and login flows

Flawed redirects can leak authorization codes/tokens or send users to deceptive sites.

- Accept only registered redirect URIs or exact allowlists.
- Disallow open redirects via `returnUrl`/`next` parameters.
- Test URL encoding and nested redirects.
- Never put secrets or tokens in query strings.
- Callbacks accept only responses matching the active flow and issuer.
- Post-logout redirects must also be restricted.
- Do not auto-relogin after logout unless the user initiates a new flow.
- Error pages must not render authorization codes, `state`, or tokens.

Test relative, absolute, protocol-relative, URL-encoded, and multi-decoded redirects based on framework behavior. The objective is verifying server-side allowlists, not exploiting out-of-scope systems.

## 13. Testing OIDC/OAuth web login

OIDC web login tests must cover transactions from RP initiation through callback and token verification.

### Authorization request

- `state` is random, high-entropy, and bound to the browser transaction.
- `nonce` is sent and stored when required by the flow.
- PKCE uses `S256` for public clients and per policy for others.
- `redirect_uri` matches registration.
- `client_id` and issuer belong to trusted configuration.
- `response_type`, `response_mode`, and `scope` match the flow.

### Callback

- Invalid, missing, or already-used `state` is rejected.
- Expired or already-exchanged authorization codes cannot be reused.
- Codes can be exchanged only by the matching client and redirect URI per protocol.
- Invalid PKCE verifiers are rejected.
- ID tokens validate signature, issuer, audience, timestamps, and `nonce` where applicable.
- Tokens from non-allowlisted issuers are rejected.
- ID tokens cannot substitute for access tokens on API calls.
- Duplicate callbacks or mismatched responses are rejected.

### JWKS and key rotation

- Newly rotated valid keys are accepted after refresh.
- Unknown `kid` values do not trigger request storms.
- Tokens signed with untrusted keys are rejected.
- Arbitrary `jku`/`x5u` URLs in token headers are never fetched.
- Key caches and issuer metadata have explicit TTLs and refresh policies.

### PKCE does not replace state

PKCE protects authorization codes from exchange by clients lacking the verifier. `state` binds callbacks to browser transactions and mitigates login CSRF. Both address distinct threats; never omit one just because the other is enabled.

## 14. Testing SAML web SSO

For SAML, validate messages and assertions against IdP/SP metadata and contracts.

- Response/assertion signatures pass policy checks.
- Issuer matches the trusted IdP.
- `AudienceRestriction` matches the SP entity ID.
- `Destination`/`Recipient` match exact endpoints.
- `Conditions` and `NotBefore`/`NotOnOrAfter` are valid.
- `InResponseTo` matches the pending `AuthnRequest`.
- Assertion ID/Response ID has not been replayed.
- `SubjectConfirmationData` and bearer confirmation pass checks.
- `RelayState` is bound and cannot become an open redirect.
- XML parser is hardened; test XXE and XML Signature Wrapping using lab fixtures.
- Responses with wrong signatures, audiences, issuers, or replays are rejected.

Never implement custom XML signature validation. Use a vetted SAML library and inspect signature, canonicalization, and parser-hardening configurations.

## 15. Testing password reset and account recovery

Recovery is the fallback path when users lose credentials. If recovery is weaker than login, attackers bypass MFA and passkeys completely.

### Password reset

- Reset requests do not disclose account existence.
- Reset tokens have high entropy, short TTLs, and single-use guarantees.
- Tokens bind to the exact account and purpose.
- Used, expired, or revoked tokens are rejected.
- Tokens never leak via referrers, logs, or analytics.
- Resets do not auto-sign users in unless policy explicitly permits it.
- New passwords comply with policy and are hashed securely.
- Existing sessions/refresh tokens are handled per policy.
- Notifications go to pre-registered recovery channels.

### Account recovery

- Identity proofing matches risk level.
- Helpdesk never asks for passwords, OTPs, or private keys.
- Recovery codes are single-use and rotatable/revocable.
- Email/phone updates trigger verification and alerts.
- Recovery never clears suspensions or risk holds automatically.
- All recovery events record audits and correlation IDs.
- A compromised recovery channel cannot self-approve changes to itself.

## 16. Testing rate limiting and login abuse defenses

Tests must verify anti-automation controls without turning lockouts into easy DoS vectors.

### Dimensions to examine

- Account/identifier.
- IP and trusted-proxy-derived client address.
- ASN/network reputation if used by policy.
- Device/browser signals.
- Tenant and endpoint.
- System-wide thresholds.

### Test cases

- Repeated wrong passwords against one account.
- One source probing many accounts.
- Multiple sources targeting one account.
- Shared NAT serving multiple legitimate users.
- Successful login after multiple failures.
- OTP resends and verification retries.
- Password reset and recovery request floods.
- Challenge timeouts, retries, and accessibility fallbacks.

Expected results must align with policy: throttling/challenges/delays, auditing, and alerts—without long-term lockouts caused solely by an outsider submitting wrong passwords. Never run load tests against production without explicit planning and approval.

## 17. Testing logout, revocation, and concurrent sessions

Logout must be verified in server-side session stores and federated components.

- Local logout invalidates the current session.
- Old cookies fail after logout.
- Logout requests enforce appropriate CSRF protection.
- Logout callbacks verify `state`/correlation.
- RP-initiated logout uses registered endpoints and redirect URIs.
- Back-channel logout tokens are verified if supported.
- Sessions on other devices are revoked strictly per policy scope.
- Refresh tokens are revoked/rotated as required.
- Older JWT access tokens may remain valid until `exp` if APIs lack revocation checks; tests must verify actual behavior.
- Repeated logouts are idempotent.
- Concurrent requests do not leave inconsistent session state.
- Account suspension or credential compromise triggers appropriate session actions.

Never report "signed out everywhere" if the system only cleared cookies in the current browser.

## 18. Testing browser security and transport

Authentication depends on browsers, TLS, and origin handling.

### TLS and domains

- HTTPS is mandatory across login, callback, and authenticated pages.
- HSTS matches domain/subdomain policy.
- Certificates are valid and hostnames match.
- No mixed content exposes authentication data.
- Credentials never traverse HTTP.
- HTTP-to-HTTPS redirects do not expose query strings holding secrets.

### Browser storage

- Avoid long-lived bearer session tokens in `localStorage` when safer options exist.
- No secrets in URLs, DOM attributes, or analytics events.
- `HttpOnly` enabled on appropriate session cookies.
- JavaScript cannot read `HttpOnly` cookies.
- CSP and output encoding reduce XSS risk; XSS can still act within the origin despite `HttpOnly`.
- Passwords/OTPs/recovery codes never stored in browser storage.

### Tabs, navigation, and browser state

- Back button does not let stale authenticated pages keep operating after session revocation.
- Closing/reopening browsers honors remember-me policies.
- Stale tabs retain no privileges after logout or suspension.
- Multiple tabs do not trigger race conditions during token refresh/rotation.
- Browser privacy settings do not cause systems to skip `state` or cookie security.

## 19. Testing auditing, logging, and privacy

An authentication system needs investigative data without recording raw credentials.

### Recommended events

- Login successes/failures and authentication methods.
- MFA challenges/approvals/denials.
- Passkey registrations/removals.
- Password resets and recoveries.
- Session creations/rotations/revocations/expirations.
- SSO callback successes/failures.
- Account locks/suspensions and reinstatements.
- Risk decisions and step-up outcomes.
- Client/device context per privacy policy.

### Do not log

- Passwords or password reset secrets.
- OTPs, TOTP seeds, recovery codes.
- Raw session cookies, bearer tokens, or refresh tokens.
- Private keys, client secrets, or authorization codes.
- Raw assertions containing unnecessary personal data.

Use correlation IDs, request IDs, pseudonymized token IDs, or protected session references. Restrict log access and enforce purpose-bound retention.

### Consistency checks

A failed login must never be logged as a success. Session revocation must emit a matching event. Timestamps must share consistent timezones/formats. Logs from gateways, IdPs, and applications must correlate for investigations without sharing raw secrets.

## 20. Test automation

Combine unit, integration, browser end-to-end, and security regression tests.

| Level | Scope | Example |
| --- | --- | --- |
| Unit | Validators and policy logic. | Token expiry, issuer, audience, password rules. |
| Integration | App with database, session store, and test IdP. | Login, reset, token rotation, logout. |
| Browser E2E | Real browser behavior. | Cookies, redirects, MFA UI, test passkey fixtures. |
| Protocol conformance | OIDC/SAML/WebAuthn contracts. | `state`, `nonce`, signatures, RP ID, and assertion checks. |
| Abuse/security regression | Known attack paths. | CSRF, replay, enumeration, session fixation. |
| Resilience | Dependency failures and concurrency. | IdP timeouts, cache outages, duplicate callbacks. |

### Playwright example with test fixtures

~~~typescript
import { test, expect } from "@playwright/test";

test("login success rotates the session", async ({ page, context }) => {
  await page.goto("/login");

  const before = await context.cookies();
  const oldSession = before.find(cookie => cookie.name === "__Host-session");

  await page.getByLabel("Email").fill("learner-test@example.test");
  await page.getByLabel("Password").fill("TEST_ONLY_PASSWORD");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page).toHaveURL(/dashboard/);

  const after = await context.cookies();
  const newSession = after.find(cookie => cookie.name === "__Host-session");

  expect(newSession).toBeTruthy();
  expect(newSession?.httpOnly).toBe(true);
  expect(newSession?.secure).toBe(true);
  expect(newSession?.sameSite).toBe("Lax");
  expect(newSession?.value).not.toBe(oldSession?.value);
});
~~~

Adapt selectors, routes, and cookie policies to your application. Fixture credentials are strictly for test environments. Never print cookie values into test reports; compare in memory and discard the context afterward.

### Logout test example

~~~typescript
test("revoked session cannot access a protected page", async ({ page }) => {
  await signInWithTestAccount(page);
  await page.goto("/account");
  await expect(page.getByRole("heading", { name: "Account" })).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/login/);

  await page.goto("/account");
  await expect(page).toHaveURL(/login/);
});
~~~

Checking browser redirects alone is not enough. Integration tests must invoke protected endpoints with the old session and confirm the server returns unauthenticated/denied after revocation.

## 21. Comprehensive test matrix

| Category | Representative scenario | Expected result |
| --- | --- | --- |
| Password | Wrong password or disabled account. | No authenticated session created. |
| Enumeration | Existing vs. nonexistent account. | Responses reveal no sensitive state. |
| MFA | Wrong, expired, or used OTP. | Rejected and attempt limits enforced. |
| Passkeys | Wrong origin/RP ID/challenge. | Assertion rejected. |
| Session | Session fixation or stale cookie post-logout. | Old session holds no access. |
| CSRF | State-changing request missing token. | Server rejects. |
| CORS | Origin outside allowlist. | Denied credentialed response reading. |
| Redirect | `returnUrl` targeting non-allowlisted domain. | No redirect to untrusted target. |
| OIDC | Invalid `state`/`nonce`/PKCE/audience. | Callback/token rejected. |
| SAML | Wrong signature, issuer, audience, or `InResponseTo`. | Assertion rejected. |
| Recovery | Replayed or expired reset token. | Token cannot be reused. |
| Rate limit | Login/recovery flood in lab. | Throttled/challenged/alerted per policy. |
| Logout | Session revocation and duplicate callbacks. | Idempotent; creates no new sessions. |
| Privacy | Scan logs post-test. | No raw credentials or tokens present. |
| Resilience | IdP/session store timeout. | Clear fail policy; no authentication bypass. |
| Concurrency | Duplicate callbacks or parallel challenge consumption. | Only one valid transaction succeeds. |

## 22. Practical example: Learning Platform

Learning Platform includes a Learning Portal, Staff Console, and school IdP. Learners sign in via password plus passkey or MFA; staff use SSO.

### Test plan

1. Create test fixtures for active learner, suspended learner, staff, and admin.
2. Verify valid/invalid password logins and response consistency.
3. Test MFA challenges, passkey registration, and authentication.
4. Check OIDC `state`, `nonce`, PKCE, issuer, and audience.
5. Verify session ID rotates after login and revokes on logout.
6. Test CSRF on email updates, adding authenticators, and recovery updates.
7. Verify tenant isolation post-login.
8. Verify reset tokens are single-use and recovery does not bypass suspension.
9. Replay already-used callbacks/OTPs to verify replay protection.
10. Reconcile audits across IdP, Portal, and session service.

### Example finding

Testing reveals that after a user logs out of the Portal, the old session cookie can still call the profile API. This is a session revocation failure despite the browser redirecting to the login screen. Evidence must include the request ID, before/after session state, and API response using the old test cookie.

After fixing, regression tests must verify the session store marks it revoked, all API nodes reject the old cookie, and repeated logouts cause no unintended side effects.

## 23. Evaluating results and severity

A finding should detail conditions, impact, and exploitable scope.

| Level | Impact examples |
| --- | --- |
| Critical | Broad authentication bypass, takeover of multiple privileged accounts, or signing key/session store compromise. |
| High | MFA/recovery bypass, takeover of critical accounts, tokens accepted with wrong audience on sensitive APIs. |
| Medium | Inconsistent session timeouts/revocation, valuable account enumeration, CSRF on impactful actions. |
| Low | Missing audit fields, unclear error messaging, or suboptimal cookie settings with compensating controls. |
| Informational | UX, test coverage, or telemetry improvements without a direct vulnerability. |

Severity should reflect exploitability, required privileges, affected data/assets, account blast radius, and compensating controls. Never inflate severity simply because technical terms sound severe; nor downgrade flaws that break authentication boundaries.

### Report structure

- Title and test ID.
- Affected endpoint/component.
- Preconditions and account role.
- Steps to reproduce in an authorized environment.
- Expected vs. actual behavior.
- Redacted evidence.
- Impact and scope.
- Severity/rationale.
- Recommendation.
- Retest results and regression coverage.

## 24. Web authentication testing checklist

- [ ] Scope, domains, tenants, roles, and test accounts are defined.
- [ ] Threat model and trust-boundary diagram exist.
- [ ] Positive, negative, boundary, concurrency, and failure tests are covered.
- [ ] Password login creates no session on invalid credentials.
- [ ] Account enumeration is tested across login, reset, and activation.
- [ ] MFA OTP/push behavior covers expiry, rate limits, and replay.
- [ ] Passkeys/WebAuthn validate challenge, origin, RP ID, and signatures.
- [ ] Session IDs rotate; cookies have `Secure`, `HttpOnly`, and appropriate `SameSite`.
- [ ] Idle timeouts, absolute timeouts, logout, and server-side revocation are tested.
- [ ] CSRF is tested independently of CORS.
- [ ] Redirect URIs and return URLs enforce allowlists.
- [ ] OIDC `state`, `nonce`, PKCE, issuer, audience, and JWKS are verified.
- [ ] SAML signatures, issuers, audiences, destinations, `InResponseTo`, and replay are tested.
- [ ] Password reset/recovery tokens are single-use, purpose-bound, and do not bypass suspension.
- [ ] Rate limiting does not introduce easily abused lockout DoS.
- [ ] Repeated logouts and callbacks behave idempotently.
- [ ] Tenant isolation and role boundaries are tested post-authentication.
- [ ] Audits are sufficient without logging passwords, OTPs, cookies, or tokens.
- [ ] IdP outages, session-store outages, clock skew, and concurrency are tested.
- [ ] Test reports include redacted evidence, severity, cleanup, and retests.

## 25. Self-check

**Question 1.** What must web authentication tests verify beyond valid/invalid passwords?

**Answer:** MFA, passkeys, SSO, session lifecycles, logout, recovery, CSRF, redirects, rate limits, auditing, privacy, and failure behavior when dependencies fail.

**Question 2.** Why must sessions be checked server-side after logout?

**Answer:** Browsers might clear cookies or navigate away while the old session ID remains accepted by the backend. Server-side revocation must be verified.

**Question 3.** Does CORS replace CSRF protection?

**Answer:** No. CORS primarily governs cross-origin JavaScript response reading; requests can still be sent. Servers need proper CSRF token/origin controls.

**Question 4.** Are OIDC `state` and PKCE identical?

**Answer:** No. `state` binds callbacks to browser transactions and prevents login CSRF; PKCE binds authorization codes to clients holding the verifier.

**Question 5.** Which properties must a WebAuthn assertion verify?

**Answer:** Challenge, origin, RP ID hash, credential, signature, and user presence/verification per policy; the challenge must be unused and unexpired.

**Question 6.** Why must account enumeration testing check timing?

**Answer:** Response bodies may match while stable differences in processing time still expose account existence or status.

**Question 7.** What properties should a password reset token have?

**Answer:** High entropy, short lifetime, single-use, bound to the exact account/purpose, and absent from logs/referrers; post-reset sessions must follow policy.

**Question 8.** Why must MFA testing include recovery?

**Answer:** Recovery is the fallback when authenticators are lost. If recovery is weaker than login, attackers bypass MFA even when the primary MFA flow is secure.

**Question 9.** If an IdP times out, should the app bypass authentication to preserve availability?

**Answer:** No. Apply explicit risk-based fail policies—existing verified sessions may continue per policy, yet never mint new authenticated sessions without valid proof.

**Question 10.** What information should a good test case record?

**Answer:** Test ID, requirement, preconditions, steps, expected/actual results, redacted evidence, severity, and cleanup/retest details.

## Key takeaways

**Web authentication testing** verifies the entire authentication lifecycle across browser and server: passwords, MFA, passkeys, SSO, sessions, logout, and recovery. Testing must cover trust boundaries, CSRF, redirects, account enumeration, rate limiting, token validation, replay, tenant isolation, and IdP/session store failure handling.

Use fixture accounts in authorized environments; combine unit, integration, protocol, and browser end-to-end tests; capture redacted evidence; and verify backend state. Specifically, never mistake a UI redirect to login for proof of session revocation, never treat CORS as a substitute for CSRF defenses, and never let recovery become an MFA bypass. **An authentication flow is trustworthy only when proof, transactions, sessions, and recovery workflows are all verified at the right trust boundaries.**
