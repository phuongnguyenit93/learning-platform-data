# Distinguishing Transactional Workloads from Analytical Workloads

In the **Storage Requirements** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a critical decision is determining whether a system must serve a **transactional workload (OLTP)**, an **analytical workload (OLAP)**, or both. This directly shapes the data model, schema, indexes, queries, transactions, isolation level, concurrency control, Java persistence boundaries, and performance tuning. It also governs connection error handling, schema evolution, security, and backups.

Both workloads read and write data, yet their purposes differ: **OLTP keeps individual business operations fast and correct**; **OLAP asks broad questions over large datasets to extract trends, metrics, and decisions**. Never pick a DBMS or table layout solely from labels like "SQL", "NoSQL", "real time", or "Big Data"; clarify each workload first.

After this lesson, learners will be able to:

- Distinguish OLTP and OLAP by query shape, rows touched, frequency, latency, consistency, and concurrency.
- Explain why short transactions and long analytical aggregations contend for resources.
- Recommend appropriate schemas, indexes, storage formats, read/write paths, and pipelines for each workload.
- Design Java boundaries when transactional data and reporting data are stored separately; recognize sync lag, duplicate errors, and security/backup needs.
- Write measurable requirements instead of vague statements like "the system must be fast".

## 1. Two Workloads from One Sales Example

An e-commerce platform has two requirements using the same order information:

1. When a customer clicks **Place Order**, the system checks inventory, creates the order, records the amount, and confirms the result. The operation must protect business invariants even under concurrent checkouts. This is an **OLTP** workload.
2. Every morning, staff want **revenue by day, sales channel, region, and product line over 12 months**, year-over-year comparisons, and customer cohort analysis. Queries scan many rows, join tables, and aggregate historical data. This is an **OLAP** workload.

One system can both record orders and produce reports. The question is not whether "order" data belongs to OLTP or OLAP: **the same business event can be stored in different models to serve both query types**. For example, the order record serves transactions in the source system, while the payment event becomes a fact row in an analytical store.

### 1.1. Practical Comparison Table

| Criterion | OLTP — Online Transaction Processing | OLAP — Online Analytical Processing |
| --- | --- | --- |
| Primary questions | "Was this order created?", "Is stock sufficient?", "Was payment recorded?" | "Total monthly revenue?", "Which segment grew?", "Quarterly retention rate?" |
| Unit of work | Transaction or small operation over a few to bounded rows | Queries scanning, grouping, aggregating, or analyzing many rows |
| Read/write profile | Frequent reads and writes at high rate acting on current state | Reads and computation dominate; data usually loaded in batches or streams |
| Query shape | Point lookup; selective filtering; INSERT/UPDATE/DELETE | Large dataset scans, JOIN, GROUP BY, window functions, aggregations |
| Latency priority | Low per-request latency, focusing on p95/p99 under high concurrency | Query completion time and multi-query throughput; seconds to minutes depending on need |
| Correctness | ACID, constraints, transactions, invariant enforcement on write | Metric definitions, completeness, transformation accuracy, and data cutoffs |
| Freshness | Many operations must read recently committed state | Minutes/hours lag often acceptable; near-real-time reporting needs explicit design |
| Typical modeling | Entity tables, appropriate normalization, PK/FK, selective indexes | Fact/dimension tables, summary tables, columnar or specialized models |
| Scaling patterns | Short transactions, contention management, connection pools, indexes, partitioning | Parallel reads, batching, partition pruning, columnar storage, pre-aggregation |
| Technology examples | PostgreSQL/MySQL/SQL Server and suitable transactional systems | Data warehouses, columnar analytical stores, data lakes/lakehouses, query engines |

These are **common characteristics**, not rigid boundaries. OLAP may involve writes and transactions; OLTP may run small summaries. A single relational database can serve both when scale and requirements permit. What matters is **each workload's access patterns and guarantees**.

## 2. Identifying Workloads via Queries and Data Touched

### 2.1. OLTP: Constrained Local Updates

Suppose Inventory owns available stock quantities. When asked to reserve `quantity` units, SQL can be written using **atomic check-and-write**:

~~~sql
-- PostgreSQL example; parameters must be bound from the application layer.
UPDATE inventory_stock
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
RETURNING available, version;
~~~

Before executing, the application must validate `quantity > 0`; the table needs `available >= 0` and a unique key on `sku`. If no row is returned, either the SKU does not exist or stock is insufficient. Never split this into "SELECT quantity, check in Java, then unconditional UPDATE" because two concurrent requests could read the same stale count.

When creating a reservation record and writing an outbox entry, related statements must execute **in the same local transaction**. A unique `request_id` and idempotency policy are needed to prevent double reservation after retries or dropped client responses. Response time here directly affects checkout UX.

### 2.2. OLAP: Broad Scans and Analytical Dimensions

Consider a fact table `fact_payment` holding each confirmed payment transaction with `paid_at`, `channel`, `currency`, `gross_amount_minor`, and a unique event ID. The following query computes paid transaction value by UTC day, channel, and currency:

~~~sql
-- PostgreSQL example; :from_time and :to_time are parameters.
SELECT date_trunc('day', paid_at AT TIME ZONE 'UTC') AS day_utc,
       channel,
       currency,
       COUNT(*) AS payment_count,
       SUM(gross_amount_minor) AS gross_minor
FROM fact_payment
WHERE paid_at >= :from_time
  AND paid_at < :to_time
GROUP BY 1, channel, currency
ORDER BY 1, channel, currency;
~~~

This query may scan millions of payments, group them, and sum totals. Filtering by a **half-open interval** (`>= from`, `< to`) prevents overlaps across time windows. Grouping by `currency` avoids summing across different currencies. `gross_minor` is nominal gross transaction amount in minor units; **do not assume it equals net revenue or profit**, since refunds, fees, taxes, cancellations, and revenue recognition rules also apply.

If similar analytical queries repeat often, pre-aggregating by day/channel or storing data in a columnar-optimized system may help. Even then, summary tables need update rules for refunds, late-arriving data, and corrections. You cannot run `GROUP BY` once and assume results stay valid forever.

### 2.3. Why Do Two `SELECT` Statements Have Very Different Costs?

Cost depends on **rows and bytes read, filter selectivity, JOIN count, row width, group cardinality, sorting, intermediate memory, and parallelism**. `SELECT * FROM orders WHERE id = ?` via primary key touches very few data pages, whereas `SELECT SUM(total) ... GROUP BY region` may scan most of historical data.

B-tree indexes accelerate point lookups and selective ranges; yet when reading most of a table, sequential scans or columnar storage can be faster. "Adding an index makes it fast" does not hold for every analytical query. Always inspect the **execution plan**, actual bytes scanned, memory, I/O, and measured timings.

## 3. Resource Contention When Running Both Workloads Together

A seemingly read-only dashboard can still slow down transactions:

- Broad aggregation queries scan many pages, competing for CPU, I/O, and memory bandwidth with short transactions.
- Large JOIN/GROUP BY operations consume RAM, generate temporary data, and spill to disk when memory runs out.
- Many reporting connections occupy pool slots or connection limits, forcing transactional requests to wait.
- Long-running queries hold snapshots/transactions open, pressuring MVCC and old-version cleanup; in some DBMSs and isolation levels, they also cause lock contention.
- Bulk `UPDATE` or `DELETE` ETL jobs on transactional tables generate heavy WAL, raise replication lag, bloat backups, and strain checkpoints.

Never claim every long read blocks writers: **exact behavior depends on DBMS, isolation level, MVCC, and statement type**. Even without direct write locks, resource contention alone can spike API p99 latency.

For example, a system normally achieving 180 ms p95 checkout latency may jump to 1.5 seconds while a full-table report runs. Adding an API cache will not solve the root issue if the bottleneck is transactional DB I/O or CPU. Evaluate resource isolation, query limits, indexing, data modeling, and ingestion schedules.

## 4. Data Modeling by Purpose

### 4.1. Transactional Model: Clear Invariants and Ownership

Simple example of transactional tables:

~~~sql
CREATE TABLE sales_order (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE sales_order_item (
    order_id BIGINT NOT NULL REFERENCES sales_order(order_id),
    line_no INTEGER NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor >= 0),
    currency CHAR(3) NOT NULL,
    PRIMARY KEY (order_id, line_no)
);

CREATE INDEX idx_sales_order_customer_created
    ON sales_order (customer_id, created_at DESC);
~~~

This is an **illustrative** schema, omitting full business needs like taxes, shipping, or payments. Modeling around entities keeps updates to an order and its line items within a single transaction boundary. Primary keys, foreign keys, `CHECK` constraints, and `version` enforce required invariants.

Indexes should come from real query paths: lookup by `order_id`, listing customer orders over time, or checking SKUs. Adding excessive indexes raises INSERT/UPDATE cost, storage size, and maintenance time. Normalization is also not an absolute goal by itself: storing a snapshot of the confirmed unit price on the order line is more accurate than always joining to the current price catalog.

### 4.2. Analytical Model: Facts, Dimensions, and Grain

Analytical stores commonly organize data around **facts** (measurable events) and **dimensions** (perspectives for filtering and grouping):

~~~mermaid
flowchart TB
    F["FactPayment — one row per confirmed transaction"]
    D1["DimDate — day, week, month"] --> F
    D2["DimChannel — sales channel"] --> F
    D3["DimProduct — product line"] --> F
    D4["DimRegion — region"] --> F
    F --> M["Measures: transaction count, gross amount"]
~~~

**Grain** must be defined before building a fact table. If each fact row represents **one payment transaction**, never join directly to multiple order line items and sum `gross_amount_minor`: a payment covering three items would be counted three times. To analyze by product, model facts at the **order-line** grain, allocate amounts via explicit rules, or construct an appropriate bridge table.

Key concepts:

- **Fact table:** unique event ID, dimension foreign keys, event timestamp, and well-defined measures.
- **Dimension:** channel name, region, product category, customer segment; may track attribute history (e.g., Slowly Changing Dimension Type 2) to report state as of event time.
- **Snapshot:** records state at periodic boundaries to answer "end-of-day inventory" or "open order count". Snapshots differ from payment event facts.
- **Aggregation/materialized view:** precomputes common metrics for dashboards, requiring refresh or incremental update policies.

Model choice depends on the question. Monthly payment total, completed order count, and inventory at 23:59 are three measures with **distinct business definitions**; do not force them into one shared summary table if doing so obscures semantics.

### 4.3. Row Store vs. Column Store

Row-oriented storage generally suits operations reading or writing full entity attributes on a few rows. Column-oriented storage generally suits scanning a subset of columns across massive row counts, enabling better compression and selective column reads. These are architectural tendencies, not absolute rules: the actual engine, indexes, caches, partitioning, and workload determine performance.

Do not move an OLTP table into a warehouse merely because columnar storage aggregates fast. Analytical stores can have ingestion lag or different limits on single-row updates, constraints, and transactions compared to transactional needs.

## 5. Separating the Transactional Path from the Analytical Path

When both workloads are large and have different service-level targets, architectures often separate the transactional writer from the analytical store:

~~~mermaid
flowchart LR
    U["Java Application"] -->|"Commands / business writes"| O[("OLTP database")]
    U -->|"Reads needing latest state"| O
    O -->|"Outbox / CDC / ETL"| P["Processing pipeline"]
    P -->|"Normalize, validate, deduplicate"| W[("Warehouse / OLAP store")]
    W --> B["Dashboards / analytics"]
    O -->|"Replication"| R[("Read replica")]
    R --> Q["Selected read queries"]
~~~

**The OLTP database is the authoritative source for transactions** within its ownership boundary. The warehouse is an analytical representation that may combine multiple sources and must declare its data freshness. Special cases such as HTAP can handle transactions and analytics on one platform, yet still require resource isolation, consistency guarantees, and cross-impact measurement.

### 5.1. Common Deployment Options

| Option | When appropriate | Primary limitations |
| --- | --- | --- |
| Single database with controlled reporting queries | Small data, few dashboards, spare capacity | Easily degrades transactional p95/p99 as reporting grows |
| Read replica for reporting reads | Relatively simple reports, replication lag tolerance | Still uses OLTP layout/indexes; heavy queries increase lag and consume resources |
| Materialized views / summary tables in same DB | Fixed-pattern metrics with moderate refresh frequency | Refresh cost; still shares underlying resources |
| Dedicated analytical DB/warehouse loaded in batches | Multi-dimensional reports, large data, update lag acceptable | ETL, orchestration, backfills, and pipeline operations |
| CDC or event stream into analytical store | Frequent updates needed, avoid scanning source tables | Complexity with ordering, duplicates, schema changes, and transport errors |
| HTAP / hybrid engine with resource isolation | Fresh queries needing both transactional and analytical traits | Must verify real latency, isolation, and cost guarantees |

**A read replica is not automatically a warehouse:** it usually mirrors OLTP schemas and mutations without building fact/dimension models, standardizing metric definitions, or resolving historical reporting needs. If analytical queries overload a follower, lag grows and can undermine failover readiness.

### 5.2. Data Synchronization: Snapshots, CDC, Idempotency, and Backfills

A sound pipeline must answer:

1. **Where does data come from?** Consistent snapshot, outbox, CDC/WAL/binlog, API, or periodic extraction. Combining an initial snapshot with a change stream requires a **log boundary/position** so nothing is missed or duplicated across handoff.
2. **How are events identified?** Event keys, business keys, and versions; the same event may arrive multiple times after retries. Consumers must prevent duplicate processing.
3. **How are out-of-order and late events handled?** Upserts by version, watermarks, recomputation windows, or targeted backfills may be needed.
4. **How do we know data is complete?** Monitor watermarks, backlogs, lag, record counts, and reconcile against authoritative sources.
5. **What happens when schemas change?** Manage data contracts, make compatible additions, migrate gradually, and verify metrics relying on legacy fields.

If the transactional DB commits successfully but event publishing fails, a **transactional outbox** can record the publish intent in the same transaction for later delivery. Replaying events can still produce duplicate messages; analytics must use ID/version deduplication so aggregations never double-count. Never equate "sent to broker" with "all dashboards are caught up".

## 6. Consistency: Correct Transactions and Correct Metrics Are Not the Same

### 6.1. OLTP Guarantees

For operations like deducting stock or confirming payment, you need:

- **Atomicity:** dependent parts of one operation commit or roll back together.
- **Consistency:** data constraints and business invariants are properly enforced.
- **Isolation:** concurrent transactions do not produce invalid outcomes under the chosen isolation level.
- **Durability:** committed data persists according to the storage system's guarantees.

Many invariants cannot be enforced by a single-row `CHECK` alone. Preventing double booking of the same time slot may require unique constraints, row locks, `SERIALIZABLE`, or concurrency-safe reservation logic. Choose an isolation level based on the anomalies you must prevent (lost update, write skew, phantom reads, etc.) and actual overhead.

### 6.2. OLAP Guarantees

Accurate analytical output requires more than SQL executing without error:

- **Correct metric definitions:** is "revenue" recognized at order placement, payment, or accounting close? Are refunds deducted?
- **Correct grain:** never double-count revenue via multi-row JOINs.
- **Correct time boundaries:** which timezone, based on `paid_at` or `created_at`, and how is late data handled?
- **Correct dataset coverage:** how far has the pipeline caught up; are partitions missing or events duplicated?
- **Reproducibility:** identical definitions, source data, and transformation versions must produce reconcilable results.

A dashboard may be consistent **against a specific analytical snapshot**, while that snapshot lags behind recent transactions. Distinguish **correct as of the finalized cutoff** from **live up-to-the-second state**.

## 7. Designing Measurable Performance Targets

"Needs to be fast" is insufficient for choosing storage. Set targets based on user behavior and expected data scale:

| Requirement | Illustrative target | What to measure |
| --- | --- | --- |
| Order write | p95 under 250 ms at 300 requests/s | End-to-end duration, p95/p99, errors, lock wait, commit latency |
| Order lookup by ID | p95 under 80 ms | Query plan, index hit, rows scanned, pool wait |
| 12-month aggregation dashboard | p95 under 8 seconds with 20 concurrent users | Query duration, CPU, memory spill, bytes scanned, concurrency |
| Dashboard freshness | 99% of payments appear within 5 minutes | End-to-end ingestion lag, watermark, errors and retries |
| Reconciliation | Zero missing/duplicate payment IDs beyond tolerance | Partitioned counts/checksums, currency totals |

These figures are **practice examples for writing specifications**, not universal rules. Real thresholds depend on user profiles, data volumes, budget, and agreement with business owners.

### 7.1. Assessing Transactional Load

Identify reads and writes per second, read/write ratio, transaction size, hot-key access skew, and concurrency. A system with low overall QPS can still stall if all transactions contend on one inventory row. Inspect connection pools, deadlocks, lock waits, WAL, and retry counts when selecting isolation mechanisms.

### 7.2. Assessing Analytical Load

Identify days/months of history, rows/bytes scanned, filter dimensions, largest group cardinalities, concurrent dashboard users, refresh frequency, and storage growth over time. Benchmark representative queries rather than a single `SELECT COUNT(*)`. Include peak-season workloads and realistic data sizes.

## 8. Persistence Boundaries in Java

Java applications should clearly separate **writable transactional paths** from **read-only analytical paths** using repositories/services and appropriate connection configurations. The example below uses two distinct `DataSource` instances to illustrate role separation; depending on architecture, they may point to separate DBMSs, clusters, or pools:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

record SalesByChannel(String channel, String currency, long grossMinor) {}

public final class PersistenceBoundary {
    private final DataSource transactionDataSource;
    private final DataSource analyticsDataSource;

    public PersistenceBoundary(DataSource transactionDataSource,
                               DataSource analyticsDataSource) {
        this.transactionDataSource = transactionDataSource;
        this.analyticsDataSource = analyticsDataSource;
    }

    public boolean decreaseStock(String sku, int quantity) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        try (Connection connection = transactionDataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int changed;
                try (PreparedStatement statement = connection.prepareStatement(
                        "UPDATE inventory_stock "
                      + "SET available = available - ?, version = version + 1 "
                      + "WHERE sku = ? AND available >= ?")) {
                    statement.setInt(1, quantity);
                    statement.setString(2, sku);
                    statement.setInt(3, quantity);
                    changed = statement.executeUpdate();
                }
                if (changed != 1) {
                    connection.rollback();
                    return false;
                }
                connection.commit();
                return true;
            } catch (SQLException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }

    public List<SalesByChannel> salesByChannel(
            java.time.Instant from, java.time.Instant to) throws SQLException {
        String sql = """
                SELECT channel, currency, SUM(gross_amount_minor) AS gross_minor
                FROM fact_payment
                WHERE paid_at >= ? AND paid_at < ?
                GROUP BY channel, currency
                ORDER BY channel, currency
                """;
        List<SalesByChannel> rows = new ArrayList<>();
        try (Connection connection = analyticsDataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setTimestamp(1, java.sql.Timestamp.from(from));
            statement.setTimestamp(2, java.sql.Timestamp.from(to));
            try (ResultSet result = statement.executeQuery()) {
                while (result.next()) {
                    rows.add(new SalesByChannel(
                            result.getString("channel"),
                            result.getString("currency"),
                            result.getLong("gross_minor")
                    ));
                }
            }
        }
        return rows;
    }
}
~~~

This example teaches **separation of responsibilities and parameter binding**, not a complete production API. `decreaseStock` does not yet implement reservation records, outbox writes, or idempotency; production systems must include them in the same transaction when required. The reporting method assumes the analytics store contains `fact_payment` populated under consistent definitions; `Timestamp`/timezone handling must match the column type and JDBC driver in use.

Add query timeouts, row limits, pagination or asynchronous exports for large reports, error handling, and separate pool configurations. Never grant transactional write privileges to the analytics database user; never let reporting batches accidentally draw from the OLTP connection pool. If the database supports read-only transactions, declare and apply them on read paths.

### 8.1. Connection Errors and Retries Have Different Consequences

- **OLTP:** if a connection drops right at `COMMIT`, the client may not know whether the transaction succeeded. Retrying a non-idempotent statement can double-charge or double-deduct stock; use request IDs, unique constraints, and source-state verification.
- **OLAP:** pure read queries can be retried on transient errors, while controlling timeouts, resource cost, and snapshots. If data is actively loading, a retry may see a different dataset; reports needing reproducibility require an explicit `as_of` cutoff or watermark.
- **Pipeline:** "half a batch loaded" is its own failure mode. Use staging tables, partitioned commits, idempotent merges, and checkpoint recovery.

## 9. Security, Backups, and Schema Changes

Separating OLTP and OLAP does not exempt the warehouse from data governance. A warehouse often aggregates multiple sources into a dataset more sensitive than any individual source:

- **Access control:** grant OLTP accounts minimal transactional privileges; BI tools should read only approved views/tables. Restrict personal data access and separate analytical from administrative roles.
- **Masking sensitive data:** avoid syncing tokens, passwords, or sensitive payment credentials; consider masking or pseudonymization for analytics.
- **Schema and data contracts:** evolve source fields via expand → migrate → contract; never let pipelines silently cast currency units incorrectly or alter status meanings.
- **Backup and recovery:** OLTP needs clear RPO/RTO to protect transactional state. An analytical store may be rebuildable from sources, logs, and ETL logic, yet rebuilding can take very long; maintain a backup/snapshot plan based on RTO, cost, and backfill capability.
- **Reconciliation:** verify transaction counts and currency totals per time window between source and analytics, excluding unfinalized states and accounting for refunds.

Replication is not a backup: accidental deletes propagate to replicas. Nor is a warehouse automatically a backup that can restore the transactional database; transformed or aggregated records may lack details needed to reconstruct raw transactions.

## 10. Case Study: Month-End Reports Slowing Down Checkout

A Java API uses PostgreSQL for order placement and an executive dashboard. Assumed metrics:

- Peak hour: 250 order placements/second; target p95 for the order API is 300 ms.
- Orders table has 80 million rows spanning 3 years.
- The dashboard runs monthly revenue queries by product group and region; each query scans tens of millions of rows.
- When 15 users open the dashboard concurrently, DB CPU approaches saturation, reporting queries spill to disk, and order API p95 jumps above 2 seconds.
- Product wants the dashboard updated within 10 minutes of payment; end-of-day accounting reports must be reconcilable.

**Propose a design following these steps:**

1. Identify which OLTP path must stay low-latency; list invariants that must hold regardless of load.
2. Explain why optimizing one `GROUP BY` or adding an index on the orders table may still fall short.
3. Compare three approaches: keep reporting on primary with query limits, offload to a read replica, and move analytics to a dedicated analytical store.
4. Propose a pipeline meeting the 10-minute freshness target; choose deduplication keys, lag monitoring, and backfill strategy.
5. Define "revenue", select the fact table grain, and handle refunds, cancellations, timezones, and currencies.
6. Define at least three measurements proving the new system protects OLTP and produces accurate analytics.

**One viable solution approach:**

- Keep order creation and inventory checks in short transactions with constraints and concurrency control in the authoritative database.
- Enforce reporting timeouts and concurrency caps as immediate mitigation; inspect plans/indexes and move dashboards off the transactional pool.
- At 80 million rows with multi-dimensional dashboards, prefer a dedicated warehouse or analytical store; a read replica can serve as an interim step but does not replace fact/dimension modeling.
- Sync committed changes via outbox/CDC or checkpointed ETL; load idempotently by event ID/version; monitor watermarks and alert past 10 minutes.
- Base gross payment metrics on confirmed payment events; treat refunds as separate events or governed adjustments, matching accounting policy.
- Measure order API p95/p99 while 15 dashboards run concurrently, query scan/memory spills, ingestion lag, duplicate/missing rates, and daily currency total discrepancies.

## 11. Storage Requirements Signoff Checklist

- [ ] Categorized workloads into **transactional queries, operational reporting, and historical analytics**.
- [ ] Documented typical queries, rows/bytes scanned, read/write rates, and concurrent users.
- [ ] Set p95/p99, throughput, timeout, and error thresholds for critical transactions.
- [ ] Specified required data freshness and how dashboard cutoffs are communicated.
- [ ] Defined data ownership, integrity rules, transactions, and isolation for writes.
- [ ] Selected schema/index models for OLTP and fact/dimension/aggregation models where analytics requires them.
- [ ] Established resource limits on reporting to protect transactional traffic.
- [ ] Designed deduplication, replay, late data handling, schema evolution, and reconciliation for pipelines.
- [ ] Enforced repository/`DataSource` boundaries and least-privilege access in Java.
- [ ] Defined backups, RPO/RTO, permissions, sensitive-data protection, and recovery steps.
- [ ] Verified with representative workloads rather than relying on technology marketing claims.

**Key takeaway:** OLTP optimizes for **short, correct, concurrent business operations**; OLAP optimizes for **broad scans, aggregations, and answering questions over historical data**. Multiple stores can work together, provided the design protects the authoritative write boundary, declares analytical freshness, and verifies both **transactional performance** and **metric accuracy**.
