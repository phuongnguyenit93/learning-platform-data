# Full Load, CDC, and Synchronization Lag Control on Alibaba Cloud

## 1. Problem Statement: Moving Changing Data Without Dropping Transactions

An Orders platform runs MySQL on ApsaraDB RDS. As transaction volume grows, the engineering team needs to migrate to a new PolarDB for MySQL cluster while streaming a subset of transactional changes to an analytics platform. The source database holds several hundred GiB of historical data, multiple tables receive continuous `INSERT/UPDATE/DELETE` operations, and the system cannot halt writes for the entire copy duration.

Running only a **full load** (copying existing data) while the application keeps writing means changes made after the snapshot or during table scans may not appear completely at the destination. Enabling **CDC** (Change Data Capture) only on cutover day leaves the destination missing historical data prior to CDC startup. The standard approach is **initial baseline seeding + continuous change capture + ordered apply + verification + controlled cutover**.

Within the **Data Governance and Migration** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson uses **Alibaba Cloud Data Transmission Service (DTS)** to illustrate two scenarios: (1) online migration from RDS MySQL to a compatible PolarDB/RDS target; (2) continuous synchronization to an analytics database or supported DTS destination. Concepts connect to VPC, ECS/ACK, RDS/PolarDB, OSS, RAM, DataWorks, MaxCompute, observability, security, and FinOps.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish DTS **schema migration, full data migration/synchronization, incremental CDC, data subscription, and data verification**.
2. Explain log start positions, snapshot consistency, transaction ordering, checkpoints/offsets, and causes of duplicates or missed changes.
3. Configure essential MySQL prerequisites: **binlog enabled, ROW format, FULL row image**, primary keys, and sufficient retention.
4. Build a workflow combining **full load with concurrent CDC capture**, then draining backlog and monitoring incremental sync.
5. Distinguish **replication latency** from end-to-end freshness, source commit rate, backlog, and target apply progress.
6. Diagnose bottlenecks using **RPS, BPS, network latency, DTS instance class, source CPU, and destination write capacity**.
7. Establish monitoring, SLOs, alerts, backpressure, and runbooks for climbing lag, expiring logs, failovers, or schema drift.
8. Verify data via DTS verification combined with business reconciliation, avoiding mistaking a `Running` task for valid data.
9. Design low-disruption cutover, rollback capability, sensitive data controls, RAM/DB privileges, network topology, and a safe lab exercise.

**Core thesis:** Full load builds the **baseline**, CDC supplies the **delta**, while low lag and `Running` status are merely operational signals. You cannot declare a migration successful without verifying completeness, consistency, and application readiness on the target.

## 2. Distinguishing DTS Modes Before Creating a Task

**DTS** supports distinct operational flows; picking the wrong mode can result in a technically successful task that fails application requirements.

| Capability | Data / Objects Processed | Goal | End State |
| --- | --- | --- | --- |
| **Schema migration** | Supported DDL/table definitions and objects | Create target structure before loading | Completes per stage |
| **Full data migration** | Existing data in selected tables | Seed destination once | Ends once full copy finishes |
| **Incremental data migration** | Supported DML/DDL occurring after start point | Catch up changes for cutover | Typically stays running until manually stopped |
| **Schema/Full/Incremental synchronization** | Similar, over a continuous sync link | Long-term sync for read replicas/DR/analytics | Runs until stopped or changed |
| **Change tracking / Data Subscription** | Change events for consumer processing | Custom downstream consumer integration | Consumer must manage checkpoints/retention |
| **Data verification** | Compares source and destination per supported mode | Detect row/schema differences | Runs standalone or with task per policy |

### 2.1. Combining Three Modes in Online Migration

For supported **MySQL online migrations**, select **Schema Migration + Full Data Migration + Incremental Data Migration** within **one single task configuration**. DTS coordinates change capture from the right position, copies the baseline, and applies delta logs to minimize write lock duration at cutover.

**Do not run a full migration today and create a separate incremental-only task tomorrow** expecting every intermediate change to be captured. DTS documentation warns that changes committed **before the incremental task starts** can be lost. For full-only, halt writes or accept downtime with separate reconciliation.

### 2.2. Migration vs. Synchronization

- **Migration:** relocates serving traffic from source to target. After verification, freeze writes, wait for lag to drain, switch app endpoints, and **stop or release the migration task** per runbook. Never keep one-way replication running while both sides accept writes.
- **Synchronization:** keeps a destination continuously synced within supported scope. When serving reports from the destination, publish **staleness** expectations and data contract limits.
- **Data Subscription:** the application consumes change events itself, transforming them for event buses/outboxes/lakes. Consumers handle ACKs, offsets, duplicates, replays, and retention; do not treat it like a direct DTS database writer.

**Supported scope** varies by engine/edition, version, Region, and source–destination pair. Never transfer a MySQL–MySQL configuration directly to PostgreSQL WAL, MongoDB change streams, or Oracle redo logs without checking product support.

## 3. Full Load + CDC Architecture: Snapshot, Log Stream, and Apply

```mermaid
flowchart LR
    APP["Orders API on ECS/ACK"] --> SOURCE["RDS MySQL — source"]
    SOURCE -->|"Snapshot full copy"| FULL["DTS full load stage"]
    SOURCE -->|"Binlog events"| CAP["DTS incremental capture"]
    FULL --> TARGET["PolarDB / RDS — destination"]
    CAP --> QUEUE["DTS change cache / ordering"]
    QUEUE --> APPLY["Incremental apply"]
    APPLY --> TARGET
    MON["DTS metrics + CloudMonitor + verification"] -.-> FULL
    MON -.-> CAP
    MON -.-> APPLY
```

The actual DTS pipeline uses additional platform-managed collection, cache, and writer modules; the diagram shows logical flow. **Never manually alter internal checkpoint tables created by DTS on the destination database.**

### 3.1. Logical Sequence

```text
T0: DTS identifies log point L0 / snapshot consistency (per supported mechanism).
T1: Begins capturing changes committed after the proper anchor.
T2: Full scan/copy source tables -> destination baseline.
T3: Delta events buffered/applied per DTS model and supported ordering.
T4: Full copy finishes; incremental continues to near real-time.
T5: Data verification + app test + latency gate + cutover.
T6: Stop/release migration task, decommission source per approval.
```

Do not assume T0/T1 is a user-selectable API across every engine. DTS manages snapshot/log positioning internally within its pipeline. When building custom CDC via Debezium, Flink CDC, or custom code, explicitly solve the snapshot–log boundary so no gap occurs.

### 3.2. Key Invariant

**Every change committed at the source after the consistency point must appear in either the baseline or the replayable delta stream** (or both, deduplicated by engine semantics). If the source receives writes and log retention expires before DTS drains the backlog, the migration can lose data.

This does not imply every **event/row** becomes immediately visible at the destination. Full copying, log caching, conflict resolution, DDL compatibility, and apply throughput all introduce latency.

### 3.3. Atomicity Boundaries

A MySQL transaction combining `UPDATE orders`, `INSERT payments`, and `UPDATE inventory` is atomic on the **source**. However, if downstream systems split CDC events into separate queue messages or analytics tables, consumers must reconstruct semantics via **commit boundaries or transaction IDs/source offsets** where available. Never expose partial transaction events to business APIs as completed state.

On supported DTS MySQL–MySQL pairs, DTS handles replication/apply per product mechanics; **do not assume arbitrary non-RDS sinks preserve cross-table ACID atomicity**.

## 4. Prerequisites for MySQL/RDS/PolarDB

### 4.1. Binlog Config and Retention

For documented **DTS incremental MySQL migration** scenarios:

| Setting | Recommended Value / Condition | Purpose |
| --- | --- | --- |
| Binary logging | `log_bin=ON` | Supplies change stream for CDC |
| `binlog_format` | `ROW` | Logs row-level mutations |
| `binlog_row_image` | `FULL` | Captures full before/after column images required by DTS |
| Binlog retention – incremental only | **Over 24 hours** in documented scenarios | Allows catch-up after brief outages |
| Binlog retention – full + incremental | **At least 7 days** in documented scenarios | Preserves logs while full copy runs |
| Data | Tables have a stable **PRIMARY KEY or UNIQUE key** | Identifies rows during UPDATE/DELETE/verification |
| Source/dest capacity | CPU/IO/network/storage headroom | Avoids stalling OLTP or apply |
| DDL | Freeze schema changes during schema/full phases | Prevents pipeline breakage from uncoordinated DDL |

These retention thresholds are recommendations/requirements for **specific DTS MySQL migration scenarios**, not universal numbers across every product and account. Post-full stage, docs note retention may be lowered while still exceeding 24 hours depending on the scenario. **If expected backlog outlasts retention, raise retention**—do not settle for bare table minimums.

### 4.2. Read-Only Inspection Commands

```sql
-- Run on source MySQL with an account authorized to read status variables.
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
SHOW VARIABLES LIKE 'binlog_expire_logs_seconds';
SHOW VARIABLES LIKE 'expire_logs_days';

-- Inspect an approved source table schema:
SHOW CREATE TABLE orders;
SHOW CREATE TABLE payments;
```

Retention variables vary across MySQL versions and RDS settings; never modify Production parameter groups via SQL outside process. For self-managed sources, check replica binlogs and `log_slave_updates` if HA topology requires them.

### 4.3. Primary Keys and Unique Keys

Missing row identifiers can slow full copies, complicate incremental UPDATE/DELETE matching, and cripple verification. DTS verification documentation states it **does not verify tables over 10,000 rows lacking a primary key/unique index**, and **does not perform incremental verification on tables without PK/UNIQUE**. Sync may still run, yet results must not be marked fully verified.

Adding a PK to a large table is a **locking/IO-heavy DDL operation** requiring a maintenance plan, benchmarking, and duplicate checks. Never modify Production tables automatically simply because DTS precheck warns of a missing PK.

### 4.4. Database Privileges and Whitelists

The source needs table/log/metadata read privileges per migration type; the target needs schema/DML write privileges. Avoid root credentials when a minimal `dts_migration` account works per connector docs. DTS server CIDRs may need adding to source/dest whitelists/SGs; prefer supported VPC/CEN/VPN/Express Connect paths over public endpoints.

**RAM** governs who can create/modify DTS tasks and cloud resources; **DB GRANTs** govern SQL/log access inside the database. A RAM role authorized for DTS operations does not automatically hold `SELECT` rights on the source DB.

## 5. Full Load: Snapshot Consistency and Source Impact

Full load reads existing data and writes it to the target. Do not view it as a single naive `SELECT *`; it may be chunked, parallelized across tables/ranges, and constrained by source/destination I/O, network, and DTS instance class.

### 5.1. Three Risks While the Source Continues Accepting Writes

1. **Non-repeatable reads:** rows change while the scanner traverses the table.
2. **Newly inserted records:** new rows appear after a range was already scanned.
3. **UPDATE/DELETE:** previously copied rows change or vanish before the full stage finishes.

That is why online migration needs **full load paired with incremental CDC** inside DTS. Running full-only while writes continue **offers no guarantee all changes are captured**. DTS documentation recommends stopping source writes during full-only migrations.

### 5.2. Impact on OLTP

Full load places read pressure on the source and write pressure on the destination. Effects can include:

- Elevated source CPU, disk IO, and network usage degrading checkout p95 latency.
- Heavy concurrent INSERTs, index updates, binlogs, and storage fragmentation on the target; target storage size can temporarily exceed source size post-copy.
- Long-running snapshots/reads impacting MVCC/undo retention depending on engine.
- Large datasets, PK-less tables, long transactions, or complex indexes stretching full copy duration.
- Connection counts rising on source/target based on task spec, risking `max_connections` exhaustion.

Run full loads **off-peak** with resource headroom. Never declare a copy valid merely because target file/table byte sizes resemble the source; verify row counts, checksums, decimal precision, charset/collation, and business metrics.

### 5.3. Throttling Full Load

Depending on DTS mode and instance class, you can throttle **full load RPS/MBps**, parallelism, or resource usage to protect the source. Over-throttling stretches full load duration, **growing the CDC backlog** and increasing binlog-expiration risk.

**Trade-off:** sparing the source via a slower full load can make the migration riskier if binlogs retain only a few days. Estimate `full_duration` and `binlog_retention` before dialing bandwidth down.

### 5.4. Thorough Post-Full-Stage Checks

```text
source_snapshot_count / destination_count
source_pk_ranges / destination_pk_ranges
sample_row_hashes with same encoding
schema/types/collation/indices
large DECIMAL / datetime / null / binary values
source changes generated during full stage
```

Run these checks **at a consistent logical cutoff/comparison point**. If the source keeps accepting writes while `COUNT(*)` runs on both sides, transient differences do not prove data loss; rely on DTS verification or a valid freeze/checkpoint window.

## 6. Incremental CDC: From Binlog/WAL to Delta Apply

**CDC** captures `INSERT`, `UPDATE`, `DELETE`, and supported **DDL** from source transaction/change logs. For MySQL, DTS reads binlogs. For PostgreSQL, connectors may use WAL/logical decoding; each source has distinct checkpointing and limits.

### 6.1. Business Transaction Example

```sql
-- Illustrative transactional SQL; run ONLY on lab data.
START TRANSACTION;
UPDATE orders
SET status='PAID', updated_at=NOW(6)
WHERE order_id=1001;
INSERT INTO payments(payment_id,order_id,amount,status)
VALUES ('pay-1001',1001,150000.00,'PAID');
COMMIT;
```

On the source, both changes belong to one committed transaction. CDC captures the delta at the corresponding log position and applies it to the target. If target connectivity stalls, **the source transaction still commits cleanly before the target reflects it**, because replication is asynchronous.

### 6.2. Attributes That Must Be Managed

| Attribute | Meaning | Risk If Missing |
| --- | --- | --- |
| Source commit timestamp | When the change committed at source | Inaccurate freshness metrics and time-window reconciliation |
| Log offset/position | Read position in binlog/WAL | Missed/duplicated replay or inability to resume |
| Transaction boundary | Atomic source change group | Sink observes half a transaction |
| Primary/unique key | Row identifier for update/delete | Duplicates or inability to locate target row |
| Source schema version | How to parse before/after images | Schema drift causes crashes or wrong columns |
| Tombstone/delete | Deleted-row signal | Target retains deleted rows if syncing insert/update only |
| Consumer checkpoint | Last processed/acked consumer offset | Resuming at wrong point duplicates or drops events |

For **DTS tasks writing directly to a database**, DTS manages internal checkpoints; **never edit** checkpoint tables/metadata like `increment_trx` created by DTS in some scenarios. With the **Data Subscription SDK**, the consumer actively commits offsets post-processing under a separate retention window.

### 6.3. CDC Does Not Imply Exactly-Once Business Effects

In operations, tasks may restart after network partitions and replay a window of binlog/commit records. DTS and sinks may deduplicate on supported engine pairs, yet for **custom consumers**, assume **at-least-once** delivery and engineer for it:

- Upsert by primary key and source version/offset.
- Apply `DELETE` by key instead of append-only logging.
- Dead-letter/quarantine rows on schema or data errors.
- Atomic sink write + checkpoint/ACK where possible; never ACK before sink commit.
- Handle out-of-order/duplicate events and transaction boundaries per business needs.

**Do not use consumer receive timestamps as logical order** when changes to the same key follow source transaction order. On non-ACID analytical targets, maintain snapshot/versioned state with explicit consistency definitions.

## 7. Full + CDC in One Task and Safe Checkpointing

### 7.1. Why Not Stitch Two Independent Tasks Ad Hoc?

```text
Wrong:
  01:00 take full-only snapshot
  02:30 full copy finishes
  03:00 start incremental-only task
  -> changes in 01:00..03:00 may be lost

Right approach:
  configure schema + full + incremental in the same DTS task
  -> DTS manages snapshot/log boundary
  -> after full: incremental applies backlog
  -> verify + cutover
```

When building a custom pipeline, capture a **consistent snapshot + log position** before the full scan, retain binlog/WAL long enough, replay idempotently across overlaps, and advance checkpoints only after sink commits. Storing just `last_seen_timestamp` is unsafe due to concurrent transactions sharing timestamps, lag, and clock skew.

### 7.2. Checkpoints, Offsets, and Failure Recovery

In DTS Data Subscription, `consumption checkpoint` marks the last event acknowledged by the consumer. 2026 DTS docs state the **change tracking channel retains data for 24 hours by default**. If a consumer stays down past retention, old offsets lose replayability; you must inspect/re-initialize or back it with durable log storage.

**Distinguish two retentions:** (1) **MySQL source binlog retention** protects source changes for DTS; (2) **DTS change tracking channel retention** protects data subscription consumers. They **do not substitute for each other**. For direct migration, monitor source log health and DTS task state—never rely solely on channel TTL.

### 7.3. Never Create History Gaps During Reset/Reconfigure

If you reconfigure a task and uncheck Full Data Migration when incremental starts at a later timestamp, changes during the downtime window **can be lost**. When data gaps are suspected, follow a formal reset/rebuild and verification procedure rather than blindly clicking Restart.

Per DTS documentation, **data synchronization tasks** support resynchronizing objects by clearing target data in the corresponding scope and re-running **schema + full + incremental**; this is destructive in Production and requires backups, approvals, and a runbook.

## 8. Properly Defining and Measuring Synchronization Lag

### 8.1. DTS Replication Latency

Per 2026 DTS documentation, **synchronization/migration latency** measures the **difference between the timestamp of the latest record synced to the destination and the current source time**, in **milliseconds**. The DTS FAQ notes typical conditions run **under ~1,000 ms**, yet explicitly states **no fixed latency SLA can be guaranteed** since it depends on workload, network, and target performance.

```text
DTS reported lag ≈ source current time
                   - source timestamp of latest change applied to destination
```

This is a documentation mental model, not a universal SLA formula across engines. When the source has **no DML**, displayed lag can fluctuate around **2 seconds** even though everything is caught up; some sources use heartbeats to track idle progress.

### 8.2. End-to-End Freshness Differs from DTS Lag

Pipelines often involve multiple hops:

```text
Orders API COMMIT in RDS
   -> MySQL binlog visible
   -> DTS capture
   -> DTS cache/queue
   -> DTS sink apply
   -> downstream ETL/DataWorks job
   -> MaxCompute partition/BI materialization
   -> Dashboard reads
```

If DTS lag is 500 ms while a batch DataWorks job runs every 15 minutes, **the dashboard lags 15 minutes or more**. Define the **data freshness SLO at the final consumer**, never equating it to a single DTS metric.

### 8.3. Key Metrics

| Metric | Interpretation | Action When High |
| --- | --- | --- |
| **DTS latency (ms)** | Age of newest source change applied at target | Isolate capture/cache/apply |
| Source write RPS/TPS | Rows/transactions modified per second | Inspect spikes, large transactions |
| DTS collect RPS/BPS | Rate reading changes from source | Inspect log reader/network/spec |
| DTS cache/backlog | Unapplied delta volume | Compare collect vs. write throughput |
| DTS destination write RPS/BPS | Apply rate at target | Inspect target CPU/locks/IO/network |
| Network latency/throughput | Transfer overhead between stages | Inspect Cross-Region/VPC/routes |
| Source binlog headroom | Remaining unconsumed log margin | Risk of delta loss on retention expiry |
| Verification differences | Differing row/schema counts | Block cutover until resolved |
| Application query freshness | Age of data served to API/BI | True business SLO |
| DTS task state | Running/Failed/Paused/Delayed | Distinct from data correctness |

### 8.4. Estimating Backlog Growth Rate

Suppose the source generates **8,000 changed rows/s** while the target applies only **6,000 rows/s**; backlog grows by roughly:

```text
net_backlog_growth = source_change_rate - destination_apply_rate
                   = 8000 - 6000
                   = 2000 changed rows/s

after 30 minutes:
  backlog_growth ≈ 2000 × 1800 = 3,600,000 changed rows
```

This row-count estimate is purely illustrative; real sources/sinks differ in transaction sizes, row widths, DDL, retries, cache, and RPS accounting. If **`apply_rate` stays below `ingest_rate`**, lag grows indefinitely even while the DTS task shows `Running`.

## 9. Monitoring the DTS Link: Where to View and Interpret Metrics

### 9.1. Observing in the DTS Console

Per the **Monitor task performance** guide updated August 2026:

1. Open the **DTS Console** or the DTS section inside **Data Management (DMS)**; select the right **Region** and task ID.
2. Open **Data Synchronization** or **Data Migration** matching the task type.
3. Navigate to **Performance Monitoring** for **full synchronization** and **incremental synchronization** (tab names vary by task/Console).
4. Under incremental, inspect the **source → data collection → data cache → data writing → destination** topology with **RPS, BPS, network latency**, and time-series charts.
5. Open **Task Management → Quick Diagnostics → Health Details** for bottlenecks and troubleshooting hints.
6. Correlate with **CloudMonitor metrics**, source RDS/PolarDB metrics, target locks/CPU/IO, and application SLOs over the same timeframe.

**Do not look only at the green task status.** An incremental task can show `Running` while apply slows down, cache backlog climbs, and target data goes stale.

### 9.2. DTS Insight During Prolonged Delay

Per DTS documentation dated **2026-09-22**, **DTS Insight** generates proactive diagnostics when certain delays exceed **600 seconds**; root-cause categories include **instance class throttling, hotspot tables, cross-region transport, and destination write performance**. Diagnostic suggestions serve as investigation starting points—**never blind commands to run on Production**. Some failures do not self-heal and need operator intervention.

### 9.3. Illustrative Thresholds for Orders

| Level | Hypothetical Threshold | Response |
| --- | --- | --- |
| Normal | Lag p95 < 2 seconds over steady hours | Monitor trends and freshness |
| Warning | Lag > 10 seconds for 5 continuous minutes | Check collect/apply RPS, target, and network |
| Critical | Lag > 60 seconds for 3 continuous minutes | Alert data consumers, prepare load shedding |
| Log loss risk | Remaining source binlog headroom < 2 hours | Prioritize DTS recovery or extend retention per policy |
| Cutover blocked | Lag or consistency gate fails | Keep source as writer; do not switch endpoints |

These thresholds are **sample SLOs**, not DTS SLAs or defaults. Real-time fraud detection needs tighter limits; T+1 batch pipelines can relax them, yet every pipeline needs an **end-data freshness metric**. Alert on both **absolute values and slope** to catch accelerating backlogs early.

## 10. Layer-by-Layer Latency Diagnosis and Remediation

```mermaid
flowchart TD
    AL["DTS lag > SLO"] --> ST{"Task Running? Sufficient binlog?"}
    ST -->|No| REC["Preserve logs, fix task, evaluate reinitialization"]
    ST -->|Yes| S{"Source log/capture RPS low?"}
    S -->|Yes| SRC["Source overload, network, log reader, permissions"]
    S -->|No| Q{"Cache/backlog growing?"}
    Q -->|No| IDLE["Check idle heartbeat/metric definition"]
    Q -->|Yes| W{"Destination write RPS low?"}
    W -->|Yes| DST["Destination CPU/locks/index/IO/connections"]
    W -->|No| NET["DTS class, cross-region bandwidth, hot tables, retries"]
    SRC --> TEST["Canary fix + re-check lag and correctness"]
    DST --> TEST
    NET --> TEST
```

### 10.1. Overloaded Source MySQL or Massive Transactions

**Symptoms:** high source CPU/IO, log generation spikes, slow DTS collector, single transactions touching millions of rows forcing apply to process massive blocks.

**Checks:** RDS slow SQL, active sessions, binlog generation/retention, transaction sizes, lock waits, source replication events, and recent batch jobs. DTS latency troubleshooting docs highlight **large transactions** exceeding instance class capacity.

**Remediation:** shrink transaction/batch sizes where business logic allows, schedule bulk updates off-peak, scale source resources, check DTS class and log retention; never kill Production transactions arbitrarily.

### 10.2. Slow Destination Writes

**Symptoms:** high DTS collect RPS yet low destination write RPS; climbing backlog, high target CPU/storage IO, lock contention, or unique conflicts.

**Checks:** target database CPU/memory, disk IOPS/latency, `max_connections`, active sessions, `InnoDB row lock`, indexes/foreign keys, triggers, conflict handling, and free storage space.

**Remediation:** right-size destination, refine schema/indexes per migration plan, reduce competing reporting queries, tune task specs; never disable Production foreign keys/triggers or uniqueness just to “speed up DTS” at the cost of data integrity.

### 10.3. Network Congestion and Cross-Region Latency

**Symptoms:** low or erratic network latency/BPS, source/destination in different Regions, congested NAT/VPN/Express Connect transit, packet loss.

**Remediation:** inspect private links, quotas/bandwidth/VPC peering/CEN/Express Connect, locate DTS in the optimal Region, optimize data paths/codecs per connector. **Never expose databases publicly across all sources** simply to bypass a broken network rule. Cross-region RTT cannot be overcome by infinitely adding row scanners.

### 10.4. DTS Instance Class Limits

Different DTS classes support different **RPS** ceilings. For **DTS Serverless instances** per March 2026 docs, for instance:

| DTS Units (DUs) | Reference Max RPS |
| --- | ---: |
| 1 | 200 |
| 2 | 1,000 |
| 4 | 3,000 |
| 8 | 9,000 |
| 16 | 17,000 |
| 32 | 35,000 |

These are **reference upper bounds** under ideal conditions for one DTS Serverless product line, **with no throughput SLA guarantee**. Do not extrapolate DU/RPS numbers across other instance classes. If the source sustains 10,000 row changes/s, a configuration capped around 3,000 RPS will not catch up through retries.

### 10.5. Hotspot Tables and DDL

A single `orders` table receiving most `UPDATE`s while other tables sit idle creates **skew** in the apply stream. Running DDL during schema/full stages can fail tasks or diverge data. Before splitting tasks by table, assess **cross-table transactions** and conflict handling: splitting one transaction across two independent streams can expose inconsistent intermediate states at the destination.

### 10.6. Sample Incident Investigation Table

| Symptom | Priority Check | Controlled Action |
| --- | --- | --- |
| Linearly growing lag | Source changes > destination applies | Increase sink throughput, optimize transactions/batches |
| Lag spikes right after task restart | Normal backlog replay | Monitor catch-up rate and source log headroom |
| Lag shows 1–2s when source is idle | No new DML, timestamp metric fluctuates | Lab heartbeat / check source committed watermark |
| DTS `Failed` due to purged logs | Insufficient source retention | Do not blindly restart; assess snapshot rebuild |
| Single hot table lags | PK/indexes, target conflicts/locks | Tune target, isolate writer contention |
| Lag spikes after DDL | Schema mismatch/unsupported ops | Freeze DDL, inspect precheck/task errors |
| Source CPU spikes during full load | Full copy too aggressive | Throttle full load RPS, run off-peak, add headroom |
| Rows wrong despite low lag | Mappings, triggers, PKs, cascades, type conversion | Data verification + business reconciliation |
| App errors after switching to target | Target missing accounts/schema/endpoint/permissions | Restore source route, fix target, re-verify |

## 11. Bounding Lag with Backpressure, Throttling, and Binlog Headroom

Lag is not a knob you set to `latency=0`. It is the outcome of **data generation rate, pipeline capacity, and outage duration**.

### 11.1. Catch-Up Rate

Suppose the backlog currently holds 2,000,000 changed rows; after scaling the destination, the source generates 4,000 rows/s while the target applies 9,000 rows/s:

```text
Net catch-up rate = 9000 - 4000 = 5000 rows/s
Estimated drain time = 2,000,000 / 5,000 = 400s (~6 min 40 sec)
```

These numbers serve only for capacity budgeting. Real `RPS` swings heavily with row widths, transactions/DDL, network jitter, and retries; validate with live metrics and add margin before cutover.

### 11.2. Binlog Headroom

If the source retains only **24 hours of binlogs**, a DTS outage exceeding 24 hours risks losing the read position. During long full loads, retain logs longer—such as **at least 7 days** for MySQL full+incremental scenarios cited in DTS docs. Retention must cover:

```text
Required_retention > expected_full_duration
                    + maximum_task_outage
                    + backlog_drain_time
                    + operational_safety_margin
```

This is a planning formula, not an official API rule. Watch resulting binlog/storage growth: longer retention protects CDC yet increases storage costs and source disk usage. Enable **log headroom** alerts rather than waiting for a `binlog not found` crash.

### 11.3. When to Throttle vs. Scale?

| Situation | Preferred Action | Trade-Off |
| --- | --- | --- |
| Full copy slows OLTP | Lower full RPS/MBps or move off-peak | Extends snapshot; grows log backlog |
| Target overloaded | Scale capacity / reduce competing workloads | Costs money, needs maintenance |
| DTS hits class limit | Upgrade class/DU if supported | Higher DTS fee |
| Cross-region bandwidth congested | Review network/region topology | Traffic costs; locality isn’t free |
| Large backlog while source is quiet | Boost apply throughput, protect destination | May cause target lag/locks if too fast |
| Uncontrolled source rate bursts | Rate-limit source producers / shrink batches | Must weigh business impact |

Never crank DTS speed to the point where **Production RDS misses checkout SLOs**. Factor both **source health** and **target freshness** into decisions.

## 12. Data Verification: Low Lag Does Not Prove Data Accuracy

Per **2026-10-12** DTS documentation, you can configure **schema verification, full data verification, and incremental data verification**, inside a task or as a dedicated verification task depending on supported modes.

### 12.1. Three Methods

| Type | Checks | Critical Limitation |
| --- | --- | --- |
| **Schema verification** | Table/column names, types/structure within supported scope | Can report diffs on hidden columns/field mappings |
| **Full data verification** | Full row count or **field validation by sampling** | Incurs cost/source reads; doesn’t always compare every byte |
| **Incremental verification** | Changes occurring inside the incremental window | Does not catch manual edits made directly on the target |

For full verification, docs state **row-count verification** skips field values; **full-field validation by row sampling** compares columns across sampled rows, typically 10–100% per task. **Matching row counts do not prove individual rows match.**

### 12.2. Easily Forgotten Limitations

- Tables over **10,000 rows lacking a PK/unique index** can be skipped in full verification.
- Incremental verification requires a PK/unique key to identify rows.
- Full and incremental verification run **independently**, starting when replication lag first hits zero depending on task type.
- External filters, column mappings, ETL transforms, or certain networks/editions can alter results or lack mode support.
- Verification can **raise CPU/IO** on source and destination. Configure **RPS/MBps rate limits** and run off-peak.
- Some verification tasks **continue billing while paused**, so track billing/lifecycle.
- Data verification **does not replace business reconciliation**: a target having updated payment statuses while revenue calculations break can still look row-equal at one layer.

### 12.3. Parallel Business Reconciliation

For Orders:

```sql
-- Run on source and target at the same cutoff/transaction consistency.
-- Never run a single COUNT at two different times while the source receives writes
-- and conclude a transient delta is data loss.
SELECT COUNT(*) AS n_orders
FROM orders
WHERE created_at >= '2026-11-28 00:00:00'
  AND created_at <  '2026-11-29 00:00:00';

SELECT currency, COUNT(*) AS n_paid, SUM(amount) AS gross_amount
FROM payments
WHERE status='PAID'
  AND paid_at >= '2026-11-28 00:00:00'
  AND paid_at <  '2026-11-29 00:00:00'
GROUP BY currency;
```

This assumes confirmed timezones and schemas; **never sum VND and USD together**. When writes are active, use DTS verification, consistent snapshots, or a **frozen cutoff/watermark** for comparison. Check counts/hashes by PK ranges and sample rows under identical normalization (`NULL`, `DECIMAL`, timezone, Unicode, BLOB).

### 12.4. Pre-Cutover Verification Gate

```text
GATE 1: Full load completed; incremental healthy
GATE 2: Data verification status success for supported objects
GATE 3: No unexplained row count or field mismatches
GATE 4: Critical business metrics/orders/payments reconciled
GATE 5: Latency below cutover threshold for sustained window
GATE 6: Source logs/backup still available; rollback plan approved
```

Never click `Ignore Error` to bypass verification failures without documented business sign-off. Some conflicts or differences come from intentional transforms/filters, yet require a **mapping contract** and explanatory report.

## 13. Schema Drift, DDL, and Incompatible Data Types

CDC moves more than DML. Production apps still deploy code and **`ALTER TABLE`** statements; if the source alters schema without compatible DTS handling, the pipeline can crash, drop columns, or write corrupted values.

### 13.1. Compatible vs. Incompatible Changes

| Change | Migration Risk | Control |
| --- | --- | --- |
| Add nullable/default column | Target lacks column, mapping differs | Versioned schema migration & verification |
| Rename column/table | DTS object mapping retains old name | Plan DDL cutover and update selected objects |
| Change `VARCHAR` → `DECIMAL` | Cast/truncation, malformed values | Test conversion on samples in strict mode |
| Change collation/charset | Unicode/case-sensitive join behavior shifts | Compatibility test and text hash normalization |
| Alter PK/UNIQUE | UPDATE/DELETE fails to locate rows | Freeze DDL, migration scripts, and re-precheck |
| Triggers/foreign-key cascades | Divergent target side effects | Test semantics, inspect DTS constraints |
| Partitioning/large objects | Differing performance and SQL support | Table-by-table plan, sample verification |

DTS MySQL synchronization docs note that during **full/incremental synchronization**, DTS may temporarily **disable session foreign-key checks/cascade operations**. Thus a source using `ON DELETE CASCADE` can diverge if CDC does not propagate child-row semantics under that scenario. **Never assume data stays consistent merely because target FK definitions match**; test cascade behavior and document constraint handling.

### 13.2. Freeze DDL During Sensitive Phases

For MySQL migration, official docs advise **against executing DDL during schema/full stages**. During the incremental stage, supported DDL operations depend on the source/dest pair; support lists do not guarantee identical behavior for all online DDL, custom SQL, triggers, and routine privileges.

Establish a **schema change freeze window**, audit CI/CD migrations, and review MaxCompute/analytics consumers if any. When DDL deployment is unavoidable, enforce change review, staging rehearsals, DTS health checks, and replay/backfill readiness.

### 13.3. Renaming/Mapping and Data Ownership

DTS supports selecting **database/table/column objects** and certain mappings. However, mapping a table to a different name does not automatically reconcile schema semantics; conflict handling via `Ignore Errors and Proceed` can silently skip rows with duplicate PKs. Using that mode without reconciliation risks silent data loss.

Never hand-edit the destination while the source remains the authoritative writer. Any missing-data repair on the target needs a runbook so incoming log apply does not overwrite it later.

## 14. Failures That Make Sync Unsafe Even When the Task Has Not Failed

### 14.1. Dual Writers (Split-Brain)

If both source and destination accept writes during a one-way DTS migration:

```text
Source update order 1001 -> PAID
Destination update order 1001 -> CANCELLED
DTS applies source change -> destination PAID (overwrites CANCELLED)
```

This is not “active-active replication”—it is a **business conflict**. Only one authoritative writer exists before cutover. The destination may only be tested with read queries or isolated synthetic data, never independent production writes until write ownership shifts cleanly.

### 14.2. DTS Auto-Retrying Tasks After Failure

In certain migration scenarios, DTS includes **automatic failed-task retry** lasting up to seven days per documentation. Post-cutover, if you fail to **stop/release the task** or revoke DTS write privileges on the destination, a self-recovering task can **overwrite new target data with stale source changes**. Stopping/releasing the DTS migration task is therefore **mandatory** in the handoff plan.

### 14.3. Slow Full Copies Due to PK-Less Tables

Missing PK/unique keys degrade full migration efficiency and skip verification. Inspect tables and work with the business owner on adding keys or alternative replication strategies. Never slap surrogate keys onto dirty/duplicate historical data without verifying semantics.

### 14.4. Idle Sources Making Displayed Lag Climb

When a source sees zero DML, the timestamp of the last change ages, causing **displayed lag metrics to drift** even with zero backlog. DTS docs mention periodic heartbeat-table updates in some **self-managed MySQL** scenarios to aid measurement. Enable heartbeats only when permitted by the connector/doc and authorized; never mix heartbeats with business data or introduce unnecessary lock/cost overhead.

### 14.5. Accidentally Deleting Internal DTS Tables

DTS may create an `increment_trx` checkpoint table on the destination in certain incremental migrations. **Never drop or truncate this table** while the task runs; doing so can crash the task or destroy its resume point. Other metadata tables vary by version—consult support before touching suspected internal objects.

## 15. Low-Disruption Cutover from RDS MySQL to PolarDB/RDS

Cutover transfers **single-writer** ownership from source to destination once full load finishes, the CDC backlog drains, and business validation passes.

### 15.1. Illustrative Timeline

```mermaid
sequenceDiagram
    participant App as Orders API
    participant SRC as Source RDS
    participant DTS as DTS
    participant DST as Destination PolarDB
    participant Ops as Operator
    Ops->>DTS: Configure schema + full + incremental
    DTS->>SRC: Read snapshot + binlog
    DTS->>DST: Full load + apply changes
    Ops->>DTS: Verify full & incremental
    Ops->>App: Pause new writes / enter maintenance mode
    App-->>SRC: Drain in-flight transactions
    DTS->>DST: Catch up to final source watermark
    Ops->>DTS: Confirm low lag + consistency
    Ops->>App: Switch connection to destination
    App->>DST: New writes + read/write smoke tests
    Ops->>DTS: Stop/release migration task after approval
```

### 15.2. Pre-Cutover Checklist

1. Application tested against target engine version, SQL mode, charset, collation, and driver.
2. Target holds enough storage/CPU/IO and **connection capacity** for peak load; indexes/permissions/SSL/VPC/whitelists finalized.
3. DTS full stage completed, incremental healthy, log retention sufficient; **data verification and business reconciliation PASSED**.
4. Maintenance window, approvers, feature flag/traffic switch, DNS TTL/connection pool restart plan ready.
5. Source backup/PITR and read-only retention schedule ready, with clear ownership for data rollback if the target accepts writes.
6. Idempotency keys in place for checkout/payment in case connection resets make transaction commits ambiguous.

### 15.3. Freezing and Transferring Write Authority

1. Enable maintenance mode or pause upstream write traffic; **wait for in-flight transactions to finish**.
2. Record the **final source high watermark** or a verified business commit marker.
3. Wait for DTS to apply through that watermark; verify row counts/critical sums and consecutive low replication lag samples.
4. Switch app DB endpoint/secrets/connection pools via the approved deployment; boot services and run smoke tests.
5. Open writes on the **destination** only after confirming zero source writers remain; never let two environments process payments concurrently.
6. After a clean observation window, **stop/release the DTS migration** or revoke DTS write rights on the target per runbook to prevent stale replay.

**RPO=0 can only be claimed** when zero writes occur after the final source watermark and all prior changes are verified at the destination; seeing “0 ms lag” once does not guarantee zero data loss.

### 15.4. Rollback Is Not Just Changing a Hostname

Once the destination accepts new writes, pointing back to the old source **drops or reverses recent transactions** without reverse sync/reconciliation. Options:

- **Before opening target writes:** switch connections back to source if consistency holds and write freeze was verified.
- **After opening target writes:** use a reverse CDC plan or business reconciliation, controlled source promotion per runbook, and an approved data-loss/compensation policy.
- For payments, refunds, inventory, and audits, never “wipe the target and retry” once real transactions have committed without reverse sync.

Explicitly mark the **point of no simple rollback** in the cutover checklist so no operator assumes a DNS flip undoes committed data shifts.

## 16. CDC for Analytics: Data Subscription, DataWorks, and Sink Semantics

Not every CDC pipeline aims to **replace an OLTP database**. Many teams use CDC to stream changes into warehouses or near-real-time search services. For Orders, an architecture might look like:

```mermaid
flowchart LR
    RDS["RDS/PolarDB OLTP"] --> DTS["DTS synchronization / change tracking"]
    DTS --> DST["Supported OLAP/NoSQL destination"]
    DTS --> SUB["DTS data subscription consumer"]
    SUB --> EVENT["Durable change-event log / buffer"]
    EVENT --> ETL["DataWorks / stream processing"]
    ETL --> DW["MaxCompute ODS, DWD, DWS"]
    DW --> BI["Hologres / BI"]
```

This is a **reference architecture**, not a claim that DTS data subscription writes directly to arbitrary queues, DataWorks, or MaxCompute. Choose a **DTS-supported source–destination pair**; with custom consumers, the application operates buffers, schema conversions, offsets, and target writes.

### 16.1. Differences from Migration

| Attribute | Migration to Compatible DB | CDC to Warehouse |
| --- | --- | --- |
| Goal | Move authoritative writer | Build analytical/serving data |
| Target structure | Usually mirrors source schema | May change grain, partitioning, denormalization |
| DELETE | Must delete exact row | May require tombstones or SCD history |
| Repeated UPDATEs | Latest value | SCD/history events vs. current snapshot per contract |
| Transactions | Preserves OLTP semantics in pair | Consumer must reconstruct transaction boundaries |
| End-to-end freshness | Tied to cutover and app health | DTS lag + ETL lag + materialization + BI cache |
| Error handling | DTS task errors, target conflicts | Dead-letter/quarantine, replay by event ID |
| Retention | Source binlog and task checkpoint | Source binlog, DTS subscription window, and downstream event log |

### 16.2. Sample Event Contract

```json
{
  "eventId": "orders-mysql:binlog-001:seq-10001",
  "source": "rds-orders-primary",
  "schemaVersion": "orders-v3",
  "table": "orders",
  "operation": "UPDATE",
  "primaryKey": {"orderId": "1001"},
  "before": {"status": "CREATED"},
  "after": {"status": "PAID"},
  "sourceCommitTimestamp": "2026-11-29T03:01:00Z",
  "sourceOffset": "example-opaque-log-position",
  "transactionId": "txn-example-01"
}
```

This is an **application-standardized envelope**, **not an official JSON schema emitted by every DTS connector**. Fields such as `transactionId`, `before`, `after`, and source offset may be unavailable across certain sources/modes. Never hinge business correctness on fields a connector does not guarantee.

### 16.3. Proper Consumer Checkpointing

```text
receive change event E with source offset O
  -> validate schema / deduplicate (sourceId, transactionId, event seq)
  -> write durable sink / process tombstone / transaction equivalent
  -> verify success or record deterministic failure
  -> ONLY THEN acknowledge/checkpoint O

if consumer crashes before ack:
  -> E may be delivered again; same idempotency key avoids duplicate effect
```

Acking offset `O` **before** sink commit risks **losing the event** on a mid-flight crash. Committing the sink then crashing before ack causes **redelivery**, making idempotency mandatory. Once subscription retention expires, replaying old offsets becomes impossible; backfill/re-snapshot or add durable event-log storage depending on architecture.

### 16.4. Data Quality and Right to Erasure

CDC must propagate `DELETE`s and privacy-deletion requests across layers. If the source purges PII while the warehouse appends snapshots indefinitely, you risk violating data-lifecycle/privacy policies. Design retention, tombstones, data-subject lookup/masking, and delete events per approved governance policies.

## 17. Network, RAM, Database Privileges, and Protecting Data in Transit

### 17.1. Minimal Model

```text
Alibaba Cloud account/project
  |
  +-- Source VPC: RDS/PolarDB private endpoint
  |        |
  |        +-- dts_source_user (read/log privileges)
  |
  +-- DTS task (approved Region and instance class)
  |        |
  |        +-- RAM control plane / service linkage authorization
  |        +-- Secure source/destination network path
  |
  +-- Destination VPC: PolarDB/RDS private endpoint
           |
           +-- dts_sink_user (schema/DML as required)
           +-- app_orders_user (after cutover)
```

Depending on Region, endpoint type, and source–destination pair, DTS connects via Alibaba Cloud instance networking, VPC, CEN, VPN, Express Connect, or supported private/public routes. With external/self-managed sources, configure connectivity and IP/CIDR whitelists accurately.

### 17.2. Permission Layers

| Layer | Proper Grant | What to Avoid |
| --- | --- | --- |
| RAM/API | Create/edit DTS tasks, view status, manage whitelists by role | Runtime service allowed to delete all DTS/RDS |
| Source DB | SELECT + binlog/replication/metadata needed for task | Long-lived root account |
| Destination DB | DDL/DML matching migration/sync phases | Permanent admin rights for DTS post-cutover |
| Network | Specific DTS CIDRs/SGs and private routes | `0.0.0.0/0` on MySQL 3306 |
| Secret lifecycle | Secrets Manager/managed credentials with rotation plan | Hardcoded passwords in job configs/screenshots |
| Encryption | SSL/TLS/secure network per endpoint | Disabling verification to “make cutover faster” |
| Governance/audit | Change approvals, logs, verification reports | Exporting raw PII to laptops/public tickets |

DTS may automatically insert its server CIDRs into source/dest whitelists on certain connection paths. DTS docs warn this expands network exposure: allow only required CIDRs, audit post-migration, and never leave public endpoints/whitelists open indefinitely.

### 17.3. Data Minimization During Migration

If analytics needs only `order_id`, `status`, and `amount`, avoid shipping `customer_phone`, `identity_number`, tokens, or raw payment payloads. DTS supports schema/table/column selection and filtering depending on the connector; verify row/filter semantics before using. **Excluding PII from analytics copies cuts risk and cost**, though never filter columns out of an OLTP migration if application logic breaks.

For sensitive data: encrypt in transit and at rest, rotate KMS/secrets, enforce Region/data-residency rules, retention, export permissions, and audit trails. Never put un-anonymized production samples into labs.

### 17.4. Governing Schema and Permission Changes

Before starting a task, store a **migration manifest**:

```yaml
# Operational tracking template; NOT an executable DTS API config.
migrationId: orders-move-20261129
source: rds-orders
destination: polardb-orders
sourceAuthoritative: true
enginePair: MySQL-to-MySQL-compatible
objects:
  - orders
  - order_items
  - payments
  - inventory
phases: [schema, full, incremental, verify, cutover]
dataOwner: orders-domain
securityApproval: required
binlogRetentionPolicy: ">= expected full + outage + catchup + margin"
dataVerification: required
rollbackPlan: reviewed
```

The manifest is a review artifact and holds no passwords. For different source/dest pairs, update DTS support scope; never copy a template blindly and assume live resources are configured.

## 18. Operations: Alerts, Runbooks, and Escalation Ownership

### 18.1. Multi-Layer Observability

| Group | Metrics / Events | Owner |
| --- | --- | --- |
| DTS task | Running/Failed, stage progress, retries, lag | Data platform/SRE |
| DTS data plane | Collect/cache/write RPS/BPS, network latency | SRE/data platform |
| Source MySQL | CPU, IO, binlog retention/headroom, long transactions | DBA |
| Destination DB | CPU, write latency, locks, free disk, max connections | DBA/SRE |
| Data correctness | DTS verification diffs, business reconciliation | Data owner/DBA |
| Application | Checkout success/latency, read-after-write, errors | App team |
| Security | Whitelist changes, role creation, credential expiry | Security/platform |
| FinOps | DTS class/duration, cross-region traffic, dual-DB overlap | Platform/Finance |

Alerts from DTS verification and **CloudMonitor** may require explicit configuration/subscription. Per DTS verification docs, defining a rule inside DTS **is insufficient** without subscribing to notifications in CloudMonitor. Test alert routing with a lab event rather than assuming “enabled” works.

### 18.2. Prioritized Runbook

1. **Lag exceeds threshold while task Running:** inspect source rate, DTS class, target apply, and network; compare against app/BI SLOs.
2. **Logs nearing retention limit:** prioritize preserving source logs and restoring apply; evaluate extending retention/source disk rather than passively waiting for recovery.
3. **DTS task Failed:** check exact error code/Quick Diagnostics, inspect source/failover/credentials/schema. Never reset a task if that wipes checkpoints and opens a log gap.
4. **Verification mismatch:** halt cutover, save the discrepancy report, compare PK ranges and post-cutoff edits.
5. **Target overloaded:** throttle full-load RPS or competing workloads, scale target conditionally; never strip constraints without testing.
6. **Unapproved schema change:** freeze DDL, evaluate restoring schema compatibility or reinitializing the object per docs.
7. **Source failover:** verify DTS tracks the new binlog topology; some self-managed MySQL tasks fail across primary/replica switches.
8. **Post-cutover app failure:** follow phased rollback/reconciliation procedures without creating split-brain writes.

### 18.3. Never Confuse Task Health with Business Readiness

A `Running` task with `lag=0` does not guarantee:

- Source and destination share identical schemas, collations, and unique constraints.
- The full dataset was verified without skipping PK-less tables.
- Business metrics show zero duplicates.
- The destination holds required users/grants/indexes/query plans for the app.
- Zero writes continue hitting the source post-cutover.

Status reports should separate **Replication Health** from **Migration Business Readiness**.

## 19. FinOps: Dual-Running Overhead and Data Transfer Costs

During online migration, **both source and destination run concurrently** for hours or days. Total cost extends well beyond the DTS instance.

| Component | Why Cost Accrues | Control |
| --- | --- | --- |
| DTS migration/sync instance | Instance class/DU, runtime, and billing mode | Size class to source delta rate and window |
| Source DB | Full scan read IO, binlog retention, log/disk growth | Off-peak runs, throttling, storage sizing |
| Destination DB | Compute, write IO, indexes/redo, storage/logs | Right-size and tune pre-migration |
| Dual-running databases | Keeping both environments for verification/rollback | Set explicit review/cleanup dates |
| Cross-region/network | VPC/NAT/CEN/VPN bandwidth/transfer, inter-region | Select cost-effective topology and path |
| Verification task | Row sampling/full checks and incremental checks | Set rate limits and audit billing |
| Monitoring/logging | CloudMonitor/SLS metrics/log retention | Tune thresholds, sampling, and retention |
| Downstream CDC | Event buffers, queues/OSS, DataWorks/MaxCompute | Retention/compaction and batch policies |
| Backfill/reinitialize | Repeated full scans, writes, job-hours | Require owner approval, avoid needless resets |

### 19.1. Qualitative Cost Formula

```text
Migration_total ≈
    DTS_instance_hours × DTS_price_by_class
  + source_database_extra_IO_and_log_storage
  + destination_database_node_hours_and_storage
  + temporary_dual_run_days × base_DB_daily_costs
  + network_transfer_and_cross_region_fees
  + verification_monitoring_backup
  + downstream_consumer_and_backfill_costs
```

This is a cost-management model, not a price quote. Actual pricing depends on Region, service, instance class, RPS/data transfer, and current tariffs. Never treat **Serverless DTS max RPS** as a performance SLA or linear billing formula.

### 19.2. Trade-Off: Upgrade Class vs. Tolerate Backlog?

Example: source averages 5,000 row changes/s while destination handles 3,000/s. Keeping a small class grows the backlog, risks binlog retention, and drags migration out for days (increasing dual-run costs). Upgrading the DTS class cuts duration and total cost only if destination and network handle it. Upgrading DTS when target IOPS is saturated raises the bill without shrinking lag. Decide using **end-to-end bottleneck metrics**, not DTS pricing alone.

### 19.3. Post-Cutover Cleanup Is a Design Step

Assign an owner and schedule after success:

- Stop/release the migration task or revoke the DTS write account on target per approval.
- Remove temporary DTS whitelist/SG rules and rotate/delete old secrets per policy.
- Decommission the old source **after** the rollback window and backup/data retention approvals expire.
- Close unneeded verification tasks where possible (remembering paused modes can still bill).
- Clean temporary storage/logs; update CMDB/asset inventory, cost tags, and endpoint docs.

**Do not delete the source the moment lag hits 0**, yet never leave parallel infrastructure running indefinitely without budget or ownership.

## 20. Lab Exercise: Full Load + CDC for Orders and Lag Control

### 20.1. Scope and Resources

Provision **two lab MySQL-compatible databases** in an authorized Alibaba Cloud account (e.g., source RDS MySQL and destination lab RDS/PolarDB) plus a **DTS migration/synchronization task** scoped strictly to test tables. Use private networking and budget alerts. Sample rows must contain zero real PII or payment data.

```text
Region:              Alibaba Cloud Region supporting the engine pair
Source:              RDS MySQL — orders_cdc_lab
Destination:         RDS/PolarDB MySQL — orders_cdc_lab
DTS migration types: Schema + Full + Incremental
Source log format:   ROW / FULL row image
Source binlog:       ON, retention suited for full + incremental
Sample tables:       orders, payments
Cutover plan:        Lab simulation; do not alter Production endpoints
Target SLO example:  incremental lag < 5 seconds while source active
```

Five seconds is an **illustrative lab threshold**, not a DTS guarantee. If provisioning resources or budget is unavailable, submit the design, sample fixtures, and expected outputs; **never claim to have executed a live migration**.

### 20.2. Prepare Source Schema and Data

Run SQL **only on the source lab**. DTS creates the target schema automatically where supported; never pre-populate conflicting primary keys when full migration is enabled:

```sql
CREATE DATABASE IF NOT EXISTS orders_cdc_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE orders_cdc_lab;

CREATE TABLE orders (
  order_id BIGINT NOT NULL PRIMARY KEY,
  customer_ref VARCHAR(64) NOT NULL,
  status VARCHAR(24) NOT NULL,
  total_amount DECIMAL(18,2) NOT NULL,
  updated_at DATETIME(6) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE payments (
  payment_id VARCHAR(64) NOT NULL PRIMARY KEY,
  order_id BIGINT NOT NULL,
  currency CHAR(3) NOT NULL,
  amount DECIMAL(18,2) NOT NULL,
  status VARCHAR(24) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  KEY idx_order_id (order_id)
) ENGINE=InnoDB;

INSERT INTO orders
  (order_id, customer_ref, status, total_amount, updated_at)
VALUES
  (1001,'cust-lab-01','CREATED',150000.00,NOW(6)),
  (1002,'cust-lab-02','CREATED',250000.00,NOW(6)),
  (1003,'cust-lab-03','CREATED', 99000.00,NOW(6));

SELECT COUNT(*) AS order_count FROM orders;
```

**Expected pre-migration source state:** three orders. Document table names/PKs and keep `customer_ref` synthetic. `payments` starts empty.

### 20.3. Verify CDC Prerequisites

```sql
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
SHOW VARIABLES LIKE 'binlog_expire_logs_seconds';

SHOW CREATE TABLE orders;
SHOW CREATE TABLE payments;
```

Record observed values, verifying **ROW/FULL** and binlog retention for the chosen task type. If not compliant, ask a DBA to adjust the **lab** per RDS/engine docs—never touch Production parameters.

### 20.4. Configure DTS Migration in the Console

1. Open **DTS → Data Migration → Create Task** (or DTS inside DMS); select Region, task name, and resource group.
2. Specify **source/destination engines, instance IDs, network access methods, accounts**. Test Connectivity and open only required whitelist CIDRs.
3. Choose **Migration Types: Schema Migration + Full Data Migration + Incremental Data Migration**.
4. Select `orders` and `payments`. Keep table/schema names aligned; **do not select Ignore Errors and Proceed** without justification.
5. Check **binlog/precheck**, target storage, PK/unique keys, source permissions, and DDL limits.
6. Pick a lab-appropriate instance class; review pricing, source/dest IO headroom, and full-transfer rate policies.
7. Once **precheck PASSES**, launch. Record task ID, full-to-incremental transition timestamp, and RPS/BPS/latency.
8. Do not resize source/dest DB specs while DTS runs without change management, as docs warn this can spike lag or lose data.

### 20.5. Test CDC Under Source Mutations

Wait for **full stage completion and healthy incremental sync**, then run this transaction on the source lab:

```sql
USE orders_cdc_lab;

START TRANSACTION;
UPDATE orders
SET status='PAID', updated_at=NOW(6)
WHERE order_id=1001;

INSERT INTO payments
  (payment_id, order_id, currency, amount, status, updated_at)
VALUES
  ('pay-lab-1001',1001,'VND',150000.00,'PAID',NOW(6));
COMMIT;

-- Test non-production INSERT and DELETE.
INSERT INTO orders
  (order_id, customer_ref, status, total_amount, updated_at)
VALUES
  (1004,'cust-lab-04','CREATED',49000.00,NOW(6));
DELETE FROM orders WHERE order_id=1003;
```

**On the destination lab**, wait for DTS catch-up then inspect:

```sql
USE orders_cdc_lab;

SELECT order_id, status, total_amount
FROM orders ORDER BY order_id;

SELECT payment_id, order_id, amount, status
FROM payments ORDER BY payment_id;
```

**Expected:** `orders` 1001=PAID, 1002=CREATED, 1004=CREATED; 1003 gone; `pay-lab-1001` appears **once** with the exact amount. Transient mismatches before incremental catches up **do not automatically indicate DTS dropped records**.

### 20.6. Measure Lag, RPS, and Root Causes

1. Record the **lag time series** before and after the transaction alongside collect/apply RPS/BPS.
2. Observe lag returning to baseline when the source goes idle; note metric jitter during idle windows.
3. Insert a **controlled small batch** into the source lab (e.g., 100–1,000 rows) under budget/rate limits. Never generate massive loads trying to “break” the instance.
4. Inspect source CPU, destination CPU, DTS instance class, and network metrics; test throttling full transfer in the **lab** to observe throughput/latency shifts.
5. Calculate approximate backlog growth/catch-up time and compare against live metrics.
6. If load generation is restricted, work through the hypothetical math in **Sections 8/11** and explain why exact latency cannot be inferred solely from an RPS ceiling.

### 20.7. Data Verification and Business Reconciliation

1. Create a DTS verification task if the engine pair supports it.
2. Select **Schema Verification**, **Full Data Verification**, or available modes; note if incremental verification is unsupported.
3. Run **row-count** and **field sampling** (if authorized and within budget); ensure source/dest align on the same logical cutoff.
4. Compare order counts, payment counts/sums by currency, and sample row values.
5. In the **lab**, introduce a controlled discrepancy at the destination **only when permitted and when the task won’t immediately overwrite it**, observe how verification reports it, then restore via an approved procedure.
6. Never paste repair/DELETE SQL from a verification report directly onto Production without review.

### 20.8. Safe Cutover Simulation

Do not alter Production traffic. In the lab:

1. Place the source into a **write-stopped state** per the exercise.
2. Wait for DTS incremental to apply through the recorded watermark and run verification.
3. Point **one test application** to the private destination endpoint and run read/write smoke tests on an approved **new key**.
4. Document that once the target accepts new writes, rollback requires reconciliation/reverse migration, **not just a DNS change**.
5. Stop/release the DTS migration per guidelines/approval so no task can overwrite destination data.
6. Clean up the lab within approved budget and retention rules.

### 20.9. Evidence to Submit

```text
Source/destination engine, Region, network:
Task ID and migration stages:
Source binlog values / retention:
Tables and PK/unique keys:
Full load start/end, elapsed time, source CPU:
Incremental capture/apply RPS/BPS:
Lag before/during/after controlled batch:
Source/dest row counts and amount checks:
Verification status, mismatches and fixes:
Final source watermark and cutover decision:
Schema changes or compatibility concerns:
Cost by DTS/source/target/network/verification:
Remaining risks and cleanup evidence:
```

## 21. Acceptance Matrix and Failure Scenarios to Simulate

| Code | Scenario | Pass Criteria |
| --- | --- | --- |
| T01 | Preflight/permissions | Engine pair supported; valid network/DB permissions |
| T02 | Binlog settings | `log_bin=ON`, ROW, FULL row image |
| T03 | Retention | Covers full + outage + backlog margin |
| T04 | Source schema | Tables have PK/unique keys and compatible types |
| T05 | Full stage | Full copy completes without breaking source SLO |
| T06 | CDC UPDATE | `orders:1001` becomes PAID on target |
| T07 | CDC INSERT | New payment arrives accurately on target |
| T08 | CDC DELETE | Order 1003 removed from target |
| T09 | No dual writes | Source writes before cutover, target after cutover |
| T10 | DTS performance | RPS/BPS/latency/target IO metrics captured |
| T11 | Backlog reasoning | Computes backlog growth, catch-up, and retention bounds |
| T12 | Idle source | Does not mistake idle metric drift for an outage |
| T13 | Full verification | Row-count/field checks run with documented limits |
| T14 | Incremental verification | Understands connector/PK requirements and support |
| T15 | Business correctness | Payment counts/amounts, currency, row samples match |
| T16 | Schema drift | DDL freeze/compatibility plan in place |
| T17 | Source failover/purged logs | Runbook exists; avoids blind restarts skipping lost data |
| T18 | Cutover gate | Lag + verification + app smoke test + frozen source writes |
| T19 | Rollback | Identifies point of no simple hostname revert and reconciliation plan |
| T20 | Security | Least-privilege RAM/DB, whitelists, secrets, TLS, audit |
| T21 | Data subscription | Checkpoint after sink commit; understands 24h window and replay |
| T22 | FinOps | Accounts for DTS/dual-run/network/storage/verification costs |
| T23 | Cleanup | No lingering DTS task able to overwrite target; temp access revoked |

**Do not induce dangerous failures in Production to tick test cases.** Scenarios like purged logs, failover, or schema incompatibility can be modeled via design docs and lab metric excerpts; claim **empirical PASS** only when genuinely executed.

## 22. Production Checklist and Anti-Patterns to Eliminate

### 22.1. Pre-, Mid-, and Post-Migration Checklist

- [ ] Assign owner, RPO/RTO targets, replication lag SLO, and business-approved freshness SLO.
- [ ] Verify source–destination engine/version/Region pair in DTS docs and run compatibility tests.
- [ ] Select the right mode: **migration**, **continuous synchronization**, or **subscription**.
- [ ] Online migration uses **schema + full + incremental in one DTS task** where supported.
- [ ] Verify PK/unique keys, `ROW/FULL` binlog, and safe log retention.
- [ ] Size source/DTS/destination/network and plan full-copy throttling.
- [ ] Fix critical precheck failures; never ignore under timeline pressure.
- [ ] Freeze source DDL during schema/full stages and maintain a migration manifest.
- [ ] Prevent independent production writes to the destination before cutover.
- [ ] Monitor DTS performance across collect/cache/write modules, RPS/BPS/lag.
- [ ] Alert on climbing lag, backlog growth, source binlog headroom, and target saturation.
- [ ] Never equate lag 0 alone with complete and accurate business data.
- [ ] Run DTS verification in the right mode without overlooking PK-less skips and limits.
- [ ] Reconcile business totals/row counts/key samples at the **same cutoff**.
- [ ] Handle `DELETE`s, foreign-key cascades, and schema drift.
- [ ] Data subscription consumers commit sinks before ACK/checkpoint and maintain replay/retention plans.
- [ ] Cutover includes write freeze, final watermark, smoke tests, approvals, and fallback plan.
- [ ] Plan post-cutover DTS task stop/release and revocation of temporary write privileges.
- [ ] Define the **point of no simple rollback** once the destination begins accepting writes.
- [ ] Protect sensitive data via VPC, RAM, DB permissions, TLS, secrets, and masking.
- [ ] Budget DTS fees, dual-running DBs, log storage, network, verification, and cleanup.
- [ ] Maintain runbooks for DTS Failed, expired log retention, target bottlenecks, prolonged lag, and verification mismatches.

### 22.2. Common Anti-Patterns

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| Full-only while source accepts writes | Post-snapshot changes can be missed | Combine full + incremental or freeze writes |
| Creating separate CDC a day after full | Changes in the gap are lost | Single task with consistent snapshot/log boundary |
| Binlog in STATEMENT/MIXED mode | Connector may fail to capture row changes | `ROW`/`FULL` per DTS requirements |
| Binlog retention too short | Logs purged before catch-up | Size retention for full + outage + backlog |
| No PK/unique keys | Slow full load/verification, broken row mapping | Design keys/compatibility before migrating |
| Watching only `Running` or low lag | Corrupted or missing data goes unnoticed | Verification + business reconciliation |
| Throttling full load without checking CDC backlog | Stretches migration close to log expiry | Compute end-to-end retention headroom |
| Scaling DTS DUs when target IO is maxed | Higher bill without lower lag | Locate bottleneck via RPS/BPS/IO |
| Allowing writes on both source and destination | Conflicts/split-brain and lost updates | Single writer with cutover gate |
| Comparing COUNTs at two different timestamps | False alarms or masked data loss | Consistent cutoff and DTS verification |
| Acking subscription before sink commit | Lost changes on consumer crash | Commit sink first, then ACK/checkpoint |
| Dropping CDC DELETE events | Destination retains deleted rows | Propagate tombstones/deletes per contract |
| Uncontrolled DDL during schema/full stages | Task crashes / schema mismatch | DDL freeze and staged migrations |
| Ignoring precheck/PK conflicts without review | Skipped rows or corrupted numbers | Fix root causes and verify |
| Forgetting to stop DTS migration post-cutover | Auto-retry can overwrite destination | Stop/release/revoke write privileges |
| Rolling back via URL flip after target writes | Loses new transactions on target | Approved reverse sync/reconciliation |

## 23. Official Alibaba Cloud Reference Documentation

The links below reflect official DTS documentation updated in **2026**. Quotas, syntax, and supported database pairs vary by Region, edition, source/destination, and console version. Always consult the exact guide for your **engine pair** before Production execution.

- [What is Data Transmission Service (DTS)](https://www.alibabacloud.com/help/en/dts/product-overview/what-is-dts) — full load and incremental capture architecture.
- [DTS synchronization scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/data-synchronization-scenarios) — synchronization types and supported sources/destinations (2026-06).
- [Configure a migration task — new DTS console](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console) — schema/full/incremental options, precheck, and privileges.
- [Configure migration in a dedicated cluster](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-data-migration-task) — MySQL `ROW/FULL` binlog, retention, and DDL limits (2026).
- [Create migration task — classic console](https://www.alibabacloud.com/help/en/dts/getting-started/create-a-data-migration-task) — incremental migration lifecycle and cutover.
- [DTS product terms and metrics](https://www.alibabacloud.com/help/en/dts/product-overview/terms) — synchronization latency, timestamp range, subscription checkpoint (2026).
- [How to monitor task performance](https://www.alibabacloud.com/help/en/dts/user-guide/monitor-task-performance) — full/incremental metrics, collection/cache/write topology (2026-08).
- [View synchronization link performance](https://www.alibabacloud.com/help/en/dts/user-guide/view-the-connection-status-and-performance-of-data-synchronization) — RPS/BPS and network latency (2026-09).
- [Troubleshoot incremental latency](https://www.alibabacloud.com/help/en/dts/support/an-incremental-migration-or-synchronization-task-of-dts-is-delayed) — source/instance/target bottlenecks (2026-09).
- [View DTS Insight latency messages](https://www.alibabacloud.com/help/en/dts/user-guide/view-latency-of-the-dts-insight) — diagnostics when lag exceeds 600s (2026-09).
- [DTS Serverless instance specifications](https://www.alibabacloud.com/help/en/dts/product-overview/specifications-of-serverless-instances) — reference DUs and RPS, no SLA guarantee (2026-03).
- [Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification) — schema/full/incremental, quota/rate-limiting, and limitations (2026-10).
- [View data verification results](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details) — differences, rechecks, and report retention (2026-09).
- [DTS FAQ](https://www.alibabacloud.com/help/en/dts/faq) — latency, task precheck, performance (2026-08).
- [Data synchronization FAQ](https://www.alibabacloud.com/help/en/dts/support/data-synchronization-issue) — metric definitions and FAQ (2026-10).
- [Data migration issues](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues) — `increment_trx`, separate full/incremental, and missing PKs.
- [Synchronize an entire instance](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-entire-instance) — FK/cascade operations, idle heartbeats, self-managed MySQL.
- [Change tracking FAQ](https://www.alibabacloud.com/help/en/dts/support/advanced-configuration-problem-set) — CDC subscription and consumer behavior (2026-09).
- [Fix expired subscription checkpoint](https://www.alibabacloud.com/help/en/dts/data-subscription-fails-after-the-sdk-is-restarted) — 24-hour subscription channel retention (2026-06).
- [Reset/reconfigure synchronization task](https://www.alibabacloud.com/help/en/dts/user-guide/reset-a-dts-instance) — resynchronizing objects and reset caveats (2026).
- [DTS common errors](https://www.alibabacloud.com/help/en/dts/support/common-errors-and-troubleshooting/) — binlog image, network, task troubleshooting.

**Implementation note:** Hostnames, schemas, RPS figures, SLO thresholds, IDs, timestamps, and Orders data in this lesson are illustrative examples, not verified live account configs. Mutating SQL statements belong strictly in lab databases. **A sound full load + CDC plan guarantees zero gap between snapshot and logs, preserves sufficient retention, measures backlog, verifies outcomes, and transfers write ownership exactly once via an auditable procedure.**
