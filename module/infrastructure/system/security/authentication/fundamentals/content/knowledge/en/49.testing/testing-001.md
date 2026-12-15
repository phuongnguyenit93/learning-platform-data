# Authentication functional test

> **Chapter:** Testing  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Verifying that authentication flows operate correctly according to business requirements and security policies, from input credentials to sessions/tokens, identity linking, revocation, and account recovery.

## 1. What is an authentication functional test?

An **authentication functional test** verifies that a system performs the specified behaviors when a user, application, or workload proves its identity. Testing focuses on inputs, states, outputs, errors, transitions between steps, and observable effects at system boundaries.

For example, when a user enters the correct password and completes MFA, the application must identify the right principal, create a new session, issue a cookie according to configuration, and allow access to the protected page. If the password is correct but MFA is not yet completed, the system must only hold a restricted challenge state. If a session has been revoked, subsequent requests must be rejected across all nodes serving the application.

Authentication functional testing is not just checking whether the Login button navigates to a page or whether an endpoint returns HTTP 200. A test must verify the right principal, authentication context, session/token, expiration, permissions, factor state, audit events, and behavior when dependencies fail.

Module SECURITY_AUTHENTICATION_FUNDAMENTALS covers identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, federation, phishing defense, and account recovery. Therefore, testing must look at the entire lifecycle and trust boundaries, not just a single login screen.

### Learning outcomes

After this lesson, learners can:

- Translate authentication requirements into verifiable test conditions and test cases.
- Distinguish authentication testing from authorization testing.
- Design positive, negative, boundary, state-transition, and integration tests.
- Test passwords, MFA, passkeys, certificates, API keys, tokens, sessions, and federation.
- Verify expiry, replay protection, rotation, revocation, and account recovery.
- Manage test identities, secrets, and personal data safely.
- Select appropriate unit, component, contract, integration, and end-to-end tests.
- Interpret results, handle flaky tests, and trace evidence back to requirements.

## 2. Defining test scope

Before writing tests, determine which parts of authentication the system itself is responsible for and which parts belong to an IdP or external provider.

### Components that may be in scope

| Component | Behavior to verify |
|---|---|
| Login UI/API | Receive requests, validate input, display results |
| Credential store | Look up credential verifier and status |
| Authentication service | Verify password, key, certificate, or assertion |
| MFA service | Create, send, verify, and terminate challenges |
| Passkey/WebAuthn handler | Verify challenge, origin, RP ID, and signature |
| Token issuer/verifier | Issue, validate, and reject tokens |
| Session manager | Create, rotate, expire, and revoke sessions |
| Federation/OIDC client | Redirect, callback, state, nonce, and token exchange |
| Recovery service | Reset password, factors, and recovery codes |
| Audit/monitoring | Record events and metrics per contract |
| Gateway/proxy | Forward credentials and trust context properly |

### Defining trust boundaries

A test plan must describe who is trusted and what evidence is verified:

- The browser/client sends untrusted data.
- The backend verifies credentials and determines the principal.
- An IdP is trusted only when issuer, signature, audience, and protocol are verified.
- A gateway is trusted only when the backend can verify the gateway identity and connection path.
- The directory/group service is authoritative for specific attributes according to the freshness policy.
- The session store/token verifier determines credential state per contract.
- The authorization layer checks permissions on resources and tenants after authentication.

Tests should not mock across the very trust boundary that needs verification. If the goal is to test the OIDC callback, mocking the entire callback verifier makes the test lose its value.

## 3. From requirements to test cases

Each test case should originate from a requirement, threat, or interface contract. A vague requirement like “secure login” needs to be broken down into testable conditions.

### Decomposition example

Requirement: “A user only gets a full session after completing all required factors.”

Conditions:

1. Correct password with MFA still pending must not allow access to protected resources.
2. Successful MFA creates a new session.
3. A pre-authentication session ID must not be retained after login.
4. An expired MFA challenge cannot be completed with the old challenge.
5. A used challenge cannot be reused if policy requires one-time use.
6. The audit event reflects the authentication method and final outcome.

### Traceability

Link each test to:

- Requirement ID or policy ID.
- Authentication method and flow.
- Preconditions/test identity.
- Input and actions.
- Expected result.
- Security invariant to uphold.
- Observable evidence.
- Owner and test status.

Traceability helps identify which test groups need to be rerun when a password policy, token lifetime, or recovery flow changes.

## 4. Test model: positive, negative, boundary, and state

A functional test suite needs multiple perspectives.

| Test type | Purpose | Example |
|---|---|---|
| Positive | Verify valid flows | Correct password and successful MFA |
| Negative | Verify invalid inputs/states are rejected | Token with invalid signature |
| Boundary | Check time, length, and limit boundaries | Token at exact `exp` timestamp |
| State transition | Verify valid state transitions | Challenge `pending` to `verified` |
| Integration | Verify component interactions | Backend with IdP/session store |
| Contract | Verify API/protocol agreements | OIDC callback and token response |
| Regression | Ensure changes do not break existing behavior | Logout still revokes session after release |
| Recovery | Verify recovery paths after incidents | Password reset and revocation of old sessions |

### State-machine testing

Authentication flows typically have explicit states:

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> CredentialPending: Submit credential
    CredentialPending --> Rejected: Invalid credential
    CredentialPending --> ChallengePending: Credential valid, MFA required
    CredentialPending --> Authenticated: No additional challenge
    ChallengePending --> Authenticated: Challenge verified
    ChallengePending --> Rejected: Failed or expired
    Authenticated --> SessionExpired: Timeout
    Authenticated --> SessionRevoked: Logout or revoke
    SessionExpired --> Anonymous
    SessionRevoked --> Anonymous
    Rejected --> Anonymous
~~~

Tests must verify both valid transitions and forbidden transitions. For example, transitioning from `ChallengePending` to `Authenticated` must not be allowed when the challenge has expired or belongs to a different session.

## 5. Test data and test identities

Test identities must represent business scenarios without using real accounts or production credentials.

### Minimum principal set

- Active user with password.
- User requiring MFA.
- User with passkey.
- User with multiple factors and recovery codes.
- Disabled/suspended user.
- User belonging to two tenants with different roles.
- User without membership in the target tenant being tested.
- Privileged user with step-up requirement.
- Service/workload principal.
- Principal linked with an external IdP.

### Managing test credentials

- Create dedicated credentials for the test environment.
- Do not copy production passwords, TOTP seeds, private keys, or tokens.
- Store test secrets in a secret manager or secure fixture.
- Grant least privilege to test identities.
- Enforce lifetimes and a rotation/revocation process after tests.
- Never write secrets into source control, test reports, or CI logs.
- Reset state between tests so results are repeatable.

### Isolation

A test should not depend on state left behind by a previous test. Use fixture setup/teardown, separate namespaces, separate tenants, or data factories. If tests require shared state, declare it explicitly and avoid parallel execution that causes races.

## 6. Testing password authentication

Password flows need checks for input validation, credential verification, policy, and account status.

### Positive cases

- Valid identifier and password.
- Passwords containing Unicode characters, whitespace, or special characters per policy.
- Password manager paste works.
- New password after reset can log in.
- Successful login creates a new session and the right principal.

### Negative cases

- Wrong password.
- Non-existent account.
- Disabled, suspended, or unactivated account.
- Revoked/reset password.
- Password exceeding input limits or payload with invalid schema.
- Request missing CSRF token if required by the flow.
- Rate limit triggered.

### Boundary and policy

- Minimum/maximum length per policy.
- Consistent Unicode normalization per contract.
- No silent truncation of passwords.
- New password on the blocklist is rejected.
- Password reuse policy enforced if configured.
- Password verifier upgraded when policy/library changes via migration mechanism.

Tests should not assert a specific hash by reading a production database. Unit/component tests can verify that the password verifier uses an approved library and configuration, while testing valid/invalid verification behavior through the interface.

### Example test cases

| ID | Condition | Expected result |
|---|---|---|
| PWD-01 | Active user, correct password | Credential is verified |
| PWD-02 | Wrong password | Login is rejected, no full session |
| PWD-03 | Non-existent account | Public response does not reveal account state |
| PWD-04 | Suspended account | No session created |
| PWD-05 | New password fails policy | Reset/change is rejected |
| PWD-06 | Valid password with Unicode | Consistent result per policy |
| PWD-07 | Login exceeds rate limit | Request is rate-limited |

## 7. Testing MFA and challenges

MFA must be tested as a separate state machine bound to the login attempt and principal.

### TOTP

- Valid code within the time step is accepted.
- Wrong, expired, or malformed code is rejected.
- Used code cannot be replayed if policy requires.
- Clock skew within tolerance is handled properly.
- Clock skew beyond tolerance is rejected cleanly.
- Rate limits apply separately to verify/resend.

### Push MFA

- Challenge is sent to the registered factor.
- Approving the right challenge completes the verification step.
- Deny, timeout, or cancel does not create a full session.
- Stale challenge or challenge from another attempt is rejected.
- Push resend has cooldown and limits.
- Multiple challenges do not silently overwrite each other.

### Recovery codes

- Valid, unused code is accepted.
- Used or wrong code is rejected.
- Code is one-time use per policy.
- When the code set is rotated, old codes become invalid.
- Raw codes are never written to logs.

### Step-up

- Sensitive actions require an additional authentication level.
- Challenge is bound to the session, action, and resource.
- Old challenge cannot approve a new action.
- When step-up fails, current privileges are not elevated.

## 8. Testing passkeys and WebAuthn

Passkey tests must verify both the browser ceremony and server-side verification. Use supported test authenticators or browser automation; do not forge arbitrary signatures and skip the real verifier in integration tests.

### Registration

- Server generates a fresh, sufficiently random challenge bound to the ceremony.
- Browser receives the right RP ID and origin context.
- User verification/presence is required per policy.
- Server checks challenge, origin, RP ID hash, attestation policy if any, credential ID, and public key.
- Credential is bound to the right principal.
- Existing or revoked credentials are handled per policy.

### Authentication assertion

- Valid assertion is accepted.
- Wrong, expired, or already-used challenge is rejected.
- Origin or RP ID mismatch is rejected.
- Invalid signature or credential not belonging to the principal is rejected.
- Insufficient user verification is rejected.
- Counter/backup eligibility signals are handled according to authenticator semantics and policy, without imposing assumptions unsuitable for synced passkeys.

### Lifecycle

- Users can view and revoke passkeys according to permissions.
- Revoking a credential causes subsequent assertions to fail.
- Adding a new passkey requires proof/step-up per policy.
- Account recovery does not automatically restore revoked passkeys.

## 9. Testing token authentication

Token tests must verify that tokens are issued for the right purpose and the verifier enforces all conditions.

### JWT validation

- Valid signature against a trusted key.
- Algorithm is in the allowlist.
- Issuer matches configuration.
- Audience/resource matches the API.
- `exp`, `nbf`, and time claims are handled properly.
- Token missing required claims is rejected.
- Token with modified payload or signature is rejected.
- Key rotation does not cause the verifier to trust unverified keys.
- Token has scopes/permissions matching the API contract.

### Opaque token/introspection

- Active token is handled properly.
- Inactive/revoked token is rejected.
- Introspection timeout does not fail-open.
- Cache does not retain active state beyond TTL policy.
- Client authentication to the introspection endpoint is verified.

### Access token and ID token

- Access token has the resource server audience.
- ID token is used to verify login for the relying party per OIDC.
- ID token is not accepted in place of an access token to call APIs.
- Client cannot arbitrarily choose issuer or key URL from the token header.

### Replay and token binding

- Revoked token cannot continue to be used after the propagation deadline.
- Sender-constrained tokens have their proof verified per supported profile.
- DPoP/mTLS-bound tokens are tested according to the corresponding protocol and library.
- Do not assume bearer tokens inherently prevent replay.

## 10. Testing session lifecycle

A session is a credential with its own lifecycle, even when initial login uses a passkey or OIDC.

Key tests:

- New session is created after authentication success.
- Session ID is rotated after login and step-up.
- Old session ID is invalidated.
- Cookie has `Secure`, `HttpOnly`, `SameSite`, and appropriate scope.
- Idle timeout and absolute timeout are enforced.
- Background requests do not extend the session indefinitely beyond policy.
- Logout invalidates the session server-side.
- Admin/account recovery can revoke sessions per policy.
- Revoked session is rejected across all app nodes.
- A session from one tenant cannot access another tenant's data.

### Concurrency testing

Test multiple concurrent requests using the same session during logout/revocation. Results must match the consistency contract: once revocation takes effect, new requests must not continue using the session. If there is propagation delay, measure and bound it per policy.

## 11. Testing OpenID Connect and federation

Federated login needs protocol boundary testing, not just mocking a user profile.

### Authorization request/callback

- `state` is generated, bound to the browser session, and validated on callback.
- `nonce` is generated and verified in the ID token.
- Redirect URI matches the registered configuration exactly.
- Authorization code is one-time use and time-limited.
- PKCE verifier matches the challenge per flow.
- Issuer, audience, signature, `exp`, and required claims are verified.
- Invalid callback does not create a session.
- Account linking uses stable `issuer` + `subject`, never auto-merging based on email alone.

### Federation lifecycle

- IdP metadata/JWKS updates are handled safely.
- Key rotation has overlap and the verifier does not trust unauthenticated keys.
- IdP unavailable returns a temporary error, not an invalid-password message.
- Local logout and IdP logout are distinguished.
- Consent/grant revocation takes effect per contract.
- A disallowed issuer cannot create a principal in the application.

## 12. Testing certificates and workload authentication

For mTLS/client certificates:

- Certificate chain is verified to the right trust anchor.
- Hostname/SAN, validity, EKU, and key usage are checked.
- Expired or not-yet-valid certificates are rejected.
- Revoked certificates are handled according to the deployed mechanism.
- Certificates from untrusted CAs are rejected.
- Client cannot spoof identity headers after TLS termination.
- Workload receives only its granted scopes/audience.
- Certificate rotation does not create a window where unverified certificates are accepted.

For service identity, test both workload identity and API permissions. mTLS authenticates the peer at the connection layer; it does not automatically grant all business permissions.

## 13. Testing API keys and request signing

API keys:

- Valid, active key with the right scope is accepted.
- Wrong, expired, revoked key, or key belonging to another application is rejected.
- Key is not accepted via query string if the contract specifies a header.
- Rotation creates a new key and revokes the old key on schedule.
- Secrets do not appear in logs, traces, or error responses.

Request signing:

- Valid signature for method/path/body is accepted.
- Modifying method, path, body, or signed headers causes signature failure.
- Timestamp outside the freshness window is rejected.
- Used nonce is rejected or handled idempotently per contract.
- Canonicalization is consistent across client, proxy, and server.
- Two concurrent requests using the same nonce cannot both pass the one-time check.

## 14. Testing account recovery

Recovery is another authentication flow and often has lower assurance than normal login if poorly designed.

Test cases:

- Recovery request does not disclose account existence.
- Reset token is random, one-time, and expires properly.
- Wrong, expired, or already-used token is rejected.
- Token only permits the defined reset action, not granting a full session.
- Recovery method change requires verification/step-up.
- Helpdesk recovery requires proofing and approval per policy.
- After recovery, suspicious sessions/refresh tokens/factors are handled per policy.
- Notifications are sent to verified channels.
- Recovery codes and tokens do not appear in logs.
- Rate limits prevent reset and OTP spam.

## 15. Testing the authorization boundary after authentication

Authentication functional tests must confirm the principal is passed properly to the authorization layer, while keeping the two outcomes separate.

- Valid credentials do not automatically grant Admin privileges.
- Client-supplied role claims are ignored.
- Principal only has permissions within assigned tenants.
- Resource ownership is checked server-side.
- Role mapping uses verified issuer/subject/group identifiers.
- Step-up context satisfies the specific action and is still valid.
- Suspended user cannot access resources after session revocation.
- Service identity cannot impersonate a user or another tenant.

A test may authenticate successfully and then receive 403 due to insufficient permissions. That is a correct authentication result and a correct authorization denial; do not mark the login test as failed.

## 16. Boundary, clock, and replay tests

Timing and replay often cause intermittent bugs if only happy paths are tested.

### Clock boundaries

- Token right before, at, and after `exp`.
- Token before and after `nbf`.
- Certificate before `notBefore` and after `notAfter`.
- TOTP inside and outside the step window.
- Session at idle/absolute timeout boundaries.
- Clock skew within tolerance and exceeding tolerance.
- Wall clock rollback/jump does not make timeout durations run backward.

### Replay boundaries

- Used authorization code cannot be exchanged twice.
- Invalid OIDC `state`/`nonce` does not create a session.
- Used TOTP code is rejected per policy.
- Signed request nonce is claimed once across the cluster.
- Retried request with an idempotency key does not create duplicate transactions.
- Refresh token rotation reuse triggers the revocation policy.

Clock tests should use a fake clock or isolated test harness; do not alter production machine clocks. Replay tests must include concurrent requests to catch race conditions in the nonce store.

## 17. Testing the error contract and privacy

Check responses and telemetry as part of the functional contract:

- Non-existent account and wrong password do not reveal account state.
- 401, 403, 429, and 5xx are used with proper semantics.
- Dependency outage is not reported as an invalid password.
- Responses do not contain stack traces, SQL details, or internal hostnames.
- Passwords, OTPs, recovery codes, raw tokens, cookies, and private keys do not appear in logs.
- Metric labels do not contain email, IP, user ID, or request ID.
- Audit events contain the required event ID, timestamp, method, outcome, and reason group.
- Access to audit details is restricted and logged.
- Retention/deletion policies are enforced.

## 18. Selecting test levels and integration depth

It is not necessary to call every real dependency in every test. Select test levels based on the risk of the behavior being verified.

| Test level | Scope | Suitable for |
|---|---|---|
| Unit | Small function/logic | Policy mapping, claim validation helpers, state transitions |
| Component | Single service with dependency test doubles | Password policy, session manager, challenge service |
| Contract | API/protocol boundary | OIDC metadata, token response, error schema |
| Integration | Multiple real components in test environment | DB, session store, JWKS, directory, MFA adapter |
| End-to-end | Browser/API through near-production system | Login, MFA, callback, logout, recovery |
| Compatibility | Different browsers/devices/libraries/versions | WebAuthn, cookies, federation interoperability |

### Purposeful mocking

Mocks are appropriate for simulating timeouts, rare provider errors, or testing local logic. However, integration tests are needed to verify signatures, TLS, WebAuthn, OIDC callbacks, and revocation propagation using real implementations or trusted test providers.

If token verifiers are mocked in every test, the suite might stay green while production accepts the wrong audience. If a real IdP is called in every unit test, the suite becomes slow and flaky. Test layering provides balance.

## 19. Automation and CI

An authentication test pipeline may include:

1. Unit/component tests for policies and state transitions.
2. Contract tests for APIs, token claims, and federation metadata.
3. Integration tests with DB, session store, test IdP, and test MFA provider.
4. Browser/API end-to-end tests for critical flows.
5. Negative tests for invalid credentials, expiry, revocation, and replay.
6. Secret scanning for source, test fixtures, and reports.
7. Regression suite for previously occurred bugs.

### Managing test secrets

- Test secrets are injected from a secret manager/CI protected variables.
- Do not print env vars or request headers to the console.
- Use dedicated test tenants and issuers.
- Test tokens/certificates have short lifetimes.
- Rotate/revoke after jobs or on schedule.
- Do not allow untrusted pull requests to access protected pipeline secrets.

### Flaky tests

Common causes:

- Tests depend on real time and run near `exp`.
- Clock skew between the runner and test IdP.
- Races in the session/nonce store.
- Shared rate-limit state across tests.
- Asynchronous email/SMS/MFA delivery.
- Unisolated callback URLs or browser state.
- Incomplete test cleanup.

Use fake clocks, unique test identities, isolated namespaces, polling with deadlines, and event correlation. Do not retry indefinitely to mask flaky tests.

## 20. Reliability, concurrency, and failure modes

Authentication functional tests must cover operational conditions that can alter outcomes:

- IdP timeout or unavailability.
- JWKS endpoint refresh failure.
- Directory/group lookup timeout.
- Session store read/write failure.
- KMS/HSM signing/decryption unavailability.
- Delayed or undelivered MFA delivery.
- Network retries and duplicate callbacks.
- Multi-region revocation propagation delay.
- Clock skew or host resume.
- Browser closed mid-challenge.

The primary expectation is that the system fails safely per policy, can recover, and does not grant unintended privileges. Tests must also verify that legitimate users have an appropriate retry or support path when dependencies recover.

## 21. Comprehensive test scenario example

**Context:** An employee portal uses OIDC with a corporate IdP, mandatory MFA for admins, and server-side session cookies.

### Scenario: successful admin login

1. Create a test principal with the Admin role in the test tenant.
2. Open a clean browser context and access a protected route.
3. Start the OIDC Authorization Code Flow with `state`, `nonce`, and PKCE.
4. Authenticate at the test IdP and complete MFA.
5. Callback returns to the exact redirect URI.
6. Backend verifies `state`, `code`, PKCE, ID token, issuer, audience, and `nonce`.
7. Backend creates a new session ID and cookie per policy.
8. Access to the protected route succeeds with the right principal.
9. Audit records method, outcome, and request reference without tokens.

### Scenario: incomplete MFA

1. Start the same flow but do not approve MFA.
2. Attempt to access the protected route with the challenge state.
3. System rejects the request because there is no full session yet.
4. Challenge expires; the old callback or response cannot complete login.
5. Metrics record an attempt and a separate challenge outcome.

### Scenario: revocation during an active login

1. Create a session and confirm requests are accepted.
2. Admin/incident workflow revokes the session.
3. Send concurrent requests across multiple app nodes.
4. After the propagation deadline, all nodes reject the old session.
5. Related refresh tokens/grants are handled per policy.
6. Audit records actor, timestamp, and revocation scope.

## 22. Test case template

JSON example illustrating a test case that can be stored in a test management system:

~~~json
{
  "test_id": "AUTH-OIDC-014",
  "requirement": "OIDC callback must validate state and nonce",
  "level": "integration",
  "preconditions": [
    "test user is active",
    "test IdP is configured",
    "browser session has a pending authorization request"
  ],
  "steps": [
    "start authorization code flow",
    "receive callback with mismatched state",
    "observe callback result and session store"
  ],
  "expected": {
    "http_or_ui_result": "authentication rejected",
    "session_created": false,
    "audit_reason": "OIDC_STATE_MISMATCH",
    "secret_logged": false
  },
  "cleanup": [
    "expire test authorization transaction",
    "clear isolated browser context"
  ]
}
~~~

Real test cases should use the organization's schema, link requirements, and store evidence in a controlled location. Do not include real tokens or passwords in JSON test artifacts.

## 23. Authentication testing matrix

| Group | Positive | Negative/boundary | Integration |
|---|---|---|---|
| Password | Correct credential | Wrong, expired, disabled, rate limit | Credential store/verifier |
| MFA/TOTP | Valid code | Wrong, reused, clock skew | Challenge store/provider |
| Push MFA | Approve right request | Deny, timeout, stale challenge | Push adapter |
| Passkey | Valid assertion | Wrong origin, RP ID, challenge, signature | Browser/authenticator/server |
| Certificate | Valid chain | Expired, revoked, wrong SAN/EKU | TLS/mTLS verifier |
| API key | Active key with right scope | Wrong, revoked, expired | Gateway/key registry |
| JWT | Valid signature/claims | Wrong issuer/audience/exp/nbf | JWKS/token verifier |
| OIDC | Completed code flow | State/nonce/PKCE mismatch | Test IdP/callback |
| Session | Valid cookie | Fixation, timeout, revoke | Session store/multi-node |
| Recovery | Valid reset | Reused/expired token | Email/notification/recovery |
| Authorization boundary | Correct role/resource | Cross-tenant, client role spoof | Policy/service layer |
| Error/privacy | Correct error contract | Enumeration/log leakage | Gateway/log/metrics |

Not every row needs the same number of tests. Prioritize by risk, usage volume, recent changes, and failure impact.

## 24. Completion criteria for a test run

A test run can be considered complete when:

- The test suite runs on the specified build and configuration.
- All critical tests have clear pass/fail/blocked results.
- Failures are triaged: product defect, environment issue, test defect, or flaky.
- Test evidence contains no secrets or production data.
- Relevant regressions have been rerun after fixes.
- Known limitations and unrun tests are documented.
- Test report is tagged with commit/build, environment, test data version, and timestamp.
- Tests are never marked pass if skipped or if assertions do not actually verify behavior.

A green suite only proves the tested conditions in that environment. It does not prove all threats have been eliminated or that the system has passed a security review.

## 25. Authentication functional test checklist

- [ ] Test scope and trust boundaries are defined.
- [ ] Requirements have IDs and are linked to test cases.
- [ ] Dedicated test identities/credentials exist for the test environment.
- [ ] Positive, negative, boundary, and state-transition cases are covered.
- [ ] Password policy and credential verification are tested.
- [ ] MFA, TOTP, push, recovery codes, and step-up are tested.
- [ ] Passkey registration/assertion and lifecycle are tested.
- [ ] JWT/opaque tokens, issuer, audience, expiry, and revocation are tested.
- [ ] OIDC state, nonce, PKCE, redirect URI, and code reuse are tested.
- [ ] Certificate chain, validity, mTLS, and workload identity are tested.
- [ ] API keys, request signatures, nonces, and replay are tested.
- [ ] Session rotation, cookie attributes, timeouts, and logout are tested.
- [ ] Account recovery and factor replacement are tested.
- [ ] Authentication is distinguished from authorization.
- [ ] Tenant isolation and resource ownership are checked server-side.
- [ ] Clock skew, concurrency, retries, and dependency outages are tested.
- [ ] Error responses, account enumeration, and privacy are tested.
- [ ] Logs, metrics, traces, and test artifacts contain no secrets.
- [ ] Tests have isolation, cleanup, deadlines, and no uncontrolled flakiness.
- [ ] Results have clear traceability, evidence, owner, and limitations.

## Key takeaways

Authentication functional testing must verify end-to-end behavior from credentials to usable authentication state: challenges, tokens/sessions, factor lifecycle, federation, revocation, and recovery. A passing test must prove the right principal, the right state, and the right permission limits—not merely check response codes or UI elements.

Combine positive, negative, boundary, state, integration, and end-to-end tests; keep test identities/secrets separate; simulate time and dependency failures cleanly; and verify replay, rotation, and revocation across multiple nodes. Separate authentication from authorization, protect test data, and preserve sufficient evidence for traceability without exposing credentials.
