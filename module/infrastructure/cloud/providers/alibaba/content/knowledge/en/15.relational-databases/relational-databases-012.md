# Resource scaling and database configuration changes on Alibaba Cloud

## 1. Context and learning objectives

As learner traffic on the platform grows, **Spring Boot** APIs may suffer timeouts when querying course data, slow report generation, exhausted database connection limits, or nearly full database disks. Various responses exist: upgrading CPU/RAM on the existing instance, expanding storage capacity, adding read-only instances to offload queries, changing disk types, tuning parameters, or adopting a distributed architecture.

**Not every symptom of slowness can be solved by upgrading specifications.** If SQL queries lack indexes, transactions hold locks too long, or HikariCP opens too many connections, adding vCPUs may simply raise the monthly bill while latency stays bad. Conversely, if the database genuinely runs out of CPU, memory, or IOPS during peak hours, tuning code without adding physical capacity may fail to meet SLOs.

This lesson belongs to the **Relational Databases** chapter of **CLOUD_PROVIDERS_ALIBABA**, covering how to build and run applications on Alibaba Cloud spanning RAM/VPC/ECS/OSS, RDS, containers, serverless, event integration, security, scaling, monitoring, and cost control. It focuses on **ApsaraDB RDS for MySQL**, while distinguishing rules specific to **RDS for PostgreSQL** and **PolarDB for MySQL** so one rule is never blindly applied across engines or editions.

After this lesson, learners will be able to:

1. Diagnose CPU, RAM, IOPS, storage, connections, and queries before scaling.
2. Compare **vertical scaling**, **storage expansion**, **read scaling**, and distributed architectures.
3. Choose appropriate instance types, editions, storage types, and switchover windows.
4. Scale RDS MySQL/PostgreSQL safely, understanding downtime and endpoint impacts.
5. Understand read-only instances, **database proxies**, replication lag, and read-after-write consistency.
6. Distinguish changing **instance specifications** from modifying **database engine parameters**.
7. Evaluate DAS auto scaling, automatic storage expansion, and serverless/PolarDB limits.
8. Prepare backups/PITR, runbooks, rollbacks, RAM/IAM controls, and Spring Boot reconnection logic.
9. Estimate budgets and practice configuration changes in a controlled test environment.

## 2. Identifying bottlenecks before upgrading specifications

### 2.1. Resources governing performance

| Resource or metric | Symptoms when saturated | Does upgrading specs help? | How to verify |
| --- | --- | --- | --- |
| **CPU utilization** | Query p95 rises; sustained high CPU | Yes, if CPU is genuinely the bottleneck | CPU, execution time, slow SQL |
| **Available memory / buffer pool** | Page cache misses; disk reads climb | Possibly; inspect SQL and working set | Memory, InnoDB buffer pool, page reads |
| **Disk IOPS / throughput / latency** | Reads/writes slow down while CPU has headroom | May need higher storage type/PL | IOPS, read/write latency, disk queue |
| **Storage used/free** | Writes fail; disk-full warnings | Requires capacity expansion, cleanup | GiB used/free, binlogs, temp files |
| **Active/max connections** | `Too many connections` / connection acquire timeouts | Possibly, though pool tuning is often needed | Connections, Hikari waits, leaks |
| **Lock waits / deadlocks** | Slow transactions, frequent deadlocks | Not a primary solution | Lock graph, transaction scope, SQL |
| **Replication delay** | Replicas return stale data | Adding replicas can worsen lag | Replica delay, long transactions |
| **Network RTT / packet loss** | App timeouts despite healthy DB | Usually no | VPC, zones, DNS, TLS, network metrics |
| **Application retry storms** | DB load surges during transient glitches | No; enforce backoff and retry caps | Logs, tracing, per-request retries |

For example: MySQL CPU sits at 25%, disk IOPS hits its ceiling, and `SELECT` query latency spikes. Upgrading from 4 to 8 vCPUs may help little; inspect **ESSD performance levels, execution plans, indexes, and redundant reads** instead.

### 2.2. Distinguishing types of “resource exhaustion”

~~~mermaid
flowchart TD
    A["API latency / errors rise"] --> B{"Sustained high DB CPU?"}
    B -->|"Yes"| C["Slow SQL, indexes, locks, CPU saturation"]
    B -->|"No"| D{"High disk IOPS/latency or storage nearly full?"}
    D -->|"Yes"| E["Storage type, IOPS, binlogs, capacity"]
    D -->|"No"| F{"High connections / lock waits?"}
    F -->|"Yes"| G["Hikari pool, transactions, max_connections"]
    F -->|"No"| H["Network, application, downstream, cache"]
    C --> I["Optimize workload + choose right scaling path"]
    E --> I
    G --> I
    H --> I
~~~

The objective is forming a **measurable hypothesis** before clicking Change Specifications. If failures stem from a query running full table scans over hundreds of millions of rows, adding replicas merely multiplies the machines running inefficient queries.

### 2.3. Baseline metrics to capture beforehand

Before every change, record at least one representative load cycle:

- Hourly p50/p95 and peak CPU utilization.
- Memory utilization, buffer pool hit efficiency, and page reads.
- Disk used/free and **daily growth rate (GiB/day)**.
- Disk read/write IOPS, throughput, latency, and queue depth.
- Active/max connections and new connections per second.
- Query QPS/TPS, slow SQL counts, and p95/p99 SQL latency.
- Lock waits, deadlocks, and long-running transactions.
- Replica delay, network RTT, and failover events.
- Spring Boot request p95/p99, HTTP 5xx, Hikari waits, and GC pauses.
- Current spend and remaining budget.

Metrics can be inspected through **RDS Monitoring, Database Autonomy Service (DAS), CloudMonitor, Performance Insight/SQL Insight**, and application APM depending on edition/tier. Screen names may vary by region and console version.

### 2.4. Estimating capacity from growth

Illustrative calculation:

~~~text
Current used space:       180 GiB
Average daily growth:       4 GiB/day
Projected peak growth:      6 GiB/day
Required free headroom:    25% of capacity
Current provisioned space: 250 GiB

After 20 days at 6 GiB/day:
  used = 180 + 6 × 20 = 300 GiB
=> Exceeds 250 GiB if not scaled.

To keep usage <= 75% of disk on day 20:
  capacity >= 300 / 0.75 = 400 GiB.
~~~

This is strictly a **capacity model**. You must also account for binary logs, temporary tables, index rebuilds, transaction logs, and engine-specific backup behavior. Never treat 25% as an official Alibaba Cloud threshold.

## 3. Four database scaling directions

### 3.1. Vertical scaling (scale up/down)

Changing the instance type to add or remove **vCPUs, memory, and connection/I/O limits** within supported product tiers.

- **Scale up:** when CPU, memory, or connection capacity is genuinely constrained.
- **Scale down:** after traffic peaks or after optimizations lower demand; verify headroom and restart/switchover effects.
- **Pros:** requires no data sharding, endpoints generally remain unchanged, minimal schema disruption.
- **Cons:** instance-type ceiling exists, higher recurring cost, potential transient disconnects, does not fix bad queries or lock contention.

### 3.2. Storage expansion and storage-type changes

Adding GiB, upgrading disk tiers (e.g., Standard SSD to **Enterprise SSD / ESSD** where supported), and selecting an **ESSD PL** matching IOPS/throughput needs.

- **Capacity** and **performance** are distinct: 1 TiB does not automatically imply unlimited IOPS.
- Storage can often be scaled independently of CPU/RAM in supported configurations.
- Shrinking storage (scale-in) is far more restricted than expansion; do not assume symmetry.
- Account for active snapshots, storage types, and network/switchover effects.

### 3.3. Scaling out with read-only instances

For read-heavy workloads, adding **read-only instances** and routing `SELECT` traffic offloads the primary. Keep in mind:

- Read-only nodes are not HA secondary/standby nodes.
- **`INSERT`/`UPDATE`/`DELETE`** still require the writer.
- Replication lag means reads can return stale data.
- Can use a database proxy or manual routing inside Spring Boot.
- Each replica adds compute/storage/network costs and consistency management overhead.

### 3.4. Architectural scaling (horizontal data partitioning)

When the writer saturates despite SQL optimization and maximum instance sizing, consider:

- Splitting data by tenant, course, time window, or business domain.
- Sharding / logical partitioning across multiple database instances.
- Offloading suitable work via queues, batching, and caching.
- Moving analytical/reporting reads to dedicated analytics stores.
- Adopting **PolarDB** or suitable architectures needing decoupled storage/compute and read scaling.

**Sharding is not a one-click spec upgrade**: it demands routing keys, multi-shard transaction handling, globally unique IDs, migrations, cross-shard query strategies, and coordinated recovery.

### 3.5. Strategy selection matrix

| Situation | Preferred direction | What must be proven |
| --- | --- | --- |
| MySQL CPU at 90% during peak hours | Optimize slow SQL; consider vertical scale up | p95 latency and CPU drop afterward |
| Heavy buffer pool misses, high disk reads | Optimize indexes/working set and add RAM | Cache hit ratio improves, read IOPS falls |
| Storage at 8% free, growing 5 GiB/day | Expand storage / auto storage expansion | Zero write outages, working alerts |
| Reporting `SELECT`s burn 70% CPU | Read replica + proxy/routing | Writer CPU falls, lag stays within SLA |
| `Too many connections` errors | Tune Hikari/pooling, DB proxy if supported | Wait times and connection churn drop |
| One transaction holds locks for 60 s | Fix transaction scope and SQL | Lock waits drop |
| Multi-tenant writer bottleneck | Design partitioning/sharding or change platform | Consistency model and data migration plan |
| Highly variable burst traffic | DAS auto performance scaling if eligible | SLO compliance, scale logs, billing control |

## 4. RDS instance models and specification change rules

### 4.1. Engine and edition matter critically

Alibaba Cloud **ApsaraDB RDS** supports **MySQL, PostgreSQL, SQL Server, and MariaDB**, yet **they do not share a single specification-change matrix**. Even within MySQL, rules depend on:

- **Basic, High-availability, Cluster, Enterprise editions** (by engine/version).
- **Local disk, standard SSD, ESSD, premium-performance cloud disk**.
- **Subscription, pay-as-you-go, or serverless billing**.
- Region/zone and instance families (dedicated/general-purpose/YiTian/legacy).
- Engine major/minor version, read-only replicas, and backup states.

Never copy procedures for MySQL High-availability ESSD onto PostgreSQL Basic/local disk.

### 4.2. Instance state and change orders

Per **RDS MySQL Change configuration** documentation updated **August 18, 2026**:

1. The instance typically must be in **Running** status.
2. The account must have no unpaid renewal orders; **subscription and pay-as-you-go** workflows are covered in that guide, while **Serverless** uses a separate workflow.
3. Legacy instance types may need upgrading to currently available instance families first.
4. Certain edition/product-type/storage-type transitions are restricted by zone or engine version.
5. Once a change order is submitted, **it cannot be canceled** per documented limits. Review target specs and impacts carefully before confirming.
6. Do not run DDL operations while a configuration change is in progress per warnings.

Never automate production specification changes without maintenance windows, backups, and explicit approvals.

### 4.3. High-availability Edition vs Basic Edition

**RDS Basic Edition** typically runs a single database node with **no hot standby**. Specification or engine version changes can cause noticeably longer outages than RDS High-availability/Cluster editions. Workloads requiring high availability should select the appropriate edition rather than merely adding vCPUs to Basic.

**High-availability/Cluster** editions use managed primary/secondary topologies and switchovers. Changing CPU/RAM/edition can still cause a **transient disconnection**, so applications must reconnect and retry safely.

Never confuse an **HA standby node** with a **read-only instance for read scaling**; they serve distinct roles.

### 4.4. Endpoints and IPs during spec changes

In RDS MySQL/PostgreSQL spec-change workflows, **the instance ID and connection endpoint remain unchanged**, while **the underlying IP behind DNS may change** during host migration/switchover.

~~~text
Application JDBC:
  jdbc:mysql://<rds-private-endpoint>:3306/learning

Never use:
  jdbc:mysql://<hard-coded-current-ip>:3306/learning
~~~

MySQL documentation recommends configuring Java DNS cache TTL to **60 seconds or less** to follow VIP changes promptly; this is a **reconnection recommendation**, not an automatic cure-all. Verify DNS TTL, drivers, pools, and networking end-to-end.

## 5. Downtime impacts of scaling and storage changes

### 5.1. MySQL impact summary

| Operation | Documented impact | Notes |
| --- | --- | --- |
| Changing instance type or edition on local disk | May perform migration followed by switchover | Data volume affects migration duration |
| Changing instance type on cloud disk | Typically processes in minutes with switchover | Brief connection interruption possible |
| **Scaling out storage on standard SSD** | May cause transient disconnection | Test and pick a low-traffic window |
| **Scaling out storage on ESSD / premium-performance disk** | Documented with no transient disconnection for pure storage expansion | Active snapshots may delay execution |
| **Scaling in storage** where supported | Causes transient disconnection | Not supported on all storage types |
| Modifying specs on Basic Edition | Can incur extended outage due to no standby | Avoid user-facing peak hours |

MySQL docs mention switchovers typically disconnect clients for **around 15 seconds**, though actual recovery can run longer depending on drivers, connection pooling, and active load; general limit pages note variations. **Never treat “15 seconds” as an SLA**: measure and budget outages for your exact edition and engine.

### 5.2. Storage expansion is not symmetric with storage shrink

Just because one RDS MySQL instance supports disk scale-in does not mean all instances do:

- **Standard SSD** restricts scale-in.
- Certain High-availability/Basic + cloud disk setups support scale-in subject to disk type and edition rules.
- Local disk scale-in carries specific conditions.
- Before shrinking, check used space, binlogs, temporary space, read-only replicas, and downtime impact.
- **`DELETE`-ing rows does not automatically shrink data files on disk**; table reorganization/`OPTIMIZE TABLE` carries locking, I/O, and temp-space implications that must be evaluated beforehand.

Before shrinking storage, check more than business table row counts: databases hold logs, indexes, temporary files, and local backup artifacts.

### 5.3. An unchanged endpoint does not mean transactions survive intact

During switchover:

- In-flight open connections may fail.
- Uncommitted transactions roll back; the fate of a commit sent right before timeout may be **ambiguous to the client**.
- Prepared statements, session variables, and temp tables must be re-initialized on new connections.
- Connection pools must evict broken connections rather than retaining dead sockets.
- API endpoints must distinguish **safe retries** from **duplicate-writing retries**.

For payments or learner grades, enforce **idempotency keys** and unique DB constraints—never blindly retry a non-idempotent `INSERT` upon seeing `Communications link failure`.

## 6. Changing instance specifications in the RDS Console

### 6.1. Pre-Apply runbook

1. Confirm the exact **Alibaba Cloud account, region, RDS instance ID, engine, edition, and billing method**.
2. Record baseline performance/cost, parameter snapshots, DB version, and endpoints.
3. Check replication lag and read-only instance health.
4. Confirm active **RDS backup policies, log backups/PITR**, and a recently passed restore drill.
5. Verify RAM permissions and change approvals; confirm zero unpaid renewal orders.
6. Select target CPU/RAM/storage/type sufficient for peak forecasts plus headroom.
7. Estimate migration/switchover duration and rollback options via old specs or backups.
8. Verify **Java DNS/reconnect settings, Hikari pools, retry logic**, and absence of uninterruptible long transactions.
9. Announce the change window; freeze risky DDL and heavy batch jobs if needed.
10. Ready dashboards/alerts and application validation owners for post-change checks.

### 6.2. MySQL Console procedure

Through the RDS menus:

1. Open **ApsaraDB RDS Console → Instances**.
2. Select the exact region and open the instance.
3. Under **Basic Information → Configuration Information**, click **Change Specifications / Change Configurations**.
4. For subscriptions, choose upgrade/downgrade and inspect the price difference.
5. Pick supported instance type, edition, storage capacity, and storage type.
6. Choose **Switch Time**: **Execute Immediately** or **Switch Within Maintenance Window** when presented by the workflow.
7. Review target specifications and **Impacts**. Pure storage expansions often execute immediately without a maintenance-window delay option.
8. Confirm the order/payment after approval. Because submitted orders cannot be canceled, never test clicks in production.
9. Watch the **Task List** through Upgrading/Downgrading/Switching states.
10. Once finished, verify updated CPU/memory/storage, DNS resolution, connections, and SLOs.

**While awaiting switchover**, the instance may stay in Upgrading/Downgrading state, blocking operations such as renewals, subsequent spec changes, or cross-zone migrations.

### 6.3. Post-change verification checklist

~~~text
A. RDS instance status returned to Running
B. Target specification/storage reflects new values accurately
C. Database endpoint resolves and accepts connections
D. Zero alerts for replication lag, storage, or failed tasks
E. Spring Boot /actuator/health/readiness reports healthy
F. Authorized API GET + write smoke tests succeed
G. p95/p99 latency, throughput, and error rate return within SLO
H. Connection pool opens fresh connections and evicts broken ones
I. Actual cost/billing reflects the updated specification
J. Completion report and evidence archived
~~~

Never rely solely on a Console “Succeeded” badge: applications can still hit DNS caching or stale pool sockets after switchover.

## 7. Scaling read capacity with read-only instances and proxies

### 7.1. Primary, standby, and read-only serve three separate functions

~~~mermaid
flowchart LR
    APP["Spring Boot / JDBC clients"] --> PXY["RDS Database Proxy<br/>read/write endpoint"]
    PXY -->|"Writes + strong reads"| PRI[("Primary RDS MySQL")]
    PXY -->|"Eligible reads"| RO1[("Read-only instance A")]
    PXY -->|"Eligible reads"| RO2[("Read-only instance B")]
    PRI -. "HA sync/failover" .-> STBY[("Standby node")]
    PRI -. "Async replication" .-> RO1
    PRI -. "Async replication" .-> RO2
~~~

Logical diagram: HA synchronization methods, replication modes, and node counts vary by edition. **Read-only instances serve `SELECT` traffic, not hot standby HA.** During primary failover, separate HA mechanisms promote the standby; never assume a read replica will automatically become the writer.

### 7.2. Suitable use cases

Read-only instances help when:

- Read queries dominate and saturate CPU/I/O on the primary.
- Reporting or dashboards can tolerate SLA-bounded replication lag.
- Heavy `SELECT`/BI queries must be isolated from transactional write paths.
- Applications implement read/write routing or use a database proxy with read/write splitting.

They help little when the writer bottlenecks on `INSERT`/`UPDATE`/`DELETE`, locking, or write storage throughput.

### 7.3. Creating a read-only instance

General steps:

1. Confirm engine/edition/version support for read-only replicas.
2. Size storage and compute against primary and read load.
3. Open **Read-only Instances** in RDS instance details or equivalent.
4. Provision the read-only instance in a compatible VPC/zone/instance type.
5. Wait for initial replication sync to finish; inspect replication delay.
6. Verify network whitelists, RAM/DB accounts, and monitoring.
7. Only then shift lag-tolerant reads to the replica/proxy.
8. Benchmark writer latency and replica lag after shifting load.

### 7.4. RDS Database Proxy

**RDS for MySQL database proxy** is available on eligible editions/versions and **not supported on RDS Basic Edition** per October 9, 2026 docs. Capabilities include **read/write splitting, connection pooling, persistent connections, session consistency modes, and SSL** per configuration.

Typical setup flow:

1. Ensure a primary RDS and at least one read-only instance exist.
2. Enable **Database Proxy** in the Console.
3. Create a proxy endpoint with **Read/Write attribute**.
4. Configure read weights or automatic weight assignment.
5. Choose the appropriate consistency level.
6. Update JDBC URLs from primary endpoint to proxy endpoint once tested.
7. Monitor query routing, lag, proxy latency, writer CPU, and cost.

A proxy endpoint is a **separate hostname**; never hard-code resolved IPs. Switching the app endpoint usually requires a config/deployment rollout, unlike vertical spec changes that keep endpoints unchanged.

### 7.5. Read-after-write and replica lag

RDS read-only instances typically use **asynchronous replication**, so reads right after writes may observe stale state:

~~~text
T0     API writes student score = 95 to Primary.
T0+5ms Replica has not received/applied the new binlog yet.
T0+8ms API reads score via proxy → replica may return the old score.
T0+100ms Replica applies the change.
~~~

**Timestamps are purely illustrative**, not replication SLAs. When workflows need immediate consistency:

- Execute read-after-write queries against the **primary endpoint**.
- Or use proxy consistency modes / force-master routing per engine/version support.
- In RDS MySQL, **session/global consistency** modes wait for replicas to catch up to GTIDs, adding latency and potentially falling back to the primary.
- Avoid sending every `SELECT` to the primary if the goal is read scaling.

Proxy docs describe the `/*FORCE_MASTER*/` hint for strong reads, usable only where the proxy version supports it and after confirming ORM/driver layers do not strip SQL comments.

### 7.6. Read weights and application behavior

Setting hypothetical weights like primary 20, replica A 40, replica B 40 **does not guarantee an exact fixed per-query split**: transactions, consistency modes, replica lag, node health, and proxy routing rules all influence distribution. Always **measure actual query distribution and business consistency**, not just configured weights.

## 8. RDS PostgreSQL and PolarDB: do not copy MySQL rules blindly

### 8.1. RDS for PostgreSQL

Per **Change instance specifications** updated **October 10, 2026**, PostgreSQL supports changing edition, product type, storage type/capacity, and instance type under defined constraints. **Transient disconnections** or **restarts** may occur; instance downgrades can restart the primary. **Instance IDs and endpoints** generally stay unchanged.

For PostgreSQL read-only instances, documentation emphasizes strict ordering when modifying storage or instance classes:

- **Expanding storage:** expand read-only instances first, then the primary.
- **Shrinking storage:** shrink the primary first, then read-only instances.
- **Upgrading instance type:** upgrade read-only instances first, then the primary.
- **Downgrading instance type:** downgrade the primary first, then read-only instances.

This is a **documented PostgreSQL-specific sequence**, not a universal rule for all databases. Always verify against your live instance.

### 8.2. PolarDB for MySQL: shared storage and compute nodes

**PolarDB** features decoupled storage and compute per edition, cluster endpoints, and read-only nodes. For PolarDB MySQL:

- Compute scaling adjusts node specifications or the count of read-only nodes per edition/model.
- Shared storage differs from PVC disks or RDS local disks; capacity mechanics depend on **subscription/pay-as-you-go and storage billing models**.
- Cluster/proxy endpoints handle read/write routing; verify consistency modes and auto-association of new read-only nodes into custom endpoints.
- **Serverless** PolarDB editions employ elasticity mechanisms distinct from traditional DAS auto scaling.
- Never equate PolarDB limits with RDS MySQL limits even though SQL dialects look similar.

PolarDB documentation dated **October 10, 2026** notes that the legacy DAS auto scaling path described in that document applies to **MySQL 5.6**, while newer editions offer Serverless elasticity. Verify your exact **version, series, and edition** before deployment, as general DAS docs may cite broader scopes.

### 8.3. PolarDB read scaling does not fix writer bottlenecks

If primary write load is saturated, adding read-only nodes will not speed up `INSERT` statements. You may need to scale primary/cluster compute specs, optimize indexes/transactions, or rethink the data model. Elastic read-node scaling also does not automatically solve **read-after-write guarantees**.

## 9. Automatic performance scaling and storage auto-expansion

### 9.1. DAS and auto scaling are not a universal button

**Database Autonomy Service (DAS)** offers monitoring, tuning, and automation for eligible RDS instances. For **RDS for MySQL**, **Configure performance auto scaling** (updated August 21, 2026) outlines CPU-driven policies:

1. Track CPU utilization over an **observation window**.
2. If utilization breaches the **trigger threshold**, scale up one specification tier.
3. Repeat per policy up to **maximum specifications**.
4. Once load subsides, optionally scale down after stabilization periods per policy rules.
5. Tier upgrades may also raise memory, IOPS, and max connections per instance class.

**Eligibility and algorithms vary** across disk types, instance families, editions, and versions. Auto scaling can trigger **switchovers**, extra charges, and provisioning lag—never liken it to Kubernetes HPA adding a Pod without connection interruption.

### 9.2. Illustrative policy model

~~~yaml
# Planning worksheet, NOT a DAS API payload.
rdsAutoPerformanceScaling:
  engine: "MySQL"
  enabled: true
  metric: "CPUUtilization"
  triggerPercent: 75
  observationMinutes: 5
  maxInstanceType: "<approved-target-class>"
  scaleDownEnabled: true
  protectPeakTime: true
  notify: ["database-operations"]
~~~

Values above are **discussion examples**, not Console defaults. Verify instance/region eligibility, DAS service-linked roles, billing impact, ceiling specs, and scale-down behavior before enabling.

### 9.3. Automatic storage expansion

Per docs updated **October 9, 2026**, RDS MySQL supports threshold-triggered storage auto-expansion when using eligible **cloud disks and editions**:

- High-availability/Cluster Editions on cloud disks are conditionally supported.
- Certain Basic Edition cloud-disk setups configure via DAS.
- Serverless RDS manages storage elasticity natively.
- Requires positive account balance/quotas and **Running** status.
- Adding disk space cannot cure runaway data growth caused by bugs, uncleaned temp/index files, or stuck binlogs.

Set upper bounds where supported to **prevent runaway spending**. Never assume auto storage expansion reacts instantaneously if sudden write bursts exceed monitoring intervals.

### 9.4. Prediction vs execution are distinct features

RDS MySQL's **prediction-based scaling** (documented **October 8, 2026**) analyzes historical performance trends and **recommends** scaling actions—it **does not modify instance specs automatically**. Distinguish clearly:

| Type | Behavior | Operational governance |
| --- | --- | --- |
| Prediction / recommendation | Generates upgrade advisories | Operator reviews and submits order |
| Auto performance scaling | Executes changes via policy | Requires DAS role and policy guardrails |
| Scheduled scaling | Executes at predetermined times | Verify overlaps and maintenance windows |
| Storage auto expansion | Adds GiB at usage thresholds | Subject to disk type, edition, ceiling, budget |

Enable automation only after testing application reconnection, setting alerts on **scale activities**, and confirming downstream services tolerate transitions.

## 10. Modifying database parameters instead of just upgrading hardware

### 10.1. Instance specifications vs engine parameters

| Change type | Example | Impact |
| --- | --- | --- |
| Instance specification | 4 vCPU/8 GiB → 8 vCPU/16 GiB | May trigger switchover/migration |
| Storage capacity | 250 GiB → 400 GiB | Depends on disk type |
| Storage type | Standard SSD → ESSD where supported | Depends on edition/region |
| Engine parameter | `wait_timeout`, `max_connections` | Dynamic or restart-required |
| JDBC pool settings | Hikari max pool, `maxLifetime` | Typically requires app restart/redeploy |
| Proxy routing | Direct primary → RDS proxy endpoint | Changes connection handling and consistency |

**In RDS, not every MySQL parameter can be altered.** Per **Modify instance parameters** (August 7, 2026):

1. Open RDS Instance → **Parameters**.
2. Inspect **Editable Parameters**, checking current values, valid ranges, and the **Force Restart** column.
3. Enter only values within permitted ranges.
4. Click **Apply Changes**.
5. Non-restart changes may still **apply only to new connections**.
6. Parameters requiring restarts need impact assessment and maintenance windows.
7. Review **Edit History**, recording before/after values and rollback steps.
8. Verify parameter synchronization rules for read-only replicas.

MySQL docs clarify that arbitrary `SET GLOBAL` commands are unsupported for RDS-managed parameters; always modify allowed parameters via the official Console/API.

### 10.2. When NOT to raise `max_connections`

Consider a Spring Boot service running 20 replicas, each with a pool cap of 20 connections. Upper bound from the app alone is **400 connections**, excluding workers, dashboards, and admin tools.

Bumping `max_connections` from 500 to 5,000 does not grant RDS enough CPU/RAM to serve 5,000 concurrent queries. More active sessions increase memory overhead, lock contention, and context switching. Better remedies include:

- Lowering Hikari `maximumPoolSize` to align with DB throughput.
- Optimizing slow queries and lock-holding transactions.
- Adding a database proxy/connection pooling where supported.
- Throttling batch job concurrency.
- Enforcing API/queue backpressure to block retry storms.
- Upgrading instance size only after proving physical resource shortage.

### 10.3. Controlled example: tuning `wait_timeout`

1. Measure `Threads_connected`, idle session counts, and app pool patterns.
2. Inspect Hikari `maxLifetime`/`keepaliveTime` and TCP/network timeouts.
3. Choose an RDS-valid `wait_timeout` rather than arbitrary numbers.
4. Check whether a restart is needed.
5. Apply within a change window, monitoring connection churn and socket errors.
6. Recycle app pools if the parameter affects only new sessions.
7. Record edit history and rollback instructions.

~~~yaml
# Change record, NOT an RDS parameter API payload.
parameterChange:
  instanceId: "<staging-instance-id>"
  parameter: "wait_timeout"
  oldValue: "<observed>"
  targetValue: "<approved>"
  needsRestart: "<verify-console>"
  validation:
    - "Hikari connection errors"
    - "Active DB connections"
    - "Spring Boot p95 latency"
~~~

### 10.4. Problems parameters cannot fix

Missing indexes, ORM N+1 queries, long-running transactions, deadlocks, full-scanning reports, and prolonged locks require **SQL, index, and transaction redesign**. Mixing server parameter changes with major schema migrations obscures regression causes; isolate change batches and establish baselines between them.

## 11. Spring Boot: reconnecting safely after RDS switchover

### 11.1. What happens during configuration switchovers

~~~mermaid
sequenceDiagram
    participant API as Spring Boot API
    participant POOL as HikariCP
    participant DNS as RDS DNS
    participant OLD as Old RDS host
    participant NEW as New RDS host
    API->>POOL: Borrow JDBC connection
    POOL->>OLD: Transaction in progress
    Note over OLD,NEW: Configuration switchover
    OLD--xPOOL: Connection reset
    POOL->>DNS: Resolve stable RDS endpoint
    DNS-->>POOL: Updated target IP
    POOL->>NEW: New JDBC connection
    API->>POOL: Retry only safe operation
~~~

HikariCP and JDBC drivers do not automatically retry business transactions with safety guarantees. Some transactions roll back, while others may **commit on the server right before the client loses the response**.

### 11.2. `application.yml` and HikariCP

~~~yaml
spring:
  datasource:
    url: "jdbc:mysql://${DB_HOST}:3306/learning?connectTimeout=5000&socketTimeout=10000"
    username: "${DB_USER}"
    password: "${DB_PASSWORD}"
    hikari:
      minimum-idle: 2
      maximum-pool-size: 10
      connection-timeout: 5000
      validation-timeout: 2000
      idle-timeout: 600000
      max-lifetime: 1700000
      keepalive-time: 120000

  jpa:
    open-in-view: false
~~~

**These are illustrative values** without mandatory TLS or trust-store validation shown. In real deployments, configure MySQL Connector/J SSL mode, CA trust stores, and credentials per security policy. Hikari durations above are in **milliseconds**. `socketTimeout=10000` may be too short for long reporting queries; tune per SLO and workload.

Align `keepaliveTime < maxLifetime` consistently with DB `wait_timeout`; if the pool retains sockets longer than the server timeout, stale connections cause checkout errors.

### 11.3. Connection budget planning

Assumed topology:

~~~text
API replicas:             12
API maximumPoolSize:      15
Worker replicas:           4
Worker maximumPoolSize:    8
Reserved admin/other:     30

Potential client connections:
  12 × 15 + 4 × 8 + 30 = 242.
~~~

This is an **upper bound**, not steady-state usage. When auto-scaling APIs from 2 to 12 replicas during an exam launch, the DB absorbs heavy connection churn and concurrency spikes. Never auto-scale application pods without checking RDS `max_connections`, CPU, and query p95.

### 11.4. DNS caching

RDS MySQL documentation recommends a **Java DNS TTL of 60 seconds or shorter** so apps pick up new VIPs post-switchover. `networkaddress.cache.ttl` is a Java security property; depending on JDK and runtime, set it in `java.security` or early via the Java Security API.

~~~text
# Illustrative Java security properties, NOT shell commands.
networkaddress.cache.ttl=60
networkaddress.cache.negative.ttl=10
~~~

Do not assume `-Dnetworkaddress.cache.ttl=60` works automatically, because it is not a standard system property. Never cache private IPs or hardcode static `/etc/hosts` entries for RDS. Validate your actual driver, JVM image, DNS resolver, and pool behavior in staging.

Example DNS check from an **authorized Linux/ECS host inside the RDS network** (without printing secrets):

~~~bash
# Substitute your test RDS private endpoint.
RDS_HOST="<rds-private-endpoint>"

# Observe DNS resolution before and after switchover.
nslookup "$RDS_HOST"

# On Linux with getent available.
getent hosts "$RDS_HOST"
~~~

DNS output only reflects resolution at that instant—**it does not prove every JDBC socket switched hosts**. Correlate with Hikari metrics, application logs, and live smoke tests.

### 11.5. Safe retries vs duplicate writes

When a write connection drops, three outcomes are possible: never started, rolled back, or **committed without client acknowledgment**. Never blindly retry an `INSERT` recording learner grades.

~~~sql
-- MySQL/RDS demo; run ONLY on a test database.
CREATE TABLE assignment_submission (
  submission_id BIGINT PRIMARY KEY AUTO_INCREMENT,
  idempotency_key VARCHAR(120) NOT NULL,
  student_id BIGINT NOT NULL,
  assignment_id BIGINT NOT NULL,
  object_key VARCHAR(512) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_submission_idempotency (idempotency_key)
);
~~~

With a deterministic `idempotency_key`, the API can query the key after an ambiguous failure to learn the outcome. Safe read queries may retry briefly using exponential backoff and jitter—never retry infinitely while RDS is failing over.

### 11.6. JDBC read service example

~~~java
package com.example.learning;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import java.util.List;

@Service
public class CourseCatalogService {
    private final JdbcTemplate jdbc;

    public CourseCatalogService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<String> findCourseTitles() {
        return jdbc.query(
            "SELECT title FROM course WHERE published = 1 ORDER BY id LIMIT 50",
            (rs, rowNum) -> rs.getString("title")
        );
    }
}
~~~

This snippet requires matching schemas, indexes, and the Spring JDBC dependency; **retry logic is omitted**. When implementing retries, separate transient disconnects from constraint violations, lock timeouts, auth failures, and SQL syntax errors.

## 12. Spring Boot read/write routing and consistency

### 12.1. Two patterns

**Pattern A — Proxy endpoint:** the app configures one JDBC URL pointing at RDS Database Proxy, letting the proxy split queries; minimal code changes, though requires understanding SQL/session rules and consistency modes.

**Pattern B — Dedicated writer and reader datasources:** the app maintains two pools and selects datasources explicitly per business rule. Offers fine-grained control, at the expense of transaction and consistency complexity.

**`@Transactional(readOnly=true)` does not automatically route queries to an RDS read-only replica** unless you configure a routing datasource or proxy. It merely sets a transaction hint with ORM/driver-dependent behavior.

### 12.2. Dual JDBC endpoints (pseudo-config)

~~~yaml
# Design pattern illustration; does not auto-create two Spring DataSources.
app:
  database:
    writer:
      jdbcUrl: "jdbc:mysql://${RDS_WRITER_HOST}:3306/learning"
    reader:
      jdbcUrl: "jdbc:mysql://${RDS_READER_HOST}:3306/learning"
    maxPoolWriter: 8
    maxPoolReader: 6
~~~

~~~text
POST /api/submissions -> writerDataSource (transaction)
GET /api/catalog -> readerDataSource (lag-tolerant)
GET /api/submissions/{id} right after POST -> writerDataSource
~~~

Where read-your-writes is required, route to the primary or enable proxy consistency hints. Never route SQL solely by scanning strings for `SELECT`: session state, CTEs, functions, locking hints, and prepared statements complicate naive regex checks.

### 12.3. Read-replica pitfalls

- Replication lag exposes stale state to API callers.
- Read-only instances also enforce their own connection and CPU limits.
- Long-running `SELECT` queries on a replica can stall replication apply threads.
- Proxy read weights do not guarantee uniform per-query balancing.
- When a replica turns unhealthy, the proxy may fail traffic back to the primary, spiking primary CPU.
- Strong/global consistency modes may stall on GTID waits or fall back to the primary, increasing latency.
- Use RDS MySQL-specific `/*FORCE_MASTER*/` hints only after verifying proxy support and end-to-end execution.

## 13. Backups, PITR, and rollback readiness before scaling

### 13.1. Why verify backups even when RDS preserves data?

RDS spec-change documentation confirms supported parameter/spec upgrades retain data, yet backups remain mandatory. Failures can arise from **concurrent DDL, buggy writes, rotated credentials, schema-incompatible app rollbacks, or extended config outages**.

**Three distinct recovery scopes:**

| Goal | Action | Limitation |
| --- | --- | --- |
| Revert CPU/RAM tier | Submit a reverse change-specification order if eligible | May require switchover and incur fees |
| Revert engine parameter | Restore previous value and Apply | May require restart; does not undo transactions |
| Restore data | RDS backup/PITR to a recovery timestamp | Usually creates a new instance; excludes subsequent writes |

**Rolling back hardware specs does not roll back data**, and database restoration does not undo external side effects across OSS, caches, or message queues.

### 13.2. Data backups and log backups

In RDS MySQL where edition/version supports:

- **Full/data backups** preserve a consistent RDS baseline snapshot.
- **Log backup/binlog retention** allows recovery between full snapshots up to timestamps inside the recovery window.
- **Point-in-Time Recovery (PITR)** requires intact backup and log chains within retention limits.
- **Read-only replicas** are not backups: erroneous deletes replicate immediately.
- **HA standbys** provide availability/failover, not independent point-in-time recovery.

Before modifying specs, verify the **latest successful backup, restore window, and free space**, rather than trusting an “Enabled” toggle.

### 13.3. Testing restores before production changes

1. Pick a lab RDS instance and valid recovery point.
2. Launch a **new RDS instance from backup/PITR** in the proper VPC/region.
3. Apply test credentials and Security Groups scoped strictly to authorized sources.
4. Validate schema migrations, row counts, checksums, and sample queries.
5. If RDS stores OSS keys, cross-check object keys and synchronization timing.
6. Measure total restore time and manual effort.
7. Never repoint production APIs to a restored instance without formal cutover approvals.

**True RPO/RTO** includes chain recovery, instance provisioning, log replay, security hardening, validation, and application endpoint updates.

### 13.4. Overlapping backups and configuration changes

When a snapshot is actively running, cloud-disk storage expansions may **wait until the snapshot completes**. Long DDL, replication lag, or active backups can alter actual change durations.

Recommended timeline:

~~~text
T-60m:  Check last successful backup, restore policy, approvals.
T-30m:  Capture performance baseline, storage/free space, and replica lag.
T-15m:  Freeze heavy DDL, risky batch jobs, and schema migrations.
T0:     Submit approved spec change / parameter change.
T+?:    Observe task status, switchover, reconnect, and DNS.
T+10m:  Check Spring Boot API, replica lag, RDS health, and 5xx errors.
T+30m:  Review SLOs/costs and confirm completion or rollback strategy.
~~~

These timestamps are **illustrative operational milestones**, not Alibaba Cloud duration guarantees.

## 14. Security, RAM, and controlled database changes

### 14.1. Configuration permissions differ from data-read permissions

A CI/CD account deploying Spring Boot should not necessarily hold permission to resize RDS instance types. A DBA authorized to tune engine parameters should not receive account-wide RAM `AdministratorAccess`.

| Identity | Appropriate privileges | Should not hold |
| --- | --- | --- |
| Platform operator | Inspect instances, execute approved change orders | Unrestricted instance/backup deletion |
| DBA | Inspect SQL/metrics, edit scoped engine parameters | Full-account IAM admin |
| App deployer | Manage app/JDBC settings in scope | Arbitrary RDS CPU/RAM changes |
| Security auditor | View config changes, audits, and policies | PII access or SQL write privileges |
| Budget owner | Approve spec/storage/cost upgrades | Database superuser |
| DR operator | Restore backups to authorized environments | Unapproved production deletion/overwrite |

APIs like `ModifyDBInstanceSpec` carry **operational and financial impact**; restrict them via RAM policies by resource, action, and region where supported. Enforce MFA, approvals, audit trails, and alerts on critical change APIs.

### 14.2. VPC, TLS, and IP whitelists

- Connect via **RDS private endpoints** inside the same VPC.
- Scope Security Groups and IP whitelists strictly to trusted SAE/ACK/ECS sources.
- Never open `0.0.0.0/0` to “fix connectivity”.
- Configure MySQL Connector/J TLS, CA trust, and hostname verification per engine support.
- Verify SSL/policy behavior separately on database proxy endpoints.
- Never pin fixed RDS IPs in Java configuration or local `hosts` files.

### 14.3. KMS, secrets, and auditing

- Store DB passwords in Secrets Manager / secure secret injection—never commit to Git.
- Restrict secret read/rotation privileges and isolate staging from production.
- Manage disk/database encryption keys per edition policies; keep keys intact so backups stay restorable.
- Log operator, change ticket, instance ID, before/after specs, task IDs, and timestamps.
- Never log SQL containing sensitive user fields or JDBC URLs with passwords.
- Enforce data retention and access auditing across layers holding learner data.

## 15. Estimating post-scaling costs and value

### 15.1. Cost components affected

| Component | How costs can rise |
| --- | --- |
| Primary instance | New CPU/RAM/edition/product tier |
| Storage | Higher GiB capacity, ESSD performance level/tier |
| Read-only instances | Each additional read node |
| Database proxy | Proxy capacity/billing per feature rules |
| Backup/PITR | Data/log backup storage, extended retention, restore drills |
| Network | Egress/cross-region traffic, application connectivity |
| Monitoring | Advanced DAS, SQL insight/tracing packages |
| Migration tests | Parallel old/new instances, test datasets |

Per **Billing rules for configuration changes** updated **July 24, 2026**:

- **Pay-as-you-go:** new configuration rates apply once the change takes effect per billing rules.
- **Subscription:** upgrades charge the prorated difference over remaining term; downgrades follow refund/credit rules.
- Actual pricing depends on region, engine, edition, promotions, coupons, and usage duration.

### 15.2. Hypothetical cost exercise

~~~text
BEFORE (USD / month, synthetic numbers):
  Primary RDS       350
  Read-only RDS     200
  DB proxy           50
  Backup             25
  Total             625

AFTER (USD / month, synthetic numbers):
  Primary RDS       600
  Read-only RDS     200
  DB proxy           50
  Backup             35
  Total             885

Delta = 885 - 625 = 260 USD/month
Relative increase = 260 / 625 × 100 = 41.6%
~~~

**These are not actual Alibaba Cloud prices**, only a FinOps calculation exercise. Upgrading read-only nodes alongside the primary increases costs further. Never use this table for real procurement budgets.

### 15.3. Measuring value by business outcomes

Higher infrastructure spend is justified if it maintains SLOs as learner volume doubles. Track:

- Cost per 1,000 successful API requests.
- Cost per 1,000 RDS write transactions.
- Query p95/p99 latency at live throughput.
- DB connection and CPU headroom when HPA/SAE scales out.
- Error budget consumed during the change window.
- Storage headroom at 30/90-day horizons and backup costs.
- Savings achieved when scaling down during off-peak hours.

**Never equate “CPU dropped” with “scaling succeeded”.** An oversized instance can still execute poor queries inefficiently while raising cost per transaction.

## 16. Maintenance windows, failover, and change coordination

### 16.1. Conducting a safe change window

1. Confirm exact engine, instance ID, region, and edition.
2. Review change type and Basic vs High-availability disruption profiles.
3. Snapshot current metrics/configuration and verify backups.
4. Notify app, DBA, SRE, and support teams.
5. Defer large DDL, conflicting backups, or heavy batch imports if needed.
6. Secure approvals and prepare rollback/failover playbooks.
7. Choose **Switch Within Maintenance Window** when available.
8. Watch task logs, metrics, and application health in real time.
9. Smoke-test API reads/writes, check replica lag, and verify RDS health.
10. Document completion report, cost delta, and lessons learned.

### 16.2. Health checks and Hikari during switchover

- **Liveness:** should not restart every API pod/SAE instance merely because RDS drops connections for several seconds.
- **Readiness:** accurately reflects serving health without violent flapping during brief failovers.
- **Retries:** bounded attempts with exponential backoff and jitter; distinguish reads from writes.
- **Pool:** active connection validation, broken-socket eviction, and DNS refresh.
- **Batch jobs:** pause or checkpoint long-running jobs during changes.
- **Monitoring:** watch 5xx rates and p95 before, during, and after changes.
- **Circuit breakers:** shed load during temporary DB outages without hiding real failures.

### 16.3. Avoid bundling too many simultaneous changes

Upgrading instance specs + modifying `max_connections` + switching to a proxy endpoint + upgrading Spring Boot major versions simultaneously makes debugging failures nearly impossible. Split change sets and measure baselines between steps, especially around schema changes affecting backward compatibility.

### 16.4. Why do errors still occur when the “endpoint stays the same”?

Even when a hostname keeps its name and points to a new IP:

- JVM DNS caches may hold the previous IP.
- Connection pools still hold stale TCP sockets.
- NAT/network conntrack layers retain stale session state.
- DB session variables and prepared statements must be re-established.
- Aggressive client reconnect loops can trigger a connection storm.

Measure recovery duration **from Spring Boot's perspective**, not just the moment RDS status flips back to Running.

## 17. Hands-on lab A: vertically scaling RDS MySQL in a test environment

### 17.1. Objectives and prerequisites

Designed for an authorized **test RDS MySQL instance**. Never alter production specs or use real learner data.

| Item | Example value |
| --- | --- |
| Engine | Change-eligible RDS MySQL edition/instance class |
| Billing | Test pay-as-you-go instance with a budget cap |
| Region/VPC | Supported region, private VPC shared with Spring Boot lab |
| Initial specs | Small instance type supporting spec changes |
| Target specs | Valid higher CPU/RAM instance tier |
| Database | `learning_lab` |
| Client | Spring Boot + Hikari or authorized `mysql` CLI |
| Storage | Adequate disk and backup capacity; zero real PII |
| Metrics | CPU, disk IOPS, connections, p95 SQL/API, 5xx |
| Safety | Backup + restore plan, quota, approval, cleanup |

### 17.2. Step A1 — Prepare demo data and SQL baseline

Run strictly on the **lab database**:

~~~sql
CREATE TABLE course (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    title VARCHAR(255) NOT NULL,
    published BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_course_published_id ON course(published, id);

INSERT INTO course(title, published)
VALUES ('Spring Boot Foundations', TRUE),
       ('Alibaba Cloud Basics', TRUE),
       ('Database Operations', TRUE);

SELECT id, title FROM course
WHERE published = TRUE ORDER BY id LIMIT 20;

EXPLAIN SELECT id, title FROM course
WHERE published = TRUE ORDER BY id LIMIT 20;
~~~

SQL uses synthetic rows. An index isn't strictly required for 3 rows, though it serves learning goals; never use a tiny table's `EXPLAIN` output to predict production performance.

### 17.3. Step A2 — Capture baseline

Over 10–30 minutes of controlled test load:

1. Record CPU/RAM/disk IOPS and memory used/free.
2. Record `Threads_connected`, slow SQL, and query p95.
3. Record HTTP p95/p99 for `GET /api/courses`.
4. Note current RDS spec and estimated rate.
5. Verify backups and PITR window availability.
6. Have the operator confirm account, region, and instance ID.

### 17.4. Step A3 — Upgrade specifications

1. Open **RDS Console → Instances → target test instance**.
2. Click **Change Specifications**.
3. Pick a valid higher CPU/RAM tier without changing edition/storage unnecessarily.
4. Read impacts/restrictions and choose switch timing if offered.
5. Confirm the order after checking budget and approvals.
6. Monitor task state; never re-submit while Updating/Switching.
7. Record start/end timestamps plus any Spring Boot connection resets/5xx errors.
8. Once Running, inspect the updated spec and endpoint DNS resolution.

### 17.5. Step A4 — Verify post-change state

~~~text
A. Instance Running and target specification matches the order?
B. DB endpoint resolves cleanly via DNS with zero hard-coded IPs?
C. Spring Boot readiness and GET /api/courses succeed?
D. A test INSERT with an idempotency key succeeds?
E. Connection pool cleanly evicts broken sockets?
F. Replica lag (if present) stays within acceptable bounds?
G. p95/p99 under matching load compares favorably to baseline?
H. CPU/RAM/IOPS show healthy headroom with zero new errors?
I. Post-change spend stays within budget?
~~~

If targets fall short, do not immediately downgrade: investigate SQL, pools, and metrics first, and evaluate whether another change order introduces extra disconnects.

## 18. Hands-on lab B: adding a read-only instance and verifying read-after-write

### 18.1. Context

The classroom platform serves a course catalog API and a submission API. When many students browse catalogs simultaneously, `SELECT` queries can consume most primary RDS capacity. This lab demonstrates **adding a read-only instance** and shifting lag-tolerant reads onto a replica or database proxy.

**Prerequisites:** test RDS MySQL only, edition/version supporting read-only instances and proxy, approved budget, RAM rights, and VPC/private endpoints. Never connect to real student records.

### 18.2. Step B1 — Baseline primary

1. Measure read QPS, write TPS, slow SQL, and primary CPU.
2. Check query plans for `SELECT course ...`, verifying proper indexing.
3. Record read/write ratio and primary offload goals.
4. Confirm the app uses the **writer endpoint** with zero hard-coded IPs.
5. Note JDBC pool sizes and app/worker replica counts.
6. Verify backups/PITR and RDS health.

### 18.3. Step B2 — Provision read-only instance

1. Open RDS Console → test MySQL instance.
2. Under **Read-only Instances**, create one aligned with the primary.
3. Choose supported storage, instance type, zone, and networking.
4. Confirm pricing/cost and provision the instance.
5. Wait for initial sync to finish; check replication delay metrics.
6. Confirm accounts, privileges, and read endpoint.
7. Run read-only `SELECT` checks against the replica.
8. Do not shift live traffic until initial sync and health checks pass.

**Remember:** a read-only instance is not an HA standby. It distributes read traffic and experiences **replication lag**.

### 18.4. Step B3 — Configure database proxy

Where edition and version qualify:

1. Enable **Database Proxy**.
2. Set up a Read/Write proxy endpoint attached to the read-only instance(s).
3. Configure custom or automatic read weights.
4. Select a consistency mode matching business needs; verify whether session consistency is supported.
5. Point staging JDBC URLs from the primary endpoint to the proxy endpoint.
6. Restart/redeploy test apps cleanly after updating config.
7. Observe QPS distribution across primary/replicas and replication lag.
8. Test read-only failover **only using approved methods**, never deleting data or breaking the primary intentionally.

### 18.5. Step B4 — Test business consistency

~~~sql
-- Run ONLY in the RDS lab schema.
CREATE TABLE student_score (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  student_id BIGINT NOT NULL,
  assignment_id BIGINT NOT NULL,
  score INT NOT NULL,
  UNIQUE KEY uk_student_assignment(student_id, assignment_id)
);

INSERT INTO student_score(student_id, assignment_id, score)
VALUES (42, 101, 95);

SELECT score FROM student_score
WHERE student_id = 42 AND assignment_id = 101;
~~~

Execute **immediate read-after-write** via the writer endpoint and via the replica/proxy during testing. If the replica occasionally misses score `95`, that proves **read-after-write handling** is needed—not necessarily a replication bug if lag falls within SLA.

Re-test using writer-only paths or proxy consistency modes; measure latency overhead and primary CPU impact.

### 18.6. Step B5 — Compare outcomes

| Measurement | Before replica | After replica | Target to verify |
| --- | --- | --- | --- |
| Primary CPU | Observed | Observed | Drops under read-heavy load |
| Primary write latency p95 | Observed | Observed | Does not degrade |
| Reader CPU/QPS | N/A | Observed | Confirms reads are actually offloaded |
| Replication lag | N/A | Observed | Stays within SLA |
| JDBC/Proxy errors | Observed | Observed | No abnormal spikes |
| Read-after-write accuracy | Accurate on writer | Needs strong-read routing | Never returns stale scores where disallowed |
| Cost / 1,000 API queries | Calculated | Recalculated | Weighs benefits vs replica/proxy fees |

**Never invent benchmark numbers** without running the lab. Attach timestamps, versions, request rates, and data shapes to every measurement for fair comparison.

## 19. Hands-on lab C: modifying a parameter and observing the connection pool

### 19.1. Objective

Demonstrate that **modifying a database parameter impacts JDBC sessions**, even without altering CPU or RAM. Use a test instance and an approved editable parameter—never randomly toggle parameters that restart production.

### 19.2. Procedure

1. Record current RDS `wait_timeout`, Hikari `maxLifetime`, and `idleTimeout`.
2. Inspect **Editable Parameters**, valid ranges, and Force Restart flags.
3. Choose a DBA-approved target value for the lab.
4. Click Apply Changes and track RDS task status.
5. If the setting applies only to new sessions, open fresh connections from the lab app.
6. Send steady requests and watch for connection validation errors.
7. Adjust Hikari settings only with justification; never uncap pool size.
8. Revert the parameter per change records and verify restoration.

### 19.3. Negative test matrix

| Scenario | Expected outcome |
| --- | --- |
| Parameter outside valid range | Console/API rejects it; do not force |
| Forgot to click Apply Changes | Runtime value remains unchanged |
| Force Restart required | Incurs maintenance impact; never run casually in prod |
| Idle DB session expires | Pool opens fresh connection instead of failing callers repeatedly |
| Hikari `maximumPoolSize` too high | DB session count and lock contention climb |
| DNS points to new IP post-switchover | Driver/pool reconnects via endpoint |
| Write transaction loses response | API avoids blind retries that cause duplicate writes |
| Replica lags after heavy DDL | Route critical reads to primary or enforce consistency mode |

**The training goal is diagnosing root causes**, not inducing outages on production servers.

## 20. Troubleshooting RDS scaling incidents

### 20.1. Failure matrix

| Symptom | Likely causes | Check first |
| --- | --- | --- |
| Change Specifications missing | Instance not Running, unpaid order, legacy/unsupported tier | RDS status, billing, edition |
| `OperationDenied.DBInstanceStatus` | Active operation, migration, or switchover running | Task List, Running status |
| Cannot cancel change order | Order-processing constraint | Pre-submit approval, support escalation |
| App errors right at switchover | Stale JDBC sockets, DNS cache, rolled-back transactions | Hikari metrics, JVM DNS, driver version |
| JDBC `Communications link failure` | Connection reset, host swap, network interruption | RDS tasks, TCP/DNS, reconnect settings |
| `Too many connections` | Combined API/job pools exceed DB cap | Connection metrics, pool configurations |
| CPU remains high post-upgrade | Bad queries, full scans, lock waits | Slow SQL, `EXPLAIN`, p95 |
| Disk expansion delayed | Active snapshot or storage/type limit | Snapshot tasks, Task List |
| Storage scale-in unavailable | Unsupported disk type/edition | Configuration limitations |
| Disk remains nearly full | Binlogs, temp files, index bloat | Storage breakdown, cleanup plan |
| High RDS read-only lag | Long transactions, DDL, write bursts, replica I/O | Replica delay, binlog apply rate, slow SQL |
| Read-after-write returns stale data | Proxy routed `SELECT` to lagging replica | Strong reads / writer routing |
| Cannot enable Proxy | Basic Edition or insufficient minor version | Proxy prerequisites |
| Throughput flat after adding replica | Write-bound load or app still points to writer URL | Query routing, per-node QPS |
| Edited parameter shows no effect | Unapplied or affects only new connections | Edit history, restart flags |
| Parameter edit triggered restart | Overlooked Force Restart indicator | Change window / Console logs |
| Unexpected billing spike | Higher tier, replicas, proxy, storage auto-expansion | Itemized billing details |
| PolarDB storage scale-in rejected | Billing/serverless/storage model restrictions | PolarDB-specific docs |
| Backup restore misses recent data | PITR log gap, retention limit, or wrong target point | Backup chain, restore window |
| RDS IP whitelist rejects app | Unexpected caller VPC/SG/source IP | Network paths, security, actual source IP |

### 20.2. Layered runbook

~~~mermaid
flowchart TD
    START["RDS or Spring Boot reports error"] --> STATUS{"RDS Running or Switching?"}
    STATUS -->|"Switching"| WAIT["Task list + maintenance window + app reconnect"]
    STATUS -->|"Running"| NET{"JDBC TCP/DNS reachable?"}
    NET -->|"No"| ROUTE["Endpoint hostname, DNS TTL, VPC, SG, whitelist"]
    NET -->|"Yes"| AUTH{"DB auth succeeds?"}
    AUTH -->|"No"| SECRET["DB account/credentials/TLS/privileges"]
    AUTH -->|"Yes"| PERF{"Slow SQL or replica lag?"}
    PERF -->|"Slow SQL"| SQL["Slow queries, EXPLAIN, CPU/IOPS/locks"]
    PERF -->|"Replica lag"| REP["Replication delay/consistency/routing"]
    SQL --> CHANGE["Optimize + scale appropriately"]
    REP --> CHANGE
~~~

Do not tweak RAM permissions when the app hits SQL locking; do not scale instance CPUs because Spring Boot cannot resolve DNS. Triage **network → authentication → connections → SQL/replication** strictly by evidence.

### 20.3. Evidence to gather for support cases

Collect:

- Region, instance ID, engine/edition, storage type, subscription mode.
- Change task ID, start/end timestamps, and states.
- RDS logs (scrubbed of secrets), CloudMonitor/DAS screenshots or metrics.
- Application logs and trace IDs around switchover.
- SQL error codes and Hikari connection pool metrics.
- Resolved DNS endpoint, network paths, driver/JDK versions.
- Replica lag before/after, free disk, and disk IOPS.
- Business impact: 5xx rate, peak p95, failed transactions, RPO/RTO.

Never attach raw JDBC passwords, unmasked production records, or private tokens to unprotected tickets.

## 21. Common misconceptions

**“CPU at 90% means just add vCPUs.”** Not always: full table scans, N+1 queries, or lock contention may still bottleneck.

**“Upgrading instance type changes the endpoint.”** In RDS MySQL/PostgreSQL spec-change workflows, endpoints usually stay fixed while underlying resolved IPs may change.

**“Managed RDS scaling never drops connections.”** False: switchovers and restarts can cause transient disconnections.

**“Adding storage is always zero-disruption.”** Depends on disk type: MySQL Standard SSD expansion can cause brief disconnects; ESSD has different behavior.

**“Shrinking storage back down is simple.”** No; scale-in is restricted by disk type/edition and can incur downtime.

**“Read replicas are backups.”** False. Erroneous deletes/updates replicate immediately; maintain independent RDS backups/PITR.

**“Adding read replicas boosts write throughput.”** No. `INSERT`/`UPDATE`/`DELETE` still execute on the primary.

**“Replicas always serve the latest data.”** No, due to asynchronous replication lag; route read-after-write carefully.

**“Enabling Database Proxy automatically speeds up every SELECT.”** No; consider proxy hop overhead, read weights, and consistency modes.

**“`@Transactional(readOnly=true)` automatically sends Spring queries to replicas.”** Not without explicit routing datasources or proxy rules.

**“`SET GLOBAL` works just like self-managed MySQL on RDS.”** RDS MySQL restricts changes to Console/API-exposed parameters.

**“Lowering `max_connections` fixes `Too many connections`.”** Size pools, concurrency, RAM, proxies, and queries together rather than picking arbitrary caps.

**“Same DNS hostname means clients don't need to reconnect.”** Existing TCP sockets drop, and VIP/IPs can change.

**“Retrying any failed transaction is safe.”** False; commits can succeed on the server before the client loses the response.

**“Auto performance scaling has zero downtime or cost surprises.”** False; switchovers can happen and upgraded specs incur billing.

**“DAS prediction means auto scaling is active.”** No; prediction-based advisory features only generate recommendations per 2026 docs.

**“Backing up MySQL alongside the Spring Boot JAR suffices.”** No. Database backup/PITR is an independent workflow.

**“Upgrading the primary automatically upgrades read-only nodes.”** No; some engines/editions require resizing read-only nodes separately in strict order.

**“PolarDB and RDS MySQL share identical limit tables.”** No; architecture, billing, elasticity, and storage models differ.

## 22. Production checklist and review questions

### 22.1. Pre-change database checklist

- [ ] Verified Alibaba Cloud account, region, RDS/PolarDB instance ID, and environment.
- [ ] Documented engine, major/minor version, edition, storage type, and billing method.
- [ ] Pinpointed bottleneck across CPU, memory, IOPS, storage, connections, locks, and slow SQL.
- [ ] Captured baseline SQL/API p95/p99, 5xx, RDS QPS, replica lag, and current spend.
- [ ] Completed obvious index/query/pool optimizations before buying extra compute.
- [ ] Confirmed target spec is supported and provides headroom for peaks/growth.
- [ ] Confirmed recent successful backup, PITR window, and restore drill.
- [ ] Evaluated Basic vs HA/Cluster and local disk vs standard SSD vs ESSD disruption profiles.
- [ ] Ordered read-only replica updates per engine storage/instance rules.
- [ ] Scheduled maintenance window, approvals, and switchover alerts.
- [ ] Verified no conflicting change/maintenance tasks are currently running.
- [ ] App uses RDS hostname without hard-coded IPs; JVM DNS TTL tuned appropriately.
- [ ] HikariCP and driver evict broken sockets; total pool budget stays under DB caps.
- [ ] Write APIs enforce idempotency keys and avoid blind retries on uncertain commits.
- [ ] Read/write proxy or routing tested against read-after-write scenarios.
- [ ] Engine parameters edited solely via supported Console/API with before/after records.
- [ ] Auto scaling and storage auto-expansion configured with upper bounds, alerts, and budgets.
- [ ] RAM/DB accounts, VPC/SG/whitelists, and TLS enforce least privilege.
- [ ] Post-change cost estimated across primary, replicas, proxy, backups, and storage.
- [ ] Rollback runbook, owners, and acceptance criteria documented.
- [ ] Post-change verification passes: RDS Running, app healthy, smoke tests, SLOs met.
- [ ] Results documented and capacity forecasts/thresholds updated for next cycle.

### 22.2. Self-assessment questions

1. When an API slows down, why shouldn't you upgrade CPU immediately?
2. Distinguish vertical scaling, storage expansion, and read scaling.
3. Why does higher storage GiB not guarantee high IOPS?
4. What weakness does Basic Edition exhibit during configuration changes?
5. How do an RDS instance ID/hostname and IP behave during switchover?
6. Why lower the Java DNS cache TTL when RDS VIPs can rotate?
7. How can storage expansion differ between standard SSD and ESSD?
8. When is storage scale-in unavailable?
9. Why does adding read-only instances fail to boost write throughput?
10. How does a read-only node differ from an HA standby node?
11. Why can read-after-write return stale data from a replica?
12. What does RDS Database Proxy do, and which MySQL editions does it require?
13. Why doesn't `@Transactional(readOnly=true)` select JDBC endpoints by itself?
14. How do DAS auto performance scaling and prediction advisories differ?
15. Why does automatic storage expansion still require alerts and cost ceilings?
16. How do engine parameters differ from instance specifications?
17. Why doesn't RDS MySQL let you change every parameter via `SET GLOBAL`?
18. Why might changing a dynamic parameter still require reconnecting clients?
19. Why can raising `max_connections` worsen database health?
20. What risk does an RDS switchover pose to a grade-submission `POST` request?
21. How do retries paired with an idempotency key mitigate this risk?
22. Why is PITR distinct from read replicas and HA standbys?
23. Does rolling back hardware specs roll back data transactions?
24. How can adding read-only nodes and a proxy alter cost per query?
25. Why must you not blindly apply MySQL scaling rules to PolarDB or PostgreSQL?

**Answer hints:** (1) Queries, indexes, IOPS, locks, or networking may be the real bottleneck. (2) Upgrading node compute, adding disk/tier, adding `SELECT` replicas. (3) Storage performance levels carry independent limits. (4) Lacks standby, causing longer outages. (5) Hostname/ID stay unchanged; resolved IP may change. (6) Ensures JVM picks up new IPs promptly. (7) Standard SSD may see brief disconnects; ESSD expansion avoids them per MySQL docs. (8) Unsupported disk type/edition or high used space. (9) Primary remains the sole writer. (10) Replicas serve reads; standby serves HA failover. (11) Asynchronous replication lag. (12) Read/write splitting/pooling; requires eligible RDS MySQL HA/Cluster. (13) Requires routing datasource or proxy. (14) Auto scaling executes changes; prediction suggests them. (15) Runaway data growth can inflate bills. (16) Hardware CPU/RAM/disk vs engine runtime tuning. (17) Managed RDS governs exposed parameters. (18) Existing pooled sessions retain old values. (19) Memory overhead and concurrency contention. (20) Ambiguous commit status and duplicate write hazard. (21) Prevents duplicate side effects. (22) Independent point-in-time recovery. (23) No. (24) Extra infrastructure costs vs latency gains must be measured. (25) Distinct architectures, limits, and rules across engines.

## 23. Official Alibaba Cloud reference documentation

Documentation and capabilities vary by region, engine version, edition, storage type, and date. References below were checked against **2026** documentation:

- [RDS: How to scale an RDS instance](https://www.alibabacloud.com/help/en/rds/support/how-do-i-scale-an-apsaradb-rds-instance) — manual scaling, performance auto scaling, automatic storage expansion; updated August 25, 2026.
- [RDS MySQL: Change configuration](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/change-the-specifications-of-an-apsaradb-rds-for-mysql-instance) — change orders, CPU/RAM/storage/edition, impacts, endpoints; updated August 18, 2026.
- [RDS MySQL: Configuration items](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configuration-items-for-an-apsaradb-rds-for-mysql-instance) — change categories and restrictions; updated March 28, 2026.
- [RDS PostgreSQL: Change instance specifications](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/change-the-specifications-of-an-apsaradb-rds-for-postgresql-instance) — impacts, read-only ordering, edition/storage; updated October 10, 2026.
- [RDS MySQL: Modify instance parameters](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/modify-the-parameters-of-an-apsaradb-rds-for-mysql-instance) — parameter edits/apply/restart behavior; updated August 7, 2026.
- [RDS MySQL: Configure automatic performance scaling](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/enable-the-automatic-scale-up-feature-for-an-apsaradb-rds-for-mysql-instance) — DAS observation/CPU triggers/scale-down; updated August 21, 2026.
- [RDS MySQL: Automatic storage expansion](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-automatic-storage-expansion-for-an-apsaradb-rds-for-mysql-instance) — eligibility, cloud disk, no-restart rules; updated October 9, 2026.
- [RDS MySQL: Prediction-based scaling](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-prediction-based-auto-scaling-feature-for-an-apsaradb-rds-for-mysql-instance) — advisory recommendations without automatic scaling; updated October 8, 2026.
- [RDS MySQL: Create read-only instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-a-read-only-apsaradb-rds-for-mysql-instance) — replica creation, lag, and prerequisites.
- [RDS MySQL: Use read/write splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-read-writing-splitting) — read replicas and database proxy; updated August 31, 2026.
- [RDS MySQL: Enable database proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/enable-and-configure-the-dedicated-proxy-feature-for-an-apsaradb-rds-for-mysql-instance) — HA/Cluster prerequisites, proxy pooling/SSL; updated October 9, 2026.
- [RDS MySQL: Configure consistency levels](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-consistency-levels) — GTID and session/global consistency.
- [RDS MySQL: Database proxy FAQ](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/faq-about-database-proxies) — proxy DNS, `FORCE_MASTER`, replication lag.
- [RDS MySQL: Billing rules for configuration changes](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/specification-changes) — pay-as-you-go and subscription upgrades/downgrades; updated July 24, 2026.
- [PolarDB MySQL: Elastic auto scaling](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-configuration-changes-auto-scaling) — MySQL 5.6 rules, cluster node scaling, Serverless; updated October 10, 2026.
- [PolarDB MySQL: Manually scale storage capacity](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/manually-scale-up-the-storage-capacity-of-a-cluster-1) — storage billing/model restrictions; updated April 17, 2026.
- [Spring Boot: Data access and JDBC configuration](https://docs.spring.io/spring-boot/reference/data/sql.html) — DataSource, Hikari, and JDBC.
- [HikariCP configuration README](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby) — connection timeout, `maxLifetime`, and keepalive.

**Conclusion:** **Scaling resources and modifying database configurations** on Alibaba Cloud must be grounded in **real metrics and queries**, not guesswork about CPU shortages. On RDS, upgrading CPU/RAM, expanding disks, adding read-only instances, enabling DAS auto scaling, and adjusting engine parameters each come with distinct prerequisites, switchover/replication-lag risks, and billing rules. Safe engineering requires preparing **backups/PITR, maintenance windows, RAM/VPC controls, Java DNS refresh, connection pool tuning, idempotency, and post-change SLO/cost verification**. Following these practices enables Spring Boot applications on ECS, ACK, or SAE to scale reliably while keeping data integrity, availability, and cloud spend under control on Alibaba Cloud.
