# Read-Optimized Data Duplication and Identifying the Source of Truth

In an e-commerce application, users frequently want to quickly open an order detail page, view recent orders, filter orders awaiting shipment, and search purchased products. Each screen has **different inputs, filter conditions, and sort orders**. If the system keeps only a single canonical record and runs many joins or scans all data to assemble each screen, a NoSQL application can suffer high latency—especially when data is distributed across many nodes.

A familiar solution is **intentional data duplication** (*denormalization/duplication*) in structures optimized for each read path: product names appear in shopping carts, order summaries appear in customer order lists, and order status appears in shipping dispatch tables.

However, once information is stored in multiple places, a harder question arises: **when two copies disagree, which one is right?** When a product price changes, must historical orders change too? Once an order is shipped, what prevents it from staying in the "awaiting shipment" list? If a read projection is lost, how do you rebuild it without producing wrong data?

This lesson focuses on two complementary principles:

1. **Read-optimized data duplication:** store selected attributes in multiple places tailored to key query patterns, reducing read round-trips, cross-partition queries, and data-assembly work.
2. **Identifying the source of truth:** identify the owner of each business fact/state; from there, know which place has authority over the correct value and which places are merely projections, snapshots, or caches.

Not every copy needs to remain identical over time. A **current product price** and a **locked-in purchase price** are two different facts even if both share the field name `price`. Distinguishing them is the foundation for duplicating data without breaking correctness.

## 1. From Relational Data to Read-Optimized Data

In a normalized relational design, product and customer information typically reside only in their owning tables; orders use foreign keys to reference them. An order detail query may join `orders`, `order_lines`, `products`, and `customers`.

In many NoSQL systems—especially **key–value**, **document**, and **wide-column** stores—certain joins are absent, restricted, or expensive across partitions. Designers therefore place **data used together** into read records.

~~~mermaid
flowchart LR
    O["Order O900"] -->|references| C["Customer U42"]
    O -->|contains| L["OrderLine P101 × 2"]
    L -->|references| P["Product P101"]
    O -->|projects to| H["Customer order history"]
    O -->|projects to| S["Shop shipping queue"]
    P -->|projects to| X["Search/catalog view"]
~~~

Two perspectives:

| Source-First Design | Read-First Design |
| --- | --- |
| Every business fact has a clear owning location | Selected facts are copied into multiple structures |
| Single-place updates are easier to control | Fast reads along matching access paths |
| May require multiple reads and data assembly | Can avoid many joins or scans |
| Fewer copies to synchronize | Projections must be maintained when data changes |
| Well suited for business write decisions | Well suited for screens, reports, or repeated queries |

**This is not an "all-normalized or all-duplicated" choice for the entire system.** A practical design typically preserves **an authoritative canonical record** for each fact and creates **rebuildable secondary read views**.

### 1.1. "Denormalization" Does Not Mean Copying the Whole Object

Suppose the order list screen only needs:

~~~text
orderId, createdAt, status, totalVnd, itemCount
~~~

There is no need to copy the full shipping address, payment history, sensitive identity fields, or every line item into each list row. A **small, purpose-built projection** is usually cheaper and easier to protect than a monolithic copy.

Adding a field to a projection must have a concrete justification: eliminating an extra read, avoiding another query, or supporting an important filter/sort.

## 2. Running Example: Shops and Orders

A platform has the following services/data groups:

- **Catalog:** products, current display name, list price, selling status.
- **Customer:** customer profile and current contact information.
- **Orders:** created orders, locked-in line items, amounts per transaction terms, order fulfillment status.
- **Payments:** payment transactions, refunds, provider confirmation status.
- **Shipping:** shipping labels, carriers, and delivery details.

Example product:

~~~json
{
  "productId": "P101",
  "shopId": "shop-12",
  "name": "Bluetooth Headphones X",
  "currentPriceVnd": 550000,
  "catalogVersion": 8,
  "active": true
}
~~~

Customer U42 creates order O900 buying **2 units of P101** when the locked-in price is **500,000 VND/unit**. A week later, Catalog changes the current price to **550,000 VND/unit**. The order record may store:

~~~json
{
  "tenantId": "merchant-a",
  "orderId": "O900",
  "customerId": "U42",
  "shopId": "shop-12",
  "createdAt": "2026-11-14T09:30:00Z",
  "status": "PAID",
  "version": 3,
  "lines": [
    {
      "productId": "P101",
      "productNameAtPurchase": "Bluetooth Headphones X",
      "unitPriceAtPurchaseVnd": 500000,
      "quantity": 2,
      "lineTotalVnd": 1000000
    }
  ],
  "totalVnd": 1000000
}
~~~

In this example, `totalVnd` is assumed equal to the sum of line items and **excludes shipping fees, taxes, or discounts**. When business rules include those charges, the order snapshot must retain enough facts to reproduce the finalized total.

### 2.1. Read Paths to Serve

| Code | Read Requirement | Typical Input Key | Ordering / Output |
| --- | --- | --- | --- |
| Q1 | Details of order O900 | `tenantId + orderId` | One order, including line items |
| Q2 | 20 newest orders of U42 | `tenantId + customerId` | `createdAt DESC` |
| Q3 | `READY_TO_SHIP` orders for `shop-12` | `tenantId + shopId` | Newest first, paginated |
| Q4 | Active product catalog | `shopId`, product category | **Current** price/name |
| Q5 | Display payment history of O900 | `orderId` or `paymentId` | Transactions with clear provenance |

Q1–Q5 do not share the same access path. **A table keyed by `orderId`** cannot directly return top-20 by customer or shop quickly. Conversely, a customer-keyed table is not an authoritative source for executing payment commands.

## 3. What Is a Source of Truth?

A **source of truth** is the authoritative location that decides the current value or confirmed event for **a specific business fact**. When the system holds multiple copies and detects discrepancies, this source is used to determine the correct state, repair projections, and resolve conflicts.

An entire company does not necessarily have **one single canonical database**. A system can have multiple owning domains, provided each **type of fact** has a clear owner.

| Fact Queried | Authoritative Source | Copies / Projections |
| --- | --- | --- |
| Current product name & list price | Catalog | Search page, product cache |
| Locked-in price of O900 line item | Orders, per order terms | Order details, issued invoices/reports per policy |
| Fulfillment status of O900 | Orders | Customer lists, shipping queues |
| Was payment PAY700 confirmed by provider? | Payments/ledger and provider reconciliation | Payment status summary on the order |
| Carrier and tracking number | Shipping | Order tracking page, notifications |
| Active customer profile name | Customer | Caches, customer lists |
| Finalized recipient and shipping address for O900 | Orders/Shipping per address-locking flow | Shipping label, detail screen |

**"Source of truth" does not automatically mean the record with the largest timestamp.** Clocks across machines can drift; events arrive late, get retried, or are re-ingested. Update authority, versions, transactions, and business state rules determine which fact is accepted.

### 3.1. Distinguishing Ownership From Display Location

An Orders screen might display:

~~~text
Order.status = PAID
Payment.displayStatus = CAPTURED
Shipping.trackingState = IN_TRANSIT
~~~

That screen **does not become the owner of Payment or Shipping**. It is only an aggregation point for easier user viewing. If the payment gateway confirms a successful refund, Payments must verify and record the transaction; afterward, the display status in Orders can update via an event/sync flow.

### 3.2. Current Data and Historical Snapshots Are Two Different Facts

This distinction is especially important:

~~~text
Catalog.currentPrice(P101) = 550.000 VND
OrderLine.unitPriceAtPurchase(O900, P101) = 500.000 VND
~~~

Both are right—they are **not two copies out of sync**. They describe two points in time and two meanings:

- `currentPrice` is live data that changes when Catalog adjusts prices.
- `unitPriceAtPurchase` is a **transaction-locked snapshot**, preserved to reproduce O900's purchase terms.

If the system "syncs" the new price into old orders, it corrupts totals, reports, and reconciliation records. Fields like `AtPurchase`, `AtCheckout`, and `AtIssue` must be treated as **owned historical values**, not caches to be refreshed.

### 3.3. Confirmed Events and Summary Views Can Differ

An order might show `paymentStatus: PAID` in a projection. Detailed financial facts may reside as transactions and ledger entries in Payments. If amounts or statuses disagree between the two, workflows must reconcile against **the authoritative payment records**, rather than concluding solely from the display field on the order.

For data with audit requirements, an **immutable event history or ledger** may also be needed alongside current state. Current state is one view, whereas confirmed history is the evidence explaining how it reached that state.

## 4. Three Types of Data Duplication to Distinguish

All three are "copies", yet their purpose and update rules differ:

| Copy Type | Example | Updates When Source Changes? | What If the Copy Is Lost? |
| --- | --- | --- | --- |
| **Projection / read model** | `orders_by_customer_month` | Yes, per corresponding events/versions | Can be rebuilt from source and change history |
| **Cache** | `product:P101` in Redis | Yes, via TTL/invalidation/refresh | Cache miss then re-read source |
| **Business snapshot** | `unitPriceAtPurchaseVnd` of O900 | Typically **does not auto-update** when Catalog price changes | Must be retained per transaction retention policy |

### 4.1. Projection

A projection stores **another view of the same live facts**: it may contain only selected fields, be sorted by a different key, and update from the canonical source. If the source can fully reconstruct it, a projection is in principle rebuildable secondary data.

### 4.2. Cache

A cache optimizes repeated reads and may expire. Never use a short-TTL cache as **the sole source** for order status or payment proof. An evicted cache must never erase business facts.

### 4.3. Snapshot

A snapshot stores **the truth at a point in time or lock-in moment**. Order line items, signed price tables, confirmed shipping addresses, invoice contents, or tax amounts at transaction time are common snapshot candidates depending on product rules.

Do not use a generic `price` name everywhere. Names like `currentPrice`, `priceAtPurchase`, and `discountAmountApplied` tell readers which values update and which stay fixed.

## 5. Decision Process for Whether to Duplicate a Fact

Not every piece of data deserves duplication. For each query, ask:

1. **Is the query high-frequency or under a strict SLA?** A rarely used screen can tolerate extra reads.
2. **Which keys does the application know?** `orderId`, `customerId`, `shopId`, time range, or status filter?
3. **Without duplication, how many reads are required?** Is there cross-partition/node fan-out or scanning of huge record sets?
4. **How frequently does the fact change?** Values mutating every second incur very different sync costs than nearly immutable facts.
5. **How much staleness lag is acceptable?** A reporting screen differs from authorizing a payout.
6. **Which fields does the copy store?** Copy only the data needed for reading and filtering.
7. **Can the copy be rebuilt from the source?** If not, it may be holding unacknowledged canonical facts.
8. **Who is responsible for fixing drift?** Without an owner, worker, and metrics, duplication accumulates stale data.

One decision flow:

~~~mermaid
flowchart TD
    A["New read requirement arises"] --> B{"Does current read path meet SLA?"}
    B -->|Yes| C["Keep structure, avoid needless duplication"]
    B -->|No| D{"Is adding an index sufficient?"}
    D -->|Yes| E["Create index, measure read/write cost"]
    D -->|No| F{"Historical or live data need?"}
    F -->|Finalized history| G["Business snapshot at lock-in time"]
    F -->|Live data| H["Synchronized projection / cache"]
    E --> I["Verify correctness, auth, and cost"]
    G --> I
    H --> I
~~~

**The goal is not to eliminate every extra read**, but to choose the simplest approach that satisfies the query contract and expected load.

## 6. Designing a Read Model by Customer

Q2 asks for the 20 newest orders of U42. With only `orders_by_id`, the application does not know the `orderId`s of those 20 orders in advance. In wide-column/Cassandra stores, we typically create a separate table keyed by customer and time bucket.

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id text,
    customer_id text,
    shop_id text,
    created_at timestamp,
    status text,
    total_vnd bigint,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);

CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id text,
    shop_id text,
    status text,
    total_vnd bigint,
    version bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

`orders_by_id` is the canonical record for Order state within this example's scope. `orders_by_customer_month` is a **read projection**; it copies `status`, `total_vnd`, and several list fields without governing business state transitions.

Query:

~~~sql
SELECT order_id, shop_id, created_at, status, total_vnd
FROM orders_by_customer_month
WHERE tenant_id = 'merchant-a'
  AND customer_id = 'U42'
  AND month_bucket = '2026-11'
LIMIT 20;
~~~

Because partition rows are stored in `created_at DESC` order, the query reads directly in order. If the current month has fewer than 20 orders, the API can read the previous month and concatenate results chronologically.

### 6.1. Why Use a Month Bucket?

If all of U42's orders across many years sat in one partition, the partition could grow large and incur read/maintenance costs. `month_bucket` bounds logical rows per partition, in exchange for multi-month reads requiring multiple queries.

An appropriate bucket interval must be chosen based on **order volume of the most active customers**, row size, and common read paths; there is no "month" bucket universally optimal for every domain.

### 6.2. Why Include `order_id` in the Clustering Key?

Two orders may share the same `created_at` at the timestamp precision in use. Keying solely by `created_at` risks primary key collisions; in Cassandra, writing with the same primary key usually has upsert semantics.

`order_id` distinguishes rows and establishes a deterministic tie-breaker order. When paginating, the cursor must also remember both timestamp and ID so orders with identical timestamps are neither skipped nor duplicated.

### 6.3. Do Not Copy Every Order Field

Full shipping address, coupon codes, phone numbers, transition history, and line items may be unnecessary in Q2's list view. The API fetches them when the user opens a specific order via `orders_by_id` or the owning source.

Copying only **list-serving facts** reduces write amplification, storage footprint, and the risk of sensitive data proliferating across too many places.

## 7. Designing a Read Model by Operational Status

Q3 requires "`READY_TO_SHIP` orders of `shop-12`, newest first". The customer-keyed table cannot solve this because a shop has many customers. We can build a table holding only orders currently in that status:

~~~sql
CREATE TABLE ready_orders_by_shop_day (
    tenant_id text,
    shop_id text,
    day_bucket date,
    created_at timestamp,
    order_id text,
    customer_id text,
    total_vnd bigint,
    source_version bigint,
    PRIMARY KEY (
        (tenant_id, shop_id, day_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

In this table, an order **having a row** means the read model believes the order is currently READY. When Orders transitions from `PAID → READY`, a worker inserts a row; when transitioning `READY → SHIPPED/CANCELLED`, a worker deletes the row.

~~~text
Order O900 changes status
       |
       v
Orders: write and confirm transition
       |
       v
Event / change log
       |
       +--> orders_by_customer_month: update status
       |
       +--> ready_orders_by_shop_day:
                  READY? insert/update
                  not READY? delete old projection row
~~~

### 7.1. Deleting From a List Does Not Mean Deleting the Order

When O900 transitions to `SHIPPED`, you delete **the row in the READY list**, while **retaining the source order record**. A read-model table can continuously insert/delete rows by status, while the source of truth maintains business lifecycles under retention policies.

### 7.2. Old Projection Keys Must Be Known on Change

If `shopId`, `createdAt`, or the bucket can change, the projection must know the **old partition/clustering key** to delete the right row. Having only the new status and `orderId` may not suffice to compute the old location.

You can keep projection keys deterministic from `Order`, include before/after details in events, or store projector progress records; the choice depends on ensuring correctness under retries and out-of-order events.

### 7.3. Cost of a "Current-State-Only" Table

This sparse table cuts read row counts, but if orders move rapidly into and out of `READY`, it generates many `INSERT`s and `DELETE`s. In Cassandra, deletes create tombstones that impact queries and compaction.

If status-update volume is very high, measure projection cost and consider indexes, different bucketing, or a suitable search engine; duplicating data is not automatically cheap.

## 8. Embedded Documents: Co-Read Data in One Object

With a document database, another option is **embedding related data into the same document**, allowing a single read to retrieve order details.

MongoDB illustrative example:

~~~javascript
db.orders.insertOne({
  _id: "merchant-a#O900",
  tenantId: "merchant-a",
  orderId: "O900",
  customerId: "U42",
  status: "PAID",
  version: 3,
  createdAt: ISODate("2026-11-14T09:30:00Z"),
  lines: [
    {
      productId: "P101",
      productNameAtPurchase: "Bluetooth Headphones X",
      quantity: 2,
      unitPriceAtPurchaseVnd: 500000
    }
  ],
  totalVnd: 1000000
});
~~~

The `productId` reference remains, while order lines keep **transaction snapshots** to display purchase-time details accurately. This is a strong design choice when line item counts per order **have reasonable bounds** and are typically read with the order.

### 8.1. When Should You Embed?

Embedding generally fits if:

- Child data has a lifecycle tightly bound to the parent.
- Child item counts are bounded or grow controllably.
- Reading parent and child together is a frequent access path.
- Single-document updates align with the engine's atomicity requirements.
- Children do not frequently need independent queries along an unrelated access path.

Conversely, do not embed **a list of all orders of a customer** into a customer document if order counts can grow unboundedly, causing oversized documents, write contention, and awkward pagination.

### 8.2. Embedding Does Not Auto-Sync Current Data

If `productNameCurrent` is embedded in thousands of orders, when Catalog renames the product, thousands of documents can hold the old name. That is **right** if it represents the purchase-time name, yet **wrong** if the UI demands the current product name.

Thus, whether using document or wide-column stores, before copying any field you must answer: **is this field a snapshot or a copy that must stay synchronized?**

## 9. Syncing Replicas: Where "Dual Writes" Easily Fail

Suppose an API modifies an `Order`:

~~~text
1. Write orders_by_id.status = READY_TO_SHIP
2. Write ready_orders_by_shop_day
3. Write orders_by_customer_month.status = READY_TO_SHIP
~~~

If operations run outside a shared transaction, the service can crash mid-way:

~~~text
orders_by_id               = READY_TO_SHIP
ready_orders_by_shop_day   = missing O900
orders_by_customer_month   = PAID
~~~

Three views disagree. Reversing the write order only swaps the failure mode:

~~~text
1. Write READY read table succeeds
2. Write Orders source fails

Result: dashboard displays order READY before the source confirmed it.
~~~

**Sequential writes to multiple tables do not create multi-table atomicity.** Some NoSQL stores support multi-document/item transactions within specific scopes and limits; where usable, transactions can reduce certain risks. Still, never assume every table, partition, or external payment service participates in one transaction.

### 9.1. Lag Can Be Acceptable, Permanent Drift Cannot

For a dashboard, this may be acceptable:

~~~text
09:30:00  Source: READY_TO_SHIP
09:30:02  Read model: READY_TO_SHIP
~~~

This is **eventual consistency with a latency target**. What is unacceptable is updating the source at 09:30:00 while the read model **never updates forever** because a process crashed without logs or retries.

To operate reliably, you need a durable, replayable change stream.

## 10. Events, CDC, and Transactional Outbox

A common pattern has the canonical source emit **events for committed changes**, after which projectors update read tables.

~~~mermaid
flowchart LR
    A["Command: markReady(O900)"] --> B["Orders domain"]
    B --> C["Order source state"]
    C --> D["Committed change / Outbox / CDC"]
    D --> E["Message broker or stream"]
    E --> F["Projector Q2"]
    E --> G["Projector Q3"]
    F --> H["orders_by_customer_month"]
    G --> I["ready_orders_by_shop_day"]
~~~

### 10.1. A Change Event

~~~json
{
  "eventId": "order-O900-v4",
  "eventType": "OrderStatusChanged",
  "tenantId": "merchant-a",
  "orderId": "O900",
  "version": 4,
  "previousStatus": "PAID",
  "status": "READY_TO_SHIP",
  "shopId": "shop-12",
  "customerId": "U42",
  "createdAt": "2026-11-14T09:30:00Z",
  "totalVnd": 1000000,
  "occurredAt": "2026-11-14T09:34:00Z"
}
~~~

Key fields:

| Field | Reason |
| --- | --- |
| `eventId` | Helps detect duplicate event processing |
| `orderId` and `tenantId` | Identifies the exact business entity |
| `version` | Distinguishes change ordering for **the same order** |
| `previousStatus`, `status` | Determines when to insert/delete in READY-only table |
| `createdAt`, `shopId` | Computes projection keys per Q3 design |
| `occurredAt` | Observes emission time; does not replace `version` for conflict ordering |

Events must reflect a **committed** source state, not an unconfirmed intent to update.

### 10.2. Transactional Outbox When a Suitable Transaction Boundary Exists

If the database supports transactions spanning both Order state and an outbox record:

~~~text
BEGIN TRANSACTION
    UPDATE Order O900 (PAID -> READY_TO_SHIP, version 3 -> 4)
        IF currentVersion = 3 AND currentStatus = PAID
    INSERT Outbox(eventId = "order-O900-v4", payload)
COMMIT
~~~

After commit, an outbox worker reads the event and publishes it to the broker. If the worker sends it and crashes before recording its checkpoint, it may **resend** it. Projectors must therefore handle duplicates idempotently.

The strength of the outbox pattern is preventing **Order committed while the event is never recorded** due to a crash between database write and broker publish. However, the outbox must use **a genuine transaction covering both writes**; calling two separate write APIs does not solve dual-write failures.

### 10.3. CDC / Change Streams

**Change Data Capture (CDC)** or a suitable change stream can capture committed source changes, convert them into events, and update projections.

Check:

- Does CDC carry enough data to build the projection, or must the projector read back from the source?
- Are changes ordered per order?
- Is the log retained long enough to replay if a projector is down for hours?
- Can processing resume from a checkpoint/token after failures?
- Are gaps, schema changes, and deletes handled?

**Not every NoSQL system provides CDC or transactional outbox with identical guarantees.** Base your design on the actual capabilities of the engine, version, and configuration in use.

## 11. Handling Duplicate and Out-of-Order Events

Pipelines commonly favor **at-least-once delivery**, meaning an event can be delivered more than once. Multiple workers can also process changes to the same entity out of order unless partitioning/ordering is arranged.

### 11.1. Duplicate Events

Suppose `order-O900-v4` is delivered twice by the broker. If the projector writes idempotently using the same key and values, the row may remain correct. Yet if the projector increments `readyOrderCount += 1` on each delivery, the event is double-counted.

Therefore:

- Write projections using **stable identifying keys**.
- Use `eventId` or `(orderId, version)` to detect duplicate processing.
- When updating counters/aggregates, record processed markers and apply side effects in a suitable transaction; otherwise maintain a reconciliation mechanism.

### 11.2. Out-of-Order Events

Suppose:

~~~text
v4: O900 -> READY_TO_SHIP
v5: O900 -> SHIPPED
~~~

Yet the projector receives v5 before v4:

~~~text
t1: projector processes v5, deletes O900 from READY table
t2: projector receives stale v4, inserts O900 back
~~~

Wrong result: a shipped order reappears as awaiting shipment.

One defense is tracking **the highest applied version**:

~~~text
ProjectionProgress[tenantId, orderId] = {
    lastAppliedVersion: 5,
    previousProjectionKey: ...,
    sourceState: SHIPPED
}
~~~

Upon receiving v4, the worker sees `4 <= 5` and skips it. Upon receiving v6, it applies the update and advances progress.

**Storing `version` solely inside the READY row is not enough:** when v5 deletes the row, the row's version disappears too. If v4 arrives late, no trace remains in the READY table to block re-insertion. You need a durable ledger/checkpoint or serialized ordering plus conditional writes that survive deletions.

### 11.3. Version Watermarks Must Also Be Written Safely

Suppose a worker executes:

~~~text
1. Write ProjectionProgress = v5
2. Delete READY row
~~~

If it crashes between step 1 and 2, v5 appears processed while the READY row remains. Reversing the order has its own failure window.

You therefore need:

- Suitable transactions if supported within the same store.
- Or **an idempotent workflow resumable from partial steps** with fine-grained progress state.
- Or single-threaded per-key projection, source reconciliation, and controlled replay.

A `lastAppliedVersion` column alone **does not make multi-partition mutations atomic**.

### 11.4. Be Careful With Versions and Clocks

Monotonically increasing `version` should be updated using concurrency control at **the source of truth**, e.g., compare-and-set / conditional updates:

~~~text
UPDATE Order O900
IF version = 4
SET status = SHIPPED, version = 5
~~~

This is pseudocode; syntax varies by engine. A timestamp from a phone or multiple processes with clock skew **is not a safe substitute** for a business version when deciding which event is newer.

## 12. Backfill: Building Read Models for Existing Data

An existing system with 5 million orders adds Q3. If a projector only watches events **from deployment day onward**, READY orders from earlier days will be missing from the new table.

You need a **backfill** to build the projection from the source:

~~~text
1. Create the new read-model table.
2. Establish a consistency point / change-log checkpoint W.
3. Start capturing changes after W in a replayable manner.
4. Scan the source in batches and populate the baseline projection.
5. Replay new changes after W, applying with proper version checks.
6. Reconcile against the source.
7. Cut over APIs to the new table only after validation passes.
~~~

### 12.1. Race Condition Between Backfill and Live Events

Example:

~~~text
10:00 Backfill reads O900 v4 = READY_TO_SHIP
10:01 Orders confirms O900 v5 = SHIPPED
10:02 Projector deletes O900 from READY table for v5
10:03 Backfill writes O900 READY from v4 snapshot
~~~

Without version gating, the new table **resurrects stale data**.

Defenses include:

- Taking a consistent snapshot at point W and replaying all changes after W in order.
- Routing both backfill and live stream through **a single per-order queue** with explicit version ordering.
- Using version-conditioned writes where coverage spans both the projection and deletion markers.
- Re-reading the source before writing or reconciling after backfill, depending on allowed lag SLAs.

If the database lacks consistent snapshots and replay-capable CDC from a checkpoint, acknowledge the gap and build drift detection/repair rather than assuming scan + replay is automatically exact.

### 12.2. Resource-Bounded Backfills

When the source is huge:

- Partition reads by partition/token range or engine-supported scan mechanisms.
- Keep checkpoints to resume after failures without restarting from scratch.
- Rate-limit throughput so live APIs are not degraded.
- Skip scanning fields or historical ranges irrelevant to the projection.
- Track progress, errors, lag, rows produced, and reconciliation diffs.

If Q3 only displays the last 30 days, consider backfilling only the relevant subset—after clarifying business rules such as "orders created in the last 30 days" vs. "orders still READY regardless of creation date".

## 13. When Must You Re-Read the Source of Truth?

A read model may lag by a few seconds, yet some operations **must rely on authoritative state**.

For example, a staff member clicks "Confirm Shipped" on a row just seen in the READY table. Meanwhile, another system has already canceled or altered the order.

Do not do:

~~~text
UI sees READY in projection
  -> API writes SHIPPED directly without checking
~~~

Do this instead:

~~~text
UI selects Order O900
  -> API checks caller authorization
  -> Orders performs conditional state transition
       IF currentStatus = READY_TO_SHIP
       AND version = expectedVersion
  -> if succeeded: write source of truth and emit change
  -> projection updates from confirmed change
~~~

This combines **fast reads from projections** with **correct writes through the source of truth**.

### 13.1. Read-Your-Writes

If a customer edits details and opens a list screen only to see old values, the experience is confusing. Options include:

- After a successful write, return **the updated source object** for immediate UI display.
- Temporarily read the source for the recently modified entity.
- Wait for the projection to catch up to a target version or checkpoint before returning.
- Use optimistic UI with rollback and error handling.

Do not promise "data appears immediately in every projection" if the pipeline only provides eventual consistency.

### 13.2. Bounded Staleness

"Eventual consistency" by itself does not guarantee latency **stays under 3 seconds**. To achieve a target like `projectionLagP99 <= 3s`, you need metrics, capacity, backlog monitoring, and fallback rules when thresholds are breached.

A dashboard may show a "syncing data" banner when read models lag. A financial action may require checking the authoritative source directly before deciding.

## 14. Multiple Sources of Truth: Avoid Overlapping Ownership

An order table might contain:

~~~json
{
  "orderId": "O900",
  "paymentStatus": "PAID",
  "shippingStatus": "IN_TRANSIT"
}
~~~

If both Payments and Orders are allowed to **independently write `paymentStatus` as canonical**, the two services can make conflicting decisions. Establish clear boundaries:

~~~text
Payments owns: payment transaction, capture/refund result
Orders owns:   order workflow, order fulfillment state
Shipping owns: shipment, tracking events

Orders.paymentStatus:
    merely a projection/summary from Payments, not the payment ledger
~~~

Depending on domain design, Orders may reflect a state like "received successful payment signal", without replacing financial transaction proof in Payments.

### 14.1. Own Facts by Question, Not Just Field Name

`status` is too broad a name:

- `Order.status` is order fulfillment status.
- `Payment.status` is payment status.
- `Shipment.status` is shipping status.
- `Projection.syncStatus` is data synchronization status.

They relate to each other, yet **are not identical**. For instance, "order delivered" does not automatically prove funds were captured successfully.

### 14.2. Repair Workflows Must Know Whom to Consult

When staff see Orders saying "PAID" while Payments has no confirmed transaction:

1. Identify which source owns payment event truth.
2. Inspect payment operation ID/ledger and provider status via reconciliation.
3. Correct the projection/business workflow based on confirmed truth.
4. Do not simply manually overwrite `paymentStatus` in the orders table to "make screens match".

The goal is finding **the root cause and true facts**, not forcing two copies to match via an unauthorized write.

## 15. Checking Invariants and Reconciling Duplicated Data

Because projections can lag or fail, you need ways to **detect and repair discrepancies** without relying solely on user bug reports.

### 15.1. Business Invariants

Examples:

~~~text
If Order.status = READY_TO_SHIP in source at point T:
    expected read model has a corresponding READY row

If Order.status != READY_TO_SHIP in source at point T:
    expected read model has no corresponding READY row
~~~

For `orders_by_customer_month`:

~~~text
Every valid Order must have exactly one projection row
in its customer/month partition,
with status/total matching the selected source version.
~~~

These invariants must be evaluated against **a consistent time/version point**. If the source just changed within the 2-second projector window, a transient mismatch is not necessarily an error.

### 15.2. Reconciliation Is More Than Row Counts

Suppose the READY table has 20 rows, but one row is an already `SHIPPED` order while another `READY` order is missing. **The row count is still 20**, yet the data is wrong.

Reconciliation should check:

| Category | What to Compare |
| --- | --- |
| Identity keys | Correct tenant/shop/orderId; no duplicates |
| Result set | Any missing or extra rows |
| Payload | Status, total amount, `customerId`, version |
| Ordering | Matches `createdAt DESC, orderId ASC` |
| Timeliness | Projection lag, data age |
| Authorization | Any leaked cross-tenant or revoked-access data |
| Deletions | Do source-deleted rows still linger in indexes/caches |

### 15.3. Self-Healing Strategies

Depending on the system:

- **Replay events** from a safe checkpoint.
- **Rebuild one partition or tenant** from the source.
- **Reconcile by `orderId`**, fixing or deleting wrong projection rows.
- **Run controlled full backfills** when changing projection schemas.
- **Temporarily disable secondary read paths** if lag/errors exceed allowed limits.

A rebuildable projection is a huge operational advantage—provided the source of truth and change log retain **all data needed for reconstruction**.

## 16. Deletions and Data Lifecycle Across Copies

Storing a fact in multiple places means when deleting, changing permissions, or expiring data, you must handle **all related copies**.

For example, a customer requests profile deletion under applicable policy. The system must know:

- Where is the canonical profile?
- Which caches and search indexes hold that data?
- Do order-list projections contain names/addresses?
- Which transaction snapshots must be retained or deleted under legal/retention policies?
- Do events/logs/backups hold sensitive fields, and what retention mechanisms apply?

Never assume "deleting the `Customer` document" automatically purges every projection, cache, or copy managed by other services.

### 16.1. Deletion Markers and Replay

Suppose a record is deleted from the canonical source at version 6. If the projector deletes the index entry and later receives a **version 5** "document updated" event, it could recreate the deleted record unless version markers or deletion rules prevent it.

A **deletion tombstone / version ledger** in the sync pipeline prevents accidental resurrection from stale events. Retain deletion markers long enough to cover replay windows and lifecycle policies.

### 16.2. Sensitive Data in Projections

A read model that only needs to display:

~~~text
orderId, createdAt, status, totalVnd
~~~

should generally not copy:

~~~text
passportNumber, fullPaymentCard, secretToken, privateNotes
~~~

"Storing it together is convenient" is not a valid reason. Every copy expands the surface requiring access control, encryption, monitoring, and erasure.

## 17. The Cost of Duplicating Data

Duplicating data typically reduces read cost for a target path while increasing write and operational costs.

A rough model:

\[
C_{\text{total}}
= C_{\text{source storage}}
+ C_{\text{projection storage}}
+ C_{\text{extra writes}}
+ C_{\text{sync and rebuild}}
+ C_{\text{reads}}
+ C_{\text{operations}}
\]

Where:

- `extra writes` include inserts/updates/deletes across projections and indexes.
- `sync and rebuild` include brokers/CDC, backfills, reconciliation, and retries.
- `reads` may **decrease** thanks to new indexes/read models.
- `operations` include monitoring lag, fixing drift, backups, and schema rollouts.

### 17.1. Illustrative Storage Example

Suppose a system has **1 million orders**:

~~~text
Average source order summary:             1,500 bytes/order
Customer-keyed projection:                  280 bytes/order
Shop-keyed projection:                      320 bytes/order

Average duplicated data if each order has 2 projections:
  1,000,000 × (280 + 320) bytes
  = 600,000,000 bytes
  = 0.6 GB (decimal)

With 3 full replicas:
  0.6 GB × 3 = 1.8 GB (logical duplicated payload only)
~~~

This number is **not measured disk usage**. It excludes indexes, metadata, record versions, tombstones, compression, compaction, engine-specific replication, caches, snapshots, or temporary rebuild overhead. Furthermore, a `READY_TO_SHIP` table might hold only a subset of orders; "each order has two projections" is a deliberate simplification for estimation.

### 17.2. Write Amplification

A single `Order` status change can trigger:

~~~text
1 write on Orders source
+ 1 event/outbox record
+ 1 update on orders_by_customer_month
+ 1 insert or delete on ready_orders_by_shop_day
+ updates to related caches/indexes
~~~

Thus **physical writes per business action scale** with the number of read models. Not every mutation must update every projection; e.g., editing internal notes unrelated to Q2/Q3 need not write to those two tables.

Designing projectors to react only to **actual changes in projected fields** reduces wasted writes.

### 17.3. A "Multi-Purpose" Read Model Also Has Trade-Offs

If you try to cram every screen into one table with many fields and indexes:

- Per-row storage grows.
- Changing one field triggers widespread updates.
- Read paths cannot align physical sort order with every query.
- Enforcing per-field permissions/retention becomes harder.

Conversely, creating a separate table for **every minor filter/sort variant** explodes the number of structures. Group queries into **query families** and select read paths with sufficient frequency and value.

## 18. Concurrency Control at the Source of Truth

A read model must never become the place executing "deduct stock", "capture funds", or "transition status" merely because it holds copies of related fields.

Suppose two workers simultaneously attempt:

~~~text
Worker A: O900 -> SHIPPED
Worker B: O900 -> CANCELLED
~~~

If both merely read a stale READY projection and write blindly, conflicting outcomes can occur. The `Orders` source needs a **state machine** paired with conditional updates:

~~~text
UPDATE Orders[O900]
SET status = SHIPPED, version = 5
IF status = READY_TO_SHIP AND version = 4
~~~

This is pseudocode, not universal syntax across all engines. One worker succeeds conditionally; the other must re-read source state, classify the conflict, and resolve per business rules. Once the source commits, projections receive the change via events/CDC.

### 18.1. Idempotency Differs From Consistency

If a state-transition request times out and is retried, determine:

1. Was the prior request already executed?
2. What status/version is the source currently in?
3. Could resending trigger duplicate side effects such as charging or dispatching?

**Idempotency keys** or stable operation IDs prevent executing the same intent twice. **Versions / conditional updates** prevent two different intents from overwriting each other. **Projection sync** keeps read views aligned with source state. Each solves a distinct problem.

### 18.2. Events May Repeat, Yet Aggregates Must Not Double-Count

If a projection counts READY orders per shop:

~~~text
readyCount(shop-12) = 12
~~~

A projector receiving "O900 became READY" twice and incrementing twice produces 14 instead of 13. For aggregates, you need:

- Recorded applied event markers paired with appropriate atomic conditions.
- Or updates driven by controlled before/after states.
- Or periodic recomputation from the source/read model to heal drift.

**Keyed `SET` updates are often easier to make idempotent than `INCREMENT`s**, though out-of-order events and deletes still require handling.

## 19. Hands-On: Building Read Models and Observing Drift

A lab does not require a large cluster to learn the principles. Use a simulated dataset:

~~~text
Order source:
O100 -> U42, shop-12, READY_TO_SHIP, version 3, createdAt 09:00
O101 -> U42, shop-12, PAID,          version 2, createdAt 09:10
O102 -> U51, shop-12, READY_TO_SHIP, version 5, createdAt 09:20
O103 -> U51, shop-13, SHIPPED,       version 6, createdAt 09:30
~~~

Build two structures:

~~~text
byCustomer[(tenantId, customerId)] -> list of OrderSummary
readyByShop[(tenantId, shopId)]    -> list of OrderSummary currently READY
~~~

### 19.1. Step 1 — Build Projections From Source

Pseudocode:

~~~python
from collections import defaultdict

orders = [
    {"id": "O100", "tenant": "merchant-a", "customer": "U42",
     "shop": "shop-12", "status": "READY_TO_SHIP",
     "version": 3, "createdAt": "09:00"},
    {"id": "O101", "tenant": "merchant-a", "customer": "U42",
     "shop": "shop-12", "status": "PAID",
     "version": 2, "createdAt": "09:10"},
    {"id": "O102", "tenant": "merchant-a", "customer": "U51",
     "shop": "shop-12", "status": "READY_TO_SHIP",
     "version": 5, "createdAt": "09:20"},
    {"id": "O103", "tenant": "merchant-a", "customer": "U51",
     "shop": "shop-13", "status": "SHIPPED",
     "version": 6, "createdAt": "09:30"},
]

by_customer = defaultdict(list)
ready_by_shop = defaultdict(list)

for order in orders:
    by_customer[(order["tenant"], order["customer"])].append(order)
    if order["status"] == "READY_TO_SHIP":
        ready_by_shop[(order["tenant"], order["shop"])].append(order)

for items in by_customer.values():
    items.sort(key=lambda item: (item["createdAt"], item["id"]),
               reverse=True)

print([o["id"] for o in by_customer[("merchant-a", "U42")]])
print([o["id"] for o in ready_by_shop[("merchant-a", "shop-12")]])
~~~

Expected output:

~~~text
['O101', 'O100']
['O100', 'O102']
~~~

In this small example, Python lists stand in for read models. In a real system, read models require **unique keys and pagination**, not in-memory lists for large datasets.

### 19.2. Step 2 — Mutate Source Without Updating Projection

Suppose O100 is confirmed `SHIPPED` at source version 4. If you only change:

~~~text
source[O100].status = SHIPPED
source[O100].version = 4
~~~

without updating `readyByShop`, the READY list **still contains O100**. This is the lab's intentional failure state illustrating why read models must stay synchronized.

If the same mutable Python dict object is shared between source and projection, editing it accidentally mutates data referenced in both places. To simulate **isolated copies**, use `dict(order)` or an equivalent copy when building projections. In real systems, records in separate tables/documents do not automatically share memory references.

### 19.3. Step 3 — Process Event v4

~~~json
{
  "eventId": "O100-v4",
  "orderId": "O100",
  "version": 4,
  "previousStatus": "READY_TO_SHIP",
  "status": "SHIPPED"
}
~~~

Apply logic:

~~~text
If incoming version is newer than applied version:
    update status in customer projection
    remove O100 from readyByShop(shop-12)
    record applied version = 4
~~~

Afterward, the READY list for `shop-12` contains only **O102**.

### 19.4. Step 4 — Replay Stale Event

Feed the projector:

~~~json
{
  "eventId": "O100-v3",
  "orderId": "O100",
  "version": 3,
  "status": "READY_TO_SHIP"
}
~~~

If the worker simply "inserts whenever status is READY", O100 reappears. Design a ledger/checkpoint so **v3 never overwrites v4**, and reason through the atomic boundary of deleting plus recording the version.

### 19.5. Step 5 — Test Rebuilding From Source

Clear the entire simulated read model and rebuild it from **the latest source snapshot**. Verify every projection status matches the selected source. In production, rebuilds must also account for concurrent changes occurring during the run via checkpoints and replay mechanisms.

## 20. Metrics Worth Monitoring

A read copy must be operated like **a system component**, not fire-and-forget generated data.

| Metric | Operational Question |
| --- | --- |
| `projection_lag_seconds` | How long does a change take to appear in the read model? |
| `projector_errors_total` | Are there events failing to apply? |
| `event_replay_total` | How high is event replay volume? |
| `out_of_order_events_total` | Are many events arriving out of order? |
| `missing_projection_rows` | How many source facts are missing from secondary tables? |
| `stale_projection_rows` | How many secondary rows hold outdated/deleted facts? |
| `duplicate_projection_keys` | Are there duplicate identity rows or merge collisions? |
| `read_model_p95_latency` | Does the new read path meet its SLA? |
| `extra_write_qps` | How many extra writes does duplication generate? |
| `projection_storage_bytes` | How much storage do replicas/indexes consume? |
| `backfill_checkpoint_age` | Is a backfill/rebuild stalled? |
| `authorization_failures` | Are queries leaking across tenants or bypassing permissions? |

Alert thresholds must reflect **business sensitivity**. A product recommendation list can tolerate higher sync lag than a shipping dispatch screen; a payment action may require querying the authoritative source directly at execution time.

## 21. Common Mistakes

| Mistake | Why It Is Dangerous | Remedy |
| --- | --- | --- |
| "Every fact must exist in only one place." | Forces slow read paths or excessive joins/scans | Allow purposeful projections with clear owners |
| "Whichever copy has the newest timestamp is right." | Clock skew, retries, and out-of-order events | Use source authority and versions/business rules |
| Sync Catalog prices into all historical orders | Alters finalized transaction terms | Separate `currentPrice` and `priceAtPurchase` |
| Use cache as sole source for Orders | Eviction/TTL loses business state | Keep caches reloadable from source |
| Write two tables sequentially and treat as atomic | Crashes between writes create drift | Suitable transactions or replayable/reconcilable pipelines |
| Projector processes events without version checks | Late events resurrect stale state | Deduplicate and enforce per-entity versioning |
| Delete projection row and lose its watermark | Old events can re-insert deleted rows | Durable version ledger/tombstones or serialized sync |
| Backfill from old snapshot overwrites newer events | Data drift immediately upon rollout | Replay checkpoints, version gating, and reconciliation |
| Copy every field into every read model | Increases cost, auth risk, and sensitive-data exposure | Minimal projections tailored per query |
| Use lagging projection for critical write decisions | Acts on outdated state | Write via source with version/condition checks |
| Reconcile by row counts alone | Missing and extra rows can cancel out | Compare by ID, version, status, and timestamps |
| Delete canonical profile and forget search/caches | Still exposes data requested for deletion | Manage lifecycles across all copies per policy |

## 22. Design Exercises

### Exercise 1 — Classify Data Fields

An order stores:

~~~text
productName
currentProductPrice
unitPriceAtPurchase
customerDisplayName
deliveryAddressAtCheckout
paymentStatus
shipmentTrackingNumber
~~~

Identify which fields should be treated as **live facts from another domain**, which are **locked-in snapshots**, and which are **display projections**. For each field, state its owner and update rules when the source changes.

### Exercise 2 — Design a New Read Model

The application adds a query:

> "View the 50 most recent `CANCELLED` orders for `shop-12`, sorted by cancellation time."

Design an appropriate partition key, clustering columns, and bucket for a wide-column store. Explain why `cancelledAt` may matter more than `createdAt`; when a separate table is needed versus when a secondary index suffices.

### Exercise 3 — Handle Out-of-Order Events

A projector receives:

~~~text
O900-v7 -> DELIVERED
O900-v5 -> READY_TO_SHIP
O900-v6 -> SHIPPED
~~~

Design:

1. Version tracking per `Order`.
2. How to remove rows from status-specific tables.
3. How to prevent v5 from recreating a READY row after v7.
4. What happens if a worker crashes between updating the projection and updating the watermark.

### Exercise 4 — Calculate Duplication Cost

A system has 3 million orders, 1.2 KB canonical data each; two added projections take 300 B and 500 B per order respectively, with a replication factor of 3.

Calculate the additional **logical** storage and post-replication duplicated data, and list uncounted overheads. If one projection contains only 10% active orders, how should the estimate be adjusted?

### Exercise 5 — Backfill Without Losing New Events

Suppose a projector continuously updates a read model while a backfill must scan 50 million orders. Describe the change-log marker, checkpoints, version gating, throughput throttling, and reconciliation steps before cutting APIs over to the new read model.

### Exercise 6 — Data Ownership Across Services

Orders displays `paymentStatus=PAID` while Payments returns `CAPTURE_PENDING`. Determine:

- Which service holds authority over what?
- Which transaction history must the system query?
- When is updating Orders' projection permitted?
- Why should you not arbitrarily overwrite both sides to `PAID` just to make them match?

## Conclusion

**Read-optimized data duplication** is an intentional NoSQL design technique: using additional indexes, embedded documents, query-driven tables, projections, or caches so screens return results quickly under the keys and sort orders the application actually needs.

To duplicate data safely, simultaneously establish:

- **Authoritative sources per fact:** Catalog owns current prices, Orders owns locked-in prices and fulfillment workflows, Payments owns payment transaction history.
- **Semantics of each copy:** historical snapshots are not caches to refresh; read projections lack authority over business decisions.
- **Reliable synchronization paths:** appropriate events/CDC/outbox, retries, checkpoints, versioning, and out-of-order handling.
- **Rebuildability and reconciliation:** backfills, replays, drift repair, and deletion management across all related copies.
- **Operational cost and requirements:** trading extra writes/storage for faster reads while monitoring latency, projection lag, correctness, and security.

Good design does not try to keep every copy identical at all costs. It ensures **every value has the right meaning and owner**, while read-optimized structures **reflect the appropriate source within committed consistency bounds**, verifiable and recoverable when failures happen.
