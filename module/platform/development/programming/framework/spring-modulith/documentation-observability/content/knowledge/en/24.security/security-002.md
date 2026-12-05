# Module data authorization

In a Spring Boot application divided into application modules, defining which module owns which data and which module is allowed to call another module's API helps keep the architecture manageable. However, **a module boundary does not automatically become a security boundary**. A module can be packaged properly according to Spring Modulith and still return another tenant's data if the service or repository does not check access permissions.

Module data authorization must answer three questions:

1. Who is performing the operation?
2. Does that person have permission to perform this type of operation?
3. Does that person have permission to access this specific record, tenant, or data scope?

Spring Security provides authentication and authorization at the request/method level. Spring Modulith helps restrict APIs and dependencies between modules. The repository/query layer ensures data is filtered by tenant, owner, or access policy. These three layers must work together.

This lesson belongs to the **Security** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module guides you in using Spring Modulith to generate application module boundary documentation and observe interactions between parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on data authorization at module boundaries, including how to record access trails without leaking sensitive information.

> Examples use Spring Security in the Servlet model and Spring Modulith 2.2. Choose APIs/versions compatible with your project's Spring Boot BOM. The authority, tenant, and module names in the examples are hypothetical for illustration.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish module encapsulation from runtime authorization.
2. Identify where to enforce permission checks across HTTP requests, service methods, and data records.
3. Enable method security with `@EnableMethodSecurity`.
4. Use `@PreAuthorize` to protect module use cases.
5. Restrict queries by tenant and owner directly at the repository.
6. Distinguish permission to read one's own data from permission to read all data within a tenant.
7. Protect module APIs when another module calls through a public interface.
8. Handle identity and tenant when domain events are processed asynchronously.
9. Test allowed, denied, and cross-tenant access cases.
10. Record audit/observability data without putting tokens or personal data into metrics.

## 2. Module boundaries are not security boundaries

Spring Modulith models an application module as a functional unit consisting of provided APIs, internal implementation, and the APIs the module depends on. By default, the module's root package is the API; internal packages cannot be referenced directly by other modules unless exposed via a named interface.

Example structure:

~~~text
com.example.shop
├── orders
│   ├── OrderManagement.java          // Module API
│   ├── OrderQuery.java               // Data read API
│   └── internal
│       ├── OrderRepository.java
│       ├── OrderEntity.java
│       └── OrderQueryService.java
├── customers
│   ├── CustomerManagement.java
│   └── internal
└── inventory
    ├── InventoryManagement.java
    └── internal
~~~

Spring Modulith can verify dependencies between application modules and named interfaces. This verification prevents other modules from directly calling `orders.internal.OrderRepository` or depending on internal entities.

However, that **does not verify whether the current user is allowed to read a specific order**. A public method can still return the wrong data if proper authorization is missing.

| Mechanism | What does it protect? | Example |
| --- | --- | --- |
| Spring Modulith module boundary | Dependency structure and API accessibility between modules | The inventory module only calls `OrderManagement` |
| Spring Security request authorization | Who is allowed to call the endpoint | Only authenticated users can call `/api/orders/**` |
| Spring Security method authorization | Who is allowed to call the use case/service method | Requires authority `orders:read` |
| Tenant/resource scoping | Which specific records the caller can read | Only read orders belonging to one's own tenant |
| Database constraints/policy | Data integrity at the storage layer | Foreign keys or row-level security if used by the system |

Do not substitute one layer for another. A module boundary does not replace authorization; `@PreAuthorize` does not automatically add a tenant condition to SQL; a repository filter does not replace authentication.

## 3. Three layers of data authorization

A request to read an order may pass through the following layers:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Authentication"]
    B --> C["Request authorization"]
    C --> D["Public API of Orders module"]
    D --> E["Method authorization"]
    E --> F["Retrieve trusted actor and tenant"]
    F --> G["Repository query with tenant/owner scope"]
    G --> H{"Does record belong to allowed scope?"}
    H -->|"Yes"| I["Return authorized DTO"]
    H -->|"No"| J["404 or 403 per policy"]
~~~

### 3.1. Authentication — identifying the actor

Authentication answers "who is calling?". Spring Security stores the `Authentication` object in `SecurityContext`; the principal identifies the user, while authorities represent granted permissions.

A principal may contain:

- `userId`: the user's internal identifier.
- `tenantId`: the tenant in which the user is operating.
- Authorities such as `orders:read`, `orders:write`, `orders:read:any`.
- Other identity attributes verified by the identity provider.

Do not take `userId` or `tenantId` from a query parameter or request body and treat it as an authenticated identity. Clients can tamper with those values.

### 3.2. Authorization — determining allowed actions

Authorization answers "is the actor allowed to perform this action?". For example:

- `orders:read`: read orders within the allowed scope.
- `orders:write`: update orders within the allowed scope.
- `orders:read:any`: read all orders within the tenant.
- `orders:admin`: administrative operations per application policy.

Using capability-based authorities expresses permissions more specifically than having only a `USER` or `ADMIN` role.

### 3.3. Data scope — determining accessible records

Even when an actor has `orders:read`, they are not necessarily allowed to read every order. Queries must be restricted by tenant and owner or a defined sharing relationship.

For example:

- User A in tenant X only reads orders owned by A in X.
- A manager with `orders:read:any` can read orders of members in X.
- A user in tenant Y cannot read any orders of X.

This is resource/row-level control. Skipping this layer can leave an endpoint vulnerable to IDOR (Insecure Direct Object Reference): a user changes the ID in the URL and receives someone else's data.

## 4. Protecting HTTP endpoints

Spring Security request authorization helps block access at the HTTP entry point. Example:

~~~java
package com.example.shop.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfiguration {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health", "/actuator/health/**")
                    .permitAll()
                .requestMatchers("/actuator/**")
                    .hasAuthority("observability:read")
                .requestMatchers("/api/admin/**")
                    .hasAuthority("shop:admin")
                .requestMatchers("/api/**")
                    .authenticated()
                .anyRequest()
                    .denyAll()
            )
            .build();
    }
}
~~~

This snippet illustrates authorization rules; the authentication mechanism such as OAuth2 Resource Server, form login, or HTTP Basic must be configured according to how the application actually authenticates users.

Points to note:

- Expose only the Actuator endpoints that are needed. `prometheus`, `metrics`, and `modulith` can reveal information about application structure, activity, and load.
- Health details should be restricted according to appropriate permissions; do not let public responses disclose hosts, databases, or internal dependencies.
- Place management endpoints in a management network if the deployment architecture supports it.
- Do not use `permitAll()` for all of `/actuator/**`.
- Do not disable CSRF mechanically. Only adjust CSRF according to the authentication mechanism, client type, and how credentials are sent.

Request authorization is the first layer. Callers may still reach the same service from another endpoint, scheduler, message listener, or another module. Therefore, use cases must be protected at the service layer.

## 5. Enabling method security for module services

Spring Security does not enable method-level authorization automatically just by adding `spring-boot-starter-security`. You must declare `@EnableMethodSecurity` in a configuration class:

~~~java
package com.example.shop.security;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

Next, protect the module's public use cases:

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderQueryService {

    @PreAuthorize("hasAuthority('orders:read')")
    @Transactional(readOnly = true)
    public OrderView findVisibleOrder(UUID orderId) {
        // Retrieve actor from security adapter and query by tenant/owner.
        return null;
    }
}
~~~

`@PreAuthorize` checks permissions before the method runs. If denied, Spring Security throws `AccessDeniedException`. During an HTTP request, exception translation can convert this into a 403 response. When a method is called outside an HTTP request, the caller must handle the exception according to its context.

### 5.1. Protect the public API, not just the controller

For example, a controller may call the module's public interface:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderQuery orderQuery;

    OrderController(OrderQuery orderQuery) {
        this.orderQuery = orderQuery;
    }

    @GetMapping("/{id}")
    OrderView get(@PathVariable UUID id) {
        return orderQuery.findVisibleOrder(id);
    }
}
~~~

The `orders` module should place authorization on the use case/service that executes the query. That way, HTTP endpoints and other callers all pass through the same policy.

### 5.2. Method security relies on Spring AOP proxies

Method security is enforced through Spring's interceptor/proxy. Therefore:

- The method must be called through a Spring-managed bean.
- Internal calls like `this.securedMethod()` do not go through the proxy like a call from another bean, so they do not trigger the method security interceptor as expected.
- Do not place a policy solely on a private method and expect every caller to be checked.
- Tests must call the method through a Spring-injected bean, not by instantiating the service with `new` and calling it directly.

You can separate public methods with security annotations from private methods implementing internal logic.

## 6. Authorizing by tenant and owner

This is the most critical layer when a single table stores data for multiple customers or organizations.

### 6.1. Principal and actor

Suppose the application has a custom principal:

~~~java
package com.example.shop.security;

import java.util.UUID;

public record ShopPrincipal(
        UUID userId,
        UUID tenantId
) {
}
~~~

An adapter reads the authenticated principal:

~~~java
package com.example.shop.security;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

@Component
class CurrentActor {

    Actor require() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null || !authentication.isAuthenticated()) {
            throw new IllegalStateException("No authenticated actor");
        }

        ShopPrincipal principal = (ShopPrincipal) authentication.getPrincipal();

        var authorities = authentication.getAuthorities().stream()
                .map(authority -> authority.getAuthority())
                .collect(java.util.stream.Collectors.toUnmodifiableSet());

        return new Actor(principal.userId(), principal.tenantId(), authorities);
    }
}
~~~

The actor object is internal data built from the authenticated principal:

~~~java
package com.example.shop.security;

import java.util.Set;
import java.util.UUID;

public record Actor(
        UUID userId,
        UUID tenantId,
        Set<String> authorities
) {
    public boolean canReadAllOrders() {
        return authorities.contains("orders:read:any");
    }
}
~~~

In a real application, you can define a `CurrentActor` interface in the application layer and an implementation reading `SecurityContext` in an adapter. This keeps use cases from depending directly on Spring Security APIs.

The example above is for the Servlet stack, where `SecurityContextHolder` typically uses a thread-local strategy. With WebFlux, obtain the security context from the Reactor context instead of reading `SecurityContextHolder` as in the Servlet example.

### 6.2. Repository queries must be scoped

The order entity has `tenantId` and `ownerId`. The repository defines clearly scoped queries:

~~~java
package com.example.shop.orders.internal;

import java.util.Optional;
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {

    Optional<OrderEntity> findByIdAndTenantId(
            UUID id,
            UUID tenantId
    );

    Optional<OrderEntity> findByIdAndTenantIdAndOwnerId(
            UUID id,
            UUID tenantId,
            UUID ownerId
    );
}
~~~

The service chooses the query based on the actor's permissions:

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderQueryService {

    private final OrderRepository repository;
    private final CurrentActor currentActor;
    private final OrderMapper mapper;

    OrderQueryService(
            OrderRepository repository,
            CurrentActor currentActor,
            OrderMapper mapper
    ) {
        this.repository = repository;
        this.currentActor = currentActor;
        this.mapper = mapper;
    }

    @PreAuthorize("hasAuthority('orders:read')")
    @Transactional(readOnly = true)
    public OrderView findVisibleOrder(UUID orderId) {
        Actor actor = currentActor.require();

        var order = actor.canReadAllOrders()
                ? repository.findByIdAndTenantId(orderId, actor.tenantId())
                : repository.findByIdAndTenantIdAndOwnerId(
                        orderId, actor.tenantId(), actor.userId());

        return order.map(mapper::toView)
                .orElseThrow(OrderNotFoundException::new);
    }
}
~~~

Key points:

- Tenant ID is obtained from the authenticated actor, not from the request body.
- Queries are always restricted by tenant.
- Users authorized to read all orders in a tenant still cannot read data from another tenant.
- Users without tenant-wide read permission must also match owner ID.
- DTOs only contain fields the caller is permitted to view.

The example uses `OrderNotFoundException` for both non-existent and out-of-scope cases to avoid disclosing resource IDs belonging to other tenants. If the product needs to distinguish 403 and 404, apply it consistently and evaluate the risk of resource enumeration.

### 6.3. Filter lists directly in the query

Do not load all data and filter it in Java:

~~~java
Page<OrderEntity> findByTenantIdAndOwnerId(
        UUID tenantId,
        UUID ownerId,
        Pageable pageable
);
~~~

For managers allowed to read across the entire tenant:

~~~java
Page<OrderEntity> findByTenantId(
        UUID tenantId,
        Pageable pageable
);
~~~

Both the query and the count query must apply the same scope. Filtering after pagination can cause result counts and pages to be inaccurate while still loading out-of-scope data into application memory.

### 6.4. Protect write operations as well

Read queries are not the only ones that need tenant scope. Updating or deleting by ID alone can accidentally modify another tenant's record.

You can use a conditional query:

~~~java
@Modifying
@Query("""
    update OrderEntity o
       set o.status = :status
     where o.id = :orderId
       and o.tenantId = :tenantId
       and o.ownerId = :ownerId
""")
int updateStatusIfOwned(
        UUID orderId,
        UUID tenantId,
        UUID ownerId,
        OrderStatus status
);
~~~

If the updated row count is 0, the resource does not exist or is outside the allowed scope. For complex business logic, load the aggregate with tenant scope and check invariants before modifying it within the same transaction.

## 7. Checking permissions on a resource

General authorities like `orders:read` are not enough for complex policies. A resource may have states, sharing relationships, or per-project permissions.

You can use an authorization bean in `@PreAuthorize`:

~~~java
@Service
class OrderCommandService {

    @PreAuthorize("@orderAuthorization.canUpdate(authentication, #orderId)")
    public void updateOrder(UUID orderId, UpdateOrderCommand command) {
        // Execute use case.
    }
}
~~~

Authorization component:

~~~java
@Component("orderAuthorization")
class OrderAuthorization {

    boolean canUpdate(Authentication authentication, UUID orderId) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }

        // Check authority, tenant, and relationship to the resource.
        // Use a scoped repository query; do not trust tenant from the request.
        return authentication.getAuthorities().stream()
                .anyMatch(a -> a.getAuthority().equals("orders:write"));
    }
}
~~~

The final snippet only illustrates checking a capability; in a real system, the method must also verify the tenant, owner, or sharing policy for `orderId`. Do not leave a method named `canUpdate` checking only a role while skipping resource-level permissions.

### 7.1. Why not use PostAuthorize alone?

`@PostAuthorize` can check the return value after a method executes, for example:

~~~java
@PostAuthorize("returnObject.ownerId == authentication.name")
public OrderView readOrder(UUID orderId) {
    // ...
}
~~~

This approach is useful for some computed results, but it should not be the sole layer protecting tenant data:

- The method has already read the resource before the policy is evaluated.
- Side effects or sensitive queries may occur before denial.
- It is easy to load unnecessary data.
- It is difficult to combine with pagination and bulk queries.
- It can leak information via timing or logs if handled carelessly.

Prefer filtering by tenant/owner directly in repository queries. Use `@PostAuthorize` as an additional layer when inspecting the return object is genuinely needed.

### 7.2. Limit PostFilter for large datasets

`@PostFilter` filters a collection after the method returns a result. If the repository has already loaded thousands of records, the application still reads and processes all data before discarding unauthorized elements.

For large datasets, pagination, or tenant isolation, push conditions into the query. `@PreFilter` can fit certain small input collections, but it does not replace validation and authorization in the use case.

## 8. Calling APIs across modules

Suppose the `shipping` module needs to read an order's shipping address. The proper approach is to call the public API of `orders`:

~~~java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderShippingDetails {

    ShippingAddress getShippingAddress(UUID orderId);
}
~~~

The implementation lives inside the `orders` module:

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderShippingDetailsImpl implements OrderShippingDetails {

    private final OrderQueryService orderQueryService;

    OrderShippingDetailsImpl(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Override
    @PreAuthorize("hasAuthority('orders:shipping:read')")
    public ShippingAddress getShippingAddress(UUID orderId) {
        return orderQueryService.getShippingAddressForCurrentActor(orderId);
    }
}
~~~

The `shipping` module does not directly access internal `OrderRepository` or `OrderEntity`. The `orders` module is responsible for checking permissions and returning the appropriate DTO.

Two types of callers must be distinguished:

- **User-initiated call:** preserves the user's actor/tenant and applies the user's policy.
- **Service-initiated call:** uses an explicitly granted service identity/capability with scope limited to the required operation.

Do not grant `ROLE_ADMIN` to every service just to avoid authorization errors. Grant specific permissions such as `orders:shipping:read` and check tenant/resource scope appropriately.

### 8.1. Module APIs should not return internal entities

Do not return JPA entities or objects containing every module field to other callers. Use use-case-specific DTOs:

- `OrderSummary`: order ID, status, creation timestamp.
- `ShippingAddress`: recipient name and address required for shipping.
- `InvoiceData`: fields required for invoicing.

Separating DTOs helps the module owner control exposed data and reduces the risk of callers relying on unintended internal fields.

## 9. Domain events and identity in asynchronous processing

A domain event may be published during a user's request and then processed by a listener on another thread or worker. In a Servlet environment, `SecurityContextHolder` is typically bound to the current thread; when moving to a new thread, the context is not present automatically unless propagated through a supported mechanism.

Therefore, listeners should not assume the original user can still be retrieved from `SecurityContextHolder`.

### 9.1. Events contain necessary audit information

Example:

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID tenantId,
        UUID actorId,
        Instant occurredAt,
        String correlationId
) {
}
~~~

The event contains the identity metadata needed for audit and business processing. Do not put passwords, bearer tokens, session cookies, or an entire `SecurityContext` into the payload.

Consumers can use `tenantId` and `actorId` to record audit entries, look up policies, or call a service with an explicit identity. Consumers still need to verify that the event comes from a trusted publisher and that the associated tenant/resource actually matches.

### 9.2. Deciding authorization semantics

For an event representing an already accepted business fact, such as `OrderPlaced`, command authorization is usually checked when the user requests to place the order. The listener processes that fact under the service consumer's permissions and business invariants.

If the consumer performs a new action on behalf of the actor, policy may require re-checking the actor's current permissions. In that case, the consumer must reconstruct the actor from trusted identifiers and invoke the authorization policy explicitly.

Do not rely on a listener thread accidentally still having a `SecurityContext` to make authorization decisions.

### 9.3. When should SecurityContext be propagated across an executor?

For a short-lived task submitted from a request and intentionally executed under the same security identity, Spring Security provides `DelegatingSecurityContextRunnable` and `DelegatingSecurityContextExecutor`. The wrapper sets the context for the task and clears it after execution.

Example:

~~~java
Executor securedExecutor =
        new DelegatingSecurityContextExecutor(delegateExecutor);

securedExecutor.execute(() -> {
    securedService.performUserScopedOperation();
});
~~~

Only use this approach when identity inheritance is intentional, task lifetime is short, and the policy is clear. For message queues or events processed minutes/hours later, represent actor/service identity explicitly in the message and re-verify according to business rules; do not forward stale security contexts or credentials.

## 10. Tenant isolation in easily overlooked places

Tenant scope must be enforced consistently across the entire data access path:

| Component | What to check |
| --- | --- |
| Repository | Every read/write query has an appropriate tenant or ownership predicate |
| Pagination | Count query and content query use the same scope |
| Search | Filter by tenant before computing results or highlights |
| Export/report | Do not allow system-wide data export by omitting filters |
| Cache | Cache key includes tenant and required permission dimensions |
| File/object storage | Verify permissions before issuing download URLs |
| Background job | Job carries tenant scope or a restricted service identity |
| Event listener | Verify tenant/resource before side effects |
| Batch import | Every row is validated for tenant and write permission |
| Admin/support tooling | Dedicated permissions, full audit trail, and approved scope |

### 10.1. Cache keys must include security scope

If a cache uses only `orderId` as the key, a request from tenant X could receive a result cached by tenant Y if IDs or cache namespaces are not properly isolated.

Example:

~~~java
String cacheKey =
        actor.tenantId() + ":" + orderId + ":" + actor.userId();
~~~

Not every cache needs the user ID in its key; choose the dimensions that affect the permitted result. For tenant-only data, tenant ID may suffice. For owner/role-dependent data, include the corresponding scope or cache authorized results through another mechanism.

### 10.2. Database row-level security is an additional layer

Some databases support row-level security or session-based policies. This can be used for defense-in-depth, especially when multiple applications or jobs access the same database.

If used, ensure transactions always set the tenant context accurately, connection pools do not leak session state across requests, and policies also apply to background jobs. RLS does not replace application-layer authorization and must be tested with real connection pooling/transactions.

## 11. Testing module data authorization

Security tests must verify both functional permissions and data scope. A test that only verifies a user with role `USER` can access an endpoint is insufficient to prove tenant isolation.

### 11.1. Testing method authorization

Spring Security Test provides `@WithMockUser` to create an Authentication in tests:

~~~java
@Test
@WithMockUser(authorities = "orders:read")
void readerCanCallReadUseCase() {
    // Call the Spring-managed OrderQueryService bean.
}

@Test
@WithMockUser(authorities = "profile:read")
void userWithoutOrderPermissionIsDenied() {
    // Expect AccessDeniedException.
}
~~~

Use authorities rather than relying only on role names if code policies use `hasAuthority`. When a custom principal with `userId` and `tenantId` is needed, create a test annotation with `@WithSecurityContext` or use `@WithUserDetails` to build the exact principal.

### 11.2. Testing tenant isolation

Prepare data:

| Order | Tenant | Owner |
| --- | --- | --- |
| O-100 | Tenant A | User A |
| O-101 | Tenant A | User B |
| O-200 | Tenant B | User C |

Expectations:

- User A can read O-100.
- User A cannot read O-101 without tenant-wide read permission.
- User A cannot read O-200 under any normal circumstance.
- A Manager of Tenant A can read O-100 and O-101 if they have `orders:read:any`.
- A Manager of Tenant A still cannot read O-200.

Test at the service/repository integration layer, not merely by mocking the repository and asserting a method was called.

### 11.3. Testing HTTP status and data leakage

Call the real endpoint via MockMvc or WebTestClient depending on the stack:

- Unauthenticated: 401 or the corresponding challenge mechanism.
- Authenticated but missing authority: 403.
- Has authority but resource is outside the tenant: 404 or 403 per chosen policy.
- Resource within scope: 200 and DTO contains only permitted fields.

If returning 404 for out-of-scope resources, also test non-existent IDs to ensure responses do not unintentionally distinguish between the two cases.

### 11.4. Testing module boundaries

In addition to authorization tests, run Spring Modulith's module verification to detect modules referencing internal packages or undeclared dependencies.

Module verification validates dependency structure. It does not replace the tenant/owner tests above.

### 11.5. Testing events and background jobs

Test listeners without a `SecurityContext` to ensure consumers do not implicitly depend on the request thread. Also test:

- Events with a valid tenant ID.
- Events carrying a tenant ID that does not match the aggregate.
- Actor ID is preserved for auditing.
- Consumer service identity has only the required capabilities.
- Retries do not cause unintended duplicate side effects.

## 12. Recording authorization and safe observability

When authorization is denied, the system needs enough information for auditing and detecting anomalous behavior. However, logs/metrics/traces must not become a data leak vector.

### 12.1. Authorization denied events

Spring Security provides `AuthorizationDeniedEvent`. When `AuthorizationEventPublisher` is configured, the application can listen to this event for auditing:

~~~java
@Bean
AuthorizationEventPublisher authorizationEventPublisher(
        ApplicationEventPublisher publisher
) {
    return new SpringAuthorizationEventPublisher(publisher);
}
~~~

The audit listener should only record essential metadata:

~~~java
@Component
class AuthorizationAuditListener {

    @EventListener
    void onDenied(AuthorizationDeniedEvent<?> event) {
        // Record actor, action, resource type, outcome, and correlation ID
        // per the application's audit schema; do not log credentials or payloads.
    }
}
~~~

Do not log access tokens, passwords, session cookies, full request bodies, or unnecessary personal data. If actor/resource IDs are logged, apply appropriate retention and audit log read permissions.

### 12.2. Metric tags must have low cardinality

Suitable tags for metrics:

- `module=orders|inventory|customers`
- `operation=read|write|delete`
- `outcome=granted|denied`
- `reason=missing_authority|tenant_mismatch` if the value set is controlled

Avoid putting into metric labels:

- `userId`, `tenantId`, `orderId`.
- Email, phone number, or address.
- `traceId`, session ID.
- Tokens or request contents.
- Arbitrary exception messages.

Identifying values can create huge numbers of time series and expose individual customer activity. If an individual access event needs investigation, use controlled audit logs or trace exemplars/correlation IDs per policy; do not turn IDs into metric labels.

### 12.3. Traces and logs only record essential metadata

With Spring Modulith, module entry observations help show which module was called and which method participated in an interaction. Technical attributes such as module identifier, operation type, and outcome can be used.

Do not add the entire principal, authorities, domain event payload, or tenant profile into span attributes. Record only fields evaluated as necessary and non-sensitive. Tracing is a diagnostic tool, not a complete audit store.

## 13. Common mistakes

| Mistake | Risk | How to handle |
| --- | --- | --- |
| Protecting only the controller | Module API can be called from elsewhere | Protect use cases at the service layer |
| Assuming Spring Modulith authorizes users automatically | Module boundaries only control dependency structure | Use Spring Security and resource policies |
| Checking only `orders:read` | Users can read orders of other tenants | Add tenant/owner scope to queries |
| Taking tenant ID from the request body | Clients can tamper with the tenant | Obtain from the authenticated principal |
| Querying by ID first and checking tenant in UI | Data is already loaded and may leak via responses/logs | Query with a tenant predicate from the start |
| Using `@PostFilter` for thousands of records | Wastes memory and breaks pagination | Filter in the repository/database |
| Using only `@PostAuthorize` | Method may read data before being denied | Use pre-authorization and scoped queries |
| Calling protected methods via self-invocation | AOP proxy may not be triggered | Call through a Spring bean proxy or separate services |
| Granting system-wide admin permissions to service accounts | Increases blast radius when abused | Least privilege by capability and tenant |
| Relying on SecurityContext in event listeners | Context may be lost across threads/processes | Pass controlled actor metadata and use service identity |
| Putting tenant ID in metric tags | Increases cardinality and leaks customer activity | Use module/operation/outcome; audit IDs in separate logs |
| Caching only by resource ID | May return another tenant's cache entry | Cache key reflects tenant and access scope |
| Skipping cross-tenant tests | Role tests pass while data still leaks | Test two tenants and multiple owners |
| Exposing all of Actuator | Leaks operational information | Expose only necessary endpoints and protect permissions |

## 14. Process for designing a module's policy

When adding a new use case to a module, follow this sequence:

1. Identify which module owns the data and which public APIs are exposed.
2. Identify the actor type: user, service account, or scheduled job.
3. Identify required capabilities: read, write, approve, export, or admin.
4. Identify resource scope: tenant, owner, project, team, or sharing relationship.
5. Place request authorization at the HTTP boundary.
6. Place method authorization on the module's public use cases.
7. Include tenant/owner predicates in repository queries and mutations.
8. Define DTOs containing only the data needed by the caller.
9. Verify caches, search, exports, file storage, and event consumers share the same scope.
10. Write positive, negative, and cross-tenant tests.
11. Record audit events for sensitive decisions.
12. Confirm logs/metrics/traces contain no credentials or unnecessary data.

## 15. Practice exercises

### Exercise 1 — Enable method security

Add `@EnableMethodSecurity` to configuration. Create `OrderQueryService.findVisibleOrder` with `@PreAuthorize("hasAuthority('orders:read')")`. Verify that a user missing the authority is denied.

### Exercise 2 — Tenant-scoped query

Create two tenants and three orders. Write repository methods by `tenantId` and `ownerId`. Verify that a Tenant A user cannot read Tenant B's order.

### Exercise 3 — Manager permissions within a tenant

Add the `orders:read:any` authority. Allow a manager to read all orders in their tenant while still blocking other tenants. Test both list and detail queries.

### Exercise 4 — Prevent IDOR

Replace the order ID in the URL with another user's ID. Verify that the response contains no out-of-scope data and does not reveal resource existence beyond the chosen policy.

### Exercise 5 — Module API

Create the public interface `OrderShippingDetails`. Ensure the shipping module does not inject the internal repository of orders. Protect the API with a dedicated authority and tenant scope.

### Exercise 6 — Event listener without request context

Publish `OrderPlaced` from a request, then handle the listener using an executor. Verify the listener still has the actor ID/tenant ID needed for auditing without relying on the request's `SecurityContextHolder`.

### Exercise 7 — Authorization audit

Configure a publisher for `AuthorizationDeniedEvent`. Record actor/action/outcome/correlation ID in the audit record. Verify tokens and request payloads do not appear in logs.

### Exercise 8 — Cache isolation

Cache `OrderView` by tenant and resource scope. Send two requests from two tenants for the same simulated key; verify there is no cross-tenant cache hit.

## 16. Review questions

1. How does a Spring Modulith module boundary differ from runtime authorization?
2. Why must `@EnableMethodSecurity` be declared explicitly?
3. At which layer does `@PreAuthorize` protect use cases?
4. Why is `orders:read` alone insufficient to allow reading every order?
5. Why must tenant ID be obtained from the authenticated principal?
6. Which attributes should repository queries filter by in a tenant/owner model?
7. Why is `@PostFilter` unsuitable for large datasets and pagination?
8. How does self-invocation affect method security proxies?
9. Through which public API should another module access data?
10. Why should event listeners not depend on the request `SecurityContext`?
11. When can `DelegatingSecurityContextExecutor` be used?
12. How should cache keys reflect security scope?
13. What can `AuthorizationDeniedEvent` be used to record?
14. Why should `tenantId` or `userId` not be placed in metric tags?
15. Which cases must be tested to verify tenant isolation?

## 17. Key takeaways

**Spring Modulith maintains structural boundaries; Spring Security decides which actor can call which use case; repository queries decide which records the actor can read or modify.** Safe module data authorization requires combining all three layers.

Use `@EnableMethodSecurity` and `@PreAuthorize` to protect service APIs. Obtain tenant/user identity from the authenticated principal, then apply tenant and owner scope to read/write queries directly at the database. Do not rely on controllers, `@PostFilter`, or the UI to isolate data.

When another module calls via a public API, the module owning the data remains responsible for checking permissions. For asynchronous events, represent actor/tenant metadata intentionally and use a least-privileged service identity for consumers. Finally, test cross-tenant access, protect caches, and record audit/telemetry data only with essential metadata to prevent data leaks.

### Official references

- [Spring Modulith 2.2 — Fundamentals: Application Modules, Encapsulation and Named Interfaces](https://docs.spring.io/spring-modulith/reference/2.2/fundamentals.html).
- [Spring Security — Method Security: @EnableMethodSecurity, @PreAuthorize and @PostAuthorize](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).
- [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html).
- [Spring Security — Servlet Authentication Architecture: Authentication, Principal and Authorities](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html).
- [Spring Security — Spring MVC Integration: @AuthenticationPrincipal](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html).
- [Spring Security — Concurrency Support: DelegatingSecurityContextRunnable and DelegatingSecurityContextExecutor](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html).
- [Spring Security — Authorization Events: AuthorizationDeniedEvent](https://docs.spring.io/spring-security/reference/servlet/authorization/events.html).
- [Spring Security Test — Method Security Testing](https://docs.spring.io/spring-security/reference/servlet/test/method.html).
- [Spring Boot — Actuator Endpoints and securing management endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
