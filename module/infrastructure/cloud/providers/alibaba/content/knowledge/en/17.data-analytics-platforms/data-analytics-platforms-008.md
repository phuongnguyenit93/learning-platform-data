# DataWorks and Data Workflow Orchestration

## 1. The Problem: Data Exists, Yet This Morning's Report Is Still Wrong

An e-commerce platform on **Alibaba Cloud** stores transactions in **ApsaraDB RDS MySQL**, retains raw files/logs in **Object Storage Service (OSS)**, runs applications on **ECS/ACK**, and processes events via **Function Compute/EventBridge**. Analytics needs **yesterday's** revenue report ready before 08:00 every morning. Data must be synchronized, cleansed, aggregated, quality-checked, and served to dashboards from **MaxCompute/Hologres**.

If you merely wire up a handful of independent cron jobs, the following failures happen easily:

- The aggregation step kicks off at 02:10 while **RDS → ODS** is still running until 02:25; dashboards show incomplete figures.
- `dws_daily_sales` overwrites **today's** partition instead of **yesterday's business date**.
- A failed job is retried, yet data gets **appended a second time**.
- A sync task fails to reach private RDS because its **resource group is not bound to the VPC/vSwitch** or lacks a whitelist entry.
- Hundreds of tasks start simultaneously at 00:00, saturating the **resource group** and delaying the entire **critical path**.
- Missing **owners, SLAs, data quality rules, or alerts** leave end users discovering bad numbers before operations does.

**DataWorks** lets you develop and orchestrate pipelines as **DAGs (Directed Acyclic Graphs)**, managing schedules, dependencies, time parameters, data integration, data quality, deployments, and operations on one managed platform. It **does not replace** compute or storage engines: MaxCompute, RDS, Hologres, EMR, and other systems still execute queries and store data according to configured integrations and permissions.

In the **CLOUD_PROVIDERS_ALIBABA** module, this lesson belongs to the **Data and Analytics Platforms** chapter, tying together accounts/RAM, VPC/ECS, OSS/databases, containers/serverless, event integration, monitoring, security, and cost control.

### Learning Objectives

1. Explain DataWorks, Data Studio, Data Integration, **workflows**, **nodes/tasks**, **periodic instances**, and Operation Center.
2. Build a DAG for an RDS → ODS → DWD → DWS → ADS pipeline gated by Data Quality before publishing reports.
3. Distinguish **scheduled workflows**, standalone scheduled nodes, and manual workflows; apply **Zero-Load Nodes** appropriately.
4. Configure **schedules**, **same-cycle/previous-cycle dependencies**, cross-cycle dependencies, and execution resources.
5. Use **`$bizdate`/`${yyyymmdd}`** and **`$cyctime`/`$[yyyymmddhh24miss]`** accurately for business dates.
6. Organize dev/prod workspaces, data sources, RAM roles, and **serverless resource groups** with VPC connectivity.
7. Write sample **MaxCompute SQL** partitioned by business date supporting idempotency and backfills.
8. Execute **submit/commit → deploy → monitor**, controlling permissions and rollbacks.
9. Handle failed/stuck instances, data backfills, upstream delays, resource saturation, quality failures, and SLA alerts.
10. Design safe testing, CI/change management, FinOps, and operational runbooks.

**Scope:** Examples use **new DataWorks (new Data Studio)**, MaxCompute SQL, RDS/OSS, and Hologres as a representative data stack. Workspace, node, project, and table names, timestamps, and thresholds are **hypothetical**. Menu labels and features vary between **new** and **legacy Data Studio**, Regions, DataWorks editions, and engines/versions. Never use production credentials or run backfills on live data during exercises.

## 2. Where Does DataWorks Fit in the Alibaba Cloud Data Ecosystem?

| Component | Primary Role | What DataWorks Does |
|---|---|---|
| **ApsaraDB RDS** | Application transaction data | Connects to sync operational tables |
| **OSS** | Raw files/objects and long-term storage | Reads/writes inputs/outputs via supported connectors |
| **MaxCompute** | Large-scale data warehouse / SQL compute | Authors SQL nodes, attaches schedules, tracks instances |
| **Hologres** | Interactive analytics / OLAP serving | Connects/creates supported nodes, prepares dashboard tables |
| **E-MapReduce (EMR)** | Spark/Hive and big-data engines | Orchestrates integrated jobs |
| **Data Integration** | Batch or real-time sync between sources and sinks | Configures sources, targets, mappings, networking, and sync jobs |
| **Data Studio** | Authors nodes/SQL/scripts and workflows | Draws DAGs, dependencies, parameters, debugs, commits |
| **Operation Center** | Manages task instances, logs, retries/backfills | Diagnoses delays and operates deployed pipelines |
| **Data Quality** | Rules checking completeness/accuracy | Validates data and alerts/blocks downstream per policy |
| **Serverless resource group** | DataWorks-managed compute for sync/scheduling/services | Runs tasks/orchestration; carries CUs/billing and private networking |
| **RAM/VPC/CloudMonitor/SLS** | Security, networking, observability | Grants access, reaches sources, observes operations |

**Key point:** DataWorks is the **lifecycle and orchestration layer**, whereas MaxCompute `SELECT ...` statements consume **MaxCompute** compute and billing. Never assume purchasing DataWorks makes MaxCompute, RDS, Hologres, or network traffic free.

## 3. Concepts: DAGs, Tasks, and Instances

~~~mermaid
flowchart LR
    SRC1["RDS orders"] --> SYNC["A: Sync orders → ODS"]
    SRC2["OSS events"] --> RAW["B: Validate input files"]
    SYNC --> DWD["C: DWD standardize orders"]
    RAW --> DWD
    DWD --> DWS["D: DWS daily revenue"]
    DWS --> QC["E: Data Quality validation"]
    QC --> ADS["F: Publish ADS/Hologres"]
    ADS --> BI["Dashboard ready before 08:00"]
~~~

This is a **logical DAG**, not a claim that RDS/OSS are scheduling nodes themselves. Arrows `A → C` and `B → C` represent **task dependencies**; `D → E → F` ensures data passes quality criteria before publication.

| Term | Definition | Example |
|---|---|---|
| **Workflow** | Group of nodes and edges modeling a business pipeline | `daily_order_sales` |
| **Node/Task** | Unit of code, sync, check, or control | `ods_orders_sync`, `dws_sales_sql` |
| **Directed edge** | Downstream runs only once prerequisite satisfies rules | `ods_orders_sync → dwd_clean` |
| **DAG** | Directed graph with **no cycles** | Forbids `A → B → C → A` |
| **Task definition** | Code/config, schedule, and dependencies | Node scheduled daily at 02:00 |
| **Periodic/recurring instance** | Specific scheduled run for a cycle and business date | Instance processing `20261128` |
| **Manual instance** | On-demand manual run | Smoke test for one date |
| **Backfill instance** | Historical catch-up run | Rerun partition `20261120` |
| **Scheduling time** | *Target* trigger time (not actual start time) | 02:00:00 on Nov 29 |
| **Business date** | Data date being processed, usually **T-1** | Nov 28 when running Nov 29 |
| **Resource group** | Configured DataWorks execution compute | Serverless CU group bound to VPC |
| **Operation Center** | Inspects instances, statuses/logs, and runs authorized interventions | Diagnoses failed/pending causes |

**A node existing in Data Studio does not mean it runs in production.** Only after **submit/commit and deploy** with scheduling enabled does the production scheduler execute per config.

## 4. Scheduled Workflows, Standalone Nodes, and Manual Workflows

| Organization Pattern | When to Use | Key Conditions |
|---|---|---|
| **Scheduled workflow** | Recurring daily/hourly multi-node pipelines sharing a goal | Schedule and dependencies set on workflow/nodes and deployed |
| **Standalone scheduled node** | Independent recurring SQL/job | Configures its own scheduling time and upstream dependencies |
| **Manual workflow/task** | Ad-hoc analysis, testing, authorized migrations/backfills | Never runs automatically just because it exists |
| **Zero-Load Node** | Start marker or fan-in control point containing no code | Returns success at schedule time; **produces no data** |
| **SUB_PROCESS** | Reusable standardized sub-workflow | Sub-workflow must have **no external dependencies** and runs passively when called |

**Scheduled workflow orchestration** docs updated September 21, 2026 describe the workflow canvas in **new Data Studio**. If your Console still opens legacy **Data Development**, new Data Studio button instructions will not match verbatim. Never mix UI workflows from both generations in one automation script.

### 4.1. A Workflow Is a Logical Grouping, Not a Database Transaction

If Node C writes 10 million rows and Node D fails, DataWorks **does not roll back** Node C like a multi-engine distributed transaction. Make every node idempotent with checkpoints and data quality gates instead of relying on the DAG for cross-engine ACID.

### 4.2. Using Zero-Load Nodes Properly

~~~mermaid
flowchart TB
    ROOT["Workspace root / zero load"] --> START["start_daily: Zero-Load Node"]
    START --> A["sync_orders"]
    START --> B["check_oss_ready"]
    A --> C["transform_dwd"]
    B --> C
    C --> OUT["aggregate_sales"]
~~~

Per DataWorks documentation, a **Zero-Load Node** consumes no compute resources; it serves to **anchor dependencies and schedules**, not to verify whether OSS or RDS actually received files. If an external system uploads files to OSS outside DataWorks, the scheduler **does not know when files are truly ready** from a Zero-Load Node alone; add explicit existence/completeness checks.

### 4.3. Applying `SUB_PROCESS` Carefully

In new Data Studio, a sub-workflow can be marked **Can be cited** and invoked by a main workflow via `SUB_PROCESS`. Sub-workflows do not spawn periodic instances on their own and cannot hold external dependencies; they run only when invoked by a caller. For massive workflows (e.g., over 100 nodes), split by domain and reuse shared steps to cut complexity—while checking owners, permissions, and shared schedules so you do not fragment traceability.

## 5. End-to-End Reference Architecture

~~~mermaid
flowchart TB
    subgraph SOURCE["Data Sources"]
      RDS["RDS MySQL orders"]
      OSS["OSS raw file events"]
      EVT["EventBridge / FC / ACK APIs"]
    end
    subgraph WORKS["DataWorks: development + orchestration"]
      STUDIO["Data Studio: workflow DAG + SQL + scheduling"]
      INT["Data Integration: batch synchronization"]
      QUAL["Data Quality: rule / monitor"]
      OPS["Operation Center: instances / backfill / alerts"]
      RG["Serverless resource group + VPC"]
    end
    subgraph DATA["Data engines"]
      ODS["MaxCompute ODS"]
      DWD["MaxCompute DWD"]
      DWS["MaxCompute DWS/ADS"]
      HOLO["Hologres dashboard serving"]
    end
    RDS --> RG
    OSS --> RG
    EVT --> RDS
    STUDIO --> INT
    STUDIO --> QUAL
    STUDIO --> OPS
    RG --> INT
    INT --> ODS
    ODS --> DWD
    DWD --> DWS
    QUAL -. "quality gate" .-> DWS
    DWS --> HOLO
    OPS -. "monitor/repair" .-> STUDIO
~~~

Lines represent **logical integration**, not a guarantee that all MaxCompute traffic passes through that VPC resource group or that all data engines live inside DataWorks. Each engine enforces its own **access control, networking, quotas, and compute/billing**.

### 5.1. Separating the Control Plane from the Data Plane

- **Control plane:** Data Studio stores code/schedules/dependencies; Operation Center orchestrates and tracks status.
- **Data plane:** Data Integration copies bytes; MaxCompute/EMR/Hologres run queries and store data; VPC networking reaches sources.
- **Security plane:** RAM workspace permissions, engine roles, datasource secrets, VPC SGs/whitelists, auditing, and retention.
- **Ops/FinOps:** alerts, intelligent baselines, runbooks, and compute/storage/resource-group/scheduling charges.

When a SQL node fails with `Permission denied`, do not blame the DataWorks scheduler; when a node sits `Waiting for resources`, do not rewrite SQL first. Isolate the **exact fault layer**.

## 6. Preparing Workspaces, Data Sources, and Compute Engines

A safe lab needs an authorized **DataWorks sandbox workspace** and **MaxCompute project** in a compatible Region alongside synthetic RDS/OSS data. Separate development and production using supported workspace isolation modes.

| Resource | Configuration to Check | Reason |
|---|---|---|
| RAM user/role | Access to DataWorks workspace and node operations, never root | Least privilege |
| DataWorks workspace | Region, workspace mode, members, dev/prod isolation | Prevents modifying live data while learning |
| MaxCompute project | Project/endpoint/SQL dialect, quotas, partitioned tables | SQL execution engine |
| RDS MySQL | Private endpoint, read-only DB account, whitelist | Source sync |
| OSS | Test bucket/prefix, permissions | Input/file archive |
| Data source connection | Engine/instance connector, credential reference | Allows nodes to access sources |
| Serverless resource group | CU spec, Region/AZ, VPC/vSwitch, workspace binding | Network reachability and task execution capacity |
| Operation Center | Scheduling enabled, owners, notifications | Production observability |

### 6.1. Separating Platform, Engine, and Data Permissions

Someone allowed to **view workflows** in DataWorks does not automatically hold `SELECT` on MaxCompute tables. DataWorks roles govern nodes/workflows; **MaxCompute, RDS, Hologres, and OSS** enforce their own data permissions. Create scoped task service accounts/roles limited to needed sources/tables—never attach account-wide `AdministratorAccess`.

### 6.2. Secret Lifecycle

Never embed RDS usernames/passwords, RAM AccessKeys, or OSS signatures in SQL, node parameters, Git, or SLS. Use supported datasource credential storage/secrets management, restrict who can view/edit datasources, and enforce rotation and auditing. Task logs/outputs must mask sensitive values.

## 7. Resource Groups and VPC Networking

**Serverless resource groups** are DataWorks's recommended model for new users. Per 2026 docs, they consolidate scheduling, Data Integration, and DataService compute previously split across **legacy exclusive resource groups**. Existing accounts may still hold legacy groups, so never copy exclusive-group purchase runbooks onto new workspaces lacking that option.

### 7.1. Network Verification Steps

1. Pick a **resource group in the same Region** as the workspace per product rules, with approved quotas/billing.
2. **Bind the resource group to the workspace** and configure **VPC/vSwitches** reaching RDS/sources.
3. If sources reside in **another VPC**, add CEN/peering/VPN/Express Connect, bidirectional routes, and DNS—never assume two VPCs have private paths automatically.
4. Add the **resource group's CIDR or actual egress IPs** to the RDS whitelist per that group type's networking guide; ensure SGs/network ACLs permit the DB port.
5. Run **Test Connectivity** in datasource settings and execute a small bounded sync test when available.
6. Verify **both development and production resource groups** if separate; dev reachability does not prove prod reachability.

### 7.2. Scheduling Resources vs. Engine Compute

A scheduled MaxCompute SQL node consumes DataWorks **scheduling resources** while the SQL runs on **MaxCompute computing resources**. For Data Integration, the DataWorks resource group performs the data copy directly. Bills can therefore combine **DataWorks subscription/scheduling fees + resource group CUs + MaxCompute CU/compute/storage + networking**.

### 7.3. CU Planning and Resource Contention

Serverless resource group docs specify **1 CU = 1 CPU core + 4 GiB memory**, available via Subscription or Pay-as-you-go subject to billing limits. If 30 batch sync jobs start simultaneously at 02:00, an undersized group queues tasks even if MaxCompute still has spare capacity. Stagger schedules, size resource groups properly, cap concurrency, and alert on **`waiting for resources`**.

**Never hardcode CU prices or quotas in guides**: pricing and support vary by Region, edition, and billing plan; check Cost Management/Billing Console before purchasing.

## 8. Data Integration: RDS Source, MaxCompute ODS Target

DataWorks **Data Integration** builds batch/real-time synchronization tasks over supported connectors. For daily orders, you can start with **RDS → MaxCompute ODS batch synchronization** in a sandbox.

### 8.1. Creating a Batch Synchronization Task

1. Register the **RDS datasource** (private endpoint, port, read-only account on lab tables) and select **MaxCompute** as destination.
2. Configure the serverless resource group and VPC/whitelist connectivity across source and target.
3. Choose **batch synchronization** for `shop_lab.orders`; scope required rows/columns and filter by checkpoint or business date.
4. Map types carefully: MySQL `DECIMAL` → MaxCompute `DECIMAL`, `DATETIME` → engine-compatible datetime/string, preserving nullability and charsets.
5. Target `ods_orders` partitioned by business date `ds` (or staging table + partition insert).
6. Preview data and run a small batch, reconciling row counts, checksums, and bad records.
7. Submit/commit and deploy in Data Studio; configure auto-scheduling and dependencies.
8. Monitor Operation Center instances and Data Integration logs; configure dirty-data thresholds and row-count alerts.

**Note on incremental sync:** filtering `updated_at >= t0 AND updated_at < t1` only works when timestamps update reliably, timezones are clear, late updates/deletes are handled, and checkpoint boundaries never lose rows. For near-real-time CDC, choose **full + incremental** or real-time CDC connectors where supported—never assume hourly batch syncs equal exact CDC.

### 8.2. Full, Incremental, and Snapshot Consistency

| Strategy | When to Use | Risks |
|---|---|---|
| **Full snapshot** | Small, rarely updated tables | Source RDS load and copy duration |
| **Incremental by watermark** | Large tables with trustworthy `updated_at`/IDs | Late data, deletes, out-of-window commits |
| **CDC/binlog** | Tracking inserts/updates/deletes | Log retention, ordering, schema evolution, connector limits |
| **Hybrid full + incremental** | Initial load plus continuous sync | Must maintain checkpoint/cutover consistency |

Define whether **ODS** models snapshots or change streams. In DWD, never assume daily incremental loads capture every order touched that day if upstream sends late updates.

### 8.3. Handling Dirty Data

Set explicit dirty-data thresholds; fail and alert on breaches rather than silently pushing bad data downstream. "Sync job success" only proves the tool stayed within configured policy—not that business counts and amounts match.

## 9. Designing a T+1 Sales DAG

Requirement: after 00:00 on day T, process **day T-1** orders so dashboards are ready before 08:00 on day T.

~~~mermaid
flowchart TD
    Z["start_daily — zero load"] --> R["sync_rds_orders — Data Integration"]
    Z --> F["check_oss_input — readiness/quality"]
    R --> O["ods_orders_partition — MaxCompute SQL"]
    O --> D["dwd_order_valid — MaxCompute SQL"]
    F --> D
    D --> W["dws_sales_daily — MaxCompute SQL"]
    W --> Q{"quality_sales — row/count/amount/null"}
    Q -->|Pass| A["ads_sales_publish — MaxCompute/Hologres"]
    Q -->|Fail| X["Alert + pause downstream"]
    A --> DASH["BI Dashboard"]
~~~

### 9.1. Responsibilities of Each Node

| Node | Input | Output | Idempotency |
|---|---|---|---|
| `start_daily` | Daily 02:00 schedule | Emits no data | Zero-load |
| `sync_rds_orders` | RDS orders, extraction window | MaxCompute ODS staging | Checkpoint/upsert or targeted partition overwrite |
| `check_oss_input` | OSS file manifest/ready marker | Confirms batch files complete | Read-only check without deleting files |
| `ods_orders_partition` | Staging | ODS `ds=${bizdate}` | `INSERT OVERWRITE` partition |
| `dwd_order_valid` | ODS and reference data | Cleansed DWD `ds` | Partition overwrite + dedup |
| `dws_sales_daily` | DWD | Sales aggregation `ds` | Partition overwrite |
| `quality_sales` | DWS | Pass/alert/block | Strong rules on critical invariants |
| `ads_sales_publish` | Validated DWS | ADS/Hologres serving | Staging upsert/partition swap with rollback |

**Do not implement `quality_sales` merely as a Zero-Load Node**: Zero-Load performs no quality checks. To block downstream publication on bad data, bind **Data Quality monitoring nodes/rules** to the data-producing task with **Strong/Weak blocking semantics** per docs, or use a validation task returning failure via supported node APIs.

### 9.2. Avoiding Dependency Cycles

If `quality_sales` depends on `dws_sales_daily` and `ads_sales_publish` depends on `quality_sales`, you must not simultaneously make `dws_sales_daily` depend back on `ads_sales_publish`. Inspect the DAG graph, upstreams/downstreams, and lineage before deploying; **cycles** make workflows unschedulable.

## 10. Conditions Required for a Scheduled Instance to Run

For an **auto-triggered node**, multiple conditions must hold simultaneously:

~~~text
Node committed and deployed to production
  ∧ Scheduling enabled within valid effective dates
  ∧ Scheduled time reached (per workspace timezone/schedule)
  ∧ Required upstream dependency instances succeeded
  ∧ Resource group / engine capacity and data sources reachable
  → Scheduler dispatches the node to run
~~~

**Having a 02:00 schedule does not guarantee execution begins at 02:00.** Upstream delays or exhausted resource group CUs make tasks wait. `scheduled time` remains the configured trigger time; never swap it for "actual start time" when resolving date parameters.

### 10.1. Scheduling Cycles

DataWorks supports **minute, hour, day, week, month, and year** schedules; October 23, 2026 docs specify minute granularity down to 1 minute. **Weekly/monthly/yearly** tasks can generate **dry-run instances** on non-scheduled days to preserve DAG links. Recognize these as **no-op control instances**, not nodes producing fresh data.

### 10.2. Task Definition vs. Periodic Instance

If `dws_sales_daily` runs daily, there is one task definition, yet it spawns separate instances per business date—each with its own `instanceId`, state, scheduled time, runtime, logs, retries, and parameters. **Rerunning an instance** does not deploy new code across the entire task definition.

### 10.3. Development Tests vs. Production Schedules

Running/debugging in Data Studio typically uses dev parameter overrides. After committing without **deploying**, Operation Center keeps running the **older production version**. If manual dev tests pass while scheduled runs miss changes, check **release/deployment status** before blaming the scheduler.

## 11. Scheduling Dependencies: Same-Cycle, Previous-Cycle, and Cross-Cycle

An edge `A → B` means **instance B waits for the corresponding instance A** to succeed. The hard part is not drawing arrows, but mapping **which day/hour's instance A** instance B waits on.

### 11.1. Same-Cycle Dependency

| Instance | Target Run | Business Date | Dependency |
|---|---|---|---|
| `sync_orders_20261128` | Nov 29 02:00 | Nov 28 | Source ready |
| `dwd_orders_20261128` | Nov 29 post-upstream | Nov 28 | **Same-cycle** `sync_orders_20261128` |
| `dws_sales_20261128` | Nov 29 post-DWD | Nov 28 | **Same-cycle** `dwd_orders_20261128` |

This is standard for T+1: Nov 28 DWD waits for Nov **28** ODS—never Nov 27 or Nov 29 ODS.

### 11.2. Previous-Cycle Dependency

A **cumulative** job on day D may need day D-1's output:

~~~text
dws_balance(D-1) → dws_balance(D)
       ↑                ↑
  previous cycle      current cycle
~~~

Never misuse previous-cycle dependencies to introduce an accidental **off-by-one-day dependency**, such as making `ads_sales(D)` depend on `dws_sales(D-1)` when ADS needs day D's revenue. Use previous-cycle only when logic genuinely builds on the prior cycle's state with an initial-day bootstrap plan.

### 11.3. Cross-Cycle: Hourly Upstream → Daily Downstream

Suppose `ods_hourly_events` runs 24 times daily and `daily_aggregates` runs at 02:00 next day. The daily task must wait for **all hourly instances** covering its business window before aggregating. DataWorks cross-cycle docs define period/cycle mapping rules; configure supported dependency settings and verify in the **Instance DAG**:

~~~text
ods_hourly(00h) ─┐
ods_hourly(01h) ─┤
       ...       ├──► daily_aggregates(D)
ods_hourly(23h) ─┘
~~~

Never assume that wiring "daily node depends on hourly node" automatically waits for **the exact 24 instances** you expect. Verify instance mappings, timezones, effective dates, and **dry-run instances** in the UI. When sources run in real time outside the scheduler, they may not emit auto-triggered instances for DataWorks to wait on.

### 11.4. Dry-Run and Zero-Load Nodes

A weekly task scheduled on Mondays can spawn **dry-run instances** on other weekdays to preserve DAG continuity; a **Zero-Load Node** succeeds without generating data. Downstream tasks must therefore never assume `upstream status=SUCCESS` proves **fresh data arrived** when upstreams are dry-run/no-ops. Add freshness checks, markers, or data quality rules where needed.

### 11.5. Auto-Parsed Dependencies from Table Lineage

DataWorks can suggest dependencies from **table lineage/code**, yet misses cases such as:

- SQL reading OSS files via external paths lacking static lineage.
- Dynamic SQL constructing runtime table names unparseable statically.
- Tables updated externally by third parties without auto-triggered tasks.
- SQL writing Table A while node metadata declares output B.
- Business gates **not tied to table I/O**, such as waiting for legal sign-off before publishing.

**Safe practice:** review auto-parsed upstream inputs/outputs and add explicit dependencies per asset/partition; never approve a DAG blindly from auto-wiring.

## 12. Scheduling Parameters: T+1 Business Date Differs from Execution Time

This is the single most common source of recurring pipeline data bugs.

| Concept | Example | Meaning |
|---|---|---|
| **Scheduled time** | 29/11/2026 02:00:00 | Time the task was **scheduled** |
| **Business date** | 28/11/2026 | Business date driving T+1 partitions |
| **Actual start** | 29/11/2026 03:17:42 | Real start after upstream/resource waits |
| **Actual end** | 29/11/2026 03:24:11 | Real completion time |
| **Run date** | Date scheduler generated instance | Never derive from host clock during reruns |

Example when running on **November 29, 2026**:

~~~text
$bizdate                  → 20261128
${yyyymmdd}               → 20261128
$cyctime                  → 20261129020000
$[yyyymmddhh24miss]      → 20261129020000

Downstream code writing ds=20261128
must NEVER call CURRENT_DATE() if workflows can run late.
~~~

**Syntax note:** `${...}` here denotes **parameter-definition expressions anchored on business date**, while `$[...]` denotes expressions anchored on **scheduled time**. Inside node code, `${parameterName}` is a **placeholder referencing a parameter declared in Scheduling Settings**—e.g., declaring `pt=$bizdate` and referencing `${pt}` in SQL. Although visually similar, never confuse **assigning values in the UI** with **substituting variables in SQL**.

### 12.1. Exact Comparison Table

| Parameter Value Syntax | Time Base | Precision | Used For |
|---|---|---|---|
| `$bizdate` | Business date | Day, `yyyymmdd` | T+1 partitions |
| `${yyyymmdd}` | Business date | Day | Formatted business date |
| `${yyyymmdd-1}` | Business date minus 1 day | Day | Reading one period earlier |
| `$cyctime` | Scheduled time | Second, `yyyymmddhh24miss` | Hourly/minute windows |
| `$[yyyymmddhh24miss]` | Scheduled time | Second | Window scheduling |
| `$[hh24]` | Scheduled time | Hour | Hour partitions |
| `CURRENT_DATE()` in SQL engine | Engine clock at actual runtime | Engine timezone-dependent | Only when meaning *actual execution date* |

**Never set `pt=$[yyyymmdd]` for T+1 reports** expecting yesterday's `ds`. Late runs crossing midnight make `CURRENT_DATE()` drift even further from business date.

### 12.2. How Backfills Alter Parameter Values

For a backfill targeting **business date March 15, 2025**, per October 2026 DataWorks docs:

- `$bizdate` / `${yyyymmdd}` → `20250315`.
- The base of `$[...]` (scheduled time) during backfills derives from **business date + 1 day**, e.g., `20250316` in scheduled-time formats.
- Exact hour/minute components follow the node's scheduling settings.

**Never equate backfill `scheduled time` with the wall-clock time you clicked Start.** Always check **parameter preview** and actual instance parameters to verify target partitions.

### 12.3. Avoiding Timezone Bugs

RDS `DATETIME`, MaxCompute `ds=yyyymmdd` partitions, EventBridge UTC timestamps, and DataWorks workspace scheduling timezones may use different bases. Standardize (e.g., **Asia/Ho_Chi_Minh for business dates** and UTC for event instants), document conversions, test DST where multi-region applies, and never join local-time strings against UTC timestamps blindly.

## 13. MaxCompute SQL Node Patterns by Business Date

Assume a lab MaxCompute project contains:

~~~text
ods_orders(ds STRING partition; order_id STRING, user_id STRING,
           status STRING, amount DECIMAL(18,2), updated_at BIGINT)

dwd_orders_clean(ds STRING partition; order_id STRING, user_id STRING,
                 status STRING, amount DECIMAL(18,2))

dws_sales_daily(ds STRING partition; paid_orders BIGINT,
                gross_revenue DECIMAL(18,2))
~~~

This is a **logical schema description**, not executable `CREATE TABLE` DDL. In practice, write DDL for your MaxCompute version with `PARTITIONED BY (ds STRING)` and proper decimal/refund semantics.

### 13.1. Configuring the Scheduling Parameter on a Node

Under **Scheduling Properties → Scheduling Parameters**, set:

~~~text
Parameter name: pt
Parameter value: $bizdate

When DataWorks spawns the T+1 instance on 2026-11-29:
  ${pt} → 20261128
~~~

In SQL:

~~~sql
-- Illustrative MaxCompute SQL; runs once lab tables exist.
-- DWD node: assumes ODS can hold multiple updates per order within one ds.
INSERT OVERWRITE TABLE dwd_orders_clean PARTITION (ds='${pt}')
SELECT order_id, user_id, status, amount
FROM (
    SELECT order_id, user_id, status, amount,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY updated_at DESC
           ) AS rn
    FROM ods_orders
    WHERE ds = '${pt}'
) t
WHERE rn = 1;
~~~

This deduplicates by `updated_at`, yet if two updates share a timestamp or CDC batches drop events, add a **deterministic tie-breaker/change sequence/LSN**. Never treat this snippet as an absolute end-of-day guarantee if sources emit late-arriving events.

### 13.2. Daily Revenue DWS Node

~~~sql
-- MaxCompute partition SQL sample; contains no credentials.
INSERT OVERWRITE TABLE dws_sales_daily PARTITION (ds='${pt}')
SELECT
    COUNT(DISTINCT CASE WHEN status = 'PAID' THEN order_id ELSE NULL END)
        AS paid_orders,
    SUM(
        CASE WHEN status = 'PAID'
             THEN CAST(amount AS DECIMAL(18,2))
             ELSE CAST(0 AS DECIMAL(18,2))
        END
    ) AS gross_revenue
FROM dwd_orders_clean
WHERE ds = '${pt}';
~~~

**Semantics note:** This query sums **orders in `PAID` status within snapshot partition `ds=${pt}`**. It does **not** automatically equal "cash collected that day" if payment time differs from order creation date, refunds occur later, or multiple currencies exist. Name metrics transparently; if revenue tracks `paid_at`, partition by the proper payment business date.

### 13.3. Why Use `INSERT OVERWRITE PARTITION` for T+1?

When rerunning `dws_sales_daily(ds=20261128)`, **overwriting the exact partition** avoids appending duplicate rows as `INSERT INTO` would. However:

- Reruns can produce **different outputs** if late updates altered source partitions.
- If an upstream failed or returned empty, overwriting can **wipe a previously valid snapshot**; enforce quality gates or staging/swap patterns.
- Never run table-wide `INSERT OVERWRITE` when intending to update a single partition.
- If targeting Hologres/RDS, use idempotent `UPSERT`, staging tables/transactions, or versioned publishing rather than MaxCompute syntax.

### 13.4. Quality SQL Checks Data, Yet Does Not Block Downstream Automatically

~~~sql
-- Read-only validation query; configure a DQC rule to block downstream automatically.
SELECT
    COUNT(*) AS rows_checked,
    SUM(CASE WHEN order_id IS NULL THEN 1 ELSE 0 END) AS null_order_ids,
    SUM(CASE WHEN amount < 0 THEN 1 ELSE 0 END) AS negative_amounts
FROM dwd_orders_clean
WHERE ds = '${pt}';
~~~

Returning a metric row **does not** fail the scheduling node when data breaks expectations. Bind SQL to a **Data Quality monitoring rule/node** with thresholds and **Strong/Weak policies**, or run a validation task returning a **failure** exit status per node API when invariants fail.

## 14. Data Quality: Separating Technical Completion from Valid Data

DataWorks Data Quality follows this structure:

~~~text
Rule template → Rule instance → Monitor/Data scope
              → Association with scheduled node
              → Rule result (pass/warn/block)
~~~

2026 Data Quality docs support **table-level and field-level rule templates** across listed sources including MaxCompute, EMR, Hologres, AnalyticDB, and other integrated systems. **Never assume every datasource supports identical rule types and triggers.**

| Rule | Example | Action |
|---|---|---|
| **Completeness** | `COUNT(*) > 0` for yesterday's partition | Strong: block publish if empty |
| **Uniqueness** | `COUNT(DISTINCT order_id) = COUNT(*)` | Strong on deduplicated DWD |
| **Nullness** | `order_id` non-null | Strong |
| **Validity** | `amount >= 0`, `status` in enum | Strong/Weak per business rule |
| **Freshness** | Latest partition >= target business date | Alert or block |
| **Volume drift** | Row count within ±x% of baseline | Warn to investigate promo spikes |
| **Reconciliation** | Output monetary sum matches source within tolerance | Strong prior to financial publish |

### 14.1. Strong vs. Weak Rules

- **Strong rules** can **block downstream nodes** on failure per configured policy/association.
- **Weak rules** emit alerts while allowing downstream execution to continue per policy.

Never assume "Data Quality enabled" automatically blocks all downstreams. Confirm **the monitor is bound to the exact scheduled node/partition**, rule status is active, and blocking policy is enabled. **Zero-Load/dry-run nodes** emit no data; docs note they cannot trigger quality checks the way data-producing nodes do.

### 14.2. Setting Business-Aware Thresholds

On flash-sale days, row counts can jump 10x legitimately. A naive fixed upper bound creates false positives and breaks SLAs. Separate hard invariants (unique IDs, non-null keys) from statistical drift alerts (traffic volume, average basket size), calibrating baselines by weekday and promotional calendars.

## 15. Commit and Deploy: Not the Same as a Manual Test Run

Pipeline changes follow a lifecycle:

~~~mermaid
flowchart LR
    DEV["Data Studio dev: edit code + schedule"] --> TEST["Test / parameter preview"]
    TEST --> COMMIT["Submit / Commit"]
    COMMIT --> REVIEW["Review / Approval per workspace"]
    REVIEW --> DEPLOY["Deploy production"]
    DEPLOY --> OPS["Operation Center auto-triggered instances"]
    OPS --> VALID["Monitor result / validate data"]
~~~

| Step | Meaning | Common Pitfall |
|---|---|---|
| **Edit** | Modify code/node/settings in dev | Missing datasource/parameter declaration |
| **Test/Run** | Test a single case | Testing one date does not verify scheduling |
| **Commit** | Snapshot a change version for deployment | Committed code is not yet deployed |
| **Deploy** | Push task/code/schedule to production | Wrong role/resource group/destination |
| **Operation Center** | Observe real scheduled instances | Silent failures if alerts are missing |
| **Rollback** | Revert code/config version per procedure | Already-written output data must be handled separately |

**Never deploy merely because "SQL succeeded"**: verify DAG dependencies, output partitions, data quality, permissions, resource groups, costs, and expected next instances. Changing schedules can also spawn or skip instances differently from old schedules.

### 15.1. Development vs. Production

In isolated workspace modes, dev and prod use distinct projects, datasources, resource groups, and permissions. SQL passing in dev fails in prod when:

- Production MaxCompute lacks the table or write grants.
- Prod RDS whitelist omits the prod resource group.
- Dev parameter defaults differ from prod runtime values.
- Dev secrets, OSS buckets, or paths do not exist in prod.
- Committed code was never deployed.

Check **environment mappings** in release checklists instead of widening permissions to "fix fast."

### 15.2. Versioning and Traceability

Record owner, change request, SQL version, schema version, data contract, upstream table IDs, and rollback steps in node metadata. Even with Git/CI integration on supported editions, treat DataWorks' **deployed version** as runtime truth—never look solely at Git SQL files.

## 16. Operation Center: Managing Execution and Incidents

**Operation Center** displays scheduled task definitions and **live instances**. DataWorks docs updated October 8, 2026 describe inspecting auto-triggered nodes, manually triggered nodes, real-time nodes, logs, reruns/recovery, and intelligent baselines.

### 16.1. Investigating a Failed Instance

1. Open Operation Center in the **exact Region, workspace, and environment**.
2. Go to **Auto Triggered Tasks/Instances** (or equivalent screen in the new UI).
3. Filter by task/node ID and pick the exact **business date** and instance version.
4. Inspect the **Instance DAG**: did an upstream fail/stall, or is this node `Waiting for resources`?
5. Open **run logs** and engine-specific logs (MaxCompute / Data Integration).
6. Classify the error code and failing step: network, auth, SQL, dependency, data quality, or quota.
7. If transient, **Rerun** only after confirming idempotency and partition scope.
8. If code-related, fix in Data Studio, test/commit/deploy the new version, and then rerun/backfill properly.
9. Verify downstream tasks and quality results before declaring reports recovered.

### 16.2. Key Instance States

| State Group | Interpretation | Action |
|---|---|---|
| **Waiting for scheduled time** | Trigger time not yet reached | Verify schedule/timezone |
| **Waiting for upstream** | Prerequisites incomplete | Inspect upstream instance DAG |
| **Waiting for resources** | Resource group or engine quota exhausted | Check CUs, queues, worker concurrency |
| **Running** | Currently executing | Monitor logs/traces and timeouts |
| **Failed** | Engine/task reported error | Classify, fix, controlled rerun |
| **Success** | Code completed without error | **Does not** prove data is accurate |
| **Dry-run** | Skipped execution per schedule logic | Never treat as fresh data output |
| **Frozen/Suspended** | Paused or frozen by O&M | Check owner and change ticket |

Exact state labels vary by Operation Center UI and node type. Distinguish **node definition state** from **instance state** before acting.

## 17. Data Backfill: Recomputing Historical Partitions

**Backfill** executes tasks across a range of **business dates**, typically after logic fixes or late-arriving data. DataWorks docs updated October 29, 2026 cover `Backfill data` and **Backfill Instances**.

~~~text
Normal daily job:
  Runs 2026-11-29 → pt=20261128

On 2026-11-30, missing source data from 2026-11-25 is discovered:
  Backfill business dates 20261124 .. 20261126
  → creates instances with matching pt:
     20261124, 20261125, 20261126
  → executes per task/dependency options and approved permissions.
~~~

### 17.1. Pre-Backfill Checks

- Confirm **business date range** and `pt` preview; never confuse **execution date** with business date.
- Check **root task and downstream scope**: backfilling one node often requires rerunning downstream nodes for consistency.
- Verify **operation permissions** along the whole dependency chain. Newer docs note intermediate tasks lacking permissions may turn into **dry runs**, making the pipeline look complete while skipping data updates.
- Confirm `INSERT OVERWRITE PARTITION` or idempotent upserts so reruns do not duplicate rows.
- Budget CUs/compute/DB load across multi-day runs so backfills do not starve daily pipelines.
- When dashboards read live tables, stage outputs and swap/version atomically.
- Record row counts, amounts, checksums, lineage, and rollback plans.

### 17.2. Rerun vs. Backfill

| Action | Goal | Note |
|---|---|---|
| **Rerun instance** | Re-execute one specific instance | Code/version/data may shift per policy |
| **Backfill dates** | Spawn/rerun instances across multiple business dates | Maps `$bizdate`/`$cyctime` across DAG scope |
| **Deploy changed node** | Update code/config for future runs | Does not recompute past partitions automatically |
| **Reprocess source** | Re-ingest from RDS/OSS/CDC | May require resetting checkpoints or deduplication |
| **Rollback publish** | Revert dashboard to prior dataset | Does not undo overwritten source tables |

### 17.3. Avoid Overlapping Concurrent Daily and Backfill Writes

If a daily job and a backfill write `dws_sales_daily(ds=20261128)` simultaneously, whoever finishes last wins. Use **concurrency controls, partition locks, staging run IDs**, or isolated operating windows to avoid conflicting writes. The DataWorks scheduler does not automatically enforce cross-engine ACID on every table.

## 18. Alerts, Intelligent Baselines, and Data SLAs

Enterprise pipelines need to know not only if a job failed, but **whether it will finish by 08:00**.

| Alert Type | Sample Condition | Action |
|---|---|---|
| Task failure | Instance failed / SQL error | Notify owner, inspect logs |
| Task unfinished | Not Success by 06:30 | Warn ahead of BI deadline |
| Resource wait | Waiting for resource group > 15 min | Scale/stagger jobs per policy |
| Data Quality | Zero rows, nulls, duplicate/amount mismatch | Block publish or alert |
| Baseline | Critical path projected to miss 08:00 | Intelligent baseline early warning |
| Source freshness | RDS sync watermark lags > 60 min | Escalate to source ingestion owner |
| Cost anomaly | Unusual CU/MaxCompute bill jump | Investigate retries/backfills/query scans |
| Governance | Node missing owner/SLA/lineage | Assign accountability before production |

Per 2026 docs, DataWorks **Intelligent Baseline/Monitoring** provides early warnings and diagnostic suggestions (including AI analysis in select editions), yet **enabling monitoring does not auto-heal pipelines**. Reruns, code fixes, and resource group scaling still require authorized human review per runbook.

### 18.1. Deadline vs. Schedule

~~~text
Pipeline scheduled: 02:00
Source sync:        02:10–03:00
DWD/DWS:            03:00–05:20
Quality gate:       05:20–05:40
Publish dashboard:  05:45
Business deadline:  08:00
Alert lead-time:    60–120 min before deadline
~~~

**Timings above are hypothetical.** SLAs measure **verified data availability** before the deadline—not hours elapsed since a Zero-Load Node succeeded.

### 18.2. Critical Path and Slack

In a multi-branch DAG, total completion time is governed by the **longest chain**, not the sum of all task durations.

\[
\text{Finish time} \approx
\max(\text{lengths of paths from start to publish})
+\text{resource waiting overhead}.
\]

If the OSS readiness branch runs from 02:00 to 07:30, shaving DWD SQL from 20 to 10 minutes will **not** save the SLA. Baselines and the Instance DAG pinpoint the true critical path.

## 19. Cross-Workflow Dependencies and External Data

Real pipelines span multiple workflows:

~~~mermaid
flowchart LR
    ACQ["Workflow acquisition: ingest raw"] --> CORE["Workflow core: cleanse/dedup"]
    CORE --> FIN["Workflow finance: daily revenue"]
    CORE --> OPS["Workflow ops: device analytics"]
    FIN --> PUB["BI publish"]
~~~

Across scheduled nodes in different workflows, configure **upstream outputs/inputs** or cross-workflow dependencies per your DataWorks workspace/project version. Declare accurate producers/outputs and verify instance mappings—never invent arbitrary placeholder table names assuming the scheduler tracks readiness.

### 19.1. Depending on Data Produced Outside the Scheduler

If an external system drops files onto OSS at 01:30 daily, DataWorks cannot verify file readiness via a scheduled root node alone. Options:

- Write a **ready marker/manifest** once the producer finishes.
- Add a supported file-validation task in the workflow checking counts/checksums and failing if missing.
- Use event-driven triggers/integrations where supported by task type/edition.
- Set **timeouts** and alerts so jobs never hang forever.

### 19.2. Avoiding False Dependencies

If `report_daily` reads `dim_store` which updates monthly, wiring it to wait for a nonexistent `dim_store_daily` node blocks the DAG. Distinguish static/slowly updated tables, external sources, and true upstream owners; use Zero-Load Nodes for schedule alignment while still verifying business freshness.

## 20. Organizing Workflows for Change Control

Large data teams often structure projects like:

~~~text
workspace: retail-analytics-sandbox
  domain_orders/
    workflow_daily_order_ods
      zero_load → sync_rds_orders → ods_snapshot
    workflow_daily_order_dwd
      clean_orders → dedup_orders
    workflow_daily_revenue
      dws_sales → data_quality → ads_publish
  domain_inventory/
    workflow_daily_stock
  shared/
    dimension_sync
    common_quality_checks
~~~

This structure is **illustrative**, not a mandatory folder hierarchy. Organize by **business domain, owner, data contract, failure boundary, and release cadence**:

- Each workflow documents owner, purpose, inputs/outputs, timezone, business date, SLA, and runbook.
- Decompose giant tasks sensibly without fragmenting into hundreds of tiny nodes that add scheduling overhead.
- Shared datasets have one clear **producer** rather than duplicating SQL logic in 20 places.
- Give nodes stable, searchable names in Operation Center—never `node1` or `test3`.
- Notify downstream consumers and run compatibility tests before changing upstream schemas.

## 21. Near-Real-Time vs. Batch Workflows: Different Problems

A **batch workflow** updates DWS daily for T+1 revenue. By contrast, near-real-time dashboards use **Data Integration real-time sync** into Hologres or stream processing, paired with a batch workflow for **reconciliation/backfill**.

| Capability | Daily Batch Workflow | Near-Real-Time Pipeline |
|---|---|---|
| Update cadence | Hourly/daily cycles | Continuous or low-latency |
| Source | RDS snapshots/extracts, OSS files | CDC/binlog/event streams per connector |
| SLA | Data ready by 08:00 | Seconds/minutes lag per design |
| Fail/retry | Rerun partition by business date | Resume checkpoints, replay, deduplication |
| Compute cost | Burst at schedule times; subscribable | Always-on continuous resources |
| Quality | Partition checks / batch reconciliations | Stream validation + batch reconciliation |
| Best suited for | Finance / end-of-day reports | Operational dashboards / live alerts |

**Do not use a DAG scheduler as a message broker.** DataWorks handles orchestration; for millisecond/second event routing, EventBridge/MNS/Kafka/FC/streaming engines fit better, materializing outputs for downstream analytical workflows.

## 22. Lab 1: Creating a Minimal Scheduled Workflow in New Data Studio

**Objective:** build a DAG of `start` → `count_orders` in new Data Studio and verify the development → production flow. You may complete this as a paper design if no billable workspace is provisioned.

### 22.1. Prerequisites

- Authorized **DataWorks sandbox workspace** and **MaxCompute lab project** in a supported Region.
- RAM user holding Develop or appropriate workspace role with commit/deploy rights per policy.
- Serverless resource group bound to the workspace with scheduling enabled.
- Permission to create tables/SQL nodes in the sandbox project with an owner and budget.

### 22.2. Creating the Workflow

1. Open **DataWorks Console → Workspaces → Data Studio**, confirming **new Data Studio** rather than legacy Data Development.
2. From Project Directory, choose **Create Workflow**, name it `wf_daily_orders_lab`, and select **Periodic Scheduling**.
3. Add a **Zero-Load Node** named `start_orders_lab`.
4. Add a **MaxCompute SQL node** named `count_orders_lab`.
5. Draw the edge `start_orders_lab → count_orders_lab`.
6. Write read-only SQL—e.g., `SELECT COUNT(*) AS cnt FROM <existing_lab_table>;` replacing the placeholder with an existing sandbox table.
7. Set the daily schedule to **02:00** matching workspace timezone and effective dates.
8. Configure node compute/datasources and upstream dependencies as required by the UI.
9. Run a dev **test/smoke test**, verifying SQL success, counts, and logs.
10. **Commit/submit**, review if required, and **deploy** per approvals; confirm the scheduled node and next run appear in Operation Center.
11. If permitted, run only in sandbox schedules or approved test triggers—never enable real production schedules from a lab.

**Technical note:** per new Data Studio docs, **scheduling times for nodes inside a scheduled workflow can be managed centrally at the workflow level** rather than per-node as in standalone tasks. If menus differ, check workflow type and UI version first.

### 22.3. Evidence to Retain

| Check | Evidence |
|---|---|
| Zero-Load + SQL node on canvas | Cycle-free DAG |
| SQL debug succeeded | Logs and read-only sandbox counts |
| Scheduling parameter preview accurate | T+1 business date resolved if configured |
| Commit/deploy succeeded | Deployed version visible in production view |
| Node visible in Operation Center | Task ID, owner, schedule |
| Scheduled trigger succeeded | Instance status/logs, not editor preview alone |

## 23. Lab 2: Syncing Synthetic Data from RDS → MaxCompute ODS

**Objective:** use **Data Integration** to sync a small RDS MySQL table into ODS, ensuring network, permissions, type mapping, and completeness checks.

### 23.1. Synthetic Dataset

In an **isolated RDS MySQL sandbox**, assume a lab table `orders_lab`:

~~~sql
-- Sample DDL for study; run only on an authorized RDS sandbox.
CREATE TABLE orders_lab (
    order_id VARCHAR(32) NOT NULL PRIMARY KEY,
    customer_id VARCHAR(32) NOT NULL,
    amount DECIMAL(18,2) NOT NULL,
    status VARCHAR(16) NOT NULL,
    updated_at DATETIME NOT NULL
);
~~~

Insert only **a few dozen synthetic rows**—never copy real customer data. The target MaxCompute table `ods_orders_lab` holds matching fields plus partition `ds` (or a staging table).

### 23.2. Steps

1. Register the RDS MySQL datasource using its **private endpoint** and a `SELECT`-only SQL user on `orders_lab`.
2. Verify **serverless resource group** VPC/vSwitch binding, RDS whitelist, and passing **Test Connectivity**.
3. Register the MaxCompute destination and verify sandbox project/table write permissions.
4. Create a **Data Integration batch synchronization node** reading `orders_lab`.
5. Map `order_id/customer_id`, `DECIMAL(18,2)`, `status`, and `updated_at` to matching MaxCompute types.
6. Bound the batch size and configure target staging/partition overwrite or upsert policies as supported.
7. Preview data, configure dirty-data limits, and reconcile `COUNT(*)` and **`SUM(amount)`** between source and target within a fixed snapshot.
8. Wire the node upstream of DWD on a T+1 schedule; commit and deploy only after owner approval.
9. In Operation Center, confirm data lands in the right **business date** rather than runtime or workstation date.

### 23.3. Expected Failure Modes

| Error | What to Check |
|---|---|
| Source connection timeout | VPC/routing, resource group network binding, whitelist, SG |
| `Access denied` reading RDS | Database account/grants—not RAM role alone |
| Decimals rounded | Source/target precision and column mappings |
| MaxCompute write permission denied | Project/table policy and execution identity |
| Dirty data exceeds threshold | Nulls, type mismatches, encoding, malformed rows |
| Missing target rows | Source snapshot consistency, extraction filters, partial job failure |
| Duplicate rows on rerun | Destination write mode, key/dedup/overwrite strategy |

**Never assume batch-syncing a live mutating table captures a point-in-time ACID snapshot**; use snapshot isolation or CDC where consistency requires it.

## 24. Lab 3: Practicing Business Date, Dependencies, and Backfills by Simulation

**Objective:** compute target partitions accurately for a T+1 workflow without incurring Alibaba Cloud spend.

### 24.1. Scenario 1: On-Schedule Run

Workflow `daily_sales` is scheduled at **02:00 on November 29, 2026**, processing November 28 transactions:

| Configuration | Value |
|---|---|
| `pt=$bizdate` | `20261128` |
| `run_at=$cyctime` | `20261129020000` |
| SQL output partition | `ds='20261128'` |
| Data Quality target | Partition `20261128` |
| ADS/dashboard date | 2026-11-28 |

### 24.2. Scenario 2: Delayed Upstream

RDS sync delays until **03:17 on November 29**. DataWorks runs DWD/DWS late:

- `pt` **remains `20261128`** because it binds to the instance's business date.
- `run_at` **remains scheduled time `20261129020000`**, unchanged by the 03:17 start.
- Code using `CURRENT_DATE()` would emit `20261129`, targeting the wrong day.
- If the delay crosses 00:00 on November 30, the drift widens to two days.

### 24.3. Scenario 3: Backfilling an Older Date

Today is **December 1, 2026**; the operator launches a backfill for **business date `20261125`**:

~~~text
Backfill requested business date: 20261125
  pt=$bizdate             → 20261125
  $[yyyymmdd]             → 20261126 (simulated scheduled date)
  Output partition        → ds='20261125'
  Actual button-click day → 20261201 (NOT the target partition)
~~~

This follows default doc rules; for hourly schedules or custom parameters, preview per task type. **Exercise:** Why can `INSERT INTO ...` instead of `INSERT OVERWRITE PARTITION` double rows during a backfill? If the upstream source corrected historical rows, how do you validate new outputs prior to publication?

### 24.4. Dependency Exercise

Design the DAG:

~~~text
hourly A(00..23) → daily B → quality C → publish D
~~~

Identify B's **business window**, which hourly instances must succeed, and how to respond if `A(13h)` fails. Expected takeaway: never let B and D proceed simply because 23/24 hours passed; fix the source or follow missing-data policy, then retry/backfill upstream cleanly.

## 25. Lab 4: Failure Detection and Baselines for an 08:00 Report

**Objective:** build a pipeline timeline runbook; if you have a sandbox workspace, practice in Operation Center without intentionally breaking production.

### 25.1. Tabletop Exercise

Assumed pipeline:

| Node | Normal Schedule | Duration | Deadline |
|---|---|---|---|
| `sync_orders` | 02:00 | 50 min | 03:15 |
| `dwd_clean` | After sync | 35 min | 04:15 |
| `dws_sales` | After DWD | 45 min | 05:30 |
| `quality_check` | After DWS | 15 min | 06:00 |
| `ads_publish` | After quality | 20 min | 06:30 |
| Dashboard | After publish | 10 min | **08:00** |

During an incident, `sync_orders` waits for the resource group until 03:20 before running for 50 minutes. Compute earliest finish times for each node, determine **whether slack remains before the deadline**, place a warning alert at 04:00, and decide whether to defer non-critical jobs to free CUs for the main pipeline.

### 25.2. Practice in Operation Center

1. Open a sandbox pipeline instance and inspect its dependency graph and owner.
2. Observe how **Waiting for upstream** differs from **Waiting for resource**.
3. Inspect Data Integration/MaxCompute run logs and error codes.
4. Create a **monitoring rule** on error/unfinished status if edition and permissions permit.
5. Configure an **Intelligent Baseline** guarding `ads_publish` against an 08:00 committed time.
6. Confirm alerts reach the right on-call owner without exposing sensitive data.
7. Run dry-run alert tests if supported; never intentionally fail shared pipelines.
8. Write the recovery plan: exact instances to rerun, whether downstream backfills are needed, and when to publish dashboards.

### 25.3. Solving the Deadline Math

If `sync_orders` starts at 03:20 and takes 50 minutes, it ends at 04:10. DWD finishes at 04:45, DWS at 05:30, Quality at 05:45, Publish at 06:05, and Dashboard at 06:15 (assuming zero further resource waits). That still meets 08:00, yet safety margins depend on **data freshness, retries, networking, and runtime variance**—finishing at 06:15 is no excuse to drop monitoring.

## 26. Lab 5: Designing a Data Quality Pipeline with a Blocking Gate

**Objective:** contrast Data Quality rules with plain SQL metric queries. This is a design exercise; enable rules only on authorized sandbox tables.

### 26.1. Rules

| Quality Dimension | Target | Severity |
|---|---|---|
| Row count | Partition `ds=${pt}` must be non-empty | Strong/block |
| Duplicates | `order_id` unique after DWD | Strong/block |
| Null keys | `order_id`/`user_id` non-null | Strong/block |
| Amount validity | `amount >= 0`, valid currency policy | Strong/block |
| Sudden volume shift | Rows deviate >30% vs. same-weekday baseline | Weak/alert; adjust for sales events |
| Revenue reconciliation | DWS amounts match source reconciliation rules | Strong/block prior to publish |

### 26.2. Steps

1. In **Data Quality**, create rules from templates targeting supported **MaxCompute/Hologres** tables.
2. Scope monitoring strictly to **partition `ds=${pt}`** (matching business date).
3. Bind monitors to **data-producing scheduled nodes**, never Zero-Load Nodes.
4. Configure Strong/Weak severity, owners, alert recipients, and downstream blocking per edition.
5. With synthetic data, populate a sandbox partition with intentional duplicates/null keys and observe the rule failure.
6. Confirm `ads_publish` **does not** consume the failed partition; if relying on quality monitors rather than explicit node edges, verify blocking integration works.
7. Fix source/logic, rerun the partition, and confirm passing quality prior to publish.

**Never** let dashboard-only viewers disable strong rules just to push runs through; altering quality policies requires formal review like production SQL changes.

## 27. Workflow Orchestration Verification Matrix

| ID | Scenario | Expected Behavior |
|---|---|---|
| D01 | Workflow canvas contains a cycle | Caught/fixed before deployment |
| D02 | Zero-Load Node executes | Returns success, **produces no data** |
| D03 | Dev SQL node runs successfully | Does not schedule in prod until deployed |
| D04 | Committed yet undeployed | Operation Center still runs prior deployed version |
| D05 | Daily workflow scheduled 02:00 | Instances spawn per schedule/effective dates |
| D06 | Upstream incomplete at 02:00 | Downstream waits, avoiding partial reads |
| D07 | Upstream fails | Downstream blocked per dependency |
| D08 | Cross-cycle hourly → daily | Maps hourly instances accurately to daily business window |
| D09 | Weekly task on unscheduled day | May spawn dry-run instance; no new data |
| D10 | T+1 business date | `pt=$bizdate` equals yesterday |
| D11 | Upstream finishes past midnight | Parameters stay locked to instance schedule, not system clock |
| D12 | Backfill `20261125` | Writes only partition `ds=20261125` |
| D13 | Rerun DWS SQL | No duplicate rows thanks to idempotent partition writes |
| D14 | Private RDS datasource | Resource group VPC/whitelist/SG pass connectivity |
| D15 | RDS user lacks `SELECT` | Auth failure; do not "fix" by widening SGs |
| D16 | MaxCompute account lacks `INSERT` | Engine permission failure; fix engine IAM |
| D17 | Data Integration dirty rows | Alerts/fails at threshold instead of silent drops |
| D18 | Data Quality strong rule fails | Publish blocked per configured policy |
| D19 | Weak drift rule fails | Alerts while behavior follows rule policy |
| D20 | Resource group lacks CUs | Task waits for resources and triggers alert |
| D21 | MaxCompute quota exhausted | Engine queues/fails separately from scheduler queue |
| D22 | Backfill lacks permission on intermediate task | Can turn into dry-run; never treat as valid output |
| D23 | Datasource in another VPC | Requires routing/CEN/VPN and whitelists on both ends |
| D24 | Dev→prod schema mismatch at cutover | Smoke tests/approvals catch prior to publish |
| D25 | Task succeeds with 0 output rows | Caught by quality/freshness checks |
| D26 | Late RDS source updates | CDC/watermarks/backfills keep partitions accurate |
| D27 | `ads_publish` late vs. 08:00 SLA | Intelligent Baseline alerts the right owner |
| D28 | SQL rollback performed | Version reverted and already-written data reconciled |
| D29 | Backfill overlaps daily run on same partition | Guarded by locks/staging/concurrency controls |
| D30 | Scaling scheduled sync jobs 10× | CU/network/DB impact stays within budget and SLA |

**Acceptance evidence:** task ID, instance ID, business date, scheduled time, actual start/end, runtime version, datasource type, resource group, SQL/quality outputs, errors, retries, downstream status, and cost—never merely a screenshot of green nodes.

## 28. Troubleshooting: From Scheduler Errors to Data Bugs

| Symptom | Likely Fault Layer | What to Check |
|---|---|---|
| Task spawns no instances | Undeployed, scheduling disabled, effective dates | Workflow release and scheduling settings |
| Instance stuck Pending | Pre-schedule time or unfinished upstreams | Instance DAG, dependency mappings |
| Task Waiting for resources | Serverless resource group out of CUs or engine quota | Resource group metrics, engine queues |
| Data Integration connect timeout | VPC/vSwitch/routing/SG/RDS whitelist | Test connectivity from the exact resource group |
| MySQL `Access denied` | DB password or SQL grants | Datasource authentication |
| MaxCompute permission denied | Engine project/table policy | Execution identity and roles |
| SQL `Table not found` | Wrong project/schema/partition or deploy mapping | Environment/project/table bindings |
| SQL runs on wrong partition | Used scheduled time instead of business date | Parameter preview for `$bizdate`/`${pt}` |
| SQL succeeds with 0 rows | Bad filter, empty/late source, wrong `ds` | Source counts, lineage, freshness |
| Downstream runs before data ready | Missing/bad dependency or external data lacks readiness gate | DAG, manifests/quality markers |
| Quality blocked | Strong rules breached threshold | Rule details, input data, exceptions |
| Quality alert missed on-call | Missing subscriptions/channels | Monitoring rules, channels, owners |
| Backfill targets wrong day | Misconfigured business date/parameter mapping | Preview instance parameters before submitting |
| Backfill partially missing | Missing intermediate permissions, dry-runs, or crashes | Backfill Instance DAG and operation rights |
| Dashboard slow despite task success | Hologres serving/indexes/queries/caching | Serving engine and publish/swap steps |
| Cost jumps | Backfills/duplicates, DataWorks CUs, MaxCompute scans | Billing breakdown and resource metrics |

### 28.1. Ordered Investigation Runbook

1. **Log incident context:** UTC timestamp, Region/workspace, workflow/node/instance ID, business date, on-call owner, and SLA.
2. **Assess consumer impact:** which consumers/deadlines are affected, and can safe prior snapshots serve meanwhile?
3. **Check deploy/schedule:** is the latest version deployed with scheduling active and valid dates/timezones?
4. **Open Instance DAG:** identify blocking upstreams, dry-runs, or broken previous-cycle mappings.
5. **Separate resource waits from engine errors:** DataWorks serverless CU group vs. MaxCompute/RDS/Hologres.
6. **Read logs:** error codes, credentials/permissions, VPC/network, datasource schemas, bad rows.
7. **Verify business date/partitions** from resolved instance parameters—never infer from actual start time.
8. **Check Data Quality and freshness:** did `Success` write valid data under active strong/weak rules?
9. **Pick the smallest safe action:** rerun the exact instance, fix source, scale groups, targeted backfill, or roll back deploy.
10. **Check idempotency/destination conflicts** before rerunning; isolate backfills from daily pipelines.
11. **Reconcile outputs and recover downstreams**, confirming dashboards display the new dataset.
12. Record root cause, evidence, fix, owner, and missing alerts/contracts.

**Never** solve every failure by clicking **Rerun all downstream**. Doing so can duplicate writes, burn massive CUs, overload RDS, or desynchronize systems.

## 29. Idempotency, Checkpoints, and Partitioning: Prerequisites for Safe Reruns

Workflow schedulers do not guarantee **exactly-once data effects** across multiple independent engines and queues.

### 29.1. Three Idempotency Tiers

| Tier | Example | Scope |
|---|---|---|
| **Input ingestion** | Deduplicate by source offset/PK/CDC sequence | Prevents ingesting the same event twice |
| **Transform** | `INSERT OVERWRITE PARTITION ds=${pt}` or deterministic key upserts | Prevents reruns appending duplicate rows |
| **Serving/publish** | Staging table + validated version + atomic swap/conditional upsert | Prevents dashboards seeing half-written tables |

A pipeline can be idempotent in MaxCompute DWS yet **non-idempotent in Hologres publishing** if the exporter simply runs `INSERT INTO ads_sales` on every retry. Verify **every node**, not just the DAG.

### 29.2. Checkpoints and Watermarks

When RDS emits CDC:

- **Checkpoint/LSN/binlog position** marks what was read, not necessarily what committed at every target.
- **Watermark** marks the event/update-time boundary considered processed; late events need explicit rules.
- DataWorks T+1 **business date** scopes target partitions, not streaming engine checkpoints.

When responses drop after target writes, replay idempotently by **source primary key + event/change sequence**. Never ack source messages before confirming durable output and checkpoints per supported semantics.

### 29.3. Pre- and Post-Rerun Reconciliation

~~~text
For each business date partition:
  source_row_count / source_watermark
  ods_row_count / duplicate_count
  dwd_row_count / null_key_count
  dws_total_amount / reconciliation_delta
  quality_rules_status
  ads_published_version + timestamp

Mark "restored" only after both data and dashboards pass checks.
~~~

## 30. Security, Permissions, and Governance in DataWorks

DataWorks orchestration spans multiple systems holding sensitive data. Enforce **least privilege at every layer**:

| Layer | Permissions to Govern | Example |
|---|---|---|
| Alibaba Cloud RAM | Access to DataWorks, resource groups, engine APIs | Developers edit dev nodes only |
| DataWorks workspace | Member/Develop/Workspace Admin/Deploy/Operation permissions | Operators rerun without editing SQL if policy requires |
| Data source identity | Scoped accounts connecting to RDS/OSS/Hologres | Read-only RDS account for ingestion |
| MaxCompute project/table | SQL execution and `SELECT`/`INSERT` privileges | DWD job writes only its target table/partitions |
| Network VPC/SG | Reachable private source endpoints | Never open RDS `0.0.0.0/0` publicly |
| Secrets/KMS | Credential storage/rotation/decryption | Never print SQL passwords in logs |
| Data Quality | Strong/weak rules, disable/modify rights | Restrict who can disable blocking gates |
| Production operations | Rerun/backfill/freeze/kill/instance management | Requires tickets/approvals and auditing |
| Data consumers | Column/row access, masking, retention, classification | BI blocked from raw PII |

### 30.1. Separating Develop, Deploy, and Operate

Recommended model:

- **Developer:** reads metadata, edits dev nodes, tests with synthetic data.
- **Reviewer:** reviews SQL, dependencies, schedules, Data Quality, and cost impact.
- **Release manager:** deploys to production and rolls back code/configs per authorization.
- **Data operator:** monitors Operation Center and executes runbook reruns/backfills on call.
- **Data owner/DBA:** manages RDS source grants, data contracts, and quality invariants.
- **Security/FinOps:** audits role policies, network/secrets, and billing.

Never use the root account for development or operations. If a task fails missing `SELECT`, grant `SELECT` on that exact table rather than attaching `AliyunDataWorksFullAccess` or service-wide admin.

### 30.2. Managing Personal Data

Syncing `orders` can expose customer emails, phones, and shipping addresses; enforce **data minimization** in Data Integration mappings, masking/tokenization, retention policies, access audits, and data residency rules. Logs must never capture raw connection strings, tokens, signed OSS URLs, or sensitive SQL literals.

### 30.3. Preventing SQL Injection via Dynamic Parameters

DataWorks parameter substitution typically performs **textual substitution**. Passing untrusted inputs directly into `${param}` inside SQL creates injection vulnerabilities. Accept only **strictly validated date formats** (`yyyymmdd`), allowlisted identifiers, or parameterized APIs where engines support them. Never let public webhooks feed arbitrary SQL or partition names.

### 30.4. Auditing and Lineage

Document **node owner, input/output datasets, data classification, schema version, SLA, code version, request/instance IDs, and change tickets**. DataWorks offers metadata/lineage features depending on edition; auto-parsed lineage alone does not prove complete data governance. Periodically reconcile datasource catalogs against active tables.

## 31. Performance: Avoiding Bottlenecks in Schedules, Dependencies, and Compute

A workflow slows down for at least four reasons:

1. **Slow upstream gate:** Node A hasn't finished, holding Node B back.
2. **Scheduler/resource group wait:** DataWorks lacks CUs/scheduling slots.
3. **Slow engine compute:** MaxCompute SQL scans too much, skews joins, or misses partition pruning.
4. **Slow external datasource:** RDS queries, OSS APIs, or read-only replica lag.

| Bottleneck | Remedy | Avoid |
|---|---|---|
| All syncs start at 02:00 | Stagger schedules, prioritize critical path | Unlimited resource scaling |
| RDS hits 100% CPU during Data Integration | Incremental syncs, source indexes, approved read replicas | Raising sync parallelism |
| MaxCompute scans entire tables | `ds` partition pruning, optimize SQL | Adding DataWorks scheduler CUs to "fix" SQL |
| DWS depends on excessive nodes | Split domains, drop false edges, use readiness markers | Dropping genuine dependencies |
| Downstream blocked on quality failure | Fix rules/data, prevent bad publish | Disabling strong rules unaudited |
| Multi-day backfills saturate resources | Batch dates, cap concurrency, run off-peak | Launching 365 days in parallel |
| Hologres publish slow | Tune indexes/distribution keys/serving queries | Optimizing unrelated upstreams |

### 31.1. Optimizing the Critical Path

Use Operation Center DAG durations to locate critical-path nodes. If DWD takes 3 hours while OSS readiness takes 4 hours, optimizing DWD down to 2 hours may not move the publish time. Prioritize tasks with **minimal slack** impacting the SLA.

### 31.2. Avoiding False Parallelism

Run nodes in parallel only when truly independent. Two nodes concurrently overwriting the same partition or mutating the same table create race conditions. Separate staging tables or use versioned partitions/swaps rather than trading correctness for speed.

## 32. FinOps: DataWorks, Resource Groups, and Data Engines Bill Separately

DataWorks **serverless resource group billing** docs updated October 13, 2026 detail charges including **resource usage CUs** and **task scheduling fees** for published periodic tasks. MaxCompute, Hologres, RDS, and OSS bill separately on top of DataWorks.

~~~text
Data platform cost ≈
    DataWorks edition / features where applicable
  + DataWorks serverless resource group CU usage or subscription
  + periodic task scheduling fees for scheduled production nodes
  + MaxCompute SQL compute + storage
  + Hologres instance / query / storage
  + RDS source instance + read traffic
  + OSS storage / requests / transfer
  + cross-AZ/Region network and NAT where incurred
  + auxiliary monitoring/logging/data-quality/ETL
  + wasted retries / duplicate runs / large backfills
~~~

**This is a cost component model, not a price quote.** Billing methods, DataWorks editions, Regions, and runtimes shape total spend. Consult Cost Management/Billing Console and current pricing docs.

### 32.1. Illustrative Peak CU Estimate

Suppose 12 concurrent batch sync tasks average **2 DataWorks CUs** each, alongside 4 scheduler/validation tasks using **1 CU**:

\[
12\times 2+4\times1=28\ \text{concurrent CUs (estimated)}.
\]

If the resource group caps at 16 CUs during that window, tasks **queue/wait** depending on slot mechanics, risking the SLA. Never treat 28 as a universal quota since CU consumption varies by node type, engine, and edition. Staggering six sync tasks followed by the other six lowers peak CUs—verify against the critical path afterward.

### 32.2. Node Count Affects Scheduling Fees

Workflows split into hundreds of tiny periodic nodes spawn massive daily task instances; depending on pricing, **scheduling fees** apply per task/instance rather than once per workflow. Consolidate trivial sequential steps where observability remains intact instead of splitting every `SELECT` into its own DAG node.

### 32.3. Cost of a 90-Day Backfill

A daily DWS query runs once per day; a 90-business-date backfill triggers **90× compute or more** when upstream/downstream chains rerun together. Before triggering, estimate instance counts, MaxCompute scan bytes/CUs, DataWorks CUs, and Hologres/OSS rewrite costs. Enforce concurrency caps and budget alerts.

## 33. High Availability, Recovery, and Data Preservation

### 33.1. Orchestration Does Not Replace Backups

Operation Center can rerun workflows, yet cannot restore a **lost RDS source** without backups/PITR. MaxCompute partitions can be overwritten erroneously, Hologres serving tables dropped, and OSS objects expired. Maintain engine-specific backup/restore policies and data RPO/RTO targets.

### 33.2. When a Region or Engine Experiences an Outage

If the Region hosting DataWorks/MaxCompute fails, workflows will not auto-failover to another Region on their own. Plan:

- Data residency rules and whether apps keep serving stale snapshots temporarily.
- Cross-Region backups/exports per policy and product support.
- Pre-provisioned DR workflows, compute, and datasources in the target Region—not just exported task names.
- Verified RAM permissions, VPC connectivity, target endpoints, triggers, and data quality rules.
- Checkpointed, idempotent partition replay for missing windows.

### 33.3. Recovery Chain

~~~text
Restore RDS/OSS sources
   → verify snapshots/checkpoints
   → backfill ODS for exact business dates
   → rerun DWD/DWS idempotently
   → pass Data Quality gates
   → publish new ADS/Hologres version
   → reconcile dashboards and record actual RPO/RTO
~~~

### 33.4. Separating "Data Freshness SLA" from "Dashboard Uptime SLA"

A dashboard can still serve yesterday's snapshot with HTTP 200 while today's pipeline is broken—**service available yet data stale**. Track a **data freshness indicator** displaying exact business dates rather than relying on HTTP 200 or BI query success.

## 34. Case Study: Retail Enterprise T+1 Revenue Reporting

**Hypothetical context:** a platform processes 2 million orders/month in RDS MySQL, runs apps on ECS/ACK, stores media/invoices on OSS, and processes events via Function Compute. BI needs daily revenue, order counts, and refund rates ready before **08:00 Vietnam time**. MaxCompute serves ODS/DWD/DWS; Hologres serves dashboards.

### 34.1. Data Contract

| Dataset | Grain | Primary/Business Key | Freshness SLA | Owner |
|---|---|---|---|---|
| RDS `orders` | One row / order state | `order_id`, `updated_at` | Source operational SLA | App/DBA |
| ODS `orders_snapshot` | Snapshot `ds` | `order_id`, `ds` | 03:00 | Ingestion |
| DWD `orders_clean` | One order / partition | `order_id`, `ds` | 04:30 | Data engineering |
| DWS `sales_daily` | One day × reporting dimensions | `ds`, store/channel | 06:00 | Analytics |
| ADS/Hologres `sales_dashboard` | Daily data mart | `ds`, dimensions | **08:00** | BI/data owner |

The contract also defines timezones, currency, nullability, late updates/refunds, retention, and quality rules. **`DWS amount = PAID status`** does not automatically equal net cash received; finance/data owners must approve metric formulas.

### 34.2. Flow and Schedule

~~~mermaid
flowchart TD
    START["02:00 — start_daily"] --> RDS["02:00+ — sync RDS orders"]
    START --> OSS["Readiness — OSS manifest"]
    RDS --> ODS["ODS snapshot ds=$bizdate"]
    ODS --> DWD["DWD dedup + valid amount"]
    OSS --> DWD
    DWD --> DWS["DWS daily sales"]
    DWS --> Q["Data Quality strong rules"]
    Q --> PUB["Publish Hologres version"]
    PUB --> BI["08:00 — BI dashboard SLA"]
~~~

### 34.3. Failure-Handling Design

- If **RDS sync** fails, block DWD/DWS from running against stale snapshots to fake completion; fire SLA alerts.
- If **ODS contains duplicate orders**, DWD deduplicates by source sequence and checks business keys.
- If **quality rules fail**, retain the last verified Hologres snapshot, flag the dashboard *stale*, and block bad partitions.
- If the **DataWorks resource group waits for CUs**, pause non-critical syncs, stagger jobs, and scale per approval—never raise concurrency against an overloaded RDS.
- If **backfilling after a logic fix**, run targeted dates with `INSERT OVERWRITE PARTITION` and reconcile before publishing.
- If **Hologres publish** crashes mid-run, use staging/versioned publishing or engine-supported transactions so dashboards never read partial data.

### 34.4. Controls and Acceptance

Business date `20261128` is considered complete only when:

1. ODS watermarks/row counts satisfy snapshot policies.
2. DWD quality passes: zero null keys, zero duplicates, valid amounts.
3. DWS amount/count reconciliations pass tolerance.
4. Hologres ADS version `20261128` is published and BI queries the right version.
5. Operation Center instances succeeded with no fake dry-run downstreams.
6. Dashboards display both **data business date** and last-updated timestamp.
7. The 08:00 SLA is measured, triggering a postmortem if breached even if the run eventually finishes.

### 34.5. Scheduling by Critical Path

With an 08:00 deadline and a 4-hour p95 critical path, start early enough to absorb retries, source delays, and quality gates. Never schedule at 04:00 simply because average runtime is 4 hours—tail latency will regularly miss the SLA.

## 35. Production Deployment Checklist

- [ ] Verified workspace Region/mode (new vs. legacy Data Studio), owners, and release process.
- [ ] Cycle-free DAG, clear node names, accurate same/previous/cross-cycle dependencies.
- [ ] Distinguished scheduled task definitions, recurring instances, manual instances, and backfill instances.
- [ ] Zero-Load Nodes used strictly for control; external readiness validated explicitly.
- [ ] `pt=$bizdate`/`$cyctime` parameters previewed cleanly for both T+1 and backfills.
- [ ] SQL writes to **exact partitions** with idempotent reruns and late-data handling.
- [ ] Data Integration type mappings, snapshot/CDC consistency, dirty-data caps, and row-count checks verified.
- [ ] Resource groups match workspace-supported models; VPC/vSwitch/whitelist verified across both dev and prod.
- [ ] Least-privilege RAM roles and DB accounts, TLS, secret rotation, and auditing active.
- [ ] MaxCompute/Hologres SQL grants, partition pruning, and cost estimates validated.
- [ ] Data Quality rules bound to actual source nodes/partitions with tested Strong/Weak semantics.
- [ ] Task code and schedules committed and **deployed**; Operation Center running the latest version.
- [ ] Deadline SLAs / Intelligent Baselines, alerts, and owner escalation paths active.
- [ ] Runbooks classify network, dependency, resource-wait, engine SQL, quality, and backfill errors.
- [ ] Rerun/backfill policies enforce window/concurrency caps without duplicate writes or overlapping partitions.
- [ ] Staging/snapshot/atomic publishing and dashboard rollbacks tested.
- [ ] Data freshness and quality metrics surfaced independently of task exit status.
- [ ] DataWorks scheduling/CU, MaxCompute, RDS, OSS, Hologres, and network costs budgeted with alerts.
- [ ] Backup/DR, retention, restore drills, and data residency aligned to policy.

## 36. Mistakes to Avoid

| Mistake | Consequence | Right Approach |
|---|---|---|
| "DataWorks replaces MaxCompute and RDS" | Misallocated execution and billing | DataWorks orchestrates; data engines execute and store |
| "Drawing DAG arrows guarantees valid data" | Upstream succeeds with missing source rows | Add quality and freshness validation |
| "A node in Data Studio auto-runs in prod" | No periodic instances created | Commit + deploy + enable scheduling |
| "Scheduled time equals actual execution time" | Wrong T+1 partitions on delays | Use instance scheduled time / business date |
| "`$bizdate` and `$cyctime` are identical" | Off-by-one-day bugs | Distinguish T-1 business date from schedule time |
| "Use `CURRENT_DATE()` during backfills" | Writes historical data into today's partition | Parameterize by backfill business date |
| "Editing dev SQL updates production" | Production keeps running old code | Verify deployed versions in Operation Center |
| "New Data Studio and legacy UI share buttons" | Wrong menus and workflows | Verify Data Studio version first |
| "Zero-Load Node confirms OSS files are ready" | Downstream reads missing inputs | Add manifests, checkpoints, or validation nodes |
| "Weekly dry-run Success means fresh data" | Reports serve stale numbers | Separate no-ops from data-producing nodes |
| "Wiring dependencies to real-time feeds tracks freshness" | Scheduler lacks matching instances | Check readiness/sync checkpoints explicitly |
| "Some hourly nodes finishing suffices for daily" | Daily aggregates drop hours | Configure exact cross-cycle instance mappings |
| "Dev resource group works so prod will work" | Prod sync times out | Test both dev and prod VPCs/whitelists/groups |
| "DataWorks RAM role grants RDS/MaxCompute reads" | Engine SQL/DB access denied | Grant data permissions at each engine/source |
| "Adding scheduling CUs fixes slow SQL" | MaxCompute still scans full tables | Tune queries/partitions in the compute engine |
| "Task Success equals Data Quality Pass" | Broken dashboards | Add DQC rules and reconciliation |
| "Creating a Strong rule auto-enables blocking" | Downstream still runs on bad data | Bind monitor/node/partition and blocking policy |
| "Backfilling a whole year in parallel is harmless" | Overloads RDS/engines and spikes bills | Batch windows with concurrency/budget caps |
| "Reruns are always safe because DAGs are deterministic" | Appends duplicates or corrupts overwrites | Design idempotent outputs, checkpoints, locks |
| "Dashboard HTTP 200 meets SLA" | Website works while serving stale data | Track business-date data freshness SLAs |
| "AI Intelligent Monitoring auto-fixes everything" | Bypasses runbooks and approvals | Review recommendations and approve O&M actions |
| "Serverless means pay only during queries" | Overlooks scheduling fees/CUs and engine bills | Track FinOps end-to-end across all layers |

## 37. Self-Check Questions

**1. How does DataWorks differ from MaxCompute?** DataWorks primarily handles development, integration, orchestration, operations, and governance; MaxCompute is the distributed SQL/data warehouse storage and compute engine.

**2. Is a workflow containing cycle `A → B → A` valid?** No—DAGs prohibit directed cycles.

**3. How do a node and an instance differ?** A node is the code/schedule definition; an instance is one execution tied to a specific date/time and state.

**4. Why is `start` often a Zero-Load Node?** It anchors dependencies and schedules without running data transformations.

**5. Does a Zero-Load Node reporting Success prove OSS files exist?** No; validate real sources separately.

**6. How does a scheduled workflow differ from a standalone node for scheduling in new Data Studio?** Workflow nodes can share centralized workflow-level schedules; standalone nodes configure schedules individually.

**7. When should you use `SUB_PROCESS`?** When reusing an isolated sub-workflow without external dependencies invoked passively by a parent workflow.

**8. What does `same-cycle` dependency mean?** Downstream period D waits for the matching upstream instance in period D.

**9. When is `previous-cycle` used?** When period D logic genuinely depends on period D-1 outputs, such as cumulative balances.

**10. What must be verified for hourly → daily dependencies?** Mapping all hourly instances to the daily business window plus dry-run/no-op behavior.

**11. On November 29, 2026 at 02:00, what is `$bizdate` for a T+1 job?** `20261128`.

**12. In that same run, what is `$cyctime`?** `20261129020000` per the configured schedule.

**13. If that job actually starts at 04:00, does `$cyctime` change?** No; it remains the instance's scheduled time.

**14. How is `pt=$bizdate` referenced inside SQL?** Declare the parameter in Scheduling Settings, then reference `${pt}` in SQL.

**15. Which partition does a backfill for business date `20261125` write?** `ds=20261125` via `${pt}`; always verify with preview.

**16. Why use `INSERT OVERWRITE PARTITION` when rerunning daily aggregates?** To avoid appending duplicate rows into that partition—paired with source completeness checks and staging.

**17. Why is `COUNT(*) > 0` insufficient for data quality?** Rows can still contain duplicates, nulls, invalid amounts, or mismatched totals.

**18. How do Strong and Weak quality rules differ?** Strong rules can block downstream execution per policy; Weak rules alert while allowing execution to continue.

**19. What do you check first when private RDS sync times out?** Resource group network binding, VPC/vSwitches/SGs/routing/whitelists, and private endpoints.

**20. Does a DataWorks workspace role grant MaxCompute `INSERT` automatically?** No; engine table/project permissions are separate.

**21. Why can a DataWorks task sit Waiting for resources even when MaxCompute is idle?** DataWorks scheduler/resource group CUs may be saturated independently of SQL engine compute.

**22. Does committing code update production runs automatically?** No; you must deploy the workflow release.

**23. What problem does Operation Center solve?** Monitoring task/instance DAGs and logs, diagnosing failures, running controlled reruns/backfills, and managing alerts.

**24. When tasks report Success yet dashboards are wrong, what do you check?** Partitions/parameters, Data Quality, reconciliation, published versions, and freshness.

**25. Why might a backfill turn an intermediate task into a dry-run?** Often due to missing operation permissions per backfill rules; inspect permissions and the instance graph.

**26. Should you click Rerun all downstream after every failure?** No; bound the scope, check idempotency, and guard DB load/costs.

**27. For a 3-branch DAG, what dictates SLA duration?** The longest critical path plus resource waits, quality checks, and publishing.

**28. Does Intelligent Monitoring auto-apply every fix?** No; per docs, human confirmation of O&M actions is required.

**29. When late source data updates past orders, what must happen?** Apply watermark/CDC/late-data policies and backfill target partitions per contract.

**30. What items can appear on a DataWorks-centered bill?** Edition/feature fees, scheduling fees, serverless resource group CUs, plus separate engine compute/storage/network costs.

## 38. Official Documentation and References

References below align with **Alibaba Cloud DataWorks documentation published/updated in 2026**. Edition capabilities, new vs. legacy Studio menus, node types, and quotas/billing vary by Region and account; verify before deployment.

1. [DataWorks – Scheduled workflow orchestration](https://www.alibabacloud.com/help/en/dataworks/user-guide/workflow) – new workflows, DAG canvas, `SUB_PROCESS`, Zero-Load Nodes; updated 21/09/2026.
2. [DataWorks – Node development in Data Studio](https://www.alibabacloud.com/help/en/dataworks/user-guide/node-development-of-data-studio/) – creating scheduled nodes, node types, workflow vs. standalone.
3. [DataWorks – Configure node scheduling](https://www.alibabacloud.com/help/en/dataworks/user-guide/node-scheduling/) – scheduling times, dependencies, runtime policies, parameters; updated 23/10/2026.
4. [DataWorks – Scheduling times and cycles](https://www.alibabacloud.com/help/en/dataworks/user-guide/detailed-description-of-scheduling-cycle-of-data-studio) – recurring instances, weekly/monthly dry-runs, cross-cycle.
5. [DataWorks – Scheduling dependency guide](https://www.alibabacloud.com/help/en/dataworks/user-guide/scheduling-dependency-configuration-guide-new) – same/previous cycle, dependency behavior, and lineage.
6. [DataWorks – Zero-Load Nodes](https://www.alibabacloud.com/help/en/dataworks/user-guide/create-and-use-a-zero-load-node) – scheduler controls, no-ops, workflow start.
7. [DataWorks – Scheduling settings](https://www.alibabacloud.com/help/en/dataworks/user-guide/configure-scheduling-settings) – enabling scheduling, default resource/rerun policies.
8. [DataWorks – Scheduling parameter formats](https://www.alibabacloud.com/help/en/dataworks/user-guide/supported-formats-for-scheduling-parameters) – `$bizdate`, `$cyctime`, `${...}`, `$[...]`; updated 2026.
9. [DataWorks – Configure and use scheduling parameters](https://www.alibabacloud.com/help/en/dataworks/user-guide/configure-and-use-scheduling-parameters) – declaring parameters, SQL placeholders, smoke tests.
10. [DataWorks – Scheduling parameter FAQ](https://www.alibabacloud.com/help/en/dataworks/scheduling-parameters) – runtime delays/backfills/date boundaries.
11. [DataWorks – Data Integration overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-integration-overview) – batch/real-time sync and lifecycle.
12. [DataWorks – Batch synchronization FAQ](https://www.alibabacloud.com/help/en/dataworks/batch-synchronization) – networking, whitelists, dirty data, task failure/concurrency.
13. [DataWorks – Serverless resource groups](https://www.alibabacloud.com/help/en/dataworks/user-guide/resource-group-management) – new resource model and legacy migration.
14. [DataWorks – Create and use serverless resource group](https://www.alibabacloud.com/help/en/dataworks/user-guide/adding-and-using-serverless-resource-groups) – CUs, VPC/network, workspace binding.
15. [DataWorks – Network connectivity solutions](https://www.alibabacloud.com/help/en/dataworks/user-guide/network-connectivity-scheme) – resource group ↔ datasource private networking.
16. [DataWorks – Data Quality](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-quality/) – templates, rules, monitors, Strong/Weak blocking.
17. [DataWorks – Configure quality monitoring rules](https://www.alibabacloud.com/help/en/dataworks/user-guide/monitoring-rules) – table/column rules, scopes, alerts.
18. [DataWorks – Quality monitoring node](https://www.alibabacloud.com/help/en/dataworks/user-guide/quality-monitoring) – embedding quality checks into data workflows.
19. [DataWorks – Operation Center overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/overview-of-operation-center) – auto/manual/real-time instances and diagnostics.
20. [DataWorks – Backfill data instances](https://www.alibabacloud.com/help/en/dataworks/user-guide/backfill-data-for-an-auto-triggered-node-and-view-data-backfill-instances-of-the-node) – business-date backfills, permissions, dry-runs; updated 29/10/2026.
21. [DataWorks – Task monitoring](https://www.alibabacloud.com/help/en/dataworks/user-guide/monitor/) – intelligent baselines, global/custom monitoring rules.
22. [DataWorks – Intelligent Monitoring](https://www.alibabacloud.com/help/en/dataworks/user-guide/intelligent-duty) – AI diagnostics and work items requiring human confirmation for O&M actions; updated 26/10/2026.
23. [DataWorks – Serverless resource group billing](https://www.alibabacloud.com/help/en/dataworks/new-resource-group-overview) – CU pricing concepts, scheduling fees; updated 13/10/2026.
24. [DataWorks – Batch operations and release](https://www.alibabacloud.com/help/en/dataworks/user-guide/perform-operations-on-multiple-dataworks-objects-at-a-time) – commit vs. production deployment and rights.
25. [DataWorks – Data Quality rule configuration](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-quality) – scope, datasource types, and rule associations.

**Summary:** DataWorks turns **sync → cleanse → aggregate → quality check → publish** into a structured DAG with **schedules, dependencies, tracked runs, business-date parameters, owners, alerts, and recovery**. Success means more than green nodes in Operation Center: you must prove **accurate business-date partitions, source completeness, data quality, SLA adherence, and consumer-ready data**. Combine RAM/engine permissions, VPC resource groups, idempotent writes, safe backfills, and FinOps to run reliable data workflows on Alibaba Cloud.
