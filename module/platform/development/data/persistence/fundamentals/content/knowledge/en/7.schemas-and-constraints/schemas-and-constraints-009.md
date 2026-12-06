# Intentional Denormalization Based on Access Patterns

A normalized relational database typically reduces data duplication and helps protect consistency. However, some features must read data continuously, join many tables, or compute the same sum thousands of times per second. In certain measured cases, **storing a derived value or a dedicated read model** can improve latency and throughput.

That technique is called **denormalization**. The critical phrase is **intentional**: the design team must know which value is being copied, which access pattern it serves, how copies will stay synchronized, and how the benefit is verified.

This lesson belongs to the **Schemas and Constraints** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. It links modeling and schemas with queries, indexes, transactions, isolation, concurrency control, the Java persistence boundary, connection error handling, schema evolution, security, backup, and performance.

## 1. What Problems Do Normalization and Denormalization Solve?

**Normalization** organizes data into relations with clean dependencies, limiting unnecessary redundancy and anomalies on insert, update, and delete. In relational modeling, attributes depending only on product ID go in the products table, and attributes depending only on customer ID go in the customers table.

Example:

~~~text
products(id, name, current_price)
orders(id, customer_id, created_at, status)
order_lines(order_id, line_no, product_id, quantity, unit_price)
~~~

In this model, current product names live centrally in `products`, each order has multiple lines, and item totals can be **computed from order lines**.

**Denormalization** introduces selected duplicated, pre-aggregated, or pre-joined values into the storage model to optimize specific read or processing paths:

~~~text
orders(..., items_total)           -- pre-stored item total
customer_order_stats(..., count)   -- aggregated order count per customer
order_search(..., customer_name)   -- pre-joined data for search
~~~

These values can make reads faster, while adding the responsibility to **update, synchronize, and reconcile** whenever source data changes.

| Criterion | Normalized Model | Intentional Denormalization |
| --- | --- | --- |
| Redundant data | Typically minimal | Deliberately stores extra duplicated/derived values |
| Reading aggregates | May require `JOIN`, `SUM`, `GROUP BY` | Can read precomputed columns/tables directly |
| Writes and edits | Usually updates few places | May require updating multiple locations |
| Consistency | Centered on source data and constraints | Must define relationship between source and copies |
| Storage footprint | Usually more compact | Increases storage, indexes, and sometimes WAL/replication |
| Best fit | Default foundation for transactional business data | After concrete evidence of an access path needing optimization |

Denormalization **does not mean dropping foreign keys, skipping data checks, or dumping everything into one table**. You can keep the normalized schema as the source of truth while maintaining a dedicated optimized read representation.

## 2. Running Example: Order List and Item Total

A sales system has the following requirements:

- View the **20 most recent orders** for a customer.
- On each order, show the item subtotal before shipping and taxes.
- Allow adding, editing, and removing lines while the order is in draft status.
- Once confirmed, keep amounts consistent with finalized data.

First, start with a simple PostgreSQL relational model:

~~~sql
CREATE TABLE orders (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id   BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_lines (
    order_id    BIGINT NOT NULL REFERENCES orders(id),
    line_no     INTEGER NOT NULL CHECK (line_no > 0),
    product_id  BIGINT NOT NULL,
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    unit_price  NUMERIC(19, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE INDEX idx_orders_customer_latest
    ON orders (tenant_id, customer_id, created_at DESC, id DESC);
~~~

Here `unit_price` is the **unit price applied to the line at order time**, not the product's current price. A **historical price snapshot** carries independent business meaning and may need to be stored even without denormalization optimizations. Never automatically treat every value that looks duplicated as a mistake to eliminate.

The order item total is clearly defined:

`items_total = SUM(quantity × unit_price)`

This example scope **excludes** taxes, discounts, and shipping. In real systems, the formula must also account for currency, rounding rules, refunds, and other business factors.

Suppose order 42 has two lines:

| Line | Quantity | Unit Price (VND) | Line Amount (VND) |
| ---: | ---: | ---: | ---: |
| 1 | 2 | 125.000,00 | 250.000,00 |
| 2 | 1 | 50.000,00 | 50.000,00 |
| | | **Total** | **300.000,00** |

Adding line 3 with 3 items at 20.000,00 brings the new total to **360.000,00**.

## 3. Before Denormalizing: Tune Queries on the Existing Model

A common mistake is spotting a `JOIN` or `SUM` and immediately adding a total column. First verify whether **properly scoped queries** and **matching indexes** are already fast enough.

For example, paginate the 20 orders first, then sum only those orders:

~~~sql
WITH page AS (
    SELECT id, customer_id, created_at, status
    FROM orders
    WHERE tenant_id = :tenant_id
      AND customer_id = :customer_id
    ORDER BY created_at DESC, id DESC
    LIMIT 20
)
SELECT p.id,
       p.customer_id,
       p.created_at,
       p.status,
       COALESCE(SUM(l.quantity * l.unit_price), 0) AS items_total
FROM page AS p
LEFT JOIN order_lines AS l ON l.order_id = p.id
GROUP BY p.id, p.customer_id, p.created_at, p.status
ORDER BY p.created_at DESC, p.id DESC;
~~~

`:tenant_id` and `:customer_id` are illustrative application-layer parameters; in plain JDBC, use `?` placeholders and `PreparedStatement` instead of string concatenation.

With `PRIMARY KEY (order_id, line_no)`, the database already has an index to locate lines for each order by `order_id`. `idx_orders_customer_latest` supports filtering and ordering recent orders by tenant/customer, depending on the actual planner choice.

When evaluating performance, check:

1. Does the query **paginate before summing** or scan/aggregate every order of that customer?
2. Do `WHERE` and `ORDER BY` use matching indexes?
3. Does an API accidentally issue **N+1 queries** because an ORM loads lines one order at a time?
4. Is the database scanning millions of rows due to missing filters?
5. Was p95/p99 latency measured across the **entire API** or only a single SQL statement?
6. Do the dataset size, lines per order, and read/write ratio in benchmarks resemble production?

In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` helps inspect execution plans and I/O in an appropriate test environment. Often a well-written query and proper indexes solve the problem without maintaining extra duplicated data.

### When Do You Have Evidence to Proceed?

Hypothetical example: the list API needs p99 under 200 ms at 800 reads/sec during peak hours. Even after paginating, adding indexes, and eliminating N+1 queries, summing still consumes heavy I/O and CPU because most orders contain very many lines. A precomputed total column may now merit testing.

This is only an **illustrative scenario**. p99 thresholds, RPS, and read/write ratios must come from actual requirements rather than serving as universal rules.

## 4. Common Forms of Denormalization

Not all denormalization techniques look the same.

| Technique | Example | Benefit | Synchronization Obligation |
| --- | --- | --- | --- |
| **Pre-stored totals/counts** | `orders.items_total`, `customers.order_count` | Avoids recomputing `SUM`/`COUNT` frequently | Update on every source insert, update, delete |
| **Duplicated read attributes** | Storing category name in search-result tables | Eliminates extra joins or cross-service calls | Decide updates when source name changes |
| **Pre-joined read model table** | `order_list_view` holding order no, customer name, total | One tailored query for the UI | Update or rebuild from source data |
| **Materialized view** | Physically persisted aggregate query result | Fast analytical/report reads | Must refresh; accept staleness or build refresh logic |
| **Copy into search index** | Order documents in Elasticsearch/OpenSearch | Full-text and flexible search | Event sync, retries, and ordering handling |
| **Cache / projection** | Account summary in Redis | Low DB read load | TTL, invalidation, consistency, cache-miss handling |
| **Embedded JSON bundle** | UI snapshot inside JSONB | Fetch full structure in one read | Partial-update rules, indexes, migrations, schema checks |

**Do not confuse snapshots with useless duplication.** For example, a shipping address or unit price locked at order placement is **historical evidence**. Even if the customer record or list price changes later, the order snapshot may be contractually required to stay unchanged. Conversely, copying `current_customer_name` solely to display the latest name is derived data that must sync whenever the customer changes their name.

### Techniques That Are Not Denormalization

- **Adding indexes:** creates physical access structures without necessarily changing the logical model or duplicating a business attribute.
- **Partitioning:** organizes data into segments for management/querying without inherently creating derived copies.
- **Changing byte encoding or compression:** primarily alters physical representation.
- **Storing historical events:** can serve as the primary data source (event sourcing), not inherently redundant copies.

Identify clearly whether you are optimizing the **logical model**, **query paths**, or **storage mechanics** to evaluate costs accurately.

## 5. Adding an Item Total Column: Benefits and New Invariants

Suppose the team chooses to store `items_total` on `orders`:

~~~sql
ALTER TABLE orders
ADD COLUMN items_total NUMERIC(19, 2);
~~~

The column is added nullable to ease rollout and historical backfill. Only after synchronization, backfilling, and verification do we apply `DEFAULT`, `NOT NULL`, and relevant constraints for the final state.

The list query with a pre-stored total becomes simple:

~~~sql
SELECT id, customer_id, created_at, status, items_total
FROM orders
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

This introduces a new **invariant** that the schema must uphold:

`orders.items_total = SUM(order_lines.quantity × order_lines.unit_price)`

By default, an order with no lines has a total of **0**, not `NULL`. If the application updates `order_lines` while forgetting `orders.items_total`, the invariant breaks.

Every case must be completely designed:

| Order Line Change | Correct Effect on Total |
| --- | --- |
| Add line worth `+60.000` | Increase `items_total` by 60.000 |
| Delete line worth `50.000` | Decrease `items_total` by 50.000 |
| Change quantity from 2 to 3 at price 125.000 | Increase `items_total` by 125.000 |
| Change unit price from 20.000 to 18.000 with qty 3 | Decrease `items_total` by 6.000 |
| Rollback of line operation | All related total updates must roll back together |
| Delete entire order per valid policy | Handle child rows and totals per chosen relations/constraints |

One change can impact **multiple source records**, so the total cannot be treated as a single-row computed column. In PostgreSQL, **generated columns** support intra-row expressions within DBMS limits and do not replace `SUM` aggregations across another table.

### Monetary Precision

Use `NUMERIC/DECIMAL` in the database and `BigDecimal` in Java when exact decimal arithmetic is needed. Agree on:

- Currency of the total.
- Scale for unit prices, totals, and quantity multiplication.
- Rounding rules, discounts, and taxes if applicable.
- Domain range limits to prevent type/column overflow.
- How refunds or negative adjustments behave if permitted.

This example limits `items_total` to non-negative item totals. If refunds, adjustments, or multi-currency calculations enter the formula later, **update the invariant intentionally** rather than patching one SQL query.

## 6. Strong Synchronization: Updating Source and Derived Column in One Transaction

When the total must be accurate immediately after a write succeeds, one approach is **updating order lines and the total in the same single-database transaction**.

Illustration of adding a line to a `DRAFT` order:

~~~sql
BEGIN;

INSERT INTO order_lines
    (order_id, line_no, product_id, quantity, unit_price)
VALUES
    (42, 3, 9003, 3, 20000.00);

UPDATE orders
SET items_total = items_total + 60000.00
WHERE id = 42
  AND tenant_id = 7
  AND status = 'DRAFT';

COMMIT;
~~~

**This is only an illustrative flow, not a script to execute blindly without checking results.** The application must verify `INSERT` succeeded and `UPDATE` affected **exactly one row**. If the order is missing, belongs to the wrong tenant, is already finalized, or conflicts, run `ROLLBACK` so an order line is never left without its total adjustment.

`items_total = items_total + 60000` adds relative to the current database value. When concurrent transactions update the same PostgreSQL row, row locks and engine isolation rules coordinate changes; this avoids the classic bug of reading the total into Java, adding onto a stale value, and overwriting with `SET items_total = :stale_value`.

**Mandatory condition:** every write path touching source data must preserve the same invariant. If a batch, script, job, or another service modifies `order_lines` without updating `orders.items_total`, a single API transaction cannot keep the system globally consistent.

### Java JDBC Single-Transaction Example

Illustrative method, assuming `orders.items_total` has already been initialized accurately and tightened to non-null:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderLineWriter {
    private final DataSource dataSource;

    public OrderLineWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void addLine(
            long tenantId,
            long orderId,
            int lineNo,
            long productId,
            int quantity,
            BigDecimal unitPrice) throws SQLException {

        if (lineNo <= 0 || quantity <= 0 ||
                unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }

        BigDecimal normalizedPrice =
            unitPrice.setScale(2, RoundingMode.UNNECESSARY);
        BigDecimal delta =
            normalizedPrice.multiply(BigDecimal.valueOf(quantity));

        String insert = """
            INSERT INTO order_lines
                (order_id, line_no, product_id, quantity, unit_price)
            VALUES (?, ?, ?, ?, ?)
            """;

        String update = """
            UPDATE orders
            SET items_total = items_total + ?
            WHERE id = ? AND tenant_id = ? AND status = 'DRAFT'
            """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement stmt =
                         connection.prepareStatement(insert)) {
                    stmt.setLong(1, orderId);
                    stmt.setInt(2, lineNo);
                    stmt.setLong(3, productId);
                    stmt.setInt(4, quantity);
                    stmt.setBigDecimal(5, normalizedPrice);

                    if (stmt.executeUpdate() != 1) {
                        throw new IllegalStateException("Failed to insert line");
                    }
                }

                try (PreparedStatement stmt =
                         connection.prepareStatement(update)) {
                    stmt.setBigDecimal(1, delta);
                    stmt.setLong(2, orderId);
                    stmt.setLong(3, tenantId);

                    if (stmt.executeUpdate() != 1) {
                        throw new IllegalStateException(
                            "Order missing, wrong tenant, or no longer DRAFT"
                        );
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

This snippet uses Java 17+ (text blocks), JDBC, and a preconfigured `DataSource`. `tenantId` must come from a trusted authentication/authorization context, never solely from client-supplied values. Additionally, **unit prices may need to be resolved server-side from authorized pricing rules** rather than blindly trusting a number in the request.

The example focuses on total updates and commit semantics; it omits handling all line-edit/delete paths, idempotency, API error mapping, event publishing, or connection pool configuration. With pools and transaction frameworks, connection lifecycle, `autoCommit` state, and connection return must obey framework contracts.

**Distinguishing pre-commit vs. post-commit failures:** if the network drops right during `commit()`, the application may not know whether the transaction succeeded. Blindly retrying `addLine()` can trigger line collisions or duplicate writes in other handlers. When safe retries are needed, design an **idempotency key** for the business operation with a unique constraint and stored outcome.

## 7. Transactions and Concurrency Are Insufficient if Update Rules Are Inconsistent

The total column is a derived copy. To keep it accurate under multiple writers, define **who is allowed to update it** and by what rules.

### When Editing or Deleting Order Lines

Suppose a line starts at 250.000 and changes to 375.000. The true delta is:

`delta = new_line_amount - old_line_amount = 125.000`

The application must read the **old value inside a controlled transaction**, update the line, add the delta to the total, and commit together. If another transaction modifies the line before the delta calculation finishes, lock the line/order or use optimistic versioning to avoid acting on stale state.

A simple policy to reduce complexity is **locking the parent order row before any modification to its lines**, then updating lines and total in the same transaction. This serializes edits per order, though it can reduce throughput if many requests hammer the same order concurrently. Avoid locking a broader dataset than the business requires.

### Database Triggers

Another option is defining triggers so whenever `order_lines` is inserted, updated, or deleted, the database automatically updates `orders.items_total`. The advantage is that all valid SQL write paths go through the trigger. However, triggers:

- Must compute deltas accurately across `INSERT`, `UPDATE`, and `DELETE`.
- Must account for execution order, locking, transactions, and bulk loads.
- Can hide logic away from Java code and add per-write overhead.
- Must be tested on the specific DB engine and version.

Triggers do not fix business bugs if formulas are ambiguous, legacy data is dirty, or multiple independent databases exist.

### Optimistic Locking and Versioning

If Java/JPA manages entities with `@Version` or a `version` column, the application can detect certain conflicts when two transactions edit the same record. Avoid mixing entity-level optimistic locking with batch SQL statements that bypass version checks, leaving write paths inconsistent.

Higher isolation levels do not replace invariants: if code updates lines and forgets the total, even `SERIALIZABLE` transactions still produce wrong derived data.

## 8. Asynchronous Sync: Read Models, Events, and Eventual Consistency

In many systems, tables dedicated to UI screens or search can be updated **after** the source transaction commits.

Example:

~~~mermaid
flowchart LR
    A["API writes order and lines"] --> B[("Source-of-truth DB")]
    B --> C["Outbox event in same transaction"]
    C --> D["Worker / message relay"]
    D --> E["Projection / read model"]
    E --> F["List / search read API"]
~~~

This pipeline is common in **CQRS** or systems with separated read models. Instead of forcing every business change to synchronously update multiple stores, the application can:

1. Persist source data together with an **outbox** record inside the same database transaction.
2. Have a worker read events from the outbox and dispatch them.
3. Have consumers update projections, caches, or search indexes.
4. Route dedicated read paths to query the read model.

The benefit is decoupling write transactions from read stores, enabling independent scaling and query tuning. The trade-off is that **read data can lag behind** source data.

### Explicitly Define Acceptable Staleness

Instead of vaguely saying "eventual consistency," write a concrete contract:

> After an order update succeeds, order details in the source store reflect the change immediately under the defined isolation level. The aggregated list page may lag by up to 5 seconds under normal operation; if the projection fails, the system displays an updating indicator or falls back to reading from the source per policy.

Five seconds is just an **example requirement**; measure real latencies and define behavior when breached. For money transfers, credit limits, or seat reservations, never assume a few seconds of lag is acceptable.

### Events Can Arrive Duplicated or Out of Order

Event delivery with retries typically provides **at-least-once** semantics. Consumers must handle:

- **Deduplication** using processed `event_id` or `operation_id`.
- **Ordering** by entity/stream key and source version.
- **Recovery** of projections from snapshots or source data when events are missed.
- **Self-reconciliation** instead of assuming every event processed cleanly.
- **Read permissions** on projections matching or stricter than the source where needed.

For instance, if a consumer receives `OrderLineAdded(+60000)` twice and naively runs `total += 60000`, the total gets double-counted. Persist `event_id` with a unique constraint inside the same transaction updating the read model, or rebuild projections from recomputed versioned state. Adding a message queue alone does not guarantee accurate synchronization.

## 9. Materialized Views and Summary Tables: Choosing Refresh Timing

When an analytical query across many orders is expensive or heavily read, the database can maintain a **materialized view**.

PostgreSQL example:

~~~sql
CREATE MATERIALIZED VIEW order_items_totals AS
SELECT o.id AS order_id,
       COALESCE(SUM(l.quantity * l.unit_price), 0) AS items_total
FROM orders AS o
LEFT JOIN order_lines AS l ON l.order_id = o.id
GROUP BY o.id;

CREATE UNIQUE INDEX uq_order_items_totals_id
ON order_items_totals (order_id);
~~~

Reading:

~~~sql
SELECT order_id, items_total
FROM order_items_totals
WHERE order_id = 42;
~~~

A materialized view caches query results for fast reads, yet **PostgreSQL does not automatically refresh it on every source table change**. You must explicitly choose a refresh policy:

~~~sql
REFRESH MATERIALIZED VIEW order_items_totals;
~~~

Staleness depends on refresh frequency. `REFRESH MATERIALIZED VIEW CONCURRENTLY` has prerequisites (such as an eligible unique index and an already populated view); it is not instant synchronization and carries operational overhead.

For queries needing near-real-time freshness on large tables, a **summary table updated incrementally via events/transactions** may fit better than refreshing an entire materialized view. Self-managed summary tables require more complex synchronization, versioning, and recovery logic.

Distinguish clearly:

- **Standard view:** a stored query expression, not a materialized physical copy of totals.
- **Materialized view:** persisted query results requiring explicit refreshes.
- **Total column on source table:** updated along write paths or via triggers.
- **External read model:** data stored in another store, potentially lagging and needing reliable event delivery.

## 10. Faster Reads Can Make Writes Slower

Denormalization is not free. Adding `orders.items_total` means inserting an order line also updates the parent row. If many writers touch **one hot order**, the parent row becomes a contention point.

### Typical Incurred Costs

| Cost | Example |
| --- | --- |
| **Write amplification** | One line operation also writes parent row, indexes, WAL, replicas |
| **Hot row / lock contention** | Concurrent transactions waiting to update the same `orders.id` |
| **Storage and indexes** | Extra total columns, read tables, materialized views, and indexes consume space |
| **Write latency** | Extra computation, locking, and flushing before commit |
| **Schema change complexity** | Renaming a field touches source, projections, and consumers |
| **Stale-data risk** | Caches/read models fall behind or drop events |
| **Operations / recovery** | Rebuilding projections and reconciling after deployments/incidents |

Sometimes a pre-stored total does not even speed reads noticeably because normalized queries with good indexes already process only a handful of rows.

### Evaluate Using the Same Workload

Before and after the change, test with the same:

- Record counts, order size distribution, and share of large orders.
- Read/write ratio and line edit/delete patterns.
- Concurrency level, especially concurrent edits to the same order.
- p50/p95/p99 SLOs for read **and** write APIs, successful RPS, and error rates.
- Database resources, connection pools, cache sizes, indexes, and replication setup.
- Correctness verification of totals after errors, retries, and concurrent updates.

"Reads got twice as fast" is insufficient if writes degraded severely, drift increased, or recoverability suffered. Trade-offs must serve overall system goals, including correctness.

## 11. Safe Migration When Adding Derived Data

Adding a total column to a table with millions of existing orders takes more than one `ALTER TABLE`. Applying `NOT NULL DEFAULT 0` and treating all legacy orders as having total 0 produces wrong values for orders that already have lines.

A phased rollout:

### Step 1 — Lock Down Source Rules and Invariants

Document that `items_total` equals the sum of order lines, rounding rules, currency, and how corrupt data is handled. Identify the **source of truth** (`order_lines` here), the update owner, and all write paths needing changes.

### Step 2 — Expand Schema Without Switching Readers Yet

~~~sql
ALTER TABLE orders
ADD COLUMN items_total NUMERIC(19, 2);
~~~

Legacy orders hold `NULL` until backfilled. During transition, readers can fall back to computing from source rows when `items_total IS NULL`, with explicit fallback rules.

### Step 3 — Deploy Synchronized Write Paths

Update all code creating/editing/deleting order lines to update `items_total` in the corresponding transaction, or deploy appropriate triggers/sync mechanisms. For new orders, initialize the total to 0 before adding lines.

**Plan for races with backfill:** a backfill job can read old lines while a user adds a new line. Without per-order locking/coordination or version checks, backfill can overwrite fresh updates. Decide locking rules, data sharding, version checks, and deployment sequence upfront to prevent this.

### Step 4 — Backfill in Batches

Illustrative batch recalculation over an ID range in PostgreSQL:

~~~sql
UPDATE orders AS o
SET items_total = COALESCE((
    SELECT SUM(l.quantity * l.unit_price)
    FROM order_lines AS l
    WHERE l.order_id = o.id
), 0)
WHERE o.id BETWEEN 1000 AND 1999;
~~~

For large tables, use small batches and watch locks, I/O, replication lag, and API latency. **Do not treat the statement above as automatically safe under concurrent writes**: run it under the coordination/locking strategy chosen in step 3 or within an appropriate maintenance window. Ensure backfill never overwrites newer totals with stale calculations.

### Step 5 — Reconcile and Tighten Constraints

Find orders whose stored total differs from the source-derived total:

~~~sql
SELECT o.id,
       o.items_total AS stored_total,
       COALESCE((
           SELECT SUM(l.quantity * l.unit_price)
           FROM order_lines AS l
           WHERE l.order_id = o.id
       ), 0) AS recomputed_total
FROM orders AS o
WHERE o.items_total IS DISTINCT FROM COALESCE((
    SELECT SUM(l.quantity * l.unit_price)
    FROM order_lines AS l
    WHERE l.order_id = o.id
), 0);
~~~

On large tables, this illustrative query can be resource-heavy; run it in bounded ranges/batches in an allowed environment and measure cost. Once every order has an accurate total, sync is verified, and no unexpected `NULL`s remain, tighten constraints:

~~~sql
ALTER TABLE orders
ALTER COLUMN items_total SET DEFAULT 0;

ALTER TABLE orders
ALTER COLUMN items_total SET NOT NULL;

ALTER TABLE orders
ADD CONSTRAINT ck_orders_items_total_nonnegative
CHECK (items_total >= 0);
~~~

Enforcing `NOT NULL` and `CHECK` does not prove the total always equals the child table's `SUM`. The **cross-table** invariant must still be enforced by transactions, triggers, or the chosen sync mechanism.

### Step 6 — Switch Readers and Monitor

Once legacy data is reconciled, new readers read `items_total` directly. Monitor discrepancies between source and derived totals, update times, transaction errors, lock waits, and query times. Keep rollback viable: readers can revert to computing from source rows, though schema and downstream consumer impacts must still be accounted for.

## 12. Security, Authorization, and Sensitive Data When Denormalizing

Copying data for faster reads creates more places that must be secured.

Suppose `order_search` copies `customer_name`, `email`, and `shipping_address` from multiple tables. If access permissions or retention policies change:

- Is data in the search index/cache deleted, masked, or updated promptly?
- Does the read store block cross-tenant queries?
- Does deleting or encrypting personal data propagate to projections, backups, and logs?
- Do queries fetch more sensitive fields than necessary?
- Do read-model rebuilds respect authorization and retention rules?

In multi-tenant systems, read models often must retain `tenant_id` and filter by tenant on every access path. **Copying data never replaces authorization checks**. Retain business IDs and build projections containing only fields strictly required for the use case, reducing both footprint and exposure.

When integrating external search engines or caches outside the primary database, address encryption in transit/at rest, service access controls, TTL/retention, sync idempotency, and orphan-record detection.

## 13. Testing Invariants, Failures, and Recoverability

Any derived copy should have a way to be **verified and rebuilt** from source data.

### Correctness Tests

A thorough test suite covers:

1. Creating an empty order: `items_total = 0`.
2. Adding two lines and verifying the exact total.
3. Updating quantity/unit price and applying the exact delta.
4. Deleting a line and subtracting the exact delta.
5. Attempting a duplicate `(order_id, line_no)`: transaction fails, total unchanged.
6. Attempting to modify a `CONFIRMED` order: write rejected per policy, total and lines unchanged.
7. Two concurrent requests adding lines to the same order: no lost updates.
8. Failure after line update but before total update: transaction rolls back both.
9. Timeout or connection loss at commit: retry via idempotency without duplicating business effects.
10. Batch/job or importer: goes through the proper sync path or has reconciliation coverage.

### Testing Asynchronous Projections

For separate-store read models, test consumers when:

- Receiving the same event twice.
- Receiving version `N+1` before `N`.
- Restarting between updating the projection and marking the event processed.
- Losing connectivity to the target store temporarily.
- Rebuilding from source data after projection loss.

Expect consumers to detect and recover from issues; never claim "exactly once" unless the platform genuinely provides those semantics at the business level.

### Operational Reconciliation

Useful metrics include:

| Metric | Meaning |
| --- | --- |
| Count of mismatched-total records | Shows drift between source and derived data |
| Age of latest update | Detects stale projections/caches |
| Event lag / backlog | Tracks asynchronous sync throughput |
| Duplicate events / failed events | Highlights retries and processing errors |
| Read and write p95/p99 | Measures benefits and trade-offs after denormalization |
| Lock wait, deadlock, transaction duration | Spots contention on total updates |
| Table/index/WAL growth | Measures write amplification and storage cost |

Do not monitor read speed alone; fast queries returning wrong numbers are not a success.

## 14. Decision Framework Before Approving Denormalization

Use these questions to review a proposal:

| Question | Required Answer |
| --- | --- |
| Which access path is slow? | API/query, data volume, p95/p99, load, execution plan |
| Was the current model tuned first? | Indexes, pagination, eliminating N+1, projections, and re-measurement |
| What is the copied value? | Exact field list/aggregation formula, type, units |
| Where is the source of truth? | Authoritative table or event stream defining the value |
| When the source changes, who updates the copy? | Service transaction, trigger, materialized refresh, or consumer |
| How much lag is allowed? | Immediate consistency vs. eventual consistency; freshness SLO |
| How many write paths exist? | APIs, batches, importers, jobs, admin tools |
| How are retries and concurrent updates handled? | Locks, versions, idempotency, deduplication |
| How are reconciliation and rebuilds done? | Comparison queries, backfill, recovery tools, historical data |
| What risks increase? | Storage, locks, CPU, security, backup, migrations |
| What are the acceptance criteria? | Read/write SLOs met and data invariants proven |

**Sound workflow:** state access need → measure baseline → tune queries/indexes → prototype denormalization in a controlled scope → verify correctness → re-measure under realistic load → monitor and ensure recoverability.

If you cannot identify a reliable sync path, have no reconciliation mechanism, or do not know how stale data can get, denormalization is not ready for production.

## 15. Common Misconceptions

**"Denormalization is always faster than normalization."** No. It can reduce read cost while increasing write, locking, index, and operational costs; net gains depend on workload.

**"JOINs are slow so copy all fields into one table."** No. Check filters, indexes, pagination, and query plans first.

**"Transactions automatically keep copies in two databases synchronized."** No. Local transactions do not span independent stores automatically; asynchronous updates need outbox, consumers, idempotency, and reconciliation.

**"Computed fields only need updating on INSERT."** Wrong. Updates, deletes, rollbacks, imports, business changes, and retries also apply.

**"Making a total column `NOT NULL` ensures the total is right."** Wrong. It only blocks `NULL`; it does not prove equality with source rows in another table.

**"Product prices on order lines must always match current prices."** No. Price at sale time can be a mandatory historical snapshot, distinct from copying current catalog prices.

**"Every event arrives once."** Never assume this. Many messaging systems deliver duplicates or reorder messages; read models must handle both.

**"Since we saved the projection, we no longer need the source."** Wrong. Without a source of truth and rebuild path, sync bugs or schema changes become very hard to recover from.

**"Updating `items_total = :newValue` from a previously read value is always safe."** No. Concurrent requests can overwrite each other; use locks, version conditions, or delta additions inside transactions.

## 16. Self-Check Questions and Exercises

**Q1.** `orders` holds only the order key; `order_lines` holds many lines. An API listing 20 orders must compute `SUM` for those 20 orders. Should you immediately add `items_total`?

**Answer:** Not yet. First measure the bottleneck, paginate properly, verify indexes on `order_lines.order_id`, and eliminate N+1 queries. Add duplicated totals only when clear benefits exist alongside a reliable sync mechanism.

**Q2.** Order 42 has total 300.000; one request adds a 60.000 line while another adds a 40.000 line. If both read 300.000 into Java and write 360.000 and 340.000 respectively, what bug occurs?

**Answer:** Lost update; the total can end up as 340.000 instead of 400.000. Use controlled delta updates in the database/transaction or proper version/locking strategies.

**Q3.** An order has `items_total = 360.000`, while summing its lines gives 300.000. Which is authoritative?

**Answer:** Follow the agreed contract. In this lesson's example, `order_lines` is the source of truth; `items_total` is derived data needing reconciliation and repair. Never pick 360.000 simply because it reads faster.

**Q4.** A service writes an order to PostgreSQL and a worker syncs to a search index 2 seconds later. Is it necessarily a bug if the search page returns stale data during that window?

**Answer:** It depends on freshness SLOs and the business contract. If eventual consistency with a bounded lag is documented, this may be expected behavior. If the page requires immediate read-after-write, choose a different read/sync design.

**Q5.** A consumer receives `OrderLineAdded(+60.000)` twice. How do you prevent the projection total from increasing by 120.000?

**Answer:** Process events idempotently—for example, persist processed `event_id` with a unique constraint in the same transaction updating the projection, paired with order/version checks and rebuild capability.

**Q6.** Why does setting `DEFAULT 0` on a total column in a table with legacy rows not prove the migration is complete?

**Answer:** Legacy orders with existing lines do not have a total of 0. You must backfill from source rows, reconcile, guard against concurrent write races, and switch readers only after verification passes.

**Exercise A — Identify requirements:** Design a "Top 10 best-selling products this week" page over a large dataset. Write the normalized query first, inspect indexes, and determine when a daily summary table is warranted. State acceptable data lag, aggregation keys, and how cancelled orders are handled.

**Exercise B — Compute deltas:** A line has `quantity = 3`, `unit_price = 40.000`. A user changes it to `quantity = 5`, `unit_price = 38.000`. Compute the `items_total` delta and propose SQL/transactions ensuring line and total update together.

**Hint:** Old amount `120.000`, new `190.000`, delta `+70.000`. If the old value is not protected by locks or versions, another transaction could modify the line before the delta applies.

**Exercise C — Migration under live load:** `orders` has 20 million rows with constant line-item writes every minute. Design a plan to add `items_total` covering schema expansion, dual-write/triggers, batched backfill, reconciliation, tightening constraints, switching reads, and rollback. Explain explicitly how to stop the backfill job from overwriting fresh writes.

**Exercise D — Separate-store read model:** Use an outbox to maintain an order search table in another store. Design event IDs, per-order versions, deduplicating consumers, lag monitoring, and a rebuild procedure after the cache/index is wiped.

In Java persistence design, **intentional denormalization** is a deliberate decision to store an extra representation to serve measured, well-defined access needs. Its value remains sustainable only when the team tracks the **source of truth**, **invariants**, **sync paths**, **acceptable staleness**, **reconciliation**, and **recovery**. When designed alongside queries, indexes, and transactions, systems gain performance without sacrificing data correctness.
