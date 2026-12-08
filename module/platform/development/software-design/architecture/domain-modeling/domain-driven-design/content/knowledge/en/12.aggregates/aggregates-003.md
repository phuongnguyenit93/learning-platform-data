# Identifying Invariants That Must Be Protected Within the Same Transaction

In Domain-Driven Design (DDD), an **Aggregate** is a consistency boundary of the domain model. It groups an Aggregate Root together with related objects to protect business conditions that must always hold true when a change is recorded. External objects request changes only through the Aggregate Root; the root checks rules and coordinates updates before the new state is saved.

A crucial decision when designing an Aggregate is identifying which **invariants** must be protected within the same transaction. If a rule requires multiple pieces of data to change atomically, those data items may need to reside inside the same Aggregate boundary. If a rule can be coordinated across multiple steps and tolerates temporary intermediate states, it may fit a cross-Aggregate workflow or policy rather than expanding a large Aggregate.

For example, in inventory management, the reserved quantity must never exceed the fulfillable quantity. Two concurrent reservation requests must not read the same stale stock level and both confirm, driving available stock negative. This rule must be protected where inventory is owned using an operation with concurrency control. Meanwhile, delivering an order successfully and issuing an invoice may involve multiple contexts and require a coordinated workflow.

This lesson explains how to identify invariants, distinguish them from ordinary validation, determine consistency boundaries, implement transactions, and handle rules spanning multiple Aggregates.

## 1. What Is an Invariant?

An **invariant** is a business condition that must always hold true for the model within the scope it protects. Once an action is accepted and the transaction completes, the invariant must continue to be satisfied.

Examples:

- Reserved stock quantity must not exceed fulfillable stock quantity.
- A confirmed order must have at least one order line.
- The order total must be calculated from the order lines according to the applied pricing and tax policies.
- An allocation must not exceed the granted limit.
- A closed contract period must not accept new transactions belonging to that period, except via an authorized adjustment workflow.
- A released reservation cannot be released again as a new action.

An invariant is not merely a data-validity check. It reflects a truth that the business requires to be upheld. If violated, the model can make wrong decisions, lose money, oversell stock, break commitments, or corrupt transaction history.

### 1.1. When Are Invariants Checked?

Inside the domain model, an object may pass through intermediate internal steps while executing a behavior. What must be guaranteed is that the published and committed state is valid. For instance, a method may compute temporary values, but it must never allow a transaction to complete with `reservedQuantity` greater than `onHandQuantity`.

Invariants are typically checked:

- When creating an Aggregate or reconstituting data into the domain model.
- Before or during behavior that modifies relevant state.
- When committing the transaction and saving the Aggregate.
- When handling update contention to prevent states that are individually valid yet wrong concurrently.

Checking in constructors or methods is necessary, but insufficient if multiple concurrent transactions can overwrite each other's results. Consistency also depends on transaction and concurrency control mechanisms at the persistence layer.

## 2. Distinguishing Invariants from Validation and Business Rules

These concepts are related but not synonymous.

| Concept | Meaning | Example |
|---|---|---|
| Input validation | Checks whether input data is properly formatted and meets basic conditions | SKU code is non-empty, quantity is positive |
| Business rule | Business rule governing an action or outcome | Gold-tier customers receive a discount policy |
| Invariant | Condition that must be upheld within a consistency boundary | Total reserved quantity does not exceed fulfillable stock |
| Authorization | Checks whether the actor has permission to perform the action | Only authorized staff can adjust inventory |
| Process policy | Orchestrates actions when an event occurs | When payment is recorded, request order confirmation if the order is still valid |

A business rule can form an invariant if it must always hold true within a transaction boundary. But not every rule is an invariant. For example, "send an email after an order is confirmed" is a policy or post-processing action, not a structural condition that must always hold inside the Order Aggregate.

Similarly, checking that quantity is greater than 0 is validation or a Value Object rule. The rule "total reserved quantity does not exceed fulfillable quantity" is an invariant of the inventory model because it depends on multiple values and must be protected against competing requests.

## 3. Why Do Invariants Determine Aggregate Boundaries?

An Aggregate should not be formed merely by grouping related objects or objects sharing a domain name. Boundaries should derive from the rules that must be protected consistently.

Ask:

- Which data must be read and changed together for a decision to be valid?
- If only part of the data is updated, what rule could the intermediate state violate?
- Who holds the authority to decide on that change?
- Must all changes be guaranteed to commit or roll back together?
- Can the rule be enforced via a reservation, confirmation, or compensation step?
- Can a temporary state be tolerated while other Aggregates are being updated?

If multiple objects must change atomically together to protect an invariant, they are candidates to sit inside the same Aggregate. If they have separate lifecycles and ownership, referencing via ID and coordinating with events may be more suitable.

### 3.1. A Consistency Boundary Is Not the Boundary of an Entire Process

An ordering process may include creating the order, reserving stock, collecting payment, packing, shipping, and issuing an invoice. That does not mean all of this data belongs in one Aggregate. Each part can have its own invariants:

- Order Aggregate protects order lines, status, and totals under the order's policy.
- Inventory Aggregate protects available quantity and reservations.
- Payment Aggregate protects transactions and payment recording states.
- Shipment Aggregate protects parcels and handover progress.

The overall workflow coordinates Aggregates through commands, events, and processing steps. A failed step can lead to retries, reconciliation, or compensating actions.

## 4. How to Discover Invariants from the Business

Do not start with the question "Which fields does this Aggregate have?" Start from business decisions that carry consequences if wrong.

### 4.1. Find Decisions That Need Protection

Ask business experts:

- What must absolutely never happen?
- When must an action be rejected?
- Can two concurrent requests produce an incorrect outcome?
- Which values must always match?
- When one value changes, which values must necessarily change with it?
- If a rule is violated, what is the impact on customers, finances, or operations?
- Who has authority to grant exceptions, and must exceptions be recorded?

Ask participants to recount a real incident: oversold orders, expenditures exceeding limits, two people approving at once, or a transaction recorded twice. Concrete incidents usually reveal invariants much more clearly than a list of attributes.

### 4.2. Identify Preconditions and Postconditions of Actions

For each command, record:

- **Precondition:** conditions required before the action can be accepted.
- **Action:** the decision or transformation performed.
- **Postcondition:** the outcome that must hold true after the action completes.
- **Related invariant:** the condition that must remain true after every valid action.

Example command `ReserveStock`:

| Component | Illustrative Content |
|---|---|
| Precondition | Requested quantity is positive; SKU and location are valid; reservation has not already been processed with the same request ID |
| Action | Create reservation and increase reserved quantity |
| Postcondition | Reservation is recorded; reserved quantity is updated |
| Invariant | Reserved quantity does not exceed fulfillable stock |
| Rejection outcome | Insufficient stock, incompatible duplicate request, or disallowed state |

A command's precondition is not automatically an invariant. For example, "the caller has permission" can be checked at the application/security boundary; whereas reserved quantity not exceeding fulfillable capacity must be protected in the inventory model and persistence transaction.

### 4.3. Check Boundary Values and Concurrency Cases

For every quantitative or time-based rule, check:

- Values below the limit.
- Values equal to the limit.
- Values above the limit.
- Two requests reading state before updating.
- A request retried after a timeout.
- Data or events arriving late.
- One part of an operation succeeding while the rest fails.

For example, if available stock is 5, two concurrent requests to reserve 4 units cannot both succeed. Checking each request individually against a stale snapshot can produce the wrong result; protection at commit time is required.

## 5. Identifying the Aggregate Root and Internal Objects

Only after identifying invariants should the team decide which objects belong in the Aggregate.

### 5.1. The Aggregate Root Is the Single Entry Point

The Aggregate Root is an Entity with identity responsible for protecting the Aggregate's invariants. External objects request changes through the root instead of directly mutating child entities or internal collections.

For example, an `Order` may contain:

- `OrderLine` as a child entity or component with identity within the order's scope.
- `Money`, `ProductReference`, `Quantity` as Value Objects.
- Order status and confirmation/cancellation rules.

If a line changes quantity, the root can check order status, valid quantity, and update totals or related details. Consumers do not mutate the `lines` collection directly from outside.

### 5.2. Reference Other Aggregates by Identity

Typically, one Aggregate should reference another Aggregate by ID rather than holding the entire object graph. For example, Order stores `CustomerId` and `WarehouseId`; it does not need to embed the entire Customer Aggregate or Warehouse Aggregate inside Order.

This helps:

- Avoid accidentally updating multiple Aggregates in one transaction.
- Keep state ownership clear.
- Reduce object graph loading and model coupling.
- Allow each Aggregate to have its own lifecycle and concurrency mechanism.

When information from another Aggregate is needed, an application service can query or invoke an appropriate contract and pass the required data into the behavior. Clarify which data is a snapshot, reference data, or an authoritative decision.

### 5.3. Do Not Put Every Related Object Into One Aggregate

An order may relate to customer, product, inventory, payment, shipping, and invoicing. Embedding all of them into one Aggregate could require loading and locking large amounts of data for every minor change, while creating long transactions and high contention.

Keep only objects required to protect the root's invariants. A business relationship does not equate to ownership within an Aggregate.

## 6. Example: Protecting Inventory Invariants

Suppose the Inventory Context manages stock quantities at each location. The business rule is that no more stock may be reserved than can be fulfilled.

### 6.1. Defining the Invariant

Let:

- (H): current on-hand quantity counted for allocation purposes.
- (R): total quantity currently reserved and not yet released/shipped.
- (A): available quantity.

We have:

\[
A = H - R
\]

Invariant:

\[
H \geq 0,\quad R \geq 0,\quad R \leq H
\]

Therefore (A \geq 0). If the business includes damaged stock, blocked stock, safety stock, or uninspected stock, the formula must be extended to accurately reflect that context's definition of `available`. Do not use an oversimplified formula if different stock categories carry different meanings.

### 6.2. Choosing the Aggregate Boundary

One option is a `StockItem` Aggregate for a SKU at a location. The root manages quantities and active reservations needed to protect the invariant. The Aggregate identifier key can be the pair `(SKU, LocationId)`.

Operations such as reserving stock, releasing reservations, and recording stock issues go through the root. An order only holds `ReservationId` or an appropriate reference; it does not modify stock quantities directly.

If the number of reservations is very large, it is not necessary to load the entire history into the Aggregate. You can keep the active total and model reservation records separately, provided every operation changing the total goes through a consistent mechanism with shared ownership and concurrency control. The logical boundary must be protected even if physical data is stored across multiple tables.

### 6.3. Domain Behavior

```java
public final class StockItem {
    private final Sku sku;
    private final LocationId locationId;
    private int onHand;
    private int reserved;

    public StockItem(Sku sku, LocationId locationId, int onHand, int reserved) {
        if (onHand < 0 || reserved < 0 || reserved > onHand) {
            throw new IllegalArgumentException("Invalid stock state");
        }
        this.sku = sku;
        this.locationId = locationId;
        this.onHand = onHand;
        this.reserved = reserved;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        int available = onHand - reserved;
        if (quantity > available) {
            throw new InsufficientStockException(sku, locationId);
        }
        reserved += quantity;
    }

    public void release(int quantity) {
        if (quantity <= 0 || quantity > reserved) {
            throw new IllegalArgumentException("Invalid release quantity");
        }
        reserved -= quantity;
    }

    public int available() {
        return onHand - reserved;
    }
}
```

This example is condensed to illustrate behavior and invariants. In a real system, reservation identity, status, idempotency, shipment deduction, stock adjustments, and concurrency control would be needed. If `release` needs to target a specific reservation, it should accept `ReservationId` and check the reservation's status rather than simply decrementing an arbitrary number.

### 6.4. Executing Within a Transaction

The application service loads the Aggregate, invokes behavior, and saves changes in a transaction:

```java
@Transactional
public ReservationResult reserve(ReserveStockCommand command) {
    StockItem stock = stockRepository.getForUpdate(
            command.sku(), command.locationId());

    stock.reserve(command.quantity());

    Reservation reservation = Reservation.create(
            command.reservationId(),
            command.orderId(),
            command.quantity());

    reservationRepository.save(reservation);
    stockRepository.save(stock);

    return ReservationResult.accepted(reservation.id());
}
```

This snippet is valid only if `StockItem` and the reservation are persisted within the same controlled transaction boundary, or another design atomically protects the total quantity. If reservations reside in an independent data store and saving in two places cannot be atomic, the model must be adjusted or an appropriate consistency mechanism must be used. Do not assume that merely adding a `@Transactional` annotation guarantees all resources commit together.

## 7. Protecting Invariants Under Concurrent Requests

An Aggregate with accurate validation methods can still be violated if two transactions read the same stale state and both write new results.

Suppose available stock is 5:

1. Transaction A reads `available = 5` and requests to reserve 4.
2. Transaction B also reads `available = 5` and requests to reserve 4.
3. Both pass the in-memory check.
4. If both write without concurrency control, the total reserved could become 8.

This is a race condition. Invariants must be protected at commit time, not only during method execution.

### 7.1. Pessimistic Locking

Pessimistic locking locks the record or resource to be updated so competing transactions must wait. For example, `SELECT ... FOR UPDATE` can lock the corresponding stock row within a transaction.

This fits when contention is high and lock duration can be controlled. Watch out for deadlocks, timeouts, lock acquisition order, and avoid holding transactions open too long.

### 7.2. Optimistic Locking

Optimistic locking uses a version number or state-comparison mechanism when writing. If another transaction has updated first, the current write fails and can be retried after loading the new state.

Example with JPA:

```java
@Entity
public class StockItemRecord {
    @Id
    private String id;

    @Version
    private long version;

    private int onHand;
    private int reserved;
}
```

`@Version` helps detect update conflicts on the same record. The application must handle optimistic lock exceptions properly: reload, re-evaluate conditions, and perform bounded retries or return a conflict outcome. Never blindly repeat a command that causes external side effects.

### 7.3. Database Constraints

Database constraints such as `CHECK (reserved >= 0 AND reserved <= on_hand)` can serve as an extra layer of protection. They are useful for preventing invalid data even when writes bypass the application. However, constraints do not replace domain behavior because they do not clearly express business semantics, error messages, or handling workflows.

For rules that must inspect multiple records, proper transaction isolation, locking, or data modeling is required. A row-level `CHECK` does not automatically protect an aggregate sum across multiple rows unless the database supports such conditions in the required manner.

## 8. Distinguishing Internal Invariants from Cross-Aggregate Rules

Some rules involve multiple Aggregates yet do not necessarily need to be protected by a single transaction.

Examples:

- A customer's total outstanding balance must not exceed their credit limit.
- An order is only shipped after payment is recorded and stock is ready.
- A promotional campaign has a total budget across multiple orders.
- A customer may have only one active request for a given service type.

First determine whether the rule requires **immediate consistency** or can rely on **eventual consistency** after a coordinated workflow.

### 8.1. When the Rule Must Be Protected Immediately

If two concurrent operations could exceed a limit or cause unacceptable damage, there must be an atomic decision point. Options include:

- Placing an Aggregate that owns the limit and the committed amount.
- Creating a reservation/authorization mechanism to hold part of the limit in advance.
- Using transactions or locking on the authoritative resource.
- Redesigning the model so the rule requiring consistency sits inside a clear boundary.

For example, rather than each Order reading the Customer's credit limit and adding its own amount, a Credit Account Aggregate can execute `reserveCredit(amount)` and protect the committed total. Each order holds a `CreditReservationId`; when an order is cancelled, the reservation is released via a separate behavior.

### 8.2. When Eventual Consistency Is Acceptable

If the workflow allows a waiting window and has a way to handle downstream failures, events and a process manager/saga can coordinate. For example, after an order is confirmed, the system sends a shipment creation request; when the shipment is created, an event notifies Sales. While waiting, the order can be in an `AwaitingFulfillment` state.

Do not assume events automatically enforce cross-Aggregate invariants. Events can be delayed, duplicated, or fail during consumption. The workflow needs idempotency, retries, state tracking, timeouts, and compensating actions.

### 8.3. Do Not Use a Giant Aggregate to Avoid Coordination

Putting Customer, Order, Payment, Inventory, and Shipment into the same Aggregate creates large transactions, wide locks, and blurry ownership. It also forces parts with different rates of change to change together.

If the business genuinely requires an invariant spanning multiple datasets to be protected immediately, revisit the model and persistence mechanism deliberately. But do not bloat an Aggregate just to avoid designing a coordination workflow.

## 9. Classifying Rules Before Deciding Boundaries

A classification table helps teams avoid dumping every business rule into an Aggregate:

| Rule Type | Typically Appropriate Scope | Suggested Protection |
|---|---|---|
| Single valid value | Value Object | Constructor/factory and immutable operations |
| Relationships among an entity's attributes | Entity or Aggregate | Behavior and invariants in the model |
| Multiple entities needing atomic change | One Aggregate | Aggregate Root and transaction |
| Rule spanning Aggregates with reservations | Aggregate owning the reserved resource | Reservation/authorization and coordination workflow |
| Multi-step workflow across contexts | Application/process manager/saga | Events, commands, retries, and compensation |
| Access permissions | Security/application boundary | Authorization policies and permission checks |
| Final data boundaries | Database | Constraints, unique indexes, and transaction isolation |

This is a decision guide, not a rigid law. Consider business meaning, frequency of change, synchronization requirements, and recoverability in each case.

## 10. Writing Behaviors So Invariants Stay Protected

The Aggregate Root should provide behaviors expressed in the business language. Instead of exposing setters for every field, provide command methods with clear preconditions and outcomes.

Examples:

```java
order.addLine(productId, quantity, unitPrice);
order.confirm(paymentReference);
order.cancel(cancellationReason);
```

These methods can check:

- Does the current state permit the action?
- Are the new values valid?
- Do the related objects satisfy invariants?
- Do multiple components inside the Aggregate need to update together?
- Should a domain event be recorded after the change succeeds?

Do not write APIs like `setStatus("CONFIRMED")` when confirmation requires multiple business checks. A `confirm()` method expresses intent and keeps rules in the right place.

### 10.1. Invariants Must Be Protected at Every Entry Point

An Aggregate may be created from commands, data imports, background jobs, event consumers, or reconstituted from a database. Do not check invariants solely in a REST controller. Other entry points can bypass controllers.

Place rules in the domain model and ensure reconstituted data is also valid. If invalid legacy data must be handled, create a dedicated migration/repair process rather than silently bypassing invariants on every load.

## 11. Transactions and Aggregate Boundaries

A database transaction is typically the technical mechanism used to persist changes to the Aggregate Root and its internal objects atomically. However, the Aggregate boundary is a domain modeling decision; the transaction is how part of that decision is implemented.

### 11.1. One Command, One Primary Aggregate

A common practical rule is that each command modifies one primary Aggregate. The application service loads the root, invokes behavior, and saves it. Other Aggregates are referenced by ID or coordinated through workflows.

This does not mean a transaction may never update multiple Aggregates. Some systems may need that, but if it happens frequently, check whether the Aggregate boundaries accurately reflect the invariants.

### 11.2. Domain Events and Transactional Outbox

When an Aggregate changes, it can record domain events. To publish events to a broker without losing consistency between the database and the message broker, a transactional outbox can be used: save Aggregate changes and outbox records in the same transaction; a separate process sends messages and marks them processed.

An outbox avoids scenarios where the database commits successfully but event sending fails, or where an event is sent and the database rolls back. Consumers still need idempotency because messages may be redelivered.

### 11.3. Do Not Hold Transactions Too Long

Do not open a database transaction and then invoke a slow network service while holding locks. Consider splitting steps: record an intent or reservation, commit, call the external system, and process the outcome in a subsequent step. The exact flow depends on the invariants and consistency level the business requires.

## 12. Example: Order Aggregate Protecting Order Invariants

Suppose the Order Aggregate has the following rules:

- Only orders in Draft status may add or remove order lines.
- An order must have at least one line to be confirmed.
- Each line's quantity must be greater than 0.
- The total amount is calculated from the lines according to applied pricing policies.
- A delivered order cannot be cancelled like an unprocessed order.

One possible structure:

```text
Order (Aggregate Root)
├── OrderId
├── OrderStatus
├── OrderLine (child entity)
│   ├── ProductReference (Value Object)
│   ├── Quantity (Value Object)
│   └── UnitPrice (Money Value Object)
├── ShippingAddress (Value Object)
└── Total (Money Value Object)
```

Example behavior:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public void addLine(OrderLine line) {
        ensureDraft();
        Objects.requireNonNull(line, "line");
        lines.add(line);
    }

    public void confirm() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("An order needs at least one line");
        }
        status = OrderStatus.CONFIRMED;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is not editable");
        }
    }
}
```

This is a condensed example, omitting constructors, total calculation, event collection, and persistence. In a real system, `OrderLine` should protect its own rules; the Order Root protects order-wide rules. If the total requires a price snapshot, explicitly store the price applied at order placement rather than reading the current price from Product Context on every recalculation.

## 13. Handling Errors and Unknown Outcomes

When a command is rejected because of an invariant, the system should return a clear enough result for the caller to know what to do next. For example, `InsufficientStock` could lead to suggesting a reduced quantity or choosing another location.

Distinguish between:

- **Business rejection:** request violates rules; do not retry indefinitely.
- **Concurrency conflict:** state was changed by another transaction; can reload and re-evaluate.
- **Transient infrastructure failure:** timeout or connection error; retry according to an appropriate policy.
- **Unknown outcome:** caller does not know whether the action committed; query by request ID or reconcile.

Do not collapse every error into one generic exception and retry. A stock reservation request rejected due to out-of-stock cannot be resolved by repeated retries unless inventory changes.

## 14. Common Mistakes When Identifying Invariants

| Mistake | Consequence | How to Improve |
|---|---|---|
| Treating every business rule as an Aggregate invariant | Aggregates bloat and transactions cross contexts | Distinguish internal invariants from cross-Aggregate policies/workflows |
| Grouping objects by data relationships | Boundaries fail to reflect consistency requirements | Start from rules that must be protected together |
| Putting all related entities into one Aggregate | Large object graphs, broad locks, high contention | Reference other Aggregates by ID |
| Checking rules only in controllers | Background jobs or consumers can bypass rules | Protect invariants in the domain model and storage layer |
| Assuming method checks are enough | Race conditions can still cause errors at commit | Use appropriate locking, versioning, or transaction isolation |
| Exposing public setters | State can mutate outside business behaviors | Provide command methods on the Aggregate Root |
| Using events while assuming atomic cross-context transactions | Leads to inconsistent windows and potential failures | Design state machines, retries, idempotency, and compensation |
| Relying entirely on database constraints | Loses business semantics and domain messaging | Combine the domain model with constraints as an added safety layer |
| Retrying every error | Repeats actions or creates unnecessary load | Classify business rejections, conflicts, and infrastructure errors |
| Skipping validation when loading data | Old Aggregates may violate invariants | Validate data and establish migration/repair processes |

## 15. Checklist for Identifying Invariants and Transaction Boundaries

Before finalizing an Aggregate design, verify:

- [ ] Invariants are written as concrete, testable conditions.
- [ ] Valid, invalid, and boundary-value examples exist.
- [ ] Actions capable of affecting invariants have been identified.
- [ ] The Aggregate Root responsible for protecting the rules is identified.
- [ ] Objects needing atomic changes sit within the same sensible boundary.
- [ ] Other Aggregates are referenced by ID or clear contracts.
- [ ] Invariants are distinguished from validation, authorization, and process policies.
- [ ] Rules requiring immediate consistency vs. eventual consistency are identified.
- [ ] Appropriate transaction and concurrency control mechanisms are in place.
- [ ] Idempotency, retries, timeouts, and unknown outcomes are handled where needed.
- [ ] Domain events are recorded after business actions succeed.
- [ ] Domain, persistence, and concurrent-update test cases exist.
- [ ] A strategy exists for handling legacy data that violates invariants.

## 16. Connecting to Other DDD Concepts

Invariants are the primary clue for identifying Aggregates and Aggregate Roots. Entities provide identity and lifecycle; Value Objects represent immutable values; Aggregate Roots protect rules that must hold within the same consistency boundary. Repositories load and save Aggregates as a unit, while Domain Events announce meaningful business changes after they are recorded.

At the application level, Application Services orchestrate commands, transactions, and repositories. When rules span multiple Aggregates or bounded contexts, Context Maps and integration patterns clarify relationships, ownership, and coordination. A process manager or saga can manage multi-step workflows, provided states, retries, and compensating actions are designed explicitly.

A good Aggregate is not the one containing the most data. It is a small, clear boundary sufficient to protect the invariants that must remain consistent when a business action completes. Identifying the right invariants before selecting object structures allows a model both to protect the business and to avoid large transactions and unnecessary coupling.
