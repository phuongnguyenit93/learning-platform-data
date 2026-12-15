# Testing Resource Servers with JWTs

## 1. Purpose of Integration Testing

A resource server is an application or API that receives an access token, verifies it, and decides whether the request is permitted to access the resource. When the token is a JWT, the resource server usually verifies the signature itself using the issuer's public key, checks the issuer, audience, expiration, and required claims before establishing a security context for the request.

**Integration testing** verifies that those components work together properly in a real HTTP flow: the request passes through the security filter chain, the bearer token is extracted, the JWT decoder validates the token, claims are mapped to authorities, authorization rules decide permissions, and the controller runs only when the request is valid.

A critical point is that tests must use JWTs genuinely signed with a test-environment private key and sent via the HTTP `Authorization` header. If a test only constructs a fake JWT object or mocks the decoder to return an authenticated principal, that test can verify authorization rules, but it does not prove that the resource server verifies signatures and claims properly.

This lesson focuses on **testing resource servers with JWTs in OAuth 2.0/OIDC**, within the scope of the token security module. After this lesson, you will be able to:

- Set up a local test issuer/JWKS and issue test JWTs with valid signatures.
- Send tokens over HTTP to exercise the resource server's entire security filter chain.
- Verify signatures, algorithms, `kid`, issuer, audience, `exp`, `nbf`, and profile claims.
- Test scope/role mapping to authorities and distinguish `401` from `403`.
- Test JWTs with invalid signatures, expired timestamps, wrong issuer/audience, missing claims, and insufficient permissions.
- Test JWKS caching, key rotation, unreachable issuers, and fail-closed behavior.
- Confirm that rejected requests produce no side effects and logs do not leak tokens.

## 2. Distinguishing Unit Tests, Slice Tests, and Integration Tests

Each test level answers a different question. Do not rely on a single test type to conclude that every security layer is correct.

| Test Type | Component Under Test | Really Verifies JWT? | Suitable to Prove |
| --- | --- | --- | --- |
| Validator unit test | An isolated validator or policy | Possibly not; often passes claim fixtures | Logic checking a specific claim or rule |
| Authorization test with mock principal | Endpoint rules after a principal exists | Not necessarily | Which scopes/roles can invoke an endpoint |
| Security slice test | A slice of Spring Security/filters/controllers | Depends on how the decoder is wired | Authority mapping and filter config within the slice |
| Resource server integration test | HTTP request through the app, decoder, JWKS, and authorization | **Yes** | Verification and authorization chain working together properly |
| End-to-end test | Client, issuer, resource server, and integrated infrastructure | Yes | Multi-service behavior across deployment boundaries |

For example, Spring Security Test provides the `jwt()` request post-processor, which conveniently constructs a JWT principal. That approach is helpful when testing endpoints requiring `SCOPE_orders.read`, but it typically sets authentication directly on the test request and **bypasses decoding the bearer token from the header with the real `JwtDecoder`**. Therefore:

- Use `jwt()` or mock principals for tests focused on authorization mapping.
- Use `Authorization: Bearer <signed-jwt>` and a test JWKS to verify signatures, issuer, audience, expiration, decoder, and filter chain.
- If the goal is to test the application as a resource server, there must be at least one group of integration tests that does not mock the JWT verification component.

## 3. System Model and Testing Flow

Suppose an authorization server issues JWT access tokens and an orders API acts as the resource server:

- Issuer: `https://issuer.test.example`
- JWKS: local test endpoint providing public keys.
- Resource server: `orders-api`.
- Valid audience: `orders-api`.
- Read endpoint: `GET /api/orders`, requires `orders.read`.
- Write endpoint: `POST /api/orders`, requires `orders.write`.
- Sample subject: `user-42`.
- Signing key: test-only RSA key pair.

Testing flow:

```mermaid
sequenceDiagram
    participant T as Integration test
    participant I as Test issuer / JWKS
    participant R as Resource server
    participant D as JWT decoder
    participant C as Controller
    T->>I: Get JWKS public key
    T->>T: Sign JWT with private test key
    T->>R: HTTP request + Authorization: Bearer JWT
    R->>D: Decode and validate JWT
    D->>I: Fetch/refresh JWKS as needed
    I-->>D: JWKS public key
    D->>D: Verify signature, iss, aud, exp, nbf
    alt Token valid
        D-->>R: Authenticated principal + authorities
        R->>R: Check scope/authorization
        alt Sufficient permissions
            R->>C: Execute controller
            C-->>T: 2xx + response
        else Insufficient permissions
            R-->>T: 403 Forbidden
        end
    else Token invalid
        R-->>T: 401 Unauthorized
    end
```

In integration tests, the issuer/JWKS should run on loopback or a test-managed mock HTTP server. Do not call production issuers, do not fetch arbitrary keys from the Internet, and do not use real private keys. Tests must control time, keys, JWKS responses, and server state for repeatability.

## 4. Setting Up a Test Issuer and JWKS

### 4.1. Generating a Test-Only Key Pair

Use a project-approved cryptography/JWT library to generate an RSA key pair. The private key is used only to sign test tokens; the public key is exported as a JWK for the resource server to fetch from the JWKS endpoint.

A fixture should contain:

| Attribute | Illustrative Value |
| --- | --- |
| `kid` | `test-key-1` |
| `kty` | `RSA` |
| `use` | `sig` |
| `alg` | `RS256` |
| Private key | Resides only in the test process |
| Public JWK | Returned via the JWKS endpoint |
| Issuer | `https://issuer.test.example` |

A JWKS endpoint typically returns a JSON object with a `keys` array. Do not put private exponents or private key material in JWKS. Do not commit test private keys that could be reused outside tests; ideally generate keys at suite startup or use test fixtures with no production access.

### 4.2. Starting a Mock JWKS Server

You can use MockWebServer, WireMock, or an equivalent test HTTP server. The server must support:

- Returning JWKS containing the current public key.
- Swapping JWKS to test key rotation.
- Returning an empty JWKS or missing `kid` to test unknown keys.
- Returning HTTP 500, timeouts, or malformed JSON to test key-loading errors.
- Counting JWKS calls to verify caching and refreshes.

Do not mock `JwtDecoder.decode()` in this test. The JWKS server is the simulated HTTP dependency; parsing the token and verifying the signature are still performed by the real decoder.

### 4.3. Configuring Issuer and Audience

The resource server needs to know the trusted issuer and JWKS source. With Spring Security, an illustrative configuration can use `jwk-set-uri` pointing to the test JWKS while declaring validators for `iss`, `exp`, `nbf`, and `aud`.

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://issuer.test.example
          jwk-set-uri: http://127.0.0.1:<dynamic-test-port>/jwks
```

Property names and decoder setup should be adjusted to your project's Spring Security version. When configuring both issuer and JWKS URI, verify that the decoder still performs issuer validation; providing only a JWKS URI does not automatically prove the token's issuer is right. Audience also generally requires a dedicated validator if the application configuration does not check it automatically.

In tests, override `spring.security.oauth2.resourceserver.jwt.jwk-set-uri` with the URL containing the JWKS server's dynamic port and override the issuer with the test value. The `DynamicPropertySource` example below registers both properties directly, avoiding dependence on CI runner environment placeholders.

Example Java audience validator, expressed in modern Spring Security API style:

```java
OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
    jwt.getAudience().contains("orders-api")
        ? OAuth2TokenValidatorResult.success()
        : OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Invalid audience", null)
        );

OAuth2TokenValidator<Jwt> issuerAndTime =
    JwtValidators.createDefaultWithIssuer("https://issuer.test.example");

OAuth2TokenValidator<Jwt> validator =
    new DelegatingOAuth2TokenValidator<>(issuerAndTime, audienceValidator);

decoder.setJwtValidator(validator);
```

This is a configuration example, not copy-paste code for every version. Check the APIs and validator composition used in your project. Avoid accidentally replacing the default validator with one that checks only audience, dropping expiration or issuer checks.

## 5. Creating Really Signed Test JWTs

Test JWTs must be signed with the private key corresponding to the public key currently in JWKS. A valid token typically has illustrative claims such as:

```json
{
  "iss": "https://issuer.test.example",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iat": 1795428000,
  "nbf": 1795428000,
  "exp": 1795428300,
  "scope": "orders.read orders.write"
}
```

The timestamps above are example values only; real tests should use a fixed `Clock` or timestamps relative to the clock used by the application. The token factory should allow overriding one attribute at a time:

- Right issuer or fake issuer.
- Right audience or another API.
- Unexpired or expired expiration.
- Past or future not-before.
- Sufficient or missing scope.
- Valid `kid` or nonexistent `kid`.
- Signature with the matching private key or a different key.
- Required claims present, absent, or of the wrong data type.

A good negative test changes only one condition relative to the baseline token. For example, a wrong-audience test must still have a valid signature, right issuer, and unexpired timestamps. That way, rejection proves the audience validator is functioning.

## 6. Spring Boot and MockMvc Integration Test Example

The example below shows how to structure tests. The helper names `JwtTestIssuer`, `SignedJwtFactory`, and `TestJwksServer` are illustrative abstractions; projects should implement them using an approved JWT/JWK library. The goal is to preserve the **real decoder and real HTTP bearer flow** in tests.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersResourceServerIT {

    @Autowired
    MockMvc mockMvc;

    // Static initialization ensures the JWKS endpoint exists before
    // Spring creates the ApplicationContext and resolves dynamic properties.
    static KeyPair signingKey = TestKeys.newRsaKeyPair();
    static TestJwksServer jwks = TestJwksServer.start(
        "test-key-1",
        TestKeys.toPublicJwk(signingKey.getPublic())
    );

    @DynamicPropertySource
    static void securityProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.security.oauth2.resourceserver.jwt.jwk-set-uri", jwks::uri);
        registry.add("spring.security.oauth2.resourceserver.jwt.issuer-uri",
            () -> "https://issuer.test.example");
    }

    @AfterAll
    static void stopIssuer() {
        jwks.close();
    }

    @Test
    void acceptsValidJwtWithReadScope() throws Exception {
        String token = SignedJwtFactory.with(signingKey.getPrivate())
            .keyId("test-key-1")
            .issuer("https://issuer.test.example")
            .subject("user-42")
            .audience("orders-api")
            .expiresIn(Duration.ofMinutes(5))
            .scope("orders.read")
            .sign();

        mockMvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isOk());
    }

    @Test
    void rejectsJwtWithWrongAudience() throws Exception {
        String token = SignedJwtFactory.with(signingKey.getPrivate())
            .keyId("test-key-1")
            .issuer("https://issuer.test.example")
            .subject("user-42")
            .audience("billing-api")
            .expiresIn(Duration.ofMinutes(5))
            .scope("orders.read")
            .sign();

        mockMvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void rejectsValidJwtWithoutRequiredScope() throws Exception {
        String token = SignedJwtFactory.with(signingKey.getPrivate())
            .keyId("test-key-1")
            .issuer("https://issuer.test.example")
            .subject("user-42")
            .audience("orders-api")
            .expiresIn(Duration.ofMinutes(5))
            .scope("profile.read")
            .sign();

        mockMvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
            .andExpect(status().isForbidden());
    }
}
```

To make this snippet runnable in a specific project, add the corresponding endpoints, security filter chain, test server, and token factory. Ensure the test does not accidentally activate a test slice or profile that replaces the production filter chain. If `@DynamicPropertySource` needs to read the JWKS port, start the test server before the Spring context is created and manage fixture lifecycles appropriately for the test framework.

### 6.1. Why Send the Bearer Header?

The request uses:

```http
GET /api/orders HTTP/1.1
Host: localhost
Authorization: Bearer <SIGNED_TEST_JWT>
Accept: application/json
```

This ensures the test passes through the bearer token authentication filter and decoder configured in the resource server. If a test only uses:

```java
mockMvc.perform(get("/api/orders").with(jwt()));
```

the test may inject an already-authenticated principal without running token decoding from the header. That remains useful for checking scope-to-authority mapping, but does not replace tests with genuinely signed JWTs.

## 7. Testing Scope Mapping and Endpoint Permissions

The resource server must convert scopes in the access token into authorities using consistent rules. In Spring Security, the default configuration typically maps scopes to authorities prefixed with `SCOPE_`, e.g., `orders.read` becomes `SCOPE_orders.read`. If the project customizes the converter to read `roles`, `scp`, or custom claims, tests must reflect that exact converter.

| Token | Endpoint | Expected Result |
| --- | --- | --- |
| `scope=orders.read` | `GET /api/orders` | Allowed |
| `scope=orders.write` | `GET /api/orders` | Rejected if endpoint requires read |
| `scope=orders.read` | `POST /api/orders` | Rejected if endpoint requires write |
| `scope=orders.read orders.write` | GET and POST | Allowed if other resource conditions pass |
| No scope | Endpoint requiring scope | Rejected per authorization policy |
| Valid scope, wrong tenant | Accessing another tenant's order | Rejected per object/tenant policy |

Scope tests should not just assert response status. For write endpoints, verify that the database or fake repository receives no write calls when the request is rejected. For read endpoints, verify that no data outside the subject/tenant boundary is returned.

For example, a security rule might require an authority:

```java
.requestMatchers(HttpMethod.GET, "/api/orders")
    .hasAuthority("SCOPE_orders.read")
.requestMatchers(HttpMethod.POST, "/api/orders")
    .hasAuthority("SCOPE_orders.write")
```

Tests must match the application's actual rules. If permissions are checked in method security or the service layer, test paths through those layers rather than testing only filter chain matchers.

## 8. Negative Testing Matrix for JWTs

Use a standard valid JWT as the baseline and generate the following variants. Each test should document the invalid condition, expected result, and responsible verification layer.

| Test Case | Token Variant | Resource Server Outcome |
| --- | --- | --- |
| Missing bearer token | No Authorization header sent | `401 Unauthorized` |
| Wrong header scheme | `Basic ...` or unsupported scheme | Authentication rejected |
| Malformed JWT | Missing segment, invalid base64url, broken JSON | `401 Unauthorized` |
| Invalid signature | Altered payload or signed with another private key | `401 Unauthorized` |
| Disallowed algorithm | `alg=none` or algorithm outside allowlist | `401 Unauthorized` |
| Nonexistent `kid` | Key ID not in JWKS | `401 Unauthorized` |
| Wrong issuer | `iss` differs from trusted issuer | `401 Unauthorized` |
| Wrong audience | `aud` targets another API | `401 Unauthorized` |
| Expired | `exp` in the past | `401 Unauthorized` |
| Not yet valid | `nbf` in the future beyond clock skew | `401 Unauthorized` |
| Missing required claim | Missing claim per access token profile | Authentication rejected |
| Wrong claim type | `aud`, `exp`, or policy claim has wrong type | Authentication rejected |
| Valid token, missing scope | Insufficient scope for endpoint | `403 Forbidden` when appropriate |
| Tenant mismatch | Right scope, but resource belongs to another tenant | Rejected per data policy |

Do not collapse all negative tests into a single "token invalid" test. For example, a token with an invalid signature might be rejected before the issuer/audience validator runs. If both signature and audience are wrong at once, the test does not prove audience validation. Create separate tests for each condition so a missing validator can be pinpointed precisely.

### 8.1. Time Boundaries and Clock Skew

Test these timestamps:

- `exp` one second before the current time.
- `exp` exactly at the current time according to the verifier's comparison semantics.
- `nbf` in the future, within allowed clock skew.
- `nbf` in the future, beyond clock skew.
- `iat` in the future or token age exceeding application limits.

Use a fixed or injectable clock. Avoid `Thread.sleep()` to wait for tokens to expire; this makes tests slow and flaky. If the decoder uses a system clock that is hard to substitute, you can issue tokens with timestamps far enough apart and explicit tolerances, while maintaining dedicated boundary unit tests for the validator.

## 9. Testing JWKS Caching and Key Rotation

Resource servers normally cache public keys fetched from JWKS to reduce calls to the issuer. This improves performance but introduces states that must be tested.

**Key rotation scenario:**

1. Initial JWKS contains public key `key-1`.
2. A token signed with the corresponding private key and `kid=key-1` is verified successfully by the resource server.
3. The issuer adds `key-2` to JWKS during the overlap period.
4. A new token signed with `key-2` causes the resource server to load or refresh JWKS and verifies successfully.
5. The issuer stops issuing with `key-1`, then removes the old key per policy.
6. Verify behavior for tokens signed with `key-1` according to caching, overlap, and published token lifetime.

| JWKS Situation | What to Verify |
| --- | --- |
| Normal JWKS | Token signed with key having matching `kid` is verified |
| New `kid` not in cache | Decoder refreshes JWKS per library mechanism and finds new key |
| `kid` nonexistent after refresh | Token is rejected |
| JWKS returns 500 or times out | Unverifiable tokens must be rejected; do not use arbitrary keys |
| Malformed JWKS JSON | Do not accept unverified keys |
| Multiple keys in JWKS | Select right key by `kid`, `kty`, `use`, `alg`, and policy |
| Old key removed | Acceptance/rejection matches overlap and cache policy |

Some libraries cache negative lookups or JWKS responses for a period. Tests should not assume every token with an unknown `kid` immediately triggers a new HTTP request. Verify behavior against the decoder's cache policy and the library version in use.

Never let tests hit production JWKS. If the decoder is configured with a real issuer URI, tests risk depending on the Internet or fetching real keys. Override properties for test issuer/JWKS and verify the configuration loaded in the Spring context.

## 10. Testing Infrastructure Failures and Fail-Closed Behavior

A resource server might fail to retrieve JWKS due to DNS, TLS, timeouts, HTTP 5xx, or corrupted data. Safe behavior is required: if the signature cannot be verified, the token must not be treated as valid.

Scenarios to include:

- JWKS server not started or unreachable.
- JWKS request times out.
- JWKS returns `500`.
- Issuer's TLS certificate is untrusted in TLS tests.
- JWKS returns JSON missing `keys`, invalid keys, or duplicate `kid`.
- Cache holds an old key while the issuer changed configuration; verify stale key limits per policy.
- Inconsistent issuer discovery metadata and JWKS URI if the app uses OIDC discovery.

Distinguish token errors from infrastructure errors. An invalid JWT signature usually leads to `401`; if the issuer/JWKS is unavailable, the application must also reject unverified requests, while logs/metrics should help operations recognize a dependency failure instead of attributing everything to bad client tokens.

Do not retry unboundedly on the request path. Timeouts, retry counts, and caches must be bounded so a failing issuer cannot exhaust the resource server's thread or connection pool.

## 11. Verifying Responses, Side Effects, and Logs

Integration tests must also verify what **must not happen** when a request is rejected.

For requests with invalid tokens or insufficient permissions:

- Do not invoke business services if authorization must block at the filter chain.
- Do not write or update data.
- Do not return response bodies containing protected data.
- Do not write JWTs, refresh tokens, private keys, or full Authorization headers to logs.
- Do not return stack traces or internal configuration details to clients.
- Return status codes and Bearer challenges conforming to the API contract.

For valid requests:

- Principal is created from the right verified `sub` and issuer.
- Scopes/authorities are mapped properly.
- Tenant and actor contexts are propagated properly if supported by the application.
- Only data the subject is authorized to access appears in the response.
- Audit events do not record raw tokens.

You can use a spy or fake repository to verify service invocation counts. However, do not mock the decoder in tests verifying real JWT validation. To verify transactions write no data, use a test database or repository fixture capable of checking state before and after the request.

## 12. Distinguishing 401 and 403 in Tests

With Bearer tokens per RFC 6750, check error semantics:

| Situation | Common Outcome | Meaning |
| --- | --- | --- |
| Missing token | `401 Unauthorized` | Request is unauthenticated |
| Invalid signature, expired, wrong issuer/audience | `401 Unauthorized`, `invalid_token` when appropriate | Invalid bearer token |
| Valid token, missing scope | `403 Forbidden`, `insufficient_scope` when appropriate | Authenticated but lacks permissions |
| Sufficient scope, does not own resource | `403` or `404` per policy | Rejected by resource-level authorization |

`WWW-Authenticate` structure and response bodies must follow the API contract. Avoid coupling tests to internal error wording of a specific framework version if that wording is not part of the public contract; assert status codes, challenges, and required fields.

## 13. Sample Test Plan for a Resource Server

Before running the suite, document the framework version, issuer/audience configuration, authority mapping rules, JWKS source, clock skew, and cache policy. The sample plan below can be used to review coverage:

| Group | Minimum Tests | Passing Criteria |
| --- | --- | --- |
| HTTP bearer flow | Valid token via Authorization header | Request traverses real decoder and returns expected result |
| Signature | Invalid signature, disallowed algorithm | Rejected |
| Trust | Wrong issuer, unknown `kid` | Rejected |
| Audience | Matching API, wrong API | Only tokens targeting the right API are accepted |
| Time | Expired, not yet valid, clock skew | Outcome matches configured boundaries |
| Claims | Missing claim, wrong type | Rejected per profile |
| Authorization | Sufficient scope, missing scope | Allowed on permitted endpoints; insufficient privileges blocked |
| Resource ownership | Wrong tenant or owner | No data leaked and no side effects |
| JWKS | Rotation, timeout, 5xx, malformed | Refresh and fail-closed per policy |
| Observability | Audit/logs/errors | No token or secret leaked |
| Repeatability | Deterministic test clock and keys | Suite runs reliably, independent of production |

A good suite covers both passing and failing tests, checking responses as well as data state. For key rotation or caching tests, run sequentially in explicit scenarios so parallel tests do not mutate each other's JWKS fixtures.

## 14. Common Mistakes

**Using only `jwt()` across all tests.** Tests prove authorization mapping but do not check signature, issuer, audience, or JWKS. Add integration tests sending signed JWTs via the bearer header.

**Mocking `JwtDecoder` and concluding the resource server validates JWTs safely.** Mocking bypasses the exact component under test. Keep the real decoder and mock only the JWKS HTTP server.

**Checking only the signature.** A JWT with a valid signature can still have the wrong issuer, audience, expiration, or token type. Add validators matching the access token profile.

**Skipping audience validation.** A token issued for API A could be accepted at API B if the resource server checks only issuer and signature. Always attach an audience validator and test wrong audiences.

**Using production issuer/JWKS in CI.** Tests depend on external network, keys, and state. Run local test issuer/JWKS, override configuration, and block outbound calls if needed.

**Disabling the filter chain in tests to call controllers easily.** Those tests no longer test the resource server. Only disable security in controller tests outside this verification scope.

**Asserting status codes without checking side effects.** A rejected request might still have written data if authorization is misplaced. Verify repository/database state and service invocations.

**Ignoring key rotation and caching.** The application could reject valid new tokens or keep accepting removed keys past the overlap window. Test JWKS refresh and cache behavior.

## 15. Acceptance Checklist

- [ ] Tests execute over HTTP and the real bearer authentication filter.
- [ ] JWTs are signed with a test private key; public keys reside in test JWKS.
- [ ] Real decoder verifies signatures and enforces the algorithm allowlist.
- [ ] Issuer, audience, `exp`, `nbf`, and profile claims are checked.
- [ ] Tests cover invalid signature, unknown `kid`, malformed tokens, and expired tokens.
- [ ] Tests cover scopes/authorities and distinguish `401` from `403`.
- [ ] Tests cover tenant/resource ownership and confirm no side effects on rejection.
- [ ] Tests cover JWKS rotation, caching, timeouts, and HTTP 5xx.
- [ ] No production issuer/JWKS calls occur in CI.
- [ ] Decoder is not mocked in the real JWT validation test group.
- [ ] Logs, traces, and responses do not leak tokens or secrets.
- [ ] Tests are repeatable using deterministic keys and time.

## 16. Self-Check Questions

**1. Why must resource server integration tests send JWTs in the Authorization header?**

So requests pass through the real bearer authentication filter, JWT decoder, and validators. Injecting a principal directly bypasses token validation.

**2. Is a token with a valid signature and valid issuer but audience `billing-api` accepted by `orders-api`?**

No, if policy requires audience `orders-api`. Signature and issuer alone do not prove the token was issued for the current resource server.

**3. Why should scopes be tested separately from signatures?**

A valid signature only confirms token integrity and issuer; scopes govern permissions. A valid token lacking required scopes should authenticate successfully and then be denied by authorization.

**4. If the JWKS server returns an error, may the resource server let requests proceed?**

It cannot accept new tokens without a trusted public key to verify them. If the cache holds a valid key, behavior depends on cache policy; when verification is impossible, it must fail closed.

**5. Can Spring Security Test's `jwt()` alone be used to sign off on a resource server?**

No. It is useful for testing authorization mapping, but does not replace integration tests using signed JWTs and the real decoder.

**6. What must key rotation tests verify?**

That the resource server picks up the new key, selects the right `kid`, keeps the old key during the allowed overlap window, and stops trusting the old key per policy after rotation completes.

## Reference Standards

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): token structure and registered claims such as `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validating algorithms, issuer, audience, and JWT risks.
- [RFC 9068 – JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer header, `invalid_token`, and `insufficient_scope`.
- [RFC 8414 – OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): authorization server metadata.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): discovery metadata and JWKS URI.
- [Spring Security – OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): configuring resource servers and JWT decoders.
- [Spring Security – Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): OAuth2/JWT testing support in MockMvc.
