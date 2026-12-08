# Data Transmission Service and Choosing Migration or Synchronization

## 1. Context: Migrating a Database or Maintaining a Data Stream?

An e-commerce platform written in Spring Boot is running on self-managed servers, storing orders in MySQL. The enterprise wants to migrate the application to Alibaba Cloud: frontend and API running on ECS/ACK, transactional data moved into **ApsaraDB RDS for MySQL**, and afterwards some order events need to be forwarded for analytics on **AnalyticDB/MaxCompute**. The engineering team considers using **Data Transmission Service (DTS)**, but there are three **distinct** goals:

1. **Permanently move the data source** from the old MySQL to the new RDS, after which the application writes only to the new RDS: this is **data migration** with a cutover point.
2. **Maintain data between two systems** over the long term for standby, analytics, reporting offload, or regional connectivity: this is **data synchronization**.
3. **Receive database changes as an event stream** for asynchronous processing, cache updates, or forwarding to other systems: this is **change tracking / data subscription**.

The three goals may use similar DTS components, yet their **lifecycle, topology, application responsibilities, billing models, and consistency risks differ**. A migration task with an extended incremental phase looks like continuous sync; it still does not automatically turn into a long-term managed synchronization task.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning RAM/VPC, ECS, OSS, RDS to containers, serverless, and event integration, emphasizing security, scalability, observability, and cost. This lesson belongs to the **Data Governance and Migration** chapter, focusing on **Data Transmission Service and choosing migration or synchronization** based on real-world architectural and operational problems.

After this lesson, learners can:

- Distinguish **data migration, one-way synchronization, two-way synchronization, change tracking**, and **data verification** in DTS.
- Choose **schema + full + incremental** for online migration, understand when full-only is appropriate, and why not to arbitrarily split full/incremental into two separate jobs.
- Prepare a MySQL source for CDC, `ROW/FULL` binlog, retention, primary keys, database privileges, and networking.
- Design **precheck, initial load, CDC catch-up, quiesce writes, data verification, cutover, reverse path, and rollback**.
- Identify limits of **two-way** sync, handle conflicts, DDL, primary keys, idempotency, business invariants, and eventual consistency.
- Monitor task state, latency, throughput, failures, source/target load, and ongoing charges.
- Practice a migration between two test RDS MySQL databases and define acceptance criteria instead of relying solely on the “Completed” status.

> **Scope:** DTS supports many databases and endpoints, but support for **source/target pairs, data types, DDL/DML, migration/synchronization modes, regions, access methods, verification, and pricing** varies by specific link. Main examples use MySQL → RDS MySQL and RDS MySQL → RDS MySQL. Specifications are referenced from 2026 Alibaba Cloud documentation; always check limits **on the DTS configuration page for the exact link type** before production. Do not test configurations or stop tasks in a production environment without change approval.

## 2. What is Data Transmission Service?

**Alibaba Cloud Data Transmission Service (DTS)** is a service that supports transferring and synchronizing data between data systems (homogeneous or heterogeneous), including RDS/PolarDB and certain self-managed/on-premises/third-party cloud DBs. DTS can perform the following stages:

- **Schema migration/synchronization:** creates table structures, indexes, views, and objects supported by the link; converts data types when engines differ.
- **Full migration/synchronization:** transfers existing data at initialization time to the destination.
- **Incremental migration/synchronization:** captures changes from transaction logs (such as MySQL binlog) and applies them to the destination after the full load.
- **Change tracking:** allows consumers to receive the source change stream via client/SDK/connector.
- **Data verification:** detects data/schema discrepancies according to supported methods and links.

```mermaid
flowchart LR
    SRC["Source: self-managed MySQL / RDS"]
    DTS["DTS collection + transfer + writer"]
    DEST["Destination: RDS / PolarDB / analytic engine"]
    APP["Spring Boot API / workers"]
    CT["Change tracking consumer"]
    VER["DTS Data Verification"]
    APP -->|"Current reads/writes"| SRC
    SRC -->|"Schema + Full + CDC"| DTS --> DEST
    SRC -. "Incremental events" .-> CT
    VER -. "Compare selected objects" .-> SRC
    VER -. "Compare selected objects" .-> DEST
```

DTS reduces the effort of writing custom extractors/replicators, but **does not automatically migrate the entire application, DNS, JDBC connection pools, secrets, business logic, or rollback procedures**. Nor does it replace database backups, schema compatibility testing, data governance, and database high availability.

### 2.1. Other Layers That Must Still Exist

| Layer | What DTS Supports | Operations Team Responsibility |
|---|---|---|
Data transmission | Extract, transfer, apply, retry per task | Decide object scope/retention/topology |
Schema | Migrate certain objects/DDL per link | Verify type mapping, functions, triggers, compatibility |
Consistency | Data verification depending on link | Business invariants, source/target freeze, and final reconciliation |
Application | Does not change application JDBC config | Release, pool drain, secrets, retry/idempotency |
Network | Connectivity checks, DTS CIDRs | VPC/whitelist/VPN/Express Connect, TLS, least privilege |
Security | Connections and product-level options | Prevent DB credential leaks, audit, IAM, encryption |
Cost | Task instances per billing | Task lifecycle, cross-region transfer, source/target compute |
Disaster recovery | Can be a replication component | RPO/RTO, restore, role promotion, DR drills |

## 3. Comparing Migration, Synchronization, Change Tracking, and Verification

| Criterion | **Data migration** | **Data synchronization** | **Change tracking** | **Data verification** |
|---|---|---|---|---|
Primary goal | Relocate operations and cutover | Keep two systems in sync long-term | Emit CDC stream to consumers | Detect data discrepancies |
End point | **Yes**; terminate task after cutover | Typically runs continuously | Runs while consumers need events | According to verification strategy |
Initial full data | Can choose schema/full/incremental | Has schema/full/incremental depending on link | Usually focuses on incremental events | Full/incremental/schema verification depending on link |
Writes to destination | DTS applies directly | DTS applies directly | Consumer handles processing | Should not modify data like an application writer |
Two-way | Not the default migration model | Supported on eligible links | Multiple consumers; not automatically two-way DB sync | Can verify two-way links |
Modifying objects while running | Migration objects usually cannot be edited online | Can be modified after full sync depending on link | Tracked objects can be modified by task type | Choose scope/mode based on capability |
Key focus | Cutover/rollback | Replication lag, conflicts/DR | Consumer offsets, ACK, idempotency | Reconciliation/cost/impact |
2026 Billing | Pay-as-you-go; incremental phase and network billed per rules | Subscription/pay-as-you-go, Serverless for supported types | Subscription/pay-as-you-go | Billed per task/mode |

According to the DTS FAQ updated **2026-08-31**, **migration tasks cannot be directly converted into synchronization tasks** or vice versa. To change the operational goal, design a **new task type** and a controlled transition plan; do not rename a task expecting its lifecycle to change.

### 3.1. A Migration with an Incremental Phase Is Not “Copy Once and Stop”

If you select **Schema + Full + Incremental**, DTS continues applying changes after initialization and **does not automatically stop the incremental task**. This lets the application keep writing to the source while preparing for cutover, though the running task can still incur charges. Operators must decide **when to freeze writes, wait for catch-up, switch the app, and terminate the task**.

### 3.2. Synchronization Focuses on Long-Term Data Flows

Synchronization is typically used when the destination must continue receiving changes over weeks or months:

- Cross-region reporting, near-real-time warehousing, and query offload.
- Standby/DR copy systems, with specific RPO/consistency requirements.
- Data pipelines from RDS to analytic stores, Tablestore, or supported targets.
- Bidirectional data between two MySQL clusters when business partitioning resolves conflicts.

Alibaba Cloud notes that synchronization supports **stable internal networking**, **online modification of synchronization objects**, **two-way sync for certain links**, and long-term billing modes. Do not infer that every source/target supports all of those features.

### 3.3. Change Tracking Is Built for Event Consumers

Change tracking does not necessarily have a destination database synchronized directly by DTS. DTS provides a stream of **INSERT/UPDATE/DELETE or schema changes** depending on source capabilities; a **consumer group** receives them via SDK/Kafka client/Flink-DTS connector depending on supported channels and accounts. To send webhooks, update OSS, or invalidate caches, the application still must **process events, handle retries, deduplication, and checkpoints**.

### 3.4. Verification Is Neither a Backup Nor Automatic Repair

Data verification detects mismatches within supported scope. A verification task reporting "No differences" does not mean every object/table/row was checked if sampling mode was used or tables lacking PKs were skipped. Read **coverage, sampling method, timestamp, supported link, and actual checked objects** before using it as the basis for cutover.

## 4. Decision Tree: Which Tool Fits Which Requirement?

```mermaid
flowchart TD
    A["Data-related requirement"]
    B{"Replace source DB and cut over?"}
    C{"Keep destination DB continuously updated?"}
    D{"Consumer wants event stream and handles processing?"}
    M["DTS Migration: Schema + Full + Incremental"]
    F["DTS Migration: Full-only, write freeze"]
    S["DTS Synchronization: one-way"]
    T["DTS Two-way Synchronization if supported + conflict design"]
    SUB["DTS Change Tracking / subscription"]
    O["Backup/restore, ETL, or other solution"]
    A --> B
    B -- "Yes" --> M
    B -- "Yes, approved downtime" --> F
    B -- "No" --> C
    C -- "Yes" --> S
    C -- "Both sides write with controls" --> T
    C -- "No" --> D
    D -- "Yes" --> SUB
    D -- "No" --> O
```

### 4.1. Scenario Matrix

| Need | Preferred Choice | Prerequisites |
|---|---|---|
On-prem MySQL → RDS then retire old host | **Migration** | Connectivity, binlog, cutover, rollback |
Old RDS → new RDS for version/spec upgrade | **Migration** | Schema/SQL compatibility and blue-green release |
One-time small DB copy to dev/test with downtime | Full-only migration or backup/restore | Source write freeze, masked data |
RDS → analytic engine to keep dashboards fresh | **One-way synchronization** | Supported link, data-type mapping, latency SLO |
Two regions need matching data for DR | **Synchronization** + DR controls | RPO/RTO, conflict ownership, promotion drill |
Two MySQL clusters both accept writes | Two-way sync **only when suitable** | Single-writer per key/partition and conflict policy |
Kafka/consumer needs CDC stream | **Change tracking** | Consumers, offsets, retry/idempotency, Kafka/SDK compatibility |
Post-migration check | **Data verification** + business checks | Scope/PK/verification permissions |
Only store a recovery snapshot/backup | OSS/RDS backup/PITR | DTS does not replace backups |

**Do not use two-way sync merely for “zero downtime” during a DB replacement.** One-way migration + brief write quiesce + a prepared reverse failback path generally carries far less split-brain risk when the entire application has one primary writer.

## 5. Architecture of an Online Migration

```mermaid
flowchart TB
    CLIENT["Clients"]
    APP["Spring Boot on ECS/ACK<br/>connected to SOURCE"]
    OLD["Source MySQL<br/>self-managed / RDS"]
    DTS["DTS migration instance<br/>Schema → Full → Incremental"]
    NEW["Destination RDS MySQL"]
    VERIFY["DTS Verification<br/>+ business consistency checks"]
    CUT["Cutover controller / release"]
    CLIENT --> APP --> OLD
    OLD -->|"Full snapshot + binlog CDC"| DTS --> NEW
    VERIFY -. "Compare" .-> OLD
    VERIFY -. "Compare" .-> NEW
    CUT -. "Freeze / drain / switch JDBC" .-> APP
    APP -. "After cutover" .-> NEW
```

**Key takeaway:** before cutover, **the source is the sole writer**; the destination receives updates only from DTS, and business apps must not arbitrarily write to the same tables. After cutover, the destination becomes the writer and the source must remain in an appropriate state for failback/rollback. If both accept uncoordinated writes, divergence may become irreconcilable.

### 5.1. One Task Diagram Cannot Replace Two Planes: Control and Data

**Data plane:** table/log data, throughput, retries, apply order. **Control plane:** task creation, object selection, IAM, precheck, alerting, cutover approval, end/release. Separating the two prevents on-call engineers from confusing “DB is synced” with “approved to shift all application traffic.”

### 5.2. Near-Zero-Downtime Migration Still Has a Write-Freeze Window

DTS handles full load and catch-up while the app remains live, reducing downtime compared to an offline copy. However, **switching the writer** requires briefly pausing writes to confirm data has caught up and update connections; do not advertise “absolute zero downtime” unless the application, connection pools, caches/queues, and DNS are engineered for it.

## 6. Three Stages: Schema, Full, and Incremental

| Stage | Input | Output | Caveats |
|---|---|---|---|
**Schema** | Supported table/index/view/procedure definitions | Object structure at destination | Triggers, DEFINER/INVOKER, type mapping, unsupported objects |
**Full** | Historical data in selected tables | Initial dataset | Source read / target write load, snapshot consistency, tables without PK |
**Incremental** | Binary logs/WAL/change stream | DML/DDL permitted by link | Retention/log gap, lag, DDL incompatibility, does not auto-stop |

### 6.1. When to Choose Schema + Full?

Appropriate only when the application can **stop writes to the source** for the entire duration of the full copy, or when the data is an immutable snapshot. If the source keeps receiving writes, **full-only will not propagate changes made after the read point to the destination**. DTS documentation explicitly warns to stop writes to the source when using full-only to maintain consistency.

### 6.2. When to Choose Schema + Full + Incremental?

This is the standard choice for **online migration**:

1. DTS synchronizes structures within the supported scope.
2. DTS reads existing data and writes to the destination; the source continues serving normal traffic subject to task constraints.
3. DTS reads binlog/CDC and catches up with changes generated while full load ran.
4. Once stable, the app performs **cutover** when lag is ~0 under the task’s semantics and full verification passes.

### 6.3. Do Not Run a Full Task First and Create an Ad-Hoc Incremental Task Later

If a full copy starts at `T0` and finishes at `T1`, and you create **a new incremental-only task at `T2`**, transactions committed in `(T1, T2)` may **not be captured**. DTS links include built-in checkpoint/cutover coordination when full+incremental is selected **within one task**. Do not manually stitch two tasks without designing log-position continuity and verifying gap absence.

### 6.4. Schema Migration Does Not Mean Migrating Every Security Object

DTS dedicated-cluster documentation notes that schema migration may convert `DEFINER` to `INVOKER` for views/stored programs, and **does not automatically migrate equivalent user accounts/passwords/GRANTs**. Inventory users/roles, triggers, routines, events, functions, charset/collation, and SQL mode; test migration in staging first. On heterogeneous links (e.g., Oracle → MySQL), type conversion introduces even more differences.

## 7. MySQL CDC: Binlog, Event Ordering, and Latency

For MySQL, DTS captures changes from the **binary log** to apply to the destination. MySQL CDC is not merely reading updated rows; details like **event ordering, transaction boundaries, before/after images, and DDL statements** affect the outcome.

```mermaid
sequenceDiagram
    autonumber
    participant API as Spring Boot
    participant SRC as Source MySQL
    participant BIN as MySQL Binlog
    participant DTS as DTS incremental worker
    participant DST as Target RDS
    API->>SRC: UPDATE orders SET status='PAID'
    SRC->>SRC: Commit transaction
    SRC-->>API: Commit OK
    SRC->>BIN: Append row change
    DTS->>BIN: Read changed events / checkpoint
    BIN-->>DTS: Transaction log records
    DTS->>DST: Apply UPDATE/INSERT/DELETE
    DST-->>DTS: Commit result
    Note over API,DST: At points after source commit, target may still be stale
```

**Source commit does not imply strong read-after-write on the destination.** During replication lag, a `SELECT` on the destination can see stale state; therefore do not shift production reads/writes to the destination before the incremental task catches up and verification completes.

### 7.1. MySQL Binlog Prerequisites

According to 2026 DTS MySQL guidance, links requiring incremental CDC typically need:

```ini
# Self-managed MySQL — reference example, DO NOT edit production directly.
[mysqld]
log_bin=mysql_bin
binlog_format=ROW
binlog_row_image=FULL
server_id=2
```

- `log_bin` enables binary logging; on ApsaraDB RDS for MySQL this is typically enabled by the service.
- `binlog_format=ROW` records row-level changes.
- `binlog_row_image=FULL` provides full column images, generally required by precheck for documented MySQL links.
- `server_id` must be unique within the topology when self-managed.
- In a self-managed dual-primary topology, `log_slave_updates` may need to be enabled to record replicated updates.

**Do not use `SET GLOBAL` or edit `my.cnf` in production without assessing restart impact, replication cluster behavior, and rollback.** Parameter requirements also depend on link/engine version, so DTS precheck and the official link guide are authoritative.

### 7.2. Read-Only Status Checks Without Changing Configuration

```sql
-- Read-only commands on a TEST MySQL source or a source with monitoring privileges.
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
SHOW VARIABLES LIKE 'server_id';
SHOW VARIABLES LIKE 'binlog_expire_logs_seconds';
SHOW MASTER STATUS;
```

Command names/availability such as `SHOW MASTER STATUS` can vary on newer MySQL versions, MySQL 8.4+, and managed RDS. Use the corresponding status command or RDS console; **do not request SUPER/global admin privileges just for observation** without approval.

### 7.3. Binlog Retention Must Exceed Actual Outage/Catch-Up Windows

For many DTS MySQL links, documentation recommends **RDS MySQL retain local binlogs for at least 3 days, 7 days recommended**, and self-managed MySQL **at least 7 days**. Some link scenarios have stricter conditions (e.g., 7-day retention for full+incremental). **Use the higher threshold from the specific link guide**, and do not trim aggressively just to save disk space.

If DTS stops for 2 days while logs are purged after 1 day, DTS can lose its source position and **fail to catch up automatically**. Increasing retention after logs have already been deleted **cannot recover lost events**; you must restore from backup or rebuild the task/full load per procedure.

### 7.4. Tables Without PK/UNIQUE Cause Friction

When a table lacks a primary key or unique index, DTS can struggle to uniquely identify which row to update/delete or verify; this risks duplicate rows, slow full migration, and limited incremental/full verification. Prefer adding a meaningful PK/UNIQUE on the source **before migration** if permitted and workload-tested, or review the link’s no-PK table support rather than assuming “DTS automatically detects identical rows.”

## 8. Topology Choices: Network, Source, and Destination

```mermaid
flowchart TB
    ONP["On-premises MySQL"]
    ECS["Self-managed MySQL on ECS"]
    RDSA["ApsaraDB RDS / PolarDB A"]
    RDSB["ApsaraDB RDS / PolarDB B"]
    DTS["Data Transmission Service"]
    NET["VPN Gateway / Express Connect / CEN / DG<br/>or public endpoint when link allows"]
    ONP --> NET --> DTS
    ECS --> DTS
    RDSA --> DTS --> RDSB
```

| Access Method | When Used | Security and Reliability |
|---|---|---|
**Alibaba Cloud Instance** | Integrated RDS/PolarDB endpoints | Region/account/RAM constraints; automatic whitelist check |
**ECS self-managed** | DB running on VM | SG/port/OS-level firewall, DB account |
**VPN Gateway/Express Connect/CEN** | Datacenter/private/connected cloud | Routing, BGP/CIDR, jitter, and bandwidth |
**Database Gateway (DG)** | Self-managed database on supported links | Connectivity and appropriate privileges |
**Public IP** | When migration link supports it and no private path exists | CIDR allowlist, TLS, Internet traffic/cost, exposure risk |

DTS documentation distinguishes that **data synchronization favors internal networks** and does not allow every public connection option that migration supports. A cross-region/cross-border migration link may have specific rules for public endpoints or CEN bandwidth. **Do not assume from a successful migration over the Internet that synchronization will allow the same access method.**

### 8.1. Network Connectivity Does Not Replace Database Privileges

Even if DTS connectivity testing succeeds against `hostname:3306`, it can still lack `SELECT`, replication log privileges, `CREATE TABLE`/DDL privileges on the destination, or key decryption permissions. Conversely, having `SELECT`/`REPLICATION CLIENT` while an SG/whitelist blocks traffic still prevents the task from reading data.

### 8.2. Cross-Account Is Not Just Entering an Account ID

On links supporting cross-account access, **RAM authorization/AssumeRole** is needed so DTS can see and operate resources within scope, in addition to separate database privileges. Source/destination constraints vary by access method. Never use root credentials or grant account-wide `AdministratorAccess` just to pass precheck; grant the documented role and verify audit logs.

## 9. Supported Links: Engine, Edition, and Version Are Mandatory Prerequisites

DTS guides cover many links (source → destination) across **MySQL, PostgreSQL, SQL Server, Oracle, MongoDB, Redis/Tair, PolarDB, AnalyticDB, DataHub**, and other engines, but each link differs on:

| Attribute to Check | Example Question |
|---|---|
Source database | Self-managed MySQL, RDS, PolarDB, or PostgreSQL? |
Destination | RDS MySQL, PolarDB, AnalyticDB, Elasticsearch, or data lake sink? |
Database versions | Is Source MySQL 5.7 → target 8.0 supported? |
Access method | Public, Alibaba Cloud Instance, ECS, CEN/DG/VPN? |
Link type | Migration, one-way/two-way sync, change tracking? |
Schema objects | Are views, indexes, stored programs, foreign keys supported? |
DML | Full `INSERT/UPDATE/DELETE` or only a subset? |
DDL | Are `CREATE/ALTER/DROP/TRUNCATE/RENAME` supported? |
Data types | DECIMAL, JSON, GEOMETRY, binary, charset/collation? |
Cloud regions | Same or different region, cross-border? |
Verification | Are full/incremental/schema supported for this link type? |
Scale & cost | Instance class, full load limits, throughput, billing? |

**Never claim DTS supports a source-destination pair merely because both database names appear in a product table.** Before deployment, open **Migration scenarios / Synchronization scenarios** and the specific link guide; record the link type and documentation update date.

### 9.1. Heterogeneous Migration Requires Schema/Data Mapping Tests

For example, Oracle `NUMBER` may be mapped to MySQL `DECIMAL` by DTS, but you must check:

- Precision/scale, extreme values, NULLs, collation/charset, timezone.
- Stored procedures, triggers, sequences, identity/auto_increment.
- SQL syntax, isolation/locking semantics, and driver differences.
- Constraints, foreign keys, and how DDL is applied.
- Application queries/ORMs relying on engine-specific SQL.

DTS moves data along supported links but **does not automatically rewrite all SQL/ORM code**. For heterogeneous migrations, an application compatibility test plan is mandatory.

### 9.2. RDS and PolarDB Do Not Share the Same Node Model

RDS MySQL typically has primary/HA standby/read-only instances; PolarDB uses a shared-storage RW/RO architecture and cluster endpoints. DTS is a **data transmission service between endpoints**; it does not decide HA topology, read/write splitting, or SQL routing on the destination database. Those changes must be reviewed outside DTS.

## 10. Preparing Database Accounts, RAM, and Secrets

DTS connects to both **source** and **destination** using database credentials; cloud RAM permissions to configure tasks are **separate** from MySQL `GRANT` privileges used to read logs or write data.

### 10.1. Task-Based Permission Matrix

| Principal | Need | What to Avoid Granting |
|---|---|---|
**DTS operator/deployer** | Create/edit tasks, select source/destination, run precheck, view alarms | Unneeded account-wide `AdministratorAccess` |
**Source DB account** | `SELECT` selected objects, binlog/metadata read permissions per link | Unjustified DB admin/DROP |
**Destination DB account** | Schema/data writes, apply DML/DDL per link | Admin across unrelated DBs; shared credentials with app |
**App source writer** | Write only to source before cutover | Writing directly to target before switchover |
**App destination writer** | Write to destination after cutover | Running business APIs under the DTS account |
**Verification account** | Read source/target for reconciliation | Unneeded DROP/ALTER/GRANT |
**Cross-account RAM role** | Allow DTS to discover/operate approved instances | `PassRole/AssumeRole` or secret reads on `*` |

For example, DTS MySQL migration guides require source `SELECT` and replication privileges such as `REPLICATION CLIENT`, `REPLICATION SLAVE`; the target needs create/write rights on selected objects. **This is not a universal minimal GRANT set for every DTS scenario**: consult the guide for the exact source/target/version. Certain prechecks, schema objects, and metadata require additional privileges beyond `SELECT`.

### 10.2. Illustrative MySQL Accounts for Testing

```sql
-- TEST example - run by an authorized DBA after reviewing the exact DTS link guide.
CREATE USER 'dts_source_lab'@'%' IDENTIFIED BY '<GENERATED_SECRET>';
GRANT SELECT ON shop_lab.* TO 'dts_source_lab'@'%';
GRANT REPLICATION CLIENT, REPLICATION SLAVE ON *.* TO 'dts_source_lab'@'%';

-- Target account needs write/schema rights per link. Test scope example:
CREATE USER 'dts_target_lab'@'%' IDENTIFIED BY '<GENERATED_SECRET>';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX
ON shop_target_lab.* TO 'dts_target_lab'@'%';

SHOW GRANTS FOR 'dts_source_lab'@'%';
SHOW GRANTS FOR 'dts_target_lab'@'%';
```

**Warning:** this SQL is **illustrative** and does not guarantee precheck passes for every task; some schema migrations require `DROP`/`CREATE VIEW`/`TRIGGER`/global privileges per the guide. `@'%'` is a wildcard host and must be paired with **private network whitelists, TLS, and source IP/host restrictions**; in production, constrain the host wherever feasible. Passwords must be randomly generated and managed in KMS Secrets Manager or an approved store; never place real values in Git, shell history, or documentation.

### 10.3. When Minimal Privileges Are Not Enough

Precheck may fail because the source role lacks metadata or binlog read privileges. Do not immediately grant `GRANT ALL PRIVILEGES ON *.*`. Read the **exact check name and required action**, adjust the specific privilege, and re-run. If a link requires global rights for certain features, evaluate blast radius and use a **dedicated, time-bound** account for the task; revoke it after cutover.

### 10.4. TLS and Network Allowlists

Per the October 2026 DTS new console guide, the **Test Connectivity** step may automatically add **DTS server CIDRs** to RDS whitelists/SGs depending on the access method. This behavior **does not mean zero security impact**; verify which CIDRs are opened, required routes, TLS/certificate verification, and post-migration cleanup audits. With on-prem/third-party clouds, firewalls/Express Connect/VPN may require manual configuration.

## 11. Preflight Inventory Before Creating a Task

Before opening the DTS Console, the engineering team should record:

| Item | Questions and Evidence |
|---|---|
Database engine/versions | Exact source/target major, minor, charset, collation, SQL mode |
Source topology | Primary, HA, replicas, binlog retention, connection count |
Object inventory | Schemas/tables/views/triggers/routines/events, PK/UNIQUE |
Size & change rate | Total GB, hottest tables, binlog GB/day, peak TPS |
Workload constraints | DDL windows, long transactions, batch writes, large BLOBs |
Network | VPC/SG/whitelist, source/destination RTT/bandwidth, TLS |
Credentials | RAM operator, DB source/target accounts, secret rotation |
Migration type | Schema/full/incremental or synchronization |
Conflicts | Does target already hold data? Table/PK collisions? |
Verification plan | Full, incremental, schema, business reconciliation |
Cutover plan | Maintenance window, write freeze, traffic routing, rollback |
Capacity | DTS class, target storage/IOPS, source load margin |
Risk/compliance | PII, encryption, region/cross-border, logging |
Cost | DTS instance billing, network, source+target running overlap |

### 11.1. Pre-Migration Baseline Measurements

Examples of baselines to capture:

- Source RDS CPU/p95 SQL latency, buffer pool/disk IOPS, and read QPS.
- Peak binlog generation MB/s, retention days, and disk growth.
- Target RDS free capacity/IOPS/connection budget.
- App write TPS, longest transaction, idle/active database connections.
- Business KPIs: order count, paid orders, captured amount, inventory balances.
- Query/schema compatibility, routines/triggers, and database permissions.

DTS typically performs **full table scans** during the full phase, which can cause **metadata locks or elevated load**; schedule an off-peak window and never assume full load is zero-impact.

### 11.2. Verify Replay and Restore Capability

Migration does not replace **backup/PITR**. Before cutover, maintain backups sufficient to restore the source if a task or target becomes corrupt, test restore in staging, and know actual restore durations. For short rollback strategies, backup/binlog retention must cover the entire post-cutover verification window.

## 12. Task Configuration and DTS Precheck

### 12.1. Workflow in the New DTS Console

Alibaba Cloud’s **Configure a data migration task by using the new DTS console** (2026-10-12) describes this flow:

1. Open **DTS Console → Data Migration** or DMS Data + AI → DTS → Data Migration.
2. Select the task/destination **region** as instructed.
3. Configure **source database**: engine, access method, region, instance ID, DB account, network/encryption.
4. Configure **destination database** similarly; strictly verify the target account/instance before saving.
5. **Test Connectivity and Proceed**, reviewing DTS CIDRs/firewall changes.
6. Select **Task Stages** (Schema/Full/Incremental), **source objects**, target mapping, and conflict mode.
7. Configure link-supported **advanced options**: ETL, DDL/DML type filters, retries, monitoring/data verification.
8. Run **Precheck** and resolve every failure/warning.
9. Choose instance class/billing, review changes, and start.
10. Observe schema/full/incremental progress and performance metrics; schedule cutover once checks pass.

The console may offer both **new UI and classic UI**, with differing menu/parameter names. Do not click Start before reading all **Limits** on the form and verifying the task targets the right project/instance; defaults cannot be applied blindly.

### 12.2. Precheck Does Not Guarantee Data Is Correct at All Times

Precheck typically checks networking, privileges, binlog, version/compatibility, objects/PKs, target state, conflict mode, and link limits. It cannot replace:

- **End-to-end business correctness** for orders/payments/inventory.
- Testing application queries/ORMs against the new DB endpoint.
- Business reconciliation while writes are quiesced.
- Testing rollback and client retries under commit outcome uncertainty.
- Throughput/lag SLOs during unexpected source traffic spikes.

If precheck raises a **warning**, understand and obtain sign-off rather than clicking “Ignore” out of habit.

### 12.3. How Risky Are Target Conflict Modes?

Suppose migrating `shop.orders` to a destination that already contains an `orders` table:

| Mode / Condition | Potential Consequence | Handling |
|---|---|---|
Precheck conflict and report error | Task won’t start until resolved | Create clean schema or map names |
Ignore conflict and proceed | Duplicate-PK rows may be skipped; schema differences may fail | **Do not use** to arbitrarily merge data |
Target has active business writers | DTS writes may overwrite or collide | Requires dedicated ownership/dual-write protocol |
Mapping renames schema/table/column | Target does not match source 1:1 | Must update verification and app SQL |

**DTS is not a tool for merging arbitrary records with business-rule conflict resolution in one-way migration.** If the target holds historical data requiring merge, design separate ETL/staging and unique-key mapping; do not enable “Ignore Errors and Proceed” and assume accurate merging.

## 13. Full Load: Throughput and Snapshot Consistency

### 13.1. What Does the Full Phase Do?

DTS reads existing rows from the source and writes them to the destination. Duration depends on:

- Total bytes, row count, object size, BLOB/TEXT columns.
- Indexes/PKs and fragmentation.
- Source read IOPS/buffer pool/CPU.
- Destination write throughput/IOPS/constraints.
- DTS link class and network RTT/bandwidth.
- Parallel task count, long transactions, and DDL.

For example, a 500 GiB DB **cannot have its duration estimated simply by size ÷ Internet bandwidth**, because source scanning, index maintenance, write amplification, target log flushing, and precheck all add overhead.

### 13.2. Writes Continue on the Source During Full+Incremental

DTS combines full load with change capture to synchronize changes occurring during the copy. However, the source still bears load:

```text
At time t:
  app source writes -> binlog growth
  DTS full scan -> source read I/O
  DTS destination load -> target writes

After full scan:
  DTS incremental apply backlog -> lag gradually decreases
```

If the source generates changes faster than DTS can apply them, lag **can never reach 0** and binlog retention may be exceeded. Size for **peak change rate** with headroom, not solely for full copy throughput.

### 13.3. Schema/DDL During the Full Phase

Alibaba Cloud warns **not to run DDL altering tables during schema/full migration** on many MySQL links because the task may fail and source metadata locks can block DDL. Therefore:

1. Enforce a **schema freeze window** on objects being migrated.
2. Defer breaking Flyway/Liquibase migrations.
3. Do not run `pt-online-schema-change` or ad-hoc triggers if unsupported by the link.
4. If schema changes are unavoidable, consult DTS-supported **online DDL** guidance and test beforehand.

Avoid deploying an incompatible schema migration mid-full-load assuming “DTS will automatically keep up with DDL.”

### 13.4. Full-Only and Snapshot Consistency

If the source keeps receiving writes during a full-only migration, row A might be copied at 09:00 and row B at 10:00, leaving the target dataset reflecting **multiple inconsistent points in time**. When downtime is acceptable, **quiesce writes before full-only begins** and reopen writes on the destination only after full verification passes.

## 14. Incremental Capture: Lag, Log Retention, and Apply Errors

### 14.1. What Are the Components of Lag?

```mermaid
flowchart LR
    SRC["Source commit + binlog"]
    COL["DTS collector"]
    CACHE["DTS transport/cache"]
    WR["DTS writer"]
    DEST["Destination commit"]
    SRC -->|"capture delay"| COL
    COL -->|"network delay"| CACHE
    CACHE -->|"apply backlog"| WR --> DEST
```

Lag can result from:

- Source binlogs not yet flushed or long-running transactions.
- Network RTT/bandwidth limits or packet loss.
- Insufficient DTS task class processing capacity.
- Destination locks/IOPS/CPU or slow SQL constraints.
- Large rows/LOBs, massive batch updates, or frequent DDL.
- Source/target failovers and retry/backoff.

### 14.2. Three Clocks Not to Confuse

| Type | Meaning | Limitation |
|---|---|---|
Task status `Running` | DTS process is executing | Does not prove low lag |
Incremental latency | Delta between source timestamp/last applied record | Can be affected by heartbeats/clocks/data activity |
Business visibility | Source commit T → target query sees new version | **Must be tested separately** by business key |

The **View incremental data migration status and performance** guide (2026-09-22) describes **Bandwidth MB/s**, **Migration Performance RPS**, **Migration Latency**, **Task Latency**, DDL count, and Slow SQL. Track **lag + throughput + source/target load** together, because low lag during idle periods does not guarantee capacity when peak load returns.

### 14.3. Throughput and Time-to-Catch-Up

```text
Assumptions:
  Current incremental backlog:    120 GiB
  Source log generation:          10 MiB/s
  DTS effective apply:            20 MiB/s

  Net catch-up capacity = 20 - 10 = 10 MiB/s
  Approx catch-up time  = 120 GiB / 10 MiB/s
                         ≈ 12,288 seconds ≈ 3.41 hours
```

This is a **simplified** model, not a DTS SLA: binlog size does not equal serialized rows sent or target write bytes 1:1; apply throughput varies by row type, parallelism, locks, and SQL. If **source change rate ≥ effective apply rate** during peak, the backlog can grow unboundedly and cannot be fixed by “waiting another 10 minutes.”

### 14.4. When a DTS Task Is Paused

Pausing migration/sync does not automatically stop source writes. While paused, the source continues generating binlogs; upon resume, DTS needs those logs to catch up. If a pause outlasts retention or logs are lost, you may have to **rebuild the full task**. Migration and synchronization also have **different billing rules while paused**, so do not treat pause as zero-cost.

## 15. Data Verification: Checking Discrepancies Before and After Cutover

DTS provides **data verification** on supported source/target links, including full, incremental, and schema checks. Per documentation updated **2026-10-12**, it can be configured under **Advanced Settings** of a migration/sync task or as a standalone verification task depending on mode.

### 15.1. Three Dimensions to Verify

| Check | Objective | Risk |
|---|---|---|
**Schema verification** | Tables, columns, types/constraints match | May differ due to mappings/unsupported objects |
**Full data verification** | Existing datasets match on both sides | Source changing during check; sampling misses rows |
**Incremental verification** | Newly arrived changes applied accurately | Does not detect target edits made outside DTS |

### 15.2. Important 2026 DTS Verification Limitations

- Not supported for **Completed instances**.
- Does not verify tables with **more than 10,000 rows lacking a primary key or unique index** per docs.
- Does not perform incremental data verification if data lacks a PK/unique constraint.
- Not supported for tasks with **multi-table merging**.
- Incremental verification does not detect data modified **directly on the destination** outside DTS.
- Full verification can generate **heavy read load** on source/target, so run with performance margin.
- Sample-based checks validate coverage only at the selected rate/mode, not 100% row equality.

Therefore, before cutover, record the **list of verified tables**, method, timestamp, pass/fail, skipped record count, and tables requiring manual business reconciliation. A DTS success status does not replace this evidence sheet.

### 15.3. Business Invariant Checks

An ordering system also needs to verify:

```sql
-- Run read-only on source and target while writes are quiesced.
SELECT COUNT(*) AS total_orders FROM orders;

SELECT status, COUNT(*) AS cnt
FROM orders
GROUP BY status;

SELECT COALESCE(SUM(amount_vnd), 0) AS captured_amount
FROM orders
WHERE status = 'PAID';

SELECT MIN(id), MAX(id) FROM orders;
```

For sensitive data, avoid printing raw rows. Counts/sums/hashes can be compared **by partition/ID ranges** to localize mismatches, but **matching aggregates do not prove individual rows match** since two errors can cancel out. When strict correctness is required, run full row verification with appropriate permissions and resource budget.

### 15.4. Reconciliation Requires a Snapshot/Watermark

If the source continues accepting writes while you run `COUNT(*)` on both DBs, the two queries can observe **different points in time**, causing “false mismatches.” Compare when **writes are quiesced and DTS lag is 0**, or use a consistent snapshot/source watermark supported by the task/DB. Record the timestamp, isolation level, query version, and scope checked.

## 16. Practical Workflow for a MySQL → RDS Migration Task

### 16.1. Phase 0 — Design and Backup

1. Identify databases/objects to migrate; inventory all application writers/consumers.
2. Provision **test/production target RDS** with matching version, storage/IOPS, private endpoint, and encryption.
3. Ensure source backup/PITR works; test restore/snapshot if permitted.
4. Check MySQL binlog settings/retention and DTS-supported version pairs.
5. Define the cutover window, rollback plan, and criticality tier of tables.

### 16.2. Phase 1 — Task Configuration

1. DTS Console, **Data Migration**, correct region/account.
2. Source: self-managed/ECS/RDS, engine/version, network, database account.
3. Target: ApsaraDB RDS MySQL, endpoint/instance, and dedicated DTS user.
4. Select **Schema + Full + Incremental**, unless an approved reason dictates otherwise.
5. Select objects, mappings, and conflict mode against a **clean target schema**.
6. Enable alerts and verification where supported by the link.
7. Test connectivity, review CIDRs and TLS.
8. Run precheck, fix exact failures; start only when ready.

### 16.3. Phase 2 — Full + Catch-Up

1. Monitor schema creation, row/byte progress, slow SQL, and source load.
2. Once full completes, confirm incremental is applying and **does not auto-stop**.
3. Measure lag RPS/BPS and target CPU/IOPS; spot unsupported DML/DDL.
4. Test the new application build **read-only** against a test target; block business writes to the target.
5. Run verification/reconciliation within approved scope; inspect schema/ORM/indexes.

### 16.4. Phase 3 — Cutover and Confirmation

1. Choose an off-peak maintenance window.
2. **Quiesce writes** from APIs, batches, schedulers, queue consumers, and database users.
3. Wait for DTS incremental to reach steady **Undelayed/low lag** and confirm zero active source write sessions.
4. Reconcile critical tables/transaction counts; take a pre-cutover backup.
5. Switch application JDBC endpoints/secrets and deploy via the rehearsed procedure.
6. Verify APIs, error rates, connection pools, and transactions/idempotency.
7. Establish supported reverse replication if failback is needed; enforce the **single-writer invariant**.
8. Only after stability is confirmed and the rollback window closes should you terminate the task and revoke DTS credentials.

**Modifying production tasks/apps requires authorized approvers and a rehearsed runbook**; do not run commands from this guide directly to freeze or switch a customer-facing source.

## 17. Cutover Runbook: Switching Writers Without Split-Brain

### 17.1. Desired Pre-Cutover State

```text
Source MySQL:
  App remains the primary writer.
  DTS reads binlogs and ships to destination.

Destination RDS:
  Only DTS writes to migrated objects.
  Read-only testing may run under a separate account.

Cutover readiness gate:
  Schema/full phase complete.
  Incremental state healthy + low/undelayed latency.
  Verification/critical reconciliation passed.
  App/queue/cron paths have a quiesce plan.
  Rollback reverse path designed and tested.
```

### 17.2. Reference Sequence of Actions

| Step | Action | Evidence / Condition |
|---|---|---|
1 | Close **new write admission** at gateway/app or enter maintenance mode | No new POST/PUT data writes |
2 | Stop cron jobs, scheduled tasks, ETL writers, and side-effecting consumers | No background DML on source |
| 3 | Wait for in-flight transactions to commit/rollback; stop in-flight writers | DB active write sessions = 0 |
| 4 | Observe DTS incremental catch-up | **Steady** Undelayed/low lag per guide |
| 5 | Final verification of business keys/counters/schemas/CDC positions | Timestamped report, table scope, signer |
| 6 | Take backup and record cutover checkpoint | Ability to restore source/destination |
| 7 | Pause/terminate initial migration direction per link runbook | Prevents writer conflict |
| 8 | Switch JDBC endpoints/secrets/connection pools; open canary traffic | API reads/writes target properly |
| 9 | Gradually open writes on destination with source blocked from business writes | Single writer preserved |
| 10 | Monitor business SLOs, 5xx/p99, DB metrics, exceptions, replication | Go-forward or failback decision |
| 11 | Terminate/release task after rollback window closes; revoke privileges | No leftover tasks/credentials |

DTS’s **Workload switchover procedure** updated **2026-06-20** instructs waiting for **Undelayed** status, stopping application traffic/writes, confirming zero source write sessions, and holding steady for at least roughly **one minute** before pausing. **This is a link-specific guideline**, not a guarantee that “one minute” suffices for every application or verification check.

### 17.3. Quiescing Writes Is Harder Than Changing DNS

A system may have:

- HTTP APIs and GraphQL mutations.
- Batch import workers and Spring `@Scheduled` tasks.
- Kafka/Message Queue consumers still retrying messages.
- RDS stored procedures/events or database triggers.
- ETL/DataWorks jobs writing data back.
- Mobile clients hitting old API endpoints and long-running transactions.
- Admin scripts, backup restores, third-party integrations.

**Disabling the "Place Order" button in the frontend does not guarantee the source stops receiving writes.** Locate all write paths and enforce controls at app/DB/network/account layers. If hard read-only mode or SQL privilege revocation is used, execute inside a maintenance procedure and understand the impact on DTS/internal jobs.

### 17.4. Spring Boot Under a Load Balancer Scenario

```mermaid
sequenceDiagram
    autonumber
    participant G as API Gateway/Ingress
    participant API as Spring Boot API Pods
    participant SRC as Source MySQL
    participant DTS as DTS
    participant DST as Destination RDS
    participant OPS as Release Controller
    OPS->>G: Enable write restriction state
    OPS->>API: Stop queue/cron writers and drain requests
    API->>SRC: Commit remaining transactions
    OPS->>DTS: Wait for steady incremental Undelayed
    DTS->>DST: Apply last pending transactions
    OPS->>SRC: Verify no new business writes
    OPS->>DST: Final consistency checks
    OPS->>API: Deploy new endpoint/secret and refresh pools
    OPS->>G: Canary then open traffic/write paths
    API->>DST: New transactions
```

Some SDKs/DB clients **pool connections** persistently, so changing an environment variable without recreating Hikari datasources/Pods does not immediately shift traffic. When switching, verify **exact hostname/TLS identity/database/schema/account**, close old connections, and report readiness healthy only when transactions succeed against the new target. Never pin DB endpoint IPs.

### 17.5. When Not to Cut Over?

Abort or postpone the window if:

- The DTS task is unhealthy or remaining source binlog retention is too tight for the backlog.
- Full/schema verification has unexplained critical mismatches.
- Uncontrolled writers remain on the source.
- Target CPU/IOPS/space is near capacity or query compatibility tests fail.
- Apps still contain hardcoded source IP literals/old secrets that cannot be changed yet.
- Reverse path/backup or ownership/sign-off is unclear.
- DDL or large transactions are running and lag is climbing.
- There is no recovery plan if the target becomes unavailable.

### 17.6. Zero-Downtime vs. Minimal-Downtime

Online migration typically shrinks write downtime from **the time required to copy hundreds of GB** down to **the catch-up, verification, and app switchover window**. However, it does not guarantee zero downtime: even right after opening the destination, users may see transient 503s from app rollouts, Hikari pool reconnects, cache state, or hidden write paths. Benchmark and set a realistic **cutover RTO/SLO** rather than relying on marketing labels.

## 18. Rollback/Failback: Recovering Without Creating Two Writers

A one-way **source → destination** migration task does not automatically guarantee rollback once the destination accepts writes. After cutover, the source becomes **stale** unless a reverse stream exists.

### 18.1. Three Rollback Tiers

| Option | Condition | Limitations |
|---|---|---|
**Rollback before opening destination writes** | Source remains authoritative; destination has no new business writes | Simple: stay on source, fix task/target |
**Failback with reverse DTS migration/sync** | Target→source link exists, capturing new writes with consistency and ownership | Complex: double-write, schema mapping, conflicts |
**Restore from backup/PITR** | Backups exist with tested RPO/RTO | May lose post-backup changes, longer downtime |

**Do not immediately point the app back to the source when the target errors out** if new target writes have not replicated back to the source. Otherwise, orders just paid on the target can “vanish” from the source after rollback.

### 18.2. The Reverse Path Must Be Verified

2026 DTS cutover documentation includes configuring a **reverse incremental migration** (destination → source) as a rollback option. However, you must:

- Confirm the link supports the reverse direction, database versions, network, and permissions.
- Have a valid **source checkpoint/GTID**; do not assume merely enabling incremental covers every scenario.
- Prevent business applications from writing **the same record to both source and destination**.
- Test updates/deletes, schema changes, out-of-order events, and primary key collisions.
- Measure reverse lag, verification, and rollback cutoff.
- Once the rollback window closes, revoke the reverse task and database credentials.

For systems with strict business requirements, keep the source in a state where **it can accept reverse apply without accepting business writes** until failback is triggered. If linked cutover guidance requires temporarily enabling source write rights for reverse DTS, clearly separate **DTS writer privileges** from **application writer privileges**.

### 18.3. Commit Outcome Uncertainty and Idempotency

Suppose the API sends a transaction to the destination, the DB commits, and the connection drops before the HTTP response arrives; the app sees a timeout. **You cannot assume the transaction rolled back** and retry to create a duplicate order.

Design controls:

- **Idempotency key** per request/user/action enforced with a unique constraint on the destination.
- On response timeout, query the **currently authoritative primary database** to determine the business outcome.
- Use a transactional outbox for side effects such as sending emails/queue messages.
- Do not infinitely retry side-effecting `INSERT`s on transient network errors.
- During rollback, reconcile both DBs by business keys and confirmed outcomes.

```sql
-- Use on a test schema; illustrates order operation uniqueness.
CREATE TABLE order_requests (
    request_id VARCHAR(64) PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

A primary key in a table does not alone implement an entire idempotency protocol; the app must validate `request_id`, transaction boundaries, and how to return prior results on duplicate requests.

### 18.4. Rollback Decision Template

```text
Cutover checkpoint:
  source_writes_frozen_at:
  last_source_commit_position:
  dts_source_to_target_latency:
  full/incremental_verification_status:
  first_target_write_at:

If target fails before first target business write:
  return application to source (validated).

If target already accepted writes:
  check reverse sync health and coverage;
  freeze target business writes;
  verify source has caught up;
  then change routing once, without dual writers.
```

## 19. Data Synchronization: The Right Choice for Long-Lived Flows

### 19.1. One-Way Synchronization

```mermaid
flowchart LR
    APP["App writes RDS MySQL"]
    SRC["Source MySQL"]
    SYNC["DTS one-way synchronization"]
    TARGET["AnalyticDB / RDS report / PolarDB<br/>per supported link"]
    BI["BI / reporting"]
    APP --> SRC --> SYNC --> TARGET --> BI
```

**One-way sync** fits when the source remains the authoritative writer while the destination serves read workloads, analytics, search, or DR. Unlike migration, **there is no mandatory step to move the app writer to the destination**, and the task typically runs indefinitely to keep data fresh.

### 19.2. When to Choose Synchronization Instead of Keeping Incremental Migration Forever?

| Requirement | Why Sync Usually Fits Better |
|---|---|
Add/remove synced tables after initial setup | Sync supports online object modification on eligible links |
Long-term sync over many months | Lifecycle/billing/monitoring designed for steady-state |
Two-way sync between compatible databases | DTS migration tasks do not support that model |
Offload hourly/minute reporting | Sync keeps the destination data source refreshed |
Data governance ETL/filtering | Link features may support mapping/filtering and ETL |
Cross-region DR | Sync can act as a replication component alongside a DR plan |

**DTS synchronization ≠ database HA cluster**: a standby system requires RPO/RTO targets, fencing, promotion, DNS/connection routing, recovery automation, and consistency checks. If the primary fails while sync lags by a few seconds, promoting the replica can lose recent writes; sync alone does not guarantee RPO=0.

### 19.3. Starting Sync Also Includes Schema/Full/Incremental Phases

A MySQL → RDS/analytic target synchronization task can also initialize schema, full data, and start incremental sync—not solely CDC from “the moment Start is clicked.” Selecting incremental-only on an empty destination will not backfill historical records. Check target/source mapping and initialization mode per scenario.

### 19.4. Online Object Modification Differs from Schema Migration

Per the FAQ, synchronization allows **adding/removing objects after full sync finishes and incremental starts** on supported links. However:

- Historical rows of newly added tables are not automatically backfilled unless initialization runs as required.
- Changing column mappings/filters may require rebuild/backfill.
- DDL event support varies by source/target.
- Multi-table merging or conflict modes carry specific restrictions.

Do not blindly enable wildcard sync for all newly created tables containing PII without data classification and access governance.

## 20. Two-Way Synchronization: Avoiding Split-Brain and Conflicts

### 20.1. Bidirectional Model

```mermaid
flowchart LR
    A["MySQL A"]
    FOR["DTS forward A → B"]
    B["MySQL B"]
    REV["DTS reverse B → A"]
    A --> FOR --> B
    B --> REV --> A
```

Two-way sync can be used on certain MySQL-compatible DB pairs for active-active workloads, but **it does not turn two MySQL instances into a serializable distributed database**. When the same row is modified on both A and B nearly simultaneously, differing apply orders from A→B and B→A can cause **conflicts**.

### 20.2. Common Conflicts

| Scenario | Example | Risk |
|---|---|---|
INSERT same PK | Both DCs create `order_id=1001` | Duplicate PK/conflict |
UPDATE same row | A sets status `PAID`, B sets `CANCELLED` | Lost update/inconsistency |
UPDATE missing row | A deletes row, B updates same row | Apply failure or skip |
DELETE/INSERT race | A deletes, B recreates same key | Historical inconsistency |
Auto-increment collision | Both DBs generate IDs in same space | Replication conflict |
Concurrent DDL | A/B alter schema differently | Version drift/task failure |
FK cascading | Source cascade does not emit expected binlog events | Related data inconsistency |

### 20.3. Best Practice: Single Owner per Record or Partition

Partition data by business ownership:

```text
Region A writes:
  orders with region_id='A'

Region B writes:
  orders with region_id='B'

Both sides replicate data to each other for read.
Each order row has exactly ONE business writer at a time.
```

You can use **disjoint ID ranges, globally unique IDs, or tenant/home-region routing** to minimize collisions. However, splitting key ranges does not solve **shared inventory counters, account balances, or a shared customer profile** updated in two places. Those require transaction coordination or a single canonical writer.

### 20.4. DTS Conflict Policies Do Not Solve Business Logic

DTS offers **conflict detection/resolution policies** per link, e.g., dual-side same-PK INSERTs, missing UPDATEs, or overlapping data edits. Policies like ignore/overwrite can keep sync running while silently dropping valid business updates. You must:

1. Identify conflict types and potentially lost data.
2. Define application-level ownership policies first.
3. Choose the DTS conflict mode aligned with business policy, approved by DBA/data owner.
4. Test simultaneous same-key INSERT/UPDATE/DELETE across both clusters and verify outcomes.
5. Alert on conflict events and maintain a reconciliation procedure.

### 20.5. Preventing Replication Loops

Two-way synchronization must recognize records applied by DTS from the peer side to avoid infinite ping-pong replication. Alibaba’s MySQL guide notes DTS may create a database named `dts` on destinations of forward/reverse tasks to **prevent circular replication**. **Do not delete or modify this database** while tasks are running. Also check native replication topologies that could be impacted by internal DTS objects.

### 20.6. RPO and Cross-Region Read Consistency

Even with zero conflicts, if A commits and a user in B reads before DTS applies the change, B returns stale data. This is **cross-region eventual consistency**; if business logic requires read-your-writes, you must:

- Route post-write reads to the owner region or primary.
- Pass a consistency version/watermark token and wait/fall back.
- Never rely on two-way eventual replication to deduct shared inventory/balances without coordination.
- Monitor p95/p99 latency and log retention under network outages.

## 21. Change Tracking: Streaming CDC to Consumers Without a Fixed Target DB

### 21.1. When to Use Change Tracking?

- Invalidate/update a Tair cache when an RDS order changes.
- Feed change events into a fraud detection pipeline or analytics.
- Sync metrics into a bespoke consumer system.
- Fan out via **consumer groups** so multiple downstream systems read the same source.
- Integrate with a Flink-DTS connector or Kafka client in supported modes.

```mermaid
flowchart LR
    SRC["RDS MySQL binlog"]
    CH["DTS change tracking channel"]
    CG1["Consumer Group A: cache updater"]
    CG2["Consumer Group B: audit event processor"]
    CG3["Consumer Group C: analytics stream"]
    RED["Tair cache"]
    AUD["Audit store"]
    BI["Lake/BI pipeline"]
    SRC --> CH
    CH --> CG1 --> RED
    CH --> CG2 --> AUD
    CH --> CG3 --> BI
```

A DTS **change tracking task** defines a source, tracked objects, and consumer network/config; **consumer code** must understand event schemas and handle commits/ACKs. DTS does not run custom app business transformations by default.

### 21.2. Change Tracking Does Not Guarantee Exactly-Once Side Effects

If a consumer receives an `order PAID` event, updates the cache, and crashes before ACKing, DTS/SDK may redeliver the event. Therefore:

- Use **event_id/source commit identifiers** for deduplication.
- Commit ACKs **after** side effects are safely persisted/committed.
- Maintain a dead-letter/quarantine queue for unparseable events.
- Persist consumer offsets and make target writes idempotent.
- Monitor consumer lag and backlog, not just task state.

Per the DTS FAQ, the consumer SDK can **deliver duplicate messages after restarts** due to ACK/offset persistence semantics; never build payment or email handlers assuming “every event arrives strictly once.”

### 21.3. Subscriptions and Read-Only Sources

Per documentation dated **2026-09-22**, DTS change tracking supports RDS MySQL with binlog prerequisites and typically VPC-configured consumer networking. A read-only instance can be used only if it **actually retains the required transaction logs**. Do not assume from “read-only RDS” that every replica exposes an accessible change stream.

### 21.4. Consumer Retention and Downstream SLAs

A change tracking task has a service-supported retention/window, not an infinite log store. A consumer offline for several days can lose the ability to replay old offsets depending on retention. You need:

- Alerts comparing consumer lag against the retention budget.
- A state bootstrap/re-snapshot mechanism if offsets expire.
- DLQ sizing and retry policies.
- Clear start-point and full-snapshot rules when onboarding a new consumer group.

## 22. Filtering, Object Mapping, and ETL in DTS

DTS supports operations such as:

- Mapping **database/schema names**, **table names**, and **column names**.
- Filtering rows via SQL conditions on supported links.
- Selecting replicated DML operations (e.g., INSERT-only).
- Basic ETL or data masking depending on feature/source-target pair.
- Selecting object subsets and adding/removing sync objects.

### 22.1. Filtering Can Make the Destination Dataset Non-Equivalent to Source

Suppose a filter `status='PAID'` sends orders to a reporting store. When a row transitions from `PAID` to `REFUNDED`, whether the target keeps/deletes/upserts that row depends on **how DTS filters changes** on that link. Replicating INSERT-only or misapplying `WHERE` clauses can leave the target stuck at `PAID`. Test transitions **in and out of filters**:

```text
NEW -> PAID -> REFUNDED
  At which stage does the target have a row?
  When status leaves the filter, does the target receive UPDATE/DELETE?
  When status re-enters the filter, does the target insert/upsert?
```

Do not apply complex business filters and then run default verification (which assumes dataset equivalence) to declare the target wrong. If full historical state is needed, it is safer to sync raw/canonical data to controlled storage and build curated datasets in an ETL engine.

### 22.2. Name Mapping Does Not Rewrite Application SQL

If source `shop.orders` maps to target `commerce.order_events`, Spring Boot queries still reference `shop.orders` until code/ORM/config changes. Migration mapping **does not automatically rewrite repositories, stored procedures, dashboards, or transaction semantics**.

### 22.3. Schema Evolution/DDL Requires Planning

- Verify supported DDL/DML operations **for the exact link**.
- During schema/full phases, freeze DDL per DTS warnings.
- For long-lived sync, use **expand-contract migrations** across old/new apps.
- Account for triggers, FKs, generated/invisible columns, and collations.
- Use DMS online DDL or DTS-recommended approaches; avoid running `pt-online-schema-change` where warned against by the link.

### 22.4. Data Governance When Syncing to Analytics

An RDS → analytics task can create a **PII copy** at the destination. Enforce data-level permissions, classification, retention, GDPR/compliance rules within operating boundaries, and keep plaintext credentials out of ETL logs. Verify DTS filter/masking coverage; do not rely on mapping to replace encryption or data consent.

## 23. Spring Boot When Switching Database Endpoints: What Must Change?

### 23.1. Config and Connection Pools

```yaml
# Illustrative application.yml; contains NO real credentials.
spring:
  datasource:
    url: ${JDBC_DATABASE_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 3000
      validation-timeout: 2000
      max-lifetime: 1800000
```

**Environment variables are an injection mechanism**, not where long-lived secrets belong in Git/IaC. In production, fetch DB credentials from KMS Secrets Manager or an approved store, enforcing TLS and least-privilege DB accounts. The JDBC URL must use the **destination RDS endpoint DNS** and MySQL Connector/J-compatible SSL options—never pin an IP.

### 23.2. Safe Deploy/Rollout

1. Stage the target URL/secret in managed config versioning/secrets manager.
2. Test application startup/Actuator readiness against the target database in staging.
3. If database cutover is **all-or-nothing** due to business invariants, avoid rolling rollouts where some Pods write to source and others write to target simultaneously.
4. Only after source writes are frozen and data is verified should you switch the **entire write path** per the release sequence.
5. Drain in-flight transactions before Pod shutdown; enforce bounded timeouts/retries.
6. Verify connection pools, long-running transactions, and retries after commit outcome uncertainty.

Blue/Green deployment is useful to test schema/queries on the target **with read-only credentials before cutover**, but do not open Green write traffic early while Blue still writes to source without a designed dual-write protocol.

### 23.3. Flyway/Liquibase and ORM

During a new version rollout, startup migration runners (Flyway/Liquibase) might inadvertently execute `ALTER TABLE` on the destination or source **mid-DTS full migration**. Therefore:

- Disable automatic schema migrations on unauthorized canary/read-only validation instances.
- Run DDL in compatible release plans during the right phase.
- Check Hibernate `ddl-auto` so it never mutates schemas unexpectedly.
- Test stored procedures, charsets/timezones, isolation levels, and SQL modes.
- Avoid reusing the DTS database account as the app user or vice versa.

### 23.4. Modeling Cutover as a Bounded Feature Flag

Some systems use dynamic config to select source/destination endpoints. Be careful:

```text
phase=BEFORE_CUTOVER
  business_writes: source only
  target: DTS only

phase=CUTOVER_FREEZE
  business_writes: paused / bounded queuing
  DTS: catch-up + final verify

phase=AFTER_CUTOVER
  business_writes: destination only
  source: failback standby/read-only according to plan
```

Do not let individual requests pick a DB via random flags/traffic splits if both databases are not transactionally synchronized; that creates uncontrolled dual-write/split-brain.

## 24. Capacity Planning: Sizing DTS, Log Volume, and Target Performance

### 24.1. DTS Is Not Free on Source/Target Resources

DTS consumes resources across:

- **Source DB:** full table scans, metadata locks, binary log generation, transaction log retention, network.
- **DTS infrastructure:** collector, transport/cache, writer resources, retries.
- **Destination DB:** inserts, updates, deletes, index maintenance, redo/binlog, constraint/index checks.
- **Network:** bandwidth and RTT across regions or on-premises, VPN/CEN/public links.

If the target is smaller than the source and IOPS-throttled, DTS may copy slowly regardless of a large DTS instance class. If the source suffers long-running transactions and blocked table scans, upgrading the DTS spec alone will not resolve it.

### 24.2. Sizing for Concurrent Full Data and CDC Backlog

```text
Hypothetical lab example:

Total existing source data:          800 GiB
Full-load effective throughput:      40 MiB/s
  Raw division:
  800 × 1024 / 40 / 3600 ≈ 5.69 hours

Source change log generated:         15 MiB/s
Incremental apply during catch-up:   30 MiB/s
Net backlog reduction:               15 MiB/s

If full phase builds backlog at 15 MiB/s × 5.69 hours:
  rough backlog ≈ 300 GiB (theoretical model)
  catch-up time ≈ 300 × 1024 / 15 / 3600 ≈ 5.69 hours
```

**Do not treat these two numbers as DTS-committed durations.** Dataset bytes, MySQL binlog bytes, DTS RPS, and destination write bytes **do not scale 1:1**; full/incremental may overlap, and throttling, compression/transaction complexity, and bandwidth vary. This example proves you must size for **full load capacity and peak change rate** together.

### 24.3. Source Log and Cross-Region Constraints

DTS migration scenario documentation from **09/2026** lists source recommendations/limits such as:

- Sufficient source bandwidth, e.g., **≥100 Mb/s** in that scenario guide.
- Low network RTT to DTS for optimal synchronization.
- Peak binlog/log volume must fit within link capacity (docs note thresholds such as under 1 TB/day log volume in corresponding scenarios).
- Large transactions, BLOBs, and high-frequency DDL can induce lag.
- Cross-region/cross-border links have documented bandwidth limits and may require **Cloud Enterprise Network (CEN)** for higher capacity.

These values are **not universal limits for all DTS links**; check the dedicated page for your source engine/region/spec. Never hardcode a global bandwidth number for the entire architecture from a single migration example.

### 24.4. PKs, Indexes, and Constraints Affect Target Writes

Indexes speed up queries and verification, yet every INSERT/UPDATE during full/incremental must update indexes. Sometimes loading a target with full indexes is slower than rebuilding secondary indexes post-import, but **do not arbitrarily drop indexes/foreign keys** for speed while serving live queries or requiring continuity; follow the supported DTS/source-target schema plan and business integrity constraints.

### 24.5. Multiple Tasks Sharing One Source

A single RDS instance may simultaneously serve:

- DTS migration to a new RDS.
- DTS sync to AnalyticDB.
- DTS change tracking for caches.
- Application queries and batch jobs.

Every task adds pressure on source/binlog/network. Binlogs are generated for the **entire database** by design; a link selecting only a few tables does not necessarily eliminate log-reading overhead from unselected tables. Review total task topology and event rates before adding multiple “independent” tasks.

## 25. Monitoring, Alerting, and Data Transmission SLOs

### 25.1. Monitor Beyond "Running"

| Metric / State | Source | Meaning |
|---|---|---|
DTS task state | DTS Console | Running, failed, paused, migrating/sync stages |
Full data progress | DTS migration/sync | Rows/objects progress, estimated count |
Incremental latency | DTS performance monitoring | Source→target backlog by task timestamp |
Bandwidth/BPS | DTS link topology | Data transfer MB/s |
RPS | DTS writer/performance | Number of rows transferred per second |
Slow SQL count | DTS diagnostics/target DB | Apply blocked by slow target operations |
DDL operations | DTS metrics | Schema changes affecting link |
Source binlog retention remaining | MySQL/RDS monitor | Time left to catch up before log purge |
Source CPU/IOPS/QPS | CloudMonitor/RDS/DAS | Full scan/CDC impacting application |
Destination CPU/IOPS/storage | CloudMonitor/RDS/DAS | Apply capacity / post-cutover reads |
Verification mismatch | DTS Data Verification | Rows/fields/schemas out of sync |
Business reconciliation | Approved app/scripts | Paid order amounts, inventory, ledger |
App p95/p99/5xx | ARMS/SLS/Ingress | Actual service quality post-switch |
Reverse sync lag (if any) | DTS reverse task | Failback window and recovery data |
Task fee/usage | Billing/Cost Management | Unclosed incremental tasks accruing charges |

### 25.2. Freshness SLOs Must Define Scope

```text
Business event committed at source T0.
Target row visible at T1 after DTS applies it.

End-to-end visibility lag = T1 - T0.

Example SLO for read-only analytics:
  p99 lag <= 5 minutes during normal load.

Example cutover gate:
  no source writes + DTS incremental undelayed/stable
  + final business reconciliation pass.
```

The 5-minute threshold is an **illustrative business requirement**, not a DTS SLA. Each link has its own latency dashboard; when the source has no new events, heartbeat/timestamp metrics can mislead. Measure **using a marker version/transaction** when confirming specific data visibility.

### 25.3. Actionable Alerts

- Task status changes to **Failed / Paused** outside approved windows.
- Incremental lag climbs steadily and **time-to-binlog-expiry** is low.
- Full phase progress stalls alongside high source/target CPU/IOPS.
- Target disk free space drops below approved headroom.
- Verification mismatches on critical tables.
- Tables missing PK/unique keys were skipped from verification yet marked passed by operators.
- DTS tasks remain running and billing past approved cutoff/closeout.
- Unauthorized writes appear on destination while DTS still owns it.
- Reverse task lag rises during the rollback window.

### 25.4. Designing Run-Scoped Dashboards

Dashboards should show task ID/type, masked source/target IDs, current phase, `startedAt`, last successful checkpoint, source/target latency, full progress, verification status, incident owner, and next action. Sanitize connection logs: never print **DB passwords, AccessKeySecret, JDBC URLs with credentials, or PII**.

## 26. DTS Billing and Cost Control

DTS documentation (**Billing overview 2026-03-28** and **Billing methods 2026-07-28**) describes distinct billing categories:

| DTS Feature | Documented Billing | Governance Needed |
|---|---|---|
**Data migration** | Pay-as-you-go; instance configuration fee during **incremental phase** + Internet traffic where applicable | Stop/terminate task after cutover |
**Data synchronization** | Pay-as-you-go or subscription; Serverless on supported versions/instances | Fees may continue **while paused** |
**Change tracking** | Subscription/pay-as-you-go; instance and data transfer/traffic per mode | Consumer groups, retention, unused tasks |
**Data verification** | Pay-as-you-go per task/mode where supported | Verification resource consumption and billing |
**Dedicated cluster** | Separate pricing model | Avoid for small workloads if unnecessary |

**Never claim all migration is free:** schema/full migration typically waives the **instance configuration fee** in documented modes, yet the incremental phase can incur charges, **network/Internet traffic** may be billed, and source/target DB/compute still cost money. Actual charges also depend on free trials, instance class, region, and current pricing.

### 26.1. Common Billing Pitfalls

1. Incremental migration left running for **weeks** after business cutover because nobody closed it.
2. Paused pay-as-you-go sync tasks continuing to accrue charges.
3. Switching long-lived sync to migration to “save money,” losing object management/monitoring features.
4. Failing to forecast **Internet traffic**, especially across cross-region/third-party endpoints.
5. Provisioning the new target RDS early and running it alongside the source RDS longer than planned.
6. Multiple DTS tasks on one source inflating binlog retention, IOPS, and storage.
7. Verification tasks scanning massive datasets, increasing read load or mode-based fees.

### 26.2. Comparing Two Strategies on the Same Dataset

```text
Scenario A: One-time migration
  3 days initial + incremental catch-up
  1 cutover window
  2 days rollback observation (reverse path if approved)
  then close DTS migration tasks.

Scenario B: Long-term data synchronization
  Schema/full initialization once
  Incremental sync 24/7 for 12 months
  Regular changes to object scope and monitoring
  recurring DTS charges + target DB/analytics resource charges.
```

To choose subscription vs. pay-as-you-go for sync, compare **duration, workload forecast, instance resize/release flexibility, and upfront commitment terms**. Do not assume “subscription is always cheaper” for short runs or workloads needing frequent downscaling.

### 26.3. Budget Guardrails

Assign a task owner, expiry/reminder in the change ticket or infrastructure inventory, budget alerts for DTS/RDS/network, and a **post-migration cleanup checklist**. Upon completion, revoke unneeded CIDR whitelists, rotate/revoke DB task credentials, delete test resource groups/tags, and verify updated billing.

## 27. Security and Data Governance During Transmission

### 27.1. Encryption and Least Privilege Across the Data Path

A network-connected task is still risky if:

- Source credentials sit in plaintext in IaC/Git.
- The DTS operator uses the root Alibaba Cloud account.
- Whitelists open `0.0.0.0/0` instead of DTS CIDRs/private routing.
- Target DB lacks TLS or certificates go unverified.
- Sensitive data moves to an unapproved region/analytics tenant.
- Logs expose raw PII or sensitive SQL parameters.

Enforce **least-privilege RAM roles**, dedicated DB accounts, credential rotation, engine/access-method TLS, OSS/KMS encryption for intermediate data/snapshots where applicable, and audit ActionTrail/DTS/RDS logs as supported.

### 27.2. Both Source and Destination Are Governed Data Stores

During a prolonged migration, identical PII tables reside on **two database instances**. Therefore:

- Assign owners and proper retention/backup policies on both sides.
- Do not treat the target RDS as an open playground for developers to inspect production data.
- Mask data for dev/test; never copy a live customer database into a test account.
- When crossing regions/countries, verify **data residency / legal/contractual constraints**.
- Schedule **source decommissioning** after the rollback window and backup retention period close.

### 27.3. DDL, Triggers, and Foreign-Key Cascades Are Correctness Risks

On some MySQL links, DTS **disables foreign key checks/cascade operations in the apply session** or does not capture changes that **do not emit binlog events**. A source update driven by a cascade or backup restore might not reflect as expected; behavior depends on the scenario. Before trusting that all related tables are synced:

1. Inventory FKs, triggers, stored functions, and out-of-band writers.
2. Check link-specific DDL/DML/constraint limitations.
3. Test parent-child updates/deletes and compare child rows.
4. Do not drop target FK constraints outside the change plan.
5. After migration, verify relational integrity alongside business logic.

### 27.4. Never Confuse Cloud RAM with SQL Grants

A RAM role can create a DTS task yet lack MySQL `SELECT` permissions; a DB user with `SELECT` cannot call Alibaba APIs to create tasks. Validate each plane independently:

```text
Cloud control plane:
  RAM identity -> DTS API / RDS instance descriptors

Database data plane:
  DTS DB account -> MySQL SELECT/binlog/DDL/DML

Network:
  DTS service CIDRs / VPN/CEN/SG/whitelist -> DB port
```

### 27.5. Never Force Through Prechecks with Overly Broad Permissions

If precheck fails because binlog is disabled, **`GRANT ALL`** does not enable binary logging. If a table lacks a PK, granting RAM admin does not add uniqueness. If networking is blocked, disabling TLS or making the DB public is not the default fix. Remediate at the **root-cause layer** instead of widening all permissions.

## 28. DTS Investigation Runbook: Task Status, Data, and Connectivity

### 28.1. Decision Tree from Symptom to Layer

```mermaid
flowchart TD
    A["DTS task failing SLO"]
    B{"Precheck / connection succeeded?"}
    C["Check RAM, MySQL GRANT, SG/VPC/DTS CIDR, TLS"]
    D{"Schema / Full phase completed?"}
    E["Check locks, PK/UNIQUE, DDL, source/target capacity"]
    F{"Incremental latency low and stable?"}
    G["Check binlog availability, apply RPS, target slow SQL, network"]
    H{"Critical tables verification passed?"}
    I["Check conflicts, external target writes, mapping, event gaps"]
    J["Cutover checklist / business reconciliation"]
    A --> B
    B -- "No" --> C
    B -- "Yes" --> D
    D -- "No" --> E
    D -- "Yes" --> F
    F -- "No" --> G
    F -- "Yes" --> H
    H -- "No" --> I
    H -- "Yes" --> J
```

### 28.2. Failure and Remediation Table

| Symptom | Possible Cause | Verification and Remediation |
|---|---|---|
Precheck **Source Connection Failed** | VPC/SG/whitelist/DNS/port/TLS | Test connectivity, DTS CIDRs, source endpoint, TLS |
Precheck **Destination Failed** | Wrong password, missing account grants, target network | Check DB grants, target status, SG |
Precheck binlog fail | `log_bin` off, wrong `binlog_format`, `binlog_row_image` not FULL | `SHOW VARIABLES` / RDS config; fix via DBA |
Migration stuck in Preparing | DTS traversing source objects/metadata | Check source size, table count, wait for phase; inspect diagnostics |
Schema migration error | Unsupported DDL, missing privileges, type mismatch | Adjust object scope and mapping; inspect task logs |
Full phase unusually slow | Source scans, missing PK, target IOPS/CPU bottleneck | Slow SQL, system metrics, DTS spec |
Incremental lag climbing | Source binlog MB/s > apply capacity | DTS BPS/RPS, network, target CPU/IOPS, large transactions |
Incremental task does not auto-stop | Expected behavior when incremental is selected | Terminate only upon cutover/owner approval |
Task fails after long pause | Binary logs purged / insufficient retention | Check log availability; rebuild task if gap occurred |
Target missing historical rows | Incremental-only selected, full skipped | Reconfigure/run full migration and reconcile |
Target diverges from source | Non-DTS target writers, PK conflicts, DDL/mapping | Check target audit, conflict mode, verification |
Verification passes but PK-less tables skipped | Unsupported table coverage | Inspect verification details; manually reconcile those tables |
Verification detects schema differences | Mapping/triggers, collations, mid-task DDL | Review source/target schema and mapping |
Task Running yet target stale | Apply lag, silently stalled task, idle source/heartbeat | Marker transaction test and metrics |
Duplicate rows at target | Missing PK, retry/mapping, conflicting inserts | Unique constraints, exactly-once options if link supports |
Two-way conflict | Both sides writing same PK or row | Business ownership policy, DTS conflict logs |
Flink consumer receives duplicate events | At-least-once/offset ACK/restart | Deduplicate via `event_id`, idempotent sink |
API 500 after cutover | Wrong JDBC URL/SSL/schema/credentials | Hikari pool, Spring Boot logs, target permissions |
App creates duplicate orders after timeout | Non-idempotent retry of side effects | Business idempotency key + authoritative DB outcome check |
Source still receives writes post-cutover | Unquiesced cron/worker/admin app | DB audit, freeze, reconcile both DBs before failback |
DTS costs keep rising | Incremental migration/sync still running or sync paused | DTS task inventory, Billing, and closeout |
Clients reading old source | Stale Hikari DNS/pool connections | Rolling restart/recreate pools and single-writer gate |

### 28.3. Procedure When DTS Lag Spikes Suddenly

1. Identify **task class and phase**: migration or sync, full or incremental?
2. Inspect **Bandwidth, RPS, task latency** in DTS Performance Monitoring.
3. Compare source binlog generation MB/s against target apply capacity; check log retention alerts.
4. Check target **slow SQL/locks/indexes**; did DDL or a massive transaction occur near the spike?
5. If the source is healthy while DTS apply lags, inspect network, instance spec, retries/backoff, and quotas.
6. Temporarily throttle bulk source DML/jobs if permitted without hurting critical transactions.
7. Do not cut over while lag is elevated or unexplained; re-run data verification after catch-up.
8. When scaling up the DTS instance spec, measure before/after RPS/lag and target IO—do not just scale up and declare it “fixed.”

### 28.4. Never Blindly Resume After Lost Binlogs

Some tasks can resume even though source logs were purged, creating a **data gap**. If a task fails due to missing binary logs:

- Do not immediately drop source/target DB tables.
- Record the task checkpoint and missing log range.
- Compare database states, query mismatches, and available backups.
- Choose restore/backfill/full rebuild per the DTS link guide.
- Create a new task only after handling **destination duplicates/conflicts**.
- Never equate a successful restart with filling the data gap.

### 28.5. When DDL or Foreign Key Mismatches Occur

For MySQL:

- Check schema hashes/DDL definitions and modification timestamps.
- Inspect triggers/cascading operations that do not fully surface in binlogs.
- Check `utf8mb4` charset, collation, generated/invisible columns, and index types.
- If the target uses a different engine, review data type mappings (decimal precision, JSON, BLOB, timezone).
- Remediate in **test or a maintenance window**, then re-run verification.

## 29. Comprehensive Lab: RDS MySQL Migration and Choosing Sync

### 29.1. Lab Context

A team has a **test source RDS MySQL** `shop_source_lab` and a **test destination RDS MySQL** `shop_target_lab` on Alibaba Cloud. A Spring Boot application serves an orders API with `orders` and `order_items` tables; the team wants to simulate moving the app to the new RDS. Afterwards, the team must **propose** a separate synchronization task for reporting, without necessarily provisioning and running a long-term service.

**Authorized lab account, synthetic data, and approved budget only.** Do not alter production DTS tasks, do not change binlog settings on shared databases, do not open wide public IPs/whitelists, do not run load tests exceeding quotas, and do not send real customer data into test accounts. Resource identifiers ending in `_lab` are examples only.

### 29.2. Resources and Guardrails

| Resource | Recommended Lab Setup | Guardrail |
|---|---|---|
Source | Test RDS MySQL, a few thousand rows | Backup, binlog retention |
Destination | Test RDS MySQL, clean schema | Sufficient RDS IOPS/storage |
DTS task | Schema + Full + Incremental | Pay-as-you-go, budget alert |
Data verification | Full + incremental if link supports | Monitor load and coverage |
App | Test Spring Boot / test ECS or ACK | Configure endpoint via secret refs |
Accounts | Dedicated DTS source/target + app read/write | Least privilege, no root |
Network | Same region/private routes if possible | SG/CIDR review, TLS |
Metrics | DTS, CloudMonitor/RDS, Spring Boot/SLS | Never log passwords/PII |
Rollback | Pre-cutover snapshot/backup | Do not immediately delete source |

### 29.3. Sample Schema and Fixtures

```sql
-- Run ONLY in the lab-owned SOURCE TEST database.
CREATE TABLE IF NOT EXISTS orders (
    order_id BIGINT PRIMARY KEY,
    request_id VARCHAR(64) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    amount_vnd DECIMAL(18,2) NOT NULL,
    updated_at DATETIME(3) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS order_items (
    item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INT NOT NULL,
    unit_price_vnd DECIMAL(18,2) NOT NULL,
    KEY idx_order_id(order_id)
) ENGINE=InnoDB;

INSERT INTO orders(order_id, request_id, status, amount_vnd, updated_at)
VALUES
    (1001, 'lab-request-1001', 'NEW', 100000.00, NOW(3)),
    (1002, 'lab-request-1002', 'PAID', 200000.00, NOW(3));

INSERT INTO order_items(item_id, order_id, sku, quantity, unit_price_vnd)
VALUES
    (5001, 1001, 'sku-a', 1, 100000.00),
    (5002, 1002, 'sku-b', 2, 100000.00);
```

**This is a minimal practice fixture**, intentionally omitting a foreign key on `order_items` to simplify demo apply order; production schemas need constraints enforcing business invariants. Re-running the `INSERT`s without resetting the fixture causes PK errors; reset/cleanup only the authorized test schema per runbook.

### 29.4. Task A — Migration

1. Verify source/target MySQL version/region/access type and test data tables.
2. Check binlog configuration via read-only SQL and RDS console; ensure retention meets guide rules.
3. Create a DTS migration task, selecting the two instances and database accounts.
4. Choose **Schema, Full, Incremental**, selecting `orders` and `order_items`.
5. On the target, block any app writes to both tables; run precheck and start.
6. Observe schema/full progress. After full completes, continue tracking incremental latency.
7. While migration is running, execute an update on the source:

```sql
-- Run on SOURCE TEST after initial full load or during CDC demo.
UPDATE orders
SET status = 'PAID', updated_at = NOW(3)
WHERE order_id = 1001;
```

8. After DTS catches up, verify the target shows `order_id=1001` with `PAID`; record source update timestamp, target visible timestamp, and lag.
9. Run data verification if supported by the link; record coverage/row differences, plus critical aggregate checks.
10. Quiesce source writes in the lab, wait for incremental Undelayed, and save the checkpoint.
11. Point the test Spring Boot JDBC endpoint to the target using approved config/secrets, then redeploy or refresh pools cleanly.
12. Exercise test GET/POST APIs; confirm the target is the sole writer and the source receives zero business writes.
13. Conduct a rollback drill per the **test plan**: never revert to source if the destination accepted writes without guaranteed reverse replication; you may simulate rollback **before the first target write** to keep the lab simple.
14. Close the DTS task once testing/recovery window ends; check billing and revoke credentials.

### 29.5. Task B — Modeling Synchronization for Analytics

Prompt: post-migration, the enterprise wants **new RDS MySQL → analytic store** order synchronization with a p99 latency SLO of at most **5 minutes**. Propose:

- **DTS one-way synchronization** if the RDS MySQL → target analytic link is product-supported.
- Schema/full initialization and incremental CDC, retention, PKs, and data filters.
- Mapping `shop.orders` → curated reporting objects; review data type compatibility.
- **Prevent** the analytics target from becoming a writer for order transactions.
- Handle row updates/refunds and duplicate events with proper semantics.
- Verification, lag alerts, target query SLAs, and monthly cost.

If the goal is solely an **event stream to update a Tair cache or compute business logic**, learners should explain why **DTS Change Tracking** may fit better than DB-to-DB synchronization. If the target is a DLF-managed OSS data lake, Flink/DataWorks/table formats are required; **DTS does not replace a full lakehouse ETL stack**.

### 29.6. Two-Way Sync Conflict Exercise

Suppose both MySQL A and B hold:

```text
Row order_id=1001:
  A: status=PAID
  B: status=CANCELLED
```

Learners must:

1. Explain why per-DB transaction ordering does not establish global business outcomes.
2. Select a home-region/single-writer ownership rule for `order_id`.
3. Distinguish **business conflict resolution** from DTS technical conflict modes.
4. Design test cases for simultaneous INSERT, UPDATE, DELETE, and auto-increment collisions.
5. Propose cutting over to single-writer if correctness requirements cannot tolerate active-active.

Learners are not required to deploy two-way sync in a test account if the link lacks support or permissions/budget are restricted; a well-reasoned design and test matrix suffices.

### 29.7. Positive and Negative Validation Matrix

| Test | Action | Expected Result |
|---|---|---|
Schema success | DTS creates tables on target | Schema matches within supported scope |
Full data | Source fixture has 2 orders, 2 items | Target holds identical records after full load |
Incremental update | UPDATE source status NEW → PAID | Target reflects update after lag |
Migration target writer deny | Deny app writes to target before cutover | No business side effects on target |
Data verification | Run full/incremental and metadata checks | Coverage documented, critical mismatches = 0 |
Binlog requirements | Verify `ROW/FULL` and retention | Precheck PASS, no unapproved prod edits |
Network negative | Test scope/role missing valid permissions | Task rejected at proper layer without widening IAM |
Cutover quiesce | Disable write paths and wait for catch-up | Source business writes = 0 |
Target app | Spring Boot connects to target RDS | API reads/writes match schema and transactions |
Retry idempotency | Retry same request ID | No duplicate orders created |
Rollback | Return to source before target writes or via controlled reverse path | Zero lost writes / no split-brain |
Cost cleanup | Terminate DTS lab task | No unexpected ongoing incremental charges |

### 29.8. Deliverable Report Template

```text
Project / owner / test environment:
Source DB engine, version, region:
Target DB engine, version, region:
DTS task ID, type, link class, billing:
Objects included / excluded:
Schema & data type mapping notes:
Binlog ROW/FULL and retention:
Precheck PASS / warnings:
Full data rows/bytes/time:
Incremental initial lag / peak / pre-cutover lag:
Target RDS CPU/IOPS/storage:
Verification mode, coverage, mismatch count:
Business reconciliation amounts:
Cutover freeze start/end, JDBC URL host change:
Rollback/failback tested? constraints:
Security/audit: RAM, MySQL grants, whitelist, TLS:
Estimated recurring DTS and RDS charges:
Cleanup/revocation evidence:
```

**A report stating only “DTS Completed” fails** unless it proves source/target consistency within business scope, confirms the app actually uses the new endpoint, verifies zero dual writes, and documents cleanup of temporary accounts/tasks.

## 30. Common Misconceptions About DTS

| Misconception | Accurate Understanding |
|---|---|
“DTS migration and synchronization are two names for the same task.” | They differ in goals, lifecycles, features, and billing, and cannot be converted directly. |
“Selecting incremental in migration makes the task auto-stop once caught up.” | Incremental runs continuously until the operator stops/terminates it per procedure. |
“Schema+Full-only lets the source keep accepting writes safely.” | Full-only does not capture post-snapshot changes; writes must be quiesced. |
“Running full first and creating incremental later loses no events.” | A gap can occur between full completion and incremental start. |
“DTS automatically migrates users/passwords and all stored procedures.” | Schema scope varies by link; SQL accounts/grants require separate handling. |
“Any two supported databases support two-way sync.” | Support depends on the **specific source-target link/versions**, never assumed. |
“Use an endless migration task for long-term data sync because there’s no difference.” | Synchronization provides online object modifications, two-way options, and dedicated billing. |
“Change tracking automatically applies to the target RDS.” | Consumers/connectors must receive events and execute side effects. |
“Data verification PASS means 100% of tables and rows were compared.” | Scope/method/support/PK/coverage limits apply; inspect the detailed report. |
“DTS precheck PASS guarantees an accurate migration.” | Precheck does not replace performance testing, final verification, and business checks. |
“Missing primary keys is harmless.” | Increases duplicate/update ambiguity and limits verification and full scans. |
“Just enabling binlog on source MySQL is enough.” | Still requires `ROW`, `FULL`, retention, privileges, and source/target compatibility. |
“1-day binlog retention is always sufficient.” | Pauses/lag/full loads can run longer; follow the specific link guide. |
“Increasing retention after logs are purged restores lost data.” | Purged log events cannot reappear. |
“0-second lag means all critical rows are reconciled.” | Requires marker/verification plus checks on scope, clocks, and heartbeats. |
“Task Running means the target is ready to be the writer.” | Lag, full phase, schema mismatches, or incomplete testing may remain. |
“With DTS, pausing writes at cutover is unnecessary.” | Quiesce writers to prevent split-brain and run final reconciliation. |
“Changing the JDBC URL finishes the migration.” | Connection pools, cron/jobs, background writers, secrets, and TLS also need updating. |
“Rollback only requires changing the hostname back to source.” | Once target accepts writes, source lags behind; reverse/failback/reconciliation is required. |
“Reverse incremental can be started anytime without checkpoints.” | Needs link support, valid source/target state, and accurate log positions. |
“Two-way sync means global database ACID.” | Concurrent writes to the same row can conflict; ownership/concurrency design is required. |
“DTS ignore-conflict is a valid business rule for all orders.” | Can drop updates; business logic must follow source-of-truth rules. |
“Splitting ID ranges solves every conflict.” | Shared counters/balances/profiles can still collide across regions. |
“Schema mapping table renames automatically fix ORM code.” | App SQL/queries/configs still require updating. |
“Filtering to sync only PAID rows stays right after refunds.” | Records leaving the filter require proper delete/update semantics. |
“DTS supports DDL so any online DDL tool works.” | Supported DDL varies by link; some `pt-online-schema-change` flows are unsupported. |
“Syncing data into analytics needs less security than the source.” | Replicated data still requires IAM, encryption, retention, and classification. |
“An RDS private endpoint gives DTS full permissions.” | Cloud RAM, database GRANTs, and networking are three independent layers. |
“Opening `0.0.0.0/0` and granting DBA fixes precheck quickly.” | Raises exposure and usually does not fix binlog or mapping errors. |
“Free full migration means the entire project costs nothing.” | Incremental/DTS traffic, source/target RDS, logs, and network still incur charges. |
“Pausing sync stops all billing.” | Pay-as-you-go sync may still incur charges while paused. |
“Leaving unneeded tasks running has no downside.” | Can accrue bills and leave unnecessary credentials/network access open. |
“DTS replaces database backup/PITR.” | DTS transmits data; it does not replace independent restore points. |
“Losing connection after COMMIT proves the transaction rolled back.” | Commit outcome is uncertain; idempotency and outcome verification are required. |
“MySQL CDC guarantees every external side effect is exactly-once.” | Consumers/sinks require idempotency and proper ACK/offset handling. |
“Equal row counts mean accurate data.” | Content, amounts, FKs, state transitions, and ordering can still be wrong. |
“Identical source and target schemas guarantee the app will run.” | Connections/TLS, SQL mode, collations, query plans, and transactions still differ. |
“DTS never creates meaningful load.” | Full scans, index updates, and verification consume source/target CPU/IOPS. |

## 31. Review Questions

1. Which functional areas does DTS support, and which responsibilities stay with the application/DBA?
2. Compare migration, synchronization, change tracking, and data verification by goal, lifecycle, and target system.
3. When should you use full-only migration, and when must source writes stop?
4. Why does online migration typically need **Schema + Full + Incremental** selected from the start?
5. What can be lost if a full task runs from T0–T1 and an incremental task is created later at T2?
6. Does DTS incremental migration auto-stop when lag hits 0? Why does this matter for billing?
7. A source RDS MySQL serving orders needs to sync to AnalyticDB for 12 months: choose migration or synchronization? Explain.
8. If you only want CDC events for a cache-updating consumer, when is change tracking better than direct sync?
9. Can a data migration task be converted directly into a data synchronization task?
10. Sketch the data flow: MySQL binlog → DTS collector → writer → destination.
11. What do the three requirements `log_bin`, `binlog_format=ROW`, and `binlog_row_image=FULL` mean?
12. Why must binlog retention exceed pause/outage/catch-up durations?
13. If an essential binlog segment was already purged, does raising retention afterward recover it?
14. Why do tables lacking PK/UNIQUE introduce duplicate risks and verification coverage limits?
15. For RDS MySQL → RDS MySQL, how do you determine source/target account privileges?
16. Distinguish RAM DTS operator, database user, and network permissions.
17. Why does passing Test Connectivity not prove the source DB account has sufficient CDC privileges?
18. What must be reviewed when DTS automatically adds CIDRs to an RDS whitelist?
19. Which data types, DDL, and SQL semantics must be reviewed in a heterogeneous Oracle → MySQL migration?
20. How can source DDL during schema/full migration break a task?
21. What risks arise from “Ignore Errors and Proceed” when the target table already holds records?
22. Roughly how long does an 800 GiB full load take at 40 MiB/s under the simple model, and why does real-world time differ?
23. If the source produces 20 MiB/s of binlog while the target applies only 15 MiB/s, how will lag behave?
24. How do BPS, RPS, migration lag, and target slow SQL metrics help isolate bottlenecks?
25. Why cannot DTS task `Running` be the sole cutover condition?
26. Compare full data verification with incremental verification; what are the limits for tables without PKs?
27. What should business reconciliation check beyond `COUNT(*)`?
28. Why can comparing rows while the source still receives writes produce false mismatches?
29. List all application write paths that must be quiesced before cutover.
30. Why might some Spring Boot Pods retain source JDBC connections after environment variables change?
31. When should the initial migration direction be paused/terminated to open the destination writer?
32. If cutover fails after the target accepted 10 new orders, can you revert to source simply by switching the URL? What is needed first?
33. When is a reverse DTS task appropriate to prepare for failback?
34. Why is the single-writer invariant more important than “both DBs are online”?
35. How can two-way sync conflict on INSERT, UPDATE, and DELETE?
36. How can an “ignore conflict” policy silently lose valid updates?
37. Why do disjoint ID ranges fail to solve shared account balances edited in two regions?
38. Why does data synchronization not replace database HA/PITR?
39. In change tracking, why can a consumer receive duplicate messages after a restart?
40. Should a consumer ACK before or after writing a side effect? What must be guaranteed?
41. How can a filter syncing only `PAID` rows become wrong after a refund?
42. When a sync task is paused, why can it still incur charges and accumulate backlog?
43. How do 3 concurrent DTS tasks on one source database affect performance?
44. Why should root/`AdministratorAccess` not be used for each DTS task?
45. What steps control personal data exposure when syncing to analytics or another region?
46. Which cost components are often overlooked when looking only at the DTS instance fee?
47. Draft a runbook for an incremental migration failure caused by purged MySQL logs.
48. Propose alerts for a migration task during the 24 hours preceding cutover.
49. Design a test confirming Spring Boot does not create duplicate orders if the database commits before a connection timeout.
50. Write a cutover go/no-go plan covering verification, lag, quiescing, rollback, and target capacity.

## 32. Official Reference Documentation

The Alibaba Cloud DTS references below were verified against **November 2026** documentation. Apply exact specifications only for the **source-target link, region, engine, minor version, instance class, and network access method** of your real system.

### Overview, Migration/Synchronization Selection, and Task Configuration

- [DTS — FAQ: Differences between migration and synchronization](https://www.alibabacloud.com/help/en/dts/faq)
- [DTS — Migration scenarios and supported links](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios)
- [DTS — Getting started: Data migration guide](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task)
- [DTS — Configure a migration task in the new DTS console](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console)
- [DTS — Configure a data migration task in a dedicated cluster](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-data-migration-task)
- [DTS — Migration issues and FAQ](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues)
- [DTS — Source and destination synchronization limitations](https://www.alibabacloud.com/help/en/dts/support/data-synchronization-and-migration-share-the-same-source)

### MySQL Binlog, Restrictions, Synchronization, and Two-Way Conflicts

- [DTS — Source database binary log checks](https://www.alibabacloud.com/help/en/dts/user-guide/precheck-on-the-binary-logging-of-the-source-database)
- [DTS — Prepare MySQL accounts and binary logging](https://www.alibabacloud.com/help/en/dts/user-guide/create-an-account-for-a-self-managed-mysql-database-and-configure-binary-logging)
- [DTS — Considerations and limits for migrating from MySQL](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mysql-database)
- [DTS — Considerations and limits for synchronizing from MySQL](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-synchronizing-data-from-a-mysql-database)
- [DTS — Prepare database accounts for synchronization](https://www.alibabacloud.com/help/en/dts/user-guide/prepare-the-database-accounts-for-data-synchronization)
- [DTS — Two-way synchronization between MySQL instances](https://www.alibabacloud.com/help/en/dts/user-guide/configure-two-way-data-synchronization-between-mysql-instances)
- [DTS — Conflict resolution policy](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-conflict-resolution-policy)
- [DTS — Synchronize an entire instance (limited canary feature)](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-entire-instance)

### Verification, Cutover, Monitoring, and Stopping Tasks

- [DTS — Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification)
- [DTS — View data verification results](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details)
- [DTS — Data verification issues](https://www.alibabacloud.com/help/en/dts/support/data-validation-problem-set)
- [DTS — Workload switchover and rollback procedure](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1)
- [DTS — Stop a data migration task](https://www.alibabacloud.com/help/en/dts/user-guide/stop-a-data-migration-task)
- [DTS — Monitor incremental migration status and performance](https://www.alibabacloud.com/help/en/dts/user-guide/view-the-connection-status-and-performance-of-incremental-data-migration)

### Change Tracking and Billing

- [DTS — Get started with change tracking](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-change-tracking-task)
- [DTS — Create an RDS MySQL change tracking task](https://www.alibabacloud.com/help/en/dts/user-guide/track-data-changes-from-an-apsaradb-rds-for-mysql-instance)
- [DTS — Manage consumer groups](https://www.alibabacloud.com/help/en/dts/user-guide/manage-consumer-groups)
- [DTS — Troubleshoot change tracking tasks](https://www.alibabacloud.com/help/en/dts/user-guide/troubleshoot-issues-in-change-tracking-tasks)
- [DTS — Billing overview](https://www.alibabacloud.com/help/en/dts/product-overview/billing-overview)
- [DTS — Billing methods](https://www.alibabacloud.com/help/en/dts/product-overview/billing-methods)
- [DTS — Change the billing method](https://www.alibabacloud.com/help/en/dts/product-overview/change-the-billing-method)

**Verification date:** 2026-11-29. Key update dates: DTS FAQ **2026-08-31**, migration scenarios **2026-09-22**, new-console migration guide **2026-10-12**, verification **2026-10-12**, switchover procedure **2026-06-20**, two-way MySQL **2026-09-22**, MySQL synchronization limitations **2026-10-13**, change tracking MySQL **2026-09-22**, billing methods **2026-07-28**. Documentation is subject to change; re-check release notes and linked task limitations before making production changes.

**Conclusion:** **Migration** suits a single source-relocation point and requires the workflow **schema/full/incremental → verify → quiesce writes → cutover → rollback window → close task**. **Synchronization** suits long-term data flows and demands managing lag, resources, permissions, data ownership, and—when two-way—conflict policies. **Change tracking** delivers events to consumers but requires custom deduplication/offset/idempotency handling. DTS reduces data-transfer toil, yet the architecture is safe only when **no uncoordinated dual writers exist, business validation passes, failback is prepared, and task cost/lifecycle are tracked**.
