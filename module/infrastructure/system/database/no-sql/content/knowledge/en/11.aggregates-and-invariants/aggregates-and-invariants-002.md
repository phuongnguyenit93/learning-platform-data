# Grouping Co-Changing Data and the Aggregate Concept

In NoSQL design, deciding **which data should live together** directly affects querying, updates, concurrency control, and load distribution. We often hear the advice “put data that is read together into one document.” That helps, yet an even more important question is: **which data must change as a single unit so business invariants always hold?**

For example, an order contains line items, a total amount, and a status. When a line item's quantity changes, the total must be recalculated. If saving the line item succeeds while updating the total fails, the order becomes inconsistent. Meanwhile, a product's inventory is shared across many orders; embedding a copy of inventory into each order does not prevent overselling.

The **aggregate** concept in Domain-Driven Design (DDD) helps define such boundaries. An aggregate is **a cluster of domain objects managed as a single consistency unit**. An **aggregate root** is responsible for permitting or rejecting changes that could affect internal rules.

In NoSQL, aggregate boundaries are closely tied to documents, items, partitions, transactions, and atomic updates. However, an aggregate is a **domain concept**, not another name for a document. This lesson explains how to group data that must change together, how to choose sound boundaries, and how to handle business flows that span multiple aggregates.

## 1. Business Invariants Are the Starting Point

An **invariant** is a condition that must hold at a point defined by the business. Consider `Order`:

~~~text
Order
├── orderId
├── status
├── currency
├── total
├── version
└── items[]
    ├── sku
    ├── quantity
    └── unitPriceAtPurchase
~~~

Some invariants might be:

1. Each `OrderItem` has a positive quantity.
2. The total equals the sum of line-item amounts after discount, tax, and rounding rules.
3. An order only transitions through valid states.
4. A confirmed order must not have its finalized values arbitrarily altered.
5. A successful update keeps status and version consistent with each other.

To protect them, an `AddItem` operation should not add an item in one place and hope another job recalculates `total` later if the application promises that the order always has an accurate total immediately upon write.

### 1.1. True at Commit Time vs. True After a Process

Not every relationship requires an immediate transaction. We can classify them:

| Rule | Scope | When it must hold |
|---|---|---|
| Total matches items | Order aggregate | Immediately when the Order update commits |
| Valid Order status | Order aggregate | Immediately at commit |
| Do not reserve beyond a SKU's stock | Inventory aggregate | When accepting a reservation |
| New order appears in customer history | OrdersByCustomer read model | May lag within product SLA |
| End-of-day revenue report | Analytics projection | On processing and reconciliation schedule |
| Confirmation email to customer | External workflow outside DB | Via retry and tracking mechanisms |

**Write-time invariants** differ from **read-time data freshness**. Allowing a read model to lag by a few seconds does not mean allowing the system to oversell stock for a few seconds.

### 1.2. Boundary of a Rule

Locked-in unit prices, quantities, and totals belong to `Order`. Available stock for a SKU is shared across many orders; therefore, the authoritative source for stock counts belongs to `Inventory`. Data that is **read together** does not necessarily belong in the same place as data that **changes together**.

## 2. Aggregate, Root, Entity, and Value Object

In DDD, an aggregate typically consists of:

- **Aggregate root:** the focal entity that coordinates changes and checks invariants.
- **Child entity:** has identity within the aggregate boundary, but must not be modified bypassing the root.
- **Value object:** represents a value, such as `Money(amount, currency)` or a `ShippingAddress` snapshot.

An `Order` aggregate:

~~~text
Order Aggregate
├── Order (aggregate root)
│   ├── status
│   ├── total
│   └── version
├── OrderItem I-1 (child entity)
├── OrderItem I-2 (child entity)
└── ShippingAddress (value object)
~~~

Commands should express business intent:

~~~text
Order.addItem(sku, quantity, capturedUnitPrice)
Order.changeQuantity(itemId, quantity)
Order.applyCoupon(coupon)
Order.confirm()
Order.cancel(reason)
~~~

Pseudocode:

~~~text
Order.changeQuantity(itemId, newQuantity):
    require status == DRAFT
    require newQuantity > 0
    require itemId exists in this Order

    items[itemId].quantity = newQuantity
    total = calculateTotal(items, discount, tax)
    version = version + 1
~~~

The root preserves the semantics of the change. The storage layer must protect the write against race conditions. A domain method that is correct in code can still produce invalid state if persisted via multiple non-atomic commands.

### 2.1. Aggregate Is Not Synonymous with Document

| Concept | Role |
|---|---|
| **Aggregate** | Consistency boundary of a group of business rules |
| **Aggregate root** | Coordination point for valid mutations |
| **Document/item** | A physical unit of storage |
| **Collection/table** | A set of records sharing the same organization |
| **Partition** | Data grouped/distributed by key |
| **Transaction** | Scope of changes committed atomically by the DBMS |

An `Orders` collection may hold millions of `Order` aggregates. An aggregate can be stored in one document, which is a physical mapping choice. Some NoSQL databases support multi-document transactions; others focus on atomic single-item or single-partition updates. When multi-item transactions are needed, verify the limits and isolation level of the specific product.

### 2.2. Having an ID Does Not Mean a Separate Aggregate

`OrderItem` has an `itemId` to edit or remove an individual line, yet it can still belong to the `Order` aggregate because the order's `total` and `status` must be protected alongside that change. Per-SKU `Inventory` can be updated independently and is referenced by many `Order`s; that is a much stronger signal to separate aggregates.

## 3. Finding Boundaries from Real Operations

Looking only at relationships in an entity diagram is not enough. Build a **command × data** matrix:

| Command | Order | OrderItem | Inventory | Product | Customer |
|---|---|---|---|---|---|
| AddItem | Total, version | Add item | No | No | No |
| ChangeQuantity | Total, version | Edit quantity | No | No | No |
| ConfirmOrder | Status, version | Usually unchanged | Needs valid reservation | No | No |
| ReserveStock | Tracks result | No | Available, reservation | No | No |
| ChangeProductPrice | No | No | No | Edit catalog | No |
| ChangeCustomerName | No | No | No | No | Edit profile |

From the matrix:

- `Order` and `OrderItem` typically change through the same root.
- `Inventory` has its own writers and invariants.
- `Product` catalog and `Customer` profile have independent lifecycles.
- `Order` can reference SKU and `Customer` without embedding all of their current mutable data.

### 3.1. Questions to Guide the Decision

1. Which pieces of data must a command change for the outcome to be valid?
2. If only part commits, which invariant is broken?
3. Do the parts share the same create, update, and delete lifecycle?
4. Are there independent writers frequently updating each part?
5. Is the list of elements bounded in count and size?
6. Which queries need the whole cluster, and which only read parts?
7. Could an aggregate become a hot key?
8. Do the database's transaction boundaries satisfy the invariant?

### 3.2. One-to-Many Relationships Do Not Dictate Grouping

~~~text
Order    1 ---- N OrderItem
Customer 1 ---- N Order
Post     1 ---- N Comment
Room     1 ---- N Message
~~~

`OrderItem` can have an upper bound and is read with `Order`. `Order`s, `Comment`s, and `Message`s usually grow unboundedly over time, have many writers, and have separate pagination/retention needs. Embedding everything into a parent document just because of a one-to-many relationship can make the document huge and hot.

## 4. Mapping the Order Aggregate to a Document

One way to store it in a document database:

~~~json
{
  "tenantId": "T-1",
  "orderId": "O-1042",
  "customerId": "C-21",
  "status": "DRAFT",
  "version": 5,
  "currency": "VND",
  "items": [
    {
      "itemId": "I-1",
      "sku": "SKU-A",
      "quantity": 2,
      "unitPriceAtPurchase": 150000
    },
    {
      "itemId": "I-2",
      "sku": "SKU-B",
      "quantity": 1,
      "unitPriceAtPurchase": 230000
    }
  ],
  "total": 530000
}
~~~

Storing `Order` with its `items` in one document lets you read full details in a single query and update related fields in one atomic operation if the engine supports it. This works well when `items` are bounded, few independent writers touch it concurrently, and changes go primarily through the `Order` root.

### 4.1. References, Snapshots, and Projections Are Different

The document stores **customerId** and **sku** as references. However, **unitPriceAtPurchase** is the price locked in at purchase time; later changes to `Product` prices must not retroactively alter a historical `Order`'s total.

- **Reference:** an ID pointing to the currently authoritative aggregate.
- **Snapshot:** a value kept fixed for a business event that already occurred.
- **Projection:** a copy of data serving a read path, with a sync mechanism and possible lag.

Confusing these three concepts often leads to over-synchronizing copies or improperly mutating historical records.

### 4.2. Why Not Embed Every Order Inside Customer?

~~~json
{
  "customerId": "C-21",
  "orders": [
    {"orderId": "O-1", "total": 100000},
    {"orderId": "O-2", "total": 200000}
  ]
}
~~~

A `Customer`'s `orders` array can grow over many years, while each `Order` has its own lifecycle. A massive `Customer` document can hit size limits, become a hot write target, complicate pagination, and make updating individual order statuses awkward.

Store each `Order` separately and use an index or an **OrdersByCustomer** read model keyed by `customerId` and `createdAt`. If a profile only needs the three most recent orders, you can keep a bounded preview with explicit synchronization and recovery rules.

### 4.3. An Aggregate Can Still Span Multiple Documents

If a business boundary requires multiple records, you can use a multi-item transaction when the product supports the needed guarantees. However, you must evaluate scope, isolation, item count, size, latency, and retries. Never infer from the NoSQL label that transactions do not exist, nor infer from a transaction feature that every multi-system workflow commits atomically.

## 5. Concurrent Updates: Atomicity Alone Cannot Prevent Lost Updates

Suppose two people both open `Order` version 5:

~~~text
Writer A reads Order v5 and adds SKU-C.
Writer B reads Order v5 and changes SKU-A quantity.
Writer A writes Order v6.
Writer B overwrites the whole document based on v5.
~~~

Without concurrency checks, B can overwrite A's change. This is a **lost update**.

### 5.1. Optimistic Concurrency with Version

One mechanism:

~~~text
saveOrder(newState, expectedVersion=5):
    UPDATE Order
    SET state = newState, version = 6
    ONLY IF currentVersion == 5
~~~

This is pseudocode. The condition and update must be executed atomically by the DB. Once A succeeds and advances to version 6, B with `expectedVersion = 5` must receive a conflict.

B should read the new state, reapply the **intent** to change quantity onto it, re-check invariants, and retry per policy. It should not blindly overwrite with the stale document.

### 5.2. Atomicity Differs from Isolation

Atomicity prevents exposing a change in a half-completed state within the protected scope. Concurrency control/isolation determines whether concurrent writers suffer lost updates, write skew, or conflicts. An atomic update command on one document does not automatically prevent all forms of contention if multiple writers write stale state.

### 5.3. Multi-Item Transactions Have a Cost

If an invariant spans multiple documents, ask:

- Does the DB support transactions with the required scope and isolation level?
- Does the transaction touch multiple partitions or regions?
- What are the limits on record count, size, and duration?
- On conflicts or client timeouts, how should retries work?
- Does p95/p99 latency meet the workload SLA?

If not suitable, reconsider the boundaries or turn part of the workflow into multiple steps with local invariants instead of using overly broad transactions.

## 6. Overly Large and Overly Small Aggregates

### 6.1. Overly Large Boundaries

For example, a `Tenant` aggregate containing:

~~~text
Tenant
├── Users[]
├── Orders[]
├── Inventory[]
├── Messages[]
└── ActivityEvents[]
~~~

Risks include unbounded arrays, hot documents/partitions, too many writers contending on the root, awkward pagination/retention, and huge transactions. Data belonging to the same tenant represents **ownership and authorization**, not proof that all of it must mutate atomically together.

### 6.2. Overly Small Boundaries

If `total`, `status`, and each `OrderItem` were separate aggregates that still had to match immediately at commit, every `AddItem` would need multi-record transactions or workflows to preserve invariants. Splitting too small can make correctness rely on complex coordination.

### 6.3. Balancing Matrix

| Criterion | Group when… | Split when… |
|---|---|---|
| Lifecycle | Created/updated/deleted together | Independent lifecycles |
| Invariant | Must hold in the same commit | Only informational reference |
| Size | Has a reliable upper bound | Can grow unboundedly |
| Concurrent writes | Few writers touch the root | Many independent writers |
| Reads | Typically fetched as a whole | Typically read in parts |
| Transactions | Fits scope and SLA | Too wide, slow, or conflict-prone |
| Retention | Similar data lifespans | Distinct TTL/archival rules |

Practical rule: **keep aggregates as small as possible while still large enough to protect invariants that must hold together**.

## 7. Case Study: Order, Inventory, and Payment

A checkout workflow involves multiple aggregates:

~~~mermaid
flowchart LR
    C["Customer Aggregate"] -. "customerId" .-> O["Order Aggregate"]
    O -. "reservationId" .-> I["Inventory Aggregate"]
    O -. "paymentId" .-> P["Payment Aggregate"]
    O --> R["OrdersByCustomer projection"]
~~~

### 7.1. Order Owns Order Data

`Order` manages items, captured prices, `total`, `status`, `version`, and state-transition rules. `Order` may store `reservationId`/`paymentId` to track workflow progress, without owning all inventory counts or gateway state itself.

### 7.2. Inventory Owns Stock Invariants

`Inventory` keyed by SKU or SKU + warehouse owns `available`, `reserved`, and reservations. Suppose only 5 units remain and two concurrent requests want to hold 4 and 3. There must be an atomically protected conditional operation:

~~~text
reserve(sku, quantity, reservationId):
    if reservationId already processed:
        return priorResult

    atomically if available >= quantity:
        available = available - quantity
        record reservationId and quantity
        return RESERVED

    return INSUFFICIENT_STOCK
~~~

This is pseudocode. If checking/deducting stock and recording the reservation live on two separate records, an appropriate transaction or equivalent model is required. Reading stock and deducting in application code is not concurrency-safe.

### 7.3. Payment Has Its Own Source of State

`Payment` manages captured amounts, refunds, `paymentId` and `refundId`, and gateway statuses. An external payment API does not automatically become part of a NoSQL database transaction. You need idempotency, status queries, and reconciliation when requests time out.

### 7.4. Why Not Merge Everything into One Giant Checkout Aggregate?

Combining `Order`, multi-SKU inventory, and gateway calls can create long transactions, SKU contention, timeouts, and hard recovery if the external system succeeds without returning a response. Keeping local invariants on their owning roots and orchestrating steps is usually far easier to control.

## 8. Saga: Coordinating Across Aggregates

A workflow might look like:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Create order
    PENDING --> RESERVING: Start stock reservation
    RESERVING --> RESERVED: All SKUs reserved
    RESERVING --> CANCELING: Insufficient stock
    RESERVED --> CHARGING: Request payment
    CHARGING --> CONFIRMED: Payment succeeded
    CHARGING --> CANCELING: Payment failed/expired
    CANCELING --> CANCELED: Reservation compensated
    CONFIRMED --> [*]
    CANCELED --> [*]
~~~

This is a conceptual **saga**: each step can commit independently and has a compensating action if a subsequent step fails.

### 8.1. Clearly Defined Intermediate States

A `RESERVING` order is not yet a completed order. A `CANCELING` order may still hold reservations awaiting release. APIs and UIs must reflect intermediate states accurately, never reporting `CONFIRMED` before required conditions are verified.

### 8.2. Retries and Idempotency

A worker may receive `ReserveStock` twice due to a timeout. `Inventory` must recognize `reservationId` to avoid deducting twice. `ReleaseReservation` must also be idempotent to avoid restoring stock twice.

### 8.3. TTL Does Not Automatically Perform Business Compensation

A reservation record whose TTL expires may stop being returned as live data, yet TTL **does not automatically update `Inventory.available`, issue a refund, or transition `Order` to `CANCELED`**. You need timeout workflows, durable state, reconciliation jobs, and safe release operations.

### 8.4. Sagas Do Not Permit Breaking All Invariants

An `Order` may be `PENDING` while `Payment` is incomplete, yet `Inventory` still must never reserve beyond stock during `reserve`. Sagas coordinate across boundaries; they do not replace atomic guarantees at the invariant owner.

## 9. Idempotency, CAS, and Transactional Outbox

An order creation request may commit successfully while the response is lost; the client retries:

~~~text
POST /orders
Idempotency-Key: req-7281

Attempt 1: creates Order O-1042, response times out.
Attempt 2: same key, returns Order O-1042.
~~~

The mapping between **tenantId + idempotencyKey** and the outcome must be protected by uniqueness, conditional inserts, or reliable transactions. Two parallel requests must never both pass a “does not exist yet” check.

| Mechanism | Risk mitigated |
|---|---|
| Idempotency key | Repeated requests creating duplicate business effects |
| Aggregate version/CAS | Multiple writers overwriting stale state |
| Transaction | Group of changes that must commit together |
| Outbox + idempotent consumer | Committing data but losing events, or redelivered messages |

### 9.1. Transactional Outbox

When `Order` is confirmed and `OrdersByCustomer` must be updated:

~~~text
Within the same transaction at the source:
    UPDATE Order status=CONFIRMED
    INSERT Outbox(OrderConfirmed, eventId)
COMMIT

Publisher:
    reads Outbox and emits event

Consumer:
    updates OrdersByCustomer idempotently
~~~

An outbox only guarantees safety if **Order and Outbox lie within the database's true atomic boundary**. A publisher can deliver duplicates if it crashes after publishing before marking progress, so consumers still require idempotency.

## 10. Aggregates and Read Models Serve Two Purposes

An application needs:

~~~text
GET /orders/O-1042
GET /customers/C-21/orders?limit=20
GET /orders?status=PENDING
GET /revenue?month=2026-11
~~~

Do not embed every `Order` into the `Customer` aggregate just to serve a history page. You can maintain:

~~~text
OrdersById:
    key = (tenantId, orderId)
    value = Order Aggregate

OrdersByCustomer:
    partition = (tenantId, customerId, monthBucket)
    sort = (createdAt DESC, orderId)
    value = orderSummary

OrdersByStatus:
    partition = (tenantId, status, timeBucket)
    sort = (updatedAt, orderId)
    value = orderId
~~~

These indexes or projections serve read queries. They do not necessarily have authority to mutate the source `Order` independently.

~~~mermaid
flowchart TD
    CMD["ConfirmOrder command"] --> ROOT["Order Aggregate"]
    ROOT --> SRC[("Authoritative store")]
    SRC --> EVT["Outbox / CDC / event"]
    EVT --> LIST[("OrdersByCustomer")]
    EVT --> STATUS[("OrdersByStatus")]
    Q1["Customer history"] --> LIST
    Q2["Pending orders"] --> STATUS
~~~

This is one direction of **CQRS**: commands and queries have models tailored to their needs. It does not require two separate database engines.

### 10.1. Projections Can Lag

If a new `Order` just committed while `OrdersByCustomer` updates asynchronously, the list may not show the `Order` immediately. That can be projection lag. When users must immediately read their latest state, the application can query the authoritative source or use an appropriate read-your-writes mechanism.

### 10.2. Cost of Read Models

Every projection adds storage, indexes, writes, lag, retries, migrations, and reconciliation. Add one only when the access pattern justifies it. Document its authoritative source, allowed lag, and rebuild capability.

## 11. Aggregates, Partition Keys, and Hotspots

Well-defined aggregate boundaries do not automatically distribute load evenly across nodes.

### 11.1. Hot Inventory SKU

A SKU in a flash sale can receive thousands of reservation requests per second. If every request touches the same `Inventory` record, it becomes a hot key.

Options include:

- Queuing or rate-limiting per SKU.
- Conditional updates with retry/backoff.
- Pre-allocating quota to buckets/shards with mechanisms ensuring total quota does not exceed stock.
- Purchase queues or peak traffic throttling.

You cannot simply split stock arbitrarily across shards and let each shard sell independently without rules protecting the total quantity.

### 11.2. Tenant Key and Aggregate Key

If every `Order` of a tenant lives under a single `tenantId` partition key, a large tenant can create a wide, hot partition. Using a composite key like **tenantId + orderId** or appropriate bucketing spreads load better, at the cost of needing a separate read path for tenant-wide queries.

The logical `Order` aggregate boundary does not change just because you change its physical partition key.

### 11.3. Splitting Data While Keeping a Hot Counter

Extracting `Comment` into separate records keeps `Post` free of an unbounded array. Yet if every comment updates **Post.commentCount**, a viral post still has a hot document. If the product tolerates lagged counts, use a projection or distributed counter. If strict immediate accuracy is mandatory, verify the corresponding write mechanism.

### 11.4. Multi-Region and Conflicts

If two regions mutate the same aggregate under last-write-wins, a valid update can be overwritten. For inventory or balances, choose a single writer, controlled regional quotas, or a coordination protocol with appropriate guarantees. Multi-region does not automatically imply strong global transactions.

## 12. Non-E-Commerce Examples

### 12.1. Hotel Booking

`Reservation` manages booking code, guest, stay dates, and status. The rule against double-booking a room on the same night belongs to the source managing `RoomAvailability` or slot allocation. Two guests seeing an available room in cache must not be treated as two guaranteed reservations.

### 12.2. Digital Wallet

`Account` holds balance rules; `LedgerEntry` is a transaction history that can grow huge. Transferring money between two accounts requires an appropriate transaction or durable workflow with idempotency and reconciliation. Two independent debit-A and credit-B commands are not sufficient to protect the business.

### 12.3. Learning Platform

`Course` holds metadata and chapter structure. `Progress` across millions of learners has an independent write lifecycle and generally should not be embedded in `Course`. `Enrollment`/`Progress` keyed by learner and course is a candidate separate update boundary.

### 12.4. Social Network

`Post` owns content, author, and visibility. `Comments`/`Likes` grow unboundedly and are written by many users, so they are typically separated. A small bounded preview may live on `Post` with explicit update rules.

## 13. Process for Choosing Aggregates for a New Feature

1. **List commands**, e.g., `CreateOrder`, `AddItem`, `ConfirmOrder`, `ReserveStock`, `CapturePayment`.
2. **Write down invariants** and when they must hold, distinguishing immediate rules from allowed lag.
3. **Build a command × data matrix** to find parts that truly change together.
4. **Pick the owner/root** authorized to accept or reject changes.
5. **Check size and lifecycle**, avoiding unbounded arrays, unrelated concurrent writers, and conflicting retention rules.
6. **Map to NoSQL**, choosing documents/items, partition keys, indexes, transactions, and CAS/versioning.
7. **Design cross-aggregate workflows**, specifying intermediate states, timeouts, sagas, idempotency, and compensation.
8. **Create read models if needed**, without expanding aggregates solely because an API reads fields together.
9. **Verify under concurrency and failures**, including retries, duplicates, crashes, and hot keys.
10. **Document re-evaluation triggers**, such as p99 latency, aggregate size, conflict rate, and writer count.

An example decision record:

~~~text
Aggregate: Order
Root: Order
Identity: (tenantId, orderId)
Owned fields: status, items, total, currency, version
References: customerId, sku, reservationId, paymentId

Invariants:
  - total matches items and captured prices
  - state transitions are valid
  - concurrent updates are guarded by version

Storage:
  - one bounded document per Order
  - atomic conditional update

Cross-aggregate workflow:
  - Inventory owns stock invariant
  - Payment owns external payment state
  - saga coordinates reservation and payment

Read model:
  - detail from authoritative Order
  - OrdersByCustomer may lag within accepted SLO

Monitoring:
  - document size, write conflict rate, p99
  - stuck reservations, outbox lag, mismatches
~~~

This is an illustrative model, not a guarantee of any specific NoSQL product. Systems with very large `Order`s, multi-region writes, or multi-item transactions must verify their behavior independently.

## 14. Verifying Boundaries and Invariants

| Scenario | What must be guaranteed |
|---|---|
| Two tabs edit Order version 5 concurrently | No committed update is lost |
| Stock 5; two requests reserve 4 and 3 | Never reserve beyond available stock |
| Create Order then retry with same request key | Do not create a second Order |
| Saga crashes between reserving SKU-A and SKU-B | Can resume or compensate |
| ReleaseReservation called twice | Do not restore stock twice |
| OrdersByCustomer lags by a few seconds | API/UI handles within SLA |
| One SKU/tenant generates most traffic | Detect hotspot and throttle |

Useful metrics include p95/p99/max aggregate size, conflict and retry rates, p99 write latency, per-partition throughput, expired reservations, stuck sagas, outbox lag, and projection mismatches.

## 15. Common Misconceptions

### “One-to-many relationships always embed into the parent”

`OrderItem` can fit inside `Order`, whereas all `Order`s of a `Customer` or millions of `Comment`s on a `Post` usually need separate storage due to size and lifecycle differences.

### “One collection equals one aggregate”

The `Orders` collection can contain millions of `Order` aggregates. An aggregate is a domain boundary, not a table name.

### “Data read together must be written in one transaction”

A `Product` page may read catalog, stock, and reviews together. Their update authority and invariants differ.

### “Atomic updates prevent all lost updates”

Two writers writing stale state can overwrite each other without version/CAS or appropriate concurrency control.

### “NoSQL has no transactions so everything is eventual”

Transaction scope varies by product. Strict invariants must be protected with appropriate write mechanisms.

### “Since multi-document transactions exist, merge all entities”

Large transactions easily increase contention, latency, and retries. Aggregates should follow domain semantics and operational viability.

### “Sagas allow selling into negative stock and compensating later”

Sagas coordinate steps across aggregates; they do not replace `Inventory`'s no-oversell invariant.

### “Idempotency replaces CAS”

Idempotency handles redelivered requests, whereas CAS handles multiple writers updating stale state concurrently.

### “Splitting documents eliminates hotspots”

A counter or SKU can still receive all writes. Inspect secondary write paths and partitions too.

### “Read models can make decisions instead of the source”

Projections can lag. Commands guarding invariants must go through the authoritative owner or an equivalent verified mechanism.

## 16. Practice Exercises

### Exercise 1 — Shopping Cart

A `Cart` has 20 lines, a coupon, subtotal, and total. Two browser tabs edit it concurrently.

Identify the aggregate root, invariants, sensible embedding, versioning mechanism, and why `Product`/`Inventory` do not necessarily belong inside `Cart`.

### Exercise 2 — Flash Sale

`SKU-A` has 5 items left; three customers order 2, 3, and 4.

Describe the invariant owner, conditional `reserve`, `reservationId` against retries, and the risk if each `Order` keeps its own stock copy.

### Exercise 3 — Unbounded Customer Document

A `Customer` document embeds 5 years of `Order`s, `LoginEvent`s, and `Notification`s.

Propose new boundaries, design the query for the 20 most recent `Order`s, and explain effects on hot documents, TTL, and pagination.

### Exercise 4 — Room Booking

Two guests try to book the same room for the same night; reservations have a 10-minute TTL.

Identify the aggregate owning availability, how to prevent double-booking, the expiration workflow, and why TTL does not automatically release the room.

### Exercise 5 — Order Confirmation

An `Order` is `CONFIRMED`, yet `OrdersByCustomer` has not updated due to a consumer failure.

Distinguish source invariants from projection lag, and design outbox/CDC, idempotency, and rebuild handling.

### Exercise 6 — Two Writers

`Order` is at version 10. Service A changes the address, Service B applies a coupon; both read v10.

Describe the lost update, `expectedVersion`, and how to retry based on business intent.

### Exercise 7 — Multi-SKU Saga

An order needs to reserve `SKU-A` and `SKU-B`. Reserving A succeeds, reserving B fails, and the worker crashes before releasing A.

Design durable state, compensation, timeouts, and reconciliation so stock is neither held forever nor released twice.

### Exercise 8 — Multi-Region Inventory

Two regions accept purchases for a finite SKU and occasionally lose connectivity.

Explain last-write-wins risks, compare single-writer vs. per-region quotas, and present the latency/availability tradeoff.

---

**Conclusion:** An aggregate is the boundary where **data and invariants are managed together**. In NoSQL, start from commands and business rules, then select documents/items, transactions, version/CAS, partition keys, and read paths accordingly. An aggregate should be tight enough to protect mutations requiring atomicity, yet small enough to avoid unbounded growth and contention. When a workflow must span multiple aggregates, rely on durable state, idempotency, and controlled recovery rather than assuming all related entities belong to a single transaction.
