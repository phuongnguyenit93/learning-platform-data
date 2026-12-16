# Testing the Security Filter Chain with Real Requests

> **Chapter:** Authentication and Authorization  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson uses JUnit, Spring TestContext, Spring Security, Testcontainers, fixtures, transactions, and data isolation to verify security through CI-reproducible requests.

## Learning Objectives

After this lesson, you can:

1. Explain the path of a **real HTTP request** through servlet filters, `DelegatingFilterProxy`, `FilterChainProxy`, `SecurityFilterChain`, and controllers; distinguish **authentication** from **authorization**.
2. Identify the exact **selected filter chain** when an application has multiple `SecurityFilterChain` beans, avoiding endpoints falling outside `securityMatcher` or overly broad rules.
3. Write `@SpringBootTest(RANDOM_PORT)` integration tests that send requests over a real socket, without using `@WithMockUser` to pretend a token was decoded.
4. Test a **genuinely signed** JWT verified by `JwtDecoder` for signature, issuer, audience, and expiration; distinguish `401 Unauthorized` from `403 Forbidden`.
5. Test **scopes/authorities**, owner-based data access, and verify that unauthorized actions are blocked **before writing to PostgreSQL**.
6. Know when `MockMvc` with filters is sufficient and when a real HTTP server is required; understand the exact limits of `with(jwt())`, `@WithMockUser`, and `addFilters=false`.
7. Analyze CSRF, CORS preflight, sessions/cookies, filter ordering, error handlers, method security, actuators, and conditional `permitAll` paths.
8. Design safe test fixtures, test tokens, logs, and cleanup so suites do not leak state when run in parallel in CI.

## 1. Why Is Testing Only the Controller Not Enough?

Suppose an API lets learners create and view orders:

```text
POST /api/orders                 -> requires scope orders.write
GET  /api/orders/{orderId}       -> requires scope orders.read
GET  /api/orders/{orderId}       -> can only view own orders
```

A test calling directly:

```java
OrderView result = orderController.create(body, fakePrincipal);
assertThat(result.status()).isEqualTo("CREATED");
```

does not route the request through the servlet filter chain. That test can stay green even if production accidentally:

- Dropped `oauth2ResourceServer(...).jwt(...)`.
- Left `/api/orders` outside every security chain or misconfigured the matcher.
- Allowed any user with a token to read someone else's order.
- Checked only that a JWT exists without validating signature/issuer/audience.
- Misconfigured scopes so a read-only account can call POST.
- Returned 200/500 instead of 401/403 when blocked, leaking information about unowned resources.
- Wrote to the database before checking permissions.

**The security filter chain is part of system behavior.** To prove it is enforced on the HTTP path, send requests through an entry point that actually runs the filters, and verify both the response and **unintended side effects**.

## 2. What Does a Request Pass Through?

In a Servlet application with Spring MVC and Spring Security 6, the general flow is:

```mermaid
sequenceDiagram
    participant Client as HTTP client / JUnit
    participant Servlet as Servlet container
    participant Proxy as DelegatingFilterProxy
    participant FCP as FilterChainProxy
    participant Chain as SecurityFilterChain
    participant MVC as DispatcherServlet
    participant Service as OrderService
    participant DB as PostgreSQL
    Client->>Servlet: POST /api/orders + Bearer token
    Servlet->>Proxy: Servlet Filter invocation
    Proxy->>FCP: springSecurityFilterChain
    FCP->>FCP: Select first chain matching securityMatcher
    FCP->>Chain: Configured security filters
    Note over Chain: Parse Bearer + verify JWT<br/>set SecurityContext, authorize
    alt Missing/invalid token or insufficient permission
        Chain-->>Client: 401 or 403
    else Permitted at HTTP layer
        Chain->>MVC: Continue filter chain
        MVC->>Service: Controller/service
        Service->>DB: SQL inside transaction
        DB-->>Service: Result / commit
        Service-->>Client: 201 + JSON
    end
```

Actual filter names vary by application type, Spring Security version, and authentication mechanism. For a Bearer/JWT resource server, you may encounter:

- `SecurityContextHolderFilter`: manages the security context across the request.
- `BearerTokenAuthenticationFilter`: extracts the Bearer token and passes it to the authentication manager/decoder.
- `ExceptionTranslationFilter`: translates certain authentication/authorization exceptions into HTTP responses per policy.
- `AuthorizationFilter`: enforces HTTP-level rules after authentication is resolved.
- Filters related to headers, CORS, CSRF, sessions, and anonymous authentication depending on configuration.

**Do not rely on a fixed absolute ordering diagram** to guess behavior: which filter chain is selected, which filters are active, and where custom filters sit are things you must verify in the specific application.

### 2.1. Authentication and authorization are different

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Which principal does the request represent and is the proof valid? | Valid JWT signature, unexpired, trusted issuer/audience |
| **Authorization at HTTP boundary** | Can this principal call this path/method? | `SCOPE_orders.write` allowed to POST `/api/orders` |
| **Authorization at domain/resource** | Does the principal have rights to the specific resource/data? | Order's `owner_sub` matches `sub` in JWT |
| **Business validation** | Even if authorized, does the action follow business rules? | `quantity > 0`, sufficient stock, non-duplicate request |
| **Persistence/side effect** | If denied, did data genuinely remain unchanged? | No order/outbox INSERT, no payment provider call |

A request with a valid JWT can still be rejected. "Authenticated" does **not** mean "permitted to do everything."

### 2.2. 401, 403, and 404 should be tested against the contract

| Request | Common expected result | Interpretation |
| --- | --- | --- |
| No Bearer token on protected endpoint | **401** | Principal not authenticated |
| JWT with invalid format/signature/issuer/audience or expired | **401** | Invalid authentication |
| Valid token lacking scope for the operation | **403** | Authenticated but insufficient permissions |
| Valid token and scope, but resource belongs to another user | **403 or 404** per policy | Domain authorization denies access |
| Valid token, right permissions, valid data | 200/201/... per API | Passes security layers |
| Valid token but invalid business input | 400/409/... per API | Do not conflate business errors with authentication |

In a standard resource server, a 401 response typically includes a `WWW-Authenticate: Bearer` header; exact error details may vary by implementation and configuration. Do not write tests coupled to verbatim error descriptions unless they are part of a published contract. Avoid returning tokens, stack traces, or sensitive details in error bodies.

## 3. "Real Requests" Have Multiple Levels

| Execution style | Runs real filter chain? | Real HTTP socket? | Good for testing |
| --- | --- | --- | --- |
| Direct controller method call | No | No | Controller/unit logic |
| `@WithMockUser` in a test method calling a service | No HTTP filters | No | Method security and in-JVM `SecurityContext` if configured |
| `MockMvc` with registered filters | **Can have** real filters | No | Servlet/Spring Security/MVC inside mock request pipeline |
| `MockMvc` + `with(jwt())` | May run authorization filters, but JWT decoder is **bypassed** for synthetic token | No | Scope/authority rules, not signature/issuer validation |
| `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate` | **Yes**, if security is registered properly | **Yes** | Client → socket → servlet filters → controller → service → DB |
| Live app + HTTP IdP/JWKS stub | Yes | Yes at built boundaries | Network token/JWKS handling, key refresh, caching, IdP errors |
| Staging/sandbox with real IdP | Yes | Yes, over real TLS/network | Operational conditions, IAM, and real provider behavior |

**Key point:** `@SpringBootTest` does not automatically guarantee the security chain is properly enabled. Application configuration can omit security filters, apply a wrong matcher, or accidentally leave `permitAll` in a test profile. Therefore, tests must include **negative cases**: requests missing a token, carrying bad tokens, and lacking permissions **must be blocked**.

### 3.1. `@WithMockUser` does not cross an HTTP port

`@WithMockUser` normally places authentication into the **test thread's** `SecurityContext`. With `RANDOM_PORT`, the HTTP server processes requests in a separate thread/connection. The test method's `SecurityContext` does not "fly" across the socket automatically.

Thus:

```java
@WithMockUser(username = "alice", authorities = "SCOPE_orders.write")
@Test
void example() {
    // Does not automatically add a Bearer header when calling TestRestTemplate.
}
```

does not substitute for a real request's `Authorization` header. If the protected endpoint returns 401, that may actually be the right behavior.

### 3.2. What does `MockMvc.with(jwt())` test and not test?

`SecurityMockMvcRequestPostProcessors.jwt()` creates or supplies a `JwtAuthenticationToken` for a mock request, convenient for testing rules:

```java
mockMvc.perform(post("/api/orders")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.write")))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
                {"requestId":"...","sku":"BOOK-1","quantity":1}
                """))
    .andExpect(status().isCreated());
```

This is a **MockMvc-level illustration** requiring proper imports, configuration, and fixtures. `with(jwt())` does not pass a signed JWT string through `BearerTokenAuthenticationFilter` like real HTTP, nor does it prove `JwtDecoder` verifies signature/issuer/audience. `with(csrf())` is only needed when CSRF is enabled for the request; do not apply it mechanically to a bearer-only API that safely disables CSRF.

To test a **real JWT**, issue a test token signed with a private key in the test context and send it via `Authorization: Bearer ...`.

## 4. Security Configuration of the Sample Application

### 4.1. Business contract

Suppose the Spring Boot Servlet API uses:

- `POST /api/orders`: requires a valid JWT with scope `orders.write`. On success, creates a new order for the token's `sub` and returns 201.
- `GET /api/orders/{id}`: requires scope `orders.read`. Only the principal who owns the order may read it.
- Other `/api/**` paths: denied unless explicitly specified.
- Paths outside `/api/**`: also denied by default in this example so unintended endpoints are not exposed.
- The application accepts Bearer tokens in `Authorization` and **does not use cookies/sessions as credentials for this API**.
- PostgreSQL is the real data store; migrations create tables before tests run.

This is an **illustrative contract**, not a universal product policy. Adjust security, scopes, URLs, error masking, CSRF/CORS, health checks, and business rules to fit your project.

### 4.2. `SecurityFilterChain`: path selection and HTTP method rules

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Valid only for Bearer-only APIs that do not rely on cookies
            // or browser-attached ambient credentials.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

**Why two chains?**

- `securityMatcher("/api/**")` on chain 1 decides **whether that chain is selected** for the request.
- `requestMatchers(...)` **inside the chain** only decides authorization for requests that entered that chain.
- `FilterChainProxy` picks the **first matching chain**; it does not merge filters across chains.
- Fallback chain 2 ensures paths outside `/api/**` **are not left unprotected** in this example.

**Operational note:** The deny-all fallback intentionally blocks health/readiness, actuator, and static resources. A production application may permit certain necessary endpoints per policy, but must define them explicitly and test them to avoid overly broad `permitAll`. If the application already defines multiple chains, review all `@Order` values and matchers thoroughly.

### 4.3. Scope mapping

A Spring Security resource server with default JWT configuration typically uses `JwtGrantedAuthoritiesConverter` to read scopes from the `scope` or `scp` claim and prepend `SCOPE_`:

```text
JWT claim: "scope": "orders.read orders.write"
              -> authorities:
                 SCOPE_orders.read
                 SCOPE_orders.write
```

If the real provider uses another claim (such as `roles` or `permissions`) or a different scope format, configure a matching `JwtAuthenticationConverter`. Never customize a converter while writing tests with a claim format absent from production tokens.

A common mistake: the JWT has `scope=orders.write`, yet the rule checks `ROLE_ADMIN` or `orders.write` without the prefix. Tests should use **real token claims** and assert `401`/`403` properly instead of passing authorities directly via `@WithMockUser` and skipping the mapping.

### 4.4. CSRF must follow the credential mechanism

In this example, the API only accepts Bearer tokens explicitly sent in headers, using no session cookies or browser-attached credentials. Therefore, the example **intentionally** disables CSRF for this chain.

Never conclude "stateless = always safe to disable CSRF." If the app uses cookies, browser-cached Basic auth, session-based login, or mixed credentials, the CSRF threat model differs. When CSRF is required, tests must verify POST without a CSRF token gets 403 and POST with a valid CSRF token proceeds; never add `csrf().disable()` to production just to make a test pass.

## 5. Data and Ownership: Security Does Not Stop at Filters

### 5.1. Illustrative PostgreSQL migration

A SQL migration file in the **sample project** might look like:

```sql
-- db/migration/V1__create_orders.sql
CREATE TABLE orders (
    id         UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    owner_sub  VARCHAR(160) NOT NULL,
    sku        VARCHAR(100) NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    status     VARCHAR(30) NOT NULL
);

CREATE INDEX ix_orders_owner
    ON orders(owner_sub);
```

In real tests, let Flyway/Liquibase run migrations against PostgreSQL Testcontainers before the API accepts requests. Never rely on pre-existing developer-machine tables or Hibernate `ddl-auto=create` to hide missing migrations.

### 5.2. Controller preserves the Spring Security-authenticated identity

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record CreateOrderRequest(
        UUID requestId, String sku, int quantity) {}

record OrderView(
        UUID orderId,
        UUID requestId,
        String ownerSub,
        String status) {}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @RequestBody CreateOrderRequest request,
            Authentication authentication) {
        OrderView result = service.create(
                request, authentication.getName());
        return ResponseEntity
                .created(URI.create("/api/orders/" + result.orderId()))
                .body(result);
    }

    @GetMapping("/{id}")
    OrderView get(@PathVariable UUID id,
                  Authentication authentication) {
        return service.get(id, authentication.getName());
    }
}
```

Here `authentication.getName()` normally corresponds to the `sub` claim under the default `JwtAuthenticationToken` configuration. If the project changes the principal claim or uses token exchange, clearly identify the **authoritative identity**.

**Do not** accept `ownerSub` from the JSON request and trust it as the order creator:

```java
// Wrong without verification:
// service.create(request, request.ownerSub());
```

An attacker could supply someone else's owner ID. The principal must come from the trusted authentication/authorization context and continue to be checked at the service/data layer.

### 5.3. Service prevents IDOR/BOLA via owner-scoped queries

```java
import java.util.List;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
class OrderService {
    private final JdbcTemplate jdbc;

    OrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public OrderView create(CreateOrderRequest request,
                            String subject) {
        if (request.quantity() <= 0) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "quantity must be positive");
        }

        UUID id = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO orders(
                id, request_id, owner_sub, sku, quantity, status)
            VALUES (?, ?, ?, ?, ?, 'CREATED')
            """,
            id, request.requestId(), subject,
            request.sku(), request.quantity());

        return new OrderView(
                id, request.requestId(), subject, "CREATED");
    }

    @Transactional(readOnly = true)
    public OrderView get(UUID id, String subject) {
        List<OrderView> rows = jdbc.query("""
            SELECT id, request_id, owner_sub, status
            FROM orders
            WHERE id = ? AND owner_sub = ?
            """,
            (rs, rowNum) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getObject("request_id", UUID.class),
                rs.getString("owner_sub"),
                rs.getString("status")),
            id, subject);

        return rows.stream().findFirst().orElseThrow(
                () -> new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "order not found"));
    }
}
```

**Why is the SQL predicate `owner_sub = ?` also needed?**

HTTP rules only know the principal has scope `orders.read`. User B with read scope must still not see User A's orders. Filtering on both `id` and `owner_sub` prevents returning the wrong row; the sample API returns 404 to avoid disclosing that someone else's order exists. If the domain uses 403, tests must adjust expectations per policy.

**Scope of illustrative code:** It omits catalog/SKU validation, outbox, idempotent replay, optimistic locking, auditing, or real inventory rules. Those parts must be implemented and tested separately when part of a real Order API.

## 6. Testing Real JWTs Without Depending on a Public IdP

### 6.1. What do we want to verify?

A `RANDOM_PORT` test with a **genuinely signed** Bearer token should prove:

- `BearerTokenAuthenticationFilter` actually receives the request.
- `JwtDecoder` verifies **signature**, **issuer**, **audience**, and **expiration** per policy.
- The `scope` claim converts into the proper authority.
- HTTP authorization blocks POST with read scope and GET with write scope.
- The domain layer blocks other users from reading the order, even with read scope.
- When security rejects a request, **no order is inserted** and no business step that should follow authorization runs.
- When valid, the real request reaches controller/service and data commits to PostgreSQL.

To keep tests independent of a real IdP, the test can generate an **RSA KeyPair** on Spring context startup, issue JWTs via `JwtEncoder`, and configure `JwtDecoder` with the matching public key.

This approach **does not mock `JwtDecoder.decode(...)`** and does not bypass filters: the JWT is genuinely parsed, its signature verified, and its claims validated. However, it **does not test network calls to a JWKS endpoint**, key rotation, or IdP TLS; those boundaries require separate integration tests (see Section 11).

### 6.2. Illustrative dependencies

With Spring Boot 3.x, Java 17+, and Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.flywaydb:flyway-core")
    implementation("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.springframework.security:spring-security-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

This list is an example; align Flyway modules and dependency versions with your Spring Boot BOM and build setup. `spring-security-test` is helpful for MockMvc and annotation tests, though the HTTP JWT test below **does not use mock users**.

### 6.3. Test-only signer and validating decoder

Place the following `@TestConfiguration` **inside the test class** or import it via the Spring test context. The KeyPair is **generated at runtime**, never hardcoded as a private key in the repository.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.util.List;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import com.nimbusds.jose.jwk.source.JWKSource;
import com.nimbusds.jose.proc.SecurityContext;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;

@TestConfiguration(proxyBeanMethods = false)
class TestJwtMaterial {

    static final String ISSUER = "https://issuer.integration.test";
    static final String AUDIENCE = "orders-api";

    @Bean
    KeyPair testKeyPair() throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    @Bean
    JwtEncoder jwtEncoder(KeyPair keyPair) {
        RSAKey jwk = new RSAKey.Builder(
                (RSAPublicKey) keyPair.getPublic())
                .privateKey((RSAPrivateKey) keyPair.getPrivate())
                .keyID("it-rsa")
                .build();

        JWKSource<SecurityContext> source =
                new ImmutableJWKSet<>(new JWKSet(jwk));
        return new NimbusJwtEncoder(source);
    }

    @Bean
    JwtDecoder jwtDecoder(KeyPair keyPair) {
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withPublicKey(
                    (RSAPublicKey) keyPair.getPublic())
                .build();

        var defaultWithIssuer =
                JwtValidators.createDefaultWithIssuer(ISSUER);

        JwtClaimValidator<List<String>> audienceRule =
                new JwtClaimValidator<>(
                    JwtClaimNames.AUD,
                    audiences -> audiences != null
                        && audiences.contains(AUDIENCE));

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                    defaultWithIssuer, audienceRule));
        return decoder;
    }
}
```

**Why is this test config helpful?**

- JWTs are RS256-signed with a test-generated private key; the decoder knows only the public key.
- A token with a tampered payload or signed with another key fails signature verification.
- `JwtValidators.createDefaultWithIssuer` includes relevant default timestamp checks and issuer validation.
- The dedicated audience validator rejects tokens intended for other resources.
- Tests still traverse the security filter chain and `JwtDecoder` instead of setting `SecurityContextHolder` manually.

**What to watch out for:** If production already declares a custom `JwtDecoder` bean, importing a test bean may conflict or override it. Configure a clear test profile, share the **production validation policy**, and swap only the key source when needed; do not "override the decoder" in a way that hides production rules. The sample below assumes the app uses resource-server auto-configuration and has no conflicting decoder bean.

## 7. JUnit + Spring Boot + PostgreSQL Testcontainers: Real HTTP Through the Filter Chain

### 7.1. Setting up the test class

This example assumes `ApiSecurityConfig`, `OrderController`, `OrderService`, and the migration from Sections 4–5 exist in the application. The test class attaches `TestJwtMaterial` to the context, without **replacing `SecurityFilterChain` with a mock**.

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(TestJwtMaterial.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class RealBearerSecurityHttpIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JwtEncoder encoder;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    private String issueToken(
            String subject, String scope,
            String issuer, String audience,
            Instant issuedAt, Instant expiresAt) {
        JwtClaimsSet claims = JwtClaimsSet.builder()
                .subject(subject)
                .issuer(issuer)
                .audience(List.of(audience))
                .issuedAt(issuedAt)
                .expiresAt(expiresAt)
                .claim("scope", scope)
                .build();

        JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
                .keyId("it-rsa")
                .build();

        return encoder.encode(
                JwtEncoderParameters.from(header, claims))
                .getTokenValue();
    }

    private String validToken(String subject, String scope) {
        Instant now = Instant.now();
        return issueToken(
                subject, scope,
                TestJwtMaterial.ISSUER,
                TestJwtMaterial.AUDIENCE,
                now.minusSeconds(5),
                now.plusSeconds(600));
    }

    private HttpHeaders headersWithBearer(String token) {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        if (token != null) {
            headers.setBearerAuth(token);
        }
        return headers;
    }

    private ResponseEntity<String> create(
            UUID requestId, String token) {
        HttpEntity<Map<String, Object>> request = new HttpEntity<>(
                Map.of(
                    "requestId", requestId.toString(),
                    "sku", "BOOK-IT",
                    "quantity", 2),
                headersWithBearer(token));

        return http.exchange(
                "/api/orders", HttpMethod.POST,
                request, String.class);
    }

    private ResponseEntity<String> get(
            UUID orderId, String token) {
        return http.exchange(
                "/api/orders/" + orderId,
                HttpMethod.GET,
                new HttpEntity<>(headersWithBearer(token)),
                String.class);
    }

    private int rowsFor(UUID requestId) {
        return jdbc.queryForObject("""
                SELECT COUNT(*) FROM orders WHERE request_id = ?
                """, Integer.class, requestId);
    }

    private void cleanup(UUID requestId) {
        // Delete only rows owned by this test.
        jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                requestId);
    }

    @Test
    void noBearerTokenGets401AndDoesNotWriteDb() {
        UUID requestId = UUID.randomUUID();
        try {
            ResponseEntity<String> response =
                    create(requestId, null);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.UNAUTHORIZED);
            assertThat(rowsFor(requestId)).isZero();
        } finally {
            cleanup(requestId);
        }
    }

    @Test
    void validJwtAndWriteScopePassRealHttpAndCommit() throws Exception {
        UUID requestId = UUID.randomUUID();
        String alice = "learner-alice";
        String bothScopes = "orders.read orders.write";

        try {
            ResponseEntity<String> response =
                    create(requestId, validToken(alice, bothScopes));

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            assertThat(response.getHeaders().getLocation())
                    .isNotNull();

            JsonNode body = mapper.readTree(response.getBody());
            UUID orderId = UUID.fromString(
                    body.path("orderId").asText());
            assertThat(body.path("requestId").asText())
                    .isEqualTo(requestId.toString());
            assertThat(body.path("ownerSub").asText())
                    .isEqualTo(alice);
            assertThat(body.path("status").asText())
                    .isEqualTo("CREATED");

            // JDBC reads after HTTP response on the test thread,
            // outside the server's transaction.
            Map<String, Object> db = jdbc.queryForMap("""
                    SELECT owner_sub, status, quantity
                    FROM orders
                    WHERE id = ? AND request_id = ?
                    """, orderId, requestId);
            assertThat(db.get("owner_sub")).isEqualTo(alice);
            assertThat(db.get("status")).isEqualTo("CREATED");
            assertThat(((Number) db.get("quantity")).intValue())
                    .isEqualTo(2);

            // Same JWT with read scope: GET is permitted.
            ResponseEntity<String> read = get(
                    orderId, validToken(alice, bothScopes));
            assertThat(read.getStatusCode()).isEqualTo(HttpStatus.OK);
            assertThat(read.getBody()).contains(
                    orderId.toString());
        } finally {
            cleanup(requestId);
        }
    }

    @Test
    void authenticatedButMissingWriteScopeGets403() {
        UUID requestId = UUID.randomUUID();
        try {
            // Real and valid JWT, but read-only scope.
            ResponseEntity<String> response = create(
                    requestId, validToken("reader", "orders.read"));

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.FORBIDDEN);
            assertThat(rowsFor(requestId)).isZero();
        } finally {
            cleanup(requestId);
        }
    }

    @Test
    void badSignatureIssuerAudienceAndExpiryGet401() {
        UUID requestId = UUID.randomUUID();
        Instant now = Instant.now();

        String signedButWrongIssuer = issueToken(
                "alice", "orders.write",
                "https://wrong-issuer.test",
                TestJwtMaterial.AUDIENCE,
                now.minusSeconds(20), now.plusSeconds(600));

        String signedButWrongAudience = issueToken(
                "alice", "orders.write",
                TestJwtMaterial.ISSUER,
                "another-resource",
                now.minusSeconds(20), now.plusSeconds(600));

        // Expired well beyond JwtDecoder's default clock skew.
        String expired = issueToken(
                "alice", "orders.write",
                TestJwtMaterial.ISSUER,
                TestJwtMaterial.AUDIENCE,
                now.minusSeconds(3600), now.minusSeconds(600));

        String good = validToken("alice", "orders.write");
        String wrongSignature = good.substring(
                0, good.lastIndexOf('.') + 1) + "AAAA";

        try {
            for (String bad : List.of(
                    signedButWrongIssuer,
                    signedButWrongAudience,
                    expired,
                    wrongSignature,
                    "not.a.valid.jwt")) {
                assertThat(create(requestId, bad).getStatusCode())
                        .isEqualTo(HttpStatus.UNAUTHORIZED);
            }
            assertThat(rowsFor(requestId)).isZero();
        } finally {
            cleanup(requestId);
        }
    }

    @Test
    void readerCannotGetAnotherUsersOrder() throws Exception {
        UUID requestId = UUID.randomUUID();
        try {
            ResponseEntity<String> created =
                    create(requestId,
                        validToken("alice", "orders.write"));
            assertThat(created.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            UUID orderId = UUID.fromString(
                    mapper.readTree(created.getBody())
                        .path("orderId").asText());

            ResponseEntity<String> forbiddenOwner = get(
                    orderId, validToken("bob", "orders.read"));

            // Demo policy: do not disclose another user's order.
            assertThat(forbiddenOwner.getStatusCode())
                    .isEqualTo(HttpStatus.NOT_FOUND);

            ResponseEntity<String> ownRead = get(
                    orderId, validToken("alice", "orders.read"));
            assertThat(ownRead.getStatusCode())
                    .isEqualTo(HttpStatus.OK);
            assertThat(rowsFor(requestId)).isEqualTo(1);
        } finally {
            cleanup(requestId);
        }
    }
}
```

### 7.2. Why is this a genuine security integration test?

1. `TestRestTemplate` sends HTTP to a **server listening on a random port**, rather than calling the controller directly.
2. The real request carries `Authorization: Bearer <signed JWT>`; Spring Security must parse, verify, and build the authentication.
3. The real `SecurityFilterChain` configuration governs POST/GET based on scopes.
4. Tests assert **missing token → 401** and **missing permission → 403**; if the chain were bypassed, negative tests would fail.
5. JWTs with valid signatures yet wrong `iss`/`aud`/`exp` are still rejected; this provides evidence of token validation, not just a fake principal.
6. Order ownership is checked **after** the JWT is authenticated: user B with read scope still gets 404 on A's order.
7. PostgreSQL Testcontainers confirms the real order commits for user A, while blocked requests **never insert an order**.

### 7.3. Assumptions to clarify before applying

- `ApiSecurityConfig`, `OrderController`, `OrderService`, migrations, and DTOs must exist in the application.
- The test uses Spring Boot 3.1+ with `@ServiceConnection` and PostgreSQL. For older setups, use `@DynamicPropertySource` to provide JDBC URL/credentials.
- The test JWT material must be the `JwtDecoder` source active in the test profile; avoid accidentally having two decoder beans.
- Tokens and subjects in the example are **synthetic data**. Tokens are signed and injected strictly for testing; never use production keys or secrets.
- The test does not exercise fetching JWKS over the network, key rotation, or issuer discovery (Section 11).
- `@DirtiesContext(AFTER_CLASS)` may be needed to keep a cached Spring context from pointing to a container stopped by JUnit after the class; it adds startup cost. Large suites need a consistent lifecycle design.
- `cleanup` deletes only from `orders` by `requestId`. If a real app has `outbox_events`, order items, or other FKs, clean up test-owned rows in safe dependency order.
- When HTTP 201 is returned under a synchronous contract, `JdbcTemplate` reading after the response verifies committed data. For `202 Accepted` or background work, poll by business key with a deadline.
- The test method does not have `@Transactional`: the server request's transaction runs on another thread and is not rolled back by the test transaction.

## 8. Case Matrix Required for the Security Filter Chain

Never stop at a single happy-path test. A thorough verification suite usually includes:

| ID | Request | Expectation | Secondary evidence |
| --- | --- | --- | --- |
| S01 | POST without `Authorization` | 401 | No new order/outbox |
| S02 | GET without `Authorization` | 401 | No sensitive data returned |
| S03 | Malformed Bearer token | 401 | No principal created |
| S04 | JWT with invalid signature | 401 | Decoder rejects forged token |
| S05 | Expired JWT | 401 | No side effects |
| S06 | JWT with wrong issuer | 401 | Reject untrusted issuer |
| S07 | JWT with wrong audience | 401 | Reject token issued for another resource |
| S08 | Valid JWT with only `orders.read` calling POST | 403 | No database write |
| S09 | Valid JWT with only `orders.write` calling GET | 403 | No order leaked |
| S10 | Valid JWT, write scope, valid POST | 201 | DB row carries real `sub` |
| S11 | Valid JWT, read scope, GET own order | 200 | Body consistent with DB |
| S12 | Valid JWT, read scope, GET another user's order | 403/404 per policy | No row leaked |
| S13 | Call `/api/internal/unknown` | 403/401/404 per policy | Does not fall back to `permitAll` |
| S14 | Call outside `/api/**` | Per fallback chain | No unprotected endpoint |
| S15 | Session/cookie POST without CSRF when app uses cookies | 403 per policy | CSRF genuinely enabled on that chain |
| S16 | CORS preflight from allowed origin | Proper `Access-Control-Allow-*` | Preflight not confused with bearer auth |
| S17 | CORS preflight from forbidden origin | No CORS grant for that origin | Browser cannot read response |
| S18 | Valid token denied by method security | 403 | Service mutation did not run |
| S19 | Request to actuator/admin path | Per matcher/order | Operational endpoints not exposed |
| S20 | 2 concurrent requests from two users | Each user gets proper access | SecurityContext does not bleed across users |

Codes S13/S14/S16/S17 depend on specific policies and configurations. Do not hardcode a single status across all Spring Security versions for non-existent routes; what must be proved is that **no unauthorized path reaches the handler or data**.

## 9. `SecurityMatcher`, `requestMatchers`, and Multiple Filter Chains

### 9.1. Chain is selected first, rules are evaluated after

```text
GET /api/orders/{id}
  -> SecurityFilterChain @Order(1), securityMatcher("/api/**")
  -> requestMatcher GET "/api/orders/**"
  -> needs SCOPE_orders.read

GET /actuator/env
  -> Chain @Order(1) DOES NOT match
  -> Chain @Order(2) fallback
  -> denyAll
```

If a developer mistakenly changes:

```java
http.securityMatcher("/api/admin/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/api/orders/**").authenticated());
```

then the `/api/orders/**` rule **is never evaluated in that chain**. Requests may fall through to another chain, or if no fallback exists, remain unprotected by Spring Security.

Test both positive paths and **paths outside the matcher**; never verify matchers by reading code alone.

### 9.2. Matcher order within the same chain also matters

Example:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers(HttpMethod.POST, "/api/orders")
        .hasAuthority("SCOPE_orders.write"))
```

The broad `/api/**` rule placed first can match POST and `permitAll`, leaving the specific rule no chance to run. With Spring Security authorization rules, **matcher declaration order is part of the contract**.

A test asserting `POST without token must return 401` will catch this bug, whereas a test sending only a valid token will miss it.

### 9.3. `permitAll` does not mean bypassing filters

A `permitAll` endpoint usually **still passes through the chain's filters**. For example, if a request voluntarily sends an invalid Bearer header to a public endpoint, the token filter may attempt authentication and return 401 before the `permitAll` authorization rule is evaluated.

That is why you should not claim "a `permitAll` health endpoint always returns 200 regardless of headers" without testing and defining the policy. If an endpoint truly must skip security filters, configure it deliberately; Spring Security generally recommends keeping filters to apply security headers/protections rather than using `web.ignoring()` indiscriminately.

### 9.4. `FilterChainProxy` and filter ordering are operational concerns

When adding a custom `OncePerRequestFilter` for auditing or correlation, determine whether it:

- Is a servlet filter registered **outside** the Spring Security chain or added **inside** the chain.
- Gets registered **twice** (both as a global `@Component` and via `http.addFilterBefore(...)`).
- Runs before or after authentication, seeing the resolved principal or only the raw request.
- Runs again on error dispatch or async dispatch.
- Accidentally consumes the request body and leaves the controller with empty input.

Do not assume `OncePerRequestFilter` guarantees "strictly once for the entire business transaction." Its semantics depend on request dispatches and configuration. Tests should measure callback counts **per request/path/dispatch**, not via a global static counter shared across tests.

## 10. CSRF and CORS: Two Completely Different Layers

### 10.1. CSRF protects actions using browser-attached credentials

For an app using session cookies:

```text
Browser holds session cookie
POST /account/change-email
  -> browser may attach cookie automatically
  -> cross-site request forgery protection needed
```

If CSRF is enabled, an authenticated POST missing a CSRF token may receive **403 before reaching the controller**. This requires negative tests; do not disable CSRF system-wide just because unit tests are inconvenient to pass.

`MockMvc` offers `with(csrf())` to simulate a CSRF token in servlet mock tests. With real HTTP, walk through the application's actual CSRF token/cookie/header issuance mechanism if it is part of the contract.

**The document's sample uses a Bearer-only API**, so it omits `with(csrf())` in the live HTTP test because that chain disables CSRF after threat-model analysis. Do not copy that decision into an app using cookies/sessions.

### 10.2. CORS is not authentication

CORS controls whether a browser allows scripts from one origin to read cross-origin responses or send certain cross-origin requests. CORS **does not replace** authentication/authorization. A non-browser client can call the API directly regardless of CORS policy.

A preflight request looks like:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

If that origin/method/headers are allowed, the server must return the proper CORS response before the browser sends the actual request. In Spring Security, ensure CORS is integrated at the right filter position; if preflight lacks a Bearer token and gets treated as an unauthenticated POST request, the browser will block the entire flow.

Calling `http.cors(Customizer.withDefaults())` alone is insufficient if the application lacks a `CorsConfigurationSource`/MVC CORS config. Example:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.test"));
    cors.setAllowedMethods(List.of("GET", "POST"));
    cors.setAllowedHeaders(
            List.of("Authorization", "Content-Type"));
    cors.setAllowCredentials(false); // Bearer header, no cookies.

    UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

To use it, the chain must enable `cors(Customizer.withDefaults())` and import the appropriate Spring Web CORS classes. This snippet is an **optional configuration addition**, not implicitly present in the `ApiSecurityConfig` sample in Section 4.

CORS tests should assert actual headers such as `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and rejection behavior for disallowed origins; do not infer browser access solely from HTTP status.

### 10.3. Passing preflight does not authorize POST

Even when `OPTIONS` preflight succeeds, the actual `POST` request **still** requires a Bearer JWT with write scope. CORS allows the browser to send/read per origin policy; it never grants order-creation permissions. Write **two separate tests**: CORS preflight and authenticated POST.

## 11. Testing JWKS/Issuer Over the Network: When Is It Needed?

In Section 7's example, `JwtDecoder` uses an RSA public key created in context. It verifies real JWT signing and claim validators, but does not exercise fetching public keys from a provider.

If production uses `issuer-uri` or `jwk-set-uri`, add an integration test:

1. Start WireMock/HTTP stub on a dynamic port serving the **OIDC discovery document/JWKS** matching the app's mechanism.
2. Point the resource server test profile to that stub issuer/JWKS URL, never to a production IdP.
3. Sign a JWT with `kid=A` using a test private key; the JWKS stub returns public key A.
4. Send a real HTTP request to the app; assert 200/201 per scope.
5. Send a token with `kid=B` when JWKS lacks B; test the expected reject/refetch policy.
6. Simulate JWKS rotation per decoder policy and cache; assert token B is accepted **once the valid key appears**, while token A behaves per rotation policy.
7. Simulate JWKS timeout/5xx; the app must never fail-open. Enforce cache/network deadlines.
8. Verify issuer/audience, TLS/truststore, and metadata per test boundary. A local stub **does not prove** the sandbox/production IdP uses identical issuer/audience settings.

**Do not** replace `JwtDecoder` with Mockito in this JWKS test, as that removes the exact network/validation path under test.

### 11.1. Common pitfall: checking only `kid` is not enough

`kid` helps select a key; it is not a signature. An attacker can put any `kid` in the header. The decoder must verify the signature with a trusted key and matching algorithm, alongside issuer, audience, and timestamps.

Tests must reject `alg=none` or unconfigured algorithms. If an ID provider serves JWKS from an untrusted host, risk increases; production must fetch keys from a trusted configured source, not from an arbitrary URL supplied by the token/header.

### 11.2. When to use a real IdP sandbox?

A stub cannot verify everything:

- Real client registration / service account permissions.
- Token endpoint grant/scope/consent policies.
- TLS certificates, mTLS, proxies, firewalls, DNS, cloud identity.
- Provider-specific claims, session/logout/revocation, rate limits.
- Real operational key rotation and cross-system clock skew.

You can run a sandbox pipeline with separately managed test quotas and credentials. Never use real accounts, production tokens, or user data to make CI "more realistic."

## 12. Method Security and Object-Level Authorization

### 12.1. HTTP scopes do not protect all data

`hasAuthority("SCOPE_orders.read")` lets users with read scope invoke the endpoint, but does not restrict **which orders** they may read. This class of defect is known as BOLA/IDOR: Broken Object Level Authorization / Insecure Direct Object Reference.

Do not only test GET on an order created by the same user. Include the case:

```text
Alice creates order A.
Bob has a valid JWT with scope orders.read.
Bob calls GET /api/orders/A.
Expected: 404 or 403 per policy; none of Alice's data exposed.
```

Section 7 illustrated this with the SQL predicate `owner_sub = subject`. If the system uses tenant IDs, check both `tenant_id` **and** owner/role. Never compare solely against a client-editable owner field from the request.

### 12.2. Method security complements, rather than replaces, filters

Spring Security supports `@EnableMethodSecurity` and annotations like `@PreAuthorize`:

```java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfig {
}

// Example on an appropriate method/service:
// @PreAuthorize("hasAuthority('SCOPE_orders.read')")
public OrderView getOrder(UUID id) { ... }
```

Method security guards calls entering services from non-HTTP paths such as scheduled jobs or message consumers, **provided they go through the Spring proxy and hold an authentication context**. Self-invocation/internal calls may bypass AOP advisors depending on design.

HTTP integration tests should cover both filters and method security:

- Valid token missing scope is blocked at the HTTP boundary.
- A path permitted at the HTTP layer whose service method requires authority still returns 403.
- If a method is called from a Kafka consumer or background job, use an appropriate service identity model; do not assume an HTTP user `SecurityContext` exists.

### 12.3. Post-filtering and sensitive data

Some projects use `@PostAuthorize` or `@PostFilter` after the service executes. These can filter return values, yet **do not automatically roll back** side effects that ran before authorization failed unless transactions and annotations are structured properly.

For state-mutating commands, prefer checking permissions **before mutation** within the necessary boundary. Negative integration tests must assert **the database did not change**, not merely that HTTP returned 403.

## 13. `SecurityContext` State, Sessions, and Concurrency

### 13.1. ThreadLocal context must never leak across requests

In a standard Servlet app, Spring Security manages context per request/thread and cleans up along the filter lifecycle. If a custom filter manually sets `SecurityContextHolder` and fails to clear it, the principal from a prior request can bleed into the next request on the worker thread pool.

A useful test scenario:

1. Request A with Alice's token creates/reads order A.
2. Request B without a token reuses the HTTP connection or hits the same worker pool.
3. B **must still get 401**, never inheriting Alice's identity.
4. Request C with Bob's token cannot read order A.

Send multiple HTTP requests with distinct correlation IDs. Do not just call `SecurityContextHolder.clearContext()` on the test thread and assume server threads are clean.

### 13.2. Stateless does not mean stateless everywhere

`SessionCreationPolicy.STATELESS` expresses Spring Security's HTTP session policy within the chain, yet:

- Load balancers, application caches, token revocation lists, or other business sessions still hold state.
- JWT access tokens can remain valid until `exp` even after a user logs out unless a revocation mechanism exists.
- If the system accepts bearer tokens from cookies, the CSRF threat model differs from explicit header tokens.
- Custom filters could hold shared mutable fields causing races.

Security filters should generally be **stateless per request**; never store the last principal in a singleton filter field.

### 13.3. Async and thread hops

If servlet async, `@Async`, or Reactor/WebFlux participate in the workflow, `SecurityContext` propagation depends on explicit mechanisms and is not automatically thread-safe across arbitrary threads. Never read user info from a ThreadLocal on a background thread without an explicitly propagated and controlled identity model.

In WebFlux, the equivalent security context typically lives in **Reactor Context**, not servlet ThreadLocal. WebFlux tests should use a live-server `WebTestClient` and verify similarly; never copy servlet `HttpSecurity` blindly to `ServerHttpSecurity`.

### 13.4. Test multiple security chains under concurrency

A concurrency test can fire parallel requests from Alice and Bob with different scopes and order IDs, asserting each response, `ownerSub`, and DB state. Use barriers or structured executors with finite timeouts and distinct keys; avoid fixed `Thread.sleep` calls to "provoke races."

Passing multiple concurrent requests does not prove the system is immune to all races; these tests cover only the constructed cases and timings.

## 14. Compatibility Across Requests, Transactions, and Messaging

```mermaid
flowchart LR
    C["HTTP client + JWT"] --> F["Spring Security filter chain"]
    F -->|"401 / 403"| D["No business mutation entered"]
    F -->|"Allowed"| S["OrderService<br/>domain authorization"]
    S -->|"Deny owner/tenant"| E["403 / 404"]
    S -->|"Allowed"| DB[("PostgreSQL<br/>orders")]
    DB --> O["Transactional outbox"]
    O --> K["Kafka broker"]
    K --> R["Consumer / read model"]
```

Separate these boundaries:

| Evidence | Verifies | Does not prove |
| --- | --- | --- |
| 401 on missing token | Filter chain/authentication enforces policy | Does a valid token have the right scope? |
| 403 on missing scope | HTTP authorization works | Is owner/tenant authorization right? |
| 404/403 for another user | Domain authorization works | Were there earlier side effects if unasserted? |
| HTTP 201 + committed row | API, service, and DB work | Did Kafka receive the outbox event? |
| Outbox row exists | Intent to publish event committed | Did broker/consumer process it? |
| Kafka consumer receives event | Messaging path works | Is final projection accurate/idempotent? |

**Rule for negative security tests:** Never assert only the HTTP status. If an endpoint can charge cards, send email, publish Kafka events, or update a database, assert **no unauthorized side effect occurred** within scope. For async tasks, observe final state via bounded polling with correlation IDs rather than concluding prematurely.

### 14.1. An HTTP request token does not automatically become a Kafka consumer's authority

Background consumers typically run with their own service identities. Do not forward a user's Bearer token indefinitely inside a Kafka message to reuse after it expires or across a different trust boundary. When events carry actor IDs and audit metadata, enforce appropriate verification, signing, and PII-minimization policies.

If workflow authorization is decided when the HTTP command is accepted, tests should prove the action was authorized and the event reflects the proper actor/business intent. If the consumer must re-check permissions at processing time, that is a **separate rule** requiring its own test.

## 15. Organizing the Test Suite Without Masking Security Bugs

### 15.1. Small slices vs. full integration

- **Controller/validation slice**: `@WebMvcTest` with `MockMvc` to test routes, Jackson, Bean Validation, and certain security mappings.
- **HTTP auth integration**: `@SpringBootTest(RANDOM_PORT)` + signed JWT + real filter chain, verifying status/scope/token validation.
- **Persistence authorization**: live HTTP + PostgreSQL Testcontainers, checking owner/tenant isolation and no DB writes when rejected.
- **JWKS/IdP integration**: real app + WireMock key endpoint or sandbox, verifying refresh/caching/rotation per policy.
- **Messaging follow-on**: Kafka Testcontainers + consumer, only when needed to prove events and downstream state.
- **Deployment/perimeter**: staging for ingress/TLS/mTLS/WAF/reverse proxy/security headers if present; local `RANDOM_PORT` does not replace them.

Placing tests at the right layer speeds up CI. Still, critical permissions should have at least one integration test traversing the **real HTTP path**.

### 15.2. `@AutoConfigureMockMvc(addFilters=false)` is a scoped choice

If you use:

```java
@AutoConfigureMockMvc(addFilters = false)
```

Spring Security filter registrations may be stripped from the MockMvc pipeline. That can fit **some pure controller tests**, but is completely inappropriate when claiming to test `SecurityFilterChain`.

With `MockMvc`, keep Spring Security filters and real config registered; `@AutoConfigureMockMvc(addFilters = true)` can make this explicit where appropriate. Even when enabled, `with(jwt())` tests still do not replace signed JWT verification evidence.

### 15.3. `@WebMvcTest` may not load the expected security config

Slice tests load only part of the Spring context. A custom `SecurityFilterChain` bean might not be picked up in a slice as expected. When testing the app's authorization rules, import the exact security configuration and verify negative cases.

Do not conclude "production security passed" merely because `@WebMvcTest` default security returns 401 for everything; that may just be Spring Boot auto-configuration rather than production policy.

### 15.4. Security tests must not use production accounts

- Generate JWT private keys strictly in test scope; never commit real environment private keys.
- Never hardcode client secrets, bearer tokens, or production access tokens in source or CI logs.
- If using an IdP sandbox, use dedicated minimal-scope credentials with managed rotation and quotas.
- Do not log raw `Authorization` headers when tests fail; log status, `requestId`, and safe `traceId` values.
- Real personal data is unnecessary to prove scope/owner policies; use synthetic UUIDs and subjects.

### 15.5. CI timeouts, Testcontainers, and isolation

- PostgreSQL containers need readiness and completed migrations before HTTP tests start.
- `@ServiceConnection` and dynamic property mapping avoid hardcoded hosts/ports.
- Class-scoped `static @Container` instances can stop before a cached Spring context is evicted; `@DirtiesContext(AFTER_CLASS)` or proper shared lifecycle prevents dead datasources.
- Each test uses distinct `requestId`/owner/order IDs and cleans up only its owned tables/FK rows.
- Never run `TRUNCATE CASCADE` on a DB shared across parallel tests.
- JWT expiry tests use tokens expired well past clock skew—never `Thread.sleep` until expiration.
- Keep network/JUnit/Awaitility timeouts finite; report security vs. infrastructure failures distinctly rather than raising timeouts endlessly.
- When testing Kafka eventual consistency, poll with a deadline and correlation key instead of fixed sleeps.

## 16. Diagnosing Failing Tests

| Symptom | Possible causes | Next check |
| --- | --- | --- |
| Request missing JWT still returns 201 | Chain did not match; overly broad `permitAll`; missing filter registration | `securityMatcher`, `@Order`, `requestMatchers`, negative integration test |
| All JWTs return 401 | Wrong key/issuer/audience/algorithm/clock or filter decoding | JWT claims, decoder validators, test keys, and Spring profile |
| Valid JWT gets 403 on POST | Missing `SCOPE_` prefix or different scope parser | `scope`/`scp` claims and authority converter |
| User B GET sees User A's order | BOLA/IDOR, missing domain check | Owner/tenant SQL predicate and service tests |
| MockMvc passes, live HTTP fails | `with(jwt())` skips token decoder; real config differs from slice | Signed JWT + `RANDOM_PORT` test |
| HTTP 403 yet DB has a row | Permission checked after mutation, detached async side effect | Transaction boundary, outbox/external calls |
| CSRF 403 on session POST | Missing CSRF token or intended config | Login/cookie + CSRF flow; do not disable carelessly |
| CORS OPTIONS 401 | Preflight not handled before auth | `CorsConfigurationSource` + `http.cors` + request headers |
| Public route with bad Bearer gets 401 | Token filter runs authentication despite `permitAll` | Distinguish filter vs. authorization |
| Unknown `/api/internal` returns 200 | Overly broad matcher, fail-open fallback | Test all critical routes and chain ordering |
| Passes alone, fails in parallel | Shared `requestId`, cached context, container lifecycle | Per-test UUIDs, cleanup, and `@DirtiesContext` |
| Expired JWT still passes | Clock skew, token not truly expired, or mocked decoder | Sufficiently old `exp`, real decoder validators |
| JWT with wrong audience still passes | Audience validator not configured | `JwtDecoder` validation policy |
| Key rotation not picked up | Incorrect JWKS cache/fetch/provider stub | Stub keys, `kid`, cache/timeout, issuer |
| Server sees Alice on tokenless request | `SecurityContext` leak in custom code/filter | Consecutive/concurrent requests, context cleanup |
| 401 response leaks token | Error handler/logging lacks redaction | Log capture, exception/headers, and logging filters |

When debugging, use non-sensitive `traceId`/correlation IDs, status, normalized method/path, and error categories. Never dump full `Authorization` headers or bearer JWTs into CI artifacts for "readability."

## 17. Exercise: Protecting an Enrollment API with Real Requests

**Context:** A learning platform exposes `POST /api/enrollments`, `GET /api/enrollments/{id}`, and `DELETE /api/enrollments/{id}`. Data lives in PostgreSQL, events are written to a transactional outbox, and a relay publishes to Kafka.

**Illustrative policy:**

- `POST` requires `SCOPE_enrollments.write`; the principal creates an enrollment for themselves.
- `GET` requires `SCOPE_enrollments.read` and matching `learner_sub` or a clearly defined admin role.
- `DELETE` requires `SCOPE_enrollments.delete` and owner/admin rights.
- Tokens must carry issuer `https://issuer.integration.test` and audience `enrollments-api`.
- Rejected requests must produce **no new row, no deleted row, and no outbox event**.
- Requests missing a token return 401; valid tokens lacking scope return 403.
- The real app runs over HTTP on a random port; fixtures and IDs are isolated; no production credentials.

### 17.1. Practice matrix

| Case | Request | Expectation | Side-effect assertion |
| --- | --- | --- | --- |
| E01 | POST without token | 401 | No new enrollment/outbox |
| E02 | POST with bad-signature token | 401 | No database write |
| E03 | POST with wrong issuer/audience token | 401 | No database write |
| E04 | POST with expired token | 401 | No database write |
| E05 | POST with read-only token | 403 | No database write |
| E06 | POST with valid write-scope token | 201 | Enrollment carries `sub` from token |
| E07 | GET own enrollment | 200 | Body matches DB row |
| E08 | GET another user's enrollment | 403/404 per policy | No learner/course data leaked |
| E09 | DELETE missing delete scope | 403 | Enrollment remains, no delete outbox |
| E10 | Valid DELETE | 204/200 per contract | Row/state and outbox accurate after commit |
| E11 | Valid JWT scope but account disabled per policy | Per security policy | No side effects produced |
| E12 | CORS OPTIONS from allowed origin | Preflight returns expected headers | Actual POST still requires JWT |
| E13 | Public health with invalid Bearer token | Per filter/config policy | No data leaked |
| E14 | Two users calling GET/DELETE concurrently | Owner/tenant isolation | No `SecurityContext` mix-up |
| E15 | Outbox relay to Kafka | Event/consumer per contract | Poll downstream with deadline |

### 17.2. Implementation steps

1. Declare `SecurityFilterChain` and a fail-closed fallback chain so `POST`/`GET`/`DELETE` require distinct authorities.
2. Write PostgreSQL migrations for `enrollments` and `outbox_events` with appropriate `learner_sub`/`request_id` keys.
3. Set up PostgreSQL Testcontainers, `@SpringBootTest(RANDOM_PORT)`, and a real HTTP client.
4. Generate a test RSA keypair; issue JWTs with `sub`, `scope`, `iss`, `aud`, and `exp`, signed with the test private key.
5. Configure `JwtDecoder` to verify signature/issuer/audience/time without mocking it in this suite.
6. Write the 401 and 403 tests **before** the happy path so negative cases catch bypassed chains immediately.
7. Send a valid POST; read the DB after commit and verify `learner_sub` is never taken from a caller-supplied payload field.
8. Use another user's token to GET/DELETE the created enrollment; assert both status and unchanged DB/outbox.
9. If CSRF/CORS apply to the client model, add preflight and mutation scenarios; never disable protections just to make tests pass.
10. Add a separate JWKS stub/IdP sandbox suite if network retrieval or key rotation needs verification.
11. Clean up only test-created rows in FK order; never wipe another runner's schema or topic.
12. Explicitly document which boundaries were tested: filter chain, JWT decoder, HTTP, DB, and events/consumers if included.

### 17.3. Logical flow guide

```text
HTTP request to /api/enrollments
    -> FilterChainProxy selects API chain
    -> BearerTokenAuthenticationFilter reads header
    -> JwtDecoder checks signature, iss, aud, exp
       -> failure: 401; stop before mutation
    -> authority converter maps scope -> SCOPE_*
    -> AuthorizationFilter checks HTTP method/path
       -> missing permission: 403; stop before mutation
    -> controller extracts authenticated subject
    -> service checks owner/tenant/business invariants
       -> deny: 403/404; no data written
    -> transaction saves enrollment + outbox
    -> commit
    -> response 201/204 per contract
    -> relay/Kafka/consumer processes per workflow
```

### 17.4. Self-assessment questions

1. **Does calling a controller method directly test `FilterChainProxy`?** No.
2. **Does `with(jwt())` in MockMvc prove the JWT signature was verified?** No; it primarily injects a mock authentication to test rules.
3. **Why doesn't `@WithMockUser` in JUnit automatically authenticate requests over `RANDOM_PORT`?** Because the test thread's `SecurityContext` does not cross the socket.
4. **Should a valid JWT lacking scope receive 401 or 403?** Typically 403 once authenticated, depending on policy.
5. **Why is testing only a valid POST insufficient?** The chain might be bypassed or `permitAll`; happy path still passes.
6. **Why must we test User B calling GET on A's order even when B has read scope?** To catch BOLA/IDOR in domain authorization.
7. **How does `securityMatcher` differ from `requestMatchers`?** The former selects the chain; the latter evaluates rules inside the selected chain.
8. **Does `permitAll` force filters to ignore an invalid JWT?** Not necessarily; the filter may still process the header.
9. **When is CSRF needed?** When the authentication/browser mechanism allows credentials to be attached automatically and CSRF risk exists; follow the threat model.
10. **Does a successful `OPTIONS` preflight mean `POST` is permitted?** No; `POST` must still pass authentication and authorization.
11. **Why must a token with a valid issuer but wrong audience be rejected?** The token may have been issued for another resource, not this API.
12. **Why does a JWKS stub test differ from signing JWTs with a key injected directly into the decoder?** The former tests the network path and key rotation; the latter primarily exercises the decoder and filters.
13. **Why is HTTP 403 alone not enough proof that data is safe?** Side effects may have occurred if permissions were checked after mutation.
14. **Why doesn't `@Transactional` on the test roll back data committed by the HTTP server?** Because the request executes on a separate server thread and transaction.
15. **Does an outbox row prove the Kafka consumer completed?** No; broker and consumer are separate boundaries.

## 18. Pre-CI Checklist for Security Filter Chain Integration Tests

- [ ] I use the real **application security configuration**, without mocking or disabling the filters under test.
- [ ] Real HTTP tests use `@SpringBootTest(RANDOM_PORT)` and a client sending real headers.
- [ ] I understand `FilterChainProxy` picks the first chain matching `securityMatcher`, rather than merging all chains.
- [ ] A fallback chain or explicit policy governs requests not matching the API chain.
- [ ] `@Order` and `requestMatchers` ordering are verified with both permitted and denied paths.
- [ ] Missing-token/bad-token requests return 401 per contract and never reach business mutations.
- [ ] Valid tokens lacking scope return 403 with zero DB/outbox side effects.
- [ ] Test JWTs are genuinely signed and the decoder verifies signature, issuer, audience, and expiration.
- [ ] Wrong signature, wrong `iss`, wrong `aud`, and expired cases have controlled data and clock skew.
- [ ] Scope/authority mapping matches real identity provider claims, not just test-supplied authorities.
- [ ] Domain authorization checks owner/tenant/role against real rows, never trusting an owner ID from the payload.
- [ ] User B cannot read, update, or delete User A's resources even when both are authenticated.
- [ ] Method security is enabled and tested if services are also called outside HTTP.
- [ ] If using MockMvc, filter registration and `addFilters` are correct; `with(jwt())` is not treated as token validation proof.
- [ ] `@WithMockUser` in a test is not confused with a real Bearer request over `RANDOM_PORT`.
- [ ] CSRF is enabled/disabled per threat model; cookie/session apps are tested properly rather than disabled carelessly.
- [ ] CORS preflight and actual requests are tested separately; CORS never substitutes for authentication.
- [ ] Non-API routes, actuators, admin endpoints, error paths, and static resources have explicit policies and tests.
- [ ] `permitAll` is not confused with bypassing authentication filters.
- [ ] Custom filters are checked for ordering, duplicate registration, error/async dispatches, and context cleanup.
- [ ] JWT test keys/credentials are synthetic and runtime-only; no production tokens or private keys.
- [ ] When JWKS/rotation matters, dedicated network stub or sandbox tests exist beyond an injected-key decoder.
- [ ] HTTP 201 is corroborated against post-commit PostgreSQL state per contract; negative requests have no-side-effect assertions.
- [ ] When outbox/Kafka are involved, publishing/consuming are verified separately with deadlines and correlation IDs.
- [ ] HTTP tests do not rely on JUnit `@Transactional` to roll back server transactions; cleanup runs by business key.
- [ ] PostgreSQL Testcontainers runs real migrations, and each test fixture uses distinct UUIDs.
- [ ] Spring context cache, Testcontainers lifecycle, dynamic ports, and readiness are controlled in CI.
- [ ] Parallel tests never share mutable principals, tokens, rows, or static `SecurityContext` state.
- [ ] Test reports log status, endpoint, and auth/authz/domain failures without dumping `Authorization` headers.
- [ ] No JWTs, tokens, secrets, session cookies, or PII appear in logs, traces, or public fixtures.
- [ ] Conclusions explicitly state the verified level: MockMvc filters, live HTTP, signed JWT, JWKS network, database, or messaging.

## Key Takeaways

**Testing the security filter chain with real requests** means more than passing a mock principal into a controller: HTTP requests must traverse **real Spring Security filters**, verify valid JWTs/credentials, enforce scopes/authorities, and protect data by owner/tenant. Negative **401/403** tests are especially critical because they expose overly broad `permitAll` rules or skipped matchers that happy paths conceal. Use **JUnit, Spring TestContext, `RANDOM_PORT`, genuinely signed JWTs, and PostgreSQL Testcontainers** to prove permitted requests commit in transactions while rejected requests **write no data**. Extend coverage with CORS/CSRF, JWKS stubs, method security, and messaging tests at their proper boundaries; with isolated tokens/fixtures, explicit cleanup, and secret-free logs, your security test suite will remain reliable and meaningful in CI.
