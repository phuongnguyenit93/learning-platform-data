# Testing authentication flows, MFA, recovery, and logout

## 1. Testing objectives

A login flow is not considered correct merely because the browser reaches the home page. The system must also identify the right user, enforce the right MFA steps, handle recovery without creating policy-bypass paths, and terminate sessions within the committed logout scope.

In architectures using Keycloak as the centralized identity platform, these outcomes depend simultaneously on realm, client, authentication flows, required actions, user sources, and application session management. This lesson guides designing functional and integration tests across that full lifecycle, independent of application language or framework.

After this lesson, learners can:

- Translate authentication requirements into observable test conditions.
- Design test datasets covering accounts, MFA, recovery, sessions, and tenants.
- Test happy paths, rejections, cancellations, and retries.
- Distinguish password recovery, MFA factor replacement, and recovery codes.
- Verify logout across the application, Keycloak, other clients, and token-consuming services.
- Automate appropriate portions while maintaining realistic browser test suites.

Examples use OIDC Authorization Code with PKCE as the primary flow. If the system uses SAML, LDAP, or identity brokering, extend the matrix across deployed relationships. Never treat one passing OIDC test as proof for all protocols and identity sources.

## 2. Writing a behavioral contract before running tests

A requirement like "enable MFA" or "logout everywhere" can be interpreted in multiple ways. Before writing test cases, clarify:

| Decision | Examples to lock down |
| --- | --- |
| Who requires MFA? | Every employee, only admin groups, or only sensitive actions? |
| When is MFA re-prompted? | Every new session, after an interval, or on step-up authentication? |
| User has not enrolled a second factor | Mandatory enrollment, rejection, or onboarding branch? |
| Lost device | Recovery codes, support workflow, or another approved option? |
| Forgot password | Does it also reset OTP? After reset, is re-login required? |
| Logout from application A | Only A, or the SSO session linked across applications? |
| Logout all devices | Which sessions—including or excluding offline sessions? |
| Old tokens after logout | Accepted until expiration, or must they be blocked sooner? |
| External identity source | Are sessions at external providers within logout scope? |

Record exact version configurations as the baseline: Keycloak, client libraries, flow bindings, client overrides, required actions, OTP policy, timeouts, SMTP, and logout URLs. Option names or defaults can vary by version.

If no contract exists for a behavior, the observed result is data needing a decision, not automatically a PASS. For example, application A clearing cookies while Keycloak retains SSO may satisfy "A-only logout," yet fail a "terminate SSO" requirement.

## 3. Viewing the lifecycle by state

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> PrimaryAccepted: Valid primary factor
    PrimaryAccepted --> MFARequired: Policy requires MFA
    MFARequired --> Authenticated: Valid second factor
    PrimaryAccepted --> Authenticated: Policy permits completion
    MFARequired --> Anonymous: Cancelled or transaction expired
    Authenticated --> Recovery: Permitted recovery flow
    Anonymous --> Recovery: Forgot credentials
    Recovery --> Anonymous: Re-authentication required
    Recovery --> Authenticated: Policy permits continuing
    Authenticated --> LoggedOut: Logout within chosen scope
    LoggedOut --> Anonymous
```

This is a testing model, not Keycloak's internal execution diagram. The key point is that every state transition requires conditions. A test must verify you cannot jump from "right password" to "valid app session" while mandatory MFA remains incomplete.

Session layers requiring separate observation:

```text
Application A session
Application B session
Keycloak SSO session
External identity provider session if present
Issued access tokens, refresh tokens, and offline tokens if present
```

These layers are related yet not a single object. Application A's UI displaying "logged out" does not prove the remaining layers terminated.

## 4. Preparing environments and data

### 4.1. Representative environment

Use a test realm or environment with managed config and zero production user data. A sanitized configuration copy can be created, excluding real passwords, MFA seeds, client secrets, or active sessions.

Components needed depending on scope:

- Two sample applications A and B to test SSO and logout propagation.
- An API to test behavior of old and new tokens.
- Test mailbox/SMTP sink to capture password reset and email verification links.
- Test directory or identity provider if federation/brokering is present.
- Application session store and multi-replica setup matching the target environment.
- Synchronized clocks across participating nodes.

Verify the exact flows bound to the realm and client overrides. Editing a flow that is not bound produces no expected effect. Keycloak supports duplicating and editing flows; name and version test flows clearly so you know what configuration is under test. [Keycloak authentication flows](https://www.keycloak.org/docs/latest/server_admin/index.html)

### 4.2. Account matrix

| Test user | State | Purpose |
| --- | --- | --- |
| `password-only` | Has password, no MFA | Test enrollment requirement or MFA exemption policy |
| `otp-user` | Has TOTP and password | MFA login and OTP errors |
| `recovery-user` | Has MFA and configured recovery codes | Lost device, using and regenerating codes |
| `webauthn-user` | Has WebAuthn/passkey credential if supported | Device-based login and factor selection |
| `disabled-user` | Disabled | Reject login |
| `locked-user` | Locked state per test policy | Test lockout and recovery |
| `unverified-user` | Unverified email | Required actions and email flows |
| `federated-user` | From test LDAP or broker | Differences in credential sources and resets |
| `tenant-a-user` | Belongs to tenant A | Identity/application isolation across tenants |

Not every user needs every credential. Purpose-built accounts make test preconditions clear and minimize conflicts across runs.

### 4.3. Isolating browsers and transactions

Use a fresh browser context when testing "fresh login without SSO." Intentionally reuse the same context when testing SSO. Do not let cookies from a prior test cause an MFA test case to skip the expected screen.

If a test case consumes a recovery code, rotates a password, or locks a user, ensure preconditions can be restored. Parallel tests must never mutate the same account, consume the same code, or clear each other's sessions.

## 5. Testing basic authentication flows

### 5.1. Happy path

With a valid user and known policy, check:

1. Application starts authorization request to the right issuer.
2. Client ID, redirect URI, PKCE, and related parameters match config.
3. User completes expected authentication steps and required actions.
4. Callback binds to the right transaction; app rejects foreign responses.
5. Code is exchanged at the configured issuer's token endpoint.
6. ID token is validated and mapped to the right identity.
7. Application session and initial permissions match user, client, and tenant.

Keycloak discovery provides per-realm OIDC endpoints. Use trusted metadata and client configs to compare rather than hardcoding URLs from legacy environments. [Keycloak OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers)

Results should assert the verified subject identifier, not just the display name on screen. Two accounts can share the same display name.

### 5.2. Rejection and interruption flows

| Case | What to prove |
| --- | --- |
| Wrong password | No authenticated application session created |
| Non-existent user | No access granted; messages follow policy avoiding user enumeration |
| Disabled user | Cannot pass new login branch like enabled users |
| Invalid client/redirect | Code never issued to out-of-contract addresses |
| Wrong state or PKCE | Transaction does not complete |
| User cancels | Application session not left partially authenticated |
| Transaction expires | Stale transaction data cannot be reused |
| Re-processed callback | Code cannot be reused as a fresh transaction |
| Switching realm/tenant outside access | No identity confusion or cross-tenant privilege |

Lockout must be tested with controlled test accounts and thresholds. Track attempt counts so subsequent tests do not fail unexpectedly due to accounts left locked by an earlier test.

### 5.3. Required actions

Test steps such as updating temporary passwords, verifying email, or registering OTP if required by configuration. Confirm the application does not treat login as complete before mandatory actions finish.

Test cancelling, entering invalid data, link expiration, and opening links in different contexts per policy. Required actions are part of authentication behavior, not mere popups to click past automatically.

## 6. Testing MFA and enrollment

### 6.1. Separating enrollment from login

| Test group | Precondition | Key outcome |
| --- | --- | --- |
| Enrollment | Lacks required factor | Credential registered and verified properly before completion |
| Login with existing MFA | Holds valid credential | Second factor prompted and verified accurately |
| Replace/remove factor | Active session or existing credential | Re-authentication policy and admin permissions enforced |
| Lost factor | Primary device unavailable | Only allowed recovery paths are reachable |

Testing users without OTP in conditional flows requires special care. A condition checking "user has credential" yields different behavior from "all users must enroll MFA." Test business requirements with both enrolled and unenrolled users.

### 6.2. TOTP

TOTP depends on a shared secret, time, and algorithm parameters. Test generators must match configured algorithm, digits, period, and acceptance window; control clock skew before blaming the flow. [TOTP, RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html)

| TOTP scenario | Expectation to define |
| --- | --- |
| Valid code within acceptance window | Completes OTP step |
| Wrong code | Does not pass MFA |
| Code outside allowed window | Rejected |
| Too few/many digits entered | Handled error cleanly |
| Cancelled at OTP step | No full app session created |
| Direct callback attempt skipping OTP | Does not receive post-MFA privileges |
| Reusing an already accepted code | Matches Reusable code policy of running version/config |
| Connection drop or reload | Auth state does not bleed across transactions |

Keycloak includes a Reusable code option in OTP policy in current documentation versions. Read configuration and test actual behavior rather than assuming from the name "one-time password" across every deployment. [Keycloak OTP policy](https://www.keycloak.org/docs/latest/server_admin/index.html)

In automation, maintained TOTP libraries can be used with test-account seeds. Never write seeds or enrollment QR images to shared logs or screenshots. Avoid generating codes right at period boundaries and letting UI steps lag; if testing boundary windows, make that an isolated test with explicit timing controls.

### 6.3. WebAuthn and passkeys if applicable

Test at minimum valid credential, user cancellation, non-existent credential, user verification requirements, and devices failing policy. Origin/RP ID must match the real environment, especially behind custom domains or proxies.

Virtual authenticators aid automated regressions yet do not replace all real-device testing. Device unlocking, passkey syncing, and credential pickers can vary across platforms.

Do not assume every passwordless login achieves the same assurance level as every MFA config. If an application requires a specific level, verify flow policies and authentication level claims/values per contract.

### 6.4. SSO and step-up authentication

Sign into A at one authentication level, then open B in the same browser context. Check whether B reuses SSO or demands an additional step per policy.

If the application has sensitive actions requiring re-authentication, test both sufficiently fresh sessions and stale sessions. Do not only assert an OTP screen appears; assert the sensitive action stays blocked until the extra step finishes and the app verifies the fresh auth result.

## 7. Testing credential recovery

### 7.1. Password recovery via email

A complete test sequence includes:

1. Start from the supported application/Keycloak flow.
2. Request recovery using a test account.
3. Verify the email arrives at the right address with accurate public domain and scheme.
4. Open the link from that exact request.
5. Set a password satisfying password policy.
6. Verify the new password and old password behavior on a fresh login.
7. Check required actions, OTP, and post-reset session state against the baseline.

Do not stop at checking that an email was generated. Internal domains inside links, broken certificates, or wrong proxy paths can prevent users from finishing recovery even when SMTP succeeded.

### 7.2. Rejection cases

| Case | What to verify |
| --- | --- |
| Non-existent user/email | Policy-compliant response leaking no disallowed info |
| Tampered link | Reset does not execute |
| Expired link | Credentials unchanged; user has path to request a new one |
| Already used link | Cannot be reused for extra resets beyond allowed lifecycle |
| Link of user A opened during user B session | Does not alter wrong account or silently merge contexts |
| Multiple reset requests | Verify which links stay valid per policy; never assume automatic invalidation |
| New password fails policy | Update does not complete |
| SMTP unavailable | Never falsely reports credentials were changed |
| LDAP/broker user | Follows capabilities and authoritative source of the identity provider |

Response timing and content regarding user enumeration must be evaluated against product policy. Do not conclude "no user leakage" merely because two messages look alike in one test; email dispatch paths and response timing can differ.

### 7.3. Password reset can affect OTP and sessions

Keycloak's Reset Credentials flow and Send Reset Email configuration can govern whether OTP reconfiguration or post-reset re-login is required. Behavior can differ across internal users, federated users, same browser, and different browsers. Include those options in test cases instead of assuming reset only updates a password. [Keycloak Reset Credentials flow](https://www.keycloak.org/docs/latest/server_admin/index.html)

Inspect separately:

- Which credentials changed or were flagged for reconfiguration?
- To what extent do existing user sessions remain active?
- Must the user re-authenticate before returning to the application?
- Do user permissions remain accurate without unexpected escalation?
- Could a recovery link create a bypass around mandatory MFA unacceptable to the organization?

Never treat "password change succeeded" as proof all old sessions and tokens were revoked. That requirement must be designed and tested separately.

### 7.4. Recovery codes and lost devices

Recovery codes are a backup mechanism for MFA factors per configured flow; they differ from password reset emails. Keycloak documentation describes codes as ordered and single-use. When testing, pick codes per the version's required rules rather than assuming any unused code works at any time. [Keycloak Recovery Codes](https://www.keycloak.org/docs/latest/server_admin/index.html)

Test cases needed:

- Recovery code enrollment completes and user confirms saving per flow.
- Valid code passes through the designated fallback branch.
- Consumed code cannot be reused.
- Wrong code, out-of-order code if applicable, or another user's code is rejected.
- Regenerating a new set handles the old set strictly per policy.
- Exhausting codes or losing all backup options routes users to the defined support process.

Do not place recovery code lists in shared test artifacts. Test runners should only track generated/consumed codes within protected test data stores.

If support workflows remove or replace factors, verify requester identity, support staff permissions, audit trails, and re-enrollment enforcement. A technically succeeding admin action does not prove the identity-recovery procedure is rigorous.

## 8. Testing logout by scope

### 8.1. Starting with two applications and two devices

Setup:

```text
Browser context 1:
    Application A holds a session
    Application B holds a linked SSO session

Browser context 2:
    User holds another independent session

Test API client:
    Holds an access token obtained prior to logout
```

This layout separates single-SSO-session logout from logout across all devices. Opening only one tab makes it easy to miss Application B retaining a local session.

### 8.2. Application local logout

Verify A's local cookie/session is invalidated server-side by design, protected routes require auth, and A's API does not rely solely on a hidden UI.

Try reopening A while Keycloak SSO remains active. If silent re-login is expected for local logout, document it clearly. If product requires re-entering credentials, local logout alone is insufficient.

The Back button may render pages from browser cache without firing new requests. Separate seeing cached page visuals from executing protected requests; sensitive data in browser caches must also follow product policy.

### 8.3. OIDC RP-Initiated Logout

OIDC defines how an application requests the identity provider to end a session. Parameters such as `id_token_hint`, `post_logout_redirect_uri`, and `state` serve distinct purposes; post-logout URIs must match registered contracts. [OIDC RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)

Illustrative parameters before URL-encoding:

```text
end_session_endpoint = value from trusted issuer discovery
id_token_hint = <ID_TOKEN_MATCHING_SESSION>
post_logout_redirect_uri = https://portal.example.com/signed-out
state = <LOGOUT_TRANSACTION_BINDING_VALUE>
```

Do not substitute an access token for the ID token hint. Do not arbitrarily reuse login transaction values for logout. Libraries must handle binding data and version configs properly.

Check:

- Request targets the right realm endpoint and right session to terminate.
- Valid post-logout redirect behaves per configuration.
- Unauthorized redirects do not become open redirects.
- Behavior with/without hint or confirmation screen matches version baseline.
- After logout, a fresh authentication reflects actual SSO state.
- Application does not retain a local session requested to terminate.

### 8.4. Back-channel logout

Back-channel logout sends messages from the identity provider to application endpoints, terminating local sessions without relying solely on browser page loads. Applications must validate logout tokens and locate the exact session/subject to end. [OIDC Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html)

| Test | Expectation |
| --- | --- |
| Valid logout token for active session | Target session at application is invalidated |
| Invalid signature, issuer, or audience | Does not clear sessions on forged messages |
| Mismatched session/subject data | Does not log out wrong user |
| Duplicate or replayed messages | Handled per replay resistance and app idempotency rules |
| Endpoint transient error or timeout | Observable signals and designed recovery behavior |
| Multi-replica application | All requests to ended session are blocked per commitment |

Do not merely assert Keycloak sent an HTTP request; assert B's session is actually invalidated. Conversely, a "logout received" log in B does not prove a shared session store updated.

### 8.5. Front-channel logout

Front-channel logout depends on the browser loading associated resources/endpoints. Test across supported browsers and real cookie policies; test cases where one app fails to load or is blocked in embedded contexts. [OIDC Front-Channel Logout](https://openid.net/specs/openid-connect-frontchannel-1_0.html)

Do not use one run in a browser allowing all cookies to claim every user receives synchronized logout. Document limits imposed by the mechanism and supported environments.

### 8.6. Access tokens, refresh tokens, and offline sessions

Inspect each credential type post-logout:

| Target | Test question |
| --- | --- |
| Application session | Are new requests with old cookies still accepted? |
| SSO session | Can user log back in without required authentication? |
| Online-session refresh token | Can it still exchange for new tokens after linked session ends? |
| Issued access token | Do locally verifying APIs accept it until expiry, or is extra revocation active? |
| Offline token/session | Does the tested logout scope affect it? |

JWT access tokens verified locally by resource servers may remain usable until expiry absent extra state/revocation checks. Write criteria matching the design. If immediate access revocation is required, proving the SSO session vanished is insufficient.

Offline sessions have independent lifecycles; never assume routine logout revokes them. Include revocation actions and offline access cases in tests if the product uses that capability.

## 9. Extending to SAML and identity brokering

### 9.1. SAML

With SAML clients, test login, assertion validation, SessionIndex/NameID per contract, used bindings, and Single Logout. Logout responses must be verified alongside signature, issuer, destination, and request/response correlation settings. [SAML Profiles 2.0, Single Logout](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf)

Do not treat OIDC logout endpoints as sufficient coverage for SAML SLO. A system may support SAML login while failing to coordinate application session termination properly.

### 9.2. External identity providers

When Keycloak brokers another IdP, test both relationships: application–Keycloak and Keycloak–IdP. At each step, identify which party enforces MFA and which session is reused.

After Keycloak logout, the external IdP may still hold a session allowing rapid re-login. That may be intended or unacceptable depending on agreed logout scope. Never claim users are forced to re-enter credentials simply because Keycloak showed a logout screen.

For LDAP users, password or factor recovery may depend on write permissions and federation modes. Test with users from the exact source; local-only test users miss these differences.

## 10. Designing test cases with preconditions and postconditions

A test case should follow this structure:

```text
ID: MFA-LOGIN-REQUIRED
Objective: Do not complete login before mandatory second factor
Baseline: Identified reference flow/version/config
Preconditions:
    user has OTP enrolled
    policy requires MFA for tested client
    browser context has no SSO
Actions:
    start login, enter valid password
    observe state prior to OTP
    enter valid OTP
Expectations:
    before OTP, no fully privileged app session exists
    after OTP, exact session and identity created
Evidence:
    sanitized transaction milestones and outcomes
Cleanup:
    terminate sessions created by test case
```

Tool-agnostic Gherkin example:

```gherkin
Scenario: Deny access when user cancels mandatory MFA
  Given test user already has an OTP factor enrolled
  And client requires MFA in a new login session
  And browser has no existing SSO session
  When user enters the valid password
  And cancels the OTP verification step
  Then application does not create a fully authenticated session
  And requests to protected functionality remain denied
```

Expectations must be measured via protected state and behavior. Do not assert only UI text strings, since themes, locales, or copy can change without policy changing.

## 11. Automation and managing stability

### 11.1. Combining multiple test layers

| Layer | Best suited to verify |
| --- | --- |
| Configuration checks | Flow bindings, required actions, redirects, and expected MFA/logout policies |
| Protocol/API tests | Token validation, parameter errors, logout tokens, and app-side session handling |
| Browser tests | Cookies, redirects, credential entry, MFA UI, email, and browser logout |
| Real-device tests | WebAuthn/passkeys and platform behaviors not fully emulated |
| Integration tests | Multiple apps, multiple replicas, LDAP/brokers, and dependency outages |

Obtaining tokens via client credentials or another grant does not prove Browser flow and MFA ran. Admin APIs may prepare test data; never use them to bypass the actual login behavior under verification.

### 11.2. Avoiding flaky test cases

- Create isolated browser contexts and accounts where separation is needed.
- Wait on observable conditions with bounded timeouts rather than long fixed sleeps.
- For email, match the request's ID/context instead of grabbing the newest email in a shared inbox.
- For TOTP, control periods and reuse rules; never let parallel tests consume the same condition randomly.
- For recovery codes, track single-use data per test case.
- For logout propagation, measure time until session blocks and compare against defined SLAs.
- Clean up test-created sessions and data strictly within the test environment.

When testing timeouts or link expiry, use test-appropriate lifetime settings and dedicated test cases. Never skew cluster-wide clocks or disable expiration validation just to shorten tests.

### 11.3. Artifacts must not leak credentials

Browsers, videos, and traces can capture passwords, codes, email links, OTP QR codes, or recovery codes. Configure redaction and retention bounds upfront. Do not wait until a test fails to discover artifacts were uploaded to a broadly shared store.

Reports should keep test ID, version, preconditions, timestamps, outcomes, and non-sensitive correlation IDs. There is no need to save real tokens to prove a token request succeeded.

## 12. Testing dependency failures and resilience

In test environments, add scoped failure scenarios:

| Failure | What to observe |
| --- | --- |
| SMTP unable to send | Recovery does not falsely report completion; proper logs/events recorded |
| External LDAP/IdP unavailable | Fails per policy, never logs into wrong identity source |
| App replica switches between redirect and callback | Transaction still correlates properly or rejects cleanly |
| A node restarts | Never issues pre-MFA session or reuses invalid transactions |
| Backchannel endpoint errors | Logout propagation emits failure signals and recovers per design |
| Token endpoint timeout | Does not blindly retry single-use authorization codes to mask failures |
| Clock skew | TOTP/tokens handled per policy; windows not widened indefinitely |

Not every failure needs to run on every CI commit. Pick a compact set for frequent regressions and a broader suite for upgrades or changes to flows, lifetimes, federation, logout, or deployment topology.

## 13. Reporting and acceptance criteria

Every result must distinguish:

- **PASS:** preconditions matched and all expectations proven.
- **FAIL:** observed behavior missed a defined expectation.
- **BLOCKED:** missing dependency or data prevented verification.
- **NOT APPLICABLE:** capability explicitly outside deployed scope.

Never turn BLOCKED into PASS just because the login page rendered. Never mark a recovery branch NOT APPLICABLE if real users can reach it.

An acceptance report should identify tested configs and versions, passing critical flows, remaining defects, and limits. For example: "SSO and back-channel logout to A/B passed within committed bounds; offline sessions were outside this test run" is far more specific than "logout works."

Minimum criteria should include accurate identity/tenant, no mandatory MFA bypass, recovery rejecting expired data, no post-logout open redirect, and sessions/tokens handled within committed scopes.

## 14. Practice exercise

Design a test realm with two clients A/B, one user with OTP, one user without OTP, and one user with recovery codes. Lock down the environment's MFA, reset, and logout contracts beforehand.

Execute:

1. Fresh login with the OTP user; prove access stays denied before OTP completes.
2. Login with the non-OTP user; compare enrollment against actually required policy.
3. Try a wrong OTP and cancel the MFA step; confirm no full session is created.
4. Recover password via test email, reuse the link, and inspect post-reset OTP/session behavior.
5. Use an eligible recovery code, then attempt reusing that code.
6. Open A/B in the same SSO context, add an independent context, and execute logout within the chosen scope.
7. Inspect app cookies/sessions, SSO, refresh tokens, and old access tokens separately.
8. Record results as PASS/FAIL/BLOCKED with credential-sanitized evidence.

The exercise passes when the learner can explain which policy was enforced at each step, which states remain after recovery/logout, and what remains unverified. That forms the foundation for editing flows or upgrading Keycloak while knowing the system keeps its commitments to users.
