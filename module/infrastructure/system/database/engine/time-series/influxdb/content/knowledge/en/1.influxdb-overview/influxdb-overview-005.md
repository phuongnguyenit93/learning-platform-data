# Comparing InfluxDB Scope Against Relational Databases, Analytics Warehouses, and Monitoring Systems

> **Chapter:** InfluxDB Overview  
> **Scope:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB — organizing, writing, and querying time series for metrics, sensors, and events; choosing the right tool alongside InfluxDB version, query language, collection strategy, retention, alerting, and operations.

## 1. Architectural Question: What Is This Data Used For?

InfluxDB is a time-series database (*TSDB*). Its typical unit of information is a measurement with a **timestamp**, **values**, and **context**: sensor temperature, API latency, server CPU load, network traffic, or device status. Common questions include: "In the past 15 minutes, what was the average temperature per factory?", "How did p95 latency change by service after deployment?", "Have any devices stopped sending data?".

Technology selection should stem from **query behavior and data integrity requirements**, not merely whether a table has a timestamp column:

- **Relational databases (OLTP)** such as PostgreSQL or MySQL: systems of record for business state, transactions, key constraints, and consistency.
- **Analytics warehouses (OLAP/data warehouse)** such as BigQuery, Snowflake, or ClickHouse: analyzing large datasets across multiple dimensions, sources, and long horizons; suited for BI and cross-team reporting.
- **Monitoring/observability stacks** such as Prometheus with Alertmanager, or integrated monitoring platforms: incident detection, service health interpretation, alert routing, and handling. Grafana primarily handles visualization/querying through data sources rather than acting as a metrics store itself.
- **InfluxDB**: continuously ingests timestamped points, filters by time/labels, and computes windowed aggregations; it can feed dashboards and alerts, though it does not automatically replace an entire monitoring stack.

**Principle:** a system may simultaneously need PostgreSQL for business truth, InfluxDB for telemetry history, a warehouse for BI, and Prometheus/Alertmanager for operational monitoring. Tools complement each other when boundaries are clearly defined.

## 2. Understanding the InfluxDB Data Model Before Comparing

A **line protocol** line illustrating sensor data:

```text
device_metrics,site=hn_plant,sensor_id=s07 temperature_c=29.7,humidity_pct=61.2 1735689600000000000
```

| Component | In Example | Role |
|---|---|---|
| Measurement (InfluxDB 1.x/2.x), or table (InfluxDB 3) | `device_metrics` | Groups measurements sharing structure/semantics |
| Tag | `site=hn_plant`, `sensor_id=s07` | Categorical dimension for filtering, grouping, and source identity |
| Field | `temperature_c=29.7`, `humidity_pct=61.2` | Measured values used in calculations |
| Timestamp | `1735689600000000000` | Event time, here Unix nanoseconds corresponding to 2025-01-01 00:00:00 UTC |

A point can carry multiple fields; fields per point differ from lines pushed through a pipeline. Omitting timestamps usually makes the server record ingest/write time, losing measurement-time accuracy for late data unless original timestamps are sent.

**Version note:** in InfluxDB 1.x/2.x using the TSM/TSI engine, tags are indexed for series queries while fields mainly hold values. Tags with nearly unique values per event (such as `request_id`) can raise cardinality and index/memory cost. InfluxDB 3 switches to a columnar architecture built on Arrow/Parquet with different indexing and performance characteristics; TSM tuning rules should not be applied blindly to 3.x. Similarly, InfluxDB 3 is not merely InfluxDB 2 with a new SQL syntax.

In a relational database, a similar structure might live in `sensor_readings(sensor_id, observed_at, temperature_c, humidity_pct)` paired with `devices` and `sites` tables. What separates the two approaches is not "having a timestamp column," but priorities: InfluxDB optimizes streams of time-indexed measurements, whereas an RDBMS prioritizes relational integrity and business transactions.

## 3. Scope and Limitations Comparison Table

| Criterion | InfluxDB (TSDB) | RDBMS (OLTP) | Analytics Warehouse (OLAP) | Monitoring Stack |
|---|---|---|---|---|
| Core question | "How do values change over time?" | "Are current business state and transactions valid?" | "What are cross-source trends and business impact?" | "Is the service healthy, and who handles the incident?" |
| Typical inputs | Metrics, IoT, telemetry, normalized timestamped events | Orders, accounts, inventory, contracts | CDC, events, fact/dimension tables, batch/stream | Metrics, logs, traces, service metadata |
| Strong query patterns | Time + tag filters, time-window grouping, aggregate, downsample | Key lookups, JOINs, row updates, transactions | Large-scale scans/aggregates, multi-table JOINs, BI/ad hoc | PromQL/service rules, SLOs, alerts, dashboards, signal correlation |
| Writes and updates | Sequential point streams; late/overwrite handling varies by engine | INSERT/UPDATE/DELETE with transactional constraints | Append or batch loads, engine-specific merges/transforms | Scrape/push/agent collection depending on product |
| Relational integrity, multi-table ACID | Not a core feature to replace ledgers | Typically the primary choice | Engine-dependent, not for standard OLTP | Not a goal |
| Long history | Strong for time series, though query/retention limits vary across 1.x, 2.x, 3.x, and tiers | Possible with careful indexing, partitioning, and cost tuning | Well suited for massive historical analytics | Product-, retention-, and long-term-storage-dependent |
| Alerting | Requires pairing engine/rules/dashboards; built-in features vary by version | Can encode logic, not a dedicated alerting platform | Typically supports scheduled reports or batch detection | Core strength: alert rules, routing, on-call, suppression |
| Misuse risks | Cardinality, retention management, version mismatch misunderstandings | Huge telemetry tables bogging down transactions and indexes | Cost/latency poorly suited to sub-second/few-second polling | Using aggregated metrics in place of detailed event records, product query limits |

The table outlines **selection guidance**, not absolute rules. PostgreSQL supports partitioning and time-series extensions; ClickHouse handles telemetry well; Prometheus includes its own TSDB; InfluxDB 3 supports SQL and JOINs. Decisions must rest on real data scale, query shapes, SLAs, cost, and operational capacity.

## 4. Compared to Relational Databases: When Does InfluxDB Fit Better?

### 4.1. OLTP Holds "Business Truth"

Consider managing 10,000 sensors across multiple factories. The following data requires relations and constraints:

- Which factory and owner each sensor belongs to, and whether it is calibrated.
- Equipment replacement history, access permissions, and contracts.
- A payment, part replacement, or asset transfer must occur atomically.

Relational tables can hold `devices(device_id PRIMARY KEY, site_id, model, commissioned_at)` and `maintenance_orders(order_id, device_id, status, ...)`; foreign keys and transactions prevent half-completed states. Using a TSDB as the source of truth for account balances or stock levels places misplaced expectations on transactions, uniqueness, and auditing.

Conversely, when each device emits one or more readings **every 10 seconds** and the application needs live charts plus interval averages/peaks, that query pattern strongly warrants evaluating InfluxDB.

Logical volume example: 10,000 sensors × (86,400 seconds / 10 seconds) = **86.4 million points/day**; 30 days equals roughly **2.592 billion points**, assuming each sensor sends one point per interval without drops or retries and multiple fields share a point. **Points do not equal bytes**: benchmark compression, tag count, cardinality, write ordering, query latency, and resources on your target version.

### 4.2. Do Not Dismiss the "PostgreSQL Only" Option

If an app receives a few thousand rows per day and only queries by `device_id` and timestamp, PostgreSQL with a composite index `(device_id, observed_at DESC)` or daily partitioning may suffice, avoiding another system to operate. Inspect query plans and growth rates instead of assuming "timestamp means InfluxDB."

InfluxDB shines with continuous high-rate ingest, frequent time-window queries, periodic retention/downsampling, large fleets of devices/hosts, and interactive dashboards. An RDBMS still stores canonical device metadata; renaming a factory does not require rewriting historical points if stable IDs are used and metadata is joined at read time when needed.

### 4.3. Do Not Assume Identical JOIN Support Across Generations

- **InfluxDB 1.x:** InfluxQL excels at per-series aggregations but lacks SQL table JOINs like PostgreSQL.
- **InfluxDB 2.x:** Flux provides JOIN operations, though its model, query planner, and cost differ from relational SQL. Never translate PostgreSQL JOINs straight into Flux.
- **InfluxDB 3.x:** SQL on Apache DataFusion supports rich expressions, JOINs, and window functions; still benchmark performance and evaluate whether the specific edition fits OLTP/BI workflows.

**Rule of thumb:** For confirmed invoices or orders, choose an RDBMS. For per-minute machine power readings, choose a TSDB or equivalent time-series store. To show "current draw of devices under contract X," keep stable `device_id` keys and join at the read layer, analytics service, or an appropriate pipeline.

## 5. Compared to Analytics Warehouses: Two Different Kinds of Time Queries

Both warehouses and TSDBs can produce daily, weekly, or monthly statistics. Separate them by **data cross-linking breadth** and **target latency**.

**Workloads favoring InfluxDB:**

- Receiving line temperature, pressure, and vibration every 5 seconds; plotting the last 15 minutes.
- Detecting silent devices or abnormal pressure ramp-ups within a window.
- Comparing p95 latency before and after a release over a few hours (ensuring percentile math matches recorded data).
- Keeping 7–30 days of raw data and longer-lived per-minute/per-hour means/peaks for debugging.

**Workloads favoring an analytics warehouse:**

- Combining sales, customers, campaigns, inventory, regions, HR, and telemetry to compute ROI.
- Cohort analysis, funnels, attribution, and closed-period financial reports.
- Joining billion-row fact tables with many dimensions, lineage tracking, backfills, and versioned data transformations.
- Year-long multi-dimensional queries serving self-service BI across many teams.

Because InfluxDB 3 uses columnar storage/query execution and supports SQL, it can serve some analytical queries previously offloaded to a warehouse. Yet SQL **does not imply** a full ETL/ELT ecosystem, data governance, multi-source modeling, or warehouse SLAs. Specifically, **InfluxDB 3 Core caps the number of Parquet files read per query; under default settings, the queryable span can be roughly ~72 hours**, even when data is retained longer. Config limits can be raised at the expense of CPU/RAM and OOM risk; verify edition/tier limits when long historical queries are mandatory. InfluxDB 3 Enterprise and Cloud products have different capabilities and limits that cannot be inferred from Core.

### 5.1. Hybrid Data Architecture Pattern

```mermaid
flowchart LR
    S[Sensors and apps] --> T[Telegraf / collector]
    T --> I[(InfluxDB: telemetry)]
    I --> V[Dashboards and time queries]
    I --> R[Rule engine / alerts]
    A[Business apps] --> P[(RDBMS: transactions and devices)]
    A --> E[Event bus / CDC / ETL]
    I --> E
    P --> E
    E --> W[(Warehouse: cross-source analytics)]
    W --> B[BI and long-term reporting]
```

This diagram is a **pattern**, not a mandate to deploy every box. Sync only the metadata and aggregates needed; define the *source of truth*, reconciliation rules, and retry/dedup mechanisms. Avoid turning "copying another feed to the warehouse" into conflicting sources of truth.

### 5.2. Query-Based Litmus Test

- "Average temperature of site A every 5 minutes for one hour?" → InfluxDB.
- "Error rate by release version over the past two hours?" → InfluxDB or monitoring stack, depending on available data and alerting needs.
- "Which customers purchased due to campaign X while the system hit bottleneck Y?" → Warehouse, combining business tables with aggregated signals from InfluxDB.
- "Was order 123 paid exactly once?" → RDBMS/ledger and transactional logic.

## 6. Compared to Monitoring Systems: InfluxDB Stores and Analyzes Metrics; Monitoring Organizes Response

"Monitoring system" is not a single database category. Separate at least four layers:

1. **Instrumentation/collection:** apps, exporters, agents, or OpenTelemetry emitting metrics/logs/traces.
2. **Storage/query:** TSDBs, log stores, and trace backends holding signals. Both InfluxDB and Prometheus TSDB can sit here.
3. **Visualization/correlation:** dashboards, graphs, and drill-down workflows; Grafana is a common example.
4. **Alerting/incident response:** rule evaluation, grouping, deduplication, on-call routing, escalation, silencing, and runbooks.

Having InfluxDB and polished dashboards **does not guarantee good operational monitoring**. Without deadman rules for silent services, on-call routing, false-positive tuning, or runbooks, incidents can still go unnoticed.

### 6.1. InfluxDB + Telegraf vs. Prometheus + Alertmanager

| Aspect | InfluxDB + Telegraf + Dashboards/Rules | Prometheus + Alertmanager |
|---|---|---|
| Typical collection | Telegraf reads diverse inputs (CPU, SNMP, MQTT, HTTP, etc.) and writes to InfluxDB; apps can push line protocol | Prometheus typically **pulls/scrapes** metrics from endpoints/exporters with service discovery |
| Querying | InfluxQL 1.x; Flux 2.x; SQL/InfluxQL 3.x | PromQL with rates, histograms/quantiles, vector matching |
| Strongest fit | Sensors/IoT, industrial telemetry, custom metrics, time dashboards | Service/Kubernetes monitoring, metric alerts, service labels, exporter/rule ecosystem |
| Alerting | Depends on version and add-ons: app/Grafana rules or built-in processing engines | Prometheus rule evaluation + Alertmanager for grouping/routing/silencing |
| Logs and traces | Needs complementary stores/tools for full root-cause investigation | Typically paired with separate log/trace backends; Prometheus does not replace tracing |
| Long-term storage | Retention/downsampling per version and deployment | Typically requires retention tuning or remote storage/long-term solutions |

Do not interpret this as "InfluxDB cannot alert": InfluxDB generations offer different built-in or integrated options (such as Kapacitor in 1.x, checks/notification rules in some 2.x setups, external rule engines, or 3.x capabilities). Verify the specific version and design the alert path. Conversely, Prometheus is not a business transaction database.

### 6.2. Designing a Meaningful Alert

Example: machine temperature > 85°C for **5 minutes**, fresh data received within **2 minutes**, and alert only if the machine is in `running` state in the device registry. Checking only "latest value > 85" can misfire when a sensor freezes or data arrives late.

Designs should specify: evaluation interval, late-data tolerance, state on missing samples, notification recipients, auto-resolution rules, hysteresis/anti-flap thresholds, and links to charts and runbooks. Business-state checks may reside in a service outside InfluxDB.

For API monitoring, p95 latency computed from histograms/summaries must obey metric semantics. **Averaging per-host p95 values does not yield cluster-wide p95**. To aggregate percentiles, preserve underlying distributions/histograms or use proper aggregation techniques rather than averaging pre-computed p95s.

## 7. Choosing the Right InfluxDB Version and Query Language

Several product families share the InfluxDB name with substantially different capabilities. The table below outlines typical paths; confirm your exact version before running commands or planning migrations.

| Aspect | InfluxDB 1.x (OSS) | InfluxDB 2.x (OSS/Cloud TSM) | InfluxDB 3 Core/Enterprise |
|---|---|---|---|
| Organizational unit | Database + retention policy (RP) | Organization + bucket (bucket includes retention) | Database containing tables; product-specific retention periods |
| Native/typical query | **InfluxQL** | **Flux**; InfluxQL via compatibility/DBRP mapping when configured | **SQL and InfluxQL**; **Flux is not supported** |
| Engine/storage | TSM; series index (TSI or version-appropriate index) | TSM/TSI on the 2.x TSM line | Arrow/DataFusion, Parquet/object-store-oriented architecture |
| Typical write path | v1 API, Telegraf `outputs.influxdb` | `/api/v2/write`, Telegraf `outputs.influxdb_v2` | `/api/v3/write_lp`, Telegraf `outputs.influxdb_v3` (Telegraf ≥ 1.38); v1/v2 compatibility APIs also exist |
| Downsampling/retention | RP + continuous queries (CQ) or external pipeline | Bucket retention + Flux tasks and related tools | Retention/downsampling mechanisms depend on Core/Enterprise/Cloud; cannot port CQ/Flux verbatim |
| Migration notes | InfluxQL is not relational SQL | Flux queries do not run directly on 3.x | Core query limits and retention differ from Enterprise; review schemas, scripts, auth, and alerts |

**Crucial detail in InfluxDB 3 Core:** retention duration is set at **database creation** and currently cannot be modified directly in Core; changing policies requires creating a new database and migrating data. InfluxDB 3 Enterprise offers more flexible retention management. Never treat `0d` as "infinite" in 3 Core: use `none` per the docs when data should not expire. Also review the query file/time-window limits discussed in section 5.

Sections 8.1–8.3 use **the same sensor model** but commands for **three different versions**. Do not run Flux on InfluxDB 3, and do not use the `influxdb3` CLI to manage an InfluxDB 2 instance.

## 8. Version-Specific Technical Examples

Assume dataset `device_metrics` with tags `site`, `sensor_id` and field `temperature_c`. In production, synchronize device clocks and validate data types and permissions before writing.

### 8.1. InfluxDB 1.x: InfluxQL Aggregated Over 5-Minute Windows

With database `factory` and measurement `device_metrics` already holding recent points:

```sql
-- InfluxQL for InfluxDB 1.x (not PostgreSQL SQL).
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "device_metrics"
WHERE "site" = 'hn_plant' AND time >= now() - 1h
GROUP BY time(5m), "sensor_id" fill(none)
```

This yields per-sensor averages across 5-minute buckets. For a site-wide mean, remove `"sensor_id"` from `GROUP BY`; averaging raw points weights sensors that report more frequently heavier than sparse ones. For short raw retention, 1.x uses RPs and continuous queries to write aggregates into longer-lived RPs. This belongs to the 1.x line, not 3.x.

### 8.2. InfluxDB 2.x: Telegraf and Flux

Minimal Linux host `telegraf.conf` example, assuming organization `example-org`, bucket `ops_metrics`, and a write token exist. This collects CPU metrics with fields like `usage_idle`, **different from the sensor `temperature_c` field** in example 8.1:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "example-org"
  bucket = "ops_metrics"
```

Export `INFLUX_TOKEN` in the agent's runtime environment and run `telegraf --config /path/to/telegraf.conf`. Never commit tokens to Git. In production, enforce TLS and least-privilege write tokens. **This config targets InfluxDB 2.x**—do not simply swap the port to 8181 and assume it is a native v3 configuration.

**Flux query on InfluxDB 2.x** for 5-minute average total host idle CPU:

```flux
from(bucket: "ops_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.cpu == "cpu-total"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "cpu_idle_5m")
```

`from` selects the bucket, `range` enforces time bounds, `filter` selects measurement/field/tag, and `aggregateWindow` builds windows. The query returns multiple series if Telegraf collects from multiple hosts; group or filter the `host` tag as needed. This is **not PromQL**, and does not execute on InfluxDB 3.

To run the sensor example in 2.x, write `device_metrics` into bucket `iot_raw` and filter field `temperature_c`. Points from section 8.1 will not magically appear in a 2.x bucket without an ingestion pipeline.

### 8.3. InfluxDB 3 Core: Native v3 Telegraf and SQL

InfluxDB 3 Core defaults to port 8181 in standard setups. After creating database `factory`, **Telegraf 1.38 or later** can use the v3 plugin:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "factory"
```

This is a **native v3** example using `outputs.influxdb_v3` and `/api/v3/write_lp`. Older Telegraf versions can use `influxdb_v2` via InfluxDB 3 Core's compatibility endpoint with `organization = ""` and `bucket` set to the database name; follow the compatibility API guide rather than copying a 2.x config verbatim. In InfluxDB 3, a line protocol measurement is represented as a table.

After ingesting `device_metrics` sensor points into database `factory`, query with **InfluxDB 3 SQL**:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM device_metrics
WHERE site = 'hn_plant'
  AND time >= NOW() - INTERVAL '1 hour'
GROUP BY window_start, site
ORDER BY window_start, site;
```

This is SQL on DataFusion, not InfluxQL's `GROUP BY time(5m)`. It computes the site-wide sample average per 5-minute window. With irregular reporting intervals, if you need the "mean of per-sensor means," use a two-stage weighted calculation instead of a single flat `AVG`.

Run via the InfluxDB 3 CLI (Core with valid credentials; quote the query appropriately for your shell):

```text
influxdb3 query --database factory --language sql "SELECT time, site, sensor_id, temperature_c FROM device_metrics WHERE time >= NOW() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 20"
```

**Intentional limitation:** the CLI call illustrates the query and database; server, token, port, and permissions must match your environment. On 3 Core, never assume 12-month retention guarantees a single 12-month scan query will succeed under default config; benchmark and check query file limits.

## 9. Deciding Retention, Downsampling, and Cost

### 9.1. Start from Historical Usage Patterns

Suppose a factory HVAC system requires:

- **10-second raw data** for troubleshooting: 14 days.
- **5-minute min/max/avg**, with sample count: 180 days.
- **Daily aggregates** for seasonal comparison: 3 years in a warehouse or dedicated archive.

Configure retention, capacity sizing, and downsampling **per product family**. Storing 10-second data for 3 years while dashboards scan billions of points wastes resources. Storing only averages without maxima can hide hazardous thermal spikes. Depending on the use case, retain `min`, `max`, `count`, standard deviation, percentiles, or histograms, preserving exact aggregation definitions.

### 9.2. Metrics to Measure During Testing

| Metric | How to Evaluate |
|---|---|
| Ingestion rate | Points/s, fields/point, bytes/s, burst vs. steady rate, retries/dedup |
| Cardinality | Meaningful tag combinations; identify dimensions growing per request/event |
| Late data | Distribution of `event_time - arrival_time`; window duration needing corrections |
| Reads | Dashboard p50/p95 latency across 1h, 24h, 30d windows; filtered series count |
| Storage | Total raw bytes, index, WAL, cache, compaction/Parquet, backups |
| Availability | Recovery, collector disconnects, retention cleanup, disk/memory faults, HA topology |
| Cost | Infra/compute, operations, egress, long-term storage, concurrent query users |

In TSM 1.x/2.x, unbounded tags such as `request_id`, `session_id`, and `user_id` inflate indexes; move high-churn attributes into fields or an appropriate event/log store when tag filtering is unnecessary. On InfluxDB 3, columnar tables handle cardinality differently yet still carry cost: avoid turning every JSON property into a separate tag/table and benchmark on real data. Tag vs. field decisions should reflect filtering, grouping, data types, and version capabilities.

### 9.3. Timestamps and Stream Conditioning

Timestamps represent **observation time**, not blindly ingest time. Use UTC and NTP sync. Specify precision explicitly: Unix seconds sent to a nanosecond default endpoint will be misinterpreted. Distinguish `°C` vs. `°F` or `ms` vs. `s` via field names or schema contracts. For sensors backfilling after outages, define event-time rules, idempotency, and aggregate update windows. Never assume all versions handle duplicates/overwrites identically.

## 10. Real-World Architecture Selection Scenarios

### Case A — Smart Factory

**Inputs:** thousands of MQTT/SNMP/HTTP sensors reporting every few seconds, needing live charts and threshold alerts.  
**Recommended architecture:** collector/Telegraf → InfluxDB → dashboards/rule engine; PostgreSQL holds device registry, owners, and maintenance schedules; a warehouse receives rollups if annual energy reporting is needed.  
**Why:** queries center on time series and devices. **What to test:** sensor/site tags, backfilled data, retention, alert thresholds, 1h/24h query latency.

### Case B — Payment Platform

**Inputs:** ledgers, transactions, failure events, HTTP metrics.  
**Recommended architecture:** PostgreSQL/ledger holds consistent transactions and balances; InfluxDB or Prometheus captures latency, error rates, and saturation; warehouse aggregates historical revenue and funnels.  
**Why:** never use InfluxDB to determine whether a money transfer committed. **What to test:** sensitive data policies, error-rate/SLO alerts, correlating events with requests via proper log/trace systems.

### Case C — Kubernetes Microservices

**Inputs:** exporter metrics, uptime, error rates, latency, saturation, and on-call routing.  
**Typically preferred architecture:** Prometheus + Alertmanager + Grafana (optionally with remote storage). InfluxDB can supplement for custom telemetry, sensors, or specialized analytics.  
**Why:** services rely on service discovery, label semantics, PromQL, rule evaluation, and established incident workflows. Do not run two TSDBs if one stack meets SLAs and retention needs.

### Case D — Product Growth Analytics

**Inputs:** clickstreams, orders, campaigns, cohorts, user retention.  
**Typically preferred architecture:** warehouse/lakehouse + fact/dimension models; RDBMS holds transactional state; TSDB only added if real-time operational metrics are needed.  
**Why:** core queries involve multi-source JOINs, per-user funnels, and deep history; event IDs have high cardinality and require backfills/lineage. InfluxDB is not automatically better than a warehouse simply because events carry timestamps.

## 11. Repeatable Decision-Making Process

1. **Write 5–10 concrete queries.** Document time span, filter keys, series counts, tables to JOIN, and response SLAs. Do not pick a technology before listing representative queries.
2. **Flag non-negotiable requirements:** transactions/foreign keys, on-call monitoring, cross-source BI, or time-series ingest/query. Assign a *source of truth* for each dataset.
3. **Select exact data paths and products:** InfluxDB 1.x/2.x/3 Core/3 Enterprise/Cloud, PostgreSQL, warehouse, Prometheus, Grafana, etc. Capabilities depend on exact version and tier.
4. **Build a proof of concept with real or representative data:** measure 1x and 5x burst ingest, dashboard p95 latency, growing cardinality, historical scans, outage retries, and retention cost.
5. **Assess operations:** backup/restore, HA, auth/TLS, capacity, alert gaps, schema evolution, and migration paths if requirements outgrow the tool.
6. **Add components only to solve explicit needs:** keep an RDBMS for ACID; add a warehouse for CRM + transaction joins; build a proper monitoring workflow for on-call paging.

### Self-Check Questions

1. **If a table has `created_at`, should all its data move to InfluxDB?** No. Evaluate write/query patterns, transactions, and relational needs.
2. **Does InfluxDB 3 SQL replace a data warehouse?** Not automatically. Compare real JOINs, historical scan spans, Core file limits, BI/governance tooling, and cost.
3. **Do InfluxDB and Grafana constitute complete monitoring?** Not yet. Rules, missing-data detection, routing, escalation, on-call schedules, and runbooks are still needed.
4. **Can 2.x Flux queries run on 3 Core?** No. 3 Core supports SQL/InfluxQL; Flux is not supported.
5. **Is "1 point/10s for 30 days" enough to size a server?** No. Factor in sensor count, fields, cardinality, compression, bursts, retention, query concurrency, and HA.
6. **Does long retention guarantee unlimited single-query history?** No. Check engine capabilities, config limits, and InfluxDB tier; 3 Core in particular has per-query file limits to watch.

## 12. Official References

The guides below apply to the **version families indicated in their URLs**; verify against your target release:

- InfluxDB 1.x — [Downsample and retain data: retention policies and continuous queries](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/).
- InfluxDB 1.x — [Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- InfluxDB 2.x — [Configure Telegraf `outputs.influxdb_v2`](https://docs.influxdata.com/influxdb/v2/write-data/no-code/use-telegraf/manual-config/).
- InfluxDB 2.x — [Query with Flux using from/range/filter](https://docs.influxdata.com/influxdb/v2/query-data/flux/query-fields/).
- InfluxDB 3 Core — [SQL and InfluxQL; Flux not supported](https://docs.influxdata.com/influxdb3/core/get-started/query/).
- InfluxDB 3 Core — [SQL queries and interval aggregations](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
- InfluxDB 3 Core — [Telegraf v3 output and compatibility mode](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).
- InfluxDB 3 Core — [Data retention and differences from 1.x/2.x](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- InfluxDB 3 Core — [Configuring query file limits](https://docs.influxdata.com/influxdb3/core/reference/config-options/).

**Academic conclusion:** InfluxDB fits best when **time series are the primary query model** and continuous measurements must be collected, retained, and aggregated. Relational databases hold transactional business truth; warehouses serve cross-source analytics; monitoring stacks manage signals and incident response. Sound architectural decisions cover **InfluxDB version family, query language, collection topology, retention, alerting, and operations**, not merely picking a product name.
