# Representing Actor, Permissions, and Tenant Using Need-to-Know Application Data

## 1. Passing Identity and Access Scope Across the Application Boundary

A multi-tenant order management SaaS platform serves multiple organizations using a single application. Each request needs to know:

- **Actor:** who is performing the action (a user or a service account).
- **Tenant:** which organization/scope the data belongs to.
- **Permission:** which actions the actor is allowed to perform.

If the controller reads roles on its own, the use case pulls `SecurityContextHolder` directly, and the repository infers the tenant from a global variable, layers become coupled to the framework and hidden context. This makes testing difficult, makes it easy to forget permission checks in a new channel, and can cause data leaks across tenants.

In Clean Architecture, the inbound adapter authenticates the request and converts the trusted identity into **need-to-know application data**. Input ports accept an explicit context; use cases apply authorization; output ports accept an explicit tenant scope to query the right data. The domain only keeps the actor/tenant concepts that are genuinely relevant to business rules.

This lesson belongs to the **Security** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module aims to separate business policy from UI, databases, and frameworks according to the Dependency Rule, designing entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system remains easy to change.

After this lesson, you will be able to model actor, permission, and tenant with explicit types; map identity from verified authentication; enforce permission checks in use cases; protect tenant scope in persistence adapters; and test both valid and denied access.

## 2. Distinguishing Authentication, Authorization, and Tenant Isolation

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is calling? | Valid token representing actor `U-17` |
| **Authorization** | What is the actor allowed to do? | Has `ORDER_READ` permission |
| **Resource ownership** | Does the actor have rights to a specific record? | Order `O-42` belongs to actor `U-17` |
| **Tenant isolation** | Which data scope is the request operating in? | Only access orders belonging to tenant `T-9` |
| **Audit attribution** | Who performed the action? | Record actor, tenant, and operation in the audit event |

An authenticated actor is **not synonymous** with permission to read every order. Having the `ORDER_READ` permission also does not mean being allowed to read across all tenants. Having a tenant ID in the request also does not prove the actor is a member of that tenant.

The trust flow should be:

```mermaid
flowchart TB
    CLIENT["Client / API request"]
    AUTH["Security adapter<br/>verify token/session"]
    MAP["Identity mapper<br/>ActorContext"]
    PORT["Application input port"]
    UC["Use case<br/>permission + resource rule"]
    READER["Tenant-scoped output port"]
    DB["Persistence adapter<br/>WHERE tenant_id = ?"]
    CLIENT --> AUTH --> MAP --> PORT --> UC --> READER --> DB
```

**The client provides credentials; the security adapter verifies credentials and builds the context.** The client must never decide `actorId`, permission lists, or the active tenant simply by sending those fields in JSON or headers.

## 3. Choosing Need-to-Know Application Data

Do not pass entire framework objects into the application. For example, `Authentication`, `Jwt`, `HttpServletRequest`, `SecurityContext`, and `GrantedAuthority` are Spring Security types. Use cases typically need only a verified subset of data.

A minimal context might include:

| Field | Meaning | Needed in every use case? |
| --- | --- | --- |
| `actorId` | Internal actor identifier | When attribution, ownership, or authorization is needed |
| `tenantId` | Data scope being operated on | For tenant-scoped use cases |
| `permissions` | Verified/mapped capabilities | When the use case makes permission-based decisions |
| `actorType` | User, service account, or system actor | When policies distinguish actor types |
| `correlationId` | Links logs/traces/requests | Useful for operations; not a permission |

**Pass only the data the use case needs.** Do not pass access tokens, refresh tokens, passwords, full JWT claims, or all identity provider roles into the domain or application.

### 3.1. Separating External Roles from Application Permissions

An identity provider might issue roles such as `ROLE_ORDER_READER` or groups such as `finance-ops`. This is how the provider organizes privileges. The application should use capabilities expressed in the language of its use cases, such as `ORDER_READ` or `ORDER_READ_ANY`.

The adapter maps verified roles/groups into application permissions. When changing identity providers or role naming conventions, the application does not need to change as long as the permission semantics remain the same.

Roles do not always map one-to-one to permissions. One role may grant multiple capabilities; one capability may come from multiple roles. This mapping requires explicit configuration and tests.

## 4. Modeling Actor, Tenant, and Permission with Explicit Types

Java 17 example:

```java
// example/domain/ActorId.java
package example.domain;

public record ActorId(String value) {
    public ActorId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid actor ID");
        }
    }
}
```

```java
// example/domain/TenantId.java
package example.domain;

public record TenantId(String value) {
    public TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid tenant ID");
        }
    }
}
```

```java
// example/application/Permission.java
package example.application;

public enum Permission {
    ORDER_READ,
    ORDER_READ_ANY,
    ORDER_UPDATE
}
```

`ActorId` and `TenantId` are value types used in the domain/application because ownership and tenant are part of the order's data model. `Permission` is the vocabulary of application authorization; there is no need to put provider-specific role names from Keycloak, Auth0, or another identity provider into this enum.

### 4.1. Immutable ActorContext

```java
// example/application/ActorContext.java
package example.application;

import example.domain.ActorId;
import example.domain.TenantId;
import java.util.Objects;
import java.util.Set;

public record ActorContext(
        ActorId actorId,
        TenantId tenantId,
        Set<Permission> permissions) {

    public ActorContext {
        Objects.requireNonNull(actorId, "actorId");
        Objects.requireNonNull(tenantId, "tenantId");
        permissions = Set.copyOf(
                Objects.requireNonNull(permissions, "permissions"));
    }

    public boolean has(Permission permission) {
        return permissions.contains(permission);
    }
}
```

`Set.copyOf` creates an externally unmodifiable snapshot, preventing an adapter from mutating permissions after the context is created. The context has no `withRole()` method or API that lets a request add permissions to itself.

Not every use case needs all three fields. If a use case only needs the actor for audit logging, it can take an `ActorId` alone; if it needs a tenant without permissions, it can take a smaller context. The goal is **explicit, minimal dependencies**, not passing a giant security object into every method.

### 4.2. Domain Model Storing Tenant and Owner

```java
// example/domain/Order.java
package example.domain;

import java.util.Objects;

public record Order(
        String id,
        TenantId tenantId,
        ActorId ownerId,
        long totalVnd) {

    public Order {
        if (id == null || id.isBlank() || totalVnd < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(ownerId, "ownerId");
    }

    public boolean isOwnedBy(ActorId actorId) {
        return ownerId.equals(actorId);
    }
}
```

The domain represents owner and tenant because they define the order's scope. It has no knowledge of JWTs, HTTP headers, Spring Security, or identity provider roles.

## 5. Verifying Identity in the Inbound Security Adapter

The adapter can receive a framework-authenticated principal and map it to `ActorContext`. Example using Spring Security Resource Server with JWT:

```java
// example/adapter/security/JwtActorContextMapper.java
package example.adapter.security;

import example.application.ActorContext;
import example.application.Permission;
import example.domain.ActorId;
import example.domain.TenantId;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.security.authentication.AuthenticationCredentialsNotFoundException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;

public final class JwtActorContextMapper {
    private static final Map<String, Set<Permission>> ROLE_MAP = Map.of(
            "ROLE_ORDER_READER", Set.of(Permission.ORDER_READ),
            "ROLE_ORDER_AUDITOR", Set.of(
                    Permission.ORDER_READ, Permission.ORDER_READ_ANY),
            "ROLE_ORDER_EDITOR", Set.of(Permission.ORDER_UPDATE));

    public ActorContext from(JwtAuthenticationToken authentication) {
        if (authentication == null || !authentication.isAuthenticated()) {
            throw new AuthenticationCredentialsNotFoundException(
                    "Request is not authenticated");
        }

        var jwt = authentication.getToken();
        String subject = jwt.getSubject();
        String tenantClaim = jwt.getClaimAsString("tenant_id");
        if (subject == null || subject.isBlank()
                || tenantClaim == null || tenantClaim.isBlank()) {
            throw new BadCredentialsException(
                    "Credential is missing actor or tenant");
        }

        Set<Permission> permissions =
                authentication.getAuthorities().stream()
                        .flatMap(authority -> ROLE_MAP.getOrDefault(
                                authority.getAuthority(), Set.of()).stream())
                        .collect(Collectors.toUnmodifiableSet());

        return new ActorContext(
                new ActorId(subject),
                new TenantId(tenantClaim),
                permissions);
    }
}
```

This is an illustrative adapter. It assumes the Spring Security configuration has already verified signature, issuer, audience, expiration, and required token conditions before creating `JwtAuthenticationToken`. **Do not parse a JWT and trust its claims without verifying signature and issuer.**

`sub` can only be used directly as `ActorId` if the system guarantees it maps stably to an internal actor. If the identity provider uses its own subject, the adapter needs to look up an identity directory to translate it into an internal actor ID. `tenant_id` must also be issued by a trusted issuer and represent a tenant the actor is permitted to select; if membership can be revoked immediately, check active membership instead of trusting a long-lived claim.

Roles are mapped from authorities already converted by Spring after authentication. Roles must not be read from the request body or query parameters. Roles not present in `ROLE_MAP` are ignored; if the system needs to reject tokens containing unknown roles, define that policy explicitly and test it.

Spring Resource Server by default converts OAuth scopes into `SCOPE_xxx` authorities; it does not automatically turn every role claim into `ROLE_xxx`. If using a role claim, configure `JwtAuthenticationConverter`/`JwtGrantedAuthoritiesConverter` to map the trusted claim to the authorities expected by this mapper, or adjust `ROLE_MAP` to match the configured authorities.

## 6. Passing ActorContext Through the Input Port and Checking in the Use Case

The input port receives the business query alongside the actor context:

```java
// example/application/GetOrderDetailsQuery.java
package example.application;

public record GetOrderDetailsQuery(String orderId) {
    public GetOrderDetailsQuery {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }
        orderId = orderId.strip();
    }
}
```

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import example.domain.TenantId;
import java.util.Optional;

public interface OrderReader {
    // Only returns an Order whose tenantId matches the input tenantId.
    Optional<Order> findByIdInTenant(String orderId, TenantId tenantId);
}
```

```java
// example/application/OrderNotFound.java
package example.application;

public final class OrderNotFound extends RuntimeException {
    public OrderNotFound() {
        super("Order not found");
    }
}
```

```java
// example/application/TenantIsolationViolation.java
package example.application;

public final class TenantIsolationViolation extends RuntimeException {
    public TenantIsolationViolation() {
        super("Persistence adapter violated tenant scope");
    }
}
```

```java
// example/application/AccessDenied.java
package example.application;

public final class AccessDenied extends RuntimeException {
    public AccessDenied() {
        super("Not permitted to perform action");
    }
}
```

```java
// example/application/OrderDetails.java
package example.application;

public record OrderDetails(
        String orderId, long totalVnd) {}
```

```java
// example/application/GetOrderDetailsInputPort.java
package example.application;

public interface GetOrderDetailsInputPort {
    OrderDetails execute(
            GetOrderDetailsQuery query, ActorContext actor);
}
```

The interactor checks capability before reading data, then scopes the query by tenant:

```java
// example/application/GetOrderDetailsInteractor.java
package example.application;

import java.util.Objects;

public final class GetOrderDetailsInteractor
        implements GetOrderDetailsInputPort {
    private final OrderReader orders;

    public GetOrderDetailsInteractor(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    @Override
    public OrderDetails execute(
            GetOrderDetailsQuery query, ActorContext actor) {
        Objects.requireNonNull(query, "query");
        Objects.requireNonNull(actor, "actor");

        if (!actor.has(Permission.ORDER_READ)) {
            throw new AccessDenied();
        }

        var order = orders.findByIdInTenant(
                        query.orderId(), actor.tenantId())
                .orElseThrow(OrderNotFound::new);

        if (!order.tenantId().equals(actor.tenantId())) {
            // Fail closed if the adapter returns data outside the requested tenant.
            throw new TenantIsolationViolation();
        }

        if (!order.isOwnedBy(actor.actorId())
                && !actor.has(Permission.ORDER_READ_ANY)) {
            // Hide the existence of orders outside the actor's visible scope.
            throw new OrderNotFound();
        }

        return new OrderDetails(
                order.id(), order.totalVnd());
    }
}
```

In this example:

- `ORDER_READ` grants access to the order-reading feature.
- `ORDER_READ_ANY` permits reading other users' orders **within the same tenant**.
- `findByIdInTenant` enforces querying within the actor's tenant.
- Non-existent orders and orders belonging to others return the same `OrderNotFound` to limit resource enumeration.

`ORDER_READ_ANY` **does not bypass the tenant filter**. Tenant-wide support permissions and cross-tenant administrative permissions are two distinct scopes. If system-wide administrative operations exist, design a separate privileged use case requiring explicit justification/authorization, full auditing, and a verified tenant-selection mechanism.

`TenantIsolationViolation` indicates the adapter violated the security contract; treat it as an internal error, trigger an alert, and never return tenant/resource details to the client.

## 7. Tenant Isolation Must Be Enforced at the Persistence Boundary

Checking the tenant only in the controller is not enough: another adapter or a new use case could forget to filter. The output port makes tenant scope a mandatory part of the contract:

```sql
SELECT id, tenant_id, owner_id, total_vnd
FROM orders
WHERE id = ?
  AND tenant_id = ?;
```

The JDBC adapter takes `TenantId` explicitly:

```java
// example/adapter/jdbc/JdbcOrderReader.java — query part
String sql = """
        SELECT id, tenant_id, owner_id, total_vnd
        FROM orders
        WHERE id = ? AND tenant_id = ?
        """;
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(sql)) {
    statement.setString(1, orderId);
    statement.setString(2, tenantId.value());
    try (var rows = statement.executeQuery()) {
        if (!rows.next()) return Optional.empty();
        return Optional.of(mapOrder(rows));
    }
}
```

Do not build SQL via string concatenation with tenant ID or order ID; use prepared statements. Inspect every query path: find-by-ID, list, count, update, delete, export, batch, and cache keys must all preserve tenant scope.

### 7.1. Updates and Deletes Also Need a Tenant Predicate

```sql
UPDATE orders
SET status = ?
WHERE id = ?
  AND tenant_id = ?;
```

Check the affected row count. If it is 0, the use case can return a not-found/out-of-scope result per contract; do not run an unscoped `SELECT` solely to distinguish the two if doing so would leak resource existence.

### 7.2. Defense in Depth

- **Application:** require `TenantId` in ports, check permissions and ownership.
- **Persistence adapter:** always include the tenant predicate in queries.
- **Database:** where appropriate, use row-level security (RLS), separate schemas/databases, or other policies as an additional defense layer.
- **Tests:** attempt cross-tenant access on read/update/delete and secondary query paths.

RLS does not replace authorization in the application; the application must still protect actions. Conversely, application filters do not replace proper RLS configuration. When using a connection pool with session-level tenant settings, safely reset the context before returning a connection to the pool so subsequent requests do not inherit the previous tenant.

## 8. Actor Context for Background Jobs and Service Accounts

Not every request has an interactive user. Message consumers, scheduled jobs, and service-to-service calls still need a meaningful actor and tenant.

| Invocation Source | Actor | Tenant |
| --- | --- | --- |
| User via REST | Authenticated user ID | Selected and verified tenant |
| GraphQL resolver | Same authenticated identity | Tenant from trusted security context |
| Operational CLI | Operator/service account | Explicitly authorized tenant |
| Scheduled job | Dedicated service actor identity | Tenant for each processing iteration |
| Message consumer | Verified producer/initiator or service actor | Tenant in verified/reconciled message |

Do not create an omnipotent `SYSTEM` actor and reuse it for every job. Grant least privilege to service accounts; for jobs processing multiple tenants, iterate over the authorized tenant list and build a dedicated context for each processing pass.

```java
// example/bootstrap/BillingJobActorContexts.java
package example.bootstrap;

import example.application.ActorContext;
import example.application.Permission;
import example.domain.ActorId;
import example.domain.TenantId;
import java.util.Set;

public final class BillingJobActorContexts {
    private BillingJobActorContexts() {}

    public static ActorContext billingJob(TenantId tenantId) {
        return new ActorContext(
                new ActorId("service:billing-job"),
                tenantId,
                Set.of(Permission.ORDER_READ));
    }
}
```

This factory illustrates a service context permitted to read orders in **one specific tenant**. In a real system, the ability to create system contexts should be restricted to bootstrap/worker orchestration or a dedicated privilege-granting module; never expose a public API allowing clients to pick a service actor.

### 8.1. Passing Context Across Async Boundaries

`ThreadLocal` or `SecurityContextHolder` may be convenient inside a framework adapter, but they are not safe contracts for passing actors across executors, message queues, or coroutines. Context can be lost or leak into another thread or request.

For asynchronous work:

1. Create a message/command containing the required actor ID, tenant ID, and correlation ID.
2. Verify the message origin and integrity; do not trust a tenant field merely because it appears in the payload.
3. Construct a new `ActorContext` based on the consumer/service account's permissions and verified data.
4. Audit both the original actor and the executing actor if the two differ.

Do not pass raw user access tokens into messages or logs unless there is a separately evaluated security requirement.

## 9. Auditing and the Principle of Least Privilege

Having actor/tenant in the application context makes it straightforward to record who performed an operation:

```java
// example/application/AuditEntry.java
package example.application;

import example.domain.ActorId;
import example.domain.TenantId;
import java.time.Instant;

public record AuditEntry(
        ActorId actorId,
        TenantId tenantId,
        String action,
        String resourceId,
        Instant occurredAt,
        String correlationId) {}
```

An audit port can be called by the use case after an important action; the adapter forwards the event to the audit system. Audit records should capture actor, tenant, action, resource, and timestamp as needed—**never bearer tokens, passwords, or full claims**. If auditing is required transactionally with the business change, design an outbox/transaction mechanism rather than best-effort logging.

Principles to uphold:

- **Least privilege:** each actor/service holds only the minimum permissions needed for its task.
- **Deny by default:** missing context, tenant, or permission results in denial.
- **Explicit scope:** tenant is always passed explicitly to tenant-scoped operations.
- **No confused deputy:** a broadly privileged service must not act on an arbitrary client-specified tenant.
- **Auditable elevation:** privileged actions require justification, approver identity, and audit trail.

## 10. Testing Actor, Permission, and Tenant Isolation

### 10.1. Use Case Tests: Owner, Auditor, and Unauthorized Actor

```java
// example/application/GetOrderDetailsInteractorTest.java — JUnit 5
package example.application;

import example.domain.ActorId;
import example.domain.Order;
import example.domain.TenantId;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetOrderDetailsInteractorTest {
    private final TenantId tenant = new TenantId("T-9");
    private final ActorId owner = new ActorId("U-17");
    private final Order order = new Order(
            "O-42", tenant, owner, 250_000L);

    @Test
    void ownerCanReadOwnOrder() {
        OrderReader reader = (id, tenantId) ->
                tenant.equals(tenantId) ? Optional.of(order) : Optional.empty();
        var useCase = new GetOrderDetailsInteractor(reader);
        var actor = new ActorContext(
                owner, tenant, Set.of(Permission.ORDER_READ));

        var result = useCase.execute(
                new GetOrderDetailsQuery("O-42"), actor);

        assertEquals("O-42", result.orderId());
        assertEquals(250_000L, result.totalVnd());
    }

    @Test
    void auditorCanReadAnotherOwnersOrderInSameTenant() {
        OrderReader reader = (id, tenantId) ->
                tenant.equals(tenantId) ? Optional.of(order) : Optional.empty();
        var useCase = new GetOrderDetailsInteractor(reader);
        var auditor = new ActorContext(
                new ActorId("U-20"), tenant,
                Set.of(Permission.ORDER_READ, Permission.ORDER_READ_ANY));

        assertEquals("O-42", useCase.execute(
                new GetOrderDetailsQuery("O-42"), auditor).orderId());
    }

    @Test
    void actorWithoutReadPermissionIsRejectedBeforeStorageAccess() {
        OrderReader reader = (id, tenantId) -> {
            throw new AssertionError("Must not query storage");
        };
        var useCase = new GetOrderDetailsInteractor(reader);
        var actor = new ActorContext(
                owner, tenant, Set.of(Permission.ORDER_UPDATE));

        assertThrows(AccessDenied.class, () -> useCase.execute(
                new GetOrderDetailsQuery("O-42"), actor));
    }

    @Test
    void anotherTenantCannotReadTheOrder() {
        TenantId otherTenant = new TenantId("T-10");
        OrderReader reader = (id, tenantId) ->
                tenant.equals(tenantId) ? Optional.of(order) : Optional.empty();
        var useCase = new GetOrderDetailsInteractor(reader);
        var actor = new ActorContext(
                owner, otherTenant, Set.of(Permission.ORDER_READ));

        assertThrows(OrderNotFound.class, () -> useCase.execute(
                new GetOrderDetailsQuery("O-42"), actor));
    }

    @Test
    void failsClosedIfAdapterReturnsOrderFromDifferentTenant() {
        TenantId otherTenant = new TenantId("T-10");
        OrderReader brokenReader = (id, tenantId) -> Optional.of(order);
        var useCase = new GetOrderDetailsInteractor(brokenReader);
        var actor = new ActorContext(
                owner, otherTenant, Set.of(Permission.ORDER_READ));

        assertThrows(TenantIsolationViolation.class, () -> useCase.execute(
                new GetOrderDetailsQuery("O-42"), actor));
    }
}
```

These tests confirm that permissions are checked before storage access, the owner can read the order, the auditor can read within the tenant, an actor in another tenant cannot read it, and the use case fails closed if the adapter returns the wrong tenant. Tests use a fake reader to verify application policy; they do not yet prove that production SQL always includes a tenant predicate.

### 10.2. Testing Immutable ActorContext

```java
// example/application/ActorContextTest.java — JUnit 5
package example.application;

import example.domain.ActorId;
import example.domain.TenantId;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ActorContextTest {
    @Test
    void copiesPermissionSetAtConstruction() {
        Set<Permission> mutable =
                new HashSet<>(Set.of(Permission.ORDER_READ));
        var context = new ActorContext(
                new ActorId("U-1"),
                new TenantId("T-1"),
                mutable);

        mutable.add(Permission.ORDER_READ_ANY);

        assertFalse(context.has(Permission.ORDER_READ_ANY));
        assertThrows(UnsupportedOperationException.class,
                () -> context.permissions().add(Permission.ORDER_UPDATE));
    }
}
```

### 10.3. Testing the Identity Mapper

Mapper tests should verify:

- Null or unauthenticated `Authentication` is rejected.
- Missing `sub` or tenant claim does not produce a valid context.
- Unmapped roles do not implicitly grant permissions.
- Allowed roles map to the exact expected capabilities.
- The mapper does not read actor/tenant from the request body or query parameters.

Beyond mapper unit tests, integration tests are needed to verify real token validation: signature, issuer, audience, expiry, key rotation, and authority conversion. A test that manually constructs a `JwtAuthenticationToken` **does not prove** the resource server verifies tokens in reality.

### 10.4. Tenant Isolation Integration Tests

For persistence adapters, create at least two tenants with colliding resource IDs if the schema allows, or equivalent data:

1. Write order `O-42` for tenant `T-9`.
2. Call `findByIdInTenant("O-42", T-10)` and verify it does not return `T-9`'s order.
3. Attempt update/delete with the wrong tenant and verify 0 rows are affected.
4. If using RLS, run tests through a real connection pool/transaction and verify the session tenant is reset between two requests.

Application unit tests and persistence integration tests protect two different layers; both are required for sensitive multi-tenant systems.

## 11. Common Design Mistakes

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Reading tenant from a client header and trusting it directly | Users switch to another tenant themselves | Verify membership and build context from trusted identity |
| Passing `Authentication`/`Jwt` into use cases | Application depends on framework/token format | Map to `ActorContext` in the inbound adapter |
| Checking roles only in the controller | Other channels skip authorization | Use cases enforce permission and resource policies |
| Querying by ID without tenant | Guessable IDs allow cross-tenant reads | Require tenant in output ports and every SQL query |
| Using identity provider roles throughout the domain | Domain is locked to the provider | Map roles to permissions in application language |
| Using `ThreadLocal` as the sole context mechanism | Context lost or leaked across async/thread pools | Pass context explicitly via commands/messages |
| `ADMIN` bypasses all tenant filters | Overly broad privilege, hard to audit | Dedicated privileged use case with verified scope and audit |
| Letting clients send `actorId`/`permissions` | Identity/privilege spoofing | Derive from verified authentication |
| Cache keys containing only resource ID | May serve another tenant's data | Include tenant and relevant authorization dimensions in cache key |

## 12. Pre-Release Checklist

1. Does the actor ID come from an authenticated identity and map accurately to an internal actor?
2. Is the tenant ID validly selected/authorized for the actor, rather than merely taken from the client?
3. Does the context contain only data the application truly needs, with no secrets or tokens?
4. Are external roles translated into permissions with stable semantics?
5. Do use cases check both capabilities and ownership/resource policies?
6. Do all tenant-scoped data access ports accept an explicit tenant?
7. Do reads, lists, updates, deletes, exports, caches, and background jobs all preserve tenant scope?
8. Do cross-tenant capabilities have dedicated privileged use cases and auditing?
9. Do async messages verify actor/tenant and avoid relying on `ThreadLocal`?
10. Do tests cover missing permissions, different owners, different tenants, the mapper, and database isolation?

## 13. Self-Assessment Exercises

**Exercise A — Context modeling.** A user may belong to three tenants, but each request operates within only one tenant. Design `ActorContext` and specify where the selected tenant is verified.

*Hint:* The context carries the actor ID and active tenant; the adapter verifies membership/tenant selection against credentials or a trusted directory. Never let the request body grant permissions.

**Exercise B — Role or permission?** The identity provider has a `finance-admin` role. A use case needs to know whether the actor may view orders in their tenant or view all orders.

*Hint:* Map roles to explicit capabilities such as `ORDER_READ` and `ORDER_READ_ANY`; keep tenant boundaries separate.

**Exercise C — Multi-tenant job.** A scheduled job reconciles invoices for 200 tenants.

*Hint:* Use a least-privilege service actor, create a separate context per tenant, query with a tenant predicate, audit each scope, and do not use an empty-tenant context with global privileges.

**Exercise D — Preventing cross-tenant access.** Write tests for read queries and updates with the wrong tenant.

*Hint:* Verify the application passes the right `TenantId`; integration tests confirm SQL `WHERE id = ? AND tenant_id = ?` and 0 updated rows.

## 14. Key Takeaways

**Actor, permission, and tenant are need-to-know application data when they affect actions or resource scope.** Security adapters verify credentials and map identity provider data into an immutable context; use cases check permissions and ownership; output ports enforce tenant scope in data access contracts.

Do not let tokens, framework security types, external roles, or client-declared tenants pass directly into the domain. Pass context explicitly across both synchronous and asynchronous boundaries, apply least privilege, audit privileged actions, and test tenant isolation in both the application and database adapters. In this way, security is enforced at clear boundaries of responsibility without coupling the core to authentication frameworks.
