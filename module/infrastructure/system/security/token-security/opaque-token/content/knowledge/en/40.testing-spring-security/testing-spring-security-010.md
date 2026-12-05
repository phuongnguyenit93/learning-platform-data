# End-to-End Integration Testing

**Chapter:** Testing Spring Security  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

When a system uses **OAuth 2.0 opaque access tokens**, being able to invoke `OpaqueTokenIntrospector.introspect(...)` or mock an `Authentication` does not yet prove the real API is secure. A client request must pass through the **HTTP entry point**, **Spring Security filter chain**, **Bearer authentication**, **HTTP introspection to the Authorization Server (AS)**, **Resource Server (RS) validation**, **scope/audience/tenant**, and **resource-level permission checks** before the Controller or business logic executes.

Therefore, the **end-to-end integration test** in this chapter aims to verify a *vertical slice* close enough to production: **send a real HTTP request to Spring Boot running on a random port -> Spring Security processes Bearer -> call a real test AS over HTTP -> receive `active:true/false` and metadata -> apply HTTP/method/object authorization -> return an HTTP response and verify side effects**.

> **Terminology scope:** Testing with a real Spring Boot application but an **AS simulated by WireMock** is **application-scoped HTTP integration/contract-level E2E**, not full production IAM ecosystem E2E. True E2E across a reverse proxy, network, TLS/mTLS, staging AS, Redis, database, and Client requires a separate suite with a controlled environment. Clearly state the coverage of each suite rather than calling every `@SpringBootTest` "full E2E".

Examples target **Spring Boot 3.x, Java 17+, Spring Security 6.x Servlet Resource Server**. Packages/builders may differ by BOM, especially when moving to Spring Boot 4/Spring Security 7. All URIs, tokens, and secrets in this lesson are fake data; the code is solely for learning/testing environments and must be adapted to the actual version.

**Core security objective:** Without trustworthy `active:true` proof, **grant no access**. Even `active:true` is **not enough** when the token has the wrong `aud`, lacks `scope`, is expired, belongs to another tenant, or the user does not own the resource. Every test must examine **what request the AS received** and **whether business logic executed**, not merely inspect the HTTP status.

## 1. Distinguish unit tests, slice tests, integration tests, and E2E

| Test level | Scope | Real HTTP introspection? | What question does it answer? |
|---|---|---|---|
| **Decorator unit test** | `AudienceCheckingIntrospector` or `TenantPolicy` with a fake principal. | No. | Are the audience/tenant comparison logic and deny branches correct? |
| **MockMvc with `opaqueToken()`** | Spring MVC/filter authorization using an authentication fixture. | **Usually no**; the helper injects a pre-authenticated mock token. | Which authority does the route require? Does the controller check object ownership? |
| **MockMvc with Bearer header and HTTP fake AS** | Filter/Provider/Introspector calls WireMock through an in-process Servlet pipeline. | Yes. | Are the authentication pipeline and AS HTTP contract correct? |
| **Spring Boot random-port + HTTP fake AS** | Real application HTTP stack, filters, controller, and out-of-process HTTP AS stub. | Yes. | How does a request flow from the HTTP client to the app through introspection and business logic? |
| **Staging E2E** | Gateway, TLS, staging AS, RS, and real or sandboxed cache/database. | Yes. | Do routing, trust boundaries, deployment config, certs/secrets/latency, and revocation consistency match the real environment? |

**Why use multiple tiers?** Unit tests are fast and reproducible; integration tests catch wiring/config bugs; staging E2E catches deployment interaction bugs. One suite does not replace all others.

### Common mistake

```java
// This inserts a pre-authenticated token fixture.
mockMvc.perform(get("/api/orders/42")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))));
```

The test above **does not prove** Spring Security called `POST /introspect` with the right RS credentials, checked `active:false`, or rejected a revoked token. It is an **authorization test with mock authentication**, very useful but not HTTP introspection E2E.

## 2. Target test architecture

```mermaid
sequenceDiagram
    autonumber
    participant T as JUnit HTTP Client
    participant RS as Spring Boot Orders API
    participant F as BearerTokenAuthenticationFilter
    participant I as OpaqueTokenIntrospector
    participant AS as WireMock Authorization Server
    participant P as OrderPolicy / Repository
    T->>RS: GET /api/orders/42 + Bearer A
    RS->>F: SecurityFilterChain
    F->>I: introspect(A)
    I->>AS: POST /introspect + RS Basic credentials
    AS-->>I: HTTP 200 active=true, aud=orders, scope=orders:read
    I-->>F: Verified OAuth2AuthenticatedPrincipal
    F->>P: authorize scope + tenant + owner
    P-->>F: allowed / denied
    F-->>T: HTTP 200 / 401 / 403 / 404
```

**WireMock is a mock AS** so it does not issue real access tokens; tests control responses using fixtures. The Client->RS flow is real HTTP on a local port, and RS->AS is also HTTP to a local WireMock port. Tests must assert the endpoint, HTTP method, form body, authentication header, and outbound call count rather than blindly trusting a stub that returns any response.

### Trust boundaries to verify

- **Client -> RS:** Bearer token via `Authorization` header, not URL query.
- **RS -> AS:** HTTPS in production with dedicated RS authentication; local HTTP only in isolated tests.
- **AS metadata -> Spring principal:** only from a verified `active:true` response; validate data types.
- **Principal -> API authorization:** audience/scope/tenant/owner, preventing confused deputy and BOLA/IDOR.
- **RS -> data store:** tenant predicate or ownership guard in service/repository.
- **Gateway -> RS:** in staging, check forwarded headers, routing, trusted identity, and no bypass paths.

## 3. Acceptance criteria to establish before writing tests

A minimal vertical slice should prove:

1. Sending no token => **401 Bearer challenge**, without calling the AS unnecessarily.
2. `active:true` token with valid audience/scope/tenant/owner => **200** and expected response.
3. `active:false` token => **401 Bearer `invalid_token`**, creating no principal.
4. Active token missing `orders:read` => **403**, not treated as an invalid token.
5. Active token with wrong audience/issuer => **rejected** even though the AS returned `active:true`.
6. Active token with wrong tenant/owner => **403 or 404 per policy**, without leaking records.
7. AS HTTP 401/403 due to **wrong RS introspection credentials** => fail closed; do not conflate with an expired user token.
8. AS timeout/503/malformed JSON => **grant no access**; proper error classification and cache handling.
9. Expired/revoked token => not resurrected via positive cache past TTL.
10. Denied state-changing POST => **no database updates, outbox events, or downstream commands**.
11. RS sends raw token to the **configured AS endpoint**, without following redirects to arbitrary hosts.
12. Logs/metrics/responses do not expose raw bearer tokens, client secrets, or sensitive PII.

### Defining `401`, `403`, and `503` in tests

| Scenario | Usually appropriate OAuth/HTTP outcome | What must not be inferred |
|---|---|---|
| Missing Bearer. | 401 `WWW-Authenticate: Bearer`. | Do not call it expired. |
| AS `active:false`. | 401 `error="invalid_token"` per RFC 6750. | Do not claim the cause is definitely expiration. |
| Active but missing scope. | 403 `insufficient_scope` when appropriate. | Do not infinitely refresh tokens. |
| Active with wrong tenant/owner. | 403 or 404 per object privacy policy. | Do not grant access just because "already authenticated". |
| AS HTTP 401 due to wrong RS secret. | Fail closed; dependency/config error. | **Not** definitely a Client `invalid_token`. |
| AS 503/timeout. | Fail closed; may map to 503 via custom handler. | Spring Security does not always return 503 by default. |

## 4. Technologies and test suite organization

Example technologies:

| Tool | Purpose |
|---|---|
| **JUnit Jupiter** | Test lifecycle/assertions, parameterized tests when needed. |
| **Spring Boot Test** | Starts the ApplicationContext and HTTP server on a random port. |
| **Spring Security Test** | MockMvc/opaqueToken fixtures for authorization-only tests. |
| **TestRestTemplate** or suitable HTTP client | Sends real HTTP requests to the Spring Boot test server. |
| **WireMock 3.x** | Mocks AS introspection with HTTP statuses, JSON, Basic auth, delays, and scenarios. |
| **Testcontainers** (optional) | Real DB/Redis for persistence/cache integration testing. |
| **Awaitility / fake Clock** (optional) | Tests eventual consistency or deadlines; prefer fake clock for unit TTLs. |
| **Staging gateway/AS test realm** | Proves TLS, routing, certificates, revocation, and secret rotation end-to-end. |

### Reference dependencies

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.wiremock:wiremock:3.9.2") // pinned illustrative version
}
```

**The WireMock version is illustrative only**, not claimed to be the latest. Align with your project's BOM, JDK, and dependency policies. Do not run Gradle during the documentation writing STEP; examples must be compiled/tested in a real application's pipeline.

### Clear test boundaries

```text
src/main/java/...:
    SecurityConfiguration
    AudienceTenantIntrospector
    OrderController
    OrderPolicy
    OrderRepository

src/test/java/...:
    OpaqueTokenEndToEndIT
    AudienceTenantIntrospectorTest
    OrderAuthorizationMvcTest

Test AS:
    WireMockServer dynamic port, test-only Basic credential
```

The layout is an **organizational suggestion**, not a requirement to create these files in STEP 4. Each `public` top-level Java class in the examples should live in its own source file when implemented.

## 5. Orders data model used as the test target

Instead of testing a Controller that returns `"hello"` for any active token, choose a resource with an authorization boundary:

| Order | Tenant | Owner subject | Amount |
|---|---|---|---:|
| `42` | `acme` | `user-17` | 125.000 VND |
| `43` | `acme` | `user-20` | 350.000 VND |
| `44` | `globex` | `user-17` | 210.000 VND |

An Acme token for user-17 can read `42` but **cannot read 43** (another user's) or **44** (another tenant's), even with the same `sub=user-17`. The token's `aud` field must be `api://orders`, `scope` must include `orders:read`, and issuer/tenant must match the contract.

### Test fixture without real PII

```json
{
  "active": true,
  "sub": "user-17",
  "iss": "https://login.example.test/realms/acme",
  "tenant_id": "acme",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "exp": 4102444800
}
```

`4102444800` is a year-2100 timestamp used strictly as a **"future expiration" fixture**, not a recommended lifetime for access tokens. Production tests should compute relative times via an injected `Clock`, avoiding far-future hardcoded expiries when testing duration policies.

## 6. Example Spring Security configuration for the Orders API

For E2E tests to actually test security, the security configuration must use real introspection rather than a mock principal by default.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> {}));

        return http.build();
    }
}
```

`opaqueToken(opaque -> {})` configures the opaque Resource Server with the corresponding bean/properties. In a multi-filter-chain app, a **catch-all deny chain** or policy for other routes is needed; this specific example declares no admin/public routes. Do not arbitrarily copy CSRF-disabling configs into browser apps using cookies/sessions.

### A separate audience/issuer/tenant verification layer

Spring Security knows how to call the AS, but **do not assume application properties like expected audience/tenant are automatically enforced**. You need a validator/decorator or AS contract clearly enforcing RS permissions. Tests must reject active tokens with the wrong `aud`.

## 7. Build an `OpaqueTokenIntrospector` with context validation

An example bean using Spring Security's `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` builder (check Javadoc for your actual version):

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfiguration {

    @Bean
    Clock securityClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            Clock securityClock) {

        OpaqueTokenIntrospector remote =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new AudienceTenantIntrospector(
            remote,
            "https://login.example.test/realms/acme",
            "acme",
            "api://orders",
            securityClock);
    }
}
```

In production, expected issuer/tenant/audience should come from **trusted configuration** and be validated at startup, never hardcoded from Client input. This example uses Acme solely to focus on one E2E slice; multi-tenant setups must have per-tenant AS routing and corresponding managers/introspectors.

### Signs of misconfigured tests

- Having `@MockBean OpaqueTokenIntrospector` in an "E2E" test while still claiming to test HTTP AS.
- Custom bean not picked up by the Spring Security chain due to another chain or wrong `@Qualifier`.
- Overriding the URI in test properties while the custom bean uses a hardcoded URI.
- WireMock stubbed with `active:true`, yet the app never sends a request due to a mock cache or permit-all fallback.
- Scopes placed directly into `SecurityContextHolder` during test setup, bypassing authentication.

## 8. Decorator verifying issuer, tenant, audience, and expiration

Example handling response metadata after the remote introspector confirms `active:true`. `iss`/`aud`/`tenant_id`/`exp` form a required profile **for the sample application**; not every field is mandatory in RFC 7662.

```java
import java.net.URI;
import java.net.URL;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceTenantIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedTenant;
    private final String expectedAudience;
    private final Clock clock;

    public AudienceTenantIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedTenant,
            String expectedAudience,
            Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedIssuer = Objects.requireNonNull(expectedIssuer);
        this.expectedTenant = Objects.requireNonNull(expectedTenant);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);

        Object rawIssuer = principal.getAttribute("iss");
        String issuer = rawIssuer instanceof URI uri
                ? uri.toString()
                : rawIssuer instanceof URL url
                    ? url.toExternalForm()
                    : rawIssuer instanceof String s ? s : null;

        Object tenant = principal.getAttribute("tenant_id");
        Object audience = principal.getAttribute("aud");
        Object expires = principal.getAttribute("exp");

        boolean audienceMatch =
                expectedAudience.equals(audience)
                || (audience instanceof Collection<?> values
                    && values.contains(expectedAudience));
        boolean contextMatch =
                expectedIssuer.equals(issuer)
                && expectedTenant.equals(tenant)
                && audienceMatch;

        Instant expiry = asInstant(expires);
        boolean notExpired = expiry != null
                && Instant.now(clock).isBefore(expiry);

        if (!contextMatch || !notExpired) {
            throw new BadOpaqueTokenException(
                "Access token is not valid for this resource");
        }
        return principal;
    }

    private static Instant asInstant(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        if (raw instanceof Number epochSeconds) {
            return Instant.ofEpochSecond(epochSeconds.longValue());
        }
        return null;
    }
}
```

**Limitations:** `Number.longValue()` assumes upstream validated types/bounds; a production protocol parser must check strict integers and guard against overflow values. If `SpringOpaqueTokenIntrospector` normalizes `iss` principal attributes to `URL` rather than `URI`/String, add an adapter tested against your exact version; **never remove the issuer check just to make tests pass**. Do not accept a missing `exp` when required by the profile, and never compare audiences by substring.

### Do not turn policy failures into AS `active:false`

The decorator throws `BadOpaqueTokenException` on wrong aud/tenant/expiry, which **does not prove the AS returned `active:false`**. If negative caching is used, **cache only strict AS inactive responses** per policy; do not cache every decorator exception as inactive across all RSes.

## 9. Build the OrderRepository fixture and domain policy

To test real permission checks, you need a service where a **valid Bearer scope with the wrong owner** is still rejected. The following in-memory repository example is for lesson use only, not a production database implementation:

```java
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Repository;

record OrderDto(UUID id, String tenantId,
                String ownerSubject, long amountCents) {}

@Repository
class OrderRepository {

    static final UUID ACME_ORDER_42 =
        UUID.fromString("00000000-0000-0000-0000-000000000042");
    static final UUID ACME_ORDER_43 =
        UUID.fromString("00000000-0000-0000-0000-000000000043");
    static final UUID GLOBEX_ORDER_44 =
        UUID.fromString("00000000-0000-0000-0000-000000000044");

    private final Map<UUID, OrderDto> rows = Map.of(
        ACME_ORDER_42,
            new OrderDto(ACME_ORDER_42, "acme", "user-17", 125_000),
        ACME_ORDER_43,
            new OrderDto(ACME_ORDER_43, "acme", "user-20", 350_000),
        GLOBEX_ORDER_44,
            new OrderDto(GLOBEX_ORDER_44, "globex", "user-17", 210_000)
    );

    Optional<OrderDto> findById(UUID id) {
        return Optional.ofNullable(rows.get(id));
    }

    boolean existsOwnedBy(UUID id, String tenant, String subject) {
        return findById(id).filter(row ->
            row.tenantId().equals(tenant)
                && row.ownerSubject().equals(subject)).isPresent();
    }
}
```

**Never take `tenantId`/`ownerSubject` from an HTTP body or `X-User` header** to grant permissions. They must come from the AS-verified principal. In production, predicates should sit directly in the **SQL query alongside tenant/ownership** or proper row-level security, rather than relying on a standalone lookup followed by an update in a separate transaction.

### Method policy

```java
import java.util.UUID;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

@Component("orderPolicy")
class OrderPolicy {
    private final OrderRepository repository;

    OrderPolicy(OrderRepository repository) {
        this.repository = repository;
    }

    public boolean canRead(Authentication authentication, UUID id) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }
        if (!(authentication.getPrincipal()
                instanceof OAuth2AuthenticatedPrincipal principal)) {
            return false;
        }
        Object tenant = principal.getAttribute("tenant_id");
        Object subject = principal.getAttribute("sub");
        if (!(tenant instanceof String tenantId)
                || !(subject instanceof String subjectId)) {
            return false;
        }
        return repository.existsOwnedBy(id, tenantId, subjectId);
    }
}
```

**Pattern designed to test BOLA/IDOR:** having `orders:read` does not mean permission to read all orders. After integration, `OrderPolicy` tests must prove the Acme subject can read 42 but cannot read 43/44.

## 10. Service and Controller operating after Spring authentication

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

@Service
class OrderQueryService {
    private final OrderRepository repository;

    OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@orderPolicy.canRead(authentication, #id)")
    public OrderDto getOrder(@P("id") UUID id) {
        return repository.findById(id)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

```java
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderQueryService service;

    OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderDto get(@PathVariable UUID id) {
        return service.getOrder(id);
    }
}
```

**Explanation:** HTTP rules require `SCOPE_orders:read`; `@PreAuthorize` on the method additionally requires ownership/tenant. `@EnableMethodSecurity` must be active and the service must be called via the Spring proxy, not self-invocation. Returning 403 for the wrong owner is one option; a privacy-focused API may return 404 to conceal record existence, requiring dedicated policy/error handler design and testing.

### E2E must verify execution order

```text
Untrusted HTTP request
    -> auth filter checks Bearer
    -> introspection active/aud/tenant/exp
    -> scope-based HTTP authorization
    -> method-level object policy
    -> repository read
    -> serialized response
```

**Never execute repository writes/events before authentication completes.** For GETs, there should be no mutation side effects; write-method tests will require spies/database assertions.

## 11. Test configuration using random ports

A test exercising the real HTTP stack should run with:

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
```

Compared to `webEnvironment=MOCK`, this starts Spring Boot's real **embedded HTTP server**; TestRestTemplate sends requests over TCP loopback. This is one step closer to production than MockMvc, though still with a mock AS and datastore fixtures.

### Two random ports

```text
Application under test:
    http://127.0.0.1:<random-application-port>

WireMock fake AS:
    http://127.0.0.1:<random-introspection-port>/introspect
```

Do not hardcode ports 8080/9090 and collide with other workers/CI jobs. Do not use `http://...` in production introspection; HTTPS and certificate verification must be tested by a dedicated staging/E2E suite.

## 12. Set up WireMock as an AS using `@DynamicPropertySource`

Example of a complete test class configuring the HTTP endpoint, with helpers for subsequent test cases:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

import com.github.tomakehurst.wiremock.WireMockServer;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class OpaqueTokenEndToEndIT {

    private static final WireMockServer AS =
        new WireMockServer(options().dynamicPort());

    static {
        AS.start();
    }

    private static final String RS_CLIENT_ID = "orders-rs-test";
    private static final String RS_CLIENT_SECRET = "test-secret-only";

    @Autowired
    TestRestTemplate http;

    @DynamicPropertySource
    static void configureAs(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> RS_CLIENT_ID);
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> RS_CLIENT_SECRET);
    }

    @BeforeEach
    void resetAs() {
        AS.resetAll();
    }

    @AfterAll
    static void shutdownAs() {
        AS.stop();
    }

    private String basicHeader() {
        String credentials = RS_CLIENT_ID + ":" + RS_CLIENT_SECRET;
        return "Basic " + Base64.getEncoder().encodeToString(
            credentials.getBytes(StandardCharsets.UTF_8));
    }

    private void stubToken(String testToken, String jsonResponse) {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withHeader("Authorization", equalTo(basicHeader()))
            .withHeader("Content-Type",
                containing("application/x-www-form-urlencoded"))
            .withRequestBody(containing("token=" + testToken))
            .willReturn(okJson(jsonResponse)));
    }
}
```

**Note:** the class above is a **test fixture skeleton**; the `@Test` methods in later sections are inserted into **the same class**, not run as separate Java files. `@AfterAll`/`@BeforeEach` help prevent WireMock state from prior tests. For parallel JUnit classes, isolate WireMock instances/test contexts to avoid colliding on a shared static server/scenarios. Spring test context caching also requires sensible lifecycle management.

### Why verify the Basic header?

The Basic header `orders-rs-test:test-secret-only` is the **RS's credential for introspection**. Any `client_id` returned by the AS in introspection JSON (if present) is typically the **OAuth Client that originally received the token**, distinct from this RS identity. If RS credentials are sent to the wrong AS/tenant, that is a security bug even if the final test HTTP status is 401.

### Token fixtures must be fake strings

```text
OPAQUE_ACTIVE_ACME_42
OPAQUE_INACTIVE_EXPIRED
OPAQUE_ACTIVE_NO_SCOPE
OPAQUE_ACTIVE_WRONG_AUD
```

Use literals safe for form encoding only; for production tokens with special characters, the HTTP adapter must properly **URL-encode form values**, never concatenating `"token="+rawToken` unescaped. Tests should also include tokens containing `+`, `/`, `=`, or non-ASCII characters per the AS profile if permitted.

## 13. HTTP client helper for sending Bearer tokens

Inside the test class from section 12, add:

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

private ResponseEntity<String> readOrder(
        String accessToken, String orderUuid) {
    HttpHeaders headers = new HttpHeaders();
    if (accessToken != null) {
        headers.setBearerAuth(accessToken);
    }

    return http.exchange(
        "/api/orders/" + orderUuid,
        HttpMethod.GET,
        new HttpEntity<Void>(headers),
        String.class);
}
```

`TestRestTemplate` on `RANDOM_PORT` sends requests to the running application. Never call `OrderController` directly, set `SecurityContextHolder` in tests, or use `opaqueToken()` fixtures on the E2E path.

### Helper to verify exact AS calls

```java
private void verifyIntrospectedOnce(String testToken) {
    AS.verify(1, postRequestedFor(urlEqualTo("/introspect"))
        .withHeader("Authorization", equalTo(basicHeader()))
        .withRequestBody(containing("token=" + testToken)));
}
```

**Separate call-count verification from status:** a request returning 401 may have called the wrong AS or called it unnecessarily multiple times. With an HTTP fake AS E2E test, **asserting the AS interaction** is vital evidence that Spring Security authentication actually ran.

## 14. E2E happy path: active token with valid scope and owner

Add test in `OpaqueTokenEndToEndIT`:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;

@Test
void validTokenCanReadItsOwnOrder() {
    stubToken("OPAQUE_ACTIVE_ACME_42", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_ACTIVE_ACME_42",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.OK, response.getStatusCode());
    assertNotNull(response.getBody());
    assertTrue(response.getBody().contains("acme"));
    assertTrue(response.getBody().contains("125000"));

    verifyIntrospectedOnce("OPAQUE_ACTIVE_ACME_42");
}
```

This test proves **from HTTP entry to data** on a single fixture. In production, parse response JSON with explicit schemas/fields rather than only `contains(...)`; the example is simplified to focus on the chain, while serializer tests should verify no sensitive fields leak.

### Things that still need separate testing

- Whether scope `orders:read` actually becomes authority `SCOPE_orders:read` through the adapter.
- Whether `exp` types/clock validator match the Spring version.
- Whether AS client authentication headers use Basic properly per contract.
- Whether form token request bodies are right after URL encoding.
- No logging of raw tokens/secrets.
- If using audience- or tenant-scoped AS metadata, clients cannot declare their own tenant in place of AS metadata.

## 15. E2E 401: missing access token

```java
@Test
void missingBearerTokenIsRejectedBeforeIntrospection() {
    var response = readOrder(
        null,
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());
    assertTrue(response.getHeaders().containsKey("WWW-Authenticate"));
    AS.verify(0, postRequestedFor(urlEqualTo("/introspect")));
}
```

**No token means no POST to the AS.** Not every 401 carries `error="invalid_token"`: RFC 6750 distinguishes **absent authentication information** from **credentials supplied but invalid**. The challenge may simply be `WWW-Authenticate: Bearer realm="..."`.

### Do not use `?access_token=...` to "fix" tests

Bearer via URL query/path easily leaks in logs/browser history/referrer and carries credential duplication risk. E2E tests should send Bearer via the `Authorization` header; you may add a negative test verifying the API **rejects query tokens** if configured for header-only.

## 16. E2E 401 `invalid_token`: AS returns `active:false`

```java
@Test
void inactiveTokenProducesBearerInvalidTokenChallenge() {
    stubToken("OPAQUE_INACTIVE_EXPIRED", """
        {"active":false}
        """);

    var response = readOrder(
        "OPAQUE_INACTIVE_EXPIRED",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());

    String challenge = response.getHeaders()
        .getFirst("WWW-Authenticate");
    assertNotNull(challenge);
    assertTrue(challenge.startsWith("Bearer"));
    assertTrue(challenge.contains("error=\"invalid_token\""));

    verifyIntrospectedOnce("OPAQUE_INACTIVE_EXPIRED");
}
```

**Java string note:** the header comparison assertion includes double quotes; in Java source, use escaped `\"` inside string literals. When copying into a project, verify compiler/test assertions against Java source rather than Markdown rendering.

**Regarding meaning:** the test proves **AS says inactive => RS returns Bearer invalid token**. It **does not prove the token actually expired**, because `active:false` can mean revoked, unknown, wrong AS, or caller not permitted to know about the token. Use honest error semantics.

## 17. E2E 403: active but missing scope

```java
@Test
void activeTokenWithoutOrdersScopeIsForbidden() {
    stubToken("OPAQUE_ACTIVE_NO_SCOPE", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "profile:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_ACTIVE_NO_SCOPE",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.FORBIDDEN, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_ACTIVE_NO_SCOPE");
}
```

Here the token **authenticated** and context passed, but lacks `SCOPE_orders:read`. Expected 403; with `BearerTokenAccessDeniedHandler`, `WWW-Authenticate` may contain `insufficient_scope` depending on Spring version/auth state. **Do not automatically refresh tokens or retry introspection** looking for broader scopes.

## 18. E2E wrong audience: `active:true` is not enough

An AS might recognize a token intended for the Payments API:

```java
@Test
void activePaymentsTokenCannotAccessOrders() {
    stubToken("OPAQUE_ACTIVE_WRONG_AUD", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://payments"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_ACTIVE_WRONG_AUD",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_ACTIVE_WRONG_AUD");
}
```

**Why 401 instead of 403 in this example?** `AudienceTenantIntrospector` treats a token with the wrong audience as an **invalid credential for this Resource Server** and throws `BadOpaqueTokenException`; authentication never succeeds. Another framework/policy may express the error differently, yet **must never grant access**.

### Variants that must be tested

| `aud` returned by AS | Expected audience | Expected behavior |
|---|---|---|
| `"api://orders"` | `api://orders` | Match. |
| `["api://orders"]` | `api://orders` | Match. |
| `["api://payments"]` | `api://orders` | Reject. |
| `"api://orders-admin"` | `api://orders` | Reject; do not use `startsWith`. |
| Missing `aud` field | Audience required | Reject. |
| `["api://orders","api://reports"]` | `api://orders` | Accept only if both AS and local policy allow multi-audience. |

**Do not use `X-Audience` from the request as the expected value**, and do not infer audience from scope instead of checking `aud` independently.

## 19. E2E wrong issuer or tenant

### Right issuer but wrong tenant

```java
@Test
void sameIssuerButWrongTenantIsRejected() {
    stubToken("OPAQUE_WRONG_TENANT", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "globex",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_WRONG_TENANT",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_WRONG_TENANT");
}
```

### Wrong issuer despite matching tenant

```java
@Test
void tokenFromWrongIssuerIsRejected() {
    stubToken("OPAQUE_WRONG_ISSUER", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/globex",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_WRONG_ISSUER",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_WRONG_ISSUER");
}
```

**Security boundary:** AS metadata is trustworthy only when the response arrives from a configured/trusted AS. A token from another AS must not be accepted merely because `sub`/`aud`/`scope` look similar. If an app supports multiple issuers, tests must confirm a token **is not sent to every AS to find one returning `active:true`**.

### RFC 7662's `iss` field is optional

In **RFC 7662**, `iss` is not required for every AS. The **example application** defines a profile requiring `iss`, `tenant_id`, `aud`, and `exp`, so tests with responses missing these fields must fail closed. Another deployment might rely on a **provenance contract from the authenticated AS endpoint** if `iss` is omitted, but must prove it with contract tests instead of filling issuer from the request.

## 20. E2E object-level authorization: same scope, different owner

User-17 in Acme has `orders:read` but must not read user-20's order 43:

```java
@Test
void activeTokenCannotReadAnotherUsersOrder() {
    stubToken("OPAQUE_ACTIVE_OWNERSHIP", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 4102444800
        }
        """);

    var response = readOrder(
        "OPAQUE_ACTIVE_OWNERSHIP",
        "00000000-0000-0000-0000-000000000043");

    assertEquals(HttpStatus.FORBIDDEN, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_ACTIVE_OWNERSHIP");
}
```

**This is an authorization failure, not an invalid token.** Introspection succeeded and the HTTP scope rule passed, but `@orderPolicy.canRead(...)` denied access because `ownerSubject` did not match. Do not allow a generic admin-like `scope` to override tenant/object policies automatically without an explicitly approved permission specification.

### Cross-tenant with identical `sub`

Acme token `sub=user-17` must not read Globex order 44 even though ownerSubject is also `user-17`. `OrderPolicy` compares **both tenantId and subject**, so test:

```java
var crossTenantResponse = readOrder(
    "OPAQUE_ACTIVE_OWNERSHIP",
    "00000000-0000-0000-0000-000000000044");

assertEquals(HttpStatus.FORBIDDEN,
    crossTenantResponse.getStatusCode());
```

In a test suite with caching, if reusing the same token across multiple requests, count AS calls per policy; do not assume `verifyIntrospectedOnce` holds after two requests unless cache/single-flight guarantees it.

## 21. E2E expired: verify epoch seconds and injected Clock

A token may be marked `active:true` by the AS yet carry an `exp` in the past; the Resource Server should not use a principal clearly expired under its profile.

```java
@Test
void activeResponseWithPastExpirationIsRejected() {
    stubToken("OPAQUE_PAST_EXP", """
        {
          "active": true,
          "iss": "https://login.example.test/realms/acme",
          "tenant_id": "acme",
          "sub": "user-17",
          "aud": ["api://orders"],
          "scope": "orders:read",
          "exp": 946684800
        }
        """);

    var response = readOrder(
        "OPAQUE_PAST_EXP",
        "00000000-0000-0000-0000-000000000042");

    assertEquals(HttpStatus.UNAUTHORIZED, response.getStatusCode());
    verifyIntrospectedOnce("OPAQUE_PAST_EXP");
}
```

`946684800` is year 2000 UTC, already past. However, **exact boundary tests** like `now = exp` should not rely on a live system clock; inject `Clock.fixed(...)` into the validator/test configuration.

### Clock boundary table

| `exp` | Clock on RS | Expected under zero-leeway policy |
|---|---|---|
| `2030-01-01T00:00:00Z` | `2029-12-31T23:59:59Z` | May be unexpired, still requires `active:true` and other policies. |
| `2030-01-01T00:00:00Z` | `2030-01-01T00:00:00Z` | Expired at boundary. |
| `2030-01-01T00:00:00Z` | `2030-01-01T00:00:01Z` | Expired. |

An AS may apply a different clock-skew policy; E2E tests must reflect the **AS-RS contract**, not arbitrarily extend token lifetimes by minutes because tests flake.

## 22. E2E JSON contract: Boolean `active` is mandatory

RFC 7662 specifies `active` as a Boolean. A response missing this field or using a string instead of a Boolean must not create an authenticated principal:

```json
{"active":"true"}
```

```json
{"scope":"orders:read","aud":["api://orders"]}
```

```json
{"active":null}
```

### Parameterized test idea

```java
@ParameterizedTest
@ValueSource(strings = {
    "{\"active\":\"true\"}",
    "{\"scope\":\"orders:read\"}",
    "{\"active\":null}"
})
void invalidIntrospectionSchemaNeverAuthenticates(String body) {
    // Requires JUnit params imports:
    // org.junit.jupiter.params.ParameterizedTest
    // org.junit.jupiter.params.provider.ValueSource
    AS.stubFor(post(urlEqualTo("/introspect"))
        .withRequestBody(containing("token=OPAQUE_BAD_SCHEMA"))
        .willReturn(okJson(body)));

    var result = readOrder(
        "OPAQUE_BAD_SCHEMA",
        "00000000-0000-0000-0000-000000000042");

    assertFalse(result.getStatusCode().is2xxSuccessful());
    // Must also assert no protected read/write side effects.
}
```

**Boundary:** some libraries may parse/normalize schemas in their own way. If strict type validation is a security profile requirement, test the **real HTTP adapter** or add a wrapper/validator to catch strings/`null`. Do not merely assert `assertFalse(2xx)` and ignore an unclassified 500; add assertions on **exception categories, logs, and dependency error response contracts**.

## 23. E2E Authorization Server rejecting Resource Server credentials

An AS may return **HTTP 401** due to wrong RS introspection client ID/secret:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
Content-Type: application/json

{"error":"invalid_client"}
```

Test an AS stub independent of the token:

```java
@Test
void asRejectingResourceServerCredentialFailsClosed() {
    AS.stubFor(post(urlEqualTo("/introspect"))
        .willReturn(aResponse().withStatus(401)
            .withHeader("WWW-Authenticate",
                "Basic realm=\"introspection\"")));

    var result = readOrder(
        "OPAQUE_ANY",
        "00000000-0000-0000-0000-000000000042");

    assertFalse(result.getStatusCode().is2xxSuccessful());
    AS.verify(1, postRequestedFor(urlEqualTo("/introspect")));
}
```

**Do not confuse:** AS HTTP 401 is an authentication failure of the **RS toward the AS**, not proof that the Client's token expired. The API may apply a **custom dependency-error mapping** (e.g., 503) so Clients do not needlessly refresh; Spring Security does not automatically guarantee status 503 in every configuration.

### Two checks never to skip

1. Test that the adapter **does not retry** AS HTTP 401 repeatedly with the same secret under retry policies.
2. Test that logs/error responses **do not expose the RS secret, raw token, or internal AS URI**; never forward the AS's `WWW-Authenticate: Basic` challenge to an OAuth Client calling Orders.

## 24. E2E AS timeout, 5xx, or malformed response

Failure modes to test separately:

```java
@Test
void asUnavailableDoesNotAllowProtectedOperation() {
    AS.stubFor(post(urlEqualTo("/introspect"))
        .willReturn(aResponse().withStatus(503)
            .withHeader("Content-Type", "application/json")
            .withBody("{\"error\":\"temporarily_unavailable\"}")));

    var result = readOrder(
        "OPAQUE_AS_UNAVAILABLE",
        "00000000-0000-0000-0000-000000000042");

    assertFalse(result.getStatusCode().is2xxSuccessful());
    // Add assertions for dependency classification, timeout budget,
    // zero business side effects and zero invalid-token cache inserts.
}
```

### Test timeout with a delayed mock AS

```java
AS.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("{\"active\":true}")
        .withFixedDelay(1_500)));
```

When HTTP client timeout is 300ms and total auth budget is 800ms, requests **must not hang up to 1,500ms**. **WireMock delay alone does not prove total deadlines**; configure timeouts on the HTTP adapter Spring uses, plus real guards/cancellation, then measure elapsed time with CI tolerance.

### Never turn 503 into `active:false`

```text
AS 503 or timeout
    -> no trusted token state available
    -> do NOT create OAuth2AuthenticatedPrincipal
    -> do NOT write "inactive" marker into cache
    -> fail closed with dependency classification
```

If Spring introspection exceptions map to HTTP 401, operations still need to distinguish this as an **AS failure** rather than Client expiration; if a dedicated HTTP 503 contract is desired, implement it at Spring Security filter-level exception handling and write integration tests.

## 25. E2E token revocation: active transitions to inactive

Do not only create an isolated `active:false` test; include a **lifecycle test**:

```mermaid
sequenceDiagram
    autonumber
    participant C as JUnit HTTP Client
    participant RS as Spring Orders API
    participant AS as WireMock AS
    C->>RS: GET /orders/42 with token A
    RS->>AS: introspect A
    AS-->>RS: active=true
    RS-->>C: 200
    Note over AS: Change stub/state: A revoked
    C->>RS: GET /orders/42 with token A
    RS->>AS: introspect A
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

### When the app does not cache introspection

In a test app **without a cache**, the second request must call the AS again; once the stub switches from active to inactive, it must be rejected.

### When the app has a positive cache

The second request may use a verified cache entry **still valid per policy**. When verifying revocation SLAs:

1. Record the timestamp of the latest introspection.
2. Switch the mock AS from active to inactive.
3. Advance the `Clock`/ticker or send an invalidation event via the real mechanism.
4. Verify the token is rejected **no later than the approved freshness budget**.
5. Do not use `Thread.sleep(30_000)` in TTL unit tests; use a fake ticker. HTTP staging E2E can measure propagation with real tolerance.

**Do not claim instant revocation** if caching/replica lag still leaves an accepted window in practice.

## 26. E2E cache tests must check AS call counts, freshness, and `no-store`

If the application has an introspection caching wrapper, a test should assert:

| Case | Client requests | Calls to AS | Result |
|---|---:|---:|---|
| No cache. | 2 with same active token. | Typically 2. | Both undergo policy validation. |
| Positive cache within TTL and AS permits. | 2 with same token. | Possibly 1. | Entry still fresh; object/DPoP proof still verified every request. |
| Positive cache past TTL. | 2 separated across expiration. | 2. | Re-introspect. |
| AS `Cache-Control: no-store`. | 2. | 2 if policy honors no-store. | Derived principal not stored. |
| AS `active:false`; negative caching off. | 2. | 2. | Denied twice, never turned active. |
| AS HTTP 503. | 1. | Per bounded retry policy. | Do not cache fake negative marker. |
| Cache within TTL yet `exp` passed. | Any. | Grant no access. | `exp` is a hard bound per profile. |

### Cache keys are also a security concern

A cache shared across multiple issuers/RSes/tenants must not key solely by raw token and ignore context. Tests must issue the **same token fixture** across two ASes/tenants and prove results do not collide. HMAC/keyed lookups reduce raw-token exposure in Redis keys/metrics, yet **do not replace namespace/authorization isolation**.

### Test races on revocation

```text
Attempt 1 (old): AS active=true, response delayed
Attempt 2 (new): AS active=false, response returns first

Wrong cache behavior:
    write INACTIVE
    then old delayed ACTIVE overwrites
    -> revoked token resurrected in cache
```

If the app performs concurrent retries, cache writes, or invalidation, it needs version/freshness monotonicity rules and race tests. A bare `active` boolean cannot resolve ordering; base design on AS decision time/revisions when a trusted contract exists, or avoid sharing caches under unsafe conditions.

## 27. Do not abuse `@WithMockUser` or `opaqueToken()` in E2E

Spring Security Test provides many helpers:

```java
// Authorization-only examples:
mockMvc.perform(get("/api/orders/42")
    .with(opaqueToken()
        .attributes(a -> {
            a.put("sub", "user-17");
            a.put("tenant_id", "acme");
            a.put("aud", java.util.List.of("api://orders"));
        })
        .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))));
```

These fixtures are great for fast testing of Controllers, method security, and object permissions. However:

- No AS HTTP call is made to test TLS/credentials/body.
- Does not verify `active:false` or real revoked-token propagation.
- Does not check whether the Spring opaque introspector bean is injected into the right chain.
- Does not verify handling of AS timeouts/invalid JSON.
- Does not verify reverse proxy/Gateway forwarding.

**Use alongside** real-Bearer-header HTTP integration tests, not as a replacement. A project with 500 MockMvc authorization tests can still fail in production due to a wrong introspection client secret or wrong AS URI.

## 28. HTTP write tests: zero side effects when authentication fails

Passing GET tests are insufficient to catch a dangerous bug: the Controller/service **writing to the DB or dispatching payment commands before permissions are checked**.

Real API example:

```http
POST /api/payments/00000000-0000-0000-0000-000000000042/refund HTTP/1.1
Authorization: Bearer OPAQUE_REFUND_TOKEN
Idempotency-Key: order-42-refund-001
Content-Type: application/json

{"reason":"duplicate_charge"}
```

To test this, the application fixture must declare a **Payments filter chain with audience `api://payments`**, scope `payments:refund`, and its own domain policy. Never use the GET-only `OrdersSecurityConfiguration` from section 6 and claim refund was tested: that route hits `denyAll` before reaching any Controller.

### Assertions for invalid tokens

```text
Arrange:
    AS stub returns {"active":false}
    payment ledger is empty
    payment gateway command spy has zero calls
    outbox table has zero pending refund events

Act:
    HTTP POST /api/payments/{id}/refund
    Authorization: Bearer OPAQUE_INACTIVE

Assert:
    401 Bearer invalid_token (or documented security error)
    AS introspection called once (unless policy has explicit retry)
    ledger row count remains zero
    gateway command spy invoked zero times
    outbox row count remains zero
```

### Assertions for active token missing scope

```text
AS: active=true, aud=payments, scope=payments:read
HTTP: POST /payments/{id}/refund

Expected:
    HTTP 403 insufficient_scope when appropriate
    zero side effects
    no retry with another token
```

### Why check SQL and outbox instead of only mocking the gateway?

An application might persist refund/outbox rows **before** calling an external provider. `verifyNoInteractions(paymentGateway)` can still pass even when the database was modified. With Testcontainers PostgreSQL or a database sandbox, assert **row counts, statuses, and transaction rollbacks**; if an asynchronous outbox consumer exists, test eventual delivery and idempotency separately.

## 29. Test HTTP Client idempotency and retries

When a Client receives `401 invalid_token`, it may refresh the token and retry an **appropriate** request. For state-mutating `POST`s, distinguish:

- **Authentication failure before business logic:** normally should have no side effects.
- **Gateway/Client timeout after business logic began:** the Client may not know whether the operation succeeded.
- **Retry after token refresh:** a new access token does not guarantee write operations should be auto-replayed without an idempotency contract.

### Testing with idempotency keys

```text
Given:
    Payment is authorized.
    First POST with Idempotency-Key K is processed,
    but HTTP response gets lost.

When:
    Client retries POST with SAME key K and same authorized actor.

Then:
    single refund ledger record
    single payment gateway instruction
    identical/canonical result returned according to API contract
    token/tenant/owner authorization still rechecked
```

**Never treat an idempotency key as proof of authentication.** The same key with a token from another tenant or unauthorized actor must also be rejected. Retries must not bypass Spring Security or tenant-bound authorization.

## 30. Gateway/reverse proxy: test trust boundaries via staging E2E

The actual path may look like:

```mermaid
flowchart LR
    C["Browser/BFF Client"] -->|"HTTPS + Bearer"| G["Gateway"]
    G -->|"trusted route/mTLS"| RS["Spring Orders RS"]
    RS -->|"mTLS/HTTPS + RS credential"| AS["Authorization Server"]
    RS --> DB[("Orders DB")]
```

Local WireMock tests from section 12 **do not check**:

- Whether the Gateway strips/downgrades the `Authorization` header.
- Whether `X-Forwarded-Host`/`X-Forwarded-Prefix` can be spoofed from the Internet and trusted by the backend.
- Whether AS hostnames/certificate trust and NetworkPolicies are correct.
- At which hop TLS terminates; how mTLS client certificates reach the backend.
- Whether Gateway retries on POST/GET multiply introspection attempts.
- Whether CORS exposes `WWW-Authenticate` to the right origin when browsers need it.
- Whether the backend accepts direct requests, bypassing the Gateway.

### Staging E2E negative test

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer OPAQUE_ACTIVE_ACME
X-Verified-User: admin
X-Verified-Tenant: globex
```

**Expectation:** the Gateway **strips or overwrites** untrusted identity assertion headers, and the backend relies exclusively on verified principals/tenants. Never allow tests to bypass permissions using Client-set headers.

### Never call the AS with a token in the URL

Introspection must use form POST per RFC 7662, never putting Bearer tokens in URL query strings or paths for "easy debugging". E2E log sanitizers must prove **URL access logs and metric labels contain no credentials**.

## 31. Multi-tenant/multi-AS: do not introspect tokens at every issuer

In SaaS, an RS may have an AS per tenant:

```text
Acme route:
    /t/acme/orders/**
    -> AS Acme
    -> RS credential acme-orders-rs

Globex route:
    /t/globex/orders/**
    -> AS Globex
    -> RS credential globex-orders-rs
```

Opaque tokens **do not necessarily carry a readable issuer**, so select the AS from the **trusted tenant/resource context** rather than reading a URL directly from `X-Issuer` or probing every endpoint.

### Testing with two WireMock AS servers

1. Stub AS Acme returning `active:true` for token A, and AS Globex returning `active:false` for A.
2. Send token A to Acme route; assert **only Acme AS** receives introspection.
3. Send A to Globex route; assert AS Globex handles it/token is denied; no fallback back to Acme AS.
4. Stand up a **trap AS** returning `active:true` for any token; assert **zero outbound requests** to the trap host.
5. Check the right RS/tenant `client-id`/`client-secret` at each AS.
6. One AS returning HTTP 401 due to a wrong secret: never try another AS and never let the request through.
7. Namespace cache/single-flight by `issuer, RS identity, tenant, audience, policy version` so AS A results are not reused at B.

### Egress-layer risk to test

An API returning HTTP 401 is **not sufficient** proof of safety: the token might already have been sent to an attacker's AS before the RS returned 401. Check **WireMock request journals, outbound host allowlists, TLS, and network egress**.

## 32. Sender-constrained tokens: DPoP/mTLS need dedicated suites

AS `active:true` does not guarantee access when a token is bound to a client key/certificate.

### DPoP (RFC 9449)

For DPoP, tests must verify:

- HTTP requests include `Authorization: DPoP ...` and a signed `DPoP` proof when required by the profile.
- Proof signature and public key thumbprint match `cnf.jkt` in introspection metadata.
- `htm`/`htu` bind to the right HTTP method/URL, canonicalized per trust boundary.
- `ath` binds to the received access token.
- `iat`/`jti`/nonce and replay cache prevent proof reuse.
- Active token with missing/invalid proof => request rejected.
- Introspection cache hits **do not skip** per-request proof validation.

**Do not assume Spring opaque-token configuration automatically verifies full DPoP** without integrating and testing appropriate filters/protocol handlers. AS/client/RS DPoP support is an extension that must be verified against RFC 9449 and your actual stack.

### mTLS-bound tokens (RFC 8705)

Tests must include a real client TLS certificate on the **OAuth Client->RS** hop, compare its thumbprint against `cnf["x5t#S256"]`, and deny on mismatch. **mTLS on RS->AS introspection is a different channel**: it authenticates the RS to the AS, not Client possession of the token-bound key.

### Test spoofed certificate headers

```http
X-Client-Cert: attacker-supplied-certificate
```

If the backend trusts this header from the Internet without an authenticated gateway assertion, that is a trust bug. Staging tests must send spoofed headers and prove token-bound resources are not unlocked.

## 33. Database/Redis via Testcontainers: when is it needed?

The local in-memory `OrderRepository` fixture suits testing routing/auth flows, but does not prove security isolation at the persistence layer.

### Add Testcontainers PostgreSQL when needed

Verify:

1. Real queries always enforce **tenant predicates**; identical subjects across two tenants cannot cross-read.
2. UPDATE/DELETE use atomic conditions, avoiding TOCTOU.
3. Transaction rollbacks when `@PreAuthorize` denies before mutation.
4. Async events/outbox rows are never emitted when authentication/authorization fails.
5. Container cleanup, test data isolation, and schema migration compatibility.

### Add Redis/Testcontainers when using an introspection cache

Verify:

1. Namespaced keys/no raw token exposure; HMAC key securely managed.
2. Positive TTL never exceeds `exp`/revocation SLA.
3. `Cache-Control: no-store` is never cached regardless of AS policy.
4. Cached `active:false` is distinguished from AS HTTP 401/429/503.
5. Same token across different AS/tenant/RS never cross-caches.
6. Redis down -> fail closed or introspect the AS within budget; no unbounded stale-positive usage.
7. Multiple RS nodes at scale -> revocation events/invalidation meet propagation windows.

**You do not need Redis in every test.** Maintain a dedicated contract/integration suite for caching and keep happy/deny E2E paths fast in CI.

## 34. Expiration, nbf, and time in E2E

Time is a common source of test flakiness:

```text
Access token exp: 2030-01-01T00:10:00Z
Client test starts: 2030-01-01T00:09:59.900Z
CI pauses: 500ms
Actual request reaches RS after exp
-> test sometimes 200, sometimes 401
```

### Three principles

1. Regular contract/authorization tests use expiries **far enough ahead not to flake**; avoid real tokens with lifetimes of a few seconds.
2. **Exact boundary** tests use `Clock.fixed(...)` or a fake ticker, never `Thread.sleep()` and guesswork.
3. **Replication/revocation propagation** tests in staging use elapsed-time tolerances and event tracing; do not turn them into fake deterministic unit tests.

### `nbf` constraints

`nbf` (*not before*) may be checked by the AS before returning `active`. If the RS profile requires checking `nbf` metadata in a local validator as well, test data types and boundaries just like `exp`. Never rely on a single `exp` check to replace the whole policy.

### Clock skew

NTP/host clock drift between AS/RS can trigger false denials or, if leeway is widened carelessly, extend access. Test drift per the **AS-RS contract**; do not recommend accepting tokens past `exp` by default just to reduce flaky tests.

## 35. Securing test data and logs

E2E tests frequently enable DEBUG, HTTP logging, and WireMock request journals. These tools can easily record credentials unintentionally.

### Data requiring redaction

- `Authorization: Bearer <token>` on Client->RS.
- `Authorization: Basic <RS client credentials>` on RS->AS.
- `token=<opaque-token>` in introspection POST forms.
- Refresh tokens if the suite covers BFF/Client grant flows.
- `sub`, email, username, tenant membership, and full principal attributes.
- `DPoP` proof/cert material if linkable or replayable/stealable.

### Assertions to automate

```text
Given:
    Test token "OPAQUE_SECRET_TEST_SENTINEL"
    RS secret "RS_SECRET_TEST_SENTINEL"

When:
    E2E makes one valid and one rejected request

Then:
    No application log / trace / exported metrics
      contains either sentinel
    Error response does not contain either sentinel
    Test diagnostics redact WireMock request body before publishing artifacts
```

**Use fake sentinels only.** WireMock's request journal may need the raw test token for verification, yet exported CI test artifacts must never distribute real values or reuse production credentials. Logs can be reset after each test with retention verified.

### Proper metrics

```text
introspection_outcome_total{
  resource="orders",
  outcome="active|inactive|timeout|protocol_error"
}
resource_authorization_total{
  outcome="allowed|scope_denied|object_denied"
}
```

Never place `sub`/raw tokens/request IDs (high cardinality) in metric labels. When the AS returns `active:false`, metrics should record `inactive_unspecified` unless an AS-verified reason exists; do not classify everything as expired.

## 36. Designing the CI pipeline for integration and E2E tests

You should not run full staging IAM/TLS/chaos suites on every developer file save, yet core **security invariants** must run consistently in CI.

| Suite | Suggested trigger | Contents | Fail criteria |
|---|---|---|---|
| **Unit security** | Every PR. | Audience/tenant/issuer/clock validators; role mapping; ownership rules. | Accepts wrong context or expired tokens. |
| **MockMvc authorization** | Every PR. | Routes/method-level scope/owner, 403/404 policy. | Authorization bypass. |
| **HTTP WireMock E2E slice** | Every PR. | Boot random port; Bearer header; introspection Basic; 200/401/403; AS errors. | Bad filter wiring, wrong AS request, or fail-open. |
| **Database integration** | Every PR changing data layer; nightly full suite. | Tenant row predicate, outbox/transaction. | Cross-tenant read/write or pre-auth side effect. |
| **Cache integration** | On cache/policy changes, nightly. | TTL, `exp`, revocation, `no-store`, Redis outage. | Revoked/expired token resurrected. |
| **Gateway/TLS staging E2E** | Before deploy / release candidate. | HTTPS/mTLS, forwarded headers, issuer routing, AS credential rotation. | Bad trust boundary/egress. |
| **Chaos/load/recovery** | Nightly/weekly staging with quota. | AS 503/timeout, connection pools, retry storms, cache stampede. | Auth fail-open, out-of-budget SLO breach. |

### Test naming and parallel execution

`OpaqueTokenEndToEndIT` may follow the `*IT` convention run by Maven Failsafe or a separate Gradle test suite; **naming a file does not automatically run it in every build system**. Configure actual test tasks/plugins. Avoid parallel suites sharing **one static WireMock port/scenario** and clobbering each other with `resetAll()`.

### CI dataset hygiene

- **Random yet deterministic token fixtures** per test, never real tokens.
- **Dedicated test AS credentials**, never reusing production secrets.
- **Random ports**, avoiding hardcoded collisions.
- **Isolated network**: fail if tests accidentally call a production issuer.
- **Controlled Timezone/Clock** for expiration tests.
- **Independent database transactions/resets** per test.
- **Container cleanup** when CI jobs are canceled/time out.
- **Log/artifact redaction** before uploading build results.

### Test results must be readable

Each failure should print **safe test context**:

```text
test_case=AS_INACTIVE_RETURNS_401
resource=orders
expected_status=401
actual_status=503
as_requests_expected=1
as_requests_actual=1
as_outcome=inactive
trace_id=test-trace-7d1
```

Never print raw tokens, Basic authorization headers, or full principal metadata. The fields above are **sample log output**, not a mandatory Spring Boot structure.

## 37. End-to-end integration test matrix for Spring Security

The cases below are categorized by layer. Some are tested in the **HTTP WireMock slice**, while others need **Testcontainers** or **staging E2E**. Never claim a test covers mTLS/Gateway simply because it boots `SpringBootTest`.

### Group A — Bearer HTTP, AS responses, and Spring authentication

| ID | Scenario | Priority scope | Expected |
|---|---|---|---|
| **S01** | GET missing Bearer token. | HTTP WireMock slice. | 401 Bearer challenge, 0 AS calls. |
| **S02** | Active Bearer with valid scope/aud/tenant/owner. | HTTP WireMock slice. | 200, 1 AS call, expected payload. |
| **S03** | Bearer `active:false`. | HTTP WireMock slice. | 401 invalid_token, 1 AS call, no principal. |
| **S04** | Bearer token with special characters needing form URL encoding. | HTTP adapter. | AS receives exact decoded token value, no query leak. |
| **S05** | Malformed `Authorization` header. | HTTP WireMock slice. | Deny and never introspect tokens unsafely. |
| **S06** | Client sends token via two methods in one request. | HTTP/Gateway. | Reject against Bearer policy. |
| **S07** | AS HTTP 200 `active:true` valid schema. | HTTP adapter. | Principal strictly from verified response. |
| **S08** | AS HTTP 200 `active:false`. | HTTP adapter. | No default retry on false; grant no access. |
| **S09** | AS HTTP 200 missing `active` field. | HTTP adapter. | Protocol error, unauthenticated. |
| **S10** | AS returns string `"active":"true"`. | HTTP adapter. | Never treat string as Boolean active. |
| **S11** | AS HTTP 200 non-JSON body. | HTTP adapter. | Fail closed, clear classification. |
| **S12** | AS returns `active:true` but missing `scope`. | HTTP/authorization. | 403 when route requires orders:read. |
| **S13** | AS returns space-delimited scope string. | HTTP/authorization. | Accurate `SCOPE_orders:read` mapping. |
| **S14** | AS `client_id` is OAuth Client, distinct from RS credential. | HTTP adapter. | Never confuse the two identities. |
| **S15** | AS returns unnecessary PII metadata. | Contract/privacy. | Never return/log PII through API. |
| **S16** | AS HTTP 401 due to wrong RS secret. | HTTP WireMock slice. | Fail closed; do not assert Client expired. |
| **S17** | AS HTTP 403 due to RS lacking introspection permission. | HTTP adapter. | Fail closed; do not auto-swap secrets to another RS. |
| **S18** | AS HTTP 429/503. | HTTP adapter. | Bounded policy, fail closed without verified result. |
| **S19** | AS timeout/read reset. | HTTP adapter. | Deadline/cancellation; no principal. |
| **S20** | AS returns redirect to host outside allowlist. | HTTP adapter. | Never send token/RS secret to unknown host. |

### Group B — Audience, issuer, scope, tenant, and object authorization

| ID | Scenario | Priority scope | Expected |
|---|---|---|---|
| **S21** | Active token aud Orders -> Orders route. | HTTP slice. | May 200 if other policies pass. |
| **S22** | Active token aud Payments -> Orders route. | HTTP slice. | 401/deny, forbid Orders read. |
| **S23** | `aud=api://orders-admin`. | Unit + HTTP slice. | No substring match with `api://orders`. |
| **S24** | `aud` missing when profile requires it. | HTTP slice. | Fail closed. |
| **S25** | `aud` is String or List. | Unit + HTTP slice. | Handle per schema/contract. |
| **S26** | Active token issuer differs from expected. | HTTP slice. | Deny, no token fishing. |
| **S27** | Issuer shares similar prefix with expected. | Unit. | Exact match, no startsWith. |
| **S28** | `iss` missing when app profile requires it. | HTTP slice. | Fail closed per contract. |
| **S29** | Acme tenant token reads Globex order. | HTTP+DB. | Zero cross-tenant data leakage. |
| **S30** | Two tenants share `sub=user-17`. | HTTP+DB. | Actor identity namespaced, no cross-owner leak. |
| **S31** | Active token with valid scope, order belongs to another user. | HTTP slice. | 403/404 per policy. |
| **S32** | Active token missing `orders:read`. | HTTP slice. | 403, no refresh/AS retries hunting for scope. |
| **S33** | `@PreAuthorize` disabled/self-invocation. | Spring integration. | Test must catch method-security bypass. |
| **S34** | Public/unknown route hits catch-all permitAll. | HTTP slice. | Test catches inadvertently public route. |
| **S35** | Multiple `SecurityFilterChain`s mis-match route. | Spring integration. | Right chain and `OpaqueTokenIntrospector` per RS. |
| **S36** | M2M token lacking end-user `sub`. | Domain policy. | Service principal rule or deny user-owned endpoint. |
| **S37** | Wrong owner/tenant yet DB already UPDATED. | HTTP+DB. | Fail test even if HTTP returned 403. |
| **S38** | Authorized user yet response leaks PII metadata. | Contract/privacy. | Response schema returns permitted fields only. |

### Group C — Time, caching, revocation, and concurrency

| ID | Scenario | Priority scope | Expected |
|---|---|---|---|
| **S39** | Token `exp` in the past while AS returns active. | Unit + HTTP slice. | Reject per app profile. |
| **S40** | `now=exp`. | Fake Clock unit. | Expired if zero-leeway policy. |
| **S41** | `exp` missing/wrong type. | HTTP adapter. | Never invent expiry; fail per contract. |
| **S42** | `nbf` in the future. | Unit/contract. | Reject early token per AS/RS policy. |
| **S43** | Active then AS switches inactive, no cache. | HTTP slice. | Subsequent request returns 401. |
| **S44** | Active then revoked within positive-cache TTL. | Cache integration. | Revoke->deny within freshness SLA. |
| **S45** | Cache hit after `exp`. | Cache integration. | Never resurrect expired token. |
| **S46** | AS `no-store`. | Cache integration. | Never persist response/derived metadata. |
| **S47** | Timeout written to negative cache. | Cache integration. | Test fails; dependency != inactive. |
| **S48** | Stale negative cache due to issuance replica lag. | Cache integration. | Short/zero TTL per contract; no prolonged false denials. |
| **S49** | 100 concurrent calls with same token. | Concurrency. | Single-flight if enabled, bounded AS calls. |
| **S50** | Cache key missing issuer/RS/audience/tenant. | Cache integration. | Catch cross-trust cache contamination. |
| **S51** | Recent inactive overwritten by delayed active response. | Race test. | Never resurrect revoked token. |
| **S52** | AS circuit OPEN, cache expired. | Fault injection. | Fail closed. |
| **S53** | AS 503 rises and HTTP retrier multiplies attempts endlessly. | Fault injection. | Bounded attempts/deadlines, backpressure. |
| **S54** | AS 401 converted into `invalid_token` and stale-cached. | Error semantics. | Distinguish AS caller auth/config failure. |

### Group D — Gateway, sender proof, side effects, and privacy

| ID | Scenario | Priority scope | Expected |
|---|---|---|---|
| **S55** | Gateway inadvertently strips `Authorization`. | Staging E2E. | 401/diagnostic, never fail open. |
| **S56** | Caller manually sets `X-Verified-Tenant`. | Staging E2E. | Gateway strips/overwrites, backend distrusts. |
| **S57** | Caller manually sets `X-Client-Cert`. | Staging mTLS. | Does not become verified client certificate. |
| **S58** | Active Bearer with missing/wrong DPoP proof. | DPoP suite. | Deny, no downgrade. |
| **S59** | mTLS-bound token using cert differing from `cnf`. | mTLS suite. | Deny. |
| **S60** | Token has Gateway aud but lacks backend aud. | Staging/authorization. | Never assume downstream validity. |
| **S61** | Acme token mistakenly sent to Globex AS. | Multi-AS HTTP test. | Catch wrong egress even if final API returns 401. |
| **S62** | POST refund with invalid token. | HTTP+DB/outbox. | Zero ledger/event/gateway side effects. |
| **S63** | POST refund 403 yet outbox event created. | HTTP+DB/outbox. | Security test fails. |
| **S64** | POST retried after ambiguous timeout without idempotency. | Client/Gateway E2E. | Never auto-double-refund. |
| **S65** | Client receives 401 Bearer invalid_token. | BFF/Client E2E. | Conditional refresh, new token, bounded retry. |
| **S66** | Client receives 403 insufficient_scope. | Client E2E. | No pointless refresh/loop. |
| **S67** | 20 concurrent requests refresh rotating token. | BFF concurrency. | Single-flight/atomic update per session. |
| **S68** | `WWW-Authenticate` stripped by Gateway. | Staging E2E. | Preserve challenge per API contract. |
| **S69** | CORS fails to expose headers needed by browser. | Browser E2E. | Proper allowed origin/expose, no careless wildcards. |
| **S70** | Logs/traces contain raw tokens/RS secrets. | Privacy test. | Redaction, no sensitive artifact uploads. |
| **S71** | Client puts access token in query/history. | HTTP/privacy. | API rejects or contract forbids, no leak. |
| **S72** | Gateway 504 timeout causes retry leading to duplicate mutation. | Staging E2E. | Idempotency and chain deadlines. |

### Mandatory smoke suite to block releases

Prioritize **S01–S03, S07–S10, S12–S13, S16, S18–S19, S22, S26, S29–S32, S39, S43, S45–S47, S55–S56, S61–S64, and S70**. These tests focus on **fail-open, cross-tenant/cross-audience, wrong AS, stale cache, credential leaks, and unauthorized side effects**.

No "pass count" replaces a threat model. Select tests based on your product's flows and risks; the matrix is a reference framework to update as topology/AS profiles evolve.

## 38. Runbook when an E2E Spring Security test fails

An `active:true` test expecting HTTP 200 that gets 401/403/500 must not be hastily "fixed" with `permitAll`. Pinpoint **which layer failed**:

```text
Client request sent with Bearer header?
    |
    +-- NO -> 401 before AS; test HTTP client/header setup.
    |
    +-- YES -> Did correct SecurityFilterChain match?
                    |
                    +-- NO -> matcher/order/wiring issue.
                    |
                    +-- YES -> Did WireMock see POST /introspect?
                                   |
                                   +-- NO -> wrong URI/bean/cache/filter bypass.
                                   |
                                   +-- YES -> Correct Basic credential/form?
                                                 |
                                                 +-- NO -> RS credentials/encoding.
                                                 |
                                                 +-- YES -> active/claims shape?
                                                              |
                                                              +-- INVALID -> AS schema/validator.
                                                              |
                                                              +-- VALID -> aud/scope/tenant/owner?
                                                                             |
                                                                             +-- DENIED -> policy.
                                                                             |
                                                                             +-- ALLOWED -> Controller/DB.
```

### Case 1: WireMock receives 0 requests

Check:

- Does the request carry `Authorization: Bearer`?
- Does a `SecurityFilterChain` match the real URL? Is `@Order` right?
- Which `OpaqueTokenIntrospector` bean is injected?
- Was the `@DynamicPropertySource` URI bound before the Spring context built the bean?
- Is the test using `opaqueToken()`/`@WithMockUser` instead of sending a real Bearer token?
- Is there a valid policy cache hit avoiding an AS call?
- Did another auto-configuration override the custom introspector?

**Never arbitrarily add `SecurityContextHolder.setAuthentication(...)` to force a 200:** that bypasses the very path under test.

### Case 2: WireMock receives requests, but the AS stub does not match

Check:

- Does `POST /introspect` path/method differ from `/oauth2/introspect`?
- Is the form body properly URL-encoded, especially if the token contains special characters?
- Does `Authorization: Basic` match the test RS credentials?
- Does `Content-Type` include a charset while the stub matches too strictly?
- Does the mock AS return JSON with a Boolean `active` and `Content-Type: application/json`?
- Was the stub wiped by `resetAll()` from a test running in parallel?
- Was the static WireMock server stopped due to test context caching/parallel lifecycles?

Avoid dumping the full request journal to CI output; it may contain fake sentinels and, in a misconfigured environment, real secrets. Print only **redacted request path, method, header presence, and body field names**.

### Case 3: AS active yet HTTP 401

Check:

- Do `iss`, `tenant_id`, `aud`, `exp` satisfy the required profile?
- Did the Spring adapter normalize `iss` to `String`, `URI`, or `URL`?
- Did `exp` parse to `Instant` or `Number`, and is code casting incorrectly?
- Is the test fixture `exp` already in the past?
- Did the AS return `active:true` while another validator threw `BadOpaqueTokenException`?
- Did a multi-tenant manager select the wrong AS/tenant profile?

**Never disable issuer/audience/tenant checks to turn a test green.** Fix the fixture/adapter per the approved metadata contract.

### Case 4: AS active, valid scope, yet HTTP 403

Check:

- Did scope `orders:read` map cleanly to `SCOPE_orders:read`?
- Is another HTTP rule gating the route with a different `ROLE_*`?
- Is `@PreAuthorize` enabled and actually reading `#id` properly?
- Does `OrderPolicy` validate `sub` and `tenant_id` accurately?
- Which user/tenant owns the order fixture?
- Does any CSRF/session rule affect that specific HTTP method?
- Did an access denied handler respond before reaching the Controller?

For object-denied, **403 may be the right outcome**, not an authentication bug. E2E assertions must follow acceptance criteria rather than forcing every active token to 200.

### Case 5: AS outage makes API return 401 like an expired token

Inspect the exception taxonomy across HTTP client/Introspector/AuthenticationProvider/EntryPoint. **AS HTTP 401** may indicate wrong RS credentials; **AS timeout/503** does not prove an inactive token. If the API contract requires 503 for dependency failures, write a custom filter-level handler and test it; **never return a successful principal** just to avoid 401.

### Case 6: Tests pass locally but flake in CI

- Hardcoded port collisions or shared WireMock state.
- Order dependency due to faulty `@BeforeEach` resets/parallel execution.
- Token `exp` too close to current time.
- Unbounded network timeouts; CI is slower than local.
- `Thread.sleep` instead of fake clock or condition synchronization.
- DB container not ready or polluted by another test.
- Cached context reusing a stopped AS instance.
- Staging CORS/Gateway routes mutating while the suite runs.

**Never "fix" flakiness by endlessly retrying the whole integration test:** it can mask races or hide broken isolation. Classify root causes, isolate fixtures, and use deterministic time.

## 39. Anti-patterns making E2E security tests falsely safe

| Anti-pattern | Problem | Fix |
|---|---|---|
| Using `@WithMockUser` as the entire "opaque E2E". | Never hits HTTP introspection. | Use real Bearer header + WireMock AS + random-port app. |
| `opaqueToken()` MockMvc while claiming AS credentials work. | Helper usually bypasses AS. | Test real filter/provider/HTTP adapter separately. |
| Stubbing `OpaqueTokenIntrospector` to always return a principal. | Invalid tokens/AS outages go untested. | Test active:false, AS HTTP errors, and bad schemas. |
| Test filter chain uses `permitAll` to cut setup work. | Real authn/authz disappears. | Keep security config identical to production. |
| Tests only assert 200 for active tokens. | Misses scope/audience/owner checks. | Add negative tests matching policy. |
| Treating AS `active:true` as access to every API. | Confused deputy, token audience bypass. | Exact aud/issuer/tenant + object ownership. |
| One mock AS shares the same client secret for all RSes. | Misses wrong introspection identity. | Per-RS credential/allowlist tests. |
| Sending introspection tokens in URL query. | Leaks in logs/history/referrer. | Form POST + right-direction Authorization header. |
| Stub ignores Basic header. | Tests pass even with wrong RS credentials. | WireMock request matching/verification. |
| Asserting final 401 without checking outbound AS host. | Token might have leaked to attacker AS first. | Verify host/port/requests and egress policy. |
| Stubbing AS timeout as `{"active":false}`. | Masks infrastructure failures as invalid tokens. | Use real timeout/503 fault injection. |
| AS error returns a default principal. | **Fail-open authentication**. | Assert 0 business effects and no authenticated principal. |
| Negative-caching every `BadOpaqueTokenException`. | Wrong aud/timeout treated as AS inactive, false denial. | Cache strict `active:false` per AS contract. |
| Positive cache uses unbounded `expireAfterAccess`. | Token outlives `exp`/revocation. | Absolute TTL/freshness and invalidation. |
| Hardcoding `exp=now+1s` in general CI tests. | Flakes on slow hosts. | Fake Clock/dedicated boundary suite. |
| Relying on `Thread.sleep` to test revocation/caches. | Slow/flaky, non-reproducible races. | Fake ticker/controlled scenarios. |
| Testing HTTP GET E2E and concluding writes are safe. | Misses mutation side effects. | POST/UPDATE + DB/outbox assertions. |
| Returning 403 after a business event already fired. | Right status yet damage occurred. | Assert zero side effects and auth-first ordering. |
| Mocking only the payment gateway without checking DB/outbox. | DB mutations may still persist. | DB/testcontainers assertions and outbox checks. |
| First `SecurityFilterChain` matches every route. | Later chains never run; wrong RS introspector. | `@Order`/`securityMatcher` E2E route matrix. |
| Letting CI tests call the production AS. | Secret exposure, unintended load. | Isolated fake AS/test realm + egress deny. |
| Trusting Client `X-Verified-User`. | Identity spoofing. | Gateway sanitization/mTLS/trusted assertions. |
| Treating RS->AS mTLS as Client->RS proof. | Leaves sender-bound token unchecked. | Test both TLS hops separately. |
| Skipping DPoP proof checks on cache hits. | Proof replay. | Per-request DPoP validation. |
| Token strings/AS secrets in CI logs. | Credential exposure. | Fake sentinels + redaction + artifact controls. |
| Calling WireMock tests full production IAM E2E. | Misstated evidence scope. | Label HTTP slice vs. full staging E2E clearly. |

## 40. Implementation checklist and review questions

Before finalizing an E2E suite for Spring Security opaque tokens:

1. **Define test boundaries:** real HTTP app server, WireMock AS, DB/Redis fixtures, or full staging stack; never blur them together.
2. **Send real `Authorization: Bearer`**, not pre-built `SecurityContext` in suites meant to test introspection.
3. **Boot Spring Boot on a random port** to test real HTTP/filter routing.
4. **Bind WireMock AS dynamic port** via `@DynamicPropertySource` into the active bean/property.
5. **Verify `POST /introspect`** with form token, `Content-Type`, and accurate RS credentials; never put raw tokens in URLs.
6. **Verify 200 active** only when issuer/audience/tenant/scope/exp and object ownership all pass.
7. **Verify `active:false` -> 401 Bearer invalid_token** without creating an authenticated principal.
8. **Verify missing Bearer -> 401** with 0 outbound AS calls.
9. **Verify missing scope -> 403**, without turning into invalid token or endless token refreshes.
10. **Verify wrong audience/issuer/tenant**, even with AS `active:true` and missing/mistyped metadata fields.
11. **Verify object ownership/tenant** at method/database layers, not solely HTTP route scopes.
12. **Verify AS 401/403/429/503/timeout**, failing closed and separating RS credential errors from Client inactive tokens.
13. **Verify strict JSON Boolean `active`**, rejecting `"true"` strings as valid.
14. **Verify clock boundaries** with injected `Clock` and `exp/nbf` profile metadata.
15. **Verify cache TTL/no-store/revocation**, avoiding stale positives or timeout negative caching.
16. **Verify concurrency/single-flight/retries** if enabled; enforce bounded attempts and deadlines.
17. **Verify multi-RS/multi-AS egress:** right issuer/client secret, 0 calls to unauthorized ASes.
18. **Verify Gateway headers and TLS** in staging; never treat local HTTP WireMock loopback as proof of production mTLS.
19. **Verify DPoP/mTLS sender proofs** per profile; active introspection never replaces proof validation.
20. **Verify POST side effects:** zero DB/outbox/downstream commands on auth/authorization failure.
21. **Verify Client/BFF refresh** separately from RS introspection; handle `invalid_grant`, refresh rotation, and idempotency.
22. **Verify HTTP response bodies/challenges/privacy**, never logging raw tokens, RS secrets, or full PII.
23. **Run security-critical tests in CI**, staging E2E before release; isolate version/port/clock/stub state to avoid flakiness.
24. **Document untested limits:** real production AS configs, network egress, secret rotation, replica lag, auth SLOs, browser CORS.

### Review questions

**1. Why isn't `mockMvc.perform(...with(opaqueToken()))` enough to be called introspection E2E?**  
Because the helper constructs a pre-verified authentication **without sending a POST to the AS**. It tests app authorization well, yet skips URI, RS credentials, schema, timeouts, and `active:false`.

**2. Does an RS HTTP 200 prove the token was authenticated?**  
Not by itself. You must verify **WireMock actually received the introspection POST with proper credentials**, token context passed, policy passed, and the controller returned only permitted data.

**3. When the AS returns `{"active":false}`, how should the Spring Resource Server handle it?**  
Reject the credential, typically **401 Bearer `invalid_token`**. Never assume "expired token" because it may be revoked/unknown or invisible to that introspection caller.

**4. Can an `active:true` token with `aud=api://payments` GET Orders?**  
No. `active:true` is necessary but insufficient; the Resource Server must enforce exact audience per contract and reject mismatches.

**5. Does the same `sub=user-17` in Acme and Globex have rights to the same order?**  
No. Subjects need issuer/tenant namespacing; data access depends on **verified tenant + owner** and explicit policy, not `sub` alone.

**6. Does an AS HTTP 401 during introspection prove the user's access token is invalid?**  
No. It may mean **wrong RS Basic credentials**. E2E tests must fail closed and classify it as a config/dependency error rather than conflating it with `active:false`.

**7. If WireMock receives zero requests, where does the fault lie?**  
Possible causes: missing Bearer header, unmatched filter chain, uninjected custom introspector, mock auth in the test, misbound URI, or valid cache hit. Never rush to patch it with `permitAll`.

**8. Why check the database and outbox for 403 requests?**  
Because the HTTP status can be right while business logic already wrote data or emitted events before authorization. Tests must prove **zero side effects**.

**9. How do you accurately test `now=exp`?**  
Use `Clock.fixed(...)`/fake tickers inside validators or caches; avoid the system clock and `Thread.sleep` near boundaries.

**10. Do local WireMock tests prove Gateway mTLS is secure?**  
No. You need staging E2E with TLS/cert/trust boundaries and spoofed header tests. Local HTTP fake AS covers application HTTP integration only.

**11. Can an active token with an invalid DPoP proof be authorized?**  
No, if required by the sender-constrained profile. The token must be active **and** carry a valid proof/key binding on the current request.

**12. Why must tests assert AS outbound request counts?**  
Because tokens may be sent multiple times or to the wrong issuer even when the final response is 401. Tests must catch token exfiltration, retry storms, and wrong-AS routing.

**13. What happens if the AS revokes a token after the RS caches it as active?**  
Behavior depends on the cache freshness contract. Tests must verify **revoke->deny stays within SLA**, never claiming instant effect while positive caching exists.

**14. What kinds of assertions does a solid E2E suite require?**  
At minimum: HTTP status and `WWW-Authenticate`, AS URI/request body/credentials/call count, principal/authorities/audience/tenant, returned data, cache/clock behavior, and **zero side effects** on denials.

**Core takeaway:** **Spring Security opaque-token end-to-end integration tests must traverse the real authentication path** instead of injecting mock `Authentication`: **HTTP Bearer -> filter chain -> HTTP introspection to AS -> active/audience/issuer/tenant/exp checks -> scope and object-level authorization -> Controller/DB -> HTTP response**. Testing must prove both sides: valid requests succeed **within scope**, while inactive tokens, wrong audiences, missing scopes, wrong owners, or AS outages **never grant access**. Combining HTTP WireMock slices, persistence/cache integration, and staging E2E while observing **AS calls, credentials, deadlines, caches, and side effects** uncovers flaws invisible to pure unit tests.

### References

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — SecurityFilterChain Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — MockMvc OAuth2 Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html)
- [WireMock — Stubbing and Verifying](https://wiremock.org/docs/stubbing/)
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/)
- [Testcontainers — Java](https://java.testcontainers.org/)
