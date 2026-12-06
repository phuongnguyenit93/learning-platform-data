# Propagating Persistence Context to Subflows

A multi-step flow often splits the journey into a parent flow and one or more subflows. For example, an ordering flow calls subflows to edit an address, select a shipping method, or confirm payment. When these flows operate on the same JPA entity, a common question arises: is the parent flow's persistence context automatically propagated to the child flow, and how can an entity remain managed across that boundary?

You must distinguish three lifecycles: the lifecycle of the flow execution, the lifecycle of a transaction, and the lifecycle of a JPA persistence context. Spring Web Flow can retain navigation data across multiple HTTP requests; Spring transactions manage transactions along configured boundaries; a JPA persistence context manages tracked entities within a unit of work. These three lifecycles do not automatically coincide. A subflow is neither a new transaction nor a mechanism that automatically transfers an `EntityManager` from parent flow to child flow.

In a Spring Web Flow application integrated with Spring and JPA, the standard design is to pass IDs or commands/DTOs across the subflow boundary, then let services open appropriate transactions, load entities within that transaction's persistence context, and perform updates. Only when a subflow executes synchronously on the same thread and genuinely inside an active transaction can a service using `REQUIRED` propagation join the current transaction and persistence context.

## 1. What is a persistence context?

A JPA persistence context is the region managing entity instances in the managed state. Within a persistence context, each entity is identified by its entity type and primary key; once loaded, repeated lookups within the same context typically return the same managed instance. The persistence context tracks changes to synchronize them to the database upon flush or commit.

Basic entity states:

| State | Meaning | Example |
|---|---|---|
| New / transient | Newly created entity, not yet managed by a persistence context | `new Order()` not yet persisted |
| Managed | Entity currently managed by a persistence context | Entity loaded via repository inside the current transaction |
| Detached | Entity previously managed but no longer bound to that persistence context | Entity retained after a transaction-scoped context closes |
| Removed | Entity marked for deletion in the persistence context | Calling `EntityManager.remove(order)` |

A persistence context can be created when a transaction starts and closed when the transaction finishes. This is the common transaction-scoped model in Spring applications using JPA. When the context closes, entities previously managed by it become detached. The fact that a Java object still exists in memory does not mean it is still managed.

`EntityManager` is the API for interacting with a persistence context. In Spring, a bean injected via `@PersistenceContext` is usually a shared proxy; when invoked inside an active transaction, the proxy delegates to the `EntityManager` bound to the current transaction. Do not mistake this proxy for a concrete `EntityManager` object suitable for storage in flow scope or passing to the browser.

## 2. Flow execution, transaction, and persistence context have different lifecycles

A flow execution can live across multiple requests. A user may pause on an address entry screen for several minutes before clicking Continue. Each request runs on a server thread; Spring-managed transactions typically open and close inside a single service call.

```mermaid
flowchart TD
    A[HTTP request 1] --> B[Parent flow: view-state]
    B --> C[Service @Transactional]
    C --> D[Transaction 1 and persistence context 1]
    D --> E[Commit / service ends]
    E --> F[Flow pauses, waiting for user]
    F --> G[HTTP request 2]
    G --> H[Parent flow invokes subflow]
    H --> I[Subflow invokes Service @Transactional]
    I --> J[Transaction 2 and persistence context 2]
    J --> K[Commit / service ends]
```

In the diagram, the parent flow and subflow may belong to the same flow execution, yet the two service calls still run in two different transactions. The flow engine retains state and scoped data between requests; no transaction is kept open while the user reads and fills out forms.

Consequently, you cannot assume an entity loaded in the first request stays managed in a later request. If an entity is stored in `flowScope` or `conversationScope`, it may simply be a detached object. When the subflow calls a service with a new transaction, the new persistence context does not automatically treat that object as managed.

## 3. Subflows do not automatically propagate EntityManager

`subflow-state` passes data through `input` elements and can receive return values from the child flow via outputs. This mechanism passes values per the contract between the two flows; it does not transfer a transaction or persistence context.

Example of parent flow passing an order ID:

```xml
<subflow-state id="editOrder" subflow="order-edit">
    <input name="orderId" value="flowScope.orderId" />
    <transition on="updated" to="reviewOrder" />
    <transition on="cancelled" to="reviewOrder" />
</subflow-state>
```

The child flow declares the matching input and loads the entity when needed:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="editOrderDetails">
    <input name="orderId" type="long" />
    <!-- Child flow states -->
</flow>
```

Inside the subflow, the service looks up the order by `orderId` within the transaction of the operation itself. This clarifies data boundaries and avoids depending on whether an entity loaded in an earlier request is still managed.

Never pass `EntityManager`, Hibernate `Session`, connections, or transaction objects via `input`. Never store those objects in `flowScope` or `conversationScope`. They carry lifecycle and thread constraints incompatible with flow state that may be persisted or restored across requests.

## 4. When is a persistence context actually shared?

Spring manages transactions per thread through the transaction manager. With `JpaTransactionManager`, an `EntityManager` tied to the current transaction is bound to the thread. The shared `EntityManager` proxy injected into repositories or services locates that context when a method is invoked.

If a service method running inside a transaction calls another service on the same thread, `REQUIRED` propagation on the called service joins the existing transaction. Both operations share the persistence context managed by the transaction manager.

Example:

```java
@Service
public class OrderApplicationService {
    private final OrderRepository orderRepository;
    private final AddressApplicationService addressService;

    public OrderApplicationService(
            OrderRepository orderRepository,
            AddressApplicationService addressService) {
        this.orderRepository = orderRepository;
        this.addressService = addressService;
    }

    @Transactional
    public void updateShippingAddress(Long orderId, AddressCommand command) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        addressService.applyTo(order, command);
        order.recalculateShipping();
    }
}

@Service
public class AddressApplicationService {

    @Transactional(propagation = Propagation.REQUIRED)
    public void applyTo(Order order, AddressCommand command) {
        order.changeShippingAddress(command.toValue());
    }
}
```

In this case, `applyTo` joins the open transaction of `updateShippingAddress`; the `order` entity remains managed in that persistence context. This is a synchronous service call within the same processing call chain, not Spring Web Flow automatically transferring a persistence context across a `subflow-state`.

If the parent flow calls `orderApplicationService.updateShippingAddress(...)`, the method finishes and the transaction commits before the flow moves to the next state. A subflow invoked afterward does not automatically join an already-closed transaction. When the subflow calls a `REQUIRED` service with no active transaction, that service opens a new transaction.

For propagation to work as expected, the call must pass through a Spring transaction proxy. Calling another `@Transactional` method via self-invocation on the same object usually bypasses the proxy and does not trigger a new transaction interceptor. Place transaction boundaries on service beans callable through proxies.

## 5. Meaning of common propagation modes

Transaction propagation dictates how a service method behaves when a transaction already exists. It is not a setting on `subflow-state` and does not extend a transaction across HTTP requests.

| Propagation | Behavior | Usage in flows/subflows |
|---|---|---|
| `REQUIRED` | Joins existing transaction; creates a new one if none exists | Appropriate default for most business services |
| `REQUIRES_NEW` | Suspends current transaction and creates an independent one | Use only when an intentional independent commit/rollback is needed |
| `SUPPORTS` | Joins transaction if present; runs non-transactionally otherwise | Suitable for some read operations requiring no dedicated transaction |
| `MANDATORY` | Requires an existing transaction, otherwise throws an error | Enforces that callers establish a transaction boundary |
| `NOT_SUPPORTED` | Suspends current transaction and runs outside any transaction | Used for work that should not execute inside a transaction |
| `NEVER` | Disallows running when a transaction is active | Used for operations requiring no active transaction |

`NESTED` depends on the transaction manager and savepoint support of the underlying resource; do not interpret it as an independent nested JPA persistence context. With JPA, verify specific support from your transaction manager and database before relying on nested transactions.

For example, if a subflow calls a service with `REQUIRES_NEW`, the active transaction is suspended and the service runs in its own transaction. That operation can commit even if the outer transaction rolls back. This behavior has business consequences and must be chosen deliberately—not merely to "propagate" a persistence context.

## 6. What state is an entity in when passed to a subflow?

Suppose the parent flow loads `Order` in transaction A, puts the entity into `flowScope.order`, and transitions to a subflow on a subsequent request. Once transaction A ends, `Order` is typically detached. The subflow receives the object reference, but it does not automatically become managed in transaction B.

Common consequences:

- Modifying fields on a detached entity does not automatically write to the database.
- Accessing lazy associations after the persistence context closes can cause `LazyInitializationException`.
- A detached entity may contain stale data relative to the database by the time the subflow runs.
- Calling `merge` can copy detached state into a managed instance, but the passed-in object does not necessarily become managed; you must use the instance returned by `merge`.
- Passing entire entities across states increases the risk of overwriting newer data with a stale copy.

For multi-request flows, prefer passing IDs and commands/DTOs. The subflow calls a service to load the current entity, verify permissions and status, and apply edits inside a short transaction.

## 7. Designing input/output between parent flow and subflow

The subflow contract should express the data needed by the child workflow without leaking persistence infrastructure. For instance, the parent flow passes `orderId`; the child flow returns a compact result such as `OrderSummary`, or simply an `updated` event if the parent needs no extra data.

```xml
<subflow-state id="editShipping" subflow="shipping-edit">
    <input name="orderId" value="flowScope.orderId" />
    <transition on="updated" to="reviewOrder" />
    <transition on="cancelled" to="reviewOrder" />
</subflow-state>
```

In the child flow, declare the input and use a service to load data:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="loadShipping">
    <input name="orderId" type="long" />

    <action-state id="loadShipping">
        <evaluate expression="shippingService.loadForm(orderId)"
                  result="flowScope.shippingForm" />
        <transition to="editShippingDetails" />
    </action-state>

    <!-- view-states and save action declared here -->
</flow>
```

`loadForm` should return a form-specific DTO rather than an entity with unloaded lazy associations. When the user submits, the child flow invokes an update service using `orderId` and the command values. The service reloads the entity inside a transaction and applies the edits.

If the parent flow needs data after the subflow finishes, declare outputs on the child flow's end-states and map them according to Spring Web Flow's contract. Return only IDs, status codes, or small required DTOs. Never return an `EntityManager`, transaction, or managed entity graph expecting the persistence context to stay alive in the parent flow.

## 8. Example service loading and updating data safely

A service can expose two distinct methods: a read method producing a form DTO, and an update method running in a transaction:

```java
@Service
public class ShippingService {
    private final OrderRepository orderRepository;

    public ShippingService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional(readOnly = true)
    public ShippingForm loadForm(Long orderId) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));
        return ShippingForm.from(order);
    }

    @Transactional
    public OrderSummary update(Long orderId, ShippingCommand command) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        order.changeShippingAddress(command.address());
        order.changeDeliveryMethod(command.deliveryMethod());

        return OrderSummary.from(order);
    }
}
```

In `loadForm`, the entity is read solely to construct the DTO. The transaction ends once the method returns; the DTO can live in flow scope for display without relying on lazy loading. In `update`, the service loads a fresh entity inside a write transaction, mutates the managed entity, and returns a result DTO.

Where the example uses a record for the command, a Java version supporting records is required; on older versions, use a standard immutable class. Types `ShippingForm`, `ShippingCommand`, `OrderSummary`, and the repository are illustrative components to define per your application domain.

Do not trust values such as `customerId`, `orderStatus`, `price`, or `ownerId` submitted from a form just because they reside in flow scope. The service must verify the current user has permission to act on that order and re-read sensitive values from the authoritative data source.

## 9. Persistence context and `conversationScope`

Spring Web Flow provides scopes with distinct lifetimes. `flowScope` is tied to a flow session; `conversationScope` can share data between a parent flow and subflows within the same conversation. These scopes are useful for retaining orchestration data, but they are not a JPA persistence context.

For example, you can put `orderId` or a small `ShippingForm` in scope for a subflow to use. However, placing an object in `conversationScope` does not make it a managed entity. Once the transaction finishes, the entity remains detached even while its reference remains in scope.

Never use conversation scope to hold `EntityManager`, Hibernate `Session`, JDBC connections, or transactions. Those objects are unsuitable for multi-request state retention, are not thread-safe, and can leak resources if a flow is abandoned or a session expires.

If you need to retain a business draft across steps, store a DTO/command manageable as application data. Before writing, the service reloads the entity and verifies invariants. If you need to detect concurrent updates by others, use optimistic locking with `@Version` and handle `OptimisticLockException` or the equivalent failure with an appropriate message.

## 10. Extended persistence context and usage limits

JPA defines the concept of an extended persistence context, typically tied to a lifetime longer than a single transaction, such as a stateful component managed by a compatible container mechanism. This is a specialized option—it is not automatically turned on by Spring Web Flow simply because a flow uses subflows or conversation scope.

An extended persistence context can keep entities managed across multiple transactions, but requires explicit lifecycle and synchronization management. In web applications, sharing a long-lived context across requests can cause:

- In-memory data going stale compared to the database.
- Entity graphs growing over time and consuming large amounts of memory.
- Conflicts when the same conversation is accessed concurrently from multiple tabs or requests.
- Difficult handling of rollbacks, retries, and partially committed changes.
- Failure to passivate/replicate sessions if involved objects are not serialization-compatible.

Therefore, avoid stretching a transaction or storing an `EntityManager` in flow scope just to keep entities managed throughout the entire journey. For most multi-step workflows, short request/transaction scopes, DTOs in flow scope, and reloading entities on each operation are far easier to operate.

`OpenEntityManagerInViewFilter` also does not keep a persistence context alive across an entire flow. This filter typically binds an `EntityManager` for a single HTTP request so views can access lazy associations during rendering. It does not extend the context to subsequent requests and does not create a transaction spanning multiple screens. Do not rely on it for business updates or to mask poorly designed data fetching.

## 11. Short transactions and side effects across subflows

Never hold a transaction open while a user navigates multiple screens. A flow can wait for minutes or longer; long transactions hold locks, tie up connections, and increase deadlock or timeout risk. Each service method should perform a short unit of work in its own transaction or join an active transaction within the same synchronous call.

If a journey spans multiple steps with committed side effects—such as reserving inventory, creating a shipment, and charging payment—you cannot use a single persistence context to turn the whole multi-request journey into one ACID transaction. Design a stateful business workflow with retries, compensation, or idempotency as needed. The flow orchestrates steps and holds interaction state; services/domain handle individual business transactions.

Example:

| Flow step | Service operation | Transaction boundary |
|---|---|---|
| Select delivery method | Read available options | Short read transaction |
| Confirm address | Save shipping address | Short write transaction |
| Create shipping request | Write request or outbox event | Short write transaction |
| Payment | Invoke dedicated payment workflow | Separate transaction with idempotency and outcome handling |

When you need consistent database updates and event emission, consider a transactional outbox. The flow should never keep a transaction open waiting on an external system's response.

## 12. Concurrency, stale data, and optimistic locking

When a user opens a form and returns after a delay, the database entity may have been updated by someone else. A DTO in flow scope is a snapshot of data at load time; it is not the source of truth at submit time.

For concurrently updatable entities, use a version field:

```java
@Entity
public class Order {
    @Id
    private Long id;

    @Version
    private long version;

    // Other business properties
}
```

When the service loads the entity inside an update transaction, JPA uses the version to detect whether another transaction wrote earlier. If the version no longer matches, the operation fails with optimistic locking. The flow can receive a meaningful conflict outcome, reload data, and ask the user to re-confirm changes.

Do not overwrite a newer entity by merging an entire form object kept from a previous request. Use a command containing only editable fields, load the current entity, and apply each permitted change explicitly. This limits mass assignment and lowers the risk of overwriting attributes the user is not authorized to change.

## 13. Testing persistence contexts across subflows

Tests must verify transaction boundaries and entity state at each boundary rather than only checking that the flow transitions successfully.

1. **Parent loads data:** service reads entity in a transaction and returns a DTO to the parent flow; verify the DTO holds displayable data.
2. **Subflow receives input:** pass ID via `subflow-state`; verify child flow receives the exact ID and loads data via its own service.
3. **New transaction:** after the parent service's transaction completes, the subflow calls a write service; verify the entity is reloaded and managed inside the new transaction.
4. **`REQUIRED` sharing transaction:** in a synchronous service call with an active outer transaction, a service called with `REQUIRED` joins the existing transaction.
5. **`REQUIRES_NEW`:** verify an independent transaction can commit even if the outer transaction rolls back, when that is the designed behavior.
6. **Detached entity:** if testing holding an entity in scope, verify code never assumes it stays managed after the old transaction ends.
7. **Lazy loading:** verify DTOs are fully populated inside the required transaction and views never depend on out-of-context lazy associations.
8. **Optimistic locking:** update the same entity from two transactions and verify the flow handles the conflict cleanly.
9. **Multiple requests/tabs:** verify two executions do not share a mutable entity or `EntityManager`.
10. **Session timeout:** verify an abandoned flow leaves no open transactions or leaked persistence resources.

You can check managed status using `EntityManager.contains(entity)` inside an appropriate transaction. Use this check only in tests or diagnostics; never design a flow around keeping an entity managed across requests.

## 14. Common design mistakes

- **Assuming subflows automatically inherit the persistence context:** a subflow is a flow-orchestration boundary. Only the transaction manager decides which transaction and persistence context are active.
- **Passing entities instead of IDs/DTOs:** entities may be detached or hold stale data. Reload the entity in the subflow's service.
- **Putting `EntityManager` in flow scope:** it is bound to threads and persistence resources, making it unsuitable for long-lived flow state.
- **Holding a transaction across multiple view-states:** long transactions retain locks and connections while waiting on the user. Use short transactions per business operation.
- **Using `REQUIRES_NEW` to fix detached entity errors:** this propagation creates an independent transaction and does not reattach stale entities to the new persistence context. Reload the entity or merge in a controlled way.
- **Assuming `merge` makes the input object managed:** `merge` returns a managed instance; continue using the returned instance.
- **Relying on OpenEntityManagerInView to span the whole flow:** this mechanism is request-scoped, not spanning across multiple flow requests.
- **Failing to handle stale data:** use optimistic locking, check state, and prompt the user to re-confirm when a conflict arises.
- **Letting the flow dictate persistence rules:** transactions, update permissions, and data invariants belong in the service/domain layer.

## 15. Guiding principles

1. Separate the lifecycles of flow execution, transaction, and persistence context.
2. Treat `subflow-state` inputs/outputs as a data contract; never use them to transfer an `EntityManager` or transaction.
3. Pass IDs, commands, or compact DTOs between parent flow and subflows.
4. Place `@Transactional` on service methods executing a cohesive unit of business work.
5. Use `REQUIRED` when joining an active transaction on the same thread; use other propagation modes only with explicit justification.
6. Load entities inside the transaction where reads/writes occur; never assume an entity in flow scope remains managed.
7. Use DTOs to prevent out-of-transaction lazy loading and optimistic locking to handle concurrent updates.
8. Never hold transactions or `EntityManager` instances in flow scope across multiple HTTP requests.
9. Test transaction boundaries, detached entities, subflow inputs/outputs, retries, and data conflicts.

Spring Web Flow can retain orchestration data so parent flows and subflows continue the journey, while the Spring transaction manager and JPA determine which persistence context manages an entity at any given moment. By passing compact data across subflows and having services load entities inside short transactions, applications avoid false assumptions about managed entities while maintaining consistency when users navigate back or concurrent requests update the same data.
