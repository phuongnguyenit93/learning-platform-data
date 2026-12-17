# Drift Risks, Synchronization Strategies, and Update Costs

In a sales system, an order's total amount can be calculated by summing its line items. Running that aggregation every time an order is opened forces the application to read multiple records. To make the order list page load faster, the development team decides to store an extra `cached_total_vnd` column right in the `orders` table.

Reading may now be simpler. Yet a new question emerges: **if a line item is inserted, updated, or deleted without updating the total, which value is right?**

That is the central trade-off of **denormalization**: intentionally storing redundant, precomputed, or query-optimized data structures to cut read costs, in exchange for managing **drift risks**, **synchronization mechanisms**, and **write/update costs**.

This lesson belongs to the **Denormalization** chapter of **DATABASE_FUNDAMENTALS**. Learners connect concepts of relational tables, keys, integrity constraints, normalization, SQL, transactions, concurrency, and indexes to decide when to denormalize, choose consistency levels, and operate derived data. Practical examples use **PostgreSQL**; architectural concepts are general, whereas syntax, locking behavior, and materialized view capabilities vary by DBMS.

## 1. What Is Denormalization and Why Use It?

**Normalization** seeks to split data according to entities and their dependencies to curb redundancy and insert, update, and delete anomalies. For instance, customer names belong in `customers`; line items belong in `order_items`; order totals can be computed from line items.

**Denormalization** is **intentionally** introducing redundant data, precomputed values, grouped data, or read-optimized structures into the storage model. Goals may include reducing `JOIN`s, avoiding aggregation queries, shortening read paths, serving reports, or supporting caches/read models.

Examples:

- Storing `orders.cached_total_vnd` instead of computing `SUM(order_items.line_total_vnd)` in every list query.
- Storing `products.category_name_cache` alongside the category ID so a screen does not have to join `categories`.
- Maintaining a `daily_sales` table aggregating daily revenue from confirmed orders.
- Creating a **materialized view** holding `GROUP BY` results.
- Syncing info from transactional tables to a search index or dedicated read model.

**Denormalization does not mean "dropping constraints" or "flawed design" by default.** It can be a sound choice when measured and backed by a maintenance plan. However, "fewer JOINs" **does not guarantee** faster performance across every DBMS or query: indexed key JOINs can be very efficient, while redundant data makes writes and index maintenance costlier.

### 1.1. Easily Confused Data Forms

| Data form | Example | Role | Must always equal current source value? |
| --- | --- | --- | --- |
| **Source data (source of truth)** | `order_items.quantity` and `unit_price_at_purchase` | Place confirming business facts | Serves as the reference per chosen rules |
| **Denormalized copy** | Current customer name copied onto each order | Optimizes reads, yet repeats truth in `customers` | **Yes**, if defined as "current name" |
| **Pre-stored derived data** | `orders.cached_total_vnd` | Result computed from order lines | **Yes**, if required to reflect current order lines |
| **Intentional historical snapshot** | `unit_price_at_purchase` | Records unit price agreed at purchase | **No**, need not match current product price |
| **Read model / projection** | Aggregated record for dashboard display | Serves one query pattern | Depends on refresh contract and accepted lag |
| **Cache** | Order list JSON in Redis | Temporary copy for fast access | May be allowed to go stale for a defined window |
| **Materialized view** | Per-order total refreshed periodically | Physically stored query result | Accurate as of refresh time, not necessarily real-time |

Distinguishing **historical snapshots** from **copies of current data** is crucial. If today's list price is 150,000 VND yet an order confirmed last week bought at 125,000 VND, `unit_price_at_purchase = 125000` is **not drift**. It is the truth at purchase time. Conversely, if `cached_total_vnd` is defined as the sum of current order lines and does not equal that sum, we have **drift between derived data and source data**.

## 2. Diagram of Source of Truth and Copies

Let us use a small e-commerce model:

```mermaid
flowchart TD
    P["products<br/>Current list price"] -->|"Select price on line creation"| I["order_items<br/>Quantity + price at purchase"]
    C["customers<br/>Current customer info"] --> O["orders<br/>Order key, customer, status"]
    I -->|"SUM(line_total_vnd)"| T["orders.cached_total_vnd<br/>Pre-stored total"]
    I -->|"Reports / aggregations"| R["Materialized view / summary table"]
    O -->|"Change events"| E["Outbox / CDC"]
    E -->|"Async sync"| X["Read model / cache / search index"]
    T --> Q["Fast order list page"]
    R --> D["Analytics dashboard"]
    X --> S["Search API"]
```

In the diagram:

1. `order_items` holds **quantity** and **unit price applied to the transaction**.
2. Order totals are **computed** from line items. If also stored on `orders`, you must define who may update it and when it is considered accurate.
3. Summary tables and search systems can be updated on schedules or via events, yet may **lag behind the source**.
4. Current product data must not be used to arbitrarily recompute prices on historical orders.

A design should document **where each value originates**, **who writes it**, **when it refreshes**, and **how stale it is allowed to get**.

## 3. How Does Drift Occur?

**Drift (data inconsistency/drift)** in this lesson refers to a state where two representations of **the same fact required to stay synchronized** no longer satisfy their correspondence rule.

Source example:

```text
order_items of order 1001:
    line 1: 2 × 125,000 = 250,000
    line 2: 1 ×  45,000 =  45,000

Correct line sum        = 295,000 VND
orders.cached_total_vnd = 295,000 VND
```

If line 1 changes quantity from 2 to 3, the line sum must be:

```text
3 × 125,000 + 1 × 45,000 = 420,000 VND
```

If `cached_total_vnd` remains 295,000, the data has drifted by **125,000 VND** under the total rule under consideration.

### 3.1. Four Basic Anomalies

| Scenario | Source data changes | How is the copy wrong? |
| --- | --- | --- |
| **Insert anomaly** | Add a 45,000 line item | Stored total does not increase |
| **Update anomaly** | Edit quantity 2 → 3 | Stored total keeps old value |
| **Delete anomaly** | Remove a line item | Stored total still includes deleted line's amount |
| **Rule / version drift** | New total must include tax or exclude canceled orders | Old copy still reflects an outdated formula |

A copy can also drift due to:

- Data import scripts or backfill jobs **bypassing normal sync paths**.
- Users updating via multiple APIs/workers applying inconsistent rules.
- A transaction writing source data and **crashing** before updating the summary table.
- Event consumers processing messages **twice**, **missing** them, or **out of order**.
- Refresh schedules halting, causing extended lag.
- Two transactions reading a stale value and overwriting each other's results.
- Systems reading from a lagging replica, seeing state different from primary.
- Caches expiring late or invalidation skipping keys.
- Mismatched filter conditions between source and copy, e.g., one side includes `cancelled` orders while the other excludes them.

### 3.2. Consequences Go Beyond Broken UI

Depending on the data, drift can cause:

- **User experience issues:** stale order counts, images, or category names.
- **Operational issues:** revenue dashboards and reconciliations disagree.
- **Financial issues:** requested payment amounts differ from valid order data.
- **Authorization issues:** revoked roles/permissions remain active in permission caches.
- **Inventory issues:** available stock read from lagging copies causes overselling decisions.
- **Legal / audit issues:** inability to explain the origin of an amount or status change.

Even among denormalized copies, **drift tolerance varies**. A view-count cache can tolerate brief lag; balances, inventory used for confirming orders, or sensitive access rights usually require stricter guarantees.

## 4. Three Synchronization Levels to Distinguish

When saying "synchronized," specify *when* the copy becomes consistent with the source.

| Model | Common mechanism | When do readers see new values? | Trade-offs |
| --- | --- | --- | --- |
| **In-transaction sync (transactional)** | Write source and copy in same DB transaction | Upon transaction commit, both take effect within DBMS guarantees | Slower writes, longer locks, complex write logic |
| **Event-driven async sync (eventual consistency)** | Outbox/CDC/queue → consumer updates projection | After event delivery and processing | Lighter write path, yet has lag, retries, duplicates/out-of-order |
| **Periodic or on-demand refresh** | Batch job, `REFRESH MATERIALIZED VIEW`, cache rebuild | When refresh completes | Batched computation; can stay stale longer and cause load spikes |

**Strong sync does not mean every external copy matches instantly.** A DBMS transaction has its own boundary; external caches, search services, and data warehouses generally do not join the same commit.

### 4.1. Choosing Consistency Level Using Business Questions

Ask:

1. **Is the value used to decide/record money, inventory, permissions, or a critical invariant?**
2. **If a user writes and immediately reads back, must they see the new result right away?**
3. **How much lag is permitted: zero post-commit, a few seconds, or until next refresh?**
4. **If the copy is wrong/stale, is there a fallback read from source or safe rejection path?**
5. **Who owns handling sync failures and reconciliation?**

Do not answer with slogans like "eventual consistency is faster" or "transactions are always better." An hourly aggregate may work great for trend reports yet be unsuitable as the sole condition for approving a payment.

## 5. PostgreSQL Dataset: Normalized Model and Pre-Stored Total

Now let us create a runnable example from scratch in an empty practice schema. The name `cached_total_vnd` is intentionally explicit to remind readers it is a **derived result**, not an independent source.

```sql
CREATE TABLE customers (
    customer_id   BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
                  CHECK (btrim(customer_name) <> '')
);

CREATE TABLE products (
    product_id        BIGINT PRIMARY KEY,
    product_name      TEXT NOT NULL,
    current_price_vnd NUMERIC(14, 2) NOT NULL
                      CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id         BIGINT PRIMARY KEY,
    customer_id      BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status           TEXT NOT NULL DEFAULT 'draft'
                     CHECK (status IN ('draft', 'confirmed', 'cancelled')),
    cached_total_vnd NUMERIC(18, 2) NOT NULL DEFAULT 0
                     CHECK (cached_total_vnd >= 0),
    version          BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL REFERENCES orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    product_id     BIGINT NOT NULL REFERENCES products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14, 2) NOT NULL CHECK (unit_price_vnd >= 0),
    line_total_vnd NUMERIC(18, 2)
                   GENERATED ALWAYS AS (quantity * unit_price_vnd) STORED,
    PRIMARY KEY (order_id, line_no)
);
```

### 5.1. Declared Data Rules

- `orders.order_id`, `products.product_id`, and `customers.customer_id` are primary keys.
- `order_items` has composite primary key `(order_id, line_no)` and foreign keys to orders and products.
- Quantities must be positive; prices non-negative.
- `line_total_vnd` is a **generated column from two columns in the same row**; the app need not write it independently.
- `cached_total_vnd` is a **multi-row aggregate**. `CHECK (cached_total_vnd >= 0)` only bans negative numbers; **it does not prove this total equals the sum of `order_items`**.
- `version` is an incrementing order version used when emitting events/syncing projections. It is only useful if write paths obey version-increment rules.

**Do not use current list prices to recompute historical orders.** `products.current_price_vnd` can change; `order_items.unit_price_vnd` records the price applied to the line when established. That is an **intentional price snapshot**. In real applications, permissions for editing prices on confirmed orders must also be defined.

### 5.2. Creating Customer, Products, and an Empty Order

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (10, 'An');

INSERT INTO products (
    product_id, product_name, current_price_vnd
) VALUES
    (101, 'Basic SQL Book', 125000.00),
    (102, 'Study Notebook',  45000.00);

INSERT INTO orders (order_id, customer_id)
VALUES (1001, 10);
```

A newly created order has no lines yet, so a total of 0 is valid under this model's convention. However, a `confirmed` order may need an extra check requiring "at least one line" or a dedicated confirmation policy.

### 5.3. Inserting Lines and Updating the Copy in One Transaction

```sql
BEGIN;

-- Example protocol: every flow modifying order lines
-- must lock the orders row before modifying order_items.
SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES
    (1001, 1, 101, 2, 125000.00),
    (1001, 2, 102, 1,  45000.00);

-- After source data changes, recompute the copy.
UPDATE orders AS o
SET cached_total_vnd = (
        SELECT COALESCE(SUM(i.line_total_vnd), 0)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    version = version + 1
WHERE o.order_id = 1001;

COMMIT;
```

Post-commit result: `cached_total_vnd = 295000.00`, `version = 1`.

**Why in the same transaction?** Either **both line inserts and total update** commit, or both roll back on error, per PostgreSQL transaction guarantees. This protects atomicity for two representations within the **same DB**.

**Why lock the `orders` row first?** If every path editing the same order follows the protocol of locking the parent row before writing lines and summing, updates to **the same order** serialize on that lock. This reduces the chance of one transaction computing a sum while another mutates the line set. This rule is reliable only if **every relevant write path** complies; transaction isolation and retry errors must be handled by the application.

### 5.4. Verifying the Total After Writing

```sql
SELECT
    o.order_id,
    o.cached_total_vnd,
    COALESCE(SUM(i.line_total_vnd), 0) AS computed_total_vnd,
    o.version
FROM orders AS o
LEFT JOIN order_items AS i
    ON i.order_id = o.order_id
WHERE o.order_id = 1001
GROUP BY o.order_id, o.cached_total_vnd, o.version;
```

| order_id | cached_total_vnd | computed_total_vnd | version |
| ---: | ---: | ---: | ---: |
| 1001 | 295000.00 | 295000.00 | 1 |

Here, reading `cached_total_vnd` on `orders` avoids aggregating `order_items`, yet **guaranteeing** the total stays right costs extra writes and an explicit update protocol.

## 6. Reproducing Drift Without Corrupting Sample Data

Let us test a buggy operation that **edits only the source** and forgets the stored total, inside a transaction that will roll back:

```sql
BEGIN;

UPDATE order_items
SET quantity = 3
WHERE order_id = 1001 AND line_no = 1;

SELECT
    o.order_id,
    o.cached_total_vnd,
    COALESCE(SUM(i.line_total_vnd), 0) AS computed_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i ON i.order_id = o.order_id
WHERE o.order_id = 1001
GROUP BY o.order_id, o.cached_total_vnd;

ROLLBACK;
```

Inside the transaction, the output is:

| cached_total_vnd | computed_total_vnd |
| ---: | ---: |
| 295000.00 | 420000.00 |

The discrepancy is **−125000.00** taking `cached_total_vnd − computed_total_vnd`. After `ROLLBACK`, the quantity change is discarded and the sample reverts to 295,000.

**Users do not have to run "buggy SQL" for drift to happen:** in multi-flow systems, one API forgetting to update the cache suffices. If that `UPDATE order_items` were **committed** without updating the total, drift would persist until repaired.

### 6.1. Reading Through Two Paths Can Yield Two Results

```sql
-- Fast read path, checks only pre-stored value.
SELECT order_id, cached_total_vnd
FROM orders
WHERE order_id = 1001;

-- Source path, computes from order lines.
SELECT COALESCE(SUM(line_total_vnd), 0) AS total_vnd
FROM order_items
WHERE order_id = 1001;
```

Without drift, both return `295000.00`. When a write path misses syncing, the two queries diverge. You must define **which path governs transactions** in the system. In this model, **the computation from `order_items`** verifies the total formula; `orders.cached_total_vnd` is purely a derived copy.

## 7. Strong Sync: Updating Within the Same Transaction

The most direct approach is having **every source mutation trigger the copy update** within the same PostgreSQL transaction.

### 7.1. Safe Quantity-Edit Workflow Under the Chosen Protocol

```sql
BEGIN;

SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

UPDATE order_items
SET quantity = 3
WHERE order_id = 1001
  AND line_no = 1;

UPDATE orders AS o
SET cached_total_vnd = (
        SELECT COALESCE(SUM(i.line_total_vnd), 0)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    version = version + 1
WHERE o.order_id = 1001;

-- ROLLBACK keeps the sample intact for later exercises.
ROLLBACK;
```

**In real applications, use `COMMIT` when all business checks pass.** The illustration uses `ROLLBACK` to leave lesson data unchanged. If committed, `cached_total_vnd` after update would be 420,000.

When mutating an order line, a **same-transaction policy** must cover:

1. Inserting a line.
2. Increasing/decreasing quantity.
3. Changing applied unit price when still allowed.
4. Deleting a line.
5. Moving a line from one order to another if allowed by the model.
6. Changing total formulas (taxes, discounts) via verified migrations.

Handling only `INSERT` while ignoring `UPDATE`/`DELETE` yields an **incomplete** synchronization mechanism.

### 7.2. Full Recomputation vs. Delta Updates

Two strategies exist:

**Recompute:**

```text
cached_total = SUM(line_total of all existing lines)
```

Advantages: easy to understand and can **heal prior drift** if the formula is right. Trade-off: editing one line may require reading many lines of that order; order size affects cost.

**Delta update:**

```text
cached_total_new = cached_total_old + delta

INSERT new line: delta = +line_total_new
DELETE old line: delta = -line_total_old
UPDATE line:     delta = line_total_new - line_total_old
```

Advantage: usually avoids re-reading all lines to compute totals. However, you must accurately determine **before/after values**, handle order-key moves, prevent double-applying deltas, and maintain proper transactions and locking.

Example **illustrating only adding a new line inside a transaction**:

```sql
BEGIN;

SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES (1001, 3, 102, 2, 45000.00);

UPDATE orders
SET cached_total_vnd = cached_total_vnd + 90000.00,
    version = version + 1
WHERE order_id = 1001;

SELECT cached_total_vnd
FROM orders
WHERE order_id = 1001;

ROLLBACK;
```

Within this transaction, the total rises from 295,000 to **385,000**; rollback restores sample state. Using `UPDATE ... SET cached_total_vnd = cached_total_vnd + delta` in the DBMS avoids the bug of **reading an old number out to the app and overwriting with an absolute number** under contention, yet you must still protect **atomicity of line insert + delta application** and have a retry policy.

### 7.3. Why `SELECT` First Then `UPDATE` Later Is Insufficient

Consider two concurrent transactions both reading total 100,000:

```text
T1 reads cached_total = 100,000
T2 reads cached_total = 100,000

T1 computes +20,000 and writes 120,000
T2 computes +30,000 and writes 130,000

Desired value after both is 150,000,
but final total can end up as 130,000 if T2 overwrites T1.
```

This is a **lost update** at the read–modify–write layer. Solutions include:

- Using **relative SQL updates**: `SET cached_total = cached_total + :delta` in the source transaction.
- Locking target rows with `SELECT ... FOR UPDATE` before reading/computing.
- Using **optimistic concurrency control**, such as checking `version` in the `UPDATE` predicate and retrying if affected rows equal 0.
- Setting appropriate transaction isolation levels and implementing retry logic on DBMS conflicts/serialization failures.

Never assume simply opening `BEGIN ... COMMIT` without a concurrency protocol prevents all overwrites. **Atomicity** and **isolation** are distinct aspects of transactions.

### 7.4. One Rule Maintained by One Primary Mechanism

If the application already adds `delta`, while a DBMS trigger **also adds `delta`** after each line insert, totals will be added **twice**.

Example:

```text
Insert 50,000 line
Trigger +50,000
App also +50,000
=> Total wrongly rises by 100,000
```

Thus, explicitly designate **who owns updating the copy**: standardized app/transaction layer, DBMS trigger, or event consumer. Multiple layers may support one another (e.g., reconciliation), but must not apply the same non-idempotent transformation concurrently without coordination.

## 8. DBMS Triggers: Fewer Omissions, Higher Complexity

**Triggers** execute automatically on `INSERT`, `UPDATE`, or `DELETE` on source tables to update summary tables in the same DBMS transaction. When all writes pass through the DBMS and triggers are configured properly, they avoid forcing every API to remember cache updates.

However, triggers are not a "silver bullet":

- Must handle **all inserts, updates, deletes**, and edge cases.
- For `UPDATE` changing `order_id`, subtract from the old order total and add to the new order total.
- Triggers must avoid recursion loops or redundant recomputations.
- Extra internal writes lengthen transactions and cause contention.
- Trigger errors fail the entire source operation, which is right for certain invariants yet must be handled by the app.
- Lock ordering when updating multiple orders must be standardized to reduce **deadlock** risk.
- Bulk loads, replication, or maintenance tasks may have special rules affecting whether triggers fire; verify configuration carefully.

### 8.1. Delta Trigger Algorithm Outline

```text
AFTER INSERT order_items:
    increment cached_total of new order_id by NEW.line_total

AFTER DELETE order_items:
    decrement cached_total of old order_id by OLD.line_total

AFTER UPDATE order_items:
    if order_id unchanged:
        delta = NEW.line_total - OLD.line_total
        add delta to same order's total
    if order_id changed:
        subtract OLD.line_total from old order
        add NEW.line_total to new order

In all cases:
    update in same transaction,
    handle versions and lock ordering,
    verify business limits.
```

This is **design pseudocode**, not a directly runnable PostgreSQL trigger. The lesson aims to explain **drift risks and update costs**, not present every production trigger execution branch.

### 8.2. When Should Triggers Be Chosen?

Consider triggers when:

- Multiple applications or jobs write to the same source table and routing all through a single app function is hard to enforce.
- Invariants between source and aggregate must hold **within the same DBMS transaction**.
- Trigger complexity remains manageable with thorough tests for insert/update/delete/rollback/concurrency.

If aggregations are huge, sources span independent services, or lag is acceptable, an **asynchronous read model** may fit better—while accepting and managing **copy staleness**.

## 9. Asynchronous Sync via Events and Transactional Outbox

A system may store transactional data in PostgreSQL while wanting to update dashboards, caches, or search indexes elsewhere. Trying to send HTTP/messages to external systems **inside the same business flow** introduces the **dual-write** problem:

```text
1. COMMIT order changes to database succeeds.
2. Sending event to search system fails.
3. Database is right; search system remains stale.
```

Reversing the order does not solve it either: if sending the event succeeds and the **database transaction rolls back**, the external system updates based on a change that was never committed.

### 9.1. What Does Transactional Outbox Solve?

**Transactional outbox** saves an event record into an **outbox table in the same transaction** as the business mutation. Post-commit, a separate worker forwards committed events to a queue/consumer.

```mermaid
flowchart LR
    A["Edit order request"] --> TX["PostgreSQL transaction"]
    TX --> SRC["Write order_items / orders"]
    TX --> OB["Write outbox event"]
    SRC --> COMMIT["COMMIT or ROLLBACK together"]
    OB --> COMMIT
    COMMIT -->|"Committed"| W["Outbox publisher"]
    W --> MQ["Queue / stream"]
    MQ --> CONS["Idempotent consumer"]
    CONS --> PROJ["Projection / cache"]
    CONS --> MET["Monitor lag, retries, reconciliation"]
```

Outbox bridges the gap **between data commit and recording the intent to emit an event** inside one DB. It **does not automatically guarantee** every consumer processes strictly once, never errors, never sees out-of-order events, or updates instantaneously.

### 9.2. Minimal Outbox Table in PostgreSQL

```sql
CREATE TABLE projection_outbox (
    event_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aggregate_type    TEXT NOT NULL,
    aggregate_id      BIGINT NOT NULL,
    event_type        TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    payload           JSONB NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    delivered_at      TIMESTAMPTZ
);
```

**Illustrative** example updating total and writing an outbox event in one transaction. `ROLLBACK` at the end intentionally preserves data for subsequent exercises; in real applications, valid operations `COMMIT` so both data and event persist together.

```sql
BEGIN;

SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

UPDATE order_items
SET quantity = 3
WHERE order_id = 1001
  AND line_no = 1;

UPDATE orders AS o
SET cached_total_vnd = (
        SELECT COALESCE(SUM(i.line_total_vnd), 0)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    version = version + 1
WHERE o.order_id = 1001;

INSERT INTO projection_outbox (
    aggregate_type, aggregate_id, event_type,
    aggregate_version, payload
)
SELECT
    'order',
    o.order_id,
    'order_changed',
    o.version,
    jsonb_build_object(
        'order_id', o.order_id,
        'cached_total_vnd', o.cached_total_vnd,
        'version', o.version
    )
FROM orders AS o
WHERE o.order_id = 1001;

-- Use COMMIT to persist both data and outbox in real usage.
ROLLBACK;
```

If the transaction **commits**, the publisher has an event to emit; if it **rolls back**, neither the total update nor the event exists afterward. Consumers should act only on committed events.

### 9.3. Consumers Must Handle Duplicate Messages

In real event delivery systems, a worker might write a projection yet **fail to acknowledge completion** to the queue before restarting. The event gets redelivered. If the consumer applies "add 50,000" **twice**, the cache breaks.

A sound design:

- Each event carries a unique `event_id`.
- Consumer persists processed marks keyed by `(consumer_name, event_id)` in an appropriate store.
- Write the processed mark and update the projection in **one transaction at the projection store**, or use an equivalent idempotent update.
- If the same event arrives again, do not reapply the delta.
- If the projection needs only the latest state, apply a **versioned full-state upsert** rather than raw deltas.

Example tracking table in PostgreSQL:

```sql
CREATE TABLE applied_projection_events (
    consumer_name TEXT NOT NULL,
    event_id      BIGINT NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

A consumer can begin with `INSERT ... ON CONFLICT DO NOTHING RETURNING ...` and **apply effects only if a new mark was inserted**, in the same transaction as the projection. This pattern requires both the mark and projection to participate in an appropriate transaction; across two independent stores, pick another idempotency/reconciliation mechanism. Never carelessly claim **end-to-end "exactly once"** solely because an event key exists.

### 9.4. Out-of-Order Events and Versioning

Suppose two events for order 1001:

```text
event A: version = 7, total = 250,000
event B: version = 8, total = 300,000
```

If a consumer receives **B before A** and overwrites unconditionally, the final projection reverts to 250,000 even though the latest version is 8. Enforce:

```text
Apply event state only if:
    incoming_version > stored_version
or another proven merge/ordering rule holds.
```

This condition works if every aggregate has a **monotonically increasing, reliable version**, and every event reflects the corresponding state. A stream of delta events requires stricter rules than applying the latest snapshot.

### 9.5. Retries, Dead-Letter Queues, and Reconciliation

An asynchronous pipeline needs:

1. Retries with backoff for transient errors.
2. Deduplication against reapplying effects.
3. Per-entity event ordering rules when needed.
4. Monitoring of queue depth, consumer errors, and update lag.
5. Isolating persistently failing events for investigation (dead-letter/quarantine).
6. **Rebuild/reconciliation** to recover if projections are lost or corrupted.

Eventual lag does not automatically have a fixed upper bound. If business rules promise projection updates within a threshold, **measure and monitor it in practice**, along with fallback behavior when thresholds are breached.

## 10. Materialized Views and Periodic Refresh

Another option is avoiding storing a cache column in `orders` and letting the DBMS store an aggregate query's results in a **materialized view**.

PostgreSQL:

```sql
CREATE MATERIALIZED VIEW order_totals_mv AS
SELECT
    o.order_id,
    COALESCE(SUM(i.line_total_vnd), 0)::NUMERIC(18, 2)
        AS computed_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i ON i.order_id = o.order_id
GROUP BY o.order_id;
```

This holds totals from **creation/refresh time**, not changing immediately on every `UPDATE order_items`. Reading:

```sql
SELECT order_id, computed_total_vnd
FROM order_totals_mv
WHERE order_id = 1001;
```

Right after creation from the sample data, the result is 295,000.

### 10.1. Refreshing Results

```sql
REFRESH MATERIALIZED VIEW order_totals_mv;
```

The command recomputes data from the view's defining query per PostgreSQL mechanics. Note that refreshing incurs read/compute/write costs, and execution mode can affect concurrent reads.

To use `CONCURRENTLY` in PostgreSQL, meet the DBMS prerequisites, including **an already-populated materialized view** and a **qualifying unique index**:

```sql
CREATE UNIQUE INDEX ux_order_totals_mv_order_id
ON order_totals_mv (order_id);

-- When PostgreSQL conditions are met:
REFRESH MATERIALIZED VIEW CONCURRENTLY order_totals_mv;
```

Do not treat `CONCURRENTLY` as free or making data "real-time." Data still reflects state **at the corresponding refresh time**; performance, locks, concurrent refresh limits, and index prerequisites must be verified against your DBMS/version.

### 10.2. When Do Materialized Views Fit?

| Scenario | Assessment |
| --- | --- |
| Daily revenue reports tolerating lag until next refresh | Usually worth considering |
| High-read dashboard lists with expensive aggregations | Can fit if staleness is disclosed |
| Values used to charge money / post ledger entries right after write | **Should not** rely solely on a potentially stale view |
| Source updates continuously; full refresh too expensive | Consider incremental aggregates/read models or alternate queries |

A **regular view** in PostgreSQL stores a query definition and computes on read per execution semantics; a **materialized view** stores results requiring refreshes. Do not equate the two simply because both contain `VIEW`.

## 11. Caches and Invalidation Strategies

Caches commonly appear to lower read latency or DBMS load, such as caching order details requested repeatedly within a minute.

Three common patterns:

### 11.1. Cache-Aside

```text
Read:
    if cache hit -> return cache
    if cache miss -> read source DB, populate cache, return result

Write:
    update source DB
    invalidate related cache after successful write
```

Advantages: simple and caches only accessed keys. Risk: a **race window** between reading/populating cache and invalidation. One request may read stale data and write it into the cache after a write flow deleted the cache key. If strong consistency is needed, resolve this race via versioning, locks, update protocols, or reading from source.

### 11.2. TTL (Time-to-Live)

Sets cache expiration after a duration. TTL bounds an entry's lifetime **if the cache enforces it properly and nothing extends stale entries**; it does not guarantee every read sees fresh data right after commit.

With a 5-minute TTL, a copy can stay stale for nearly 5 minutes in the worst case assuming the entry populated right before a mutation. The 5-minute figure here is **merely a configuration example**, not a recommended threshold for financial data.

### 11.3. Write-Through, Write-Behind, and Failures

- **Write-through:** writes update primary storage and cache within one workflow. Define what happens if one succeeds and the other fails.
- **Write-behind / write-back:** data writes to one layer first and flushes asynchronously elsewhere. Lowers write-path latency, yet requires designing durability, ordering, retries, and error handling.
- **Event-based invalidation:** after source data changes, emit "order 1001 changed" so caches evict or rebuild entries.

**A cache is not the source of truth** merely because it responds quickly. For sensitive decisions like permission checks, checkout prices, or balances, build safeguards against stale data.

## 12. Update Costs: More Than Just One Extra `UPDATE`

Denormalization usually saves read work by **shifting part of the cost to the write path**, or to sync/refresh jobs. To evaluate properly, consider the entire data lifecycle.

### 12.1. Costs That Commonly Increase

| Cost type | Cause | How to spot it |
| --- | --- | --- |
| **Write count** | One source change must write one or more copies | Write statement counts, transaction logs/WAL, IOPS |
| **Write latency** | Summing, holding locks, waiting on indexes/triggers/commits | Write-path p50/p95/p99 latency |
| **Lock contention** | Concurrent transactions updating a hot aggregate row | Lock waits, deadlocks, throughput drops |
| **Indexes and WAL** | Copies have columns/indexes; updates rewrite records | Index size, WAL volume, vacuum/compaction |
| **Storage space** | Duplicating values across many rows/documents | Table and backup sizes |
| **CPU / recomputation** | `SUM`/`GROUP BY` or full summary table refreshes | CPU, background queries, job duration |
| **Event infrastructure** | Queues, publishers, consumers, retries, dedup stores | Queue depth, consumer lag, ops overhead |
| **Repairing errors** | Reconciliation, backfill, customer support | On-call time, mismatched row counts |
| **Schema change cost** | Formulas and copies must upgrade together | Migration time, number of write paths/read models |
| **Testing cost** | Must test concurrency, network faults, crashes, retries, ordering | Integration/chaos test suites |

**Never count only the cost of a single SQL statement.** A copy may span millions of rows and multiple indexes; adding one "convenient" attribute increases replication traffic, backup sizes, and recovery durations.

### 12.2. Fan-Out: One Source Value Changes, How Many Copies Must Update?

Suppose product names are copied onto every order line.

```text
products.product_name          = "Basic SQL Book"
order_items.product_name_cache = "Basic SQL Book"
```

If a product appears in **20,000 order lines**, renaming that product forces updating **20,000 copies** if the copy is defined as "current name." In a normalized design, renaming in `products` updates a single row while queries pull the new name via `JOIN`.

This is **write amplification**: one logical change at the source triggers many physical writes. For historical copies ("product name shown at purchase"), **do not update to match current names**; that is a different business rule.

To estimate potentially impacted rows on our lesson's `order_items` source data:

```sql
SELECT product_id, COUNT(*) AS referring_lines
FROM order_items
GROUP BY product_id
ORDER BY referring_lines DESC, product_id;
```

This query **counts referencing lines** without assuming the table currently stores `product_name_cache`. Large counts reveal potential fan-out if you decide to duplicate a current attribute.

### 12.3. Updating a Hot Aggregate Row

If every sales transaction updates `daily_sales(total_vnd)` for **the same day**, that day's record becomes a **hot row**:

```text
Transaction A ──┐
Transaction B ──┼──> Concurrent UPDATE on today's daily_sales
Transaction C ──┘
```

Writing to a single summary row makes reads ultra-fast, yet multiple writers contend on the exact same row. Solutions may include:

- Computing sums on read if traffic is still modest.
- Maintaining sharded/partitioned sums and aggregating on read.
- Batching events asynchronously into periodic updates.
- Maintaining summary tables at finer time intervals or smaller groups.
- Selecting suitable locking and transactions if strong consistency is needed.

Each solution brings its own cost and complexity. There is no "denormalization = faster" across both reads and writes.

## 13. A Simple Quantitative Model to Evaluate Trade-Offs

Suppose a screen is accessed **500,000 times/day**. Reading from pre-aggregated data cuts **4 ms latency** compared to line aggregation in a realistic test environment. Daily there are **10,000 source updates**, and maintaining the copy adds an average of **2 ms processing on the write path**.

Cumulative request-time estimate:

```text
Read latency saved:
    500,000 × 4 ms = 2,000,000 ms
                   = 2,000 cumulative seconds/day

Write latency added:
     10,000 × 2 ms = 20,000 ms
                   = 20 cumulative seconds/day
```

**Do not automatically conclude "100× better."** This merely sums per-request wait times, **not** directly measuring CPU, I/O, infrastructure cost, or capacity. Requests run concurrently; a few ms may be network/lock waiting rather than independent compute consumption. You must also account for queue, refresh, log, backup, repair costs, and p99 effects.

A real evaluation table needs at minimum:

| Quantity | What to measure? |
| --- | --- |
| Read frequency | Requests/sec, hourly distribution, p95/p99 |
| Write frequency | Updates/inserts/deletes, collision rate on same aggregate |
| Base read path cost | Latency, CPU, buffer reads, rows scanned |
| Denormalized read path cost | Latency, cache hit ratio, bytes returned |
| Extra write path cost | Latency, WAL/IOPS, lock waits, deadlocks |
| Copy storage | Total table/index/backup bytes, growth rate |
| Data quality | Mismatched counts/values, copy age, recovery duration |
| Required consistency level | Read-your-writes, lag bounds, fallback |

### 13.1. Rough Storage Estimate

If an attribute averaging **200 bytes** is copied across **2 million rows**, raw added data alone is roughly:

```text
200 bytes × 2,000,000 = 400,000,000 bytes
                      ≈ 400 MB (decimal)
```

This figure **excludes** row/page overhead, indexes, WAL, replication, backups, row versioning, and compression. Nor does it tell whether the copy consumes exactly 400 MB on disk, as storage engines differ across DBMSs.

To decide, measure actual disk sizes after populating workload-like datasets and verify whether read gains justify increased storage and operational costs.

## 14. Drift from Transactions and Isolation Levels

Even within a single DBMS, **concurrent reads and writes** can yield surprising outcomes if a designer looks at only one SQL statement at a time.

### 14.1. Atomicity Does Not Mean All Read–Modify–Write Logic Is Safe

Suppose two transactions concurrently recompute the total for the same order by reading lines before acquiring necessary locks. One transaction might use a **snapshot missing the other transaction's changes**; ultimately one write leaves the aggregate wrong if the update workflow is uncoordinated.

A sound protocol in our illustrative model:

```text
BEGIN
    SELECT orders WHERE order_id = X FOR UPDATE
    Mutate order_items of X
    Recompute or apply delta to X's total
    Increment version and write outbox if needed
COMMIT
```

**Condition:** all other write paths must also lock the parent row before editing an order's lines, including background scripts. In PostgreSQL, transactions using stricter isolation levels like `REPEATABLE READ`/`SERIALIZABLE` may require retries on conflicts; never rely on this simplified description to skip concurrency testing.

### 14.2. Updating Multiple Aggregates Easily Causes Deadlocks

Moving a line from order X to Y may require updating two totals. If transaction A locks X then Y while transaction B locks Y then X, the two may wait on each other and create a **deadlock**.

Reduce risk by:

- Enforcing a consistent lock order, e.g., locking smaller `order_id` before larger `order_id`.
- Keeping transactions short.
- Updating only genuinely affected aggregates.
- Having a retry policy for deadlock/serialization errors.
- Logging and monitoring conflict counts.

Adding cached totals on parent rows can force operations that previously touched two independent lines to now contend on shared parent total rows.

### 14.3. Reading Copies on a Replica

Source data and caches in the same primary DB may commit atomically, yet an asynchronously replicated **read replica** may still display an older version for a window. A client writing to primary and immediately reading from a replica may not see its own update.

Distinguish:

- **Internal drift between two representations** of one committed state.
- **Staleness of an entire DB replica** relative to primary.
- **Staleness of an external projection** relative to the source database.

All three affect what users observe, yet their remedies differ. If *read-your-writes* is required, read from primary, use versions/watermarks, or leverage consistency mechanisms provided by your architecture.

## 15. Reconciling and Repairing Drifted Copies

A well-built denormalized system **does not merely try to prevent bugs**; it also equips itself to **detect, quantify, and repair** drift when it happens.

### 15.1. Query Detecting Incorrect Totals

With our PostgreSQL dataset, the following query compares pre-stored totals against recomputations from the source:

```sql
SELECT
    o.order_id,
    o.cached_total_vnd,
    COALESCE(SUM(i.line_total_vnd), 0)::NUMERIC(18, 2)
        AS source_total_vnd,
    o.cached_total_vnd
      - COALESCE(SUM(i.line_total_vnd), 0) AS difference_vnd
FROM orders AS o
LEFT JOIN order_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id, o.cached_total_vnd
HAVING o.cached_total_vnd IS DISTINCT FROM
       COALESCE(SUM(i.line_total_vnd), 0);
```

When sync is healthy and sample data unaltered, the result is **0 rows**. If an order has a wrong cache, the query returns its ID and discrepancy.

Why use `IS DISTINCT FROM`? In PostgreSQL, it has well-defined comparison semantics even with `NULL`s. In this schema `cached_total_vnd` is `NOT NULL` and `COALESCE` turns empty sums into 0, so standard inequality could work too; this syntax clearly signals reconciliation intent across schema evolutions.

**However, reconciliation also needs a consistent snapshot.** When concurrent transactions are mutating data, read timing and isolation levels can expose intermediate states or valid architectural lag. For eventually consistent projections, compare by **version/watermark** rather than expecting millisecond-by-millisecond equality.

### 15.2. Controlled Repair of a Single Order

```sql
BEGIN;

SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

UPDATE orders AS o
SET cached_total_vnd = (
        SELECT COALESCE(SUM(i.line_total_vnd), 0)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    version = version + 1
WHERE o.order_id = 1001;

COMMIT;
```

This workflow recomputes from source within one transaction. It works **when the formula and source data are accurate**, proper locking is used, and no other consumer overwrites with stale copies. Incrementing the version should align with event/projection pipelines if present; in standalone examples, it is supporting metadata.

For production tables with millions of orders, scanning the entire table every minute is unnecessary. You can:

- Check recently mutated orders.
- Partition work by ID ranges or time windows.
- Reconcile via statistical sampling plus periodic full batches.
- Store `source_version`, `projection_version`, and `last_reconciled_at` to measure freshness.
- Use a dedicated repair queue to avoid choking transactional paths.
- Re-verify post-repair, reporting fixed rows and total adjusted value.

### 15.3. Never "Fix" Drift by Mutating the Source to Match the Cache

If `order_items` sums to 420,000 while `cached_total_vnd` is 295,000, never automatically reduce quantities/lines so the sum matches the cache. **The designated source of truth must win**, unless investigation proves the source itself was entered wrongly via independent business evidence.

For paid amounts, issued invoices, or ledger transactions, adjustments must obey **business and audit workflows**. Never run an ad-hoc `UPDATE` to alter financial history.

## 16. Choosing Refresh Intervals and Measuring Freshness

Asynchronous copies cannot be described merely as "eventually right." Define operational SLAs.

Example targets designed for **a dashboard not used for payment decisions**:

```text
Hypothetical targets:
- p95 projection lag <= 30 seconds
- p99 projection lag <= 2 minutes
- Above 5 minutes: alert and display "Data may be delayed" label
- Prolonged failure: disable copy on affected screens
```

These numbers **only illustrate how to express SLOs**, not recommendations for every system.

Distinguish:

- **Event lag:** time from source commit until consumer receives/processes the event.
- **Projection freshness:** latest timestamp or version reflected in the copy.
- **Read staleness:** how far behind the source an answer is at query time.
- **Value drift:** content discrepancy, such as money or quantity differing from source.
- **Backlog:** events/aggregates awaiting processing.
- **Repair time:** time from drift detection to recovery.

A copy can be **fresh yet wrong** if the formula has a bug, or **stale yet accurate** as of its capture point. Measure both **freshness** and **correctness**.

### 16.1. Versions and Watermarks

If `orders.version` increments on every change affecting a projection, the consumer can record `projection_version`. On reads, the application can compare:

```text
source_version     = 14
projection_version = 12

=> projection misses at least the last two versions.
```

This expresses freshness by **change sequence**, independent of potentially skewed machine clocks. Still, ensure source versions increment accurately, no events are lost, and consumers handle missing versions.

## 17. Purpose-Driven Denormalization: Design Scenarios

### 17.1. Customer Names on Orders

**Requirement A:** the admin screen must always display the **customer's current name**.

The appropriate source is `customers.customer_name`. Copying it to `orders.customer_name_cache` forces multi-order fan-out updates or async sync on customer renames. Consider a `JOIN` first, since PostgreSQL optimizes key joins well.

**Requirement B:** invoices must retain the **buyer's name at invoice issuance time**.

You can store `invoice.customer_name_at_issue` as a **historical snapshot** and **never update it** when the customer later renames. That is not drift to fix; modifying historical values to match current profiles would be the bug.

### 17.2. Total Items in a Cart

If carts hold only a few lines, computing `COUNT(*)` or `SUM(quantity)` is usually fast enough. If the system serves millions of cart list reads and summation is a measured bottleneck, `cart.item_count_cache` can be stored.

Decide whether **"number of distinct items"** and **"total item units"** differ:

```text
Two lines, quantities 3 and 2

COUNT(*)      = 2 item types / lines
SUM(quantity) = 5 units
```

If API A maintains `COUNT(*)` while API B maintains `SUM(quantity)`, copies diverge not from a technical bug but from **two conflicting metric definitions**. Align **formulas, filters, and units** before synchronizing.

### 17.3. Product Categories and Search Indexes

Products can belong to multiple categories via `product_categories`. For fast search, an external search engine may embed a list of category names inside each product document.

Renaming one category can force reindexing many products. If renames have massive fan-out, consider:

- Batched rebuilds with progress tracking.
- Storing category IDs and resolving names from separate data when needed.
- Allowing clearly labeled lag if business accepts it.
- Designing retry and reconciliation pipelines.

### 17.4. Daily Revenue in a Data Warehouse

`daily_sales` can serve analytical dashboards with batch refreshes. Explicitly publish:

- Which order statuses are included?
- Order placement, payment, or refund timestamp?
- Exchange rate timestamp for currency conversions?
- Are refunds/discounts/taxes subtracted?
- Which time zone defines "a day"?
- Is late-arriving data backfilled to its original day or processing day?

If definitions are unclear, a summary table refreshed right on schedule can still be **business-wrong**.

## 18. Decision Process: Should You Denormalize?

Evaluate per query or usage flow, not on beliefs about which model feels more modern.

### Step 1 — Identify the Source of Truth

List source fields, recomputable fields, and historical snapshots. For each proposed copy, document the **authoritative formula/derivation source**.

### Step 2 — Prove a Real Read Problem Exists

Try lower-risk approaches first:

- Index exact `WHERE`/`JOIN` columns.
- Rewrite queries and limit returned data.
- Paginate/batch reads and eliminate ORM N+1 queries.
- Inspect statistics and `EXPLAIN` plans.
- Tune short-term caching with clear rules if suitable.

If a `JOIN` between two tables is already fast enough, repeating a name column across millions of orders rarely pays off.

### Step 3 — Pick Accuracy and Lag Tolerance

Determine whether the copy:

- **Must match at commit** with the source.
- **Can update within seconds/minutes**, with watermarks and fallbacks.
- **Only needs hourly/daily reporting consistency**.

Assign who owns the commitment and how the system behaves if copies grow too stale.

### Step 4 — Choose One Primary Write Path

- Application transactions with shared locking and logic.
- Managed, tested DBMS triggers.
- Outbox/CDC and idempotent consumers.
- Materialized views/refresh jobs.
- Cache-aside with invalidation/versioning.

No need to deploy all of them. Each extra write mechanism adds another layer to maintain, alert on, and recover.

### Step 5 — Measure Costs on Realistic Data

Compare normalized queries against read models on p50/p95/p99, throughput, CPU, I/O. Also measure WAL, storage, lock waits, deadlocks, refresh durations, event lag, and copy fan-out when an entity mutates.

### Step 6 — Prepare Reconciliation and Rollback

Maintain ability to compare against source, batch-rebuild, and **fall back to source reads** if projections fail. If the new schema/logic fails to deliver expected benefits, keep a way to turn off/drop the copy without losing source data.

## 19. Comparison Table of Synchronization Options

| Option | Target freshness | Write-path cost | Operational cost | Primary risk |
| --- | --- | --- | --- | --- |
| **No copy stored**; compute via `JOIN`/`SUM` | Reads source per transaction/snapshot | Lowest in terms of copies written | Minimal sync pipelines | Aggregate reads can be costly |
| **Pre-stored column + app transaction** | Same commit inside one DB | Higher from reading/computing/writing + locks | Write logic, concurrency | An API or job skips protocol |
| **DBMS trigger** | Same transaction inside DB | Higher; can cause contention | Trigger debugging/deployment | Missing branches, recursion, hidden costs |
| **Projection via outbox/CDC** | Eventually consistent per lag | Write outbox/log; lighter source write path | Queues, consumers, retries, versions | Duplicate/lagging/out-of-order events |
| **Materialized view** | As of refresh | Low per-source write if scheduled refresh | Jobs, refresh locks/CPU | Stale between refreshes |
| **TTL/invalidation cache** | Depends on TTL and cache protocol | Cache/invalidation cost | Cache misses, hit ratios, races | Cache serves stale data |
| **Batch-refreshed summary table** | Per reporting period | Dedicated ETL cost | Pipelines, backfills, validation | Wrong metric definitions, late data |

This is a **qualitative assessment**, not an absolute performance ranking. Actual costs and guarantees vary across DBMSs, infrastructure, and implementations.

## 20. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Denormalization violates design rules." | Intentional denormalization can fit well, provided consistency contracts and measured gains exist. |
| "Dropping JOINs is always faster." | Properly keyed/indexed JOINs can be very fast; copies raise write costs and storage. |
| "A copy differing from current data is always a bug." | Historical snapshots can **intentionally** differ from current prices/names; check semantics. |
| "Just update the cache after every INSERT." | UPDATE, DELETE, status transitions, and formula changes also make caches wrong. |
| "Wrapping in a transaction eliminates lost updates." | You need locking protocols, conditional updates, or appropriate isolation levels. |
| "Triggers automatically protect every truth." | Triggers must cover all cases and can cause long locks and contention. |
| "Outbox guarantees consumers run exactly once." | Outbox links commits to events; consumers still need idempotency/retries/ordering. |
| "Whichever event arrives later is newer." | Async systems can deliver out of order; use per-aggregate versions. |
| "Materialized views auto-update with source tables." | PostgreSQL materialized views need explicit refreshes; they can go stale. |
| "With a 5-minute TTL, reads are accurate within 5 minutes." | TTL governs entry lifetime per configuration; data can still be stale inside that window. |
| "`CHECK (cached_total >= 0)` ensures totals are right." | It only bans negative totals; it does not verify against order lines. |
| "Equal daily totals mean zero drift." | Two opposite errors can cancel out in sums; reconcile by key/version. |
| "Only reconcile when incidents happen." | Monitor periodically to catch silent drift and verify pipelines. |
| "Adding 2 ms to writes is negligible." | Account for p99, hot rows, indexes/WAL, fan-out, and concurrent load. |
| "If a cache exists, the cache is the source of truth." | Business models define truth, not read speed. |
| "Duplicating customer name on orders always requires syncing." | If it is the name at invoice issuance, it is a historical snapshot; do not overwrite with current name. |

## 21. Practice: Selecting and Verifying Denormalization Solutions

Exercises use the sample data:

```text
customers(10, "An")
products(101, 125000), (102, 45000)
orders(1001, cached_total_vnd=295000, version=1)
order_items(1001,1,101,2,125000), (1001,2,102,1,45000)
```

from Section 5. If you ran the `ROLLBACK` transaction examples, sample data remains unchanged. For exercises demonstrating errors intentionally, always test in a practice environment and revert properly.

### Exercise 1 — Distinguishing Snapshots from Current Copies

A product raises its list price from 125,000 to 140,000 after a customer already placed an order at unit price 125,000.

**Question:** Should `order_items.unit_price_vnd` automatically change to 140,000? If `product_name_cache` on a list screen is defined as "current name," what must it do when the product is renamed?

**Suggested answer:** purchase-time unit price is a **historical snapshot** and does not auto-update with current pricing. **Current** product names stored redundantly must sync per definition, or be read directly from `products`.

### Exercise 2 — Finding the Right Calculation

Order 1001 has:

```text
2 × 125,000
1 ×  45,000
```

If line 1 changes quantity to 3, compute the new total and difference from the old cache.

**Answer:** new total is `420000`, old cache `295000`, source minus cache discrepancy is `125000`.

### Exercise 3 — Safely Reproducing Drift

Run the `BEGIN`/`UPDATE`/`SELECT`/`ROLLBACK` snippet from Section 6. Before rolling back, predict `cached_total_vnd` and `computed_total_vnd`.

**Answer:** `295000` and `420000`. After rollback, both read paths return to `295000` per initial data.

### Exercise 4 — Writing a Reconciliation Query

Write SQL listing orders whose `cached_total_vnd` differs from the line-item sum, alongside the discrepancy. Explain why `LEFT JOIN` and `COALESCE` are needed to cover empty orders.

**Hint:** use the query in Section 15; `LEFT JOIN` retains orders without lines, `COALESCE(SUM(...),0)` defines empty order totals as 0. Do not use `COUNT(*)` to count lines after `LEFT JOIN` while forgetting null-padded rows.

### Exercise 5 — Choosing Relative Update vs. Recomputation

Suppose line `2 × 45000` is added to the order. Describe two ways to update the total:

1. Recompute `SUM` across all lines.
2. Add delta `90000`.

**Suggested answer:** both can produce `385000` starting from `295000`, yet recomputation can heal prior drift while delta assumes the old cache is accurate and applies once. Both require transactions and suitable concurrency protocols.

### Exercise 6 — Choosing a Mechanism for Daily Summary Tables

A revenue dashboard shows daily trends, tolerating lag until the next refresh. Transaction volume is high, and the dashboard is not used to confirm payments.

**Question:** Should you consider a materialized view / ETL batch or force every transaction to update a single daily summary row?

**Hint:** a materialized view or ETL batch is a reasonable candidate because staleness is accepted. Updating the same `daily_sales` row on every transaction risks hot-row contention; measure workload before deciding.

### Exercise 7 — Duplicate Event Processing

A consumer receives the same "add 50,000" event twice due to a publisher retry.

**Question:** If it simply adds the delta, by how much is the total wrong? Name two ways to prevent this.

**Answer:** inflated by an extra `50000`. Track event IDs and apply in the same projection transaction, or send full-state events + versions and do version-checked idempotent upserts.

### Exercise 8 — Out-of-Order Events

A projection currently sits at version 8, total 300,000. An older event version 7 with total 250,000 arrives late.

**Question:** Should the projection be overwritten? Why?

**Answer:** no, if the app uses monotonically increasing state versions accepting only `incoming_version > stored_version`. Ensure versions increment properly on every mutation affecting the data.

### Exercise 9 — Choosing Consistency Levels

Classify lag tolerance for:

1. Post view-count cache.
2. Balance used to approve money transfers.
3. Product catalog in search engine.
4. Access permissions to sensitive records.
5. Last month's revenue report.

**Hint:** view counts, search, and reports can accept lagging projections per contract; transfer approvals and sensitive permissions need trustworthy checks and cannot rely solely on potentially stale caches. Exact commitments depend on business rules.

### Exercise 10 — Estimating Fan-Out

A category name is copied into 60,000 product documents. Renaming it requires syncing how many copies if defined as the current name?

**Answer:** up to 60,000 documents assuming each holds one relevant copy; account for whether some documents do not belong to the category plus batching/reindexing/reconciliation strategies. Actual count depends on data structure.

### Exercise 11 — Analyzing Update Races

Two requests read cached total 100,000; request A adds 20,000, B adds 30,000. Each sends `UPDATE ... SET cached_total = <locally computed value>`.

**Question:** Why can the result end up as 130,000 instead of 150,000? How is this avoided?

**Hint:** T2 overwrites T1's result based on stale reads; use `UPDATE ... SET cached_total = cached_total + delta` inside the transaction, or locking/optimistic versioning with retries.

### Exercise 12 — Designing a Rollout Plan

An engineering team wants to replace `SUM(order_items)` with `orders.cached_total_vnd` on the list page.

Write a short plan covering:

- Target query and baseline metrics.
- Source of truth and total formula.
- INSERT/UPDATE/DELETE operations mutating the source.
- Sync protocol, conflict handling, and rollbacks.
- Reconciliation query and cache rebuild capability.
- Freshness/correctness metrics and write costs.
- How to fall back reads to the source if copies drift.

**Hint:** a solid plan explains **how not to create a conflicting second source of truth** just to speed up one screen.

### Exercise 13 — Distinguishing Numerically Equal vs. Semantically Equal Totals

A report shows total revenue of 10 million VND, matching another team's result. Yet one counts only `confirmed` orders while the other includes `cancelled` orders and subtracts refunds.

**Question:** Can the two reports be concluded equivalent?

**Answer:** no. Matching totals can be coincidence; reconcile **observation unit, formula, status filters, timestamps, and source rows**. This is semantic divergence, never solved by "forcing two numbers to match."

## 22. Operational Checklist for a Denormalized Copy

Before deploying to real production usage, verify:

- [ ] A clear **source of truth** and copy definition exist?
- [ ] **Historical snapshots** are distinguished from **caches of current values**?
- [ ] Formula specifies statuses, units, currency, time zone, and `NULL` handling?
- [ ] All **INSERT, UPDATE, DELETE** write paths—including APIs, jobs, migrations, and backfills—are listed?
- [ ] **One primary mechanism** updates the copy, preventing double-counting between app and triggers?
- [ ] If same-commit is needed, transactions have proper locks/concurrency conditions and retry handling?
- [ ] If event-driven, reliable outbox/CDC, idempotency, versioning/ordering, retries, and lag monitoring exist?
- [ ] If using caches/materialized views, staleness contracts and refresh-failure behaviors are clear?
- [ ] **Reconciliation queries**, rebuild plans, and source fallback paths exist?
- [ ] **Read/write frequency, fan-out, p95/p99, CPU, I/O, locks, WAL, and storage** have been measured?
- [ ] Error-handling strategy exists when copies grow too stale or drift exceeds thresholds?
- [ ] Insert/edit/delete, rollback, concurrent transactions, crashes, duplicate retries, and out-of-order events have been tested?

## 23. Summary

**Denormalization** can cut read costs by pre-storing derived data or organizing access-optimized copies. In return, the same fact may appear in multiple places, forcing the system to guarantee **synchronization, accuracy, and repairability**.

Five principles to remember:

1. **Define source of truth and data semantics first.** Do not confuse historical prices with current prices, or aggregates with source data.
2. **Choose consistency level according to risk.** Values governing money, permissions, and inventory should not depend solely on potentially stale copies; dashboards can use scheduled refreshes if clearly disclosed.
3. **Pick the right sync mechanism.** Transactions/triggers when same-commit inside one DB is needed; outbox/CDC for async projections; materialized views/jobs for periodic aggregations; caches with invalidation strategies.
4. **Count full update costs.** Not just one extra `UPDATE`, but also fan-out, locks, WAL, indexes, backups, retries, reconciliation, and operational complexity.
5. **Always maintain verification and recovery.** Use reconciliation queries, versions, freshness metrics, and rebuild/fallback mechanisms to prevent silent, lingering drift.

The pivotal question is: **"Do the measured read benefits justify the cost of maintaining an extra copy, and within what bounds will the system prove that copy accurate?"** Answering that turns denormalization from a speed trick into a controlled database design decision.
