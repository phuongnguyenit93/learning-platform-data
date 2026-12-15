# Testing Valid and Invalid Tokens

## 1. Objectives of Token Testing

A secure authentication and authorization system must accept valid tokens issued for it, reject invalid or invalidated tokens, and only allow users and services to perform actions within their granted permissions. Therefore, token testing must cover both **token validity** and **the permissions the token represents**.

A JWT can be decoded yet have an invalid signature. A JWT with a valid signature can still be issued for a different API, be expired, or come from an untrusted issuer. An opaque token cannot be verified by reading its payload; the resource server must check its status via an introspection mechanism or a trusted token store. A valid access token also does not guarantee that the subject has permission to delete every resource.

This lesson guides you through building a test suite for JWTs and opaque tokens in OAuth 2.0/OIDC, from unit tests to integration and security tests. After this lesson, learners will be able to:

- Classify valid, invalid, expired, revoked, and API-mismatched tokens.
- Verify signatures, algorithms, issuer, audience, expiration, and claims according to the system's profile.
- Validate opaque tokens via introspection, including active status, scope, audience, and connection errors.
- Distinguish token authentication errors from insufficient permission errors to verify exact HTTP responses.
- Test refresh tokens, revocation, rotation, replay, and wrong-token-type scenarios.
- Design reproducible test data without using real tokens, secret keys, or real user data.

## 2. Define the Security Contract Before Writing Tests

Before creating test cases, determine which token types the API accepts and what conditions make a token valid. These conditions must be taken from the system's configuration and security profile. You should not infer the entire policy from a single example JWT.

A verification contract typically includes the following areas:

| Category | Questions to Define |
| --- | --- |
| Token type | Does the API accept JWT access tokens, opaque tokens, or both? Does it reject ID tokens and refresh tokens? |
| Issuer | Which issuers are trusted? How is `iss` matched exactly? |
| Audience | Which API or resource must the token be issued for? |
| Signature | Which algorithms are allowed? Which JWKS source provides the keys? |
| Time | How are `exp`, `nbf`, and `iat` validated? What is the maximum clock skew? |
| Claims | Which claims are required, and what are their valid types and values? |
| Authorization | How are scopes, roles, tenants, and per-resource permissions mapped? |
| Revocation | Does the system check revocation via introspection, denylist, session, or another mechanism? |
| Sender constraint | Is the token bound to a certificate or DPoP key? |
| Error contract | Which cases return `401`, which return `403`, and what is the Bearer challenge format? |

For example, an orders API may require an access token to have issuer `https://identity.example.test`, audience `orders-api`, scope `orders.read` or `orders.write`, and a valid lifetime. This is only an example of a contract; actual issuer names, audiences, and scopes must come from the application's configuration.

**Two decisions must be separated:**

1. **Authentication:** is the token trusted and does it represent a valid principal in this API's context?
2. **Authorization:** is that principal allowed to call the endpoint and operate on the specific resource?

A valid token that lacks the required scope is typically an authorization error. A token with an invalid signature or that is expired is an authentication error. Tests must distinguish these two groups to catch cases where the system unintentionally grants access or returns the wrong error code.

## 3. Distinguish Token Types to Test

| Token Type | Purpose | How to Validate at the API |
| --- | --- | --- |
| JWT access token | Carries claims for authentication/authorization | Verify signature, profile, issuer, audience, lifetime, status, and permissions |
| Opaque access token | Reference string pointing to token state managed by the AS | Introspection or lookup in a trusted token store; do not decode the string directly |
| Refresh token | Used at the authorization server to obtain a new access token via the refresh grant | Validate at the token endpoint; standard resource APIs must reject it |
| OIDC ID token | Attests authentication results to an OIDC client | Validate against the OIDC client and client audience; do not use instead of an access token to call APIs |
| Exchanged token | New access token for a target resource/actor/context | Validate like an access token against issuer, audience, scope, actor, and profile constraints |

Do not assume a token is a JWT just because it has three dot-separated parts. Do not assume a token is an access token just because it can be decoded. `token_type=Bearer` describes how a token is presented in the OAuth protocol; it does not mean the token must be a JWT or opaque.

## 4. Prepare Safe and Reproducible Test Data

### 4.1. Generate Test Tokens with Test-Only Keys

For JWTs, use a trusted JWT/JWS library to sign tokens with a **dedicated test key**; do not implement cryptographic algorithms yourself and do not copy production private keys into tests. You can generate an ephemeral key pair per test suite or use managed test key fixtures in the CI environment.

A test token factory should allow intentionally varying individual attributes:

- `iss`: trusted issuer or fake issuer.
- `sub`: valid subject or nonexistent subject per fixture.
- `aud`: the target API or a different API.
- `exp`, `nbf`, `iat`: timestamps before, at, and after the test reference time.
- `scope` / `roles`: sufficient permissions, missing permissions, or unsupported permissions.
- `kid` and signing key: current key, older key still within acceptance window, or unknown key.
- `typ`: token type per the profile required by the API.
- Tenant, client, or actor claims according to the application's model.

Change only one factor in each basic negative test. For example, when testing a wrong audience, the signature, issuer, and timestamps must still be valid. This ensures the test proves the exact reason for rejection, avoiding cases where the token is rejected by another error before reaching the branch under test.

### 4.2. Use a Fixed Clock

Do not depend on the real wall clock in tests. Inject `Clock` or an equivalent time mechanism into the verification component so you can test accurately:

- A token expired one second before the current time.
- A token valid right at the `exp` boundary, according to the library/profile comparison rules.
- A token with `nbf` in the future.
- A token with `iat` in the future when the application's profile forbids it.
- Clock skew within the allowed limit and exceeding the limit.

Under JWT, `exp` is the time on or after which the token must not be accepted; `nbf` is the time before which the token must not be accepted. `iat` indicates when the token was issued, though requiring its presence and limiting token age are typically defined by the profile or application policy. If clock skew is allowed, test both inside and outside the declared threshold.

### 4.3. Fixtures for Opaque Tokens

Opaque test tokens should be created in a mock authorization server or test token store. Prepare records with the following states:

- `active=true`, matching subject, audience, and scope.
- `active=false` due to expiration or revocation.
- Nonexistent token.
- Token belonging to a different client or resource.
- Introspection timeout, client authentication error, or malformed response schema.

Do not attempt to decode an opaque token to extract claims. The API must rely on the authenticated introspection result and handle errors according to a fail-closed policy when the token cannot be verified.

### 4.4. Do Not Expose Secrets in Tests

Do not use real access tokens, refresh tokens, session cookies, or private keys in source code, CI logs, screenshots, or bug reports. Test tokens are still sensitive data within the test scope: use synthetic values, restrict artifact access, shorten retention periods, and redact tokens in logs. Do not log the entire `Authorization` header when a test fails.

## 5. JWT Test Suite: Signatures and Claims

### 5.1. Signatures and Algorithms

| Test Case | Constructed Input | Expected Result |
| --- | --- | --- |
| Valid signature | JWT signed with the private key corresponding to a trusted public key | Accept if all other conditions pass |
| Invalid signature | Modify payload or sign with a different key | Reject |
| Truncated/malformed signature | Invalid segments or encoding | Reject safely |
| Disallowed algorithm | Header declares an algorithm outside the allowlist | Reject |
| `alg=none` | Unsigned token declaring no algorithm | Reject for access tokens requiring a signature |
| Wrong key type | Use a symmetric key when the profile only allows asymmetric keys, or vice versa | Reject |
| Unknown `kid` | Header points to a key ID absent from the trusted JWKS | Reject |
| Key rotation | Token signed with an old key within the configured overlap window | Accept during the allowed window; reject after the key is retired per policy |

The verifier must have an **algorithm allowlist** dictated by trusted configuration; never let the token's `alg` header choose the algorithm on its own. Prevent algorithm confusion vulnerabilities, such as treating an RSA public key as an HMAC secret. Do not trust arbitrary `jku` or `x5u` URLs supplied by a token to fetch keys. Only load keys from registered JWKS endpoints or trust configurations.

When testing rotation, also test JWKS caching: new keys are picked up after refresh, old keys are retained only for the required overlap period, and JWKS fetch failures do not cause the system to accept unverified tokens. Include tests for duplicate `kid` values or ambiguous key configurations if the system could encounter them.

### 5.2. Issuer, Audience, and Time

| Test Case | Change from Baseline Valid Token | Expected Result |
| --- | --- | --- |
| Valid issuer | `iss` matches the trusted issuer exactly | Pass issuer check |
| Spoofed issuer | `iss` is another domain or tenant | Reject |
| Valid audience | `aud` contains the current API per profile | Pass audience check |
| Wrong audience | `aud` points to a different API | Reject |
| Multi-valued audience | Contains the current API and another audience | Accept or reject per profile; do not ignore multi-audience policy |
| Expired | `exp` is in the past | Reject |
| Not yet valid | `nbf` is in the future beyond clock skew | Reject |
| Issued in the future | `iat` is in the future | Reject if required by profile/policy |
| Token too old | `iat` is too far in the past or token age exceeds application limit | Reject if a max-age policy exists |

`iss` must be matched against the configured issuer identifier, not merely a similar-looking hostname. `aud` can be a string or an array under JWT; the verifier needs to handle the data type properly and verify that the current API is among the accepted audiences. A token issued for API A must not be treated as valid at API B just because both trust the same issuer.

### 5.3. Data Types and Required Claims

Besides values, tests must check claim structure:

- Missing `sub`, `iss`, `aud`, or other claims required by the access token profile.
- `exp`, `nbf`, or `iat` having the wrong data type or invalid format.
- `scope` expected as a string by the profile, but the token contains an unsupported object/array.
- Tenant, client, or actor claims missing, malformed, or conflicting.
- JSON containing duplicate claim names or abnormal structure; the parser must behave deterministically, safely, and consistently.
- Incorrect `typ` header if the profile requires a specific token type.

Not every claim is mandatory in every JWT. For instance, `iat` may be optional in general JWTs, but an application may require it per its profile. Tests must follow the declared contract. If the system uses JWT access tokens per RFC 9068, test that profile's requirements, including the corresponding token type and required claims.

## 6. Opaque Token and Introspection Test Suite

For opaque tokens, the API typically sends the token to the authorization server's introspection endpoint per RFC 7662. The response may contain `active`, `scope`, `client_id`, `username`, `sub`, `aud`, `iss`, `exp`, `iat`, or extension attributes. Only rely on fields that the AS actually supports and that are verified by the integration contract.

| Test Case | Introspection Response / Scenario | Expected Result at the API |
| --- | --- | --- |
| Active token | `active=true`, matching issuer/audience/scope | Accept if endpoint permissions pass |
| Inactive token | `active=false` | Reject authentication |
| Nonexistent token | AS returns `active=false` | Reject |
| Wrong audience | Active, but audience is not intended for this API | Reject |
| Insufficient scope | Active, valid audience, but insufficient scope | Reject operation per authorization contract |
| Expired token | Inactive or `exp` no longer valid per contract | Reject |
| Introspection timeout | Verification result not received | Fail closed; deny access |
| AS returns 5xx | Unable to verify token status | Fail closed; return appropriate system error, do not treat token as active |
| Invalid introspection client credentials | AS rejects the client | Deny access; alert on misconfiguration |
| Stale cached result | Token was just revoked, but cache still holds active | Revocation takes effect within designed SLA/cache policy bounds |

Some APIs cache introspection results to reduce latency. Tests must measure the time it takes for a token revocation to take effect, not just check a single call. Cache TTL must align with security requirements; do not cache active states longer than the risk tolerance allows. If the AS is unreachable, never default to treating a token as valid based on a failed check.

## 7. Authorization and HTTP Response Testing

A strong test suite clearly separates token errors from permission errors. For Bearer tokens per RFC 6750, common scenarios include:

| Scenario | Typical Response | Meaning |
| --- | --- | --- |
| No credentials sent | `401 Unauthorized` with `WWW-Authenticate: Bearer` | Missing authentication credentials |
| Invalid, expired, revoked, or malformed token | `401 Unauthorized`, `error="invalid_token"` | Cannot authenticate with the token |
| Valid token lacking required scope | `403 Forbidden`, `error="insufficient_scope"` when applicable | Authenticated, but insufficient permissions |
| Valid token, sufficient scope, allowed by resource policy | `2xx` per endpoint | Operation permitted |
| Token has sufficient scope, but accesses a record of another user/tenant | Reject per data policy, typically `403` or intentional `404` | Scope does not replace per-resource permission checks |

Exact error responses must conform to the API contract and avoid leaking sensitive information. Do not return `403` for a bad-signature token if the system separates authentication and authorization per the Bearer standard. Likewise, do not return `200` with empty data to mask an authentication failure that the client cannot distinguish.

Example API call with a test token:

```http
GET /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <TEST_ACCESS_TOKEN>
Accept: application/json
```

Tests should simultaneously assert the status code, `WWW-Authenticate`, response body schema, absence of sensitive data, and absence of side effects. For rejected requests, confirm no data writes occurred.

**Testing scopes and resource permissions:**

1. Token with `orders.read` calls the read-order endpoint → allowed if the subject has permission on that order.
2. Token with only `orders.read` calls the delete-order endpoint → rejected.
3. Token with `orders.write` accesses an order belonging to another tenant → rejected.
4. Token with an admin role in tenant A submits a request selecting tenant B → rejected if lacking cross-tenant permission.
5. Valid token, but the account/session has been locked per policy → rejected if the system requires checking that status.
6. Exchanged token has a valid `act` claim, but the actor is not permitted to operate on the specific resource → rejected.

## 8. Testing Refresh Tokens, Revocation, and Replay

### 8.1. Refresh Tokens

Refresh tokens must be sent to the token endpoint under the refresh grant and verified according to the authorization server's policy. Standard resource APIs must not accept refresh tokens as access tokens.

Required test cases:

- Valid, unexpired refresh token matching client and session → issues a new access token per policy.
- Invalid, expired, or revoked refresh token → rejected.
- Refresh token used by another client → rejected if the token is client-bound.
- Refresh token rotation: the first refresh returns a new token and invalidates the old token per policy.
- Reuse of an old token after rotation: detected and handled per reuse-detection policy, potentially revoking the token family/session.
- Logout or consent/session revocation: refresh token can no longer mint access tokens beyond policy.
- API receives a refresh token in `Authorization: Bearer` → rejected for wrong token type/purpose.

Not all systems implement rotation or reuse detection identically. Tests must verify behavior matching the actual design, including error responses and session state after reuse is detected.

### 8.2. Revocation and Propagation Time

For opaque tokens, introspection is typically the active-status check point. For JWTs self-verified at the resource server, immediate revocation requires additional mechanisms such as a denylist, session/version check, or falling back to introspection; a valid signature alone does not indicate whether a token was just revoked.

Revocation tests must verify:

- When the AS receives the revoke request.
- When the resource server observes the new state via introspection/cache/denylist.
- How access tokens and refresh tokens differ in revocation behavior.
- Which fail-closed policy the system applies when the cache or revocation store is unavailable.
- Whether exchanged tokens are affected per linkage policy with the source session/subject.

Do not assume that revoking a refresh token automatically invalidates all already-issued JWT access tokens immediately. This behavior must be explicitly designed and verified with tests.

### 8.3. Replay and Sender Constraints

With bearer tokens, any party holding a copy of the token can attempt to use it during its lifetime. Tests should include re-sending the same token across multiple requests, clients, and devices to verify the system enforces appropriate controls.

If using DPoP or mTLS sender-constrained tokens, test:

- Missing proof or certificate → reject.
- Proof signed with a different key/certificate → reject.
- Expired proof or mismatched method/URL per the respective mechanism → reject.
- Replayed proof when the system has replay detection → reject.
- Token binding mismatch against proof/certificate → reject.

Do not assume every access token is one-time-use. Replay defense depends on the token type, binding mechanism, and endpoint design.

## 9. Examples of Organizing Automated Tests

### 9.1. Single-Variable Mutation Test Matrix

You can define a valid baseline token and then create individual variants:

```text
validToken:
  signature: trusted-test-key
  issuer: trusted-issuer
  audience: orders-api
  expiration: future
  notBefore: past
  scope: orders.read
  subject: user-42

invalidVariants:
  - bad-signature
  - unknown-issuer
  - wrong-audience
  - expired
  - not-yet-valid
  - unsupported-algorithm
  - unknown-key-id
  - missing-required-claim
  - malformed-claim-type
  - revoked
  - wrong-token-type
```

Each variant should have its own test with a specific expectation. You can use parameterized tests to reduce duplication, but test names must state the reason for rejection. Do not lump all cases into a single test that only checks "invalid tokens are rejected".

### 9.2. Java Pseudocode with JUnit

The snippet below illustrates how to structure tests. `TestTokenFactory`, `TokenVerifier`, and the assertions represent hypothetical project interfaces; replace them with your existing library and abstractions. The test factory must sign JWTs with test keys and use a fixed clock.

```java
class AccessTokenVerifierTest {
    private final Instant now = Instant.parse("2026-11-23T10:00:00Z");
    private final Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    private final KeyPair testKeys = TestKeys.createRsaKeyPair();

    private final TokenVerifier verifier =
        new TokenVerifier(testKeys.getPublic(), clock, TRUSTED_ISSUER,
                          "orders-api");

    @Test
    void acceptsTokenWithTrustedSignatureIssuerAudienceAndTime() {
        String token = TestTokenFactory.jwt(testKeys.getPrivate())
            .issuer(TRUSTED_ISSUER)
            .subject("user-42")
            .audience("orders-api")
            .issuedAt(now.minusSeconds(30))
            .expiresAt(now.plusSeconds(300))
            .claim("scope", "orders.read")
            .sign();

        assertThat(verifier.verify(token)).isAuthenticated();
    }

    @Test
    void rejectsTokenForAnotherAudience() {
        String token = TestTokenFactory.jwt(testKeys.getPrivate())
            .issuer(TRUSTED_ISSUER)
            .subject("user-42")
            .audience("billing-api")
            .expiresAt(now.plusSeconds(300))
            .sign();

        assertThatThrownBy(() -> verifier.verify(token))
            .isInstanceOf(InvalidTokenException.class);
    }

    @Test
    void rejectsExpiredTokenEvenWhenSignatureIsValid() {
        String token = TestTokenFactory.jwt(testKeys.getPrivate())
            .issuer(TRUSTED_ISSUER)
            .subject("user-42")
            .audience("orders-api")
            .expiresAt(now.minusSeconds(1))
            .sign();

        assertThatThrownBy(() -> verifier.verify(token))
            .isInstanceOf(InvalidTokenException.class);
    }
}
```

The example highlights three principles: using a fixed clock, using test keys, and keeping all other conditions valid when testing a specific failure. Do not mock the signature-verification function itself in integration tests to prove the verifier works; unit tests may mock external dependencies, but at least one test group must actually verify JWTs using test keys.

### 9.3. Resource Server Integration Tests

An integration test can start the API with a security configuration close to production while using a test issuer/JWKS or test authorization server. Send HTTP requests and verify:

- Valid token with sufficient scope → endpoint returns expected result.
- Invalid signature, issuer, or audience → `401`.
- Expired or revoked token → rejected per contract.
- Valid token lacking scope → `403` when applicable.
- Request accessing wrong tenant/resource → blocked even when token has scope.
- No rejected request mutates data.
- Error headers and bodies contain no tokens, secrets, stack traces, or sensitive claims.

If using opaque tokens, integration tests need a test introspection server or mock HTTP server returning scenario-based responses. Also verify client authentication to the introspection endpoint as well as configured timeouts, retries, and caching.

## 10. Design Flaws That Tests Must Catch

**Decoding JWTs without verifying the signature.** Attackers can modify `sub`, `scope`, or `role`. A test modifying the payload while keeping the old signature must be rejected.

**Accepting `alg=none` or token-chosen algorithms.** Tests with unsigned headers or algorithms outside the allowlist must be rejected.

**Skipping audience validation.** A token from another API is accepted at the current API. A wrong-audience test must fail even when signature and issuer are valid.

**Checking scopes only at the gateway.** Downstream services or other endpoints might be called directly. Test every trust boundary and confirm the resource server enforces the necessary policies itself.

**Treating roles/scopes as access to every record.** A user with the read-orders scope may still not be allowed to read orders belonging to another tenant. Test object-level authorization and tenant isolation.

**Failing open when introspection fails.** Status cannot be verified, yet the API still returns data. Timeout/5xx tests must prove access is denied.

**Using an ID token or refresh token as an access token.** Tests sending the wrong token type to a resource API must be rejected.

**Logging tokens on verification failure.** Test log capture to ensure `Authorization` headers and tokens do not appear in logs, traces, or exceptions.

**Testing only the happy path.** Negative tests, time boundaries, rotation, revocation, and replay are mandatory parts of token security testing.

## 11. Test Suite Acceptance Checklist

- [ ] Standard test tokens are signed with keys dedicated to the test environment.
- [ ] Tests cover invalid signatures, unknown keys, disallowed algorithms, and key rotation.
- [ ] Tests cover issuer, audience, `exp`, `nbf`, `iat`, and profile-required claims.
- [ ] Tests cover opaque token active/inactive states, introspection timeouts, 5xx responses, and revocation caching.
- [ ] Tests distinguish `401 invalid_token` from `403 insufficient_scope`.
- [ ] Tests cover scope, role, tenant, and per-resource access permissions.
- [ ] Tests verify rejection of ID tokens and refresh tokens at resource APIs.
- [ ] Tests cover refresh rotation, reuse detection, and revocation per deployment policy.
- [ ] Tests cover replay or sender constraints if the system supports DPoP/mTLS.
- [ ] Checks verify no side effects occur when a request is rejected.
- [ ] Checks verify logs, traces, and responses do not leak tokens or secrets.
- [ ] Tests run deterministically with a fixed clock and deterministic data without depending on production services.

## 12. Self-Check Questions

**1. Under what circumstances can a JWT decode successfully yet still have to be rejected?**

When the signature is invalid, the algorithm is disallowed, the issuer is untrusted, the audience is not meant for the API, the token is expired or not yet valid, or claims do not satisfy the profile.

**2. If a token has a valid signature and matching audience but lacks scope, at which layer should it be rejected?**

Token authentication may succeed, after which authorization must reject the operation. With Bearer tokens, insufficient scope typically returns `403` and `insufficient_scope` per the appropriate contract.

**3. Why can't opaque tokens be tested by decoding their payload?**

An opaque token is a reference identifier; its contents and state are managed on the authorization server side. The resource server needs introspection or a trusted data store to verify it.

**4. Should an API accept a refresh token in the Authorization header?**

Generally no. Refresh tokens are used at the token endpoint under the refresh grant; resource APIs require an access token with the proper audience and token type.

**5. Does revoking a refresh token guarantee that already-issued JWT access tokens are invalidated immediately?**

No. JWTs may continue to be verified locally until expiration unless an additional revocation/session check mechanism is in place. This behavior must be defined by design and verified by tests.

**6. Why is it necessary to test a valid token accessing another tenant's resource?**

Because a valid token and matching scope do not prove the subject is permitted to access every record. The API must still enforce resource-level permissions and tenant boundaries.

## Reference Standards

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims such as `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying algorithms, issuer, audience, and JWT implementation risks.
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT profile for OAuth access tokens.
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how bearer tokens are sent and `invalid_token`, `insufficient_scope` errors.
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking status of opaque/reference tokens.
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint and semantics.
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token semantics and OIDC authentication.
