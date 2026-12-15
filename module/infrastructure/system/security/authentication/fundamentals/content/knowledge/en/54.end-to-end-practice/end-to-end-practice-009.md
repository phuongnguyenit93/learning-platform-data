# Testing Failure Flows

An authentication flow is secure only when the system handles both successes and failures properly. Users typing wrong passwords, expired MFA codes, replayed passkey assertions, identity provider timeouts, or unwritable session stores are all realistic operational events. Testing only the happy path risks missing bugs such as issuing tokens after failed authentication, leaving challenges reusable, creating half-baked sessions, or leaking account existence.

This lesson guides designing and executing end-to-end tests for failure flows in identity authentication systems. Scope spans credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Focus lies on verifying observable behavior across system boundaries, post-failure state, and security invariants.

After this lesson, learners can:

- Classify failures into expected authentication denials, policy denials, or operational errors.
- Describe trust boundaries and states to inspect in an authentication flow.
- Write negative scenarios for passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and recovery.
- Verify failures never produce unintended tokens, sessions, or access.
- Deterministically test timeouts, retries, replay, race conditions, rate limits, and dependency outages.
- Collect evidence from APIs, UI, test databases, and audit events without exposing secrets.

## 1. What Is a Failure Flow?

A failure flow is a legitimate execution path in the processing model where a precondition fails or a dependency cannot finish its work. The right outcome may be denial, prompting a retry, switching authentication methods, or returning a temporary error. Not every error response is a bug. A bug arises when actual behavior violates the contract, corrupts state, or weakens security boundaries.

Distinguish three categories:

| Category | Example | Expected Outcome |
|---|---|---|
| Authentication denial | Wrong password, invalid passkey signature, wrong OTP | No authenticated identity established; no permissions granted |
| Policy denial | Locked account, device fails assurance, disabled user | Policy properly enforced; safe message; internal reason recorded |
| Operational error | Auth database timeout, MFA service unresponsive, session store write failure | Fail closed at security boundaries; retryable response where fit; no half-baked state |

Some scenarios span categories depending on contracts. For instance, an expired OTP is an authentication denial; an unreachable OTP delivery service is an operational error. Never lump everything under a generic “login failed” test label and ignore state and recovery differences.

A solid failure test answers four questions:

1. Which condition caused the flow to fail?
2. What do the user and client observe?
3. Which state changed, and which state must strictly remain unchanged?
4. What evidence proves the system denied properly, caused no dangerous side effects, and can still recover?

## 2. Modeling Flows and Trust Boundaries

A typical login flow traverses multiple components. The browser or app sends a request; the gateway validates and rate-limits; the authentication service picks a method; verifiers check credentials; MFA or an identity provider may be invoked; token issuer and session store establish login state; the audit pipeline records outcomes.

~~~mermaid
flowchart LR
    U[Browser or app] --> G[Gateway and rate limiter]
    G --> A[Authentication service]
    A --> V[Credential verifier]
    A --> M[MFA or Passkey service]
    A --> I[Identity Provider]
    V --> A
    M --> A
    I --> A
    A --> P[Policy and account state]
    P --> T[Token issuer]
    T --> S[Session store]
    A --> L[Audit and security events]
    T --> L
    S --> U
~~~

Every arrow is a boundary to scrutinize. Requests can be tampered with, replayed, or originate from untrusted clients. Dependencies can lag, fail, or return partial data. Replica reads can be stale. Processes can crash mid-write. End-to-end tests must observe effects across these boundaries rather than merely calling a password-check function.

For each flow, identify:

- **Actor:** user, administrator, workload, or identity provider.
- **Subject:** the account or principal being authenticated.
- **Credential:** password, OTP, passkey, certificate, or federated assertion.
- **Challenge:** nonce, state, transaction ID, or MFA challenge binding the request.
- **Context:** origin, RP ID, audience, issuer, tenant, device, time, and assurance level.
- **Decision:** accept, deny, step-up, retry, or temporary failure.
- **Artifacts:** tokens, cookies, sessions, recovery codes, audit events, and outbound notifications.

Never treat client-sent values like user ID, tenant ID, role, email, or assurance level as verified truth. The system must bind them server-side via credentials, challenges, and policies.

## 3. Security Invariants to Preserve on Failure

Before writing tests, turn security requirements into testable invariants. An invariant states what must always hold even when a mid-flow step fails.

### 3.1 Never Authenticate on Invalid Proof

If credentials are wrong, expired, revoked, challenge-mismatched, or violate policy, the principal must never transition to authenticated. A UI error message alone does not prove this; inspect tokens, cookies, sessions, and access to protected endpoints.

### 3.2 Never Grant Access from Partial State

If password verification passes yet MFA fails, the system must not issue an access token carrying full login privileges. If an intermediate token exists in a multi-step architecture, it must be tightly scoped—for instance, allowed only to finish MFA—with narrow audience and scope, short lifetime, and rejected by business APIs.

### 3.3 Challenges and Single-Use Codes Are Consumed Exactly Once

Challenges, OTPs, recovery codes, and authorization codes must bind to the exact transaction, subject, and lifetime. Once consumed, subsequent attempts must fail. On failure, rules for keeping, cancelling, or retrying challenges must be explicit so old challenges never turn into replayable credentials.

### 3.4 State Transitions Must Be Atomic

Never let a mid-flight error leave inconsistent state, e.g.:

- Challenge marked completed yet token not issued and client cannot resume.
- Session created yet response fails so client gets no cookie while session remains valid.
- Recovery token consumed yet password unchanged.
- Identity link written before account ownership verification completed.

If a single cross-component database transaction is impossible, design state machines, idempotency keys, outboxes, or compensating reconciliation.

### 3.5 Fail Closed at Authorization Boundaries

When unable to verify signature, revocation state, policy, or session, deny access. Never interpret “unable to check” as “valid.” Conversely, dependency outages should not misreport as “user entered wrong password”; preserve internal distinctions for operations.

### 3.6 Do Not Disclose Secrets or Account Existence

Public responses should not overly distinguish “email not found,” “wrong password,” and “account locked” if account enumeration is prohibited. Internal audit events still need granular reason codes for investigation. Never log passwords, OTPs, access tokens, refresh tokens, cookies, recovery URLs, private keys, or full assertions.

### 3.7 Retries Must Not Create Extra Access or Side Effects

Retrying after a timeout must not spawn duplicate sessions, send unintended duplicate recovery emails, consume a challenge multiple times, or execute credential changes twice. Retry outcomes must rely on idempotency and transaction state rather than assuming clients send once.

## 4. Categorizing Failure Points to Build a Test Matrix

The table below is a starting point. In actual implementations, add error codes, HTTP statuses, UI copy, and retry policies per product contracts.

| Failure Point | Test Trigger | Core Security Expectation |
|---|---|---|
| Incorrect credential | Wrong password or OTP | Not authenticated, no token/session |
| Expired credential | OTP, challenge, or recovery token past TTL | Denied; no silent extension |
| Revoked credential | Revoked passkey, certificate, or refresh token | Denied even if signature/format remains valid |
| Context mismatch | Wrong origin, RP ID, issuer, audience, tenant, or nonce | Denied; never trust client-asserted context |
| Replay | Resubmit challenge, assertion, code, or recovery token | At most one transaction accepted |
| Account policy | Disabled, locked, suspended, or step-up needed | Policy enforced; no sensitive status leaked |
| Rate limit | Repeated failures or continuous resends | Blocked per policy; no bypass via alternate endpoints |
| Dependency timeout | Slow MFA, IdP, database, or session store | No permissions granted without required proof |
| Dependency error | HTTP 5xx, TLS error, malformed payload | Fail closed; telemetry and recovery path present |
| State write error | Commit fails or uncertain commit outcome | No inconsistent session/credential state |
| Race condition | Two concurrent requests use same code | At most one successful consumption |
| Key rotation | Old key ID invalid or stale cache | Accept only keys within trust policy |

Not every error must return the same HTTP status. For instance, 401 fits failed authentication, 429 fits rate limits, and 5xx fits dependency failures. However, some APIs intentionally normalize responses against enumeration. Test against actual API contracts rather than forcing status codes from generic examples.

## 5. Designing End-to-End Tests

### 5.1 Testing at the Right Boundaries

An end-to-end test should traverse components users genuinely rely on: public UI or API, gateway, authentication service, verifiers, policy, and session/token stores. External dependencies may use test doubles when isolating faults, yet keep at least an integration suite with near-production configs to verify real contracts.

Distinguish three tiers:

- **Unit tests:** verify small logic like expiry checks or reason code mapping. Fast and broad branch coverage.
- **Integration tests:** verify contracts between auth services and databases, verifiers, MFA adapters, token issuers, or session stores.
- **End-to-end tests:** verify full client-visible behavior across chosen boundaries, including final state and side effects.

Avoid turning every data permutation into an E2E test. Cover details via unit and integration tests, selecting representative high-risk paths for E2E.

### 5.2 Writing Given / When / Then Tests

Every test should specify:

- **Given:** account, credential, policy, clock, dependencies, and initial state.
- **When:** exact request or injected fault.
- **Then:** public response, authentication state, tokens/sessions, challenges, side effects, and audit events.

Example:

- Given: active account, valid password, TOTP MFA enabled, and valid challenge.
- When: user enters a wrong OTP.
- Then: MFA step is denied; no completed session exists; challenge handled per policy; attempt recorded; UI displays safe error; next request obeys retry limits.

Checking only that the response contains “Invalid code” does not prove the security invariant.

### 5.3 Locking Contracts Across Observation Layers

For any failure flow, inspect at least these layers:

| Layer | Inspection Question |
|---|---|
| UI/client | What does the user see? Are account existence or internal details leaked? Do retry/fallback buttons match state? |
| HTTP/API | Do status, error code, schema, headers, and cache behavior match the contract? |
| Authentication state | Was the principal marked authenticated? Was assurance level wrongly elevated? |
| Token/session | Were any new access tokens, refresh tokens, cookies, or sessions created? Were old tokens revoked on schedule? |
| Challenge/credential | Is the challenge still valid or consumed? Can single-use codes be reused? |
| Side effects | Were unintended emails, SMS, pushes, webhooks, or identity links triggered? |
| Audit/telemetry | Are events present with right reason codes, correlation IDs, and timestamps? Are secrets absent from logs? |

Not every test needs direct database queries. Prefer supported test APIs, fixtures, or audit interfaces. When reading internal state directly, do so strictly in test environments with least privilege.

## 6. Preparing Test Environments and Data

### 6.1 Dedicated Test Accounts and Credentials

Create clearly identified fixtures, such as:

- Active account with valid password.
- Account with TOTP and test-only secret.
- Account with passkey test credential and fixed RP ID/origin.
- Account with certificate fixture of known chain and validity.
- Account with two linked identity providers in test environment.
- Account with fixture-generated refresh tokens, recovery codes, and sessions.

Never use real accounts, live OTPs, production private keys, user recovery links, or unnecessary personal data. Never send live emails/SMS from test suites; use sandbox inboxes, fake gateways, or provider test modes.

### 6.2 Controlling Time

Expiry and not-before cause flaky tests if tied to wall-clock time. Use controllable clocks in services or test environments. Create challenges at time T, then advance the clock past TTL to test expiration. Never sleep for long durations waiting for codes to expire.

If multiple services use separate clocks, test intentional skew. Tests should assert configured tolerances, e.g., allowed drift between issuer and verifier. Never widen tolerances just to make tests pass.

### 6.3 Deterministic Mock Dependencies

Test doubles should be able to simulate:

- Valid success.
- Business denial.
- Timeout before receiving request.
- Timeout after processing request.
- HTTP 5xx.
- Malformed or incomplete schema response.
- Invalid TLS certificate.
- Latency exceeding timeout.
- Stale results from replicas or caches.

“Timeout after dependency processed” is especially critical: the caller does not know whether the operation finished. Retries must not trigger duplicate side effects.

### 6.4 Isolation and Cleanup

Each test should use isolated accounts, challenges, sessions, and correlation IDs. Clean up fixtures afterward via test admin APIs or transaction rollbacks where fit. Parallel tests must never share OTPs or recovery codes. Even if a test fails mid-run, teardown must still revoke sessions and purge temporary data.

## 7. Failure Flows to Test

### 7.1 Passwords and Basic Credentials

Test cases:

1. Non-existent username/email and wrong password.
2. Wrong password on existing account.
3. Disabled, suspended, or locked account.
4. Policy-expired password.
5. Credential reset in another session.
6. Password verifier or credential store timeout.
7. Malformed hash record or deprecated algorithm.
8. Missing fields, oversized inputs, or unusual encodings.
9. Client sends repeated failures across endpoints or IP addresses.
10. Successful request racing against failing requests altering lockout state.

Expectations:

- No authenticated session or token created when credentials are wrong.
- Do not return details revealing account existence if anti-enumeration policy demands uniform responses.
- Rate limits apply across appropriate dimensions like account, IP, device, or risk signals; never rely solely on a client-supplied header.
- Account lockout must not easily allow locking out arbitrary accounts at scale; policy must balance brute-force defense against denial of service.
- Verifier failures record as operational errors, never masquerading as “wrong password” in internal telemetry.
- Passwords never appear in URLs, logs, traces, exceptions, or test reports.

Do not test attempt limits only through UI. Call APIs directly to prove server-side enforcement of rate limits and lockouts. Check alternate login endpoints to ensure limits cannot be bypassed by switching routes.

### 7.2 MFA and OTP

Critical test cases:

| Case | What to Verify |
|---|---|
| Wrong OTP | Denied, increments attempt counter per policy, no session issued |
| Expired OTP | Denied even if format matches |
| Used OTP | Replay denied |
| Valid OTP belonging to another account | Does not authenticate wrong subject |
| Expired challenge | Rejects codes for old challenges |
| Continuous resends | Rate-limited; old codes handled per policy |
| MFA provider timeout | Does not silently skip MFA |
| Push denied | Login does not complete |
| Push unanswered | Waits or times out in proper state; never treated as approved |
| Used recovery code | Subsequent use rejected |
| Two requests using same OTP | At most one consumes successfully |

For TOTP, test time steps, clock skew windows, and whether an accepted code can be reused inside the same time step. For SMS/email OTP, verify codes bind to specific purposes and transactions. An email-change code must never authenticate a login or password reset.

For push MFA, verify approvals bind to the exact login session, device, transaction, and displayed details. An old push notification must never approve a new challenge. If the app shows number matching or transaction details, test that they originate from the server challenge and cannot be altered by the client.

### 7.3 Passkeys and WebAuthn

Passkey/WebAuthn involves more verification rules than a plain digital signature. Test:

- Missing, expired, or consumed challenge.
- Challenge created for a different account or ceremony.
- Client data with non-allowlisted origin.
- RP ID hash mismatch against expected RP ID.
- Challenge in `clientDataJSON` mismatches server-stored challenge.
- Assertion with invalid signature or mismatched credential public key.
- Unregistered or revoked credential ID.
- User presence or user verification flags failing policy.
- Assertion replayed a second time.
- Credential belonging to another account or tenant.
- Request with malformed authenticator data.
- Unexpected changes in clock, counter, or authenticator metadata.

Assertions are signed with the authenticator's private key. The server must verify signatures using the registered public key and check origin, RP ID hash, challenge, and required flags. Never treat a client claim of “passkey verified” as proof.

Authenticator counters do not always increment linearly, especially with synced passkeys across devices. Tests must match deployment policy and authenticator characteristics; do not write a blanket assertion assuming every non-incrementing counter proves replay. Nonetheless, challenges must be single-use and replays of the same assertion must be blocked.

A useful E2E test: log in with a valid passkey, capture the assertion request in the test harness, finish logging in, then replay the exact assertion with the same challenge. The second attempt must fail without creating a new session. Use test data—never capture real users' assertions.

### 7.4 Certificates and Key-Based Authentication

If supporting client certificates or workload certificates, test:

- Expired or not-yet-valid certificates.
- Chain failing to reach configured trust anchors.
- Revoked certificates per supported revocation sources.
- SAN or subject failing to map to an authorized principal.
- EKU, key usage, or algorithm violating policy.
- Validly signed certificate belonging to another tenant or workload.
- Certificate rotation occurring while caches or connection pools retain old state.
- OCSP/CRL service timing out or unreachable.

Policy when revocation sources are unavailable must be defined explicitly by credential type and risk. Tests must confirm fail-closed or approved degraded behavior; never assume “unreachable means not revoked.”

### 7.5 Tokens and Federation

For JWTs or similar tokens, test these failures:

- Invalid signature or disallowed algorithm.
- Missing `kid`, untrusted key, or revoked key.
- `iss` mismatch against configured issuer.
- Wrong `aud` or `azp` for client/resource.
- Expired `exp`, future `nbf`, or out-of-policy `iat`.
- Transaction-mismatched `nonce` or `state`.
- Token sent to another tenant.
- ID token presented as access token or vice versa.
- Client-tampered role/scope claims.
- Token from non-allowlisted issuer.

Never merely decode a JWT to inspect its payload. Decoding does not check signatures. Tests must send tokens to real resource servers or verifiers and confirm access is denied.

For OIDC authorization code flows, test state mismatch, nonce mismatch, expired code, consumed code, redirect URI mismatch, and wrong PKCE verifier. Authorization codes must bind to the right client, redirect URI, and PKCE challenge. Failing callbacks must never create local sessions.

For SAML or similar federation, depending on protocol, test issuer, audience, recipient, destination, validity window, request correlation, signature, and replay protection. Never accept assertions merely because XML parses cleanly. Verify canonicalization/signature validation via trusted libraries; avoid custom parsers or verifiers in test fixtures.

### 7.6 Sessions, Cookies, and Refresh Tokens

After a failed flow, verify no new completed session exists. For pre-existing sessions, explicitly determine whether the old session remains valid, gets revoked, or requires step-up. Never let one failed login unintentionally destroy an unrelated valid session unless policy mandates it.

Scenarios to test:

- Old session ID kept after privilege elevation instead of rotated.
- Cookies enforce `Secure`, `HttpOnly`, and `SameSite` per design.
- Overly broad cookie domain/path or wrong tenant.
- Expired session still accepted by APIs.
- Revoked session still allowed by caches.
- Session store timeout during creation or revocation.
- Expired, revoked, or replayed refresh tokens.
- Refresh token rotation detecting reuse of old tokens.
- Logout failing to revoke sessions or refresh tokens per contract.
- Wrong CSRF token/state on state-changing endpoints.
- Client sends self-selected session ID prior to login (session fixation).

Refresh token rotation tests must span token chains. When an old token replays, the system must enforce reuse policy—typically revoking the token family or forcing re-authentication. Verify timeout retries do not spawn multiple valid token families.

### 7.7 Identity Linking and Account Switching

Linking an identity provider to an existing account is sensitive because it alters access paths. Test:

- User with insufficient assurance requests linking.
- Callback `state` or `nonce` mismatches.
- IdP subject already linked to another account.
- Matching email not verified by the IdP.
- Callback tenant mismatches target account tenant.
- Replayed callback.
- User cancels consent or IdP returns an error.
- Link request times out after IdP processed it.
- Two concurrent requests attempt to link the same external subject.
- Unlinking the last identity leaves the account without valid sign-in methods.

Never auto-link based solely on matching emails unless explicit verification policies and controls apply. Tests must prove external subjects key by issuer, not just email strings. On linking failure, write no partial mappings and never create a session under another identity.

### 7.8 Account Recovery

Recovery is high-risk because it allows replacing credentials or restoring access when old methods are unavailable.

Cases to test:

- Non-existent email/phone; response does not disclose account existence.
- Wrong, expired, consumed, or wrong-purpose recovery token.
- Token targeted at another account or tenant.
- Token replayed after password already changed.
- Two concurrent requests use the same recovery token.
- Email/SMS provider fails before or after accepting delivery.
- User resets password yet old sessions are not handled per policy.
- Lost passkey requesting enrollment of a new passkey.
- Used or revoked recovery code.
- Helpdesk-assisted recovery missing proof or approval.
- Recovery finishes yet audit events or notifications fail to emit.

Recovery tokens require strong entropy, suitably short lifetimes, secure storage (e.g., hashed if design permits), binding to subject and purpose, and single-use consumption. Never log full tokens or send them to analytics. Post-recovery, verify revocation policies for old sessions, refresh tokens, and credentials, and confirm security notifications hit the right channels.

## 8. Testing Dependency Failures and Partial Failures

Dependency failures produce subtle bugs because each component in isolation may appear healthy. Test points where operation outcomes can become ambiguous.

### 8.1 Timeouts at Each Phase

Distinguish:

1. **Timeout before dependency receives request:** operation never started.
2. **Timeout while dependency processes:** caller does not know outcome.
3. **Timeout after dependency committed:** operation may have succeeded despite caller seeing an error.
4. **Late response:** caller already retried or cancelled before the old response arrives.

For example, the MFA service receives an OTP send request, delivers it, and times out returning. If the client retries and triggers another code, resend policy must specify which codes remain valid and cap side effects. With session stores, post-commit timeouts can create a session without delivering the cookie. Idempotency or lookup mechanisms are needed to avoid spawning multiple sessions.

### 8.2 Databases and Consistency

Inject faults at:

- Account state read failure.
- Failed-attempt counter write failure.
- Marking challenge consumed failure.
- Session write succeeds yet audit/outbox write fails.
- Commit succeeds yet connection drops before client receives confirmation.
- Replica returns stale data after credential revocation.

Tests must know which operation is the source of truth and what consistency guarantees exist. Never read from eventually consistent replicas to grant access if they could return revoked credentials or sessions. For audit/outbox, define which events must exist before a transaction completes vs. which can forward asynchronously.

### 8.3 Key Services and Configuration

Test unreachable signing key services, missing key IDs, active key rotations, and stale key caches. Never fall back to default secrets or weak algorithms to “keep the lights on.” Verifiers must accept only keys inside trust configuration.

Misconfiguration tests matter too: missing origin allowlists, wrong RP IDs, issuer URLs pointing to wrong environments, overly broad redirect URIs, or shared audiences across services. These cause valid flows to fail or trust boundaries to widen excessively.

### 8.4 Circuit Breakers and Recovery

If dependencies fail repeatedly, circuit breakers may open. Verify:

- New requests receive compliant temporary errors.
- Zero requests silently bypass authentication steps.
- Once dependencies recover, circuit breakers close per policy.
- In-flight requests do not finish late and mint sessions after clients cancelled.
- Metrics reflect timeout counts, open/half-open/closed states, and latency.

Do not test circuit breakers solely by waiting fixed durations. Use controllable clocks or test configurations to make state transitions deterministic.

## 9. Replay, Retry, and Race Conditions

A flow can be safe sequentially yet break when two requests arrive nearly simultaneously. Resources needing atomic consumption checks include OTPs, challenges, recovery codes, authorization codes, refresh tokens, and identity-link transactions.

Example of two requests submitting the same recovery token:

~~~mermaid
sequenceDiagram
    participant C1 as Client A
    participant C2 as Client B
    participant S as Recovery service
    participant DB as State store
    C1->>S: Consume token X
    C2->>S: Consume token X
    S->>DB: Atomic consume X
    DB-->>S: Success for one request
    S->>DB: Consume X from second request
    DB-->>S: Already consumed
    S-->>C1: Recovery accepted
    S-->>C2: Rejected
~~~

Expected result: only one request wins. If both succeed, a read-then-write race condition exists. Use conditional updates, unique constraints, compare-and-swap, or equivalents. Test at the API tier to prove the real system guards the operation, not merely mocks in unit tests.

A useful concurrency matrix:

| Resource | Contending Operation | What to Verify |
|---|---|---|
| OTP | Two concurrent verifications | At most one successful consumption |
| WebAuthn challenge | Two assertions with same challenge | One ceremony accepted |
| Recovery token | Two password resets | One reset succeeds |
| Refresh token | Two refreshes of old token | Reuse detected per policy |
| Identity link | Two callbacks with same external subject | No duplicate mapping or account takeover |
| Session | Retry create after timeout | No uncontrolled duplicate sessions |

Retries must distinguish retryable vs. non-retryable errors. Wrong credentials should never auto-retry infinitely. Timeouts may retry if requests are idempotent and policy allows. For single-shot operations, persist results by idempotency key or transaction ID. Idempotency keys must bind to principal, endpoint, and appropriate payload; never let one user's key return another user's transaction result.

## 10. Hands-On Example: Password Login Followed by MFA Failure

Suppose a multi-tenant learning app requires password and TOTP. The user enters the right password but wrong OTP. Tests must prove a valid password completes only the first step and grants no access to course content.

### 10.1 Preconditions

- Test account active in tenant `school-a`.
- Valid password fixture.
- TOTP enabled; secret lives only in test vault.
- Test clock pinned.
- Session store and audit sink are real test components or observable adapters.
- No prior login session in the active browser context.

### 10.2 Steps and Expectations

1. Open login page and submit valid username/password.
2. Verify server creates an MFA challenge with right TTL, subject, and transaction ID.
3. Verify response contains no access token capable of calling course APIs.
4. Submit wrong OTP.
5. Verify API returns compliant error and UI offers retry.
6. Call an endpoint requiring full login using current cookies/tokens; request must fail.
7. Verify zero new authenticated sessions exist.
8. Verify challenge and failed-attempt counter match policy.
9. Verify audit event has MFA failure reason code and correlation ID.
10. Verify logs/test reports contain no passwords, OTPs, or secrets.

### 10.3 Browser Pseudocode

This is Playwright-style illustrative pseudocode. Selectors, endpoints, and schemas must match actual application contracts.

~~~typescript
test("no session issued when MFA fails", async ({ page, request }) => {
  const account = await fixtures.activeTotpAccount("school-a");
  const browserContext = page.context();

  await page.goto("/login");
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page.getByText("Enter your verification code")).toBeVisible();

  const challengeId = await fixtures.lastChallengeId(account.id);
  expect(challengeId).toBeTruthy();

  await page.getByLabel("Verification code").fill("000000");
  await page.getByRole("button", { name: "Verify" }).click();

  await expect(page.getByText("The code could not be verified")).toBeVisible();

  const protectedResponse = await request.get("/api/courses", {
    headers: await fixtures.currentBrowserAuthHeaders(browserContext)
  });
  expect([401, 403]).toContain(protectedResponse.status());

  const state = await fixtures.inspectAuthenticationState(account.id);
  expect(state.completedSessions).toHaveLength(0);
  expect(state.challenge(challengeId).failedAttempts).toBe(1);
});
~~~

The pseudocode assumes fixture visibility into state and status codes matching one of two illustrative values. In real tests, never read passwords from logs or print credentials on assertion failures. If the app uses `HttpOnly` cookies, the browser request context must share the cookie jar properly; otherwise use the browser page to call protected endpoints or verified helpers.

### 10.4 Atomic Consume Test Pseudocode

The following illustrates testing two concurrent requests using the same challenge. It does not dictate specific APIs or storage layouts.

~~~java
@Test
void challengeAcceptedOnlyOnce() throws Exception {
    Challenge challenge = fixtures.validChallengeFor(account);

    CompletableFuture<AuthResult> first = async(
        () -> authService.verify(challenge.id(), validAssertion(challenge))
    );
    CompletableFuture<AuthResult> second = async(
        () -> authService.verify(challenge.id(), validAssertion(challenge))
    );

    List<AuthResult> results = List.of(first.get(), second.get());

    assertThat(results.stream().filter(AuthResult::accepted).count())
        .isEqualTo(1);
    assertThat(sessionRepository.countAuthenticatedFor(account.id()))
        .isEqualTo(1);
}
~~~

Tests must create genuine concurrency; sequential calls do not prove race safety. Use barriers/latches in integration tests so both requests hit consumption together. Asserting only one accepted result is insufficient if side effects duplicate; inspect sessions, tokens, challenge state, and audit events too.

## 11. Verifying Responses, UI, and Recovery Experience

Error messages should guide next steps without leaking sensitive data. Check:

- Copy does not reveal whether email exists or account is locked if anti-enumeration policy applies.
- Users know when they can retry, when to recover, or when to contact support.
- Retry buttons do not fire multiple requests on double clicks.
- Loading states end on timeout rather than spinning forever.
- When the MFA provider errors, UI does not imply the user mistyped a code.
- Fallback methods appear only when allowed by account and policy.
- Error pages never display stack traces, SQL errors, provider responses, or tokens.
- Post-login redirects never send users to non-allowlisted URLs.
- When sessions expire, clients clear local state cleanly and return to safe flows.

If responses are normalized against enumeration, tests should not expect distinct error strings per case. Verify identical public copy while checking detailed reason codes in internal audits.

## 12. Audit, Logs, and Telemetry in Failure Flows

Systems cannot operate safely if every failure logs as one line saying “login failed.” Events must enable analysis without holding secrets.

A test event might include:

~~~json
{
  "event": "authentication.denied",
  "subject_ref": "test-subject-42",
  "tenant_ref": "school-a",
  "method": "totp",
  "reason_code": "MFA_CODE_INVALID",
  "outcome": "denied",
  "correlation_id": "test-correlation-91",
  "occurred_at": "2030-04-05T10:15:30Z"
}
~~~

This is an illustrative schema. Use pseudonymous references or test IDs complying with data policy. Never log passwords, OTPs, tokens, cookies, challenge secrets, recovery URLs, or full assertions.

Audit tests should verify:

- Events exist for critical decisions like deny, lockout, revoke, recovery, and identity linking.
- Internal reason codes distinguish credential, policy, and dependency failures.
- Correlation IDs connect steps across gateway, auth service, and provider adapters.
- Timestamps include timezones and precision sufficient to reconstruct order.
- No out-of-contract duplicate events on retry.
- Audit pipeline failures follow policy; mandatory events are never silently dropped.
- Log redaction covers exceptions, request bodies, trace attributes, and telemetry exporters.

Never use raw log line counts as sole proof. An event may emit twice on retry or forwarding; tests must understand event semantics and idempotency keys.

## 13. Suggested Test Matrix

Use the matrix below as an initial backlog. Pick cases matching supported authentication methods.

| ID | Flow | Scenario | Mandatory Outcome |
|---|---|---|---|
| F-01 | Password | Wrong password | No token/session |
| F-02 | Password | Non-existent account | No enumeration per policy |
| F-03 | Password | Disabled account | Denied per policy |
| F-04 | Password | Verifier timeout | Fail closed, operational telemetry |
| F-05 | Password | Repeated wrong attempts | Rate limit/lockout per policy |
| F-06 | MFA | Wrong OTP | Authentication incomplete |
| F-07 | MFA | Expired OTP | Expired challenge rejected |
| F-08 | MFA | OTP replay | Not consumed twice |
| F-09 | MFA | Provider timeout | No MFA bypass |
| F-10 | MFA | Two requests with same OTP | At most one succeeds |
| F-11 | Passkey | Wrong origin or RP ID | Assertion rejected |
| F-12 | Passkey | Wrong challenge | Assertion rejected |
| F-13 | Passkey | Assertion replay | No second session created |
| F-14 | Certificate | Expired certificate | Denied |
| F-15 | Certificate | Revocation service failure | Per fail-closed/degraded policy |
| F-16 | Token | Wrong issuer/audience | Resource server rejects |
| F-17 | Token | Wrong signature or key | Token not accepted |
| F-18 | OIDC | Wrong state/nonce/PKCE | Callback creates no session |
| F-19 | Session | Session store timeout | No access granted from unknown state |
| F-20 | Refresh | Refresh token replay | Reuse detected per policy |
| F-21 | Identity link | Already linked external subject | No takeover or duplicate mapping |
| F-22 | Identity link | Matching unverified email | Not auto-linked |
| F-23 | Recovery | Expired or wrong-purpose token | Credential unchanged |
| F-24 | Recovery | Two requests with same token | At most one consumption |
| F-25 | Recovery | Notification delivery fails | State and retry match contract |
| F-26 | Dependency | Post-commit timeout | Retry creates no duplicate side effects |
| F-27 | Policy | Step-up required | Sensitive operation blocked |
| F-28 | Audit | Event sink fails | Handled per audit durability guarantee |
| F-29 | Tenant | Credential from another tenant | No cross-tenant access |
| F-30 | Session | Logout then reuse cookie | Request rejected |

Expand each row into a full test case with fixtures, steps, assertions, cleanup, and links to security requirements. Label by risk to prioritize scenarios leading to account takeover, cross-tenant access, or unintended token issuance.

## 14. Controlled Fault Injection

Fault injection has value only when tests know where faults trigger and can reproduce them. Common techniques:

- Test adapters for MFA/IdP returning timeouts or malformed schemas.
- Test-environment proxies severing connections at deterministic points.
- Database test fixtures triggering transaction rollbacks or constraint errors.
- Test clocks advancing past expiration timestamps.
- Test-only hooks slowing or failing steps before/after commit.
- Test key sets containing missing keys, stale keys, or invalid signatures.
- Rate limiters tuned to low thresholds in test profiles.
- Barriers/latches synchronizing competing requests.

Fault injection hooks must be restricted to test profiles, impossible to trigger from public requests, and disabled in production. Tests must record fault configurations and correlation IDs for reproducibility.

Never break networks arbitrarily or kill processes in shared environments. Isolate dependencies and blast radius before running chaos tests. A small test with deterministic fault conditions usually provides stronger evidence than causing unexplained system flakiness.

## 15. Reading Results and Root Cause Analysis

When a test fails, investigate in flow order:

1. **Request:** did the client send the right method, payload, cookies, origin, state, and correlation ID?
2. **Gateway:** was the request rate-limited, header-rewritten, or misrouted?
3. **Authentication service:** what state was the state machine in? Was the decision deny or temporary failure?
4. **Verifier/provider:** did the returned outcome match subject, challenge, and transaction?
5. **Policy:** were account, tenant, assurance, and risk context read from trusted sources?
6. **Token/session:** was any artifact created before the flow completed?
7. **Persistence:** did transactions partially commit or yield uncertain commit outcomes?
8. **Audit:** do events have accurate reason codes and correlation IDs?

Use redacted traces and logs. Never ask users for passwords, OTPs, cookies, tokens, or recovery links to debug. If payloads are needed, synthesize them from test fixtures and scrub secrets before attaching.

Flaky tests usually stem from real clocks, shared data, unsynchronized concurrent requests, unstable sandbox dependencies, or missing cleanup. Make time, fixtures, and faults deterministic before raising test-runner retry counts. Retrying tests repeatedly can mask genuine race conditions.

## 16. Integrating Failure Flows into CI/CD

A practical pipeline splits by speed and dependency weight:

- Per commit: unit tests for policies, expiry, token validation, and state transitions.
- Pull requests: integration tests with databases, session stores, and mock adapters.
- Main build: E2E for high-risk failure flows like MFA denial, passkey replay, refresh reuse, and recovery token consumption.
- Scheduled or pre-major release: concurrency, key rotation, dependency timeout, and recovery tests.
- Post-canary deployment: synthetic tests with dedicated accounts and managed test credentials.

Never run tests that lock real accounts or send live notifications in production. Production synthetic tests must use dedicated approved accounts, tenants, endpoints, and data, with cleanup and alerts to avoid confusion with user traffic.

Test reports should show test ID, flow, environment, correlation ID, and redacted reason codes. Never put secrets into CI artifacts, screenshots, videos, traces, or printed environment variables. Manage test secrets via secret stores and rotate upon suspected exposure.

## 17. Common Test Design Mistakes

**Checking HTTP status only.** A 401 response does not prove no hidden session was created. Inspect tokens, cookies, state, and subsequent endpoint access.

**Checking UI messages only.** UI can show an error while the API still grants access. Call protected endpoints to verify real enforcement.

**Mocking every dependency.** Mocks verify local logic yet miss misconfigured issuers, audiences, TLS, cookies, callbacks, or contracts. Keep integration/E2E suites using realistic configs.

**Using sleep to test expiry.** Sleeps slow pipelines and cause flakiness. Use controllable clocks.

**Ignoring side effects.** A rejected login might still create a session, send an erroneous push approval, or write an identity link. Inspect related artifacts.

**Running concurrency tests sequentially.** Two sequential calls create no race. Use barriers to synchronize contention points.

**Ignoring post-commit failures.** Timeouts do not guarantee transactions failed. Test cases where dependencies committed yet responses dropped.

**Asserting identical responses for every error.** Anti-enumeration may require uniform public copy, yet operational failures need distinct internal classification for remediation.

**Printing full requests/responses on test failures.** This leaks credentials and tokens into CI logs. Redact before writing reports.

**Skipping cleanup.** Leftover sessions, challenges, and lockouts pollute other tests. Fixtures need safe teardown even when assertions fail.

## 18. Pre-Completion Test Case Checklist

- [ ] Defined preconditions and initial state.
- [ ] Identified relevant trust boundaries and dependencies.
- [ ] Faults triggered deterministically.
- [ ] UI/API responses match contracts.
- [ ] Principal is not unexpectedly authenticated or elevated in assurance.
- [ ] Zero unauthorized access tokens, refresh tokens, cookies, or sessions.
- [ ] Challenges, OTPs, authorization codes, or recovery tokens hold correct state.
- [ ] Zero duplicate side effects or wrong identity mappings.
- [ ] Retries and concurrent requests tested where relevant.
- [ ] Audit events carry proper reason codes and correlation IDs.
- [ ] Logs, traces, screenshots, and test reports contain no secrets.
- [ ] Tests clean up and run independently of other test fixtures.
- [ ] At least one assertion proves protected endpoints still deny access.

## 19. Applied Exercises

### Exercise A: Replayed OTP

A user submits a valid OTP. The server returns success, yet the response drops in transit. The client resends the identical request. Determine:

1. Which data should the server use to recognize a retried request?
2. If the first attempt consumed the OTP, what should the second return?
3. May two sessions be created?
4. Should audit events record once or twice per system semantics?
5. At which exact point must the test inject a timeout to prove behavior?

Expected outcome: a repeatable test confirming a single authentication transaction with zero duplicate side effects.

### Exercise B: IdP Timeout After Callback

The identity provider processed the authorization code, yet the application callback timed out before saving the local session. The user retries the old callback.

Describe how tests verify codes cannot be reused, `state`/`nonce` remain bound, local sessions are not duplicated, and users get appropriate recovery guidance. Distinguish the case where the IdP had not yet processed the code vs. where the code was already consumed.

### Exercise C: Contending Recovery

Two browser tabs open the same recovery link and concurrently submit password resets. Design a barrier-based test where both requests race. Specify final states for recovery token, password hash, old sessions, and audit events. Explain how to verify the account never enters a half-baked state.

### Exercise D: MFA Dependency Outage

The MFA provider returns timeouts. Product wants to let users proceed with another method if their account already has a passkey enrolled.

Design policy and tests proving fallback appears only for eligible accounts, passkeys still undergo full verification, no MFA bypass exists for accounts lacking alternates, and audits record the actual final method used.

## 20. Self-Check Questions

1. Why is asserting HTTP 401 alone insufficient to prove a login failed safely?
2. Distinguish wrong credentials from verifier timeouts. How should both differ in internal telemetry?
3. Why must challenges bind to subject, transaction, and expiry?
4. How do you prove OTPs or recovery tokens are consumed once under two concurrent requests?
5. Why should timeouts never be treated as proof that a dependency did not execute the operation?
6. In WebAuthn, what values must be verified beyond the assertion signature?
7. Why is decoding a JWT not equivalent to verifying a JWT?
8. When an old refresh token replays, which artifacts must be inspected?
9. Why is a matching email not always sufficient to auto-link two identities?
10. Which secrets must never appear in logs and test reports?
11. When the audit sink fails, what requirements govern whether the flow may complete?
12. How do you distinguish a clock-induced flaky test from a real race condition bug?

## 21. Completion Criteria

A quality failure-flow test suite proves three layers:

- **Right decisions:** invalid credentials, challenges, contexts, and policies are denied; dependency errors never flip to acceptance.
- **Right state:** no unauthorized tokens, sessions, identity links, or recovery mutations; single-use operations and retries follow clear semantics.
- **Sufficient evidence:** UI/API, state, side effects, and audits correlate via correlation IDs; secrets stay protected across the entire test lifecycle.

Whenever adding a new authentication method, add both success flows and corresponding failure flows: wrong credentials, expiry, revocation, replay, context mismatch, dependency failures, retries, and recovery. Maintain failure tests alongside code and policies because changes to token issuers, session stores, MFA providers, or account recovery can alter their behavior.

A test case is complete when someone else can read preconditions, reproduce the fault, observe final state, and explain why that outcome upholds the system's trust boundaries.
