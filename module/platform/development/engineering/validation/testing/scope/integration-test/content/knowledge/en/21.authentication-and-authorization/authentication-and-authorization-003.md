# Unauthenticated, Unauthorized, and Permitted Users

## Learning Objectives

In an API protected by Spring Security, the very same path can return **401 Unauthorized**, **403 Forbidden**, **200 OK**, or **404 Not Found** depending on whether the caller is authenticated, whether they hold permission to perform the operation, and whether they are allowed to access the specific requested record. An integration test that merely adds `@WithMockUser` and asserts `200` easily misses critical defects: security filters accidentally disabled, tokens left unverified, cross-tenant data leaked, read-only users able to write, or rejected requests still modifying the database.

This lesson is part of the **Authentication and Authorization** chapter in the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. Its focus is integration testing of real interactions across HTTP APIs, Spring Security, controllers, services, databases, messaging, and external dependencies—using JUnit 5, Spring TestContext, Testcontainers, fixtures, and data isolation to build CI-stable test suites.

After this lesson, you can:

- Distinguish **authentication** from **authorization**, as well as URL-level, method-level, and resource-level permissions.
- Determine when to expect `401`, `403`, `200`, and when to intentionally return `404` to avoid disclosing resource existence.
- Configure a Spring Security resource server for Bearer JWT APIs, understanding the roles of `SecurityFilterChain` and `@EnableMethodSecurity`.
- Write JUnit 5 + MockMvc + `spring-security-test` tests covering all three states—**unauthenticated / unauthorized / permitted**—on the same endpoint.
- Distinguish mock security contexts from real **JWT decoder, signature, issuer, audience, and expiry** verification tests.
- Enforce tenant/owner checks, IDOR/BOLA defenses, CSRF, role/authority mapping, and zero side effects when requests are rejected.
- Corroborate HTTP responses against PostgreSQL Testcontainers and real transactions rather than checking status codes alone.

## 1. Authentication and Authorization Are Two Different Questions

**Authentication** answers: *"Who is calling?"* For example, the API receives a Bearer token, verifies its signature and expiration, and constructs an `Authentication` with a principal and authorities.

**Authorization** answers: *"Is this identity allowed to perform this action on this resource?"* A valid principal may still be disallowed from reading an order, modifying configuration, or viewing another organization's record.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["SecurityFilterChain"]
    B --> C{"Valid identity/token?"}
    C -->|No| D["401: unauthenticated"]
    C -->|Yes| E{"Has authority for operation?"}
    E -->|No| F["403: authenticated but lacks permission"]
    E -->|Yes| G{"Permitted on specific resource?"}
    G -->|No| H["403 or 404 per policy"]
    G -->|Yes| I["Controller → service → DB"]
    I --> J["200/201 or business outcome"]
~~~

A `200` response does not by itself prove authorization is correct. You must prove authorized users read the **right data**, while unauthorized or cross-tenant users **cannot read or write** that data.

### Three core states

| Scenario | Identity | Operation permission | Illustrative outcome |
| --- | --- | --- | --- |
| Unauthenticated | No valid token | Not evaluated further | `401 Unauthorized` |
| Authenticated but missing permission | Valid token | Missing `SCOPE_orders.read` | `403 Forbidden` |
| Authenticated and permitted | Valid token | Has `SCOPE_orders.read` and owns record | `200 OK` |
| Has general read permission, out-of-scope resource | Valid token | Has scope but wrong tenant/owner | `404` or `403` per security contract |

**HTTP terminology note:** `401 Unauthorized` has a historically misleading name: the primary condition is usually *not validly authenticated*. `403 Forbidden` indicates the request was understood but is not permitted. A session-login app may respond with a `302` redirect to a login page instead of `401`; test against the **implemented security architecture**.

## 2. Test Contract for the Orders API

We use a REST API with two operations:

- `GET /api/orders/{id}`: read an order; requires authority `SCOPE_orders.read`.
- `POST /api/orders`: create an order; requires authority `SCOPE_orders.write`.

Each order stores `tenantId` and `ownerSub` in the database. A user may read an order only if all of the following hold:

1. Valid token/identity.
2. Authority to read orders.
3. `tenant_id` claim matches the order's tenant.
4. `sub` matches the order's owner (in this lesson's simplified contract).

Example policy: if a user has read scope yet queries an order outside their tenant/owner, the API returns **404**, identical to a non-existent record. The goal is to prevent callers from probing valid IDs belonging to others. This is an **application policy**, not a requirement that every API mask with 404.

### Expectation matrix

| Request | Authentication | Permission | Resource | Outcome |
| --- | --- | --- | --- | --- |
| GET order A | No token | — | Order A exists | `401` |
| GET order A | Tampered/invalid JWT | — | Order A exists | `401` |
| GET order A | User A, valid token | Only `SCOPE_profile.read` | Order A | `403` |
| GET order A | User A, valid token | `SCOPE_orders.read` | Order A belongs to user/tenant | `200` |
| GET order B | User A, valid token | `SCOPE_orders.read` | Order B in another tenant | `404` per policy |
| GET non-existent ID | User A, valid token | `SCOPE_orders.read` | No row | `404` |
| POST create order | No token | — | Valid body | `401`, DB unchanged |
| POST create order | User A, valid token | Read-only scope | Valid body | `403`, DB unchanged |
| POST create order | User A, valid token | `SCOPE_orders.write` | Valid body | `201`, DB creates row with token's identity |

This policy must be enforced consistently across the HTTP layer and service, not just in the UI. Clients must not be allowed to supply `tenantId` or `ownerSub` to write orders on someone else's behalf.

## 3. Spring Security Enforcement Boundaries

In Spring Security, an HTTP request can pass through these layers:

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant F as Spring Security Filter Chain
    participant J as JwtDecoder
    participant A as AuthorizationFilter
    participant W as OrderController
    participant S as OrderService
    participant D as PostgreSQL
    C->>F: GET /api/orders/42 + Bearer JWT
    F->>J: Validate token
    J-->>F: Jwt + claims/authorities
    F->>A: Check SCOPE_orders.read
    A-->>F: Permit
    F->>W: Controller method
    W->>S: read(42, sub, tenant_id)
    S->>D: SELECT ... tenant_id/owner_sub
    D-->>S: User's row or empty
    S-->>W: DTO or Not Found
    W-->>C: 200 or 404
~~~

- **Authentication filter / token decoder** handles identity resolution. Invalid tokens never become trusted principals.
- **URL authorization** decides whether a request can reach a controller (e.g., GET requires read scope).
- **Method security** adds a guard when services are invoked from schedulers, consumers, internal code, or other controllers, provided calls go through Spring proxies with an active `SecurityContext`.
- **Resource-level authorization** checks data ownership/tenant. URL-level permit does not grant access to every ID.
- **Database** should execute properly scoped queries to reduce IDOR/BOLA risk.
- **Error handling** shapes appropriate response statuses/bodies without leaking security details.

Never write tests that only call controller methods directly and conclude that filters and authorization work. Direct controller calls bypass the filter chain, argument resolvers, and HTTP response semantics.

## 4. Configuring `SecurityFilterChain` for a Stateless Bearer API

The example below assumes Spring Boot 3.x, Spring Security 6.x, and an OAuth2 Resource Server using JWTs. The API does not use browser sessions or cookies for authentication.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
                // Appropriate only for stateless Bearer APIs not relying
                // on automatically sent cookies for authentication.
                .csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(session ->
                    session.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(auth -> auth
                    .requestMatchers(
                        HttpMethod.GET, "/actuator/health")
                        .permitAll()
                    .requestMatchers(
                        HttpMethod.GET, "/api/orders/**")
                        .hasAuthority("SCOPE_orders.read")
                    .requestMatchers(
                        HttpMethod.POST, "/api/orders")
                        .hasAuthority("SCOPE_orders.write")
                    .anyRequest().denyAll())
                .oauth2ResourceServer(oauth ->
                    oauth.jwt(Customizer.withDefaults()))
                .build();
    }
}
~~~

What must be verified:

- GET order without a JWT is rejected before reaching the controller.
- JWT with an inappropriate authority receives `403`.
- JWT with `SCOPE_orders.read` reaches the controller, **yet still enforces tenant/owner checks**.
- POST cannot bypass write permission merely because the caller has read permission.
- Undeclared paths hit `denyAll()` (aside from explicitly added public rules).
- Specific methods and paths are ordered properly; an overly broad rule above can shadow rules below if placed wrongly.

**CSRF warning:** Disabling CSRF here is appropriate only when the application is truly a stateless API using Bearer tokens in the `Authorization` header without browser-attached ambient credentials. If the application uses session cookies or form login, never copy this setting blindly; keep CSRF protection on state-changing operations and test `403` when a CSRF token is missing.

### Role vs. authority

- `hasRole("ADMIN")` checks authority `ROLE_ADMIN` by default.
- `hasAuthority("SCOPE_orders.read")` checks the **exact string** `SCOPE_orders.read`.
- A JWT with `scope="orders.read"` may be mapped to `SCOPE_orders.read` by the standard converter, while systems with custom claims or a custom `JwtAuthenticationConverter` need dedicated tests.
- `@WithMockUser(roles="ADMIN")` grants `ROLE_ADMIN`, **not** `SCOPE_orders.read`.

Permission tests must match the application's actual permission model; never mix roles and scopes assuming the framework converts between them automatically.

## 5. A Valid JWT Does Not Mean Every Claim Is Business-Trusted

An access token often carries fields like:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-a",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "tenant_id": "tenant-a",
  "exp": 1893456000
}
~~~

This is an illustrative payload, **not a signed token**. The application must validate per policy: signature using a trusted key, allowed algorithm, issuer, expiry/`nbf`, audience if required by the API, and accurate authority mapping. Never use `ObjectMapper` to decode a payload and trust `sub`/`tenant_id` without signature verification.

### Authentication cases to keep distinct

| Case | Expected result | Notes |
| --- | --- | --- |
| Missing `Authorization` | `401` on protected endpoints | Does not enter controller |
| Malformed `Authorization: Bearer ...` | `401` | Does not fall back to anonymous success |
| Expired JWT | `401` | Signed token is no longer valid |
| Invalid signature | `401` | Modified payloads rejected |
| Untrusted issuer | `401` | Validate issuer explicitly |
| Mismatched audience | `401` if API policy requires audience | Do not rely solely on signature/issuer |
| Token lacking authority | `403` after authentication | Distinct from invalid token |
| Valid token, right permissions | Proceed to resource check | May yield `200` or `404` |
| Missing or wrong-type `tenant_id` claim | Reject per policy | Never fall back to request values for missing claims |

In some configurations, invalid-token errors go through `BearerTokenAuthenticationEntryPoint`, whereas authenticated principals lacking permission go through `AccessDeniedHandler`. The exact `WWW-Authenticate` header and response body depend on the authentication mechanism and custom handlers. Never require every service to emit `{"error":"unauthorized"}` JSON unless its handler publishes that shape.

## 6. Schema and Entity Enabling Record-Level Permission Checks

A key practice is using a real DB to verify IDOR/tenant isolation. Illustrative orders table:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    owner_sub VARCHAR(120) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(24) NOT NULL
);

CREATE INDEX idx_orders_scope
    ON orders(tenant_id, owner_sub, id);
~~~

JPA entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "orders")
class OrderEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false, length = 80)
    private String tenantId;

    @Column(name = "owner_sub", nullable = false, length = 120)
    private String ownerSub;

    @Column(name = "sku", nullable = false, length = 80)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "status", nullable = false, length = 24)
    private String status;

    protected OrderEntity() {}

    OrderEntity(String tenantId, String ownerSub,
                String sku, int quantity) {
        this.tenantId = tenantId;
        this.ownerSub = ownerSub;
        this.sku = sku;
        this.quantity = quantity;
        this.status = "CREATED";
    }

    Long getId() { return id; }
    String getTenantId() { return tenantId; }
    String getOwnerSub() { return ownerSub; }
    String getSku() { return sku; }
    int getQuantity() { return quantity; }
    String getStatus() { return status; }
}
~~~

Repository:

~~~java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, Long> {
    Optional<OrderEntity> findByIdAndTenantIdAndOwnerSub(
            Long id, String tenantId, String ownerSub);

    boolean existsByTenantIdAndSku(
            String tenantId, String sku);
}
~~~

**Scoped queries** like `findByIdAndTenantIdAndOwnerSub` constrain read rows inside the SQL statement itself. By contrast, calling `findById(id)` and checking tenant afterward makes it easy to forget authorization in a new endpoint, batch loader, or internal call path. Never treat an index as an authorization mechanism; indexes only support query performance.

In complex architectures, ownership may involve group roles, organizations, or attribute-based access control (ABAC) policies. Repository/service predicates must express the exact policy; owner-only is a simple contract for learning the principle.

## 7. Service: Protecting Operations and Data Scope

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

record OrderResponse(
        Long id, String sku, int quantity, String status) {}

record CreateOrderRequest(String sku, int quantity) {}

@Service
class OrderApplicationService {
    private final OrderRepository repository;

    OrderApplicationService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderResponse read(
            long id, String subject, String tenantId) {
        requireIdentity(subject, tenantId);

        return repository.findByIdAndTenantIdAndOwnerSub(
                    id, tenantId, subject)
                .map(OrderApplicationService::toResponse)
                .orElseThrow(() ->
                    new ResponseStatusException(
                        HttpStatus.NOT_FOUND));
    }

    @Transactional
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    public OrderResponse create(
            CreateOrderRequest input,
            String subject,
            String tenantId) {
        requireIdentity(subject, tenantId);
        if (input == null
                || input.sku() == null
                || input.sku().isBlank()
                || input.quantity() <= 0) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST);
        }

        OrderEntity saved = repository.save(
                new OrderEntity(
                    tenantId, subject,
                    input.sku(), input.quantity()));
        return toResponse(saved);
    }

    private static void requireIdentity(
            String subject, String tenantId) {
        if (subject == null || subject.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException(
                    "Missing trusted identity claims");
        }
    }

    private static OrderResponse toResponse(OrderEntity entity) {
        return new OrderResponse(
                entity.getId(),
                entity.getSku(),
                entity.getQuantity(),
                entity.getStatus());
    }
}
~~~

### Two distinct control layers

1. `@PreAuthorize` protects the service method by authority, including when invoked from other Spring entry points through the proxy.
2. `findByIdAndTenantIdAndOwnerSub` protects **the record itself**. A principal with general `orders.read` authority still cannot read another user's or tenant's row.

In this example, failing to find a row after the scoped query returns `404`. That means "non-existent" and "outside permitted scope" produce the same response. This intentionally reduces resource enumeration, though it **does not** guarantee hiding all timing or behavioral differences.

**Proxy warning:** `@PreAuthorize` under Spring AOP proxies normally does not fire when a method in the same bean calls `this.protectedMethod()`. Internal call paths must be designed not to bypass authorization; never rely solely on annotations without testing entry points. Security filters protect only HTTP paths, whereas service/repository policies also protect consumers, schedulers, GraphQL, and RPC when properly invoked.

## 8. Controller Reads Identity Only from `SecurityContext`

~~~java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderApplicationService service;

    OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderResponse read(
            @PathVariable long id,
            @AuthenticationPrincipal Jwt jwt) {
        return service.read(
                id,
                jwt.getSubject(),
                jwt.getClaimAsString("tenant_id"));
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @RequestBody CreateOrderRequest input,
            @AuthenticationPrincipal Jwt jwt) {
        OrderResponse result = service.create(
                input,
                jwt.getSubject(),
                jwt.getClaimAsString("tenant_id"));

        return ResponseEntity
                .created(URI.create("/api/orders/" + result.id()))
                .body(result);
    }
}
~~~

Requests without a valid JWT principal are blocked at the filter before reaching the controller under stateless API configuration. When supporting multiple authentication mechanisms, check principal types before casting/binding or introduce a validated abstraction such as `CurrentUser`.

**Never** take `tenantId`/`ownerSub` from arbitrary client-sent body, query, or header values as authority. If a trusted gateway injects a tenant header, ensure the header is authenticated/unspoofable and write integration tests matching that architecture.

### `401` and `403` bodies do not automatically follow `OrderResponse`

Security errors can occur **before** controllers or standard `@ControllerAdvice` run. `AuthenticationEntryPoint` and `AccessDeniedHandler` handle them inside the filter chain. If the API requires `application/problem+json` for 401/403, configure corresponding handlers and assert actual responses; do not assume filter errors match `ProblemDetail` automatically just because the service uses it.

## 9. Three States on the Same GET: The Core Test Suite

To verify that the same endpoint yields `401`, `403`, and `200`, use `spring-security-test` and `MockMvc` with the filter chain **enabled**.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.junit.jupiter.api.Test;

@Test
void withoutJwt_returns401() throws Exception {
    long id = seedOrder("tenant-a", "user-a", "SKU-A");
    mvc.perform(get("/api/orders/{id}", id))
        .andExpect(status().isUnauthorized());
}

@Test
void authenticatedWithoutReadPermission_returns403()
        throws Exception {
    long id = seedOrder("tenant-a", "user-a", "SKU-A");

    mvc.perform(get("/api/orders/{id}", id)
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_profile.read"))))
        .andExpect(status().isForbidden());
}

@Test
void authenticatedAuthorizedOwner_returns200()
        throws Exception {
    long id = seedOrder("tenant-a", "user-a", "SKU-A");

    mvc.perform(get("/api/orders/{id}", id)
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(id))
        .andExpect(jsonPath("$.sku").value("SKU-A"))
        .andExpect(jsonPath("$.status").value("CREATED"));
}
~~~

These methods reside in the Spring test class with `MockMvc` and the `seedOrder` helper in the next section; `@Test` and matcher imports are shown illustratively. The goal is not testing a plain Java controller method, but testing a **request traversing the Spring Security filter chain, controller, service, repository, and real database**.

### Why is `with(jwt())` useful yet insufficient?

`spring-security-test`'s `jwt()` builds a test authentication and attaches it to the request. It is great for testing **URL/method/resource authorization** quickly. However, it **does not verify JWT signature, issuer, audience, or a real `JwtDecoder`** the way a raw Bearer token request does. Passing `authorities(...)` directly also **assigns authorities manually**, proving nothing about whether the production converter maps the `scope` claim to that string.

Therefore, split tests into two groups: a permission matrix using `jwt()`, and real token authentication tests using the `Authorization` header, decoder, and JWKS.

## 10. Test Class with PostgreSQL Testcontainers and Real Security Filters

Example environment: Spring Boot 3.x with `@ServiceConnection`, Spring Security, Spring Data JPA, Spring TestContext, JUnit 5, and a PostgreSQL container.

~~~java
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc // Never addFilters=false
@Testcontainers
@Import(OrderAuthorizationIT.RejectedRawTokenDecoder.class)
class OrderAuthorizationIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @TestConfiguration(proxyBeanMethods = false)
    static class RejectedRawTokenDecoder {
        @Bean
        JwtDecoder jwtDecoder() {
            return rawToken -> {
                throw new BadJwtException(
                    "Raw tokens are rejected in this test class");
            };
        }
    }

    @Autowired MockMvc mvc;
    @Autowired OrderRepository repository;

    private final List<Long> createdIds = new ArrayList<>();

    private long seedOrder(
            String tenantId, String ownerSub, String sku) {
        OrderEntity saved = repository.saveAndFlush(
                new OrderEntity(
                    tenantId, ownerSub, sku, 1));
        createdIds.add(saved.getId());
        return saved.getId();
    }

    @AfterEach
    void cleanup() {
        for (Long id : createdIds) {
            repository.deleteById(id);
        }
    }

    // @Test methods from Sections 9, 11, and 12 belong in this class.
}
~~~

**Reason for the `JwtDecoder` test bean:** The resource server requires a decoder bean, while the `jwt()` suite tests permissions **rather than cryptographic JWT validation**. This example decoder rejects all raw tokens so an invalid-token case can be tested without calling an identity provider. A separate test suite for real JWTs must replace this bean with a real decoder and controlled test keys/JWKS.

For projects with specialized issuer/JWK configurations, adjust the test context to avoid duplicate beans and Internet calls. The database container needs real migrations for `orders`; you can enable `spring.jpa.hibernate.ddl-auto=validate` to verify the schema. All test examples assume appropriate runtime setup and dependencies; this is not a complete standalone Java project.

### Never accidentally disable filters

`@AutoConfigureMockMvc(addFilters = false)` or building standalone `MockMvc` without Spring Security filters destroys the meaning of `401/403` tests. When testing security integration, keep filters enabled and run requests through the Spring context. If a test only passes when filters are off, that signals missing fixture or authentication design—not a reason to disable security.

## 11. Invalid Raw JWT Test Differs from Missing-Authority Test

With Section 10's test decoder, any raw Bearer token is rejected by the decoder:

~~~java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@Test
void invalidBearerToken_returns401() throws Exception {
    long id = seedOrder("tenant-a", "user-a", "SKU-A");

    mvc.perform(get("/api/orders/{id}", id)
            .header("Authorization", "Bearer invalid-token"))
        .andExpect(status().isUnauthorized());
}
~~~

This test proves **a Bearer token failure traverses the filter and returns 401**, but **does not prove the production parser/validator detects bad signatures or expiration**, because the decoder here is a rejecting stub.

### What do real JWT tests require?

To test real validation, add a dedicated integration suite with:

1. **Test-only RSA/EC signing keys** (never production secrets).
2. A **local JWKS endpoint** via WireMock/MockWebServer or a trusted test issuer.
3. A real `JwtDecoder` (e.g., Nimbus) configured with contract-matching algorithms, issuer, and audience.
4. JWTs signed with the test key containing proper `iss`, `aud`, `sub`, `scope`, `tenant_id`, `iat`, `nbf`, and `exp`.
5. Cases for **valid**, **tampered signature**, **expired**, **wrong issuer**, **wrong audience**, **unknown key ID**, and **insufficient scope**.
6. Verification that the production authority converter maps claims to `SCOPE_orders.read` or expected roles.
7. HTTP client/decoder pointed strictly at the local JWKS server; no public Internet needed in CI.

Never assume configuring `issuer-uri` automatically validates audience across every version/provider. If audience is an API constraint, configure `OAuth2TokenValidator<Jwt>` or equivalent and test it directly.

## 12. Testing 404 on Wrong Tenant vs. 403 on Missing Scope

A user with read scope must still be barred from reading another tenant's order or another user's order in the same tenant.

~~~java
@Test
void readScopeButOtherTenant_returns404() throws Exception {
    long id = seedOrder("tenant-b", "user-b", "SKU-SECRET");

    mvc.perform(get("/api/orders/{id}", id)
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isNotFound());
}

@Test
void readScopeButDifferentOwner_returns404() throws Exception {
    long id = seedOrder("tenant-a", "user-b", "SKU-PRIVATE");

    mvc.perform(get("/api/orders/{id}", id)
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isNotFound());
}

@Test
void missingOrder_returnsSame404() throws Exception {
    // Fixture in isolated test schema; this ID is guaranteed not to exist.
    long absentId = -999999L;

    mvc.perform(get("/api/orders/{id}", absentId)
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isNotFound());
}
~~~

This guards against **IDOR** (*Insecure Direct Object Reference*) or **BOLA** (*Broken Object Level Authorization*). Testing only a user without scope is insufficient; a user with valid scope yet wrong owner/tenant is the higher-value case for catching data leaks.

### 403 or 404 at the resource level?

Both options can be valid:

- `403` when the caller is already permitted to know the resource exists, but lacks permission on it.
- `404` when the application intentionally conceals the existence of out-of-scope resources.

Never return `404` merely to mask logic bugs or turn every `AccessDeniedException` into not-found. Policies must be explicit and tested consistently. Scoped queries help return the same 404 for absent and out-of-scope IDs, though you must also prevent leaks via response messages, timing, and other endpoints.

## 13. Testing Write Permissions and Verifying Database Unchanged When Rejected

Checking HTTP status is necessary but **insufficient**: if a request returns `403` after already inserting, updating, or emitting an event, that is a critical defect.

~~~java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;
import org.springframework.http.MediaType;
import java.util.UUID;

@Test
void readerCannotCreateOrder_andDbRemainsUnchanged()
        throws Exception {
    String sku = "DENIED-" + UUID.randomUUID();

    mvc.perform(post("/api/orders")
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read")))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"sku":"%s","quantity":2}
                """.formatted(sku)))
        .andExpect(status().isForbidden());

    assertThat(repository.existsByTenantIdAndSku(
            "tenant-a", sku)).isFalse();
}

@Test
void writerCanCreateOrderWithTrustedIdentity()
        throws Exception {
    String sku = "ALLOWED-" + UUID.randomUUID();

    var result = mvc.perform(post("/api/orders")
            .with(jwt()
                .jwt(token -> token
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.write")))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"sku":"%s","quantity":2}
                """.formatted(sku)))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.sku").value(sku))
        .andReturn();

    // Verify data was persisted with owner/tenant taken from token.
    String location = result.getResponse().getHeader("Location");
    assertThat(location).startsWith("/api/orders/");

    long id = Long.parseLong(
            location.substring(location.lastIndexOf('/') + 1));
    createdIds.add(id);

    OrderEntity persisted =
            repository.findById(id).orElseThrow();
    assertThat(persisted.getTenantId())
            .isEqualTo("tenant-a");
    assertThat(persisted.getOwnerSub())
            .isEqualTo("user-a");
    assertThat(persisted.getQuantity()).isEqualTo(2);
}
~~~

In this example, POST uses a token with write scope; the service takes owner/tenant from the authenticated principal's claims. If a client also sends `tenantId`/`ownerSub` in the body, the server must **ignore those values for authorization** or reject unknown fields per input contract. Write a dedicated owner/tenant spoofing test to prove this.

For negative tests, asserting the DB remained unchanged is reliable only when observing the right database and transaction. If the controller triggers side effects outside the DB (Kafka, email, HTTP reserve), assert no unintended events or external calls succeeded.

### Token missing `tenant_id`

A JWT with valid scope yet missing `tenant_id` must never default to reading all tenants. In the sample service, `requireIdentity` rejects with `AccessDeniedException`. Tests should assert `403` (or the published policy), while checking no overly broad query/service call ran and nothing wrote to the DB.

## 14. Do Not Use HTTP Statuses Mechanically

### 401: does not always include a JSON body

With a Bearer resource server, `401` usually includes `WWW-Authenticate: Bearer`. With Basic auth it may include a `Basic` challenge; with form-login it may redirect `302`. Customized security entry points may emit ProblemDetail JSON. Tests should assert what the **API actually publishes**.

### 403: could be CSRF, not missing authority

If an application uses session cookies and CSRF protection, a POST without a CSRF token may get `403` even when the user holds the required role/authority. That outcome does not prove operation authorization works.

MockMvc example for **session-based form login**:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

mvc.perform(post("/api/orders")
        .with(user("writer").roles("WRITER"))
        .contentType(MediaType.APPLICATION_JSON)
        .content(validJson))
    .andExpect(status().isForbidden()); // may be due to CSRF

mvc.perform(post("/api/orders")
        .with(user("writer").roles("WRITER"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content(validJson));
        // Final expectation depends on ROLE_WRITER rule and controller.
~~~

This snippet illustrates the mechanism and does not run under the stateless Bearer config in Section 4. To test POST permissions in a session-based app, use a principal with the proper authority/role, include valid CSRF when required, and **only then** evaluate authorization.

### 200: body must belong to the right identity

Returning `200` with another user's data is an access control failure despite the "success" status. Assert fields, tenant/owner scope, and the absence of forbidden records; checking status alone will not catch the bug.

### 404: can be a deliberate security decision

With BOLA/IDOR, 404 can hide whether another tenant's order exists. Conversely, for an administrative API exposing resource permission boundaries, 403 may fit better. Do not conflate the two without a clear policy.

## 15. Authentication and Authorization Must Be Tested Across Multiple Entry Points

In an integrated system, the same service may be called from:

- REST controllers (GET/POST/PUT/PATCH/DELETE).
- GraphQL resolvers.
- Messaging consumers (Kafka/RabbitMQ).
- Scheduled jobs or background executors.
- Internal RPC endpoints.
- Another method/service in the same process.

HTTP security filters **do not protect** calls that do not enter over HTTP. Depending on architecture, use `@PreAuthorize`, policy services, tenant-aware repositories, and trusted service principals. For consumers/schedulers without a logged-in user, define an explicit **service identity** and its permitted scope; never fall back silently to an all-powerful default principal.

### Common bypasses

| Call path | Risk | Test needed |
| --- | --- | --- |
| Controller calls unscoped service directly | URL check passes yet leaks cross-tenant order | Authenticated cross-tenant GET |
| Service method bypasses Spring proxy | `@PreAuthorize` does not execute | Test entry point calling through real bean |
| GraphQL field resolver hits repository directly | Skips REST service guards | GraphQL BOLA test |
| Message consumer takes tenant from payload | Payload spoofs tenant/owner | Consumer authorization/policy test |
| `@Async` runs on another thread | `SecurityContext` missing or mispropagated | Async principal/tenant propagation test |
| Background job uses overly broad service credential | Reads/writes wrong tenant | Multi-tenant fixtures, least privilege |
| Cache keyed solely by `orderId` | Leaks results across users/tenants | Requests from two principals, cache isolation |

When using `@Async`, propagate security context via Spring's supported mechanisms or pass **verified identity** explicitly as controlled data. Never share a mutable `SecurityContext` across threads manually.

## 16. Testing Authorization at the Database: Entities, Rows, and Batch Queries

In a multi-tenant database, query-level filtering is a vital line of defense:

~~~java
Optional<OrderEntity> findByIdAndTenantIdAndOwnerSub(
        Long id, String tenantId, String ownerSub);
~~~

Compared to:

~~~java
OrderEntity order = repository.findById(id).orElseThrow();
return toResponse(order); // easy to forget tenant/owner check
~~~

When exposing list endpoints, never test only single-ID GET and use `findAll()` for lists. Every query path must be scoped—such as `findByTenantIdAndOwnerSubOrderByIdAsc` with pagination. In systems using PostgreSQL Row-Level Security (RLS), the database adds another defense layer, though tests must run under the real DB role and session tenant context; connection pools must never leak session state across requests.

### Cross-tenant control fixture

Create four orders:

| Order | Tenant | Owner | Purpose |
| --- | --- | --- | --- |
| A1 | `tenant-a` | `user-a` | Positive: allowed to read |
| A2 | `tenant-a` | `user-b` | Same tenant, different owner |
| B1 | `tenant-b` | `user-a` | Same subject string, different tenant |
| B2 | `tenant-b` | `user-b` | Different tenant and owner |

With token `sub=user-a`, `tenant_id=tenant-a`, scope `orders.read`:

- A1 returns 200.
- A2, B1, and B2 return 404 per policy.
- List endpoint returns only A1.
- Query parameters must never override user/tenant to widen scope.
- Without read authority, all GETs return 403 **before** the service exposes data.

A fixture like this catches defects that single-user/single-tenant data would miss.

## 17. Real HTTP, MockMvc, and Token Testing Boundaries

| Test level | Tool | What it proves |
| --- | --- | --- |
| Policy unit | JUnit + plain Java/Mockito | Permission/owner check functions work on mock data |
| MVC security | `@WebMvcTest` + `spring-security-test` | Filters/controller/mappings with mocked dependencies; requires importing security config |
| Full Spring context | `@SpringBootTest + @AutoConfigureMockMvc` | Filters, controller, service, repository, and real DB when configured |
| Real HTTP socket | `@SpringBootTest(RANDOM_PORT)` + HTTP client | HTTP server, headers, TLS/proxy if configured, cookies/redirects, request transactions |
| Real JWT validation | Decoder + local test JWKS / signed JWT | Signature, issuer/audience/expiry/converter under real config |
| Business end-to-end | PostgreSQL/broker Testcontainers + auth | DB commits, events, tenant isolation, and side effects |

**`MockMvc` does not open a real HTTP port by default.** It routes requests through the servlet infrastructure and filter chain, making it great for security integration, yet it does not verify network sockets or proxies. If you need to verify `WWW-Authenticate`, CORS preflight, cookies, or reverse proxy headers in real transport, add a `RANDOM_PORT` or environment-level suite.

### Do not rely on `@WithMockUser` for token validation

`@WithMockUser`/`with(user(...))` inject mock authentication into the security context. They are great for application authorization, yet **skip login and JWT cryptography**. Likewise, `with(jwt())` does not run real signature decoding. Maintain at least one test group sending raw signed tokens in the `Authorization` header whenever JWT handling must be assured.

## 18. Security Bugs Related to HTTP Methods and Metadata

### CORS does not replace authorization

CORS dictates which origins browser scripts may send/read cross-origin responses from. It does not replace API authentication/authorization, and non-browser clients can send requests directly. CORS tests are necessary for browser-facing APIs, but passing CORS never proves owner/tenant isolation.

### OPTIONS and preflight

Browsers can send `OPTIONS` preflight before cross-origin requests. When configuring CORS, test `OPTIONS`/headers per contract; avoid forcing preflight to carry a Bearer token when browsers do not send one.

### HEAD, DELETE, PATCH, and method mismatches

Spring MVC may handle `HEAD` via `GET` mappings depending on framework behavior. URL authorization matchers must reflect all exposed methods. Never permit `GET` while leaving `PATCH`/`DELETE` under an overly broad fallback rule, or accidentally permitting an administrative path.

### Header forwarding and identity spoofing

Client-supplied `X-User-Id`/`X-Tenant-Id`/`X-Forwarded-*` headers must never be trusted blindly. If a gateway authenticates and injects headers, the backend must guard that trust boundary (mTLS/private network, stripping client headers, signed context, or equivalent). Tests from an external client carrying forged headers must fail authorization.

### Error bodies and information disclosure

401/403/404 responses must never expose stack traces, access tokens, sensitive internal permission names, or raw SQL exceptions. If the API uses `ProblemDetail`, assert `status`, `code`, and normalized messages. Never log full Bearer tokens in test logs.

## 19. Transactions, Messages, and Side Effects on Rejected Requests

Suppose POST order performs:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as Security Filter
    participant S as OrderService
    participant D as PostgreSQL
    participant O as Outbox/Broker
    C->>F: POST /api/orders
    alt Unauthenticated or missing permission
        F-->>C: 401 or 403
        Note over S,D,O: No write logic executed
    else Write permitted
        F->>S: create(command, trusted identity)
        S->>D: INSERT order
        S->>O: Write outbox in DB tx (if used)
        D-->>S: COMMIT
        S-->>C: 201 Created
    end
~~~

For failure tests:

- Assert HTTP `401`/`403`.
- Assert no new DB row and no status change on existing rows.
- Assert no `OrderCreated` outbox event succeeded.
- Assert no unnecessary outbound calls to inventory/payment when filters rejected the request.
- If requests touch caches or rate counters, verify the expected policy.

**Avoid confusing test rollback with business behavior:** If a `@SpringBootTest + MockMvc` test method is annotated `@Transactional`, synchronous services may join the test transaction and roll back at the end, making it look like "no data was written" even if authorization was bypassed. To prove rejected requests **never execute writes in the first place**, inspect call counts/collaborators and DB state across proper transaction boundaries, and include a positive control proving the endpoint genuinely persists when permitted.

With `RANDOM_PORT`, server requests execute in separate transactions and threads; test rollback **never rolls back** rows committed by the HTTP request. Use explicit cleanup.

## 20. Tests Must Distinguish Different Causes of the Same Status

Several distinct causes can produce `403` or `401`:

| Status | Possible cause | How to isolate with tests |
| --- | --- | --- |
| `401` | No token | Request without `Authorization` |
| `401` | Bad signature/expiry/issuer | Raw token through real `JwtDecoder` |
| `403` | Missing authority | Valid principal, insufficient scope |
| `403` | Missing CSRF | Session-auth POST without token; add `csrf()` to isolate permission |
| `403` | Denied at method/resource | User has URL authority, denied by service policy |
| `404` | Absent ID | Fixture with non-existent ID |
| `404` | Existing ID out of scope | Cross-tenant/owner fixture under existence-hiding policy |
| `200` | Permitted read | Accurate record and content |
| `200` with wrong data | BOLA/tenant leakage | Compare row owner/tenant and response fields |

If missing permission yields `401`, check entry-point, access-denied handler, or authentication state handling. If an invalid token yields `403`, a mock authentication may be active or token validation skipped. If `403` only occurs when CSRF is missing, you have not yet tested role authorization.

## 21. Fixtures, Testcontainers, and CI Isolation

Principles for stable suites:

1. **Unique IDs/SKUs per test:** Use UUIDs or namespaces to prevent collisions; never assume sequences start at 1.
2. **Real DB:** PostgreSQL Testcontainers running migrations; never mock `OrderRepository` in BOLA/tenant persistence suites.
3. **Never delete other tests' data:** Clean up only created IDs, respecting FKs and related outbox rows.
4. **Preserve filters:** Never set `addFilters=false` or use standalone MockMvc when claiming end-to-end security coverage.
5. **Separate auth matrix from JWT crypto:** `jwt()` for permissions; raw signed JWT + local JWKS server for real validation.
6. **Test production role/authority mapping:** Manually granting `SCOPE_orders.read` in a test does not prove scope claims map properly.
7. **Do not share security contexts or caches across tests:** `SecurityContextHolder` must be reset by the framework; DataLoaders/tenant caches must be scoped.
8. **Include both negative and positive controls:** If every test expects failure, a misconfigured API that denies everything passes falsely.
9. **Avoid order dependence:** Each test manages its own fixtures and cleanup; avoid test A creating a user for test B.
10. **Never use production secrets:** Keys and test tokens are suite-generated; JWKS/IdPs are local or approved sandboxes.
11. **Verify async effects with deadlines:** When events/outbox/brokers participate, poll with timeouts rather than arbitrary `Thread.sleep`.
12. **Handle transactional tests carefully:** Ensure DB assertions observe committed changes or prove writes never occurred; never let test rollback mask authorization bugs.

For critical security paths, maintain a suite running over real HTTP sockets with test-signed tokens and isolated DB/broker containers, while keeping broad permission matrices in MockMvc to keep CI fast.

## 22. Practice Exercise

**Context:** A Spring Boot Orders API uses an OAuth2 JWT Resource Server; users carry `sub`, `tenant_id`, and scopes; the `orders` table stores `tenant_id` and `owner_sub`. Each user may read only their own orders within their tenant; writing requires a distinct scope.

Implementation tasks:

1. Create the `orders` table, entity/repository with tenant/owner fields per Section 6, and a PostgreSQL migration.
2. Configure `SecurityFilterChain`: GET requires `SCOPE_orders.read`, POST requires `SCOPE_orders.write`, other paths denied; enable method security.
3. Implement the service checking authority and querying `findByIdAndTenantIdAndOwnerSub`, with the controller reading identity from the verified JWT.
4. Set up `@SpringBootTest + @AutoConfigureMockMvc`, PostgreSQL Testcontainers, and `spring-security-test` without disabling filters.
5. For the **same ID**, test no JWT → `401`, wrong scope → `403`, and valid scope/owner/tenant → `200`.
6. Add a same-tenant different-owner user and a cross-tenant user, verifying GET → `404` per policy.
7. Write POST tests: read-only user → `403` and DB unchanged; write user → `201` and DB records `sub`/`tenant_id` from the token.
8. Send forged `tenantId`/`ownerSub` in body/headers; ensure it cannot read or write on another user's behalf.
9. Add raw signed/invalid/expired/issuer/audience JWT tests using local JWKS and the real converter.
10. If using cookies/sessions, write dedicated missing/valid CSRF tests; never extrapolate stateless Bearer policies to form-login.
11. If outbox/Kafka or HTTP reserve exists, assert `401/403` requests cause zero side effects and valid requests emit events post-commit.
12. Run tests independently and in parallel with isolated fixtures, no hardcoded IDs/secrets, and no dependencies on prior tests.

**Completion criteria:** The suite proves all three states—**unauthenticated → 401**, **authenticated without permission → 403**, **authorized on the right resource → 200/201**—plus **404 per existence-hiding policy**. Beyond HTTP statuses, tests verify payload contents and **zero unauthorized side effects** across DB, messaging, and HTTP dependencies.

## 23. Pre-Review Checklist

| Question | Expected evidence |
| --- | --- |
| Distinguished authentication from authorization? | 401 without token, 403 valid token lacking permission |
| Production JWT decoder genuinely tested? | Raw signed/invalid/expired JWTs against test JWKS |
| Role and scope authority mapping verified? | Assert converter/endpoint with real claims |
| Filter chain active in MockMvc? | No `addFilters=false`, negative and positive controls |
| URL methods require matching scopes? | GET read, POST write; unknown methods/paths denied |
| Service protected for non-HTTP callers? | `@PreAuthorize` and entry-point policy tests |
| Resource-level scope verified? | Cross-tenant and same-tenant-other-owner tests |
| Protected against IDOR/BOLA? | DB-scoped queries and non-leaking responses |
| 401/403/404 bodies/headers match contract? | Entry point and access-denied handler assertions |
| Separated CSRF 403 from missing authority? | Session-auth POST tests with and without `csrf()` |
| Rejected requests alter the DB? | Repository/JDBC assertions + isolated fixtures |
| Events or HTTP side effects emitted on rejection? | Broker/outbox/WireMock verification of zero success actions |
| Permitted requests return accurate data? | 200/201 + accurate ID/owner/tenant/status |
| Security checked on GraphQL/consumers/async if used? | Entry-point and security-context propagation tests |
| CI isolates tokens, keys, DB, and fixtures? | Test JWT keys, Testcontainers, cleanup, no shared secrets |
| Distinguished test rollback from service commit? | Data checked after requests in separate transaction boundaries |

**Remember:** **401** proves the request lacked a valid identity; **403** proves the principal lacked permission for the action; **200/201** succeeds only when both the returned data and side effects belong to the **right user and right tenant**. A secure API verifies filters, methods, resources, and the real database—not just three HTTP status numbers.
