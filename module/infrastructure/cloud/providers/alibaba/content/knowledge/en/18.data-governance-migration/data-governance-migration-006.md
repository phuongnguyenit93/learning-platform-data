# Database Cutover and Data Rollback Strategies on Alibaba Cloud

## Learning Objectives

After this lesson, learners can:

1. Distinguish **migration**, **synchronization**, **cutover**, **rollback**, **roll-forward**, **backup restore**, and **disaster recovery** in data systems.
2. Choose between **offline migration** and **full + incremental migration** using **Data Transmission Service (DTS)**, setting **RTO/RPO** targets and realistic write-interruption bounds.
3. Design a **source → destination** stream alongside **reverse migration** so a safe return path exists after the application writes new data on the target.
4. Apply **single-writer, write freeze, quiesce/drain, and fencing**, verifying replication lag, active write sessions, and ownership handoff before switching endpoints.
5. Build a **schema/data/permissions/constraints** verification checklist, reconciling row counts, monetary totals, and transaction IDs while respecting **DTS Data Verification** limits.
6. Execute a plan switching Spring Boot on **ECS/ACK** to a new RDS: secrets, JDBC/HikariCP, DNS, caches, background jobs, outbox, queue consumers, and retry/idempotency.
7. Classify failures to choose **pre-write rollback**, **post-write rollback via reverse sync**, **roll-forward**, or **PITR/restore** without overwriting valid transactions.
8. Author a runbook complete with **go/no-go gates, owners, monitoring, abort criteria, timelines, costs, and cleanup checklists**.

## 1. Context: Database Cutover Is Transferring Write Authority, Not Just Swapping a URL

An e-commerce application in the **CLOUD_PROVIDERS_ALIBABA** module runs Spring Boot APIs on ECS or ACK, RDS MySQL for orders, Tair/Redis for catalog caching, OSS for images, ALB for ingress, and EventBridge/Kafka/RocketMQ for events. The enterprise wants to migrate a **self-managed MySQL on ECS** to **ApsaraDB RDS for MySQL**, or move an older RDS to a newer RDS version/Region.

The problem goes far beyond copying millions of rows and editing `jdbc:mysql://...`. In real operations, you also face:

- In-flight transactions and pooled connections during the write-path swap.
- Background jobs, cron tasks, queue consumers, and payment webhooks still calling the old DB.
- Stale caches and read-only replicas holding outdated values.
- Divergence between the two databases caused by replication delay or out-of-band edits.
- Requests that committed on the DB right before the app hit a timeout during connection switching.
- Once the target accepts new orders, **reverting to the old source without reverse synchronization loses those new orders**.

Treat cutover as **transferring official write-source authority** across an observed boundary with a tested return path.

~~~mermaid
flowchart LR
    USER["User / API clients"] --> LB["ALB + Spring Boot API"]
    LB -->|"Before cutover: write source only"| SRC["Source DB: ECS MySQL"]
    SRC -->|"DTS schema + full + incremental"| DEST["Destination DB: RDS MySQL"]
    LB -. "After cutover: write destination only" .-> DEST
    DEST -. "DTS reverse incremental post-cutover" .-> SRC
    SRC --> BACKUP["Source backup / binlog"]
    DEST --> DESTBACKUP["Destination RDS backup / PITR"]
~~~

**Diagram is illustrative.** When source and target hold substantial data or differ in engine/version, DTS configuration, reverse migration, and data verification vary. Never assume every database pair supports bidirectional incremental sync or identical schema mappings.

### 1.1. Core Terminology

| Term | Meaning | Common Pitfall |
| --- | --- | --- |
| **Data migration** | Copies schema and data from A to B | Assuming snapshot copy catches ongoing writes |
| **Incremental migration/CDC** | Applies post-full changes via binlog/WAL | Assuming a single lag=0 reading means the system is ready |
| **Cutover** | Moves app traffic/write authority from A to B | Changing only the hostname while forgetting queues/workers |
| **Application rollback** | Reverts code/config/traffic | Does not equate to rolling back database state |
| **Data rollback** | Returns data state/ownership to an appropriate anchor | Restoring an old backup and wiping new writes |
| **Reverse migration** | Syncs changes on B back to A post-cutover | Letting A and B accept app writes simultaneously |
| **Roll-forward** | Fixes issues on B to stay on B | Always forcing rollback to A even after B took live writes |
| **Restore/PITR** | Recovers DB to a point prior to a logic bug | Assuming an HA standby preserves data from before a `DELETE` |
| **RTO** | Maximum acceptable service interruption duration | Measuring only DTS task execution duration |
| **RPO** | Maximum acceptable data loss measured in time | Assuming RPO=0 simply because DTS reports low lag |

### 1.2. State Before and After Cutover

~~~mermaid
stateDiagram-v2
    [*] --> SOURCE_ACTIVE
    SOURCE_ACTIVE: App writes Source\nDTS Source to Destination
    SOURCE_ACTIVE --> WRITE_FROZEN: Gate approved + freeze writes
    WRITE_FROZEN: No new app writes\nDrain old transactions
    WRITE_FROZEN --> SOURCE_ACTIVE: Abort before cutover
    WRITE_FROZEN --> REVERSE_READY: Forward caught up + paused\nReverse sync Running
    REVERSE_READY --> DEST_ACTIVE: Switch config + resume writes to Destination
    DEST_ACTIVE: Destination sole app writer\nReverse Destination to Source
    DEST_ACTIVE --> ROLLBACK_FREEZE: New destination fails validation
    ROLLBACK_FREEZE --> SOURCE_ACTIVE: Drain + reverse catch-up\nSwitch app back
    DEST_ACTIVE --> FINALIZED: Observation period passes
    FINALIZED: Destination permanent source of truth\nRetire reverse sync deliberately
~~~

Invariant throughout: **only one database accepts application writes at any point in time**. During reverse sync, **DTS performs controlled technical writes to the old source**, while legacy business writers remain blocked. Never mistake “replication writing to the old source” for allowing apps to dual-write to both databases.

## 2. Choosing a Migration Strategy by Downtime and Risk

### 2.1. Offline Migration: Simple Yet Downtime Scales with Data Size

~~~text
Stop application writes
  → Backup/export/copy schema + all data
  → Validate data
  → Change database endpoint
  → Start application writes on destination
~~~

Suitable when the database is small, maintenance windows are explicit, and downtime is acceptable (e.g., labs or internal systems). If you select **schema + full data migration only in DTS**, you must **halt source writes during the copy**, because DTS does not track post-snapshot changes to keep the target synced.

### 2.2. Online-Assisted: Full + Incremental with a Brief Write Freeze

~~~text
App writes Source                 Source → Destination: schema/full
App continues writing Source      Source → Destination: incremental CDC
                                   ↓ low replication lag
Freeze/stop ALL app writes        Drain transactions; lag reaches 0
Pause forward DTS                 No app writes anywhere
Start reverse DTS                 Destination → Source incremental
Switch app endpoint               App starts writing Destination only
Observe/validate                 Reverse keeps Source recoverable
~~~

This shrinks **write downtime** because hours or days of bulk copying happen before cutover. Yet a **cutover window** still remains for draining, final catch-up, validation, reverse setup, endpoint switching, and app warm-up.

**Do not call this zero-downtime by default.** Per DTS’s **Switch workloads (2026)** guide, the standard workflow still requires pausing application writes. Truly uninterrupted 24/7 writes require custom dual-write conflict resolution, queue-first/inbox/outbox patterns, and distributed consistency—standard DTS migration does not provide that automatically.

### 2.3. Comparison Table

| Criterion | Offline Full-Only | DTS Full + Incremental | Dual-Write Two App Writers |
| --- | --- | --- | --- |
| Write downtime | Depends on copy + validation | Mostly drain + catch-up + switchover | Potentially minimal, yet extremely complex |
| Complexity | Low–medium | Medium–high | Very high |
| Cost | RDS/source, maintenance window | DTS incremental, reverse, verification, storage | Extensive consistency machinery and ops overhead |
| Key risk | Writes occurring mid-copy | Lag, rogue writers, reverse link unready | Races/conflicts and duplicate side effects |
| Pre-target-write rollback | Simple | Relatively simple | Hard |
| Post-target-write rollback | Must copy new data back | Planned reverse incremental | Complex conflict/ownership handling |
| Best fit | Labs, long maintenance windows | Typical production migrations | Only with proven distributed systems engineering |

### 2.4. Cutover Window and SLO

Distinguish components:

\[
T_{\mathrm{cutover}}
 \approx T_{\mathrm{drain}}+
T_{\mathrm{catchup}}+
T_{\mathrm{reverse\_setup}}+
T_{\mathrm{switch}}+
T_{\mathrm{smoke}}.
\]

This is a **planning model**, not a guaranteed formula. In practice, much of the reverse task prep can happen ahead of switchover where supported, yet you must still verify offsets and ensure **no conflicting bidirectional writes**.

For example, to meet a **10-minute** RTO target: schedule off-peak, implement a **write-maintenance mode** feature flag, pre-provision target DB and secrets, test Hikari reconnects, and enforce a **no-go** trigger if DTS lag fluctuates. Never measure duration solely from clicking Switch until RDS shows Running.

## 3. Roles of DTS, DMS, and RDS in Cutover

### 3.1. Data Transmission Service (DTS)

Alibaba Cloud DTS offers these task types:

| Task Type | Purpose | Relation to Cutover |
| --- | --- | --- |
| **Schema Migration** | Migrates table/view/index/trigger definitions per engine support | Prepares target structure |
| **Full Data Migration** | Copies existing historical data | Seeds baseline dataset |
| **Incremental Data Migration** | Streams post-full log changes | Keeps target caught up while source serves writes |
| **Data Synchronization** | Continuous sync, including two-way on eligible pairs | For long-lived synchronization |
| **Data Verification** | Compares schema, full rows/fields, incremental mutations | Gate proving data accuracy |
| **Change Tracking** | Streams changes to downstream consumers | Supports event pipelines; does not replace cutover tasks |

**Migration** and **synchronization** are distinct task types and cannot convert directly into one another. This lesson prioritizes **DTS Data Migration** for MySQL-to-MySQL because the **Workload switchover procedure (2026)** provides a clear sequence: **pause forward migration → create reverse incremental migration → switch workloads**.

### 3.2. DMS Is Not an Automatic Cutover Engine

**Data Management (DMS)** manages schemas, SQL changes, permissions, data change tickets, auditing, and certain SQL rollbacks. Use DMS to:

- Approve risky DDL or DML during preparation.
- Track configuration/data change tickets under governance.
- Inspect historical mutations via **Data Tracking** while MySQL binlogs remain available.
- Generate or manage **rollback tickets** for eligible data changes.

A **DMS rollback ticket** and **DTS reverse migration** solve different problems: tickets undo specific SQL/row edits, whereas reverse DTS **streams post-cutover mutations from the new DB back to the old DB** within task limits.

### 3.3. RDS Backup/PITR Is an Independent Safety Layer

For RDS MySQL, data backups + log backups restore to a **new instance** or target timestamp per service capabilities. Backups are essential when:

- Faulty schema/data edits replicate via DTS to both databases.
- The migration task breaks, or reverse lag grows unacceptably or fails to apply.
- You need a historical snapshot for forensics/reconciliation.

**PITR is not a default way to “revert to the old DB”** after the target records thousands of valid new orders. Rolling back to an earlier timestamp without preserving new writes loses valid transactions; use reconciled recovery, merging, or compensation instead.

### 3.4. Common Architectures

~~~mermaid
flowchart TB
    subgraph REGION["Alibaba Cloud Region"]
      APP["ALB + ECS/ACK Spring Boot"]
      OLD["Self-managed MySQL/ECS or old RDS"]
      NEW["New RDS MySQL"]
      DTS["DTS Migration Task"]
      VERIFY["DTS Data Verification"]
      APP -->|"Before"| OLD
      OLD --> DTS
      DTS --> NEW
      VERIFY -. "Compare" .-> OLD
      VERIFY -. "Compare" .-> NEW
    end
    APP -. "After Cutover" .-> NEW
    NEW -. "Reverse DTS, incremental" .-> OLD
    NEW --> BAK["RDS Backup / PITR"]
~~~

For **cross-account/cross-Region/self-managed/on-prem** setups, verify supported DB links, network access methods, cross-account RAM trust, log retention, and data transfer fees beforehand.

## 4. Preflight: Dependency Inventory Before Copying Data

### 4.1. Read/Write Path Inventory

Many cutovers fail because teams update **`orders-api`** while forgetting **`invoice-worker`** or **reconciliation cron jobs** still writing to the old DB.

| Component | Reads DB | Writes DB | What to Switch / Lock at Cutover? |
| --- | --- | --- | --- |
| Spring Boot `orders-api` ECS/ACK | Yes | Yes | Secrets/endpoints, Hikari pools, readiness |
| Payment webhook service | Yes | Yes | Stop intake or enqueue safely |
| Invoice/outbox worker | Yes | Yes | Pause/finish pending jobs; prevent double execution |
| Scheduler/CronJob | Yes | Yes | Freeze, mark epoch |
| Kafka/RocketMQ consumers | Yes | Yes | Pause consumption; record offsets/DLQs |
| Admin console / DMS jobs | Yes | Yes | Change freeze; block ad-hoc DDL/DML |
| BI/report readers | Yes | No | Switch read-only endpoints after validation |
| Tair cache | Varies | Varies | Invalidate/version namespaces; never treat cache as truth |
| Search index / ES sink | Yes | Yes | Rebuild/reconcile index as needed |
| DTS source→destination | Yes | Writes dest | Drain and pause at exact anchor |
| DTS reverse destination→source | Yes | Writes source | Start only when cutover sequence permits |

**Every writer needs an owner and a verifiable shutoff mechanism.** “Disabling ALB traffic” **does not stop** background workers, on-prem scripts, DB scheduled events, or operators running raw SQL.

### 4.2. Dependencies Outside the Database

- **OSS:** media/object key references, metadata, and lifecycles live outside MySQL.
- **Tair/Redis:** session/cache namespaces may hold values sourced from the old DB.
- **Kafka/RocketMQ/EventBridge:** queued backlogs and consumer offsets may process after cutover.
- **Function Compute/SAE/ACK:** functions and batch containers outside the API cluster hold separate configs.
- **KMS/Secrets Manager:** secret rotation and injection for the new endpoint.
- **PrivateLink/VPC/Security Groups:** app pods must reach target RDS via its private endpoint.
- **CloudMonitor/SLS/ARMS:** logs and traces need database role/epoch tags for reconciliation.
- **Data pipelines:** DTS CDC differs from Flink/MaxCompute sinks carrying independent lag.

Changing DB instances can alter behavior of **RDS read-only replicas, Database Proxy, triggers, scheduled events, stored procedures, SQL modes, collations, users, grants, and extensions**. Inventory every object instead of assuming tables represent the entire footprint.

## 5. MySQL Technical Prerequisites Before Using DTS

### 5.1. Source and Destination Preflight Matrix

| Area | Condition to Verify | If Missing |
| --- | --- | --- |
| **Supported link** | MySQL engine/version, source/target type, Region, access method supported by DTS | Pick another path / upgrade version |
| **Primary/unique keys** | Tables have a PK or genuinely unique UNIQUE key | Slow full migration, duplicates, limited verification |
| **Binary logging** | Incremental source MySQL uses **`binlog_format=ROW`**, **`binlog_row_image=FULL`** | DTS precheck fails or misses change images |
| **Binlog retention** | RDS MySQL retains **at least 3 days, 7 recommended**; self-managed **at least 7 days** per 2026 DTS docs | Offsets purged during lag/outage |
| **Database accounts** | Source DTS user has `SELECT`/replication grants; destination has required schema/DML write grants | Auth/precheck failures |
| **Network** | Source/target private connectivity, IP whitelists / Security Groups | Connectivity check fails |
| **Schema compatibility** | SQL modes, charset/collation, casing, timezone, data types, functions | Insert/comparison errors |
| **Data quality** | NULLs/duplicates, FK integrity, missing PKs, oversized rows, corrupted values | Copy/verification fails |
| **Capacity** | Source read IOPS/CPU, target write IOPS/storage, bandwidth, binlog growth | Climbing lag or OLTP degradation |
| **Backup** | Valid full/log backups/PITR plus at least one restore drill | No recovery path for logic errors |
| **Application** | Hikari/JDBC, secrets, idempotency, read/write paths, pool sizing | App cutover fails despite DTS finishing |
| **Monitoring** | DTS latency, errors, RDS CPU/QPS, API p95/5xx, order ledger watermark | Blind switchover decisions |
| **Change freeze** | DDL, DMS scripts, scheduled jobs/ETLs, DB event writers | Schema divergence / dual writes |

**DTS limits depend on the exact source/destination pair**—do not infer from this table that PostgreSQL/Oracle/SQL Server use binlogs or identical grants. PostgreSQL relies on **WAL/logical replication**; cross-engine migrations also need separate type-mapping and reverse-link verification.

### 5.2. Inspecting MySQL Settings via Read-Only SQL

On a lab database or with an authorized monitoring account:

~~~sql
-- Pre-cutover observation queries; modify zero data.
SELECT @@version AS mysql_version, @@version_comment AS edition;
SHOW GLOBAL VARIABLES LIKE 'binlog_format';
SHOW GLOBAL VARIABLES LIKE 'binlog_row_image';
SHOW GLOBAL VARIABLES LIKE 'log_bin';
SHOW GLOBAL VARIABLES LIKE 'time_zone';
SHOW GLOBAL VARIABLES LIKE 'lower_case_table_names';
SHOW GLOBAL VARIABLES LIKE 'sql_mode';

-- Active connections:
SHOW PROCESSLIST;

-- Row count on a small dataset (avoid scanning massive tables without approval):
SELECT COUNT(*) AS row_count FROM shop_lab.orders_lab;
~~~

**`SHOW PROCESSLIST`** reflects only active sessions at query time and may be filtered by privileges; it never proves no future writer can connect. **Combine stopping writers + fencing + sustained observation.**

**Never alter production `binlog_format` or retention** without change approval. Changes can trigger restarts, consume extra disk, and affect backup/PITR chains. Size storage and retention so backlogs never outlast binlogs.

### 5.3. Binlog Retention and Mid-Migration Gaps

Example:

~~~text
Source MySQL generates binlog ≈ 8 GiB/day
Task fails or stays paused for 5 days
Expected additional binlog ≈ 40 GiB

If retention is only 3 days:
  Old offset may already be purged
  → Incremental task cannot resume cleanly
  → Must re-evaluate data/migration plan instead of ignoring the gap
~~~

A DTS task showing **`Running`** yet chronically lagging can still hit binlog expiry, especially on IOPS-starved targets. Monitor **source binlog disk consumption, oldest retained log, DTS lag/offset, and retries**—not just `% full migration`.

### 5.4. DDL Freeze and Side-Effecting Objects

Per DTS MySQL limits, avoid running table-altering DDL during **schema/full migration**. Certain external online DDL tools creating temporary shadow tables are unsupported by DTS and can drop data or fail tasks even while the DB stays online.

Checklist of objects to review:

- **Triggers** can fire when DTS applies changes and duplicate side effects; DTS uses dedicated trigger migration workflows at the right stage.
- **Events/scheduled database jobs** on the target can execute alongside the source and create rogue writes.
- **Stored procedures/views** may carry differing **`DEFINER`/`INVOKER`** and grants.
- **Foreign keys** affect full import order and cascade writes.
- **`AUTO_INCREMENT`** counters/sequences may lag behind actual max IDs at cutover.
- **Collation/case sensitivity** can trigger unique collisions at the target.
- **Decimal precision, timezones, zero dates, and JSON** directly affect business logic.

Enabling schema migration in DTS **does not mean migrating all DB users, passwords, roles, events, triggers, and security policies**. Verify via schema diffs and live tests. In some environments, **database account migration** is a separate feature/procedure.

### 5.5. Never Write Directly to Destination While Source→Destination Syncs

**Rule:** While **source-active**, the destination is a **DTS-managed replica**, never open to direct user writes.

Why:

- Target-only edits can be **overwritten by DTS incremental** when the source updates that PK.
- During full migration, PK collisions in certain modes **retain the target row and skip the source row**, silently diverging datasets.
- Target DDL/table drops can crash the task.
- Colliding IDs, triggers, and defaults create irreconcilable states.

During task creation, choose **Precheck and Report Errors** if target tables already exist. **`Ignore Errors and Proceed`** is high-risk and must never be clicked merely to bypass precheck.

### 5.6. Preparation Go/No-Go

**Do not cut over** if any of these remain unresolved:

- DTS precheck failed or unaddressed alerts impact consistency.
- Complete inventory of all business writers is unverified.
- Working backups/PITR or a post-cutover data recovery plan is missing.
- Source binlog purge sits dangerously close to current lag.
- Target schemas, primary keys, or user privileges are incomplete.
- Application connectivity, transactions, and payment webhooks fail target testing.
- No on-call owner holds the change window, abort rules, and rollback authority.

## 6. Pre- and Post-Cutover Data Verification

### 6.1. Three Distinct Verification Layers

Per **DTS Configure data verification (2026-10-12)**:

| Layer | What It Compares | Weakness If Used Alone |
| --- | --- | --- |
| **Schema Verification** | Selected object names/types/definitions | Identical schemas can hold divergent rows |
| **Full Data Verification** | Row counts or sampled row fields | Sampling leaves unsampled rows unverified |
| **Incremental Data Verification** | Mutations flowing through incremental DML | Misses older rows or manual out-of-band target edits |

**Matching `COUNT(*)` values do not prove identical data.** One overcharged row and one undercharged row can yield identical sums; combine **row-level sample/full comparisons** with **business aggregates** at a common anchor.

### 6.2. Proper Timing for Comparisons

While the source accepts writes, two `SELECT` queries taken moments apart can disagree even when DTS works flawlessly. To compare accurately:

1. Anchor on a **source cutoff watermark** (log position/timestamp/monotonic event ID), not wall-clock guesses.
2. For online verification, account for **near-zero incremental lag** and the validation window.
3. At final freeze, wait for source write transactions to drain.
4. Wait for DTS to apply all changes; verify stable lag/offsets per docs.
5. Run **business invariants** across the exact frozen dataset.
6. Verify zero out-of-band source writes occurred post-freeze.

For huge systems, running full-table row scans during the freeze window is too slow; run **schema/full verification beforehand**, keep incremental verification active, run **targeted critical checks** inside the brief freeze window, and continue reconciling post-switch.

### 6.3. Sample SQL Business Verification

Example for `shop_lab.orders_lab` on source and target, executed strictly in a lab environment:

~~~sql
-- Run identical SQL separately on source and destination
-- after establishing the same cutoff with zero new writes.
SELECT
  COUNT(*) AS total_orders,
  COUNT(DISTINCT order_id) AS unique_orders,
  SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END) AS paid_orders,
  COALESCE(
    SUM(CASE WHEN status = 'PAID' THEN amount ELSE 0 END), 0
  ) AS gross_paid_amount,
  MAX(order_id) AS max_order_id
FROM shop_lab.orders_lab;

SELECT order_id, customer_id, status, amount, updated_at
FROM shop_lab.orders_lab
WHERE order_id IN (1001, 1002, 1003)
ORDER BY order_id;
~~~

**Note:** payments can transition or refund after cutover; this measures illustrative **gross paid** totals, not full accounting settlement. Explicitly standardize currency units, timezones, refunds, cancellations, and source of truth.

### 6.4. PK and Object Verification Limits

2026 DTS documentation notes:

- Does not verify tables **exceeding 10,000 rows without a PK/unique index** per applicable mode.
- **Incremental verification** is unavailable without an eligible PK/unique key.
- Certain cases do not support **materialized views, multi-table merging, or classic networks**.
- Full verification places extra **read load** on both source and destination; run off-peak.
- Verification inspects **only selected objects and scopes**, not omitted tables or external systems.

Therefore **a green DTS task and matching `COUNT(*)` are not business certification**. Audit exclusions, failed checks, skipped tables, and key identities.

### 6.5. What Must the Reconciliation Record Archive?

| Field | Example |
| --- | --- |
| Migration job ID | `dts-shop-order-migration-lab` |
| Cutoff marker | Source binlog file/position, GTID, or event watermark |
| Source/target schema version | `shop_schema_v7` |
| Verified tables | `orders`, `order_items`, `payments`, `outbox` |
| Full verification | Complete, 0 mismatches; state method |
| Incremental verification | Lag/offset at anchor |
| Business aggregates | Paid orders, revenue, balances |
| Sample critical IDs | Order IDs before/after cutoff |
| Exceptions | Skipped tables, mismatched rows, manual fixes |
| Approvers | DBA + application owner + data owner |

In live systems, reconciliation logs/queries must never print cleartext PII, tokens, or payment details. Store **hashes/aggregates/metadata** per audit policy.

### 6.6. Load and Cost Impact of DTS Verification

Row-count verification is lighter than field-level checks; per verification billing docs, **Verify based on number of table rows** is free, whereas **full-field row sampling** bills by verified volume. Incremental verification can also bill **even while paused** depending on task type. Beyond DTS fees, verification `SELECT`s consume RDS I/O.

Treat verification as a **scheduled operational activity**, never blindly running full 2 TB scans and `COUNT(*)` mid-sale without throttling.

## 7. Standard Cutover Runbook: Source MySQL → Target RDS MySQL

This runbook follows **DTS Switch workloads / Workload switchover procedure (2026)** for **Data Migration with schema + full + incremental**. Menus vary between classic/new DTS consoles and DMS; always confirm actual task type and state.

### 7.1. Role Assignments During the Change Window

| Role | Responsibility |
| --- | --- |
| **Incident / Change Commander** | Issues go/no-go calls, tracks timeline, aborts on threshold breaches |
| **Source DBA** | Controls source writers, binlogs, active transactions, backups |
| **Target DBA** | Manages schema/permissions, RDS resources, reverse migration sink |
| **DTS operator** | Monitors forward task, pauses it, starts reverse incremental, tracks lag/errors |
| **Application owner** | Freezes APIs/jobs, updates endpoints/secrets, refreshes Hikari, runs smoke tests |
| **Data/Finance owner** | Verifies revenue/orders, signs off on discrepancies |
| **SRE/on-call** | Monitors CloudMonitor/SLS/APM, alerts, and traffic shaping |
| **Security owner** | Reviews whitelists/RAM/credentials and post-cutover audit |

**One single person holds authority to call GO**, supported by one emergency escalation channel. Never allow sub-teams to swap endpoints or launch reverse sync independently outside the runbook.

### 7.2. Pre-Start State

~~~text
SOURCE ACTIVE
  App writes          → SOURCE DB
  Forward DTS reads   → SOURCE DB
  Forward DTS writes  → DESTINATION DB
  Reverse DTS         → Not started
  App writes to DEST  → Forbidden
~~~

Entry criteria:

- DTS passed precheck; schema/full migration finished; **incremental migration Running**.
- Steady low lag (e.g., docs suggest **under 5 seconds** before scheduling).
- Source binlog retention/backups sufficient; target RDS and app connectivity healthy.
- Valid DTS data verification completed with **zero unresolved critical mismatches**.
- Reverse link confirmed supported with credentials ready.
- All app writers ready to freeze within the approved window.

### 7.3. Phase A — Freeze Application and Drain Writes

**Never flip DNS first and stop source writes afterwards.** Follow this order:

1. Enable **write-maintenance mode**: block or safely queue DB-mutating `POST`/`PUT`/`PATCH`/`DELETE` endpoints; reads may continue if business approves, ensuring read paths never start write transactions.
2. Pause **Kafka/RocketMQ consumers, scheduled jobs, background outbox publishers, FC event functions**, imports, and admin DML.
3. Wait for in-flight requests to finish or hit deadlines; safely roll back open hanging transactions per policy.
4. Check **`SHOW PROCESSLIST`** and active connection/transaction metrics for lingering source write sessions; note **DTS sessions** appear too—never mistake DTS accounts for business writers.
5. For stubborn writers, enforce **account/role or network-level fencing** per change plan while preserving DTS and DBA access.
6. Record the **cutover epoch/source watermark** and observe briefly to confirm zero further business writes.

Sample log state:

~~~yaml
cutover:
  epoch: "migration-2026-11-29-001"
  old_writer: "source-mysql"
  business_writes_frozen: true
  all_consumer_groups_paused: true
  active_business_write_transactions: 0
  source_watermark: "GTID_OR_BINLOG_POSITION_PLACEHOLDER"
  operator: "approved-DBA"
~~~

**This YAML is a log template**, not an Alibaba Cloud config file or DB-locking script. Never use placeholder strings as real GTIDs.

### 7.4. Phase B — Wait for Forward DTS Catch-Up

Per **DTS Switch workloads (updated 2026-10-12)**:

1. Wait for **Incremental Data Migration** status and latency near **0 ms** post-freeze.
2. Never act on a **single fleeting 0 ms sample**; docs recommend waiting **1–3 extra minutes** since displayed lag fluctuates slightly.
3. Confirm the task remains **`Running`** with zero unhandled warnings/errors before pausing.
4. Confirm zero writes hit the source and data verification/business aggregates match the cutoff.
5. Record timestamps/offsets/last applied markers; **never inject synthetic writes into production merely to make the latency graph move** during freeze.

**Lag=0 is not end-to-end proof of zero data loss.** Lag measures DTS internal delay only, excluding unselected objects, unlogged mutations, queued messages, or skipped verification tables.

### 7.5. Phase C — Pause Forward DTS at the Exact Anchor

Once frozen and caught up:

- In the DTS Console, select **Data Migration → source→target task → Pause** and wait for **Paused** status.
- Per the cutover guide, **never arbitrarily Resume a task paused here**. Docs warn resuming at this stage can cause data inconsistency once write ownership shifts.
- Keep applications **stopped/frozen** until the reverse task is ready.
- Never re-run schema or full migration onto the target “just to be safe.”
- Never allow apps to write to both source and destination simultaneously.

**Distinction:** a task paused mid-run due to a recoverable error before cutover may be resumed per DTS troubleshooting runbooks; a **forward task intentionally paused as the cutover anchor** is completely different. Never conflate the two and hit Resume.

### 7.6. Phase D — Create Reverse Incremental DTS for Rollback Readiness

Current state:

~~~text
App business writes:    FROZEN
Forward SOURCE→DEST:    PAUSED
DESTINATION contents:   caught up to source cutoff
Reverse DEST→SOURCE:    not yet active; establish now
~~~

Per DTS documentation:

1. Prepare a **dedicated DTS reverse account**: target DB becomes reverse source, old source DB becomes reverse destination.
2. Where docs require **re-enabling write privileges on the old source**, grant write rights solely to the **reverse DTS technical writer**—**never re-enable business writers**. If a global `read_only` flag blocks DTS itself, fence via accounts/roles/network paths instead.
3. Create a **reverse data migration task** pointing **new destination → old source**.
4. Under **Migration Types**, select **Incremental Data Migration ONLY** per MySQL cutover guidance; the old source already retains its baseline. Never select full migration in reverse, which overwrites data and wastes time.
5. Select matching databases/tables, privileges, and schema mappings; verify **reverse incremental link support** and log retention on the **new destination**.
6. Run precheck and **Start** the reverse task, waiting for **`Running`** with zero critical warnings.
7. Inspect metrics/offsets/latency—especially while idle—confirming the reverse task will genuinely replicate mutations once the app writes to the target.

**Never assume reverse incremental works for every database pair, schema transform, or cross-engine migration.** If reverse isn’t supported or target schemas cannot apply backward, declare **NO-GO** when short-notice rollback to source is mandatory. Otherwise switch plans to instance restoration or roll-forward under adjusted RTO/RPO targets.

### 7.7. Phase E — Switch Application to Destination

Only after the reverse task is **`Running`**, the commander authorizes:

1. Update **DB connection configs/secrets** to the **RDS destination internal endpoint** and matching config profile/epoch.
2. Roll/update **Spring Boot workloads** on ECS/ACK/SAE/Function Compute per release plan, ensuring all replicas/workers read the same config epoch.
3. Close/refresh **HikariCP pools** holding old sockets so fresh connections open to the target.
4. Run **smoke tests** via approved SQL/HTTP calls on **authorized lab/synthetic test records**—never create or delete fake live payment orders in prod.
5. Open the **business write path** only after endpoints, permissions, health checks, monitoring, and reverse sync pass.
6. Re-enable queue consumers/cron jobs in stages with rate limits/backpressure to avoid hammering the new RDS.
7. Verify **business RDS writes go solely to destination**, DTS reverse streams back to source, and source app writers stay blocked.

~~~text
DESTINATION ACTIVE
  App reads/writes    → DESTINATION RDS
  Forward DTS        → PAUSED / subsequently terminated deliberately
  Reverse DTS reads  → DESTINATION RDS
  Reverse DTS writes → SOURCE DB
  App writes to SRC  → FORBIDDEN, fenced
~~~

### 7.8. Phase F — Hypercare and Formal Closeout

During the observation window (e.g., **2–24 hours depending on risk**, not a service default):

- SLOs for **order creation, checkout, webhooks, reconciliation, and reports** remain stable.
- No spikes in HTTP 5xx, JDBC pool timeouts, DB locks, deadlocks, or replica lag.
- DTS reverse loses zero logs, keeping **reverse replication lag** within RPO.
- Invoices, inventory, and order IDs reconcile cleanly on the target.
- Zero unauthorized writes reach the old source (only DTS reverse technical writes).
- Target secrets/TLS/certificates and RDS backups/PITR are verified.

Upon data-owner approval, **Terminate/Release the forward migration task** per guide so a stale task can never overwrite new target data. Only after the rollback window closes stably should you **terminate the reverse task**; never delete the old source or backups before committed retention expires.

### 7.9. Inter-Phase Go/No-Go Table

| Gate | PASS Requirement | NO-GO / Abort Trigger |
| --- | --- | --- |
| **G0 Preflight** | Backups, DTS schema/full, privileges/network pass | Wrong objects, missing binlog/PK |
| **G1 Before freeze** | Forward incremental healthy, low lag | Rising lag / overloaded DB |
| **G2 After freeze** | 0 business writers/transactions, watermark captured | Worker/cron/webhook still writing source |
| **G3 Final catch-up** | DTS lag steady at 0 per rules + validation | Mismatches / offset gap |
| **G4 Forward paused** | Task genuinely Paused; endpoint unchanged | Task failed or writes still occurring |
| **G5 Reverse ready** | Reverse incremental Running on supported link | Reverse precheck fails / source mis-fenced |
| **G6 Destination live** | Synced config epoch, smoke pass, Hikari healthy | Any API replica still writes to source |
| **G7 Hypercare** | RPS/latency/errors/invariants/reverse lag inside SLO | Data loss, dual writes, payment inconsistency |

**Never treat “migration 100%” as the sole GO criterion.** Full copy completion proves only that an initial snapshot exists; incremental health, verification, and app state govern cutover.

## 8. Data Rollback: Four Scenarios and Safe Procedures

**Crucial distinction:** Spring Boot code rollback deploys an older binary. **Database rollback** restores write authority and accurate data to a chosen target. Once the new DB holds valid new data, rollback **can never be just swapping the JDBC URL**.

### 8.1. Strategy Selection Matrix

| Scenario | Where Is the Latest Data? | Action |
| --- | --- | --- |
| **A. Before freeze** | Source | Abort migration/change; app stays on source |
| **B. Post-freeze, before first target write** | Source ≈ caught-up target | Abort cutover and revert app to source after verifying; handle task states carefully |
| **C. Target took writes, reverse DTS healthy/caught up** | Target has new writes; source received reverse | Freeze target, final reverse catch-up + reconcile, switch app to source |
| **D. Target took writes, reverse lagging/missing logs/mismatched** | Target holds critical data missing from source | **Do not roll back directly**; fix target (roll-forward) or export/reconcile first |
| **E. Logic bug replicated to both DBs** | Both source and target hold corrupted data | Restore/PITR to a new instance + merge/compensate |
| **F. Major Region/network outage** | Depends on DR replication/backups and markers | Follow dedicated DR runbook, never local DTS rollback verbatim |

**Base decisions on RPO/RTO and actual reconcilability.** If losing even one paid order is unacceptable, rolling back while reverse lags/gaps cannot be justified just “to bring the API up faster.”

### 8.2. Scenario A — Abort Before Cutover

When DTS precheck/full/incremental or schema validation hits issues while the app still writes **source**:

1. Do not change production JDBC URLs.
2. Block all writes to the destination.
3. If frozen before switching writers, confirm source integrity and ensure no task can overwrite the source.
4. Cancel/postpone the change and reopen writes **only on source** per approved runbook.
5. Fix DTS issues and schedule a fresh migration/cutover; never patch target data directly while forward sync runs.

**Goal:** reverse sync is unnecessary before target writes occur because the source remains authoritative. If a reverse task was already started, stop it cleanly before reopening source writes to prevent opposing replication loops.

### 8.3. Scenario B — Frozen / Forward Paused, Zero Target Writes

**Once forward is paused at cutover**, DTS docs warn against resuming blindly due to inconsistency risk. Steps:

1. Keep business writes frozen.
2. Verify **zero direct writes from apps/workers touched the destination**.
3. Ensure reverse migration (if created) cannot write target→source once the app resumes writing source.
4. Confirm source completeness and schema integrity.
5. Terminate/clean up tasks cleanly and reopen app writes **source-only**.
6. To retry cutover later, create a fresh migration task/workflow per docs; **never rely on “Resume paused forward”** as a standard recovery.

Advantage: no need to copy new target data back because zero business writes landed there.

### 8.4. Scenario C — Post-Cutover Rollback with Healthy Reverse DTS

This is a **conditional rollback path** that must be rehearsed before production.

~~~mermaid
sequenceDiagram
    participant CC as Change Commander
    participant APP as App / Workers
    participant NEW as RDS Destination
    participant REV as DTS Reverse
    participant OLD as Source DB
    CC->>APP: Freeze business writes
    APP-->>CC: All writers drained / fenced
    NEW->>REV: Final committed changes
    REV->>OLD: Apply reverse increments
    REV-->>CC: Lag zero / applied through cutoff
    CC->>OLD: Business reconciliation / check rows
    OLD-->>CC: Verification PASS
    CC->>REV: Stop/pause reverse task at final boundary
    CC->>APP: Change config to old source
    APP->>OLD: New app writes (single writer)
    APP-->>CC: Smoke + monitoring healthy
~~~

**Detailed runbook:**

1. Put the app into **write-maintenance mode** and block new writes to the destination.
2. Pause scheduled jobs, queue consumers, webhooks/FC triggers, and batch/ETL writers; drain in-flight transactions.
3. Confirm zero business writes hit **destination** and record the **destination cutoff marker**.
4. Wait for reverse DTS **Destination → Source** to apply all changes, holding steady near **0** lag with zero errors/gaps.
5. Reconcile **critical business invariants** and sample rows between old source and destination at the cutoff.
6. Confirm source app credentials can write while destination writers remain fenced; fix any rogue source writes if any slipped in post-switch.
7. **Deliberately stop/pause the reverse task after verified catch-up** before reopening source app writes, preventing stale reverse apply from overwriting new primary writes.
8. Revert app configs/secrets from destination to source, restart/refresh pools, and confirm every replica shares the **config epoch**.
9. Reopen writes solely on source, run smoke tests, and reconcile orders/payments across the boundary.
10. Keep destination isolated without restarting the old forward task; re-plan migration once root causes are fixed.

**Why stop reverse at the exact boundary?** If apps write to the source while reverse still holds queued target edits, reverse overwrites fresh app data. Safe order: **freeze → drain → reverse catch-up → reconcile → transfer write ownership/routing**, managing DTS lifecycle per docs and change plan.

### 8.5. Scenario D — Reverse Still Lags 30 Seconds or Has Gaps

Suppose 3,000 new orders committed on the destination RDS, then reverse failed due to purged binlogs. Operators cannot guarantee all 3,000 reached the old source.

**Never:**

- Flip the app back to source just to restore API uptime and drop 3,000 orders.
- Let both source and destination accept writes hoping to “sync later.”
- Wipe target data / restore an old source backup and call it resolved.
- Click Resume on old tasks or launch full reverse migration blindly overwriting data.

**Controlled options:**

1. **Roll-forward on destination:** fix config/permissions/SQL/schema/capacity on the new RDS, keeping live revenue intact. Usually preferred when the failure is app/config-related rather than data corruption.
2. **Rebuild reverse link** if binlogs remain intact and task constraints allow, potentially re-seeding or starting a fresh task.
3. **Export and replay new transactions** from destination to source by event ID/PK/`updated_at`/ledger, then reconcile every business invariant. Note `updated_at` alone misses backdated edits or multi-row transactions.
4. **Pause checkout/write APIs**, staying in read-only/degraded mode if business tolerates it.
5. **Restore into a staging instance** and cherry-pick/merge after validation—never restore directly over production source.

Base final choices on meeting **RPO (maximum allowable data loss)**, not just RTO.

### 8.6. Scenario E — Logic Bug Synced to Both Databases

Suppose a bad release runs an unintended `UPDATE`: **marking 10,000 orders `REFUNDED`**. Active reverse DTS replicates that mistake to the old source because it **cannot distinguish valid vs. buggy business updates**.

Procedure:

1. Halt the offending writer or isolate the path while preserving evidence.
2. Identify the **exact timestamps/transaction IDs affected** and table scope.
3. Check RDS backups + log backups/PITR covering a window prior to the bug.
4. **Restore into a new/staging instance** at the pre-bug timestamp—never overwrite the live DB.
5. Diff affected rows against valid post-bug transactions.
6. Draft a reviewed **compensating SQL/data correction ticket** with transaction bounds and rollback scripts.
7. Apply carefully to the active primary and propagate to the peer if needed; re-reconcile.

**DTS reverse migration is not a time-travel SQL undo engine.** It replicates committed mutations. Undoing logic errors requires restore/PITR, DMS Data Tracking/rollback tickets, or compensating transactions.

### 8.7. Emergency Rollback vs. Roll-Forward Decision

| Question | If Yes | If No |
| --- | --- | --- |
| Target data is healthy; only app config broke? | Prefer fixing app / roll-forward | Investigate data corruption |
| Can writes be isolated and target recovered quickly? | Lower downtime; keep primary | Consider source rollback |
| Is reverse DTS Running and caught up? | Eligible for Phase C rollback | Block immediate rollback |
| Have new payments/orders/inventory reconciled? | Grounds to shift write authority | Keep writes frozen |
| Are source schema and old app still compatible? | Meets one rollback condition | Requires schema downgrade or roll-forward |
| Does source have capacity for current load? | Rollback viable | Do not route traffic to an under-sized DB |
| Are backup/PITR and DR plans valid? | Extra safety net present | No-go on risky changes |

Choosing **roll-forward** is not admitting defeat: if target RDS holds fresh revenue and the fault lies in configs/drivers, fixing forward is often **safer** than moving thousands of new transactions backward.

## 9. Fencing and Single-Writer Enforcement: Anti-Split-Brain Principles

### 9.1. Never Rely Solely on a Frontend Maintenance Flag

Even if the frontend blocks `POST`s:

- Queue consumers on ACK still write to the old DB.
- Spring `@Scheduled` jobs still update inventory.
- Payment gateway webhooks retry via internal endpoints.
- DMS operators run ad-hoc `UPDATE`s.
- Batch/Flink CDC sinks still write to the source.
- Outbox processors retry DB transactions.

Enforce **layered fencing**:

1. **Application layer:** write-maintenance flag blocking mutating routes.
2. **Job layer:** pause consumers/crons/retries and record checkpoints/offsets.
3. **Connection/config layer:** all pods/jobs share the same config epoch and target endpoint.
4. **Database privileges:** legacy app credentials lose write grants on the old DB; keep an exception strictly for the reverse DTS technical writer when reverse sync is active.
5. **Monitoring:** audit/logs/connection checks catch stray writers immediately.

Avoid running **`SET GLOBAL read_only=1`** casually on managed RDS: it can block DTS/DBA themselves, require unavailable privileges, and cause side effects. Pick fencing aligned with engine privileges and change approvals.

### 9.2. Config Epoch / Writer Ownership

An application guard pattern:

~~~text
writer_epoch = "2026-11-29-cutover-01"
writer_database = "RDS_DESTINATION"

App startup:
  1. Read versioned config/secret from approved source
  2. Validate connected database identity/role (read-only health check)
  3. Enforce expected writer_epoch, fail closed if mismatch
  4. Expose metric DBWriterEpoch{service,db,epoch}
  5. Start accepting writes only when change commander enables gate
~~~

**Config epoch is a secondary guardrail.** It does not make app/DB switches atomic across two DBs; pair it with DB roles, networking, routing, and testing. DB identity/role probes must be designed by DBAs rather than relying purely on proxy hostnames.

### 9.3. Preventing Shadow Traffic from Mutating Data

During migration, **shadow reads** can validate target queries, provided you:

- Use safe `SELECT`s and a read-only DB user only.
- Never invoke side-effecting stored procedures on the shadow path.
- Never emit events, emails, payments, or cache mutations from shadow calls.
- Never reuse production credentials in unapproved load tests.
- Account for source→destination lag when comparing results to avoid false alarms.

**Dual-read is helpful; dual-write is inherently unsafe.** An app writing to two DBs inside one HTTP call without distributed transactions can commit DB A while DB B fails, causing instant divergence.

### 9.4. Timeouts and Ambiguous Commit Outcomes

During cutover/reconnection:

~~~mermaid
sequenceDiagram
    participant CL as Client
    participant API as Orders API
    participant DB as Current Writer DB
    CL->>API: POST /orders, Idempotency-Key=K
    API->>DB: BEGIN; INSERT order(K); COMMIT
    DB-->>DB: Commit succeeded
    Note over DB,API: TCP reset before COMMIT response
    API-->>CL: Timeout / 503
    CL->>API: Retry same key K
    API->>DB: SELECT order WHERE idempotency_key=K
    DB-->>API: Existing order
    API-->>CL: Return existing order result
~~~

If `COMMIT` succeeded yet the app saw a timeout, **blindly retrying `INSERT`** creates duplicate orders/payments. In Spring Boot:

- Enforce unique idempotency keys on the active writer DB.
- Define strict unique constraints and transaction boundaries.
- On ambiguous commits: reconnect, query by idempotency key, and reconcile before retrying.
- Use outbox/inbox patterns plus **payment provider** idempotency for external side effects.
- Post-cutover/rollback, confirm idempotency records **migrated/reversed** intact.

Specifically, never use **`AUTO_INCREMENT MAX(id)`** as proof against transaction loss: IDs naturally develop gaps from rollbacks, deletes, and allocations. Rely on business transaction IDs, logical event watermarks, and ledger reconciliation.

## 10. Switching Spring Boot / ACK / ECS to the New DB

### 10.1. Never Hardcode RDS IPs

On Alibaba Cloud, apps should connect via the **RDS internal endpoint** inside the VPC, e.g.:

~~~text
OLD_DB_ENDPOINT = ecs-mysql-internal.example.local:3306
NEW_DB_ENDPOINT = rm-example.mysql.rds.aliyuncs.com:3306
DATABASE_NAME   = shopdb
~~~

These are **illustrative hostnames**. Pull real endpoints, ports, and TLS/CAs from the RDS console rather than copying examples. Never pin a primary node IP, since RDS HA/failovers change underlying IPs and break stale sockets.

### 10.2. Decouple Database Profiles from Artifacts

A single Spring Boot JAR/container image targets either source or destination via **versioned secrets/configs**:

~~~yaml
# Illustrative LAB config. Fetch real URL/login/password from
# approved secret providers/deployment configs; never commit to Git.
spring:
  datasource:
    url: jdbc:mysql://rm-example.mysql.rds.aliyuncs.com:3306/shopdb?connectTimeout=2000&socketTimeout=10000&sslMode=VERIFY_IDENTITY
    username: shop_app
    hikari:
      pool-name: shop-cutover-pool
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000
      max-lifetime: 1800000
      keepalive-time: 120000
  jpa:
    open-in-view: false
~~~

**Configure the CA/trust store so `VERIFY_IDENTITY` genuinely validates.** Never disable TLS hostname verification to bypass endpoint errors. Both JDBC URL timeouts and Hikari properties above are in **milliseconds** and represent a **lab baseline** to benchmark.

**Never place passwords in URLs or logs.** Inject via **KMS Secrets Manager, Kubernetes Secrets/env injection, RAM-authorized tooling**, or approved enterprise vaults; rotate credentials post-cutover as needed.

### 10.3. Connection Pools Must Be Refreshed

After updating configs:

- Existing **TCP sockets** in HikariCP may stay pinned to the old DB.
- Updating DNS/ConfigMaps without restarting/refreshing the DataSource **does not guarantee** pooled sockets switch immediately.
- On ACK, a **rolling update** without a write freeze overlaps old pods writing source with new pods writing target **simultaneously**.
- Let active transactions finish before terminating Pods during drain.
- Execute fresh connection/smoke SQL post-switch to validate endpoint, privileges, and DB role.

**Recommended sequence:** freeze all writes → stop/drain old writers → pass DTS gate → deploy new config → smoke test → open target-only writes. Never canary **live writes** partially onto target RDS while 90% still write to source without an explicit dual-writer architecture.

### 10.4. HikariCP Timeouts and Retry Semantics

| Mechanism | Purpose | What It Does Not Solve |
| --- | --- | --- |
| **`connectTimeout`** | Caps TCP connection establishment time | Does not cancel running SQL |
| **`socketTimeout`** | Caps socket read wait time | Not a full transaction business deadline |
| **Hikari `connectionTimeout`** | Wait time to borrow a pool connection | Does not fix DNS/schema mismatches |
| **Hikari `maxLifetime`** | Recycles pooled sockets by age | Does not force immediate closure at cutover |
| **DB statement timeout** | Caps DB query execution | Does not replace business retry logic |
| **HTTP deadline** | Caps client request wait | Does not guarantee rolling back an already-committed DB tx |

**Do not retry every `SQLSTATE`:** connection errors before sending a statement are safe to retry; deadlocks require retrying **the full transaction**; `COMMIT` timeouts have **ambiguous outcomes** and require querying state by business idempotency key.

### 10.5. Selective Read/Write Degradation

During freeze:

~~~text
GET /catalog/products/123    → Serve cache/bounded stale reads if acceptable
POST /orders                 → 503 Retry-After or durable enqueue per design
POST /payments/webhook       → Auth + durable intake, defer DB processing
PATCH /inventory             → Reject/queue; never falsely report success
Admin DML/DDL               → Locked during change window
Background outbox worker    → Paused with checkpoint saved
~~~

Returning HTTP 503 with **`Retry-After`** enables polite client retries, yet beware **payment provider retry storms** or lost events if partners have short retry windows. To accept webhooks during maintenance, persist into a **durable queue/inbox** with idempotency and ACK only after durable storage—never hold them in volatile RAM.

### 10.6. Tair/Redis Caches During Cutover

Redis caches may store serialized product/price/order snapshots from the source DB. When switching:

- Classify keys: **catalog cache**, **sessions**, **idempotency records**, **stock snapshots**.
- For rebuildable caches, use **namespaced/versioned keys** to avoid reading stale pre-cutover entries.
- Post-commit cache invalidations must target the new writer’s namespace.
- Never run **`FLUSHALL`** on a shared Redis instance merely to clean up migration state.
- Preserve or carefully migrate critical **session/idempotency keys**; wiping them forces logouts or risks duplicate charges.
- Never verify monetary balances from cache; query **RDS source-of-truth**.

Example:

~~~text
Before: prod:shop:product:123:v7
After:  prod:shop:product:123:v8

New API reads namespace v8; cache miss -> queries new RDS.
v7 keys expire naturally by TTL instead of running production FLUSHALL.
~~~

### 10.7. Outbox, Queues, and Consumers

An **outbox event** recorded on the source DB might await Kafka publishing. If migration copies the outbox while consumers aren't aligned to the epoch:

- Old producers emit once, then new producers emit again.
- Queue consumers process payment events against the old DB after APIs moved to the new DB.
- An outbox `processed=true` flag hadn't replicated at freeze time.

Runbook:

1. Pause intake/consumers by consumer group; record **consumer offsets and in-flight IDs**.
2. Drain/commit DB transactions.
3. Wait for DTS to catch up **outbox/inbox/idempotency tables** too.
4. Switch worker configs alongside the API.
5. Resume with **idempotent consumers** and verify offsets/event IDs.
6. Ramp concurrency gradually watching backlog/lag metrics to avoid flooding the new RDS.

**DTS does not sync Kafka offsets, SLS cursors, OSS objects, or payment provider state** just by migrating MySQL tables. Plan synchronization and verification for those separately.

### 10.8. Health Checks, Readiness, and SQL Smoke Tests

Health checks:

- **Liveness**: Spring Boot process stays alive; do not crash-loop Pods just because writes are frozen.
- **Readiness**: per service tier, accept writes only when connected to the right DB writer epoch cleanly; during maintenance, optionally serve degraded read-only.
- **DB identity probe**: run a safe `SELECT` verifying DB instance/role, schema version, expected account, and network path.
- **Smoke tests**: catalog `GET`s, creating/cleaning up an **idempotency-keyed test record** in an authorized test schema—never run synthetic DML on live production order rows.

Monitor closely after opening writes:

| Metric | Anomaly Signal |
| --- | --- |
| HTTP 5xx/409/503 | Connectivity errors / duplicate keys / stuck maintenance mode |
| Hikari active/pending | Pool exhaustion or reconnect storms |
| `SQLSTATE 08xxx` / access denied | Socket/network/credential errors |
| RDS CPU/IOPS/locks | Target DB overload / differing indexes |
| Tair hit/miss | Cache namespace switched without warm-up |
| Queue backlog | Unswitched consumers or throttling |
| Reverse DTS lag | Growing rollback RPO |
| Business ledger mismatch | Possible data loss or dual writes |

## 11. Schema Migration, Version Compatibility, and DMS Change Governance

### 11.1. Copying Data Does Not Replace Schema Compatibility Testing

Target RDS may differ in MySQL minor version, charset, collation, timezone, SQL mode, default expressions, trigger policies, or stored routines. Cross-engine migrations add type mappings:

| Element | Migration Risk | Test |
| --- | --- | --- |
| **`VARCHAR`/Collation** | Changed case/accent/uniqueness comparisons | Duplicate insert test and `ORDER BY` |
| **`DECIMAL` precision** | Monetary rounding/overflow | Sums/aggregates and boundary values |
| **`TIMESTAMP`/`DATETIME`** | Timezone/UTC shifts | Test target timezones and DST if applicable |
| **`AUTO_INCREMENT`** | Counter sits below existing IDs | Insert new lab row, check unique key |
| **Foreign keys** | Cascade/delete side effects | Transaction suite |
| **Generated columns/indexes** | Incompatible optimizer/schema | `EXPLAIN` and index scans |
| **Views/procedures/functions** | Differing `DEFINER`/grants | Execute under app account |
| **Triggers/events** | Duplicate side effects | Controlled DML smoke |
| **Partitions** | Different PK/index and range rules | Partition/retention queries |
| **Table name casing** | Differing `lower_case_table_names` | App ORM mappings on Linux/Windows |
| **Encryption** | TDE / client-side encryption rules | Read/write with test credentials |

If the target schema requires newer app code, **rolling old code back to the source DB** requires keeping the source schema compatible; altering the source destructively breaks reverse apply too.

### 11.2. Expand–Migrate–Contract

Safe strategy when deployments also change schemas/data:

~~~mermaid
flowchart LR
    E["Expand schema\nadd compatible nullable column/index"] --> M["Migrate + verify data\nsource→destination"]
    M --> C["Cutover app version\nread/write new schema"]
    C --> O["Observe + rollback window"]
    O --> K["Contract\ndrop old column/schema"]
~~~

**Expand:** apply backward-compatible additions without dropping columns or narrowing types.

**Migrate:** run DTS schema/full/incremental, verify consistency, and test both old and new code.

**Cutover:** switch app to target and monitor business accuracy.

**Contract:** drop old schema elements **only after the rollback window closes** and code/data rollback is retired.

Remember **DTS restricts running arbitrary DDL mid-full/incremental tasks**; schedule expand/contract around connector rules, pausing or replacing tasks if required. Never treat expand as permission to run ad-hoc production DDL anytime.

### 11.3. DMS Data Change Tickets and Rollback SQL

**DMS Standard Data Change** provides prechecks/approvals/execution and can create **rollback tickets**. For certain **`UPDATE`/`DELETE`** edits, DMS generates a pre-change backup script if backup is enabled in time; per docs, `INSERT`/`TRUNCATE`/DDL do not automatically yield rollback data.

~~~text
DMS Data Change Ticket (lab)
  Proposed SQL           → UPDATE shop_lab.orders_lab ...
  Expected affected rows → 12 (example)
  Precheck               → PASS
  Approval               → DBA / Data owner
  Backup/rollback source → Pre-generated script or attachment
  Execute                → Monitor actual affected rows
  Rollback ticket        → Only if effect confirmed wrong
~~~

**Never generate a blanket “reset whole table to old prices” rollback SQL** without checking valid transactions committed afterwards. Correction scripts must scope exact IDs, use optimistic locking/versions, and pass review.

### 11.4. DMS Data Tracking

**DMS Data Tracking** (for supported MySQL with binlog enabled) queries mutation history inside the **binlog retention window** and generates undo SQL for DML.

Limitations:

- Without binlogs or past retention expiry, full history is unavailable.
- Multi-table/transactional edits require strict ordering.
- Row rollback SQL does not undo side effects in OSS/Kafka/payment gateways.
- Always test generated SQL on staging—never run blindly on production.

**Data migration rollback ≠ a DMS data change rollback.** Reverting an entire database back to the source still requires ownership fencing and reverse sync, not just SQL undo scripts.

### 11.5. Protecting Schemas During the Rollback Window

During hypercare:

1. Freeze all destructive DDL: `DROP`/`RENAME COLUMN`, PK changes, `DECIMAL` precision cuts.
2. Keep the **source schema** capable of accepting reverse incremental writes.
3. Block legacy incompatible app builds if needed.
4. Display **`schema_version`** and migration IDs on dashboards.
5. Review every DMS ticket or CI migration before execution.
6. If business forces a schema edit, validate reverse DTS compatibility and update the rollback plan first.

## 12. Backup/PITR: When to Use and How Not to Lose New Data

### 12.1. Backups and Replicas Serve Different Goals

| Mechanism | Solves | Does Not Solve |
| --- | --- | --- |
| **HA standby** | Primary node crash/failover | Accidental `DELETE` already replicated |
| **DTS forward incremental** | Syncs source changes to destination | Resolving two concurrent app writers automatically |
| **DTS reverse incremental** | Syncs post-cutover dest edits back to source | Undoing faulty business logic |
| **RDS data backup** | Restores a historical snapshot | Automatically replaying post-backup writes |
| **RDS log backup / PITR** | Recovers to a specific timestamp inside retention | Reconciling valid writes committed after restore point |
| **DMS Data Tracking** | Extracts binlog DML changes and drafts undo SQL | Full disaster recovery |
| **Cross-region backup/DR** | Regional outage recovery | Automatic zero RPO/RTO |

### 12.2. Restoring to a New RDS Instance

Per **Restore full data (RDS MySQL, 2026-09-23)**, restore uses **data backups + log backups**, typically provisioning a **new RDS instance** while leaving the original intact for forensic inspection and selective recovery.

Workflow upon spotting corrupted/deleted data:

1. Pinpoint the **corruption timestamp** via audits/binlogs/DMS tracking with exact timezone alignment.
2. Check source/target backups and **PITR window** (requires full backup + continuous log chain).
3. Spin up a **new restored instance** just before corruption inside an authorized account/Region.
4. Inspect with a **read-only account**: verify schemas, row counts, and critical samples.
5. Identify valid mutations committed **after** the corruption point that **must not be lost**.
6. Build a **merge/compensation plan** keyed by PKs/business IDs into the active writer DB.
7. Apply via DMS ticket/DBA review in bounded batches/transactions with reverse-recovery scripts.
8. Reconcile queue/outbox/OSS side effects too.

**PITR does not mean clicking Restore “undoes” one bad SQL statement on the live primary.** Rolling an active system holding 500 new orders back 10 minutes destroys all 500 valid orders. Preserve live production data until a selective merge plan exists.

### 12.3. Logic Bug Timeline Example

~~~text
09:00  RDS destination starts serving writes
09:15  API writes 300 valid orders
09:17  Buggy job: UPDATE entire table price = 0
09:18  Reverse DTS replicates corrupted prices to old source too
09:20  DBA detects incident, freezes updates

Restore to 09:16:
  Holds clean snapshot before bug
  Yet misses valid orders created 09:16–09:20
  → Must merge valid transactions and repair corrupted rows
  → Never swap primary straight to 09:16 snapshot if RPO=0
~~~

Numbers and timestamps are **illustrative**, not real recovery telemetry.

### 12.4. Full-Region Recovery

Source and target sitting inside the same Region, VPC, or account do not survive Region-wide outages. When DR is required:

- Design **cross-region backups** and supported replication/DR instances.
- Check server-side encryption/KMS keys, cross-Region IAM/RAM, and standby app stacks in Region B.
- Ensure message queues, OSS, and user uploads have DR too—not just MySQL.
- Prepare DNS/ALB failover and Region A/B single-writer fencing.
- Rehearse failback since Region B accumulates new data during failover.

**Never copy local reverse DTS configurations verbatim into cross-region DR** unless link support, latency, and security satisfy dedicated RPO/RTO designs.

## 13. Monitoring: Measuring Cutover Success with Data

### 13.1. A Dashboard Spanning DTS to End Users

~~~mermaid
flowchart LR
    DTS["DTS forward/reverse metrics"] --> OBS["Cutover observability dashboard"]
    SRC["Source DB CPU/IOPS/connections"] --> OBS
    DEST["RDS target CPU/IOPS/locks"] --> OBS
    APP["API 5xx/p95/Hikari"] --> OBS
    QUEUE["Kafka/RocketMQ backlog"] --> OBS
    BIZ["Order/Payment reconciliation"] --> OBS
    OBS --> CMDR["Change Commander: Go / No-Go / Rollback"]
~~~

| Signal | Pre-Cutover | During Freeze/Switch | Post-Cutover |
| --- | --- | --- | --- |
| **DTS forward state** | Running; schema/full done | Steady lag 0 → Paused | Do not resume outside plan |
| **DTS reverse state** | Not created | Created and Running | Lag/errors within bounds |
| **Source writes** | Active from app | **0 business writes** | Only DTS reverse technical writes |
| **Destination writes** | Only DTS forward | Frozen; zero app writes | App business writers only |
| **RDS CPU/IOPS** | Baseline | Zero saturation | Within capacity |
| **DB connections** | Baseline | Old writers drained | All app pools point to target |
| **HTTP 5xx/503** | Baseline | Intentional spike in maintenance | Returns to SLO |
| **HTTP p95/p99** | Baseline | Brief interruption possible | Returns to budget |
| **Queue backlog** | Normal | Bounded growth | Drains smoothly |
| **Business checksum/ledger** | Baseline verified | Matches cutoff | Zero duplicate/missing orders |
| **Backup/PITR** | Source verified | Never disabled | Target backups verified |

**Business metrics are the final gate**, because a green DTS task or HTTP 200 never proves monetary sums, stock levels, and webhook states match.

### 13.2. Where Are RTO and RPO Measured?

Measure **application operational RTO** from **the first write request rejected/delayed by the change** until all critical write workflows and SLOs stabilize—never just DTS pause duration.

\[
RTO_{\text{observed}}
  = t_{\text{critical service restored}} -
    t_{\text{first service interruption}}.
\]

Measure **data RPO** from the **latest confirmed business commit prior to outage/cutover** to the latest durable transaction present in the chosen database post-recovery, accounting for idempotency/reconciliation outcomes per transaction.

Example: at 10:00:00 source freezes; at 10:02:30 the app writes to target RDS with zero lost accepted writes. **Observed write interruption ≈ 150 seconds.** RPO may effectively be near 0 after reconciliation, yet **never label RPO=0** merely from seeing DTS latency hit 0.

### 13.3. DTS Metrics to Watch

- **Schema/Full/Incremental phase statuses**, progress, failures.
- **Replication latency**, last catch-up time, offsets/GTIDs where available.
- Records read/written, retry/error trends.
- **Binlog retention headroom** vs. live lag.
- **Data verification status**: Full/Incremental/Schema and mismatch counts.
- **Forward migration Paused** after G4 and **reverse Running** before G6.
- Permission/DDL/network/PK conflict errors causing data gaps.

Under DTS data verification, zero mismatches in a **sample** does not prove every field of every row matches. Record method and sampling percentage alongside PASS/FAIL.

### 13.4. Business Invariants Matter More Than One Latency Number

Sample **cutover acceptance** suite for the shop:

~~~text
MUST:
  - Every order returning HTTP success pre-cutoff exists on new primary
  - Each Idempotency-Key creates at most 1 order
  - Zero duplicate successful payment captures
  - Inventory quantities stay non-negative / within constraints
  - Paid amount totals match ledger with 0 delta at cutoff
  - Zero background writers remain connected to old source
  - Reverse path stays healthy throughout hypercare

SHOULD:
  - API p95 inside latency budget
  - Error rate inside error budget
  - Queue lag returns to baseline
  - Cache warming does not overload RDS
  - Reports/BI read only appropriate target data
~~~

Report all figures at the **exact same cutoff**. A dashboard polled at 10:02 and an RDS query run at 10:03 naturally disagree once live writes resume.

### 13.5. Illustrative Thresholds for the Change Window

| Metric | Lab Alert Threshold | Decision |
| --- | --- | --- |
| Pre-freeze DTS forward lag | Sustained > 5 seconds | Delay freeze / investigate |
| Post-freeze DTS lag | Fails to hit 0 within budget | NO-GO |
| Pre-switch reverse task | Not Running or missing logs | NO-GO |
| Hypercare reverse lag | Exceeds RPO budget (e.g., 15s) | Hold rollout, investigate |
| Post-switch HTTP 5xx | > 1% over 5 minutes (lab) | Halt rollout / consider rollback |
| Hikari pending connections | Climbing steadily | Inspect RDS connections/pools |
| Business mismatch | Any confirmed missing paid order | Immediate halt + reconcile |
| Unexpected old DB writes | > 0 from business writers | Freeze/fence + incident |
| RDS CPU/IOPS | Exceeds baseline capacity | Rate-limit / ramp traffic |

**Thresholds outside DTS doc rules are lab examples**; app owners set and approve real production SLOs. For payments/orders, even 1% error is excessive—set stricter bounds.

### 13.6. Sample Cutover Event Log

~~~json
{
  "change_id": "DB-MIG-2026-001",
  "phase": "DESTINATION_ACTIVE",
  "timestamp_utc": "2026-11-29T04:02:10Z",
  "writer_epoch": "cutover-01",
  "app_db_role": "DESTINATION",
  "dts_forward_state": "PAUSED",
  "dts_reverse_state": "RUNNING",
  "reverse_lag_ms": 500,
  "http_error_rate_percent": 0.1,
  "business_mismatch_count": 0,
  "decision": "CONTINUE_HYPERCARE"
}
~~~

**Illustrative JSON**, not a response from any Alibaba Cloud API. Logs must contain zero DB passwords, access tokens, card numbers, or PII.

### 13.7. Alerting and Auditing

Use **CloudMonitor**, **SLS/ARMS**, and **ActionTrail** as licensed/authorized to correlate:

- Who created/paused/released DTS tasks or edited RDS whitelists/credentials.
- Who deployed the new Spring Boot build.
- Exact timestamps when write traffic turned off/on.
- Who executed DMS data change/rollback tickets.
- Post-change DTS/DB errors.

**ActionTrail logs cloud API/control-plane actions**, not every SQL `UPDATE` inside the database. Auditing DML requires DB audit, SQL Explorer, or DMS Data Tracking per product retention.

## 14. Security: Which Networks and Accounts Does DTS Use?

### 14.1. Privilege Boundaries

| Principal | Required Privileges | Avoid Granting |
| --- | --- | --- |
| **DTS forward source account** | `SELECT` + MySQL replication metadata/log rights | Full admin if unneeded |
| **DTS forward destination account** | `CREATE/ALTER/INSERT/UPDATE/DELETE` on selected objects/phases | Instance-wide RDS root / `GRANT OPTION` |
| **DTS reverse source account** | Read binlogs on destination RDS | Admin across unrelated schemas |
| **DTS reverse destination account** | Write rollback-scoped objects on old source | Grants usable by business apps |
| **Spring Boot business user** | Business table SQL on current writer only | DDL/admin, or dual source+destination write rights |
| **DTS operator RAM role** | Manage migration jobs inside resource group | `AliyunFullAccess` / `AdministratorAccess` |
| **Data verification role** | Read datasets under comparison | Unlimited PII export |
| **DBA / change commander** | Change approvals and privileged break-glass | Running daily app traffic on admin logins |

**RAM roles** govern Alibaba Cloud APIs/resources; **database grants** govern access inside MySQL/RDS. A DTS RAM permission never automatically confers MySQL `SELECT` or `REPLICATION` rights.

### 14.2. DTS Server CIDRs and VPC

In the **new DTS console**, testing connectivity for RDS/ECS may **auto-add DTS server IP ranges to RDS whitelists or ECS security groups**. Audit this carefully:

1. Verify source/destination Regions, VPCs, endpoints, and access methods.
2. Confirm private paths or Express Connect/VPN hybrid paths match architecture.
3. Inspect diffs of DTS-added whitelists/SGs, keeping only required CIDRs.
4. Enable TLS encryption where supported; verify CAs/hostnames.
5. Archive network change logs and approvals.
6. Post-release, audit and **revoke unneeded IP rules and DTS accounts**.

Never open **`0.0.0.0/0`** on RDS/MySQL public endpoints as a shortcut past connectivity failures. Cross-region/cross-account setups may use other access methods or public legs in certain DTS modes; review pricing and threat models.

### 14.3. Temporary Credentials and Secrets

- Keep AccessKeys and DB passwords out of READMEs, SQL scripts, `application.yml`, and terminal logs.
- Use RAM roles and KMS Secrets Manager / approved secret injection.
- Separate **`source-app`**, **`dest-app`**, **`DTS-forward`**, and **`DTS-reverse`** accounts.
- Scope privileges strictly to exact databases/schemas/tables, never root.
- Rotate or delete accounts once migration/rollback windows close; purge old secrets per policy.
- Never disable audit logging merely to speed up full copies.

### 14.4. Data Privacy During Reconciliation

Full-field verification reads and compares sensitive fields. Use **synthetic customers/orders** in labs. In production:

- Select only columns/PKs strictly needed to prove consistency.
- Govern verification report retention and costs per policy.
- Never distribute CSVs containing emails, phone numbers, or payment data.
- Encrypt data and backups to enterprise standards.
- Verify regional/national data residency rules before cross-border moves.
- Audit access to verification reports, DMS SQL results, and SLS logs.

## 15. Cost: Migration Is Not Free Just Because Full Copy Is Free

### 15.1. 2026 DTS Charges

Per **DTS Billable Items / Billing Overview (10/2026)**:

| Activity | Billing Behavior to Remember |
| --- | --- |
| **Schema Migration** | DTS migration schema stage typically **has no separate fee** |
| **Full Data Migration** | DTS migration full stage typically **has no separate fee** |
| **Incremental Data Migration** | **Pay-as-you-go** by instance class while running |
| **Paused incremental migration** | For **migration instances**, billing typically **stops** while paused |
| **Data Synchronization** | Unlike migration; paused sync tasks may continue billing |
| **Reverse migration** | Counts as a second migration job; running incremental incurs fees |
| **Data Verification row-count** | Row-count mode in full verification is typically free |
| **Full-field row sampling verification** | Billed by verified data volume |
| **Incremental verification** | Task-based fees; some modes still bill while paused |
| **DTS dedicated/serverless variants** | Separate product/billing plan rules |

**Never assume finishing full copy ends charges**: a running incremental job bills even with zero new source writes. Track forward tasks, reverse tasks, and verification independently. Terminate/release each per procedure once the rollback window closes.

### 15.2. Non-DTS Costs

| Component | Why Cost Occurs |
| --- | --- |
| Two DBs running concurrently | Source + target RDS during pre-cutover and hypercare |
| Extended source binlog retention | Extra storage, I/O, and backup/log overhead |
| Target RDS HA + backups | Compute/storage/backups |
| Migration read/write load | Extra IOPS/CPU/network on both DBs |
| Cross-Region/cross-account traffic | Transfer charges per route/Region/access method |
| SLS/CloudMonitor/DMS reports | Logs, query/retention, verification storage |
| Tair cache warming | Cache traffic and RDS fallback reads |
| Duplicate infrastructure in rollback window | Legacy app cluster/DB kept warm |
| Staging PITR test instance | Short-term RDS compute/storage |

### 15.3. Cost Model and Decommission Schedule

\[
\begin{aligned}
C_{\mathrm{migration}} &=
 C_{\mathrm{DTS\ forward\ incremental}}
 + C_{\mathrm{DTS\ reverse\ incremental}}\\
 &\quad + C_{\mathrm{verification}}
 + C_{\mathrm{source\ and\ target\ overlap}}\\
 &\quad + C_{\mathrm{backups/restore}}
 + C_{\mathrm{network/logs}}.
\end{aligned}
\]

This is a cost model, **not a price quote**. Check live rates by instance class/Region/link on purchase pages. Running reverse migration for 7 days post-cutover adds 7 days to TCO—never mistake it for a free rollback feature.

### 15.4. Conditional Cleanup

Only after owners confirm **destination stability** and the rollback window closes:

1. Snapshot/back up and verify target RDS recovery.
2. Terminate/release DTS forward and reverse tasks **cleanly**, confirming billing stops.
3. Close unneeded data verification tasks per policy.
4. Revoke DTS DB accounts and temporary passwords.
5. Remove DTS-specific whitelist/SG rules if no sibling tasks depend on them.
6. Retain the source database through agreed rollback/data-retention windows; **never unilaterally delete** shared sources.
7. Confirm monitoring dashboards and alerts point to the target instance.
8. Close DMS tickets and update runbooks, CMDB, and data ownership records.

**Cleanup is a separate change**, never bundled with initial cutover go-live so you don't destroy your rollback path prematurely.

## 16. Troubleshooting: Why Do Cutovers Fail?

### 16.1. Symptom and Root-Cause Table

| Symptom | Likely Cause | First Response |
| --- | --- | --- |
| DTS precheck connection failure | VPC route, RDS whitelist, SG, auth, TLS | Test connectivity, inspect exact CIDRs/credentials |
| DTS precheck binlog failure | Wrong `binlog_format`/`row_image`/retention | Inspect config; modify only with approval |
| Very slow full migration | Missing PK, source IOPS/network, huge table | Measure CPU/IOPS, adjust DTS throttling/class |
| Source prod CPU spikes on full copy | DTS `SELECT` scans and metadata locks | Throttle task, shift off-peak, optimize PK |
| Full-only finishes yet rows missing | App still wrote source mid-copy | Do not cut over; re-migrate with incremental |
| Duplicate keys at target | Stale target data, wrong conflict mode | Data verification and conflict strategy |
| Forward Running yet lag climbs | Target write IOPS/binlogs/network bottleneck | Check RDS IOPS/locks, DTS logs, latency |
| Old binlogs purged | Retention shorter than task outage | Halt cutover, assess re-seed |
| DTS shows lag 0 yet tables diverge | Skipped tables, out-of-band writes, bad DDL, missed logs | Check selected objects, verification, source watermark |
| New write sessions post-freeze | Unstopped cron/worker/webhook/DMS | Fence writer, drain, and re-verify |
| Operator clicked Resume on cutover-paused forward | Cutover order broken | Freeze, declare incident, audit consistency before acting |
| Reverse DTS precheck fails | Target binlog/grants/link unsupported | NO-GO; fix grants or switch rollback strategy |
| Reverse Running yet zero changes | No target writes yet, or metric ambiguity | Verify task role/state; test cleanly |
| Spring Boot still hits source | Stale config epoch/pool/unrestarted Pods | Inspect deployments, secret versions, stale sockets |
| ACK rollout creates dual writers | Rolling update without write freeze | Block business writes immediately, fence source |
| HTTP 500 post-switch | Schema/grants/SQL mode/index/cert mismatch | App logs, JDBC `SQLSTATE`, RDS metrics |
| TLS hostname verify fails | CA/endpoint mismatch | Update trust store; never disable TLS |
| Duplicate payment after retry | Ambiguous `COMMIT`, missing idempotency | Reconcile keys/ledger, freeze side effects |
| Queue backlog explodes post-cutover | Unthrottled consumer resume | Throttle consumers, tune Hikari/RDS `max_connections` |
| Tair cache serves old DB data | Missing cache namespace/invalidation | Versioned caches / targeted invalidation |
| New target writes missing on source | Reverse lagging/failing, source DDL mismatch | Abort rollback, fix reverse/reconcile |
| Source still gets app writes post-switch | Old worker/service account unfenced | Stop/fence, reconcile divergence |
| Snapshot restore loses new orders | Live DB overwritten with old PITR | Restore separately, merge valid recent writes |
| Code rollback fails despite healthy source | Old app incompatible with new schema | Roll-forward or follow schema compatibility plan |
| DTS charges keep accruing | Unterminated incremental/reverse tasks | Audit DTS billing and task lifecycles |
| Data Verification unavailable after Completed | DTS restricts verification on Completed tasks | Run verification earlier or reconcile manually |

### 16.2. Resolution Decision Tree

~~~mermaid
flowchart TD
    START["Cutover / application issue"] --> PHASE{"Destination received business writes?"}
    PHASE -- "No" --> EARLY["Abort change, keep source writer\nInspect tasks before reopening writes"]
    PHASE -- "Yes" --> CORRUPT{"Destination data accurate?"}
    CORRUPT -- "Yes" --> FIX{"Fixable config/app on destination?"}
    FIX -- "Yes" --> FORWARD["Roll-forward, keep destination writer"]
    FIX -- "No" --> REVERSE{"Reverse healthy and caught up?"}
    REVERSE -- "Yes" --> BACK["Freeze -> reconcile -> stop reverse\nSwitch to source -> resume"]
    REVERSE -- "No" --> HOLD["Keep frozen -> repair/replay changes\nDO NOT blind-rollback"]
    CORRUPT -- "No" --> PITR["Preserve evidence, PITR staging\nSelective recovery/reconciliation"]
~~~

**Crucial:** rollback triggers depend on more than error rates. For orders/payments, **a single confirmed missing paid order** suffices to halt cutover and open an incident.

### 16.3. DTS Fails Due to Schema/DDL

If a DBA runs **`ALTER TABLE orders ADD UNIQUE KEY...`** mid-full-migration, DTS may fail or stall on metadata locks. Never bypass via precheck ignore:

1. Halt all further DDL; check active transactions and source locks.
2. Inspect DTS logs/changelog and object mappings.
3. Verify whether both schemas remain compatible.
4. Remediate per DTS docs for the task type, or rebuild a new task if structures cannot adjust in place.
5. Re-run full/incremental/data verification on affected tables.
6. Cut over only after proving data parity and reverse link support.

DTS provides dedicated workflows for **events/triggers**. Never pre-create triggers on the destination too early: target triggers firing during DTS apply cause duplicate side effects and divergence.

### 16.4. DTS Task Released or Source Binlogs Purged

If a task was **Released** while the source kept accepting writes, spinning up an incremental-only task later **cannot guarantee catching missed mutations**. Per the DTS FAQ, you may need to:

- Reconfigure **schema + full + incremental** from scratch.
- Reset destination tables within scope or adjust object name mappings.
- Use backups/binlogs/external logs to manually reconcile critical gaps.
- Run data verification before cutover.

**Never delete/recreate a failing task immediately** without archiving task ID, source offsets, affected tables, and forensic evidence; releasing destroys convenient resume state.

### 16.5. When DTS Data Verification Flags Mismatches

Example case:

~~~text
Full row count:
  Source orders = 100,000
  Dest orders   = 100,000
Incremental verification:
  12 records mismatched

Possible reasons:
  - 12 amounts differ
  - Destination app wrote outside DTS
  - Triggers or mapping changed values
  - Objects excluded from task
~~~

Procedure:

1. Open **View Verification Details** and download the report if supported.
2. Confirm source/dest observations share the exact same watermark.
3. Classify **missing row, mismatched field, extra row, or schema mismatch**.
4. Log PKs and transaction IDs against the business ledger.
5. Never auto-execute **`DELETE`/`UPDATE` revised SQL** from reports without review.
6. Fix the source of truth per business rules; let DTS apply fixes where supported or repair the target safely after stopping replication.
7. Re-run verification and archive results.

**Incremental verification** mainly checks changes passing through the incremental stream and may miss manual edits made directly on the destination; pair it with full verification/audits.

### 16.6. Connection Storms on Target RDS Post-Cutover

Example:

~~~text
Spring Boot replicas = 30
Hikari maxPoolSize per replica = 20
Potential application connections = 600
DTS reverse + monitor + admin + batch = more connections
~~~

600 is the **pool ceiling**, not guaranteed constant usage. Yet booting all pods simultaneously plus read replicas/proxies/new transactions can hit RDS `max_connections`.

Mitigations:

- Cap and stagger pool warm-up.
- Rate-limit queue consumers and webhook retries.
- Audit SQL execution times, lock contention, and thread pools.
- Set sensible connection acquisition timeouts/deadlines.
- Scale RDS spec/connection limits with evidence and budget.
- Never blindly crank Hikari `maxPoolSize` on all pods once hitting DB limits.

### 16.7. Switched to Target Yet UI Shows Stale Source Data

Causes:

- Unversioned/un-invalidated Tair cache keys.
- RDS Database Proxy/read-only endpoints still pointing to the old cluster.
- Reporting services or DMS scheduled queries still pointing to the old endpoint.
- Spring Boot configs not rolled out across every environment.
- DNS/JVM caching or pools keeping old TCP sockets alive.
- BI/MaxCompute/Flink pipelines using old sources/sinks or lagging.

Trace lineage and metrics by **`writer_epoch` + DB instance identity** before flushing caches or deleting data.

### 16.8. Emergency Steps When Reverse Sync Is Unavailable

If target writes already occurred, reverse failed, and the source lacks them:

1. **Halt writes**, saving timestamps, transaction watermarks, and reverse error logs.
2. Do not revert to source immediately.
3. Prefer fixing forward on the destination if target data is intact.
4. Otherwise export the **affected change slice**/transaction logs from target, reconcile unique IDs, and verify replayability to source.
5. Draft staging/correction plans checking FK and transaction order.
6. Switch writers only after the source holds **all accepted writes** with compatible schema.
7. If gaps remain, escalate **data-loss risk** to commander/owners—never declare rollback PASS.

**Cutover incidents often call for roll-forward/DR rather than rollback.** Correct data matters more than forcing a predetermined recovery label.

## 17. Case Study: RDS Migration During a Sale

### 17.1. Practical Scenario

A site processes **200 orders/minute** at peak with 600 GiB MySQL on ECS, migrating to multi-zone HA RDS MySQL. Goals:

- **Write interruption** ≤ **5 minutes** inside the maintenance window.
- Zero lost accepted paid orders.
- Post-cutover API p95 stays reasonably within 1.5× baseline.
- Reverse replication supports **24-hour** rollback if the source remains compatible.
- Zero duplicate invoices/payments.

**Figures are hypothetical scenarios**, not Alibaba Cloud SLAs. Hitting a 5-minute RTO requires thorough prechecking/rehearsal of reverse tasks and app configs, and live times still depend on DTS/RDS/source load.

### 17.2. Sample Timeline

| Time (Hypothetical) | Event | Gate |
| --- | --- | --- |
| T−14 days | Target RDS + source backups/PITR + app compatibility tests | G0 |
| T−7 days | DTS schema/full/incremental Running | G0 |
| T−2 days | Full verification/schema diff, reverse link preflight | G1 |
| T−1 day | Rehearse freeze/switch/rollback in lab | G1 |
| 02:00:00 | Enable maintenance, pause consumers/crons | G2 |
| 02:00:40 | Zero active business writes | G2 |
| 02:01:10 | DTS lag hits 0; continue observing | G3 |
| 02:02:10 | Forward Paused, final data invariants PASS | G4 |
| 02:03:00 | Reverse incremental Running | G5 |
| 02:03:35 | Deploy new DB config, run smoke tests | G6 |
| 02:04:00 | Open writes on target RDS | G6 |
| 02:05:00 | Verify orders/payments, healthy reverse lag | G7 |
| T+24 hours | End rollback window; clean up per approval | G7 |

Here **write interruption** spans **02:00:00 to 02:04:00 = 4 minutes**. Post-cutover checks continue afterwards; **never declare the API stable before payment webhooks and invoice jobs resume and pass checks**. If reverse setup actually takes 10 minutes, the 5-minute goal **is missed**—pick another design or expand the downtime budget.

### 17.3. When Must the Plan Abort?

Suppose at 02:01:10 DTS shows 0 lag, then at 02:01:25 jumps to **1,200 pending records** from a forgotten queue writer:

- **G2 FAIL:** active business writers remain.
- Do not pause forward to proceed with cutover.
- Stop/fence the rogue writer and log an incident.
- Wait for lag to settle back at 0 and re-verify data.
- If the change window expires, **abort**, restore source writes, and reschedule.

**Never promise to “catch up 1,200 records later”** for irreplaceable orders/payments unless a pre-built durable replay/reconciliation pipeline exists.

### 17.4. Rollback After Target Wrote 3,000 Orders

Suppose the new RDS hits an app connectivity bug after 4 hours, while reverse DTS is healthy:

~~~text
Destination accepted writes since cutover: 3,000 orders
Reverse DTS applied changes to old source: 3,000 orders
Observed lag after freeze: 0 ms stable
Business comparison: no missing/duplicate paid orders

→ Candidate for rollback with source ownership fencing
→ Stop reverse at final boundary before resuming old source app writes
→ Monitor old source capacity and schema compatibility
~~~

If reverse applied only **2,994** orders and the last six are missing, **rollback is NO-GO** until reconciliation succeeds or the data owner signs off on another plan with disclosed impact.

### 17.5. Mandatory Postmortem Metrics

| Field | Data to Capture |
| --- | --- |
| Planned/observed write downtime | Minutes/seconds with timestamps |
| Source data size / table count | GB/TB, tables, PK coverage |
| Full migration duration / rate | Elapsed time, MB/s / rows/s |
| Forward lag peak/median | Seconds and timestamps |
| Last valid source transaction | Business watermark/GTID |
| Reverse task state/lag | Running/failed + catch-up |
| 5xx, p95/p99, timeouts | By endpoint/action |
| Orders created/paid/refunded | Ledger comparison at cutoff |
| DB CPU/IOPS/connections | Source + destination |
| Schema mismatches / DDL issues | Details + owner |
| DTS/RDS/verification cost | Actual spend |
| Rolled back/forward or finalized | Decision and rationale |

## 18. Lab Exercise: Cut Over Lab MySQL to ApsaraDB RDS and Test Rollback

**Scope:** operate strictly on **authorized lab source/destination databases**, never production or shared DBs. Without cloud accounts, RAM approvals, or budget, complete all steps via **architecture diagrams, config manifests, and simulated observation tables** without provisioning paid DTS/RDS.

### 18.1. Context

Components:

- **Source:** MySQL on a lab ECS or legacy lab RDS MySQL.
- **Destination:** new lab RDS MySQL with a DTS-supported engine/version.
- **Application:** lab Spring Boot `orders-api` on ECS/ACK with a mock background worker and cache.
- **DTS:** one forward **Schema + Full + Incremental Data Migration** task, followed by a reverse **Incremental-only** task.
- **Monitoring:** RDS metrics, DTS task metrics, Spring Boot/Hikari metrics, and SQL queries.

Targets:

| Criterion | Lab Requirement |
| --- | --- |
| Cutover correctness | Zero lost accepted orders |
| Idempotency | Identical keys never create 2 orders |
| Single-writer | Zero concurrent app writes across both DBs |
| Source/dest comparison | Row counts and aggregates match at cutoff |
| Reverse task | Running before app starts writing to destination |
| Rollback | All post-cutover accepted writes exist on source before reopening |
| Security | VPC/private path, least privilege, TLS as needed |
| Recovery | Backup/PITR or equivalent recovery plan |
| Billing | Estimated DTS + RDS + verification + reverse overlap |
| Observability | Timeline, logs, metrics, per-gate decisions |

Targets are strictly for lab grading, **not Alibaba Cloud SLAs or defaults**.

### 18.2. Task A — Create Lab Schema with Stable Business Keys

To illustrate idempotency and verification, on the **authorized source lab DB**:

~~~sql
-- Run ONLY on LAB DATABASE; never run in production.
CREATE DATABASE IF NOT EXISTS shop_cutover_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE shop_cutover_lab;

CREATE TABLE orders_lab (
  order_id BIGINT NOT NULL AUTO_INCREMENT,
  idempotency_key VARCHAR(100) NOT NULL,
  customer_id BIGINT NOT NULL,
  status VARCHAR(20) NOT NULL,
  amount DECIMAL(14, 2) NOT NULL,
  currency CHAR(3) NOT NULL DEFAULT 'VND',
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (order_id),
  UNIQUE KEY uk_orders_idempotency (idempotency_key)
) ENGINE=InnoDB;

CREATE TABLE order_items_lab (
  item_id BIGINT NOT NULL AUTO_INCREMENT,
  order_id BIGINT NOT NULL,
  sku VARCHAR(100) NOT NULL,
  quantity INT NOT NULL,
  unit_price DECIMAL(14, 2) NOT NULL,
  PRIMARY KEY (item_id),
  KEY idx_items_order_id (order_id),
  CONSTRAINT fk_items_orders_lab FOREIGN KEY (order_id)
    REFERENCES orders_lab (order_id)
) ENGINE=InnoDB;

CREATE TABLE payment_events_lab (
  payment_event_id BIGINT NOT NULL AUTO_INCREMENT,
  event_key VARCHAR(120) NOT NULL,
  order_id BIGINT NOT NULL,
  amount DECIMAL(14, 2) NOT NULL,
  event_type VARCHAR(40) NOT NULL,
  PRIMARY KEY (payment_event_id),
  UNIQUE KEY uk_payment_event_key (event_key)
) ENGINE=InnoDB;
~~~

**This design is illustrative**, omitting full production payment constraints. Every table has a PK/unique key to enable **DTS incremental verification**; events carry distinct **`event_key`** values to prevent double processing.

### 18.3. Task B — Seed Synthetic Data and Verify Invariants

~~~sql
-- Run ONLY inside the LAB database created in Task A.
USE shop_cutover_lab;

INSERT INTO orders_lab
  (idempotency_key, customer_id, status, amount, currency)
VALUES
  ('CUTOVER-001', 101, 'PAID', 250000.00, 'VND'),
  ('CUTOVER-002', 102, 'PAID', 180000.00, 'VND'),
  ('CUTOVER-003', 103, 'PENDING', 120000.00, 'VND');

INSERT INTO order_items_lab (order_id, sku, quantity, unit_price)
SELECT order_id, 'SKU-001', 1, amount
FROM orders_lab;

INSERT INTO payment_events_lab
  (event_key, order_id, amount, event_type)
SELECT CONCAT('PAY-', idempotency_key), order_id, amount, 'CAPTURE'
FROM orders_lab WHERE status = 'PAID';

-- Reconciliation queries, run on source and destination.
SELECT COUNT(*) AS orders_count,
       COUNT(DISTINCT idempotency_key) AS unique_requests,
       COALESCE(SUM(CASE WHEN status='PAID'
                         THEN amount ELSE 0 END), 0) AS paid_amount
FROM orders_lab;

SELECT COUNT(*) AS items_count FROM order_items_lab;
SELECT COUNT(*) AS payments_count FROM payment_events_lab;
~~~

Expected baseline across three orders:

~~~text
orders_count       = 3
unique_requests    = 3
paid_amount        = 430000.00 VND
items_count        = 3
payments_count     = 2
~~~

**Never assume `AUTO_INCREMENT` always yields `order_id = 1, 2, 3`** if the lab table held prior rows. Compare actual observed counts and IDs. Re-running the script triggers unique-key errors—do not bypass by deleting unrelated data.

### 18.4. Task C — Check Migration Prerequisites

On source and target labs, record:

~~~sql
SELECT @@version, @@time_zone, @@sql_mode;
SHOW GLOBAL VARIABLES LIKE 'binlog_format';
SHOW GLOBAL VARIABLES LIKE 'binlog_row_image';
SHOW GLOBAL VARIABLES LIKE 'log_bin';
SHOW PROCESSLIST;
~~~

Complete the table:

| Condition | Source | Destination | Pass? |
| --- | --- | --- | --- |
| Engine / version | ... | ... | ... |
| Charset/collation | ... | ... | ... |
| PK/unique keys | 3/3 tables | Not yet copied | ... |
| Binlog ROW + FULL | ... | Needed for reverse | ... |
| Binlog retention | ... | ... | ... |
| DTS source account grants | ... | Reverse source grants | ... |
| DTS destination grants | ... | Forward destination grants | ... |
| Network VPC/whitelist | ... | ... | ... |
| Data backup/PITR | ... | ... | ... |
| SQL app user privileges | ... | ... | ... |

If binlog/engine prerequisites fail, **never bypass precheck**. Log the blocker or request DBA remediation.

### 18.5. Task D — Create Forward DTS Task

From **DTS console → Data Migration → Create Task** or the corresponding DMS entry:

1. Select the Region for the DTS task.
2. Select **MySQL source** (lab self-managed ECS/RDS) and **RDS MySQL destination**.
3. Configure accounts/endpoints/access methods/TLS properly.
4. Run **Test Connectivity** and inspect DTS-added whitelist/SG rules.
5. Select **Schema Migration + Full Data Migration + Incremental Data Migration**.
6. Select strictly **`shop_cutover_lab`** and its tables—never production schemas.
7. Choose safe conflict handling (**Precheck and Report Errors**); never blindly Ignore Errors.
8. Run **Precheck** until PASS, categorizing any warnings.
9. Pick instance class/billing method and **Start** when authorized.
10. Track each phase: schema → full → incremental.

Options vary across other MySQL pairs and engines. **Read the Limits section directly on your DTS task form** rather than copying settings blindly.

### 18.6. Task E — Test Incremental CDC Before Freeze

Once the task enters **Incremental Data Migration**:

~~~sql
-- On SOURCE lab while still primary writer:
START TRANSACTION;
INSERT INTO shop_cutover_lab.orders_lab
  (idempotency_key, customer_id, status, amount, currency)
VALUES
  ('CUTOVER-004', 104, 'PAID', 150000.00, 'VND');

INSERT INTO shop_cutover_lab.order_items_lab
  (order_id, sku, quantity, unit_price)
SELECT order_id, 'SKU-004', 1, amount
FROM shop_cutover_lab.orders_lab
WHERE idempotency_key = 'CUTOVER-004';

INSERT INTO shop_cutover_lab.payment_events_lab
  (event_key, order_id, amount, event_type)
SELECT 'PAY-CUTOVER-004', order_id, amount, 'CAPTURE'
FROM shop_cutover_lab.orders_lab
WHERE idempotency_key = 'CUTOVER-004';
COMMIT;
~~~

In the DTS console:

1. Log latency/phase/offset before `INSERT`.
2. After `INSERT`, wait for **`CUTOVER-004`** to appear on the **destination**.
3. Verify exact amount, currency, and status.
4. Record elapsed time from source `COMMIT` to destination visibility (a lab observation, not an SLA).
5. Optionally adjust throughput throttling and observe RDS CPU in the lab without generating heavy load.

**Expected paid amount post-E:** 430,000 + 150,000 = **580,000 VND**. It may lag slightly on the target; compare only after sync alignment.

### 18.7. Task F — Freeze/Drain and Final Verification

In the **lab**, stop mock APIs/consumers:

1. Enable write-maintenance mode.
2. Stop issuing SQL `INSERT`/`UPDATE`/`DELETE` on the source.
3. Run `SHOW PROCESSLIST`; wait for business write transactions = 0.
4. Record cutoff key **`CUTOVER-004`**, total rows, and paid amount.
5. Wait for DTS incremental lag to settle steadily at 0 per docs.
6. Run source/dest comparisons and save query output screenshots/redacted logs.
7. On any mismatch, declare **NO-GO** and investigate—never wave it through.

Once PASS, **Pause forward migration** in the DTS console per the cutover guide. **Never Resume** this task once used as the ownership cutover anchor.

### 18.8. Task G — Reverse Incremental Before Opening Target Writes

1. Keep app **frozen**.
2. Create a reverse DTS task from **target RDS → old source**, **Incremental Data Migration ONLY**.
3. Keep baseline data intact on source; never run full reverse migration.
4. Allow **DTS reverse** technical writes to source while keeping app source writes fenced.
5. Run connectivity/precheck, start, and wait for Reverse task **`Running`**.
6. If the link isn’t supported, declare **NO-GO if rollback is mandatory** and document alternatives.

Only then may you open application writes to the target RDS.

### 18.9. Task H — Switch Config, Smoke Test, and Post-Cutover Writes

On the lab Spring Boot app:

1. Point datasource URL/secrets to destination RDS.
2. Restart pools/new Pods while writes remain frozen.
3. Run a `SELECT` to confirm the target identity.
4. Open target writes under one app writer epoch.
5. Execute:

~~~sql
-- Run on DESTINATION lab after GO, NEVER on the old source.
START TRANSACTION;
INSERT INTO shop_cutover_lab.orders_lab
  (idempotency_key, customer_id, status, amount, currency)
VALUES
  ('CUTOVER-POST-001', 201, 'PAID', 75000.00, 'VND');

INSERT INTO shop_cutover_lab.order_items_lab
  (order_id, sku, quantity, unit_price)
SELECT order_id, 'SKU-POST-001', 1, amount
FROM shop_cutover_lab.orders_lab
WHERE idempotency_key = 'CUTOVER-POST-001';

INSERT INTO shop_cutover_lab.payment_events_lab
  (event_key, order_id, amount, event_type)
SELECT 'PAY-CUTOVER-POST-001', order_id, amount, 'CAPTURE'
FROM shop_cutover_lab.orders_lab
WHERE idempotency_key = 'CUTOVER-POST-001';
COMMIT;
~~~

6. Wait for reverse DTS to replicate the mutation back to the old source.
7. Confirm **`CUTOVER-POST-001`** exists on both DBs once reverse catches up.
8. Confirm zero business app sessions write to the source.
9. Verify target RDS backups/PITR.

**Expected paid amount:** 580,000 + 75,000 = **655,000 VND** once synced. Record reverse propagation time and any errors.

### 18.10. Task I — Test Rollback with New Target Data

**Lab only and with approval**:

1. Simulate an incompatible app error on the target (e.g., mock readiness failure) without breaking RDS.
2. Put the target into **write-maintenance mode**.
3. Drain in-flight transactions and confirm zero business writes hit the target.
4. Wait for reverse DTS lag=0 with zero errors and confirm **`CUTOVER-POST-001`** exists on the source.
5. Verify aggregates on both: 5 orders, paid amount 655,000 VND.
6. At the boundary, cleanly stop/pause the reverse task so target edits can no longer overwrite source.
7. Switch the app datasource back to source; verify config epoch and single-writer enforcement.
8. Reopen source writes; send a `POST` with a **fresh idempotency key**.
9. Measure app recovery and all business invariants; confirm the old forward task is never Resumed.

**If the source lacks `CUTOVER-POST-001` or schema compatibility broke, rollback fails.** Repair/replay/reconcile before opening writes, or roll forward on target.

### 18.11. Task J — Paper Drill: Rollback When Reverse Fails

Simulate **on paper only** a reverse task hitting purged logs or failing—never intentionally delete binlogs on cloud instances:

~~~text
Destination created:
  CUTOVER-POST-001
  CUTOVER-POST-002
  CUTOVER-POST-003

Source after reverse:
  CUTOVER-POST-001
  CUTOVER-POST-002
  (missing CUTOVER-POST-003)
~~~

Learners answer:

- Can we switch the app back to source and declare rollback successful?
- Which data needs exporting/replaying/correcting, and where do business IDs come from?
- If target writes continue, is RPO broken?
- Why might **roll-forward** on target RDS be preferable?
- What evidence lets the DBA sign GO for rollback?

**Expected reasoning:** never switch while the source lacks accepted writes. Freeze writes, diagnose the lag/gap, recover/reconcile every valid transaction, verify, and only then consider rollback.

### 18.12. Task K — Paper Drill: PITR Recovery

Scenario: a buggy job `UPDATE`s the wrong table at **10:10**, followed by 50 legitimate orders from the live app. Design:

1. Identifying exact error timestamps/transaction IDs.
2. Checking backup/log retention and spinning up a new RDS instance via PITR before 10:10.
3. Inspecting source-of-truth/restored rows.
4. Preserving all 50 legitimate post-bug orders.
5. Applying DMS Data Tracking or reviewed correction SQL.
6. Estimating restore instance cost and cleanup.

Never run an actual **bad `UPDATE`** or restore over a live database for this exercise.

### 18.13. Task L — Metrics and Cost Report

| Metric | Pre-Cutover | Freeze | Destination Active | Post-Rollback |
| --- | --- | --- | --- | --- |
| Business writer DB | Source | None | Destination | Source |
| DTS forward state | Running | Paused | Paused/terminated | Not resumed |
| DTS reverse state | None | Running | Running | Paused/terminated post-catch-up |
| RDS connection count | Fill in | Fill in | Fill in | Fill in |
| DTS lag (ms) | Fill in | Fill in | Fill in | Fill in |
| Orders count | 4 | 4 | 5 | 5 |
| Paid amount VND | 580000 | 580000 | 655000 | 655000 |
| Order items count | 4 | 4 | 5 | 5 |
| Payment events count | 3 | 3 | 4 | 4 |
| Hikari pending | Fill in | Fill in | Fill in | Fill in |
| HTTP 5xx/503 | Fill in | Fill in | Fill in | Fill in |
| Reverse data mismatch | N/A | N/A | 0 post-catch-up | 0 |
| Task/billing owner | Fill in | Fill in | Fill in | Fill in |

**Order counts and totals reflect a clean single run of the lab script.** If keys already exist from prior runs, establish a fresh baseline without deleting unrelated data.

### 18.14. Lab Completion Checklist

- [ ] Built lab MySQL schema with PK/unique keys and synthetic seed data.
- [ ] Documented exact source/target and all database writers.
- [ ] Forward DTS schema/full/incremental precheck PASSED (or documented alternative if offline).
- [ ] Executed source/dest comparison and noted verification limits.
- [ ] Froze all business writes before pausing DTS.
- [ ] Reverse incremental migration `Running` before app wrote to target.
- [ ] Spring Boot connected to target RDS using proper credentials.
- [ ] Zero dual writes, zero duplicate orders, zero lost accepted payments.
- [ ] Rollback executed only after reverse catch-up + data reconciliation.
- [ ] Demonstrated when to choose roll-forward or PITR instead of blind rollback.
- [ ] Clearly marked measured vs. hypothetical RTO/RPO figures.
- [ ] Accounted for DTS reverse/verification costs and assigned cleanup owners.

**Pass criteria:** report includes **architecture diagram, preflight table, GO/NO-GO runbook, SQL/data verification, timeline, rollback decision, observed RTO/RPO, permission matrix, and cost estimate**. If simulated, explicitly state live migration was not executed.

## 19. Self-Check Questions

**1. Why is database cutover more than changing a JDBC connection string?**

Because background writers, in-flight transactions, CDC lag, data verification, caches, queues, credentials, connection pools, and data ownership all matter. Swapping only the URL risks dual writers or dropping un-replicated writes.

**2. Which DTS migration types minimize downtime?**

In standard MySQL setups: **Schema Migration + Full Data Migration + Incremental Data Migration**. Once full copy finishes, incremental continues streaming changes while the source serves traffic.

**3. If selecting Full Data Migration only, can the source keep accepting writes mid-copy?**

No, if consistency is required without external change tracking. Post-snapshot writes are missed at the destination. Freeze writes before full-only migrations.

**4. Are DTS Data Migration and DTS Data Synchronization identical?**

No. They differ in goals, online object-modification support, lifecycles, and billing. Migration tasks cannot convert directly into synchronization tasks.

**5. In MySQL preflight, why are `binlog_format=ROW` and `binlog_row_image=FULL` needed?**

So DTS incremental captures complete row-level mutations required by the connector; lacking them fails prechecks or causes data gaps.

**6. How long does DTS advise retaining MySQL binlogs?**

Per 2026 MySQL source limits: **RDS MySQL at least 3 days, 7 days recommended; self-managed MySQL at least 7 days**. Increase if outages/backlogs can exceed that window.

**7. Why are PK/unique-less tables hard to migrate and verify?**

Chunking and row identification become unreliable; DTS may copy slowly, introduce duplicates, or skip incremental verification and large-table full verification.

**8. Should DDL run on the source during schema/full migration?**

No. Structural DDL during those phases can trigger DTS task failures, metadata locks, and schema mismatches.

**9. Can apps write directly to the destination while forward DTS runs?**

Not on selected migration objects pre-cutover. Target writes risk getting overwritten by DTS or causing PK collisions and divergence.

**10. Before freeze, is lag under 5 seconds enough to immediately open target writes?**

No. You must freeze all app writers, drain transactions, wait for steady near-zero DTS catch-up, pause forward, ensure reverse is `Running`, and only then switch.

**11. Why inspect `SHOW PROCESSLIST` after stopping the application?**

To spot lingering active transactions or unstopped rogue writers. Remember it is only a point-in-time snapshot—pair it with fencing/monitoring while distinguishing DTS sessions.

**12. Why must you never Resume a forward migration paused as the cutover anchor?**

Per DTS docs, resuming at that point can cause data inconsistency once write ownership shifted. Follow the cutover workflow and manage the old task separately.

**13. In MySQL post-cutover reverse migration, which migration type do you pick?**

**Incremental Data Migration only** for new destination → old source, after confirming the source baseline remains valid and the link supports reverse.

**14. Once reverse DTS writes to the old source, can legacy apps write to the source too?**

No. Reverse DTS is a controlled **technical replication writer**; only the destination accepts business app writes while destination-active.

**15. How does rollback before target business writes differ from rollback after target business writes?**

Before writes, the source stays authoritative and simple aborts usually work. After writes, target changes must flow back to source and reconcile—or you roll forward.

**16. Does Reverse DTS `Running` alone prove rollback is safe?**

No. Confirm reverse applied cleanly through the cutoff, zero errors/gaps occurred, data and business invariants match, source schema/old app remain compatible, and zero dual writes exist.

**17. If reverse DTS is missing six new orders yet the app urgently needs rollback, what do you do?**

**Never roll back blindly.** Freeze writes, fix reverse/replay/reconcile missing transactions, or roll forward on destination; reopen source only within owner/RPO approval.

**18. Does backup/PITR automatically undo post-cutover logic bugs?**

No. PITR rewinds the whole DB to an earlier timestamp, losing valid writes committed afterwards. Restore to a staging/new instance, then merge/compensate selectively.

**19. How do DMS rollback tickets differ from DTS reverse migration?**

DMS rollback tickets undo specific SQL data edits; DTS reverse migration streams incremental mutations from the new DB back to the old DB across supported cutovers.

**20. Why do matching `COUNT(*)` values not guarantee identical data?**

Rows can differ in contents, amounts, or statuses, or missing and extra rows can cancel out. Compare PKs/fields and business invariants.

**21. Can DTS Data Verification verify every PK-less table?**

No. Certain modes skip large PK/unique-less tables (e.g., >10,000 rows), and incremental verification requires unique keys.

**22. Does incremental verification catch manual edits made directly on the target?**

Not necessarily. Docs note incremental verification tracks mutations in the incremental stream; out-of-band target edits need separate audits.

**23. Why not use a single `lag=0` reading as a GO trigger?**

Lag=0 can be momentary, mutations may touch unselected tables, sessions/queues may still drain, or verification may still lag. Wait for steady state and reconcile at the cutoff.

**24. With Spring Boot on ACK, how can a rolling update cause dual writers?**

Old pods keep hitting the source DB while new pods write to the target DB. Freeze writes, drain old pods, and synchronize writer epochs before opening writes.

**25. Does HikariCP automatically switch existing connections when DNS changes?**

No. Open sockets persist until recycled or stale; refresh/recreate pools and validate DB identity, network, and TLS.

**26. Does a `COMMIT` timeout during cutover mean the transaction definitely rolled back?**

No. `COMMIT` may have succeeded before the response dropped. Use idempotency keys and query authoritative state before retrying to avoid duplicate orders/charges.

**27. Why pause Kafka/RocketMQ consumers and cron jobs during freeze?**

Background writers keep writing to the old DB even after HTTP APIs stop. They must also resume on matching configs/offsets to avoid duplicate side effects.

**28. Does reverse data migration undo buggy `UPDATE` corruption?**

No. It faithfully replicates committed changes, including bad ones. Fix logic bugs via DMS Data Tracking, compensation scripts, or PITR/restore with selective merging.

**29. What is the difference between RTO and RPO?**

RTO is acceptable downtime; RPO is acceptable data loss. A short RTO never justifies dropping accepted paid orders when RPO=0 is required.

**30. Why does the rollback window still cost money after copying finishes?**

Keeping both DBs online, running reverse incremental DTS, retaining backups/logs, verification, network, and monitoring all accrue charges; incremental migration bills per running instance.

**31. Are DTS schema/full migrations billed the same way as incremental?**

Per 2026 DTS migration billing, schema/full stages typically carry no separate fee; incremental bills pay-as-you-go while running. Synchronization and verification follow distinct rules.

**32. Can you delete all DTS whitelist rules the moment target traffic opens?**

Not if reverse sync still needs connectivity. Revoke per lifecycle/owner only after reverse and verification close with approval.

**33. Why preserve backward schema compatibility on the old source during hypercare?**

Code/data rollback fails if destructive DDL prevents the source from applying reverse updates or breaks older app builds.

**34. Should `MAX(order_id)` prove zero lost payments?**

Insufficient. `AUTO_INCREMENT` gaps occur naturally and miss non-sequential failures; rely on idempotency IDs, ledger entries, and verification.

**35. If only the new DB’s secret/certificate broke, prefer data rollback or roll-forward?**

If target data is intact and config/TLS fixes quickly, **roll-forward** avoids the risk of reversing thousands of live writes back to source.

**36. Does a successful cutover mean you can delete the source DB immediately?**

No. Complete hypercare, wait out rollback/retention windows, verify backups/restores, terminate reverse DTS, and complete security/billing cleanup with approvals.

## 20. Glossary

| Term | Definition |
| --- | --- |
| **Cutover** | Point/procedure transferring business write authority to a new database |
| **Rollback** | Reverting state/routing when a change fails |
| **Roll-forward** | Fixing faults on the new target to keep operations there |
| **Source / Destination** | Origin database / target database of a migration |
| **Single Writer** | Ensuring only one primary/target accepts business app writes |
| **Write Freeze** | Halting new writes during a maintenance window |
| **Quiesce/Drain** | Waiting for in-flight requests/transactions to finish |
| **Fencing** | Technical barriers preventing stale writers from causing side effects |
| **Split-brain** | Two databases simultaneously acting as active writers |
| **Change Window** | Approved maintenance period for executing changes |
| **Change Commander** | Single coordinator owning GO/NO-GO/rollback calls |
| **DTS** | Alibaba Cloud Data Transmission Service |
| **DMS** | Alibaba Cloud Data Management Service |
| **Schema Migration** | Migrating supported metadata/DDL definitions |
| **Full Data Migration** | Copying existing historical dataset |
| **Incremental Migration** | Continuously copying changes from source logs |
| **Reverse Migration** | Syncing post-cutover mutations from target back to old source |
| **CDC** | Change Data Capture, streaming database mutations |
| **MySQL Binlog** | Binary log recording MySQL changes |
| **`binlog_format ROW`** | Binary logging mode recording row-level changes |
| **`binlog_row_image FULL`** | Logging full before/after row images required by DTS |
| **GTID/Offset** | Transaction/log position anchor in a database |
| **Replication Lag** | Delay between source commit and destination apply |
| **Watermark/Cutoff** | Exact anchor defining the reconciled transaction scope |
| **Precheck** | DTS prerequisite validation prior to task start |
| **Data Verification** | Automated comparison for schema/data discrepancies |
| **Business Invariant** | Domain rule that must always hold true |
| **Idempotency Key** | Key preventing duplicate execution of identical business intent |
| **Ambiguous Commit** | `COMMIT` may have succeeded before response loss |
| **Outbox/Inbox** | Durable event tables ensuring reliable event processing |
| **HikariCP** | Standard JDBC connection pool in Spring Boot |
| **RDS Internal Endpoint** | Private VPC DNS hostname for an RDS instance |
| **VPC/vSwitch/SG** | Virtual Private Cloud, subnet, and Security Group |
| **RPO** | Recovery Point Objective: maximum tolerable data loss |
| **RTO** | Recovery Time Objective: maximum tolerable downtime |
| **PITR** | Point-in-Time Recovery to a chosen timestamp |
| **Data Tracking** | DMS binlog-based DML inspection within retention |
| **Rollback Ticket** | DMS change ticket containing undo SQL/scripts |
| **Hypercare** | Intensive post-cutover monitoring phase |
| **CloudMonitor/SLS/ARMS** | Monitoring metrics, logging, and APM traces |
| **ActionTrail** | Cloud control-plane API audit trail |
| **Source of Truth** | Authoritative data store |
| **Schema Evolution** | Controlled database structural changes over time |
| **Dual Write** | App writing to two DBs simultaneously (requires special consistency design) |
| **DR** | Disaster Recovery |

## Official Reference Documentation

Links below are from **Alibaba Cloud Documentation Center**, prioritizing **2026** updates. Coverage focuses primarily on **MySQL-to-MySQL DTS Data Migration**. For PostgreSQL, SQL Server, Oracle, or other engines, verify **supported links, versions, privileges, schema mappings, replication mechanics, and reverse capabilities** independently. Console flows, instance specs, pricing, and verification features may vary by Region.

1. [DTS – Workload switchover procedure (2026-06-20)](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1).
2. [DTS – Switch workloads and rollback solution (2026-10-12)](https://www.alibabacloud.com/help/en/dts/use-cases/switch-workloads-to-the-destination-database).
3. [DTS – Configure data migration in new console](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console).
4. [DTS – Create data migration in previous console](https://www.alibabacloud.com/help/en/dts/getting-started/create-a-data-migration-task).
5. [DTS – Data migration guide and stages](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task).
6. [DTS – Supported data migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios).
7. [DTS – MySQL source precautions and limits](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mysql-database).
8. [DTS – Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification).
9. [DTS – View data verification details](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details).
10. [DTS – What is data verification](https://www.alibabacloud.com/help/en/dts/user-guide/what-is-data-verification).
11. [DTS – Troubleshoot data verification problems](https://www.alibabacloud.com/help/en/dts/support/data-validation-problem-set).
12. [DTS – Data migration issues and troubleshooting](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues).
13. [DTS – Migration and synchronization share the same source](https://www.alibabacloud.com/help/en/dts/support/data-synchronization-and-migration-share-the-same-source).
14. [DTS – Enable throttling for data migration](https://www.alibabacloud.com/help/en/dts/user-guide/enable-throttling-for-data-migration).
15. [DTS – Stop an incremental data migration task](https://www.alibabacloud.com/help/en/dts/user-guide/stop-a-data-migration-task).
16. [DTS – Reconfigure or reset a task](https://www.alibabacloud.com/help/en/dts/user-guide/reset-a-dts-instance).
17. [DTS – Configure triggers migration](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-or-migrate-triggers-from-the-source-database).
18. [DTS – Synchronize or migrate database events](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-or-migrate-events-from-the-source-database).
19. [DTS – Billable items (2026-10-12)](https://www.alibabacloud.com/help/en/dts/product-overview/billable-items).
20. [DTS – Billing overview](https://www.alibabacloud.com/help/en/dts/product-overview/billing-overview).
21. [DTS – Billing methods](https://www.alibabacloud.com/help/en/dts/product-overview/billing-methods).
22. [DTS – Data verification billing](https://www.alibabacloud.com/help/en/dts/user-guide/billing-method-of-data-verification).
23. [ApsaraDB RDS MySQL – Restore full data to a new instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance).
24. [DMS – Standard data change and rollback ticket](https://www.alibabacloud.com/help/en/dms/change-regular-data).
25. [DMS – Data tracking through MySQL binlog](https://www.alibabacloud.com/help/en/dms/data-tracking).
26. [DMS – Overview of data migration solutions](https://www.alibabacloud.com/help/en/dms/overview-of-data-migration-solutions).
27. [DTS – Configure a migration task in a dedicated cluster](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-data-migration-task).
28. [DTS – Database connectivity troubleshooting](https://www.alibabacloud.com/help/en/dts/support/database-connection-issues).

**Takeaway:** **Cutover succeeds when business write authority sits cleanly in one place, data is reconciled, and the application serves business logic properly—not merely when DTS shows Complete or RDS shows Running.** Before switching, enforce **full + incremental, precheck, data verification, write freeze, and drain**; during cutover, **pause forward at the exact anchor, start reverse incremental, and roll app configs cleanly**; afterwards, **monitor reverse lag, payment/order invariants, and costs**. When rolling back, **never revert the app to the old source without proving every accepted target write replicated back**. For logic errors, use **selective PITR/DMS correction** without wiping valid recent transactions.
