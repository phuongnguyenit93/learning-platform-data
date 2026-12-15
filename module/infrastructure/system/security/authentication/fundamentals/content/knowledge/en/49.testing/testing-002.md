# Authentication negative test — Testing denied authentication scenarios

A login system can pass happy-path tests: the user enters the right password, completes MFA, and receives a session. However, most security flaws hide in abnormal cases: a wrong password still creates a session, an expired token is still accepted due to caching, a certificate with the wrong audience is used for another API, an already-consumed refresh token can mint a new token, or an identity provider failure causes a service to automatically skip verification. Therefore, authentication testing must also prove what the system is **not allowed to do**.

**Authentication negative testing** is the set of tests verifying that a system safely rejects invalid credentials, proofs, session states, protocol contexts, or policy conditions. A good negative test does not just check that the response is an error; it also checks that no session/token is created, no unauthorized side effects occur, no sensitive information is leaked, and security state is not altered unintentionally.

This lesson belongs to the **Testing** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. It connects negative testing with credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners will understand how to model trust boundaries and defend against phishing, replay, and login abuse while building test suites capable of detecting fail-open behavior, bypasses, account enumeration, race conditions, and revocation flaws in authentication systems.

## 1. Learning outcomes

After this lesson, learners can:

- Distinguish positive tests, negative tests, abuse tests, resilience tests, and security regression tests.
- Define security invariants for login, MFA, passkeys, certificates, tokens, sessions, federation, and recovery.
- Design test cases for wrong, missing, expired, revoked, forged, or out-of-context credentials.
- Test fail-closed and deny-by-default behaviors when identity providers, KMS, revocation stores, or replay caches fail.
- Verify that rejected requests create no sessions, tokens, grants, credentials, or unintended side effects.
- Test for account enumeration via messages, status codes, response shapes, timing, and secondary behaviors.
- Test replay, refresh token reuse, nonce reuse, concurrent requests, and race conditions.
- Test issuer, audience, signature, algorithm, scope, subject, actor, and tenant boundaries.
- Design negative tests for OIDC/OAuth, mTLS, WebAuthn, TOTP, recovery, and workload identity.
- Apply contract, integration, property-based, fuzz, and fault-injection tests within the right scope.
- Organize test fixtures, secret handling, and CI pipelines safely and repeatably.
- Evaluate outcomes via security invariants and state evidence rather than relying solely on HTTP status codes.

## 2. Why test denied scenarios?

Happy-path tests prove that a valid flow can complete. They do not prove that the system will reject a nearly identical request missing a security condition. In authentication, a minor oversight on an error branch can turn into account takeover or privilege escalation.

Examples:

- Wrong password, yet the code still calls the session creation function because the account-status check branch is misplaced.
- JWT with a valid signature, yet the wrong audience is still accepted by the API.
- Valid TOTP code, yet an expired challenge can still be reused.
- Consumed refresh token is accepted a second time when two requests run concurrently.
- Expired certificate is still accepted because a proxy caches old verification results.
- Authorization server timeout causes the gateway to switch to a mode that skips authentication.
- Valid password reset token is not bound to its purpose, allowing it to be used to change an email address.

Negative tests must verify both **rejection** and **consequences of rejection**. A 401 response is insufficient if the backend already created a session, sent a payment request, or recorded MFA enrollment before returning the error.

### 2.1. Security invariants

A security invariant is a condition that must always hold true whether a request succeeds, fails, is retried, or encounters system errors. Examples:

- No authenticated session exists if password/MFA/passkey proof has not been fully verified.
- Tokens are only accepted for the right issuer, audience, validity period, and policy.
- Revoked credentials cannot mint new privileges once revocation takes effect per SLA.
- A one-time challenge cannot be consumed twice.
- Clients cannot self-assert subject, role, or tenant to escalate privileges.
- Dependency failures do not automatically turn into authentication success.
- Public errors do not disclose whether a principal exists when policy requires anti-enumeration.
- All sensitive side effects occur only after successful authentication and authorization.

### 2.2. Negative testing is not just sending garbage data

A valuable test must specify the security condition under test, the credential acceptance point, and the expected post-rejection state. Sending random strings to every endpoint may find crashes, but it does not replace testing protocol semantics, lifecycles, and trust boundaries.

## 3. Classification of authentication tests

| Test type | Goal | Example |
| --- | --- | --- |
| Positive/authentication success | Valid flows work | Correct password and valid MFA create a session |
| Negative/authentication denial | Invalid credentials or contexts are rejected | Expired token is rejected |
| Authorization negative | Authenticated principal lacks permission | User A cannot read tenant B's resources |
| Abuse/security test | Verify anti-abuse controls | Password spraying is rate-limited |
| Replay test | Replayed one-time proof/token fails | Used DPoP `jti` is rejected |
| Concurrency/race test | State is not corrupted under concurrent requests | Two refresh requests do not create two token branches |
| Resilience/fault-injection | Dependency failures do not fail-open | Revocation store timeout denies sensitive operations |
| Privacy/enumeration test | Responses do not leak data | Unknown account and wrong password have equivalent public responses |
| Regression test | Old security bugs do not reappear | Wrong-audience token remains rejected after refactor |

A comprehensive test suite combines multiple types. Not every negative test needs to run at every layer: unit tests verify decision logic quickly; integration tests verify boundaries with IdP/KMS/database; end-to-end tests prove real-world behavior; fault-injection tests check behavior when dependencies are down.

## 4. Defining test boundaries and test oracles

Before writing tests, define:

- **System under test:** authentication service, gateway, IdP integration, API, service mesh, or end-to-end flow.
- **Trust boundaries:** client, browser, gateway, backend, identity provider, resource server, device, or workload.
- **Credential under test:** password, OTP, passkey assertion, certificate, API key, access token, refresh token, or session.
- **Invalid condition:** invalid signature, expired, revoked, wrong audience, missing scope, wrong issuer, replay, or binding mismatch.
- **Expected decision:** reject, challenge, throttle, retryable error, or temporary unavailable.
- **Expected state:** no session/token/grant created; no credential modified; no side effect executed.
- **Observable evidence:** response, database state, audit event, downstream call count, cache state, and propagation acknowledgement.

### 4.1. Test oracle

A test oracle is the basis for determining the correct outcome. For authentication, the oracle should not simply be “status != 200”. Verify:

1. Request is rejected per contract.
2. No new authenticated session exists.
3. No new access/refresh token or delegated grant exists.
4. No unintended credential/account modifications occurred.
5. No unauthorized downstream operations occurred.
6. Audit records the right event/reason category without containing secrets.
7. Retrying the same request does not trigger a second side effect.

### 4.2. Pre- and post-test state

Snapshot fixture state before sending requests: account status, credential references, session count, token family state, recovery challenges, and downstream mock call count. After the test, compare against expected state. This catches “error response returned, yet side effect already happened” bugs.

## 5. Test matrix for password authentication

Password login needs verification across credential checking, account state, rate limiting, and session creation.

| Condition | Expected result | State to verify |
| --- | --- | --- |
| Wrong password | Reject per public error contract | No session/token created |
| Non-existent principal | Reject without revealing existence | Public response equivalent to wrong password |
| Empty/missing password | Reject input | No unbounded KDF call or session created |
| Password exceeds input limit | Reject safely | No silent truncation, no resource exhaustion |
| Different Unicode/normalization | Handle per consistent policy | No ambiguity between registration and login |
| Malformed verifier format | Reject and record diagnostics | No fallback to weak hashes |
| Disallowed KDF algorithm | Reject/route to migration flow | Never blindly accept arbitrary DB-specified algorithms |
| KDF parameters exceed limits | Parser rejects | No unbounded CPU/RAM allocation |
| Correct password, disabled account | No session created | Account state not leaked before verification |
| Correct password, locked account | No session created per policy | Lockout cannot be bypassed via another endpoint |
| Correct password, reset required | Require password change flow | Full-privilege session not issued yet |
| Correct password, MFA required | Create only pre-auth/challenge state | Authenticated session not created yet |
| Repeated wrong passwords | Rate limit/throttle per policy | No easy permanent DoS lockout |
| Legacy verifier | Verify per migration policy | Rehash only after success, never overwrite new password |

### 5.1. Timing and enumeration checks

Run multiple iterations with:

- Non-existent principal.
- Existing principal with wrong password.
- Existing disabled/locked principal.
- Legacy verifier and current verifier.

Compare status, body, headers, response length, and latency distributions. Requests do not need to take identical wall-clock time; you must prove there is no consistent difference sufficient to classify accounts. Use a dummy KDF for non-existent principals and rate limiting to balance risk.

### 5.2. Password reset checks

- Wrong, expired, revoked, or already-used reset tokens must be rejected.
- Password reset tokens must not be usable to change email/MFA.
- Tokens must be bound to principal and purpose.
- Two concurrent requests consuming the same token must allow at most one transaction to succeed.
- Responses must not disclose whether an email exists.
- New passwords must be stored using the current KDF and a fresh salt.
- Old sessions/refresh families are handled per policy after reset.

## 6. Test matrix for MFA and passkeys

### 6.1. TOTP and challenges

| Condition | Expected result |
| --- | --- |
| Wrong OTP | Reject; no session created |
| OTP outside time window | Reject per clock-skew policy |
| Correct OTP, expired challenge | Reject |
| Already-used OTP in one-time challenge | Reject replay |
| Challenge belongs to another principal | Reject |
| Mismatched challenge purpose | Reject |
| Revoked/canceled challenge | Reject |
| Repeated OTP guesses | Rate limit/throttle and audit |
| Unverified TOTP enrollment seed | Not usable as an active factor |
| Two requests consuming the same challenge | Atomic consume allows only one request to succeed |

Test clock skew using a fake/frozen clock instead of sleeping in tests. Check both before and after window boundaries.

### 6.2. Push MFA

- Non-existent challenge ID or one belonging to another user is rejected.
- Approvals from devices not bound to the challenge are rejected.
- Expired or canceled challenges cannot be approved.
- Repeated approvals do not create multiple sessions or side effects.
- Wrong challenge number matching is rejected.
- Push provider timeout is never treated as approval.
- Multiple challenges within a short window trigger abuse policy.

### 6.3. Passkeys/WebAuthn

Test scenarios:

- Invalid signature.
- Non-existent credential ID or one not belonging to the principal.
- Wrong, expired, or already-used challenge.
- RP ID or origin mismatch.
- Wrong client data type.
- User presence/verification fails policy.
- Abnormal authenticator counter/backup state per policy and authenticator semantics.
- Replayed assertion.
- Disabled/revoked credential.
- New credential added from a flow lacking sufficient re-authentication.

Do not automatically assume every non-incrementing authenticator counter is an attack; many synced passkeys have different counter semantics. Tests must match the actual WebAuthn profile and policy.

### 6.4. Recovery codes

- Wrong, expired, used, or cross-account codes are rejected.
- Codes are consumed only once, even under concurrent requests.
- Old code sets are revoked when generating a new set per policy.
- Responses do not disclose remaining code count to unauthenticated callers.
- Recovery does not silently skip required independent verification steps.

## 7. Test matrix for certificates and workload identity

Certificate authentication requires verifying chain, identity binding, usage, expiry, trust domain, and revocation.

| Condition | Expected result |
| --- | --- |
| Expired certificate | Reject |
| Certificate before `notBefore` | Reject |
| Untrusted chain | Reject |
| Issuer/CA not in allowlist | Reject |
| SAN/URI SAN does not match workload | Reject |
| Inappropriate EKU/key usage | Reject |
| Revoked certificate | Reject per revocation SLA |
| Private key does not match certificate | TLS/authentication fails |
| Staging certificate used in production | Reject due to trust domain/environment mismatch |
| Stale or replayed workload attestation | Identity issuer rejects |
| Wrong federation issuer/subject/audience | Do not issue token |
| Disabled service account | Do not issue new credentials; handle old ones per policy |
| Metadata endpoint failure | Do not fall back to static secrets outside policy |

### 7.1. Negative tests for mTLS

Test both directions:

- Client rejects server certificate with wrong hostname/issuer/expiry.
- Server rejects client certificate with wrong trust domain/identity/usage.
- Proxies cannot self-assert identity headers.
- TLS termination does not break the binding between client certificate and backend principal.
- Trust bundle rotation does not accidentally accept old CAs past the deadline.

## 8. Test matrix for access tokens, refresh tokens, and sessions

### 8.1. Token validation

| Condition | Expected result |
| --- | --- |
| Missing or malformed token | Reject |
| Invalid signature | Reject |
| Algorithm outside allowlist | Reject |
| Untrusted issuer | Reject |
| Audience does not match API | Reject |
| Past expiry | Reject |
| Future not-before | Reject |
| Missing scope | Authentication may succeed, but authorization denies |
| Tenant/subject mismatch | Reject |
| Non-existent or retired Key ID | Reject per key rotation policy |
| Revoked token | Reject per committed revocation mechanism |
| Token with invalid claim type/value | Reject safely without crashing |

### 8.2. Refresh token rotation

- Wrong/unknown refresh token is rejected.
- Expired/revoked/consumed tokens do not issue new tokens.
- Reuse detection triggers when a consumed token returns.
- Two concurrent requests do not produce two valid descendant tokens.
- Lost responses and retries are handled per idempotency policy.
- Revoked token families cannot be refreshed via descendants.
- Mismatched client binding is rejected.
- Disabled accounts or revoked sessions cannot refresh.

### 8.3. Sessions

- Non-existent random session ID is rejected.
- Expired or revoked sessions cannot be used.
- Old sessions are rotated after login/step-up per policy.
- Cookies lacking `Secure`/`HttpOnly`/`SameSite` are not issued in production configs.
- Wrong CSRF token/origin checks are rejected for cookie-authenticated mutations.
- User A's session cannot access User B's data.
- Logout/revocation applies across all nodes per SLA.
- Session fixation test proves pre-login session IDs are not retained as authenticated sessions.

## 9. Test matrix for OAuth, OIDC, and federation

Test authorization requests and callbacks:

- Missing, wrong, or already-used `state` is rejected.
- Wrong or replayed `nonce` is rejected.
- Redirect URI not in the allowlist is rejected.
- Expired, used, or wrong client-bound authorization code is rejected.
- Wrong or missing PKCE verifier when required is rejected.
- Wrong ID token issuer/audience/nonce/signature/expiry is rejected.
- Disallowed token exchange client is rejected.
- Subject token with wrong issuer or audience is not exchanged.
- Invalid actor/delegation chain is rejected.
- Federation subject/tenant/environment mismatch against trust policy is rejected.
- JWK/JWKS rotation does not cause the system to trust keys outside configured issuers.

Do not test the JWT parser in isolation. End-to-end tests are needed to verify that callback state, session creation, and token storage do not happen when protocol validation fails.

## 10. Test matrix for account linking and recovery

- Never auto-link two accounts solely because email strings match.
- An external issuer/subject already linked to another principal cannot be hijacked.
- Link requests lacking re-authentication or proof-of-control are rejected.
- Unlinking the last credential does not strip an account of all recovery paths outside policy.
- Recovery challenges with wrong purpose/subject/tenant are rejected.
- Support overrides cannot bypass approval/audit.
- Changing recovery email/phone requires step-up and notification per policy.
- Disabled accounts cannot create new links or recovery grants.
- Recovery sessions have restricted scopes and do not automatically become full sessions before completion.
- Concurrent link/unlink operations do not produce conflicting mappings.

## 11. Fail-closed and fault-injection tests

A critical negative test is inducing controlled dependency failures to verify the system does not automatically bypass authentication.

| Dependency/failure | Behavior to verify |
| --- | --- |
| Identity provider timeout | Do not create authenticated session; return temporary error per contract |
| JWKS endpoint unavailable | Use valid cached keys per policy or fail closed; never skip signature checks |
| KMS/HSM unavailable | Never skip signing/verification or fall back to weak secrets |
| Revocation store unavailable | Sensitive actions fail closed or use cache within approved SLA |
| Replay cache unavailable | One-time proofs must not be accepted if replay cannot be checked |
| Session database unavailable | Never create fake sessions or return success before state commits |
| MFA provider timeout | Never treat timeout as approval |
| Email/SMS provider failure | Recovery request stays retryable; do not claim sent if not committed per contract |
| Message broker unavailable | Do not lose security events/alerts; use durable outbox or retry |
| Clock skew | Token/challenge validation uses bounded tolerance; never open an infinite window |
| Cross-region network partition | Do not accept two conflicting token family/session states |

### 11.1. Selective fail-closed

Fail-closed means not granting access when required conditions cannot be verified. It does not mean every feature must grind to a complete halt. You may return 503, ask for a retry, or use a valid cache with clear limits. What is forbidden is treating “unable to verify” as equivalent to “authenticated.”

### 11.2. Testing partial failures

For example: password KDF verification succeeds, yet session store commit fails. The system must not return a success token if the session/grant has not committed per architecture. If a token was already emitted before transaction failure, verify cleanup/compensation and ensure no orphaned credentials remain valid.

## 12. Replay, concurrency, and race conditions

Authentication frequently involves stateful operations: consuming challenges, rotating refresh tokens, creating sessions, registering passkeys, or updating recovery methods. These operations must be tested concurrently.

### 12.1. One-time consumption

Run N concurrent requests with the same nonce, OTP challenge, or recovery code. The expected outcome is at most one successful consumption; remaining requests are rejected or receive the committed idempotent result by design.

### 12.2. Refresh races

Two requests using the same refresh token simultaneously:

- Only one `ACTIVE → CONSUMED` state transition succeeds.
- Do not mint two branches of descendant tokens.
- Retries are distinguished via operation ID/client binding.
- Reuse policy is not bypassed by stale caches.
- Family revocation propagates to relevant nodes.

### 12.3. Account state races

Run concurrently:

- Admin disables account during login.
- User changes password during login rehash.
- Session revocation during refresh.
- Passkey deletion during assertion verification.
- IdP unlinking during callback.

The system requires commit ordering and version/state checks so stale operations do not overwrite newer state. Do not issue a session if the account was disabled before the final commit point.

### 12.4. Idempotency

Retrying a valid request should not create duplicate side effects. However, an idempotency key does not replace authentication. Keys must be bound to principal/client, operation, payload hash, and TTL; reusing a key with a different payload must be rejected.

## 13. Privacy and account enumeration in negative tests

Negative tests must inspect externally observable information:

- Error messages/codes.
- HTTP status, headers, redirects.
- Response body size/schema.
- Timing distribution.
- Email/SMS/push side effects.
- Rate-limit behavior.
- State changes observable via other endpoints.

### 13.1. Response parity

For scenarios requiring confidentiality like non-existent principal versus wrong password, compare public responses against the contract. Internal diagnostics may still distinguish reason codes for investigation.

### 13.2. Do not compare just a single run

Timing tests require multiple runs, distributions, and controls for CI/network noise. Use a stable test environment, warm/cold cache scenarios, and the same KDF profile. Set appropriate statistical thresholds; never declare something timing-safe just because two sample requests had similar durations.

### 13.3. Secret redaction

Send a unique test credential marker in requests and verify that logs/traces/errors/queues do not contain the marker in raw form. Check Authorization headers, cookies, OTPs, reset tokens, client secrets, and private key fixtures. Never use real production credentials as test markers.

## 14. Property-based, fuzz, and protocol mutation tests

Beyond hand-written test cases, mutated inputs can verify invariants:

- Missing, mistyped, overly long, duplicate, or non-standard token claims.
- JWT headers with unusual algorithms/key IDs.
- Deep certificate chains, strange extensions, or invalid SAN formats.
- JSON bodies with duplicate fields, Unicode edge cases, or oversized payloads.
- URLs/redirect URIs with alternate encodings, fragments, or host confusion.
- WebAuthn client data/challenges with broken encodings.
- OIDC state/nonce/code values that are empty, duplicated, or replayed.
- Duplicate HTTP headers, unusual whitespace, or casing.

Fuzz tests should target parsers/validators in an isolated environment with CPU/memory/time limits. A passing fuzz test must not create sessions or hit real systems. Seed corpora should contain both valid and invalid cases to avoid testing only crashes.

### 14.1. Property/invariant examples

- For any token failing issuer/audience/expiry policy, the authorization decision can never be `allow`.
- For a given one-time challenge ID, successful consumptions never exceed one.
- For disabled principals, all new logins/refreshes are denied per policy.
- For tenant mismatches, no data from another tenant is returned.
- For invalid proofs, downstream side effect count equals zero.
- For secret markers, no telemetry sink stores the marker intact.

## 15. Test fixtures and safe environments

Authentication tests can accidentally generate usable credentials or send real notifications. Manage fixtures like security assets.

### Principles

- Use a sandbox identity provider or dedicated test tenant.
- Create synthetic user/service accounts; never use real employee accounts.
- Use short-lived test certificates/keys/tokens with restricted scopes.
- Do not use production passwords, OTP seeds, recovery codes, or private keys.
- Mock email/SMS/push; never send to real phone numbers/emails except in approved tests.
- Do not place test tokens in snapshots, golden files, CI artifacts, or logs.
- Reset databases/fixtures cleanly and avoid reusing old token families.
- Use clock injection to test expiry instead of modifying the CI system clock.
- Keep test secrets out of source code and rotate them if exposed.

### 15.1. Test data

Fixtures can represent states:

| Fixture | Purpose |
| --- | --- |
| active-user | Verify valid flows |
| disabled-user | Verify account status |
| user-with-mfa | Verify MFA challenges |
| user-with-passkey | Verify WebAuthn assertions |
| revoked-session | Verify session denial |
| consumed-refresh-family | Verify refresh reuse |
| expired-certificate | Verify certificate expiry |
| wrong-audience-token | Verify resource boundaries |
| tenant-a-user / tenant-b-resource | Verify tenant isolation |
| workload-with-limited-scope | Verify service authorization |

Fixtures should be freshly created per test run or isolated namespace. Never let one test mutate state in a way that makes other tests pass/fail inconsistently.

## 16. CI pipelines and release criteria

A pipeline can be divided into:

1. **Unit tests:** password verifier policy, token claim validation, state transitions, error mapping.
2. **Component tests:** authentication service with fake IdP/KMS/session store.
3. **Integration tests:** test tenant with IdP, database, cache, message broker, and service mesh.
4. **Contract tests:** issuer/consumer token claims, error schemas, mTLS identity, and event schemas.
5. **Security regression tests:** past bugs, replay, enumeration, audience confusion, privilege escalation.
6. **Fault injection:** timeouts, unavailable dependencies, partial commits, stale caches, and clock skew.
7. **End-to-end tests:** browser/mobile login, MFA, logout, recovery, and sensitive operations.

### 16.1. Release gates

Do not release if:

- Invalid credentials can create an authenticated session.
- Wrong issuer/audience/signature or expired tokens are accepted.
- Replayed one-time proofs/challenges trigger a second side effect.
- Refresh races produce multiple valid descendant tokens.
- Dependency outages cause authentication to fail-open outside policy.
- Cross-tenant access tests succeed.
- Error responses leak account existence or secrets.
- Revoked credentials continue to be accepted beyond SLA.
- Test logs/artifacts contain credential markers or secrets.

Not every test needs the same runtime budget. Run fast tests on every commit; heavier distributed/fault-injection tests can run in appropriate pipelines, but critical release gates must be automated and have an owner.

## 17. Pseudocode: negative authentication testing

Example illustrating a test checking both response and side effects:

~~~ts
test("expired token is denied without side effects", async () => {
  const fixture = await testIdentity.createPrincipal({
    status: "ACTIVE",
    scopes: ["orders.read"]
  });
  const expiredToken = await testTokens.issue({
    subject: fixture.subject,
    audience: "orders-api",
    expiresAt: testClock.nowMinusSeconds(30)
  });

  const before = await testState.snapshot({
    subject: fixture.subject,
    includeSessions: true,
    includeTokenFamilies: true,
    includeDownstreamCalls: true
  });

  const response = await api.get("/orders", {
    headers: { Authorization: "Bearer " + expiredToken }
  });

  const after = await testState.snapshot({
    subject: fixture.subject,
    includeSessions: true,
    includeTokenFamilies: true,
    includeDownstreamCalls: true
  });

  expect(response.status).toBe(401);
  expect(after.sessions).toEqual(before.sessions);
  expect(after.tokenFamilies).toEqual(before.tokenFamilies);
  expect(after.downstreamCalls).toBe(before.downstreamCalls);
  expect(await telemetry.containsSecret(expiredToken)).toBe(false);
});
~~~

This is pseudocode; exact syntax depends on the test framework. In real tests, never print tokens on assertion failures. Test helpers should compare references/states without leaking secrets into output. For APIs with introspection/revocation, additionally check decisions at the resource server and propagation SLA.

## 18. Testing example: incomplete MFA yet session created

A bug was discovered: after a correct password, the login endpoint creates a session cookie before the MFA challenge finishes. If a user skips the MFA endpoint while keeping the cookie, they can call APIs as if logged in.

### Test case

1. Create a user fixture requiring TOTP.
2. Submit the correct password to the login endpoint.
3. Receive the pre-auth challenge and verify the state is unauthenticated.
4. Do not submit an OTP; try using any received cookies/tokens to call protected APIs.
5. Verify the protected APIs reject the calls.
6. Check the session store has no authenticated session; if a pre-auth session exists, its scope only permits completing MFA.
7. Submit wrong/expired OTPs and repeat the challenge; no full session is created.
8. Submit the correct OTP; only now is an authenticated session created per policy.
9. Verify the session ID rotates from pre-auth to authenticated if required by the architecture.
10. Verify audit and telemetry contain no passwords/OTPs/tokens.

### Invariant

Successful password verification proves only one factor. When policy requires MFA, full access is granted only after a valid challenge is consumed and authentication state is committed.

## 19. Acceptance criteria and comprehensive test summary

| Group | Mandatory negative cases | PASS evidence |
| --- | --- | --- |
| Password | Wrong, missing, legacy, malformed verifier, disabled account | No full session; safe response; accurate audit |
| MFA | Wrong/expired/replayed OTP, push timeout, challenge mismatch | No authenticated session or side effects |
| Passkey | Wrong signature/challenge/origin/RP ID, revoked credential | Assertion rejected |
| Certificate | Wrong chain/issuer/SAN/EKU/expiry/revocation | TLS/client authentication fails |
| Access token | Wrong signature/issuer/audience/expiry/scope | Resource server rejects |
| Refresh token | Consumed/revoked/expired, family race, client mismatch | No descendants issued outside policy |
| Session | Expired/revoked/fixation/CSRF/cross-user | Protected resource rejects |
| OAuth/OIDC | Wrong state/nonce/PKCE/redirect/code/issuer | Callback creates no session/token |
| Recovery | Wrong purpose/subject/expiry/replay | Credential/account unmodified |
| Account linking | Already-linked external subject or missing proof | Mapping unchanged |
| Workload | Stale attestation, wrong issuer/audience, revoked cert | No workload credential issued/accepted |
| Distributed | Stale revocation cache, delayed event, node partition | Validator complies with SLA; no fail-open |
| Privacy | Enumeration/timing/secret logging | Safe public response; telemetry contains no secrets |
| Concurrency | Simultaneous consume/refresh/link/update | Consistent state transitions, no duplicates |
| Resilience | IdP/KMS/session/replay store outage | No access granted without required evidence |

### Test quality metrics

Track coverage by security invariant, protocol branch, credential type, trust boundary, and failure mode. Measure regression case count, flaky test count, percentage of negative tests with state assertions, verified propagation time, and defects caught pre-release. Code coverage alone does not prove security denial paths have been tested.

## 20. Self-check exercise

A platform supports passwords, passkeys, TOTP, OIDC login, and API access tokens. A new release modifies authentication middleware and the refresh token store. After deployment, the development team must prove the changes did not open any bypass paths.

Tasks:

1. List the security invariants that must hold for login, MFA, tokens, and sessions.
2. Design a negative test matrix for wrong password, incomplete MFA, wrong-audience token, and revoked session.
3. Create a test for two concurrent refresh requests using the same token.
4. Describe how to fault-inject timeouts for IdP, JWKS, KMS, and the revocation store.
5. Design a test proving responses do not disclose account existence.
6. Verify no sessions/tokens/downstream side effects occur when requests are rejected.
7. Propose safe fixtures and how to protect secrets in CI artifacts.
8. Build release gates for critical regressions.

**Evaluation hint:** a good answer states both expected decision and expected state, tests both responses and side effects, covers races/failures/privacy, and provides evidence at the validator. Never treat HTTP 401 as sufficient proof if the system still created a session or ran backend operations.

---

**Key takeaways:** authentication negative tests prove that the system properly rejects invalid credentials or trust contexts. For every test, define the **rejected condition, security invariant, response contract, and post-request state**. Verify passwords/MFA/passkeys/certificates/tokens/sessions/federation/recovery, replay and concurrency, dependency outages, privacy, and downstream side effects. A request returning 401 can still be a security vulnerability if a session was created or an unauthorized action ran. Use isolated fixtures, never use production secrets, and turn critical invariants into automated release gates.
