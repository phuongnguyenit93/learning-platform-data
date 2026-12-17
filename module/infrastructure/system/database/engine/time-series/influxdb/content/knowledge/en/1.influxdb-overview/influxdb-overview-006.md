# Limitations of Using InfluxDB for Business Transactions and Complex Data Relationships

> **Lesson Scope – InfluxDB Overview:** InfluxDB is a database optimized for time-series data such as metrics, sensor readings, and timestamped events. This lesson defines when InfluxDB is a good fit, why it should not be used as a business transactional system of record, and how to combine InfluxDB with a relational database. Key differences across InfluxDB 1.x, 2.x, and InfluxDB 3 Core are explicitly highlighted.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the **measurement/table, tags, fields, and timestamp** model and distinguish time-based observations from business state requiring strict integrity.
2. Identify requirements for **ACID, primary/foreign key constraints, multi-record transactions, updates, and relational queries** where InfluxDB is not designed to replace a transactional RDBMS.
3. Avoid assuming that **SQL `JOIN` in InfluxDB 3** equates to the full feature set of PostgreSQL/MySQL; accurately identify capabilities of InfluxQL, Flux, and SQL by version.
4. Propose an architecture using **OLTP as the source of truth** and InfluxDB as the telemetry/time-series analytics store, including Telegraf collection, retention, alerting, and synchronization error control.

## 2. Which Problems Does InfluxDB Solve?

Consider a retail system with two categories of data:

- **Business state:** customer C07 places order O1001 containing two items, inventory decrements, and payment is reconciled. Steps must preserve business invariants; duplicate requests must never silently create two identical orders.
- **Observability:** the checkout service handles 150 requests/minute, p95 latency is 280 ms, server CPU is 72%, and payment errors spike at 10:05. These samples are appended continuously, queried by time range, grouped by host/service, and aggregated over windows.

InfluxDB is built primarily for the second category. With dense incoming streams, typical queries ask for "15-minute average temperature," "error rate per service over the past hour," or "hosts exceeding CPU thresholds." These questions naturally center on time filters and aggregations.

An InfluxDB point is commonly written in **line protocol**:

```text
# measurement,tag_key=tag_value field_key=field_value[,field_key=field_value] timestamp
device_metrics,site=hcm,device_id=s01 temperature_c=29.5,humidity_pct=67.0 1735689600000000000
```

| Component | Role | Example | Design Notes |
|---|---|---|---|
| Measurement (1.x/2.x), table (3 Core) | Groups points of the same kind | `device_metrics` | Not equivalent to a relational table with foreign keys. |
| Tags | String attributes for grouping/filtering | `site=hcm`, `device_id=s01` | Avoid dumping continuously changing values or transaction IDs into tags indiscriminately; evaluate cardinality by version and real load. |
| Fields | Measured values or accompanying data | `temperature_c=29.5` | Fields do not enforce `CHECK`, `UNIQUE`, or `FOREIGN KEY` constraints like an RDBMS. |
| Timestamp | Time of the sample | `1735689600000000000` (Unix nanoseconds) | Precision, time zones, clock skew, and late arrivals must be managed. |

**Series** in the 1.x/2.x model tie to measurement and tag set; excessive tag combinations can trigger cardinality issues in the TSM engine. InfluxDB 3 has a different architecture supporting higher tag cardinality, yet tag choices still affect data size, queries, and cost. In InfluxDB 3 Core, point identity rests on **table + tag set + time**; this identifies a time-series point and does **not** replace a business primary key on an order.

### Store-Selection Guiding Questions

- "Average CPU per host every 5 minutes?" → InfluxDB.
- "Which user owns this order, and does total price equal the sum of line items?" → Transactional RDBMS.
- "Successful orders per 5 minutes by region?" → Emit events/metrics from business logic, then query InfluxDB.
- "Transfer 200,000 VND from wallet A to wallet B, or transfer nothing at all?" → A transactional store enforcing business constraints; **never simulate money transfers with two telemetry writes**.

## 3. Why Is InfluxDB Unsuitable as a Transactional Source of Truth?

### 3.1. No Multi-Record Transactional Model for Business Invariants

A single order may simultaneously require:

- Creating `orders` and `order_items` rows.
- Deducting inventory only if sufficient stock remains.
- Preventing duplicate orders for the same idempotency key.
- Writing an outbox event in the **same transaction** as the state change.
- Rolling back the entire sequence if any step fails.

In a transactional RDBMS, the application uses transactions to guarantee atomicity and check results:

```sql
-- Illustrative PostgreSQL example, NOT executable on InfluxDB.
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-42' AND available >= 1;

-- Application MUST verify UPDATE affected exactly 1 row.
-- If 0, ROLLBACK and return out-of-stock.

INSERT INTO orders (order_id, customer_id, status)
VALUES ('O1001', 'C07', 'RESERVED');

INSERT INTO outbox (event_id, event_type, aggregate_id)
VALUES ('E1001', 'OrderReserved', 'O1001');

COMMIT;
```

Here, `orders.order_id` should have a `PRIMARY KEY`, `customer_id` can reference `customers` via a `FOREIGN KEY`, and `event_id` is unique. If `INSERT` fails on key collision, the transaction rolls back the inventory update too. These are essential business guarantees, not properties of a time-series point.

In InfluxDB, you can write an "order placed" or "9 remaining in stock" point, but there is no equivalent OLTP transaction mechanism to atomically check and commit *order + inventory + payment + outbox*. If writes happen separately, one may succeed while another fails, leaving inconsistent state. **An observation point only reflects state already confirmed by the source system.**

> Note: In distributed systems, even an RDBMS cannot magically create an atomic transaction spanning a database and an external payment gateway. State machines, idempotency, outbox/inbox patterns, and compensating workflows (sagas) are typically needed where appropriate.

### 3.2. "Writing Duplicate Points" Is Not Business UPDATE/UPSERT

A point sharing the same measurement (or table), tag set, and timestamp is treated as a duplicate identity. Handling varies by engine:

**InfluxDB 1.x/2.x (TSM):** duplicate writes merge field sets; when field names collide, the newer point's value overwrites the older one. Example:

```text
# Write 1
order_state,order_id=O1001 status="CREATED",amount=100i 1735689600000000000

# Write 2: same measurement + tag set + timestamp
order_state,order_id=O1001 status="PAID" 1735689600000000000

# Query result may contain:
# status="PAID", amount=100i
```

That is duplicate-point reconciliation, **not** a conditional transaction verifying "transition CREATED → PAID only after payment verification." Adding `order_id` as a tag also creates no foreign-key constraint.

**InfluxDB 3 Core:** while duplicates are still identified by table + tags + timestamp and fields are merged, **if the same field receives multiple values, last-write-wins is not guaranteed**; outcomes can depend on flush timing, compaction, and ingestion order. Therefore, never use "rewrite the same timestamp" to simulate order status updates.

When storing state-change history in InfluxDB for monitoring, write a new event with a distinct timestamp and an appropriate event identifier; **determining final business state** remains the source system's responsibility. Distinct clocks or timestamps alone do not guarantee business-level deduplication.

### 3.3. Foreign Keys, Uniqueness, and Many-to-Many Relationships Are Not Enforced Like an RDBMS

Application data typically involves relationships:

```mermaid
erDiagram
  CUSTOMERS ||--o{ ORDERS : places
  ORDERS ||--|{ ORDER_ITEMS : contains
  PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
  ORDERS ||--o{ PAYMENTS : has
```

In a relational database, you can enforce that every `order_item.order_id` exists in `orders`, every `product_id` references a valid product, and order keys are unique. InfluxDB does not provide this relational/transactional constraint set for point data like an OLTP RDBMS.

If you stuff customers, products, promotions, and orders into separate measurements and join them at query time, the application must solve on its own:

1. **Referential integrity:** orphan child records; deleted or changed product IDs.
2. **Cross-record invariants:** sum of line items must equal order total.
3. **Concurrency races:** two requests buying the last item simultaneously.
4. **Mutable state:** editing addresses, refunds, cancellations, and reconciling late events.
5. **Ad-hoc relational queries:** finding customers, product categories, and campaigns affecting orders across many predicates and tables.

InfluxDB is particularly ill-suited when datasets consist primarily of **frequently updated current state**, arbitrary business-key lookups, dense relational graphs, and rare time-range filtering.

### 3.4. Automatic Retention Can Conflict with Document Retention Requirements

Metrics systems often keep raw data for 7–30 days, then aggregate hourly or purge to save cost. Conversely, warehouse receipts, payment records, or ledgers may require multi-year retention under compliance and regulatory rules.

- **InfluxDB 1.x:** database-scoped retention policies.
- **InfluxDB 2.x OSS:** bucket-bound retention.
- **InfluxDB 3 Core:** database-bound retention aged by **point timestamp**; expired data is excluded from queries while physical cleanup may lag behind. InfluxDB 3 Enterprise adds table-level retention capabilities.

Thus, a transactional record shoved into an observability stream can vanish from queries once retention expires. Mandatory record keeping and transaction reconstruction belong in a system with proper data lifecycle, backups, access control, and auditing.

### 3.5. Telemetry Does Not Equal a Financial Audit Log

A `payment_attempts,status=failed count=1i ...` point is great for spotting payment failures. It does not replace a payment record containing:

- A unique `payment_id` and double-charge protection;
- Explicit amount, currency, exchange rate, and rounding rules;
- Provider confirmation state;
- Links to orders, refunds, and reconciliation;
- Immutable change history with strict write access and auditing.

InfluxDB can retain a **copy of events for analytics or alerting**, but the presence of a telemetry point never proves a transaction completed.

## 4. Distinguish InfluxDB Generations When Discussing JOINs

You cannot broadly claim "InfluxDB does not support JOINs" across all versions. Query capabilities have evolved substantially:

| Version / Product Family | Storage Model and Typical Language | Data Combination | Takeaway for Business Workloads |
|---|---|---|---|
| **InfluxDB 1.x OSS (TSM)** | Database + retention policy + measurement; primarily **InfluxQL** | InfluxQL **has no JOINs** across measurements. Some deployments enable Flux separately, but do not assume it by default. | Unsuitable for OLTP; joins usually happen in apps or another store. |
| **InfluxDB 2.x OSS (TSM)** | Organization + bucket + measurement; primarily **Flux** | Flux supports `join()`, `join.time()`, `pivot()`, `union()`; can be complex and costly across streams. Some InfluxQL APIs depend on compatibility settings. | Supports analytical joins/transforms, not OLTP constraints or order transactions. |
| **InfluxDB 3 Core (IOx/Parquet)** | Database + table, time/tag/field columns; **SQL** or **InfluxQL** | SQL supports `INNER`/`LEFT`/`RIGHT`/`FULL JOIN`, `UNION`, and analytical features; InfluxQL still has no JOINs. Flux is **not** a Core query language. | JOINs serve time-series reading/analytics, not turning it into an OLTP RDBMS. |

**Compatibility note:** "InfluxDB 3" spans Core, Enterprise, and cloud offerings with differing capabilities and management workflows. Before applying syntax or planning migrations, verify the exact product, version, and API running.

### 4.1. Query Suited to InfluxQL 1.x: Time-Window Aggregation

```sql
-- InfluxQL on InfluxDB 1.x; assumes measurement env has
-- tags site, device_id and field temperature_c.
SELECT MEAN("temperature_c")
FROM "env"
WHERE time >= now() - 1h AND "site" = 'hcm'
GROUP BY time(5m), "device_id" fill(none)
```

This plays to InfluxDB's strength: bounded time window, tag filter, and mean calculation. Trying to `JOIN customers` with `orders` and enforce foreign keys **cannot be done in InfluxQL 1.x** as in relational SQL.

### 4.2. Flux 2.x Query: Combining Fields at the Same Timestamp

```flux
// Flux on InfluxDB 2.x OSS; bucket sensors contains
// measurement env, tag device_id, fields temperature_c, humidity_pct.
from(bucket: "sensors")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "env")
    |> filter(fn: (r) =>
        r._field == "temperature_c" or r._field == "humidity_pct"
    )
    |> pivot(
        rowKey: ["_time", "device_id"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

In Flux, results arrive as multiple tables/streams with fields on separate rows; `pivot()` builds rows holding multiple fields per timestamp and device. To combine **two separate sources**, Flux offers `join.time()`/`join()`, requiring careful management of group keys, join keys, timestamp alignment, and output cardinality. Within the same measurement and aligned timestamps, `pivot()` is usually more direct than a join.

Even when joined, query outputs cannot enforce `FOREIGN KEY` constraints or roll back a failed multi-table write.

### 4.3. SQL JOIN in InfluxDB 3 Core: Real, but an Analytical Query JOIN

Suppose InfluxDB 3 Core has two tables `device_metrics` and `device_alerts`, each with tag `device_id` and timestamp `time`. Points sharing `device_id` and **exact matching `time`** can be joined:

```sql
-- SQL on InfluxDB 3 Core, NOT InfluxQL 1.x.
SELECT m.time, m.device_id, m.temperature_c, a.level
FROM device_metrics AS m
INNER JOIN device_alerts AS a
    ON m.device_id = a.device_id AND m.time = a.time
WHERE m.time >= now() - INTERVAL '24 hours'
ORDER BY m.time DESC
```

This JOIN syntax works in InfluxDB 3 Core. However, if an alert is stamped at 10:05:01 while the metric is at 10:05:00, **an exact `time` JOIN will not match**. Joining on `device_id` alone can multiply rows when each side holds thousands of points per device. In practice, define time-correlation rules (windows, buckets, bounded intervals, or upstream enrichment).

Specifically:

- **Query-time JOIN support does not imply `FOREIGN KEY` enforcement**; an alert could carry a `device_id` absent from the other table.
- **SQL queries in InfluxDB 3 Core are analytical time-series queries**, not a promise of full SQL DML, `BEGIN/COMMIT` transactions, row locks, or PostgreSQL update semantics.
- Relational correctness must be guaranteed by the source database or data processing layer.

## 5. Bad Examples and Correct Design Patterns

### Scenario A – Using InfluxDB as an `orders` Table

**Unsuitable design:** each order is a series tagged with `order_id`; updates append new `status` values; current status is queried by fetching the latest point.

Risks:

1. No business unique constraint preventing two logical orders with the same idempotency key.
2. No enforcement of valid state transitions (e.g., `CANCELLED` must not become `PAID` without compensation).
3. State can corrupt under late events, duplicate writes, or clock skew; InfluxDB 3 Core does not guarantee last-write-wins on duplicate-point overwrites.
4. No atomic locking across inventory and line items.
5. `order_id` as a per-transaction tag creates vast tag combinations, with engine-dependent cost impacts.

**Suitable design:** store `orders`, `order_items`, `inventory`, and `payments` in a transactional RDBMS. Once an order transitions validly, emit a committed event to generate telemetry for order throughput, latency, and error rates:

```text
# Metrics emitted after the source system confirms order processing.
checkout_requests,service=checkout,result=success duration_ms=241.0 1735689600000000000
checkout_requests,service=checkout,result=error duration_ms=802.0 1735689605000000000
```

These are **observations of processing behavior**. Do not use raw point counts from metrics as a revenue ledger unless the pipeline implements dedicated normalization, deduplication, and reconciliation.

### Scenario B – Analyzing "Slow Orders Alongside Rising CPU"

You can pull order processing latency (emitted as telemetry) and CPU metrics over the same interval, aggregating by minute. For this analysis, InfluxDB fits well. If you need "which customers bought which product category under which campaign" across many dimension tables, query an OLTP/warehouse or ship normalized data to the right analytics engine.

**Key takeaway:** treat InfluxDB 3 analytical JOINs as an enhancement for telemetry correlation, not a reason to migrate the entire customer–order–product model into InfluxDB.

### Scenario C – Computing Stock Levels from Sensor Points or Events

An `inventory_delta` stream (+5, −2, −1) looks like an update log. Yet if an event arrives twice or out of order, summing deltas yields wrong stock counts. While time series can retain change history, guaranteeing "never oversell stock" still requires concurrency control and idempotency in a transactional store. To report hourly inventory movement, **export committed changes** to a time-series analytics store.

## 6. Hybrid Architecture: OLTP as Source of Truth, InfluxDB as Observability Layer

```mermaid
flowchart LR
    A["App / API"] --> B["OLTP: orders, payments, inventory"]
    B --> C["Transactional outbox / CDC"]
    C --> D["Broker or processing worker"]
    D --> E["Normalize and deduplicate events"]
    E --> F["InfluxDB: time-series metrics / events"]
    G["OS, devices, apps"] --> H["Telegraf / collector"]
    H --> F
    F --> I["Dashboards / alerts / analytics"]
    B --> J["Transaction lookup / reconciliation / audit"]
```

**Business write flow:**

1. API validates authentication, authorization, input, and idempotency key.
2. OLTP transaction updates business state and writes to the outbox in a single commit.
3. Worker/CDC reads the outbox and emits normalized analytics data. Brokers or workers may deliver at-least-once; consumers handle idempotency appropriately.
4. InfluxDB ingests timestamped metrics/events. Dashboards and alerts query time points; canonical transaction lookups still hit OLTP.

Because cross-store propagation has lag, **do not expect InfluxDB dashboards to reflect newly committed transactions synchronously and instantaneously**. Measure `event_lag_seconds`, pending/retry/dead-letter counts, and support replay/backfill. For authoritative financial numbers, reconcile against the source of truth rather than treating a telemetry table as exact.

**Telemetry collection flow:** use Telegraf or an equivalent agent for OS metrics, Prometheus, MQTT/sensors, etc., store in InfluxDB, and visualize via dashboards and alert rules. Telegraf excels at gathering measurements, not enforcing business validation.

### 6.1. Version-Specific Telegraf Configuration Examples

**InfluxDB 2.x OSS – `influxdb_v2` output:**

```toml
# Example telegraf.conf: pick only the output matching your deployment target.
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "example-org"
  bucket = "observability"
```

**InfluxDB 3 Core – `influxdb_v3` output (Telegraf 1.38+):**

```toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "observability"
```

Provide tokens via environment variables or a secret store; the two snippets target **two distinct deployments**, so do not enable both outputs unless intentionally dual-writing. For older Telegraf releases, InfluxDB 3 Core supports v1/v2 compatibility APIs, though endpoints and config fields differ from native v3 output. Monitor sampling lag, write errors, and backlogs to catch dropped telemetry.

### 6.2. Retain Data by Requirement, Not Habit

Example retention decisions:

| Data Type | Canonical Storage | Reasonable Strategy |
|---|---|---|
| Per-10s CPU/RAM/network | InfluxDB | Keep raw 7–30 days depending on goals; optionally keep aggregates longer. |
| Machine temperatures, sensor points | InfluxDB or dedicated store meeting requirements | Define retention, data quality checks, late arrival rules, and timestamp precision. |
| Request rates, error rates, API latency | InfluxDB | Time-window dashboards and threshold/change alerts. |
| Orders, payments, inventory movements, ledgers | OLTP and compliant document/audit archive | Retention and backup per business and legal rules; emit secondary metrics/events to InfluxDB. |

**Alerting boundary:** "p95 latency exceeded 500 ms for 5 minutes" is an operational signal needing response. "Is this account allowed to withdraw funds?" or "Has this order been paid?" are **business decisions** requiring source-of-truth verification—never rely on alert state for them.

## 7. Operational Limits and Common Misconceptions

| Misconception | Reality to Apply |
|---|---|
| "InfluxDB has SQL, so it's just like PostgreSQL." | InfluxDB 3 Core SQL supports JOINs and aggregations, but lacks an equivalent OLTP constraint/transaction model. |
| "InfluxDB can never JOIN." | InfluxQL 1.x has no JOIN; Flux 2.x has join operations; 3 Core SQL supports JOIN. Always specify version/language. |
| "Rewriting the exact same timestamp is a safe UPDATE." | 1.x/2.x merge fields with newer values overriding collisions; 3 Core does not guarantee winner order on collision. Never rely on this for transaction updates. |
| "Having a `customer_id` tag means there's a foreign key." | Tags are merely data labels, not referential constraints to customer records. |
| "Make everything a tag for speed." | Cardinality, storage size, and query performance depend on the engine and query patterns; design and benchmark carefully. |
| "Retention preserves legal records." | Retention automatically purges old data by timestamp; unsuitable if records must stay until explicitly cleared by business rules. |
| "A point appearing on a dashboard means it's reconciled." | Pipelines have lag, retries, duplicates, and gaps; reconciliation against OLTP is still required. |

**Operational guidelines when using InfluxDB appropriately:**

- Enforce consistent schemas for measurements/tables, field names, units (`ms`, `°C`, `bytes`), and tags; use UTC and explicit precision.
- Filter by **bounded time ranges** to limit scanned data; measure query latency, memory usage, and dashboard responsiveness on real data.
- Evaluate cardinality and point volumes before putting `request_id`/`order_id` into tags. TSM 1.x/2.x is sensitive to high series cardinality; InfluxDB 3 behaves differently, yet high cardinality is still not free.
- Monitor write failures, retries, drops, clock skew, late events, and retention schedules; prepare backfill runbooks for incidents.
- For many-to-many relational data, frequently updated records, or arbitrary business-key lookups, pick a store matching your invariants and update frequency.

## 8. Decision-Making Practice

### Exercise 1 – Classify Data

Assign each dataset to **OLTP**, **InfluxDB**, or **both in different roles**:

| Data | Suggested Answer | Why? |
|---|---|---|
| Account balance after a transfer | **OLTP** | Needs atomic transactions, concurrency safety, and reconciliation. |
| Per-host average CPU every minute | **InfluxDB** | Time-series metric stream aggregated over windows. |
| Each failed checkout and its latency | **Both, if business tracking applies** | OLTP stores canonical transaction outcome if needed; InfluxDB holds events/metrics for analytics and alerts. |
| `order_items` rows referencing `products` | **OLTP** | Needs foreign keys, price-at-purchase, and consistency rules. |
| Sensor temperature every 10 seconds | **InfluxDB** | Continuous appends queried by time and device. |

### Exercise 2 – Distinguish JOIN Capabilities

Requirement: combine `device_metrics` and `device_alerts` by device and timestamp.

- With **InfluxQL on InfluxDB 1.x**, you cannot write a SQL `JOIN` across two measurements.
- With **Flux on InfluxDB 2.x**, `join.time()` works when schemas and group keys align; consider `pivot()` if only combining fields within one measurement.
- With **SQL on InfluxDB 3 Core**, use `JOIN ... ON ...` as in section 4.3; decide how to handle non-identical timestamps and result size.

**Check question:** Does succeeding with the JOIN above prove `device_id` references a valid device row? **No.** It combines query results, not write-time referential integrity.

### Exercise 3 – Design a Pipeline Resilient to Lost/Duplicate Events

An order commits at 10:00:00. The telemetry worker hits a network error, retries, and writes a duplicate event at 10:00:15. Propose steps:

1. **In OLTP:** idempotency key on requests; atomic transaction writing order and outbox.
2. **In the consumer:** use event ID to deduplicate when computing **exact counts** or revenue, maintaining processed state and safe retries; do not blindly rely on InfluxDB duplicate-point handling.
3. **In InfluxDB:** store metrics/events for trends with true event timestamps and optional ingest timestamps to track lag; avoid reusing the same timestamp to "overwrite state."
4. **In operations:** monitor backlog, alert on excessive lag, and periodically reconcile processed counts against committed orders.

## 9. Conclusion and Quick Selection Criteria

**Choose InfluxDB** when data centers on **time**, writes are heavy, and needs focus on tag filtering, windowed aggregation, monitoring, alerting, and trend analysis. **Choose a transactional RDBMS** when core requirements are **ACID, uniqueness, foreign keys, concurrent updates, data constraints, and rich business relationships**. In real architectures, both co-exist: **OLTP owns "what actually happened in business terms"; InfluxDB answers "how the system behaved over time."**

When reading examples online, always verify the InfluxDB product and query language: **InfluxQL 1.x ≠ Flux 2.x ≠ SQL 3 Core**. Notably, SQL JOINs in 3 Core are a valuable analytical feature that does not erase the boundary between a TSDB and a transactional RDBMS.

## Official References

- InfluxData, *InfluxDB 1.x – Flux vs InfluxQL* (JOIN section): https://docs.influxdata.com/influxdb/v1/flux/flux-vs-influxql/
- InfluxData, *InfluxDB 2.x – Join data with Flux*: https://docs.influxdata.com/influxdb/v2/query-data/flux/join/
- InfluxData, *InfluxDB 2.x – Handle duplicate points*: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/
- InfluxData, *InfluxDB 3 Core – Data model*: https://docs.influxdata.com/influxdb3/core/get-started/
- InfluxData, *InfluxDB 3 Core – SQL JOIN*: https://docs.influxdata.com/influxdb3/core/reference/sql/join/
- InfluxData, *InfluxDB 3 Core – Line protocol and duplicate points*: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
- InfluxData, *InfluxDB 3 Core – Data retention*: https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/
- InfluxData, *InfluxDB 3 Core – Configure Telegraf*: https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/
