# Managing User Context, Action Permissions, and Use Case Parameters

The application layer orchestrates a use case: identifying who is requesting execution, checking whether that person is allowed to perform the action within the relevant data scope, receiving the required parameters, invoking business rules, and persisting the result. If these pieces of information are mixed together or taken from untrusted sources, the system may let users operate on someone else's data, apply incorrect permissions, or tightly couple the use case to HTTP and the security framework.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, focusing on organizing software using layered architecture. In the **Application Layer** chapter, we examine how the application layer manages user context, action permissions, and use case parameters through an example of changing the delivery address of an order in Java/Spring.

## Distinguishing Identity, Permissions, and Input Data

Three groups of information are related but should not be treated as one:

| Information Group | Meaning | Example |
|---|---|---|
| User context (actor context) | Who is making the request and in what scope they are operating | `userId`, `tenantId`, verified authorities |
| Action permissions (authorization) | Whether that user is allowed to perform the specific action on this feature or resource | Allowed to change order delivery address; allowed to manage all orders in the store |
| Use case parameters (use-case input) | Data the user wants to use to perform the action | `orderId`, new address, expected order version |

For example, a user submits a request to change the delivery address of order `A123`. `orderId` is a parameter identifying the target resource. The sender's identity must come from the login session or authentication credentials verified by the server. Permission to change the address is evaluated based on identity, privileges, and the order itself. Do not treat `userId`, `tenantId`, or `role` sent by the client in JSON as proof of identity or permissions.

### Authentication and Authorization

**Authentication** answers the question "who is the caller?". For instance, Spring Security verifies a token or login session and produces an authenticated `Authentication` object.

**Authorization** answers the question "what is the caller allowed to do?". This may depend on authorities, roles, ownership relationships, resource state, tenant scope, or organizational policies. Logging in successfully does not mean the user is allowed to perform every operation.

A role is typically a way of grouping permissions. For example, an `ORDER_MANAGER` role may map to the authorities `ORDER_READ`, `ORDER_CANCEL`, and `ORDER_ADDRESS_CHANGE`. In use case code, checking a specific authority usually expresses intent more clearly than checking a broad role name.

## User Context in the Application Layer

User context is the minimal set of information needed for a use case to know who is acting and to scope the data to access. An immutable data type can be defined as follows:

```java
public record ActorContext(
        UUID userId,
        UUID tenantId,
        Set<String> authorities) {

    public ActorContext {
        Objects.requireNonNull(userId, "userId");
        Objects.requireNonNull(tenantId, "tenantId");
        authorities = Set.copyOf(authorities);
    }

    public boolean hasAuthority(String authority) {
        return authorities.contains(authority);
    }
}
```

`userId` identifies the person performing the operation; `tenantId` identifies the organization or data space the user is operating within; `authorities` holds verified and normalized permissions. `Set.copyOf` creates an unmodifiable copy so processing code cannot accidentally alter the permission set during execution.

This is an example of a context suited for a multi-tenant application. A single-tenant application may not need `tenantId`. Another system might need a branch ID or project scope. Include in the context only values meaningful across use cases; do not turn it into a bag holding every header, cookie, HTTP detail, locale, IP address, and arbitrary data.

The context should be built from the authenticated identity at the application boundary. For example, a controller receives a principal provided by Spring Security and maps it to the application's data type:

```java
@RestController
class OrderController {
    private final ChangeDeliveryAddressService changeAddress;

    OrderController(ChangeDeliveryAddressService changeAddress) {
        this.changeAddress = changeAddress;
    }

    @PutMapping("/orders/{orderId}/delivery-address")
    ResponseEntity<Void> changeAddress(
            @PathVariable UUID orderId,
            @Valid @RequestBody ChangeAddressRequest request,
            @AuthenticationPrincipal UserPrincipal principal) {

        ActorContext actor = new ActorContext(
            principal.userId(),
            principal.tenantId(),
            principal.authorities()
        );

        ChangeDeliveryAddressCommand command =
            new ChangeDeliveryAddressCommand(
                orderId,
                request.street(),
                request.city(),
                request.expectedVersion()
            );

        changeAddress.handle(actor, command);
        return ResponseEntity.noContent().build();
    }
}
```

`UserPrincipal` here is an application-defined principal type and is created only after the authentication mechanism verifies credentials. Class names and mapping mechanisms may vary per Spring Security configuration. The controller's job is converting from protocol and principal into the application's context and command. The application service does not need to receive `HttpServletRequest`, cookies, or raw tokens.

In another design, the application service can call a port such as `CurrentActorProvider` to obtain the current context. That approach is helpful when you do not want to pass `ActorContext` through many calls, though you should avoid turning the provider into hard-to-test global state. Whichever approach is chosen, dependencies on Spring Security should be kept at the adapter or appropriate boundary, and the use case needs a clear contract to know who the actor is.

## Use Case Parameters Must Express the Action

Use case parameters describe the data needed to execute a specific action. They can be grouped into a command rather than passing a long list of separate parameters:

```java
public record ChangeDeliveryAddressCommand(
        UUID orderId,
        String street,
        String city,
        long expectedVersion) {
}
```

The command holds the order ID, the new address, and the version the client previously read. `expectedVersion` can be used to detect concurrent updates and avoid overwriting newer changes the user has not seen. Required fields, string lengths, and basic formats should be checked at the boundary with Bean Validation or an equivalent validator.

Context and command serve different purposes. `ActorContext` describes who is acting; the command describes the action and requested data. Do not add `userId` to the command just because the client can send it. Nor should the client be allowed to choose `tenantId` or a list of authorities. If a use case needs a target subject distinct from the actor — for example, an administrator updating an employee profile — the command can contain `employeeId`; access permission to that target must still be checked based on the authenticated actor.

## Checking Permissions at the Right Scope

Authorization often requires multiple complementary layers of checks:

1. **Functional permission:** does the user have permission to perform this action, such as `ORDER_ADDRESS_CHANGE`?
2. **Data scope:** does the resource belong to the tenant or scope the user is permitted to access?
3. **Resource-specific permission:** is the user the owner of the order, an assignee, or someone with permission to manage that order?
4. **Business rule:** does the current state allow changing the address — for instance, a delivered order can no longer have its address edited?

These checks answer different questions. A user with general permission to change addresses still cannot edit another tenant's order. An order owner still cannot edit the address after delivery if business rules forbid that operation.

Example application service orchestrating the steps:

```java
@Service
class ChangeDeliveryAddressService {
    private final OrderRepository orders;

    ChangeDeliveryAddressService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void handle(
            ActorContext actor,
            ChangeDeliveryAddressCommand command) {

        if (actor == null) {
            throw new UnauthenticatedException();
        }

        if (!actor.hasAuthority("ORDER_ADDRESS_CHANGE")) {
            throw new ForbiddenOperationException();
        }

        Order order = orders
            .findByIdAndTenantId(command.orderId(), actor.tenantId())
            .orElseThrow(OrderNotFoundException::new);

        boolean isOwner = order.isOwnedBy(actor.userId());
        boolean canManageAll = actor.hasAuthority("ORDER_MANAGE_ALL");
        if (!isOwner && !canManageAll) {
            throw new ForbiddenOperationException();
        }

        order.changeDeliveryAddress(
            new Address(command.street(), command.city()),
            command.expectedVersion()
        );
        orders.save(order);
    }
}
```

The example assumes the repository has a method querying by both order ID and tenant. The tenant condition is pushed into the query to restrict data right where the resource is loaded. When no order is found in the current tenant, the application can return a not-found error. For some systems, responding this way also helps avoid leaking that another tenant's resource exists.

`isOwnedBy` checks the relationship between the actor and the order; `ORDER_MANAGE_ALL` is a management permission overriding the ownership requirement within the tenant scope. After access is confirmed, `order.changeDeliveryAddress` must still protect the order's invariants itself, such as rejecting when delivered. The application service orchestrates permissions and workflow; the domain object protects its own valid state.

Not every project needs a separate policy class. When access rules are simple, checks can reside in the application service. When policies are complex or used across multiple use cases, they can be extracted into an `OrderAccessPolicy` or an appropriate abstraction. What matters is that every call path to the use case goes through the necessary checks, including calls from background jobs or another interface.

## Where Checks Sit in Spring

Spring Security provides several ways to enforce permissions. For example, `@PreAuthorize("hasAuthority('ORDER_ADDRESS_CHANGE')")` can block a use case when the actor lacks the functional permission. This is a useful safeguard and expresses policy at the call site. However, that check does not automatically verify whether the user owns the specific order or whether the order belongs to the current tenant. Resource-dependent conditions must be checked after loading the resource within the appropriate scope.

Some projects place `@PreAuthorize` on controllers, some place it on application services, and some combine it with explicit checks inside the use case. Choose placement so that every entry point is protected consistently. Do not rely merely on UI buttons being hidden or disabled; clients can craft HTTP requests directly.

Common errors should have consistent meanings:

- Unauthenticated: typically mapped to HTTP `401 Unauthorized`.
- Authenticated but lacking permission: typically mapped to `403 Forbidden`.
- Resource not found within accessible scope: typically mapped to `404 Not Found`.
- Invalid input data: typically mapped to `400 Bad Request`.
- Version or state conflict: may map to `409 Conflict` depending on API contract.

HTTP status codes are a decision of the interface adapter. The application layer can throw meaningful errors such as `OrderNotFoundException` or `ForbiddenOperationException`; a controller advice or exception handler translates them into appropriate responses.

## Not Turning Context into Global State

In synchronous web applications, Spring Security typically stores `SecurityContext` per execution thread. This storage mechanism is convenient for web adapters, but it does not mean every class should call `SecurityContextHolder` anywhere. Reading hidden context prevents use case signatures from showing complete inputs, complicates unit testing, and easily introduces bugs when offloading work to another thread.

For asynchronous processing or background jobs, do not assume the original request's context is automatically present. If an action needs to continue on behalf of the initiator, pass a job record containing the verified actor and tenant, record proper audit logs, and re-evaluate permissions at execution time per system policy. For work running under a service account, explicitly express the service identity and its own permissions; do not impersonate an end user.

Technical information such as a correlation ID can be propagated via logging/tracing context. Locale or time zone should only become use case parameters when they actually affect business outcomes. Separating context types keeps `ActorContext` from turning into an object holding everything.

## Testing Context and Action Permissions

Both permitted and denied cases should be verified, especially at tenant boundaries and resource-level permissions:

| Scenario | Expected Outcome to Verify |
|---|---|
| No authenticated actor | Use case rejects the request |
| Actor lacks `ORDER_ADDRESS_CHANGE` | Does not load or modify order; returns appropriate authorization error |
| Actor has functional permission but order belongs to another tenant | Repository does not return out-of-tenant order; does not leak that data |
| Actor in same tenant but neither owner nor manager | Denies operation on the specific resource |
| Actor is owner or has appropriate management permission | Use case proceeds and persists valid change |
| Order already delivered | Domain rejects change per business invariant |
| Stale order version | Conflict detected rather than silently overwriting |
| Client sends fake `userId`, `tenantId`, or role in body | Fake values do not affect actor context or permission decisions |

Application service unit tests can use fake repositories to verify authorization branches and orchestration order. Integration tests should confirm tenant queries actually restrict data. Web tests with Spring Security can verify tokens or principals map properly and errors convert to the right HTTP status codes. Testing only the happy path misses many critical authorization bugs.

## Balancing Security and Complexity

Making actor and command explicit data types keeps use cases readable, testable, and callable from REST APIs, admin interfaces, or background jobs. In return, some extra types must be defined and mapped. For very small applications, you can start with a lean context and simple commands; expand only when tenants, multiple permission groups, or resource access rules become genuinely necessary.

Do not pile every decision into controllers, nor turn application services into gigantic authorization engines. Controllers convert authentication details into application context; application services orchestrate use cases and check appropriate permissions; the domain protects business invariants; repositories restrict reads and writes to the data scope. Exact component roles may vary by model, but the source of identity must be trustworthy and every operation on resources must be verified server-side.
