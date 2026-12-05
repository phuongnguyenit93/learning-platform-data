# Testing Tenant Boundaries Between Modules

## 1. Tenant boundaries are a business invariant, not a package rule

In a multi-tenant Spring Modulith application, the `orders` module exposes `OrderCommands.cancel(orderId)` so other modules can call it without accessing `orders.internal`. The `billing` module may listen to `OrderCancelled` to update billing status. Inter-module dependencies can be **completely valid**, yet a critical bug still exists: a call under tenant B's identity modifies tenant A's data.

This is the boundary to verify in the **Security testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module uses `ApplicationModules.verify()` to check module dependencies, `@ApplicationModuleTest` to test behavior, and database/event/integration tests plus CI quality gates to prevent regressions. In this lesson, the focus is on **tenant isolation across public module APIs, repositories, and application events**; architecture tests serve as an additional layer, not a replacement for authorization.

**Core invariant:** for a `cancel(orderId)` call under a `tenant-a` principal:

- Only `orders` rows belonging to `tenant-a` may be modified.
- If the same `orderId` exists in `tenant-b`, `tenant-b`'s row must not be touched.
- `OrderCancelled` is emitted only when the mutation succeeds, carrying the `tenantId` derived from a **trusted** identity.
- `billing`'s listener only updates projections with **the same (`tenantId`, `orderId`) pair**.
- Missing authority, missing verified tenant, or no matching row must **fail closed**, emitting no events and causing no side effects.

```mermaid
flowchart LR
    REQ["Caller / JWT<br/>tenant-a + orders:cancel"] --> API["orders.OrderCommands.cancel"]
    API --> AUTH["Method security<br/>authority check"]
    AUTH --> TENANT["TenantIdentity<br/>trusted JWT claim"]
    TENANT --> DB[("orders table<br/>WHERE tenant_id = tenant-a")]
    DB --> EVT["OrderCancelled<br/>tenantId + orderId"]
    EVT --> BILLING["billing listener"]
    BILLING --> PROJ[("billing_projection<br/>WHERE tenant_id = tenant-a")]
    OTHER[("tenant-b rows")] -.->|"Must remain untouched"| DB
```

### Why single-tenant tests are too weak

If you only seed one `tenant-a` order with `orderId=42`, a buggy SQL statement `UPDATE orders SET status='CANCELLED' WHERE order_id=?` still passes. For tests to catch leaks, intentionally seed **two rows with the same `orderId` belonging to two different tenants**. An UPDATE missing `tenant_id` modifies both rows and forces the test to fail.

| Verification layer | Question | Tool |
| --- | --- | --- |
| Authentication/tenant selection | Where does tenant come from, and is it trustworthy? | Spring Security test principal, JWT integration |
| Public module API | Are callers missing scope blocked before mutation? | `@ApplicationModuleTest` + method security |
| Data access | Does SQL filter by tenant **at the point of write**? | PostgreSQL Testcontainers |
| Cross-module events | Do events and listeners preserve tenant scope? | Spring event integration + database assertions |
| Architecture | Do other modules depend on forbidden implementations? | `ApplicationModules.verify()` |
| CI | Do negative tests actually run and block merges? | Required checks, JUnit reports |

## 2. Trusted tenant source: verified JWT claim, not self-declared headers

For this example, the identity provider issues a JWT containing a `tenant_id` claim representing the **authorized tenant** for the request. In production, configure `JwtDecoder` to verify **signature, issuer, audience, and expiration** and ensure claim issuance and tenant membership policies are sound. Only then should the module read the tenant.

Never take tenant from:

- An `X-Tenant-Id` header or arbitrary query param **without checking membership**.
- A `tenantId` in the request body that callers can freely alter.
- Looking up `orderId` and inferring tenant from a cache without access boundaries.
- `SecurityContextHolder` from an earlier HTTP request on a reused worker thread.
- An event/message published by an unauthenticated source.

In a single active-tenant model issued by the IdP, a resolver can look like this:

```java
// src/main/java/com/example/shop/orders/internal/TenantIdentity.java
package com.example.shop.orders.internal;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.server.resource.authentication
        .JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component
class TenantIdentity {

    String requireTenant() {
        Authentication authentication =
                SecurityContextHolder.getContext()
                        .getAuthentication();

        if (!(authentication instanceof JwtAuthenticationToken jwt)
                || !authentication.isAuthenticated()) {
            throw new AccessDeniedException(
                    "Trusted tenant identity is required"
            );
        }

        String tenantId =
                jwt.getToken().getClaimAsString("tenant_id");

        if (tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException(
                    "Tenant claim is missing"
            );
        }

        return tenantId;
    }
}
```

**Understand accurately:**

- `JwtAuthenticationToken` is the authentication outcome in Spring Security; this resolver **does not verify signatures itself**. That is the responsibility of the security filter and decoder at request ingress.
- `@WithMockUser` creates a different authentication type, so **it is unsuitable for testing this resolver**. Examples use explicitly constructed test `JwtAuthenticationToken` instances or Spring Security Test's `jwt()`.
- MockMvc's `jwt()` also **does not check cryptographic signatures**; it only establishes a test authentication. JWT decoders and claim mapping require separate tests.
- If a user belongs to **multiple tenants** and may select one per request, never simply replace the code above with `request.getHeader("X-Tenant-Id")`. Verify the chosen tenant belongs to the **trusted membership list**, then pass the verified active tenant into the command's scope.

### Enabling method security at the API boundary

```java
// src/main/java/com/example/shop/orders/internal/
// OrdersMethodSecurityConfiguration.java
package com.example.shop.orders.internal;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method
        .configuration.EnableMethodSecurity;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class OrdersMethodSecurityConfiguration {
}
```

`@PreAuthorize` only works when calls pass through a **Spring-managed proxy** and method security is enabled. Other modules must inject the public API rather than using `new` or referencing the implementation directly to bypass the interceptor.

## 3. Public `orders` API: tenant scope before emitting events

Minimal structure of the two modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderCommands.java
│   ├── OrderCancelled.java
│   └── internal
│       ├── TenantIdentity.java
│       ├── OrderCommandService.java
│       ├── OrderWriteRepository.java
│       ├── JdbcOrderWriteRepository.java
│       ├── OrderHttpController.java
│       └── OrdersMethodSecurityConfiguration.java
└── billing
    └── internal
        └── BillingCancellationListener.java
```

Public API does not accept a self-declared `tenantId`:

```java
// src/main/java/com/example/shop/orders/OrderCommands.java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    void cancel(UUID orderId);
}
```

Public event carries the **service-verified tenant**, never bearer tokens or the entire `SecurityContext`:

```java
// src/main/java/com/example/shop/orders/OrderCancelled.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderCancelled(
        UUID eventId,
        String tenantId,
        UUID orderId
) {
}
```

Implementing service:

```java
// src/main/java/com/example/shop/orders/internal/
// OrderCommandService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderCancelled;
import com.example.shop.orders.OrderCommands;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCommandService implements OrderCommands {

    private final TenantIdentity tenantIdentity;
    private final OrderWriteRepository orders;
    private final ApplicationEventPublisher events;

    OrderCommandService(
            TenantIdentity tenantIdentity,
            OrderWriteRepository orders,
            ApplicationEventPublisher events) {
        this.tenantIdentity = tenantIdentity;
        this.orders = orders;
        this.events = events;
    }

    @Override
    @Transactional
    @PreAuthorize("hasAuthority('orders:cancel')")
    public void cancel(UUID orderId) {
        if (orderId == null) {
            throw new IllegalArgumentException("orderId required");
        }

        String tenantId = tenantIdentity.requireTenant();
        int changed = orders.cancelInTenant(tenantId, orderId);

        if (changed != 1) {
            throw new AccessDeniedException(
                    "Order not found or cancellation not permitted"
            );
        }

        events.publishEvent(new OrderCancelled(
                UUID.randomUUID(), tenantId, orderId
        ));
    }
}
```

**Why keep both `@PreAuthorize` and the tenant predicate?**

- `@PreAuthorize` checks **functional authority** on the public API.
- `TenantIdentity` requires a tenant from an authenticated source.
- `cancelInTenant(...)` enforces **object-level scope in the database**, even if a caller knows another tenant's UUID.
- Only when exactly one row changes state does the service emit the event. Exceptions never disclose which tenant owns another UUID.

In this example, `@Transactional` wraps the mutation and Spring event publication. With a synchronous `@EventListener` and JDBC on the same datasource, `billing`'s listener can join the current transaction. If switching to `@Async`, `@TransactionalEventListener(AFTER_COMMIT)`, or a broker, **transaction and identity behavior changes** and needs separate tests; never assume two systems commit atomically.

HTTP controller:

```java
// src/main/java/com/example/shop/orders/internal/
// OrderHttpController.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderCommands;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderHttpController {

    private final OrderCommands commands;

    OrderHttpController(OrderCommands commands) {
        this.commands = commands;
    }

    @PostMapping("/{orderId}/cancel")
    public ResponseEntity<Void> cancel(
            @PathVariable("orderId") UUID orderId) {
        commands.cancel(orderId);
        return ResponseEntity.noContent().build();
    }
}
```

Another module can inject and call `OrderCommands` and be subject to the **same policy**. Authorization must not live **only on the controller**, because inter-module Java callers do not pass through the HTTP filter chain.

## 4. Isolation in the database and in another module's listener

### Schema designed around a composite tenant key

```sql
CREATE TABLE orders (
    tenant_id VARCHAR(80) NOT NULL,
    order_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);

CREATE TABLE billing_projection (
    tenant_id VARCHAR(80) NOT NULL,
    order_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
```

Even when `orderId` values are globally random UUIDs, every sensitive query must still **constrain by tenant**. The composite key here makes bug detection crystal clear: two tenants can share the **same `orderId`** to catch SQL statements missing the predicate.

Write port for `orders`:

```java
// src/main/java/com/example/shop/orders/internal/
// OrderWriteRepository.java
package com.example.shop.orders.internal;

import java.util.UUID;

interface OrderWriteRepository {
    int cancelInTenant(String tenantId, UUID orderId);
}
```

JDBC adapter:

```java
// src/main/java/com/example/shop/orders/internal/
// JdbcOrderWriteRepository.java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class JdbcOrderWriteRepository implements OrderWriteRepository {

    private final JdbcTemplate jdbc;

    JdbcOrderWriteRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public int cancelInTenant(String tenantId, UUID orderId) {
        return jdbc.update(
                """
                UPDATE orders
                   SET status = 'CANCELLED'
                 WHERE tenant_id = ?
                   AND order_id = ?
                   AND status = 'CONFIRMED'
                """,
                tenantId, orderId
        );
    }
}
```

The predicates `tenant_id = ?`, `order_id = ?`, and `status = 'CONFIRMED'` reside **in the same UPDATE statement**. Never do merely:

```java
// Anti-pattern: check tenant in SELECT, then UPDATE only by orderId.
// boolean allowed = repository.belongsToTenant(orderId, tenantId);
// if (allowed) repository.cancelById(orderId);
```

Concurrent changes can occur between SELECT and UPDATE; omitting the tenant predicate on the write statement can even overwrite another tenant's row. That is a **TOCTOU** risk. Database-level conditions must be verified with integration tests and cannot be proven by Mockito.

### `billing` must preserve tenant in every projection update

```java
// src/main/java/com/example/shop/billing/internal/
// BillingCancellationListener.java
package com.example.shop.billing.internal;

import com.example.shop.orders.OrderCancelled;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
class BillingCancellationListener {

    private final JdbcTemplate jdbc;

    BillingCancellationListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @EventListener
    public void on(OrderCancelled event) {
        jdbc.update(
                """
                UPDATE billing_projection
                   SET status = 'CANCELLED'
                 WHERE tenant_id = ?
                   AND order_id = ?
                   AND status = 'OPEN'
                """,
                event.tenantId(), event.orderId()
        );
    }
}
```

The Java dependency path is **`billing → orders`** via the public event `orders.OrderCancelled`. The listener does not import `orders.internal`; Spring Modulith can statically verify this dependency. Billing's SQL updates only the table owned by billing in this example, without directly reading orders' internal repository.

**Security boundary limitation to state clearly:** `tenantId` inside the event is **routing metadata, not authentication**. This example trusts events created **in-process from an authorized command**. If events arrive from Kafka/RabbitMQ or an endpoint exposed to external publishers, the consumer must verify origin, publish permissions, schema/provenance, and/or cross-check business records. Simply copying `tenantId` from an untrusted message into `WHERE` **is not sufficient** for tenant protection.

## 5. Module test: authority, tenant scope, and no event emitted on denial

The goal of `@ApplicationModuleTest` is to test the **real Spring bean/proxy** of the `orders` module, while optionally mocking `OrderWriteRepository` to focus on decision logic. Because the service in section 3 uses `@Transactional`, the test needs a Spring transaction manager; H2 **for module tests only** or a Testcontainers database test can be used, never connecting to production.

Example test using an H2 test datasource and Spring Test's `@RecordApplicationEvents`:

```java
// src/test/java/com/example/shop/orders/internal/
// OrdersTenantModuleTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.example.shop.orders.OrderCancelled;
import com.example.shop.orders.OrderCommands;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication
        .JwtAuthenticationToken;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

@ApplicationModuleTest
@RecordApplicationEvents
@TestPropertySource(properties = {
    "spring.datasource.url=jdbc:h2:mem:tenant_module;DB_CLOSE_DELAY=-1",
    "spring.datasource.driver-class-name=org.h2.Driver"
})
class OrdersTenantModuleTests {

    @Autowired
    OrderCommands api;

    @Autowired
    ApplicationEvents publications;

    @MockitoBean
    OrderWriteRepository orders;

    // Allows resource server config to load without a real IdP.
    @MockitoBean
    JwtDecoder decoder;

    private void authenticate(String tenant, String authority) {
        var jwtBuilder = Jwt.withTokenValue("synthetic-test-token")
                .header("alg", "none")
                .subject("tester");
        if (tenant != null) {
            jwtBuilder.claim("tenant_id", tenant);
        }
        var jwt = jwtBuilder.build();

        var auth = new JwtAuthenticationToken(
                jwt,
                List.of(new SimpleGrantedAuthority(authority))
        );
        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(auth);
        SecurityContextHolder.setContext(context);
    }

    @AfterEach
    void clearSecurity() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void tenantACommandEmitsTenantAEvent(Scenario scenario) {
        UUID id = UUID.randomUUID();
        authenticate("tenant-a", "orders:cancel");
        when(orders.cancelInTenant("tenant-a", id))
                .thenReturn(1);

        scenario.stimulate(() -> api.cancel(id))
                .andWaitForEventOfType(OrderCancelled.class)
                .matching(event ->
                        event.tenantId().equals("tenant-a")
                        && event.orderId().equals(id))
                .toArrive();

        verify(orders).cancelInTenant("tenant-a", id);
    }

    @Test
    void wrongTenantDoesNotEmitEvent() {
        UUID tenantAOrderId = UUID.randomUUID();
        authenticate("tenant-b", "orders:cancel");

        // Tenant B has no matching row.
        when(orders.cancelInTenant("tenant-b", tenantAOrderId))
                .thenReturn(0);

        assertThrows(AccessDeniedException.class,
                () -> api.cancel(tenantAOrderId));

        verify(orders).cancelInTenant(
                "tenant-b", tenantAOrderId
        );
        assertThat(publications.stream(OrderCancelled.class))
                .isEmpty();
    }

    @Test
    void missingAuthorityNeverCallsRepository() {
        authenticate("tenant-a", "orders:read");

        assertThrows(AccessDeniedException.class,
                () -> api.cancel(UUID.randomUUID()));

        verifyNoInteractions(orders);
        assertThat(publications.stream(OrderCancelled.class))
                .isEmpty();
    }

    @Test
    void missingTenantClaimFailsClosed() {
        authenticate(null, "orders:cancel");

        assertThrows(AccessDeniedException.class,
                () -> api.cancel(UUID.randomUUID()));

        verifyNoInteractions(orders);
        assertThat(publications.stream(OrderCancelled.class))
                .isEmpty();
    }
}
```

**Conditions and scope of proof:**

- `@ApplicationModuleTest` bootstraps the `orders` module; an `OrderCommands` bean is injected through a Spring proxy so `@PreAuthorize` and `@Transactional` operate. Verify that `OrdersMethodSecurityConfiguration` is actually loaded in the module/test context.
- `@MockitoBean JwtDecoder` lets the resource server configuration bootstrap without **connecting to a real IdP**. The module test does not invoke the decoder; verifying JWT signatures, issuer, and audience belongs to a separate test layer.
- The project needs `spring-security-test` if using other test security utilities, `spring-security-oauth2-resource-server`/`spring-security-oauth2-jose` for JWT types, and an H2 test dependency. The H2 setup above is solely for Spring's transaction manager in the module test; the JDBC port is mocked.
- `JwtAuthenticationToken` is constructed directly by the test. It **does not verify JWT signatures**; this test checks only module logic and tenant selection from an already-established authentication.
- `@RecordApplicationEvents` records Spring application events to assert **no event** is emitted after denial, while `Scenario.stimulate(...)` observes real events emitted by the command.
- Do not use `@WithMockUser` with a resolver that only accepts `JwtAuthenticationToken`; that is the wrong principal type and tests could fail for the wrong reason.
- `verifyNoInteractions(orders)` in the missing-authority test confirms the method body never executes. The missing `tenant_id` test confirms the resolver **fails closed before touching the repository**. The wrong-tenant test permits calling the repository with **tenant-b**, which returns 0 and prevents event emission.

**Limitation:** because `orders` is mocked, this test **does not prove SQL has `WHERE tenant_id`**. The database test in section 6 verifies that against PostgreSQL together with the `billing` module.

## 6. End-to-end integration: same `orderId` in two tenants, zero cross-module leakage

The integration test exercises **HTTP MockMvc → Spring Security → public `OrderCommands` → JDBC update `orders` → `OrderCancelled` → `billing` listener → PostgreSQL**. This is a real in-process flow without needing Kafka or real secrets.

### Security filter for the stateless API in the example

```java
// src/main/java/com/example/shop/orders/internal/
// OrdersHttpSecurityConfiguration.java
package com.example.shop.orders.internal;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class OrdersHttpSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {
        return http
                .csrf(csrf -> csrf.disable())
                .sessionManagement(session ->
                        session.sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS
                        ))
                .authorizeHttpRequests(auth ->
                        auth.anyRequest().authenticated())
                .oauth2ResourceServer(oauth ->
                        oauth.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

**Apply CSRF disabling only to stateless bearer APIs with a matching CSRF policy**. For applications using browser cookies/sessions, design and test CSRF accordingly. A production resource server requires a `JwtDecoder` configured to validate issuer, audience, signature, and expiry; tests use a mock decoder **solely to bootstrap the context**, while `jwt()` is a request post-processor creating a fake authentication.

### Spring Boot + PostgreSQL Testcontainers + MockMvc

```java
// src/test/java/com/example/shop/orders/internal/
// TenantBoundaryHttpIT.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class TenantBoundaryHttpIT {

    @Container
    static final PostgreSQLContainer<?> DB =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", DB::getJdbcUrl);
        props.add("spring.datasource.username", DB::getUsername);
        props.add("spring.datasource.password", DB::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcTemplate jdbc;

    @MockitoBean
    JwtDecoder decoder;

    @BeforeEach
    void schemaAndCleanFixtures() {
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                tenant_id VARCHAR(80) NOT NULL,
                order_id UUID NOT NULL,
                status VARCHAR(20) NOT NULL,
                PRIMARY KEY (tenant_id, order_id)
            )
            """);
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS billing_projection (
                tenant_id VARCHAR(80) NOT NULL,
                order_id UUID NOT NULL,
                status VARCHAR(20) NOT NULL,
                PRIMARY KEY (tenant_id, order_id)
            )
            """);

        jdbc.update("DELETE FROM billing_projection");
        jdbc.update("DELETE FROM orders");
    }

    private void seed(String tenant, UUID id) {
        jdbc.update(
                """
                INSERT INTO orders(tenant_id, order_id, status)
                VALUES (?, ?, 'CONFIRMED')
                """, tenant, id);
        jdbc.update(
                """
                INSERT INTO billing_projection(
                    tenant_id, order_id, status
                )
                VALUES (?, ?, 'OPEN')
                """, tenant, id);
    }

    private String statusOf(String table, String tenant, UUID id) {
        // Table name is an internal test constant, never client input.
        String sql = switch (table) {
            case "orders" ->
                    "SELECT status FROM orders "
                    + "WHERE tenant_id=? AND order_id=?";
            case "billing" ->
                    "SELECT status FROM billing_projection "
                    + "WHERE tenant_id=? AND order_id=?";
            default -> throw new IllegalArgumentException("table");
        };
        return jdbc.queryForObject(
                sql, String.class, tenant, id
        );
    }

    @Test
    void tenantBCannotCancelTenantAOrder() throws Exception {
        UUID sharedId = UUID.randomUUID();
        seed("tenant-a", sharedId);

        mvc.perform(post("/api/orders/{id}/cancel", sharedId)
                .with(jwt().jwt(token -> token
                        .subject("bob")
                        .claim("tenant_id", "tenant-b"))
                        .authorities(new SimpleGrantedAuthority(
                                "orders:cancel"))))
                .andExpect(status().isForbidden());

        assertThat(statusOf("orders", "tenant-a", sharedId))
                .isEqualTo("CONFIRMED");
        assertThat(statusOf("billing", "tenant-a", sharedId))
                .isEqualTo("OPEN");
    }

    @Test
    void sameOrderIdInTwoTenantsUpdatesOnlyActiveTenant()
            throws Exception {
        UUID sharedId = UUID.randomUUID();
        seed("tenant-a", sharedId);
        seed("tenant-b", sharedId);

        mvc.perform(post("/api/orders/{id}/cancel", sharedId)
                .with(jwt().jwt(token -> token
                        .subject("alice")
                        .claim("tenant_id", "tenant-a"))
                        .authorities(new SimpleGrantedAuthority(
                                "orders:cancel"))))
                .andExpect(status().isNoContent());

        assertThat(statusOf("orders", "tenant-a", sharedId))
                .isEqualTo("CANCELLED");
        assertThat(statusOf("billing", "tenant-a", sharedId))
                .isEqualTo("CANCELLED");

        assertThat(statusOf("orders", "tenant-b", sharedId))
                .isEqualTo("CONFIRMED");
        assertThat(statusOf("billing", "tenant-b", sharedId))
                .isEqualTo("OPEN");
    }

    @Test
    void validTenantButMissingPermissionCannotMutate()
            throws Exception {
        UUID id = UUID.randomUUID();
        seed("tenant-a", id);

        mvc.perform(post("/api/orders/{id}/cancel", id)
                .with(jwt().jwt(token -> token
                        .subject("alice")
                        .claim("tenant_id", "tenant-a"))
                        .authorities(new SimpleGrantedAuthority(
                                "orders:read"))))
                .andExpect(status().isForbidden());

        assertThat(statusOf("orders", "tenant-a", id))
                .isEqualTo("CONFIRMED");
        assertThat(statusOf("billing", "tenant-a", id))
                .isEqualTo("OPEN");
    }
}
```

**Prerequisites for the example to run:** Spring Boot/JUnit Jupiter, Spring Web/Security/resource server, Spring JDBC, PostgreSQL driver, Testcontainers PostgreSQL/JUnit, and `spring-security-test`; Spring Framework 6.2+ for `@MockitoBean`; `ShopApplication` at root `com.example.shop` scanning both modules. Spring Data/JDBC needs the transaction manager Boot creates from the datasource. In a real project, manage schemas with Flyway/Liquibase; `@BeforeEach` here keeps the lesson **self-contained**.

**Intentional limitations:**

- Tests share one database/container in the class and wipe tables in `@BeforeEach`; **do not run in parallel on the same schema**. To parallelize, use separate schemas/containers or namespaced fixture cleanup.
- `@MockitoBean JwtDecoder` and MockMvc `jwt()` **do not prove JWT signature/issuer/audience validation**. This is a test of **tenant boundaries once authentication is supplied**. Dedicated resource-server/JWT verification tests are required.
- `BillingCancellationListener` is a synchronous `@EventListener`. This test proves cross-module effects in-process, **not** broker consumers, DLTs, or eventual consistency under async delivery.
- The case where `tenant-b` attempts to cancel a `tenant-a`-only order expects 403 because the service deliberately uses a generic "not found or not permitted" error to avoid object existence disclosure. Actual HTTP error mapping must be configured appropriately.
- If the service lacks `@Transactional`/a transaction manager, the event listener could update at an inconsistent point; add dedicated transaction/retry tests if production moves to async or a broker.

### Why are these two tests particularly strong?

`tenantBCannotCancelTenantAOrder` catches APIs handling the wrong tenant. `sameOrderIdInTwoTenantsUpdatesOnlyActiveTenant` specifically catches **UPDATE statements missing the tenant predicate in either module**: if either `orders` or `billing` updates solely by `order_id`, the other tenant's row also changes and assertions fail.

Using only Mockito `verify(repository).cancel...` **cannot catch SQL bugs**; that is why PostgreSQL integration is part of the quality gate.

## 7. Event and async/broker boundaries: never turn `tenantId` into permission

Trust boundary diagram:

```mermaid
sequenceDiagram
    participant HTTP as HTTP authenticated tenant-a
    participant API as orders.OrderCommands
    participant DB as orders DB
    participant EVT as OrderCancelled
    participant BILL as billing listener
    HTTP->>API: cancel(orderId)
    API->>API: Resolve trusted tenant-a
    API->>DB: UPDATE WHERE tenant_id=tenant-a AND order_id=id
    DB-->>API: 1 row
    API->>EVT: OrderCancelled(tenant-a, id)
    EVT->>BILL: In-process event
    BILL->>BILL: Does not read tenant from HTTP SecurityContext
    BILL->>DB: UPDATE billing_projection WHERE tenant_id=tenant-a
```

In this example, the Spring event is published **after the tenant-scoped update succeeds**. The listener uses `event.tenantId()` to **scope its update**, without trying to read tenant from a prior request's `SecurityContextHolder`.

When moving to `@Async`, `@TransactionalEventListener(AFTER_COMMIT)`, or Kafka/RabbitMQ:

- Worker threads typically **lack HTTP `SecurityContext`**; `ThreadLocal` is not automatically propagated across threads or processes.
- Events can be replayed or delivered twice; `eventId` is needed for idempotency along with transaction/outbox/recovery policies as required.
- Source identity differs from tenant metadata. `tenantId` in JSON does not authenticate **who** was permitted to send the message.
- Ingress from a broker requires **publish permissions/service identity, topic ACLs, schema validation, and provenance**. If consumers can receive forged events, filtering only with `WHERE tenant_id=:tenant` does not stop a malicious publisher that knows a tenant ID and order ID.
- Cross-tenant ordering and retries must retain tenant keys in partition, cache, and idempotency keys; never key solely by `orderId` unless globally unique and scoped.
- If a listener writes in a separate DB transaction, test eventual consistency and no-leak behavior after retries/rollbacks rather than inferring atomicity from synchronous Spring event tests.

### Negative tests for untrusted events

Do not use the following test to **claim authorization has been verified**:

```java
// Only tests that the listener can consume this event;
// DOES NOT go through OrderCommands and tenant authorization.
events.publishEvent(new OrderCancelled(
        UUID.randomUUID(), "tenant-a", orderId
));
```

This is merely a **listener contract test**. If untrusted callers can publish events, verify origin at ingress or replace events with authorized commands. A proper broker security test must simulate **untrusted messages**, ensuring validation/rejection or quarantine occurs before side effects rather than letting payloads self-declare tenant scope.

**Never treat tenant IDs as secrets**: tenant IDs can be guessed or exposed in metadata; protection relies on identity, authorization, data predicates, and event provenance—not the secrecy of an identifier string.

## 8. Matrix of negative cases and common bugs

| Scenario | Expected outcome | What happy-path-only tests miss |
| --- | --- | --- |
| Tenant B tries to cancel an order belonging only to tenant A | 403 or policy deny; A's data unchanged | Missing `tenant_id` in UPDATE |
| Both A and B have the same `orderId` | Only the (`tenant-a`, `orderId`) pair changes | UPDATE has `WHERE order_id` without tenant |
| Principal missing `tenant_id` | Deny, repository never called | Fallback to a default or system-wide tenant |
| User in tenant A lacks `orders:cancel` | Deny before mutation | Missing `@EnableMethodSecurity` or `@PreAuthorize` |
| Caller sends `X-Tenant-Id: tenant-b` | Does not switch tenant without verified membership | Trusting headers over validated claims |
| Tenant A queries tenant B's order | No existence/data disclosure outside policy | Read queries or caches not tenant-aware |
| Event carries `tenant-a` from unauthenticated source | Reject/validate provenance before side effects | Trusting every incoming event payload |
| `billing` listener filters by `orderId` without tenant | Must not modify another tenant's projection | Cross-module leak after events |
| Two jobs/tests run on the same schema | Must not interfere with each other | Global table wipe/cleanup |
| Tenant identity stored in ThreadLocal without cleanup | Must not leak tenant into next request/job | Reused worker context |
| Cache key uses only `orderId` | Must not serve another tenant's data | Cache contamination |
| RLS session variable persists across connection pool | Must not "borrow" prior tenant context | Session leakage across pooling |

### Anti-patterns to block with regression tests

**1. Repository updates without a tenant predicate.**

```sql
-- Wrong:
UPDATE orders SET status='CANCELLED'
WHERE order_id = ?;

-- Right for this example:
UPDATE orders SET status='CANCELLED'
WHERE tenant_id = ? AND order_id = ?
  AND status = 'CONFIRMED';
```

**2. Taking tenant from unverified headers.**

```java
// Wrong: caller can forge the header.
String tenantId = request.getHeader("X-Tenant-Id");
repository.cancelInTenant(tenantId, orderId);
```

If business rules allow selecting an active tenant via header, **the header is only a selection request**; the backend must verify membership/entitlements using a trusted identity before establishing a confirmed tenant scope.

**3. Projections/caches keyed only by business ID.**

```java
// Wrong when orderId can collide across tenants:
// cache.get(orderId);
// repository.findById(orderId);

// Right in principle:
// cache.get(new TenantOrderKey(tenantId, orderId));
// repository.findByTenantIdAndOrderId(tenantId, orderId);
```

Both read and write queries need tenant scoping, even when APIs expose hard-to-guess UUIDs.

**4. Having only `@PreAuthorize` without DB guards.**

Even when method security is right, a SQL statement lacking a tenant predicate can modify multiple rows. Likewise, if ownership/tenant changes between precheck and update, conditional mutation or locking is needed to prevent **TOCTOU**.

**5. Using `@WithMockUser` and assuming tenant claims were tested.**

`@WithMockUser` does not construct a `JwtAuthenticationToken` with `tenant_id`. Tests must supply a suitable test JWT authentication or a separately tested tenant-selection policy seam.

**6. Using event listener tests to claim ingress authorization is proven.**

Calling `publishEvent` directly bypasses commands and caller policies. Listener tests verify event handling, not whether the source was authorized to emit the event.

## 9. Architecture verification, database hardening, and CI quality gates

### `ApplicationModules.verify()` checks dependency types, not tenant scope

Example:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` detects if `billing` imports `orders.internal.OrderWriteRepository`, violates a named interface, or creates a dependency cycle. However, it **does not** inspect SQL to check whether `UPDATE` has `tenant_id`, nor does it verify JWT claims or event provenance.

For deeper protection, add project-specific architecture rules (e.g., ArchUnit) preventing modules from importing internal implementations, paired with database tests inspecting real records. **Never claim `verify()` alone is enough to protect multi-tenancy.**

### Defense in depth at the database

With PostgreSQL, consider **Row-Level Security (RLS)** when the threat model warrants it. RLS policies, database role privileges, and tenant session variables must be configured accurately; with connection pooling, set/reset session state per transaction so tenants never leak across requests. An application connecting as a role with `BYPASSRLS` or as table owner can bypass policies depending on PostgreSQL configuration.

**In this lesson**, explicit SQL predicates are the primary mechanism and are tested end-to-end. RLS, if applied, is an **additional defense layer** requiring dedicated integration tests for session contexts, pooled connections, and admin/bypass roles. Never remove tenant filters because "RLS is already enabled."

### Quality gate

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Required check fails"]
    ARCH -->|"Pass"| MODULE["@ApplicationModuleTest: tenant + authority"]
    MODULE -->|"Fail"| BLOCK
    MODULE -->|"Pass"| DB["PostgreSQL: same orderId in 2 tenants"]
    DB -->|"Fail"| BLOCK
    DB -->|"Pass"| EVENT["Cross-module event/projection isolation"]
    EVENT -->|"Fail"| BLOCK
    EVENT -->|"Pass"| API["JWT decoder/claims or broker tests if applicable"]
    API -->|"Fail"| BLOCK
    API -->|"Pass"| READY["Required checks pass"]
```

Example execution commands depending on build setup:

```bash
./mvnw test
./mvnw verify

./gradlew test
./gradlew check
```

- With Maven, `*IT` classes generally require Failsafe/matching config; `mvn test` does not guarantee they ran. Gradle needs an integrationTest task wired into `check` if using a separate source set.
- CI running Testcontainers needs Docker and isolated PostgreSQL schema fixtures; never connect to production/staging DBs with real credentials.
- Never apply `@Disabled` to negative tenant tests or set `continue-on-error: true` on required checks.
- JUnit reports must list cross-tenant, shared-orderId, and missing-authority cases; verify **test discovery**, not just exit code 0.
- On an experimental branch, remove `tenant_id = ?` in either `orders` or `billing` UPDATE: `sameOrderIdInTwoTenantsUpdatesOnlyActiveTenant` **must fail**. Remove `@PreAuthorize`: the missing-authority test must fail. Revert changes after verification.

## 10. Pre-merge checklist and counter-example exercises

### Tenant boundary checklist

- **Tenant selection:** tenant comes from trusted authentication/authorization; headers/bodies are untrusted inputs until validated.
- **Permissions:** public `OrderCommands` enforces method-security policies; tests call the Spring proxy, not `new` on the service.
- **Missing tenant:** missing/blank/invalid claims fail closed; no default or global tenant fallback.
- **Repositories:** reads, writes, queries, counts, and deletes all include tenant predicates; mutations guard tenant and status in **actual SQL**.
- **Database schema:** uniqueness and keys are tenant-scoped when business IDs can collide; indexes and constraints are correct.
- **Side effects:** denied commands alter no data, emit no events, and leave other modules' projections untouched.
- **Events:** `OrderCancelled` carries a verified tenant; listeners update using the (`tenantId`, `orderId`) pair.
- **Trust:** event tenant metadata does not grant authority; broker consumers verify origin and enforce independent tenant policies.
- **Threading:** async workers never rely on HTTP `SecurityContext`; any temporary tenant scope is cleaned up per lifecycle.
- **Caches/RLS:** cache keys are tenant-aware; pooled connections and RLS session state never leak.
- **Architecture:** `ApplicationModules.verify()` enforces module boundaries without replacing SQL/auth tests.
- **CI:** module tests, PostgreSQL Testcontainers tests, negative scenarios, and required checks actually execute.

### Three exercises to verify boundary understanding

**1.** `ApplicationModules.verify()` passes, and both `orders` and `billing` import only public APIs. Yet `billing` updates `WHERE order_id=?`. Is the system tenant-safe?

**Not yet.** Valid Java dependencies do not prove SQL tenant isolation. A test with two tenants sharing the same `orderId` will catch another tenant's row being modified.

**2.** A request carries `X-Tenant-Id: tenant-b`, while the verified JWT confirms the user belongs only to `tenant-a`. May the module accept the header as the active tenant?

**Not directly.** If tenant selection is supported, membership/entitlements and policies for `tenant-b` must be verified against a trusted source. In this example, the active tenant comes from the issuer's claim, so the header cannot alter tenant scope.

**3.** A Kafka consumer receives `OrderCancelled(tenant-b, orderId)` from an unauthenticated source; it runs `WHERE tenant_id='tenant-b'` so it does not touch `tenant-a`. Is that enough protection?

**No.** The sender can still alter `tenant-b`'s own data if it knows the ID. The tenant predicate only narrows row scope; the consumer must still verify **the message origin and publish permissions** before treating the event as a valid command.

**Conclusion:** Testing tenant boundaries between modules requires verifying **identity sources**, **public API authorization**, **database tenant predicates**, **event scoping**, and **side effects in receiving modules**. Strong tests seed two tenants with **the same business ID**, check both permitted and forbidden rows, and add negative cases for authorities and tenant claims. `ApplicationModules.verify()` protects structure; `@ApplicationModuleTest`, PostgreSQL Testcontainers, event integration, and CI required checks protect real tenant isolation.
