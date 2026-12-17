# OLTP and OLAP: Differences Between Transaction Processing and Analytics

An e-commerce application performs two tasks that look deceptively similar because both use order data:

- **When a customer clicks "Place Order,"** the system must record the order, check inventory, and ensure it never sells more than remaining stock.
- **When a manager asks "How has regional revenue changed over the past 12 months?",** the system must read, aggregate, and compare a vast number of historical transactions.

These two scenarios call for different data organization and processing designs. **OLTP** (Online Transaction Processing) optimizes for **day-to-day operational transaction processing**; **OLAP** (Online Analytical Processing) optimizes for **analyzing data to uncover trends and support decisions**.

This lesson belongs to the **Database Architecture** chapter of the **DATABASE_FUNDAMENTALS** module. Knowledge of tables, keys, constraints, SQL, transactions, indexes, and concurrent access explains why these two workload types typically need different designs and why an analytical data warehouse may be separated from an application's operational database.

## 1. OLTP and OLAP Answer Two Different Kinds of Questions

**OLTP** answers questions such as:

- "Did this customer's new order succeed?"
- "Are there at least 2 units of product A left to sell?"
- "Can money be transferred between two accounts without losing or duplicating funds?"
- "What is the current status of order #1052?"

**OLAP** answers questions such as:

- "How has net revenue per category changed month over month?"
- "Which customer segment returned to purchase most often last quarter?"
- "Is there a significant difference in cancellation rates across regions?"
- "How have promotional campaigns affected average order value?"

The exact same order event can serve both purposes: first as a transaction that must execute **correctly**, and later as data to be **aggregated and interpreted**.

| Criterion | OLTP — Transaction Processing | OLAP — Analytical Processing |
| --- | --- | --- |
| **Goal** | Serve ongoing business operations; preserve valid state. | Explore, aggregate, and compare data to answer business questions. |
| **Users** | Applications, APIs, tellers, customers; high concurrency. | Analysts, BI reports, operations, management, data scientists. |
| **Operation profile** | Typically inserts, updates, deletes, and reads of a few records by key. | Typically reads many rows, filters, joins, groups, and computes aggregations. |
| **Data scope** | Current state and history required by operations. | Deep history, multi-source data, sometimes alongside summary tables. |
| **Target latency** | Usually very fast responses matching interactive user expectations. | Complex queries may run from seconds to minutes depending on data and SLA. |
| **Consistency priority** | Transactions, constraints, and concurrency control aligned with business rules. | Numeric consistency, metric definitions, data scope, and cut-off timestamps. |
| **Typical structure** | Entity-based tables, often normalized to reduce anomalies. | Dimensional models, star schemas, summary tables, columnar storage. |
| **How effectiveness is measured** | p95/p99 latency, throughput, error rate, lock contention. | Query duration, resource cost, data refresh time, metric accuracy. |

These are **common characteristics**, not absolute laws. OLTP systems still run statistical queries; OLAP systems still ingest and update data. Some modern engines support both workload types simultaneously.

## 2. Understanding "Transaction" and "Analytical" Properly

### 2.1. Transactions Are Not Only About Payments

In databases, a **transaction** is an execution unit comprising one or more operations governed by commit or rollback rules. Account registration, appointment booking, inventory updates, and exam score recording can all be OLTP transactions even when no money changes hands.

For example, placing an order may require completing a sequence of steps:

1. Verify sufficient stock under current conditions.
2. Decrement inventory.
3. Create the order header.
4. Create the order line items.
5. Commit the transaction once all database steps succeed.

If inserting the last line item fails, the system must avoid leaving a state of "stock deducted without a valid order." DBMSs provide **ACID** properties and concurrency control so applications can build reliable workflows.

### 2.2. Analytics Does Not Mean "Just Drawing Charts"

An OLAP query can scan millions of rows, join sales data with products, calendars, and regions, compute monthly totals, compare year-over-year periods, or feed forecasting models. Dashboards are merely one presentation layer.

For instance, "which month had the highest revenue?" differs fundamentally from "what is the status of order #1052?". The first requires defining **revenue**, **month**, and **data scope**, not merely running `SUM(amount)`.

## 3. OLTP Example: Processing Orders Safely

Suppose the application uses PostgreSQL with a minimal schema:

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku        VARCHAR(40) NOT NULL UNIQUE,
    price      NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    on_hand    INTEGER NOT NULL CHECK (on_hand >= 0)
);

CREATE TABLE orders (
    order_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status     VARCHAR(20) NOT NULL
               CHECK (status IN ('pending', 'paid', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_id   BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

This is an **illustrative schema**, assuming each product appears at most once per order. In a production system, `customer_id` should have a foreign key to a customers table; payment statuses and refunds may require dedicated entities.

A safer way to deduct stock than "read balance then write new balance" is a **conditional update**:

```sql
-- PostgreSQL: pass :product_id and :quantity via driver-appropriate parameters.
UPDATE products
SET on_hand = on_hand - :quantity
WHERE product_id = :product_id
  AND on_hand >= :quantity
RETURNING product_id, on_hand;
```

`:product_id` and `:quantity` denote **application parameters**, not PostgreSQL's sole placeholder syntax; drivers may use `$1`, `$2`. The application must verify that **exactly one row was updated**. If zero rows match, either the product does not exist or stock is insufficient.

Inside a transaction, the application pairs this update with inserting the order and its line items. If any mandatory condition fails, it issues `ROLLBACK` and returns an appropriate message. When purchasing multiple products simultaneously, lock ordering and deadlock/retry handling must also be considered.

**Why is this OLTP?** Each purchase modifies only a tiny set of records, yet many buyers may act concurrently. The system needs low latency, correctness, and contention control when updating the same product.

## 4. OLAP Example: Monthly Revenue by Category

After operating for several months, the business asks:

> "Each month, how much net revenue and how many units sold did each product category contribute?"

A straightforward reporting model might include:

- `fact_sales` — **sales line items** prepared for analysis;
- `dim_date` — calendar attributes for month, quarter, and year;
- `dim_product` — product names and categories;
- `dim_region` — regions defined by company classification rules.

Example analytical SQL query:

```sql
SELECT d.calendar_month,
       p.category_name,
       SUM(f.quantity) AS units_sold,
       SUM(f.net_revenue) AS net_revenue
FROM fact_sales AS f
JOIN dim_date AS d
  ON f.date_key = d.date_key
JOIN dim_product AS p
  ON f.product_key = p.product_key
WHERE f.is_finalized = TRUE
  AND d.calendar_month >= '2026-01'
  AND d.calendar_month <= '2026-12'
GROUP BY d.calendar_month, p.category_name
ORDER BY d.calendar_month, net_revenue DESC;
```

This assumes the date dimension has `calendar_month` formatted as `YYYY-MM` and `fact_sales.net_revenue` is loaded under a **consistent net revenue definition**. Boolean syntax (`TRUE`), string comparison rules, and execution optimizations should be verified against the chosen DBMS.

Be careful: **net revenue does not automatically equal `quantity × unit_price`**. It may need to subtract discounts and refunds, exclude unpaid or cancelled orders, and account for taxes, shipping, and revenue-recognition rules. With a wrong definition, even a fast query returning plausible-looking numbers yields a business-incorrect report.

**Why is this OLAP?** The query groups vast numbers of rows across time and category dimensions, computing totals along different slices. Analysts may continuously change filters, granularity, or metrics to investigate fluctuations.

## 5. How Do Both Workloads Shape Data Architecture?

### 5.1. I/O and Record Access Characteristics

OLTP typically locates records by **primary key, unique key, or highly selective predicates**. Examples: finding one order by `order_id`, updating one product's stock, recording one payment row.

OLAP typically reads **large volumes of data** to aggregate. Examples: scanning a full year of transactions, reading just a few columns such as date, category, and amount, and computing `SUM`/`COUNT`.

| Storage Aspect | Typical OLTP Preference | Typical OLAP Preference |
| --- | --- | --- |
| **Storage layout** | Row-oriented is useful when reading/writing full attributes of a few rows. | Column-oriented is useful when reading a few columns across very many rows. |
| **Indexes** | Primary keys, lookup indexes, transaction validation. | Partitioning, statistics, columnar layout, clustering, and engine-specific indexes. |
| **Write pattern** | Small, frequent writes from many concurrent users. | Batch or streaming loads; often optimized for bulk ingestion. |
| **Query profile** | ID lookups, conditional updates, short transactions. | Large scans, aggregations, multi-table joins, ad hoc queries. |
| **Common bottlenecks** | Row/lock contention, connection count, transaction volume, write I/O. | Scanning excessive data, missing partition pruning, shuffles, memory and compute cost. |

**Row-oriented storage (row store):** fields of a single row are stored close together; convenient when reading or writing most attributes of a few rows. **Column-oriented storage (column store):** values of each column are stored close together, often achieving high compression and speeding up aggregations over a few columns.

This is a general pattern; physical design still depends on the DBMS. A row-store DBMS can run reporting effectively at moderate scale; a column store can also support updates. **OLTP/OLAP classify workloads**, whereas row store/column store describe a technical storage choice.

### 5.2. Normalization and Dimensional Modeling

In OLTP, tables are usually designed around entities and data dependencies to limit redundancy. For example, customer names live in `customers`; orders store `customer_id` plus any point-in-time historical snapshots required.

In OLAP, organizing data into **facts** and **dimensions** makes analysis more flexible:

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_SALES : "date"
    DIM_PRODUCT ||--o{ FACT_SALES : "product"
    DIM_REGION ||--o{ FACT_SALES : "region"

    FACT_SALES {
        bigint order_line_id
        integer date_key FK
        integer product_key FK
        integer region_key FK
        integer quantity
        decimal net_revenue
        boolean is_finalized
    }

    DIM_DATE {
        integer date_key PK
        string calendar_month
        integer calendar_year
    }

    DIM_PRODUCT {
        integer product_key PK
        string category_name
        string product_name
    }

    DIM_REGION {
        integer region_key PK
        string region_name
    }
```

This is a **star schema**: a central `fact_sales` table linked to dimension tables. Not every OLAP table has to follow a star schema, and dimension tables may need to track history for attributes that change over time.

### 5.3. "Grain" Decides Whether Numbers Are Accurate

**Grain** is the exact level of detail represented by **each fact row**. For example: "each row of `fact_sales` represents one product line item in an order recorded at a point in time."

If you mix **order-level** rows with **line-item-level** rows and `JOIN` them directly, order values can get multiplied. Suppose Order A has two line items and `orders.total_amount = 300`. Joining to both line items and running `SUM(orders.total_amount)` erroneously yields 600.

Choose a sound approach: aggregate to the same grain before joining, measure values at the matching fact grain, or build dedicated summary tables. **Dimensional modeling makes data easier to query, but it cannot substitute for defining the right grain and metrics.**

## 6. Data Flow from OLTP to OLAP

Many systems separate the **transactional database** from the **analytical data warehouse** so heavy reports do not compete for resources with live purchases.

```mermaid
flowchart LR
    U["Customers / Staff"] --> APP["Application / API"]
    APP --> T[("OLTP Database\norders, inventory")]
    T --> E["CDC or periodic\nextraction"]
    X["Other Sources\nCRM, marketing"] --> E
    E --> P["Clean, reconcile,\nstandardize, transform"]
    P --> W[("OLAP Data Warehouse\nfacts and dimensions")]
    W --> BI["Reports / Dashboards /\nAnalytical queries"]
    BI --> A["Analysts"]
```

Key terms:

- **CDC (Change Data Capture)** captures inserts, updates, and deletes from a source system using DBMS/connector mechanisms, such as reading change logs or equivalent facilities.
- **ETL** (*Extract, Transform, Load*) extracts, transforms, and then loads data into the target system.
- **ELT** (*Extract, Load, Transform*) loads data into the analytical destination first, then transforms it using the target platform's compute engine.
- **Batch** moves data periodically (e.g., hourly); **streaming** processes events continuously or near-continuously. Streaming **does not automatically guarantee** every report is instantaneous or exact.
- **Data warehouse** stores integrated, structured data for analytics; a **data mart** is a subset tailored to a specific department or subject area.

### 6.1. A Change Event Can Travel Through Many Steps

Trace an order:

1. At **10:00**, a customer places an order. The app validates and writes it to OLTP.
2. A CDC stream or extraction job picks up the new record.
3. The pipeline normalizes statuses, standardizes timestamps, joins catalog metadata, and computes required metrics.
4. The OLAP warehouse receives the prepared records.
5. Dashboards reflect the update on the next load/refresh cycle.

Timestamps only illustrate progression; **actual latency** depends on the pipeline, data volume, load schedule, and report refresh behavior.

When the order is refunded the next day, the pipeline must update or insert an adjustment record so reported revenue is not overstated. An OLAP system does not automatically receive every OLTP change simply because both speak SQL.

### 6.2. Late, Duplicate, Out-of-Order, and Deleted Data

Issues that must be proactively handled:

| Phenomenon | Why It Happens | Common Mitigations |
| --- | --- | --- |
| **Late-arriving data** | Batch schedules, pipeline backlogs, network delays, offline events. | Define freshness SLAs, monitor lag, support backfills. |
| **Redelivered events** | Retries or at-least-once delivery semantics. | Event keys/versions, idempotent processing, deduplication. |
| **Out-of-order updates** | Multiple partitions, retries, network jitter. | Track versions/offsets, enforce ordering within guaranteed scopes, update rules. |
| **Post-sale refunds/cancellations** | Business state changes after initial sale. | Adjustment events or fact updates aligned with metric definitions. |
| **Deletions or hidden records at source** | Business requirements or retention policies. | Handle tombstones/deletes, retention policies, and target reconciliation. |
| **Source schema changes** | Added columns, type changes, shifting field semantics. | Schema evolution management, compatibility testing, pipeline monitoring. |

A trustworthy analytical system must **know how complete its data is**, not just run queries without errors.

## 7. Consistency: Transactional Correctness Differs from Reporting Correctness

The phrase "correct data" carries different requirements on each side.

### 7.1. In OLTP

The application cares whether transactional states remain valid:

- Inventory is never negative.
- Orders contain no line items pointing to nonexistent products (when foreign keys are enforced).
- Operations within a transaction commit or roll back atomically per DBMS rules.
- Concurrent transactions are coordinated per isolation level and business rules.

These rely on **ACID, constraints, concurrency control, and error handling**. Saying "the DBMS supports ACID" is not enough if the application splits a single business invariant across uncoordinated transactions.

### 7.2. In OLAP

Reports must accurately answer different questions:

- **Metrics:** is "revenue" calculated before or after refunds, taxes, and shipping?
- **Time:** is it grouped by order date, payment date, or revenue recognition date? In which time zone?
- **Scope:** are pending-payment, test, or fraudulent orders included?
- **Freshness:** up to what timestamp does the report reflect loaded data?
- **History:** when a product changes category, is last year's revenue attributed to the old category or the current one?

An OLAP warehouse can still support transactions, durability, and constraints depending on the platform. **Reporting accuracy** further depends on pipelines, transformation logic, metric definitions, reconciliations, and history management.

### 7.3. Data Reconciliation

A practical reconciliation compares **total revenue under the exact same statuses, time window, and recognition rules** between the source system and the analytical warehouse.

When discrepancies appear, check:

- Incomplete loads or duplicate records.
- Refunds or cancellations altering totals.
- Time-zone differences or day boundary cut-offs.
- Wrong grain causing row multiplication on `JOIN`.
- Rounding and numeric precision differences.
- Differing order exclusion rules.

Never compare two numbers computed with **different definitions** and conclude one system is wrong.

## 8. Query Burden and Resource Isolation

Suppose the checkout page needs to read 1 inventory row quickly. Meanwhile, a report scans years of transactions with heavy joins and large aggregations.

If both run on the same unmanaged system, the analytical report can contend for:

- **CPU** for sorting and aggregating.
- **Memory** for hash joins, sorts, and buffer caches.
- **Disk I/O** for large scans.
- **Connections** and per-session resources.
- **Snapshot retention, locks, or transaction resources**, depending on the DBMS.

The result can be elevated checkout latency or timed-out transactions.

Mitigations include query tuning, resource limits, scheduling heavy reports off-peak, pre-aggregated summary tables, **read replicas**, or offloading to an OLAP warehouse. **Read replicas** reduce read load in some cases, yet still have replication lag and resource costs, and do not automatically serve as a dedicated analytical warehouse.

For example, a report needing only daily revenue can query a **daily summary table** maintained reliably instead of scanning all order rows on every dashboard load. In exchange, you must operate recomputation when refunds or historical edits occur.

## 9. Must You Use Two Different DBMSs?

**Not necessarily.** OLTP and OLAP describe *purposes and workload profiles*; they do not force two separate products or machines.

| Deployment Option | Fits When | Trade-offs to Weigh |
| --- | --- | --- |
| **Single DBMS for transactions and light reporting** | Small or medium data, few heavy analytical queries, team wants operational simplicity. | Reports can affect transactions; monitor and cap load. |
| **OLTP + read replica for reads** | Need to offload reads from primary and tolerate replication lag. | Replicas keep the transactional schema; not yet optimized for large-scale historical analytics. |
| **OLTP + OLAP data warehouse** | Complex reports, multiple sources, long history, heavy analytical load. | Must build pipelines, manage freshness, data quality, and operate a second system. |
| **Hybrid HTAP** (*Hybrid Transactional/Analytical Processing*) | Need concurrent transactions and low-latency analytics with a suitable product. | Must evaluate isolation, performance, transaction guarantees, and cost under real load. |
| **Lakehouse / analytics on data lake** | Large multi-format data alongside managed tables and pipelines. | Ingestion, governance, transactions, security, and operational costs have distinct trade-offs. |

A single PostgreSQL database can serve a new application and straightforward reports. Only when traffic, volume, and reporting complexity grow do you consider splitting workloads. **Do not adopt complex architecture solely because "OLAP belongs in another system."**

Conversely, marketing a product as "HTAP" does not guarantee analytical queries will never impact transactions. Measure under specific read/write ratios, data sizes, and latency targets.

## 10. How to Measure OLTP and OLAP Quality

### 10.1. Metrics to Track for OLTP

| Metric | Interpretation |
| --- | --- |
| **p50/p95/p99 latency** | Processing time percentiles, focusing especially on tail latency. |
| **Throughput** | Transactions/requests processed per second or minute under defined load. |
| **Error / timeout rate** | Proportion of operations failing to complete on time or failing business/infra checks. |
| **Lock waits / deadlocks / retries** | Contention level and concurrency coordination overhead. |
| **CPU, I/O, connections** | Signs of resource saturation, pool issues, or poorly tuned queries. |
| **Business correctness** | No negative stock, no duplicate payment records, no orphaned orders. |

Fast OLTP that oversells stock is still a **broken** system. Conversely, accurate data that responds too slowly also fails application requirements.

### 10.2. Metrics to Track for OLAP

| Metric | Interpretation |
| --- | --- |
| **Query duration** | Latency of representative reports and queries, accounting for cache and real data. |
| **Data freshness** | Gap between the latest reliably processed event timestamp and now. |
| **Completeness and accuracy** | Missing/duplicate record rate; reconciliation results against sources. |
| **Query/ingestion cost** | CPU, memory, bytes scanned, compute time, and platform resource costs. |
| **Load and recovery time** | Batch/stream runtime, backfills, recomputations, and incident recovery. |
| **Metric definition stability** | Whether teams calculate revenue, active customers, and cancel rates identically. |

**Illustrative target example:** an order API might target p95 latency in milliseconds, whereas a daily dashboard might accept data delayed by minutes or hours. These are **product and business requirements**, not fixed definitions of OLTP/OLAP.

## 11. Common Architectural Mistakes

### Mistake 1: Running Heavy Reports on the Transactional DB During Peak Hours

Resource-intensive reports increase order latency. Decisions should be data-driven: tune queries, add targeted indexes, set resource limits, or offload read load. Adding indexes alone will not solve large full-scan aggregations.

### Mistake 2: Treating a Read Replica as a Complete OLAP Warehouse

A replica mirrors operational structures and can lag behind the primary. It offloads reads without solving multi-source integration, historical tracking, dimensional modeling, or shared reporting definitions.

### Mistake 3: Making Real-Time Inventory Decisions from Analytical Warehouse Numbers

If pipelines have latency, a dashboard may still show items in stock after recent transactions sold them out. **Decisions requiring accuracy at transaction time** must rely on systems and mechanisms with appropriate guarantees, rather than delayed summary tables.

### Mistake 4: Copying Data into a Warehouse and Assuming It Is Automatically Right

Refunds, late-arriving data, mutated source rows, and redeliveries can skew figures. Define grain, transformation rules, deduplication, backfills, and reconciliations.

### Mistake 5: Confusing Current State with Historical State

Suppose a product moves from category "Phones" to "Accessories" after a year. If last year's revenue report always `JOIN`s to the **current category**, historical results shift even though past transactions did not change. Decide whether history should reflect **classification at sale time** or **current classification**.

### Mistake 6: Assuming Every SQL Engine Uses the Same Performance Strategy

OLTP relies heavily on selective lookup indexes; OLAP often relies on columnar scans, partition pruning, data clustering, or parallel execution. `INDEX`, `PARTITION`, `EXPLAIN`, and resource governance vary across DBMSs. Tune for your workload and engine.

## 12. Designing a Sales Platform for Both Usage Patterns

Suppose a product has an online ordering app and an analytics team tracking revenue. You can design around two flows:

**OLTP Flow:**

1. Backend authenticates the customer and validates cart and applicable prices.
2. Backend uses a DBMS transaction to update stock, create the order, and insert line items.
3. The DBMS enforces locks, constraints, and conditional updates as designed.
4. Application returns the purchase result, handling errors or safe retries.

**OLAP Flow:**

1. Pipeline ingests changes to orders, payments, cancellations/refunds, and catalogs.
2. Data is validated, deduplicated, enriched with date/product/region dimensions, and subjected to revenue recognition rules.
3. Warehouse stores fact rows at the agreed grain alongside reporting dimensions.
4. BI tools query totals, counts, and trends by region and time.
5. Operations monitors ingestion lag and reconciles metrics against OLTP.

In this architecture, a stock change just committed in OLTP **does not immediately** appear in OLAP. Dashboards should display their last-updated timestamp, especially for decisions sensitive to freshness.

### Questions to Answer Before Implementation

- How fast must transactional APIs respond, and how many concurrent users are expected?
- Which isolation level and constraints suffice to protect transactional rules?
- How far back do reports read, how many sources exist, and how frequently must data refresh?
- How are "successful order," "revenue," and "active customer" defined?
- Is there a need to restate historical figures, process late events, and run backfills?
- Is resource isolation needed to protect ongoing transactions?
- Does the team have capacity to run pipelines, monitor data quality, and recover from failures?

These questions are far more practical than simply slapping an "OLTP" or "OLAP" label onto an entire system.

## 13. Scenario-Based Self-Check

**Scenario A.** A customer pays for an order; two concurrent requests attempt to buy the last remaining unit of a product. What workload type is this, and what must be guaranteed?

**Hint:** Primarily **OLTP**. Requires transactions and proper concurrency control so at most one stock decrement succeeds alongside consistent order creation. Two separate requests cannot simply read "1 left" and both write 0.

**Scenario B.** A director asks for net revenue by region over 24 months, broken down by category and marketing campaign. What workload is this, and why?

**Hint:** Primarily **OLAP**, because it aggregates deep history, combines multiple sources, and slices by multiple dimensions. Clear definitions of net revenue and time window are required.

**Scenario C.** The dashboard shows 1,000 orders for the day, while the OLTP system shows 1,017. Can you immediately conclude the dashboard is wrong?

**Hint:** Not yet. Check ingestion timestamps, included order statuses, day boundaries and time zones, deduplication, cancellations, and report filters. Only draw conclusions after comparing under the exact same definitions and cut-off time.

**Scenario D.** A 5-person startup has little data and only needs a daily order-count report. Must they build a separate data warehouse?

**Hint:** **No.** Small reports can run on the same DBMS if they cause no significant impact and are monitored. Decide to split based on volume, complexity, multi-source needs, freshness, latency, budget, and operational capacity.

**Scenario E.** A report sums order totals after joining `orders` to `order_items`, and revenue doubles. Where could the bug be?

**Hint:** **Wrong grain and row duplication**: each order has multiple line items, repeating the order-level total. Compute from a fact at the right grain or aggregate before joining.

---

**Key Takeaway:** **OLTP** prioritizes executing **small, frequent, concurrent, and accurate transactions** to support live operations. **OLAP** prioritizes **reading and aggregating large, multi-dimensional historical datasets** for analysis. Both workloads can coexist on one DBMS, be isolated via replicas, or be split into a dedicated analytical warehouse. Architectural quality lies in meeting the **correctness, latency, freshness, performance, and cost** your product actually requires.
