# Adding Security Tests

A Resource Server using opaque access tokens is only secure when the entire path from request to authorization decision is verified. A token may be introspected successfully yet still have the wrong audience; have the right scope yet belong to a different tenant; already be revoked yet still remain in the positive cache; or a request may be accepted when the Authorization Server times out due to an unsafe fallback. Therefore, security testing must verify **the behavior of the entire filter chain, introspection client, authorization policy, cache, failure handling, and telemetry**, not just test a single token-parsing method.

The lesson **“Adding Security Tests”** belongs to the chapter **“Hands-On Project”** of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module helps learners understand opaque access tokens in OAuth 2.0, distinguish them from JWTs, and understand how an RS verifies validity via introspection; while also managing scope, audience, expiration, revocation, caching, and resilience. This lesson guides you in building a practical test suite for Spring Boot 3.x/Spring Security 6.5+ with Java 17+: designing a test matrix, standing up a mock Authorization Server, sending Bearer tokens through the real security filter chain, verifying positive/negative authorization, simulating network failures, and verifying that tokens/secrets do not leak into logs.

The services, endpoints, token aliases, clients, and figures below are simulated. This is a test-design lab; replace endpoints, claim mappings, and SLOs according to your actual system's contract. Do not use production access tokens, refresh tokens, client secrets, or private keys in tests.

## 1. Project Objectives

After this hands-on lesson, the team should be able to:

1. Distinguish unit tests, slice tests, integration tests, contract tests, and fault tests in token security.
2. Send requests with Authorization: Bearer ... through the real SecurityFilterChain.
3. Verify that the RS calls the correct introspection endpoint using the configured caller credentials.
4. Reject inactive, expired, malformed, wrong-audience, and insufficient-scope tokens.
5. Verify tenant/object authorization after authentication succeeds.
6. Verify that caching does not keep an active verdict past expiration or the revocation SLO.
7. Prove that AS timeout/5xx does not create an authenticated principal when no trustworthy verdict is available.
8. Detect filter-chain matcher, chain order, and cross-validator fallback bugs.
9. Verify that logs/traces do not contain raw bearer tokens or client secrets.
10. Integrate security tests into CI with stable, easily diagnosable results.

### 1.1. Expected Outcomes

A complete lab should produce:

- A test matrix with positive, negative, and failure cases.
- Test-only token aliases and introspection response fixtures.
- A mock introspection endpoint or deterministic OpaqueTokenIntrospector.
- Integration tests through HTTP/filter chain.
- Authorization tests for scope, audience, tenant, and object ownership.
- Expiration/revocation/cache tests.
- AS outage, malformed response, and caller-authentication tests.
- Logging/privacy regression tests.
- A CI report and acceptance criteria.

You do not need a test for every line of code. The goal is to test the security properties and boundaries that could cause unauthorized access.

## 2. Sample Architecture for the Lab

Assume there are:

- OAuth client `orders-web-test`.
- Authorization Server `https://identity.test.local`.
- Resource Server `orders-api`.
- Introspection endpoint `/oauth2/introspect`.
- Audience `https://api.test.local/orders`.
- Scopes `orders:read` and `orders:write`.
- RS caller identity `orders-rs-test`.

Request flow:

```mermaid
sequenceDiagram
    participant Test as Test Client
    participant RS as Orders Resource Server
    participant Filter as Spring Security Filter Chain
    participant Intro as OpaqueTokenIntrospector
    participant AS as Stub Authorization Server
    participant API as Orders Controller
    Test->>RS: GET /api/orders/42 + Bearer token
    RS->>Filter: HTTP request
    Filter->>Intro: introspect(token)
    Intro->>AS: POST /oauth2/introspect + RS authentication
    AS-->>Intro: active + scope + aud + exp
    Intro-->>Filter: authenticated principal / reject
    Filter->>API: authorized request
    API-->>Test: 200 / 403 / 401 / 5xx
```

In tests, the AS is a separate HTTP stub. As a result, integration tests verify serialization, endpoint, HTTP authentication, response parsing, and error mapping. Unit tests for authorization policy can use a directly constructed OAuth2AuthenticatedPrincipal, but do not replace integration tests.

### 2.1. Trust Boundaries to Test

| Boundary | Test question |
|---|---|
| Test client → RS | How are missing/duplicate/malformed Bearer headers handled? |
| RS filter chain → introspector | Does the token reach the right validator? |
| RS → AS | Are endpoint/TLS/caller authentication correct? |
| AS response → RS principal | Are active, aud, scope, and exp verified? |
| Principal → controller | Does tenant/object authorization run? |
| RS → logs/traces | Are raw tokens/secrets logged? |
| Cache → request | Does a cached verdict exceed the TTL/expiry/revocation contract? |

### 2.2. Threats the Test Suite Must Cover

- Bearer token theft/replay.
- Token confusion between JWT and opaque.
- Cross-audience or cross-resource acceptance.
- Scope escalation.
- Cross-tenant/object access.
- Revoked/expired token acceptance.
- Introspection caller impersonation.
- Fail-open when AS is unavailable.
- Cache poisoning or stale positive verdict.
- Secret/token leakage via logs, traces, exceptions, or test reports.

## 3. Test Layering

A durable test suite separates tests by what needs to be proven:

| Layer | Real components | Mocked components | Goal |
|---|---|---|---|
| Unit | Policy/mapper/cache logic | Principal, clock, repositories | Local rules |
| Spring slice | Security config/filter chain | Introspector or HTTP client | Chain/matcher/authorization |
| Integration | Boot app, filters, HTTP client | AS stub, database if needed | End-to-end request path |
| Contract | Request/response schema | AS contract server | AS–RS compatibility |
| Fault/resilience | RS HTTP path | AS timeout/5xx/429/TLS error | Failure behavior |
| Security regression | Logging, authorization, cache | Test credentials | No vulnerability regression |
| Performance | RS + introspection/cache | Load generator, AS test double | QPS, latency, concurrency |

### 3.1. Do Not Rely Only on Mock Authentication

SecurityMockMvcRequestPostProcessors.opaqueToken() is useful for testing authorization rules with a pre-built authentication. It **does not prove** that the Bearer token is read, the introspection HTTP call is made, caller credentials are sent, or AS errors are handled properly.

Therefore:

- Use opaqueToken() for policy unit/slice tests.
- Use a real Bearer header with an AS stub for integration tests.
- Assert introspection request count/body/authentication to verify the exact boundary.

### 3.2. Do Not Assert Only HTTP Status

A request returning 401 may be rejected by CSRF, route matcher, missing authentication, or introspection. For security tests, status alone is not enough.

Also assert:

- Whether the controller is invoked.
- Which introspector/decoder is invoked.
- How many requests the AS stub receives.
- Which principal/authorities are created.
- Cache hit/miss and invalidation events.
- Whether logs contain token/secret markers.

## 4. Preparing the Project and Test Dependencies

Gradle Kotlin DSL example:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.wiremock:wiremock-standalone:3.9.2")
}
```

The WireMock version example is for illustration only. In a real project, use a version approved by dependency management/security review; do not add a dependency just to run an example if the project already has a suitable HTTP mock server.

### 4.1. Suggested Test Structure

```text
src/test/java/com/example/orders/
  security/
    OpaqueTokenSecurityConfigTest.java
    OpaqueTokenIntrospectionIT.java
    OpaqueTokenAuthorizationTest.java
    OpaqueTokenFailureHandlingIT.java
    OpaqueTokenRevocationCacheIT.java
    OpaqueTokenPrivacyTest.java
    TestTokenFixtures.java
    StubAuthorizationServer.java
src/test/resources/
  application-test.yml
  logback-test.xml
```

Test class names are suggestions. Follow the project's existing naming convention. The IT suffix is typically reserved for integration tests if the build separates unit and integration tasks.

### 4.2. The Test Environment Must Be Isolated

- Use local/test-only issuers and endpoints.
- Use mock keys/certificates/client secrets.
- Do not connect to a production AS or token store.
- Do not reuse databases containing real data.
- Disable or redirect out-of-scope outbound integrations.
- Do not share test credentials across multiple pipelines if avoidable.

## 5. Creating Safe Token Fixtures

An opaque token fixture is just a simulated random string. Name aliases readably so tests do not depend on real token values:

```java
final class TestTokenFixtures {
    static final String ACTIVE_ORDERS_READ = "test-opaque-active-orders-read-001";
    static final String ACTIVE_ORDERS_WRITE = "test-opaque-active-orders-write-002";
    static final String INACTIVE = "test-opaque-inactive-003";
    static final String EXPIRED = "test-opaque-expired-004";
    static final String WRONG_AUDIENCE = "test-opaque-wrong-aud-005";
    static final String WRONG_SCOPE = "test-opaque-wrong-scope-006";
    static final String MALFORMED_RESPONSE = "test-opaque-malformed-007";

    private TestTokenFixtures() {}
}
```

The aliases above are not production tokens and are not accepted by a real AS. If a test needs a higher-entropy format, generate it with SecureRandom during setup and discard it after the test; do not commit tokens usable in other environments.

### 5.1. Introspection Response Fixtures

A typical active response:

```json
{
  "active": true,
  "client_id": "orders-web-test",
  "sub": "user-42",
  "aud": ["https://api.test.local/orders"],
  "scope": "orders:read",
  "exp": 1796472000,
  "iat": 1796471100,
  "iss": "https://identity.test.local"
}
```

Timestamps in fixtures must be generated relative to a test Clock or fixed test date. Do not copy the current timestamp and let tests expire over real wall-clock time.

### 5.2. Active Does Not Mean Authorized

A test fixture with active:true only asserts that the AS recognizes the token as active. The RS must still validate audience, expiry, scope mapping, tenant context, and application-level object authorization.

## 6. Standing Up an Authorization Server Stub

Integration tests should use a mock HTTP server so the RS sends real requests. WireMock can inspect path, method, headers, and body and return responses based on token alias.

Skeleton example:

```java
class StubAuthorizationServer {
    private final WireMockServer server =
        new WireMockServer(wireMockConfig().dynamicPort());

    void start() {
        server.start();
    }

    String baseUrl() {
        return server.baseUrl();
    }

    void stubActive(String token, String responseJson) {
        server.stubFor(post(urlPathEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=" + token))
            .willReturn(okJson(responseJson)));
    }

    void stubInactive(String token) {
        server.stubFor(post(urlPathEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=" + token))
            .willReturn(okJson("{\"active\":false}")));
    }

    void stop() {
        server.stop();
    }
}
```

This is an illustrative skeleton. In real tests, URL-encode the form body properly and match parsed form parameters instead of manual string concatenation; if using HTTP Basic or private_key_jwt, assert the correct caller authentication. With mTLS, use test certificates and a corresponding HTTPS stub.

### 6.1. Verify RS Caller Authentication

Do not just stub returning active. Verify that the request has the right caller identity/credentials:

- Client ID or workload identity matches Orders RS.
- Credential method matches the contract.
- Secret does not appear in the request body if the contract requires HTTP Basic or a signed assertion.
- Wrong/missing credentials receive 401/403 from the AS stub.
- Payments RS credentials must not be used for Orders RS.

### 6.2. Do Not Log Credentials into WireMock Journal/Reports

The test server may store full request headers/bodies in memory and print them on failure. Configure redaction or assert header presence/value internally without dumping secrets. Test reports should only display alias names.

## 7. Configuring the Test Profile for the Resource Server

Example endpoint configuration overridden by test properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${TEST_INTROSPECTION_URI}
          client-id: orders-rs-test
          client-secret: ${TEST_INTROSPECTION_SECRET}
```

Property names depend on the specific Spring Security/application configuration. With a custom OpaqueTokenIntrospector, inject baseUrl and credentials via configuration properties. Do not hardcode production endpoints or secrets into test source.

### 7.1. Test Property Override

Tests should:

- Provide a dynamic port from the stub server.
- Inject the URI into the application context before beans are created.
- Use mock secrets that can be rotated between tests.
- Reset stub mappings/journal between test cases.
- Close the server/context after the test.

Do not mutate process-wide environment variables in parallel tests if it could cause races. Use an isolated property source/context or dynamic property registration.

## 8. Testing SecurityFilterChain with MockMvc

Integration tests must send a real Bearer header through the filter chain. Structure example:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OpaqueTokenIntrospectionIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    void acceptsActiveOrdersReadToken() throws Exception {
        // AS stub trả active=true, aud=Orders, scope=orders:read.
        mockMvc.perform(get("/api/orders/42")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + TestTokenFixtures.ACTIVE_ORDERS_READ))
            .andExpect(status().isOk());
    }
}
```

This is a skeleton; test setup needs to start the AS stub before the Spring context creates the introspector and register the dynamic endpoint. The controller should return a fixture containing no real data.

### 8.1. Verify Introspection Was Called

After the request, verify the stub:

```java
verify(1, postRequestedFor(urlPathEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=" +
        TestTokenFixtures.ACTIVE_ORDERS_READ)));
```

If production uses caching, request counts may differ on cache hits. This test should run with cache disabled/isolated or assert the exact count per the cache policy.

### 8.2. Assert Endpoint and HTTP Method

Verify:

- Method is POST per the RFC 7662 request profile.
- Path is the introspection endpoint from trusted config.
- Content-Type has the correct format.
- Token is in the request body per the contract.
- Token is not sent in the query string or URL.
- Token is not sent to an endpoint taken from a client request/header.

### 8.3. Test Missing and Malformed Authorization Headers

Cases:

| Request header | Expected |
|---|---|
| No Authorization | 401 for protected endpoint |
| `Bearer` without credential | 401 |
| `Basic ...` when only Bearer is allowed | 401 |
| Wrong scheme casing/format per parser | Reject per contract |
| Empty Bearer | 401 |
| Two conflicting Authorization headers | Reject or handle explicitly at gateway |
| Header with unusual whitespace/encoding | Reject if invalid |

Assert that the AS stub **receives no request** if the header cannot be parsed into a Bearer token.

## 9. Explicit Security Chain Configuration

Illustrative example of a stateless API using opaque tokens:

```java
@Configuration
@EnableWebSecurity
class OrdersSecurityConfiguration {
    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.opaqueToken(
                Customizer.withDefaults()))
            .build();
    }
}
```

This is a condensed configuration. In production, you must supply the introspector/endpoint/caller credentials and custom validation for audience/issuer/tenant if the profile requires it. With multiple SecurityFilterChains, there must be a clear fallback chain and tests for chain order/matchers.

### 9.1. Test Method Authorization

| Token authority | Request | Expected |
|---|---|---|
| `SCOPE_orders:read` | GET `/api/orders/**` | 200 |
| `SCOPE_orders:read` | POST `/api/orders` | 403 |
| `SCOPE_orders:write` | GET `/api/orders/42` | 403 if read is a separate permission |
| No scope | GET `/api/orders/42` | 403 |
| `SCOPE_orders:admin` | Read route | Allowed only if policy explicitly defines admin hierarchy |

Do not automatically assume `orders:write` includes `orders:read`. Scope hierarchy must be a documented and tested policy.

### 9.2. CSRF in a Stateless API

POST may return 403 due to CSRF before scope authorization runs if the application retains CSRF protection for cookie/session flows. For APIs that only accept Bearer tokens and do not use ambient browser credentials, CSRF can be configured per the security design; however, protection must be kept for other browser/session routes. Do not disable CSRF application-wide just to make POST tests pass.

## 10. Testing OpaqueTokenIntrospector and Principal Mapping

Spring Security provides `OpaqueTokenIntrospector` to convert a token into an `OAuth2AuthenticatedPrincipal`. If you need to validate issuer, audience, expiry, or custom metadata, you can wrap the default introspector with a custom validator.

Illustrative wrapper example:

```java
final class OrdersAudienceIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;
    private final Clock clock;

    OrdersAudienceIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedAudience,
            Clock clock) {
        this.delegate = delegate;
        this.expectedIssuer = expectedIssuer;
        this.expectedAudience = expectedAudience;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        Map<String, Object> attributes = principal.getAttributes();
        if (!expectedIssuer.equals(attributes.get("iss"))) {
            throw invalidToken();
        }

        if (!containsAudience(attributes.get("aud"), expectedAudience)) {
            throw invalidToken();
        }

        Instant exp = readInstant(attributes.get("exp"));
        if (exp == null || !clock.instant().isBefore(exp)) {
            throw invalidToken();
        }

        return principal;
    }

    private OAuth2AuthenticationException invalidToken() {
        return new OAuth2AuthenticationException(
            new OAuth2Error(OAuth2ErrorCodes.INVALID_TOKEN));
    }
}
```

This is intentionally pseudocode: `containsAudience` and `readInstant` must handle the exact JSON types returned by the AS, including string/number if the contract permits; do not perform unchecked casts. A separate `OAuth2TokenValidator`-style component can be used for easier unit testing. Do not assume every `OpaqueTokenIntrospector` implementation automatically enforces issuer/audience/expiry like a JWT decoder.

### 10.1. Unit Testing Audience

Test matrix:

| Introspection attribute | Expected |
|---|---|
| `aud` contains exact Orders URI | Pass |
| `aud` contains only Payments URI | Reject |
| `aud` contains both Orders and Payments | Per approved multi-audience policy |
| `aud` missing/null | Reject |
| `aud` wrong data type | Reject |
| Wrong issuer | Reject |

If the contract permits multiple audiences, tests must verify the RS only accepts an allowlisted set of audiences; do not merely check whether `aud` contains an arbitrary string.

### 10.2. Unit Testing Expiration

Inject `Clock` for deterministic tests:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-05T10:00:00Z"),
    ZoneOffset.UTC);
```

Test:

- `exp` in the future: pass.
- `exp` equal to current time: reject.
- `exp` in the past: reject.
- `exp` null/missing: reject if required by the contract.
- `exp` wrong type/overflow: reject.
- Clock skew is applied only if explicitly defined by policy.

Do not use `Thread.sleep()` to wait for a token to expire; swap the clock or use a controllable ticker.

### 10.3. Principal Mapping

Verify:

- `sub` is mapped to the principal name within the issuer namespace.
- Client/workload tokens are not mistaken for end-user tokens.
- Scope string is split into authorities per the contract.
- Roles are not auto-granted from untrusted claims.
- Missing/invalid subject is handled per the profile.
- Tenant attribute is sourced from trusted metadata.

Prevent principal name collisions between two issuers if multiple issuers coexist.

## 11. Test Matrix: Authentication and Introspection

This is the foundational set of cases:

| ID | AS response | Request | Expected |
|---|---|---|---|
| AUTH-01 | `active:true`, valid aud/scope | GET Orders | 200 |
| AUTH-02 | `active:false` | GET Orders | 401 |
| AUTH-03 | `active:true`, wrong issuer | GET Orders | 401 |
| AUTH-04 | `active:true`, wrong audience | GET Orders | 401 |
| AUTH-05 | `active:true`, expired exp | GET Orders | 401 |
| AUTH-06 | `active:true`, missing read scope | GET Orders | 403 |
| AUTH-07 | JSON missing `active` | GET Orders | Fail closed |
| AUTH-08 | `active` wrong type | GET Orders | Fail closed |
| AUTH-09 | HTTP 401 from AS | GET Orders | Server integration error; do not treat user token as inactive |
| AUTH-10 | HTTP 403 from AS | GET Orders | Server integration error |
| AUTH-11 | HTTP 429/5xx | GET Orders | Fail closed per error contract |
| AUTH-12 | Timeout/TLS/DNS error | GET Orders | Fail closed, no controller |
| AUTH-13 | Malformed token | GET Orders | 401 |
| AUTH-14 | No Bearer token | GET Orders | 401 |

The status for AS integration errors depends on the application's exception mapping. What is mandatory is not creating a principal or allowing a protected controller to run without a trustworthy verdict; at the same time, do not label caller/AS errors as end-user `invalid_token` if that misleads diagnosis.

### 11.1. Testing Inactive vs Error

`HTTP 200` with `active:false` is a verdict that the token is inactive. `HTTP 401` from the introspection server can often mean wrong/expired RS caller credentials. The two cases need different metrics, log reason codes, and API mappings.

### 11.2. Testing Malformed Responses

Responses to reject:

- Empty body.
- Invalid JSON.
- JSON array instead of object.
- Missing `active`.
- `active` as string `"true"` if the contract requires boolean.
- `scope` wrong type.
- `aud` wrong type.
- Unparseable timestamp.
- Incorrect response content-type.

Do not infer `active:true` when a field is missing or parsing fails.

## 12. Testing Authorization: Scope, Audience, Tenant, and Object

Authentication verifies the token; authorization decides what the token may do.

### 12.1. Scope Matrix

| Scope in token | Operation | Expected |
|---|---|---|
| `orders:read` | GET order | Allow |
| `orders:read` | POST order | Deny |
| `orders:write` | POST order | Allow if resource policy permits |
| `payments:read` | GET order | Deny |
| Empty scope | GET order | Deny |
| Unknown scope | GET order | Ignore/reject per contract; do not auto-map to role |

### 12.2. Audience Matrix

| Audience | Target RS | Expected |
|---|---|---|
| Orders | Orders API | Allow if other conditions pass |
| Payments | Orders API | Deny |
| Orders + Payments | Orders API | Allow only if policy explicitly supports multi-audience |
| Missing | Orders API | Deny |
| Wrong issuer + Orders aud | Orders API | Deny |

### 12.3. Tenant Isolation

Fixture:

```text
Token subject: user-42
Token tenant: tenant-blue
Order 100: tenant-blue
Order 200: tenant-red
```

Expected:

- `GET /api/orders/100` may be allowed if scope and ownership policy pass.
- `GET /api/orders/200` must be denied even if the token is active and has `orders:read`.
- A client sending `X-Tenant-Id: tenant-red` must not override the verified tenant context.
- Missing trusted tenant mapping must fail closed.

### 12.4. Object-Level Authorization

Do not test only roles/scopes. Test resource ownership, relationships, delegated access, and service-account access. A token with `orders:read` does not imply being able to read every order in every tenant.

### 12.5. Testing No Side Effects on Denial

When a token is invalid or authorization is denied:

- Controller business methods must not run if rejected at filter/method security.
- Repository writes must not be called.
- Events/queues must not be published.
- An audit denial event may be logged but must not contain the bearer token.

Assert side-effect counters or test database state; asserting only 403 is not enough.

## 13. Testing Filter-Chain Selection and No Cross-Fallback

If the application has legacy JWT routes and opaque routes, test that the right chain is selected.

| Request path | Credential | Expected path |
|---|---|---|
| `/api/orders/**` | Active opaque | Opaque introspector |
| `/api/orders/**` | Valid JWT | Reject |
| `/api/legacy/**` | Valid JWT | JWT decoder |
| `/api/legacy/**` | Opaque token | Reject |
| `/api/unmapped/**` | Any token | Deny by fallback policy |

### 13.1. Assert Validator Invocation

Use separate spies/mocks for decoder and introspector in filter-chain tests:

- The Orders route calls the opaque introspector exactly once (except on cache hit).
- The JWT decoder is not called when a request hits an opaque-only route.
- A JWT signature failure must not fall back to introspection.
- An introspection timeout must not fall back to JWT.
- Unknown routes must not fall into a permissive chain.

### 13.2. Chain Order

Spring Security picks the first chain with a matching matcher. Tests need to catch:

- Too broad a matcher on the first chain.
- Specialized chains never being selected.
- New routes matching no chain.
- Fallback chains permitting unintended requests.

Assert chain behavior via endpoint markers or validator invocation; do not rely solely on status.

## 14. Testing Expiration, Revocation, and Cache

This is the part easily missed when only mocking introspection responses. Caching can turn a valid verdict at time T0 into stale access at T1.

### 14.1. Expiration Must Beat Cache TTL

If a token expires in 4 seconds while the positive cache TTL is 15 seconds, the RS must not continue accepting the token for another 11 seconds. Effective cache expiry must be bounded by token expiration:

`effectiveCacheExpiry = min(cacheInsertedAt + positiveTtl, tokenExp)`

Test:

1. Create an active token with exp in 4 seconds.
2. Introspect the first time and receive active.
3. Advance test clock by 3 seconds; the request may still be accepted.
4. Advance another 2 seconds; the request must be rejected even though the cache entry has not reached the configured TTL.
5. Assert no further AS call is needed if the local expiry check is sufficient to reject.

### 14.2. Controllable Test Clock

Test clock example:

```java
final class MutableClock extends Clock {
    private Instant current;

    MutableClock(Instant initial) {
        this.current = initial;
    }

    void advance(Duration duration) {
        current = current.plus(duration);
    }

    @Override
    public Instant instant() {
        return current;
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return this;
    }
}
```

This is a minimal example for single-threaded tests. If tests run in parallel, use a separate clock instance per test or a thread-safe Clock. Cache libraries may use a separate ticker/monotonic time; inject the corresponding ticker instead of only changing wall clock.

### 14.3. Revocation Test

Scenario:

1. AS stub returns active=true.
2. First request succeeds and creates a positive cache entry.
3. Test changes AS state to active=false or emits a revocation invalidation event.
4. Subsequent requests must be rejected within the defined revocation SLO.
5. Assert the cache entry is invalidated or its TTL expired.

Do not only assert that the AS revoked the token. Measure **from the moment revocation is committed until the last time the RS accepts the token**.

### 14.4. Positive Cache

Verify:

- TTL does not exceed policy.
- TTL does not exceed token exp.
- Cache keys do not collide across issuer/resource contexts.
- A Payments token does not reuse an Orders verdict.
- Cache does not store raw bearer tokens if the design can use a keyed fingerprint.
- Cache eviction does not cause the system to fail open.
- Cache backend outages are handled per failure policy.

### 14.5. Negative Cache

Negative caching can reduce repeated introspection for inactive/unknown tokens, but must have a bounded TTL. Test:

- Unknown tokens are cached inactive per TTL.
- When a new token is issued, negative caching does not block the token for a long duration.
- Cache key includes issuer/resource context.
- Cache invalidation can clear negative entries if AS consistency requires it.

### 14.6. Concurrency and Single-Flight

If multiple concurrent requests arrive with the same token cache miss:

- Is there single-flight/request coalescing per design?
- How many introspection requests are sent?
- Does a failure on the first request wrongly propagate to other requests?
- Is there a race between cache fill and revocation invalidation?
- Can a response be cached for the wrong audience/resource?

Use barriers/latches and deterministic stubs to create concurrency. Do not use random sleeps to “hope” a race occurs.

## 15. Testing Resilience and Failure Handling

Opaque introspection creates a remote dependency. Tests must verify that the RS does not turn dependency errors into authorization success.

### 15.1. Failure Matrix

| Failure | Trustworthy verdict? | Expected behavior |
|---|---|---|
| AS returns active:false | Yes | 401 invalid token |
| AS returns HTTP 401/403 to RS | No | Server-side integration failure, alert |
| AS returns 429 | No | Fail closed; retry within budget if policy allows |
| AS returns 5xx | No | Fail closed; bounded retry/circuit breaker |
| Connect/read timeout | No | Fail closed on cache miss |
| DNS/TLS failure | No | Fail closed, dependency alert |
| Malformed JSON | No | Fail closed, protocol error |
| Missing active | No | Fail closed |
| Valid cache hit | Yes per policy | May continue within bounded window |
| Expired cache hit | No | Reject |

### 15.2. Timeout Test

Stub AS holds the connection or delays the response beyond the read timeout. Assert:

- Request is not authenticated.
- Protected controller is not called.
- API returns status per server dependency contract (typically 503/5xx), not disguised as active:false.
- Timeout metric increments.
- Raw token does not appear in exceptions/logs.
- No infinite retries.

### 15.3. Retry Budget

If the client has retries:

- Retry only defined transient errors.
- Limit retry count and total duration.
- Do not retry HTTP 401/403 caller credential failures.
- Include backoff/jitter if appropriate.
- Do not exceed the API's request deadline.
- Do not resend raw tokens to a different endpoint.

Verify request counts with WireMock verification. One API request must not amplify into dozens of introspection calls when the AS returns 503.

### 15.4. Circuit Breaker

If there is a circuit breaker, test:

- Opens the circuit after the configured threshold.
- When open, cache misses fail closed.
- Cache hits are used only if still within TTL/policy.
- Half-open probes are limited.
- Circuit resets when the dependency recovers.
- There is no fallback JWT/allow path when the circuit is open.

### 15.5. AS 401 Is Not User Token 401

This is an important distinction. If the AS returns 401 for an introspection request, the RS caller credentials may have been rotated incorrectly or the client registration may be disabled. The API should not tell the end-user that their access token is invalid if the cause is a service integration issue. Use separate reason codes/metrics and server-side status per the API error contract.

## 16. Testing Caller Authentication and Credential Rotation

Introspection credentials belong to the RS workload, separate from the user's bearer token.

### 16.1. Caller Authentication Tests

- Valid RS credentials are accepted.
- Missing credentials are rejected.
- Wrong credentials are rejected.
- Revoked credentials are rejected.
- Orders RS does not use Payments RS credentials.
- Callers cannot introspect resources outside their authorization scope.
- AS audit identifies the correct RS client/workload.

### 16.2. Secret Rotation Test

Scenario:

1. AS stub accepts credential version A.
2. RS deploys credential version B within the overlap window.
3. Verify requests use B.
4. AS stops accepting A.
5. Verify requests still succeed with B.
6. Verify neither A nor B is logged.

Test failure cases as well when the RS has not reloaded the secret or the AS retires A too early. Rotation requires an overlap/coordination contract; do not leave unlimited credential fallback.

### 16.3. Do Not Log Secrets into Test Failure Output

Do not use assertion messages that print the entire Authorization header. If a test fails, the report should state “caller credential missing/wrong alias” instead of printing plaintext secrets.

## 17. Testing Privacy and Secret Redaction

A bearer token is a credential even when opaque and non-decodable. Introspection responses may contain subject, client, audience, scope, and tenant metadata.

### 17.1. Sentinel Test

Use test-only markers:

```java
String tokenMarker = "TEST_ONLY_OPAQUE_SECRET_SENTINEL_7F2A";
String clientSecretMarker = "TEST_ONLY_CLIENT_SECRET_SENTINEL_9C1B";
```

Send requests through the application, trigger an intentional authentication failure, collect test logs/traces, and assert the markers do not appear. Use a test log appender or in-memory test exporter; do not scan production logs using production credentials.

### 17.2. Check Every Channel

- Application logs.
- Gateway/proxy logs if present in the test environment.
- Traces/span attributes.
- Exception messages.
- WireMock journal.
- Test reports/screenshots.
- CI console output.
- Metrics labels.

Do not place raw tokens, client secrets, refresh tokens, or full introspection responses into metrics labels. Metric labels must have low cardinality and contain no PII.

### 17.3. What Can Audit Log?

It can log:

- Event type: token_validation.
- Resource server alias.
- Issuer alias.
- Token format.
- Outcome/reason code.
- Request/correlation ID without credentials.
- Timestamp.

There is no need to log token values to prove a request was authenticated. If token correlation is needed, use a separately designed and protected identifier/fingerprint, not an ad-hoc hash treated as anonymous.

## 18. AS–RS Contract Tests

Contract tests help detect changes in response schema or caller authentication between AS and RS.

### 18.1. Response Contract

Verify:

- Valid JSON object.
- Mandatory boolean active.
- scope in consistent format.
- aud matching agreed array/string contract.
- exp, iat, nbf with correct types and semantics.
- iss/client_id/sub matching agreed mapping.
- Unknown fields handled per forward-compatibility policy.
- Null/missing required fields rejected.

### 18.2. Request Contract

- POST to the right endpoint.
- Token passed in the right form field.
- RS client authentication matching profile.
- No query string for bearer tokens.
- TLS trust and endpoint config pinned/allowlisted.
- Request timeout within budget.

### 18.3. Schema Compatibility

If the AS changes aud from string to array, or scope changes delimiter, contract tests must fail before production rollout. Do not “tolerate” all data types because that can turn malformed responses into authorization bypasses.

### 18.4. Consumer-Driven Contracts

If there are multiple RSs, each consumer documents required fields and behavior when fields are missing. The AS can use the contract suite to avoid breaking changes; RSs use provider fixtures to detect regressions. Do not let contract tests depend on the production AS.

## 19. Unit and Slice Tests with spring-security-test

For authorization rules, you can construct a mock opaque authentication to verify policy without calling the AS.

Example:

```java
mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "user-42");
                attrs.put("aud", List.of(
                    "https://api.test.local/orders"));
                attrs.put("tenant_id", "tenant-blue");
            })
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

This tests authorization/filter integration with an already created Authentication. It does not call the introspection endpoint. Name tests to reflect their exact scope, e.g., `allowsReadWhenPrincipalHasOrdersReadScope`, not a name that leads reviewers to think the AS was tested.

### 19.1. Using Mock Principals for Negative Authorization

Create principals with:

- Missing scope.
- Wrong audience.
- Wrong tenant.
- Wrong subject.
- Client principal instead of user principal.

If audience/tenant validation resides in a custom introspector, use separate unit tests for the validator and integration tests confirming the validator is wired into the filter chain. Mocking authentication directly can bypass a custom introspector.

### 19.2. Method Security

If controllers/services use @PreAuthorize, test method security at the slice/service layer:

- Valid scope is allowed.
- Missing scope is denied.
- Improperly formatted authority string is denied.
- Admin hierarchy applies only if declared by policy.
- Do not trust roles self-reported by clients in headers.

Do not let method security tests replace endpoint integration tests.

## 20. Testing Custom Introspectors Independently

If there is a wrapper checking issuer/audience/expiry, write unit tests for each validator:

```java
@Test
void rejectsWrongAudience() {
    OAuth2AuthenticatedPrincipal delegatePrincipal =
        principal(Map.of(
            "iss", "https://identity.test.local",
            "aud", List.of("https://api.test.local/payments"),
            "exp", Instant.parse("2026-12-05T11:00:00Z")));

    OpaqueTokenIntrospector delegate =
        token -> delegatePrincipal;

    OpaqueTokenIntrospector subject =
        new OrdersAudienceIntrospector(
            delegate,
            "https://identity.test.local",
            "https://api.test.local/orders",
            fixedClock);

    assertThatThrownBy(() -> subject.introspect("test-token"))
        .isInstanceOf(OAuth2AuthenticationException.class);
}
```

The `principal(...)` helper and `fixedClock` are omitted to focus on the assertion. Tests must use the same types/formats produced by the real introspection client; if the AS returns numeric epoch seconds but the test principal uses Instant, the test fixture can mask parser bugs.

### 20.1. Testing Field Types

For each field, test according to the contract:

| Field | Cases |
|---|---|
| `active` | boolean true/false, missing, null, string |
| `aud` | string, array, empty, missing, wrong type |
| `scope` | space-delimited string, empty, null, wrong type |
| `exp` | epoch seconds, boundary, expired, missing, malformed |
| `iss` | expected, wrong, missing |
| `sub` | expected type, missing, empty |
| `client_id` | expected client, unexpected client, missing |

Do not accept every type just to make the parser “flexible”. Support only representations permitted by the AS contract.

## 21. Rate, Load, and Concurrency Testing

Performance tests do not replace security tests, but help prove that the AS dependency has appropriate capacity.

### 21.1. Workload Model

Generate load with:

- Low/high token cardinality.
- High/low reuse ratio.
- Burst traffic.
- Multiple RS instances.
- Warm/cold cache.
- Normal AS latency and high tail latency.
- Cache invalidation during requests.
- Token expiration/revocation under load.

### 21.2. Metrics to Collect

- RS authentication requests/second.
- Introspection calls/second.
- Positive/negative cache hit ratio.
- Introspection p50/p95/p99 latency.
- AS 4xx/5xx/timeout rates.
- Cache eviction/memory usage.
- Revoke-to-denial latency.
- API 401/403/5xx rates.
- Retry amplification and concurrent in-flight calls.

### 21.3. Capacity Estimate

Illustrative example:

```text
Authenticated API requests:  10,000 requests/second
Positive cache hit ratio:        90%
Approx. introspection calls: 1,000 calls/second

This is a first-order estimate only.
Load-test actual token reuse, cache keys, concurrency and burst behavior.
```

Do not take a staging cache hit ratio as a production guarantee. Traffic shape, token cardinality, rollout cohorts, and invalidation events can shift QPS dramatically.

### 21.4. Do Not Turn Load Tests into Credential Leaks

The load generator must use only test credentials; do not log Authorization headers. Restrict access to test reports and delete test data upon completion per retention policy.

## 22. Integrating Security Tests into CI

A pipeline can run in layers:

```mermaid
flowchart TD
    A[Commit / Pull Request] --> B[Compile and static checks]
    B --> C[Unit security tests]
    C --> D[Spring slice tests]
    D --> E[AS stub integration tests]
    E --> F[Contract and negative tests]
    F --> G[Privacy / secret sentinel tests]
    G --> H[Build test report]
    H --> I{Required checks pass?}
    I -->|Yes| J[Allow merge]
    I -->|No| K[Block merge and report failures]
```

### 22.1. Mandatory CI Gates

- Inactive tokens must not authenticate.
- Wrong audience/issuer must be rejected.
- Insufficient scope must return deny.
- Cross-tenant access must be denied.
- AS timeout/5xx must not fail open.
- Token/secret sentinels must not appear in logs/traces.
- RS caller credentials must not be misused.
- Filter chain selects the right validator.

### 22.2. Flaky Tests Must Be Fixed, Not Retried to Mask Bugs

Flaky security tests are often caused by:

- Real-time clock and expiry boundaries.
- WireMock server lifecycle/races.
- Shared static caches across test cases.
- Global system properties/environment variables.
- Parallel tests sharing token aliases.
- Unawaited async invalidation.
- Fixed ports occupied by other processes.

Fix them with dynamic ports, injected Clock/ticker, isolated cache namespaces, per-test servers, and deterministic synchronization. Do not configure unlimited test retries to turn unstable failures into passes.

### 22.3. Separating Unit and Integration Tasks

If the build uses separate tasks:

```text
./gradlew test
./gradlew integrationTest
```

Task names depend on the build script. Do not assume every project has integrationTest; check existing project tasks when implementing. This lab does not require running a build here.

### 22.4. Storing Test Artifacts Safely

Test reports may contain requests/responses on failure. Configure:

- Redact Authorization, Cookie, client secret, and token body.
- Do not upload heap dumps or raw HTTP captures broadly.
- Restrict read access to CI artifacts.
- Appropriate retention.
- Do not put secrets in test names/parameterized display names.

## 23. Troubleshooting When Security Tests Fail

| Symptom | Common cause | How to verify |
|---|---|---|
| 401 despite active stub | Wrong endpoint, caller auth, malformed response, issuer/aud validator | Check stub requests, response parsing, reason code |
| 403 despite valid scope | Authority mapping or CSRF/method security | Assert Authentication authorities and filter order |
| AS stub receives no request | Header parse fail, wrong chain, cache hit | Assert selected chain, cache metrics, header |
| Stub receives multiple requests | Cache disabled, retry, concurrent miss | Verify retry count and cache key |
| Revoked token still 200 | Stale positive cache or invalidation race | Measure revoke-to-denial, inspect cache entry |
| Wrong audience still 200 | Custom audience validator not wired | Integration test through filter chain |
| AS timeout yet controller runs | Fail-open/fallback or permissive chain | Fault injection, assert controller invocation |
| Secret appears in report | HTTP logging/journal/assertion message | Sentinel scan, redact failure output |
| Expiry test passes intermittently | Real clock, boundary race | Inject fixed/mutable clock |
| Fails when run in parallel | Shared static server/cache/properties | Per-test resources and dynamic port |

### 23.1. Debugging by Boundary

When a test fails, walk through in order:

1. Did the request reach the right endpoint?
2. Which SecurityFilterChain was selected?
3. Was the Bearer token parsed?
4. Was the introspector invoked?
5. Did the AS stub receive the expected request/caller?
6. Did the response parse into a principal?
7. Did custom issuer/audience/expiry validation pass?
8. Were scope authorities correct?
9. Did tenant/object policy pass?
10. Did the controller have unexpected side effects?

Avoid changing expected test statuses before knowing which boundary rejected the request.

## 24. Lab Implementation Order

Proceed step by step so each layer can be verified:

### Step 1 — Document Security Requirements

Lock down issuer, audience, scopes, token TTL, revocation SLO, cache policy, timeouts, and failure behavior. If no SLO exists yet, clearly document lab assumptions.

### Step 2 — Create Token Aliases and Response Fixtures

Create active/inactive/expired/wrong-audience/wrong-scope/malformed cases. Use test-only identifiers.

### Step 3 — Stand Up the AS Stub

Start on a dynamic port, serve responses by token alias, and verify caller authentication. Reset mappings between tests.

### Step 4 — Run a Positive Integration Test

Send a Bearer header via MockMvc; assert introspection request, principal, and controller response.

### Step 5 — Add Negative Authentication Tests

Missing token, inactive, malformed, expired, wrong issuer, and wrong audience.

### Step 6 — Add Authorization Tests

Scope, audience, tenant, object ownership, and no side effects on denial.

### Step 7 — Add Filter-Chain Tests

JWT/opaque routes if present, chain order, fallback chain, and no cross-fallback.

### Step 8 — Add Cache/Revocation Tests

Inject clock/ticker, verify TTL, expiration cap, invalidation, and revoke-to-denial.

### Step 9 — Add Failure/Rotation Tests

Timeout, 401/403 caller, 429, 5xx, TLS/DNS, retry budget, circuit breaker, and secret rotation.

### Step 10 — Add Privacy/CI Gates

Sentinel scan logs/traces/reports, verify CI artifacts, and required checks.

### Step 11 — Review Coverage and Residual Risks

Verify each major threat has tests/evidence; record limitations that cannot be simulated with stubs.

## 25. Acceptance Criteria for the Hands-On Lab

The lab is considered complete when:

- Positive opaque tokens are accepted through the real filter chain.
- Inactive/expired/malformed tokens are rejected.
- Wrong issuer/audience is rejected.
- Missing scope returns deny.
- Cross-tenant/object access is denied.
- No side effects occur when authentication/authorization fails.
- The RS calls the right introspection endpoint and authenticates the right caller.
- AS caller 401/403 is distinguished from inactive user token.
- AS timeout/5xx/malformed response creates no principal on cache miss.
- There is no cross-fallback between JWT and opaque validators.
- Positive cache does not exceed token expiry or revocation policy.
- Revocation-to-denial is measured by deterministic tests.
- Cache keys do not cause cross-resource/cross-tenant reuse.
- Retries/circuit breakers are bounded.
- Secret rotation has overlap and retirement tests.
- Token/client secret sentinels do not appear in logs/traces/reports.
- Test fixtures contain no production data/credentials.
- Required CI checks run stably and reports are diagnosable.
- Owners and residual risks are documented.

## 26. Common Mistakes in the Lab

**Using only opaqueToken() and concluding introspection is tested.** The request postprocessor creates a fake authentication; it does not call the AS. Add HTTP integration tests.

**Testing only active tokens.** You need inactive, expiry, wrong issuer/audience, scope, tenant, and malformed responses.

**Trusting active:true as sufficient.** The RS still needs audience, scope, and application authorization.

**Using a real clock and sleep.** Tests will be flaky at expiry boundaries. Inject Clock/ticker.

**Stub AS returning active for every token.** Tests cannot distinguish aliases or detect token confusion. Match specific tokens.

**Not verifying caller credentials.** Tests may pass even if the RS is using wrong credentials or overly broad shared credentials.

**Treating AS HTTP 401 as an invalid user token.** This may be an RS caller authentication failure; separate reason codes.

**Allowing fallback on introspection timeout.** This can create a downgrade/fail-open. Tests must assert the controller does not run.

**Not testing cache and revocation.** Revoked tokens may continue to be accepted in the positive cache.

**Asserting only HTTP status.** You must assert validator, controller invocation, side effects, and outbound requests.

**Logging tokens into test logs.** Opaque tokens cannot be decoded, yet remain bearer credentials.

**Using production credentials for test realism.** Create separate test issuers, clients, token stores, and keys.

## 27. Lab Extensions

Once the foundational test suite passes, you can extend it:

### 27.1. DPoP or mTLS-Bound Tokens

Test that tokens are accepted only with valid proof/certificate; replay proof, wrong key thumbprint, and missing binding are rejected. Keep test keys/certificates separate.

### 27.2. Multi-Issuer

Test issuer namespaces, endpoint allowlists, audience mappings, and separate cache keys. Tokens from issuer A must not be validated against issuer B's policy.

### 27.3. Multi-Region

Simulate revocation event delays, region partitions, stale replicas, and failover. Measure worst-case revoke-to-denial against the SLO.

### 27.4. Refresh Token Lifecycle

Test rotation, reuse detection, concurrent refresh, revoked families, and client binding. Do not check only that a new access token is issued.

### 27.5. Fuzzing/Parser Robustness

Fuzz malformed introspection JSON, large claims, unexpected arrays, nulls, unicode, duplicate fields, and oversized responses. Bound body size/time so the parser cannot cause DoS.

### 27.6. Property-Based Authorization Tests

Generate combinations of issuer/audience/scope/tenant/subject and verify the invariant: only tokens with complete trusted context can access the right resource/object. Seeds must be fixed when reproducing failures.

## 28. Conclusion

**Opaque token security testing must traverse the exact boundaries production uses to make access decisions.** Unit tests verify mappers and policies; slice tests verify filter chains and authorization; integration tests send real Bearer tokens to the RS and call an AS stub; contract tests verify requests/responses; fault tests prove AS outages do not lead to fail-open; privacy tests ensure credentials do not leak.

A good test suite does not stop at active:true. It verifies issuer, audience, expiration, scope, tenant, object ownership, caller authentication, cache freshness, and revocation. It distinguishes HTTP 200 with active:false from HTTP 401/403/429/5xx or timeouts from the AS; while checking for no principal or side effects when no trustworthy verdict exists. Positive caching must be bounded by token expiry and the revocation SLO, and failure policy must have clear timeouts/retries/circuit breakers.

When bringing tests into CI, use test-only credentials, dynamic endpoints, controllable clocks, isolated caches, and sentinel redaction. Assert both HTTP results and introspection calls, selected validators, controller invocations, and side effects. **Acceptance criteria based on measurable security properties** help teams catch regressions before production and provide evidence for token security decisions.

## 29. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): token endpoint and OAuth client behavior.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer header, invalid token, and insufficient scope.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response and caller authorization.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience restriction.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth threat mitigations.
- [Spring Security 6.5 — OAuth 2.0 Resource Server: Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector and resource server behavior.
- [Spring Security 6.5 — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/oauth2.html): MockMvc OAuth2 test support.
- [Spring Security 6.5 — Testing Bearer Authentication](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/oauth2.html): opaque-token request postprocessor.
- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/): HTTP stub request matching and response behavior.
- [WireMock — Verification](https://wiremock.org/docs/verifying/): verifying outbound introspection calls.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): test lifecycle, parameterized tests, and extensions.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): security testing methodology.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data redaction and log protection.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): test/prod secret separation, rotation, and access.
