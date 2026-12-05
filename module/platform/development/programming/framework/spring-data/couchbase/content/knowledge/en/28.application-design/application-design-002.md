# Defining Aggregate Boundaries, Transactions, and Update Ownership

## 1. The Problem: How Many Documents Does One Business Operation Touch?

Suppose a sales system has these use cases:

- Create an order with multiple line items and calculate the total price.
- Transition order status from `NEW` to `PAID`, then `SHIPPED`.
- Deduct inventory when an order is confirmed.
- Send requests for payment capture, refunds, or customer notifications.
- Search orders by tenant, customer, and status.

Putting all data into a single Couchbase document enables atomic updates, but makes the document too large, introduces too many concurrent writers, and causes CAS contention. Splitting every line item into a separate document forces every operation to update multiple documents just to protect rules that naturally belong to a single order. Both extremes make the system hard to operate.

In the **Application Design** chapter of **SPRING_DATA_COUCHBASE**, we use **Domain-Driven Design (DDD) aggregate** thinking to decide which data must be updated together, **transaction boundaries** to define atomicity limits, and **write ownership** to determine who is authorized to change official state.

The Spring Data Couchbase module builds the access layer via document mapping, repositories, `CouchbaseTemplate`, and SQL++; this lesson places those tools in the context of bucket/scope/collection, indexes, TTL, CAS, transactions, and reactive APIs. The goal is not to use every feature in a single request, but to choose **the consistency strength that matches the business invariant**.

After this lesson, you will be able to:

1. Distinguish aggregates, JSON documents, collections, services, and transactions.
2. Identify which invariants require fields inside one aggregate and which require coordinating across multiple aggregates.
3. Design an owner-controlled write path using `@Version`/CAS to prevent lost updates.
4. Know when a single-document update suffices, when multi-document transactions are needed, and when to use saga/outbox.
5. Handle retries, timeouts, commit ambiguity, and idempotency without duplicating side effects.
6. Design tests verifying atomicity, tenant permissions, concurrency conflicts, and event ordering.

> **Example scope:** Java 17+, a Spring Data Couchbase line compatible with your Spring Boot version, and Couchbase Java SDK 3.x. Each code block focuses on a single design aspect; they are not a standalone buildable project. For transactions, consult documentation for your **exact** server/SDK/Spring Data versions before production deployment.

## 2. Three Concepts to Keep Separate

| Concept | Design question | Example |
| --- | --- | --- |
| **Aggregate** | Which consistency rules must hold immediately after **a single business command**? | `Order` and `OrderLine`: total equals the sum of line items |
| **Transaction** | Which storage operations must **commit together or roll back together**? | Decreasing inventory and creating a reservation across two documents |
| **Write owner** | Which component has authority to validate and modify official state? | `OrderService` owns order workflow; `InventoryService` owns stock quantities |

Do not equate these concepts:

- **One aggregate does not necessarily mean one collection.** A collection can hold many aggregate instances, and an application can have multiple aggregate types across different collections.
- **One aggregate does not always equal one document** in every system. However, with Couchbase, **storing one aggregate in one document** is an effective starting point because single-document writes are already atomic.
- **A transaction can span multiple aggregates** when cross-aggregate invariants truly demand it. Yet frequently needing multi-document transactions is often a signal to re-evaluate boundaries or business workflows.
- **Write owner is not a mutex or a single process.** Multiple instances of the same service can handle update commands, provided all enforce business rules and concurrency control (e.g., CAS).

### 2.1. Distinguishing Three Types of Consistency

1. **Intra-aggregate consistency:** the total cannot diverge from line items after a `changeQuantity` command succeeds; status `SHIPPED` cannot illegally revert to `NEW`.
2. **Inter-aggregate consistency:** available stock must not go negative when competing orders buy the same SKU; a payment receipt must link to a recognized order.
3. **Read consistency and convergence:** after a successful KV write, a SQL++ query using a secondary index may not immediately reflect the change; a search read model may converge more slowly than the source aggregate.

These three have different mechanisms: **aggregate design + atomic updates**, **CAS/transactions/sagas**, and **scan consistency/event projections**.

## 3. Derive Boundaries from Invariants, Not UI Screens

Suppose the domain has `Order`, `OrderLine`, `InventoryItem`, `Payment`, and `Shipment`.

| Invariant | When must it hold? | Suggested aggregate/owner | Usually sensible mechanism |
| --- | --- | --- | --- |
| Total equals sum of `quantity × unitPrice` across order lines | Immediately after line edit command | `Order` | Single document + CAS |
| Cannot add line items after payment | Immediately after edit command | `Order` | Service/domain status check, CAS |
| Disallow `SHIPPED → NEW` | Immediately after status change command | `Order` | State machine inside aggregate |
| Stock never goes negative even when two orders buy the same SKU | At reservation/deduction time | `InventoryItem` or `StockReservation` | CAS, conditional atomic decrement, or transaction |
| External payment gateway capture recorded exactly once in business terms | Across callbacks/retries | `Payment` owner | Idempotency key + event handling |
| Order list screen displays updated status | According to published read SLA | Read model | Index consistency, projection updates |
| Confirmation email sent only when order is accepted | Can occur after commit | Notification worker | Outbox/event + deduplication |

**Boundary-setting method:** for each command, list *preconditions* and *postconditions*; identify which fields must change together; spot fields modified independently by other business flows. Only group into one aggregate the data sharing the same ownership and change lifecycle.

### 3.1. Example: Order as Aggregate Root

```mermaid
flowchart LR
    Buyer["Buyer"]
    Order["Order aggregate root"]
    Line1["OrderLine: SKU-A × 2"]
    Line2["OrderLine: SKU-B × 1"]
    Payment["Payment aggregate"]
    Stock["InventoryItem aggregate"]
    Shipment["Shipment aggregate"]
    Buyer -->|PlaceOrder| Order
    Order --> Line1
    Order --> Line2
    Order -. "reference orderId" .- Payment
    Order -. "reference SKU" .- Stock
    Order -. "reference orderId" .- Shipment
```

To keep `total` consistent with line items, you can **embed `OrderLine` inside `OrderDocument`**. However, `InventoryItem` is the source of truth for store-wide stock quantities; do not embed SKU stock counts in every order, or each order would carry a conflicting copy.

Payment and Shipment have different workflows, retries, lifecycles, and owners. They are usually separate aggregates referencing `orderId`, rather than letting the payment service mutate the entire order document directly.

### 3.2. When to Embed vs. When to Split?

| Signal | Embed in one aggregate document | Split into separate aggregate/document |
| --- | --- | --- |
| Two pieces of data must change in the same command | Often suitable | Requires transaction/coordination if split |
| Child data is always read with the root | Often suitable | Adds extra reads |
| Child data is modified independently very frequently | Causes CAS contention | Often suitable |
| Child array grows unboundedly | Size risk and write overhead | Split/paginate |
| Different owners and lifecycles | Easily blurs responsibilities | Suitable |
| Needs independent access by key | Can use sub-document if still sharing root | Direct KV by separate ID |
| Needs querying across many roots by child fields | Requires array index/SQL++ if embedded | Can design dedicated indexes on child collection |

**Size limits:** do not design an aggregate as an unbounded history array. For events, audit trails, telemetry, payment attempts, or hundreds of thousands of line items, consider splitting into keyed/event documents or separate projections. Even while within server size limits, high-frequency updates can create severe CAS contention.

## 4. From Aggregates to Bucket/Scope/Collection and Document Keys

A data layout might look like:

```text
bucket shop
└── scope sales
    ├── collection orders         → Order aggregate
    ├── collection inventory      → InventoryItem aggregate
    ├── collection payments       → Payment aggregate
    ├── collection reservations   → StockReservation aggregate
    └── collection outbox         → IntegrationEvent (if using a separate outbox)
```

Examples of stable keys:

```text
order::store-01::7b2abf3e-...
inventory::store-01::SKU-42
reservation::store-01::order-7b2abf3e::SKU-42
payment::provider-abc::receipt-9021
outbox::event-2f93c6...
```

Keys must serve **identification and idempotency**; never treat `tenantId` in a key as authorization proof. A client could guess a key or pass someone else's key. The Application Service must compare the trusted tenant from the principal/authorization context against the document's tenant before exposing content or writing data.

### 4.1. Aggregates and Collections Do Not Automatically Imply Transactions

An `Order.changeQuantity(...)` operation on **one document** is stored atomically by Couchbase. Creating an `Order` and decrementing `InventoryItem` touches **two documents**—even if both collections live in the same scope/bucket, they are not automatically atomic.

Conversely, a Couchbase transaction can span multiple documents and supported collections/buckets, but it is more expensive than a single KV operation and imposes server/durability/timeout requirements. Therefore, **define boundaries first, choose transactions second**.

## 5. Design Aggregates That Enforce Rules Instead of Allowing Arbitrary Field Edits

The example below is a pure Java domain model without Couchbase annotations. It forces every state change through invariant-checking methods.

```java
package com.example.shop.domain.order;

import java.math.BigDecimal;
import java.util.List;

public final class Order {
    public enum State { NEW, RESERVED, PAID, SHIPPED, CANCELLED }

    public record Line(String sku, int quantity, BigDecimal unitPrice) {
        public Line {
            if (sku == null || sku.isBlank()
                    || quantity < 1 || unitPrice == null
                    || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
        public BigDecimal subtotal() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    private final String id;
    private final String tenantId;
    private final List<Line> lines;
    private final State state;
    private final BigDecimal total;

    private Order(String id, String tenantId,
                  List<Line> lines, State state) {
        if (id == null || id.isBlank() || tenantId == null
                || tenantId.isBlank() || lines == null || lines.isEmpty()
                || state == null) {
            throw new IllegalArgumentException("Invalid aggregate");
        }
        this.id = id;
        this.tenantId = tenantId;
        this.lines = List.copyOf(lines);
        this.state = state;
        this.total = this.lines.stream()
                .map(Line::subtotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static Order create(String id, String tenantId,
                               List<Line> lines) {
        return new Order(id, tenantId, lines, State.NEW);
    }

    public static Order restore(String id, String tenantId,
                                List<Line> lines, State state) {
        return new Order(id, tenantId, lines, state);
    }

    public Order reserve() {
        if (state != State.NEW) {
            throw new IllegalStateException("Only NEW orders can be reserved");
        }
        return new Order(id, tenantId, lines, State.RESERVED);
    }

    public Order pay() {
        if (state != State.RESERVED) {
            throw new IllegalStateException("Only RESERVED orders can be paid");
        }
        return new Order(id, tenantId, lines, State.PAID);
    }

    public Order ship() {
        if (state != State.PAID) {
            throw new IllegalStateException("Only PAID orders can be shipped");
        }
        return new Order(id, tenantId, lines, State.SHIPPED);
    }

    public Order cancel() {
        if (state == State.SHIPPED || state == State.CANCELLED) {
            throw new IllegalStateException("Cannot cancel");
        }
        return new Order(id, tenantId, lines, State.CANCELLED);
    }

    public String id() { return id; }
    public String tenantId() { return tenantId; }
    public List<Line> lines() { return lines; }
    public State state() { return state; }
    public BigDecimal total() { return total; }
}
```

The `Order` class here:

- Acts as an **aggregate root** owning state and line items, with no public setters to bypass the state machine.
- Uses `List.copyOf` and an immutable `Line` record to prevent callers from mutating aggregate internals externally.
- Recomputes `total` from line items, disallowing arbitrary `total` values from the API.
- Returns a new `Order` instance on every `reserve/pay/ship/cancel` call, making business logic easy to unit test and minimizing shared mutable state.
- **Does not** send emails, call banks, or write to Couchbase inside domain methods.

When a business command involves two aggregates, each domain method still protects only **the invariants of the aggregate it owns**; the application layer coordinates and establishes cross-aggregate consistency guarantees.

### 5.1. Do Not Put Inventory Rules Inside Order

Do not add an `order.reserve(inventoryRepository)` method to the `Order` domain if it deducts stock via I/O. Stock reservation belongs to the Inventory aggregate/owner. The Application Service can call Inventory via a defined protocol, or coordinate operations within a transaction if both aggregates reside in the same Couchbase cluster.

Responsibility diagram:

```mermaid
sequenceDiagram
    participant API as OrderController
    participant App as PlaceOrderService
    participant Order as Order aggregate
    participant Inventory as Inventory owner
    participant Store as Couchbase adapter
    API->>App: placeOrder(command, trustedTenant)
    App->>Order: create(...)
    Order-->>App: Order NEW (invariants)
    App->>Inventory: reserveStock(commandId, items)
    Inventory-->>App: reserved | rejected
    App->>Order: reserve()
    App->>Store: save(Order) with CAS/transaction policy
    Store-->>App: persisted version
    App-->>API: result DTO
```

This is an **intent flow** and does not automatically guarantee atomicity across systems. If Inventory lives in another database/service, a failure window exists between `reserveStock` and `save(Order)`; you must use a saga/compensation or redesign. If both documents are in the same Couchbase cluster, you can use a transaction subject to the prerequisites in later sections.

## 6. Document Mapping and `@Version`: Protecting the Aggregate on Write

The persistence model is the **storage representation**, not an API DTO. A simplified mapping:

```java
package com.example.shop.persistence;

import java.math.BigDecimal;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    private String state;
    private BigDecimal total;
    private List<LineValue> lines;

    @Version
    private Long version;

    public static class LineValue {
        private String sku;
        private int quantity;
        private BigDecimal unitPrice;
        // Default constructor, getters/setters for mapping.
    }

    // Default constructor, getters/setters for mapping.
}
```

**Important:**

- `@Id` is the document key (accessible as `META().id` in SQL++), **not** a guarantee that a `id` JSON field exists.
- `@Field("tenant_id")` maps the Java property name to the JSON key. Hand-written SQL++ queries use `tenant_id`.
- `@Version Long` uses CAS, matching the entity version requirement in Spring Data Couchbase transaction documentation. CAS is **opaque metadata** assigned by Couchbase, not an application-incremented counter.
- `OrderDocument.lines` embeds line items so a single document write can never leave `total` and `lines` from different snapshots.
- `OrderDocument` must be constructed from domain state via a **persistence mapper**; this mapper does not decide state transitions or authorize updates.

With Spring Data, you can start with:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

When `OrderRepository.findById(id)` loads the entity, Spring Data populates `@Version` with the CAS value. If two requests read the same version and both attempt updates, the write carrying the stale CAS must fail with an optimistic locking error (translated to `OptimisticLockingFailureException` depending on the API).

### 6.1. Owning an Aggregate Does Not Forbid Other Components from Reading It

Other services or reporting jobs **are allowed to read** if they have valid RBAC/tenant permissions and legitimate needs; what must be controlled is the **official write path**:

| Component | Appropriate authority |
| --- | --- |
| Order application service | Receives `create/pay/ship/cancel` commands, enforces state machine, writes Order |
| Inventory application service | Reserves/commits/releases stock reservations, writes Inventory |
| Payment integration | Receives callbacks and sends commands/events for the Order owner to process; never edits Order directly |
| Search projection worker | Updates its own read model from events; never overwrites Order state directly |
| Controller | Translates HTTP into commands; never calls `repository.save` directly to "patch status" |
| Admin script/migration | Privileged write path with governance, auditing, CAS checks, and rollback plan |

If there are multiple `OrderService` pods, they still share the same **logical owner** of invariants. CAS and idempotent commands protect concurrency rather than relying on "only one pod running."

## 7. Single-Document Updates: Atomic, Yet Not Immune to Lost Updates

Couchbase KV guarantees atomic single-document writes: there is no half-updated state where `total` is written without `lines` in the same mutation. Sub-document `mutateIn` operations are also atomic **within a single document**.

However, a **read → compute → write** sequence spanning two KV requests can still race:

```text
T0  A reads Order NEW, CAS=c1
T1  B reads Order NEW, CAS=c1
T2  A writes Order PAID with CAS=c1 → succeeds, CAS=c2
T3  B writes Order CANCELLED with CAS=c1 → CAS mismatch
```

Without sending CAS or a version check, B can overwrite the status transition just made by A. That is a **lost update**. A multi-document transaction is unnecessary solely to prevent conflicts on **one document**: use CAS properly and handle conflicts.

### 7.1. Java SDK with `get`/`replace` and CAS

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public void markPaid(Collection orders, String id, String trustedTenantId) {
    GetResult found = orders.get(id);
    JsonObject body = found.contentAsObject();

    if (!trustedTenantId.equals(body.getString("tenant_id"))) {
        throw new OrderNotFoundException();
    }
    if (!"RESERVED".equals(body.getString("state"))) {
        throw new InvalidStateTransitionException();
    }

    body.put("state", "PAID");
    orders.replace(id, body, replaceOptions().cas(found.cas()));
}
```

This is a persistence-layer or application-adapter example, **not a Controller**. `replaceOptions().cas(found.cas())` succeeds only if the document version has not changed since the read. Handle `CasMismatchException` and map it to an appropriate business error.

**Never** synthesize CAS from timestamps, `version + 1`, or take CAS from a client and treat it as access permission. CAS is an **opaque** concurrency token; authorization must still be checked independently.

### 7.2. When a CAS Conflict Occurs, Should You Retry?

| Command | Retryable? | Conditions |
| --- | --- | --- |
| Status change `RESERVED → PAID` | Must re-read and decide | If already `CANCELLED`, never blindly reapply |
| Updating a commutative counter | Bounded retry possible | Re-read current state, recompute, backoff, max attempt cap |
| Adding a line item | Only after re-reading | May affect totals/promotions, so re-evaluate invariants |
| Sending email / charging payment | Never retry inside the CAS loop | Use idempotency and separate side-effect handling |

Do not turn conflicts into an infinite `while(true)` loop, and do not retry blindly on every network error. A timeout after a mutation can leave the outcome **unknown**; commands need stable identifiers so state can be checked before retrying.

### 7.3. Sub-Document Operations Do Not Bypass Aggregate Rules

If you only need to modify one JSON field within the same document, `mutateIn` reduces network payload size:

```java
import java.util.List;
import static com.couchbase.client.java.kv.MutateInSpec.replace;

orders.mutateIn(orderId, List.of(
        replace("delivery_note", "Deliver during business hours")
));
```

Within one `mutateIn` call, the mutation specs apply **atomically** to the document. However, writing a single path **does not automatically verify** whether a `SHIPPED` order is still allowed to update `delivery_note`. If a field is tied to the state machine or a multi-field invariant, you must still validate rules and apply the appropriate CAS/transaction policy. Never let another service "sneak around" via sub-document operations to edit aggregate fields it does not own.

## 8. When Must You Use Multi-Document Transactions?

Distinguish three use cases:

| Use case | Documents updated | Constraint | Suggested mechanism |
| --- | --- | --- | --- |
| Edit line-item quantity and recompute order total | `order::<id>` | `total = Σ(line subtotal)` | Single document + CAS |
| Create an order reservation and deduct SKU stock together | `order::<id>` and `inventory::<sku>` | Either both take effect or neither does | Couchbase distributed transaction if within the same ownership boundary |
| Charge an external payment gateway and update order status | Couchbase + external API | Cannot atomically commit both with a Couchbase transaction | Saga/step orchestration + idempotency + outbox |

**Do not start with `@Transactional` and then look for a reason to use it.** Ask first: is any invariant violated if operation A succeeds while operation B fails? Must that invariant hold **immediately**, or can it converge through a workflow?

### 8.1. Document Atomicity vs. Transactions

Couchbase provides:

- **Single-document KV mutation:** one document is updated atomically. No distributed transaction is needed to update multiple fields in the same document concurrently.
- **Sub-document `mutateIn`:** a set of path mutations within the same document executes atomically.
- **Distributed transaction:** multiple documents/collections commit or roll back as one unit under Couchbase's transaction protocol. This incurs extra operations and metadata overhead, retry behavior, time limits, durability/cluster requirements, and rules for reads inside transactions.

Couchbase transactions provide **read-committed** isolation and prevent lost updates; server documentation also describes **Monotonic Atomic View** for transactional reads. This does **not** mean transactions provide serializable isolation or make every non-transactional KV reader see a global system snapshot at all times. If strict read consistency is critical, test your actual transactional and non-transactional read paths.

### 8.2. Transaction Prerequisites

Before choosing transactions, verify:

1. Your **Couchbase Server** version supports distributed transactions (Spring Data and SDK documentation require server **6.6.1+** for the described integration).
2. Your SDK/Spring Data Couchbase version supports the corresponding transaction APIs and configuration.
3. The cluster has a viable **durability/replica** configuration. For example, a single-node self-managed cluster whose default bucket expects replicas can cause durable KV writes and transactions to fail.
4. Time synchronization across nodes via **NTP** and proper RBAC permissions on target collections.
5. A strategy for **timeouts, retries, commit ambiguity**, latency monitoring, and metadata/cleanup handling.
6. Participating documents are not concurrently modified by uncontrolled **non-transactional** write paths.

Do not add transactions as a "just to be safe" default: write amplification, latency, and contention typically increase. Never hold a transaction open while waiting for user confirmation, slow HTTP calls, or asynchronous callbacks from external systems.

## 9. SDK Example: Deducting Stock and Creating an Order in One Couchbase Transaction

Assume `Order` and `InventoryItem` reside in a **shared bounded context/owning service** and a single Couchbase cluster. Upon receiving a purchase command for a SKU, we must:

- Check inventory `available >= quantity`.
- Decrement `available`.
- Create an order in `RESERVED` state with a document ID stably derived from the command.
- If any step fails, never leave behind a state where "stock was deducted without an order."

### 9.1. Why Prepare Data Outside the Callback?

The SDK transaction may **re-run the lambda** after transient conflict errors. Therefore:

- `commandId`, `orderId`, `now`, request fields, and locked-in prices must remain **stable** across attempts.
- Never call `paymentGateway.charge()`, send emails, publish directly to Kafka, generate fresh random IDs inside the lambda, or write external files inside the callback.
- Every document access participating in the transaction must use **`ctx.get`, `ctx.insert`, `ctx.replace`, `ctx.remove`**, not regular `collection.upsert` calls inside the callback.
- Evaluate conditional logic against the record freshly read **inside the transaction**, not against stock values fetched much earlier.

### 9.2. Java SDK 3.x Transaction Pattern

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;
import com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException;
import com.couchbase.client.java.transactions.error.TransactionFailedException;

public final class ReserveOrderAdapter {
    private final Cluster cluster;
    private final Collection inventory;
    private final Collection orders;

    public ReserveOrderAdapter(Cluster cluster) {
        this.cluster = cluster;
        var scope = cluster.bucket("shop").scope("sales");
        this.inventory = scope.collection("inventory");
        this.orders = scope.collection("orders");
    }

    public void reserve(
            String trustedTenantId,
            String orderId,
            String sku,
            int quantity,
            long createdAtMillis) {

        if (trustedTenantId == null || trustedTenantId.isBlank()
                || orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()
                || quantity < 1) {
            throw new IllegalArgumentException("Invalid stock reservation command");
        }
        // orderId must be generated by the service from an authenticated
        // commandId/idempotency key; never accept arbitrary IDs to overwrite another tenant's document.
        String stockId = "inventory::" + trustedTenantId + "::" + sku;

        JsonObject newOrder = JsonObject.create()
                .put("tenant_id", trustedTenantId)
                .put("sku", sku)
                .put("quantity", quantity)
                .put("state", "RESERVED")
                .put("created_at_ms", createdAtMillis);

        try {
            cluster.transactions().run(ctx -> {
                TransactionGetResult stock = ctx.get(inventory, stockId);
                JsonObject stockBody = stock.contentAs(JsonObject.class);

                if (!trustedTenantId.equals(
                        stockBody.getString("tenant_id"))) {
                    throw new IllegalStateException("Stock tenant mismatch");
                }
                int available = stockBody.getInt("available");
                if (available < quantity) {
                    throw new InsufficientStockException();
                }

                stockBody.put("available", available - quantity);
                ctx.replace(stock, stockBody);

                // insert-only: if orderId already exists, the transaction
                // fails; do not blindly create another order with a new ID.
                ctx.insert(orders, orderId, newOrder);
            });
        } catch (TransactionCommitAmbiguousException ambiguous) {
            // May have already committed! Delegate to the application layer to check
            // the outcome by orderId/commandId; DO NOT immediately re-run
            // a transaction with a new orderId.
            throw new OrderOutcomeUnknownException(ambiguous);
        } catch (TransactionFailedException failed) {
            // Classify: insufficient stock, duplicate order, conflict, etc.
            throw new ReservationFailedException(failed);
        }
    }
}
```

`InsufficientStockException`, `OrderOutcomeUnknownException`, and `ReservationFailedException` are **application exceptions you must define**. The imports and `TransactionGetResult` access reflect SDK 3.x; real versions may vary in transaction options or exception hierarchies.

**Ownership note:** this pattern fits when **one application holds unified responsibility** for both order placement and the stock resource in the transaction. If `Inventory` is owned independently by another microservice, do not let the Order Service connect directly to that service's database and mutate its stock just to use a transaction. Instead, use coordinating APIs/commands, reservation design, and saga/outbox.

### 9.3. Handling Idempotency and Ambiguous Outcomes

Suppose a `placeOrder` request times out after sending the mutation but before receiving a response. The client cannot know with certainty whether the transaction failed. If a retry generates a new random ID, stock could be deducted a second time and a duplicate order created.

Redesign:

```text
trustedTenantId + idempotencyKey
    └──> stable commandId
           └──> stable orderId: order::<tenant>::<commandId>
```

An idempotent handler must:

1. Bind `idempotencyKey` to the tenant, command type, and request fingerprint.
2. Check if the command has already completed; if completed with the same fingerprint, return the **same business result**.
3. If a request reuses the key with a different payload, reject with a conflict error.
4. Use an **insert-only/unique key** mechanism or suitable transaction so two concurrent requests cannot both execute.
5. Upon commit ambiguity, **reconcile server state using the stable key** before deciding whether a retry is safe.
6. Never mark `SUCCEEDED` just because an API call returned after a timeout; the outcome may remain `UNKNOWN` until verified.

The SDK example above demonstrates only the **transaction mutation part**; it is not a complete idempotency solution. A production API gateway/handler also needs a command receipt/inbox, duplicate handling, pending/unknown states, and outcome verification policies.

### 9.4. Retries and Exceptions Inside the Callback

The SDK automatically retries certain transient failures. **Do not assume every exception triggers a retry.** A business exception like "insufficient stock" must abort the transaction and return an error rather than repeatedly attempting to deduct stock.

Inside the transaction lambda, never silently swallow exceptions so the callback completes normally even though an invariant was broken. Define error boundaries:

- **Transient conflict:** the SDK may retry the attempt according to configuration.
- **Unsatisfied business invariant:** reject the command or follow an explicit state transition.
- **Commit ambiguous:** resolve final state via lookup/idempotency recovery.
- **Unknown system error:** return a pending result rather than signaling "order created" without proof.

Nor does a transaction shield values previously fetched from external systems from changing. For instance, `PriceCatalog` could update prices while the transaction runs; if the business requires locking the price, include a price snapshot/version in the command and define when pricing is finalized.

## 10. Integrating Spring Data Couchbase with `@Transactional`

Spring Data Couchbase documentation allows certain template/repository operations such as find, insert, replace, and delete to **participate in transactions** via `@Transactional`, `CouchbaseTransactionalOperator`, or SDK transaction lambdas, depending on version. That does not mean every method, every query, every SDK call, and every external system automatically joins the same transaction.

### 10.1. Transaction Manager and Proxy Invocation

With appropriate configuration, Spring Data Couchbase provides `CouchbaseTransactionManager`; transaction management must be enabled and the proper manager bean configured. Abbreviated example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryTransferService {
    private final InventoryRepository repository;

    public InventoryTransferService(InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void transfer(
            String trustedTenantId,
            String fromId, String toId, int quantity) {
        if (trustedTenantId == null || trustedTenantId.isBlank()
                || fromId == null || toId == null
                || quantity < 1 || fromId.equals(toId)) {
            throw new IllegalArgumentException("Invalid transfer");
        }
        InventoryDocument from = repository.findById(fromId)
                .orElseThrow(InventoryNotFoundException::new);
        InventoryDocument to = repository.findById(toId)
                .orElseThrow(InventoryNotFoundException::new);

        if (!trustedTenantId.equals(from.getTenantId())
                || !trustedTenantId.equals(to.getTenantId())
                || from.getAvailable() < quantity) {
            throw new InvalidInventoryTransferException();
        }
        from.setAvailable(from.getAvailable() - quantity);
        to.setAvailable(to.getAvailable() + quantity);

        repository.save(from);
        repository.save(to);
    }
}
```

This example assumes `InventoryDocument` has `@Id`, `@Version Long`, tenant, and stock fields; `InventoryRepository` is `CouchbaseRepository<InventoryDocument, String>`; and business exceptions are defined by the application. `trustedTenantId` must come from an **authenticated/authorized context**, never an arbitrary request body field. Both source and target documents must belong to that tenant; if authorization also constrains warehouses, enforce warehouse permissions as well.

When placing `@Transactional` on a method:

- The method must be invoked **through a Spring proxy**, typically from another bean. Calling `this.transfer(...)` within the same class can bypass the interceptor, leaving you thinking a transaction is active when it is not.
- `@EnableTransactionManagement` and the corresponding manager configuration must be active; when an application has multiple transaction managers, specify which manager to use.
- Spring Data Couchbase documentation in several releases explicitly notes that `@Transactional` **rollback rules** attributes are ignored and isolation is **read committed**. Do not copy JPA habits blindly without reading docs for your exact release.
- The method body may be **re-executed** when the transaction retries. Never place external HTTP calls, email sending, or non-deterministic ID generation inside the method.
- If the application uses reactive repositories, use the transaction boundary and reactive operators matching the Reactor model; never wrap blocking code in `Mono.just(...)`.

### 10.2. `@Version Long` Is Part of the Transaction Requirement

Spring Data Couchbase Transaction documentation requires a `@Version Long` field on entities to hold CAS. For documents participating in transactions, verify:

```java
@Version
private Long version;
```

Do not treat `Long version` as a domain counter incremented via `version++`. CAS is an opaque value managed by Spring Data through document metadata. Never modify this value manually in business methods or mappers.

### 10.3. Do Not Mix Non-Transactional External Operations in the Same Method

A dangerous example:

```java
@Transactional
public void reserveAndCharge(OrderDocument order) {
    repository.save(order);
    paymentGateway.charge(order.getId(), order.getTotal());
    inventoryRepository.save(...);
}
```

`paymentGateway.charge(...)` **is not rolled back** when `inventoryRepository.save(...)` fails. Worse, the transaction callback might retry and charge the customer twice. **Solution:** write only the Couchbase data that must be atomic inside the transaction, then trigger payment work after commit via outbox/saga with an idempotency key.

### 10.4. Criteria for Choosing SDK Transactions vs. Spring Transactions

| Criterion | Spring Data `@Transactional` | SDK `cluster.transactions().run(...)` |
| --- | --- | --- |
| Most CRUD uses repositories/templates | Usually easy to integrate | Usable, though more direct SDK code |
| SDK-specific queries/mutations | Must verify whether the API path joins the transaction | Explicit via `ctx.get/insert/replace/remove/query` |
| Transaction unit lives in a service | Easy to express on methods | Easy to express via lambdas |
| Callback retry behavior | Requires idempotent design | Requires idempotent design |
| Reactive | Use version-appropriate operator/annotation | SDK reactive transaction API |
| Verifying commit timing | Requires integration tests | Requires integration tests |
| Coupling to Couchbase SDK | Lower in the application layer | Higher, suited inside adapters |

Do not mix both styles haphazardly on **the same flow**. Pick one clear transaction boundary and write integration tests proving every expected mutation participates in it.

## 11. When Aggregates Belong to Different Services: Saga and Outbox

Suppose `OrderService` and `InventoryService` are developed, deployed, and administered independently, along with `PaymentService` calling a payment gateway. Each service has its own write owner and data RBAC permissions.

```mermaid
flowchart LR
    API["PlaceOrder command"]
    Order["Order owner"]
    Outbox["Order outbox / event"]
    Inventory["Inventory owner"]
    Payment["Payment owner / provider"]
    Projection["Order search projection"]
    API --> Order
    Order --> Outbox
    Outbox -->|OrderRequested| Inventory
    Inventory -->|StockReserved / StockRejected| Order
    Order -->|PaymentRequested| Payment
    Payment -->|PaymentSucceeded / PaymentFailed| Order
    Outbox -->|OrderStateChanged| Projection
```

Here, a Couchbase transaction inside `OrderService` **cannot span an external payment gateway charge**. Putting `@Transactional` on a method calling three services does not turn the whole system into an ACID transaction.

### 11.1. An Order Saga with Explicit States

Example state machine:

```text
NEW
  ├──> RESERVING_STOCK
  │      ├── StockRejected --> CANCELLED
  │      └── StockReserved --> PAYMENT_PENDING
  │                              ├── PaymentSucceeded --> PAID
  │                              └── PaymentFailed --> CANCELLING_RESERVATION
  │                                                          └── CANCELLED
  └──> CANCELLED (cancelled before stock reservation)
```

**State transitions are executed only by the Order owner** upon receiving valid commands/events. The Inventory owner does not edit `OrderDocument.state` directly; it replies with `StockReserved` or `StockRejected` via API/event. Likewise, the Payment owner does not update Order via direct SQL++ queries.

On failure:

- If stock reservation has not succeeded, transition the order to `CANCELLED`.
- If stock was reserved but payment fails, issue a **release reservation** command with an idempotency key.
- If payment succeeds but the event arrives late, Order must hold a reconcilable `PAYMENT_PENDING` state; never assume failure solely due to a timeout.
- If an event is delivered twice, the handler must detect an already-processed `eventId` or check `commandId`/revision before applying.

Sagas provide **eventual consistency** across aggregates, in exchange for meaningful intermediate states and recovery workflows. Never hide a `PENDING` state by always returning "payment complete" right after firing a request.

### 11.2. Transactional Outbox: Recording State and Event Intent Together

A common bug:

```java
repository.save(order);
eventPublisher.publish(new OrderReserved(order.getId()));
```

If the process crashes after `save()` but before `publish()`, downstream consumers miss the event. If you publish before saving, downstream consumers may react to a change that never committed.

There are two common approaches:

**Approach A — Embed outbox events in the aggregate document** within the same KV/CAS operation:

```json
{
  "tenant_id": "store-01",
  "state": "RESERVED",
  "revision": 7,
  "pending_events": [
    {
      "event_id": "evt-7",
      "type": "OrderReserved",
      "aggregate_id": "order::store-01::abc",
      "revision": 7
    }
  ]
}
```

Pros: state and event intent are an atomic mutation on **a single document**. Cons: the event array must not grow unboundedly, and the worker marking events published can contend on CAS with Order update commands. A safe cleanup/compaction strategy is required.

**Approach B — Separate outbox document** within the same Couchbase transaction:

```text
Transaction:
  1) ctx.replace(orderDoc, state=RESERVED, revision=7)
  2) ctx.insert(outboxCollection, eventId, eventBody)
Commit
```

Pros: the outbox can be paginated/scanned/deleted independently and retain separate history. Cons: requires multi-document transactions, cleanup indexes/workers, and care not to dispatch prior to commit.

After commit, a worker reads the outbox and publishes events. **Publishers usually guarantee only at-least-once delivery**, so consumers need idempotency/inbox tracking. Keep `eventId` fixed for the same domain event; never generate a new `eventId` on each send retry.

### 11.3. Idempotent Consumers and Revisions Against Out-of-Order Events

A consumer can record:

```text
inbox::<consumer-name>::<event-id> → processed
```

If updating the read model and writing the inbox belong to **the same Couchbase owner**, you can wrap both operations in a transaction when database-level exactly-once effect is needed. When the consumer also calls external systems, the receiver still needs an idempotency protocol.

For an order projection:

```java
// Pseudocode: aggregate revision is a logical sequence number generated by the owner,
// NOT CAS metadata.
if (event.revision() <= projection.lastAppliedRevision()) {
    return; // Stale or already-applied event.
}
// If revision jumps from 4 to 7, use a gap-detection strategy
// and reload snapshot/replay rather than silently ignoring it.
projection.apply(event);
projection.setLastAppliedRevision(event.revision());
```

**CAS and `revision` are not synonymous.** CAS validates concurrent updates at the storage layer; `revision` is a business/event sequence number used for replay, idempotency, projections, and ordering checks. Never infer global chronological order by comparing CAS values across different documents.

## 12. Update Ownership: Design Commands Rather Than Arbitrary Patch APIs

A dangerous REST endpoint:

```http
PATCH /orders/order-42
Content-Type: application/json

{"state":"PAID","total":1000,"tenant_id":"another-tenant"}
```

If a controller uses a generic mapper to overwrite every field, a caller can bypass state rules, alter prices, and switch tenants. **Never expose the document model directly as a bag of mutable fields.**

Replace it with purpose-built commands:

```text
POST  /orders                    → PlaceOrder
POST  /orders/{id}/reserve       → ReserveOrder
POST  /orders/{id}/confirm-paid  → ConfirmPayment (separately authorized)
POST  /orders/{id}/ship          → ShipOrder
POST  /orders/{id}/cancel        → CancelOrder
```

Each command:

1. Has an authenticated actor/tenant authorized **for that specific action**.
2. Validates input and state transitions.
3. Accepts `expectedVersion` or `If-Match` when API-level optimistic concurrency is required.
4. Carries a `commandId`/idempotency key when retries or side effects exist.
5. Is executed by the **aggregate's write owner**, not another service patching JSON directly.

### 12.1. Distinguishing Write Authority from Physical Access

Customer support staff may be authorized to view order status but not confirm payment. A payment service may verify receipts but not edit order totals. A migration job holds elevated technical privileges yet still requires audit and approval policies.

| Actor / access path | May read Order? | May write Order? | Constraints |
| --- | --- | --- | --- |
| Buyer in tenant | Only orders they are authorized for | Cancel per state rules | Application-level authorization, not just key knowledge |
| Warehouse operator | Orders needing fulfillment | `ship` via Order command | Cannot directly alter `total` or `tenant_id` |
| Payment webhook handler | Enough data to verify callback | Sends signature-verified `ConfirmPayment` | Deduplicate payment events |
| Search/read model worker | Projections per permissions | Read model only | Never overwrites source aggregate |
| Admin migration | Per approval | Scripted backfill/migration | CAS, audit trail, dry-run, rollback plan |

**Couchbase RBAC** protects physical access, whereas rules like "a shipped order cannot return to new" still belong to the application/domain. Practice defense in depth: least-privilege DB roles per service, tenant checks, command validation, state machine, and CAS.

### 12.2. Lightweight CQRS: One Write Owner, Multiple Read Models

For fast order-list rendering, you can maintain an `OrderSearchProjection` containing:

```json
{
  "tenant_id": "store-01",
  "order_id": "order::store-01::abc",
  "customer_id": "customer-42",
  "status": "PAID",
  "created_at_ms": 1792992000000,
  "last_applied_revision": 7
}
```

The projection is updated from events/CDC and backs SQL++ indexes for common filters. **The Order owner remains the source of truth.** Index or projection lag may temporarily prevent the list view from showing the newest status even though `GET /orders/{id}` via KV returns current state.

If read-your-writes is needed:

- After an Order mutation, return the updated status directly in the **command response** instead of forcing the client to re-query just to see what it wrote.
- For SQL++ queries on the source collection, pick an appropriate **scan consistency** level if required by SLA.
- For asynchronous projections, define convergence latency and offer a read path from the source aggregate when immediate accuracy is required.
- Do not pass `REQUEST_PLUS` and assume **a projection updated by events outside the Query Service** has caught up.

## 13. Boundaries Between Transactions, Consistency, TTL, and Indexes

### 13.1. Indexes Are Search Tools, Not Business Locks

A query fetching all `NEW` orders for a tenant can use a secondary index:

```sql
CREATE INDEX ix_orders_tenant_state_time
ON `shop`.`sales`.`orders`(
    tenant_id, state, created_at_ms DESC
);
```

However, an index does not prevent an order command from driving stock negative. A `SELECT stock WHERE available >= quantity` followed by `UPDATE stock` without concurrency protection can allow two threads to both see sufficient stock. You must enforce **conditions at mutation time** using CAS/transactions or a verified atomic update.

For business queries, `EXPLAIN` helps inspect index scans, sorting/fetches, and document counts. For transactions, monitor touched document counts, attempt durations, retries, and contention—not just `SELECT` performance.

### 13.2. TTL Cannot Replace Cancellation/Release Workflows

A reservation may expire after 15 minutes, but automatic TTL expiration of `ReservationDocument` **does not automatically increment `InventoryItem.available`**. If stock invariants depend on reservations, you need an expiry/release workflow that can re-run safely:

```text
Reserved(quantity=2)
    │
    ├── Confirm → Consumed
    │
    └── Expire/Cancel → Released
                            └──> Inventory owner increments available exactly once
```

TTL can clean up auxiliary data *after* business processing finishes, but never rely on "the document disappears" as an exact transactional callback. Couchbase TTL is a document lifecycle mechanism; it does not mean a `ReleaseStock` command actually ran.

When updating documents that have expiry, verify how your API preserves or resets TTL. If a reservation has a business deadline, store an explicit `expiresAt` field for workers to evaluate, and set cleanup TTL with sufficient buffer.

### 13.3. Durability Does Not Equal Read-Your-Writes Over Secondary Indexes

- **Durability** defines replication/persistence guarantees when a mutation is acknowledged.
- **CAS** protects concurrent writes to a single document.
- **Transactions** coordinate multiple mutations under one commit/rollback boundary.
- **Scan consistency** defines index synchronization when executing SQL++ queries.

Never substitute one of these four mechanisms for the other three. A committed transaction does not mean a `NOT_BOUNDED` query immediately afterward is guaranteed to see an up-to-date index at query time.

### 13.4. Bucket/Scope/Collection Are Storage Addresses, Not Aggregate Boundaries

Putting every aggregate in the same bucket does not turn them into a single aggregate. Placing two aggregates in separate collections does not force you to use a saga either: a Couchbase distributed transaction can update both **if** ownership/coordination boundaries allow it and server configuration supports it.

Transaction decisions must be grounded in invariants and ownership, not simply folder layout or collection names.

## 14. Reactive: Transaction Boundaries Follow Subscription Timing

In Spring WebFlux applications, do not mix a blocking repository into a reactive pipeline and wrap results in `Mono.just(...)`. Couchbase SDK 3.x provides a reactive transaction API; Spring Data also provides reactive transaction APIs/operators depending on the version.

SDK Reactor-oriented example (`reactiveInventory` and `reactiveOrders` are reactive collections obtained from the proper scope):

```java
import reactor.core.publisher.Mono;

Mono<?> reserveReactive(String orderId, String stockId, int qty) {
    return cluster.reactive().transactions().run(ctx ->
        ctx.get(reactiveInventory, stockId)
            .flatMap(found -> {
                JsonObject stock = found.contentAs(JsonObject.class);
                int available = stock.getInt("available");
                if (available < qty) {
                    return Mono.error(new InsufficientStockException());
                }
                stock.put("available", available - qty);
                return ctx.replace(found, stock);
            })
            .then(ctx.insert(
                    reactiveOrders, orderId,
                    JsonObject.create().put("state", "RESERVED")))
    );
}
```

This reactive pattern illustrates only the **transaction publisher structure**: a lambda returning a publisher that completes all operations. In real implementations, add tenant validation, full Order contents, idempotency, and error classification just as in the blocking example. You can use the `Mono<TransactionResult>` return type from the SDK where appropriate for your pinned dependencies.

Two points to keep in mind:

1. **Never put non-Couchbase side effects inside `flatMap` steps that can re-run during transaction retries**, and do not share mutable `JsonObject` instances across subscriptions if records are modified in place.
2. With `Mono<Void>` from operations such as `remove`, use `.then(...)` to chain subsequent work upon completion; `.flatMap(...)` never triggers if the publisher emits no items.

Do not blindly place `@Transactional` on a `Mono`-returning method without checking compatible reactive transaction managers/operators, context propagation, and which operations actually enlist in the transaction.

## 15. Testing Aggregate Boundaries, CAS, and Transactions

**Good tests prove invariants under failures or concurrent writes**, not just a single happy path.

| Test category | Simulation | Expectation |
| --- | --- | --- |
| **Domain unit** | Illegal order state transition | Throws, aggregate unchanged |
| **Domain unit** | Order with 3 line items | `total = sum(subtotal)` |
| **Mapping integration** | Save/read `OrderDocument` with nested lines | Restores value objects accurately, `@Version` CAS populated |
| **CAS concurrency** | A/B read same version, both write | One succeeds, one conflicts, no lost update |
| **Transaction success** | Stock=5, order 2 | Both Stock=3 and Order RESERVED exist |
| **Transaction business failure** | Stock=1, order 2 | Stock=1, no Order created |
| **Transaction retry** | Inject transient conflict | Email/charge never triggered twice |
| **Commit ambiguity** | Inject timeout/network interruption | Never invents a new order ID; reconciles via commandId |
| **Duplicate command** | Resend same idempotency key | Same business result, stock not deducted twice |
| **Mismatch payload** | Same key with different quantity | Conflict, never silently accepted |
| **Cross-tenant access** | Key owned by tenant B sent by A | No read/write, no state leakage |
| **Outbox publish** | Process crashes after commit, before publish | Event remains in outbox for retry |
| **Consumer duplicate** | Same event delivered twice | Projection/counter applied only once |
| **Out-of-order event** | Rev 8 arrives before Rev 7 | Not applied out of order; gap detected |
| **TTL** | Reservation reaches deadline | Release command runs exactly once, not just doc deletion |
| **SQL++ consistency** | Write then immediately query status | Matches chosen scan-consistency SLA |

### 15.1. Unit Testing Order Invariants

```java
import static org.assertj.core.api.Assertions.*;
import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void cannotShipNewOrderAndTotalComesFromLines() {
    var order = Order.create(
            "order::store-01::A", "store-01",
            List.of(
                    new Order.Line("SKU-42", 2, new BigDecimal("125000")),
                    new Order.Line("SKU-99", 1, new BigDecimal("80000"))));

    assertThat(order.total()).isEqualByComparingTo("330000");
    assertThat(order.state()).isEqualTo(Order.State.NEW);
    assertThatThrownBy(order::ship)
            .isInstanceOf(IllegalStateException.class);
    assertThat(order.state()).isEqualTo(Order.State.NEW);
}
```

This test runs in pure Java, **with no Couchbase required**. It proves internal aggregate rules; it does not prove CAS or transactions.

### 15.2. CAS Integration Test: Two Copies Cannot Both Overwrite Stale State

Behavior pattern:

```java
// Assumes document with @Version is seeded and OrderRepository is wired.
OrderDocument first = repo.findById(id).orElseThrow();
OrderDocument second = repo.findById(id).orElseThrow();

first.setState("PAID");
repo.save(first);

second.setState("CANCELLED");
assertThatThrownBy(() -> repo.save(second))
        .isInstanceOf(OptimisticLockingFailureException.class);
```

When updating via SDK instead of Spring Data, read CAS from `collection.get(id)` and write with `collection.replace(id, body, replaceOptions().cas(cas))`; assert the corresponding CAS mismatch exception. Never manually edit `@Version Long` in tests to force outcomes.

### 15.3. Transaction Integration: Verify True Rollback

Initialize stock with `available=1`; send an order command for `quantity=2` and catch the business error. After the transaction finishes, read **via KV** both stock and order ID to verify:

```text
inventory.available == 1
order::<tenant>::<commandId> does not exist
```

Merely catching the exception is insufficient; if code accidentally called `collection.replace` **outside** the transaction before throwing, stock might already be decremented. Similarly, on success, verify both documents after commit.

When testing SQL++ consistency right after a transaction, specify scan consistency and ensure indexes are online; never mistake an empty result caused by index lag for a transaction rollback.

### 15.4. Testing Retries and Side Effects

Use a fake `PaymentGateway` that counts invocations, induce controlled CAS/transaction retries, and verify **zero payment gateway calls happen inside the transaction callback**. Event workers must rely on the outbox and idempotency keys. Do not assert "callback ran exactly once," because the SDK is allowed to retry; assert instead that **the business side effect occurred exactly once**.

For load testing, have multiple clients contend on the same hot `InventoryItem` (best-selling SKU) to measure p95/p99 latency, retry counts, transaction timeouts, CAS conflicts, and throughput. If contention is excessive, consider sharding allocations/quotas where invariants permit rather than merely increasing thread counts and timeouts.

## 16. Anti-Patterns and Architectural Selection Criteria

### 16.1. "There Is Only One Collection, So No Transaction Is Needed"

False. A collection can hold millions of documents. Mutations on `order::A` and `inventory::SKU-42` still touch **two documents**, even in the same collection. If all-or-nothing atomicity is required, you need multi-document transactions or a different model.

### 16.2. "Because `@Transactional` Is Present, Payment Calls Roll Back"

False. Couchbase transactions only coordinate supported Couchbase operations enlisted in the transaction. External payment APIs, emails, or message brokers never roll back automatically. Place side effects **after commit** via outbox/saga and protect them with idempotency.

### 16.3. "Just Retry on Any CAS Conflict"

False. Retrying a `markPaid` command verbatim after someone else called `cancel` can violate the state machine. Re-read the aggregate, verify actor/tenant/current rules, and decide to **retry, reject, or compensate**. For commutative commands like incrementing counters, bounded retries may be appropriate.

### 16.4. "Let Every Microservice Update the Shared Document for Speed"

False. When Order, Inventory, and Payment all write directly to `OrderDocument`, state ownership fragments; migrations and CAS conflicts become unmanageable. Use **command/event contracts** instead: one owner confirms transitions while other services emit commands or events with stable identifiers.

### 16.5. "Splitting Everything into Separate Documents Is Always Cleaner"

Not necessarily. If every `OrderLine` belongs to one Order and changes alongside the order total, splitting every line into an independent document forces transactions/compensation for a simple invariant. Choose boundaries by change behavior, not Java class count.

### 16.6. "Embed Everything in One Document to Avoid Transactions"

Not necessarily. Embedding payment attempts, audit events, shared stock, and full shipment history into Order creates oversized documents, CAS contention, and multiple owners editing one object. When child data has its own lifecycle or write owner, separate aggregates make more sense.

### 16.7. "TTL Alone Suffices for Reservations"

False. TTL deletes a document; it **does not automatically run a stock-return command**. You need domain deadlines, an idempotent release worker/saga, outcome/audit persistence, and TTL only for policy-based cleanup afterward.

### 16.8. "Once a Transaction Commits, Every Search Page Immediately Sees It"

Not guaranteed. Secondary indexes and projections update asynchronously; visibility depends on the Query Service, scan consistency, and event pipelines. Define display SLAs, read from KV after commands when source state is needed immediately, or configure appropriate query consistency.

### 16.9. Decision Table

| Question | If "Yes" | Direction to choose |
| --- | --- | --- |
| Must fields change atomically within one entity sharing an owner and lifecycle? | Yes | Embed in one aggregate/document, use CAS |
| Does one command edit two documents where half-finished state is unacceptable? | Yes | Evaluate multi-document transactions **within the same write-ownership boundary** |
| Does a step call an external payment system or message broker? | Yes | Saga/outbox + idempotency; do not expect Couchbase rollback |
| Are parts of the data written independently by multiple services? | Yes | Separate owners/aggregates and design commands/events |
| Does child data grow unboundedly or get read independently? | Yes | Consider separate documents/collections and appropriate projections/indexes |
| Do many requests contend on a single hot SKU? | Yes | Monitor contention; revisit reservations, allocations, and throughput limits |
| Must writes happen business-wise once despite client retries? | Yes | Stable commandId + dedupe receipt + outcome lookup |
| Must events be emitted after state changes without loss? | Yes | Outbox in the same mutation/transaction, idempotent consumers |
| Must status return immediately after write while search updates can lag? | Yes | Respond from source aggregate + define read-model consistency |

**Practical rule:** choose the **lightest mechanism that still protects the invariant**. CAS on a single document is typically cheaper and simpler to manage than multi-document transactions. Yet when separation is driven by ownership and lifecycle, do not cram everything into one giant aggregate just to reduce transaction count.

## 17. Pre-Production Checklist

### 17.1. Aggregate Design

1. Does every aggregate have a root, ID, owner, and list of valid commands?
2. Can internal invariants be verified by unit tests **with no DB dependency**?
3. Do embedded items share the same lifecycle, write frequency, and reason to change?
4. Are there bounds on document growth and a strategy for splitting large audits/events/line items?
5. Are Controllers, mappers, and external consumers prevented from bypassing the root via generic patches?

### 17.2. Storage and Concurrency

1. Do keys follow a stable format, with tenants verified from a trusted context?
2. Is document mapping (`@Id`/`@Field`/`@Version`) integration-tested against real Couchbase?
3. Are **insert-only**, CAS replace, and upsert distinguished per business contract?
4. Are there handlers for `OptimisticLockingFailureException` or SDK CAS mismatches?
5. Are retries bounded and preceded by state re-reads? Are infinite retry loops eliminated?
6. Are source-of-truth state, projections, and event revisions kept distinct from CAS?

### 17.3. Transactions

1. Are transactions used only for steps that **must be all-or-nothing** within Couchbase?
2. Have server/SDK/Spring Data versions, durability/replicas, RBAC, and NTP been verified?
3. Does `@Transactional` use the right manager, invoke through a proxy, and enlist the intended operations?
4. Are email, payment, Kafka, and external network calls excluded from retryable callbacks?
5. Are IDs and command snapshots stabilized before attempts?
6. Is `TransactionCommitAmbiguousException` handled with reconciliation/idempotency?
7. Are mid-flow failures tested with **both sides** checked afterward?

### 17.4. Operations

1. Are metrics collected for CAS conflict rate, transaction retries, aborts, ambiguous outcomes, and p95/p99 latency?
2. Are alerts configured for outbox backlog, event gaps, overdue reservations, and stock-release failures?
3. Are query/index `EXPLAIN` plans aligned with schemas and tenants? Are secondary indexes avoided where unneeded for transactions?
4. Are document TTLs and business deadlines managed separately?
5. Is tracing correlated by `commandId`/`eventId` without logging credentials or sensitive PII?
6. Have service restarts, network timeouts, duplicate requests, duplicate events, and version conflicts been tested?

## 18. Practice Exercises

### Exercise 1 — Choosing Aggregate Boundaries

A system has `Order`, `OrderLine`, `ProductCatalog`, `Inventory`, and `PaymentAttempt`. Classify which are aggregate roots, which are value objects/child entities, and which should be referenced by ID. State at least three invariants supporting your decision.

**Suggested answer:** `Order` root contains `OrderLine` because total calculation and order state transitions must stay consistent; `InventoryItem` is a separate root because stock serves many orders; `Payment` is a separate root due to distinct callbacks and payment lifecycle. Catalog prices are **snapshotted into line items** at order confirmation rather than linking mutable catalog prices inside every Order.

### Exercise 2 — Analyzing Lost Updates

Two requests A and B both read an Order at CAS version X. A updates the status and writes with CAS X successfully. B then writes using CAS X. Predict the outcome if:

1. B calls `collection.replace(id, body)` without CAS.
2. B uses `replaceOptions().cas(X)`.
3. B uses a Spring Data repository with `@Version`, but application code overwrites `@Version` from the request.

**Suggested answer:** (1) risks overwriting A's change; (2) rejected due to stale CAS; (3) breaks automatic CAS management or fails—never let mappers arbitrarily set version. After a conflict, re-read and evaluate the state machine.

### Exercise 3 — Transaction or Saga?

Evaluate these use cases:

- Decrement `inventory::SKU-A` and increment `inventory::SKU-B` in the same cluster where both keys must preserve total count.
- Save an Order and send a charge request to a bank.
- Create an Order and Reservation in the same Couchbase bounded context, requiring no reservation without an order.
- Sync an Order to Elasticsearch/search index after commit.

**Suggested answer:** Cases 1 and 3 may fit Couchbase transactions if ownership and latency allow; case 2 requires a saga/idempotency; case 4 uses eventually consistent events/projections (plus reconciliation) rather than holding a transaction open for an external index.

### Exercise 4 — Designing Idempotency

A client sends `PlaceOrder(commandId=K)` and times out, then retries three times. Design the key and state of the command receipt; describe how to handle the same key with a different quantity, and what to do when the commit outcome is unknown.

**Hint:** Use `trustedTenantId + commandId`, store a payload fingerprint, and track `PENDING/SUCCEEDED/FAILED/UNKNOWN` states with reconciliation; never generate a new `orderId` or deduct stock a second time before knowing the prior outcome.

### Exercise 5 — Outbox and Out-of-Order Events

The Order owner emits `OrderPaid(revision=8)` before another worker receives `OrderReserved(revision=7)`. How do you prevent the search projection from regressing from `PAID` back to `RESERVED`? What if event revision 7 is lost?

**Hint:** Every event carries `aggregateId`, `eventId`, and `revision`. Discard stale/already-applied events; detect gaps and rebuild/replay from source; update inbox/projection consistently at the required guarantee level.

### Exercise 6 — TTL Does Not Release Stock

A reservation with `quantity=2` expires and Couchbase automatically deletes the document. Why could stock stay locked forever? Design a worker that evaluates `expiresAt`, transitions the reservation to `RELEASED` using CAS, sends an idempotent `ReleaseStock` command, and cleans up data afterward.

### Exercise 7 — Testing Transaction Callback Retries

Given a transaction callback that both deducts stock and calls `sendEmail()`, explain the bug when the callback retries. Sketch the fixed flow where email is dispatched by an outbox worker after commit using an `eventId` for deduplication.

### Exercise 8 — Comparing Operational Costs

For a very hot SKU (many orders per second), compare:

1. Every order uses a transaction to modify a single shared `inventory::SKU`.
2. Splitting stock into quotas/shards by store or region.
3. Appending reservation commands to a queue processed serially by the owner.

Which options preserve the non-negative stock invariant? What are the trade-offs of each option in contention, latency, complexity, capacity planning, and recovery?

## 19. Conclusion

In Spring Data Couchbase, **the aggregate boundary is the boundary of business invariants**, **the transaction boundary is the atomicity boundary of storage operations**, and **write ownership is the authority to update source-of-truth state**. These three boundaries relate closely, yet do not mechanically coincide.

Prefer placing data that must change atomically together inside one aggregate/document, using `@Version`/CAS to prevent lost updates. When multiple documents within the same ownership boundary truly require all-or-nothing semantics, use Couchbase transactions with idempotent callbacks, controlled retries, and commit-ambiguity handling. When spanning services or external systems, use commands/events, sagas/outbox, and idempotency rather than pretending a global distributed transaction exists. Read projections, secondary indexes, and TTL carry their own consistency and lifecycle contracts and must never replace business invariants.

## 20. References

- [Spring Data Couchbase — Modeling Entities, Optimistic Locking](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Version`, and CAS.
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): `@Transactional`, `CouchbaseTransactionManager`, operators, and transaction callbacks.
- [Couchbase Server — Transactions Overview](https://docs.couchbase.com/server/current/learn/data/transactions.html): ACID, data reads, cross-document transactions, durability, and deployment.
- [Couchbase Java SDK — Using Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): `cluster.transactions().run`, `ctx.get/insert/replace/remove`, retries.
- [Couchbase Java SDK — Transaction Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html): staged mutations, commit/cleanup, and isolation.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `replace`, CAS, expiry.
- [Couchbase Java SDK — Sub-document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `mutateIn`, single-document atomicity.
- [Spring Data Couchbase — Repository Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repositories and document/criteria queries.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): Fluent API choices.
- [Couchbase Server — Indexing Overview](https://docs.couchbase.com/server/current/indexes/indexing-overview.html): secondary indexes and `EXPLAIN`.
