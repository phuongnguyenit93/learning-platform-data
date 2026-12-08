# Referencing Other Aggregates by Identifier

## Why Do Aggregates Usually Reference Each Other by ID?

In a domain model, objects frequently relate to one another. An order is placed by a customer, each order line refers to a product, an invoice is issued from an order, and a payment is made for a transaction. If all relationships are represented by holding direct object references to one another, the model easily forms a large object graph: loading an order can pull in customer, products, inventory, payments, and many other objects.

Domain-Driven Design (DDD) uses **Aggregates** to define consistency boundaries. Each aggregate has an **Aggregate Root** responsible for protecting invariants inside that boundary. When one aggregate needs to know about another aggregate, the common and well-controlled referencing approach is storing the **identifier of the aggregate root** rather than holding the entire other object.

For example, `Order` stores `CustomerId` to know which customer placed the order and `ProductId` on each order line to know which product was ordered. `Order` does not need to hold the entire `Customer` or `Product` object in memory. When a use case needs customer or product details, the application service can query the corresponding aggregate or read model.

After this lesson, learners will be able to:

- Explain the relationship between aggregate references, aggregate roots, and consistency boundaries.
- Design an aggregate to store identifiers of other aggregates instead of direct object references.
- Distinguish referencing by ID from value snapshots that must be preserved in business history.
- Structure use cases that read multiple aggregates while keeping each aggregate's responsibilities clear.
- Choose synchronous or asynchronous coordination when a workflow involves multiple aggregates.
- Recognize mistakes such as oversized object graphs, cross-aggregate updates, and circular dependencies.

## What Is an Aggregate Reference?

An **aggregate reference** is a relationship from one aggregate to another aggregate. In the domain model, this relationship is usually represented by the stable identifier of the referenced aggregate root.

Suppose there are three aggregates:

- `Customer` has root `Customer` and identifier `CustomerId`.
- `Product` has root `Product` and identifier `ProductId`.
- `Order` has root `Order` and identifier `OrderId`.

`Order` can store `CustomerId` and the `ProductId`s in its order lines. These identifiers indicate who the order relates to and which products were ordered, without granting `Order` authority to change the internal state of `Customer` or `Product`.

```mermaid
classDiagram
    class Order {
      +OrderId id
      +CustomerId customerId
      +List~OrderLine~ lines
    }
    class OrderLine {
      +ProductId productId
      +Quantity quantity
      +Money agreedUnitPrice
    }
    class Customer {
      +CustomerId id
      +CustomerStatus status
    }
    class Product {
      +ProductId id
      +ProductStatus status
    }
    Order "0..*" --> "1" Customer : references by CustomerId
    Order "1" *-- "1..*" OrderLine : contains
    OrderLine "0..*" --> "1" Product : references by ProductId
```

The diagram depicts the relationships conceptually. In source code, `Order` holds the ID types. Querying `Customer` or `Product` is performed through a repository, query service, or read model suited to the use case.

### Why Reference the Aggregate Root?

The Aggregate Root is the entry point into the aggregate. Internal entities inside an aggregate are not meant to be treated as independent objects for other aggregates to read and modify at will. If a workflow needs to affect an aggregate, it should locate the root by identifier and ask the root to perform the appropriate behavior.

For example, an order may hold `OrderLineId` to identify an order line inside the `Order` aggregate itself. An external workflow should not pull out `OrderLine` and edit it directly. It loads `Order` by `OrderId`, then calls a behavior on the root such as `changeLineQuantity(lineId, quantity)`. The root checks order status and related invariants.

For other aggregates, referencing by `CustomerId` or `ProductId` makes it explicit that the referenced object belongs to a separate aggregate's ownership. Do not hold direct references to child entities of another aggregate to bypass its root.

## Benefits of Referencing by Identifier

### Preserving Consistency Boundaries

Each aggregate is responsible for protecting its own invariants. If `Order` held a mutable `Customer` object directly, an action on the order could risk changing customer state without going through `Customer` behavior. When holding only `CustomerId`, `Order` knows which customer it relates to, yet cannot accidentally modify the customer profile.

This boundary clarifies where rules belong. Rules about order status belong to `Order`; rules about account status or customer eligibility belong to `Customer`. A use case can coordinate both aggregates, while each aggregate still protects its own data and behavior.

### Avoiding Loading Oversized Object Graphs

A directly referenced object can in turn reference many other objects. When relationships are nested, loading one aggregate can trigger cascading queries, create lazy-loading loops, or inadvertently load unnecessary data.

Referencing by ID allows loading precisely the data required for the use case. An order list screen may only need `OrderId`, `CustomerId`, recipient name, and total amount; a customer detail page can query the customer profile separately. Each read model can be optimized for read needs without forcing the domain model to carry the entire object graph.

### Reducing Coupling and Avoiding Circular Dependencies

If `Order` holds `Customer`, and `Customer` holds a list of `Order`s, both aggregates depend directly on each other's structure. When either side needs new attributes or behaviors, changes can ripple across modules. In some cases, ORMs also have to manage bidirectional relationships and circular references during serialization.

When `Order` holds only `CustomerId`, the relationship is cleaner and lighter. `Customer` does not need to know how `Order` is structured. When searching for a customer's orders, a query can filter by `CustomerId` instead of loading an entire collection from the `Customer` aggregate.

### Reducing the Risk of Updating Stale Data

An object loaded earlier can become stale once the aggregate owning it changes. If another aggregate holds onto that object for a long time, it may inadvertently use stale state or overwrite newer updates. IDs make fetching current data a deliberate operation.

IDs do not automatically solve every consistency issue. Data just queried can still change immediately afterward. However, referencing by ID helps teams clearly recognize when to re-read, check versions, or accept eventual consistency.

## Distinguishing Referencing by ID from Snapshots

An aggregate may need to hold both the ID of another aggregate and part of its data as a snapshot. These two forms of storage serve different purposes.

- **ID** identifies who the related object is and enables querying current information when needed.
- **Snapshot** preserves values locked in at a point in time to retain the historical meaning of the transaction.

For example, an order line can store `ProductId` to identify the source product while also storing the product name and agreed unit price at placement time. If the catalog name or price changes the next day, old invoices must still display the exact details accepted by the customer.

| Information in OrderLine | Representation | Reason |
|---|---|---|
| Source product | `ProductId` | Identifies the referenced product |
| Display name at placement | Snapshot `ProductName` or description string | Preserves order history |
| Agreed price | Snapshot `Money` | Not altered by current catalog price |
| Current product status | Query `Product` when the use case needs it | Avoids copying mutable status when there is no historical need |

Do not copy every attribute of another aggregate into the current aggregate. Only snapshot values that the business requires preserving at that point in time. If a snapshot is updated whenever the source changes, it is no longer historical evidence; in that case, model a synchronized replica or read model with dedicated update rules.

## Java Example: Order Referencing Customer and Product by ID

### Identifier Types

Use dedicated identifier types instead of passing raw `UUID` or `String` everywhere. Distinct types let the compiler catch mistakes like passing a `CustomerId` where a `ProductId` is expected.

```java
import java.util.Objects;
import java.util.UUID;

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "value");
    }
}

public record ProductId(UUID value) {
    public ProductId {
        Objects.requireNonNull(value, "value");
    }
}

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "value");
    }
}
```

These records are simplified examples. A system may use UUIDs, business codes, or identifiers issued by external systems. What matters is that identifiers are stable, have a well-defined uniqueness scope, and cannot be confused across types.

### OrderLine Holding ProductId and Snapshot

```java
import java.util.Objects;

public record OrderLine(
        ProductId productId,
        String productNameAtOrder,
        Quantity quantity,
        Money agreedUnitPrice
) {
    public OrderLine {
        Objects.requireNonNull(productId, "productId");
        Objects.requireNonNull(productNameAtOrder, "productNameAtOrder");
        Objects.requireNonNull(quantity, "quantity");
        Objects.requireNonNull(agreedUnitPrice, "agreedUnitPrice");
        if (productNameAtOrder.isBlank()) {
            throw new IllegalArgumentException("Product name is required");
        }
    }
}
```

`OrderLine` does not hold `Product` directly. It stores the ID to look up when needed and retains the name and agreed unit price to interpret past orders. `Quantity` and `Money` are value objects with their own rules.

### Order Aggregate Holding CustomerId

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public Order(OrderId id, CustomerId customerId) {
        this.id = Objects.requireNonNull(id, "id");
        this.customerId = Objects.requireNonNull(customerId, "customerId");
    }

    public void addLine(OrderLine line) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be changed");
        }
        lines.add(Objects.requireNonNull(line, "line"));
    }

    public void place() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is not a draft");
        }
        if (lines.isEmpty()) {
            throw new IllegalStateException("Order must contain at least one line");
        }
        status = OrderStatus.PLACED;
    }

    public OrderId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }
}
```

In the example, `Order` has authority to manage the lines inside the aggregate and holds only `CustomerId` for the customer aggregate. The code omits `OrderStatus`, `Quantity`, `Money`, and order creation factories to focus on referencing. A real application also needs to handle state reconstitution from persistence and publishing domain events after the transaction commits successfully.

## Use Cases Involving Multiple Aggregates: Coordinating in the Application Service

Suppose a customer places an order. The workflow needs to verify the customer can place orders, read product details, create order lines with locked-in prices, and save `Order`. This is a use case involving multiple aggregates, yet it does not mean `Order` must load and hold `Customer` or `Product` itself.

The Application Service orchestrates steps at the use-case level:

1. Receive a command containing `CustomerId` and the list of products with quantities.
2. Load `Customer` via `CustomerRepository` to check ordering eligibility under current policy.
3. Load necessary catalog details via repository or query port to determine sellable status, name, and applicable price.
4. Create `Order` with `CustomerId`; create `OrderLine`s using `ProductId` and necessary snapshots.
5. Invoke domain behavior on `Order` to place the order and enforce invariants inside the aggregate.
6. Save `Order` via `OrderRepository`; record domain events or integration events per the appropriate transaction mechanism.

```mermaid
sequenceDiagram
    actor Client as Sales Channel
    participant App as PlaceOrderHandler
    participant CR as CustomerRepository
    participant PR as ProductQuery
    participant OR as OrderRepository
    Client->>App: PlaceOrder(CustomerId, items)
    App->>CR: get(CustomerId)
    CR-->>App: Customer
    App->>App: Check ordering eligibility
    loop Each product
        App->>PR: getSellableProduct(ProductId)
        PR-->>App: Details and applicable price
    end
    App->>App: Create Order with CustomerId and snapshots
    App->>App: order.place()
    App->>OR: save(Order)
    OR-->>App: Saved
    App-->>Client: OrderId
```

The diagram illustrates a simple flow. In practice, checking customer and product details may involve external calls, timeouts, or concurrent data updates. The Application Service orchestrates the use case; it should not become the home for every intrinsic rule of `Order`, `Customer`, or `Product`.

### Putting Rules in the Right Place

- `Customer` protects rules intrinsic to the customer profile, such as account status or required valid details.
- `Product` or catalog protects rules about sellable status, price versions, or product specifications.
- `Order` protects rules about order lifecycle, order lines, totals, and placement conditions.
- Application Service coordinates reading, invoking behaviors, and saving aggregates to fulfill the use case.
- Domain Service can express a domain policy that does not naturally belong to a specific entity, but should not be used to break aggregate boundaries.

If a rule only concerns internal state of `Order`, place it inside `Order`. If you need to know whether a customer is blocked, the use case can query `Customer` before creating the order. Do not pass the entire `Customer` into `Order` just to call `customer.isActive()` from inside the aggregate.

### Be Careful with Check-Then-Write

A scenario can occur: the application service reads that a customer is active, and then another transaction locks the account before the order is saved. The earlier check result is now stale. Using IDs instead of objects does not automatically eliminate this race condition.

Ask what level of guarantee the business requires:

- If checking eligibility at request intake is sufficient, the result at that time can be accepted with an audit trail of the decision.
- If ordering must be blocked the moment an account is locked, an explicit coordination mechanism such as versioning, reservation, concurrency control, or a re-verification workflow is needed.
- If the condition must always hold inside a single atomic transaction, revisit aggregate boundaries and invariant ownership. A rule spanning multiple aggregates is often a sign that policies or coordination workflows need redesign.

Do not assume one big database transaction is always the best solution. It can tightly couple aggregates and create lock contention. Decisions should be grounded in actual consistency requirements.

## Coordinating Multiple Aggregates with Domain Events

A use case can complete a change on one aggregate and then notify other parts via domain events. For instance, when `Order` is placed, it emits an `OrderPlaced` event. Inventory management can consume the event and start reserving stock; payment can create a payment request.

```mermaid
flowchart LR
    Order[Order Aggregate]
    Event[(OrderPlaced)]
    Inventory[Inventory Process]
    Payment[Payment Process]
    Order --> Event
    Event --> Inventory
    Event --> Payment
```

A domain event records what happened in the originating domain. Consumers should not directly modify the `Order` object via an attached reference. If a consumer needs to act on the order, it uses `OrderId` in a separate use case and respects `Order`'s ownership.

When an event crosses system or bounded context boundaries, an integration event with a stable contract is typically needed. Do not send whole aggregate objects or internal Java classes over a message broker. Send the minimal required data, meaningful identifiers, schema version, and published business facts.

### Transactional Outbox and Duplicate Handling

If saving the aggregate succeeds but publishing the event fails, other components may remain unaware that the change occurred. Transactional Outbox closes this gap by writing aggregate state and an outbox record within the same database transaction; a separate process dispatches messages from the outbox afterward.

Consumers should handle messages idempotently because messages can be redelivered. For example, `Inventory` needs to recognize the same `OrderPlaced` via an event ID or business key so it does not reserve stock twice. Retries, dead-letter queues, observability, and reconciliation are needed when processing fails.

If a workflow spans multiple steps such as placing an order, reserving stock, collecting payment, and shipping, a **Process Manager** or **Saga** can track progress and coordinate subsequent actions. When a step fails, the workflow can issue appropriate compensating commands, such as releasing reserved stock or requesting a refund per policy. This is business coordination over time, not a single aggregate containing the entire system.

## Referencing Aggregates Within the Same Bounded Context vs. Across Contexts

### Within the Same Bounded Context

Aggregates in the same bounded context usually use that model's identifier types to reference each other. `Order` can hold `CustomerId`, while `Payment` holds `OrderId` if payment needs to know which order a payment belongs to.

Each aggregate still maintains its own model and rules. A change in `Customer` should not automatically mutate `Order`; a change in `Order` must not arbitrarily write into `Payment`. State synchronization can be achieved through use cases, domain events, or process managers depending on requirements.

### Across Bounded Contexts

Do not assume internal IDs of one bounded context carry global meaning. `CustomerId` in CRM may differ from the customer code used by Accounting. A context may need an integration identifier, partner code, or translation layer to map between models.

When integrating, clarify:

- Which party owns the identifier and has authority to issue it?
- Within what scope is the identifier unique: a context, a tenant, a partner, or the whole system?
- If upstream changes a code or merges profiles, how is downstream notified and how does it handle it?
- How does the contract publish the name, status, and semantics of the identifier?
- Is an Anti-Corruption Layer needed to translate models or codes from an external system?

For example, Order Management can store its own internal `CustomerId`. When receiving data from CRM, an ACL translates `CrmCustomerNumber` into the corresponding `CustomerId` according to integration rules. Order Management should not depend on CRM's entire object model just to identify a customer.

## When Should the Referenced Aggregate Be Loaded?

Referencing by ID does not mean never loading another aggregate. It means loading must be intentional and orchestrated at the right layer.

| Need | Typically Appropriate Approach |
|---|---|
| Display customer name on order screen | Query service or read model querying by `CustomerId` |
| Verify customer eligibility to place order | Application Service loads `Customer` or calls appropriate policy/query |
| Change shipping address of an order | Load `Order` and call root behavior; address belongs to the order |
| Lock customer account | Load `Customer` and call `Customer` behavior |
| Find all orders of a customer | Repository/query filtering by `CustomerId`, rather than loading an order collection into `Customer` |
| Reserve stock when order is placed | Publish event or coordinate process manager to Inventory |

Repositories in DDD typically focus on loading and saving aggregate roots by identifier. Queries serving screens or reports can use a query service/read model to avoid forcing domain repositories to serve every read shape.

## Common Mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Aggregate holds another aggregate's object directly | Loads huge graphs and creates tight coupling | Hold the aggregate root's identifier |
| Accessing child entities of another aggregate | Bypasses the root and breaks invariants | Load the root and call behavior on the root |
| One aggregate mutates another aggregate's state | Unclear ownership and responsibility | Use application services or events to coordinate |
| Copying all data from another aggregate | Duplicated data that quickly goes stale | Store only IDs and historically meaningful snapshots |
| Treating internal IDs as global keys | Contexts become coupled to each other's identifiers | Define ID scope and map via contracts/ACL |
| Using repositories to load every object graph | Heavy queries that are hard to optimize | Use query services/read models for read needs |
| Assuming checking another aggregate then saving is atomic | Race conditions can base decisions on stale data | Define consistency level and coordination mechanism |
| Publishing events directly before transaction commit | Consumers may observe events for uncommitted changes | Use outbox or reliable post-commit event publishing |
| Ignoring duplicate messages | Actions like stock reservation or charging may run multiple times | Design idempotent consumers with reconciliation |

## Checklist for Designing Aggregate References

Before finalizing the model, verify:

- [ ] The referenced aggregate has a clear Aggregate Root and identifier.
- [ ] The referencing side stores strongly typed IDs, avoiding confusion across identifier kinds.
- [ ] No child entity of another aggregate is accessed or modified through object references.
- [ ] Each aggregate protects the invariants and state under its own ownership.
- [ ] Snapshots retain only values needed to preserve historical meaning.
- [ ] Use cases spanning multiple aggregates are orchestrated in the application layer or an appropriate process.
- [ ] Behavior when referenced data does not exist or has changed is defined.
- [ ] Consistency requirements, concurrency, and race-condition handling are defined.
- [ ] Domain events/integration events publish only necessary data with a clear contract.
- [ ] Consumers have idempotency, retry, and reconciliation mechanisms.
- [ ] Identifiers across bounded contexts have clear scope and mapping rules.

## Conclusion

Referencing other aggregates by identifier allows each aggregate to retain ownership and protect its own invariants. IDs express relationships without dragging along the entire object graph or permitting mutations across boundaries. When a use case needs data from another aggregate, application services, query services, or event mechanisms coordinate retrieval and updates according to business needs. Combining ID references with intentional snapshots, integration contracts, and appropriate consistency strategies makes models easier to understand, less coupled, and easier to evolve over time.
