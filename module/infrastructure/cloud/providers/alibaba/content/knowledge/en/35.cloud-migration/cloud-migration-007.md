# Coordinating Application Migration with Database Migration Pipelines on Alibaba Cloud

## 1. Context and Lesson Objectives

In the `CLOUD_PROVIDERS_ALIBABA` module, learners build and operate applications on Alibaba Cloud from accounts, permissions, VPC, ECS, OSS, and databases to containers, serverless, and event integration. When migrating a Java/Spring Boot application from a data center or another cloud to Alibaba Cloud, provisioning ECS/ACK and deploying containers is usually much faster than migrating a continuously used database. If the application delivery pipeline and database migration pipeline are uncoordinated, the system can suffer **split-brain**, read stale data, write to the wrong database, or break real-time synchronization.

This lesson belongs to the **Migrating Systems to Alibaba Cloud** chapter, focusing directly on **"Coordinating Application Migration with Database Migration Pipelines."** The goal is to turn two independent workstreams into **a single migration workflow with checkpoints, go/no-go gates, and recoverability**.

After this lesson, learners can:

1. Clearly separate the **application delivery pipeline** from the **database migration/data replication pipeline**, and build a dependency timeline.
2. Choose between **offline migration** and **near-zero-downtime migration** using Alibaba Cloud **Data Transmission Service (DTS)**, understanding schema/full/incremental stages and cutover stops.
3. Design **database schema compatibility** across multiple application versions using the **expand–migrate–contract** pattern, avoiding arbitrary DDL during DTS schema/full migration.
4. Connect **ECS/ACK ↔ RDS/PolarDB** over appropriate VPC/VPN/Express Connect links, using RAM, database accounts, and Secrets Manager securely.
5. Define **CDC lag, verification, write fencing, draining, cutover, and rollback** as concrete gates.
6. Prevent duplicate writes, lost events, and **RDS ↔ OSS ↔ queue** drift when shifting traffic from the old application to the new application.
7. Organize rehearsals, monitor **DTS/ARMS/SLS/CloudMonitor**, write runbooks, and budget dual-environment overlap costs.

**Running Scenario:** `order-platform` is a Spring Boot application on on-premises VMs using self-managed MySQL, saving invoices and publishing events after order creation. The team wants to move the API to **ACK**, background workers to **ECS**, the database to **ApsaraDB RDS for MySQL**, objects to **OSS**, secrets to **KMS/Secrets Manager**, and traffic via **ALB/DNS**. The database handles thousands of transactions per minute; migration must keep transactions valid, auditable, and minimize write disruption.

> **Scope and Safety:** examples use MySQL → RDS MySQL for comprehensive study; other source/destination pairs (PostgreSQL, SQL Server, Oracle, PolarDB, etc.) have different log types, privileges, data types, DTS limits, and verification tools. Never test cutover, stop DTS, alter DNS, or configure production writers without approval. IDs, accounts, regions, timings, commands, and acceptance criteria here are templates; treat results as real only with evidence from an authorized environment.

## 2. Migration Is Two Pipelines Serving One Business State

### 2.1. Why Successful Deployment Does Not Mean Migration Is Complete

A CI/CD pipeline can report `Deployment Available` because new Pods run normally, yet the application still connects to the source MySQL. Conversely, DTS can report **full migration completed** while the app still writes to the old MySQL and **incremental changes continue piling up**. Only when **both the application and database use the single authoritative data store** and business invariants pass can migration be accepted.

```mermaid
flowchart LR
  SRC["Code + Git release"] --> CI["CI: build, test, scan"]
  CI --> ACR["ACR immutable image digest"]
  ACR --> CD["ACK/ECS deploy (no write traffic yet)"]
  CD --> GATE["Migration release gate"]
  DBSRC["MySQL source"] --> DTS["DTS schema + full + CDC"]
  DTS --> RDS["RDS destination (passive)"]
  RDS --> VERIFY["Data verification + lag health"]
  VERIFY --> GATE
  GATE --> CUT{"Cutover approved?"}
  CUT -->|No| STANDBY["Keep replication running, fix issues"]
  CUT -->|Yes| FENCE["Freeze source writes + drain"]
  FENCE --> SYNC["CDC catch-up + final verify"]
  SYNC --> SWITCH["Switch app config + traffic"]
  SWITCH --> NEW["RDS becomes sole writable authority"]
  NEW --> HYPER["Observe + reconcile + close"]
```

Here the **deployment pipeline** ensures the application version is ready, while the **data pipeline** ensures the target database reaches a sufficiently fresh recovery point with the right schema. The **cutover coordinator** (controlled human and/or automated process) joins the two pipelines; never let either pipeline decide the switch time independently.

### 2.2. Three "Sources of Truth" That Must Align

| Layer | Desired Truth | Actual Truth | Evidence |
| --- | --- | --- | --- |
| **Application** | Git SHA, ACR image digest, profile, and expected DB endpoint | Which version Pods/ECS run and which DB they connect to | CI release, ARMS traces, app health, and connection audit |
| **Database** | Schema version, table list, recovery checkpoint | Rows and change events applied on RDS | DTS progress/latency, verification results, SQL business checks |
| **Traffic/writer** | Only one environment authorized to create side effects | ALB/DNS routes, queue consumers, and actual transactions | Traffic logs, write gate, DB audit, broker offsets |

**Single-writer rule:** in a one-way source → destination cutover, at any instant only one database may accept business writes **for the same dataset**. Never run old and new apps writing to two independent databases unless a dedicated bidirectional sync and conflict-resolution design is built and tested.

## 3. Choosing a Migration Strategy by RTO/RPO and Degree of Change

### 3.1. Offline vs. Near-Zero-Downtime Migration

| Approach | Database Pipeline | Application Pipeline | Pros | Cons |
| --- | --- | --- | --- | --- |
| **Offline / maintenance window** | DTS schema + full; source stops writes throughout | Deploy new app once full restore finishes | Simple ownership and logging | Long write outage equal to copy + verify + switch |
| **Full + incremental CDC** | DTS schema + full + incremental; source keeps writing most of the time | New app tested read-only; cut over once lag drops | Minimizes write-freeze window | Must monitor logs, lag, DDL, checkpoints, and control switch |
| **Read replica / backup restore** | Clone/restore + replication per service/engine | Depends on cutover strategy | Fits certain workloads | Not all sources compatible; different recovery points and networks |
| **Per-domain refactor** | Migrate by partitioned DB/table/domain ownership | Route one capability at a time | Shrinks single-shot blast radius | Risk of distributed transactions, cross-domain joins, and dual writers |
| **Blue/green app on shared DB** | Does not necessarily migrate data | Shift traffic between app versions only | Great for app releases | **Does not replace** physical database migration |

For systems with continuous write traffic, **DTS schema + full + incremental** is typically chosen to minimize downtime; Alibaba Cloud describes this as near-zero/zero-downtime under product conditions. **Never promise literal "0 seconds of interruption"** before measuring the write-freeze window, TCP reconnects, cache invalidation, and verification time.

### 3.2. Initial Decision Questions

- **RTO/RPO:** what is the maximum allowed write outage and maximum tolerable transaction loss?
- **Data volume & change rate:** DB size in GB/TB; binlog GB/hour; peak write transactions/s?
- **Schema drift:** does source use stored procedures, triggers, `DEFINER`, collations, charsets, partitions/indexes, or vendor-specific SQL?
- **Connectivity:** on-premises → Alibaba via VPN Gateway/Express Connect/Smart Access Gateway or Internet? Are RTT and egress suitable?
- **Application compatibility:** have JDK, MySQL driver, TLS, transaction isolation, timeouts, connection pools, and JDBC URLs been tested?
- **Shared data:** does the source MySQL serve other apps that cannot cut over together?
- **Rollback horizon:** how long is failback to source permitted, and via what sync mechanism?
- **Compliance:** are resident region, KMS keys, accounts, private network, and retention approved?

When answers are unclear, prioritize **assessment/rehearsal** rather than running production DTS as a "trial test" on critical data.

## 4. Inventory, Dependency Graph, and Ownership

### 4.1. Building a Real Dependency Map

```mermaid
flowchart TD
  USER["Client"] --> GATE["DNS / ALB / gateway"]
  GATE --> APPOLD["Old on-prem app"]
  GATE --> APPNEW["New ACK/ECS app"]
  APPOLD --> DBOLD["Source MySQL — writer before cutover"]
  APPNEW --> DBNEW["Target RDS MySQL — writer after cutover"]
  DBOLD --> DTS["DTS full + incremental"]
  DTS --> DBNEW
  APPOLD --> OBJOLD["File/object source"]
  APPNEW --> OSS["OSS target"]
  APPNEW --> Q["Queue + workers"]
  APPOLD --> Q
  APPNEW --> SECRET["RAM/KMS/Secrets"]
  APPNEW --> NET["VPC/SG/DNS"]
  APPNEW --> OBS["ARMS/SLS/CloudMonitor"]
```

**The diagram does not imply** both apps perform writes concurrently. During testing, the new app runs read-only or non-side-effect shadow traffic while the old app remains writer. After cutover, the old app must be write-fenced and stop consuming side-effect events before the new app starts.

### 4.2. Resource and Data-Level Inventory

| Area | Minimum to Record | Owner |
| --- | --- | --- |
| Source DB | Engine/version, size, peak TPS, binlog, PK, schema, backups | DBA |
| Target RDS | Instance/region/edition, storage/quotas, charset, backups, read/write endpoints | Cloud DBA |
| DTS | Instance ID, source/destination types, object list, migration stages, latency, alerts | Migration operator |
| App | Git SHA, image digest, schema contract, config vars, deployment revisions | App owner |
| Network | VPC/vSwitch, VPN/Express Connect, SG/allowlists, DNS/TLS, endpoints | Network/SRE |
| Identity | RAM roles, DB accounts, DTS privileges, ACK RRSA/Secrets Manager | Security |
| OSS & queue | Object keys, business IDs, event IDs, DLQ, consumer offsets | Data/app owner |
| Traffic | ALB/SLB/DNS, health checks, rates, write/read routing | SRE |
| Quality | Baseline counts, checksums, sample queries, invariants, acceptance criteria | QA/business owner |
| Recovery | Source backups, RDS backup/PITR, cutover rollback plan | Incident commander |

Do not just count tables in MySQL. Inspect **stored routines, triggers, views, users/grants, scheduled jobs, schema migrations, application queries, foreign-key behavior**, and file/object references: these are discrepancies that often surface only after switching the app.

### 4.3. Who Has Decision Authority Over What?

- **App owner:** compatibility, feature flags, startup health, version promotion, and business smoke tests.
- **DBA/data owner:** database schemas, DTS permissions, lag, verification, checkpoints, and data boundaries.
- **Platform/SRE:** ACK/ECS/VPC, ALB/DNS, traffic switching, incident command, rollback.
- **Security:** RAM/DB accounts, TLS, data residency, auditing, secret rotation.
- **Release/change manager:** windows, approvals, on-call roster, go/no-go timing.
- **Business validator:** confirms orders, invoices, payments, and event states post-cutover.

**A writer-switch decision** requires sign-off from both **app and data owners**, because "DTS healthy" and "app healthy" are each necessary but neither alone is sufficient.

## 5. Preparing Schemas with Expand–Migrate–Contract

### 5.1. The Problem When the New App Needs a New Schema

Suppose the old app uses `orders.total_amount` (DECIMAL) while the new version wants `orders.currency_code` and updated pricing logic. If you deploy the new app before target RDS has that column, startup or writes fail. If you drop `total_amount` right away, the old app breaks and rollback becomes hard.

Apply **expand–migrate–contract**:

1. **Expand:** add **backward-compatible** columns/tables/indexes at the source via DDL before starting DTS, or during an approved compatible maintenance phase. Avoid altering schemas during DTS schema/full migration if the scenario prohibits it.
2. **Migrate:** migrate schema/data and deploy the new app supporting both schemas (or read-only) for validation.
3. **Switch:** flip writer from source to destination once CDC catches up and validation passes.
4. **Contract:** after the hypercare/rollback horizon, drop legacy fields via a separate migration backed by backups and tests.

Example illustrative *expand* change (run only on test DB/approved change window):

```sql
-- Illustrative controlled DDL only; evaluate locks/online DDL
-- and MySQL/RDS compatibility on the real schema.
ALTER TABLE orders
  ADD COLUMN currency_code CHAR(3) NULL;

-- Backfill in small, idempotent, load-measured batches;
-- never run unbounded full-table updates in production.
UPDATE orders
SET currency_code = 'VND'
WHERE order_id BETWEEN 1 AND 10000
  AND currency_code IS NULL;
```

**Never run `ALTER TABLE` mid-way through DTS schema/full migration** just because a PR merged. Freeze DDL plans per phase. For online schema tools or triggers, inspect the limits of the exact DTS migration scenario; never assume all DDL is handled safely by incremental sync.

### 5.2. App/Schema Compatibility Matrix

| App Version | Schema V1 | Schema V1+Expanded | Schema V2 (Contracted) |
| --- | --- | --- | --- |
| `order-api-old` | OK | Usually OK if DDL is backward compatible | May FAIL |
| `order-api-migration` | Needs check | OK, supports reading null/backfilled columns | Likely OK |
| `order-api-new` | May FAIL | OK if handling un-backfilled values | OK |
| Rollback to old version | Possible | Possible | Dangerous if old fields removed |

Test CRUD/SQL migrations on a **database matching source/target**. Specifically verify MySQL collations, timezone, `sql_mode`, default transaction isolation, JSON/ENUM/DECIMAL, foreign keys, `auto_increment`, indexes/query plans, and SQL privileges.

### 5.3. Flyway/Liquibase and DTS Should Not Edit Schemas Simultaneously

If Spring Boot uses **Flyway or Liquibase auto-migrate on startup**, deploying multiple ACK Pods can trigger DDL while DTS is copying schemas/full data. Design rules:

- Assign a single **schema migration owner** in the release pipeline; prevent every Pod from auto-running DDL during migration.
- Execute expand DDL **before configuring DTS**, after checking workload locks/compatibility.
- Keep schemas stable through schema/full migration; check support/limitations for incremental DDL.
- At cutover, before enabling the new app, verify **schema version and required objects**.
- Run contract DDL **after** the rollback horizon ends, in a separate release.

**DTS migrates structure and data**, while the app's schema migration tool governs release schema evolution. Never let both modify the same tables at the same time.

## 6. Data Transmission Service: Three Stages and Constraints

### 6.1. What Does DTS Do?

| DTS Stage | Input | Output | Risks |
| --- | --- | --- | --- |
| **Schema migration** | Tables, views, routines, indexes, etc. per support | Compatible DDL/objects on RDS | `DEFINER`/`INVOKER` changes, unsupported objects |
| **Full data migration** | Existing rows in selected tables | Baseline dataset at destination | Raises source read IO, target write IO, table fragmentation |
| **Incremental data migration** | MySQL binary logs/CDC | Supported DML/DDL from start point to near real-time | Lag, binlog retention, unsupported changes, target conflicts |

**Schema + full without incremental:** if the source keeps accepting writes during copy, the destination misses those changes. Thus an offline strategy requires **stopping source writes before full migration**. **Schema + full + incremental:** the source can serve writes most of the time, yet **cutover must still coordinate stopping writers, waiting for CDC catch-up, and switching ownership**. See [DTS guide over VPN/Express Connect](https://www.alibabacloud.com/help/en/dts/user-guide/migrate-data-from-a-self-managed-mysql-database-connected-over-express-connect-vpn-gateway-or-smart-access-gateway-to-an-apsaradb-rds-for-mysql-instance).

DTS docs emphasize that **incremental migration runs continuously and does not end by itself**. Once RDS becomes the new writer, pause/terminate the task at the exact right moment with proper permissions; otherwise, a resumed source → target task can overwrite new target data. See [DTS migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios).

### 6.2. Preparing MySQL CDC

Typical requirements for MySQL migration:

- `binlog_format = ROW` and `binlog_row_image = FULL` for incremental migration per scenario.
- Maintain **binlog retention** long enough to cover full copy, network incidents, and retries; MySQL DTS guides commonly require **≥ 7 days** for self-managed sources, while RDS sources have specific minimums per link. Never treat 7 days as universal across every engine.
- Tables need a valid **PRIMARY KEY or UNIQUE constraint** to prevent duplicates and enable verification; tables without keys risk being skipped or incompletely verified.
- Size throughput by **binlog volume of the entire source instance**, not just selected tables, as DTS may need to pull logs from the whole database server.
- DDL can trigger DTS failures or inconsistencies during schema/full stages; audit foreign-key cascades, triggers, routines, and online schema changes.
- Destination needs **available storage > source used space** plus headroom for growth and index/temp tables; verify compatible editions/versions.

Example **read-only** queries on an authorized MySQL source:

```sql
SELECT @@version AS mysql_version;
SELECT @@global.log_bin AS binlog_enabled;
SELECT @@global.binlog_format AS binlog_format;
SELECT @@global.binlog_row_image AS binlog_row_image;

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'orders_db'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;

SELECT table_schema, table_name, constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'orders_db'
  AND constraint_type IN ('PRIMARY KEY','UNIQUE')
ORDER BY table_name, constraint_type;
```

The constraints query above **does not alone prove every table has an adequate key**; verify table by table. Access to server variables/`information_schema` depends on account privileges; log positions/GTIDs require commands matching the MySQL version and should be saved in migration evidence.

### 6.3. Non-Negotiable Limitations

- **Views/stored procedures:** DTS security-context conversion such as `DEFINER → INVOKER` may require re-granting privileges on routines.
- **MySQL users/grants:** **do not assume DTS migrates database accounts and user privileges**; manage target users/RAM/Secrets separately.
- **Floating-point, collation, timezone, charset:** test row-level/canonical data equality; use `utf8mb4` for 4-byte Unicode/emoji.
- **Foreign-key cascades/triggers:** certain changes do not appear in binlogs like direct DML and risk inconsistency when DTS checks constraints.
- **Unsupported DDL/online schema changes:** do not execute them during migration if scenario docs forbid them.
- **Large transactions/very high binlog volume:** can prevent incremental lag from catching up, especially across regions.
- **Conflicting destination rows:** choosing "ignore precheck" can make full sync skip target rows and incremental overwrite them, causing inconsistency.
- **Rollback after target writes:** one-way DTS **does not create a reverse sync path automatically**.

Always look up limits for the **exact source/destination pair, version/edition, and access method**. A parameter supported for MySQL may not apply to PostgreSQL or SQL Server.

## 7. Networking, Accounts, and Migration Path Security

### 7.1. Connecting On-Premises to VPC

A clean path:

```mermaid
flowchart LR
  DC["On-prem MySQL"] <-->|"VPN Gateway / Express Connect"| VPC["Alibaba Cloud VPC"]
  VPC --> DTS["DTS migration workers"]
  DTS --> RDS["ApsaraDB RDS private endpoint"]
  APP["ACK/ECS in VPC"] --> RDS
  SECRETS["RAM/KMS/Secrets Manager"] -.-> APP
```

Depending on the scenario, DTS accesses the source via **VPN Gateway, Express Connect, Smart Access Gateway, or another supported access method**. Pick the path meeting residency, latency, bandwidth, and product requirements; **never expose MySQL publicly to 0.0.0.0/0** just to test connectivity. If a public endpoint is required by a specific scenario guide, restrict IPs/ports and TLS with a time-bound exception.

### 7.2. Checking Network and Access

| Component | Must Verify | Failure Symptom |
| --- | --- | --- |
| On-prem network | Non-overlapping CIDRs, routes/VPN/Express Connect, egress firewalls | DTS `ConnectivityTestFailed` |
| Source MySQL | Host:port, bind address, SELECT/REPLICATION account, binlog | Access denied, precheck failed |
| Target RDS | Region/VPC/vSwitch, read/write endpoints, allowlists, TLS | Connection timed out/refused |
| ACK/ECS app | DNS/private endpoint access, Security Group, driver TLS | `Communications link failure` |
| DTS workers | IP allowlist, credential scope, task class/quota | Task paused/failed, incremental lag |
| Security | RAM roles, Secrets Manager, password rotation, ActionTrail | Access denied or leaked credentials |

**Never use DTS credentials as application credentials.** The DTS migration user holds read/replication rights on source and write rights on target; the application needs its own account with required CRUD rights and no schema-altering privileges outside migration jobs. Rotating passwords/changing IPs mid-DTS can break replication; coordinate schedules with the migration owner.

### 7.3. Preventing Exfiltration During Parallel Operation

While source and target coexist, sensitive data resides in **two locations**. Enforce:

- TLS for DB connections where supported by endpoints; encrypt RDS/backups using appropriate KMS keys.
- Least-privilege RAM, database roles, allowlists/VPCs, and secret-backend storage for credentials.
- Auditing who creates DTS tasks, alters mappings, reads data/verification outputs, takes RDS backups, and releases tasks.
- Controlled retention and timing to **retire the source** after the rollback horizon; never delete source too early.
- Never copy full PII datasets to staging tests without approval/masking.

## 8. Database Pipeline: Phases, Checkpoints, and Gates

### 8.1. Assign a Migration Run ID

Every run (rehearsal and production) needs a stable **`migration_run_id`** linking the app pipeline, DTS task, dashboards, and tickets.

```yaml
# Illustrative internal operations schema; NOT a DTS API.
migration_run_id: MIG-ORDER-2026-11-29
source: self-managed-mysql-orders
target: rds-mysql-orders-ap-southeast-1
source_schema_version: 2026.11.15
target_schema_expected: 2026.11.15
source_writer: order-platform-old
destination_writer: none_before_cutover
dts:
  task_id: <actual-dts-task-id>
  stages: [schema, full, incremental]
  require_precheck_pass: true
application:
  image_digest: <approved-acr-sha256>
  deployment_namespace: order-production
  target_db_profile: rds
  desired_git_revision: <git-sha>
decision:
  cutover_window_utc: <approved-window>
  max_cdc_lag_seconds: 10
  required_consecutive_checks: 3
  write_freeze_timeout_seconds: 300
  rollback_policy: <approved-plan>
```

Thresholds like **10 seconds**, check counts, and timeouts are **training values**, not DTS SLAs. For strict RPO, combine **replay positions/transaction consistency** with write-quiesce evidence; a lag metric alone is insufficient.

### 8.2. State Machine

```mermaid
stateDiagram-v2
  [*] --> ASSESS
  ASSESS --> PREPARED: inventory + compatibility approved
  PREPARED --> PRECHECK: network + accounts + backup ready
  PRECHECK --> SCHEMA_FULL: DTS precheck passed
  SCHEMA_FULL --> CATCHING_UP: full copied, incremental active
  CATCHING_UP --> READY: lag + validation within limits
  READY --> WRITES_FROZEN: release approval + source fenced
  WRITES_FROZEN --> FINAL_VALIDATED: CDC caught up + last checks
  FINAL_VALIDATED --> TARGET_WRITER: stop/release old-direction DTS + switch
  TARGET_WRITER --> HYPERCARE: smoke + reconciliation
  HYPERCARE --> CLOSED: SLO + data signed off
  PRECHECK --> BLOCKED: failure
  SCHEMA_FULL --> BLOCKED: failure
  CATCHING_UP --> BLOCKED: lag/error
  READY --> BLOCKED: no-go
  WRITES_FROZEN --> ABORT_PRE_SWITCH: timeout/failure
  FINAL_VALIDATED --> ABORT_PRE_SWITCH: validation failure
  ABORT_PRE_SWITCH --> CATCHING_UP: old writer restored safely
```

**Note:** state names are an **internal workflow**, not official DTS API status strings. Define the step to stop/release source→target DTS **before enabling the target writer**, since a DTS migration task can auto-resume after errors and overwrite new target data if left active. Never click "Finish"/"Release" carelessly while catch-up is still needed.

### 8.3. Data Pipeline Stage Gates

| Gate | Required Evidence | If Failed |
| --- | --- | --- |
| **D0 — Prepared** | Inventory, versions, source backup, RDS capacity, credentials, network | Do not create migration task |
| **D1 — DTS precheck** | Precheck complete; all warnings explained, zero dangerous ignores | Fix source/destination and rerun |
| **D2 — Schema** | Tables/indexes/views/routines per support, privileges, schema version | Block full/cutover |
| **D3 — Full data** | Full copy complete, zero fatal errors; IO/CPU stable | Throttle/adjust instance class |
| **D4 — CDC healthy** | Incremental running, lag stable, binlog retention intact | Keep source writer; do not cut over |
| **D5 — Verification** | DTS verification and app checks at checkpoint, exceptions documented | Investigate diffs |
| **D6 — Final catch-up** | Source writes fenced, in-flight drained, CDC at cutoff position | Stay frozen or abort |
| **D7 — Target owner** | Old task cannot overwrite target, app target profile activated | Enable target writes under control |

## 9. Coordinating Application CI/CD with the DTS Pipeline

### 9.1. Division of Labor Between CI and Migration Orchestration

**CI build/test:**

- Compile Java 21/Spring Boot, run unit & integration tests, database contract tests, SQL compatibility checks.
- Build container image, scan dependencies, push to ACR with an immutable digest.
- Validate HCL/ROS/Kubernetes manifests/feature flags and the data migration plan.
- Open a deployment PR; **never trigger DB cutover automatically** just because code merged.

**CD/ACK deploy:**

- Deploy the compatible app version to ACK with its **write gate closed** or routing limited to read-only.
- Test health, RDS connectivity, schema validation, and target queries using a test identity.
- Prevent migration runners and multiple Pods from running Flyway migrations concurrently.

**DTS pipeline:**

- Precheck, schema/full migration, incremental replication, monitoring, and verification.
- Provide task status, checkpoints/lag, warnings, and links to check results.

**Coordinator:**

- Only once both app and DB pass their gates, obtain approval and run freeze/drain/switch.
- Record **exact target DB endpoint, application release ID, and migration task IDs**.
- Maintain a no-go/abort action independent of deployment jobs.

### 9.2. Pipeline Pseudo-YAML with Explicit Gates

```yaml
# THIS IS PSEUDOCODE (not executable on GitHub/GitLab/Alibaba CI).
pipeline: order-platform-migration
stages:
  - code_tests_and_image_build
  - application_schema_contract_tests
  - provision_target_rds_and_network
  - dts_precheck_and_schema_full
  - dts_incremental_and_data_verification
  - deploy_target_application_read_only
  - approval_gate
  - freeze_old_writers
  - wait_for_cdc_cutoff_and_final_verification
  - stop_old_direction_replication
  - promote_target_database_writer
  - switch_routing_and_consumers
  - business_smoke_and_hypercare

gates:
  approval_gate:
    approvals_required: [app-owner, database-owner, sre, security]
  freeze_old_writers:
    required: [api_write_gate_closed, scheduled_jobs_stopped,
               queue_consumers_fenced, inflight_transactions_drained]
  wait_for_cdc_cutoff_and_final_verification:
    required: [incremental_healthy, caught_up_to_cutoff, checks_pass]
  promote_target_database_writer:
    required: [old_dts_write_path_disabled, target_app_config_verified]
on_failure:
  before_target_writes: abort_and_resume_source
  after_target_writes: incident_and_data_reconciliation
```

The `on_failure` block underscores that **pre-cutover and post-cutover rollback are different**. Never write `on_failure: terraform destroy` or unconditional `switch_back_source`.

### 9.3. Never Let Deployment Pipelines Decide Source of Truth

Environment config should be a **migration-controlled release input**:

- `DB_MODE=SOURCE_WRITER` before cutover.
- `DB_MODE=TARGET_READONLY_TEST` during canary/verification; test accounts never write business rows.
- `DB_MODE=TARGET_WRITER` only after source is fenced, old replication cannot interfere, and gates pass.
- `DB_MODE=READ_ONLY_DEGRADED` if lookups must remain up during an emergency.

These mode names are **design suggestions**, not built-in Spring Boot or Alibaba Cloud variables. Use a **feature/config service or deployment orchestration** ensuring all instances observe the same decision with TTLs, audits, lock/fencing tokens, and rollback procedures.

## 10. Spring Boot: Connecting to RDS and Preserving Schema Compatibility

### 10.1. Configure via Secrets, Never Hardcode Endpoints/Passwords

Example `application.yaml` for the **post-cutover** app; `${...}` placeholders resolve as Spring environment variables in actual deployment:

```yaml
spring:
  datasource:
    url: ${ORDERS_JDBC_URL}
    username: ${ORDERS_DB_USERNAME}
    password: ${ORDERS_DB_PASSWORD}
    hikari:
      maximum-pool-size: 20
      minimum-idle: 4
      connection-timeout: 3000
      validation-timeout: 2000
      idle-timeout: 600000
      max-lifetime: 1800000
  jpa:
    hibernate:
      ddl-auto: validate
    open-in-view: false
  flyway:
    enabled: false  # Migration phase: DDL owner is a separate DBA pipeline

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  health:
    probes:
      enabled: true
```

**Hikari values are examples** and must be tuned against RDS `max_connections` and total Pod count. `ddl-auto: validate` does not alter schemas yet fails app startup if incompatible—useful as a migration gate on tested canaries. Never expose Actuator to the Internet or put DB credentials in Git/ConfigMaps. On ACK, inject secrets via KMS Secrets Manager/External Secrets/RRSA integration per component support; on ECS, use approved RAM roles/STS.

### 10.2. Java Code: Controlled Write Gate

Example illustrating an application-layer gate:

```java
package example.migration;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public final class MigrationWriteGate {
    public enum Mode {
        SOURCE_WRITER,
        TARGET_READONLY_TEST,
        TARGET_WRITER,
        READ_ONLY_DEGRADED
    }

    // In production, fetch from distributed configuration /
    // migration coordinator with audit and refresh semantics.
    private volatile Mode mode = Mode.TARGET_READONLY_TEST;

    public void requireTargetWriteAllowed() {
        if (mode != Mode.TARGET_WRITER) {
            throw new ResponseStatusException(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Writes temporarily unavailable during migration"
            );
        }
    }

    public void updateFromApprovedCoordinator(Mode approvedMode) {
        this.mode = approvedMode;
    }
}
```

**This is not a complete fencing mechanism.** A `volatile` field inside each Pod does not guarantee global consistency. Production requires a coordinator/lease or tested distributed config source, plus **fencing at database privileges or network routing** so stale Pods cannot write to the wrong DB. Never expose `updateFromApprovedCoordinator` directly over HTTP.

**Safety must cover every write path**, not just `POST /orders`: scheduled jobs, async consumers, admin scripts, batch imports, migration tools, retry workers, cron, and other services sharing the source DB.

### 10.3. Connection Pooling When Switching Endpoints

Updating a ConfigMap does not automatically switch open JDBC connections:

1. Configure the RDS private endpoint in the right region/VPC, TLS/driver settings, and new account.
2. Restart/rolling-deploy Pods/workers per plan to build fresh pools; watch startup/readiness.
3. Close or retire old pools; let in-flight transactions commit or abort cleanly.
4. Lower DNS TTL before the maintenance window if using aliases, remembering **DNS TTL does not close already-open TCP sockets**.
5. Check query logs/session tags or database identity with read-only queries to prove the app hits the **right DB**, not just an arbitrary reachable host.

Example **read-only** identity check on an authenticated connection:

```sql
SELECT DATABASE() AS active_schema,
       @@hostname AS database_host,
       @@version AS database_version,
       @@session.transaction_isolation AS isolation_level;
```

`@@session.transaction_isolation` depends on MySQL version; some versions use another variable name. Verify endpoint/instance ID via console or verified metadata rather than relying on hostname alone to avoid environment mix-ups.

## 11. Data Verification Must Go Beyond Row Counts

### 11.1. Limitations of DTS Verification

Alibaba Cloud DTS offers **schema verification, full data verification, and incremental data verification** on supported links. Not every migration topology supports all modes:

- Tables without a PK/UNIQUE key may **not support incremental verification**; large keyless tables may be skipped.
- Incremental verification checks **changes flowing through the stream** and does not catch out-of-band manual edits at the target.
- Features like multi-table merging, classic networks, or completed tasks have restrictions.
- Verification consumes read capacity on both source and target; pick safe timing and throttling.
- Results may lag slightly behind checkpoints; watch job status and reported inconsistencies.

Thus **"DTS verification PASSED" does not replace** business schema/SQL checks, cross-system integrity, and smoke tests. See [DTS data verification limitations](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification).

### 11.2. Multi-Layer Data Verification

| Check Layer | Method | Limitations |
| --- | --- | --- |
| **Schema** | Tables/columns/indexes/FKs/constraints, charsets, routines, grants | Valid minor differences may exist per feature |
| **Volume** | Row counts, table bytes, min/max IDs, date windows | Equal counts do not prove identical rows |
| **Row-level** | Compare by PK and canonical row hashes in batches | Needs matching snapshot/checkpoint and aligned collation/encoding |
| **Referential** | FKs and orphan references | Can be affected by triggers/cascades |
| **Business** | Order counts, monetary totals, payment statuses, invoice matches | Needs domain owner |
| **Cross-system** | RDS row ↔ OSS object ↔ event ID/queue offset | No single DTS task covers all systems |
| **Read path** | Shadow A/B reads over identical data, diff responses | Must produce zero writes/side effects |
| **Post-switch** | New writes, retries, rollback/compensating actions | Must use test tenant or marker |

### 11.3. Basic Reconciliation SQL

Run on **both DBs** at matching points/checkpoints:

```sql
SELECT COUNT(*) AS row_count,
       MIN(order_id) AS min_id,
       MAX(order_id) AS max_id
FROM orders;

SELECT order_status,
       COUNT(*) AS rows_per_status,
       SUM(total_amount) AS amount_per_status
FROM orders
GROUP BY order_status
ORDER BY order_status;

SELECT DATE(created_at) AS day_utc,
       COUNT(*) AS orders_count,
       SUM(total_amount) AS total_amount
FROM orders
WHERE created_at >= '2026-11-01'
  AND created_at < '2026-12-01'
GROUP BY DATE(created_at)
ORDER BY day_utc;
```

**This is a preliminary check set**: queries can scan many rows and add load; currency/NULLs/rounding/timezones must be handled carefully. When source is still writing and target trails by CDC lag, counts can differ **legitimately**. Compare at a **defined cutoff/checkpoint**, not at arbitrary unsynchronized times.

### 11.4. Evidence-Backed Checksums

For large tables, fetch stable chunks by primary key or timestamp under consistent snapshot/transaction semantics and hash a **canonical serialization** outside the DB:

```text
For each stable PK range:
    source_rows = read_source_same_checkpoint(range)
    target_rows = read_target_after_cdc_caught_up(range)
    sort by primary_key
    normalize types, NULL, DECIMAL, timestamp, timezone, collation
    compare row-level canonical hash + record count
    if mismatch:
        record PK range and sample keys, do not leak PII

Verification manifest:
    migration_run_id
    source_checkpoint / cutoff
    target_applied_checkpoint
    schema_version
    table, PK range, count, hash algorithm
    mismatch_count and approved exceptions
```

Hashing **does not replace snapshot consistency**; reading source and target at different snapshots produces false diffs from new transactions. Avoid running `CHECKSUM TABLE` blindly on huge production tables, as it locks/strains resources without validating full business meaning.

## 12. Shadow Traffic, Dark Launches, and Dual-Write Risks

### 12.1. When Are Shadow Reads Useful?

Before cutover, the new app can receive **mirrored copies of read requests** or run verification queries against target RDS, comparing responses against the old app **without returning results to users**.

Conditions:

- Target completed full migration with low CDC lag.
- Requests are strictly read-only, free of side effects, `SELECT ... FOR UPDATE`, or unintended triggers.
- PII in shadow traffic is protected by TLS, masking, and proper retention.
- Diffs may ignore nondeterministic fields like request IDs/current timestamps, never business invariants.
- Queries are rate-limited to avoid slowing target RDS and DTS replication.

Shadow tests do not verify write paths, transaction semantics, or concurrency under live write load; test writes post-switch inside an **authorized canary cohort**.

### 12.2. Why Simple Dual-Write Should Be Avoided

Suppose `order-api` sends `INSERT` to source and then to target. Source commits while target times out; a retry creates duplicate, missing, or out-of-order data. Application-level dual-write requires distributed transactions/compensation/idempotency, conflict handling, and complex monitoring.

**Do not enable dual-write "just to be safe"** as a default alongside one-way DTS. DTS handles source → destination replication during preparation, and the app should keep **a single authoritative writer**.

If the business truly requires concurrent activity on both DBs:

- Choose **DTS data synchronization** or a supported bidirectional topology for your exact source/target pair and limits.
- Define conflict resolution, key allocation, replication loop prevention, DDL ownership, and transaction semantics.
- Test split-brain, latency, and failback separately.
- Never equate a DTS **migration** task with a **two-way sync** pipeline.

### 12.3. API Side Effects Outside the Database

An order may trigger a payment charge, OSS file, or event before/after DB commit. During cutover:

1. Pause/fence source **jobs and queue consumers** so they never run alongside the new version.
2. Attach **idempotency keys** to payments/invoices/shipments and log to a ledger; never retry external POSTs blindly when outcome is unknown.
3. Use a **transactional outbox** to bind DB commits to event publishing; verify outbox rows copied/caught up.
4. Check OSS object keys and versioning/checksums across bucket/region shifts, since DTS migrates only selected database objects.
5. After switching, reconcile DB ↔ OSS ↔ queues, clearing backlogs and DLQs.

**DTS does not migrate session state, caches, object files, queue offsets, or credentials.** These belong to application migration management.

## 13. Cutover: Single-Writer Process with Clear Checkpoints

### 13.1. Pre-Production Rehearsal Scenario

Suppose measurements show full migration takes ~10 hours and CDC catches up within 2 minutes after freezing writes. **Never schedule a 2-minute window**: RDS warm-up, DNS/client pools, drains, validation, and rollback also consume time. Cutover plans must budget time for every decision gate.

| Gate | Owner | Go When |
| --- | --- | --- |
| T-24h | DBA + SRE | Backup test passes; binlog retention, RDS capacity, DTS healthy |
| T-2h | App + QA | App image/digest pinned, schema contract, read-only smoke pass |
| T-30m | All owners | DTS lag stable, verification passes, incident rollback rehearsed |
| T0 | Incident commander | Maintenance/write-gate activated |
| T+? | DBA | Source writes fenced, in-flight drained, CDC caught up to cutoff |
| T+? | DBA + QA | Final verification and target read-only checks pass |
| T+? | SRE + DBA | Old-direction DTS cannot overwrite destination |
| T+? | Release | Destination becomes sole writer, routes switched |
| T+? | Business owner | Create/read/update and cross-system invariants pass |
| T+30m+ | SRE | Hypercare SLO stable, zero unexpected old writes |

### 13.2. Step-by-Step Runbook

1. **Confirm approvals:** incident/change ID, stop authority, timeline, RTO/RPO, rollback budget.
2. **Lock release:** freeze Git SHA, ACR digest, RDS instance ID, and DTS task ID; prevent CI from altering DB endpoints mid-cutover.
3. **Verify backups:** source backup restorable, RDS backup/PITR active, KMS credentials working.
4. **Freeze schema changes:** halt Flyway/Liquibase/DDL and uncontrolled batch changes.
5. **Close source write gate:** return maintenance/retryable errors for new writes while keeping reads if policy allows.
6. **Stop background side effects:** cron, scheduled jobs, ECS workers, queue consumers, batch imports, external integrations; record offsets.
7. **Drain in-flight work:** let active transactions commit/rollback within timeout; check DB sessions and queue publishers.
8. **Record cutoff:** capture UTC timestamp and binlog/GTID checkpoint if supported; confirm **source has zero active writers**.
9. **Wait for DTS catch-up:** incremental healthy and applied position reaches cutoff; inspect lag/throughput trends rather than a single "0 sec" glance.
10. **Final verification:** DTS checks + scoped row/business checks; verify schemas/permissions/OSS/queue references.
11. **Final Go/No-Go:** if deadline is missed, **do not** open target writes; reopen source writes after confirming source remains authoritative.
12. **Prevent old-direction DTS from touching target RDS:** terminate/release task per guide **after confirming catch-up**, or revoke DTS write rights per runbook so the task cannot auto-resume and overwrite.
13. **Activate target writer:** switch DB profile/secret/endpoint, redeploy/refresh pools under control, verify RDS is the target writer.
14. **Shift traffic:** update ALB/DNS/gateway per change plan; prefer controlled canary cohorts without letting old and new both write.
15. **Enable new consumers/workers:** in dependency order, after fencing old consumers and validating idempotency.
16. **Smoke test:** create a marked test order, read it back on RDS, check invoice/OSS and event ID; never touch real payments.
17. **Hypercare:** monitor data errors/5xx/p95, RDS load, connection counts, queue lag, unexpected old DB writes, and costs.
18. **Sign-off:** record decision, actual timeline, RPO/RTO, diff exceptions, evidence links, and approvers.
19. **Keep source read-only:** for the approved rollback horizon; never destroy data or let legacy jobs write again.
20. **Planned decommission:** only after valid backups, DR, and audit retention; do not leave DTS/VMs/bandwidth billing forever.

**Never enable the target writer while the source→target DTS task can still auto-resume and overwrite**, unless an approved safeguard prevents write conflicts. This is a critical point in [current MySQL DTS guidance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/migrate-data-from-a-self-managed-mysql-database-to-an-apsaradb-rds-for-mysql-instance).

### 13.3. Measuring RTO/RPO and Write-Freeze Window

```text
T0   Source write gate CLOSED
T1   Last source transaction committed
T2   DTS destination caught up to cutoff
T3   Old-direction DTS cannot write destination
T4   Target write gate OPEN; first new transaction committed
T5   All API/queue/business smoke checks PASS

Write unavailability = T4 - T0
Business recovery time = T5 - incident/start-of-maintenance reference
Observed data loss = source committed events absent from target at cutoff

Near-zero data loss can still incur write interruption;
an instantaneous "lag = 0" does not prove RPO = 0.
```

If SLO allows 5 minutes of write outage and the freeze hits 8 minutes without passing verification, trigger agreed stop conditions. Never push forward merely because "we already waited 8 minutes."

## 14. Rollback Before and After the Target Database Accepts Writes

### 14.1. Distinguishing Three Stages

| Timing | Source of Truth | Rollback Method | Forbidden Action |
| --- | --- | --- | --- |
| **Before freeze** | Source MySQL | Cancel target app release; keep or stop DTS per procedure | Do not corrupt source during testing |
| **After freeze, before target writes** | Source MySQL (writes paused) | Abort cutover, re-enable source writers/consumers if safe | Do not open writes on both DBs |
| **After target received new transactions** | Target RDS | Requires planned **reverse migration/reconciliation** or fix-forward | **Never repoint app straight to old source** lacking new orders |

Common mistake: the new ACK deployment boots fine yet hits a logic bug 15 minutes later; the team flips the JDBC URL back to source MySQL to "roll back." If RDS already accepted orders, **the old source lacks those orders**. That creates split histories and payment violations.

### 14.2. When Is Failback Possible?

Only after you have:

1. Identified **which data was written to RDS post-switch**, keeping RDS authoritative until synced.
2. Established **supported reverse migration/synchronization** for exact source/target versions/topologies or integrity-checked export/import.
3. Stopped writes and side effects under control, verifying GTIDs/checkpoints and all business rows.
4. Proven the old source received **every target-committed transaction** without conflicts.
5. Re-verified routing/app schema compatibility and idempotency/queue offsets, then cut back like a fresh migration.

DTS offers **data synchronization** and some topologies support **two-way synchronization**, yet an initial migration task **cannot automatically reverse by default**. A **fix-forward** patching the app while keeping RDS as writer is often lower risk when the defect is strictly in the app release.

### 14.3. Emergency Mode During Target DB Incidents

Switch the app to **`READ_ONLY_DEGRADED`** to preserve lookups and avoid corrupt transactions while DBAs recover RDS. If the event is an intra-service RDS HA failover, rely on supported HA/RDS endpoints rather than reverting to a stale old source.

## 15. Monitoring CDC and System Health Across Both Environments

### 15.1. Metrics to Track

| Layer | Key Metrics | Alert / Action |
| --- | --- | --- |
| DTS | Task state, schema/full progress, incremental latency, throughput, errors, retries/backlog | Rising lag → do not cut over; inspect binlog/target IO |
| Source MySQL | Binlog retention, disk, CPU, IO, replication privileges, locks, long transactions | Risk of log purge / full migration hurting live app |
| Target RDS | CPU, memory, IOPS, storage, connection counts, slow queries, lock waits | Do not send app writes if near saturation |
| Application | HTTP 5xx, p95/p99, readiness, restarts, JDBC pool active/pending | Canary/read smoke/routing errors |
| Network | VPN/Express Connect RTT, packet loss, throughput, NAT/SG drops | DTS/source reachability and cross-region latency |
| Cross-system | OSS object mismatches, outbox backlog, duplicate events, DLQ, payment ledger | Never accept on DB row counts alone |
| Security | Failed DB logins, IAM/RAM denials, KMS access, audits | Never open broad public rights as a temporary fix |
| Cost | DTS instance/runtime, duplicate RDS/ECS/ACK, VPN/egress, logs | Clean up promptly after hypercare |

**DTS latency** must be tracked over a **window for stability**. A reading of 0 can appear during idle writes or measurement delay; verify replay positions, task state, and a known test transaction to confirm the pipeline is alive.

### 15.2. Sample No-Go Conditions

- DTS task **FAILED/PAUSED**, replication status uncertain.
- Binlog nearing purge before catch-up; insufficient retention or source outbound bandwidth.
- CDC lag breaches target across consecutive windows or cutoff position unknown.
- Full/verification shows mismatches **unaccepted by data owner**.
- App version failed compatibility tests; target JDBC/TLS/privileges unmet.
- HikariCP/RDS CPU/IOPS above thresholds or target storage too tight.
- Unable to fence all source writers (APIs, cron, ECS workers, queue consumers).
- DTS could auto-resume and overwrite RDS once target starts writing.
- Missing backup/rollback owner or lost telemetry during cutover.
- Business read/write reconciliation fails on critical entities.

Thresholds must reflect real measured load. **Automated no-go checks** can halt the pipeline, while a production **go** decision still requires an accountable human approver in the change process.

### 15.3. Illustrative Timeline Dashboard Payload

```json
{
  "migration_run_id": "MIG-ORDER-2026-11-29",
  "recorded_at_utc": "2026-11-29T10:52:00Z",
  "phase": "CATCHING_UP",
  "dts_task_state": "RUNNING",
  "full_copy_complete": true,
  "cdc_lag_seconds": 4,
  "source_writes_enabled": true,
  "target_writes_enabled": false,
  "schema_check": "PASS",
  "business_checksum": "PENDING_FINAL_CUTOFF",
  "app_git_sha": "example-sha",
  "target_rds_connections": 8,
  "decision": "HOLD"
}
```

Status strings in this JSON are an **internal reporting schema**, not live DTS API responses. Log `migration_run_id` and authorized reference IDs in SLS/ARMS; never log passwords, PII, or order payload contents.

## 16. Preventing Schema and Transaction Issues During Parallel Runs

### 16.1. Timing DDL Changes

Suggested schedule:

| Phase | Application Changes | Database Changes |
| --- | --- | --- |
| T-2 weeks | Old app + expanded-compatible code | Expand schema, backfill/validate, freeze schema design |
| T-1 week | Deploy new app on staging/read-only | DTS schema/full/incremental rehearsal |
| T-48h | Freeze release candidate | No source DDL that breaks tasks; verify binlogs |
| T-0 cutover | Write gate, routing and profile switch | Data catch-up/verification only; zero DDL |
| T+hypercare | Observe new app, compatible bugfixes | Data reconciliations and backups |
| T+rollback horizon | Remove old code/feature flags once approved | Contract DDL on RDS via separate change |

**Never combine a large data migration with deep engine/major-version/schema overhauls** without rehearsal time. Reducing variables eases debugging. Run upgrades after source→RDS cutover stabilizes.

### 16.2. SQL Behaviors to Test in the App

- MySQL **SQL mode**, collations, timezone, transaction isolation, and JDBC driver behavior.
- `DECIMAL`/`FLOAT` precision; timestamps/timezones; Unicode sorting/comparisons.
- **`AUTO_INCREMENT`** seeds, sequence/key allocation, generated IDs.
- Default values/`NOT NULL`, triggers, stored procedures, and `INVOKER` security.
- Hibernate mappings/JPA dialect, native SQL, batch inserts, lock behavior.
- `utf8mb4` charset for 4-byte Unicode characters.
- Read/write timeouts and DNS/certificates; **RDS account grants**.
- Long transactions; streaming cursors/pagination and query performance.

Run **integration tests against staging RDS** or an identical engine clone—not just H2 in-memory tests whose behavior diverges.

### 16.3. Plan for Resolving Data Mismatches

When verification reports a mismatch:

1. Identify table/PK range and mismatch type: missing row, extra row, field mismatch, schema mismatch.
2. Check **whether both sides used the same checkpoint** and whether source still received writes.
3. Read DTS warnings/conflicting tables, key constraints, DDL history, and binlog retention.
4. Distinguish data migration bugs from apps accidentally writing to the target.
5. Perform **supported resyncs** or audited batch reconciliation; avoid ad-hoc manual updates.
6. Re-run verification, log evidence, and await owner approval.

Never drop target tables or restart full migration arbitrarily if target RDS may already hold new writes.

## 17. Cost, Capacity, and Running Two Systems in Parallel

### 17.1. Temporary Overlap Costs

For days or weeks, you may pay simultaneously for:

- On-prem/old-cloud/ECS source MySQL.
- Target RDS MySQL, storage, backups, replicas/HA.
- DTS tasks, especially **incremental data migration**/verification depending on billing mode.
- VPN Gateway/Express Connect/Smart Access Gateway and Internet/network egress.
- ACK cluster/nodes, ECS workers, ALB/NAT/EIP, ACR storage.
- OSS copy/replication, SLS/ARMS metrics, and log retention.
- Staging/rehearsal instances, load tests, and engineering/on-call labor.

Per MySQL DTS docs, some scenarios bill primarily for **incremental migration and data verification** while schema/full stages may have no separate task fee under specific terms; **do not assume this pricing applies to every DTS link/edition/region**. Always verify billing against actual contracts.

### 17.2. Forecasting Full Copy Time and Backlog

```text
effective_copy_MiB_per_sec =
  min(source_read_rate, network_throughput,
      target_write_rate, DTS_task_capacity)

estimated_full_copy_hours ≈
  source_data_MiB / effective_copy_MiB_per_sec / 3600

incremental_backlog_growth_per_hour ≈
  source_change_bytes_per_hour
  - target_apply_bytes_per_hour
# If growth > 0 over long periods: CDC cannot keep up.

cutover_time_budget =
  write_freeze_and_drain
  + cdc_catchup
  + final_verification
  + switch_and_pool_refresh
  + business_smoke_checks
  + contingency
```

For example, 500 GiB at an **assumed effective 40 MiB/s** takes ~`500×1024/(40×3600) ≈ 3.56` theoretical hours, **excluding schemas, locks, index/write amplification, retries, and variance**. Use rehearsal measurements as inputs. If source binlogs grow at 20 GB/hour while DTS applies only 15 GB/hour, the backlog keeps growing even after full copy finishes.

### 17.3. Migration TCO

```text
migration_TCO =
    overlapping_source_and_target_runtime
  + DTS_task_and_data_verification
  + network_connectivity_and_transfer
  + backup_DR_and_rehearsal_storage
  + release_and_database_engineering_time
  + cutover_window_business_impact
  + rollback_contingency
  + eventual_source_decommission
```

Set **budget alerts and cleanup deadlines**, yet **never delete source backups/DTS logs before the rollback/audit window closes**. Cost optimization comes after data preservation.

## 18. Common Failure Runbooks

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| DTS precheck fails binlog format | `STATEMENT`/`MIXED`, row image not FULL | Update per DBA approval, re-run precheck |
| DTS source connection timeout | Wrong VPN/Express Connect/DTS IP allowlist | Verify routes, firewalls, TLS, account/region |
| Slow DTS full copy | Source IO/CPU, bandwidth, target locks/IOPS | Measure load, reduce contention, pick off-peak hours |
| DTS incremental lag rises | Write burst, saturated target, long transactions/log volume | Scale appropriately, clear bottleneck, do not cut over |
| DTS reports target conflict | Table/row already exists, precheck ignored | Check ownership, never clobber target data |
| Unicode/decimal diff | Charset, collation, precision, timezone | Test canonical values, fix conversion plan |
| App canary fails startup | Hibernate validate schema mismatch, wrong secret/driver | Keep writer closed, fix schema compat/creds |
| App connects to wrong source | Stale pool connections, DNS TTL, unrefreshed env | Drain, restart/refresh, audit DB identity |
| Old workers still write at cutover | Scheduler/queue consumer unfenced | Stop writers, investigate diverged rows/events |
| Verification skips tables | Missing PK/UNIQUE or unsupported DTS link | Add business checks, log coverage gap |
| Lag shows 0 yet transaction missing | No cutoff/GTID proof, task paused/stale | Re-freeze, verify checkpoints & data |
| Data overwritten by DTS post-switch | Old-direction task resumed | Halt DTS path, lock target, assess restore/reconcile |
| Clients still hit source | DNS/TCP pools/old pods/legacy scripts | Inspect traffic, sessions, old source writes |
| API creates duplicate orders | Timeout/retry, dual writers, or queue replay | Idempotency, dedup, source-of-truth reconciliation |
| Missing OSS invoices | Object migration out of sync with DB references | Reconcile version IDs, re-copy with checksums |
| RDS QPS spikes after switch | Different query plans/indexes/connection pooling | `EXPLAIN`, slow queries, scale/optimize |
| Want quick rollback 1h after switch | Target already accepted new writes | Use supported reverse sync or fix-forward |
| Migration costs fail to drop | DTS/old ECS/RDS/network not decommissioned | Review owners, rollback window, approved cleanup |

### 18.1. Runbook When CDC Lag Fails to Drop Before Cutover

1. Check DTS task state, errors, source log position, and target apply latency.
2. Check source binlog retention/size/transaction bursts, target CPU/IOPS/locks, network, and DTS task spec.
3. Confirm whether source still receives writes or is frozen, and which worker emits writes.
4. If an undeclared writer exists, **never enable the target writer**; locate and fence it.
5. Check ongoing DDL/trigger/foreign-key operations.
6. If deadline expires, declare **no-go**, return source to official serving per runbook, and reschedule.
7. Save evidence; never run ad-hoc manual SQL copies without checkpoints to "patch over" gaps.

### 18.2. Runbook When the New App Errors After Accepting Writes

1. Halt further promotion/releases; recognize RDS is now the authoritative writer.
2. Switch to degraded mode or stop offending endpoints/workers to limit bad side effects.
3. Inspect app release, RDS queries/schema/privileges, network, queues, OSS.
4. For an app bug, **fix-forward or roll back the app version** schema-compatibly, **keeping RDS as writer**.
5. If forced back to source, run an approved **reverse data reconciliation/migration**, backing up target first.
6. Never reopen old source writes before transferring all committed data; record outcomes and verify zero dual writers.

## 19. Staging Rehearsal Procedure Before Production

### 19.1. Lab Topology

Prepare:

- **Staging** source MySQL on a dedicated VM/ECS with dummy data, primary keys, and binlogs.
- Staging target RDS MySQL with matching engine/version and sufficient storage/quotas.
- VPC/VPN connectivity matching lab topology, allowlists/TLS configured.
- DTS schema/full/incremental task for `orders_db` or a subset.
- Spring Boot `order-api` image on staging ACK or ECS, with source/target profiles and test write gate.
- Test OSS bucket, queue/event stub, and test client; ARMS/SLS/CloudMonitor monitoring if permitted.
- Git repo holding release configs, migration run ID, SQL checks, and reviewed runbooks.

**Never run labs on sources with real data** or run `DELETE/DROP` against production to simulate scenarios.

### 19.2. Rehearsal Steps

1. Seed 1,000–10,000 dummy rows at source; record business IDs and schema version.
2. Enable proper binlog settings on staging MySQL, grant source/target permissions, and test connectivity.
3. Create DTS task: schema + full + incremental; run precheck without ignoring critical errors.
4. While full copy runs, insert/update additional source rows; prove incremental catch-up after full load.
5. Deploy the app on staging ACK/ECS in **target read-only mode**; verify schema/query results.
6. Compare row counts/aggregates and sampled rows at a checkpoint; record lag trend.
7. Run a marked shadow read transaction, proving zero side effects.
8. Freeze source writes (API/cron/consumers) and drain transactions; save cutoff.
9. Wait for DTS to apply through cutoff; run final verification and inspect linked data.
10. **Prevent the old DTS task from writing to target** per approved runbook.
11. Switch staging app to RDS writer; execute a test order with an idempotency key.
12. Confirm the row lands in RDS while **source receives zero new writes**.
13. Practice an *app-version-only* rollback to prove bug recovery without reverting the DB to source.
14. Record timestamps, measured RTO/RPO, verification coverage, costs, and cleanup.
15. Reset the lab/release test resources after evidence retention.

**Run only in authorized environments**, and never "test failback" by turning both writers on. For failback drills, build a dedicated reverse sync/reconciliation test on dummy data and verify conflicts.

### 19.3. Sample Result Table

| Milestone | Example Value | Evidence |
| --- | --- | --- |
| Precheck pass | 09:10 UTC | DTS precheck report |
| Full migration completed | 10:55 UTC | DTS task detail |
| CDC stable under writes | 10:57 UTC, p95 lag 4s | Lag time series |
| Source write freeze | 11:00 UTC | Feature flag + DB audit |
| Last source commit | 11:00:07 UTC | Transaction/audit marker |
| Target caught up | 11:01:10 UTC | Cutoff position + verification |
| Old DTS no longer writes target | 11:02 UTC | Task stopped/released & access check |
| Target first write | 11:04 UTC | App trace + row identity |
| Business smoke pass | 11:07 UTC | QA/finance checks |
| Hypercare started | 11:07 UTC | SLO/dashboard |

All timings are **simulated**. Here the write freeze from 11:00 to 11:04 is ~**4 minutes**, not "zero downtime." Because order checks finished at 11:07, **business validation** lasted longer than the write freeze; reports should state both.

## 20. Acceptance Criteria and Operational Checklists

### 20.1. Pre-Cutover Checklist

- [ ] Source/target accounts, regions, versions, VPC/network, IAM/DB users, and credentials verified.
- [ ] Source backups restorable; RDS backup/PITR and KMS access operational.
- [ ] PK/UNIQUE coverage, `ROW`/`FULL` binlogs, and retention match scenario.
- [ ] Expand–migrate–contract schema plan set; Flyway/Liquibase/DDL ownership clear.
- [ ] DTS precheck/schema/full/incremental/verification results reviewed.
- [ ] App release image digest pinned; integration tests against target RDS pass.
- [ ] Read-only shadow tests, target load/performance, and Unicode/timezone checks pass.
- [ ] Complete source writer inventory (API, cron, workers, consumers, scripts).
- [ ] Stop conditions/cutover window/on-call/rollback plan approved.
- [ ] Old-direction DTS task termination step and privileges defined.
- [ ] Dashboards ready for DTS lag, RDS health, app SLOs, and business reconciliation.

### 20.2. During and Post-Cutover Checklist

- [ ] Source write gate closed, transactions drained, background workers/consumers fenced.
- [ ] Cutoff position/time saved; zero unexpected source writes.
- [ ] DTS caught up to cutoff and final data verification passed.
- [ ] Old-direction DTS unable to overwrite target once target begins writing.
- [ ] Live app/worker connections point to RDS; no old pools hitting source.
- [ ] Only target RDS accepts writes for the dataset.
- [ ] CRUD/OSS/queue/idempotency smoke tests pass; business owner signs off.
- [ ] 5xx/p95/RDS CPU/IOPS/connection pools within thresholds; alerts route properly.
- [ ] If rolling back app version, schema stays backward compatible and DB writer stays fixed.
- [ ] Source backup/read-only retained through rollback horizon; no premature decommission.
- [ ] DTS/duplicate infra/costs cleaned up per approval after hypercare.
- [ ] Runbook, timeline, actual RTO/RPO, mismatches, and postmortem actions archived.

### 20.3. What Counts as Complete?

**Technically complete** when all app and worker write paths operate against the **right RDS destination**; source accepts zero business writes; source→target DTS cannot cause conflicts; schema/data/business checks pass; and the system meets SLOs across hypercare.

**Operationally complete** when valid backups and a realistic failback plan exist for the new phase, on-call handles RDS/ACK/VPC issues, audits pass, dual-environment costs are controlled, and source retires per retention policy instead of immediate deletion.

**Not complete** with only `kubectl rollout status=success` or DTS `FULL_COMPLETED` if authoritative writer, final CDC checkpoint, and business invariants remain unproven.

## 21. Review Questions

1. Why is DTS full migration completed insufficient to switch a write-active app to RDS?
2. How do **schema + full** and **schema + full + incremental** differ regarding downtime and new data?
3. Why are `binlog_format=ROW` and `binlog_row_image=FULL` needed for MySQL DTS incremental migration per scenario?
4. If a large table lacks a PK, what migration and data verification risks arise?
5. Why can deploying Spring Boot before schema migration finishes cause startup failure?
6. How does expand–migrate–contract support application rollback?
7. How can two ACK Pods with different old/new pools cause split-brain?
8. Why is a single reading of "CDC lag = 0" not proof that all source commits reached the target?
9. When must source→target DTS be stopped relative to enabling the RDS target writer?
10. Why not simply enable application dual-write instead of CDC?
11. RDS rows match, yet an OSS invoice object is missing: is migration complete?
12. Once the target has accepted writes, why is pointing the endpoint back to source not a safe rollback?
13. What signals force declaring no-go even near the end of a change window?
14. How do DTS migration and DTS data synchronization differ in goal and sync management?
15. How do you compute **observed write unavailability** and **business RTO** separately?
16. What TCO items arise from maintaining source and target simultaneously?

## 22. Official References

- [Alibaba Cloud DTS — Migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios): schema/full/incremental, database types, and connectivity limits.
- [Alibaba Cloud RDS — Migrate self-managed MySQL to RDS MySQL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/migrate-data-from-a-self-managed-mysql-database-to-an-apsaradb-rds-for-mysql-instance): approaches, binlogs, DTS prechecks, verification, and cutover.
- [Alibaba Cloud DTS — MySQL through Express Connect/VPN/SAG](https://www.alibabacloud.com/help/en/dts/user-guide/migrate-data-from-a-self-managed-mysql-database-connected-over-express-connect-vpn-gateway-or-smart-access-gateway-to-an-apsaradb-rds-for-mysql-instance): private connectivity and selecting migration stages.
- [Alibaba Cloud DTS — MySQL migration precautions](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mysql-database): binlog retention, PKs, DDL, supported operations.
- [Alibaba Cloud DTS — Configure data migration task (new console)](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console): connectivity, selection, prechecks, instance classes.
- [Alibaba Cloud DTS — Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification): schema/full/incremental verification, limitations, and performance considerations.
- [Alibaba Cloud DTS — View data verification details](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details): results and inconsistency states by checkpoint.
- [Alibaba Cloud DMS — Migration solutions](https://www.alibabacloud.com/help/en/dms/overview-of-data-migration-solutions): selecting data migration strategies.
- [Alibaba Cloud DTS — Data migration issues FAQ](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues): conflict handling, existing target rows, migration failures.
- [Alibaba Cloud DTS — Migration billing overview](https://www.alibabacloud.com/help/en/dts/product-overview/billing-overview): checking fees by scenario/region.
- [ApsaraDB RDS for MySQL — Connection and security](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/user-guide/connect-to-an-apsaradb-rds-for-mysql-instance): VPC endpoints, allowlists, SSL, and database accounts.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): environment variables, profiles, and config security.
- [Flyway — Migrations](https://documentation.red-gate.com/fd/migrations-184127470.html): schema versioning and controlling when migrations apply.
- [Alibaba Cloud — CloudMonitor](https://www.alibabacloud.com/help/en/cms/product-overview/what-is-cloudmonitor): metrics/alerts for ECS, RDS, network, and cloud components.

*Lesson authored for module `CLOUD_PROVIDERS_ALIBABA`, referencing documentation through **2026-11-29**. Before production execution, verify exact engine/version, DTS link/edition, region/account/network access method, actual pricing, CDC/DDL limitations, permissions, and rollback procedures. This represents knowledge content authoring; academic Content QA and independent deployment testing are separate steps.*
