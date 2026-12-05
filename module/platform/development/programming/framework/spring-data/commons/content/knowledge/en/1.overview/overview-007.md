# Choosing Shared APIs While Preserving Business Boundaries

Spring Data Commons provides shared abstractions such as `Repository`, CRUD, derived queries, pagination, sorting, projections, Query by Example, and auditing. These allow applications to use familiar contracts when working with different Spring Data modules.

However, the convenience of a data-access API does not dictate where that API should appear in an application. A repository capable of deleting records does not mean the business allows deleting orders. A method capable of accepting any `Sort` does not mean users may sort by every internal property.

This lesson belongs to the **Overview** chapter of the **SPRING_DATA_COMMONS** module and focuses on the question: **how should you choose and place shared APIs to leverage Spring Data while preserving business intent, rules, and data-modification authority?**

## 1. Distinguishing persistence capability from business action

Consider an e-commerce system:

- The data store can update an order's status field.
- Business rules only allow cancelling an order when it is in a permitted status.
- The user must have permission to act on the order.
- A delivered order cannot be treated as though it never existed simply because the repository supports delete.

Thus, there are two distinct categories of questions:

| Question | Primarily responsible layer |
| --- | --- |
| How is an object persisted and retrieved? | Repository and storage infrastructure |
| Which user is allowed to perform this action? | Authorization policy and application orchestration layer |
| Which status transitions are permitted? | Domain model or business service |
| Which data must change together in one transaction? | Use-case design and transaction configuration |
| Which projection, pagination, or index does a query need? | Read-flow design and query infrastructure |

Spring Data Commons excels at expressing data operations. It does not know your application's full business rules to automatically turn a `save` operation into a valid business action.

The **business boundary** is where you define who may request an action, what that action means, and which invariants must remain true when data changes.

## 2. Start from the use case before choosing an interface

A path that easily leads to overly broad APIs is starting with the question: "Which interface has the most convenient methods?"

A better-grounded approach is to describe the needs first:

| Use case | Actual data need | Rules to preserve |
| --- | --- | --- |
| Cancel an order | Find one order, save new status | Verify authorization, allowed status, and update conflicts |
| View my orders | Read summary fields by page | Restrict owner scope, page size, and sort options |
| Search products (admin) | Filter by supported criteria | Control search criteria and access permissions |
| Record modifier | Capture principal and timestamp on save | Principal source must be trustworthy; auditing must be configured |

Only then decide whether to use `CrudRepository`, a narrower `Repository` interface, projections, `Slice`, QBE, or repository extension mechanisms.

This order avoids designing business workflows around whichever buttons a CRUD API happens to provide.

## 3. A controllable responsibility model

You can structure an application along these lines:

```mermaid
flowchart TD
    A["Controller or other entry point"] --> B["Application use case"]
    B --> C["Domain model and business policies"]
    B --> D["Repository contract or query port"]
    E["Spring Data adapter"] -.-> D
    E --> F["Spring Data repository and storage module"]
    F --> G["Data store"]
```

In this diagram:

- The entry point receives requests, converts data, and obtains identity information from a trusted source.
- The use case orchestrates authorization checks, loads data, executes business behavior, and saves results.
- The domain model holds rules such as order cancellation conditions.
- The repository contract or query port describes the data needs required by the application.
- The adapter integrates those needs with Spring Data and the storage technology.

This is an architectural option, not a mandatory requirement of Spring Data Commons. For small applications, an application service can directly use a sensibly scoped Spring Data repository. For complex domains or explicit framework-isolation requirements, a separate contract and adapter often manage dependencies better.

What matters is knowing where you are placing dependencies and why, rather than adding an intermediate layer merely to forward every method mechanically.

## 4. Choose the smallest repository contract that meets the need

### 4.1. Use `CrudRepository` when the full CRUD scope genuinely fits

`CrudRepository<T, ID>` is convenient when the consumer needs most common CRUD operations. It provides contracts for methods such as saving, finding by identifier, listing, or deleting.

Yet when a service only needs to read one order and save a valid change, exposing `deleteAll` to that service does not make business intent clearer.

A wide interface does not corrupt data on its own. The problem is that the callable action surface exceeds what the component needs, making it easier for out-of-policy write paths to appear.

### 4.2. Selectively expose methods on `Repository`

`Repository<T, ID>` is a marker interface that does not declare the full CRUD suite itself. You can pick only the signatures that match the base repository implementation supported by the module:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.repository.Repository;

public interface OrderDataRepository
        extends Repository<OrderEntity, UUID> {

    Optional<OrderEntity> findById(UUID id);

    <S extends OrderEntity> S save(S entity);
}
```

In this example, `OrderEntity` is a type already mapped for the storage module in use. The interface does not expose delete or list-all operations.

The signatures above intentionally match the corresponding CRUD contract. When inventing a different method name yourself, do not assume infrastructure will automatically recognize it as a built-in CRUD method.

For example, declaring `cancelOrder(UUID id)` on a repository does not make Spring Data understand order cancellation rules. That method needs a valid implementation if placed in a repository; in many designs, cancellation behavior belongs in the use case and domain model.

### 4.3. Understand the limits of a narrow interface

A narrow interface reduces unintended operations and clarifies consumer needs. It does not replace:

- User- or tenant-level authorization checks.
- Database constraints.
- Concurrency conflict control.
- Object state-transition rules.
- Appropriate transaction configuration.

Similarly, a repository exposing only `findById` can still leak data if callers are allowed to pass another user's identifier without access-scope validation.

## 5. Example: cancelling an order instead of arbitrarily mutating a status field

Suppose the application's rules are:

1. Only orders in `CREATED` status may be cancelled.
2. Cancelling an already `CANCELLED` order is treated as a no-op.
3. The acting principal must be authorized by the authorization policy.
4. Under concurrent updates, the application must detect and handle conflicts according to the storage design.

The Java snippets in this section illustrate responsibility separation; domain types, mapping, wiring, and error handling must be completed in the concrete application.

### 5.1. State-transition rules belong in the domain model

A method inside `Order` can express the behavior:

```java
public void cancel() {
    if (status == OrderStatus.CANCELLED) {
        return;
    }

    if (status != OrderStatus.CREATED) {
        throw new IllegalStateException(
            "Only newly created orders can be cancelled"
        );
    }

    status = OrderStatus.CANCELLED;
}
```

This method needs no knowledge of `Pageable`, table names, or how Spring Data creates proxies. It enforces a concrete rule and transitions the object to a valid state.

If any consumer could call a setter like `setStatus`, that rule could be bypassed. Therefore, an object's API should reflect permitted behaviors, especially when state changes carry business meaning.

### 5.2. Application contracts can be independent of Spring Data

If framework isolation is needed, the application can define its own contract:

```java
import java.util.Optional;
import java.util.UUID;

public interface OrderRepository {

    Optional<Order> findById(UUID id);

    Order save(Order order);
}
```

This is an application-owned interface. It does not extend `org.springframework.data.repository.Repository`, so Spring Data does not automatically generate an implementation from these two signatures alone.

An adapter uses `OrderDataRepository` to fulfill the contract. The adapter is also responsible for converting between `Order` and `OrderEntity` if the design separates the domain model from the persistence model.

Mapping must preserve essential metadata, including version-control metadata when used. Constructing a fresh entity from a domain object while dropping its version can break new-entity detection or concurrency control.

The contract returns `Order` after saving so the caller can receive state produced by the persistence mechanism. Do not assume the input object is always the final result for every `save` implementation.

### 5.3. Use case orchestrating the action

In a Spring application using synchronous transactions, the use case can be structured as:

```java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CancelOrderService {

    private final OrderRepository orders;
    private final CancelOrderPolicy cancelPolicy;

    public CancelOrderService(
            OrderRepository orders,
            CancelOrderPolicy cancelPolicy) {
        this.orders = orders;
        this.cancelPolicy = cancelPolicy;
    }

    @Transactional
    public UUID cancel(UUID orderId, Actor actor) {
        Order order = orders.findById(orderId)
            .orElseThrow(() ->
                new IllegalArgumentException("Order not found")
            );

        cancelPolicy.checkAllowed(actor, order);

        order.cancel();

        Order saved = orders.save(order);
        return saved.id();
    }
}
```

`Actor` and `CancelOrderPolicy` are application types, not Commons APIs. The principal must come from a trusted authentication context. Policies may inspect owner, role, and tenant according to real requirements.

`@Transactional` belongs to Spring's transaction infrastructure, not a built-in guarantee from Commons. It takes effect only when the application has configured an appropriate transaction mechanism and the call passes through the transaction-applying infrastructure. Transaction scope also depends on the transaction manager and storage technology in use.

In multi-tenant applications, consider scoping the order-loading query directly by the trusted tenant as well, then continuing to apply required business policies. Loading by a global ID alone does not carry tenant boundaries automatically.

### 5.4. Transactions do not automatically resolve all conflicts

Two requests could simultaneously read an order in `CREATED` status: one cancels it while the other confirms payment. Both could pass checks against the read data if proper coordination is missing.

Depending on the data store, the design can use optimistic locking, atomic conditional updates, or another mechanism supported by the module. The application must decide how to respond to conflicts; you should not blindly retry every action that has side effects.

A shared repository interface and a `save` call do not by themselves prove business rules hold under concurrent access.

## 6. Aggregate boundaries dictate where data changes happen

An aggregate is a group of objects managed through a root object to uphold consistency rules for that group. For example, `Order` can manage order lines and total calculation rules.

If the total amount must always match the order lines, an API allowing direct line edits bypassing `Order` can break that invariant.

With an aggregate-oriented design:

- Repositories serving business mutations normally target the aggregate root.
- Changes to internal members go through behaviors on the root.
- Avoid creating a public generic CRUD repository for every child type just because each type has a corresponding table or document.

This does not forbid read queries spanning multiple aggregates directly. A reporting screen may need joins or a dedicated read model. Write boundaries for consistency and read shapes for display do not have to be identical.

Commons does not infer full business boundaries from generics `<T, ID>` alone. That is an application design decision that must align with the data store's transactional capabilities.

## 7. Place pagination and sorting at the right boundary

### 7.1. When using `Pageable` directly makes sense

In a Spring application where application services intentionally depend on Spring Data, accepting `Pageable` or returning `Page` in the application layer can be a pragmatic choice.

Clarify the constraints:

- Where page numbering starts and what the maximum page size is.
- Which properties are allowed for sorting.
- Whether total element counts are actually needed.
- How results are represented in external APIs.

A controller should not pass arbitrary client-supplied property names straight to a repository without validation. This boundary keeps contracts stable, avoids inadvertently allowing sorting on internal fields, and prevents expensive queries.

### 7.2. When an independent contract is needed

If you want the core application free of Spring Data dependencies, you can model an application-meaningful request:

```java
public enum OrderListSort {
    NEWEST,
    OLDEST
}
```

```java
public record OrderListRequest(
        int page,
        int size,
        OrderListSort sort) {

    public OrderListRequest {
        if (page < 0) {
            throw new IllegalArgumentException("Page must be non-negative");
        }

        if (size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "Page size must be between 1 and 100"
            );
        }

        if (sort == null) {
            throw new IllegalArgumentException("Sort option is required");
        }
    }
}
```

The limit of 100 is this example's choice, not a default limit in Spring Data Commons.

The adapter maps the validated choice to the shared API:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = switch (request.sort()) {
    case NEWEST -> Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    );
    case OLDEST -> Sort.by(
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
    );
};

Pageable pageable = PageRequest.of(
    request.page(),
    request.size(),
    sort
);
```

This snippet resides inside an adapter method, where `request` is an `OrderListRequest`. `createdAt` and `id` must be validly mapped and sortable properties in the module being used.

This mapping lets external contracts speak in terms of "newest" instead of coupling to a specific storage property name. The tie-breaker key supports deterministic order when timestamps match; pagination still needs to account for data changing between reads.

### 7.3. Choosing `Page` vs. `Slice` based on UI needs

| Need | Potentially suitable option |
| --- | --- |
| Display total page count and total result count | `Page<T>` |
| Only need to know if more data exists to load | `Slice<T>` |
| Only need a small bounded list without page metadata | A list contract with an explicit limit |

Producing `Page` may require a count query. `Slice` does not require total element counts by contract, yet it still incurs real query cost. Support and optimization must be evaluated by module, query, and indexes.

There is no need for a domain model method like `Order.cancel()` to know about page numbers or total record counts. Those belong to read flows and the application-serving layer.

## 8. Projections for read flows, aggregates for state-changing behavior

An order-list screen might need only the identifier, status, and total amount:

```java
import java.math.BigDecimal;
import java.util.UUID;

public interface OrderSummaryView {

    UUID getId();

    OrderStatus getStatus();

    BigDecimal getTotal();
}
```

With a module supporting interface projections and the corresponding query, a read repository can declare:

```java
import java.util.UUID;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.Repository;

public interface OrderSummaryDataRepository
        extends Repository<OrderEntity, UUID> {

    Slice<OrderSummaryView> findByTenantIdAndCustomerId(
        UUID tenantId,
        UUID customerId,
        Pageable pageable
    );
}
```

The example assumes `OrderEntity` has properties `tenantId`, `customerId`, `id`, `status`, and `total`. Method names and projection getters must match the model and the specific module's capabilities.

Scope-limiting identifiers must be obtained or validated from the access context; clients must not be allowed to pick arbitrary tenants merely because the method has a `tenantId` parameter.

An adapter can convert projections into application-contract DTOs before returning results. That helps when you do not want public APIs depending on projection interfaces or how Spring Data materializes result objects.

Projections help express read needs. They do not represent the full aggregate for executing write behaviors. Do not fetch a few summary fields, reconstruct an incomplete object, and save it as if all state needed for business rules had been loaded.

Moreover, projections do not guarantee that a query always reads only the declared columns or fields. Optimization level depends on the projection type and executing module.

## 9. Derived queries and QBE must stay within permitted query bounds

### 9.1. Derived queries fit cleanly expressible conditions

A name like `findByTenantIdAndCustomerId` makes filter conditions explicit. Yet the method name does not perform authorization checks or know whether parameters are trustworthy.

When a query name becomes too long or has many hard-to-read conditional branches, consider another query mechanism or implementation supported by the module. Do not force every search rule into a single method name.

### 9.2. QBE should not turn an entity into a public search form

An approach that easily loses control is accepting an entire entity from an HTTP request and using it directly as a Query by Example probe.

When you do that, internal storage fields can unintentionally become public search criteria. Primitive default values can also enter conditions even when the user never intended to filter by them.

A more intentional approach is:

1. Define a search-criteria DTO containing only allowed fields.
2. Validate values, permissions, and access scope.
3. Map accepted fields to a probe or appropriate query mechanism.
4. Configure `ExampleMatcher` with the exact required semantics.
5. Ensure mandatory scoping conditions are always applied.

Do not assume every combination of conditions can be expressed with QBE. If you need complex conditions or access-scope guarantees that your QBE approach cannot clearly enforce, choose another query API supported by the module.

Commons provides `Example` and `ExampleMatcher`; it does not decide which business criteria are permitted to expose.

## 10. Auditing, metadata, and repository extensions have distinct roles

### 10.1. Auditing records changes; policies decide change permission

Abstractions such as `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`, and `AuditorAware` help record creation/modification info when the module is properly configured.

Knowing who modified data does not mean they were allowed to modify it. Auditing does not replace authorization checks before making changes.

The auditor source must also come from a trusted context. Never accept a client-supplied `modifiedBy` field and treat it as verified identity.

If business requirements demand storing full cancellation history, cancellation reasons, or previous snapshots, "last modifier" and "last modified timestamp" fields are not sufficient to satisfy that requirement.

### 10.2. Metadata serves infrastructure

Repository metadata and mapping metadata help infrastructure identify domain types, identifiers, and properties. They are useful when building generic adapters or extending the framework.

Do not infer that a property named `status` seen in metadata is safe to mutate freely. State-transition semantics must come from business rules, not guesses from data structure.

Nor should you use property enumeration to automatically expose every field as a filter, sort key, or client-updatable field.

### 10.3. Extending repositories when custom data-access behavior is needed

Repository fragments or custom implementations fit when you need to encapsulate a query/persistence operation that standard methods do not handle well.

For example, a conditional update to detect conflicts might need a store-specific implementation. The contract should express the outcome clearly, such as update succeeded or state already changed.

However, do not hide full business orchestration, payment-service calls, and notification sending inside a repository method just because a fragment lets you write arbitrary Java code. Use cases still need a clear place to coordinate those responsibilities.

## 11. Avoid building one generic repository for every store and every domain

A generic base repository can be useful when it genuinely shares a small contract across aggregates. Yet a "save anything, find by any field, delete any object" interface typically creates several problems:

- Loses concrete domain and identifier meaning.
- Exposes actions that some aggregates do not allow.
- Assumes every module supports the same query styles.
- Hides differences in transactions, mapping, and update mechanics.
- Causes changes to one shared method to affect many unrelated domains.

If you use a base repository interface in Spring Data, `@NoRepositoryBean` tells infrastructure not to instantiate a bean directly for that intermediate interface. That annotation does not turn an overly broad contract into a well-bounded one.

A helpful rule is: **share only what has the same meaning and the same behavioral requirements**. Two methods both named `save` are not enough proof that two domains should share every operation.

For example, `JpaRepository` has capabilities tied to JPA; MongoDB or other store repositories have their own characteristics. Do not force them into an abstraction promising capabilities that one side does not have.

## 12. API selection table by need

| Situation | Selection direction | What to control |
| --- | --- | --- |
| Service needs many common CRUD operations | `CrudRepository` or appropriate module interface | Do not use CRUD to bypass business behaviors |
| Service only needs to find and save one aggregate | Selective interface on `Repository`, or custom application contract | Execution path, aggregate rules, and access control |
| Domain needs independence from Spring Data | Application-owned contract, implemented by an adapter | Mapping, IDs, version metadata, and storage errors |
| List reads only a subset of fields | Appropriate projection and DTO | Data scope, exposed fields, and module support |
| UI needs total page count | `Page` | Count cost and result consistency |
| UI loads more without needing totals | `Slice` | Query method, ordering, and actual cost |
| Search from several optional fields | QBE when conditions can be expressed | Criteria allowlist and mandatory scoping conditions |
| Specialized query or update | Fragment or module-specific mechanism | Return semantics, transactions, and conflict handling |
| Record creator/modifier | Properly configured auditing | Auditor source and separate business history requirements |

No single interface is optimal for every row in this table. Choices should stem from consumer needs, acceptable framework coupling, and actual capabilities of the storage module.

## 13. Design practice scenario

Suppose you are assigned two features:

- Customers cancel a newly created order.
- Customers view their order list ordered by newest first.

An initial proposal puts a repository exposing full CRUD and pagination directly into the controller, binds an entity from the request, calls `save` to change status, and uses `findAll(Pageable)` to display the list.

Evaluate that proposal against four questions:

1. Who checks whether the order is cancellable and whether the caller has permission to cancel?
2. What prevents the request from overwriting fields such as total amount or owner?
3. What condition ensures the list contains only orders belonging to the logged-in user?
4. What mechanism detects that the order was paid while the cancel request was being processed?

A design direction aligned with these requirements is:

- The controller accepts a cancel command with only necessary fields, gets the principal from the authentication context, and calls the use case.
- The use case applies access policy, loads the aggregate within the appropriate scope, and invokes the `cancel` behavior.
- The repository saves the result using the chosen transaction and concurrency-control mechanisms.
- The listing flow uses a query scoped to owner/tenant, with controlled projections and sort options.
- Results returned from the API are represented by DTOs tailored to client needs.

You do not have to split into two storage models or build a complex read/write architecture for this example. Separating responsibilities already clarifies where rules live and where shared APIs are used.

## 14. Key takeaways

Spring Data Commons enables reusing data-access contracts. Preserving business boundaries requires selecting contracts per use case, placing state-changing behavior where invariants are enforced, and scoping data by actual access permissions.

Use `Repository`, CRUD, derived queries, pagination, projections, QBE, auditing, or metadata when they serve a clear need. When extending, share only what shares the same meaning and verify the capabilities of the module in use. A shared API is most valuable when its convenience is paired with an explicit business contract.
