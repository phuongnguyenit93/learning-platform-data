# Choosing the Database Engine, Version, and Instance Configuration on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners explore how to build and operate applications on Alibaba Cloud, from accounts, permissions, and VPC/ECS/OSS networking to databases, containers, serverless, event integration, monitoring, security, and cost control. This lesson in the **Relational Databases** chapter guides a decision with long-term impact: **choosing the right database engine, version, and ApsaraDB RDS instance configuration before putting an application into production**.

The running example is an **online learning platform** written in Spring Boot, storing learner details, courses, enrollments, and payments. The API runs on ECS or ACK, videos/images reside in OSS, while relational data requiring **ACID transactions** resides in the database. The system requires zero data loss when a node fails, no unnecessary public database exposure, point-in-time recovery, stable operation under rising load, and predictable costs.

**ApsaraDB RDS** is a managed relational database service. Depending on the engine/edition, Alibaba Cloud handles many foundational tasks such as instance provisioning, hardware replacement, backups, failover, monitoring, and upgrades. However, **a managed service does not replace application responsibilities**: schema design, indexes, transactions, connection pools, account permissions, recovery testing, and cost governance.

> **Principle:** choose a database based on **application compatibility + RPO/RTO/SLO targets + actual load + data residency requirements + total cost**. Do not pick an instance solely by vCPU count or lowest price; the wrong engine/major version/Region may require a data migration to fix.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **database engine**, **engine major/minor version**, **RDS instance**, **logical database**, **database account**, **primary/standby/read-only nodes**, and **endpoint**.
2. Compare **ApsaraDB RDS for MySQL, PostgreSQL, SQL Server, and MariaDB**; know when to evaluate **PolarDB** or self-managed DB on ECS instead of RDS.
3. Select versions based on **support lifecycle, driver/JDBC/ORM, SQL syntax, extensions, charset/collation, upgrade path, and data compatibility**.
4. Compare **Basic**, **High-availability**, and **Cluster Edition** by actual engine/features, avoiding confusing standby with read replica.
5. Choose **Region/Zone**, VPC/vSwitch, endpoints, whitelists/security groups, and private connectivity options from ECS/ACK.
6. Evaluate **general-purpose, dedicated, CPU, RAM, max connections, IOPS, throughput, storage class, and capacity**.
7. Configure **backup/PITR**, data protection, SSL/TLS, encryption, least-privilege accounts, maintenance windows, and parameter templates.
8. Estimate costs for **subscription, pay-as-you-go, serverless RCU** (where engine/Region supports it), backup/storage, read replicas, networking, and monitoring.
9. Practice creating a lab RDS MySQL instance, configuring DB/accounts, connecting privately, running SQL, inspecting metrics, and verifying a cleanup plan.
10. Design a selection matrix with clear criteria, predicting which changes can be resized directly and which require a **migration**.

## 2. Concepts to Distinguish Before Buying RDS

| Concept | Meaning | Illustrative Example |
| --- | --- | --- |
| **Engine** | DBMS software and SQL feature set | MySQL, PostgreSQL, SQL Server, MariaDB |
| **Major version** | Major feature/compatibility line of the engine | MySQL 8.0 and 8.4 are two different majors |
| **Minor/kernel version** | Patches, engine builds, and bug fixes within a major line | AliSQL minor version managed by RDS |
| **RDS instance** | Managed resource with CPU/RAM, storage, network, HA, backup | `learning-db-prod` |
| **Logical database** | Schema/data space residing **inside** an instance | `learning_app` |
| **Account/user** | SQL identity for authenticating and granting permissions in the DB | `learning_app_user` |
| **Primary** | Node receiving writes in a primary-based architecture | The application's RDS primary |
| **Standby/secondary** | Backup node for failover, **does not serve reads by default** | Secondary in High-availability Edition |
| **Read-only instance/replica** | Resource serving reads per engine/edition, may lag | Analytics/dashboard read scaling |
| **Endpoint** | DNS hostname and port used to connect | `rm-...mysql.rds.aliyuncs.com:3306` |
| **VPC/vSwitch** | Private network and subnet in a Zone | VPC for ECS/ACK, vSwitch hosting RDS |
| **Backup/PITR** | Data copy + logs for recovery | Recovering before an accidental deletion |

**Do not confuse an RDS instance with a single database.** An instance can usually host multiple logical databases, but they **share** CPU/RAM/I/O and the failure domain of that instance. An HA instance with primary/standby also **does not mean two primaries that can both accept writes concurrently**.

### 2.1. Where Does RDS Fit in the Application Architecture?

~~~mermaid
flowchart TB
  CLIENT["Web / Mobile"] --> GW["ALB/API Gateway"]
  GW --> APP["Spring Boot on ECS/ACK"]
  APP -->|"Private endpoint + TLS + SQL account"| RDS["ApsaraDB RDS — Primary"]
  RDS -->|"HA Replication (engine/edition dependent)"| STANDBY["Standby / secondary"]
  RDS -->|"Read replication, if supported"| READ["Read-only instance(s)"]
  APP -->|"Object API"| OSS["OSS: videos, images, documents"]
  RDS --> BACKUP["Data backup + log/PITR"]
  MON["CloudMonitor / RDS metrics / audit"] -.-> APP
  MON -.-> RDS
~~~

**Separation of responsibilities:** large files, media, and CDN-served objects belong in OSS; learner records, orders, transactions, and relationships belong in RDS. Do not store entire videos as DB BLOBs just to simplify uploads; doing so unnecessarily inflates backup size, I/O, and costs.

### 2.2. Managed RDS, PolarDB, or Self-Managed DB on ECS?

| Option | When to Consider | Responsibilities / Trade-offs |
| --- | --- | --- |
| **ApsaraDB RDS** | Standard SQL apps needing backup/HA, minimal OS/DB kernel ops | Choose engine, edition, network, accounts, schema, tuning; quotas/features vary by edition |
| **PolarDB** | Need to evaluate cloud-native architecture, compute-storage separation, high throughput/reads, or scaling beyond RDS | Distinct billing/compatibility and operational model; not “just renamed RDS” |
| **DB on ECS** | Need very specific plugins/OS rights/custom builds unsupported by RDS | Self-manage HA, backup/PITR, patching, security, failover, scaling, and monitoring |
| **NoSQL Services** | Data does not require a relational/SQL model (e.g., specialized document/key-value workloads) | Changes consistency, schema, transaction, and query models |

**Rule:** start with **RDS** if you want a standard managed SQL service. Only move to PolarDB or self-managed when **measurable requirements** exceed what available RDS configurations provide.

## 3. Choosing the Engine by Compatibility and Business Needs

### 3.1. Four Main RDS Engines

According to the **ApsaraDB RDS** catalog updated in 2026, the service supports **MySQL, PostgreSQL, SQL Server, and MariaDB**. Not every engine/major/edition appears in every Region or at the same price.

| Engine | Suitable For | Commonly Valued Capabilities | Check Before Deciding |
| --- | --- | --- | --- |
| **RDS MySQL** | Spring Boot/JPA, PHP, web/OLTP apps familiar with MySQL | InnoDB transactions, broad MySQL ecosystem, read-only scaling per edition | Check charset `utf8mb4`, collation, SQL mode, major version, edition |
| **RDS PostgreSQL** | Apps needing rich SQL, complex relational data, JSONB, PostGIS if supported | CTE/window functions, JSONB, extension ecosystem, transactional DDL | Verify **RDS-supported extensions**, collation, major version, and engine privileges |
| **RDS SQL Server** | .NET/T-SQL systems, SQL Server compatibility, Microsoft-stack reporting/ERP | T-SQL, SQL Server features per **Standard/Enterprise/Web**, edition-based HA | License, edition, and version dictate features/limits/cost |
| **RDS MariaDB** | Apps already on MariaDB needing current syntax/driver compatibility | MariaDB-style SQL, specific storage engines and ecosystem | **Do not assume** MariaDB and MySQL 8.x are fully compatible; check drivers/migration |

### 3.2. Selection Matrix by Requirement

| Practical Requirement | Starting Suggestion | Reason |
| --- | --- | --- |
| Spring Boot microservice with CRUD, joins, transactions | MySQL or PostgreSQL | Both support SQL/ACID; pick based on stack and team expertise |
| App already running PostgreSQL with JSONB/extensions | Compatible major PostgreSQL | Avoid rewriting queries/extensions |
| .NET system heavily invested in T-SQL/stored procedures | SQL Server | Cannot switch to MySQL/PostgreSQL just by changing a JDBC URL |
| Legacy MariaDB system with specialized features | MariaDB | Avoid divergence between MariaDB and modern MySQL |
| Very heavy read analytics exceeding one primary | RDS read scaling or evaluate PolarDB/analytics | Offload read queries and monitor replica lag |
| App requires custom DB plugins unavailable on managed service | Review RDS support; if mandatory, evaluate ECS | RDS restricts OS/superuser privileges and extensions |
| Media files, large assignment submissions | OSS + RDS storing metadata | Do not force the DB to act as an object store |

### 3.3. Engine Decision Workflow

~~~mermaid
flowchart TD
  START["Does the app have an existing engine?"] --> OLD{"Depends on SQL dialect, extensions, SPs?"}
  OLD -->|"Yes"| SAME["Prefer same engine + compatible major"]
  OLD -->|"No / new app"| STACK["Check stack, JDBC/ORM, team skills"]
  STACK --> MSSQL{"Need T-SQL / SQL Server features?"}
  MSSQL -->|"Yes"| SQLS["RDS SQL Server"]
  MSSQL -->|"No"| PG{"Need PostgreSQL JSONB/extensions/specific SQL?"}
  PG -->|"Yes"| POST["RDS PostgreSQL"]
  PG -->|"No"| MYSQL["Compare RDS MySQL and PostgreSQL via benchmark"]
  SAME --> VALIDATE["Check Region, engine version, edition, quota, cost"]
  SQLS --> VALIDATE
  POST --> VALIDATE
  MYSQL --> VALIDATE
  VALIDATE --> POC["Run PoC for migration, workload, backup/restore, failover"]
~~~

**Do not substitute engine preference for verification.** Switching engines from MySQL to PostgreSQL can impact `AUTO_INCREMENT`, `ON DUPLICATE KEY UPDATE`, timezone/date types, transaction isolation, JSON queries, reserved keywords, indexes, and Flyway/Liquibase migration scripts.

### 3.4. Questions to Ask the Development Team Before Selecting

1. Which ORM/driver is in use? **Hibernate/JPA**, MyBatis, JDBC, EF Core, or stored procedures?
2. Are vendor-specific SQL features or extensions/plugins used?
3. Current data volume, daily growth, read/write ratio, peak TPS/QPS, and connection count?
4. Are there multi-table transactions, and what isolation/deadlock behaviors are required?
5. Are there special read-after-write consistency, index/search, or JSON/geo use cases?
6. What are the acceptable RPO/RTO, p95 query latency, and maintenance windows?
7. Are there specific Region data residency, encryption/audit, and legal retention requirements?
8. Can the operations team debug slow SQL, schema migrations, and replication lag?

## 4. Choosing Major Version, Minor Version, and Upgrade Path

### 4.1. Major Version Is a Compatibility Decision, Not Just “Latest”

An engine major version can change syntax, optimizer behavior, default charsets/collations, authentication plugins, data types, drivers, and supported extension versions. Choosing solely based on “latest” can break older apps, while **picking an overly old version just out of familiarity** creates security risks and future upgrade costs.

**MySQL example in 2026:**

- Alibaba Cloud announced **RDS for MySQL 8.4** can be created starting **12/05/2026** (Basic, High-availability, and Cluster editions per the announcement); **actual purchasing availability** still depends on the selected Region/storage/product type.
- **MySQL 8.0** remains a popular choice with a battle-tested ecosystem; however, **community EOL is 21/04/2026**, so track RDS extended support policies and upgrade roadmaps.
- **MySQL 5.7** reached community EOL in 2023; Alibaba Cloud announced extended support through **21/10/2028 (estimated)**. Extended support does not guarantee all community patches.
- **MySQL 5.6** still appears in legacy systems, but is community EOL and unsuitable for starting new projects unless there is a clear migration plan.
- “Create instance” docs on some pages may use **MySQL 8.0** in examples while release notices already support **8.4**. **The engine selection screen in your actual Region and latest lifecycle announcements** are the final authority.

**Do not conclude “RDS MySQL 8.4 is always selectable in every Region” or “MySQL 8.0 stops working in April 2026”.** Both are false: cloud support and community lifecycles do not align identically.

### 4.2. PostgreSQL, SQL Server, and MariaDB

| Engine | How to Choose Major | Things to Verify |
| --- | --- | --- |
| PostgreSQL | Pick a major supported by RDS in the Region, compatible with app/extensions | JDBC driver, PostGIS/extension allowlist, collation/locale, WAL/replication behavior |
| SQL Server | Choose version **and license edition** per current T-SQL/features | SQL Server 2019/2022/2025 or legacy per support page, SE/EE/Web restrictions, license billing |
| MariaDB | Choose a version in the RDS catalog tested with the app | MariaDB differences vs MySQL, SQL drivers, and replication/migration compatibility |
| MySQL | Prefer long-term supported major for new apps; legacy needs testing/migration | `sql_mode`, authentication, charset/collation, InnoDB, Connector/J driver |

**Do not treat a PostgreSQL or SQL Server version list from an old article as fixed for all of 2026.** An engine version might be absent in a Region, absent in Basic/Cluster, or restricted to certain storage types. Record **major + minor/kernel + edition + Region** in the selection record.

### 4.3. Major Upgrades and Minor Upgrades Differ

| Type | Goal | Risks | How to Deploy |
| --- | --- | --- | --- |
| **Minor/kernel** | Stability, security, optimizer patches | May involve switchover/brief disconnect | Maintenance window, test drivers and connection retries |
| **Major** | Change feature version | Breaking changes, query plans, plugins/extensions, schema migrations | Test compatibility, backup/restore, rehearsal, and rollback/migration plan |
| **Engine change** | MySQL → PostgreSQL, etc. | Different SQL dialect, schema, types, and stored procedures | **Data migration + application refactor**, not a resize |
| **Region change** | Change data storage location | Endpoints/network, compliance, data copy/cutover | **Provision target instance and migrate** |
| **Edition downgrade** | Downgrade HA/Cluster | Many pairs are not directly supported | Check matrix; usually requires new instance/migration |

According to RDS MySQL documentation, auto minor upgrades can be enabled and run within the **maintenance window**; tasks may trigger a switchover. Before changes, check **scheduled events**, assess downtime, and ensure the application **retries/reconnects** safely.

### 4.4. Version Testing Matrix for Spring Boot

| Item | Mandatory Test |
| --- | --- |
| JDBC driver/ORM | Connectivity, transactions, exception mapping, type mapping |
| Schema migrations | Flyway/Liquibase migrations from older version on the new engine |
| Character sets | Multilingual UTF-8, emoji, collation/case sensitivity |
| Date/time | `TIMESTAMP`/`DATETIME`, UTC/time zones, daylight savings |
| SQL semantics | Unique constraints, upsert, locking, isolation, pagination |
| Query plans | Index usage, `EXPLAIN`, slow query p95/p99, regressions |
| Auth/TLS | Credentials, driver authentication, CA verification, cert rotation |
| Failure handling | Failover, connection resets, timeouts, safe transaction retries |
| Rollback | Recovering data and schema if an app release is incompatible |

**Note:** rolling back an application binary does not automatically roll back schema/data. For backward-incompatible DDL, use an expand–migrate–contract strategy and a plan to restore onto a copy if incidents occur.

## 5. Choosing Edition and High Availability Model

### 5.1. Basic, High-availability, and Cluster Are Not Synonymous

ApsaraDB RDS offers product editions **depending on engine, Region, version, and storage type**. For **RDS MySQL**, the overview is:

| Edition | Common Structure | Read Scaling | Usage |
| --- | --- | --- | --- |
| **Basic Edition** | Single DB node, **no hot secondary** | No read-only instances under this edition | Lab/dev/test, workloads tolerating longer downtime |
| **High-availability Edition** | **1 primary + 1 standby**, automatic failover | Can add **read-only instances** conditionally | Production OLTP requiring availability |
| **Cluster Edition** | **1 primary + multiple secondaries**, secondaries can be readable per feature | Readable secondaries and read endpoints/read scaling options | Read-heavy/HA production in appropriate configs |

**The standby in HA Edition is not a read replica open to the application.** It serves as backup and automatically promotes to primary on failure. **Cluster Edition** and SQL Server/PostgreSQL editions have different feature sets; do not copy the RDS MySQL diagram blindly to every engine.

### 5.2. Primary–Standby Model in One Region

~~~mermaid
flowchart LR
  APP["ECS/ACK Spring Boot"] -->|"Uses DNS endpoint + pool/reconnect"| DNS["RDS primary endpoint"]
  DNS --> P["Primary — Zone A"]
  P -->|"Semi-sync/async replication per template"| S["Secondary standby — Zone B"]
  FAIL["Primary failure"] -.-> SWITCH["Automatic failover"]
  SWITCH -.-> S
  P --> BACKUP["Backup + log backup: recovery"]
  S -.->|"Becomes primary after switchover"| DNS
~~~

With **Multi-Zone HA**, primary and standby can reside in **two different Availability Zones in the same Region** to reduce single-AZ failure risk. A **Single-Zone HA** deployment may have a standby, yet remains exposed to a shared-Zone outage. Turning on “HA” does not automatically create cross-Region DR; if you need to survive losing an entire Region, design **cross-Region** replication/backup/DR according to product capabilities and RPO/RTO.

### 5.3. HA Does Not Replace Backups

| Incident | HA Primary/Standby | Backup/PITR |
| --- | --- | --- |
| Primary node fails suddenly | Helps fail over if replica is healthy | Recovers if failover is insufficient |
| 10,000 records accidentally deleted by SQL | Error usually replicates to standby | **PITR/restore** to a point before the action |
| Bad schema migration corrupts data | Can replicate the issue | Restore/copy data from recovery point |
| Entire Region lost | Multi-Zone in same Region still at risk | Requires cross-Region DR and independent copies |
| Malware/app overwrites data | Does not prevent business-level corruption | Immutable backups/appropriate retention |
| Client fails to reconnect after failover | DB HA can promote primary | App must handle DNS/retry, pool connection recycling |

### 5.4. Setting RPO/RTO and Choosing Architecture

- **RPO (Recovery Point Objective)**: tolerated amount of data loss, measured in time. A 5-minute RPO means up to roughly 5 minutes of changes may be lost in a defined scenario.
- **RTO (Recovery Time Objective)**: target time for the application to resume operation.
- **SLO**: target service level, e.g., 99.9%/month for critical APIs.

Before purchasing, define **specific failure scenarios**: single node, single AZ, single Region, accidental table drop, or locked account. You cannot claim an RDS HA Edition **achieves RPO=0 for every incident**, because replication mode, standby health, and abnormal events matter. Test both failover and restore.

### 5.5. Edition Trade-offs and Modification Operations

- **Basic → HA/Cluster** may be supported for certain engine/version/storage combinations.
- **HA → Cluster** may be supported for RDS MySQL depending on version/storage.
- **Cluster → Basic/HA** or **HA → Basic** generally does not support direct downgrade; a new instance and migration are required.
- **Changing Zone/Region or storage type** may require migration and downtime or have irreversible restrictions.
- Choose a production edition capable of 12–24 months of growth; a low initial deployment cost is not necessarily cheaper if a large data migration is needed later.

## 6. Choosing Instance Type, CPU, RAM, and Connection Capacity

### 6.1. General-Purpose, Dedicated, and Specialized Types

**RDS MySQL instance types** documentation distinguishes **instance families**:

| Instance Family | Characteristics | Suitable For | Trade-offs |
| --- | --- | --- | --- |
| **General-purpose** | Shares/multiplexes some hardware resources, balances performance and price | Dev/staging, moderate OLTP, cost-sensitive APIs | Not all IOPS/bandwidth levels are guaranteed like dedicated |
| **Dedicated** | Allocates more isolated resources to the instance, reducing co-host noisy neighbors | Steady transactional workloads, p95 latency matters | Generally higher price |
| **Dedicated host** | Uses resources of an isolated physical server per product support | Specialized isolation/high-performance needs | High cost, restrictions on versions/storage/Regions |

**Instance type** defines resources such as vCPU, RAM, connection limits, and I/O. Some engines/editions use specific class prefixes, e.g., `mysql.` or `rds.mysql.`; do not translate class names directly between MySQL and PostgreSQL.

### 6.2. Sizing Is Not Just Counting Learners

Metrics to gather from **load tests** or production monitoring:

| Metric | Question | Impact on Sizing |
| --- | --- | --- |
| Peak QPS/TPS | How many queries/transactions per second at peak? | CPU, indexes, connection pool |
| Read/write ratio | 80% read or write-heavy? | Read replicas, storage IOPS, DB schema |
| p95/p99 query latency | Are slow queries CPU-, lock-, or I/O-bound? | CPU/RAM/IOPS, index optimization |
| Working set size | How much data/index is frequently accessed? | Buffer cache/RAM |
| Active sessions | How many concurrent SQL connections are actually executing? | max connections and connection pooling |
| Transaction length | Are transactions holding locks for seconds/minutes? | Contention, RTO, deadlocks |
| Data + index + logs | Current used space and growth rate? | Storage capacity, backup/PITR |
| Burst profile | Does load fluctuate sharply by hour/class schedule? | Pay-as-you-go/serverless, scaling policy |
| Network latency | Are app and DB in the same VPC/Region or across regions? | Region, endpoint, TCP/TLS overhead |
| Availability/SLO | Can maintenance/failover take seconds or minutes? | HA edition and app retry logic |

There is no formula like “1,000 users = 1 vCPU”. 1,000 users watching OSS/CDN videos may generate less SQL than 100 users concurrently processing payments. **Query complexity, indexes, and contention** are the primary direct drivers.

### 6.3. Initial Estimation Example

Suppose the learning app was load-tested in staging with a production-like schema and dataset:

- Peak load **600 SQL queries/sec**.
- Comprising **450 reads/sec** and **150 writes/sec**.
- Target p95 SQL latency **under 30 ms**; API connection pool max **40 connections** per app replica.
- Three app replicas running concurrently; the database expects many sessions, though not all are active simultaneously.
- Current dataset **65 GiB** including tables/indexes; growing **4 GiB/month**; 12-month planning horizon.

Calculate raw data size after 12 months:

\[
D_{12m}=65+4\times12=113\ \text{GiB}.
\]

Reserving **30% headroom** for data/indexes/temp logs yields roughly:

\[
D_{\text{target}}=113\times1.30\approx147\ \text{GiB}.
\]

This is a **planning estimate**, not a requirement to select exactly 147 GiB: it also depends on retention, temporary tables, backups/logs stored outside the data quota, burst growth, and storage tier granularity. Choose a console-supported storage tier **above** the target and enable alerts.

For connection pools: **3 replicas × 40 = 120 potential configured connections**. Add admin, migrations, batch jobs, and failover headroom; do not mistake 120 for “QPS”. If scaling app replicas to 20 while keeping a pool of 40, potential connections become **800**, which can exhaust `max_connections` and RAM even before RDS CPU saturates.

**Sizing practice:** pick a **trial instance** (e.g., 2 vCPU/4 GiB or 4 vCPU/16 GiB if offered for the engine/edition/Region combo), run a sufficiently long benchmark, and record CPU, free memory, IOPS, active connections, p95 latency, locks, and replication lag. **Do not treat example vCPU/RAM numbers as production recommendations.**

### 6.4. Why Adding vCPUs Does Not Always Fix Slow SQL

If a query scans millions of rows due to a missing index, adding vCPUs may barely reduce latency. If lock contention is high, more CPUs do not reduce transaction wait time. If storage IOPS is capped, CPUs sit idle while requests stall on I/O.

Checklist before scaling up:

1. Find **Top SQL** by total time/frequency via RDS Performance Insight/SQL Explorer as supported.
2. Check `EXPLAIN`, indexes, selectivity, full scans, and query patterns.
3. Inspect `Rows_examined`, slow query logs, temporary tables, sorts, and lock waits.
4. Measure whether I/O latency/IOPS and storage throughput are hitting ceilings.
5. Measure connection usage, failed connections, and connection leaks.
6. Benchmark after tuning indexes/queries; scale up only after a resource bottleneck is proven.
7. Prefer **read replicas** when reads dominate and replication lag is acceptable; do not unconditionally send read-after-write transactions to replicas.

## 7. Choosing Storage: Capacity, IOPS, Latency, and Expandability

### 7.1. RDS Storage Classes

Per 2026 RDS documentation, depending on engine/edition/Region you can select among these groups:

| Storage Type | Characteristics | When to Consider | Limits to Verify |
| --- | --- | --- | --- |
| **Standard SSD** | Standard SSD cloud disk, some legacy configurations | Existing instances or combos still on sale | Many combos end-of-sale; features/changes differ from ESSD |
| **ESSD** | Distributed cloud disk with **PL0/PL1/PL2/PL3** performance tiers depending on engine | Most flexible managed RDS workloads | IOPS/throughput depend on both **disk size + instance class** |
| **Premium ESSD / performance disk** | Additional I/O/burst/Buffer Pool Extension optimizations per feature | Query-heavy DBs with variable I/O | Features/pricing unavailable in all Regions/editions |
| **Premium Local SSD** | High-performance local storage with low latency | Specialized I/O MySQL HA workloads | Not supported on all editions; flexibility/type changes differ from cloud disks |
| **General-purpose cloud disk** | Certain engines/product types and dedicated docs | Based on workload and product version | Verify exact engine edition, quota, and performance characteristics |

**Do not assume PL3 is always faster for every application:** if queries are CPU/lock bound, raising IOPS might not move p95. Nor can you assume switching from local SSD to ESSD can be easily reversed; some **storage type changes are not directly reversible**.

### 7.2. Storage Performance Constraints

| Metric | Unit | Meaning |
| --- | --- | --- |
| Storage capacity | GiB/TiB | Data/index/log space per instance quota |
| Random IOPS | operations/second | Ability to handle small random reads/writes |
| Throughput | MiB/s | Sequential read/write performance and large payloads |
| I/O latency | ms/µs | Time to complete one I/O operation |
| Burst credits | Product-dependent | Can help short spikes, not a sustained guarantee |
| Auto expansion | Conditional | Increases capacity when free space drops low |
| Encryption at rest | Engine/storage/edition-dependent | Protects stored data, requires KMS/key management |

For example, a database running 5,000 random IOPS at an average 8 KiB per I/O:

\[
\text{Bandwidth}\approx 5000\times8/1024 \approx39.1\ \text{MiB/s}.
\]

This is a theoretical unit conversion, **not guaranteed throughput** for a purchased instance. Actual performance ceilings result from **DB engine + instance class + storage type/capacity + workload pattern**.

### 7.3. Storage Auto-Scaling and Alerts

RDS provides **automatic storage expansion** mechanisms for eligible MySQL/PostgreSQL combinations. For RDS PostgreSQL cloud disks, documentation notes capacity increases per configured rules when free space falls below a threshold.

Key points to understand:

- **Auto-expand does not mean auto-shrink.** Expanded storage generally **does not shrink automatically** when the application deletes data; shrinking requires a supported procedure or migration.
- Set a **maximum storage capacity** and budget alerts to avoid uncontrolled cost growth.
- Maintain headroom for **WAL/binlog, temporary operations, index rebuilds, and `ALTER TABLE`**.
- If PostgreSQL runs out of disk due to **inactive replication slots retaining WAL**, expanding disk is a temporary workaround; you must resolve the cause of WAL retention.
- Some storage/instance spec changes cause I/O jitter, switchover, or restarts; schedule a maintenance window and test.

### 7.4. Choosing Storage for Three Business Profiles

| Workload | Starting Direction | Verification |
| --- | --- | --- |
| Lab DB, low writes | Lowest supported ESSD level, minimum valid capacity | Check billing and baseline queries |
| Production OLTP, 80% reads | Appropriate ESSD, RAM for buffer cache, HA, scale reads as needed | p95 latency, cache hit, lag, replication |
| Payment/write-heavy | Dedicated + verified ESSD/performance class | Log flush latency, fsync, deadlocks, p99 |
| Bulk reporting scans | Separate reporting/read replicas/analytics if suitable | Avoid I/O contention with OLTP primary |
| Storing videos and large files | OSS, DB stores URL/key and business metadata | Do not buy oversized DB disks for media blobs |

## 8. Region, Zone, VPC, and Endpoint Are Architectural Decisions

### 8.1. Choosing the Region

Region affects:

- **Data residency, compliance, latency, and pricing**.
- Whether ECS/ACK apps can connect **privately** to RDS.
- Availability of engine versions, editions, storage, classes, serverless, and multi-zone HA.
- Cross-Region disaster recovery and replication/network costs.
- Integration capabilities with OSS, SMQ, Function Compute, or other services.

**An RDS Region cannot be changed directly after creation.** If you must move Regions, plan to provision a target instance and perform a **data migration** (DTS/logical dump/restore/replication per engine) with a cutover window. Do not confuse changing a **Zone within a Region** with changing Regions.

### 8.2. Zones and High Availability

For RDS High-availability Edition, consider **Multi-Zone deployment** so primary and standby sit in two different AZs. Within a Region:

- **Primary Zone** should be close to the app when latency-sensitive.
- **Secondary Zone** in a different AZ reduces shared power/infrastructure failure risk.
- Choosing a single Zone gives weaker resilience against a full-Zone failure.
- Account for inter-Zone replication latency and network quality.
- Multi-Zone availability depends on engine/edition/storage; check the Console before committing RPO/RTO.

**Multi-Zone is not multi-region.** Offsite backups/DR are still required if surviving a full-Region outage is required.

### 8.3. VPC/vSwitch and Private Path

~~~mermaid
flowchart LR
  INTERNET["Internet clients"] --> ALB["ALB/WAF + public HTTPS"]
  ALB --> APP["ECS/ACK app — private VPC"]
  APP -->|"Private hostname:3306, TLS, DB credentials"| RDS["RDS primary — same VPC/Region"]
  RDS --> STANDBY["Standby in secondary Zone"]
  ADMIN["Operator / DBA"] --> BASTION["Authorized VPN/Bastion/DMS"]
  BASTION -->|"Authorized DB connection"| RDS
  RDS --> BACKUP["RDS backup/PITR"]
~~~

Typical setup:

1. App and RDS in the **same Region, same VPC** for straightforward private connectivity per RDS guidelines.
2. Pick **vSwitches** in valid Zones with sufficient IP/capacity; apps can span multiple vSwitches/Zones in the same VPC.
3. Applications connect via the **internal DNS endpoint**, never hardcoding RDS backend IPs because failover/switchover can change underlying addresses.
4. The RDS **IP whitelist** or **security group association** must permit the exact sources. RDS MySQL can use both mechanisms; an overly broad list widens exposure.
5. Database user/password and SQL privileges are a **separate** protection layer from network whitelists; both must be satisfied.
6. Do not enable a public endpoint merely for debugging convenience; use **DMS, VPN, or an authorized bastion host**.
7. If the app is in another VPC/Region, design appropriate connectivity (CEN/peering/private link per product) or a secured public endpoint; **do not assume a private endpoint is reachable from any VPC**.

### 8.4. Private Endpoints Do Not Grant DB Permissions

| Condition | If Unmet |
| --- | --- |
| Correct DNS hostname/port | Unknown host or connects to wrong instance |
| VPC route and Region | Timeout/no route |
| Source IP in RDS whitelist or linked SG | Connection refused |
| Valid SQL username/password | Access denied/authentication failed |
| User has GRANT on database/table | Query reports permission denied |
| Matching TLS/CA mode | TLS handshake/certificate validation fails |
| Database instance in Running state | No listener or connection error |

**Defense in depth:** VPC restricts network reachability, whitelists/SGs restrict source hosts, SQL accounts limit execution rights, TLS protects transit, and auditing supports investigation.

### 8.5. Regarding Public Endpoints

A public endpoint allows Internet clients to reach the DB if network and SQL credentials pass. In labs, enabling a temporary public endpoint is sometimes needed for testing from a laptop, but you should:

- Whitelist only the **specific** public IP of the admin machine/VPN with an expiration time.
- Never use `0.0.0.0/0`.
- Enable SSL/TLS and verify CA when supported.
- Never use a root/high-privilege account from applications.
- Revoke the temporary public endpoint/rules immediately after the lab.

**By default, production databases should not be public.** Web clients never connect directly to RDS; they go through backend APIs enforcing authorization.

## 9. SQL Accounts, Network Access, TLS, and Encryption

### 9.1. Separating RAM and Database Accounts

| Permission Type | Used For | Who Should Have It |
| --- | --- | --- |
| **RAM** | Create/delete RDS instances, change specs, backups, monitoring | Cloud operators/provisioning CI with least privilege |
| **RDS privileged account** | Manage DB users, schemas, certain admin tasks within RDS limits | DBAs or approved migration automation |
| **RDS standard account** | Connect and query per grants | Backend services, ETL, read-only reporting |
| **DMS policy/approval** | Queries/DDL through admin console | Approved personnel, audited |
| **ECS/ACK service identity** | Fetch secrets and call cloud APIs | Execution role; does not replace SQL username/password |

**A RAM principal with `rds:DescribeDBInstances` does not automatically become a SQL user with `SELECT` permissions.** Conversely, a SQL account allowed to query the DB does not need permissions to create/delete RDS resources in the Cloud Console.

### 9.2. Account Design for Spring Boot

One strategy:

- **`learning_app`**: `SELECT/INSERT/UPDATE/DELETE` on its dedicated database, no `DROP DATABASE`.
- **`learning_migration`**: required DDL permissions for Flyway/Liquibase, used in an audited release pipeline.
- **`learning_reporting`**: `SELECT` only on approved schemas/views, for reporting.
- **`dba_admin`**: admin account stored in a secrets vault requiring MFA/approval outside the application.

MySQL SQL example **for orientation only** during lab practice: account/GRANT creation can also be performed via the RDS Console, and actual permissions depend on the RDS account type.

~~~sql
-- Run only inside an authorized lab database/instance.
CREATE DATABASE IF NOT EXISTS learning_app
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

-- Example DBA creating a dedicated account; real passwords must be generated securely,
-- never placed in source code, tutorials, or logs.
-- Accounts can be created/authorized via RDS Console instead of direct SQL.
CREATE USER 'learning_app_user'@'%' IDENTIFIED BY 'REPLACE_WITH_SECURE_SECRET';
GRANT SELECT, INSERT, UPDATE, DELETE
  ON learning_app.* TO 'learning_app_user'@'%';
~~~

`'%'` in the MySQL host part means the SQL user can authenticate from matching hosts **after network whitelist/SG layers permit traffic**; in production, restrict hosts if feasible or use supported RDS account management. **Never use example passwords in production.** `CREATE USER` and `GRANT` DDL require an appropriately privileged account; on some RDS editions, the Console provides a standard management workflow.

### 9.3. TLS/SSL and Identity Verification

RDS MySQL supports SSL encryption to protect data **in transit**; 2026 documentation notes SSL may be **disabled by default**. Depending on engine/edition/minor version, you can enable it and require clients to use SSL.

**Verification levels to distinguish:**

- **Encrypted connection**: traffic is encrypted, though the client may not verify server identity.
- **Verify CA**: certificate chain must be valid against a trusted CA.
- **Verify hostname/identity**: certificate must also match the expected hostname.
- **Force SSL on RDS**: server rejects non-TLS clients when configuration/feature supports it.

MySQL CLI connection example **only after enabling SSL and downloading the correct CA**:

~~~bash
# Never pass password via -pPASSWORD or leave it in shell history.
mysql \
  --host="<RDS_PRIVATE_ENDPOINT>" \
  --port=3306 \
  --user="learning_app_user" \
  --password \
  --ssl-mode=VERIFY_IDENTITY \
  --ssl-ca="/path/to/rds-ca.pem" \
  learning_app
~~~

The command uses MySQL client syntax supporting `--ssl-mode`; choose a compatible client version. A self-signed chain or wrong hostname/CA will fail; **do not disable verification to hide errors in production**. RDS MySQL supports enforcing SSL on certain major/minor/editions; **check the support matrix in the Console** before enabling because incompatible clients may lose connectivity.

### 9.4. Encryption at Rest

- **Cloud disk encryption** or TDE (Transparent Data Encryption) per engine/edition/Region protects data **at rest**.
- **KMS** can manage encryption keys; check key access/rotation and restore impact.
- Encryption does not replace **SQL privileges, input validation, masking, auditing, and backups**.
- When enabling encryption after entering production, carefully review downtime, rollback feasibility, and cost.
- Do not assume all storage/engines support the same KMS/TDE options.

### 9.5. Overly Broad Whitelist/SG Configurations

Per RDS MySQL, IPs or CIDRs in the whitelist and ECS instances in associated security groups can **both be allowed simultaneously**. Therefore, do not configure an overly broad `10.0.0.0/8` alongside an SG expecting the SG to narrow access.

Choose the narrowest scope, such as specific app ECS private IPs or an SG containing only the app nodes. **`0.0.0.0/0` opens access very broadly** — unsuitable for production. Audit lists regularly after node pool changes or migrations.

## 10. Database Parameters, Charset, Connection Pool, and Maintenance

### 10.1. Parameter Groups/Templates

An RDS instance has DBMS parameter settings. In MySQL you may encounter:

| Parameter/Concept | Impact | How to Choose |
| --- | --- | --- |
| `character_set_server` | Default database charset | Prefer proper UTF-8, check `utf8mb4` |
| `collation_server` | Sort/compare behavior | Consider Unicode, case sensitivity, and migration |
| `time_zone` | Time display/storage | Prefer UTC for international apps, check JDBC mapping |
| `max_connections` | SQL connection ceiling | Size by instance memory/limit and total app pool |
| `innodb_buffer_pool_size` | Table/index cache in MySQL | Monitor hit rate, memory pressure; RDS sets auto parameters per class |
| `slow_query_log` / threshold | Capture slow SQL | Enable per feature/log cost, avoid PII |
| `binlog_format`/retention | CDC, replication, PITR | Never disable logs that backup/HA rely on |
| `transaction_isolation` | Dirty/non-repeatable/phantom behavior | Align with business logic and transaction tests |

**Do not copy a `my.cnf` from self-managed ECS into RDS expecting all parameters to be editable.** Managed RDS maintains read-only parameters, value ranges, and parameters requiring restarts/switchovers. Create named/versioned **parameter templates**, test in staging, and schedule maintenance for sensitive changes.

### 10.2. Charset and Collation

For Vietnamese/multilingual learning apps, inspect all of:

1. Charset of databases/tables/columns.
2. Connection charset from Connector/J.
3. Collation governing compare/sort/unique behavior.
4. Driver/ORM and SQL migrations handling Unicode/emoji.

For example, `utf8mb4` stores full Unicode characters including emoji. **`utf8mb4_unicode_ci` is not identical to newer MySQL 8.0/8.4 collations**, so do not switch default collations across major versions without testing unique constraints and search.

### 10.3. Spring Boot Connection Pool

Spring Boot typically uses HikariCP with JDBC/JPA. **Illustrative** configuration keeping secrets in environment variables/secret injection:

~~~properties
# application.properties -- DO NOT put passwords in the repo.
spring.datasource.url=jdbc:mysql://db.example.internal:3306/learning_app?serverTimezone=UTC
spring.datasource.username=learning_app_user

# Supply SPRING_DATASOURCE_PASSWORD via runtime secret injection.
spring.datasource.hikari.maximum-pool-size=10
spring.datasource.hikari.minimum-idle=2
spring.datasource.hikari.connection-timeout=3000
spring.datasource.hikari.validation-timeout=1000
spring.datasource.hikari.max-lifetime=1500000
~~~

Replace `db.example.internal` with the **real RDS private endpoint**; pool settings are **lab starting values**, not fixed best practices. `maximum-pool-size=10` across 10 app replicas allows up to 100 configured app connections, excluding batch/ops. Measure active connections, waiting threads, and p95 latency before increasing.

**TLS:** the JDBC snippet above **does not prove TLS/CA verification is enabled**. Production must add Connector/J `sslMode=VERIFY_IDENTITY` and an appropriate trust store/CA matching the driver and current RDS certificate. Do not use the sample URL as a complete production config.

### 10.4. Retries/Timeouts During HA Failover

During a primary switchover, open connections may be reset or time out. To minimize errors:

- Use the **RDS DNS endpoint**, never a hardcoded primary IP.
- Configure driver connection timeout, socket timeout, and connection validation.
- The pool must **evict dead connections**, open new ones, and avoid improper DNS caching.
- Retry transactions **with limits**, exponential backoff, and an **idempotency key**.
- **Do not blindly retry every SQL write**: if a response times out after commit, retrying can create duplicate payments/enrollments. Use unique keys/business transaction identities.
- Design outbox/deduplication for side effects outside the DB.
- Monitor failover events, application error rates, and recovery duration.

### 10.5. Maintenance Window and Major Version Lifecycle

Set the **maintenance window** during off-peak hours and watch planned events/notifications. Minor upgrades, instance resizing, storage migrations, or HA switchovers can cause brief interruptions depending on the operation. Evaluate:

- How many seconds/minutes of interruption can the API tolerate?
- Do clients retry and reconnect properly?
- Do scheduled events overlap with batch jobs or online exams?
- Are snapshot/backup tests and a rollback plan in place?
- Are PostgreSQL extensions/drivers and SQL Server license features compatible after the upgrade?

Do not mistake a maintenance window for a “zero-downtime guarantee” — it is merely the **scheduled period for executing tasks**; remain prepared for unexpected failovers outside the window.

## 11. Backups, PITR, and Data Recovery Plan

### 11.1. Data Backup vs Log Backup

| Mechanism | Contents | When Used | Limitations |
| --- | --- | --- | --- |
| **Data backup / full backup** | Snapshot/copy of state at a point in time | Restore whole instance/database per supported method | Does not automatically recover changes between backups |
| **Log backup** | Binlog/WAL/transaction logs per engine | Replay changes after full backup for PITR | Requires an unbroken log chain and sufficient retention |
| **PITR** | Restore to a point within the recovery window | Accidental table/record drop, bad release | Subject to Region/edition/storage and policy rules |
| **HA standby** | Continuously replicated data copy | Failover when primary fails | Logical SQL errors replicate to standby |
| **Offsite/long-term backup** | Copy stored per DR/retention strategy | Survive Region loss, legal retention, audit | Costs storage/egress; must test restore |

Per 2026 RDS MySQL docs, **data backup is enabled by default and cannot be disabled**. Log backup is also usually enabled to support point-in-time recovery, though **specific policies/retention depend on engine and instance**. Enhanced PITR rolls out by Region and has different conditions from standard log backups.

### 11.2. Why 7-Day Backup Retention Might Not Be Enough

If a business bug is discovered after **12 days** while only a 7-day recovery window is retained, the system may **not be able to restore directly** to before the bug. For data requiring 30/90-day or multi-year retention, determine:

- Maximum time from error occurrence to detection (detection lag).
- RPO/RTO per data class (payment transactions differ from analytics logs).
- Interval and frequency of restore drills.
- Whether backups are retained after **instance release** per policy.
- Whether copies are needed outside the Region/account.
- Who has permission to delete backups and alter retention.

**Existing backups do not guarantee a successful restore.** Test restoring into a **new lab instance** and verify checksums/row counts/business queries, rather than just checking “Backup succeeded”.

### 11.3. Runbook for Recovering an Accidental DELETE

Suppose at 14:35 a statement deletes course enrollment records. Discovered at 14:42.

1. **Stop the offending impact**: halt the corresponding job or deployment; gather transaction IDs/timestamps in a standard timezone and document impact.
2. Check the instance's recovery window to confirm the log chain covers **before 14:35**.
3. **Do not immediately overwrite production.** Create a recovery instance or isolated clone via supported workflow.
4. Select a restore point **before the deletion**, accounting for time granularity and transaction commit.
5. Verify schema, row counts, foreign keys, business consistency, and audit data.
6. Choose a safe recovery approach: **copy back deleted rows**, or cut over to the new instance if the entire DB was corrupted; account for valid transactions after 14:35.
7. Reconcile external side effects like OSS objects, emails, and payments; **DB PITR does not undo external transactions**.
8. Record recovery duration, data loss, and update tests/runbooks.

For instance, if choosing between 14:34:59 and 14:35:01, you must know **the database timezone, clock sync, and transaction commit time**; never restore using your laptop's local clock and inadvertently lose valid transactions.

### 11.4. Backup Testing Must Be an Instance Configuration Requirement

| Criterion | Test Objective |
| --- | --- |
| File/instance restorable | Restored copy is accessible via private endpoint |
| Data integrity | Can query sample records; foreign keys valid |
| Recovery window | Backup/log points satisfy required RPO |
| Recovery duration | Actual RTO measured, not merely estimated |
| SQL/application compatibility | JDBC/ORM/migrations still run on restored DB |
| Encryption keys | Full KMS permissions for restore |
| Network | Restored instance placed in proper VPC/vSwitch |
| Billing | Plan in place to delete restored instance and surplus storage/backups |

## 12. Choosing Billing Method and Estimating Total Cost

### 12.1. Subscription, Pay-as-you-go, and Serverless

| Billing Method | Mechanism | Suitable For | Risks |
| --- | --- | --- | --- |
| **Subscription** | Prepaid by term, discounted for commitment | Steady, long-term production | Less flexible if needing early release |
| **Pay-as-you-go** | Pay per time/resource used, releasable anytime | Labs, dev/test, short loads, uncertain sizing | Forgetting cleanup keeps incurring charges |
| **Serverless RCU** | Compute scales automatically in RDS Capacity Units where engine/Region supports | Fluctuating/uneven loads, reducing idle cost | Must understand min/max RCU, scaling latency, non-free storage/backup |

**Source documentation note:** the Billing Overview page describes general billing options, while the 2026 **PostgreSQL Serverless** page also describes RCU instances. Therefore, **do not infer from a MySQL billing conversion table that PostgreSQL lacks serverless**. **Purchase and conversion** capabilities depend on engine/Region/edition; verify directly in the Console for the target combo.

### 12.2. Full Cost of an RDS Instance

\[
C_{\text{monthly}} =
C_{\text{compute/RCU}}
+ C_{\text{data storage}}
+ C_{\text{backup excess}}
+ C_{\text{read replicas/proxy}}
+ C_{\text{traffic}}
+ C_{\text{security/monitoring}}
+ C_{\text{operations}}.
\]

This model is **not the official pricing formula for every SKU**; compute/storage items may be bundled differently depending on billing method. Verify against the Pricing Calculator/Cost Center using **engine + edition + Region/Zone + instance type + storage + billing option**.

**Hypothetical example, not Alibaba Cloud pricing:**

- A pay-as-you-go instance has a converted compute rate of **\$0.20 USD/hour**.
- Running continuously **30 days × 24 hours = 720 hours**.
- Hypothetical compute cost `720 × 0.20 = $144 USD`.
- Hypothetical data storage 100 GiB × \$0.10 USD/GiB-month = **\$10 USD/month**.
- Before backup excess/egress/monitoring/read replicas, hypothetical total is **\$154 USD/month**.

If adding a read-only instance with its own compute/storage, **you cannot assume the cost remains \$154 USD**. If switching to HA, the HA SKU rate may already include the standby; do not double compute **if the HA unit price already covers the node pair**.

### 12.3. Commonly Overlooked Costs

- **Storage auto-expansion** can increase capacity and bills without shrinking automatically.
- **Long backup retention/extra log backups** exceeding free quotas incur charges.
- **Public outbound traffic**, cross-region replication, DTS data movement, and NAT can generate separate fees.
- **RDS read-only instances, proxies, dedicated network/security services** per configuration.
- **Advanced DMS functions**, audit logs, SLS, and CloudMonitor integrations if paid tiers are enabled.
- **Serverless min RCUs/pause behavior** depend on engine; do not assume “idle is always free”.
- **Subscription** carries term commitments; downsizing and refunds have restrictions.

### 12.4. Cost Governance

1. Apply tags `project=learning-platform`, `environment=lab|staging|prod`, `owner=<team>` per policy.
2. Set budgets and cost anomaly alerts; track **cost per transaction or active learner**, not just per-instance bills.
3. Review CPU/memory/IOPS reports regularly to detect overprovisioning.
4. Separate dev/test from production; **never reuse production RDS for labs** to save money.
5. Use read replicas only with clear read workloads and tolerance for lag.
6. Set backup/retention by RPO/RTO and compliance—do not cut arbitrarily to save money.
7. Check for leftover instances/backups after migrations or releases.
8. Schedule checks for **version EOL** and upgrade needs to avoid costly emergency migrations.

## 13. Hands-on: Selecting and Creating a Lab RDS MySQL with Private Connection

### 13.1. Objectives and Safe Scope

The lab illustrates **RDS MySQL** because it connects easily with Spring Boot. You do not have to choose MySQL if a real app needs PostgreSQL/SQL Server/MariaDB.

| Component | Example Value | Notes |
| --- | --- | --- |
| Environment | `lab` | Do not use real customer data |
| Region | **Singapore** `ap-southeast-1` if account supports SKU | App ECS/ACK and RDS in same Region/VPC |
| Engine | **MySQL 8.0 or 8.4** | Pick available version and test driver |
| Edition | **Basic** for non-critical lab | Do **not** use Basic as a production HA template |
| Billing | **Pay-as-you-go** | Set cleanup reminder and budget |
| Storage | Supported ESSD for the combo | Minimum valid capacity per Console, e.g., 20 GiB |
| Primary Zone | A Zone with a vSwitch | Do not pretend Basic has a standby |
| VPC | `learning-lab-vpc` | Dedicated VPC or approved lab VPC |
| DB instance name | `learning-rds-lab` | Resource display name, not the DNS endpoint |
| Logical database | `learning_app` | UTF-8/utf8mb4 |
| Account | `learning_app_user` | DML only on the lab DB |
| Access | **Private endpoint**, whitelist one app ECS IP/SG | Do not open `0.0.0.0/0` |
| Backup | Default data backup, verify log/PITR availability | Do not assume PITR works before the first backup |

If you want to test real failover, create **another lab using HA Edition** with an approved budget and quota; do not use Basic and claim you tested primary/standby.

### 13.2. Step 1 — Create RDS Instance via Console

1. Sign in with an **authorized RAM principal** to ApsaraDB RDS Console → Instances → Create Instance.
2. Choose **Billing Method = Pay-as-you-go**; verify Region and actual pricing.
3. Choose **Database Engine = MySQL**, **Major Version = 8.0/8.4** per console and driver tests.
4. Choose **Edition = Basic** for the lab; note why production should use HA if SLOs require it.
5. Choose an appropriate instance family/type and ESSD storage at supported capacity; do not guess defaults.
6. Choose **VPC**, vSwitch/Zone in the same Region as the app, setting network type to VPC.
7. Review available backup/encryption/storage/maintenance/parameter group options.
8. Add tags/instance display name; review the entire purchase summary **before confirming creation**.
9. After provisioning, inspect **Basic Information**: Instance ID, Engine/Version, Edition, Zone, class, storage, private endpoint, status Running.

**Creating an instance incurs charges.** This lesson provides the procedure and does not execute purchases or touch live Alibaba Cloud accounts. Never execute outside approved lab environments/accounts.

### 13.3. Step 2 — Create Logical DB and Account

Under the instance → **Databases** and **Accounts**:

1. Create `learning_app` with charset/collation matched to schema/driver.
2. Create standard account `learning_app_user` with a strong password from a secrets manager/vault.
3. Grant **DML** on `learning_app`; separate a migration account if DDL is needed.
4. Do not use root/high-privilege accounts as the database user in Spring Boot.
5. Record **instance ID, DB name, username, endpoint, port** in the secret/config registry without logging the password.

### 13.4. Step 3 — Configure Whitelist or Security Group

- Pick a lab ECS in the **same VPC/Region** capable of running the `mysql` CLI.
- In RDS → **Whitelist and SecGroup**, add the **specific private IP** of the ECS or a matching security group if supported by engine/Region/edition.
- Do **not** add both an overly broad CIDR and an SG thinking the SG narrows the whitelist.
- If SSL/TLS is enabled, download the matching CA certificate and configure the client for TLS.
- Test network reachability via DNS and TCP port before trying passwords:

~~~bash
# Run FROM an authorized lab ECS, not arbitrarily from the Internet.
getent hosts "<RDS_PRIVATE_ENDPOINT>"

# TCP check only; nc may not be preinstalled on all ECS images.
nc -vz "<RDS_PRIVATE_ENDPOINT>" 3306

# SSL mode/certificate must match what is enabled on RDS.
mysql -h "<RDS_PRIVATE_ENDPOINT>" -P 3306 \
  -u "learning_app_user" -p \
  --ssl-mode=VERIFY_IDENTITY \
  --ssl-ca="/path/to/rds-ca.pem" \
  learning_app
~~~

**Do not put the password right after `-p`** as it exposes it in shell history/process lists. If TLS or the CA is misconfigured, `VERIFY_IDENTITY` will fail; fix the setup first rather than disabling verification in production.

### 13.5. Step 4 — Create Sample Schema and Run Transactions

Once you have **DDL privileges via an authorized migration/admin account**, run the SQL script only in `learning_app`:

~~~sql
-- Run ONLY in lab database learning_app.
USE learning_app;

CREATE TABLE IF NOT EXISTS learners (
    learner_id BIGINT NOT NULL AUTO_INCREMENT,
    email VARCHAR(190) NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (learner_id),
    UNIQUE KEY uq_learners_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS courses (
    course_id BIGINT NOT NULL AUTO_INCREMENT,
    slug VARCHAR(120) NOT NULL,
    title VARCHAR(200) NOT NULL,
    PRIMARY KEY (course_id),
    UNIQUE KEY uq_courses_slug (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS enrollments (
    learner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (learner_id, course_id),
    CONSTRAINT fk_enroll_learner FOREIGN KEY (learner_id)
        REFERENCES learners (learner_id),
    CONSTRAINT fk_enroll_course FOREIGN KEY (course_id)
        REFERENCES courses (course_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

START TRANSACTION;

INSERT INTO learners (email, display_name)
VALUES ('student-lab@example.invalid', 'Lab Learner');

INSERT INTO courses (slug, title)
VALUES ('cloud-rds-basics', 'Alibaba Cloud RDS Basics');

INSERT INTO enrollments (learner_id, course_id)
SELECT l.learner_id, c.course_id
FROM learners l
JOIN courses c
WHERE l.email = 'student-lab@example.invalid'
  AND c.slug = 'cloud-rds-basics';

COMMIT;

SELECT l.email, c.title, e.enrolled_at
FROM enrollments e
JOIN learners l ON l.learner_id = e.learner_id
JOIN courses c ON c.course_id = e.course_id
WHERE l.email = 'student-lab@example.invalid';

EXPLAIN SELECT learner_id
FROM learners
WHERE email = 'student-lab@example.invalid';

SELECT VERSION() AS engine_version;
~~~

**The script is for a fresh/empty lab DB.** Running it a second time causes `UNIQUE` constraints to block duplicate sample data; that is expected uniqueness enforcement, not an RDS bug. A runtime app account with DML only **cannot execute `CREATE TABLE`**; use a separate migration account for DDL.

### 13.6. Step 5 — Connect from Spring Boot

Set JDBC `jdbc:mysql://<RDS_PRIVATE_ENDPOINT>:3306/learning_app`, username `learning_app_user`, and password via secret injection. Configure TLS matching CA/driver, a small Hikari connection pool for the lab (e.g., max 10), and UTC timezone.

Test:

1. GET API reading the existing learner.
2. POST creating an enrollment within a transaction.
3. Verify the unique key prevents duplicate enrollments.
4. Inspect slow SQL/`EXPLAIN`, using query parameters to prevent SQL injection.
5. If simulating connection drops, the app must recover connections without creating duplicate writes.
6. Do not write raw SQL containing emails/PII to production logs unless permitted.

### 13.7. Step 6 — Inspect Metrics and Backups

In the RDS Console, record:

| Metric/Component | Actual Observed Value |
| --- | --- |
| CPU utilization | CPU at idle and during SQL tests |
| Memory/freeable memory | Any buffer/cache pressure? |
| Active connections | Actual CLI + Spring Boot connections |
| IOPS/throughput/storage usage | Approaching class/storage ceilings? |
| Slow SQL | Any unexpected full scans? |
| Backup strategy | Data backup cycle, retention, log/PITR availability |
| SSL/whitelist | Endpoint protected as configured? |
| Bill | Compute, data storage, backup/storage accrued |

**Never drop tables to test PITR on a shared RDS.** To test restore, provision **another lab instance** from a backup/recovery point after cost approval, compare rows, and delete the test instance when done.

### 13.8. Step 7 — Controlled Cleanup

Finish by:

1. Stopping the lab Spring Boot client/workers; saving non-sensitive artifacts like scripts and test results.
2. Confirming the RDS belongs solely to the lab and holds no shared data.
3. Reviewing post-release backup policies and data retention needs; **do not release** if future restores are required.
4. Once authorized, release the pay-as-you-go lab instance by its exact ID.
5. Check for lingering **restore instances, read-only instances, proxies, retained backups, log services, and DTS tasks** incurring fees.
6. Check Billing/Cost Center after cleanup; remove temporary rules/secrets per policy, **without deleting shared VPCs/vSwitches**.
7. Document total cost and sizing lessons learned.

## 14. Selection Matrix: Three Architectural Scenarios

### 14.1. Low-Cost Dev/Test

| Criterion | Choice |
| --- | --- |
| Engine | MySQL or PostgreSQL per application |
| Version | Supported major with tested driver |
| Edition | **Basic** if downtime is acceptable |
| Class | Smallest general-purpose meeting test needs |
| Storage | Lowest supported ESSD tier, sufficient capacity |
| Region | Same as app environment, compliant with data rules |
| Network | Private VPC, single lab ECS whitelisted |
| Billing | Pay-as-you-go, budget alert, and cleanup |
| Backup | Default policy, test restore if needed |
| **Do not expect** | Production HA or DR from Basic alone |

### 14.2. Production OLTP for a Learning Platform

| Criterion | Recommended Option to Evaluate |
| --- | --- |
| Engine | MySQL/PostgreSQL per schema, team, and compatibility |
| Major | Long-term RDS-supported version, tested driver |
| Edition | **High-availability**, consider Multi-Zone |
| Class | Dedicated or general-purpose per benchmark |
| Storage | ESSD/Performance matching measured IOPS/latency |
| Region | Same Region as app, compliant with data residency |
| Network | Private endpoint, tight SG/whitelist, TLS |
| Accounts | Separate runtime DML, migration DDL, and DBA |
| Backup | Data+log/PITR matching RPO, periodic restore drills |
| Billing | Subscription if steady long-term load and cost-effective |
| Observability | CPU, connections, slow SQL, storage, failover, backups |

### 14.3. SaaS with Seasonal Exam Traffic Bursts

| Criterion | What to Verify |
| --- | --- |
| Engine | Same as app engine or compare migration cost |
| Load | Burst ratio, max QPS, time-to-scale, DB connections |
| Billing | **Serverless RCU** if engine/Region/edition combo supports it |
| HA | Corresponding serverless architecture and recovery/failover matrix |
| Scaling | Min/max RCUs, cold/pause behavior, auto-storage expansion |
| Cost | RCU-hours, storage, backup, logs, network, idle baseline |
| App | Pool/retry tuned for scaling, timeouts, duplicate writes |
| Guardrails | Max budget, connection cap, alarms on RCU/IOPS spikes |
| Fallback | Resize fixed-class or re-architect if latency/SLOs miss |

**Do not choose serverless merely for the word “serverless”.** Run a PoC on scale-up latency, minimum capacity floors, billing, and write-heavy performance.

## 15. Troubleshooting and Production Monitoring Criteria

### 15.1. Diagnosing Common Errors

| Symptom | Possible Cause | Inspection Steps |
| --- | --- | --- |
| App cannot connect to RDS | Different VPC/Region, wrong endpoint/port, RDS not Running | DNS, routes, RDS Basic Information |
| Connection timeout despite valid credentials | Blocked by whitelist/SG or broken network route | ECS private IP, firewall/SG, TCP test |
| `Access denied for user` | Wrong username/password/host grant | SQL account, RDS account grants, secret rotation |
| TLS certificate verification fails | Wrong CA, hostname mismatch, expired cert | CA download and connection string |
| Too many connections | App pool × replicas too high, connection leak | Active sessions, max connections, Hikari metrics |
| 90% CPU but low QPS | Bad queries, locks/contention, full scans | Slow SQL, `EXPLAIN`, query plans |
| Disk full despite small data tables | Binlog/WAL, replication slots, temp tables, indexes | Storage metrics, log management, and auto-expansion |
| Query p95 rises after upgrade | Optimizer/collation/SQL mode changed | Benchmark diff, `EXPLAIN`, minor/major version |
| High replica lag | Write load, slow replica, or network | Replication delay metric and query routing |
| Failover breaks app | Pool holds stale connections, unsafe retries | DNS, connection validation, logs |
| HA fails to recover dropped table | Logical error replicated | PITR restore from recovery point |
| Cannot restore to exact point | Missing log chain/insufficient retention | Backup strategy, PITR availability |
| RDS SQL Server missing feature | Unsupported license edition or version | SQL Server support matrix |
| Cannot create PostgreSQL extension | RDS disallows extension/superuser privilege | Supported extensions list |
| Cannot create chosen SKU | Region/Zone lacks capacity or unsupported combo | Purchase page and quotas, pick another class/Zone |
| Storage auto-expand spikes bill | Threshold and max capacity set too high | Storage history, alerts, and retention |
| Public endpoint probed/scanned | Overbroad whitelist, leaked credentials | Narrow IPs, TLS, rotate secrets, audit |
| Resize/upgrade causes disruption | Missing maintenance plan, switchover/restart | Scheduled events, app retries, rollout window |

### 15.2. Minimum Dashboard

| Layer | Metric | Operational Question |
| --- | --- | --- |
| DB availability | Instance Running, endpoint checks, failover events | Is the DB serving transactions? |
| Compute | CPU, free memory | Resource bottleneck or query issue? |
| Connections | Connections, failed connections, pool wait | Running out of connection slots? |
| SQL | Slow query count, p95/p99 latency, deadlocks, transaction duration | Where do schemas/indexes need tuning? |
| Storage | Capacity used/free, IOPS, throughput, latency | Disk full or I/O throttled? |
| Replication | Standby/replica health and lag per support | Are read replicas fresh enough? |
| Backup | Last successful data/log backup, recovery window | Can we restore? |
| Security | Login failures, whitelist/SG changes, account grants | Unauthorized access attempts? |
| Cost | Instance, backup, storage, read replicas, network | Is cost aligned with workload? |
| Release | Engine version, maintenance/scheduled events | Impending EOL/upgrade risk? |

You can use **RDS Monitoring, CloudMonitor, Database Autonomy Service (DAS), DMS, SLS/ActionTrail** depending on engine and Region availability. Do not assume all metrics are enabled out of the box; configure appropriate collectors/exporters.

## 16. Case Study Exercise and Summary

### 16.1. Decision Problem for an Education Platform

A Spring Boot system currently runs self-managed **MySQL 5.7** on ECS. It has 150 GiB of data, 60 GiB of indexes, and 8 app replicas each with a pool of 20 connections. Peak load is 1,200 queries/sec, 75% reads. Application SLO requires surviving a single-AZ outage; accidental deletions must be recoverable within 60 minutes with a maximum business RPO of 5 minutes. The company wants to cut manual database operations overhead.

**Tasks:**

1. Choose **RDS MySQL** or switch engines; state impacts on SQL dialect, JDBC, and migration.
2. Compare **MySQL 8.0 and 8.4** by compatibility, EOL/community lifecycle, extensions/kernel, and Regional availability.
3. Choose **HA Multi-Zone** over Basic, explaining why the standby does not serve reads automatically.
4. Consider a read-only instance given the 75% read ratio, specifying which data must read from the primary.
5. Propose an instance type/storage starting from benchmarks and working set, not just 1,200 QPS.
6. Project 12-month data at 5 GiB/month growth, plus headroom for indexes, logs, and migrations.
7. Calculate **8 × 20 = 160** potential connections and additional pools to account for.
8. Design Region/VPC/vSwitch and private endpoint from ECS/ACK, avoiding a public DB.
9. Assign runtime/DDL/reporting DB accounts and RAM operator roles; enable TLS and monitoring.
10. Plan full+log backups/PITR and test restoring to a point before a logical error.
11. Outline the upgrade/migration process from MySQL 5.7 to a newly supported version, ensuring rollback and data reconciliation.
12. Build a cost sheet covering HA, ESSD, backups, optional replicas, network, and monitoring.
13. Name three metrics proving the choice right after 30 days: p95 query latency, failover recovery time, cost per 1,000 transactions.
14. Simulate an RDS primary switchover in staging and verify application reconnect/idempotency.

### 16.2. Passing Criteria

| Criterion | Evidence |
| --- | --- |
| Engine | SQL/driver and extension compatibility tested |
| Version | EOL/major migration and rollback plan documented |
| Edition | Understands Basic/HA/Cluster; standby not confused with replica |
| Region/Zone | Meets data residency and multi-Zone HA |
| Resources | CPU/RAM/IOPS/storage backed by load tests |
| Security | Private network, whitelist/SG, SQL grants, and TLS |
| Backup | Recovery window/PITR and restore drill meet targets |
| Connection handling | Correct pool/reconnect/idempotency during failover |
| Cost | Includes compute, storage, backups, network, replicas, and alarms |
| Operations | Metrics, maintenance window, ownership, and runbook |
| Lab | Created DB/account/schema/queries on lab RDS |
| Safety | No destructive deletion or failover tests on shared DBs |

### 16.3. Self-Check Questions

1. How do engine, major version, and RDS instance differ?
2. Can one RDS instance host multiple logical databases?
3. Which four engines does ApsaraDB RDS support per the 2026 catalog?
4. Why shouldn't MySQL and MariaDB be treated as drop-in replacements just by swapping URLs?
5. Has MySQL 8.4 been announced as supported on RDS in 2026?
6. Does MySQL 5.7 community EOL mean RDS immediately shuts down?
7. Why shouldn't Basic Edition be chosen for apps with strict failover needs?
8. Does the standby in High-availability Edition serve app read queries?
9. How do Multi-Zone HA and cross-Region DR differ?
10. When an RDS primary fails over, does the app need to handle connection resets?
11. Why can 10 app replicas with a pool of 40 drive up to 400 RDS connections?
12. Should you scale CPU before inspecting `EXPLAIN` and slow SQL?
13. Will ESSD PL3 always speed up a query waiting on locks?
14. Does an RDS internal endpoint bypass IP whitelists and SQL permissions?
15. Why shouldn't `0.0.0.0/0` public access be granted to RDS?
16. Is a RAM admin account automatically a SQL admin?
17. Why can't HA recover an accidental `DELETE` that has already replicated?
18. How do data backup and log backup combine to enable PITR?
19. Does storage auto-expansion automatically shrink capacity when many rows are deleted?
20. How does Pay-as-you-go billing differ from Subscription and Serverless RCU?
21. Why must serverless availability be checked per engine/Region?
22. During a major version upgrade, does rolling back the app automatically revert the DB schema?

**Answer guide:** (1) DBMS software/version line/managed resource; (2) yes, sharing instance resources; (3) MySQL, PostgreSQL, SQL Server, MariaDB; (4) dialects/features differ; (5) yes, starting May 2026; (6) no, RDS extended support applies with limits; (7) single node lacks hot standby; (8) no in standard HA; (9) different Region fault domains; (10) yes; (11) pools add up; (12) no; (13) no; (14) no; (15) widens attack surface; (16) no; (17) logical errors replicate; (18) data snapshot + continuous logs; (19) no; (20) term commitment/usage-based/RCU-based; (21) support matrix varies; (22) no.

### 16.4. Summary

**Choosing a database instance properly means designing a data system operable for the long haul.** You must evaluate **engine and SQL compatibility**, major/minor lifecycles, HA edition, Region/VPC, storage/instance class, SQL accounts and TLS, backups/PITR, scaling, and total cost. For an online learning platform, RDS handles transactions while OSS stores media; Spring Boot apps use private endpoints, right-sized connection pools, and safe retries on failover.

**Successfully provisioning an instance does not prove the architecture works.** Only after load testing, restoring a backup into another environment, verifying failover/reconnect, measuring costs, and rehearsing upgrades do you have sufficient evidence for production.

### 16.5. Official Alibaba Cloud Reference Documentation

- [ApsaraDB RDS — Product overview and supported engines](https://www.alibabacloud.com/help/en/rds/)
- [ApsaraDB RDS — Getting started, engine/version overview](https://www.alibabacloud.com/help/en/rds/getting-started)
- [RDS MySQL — Create an instance and select edition/Region/network](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-apsaradb-rds-for-mysql-instance-1)
- [RDS PostgreSQL — Create an instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/create-an-apsaradb-rds-for-postgresql-instance)
- [RDS SQL Server — Create an instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/create-an-apsaradb-rds-for-sql-server-instance-1)
- [RDS MariaDB — Product introduction](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mariadb/what-is-apsaradb-rds-for-mariadb)
- [RDS MySQL — Editions and upgrade paths](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/product-editions/)
- [RDS MySQL — High-availability Edition and primary/secondary](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition)
- [RDS MySQL — 8.4 release notice (May 2026)](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/apsaradb-rds-for-mysql-supports-mysql-8-4)
- [RDS MySQL — Major version lifecycle](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/major-version-lifecycle-description)
- [RDS MySQL — Storage types](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/storage-types-for-apsaradb-rds-for-mysql/)
- [RDS — Storage type selection](https://www.alibabacloud.com/help/en/rds/product-overview/storage-types)
- [RDS MySQL — Instance types, CPU/RAM/IOPS/connections](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/specifications-2/)
- [RDS MySQL — Whitelist configuration](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Security group integration](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-security-group)
- [RDS MySQL — SSL/TLS encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-a-cloud-certificate-to-enable-ssl-encryption)
- [RDS MySQL — Backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide)
- [RDS MySQL — Configure PITR policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection)
- [RDS MySQL — Minor engine version upgrades](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/update-the-minor-engine-version-of-an-apsaradb-rds-for-mysql-instance)
- [RDS PostgreSQL — Serverless instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/create-a-serverless-apsaradb-rds-for-postgresql-instance)
- [RDS PostgreSQL — Automatic storage expansion](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/configure-automatic-storage-expansion-for-an-apsaradb-rds-for-postgresql-instance)
- [RDS — Billing overview](https://www.alibabacloud.com/help/en/rds/product-overview/billing-overview)
- [RDS — Scaling instance capacity](https://www.alibabacloud.com/help/en/rds/support/how-do-i-scale-an-apsaradb-rds-instance)
