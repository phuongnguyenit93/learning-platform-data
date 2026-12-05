# Controlling Access Permissions and Entity Loading Costs During Binding

## 1. A Controller Parameter Can Trigger Data Access

In the **Web Parameters** chapter of the **SPRING_DATA_COMMONS** module, putting an entity into a controller signature can trigger a query before the method body runs.

For example, when Spring Data Web and domain class conversion are registered:

~~~java
@GetMapping("/orders/{orderId}")
public OrderView detail(
        @PathVariable("orderId") PurchaseOrder order) {

    return toView(order);
}
~~~

Even though the controller contains no repository call, Spring can convert the URL value into the ID type and look up the corresponding entity. This capability is convenient for some screens, yet must be evaluated simultaneously along two axes:

- **Access permissions:** which entities are allowed into memory and used by the current request?
- **Loading cost:** how many data calls, and how many properties or associations are loaded before business logic runs?

A convertible ID and an existing record are not enough to conclude the user is permitted to read that record.

This article focuses on Spring MVC and the `DomainClassConverter` mechanism. Do not assume all binding mechanisms, JSON deserialization, or every Spring Data module shares the same execution path.

## 2. What Does DomainClassConverter Do, and What Does It Not Know Automatically?

Spring Data Web supports converting a request parameter or path variable into a domain object. The typical conversion path uses the repository's ID type and a lookup corresponding to `findById`; documentation describes a CRUD-capable repository as a condition for supporting this mechanism. [DomainClassConverter in Spring Data Web](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)

This can be visualized as:

~~~text
"9102" in path variable
    → convert to Long
    → repository invoker looks up ID 9102
    → PurchaseOrder or not-found result
    → complete resolving controller parameter
~~~

In the Spring Data Commons 3.5.1 source code, the entity conversion branch retrieves ID type metadata and calls a repository invoker to look up by ID. That branch itself does not automatically add tenant or owner from the request. [DomainClassConverter 3.5.1 source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/repository/support/DomainClassConverter.java)

This does not mean every system performs unscoped global lookups: a project may apply custom repositories, tenant filters, or database-level controls. However, there must be evidence for that specific configuration. Do not assume a method like `findByIdAndTenantId` is chosen automatically just because the repository declares it.

### 2.1. Concepts That Do Not Substitute for One Another

| Already known | What still must be checked |
| --- | --- |
| Request is authenticated | Does the user have permission for this object? |
| ID is well-formed | Is the ID within the permitted read scope? |
| Entity exists | Does the entity belong to the right tenant or owner? |
| User has an order-read role | Does the role permit reading all orders or only a subset? |
| URL has `customerId` and `orderId` | Does the order actually belong to that customer? |
| Entity has `createdBy` metadata | Does the read policy rely on creator or other rules? |

Using UUIDs that are harder to guess than sequential IDs in URLs also does not replace permission checks. Users can learn IDs from other data, shared links, or the application's own APIs.

## 3. Execution Order Determines When Permissions Are Checked

In a typical MVC flow:

~~~text
Request
  → Security filter chain: authenticate and authorize per request
  → Spring MVC selects handler
  → Resolve/bind parameters
      → may convert ID to entity and invoke repository
  → Invoke controller, via method-security proxy if any
  → Invoke service and execute business logic
  → Map result, serialize JSON, or render view
~~~

Spring MVC resolves argument values before invoking the handler method. Therefore, checks inside the controller body or interceptors guarding method calls cannot turn back time to prevent a lookup that already happened while building arguments. This is a consequence of execution order, distinct from allowing or denying the final outcome. [Resolution and invocation order in Spring Framework 6.2.8](https://raw.githubusercontent.com/spring-projects/spring-framework/v6.2.8/spring-web/src/main/java/org/springframework/web/method/support/InvocableHandlerMethod.java)

### 3.1. Why Doesn't @PreAuthorize on the Controller Solve Binding Cost?

~~~java
@PreAuthorize("hasAuthority('orders:read')")
@GetMapping("/orders/{orderId}")
public OrderView detail(
        @PathVariable("orderId") PurchaseOrder order) {

    return toView(order);
}
~~~

The annotation can protect the controller call if method security is enabled and the proxy applies properly. However, the `order` argument may already have been loaded while MVC prepared that invocation.

The following situation can occur:

1. The user passes the request-level `authenticated` rule.
2. MVC loads the order by ID.
3. Method security denies access due to missing `orders:read` authority.
4. The response does not return the entity, yet lookup cost already occurred.

To reject a group of requests before binding, place rules early enough in the security filter chain. URL/authority rules still need to be combined with object-scope checks at the data layer. [Request authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)

### 3.2. Post-Checks Do Not Undo Loaded Data

`PostAuthorize` checks after the method returns a result; `PostFilter` filters results after processing. They are useful for suitable policies, but should not be treated as a way to avoid I/O or avoid materializing out-of-scope data. Method security must also be enabled via appropriate configuration, such as `EnableMethodSecurity`. [Method security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)

## 4. Define the Access Contract Before Choosing How to Bind

Suppose an application has multiple tenants. For the endpoint `GET /orders/{orderId}`, choose this illustrative policy:

- The caller must hold the `orders:read` authority.
- That authority allows reading orders within the caller's current tenant.
- The current tenant is verified from a trusted authentication context.
- Soft-deleted orders do not appear in standard read APIs.
- Nonexistent IDs and out-of-scope IDs both return the same not-found response.
- The response contains only fields intended for the summary detail screen.

These are choices of the example, not default Spring Data rules.

If business rules only permit reading orders created by the user themselves, tenant conditions alone are insufficient: the query must also express the owner condition or corresponding permission set. If supporting administrators reading across tenants, design separate controlled permissions and query paths.

### 4.1. A Tenant in the Request Does Not Automatically Become Trusted

The following request does not prove the caller belongs to tenant A:

~~~http
GET /orders/9102?tenantId=A
~~~

Similarly, client-supplied headers or `tenantId` in a request body are insufficient grounds. If clients are allowed to select an active tenant, the application must verify membership and permissions for that choice before using it.

In the example below, the authentication layer has already verified identity and tenant; the controller does not accept tenant as a business input.

## 5. Design Pattern: Bind a Scalar ID Then Query Within Permission Scope

Choose a scalar ID at the HTTP boundary:

~~~java
package com.example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderReadService service;

    public OrderController(OrderReadService service) {
        this.service = service;
    }

    @GetMapping("/orders/{orderId}")
    public OrderView detail(@PathVariable("orderId") long orderId) {
        return service.get(orderId);
    }
}
~~~

Converting a string to `long` does not require looking up `PurchaseOrder`. After parsing, the service can verify permissions and choose the exact query to use.

Do not assume that switching from entity to ID completes security. The benefit here is moving data loading to a place that can be explicitly managed.

### 5.1. Representing the Verified Principal

Examples use Java 17 or later. Each public type in the following snippets is understood as a separate type in the same package.

~~~java
package com.example.orders;

import java.util.Objects;
import java.util.UUID;

public record AppPrincipal(UUID userId, UUID tenantId) {

    public AppPrincipal {
        Objects.requireNonNull(userId);
        Objects.requireNonNull(tenantId);
    }
}
~~~

The application must construct this principal in a trusted authentication workflow. Do not construct it by copying `userId` or `tenantId` directly from request inputs.

A component extracting the actor from `SecurityContext`:

~~~java
package com.example.orders;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

@Component
public class CurrentActor {

    public AppPrincipal require() {
        Authentication auth = SecurityContextHolder.getContext()
                .getAuthentication();

        if (auth == null
                || !auth.isAuthenticated()
                || !(auth.getPrincipal() instanceof AppPrincipal principal)) {
            throw new AccessDeniedException(
                    "No suitable user context");
        }

        return principal;
    }
}
~~~

The example checks the principal type to avoid misinterpreting another principal as an active tenant. How the principal is actually populated depends on the application's authentication mechanism.

The service retrieves the actor itself from this component rather than exposing an arbitrary tenant parameter for the controller to pass down. If the system has background jobs or service-to-service calls, define an appropriate actor context for each call path.

### 5.2. Query Selecting the Right Scope and Right Data to Return

Using Spring Data JPA to illustrate one specific store:

~~~java
package com.example.orders;

import java.math.BigDecimal;

public record OrderView(Long id, String reference, BigDecimal total) {
}
~~~

Suppose a JPA entity named `PurchaseOrder` has properties `id` (`Long`), `tenantId` (`UUID`), `reference` (`String`), `total` (`BigDecimal`), and `deleted` (`boolean`):

~~~java
package com.example.orders;

import java.util.Optional;
import java.util.UUID;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface OrderReadRepository
        extends Repository<PurchaseOrder, Long> {

    @Query("""
            select new com.example.orders.OrderView(
                o.id, o.reference, o.total
            )
            from PurchaseOrder o
            where o.id = :id
              and o.tenantId = :tenantId
              and o.deleted = false
            """)
    Optional<OrderView> findVisibleSummary(
            @Param("id") Long id,
            @Param("tenantId") UUID tenantId);
}
~~~

The query expresses both the tenant scope and the data needed for the response. It does not fetch the entire entity only to check the tenant in the controller.

This constructor expression is JPA JPQL. With MongoDB, JDBC, or another module, use the corresponding query and projection approach. Projection optimization must be confirmed per module and actual query. [Projections and DTOs in Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)

The example's repository exposes only the needed read path. Not exposing the full CRUD API clarifies intent, though it is not an independent security barrier: other data access paths still need the same policy.

### 5.3. Service Keeps Permissions, Scope, and Transaction on the Same Read Path

~~~java
package com.example.orders;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class OrderReadService {

    private final OrderReadRepository repository;
    private final CurrentActor currentActor;

    public OrderReadService(
            OrderReadRepository repository,
            CurrentActor currentActor) {
        this.repository = repository;
        this.currentActor = currentActor;
    }

    @PreAuthorize("hasAuthority('orders:read')")
    @Transactional(readOnly = true)
    public OrderView get(long orderId) {
        if (orderId < 1) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Invalid order ID");
        }

        AppPrincipal actor = currentActor.require();

        return repository.findVisibleSummary(orderId, actor.tenantId())
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Order not found"));
    }
}
~~~

This pattern assumes the service is a Spring bean, calls go through an appropriate proxy, and method security is enabled:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

The two annotations in the configuration above belong to `org.springframework.context.annotation.Configuration` and `org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity`.

Do not call the protected method via self-invocation and assume the proxy still checks permissions. Test the actual call path from controller to service bean.

The transaction on the service sets the boundary for the example's read operation. `readOnly` does not grant permissions or add a tenant predicate. With JPA, repository and query method transactions have specific rules; do not generalize JPA configuration to every store. [Transactionality in Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html)

## 6. Blocking Early per Request While Still Bounding Queries

In existing `HttpSecurity` configuration, a read rule can be declared:

~~~java
http.authorizeHttpRequests(authorize -> authorize
        .requestMatchers(HttpMethod.GET, "/orders/**")
            .hasAuthority("orders:read")
        .anyRequest().authenticated());
~~~

`HttpMethod` belongs to `org.springframework.http`. Integrate the rule with your application's actual endpoints, authentication mechanisms, and security filter chain.

The control layers have distinct goals:

| Layer | Goal |
| --- | --- |
| Request authorization | Reject early callers who cannot use the endpoint group |
| Method security in service | Protect the business path when called from other entry points |
| Query conditions by actor/tenant | Return only objects within access scope |
| Output DTO | Express only data the API intentionally exposes |

The `orders:read` authority is permission to use the feature in the example. It does not automatically tell the query which tenant is active.

A query with a tenant predicate can still cause the database to read indexes or data pages during execution. The predicate's goal is never returning out-of-scope data into application results; do not interpret it as a promise of zero physical I/O related to other data.

## 7. Do Not Load Globally Just to Decide Between 403 and 404

A common pattern that adds extra cost:

~~~text
findById(orderId)
    → finds entity exists
    → checks tenant
    → returns 403 if tenant differs
~~~

Another variant is querying by tenant first, then calling global `existsById` to distinguish "does not exist" from "unauthorized".

If the API's policy already chooses to hide the existence of out-of-scope resources, both approaches create unnecessary work and can leak global existence through differing responses.

With the example's scoped query:

| Case | Result per contract |
| --- | --- |
| ID belongs to current tenant, not deleted | Returns `OrderView` |
| ID does not exist | 404 |
| ID belongs to another tenant | 404 |
| ID of a soft-deleted order | 404 |
| Authenticated caller missing authority | Denied before business query if rules/proxies are right |
| Unauthenticated | Security entry point handles per configuration |
| Syntactically invalid or out-of-range ID | Invalid input response per API contract |

Not every product chooses to hide existence. If business requirements demand distinguishing 403 and 404, deliberately design permission to check existence and the corresponding cost.

Database errors, timeouts, and mapping errors must not be turned into 404. They do not carry the same meaning as a valid query returning an empty result.

## 8. Binding Two Entities Does Not Verify Parent–Child Relationships

Example:

~~~java
@GetMapping("/customers/{customerId}/orders/{orderId}")
public OrderView detail(
        @PathVariable("customerId") Customer customer,
        @PathVariable("orderId") PurchaseOrder order) {

    return toView(order);
}
~~~

Even if both arguments are found, there is no proof that the order belongs to the customer, or that both belong to the allowed tenant.

An intentional query path needs to express the appropriate conditions:

~~~sql
-- Illustrates logical conditions; table/column names depend on schema.
WHERE order_id = :orderId
  AND customer_id = :customerId
  AND tenant_id = :trustedTenantId
  AND deleted = false
~~~

The query model should reflect permission over the child resource itself. Do not only check permission for the customer while ignoring the relationship to the order.

## 9. Query Budgets Must Account for Both Before and After the Controller

A useful decomposition for analysis:

~~~text
Q_request =
    Q_authentication
  + Q_binding
  + Q_service
  + Q_mapping
  + Q_rendering
~~~

This is a decomposition model for measurement, not a formula predicting exact SQL counts.

Cost sources to examine:

| Source | Example |
| --- | --- |
| Entity binding | Lookup by ID before entering the handler |
| Multiple entity parameters | Multiple independent conversion paths |
| Permission checks | Unbudgeted owner or membership lookups |
| Eager associations in JPA | Entity pulling in related data |
| Getters/mappers accessing lazy associations | Queries triggered while building DTOs |
| JSON or templates traversing object graphs | I/O occurring during presentation |
| Re-loading inside the service | Controller bound entity, then service looks up the same ID again |

Do not claim one `findById` call always equals exactly one SQL statement. Persistence contexts, caches, fetch plans, and providers can change costs. Nor assume the same ID bound multiple times will always be reused.

For stores without JPA-style lazy associations, relationship loading costs work differently. Still measure operation counts, data volume, and latency for the actual module.

### 9.1. Measurement Goals for the Summary Read Example

You can set specific budgets for the order read operation:

- Rejected by request-level rules: zero order read queries executed.
- Service rejects due to missing authority: `OrderReadRepository` is not invoked.
- Reading a valid summary: a single scoped summary query path.
- Nonexistent or out-of-tenant: the same summary query path, no extra global lookup.
- Serializing `OrderView`: no need to load additional `PurchaseOrder` associations.

These are design goals to verify. They exclude authentication or system-observability queries that may run outside the order read path.

Projections or DTOs only pay off when the actual query fetches just the needed data. A mapper that loads a full entity and copies three fields into a DTO has already paid the entity-loading cost.

## 10. Transactions Starting After Binding Do Not Cover Binding

If an entity is loaded during parameter resolution, a transaction opened only in a downstream service does not retroactively wrap that earlier load.

With JPA, consider:

- Is the entity still managed or already detached when used?
- Does the persistence context stay open across the request?
- Will association getters trigger late queries or lazy initialization exceptions?
- Is data used for update decisions re-read inside a properly scoped transaction?

Do not place `@Transactional` on a controller assuming every argument conversion step runs inside that transaction. Transaction start timing must be verified per proxy placement and call flow.

For update commands, bind the ID together with a command DTO, load authorized data inside the business transaction, verify state, and apply changes there. When concurrent contention exists, use versioning or locking appropriate to the store and business invariants; a previously bound entity is not proof that state is still current. [Locking in Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html)

## 11. Entity Lookup and Mass Assignment Are Two Separate Concerns

Two input patterns are easily conflated:

1. Converting an ID into an existing entity.
2. Binding multiple request-supplied fields onto an object.

Switching an entity parameter to an ID controls lookup, yet does not stop an overly broad command DTO from letting clients submit `tenantId`, `ownerId`, `role`, or internal status.

For updates, declare DTOs containing only editable fields. Tenant, actor, and control metadata values must originate server-side. When using property binding, `WebDataBinder` can restrict bound fields; that setting's scope must match the actual data-receiving mechanism. [WebDataBinder configuration](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-initbinder.html)

Do not assume `setAllowedFields` on a binder automatically applies to every request body deserialized by Jackson. Verify the exact binding path.

## 12. Auditing Is Not a Read Authorization System

`CreatedBy`, `LastModifiedBy`, `CreatedDate`, and `LastModifiedDate` describe who created/modified something and when. They do not automatically restrict `findById` or verify whether the current user may read the entity. [Auditing in Spring Data Commons](https://docs.spring.io/spring-data/commons/reference/auditing.html)

If policy treats the creator as the owner, the application must express that rule in the authorization check or query. Do not assume "same `createdBy`" is a sufficient condition for every business case.

For access decisions, logs can record actor, action, normalized resource identifier, allow/deny outcome, and correlation ID. Avoid logging entire entities just to diagnose binding: doing so can both leak unnecessary data into logs and invoke expensive getters.

## 13. Testing Both Access Permissions and I/O Timing

A denied response does not prove no data was loaded. Tests need to observe both responses and repository call paths.

| Scenario | Response to confirm | Data evidence to observe |
| --- | --- | --- |
| Tenant A reads order A | Succeeds, right DTO | Query receives tenant A |
| Tenant A reads order B | Not found per policy | Does not fall back to global lookup |
| Nonexistent ID | Same response contract | Only scoped query path |
| Missing authority | Denied | Order read repository not called |
| Malformed ID | Input error per config | No entity lookup |
| Parent–child URL mismatch | Child resource not returned | Query or policy checks relationship |
| JSON completion | Only intended API fields | No extra association queries triggered |
| Concurrent updates | Follows concurrency policy | Version/lock properly enforced |

### 13.1. Illustrating a Test of the Scoped Call Path

Suppose the test initializes an MVC context with security filter chain, method security, controller, real service, and `OrderReadRepository` replaced by a Mockito mock. You can test an out-of-scope case:

~~~java
@Test
void lookupUsesAuthenticatedTenant() throws Exception {
    UUID tenantA = UUID.fromString(
            "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
    UUID userA = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");

    var auth = new TestingAuthenticationToken(
            new AppPrincipal(userA, tenantA),
            null,
            "orders:read");

    when(repository.findVisibleSummary(9102L, tenantA))
            .thenReturn(Optional.empty());

    mvc.perform(get("/orders/{orderId}", 9102L)
                    .with(authentication(auth)))
            .andExpect(status().isNotFound());

    verify(repository).findVisibleSummary(9102L, tenantA);
    verifyNoMoreInteractions(repository);
}
~~~

The test snippet uses JUnit 5, Mockito, MockMvc, and the authentication request post-processor from Spring Security Test. It illustrates verification structure, not a report from running inside a specific project.

Mocks only prove parameters and call paths in the test. They do not prove real JPQL has the tenant predicate or that the database returns the right results. Integration tests with order fixtures across two tenants are needed to verify that.

In this example the principal is a custom `AppPrincipal`. A test creating only a default username-based principal will not automatically supply a tenant; configure an authentication context matching the application's design.

### 13.2. Measuring Cost Without Being Obscured by Fixtures and Caching

When measuring queries:

1. Create fixtures before the measurement window.
2. Specify whether you are counting repository invocations, SQL statements, or driver operations.
3. Control persistence context and caching according to measurement goals.
4. Measure the full request through serialization completion, not stopping when the controller returns.
5. Separate authentication I/O from resource-read I/O when setting separate budgets.
6. Cross-check query count, returned data, and latency together.

Do not turn "one summary query" into a promise of "the entire request runs only one SQL statement" when other components exist. For authorization tests, include cases invoking the service through its proxy to ensure the business guard is truly active.

## 14. When to Consider a Custom Argument Resolver?

An application may want controllers to receive an already access-verified object. In that case, you can design a custom annotation and `HandlerMethodArgumentResolver` with a clear contract:

- Extract actor from the authenticated context.
- Parse and bound inputs.
- Call a scoped query path.
- Return a narrow result type suited to the purpose.
- Standardize errors and include instrumentation for measuring cost.
- Be tested at the exact point before handler invocation.

This is an architectural option when reuse needs are clear. It still incurs I/O during resolution, so it must be visible in the query budget.

Do not introduce a global converter calling an external service assuming every place using `ConversionService` shares the same HTTP context, actor, or transaction. For a simple endpoint, binding the ID and calling a service is usually easier to observe and adjust.

## 15. Acceptance Criteria for a Controlled Binding Path

A design clear enough for the chosen scope should answer:

1. Which step performs the first lookup?
2. Which permissions were checked before that lookup?
3. From which source do actor and tenant originate?
4. Does the query simultaneously restrict ID, tenant, relationships, and required state?
5. Are out-of-scope results materialized and then filtered afterward?
6. Is there an extra global lookup merely to distinguish error states?
7. What data is loaded and which fields are exposed?
8. Do mapping or serialization trigger unexpected I/O?
9. Where do transaction boundaries and concurrency controls reside?
10. Which tests prove both access permissions and actual cost?

Spring Data's entity-binding convenience must be paired with a verifiable access contract and data-loading budget. Passing a plain ID across the HTTP boundary, resolving a trusted actor, and querying within the right scope allow repository, projection, and metadata abstractions to serve that goal while respecting each store's capabilities.
