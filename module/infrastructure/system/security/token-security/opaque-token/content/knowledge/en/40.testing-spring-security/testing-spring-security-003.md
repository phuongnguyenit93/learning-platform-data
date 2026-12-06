# Mock Introspection Server

## 1. Problem: testing opaque tokens without a production Authorization Server

In OAuth 2.0, an **opaque access token** is a string that a Resource Server (RS) must not parse on its own to infer subject, scope, audience, or expiration. The RS typically sends the token to the **token introspection endpoint** of the Authorization Server (AS) per **RFC 7662**. Spring Security provides `OpaqueTokenIntrospector` to obtain a principal from metadata verified by the AS.

A request:

~~~text
GET /api/orders/101
Authorization: Bearer ot_T1

RS -> AS POST /oauth2/introspect
       token=ot_T1, RS caller credentials
AS -> RS HTTP 200 {"active":true,"scope":"orders.read",...}
RS -> Spring Authentication -> authorization -> controller
~~~

Testing problem: how to prove the RS **sends the right token and caller credentials**, handles AS responses properly, grants the right `SCOPE_*` authorities, and rejects invalid tokens **without sending test tokens to the real AS**?

A **mock introspection server** is an HTTP server simulating the AS endpoint itself. We point the Spring Boot test to localhost, send API requests through the real security filter chain, and verify that the mock AS received the exact HTTP request from the RS.

Core point: **mock the AS rather than disabling authentication**.

### 1.1. Lesson context

The **Mock introspection server** lesson belongs to the **Testing Spring Security** chapter in the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module examines OAuth opaque tokens vs JWT, introspection, scope, audience, expiration, revocation, caching, and fault tolerance. This lesson dives into **designing an HTTP mock AS and Spring Security integration tests** to verify those behaviors.

### 1.2. Learning outcomes

1. Distinguish between `@WithMockUser`, a fake `OpaqueTokenIntrospector` bean, a mock HTTP AS, and a real AS.
2. Simulate RFC 7662 POST `application/x-www-form-urlencoded` and RS caller authentication.
3. Use WireMock or MockWebServer on a dynamic port, injecting the URI via `@DynamicPropertySource`.
4. Test `active:true/false`, scope, issuer, audience, expiry, revocation, and AS errors.
5. Check HTTP 401/403, dependency errors, and business side effects via `MockMvc`.
6. Test caching/concurrency/retry without confusing a cache hit with an HTTP mock response.
7. Explain mock AS limitations, adding contract tests against staging AS when needed.

## 2. Architecture: replace the AS endpoint, keep the security chain intact

~~~mermaid
sequenceDiagram
    autonumber
    participant T as JUnit Test
    participant RS as Spring Security Filter Chain
    participant I as OpaqueTokenIntrospector
    participant AS as Mock AS HTTP
    participant D as Domain Service
    T->>AS: Stub token=T_read response
    T->>RS: GET /api/orders/101 Bearer T_read
    RS->>I: introspect(T_read)
    I->>AS: POST form token=T_read + RS credentials
    AS-->>I: 200 active=true, scope=orders.read
    I-->>RS: OAuth2AuthenticatedPrincipal
    RS->>D: Authorized order read
    D-->>RS: Order response
    RS-->>T: HTTP 200
    T->>AS: Verify POST path, form and Basic credentials
~~~

A proper HTTP mock **does not replace**:

- `BearerTokenAuthenticationFilter`, `OpaqueTokenAuthenticationProvider`.
- `SecurityFilterChain` and `AuthorizationFilter`.
- Custom issuer/audience/expiry/tenant validators if production has them.
- `@PreAuthorize`, business ACL, DB tenant ownership.
- Authentication/authorization error handlers.
- Sender-constrained proof DPoP/mTLS if used by the system.

If a test pre-inserts `Authentication` via `@WithMockUser`, the RS may **never call the mock AS**. That suits simple authorization unit tests yet **does not test RFC 7662 integration**.

### 2.1. Comparing test levels

| Level | What is mocked | Proves | Does not prove |
| --- | --- | --- | --- |
| `@WithMockUser` | SecurityContext | Rules in controller/service | Bearer header, token introspection |
| `spring-security-test`'s `opaqueToken()` | Authenticated principal for request | Scope/claims-based route permissions | AS HTTP protocol |
| Test bean `OpaqueTokenIntrospector` | Java interface | RS filter and principal mapping from fake | Form POST, credentials, AS status |
| **WireMock/MockWebServer** | AS HTTP endpoint | RS→AS request + response + filter chain | Production AS policies |
| Test/staging AS | Real AS with test credentials | Vendor/grant/registration integration | Production state consistency/SLO |
| Production synthetic probes | Approved flows | Availability across regions/callers | Full security case coverage |

These levels **complement each other**, rather than replacing one another.

### 2.2. Limitations of a mock AS

A mock can intentionally return metadata that the real AS never issues. For instance, the real AS uses mTLS, supports only caller-scoped introspection, omits `aud`, or restricts `tenant_id`. Therefore the **AS–RS contract** must be documented and verified additionally in a test AS environment. A mock AS helps **reproduce** errors and scenarios quickly, without confirming vendor behavior outside it.

## 3. RFC 7662: simulating the protocol accurately

### 3.1. HTTP introspection request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: 127.0.0.1:dynamic-port
Authorization: Basic <test-only-rs-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=ot_synthetic_read&token_type_hint=access_token
~~~

- `token` is the primary parameter to check; **do not use real access tokens**.
- `token_type_hint` is optional; do not force tests to require it if the client does not send it.
- The RS caller usually uses Basic, mTLS, or a method approved by the AS.
- Loopback HTTP for mocks is test-only. Production AS requires HTTPS and full TLS validation.
- `client_id` in the introspection response is the **OAuth client issued the token**, distinct from the client ID the RS uses to authenticate to the AS.

### 3.2. Response active=true

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read orders.write",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

`active` is a required field in an RFC 7662 successful response; `iss/aud/exp/scope/sub` are optional per RFC yet may be mandatory per the AS–RS contract. The RS still must check audience, expiration, scope, and appropriate ACLs. A fixed `exp` timestamp is illustrative only; actual tests should emit `Instant.now().plusSeconds(300).getEpochSecond()` or use an injected `Clock`.

### 3.3. Response active=false

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

The RS **issues no Authentication**. Do not require the mock to return subject/scopes when inactive. `active:false` can represent unknown/revoked/expired/caller not permitted to view the token, without necessarily revealing the exact reason.

### 3.4. AS errors differ from negative results

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"

{"error":"invalid_client"}
~~~

HTTP 401 from the AS can come from a **wrong RS caller secret**, not meaning the user Bearer token is invalid. Separately test 400/403/429/5xx/timeout/TLS/schema faults and fail-closed. Do not parse unsuccessful HTTP responses as active.

### 3.5. Strict claim schema

| Claim | Valid data per contract | Note |
| --- | --- | --- |
| `active` | JSON Boolean | Do not accept `"true"` String |
| `scope` | Space-delimited String | Do not auto-grant permissions for unknown scopes |
| `iss` | Trusted issuer | Do not take from request header |
| `aud` | String/Array<String> | Exact audience membership |
| `exp`/`nbf` | NumericDate seconds | Seconds, not milliseconds |
| `sub` | Verified subject | Namespaced by issuer |
| `tenant_id` | Custom claim if AS supports | Not part of RFC 7662 by default |
| `cnf` | Sender binding per profile | Must verify proof/certificate on every request |

**A test asserting only HTTP 200 from the AS is insufficient**; must verify parser, principal, authorities, and application authorization.

## 4. Choosing an HTTP mock: WireMock vs MockWebServer

### 4.1. WireMock suits multiple token mappings

WireMock can:
 
- Match `POST /oauth2/introspect`, request headers, and form body.
- Match Basic credentials of the introspection caller.
- Return JSON by token, status, or configured scenario.
- Inject delays, connection faults, and 429/500.
- Record a request journal to verify **whether AS was called and how many times**.
- Use dynamic ports, running inside JVM tests without internet connectivity.

Example API/import groups belong to WireMock 3.x; pin a real approved 3.x release rather than accidentally depending on a version transitively.

### 4.2. OkHttp MockWebServer suits request sequencing

MockWebServer helps enqueue responses and inspect `RecordedRequest`. Suitable when verifying exact order:
 
~~~text
request #1: active=true
request #2: active=false
request #3: HTTP 503
~~~

Drawback: when tests run in parallel or the RS caches, request order is unstable if sharing a queue. Server must be reset/isolated and avoid assuming “one API request calls AS once” when caching is enabled.

### 4.3. Do not confuse HTTP mocks with JWT test helpers

`spring-security-test` has request post-processors like `jwt()` or `opaqueToken()` to simulate principals and authorities. They are useful for controller authorization yet **send no HTTP introspection**. This lesson uses real `Authorization: Bearer ...` headers and a mock HTTP server.

## 5. Configuring Spring Boot so the RS calls the mock AS

### 5.1. Illustrative dependencies

A Spring Boot Servlet application needs:
 
~~~text
implementation: spring-boot-starter-web
implementation: spring-boot-starter-security
implementation: spring-boot-starter-oauth2-resource-server
testImplementation: spring-boot-starter-test
testImplementation: spring-security-test
testImplementation: org.wiremock:wiremock-standalone (pinned version)
~~~

Gradle Kotlin DSL example:
 
~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.wiremock:wiremock-standalone:3.x.y")
}
~~~

`3.x.y` is a placeholder **that cannot run verbatim**; choose a release tested by the project. Actual installation also depends on Spring Boot/BOM and JDK. This STEP 4 **does not modify build files or run Gradle**.

### 5.2. Production properties

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

This is an example configuration; secrets must come from a secret manager/environment, never committed. Tests will **override** properties in the test context, not disable Spring Security.

### 5.3. Spring SecurityFilterChain actually having Bearer flow

~~~java
@Configuration
@EnableMethodSecurity
class OrdersSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            // Only suitable for an API with no browser-cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(o ->
                o.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

Requires imports matching the Spring Security version and a fallback chain for other routes. CSRF may still be mandatory if the server uses browser cookies. This sample **only illustrates route scopes**, without validating issuer, audience, or tenant automatically; applications need dedicated decorators/policies per the AS–RS contract.

### 5.4. @DynamicPropertySource with WireMockServer dynamic port

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersOpaqueIntrospectionIT {

    private static final WireMockServer AS =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        AS.start(); // before Spring test context reads dynamic properties
    }

    @DynamicPropertySource
    static void tokenProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/oauth2/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "test-rs-client");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-rs-secret");
    }

    @Autowired
    MockMvc mvc;

    @BeforeEach
    void resetMappings() {
        AS.resetAll(); // isolate request journal and stubs
    }

    @AfterAll
    static void stopAS() {
        AS.stop();
    }
}
~~~

Class skeleton example; requires Spring Boot test, JUnit 5, and WireMock imports:
 
~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
~~~

**Important:**

- `AS.start()` must happen **before** Spring reads the URI property. Starting the server only in `@BeforeEach` may be too late for bean creation.
- Dynamic ports avoid port collisions when CI runs multiple JVMs.
- `AS.resetAll()` clears stubs and request journal before each case; do not reset during an in-flight request.
- `@SpringBootTest` needs a real application context having `/api/orders/{id}`, security chain, and test data.
- If the Spring test context is cached **across multiple test classes**, class A's static server might stop while context B still reuses the URI. Use a shared extension/lifecycle/context-isolation strategy when multiple classes need one mock AS.
- Only use loopback HTTP for tests; never disable TLS/hostname verification in production.

### 5.5. When the app already declares a custom introspector bean

If the application provides its own `OpaqueTokenIntrospector` bean, the Spring Boot auto-config property `introspection-uri` **does not necessarily change the endpoint the bean uses**. The bean may hardcode a URI or be built from custom properties. In that case tests must configure the custom bean's URL properly and verify WireMock actually receives calls.

An API HTTP 200 test while `AS.getAllServeEvents().isEmpty()` is suspicious: there may be a cache hit, a fake principal, or a bypassed filter chain.

### 5.6. Prevent requests to the production AS

Make tests fail closed if:
 
- Dynamic mock URL cannot be obtained;
- Test config accidentally uses the production AS URI;
- Mock AS has not started;
- Custom introspector ignores the config override.

Do not use production client secrets or real access tokens in fixtures; CI egress policies may block calling the production AS.

## 6. Stubbing an active token and running HTTP tests

### 6.1. An active response with dynamic exp

Java helper inside test class:

~~~java
private static String activeResponse(String subject, String scope) {
    long exp = Instant.now().plusSeconds(300).getEpochSecond();
    return """
        {
          "active": true,
          "sub": "%s",
          "client_id": "test-shop-web",
          "scope": "%s",
          "aud": ["https://api.example.com/orders"],
          "iss": "https://auth.example.com",
          "exp": %d
        }
        """.formatted(subject, scope, exp);
}
~~~

Use fixed values set by **test code**, never insert raw user input into a JSON text block. When complex dynamic payloads are needed, a JSON serializer prevents escaping errors.

### 6.2. Stub AS to accept only the exact token and Basic caller

~~~java
private void stubActive(String token, String scope) {
    AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
        .withBasicAuth("test-rs-client", "test-only-rs-secret")
        .withHeader("Content-Type",
            containing("application/x-www-form-urlencoded"))
        .withRequestBody(containing("token=" + token))
        .willReturn(okJson(activeResponse("user-42", scope))));
}
~~~

This is an educational helper. `containing("token=" + token)` easily matches substrings if token names overlap; more sensitive tests should use **exact form value matching**/parse the form body and compare the decoded value, avoiding accepting `token=T1evil` while testing `T1`.

### 6.3. Test GET succeeds with read scope

~~~java
@Test
void validReadTokenCanReadOrder() throws Exception {
    stubActive("ot_read", "orders.read");

    mvc.perform(get("/api/orders/101")
            .header("Authorization", "Bearer ot_read"))
        .andExpect(status().isOk());

    AS.verify(1, postRequestedFor(
        urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=ot_read")));
}
~~~

For 200 to succeed properly, the test app must seed order 101 and ACL for the corresponding subject. If a business endpoint returns 404 due to missing data, tests can check a dedicated synthetic protected endpoint instead of real data.

### 6.4. Proving caller credentials are actually sent

Stubbing `withBasicAuth("test-rs-client", "...")` and receiving HTTP 200 already checks credentials indirectly (another stub could interfere; hence reset mappings). Exact verification is possible:
 
~~~java
AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
    .withBasicAuth("test-rs-client", "test-only-rs-secret")
    .withHeader("Content-Type",
        containing("application/x-www-form-urlencoded")));
~~~

Do not log entire `Authorization: Basic ...` or `token=...` from the request journal to console/CI. They are **test credentials** yet logger practices must mirror production: redaction and access controls.

### 6.5. Test read scope insufficient for write

~~~java
@Test
void readTokenCannotCreateOrder() throws Exception {
    stubActive("ot_readonly", "orders.read");

    mvc.perform(post("/api/orders")
            .header("Authorization", "Bearer ot_readonly")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"S1\",\"quantity\":1}"))
        .andExpect(status().isForbidden());

    AS.verify(1, postRequestedFor(
        urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=ot_readonly")));
}
~~~

Need an additional assertion of **no order created or event queued**. An HTTP 403 can still happen after a side effect if authorization is misplaced. If the app uses CSRF/other cookie auth, ensure the test does not get masked by a fake CSRF 403 hiding the scope check.

### 6.6. Testing scope conversion to GrantedAuthority

Spring Security resource server typically maps scope to `SCOPE_orders.read`. For a custom converter, a test can call an endpoint reflecting principal/authorities **in test environments only** or spy on business policy, without creating public debug endpoints exposing claims. With controller:
 
~~~java
@PreAuthorize("hasAuthority('SCOPE_orders.write')")
public void createOrder(...) {
    // Domain service enforces owner/tenant/business policy too.
}
~~~

Asserting 403 on write and 200 on read alone is insufficient to verify every mapper, yet serves as end-to-end evidence that authorities are applied.

## 7. Request matching pitfalls that cause tests to pass falsely

### 7.1. Do not use a catch-all active stub

A dangerous stub:
 
~~~java
AS.stubFor(post(urlPathMatching(".*"))
    .willReturn(okJson("{\"active\":true}")));
~~~

It lets the RS call the wrong URL/credentials/method while the test still sees active; and it also lacks aud/iss/exp needed for the AS–RS contract.

### 7.2. Stub by token and authentication

Should verify:
 
~~~text
POST /oauth2/introspect
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <matching test caller>
form token exact: ot_read
optional token_type_hint: access_token
~~~

If the client sends `token=ot_read&x=...`, the parser/form matcher must verify the exact decoded token, not just a substring. With Unicode, percent-encoded special chars, and `+` signs, use proper form decoding instead of naive string splitting.

### 7.3. Do not confuse the client's Bearer token with the RS's Basic credential

Two headers on **two different connections**:

~~~http
GET /api/orders/101 HTTP/1.1
Authorization: Bearer ot_read
~~~

~~~http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <test-rs-client-credential>
Content-Type: application/x-www-form-urlencoded

token=ot_read
~~~

Some tests only verify the API `Authorization`, without verifying backchannel; thus bugs where the RS uses the wrong client registration go undetected.

### 7.4. Verify call count according to cache policy

If caching is **off**, one API request can produce one AS call. If caching is **on**, the sequence:
 
~~~text
request #1 ot_read -> AS POST -> positive cache
request #2 ot_read -> cache HIT -> no AS POST
request #3 ot_other -> AS POST
~~~

Tests must assert QPS/number of calls against the **configured policy**, not assuming always 1 AS call/request. With retries, one request can trigger multiple AS calls; tests need to distinguish expected retry policy from a stampede bug.

## 8. Testing inactive, unknown, and missing tokens

### 8.1. AS HTTP 200 active=false

~~~java
@Test
void inactiveTokenMustBeRejected() throws Exception {
    AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
        .withBasicAuth("test-rs-client", "test-only-rs-secret")
        .withRequestBody(containing("token=ot_revoked"))
        .willReturn(okJson("{\"active\":false}")));

    mvc.perform(get("/api/orders/101")
            .header("Authorization", "Bearer ot_revoked"))
        .andExpect(status().isUnauthorized());

    AS.verify(1, postRequestedFor(
        urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=ot_revoked")));
}
~~~

**Do not test with AS HTTP 401 to simulate a revoked token**: RFC 7662 uses HTTP 200 `active:false` as the negative result. HTTP 401 from the AS typically relates to RS caller credentials.

### 8.2. Unknown token

Mock unknown tokens with `{"active":false}` so no reason (expired/revoked/nonexistent) is leaked. Do not let an unmatched stub default to returning `active:true`; with WireMock, unmatched requests typically return 404 and must be classified properly by tests as an **AS integration fault**, not turned into an active token.

### 8.3. Missing Bearer header

~~~java
@Test
void protectedEndpointRequiresBearer() throws Exception {
    mvc.perform(get("/api/orders/101"))
        .andExpect(status().isUnauthorized());

    AS.verify(0, postRequestedFor(
        urlEqualTo("/oauth2/introspect")));
}
~~~

Without Bearer, the RS does not need to call the AS. If GET returns 200, inspect `securityMatcher`, `permitAll`, fallback `SecurityFilterChain`, and test principal setup.

### 8.4. Malformed Bearer header

~~~http
Authorization: Bearer
~~~

or:

~~~http
Authorization: Bearer ot_T1, ot_T2
~~~

Spring's bearer resolver may return 400/401 depending on request/protocol; what must be asserted is **no principal created** and no acceptance of concatenated, split, or improperly encoded tokens.

### 8.5. Do not assert status alone

For denied POSTs, verify no new rows, payment/queue events, or signed URLs. An HTTP 401 after the controller already mutated data is still a test failure.

## 9. Testing scope and GrantedAuthority

Spring opaque resource server usually maps `scope="orders.read orders.write"` into `SCOPE_orders.read` and `SCOPE_orders.write`, so `AuthorizationFilter` enforces per action.

| Introspection response | API route | Expectation |
| --- | --- | --- |
| `active:true, scope=orders.read` | GET order with valid ACL | May be 200 |
| `active:true, scope=orders.read` | POST order | 403 |
| `active:true, scope=orders.write` | POST order with valid ACL | May be 201 |
| `active:true, scope=orders.write` | GET requiring `orders.read` | 403 |
| `active:true, scope=payments.read` | GET Orders | 403 |
| `active:true, scope=""` | Protected GET | 403 |
| `active:true, scope=orders.readonly` | GET requiring `orders.read` | 403 exact match |
| `active:false, scope=orders.write` | POST Orders | 401, not 403 |

### 9.1. Example: read scope insufficient for write

~~~java
@Test
void readOnlyTokenCannotCreateOrder() throws Exception {
    stubActive("ot_readonly", "orders.read");

    mvc.perform(post("/api/orders")
            .header("Authorization", "Bearer ot_readonly")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"S1\",\"quantity\":1}"))
        .andExpect(status().isForbidden());

    AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=ot_readonly")));
}
~~~

Remember to assert **no DB/queue mutation**. If the endpoint uses CSRF/cookies, HTTP 403 might come from CSRF rather than missing scope; design positive/negative controls to prove the reason.

### 9.2. Do not auto-map role claims into global admin

~~~json
{
  "active": true,
  "scope": "orders.read",
  "roles": ["BILLING_ADMIN"],
  "tenant_id": "tenant-a"
}
~~~

`roles`/`tenant_id` are custom fields, not OAuth scopes. Do not map `BILLING_ADMIN` into system-wide `ROLE_ADMIN` merely because a mock JSON contains it. If a custom converter is needed, verify the AS–RS contract and tenant-scoped role mapping.

### 9.3. Scope array is not valid by default

Per RFC 7662, `scope` is usually a String of space-separated scopes, not a JSON array. If an AS profile uses an array, test the converter in a controlled manner; do not call String conversion on arbitrary JSON values to grant permissions.

## 10. Testing issuer and audience: active=true is not enough

### 10.1. Token intended for Payments sent to Orders

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/payments"],
  "scope": "orders.read",
  "sub": "user-42"
}
~~~

Orders must reject by **expected audience** even though AS returns `active:true`. Spring Security does not automatically enforce every system-specific issuer/audience policy when using opaque tokens, so a validator and real test wiring are required.

### 10.2. Java decorator checking exact audience

~~~java
final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;
    private final String expectedIssuer;
    private final Clock clock;

    AudienceCheckingIntrospector(OpaqueTokenIntrospector delegate,
                                String expectedAudience,
                                String expectedIssuer,
                                Clock clock) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
        this.expectedIssuer = expectedIssuer;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
        Object iss = p.getAttribute("iss");
        Object aud = p.getAttribute("aud");
        Object exp = p.getAttribute("exp");

        boolean issuerValid = expectedIssuer.equals(iss);
        boolean audienceValid;
        if (aud instanceof String s) {
            audienceValid = expectedAudience.equals(s);
        } else if (aud instanceof Collection<?> values) {
            audienceValid = !values.isEmpty()
                && values.stream().allMatch(String.class::isInstance)
                && values.contains(expectedAudience);
        } else {
            audienceValid = false;
        }

        Instant expiresAt;
        if (exp instanceof Instant i) {
            expiresAt = i;
        } else if (exp instanceof Number n) {
            expiresAt = Instant.ofEpochSecond(n.longValue());
        } else {
            expiresAt = null;
        }

        if (!issuerValid || !audienceValid ||
                expiresAt == null || !clock.instant().isBefore(expiresAt)) {
            throw new BadOpaqueTokenException(
                "Token not valid for this resource");
        }
        return p;
    }
}
~~~

**Note:** This policy makes `iss/aud/exp` mandatory, even though RFC 7662 allows them to be optional. Needs imports, consistent Spring principal attribute normalization, safe numeric overflow handling, and `nbf` validation if the profile requires it. Do not coerce `aud=123` or `exp="tomorrow"` into valid values.

### 10.3. Testing bean wiring with HTTP mock

A unit test calling `new AudienceCheckingIntrospector(fakeDelegate...)` only proves the wrapper logic. An integration test through `MockMvc` and HTTP mock must prove **this exact bean** is used by `SecurityFilterChain`, not another mock bean or Boot default directly.

### 10.4. aud/iss matrix

| AS metadata | Orders expected |
| --- | --- |
| `aud="https://api.example.com/orders"` | Accept if other rules pass |
| `aud=["https://api.example.com/orders"]` | Accept |
| `aud=["Orders","Payments"]` | Accept only when exact registered identifiers/policy match |
| `aud=["https://api.example.com/payments"]` | Reject |
| `aud="https://api.example.com/orders-admin"` | Reject prefix collision |
| `aud="*"` | Reject unapproved wildcard |
| Missing `aud` | Reject per explicit-aud contract |
| `aud=42` | Reject malformed |
| `iss="https://auth.example.com.evil"` | Reject |
| `iss=staging AS` | Production rejects |
| Correct aud + expired `exp` | Reject |

Do not use the HTTP request URI (especially client-controlled `Host/X-Forwarded-Host`) as the expected audience. Read it from trusted RS config.

## 11. Testing expiration, nbf, and clock

### 11.1. Do not hardcode old expiries

Positive tests should use `Instant.now().plusSeconds(300).getEpochSecond()` or an injected fixed Clock to avoid flaky tests. Negative tests use a consistent clock.

| Time metadata | Expected |
| --- | --- |
| `exp > now` | Continue if other policies pass |
| `exp == now` | Expired |
| `exp < now` | Expired |
| `nbf > now` | Not yet active |
| `nbf <= now` | Continue |
| `exp` missing when contract requires | Deny |
| `exp="tomorrow"` or object | Schema reject |
| `exp` milliseconds instead of seconds | Do not create unreasonably long TTL |
| `nbf > exp` | Invalid temporal policy |

### 11.2. Hard cache TTL must not exceed exp

RFC 7662 states that when a response has `exp`, it must not be cached past that time. Example:
 
~~~text
t0: AS confirms active=true, exp=t0+8s
max positive TTL=15s
clock margin=2s
hard TTL=6s
t0+5s: cache HIT may be valid
t0+7s: must revalidate or deny if AS unavailable
~~~

Do not extend the cache via a sliding TTL. With `Clock.fixed`, ensure the test clock across converter/decorator/cache is consistent; a fake clock in one place and wall clock in another causes confusing failures.

### 11.3. Test sender binding after cache hit

Tokens with `cnf.jkt` (DPoP) or `cnf.x5t#S256` (mTLS) may require a proof/certificate on **every** request. The mock AS returning `active:true` does not prove sender possession; neither does a cache hit replace proof verification.

## 12. Mock AS 400/401/403/429/5xx and checking errors at the right layer

When the RS calls the AS, the HTTP status **does not equate to** the HTTP status the RS must return to the client. An HTTP `401` from the AS usually means **RS introspection caller** credentials are wrong; the user's token may still be active.

### 12.1. AS 401 due to wrong RS caller secret

~~~java
@Test
void invalidRsCredentialMustNeverAuthenticate() throws Exception {
    AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
        .willReturn(aResponse().withStatus(401)
            .withHeader("WWW-Authenticate",
                "Basic realm=\"introspection\"")));

    mvc.perform(get("/api/orders/101")
            .header("Authorization", "Bearer ot_valid"))
        .andExpect(status().is5xxServerError());
}
~~~

**Condition:** The 5xx assertion only holds if the RS has implemented **custom dependency-error mapping**. Depending on Spring Security version and introspector implementation, the error may be converted into `AuthenticationException` and return 401 by default. Do not claim WireMock 401 automatically makes Spring return 503; test and configure `AuthenticationEntryPoint`/failure handling per contract.

### 12.2. AS 403 caller forbidden

AS accepts caller identity yet does not allow introspecting the resource/caller context. This is **upstream RS→AS authorization**, not automatically insufficient user scope. Fail closed, alert registration/policy. AS may choose `active:false` instead of HTTP 403 to avoid leaking metadata; mocks must reflect the real contract.

### 12.3. AS 400/404 integration errors

AS 400 can come from missing form `token`, wrong content type/encoding; AS 404 is usually wrong endpoint/path. Do not retry the same malformed request repeatedly. Tests must detect the RS does not silently fall back to another endpoint or skip authentication.

### 12.4. AS 429 rate limited

~~~java
AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse()
        .withStatus(429)
        .withHeader("Retry-After", "2")));
~~~

AS is overloaded/rate-limited. Retries, if configured, must follow a **bounded retry budget**, jitter, and remaining request deadline. `Retry-After=2` does not mean an API with a 200 ms SLA should wait 2 seconds. Do not assign `active:false` for 429, and do not grant access on transient errors.

### 12.5. AS 5xx

~~~java
AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse().withStatus(503)));
~~~

No new verified token decision. On cache miss, fail closed. If positive cache remains within hard TTL, it may permit per approved policy, yet **never use an expired stale principal**.

### 12.6. AS 200 yet malformed body schema

~~~json
{"active":"true"}
~~~

~~~json
{"active":null}
~~~

~~~json
{"error":"temporarily_unavailable"}
~~~

An HTTP 200 does not prove an active token. Requires a valid Boolean `active`. If the converter library is permissive depending on version, add strict validation and tests so permissions are not accidentally granted upon schema drift.

### 12.7. Suggested mapping matrix

| Upstream AS result | Internal classification | Desired external API typically |
| --- | --- | --- |
| 200 `active:false` | Verified inactive | 401 `invalid_token` |
| 200 active=true, aud/exp/iss invalid | Token policy invalid | 401 `invalid_token` |
| Valid token yet missing scope | Authorization deny | 403 `insufficient_scope` |
| 401 RS caller authentication | AS caller credential error | 503/5xx dependency error per contract |
| 403 RS caller permission | AS authorization/config error | 503/5xx |
| 429 upstream rate limit | AS throttled | 503 or 429 per API contract |
| 5xx, timeout, TLS | Verification unavailable | 503/504 depending on contract |
| 200 malformed JSON | Protocol/schema fault | Fail closed, usually 5xx |

RFC 6750 describes Bearer challenges 401/403; RFC 7662 describes introspection. **Do not blindly copy upstream AS HTTP 401 into user-token 401.**

## 13. Delay, network faults, and timeouts

### 13.1. Fixed delay with WireMock

~~~java
AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(okJson("{\"active\":true}")
        .withFixedDelay(2500)));
~~~

If the RS read timeout is set to 500 ms, the test must observe the request being rejected per contract, and the business handler **must not** execute upon timeout. If a slow response arrives past the deadline, it must not mutate orders or emit late messages via callbacks.

**Note:** Default Spring Boot and custom introspectors may use different HTTP clients; merely adding a custom `app.introspection.timeout` property does not make a timeout take effect. Actual HTTP client configuration must be verified.

### 13.2. Connection reset

With the matching WireMock API:
 
~~~java
AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse()
        .withFault(Fault.CONNECTION_RESET_BY_PEER)));
~~~

When the mock closes the connection, the HTTP client must treat the token state as unknown. Do not parse a partial body and allow access. Test timeouts, resets, truncation, redirects to unknown origins, and HTML content-types.

### 13.3. Loopback test TLS differs from production TLS

Localhost HTTP WireMock helps test the AS protocol yet **does not verify TLS truststore/hostname verification**. To test TLS, configure mock HTTPS + test certificates and verify the RS rejects untrusted certificates, hostname mismatches, or wrong mTLS client certs. Do not alter the production client to `trustAllCertificates=true` just to make mock HTTPS pass.

### 13.4. AS fails then recovers

Simulate:
 
~~~text
request 1: AS 503
request 2: AS 200 active=true
~~~

This is a resilience test, not proof that a token was newly issued after an outage. With bounded retries, assert attempts ≤ policy and within deadline. With a no-retry policy, the first request fails closed, while the next request can succeed once the AS recovers.

### 13.5. Do not catch all exceptions and throw BadOpaqueTokenException

Wrong:

~~~java
try {
    return remote.introspect(token);
} catch (Exception failure) {
    throw new BadOpaqueTokenException("Token revoked");
}
~~~

This turns AS credential 401, timeouts, and 503 into user token errors, causing a refresh/login storm. Must separate **VerifiedActive / VerifiedInactive / VerificationUnavailable**, preserve the error class from the HTTP boundary, and map via Spring AuthenticationEntryPoint/handler per version.

## 14. Introspection cache: how a mock AS verifies cache policy

An RS can cache active responses to reduce AS load, yet caching also makes HTTP request count lower than API request count.

### 14.1. Three cache states

~~~text
t0:  AS confirms T1 active, RS caches verified principal.
t1:  AS becomes unavailable.
t2:  Request with T1, entry still within hard TTL:
     may authenticate if approved policy allows.
t3:  Request with unseen T2:
     cache miss; AS unavailable; fail closed.
t4:  T1 entry passes hard TTL:
     cannot reuse even though AS remains down.
~~~

**Do not use token T1's cache HIT to infer token T2 is active.**

### 14.2. Cache key needs trusted context attached

~~~text
cache key = (
  trusted issuer,
  authenticated RS caller identity,
  expected resource audience,
  tenant/policy partition if relevant,
  policy generation/version,
  HMAC_SHA256(cacheFingerprintKey, rawToken)
)
~~~

Raw tokens should not appear in Redis keys, logs, or metric labels. With caller-specific AS introspection, Orders and Payments must not share a “`T1→active`” decision without verifying the exact caller/audience context.

### 14.3. Hard TTL per exp and revocation SLO

RFC 7662 notes that if a response includes `exp`, the RS **must not cache past that point**. Effective duration:
 
\[
TTL=\max(0,\min(TTL_{\rm policy},exp-now-\delta)).
\]

Clock/latency margin `δ` must be accounted for. Revocation SLO may be even stricter; if a payment refund needs to detect revocation quickly, use no-cache/short TTL or reliable invalidation.

### 14.4. Test cache hit with AS verification

~~~text
Given:
  test cache empty
  mock AS returns active for T1
When:
  GET with T1 twice within TTL
Then:
  if caching enabled:
    both HTTP requests may succeed
    AS POST count expected = 1

When:
  cache hard TTL expires and AS returns active=false
Then:
  next request must be rejected
~~~

With caching disabled, AS POST count may be 2. Do not assume 1 for every project; tests must document cache policy.

### 14.5. AS errors must not be negative-cached as revoked tokens

| AS response | Cacheable? |
| --- | --- |
| 200 active=true after issuer/aud/time checks | Positive within hard TTL |
| 200 active=false | Short, bounded negative TTL allowed |
| 401 caller credential failed | **Do not** cache as inactive |
| 403 caller forbidden | **Do not** cache as inactive |
| 429/5xx/timeout/TLS | **Do not** cache as inactive |
| 200 malformed | **Do not** cache valid/inactive |
| Valid token yet wrong audience | Do not cache decision for another RS |

Cache error handling should separate `tokenDecision` and `upstreamError`, rather than representing both with the same Boolean false.

### 14.6. Single-flight and cache stampede

Multiple concurrent GETs with the same token after cache expiry can generate hundreds of introspection calls. Tests run N concurrent requests and verify the AS POST count stays within bounded policy. Single-flight within one JVM does not prove coordination across pods; with Redis, test distributed locks/races if the design uses them.

### 14.7. Do not randomly apply HTTP stale-if-error to authentication

An HTTP CDN can serve stale content when the origin fails. **Authentication decisions must not do this automatically**: a cached principal past hard TTL may accept a revoked/expired token. If an emergency mode exists, it needs explicit risk approval without violating `exp`; never enable stale principals silently.

## 15. Mocking revocation: changing state from active to inactive

### 15.1. Scenario thinking

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Test
    participant RS as Resource Server
    participant AS as Mock AS
    T->>AS: Set token T1 ACTIVE
    T->>RS: GET with T1
    RS->>AS: POST introspect T1
    AS-->>RS: active=true
    RS-->>T: Allowed if scope and ACL pass
    T->>AS: Change T1 state INACTIVE
    T->>RS: GET with T1
    RS->>AS: POST if not cache hit
    AS-->>RS: active=false
    RS-->>T: 401
~~~

The mock state change **is not a production AS revoke endpoint**; it only proves the RS handles the updated result.

### 15.2. WireMock scenarios

~~~java
AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=ot_T1"))
    .inScenario("revoke-T1")
    .whenScenarioStateIs(Scenario.STARTED)
    .willReturn(okJson(activeResponse("user-42", "orders.read")))
    .willSetStateTo("REVOKED"));

AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=ot_T1"))
    .inScenario("revoke-T1")
    .whenScenarioStateIs("REVOKED")
    .willReturn(okJson("{\"active\":false}")));
~~~

Import `Scenario` matching the WireMock version. The scenario illustrates active on the **first introspection** then inactive on the next. If the cache is still valid, the second request may not call the AS, so do not assert “instantaneous” revocation unless policy is designed that way.

### 15.3. Invalidation race

~~~text
1. RS calls AS for T1, active=true response is delayed.
2. Admin revokes T1; invalidation event clears cache.
3. Old response arrives after invalidation.
4. Loader writes active=true back into cache.
~~~

This is **stale resurrection**. Tests need generation/version fencing or race control via latches/fake clocks instead of just `Thread.sleep`. The HTTP mock reproduces response delay, while the cache/event harness controls event ordering.

## 16. MockWebServer: a lightweight option for HTTP exchanges

WireMock has a DSL for multiple token stubs. **OkHttp MockWebServer** fits when enqueueing responses sequentially and reading `RecordedRequest`.

### 16.1. Basic usage pattern

~~~java
class OpaqueWithMockWebServerIT {
    static MockWebServer as;

    @BeforeAll
    static void start() throws IOException {
        as = new MockWebServer();
        as.start();
    }

    @AfterAll
    static void stop() throws IOException {
        as.shutdown();
    }

    @Test
    void sendsFormTokenAndBasicCredential() throws Exception {
        as.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"active\":false}"));

        // Trigger Spring HTTP request that introspects ot_T1.
        // Test config must point to as.url("/oauth2/introspect").

        RecordedRequest req = as.takeRequest(3, TimeUnit.SECONDS);
        assertNotNull(req, "RS did not contact mock AS");
        assertEquals("POST", req.getMethod());
        assertEquals("/oauth2/introspect", req.getPath());
        assertTrue(req.getBody().readUtf8().contains("token=ot_T1"));
        // In a test helper, decode/check Basic caller credentials.
    }
}
~~~

This is a skeleton: requires imports, actually triggering an API request, and configuring the URI via test setup. With `@DynamicPropertySource`, the mock must start **before Spring ApplicationContext property consumption**. `takeRequest` takes a finite timeout to avoid hanging tests.

### 16.2. What should RecordedRequest verify?

- Exact HTTP `POST` and path.
- Form URL-encoded Content-Type.
- Decoded `token` matches the exact synthetic token (not just substring).
- `Authorization: Basic ...` belongs to the expected RS caller per contract.
- Optional `token_type_hint` if the client sends it.
- Raw access token not placed in Basic header instead of client secret.

Do not log `req.toString()`/headers/body in CI: RecordedRequest may contain credentials/tokens.

### 16.3. Drawback of the FIFO response queue

~~~java
as.enqueue(new MockResponse().setBody("{\"active\":true}"));
as.enqueue(new MockResponse().setBody("{\"active\":false}"));
~~~

If request #2 is a cache HIT, response #2 gets consumed by request #3, making tests flaky. With concurrency, use an isolated server or token-matched WireMock stubs instead of relying on FIFO.

### 16.4. Fault injection

MockWebServer has socket policies to disconnect/truncate/timeout, though API names vary by version. Every fault must make the RS treat token state as unknown and fail closed when no verified cache exists. Do not use test fixtures requiring a production AS outage.

### 16.5. Choosing between options

| Need | Usually fits |
| --- | --- |
| Many token fixtures by request form | WireMock |
| active→inactive scenarios | WireMock |
| Count calls per token | WireMock journal |
| Inspect raw first request | MockWebServer RecordedRequest |
| FIFO response sequence | MockWebServer |
| Fault injection | Both, version-dependent |
| Concurrent requests | WireMock token mappings are easier to keep stable |

## 17. Reactive WebFlux: do not use MockMvc to test ReactiveOpaqueTokenIntrospector

### 17.1. Servlet vs Reactive differences

| Servlet | Reactive |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `MockMvc` | `WebTestClient` |
| Blocking HTTP client | Reactive HTTP client |
| Spring MVC handlers | WebFlux handlers |

Do not use blocking introspection calls directly on the WebFlux event loop. Requires reactive clients, timeouts, backpressure, and matching error mapping.

### 17.2. WebTestClient skeleton

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class ReactiveOpaqueIntrospectionIT {

    @Autowired WebTestClient client;

    @Test
    void inactiveTokenIsRejected() {
        // Given: mock AS HTTP 200 {"active":false}
        client.get()
            .uri("/api/orders/101")
            .headers(h -> h.setBearerAuth("ot_inactive"))
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

Still needs the mock AS dynamic URL and proper ReactiveOpaqueTokenIntrospector wiring. This snippet is a skeleton, not a standalone runnable test.

### 17.3. Async error classification

~~~text
Verified active   -> Authentication succeeds
Verified inactive -> Authentication fails, 401
AS unavailable    -> No Authentication, safe dependency error by contract
~~~

Do not use `onErrorResume(error -> Mono.just(adminPrincipal))` when AS times out. Token state cache must not exceed `exp`, and DPoP/mTLS request proofs still need per-request verification.

### 17.4. Reactor context

Do not assume Servlet `ThreadLocal` propagates across Reactor schedulers. For tenant-scoped principals, test parallel requests via WebTestClient and do not reuse the previous request's identity/role.

## 18. Mocked HTTP and AS contract tests are two distinct layers

### 18.1. AS–RS contract to confirm

~~~text
AS issuer: https://auth.example.com
RS caller: orders-rs-introspection
Introspection endpoint: /oauth2/introspect
RS auth method: HTTP Basic in test / approved production method
Request: form token=<opaque>, optional token_type_hint
Response: HTTP 200, JSON Boolean active
Optional profile fields consumed: scope, aud, iss, exp, sub, tenant_id
Unknown or unauthorized-to-introspect token: active=false per AS policy
Caller credential error: HTTP 401
~~~

A mock only implements the contract **we wrote**. It does not prove the real AS produces that exact output.

### 18.2. Staging/test AS realm should verify

- RS caller registration/credentials and TLS/mTLS.
- Real scope/audience/issuer response metadata and types after the Spring converter.
- `active:false` when a token is unknown, expired, or revoked.
- Caller-specific introspection visibility.
- Issuance policy for resource indicators/scope/tenant.
- Revocation/refresh token lifecycle and replication behavior.
- Secret/certificate rotation.

Use low-privilege synthetic clients/tokens; do not use production accounts.

### 18.3. Do not copy production logs into fixtures

Logs can contain Bearer tokens, emails, subjects, tenants, roles, or RS secrets. Create sanitized synthetic responses keeping only fields needed for testing, consistent with privacy/retention.

### 18.4. Contract drift after upgrades

Upgrades to Spring Security/AS/WireMock/JDK can change:
 
- Attribute type `exp` Number/Instant.
- Representation `aud` String/Collection.
- HTTP Content-Type/Accept, form parameter order.
- Exception mapping for AS 401/429/5xx/timeouts.
- Client secret injection, Base64 encoding/mTLS.
- Filter chain/entrypoint behavior.
- Cache behavior and parsing strictness.

Tests should be strict on security invariants without over-constraining optional parameter order/content allowed by the AS.

## 19. Test fixtures, parallel execution, and context lifecycle

### 19.1. Synthetic token inventory

~~~text
ot_read_A
ot_write_A
ot_read_B
ot_wrong_audience
ot_wrong_issuer
ot_expired
ot_future_nbf
ot_revoked
ot_unknown
ot_sender_bound
~~~

Token names are for readability only; **never parse a token prefix to grant permissions in the RS**.

### 19.2. Resetting WireMock does not clear the RS cache

~~~java
@BeforeEach
void reset() {
    AS.resetAll();
}
~~~

If the RS cache holds a positive entry from a previous test, requests may skip calling the AS. Use unique tokens per test, explicit cache cleanup, or isolate the Spring test context; dedicated cache tests should warm and control TTL intentionally.

### 19.3. Spring ApplicationContext caching

Spring TestContext can reuse contexts across test classes. If mock URIs/lifecycles differ yet an old context still holds the introspection URI, tests will connect to a stopped mock. Pick a strategy:
 
- Shared mock server outliving contexts.
- Distinct context properties/configuration keys.
- `@DirtiesContext` when switching server/config is truly necessary, weighing runtime.
- Do not stop the server before contexts stop using it.
- Run the test suite multiple rounds to surface flaky behavior.

### 19.4. Parallel tests and resetAll

If tests A/B share one server:
 
~~~text
A: resetAll(); stub T_A; perform request
B: resetAll(); stub T_B; perform request
A: verify T_A -> fails because B removed mapping or journal
~~~

Use an isolated server per test class, disable parallel mode for shared mutable servers, or implement proper lifecycle/fixture isolation. Dynamic ports avoid port collisions; they do not automatically solve shared server state.

### 19.5. Fast and heavy suites

| Tier | Suggested cadence |
| --- | --- |
| Unit converter/validator | Every PR |
| MockMvc + WireMock HTTP | Every PR/module CI |
| AS staging contract | Integration/release |
| Testcontainers AS/database | Integration/nightly |
| Chaos AS outage and concurrent load | Security/performance pipeline |
| Production synthetic probes | Per SRE policy with test identities |

Do not use a mock HTTP suite as proof that production AS has adequate availability across every region.

## 20. Multi-Resource Server, multi-tenant, and caller-scoped introspection

### 20.1. Same AS, two RS callers

~~~text
AS issuer: https://auth.example.com

Orders:
  introspection caller = orders-rs
  expected audience = https://api.example.com/orders

Payments:
  introspection caller = payments-rs
  expected audience = https://api.example.com/payments
~~~

A token:
 
~~~json
{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "sub": "user-42"
}
~~~

Orders may accept it if all policy checks pass. Payments must **reject wrong audience**, even though AS returns `active:true`. A caller-aware AS may return `active:false` to Payments instead of exposing Orders metadata, and tests must accept the contract-specified behavior.

### 20.2. Mock caller credentials per RS

~~~text
Orders caller credentials -> allowed to introspect Orders tokens
Payments caller credentials -> allowed to introspect Payments tokens
Orders caller asks Payments token -> active=false or denied per AS policy
~~~

Do not use a mock superuser introspection credential and conclude production caller isolation works. With WireMock, create separate mappings by Basic caller + form token and verify each request.

### 20.3. Tenant is not in default OAuth scopes

A custom AS response may include `tenant_id="tenant-a"`. If a client uses token A to call:
 
~~~http
GET /api/tenants/tenant-b/orders/order-b-101
Authorization: Bearer ot_read_A
~~~

The RS must verify the token-bound tenant or trusted membership/ACL; **scope `orders.read` does not itself grant permission to read all tenants**. Test A/A and B/B positive controls alongside A/B and B/A negatives.

### 20.4. Role claims and colliding object IDs

Synthetic data:
 
~~~text
Alice: tenant A Viewer
Bob: tenant B Manager
Dave: A Viewer, B Manager
A/order-101 and B/order-101 share a local object ID
~~~

Test list/count/detail endpoints with database tenant predicates, avoiding global `ROLE_ADMIN` when roles are mocked for one tenant. Do not conclude isolation works merely from HTTP 403 when the mock AS suffers an outage (positive controls must pass).

### 20.5. Service-to-service and token exchange

When Orders calls Payments, a user token with `aud=Orders` does not automatically carry permission at Payments. If using RFC 8693 Token Exchange:

~~~text
Orders -> AS token exchange with delegated subject token
AS -> new narrow opaque token aud=Payments
Orders -> Payments with new token
Payments -> AS introspect new token
~~~

**A mock introspection server only simulates the introspection endpoint**; it does not implement token endpoint/exchange/issuer policy automatically. To test token exchange, add a mock/test for the token endpoint per RFC 8693 and integration AS contracts rather than “turning” an Orders token into a Payments token with an active stub.

## 21. DPoP, mTLS, and proof-of-possession are not verified on the RS's behalf by the mock AS

### 21.1. DPoP metadata

~~~json
{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "cnf": {"jkt": "test-public-key-thumbprint"}
}
~~~

With RFC 9449, the RS must still verify the DPoP proof: signature, `htm`, `htu`, `ath`, `iat`, `jti`, nonce/replay per profile. The mock AS only returns metadata; it **does not automatically verify proof** on requests to the RS. Separately test missing proof, mismatched key, and replay attempts.

### 21.2. mTLS-bound token

RFC 8705 may use `cnf.x5t#S256` binding the token to a client certificate. The RS needs a verified certificate from the TLS peer/trusted gateway and checks the thumbprint. An HTTP mock AS returning `active:true` does not prove certificate match. Test proxy header spoofing and trust paths.

### 21.3. Cache HIT still requires request proof

A cached `active:true` principal does not allow skipping DPoP/mTLS proof on a new request. Verify on every request; proof errors should be rejected even when the AS is unavailable and cached token state is still valid.

### 21.4. Client credentials tokens are not user tokens

A machine token has `client_id=orders-service` without a user `sub`. Test converter/authorization for workload identities; do not force `sub=user-42` into every fake response and grant user permissions.

### 21.5. Introspection privacy

The AS may deny Orders caller visibility into a Payments token and return `active:false`; this does not necessarily mean the token is revoked. Mock AS suites should have caller-scoped fixtures to catch the RS using the wrong introspection credentials across services.

## 22. Case study: testing the Orders API with a mock AS

### 22.1. Simulated scenario

A commerce platform has:
 
~~~text
Commerce Authorization Server:
  /oauth2/introspect
  caller: orders-rs / test-only-secret
  issuer: https://auth.example.com

Orders Resource Server:
  /api/orders/{id}
  POST /api/orders
  expected aud: https://api.example.com/orders
  read scope: orders.read
  write scope: orders.write

Payments Resource Server:
  expected aud: https://api.example.com/payments

Tenants:
  Atlas Retail = tenant A
  Beacon Shop  = tenant B
~~~

Use WireMock on a dynamic port and synthetic tokens, seeding two orders with colliding local IDs to test object/tenant isolation. Do not attach “Admin” permissions to every mock principal.

### 22.2. Token fixture catalog

| Token | Mock AS response | Meaning |
| --- | --- | --- |
| `ot_A_read` | active=true, aud=Orders, tenant=A, scope=orders.read | Alice reads A data |
| `ot_A_write` | active=true, aud=Orders, tenant=A, scope=orders.write | Alice writes A data |
| `ot_B_read` | active=true, aud=Orders, tenant=B, scope=orders.read | Bob reads B data |
| `ot_wrong_aud` | active=true, aud=Payments, scope=orders.read | Test Orders audience check |
| `ot_wrong_iss` | active=true, iss=untrusted AS, aud=Orders | Test issuer check |
| `ot_expired` | active=true, exp in past | Test expiry check |
| `ot_inactive` | active=false | Test no Authentication |
| `ot_sender_bound` | active=true, cnf.jkt=key-1 | Test DPoP request proof |
| `ot_unknown` | active=false | Privacy-preserving unknown token |
| `ot_bad_schema` | HTTP 200, active="true" | Protocol/strict type test |

### A. Alice reads order A with a valid token

1. `AS.resetAll()`.
2. Stub `ot_A_read` response active=true, scope=orders.read, aud Orders, trusted issuer, future exp.
3. `MockMvc GET /api/tenants/A/orders/101` with Bearer `ot_A_read`.
4. Assert HTTP 200/authorized domain result.
5. Verify WireMock received exact POST form token, RS Basic.
6. Assert response contains no B data.

### B. Alice uses token A to read order B

AS still returns active=true for token A; the request changes route target to `/tenants/B/orders/101`. Result must deny (403 or 404 per API contract), **returning no B record**. This is business tenant authorization, distinct from AS token validation.

### C. Alice uses read token to POST order

AS active=true scope `orders.read`. RS filter/authorization rejects the write (usually 403); DB creates no order, emits no event. A test POST with write token A must also succeed per policy to prevent **false PASS from a route that always returns 403**.

### D. Alice uses a Payments token to read Orders

AS returns active=true yet `aud=Payments`. Orders' custom audience validator rejects the token. If the test returns 200, it means the **custom introspector was not wired into the security chain** or the audience check is broken.

### E. AS reports inactive

AS HTTP 200 `{"active":false}`. GET returns 401, creating no principal; the test need not know whether the token is unknown/revoked/expired.

### F. AS does not match token due to malformed form request

RS sends JSON Content-Type or form key `access_token` instead of `token`; WireMock does not match the stub and returns 404. The test must fail, helping detect an HTTP integration bug. Do not add a catch-all active stub to hide the failure.

### G. Wrong RS Basic secret

Test intentionally overrides with the wrong secret; AS stub requires the exact secret and returns HTTP 401 to the invalid caller. The user token may still be active. RS fails closed; custom error mapping returns a dependency error rather than telling the client to refresh the user token.

### H. AS HTTP 429

AS returns 429/Retry-After; RS must not call AS infinitely. Verify POST count stays within retry budget, external status matches API contract, and no business action runs.

### I. AS HTTP 503

AS unavailable; on cache miss, RS rejects. If low-risk policy permits an unexpired positive cache, test cache HIT separately; do not return a default principal upon mock AS 503.

### J. AS timeout

WireMock delay exceeds configured RS read timeout. Test latency bound, no order side effect, no raw token logged. Test timeout in the **real HTTP client** rather than merely asserting a fake exception.

### K. AS returns malformed JSON

AS HTTP 200 `{"active":"true"}`. RS must grant no permission under a strict contract. If the framework auto-coerces types, custom validators/tests must clarify.

### L. AS returns valid JSON missing `aud`

In systems choosing an explicit audience contract, missing aud must reject. Do not infer aud from endpoint URL or client headers.

### M. Expired token

AS mock has `active:true` yet `exp<=now`, RS policy enforces expiry; no valid authentication created for protected route. Positive expiry cases use a synchronized clock.

### N. Multi-audience token

AS returns aud=[Orders,Reports] with Orders scope. Orders accepts only if AS–RS policy permits multi-audience, and still checks proper scope/ACL. Payments must not accept if aud does not contain Payments.

### O. Shared cache between Orders and Payments

Orders caches T1 active. Payments also receives T1 yet with different audience/RS caller. Test cache key context prevents Payments from reusing Orders' positive decision. Mock AS may return `active:false` to Payments caller when introspecting T1.

### P. Cached token revoked

AS initially returns active=true; subsequently inactive. With caching disabled, the next request must return 401. With caching enabled, test the stale window against hard TTL/invalidation SLO, without unrealistically asserting “instant revocation”.

### Q. Cache stampede

Launch multiple concurrent GETs with the same token on empty cache; WireMock counts AS POSTs. Bounded concurrency/single-flight must protect the AS. Tests without a single-flight policy must measure exact call counts rather than automatically treating them as a security bug.

### R. RS startup uses wrong production URL

Stop WireMock and execute a request. The test must fail/dependency unavailable; if it still returns 200, inspect config overrides, alternate beans, caches/permitAll. Do not let tests fall back to the production AS.

### S. Same subject across two issuers

Mock AS has CommerceAS:user-42 and PartnerAS:user-42. Resource/tenant policy must not merge identities by `sub` alone. Test issuer enforcement/identity namespaces.

### T. DPoP token missing proof

AS response has `cnf.jkt` yet the API request has no DPoP proof. RS sender-constrained policy must deny; the HTTP mock AS does not perform proof verification on the RS's behalf.

### U. mTLS certificate mismatch

AS returns `cnf.x5t#S256`; request presents a different certificate. RS/gateway binding check denies despite `active:true`. A local loopback HTTP mock does not replace TLS termination tests.

### V. Mock server reset between two concurrent tests

Test A stubs token A, test B sharing the server calls `AS.resetAll()`, A gets 404. This is a flaky test environment, not an invalid token. Server state and context lifecycle must be isolated.

### W. GET passes yet POST 403 due to CSRF rather than missing scope

If the application uses sessions/cookies, the CSRF filter may block POST before the authority check. Positive write-token POST must succeed with proper CSRF/session test setup; negative read-token POST 403 then proves missing scope.

### X. Spring TestContext reused with old mock URL

Class A stops its server on dynamic port P1, class B reuses the Spring context still pointing to P1. Requests time out even though class B's server runs on P2. Use context isolation/long-lived mock lifecycle or clearly separated test properties.

### Y. Raw token leaks into logs

An exception reports `POST /introspect body=token=ot_live...`. Redaction tests must keep raw tokens, RS Basic secrets, or full introspection responses out of console/CI/APM, even when only synthetic in fixtures.

### Z. Request B from another client during AS outage

A cached positive decision for token A must not be used for token B. On mock AS 503, token B cache miss must fail closed; unexpired cache for token A may only be used per approved policy. Never use one global `lastAuthenticatedPrincipal`.

### 22.3. Assertion template per case

~~~text
Given:
  known token fixture + AS stub + expected AS caller
When:
  API request sent via Spring Security HTTP filters
Then:
  correct external status and sanitized error body
  correct AS mock request count/method/form/credentials
  correct authentication vs authorization stage
  no unauthorized DB mutation/queue/file side effects
  no cross-tenant data or credential leakage
~~~

The case studies show **a mock introspection server is valuable when it becomes a tool to prove RS behavior**, not merely a place emitting `active:true` JSON for every request.

## 23. Mock Introspection Server test matrix

This is a **security acceptance matrix** for Spring Security opaque token tests. Each case should verify **HTTP result + backchannel AS request + security outcome + no unauthorized side effects**. Some cases may belong to unit, integration, AS contract, or chaos tiers, not necessarily running on every commit.

| ID | Group | Mock AS / input | Expected outcome |
| --- | --- | --- | --- |
| M01 | Setup | WireMock dynamic port starts before Spring context | RS uses exact mock URI |
| M02 | Setup | Static port already occupied | Suite does not depend on static port |
| M03 | Setup | Mock AS not running | Fail/dependency unavailable, no production fallback |
| M04 | Setup | Wrong test URI property name | Test detects mock receives no POST |
| M05 | Setup | Custom introspector hardcodes AS URI | Test detects mock is unused |
| M06 | Setup | Spring context reused with old mock URL | Detect/isolate contexts |
| M07 | Setup | AS mappings reset before test | No stale stubs |
| M08 | Setup | RS cache not reset between tests | Avoid cross-test hidden hits |
| M09 | Setup | Parallel test resets shared WireMock | Isolation prevents flaky behavior |
| M10 | Setup | Dynamic port changes across test classes | Correct URI/lifecycle |
| M11 | Request | GET protected route with Bearer ot_read | Introspection POST occurs |
| M12 | Request | No Bearer header | 401, no AS call |
| M13 | Request | Malformed Authorization header | No trusted principal |
| M14 | Request | Two Bearer credentials in one header | No parse ambiguity/allow |
| M15 | Request | AS receives GET instead of POST | Test fails |
| M16 | Request | Wrong introspection path | Test fails, not active |
| M17 | Request | Missing form token parameter | Protocol/integration failure |
| M18 | Request | Form sends access_token instead of token | Detect wrong form key |
| M19 | Request | Content-Type JSON instead of form | Detect protocol mismatch |
| M20 | Request | Form token URL-encoded with special chars | Correct decoded token |
| M21 | Request | token_type_hint omitted | Allowed if AS contract permits |
| M22 | Request | token_type_hint supplied | AS sees expected value |
| M23 | Request | Client Bearer token put in AS Basic header | Detect credential confusion |
| M24 | Request | RS Basic username wrong | AS caller auth failure |
| M25 | Request | RS Basic secret wrong | AS caller auth failure |
| M26 | Request | RS Basic credential leaked in logs | Privacy test fails |
| M27 | Request | Raw token leaked in logs | Privacy test fails |
| M28 | Request | Unmatched WireMock request | No active fallback |
| M29 | Request | AS mock response correct yet journal empty | Investigate bypass/cache |
| M30 | Positive | HTTP 200 active=true, read scope | Read allowed subject to ACL |
| M31 | Positive | HTTP 200 active=true, write scope | Write allowed subject to ACL |
| M32 | Positive | HTTP 200 active=true, combined scopes | Correct exact authorities |
| M33 | Positive | Valid token, resource owner authorized | Correct business data |
| M34 | Positive | Valid token, owner ACL denies | 403/404, no leakage |
| M35 | Positive | Valid token, multi-audience approved | Exact audience policy |
| M36 | Negative | HTTP 200 active=false | 401, no Authentication |
| M37 | Negative | Unknown token active=false | No reason leak |
| M38 | Negative | Revoked token active=false | 401 |
| M39 | Negative | `{"active":"true"}` String | No principal |
| M40 | Negative | `{"active":"false"}` String | Schema error, not valid negative |
| M41 | Negative | `{"active":null}` | No principal |
| M42 | Negative | `{}` response | No principal |
| M43 | Negative | HTML with HTTP 200 | Malformed response |
| M44 | Negative | Invalid JSON body | Safe protocol failure |
| M45 | Negative | JSON duplicate active keys | Strict/contract-safe parsing |
| M46 | Negative | Deeply nested/oversize JSON | Bounded parser resources |
| M47 | Negative | active=true with missing required aud | Reject |
| M48 | Negative | active=true aud=Payments at Orders | Reject |
| M49 | Negative | aud prefix OrdersAdmin | Exact match reject |
| M50 | Negative | aud wildcard not approved | Reject |
| M51 | Negative | aud Number/Object | Reject wrong schema |
| M52 | Negative | aud Array mixed Strings and Numbers | Reject |
| M53 | Negative | Unknown issuer | Reject |
| M54 | Negative | Issuer prefix `auth.example.com.evil` | Reject |
| M55 | Negative | Issuer staging token at prod | Reject |
| M56 | Negative | `exp==now` | Reject expired |
| M57 | Negative | `exp<now` | Reject expired |
| M58 | Negative | `exp` missing when required | Reject |
| M59 | Negative | `exp` as String `"tomorrow"` | Reject schema |
| M60 | Negative | `exp` milliseconds mistaken as seconds | No unlimited lifetime |
| M61 | Negative | `nbf>now` | Reject not-yet-active |
| M62 | Negative | scope only orders.read, POST requires write | 403 |
| M63 | Negative | scope orders.readonly, GET requires read | Exact match reject |
| M64 | Negative | scope payments.read, Orders GET | 403 |
| M65 | Negative | scope array but String contract | Strict conversion/reject |
| M66 | Negative | active=false with scope=orders.write | 401, not 403 |
| M67 | Negative | role tenant B used at tenant A | Deny ACL |
| M68 | Negative | request A token target B order | No B data |
| M69 | Negative | sender-bound token missing DPoP proof | Deny |
| M70 | Negative | mTLS-bound token wrong certificate | Deny |
| M71 | AS errors | AS 400 invalid_request | Fail closed, integration error |
| M72 | AS errors | AS 401 invalid_client | Fail closed; not user-token invalid |
| M73 | AS errors | AS 403 caller forbidden | Fail closed; not insufficient user scope |
| M74 | AS errors | AS 404 wrong path | Fail closed, alert |
| M75 | AS errors | AS 429 Retry-After 2 | Bounded retry/load shedding |
| M76 | AS errors | AS 429 malformed Retry-After | Cap/ignore safely |
| M77 | AS errors | AS 500 | Fail closed |
| M78 | AS errors | AS 502 | Fail closed |
| M79 | AS errors | AS 503 | Fail closed |
| M80 | AS errors | AS 504 | Fail closed |
| M81 | AS errors | AS HTTP 302 to unknown origin | No credential forwarding |
| M82 | AS errors | DNS error | No principal |
| M83 | AS errors | Connect timeout | No principal |
| M84 | AS errors | Read timeout | No principal |
| M85 | AS errors | Connection reset | No principal |
| M86 | AS errors | Truncated response | No partial JSON allow |
| M87 | AS errors | TLS hostname mismatch | No trust-all workaround |
| M88 | AS errors | TLS unknown CA | Reject |
| M89 | AS errors | Fault response after deadline | No late business side effect |
| M90 | AS errors | AS 401 mapped to downstream invalid_token | **Test must fail** |
| M91 | Cache | First valid request cache MISS | AS POST observed |
| M92 | Cache | Repeated request within TTL | AS POST count follows policy |
| M93 | Cache | New unknown token during AS outage | No principal |
| M94 | Cache | Cache HIT wrong audience partition | Reject |
| M95 | Cache | Cache HIT wrong caller/issuer context | Reject |
| M96 | Cache | Entry exceeds token exp | No stale allowed |
| M97 | Cache | Sliding TTL extends authn indefinitely | Test fails |
| M98 | Cache | 401 AS caller error cached as inactive | Test fails |
| M99 | Cache | AS 503 cached as positive | Test fails |
| M100 | Cache | AS inactive after active (no cache) | Subsequent 401 |
| M101 | Cache | Revoke before TTL expires | Measured propagation SLO |
| M102 | Cache | Old active returns after revoke event | No stale resurrection |
| M103 | Cache | AS caller secret rotates while hits warm | Health check detects misses failure |
| M104 | Load | 1,000 same token concurrent MISS | Single-flight/bounded calls |
| M105 | Load | 1,000 distinct unknown tokens | AS quota/rate bounded |
| M106 | Load | Cold-start many RS pods | No uncontrolled stampede |
| M107 | Load | Circuit breaker OPEN on cache MISS | Fail closed |
| M108 | Load | Retry on AS 401 with same secret | No futile retry storm |
| M109 | Load | 503 then 200 active within budget | Accept only verified response |
| M110 | Load | 503 then 200 inactive within budget | Reject after negative |
| M111 | Multi-RS | Orders token at Payments | Wrong audience reject |
| M112 | Multi-RS | Orders caller asks Payments token | AS caller policy |
| M113 | Multi-RS | Shared Redis caches Orders principal | No Payments reuse |
| M114 | Tenant | A token reads B object | Deny data |
| M115 | Tenant | A/B same local order ID | Correct partition |
| M116 | Tenant | Same subject across issuers | Identity namespace separation |
| M117 | Side effect | Inactive token POST | No order/payment |
| M118 | Side effect | AS timeout during POST | No queue/event |
| M119 | Side effect | Missing scope POST | No mutation |
| M120 | Side effect | Wrong audience POST | No mutation |
| M121 | CI | Positive valid GET in same suite | Detect blanket deny |
| M122 | CI | Verify exact AS caller/path/form and call count | Detect bypass |
| M123 | CI | Parallel resetAll collision | Isolated tests |
| M124 | CI | Spring context stale mock URI | Detect/recreate |
| M125 | CI | AS real/staging contract differs from mock | Contract test catches drift |
| M126 | Privacy | Error body includes AS secret/raw token | Redaction test fails |
| M127 | Privacy | A user learns B token metadata via mock response | AS caller privacy contract |
| M128 | Privacy | Test fixtures store production token | CI security gate rejects |

### 23.1. Minimum suite on every pull request

At least:
 
1. Positive active read token → authorized GET succeeds.
2. Inactive token → 401, controller does not run.
3. Active token missing write scope → 403, no mutation.
4. Wrong audience/issuer → token-level reject (if explicit policy).
5. Wrong AS caller credential → fail closed, external dependency error per contract.
6. AS 503/timeout → no Authentication created.
7. Verify WireMock received **exact POST form + Basic caller**.
8. Reset/cache isolation and no production AS egress.
9. No side effects or secret logging in negative cases.

Nightly/performance tiers can run full concurrency/revocation/AS recovery/chaos cases.

### 23.2. Positive controls against false passes

~~~text
AS healthy + valid token + permitted action  -> succeeds
AS healthy + invalid token                   -> authentication fails
AS healthy + valid token + forbidden action  -> authorization fails
AS unavailable + cache MISS                  -> no Authentication
~~~

If every case returns 403 because the controller lacks data, CSRF config, or mock AS has not started, the test suite **does not prove authorization correctness**.

### 23.3. Test tier breakdown

- **Unit:** Principal/authority converter, audience/issuer/time validator, cache TTL formula.
- **HTTP mock integration:** RS Bearer filter + real introspector HTTP client + WireMock + MockMvc.
- **AS contract:** Test realm/registered RS caller and real AS token-state semantics.
- **Business integration:** DB/ACL/queue/output side effects.
- **Load/chaos:** 429/5xx/timeout, cold caches, AS replicas and revocation races.
- **Security regression:** Credential leakage, wrong audience, cross-tenant access and sender proof.
 
Do not simulate an AS outage in production to run these tests without an approved mechanism; HTTP mocks and staging AS meet most needs.

## 24. Troubleshooting, observability, and CI diagnostics

Mock AS tests can fail due to real authentication bugs, or due to test infrastructure issues. Classify before changing security code.

### 24.1. API returns 401 when mock AS active=true

Investigate in order:

1. Does the test HTTP request have `Authorization: Bearer <synthetic>` formatted properly?
2. Does the request path match the `SecurityFilterChain` containing OAuth2 Resource Server?
3. Does the WireMock request journal show a POST to `/oauth2/introspect`?
4. Do Basic caller ID/secret match the stub?
5. Does JSON have Boolean `active` `true` and `Content-Type: application/json`?
6. Does the application custom introspector reject `iss/aud/exp/nbf`?
7. Did the token expire because the fixture hardcoded an old year or a different test clock?
8. Did a custom authority mapper throw an exception on an unexpected claim type?
9. Did the mock AS return 404 because stub body `contains` was wrong or reset improperly?
10. Was the Spring Boot property override bypassed by a custom bean?

**Do not fix by removing the audience validator or adding `permitAll()`.** When WireMock receives zero POSTs, check cache hits/principal injection/filter bypasses before blaming the AS.

### 24.2. API returns 403 when expecting 200

Distinguish:

- Active token yet missing `SCOPE_orders.read`.
- `scope` formatted wrongly (array instead of String), leaving authorities empty.
- Business owner/tenant ACL deny.
- `@PreAuthorize` on a service called via proxy while test fixture lacks role.
- CSRF filter blocking POST before authority rules run.
- HTTP method/path matching a different rule than expected.
- Mock principal name/subject not matching seeded data.

A **positive control** with a token having sufficient scope and permitted data helps spot a 403 unrelated to the tenant/security rule under test.

### 24.3. API returns 200 yet WireMock shows no request

This is a **signal to investigate**, not an automatic success:
 
~~~text
AS.verify(0, postRequestedFor(urlEqualTo("/oauth2/introspect")))
API returned 200
~~~

Possibilities:

1. Positive cache HIT from a prior request/test, per policy.
2. `@WithMockUser` or test `opaqueToken()` bypassed remote introspection.
3. Test `@MockBean OpaqueTokenIntrospector` returned a fake principal.
4. URL route has `permitAll` or another `SecurityFilterChain` matched.
5. A custom filter set SecurityContext before the Bearer filter.
6. Request hit an unprotected actuator/health endpoint.
7. Custom AS client pointed to another mock server or read from shared state.

Intentionally disable/reset cache, use fresh token IDs and the request journal, and verify context wiring. With caching enabled, tests should deliberately distinguish misses and hits.

### 24.4. WireMock returns 404 unmatched request

Inspect **sanitized** method/path/content type and decoded form keys:
 
~~~text
Expected: POST /oauth2/introspect
Actual:   POST /introspect

Expected: token=<value>
Actual:   access_token=<value>

Expected: Basic orders-rs
Actual:   Basic shop-web
~~~

Do not dump raw Authorization, token, or entire request body to console for debugging. Mismatches are what tests are meant to catch; never patch over them with a catch-all `active:true`.

### 24.5. Status 503 vs 401 when AS fails

A custom error mapper may want 503 for upstream caller 401 or timeout, yet default Spring Security may emit 401 if exceptions were collapsed in the authentication layer.

Check:
 
- Does the HTTP client preserve upstream status/failure reason?
- Does `OpaqueTokenIntrospector` throw `BadOpaqueTokenException` for every exception?
- Does `AuthenticationEntryPoint`/failure handler receive the right typed cause?
- Does the security filter catch exceptions before the controller?
- Does the test have a custom `@ControllerAdvice` while errors are blocked in the filter chain and never reach controller advice?
- Is a dedicated 503 mapper for upstream dependencies integration-tested?

**Do not assume `@ControllerAdvice` handles all authentication exceptions in filters.** Test with real requests.

### 24.6. Flaky tests from time and cache

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Test intermittently 401 despite active=true | Exp close to now or clock mismatch | Dynamic future exp/fixed Clock |
| Test expects 2 AS calls yet sees 1 | Positive cache HIT | Explicit cache policy/clear |
| Mock receives token from another test | Shared mappings/journal | Isolated WireMock lifecycle |
| Test class B calls A's port | Spring context caches old URI | Separate contexts/lifetime |
| AS timeout test does not time out | HTTP client has no timeout bound | Configure actual client/test deadline |
| Fails only when CI runs parallel | resetAll race, shared DB/cache | Isolate/serialize |
| Revoke test does not reject immediately | Cache TTL/revocation SLO | Align expectations with contract |
| HTTP 403 from CSRF | Browser-cookie policy | Proper CSRF positive/negative setup |
| HTTP 404 from missing controller seed | Missing business fixture | Seed owned resource/positive control |

### 24.7. Structured security logs

An internal structured event may contain:
 
~~~json
{
  "event": "oauth.introspection_attempt",
  "resource_server": "orders-api",
  "as_id": "commerce-as",
  "result": "UNAVAILABLE",
  "failure_reason": "AS_CALLER_AUTH_FAILED",
  "upstream_status": 401,
  "request_id": "req-test-83"
}
~~~

Do not log raw tokens, Basic headers, secrets, DPoP proofs, full introspection responses, or user emails/tenant IDs unnecessarily. Test-only synthetic values should also be redacted so production loggers do not form dangerous habits.

### 24.8. Suggested metrics

| Metric | What to observe |
| --- | --- |
| `introspection_calls_total{rs,as,result}` | AS result distribution |
| `introspection_upstream_http_total{rs,status}` | 401/403/429/5xx per RS |
| `introspection_latency_seconds{rs,as}` | p95/p99 |
| `introspection_cache_hit_total{rs}` | Is cache working properly? |
| `introspection_cache_expired_total{rs}` | Are stale decisions evicted? |
| `introspection_schema_error_total{rs}` | Protocol drift |
| `introspection_caller_auth_failed_total{rs}` | RS credential rotation |
| `introspection_retries_total{rs,reason}` | Retry storm |
| `introspection_circuit_open_total{rs}` | Breaker availability |
| `opaque_token_invalid_total{rs}` | Negative token decisions |
| `oauth_scope_denied_total{rs,scope_class}` | Authorization denials |
| `revocation_visibility_lag_seconds{rs}` | AS/cache propagation SLO |

These are **illustrative metric names**, not all emitted automatically by Spring. Labels should follow service/category, with no per-request token ID, user ID, email, or tenant ID (PII/cardinality).

### 24.9. CI runbook on test failure

~~~text
1. Reproduce with only failing test class, same test profile.
2. Verify mock server started on dynamic port before context init.
3. Verify Spring introspection-uri property actually points to mock.
4. Inspect sanitized WireMock unmatched-request summary.
5. Check expected Basic caller ID and form token parameter.
6. Distinguish 401 token, 403 scope/ACL, upstream 401/5xx.
7. Check Spring context reuse, cache state, fake clock and fixtures.
8. Confirm controller/DB/event side effects were not executed.
9. Fix the contract/implementation, never weaken security to pass.
10. Add regression case and rerun positives and negatives.
~~~

If the failure is genuinely an unavailable staging AS, do not let integration tests fall back to the production AS. For mock suites, localhost/port/client config errors must be resolved via isolated test configuration.

### 24.10. What should reviewers ask?

A PR adding a `Mock introspection server` should answer:

- Does the test pass through the real BearerTokenAuthenticationFilter?
- From which test-only source do the AS URL and RS caller credentials come?
- Does the mock distinguish `active:false` from upstream HTTP 401?
- Are missing scope and wrong audience tested?
- Does it verify the request journal, exact form/token/Basic?
- Are there positive controls to avoid blanket deny?
- Is the test stable under parallel execution/CI context caching?
- Are there business no-side-effects assertions?
- Are there regression tests for AS failure timeout/429/503?
- Is there an AS contract test on staging for vendor-specific claims?

A review missing these questions easily produces a nice “mock returns active=true” suite that fails to protect the production API.

## 25. Checklist for implementing a safe mock introspection server

### 25.1. Scope and tools

1. **Clear goal:** Testing the actual HTTP introspection boundary, not just mocking a principal?
2. **Right framework:** Servlet `MockMvc` or WebFlux `WebTestClient` matching the application?
3. **WireMock version:** Using an approved release with compatible API imports/build?
4. **Dependencies:** `spring-security-test` and mock server in test scope, excluded from production artifacts?
5. **Dynamic port:** Avoiding hardcoded ports prone to CI collisions?
6. **Test-only URL:** Spring context pointing to localhost mock, not production AS?
7. **Test-only secrets:** Synthetic client credentials, not copied prod secrets?
8. **Mock lifecycle:** Starts before Spring property consumption, stops cleanly?
9. **Reset:** Mappings/request journal cleared before independent tests?
10. **Parallel isolation:** Test A does not reset B's mock?
11. **Context caching:** Mock URI not held stale by an old Spring ApplicationContext?
12. **Cache isolation:** RS cache/principal from prior test does not affect the next test?

### 25.2. AS request protocol

13. **POST:** RS sends proper HTTP POST to the introspection URI?
14. **Path:** URL matches `/oauth2/introspect` or registered endpoint?
15. **Form:** Content-Type `application/x-www-form-urlencoded`?
16. **Token field:** `token` parameter present, exact decoded value?
17. **Optional hint:** `token_type_hint` tested per AS contract, not required if AS ignores?
18. **Caller authentication:** Tests Basic or method supported by production AS?
19. **Caller ID:** User token's `client_id` not confused with RS caller ID?
20. **Secret checking:** Mock does not return active if Basic credentials are wrong?
21. **No token in URL:** Token not placed in query string/fragment or request logs?
22. **No permissive catch-all:** Unmatched mock request does not auto-activate?
23. **Verification:** Test checks WireMock journal for exact form/credentials/call count?
24. **Sensitive logs:** Raw form token/Basic header not dumped into CI logs?

### 25.3. AS response and claims

25. **Boolean:** `active` accepts only JSON Boolean per contract?
26. **Negative:** `active:false` HTTP 200 produces authentication failure?
27. **Unknown:** Unknown/revoked token leaks no private reason?
28. **Malformed:** `active:"true"`/null/missing grants no principal?
29. **Status:** AS HTTP 401/403/429/5xx not treated as `active:false` or `true`?
30. **Content type:** JSON response parsed properly, HTML errors rejected?
31. **Scope:** Space-delimited Scope String maps accurately to `SCOPE_*`?
32. **No scope privilege escalation:** `orders.readonly` does not match `orders.read`?
33. **Issuer:** RS verifies trusted `iss` when contract requires?
34. **Audience:** RS checks `aud` against exact expected API, no custom substring/wildcard?
35. **Expiration:** `exp` NumericDate/Instant normalization correct?
36. **Not-before:** Future `nbf` rejected when contract requires?
37. **Clock:** Positive fixtures have future exp and deterministic test clock?
38. **Role/tenant:** Custom attributes validated prior to mapping permissions?
39. **Sender binding:** `cnf` not ignored when token is DPoP/mTLS-bound?
40. **Principal:** `sub`, `client_id`, and RS caller identity not confused?

### 25.4. Spring Security HTTP integration

41. **Real filter chain:** `@SpringBootTest`/`MockMvc` actually runs `BearerTokenAuthenticationFilter`?
42. **No @WithMockUser confusion:** Integration tests do not use mock principals in place of remote AS?
43. **Custom bean:** Application's custom `OpaqueTokenIntrospector` is still wired for real?
44. **Properties:** `@DynamicPropertySource` actually affects the introspector's HTTP client?
45. **SecurityMatcher:** Protected route matches the right chain?
46. **AuthorizationFilter:** Read/write scopes enforced per HTTP method?
47. **Method Security:** `@EnableMethodSecurity` and `@PreAuthorize` work through Spring proxy?
48. **Business ACL:** Active token with right scope still denied if owner/tenant is wrong?
49. **CSRF:** POST tests not masked by unrelated CSRF 403 hiding missing scope?
50. **Fallback:** Other routes not accidentally permitAll due to chain order?
51. **Response 401:** Inactive/missing token emits appropriate Bearer challenge?
52. **Response 403:** Authenticated token lacking scope/action is denied?
53. **Dependency error:** AS caller 401/timeout mapped per custom external contract?
54. **No side effects:** Denied/unknown authn causes no DB/event/payment/export?

### 25.5. Cache, revocation, and fault tolerance

55. **Positive cache:** Principal cached only after AS verification and local policy?
56. **Cache context:** Key binds trusted issuer, RS caller, audience, policy version?
57. **Cache fingerprint:** Raw Bearer string not used as key/log?
58. **Hard TTL:** Does not exceed `exp` and risk-based max TTL?
59. **No sliding expiry:** Cache hits do not extend principal indefinitely?
60. **Cache miss:** AS outage + unverified token fails closed?
61. **Negative cache:** AS 401/429/5xx/timeout not cached as inactive?
62. **Revocation:** active→inactive scenario has clear cache policy and SLO?
63. **Stale race:** In-flight old active does not resurrect revoked state?
64. **Retry budget:** 429/5xx retries bounded by request deadline?
65. **No futile retries:** AS 401 wrong Basic does not retry dozens of times?
66. **Single-flight:** N requests for same token do not cause an AS storm?
67. **Circuit breaker:** OPEN grants no permission on cache miss?
68. **TLS tests:** Production truststore/hostname verification not disabled because of mock?
69. **Fault injection:** Delay, reset, malformed, 429, and 503 exercised?
70. **Freshness:** Sensitive write/refund/export has fresh/no-cache policy when needed?

### 25.6. Operations and QA gates

71. **AS contract:** Integration tests exist on staging/test AS tenant beyond HTTP mock?
72. **Mock ≠ production proof:** Documentation states vendor-specific fixture limitations?
73. **Positive controls:** Valid token + authorized API path actually succeeds?
74. **Negative controls:** Invalid token/insufficient scope/wrong audience rejected?
75. **HTTP request journal:** Assertions check exact number of AS calls per cache policy?
76. **Fixtures:** Token IDs and credentials are synthetic, using no production data?
77. **Isolation:** Parallel tests, context cache, and application cache cause no flakiness?
78. **PII:** Logs, traces, API errors leak no credentials/tokens/claims?
79. **Business effects:** Denied POST commits no DB row or queue event?
80. **Error classification:** Distinguishes active:false from AS unavailable/caller-auth failure?
81. **Upgrade regression:** Tests catch parser behavior changes across Spring Security/Boot/WireMock/AS releases?
82. **Observability:** AS 401/403/429/5xx and p95/p99 measured per RS caller?
83. **Runbook:** CI test failures have procedures to inspect URI, credentials, stubs, cache, AS status?
84. **Ownership:** Clear who owns HTTP mock, AS contract, Spring config, and Security policy?
85. **Review gate:** Does a PR dropping the audience validator/cache bound/security filter fail tests?

### 25.7. Coverage assessment

| Tier | Evidence |
| --- | --- |
| Insufficient | Only `@WithMockUser` or AS catch-all `active:true` |
| Basic | Mock HTTP AS with positive/inactive cases, verifies POST form |
| Good | Basic caller auth, read/write scope, audience/issuer/exp |
| Strong | 401/429/5xx/timeout errors, no-side-effects, and exact HTTP mapping |
| Robust | Cache/revocation/concurrency, staging AS contract tests |
| Production-ready | CI isolation, observability, runbook, and security regression gates |

The table suggests educational coverage tiers, not a security certification standard.

### 25.8. Mistakes to avoid

- Adding `permitAll()` when WireMock hasn't started so tests “fail less”.
- Returning `active:true` for any token without matching form/RS caller.
- Using `@WithMockUser` and claiming HTTP introspection was tested.
- Treating AS HTTP 401 (wrong RS Basic) as user token revoked.
- Hardcoding `exp` in the past making tests flaky.
- Disabling TLS certificate verification because the local mock has no cert.
- Serving stale cached principals past hard TTL when AS is unavailable.
- Skipping audience checks when multiple APIs share an AS.
- Not verifying controller/DB side effects after 401/403.
- Sharing a static WireMockServer while tests run in parallel and call resetAll on each other.

**A mock server only has value if tests fail when integration is misconfigured or when a security check is removed.** If the mock always returns active and every endpoint still returns 200 when changing caller/token/audience, tests are hiding bugs instead of finding them.

## 26. Conclusion: mock the AS to verify the security boundary, not to bypass authentication

When using opaque access tokens, a Resource Server needs **evidence from the Authorization Server** before authenticating the caller. An HTTP mock introspection server enables testing this entire path **in a controlled, fast, and repeatable way**.

Key takeaways:

1. **Mock at the network boundary:** Replace the AS HTTP endpoint, not `BearerTokenAuthenticationFilter`, and never drop `SecurityFilterChain`.
2. **Send real tokens in the protocol sense, with synthetic values only:** API receives `Authorization: Bearer ot_test`; RS must send `POST /introspect` with form token and RS caller credentials.
3. **Verify the backchannel:** Do not assert API HTTP 200 alone; verify the mock server received the exact URI, method, form, Basic/mTLS policy, and call count.
4. **`active:true` alone is not enough:** Issuer, audience, exp/nbf, scope, tenant ACL, and DPoP/mTLS proof must be checked per contract.
5. **Distinguish 401 and 403:** Inactive/wrong-token → authentication failure; valid token missing action → authorization failure.
6. **AS unavailable is a third case:** Upstream caller 401, AS 429/5xx/timeout/TLS are not `active:false` and cannot create Authentication without a valid positive cache entry.
7. **Test caching separately:** Positive entries stay only within hard TTL and exact resource/caller context, never polluting cache with data from other tokens or stale decisions.
8. **Do not trust negative-only tests:** Include positive GET/POST controls that truly succeed to detect false passes where all requests are blocked.
9. **Test environment must be stable:** Dynamic port, Spring context lifecycle, WireMock reset, parallel isolation, and test Clock.
10. **Mocks do not replace AS contract tests:** Staging/test AS is still needed to verify caller registration, claim types, token issuance/revocation, and vendor-specific behavior.

### 26.1. Self-check lab

Start with two simulated endpoints:
 
~~~text
GET  /api/orders/101   requires SCOPE_orders.read
POST /api/orders       requires SCOPE_orders.write
~~~

Implement a WireMock mock AS with three token fixtures:

~~~text
ot_read:
  active=true
  aud=Orders
  scope=orders.read
  exp=now+300s

ot_write:
  active=true
  aud=Orders
  scope=orders.write
  exp=now+300s

ot_revoked:
  active=false
~~~

**Lab requirements:**

- With `ot_read`, GET succeeds, POST returns 403.
- With `ot_write`, POST succeeds if ACL permits.
- With `ot_revoked`, GET returns 401.
- When mock AS returns HTTP 401 to RS caller, the request must not enter the controller; external dependency error classification must be separated from invalid user tokens per contract.
- When mock AS returns 503 or times out, cache misses fail closed.
- With token aud=Payments, Orders denies despite `active:true`.
- On denied POSTs, assert database and event queue remain **unchanged**.
- Each test verifies exact HTTP form/RS Basic caller on WireMock; no credentials in logs.
- Suite runs deterministically across repeated runs and under CI parallel execution per the isolation strategy.

### 26.2. Final acceptance flow

~~~text
Client sends synthetic Bearer token to real RS HTTP test path
   -> BearerTokenAuthenticationFilter extracts token
   -> OpaqueTokenIntrospector calls localhost HTTP mock AS
   -> Mock validates RS caller + form token contract
   -> Mock returns active true / false / AS fault
   -> RS verifies issuer, audience, time and policy metadata
   -> RS creates principal ONLY for verified active token
   -> Scope, tenant ACL, sender proof checked per action
   -> Authorized action succeeds OR protected action is denied
   -> Test verifies HTTP status + AS calls + no forbidden side effects
~~~

**Decisive question:** *If I change the mock response to `active:false`, wrong caller secret, wrong audience, or AS timeout, do my tests actually detect if the API accidentally still grants access?* If the answer is “yes” and positive controls still pass, the mock introspection server is delivering real security value.

## Standards and references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): POST form `token`, caller authentication, `active`, response metadata, and caching/privacy.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/client roles, scope, and access token lifecycle.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, `invalid_token`, and `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience binding.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream token exchange grant.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens and client authentication.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): key binding, proof validation, replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices, token leakage/resource restriction.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection configuration, principal authorities, and custom introspector.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface/contract.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): MockMvc and Spring Security testing.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`.
- [Spring Security — WebFlux Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive introspection pipeline.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, MockMvc/WebTestClient integration.
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html): external endpoint properties in integration tests.
- [WireMock — Official Documentation](https://wiremock.org/docs/): dynamic port, stub matching, verification, scenarios, and faults.
- [OkHttp MockWebServer](https://square.github.io/okhttp/features/mockwebserver/): HTTP response queue/RecordedRequest and testing patterns.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): Authentication does not replace object/tenant authorization.
