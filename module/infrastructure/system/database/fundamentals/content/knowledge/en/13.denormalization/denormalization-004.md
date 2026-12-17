# Aggregates, Counters, and Precomputed Values

> **Chapter:** Denormalization  
> **Scope:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys and integrity constraints, normalization, core SQL, transactions, concurrency, indexes, and principles for selecting, connecting, and operating data.

## 1. When a Simple Calculation Becomes an Operational Problem

A sales system displays a list of orders. For each order, the UI needs to know the **number of line items** and the **total amount**. Given an order-details table, both pieces of information can be recomputed from source data using `COUNT(*)` and `SUM(quantity * unit_price)`.

With a few orders, recomputing at query time is straightforward. However, when an admin page loads hundreds of orders at once, many users access it concurrently, and each order has many lines, repeated aggregations can create substantial overhead. The development team proposes pre-storing:

```text
sales_orders
  order_id | status | item_count | order_total
       101 | PAID   |          3 |   350000.00
       102 | DRAFT  |          1 |    80000.00
```

Then the UI simply reads `item_count` and `order_total` without re-grouping all detail rows on every query. This is a form of **intentional denormalization**: storing extra information derivable from other data to support read objectives or reporting.

Yet an important question arises: if a line item is edited or deleted, **who updates the two pre-stored values?** If the application updates `order_items` while forgetting to update `sales_orders.order_total`, the two places will report two different numbers.

Therefore, denormalization is not just about "faster reads." It is a **trade-off decision among read performance, write cost, storage, and consistency maintenance responsibility**.

### Learning Objectives

After this lesson, you can:

1. Distinguish between **source data**, **aggregates**, **counters**, **precomputed values**, and **reporting copies**.
2. Explain when to compute directly with SQL, when to store derived values, and the corresponding benefits/risks.
3. Design total-amount columns or counters with exact definitions of **counting unit**, **scope**, and **included statuses**.
4. Use transactions, atomic update operations, and constraints to avoid lost updates or half-finished states.
5. Distinguish **synchronous in-transaction** updates from **asynchronous event-driven** updates, including lag and deduplication mechanisms.
6. Understand the roles of `GENERATED COLUMN`, views, materialized views, summary tables, and caches.
7. Write reconciliation queries, design tests, and plan rebuilds when derived data drifts.
8. Evaluate denormalization decisions with real measurements rather than relying on the slogan "no JOINs will be fast."

## 2. Understanding Concepts Before Designing

### 2.1. Source Data and Source of Truth

**Source data** consists of the values the system treats as the basis for establishing a business fact, such as:

- Order lines containing quantity and **unit price at time of sale**.
- Student enrollment records for a class.
- Confirmed payment transactions.
- User post-like events under defined rules.

The **source of truth** is the place or mechanism recognized as the reference when multiple copies or derived values diverge. The source of truth must be defined at the **semantic** level, not just saying "table A is primary": status conditions, timing, and cancellation/deletion handling must still be clear.

For example, if `order_items` stores quantity and finalized unit price, we can define:

\[
\operatorname{orderTotal}(o)
= \sum_{i:\,i.order\_id=o.order\_id}
  i.quantity \times i.unit\_price
\]

When the total amount in `sales_orders` is a **pre-stored value from the formula above**, the detail table serves as the source data for this metric, unless the system has a separately defined settlement override mechanism.

### 2.2. Aggregate Data

**Aggregate data** is produced by computing over **a set of rows**, for example:

- Total paid orders per day.
- Revenue by month and branch.
- Active enrolled students per course.
- Total stock of a product across warehouse locations.
- Transaction count and total amount per account.

Common SQL aggregate functions include `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX`. An aggregate table must have a **grain (unit per row)**. For instance, a daily revenue summary table per store has the logical key `(business_date, store_id)`—not "one row per order."

### 2.3. Counter

A **counter** is a value representing the count of a set of objects or events:

- `posts.like_count` — number of currently active likes.
- `courses.active_enrollment_count` — active enrollments count.
- `sales_orders.item_count` — number of detail lines.
- `folders.file_count` — number of files in a folder under chosen rules.

A counter **does not carry a unique meaning** from its name alone. For instance, "number of items in an order" could be:

1. Number of **order lines**: `COUNT(*)`.
2. Total **product units**: `SUM(quantity)`.
3. Number of **distinct product codes**: `COUNT(DISTINCT product_id)`.

With two lines having quantities 2 and 3 of the same product, those three calculations yield **2, 5, and 1**, respectively. Names, formulas, and units must be recorded in the data dictionary.

### 2.4. Precomputed / Derived Value

This is a value computable from other data, yet generated or stored before read query time:

- `line_amount = quantity * unit_price`.
- `order_total = SUM(line_amount)`.
- `customer_lifetime_value` from qualifying orders.
- A membership tier label based on accumulated points.
- A `sales_last_30_days` metric updated periodically.

A value can be precomputed **directly in the DBMS**, **inside an application transaction**, **by an event worker**, **by a periodic batch**, or **in an analytical warehouse**. Each method carries a different consistency contract.

### 2.5. Denormalization Is a Choice, Not the Default

A normalized relational model reduces data duplication that causes update anomalies. Denormalization **intentionally accepts some redundant data** to improve a specific goal. That does not mean normalized data is "slow," nor that storing a computed value automatically breaks normalization rules.

Before denormalizing, prove the rationale: which query is slow, what read/write load is significant, what target response time is desired, and whether users accept data lag.

## 3. Three Ways to Answer the Same Question

Suppose each order has multiple lines. To display the total amount and line count, there are three main approaches.

| Approach | How it operates | Strengths | Risks or costs |
|---|---|---|---|
| **Compute on read** | `JOIN`, `GROUP BY`, and `SUM/COUNT` at query time | Simple source of truth, minimal duplicate data | Repeated computation cost; can raise latency under heavy reads |
| **Pre-store and update synchronously** | Write line changes **and** total/counter in the same transaction | Fast reads, committed state can stay consistent | Every write path must follow rules; adds locks and write work |
| **Pre-store and update asynchronously** | Events/CDC/batch update summary table after source data | Decouples read/write loads, suits reports and multi-system setups | Has lag; requires idempotency, late/duplicate handling, reconciliation |

There are also variants: **regular views** (computed on query), **materialized views** (storing query results for refresh), **generated columns** (computed from same-row columns), **summary tables**, application caches, or separate analytics systems.

**Do not mix up mechanisms:** a `GENERATED ALWAYS AS` column from two columns on the same row is not the same as a `SUM` across multiple rows; a materialized view does not automatically have the same freshness as base tables just because its name contains the word "view."

## 4. From Normalized Tables to Pre-Stored Data

Below is a **PostgreSQL** example simplified to focus on counters and totals. Real systems must also add customers, products, authorization, and business workflows.

### 4.1. Two Core Data Tables

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'DRAFT',
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    paid_at TIMESTAMPTZ,

    -- Two derived values stored on the orders table.
    item_count INTEGER NOT NULL DEFAULT 0,
    order_total NUMERIC(18, 2) NOT NULL DEFAULT 0,

    CONSTRAINT ck_order_status
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELED')),
    CONSTRAINT ck_item_count_nonnegative
        CHECK (item_count >= 0),
    CONSTRAINT ck_total_nonnegative
        CHECK (order_total >= 0),
    CONSTRAINT ck_paid_time
        CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES sales_orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),

    -- Computed from SAME-ROW columns.
    line_amount NUMERIC(18, 2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED,

    PRIMARY KEY (order_id, line_no)
);
```

Here:

- `quantity` and `unit_price` are source data for computing the value of a single **order line**.
- `line_amount` is a precomputed value **within the same row**, maintained by PostgreSQL via a generated column expression.
- `item_count` and `order_total` are pre-stored values on the **parent table**, derived from multiple child rows.
- `customer_id` and `product_id` are simple IDs in this minimal example; a full model would include relationships/foreign keys to their respective tables.
- `CHECK (item_count >= 0)` and `CHECK (order_total >= 0)` block negative values, yet **do not prove** they equal the actual sum/count of `order_items`.

**Example business rule:** before an order is paid, lines can be edited; after transitioning to `PAID`, prices and quantities are locked by the application workflow. If business rules allow post-payment edits, separate adjustment/refund rules are needed so history is not broken.

### 4.2. Two Formal Definitions

For an order `o`:

\[
\operatorname{itemCount}(o)
=\left|\{i\in\mathrm{order\_items}:i.order\_id=o.order\_id\}\right|
\]

\[
\operatorname{orderTotal}(o)
=\sum_{i.order\_id=o.order\_id}i.line\_amount
\]

If there are no lines, we **define the total as 0** by convention for this purpose. In SQL, `SUM` over a set with no non-`NULL` values returns `NULL`, so displays or reconciliations typically require `COALESCE`.

### 4.3. Sample Data

An order has three lines:

| line_no | product_id | quantity | unit_price | line_amount |
|---:|---:|---:|---:|---:|
| 1 | 501 | 2 | 125,000.00 | 250,000.00 |
| 2 | 502 | 1 | 80,000.00 | 80,000.00 |
| 3 | 503 | 4 | 5,000.00 | 20,000.00 |

Then:

- `item_count = 3` — three **order lines**.
- `SUM(quantity) = 7` — seven **product units**.
- `order_total = 350000.00` — sum of three lines, without assuming discounts, taxes, or shipping fees.

If business rules require the payable total to include taxes/fees/discounts, you **cannot** use the formula above alone and call it "amount customer must pay." Metric names must match approved formula components.

## 5. Computing Directly from the Source: Basis for Reconciliation

Before pre-storing, know how to obtain the exact result **from source data**.

### 5.1. Aggregating with SQL

```sql
SELECT
    o.order_id,
    COUNT(i.line_no) AS actual_item_count,
    COALESCE(SUM(i.line_amount), 0)::NUMERIC(18, 2)
        AS actual_order_total
FROM sales_orders AS o
LEFT JOIN order_items AS i
       ON i.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Explanation:

1. `LEFT JOIN` retains orders with no lines yet.
2. `COUNT(i.line_no)` counts **child rows with a line_no value**, not synthetic NULL rows produced by the outer join.
3. For an order with no lines, `COUNT(i.line_no) = 0`.
4. `SUM(i.line_amount)` with no matching lines returns `NULL`; `COALESCE(..., 0)` converts it to 0 per the **metric's convention**.
5. `GROUP BY o.order_id` yields one group per order (assuming primary key uniqueness).

Writing `COUNT(*)` after a `LEFT JOIN` causes an empty order to be counted as **1** because the outer join creates one row with `NULL` child columns. This is a common mistake when designing counters.

### 5.2. Counting Lines, Quantities, and Distinct Products

```sql
SELECT
    order_id,
    COUNT(*) AS number_of_lines,
    COALESCE(SUM(quantity), 0) AS number_of_units,
    COUNT(DISTINCT product_id) AS distinct_products
FROM order_items
GROUP BY order_id;
```

These three metrics do not replace each other. A mandatory part of defining `item_count` is: **counting lines or counting units?** In this lesson, it counts **order lines**.

### 5.3. Avoiding Row Multiplication When Joining Other Tables

Suppose each order line has multiple promotion records or tracking events. Joining `order_items` directly with another one-to-many table and then calling `SUM(i.line_amount)` can repeat the same line and add it multiple times.

The solution is aggregating at the **right grain** before joining or using appropriate subsets:

```sql
WITH item_summary AS (
    SELECT order_id,
           COUNT(*) AS item_count,
           SUM(line_amount) AS order_total
    FROM order_items
    GROUP BY order_id
)
SELECT o.order_id,
       COALESCE(s.item_count, 0) AS item_count,
       COALESCE(s.order_total, 0) AS order_total
FROM sales_orders AS o
LEFT JOIN item_summary AS s
       ON s.order_id = o.order_id;
```

Keeping a grain of one row per order in the summary avoids inflating results when data passes through multiple JOINs.

## 6. Why and When Should Aggregates Be Pre-Stored?

### 6.1. Beneficial Cases

A precomputed counter/total can make sense when:

- A list must read thousands of objects, each needing its like count or total amount.
- A query groups data many times per second while source data changes infrequently.
- A dashboard is viewed continuously and can tolerate brief update lag.
- A metric is used as an atomic write guard, e.g., `remaining_seats > 0` when reserving seats.
- Need to store a **finalized snapshot** of a calculation at a business moment, e.g., committed selling price.
- Reporting systems need fast queries on daily/monthly aggregates without scanning huge transaction sets.

### 6.2. Cases Where Denormalization Is Premature

Consider keeping the normalized model when:

- Data is small, recomputation queries are fast and impose negligible load.
- The metric is rarely read while source data updates continuously.
- Formulas change frequently or have multiple unstandardized interpretations.
- Strict accuracy against the latest state is needed immediately, yet the architecture only has asynchronous processing.
- No resources exist to monitor and repair data drift.
- Simply missing an index or poorly written queries; optimization is possible without adding redundant data.

Denormalization is usually an **evidence-based optimization step**, not a substitute for understanding `GROUP BY`, indexes, or execution plans.

### 6.3. Storing Historical Snapshots Differs from Aggregate Caches

An order detail should keep `unit_price` at the time of purchase. This price may differ from `products.current_price`. This is a **business-meaningful historical value**, not merely a cache you are allowed to overwrite with current pricing.

Conversely, `sales_orders.item_count` on a draft order is a **derived copy** of the line count, recomputable from the source if the source is complete.

Distinguish them right in the data dictionary:

| Type | Example | Rebuildable from where? |
|---|---|---|
| Source data | `order_items.quantity`, finalized unit price | From corresponding business events/sources |
| Same-row computed value | `line_amount` | From `quantity * unit_price` |
| Pre-stored counter | `item_count` | From `order_items` row count |
| Pre-stored total | `order_total` | From `line_amount` values if policy permits |
| Historical snapshot | Transaction sale price, exchange rate at settlement | **Not necessarily** recoverable from current price/rate tables |
| Report aggregate | Daily/monthly revenue | From transactions/events per finalized definition |

## 7. Synchronous Updates: Keeping Source Data and Counters in the Same Transaction

If a metric must be **accurate immediately upon transaction commit**, organize source changes and derived data within the same transaction scope, or let the DBMS maintain it via an appropriate mechanism.

### 7.1. Example: Adding a Line and Increasing the Total

Suppose an order with actual ID `101` is currently `DRAFT`. We add a line with quantity 2, unit price 125,000, giving `line_amount = 250000`.

```sql
-- PostgreSQL: example on an existing DRAFT order.
BEGIN;

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price
) VALUES (
    101, 1, 501, 2, 125000.00
);

UPDATE sales_orders
   SET item_count = item_count + 1,
       order_total = order_total + 250000.00
 WHERE order_id = 101
   AND status = 'DRAFT'
RETURNING order_id, item_count, order_total;

-- Backend MUST check that UPDATE returns exactly 1 row.
-- Otherwise, ROLLBACK the entire transaction instead of COMMIT.
COMMIT;
```

**Step-by-step explanation:**

1. `INSERT` writes the source data.
2. `UPDATE ... item_count = item_count + 1` increments the counter based on the **current value in the DB**, not assigning an old number read by the app.
3. `UPDATE ... order_total = order_total + 250000.00` adds the increment.
4. `status = 'DRAFT'` restricts editing finalized orders per the example policy.
5. Both steps are in the same transaction: if `INSERT` errors or `UPDATE` fails, the backend must roll back; commit only if everything is valid.
6. In real applications, **the delta value must come from DB-validated detail data**, or be computed via thoroughly tested logic; do not trust client-supplied totals.

This is an illustrative pattern. Since `INSERT` and `UPDATE` are two statements, **the workflow must verify the UPDATE row count before deciding COMMIT/ROLLBACK**. Running this block manually and committing regardless of an empty `RETURNING` can create data drift. A backend stored procedure/transaction can encapsulate the rule to reduce the risk of skipping steps.

### 7.2. Correctness Under Concurrent Requests

Compare two update patterns:

**Unsafe when splitting read–write:**

```text
Request A reads item_count = 3.
Request B reads item_count = 3.
A computes 3+1 and SETs item_count = 4.
B computes 3+1 and SETs item_count = 4.
Final value can end up as 4, even though two lines were added.
```

That is a **lost update**. Writing `SET item_count = item_count + 1` inside a single DBMS `UPDATE` statement uses state managed by row locking/concurrency mechanisms, avoiding the simple overwrite pattern above in many popular transactional DBMSs, including PostgreSQL.

However, atomic increments are **not enough** if adding the line and incrementing the counter occur in two separate transactions, or if another write path bypasses the rule.

### 7.3. Deleting or Editing Lines Requires Applying Corresponding Deltas

If deleting a line with `line_amount = 80000`, you must:

- Delete the **exact line** from the source.
- Decrement `item_count` by exactly one, **only if a line was actually deleted**.
- Subtract the exact value of the deleted line from `order_total`.
- Ensure the entire group of changes commits/rolls back together.

If editing `quantity` from 2 to 3, the counter **stays unchanged**, while the total increases by `1 * unit_price`. If changing `product_id` while keeping `line_no`, review price recalculation and unit-price history policies.

**General formula:**

\[
\Delta_{\mathrm{total}}
= \mathrm{lineAmount}_{\mathrm{new}}
- \mathrm{lineAmount}_{\mathrm{old}}
\]

For a new insert, the old value is treated as 0; for a deletion, the new value is treated as 0.

An effective approach is obtaining old/new values from `RETURNING`, CTEs, or in-DB logic depending on the product. Do not rely solely on client-sent data, as changes may occur between client read and server write.

### 7.4. Inserts, Updates, and Deletes Are All Write Paths

A management program must cover all three:

```text
INSERT order_items -> +1 line, +line_amount
DELETE order_items -> -1 line, -line_amount
UPDATE order_items ->  0 lines, +(new_line_amount - old_line_amount)
```

If actions exist for **deleting an order**, **moving a line between orders**, **canceling an order**, **restoring records**, **importing data**, or **direct admin writes**, the data dictionary must specify how they affect aggregates. Implementing only the `INSERT` branch is an incomplete aggregation solution.

## 8. DBMS-Maintained Options: Generated Columns, Triggers, Procedures

### 8.1. Generated Column: Value Derived from Same-Row Columns

In PostgreSQL, a generated column like:

```sql
line_amount NUMERIC(18, 2)
    GENERATED ALWAYS AS (quantity * unit_price) STORED
```

helps protect the **same-row** relationship between quantity, unit price, and line amount. When `quantity` or `unit_price` changes validly, the DBMS recomputes the generated value per generated-column rules.

In PostgreSQL, generated column expressions are restricted by product rules and are not a place for arbitrary subqueries aggregating all lines of an order. Therefore, you **cannot simply write `order_total GENERATED ALWAYS AS (SUM(order_items...))`** and expect it to work like a regular generated column.

### 8.2. Triggers: Used to Protect All DB Write Paths

Triggers can fire when inserting, updating, or deleting source lines to update aggregates. Conceptually:

```text
AFTER INSERT order_items:
    +1 to item_count
    +NEW.line_amount to order_total

AFTER DELETE order_items:
    -1 from item_count
    -OLD.line_amount from order_total

AFTER UPDATE order_items:
    +(NEW.line_amount - OLD.line_amount) to order_total
    if order_id changed: subtract from old order, add to new order
```

**Advantages:** multiple applications writing through the DBMS still pass through triggers when triggers are enabled and not bypassed by special privileges/settings.

**Costs:** triggers add write work and behavioral complexity; they can cause lock contention, be hard to trace on errors, and break on key moves or bulk data operations. You must test multi-row operations, trigger ordering effects, transactions, runtime, and DBMS trigger enable/disable behavior.

For a system with a single write API, stored procedures or service-layer transactions can be easier to observe. There is no rule that "every denormalized table must have triggers."

### 8.3. Basic Constraints Are Needed Either Way

A counter `NOT NULL CHECK (item_count >= 0)` blocks negative values. Yet it **does not prove `item_count = COUNT(order_items)`**. Source data keys and constraints are still required:

- `PRIMARY KEY` on order lines.
- `FOREIGN KEY` to orders.
- `CHECK (quantity > 0)`.
- Rules restricting edits after payment.
- Write permissions and unified update paths.

The DBMS is a strong line of integrity defense, but **declarative constraints usually express only part of the relationship between a counter and all source rows**.

## 9. Incrementing Counters Does Not Equal Accurate Counting

Suppose there is a video view counter. The system wants each **valid view event** to increment the counter by one. If a client sends the event, the network times out, and the client retries, one event can be received twice.

**An atomic `UPDATE counter = counter + 1` can still double-count.** It only prevents lost updates when two requests increment concurrently, without knowing whether two requests represent the same business event.

### 9.1. Event IDs and Idempotency

A common approach is attaching a unique `event_id` to an accepted event and incrementing the counter only when inserting that event **succeeds for the first time**.

PostgreSQL example:

```sql
CREATE TABLE posts (
    post_id BIGINT PRIMARY KEY,
    view_count BIGINT NOT NULL DEFAULT 0
        CHECK (view_count >= 0)
);

CREATE TABLE view_events (
    event_id UUID PRIMARY KEY,
    post_id BIGINT NOT NULL REFERENCES posts(post_id),
    observed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Using a **stable** `event_id` across retries of the same event:

```sql
-- $1 = event_id (UUID), $2 = post_id (BIGINT).
WITH inserted_event AS (
    INSERT INTO view_events (event_id, post_id)
    VALUES ($1, $2)
    ON CONFLICT (event_id) DO NOTHING
    RETURNING post_id
)
UPDATE posts AS p
   SET view_count = p.view_count + 1
  FROM inserted_event AS e
 WHERE p.post_id = e.post_id
RETURNING p.post_id, p.view_count;
```

In this pattern:

- A new event passes through `INSERT ... RETURNING` and increments the counter **once**.
- A retry with the same `event_id` hits the primary key conflict; `DO NOTHING` returns no rows, so the `UPDATE` does not increment the counter.
- Inserting the event and incrementing the counter belong to a single atomic statement in PostgreSQL.
- If no rows are returned, distinguish **already-processed event** from an **actual error** per the API contract; do not always report failure.
- With massive event volumes, keeping every event forever increases storage; design an appropriate lifecycle and deduplication window.

**Important:** this example counts **recorded events**; it does not automatically guarantee "one view per person" or bot filtering. Defining a valid view must be enforced via separate business policies.

### 9.2. Do Not Generate a New ID on Every Retry

If an API generates a new `event_id` on the server for **every retry**, it cannot recognize that two requests belong to the same event. Idempotency only works when the same logical action shares a key and processing rule.

## 10. Asynchronous Aggregates: Freshness Is Part of the Contract

Not every metric needs updating immediately inside the source transaction. For example, a daily revenue dashboard can tolerate a few minutes of lag, whereas **spendable balance** or **last available seats** usually require stronger consistency mechanisms per business requirements.

An asynchronous aggregation architecture:

```mermaid
flowchart LR
    A["Application writes transaction"] --> DB[("Source tables")]
    DB --> O["Outbox / CDC / events"]
    O --> W["Aggregation worker"]
    W --> S[("Summary table / read model")]
    S --> R["Reporting API / Dashboard"]
    DB --> C["Reconciliation job"]
    C --> S
```

**Flow:** write business event → reliably detect change → worker processes → summary table updates → dashboard reads.

### 10.1. What Does Eventual Consistency Mean?

If an order is paid at 10:00:00, the transaction table commits, and the daily revenue table is updated by a worker at 10:00:03, during those three seconds:

- Source data reflects the new order.
- The reporting aggregate **does not yet reflect** the new order.
- Two valid queries can return different results.

That is **eventual consistency**, provided the pipeline functions properly and eventually converges on the defined result. Do not advertise "100% exact real-time revenue" if the summary table refreshes only every 15 minutes.

### 10.2. Commitments to Record for Asynchronous Data

| Attribute | Question to decide |
|---|---|
| Freshness | How many seconds/minutes of lag are acceptable? |
| Timestamp | By transaction time, event time, or worker receipt time? |
| Included statuses | Only PAID, or also REFUNDED/CANCELED? |
| Event delivery | Can events duplicate, be lost, or arrive out of order? |
| Deduplication | Is there an `event_id`, offset, or version number? |
| Reconciliation | When are aggregates compared against source data? |
| Correction | Full rebuild, windowed backfill, or delta compensation? |
| Monitoring | How are backlog, lag, error rate, and mismatched rows measured? |

Display "Data updated as of ..." or equivalent information on dashboards when freshness affects user decisions.

### 10.3. Outbox and Dual-Write Risk

An error-prone implementation:

1. Commit order to the database.
2. Send a statistics update message via a message broker.

If step 1 succeeds and step 2 fails, the reporting table can miss the order. If reversed, an event can be sent when the transaction ultimately rolls back.

**Transactional outbox** solves the core of this problem within one DBMS: write the business record and **outbox record in the same transaction**, after which a worker/publisher forwards events elsewhere. However, the worker may redeliver messages; the receiver must still be idempotent. Outbox does not automatically create exactly-once processing guarantees across all layers.

### 10.4. Out-of-Order Events

Example order statuses:

```text
DRAFT -> PAID -> REFUNDED
```

If a worker receives `REFUNDED` before `PAID` and simply adds/subtracts in arrival order, total revenue can temporarily go wrong or even turn negative. Fixes depend on architecture:

- Use per-entity monotonically increasing version numbers and apply events in valid order.
- Use a ledger/event table with unique IDs and aggregate from complete events.
- Apply idempotent operations and design rule-based compensations.
- When detecting a version gap, pause/buffer/re-read source state.
- Maintain the ability to rebuild metrics from the source of truth.

Do not infer from "the broker runs stably" that every consumer will always receive events **exactly once in global system order**.

## 11. Regular Views, Materialized Views, and Summary Tables

### 11.1. Regular Views: Not Equivalent to Storing Results

A regular SQL view provides a way to name a query:

```sql
CREATE VIEW v_order_totals AS
SELECT
    o.order_id,
    COUNT(i.line_no) AS item_count,
    COALESCE(SUM(i.line_amount), 0)::NUMERIC(18, 2)
        AS order_total
FROM sales_orders AS o
LEFT JOIN order_items AS i
       ON i.order_id = o.order_id
GROUP BY o.order_id;
```

When querying this view, PostgreSQL normally executes a plan based on the underlying base tables. A view **is not automatically a precomputed cache table**, even though SQL usage resembles a table. It can be optimized via source indexes, early filtering, and sound queries.

### 11.2. Materialized View: Storing Query Results

PostgreSQL supports materialized views storing a query's results, requiring **REFRESH** to update from the source.

Example of revenue by **Vietnam business day** from paid orders, assuming `order_total` is finalized and remains stable after PAID:

```sql
CREATE MATERIALIZED VIEW mv_daily_paid_sales AS
SELECT
    (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_day,
    COUNT(*) AS paid_orders,
    SUM(order_total)::NUMERIC(20, 2) AS gross_amount
FROM sales_orders
WHERE status = 'PAID'
  AND paid_at IS NOT NULL
GROUP BY (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE;

CREATE UNIQUE INDEX uq_mv_daily_paid_sales_day
    ON mv_daily_paid_sales (business_day);
```

Querying the report:

```sql
SELECT business_day, paid_orders, gross_amount
FROM mv_daily_paid_sales
ORDER BY business_day DESC;
```

When wanting to update results with new data:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY mv_daily_paid_sales;
```

**Important conditions:** in PostgreSQL, `REFRESH ... CONCURRENTLY` requires the materialized view to already be **populated** and have at least one qualifying `UNIQUE` index covering all rows, not an expression index or conditional (partial) index; other deployment rules and version constraints also apply. The example creates a populated materialized view and a unique index for one row per day before running concurrent refresh.

**Does not auto-update:** adding new `PAID` orders **does not immediately change the materialized view**. An appropriate refresh schedule or trigger workflow is needed. The refresh interval determines report lag.

### 11.3. Self-Managed Summary Table

Instead of refreshing the entire result each time, you can create a table:

```sql
CREATE TABLE daily_paid_sales (
    business_day DATE PRIMARY KEY,
    paid_orders BIGINT NOT NULL DEFAULT 0
        CHECK (paid_orders >= 0),
    gross_amount NUMERIC(20, 2) NOT NULL DEFAULT 0
);
```

A worker handling PAID orders can use `INSERT ... ON CONFLICT DO UPDATE` to add order counts/totals by day. However, this is **insufficient** if events are redelivered, orders change status, refunds occur, or old records are edited. Unique events, compensation rules, idempotency, and reconciliation are needed. Self-managed tables are more flexible than materialized views but carry greater maintenance responsibility.

### 11.4. Comparing the Forms

| Form | Where results are stored | When updated? | Key points to remember |
|---|---|---|---|
| Regular view | Usually does not store query results as a snapshot | On read, per DBMS plan | Easy to keep accurate to current source data |
| Materialized view | Stores results | On refresh | Has lag; refresh has cost and prerequisites |
| Custom summary table | Stores results | Per transaction, worker, or batch designed by the system | Flexible, yet must handle idempotency and drift yourself |
| Application/distributed cache | Memory or cache store | Per TTL/invalidation/update | Needs expiration, eviction, and read-correctness strategies |

There is no single best option for every metric.

## 12. Time-Based Aggregation: Dates, Time Zones, and Statuses

A seemingly simple metric like "today's revenue" can still cause discrepancies without clear definitions.

### 12.1. Which Timestamp to Choose?

An order may have:

- `placed_at` — when the order was created.
- `paid_at` — when payment succeeded.
- `refunded_at` — when refunded.
- `updated_at` — when data was modified.

If a report is titled **revenue by payment date**, using `placed_at` will be wrong when a customer orders yesterday and pays today. Choose the right business timestamp and maintain that timestamp consistently across reporting systems.

### 12.2. Defining Time Zones and Interval Boundaries

With timezone-aware timestamps in PostgreSQL:

```sql
SELECT
    (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_day,
    COUNT(*) AS paid_orders
FROM sales_orders
WHERE status = 'PAID'
  AND paid_at IS NOT NULL
GROUP BY 1
ORDER BY 1;
```

A payment near UTC midnight may belong to a different calendar day in Vietnam. Do not group solely by UTC date and label it "Vietnam business day."

If a business defines its **operating day** starting at 04:00 instead of 00:00, the formula changes again. The data dictionary must specify interval bounds, time zones, and special time rules.

### 12.3. Which Statuses Are Counted?

An order may transition through `DRAFT`, `PAID`, `CANCELED`, `REFUNDED`. If a report only filters `status = 'PAID'`:

- An order once PAID that is now REFUNDED may vanish from historical reports if only current status is stored.
- "Gross revenue," "net revenue," and "cash collected" do not share the same formula.
- Partial payments or multiple refunds require a dedicated transaction data model.

In this lesson, `mv_daily_paid_sales` only illustrates **the sum of orders currently carrying status PAID by paid_at date**. Do not call it an official accounting metric or net revenue without a complete definition and reconciliation workflow.

## 13. Detecting Derived Data Drift

**Data drift** in this context means the discrepancy between a pre-stored value and the value derived from the source of truth under an agreed formula, not the machine learning model drift term.

### 13.1. Order Reconciliation Query

Using the schema in Section 4:

```sql
WITH actual AS (
    SELECT
        o.order_id,
        COUNT(i.line_no)::INTEGER AS actual_item_count,
        COALESCE(SUM(i.line_amount), 0)::NUMERIC(18, 2)
            AS actual_order_total
    FROM sales_orders AS o
    LEFT JOIN order_items AS i
           ON i.order_id = o.order_id
    GROUP BY o.order_id
)
SELECT
    o.order_id,
    o.item_count AS stored_item_count,
    a.actual_item_count,
    o.order_total AS stored_order_total,
    a.actual_order_total
FROM sales_orders AS o
JOIN actual AS a
  ON a.order_id = o.order_id
WHERE o.item_count <> a.actual_item_count
   OR o.order_total <> a.actual_order_total
ORDER BY o.order_id;
```

An **empty** result means no drift was detected for the scanned rows under the current formula. It **does not automatically prove** source data is business-valid, free of fraud, or unchanging during the check.

### 13.2. Reconciliation Needs a Consistent Data Snapshot

If a reconciliation job reads parent and child tables across separate queries, a transaction might add an order line between the two reads. Drift reports might reflect **two different points in time** rather than an actual bug.

Use a single query with proper snapshot semantics, or appropriate transactions/isolation levels when comparing multiple tables; verify your DBMS's MVCC behavior properly. On the other hand, huge reconciliation queries also consume resources. You can batch by ID, check by time window, or sample first followed by scheduled full audits.

### 13.3. Derived Data Does Not Always Mean "Auto-Fix" Is Allowed

If a settled paid order has `order_total = 350000`, yet current order lines sum to 340000, investigate:

- Was an order line modified after payment?
- Are there fees/discounts outside the formula?
- Was a new formula applied while the old snapshot was a legally valid historical value?
- Is there an unreflected refund event?
- Was there an import error or duplicate job run?

**Do not automatically overwrite a legally finalized value with `SUM(order_items)`** without a policy determining the source of truth. In historical cases, remediation may involve recording an adjustment transaction, storing versions, or auditing rather than silent overwriting.

### 13.4. Monitoring Metrics

- Number of rows with mismatched counters.
- Absolute value / drift rate over time.
- Aggregation worker lag time.
- Pending and failed event counts.
- Deduplicated/skipped duplicate processing rate.
- Rebuild/backfill completion time.
- Number of rollbacks due to constraint violations and conflicts.

Set alerts according to business impact; a view counter lagging by a few minutes may be acceptable, whereas class capacity must never exceed its allocated limit.

## 14. Rebuilding, Backfilling, and Repairing Drift

Once derived data is stored, plan for **the day it becomes wrong or the formula must change**.

### 14.1. Rebuild Strategy

1. Select the approved source of truth.
2. Write the recomputation formula with exact statuses, time windows, units, and NULL rules.
3. Decide scope: full, by date, by foreign key, or by version.
4. Take a consistent snapshot if needed and avoid letting reconciliation choke the system.
5. Write results to a staging table or via a safe update method.
6. Verify total row counts, total values, drift rates, and edge cases.
7. Switch read/update sources under a controlled workflow; handle events arriving during the rebuild.
8. Log who ran it, formula version, scope, and results.

### 14.2. Common Mistake When Rebuilding While Writes Continue

Suppose a rebuild job starts from data at T1. While it computes, a worker receives event T2 and updates the counter. When the rebuild overwrites the summary table with the T1 snapshot, **the T2 change can be lost**.

You can apply one of these patterns:

- Pause or lock update paths in a controlled way, rebuild, then resume.
- Rebuild up to a specific **watermark**/offset, then replay changes after that mark.
- Use a shadow table, compare, and atomically switch the read source.
- Record applied versions or offsets to reject older events during replay.

The choice depends on change sources and downtime tolerances. Do not run an `UPDATE ... SET total = (SELECT SUM(...))` on continuously mutating production data assuming all deltas will be preserved.

### 14.3. Backfilling When Adding Pre-Stored Columns

Suppose a table already holds millions of orders and `item_count` and `order_total` were just added. The new columns may default to `0`, **which does not mean old data is actually 0**.

A rollout plan may follow this sequence:

1. Add new schema compatible with the old application version.
2. Deploy controlled dual-writes, or mechanisms updating new values for incoming changes.
3. Backfill old values in batches using locks/versions/watermarks to avoid lost updates.
4. Reconcile completely and monitor discrepancies.
5. Switch read queries to pre-stored columns once quality and freshness meet targets.
6. Gradually remove old computation if permitted, keeping a rollback plan.

This is a **data migration**, not just an `ALTER TABLE ADD COLUMN`.

## 15. Performance Cost: Fast Reads Do Not Mean Faster Overall

### 15.1. Benefits for Read-Heavy Workloads

When a dashboard sees very heavy reads and infrequent source changes, precomputing avoids repeated `GROUP BY`s. If listing 100 orders only needs `order_id`, `item_count`, and `order_total`, reading columns from the parent table can be simpler than aggregating child rows on every page.

However, **with appropriate indexes and optimized queries**, direct aggregation is sometimes already fast enough. Measure.

### 15.2. Costs for Write-Heavy Workloads

With a shared counter table, every change may update the same row:

- Increases write operations and logs.
- Causes row-lock contention when many requests target one object.
- Causes indexes or data pages to update more frequently.
- Lengthens transaction durations and conflict rates.
- Generates work for event pipelines or refresh jobs.

For example, a viral video receiving thousands of views per second: updating **one `view_count` row** directly on every event becomes a hot spot. Sharded counters, batching, or asynchronous processing may be needed depending on immediate accuracy requirements.

### 15.3. Sharded Counters and Limits

Instead of one row:

```text
post_id=42, view_count=1,000,000
```

you can have multiple buckets:

```text
post_id=42, bucket=0, count=120000
post_id=42, bucket=1, count=135000
...
post_id=42, bucket=7, count=125000
```

Total views are calculated via `SUM(count)` across buckets or aggregated further in the read layer. Distributed writes reduce single-point contention, yet require:
- A stable bucket selection strategy.
- Accurate counting / event deduplication.
- Multi-bucket read aggregation or cache updates.
- Procedures for changing bucket counts and reconciliation.

This is an advanced optimization; do not implement it before proving a single counter has become a bottleneck.

### 15.4. Metrics to Measure Before and After

| Metric | Question |
|---|---|
| Read latency P50/P95/P99 | Do users experience a meaningful improvement? |
| Time/cost per query | How much CPU, I/O, buffer hits, or scans? |
| Write transactions per second | Is write amplification increasing? |
| Lock wait time | Is the counter becoming a hot spot? |
| Row/index/WAL storage | How much overhead do summary columns and tables consume? |
| Freshness lag | Are reports updating quickly enough? |
| Drift rate | How many counters/totals differ from the source? |
| Recovery time | If the summary table breaks, how long does a rebuild take? |

Use `EXPLAIN`/query plans, monitoring metrics, and benchmarks with realistic read/write loads. "Fast" does not reside in the names `materialized view` or `denormalized`.

## 16. Differences Across Database Systems and Tools

General concepts are fairly stable, while syntax and technical guarantees vary.

| Topic | What to check |
|---|---|
| Generated/computed column | Support for `STORED`, `VIRTUAL`, syntax, and expression limits |
| Materialized view | Built-in support? Auto-refresh or manual/scheduled invocation? |
| Trigger | Execution timing, multi-row support, trigger ordering, transaction properties |
| Upsert | `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, or `MERGE` syntax and concurrency behavior |
| Transaction/isolation | Default isolation level, row locks, deadlocks, and retry patterns |
| CDC/outbox | Change log source availability, ordering/offsets, and retention policies |
| JSON/NoSQL | Support for atomic counters per document/key or separate materialized projections? |
| Analytical warehouse | Incremental summary tables, auto-updating materialized views, or periodic refreshes? |

Examples:

- **PostgreSQL** has `GENERATED ... STORED` (version-dependent), materialized views needing refresh, and `INSERT ... ON CONFLICT`.
- **MySQL** supports generated columns and `INSERT ... ON DUPLICATE KEY UPDATE`, but lacks built-in materialized views operating with the same PostgreSQL syntax.
- **SQL Server** has computed columns and indexed views with distinct deployment rules; you cannot copy PostgreSQL's `REFRESH MATERIALIZED VIEW`.
- **SQLite** supports generated columns in qualifying versions and in-transaction updates; check version-specific constraints/features.
- In **NoSQL**, a document can embed counters or snapshots, yet you must still solve concurrency, retries, atomicity limits, and derived data across documents.

This lesson uses PostgreSQL to illustrate principles, without assuming all examples run verbatim on other products.

## 17. Controlled Denormalization Decision Process

A denormalization decision should be documented step by step:

1. **Name the metric**: `item_count` is line item count, not total product units.
2. **Point to the source of truth**: `order_items` rows under specific status rules.
3. **Write the canonical formula**: `COUNT`, `SUM`, `NULL` handling, discounts/taxes, and rounding.
4. **Measure current queries**: is it truly a bottleneck? Would indexes or SQL optimization suffice?
5. **Determine required freshness**: immediate after commit or tolerating 5-minute lag?
6. **Select mechanism**: generated column, transaction, trigger, materialized view, batch, CDC/outbox, or cache.
7. **Cover all source mutations**: insert, edit, delete, cancel, refund, import/export, retries.
8. **Design idempotency** when events and retries are involved.
9. **Design reconciliation/rebuild** before going to production.
10. **Measure and monitor** read/write costs, drift, lag, and recoverability.
11. **Assign derived data owner**: who handles alerts, approves formulas, and operates backfills?
12. **Version the formula**: so business changes can distinguish old/new metrics.

A design decision record can document:

| Attribute | Illustrative decision |
|---|---|
| Metric | `sales_orders.item_count` |
| Definition | Number of `order_items` lines belonging to the order |
| Source | `order_items` |
| Consistency requirement | Accurate immediately in committed state for DRAFT orders |
| Mechanism | Synchronous update in the insert/update/delete transaction |
| Constraints | `NOT NULL CHECK(item_count >= 0)`; FK and PK on source |
| Allowed drift | 0 after commit (excluding controlled migration states) |
| Reconciliation | `COUNT(i.line_no)` across orders |
| Drift remediation | Isolate, investigate, then rebuild from approved source |
| Testing | Insert/delete/update, concurrent insert, rollback, retry |
| Owner | Order service and data team |

## 18. Common Misconceptions and Mistakes

**"Storing `order_total` makes the database unnormalized, so it is always wrong."** Intentional denormalization can be sound when meeting performance or historical goals; what matters is the data contract and accuracy mechanism.

**"A column `item_count NOT NULL CHECK(item_count >= 0)` guarantees an accurate count."** No. It only enforces non-negativity and non-nullness, without checking against actual row counts.

**"Using `COUNT(*)` after `LEFT JOIN` always counts child rows accurately."** No. Parent rows without children still produce an outer-join row; use `COUNT(child.non_null_key)` or pre-aggregate children before joining.

**"`COUNT(*)`, `SUM(quantity)`, and `COUNT(DISTINCT product_id)` are all product counts."** They mean different things. Document the metric unit clearly.

**"Pre-stored data only needs updating on `INSERT`."** `UPDATE`, `DELETE`, cancellations/refunds, relationship changes, and imports can all affect it.

**"Putting two write statements side-by-side makes it safe."** They must be inside one transaction or an appropriate atomic statement, checking success before committing; if any step errors, roll back.

**"`SET count = count + 1` is enough to stop duplicate processing."** No. This prevents lost updates at the increment level, yet does not know whether two requests share the same event ID.

**"PostgreSQL materialized views are always as fresh as source tables."** No. They require refreshes and have lag between refreshes.

**"An event UUID guarantees never double-counting."** Only if the event ID stays stable across retries, the system has proper uniqueness/idempotency, and error workflows are designed properly.

**"When rebuilding, just overwrite the summary table with COUNT/SUM results."** Concurrent source changes during a rebuild can drop deltas or overwrite new data. Use watermarks, staging, locking, or proper coordination.

**"Paid orders can have prices recomputed from the current catalog."** Current prices may differ from purchase-time prices. Financial snapshots must be preserved and adjusted via formal workflows.

**"No need to specify timestamps in revenue definitions."** Order date, payment date, and posting date are not equivalent; time zones and refund statuses also affect metrics.

**"Read optimizations always make the system faster."** Summary columns or tables add writes, locks, WAL, storage, and recovery work; measure the whole system workload.

## 19. Practice Exercises

### Exercise 1. Distinguishing Three Counters

An order has three lines: product A quantity 2, product A quantity 1, and product B quantity 4. Calculate `COUNT(*)`, `SUM(quantity)`, and `COUNT(DISTINCT product_id)`.

*Answer:* **3 lines**, **7 units**, and **2 product codes**, respectively. Choose column names matching the exact definition rather than calling all of them `item_count`.

### Exercise 2. Order Total Amount

Lines: 2 × 125,000, 1 × 80,000, and 4 × 5,000. Calculate line count, total units, and total amount before taxes/fees/discounts.

*Answer:* **3 lines**, **7 units**, **350,000**. If payable total after taxes/fees is needed, the corresponding rules and data must also be known.

### Exercise 3. Why `COUNT(*)` Fails with Outer Joins

`sales_orders` contains order 10 with no line items. What number might `SELECT o.order_id, COUNT(*) FROM sales_orders o LEFT JOIN order_items i ... GROUP BY o.order_id` return for order 10? Write the fix.

*Answer:* It could return **1** because the outer join creates a row. Use `COUNT(i.line_no)`, where `line_no` is declared `NOT NULL`, or pre-aggregate children before `LEFT JOIN`.

### Exercise 4. Identifying Lost Updates

Two requests both read `view_count = 100`, and both write `SET view_count = 101`. How can the result be wrong?

*Answer:* The counter can end up at **101** instead of **102**. Use atomic increments in the DB while recording source events and handling retries/idempotency if needed.

### Exercise 5. Inserting a Line Then UPDATE Returns Zero Rows

A transaction inserted into `order_items`, yet updating `sales_orders` with `status = 'DRAFT'` returned 0 rows because the order was already PAID. May it `COMMIT`?

*Answer:* Not under the example contract. The entire transaction must roll back or return an error per workflow; committing just the line insert causes `order_total` and `item_count` to drift.

### Exercise 6. Handling Quantity Edits

A line has `quantity=2`, `unit_price=50000`. Quantity is edited to 3 without adding/deleting lines. How do `item_count` and `order_total` change?

*Answer:* `item_count` stays unchanged; `order_total` increases by **50,000**. If the order is already finalized, apply post-payment amendment rules instead of editing directly.

### Exercise 7. Choosing View vs. Materialized View

A daily revenue report runs early each morning; data may lag up to 10 minutes. Direct aggregation queries consume heavy resources. What can be considered?

*Suggested answer:* A summary table or materialized view refreshed on a suitable schedule, with freshness metrics, failure monitoring, reconciliation, and clear date/time/status formulas. No need to query source directly on every read if cost is too high.

### Exercise 8. Event Retries

An API records a view, commits, yet the client receives no response and resends the same event. If every delivery runs `UPDATE view_count = view_count + 1`, what happens?

*Answer:* The same view can be counted **twice**. A stable event ID, uniqueness/idempotency, and incrementing only when the event is accepted for the first time are required.

### Exercise 9. Rebuilding While the System Still Writes

A revenue rebuild job computes from a snapshot as of 10:00, while a worker already applied a 10:01 event to the summary table. The job overwrites with the 10:00 result at 10:02. What is the risk?

*Answer:* Losing updates applied after the snapshot. Use watermarks/offsets, shadow tables, synchronized cutover, or appropriate protection mechanisms.

### Exercise 10. Distinguishing Revenue by Date

An order is created at 23:30 on Dec 1 Vietnam time and paid at 00:15 on Dec 2. Which date does it belong to when calculating **paid orders per Vietnam day**?

*Answer:* **Dec 2**, if the payment date is determined from `paid_at` in `Asia/Ho_Chi_Minh` timezone. Do not use `placed_at` when the metric is defined by payment date.

### Exercise 11. Remaining Seats Counter

A class has capacity 20, with 19 active enrollments. Two students concurrently register for the last spot. Write the principle protecting the source.

*Suggested answer:* Use a conditional remaining-seats update `remaining_seats > 0` in the DB and insert the enrollment in the same transaction, verify exactly one row updated, enforce a unique constraint on the enrollment pair, and handle rollbacks/retries. Reading `remaining_seats` from the UI and inserting rows is insufficient.

### Exercise 12. Detecting Drift

An order stores `item_count = 4`, yet querying `order_items` counts 3 lines. Should you immediately reset the counter to 3?

*Answer:* First verify the formula, source of truth, order status, snapshot scope, and whether concurrent writes are occurring. If this is truly a derived copy and policy permits, repair/rebuild in a controlled manner; if it is a finalized historical value, investigate and log changes.

### Exercise 13. Average Metrics and NULL

A group has `score` values of 80, 90, and `NULL`. How does `AVG(score)` differ from `AVG(COALESCE(score,0))`?

*Answer:* `AVG(score)=85` because NULL is ignored; `AVG(COALESCE(score,0))=170/3 ≈ 56.67`. Replace NULL with 0 only if business rules genuinely treat missing data as 0.

### Exercise 14. Explaining Freshness

The source table has 1,001 PAID orders; the materialized view has not refreshed, so the report shows 1,000. Is the data definitely wrong?

*Answer:* Not necessarily. If the report tolerates lag and displays the refresh time, this can be a valid temporary state. If the SLO requires immediate updates, the current design does not meet requirements.

### Exercise 15. Choosing the Right Mechanism

Fill in an appropriate mechanism for each case:

1. `line_amount = quantity * unit_price` within the same row.
2. `order_total` must be accurate immediately after commit.
3. Monthly revenue tolerating a few minutes of lag.
4. View counter with thousands of events/second tolerating slight lag.

*Suggested answer:* (1) Generated column or computed in-transaction per policy. (2) Synchronous transaction/trigger/stored procedure covering all write paths. (3) Materialized view or async summary table. (4) Event pipeline + idempotency + batching/sharded counter once demand is measured.

## 20. Precomputed Value Implementation Checklist

Before releasing a summary column, table, or view, verify:

- [ ] Performance/business rationale exists with measurements from real queries.
- [ ] Metric has a clear name, unit, formula, grain, and edge cases.
- [ ] Source of truth and meaning of `NULL`, 0, canceled/refunded statuses are defined.
- [ ] Historical snapshots are distinguished from recomputable caches.
- [ ] Consistency requirement is chosen: immediate post-commit or lag-tolerant freshness.
- [ ] All `INSERT`, `UPDATE`, `DELETE`, import, and status-change paths are covered.
- [ ] Synchronous updates have transactions/rollbacks and concurrency handling.
- [ ] Async updates have idempotency, duplicate handling, ordering, and lost-event handling.
- [ ] Domain constraints, PK/FK, and proper write permission limits exist.
- [ ] Reconciliation queries and drift/lag monitoring exist.
- [ ] Backfill/rebuild process handles concurrent source changes properly.
- [ ] Tests cover concurrency, rollbacks, retries, date/timezone boundaries, and formula changes.
- [ ] Additional write cost, lock contention, storage, and recoverability are measured.
- [ ] Derived data owner and version documentation exist.

## 21. Takeaways

- **Aggregate data** computes over a set of rows; a **counter** is a count metric with a specific unit; a **precomputed value** can come from one row or many rows.
- **Intentional denormalization** reduces read costs when genuinely needed, yet raises write costs and consistency maintenance duties.
- **Define the source of truth and formula before storing copies**; specify statuses, timestamps, time zones, NULLs, taxes/fees, and units.
- **Same-row generated columns** differ from multi-row sums; **regular views** differ from **materialized views**; summary tables and caches carry their own freshness guarantees.
- **Synchronous updates** require atomic/transactional operations covering inserts, edits, and deletes—not just a single increment command.
- **Asynchronous updates** must accept and communicate lag, handle duplicate/out-of-order events, and have reconciliation mechanisms.
- **Non-negative constraints do not guarantee a counter matches the source**; compare against source data with canonical queries.
- **Rebuilds/backfills must account for data changing while running**; without watermarks/synchronization, new changes may be overwritten.
- **Optimize based on measurements:** read latency, write cost, hot rows, freshness, drift, and recoverability.

A good denormalized design does not just make a query run fast. It also lets others answer accurately: **what does this value mean, where was it derived from, when is it updated, how long can it drift, and if it drifts, how is it recovered?** Once those questions have verified answers, aggregates, counters, and precomputed values truly become a reliable part of the database management system.
