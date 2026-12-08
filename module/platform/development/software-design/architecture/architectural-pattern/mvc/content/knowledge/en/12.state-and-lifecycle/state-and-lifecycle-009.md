# Preventing One User's Data from Affecting Another User

In the **MODEL_VIEW_CONTROLLER** module, a web application receives requests, processes state and business logic, and returns data via Views or APIs. Multiple users can send requests to the same application at the exact same time. Therefore, each request must operate on the sender's exact identity and data scope. A small mistake in how state is held, queried, or cached can cause a user to view or modify someone else's data.

The core principle is to establish user identity on the server side, enforce permissions on every resource, and scope all data operations to the proper user or organization. At the same time, never place request-specific state inside components shared across multiple requests. Data isolation is a cross-cutting responsibility spanning the Controller, application layer, Model, data store, caches, and background jobs.

## 1. Why Can Data Mix Between Users?

An MVC application typically serves many requests within the same process and reuses many components. Controllers, services, repositories, or caches may be shared across the application's lifetime. If user-specific data is stored in the wrong place or queries omit permission filters, data can cross account boundaries.

Common causes:

- **Mutated shared state:** a Spring singleton bean holds `currentUser`, `currentOrder`, or a result list in a field and another request overwrites it.
- **Trusting client-sent IDs:** an endpoint takes `userId` or `accountId` from the URL and queries directly without verifying whether the caller is authorized.
- **Queries missing ownership predicates:** looking up an order by `orderId` without constraining owner or tenant.
- **Incomplete cache keys:** user A's result is stored under a generic key and served to user B.
- **Misused sessions:** storing multiple accounts' data in one session or failing to clear stale data on logout/account switch.
- **Async tasks losing context:** background work fails to preserve the verified identity, tenant, or permissions from the originating request.
- **Testing with only one account:** isolation bugs never surface because tests do not simulate two users accessing concurrently.

An application that works properly for one user can still fail under concurrent requests. Design and test data boundaries right from the start.

## 2. Understanding Component Lifecycles in MVC

In Spring MVC, Controllers and services are managed with `singleton` as the default scope. A single instance can handle many requests over time, and multiple threads can call it concurrently. Therefore, shared beans should hold stable configuration and dependencies, while per-request data should live in local variables or appropriately scoped objects.

| State Storage Area | Lifecycle / Scope | Suitable Data |
| --- | --- | --- |
| Local variables in a method | One method invocation | Intermediate request values |
| Request scope | One HTTP request | Data serving only the current request |
| Session scope | One browser/user session | Session info persisted across requests, such as temporary workflow choices |
| Application/singleton scope | Entire application | Configuration, dependencies, and controlled shared data |
| Database | Durable, per record and access control | Persisted business data |

Never use mutable fields in a singleton Controller or service to store the current user:

~~~java
@Controller
public class AccountController {
    private String currentUserId; // Wrong: shared across requests

    @GetMapping("/account")
    public String account(@RequestParam String userId, Model model) {
        currentUserId = userId;
        // Another request can overwrite currentUserId here
        return "account/detail";
    }
}
~~~

When two requests execute closely together, user B's request can overwrite the field while user A's request is using it. The outcome can be displaying the wrong data or operating on the wrong account.

Use local variables and retrieve the authenticated identity from the security context:

~~~java
@Controller
public class AccountController {
    private final AccountQuery accountQuery;

    public AccountController(AccountQuery accountQuery) {
        this.accountQuery = accountQuery;
    }

    @GetMapping("/account")
    public String account(
            @AuthenticationPrincipal AppPrincipal principal,
            Model model) {
        AccountViewModel page = accountQuery.getForUser(principal.userId());
        model.addAttribute("page", page);
        return "account/detail";
    }
}
~~~

The Controller does not hold `principal` in a field. Each method call receives the identity belonging to the authenticated request.

## 3. Never Trust Self-Declared Client Identities or Permissions

Clients can send IDs via path, query, form, or JSON. An ID identifies which resource the client wants to access, but the ID itself does not prove the client has permission to view or edit that resource.

For example, the following endpoint carries risk:

~~~java
@GetMapping("/users/{userId}/orders")
public List<OrderResponse> orders(@PathVariable long userId) {
    return orderService.findByUserId(userId);
}
~~~

Without an authorization check, a user can change `userId` in the URL to request orders belonging to another account. This is an Insecure Direct Object Reference / Broken Object Level Authorization (IDOR/BOLA) vulnerability.

For a "my orders" page, the server should obtain the user ID from the authenticated identity:

~~~java
@GetMapping("/my/orders")
public List<OrderSummaryResponse> myOrders(
        @AuthenticationPrincipal AppPrincipal principal) {
    return orderQuery.findForOwner(principal.userId());
}
~~~

If a feature allows staff to view another customer's orders, that is a distinct use case and must enforce explicit authorization checks. Do not use one generic endpoint allowing arbitrary `userId` values without an access policy.

## 4. Scoping Queries by Owner or Tenant

Permission checks must not live only in the UI or a single `if` statement in the Controller. The application layer and data queries must ensure resources are fetched within the authenticated scope.

For example, a repository can provide a query taking both order ID and owner:

~~~java
public interface OrderRepository {
    Optional<Order> findByIdAndOwnerId(OrderId orderId, UserId ownerId);
}
~~~

The use case uses the server-provided identity:

~~~java
public final class GetOrderForOwner {
    private final OrderRepository orders;

    public GetOrderForOwner(OrderRepository orders) {
        this.orders = orders;
    }

    public Order execute(OrderId orderId, UserId ownerId) {
        return orders.findByIdAndOwnerId(orderId, ownerId)
                .orElseThrow(OrderNotFoundException::new);
    }
}
~~~

The corresponding SQL query may look like:

~~~sql
SELECT id, owner_id, status, total_amount
FROM orders
WHERE id = :orderId
  AND owner_id = :ownerId;
~~~

The `owner_id` predicate ensures a record is returned only if it belongs to the right user. One implementation approach returns `404` for both non-existent resources and unauthorized resources to avoid leaking resource existence. If the product contract requires distinguishing `403` and `404`, apply it consistently per security policy.

### Multi-Tenant Applications

In multi-tenant systems, data scope is usually the tenant rather than only the user. A single user may belong to multiple tenants; the server must resolve the active tenant and verify the user is an authorized member of that tenant.

~~~java
public interface InvoiceRepository {
    Optional<Invoice> findByIdAndTenantId(
            InvoiceId invoiceId,
            TenantId tenantId
    );
}
~~~

All read, update, and delete operations must apply the same tenant scope. Filtering only list endpoints in the Controller while omitting tenant predicates in detail or update queries still leaves a vulnerability.

## 5. Protecting Update and Delete Operations

Checking permissions on reads is not enough. Users must also be prevented from updating or deleting someone else's resource by swapping an ID.

Do not load a record solely by ID and update it without checking ownership:

~~~java
Order order = orders.findById(orderId).orElseThrow();
order.changeDeliveryAddress(address);
orders.save(order);
~~~

Load within the verified scope:

~~~java
Order order = orders.findByIdAndOwnerId(orderId, currentUserId)
        .orElseThrow(OrderNotFoundException::new);
order.changeDeliveryAddress(address);
orders.save(order);
~~~

For sensitive operations, authorization checks should live in the use case or a policy invoked by the use case. This ensures the same rules apply across MVC, REST APIs, background jobs, and other entry points. Never rely on the View hiding "Edit" or "Delete" buttons as access control.

## 6. Using Sessions Within the Right Scope

HTTP is inherently stateless across requests. A session lets the server associate a set of data with a session identified via cookie or equivalent mechanism. Sessions suit certain data spanning multiple steps, yet must be managed carefully.

Information suitable for a session:

- Session ID and login state managed by the security framework.
- User's language or UI preferences.
- A time-bounded multi-step workflow, provided data is controlled and verified upon completion.

What should not go into a session:

- Large lists of entities or mutable business data.
- Sensitive data unnecessary across multiple requests.
- Permission info treated as static long-term if permissions can be revoked.
- A mutable object shared across multiple accounts or multiple sessions.

When a user logs out, the application must terminate the session and clear session-bound data using the framework's mechanism. When switching accounts in the same browser, temporary data from the previous account must never be reused. With Spring Security, use framework-supported logout and session management instead of storing a standalone login flag.

A session also does not replace per-resource authorization checks. A valid session only shows the request belongs to an authenticated session; the use case still must verify access to the requested record.

## 7. Being Careful with Caches and Shared Data

Caches can store data to reduce queries, but cache keys must fully capture the data scope. If results vary by user or tenant while the cache key contains only `orderId`, a cached result may be served to another user.

Example of an under-scoped cache key:

~~~java
@Cacheable("orderDetails")
public OrderDetailViewModel getOrder(long orderId, long userId) {
    // Result depends on both orderId and userId's permissions
}
~~~

If cache configuration uses only `orderId` as the key, data can be shared improperly. A more appropriate key must include the factors determining the output, such as tenant and user:

~~~java
@Cacheable(
    cacheNames = "orderDetails",
    key = "#tenantId + ':' + #userId + ':' + #orderId"
)
public OrderDetailViewModel getOrder(
        long tenantId,
        long userId,
        long orderId) {
    // Verify permissions before returning result
}
~~~

If data is identical for every user within a tenant, the key may need only tenant and resource ID, yet access permissions still must be checked. Never use a per-user cache key as a substitute for authorization. Also define expiration, invalidation when data or permissions change, and avoid caching responses containing personal data in public proxy/CDN caches.

## 8. Asynchronous Tasks and User Context

A request can trigger background tasks such as exporting reports, sending emails, or processing files. When work runs on another thread, do not assume the security context or request context is automatically available.

Instead of passing the entire request object or saving `currentUser` in a singleton, pass a minimal job message containing the resolved identity and scope:

~~~java
public record ExportOrdersJob(
        UserId requestedBy,
        TenantId tenantId,
        Instant requestedAt
) {}
~~~

The worker must verify the job came from a trusted source, enforce permissions per system policy, and scope queries to the corresponding tenant/user. If permissions could be revoked while queued, decide whether to check at job creation time, execution time, or both depending on business rules.

Never trust an arbitrary `userId` sent in a message from the client. Jobs should be created on the server after authenticating the request, recording the requesting identity, and protecting the message. For long-running tasks, track who requested it, which data scope is allowed, and ensure outputs are delivered only to the rightful recipient.

## 9. Concurrency Safety

Multiple requests can read and update the same resource. User isolation prevents cross-user access, while concurrency control prevents overwrites or lost updates within the same scope.

Measures:

- Use transactions with clear boundaries for use cases requiring consistent updates.
- Use optimistic locking (e.g., `@Version` in JPA) when detecting whether a record changed since read is required.
- Use locks or appropriate transaction isolation levels for business operations requiring serialization.
- Never keep mutable request state in singleton beans.
- Avoid using a `static Map` as a user state store without proper synchronization, capacity bounds, distribution, and security design.

Entity example using optimistic locking:

~~~java
@Entity
public class OrderEntity {
    @Id
    private Long id;

    @Version
    private long version;

    private String status;
}
~~~

When two requests update the same order concurrently, the version detects that one operation was based on stale data. The application can return an appropriate conflict error or prompt the user to reload the latest state.

## 10. Data Separation Across MVC Layers

Each layer is responsible for protecting part of the boundary:

| Component | Isolation Responsibility |
| --- | --- |
| Controller | Obtain authenticated identity, bind request data, never keep request state in fields |
| View | Render only supplied data; never treat hiding UI elements as access control |
| Application/use case | Enforce permissions and operation scope, coordinate actions by identity/tenant |
| Model | Protect business invariants and valid state |
| Repository | Query by ID alongside owner/tenant predicates where appropriate |
| Cache | Use properly scoped keys and storage policies; evict or update when data changes |
| Background worker | Receive controlled job context and verify scope at execution time |

The following diagram illustrates the path of identity and access predicates:

~~~mermaid
sequenceDiagram
    actor User as User
    participant S as Security filter
    participant C as Controller
    participant U as Use case
    participant R as Repository
    participant DB as Database
    User->>S: Request with session/token
    S->>S: Authenticate identity
    S->>C: Forward authenticated request
    C->>U: Invoke use case with server-side userId/tenantId
    U->>U: Verify permissions and resource scope
    U->>R: Query by resourceId + owner/tenant
    R->>DB: SELECT with scope predicate
    DB-->>R: Only matching records
    R-->>U: In-scope data
    U-->>C: Authorized result
    C-->>User: View/response DTO
~~~

This diagram is a conceptual flow. Authentication may use session cookies, tokens, or another mechanism; what matters is that identity is verified on the server and data scope is checked before returning or modifying data.

## 11. Testing Multi-User Isolation

Testing with a single account cannot prove data isolation. Create at least two users or two tenants with separate data and verify neither can cross the boundary.

Scenarios to test:

- User A sees only User A's resource list.
- A cannot view, edit, or delete B's resource by swapping IDs in the URL or body.
- A user in tenant A cannot access tenant B's data.
- Two concurrent requests do not mix state or returned responses.
- Cache does not serve A's response to B; data or permission changes trigger invalidation per policy.
- Logging out and logging into another account leaves no temporary data from the previous session.
- Background jobs export only data within the granted scope.
- Views and response DTOs contain no data outside the recipient's permissions.

Endpoint test example:

~~~java
@Test
void userCannotReadAnotherUsersOrder() throws Exception {
    // Current account is user 10; order 900 belongs to user 20.
    mvc.perform(get("/api/orders/900")
                    .with(user("user-10").roles("USER")))
            .andExpect(status().isNotFound());

    verify(orderQuery).getForOwner(new OrderId(900), new UserId(10));
}
~~~

This example only illustrates the concept; principal setup, mocked queries, and status codes must match your application. Integration tests should confirm the security filter actually populates the right identity into context and the repository applies owner/tenant predicates. Parallel tests can be added to catch mutable fields or mis-scoped cache keys.

## 12. Process for Designing a Multi-User Safe Feature

When building a new feature, follow these steps:

1. Identify which user or tenant owns the data.
2. Obtain identity from server-side authentication; never trust client-declared IDs.
3. Define the policy for who can read, create, update, and delete resources.
4. Place owner/tenant predicates inside use cases and repository queries.
5. Keep per-request data in local variables or appropriate scopes; avoid mutable fields in singletons.
6. If using sessions, store only necessary session info and clear it on logout/account switch.
7. If using caches or background jobs, include user/tenant scope in cache keys and job contexts.
8. Control concurrent updates and transactions per business requirements.
9. Test with at least two identities, multiple tenants, and concurrent requests.
10. Inspect responses to verify only data the recipient is authorized to see is returned.

For example, a "my orders" feature should extract the user ID from the principal, pass that identity to the query service, query the repository by owner ID, and construct a response DTO containing only needed fields. When extending into a customer support feature, add a dedicated use case with its own authorization policy instead of removing the ownership predicate from the existing endpoint.

## Conclusion

Data isolation between users requires controlling both in-memory state and long-term data access. In MVC, the Controller obtains the authenticated identity per request; the use case checks permissions and scope; the repository restricts queries by owner or tenant; caches, sessions, and workers preserve the proper context. By keeping per-request state out of shared components and testing with multiple identities, an application reduces the risk of data leaks, unauthorized modifications, and cross-user interference.
