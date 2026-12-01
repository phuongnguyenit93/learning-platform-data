# Business Invariants and Data Conditions That Must Always Hold

NoSQL data design is not only about choosing how to store documents, keys, or partitions for fast queries. A system must also protect the conditions that the business **must never allow to be violated**: non-negative inventory when finalizing a sale; a seat cannot be sold to two people for the same showtime; an order's total matches its line items; a payment transaction is not applied twice; a user cannot modify data belonging to another organization.

These conditions are called **business invariants**. They are a critical input for deciding **which groups of data need to share an update boundary**, which write operations must be conditional, when a transaction is needed, and when asynchronous processing is acceptable.

This lesson uses an e-commerce and reservation system as its running example. The illustrative commands are primarily based on MongoDB, followed by comparisons with Redis, DynamoDB, and Cassandra. The goal is not to memorize the syntax of each engine, but to trace the path from **business rule → data condition → protection scope → correct write operation under contention → evidence to verify the outcome**.

## 1. An Invariant Is Not Just “Valid Data”

An **invariant** is a predicate that must hold true across all system states recognized by the business as valid. An invariant may apply to a single field, multiple fields within one record, or multiple entities and operations.

For example:

| Business statement | Expressed as a data condition |
|---|---|
| Do not sell beyond available stock | **availableStock ≥ 0** after every valid reserve/deduct operation |
| A line item must have a positive quantity | **quantity > 0** |
| Order total matches finalized data | **orderTotal = Σ(quantity × unitPriceAtPurchase)**, after applying published tax/discount rules |
| No two confirmed tickets for the same seat and showtime | For each **(showId, seatId)**, at most one **active claim** per status rules |
| A payment request key must not be processed twice | One **idempotencyKey** maps to only one deterministic business outcome |
| A cancelled order must not be confirmed | State transitions must lie within the valid edge set of the state machine |
| Users only modify data of authorized tenants | All mutations must be tied to an authenticated **tenantId** and permissions |

Conversely, **“the homepage must load within 200 ms”** is a performance requirement, not a data invariant. **“Dashboard counts update within 30 seconds”** is a freshness and operational requirement; it may allow read views to temporarily differ from the primary source.

To turn an ambiguous statement into an implementable contract, ask:

1. **What is the exact condition?** What currency units, bounds, thresholds, statuses, and exceptions exist?
2. **What scope must hold together?** One field, one document, one key, or a set of entities?
3. **When must the condition hold?** Before acknowledging the write, before returning a success response, or within an allowed synchronization window?
4. **Who can break the condition?** Two concurrent requests, retries, late-arriving event consumers, TTL jobs, or manual edits?
5. **What happens on partial failure?** Leave data unchanged, roll back, record an in-progress state, or run compensation?
6. **How is it measured and verified?** Which data state proves the operation protected the condition?

An invariant written only in documentation without being tied to an **enforcement point** and a **verification method** is not enough to protect the system.

## 2. Distinguishing Immediate Invariants from Eventually Convergent Outcomes

In distributed systems, not all derived data needs to update simultaneously. Therefore, the word **“always”** must be understood within the state scope the system guarantees, rather than implying that every replica, cache, and UI screen sees an update in the exact same millisecond.

| Condition type | Example | Required business guarantee |
|---|---|---|
| **Hard invariant** | Do not create two active seat claims for the same seat | Conflicting operations must never both be acknowledged as succeeded |
| **Intra-aggregate invariant** | An order's total and finalized line items are consistent | An operation mutating an aggregate must never leave a half-finalized state as valid |
| **State-transition invariant** | CANCELLED never transitions directly to PAID | Only defined state-transition edges are allowed |
| **Eventual consistency objective** | Order count dashboard updates from events | May lag within a defined window and must have a recovery mechanism |
| **Temporal rule** | Reservation expires after 10 minutes if unpaid | Must define expiration timestamp, read behavior, and cleanup job |
| **Security condition** | A user cannot view another tenant's orders | Enforced on every read/write path, regardless of whether data has synced |

For example, a new order is finalized and saved in the primary source, while the total-order dashboard shows the old count for a few seconds. If the product allows up to 30 seconds of dashboard lag, that is not necessarily a violation. By contrast, an API returning **“seat booked successfully”** to two people for the same seat violates the business rule right at the confirmation step.

Do not state “all data must be immediately consistent” when the business only requires a few unbreakable conditions. **Classify each condition** to pick the right mechanism, avoiding the cost of system-wide transactions or synchronization where they are unnecessary.

## 3. Running Example: Placing an Order from Product Inventory

Suppose a system sells product **BOOK-01**, with an initial available stock of **5 copies**. Two customers simultaneously order **4 copies** each. The business requires:

- Do not confirm sales exceeding fulfillable stock.
- Each order has one ID and a set of finalized line items.
- Do not double-charge or double-apply payment when the payment gateway resends a webhook.
- A cancellation must release stock/refund according to policy, never twice.
- The order total is computed from the locked-in unit price and does not change if the catalog price increases later.

One way to partition data by **rule ownership**:

~~~text
products / catalog
  productId, title, currentPrice

inventory
  productId, availableStock

orders
  orderId, customerId, items[], orderTotal, status

payments / paymentEvents
  providerEventId, orderId, amount, status

read models
  dashboardCount, recentOrders, searchIndex...
~~~

These groups are related, but **not every field belongs in the same document**. An order owns a snapshot of its line items; inventory belongs to a product and is shared across many orders; payment has its own event identifier; the dashboard is derived data.

~~~mermaid
flowchart TD
    A["Business rule"] --> B["Identify invariant"]
    B --> C{"Does invariant lie within one data unit?"}
    C -->|Yes| D["Design atomic update/conditional write on that unit"]
    C -->|No| E["Transaction, reservation, or multi-step workflow"]
    D --> F["Handle concurrent requests and retries"]
    E --> F
    F --> G["Verify state + partial failures"]
    G --> H["Add operational observability"]
~~~

Guiding rule: **fields that together form an invariant should generally live close together so they can be checked and updated within a sufficiently strong boundary**. However, if entities are widely shared, grow unboundedly, or have independent lifecycles, embedding them in a single record can cause more problems than it solves.

## 4. Expressing Invariants as Formulas and States

Some invariants can be expressed mathematically:

### 4.1. Value Constraints

\[
\text{quantity}_i \in \mathbb{Z},\quad \text{quantity}_i > 0
\]

\[
\text{availableStock} \in \mathbb{Z},\quad \text{availableStock} \ge 0
\]

Quantity must be a positive integer when creating a line item. If the UI allows entering **1.5 copies**, silently truncating it to 1 without notice can break business semantics. Rounding rules or units of measure must be defined before validating data.

### 4.2. Multi-Field Constraints

For an order without taxes/fees/discounts in a simple example:

\[
\text{orderTotal}
=\sum_{i=1}^{n}\text{quantity}_i\cdot\text{unitPriceAtPurchase}_i
\]

If taxes, shipping fees, promotions, or rounding rules apply, the formula must state every component explicitly. Do not represent monetary amounts as binary floating-point numbers and expect exact decimal arithmetic everywhere; use the **smallest currency unit as an integer** or a decimal type appropriate for the currency.

### 4.3. Uniqueness Constraints

For a seat in a showtime:

\[
\forall\,(\text{showId}, \text{seatId}):
\quad\#(\text{activeClaims})\le 1
\]

This condition applies across **all concurrent seat-booking operations**. It cannot be checked only in the memory of a single API instance.

### 4.4. State-Transition Constraints

Example:

~~~mermaid
flowchart LR
    A["CREATED"] -->|"stock reserved"| B["RESERVED"]
    B -->|"valid payment"| C["PAID"]
    A -->|"cancel"| D["CANCELLED"]
    B -->|"expired/cancel"| D
    C -->|"refund flow"| E["REFUND_PENDING"]
    E -->|"completed"| F["REFUNDED"]
~~~

The valid edges are part of the business contract. This example has **no** direct edge from **CANCELLED → PAID**. If a payment webhook arrives after cancellation, the system must have a resolution path such as rejecting the application, issuing a refund, or routing to an exception workflow; it must never arbitrarily write **PAID** just because an event arrived.

There is no universal state machine for every product. With physical goods, shipping and refunds may have separate states; with digital content, granting access follows different conditions.

## 5. Determining Data Group Boundaries from Invariants

Suppose an order has 2 line items:

~~~javascript
{
  _id: "order-101",
  tenantId: "shop-a",
  customerId: "customer-17",
  status: "CREATED",
  currency: "VND",
  items: [
    {
      sku: "BOOK-01",
      quantity: 2,
      unitPriceAtPurchase: 80000
    },
    {
      sku: "PEN-02",
      quantity: 1,
      unitPriceAtPurchase: 100000
    }
  ],
  orderTotal: 260000
}
~~~

The set **items + orderTotal + currency + status** describes one order; users typically read them together and several rules must stay consistent when finalizing an order. For orders with a small, well-bounded number of line items, a **MongoDB document** is a reasonable candidate.

If `orderTotal` lived in document A while `items` were written across documents B/C and the API allowed displaying the order as finalized before all three writes completed, the data could become inconsistent. Grouping an order's data into a single document reduces the coordination needed for the order's internal invariants.

However, **availableStock** should not be embedded in the order, because one SKU is shared across many orders. If each order stored a copy of stock and decremented it independently, the copies would diverge and there would be no source of truth to prevent overselling.

| Data group | Primary invariant | Candidate boundary |
|---|---|---|
| Line items and order total | Finalized values of an order must match | One order document if size permits |
| Stock of a SKU | Do not decrement available below 0 | One conditionally updated inventory record |
| Course enrollment | Do not create two active relationships for one pair | Unique key/index on enrollment |
| A seat in a showtime | At most one active claim | Seat claim keyed by (showId, seatId) with unique key |
| Processing a payment event | One provider event takes effect once | Event/inbox/idempotency record with unique ID |
| Total orders on dashboard | Reflects order source within allowed lag | Read model with reconciliation and replay |

**A business domain may require multiple boundaries.** Good aggregate design finds the **smallest scope strong enough to protect the invariant**, rather than merging the entire system into one “mega-aggregate”.

## 6. Checks in the API, Schema, and Database Are Different Layers

Validation in the API helps return clear errors:

~~~javascript
function validateOrderInput(items) {
  if (!Array.isArray(items) || items.length === 0) {
    throw new Error("Order must have at least one item");
  }

  for (const item of items) {
    if (!Number.isSafeInteger(item.quantity) || item.quantity <= 0) {
      throw new Error("Quantity must be a positive safe integer");
    }
  }
}
~~~

This is application-level validation; it does not stop other writers from writing invalid data if they bypass the same rule. The database can provide data-type validation, unique keys, or update conditions to form a **shared protection layer**.

Example of a MongoDB schema validator to block inventory documents with negative or non-integer stock according to a schema:

~~~javascript
db.createCollection("inventory", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["sku", "availableStock"],
      properties: {
        sku: { bsonType: "string" },
        availableStock: {
          bsonType: ["int", "long"],
          minimum: 0
        }
      }
    }
  },
  validationAction: "error"
});
~~~

Validators reject malformed documents on write, but they do not solve **two requests both reading stock = 5 and both trying to subtract 4**. Static data constraints and concurrency control are two distinct problems.

Nor should you assume a JSON Schema validator can compute arbitrary cross-array formulas or guard all payment logic. For the invariant **orderTotal = sum of line items**, the application must compute and verify according to business rules, and choose write operations/transactions strong enough to persist them consistently.

## 7. Write Contention: Read-Then-Write Can Violate Invariants

Suppose initial stock is 5:

~~~text
Stock BOOK-01 = 5

Request A: reads 5; customer wants 4
Request B: reads 5; customer wants 4

A: checks 5 >= 4 -> true
B: checks 5 >= 4 -> true

A: writes decrement stock by 4
B: writes decrement stock by 4
~~~

If both writes are accepted without an atomic check against the latest state, the system could sell 8 copies when only 5 exist. If computed values are overwritten directly from memory, a **lost update** can also occur: both requests write new stock = 1, making the inventory record look valid while confirmed orders exceed fulfillable supply.

**The invariant enforcement point must live inside the contended write operation**, not merely in a prior check query.

### MongoDB: Conditional Update on a Single Inventory Document

Suppose the **inventory** collection stores:

~~~javascript
{
  _id: "BOOK-01",
  tenantId: "shop-a",
  availableStock: 5
}
~~~

To reserve 4 copies, include **availableStock ≥ 4** directly in the update filter:

~~~javascript
const requestedQuantity = 4;

const result = db.inventory.findOneAndUpdate(
  {
    _id: "BOOK-01",
    tenantId: "shop-a",
    availableStock: { $gte: requestedQuantity }
  },
  {
    $inc: { availableStock: -requestedQuantity }
  },
  {
    returnDocument: "after"
  }
);

if (result === null) {
  print("Insufficient stock, or record does not exist/wrong tenant");
} else {
  print("Available stock after update:", result.availableStock);
}
~~~

The command illustrates **mongosh**. Starting at 5, the first request succeeds and leaves 1. The second request asking to reserve 4 no longer satisfies the condition, so **it is not deducted**. Correctness here comes from **evaluating the filter and applying the update atomically on the same document**, not from a preceding GET.

You must still validate that **requestedQuantity** is a positive integer within a valid range. If quantity were -4 and the app failed to check it, **$inc: {availableStock: 4}** would increase stock — violating business intent.

**Note:** this example only protects stock for a single SKU. Multi-SKU orders need coordination across multiple inventory records; you must also record who reserved stock, for which order, and ensure retries do not deduct stock multiple times.

## 8. Uniqueness Must Withstand Two Concurrent Requests

Suppose two concurrent requests try to create an enrollment for the tuple **(tenantId, studentId, courseId)**. The pattern:

~~~text
findOne -> does not exist
insertOne -> create enrollment
~~~

is insufficient if both requests run **findOne** before either inserts.

A MongoDB unique compound index protects the invariant:

~~~javascript
db.enrollments.createIndex(
  { tenantId: 1, studentId: 1, courseId: 1 },
  { unique: true, name: "uniq_enrollment_pair" }
);
~~~

When two writers insert the same key tuple, only one document is allowed by the unique index constraint. The other writer must handle the duplicate key error based on business rules: it may return “already enrolled”, or report a conflict if the existing enrollment's status/attributes differ from the request's intent.

**A unique index does not replace other checks**: it does not prove that the student or course exists, does not verify that the two referenced objects belong to the same tenant, and does not check whether enrollment for the course is still open.

### When Uniqueness Applies Only to Certain States

For movie seats, suppose we need to prevent two **active claims** while keeping a history of cancelled claims. One option is an **activeSeatClaims** collection holding only active held/confirmed claims, while history is stored elsewhere.

~~~javascript
db.activeSeatClaims.createIndex(
  { showId: 1, seatId: 1 },
  { unique: true, name: "uniq_active_seat" }
);
~~~

Sample document:

~~~javascript
{
  _id: "claim-009",
  showId: "show-71",
  seatId: "A12",
  customerId: "customer-17",
  status: "HELD",
  expiresAt: ISODate("2026-11-14T09:10:00Z")
}
~~~

Booking a seat uses **insert** (or an equivalent conditional operation); the unique index guards each **showId + seatId** pair. When a claim expires, a **conditional reclamation process** is needed to release the seat safely. Never assume a **TTL index** deletes a claim at the exact second it expires, because TTL cleanup runs asynchronously; the booking path must handle expired states with concurrency protection.

If the business defines different transition permissions for **HELD** and **CONFIRMED**, the update logic must reflect that. Keeping history outside the active collection also requires careful design of write ordering, idempotency, and reconciliation so failed operations do not leave a gap allowing two active claims.

## 9. State-Transition Invariants: Rejecting Out-of-Order Events

In distributed systems, events may be redelivered or arrive late. Suppose an order is already **CANCELLED**, but a consumer receives a **PAID** payment event emitted before cancellation.

An unconditional update:

~~~javascript
db.orders.updateOne(
  { _id: "order-101" },
  { $set: { status: "PAID" } }
);
~~~

can flip a cancelled order back to PAID without passing business rules.

Replace it with a conditional update:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-101",
    tenantId: "shop-a",
    status: "RESERVED"
  },
  {
    $set: {
      status: "PAID",
      paidAt: ISODate("2026-11-14T09:05:00Z")
    }
  }
);
~~~

If the order is no longer **RESERVED**, **matchedCount = 0** and no state transition occurs. The business layer must distinguish:

- Order is already **PAID** from the same prior event: treat retry idempotently.
- Order is **CANCELLED**: may require issuing a refund or exception handling.
- Order does not exist or belongs to another tenant: data/authorization error.
- Status is something other than **RESERVED**: potential workflow anomaly.

A single filter alone cannot distinguish every cause; you may need to read the current state after a failed conditional write and handle it according to the contract.

### Why Should State and Event ID Be Protected Together?

If a webhook is received twice, writing **status: "PAID"** a second time might not change the status, yet side effects like **awarding loyalty points**, **issuing tickets**, or **triggering shipment** could still run twice. You need a rule ensuring **one valid event produces only one business effect**, not just that “the final status looks right”.

## 10. Idempotency: Repeated Requests Must Not Produce Duplicate Effects

A network timeout can occur after the database commits but before the client receives the response. The client has good reason to retry. If every retry creates a new order, totals or inventory can be double-counted.

An **idempotency key** identifies a single *business intent*; repeated deliveries of the same intent must be recognized.

~~~text
POST /orders
Idempotency-Key: checkout-req-123

Attempt 1:
  server commits order but response is lost

Attempt 2:
  client retries with same idempotency key
  -> system returns previous result / current state
  -> does not create another order
~~~

You can use a dedicated requests collection or a unique key on the order:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, checkoutRequestId: 1 },
  { unique: true, name: "uniq_checkout_request" }
);
~~~

For a **checkout-req-123** request, at most one order can carry **(tenantId, checkoutRequestId)**. Upon a duplicate key error, you should not blindly return “success” if the retry payload differs from the first attempt; compare a payload fingerprint/key attributes or reject reusing the key for a different intent.

A unique constraint is only one piece. If creating an order also deducts inventory, initiates payment, and emits events, you must ensure **idempotency across each side effect** or coordinate the entire flow. Never just attach a request ID to the API and assume all downstream side effects are safe.

An inbox design for webhooks can store a unique **providerEventId** along with a processing status. If a consumer crashes between recording “received” and applying the effect, you need status/transaction/retry mechanisms so the event is not dropped. **Mark DONE** only after the required effect has actually completed.

## 11. Multi-Document Transactions: When a Single Boundary Is Not Enough

Suppose the business requires **deducting stock and creating the order** to succeed together or not be confirmed as succeeded. Because these live in two documents, a separate conditional inventory update and order insert can fail partially:

~~~text
Stock deduction succeeds
        |
        v
Order creation fails due to network error or duplicate key
        |
        v
Stock is held without a corresponding order
~~~

If atomicity across writes within a MongoDB deployment that supports transactions is required, you can use a multi-document transaction. Example using the **Node.js MongoDB driver**, simplified to illustrate the mechanism:

~~~javascript
const session = client.startSession();

try {
  await session.withTransaction(async () => {
    const inventory = client.db("shop").collection("inventory");
    const orders = client.db("shop").collection("orders");

    const result = await inventory.updateOne(
      {
        _id: "BOOK-01",
        tenantId: "shop-a",
        availableStock: { $gte: 4 }
      },
      { $inc: { availableStock: -4 } },
      { session }
    );

    if (result.modifiedCount !== 1) {
      throw new Error("INSUFFICIENT_STOCK");
    }

    await orders.insertOne(
      {
        _id: "order-101",
        tenantId: "shop-a",
        checkoutRequestId: "checkout-req-123",
        status: "RESERVED",
        items: [{ sku: "BOOK-01", quantity: 4, unitPriceAtPurchase: 80000 }],
        orderTotal: 320000
      },
      { session }
    );
  });
} finally {
  await session.endSession();
}
~~~

This illustrates the **transaction structure**, not a complete production endpoint: beforehand, you must validate inputs, permissions, prices, SKUs, and compute totals. Transactions require an appropriate MongoDB deployment, proper write/read concern settings, handling of retryable errors, and handling of unknown commit outcomes due to network issues. Multi-SKU transactions must also account for limits, write contention, and potential deadlocks/write conflicts.

**Never place external payment gateway calls inside a DB transaction assuming they will roll back with the database.** A transaction only coordinates operations supported by that database; an HTTP call that already charged a card will not automatically undo itself when the database transaction aborts.

Transactions also do not replace unique constraints or state checks: concurrent workflows still require proper predicates and keys to protect invariants.

## 12. Spanning Multiple Services: Reservations and Compensation

A complete checkout flow may involve an inventory service, an order service, and a payment provider. No simple transaction spans all of those independent systems.

A **workflow/saga** may proceed through these steps:

~~~mermaid
flowchart TD
    A["Receive checkout request with idempotency key"] --> B["Create order PENDING"]
    B --> C["Conditionally reserve stock"]
    C -->|"Success"| D["Send idempotent payment request"]
    C -->|"Insufficient stock"| X["Cancel order, return error"]
    D -->|"Payment succeeded"| E["Transition order to PAID"]
    D -->|"Confirmed failure"| F["Release reservation"]
    F --> G["Transition order to CANCELLED"]
    D -->|"Timeout/unknown outcome"| H["Reconcile payment status"]
    H --> D
~~~

This is a conceptual diagram: **do not retry charging indefinitely** without knowing whether the previous call succeeded. You need a transaction identifier at the payment provider, a way to query its status, and a clear compensation/refund policy.

Cross-service invariants must be translated into **conditions at every step**:

| Step | Condition to protect | Candidate mechanism |
|---|---|---|
| Create order | Do not create two orders for one checkoutRequestId | Unique key, idempotent create |
| Reserve stock | Do not reserve beyond stock; one order never reserves twice | Conditional update and unique reservationId |
| Payment | One payment intent is never charged twice | Provider idempotency key, reconciliation |
| Confirm order | Transition to PAID only when payment is truly valid | Conditional state transition |
| Cancel/release | Do not restore stock twice | Reservation state and idempotent release |
| Read model | Eventually reflects valid orders | Event replay, dedup, reconciliation |

Inventory can track **available**, **reserved**, and **committed**. However, an invariant relating these fields is only meaningful if data sources and quantity transitions are clearly defined. For example:

\[
\text{physicalStock}
=\text{available}+\text{reserved}+\text{allocated}
\]

holds **only when** the business defines those exact states, there is no damaged or incoming stock excluded from the model, and every movement follows the model. Do not copy this formula blindly while ignoring stock adjustments, restocking, returns, or other states.

### Why Does a Workflow Need Durable State?

If a service crashes after reserving stock but before calling payment, the system must know which **reservationId** is pending, who owns it, when the hold expires, and what the next step is. An in-memory local variable is not enough. You can persist saga state, use an outbox/events, and run sweeper jobs for stalled workflows to retry or compensate safely.

When you need to persist data and emit an event for the same business decision, the **transactional outbox** pattern is one option: write the source state change and an outbox record in the same database transaction, then have a worker publish the event and consumers process it idempotently. An outbox does not guarantee exactly-once delivery to every consumer; it provides a foundation so **events are not lost due to a failure between committing data and publishing**, when implemented and operated properly.

## 13. Comparing Invariant Protection Across NoSQL Systems

Do not assume from the name **NoSQL** that every system lacks transactions, or that all only provide eventual consistency. Mechanisms vary by engine, data model, deployment topology, and configuration.

| System | Invariant-related mechanisms | Suitable examples | Limits to read carefully |
|---|---|---|---|
| **MongoDB** | Atomic single-document writes, unique indexes, conditional updates, multi-document transactions | Preventing negative stock on one SKU, blocking duplicate enrollments, grouping an order | Multi-document transactions carry overhead; cross-service checks remain application-managed |
| **Redis** | Atomic key commands, transactions/Lua scripts/Functions, and optimistic locking | Counters, quota limits, or slot holds within key scope | Consecutive commands are not automatically a transaction; Redis Cluster restricts multi-key operations |
| **DynamoDB** | Conditional writes, version checks/optimistic locking, TransactWriteItems within supported limits | Preventing negative stock per item, blocking duplicate writes, transactional multi-item writes | Hot partitions, transaction limits, retries, and consistency of read paths |
| **Cassandra** | Conditional statements/LWT when compare-and-set is needed within supported scope | A state key transitioning only while holding the expected value | LWT adds round trips/cost; batches are generally not equivalent to broad ACID transactions |
| **Other Document/Key–Value stores** | Depends on the product's API, transaction/index/consistency guarantees | Constraints scoped to the storage unit | Do not infer capabilities merely from labels like “document” or “wide-column” |

### DynamoDB: Conditions Directly Inside UpdateItem

At the expression level, a stock deduction can use:

~~~text
Key:
  PK = "PRODUCT#BOOK-01"

UpdateExpression:
  SET availableStock = availableStock - :qty

ConditionExpression:
  attribute_exists(PK) AND availableStock >= :qty

ExpressionAttributeValues:
  :qty = 4
~~~

This is an **expression pattern** for `UpdateItem`; real API calls must supply attribute types and parameter structures matching your SDK/DynamoDB API. If the condition fails, the operation is rejected by conditional write enforcement and stock is not deducted. When multiple items must be written together, evaluate the transaction API and its limits rather than chaining two independent `UpdateItem` calls.

### Redis: Check and Decrement in a Single Script

If a SKU's inventory lives in an integer Redis String, a Lua script can check and decrement within a single execution unit:

~~~lua
-- KEYS[1]: key holding availableStock for a SKU
-- ARGV[1]: quantity to reserve, positive integer
local current = tonumber(redis.call('GET', KEYS[1]))
local quantity = tonumber(ARGV[1])

if not current or not quantity or quantity <= 0 or quantity % 1 ~= 0 then
  return {err = 'INVALID_STOCK_OR_QUANTITY'}
end

if current < quantity then
  return 0
end

redis.call('DECRBY', KEYS[1], quantity)
return 1
~~~

The script avoids a separate read–write gap on that key. You still need to account for numeric bounds, byte-string-to-integer conversion, persistence, retries, and synchronization with orders. A Redis script **does not automatically protect an inventory record in another database** or an external payment provider.

### Cassandra: Compare-and-Set Using LWT

For a table holding inventory for a SKU, you can use a **lightweight transaction (LWT)** against an expected value:

~~~sql
-- CQL illustration: inventory_by_sku has primary key (sku)
-- Application previously read available_stock = 10
UPDATE inventory_by_sku
SET available_stock = 6
WHERE sku = 'BOOK-01'
IF available_stock = 10;
~~~

If another write changed **available_stock** after the read, the **IF** condition fails and the application must re-read and decide whether to retry. This is an **optimistic compare-and-set** model, not an atomic `available_stock = available_stock - 4` arithmetic update in standard CQL. Measure LWT cost and manage contention when a SKU becomes extremely hot.

The pattern above illustrates protecting state for **a single key**, not using an `IF` clause to perform atomic transactions across thousands of SKUs or external services.

## 14. Do Not Confuse “Consistent Reads” with “Invariant-Protecting Writes”

Suppose two clients both read stock = 5. Even if each read returns the latest state at the **time of the read**, both can still read 5 before either writes. If they then issue unconditional writes, the race condition still exists.

Therefore:

- **Strongly consistent reads** do not replace **conditional updates** when data can change between read and write.
- **Version checks / compare-and-set** detect that a value changed in the meantime.
- **Unique constraints** protect uniqueness even when multiple writers each believe they are first.
- **Transaction isolation** must be strong enough for the specific invariant; do not assume every transaction is immune to all forms of write skew.
- **Idempotency** handles repeated delivery of the same intent, not quantity or permission checks.

A **write skew** example: two staff members are on call; policy requires at least one person on call at all times. Two transactions both read “A and B are both on call”, then transaction 1 turns off A's status and transaction 2 turns off B's status. If the system allows both to commit independently without detecting the conflict, the result is **nobody on call**.

This shows: when an invariant depends on a **set of records**, even if each transaction updates a distinct record, you still need appropriate synchronization, locking, constraints, serializable coordination, or **data redesign so a single control point** protects the condition. You cannot just validate each record after writing.

## 15. Cross-Object Conditions Must Be Anchored to a Control Key

An invariant can often be turned into a question about the **control key**:

| Invariant | Candidate control key / point | Risk when scope is wrong |
|---|---|---|
| No two claims for the same seat | (showId, seatId) | Duplicate claims created in two documents |
| Do not exceed a SKU's stock | (tenantId, sku) | Multiple orders over-deduct the total |
| Unique username/email within a tenant | (tenantId, normalizedEmail) | Duplicates from casing, bad normalization, or concurrent updates |
| No duplicate payment for one provider event | (provider, providerEventId) | One event credits money/points twice |
| At most one active membership per pair | (tenantId, groupId, userId) | Two active records appear for one pair |
| Per-tenant resource quota | (tenantId, quotaPeriod) | Requests across nodes collectively exceed quota |

Choosing a key requires considering both **sharing degree** and **load distribution**. A centralized per-tenant quota counter makes enforcing the limit easy, but a very large tenant can create a **hot key**. Sharding the counter reduces the hotspot, at the cost of making global tenant limits harder to enforce immediately. If a hard quota must never be exceeded, you must design sub-quota allocation to shards, reservations, or a suitable control point rather than summing shards in the background and hoping the total stays under the cap.

### Identifier Normalization Issues

A “unique email” constraint must specify how emails are compared: Unicode normalization, whitespace, case sensitivity, and address/tenant-specific policies. If the same user registers **A@example.com** and **a@example.com**, the system must apply the approved comparison rules; a database unique index on raw strings may not reflect the business definition.

Do not arbitrarily strip diacritics, drop characters, or mutate email addresses; normalization must follow product requirements and appropriate standards to avoid merging two genuinely distinct identities.

## 16. Referential Relationships and Data Integrity Invariants

Document databases can store **order.customerId** and **enrollment.courseId** without automatically enforcing foreign keys. A referenced ID might point to a deleted record or one belonging to another tenant.

Invariants to clarify:

- Which customer must a valid order belong to? If the customer is deleted, must the order be retained under document-retention rules?
- Must an enrollment point to a course and student within the same tenant?
- Is creating an enrollment allowed while the course is **CLOSED**?
- When deleting a course, should remaining relationships be blocked, deleted, transitioned, or preserved as snapshots?

A “course exists” check before inserting an enrollment can **race** with deleting the course. If creating relationships to an entity being deleted must be forbidden, creation and deletion workflows must coordinate via state or sufficiently strong transactions.

A common modeling approach is adding a **lifecycle state** on the shared entity:

~~~text
OPEN -> CLOSING -> CLOSED -> DELETING
~~~

During **CLOSING/DELETING**, relationship creation paths reject new writes. A cleanup job can process relationships in batches with checkpoints and reconciliation. This is a design choice, not an automatic foreign-key mechanism built into every NoSQL database.

**Do not treat a missing $lookup match as a reason to silently omit a broken relationship from operational reports.** If the business requires referential integrity, you need a way to detect and handle orphans.

## 17. TTL and Expiration Limits: Logical Time Differs from Physical Cleanup

A 10-minute seat hold reservation might look like:

~~~javascript
{
  _id: "hold-901",
  showId: "show-71",
  seatId: "A12",
  status: "HELD",
  expiresAt: ISODate("2026-11-14T09:10:00Z")
}
~~~

The business invariant is that **an expired hold must never be used to confirm a purchase**, and two new claims must never simultaneously occupy the seat. This rule belongs **directly on the read/write path**, not solely to a physical TTL cleanup job.

NoSQL engines typically run TTL cleanup asynchronously. Therefore:

1. When reading a hold, compare **expiresAt** against a trusted clock per policy.
2. When confirming a purchase, perform a **conditional write**: matching ID, still-valid status, and not yet expired.
3. When releasing a seat, handle the case safely if the customer extended the hold or already paid; a delayed cleanup job must not delete a new claim by confusing IDs.
4. If TTL deletion would erase required business history, separate active state storage from historical records per policy.

A job that “deletes all overdue holds” without checking version/status at write time can accidentally delete a reservation that was just renewed. **Expiration time is part of the predicate**, not just a storage setting.

## 18. Replicas, Caches, and Read Models: Which Conditions Must Hold Where?

Suppose an order transitions to **PAID**, then emits events to update:

~~~text
orders (primary source)
   |
   +--> customer_recent_orders
   +--> sales_dashboard
   +--> search_index
   +--> notification_service
~~~

Derived systems may update at different times. You must define:

**Hard invariant at the primary source:** Cannot transition to PAID from a forbidden state; one payment event must not produce duplicate effects.

**Read model conditions:** The dashboard eventually reflects the primary source within allowed lag; consumers must not double-count events on retry.

**Cache conditions:** The API must never leak another tenant's data; when access is revoked or deleted, a cache must not keep permitting unauthorized access just because a stale copy still exists.

For derived data, include:

- **Version or sequence** to detect out-of-order updates.
- **Event ID** to deduplicate redelivered events.
- **Checkpoints** to resume after failures.
- **Rebuild/backfill** from the primary source when needed.
- **Lag metrics** to detect delays exceeding the SLA/contract.
- **Reconciliation** to compare primary and derived states.

Do not claim “eventual consistency will fix itself eventually” without retry/rebuild paths and drift-detection metrics. **Convergence** must be a designed and operated property, not a hope.

## 19. Both Invariants and Authorization Must Be Enforced on the Write Path

In a multi-tenant system, a request might pass a valid **orderId** belonging to a different organization. Querying only by ID:

~~~javascript
db.orders.updateOne(
  { _id: "order-101" },
  { $set: { status: "CANCELLED" } }
);
~~~

leaves the filter unconstrained by tenant scope. A proper application authenticates the caller, checks permissions, and scopes conditions by tenant/subject as designed:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-101",
    tenantId: "shop-a",
    customerId: "customer-17",
    status: "CREATED"
  },
  {
    $set: { status: "CANCELLED" }
  }
);
~~~

**tenantId** and **customerId** must come from trusted authentication/authorization context or be verified reliably, never trusted verbatim from client-supplied fields. If the backend has multiple roles (customer, staff, admin), conditions and permissions vary by operation.

A per-tenant unique constraint must also choose an appropriately scoped key, such as **(tenantId, normalizedUsername)**; avoid accidentally imposing a global constraint if independent tenants are allowed to reuse the same name.

## 20. Protecting Invariants as Data Grows and Is Partitioned

Early on, a small store can update stock on one document with low latency. When thousands of requests per second buy a popular SKU simultaneously, that inventory document/key can become a **hotspot**.

Splitting stock across multiple shards appears to raise throughput:

~~~text
SKU BOOK-01:
  shard-1.available = 3
  shard-2.available = 2
  shard-3.available = 0

Total available = 5
~~~

However, the invariant “non-negative total” now depends on multiple shards. If two requests read the total from different snapshots and deduct from different shards, the system can exceed stock unless there are allocation rules, reservations, or limit controls.

Options typically considered:

- **Keep a single coordination point per SKU** when correctness outweighs extreme throughput.
- **Pre-allocate quota/stock** to each shard, allowing each shard to sell only within its allocated share.
- **Time-bounded reservations with IDs** to distinguish held, finalized, and released stock.
- **Adjust the source of truth** on restocks/returns and reconcile against physical inventory.
- **Handle resource exhaustion** via backpressure/rate limiting rather than breaking invariants for speed.

No scaling solution is allowed to silently redefine “sale succeeded” if the product still promises zero overselling.

In Cassandra, grouping multiple rows into the same partition serves key-based queries, but **does not automatically turn invariants across those rows into an atomic transaction like a MongoDB document**. In DynamoDB, placing multiple items under the same partition key also **does not** turn separate `UpdateItem` calls into a multi-item transaction. Query boundaries and transactional guarantee boundaries must be evaluated separately.

## 21. Detecting Violations, Reconciliation, and Observing Invariants

Not every invariant can be guarded by an index alone. Conditions spanning multiple systems require continuous observability.

| Invariant / condition | Evidence at operation time | Operational check |
|---|---|---|
| availableStock non-negative | Conditional update succeeds/fails based on requested quantity | Count negative-stock records; track conflict or out-of-stock rate |
| One active seat claim | Unique key blocks duplicate inserts | Query for multiple claims on the same seat if legacy data exists |
| Order total matches line items | Build and finalize order per contract | Reconcile totals/currencies/discounts across orders |
| One event applied once | Unique providerEventId or idempotencyKey | Count duplicate events, inspect inbox/outbox states |
| No invalid states | Conditional state-machine transitions | Detect stuck orders or transitions without valid events |
| No unapproved orphan references | Input validation / coordinated writes | Job finding enrollments pointing to non-existent courses |
| Read model convergence | Consumer checkpoints/versions | Lag, count discrepancies vs. primary, replay capability |
| No cross-tenant access | Auth checks and tenant-scoped filters | Denied-access logs, tenant isolation tests |

Example MongoDB query to detect negative inventory in existing data:

~~~javascript
db.inventory.find(
  { availableStock: { $lt: 0 } },
  { _id: 1, tenantId: 1, availableStock: 1 }
);
~~~

Finding no negative stock **does not prove** zero overselling: if two requests overwrite new stock = 1, stock stays non-negative while confirmed orders exceed sellable supply. Thus, reconciliation sometimes must compare **reservations, orders, payments, and an inventory movement ledger**.

### Failure Scenarios to Include in the Test Plan

1. Two clients concurrently deduct 4 when available = 5.
2. Two clients concurrently book the same seat or create the same unique relationship.
3. An order-creation request times out after commit; the client retries with the same idempotency key.
4. A consumer receives an already-processed webhook again.
5. A **PAID** event arrives after the order transitioned to **CANCELLED**.
6. Inventory reservation succeeds, then order creation or payment fails.
7. A service crashes right after committing to the database but before emitting an event.
8. A reservation-release job runs late after the hold was already extended.
9. A cache or read model receives an older event after a newer one.
10. A tenant A account attempts to modify a valid ID belonging to tenant B.

These tests target **final state, business effect counts, and recovery behavior**, not just an API's HTTP status code.

## 22. Writing Invariant Tests Using Inputs and Expected States

A concurrency test can be specified as:

~~~text
Given:
  inventory["BOOK-01"].availableStock = 5

When:
  requests A and B concurrently reserve 4 copies

Then:
  successful reservation requests = 1
  availableStock = 1
  no two successful reservations together deduct more than 5
~~~

Do not assert only “each API returns 200 or 409 depending on timing”; verify the **actual number of reservations/orders** and remaining stock after both finish.

An idempotency test:

~~~text
Given:
  checkoutRequestId = checkout-req-123

When:
  call create order attempt 1; response is lost
  retry with same key and same payload

Then:
  only one order exists for the key
  only one stock reservation is in effect
  system returns the valid outcome of the same intent
~~~

A state-machine test:

~~~text
Given:
  order.status = CANCELLED

When:
  late PAYMENT_SUCCEEDED webhook arrives

Then:
  does not transition directly to PAID without a valid edge
  event is recorded and routed to appropriate exception/refund flow
  no unintended fulfillment occurs
~~~

For multi-system flows, also test **fault injection**: timeouts between steps, retries on duplicate keys, worker crashes while draining the outbox, flaky network during commit, and recovery from checkpoints.

## 23. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| “API validation is enough” | Multiple writers, races, or background jobs can bypass it | Enforce at contended write points and at the appropriate data layer |
| “If a read shows enough stock, deducting it is safe” | The value can change between read and write | Use conditional atomic updates/CAS/appropriate transactions |
| “Putting all fields in one document makes it always valid” | A document can still hold wrong values or bad calculations | Design both boundaries and invariant-validation rules |
| “A unique index replaces all business checks” | Does not check status/relationships/other tenants | Combine uniqueness with authorization, write conditions, and lifecycle |
| “Events will arrive eventually so idempotency isn't needed” | Events can be duplicated or reordered | Use event IDs, state checks, and retry rules |
| “Using transactions solves everything” | Transactions have their own scope, isolation, and failure modes | Pick transactions for specific invariants, handle conflicts/retries |
| “Non-negative stock means no overselling” | Lost updates can keep stock positive while double-selling | Reconcile reservations and orders, not just a single field |
| “TTL guarantees reservations expire to the second” | Physical cleanup is typically asynchronous | Check `expiresAt` on read/write; background cleanup comes later |
| “Eventual consistency means everything fixes itself” | Consumer failures can persist indefinitely | Retries, replay, checkpoints, reconciliation, lag metrics |
| “Same partition means all rows are atomic” | Depends on database and operation semantics | Identify actual atomic/transaction boundaries |
| “Adding a read model doesn't affect invariants” | Duplicate or out-of-order writes cause wrong counts | Define the source of truth and convergence mechanisms |
| “Hard invariants require one giant document” | Data may grow unboundedly and create hotspots | Pick the smallest strong control point; coordinate when needed |

## 24. Design Process from Invariants to Data Model

A concise workflow to apply to a new NoSQL feature:

**Step 1 — List business operations.** Who reads/writes which data? Can a request arrive twice or run concurrently with another?

**Step 2 — Write invariants as predicates.** Which keys must they hold for? What limits, formulas, or state transitions apply? Define exceptions too.

**Step 3 — Classify when they must hold.** Which conditions must be true at commit/success response? Which may lag and for how long?

**Step 4 — Identify owners and control keys.** One order, one SKU, one seat–showtime pair, one tenant, or one provider event? Avoid scattering the same invariant across copies with no control point.

**Step 5 — Choose storage boundaries.** Use a document/item/key where possible; avoid embedding shared, unboundedly growing, or differently lifecycled data.

**Step 6 — Choose write-protection mechanisms.** Schema validation for structure, unique indexes for uniqueness, conditional updates/CAS for concurrent state, transactions when multiple records must succeed together, sagas/reservations across independent services.

**Step 7 — Design retries and partial-failure handling.** Idempotency keys, workflow states, outbox/inbox, compensation, timeouts, and resolving unknown outcomes.

**Step 8 — Design derived data.** Convergence criteria, lag bounds, duplicate/out-of-order events, rebuilds, and reconciliation.

**Step 9 — Verify.** Concurrency tests, fault-injection tests, reconciliation queries, and production metrics observation.

~~~mermaid
flowchart TD
    A["Business requirement"] --> B["Invariant predicate and exceptions"]
    B --> C["Responsible key/scope"]
    C --> D{"One storage unit enough to protect?"}
    D -->|"Yes"| E["Atomic conditional write / unique constraint"]
    D -->|"No, same DB"| F["Transaction or redesign aggregate"]
    D -->|"No, multiple services"| G["Reservation + saga/outbox/idempotency"]
    E --> H["Test races + retries + invalid states"]
    F --> H
    G --> H
    H --> I["Reconcile and measure in production"]
    I --> J{"Invariant held under load?"}
    J -->|"Not yet"| C
    J -->|"Passed"| K["Operate and monitor"]
~~~

## 25. Practice Exercises

### Exercise 1 — Writing Clear Invariants

A ticketing system has states **AVAILABLE**, **HELD**, and **SOLD**. Define:

- Conditions for a seat to become HELD.
- Conditions for HELD to transition to SOLD.
- Invalid state transitions.
- How expired holds are handled and when a seat can be sold again.
- Which data key must protect against two people booking the same seat.

Indicate which conditions must hold immediately and which can complete asynchronously.

### Exercise 2 — Two Customers Buying Simultaneously

Inventory has **7 items**, and two concurrent requests order **5 items** each. Trace the bug in the **read → calculate → write** approach. Then write a MongoDB filter using **$gte** and **$inc** to ensure only a valid request deducts stock. Describe how to return results when the condition fails.

### Exercise 3 — Order Total and Currency Units

An order has 3 line items; each contains **quantity**, **unitPriceAtPurchase**, and taxes/fees per business rules. Write the `orderTotal` formula, explain how to avoid floating-point rounding errors, and propose what data should be stored on the order so historical invoices never change when the catalog updates.

### Exercise 4 — Duplicate Many-to-Many Relationships

Students can enroll in multiple courses; each **(tenantId, studentId, courseId)** tuple can have only one active enrollment. Design the unique key/index, handle two concurrent enrollment requests, and explain why the index alone does not verify that the student and course exist within the same tenant.

### Exercise 5 — Redelivered Payment Events

A provider sends the same **paymentEventId** three times due to flaky networking. Design an inbox/idempotency record, the statuses to track, and how to prevent awarding loyalty points or reserving stock twice. Explain how to recover if the consumer crashes after recording “received” but before applying the effect.

### Exercise 6 — Writing Across Multiple Aggregates

A checkout operation must reserve two SKUs, create an order, and then call a payment provider. Identify:

- Invariants within a single inventory record.
- Invariants within a single order document.
- Conditions spanning multiple records and services.
- Where transactions are needed vs. where reservations/sagas are needed.
- Compensation steps when payment fails or the outcome is unknown.

### Exercise 7 — Protecting Invariants at High Scale

A popular SKU receives 20,000 order requests per second, all deducting from the same key. Analyze the hotspot, propose strategies to allocate selling rights/stock across shards, and explain why asynchronously summing shards is insufficient to prove zero overselling.

### Exercise 8 — Derived Data and Freshness

A dashboard displays daily totals of **PAID** orders; the order source updates accurately, while the consumer may receive events late or duplicated. Define allowed lag bounds, event IDs, checkpoints, deduplicated counting, and a reconciliation job from the primary source.

### Exercise 9 — Tenant Isolation

An API accepts **orderId** and **tenantId** from the request body and allows setting `CANCELLED`. Analyze why trusting only the two client-supplied values creates a vulnerability, how to obtain the tenant from authentication context, and how to write conditions on the current state.

### Exercise 10 — Comprehensive Verification

Pick one invariant from this lesson and design at least three scenarios: **two concurrent writers**, **timeout then retry**, and **out-of-order events**. For each scenario, specify the initial state, the operations, the permitted final state, and measurable evidence showing the invariant was not violated.

Key takeaway: **business invariants determine the boundaries that need protection, while access patterns determine how data is accessed and organized**. A strong NoSQL model balances both: grouping data that needs consistency when possible, keeping shared entities at proper boundaries, using conditional writes to defend against contention, and designing workflows/reconciliation when invariants span multiple units or services. The most important question is not “was the data saved?”, but **“after every successful operation—even under concurrency and network faults—do the business rules still hold?”**
