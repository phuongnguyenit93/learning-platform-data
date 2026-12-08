# Unit and integration tests for authentication

Authentication is the process of verifying the identity of the person or workload calling an API. An endpoint can be written correctly and still be insecure if the JWT configuration accepts the wrong issuer, the password encoder is configured weakly, sessions are not revoked after logout, or old refresh tokens remain usable after rotation. Therefore, authentication testing must verify both the small internal logic and the entire path from the HTTP request through the security filter, credential verifier, and identity provider to the created principal.

Unit tests help check isolated verification rules such as password checking, token expiration, account state, and MFA policy. Integration tests verify that real components work together properly: the HTTP filter chain, JWT decoder, JWKS, session repository, database, cookies, and endpoint configuration. Only mocking the principal in every test can keep the suite green while the actual application still accepts invalid tokens or bypasses the authentication filter.

In API Security, authentication must be tested independently from authorization. Authentication answers "who is the caller and is the credential valid"; authorization answers "what can the caller do on which endpoint, object, and property". This lesson focuses on verifying identity, credentials, and session/token lifecycle; business access permissions need separate tests.

After this lesson, readers can:

- Define the boundary between unit tests and integration tests for authentication.
- Test passwords, account state, MFA, sessions, API keys, and JWT/OAuth tokens.
- Verify issuer, audience, signature, expiry, not-before, algorithm, and key rotation.
- Write integration tests that go through a real Spring Security filter chain.
- Test cases of missing, invalid, expired, revoked, or forged credentials.
- Create safe, stable test fixtures that do not depend on production secrets.
- Test against account enumeration, brute force, replay, and fail-open misconfigurations.
- Organize a repeatable test suite in CI.

## 1. Identify exactly what needs to be tested

Before writing tests, describe the authentication flow being used. An API may accept multiple credential types or multiple ways of verifying identity.

| Mechanism | Input to verify | Outcome to check |
|---|---|---|
| Password login | Username/email and password | Correct identity, wrong password rejected, account state considered |
| Session cookie | Session ID/cookie | Session found, not expired, not revoked, and bound to the right principal |
| JWT bearer token | Compact token or signed JWT | Signature, algorithm, issuer, audience, timestamps, and required claims |
| Opaque access token | Bearer token | Introspection/lookup returns active and correct metadata |
| API key | Key or key identifier/secret | Valid key, still active, belongs to the right client, and not leaked in logs |
| mTLS/workload identity | Client certificate | Valid chain, validity, SAN/identity, and trust policy |
| MFA | OTP, WebAuthn assertion, or other factor | Factor verified, replay prevented, and bound to the right login session |
| Refresh token | Refresh credential | Correct rotation, reuse detection, expiry, and revocation |

Do not assume every API uses the same flow. Tests must reflect the actual mechanism and trust points: where credentials are received, where they are verified, where the principal is created, where session/token state is stored, and where it is revoked.

### 1.1. Distinguish authentication from authorization in tests

A `401 Unauthorized` test typically checks that authentication has not succeeded or credentials are missing. `403 Forbidden` typically indicates the caller is authenticated but lacks permission. However, the specific status code also depends on the contract and resource-hiding policy.

For example:

- No bearer token sent to an endpoint requiring login: tests authentication, usually expecting `401`.
- Token with an invalid signature or expired: authentication fails, usually `401`.
- Valid token but missing scope/role: authentication succeeds, authorization may return `403`.
- Valid token of user A calling user B's object: this is an object authorization test; do not confuse it with token validation.

The test suite should be named after the layer being verified. This helps the development team know when a test fails whether the bug belongs to credential verification or access policy.

## 2. Layer tests and choose the right test level

A practical strategy combines three layers:

1. **Unit test:** checks pure verification rules without starting a web server or real database. Uses a fake clock, token fixtures, and controlled mocks/fakes.
2. **Integration test:** starts the application or most of the security stack, sends real HTTP requests through the filter chain, and connects to a database/session store or test identity provider.
3. **End-to-end/contract test:** checks the flow from client to identity provider/resource server or OAuth authorization server in a production-like test environment.

| Question | Unit test | Integration test |
|---|---|---|
| How are correct/incorrect passwords handled? | Yes | Can additionally be verified through the login endpoint |
| Is the password encoder configured and called properly? | Test the service with a real encoder or test vectors | Verify the actual bean/config |
| Does the JWT decoder reject wrong issuer/audience? | Can test the validator separately | Must test the decoder/filter chain used by the application |
| Does the endpoint actually require authentication? | Insufficient | Yes, send an HTTP request without credentials |
| Are cookies/sessions created, rotated, and revoked properly? | Test service logic | Test cookies, repository, and real filter chain |
| Does JWKS/key rotation work? | Test key selection/validator | Test decoder fetch/cache/refresh against a simulated JWKS server |
| Does the MFA factor prevent replay? | Test verifier and state logic | Test enrollment/challenge/verification endpoints |

It is not necessary to mock everything in unit tests. A validator algorithm or password encoder can be used directly with fixed keys/test data. Mock external boundaries such as email, SMS, identity providers, or secret stores when the test's goal is not integrating with that provider.

## 3. Unit tests for password authentication

Password authentication typically includes these steps: normalizing the identifier, looking up the account, checking account state, verifying the password hash, applying rate limit/lockout, and creating a session or token. Tests should check each branch and important side effects.

### 3.1. Correct and incorrect passwords

Basic cases:

- Password matches stored hash: authentication succeeds.
- Incorrect password: authentication fails and no session/access token is created.
- Non-existent account: returns a generic error identical to the wrong-password case if anti-enumeration policy requires it.
- Invalid password hash or encoder error: do not treat as a successful login.
- Empty password input or exceeding length limits: handle according to the contract and resource limits.

JUnit example with a real password encoder:

```java
class PasswordVerifierTest {
    private final PasswordEncoder encoder = new BCryptPasswordEncoder(12);
    private final PasswordVerifier verifier = new PasswordVerifier(encoder);

    @Test
    void acceptsCorrectPassword() {
        String hash = encoder.encode("Correct-Horse-Battery-42!");

        assertThat(verifier.matches(
                "Correct-Horse-Battery-42!", hash)).isTrue();
    }

    @Test
    void rejectsIncorrectPassword() {
        String hash = encoder.encode("Correct-Horse-Battery-42!");

        assertThat(verifier.matches("wrong-password", hash)).isFalse();
    }
}
```

The example only illustrates behavior. The work factor needs to be chosen according to system benchmarks and policy; the same number does not necessarily apply to every environment. Tests should not assert a specific hash string because password hashing uses a random salt. Assert correct/incorrect matching and verify format/algorithm metadata per the contract.

### 3.2. Do not leak account existence

If the login API returns "email does not exist" differently from "wrong password", an attacker can enumerate the account list. Service unit tests can verify both cases return the same error code/message and create no token.

Some implementations use a dummy password hash to reduce timing differences when a user does not exist. If present, tests should verify the dummy hash path is invoked and does not accidentally bypass rate limiting. Do not write overly strict timing tests on shared CI because system noise can be high; check flow structure and use dedicated security/performance tests for timing.

### 3.3. Account state

Account checks:

- `ACTIVE`: can authenticate if credentials are correct.
- `LOCKED`: do not issue a session/token even if the password is correct.
- `DISABLED` or `SUSPENDED`: reject according to policy.
- `PENDING_VERIFICATION`: require verification before allowing full login.
- `PASSWORD_RESET_REQUIRED`: may only grant access to the password change flow, not issue normal access tokens.
- `DELETED`: cannot authenticate per retention/restore policy.

Do not just test the return value. Verify that no session/token is created, no refresh token is issued, and the audit/security event has an appropriate reason code.

### 3.4. Password migration and rehash

When upgrading the algorithm or work factor, the system may rehash the password after a successful login. Tests should verify:

- The old hash is verified using the corresponding encoder.
- Rehashing only occurs after the password is verified as correct.
- The new hash uses the current algorithm/work factor.
- Neither the password nor the hash is written to logs.
- If saving the new hash fails, the system does not create an inconsistent login state per policy.

There is no need to test every implementation detail of the cryptographic library. Focus on the application contract and deployed configuration.

## 4. Unit tests for JWT validation

A JWT is signed or MAC-protected data, but not every JWT is trustworthy. The resource server needs to verify the signature and required claims before creating an authenticated principal.

Checks typically needed:

- Valid signature using a trusted key.
- Algorithm is in the allowlist; reject `alg=none` and algorithm confusion.
- `iss` matches the configured issuer.
- `aud` contains the audience intended for the current API.
- `exp` has not expired.
- `nbf` is already effective.
- `iat` is not in the future beyond policy and the token is not too old if a limit exists.
- Required claims have the right type/format.
- `kid` selects a key from the trusted key set, not letting the token control the key-fetch URL.
- Token is revoked/denylisted if the system supports revocation state.

### 4.1. Use a fixed Clock

Do not write expiry tests that depend on real wall-clock time and `Thread.sleep`. Inject `Clock` to check precisely before/after timestamps.

```java
class TokenTimeValidatorTest {
    private final Instant now = Instant.parse("2026-11-18T10:00:00Z");
    private final Clock clock = Clock.fixed(now, ZoneOffset.UTC);

    private final TokenTimeValidator validator =
            new TokenTimeValidator(clock, Duration.ofSeconds(30));

    @Test
    void acceptsTokenInsideValidityWindow() {
        assertThat(validator.isValid(
                now.minusSeconds(60),
                now.plusSeconds(300))).isTrue();
    }

    @Test
    void rejectsExpiredTokenOutsideClockSkew() {
        assertThat(validator.isValid(
                now.minusSeconds(600),
                now.minusSeconds(31))).isFalse();
    }
}
```

This is a simple validator example. In real JWTs, `exp`, `nbf`, and clock skew must follow the library/contract in use. Test boundaries at the exact expiration instant, within allowed clock skew, and beyond clock skew.

### 4.2. Test signature and claims separately

Create fixtures using fixed test keys in test resources or generate keys in test setup. Do not use production private keys. Create tokens:

- Signed with a trusted key and valid claims.
- Signed with another key.
- Payload modified after signing.
- Wrong issuer or audience.
- Missing `exp`/`sub` if those claims are required.
- Wrong claim type, for example `aud` as a string when the parser/policy requires an array or vice versa.
- Unknown `kid`.
- Disallowed algorithm.

Ensure tests verify the entire validator chain, not just decoding the payload. Decoding a JWT without verifying the signature does not prove the token is valid.

### 4.3. JWKS and key rotation

If the application fetches public keys from a JWKS endpoint, integration tests should simulate:

- JWKS has the current key: tokens signed with the corresponding key are accepted.
- Key ID does not exist: token is rejected.
- JWKS rotates to add a new key: the decoder can refresh per cache policy and accept the new token.
- Old key is removed: old tokens are rejected after the cache/overlap policy expires.
- JWKS endpoint times out or returns malformed data: do not accept unverifiable tokens.
- Token has `jku`/`x5u` pointing to an attacker-chosen host: verifier does not fetch keys from that URL if the profile forbids it.

Rotation tests must account for cache TTL and overlap between old/new keys. Do not write tests expecting the old key to be rejected immediately if the design includes a valid transition period.

## 5. Unit tests for opaque tokens, API keys, and mTLS identity

### 5.1. Opaque access token

For opaque tokens, the resource server usually calls an introspection endpoint or looks up state in a trusted system. Check:

- Active token maps to the right subject/client/scope/expiry.
- Inactive, expired, or revoked token is rejected.
- Introspection timeout/5xx does not turn into active.
- Mismatched audience/resource is rejected.
- Introspection cache does not retain active state longer than revocation policy.
- Raw tokens are not logged in requests or introspection calls.

### 5.2. API key

An API key should have an identifier to look up the record and a sufficiently strong random secret. Tests must verify:

- Valid key maps to the right client/workload.
- Invalid, expired, disabled, or revoked key is rejected.
- Key from another environment/tenant cannot be used across boundaries.
- Rotation allows overlap for the proper duration and revokes the old key.
- The secret is only shown upon creation if required by the design; the database stores an appropriate hash/HMAC, not plaintext.
- Rate limiting and lockout apply per key/client without exposing the key in logs.

Do not use predictable API keys like `client-123`. If a prefix is used for fast lookup, the prefix must not be treated as secret; the secret portion needs high entropy and constant-time/safe comparison.

### 5.3. mTLS/workload identity

If authentication relies on client certificates, test the trust policy:

- Certificate chain signed by a trusted CA.
- Certificate is valid (not expired) and not revoked per the implemented mechanism.
- SAN/subject identity matches an allowed workload.
- Certificate from another CA or with the wrong identity is rejected.
- Client without a certificate is rejected if the endpoint requires mTLS.
- TLS-terminating proxy passes identity over an authenticated trust channel, not via client-settable headers.

Do not only test a valid certificate chain; test mapping the certificate to a service identity because this step determines which workload is calling the API.

## 6. Unit tests for MFA and step-up authentication

An MFA flow may include enrollment, challenge, verification, recovery, and session upgrade. Test these rules:

- Correct OTP within the time window is accepted.
- Incorrect, expired, or already-used OTP is rejected.
- Counter/attempt limit is enforced.
- TOTP is not accepted again if policy requires replay protection via last accepted timestep.
- WebAuthn assertion checks challenge, origin, RP ID, signature, and counter per policy.
- Recovery codes are single-use and stored securely.
- Changing MFA factors requires appropriate verification.
- Step-up authentication creates a new assurance level/session state with the right expiration.

Do not test TOTP by waiting for real time to rotate codes. Use a fixed Clock and test secrets. Do not store real seeds/OTPs/recovery codes in fixtures or logs.

## 7. Unit tests for refresh token and session lifecycle

Refresh tokens typically have a longer lifetime than access tokens, so rotation and revocation must be tested strictly.

| Scenario | Expected outcome |
|---|---|
| Valid, unused refresh token | Issues new access token and new refresh token per rotation policy |
| Reuse of old refresh token | Rejects; may revoke token family per policy |
| Expired/revoked token | Rejects |
| Token belonging to another client/session | Rejects |
| Logout | Session/refresh token revoked per contract |
| Password reset or account disable | Sessions/tokens requiring revocation are invalidated |
| Two concurrent refresh requests | Does not create two valid token branches outside policy |
| Token store unavailable | Does not fall back to issuing unverified tokens |

For session cookies, test session creation, cookie flags (`Secure`, `HttpOnly`, `SameSite`), expiry, rotation after login/privilege change, logout, and server-side invalidation. Check session fixation: the pre-login session ID must not remain identical as the authenticated session if the framework/policy requires rotation.

## 8. Integration tests must go through the real security filter chain

A common mistake is using `@WithMockUser` or `SecurityMockMvcRequestPostProcessors.user()` for all tests and concluding authentication works. These helpers usually set the SecurityContext directly and skip password/JWT/session verification in the filter chain. They are useful for authorization tests, but insufficient to test the authentication mechanism.

For authentication integration tests:

- Start the application's actual `SecurityFilterChain`.
- Send HTTP requests with real credentials per the contract.
- Do not inject a fake principal when the goal is to test credential validation.
- Verify response status, headers/cookies, and the principal created in a test controller/service probe.
- Test requests with no credentials, invalid credentials, and valid credentials.
- Ensure the endpoint is truly protected; do not just invoke a controller method directly.

### 8.1. MockMvc example with JWT Resource Server

Example test configuration using a real decoder with a fixed test public key and sending a bearer token signed by a test private key:

```java
@SpringBootTest
@AutoConfigureMockMvc
class JwtAuthenticationIntegrationTest {
    @Autowired MockMvc mockMvc;
    @Autowired TestJwtIssuer testJwtIssuer;

    @Test
    void rejectsRequestWithoutBearerToken() throws Exception {
        mockMvc.perform(get("/api/me"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void acceptsValidSignedToken() throws Exception {
        String token = testJwtIssuer.issue(
                "user-42", "https://issuer.test", "api-test",
                Instant.now().plusSeconds(300));

        mockMvc.perform(get("/api/me")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.subject").value("user-42"));
    }

    @Test
    void rejectsTokenSignedByUntrustedKey() throws Exception {
        String token = testJwtIssuer.issueWithUntrustedKey(
                "user-42", Instant.now().plusSeconds(300));

        mockMvc.perform(get("/api/me")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                .andExpect(status().isUnauthorized());
    }
}
```

This is a skeleton; `TestJwtIssuer`, the public key, and the validator must be configured to match the application. Use a test `Clock` or fixed timestamp instead of `Instant.now()` directly if exact expiry testing is needed. The `/api/me` endpoint must go through the filter chain used in the corresponding production profile.

### 8.2. Why not use the `jwt()` helper for all JWT tests?

Spring Security provides helpers like `jwt()` to create an authentication token in tests without signing a real JWT. This is a fast way to test controllers or authorization rules once a principal has been created. However, the helper does not verify signatures, issuer, audience, expiry, or JWKS. Use it for authorization tests; use real bearer tokens signed with test keys to test resource server authentication.

### 8.3. Matrix testing for endpoint protection

Call each group of endpoints with:

- No credentials.
- Empty `Authorization` header or wrong scheme.
- Malformed token.
- Expired token.
- Token with invalid signature.
- Token with valid signature but wrong issuer/audience.
- Valid token.

Results must match the security contract. Do not let an endpoint be overlooked due to matcher order or overly broad `permitAll` configuration. Endpoint inventory tests can build a list of routes requiring authentication and verify each route, but that list must be maintained against the API contract.

## 9. Integration tests for password login and session cookies

For the login endpoint, send real HTTP requests and check:

1. Correct password creates a session or token per the contract.
2. Cookie has appropriate flags if session cookies are used.
3. Wrong password returns a generic error and creates no session.
4. Locked/disabled users are not issued credentials.
5. Multiple failed logins apply rate limit/lockout.
6. Session ID is rotated after authentication if required by configuration.
7. Logout revokes the session and deletes/expires the cookie per the contract.
8. Old session can no longer access protected endpoints.

Example cookie check:

```java
mockMvc.perform(post("/login")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .param("username", "test-user")
        .param("password", "test-password"))
    .andExpect(status().is3xxRedirection())
    .andExpect(cookie().exists("SESSION"))
    .andExpect(cookie().httpOnly("SESSION", true))
    .andExpect(cookie().secure("SESSION", true));
```

Status and cookie name depend on the application. For REST login, it may return JSON/tokens instead of a redirect. `SameSite` often needs to be inspected directly on the `Set-Cookie` header because test framework matchers may not provide a dedicated assertion.

### 9.1. CSRF in session-based login

If authentication relies on cookies automatically sent by the browser, integration tests must verify CSRF protection for state-changing requests. Check that POST/PATCH/DELETE requests without a CSRF token are rejected and requests with a valid token are processed. This is a separate CSRF test, but directly tied to how session authentication is used.

Do not disable CSRF in tests just to make MockMvc requests easier to run if production uses session cookies. If the API uses stateless bearer tokens in the Authorization header, CSRF configuration may differ; tests must reflect the real authentication model.

## 10. Integration tests with identity provider or JWKS

Do not depend on the Internet or a production identity provider in CI. Use a test authorization server/simulated JWKS endpoint or an isolated container with test keys.

Tests should cover:

- Discovery/JWKS endpoint matches the configured host.
- Tokens from a trusted issuer.
- Unknown issuer and audience are rejected.
- JWKS key rotation and decoder refresh per policy.
- JWKS returning `404`, `500`, timeout, malformed JSON, or invalid keys.
- Key cache does not keep revoked keys longer than policy allows.
- Opaque token introspection returning `active=false` or unavailable.
- TLS certificate of the identity provider is verified; do not disable hostname verification in tests and accidentally carry that configuration into production.

When the identity provider is unavailable, the system must not accept unverified tokens. It may return `503` or `401` depending on the failure point and contract, but must not fail open.

## 11. Rate limit, lockout, and brute-force protection

Authentication endpoints are frequent targets of credential stuffing and brute force. Test these controls:

- Rate limiting per account, IP/network, client ID, or combination per policy.
- Lockout or progressive delay does not let an attacker easily lock someone else's account permanently.
- Do not reveal account existence via overly clear messages/status/timing.
- MFA challenges have attempt limits and cooldowns.
- Password reset/OTP endpoints have separate quotas.
- Distributed rate limiting works across multiple instances, not only in the memory of a single JVM.
- Client/proxy retries do not accidentally double-count checks or bypass counters.

Unit tests can verify rate limiter decisions and lockout policy with a fixed Clock. Integration tests need a real store or Testcontainers to verify counters are shared across instances/transactions if the system is distributed.

Do not set thresholds too low in tests such that parallel tests break; use a separate test profile and namespace. Lockout tests must also verify safe unlocking, auditing, and avoiding counter resets due to node changes.

## 12. Test error handling and prevent information leaks

Authentication failure responses must be consistent and must not contain:

- Received passwords or tokens.
- Secret/key material or internal JWKS content.
- Stack traces, SQL, file paths, or class names.
- Details revealing whether a specific account exists if anti-enumeration policy applies.
- Internal information about algorithms/secret rotation that could help an attacker.

Test response bodies, headers, and log output. An API might return `401` properly while a logger records the entire `Authorization` header. Redaction tests must scan both structured logs and exceptions.

Check the `WWW-Authenticate` header according to the authentication scheme and API error semantics. Do not put tokens or secrets into error descriptions. Avoid returning the same `500` response for internal configuration errors if operational alerts need to distinguish them; clients still receive only a safe message.

## 13. Test concurrency and failure modes

Authentication often involves concurrently changing state. Race conditions can appear when:

- Two requests simultaneously refresh the same refresh token.
- A user logs out while a protected request is being processed.
- An admin disables an account while a token/session is still valid.
- An MFA OTP is submitted twice concurrently.
- Password reset and login happen simultaneously.
- Key rotation happens while multiple instances have different cached JWKS.

Concurrency tests should use barriers/latches or explicit synchronization mechanisms instead of `sleep`. Verify that only one refresh token rotation is accepted per policy, one-time OTPs cannot be used twice, and disable/revoke states take effect within the committed time bound.

Simulate dependency failures:

- Database user lookup timeout.
- Session store unavailable.
- JWKS/introspection endpoint timeout.
- Secret manager unreachable.
- Clock skew or clock source failure.

The system must reject credentials when it cannot verify them. Do not fall back to stale caches or overly broad service accounts if that breaks defined policy. If an offline validation mode exists, revocation limits must be stated explicitly and that policy tested.

## 14. Safe test fixtures and test data

Authentication tests often handle sensitive data. Design safe fixtures:

- Use only fake accounts and test-dedicated email domains.
- Use test passwords that are never reused in production.
- Use keypairs, shared secrets, and certificates generated specifically for tests.
- Do not import production database dumps containing password hashes, tokens, or PII.
- Do not write credentials to test reports, snapshots, CI artifacts, or console output.
- Use a fixed clock and reproducible test data.
- Each test creates its own namespace/account/session to avoid affecting parallel tests.
- Clean up sessions, tokens, keys, and records after tests.

With Testcontainers or external test services, use isolated networks/profiles and pin appropriate image/versions. Do not let tests accidentally call real SMS/email services or send notifications to real users; substitute fake adapters or sandbox mailboxes.

## 15. Example test matrix for authentication

| Group | Test case | Outcome to verify |
|---|---|---|
| Password | Correct password | Principal/session/token created properly |
| Password | Wrong password | Rejected, no session/token created |
| Account | User disabled/locked | Rejected even with correct password |
| Enumeration | Non-existent user vs wrong password | Response does not reveal account existence per policy |
| JWT | Invalid signature | `401`, no authenticated principal created |
| JWT | `alg=none`/algorithm outside allowlist | Rejected |
| JWT | Wrong issuer/audience | Rejected |
| JWT | Expired/not-before | Rejected per clock skew policy |
| JWKS | Unknown kid/key rotation | Refreshed or rejected per policy, no arbitrary keys trusted |
| Opaque token | Introspection inactive/timeout | Rejected, does not fail open |
| API key | Invalid/expired/revoked | Rejected and secret not logged |
| mTLS | Untrusted certificate/wrong SAN | Handshake or identity mapping fails |
| MFA | Wrong/expired/replayed OTP | Rejected, attempt counter updated |
| Refresh | Reuse of old token | Rejected and token family handled per policy |
| Session | Logout/expiry/rotation | Old session no longer valid |
| Brute force | Exceeds rate limit | Throttled/locked out per policy |
| Failure | Identity provider/store unavailable | Fail closed, appropriate alert |
| Logging | Invalid credential | Password/token/secret not logged |
| Filter chain | Protected endpoint without credentials | Request blocked before controller |

## 16. Organize the test suite in CI

A pipeline can run in this order:

```mermaid
flowchart TD
    A[Compile and static checks] --> B[Unit tests: password/token/MFA policy]
    B --> C[Security config tests]
    C --> D[Integration: MockMvc + filter chain]
    D --> E[Integration: database/session/JWKS test service]
    E --> F[Concurrency and failure-mode tests]
    F --> G[Security regression report]
```

Unit tests run fast and frequently. Integration tests can run on pull requests or gated pipelines; concurrency/failure injection tests can run on a schedule or before release if costly. Critical tests such as endpoint protection, token validation, and fail-closed behavior should not be manual-only.

### 16.1. Keep tests stable

- Do not use `sleep` to wait for token expiry; use Clock.
- Do not depend on public identity providers or the Internet.
- Do not share accounts/keys across parallel tests.
- Do not assert overly tight timings in regular unit tests.
- Pin library/test container versions and update intentionally.
- When a test fails, print safe reason codes, never credentials.
- Separate tests requiring Docker or external dependencies so environment requirements are reported clearly.

### 16.2. Security regression tests

Every authentication bug that occurred should have a reproduction test before the fix is merged. For example:

- JWT decoder accepted the wrong audience.
- Logout did not revoke the refresh token.
- New endpoint was accidentally set to `permitAll`.
- Key rotation did not refresh JWKS.
- Login response distinguished non-existent users.
- OTP was accepted again.
- Client-supplied identity header was trusted.

Regression tests must go through the layer where the bug occurred. If the bug is in filter ordering, a validator unit test is insufficient; an integration test with the real filter chain is required.

## 17. Pre-release review checklist

- [ ] Authentication flows and credential types are listed.
- [ ] Unit tests cover password, account state, token claims, expiry, and MFA within scope.
- [ ] JWT tests verify signature and allowlist of algorithms, issuer, audience, `exp`, `nbf`, `kid`.
- [ ] Opaque token/API key/mTLS have invalid, expired, revoked, and wrong-identity tests.
- [ ] Refresh token rotation, reuse detection, logout, and session invalidation are tested.
- [ ] Integration tests send HTTP requests through the real security filter chain.
- [ ] Mock principals are not used as the sole proof of authentication.
- [ ] Protected endpoints reject requests with missing/invalid credentials.
- [ ] Preflight/health/public endpoints have clear policies and do not accidentally expose sensitive endpoints.
- [ ] MFA, rate limiting, lockout, and anti-account enumeration are tested.
- [ ] Dependency failures do not cause the system to fail open.
- [ ] Test fixtures use dedicated keys/accounts/passwords and contain no production secrets.
- [ ] Responses, logs, and traces do not leak credentials or internal details.
- [ ] Concurrency tests exist for refresh, OTP, revocation, and key rotation where needed.
- [ ] Security regression tests run automatically in CI.

## Conclusion

Unit tests check credential verification rules and identity state; integration tests verify those rules are actually enforced through the HTTP filter chain, decoder, session store, and identity provider. Test both the success path and invalid, expired, revoked tokens/passwords, wrong issuer/audience, MFA replay, and dependency failures. With Spring Security, using mock principals is appropriate for authorization tests, but authentication integration tests must send real credentials created with test keys or test accounts through the filter chain. Safe fixtures, a fixed Clock, rotation/concurrency tests, and regression tests help detect authentication bugs before release.
