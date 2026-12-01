# Normalization and Denormalization from a Read/Write Path Perspective

## Lesson Objectives

Data design directly affects the number of reads, number of joins, amount of data written, contention levels, and database maintenance overhead. Normalization reduces data duplication and protects consistency during updates. Denormalization can shorten read paths by pre-storing a subset of data or aggregated results, at the cost of synchronization overhead and the risk of data inconsistency.

In the **Data Modeling** chapter of the **DATABASE_PERFORMANCE** module, this lesson analyzes normalization and denormalization along actual read/write paths. The **DATABASE_PERFORMANCE** module builds a methodology for database performance optimization grounded in workload measurement, execution plans, statistics, and data access paths; its scope includes index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory, and verifying results after tuning. Therefore, modeling decisions should start from the workload, business constraints, and metrics before deciding how to organize the data.

After this lesson, you will be able to:

- Explain the goals of normalization and the anomalies caused by duplicated data.
- Evaluate the impact of a normalized model on read paths and write paths.
- Identify scenarios where denormalization can reduce joins or repeated aggregations.
- Choose an appropriate denormalization pattern such as business snapshots, summary tables, materialized views, or read models.
- Design maintenance strategies for denormalized data and handle concurrent updates, sync failures, and rebuilds.
- Measure read benefits alongside write costs, storage, I/O, locking, and operational complexity.

## 1. What Problems Do Normalization and Denormalization Solve?

**Normalization** organizes data into relations such that each fact or attribute is stored where ownership is unambiguous, minimizing duplication and reducing the risk of out-of-sync updates. Tables are linked via primary keys and foreign keys.

**Denormalization** intentionally duplicates a subset of data, or pre-stores computed results, to serve a specific read path with fewer joins or computations. Duplicated data requires clear rules defining the source of truth and a maintenance mechanism.

These two approaches are not an all-or-nothing choice for the entire system. An application can use a normalized model for core transactions while maintaining summary tables or denormalized read models for dashboards and search. Each part serves different query groups and consistency requirements.

### 1.1. Sales Data Example

A simple model might look like this:

```text
customers
  customer_id (PK)
  customer_name
  email
  region_id (FK)

regions
  region_id (PK)
  region_name

orders
  order_id (PK)
  customer_id (FK)
  created_at
  status

order_items
  order_item_id (PK)
  order_id (FK)
  product_id (FK)
  quantity
  unit_price

products
  product_id (PK)
  product_name
  current_price
```

Customer names and region names are stored in the tables responsible for managing them. Orders reference customers; order line items reference products. When a region name changes, the system updates a single row in `regions` instead of modifying millions of orders.

The read path for a regional revenue report must join multiple tables:

```sql
SELECT
    r.region_id,
    r.region_name,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN regions AS r
  ON r.region_id = c.region_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.status = 'COMPLETED'
  AND o.created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-11-01 00:00:00'
GROUP BY r.region_id, r.region_name;
```

The normalized model keeps data easy to update and limits duplication, while the report must perform joins and aggregations. If this report runs very frequently over large data volumes, an aggregated read model may be worth considering. Before changing anything, inspect the execution plan, row counts across each join, indexes, and statistics; the number of joined tables alone does not prove a query is slow.

## 2. Normalization and Data Anomalies

Normalization is often described through normal forms. In application design work, understanding the core principles matters more than mechanically applying a normal-form label.

### 2.1. Duplicated Data Causes Update Anomalies

Suppose an orders table also stores customer details:

| order_id | customer_id | customer_name | customer_email | total |
|---:|---:|---|---|---:|
| 1001 | 42 | An | an@example.test | 500000 |
| 1002 | 42 | An | an@example.test | 250000 |
| 1003 | 57 | Binh | binh@example.test | 900000 |

If customer 42 changes their email, every order row for that customer must be updated. If only some rows are updated, the data becomes contradictory. This is an **update anomaly**.

Other types of anomalies:

- **Insertion anomaly:** cannot store a customer before they place an order, or must create a dummy row just to retain customer details.
- **Deletion anomaly:** deleting the last order may inadvertently delete customer information if both are bundled in the same table.
- **Update anomaly:** an attribute is stored across multiple rows and can diverge after edits.

Extracting customers into a separate table gives each attribute a single place of ownership:

```sql
CREATE TABLE customers (
    customer_id bigint PRIMARY KEY,
    customer_name text NOT NULL,
    customer_email text NOT NULL UNIQUE
);

CREATE TABLE orders (
    order_id bigint PRIMARY KEY,
    customer_id bigint NOT NULL REFERENCES customers(customer_id),
    created_at timestamptz NOT NULL,
    status text NOT NULL
);
```

Orders can still retrieve customer details via a join. The foreign key enforces valid references; an index on the foreign key column may be necessary for access paths, as PostgreSQL does not automatically create an index on the referencing column when a foreign key is declared.

### 2.2. Selected Normal Form Principles

- **First Normal Form (1NF):** each cell holds a single value from a defined domain; avoid repeating column groups or unstructured lists of values in one column when individual elements need to be queried.
- **Second Normal Form (2NF):** the relation is in 1NF and non-key attributes depend fully on the entire candidate key, not just part of a composite key.
- **Third Normal Form (3NF):** the relation is in 2NF and eliminates improper transitive dependencies among non-key attributes; attributes describing a different entity should normally reside in that entity's relation.
- **Boyce-Codd Normal Form (BCNF):** for every non-trivial functional dependency, the left-hand side must be a superkey. BCNF handles more strictly certain edge cases that 3NF still permits.

For example, if `order_items` uses the composite key `(order_id, product_id)` and stores `product_name`, then `product_name` depends on `product_id`, not on the full order-line key. The product name is repeated in every order containing that product. Moving product attributes to `products` eliminates this redundancy.

However, not all duplicated data is wrong. `unit_price` in `order_items` is typically the price locked in at the time of purchase, not a redundant copy of `products.current_price`. This is a **business snapshot** that must be preserved so historical invoices do not change when the catalog price is updated. Distinguishing accidental duplication from meaningful historical data is an essential modeling step.

## 3. Impact of Normalization on the Read Path

Normalized models typically require joining tables to assemble related data. Actual cost depends on row counts, selectivity, join keys, indexes, and join algorithms.

### 3.1. When Joins Are Not the Bottleneck

A query joining multiple tables can still be very fast if:

- Each table is filtered with selective predicates.
- Join keys have compatible data types and appropriate indexes.
- Row count estimates are accurate.
- Nested Loop iterates only over a small set, or Hash/Merge Join processes larger sets efficiently.
- Required data is resident in cache or has manageable I/O.

Do not denormalize just because a query has three or four `JOIN`s. First inspect `EXPLAIN (ANALYZE, BUFFERS)`, estimated vs. actual rows, loops, buffer reads, sort/hash spills, and per-node timing.

### 3.2. When Normalization Makes the Read Path Expensive

Normalization can introduce significant cost in certain workloads:

- Dashboards continuously joining multiple tables and aggregating large histories.
- List-reading APIs needing to fetch the same set of attributes from several relations for every row.
- Queries repeating the exact same computations or joins over large datasets.
- Reports requiring aggregations across time, region, product, and sales channel dimensions.
- A read path with a very tight SLA while the transactional model is optimized for accurate updates.

In these cases, instead of overhauling the entire core model, you can add a read structure tailored to the critical query. That structure must be maintained and have its costs measured independently.

## 4. Impact of Normalization on the Write Path

Normalization usually allows updating an attribute in one place, though a single business action may need to write to multiple tables within the same transaction.

For example, creating an order might require:

1. Creating a row in `orders`.
2. Creating one or more rows in `order_items`.
3. Decrementing stock in `inventory`.
4. Recording payment or related status.

Changes requiring consistency must be executed within an appropriate transaction. Long transactions hold locks longer, increasing wait times and rollback likelihood. Indexes on those tables must also be maintained on writes, so overly wide index designs can increase write overhead.

One advantage of normalization is that changing a customer's name or default address only requires updating a single record. If that same information is copied into millions of orders, one change can generate massive writes, WAL volume, locks, and I/O. Thus, denormalizing to speed up reads can make the write path substantially more expensive.

## 5. Intentional Denormalization

Denormalization is the deliberate storage of additional data to serve a specific read path. Each pattern has different maintenance mechanics and consistency requirements.

### 5.1. Storing Business Snapshots

An order needs to retain the recipient name or shipping address at the time of placement, even if the customer updates their profile later. You can store the snapshot on the order:

```sql
CREATE TABLE orders (
    order_id bigint PRIMARY KEY,
    customer_id bigint NOT NULL REFERENCES customers(customer_id),
    created_at timestamptz NOT NULL,
    shipping_name text NOT NULL,
    shipping_address text NOT NULL,
    status text NOT NULL
);
```

`shipping_name` and `shipping_address` are historical transaction data. They do not need to sync when the customer profile changes. Document this meaning explicitly in the model so a sync process does not accidentally overwrite the snapshot.

Snapshots are usually justified when the value at the time of the event is part of the business fact: selling price, tax rate, shipping address, legal name on an invoice, or exchange rate used to settle the transaction.

### 5.2. Copying Attributes to Reduce Joins

You might copy `customer_region` into the `orders` table if queries very frequently filter or group by region at order creation time. However, you must decide what the field means:

- If you want the customer's current region, the copied value becomes stale when the customer changes regions.
- If you want the region at the time of the order, the value must be treated as a snapshot and never updated to match the current profile.

These two concepts are distinct. Column names and data documentation should make the distinction clear, e.g., `customer_region_at_order` if it is a snapshot. Do not use an ambiguous column for both current and historical reporting.

### 5.3. Summary Tables

If a dashboard frequently computes daily revenue by region from hundreds of millions of detail rows, you can maintain a summary table:

```sql
CREATE TABLE daily_region_sales (
    sales_date date NOT NULL,
    region_id bigint NOT NULL,
    order_count bigint NOT NULL DEFAULT 0,
    revenue numeric(18, 2) NOT NULL DEFAULT 0,
    PRIMARY KEY (sales_date, region_id)
);
```

The read path becomes simple:

```sql
SELECT sales_date, region_id, order_count, revenue
FROM daily_region_sales
WHERE sales_date >= DATE '2026-10-01'
  AND sales_date <  DATE '2026-11-01'
ORDER BY sales_date, region_id;
```

The query reads far fewer rows and performs far fewer joins than recomputing from detail tables. In return, the system must update the summary table whenever an order is created, completed, canceled, or adjusted. Failing to handle all state transitions and duplicate deliveries will corrupt the numbers.

### 5.4. Materialized Views

A materialized view stores the result of a query as of the time it was refreshed. It fits reports that can tolerate scheduled or on-demand staleness.

Example in PostgreSQL:

```sql
CREATE MATERIALIZED VIEW monthly_region_sales AS
SELECT
    date_trunc('month', o.created_at)::date AS sales_month,
    c.region_id,
    COUNT(DISTINCT o.order_id) AS order_count,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.status = 'COMPLETED'
GROUP BY date_trunc('month', o.created_at)::date, c.region_id;
```

Refreshing the entire view:

```sql
REFRESH MATERIALIZED VIEW monthly_region_sales;
```

In PostgreSQL, `REFRESH MATERIALIZED VIEW CONCURRENTLY` allows read queries to continue during refresh, provided the materialized view is already populated and has at least one suitable unique index covering all rows; multiple concurrent refreshes cannot run on the same materialized view. Refreshing still recomputes the contents using the defining query, so it can consume significant CPU, I/O, and time.

Materialized views are suitable when:

- The source query is heavy and invoked frequently.
- Data can lag within an acceptable refresh interval.
- Refreshes can be scheduled and completion times monitored.
- Mechanisms exist to handle refresh failures and track data freshness timestamps.

If near-real-time incremental updates are required, an incremental summary table or CDC pipeline may be better suited, though more complex to keep accurate.

### 5.5. Read Models and CQRS

In some systems, the write model and read model have different structures:

- **Write model:** optimized for business rules, transactions, constraints, and updating the source of truth.
- **Read model:** organizes data around specific screens, reports, or queries; can combine multiple sources, pre-store aggregates, and update asynchronously.

This is a common implementation in CQRS (Command Query Responsibility Segregation) architectures. It does not mandate two different databases; both models can live inside the same DBMS or be split across separate systems.

Read models simplify read paths, but introduce synchronization lag, duplicate-event handling, event ordering, rebuilds, and monitoring overhead. Use them only when read demands and business requirements clearly justify the operational cost.

## 6. Maintaining Denormalized Data

The hardest part of denormalization is not creating extra columns or tables—it is guaranteeing they remain accurately updated according to business definitions.

### 6.1. Defining the Source of Truth

For every duplicated attribute or aggregated value, document clearly:

- Which table or event stream is the authoritative source.
- Whether the copy is a historical snapshot or a replica reflecting current state.
- Which changes must trigger an update to the copy.
- The maximum acceptable staleness/lag.
- Who or which process is responsible for fixing discrepancies and rebuilding.

Without an explicit source of truth, multiple code paths may write to the same value and create hard-to-resolve conflicts.

### 6.2. Synchronous Updates in the Same Transaction

If a summary table must immediately reflect a business change, you can update the source and the summary table within the same transaction. For instance, when an order transitions from an incomplete state to completed, the application updates the order and the aggregate according to the state-transition logic.

Illustration of adding revenue to a specific group:

```sql
INSERT INTO daily_region_sales
    (sales_date, region_id, order_count, revenue)
VALUES
    (DATE '2026-10-15', 7, 1, 125000.00)
ON CONFLICT (sales_date, region_id)
DO UPDATE SET
    order_count = daily_region_sales.order_count + EXCLUDED.order_count,
    revenue = daily_region_sales.revenue + EXCLUDED.revenue;
```

This is only the aggregate-update statement. In a production system, you must only add when the order genuinely undergoes a qualifying transition, and the operation must be bound to the transaction updating the order. If the same event is processed twice, repeated addition will corrupt the totals. An idempotency mechanism or applied-event tracking is required.

### 6.3. Handling State Transitions and Adjustments

Revenue aggregation is not addition-only. A completed order can be refunded, canceled under policy, or have its amount adjusted. If the report only counts `COMPLETED` orders, when the status changes from `COMPLETED` to `CANCELLED`, the system must subtract the previous contribution from the corresponding bucket or recompute the bucket.

One way to think about this is computing the delta:

\[
\Delta Aggregate = Contribution_{new} - Contribution_{old}
\]

If the old state did not qualify, the old contribution is 0; if the new state does not qualify, the new contribution is 0. If the region or accounting date changes, subtract from the old bucket and add to the new bucket. These rules must cover updates, deletes, refunds, and historical corrections.

### 6.4. Asynchronous Updates via Events or CDC

When updating read models via a message queue or CDC, the source write transaction can complete before the read model is updated. This removes synchronous work from the transaction path, at the cost of eventual consistency.

Design considerations include:

- **At-least-once delivery:** an event may be redelivered; consumers must be idempotent.
- **Ordering:** events for the same entity must be processed in proper order or carry a version to discard stale events.
- **Atomicity between source write and event emission:** a transactional outbox writes the business change and event record in the same transaction, with a separate relay publishing the event.
- **Retries and dead-letter queues:** transient failures need bounded retries; unprocessable events must be captured for investigation.
- **Lag monitoring:** measure delay from source commit until the read model reflects the update.
- **Rebuild/replay:** ability to reconstruct the read model from the source or event history when drift is detected.

Do not use asynchronous updates if business requirements demand that reads immediately after commit reflect the latest change with zero lag. Document the exact consistency guarantee offered by the API.

### 6.5. Avoiding Contention on Hot Summary Rows

If thousands of transactions concurrently update the same `daily_region_sales` row for the same date and region, that row can become a hotspot. Transactions must wait for locks on the same record, increasing latency and reducing throughput.

Approaches to test include:

- Splitting the aggregate into multiple buckets or shards via a sub-key and summing at read time.
- Writing events to an append-only table and aggregating in batches.
- Batching multiple deltas to reduce updates to the same row.
- Separating reporting workloads from the transaction path if freshness requirements allow.
- Redesigning grouping keys to distribute updates, then measuring read aggregation cost.

Every approach involves trade-offs. Sharded summaries reduce write contention but require summing multiple buckets on read; batching reduces update frequency but increases data staleness.

## 7. Comparing Normalization and Denormalization Patterns

| Pattern | Read Path Benefits | Write / Operational Costs | Suitable When |
|---|---|---|---|
| Normalized model | Consistent data; reads may require joins | Shared attribute updates happen in one place; transactions may touch multiple tables | Core business transactions, frequently changing data |
| Snapshot on record | Historical queries avoid reconstructing past values | Increases storage; must capture at the right time and avoid accidental sync | Invoices, shipping addresses, locked-in prices |
| Duplicating current attribute | Reduces some joins/filters | Must sync when source changes; prone to staleness | Hot queries with clear gains and an explicit update policy |
| Summary table | Fast reporting, minimal repeated aggregation | Incremental/decremental updates, idempotency, contention, and rebuilds | Dashboards or reports with stable query shapes |
| Materialized view | Reuses expensive query results | Refreshes consume resources and introduce lag | Reports that accept scheduled refreshes |
| Read model / CQRS | Tailored structure per screen or use case | Pipelines, lag, retries, replays, and complex operations | Diverse read patterns, heavy read load |

## 8. Choosing a Model Based on Workload

Do not start with the question "is normalization or denormalization better?" Start with questions about access behavior.

### 8.1. Measure the Read Path

For each critical query, record:

- Call frequency and concurrency level.
- p50, p95, p99 latency, and SLA.
- Input/output row counts at each plan node.
- Number of joins, sorts, aggregates, and temporary spill volume.
- Buffer hits/reads, I/O, and CPU.
- Degree to which the same data is repeatedly read across queries.

If a query is slow due to missing indexes or stale statistics, denormalization may not address the root cause. If the dominant cost comes from repeatedly aggregating large histories, a summary table or materialized view may deliver clearer gains.

### 8.2. Measure the Write Path

Record:

- Transactions per second and read/write ratio.
- Number of tables and indexes updated per business operation.
- WAL/redo generated, IOPS, and commit duration.
- Lock waits, deadlocks, and hot rows.
- Update frequency of any duplicated attributes.
- Cost of batches, triggers, CDC, or refreshes.

If adding replicas causes a transaction to update more tables or more indexes, write latency can rise. Measure under concurrent load rather than running a single isolated SQL statement.

### 8.3. Clarify Consistency Requirements

Ask explicitly:

- Must reads immediately after commit see the new data?
- Can dashboards lag by 5 seconds, 1 minute, or 1 hour?
- Should historical metrics change when source profiles change?
- Is a consistent snapshot required across an entire reporting session?
- When the pipeline fails, what are the recovery time objective and replay strategy?

Consistency requirements dictate which denormalization patterns are viable. Do not adopt an asynchronous read model if the API promises read-your-writes without a mechanism to read from source or await sync.

## 9. Practical Example: Revenue Dashboard and Order API

An e-commerce system has two workloads:

| Workload | Characteristics | Goal |
|---|---|---|
| Order API | Many short transactions; creating orders, writing line items, updating inventory | Data correctness, predictable commits, low contention |
| Revenue dashboard | Large historical reads grouped by date/region/product; many concurrent viewers | Fast response, data can lag by an agreed interval |

The normalized transactional model keeps order and product updates consistent. Running large analytical aggregations from the dashboard directly against transactional tables can contend for I/O and CPU with the Order API.

One architecture keeps the normalized model as the source of truth and builds a daily/regional summary table for the dashboard. The summary update pipeline can run in one-minute batches or via events. If batched, the dashboard should display when data was last refreshed. If event-driven, monitor lag and handle duplicate events.

Before deploying, measure:

1. p95/p99 latency and throughput of the Order API while the dashboard runs.
2. Dashboard query duration, rows scanned, and temp I/O.
3. CPU, memory, I/O, and lock waits on the database.
4. Additional write cost into the summary table or pipeline.
5. Lag and accuracy of dashboard figures.

After deployment, re-run the same mixed scenario. If the dashboard speeds up but the Order API slows down due to updating a hot summary row, adjust the design—for example, by bucketing or batching updates. If dashboard staleness exceeds the SLA, change the sync frequency or mechanism.

## 10. Decision Process for Normalization vs. Denormalization

**Step 1 — Define business facts.** List entities, attributes, keys, relationships, and data lifecycles. Distinguish current attributes from historical snapshots.

**Step 2 — Model and normalize core data.** Place each attribute in its owning relation; define primary keys, foreign keys, unique constraints, and required checks.

**Step 3 — Capture the workload.** Select critical read queries and write transactions; measure frequency, concurrency, latency, row counts, joins, I/O, WAL, and lock waits.

**Step 4 — Identify the real bottleneck.** Read execution plans, inspect indexes, statistics, filter pushdown, estimated vs. actual rows, sort/hash spills, and system resources.

**Step 5 — Propose the minimal denormalization pattern.** Choose a snapshot, summary table, materialized view, or read model based on need; store only the data needed for the target query.

**Step 6 — Define the source of truth and maintenance strategy.** Choose synchronous updates, triggers, batches, outbox/CDC, or refreshes; specify idempotency, event ordering, lag, retries, and rebuilds.

**Step 7 — Verify consistency.** Compare denormalized values against queries computed from the normalized source; test inserts, updates, deletes, state transitions, refunds, and duplicate processing.

**Step 8 — Benchmark mixed workloads.** Run concurrent read and write workloads. Measure latency, throughput, CPU, memory, I/O, WAL, lock waits, storage, and sync lag.

**Step 9 — Decide and monitor.** Retain the change only if overall SLA improves, data meets accuracy guarantees, and operational costs are acceptable. Set up alerts for lag, summary drift, and refresh failures.

## 11. Common Misconceptions

- **"Normalization is always slow because of JOINs."** Joins can be cheap with proper indexes and cardinality; check the execution plan before changing the model.
- **"Denormalization is always faster."** Read paths may shorten while write paths, storage, cache footprint, and synchronization become more expensive.
- **"All duplicated data is redundant."** Locked-in prices, shipping addresses, or tax rates at transaction time are meaningful business snapshots.
- **"Triggers automatically solve consistency."** Triggers update synchronously, but you still have to manage locks, errors, state-transition logic, and transaction overhead.
- **"Summary tables only need to add when a new order arrives."** Cancellations, refunds, order edits, region changes, and duplicate events must also be handled.
- **"Materialized views update automatically when source tables change."** PostgreSQL requires explicit refreshes; refresh timing and cost must be designed.
- **"Eventual consistency does not affect users."** Staleness must remain within product SLAs and be observable.
- **"Adding one copied column has zero cost."** Every update can increase WAL volume, index maintenance, row width, and contention.
- **"Benchmarking read queries alone is enough."** Denormalization impacts write transactions and concurrent workloads; benchmark both.
- **"The read model is a second source of truth."** The source of truth must be unambiguous; read models should be reconstructible from the source or event stream.

## 12. Checklist for Evaluating a Data Model by Read/Write Paths

- [ ] Source of truth is defined for every entity and attribute.
- [ ] Current-state data is distinguished from historical snapshots.
- [ ] Insertion, update, and deletion anomalies from duplicated data are identified.
- [ ] Critical read queries and write transactions are measured with a representative workload.
- [ ] Execution plans, cardinality, indexes, statistics, and I/O are inspected before denormalizing.
- [ ] The chosen denormalization pattern fits the need: snapshot, summary table, materialized view, or read model.
- [ ] Update mechanisms, idempotency, error handling, and rebuild procedures are defined.
- [ ] Acceptable staleness and user-facing consistency requirements are specified.
- [ ] Lock contention, hot rows, WAL volume, storage, and maintenance costs are evaluated.
- [ ] Inserts, updates, deletes, state transitions, and duplicate events have been tested.
- [ ] Denormalized figures are reconciled against the normalized source to catch drift.
- [ ] Concurrent read/write workloads are benchmarked for p95/p99, throughput, and resource usage.

## Conclusion

Normalization places data in its rightful home, reduces duplication, and protects write consistency. Denormalization deliberately stores snapshots, copies, or pre-aggregated results to shorten read paths. The right choice depends on workload, SLAs, concurrency, join/aggregation costs, and consistency requirements.

Keep the source of truth unambiguous, measure the actual bottleneck before changing the schema, and apply the smallest denormalization pattern that solves the target query. Design maintenance for duplicated data up front—covering updates, deletes, state transitions, duplicate events, lag, and rebuilds. Only declare success when mixed read/write benchmarks demonstrate better overall performance and data accuracy remains within business commitments.
