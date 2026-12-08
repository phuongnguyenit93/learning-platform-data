# Hologres for Interactive Analytics on Alibaba Cloud

## 1. Objectives and Context

Within the **Data and Analytics Platforms** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, applications can run on ECS/ACK, store transactions in ApsaraDB RDS/PolarDB/OceanBase, retain raw data in OSS, and process massive batches in MaxCompute. When the business wants to slice revenue by hour, region, sales channel, and product category with sub-second interactivity, re-running multi-minute batch SQL jobs on an offline data warehouse is often unsuitable.

**Hologres** is Alibaba Cloud's **real-time data warehouse / interactive analytics** service, largely compatible with the **PostgreSQL** wire protocol and SQL dialect, designed to ingest continuously updating data, serve low-latency analytical SQL, and handle high query concurrency. It integrates with **Realtime Compute for Apache Flink, MaxCompute, DataWorks, OSS/DLF, and BI tools**. However, PostgreSQL compatibility does not mean every PostgreSQL extension or transaction rollback behavior matches standard OLTP PostgreSQL.

This lesson on **"Hologres for Interactive Analytics"** targets the following competencies:

1. Understand interactive analytics, continuously arriving data, and dashboard SLOs.
2. Position Hologres among transactional sources, Flink streaming, MaxCompute batch, data lakes, and BI.
3. Choose **column-oriented, row-oriented, or hybrid** storage based on query patterns and cost.
4. Design fact/dimension tables with primary keys, **distribution keys, clustering keys, event-time/segment keys, bitmap indexes**, and partitions.
5. Write PostgreSQL-compatible SQL for filtering, grouping, joining, top-N, and point lookups.
6. Analyze **targeted shards**, data skew, distributed shuffles, and execution plans.
7. Distinguish Flink CDC, batch ingestion, MaxCompute foreign tables, and late/duplicate data behavior.
8. Connect via **JDBC/psql/Quick BI** from applications and BI tools over a VPC.
9. Recognize a critical distinction: **Hologres does not roll back committed DML writes the way standard OLTP PostgreSQL does**.
10. Tune queries with EXPLAIN, Fixed Plans, materialized views, and dynamic tables where supported.
11. Estimate CUs, storage, ingestion loads, concurrency, security, and recoverability.
12. Build a sandbox lab, p95/p99 measurement plan, troubleshooting guide, and production checklist.

**Version Scope:** As of **November 29, 2026**, official docs cover Hologres **V2.1+, V3.0+, and V3.1+**. DDL examples using **`WITH (property = 'value')`** are supported starting in **V2.1**; older instances must use **`CALL set_table_property`** inside the table-creation transaction. SQL snippets, endpoints, CU counts, latencies, and costs are **sandbox** examples; verify exact version, SKU, and Region before deployment.

## 2. What Is Interactive Analytics?

**Interactive analytics** enables users to switch filters, sort, drill down, or slice data and receive responses fast enough for continuous exploration—not merely generating a nightly batch report.

E-commerce dashboard example:
- Compare today against yesterday.
- Filter by merchant, province/city, product category, and order status.
- Drill down from hourly revenue to individual SKUs.
- Update charts interactively within tight response windows.
- Support many concurrent users opening reports or dashboard APIs.

### 2.1. Three Distinct Latencies

A "real-time" dashboard must consider at least three latency dimensions:

| Latency | Question | What to Observe |
|---|---|---|
| **Data freshness / ingest lag** | How long until a new event appears in Hologres? | Source offsets, Flink watermarks/checkpoints, sink visibility |
| **Query latency** | Once SQL runs, how fast does the server respond? | Query execution p50/p95/p99 |
| **End-to-end dashboard latency** | How long from changing a filter to chart rendering? | BI query queues, transfer, rendering, and network |

SQL can finish in 100 ms while underlying data is 20 minutes stale; that system **fails freshness**. Conversely, sub-second streaming updates paired with a 10-second dashboard render still deliver poor interactivity.

### 2.2. An Illustrative SLO Set

For a business dashboard (not an Alibaba Cloud SLA):

| Component | Hypothetical Design Target |
|---|---|
| 95% of events visible after occurrence | Under 15 seconds |
| Drill-down API query p95 | Under 500 ms |
| Dashboard filter-to-render p95 | Under 2 seconds |
| SQL error rate | Under 0.2% |
| Peak concurrency | 200 BI/API sessions |
| Correctness | Zero double-counted revenue, consistent metric definitions |

**Do not assume Hologres hits every target automatically.** Measure with your real datasets, join patterns, concurrency, CUs, network, and BI clients.

## 3. Where Does Hologres Sit in the Data Architecture?

~~~mermaid
flowchart TD
    subgraph SOURCES["Data Sources"]
      RDS["RDS / PolarDB: transactions"]
      APP["ECS / ACK apps: events"]
      OSS["OSS: raw data and files"]
    end
    RDS --> CDC["CDC / stream ingestion"]
    APP --> BUS["Message/Event stream"]
    CDC --> FLINK["Realtime Compute for Apache Flink"]
    BUS --> FLINK
    OSS --> BATCH["DataWorks / MaxCompute batch"]
    FLINK --> HOLO["Hologres internal tables"]
    BATCH --> HOLO
    BATCH -. "Foreign table / federated query" .-> HOLO
    HOLO --> BI["Quick BI / Grafana / Tableau"]
    HOLO --> API["Interactive API via JDBC"]
    API --> WEB["Dashboard / app"]
~~~

In this design:
- **Transactional sources** guarantee operational business correctness.
- **CDC / Flink** filter, standardize, and update analytical tables.
- **MaxCompute** handles massive datasets, history, batch ETL, and feature pipelines.
- **Hologres** hosts internal tables for interactive querying and can federate MaxCompute/OSS data when features support it.
- **BI/APIs** run controlled `SELECT` queries scoped by access permissions.

### 3.1. Do Not Turn Hologres into a Default Payment Database

Hologres excels at point lookups and updates, yet **it does not replace OLTP PostgreSQL with full multi-statement rollback transactions**. If money transfers require atomic multi-statement `INSERT`/`UPDATE`/`DELETE` with rollback on errors, use an appropriate OLTP database and sync analytical copies/models to Hologres.

### 3.2. Stream Models vs. Serving Models

Source tables do not always map 1:1 to Hologres tables:
- OLTP `orders` and `payments` may feed fact events.
- Flink standardizes, enriches, and aggregates by windows.
- Hologres holds detailed raw facts, dimension lookup tables, and aggregate marts.
- Quick BI reads only vetted, permissioned views and tables.

Separating **operational schemas** from **analytical serving schemas** lets application teams evolve OLTP databases without breaking every BI SQL query.

## 4. Comparing Hologres with Other Options

| Tool | Prominent Role | When Suitable | Do Not Confuse |
|---|---|---|---|
| **Hologres** | Interactive SQL analytics, real-time serving, hybrid row/column | Multi-dimensional BI, fresh data, high query concurrency | Does not provide OLTP PostgreSQL DML rollbacks |
| **MaxCompute** | Large-scale batch SQL processing and warehousing | Heavy ETL, massive history, batch scans | Do not route high-QPS dashboards straight to batch engines |
| **Flink** | Stateful streaming, CDC processing, window aggregations | Continuous stream computation and transforms | Not a default final SQL serving store |
| **OSS + DLF/data lake** | Raw/file storage, lake metadata governance | Cheap storage, open formats, historical datasets | Does not replace low-latency interactive serving |
| **RDS/PolarDB/OceanBase** | Business transactions and ACID consistency | CRUD/ACID transactional source of truth | Heavy OLAP joins/scans degrade OLTP |
| **Tair/Redis** | In-memory key-value cache | Hot keys/sessions/rate limiting | Not a replacement for complex analytical SQL aggregations |
| **OpenSearch/Elasticsearch** | Search/indexing/document exploration | Full-text and relevance search | Not an OLAP warehouse with equivalent SQL semantics |
| **Quick BI** | Visualization, filtering, dashboard sharing | Self-service analytics | BI does not automatically clean data or fix SQL |

**Rule of thumb:** A data platform spans multiple layers; avoid forcing one engine to handle every workload. Hologres shines at the **interactive SQL serving** layer where queries must be both fast and flexible.

## 5. Hologres Architecture Concepts to Understand

Hologres is a cloud-native service with **service-managed compute and storage separation**, employing distributed components for SQL execution and data persistence. Users interact through **instances, databases, schemas, tables, and SQL endpoints**.

~~~mermaid
flowchart TD
    BI["Quick BI / psql / JDBC"] --> FE["SQL frontend / planner - PostgreSQL protocol"]
    FE --> QE["Hologres distributed query engine"]
    QE --> S1["Shard/compute workers A"]
    QE --> S2["Shard/compute workers B"]
    QE --> S3["Shard/compute workers C"]
    S1 --> STORE["Managed storage row / column"]
    S2 --> STORE
    S3 --> STORE
    EXT["MaxCompute / lake external data"] -. "Foreign read per permissions/capability" .-> QE
~~~

This diagram is **conceptual**, not an exhaustive physical FE/QE/storage diagram. Do not infer that every instance has exactly three shards or three compute nodes.

### 5.1. Instance, Database, and Schema

- **Instance** binds compute resources, storage billing, networking, and admin permissions.
- **Database** holds schemas, tables, views, and SQL permissions.
- **Schema** organizes table groups such as raw, dimensions, and marts.
- **Internal table** stores data managed directly by Hologres.
- **Foreign table / external database** queries external sources without importing everything into internal storage.
- **HoloWeb** provides SQL development and query diagnostics per permissions.
- **Quick BI** connects to the warehouse to visualize metrics.

### 5.2. Interactive Does Not Mean Every Query Is O(1)

A query can scan billions of rows, join on uncollocated keys, or hit cold lake storage; Hologres cannot return in 20 ms unconditionally. Performance relies on **storage orientation, shard distribution, filter pruning, indexes, SQL plans, pre-aggregation, and sufficient CUs**.

## 6. Three Storage Models: Row, Column, Hybrid

Per Hologres documentation updated **March 26, 2026**, tables offer **row-oriented**, **column-oriented**, and **row-column hybrid** storage. The default is **column-oriented**.

| Property | Column | Row | Hybrid |
|---|---|---|---|
| `orientation` value | `'column'` | `'row'` | `'row,column'` |
| Best suited for | OLAP scans/aggregations/joins | High-QPS primary-key point lookups | Tables needing both point lookups and OLAP |
| Data layout | By column | By record | Dual representation |
| Advantage | Reads only needed columns, compresses well | Fast single-row lookup by PK | Balances both access patterns |
| Storage cost | Generally efficient | Key-value optimized | **Higher** due to dual storage |
| Write cost | Depends on indexes | Suits frequent PK updates | Writes/updates multiple structures |
| Change after creation? | Requires recreating/migrating table per docs | Same | Same |

### 6.1. Column-Oriented: Warehouse Fact Table

Example:
- 200 million order lines.
- Dashboard reads only **`region, category, amount_minor, created_at`**.
- Source table has 40 columns.

Columnar storage skips the other 36 columns, cutting I/O. Compression, indexes, and execution plans lower total cost across most OLAP workloads.

### 6.2. Row-Oriented: Dimension Lookup

Example:
- Looking up merchant details by `merchant_id`.
- 100,000 lookups/s in enrichment/serving (hypothetical scenario, not a benchmark).
- Fetching name, tier, segment, and timezone for one merchant.

Row storage with aligned primary/distribution/clustering keys routes straight to one shard and fetches the row cleanly. It is less efficient than column storage for full-table `GROUP BY` scans.

### 6.3. Hybrid: When Both Access Patterns Matter Equally

A `shipment` table might need:
- Ultra-fast single-row status lookup by `orderId`.
- Aggregating shipment delays by region and time window.

Hybrid keeps both row and column representations and routes queries appropriately, at the expense of **extra storage and write overhead**. Do not enable hybrid across the entire warehouse just to "have both."

### 6.4. Hologres V2.1+ DDL Example

~~~sql
-- Sandbox with public schema and CREATE permission.
CREATE TABLE public.dim_merchant (
    merchant_id BIGINT NOT NULL PRIMARY KEY,
    merchant_name TEXT NOT NULL,
    merchant_tier TEXT,
    region_code TEXT,
    updated_at TIMESTAMPTZ
) WITH (
    orientation = 'row',
    distribution_key = 'merchant_id'
);

CREATE TABLE public.fact_order_line (
    order_id BIGINT NOT NULL,
    line_no INT NOT NULL,
    merchant_id BIGINT NOT NULL,
    category_id INT,
    event_time TIMESTAMPTZ NOT NULL,
    amount_minor BIGINT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (order_id, line_no)
) WITH (
    orientation = 'column',
    distribution_key = 'order_id',
    clustering_key = 'merchant_id',
    event_time_column = 'event_time',
    bitmap_columns = 'status'
);
~~~

Verify property names on your **actual Hologres version**. Picking **`order_id`** as the distribution key keeps lines of an order on the same shard and aligns with the primary-key prefix per DDL; if queries predominantly group/join by `merchant_id`, choose a schema/distribution avoiding shuffles. Never assume one DDL fits all workloads.

### 6.5. Pre-V2.1 Compatibility

Hologres versions prior to V2.1 typically configure properties with **`CALL set_table_property`** inside the `CREATE TABLE` transaction:

~~~sql
BEGIN;
CREATE TABLE public.dim_simple (
    id BIGINT NOT NULL PRIMARY KEY,
    label TEXT
);
CALL set_table_property('public.dim_simple', 'orientation', 'row');
COMMIT;
~~~

**This is a DDL transaction**, not evidence that DML transactions in Hologres roll back. Never mix `INSERT`/`UPDATE`/`DELETE` with DDL in a transaction as in regular PostgreSQL.

## 7. Table Properties That Determine Query Speed

Hologres does not rely solely on "adding indexes." Several **table properties must be chosen at creation time** and changing them later often requires creating a new table and migrating data.

| Property | Role | Suitable Pattern |
|---|---|---|
| **`primary key`** | Row identity for updates/upserts and lookups | Event ID, order ID, merchant ID |
| **`distribution_key`** | Controls shard placement; identical keys share a shard | Local GROUP BY/JOIN and point lookups |
| **`clustering_key`** | Sorts data inside storage shards/files | Equality/range scans |
| **`event_time_column` / segment key** | Organizes data into time-ordered segments | Time-window filtering and time-correlated writes |
| **`bitmap_columns`** | Value index on low/medium-cardinality columns | Status, category, region filters |
| **`dictionary_encoding_columns`** | Dictionary-encodes/compresses columnar strings | Repeated TEXT values |
| **`orientation`** | Chooses row/column/hybrid | Matches query mix |
| **`partitioning`** | Skips irrelevant partitions | Time-based retention, large fact tables |
| **`TTL` / storage tier** | Retention and hot/cold lifecycle | Cost control and historical data |

### 7.1. Distribution Key

If two large tables frequently `JOIN` on **`merchant_id`**, sharing the same distribution key minimizes distributed shuffles by co-locating matching keys on the same shard **when table group, shard layout, and collocation conditions match**. A heavily skewed key—such as a VIP merchant driving 60% of orders—creates a **hot shard**.

~~~sql
-- Example analytical query; business predicate is merchant_id.
SELECT m.merchant_tier,
       COUNT(*) AS line_count,
       SUM(f.amount_minor) AS total_minor
FROM public.fact_order_line f
JOIN public.dim_merchant m
  ON f.merchant_id = m.merchant_id
WHERE f.event_time >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
GROUP BY m.merchant_tier;
~~~

If the fact table distributes by `order_id` while the dimension distributes by `merchant_id`, the `JOIN` may trigger data exchange. Frequent joins against the same dimension sometimes justify distributing the fact table by `merchant_id`, weighed against skew and primary-key rules. Evaluate the whole workload rather than optimizing a single property in isolation.

### 7.2. Clustering Key

Clustering keys accelerate filtering along matching predicates. On a fact table where most queries filter by `merchant_id`, clustering on it helps; if most queries filter by category or time, reconsider. In row stores, using the PK as the clustering key generally optimizes writes; choosing a clustering key different from PK can add index lookups.

### 7.3. Event-Time / Segment Key

When events arrive chronologically, setting **`event_time_column`** restricts file scans for date/hour queries. Excessive late/out-of-order events or keys uncorrelated with write time can increase write amplification. **Event time** from Flink and **ingest time** at the sink can differ; retain both if business freshness or late-event tracking matters.

### 7.4. Bitmap Indexes and Dictionary Encoding

Bitmaps suit low-to-medium-cardinality filters like status, category, or region. Building a bitmap index on a high-cardinality UUID column wastes storage and write overhead for little benefit. Dictionary encoding helps when `TEXT` columns repeat values heavily. Measure compression ratios, write throughput, and p95 latency directly.

### 7.5. Misconfigured Table Properties Are Hard to Alter In-Place

Properties like orientation, distribution, and clustering are tied to physical layout and **cannot be changed with a simple `ALTER`**. To change them in production:

1. Create a new table with the corrected properties.
2. Backfill from source, foreign, or internal table.
3. Dual-write or stream CDC if live updates continue.
4. Reconcile counts, aggregates, checksums, and query plans.
5. Cut over views/BI datasources after passing quality gates.
6. Retain a rollback path and retire the old table per retention policy.

## 8. Designing Facts and Dimensions for Dashboards

Consider these sources:
- **`orders`:** `order_id, merchant_id, placed_at, order_status`.
- **`order_items`:** `order_id, line_no, sku_id, quantity, price_minor`.
- **`merchants`:** `merchant_id, region, merchant_tier`.
- **`payments`:** `order_id, paid_at, amount_minor, status`.

Dashboard requirements:
- **Paid** revenue by day, merchant, and region.
- Completed order counts.
- Average order value.
- Top SKUs and return rates.

### 8.1. Grain Matters More Than Pretty SQL

**Grain** defines what **one row** in a fact table represents:
- One row per order.
- One row per order line.
- One row per payment event.
- One row per `merchant × hour` aggregate.

Joining `order_lines` directly with multiple `payments` and `refunds` multiplies rows and **inflates `SUM(amount)`**. Standardize grain and guard against double-counting before writing Hologres SQL.

### 8.2. Schema Pattern

~~~mermaid
flowchart LR
    MER["dim_merchant: 1 row / merchant"] -->|"merchant_id"| LINE["fact_order_line: 1 row / order line"]
    ORDER["fact_order: 1 row / order"] -->|"order_id"| LINE
    ORDER -->|"order_id"| PAY["fact_payment_event: 1 row / payment event"]
    LINE --> MART["mart_sales_hourly"]
    MER --> MART
~~~

If a payment involves multiple attempts, captures, or refunds, never pick an arbitrary payment event row as final revenue. Build a **canonical payment status** or pre-aggregate per business rules before serving dashboards.

### 8.3. Primary Keys and CDC Upserts

A fact table can carry the source primary key **`(order_id, line_no)`** to update status or prices via upsert. When multiple streams or retries update the same row, specify:
- Event ordering and latest version timestamp.
- Delete/tombstone semantics.
- Retry idempotency.
- Guarding against out-of-order events overwriting newer states.
- Which columns represent current state vs. audit history.

Upsert syntax alone does not solve out-of-order event ordering.

## 9. Writing Interactive Analytical SQL

Suppose `fact_order_line` stores `amount_minor` in minor currency units (never FLOAT for money). The queries below illustrate OLAP patterns in Hologres.

### 9.1. Daily Revenue by Category

~~~sql
SELECT date_trunc('day', event_time) AS order_day,
       category_id,
       SUM(amount_minor) AS revenue_minor,
       COUNT(*) AS line_items
FROM public.fact_order_line
WHERE status = 'PAID'
  AND event_time >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND event_time <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
GROUP BY 1, 2
ORDER BY 1, 2;
~~~

Verify that **`PAID` on an order line** genuinely equals recognized revenue—payments can be partially paid or refunded, so metrics must follow the approved grain and business model.

### 9.2. Top Merchants by Revenue

~~~sql
SELECT merchant_id,
       SUM(amount_minor) AS gross_revenue_minor
FROM public.fact_order_line
WHERE status = 'PAID'
  AND event_time >= now() - INTERVAL '7 days'
GROUP BY merchant_id
ORDER BY gross_revenue_minor DESC
LIMIT 20;
~~~

### 9.3. Hourly Drill-Down by Merchant

~~~sql
SELECT date_trunc('hour', event_time) AS hour_bucket,
       COUNT(DISTINCT order_id) AS orders_seen,
       SUM(amount_minor) AS revenue_minor
FROM public.fact_order_line
WHERE merchant_id = 90123
  AND status = 'PAID'
  AND event_time >= TIMESTAMPTZ '2026-11-20 00:00:00+00'
GROUP BY 1
ORDER BY 1;
~~~

`COUNT DISTINCT` and wide `GROUP BY` queries consume substantial memory/shuffles; never promise sub-100 ms responses across billions of rows. Use pre-aggregation or dynamic tables if dashboards fire this query thousands of times per second.

### 9.4. Avoid `SELECT *` for Dashboards

Dashboards rarely need all columns. Running `SELECT *` on wide tables inflates:
- Bytes read and transferred.
- Serialization CPU and network load.
- Columns pulled into BI memory.
- Risk of exposing unnecessary fields.

`SELECT` only the exact fields defined in the semantic model.

## 10. Query Locality and Data Skew

Distributed storage enables parallelism, yet a skewed distribution key creates trouble:
- One worker/shard runs at 100% while peers stay idle.
- Joins incur massive network shuffles.
- p99 climbs even while average instance CPU looks low.
- Small dimensions broadcast repeatedly suboptimally.
- Concurrent updates on the same key cause hot-shard contention.

### 10.1. Distribution Key Examples

| Distribution Key | Advantage | Risk |
|---|---|---|
| `order_id` | Evenly spread if IDs vary well | `JOIN` on `merchant_id` may shuffle |
| `merchant_id` | Local `GROUP`/`JOIN` per merchant | Hot VIP merchants |
| `region` | Region-local queries | Very low cardinality, skew |
| `tenant_id + order_id` | Suits tenant-scoped patterns | Key rules, collocation/optimizer need measurement |
| `event_time` | Helps some window patterns | Monotonic writes can cause hotspots if misused |

### 10.2. Visualizing Skew

Suppose 4 shards absorb **10%, 12%, 18%, and 60%** of writes. A simple skew measure:

\[
SkewRatio = \frac{\text{max shard load}}{\text{average shard load}}
=\frac{60}{(10+12+18+60)/4}=2.4
\]

Even with spare cluster capacity, one shard taking 60% of writes becomes the bottleneck. Never blindly scale up the instance without revisiting the distribution key and hot keys.

### 10.3. Optimizing Local Joins

When two large tables frequently join on **`merchant_id`**, minimizing cross-shard data exchange depends on:
1. Both tables' distribution keys.
2. Whether they share the same table group/shard topology and physical collocation.
3. Whether the join predicate includes that key.
4. Post-filter row/byte counts.
5. Inspecting the query plan for exchange/broadcast/shuffle nodes.

Identically named columns do not automatically guarantee physical collocation; verify via `EXPLAIN`.

## 11. Point Lookups and Online Serving

Hologres also serves high-QPS point queries via **row storage** and optimized execution plans. A small ID-mapping table:

~~~sql
CREATE TABLE public.dim_identity_map (
    external_id TEXT NOT NULL PRIMARY KEY,
    internal_user_id BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
) WITH (
    orientation = 'row',
    distribution_key = 'external_id'
);

SELECT internal_user_id
FROM public.dim_identity_map
WHERE external_id = 'user-sandbox-01';
~~~

The row-oriented table uses its PK to route directly to one shard and look up the row. When serving interactive APIs from Spring Boot/ACK:
- Right-size connection pools and reuse JDBC connections.
- Use parameterized SQL.
- Do not turn Hologres into a sensitive session/token store merely because point reads are fast.
- Measure p95 **including network and application layers**, not server-side SQL alone.
- Hologres data arrives from Flink/CDC with seconds of lag, without OLTP read-your-own-writes guarantees.

### 11.1. Prefer Read Models Over Arbitrary OLTP-Style Joins

A BI widget needing **`merchant_id, hour, revenue`** should read an aggregate table. Letting clients fire ad-hoc 20-way joins makes SLOs impossible to govern. Publish curated semantic marts/views and cap query concurrency so one team's dashboard cannot starve the instance.

## 12. Writing and Updating Data: Understanding UPSERT and Semantics

Hologres supports `INSERT` and **`INSERT ... ON CONFLICT`** by primary key, ideal for stream ingestion or serving lookups. Example:

~~~sql
INSERT INTO public.dim_identity_map (
    external_id, internal_user_id, updated_at
) VALUES (
    'user-sandbox-01', 90001, TIMESTAMPTZ '2026-11-29 00:00:00+00'
)
ON CONFLICT (external_id)
DO UPDATE SET
    internal_user_id = EXCLUDED.internal_user_id,
    updated_at = EXCLUDED.updated_at;
~~~

### 12.1. Three Conflict-Handling Modes

| Mode | Behavior | Risk |
|---|---|---|
| **`DO NOTHING`** | Retains old row on PK conflict | Newer updates may be ignored |
| **`DO UPDATE`** | Updates only selected fields | Late older events can overwrite newer states |
| **Replace all fields** per connector/policy | Replaces fields; missing fields may become NULL | Can wipe attributes omitted from partial events |

Never apply one conflict policy blindly across every dataset; append-only event facts and current-state dimensions need distinct rules.

### 12.2. When Data Arrives Out of Order

Example:
- At 12:01, event `status=DELIVERED`, `version=12` arrives.
- At 12:02, a replayed event `status=SHIPPED`, `version=11` arrives.
- Last-arrival-wins UPSERT causes the status to **regress**.

To prevent regression, carry **`source_version` / sequence number / event timestamp** and enforce conditional updates or Flink deduplication per supported semantics. Never equate *ingest timestamp* with *business event version*.

### 12.3. Hologres Is Not a PostgreSQL OLTP Transaction Engine

Per **Hologres JDBC documentation** (updated August 2026):
- Avoid mixing **DDL and write DML** in the same transaction.
- **Executed DML writes cannot be rolled back** as expected in OLTP PostgreSQL.
- Executed DML takes effect immediately and may become visible to other connections before `COMMIT`.
- JDBC samples recommend **`autoCommit=true`**.
- **`Connection.rollback()` or SQL `ROLLBACK` does not undo an already executed `INSERT`/`UPDATE`/`DELETE`.**

**Critical consequence:** Never implement business workflows requiring atomic multi-statement rollbacks on Hologres by copying Spring `@Transactional` patterns built for PostgreSQL RDS. Keep source transactions in an OLTP DB, and make analytical pipelines **idempotent, versioned, and reconcilable**.

### 12.4. Wrong Assumption vs. Proper Pattern

Wrong assumption:

~~~text
BEGIN;
INSERT fact A;
UPDATE balance B;
ROLLBACK;  -- DO NOT assume A/B are rolled back on Hologres
~~~

Instead:
1. Commit business transactions inside an OLTP database with proper ACID semantics.
2. Emit CDC/outbox events carrying a business transaction ID.
3. Flink transforms and sinks to Hologres keyed by PK/version.
4. Deduplicate, reconcile, and build BI serving tables.
5. If a sink receives bad writes, fix via compensation/backfill or verified rebuilds.

## 13. Connecting Real-Time Streams via Flink

Common pipeline:

~~~mermaid
flowchart LR
    SRC["RDS / PolarDB CDC"] --> FLINK["Flink stream / CDC transform"]
    EVENTS["Application events / message stream"] --> FLINK
    FLINK --> STATE["Checkpoint, dedup, enrich"]
    STATE --> SINK["Hologres sink connector"]
    SINK --> TABLE["Fact / dimension / aggregate tables"]
    TABLE --> BI["Quick BI / interactive API"]
~~~

Per Realtime Compute for Apache Flink docs updated September 2026, the Hologres connector supports **source, dimension, and sink** roles, batch/stream modes, CDC/binlog mechanisms, and partial updates. Exact capabilities depend on **Flink/VVR runtime, connector version, and Hologres version**.

### 13.1. CDC vs. Raw SQL Writes to a Warehouse

1. Take an initial source snapshot when needed.
2. Consume incremental changes via CDC/binlog.
3. Standardize data types, timezones, numeric scales, and schemas.
4. Attach business IDs, source transaction sequences, and versions.
5. Deduplicate, enforce change ordering, and handle late arrivals.
6. Write to Hologres via append or primary-key upsert as appropriate.
7. Monitor source lag, checkpoints, sink retries, and data freshness.

### 13.2. Picking the Right Sink Table Design

| Data Stream | Hologres Table | Write Strategy |
|---|---|---|
| Merchant master records | Row-oriented dimension with PK | UPSERT by `merchant_id` |
| Latest order state | Column/hybrid with PK | UPSERT preserving `source_version` |
| Order event history | Column append-only | Deduplicate by `event_id` |
| Hourly sales | Serving aggregate | Flink window/refresh process |
| Enrichment dimension | Row store | High-QPS point lookups |

~~~sql
-- PSEUDO FLINK SQL ILLUSTRATING TRANSFORM, NOT A RUNNABLE JOB.
-- Real jobs need CREATE TABLE source/sink with connector options,
-- credentials, types, PK, checkpoints, parallelism, and error handling.
INSERT INTO hologres_order_current
SELECT order_id, merchant_id, event_time,
       status, amount_minor, source_version
FROM normalized_order_changes;
~~~

### 13.3. Exactly-Once and Out-of-Order Are Not Solved Automatically

If source version 12 writes `DELIVERED` and later a replay of version 11 writes `SHIPPED`, last-arrival-wins UPSERT regresses state. Use **`source_version`/sequence**, Flink state dedup, or engine-supported conditional updates.

Even when a connector provides a delivery guarantee:
- Sources can emit duplicate business events.
- Flink restarts can trigger replays.
- Multi-table Hologres writes do not become one rollbackable OLTP transaction.
- Sink Ignore/Update/Replace modes have different semantics.

**Correctness must be verified via idempotency, business invariants, and reconciliation**, not by trusting an "exactly-once" checkbox.

### 13.4. Runtime Limits

2026 connector docs list constraints tied to VVR, timestamp types (especially `TIMESTAMPTZ` in some real-time flows), binlog consumption, and foreign tables. Before copying configs:
- Verify exact runtime, Hologres version, and connector version.
- Size parallelism to shards and throughput.
- Monitor source/sink lag and retries.
- Never hardcode AccessKeys in Flink SQL or logs.

## 14. Integrating MaxCompute for Historical Data

MaxCompute fits batch ETL and historical warehousing; Hologres internal tables suit interactive serving. Not all MaxCompute data needs importing into Hologres.

| Option | When to Use | Considerations |
|---|---|---|
| Import subset into internal table | Frequently queried by BI needing low latency | Extra storage and sync |
| Foreign table reading MaxCompute | Ad-hoc historical queries and infrequently accessed data | External scan overhead, network, and source permissions |
| External database V3.0+ | Federated queries / shared metadata | Version, DLF/MaxCompute permissions |
| Pre-aggregate before import | Repeated dashboard widgets | Refresh compute and schedule management |

### 14.1. Foreign Table to MaxCompute

~~~sql
-- Template: replace project/table with real sandbox resources and permissions.
CREATE FOREIGN TABLE public.ext_mc_orders (
    order_id BIGINT,
    merchant_id BIGINT,
    dt TEXT,
    amount_minor BIGINT
)
SERVER odps_server
OPTIONS (
    project_name 'sandbox_mc_project',
    table_name 'historical_orders'
);

SELECT merchant_id, SUM(amount_minor) AS total_minor
FROM public.ext_mc_orders
WHERE dt BETWEEN '20261101' AND '20261107'
GROUP BY merchant_id;
~~~

Per Hologres docs, foreign server **`odps_server`** is preconfigured for MaxCompute. Never assume this query succeeds without MaxCompute project privileges, valid type mappings, and proper networking.

### 14.2. Safe Import and Backfill

1. Generate a batch snapshot in MaxCompute/DataWorks.
2. Use a staging/versioned table in Hologres.
3. Import the required data subset.
4. Reconcile counts, totals, keys, and schemas.
5. Switch BI/views to the new table only after passing quality gates.
6. Retain a rollback path and retire the old table per retention policy.

Because Hologres lacks DML rollback, never drop an active serving table before verifying staging.

## 15. External Databases, DLF, and OSS Lakes

Starting in **Hologres V3.0**, external databases let you query MaxCompute/DLF sources via **`external_db.external_schema.external_table`** without copying data into internal Hologres storage.

~~~mermaid
flowchart LR
    Q["SQL / dashboard"] --> H["Hologres query engine"]
    H --> INT["Hot Hologres internal tables"]
    H --> EXT["External database metadata"]
    EXT --> MC["MaxCompute"]
    EXT --> DLF["Data Lake Formation"]
    DLF --> OSS["OSS lake files in supported formats"]
~~~

Key points:
- Data stays at the source; Hologres reads/stores metadata per feature support.
- Query cost/latency depends on the source and pushdown plans.
- Permissions live on the **source project/catalog** combined with the identity forwarded by Hologres.
- Permission to `SELECT` internal Hologres tables **does not automatically grant** reads across MaxCompute/OSS.
- For high-QPS repeated queries, importing a hot subset into an internal table is usually better.

## 16. DataWorks and Data Layers

One way to organize schemas/tables:

| Layer | Example Name | Purpose |
|---|---|---|
| ODS | `ods_order_changes` | Near-source records and metadata |
| DWD | `dwd_order_current` | Standardized current state |
| DWS | `dws_merchant_hourly` | `merchant × hour` aggregates |
| ADS | `ads_sales_dashboard` | Tables serving BI/APIs |

This is an **architectural convention**, not a rigid Hologres requirement. Every table needs an owner, grain, PK, source, retention, schema version, and quality checks.

### 16.1. Backfills Must Not Overwrite Newer Data

If a Flink sink has already written order version 12, a batch backfill replaying version 8 must not regress state. Enforce source version comparisons, proper upsert conflict rules, and staging rather than letting job execution time decide which record wins.

## 17. Quick BI and Interactive Dashboards

Hologres supports PostgreSQL/JDBC/ODBC connections across **Quick BI, Tableau, Superset, Grafana, Metabase**, and others depending on version. Quick BI's native Hologres connector depends on edition and networking.

### 17.1. Setup Workflow

1. Verify Hologres instance, Region, database, schema, and VPC endpoint/port.
2. Grant the BI identity `SELECT`-only access on vetted serving tables/views.
3. Add a Hologres or PostgreSQL datasource in Quick BI per supported edition.
4. Configure networking, authentication, and TLS for the environment.
5. Test connectivity and sample SQL.
6. Build semantic datasets with explicit metric definitions.
7. Build dashboards, filters, and drill-downs.
8. Load-test realistically and measure filter-to-render p95/p99.
9. Configure caching, refresh cadences, access control, and export limits.
10. Set alerts on data freshness and SQL failures.

### 17.2. Preventing Query Storms

A dashboard with 12 widgets opened simultaneously by 100 users triggers a burst of 1,200 queries. Aggressive auto-refresh hammers both BI and Hologres. Use pre-aggregations, caching, concurrency caps, reasonable refresh intervals, and read-only privileges.

### 17.3. Metrics Must Be Accurate Before Being Fast

Revenue could mean gross order value, paid amount, or net after refunds; differing definitions produce conflicting reports even when queries finish in 100 ms. Explicitly document **grain, timezone, currency, refunds, dedup, and late events**.

## 18. Connecting from Java/Spring Boot via JDBC

Hologres supports the PostgreSQL wire protocol and PostgreSQL JDBC driver. 2026 Alibaba Cloud docs recommend **JDBC 42.3.2+**, avoiding older versions with patched vulnerabilities.

### 18.1. URI

~~~text
jdbc:postgresql://<hologres-vpc-endpoint>:<port>/<database>?sslmode=verify-full
~~~

Obtain endpoint/port from **Console → Instance Details → Network Information**. `sslmode=verify-full` requires valid CA/certificates/hostnames; verify TLS mode support before production deployment. Never commit AccessKey Secrets in URLs or print them in logs.

### 18.2. Spring Boot DataSource

~~~yaml
# Illustrative configuration, containing no real credentials.
spring:
  datasource:
    url: "JDBC_URL_FROM_APPROVED_SECRET_SOURCE"
    driver-class-name: org.postgresql.Driver
    hikari:
      maximum-pool-size: 8
      minimum-idle: 1
      connection-timeout: 3000
      validation-timeout: 2000
~~~

In real deployments, inject **`SPRING_DATASOURCE_URL`**, username, and password via Kubernetes Secrets or Secrets Manager rather than public manifests. Size connection pools based on Pod count and Hologres connection/concurrency limits.

### 18.3. Prepared JDBC SQL

~~~java
// Java 15+; DataSource preconfigured. Read only authorized data.
String sql = """
    SELECT merchant_id, SUM(amount_minor) AS total_minor
    FROM public.fact_order_line
    WHERE merchant_id = ?
      AND event_time >= ?
    GROUP BY merchant_id
    """;
try (var conn = dataSource.getConnection();
     var ps = conn.prepareStatement(sql)) {
    ps.setLong(1, merchantId);
    ps.setObject(2, java.time.OffsetDateTime.now().minusDays(7));
    ps.setQueryTimeout(10);
    try (var rs = ps.executeQuery()) {
        while (rs.next()) {
            long total = rs.getLong("total_minor");
            // Map to DTO; do not log PII.
        }
    }
}
~~~

Use parameter binding to prevent SQL injection on values. If table or column names come from client selections, enforce an **allowlist** instead of raw string concatenation.

### 18.4. Do Not Use `@Transactional` as with RDS

Per Hologres JDBC docs, executed DML writes cannot roll back like OLTP PostgreSQL. Keep business transactions on RDS/OceanBase/an appropriate OLTP DB; Hologres receives CDC/synced data via idempotent upserts and reconciliation.

## 19. Query Tuning with EXPLAIN and EXPLAIN ANALYZE

Hologres supports PostgreSQL-like **`EXPLAIN`** and **`EXPLAIN ANALYZE`**. The first inspects the query plan; the second **executes the query**, consuming real CPU and I/O.

~~~sql
EXPLAIN
SELECT merchant_id, SUM(amount_minor) AS total_minor
FROM public.fact_order_line
WHERE event_time >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
GROUP BY merchant_id;

-- Sandbox/authorized data only, since ANALYZE executes the SELECT:
EXPLAIN ANALYZE
SELECT merchant_id, COUNT(*)
FROM public.fact_order_line
WHERE status = 'PAID'
GROUP BY merchant_id;
~~~

### 19.1. Spotting Issues in the Plan

| Observation | Common Cause | Action |
|---|---|---|
| High bytes full-scanned | Missing pruning/indexes/segment key | Fix query/filters and table properties |
| Large inter-shard shuffles | Uncollocated `JOIN`/`GROUP BY` | Align distribution keys, pre-aggregate |
| Single overloaded worker | Data skew / hot key | Inspect shard distribution |
| Memory-heavy aggregation | Very high cardinality | Rollup/mart or add CUs |
| Unused columns scanned | `SELECT *` | `SELECT` exact fields |
| Slow foreign scans | MaxCompute/OSS remote read overhead | Import hot data |
| p99 spikes at BI peak | Concurrency/queueing | Limit refreshes, isolate workloads |

### 19.2. Server Latency vs. Dashboard Latency

\[
T_{\text{dashboard}}\approx T_{\text{queue}}+T_{\text{query}}+
T_{\text{transfer}}+T_{\text{render}}
\]

SQL finishing in 200 ms yet returning millions of rows still stalls BI rendering. Hologres slow-query logs distinguish server-side SQL execution from client-side fetching. Measure both.

## 20. Fixed Plans and Optimizing PK Operations

**Fixed Plan** is Hologres's optimized execution path for point queries and eligible `INSERT`/`UPSERT`/`UPDATE` operations, bypassing general QE overhead. However, not every SQL query touching a PK qualifies for Fixed Plan.

### 20.1. Operations Typically Benefiting

- Single-row `SELECT` by PK/distribution key.
- `INSERT` or `ON CONFLICT` using supported expressions.
- `UPDATE` by PK.
- Certain conditional/partial updates depending on version.
- High-QPS dimension lookups.

### 20.2. SQL Constraints

2026 Fixed Plan docs show that `ON CONFLICT` syntax, `EXCLUDED` assignments, multi-row forms, and `WHERE` clauses determine whether a query uses Fixed Plan or falls back to the general Query Engine. **Never assume a statement used Fixed Plan merely because it succeeded.** Verify via **`FixedQE DML RPS`** vs. **`QE DML RPS`** metrics, query logs, and plans.

If source events arrive out of order, you still need `source_version`/idempotency; Fixed Plan is an execution optimization, not a data-correctness guarantee.

## 21. Materialized Views, Dynamic Tables, and Pre-Aggregation

When a dashboard repeatedly computes `SUM` over 500 million rows every few seconds, consider pre-aggregation:

| Technology | Update Mechanism | Trade-Offs |
|---|---|---|
| Flink aggregation | Stream/window writes to serving table | Manage checkpoints and late events |
| Hologres materialized view | Precomputes supported MV definitions | Restricts query forms and base-table mutations |
| Hologres Dynamic Table | Auto-refreshes per freshness policy | Refresh lag, compute/storage costs |

### 21.1. Materialized Views Have SQL Restrictions

Some Hologres real-time MVs support only a **single base table**, limited aggregates, and simple `GROUP BY`s, requiring append-only base tables and restricting `UPDATE`/`DELETE`. Check your version; never assume complex multi-table joins auto-maintain.

### 21.2. Dynamic Tables in V3.1+

October 2026 documentation introduces V3.1+ Dynamic Tables with **`freshness`**, **`auto_refresh_mode`**, compute resource choices, and incremental/full refresh limits. Verify support for the exact query on your instance before using this conceptual snippet:

~~~sql
-- Run only on sandbox Hologres V3.1+ if the query form is supported.
CREATE DYNAMIC TABLE public.ads_merchant_total
WITH (
    freshness = '5 minutes',
    auto_refresh_mode = 'auto',
    orientation = 'column'
) AS
SELECT merchant_id,
       SUM(amount_minor) AS total_minor
FROM public.fact_order_line
WHERE status = 'PAID'
GROUP BY merchant_id;
~~~

**5-minute freshness is a refresh target**, not a guarantee that every new event appears within 5 seconds. Dynamic Tables consume serverless or local compute depending on configuration.

### 21.3. Benefits and Limits of Pre-Aggregation

A fact table with 50 million rows/day aggregates down to ~**48,000 rows/day** across `2,000 merchants × 24 hours`. Dashboards scan vastly less data, yet you must account for refresh schedules, backfills, late events, and avoiding double-counts. Pre-aggregation **shifts compute cost from read time to write/refresh time**.

## 22. Concurrency, Resources, and Workload Isolation

An interactive analytics instance can face BI queries, Flink streaming writes, and MaxCompute backfills simultaneously.

### 22.1. Estimating Concurrent Queries

At 400 queries/s with 0.25 s average duration:

\[
Concurrency_{\text{avg}}\approx400\times0.25=100
\]

This represents steady-state average concurrency—not peak burst concurrency or an exact CU formula. Multi-join queries, long tail latencies, and traffic bursts build queues quickly.

### 22.2. Mitigating Contention

- Use semantic marts/views and dashboard caching.
- Cap refresh cadences and return bounded result sets.
- Configure statement timeouts and client concurrency limits.
- Tag JDBC connections with `application_name` to identify callers.
- Monitor Query Engine memory/CPU, queue wait, p95/p99, and Flink sink lag.
- Run backfills off-peak or isolate compute where SKU supports it.
- Grant BI users `SELECT`-only rights.

### 22.3. Compute Models to Verify

2026 billing docs list **general-purpose instances, read replicas, virtual warehouses/compute groups, reserved/elastic CUs, and serverless resources**. Not all SKUs or Regions support every model. Query isolation options can incur extra gateway, reserved, or elastic compute fees.

## 23. Hologres Security: RAM, SQL Permissions, and Networking

### 23.1. Multiple Permission Layers

| Layer | Purpose |
|---|---|
| **RAM** | Instance lifecycle, billing, cloud resource actions |
| **Hologres instance membership** | Developer and instance access identities |
| **SQL privileges** | `SELECT`/`INSERT`/`UPDATE`/`CREATE` on DBs/schemas/tables |
| **MaxCompute/DLF permissions** | Authorization on external data sources |
| **Quick BI** | Workspace/dataset/view/export controls |
| **VPC/whitelist/TLS** | Network boundaries and transport encryption |
| **Secrets/STS** | Credentials and rotation |

Having Hologres Console access does not automatically grant reads on every table; holding `SELECT` on an internal table does not grant reads on external MaxCompute data.

### 23.2. Read-Only BI Role

~~~sql
-- Apply only if bi_reader exists and principal holds GRANT authority.
GRANT USAGE ON SCHEMA public TO bi_reader;
GRANT SELECT ON public.dim_merchant TO bi_reader;
GRANT SELECT ON public.fact_order_line TO bi_reader;
~~~

Hologres offers simple permission models and expert PostgreSQL-like authorization models; role management differs accordingly. Never execute `GRANT` in production without review, and never share a superuser account across dashboards.

### 23.3. Managing AccessKeys and STS

2026 Hologres docs support cloud account/RAM user logins and RAM role/STS temporary credentials. Temporary credentials reduce risk, provided you verify JWT/STS expiration and JDBC/BI connector token refresh behavior. Never leak AccessKey secrets in SQL logs, Git, or public configs.

### 23.4. VPC and TLS

1. Retrieve endpoints/ports from the Hologres Console.
2. Connect via VPC endpoints for ECS/ACK apps inside the same network.
3. Verify DNS, SGs/routes, IP whitelists, and real egress source IPs.
4. Enable TLS with CA/hostname verification per product instructions.
5. Separate production and sandbox roles and credentials.
6. Never open `0.0.0.0/0` public access just to troubleshoot timeouts.

**Network and authorization are separate boundaries.** Opening a port does not grant `SELECT`, and granting superuser does not fix routing.

### 23.5. Sensitive Data and Multi-Tenancy

- Never expose raw PII across general BI datasets.
- Use safe views or row-level policies where supported.
- Enforce merchant/tenant authorization in APIs.
- Mask sensitive fields, restrict exports, and audit access.
- Never log passwords, signed URLs, or full payment payloads.
- Configure source permissions independently for foreign databases.

## 24. Data Freshness and Data Quality

Fast SQL returning stale or wrong numbers is still a failure.

### 24.1. Timestamps to Distinguish

| Column | Meaning |
|---|---|
| `event_time` | When the business action occurred |
| `source_version`/`commit_time` | Source write sequence and commit timestamp |
| `ingest_time` | When data arrived in Hologres |
| `aggregate_refreshed_at` | When serving marts were last refreshed |

\[
FreshnessLag=T_{\text{visible at serving}}-T_{\text{source commit}}
\]

Measure p50/p95/p99 and check skew across source partitions or tenants. A 5-second average lag can hide one merchant lagging 30 minutes behind.

### 24.2. Late Arrivals

An order event from 10:00 arriving at Flink at 10:12 lands after the 10:00 window closed. Design late updates, retractions, corrections, or incomplete indicators—never silently drop critical events.

### 24.3. Data Quality Gates

- Row counts and key uniqueness between source and sink.
- Revenue `SUM` reconciled by timezone, currency, and refunds.
- Null/invalid field detection and schema drift checks.
- CDC lag, duplicate events, and missing partitions.
- Source version monotonicity.
- Orphaned dimension keys after joins.
- Sampled window comparisons between aggregates and raw facts.
- Security/PII masking and export policy audits.

### 24.4. Transparency with End Users

Important dashboards should surface the latest refresh timestamp or a "data delayed" indicator grounded in real telemetry—never display numbers missing 20 minutes of events as if they were live totals.

## 25. Hologres Sizing and Cost

Hologres billing docs updated **July 23, 2026** detail **Compute Units (CUs)** and billable items including compute, storage, backup snapshots, and elastic resources by instance type. In that model, **1 CU equals 1 CPU core and 4 GB RAM**. Unit prices vary by **Region, billing method, storage class, SKU, and date**.

### 25.1. Cost Items to Budget

| Item | Cost Driver | Increases When |
|---|---|---|
| Reserved/instance compute | CU-hours or subscription | Always-on warehouses, larger instance sizes |
| Elastic compute | Elastic CU-hours per feature | Peak scaling or heavy jobs |
| Serverless compute | CU-hours for supported tasks | Dynamic Table refreshes/batches per policy |
| Standard storage | Stored data/metadata bytes | More rows, indexes, longer retention |
| Infrequent Access storage | Cold data | Retained history queried rarely |
| Backup snapshot storage | Snapshot size and retention | Frequent/long-lived backups |
| Read replicas/compute groups | Per SKU model | Workload isolation and HA/serving |
| Query clients, Flink, external sources | Related service fees | Flink slots, MaxCompute jobs, OSS, networking |

**Do not assume pausing a Hologres instance stops all charges.** Pay-as-you-go docs note compute charges may pause under defined conditions while storage continues billing.

### 25.2. Simple Compute Formula

Suppose an instance provisions **64 CUs** running **24 hours/day for 30 days**:

\[
ComputeHours=64\times24\times30=46,080\ \text{CU-hours}
\]

Estimated compute cost:

\[
Cost_{\text{compute}} =
ComputeHours\times Rate_{\text{region/SKU}}
\]

This **excludes** storage, backups, elastic/serverless CUs, gateways, discounts, and cross-service data transfer. Never quote a single fixed USD rate as universal across Regions.

### 25.3. Cutting Cost Without Breaking SLOs

1. Identify top CPU- and scan-intensive queries.
2. Align distribution, clustering, event-time, and bitmap properties to real patterns.
3. Eliminate `SELECT *`, query fan-out, and large result transfers.
4. Pre-aggregate or import hot subsets of heavily queried foreign data.
5. Offload cold archives to MaxCompute/OSS when savings outweigh slower scans.
6. Tune BI caching/refresh intervals to eliminate query storms.
7. Size CUs from observed p95/p99 rather than arbitrary rules of thumb.
8. Audit storage tiering, backup retention, and snapshot usage.
9. Monitor Flink retries and late-data backfills that multiply write compute.
10. Track cost per accurate dashboard query or per million successful analytical requests.

### 25.4. When Adding CUs Will Not Help Immediately

If a query scatters across shards due to a mismatched distribution key, adding CUs will not eliminate shuffle overhead. If freshness lags because Flink is backlogged, adding Hologres query CUs will not speed up ingestion. **Diagnose the real bottleneck before scaling.**

## 26. Monitoring, Alerting, and Operations Runbooks

### 26.1. Four Essential Dashboards

**Query serving:**
- QPS, active/queued queries, p50/p95/p99 SQL duration.
- Failed/timeout/canceled queries.
- Top SQL fingerprints and calling applications.
- Bytes scanned, shuffles, cache/index hit rates.
- BI filter-to-render latency.

**Ingestion:**
- Flink source offsets/lag, checkpoint failures, retries.
- Sink records/s, batch flush delays, rejected/invalid rows.
- Source event versions/ordering and duplicate rates.
- End-to-end freshness p95/p99.

**Compute/storage:**
- CPU, memory, worker/shard skew, I/O.
- CU and elastic resource consumption.
- Table/partition storage, TTLs, bitmap/index overhead.
- Cold/IA reads and snapshot storage.
- Billing anomalies.

**Security/correctness:**
- Unauthorized SQL access, privilege/role mutations.
- Cross-tenant query attempts and data exports.
- Data quality reconciliation failures.
- Schema drift and external source permission failures.
- Secret/token expiration and network changes.

### 26.2. SQL Diagnosis and Query Logs

2026 Hologres documentation covers **SQL Diagnosis**, **Query Insight**, and **`hologres.hg_query_log`**, whose thresholds and retention **vary by version and config**. Never conclude "there are no slow queries" simply because a log view is empty—queries may fall below logging thresholds or your user may lack log read permissions.

Use SQL Diagnosis/HoloWeb to:
- Spot resource-heavy queries.
- Compare performance before and after releases.
- Inspect failed statements, planning, and execution.
- Separate server execution from client fetching.
- Track SQL fingerprints without storing raw PII literals.

### 26.3. Illustrative Alert Thresholds

| Alert | Hypothetical Condition | Action |
|---|---|---|
| Dashboard p95 spike | Above 2 s for 10 min | Check queues, SQL plans, CUs |
| Freshness SLA breach | p95 ingest lag over 30 s | Check Flink source/checkpoints/sink |
| Flink sink errors | Sharp error spike | Check auth, schemas, upsert policy |
| BI query storm | Concurrency above baseline limit | Throttle, cache, trim widgets |
| Data quality mismatch | Revenue totals deviate beyond threshold | Halt publication, reconcile |
| Abnormal storage growth | High daily GB growth | Inspect indexes, TTL, snapshots, backfills |
| External read failure | MaxCompute/DLF denied/timeout | Check IAM/roles, source health, Region |

Thresholds are **examples**. A payments dashboard carries stricter SLOs than an internal marketing dashboard.

## 27. Backup, Recovery, and Availability

Hologres is a managed service, yet built-in replicas and managed storage do not protect against application logic bugs or accidental deletions.

### 27.1. Distinguishing Objectives

- **Availability:** can the query engine accept requests?
- **Durability:** are committed writes retained per product guarantees?
- **Backup:** do historical copies exist to restore accidental deletes?
- **DR:** is there a recovery path if an AZ or Region fails?
- **Rebuild:** can derived tables be reconstructed from raw sources/CDC?
- **Data correctness:** do rebuilt aggregates reconcile accurately with the source?

### 27.2. Warehouse Recovery Strategy

1. OLTP sources keep transaction history/backups per policy.
2. Streams maintain retention, checkpoints, and replayability.
3. MaxCompute/OSS keep historical raw data for backfills.
4. Hologres managed snapshots/backups are verified for your SKU and retention.
5. Validation scripts verify row counts, totals, and source versions.
6. Stage restores/rebuilds into new datasets before cutting over dashboards.
7. Maintain runbooks covering VPC, Region, RAM permissions, and BI datasources.

**Replication does not replace backups, and backups do not replace reproducible rebuilds from authoritative sources.**

### 27.3. RPO/RTO vs. Freshness

| Metric | Question |
|---|---|
| RPO | Maximum acceptable data loss on recovery? |
| RTO | Maximum downtime before dashboards/APIs recover? |
| Freshness SLO | Normal source-to-serving delay when healthy? |
| Recovery correctness | Do restored datasets satisfy business invariants? |

A fast instance restore holding only yesterday's snapshot still breaks freshness immediately after recovery unless CDC replay and backfills catch up.

### 27.4. Never Practice Deletion Drills in Production

Restore drills should:
- Target a sandbox or non-sensitive snapshot.
- Restore into a separate test instance/database/schema.
- Measure real elapsed time and cost.
- Verify networking, BI connectivity, and SQL permissions.
- Reconcile aggregates and source versions.
- Clean up test resources cleanly afterward.

## 28. Layer-by-Layer Troubleshooting

| Symptom | Common Cause | How to Check |
|---|---|---|
| JDBC connection timeout | VPC/DNS/SG/whitelist/port | Verify endpoint, test TCP/TLS |
| Authentication failed | Wrong or expired AccessKey/STS/role | Credential lifecycle, instance membership |
| Permission denied | Missing DB/schema/table `GRANT` | SQL privileges and source RAM roles |
| `CREATE TABLE` property error | Older version or invalid property syntax | Hologres engine version, DDL docs |
| BI query very slow | `SELECT *`, shuffles, fan-out, query storms | `EXPLAIN`, SQL diagnosis, BI concurrency |
| Point lookups slow | Column store or wrong PK/distribution key | Orientation, row store, Fixed Plan |
| Flink sink not writing | Connector/version/schema/credentials | Sink logs, retries, error codes |
| New data missing | CDC lag, checkpoints, or refresh lag | Source offsets, sink visibility, mart refresh |
| Dashboard sum doubled | Joining facts at different grains or duplicate CDC | Business keys, dedup, source checks |
| Order status regressed | Out-of-order events | Version-aware upserts |
| SQL `ROLLBACK` did not undo writes | Hologres DML semantics | Reconcile/rebuild; avoid OLTP transaction patterns |
| Foreign table denied | Missing MaxCompute/DLF source permissions | Source grants, role mappings |
| Hologres storage growing fast | Hybrid duplicates, indexes, TTL, snapshots | Table storage and lifecycle |
| Adding CUs doesn't lower p99 | Hot shard, query shape, network, BI render | Plans, skew, load testing |
| Dynamic Table stale | Refresh job errors, compute, unsupported SQL | Refresh status, resources/limits |
| MaxCompute external query slow | Remote scan, missing pushdown/pruning | Query plan, import hot subsets |
| High bill with low query rate | Instance CU-hours and persistent storage | Billing breakdown, pause/scale rules |

### 28.1. Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Dashboard wrong or slow"] --> B{"Wrong or stale numbers?"}
    B -->|Yes| C["CDC lag, dedup, schema, semantic definitions"]
    B -->|No| D{"SQL server slow?"}
    D -->|Yes| E["EXPLAIN, skew, storage layout, concurrency"]
    D -->|No| F["BI render, network, client fetching"]
    C --> G["Source reconcile and fix pipeline"]
    E --> H["Tune query/table or scale right resource"]
    F --> I["Cut transfer, add cache, tune widget cadence"]
    G --> J["Re-measure accuracy, freshness, and SLOs"]
    H --> J
    I --> J
~~~

Never change multiple variables simultaneously. Increasing CUs, changing distribution keys, altering Flink sinks, and disabling caches all at once makes it impossible to tell which change actually fixed the problem.

## 29. Lab A: Creating Tables, Loading Data, and Comparing SQL

**Environment:** an authorized **sandbox** Hologres instance in a matching Region/VPC. If no instance is available, complete the SQL design and explanations while clearly noting no live benchmarks were run.

### 29.1. Setup

1. Verify engine version (V2.1+ for `WITH` syntax).
2. Create an authorized database/schema/test role.
3. Verify VPC endpoint, SSL/TLS, and HoloWeb or `psql` access.
4. Cap CUs, test duration, and budget.
5. Create `dim_merchant` (row) and `fact_order_line` (column) from earlier examples.
6. Generate synthetic data with zero PII or real orders.
7. Never use production SQL identities or database root accounts.

### 29.2. Sample Data

~~~sql
-- Sandbox only; insert into pre-created tables.
INSERT INTO public.dim_merchant
    (merchant_id, merchant_name, merchant_tier, region_code, updated_at)
VALUES
    (90123, 'Sandbox Shop A', 'GOLD', 'HCM', now()),
    (90124, 'Sandbox Shop B', 'STANDARD', 'HN', now());

INSERT INTO public.fact_order_line
    (order_id, line_no, merchant_id, category_id, event_time,
     amount_minor, status)
VALUES
    (700001, 1, 90123, 10, TIMESTAMPTZ '2026-11-28 08:00:00+07',
     150000, 'PAID'),
    (700001, 2, 90123, 11, TIMESTAMPTZ '2026-11-28 08:00:00+07',
     85000, 'PAID'),
    (700002, 1, 90124, 10, TIMESTAMPTZ '2026-11-28 09:00:00+07',
     99000, 'PAID');
~~~

### 29.3. Queries to Execute

- `SELECT` by PK `merchant_id` on the row table.
- `GROUP BY merchant_id, status` on the column fact table.
- `JOIN` fact and dimension on `merchant_id`.
- Run `EXPLAIN` on each query.
- Compare plans with vs. without a time predicate.
- Evaluate whether distributing the fact table by `order_id` forces a shuffle when joining on `merchant_id`.
- Propose a second table design (without altering the live table in-place).
- Record time-to-first-row and end-to-end p95 on a budget-approved test dataset.

### 29.4. Report Table

| Test | Orientation | Filter/JOIN | Scan/Shuffle | Measured p95 | Notes |
|---|---|---|---|---|---|
| Merchant lookup | row | PK | ... | ... | ... |
| Revenue group | column | time/status | ... | ... | ... |
| Merchant join | column + row | `merchant_id` | ... | ... | ... |

**Never fabricate measurements.** A three-row dataset validates syntax and logic only—never performance.

## 30. Lab B: Pipeline and Data Freshness

### 30.1. Objective

Simulate an order-change stream into Hologres current-state/analytics tables and measure:
- Source-to-sink lag.
- Duplicate rate.
- Out-of-order handling.
- Dashboard/query latency.
- Recovery after a Flink restart.

### 30.2. Procedure

1. Generate synthetic source events in the sandbox.
2. Connect a supported Flink CDC or streaming source connector.
3. Configure the Hologres sink with PK and order version.
4. Insert event `status=CREATED`, `version=1`.
5. Update `status=PAID`, `version=2`.
6. Replay `version=1` after `version=2`.
7. Verify current state does not regress; if it does, fix the merge logic.
8. Pause and restart the Flink job to observe checkpoints/replays.
9. Measure p50/p95/p99 freshness using event timestamps.
10. Reconcile total Hologres revenue against the source truth.

### 30.3. Evaluation Questions

- Why doesn't a new write in RDS appear instantaneously in Hologres?
- What semantics does the connector guarantee on retries?
- Without a source version, can out-of-order events be deduplicated reliably?
- If a dashboard refreshes every 2 seconds while data lags by 30 seconds, does adding CUs help?
- How do you protect current state when an older batch backfill runs?

## 31. Lab C: MaxCompute Foreign Tables and Quick BI

**Prerequisites:** an authorized MaxCompute sandbox project/table and Hologres/Quick BI accounts; otherwise, produce the architectural diagrams and step-by-step designs without spinning up paid resources.

1. Create a non-sensitive historical table in MaxCompute.
2. Grant source permissions to the appropriate account/role.
3. Create a foreign table in Hologres.
4. Query history via SQL and measure remote query latency.
5. Import a small subset into an internal table to compare results and plans.
6. Build a serving aggregate table for the last 7 days.
7. Connect Quick BI to a read-only schema.
8. Build a dashboard with merchant, time window, and category filters.
9. Compare single-user vs. concurrent-user query behavior.
10. Verify metric accuracy, external table permissions, and BI export controls.
11. Estimate CU, storage, and refresh costs.
12. Clean up sandbox resources per permissions and budget.

## 32. Case Study: Real-Time Sales Dashboard

### 32.1. Hypothetical Context

An e-commerce platform on Alibaba Cloud:
- Spring Boot APIs on ACK, transactions in RDS.
- 5 million order events/day; 10,000 events/s peak.
- Historical orders in MaxCompute/OSS.
- 400 internal admins and merchant partners viewing dashboards by merchant/region.
- Target drill-down p95 under 800 ms; freshness p95 under 20 seconds.
- Must tolerate refunds, duplicate CDC events, and late arrivals.

These specs are **design inputs** to test, not measured benchmarks.

### 32.2. Recommended Architecture

~~~mermaid
flowchart TD
    APP["ACK / ECS Spring Boot"] --> RDS["RDS OLTP"]
    RDS --> CDC["Flink CDC"]
    CDC --> STREAM["Normalize + dedup + source version"]
    STREAM --> HOLO["Hologres current fact / dimension"]
    RDS --> BATCH["DataWorks / MaxCompute history"]
    BATCH -. "Foreign / batch import" .-> HOLO
    HOLO --> MART["Hour / merchant aggregates"]
    MART --> BI["Quick BI"]
    HOLO --> API["Read-only analytics API"]
    API --> PORTAL["Merchant portal"]
    BATCH --> OSS["OSS historical lake"]
~~~

### 32.3. Design Decisions

1. Payment transactions **commit in RDS**, never in Hologres.
2. Flink CDC preserves PK and `source_version` to handle replays safely.
3. Use column facts for revenue and row dimensions for merchant lookups.
4. Separate append-only event history from current-state upsert tables.
5. Pick distribution keys per actual queries while guarding against VIP merchant hot shards.
6. Materialize `merchant × hour` aggregates to minimize BI scans.
7. Keep raw history in MaxCompute/OSS and import only the hot subset.
8. Grant BI `SELECT` on views/marts without PII exposure.
9. Display data freshness and source-time watermarks on dashboards.
10. Load-test BI concurrency, peak Flink ingestion, and batch backfills simultaneously.

### 32.4. Handling Failures

- If Flink lags: inspect CDC source, checkpoints, backpressure, and sink—do not just add Hologres CUs.
- If revenue doubles: inspect fact grain, CDC replay, and payment/refund semantics.
- If dashboard p99 spikes: check query storms, scans/shuffles, distribution, and BI rendering.
- If a role fails: check SQL privileges, RAM/STS, and MaxCompute external source permissions independently.
- If a serving table is lost: restore/rebuild from raw/CDC and verify business totals prior to cutover.

## 33. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Hologres is fully managed OLTP PostgreSQL" | Protocol/SQL compatible within supported scope; DML rollback differs from OLTP |
| "Having SQL makes every query fast" | Speed requires proper storage layout, pruning, distribution, CUs, and plans |
| "Data enters the warehouse instantaneously" | CDC/Flink/checkpoints/sinks introduce lag |
| "Column stores win for all queries" | Row stores excel at PK lookups; hybrid trades storage/write overhead |
| "Hybrid is free because it has both row and column" | Increases storage and write overhead |
| "Matching distribution keys always guarantees local JOINs" | Depends on shard layout, table groups, and query plans |
| "UPSERT automatically prevents out-of-order regressions" | Requires `source_version` and conditional merge policies |
| "Flink exactly-once guarantees no double-counting" | Still requires end-to-end idempotency and business validation |
| "A foreign table copies data into Hologres" | Foreign tables read from MaxCompute/DLF using source permissions |
| "Quick BI is the source of truth" | BI only queries/visualizes; semantics live in the data model |
| "Dynamic Table freshness means per-event real-time" | Refresh policies carry lag and query eligibility limits |
| "Adding CUs fixes wrong revenue totals" | Correctness issues require reconciliation |
| "`@Transactional` rolls back Hologres `INSERT`s" | Not like OLTP PostgreSQL per JDBC docs |
| "RAM Console access allows reading any table" | Requires instance and SQL permissions |
| "Stopping compute stops storage fees" | Storage fees continue accruing |
| "Backups alone suffice without replay" | Derived warehouse data needs completeness and late-event verification |

## 34. Production Checklist and Official References

### 34.1. Deployment Checklist

- [ ] Clearly separated Hologres interactive serving from OLTP transactional sources.
- [ ] Defined explicit query latency, freshness, concurrency, and correctness targets.
- [ ] Verified instance version, SKU, Region, VPC endpoint, and CU allocation.
- [ ] Aligned Flink/CDC/MaxCompute pipelines with OSS historical storage.
- [ ] Approved table grain, primary keys, and partition strategies.
- [ ] Selected row/column/hybrid orientations based on query mix and cost.
- [ ] Reviewed distribution, clustering, event-time, bitmap, and dictionary properties.
- [ ] Verified hot queries with `EXPLAIN` and checked for skew/shuffles.
- [ ] Enforced `source_version`, idempotent upserts, and streaming reconciliation.
- [ ] Ensured no code assumes multi-statement DML rollback in Hologres.
- [ ] Separated append-only event history from current-state tables where needed.
- [ ] Tested aggregate/MV/Dynamic Table refresh semantics with late events.
- [ ] Configured accurate source permissions for MaxCompute foreign tables/external DBs.
- [ ] Restricted Quick BI users strictly to approved read-only views/datasets.
- [ ] Implemented VPC, whitelists, TLS, SQL roles, and STS credential rotation/auditing.
- [ ] Monitored query latency, ingest lag, BI render times, and SQL errors separately.
- [ ] Sized for concurrency/query storms, batch backfills, and workload isolation.
- [ ] Tested backups/rebuilds/replays and DQ checks against RPO/RTO.
- [ ] Audited compute CU, storage, IA, snapshot, elastic, and serverless billing.
- [ ] Built sandbox benchmarks rather than copying marketing numbers as SLAs.
- [ ] Assigned owners, runbooks, freshness indicators, and incident workflows.

### 34.2. Official Alibaba Cloud Documentation (2026 Reference)

1. [What is Hologres?](https://www.alibabacloud.com/help/en/hologres/product-overview/what-is-hologres) — purpose of interactive analytics and integrations.
2. [Set up data orientation](https://www.alibabacloud.com/help/en/hologres/user-guide/storage-models-of-tables) — row/column/hybrid, limits, and costs.
3. [CREATE TABLE](https://www.alibabacloud.com/help/en/hologres/developer-reference/create-tables) — syntax and properties in V2.1+.
4. [Table property best practices](https://www.alibabacloud.com/help/en/hologres/user-guide/guide-on-scenario-specific-table-creation-and-tuning) — distribution, clustering, pruning, and query patterns.
5. [Distribution key](https://www.alibabacloud.com/help/en/hologres/user-guide/distribution-key) — sharding, joins, and skew.
6. [Primary key](https://www.alibabacloud.com/help/en/hologres/user-guide/primary-key) — keys and table properties.
7. [INSERT ON CONFLICT](https://www.alibabacloud.com/help/en/hologres/developer-reference/insert-on-conflict) — upsert semantics.
8. [JDBC](https://www.alibabacloud.com/help/en/hologres/user-guide/use-jdbc-to-connect-to-hologres) — PostgreSQL driver and DML rollback caveats.
9. [Hologres SQL connector for Flink](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/hologres-connector/) — sink/source, CDC, and limitations.
10. [CREATE FOREIGN TABLE](https://www.alibabacloud.com/help/en/hologres/developer-reference/create-foreign-table) — MaxCompute foreign tables.
11. [External databases](https://www.alibabacloud.com/help/en/hologres/user-guide/accelerate-queries-on-maxcompute-data-by-using-external-databases) — V3.0+ MaxCompute/DLF.
12. [Accelerate MaxCompute queries](https://www.alibabacloud.com/help/en/hologres/user-guide/optimize-the-performance-of-querying-maxcompute-tables-in-hologres) — import vs. foreign tables.
13. [Quick BI](https://www.alibabacloud.com/help/en/hologres/user-guide/quick-bi) — edition-dependent BI connectivity.
14. [EXPLAIN ANALYZE](https://www.alibabacloud.com/help/en/hologres/developer-reference/explain-and-explain-analyze) — query plans.
15. [SQL diagnosis](https://www.alibabacloud.com/help/en/hologres/user-guide/sql-diagnosis) — slow/failed query diagnostics.
16. [Fixed Plan](https://www.alibabacloud.com/help/en/hologres/developer-reference/accelerate-the-execution-of-sql-statements-by-using-fixed-plans) — optimized point/write patterns.
17. [Materialized view](https://www.alibabacloud.com/help/en/hologres/developer-reference/materialized-view) — precomputation.
18. [Dynamic Table](https://www.alibabacloud.com/help/en/hologres/user-guide/create-dynamic-table) — V3.1+ freshness/refresh.
19. [Permission management](https://www.alibabacloud.com/help/en/hologres/security-and-compliance/permission-management-overview) — RAM and SQL permissions.
20. [Hologres billing](https://www.alibabacloud.com/help/en/hologres/product-overview/billing-overview) — CUs, compute/storage/snapshots.

**Version Note:** Do not conflate V2.1, V3.0, V3.1, and V4/V5 features. `CREATE TABLE ... WITH`, external databases, and Dynamic Tables each carry version-specific limits; verify your engine version and current docs before running SQL. URIs, project names, accounts, and SLOs here are illustrative examples, not live resources.

**Conclusion:** **Hologres** fits interactive analytics and SQL serving over frequently updated data when paired cleanly with **Flink for streaming**, **MaxCompute/OSS for historical storage**, and **Quick BI for reporting**. Real value comes from choosing **row/column/hybrid** storage, distribution/clustering keys, semantic models, query plans, data quality, and concurrency controls. Operators must especially remember that **Hologres lacks OLTP PostgreSQL DML rollbacks**, so operational transactions belong in an OLTP database while analytical pipelines enforce idempotency and reconciliation. Measuring **freshness, latency, correctness, availability, and cost** together makes Hologres a reliable analytical platform on Alibaba Cloud.
