# Realtime Compute for Apache Flink and Streaming Pipelines on Alibaba Cloud

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of **Realtime Compute for Apache Flink** in Alibaba Cloud data architectures and distinguish **stream processing**, **batch processing**, **CDC**, **ETL**, **streaming aggregation**, and **serving layers**.
2. Design pipelines from **Apache Kafka / Message Queue for Apache Kafka, Simple Log Service (SLS), and RDS MySQL CDC** to **Hologres, Paimon, MaxCompute, OSS**, or other suitable targets.
3. Understand **workspaces, namespaces, resource queues, SQL drafts, deployments, JobManager, TaskManager, operators, and parallelism**, as well as the difference between development code and running jobs.
4. Write basic Flink SQL using **source/sink tables**, filters, computed columns, **event time, watermarks, and tumbling windows**; distinguish SQL jobs from **Flink CDC ingestion YAML** and **DataStream JARs**.
5. Design **state**, **checkpoints**, and **savepoints**, understanding why **at-least-once** or **exactly-once** only has meaning when evaluating source, Flink, and sink together.
6. Diagnose **backpressure, source lag, stalled watermarks, checkpoint timeouts, late-arriving data, schema drift, and sink throughput bottlenecks**.
7. Secure pipelines using **VPC, vSwitches, RAM roles, database grants, secret variables, TLS**, and per-environment authorization.
8. Estimate **Compute Units (CUs)**, workspace/management costs, checkpoint OSS, network, and downstream charges; run a lab with acceptance criteria and cleanup.

## 1. What Problems Does Real-Time Analytics Solve?

Within the **CLOUD_PROVIDERS_ALIBABA** module, an e-commerce application runs Spring Boot on ECS or ACK, persists orders in ApsaraDB RDS, writes access/event logs to SLS, and stores files on OSS. The business wants to view **orders per minute, revenue by store, inventory fluctuations, and payment failure rates** without constantly running full-table SQL queries on RDS.

**Realtime Compute for Apache Flink** is Alibaba Cloud's managed stream/batch processing service based on Apache Flink. Instead of self-managing Flink clusters, JobManagers, TaskManagers, checkpoint infrastructure, and runtime upgrades on ECS/ACK, operators develop jobs, allocate resources, configure connectors, manage deployments, and monitor jobs via console/API.

~~~mermaid
flowchart LR
    WEB["Spring Boot / Web / Apps"] --> KAFKA["Message Queue for Apache Kafka"]
    WEB --> SLS["SLS logs"]
    RDS["RDS MySQL orders"] --> CDC["MySQL binlog CDC source"]
    KAFKA --> FLINK["Realtime Compute for Apache Flink"]
    SLS --> FLINK
    CDC --> FLINK
    FLINK --> HG["Hologres realtime serving"]
    FLINK --> PAIMON["Paimon / OSS data lake"]
    FLINK --> MC["MaxCompute offline analytics"]
    HG --> BI["Dashboard / API"]
    MC --> BI
~~~

**The data path is more than copying individual records.** Flink can clean JSON, normalize timestamps, deduplicate events, join catalog information, compute per-minute windows, and emit **updates/changelogs** to result stores.

### 1.1. How Do Batch, Streaming, and CDC Differ?

| Processing Style | Input | Execution Timing | Example | Trade-Offs |
|---|---|---|---|---|
| **Batch ETL** | Bounded data in OSS/RDS/MaxCompute | Scheduled or batch-triggered | End-of-day reporting | Simpler, higher latency |
| **Event streaming** | Continuous Kafka/SLS events | As events arrive | Page views, order-created events | Requires time semantics/state/recovery |
| **Database CDC** | Snapshot + transaction changes/binlog | As DB mutations occur | Syncing orders from RDS | Requires binlog, schemas, privileges |
| **Streaming enrichment** | Stream + dimension tables | Per event | Joining orders with product info | Needs caching/lookups, temporal consistency |
| **Streaming aggregation** | Event-time stream | By window/keys | Per-minute revenue | Watermarks/late events/state |
| **Stream–batch unification** | Both finite/bounded and unbounded | By job execution mode | Backfills + incremental updates | Connector/SQL semantics may differ |

**Flink does not replace RDS directly** as a transactional database, and **Hologres is not a Kafka message broker**. Each layer has its role: brokers hold durable input logs, Flink transforms and manages state, and storage/sinks serve analytics.

### 1.2. When Should You Use Flink?

**Consider Flink** when you need continuous aggregations, event-time windows, multiple sources, stateful joins, pattern detection, CDC, and recoverable pipelines. **Flink is not strictly necessary** for a dashboard querying a few tables hourly: MaxCompute scheduled SQL or optimized RDS read queries may be simpler and cheaper.

An average pipeline still incurs **latency of several seconds or more**, depending on broker lag, watermarks, checkpoints, sink buffering, and resource state. "Real-time" is a target measured by **event-to-visibility latency**, not instantaneous appearance.

## 2. Service Architecture and Operational Building Blocks

### 2.1. From Workspace to Running Operators

~~~mermaid
flowchart TB
    WS["Flink Workspace in Region + VPC"] --> NS["Namespace: dev / prod"]
    NS --> DRAFT["Data Development: SQL draft / JAR / Python / YAML CDC"]
    DRAFT --> DEPLOY["Deployment: version + settings"]
    DEPLOY --> QUEUE["Resource Queue: CUs / capacity"]
    QUEUE --> JM["JobManager: scheduling, checkpoint coordination"]
    JM --> TM1["TaskManager / Subtasks"]
    JM --> TM2["TaskManager / Subtasks"]
    TM1 --> STATE["Checkpoint / Savepoint state storage"]
    TM2 --> STATE
~~~

| Component | Responsibility | Operational Note |
|---|---|---|
| **Workspace** | Region/network/billing boundary and console | Binds VPC/vSwitch at creation; management fees may apply even when jobs stop |
| **Namespace** | Organizes resources, permissions, and environments inside workspace | Does not replace network isolation or app authentication |
| **SQL draft** | SQL code in Data Development | Editing a draft **does not automatically update** a running job |
| **Artifact** | Uploaded JAR/Python dependencies | Manage checksums/versions; avoid uploading secrets |
| **Deployment** | Deployable job version with settings | Deploying **does not mean** the job is Running |
| **Resource queue** | Capacity and CU allocation for jobs | Insufficient capacity leaves jobs Pending/Failed |
| **JobManager (JM)** | Coordinates scheduling, recovery, checkpoints | JM failure affects job availability |
| **TaskManager (TM)** | Executes operator subtasks | Memory/CPU/network/backpressure |
| **Operator** | Source, filter, join, aggregation, sink | Each operator has distinct parallelism and state |
| **Checkpoint/savepoint** | Persists state for recovery/migration | Does not replace sink backups/retention |

### 2.2. Alibaba Cloud Ververica Runtime (VVR)

The managed service runs **Ververica Runtime (VVR)** whose versions and features can differ from self-hosted Apache Flink. When opening SQL drafts or JAR deployments, select a supported **engine version** labeled **Recommended** or **Stable** in the console.

Examples of version-specific differences in 2026 documentation:

- **Flink CDC YAML ingestion** requires **VVR 8.0.9 or later**.
- Kafka used as a **source in YAML ingestion** has separate version requirements, e.g., VVR 8.0.10 or later.
- Newer connectors like PostgreSQL CDC or Iceberg in **YAML ingestion** require higher VVR versions; never infer support blindly from upstream Apache Flink.
- Specialized functions such as **`APPLY_WATERMARK`** require **VVR 11.9+**; do not use them in labs running older versions lacking the feature.
- Python DataFrame API in VVR 11.8+ packages dependencies differently than open-source PyFlink releases.

**Always check the connector support matrix for your exact VVR version** before deploying. Flink SQL running locally may not execute unmodified on managed VVR if connector JARs, options, or UDFs differ.

### 2.3. SQL, JAR, Python, and YAML CDC

| Form | When to Use | Advantages | What to Check |
|---|---|---|---|
| **Flink SQL** | Filters, joins, aggregations, CDC sources, sinks | Concise code, easy review | SQL dialect, changelog semantics, connectors |
| **DataStream JAR (Java/Scala)** | Custom stateful logic, timers, process functions | Flexible type/state APIs | Dependencies, UIDs, serializer/state compatibility |
| **Python / PyFlink** | Python logic supported in managed runtime | Familiar for Python teams | Python version, packaging, UDF performance |
| **Flink CDC YAML ingestion** | Full DB snapshot + incremental schema/data sync | Declarative source/sink ingestion | VVR version and supported connectors |

**YAML ingestion is a distinct Flink job type**, not a Kubernetes Deployment YAML manifest. Both a SQL CDC table and a Flink CDC ingestion YAML can read MySQL changes, yet they have different configuration formats and schema evolution capabilities.

### 2.4. Development and Production Workflow

Per Alibaba Cloud documentation, deployments separate development from production: **edit draft → validate/preview → deploy → start/restart**. Modifying a SQL draft never alters a running job automatically. **Session clusters** are convenient for debugging, yet per docs they lack full monitoring, alerting, and auto-tuning and should not be used as production deployment targets.

With GitOps/CI teams:

1. Version-control SQL/JARs and review schemas and connector options.
2. Never hardcode secrets in Git; use managed secret variables.
3. Build versioned/hashed artifacts and deploy to a dev namespace.
4. Validate schemas, checkpoints/recovery, and reconciliation data.
5. Promote into a prod resource queue/namespace with quotas and alerts.
6. When modifying operators/state, prepare a **savepoint + compatibility plan** rather than blindly restarting statelessly.

## 3. Data Pipeline from Ingestion to Serving

### 3.1. Practical Architecture for Order Revenue

~~~mermaid
flowchart TB
    API["Spring Boot Order API"] -->|"order-created / paid events"| KAFKA["Kafka topic: shop-order-events"]
    RDS["RDS MySQL: orders"] -->|"CDC initial snapshot + binlog"| CDC["Flink MySQL CDC"]
    KAFKA --> ETL["Flink SQL: parse, dedup, event-time window"]
    CDC --> DIM["Flink SQL: upsert / enrich"]
    DIM --> ETL
    ETL --> HG["Hologres: sales_by_minute"]
    ETL --> LAKE["Paimon / OSS analytic lake"]
    HG --> DASH["Sales dashboard"]
    LAKE --> MC["MaxCompute batch analytics"]
~~~

Two streams—**application-emitted events** and **DB CDC**—can represent the exact same business event. Combining both without correlation/deduplication can cause dashboards to **double-count revenue**. Pick one authoritative source (e.g., RDS orders CDC or outbox events) per metric, attach event/transaction IDs, and define semantics explicitly.

### 3.2. Source Options

| Source | Data and Mechanism | Capabilities | Considerations |
|---|---|---|---|
| **Apache Kafka / Message Queue for Apache Kafka** | Partitioned/offset message log | Event streams, replay within retention | Partitions, consumer groups, offset retention |
| **RDS MySQL CDC** | Snapshot followed by binlog streaming | Syncs INSERT/UPDATE/DELETE changes | Binlog retention, DB user grants, PKs, DDL changes |
| **SLS (Simple Log Service)** | Logs/events by Logstore, shards/cursors | Clickstreams, access/security logs | Project/Logstore, tokens, quotas, timestamps |
| **OSS/Paimon/MaxCompute** | Bounded or analytic tables per connector | Backfills, lakehouse/batch | Connector mode, partition/commit semantics |
| **RocketMQ/EventBridge** | Event messaging/integration | Per compatible connector type | Delivery/retries, schemas, version support |

Never infer whether a connector supports **source, sink, lookup, batch, or streaming modes** from the service name alone. For instance, the **Kafka SQL connector** primarily serves append events, whereas **Hologres** and **Paimon** handle update/delete changelogs depending on configuration; verify against the VVR connector matrix.

### 3.3. Sink Options

| Sink | When to Use | Considerations |
|---|---|---|
| **Hologres** | Near-real-time interactive analytics, serving aggregates/BI | Primary keys/upserts, write capacity, transactions |
| **Paimon (data lake)** | Upsert lakehouse, snapshots, stream-batch analytics | Table catalog/storage, file compaction, schema evolution |
| **MaxCompute** | Large-scale data, batch/warehouse reporting | Sink modes, partitions/watermarks, visibility latency |
| **OSS** | Raw/archive and intermediate storage | Does not natively provide transactions/changelogs on loose files |
| **Kafka** | Forwarding enriched events downstream | Append vs. upsert/retract, topic retention |
| **RDS MySQL** | Small outputs needed by OLTP apps | Connection/TPS limits; never use as a massive write sink |
| **Print** | Debugging and SQL learning | Writes to TaskManager logs; **never a production sink** |

If you want a **dashboard updating current-minute revenue**, consider **Hologres upsert**; if end-of-day reporting suffices, writing to **MaxCompute/Paimon/OSS** may be enough.

### 3.4. Schema Contracts and Data Quality

Example order event:

~~~json
{
  "event_id": "evt-20261129-0001",
  "order_id": 1200456,
  "shop_id": 42,
  "user_id": 907,
  "event_type": "ORDER_PAID",
  "amount": "250000.00",
  "currency": "VND",
  "event_time_text": "2026-11-29 10:01:12"
}
~~~

**Critical fields:**

- **`event_id`** enables deduplication when producers or retries emit duplicates.
- **`order_id`** links business records; never use it as the sole event ID when one order emits multiple events.
- **`event_type`** distinguishes CREATE, PAID, CANCELLED, and REFUNDED; **gross vs. net revenue** definitions must be locked upfront.
- **`amount`** should use DECIMAL (or integer minor units) rather than FLOAT/DOUBLE for accurate monetary totals.
- **`event_time_text`** carries business event time; production should standardize timestamps with timezone/UTC/epoch from the source.
- **`currency`** is mandatory across multiple currencies; summing amounts across currencies without conversion is wrong.

A proper pipeline enforces **schema versions**, nullability, accepted event types, malformed JSON error handling, PII minimization, and retention. Never allow silent schema drift (such as `ORDER_PAID` renaming a field) to turn dashboard figures into zeros without alerting.

## 4. Event Time, Processing Time, Watermarks, and Late Results

### 4.1. Three Time Concepts

| Time | Source | Example | Purpose |
|---|---|---|---|
| **Event time** | Timestamp when the business action happened | User paid at 10:00:05 | Windowing by actual event occurrence |
| **Ingestion time** | When the broker/ingestion received the event | Kafka received at 10:00:08 | Observing ingestion delay |
| **Processing time** | Flink wall clock during processing | Flink processed at 10:00:12 | Simple to run, yet results shift with lag |

For "revenue per minute," **event time** is usually accurate: if an event from 10:00 arrives at 10:03, it belongs to the 10:00 minute. Using processing time shifts it to 10:03 and distorts reports.

### 4.2. Watermarks Measure Event-Time Progress, Not Timeouts

In Flink SQL:

~~~sql
-- Excerpt of table definition; real connector options go in WITH.
event_time_text STRING,
event_time AS TO_TIMESTAMP(event_time_text, 'yyyy-MM-dd HH:mm:ss'),
WATERMARK FOR event_time AS event_time - INTERVAL '5' SECOND
~~~

A watermark expresses an **assertion of event-time progress**: the engine estimates that older events are unlikely to keep arriving, allowing event-time windows to finalize. A 5-second watermark delay **does not guarantee** all events arrive within 5 seconds; later events may be dropped, routed to a late side output (DataStream), or handled per engine semantics.

~~~text
Event time       Arrival at Flink        1-minute window
10:00:10         10:00:10               [10:00,10:01)
10:00:55         10:00:57               [10:00,10:01)
10:00:45         10:01:02 (late 17s)    [10:00,10:01)
10:01:12         10:01:13               [10:01,10:02)

The 10:00 window finalizes only once the watermark passes the window end
according to the job's supported lateness/trigger strategy.
~~~

### 4.3. TUMBLE, HOP, and SESSION Windows

| Type | Meaning | Application Example |
|---|---|---|
| **Tumbling window** | Fixed-size, non-overlapping windows | Revenue per minute |
| **Hopping window** | Sliding windows with a hop interval, overlapping | Rolling 10-minute revenue updated every minute |
| **Session window** | Groups events separated by inactivity gaps | User browsing session |
| **Global/keyed state** | Continuous state without fixed windows | Last known status, deduplication, CEP |

In Flink SQL VVR, **table-valued window functions** (`TUMBLE(TABLE ..., DESCRIPTOR(time_col), INTERVAL ...)`) are the recommended modern style. Older documentation uses legacy group window `TUMBLE(time_col, ...)` syntax; avoid mixing dialects from different versions in the same query.

### 4.4. Stalled Watermarks and Late Data

Watermarks can stall or lag when a **Kafka partition goes idle**, a source shard carries unusually old timestamps, upstream lags, or an operator hits backpressure. When that happens:

- Windows fail to finalize, leaving dashboards unupdated even while the job stays Running.
- Window state grows, slowing checkpoints.
- After restarts, many event-time windows can fire all at once when watermarks jump ahead.

Mitigate by checking **per-subtask watermarks**, Kafka lag, idle-source handling, and watermark strategies. **Never inflate watermark delays endlessly** just to "never drop anything," because result latency and state size balloon. For auditable reporting, handle very late events via **corrections, upserts, or backfills**.

### 4.5. Changelog Output vs. Append-Only

A continuous keyed sum query can emit multiple updates for the same key:

~~~text
shop_id=42  revenue=250000   (+INSERT)
shop_id=42  revenue=370000   (+UPDATE)
shop_id=42  revenue=350000   (+UPDATE after refund/correction)
~~~

Not every sink accepts **UPDATE/DELETE/retraction** records. Routing an **updating stream** into an append-only Kafka sink or insert-only file sink can fail or emit multiple rows for the same business key. For Hologres/Paimon, declare **`PRIMARY KEY ... NOT ENFORCED`** matching the connector and configure upsert/changelog modes properly.

## 5. Dependency-Free SQL Lab: Datagen → TUMBLE → Print

### 5.1. Why Start with Datagen and Print?

When learning Flink SQL, provisioning Kafka topics, security groups, MySQL accounts, Hologres tables, and VPC rules all at once makes it hard to tell **SQL errors** apart from **connector/network errors**. Alibaba Cloud includes a **Datagen connector** to generate synthetic rows and a **Print connector** to log results into **TaskManager logs**.

This lab requires only **an authorized Flink workspace and a few CUs**, without Kafka, RDS, or Hologres. The stream is **synthetic**—it produces no real revenue and touches no databases.

### 5.2. Flink SQL Code for a Processing-Time Window

~~~sql
-- SQL draft: sales-by-user-lab
-- Datagen generates sequential order_ids and random user_ids.
-- pt AS PROCTIME() serves as the processing-time column for the lab.
CREATE TEMPORARY TABLE orders_demo (
  order_id BIGINT,
  user_id BIGINT,
  amount DECIMAL(10, 2),
  pt AS PROCTIME()
) WITH (
  'connector' = 'datagen',
  'rows-per-second' = '10',
  'fields.order_id.kind' = 'sequence',
  'fields.order_id.start' = '1',
  'fields.order_id.end' = '1000000',
  'fields.user_id.kind' = 'random',
  'fields.user_id.min' = '1',
  'fields.user_id.max' = '20'
);

-- Print receives rows for inspection; never use as a production sink.
CREATE TEMPORARY TABLE sales_print (
  window_start TIMESTAMP(3),
  window_end TIMESTAMP(3),
  user_id BIGINT,
  order_count BIGINT,
  total_amount DECIMAL(20, 2)
) WITH (
  'connector' = 'print',
  'logger' = 'true'
);

INSERT INTO sales_print
SELECT
  window_start,
  window_end,
  user_id,
  COUNT(*) AS order_count,
  SUM(amount) AS total_amount
FROM TABLE(
  TUMBLE(TABLE orders_demo, DESCRIPTOR(pt), INTERVAL '1' MINUTE)
)
GROUP BY window_start, window_end, user_id;
~~~

**Important details about this SQL:**

- **`PROCTIME()`** uses the processing clock; easy to inspect, yet **unsuitable** for business per-minute metrics when Kafka events arrive late.
- Datagen **does not generate fixed financial totals**, so `amount` is random and figures vary per run.
- `order_id` sequence `1..1,000,000` creates a finite bounded lab source; keep source completion/replay in mind.
- Different engine/connector versions may require adjusting numeric bounds, datagen limits, or supported options. Validate the draft in the console before deploying.
- **Print output appears in TaskManager logs**, not as interactive result rows inside the SQL editor like a database `SELECT`.
- Some VVR releases configure logger/print output differently; check the **Print connector** docs for your engine version.

### 5.3. Console Procedure

1. In the Realtime Compute console, select your workspace and open the **Console**.
2. Go to **Data Development / Development → ETL** and create a **New Blank Stream Draft**.
3. Name it **`sales-by-user-lab`** and choose a VVR version tagged Recommended/Stable.
4. Paste the SQL, save, and run **syntax validation/deep check** plus **Debug/Preview** if available.
5. Click **Deploy** and assign a target resource queue.
6. Go to **O&M / Operation Center → Deployments / Job O&M** and locate the deployment.
7. **Start** in Initial Mode; verify **Running** status, JobManager/TaskManager health, and metrics.
8. Under **Logs → Running Task Managers**, open TaskManager logs and search for **`PrintSinkOutputWriter`** or Print connector entries.
9. Once samples are collected, **Cancel/Stop the lab job** and verify it is no longer running.

**Do not equate Deploy with Start.** Alibaba Cloud documentation stresses that a deployment only executes after starting/restarting. Editing SQL or connector options requires redeploying and verifying startup.

### 5.4. Expected Results

Each 1-minute window outputs one row per observed `user_id`. Illustrative table:

| window_start | window_end | user_id | order_count | total_amount |
|---|---|---|---|---|
| 10:00:00 | 10:01:00 | 1 | 32 | 145623.90 |
| 10:00:00 | 10:01:00 | 2 | 27 | 110834.20 |
| 10:01:00 | 10:02:00 | 1 | 29 | 138402.10 |

**Values above are illustrative**, not actual Datagen outputs. If output does not appear right away, check whether **the window has not closed yet**, log levels, job Running status, sink errors, or source emission.

### 5.5. Switching to an Event-Time Lab

When connecting **Kafka/SLS with real timestamps**, replace processing time with a computed event-time column:

~~~sql
-- Excerpt inside CREATE TABLE kafka_orders, see the following section.
event_time_text STRING,
event_time AS TO_TIMESTAMP(event_time_text, 'yyyy-MM-dd HH:mm:ss'),
WATERMARK FOR event_time AS event_time - INTERVAL '5' SECOND
~~~

Then replace **`DESCRIPTOR(pt)`** with **`DESCRIPTOR(event_time)`**. Verify timezones: strings without offsets need an explicit **convention** (such as UTC), and SQL timestamp types/`SESSION LOCAL TIME ZONE` affect window boundaries. Production should use UTC/offset timestamps and test daylight saving time across multi-Region markets.

## 6. Kafka → Flink SQL → Hologres Pipeline

### 6.1. When Does Kafka Belong in the Architecture?

Kafka provides a **durable event log** with partitions and retention, enabling Flink offset replay and independent downstream consumers. A strong fit is **order events** published from a Spring Boot/RDS outbox via a retrying/deduplicating publisher.

~~~mermaid
flowchart LR
    API["Spring Boot"] --> OUTBOX["RDS outbox / reliable producer"]
    OUTBOX --> KAFKA["Kafka topic: shop-order-events"]
    KAFKA --> FLINK["Flink SQL Kafka Source"]
    FLINK --> FILTER["Filter / Dedup / Window"]
    FILTER --> HOLO["Hologres order_sales_1m"]
    HOLO --> DASH["Dashboard"]
~~~

**Never publish a business event to Kafka before the DB transaction commits assuming atomicity**; if the DB rolls back, Kafka keeps the phantom event. A transactional outbox or reliable change-capture mechanism ties events to DB commits. Flink checkpoints cannot repair upstream dual-write inconsistencies.

### 6.2. Topic and Schema Contract

Example topic: **`shop-order-events`**, keyed by **`shop_id`** or **`order_id`** per ordering needs. JSON value:

~~~json
{
  "event_id": "evt-001",
  "order_id": 1200456,
  "shop_id": 42,
  "event_type": "ORDER_PAID",
  "amount": 250000.00,
  "currency": "VND",
  "event_time_text": "2026-11-29 10:01:12"
}
~~~

Kafka **only guarantees ordering within a single partition**, not across the whole topic. If you partition by `order_id` to preserve per-order state transitions, aggregations by `shop_id` still consume across multiple partitions and must handle duplicates and out-of-order arrivals.

### 6.3. Kafka Source SQL with Watermark

~~~sql
-- Host/topic/group values are placeholders.
-- Never hardcode SASL passwords or AccessKeys in SQL source control.
CREATE TEMPORARY TABLE kafka_orders (
  event_id STRING,
  order_id BIGINT,
  shop_id BIGINT,
  event_type STRING,
  amount DECIMAL(18, 2),
  currency STRING,
  event_time_text STRING,
  event_time AS TO_TIMESTAMP(event_time_text, 'yyyy-MM-dd HH:mm:ss'),
  WATERMARK FOR event_time AS event_time - INTERVAL '5' SECOND
) WITH (
  'connector' = 'kafka',
  'topic' = 'shop-order-events',
  'properties.bootstrap.servers' = 'KAFKA_BROKER_1:9092,KAFKA_BROKER_2:9092',
  'properties.group.id' = 'flink-shop-sales-v1',
  'properties.auto.offset.reset' = 'earliest',
  'scan.startup.mode' = 'group-offsets',
  'format' = 'json',
  'json.ignore-parse-errors' = 'false'
);
~~~

**Critical notes on offsets:**

- On a **stateful restart from checkpoint/savepoint**, Flink uses **offsets stored in state** rather than arbitrarily rewinding to earliest.
- On an **Initial/Stateless start**, `scan.startup.mode` and consumer group offsets govern the starting position.
- When a new consumer group lacks committed offsets, `properties.auto.offset.reset = earliest` acts as fallback; defaults and behavior vary by connector version.
- If Kafka retention expires offsets required for recovery, the job can fail or reset per policy, causing **data gaps or unintended replays**. Align retention with backup/backfill plans.

**Never use `earliest-offset` in production without sizing replay volume and sink deduplication.** A revenue job could double-count a month of data if replayed from scratch into an append-only sink.

### 6.4. Hologres Result Table Definition

Suppose the DBA created **`shop_sales_1m`** in Hologres with primary key **`(shop_id, window_start)`**. Flink SQL sink template:

~~~sql
-- Configuration template per Hologres connector version.
-- Physical table must exist and column types/primary keys must match.
CREATE TEMPORARY TABLE hologres_sales_1m (
  window_start TIMESTAMP(3),
  window_end TIMESTAMP(3),
  shop_id BIGINT,
  order_count BIGINT,
  total_amount DECIMAL(20, 2),
  PRIMARY KEY (shop_id, window_start) NOT ENFORCED
) WITH (
  'connector' = 'hologres',
  'dbname' = 'shop_analytics',
  'tablename' = 'shop_sales_1m',
  'endpoint' = 'HOLOGRES_VPC_ENDPOINT',
  'username' = '${secret_values.holo_user}',
  'password' = '${secret_values.holo_password}'
);
~~~

**Replace placeholders and verify against your actual VVR/Hologres version.** Options for conflict resolution, changelogs, flushing, partial updates, and upsert behavior vary by release. VVR 11+ may support `sink.on-conflict-action`; avoid mixing it carelessly with older VVR 8 options.

**`PRIMARY KEY ... NOT ENFORCED`** in Flink SQL declares metadata/connector expectations; it **does not create a physical constraint** in Hologres. The DBA must define matching physical keys, sorting, and distribution in Hologres and verify update semantics.

### 6.5. Window Aggregation into Hologres

~~~sql
-- Assumes kafka_orders and hologres_sales_1m are declared above.
INSERT INTO hologres_sales_1m
SELECT
  window_start,
  window_end,
  shop_id,
  COUNT(*) AS order_count,
  SUM(amount) AS total_amount
FROM TABLE(
  TUMBLE(
    TABLE kafka_orders,
    DESCRIPTOR(event_time),
    INTERVAL '1' MINUTE
  )
)
WHERE event_type = 'ORDER_PAID'
  AND currency = 'VND'
GROUP BY window_start, window_end, shop_id;
~~~

**This example counts `ORDER_PAID` events—not unique orders—and excludes refunds.** If producers can emit multiple `ORDER_PAID` events for the same order/event ID, add **deduplication** before aggregating. To compute **net revenue** across `ORDER_REFUNDED` or `ORDER_CANCELLED`, implement explicit changelog/offsetting logic with a sink supporting updates; never label the query above as net revenue.

### 6.6. Hologres Sinks and End-to-End Exactly-Once

An aggregation window emits finalized results per watermark, yet **replaying after a failure** can resend the same window aggregate to the sink. **Flink stateful exactly-once does not automatically make every external sink exactly-once.**

| Technique | What It Achieves | Conditions |
|---|---|---|
| Kafka offsets in checkpoints | Resumes reading consistent with operator state | Checkpoints succeed; offsets still within retention |
| Stateful window checkpoints | Preserves in-progress window state across crashes | Compatible state and intact storage |
| Hologres PK + upsert | Replaying the same key overwrites the record | Matching physical PK and conflict semantics |
| Transactional/2PC sink | Coordinates sink commits with checkpoints | Connector and sink genuinely support 2PC |
| `event_id` dedup state | Suppresses duplicate business events | Adequate TTL and accurate event IDs |
| Data reconciliation | Detects drift after outages/replays | Authoritative RDS/ledger baseline |

**Do not treat PK upsert as proof that monetary totals are correct** if `SUM` runs over duplicated producer events: upsert avoids duplicate result rows, not inflated sums inside the aggregate.

### 6.7. When Dashboards Need "In-Progress" Minute Data

Tumbling windows emit rows only when watermarks close the window, so dashboards may miss the **current minute**. Options include:

- Using **continuous/over aggregation** with upsert changelogs into Hologres.
- Separating a **provisional metrics** table from a **finalized metrics** table.
- Accepting a one-window dashboard delay for clean semantics.
- Using early firing/custom triggers after verifying connector changelog support and late corrections.

Every choice requires specifying **event-to-visibility latency**, freshness SLOs, and correction behavior for late events.

## 7. MySQL CDC: Snapshot + Binlog Pipeline

### 7.1. Why CDC?

Not every application has a reliable event publisher. **Change Data Capture (CDC)** reads changes from the **RDS MySQL binlog**, capturing an initial historical snapshot and then streaming committed INSERT/UPDATE/DELETE changes near real time.

~~~mermaid
flowchart LR
    RDS["RDS MySQL orders"] --> SNAP["Full snapshot / incremental snapshot"]
    RDS --> BINLOG["MySQL binlog updates"]
    SNAP --> FLINK["Flink CDC state + offset"]
    BINLOG --> FLINK
    FLINK --> DEDUP["Normalize & DDL/schema handling"]
    DEDUP --> PAIMON["Paimon / Hologres upsert"]
~~~

Per Alibaba Cloud's 2026 MySQL connector docs, the MySQL CDC source typically:

1. Splits tables by primary key to **scan initial snapshot chunks**.
2. Records **binlog offsets** and snapshot progress in checkpoints/state.
3. Transitions seamlessly to **binlog streaming** after snapshot completion.
4. Resumes from checkpointed chunks/offsets on failure while data and binlogs remain intact.

### 7.2. Prerequisites Before Enabling MySQL CDC

| Prerequisite | Why |
|---|---|
| RDS engine/edition/version supports binlog CDC | Connector must read binary logs |
| Binlog enabled with sufficient retention | Extended job outages risk losing offsets |
| Dedicated user with minimal SELECT/REPLICATION grants | Least privilege; never use root |
| Table has a stable primary key | Snapshot chunking and upsert semantics |
| Proper VPC/private endpoint reachability | Flink workspace must reach RDS |
| Unique Server ID / replication connections | Prevents collisions across parallel CDC readers |
| Snapshot load / RDS baseline assessment | Initial scans consume RDS I/O and CPU |
| Schema evolution policy | ADD/DROP/RENAME/type changes impact sinks |
| Backups/PITR and rollback | CDC does not replace RDS backups |

**Security:** restrict the binlog-reading DB user strictly to required scopes, and store credentials in console secret variables. Never place plaintext RDS passwords in SQL repos or logs.

### 7.3. SQL CDC Source Template

~~~sql
-- RDS MySQL template; check connector version before deploying.
CREATE TEMPORARY TABLE mysql_orders_cdc (
  order_id BIGINT,
  shop_id BIGINT,
  user_id BIGINT,
  order_status STRING,
  amount DECIMAL(18, 2),
  updated_at TIMESTAMP(3),
  PRIMARY KEY (order_id) NOT ENFORCED
) WITH (
  'connector' = 'mysql',
  'hostname' = 'RDS_MYSQL_PRIVATE_ENDPOINT',
  'port' = '3306',
  'username' = '${secret_values.cdc_user}',
  'password' = '${secret_values.cdc_password}',
  'database-name' = 'shop',
  'table-name' = 'orders'
);
~~~

Some MySQL connector examples use `server-id`, `scan.incremental.snapshot.enabled`, `server-time-zone`, or `debezium.*` options. Options vary by connector version; never copy legacy options blindly if newer connectors behave differently. Verify **`updated_at`** accuracy across binlogs and timezones, especially `TIMESTAMP` vs. `DATETIME`.

### 7.4. SQL CDC Table vs. YAML Flink CDC Ingestion

A **SQL CDC source** feeds table changes into SQL ETL, joins, and aggregations. **YAML Flink CDC ingestion** targets declarative table/database synchronization, schema mapping, and full-database syncs into sinks like Paimon/Hologres.

Minimal illustrative **YAML ingestion** structure for reading syntax only:

~~~yaml
# Pseudoconfiguration, NOT a complete deployable manifest.
source:
  type: mysql
  name: MySQL Source
  hostname: RDS_MYSQL_PRIVATE_ENDPOINT
  port: 3306
  username: "${secret_values.cdc_user}"
  password: "${secret_values.cdc_password}"
  tables: "shop.orders"
  server-id: 7601-7604

sink:
  type: paimon
  name: Paimon Sink
  # Add catalog/warehouse/table mapping per VVR and docs.
~~~

**Warning:** this is an **illustrative skeleton** missing Paimon catalog/warehouse settings and required options—do not apply directly. VVR 8.0.9+ supports YAML ingestion with evolving source/sink support; consult **Supported Flink CDC source and sink modules** before adopting it.

### 7.5. Why CDC Alone Does Not Guarantee Correct Business Revenue

An order lifecycle looks like:

~~~text
10:00  INSERT order status=PENDING amount=250000
10:02  UPDATE status=PAID
10:10  UPDATE status=REFUNDED
~~~

If analytics counts **INSERT + UPDATE** as three distinct orders, revenue is wrong. **CDC is a changelog**, not an append-only stream of independent sales. You must define:

- Latest-state view: upsert keyed by `order_id`.
- Paid orders metric: add only on **PENDING → PAID** transitions.
- Refund metric: subtract on **PAID → REFUNDED** transitions per business rules.
- Handling `update-before`/`update-after` and `delete` events per connector changelog semantics.
- RDS corrections/reversals potentially requiring sink retractions/upserts.

For accounting/settlement, streaming analytics serves monitoring; settlement numbers must reconcile with the official transaction ledger.

### 7.6. CDC Schema Evolution

RDS DDL changes are operational events:

| DDL | Risk |
|---|---|
| ADD nullable column | Older sinks may drop it; schema mappings need updates |
| RENAME column | SQL source/sink references break |
| Change DECIMAL precision/scale | Overflow/rounding or incompatible schema |
| DROP column | Sink/SQL UDF failures requiring migration |
| Alter primary key | Changes snapshot/upsert/state key semantics |

Coordinate **DB migration → connector validation → sink schema → Flink savepoint/restart** with canarying/backfills; never let an API CI pipeline alter DB schemas beneath a live streaming job unannounced.

## 8. Stateful Streaming, Checkpoints, Savepoints, and Recovery

### 8.1. Stateful vs. Stateless Operators

**Stateless operators** like `SELECT` projections or filters process each record independently. **Stateful operators** like keyed aggregations, joins, deduplication, session windows, and CEP remember prior records.

~~~mermaid
flowchart LR
    SRC["Kafka source offsets"] --> MAP["Filter / Map: stateless"]
    MAP --> KEY["KeyBy shop_id"]
    KEY --> WIN["Window Aggregate: stateful"]
    WIN --> SINK["Hologres sink"]
    WIN -. "Local state snapshots" .-> CHECKPOINT["Checkpoint storage"]
    SRC -. "Offset state" .-> CHECKPOINT
~~~

State can include:

- Running order counts/revenue per `shop_id` and window.
- Seen `event_id` sets for deduplication.
- Both sides of a stream join awaiting matches.
- Temporal dimension caches/versions.
- Timers, watermarks, and operator state per parallel subtask.

**Large state slows checkpoints, memory, disk/network I/O, and recovery.** Unbounded aggregations without retention, windows, or TTLs grow state indefinitely even at low input rates.

### 8.2. What Is a Checkpoint?

A **checkpoint** persists a consistent snapshot of **operator state** and **source positions/offsets** so a job can recover from failures. Flink injects **barriers** into the dataflow; once every subtask finishes snapshotting, the coordinator marks the checkpoint complete.

~~~mermaid
sequenceDiagram
    participant JM as Checkpoint Coordinator
    participant S as Kafka Source
    participant O as Stateful Aggregate
    participant K as Sink
    participant ST as Durable State Storage
    JM->>S: Trigger checkpoint #42
    S->>S: Record source offsets
    S->>O: Checkpoint barrier #42
    O->>O: Snapshot keyed state
    O->>K: Forward barrier
    O->>ST: Persist state snapshot
    S->>ST: Persist offset state
    K-->>JM: Ack / sink commit phase if supported
    ST-->>JM: State uploaded
    JM-->>JM: Complete checkpoint #42
~~~

**A Flink checkpoint is not an atomic snapshot of all external RDS/Kafka/Hologres systems.** It records job state and progress. End-to-end correctness depends on connectors:

- Sources must resume/replay accurately from saved offsets.
- Stateful transforms must restore compatible schemas/serializers.
- Sinks must be idempotent, transactional, or replay-safe.

### 8.3. Alibaba Cloud: System Checkpoints and Savepoints

Per **Manage state sets (12/08/2026)**, both checkpoints and savepoints belong to **state sets**, yet serve different lifecycles:

| Property | **System Checkpoint** | **Savepoint** |
|---|---|---|
| Purpose | Periodic automatic recovery on crashes | Controlled stop, version upgrade, or rescaling |
| Creation | Flink runtime when interval is enabled | User-triggered or scheduled savepoint |
| Deletion | System-managed lifecycle | User-managed cleanup per retention |
| State | Offsets + operator state | Portable offsets + operator state across job changes |
| When used | Crash recovery | Planned upgrades, migrations, A/B testing |
| Risk | No successful checkpoint yet → lost resume state | Savepoint incompatible with modified job |

Per docs, the service retains **one system checkpoint** by default for recovery, though retention policies vary by configuration/version. **Never manually delete OSS objects holding state** or assume unlimited retention; manual savepoints continue incurring OSS storage fees until cleaned up.

### 8.4. Checkpoint Interval, Timeout, and Minimum Pause

| Parameter | Meaning | Lab Reference Baseline |
|---|---|---|
| **Checkpoint Interval** | How often Flink triggers a new checkpoint | 60 seconds |
| **Checkpoint Timeout** | Max duration allowed for one checkpoint | 10 minutes per default docs |
| **Min Pause Between Checkpoints** | Minimum quiet period after completion | 10–30 seconds |
| **Max Concurrent Checkpoints** | In-flight checkpoints if supported | Typically start at 1 |
| **State TTL** | Age limit for SQL state per policy | Based on max lateness/dedup/business retention |
| **Restart Strategy** | Retry behavior on operator/job crash | Bounded fixed-delay with backoff |

**Important:** **Configure deployment** documentation notes that **omitting a checkpoint interval may disable checkpointing**, while workspace defaults may supply global values depending on version. Always **inspect the effective deployment configuration** instead of guessing defaults from another workspace.

### 8.5. Checkpoint Trade-Offs

**Short intervals:**

- Reduce the number of records replayed after failures.
- Increase snapshot/OSS write/IO/network overhead.
- With large state, can cause backpressure and checkpoint timeouts.

**Long intervals:**

- Lower checkpoint overhead.
- Increase recovery duration and source replay volume on failures.
- Increase **sink commit/visibility latency** for checkpoint-driven connectors.

Avoid setting 1-second checkpoints everywhere. Measure actual checkpoint **duration, size, alignment, async upload**, Kafka lag, and recovery times.

### 8.6. Why Do Checkpoints Time Out?

Per Alibaba Cloud guidance updated **November 2, 2026**:

- **Sync / alignment phase:** barriers propagate through operators; **backpressure** or skewed inputs delay barrier arrival.
- **Async phase:** operators upload state to durable storage; large state or slow OSS/network throughput extends upload duration.

| Symptom | Suspected Cause | Next Step |
|---|---|---|
| High Alignment Duration | Backpressure, skew, slow sink | Inspect operator/subtask metrics |
| High Async Duration | Huge state / OSS upload bottleneck | Inspect checkpoint bytes and state layout |
| Steadily growing checkpoint size | Missing/excessive TTL, unbounded joins/windows | Inspect keys/retention and state cleanup |
| Source offset not advancing | Upstream stall or failing checkpoints | Inspect Kafka/SLS lag and checkpoint history |
| Frequent job restarts | Restart policy, SQL/connector exceptions | Inspect JM/TM logs and failed checkpoints |

**Never merely increase Checkpoint Timeout** when alignment or async durations grow unchecked. Fix bottlenecks, bound state with proper TTLs, and scale resources with evidence before raising timeouts.

### 8.7. Savepoint Before Changing Code or Parallelism

Procedure for modifying stateful streaming jobs:

1. Record current **deployment name/version, engine version, source offsets, state size**, and business KPIs.
2. Confirm the latest checkpoint succeeded and the sink has no errors.
3. **Create a savepoint** or stop-with-savepoint per console support.
4. Save the savepoint ID/location and timestamp with adequate rollback retention.
5. Review changes to **operator topology, UIDs, state types/serializers, and primary keys**.
6. Deploy the new artifact and **start from specific state/savepoint** if compatible.
7. Monitor watermarks, lag, output correctness, duplicates, and checkpoint health.
8. On failure, roll back artifact/config and restore the previous savepoint after checking state/sink consistency.

**Restoring from Latest State/Specific State** executes a **state compatibility check** per docs. If incompatibility is flagged, **never bypass warnings into production**; altering keyed state types, UIDs, or `keyBy` can render state unrestorable.

### 8.8. Stateless Starts Have Data Consequences

**Start without state / Initial Mode** discards all window, join, and deduplication state and starts from configured startup offsets. With Kafka, choosing `earliest` can replay millions of events, while `latest` skips events accumulated during downtime.

Never use stateless restarts to "clear" checkpoint errors in production without a **backfill/reconciliation plan**. Switching from stateful to stateless alters analytical results and requires explicit sign-off.

### 8.9. State TTL Affects Correctness

Suppose deduplication keeps `event_id` state for **30 days** of replay protection, yet TTL is set to **1 hour**. A duplicate arriving 2 hours later goes undetected and is counted again.

| State | Base TTL On |
|---|---|
| Deduplication event IDs | Max replay window + event retry TTL + safety margin |
| Event-time windows | Window size + allowed lateness + downstream visibility |
| Session windows | Session gap, late events, business lifecycle |
| Temporal join cache/state | Dimension consistency and validity period |
| Long-lived aggregates | Business reset/backfill policy; short TTLs may not apply |

**Overly long TTLs** bloat state; **overly short TTLs** break correctness. 2026 Flink SQL docs also warn that mini-batch aggregates can expire state differently from non-mini-batch mode; test carefully when combining mini-batching with updating sinks.

## 9. End-to-End Reliability, Duplicate Events, and Corrections

### 9.1. Four Distinct Layers of "Exactly-Once"

| Scope | Example | Guaranteed? |
|---|---|---|
| **Producer → broker** | Spring Boot writes outbox and publishes to Kafka | Depends on transactional outbox, producer config, dedup |
| **Broker → Flink source** | Kafka offsets in checkpoints | Consistent replay/recovery while offsets remain |
| **Inside Flink state** | SUM/COUNT/keyed state | Barrier-consistent when checkpointing is properly enabled |
| **Flink → external sink** | Hologres upsert, transactional Kafka sink, Paimon commit | Depends on connector/commit/replay semantics |

Claiming "Flink supports exactly-once" holds only under **specific conditions**. With an **append INSERT** sink, replaying input after a crash creates duplicate rows. With a **keyed upsert** sink, replay overwrites safely, yet aggregates remain inflated if the source emitted **duplicate business events**.

### 9.2. Scenario Lacking End-to-End Exactly-Once

~~~text
Checkpoint #100 saves Kafka offset=5000, sum=1,000,000
Flink processes offsets 5001..5010 and writes to sink
Job crashes before checkpoint #101
Restores from #100, reprocesses 5001..5010

If sink is append-only:
  Duplicate records appear for those events/windows.
If sink upserts by PK (shop_id, window_start):
  Duplicate result rows are avoided, provided values compute deterministically.
If external side effects are non-idempotent:
  Duplicate notifications or payouts can occur.
~~~

Never trigger **payment payouts** or non-idempotent actions directly inside a Flink UDF/sink without transactions, outboxes, or idempotency keys. Streaming engines do not magically make arbitrary external HTTP calls exactly-once.

### 9.3. Idempotency and Deduplication

An event carrying:

~~~text
event_id
order_id
event_type
event_time
producer_version
~~~

For retried event publications, deduplicate by **`event_id`**; for order status transitions, you may need **`order_id + state_version`**. `ROW_NUMBER() OVER(PARTITION BY event_id ...)` expresses deduplication in streaming SQL, yet requires explicit state TTL/ordering and emits update/retraction changelogs incompatible with some connectors/sinks.

~~~sql
-- Conceptual deduplication using row number, not a complete job.
SELECT *
FROM (
  SELECT event_id, order_id, event_type, event_time,
         ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY event_time ASC
         ) AS rn
  FROM kafka_orders
)
WHERE rn = 1;
~~~

**Note:** if two events share `event_id` with differing payloads or timestamps, define a conflict rule instead of blindly picking whichever arrives first. Sorting by `event_time` when timestamps can be null or identical produces nondeterministic winners; include sequence/producer offsets where needed.

### 9.4. Late Events and Reconciliation

If an `ORDER_PAID` event arrives after the watermark already emitted the 10:00 window, you need a policy:

- **Drop with metric/alert** if approximate live numbers suffice.
- **Late data side output** (DataStream) routed to a DLQ/topic for backfill.
- **Upsert corrections** to Hologres or Paimon when business allows revisions.
- **Daily reconciliation** against RDS/ledger plus correction reports for financial figures.

Never silently treat streaming window outputs as final financial truth when late arrivals, duplicates, refunds, or sink errors can occur.

### 9.5. Retries, Backoff, and Dead-Letter Queues

Transient rate-limit failures can use backoff retries. However:

- **Authentication denied** will not heal via retries.
- **Incompatible schemas** need migrations, not endless retries.
- **Malformed JSON** needs error outputs/quarantine rather than silent skipping on critical KPIs.
- **Overloaded sinks** need backpressure handling, resources, or partitioning—not bigger retry counts.
- **Poison records** repeatedly failing can trap jobs in restart loops, requiring DLQs and controlled remediation.

Connectors expose parse-error/ignore/retry options. Setting **`json.ignore-parse-errors=true`** silently **drops bad records**; if enabled in production, pair it with metrics, audits, and dead-letter capture.

## 10. Performance: Parallelism, Partitions, Skew, and Backpressure

### 10.1. Throughput Depends on More Than CU Count

Effective throughput is bounded across multiple stages:

~~~mermaid
flowchart LR
    K["Kafka partitions / source rate"] --> S["Flink source parallelism"]
    S --> T["Transform/UDF state CPU"]
    T --> A["Aggregation / shuffle"]
    A --> H["Hologres sink throughput"]
    H --> D["Dashboard visibility"]
~~~

If Kafka has only **2 partitions** while Flink source parallelism is **16**, 14 source subtasks sit idle without adding read throughput. Conversely, a slow Hologres sink exerts **backpressure** all the way up the DAG even when Kafka has plenty of partitions.

### 10.2. Parallelism and `keyBy` Distribution

**Parallelism** sets the number of parallel subtasks for an operator. Raising parallelism can:

- Increase CPU/memory/throughput when keys distribute evenly.
- Increase network shuffles, sink connections, and checkpoint state partitions.
- Increase state rescaling cost when changing subtask counts.

**Key skew** happens when one `shop_id` or `user_id` receives a disproportionate share of events. Because records sharing a key must route to the same keyed-state subtask, one hot key stalls its subtask while peers stay idle.

~~~text
Flink aggregate parallelism = 4
Subtask 0: 75% events (hot shop_id=42)
Subtask 1:  9%
Subtask 2:  8%
Subtask 3:  8%

→ Raising parallelism to 8 will not split shop_id=42 across subtasks.
~~~

You can apply **two-stage aggregation / salting** for associative operations like `SUM`/`COUNT`, followed by a final merge per shop. For `DISTINCT`, ordered sequences, session state, or complex transactions, evaluate carefully before splitting keys.

### 10.3. Backpressure Is a Symptom, Not a Root Cause

**Backpressure:** downstream consumes slower than upstream produces. Full buffers throttle upstream operators, eventually driving up Kafka lag and delaying watermarks and checkpoints.

| Observation | Suspected Bottleneck | Action |
|---|---|---|
| High source lag, low operator CPU | Kafka partitions/network/source config | Check source, ACLs, broker lag |
| Transform CPU 100%, high UDF latency | Slow parsing/UDFs/serialization | Profile, optimize UDFs, add CUs if justified |
| Single subtask at 100% | Hot key/skew | Repartition / two-stage aggregation |
| Sink busy/backpressured | Hologres/MaxCompute/OSS throttling | Check sink QPS/TPS/connections/flushing |
| High checkpoint alignment duration | Upstream/downstream backpressure | Fix bottleneck before tuning checkpoints |
| Watermark stalled despite active input | Idle partitions/out-of-order records | Check per-subtask watermarks/idle detection |
| State size growing steadily | TTL/window/join behavior | Add TTL/cleanup and review SQL |

### 10.4. CPU, Memory, and State Backends

Flink TaskManagers allocate memory across operators, network buffers, RocksDB/other state backends, JVM overhead, and serialization. **Adding heap** does not always cure large state; impact depends on state backend, checkpoint mode, managed memory, and UDF heap/native usage.

Only tune **parallelism, slots, TaskManager memory, checkpoint intervals, and state TTL** after measuring resource utilization and sink throughput. Changing `keyBy`, serializers, or operator UIDs can break state restoration; use savepoints and compatibility checks.

### 10.5. Scaling Resource Queues and Auto-Tuning

Realtime Compute provides CU allocation/resource queues and manual/automatic scaling depending on version. For steady workloads:

1. Baseline input records/s, output/s, lag, and p95 event-to-visible latency.
2. Locate backpressured operators or hot subtasks.
3. Compare CPU/memory, network, sink TPS, and state/checkpoint sizes.
4. Scale resources or parallelism **for the actual bottleneck operator** if parallelizable.
5. Re-run with the same workload and compare throughput, lag, and cost before vs. after.
6. When scaling down, check lag catch-up, restore compatibility, and SLAs.

**Do not enable auto-tuning blindly across all production jobs** without reviewing permissions, costs, state migrations, and VVR version constraints. Per docs, session clusters lack full production monitoring and auto-tuning support.

## 11. DataStream API and Patterns Beyond SQL

### 11.1. When Is Java DataStream Needed?

Flink SQL excels at relational transforms, aggregations, temporal joins, and CDC pipelines. **DataStream API** fits when you need:

- Custom **`KeyedProcessFunction`** with timers, state, and business decisions.
- Advanced **CEP** or intricate event correlation.
- Stateful deduplication with custom time/ordering rules.
- Side outputs for late events or poison records.
- Custom integrations lacking SQL connectors.

DataStream jobs are written in VVR-compatible Java/Scala, packaged as **JAR artifacts**, and deployed as JAR deployments in the console. Avoid rewriting everything in DataStream merely out of Java familiarity; DataStream shifts **state serializer, operator UID, type information, and dependency management** onto your team.

### 11.2. Java DataStream Skeleton Example

~~~java
// Illustrative conceptual skeleton, NOT a complete runnable program.
// Add imports, dependency versions, source/sink connectors, timestamps,
// checkpoint storage, and serialization when running on real VVR.
StreamExecutionEnvironment env =
    StreamExecutionEnvironment.getExecutionEnvironment();

env.enableCheckpointing(60_000L);

DataStream<OrderEvent> input = createKafkaOrderSource(env);

DataStream<OrderEvent> valid = input
    .filter(e -> e != null && e.getOrderId() != null)
    .name("validate-orders");

DataStream<OrderEvent> timed = valid
    .assignTimestampsAndWatermarks(
       WatermarkStrategy.<OrderEvent>forBoundedOutOfOrderness(
           Duration.ofSeconds(5))
         .withTimestampAssigner(
           (event, recordTimestamp) -> event.getEventEpochMillis()));

DataStream<ShopMetric> metrics = timed
    .keyBy(OrderEvent::getShopId)
    .process(new StatefulShopMetricFunction())
    .name("shop-metrics");

metrics.sinkTo(createIdempotentAnalyticSink())
       .name("analytics-sink");

env.execute("shop-streaming-metrics");
~~~

This is **Java-like pseudocode**; helpers `createKafkaOrderSource`, `StatefulShopMetricFunction`, and `createIdempotentAnalyticSink` are undefined. Do not copy-run verbatim. In production:

1. Match Flink/VVR-supported Java versions and connector JARs.
2. Assign **stable operator UIDs** before generating production state to preserve savepoint compatibility.
3. Manage **`KeyedState`/`ValueState`/`MapState`** with compatible serializers.
4. Configure allowed lateness/side outputs as required rather than relying on watermarks alone.
5. Avoid synchronous slow RDS/OSS HTTP calls inside operator hot paths whenever possible.
6. Use genuinely checkpointed/idempotent sinks rather than trusting a method name.

### 11.3. Deduplicating with Keyed State

Pattern for `event_id` deduplication:

~~~text
Incoming event e(event_id, order_id, event_time)
  1. keyed state lookup event_id
  2. If unseen: emit and mark seen
  3. If seen: increment duplicate_count metric, drop
  4. Register timer/TTL sized to replay window
~~~

Note: **keyed state read/write consistency** inside one operator does not make an external sink automatically exactly-once. If an event recurs with the same `event_id` yet altered payload, implement conflict handling and auditing.

### 11.4. Keep UDFs Pure and Control Side Effects

SQL UDFs and Java map/filter functions should ideally be **deterministic**:

- Identical input + reference data version yields identical output.
- Never send emails, charge money, or call non-idempotent external APIs inside `map()`.
- Avoid relying arbitrarily on wall-clock time if deterministic replay is needed.
- Avoid global mutable state, thread-safety bugs, and hidden network calls.
- Log error codes/request IDs without printing raw PII or tokens.

**Checkpointed replays** reprocess the same records; side effects inside UDFs will re-execute. To send notifications, emit events to a retrying/idempotent broker or sink handled by dedicated downstream workers.

## 12. VPC, RAM, Secrets, and Data Governance

### 12.1. Get Network Setup Right at Workspace Creation

Per **Create workspace** on Alibaba Cloud 2026:

- Pick a **Region** close to data sources/sinks to minimize latency and cross-region transfer.
- Select the **VPC** required by connectors; workspaces bind a VPC **that cannot be changed directly after activation** per documented procedures.
- Select **vSwitches**—optionally across two AZs for cross-zone deployments.
- Ensure sufficient **private IP capacity** and routing for Flink workers.
- If sources/sinks live in **other VPCs**, plan supported cross-VPC connectivity; workspaces do not automatically traverse VPCs.

~~~mermaid
flowchart TB
    subgraph VPC["Analytics VPC"]
      FLINK["Flink Workspace vSwitch AZ A/B"]
      SLS["SLS endpoint"]
      KAFKA["Kafka VPC endpoint"]
      HOLO["Hologres VPC endpoint"]
    end
    FLINK --> KAFKA
    FLINK --> SLS
    FLINK --> HOLO
    RDS["RDS MySQL private endpoint"] -->|"VPC network reachability"| FLINK
    FLINK --> OSS["OSS private endpoint / state storage"]
~~~

For **MySQL Catalogs** in Flink docs, the feature requires the Flink workspace and MySQL instance to be in the **same VPC**. Never assume CEN alone enables every catalog or CDC connector if feature docs mandate same-VPC; verify connector/mode routes and endpoints.

### 12.2. Pre-Deployment Network Checklist

| Component | Must Verify |
|---|---|
| **Flink workspace** | Region, VPC, vSwitches, AZs, IP capacity, target namespace |
| **Kafka** | Broker private endpoints, TLS/SASL, ACL/topic permissions |
| **RDS MySQL** | Private endpoint, port, IP whitelist/security groups, binlog/CDC grants |
| **Hologres** | VPC endpoint, DB user, table grants, PK schema, and TPS |
| **SLS** | Project/Logstore Region, account/RAM policies, read cursors |
| **OSS** | Bound workspace bucket, artifact/state paths, RAM access |
| **Cross-account access** | Role trust/authorization/namespace permissions |
| **DNS/time** | Resolvers, TLS hostnames, timezone/event timestamps |

**Never open public RDS/Kafka/Hologres endpoints to "fix" timeouts quickly.** Networking issues should be solved via VPCs, routes, whitelists, DNS/TLS, or credentials—not by tearing down perimeter security.

### 12.3. RAM Permissions and Data Permissions Are Two Layers

**RAM/namespace permissions** govern who can create workspaces, manage artifacts, deploy/start/stop jobs, and read logs. **Database credentials/OSS/SLS/Kafka ACLs** govern which data a running job can read or write.

| Actor | Appropriate Permissions | Avoid |
|---|---|---|
| Flink dev developer | Edit SQL drafts, debug, deploy in dev | Stopping prod jobs or reading prod secrets |
| Production operator | Start/stop/recover prod per approval | Unneeded RDS root or OSS full admin |
| Flink job runtime | Scoped topic/source read, sink/OSS state write | Account-wide admin |
| DBA | Manage RDS CDC user, Hologres tables/privileges | Sharing master password for Flink jobs |
| Security/Compliance | Controlled metadata/log/audit access | Exposing PII in logs |

In multi-team workspaces, configure namespace-level permissions, namespace-to-resource-queue quotas, and action auditing. **Namespaces are administrative boundaries; they do not automatically replace network or data isolation.**

### 12.4. Secrets and Configuration Variables

In Flink SQL/YAML:

- Use console-supported **managed variables/secret variables** and variable substitution per docs.
- Never commit AccessKeys, Kafka SASL passwords, or RDS/Hologres passwords into SQL or JARs.
- Separate dev and prod parameters/aliases; never copy production passwords into dev.
- Log sanitized connection IDs/endpoints rather than full URLs containing credentials.
- Rotate passwords, AKs, or STS roles on schedule and test running job recovery after rotation.
- Audit who can view/edit job configurations, since connector options may expose sensitive metadata.

**Referencing a secret variable in SQL does not automatically grant database permissions.** Proper grants/roles must still exist at the source and sink.

### 12.5. Data Governance, PII, and Retention

Before streaming logs or orders into analytics:

1. Extract only fields needed for reporting; **minimize PII** (emails, phone numbers, addresses).
2. Document schemas, versions, currencies, units, and UTC conventions.
3. Define what persists in Raw/Silver/Gold and set retention policies.
4. Mask/tokenize user IDs when dashboards do not need real identities.
5. Restrict Hologres/MaxCompute/Paimon table permissions per team.
6. Support **right-to-delete/correction** end-to-end from source to sink so late updates reach serving tables.
7. Never send raw payloads containing AccessKeys, session cookies, or Bearer tokens to Print logs.

**Use the Print connector strictly for debugging** because it writes rows to TaskManager logs visible to multiple operators. With real environments, sanitize fields or use synthetic data.

### 12.6. Multi-Zone HA and Cross-Region DR

Workspaces may support **cross-zone deployment** depending on service and Region, yet that **does not provide cross-Region DR**. Pipeline DR requires checking:

- Where Kafka topics, binlog retention, and OSS state/checkpoints reside.
- Workspace availability and compatible connector versions in the DR Region.
- Whether savepoints/checkpoints and endpoints remain accessible during failover restores.
- Target replication/availability for Hologres/MaxCompute.
- Exactly-once/idempotency when failing over consumer groups or sinks.
- DNS/service routing and cross-region transfer costs.

Do not call a standby job running in Region B a complete DR setup if input offsets, state, and sinks still exist only in Region A.

## 13. Production Observability, Alerting, and Runbooks

### 13.1. A Running Job Is Not Always Healthy

A job can stay **Running** while:

- Kafka lag climbs because the sink is slow.
- Watermarks stall due to an idle source partition.
- Checkpoints fail continuously without killing operators yet.
- Hologres rate-limits writes, breaking freshness SLOs.
- A new schema causes the parser to drop an event type.
- Aggregations double-count orders or miss refund logic.

Monitoring must combine **technical metrics and business metrics** alongside **freshness** alerts.

### 13.2. Minimum Dashboard

| Group | Metric | Purpose |
|---|---|---|
| Job availability | Running/Restarting/Failed; restarts | Detects crashed or crash-looping jobs |
| Source freshness | Kafka/SLS backlog, lag by partition | Measures ability to keep up |
| Dataflow throughput | `numRecordsIn/Out`, bytes in/out | Pinpoints bottlenecked operators |
| Operator health | `busy`/`idle`/`backpressure` time, CPU | Separates CPU-bound, idle, and blocked stages |
| Watermarks | Low Watermark, per-subtask watermarks | Predicts whether windows can finalize |
| State | State size, keyed state count, RocksDB/native pressure | Spots unbounded TTL/joins/dedup |
| Checkpoints | `lastCheckpointDuration`, `lastCheckpointSize`, failures | Verifies recoverability |
| Sink | Hologres write TPS/errors, Paimon commit time | Ensures outputs persist |
| Data quality | Invalid records, duplicate event IDs, null/unknown types | Catches silent data drops |
| Business | Revenue per minute, order count vs. RDS watermark | Catches logic errors on healthy infra |
| Cost | CUs allocated/consumed, source/sink/OSS charges | Prevents runaway scaling |

Per Alibaba Cloud **Monitoring and Alerting Best Practices 2026**, alert on **job restarts**, **checkpoint failures**, input/output anomalies, and backlogs. Base thresholds on traffic baselines rather than universal constants.

### 13.3. Actionable Alerts

| Example Condition | Severity | Recipient | Action |
|---|---|---|---|
| Job FAILED or crash-looping | P0/P1 | Data on-call | Inspect JM/TM exceptions, rollback/restore |
| No successful checkpoint across cycles | P0/P1 | Flink operator | Inspect backpressure, storage/state |
| Kafka lag climbing for 15 min | P1/P2 | Data + Kafka team | Inspect brokers, source, downstream |
| Watermark stalled 10 min with active input | P1/P2 | Data pipeline owner | Check idle partitions and event timestamps |
| Hologres write errors/429 over threshold | P1 | DBA + data owner | Throttle, tune batch/flush, scale capacity |
| Schema validation errors spike | P1/P2 | Producer + data owner | Quarantine, fix mapping, never ignore silently |
| Business sales diverge from ledger | P0 if financial | Data quality + finance | Halt bad publication, reconcile |
| Checkpoint OSS storage near quota | P2 | Platform | Clean up per ownership and retention |

**Do not treat zero records as an automatic incident** during closed store hours or valid quiet periods. Apply **time-of-day and calendar expectations** to separate legitimate idle periods from ingestion outages.

### 13.4. Operator Metrics and Flink Web UI

Per Flink UI docs, under **O&M → Deployments → Job Details → Logs / Checkpoints / Metrics**, you can inspect:

- **Job graph** and operator links.
- Per-operator/subtask **Busy/Idle/Backpressured** percentages.
- **Source lag/bytes/records** by connector.
- **Watermarks** per subtask.
- **Checkpoint History**, sizes, and sync/async/alignment durations.
- **JobManager/TaskManager logs**, exceptions, and restart counts.

Metric names and paths vary across VVR versions and connectors. Never treat low raw machine CPU as proof of no backpressure; a sink waiting on network/DB locks shows low CPU yet high latency.

### 13.5. Three Latency Timelines to Measure

~~~text
Business event time = 10:00:00
Kafka append time   = 10:00:01
Flink processing    = 10:00:04
Hologres visible    = 10:00:06
Dashboard refresh   = 10:00:10

Ingestion latency       = 1 s
Processing+sink latency = 5 s
Event-to-visible        = 6 s
User-view freshness     = 10 s
~~~

Values are **hypothetical**. Align UTC/clock synchronization and exact measurement points. Low Flink processing latency **does not guarantee timely dashboards** if Hologres, query caches, or dashboard refreshes lag.

### 13.6. Checkpoint Failure Runbook

1. Record job state, failed checkpoint count, and timestamp of the last successful checkpoint.
2. Open **Checkpoint History** and inspect End-to-End, Sync, Async, and Alignment durations.
3. If **Alignment is high**, investigate operator backpressure, skew, or slow sinks.
4. If **Async is high**, inspect state bytes, OSS upload latency, and network/bandwidth.
5. If state grows steadily, review TTLs, windows, joins, and data skew.
6. If object storage returns permission denied, fix RAM/OSS grants instead of adding CPU.
7. After mitigation, confirm several consecutive successful checkpoints, lag catch-up, and sink accuracy.
8. Document rollback/rescale details and restore points from the last good state.

Never delete active checkpoints or savepoints just to "free disk" without a backup/recovery plan.

### 13.7. Schema Break Runbook

Suppose a producer switches **`amount`** from a DECIMAL string to an object:

~~~json
{
  "event_id": "evt-002",
  "amount": {"value": 250000, "currency": "VND"}
}
~~~

If Flink declares **`amount DECIMAL(18,2)`**, parsing fails or yields nulls depending on connector options. Procedure:

1. Identify parse failure counts, timestamps, and topic partitions.
2. Capture a few **PII-redacted** sample payloads.
3. Verify whether the change was versioned and approved in the producer contract.
4. Update SQL schema/UDFs or apply schema registry compatibility.
5. Take a savepoint if needed, canary-deploy in dev, and test backfill.
6. Reprocess failed data within retention—never ignore silently.
7. Update schema ownership/SLOs and write a postmortem.

### 13.8. Analytics Correctness Runbook

During a flash sale hour, the dashboard reports **1,000 paid orders**, whereas RDS shows **980**:

- Were duplicate events or replays processed?
- Were CANCELLED/REFUNDED orders counted?
- Did event time vs. processing time shift windows?
- Were late events dropped past watermarks?
- Did another Kafka topic feed into the same sink?
- Is the sink using a proper upsert key or appending duplicate window rows?
- Are currency/shop/timezone filters misaligned?

Never "fix numbers" by wiping the Hologres table and blindly replaying. Determine **exact scope, source of truth, idempotent reprocessing steps, BI impact, and cost** first.

## 14. Compute Units, Billing, and Capacity Planning

### 14.1. What Does Compute Unit (CU) Mean?

Per **Flink Billable Items (19/08/2026)**, **1 CU** corresponds to the nominal unit:

**1 CPU core + 4 GiB memory + 20 GB local storage**.

Local storage primarily holds logs and checkpoint-related local scratch data; **durable state/checkpoints/savepoints** use service-managed storage—20 GB local disk does not hold all durable state.

Vendor reference benchmarks:

| Workload Type | Reference Throughput per 1 CU |
|---|---|
| Simple filtering/cleaning stream | Roughly **40,000–55,000 records/s** |
| Complex aggregations/UDFs | Roughly **5,000–10,000 records/s** |

**These are internal vendor benchmarks under specific assumptions**, excluding Kafka/RDS/Hologres performance and large event payloads. Never divide an event rate by 55,000 to promise production CU sizing.

### 14.2. Two Workspace Cost Categories

| Billable Item | Components | Notes |
|---|---|---|
| **Management resources** | Development console, workspace components | Documentation cites **around 2 CU/workspace** |
| **Computing resources** | CUs executing Flink deployments | Job count, parallelism, resources, billing model |
| **OSS state/artifacts** | Checkpoints, savepoints, JAR/Python, data lake | Separate storage/requests/retention fees |
| **Kafka/SLS/Hologres/MaxCompute/RDS** | Source and sink services | Separate compute/storage/network billing |
| **Cross-zone/cross-region network** | HA/DR/network routes | Verify transfer and architecture pricing |
| **Logs/monitoring** | SLS/ARMS/alerts where used | Retention/query/ingest fees |

**Important:** A pay-as-you-go workspace may **still incur management resource charges even when zero deployments are running**. Per 2026 Alibaba Cloud billing FAQs, stopping **all workspace charges** usually requires **releasing the workspace** properly, not merely stopping SQL jobs. Releasing destroys deployment metadata and requires ownership sign-off.

### 14.3. Subscription, Pay-as-You-Go, and Hybrid

| Model | When Suitable | Trade-Offs |
|---|---|---|
| **Subscription** | Continuously running prod jobs with stable capacity | Upfront CUs; risk paying for idle capacity |
| **Pay-as-you-go** | Labs, tests, fluctuating demand | Must manage idle management fees and capacity availability |
| **Hybrid billing** | Stable baseline + burst peaks | Must manage baseline/elastic ceilings and version support |

Per docs, **pay-as-you-go** jobs may require provisioning fresh physical resources on start/restart; if a Region/AZ faces capacity constraints, startup can be delayed. For SLO-sensitive systems, factor capacity guarantees alongside unit price.

### 14.4. Preliminary CU Formula

Given required **CPU cores** and **memory GiB** under standard allocation rules, estimate:

\[
\text{CU} \approx \max\left(
\lceil \text{CPU cores} \rceil,\;
\left\lceil \frac{\text{memory GiB}}{4} \right\rceil
\right).
\]

Example job/queue needing **8 CPU cores and 24 GiB RAM**:

\[
\text{CU} \approx \max(8,\lceil24/4\rceil)=8.
\]

**Note:** this is a documentation resource-conversion model, **not a substitute for exact workspace booking/CU allocation rules**, resource queues, session clusters, or billing plans. Management and external service fees still apply.

### 14.5. Total Cost Model

\[
\begin{aligned}
C_{\text{total}} &= C_{\text{management}}
 + C_{\text{Flink compute}}\\
&\quad + C_{\text{OSS state}} + C_{\text{Kafka/SLS}}\\
&\quad + C_{\text{Hologres/MaxCompute/RDS}} + C_{\text{network}}.
\end{aligned}
\]

Do not assign fixed USD/CU rates across Regions because prices vary by Region, cross-zone setup, architecture, subscription discounts, and purchase date. Evaluate **cost per million valid events** or **cost per business metric** alongside latency/SLOs rather than CU cost alone.

### 14.6. Throughput-Based CU Estimates: Avoiding Benchmark Traps

Suppose a stream handles **100,000 events/s** with complex aggregations:

~~~text
Vendor reference benchmark: 5k–10k records/s/CU (internal processing only)
Naive estimate:        100000 / 10000 = 10 CU
Conservative estimate: 100000 / 5000  = 20 CU
~~~

**This is not final production sizing.** Also factor in:

- Serialization/JSON parsing overhead and payload sizes.
- Kafka partitions, watermark skew, and state sizes.
- Source read quotas and Hologres sink TPS limits.
- Checkpoint/savepoint overhead, late data, and dedup TTLs.
- Burst headroom, multi-zone design, and restart/recovery catch-up capacity.
- Actual CPU, memory, latency, and cost measured under load testing.

In real environments, **operator profiles and bottlenecks** dictate whether to add CUs or fix SQL, partitioning, or sinks. A sink-bound job rarely speeds up significantly from extra Flink CUs.

### 14.7. Cost Guardrails

1. Tag workspaces/jobs with **`owner, project, environment, costcenter`**.
2. Separate dev/prod via resource queues with enforced quotas.
3. Configure Budget/Cost Management alerts across Flink, OSS, Kafka, and Hologres.
4. Clean up verified obsolete artifacts and savepoints.
5. Limit print/debug logs and keep raw PII out of logs.
6. Stop lab jobs after testing and verify whether **workspace management fees continue**.
7. Release lab workspaces only after confirming ownership and ensuring no colleagues' jobs remain.
8. Compare subscription vs. pay-as-you-go/hybrid using hourly/monthly traffic profiles and recovery plans.

## 15. Symptom-Based Troubleshooting

| Symptom | Suspected Cause | Verification Step |
|---|---|---|
| SQL draft deployed successfully yet no data | Job never Started, or checking wrong TM for Print logs | Deployment status, TaskManager logs |
| Job stuck Pending | Insufficient resource queue/CU quota | Resource queues, billing/capacity |
| Kafka connector timeout | VPC, broker endpoints, ACLs, SASL/TLS | Network reachability, Kafka auth logs |
| No data with `group-offsets` | Consumer group offset already at end or empty topic | Kafka consumer group, startup policy |
| Restarts replay from start | Stateless start, group/offset changed | State recovery mode, Kafka connector config |
| Kafka offset expired | Retention shorter than outage duration | Broker retention, reset policy, backfill |
| CDC fails reading RDS | VPC, whitelist, grants, binlog disabled | MySQL CDC permissions/instance logs |
| CDC snapshot drags on | RDS query/PK/snapshot chunking and CUs | CDC progress, RDS performance |
| Job crashes on RDS schema change | Incompatible DDL/fields/serializers | Source/sink schemas, migration plan |
| Watermark stalls | Idle source partition / old timestamps | Per-subtask watermarks, source idleness |
| Window produces no output | Window still open, slow watermark | Watermark vs. window end |
| Very late event omitted | Watermark already closed window | Late-data policy, correction/backfill |
| Hologres returns write errors | PK/schema grants, QPS/TPS/connections | Sink logs, Hologres monitoring |
| Hologres shows multiple rows per window | Append vs. upsert, wrong PK | Physical PK, Flink NOT ENFORCED, sink mode |
| Revenue higher than RDS ledger | Duplicate events, replays, wrong status filter | Event ID dedup, filters, replay plan |
| Checkpoint timeout | Backpressure, large state / OSS upload | Alignment/Async durations, state size |
| Savepoint fails to restore | Operator UID/serializer/graph mismatch | State compatibility check |
| Rising memory/CPU over time | Wrong state TTL or unbounded join | Keyed state counts, TTL |
| One subtask 100%, peers idle | Hot key/partition skew | Key distribution, subtask metrics |
| Increasing CUs does not reduce lag | Sink/broker bottleneck | Sink TPS/latency, Kafka partition count |
| Job Running yet output stale | Watermark, sink buffering, dashboard refresh | End-to-end freshness timeline |
| Job fails after VVR upgrade | Incompatible connector API/options | Release notes, connector matrix |
| Debug logs expose PII/secrets | Misconfigured Print/raw logging | Redaction, permissions, log retention |
| Jobs stopped yet workspace still billed | ~2 CU management and active resources | Billing, active workspace, owner |

### 15.1. Hop-by-Hop Diagnostic Sequence

~~~mermaid
flowchart TD
    ERR["Dashboard stale / wrong KPI"] --> SRC{"Are source events arriving?"}
    SRC -- "No" --> BROKER["Kafka/SLS/RDS CDC/network"]
    SRC -- "Yes" --> LAG{"Are source lag/backpressure rising?"}
    LAG -- "Yes" --> PERF["Partitions, parallelism, skew, sink bottleneck"]
    LAG -- "No" --> W{"Are watermarks/windows closing properly?"}
    W -- "No" --> TIME["Event time, idle partitions, late events"]
    W -- "Yes" --> ST{"State/checkpoints/sink OK?"}
    ST -- "No" --> REC["Checkpoint history, state, Hologres sink"]
    ST -- "Yes" --> BIZ["Schema, dedup, refund rules, ledger reconciliation"]
~~~

### 15.2. Isolating Source vs. Sink

**If Kafka lag rises while Flink source records/s drops:** check consumer lag, broker quotas, auth, partitions, and backpressure. The source is rarely the bottleneck when downstream backpressure throttles it.

**If Kafka lag is healthy yet Hologres data stays unchanged:** check window watermarks, sink flush/commits, write errors, and dashboard refreshes. A job can process inputs steadily yet emit no final window results if watermarks stall.

**If Flink emits outputs yet BI misses rows:** inspect physical schemas/partitions/PKs and dashboard query filters/timezones. Never conclude from Flink sink metrics alone that BI tables are accurate.

### 15.3. Anti-Patterns to Avoid

- Raising parallelism endlessly on a 2-partition Kafka topic.
- Setting a 1-hour watermark delay to never miss events on a real-time dashboard.
- Disabling checkpoints for speed without accepting data loss/replay impacts.
- Setting state TTL so low that deduplication stops catching duplicates.
- Using Initial start after crashes to get the job Running again without reconciling replays/gaps.
- Leaving the Print connector or raw customer JSON logs enabled in production.
- Adding CUs when a Hologres sink is TPS-throttled or RDS lacks indexes.
- Opening public MySQL/Kafka endpoints or granting RAM FullAccess to silence connector errors.
- Skipping savepoints before modifying operator UIDs or engine versions.

## 16. Comprehensive Lab: Per-Minute Revenue Pipeline

### 16.1. Business Requirements

An e-commerce team wants a near-real-time dashboard showing:

- **`ORDER_PAID`** per minute by **`shop_id`**.
- **Gross VND revenue** from paid events.
- Updated within **10–30 seconds** of event occurrence at baseline, subject to watermark window closure.
- No double-counting of **`event_id`**, keeping **`ORDER_REFUNDED`** separate from gross revenue.
- A **reconciliation** path against the RDS MySQL ledger/orders table.
- Alarms for Kafka lag, Flink failures, or Hologres write errors.
- Resources strictly scoped to a lab account/namespace with an owner and budget.

**SLOs, traffic rates, and schemas are educational**, not Alibaba Cloud performance guarantees. Design docs and simulated metrics are acceptable if no live account is provisioned. Operate strictly in a lab environment—never touch production databases or orders.

### 16.2. Three Lab Tiers

| Tier | Source | Sink | Goal |
|---|---|---|---|
| **A – No external source/sink** | Datagen | Print | Master Flink SQL, windows, deployments |
| **B – Event streaming** | Lab Kafka topic | Lab Hologres or Print | Event time, watermarks, lag, upserts, checkpoints |
| **C – CDC analytics** | Lab RDS MySQL | Lab Paimon/Hologres | Snapshot+binlog, schema evolution, state recovery |

Complete Tier A first because it needs only a workspace. Tiers B and C incur Kafka, RDS, Hologres, OSS, RAM, and network fees; **never spin up paid resources without authorization**.

### 16.3. Task A — Design Architecture and Permissions

Diagram:

~~~mermaid
flowchart TB
    BROWSER["Orders / Checkout API"] --> OUT["RDS outbox producer"]
    OUT --> KAFKA["Kafka topic: shop-order-events"]
    RDS["RDS MySQL orders"] --> CDC["CDC alternative / reconciliation"]
    KAFKA --> FLINK["Flink Workspace / prod queue"]
    FLINK --> HOLO["Hologres sales_by_minute"]
    FLINK --> LAKE["Paimon / OSS raw/corrections"]
    HOLO --> BI["Dashboard"]
    CDC --> LAKE
    FLINK --> STATE["Checkpoint/Savepoint OSS"]
    FLINK --> MON["CloudMonitor / alerts"]
~~~

Document decisions in a table:

| Decision | Reference Lab Choice | Rationale |
|---|---|---|
| Region | Same Region as Kafka, RDS, Hologres | Cuts latency/egress |
| VPC/vSwitch | Same VPC, private endpoints | Reachability/security |
| Workspace | Pay-as-you-go for lab use | Quick setup, note management fees |
| Namespace | `shop-analytics-dev` | Isolates permissions/quotas |
| Engine | VVR Recommended/Stable | Connector/SQL compatibility |
| SQL source | Kafka or Datagen in Tier A | Reproducible/replayable |
| Event schema | `event_id, order_id, shop_id, status, amount, event_time` | Dedup/consistency |
| Watermark | Event time − 5s lab | Tolerates minor jitter |
| Window | TUMBLE 1 minute | Per-minute metric |
| Sink | Hologres upsert by `shop_id/window_start` | Near-real-time dashboard |
| State | Checkpoint 60s, savepoint pre-upgrade | Recovery and rollback |
| Budget | CU cap + alerts | Cost control |

**Never treat Kafka consumer group names as security boundaries**; enforce Kafka ACLs, network reachability, and credentials.

### 16.4. Task B — Create Workspace and Verify Costs

1. Open the **Realtime Compute for Apache Flink console**.
2. Choose a Region; record Region/AZ, VPC, and vSwitches.
3. Choose a billing model per budget and review management/compute fees.
4. Create a lab namespace/resource queue with small CUs sufficient for a window job.
5. Apply `owner/project/environment` tags and set a Budget alert.
6. Verify RAM namespace permissions and OSS artifact/state paths.
7. Record **workspace ID**, queue, VVR engine version, and CU allocation.

**Stop before provisioning** if the workspace VPC is wrong or cannot reach lab Kafka/RDS; docs specify VPC binding at workspace activation.

### 16.5. Task C — Run Datagen → Print SQL

Use the SQL from **Section 5** matching a compatible VVR version:

1. **Create SQL draft** under a fresh name.
2. Validate syntax, DDL, and computed columns.
3. **Deploy** to the lab resource queue and **Start Initial Mode**.
4. Locate Print rows inside TaskManager logs.
5. Reconcile 1-minute row counts and total amounts against synthetic inputs.
6. Inspect Source/Sink records in/out and watermarks (note processing-time window watermark behavior differs from event time).
7. Stop the job once verified and record resource usage.

Explicitly note in your output: **Flink SQL draft ≠ running deployment**, and Print sink logs ≠ persisted Hologres data.

### 16.6. Task D — Configure Lab Kafka Events

If a lab Kafka cluster is available, create topic **`shop-order-events-lab`** with authorized partitions (e.g., 3). Produce a controlled dataset:

| event_id | order_id | shop_id | event_type | amount | event_time_text |
|---|---|---|---|---|---|
| e001 | 101 | 42 | ORDER_PAID | 250000 | 10:00:10 |
| e002 | 102 | 42 | ORDER_PAID | 180000 | 10:00:30 |
| e003 | 103 | 43 | ORDER_PAID | 400000 | 10:00:45 |
| e004 | 104 | 42 | ORDER_REFUNDED | 50000 | 10:00:50 |
| e002 | 102 | 42 | ORDER_PAID | 180000 | 10:00:30 |

**`e002` is deliberately duplicated** to test deduplication; **`e004` is a refund** and excluded from gross revenue. Shortened timestamps are illustrative; real payloads include full date+time/UTC per schema contract.

Expected **gross paid** totals with proper deduplication:

~~~text
shop_id 42, minute 10:00 → 2 unique paid events
gross amount = 250000 + 180000 = 430000 VND

shop_id 43, minute 10:00 → 1 unique paid event
gross amount = 400000 VND

Refund 50000 VND is tracked separately; never added into gross.
~~~

**Running the simple aggregation SQL from Section 6 without deduplication will double-count `e002`**; your lab must catch that discrepancy and implement deduplication.

### 16.7. Task E — Testing Event Time and Late Arrivals

1. Run Kafka source SQL with **`WATERMARK - 5 SECOND`**.
2. Send initial events in business-time order.
3. Send an additional event timestamped `10:00:20` **after the system has processed `10:01:30`**.
4. Observe whether it is included or treated as late based on the **actual watermark**.
5. Adjust the watermark strategy in the lab and measure time-to-finalization vs. result changes.
6. Design a **correction/backfill** mechanism for overly late events.
7. Document the **freshness vs. completeness** trade-off.

**Never assume an event is late purely by wall-clock delay.** Determining lateness depends on whether the watermark has passed the event-time window boundary under your connector/SQL semantics.

### 16.8. Task F — Writing to Hologres by Primary Key

If authorized to create a lab Hologres table:

1. Create physical table **`shop_sales_1m_lab`** with the matching primary key.
2. Create the Flink Hologres sink table matching schema and PK.
3. Intentionally feed duplicate events from a source to expose issues.
4. Add deduplication by `event_id`/unique business event identity.
5. Rerun and compare Hologres rows against business totals.
6. Contrast **append rows vs. upserts** and conflict semantics.
7. Verify dashboard queries read only finalized/corrected metrics appropriately.

Example SQL to inspect Hologres results:

~~~sql
-- Reference only; replace schema/table per your physical Hologres lab.
SELECT shop_id, window_start, window_end,
       order_count, total_amount
FROM shop_sales_1m_lab
WHERE window_start >= TIMESTAMP '2026-11-29 10:00:00'
  AND window_start < TIMESTAMP '2026-11-29 11:00:00'
ORDER BY shop_id, window_start;
~~~

Never run full scans on a production Hologres account just to verify one window. Scope ranges/partitions and use authorized owners.

### 16.9. Task G — Checkpoints, State, and Restarts

1. Enable **Checkpoint Interval = 60s** or a comparable lab value.
2. Wait for **at least one successful checkpoint**; record its ID, offsets, and state size.
3. When authorized, stop and restart the job from **Latest State** without changing SQL logic.
4. Record source offsets before/after, replayed event counts, and sink rows.
5. Trigger a **manual savepoint**, recording metadata and a cleanup plan.
6. Modify a **state-compatible setting** and start from the savepoint.
7. Compare against **Initial/Stateless start** on a separate test table, observing replay or data loss.
8. Document how duplicate rows or missing windows are detected.

**Do not intentionally kill TaskManagers** on the managed service. Stopping/restarting from state via the console suffices for basic recovery drills; live failure injection belongs strictly in approved isolated labs.

### 16.10. Task H — CDC Snapshot + Binlog on Lab RDS

If a lab RDS with CDC permissions is available:

1. Create **`shop.orders_lab`** with a primary key and a few dozen synthetic rows.
2. Enable/verify binlog retention and user permissions.
3. Create a VVR-supported MySQL CDC SQL source or YAML ingestion job.
4. Run the initial snapshot and record historical rows read.
5. Execute INSERT/UPDATE/DELETE operations and verify changelogs in the Hologres/Paimon sink.
6. Stop and restart from checkpoint, confirming no missed or double-applied changes.
7. Simulate an approved `ADD` nullable column DDL and observe compatibility.
8. Monitor RDS CPU/QPS during snapshot and throttle resources to protect OLTP.

**Never use root or production RDS to learn CDC**; use a lab DB, minimal grants, and pre-DDL backups.

### 16.11. Task I — Backpressure and Capacity

1. In the lab, throttle a simulated sink or raise Datagen `rows-per-second` within safe limits.
2. Monitor **records in/out, busy, backpressured, watermarks, and checkpoint duration**.
3. Identify the bottlenecked operator/subtask.
4. Raise parallelism/capacity within budget and re-measure.
5. If a Kafka topic has few partitions, explain why increasing source parallelism does not help.
6. If one `shop_id` is hot, explain two-stage aggregation and state implications.
7. Record **cost/CU and p95 freshness** before vs. after.

**Never generate traffic storms against production Kafka or Hologres.** Analyzing simulated metrics is fine if no live lab exists.

### 16.12. Task J — Alerting and DR Review

Configure or design alerts for:

- Job Failed/restarts.
- Consecutive checkpoint failures.
- Kafka/SLS lag over threshold.
- Stalled watermarks while events continue arriving.
- Hologres write failures.
- Business reconciliation discrepancies.
- Workspace budget overruns.

Write a runbook for a **15-minute Kafka outage**: once the broker recovers, is retention sufficient, do offsets/state remain valid, can Flink catch up, and will late events distort windows? Next, design a **Region disaster scenario** covering the Flink workspace, Kafka, Hologres, OSS state, and a single-source-of-truth policy.

### 16.13. Task K — Costing and Cleanup

Fill out the cost table:

| Item | Qty | Unit | Price Source | Estimated Cost |
|---|---|---|---|---|
| Workspace management | ~2 | CU | Billing region | Fill in |
| Flink compute | Per allocation/usage | CU-hours or CU-months | Billing plan | Fill in |
| Kafka | Topics/partitions/storage/traffic | Per broker plan | Kafka bill | Fill in |
| Hologres | Compute/storage | Per tier | Hologres bill | Fill in |
| OSS | State/savepoints/artifacts | GB-month/requests | OSS bill | Fill in |
| SLS/monitoring | Data ingest/retention | Per service | SLS bill | Fill in |
| Network | Cross-zone/Region | GB transfer | Network bill | Fill in |

**Never delete workspaces or state sets owned by others.** Post-lab cleanup:

1. Stop lab deployments and confirm they are halted.
2. Check whether any lab savepoints/artifacts/outputs are still needed for reports/rollbacks.
3. Verify pay-as-you-go workspaces **still incur management fees** until released.
4. Release only **your authorized lab workspace**; note this wipes deployment metadata.
5. Confirm account billing returns to expected baselines and complete the cleanup checklist.

### 16.14. Deliverables

| Deliverable | Acceptance Criteria |
|---|---|
| **Architecture diagram** | Covers sources, Flink workspace, sinks, OSS state, monitoring |
| **Flink SQL** | Validated source/window/print sink or equivalent |
| **Event-time analysis** | Explains timestamps, watermarks, and late events |
| **Data correctness** | Event ID dedup, refund policy, RDS reconciliation |
| **State recovery** | Covers checkpoints/savepoints and start modes |
| **Sink semantics** | Distinguishes append/changelog/upsert/transactional |
| **Capacity plan** | Evidenced CU/parallelism/partition/bottleneck sizing |
| **Security review** | VPC, IAM/database grants, TLS, secrets, PII |
| **Monitoring** | Job failures, lag, watermarks, checkpoints, business KPIs |
| **Cost plan** | Separates management vs. compute plus source/sink costs |
| **Rollback/cleanup** | Savepoint compatibility, ownership, retention |

A strong report **separates assumptions, measured figures, and unverified conditions** rather than presenting vendor benchmarks as your own system's results.

## 17. Common Streaming Pipeline Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating Flink as a transactional RDS DB | Lacks authoritative transaction storage | Keep RDS/ledger as source of truth; Flink processes streams |
| Using processing time for business order minutes | Windows skew during Kafka lag | Use event time + watermarks |
| Setting watermark delay arbitrarily short | Drops/misses late events | Measure real event lateness distributions |
| Setting watermark delay overly long | Dashboards close slowly, state balloons | Balance freshness vs. completeness trade-off |
| Treating watermarks as timeouts | Broken triggering designs | Monitor per-subtask watermarks |
| Ignoring idle Kafka partitions | Watermarks can stall | Enable idle detection per connector/version |
| Assuming `ORDER_PAID` events are always unique | Double-counted revenue | Deduplicate by Event ID / Transaction ID |
| Counting every CDC `UPDATE` as a new order | Overcounting | Model changelogs and latest state |
| Summing mixed currencies unnormalized | Nonsensical revenue totals | Currency contracts and FX conversion |
| Using `DOUBLE` for money | Arithmetic rounding drift | Use `DECIMAL` or integer minor units |
| Unioning Kafka order events and RDS CDC into one `COUNT` | Double-counting the same business event | Pick one authoritative event source |
| Missing schema versions | Parsers break when producers alter payloads | Schema compatibility/registry |
| Enabling `ignore-parse-errors` silently | Silent data loss | Quarantine + audit metrics |
| Writing updating streams to append sinks | Duplicate or retraction errors | Match connector changelog/upsert support |
| Assuming `PK NOT ENFORCED` creates a physical constraint | Duplicate business keys in sink | Define real PK/unique constraints in storage |
| Assuming Flink exactly-once makes HTTP side effects exactly-once | Duplicate payments/emails | Idempotent sinks/outboxes |
| Picking Kafka `earliest` after errors "just to be safe" | Massive replay, double counting | Restore from checkpoints and reconcile |
| Setting Kafka retention shorter than outage recovery | Cannot resume offsets | Align retention, replay, and DR plans |
| Forgetting to enable checkpoint interval | Job recovers statelessly | Inspect effective deployment config |
| Only raising checkpoint timeout | Leaves backpressure/state bloat unfixed | Diagnose alignment and async phases |
| State TTL too short | Loses dedup/join history | Align TTL with replay/business window |
| Changing state serializers/UIDs without savepoint testing | Restore fails | Run state compatibility checks |
| Raising parallelism with too few Kafka partitions | Wastes CUs with zero throughput gain | Match source partitioning |
| Funnelling all events into one hot `shop_id` | One subtask saturated | Two-stage aggregation when valid |
| Adding CUs when Hologres is rate-limiting | Still slow, higher bill | Optimize sink and backpressure |
| Using Print connector with production PII | Leaks data and floods logs | Use synthetic data / debug only |
| Granting RAM FullAccess to fix connector errors | Broad security exposure | Least privilege / ACLs |
| Hardcoding Kafka SASL/RDS passwords in SQL | Credential leakage | Managed secret variables |
| Running unthrottled CDC snapshots on production | Degrades OLTP RDS | Lab first, capacity plan, throttle |
| Altering RDS schemas without telling pipeline owners | CDC jobs crash | Coordinate DB migrations |
| Equating cross-zone with cross-region DR | Fails during Region outages | Cross-Region DR for workspace/sources/state/sinks |
| Stopping deployments thinking pay-as-you-go billing stops | Management CUs continue billing | Billing review / approved workspace release |
| Releasing a shared workspace during cleanup | Wipes others' deployments/state metadata | Verify ownership and change plans |

## 18. Self-Check Questions

**1. Which layer does Flink occupy in an Alibaba Cloud data architecture?**

It is a **stream/batch processing engine** reading source streams/tables, executing stateful operators, and writing to sinks. It does not replace transactional RDS, Kafka brokers, or Hologres serving databases.

**2. How do batch and streaming differ?**

Batch processes bounded datasets per run; streaming processes continuous data streams using state, watermarks, and checkpoints to manage time and recovery.

**3. Are a Flink SQL draft, deployment, and Running job the same thing?**

No. A draft is development code; a deployment packages job artifacts and configs; a Running job exists only after starting, and draft edits never apply automatically to running jobs.

**4. When should you pick a DataStream JAR over Flink SQL?**

When you need custom stateful logic, timers, side outputs, CEP, or specialized connectors that SQL cannot express cleanly—at the cost of managing artifacts, serializers, and UIDs.

**5. What are Datagen and Print used for?**

Datagen produces synthetic test events and Print writes rows to TaskManager logs. They fit labs and debugging, not production Kafka/Hologres workloads.

**6. Why is event time better than processing time for per-minute revenue?**

Late-arriving events still belong to the minute the business action occurred; processing time assigns them to Flink's execution clock and shifts windows.

**7. Does `WATERMARK FOR ts AS ts - INTERVAL '5' SECOND` guarantee no event arrives over 5 seconds late?**

No. It is a heuristic tracking event-time progress to close windows. Events later than 5 seconds can still arrive and need a late-data policy.

**8. How do TUMBLE and HOP differ?**

TUMBLE creates fixed, non-overlapping windows; HOP creates overlapping sliding windows defined by size and hop step.

**9. Does setting `source parallelism=12` on a 3-partition Kafka topic multiply throughput by 4?**

No. Parallelism above the partition count leaves extra subtasks idle; inspect partitions, operators, and sink bottlenecks.

**10. What does a checkpoint contain?**

Consistent source positions/offsets and operator state for Flink job recovery per configuration; it is not a sink database backup.

**11. How does a savepoint differ from a checkpoint?**

Savepoints have operator-managed lifecycles for planned stops, upgrades, and migrations; system checkpoints drive automatic crash recovery.

**12. Can a job changing operator UIDs or type serializers restore from an old savepoint?**

Potentially **no** if state becomes incompatible. Always run state compatibility checks/tests and prepare a migration plan.

**13. Does enabling checkpoints make every sink automatically exactly-once?**

No. You still need transactional/idempotent sinks or compatible commit semantics. External side effects are not automatically made exactly-once by Flink.

**14. Why do Kafka offsets in checkpoints take precedence over `scan.startup.mode`?**

Stateful restores must resume from the exact snapshot offset aligned with operator state; startup modes govern initial/stateless starts.

**15. What happens if Kafka purges logs containing an offset needed on job restart?**

The job can fail or reset offsets per policy, causing data gaps or massive replays. Align retention with backup/backfill plans.

**16. Can a duplicate `ORDER_PAID` Kafka event skew aggregates even with Flink exactly-once?**

Yes, even if Flink processes each Kafka record once. You need business `event_id` deduplication or idempotent producers.

**17. What sequence does MySQL CDC follow?**

Initial table snapshot while tracking progress/binlog offsets, followed by continuous binlog change reading. Checkpoints allow resuming while state and binlogs remain valid.

**18. Is counting CDC `UPDATE` events a valid way to count new orders?**

No. `UPDATE` mutates an existing row's state; model the lifecycle and changelog rather than equating every `UPDATE` with a new order.

**19. Does Flink's `PRIMARY KEY NOT ENFORCED` create a unique index in Hologres?**

No. It is Flink SQL contract metadata; the physical Hologres table must define actual PKs and constraints.

**20. Why might a dashboard stop updating even while a Flink job is Running?**

Unclosed window watermarks, Kafka lag, checkpoint/sink buffering, Hologres write failures, query cache/dashboard refresh issues, or logic bugs.

**21. What is backpressure?**

Downstream consuming slower than upstream produces, filling buffers and throttling upstream stages. Fix the bottleneck rather than blindly adding CPU.

**22. If checkpoint Alignment Duration is high, what should you check first?**

Operator/subtask backpressure and barrier progress. If Async Duration is high alongside large state, check state uploads and storage throughput.

**23. How does an overly short state TTL break deduplication?**

Seen event IDs expire before duplicates arrive, causing the same event to be processed and counted again.

**24. How many resources equal 1 CU per 2026 docs?**

Under the nominal model: **1 CPU core, 4 GiB memory, and 20 GB local storage**. Actual sizing and billing depend on workspace and resource policies.

**25. Does stopping every deployment in a pay-as-you-go workspace stop all charges?**

Not necessarily. Docs note **~2 CU of management resources** can still be billed while the workspace remains active. Release workspaces only after verifying ownership and cleanup plans.

**26. When should you use Hologres instead of MaxCompute?**

Hologres suits real-time serving and interactive SQL/updates; MaxCompute suits large-scale warehousing and batch processing. Verify latency and connector modes per product.

**27. How can combining Kafka order events and RDS CDC cause double counting?**

Both can represent the same business transition. Unioning or aggregating without correlation/deduplication counts revenue twice.

**28. Source lag is low yet the dashboard diverges from the ledger—what do you check?**

Inspect business filters, event ID deduplication, refunds, event-time windows, sink upsert keys, and reconciliation. Low lag does not prove accuracy.

**29. Why must a Flink workspace be placed in the right VPC from the very start?**

Workspaces enforce VPC constraints; private Kafka/RDS/Hologres endpoints must be reachable, and features like MySQL Catalogs require the same VPC.

**30. Does a cross-zone Flink workspace protect against a full-Region outage?**

No. You need cross-Region DR covering workspaces, source streams, state storage, sink data, and cutover procedures aligned to RPO/RTO.

## 19. Glossary

| Term | Definition |
|---|---|
| **Apache Flink** | Distributed stream/batch processing engine |
| **Realtime Compute for Apache Flink** | Alibaba Cloud's managed Flink service |
| **VVR** | Ververica Runtime, the engine distribution/version used in the service |
| **Workspace** | Operational, VPC/Region, and billing boundary in Flink |
| **Namespace** | Logical/permission scope organizing jobs inside a workspace |
| **Resource Queue** | Configuration allocating CUs/capacity to deployments |
| **SQL Draft** | SQL code under development |
| **Deployment** | Packaged job artifact/configuration ready to start |
| **JobManager** | Coordinates scheduling, checkpoints, and recovery |
| **TaskManager** | Executes operator subtasks |
| **Operator / Subtask** | Flink processing step and one parallel execution instance |
| **Parallelism** | Number of parallel subtasks per operator |
| **Source / Sink** | Pipeline input / output |
| **Connector** | Component integrating Flink with Kafka/RDS/Hologres/SLS/Paimon |
| **ETL** | Extract–Transform–Load |
| **CDC** | Change Data Capture, reading DB changes from transaction logs |
| **Full Snapshot** | Capturing existing table state before streaming changes |
| **Binlog** | MySQL binary log recording mutations |
| **Event Time** | Timestamp when the business event occurred |
| **Processing Time** | Wall-clock time when Flink processes the event |
| **Watermark** | Estimated event-time progress marker closing windows |
| **TUMBLE/HOP/SESSION** | Fixed non-overlapping / sliding / session windows |
| **Late Event** | Event arriving after the watermark/progress marker passed |
| **Changelog** | Stream of INSERT/UPDATE/DELETE mutations |
| **Upsert** | Insert or update keyed by business/primary key |
| **State** | Data remembered across events by operators |
| **Keyed State** | State partitioned by key |
| **Checkpoint** | Consistent state/offset snapshot for automatic recovery |
| **Savepoint** | Operator-managed snapshot for planned restores/upgrades |
| **Barrier** | Synchronization marker flowing through the distributed graph |
| **Exactly-once** | Each record/effect applied once within defined conditions |
| **At-least-once** | Records may reprocess on retries |
| **Idempotency** | Repeating an operation produces no duplicate side effects |
| **Outbox Pattern** | Writing business state and event record in the same DB transaction |
| **Backpressure** | Slow downstream throttling upstream |
| **Data Skew** | Uneven data/key distribution across subtasks |
| **Kafka Consumer Group/Offset** | Consumer group and log read position in Kafka |
| **SLS** | Simple Log Service |
| **Hologres** | Real-time interactive analytics/serving database |
| **Paimon** | Lakehouse table format for unified streaming/batch |
| **MaxCompute** | Large-scale data warehouse/analytics service |
| **OSS** | Object Storage Service storing artifacts, state, and lake files |
| **CU** | Compute Unit, Flink capacity/billing unit |
| **RAM** | Alibaba Cloud Resource Access Management |
| **RPO / RTO** | Recovery Point Objective / Recovery Time Objective |
| **SLO / p95** | Service Level Objective and 95th-percentile latency |
| **Schema Evolution** | Evolving data schemas over time |
| **DLQ** | Dead-letter queue capturing failed records |

## Official References

References below come from the **Alibaba Cloud Documentation Center**, prioritizing **2026** updates. Guidance and connector options vary by **VVR/Flink version, Region, runtime, workspace network mode, and edition**; verify before deployment. Examples here are **templates/pseudocode with placeholders**, not verbatim production configs.

1. [Realtime Compute for Apache Flink – Product overview](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/what-is-alibaba-cloud-realtime-compute-for-apache-flink).
2. [Realtime Compute – Feature overview](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/product-function-custom-node-sc-normal).
3. [Realtime Compute – Create a workspace](https://www.alibabacloud.com/help/en/flink/realtime-flink/getting-started/activate-fully-managed-flink).
4. [Realtime Compute – Flink SQL quick start](https://www.alibabacloud.com/help/en/flink/realtime-flink/getting-started/getting-started-for-a-flink-sql-deployment).
5. [Realtime Compute – Deploy SQL, JAR, Python or YAML jobs](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/create-a-deployment).
6. [Realtime Compute – Start a Flink deployment](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/start-a-deployment).
7. [Realtime Compute – Configure deployment resources and state](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/configure-a-deployment).
8. [Realtime Compute – Workspace configuration defaults](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/configuration-management).
9. [Realtime Compute – Supported connector overview](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/connectors/).
10. [Realtime Compute – Kafka SQL connector](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/kafka-connector/).
11. [Realtime Compute – MySQL SQL/CDC connector](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/mysql-connector/).
12. [Realtime Compute – Hologres connector](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/hologres-connector).
13. [Realtime Compute – Flink CDC source/sink modules](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/source-and-sink-modules).
14. [Realtime Compute – Manage MySQL Catalogs](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/manage-mysql-catalogs).
15. [Realtime Compute – Datagen connector](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/datagen-connector).
16. [Realtime Compute – Print connector](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/print-connector).
17. [Realtime Compute – TUMBLE window function](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/tumble).
18. [Realtime Compute – Window functions overview](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/window-functions-1/).
19. [Realtime Compute – APPLY_WATERMARK VVR function](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/apply-watermark).
20. [Realtime Compute – Manage checkpoint and savepoint state sets](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/manage-a-state-set).
21. [Realtime Compute – Checkpoint/savepoint troubleshooting](https://www.alibabacloud.com/help/en/flink/realtime-flink/use-cases/prevent-checkpoint-and-savepoint-timeout).
22. [Realtime Compute – Checkpoint/savepoint FAQ](https://www.alibabacloud.com/help/en/flink/realtime-flink/support/faq-about-checkpoints-or-savepoints-of-a-deployment).
23. [Realtime Compute – Monitoring and alerting best practices](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/best-practices-for-monitoring-and-alerting).
24. [Realtime Compute – Billable items and CU definition](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/billable-items).
25. [Realtime Compute – Pay-as-you-go billing](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/pay-as-you-go).
26. [Realtime Compute – Subscription billing](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/subscription).
27. [Realtime Compute – Hybrid billing](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/hybrid-pricing).
28. [Realtime Compute – Billing and permissions FAQ](https://www.alibabacloud.com/help/en/flink/realtime-flink/support/faq-about-activation-and-billing).

**Key Takeaway:** A reliable Flink pipeline is more than **source → SQL → sink**. You must select **event time/watermarks**, define **schemas and business deduplication**, enable **checkpoints/savepoints**, verify **changelog and sink commit semantics**, monitor **lag, backpressure, and end-to-end freshness**, lock down **VPC, RAM, and secrets**, and optimize **CUs and workspace costs**. Always prepare **state compatibility, replay, reconciliation, and rollback** plans before upgrades or restores.
