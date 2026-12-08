# Choosing ApsaraDB RDS, PolarDB, and OceanBase on Alibaba Cloud

> **Chapter:** Relational Databases
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Learning Context:** Learn to build and operate applications on Alibaba Cloud, from accounts, permissions, VPC, ECS, OSS, and databases to containers, serverless, and event integration. Practice designing secure, scalable infrastructure, monitoring, and cost control.

When building an online learning platform with Spring Boot on ECS or ACK, course data, orders, student progress, and payments need to be stored in a relational database. Alibaba Cloud offers notable options: **ApsaraDB RDS**, **PolarDB**, and **OceanBase**. All three handle tabular data and support transactions, but they differ in **scaling architecture, SQL ecosystem, provisioning model, cost, operability, and migration risk**.

A good choice is not the product with the highest marketing numbers. It is the option that satisfies **transactional correctness, actual workload, RPO/RTO, latency, compatibility requirements, operational resources, and total cost of ownership (TCO)** over the expected lifecycle.

**Note as of 29/11/2026:** the name **ApsaraDB for OceanBase** appears in many legacy documents, but the product under Alibaba Cloud's direct database channel has been announced as **discontinued for new purchases and moved to OceanBase Cloud on Alibaba Cloud Marketplace**. This lesson clearly distinguishes **OceanBase Database** capabilities from the **purchasing and service support channel**; it does not recommend that learners buy new instances through the legacy product portal.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain the role of relational databases in a Spring Boot + ECS/ACK + OSS architecture, as distinct from block/file/object storage.
2. Distinguish **ApsaraDB RDS** as a managed service for popular engines, **PolarDB** as a cloud-native database family, and **OceanBase** as a multi-tenant distributed database with MySQL/Oracle modes.
3. Identify the **MySQL, PostgreSQL, SQL Server, and MariaDB** engines in RDS; and the variants **PolarDB for MySQL, PolarDB for PostgreSQL, PolarDB for PostgreSQL (Compatible with Oracle)**, and **PolarDB for Xscale/PolarDB-X**.
4. Explain **primary/standby**, **read-only replica**, **compute–storage separation**, **shared storage**, **shared-nothing**, **sharding**, **tenant**, **quorum/Paxos**, and **HTAP** at a decision-making level.
5. Describe **read replica lag** risks and read consistency levels when splitting reads and writes.
6. Evaluate requirements for **RPO/RTO, multi-AZ HA, backup/PITR, multi-Region DR, data durability, and application failover**, avoiding confusing HA with backup.
7. Select a service based on **engine compatibility, data size, QPS/TPS, read/write ratio, scalability, and operations organization**.
8. Design private connectivity, firewalls/whitelists, least-privilege database accounts, TLS, encryption, secrets, and SQL observability.
9. Plan benchmarks and migrations, verifying performance, consistency, and rollback before cutover.
10. Recognize important commercial changes to OceanBase Cloud via **Alibaba Cloud Marketplace** from 2025 to 2027.

## 2. Mandatory OceanBase Product Update to Know Before Choosing

The announcement **“Service Update: ApsaraDB for OceanBase Moving to Alibaba Cloud Marketplace”**, published on **30/12/2024**, describes moving OceanBase Cloud to the Marketplace channel as OceanBase operates as an independent provider. Official roadmap:

| Milestone | Impact on **ApsaraDB for OceanBase on the legacy channel** |
|---|---|
| **01/04/2025** | New customers cannot purchase via the legacy Alibaba Cloud database product portal; purchase OceanBase Cloud via Marketplace |
| **01/01/2026** | Existing customers cannot purchase **new instances** via the legacy portal |
| **01/01/2027** | According to the notice, subscription renewals and version updates on the legacy portal stop |
| **01/07/2027** | According to the published schedule, complete service termination via the legacy portal, including console, support, and tickets |

The notice also mentions the option to transition services to **OceanBase Cloud on Marketplace** during the transition period, primarily changing the **management console and service provider**; existing customers should contact the provider to determine the transition method and support responsibilities for their contract.

**Implications for the lesson:**

- **New customers:** when considering OceanBase, evaluate **OceanBase Cloud provided by OceanBase on Alibaba Cloud Marketplace**, including actual Region/SLA/contract/support conditions; do **not** follow screenshots of the legacy ApsaraDB for OceanBase purchase console in older documentation.
- **Customers with remaining legacy instances:** do not build new plans depending on the legacy channel after 2027; verify transition status, backups, security, endpoints, IAM permissions, and incident ownership before the end-of-service milestone.
- **Technically:** OceanBase Database still has distributed capabilities, multi-tenancy, and MySQL/Oracle compatibility; the change here is the **service channel**, not a conclusion that OceanBase technology has ceased to exist.
- **Legally/financially:** Marketplace may have different billing, contracts, accounts, and SLA/support processes than RDS/PolarDB self-managed by Alibaba Cloud. You must verify rather than assuming the same policy.

Sources: [Alibaba Cloud Official Notice on 30/12/2024](https://www.alibabacloud.com/en/notice/service_update_apsaradb_for_oceanbase_moving_to_alibaba_cloud_marketplace_435) and [OceanBase Channel Migration Guide](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/oceanbase-switch-from-aliyun-official-website-channel-to-cloud-market). Legacy OceanBase documents labeled **Deprecated** remain useful for studying concepts, but **must not be used as evidence that purchases are still available on the legacy channel**.

## 3. Selection Questions Start from Workload, Not Product Labels

Suppose an online learning platform has:

- 200,000 registered users, growing during enrollment seasons.
- Spring Boot/ACK API serving course search, lesson viewing, and payments.
- Data requiring consistent transactions: enrollments, payments, course progress.
- Baseline load of 500 requests/second, peaking at 3,000 requests/second, though only a fraction of requests hit the database.
- Initial relational data of 100 GiB, gradually growing to 1 TiB over several years.
- 80% of SQL statements are reads, 20% writes; plus some heavy reports.
- Maximum RPO of 15 minutes and target RTO of 30 minutes (*these are **hypothetical** values for design practice, not product SLAs*).

**You cannot choose a database solely from “3,000 requests/second”.** You need to measure SQL queries per HTTP request, cardinality, indexes, transaction duration, concurrency, IOPS, network round-trips, buffer memory, and the hardest queries. A `SELECT` by primary key is very different from an 8-table `JOIN` and `GROUP BY` across tens of millions of rows.

Minimum intake questionnaire:

| Requirement Group | Questions Requiring Evidence |
|---|---|
| Ecosystem | Is the app using MySQL, PostgreSQL, SQL Server, MariaDB, or Oracle? Which drivers/extensions/procedures? |
| Correctness | Does it need ACID, unique constraints, foreign keys, consistent read-after-write, or distributed transactions? |
| Load | TPS, QPS, P95/P99 SQL latency, connection count, read/write mix, transaction hot spots? |
| Capacity | Data + indexes + logs + backups today, growth rate, and retention? |
| Scaling | Does it only need more vCPU/RO replicas, or does it genuinely need sharding and distributed writes? |
| Availability | Is losing one AZ acceptable? Specific RPO/RTO? Cross-Region DR model? |
| Migration | Must JDBC/SQL semantics, ORM, charset, timezone, collation, triggers, and stored procedures be preserved? |
| Security | VPC/private endpoint, encryption/TLS, access control, audit, residency, KMS, and secrets? |
| Cost | Monthly budget, backup, proxy, replica, traffic, migration tool, and labor costs? |
| Operations | Does the team have distributed systems/DBA specialists? Who owns incidents/vendor support? |

## 4. Foundational Terminology to Understand

### 4.1. OLTP, OLAP, and HTAP

- **OLTP (Online Transaction Processing):** very many short, small transactions involving inserts/updates and requiring strict correctness. Examples: recording enrollments, deducting seat quotas, payments.
- **OLAP (Online Analytical Processing):** scanning/aggregating large datasets, computing KPIs, cohorts, revenue, multi-month reports.
- **HTAP (Hybrid Transactional/Analytical Processing):** serving both transactions and analytics concurrently using architectures/features optimized for both workload classes, without needing to maintain two completely independent data sources for every case.

**Saying a product supports HTAP does not mean every BI query should run alongside OLTP.** You must benchmark CPU/memory/I/O impact, workload isolation, consistency, and price. Data can be offloaded to AnalyticDB, a data warehouse, or a pipeline if SLOs and scale require it.

### 4.2. Scale-up, Read Scale-out, and Write Scale-out

| Scaling Type | Model | Strengths | Limitations |
|---|---|---|---|
| **Scale up (vertical)** | Increase CPU/RAM/IOPS of a single writer | Easy for existing applications | Configuration ceiling; changes can cause disruption |
| **Read scale-out** | Add read replicas/RO compute nodes | Reduces `SELECT` pressure | Does not directly increase write throughput; may read stale data |
| **Write scale-out/distributed** | Partition data/transactions across multiple shards/nodes | Increases write and data capacity across nodes | Cross-shard transactions/joins, partition hot spots, operational complexity |
| **Cache/queue/denormalization** | Reduce/decouple requests hitting the DB | Cheaper and requires fewer DB changes in many scenarios | Requires invalidation, consistency, and idempotency |

**Do not pick a distributed database just because “it will be big later”.** Try indexes, query tuning, caching, connection pooling, async processing, and read replicas before paying the complexity cost of distributed writes.

### 4.3. Primary, Standby, and Read-Only

- **Primary/writer:** receives write transactions.
- **HA standby/secondary:** replica for failover; **not open for reads by default**.
- **Read-only instance/node:** component serving `SELECT` queries from the application; may be billed separately and carries lag risk.
- **Cluster endpoint/proxy:** logical connection point coordinating read/write routing, health, and failover; **not every** product/edition has the same default capabilities.
- **PITR (Point-in-Time Recovery):** restoring to a specific point in time within the retained backup logs window; distinct from an HA replica.

In ApsaraDB RDS for MySQL High-availability Edition, the **secondary acts only as standby and does not serve reads**. To scale reads, you can add read-only instances or choose a supported Cluster Edition. With PolarDB for MySQL, a shared-storage cluster typically has a writer and multiple read-only nodes behind a proxy. With distributed OceanBase, data is partitioned and replicated across nodes/tenants; the same “one RDS standby” terminology does not apply to every combination.

## 5. ApsaraDB RDS — Popular Managed SQL Choice

**ApsaraDB RDS** provides managed databases based on popular engines:

- **RDS for MySQL**.
- **RDS for PostgreSQL**.
- **RDS for SQL Server**.
- **RDS for MariaDB**.

Alibaba Cloud manages the underlying infrastructure, patching according to service procedures, backups, certain HA mechanisms, and monitoring. The application remains responsible for **schemas, queries, indexes, database users, transactional correctness, secrets, and business data recovery**.

### 5.1. RDS MySQL Basic, High-availability, and Cluster Edition

| Edition | Topology | Is Secondary Readable? | Suitable For |
|---|---|---|---|
| **Basic** | Single DB node | None | Labs, dev/test, small projects **without high HA requirements** |
| **High-availability (HA)** | Primary + secondary for automatic failover | **No**; separate read-only instances are needed to scale reads | Common production APIs requiring HA |
| **Cluster Edition** | Primary + multiple secondaries supporting reads/failover per version | Can read from supported secondaries | Workloads needing both HA and heavy read traffic |

Do not automatically apply the MySQL Cluster Edition definition to PostgreSQL/SQL Server/MariaDB; check the exact **engine + version + Edition + Region**. Certain read replica/serverless features only exist in specific combinations. Remember that Basic **has no hot standby**; node failures or maintenance can cause longer outages than HA Edition.

### 5.2. When RDS Has an Advantage

1. The application is already written for a popular engine and wants **minimal changes to SQL/JDBC/ORM**.
2. Small/medium to large OLTP workloads **without evidence of needing distributed writes**.
3. The team wants familiar backup/PITR/maintenance mechanisms and clear cost and operations.
4. There is a requirement for **SQL Server** or **MariaDB**, which PolarDB/OceanBase do not offer as native engines.
5. Fast deployment is needed for a Spring Boot microservice with a dedicated database and standard scale-up/read replica requirements.

### 5.3. Limitations and Questions to Verify

- Single writer on most primary/secondary architectures; read replicas do not increase the number of writers.
- Features and pricing differ across Basic, HA, Cluster, Serverless, dedicated/general-purpose, and storage types.
- Scaling compute/storage can sometimes involve maintenance/cutover/connection resets; the app must retry safely.
- RDS does not grant OS root access like a self-managed database on ECS; extensions/plugins/parameters have limits.
- Creating a **read-only instance** does not mean app write queries automatically route to the right place; proxy/endpoints and consistency policies are required.
- Whitelists/SGs/VPCs must be checked, because RDS in a private VPC does not automatically allow every ECS in the VPC to connect.

Documentation: [RDS overview](https://www.alibabacloud.com/help/en/rds/product-overview/what-is-apsaradb-rds-what-is-apsaradb-rds), [RDS Editions](https://www.alibabacloud.com/help/en/rds/product-overview/product-editions), [RDS MySQL HA](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition).

## 6. PolarDB — A Cloud-Native Database Family, Not a Single Engine

PolarDB is a cloud-native service family compatible with multiple ecosystems. The architecture differs **across sub-products**:

| Product | Primary Model | Compatibility | Use Case Idea |
|---|---|---|---|
| **PolarDB for MySQL** | Compute/storage separation, multiple compute nodes sharing distributed storage | MySQL ecosystem | Read-heavy OLTP needing fast RO scaling and large storage |
| **PolarDB for PostgreSQL** | Shared storage in centralized deployment; separate distributed edition | PostgreSQL | PostgreSQL workloads, advanced extensions/SQL, compute read elasticity needs |
| **PolarDB for PostgreSQL (Compatible with Oracle)** | PostgreSQL base with Oracle compatibility layer | **High** compatibility with Oracle syntax, not native Oracle Database | Migrating apps/SQL from Oracle with assessment |
| **PolarDB for Xscale (PolarDB-X)** | **Shared-nothing**/distributed option, nodes shard data | MySQL ecosystem, compatibility level varies by edition | Large data/write loads needing horizontal scaling |

**Common confusion:** PolarDB for MySQL shared-storage is **not synonymous** with PolarDB-X shared-nothing. The two architectures serve different goals; specify the exact **engine, edition, and deployment topology** when comparing with OceanBase.

### 6.1. Shared-Storage: Separating Compute and Storage

```mermaid
flowchart TB
    App["Spring Boot / ACK\nJDBC pool"] --> PX["PolarDB cluster endpoint\nPolarProxy"]
    PX --> RW["Writer node\nRead/Write"]
    PX --> RO1["Read-only node A"]
    PX --> RO2["Read-only node B"]
    RW --> DS[("Shared distributed storage\nData + indexes")]
    RO1 --> DS
    RO2 --> DS
    MB["Metrics / backup / failover"] -.-> RW
    MB -.-> RO1
    MB -.-> RO2
```

In PolarDB for MySQL, the database proxy can automatically split reads and writes according to mode and consistency settings. Adding read-only nodes distributes `SELECT` queries without storing an independent physical data copy for **each** compute node as in traditional replication models. **Do not say “there is no replication”**: internal storage and data consistency are still managed by the service.

### 6.2. When PolarDB Fits Well

- **Read-heavy** MySQL/PostgreSQL workloads with sudden spikes, needing rapid read compute additions/spec changes.
- Large databases with growing storage where you want to decouple data growth rate from compute.
- Requirements for database proxy/read/write splitting and session/global consistency depending on engine/version.
- Needing optimized availability/elasticity for production workloads, accepting PolarDB tooling and billing models.
- Wanting to evaluate migrating from RDS MySQL/PostgreSQL when workloads exceed the limits of the current RDS edition.

### 6.3. Do Not Interpret “100% Compatibility” as Skipping Testing

Marketing documentation advertises high compatibility with MySQL/PostgreSQL; however, migrations still require testing:

- JDBC driver/version, `sql_mode`, charset/collation, timezone.
- Foreign keys, generated columns, JSON, window functions, CTEs, triggers, stored routines, stored functions.
- ORM dialect, Flyway/Liquibase migration scripts, read-after-write semantics.
- PostgreSQL extensions, Oracle-specific stored procedures, PL/SQL packages, and client protocols.
- Administrative privileges, parameter groups, binlog/CDC, replication limitations.
- Performance of **actual SQL** and understanding the execution plan/optimizer.

Oracle-compatible PolarDB for PostgreSQL is **not** a plug-and-play replacement for every Oracle application; run a compatibility assessment and POC with stored procedures/packages first.

### 6.4. PolarDB-X Is a Separate Distributed Option

**PolarDB for Xscale / PolarDB-X** uses a distributed/shared-nothing architecture, partitions data, scales out via data nodes, and supports distributed transactions and HTAP. 2026 documentation describes both Standard (centralized) and Enterprise (distributed) forms with differing levels of MySQL compatibility.

An application needing only 200 GiB and a few hundred TPS should not automatically pick PolarDB-X just because of the label “distributed”. When the business needs multi-terabyte/PB scale, write scale-out, massive transactions, or combined analytics, **evaluate PolarDB-X and OceanBase side by side**, examining partition strategy, cross-shard queries, consistency, failover, and cost.

Sources: [PolarDB product overview](https://www.alibabacloud.com/help/en/polardb/product-introduction), [PolarDB Quick Start updated 10/2026](https://www.alibabacloud.com/help/en/polardb/getting-started), [PolarDB-X architecture](https://www.alibabacloud.com/help/en/polardb/polardb-for-xscale/what-is-polardb-for-xscale).

## 7. OceanBase Database and OceanBase Cloud — Distributed, Multi-Tenant

**OceanBase Database** is designed as a distributed relational database where data is partitioned with multiple replicas to support transactional consistency, HA, and scale-out. The product supports **MySQL mode** and **Oracle mode**. The core management concepts are **cluster and tenant**.

### 7.1. Shared-Nothing, Partitions, and Paxos

```mermaid
flowchart TB
    API["Spring Boot / SDK / JDBC"] --> Proxy["OceanBase Proxy (OBProxy)\nendpoint to tenant"]
    Proxy --> T["Tenant: course_service\nMySQL-mode / Oracle-mode"]
    subgraph Nodes["Distributed cluster, multi-zone per deployment"]
      N1["OBServer A\nPartition P1 leader / replicas"]
      N2["OBServer B\nPartition P2 leader / replicas"]
      N3["OBServer C\nReplicas / quorum"]
    end
    T --> N1
    T --> N2
    T --> N3
    N1 <-->|"Log replication / quorum\nPaxos"| N2
    N2 <-->|"Log replication / quorum\nPaxos"| N3
```

The diagram is illustrative only: actual placement, replica count, leader, and quorum depend on the OceanBase version, deployment mode, zones, and partition/table policy. Do not assume every instance has three AZs or RPO=0 for every failure/Region.

- **Partition:** splits tables/data by key or engine plan; helps distribute load and storage.
- **Replica:** copy of data/logs to ensure availability/consistency; consensus via Paxos in applicable architectures.
- **Tenant:** logical resource-isolation unit with dedicated CPU/memory/I/O and databases, commonly used to separate multiple applications/customers within one cluster.
- **OBServer/OBProxy:** database service components and connection endpoints, not application Kubernetes Pods.
- **MySQL/Oracle mode:** SQL/protocol compatibility modes; **must not** be interpreted as running native MySQL Server or Oracle Database.

### 7.2. When OceanBase Is Worth Evaluating

1. Large data, high concurrency transactions, requiring **scale-out of both storage and write throughput** across multiple nodes.
2. Systems needing to isolate multiple tenants by resources, with requirements for data organization and noisy-neighbor control.
3. OLTP workloads with reporting/analytics needing HTAP on the same platform; cross-workload impact must be measured.
4. MySQL/Oracle applications with high transaction/availability demands that accept **thorough compatibility evaluation**.
5. The team has DBA/partner support capacity, and the **OceanBase Cloud Marketplace channel**, contract, Region/SLA are verified.

### 7.3. Underestimated Complexity and Costs

- Wrong partition keys create **hot partitions/hot tenants**, and distributed joins and cross-partition transactions are more expensive.
- Tenants have dedicated minimum resources/quotas; unbalanced allocation causes waste or impacts other workloads.
- Changing engines does not eliminate SQL tuning, index design, connection pooling, transaction duration, and data access patterns.
- MySQL mode does **not** promise every behavior of a given MySQL version is identical; Oracle mode does **not** guarantee every PL/SQL package, feature, or license/application contract.
- You must evaluate **operational API/console, vendor SLA, support tickets, billing, key management, backup/PITR, and export capabilities** of the current OceanBase Cloud Marketplace offering.
- Before running any instance creation commands for new users, check the active Marketplace offering in the actual Region; `ApsaraDB for OceanBase (Deprecated)` docs are for technical reference only.

Sources: [OceanBase Database features](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/product-introduction-features), [OceanBase cluster and tenant](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/user-guide-overview), [Marketplace migration notice](https://www.alibabacloud.com/en/notice/service_update_apsaradb_for_oceanbase_moving_to_alibaba_cloud_marketplace_435).

## 8. Comparison Table for Decision Making

| Criterion | **ApsaraDB RDS** | **PolarDB** | **OceanBase Database / OceanBase Cloud** |
|---|---|---|---|
| Nature | Managed database on popular engines | Cloud-native family, multiple engines/topologies | Distributed relational DB, multi-tenant |
| SQL ecosystem | MySQL, PostgreSQL, SQL Server, MariaDB | MySQL, PostgreSQL, Oracle-compatible; Xscale MySQL ecosystem | MySQL mode, Oracle mode |
| Common architecture | Primary/standby, RO instances/Cluster Edition per engine | Shared-storage + proxy for MySQL/PG centralized; Xscale distributed | Shared-nothing/distributed partitions + replicas + tenants |
| Read scaling | RO instances/Cluster secondaries depending on edition | Add RO compute nodes/proxy; distributed variants | Distribute replicas/tenants and scale-out per configuration |
| Write scaling | Mainly scale-up writer/app-level sharding | MySQL/PG centralized mainly single writer; Xscale distributed for scale-out | Distributed writes/transactions by partition and cluster |
| HA | HA/Cluster Edition, failover, multi-AZ configuration | Multi-node, multi-AZ HA per edition | Quorum/replica/deployment mode per instance |
| Portability | Easy for workloads on the same native engine | Good within the same ecosystem, requires testing | Needs evaluation of MySQL/Oracle mode and distributed semantics |
| Operational complexity | Low–medium | Medium; proxy/consistency and multiple editions | Higher with partitions, tenants, distributed SQL; separate vendor support |
| Cost | Instance compute/storage, backups, read-only, proxy, requests/add-ons | Compute nodes, storage, backups, proxy/SQL Explorer/add-ons | Per OceanBase Marketplace offer/contract, cluster/tenant/storage/backup/ops |
| Starting recommendation | **Good default for medium OLTP with familiar engines** | **Read-heavy/elasticity/large data in a matching ecosystem** | **True distributed scale with a POC/vendor plan** |
| 2026 Warning | Pick the right edition; do not use Basic for strict HA | Distinguish centralized PolarDB from PolarDB-X | **Legacy channel deprecated, moved to Marketplace** |

It is impossible to assert that one option has the **lowest latency or lowest TCO** across all workloads. Valid conclusions must rely on **benchmarks with the same dataset and requirements**, pricing per Region/edition, and operational risk.

## 9. Quick Decision Tree

```mermaid
flowchart TD
    A["Mandatory database engine/protocol?"] --> B{"Need native SQL Server\nor MariaDB?"}
    B -->|"Yes"| R["Corresponding ApsaraDB RDS engine"]
    B -->|"No"| C{"MySQL / PostgreSQL / Oracle?"}
    C -->|"PG, no distributed writes"| D{"Read + storage scaling\nor cloud-native elasticity?"}
    D -->|"Not yet needed"| RP["RDS for PostgreSQL"]
    D -->|"Needed"| PP["PolarDB for PostgreSQL"]
    C -->|"MySQL"| E{"Need write scale-out\nacross shards/nodes?"}
    E -->|"No"| F{"Current RDS edition meets\nSLOs and load?"}
    F -->|"Yes"| RM["RDS for MySQL HA/Cluster"]
    F -->|"No, need read elasticity"| PM["PolarDB for MySQL"]
    E -->|"Yes"| DIST["POC PolarDB-X and OceanBase"]
    C -->|"Oracle needing reduced dependency"| ORA["Evaluate PolarDB PG Oracle-compatible\nand OceanBase Oracle mode"]
    R --> Z["Benchmark + HA/PITR + Security\n+ TCO + migration tests"]
    RP --> Z
    PP --> Z
    RM --> Z
    PM --> Z
    DIST --> Z
    ORA --> Z
```

If the workload is purely batch analytics, the constraints may make **none of the three the best fit**; consider a data warehouse/OLAP such as AnalyticDB or MaxCompute depending on the problem. This lesson is limited to relational transactional databases.

## 10. Three Typical Scenarios

### 10.1. Group A: New LMS/API, 100 GiB, PostgreSQL, Moderate Load

Requirements: ACID transactions, a few thousand SQL/sec at peak, two AZs, queries optimized with indexes; no distributed writes needed.

**Initial candidate:** RDS for PostgreSQL with an appropriate HA edition. Benefits: native PG ecosystem, familiar migration/tooling, lean operations. **Next steps:** benchmark, verify RPO/RTO, backup/PITR, and plan read replicas if load increases.

Do not pick OceanBase merely for a “2 AZ” requirement; RDS HA solves basic requirements without introducing partitions/tenants into the application architecture.

### 10.2. Group B: MySQL App, 2 TiB, 10x Seasonal Read Spikes

Requirements: heavy reads of profiles/courses, enrollment writes centered on a single writer; needs fast read capacity adjustments and stable latency.

**Candidates:** PolarDB for MySQL (shared storage + proxy + RO nodes) compared against RDS MySQL HA/Cluster + read-only. Run a POC to measure query routing, read-after-write, session consistency, proxy/compute/storage costs, and scaling time.

If data is 2 TiB but write throughput is well handled by one writer, there is **no compelling reason** to adopt distributed sharding.

### 10.3. Group C: Large Payments/Orders, Growing Writes with Hot Partitions

Requirements: TB–PB of multi-tenant data, high write TPS, distributed transactions, frequent near-real-time reporting.

**Candidates:** PolarDB-X Distributed Edition and OceanBase Cloud (Marketplace). Define partition keys by tenant/order/customer, measure cross-shard transaction load, hot keys, DDL compatibility, throughput, recovery, cluster/tenant costs, and SLAs.

Do not assume “OceanBase/PolarDB-X is always faster than RDS” because distributed transactions on small workloads or frequent cross-shard joins incur overhead. Choose it only when **POC results and distributed requirements** demonstrate clear value.

## 11. Secure Spring Boot Deployment Architecture

```mermaid
flowchart TB
    Client["Web / Mobile HTTPS"] --> ALB["ALB / Ingress"]
    ALB --> AppA["Spring Boot API\nACK/ECS AZ-A"]
    ALB --> AppB["Spring Boot API\nACK/ECS AZ-B"]
    AppA --> Pool["JDBC HikariCP\nretry, timeout, TLS"]
    AppB --> Pool
    Pool --> Endpoint["Private DB endpoint\nPrimary / cluster endpoint"]
    Endpoint --> DB[("Choose one:\nRDS HA/Cluster\nPolarDB cluster\nOceanBase tenant")]
    DB --> Backups["Backups + PITR + restore drill"]
    DB --> Metrics["CloudMonitor / DAS / SQL audit\nslow queries + connections"]
    AppA --> OSS["OSS: files/media\ndo not store large BLOBs by default"]
    AppB --> OSS
    Secret["Secrets manager / KMS\nRAM role for retrieval"] -.-> AppA
    Secret -.-> AppB
```

**You cannot plug all three database types into the same endpoint simply by swapping one JDBC string.** The diagram shows mutually exclusive alternatives during selection. JDBC URLs, dialects, and protocols vary by engine/mode, and schema migrations must be tested separately.

### 11.1. Layered Permissions

- **RAM:** who can create/modify/delete instances/clusters, backups, whitelists, monitoring, and KMS.
- **Database accounts:** usernames and SQL grants for `SELECT/INSERT/UPDATE/DELETE` within the corresponding schema.
- **VPC/whitelists/security groups:** which network sources can reach the DB.
- **TLS and KMS/TDE:** protecting data in transit and at rest.
- **Application authorization:** which course users can read which information; not solved by RAM or the DBA alone.

Granting RAM `AliyunRDSFullAccess` to a Pod **does not mean** the Pod has SQL `SELECT` permission; conversely, a database account with `SELECT` cannot modify cloud backup settings via API.

### 11.2. HA, Multi-AZ, and DR Are Not Automatically the Same Thing

An HA instance can fail over within a Region; additional checks are needed:

1. Exact **Zones of primary/secondary** and whether the edition is multi-AZ.
2. RPO for node, AZ, and Region failures; synchronous/semi-synchronous/asynchronous replication behave differently.
3. Endpoint/connection resets and DNS/proxy failover times; JDBC pool retry/idempotency.
4. Backup and log retention for PITR in case of accidental deletion/bad schema changes.
5. Cross-region backups/replicas/DR for Region loss; actively chosen per SLO.
6. Stateless applications with enough nodes in other AZs to still reach the database.

**Replication also copies accidental deletions or bad SQL**; HA replicas do not replace backup/PITR. An RPO=0 or 99.99% SLA stated on a marketing page cannot be assumed as a guarantee for every edition, Zone, Region-loss scenario, and contract.

## 12. Read/Write Splitting and Consistency: Common Business Logic Pitfall

### 12.1. Transactional Consistency Matters More Than Read Latency

Application example:

```sql
-- SQL example using MySQL-family syntax, table created in lab.
START TRANSACTION;

INSERT INTO enrollments (student_id, course_id, status)
VALUES (1001, 9001, 'ENROLLED');

COMMIT;

-- If this SELECT goes through a lagging read-only replica,
-- the new record might not appear immediately.
SELECT status
FROM enrollments
WHERE student_id = 1001 AND course_id = 9001;
```

If `INSERT` succeeds but the immediate `SELECT` is routed to an asynchronous replica that has not yet applied the log, the UI might tell the student “not enrolled”. This is a **consistency/routing bug**, not necessarily a lost transaction.

### 12.2. PolarDB Proxy Offers Consistency Levels

PolarDB for MySQL with RO nodes supports levels such as **eventual**, **session**, **global**, and a high-performance global mode depending on version. In applicable models:

- **Eventual:** high read throughput, stale reads possible.
- **Session:** the same session can read its own writes; pooling/session semantics must be understood.
- **Global:** increases guarantees for reads across different sessions but may increase latency while waiting for RO catch-up.
- **Primary endpoint:** sends queries to the primary when simple/predictable behavior is needed, bounded by writer capacity.

Do not apply these exact names and guarantee levels verbatim to RDS proxy or OceanBase; check the specific engine/edition documentation.

### 12.3. Strategies in Spring Boot

1. For transactional operations (course enrollment, payment, reconciliation), keep read-after-write in the **same transaction/session** or use the writer endpoint if design requires.
2. For course catalog pages, tolerate a few seconds of stale data if consistency agreements allow.
3. Do not enable read/write splitting across all SQL without checking stored procedures, temp tables, session variables, locks, transactions, multi-statement batches, and JDBC pool behavior.
4. Measure **replica lag**, stale-read rate, and query routing metrics. When lag exceeds SLO, route to the writer or shed traffic per policy.
5. Evaluate whether session stickiness, idempotent retries, or a stronger read consistency mode is required.

Sources: [PolarDB for MySQL consistency levels](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/consistency-levels) and [PolarDB read/write splitting](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/read-or-write-splitting-2).
## 13. Capacity Sizing from Real SQL Workloads

### 13.1. Collect a Baseline Before Purchasing

To pick the right service and instance type, collect at least:

| Metric | Interpretation | Impact on Choice |
|---|---|---|
| `QPS`, `TPS` | SQL requests and transactions/sec, separate P95/P99 peaks | CPU/transaction engine capacity |
| `p95/p99 query latency` | SQL latency at target load, broken down by query type | Instance, indexes, proxy, and topology choice |
| Active connections | Executing connections, idle vs active, connection churn | HikariCP/DB connection capacity/proxy |
| CPU, memory, buffer/cache hit | CPU saturation, does working set fit in RAM? | Scale compute; index/cache tuning |
| Read/write ratio | SQL ratio by load and transaction, not just HTTP requests | Read-only nodes vs writer scaling |
| Storage/IOPS/throughput | Data + indexes + WAL/binlog/temp + growth rate | Disk/storage tier and I/O limits |
| Lock waits/deadlocks | Transaction contention, long-running transactions | Transaction/schema/query redesign |
| Replica lag | Delay during reads/HA and business impact | Consistency mode, traffic routing |
| Backup size & recovery speed | Full backup time, binlog/log retention, restore duration | RPO/RTO and storage cost |
| Growth forecast | 12–36 month data, retention, and tenant count | Architecture limits/scale path |

**Do not use the demo values 100 GiB / 3,000 req/s as real production estimates.** Gather metrics from running environments or load-test with a representative dataset, including hot tables, lock contention, batch writes, and concurrency.

### 13.2. Do Not Compare Costs by Equal vCPU Counts

RDS, PolarDB, and OceanBase have different architectures. “8 vCPU, 32 GiB” does not guarantee equal performance because:

- Engine optimizers, indexes, compression, caching, concurrency, and MVCC differ.
- Read/write proxies, distributed transactions, and network hops alter latency.
- Compute–storage separation, local SSD/ESSD, or multi-replica architectures have different throughput/billing.
- Adding an RO node only handles part of the SQL and does not reduce write pressure equally.
- Distributed queries consume resources across multiple nodes rather than simply dividing a bill evenly by total vCPUs.
- Performance support depends on instance type/family/edition and availability zone.

To compare fairly, measure **cost per successful business transaction** while meeting the same SLO, dataset, HA/backup, and concurrency; do not just compare core counts or storage price per GiB.

## 14. Availability: HA, Backup, PITR, and DR by Specific Failure

### 14.1. Four Incident Categories Requiring Separate Design

| Incident | Is HA Replica Alone Enough? | Mitigations |
|---|---|---|
| Loss of one DB node | Usually can fail over if edition/topology fits | Multi-node HA, connection retry, health checks |
| Loss of one AZ | Only if data/nodes/endpoints are truly multi-AZ and Region is healthy | Multi-AZ HA, multi-AZ network/app, drills |
| Accidental deletion or bad schema deploy | **No**, replication can propagate the error | Backup/PITR, audit, restore to new DB, and reconciliation |
| Full Region loss/account issue | Usually **no** with intra-Region replicas | Cross-region backup/DR, verify data and network/IAM in target Region |

**RPO** and **RTO** model:

- **RPO**: maximum minutes of data loss tolerated upon recovery.
- **RTO**: maximum time before the service resumes operating to business standards.
- **RPO=0 in one topology** does not mean protection against accidental deletion or full Region failure.
- **Successful failover** does not mean JDBC pools reconnect instantly; application retries, DNS caching, and in-flight transactions still require handling.

### 14.2. RPO Calculation Exercise

Suppose the target is **RPO=15 minutes**, full backup at 00:00, continuous log backups though retention and gaps may occur. If an incident writes bad data across a table at 14:10, you must pick a **recovery point before the bad statement** and replay valid subsequent transactions via reconciliation/CDC if the business requires it.

**Do not roll back a production database blindly on intuition.** For logical corruption incidents:

1. Preserve current evidence/backups.
2. Determine the incident timeline and boundary of corrupted data.
3. Restore to a **new instance/database** at an approved timestamp.
4. Check transaction invariants, application compatibility, and external data (OSS/queues).
5. Choose selective data repair, cutover, or PITR as planned.
6. Measure actual elapsed time and record achieved RPO/RTO.

For legacy OceanBase, 2026 backup/restore docs note **feature limitations by cluster/tenant instance type**; for OceanBase Cloud on Marketplace, verify backup/PITR directly in the new offer/contract and do **not** assume legacy ApsaraDB features apply. Source: [OceanBase backup and restore overview](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/backup-and-restoration-overview).

## 15. Controlling TCO and Operational Costs

### 15.1. Modeling Total Cost

A comparison model you can use:

```text
Monthly TCO =
    Primary/Writer Compute
  + Standby/Read-only/Distributed Compute
  + Database Data/Log/Temp Storage
  + Backup and PITR Retention
  + Proxy / SQL Audit / Performance Analytics
  + Network and Cross-region Replication
  + Migration / DTS / OMS / Data Validation
  + Monitoring / SLS / KMS / Secrets
  + DBA/Platform Operations and Vendor Support
  + Downtime Risk and Change-management Cost
```

**RDS:** billing may include subscription, pay-as-you-go, or Serverless for supported version combinations; compute/storage, read-only instances, backups, and add-ons have separate pricing rules.

**PolarDB:** many versions separate compute nodes and storage, charging for backup storage exceeding free quotas, SQL Explorer/audit, network, GDN, and serverless options by cluster type; Subscription often applies to compute rather than all costs.

**OceanBase Cloud on Marketplace:** costs depend on the **offer, cluster/tenant sizes, billing, deployment mode, SLA, backups, OMS, and support** published by the marketplace/vendor. Do not use legacy ApsaraDB OceanBase price tables as quotes for new contracts.

### 15.2. Quantitative Example — Completely Hypothetical

Suppose a lab option has cost components **entered by the team from the calculator**:

| Item | Option A (hypothetical USD/month) | Option B (hypothetical USD/month) |
|---|---:|---:|
| Writer/compute | 180 | 240 |
| HA/RO compute | 120 | 110 |
| Data + logs | 75 | 60 |
| Backup + audit | 30 | 45 |
| Network/monitoring | 35 | 35 |
| **Total** | **440** | **490** |

If Option B costs \$50/month more but handles additional request volume that A cannot, **B may optimize TCO per successful transaction**. If both satisfy SLOs and B brings no operational benefit, A may be more reasonable.

**The figures above are not 2026 Alibaba Cloud unit prices.** Before purchasing, retrieve Region, instance specification, storage category, retention, and quantity from the [Pricing/Billing Console](https://www.alibabacloud.com/pricing) or OceanBase Cloud Marketplace quote at decision time. Estimate costs for **3 scenarios**: normal, 3x peak, and DR/backup restore.

### 15.3. Easily Forgotten Line Items

- An RDS read-only instance still incurs charges even when read weight is set to **0**.
- Adding PolarDB RO nodes increases compute fees; storage and backup retention continue incurring fees.
- OceanBase requires allocating resources/tenants even if the workload does not always utilize them fully.
- Cross-region DR can incur replication/backup storage and bandwidth costs.
- Retaining SQL Audit/DAS/SQL Explorer/SLS logs too long can become significant.
- ACK/ECS node pools, NAT/PrivateLink/CEN/peering, and inter-region network egress.
- Backup/PITR tests create new recovery databases; charges accrue until cleaned up.
- Prolonged data migrations with full load + incremental sync running two databases in parallel can temporarily double costs.

## 16. Designing Private Connectivity, SQL Permissions, and Secrets

### 16.1. Networking Principles for ECS/ACK

For an RDS MySQL lab in the same Region/VPC:

1. Create the DB instance with **network type VPC**, selecting the same VPC as the application for straightforward private connectivity.
2. Use the DB's **internal endpoint**. Avoid public endpoints when the backend is in the same VPC.
3. Configure **IP whitelist or security group association** per engine/edition features. Do not add `0.0.0.0/0` just because the first connection fails.
4. If ACK Pods receive IPs from a pod vSwitch/CNI, determine the **actual source IP** reaching the DB rather than assuming it is the ECS node IP. Configure whitelists/SGs according to the CNI architecture and connection test results.
5. Restrict egress from the app to the DB port, use TLS, and verify certificates to protect data in transit.
6. When connecting from another VPC/Region/account, design VPC peering/CEN and clear routing/security rather than opening a public DB by habit.

**Whitelists/SGs grant network access, not SQL permissions.** The application still needs a database user/password (or another supported auth mechanism) and least-privilege grants.

### 16.2. Provisioning Database Users by Business Role

On a MySQL-compatible engine, illustrative example:

```sql
-- Run by an authorized DBA on a LAB DATABASE, do not use prod.
CREATE DATABASE IF NOT EXISTS course_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Create lab account only; host/user syntax must match the engine/managed service.
CREATE USER 'course_app'@'%' IDENTIFIED BY 'REPLACE_WITH_RANDOM_SECRET_FROM_MANAGER';

GRANT SELECT, INSERT, UPDATE, DELETE
ON course_lab.*
TO 'course_app'@'%';

-- A separate user for DDL migrations should be managed independently,
-- DO NOT grant CREATE/DROP/ALTER to runtime users by default.
SHOW GRANTS FOR 'course_app'@'%';
```

**Security:** the string in `CREATE USER` is a placeholder only; do **not** store real SQL passwords in Git, tickets, or shell history. In managed RDS, account creation can be done via the console as standard/privileged accounts; do not assume the app user has `CREATE USER` privileges.

`'course_app'@'%'` is a MySQL user host restriction, **not a replacement** for private networks, RDS whitelists, or TLS. For production, consider restricting hosts if the connection model has stable IPs and is feasible, and use strong passwords/rotation.

### 16.3. TLS and Secrets Management

- Enable TLS/SSL on the DB engine per guide, configuring clients to verify certificates/hostnames as needed.
- If CA/client certs exist, distribute them via approved secure mechanisms; do not bypass TLS checks with `trustServerCertificate=true` long-term in production.
- Store credentials in a secrets manager/KMS, grant minimal RAM permissions to ECS/ACK roles or RRSA, and never use root AccessKeys.
- Do not embed passwords in container images, committed `application.yml`, docker args, or `kubectl describe`-visible environment logs.
- Separate schema migration, runtime reader/writer, and reporting reader accounts.
- Enable auditing for DDL/data deletion and manage retention/redaction.

## 17. Lab A — Starting with ApsaraDB RDS for MySQL

**Objective:** create a managed MySQL database in a lab VPC, connect from ECS/ACK, write/read data with SQL, measure latency, and establish why RDS serves as the comparison baseline.

**Safety:** use an approved lab account/Region, synthetic data, and controlled budget. **RDS Basic Edition is only suitable for labs** or environments without strict HA needs; to test HA, select High-availability Edition, incurring the corresponding cost.

### 17.1. Prerequisites

- A lab VPC with an app subnet and DB subnet in a Region supporting RDS MySQL.
- A lab ECS or ACK Pod with network access to the private DB endpoint.
- RAM role/operator granted permissions to create/inspect RDS, databases/accounts, and whitelists as needed.
- Controlled secrets/access vault; no root AccessKeys.
- Budget and cleanup schedule for RDS/backups/endpoints after the exercise.
- Ability to run `mysql` CLI or DMS on an authorized account.

### 17.2. Creating an Instance via Console

In **ApsaraDB RDS console → Instances → Create Instance**:

1. Select **Engine = MySQL**, choosing a supported version and edition in the Region.
2. For a small lab, choose Basic to lower cost while noting **there is no hot standby**; to test HA, choose HA Edition.
3. Choose **pay-as-you-go** billing for short exercises, with storage type/spec sufficient for the synthetic dataset.
4. Choose a valid **VPC**, vSwitch, and Zone; verify private connectivity from ECS/ACK.
5. Set names/tags for auditability, e.g., `project=learning-lab`.
6. **Do not assign a public endpoint** unless specifically approved and tightly controlled.
7. Review **backup policy**, retention, encryption/TLS, and DB admin permissions.
8. Confirm instance creation and record **instance ID, Region, edition, engine/version, vSwitch, private endpoint** (do not record credentials).

Console UI may change; refer to [RDS MySQL instance creation](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-apsaradb-rds-for-mysql-instance-1) for current instructions.

### 17.3. Creating Database/Account and Whitelist

- In the RDS console, create schema `course_lab` and account `course_app`, granting read/write rights only on the lab schema.
- Whitelist only the actual private sources from the app. For ECS with managed SGs, you can associate an SG per RDS MySQL features; remember this SG allows **all ECS instances in that SG** per policy, not just one machine.
- Use the actual internal endpoint and port from the console. If the DB uses an SSL mode requiring a CA, download the CA from the official source for your Region/instance.

**Do not assume an ACK app can connect just because it is in the “same Region”.** It requires a routed network, whitelisted source IP, and database account.

### 17.4. Testing Connection with MySQL Client

From an ECS **authorized inside the lab VPC**:

```bash
# Use the real lab hostname and username. -p prompts securely rather than -pPASSWORD.
# --ssl-mode=VERIFY_IDENTITY requires a valid CA trust/exact hostname per config.
mysql \
  --host=<RDS_PRIVATE_ENDPOINT> \
  --port=3306 \
  --user=course_app \
  --password \
  --ssl-mode=VERIFY_IDENTITY \
  --ssl-ca=<PATH_TO_APPROVED_CA_CERTIFICATE> \
  course_lab
```

If TLS/CA is not properly configured yet, **do not disable verification in production just to make the connection succeed**; complete TLS/hostname setup first. If using DMS instead of CLI for the lab, still verify network, DB account, and audit.

Run the verification queries:

```sql
SELECT DATABASE(), CURRENT_USER(), NOW();

CREATE TABLE IF NOT EXISTS enrollments (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  student_id BIGINT NOT NULL,
  course_id BIGINT NOT NULL,
  status VARCHAR(24) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_student_course (student_id, course_id),
  INDEX idx_course_status (course_id, status)
);

START TRANSACTION;
INSERT INTO enrollments (student_id, course_id, status)
VALUES (1001, 9001, 'ENROLLED');
COMMIT;

SELECT id, student_id, course_id, status
FROM enrollments
WHERE student_id = 1001 AND course_id = 9001;
```

**Note:** the runtime `course_app` user from Section 16 only has DML privileges and **cannot run `CREATE TABLE`**. Therefore, the `CREATE TABLE` block must run under a **separate migration/DBA account** on the lab database, after which `course_app` executes the `INSERT`/`SELECT` statements. Do not grant DDL to runtime just to copy-paste the whole SQL block.

### 17.5. Checking Performance and Backups

- Record the execution plan for filtered `SELECT` queries, verifying which index is used.
- Run a small concurrency test using an approved test framework; never attack or stress production accounts.
- Measure CPU, connections, slow SQL, and disk metrics in RDS/DAS/CloudMonitor.
- Create a snapshot/backup using applicable RDS features, verify retention, and test **restoring to a new lab instance** without overwriting the source DB.
- Record elapsed time from starting restore until SQL/application reads the data correctly to get an observed RTO.
- Release the lab RDS and related resources when authorized; confirm post-delete backup retention policies.

**Pass criteria:** valid private + TLS connection, narrow SQL grants, accurate sample data, verified backup/restore, and clear understanding of Basic vs HA differences.

## 18. Spring Boot/JDBC Integration: Configuration by Engine

### 18.1. Using Environment Variables/Secrets Instead of Hardcoded Passwords

A **reference** Spring Boot configuration using environment variables/secret providers:

```yaml
spring:
  application:
    name: course-api
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_APP_USERNAME}
    password: ${DB_APP_PASSWORD}
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000
      max-lifetime: 1500000
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

Pool parameters are **lab baselines** only and must be sized based on instance max connections, Pod/ECS count, transaction duration, and connection reuse. For example, 30 Pods × 12 connections = **360 maximum expected connections for this workload alone**; you must also account for other apps, read-only pools, DBA/DMS, jobs, and reserve connections.

Do **not** enable `ddl-auto: update` in production for tightly governed schemas; DDL migrations should go through Flyway/Liquibase and change control. `DB_APP_PASSWORD` must be supplied by an appropriate secret store, never as a literal in Helm values/Git.

### 18.2. Example Connection URLs by Engine

| Engine/mode | URL Format | Notes |
|---|---|---|
| RDS MySQL | `jdbc:mysql://<RDS_HOST>:3306/course_lab` | MySQL JDBC driver, CA/TLS, charset/timezone |
| PolarDB for MySQL | `jdbc:mysql://<POLARDB_CLUSTER_ENDPOINT>:3306/course_lab` | Cluster endpoint/consistency/proxy mode must be chosen properly |
| RDS PostgreSQL | `jdbc:postgresql://<PG_HOST>:5432/course_lab` | PostgreSQL JDBC driver, schema/search_path, SSL |
| PolarDB for PostgreSQL | `jdbc:postgresql://<POLARDB_PG_ENDPOINT>:5432/course_lab` | Check extensions/driver/engine version |
| OceanBase MySQL mode | MySQL-protocol JDBC URL to OceanBase tenant/OBProxy endpoint | User/tenant syntax, version, mode, and vendor driver requirements |
| OceanBase Oracle mode | Oracle-compatible connection per provider driver/protocol guide | Do not assume MySQL URL or full native Oracle behavior |
| RDS SQL Server | `jdbc:sqlserver://<SQL_HOST>:1433;databaseName=course_lab` | Microsoft JDBC, encrypt/certificate, and SQL Server semantics |

**These are URL formats only**, not guaranteed endpoints or ports for every offer/version. Obtain real hosts, ports, user formats, and CAs from the **running product console**. For OceanBase Marketplace, check connection documentation from the **OceanBase Cloud provider**, rather than copying legacy hosts/ARNs.

### 18.3. Application-Level Safeguards

- Configure connection establishment timeouts/retries separately from SQL query timeouts.
- Only retry **idempotent transactions or those with anti-duplication tokens**; if a connection drops right after `COMMIT`, transaction status may be ambiguous.
- Enforce **unique constraints**, optimistic locking, and idempotency keys for payments/enrollments.
- Do not log AccessKeys, passwords, or sensitive SQL parameters in application logs.
- Use Hikari pool metrics (active/idle/pending) to distinguish database bottlenecks from app pool bottlenecks.
- For transactions needing immediate visibility of recent writes, verify the read consistency path instead of just adding more RO nodes.
- During database failover, the application may need to reconnect, invalidate stale sockets, and retry with backoff. Avoid holding transactions open for minutes.

## 19. Lab B — PolarDB for MySQL POC with Read-Heavy Workload

**Objective:** compare an RDS MySQL baseline against PolarDB for MySQL **on the same schema, dataset, and traffic**, without touching production data.

### 19.1. Preparation

- Region supporting the PolarDB for MySQL engine/edition under evaluation.
- A lab PolarDB cluster, **writer + at least one read-only node** if testing read/write splitting.
- Cluster endpoint/PolarProxy configured with an appropriate read/write mode; same private network as the app.
- Database `course_lab` and a user with lab-scoped privileges only.
- Dataset identical to RDS: tables, row counts, indexes, charset, and SQL casing.
- Organization-approved benchmark tool; control duration/concurrency to stay within quota/budget.

### 19.2. Running the POC One Variable at a Time

1. Connected to the primary/writer endpoint, run the same workload as RDS, recording TPS/latency/errors.
2. Connect to the **cluster endpoint** with read/write splitting, send an 80% read / 20% write workload; measure P95/P99 and per-node load.
3. Read a newly inserted record immediately, testing **session consistency** vs eventual; observe under multi-session connection pooling.
4. Add an RO compute node in the lab when supported by product/edition; record time-to-ready, latency, and cost change.
5. Run a representative `JOIN`/aggregate query to inspect optimizer, temp, sort, and I/O behavior.
6. Test backup/PITR and a restore drill on the PolarDB lab, not just queries.
7. Document all differences: syntax, collation, traces, parameters, proxy behavior, transaction retries.
8. Clean up lab RO nodes/cluster per policy, as storage/backups and compute incur separate charges.

### 19.3. Comparison Checklist

| Criterion | RDS MySQL Baseline | PolarDB POC | How to Conclude |
|---|---|---|---|
| P95 SELECT / UPDATE | Measured on RDS | Measured on same workload | Same SLA/network/dataset |
| Peak TPS | Measured | Measured | Do not use brochure numbers |
| Read-after-write | Tested | Tested per consistency mode | Is correctness met? |
| Failover/connection recovery | Safely tested | Safely tested | App RTO and retries |
| Time to scale RO | Measured | Measured | Volatility during peak hours |
| Storage growth and backup | Bill/metrics | Bill/metrics | 12–36 month TCO |
| SQL compatibility | Baseline | Run migration tests | Include procedures/ORM |
| Team ops | Documented runbook | Documented runbook | Who handles incidents? |

**The exercise does not require provisioning live servers if budget is unavailable**: you can submit a POC design and an expected-results table (clearly marked “not yet measured”); never fabricate benchmark numbers and report them as real.
## 20. Lab C — Evaluating OceanBase Cloud in Marketplace Without Legacy Purchases

**Objective:** learn how to evaluate a distributed relational database **without guiding new purchases through the deprecated ApsaraDB for OceanBase channel**.

### 20.1. Mandatory Research Before POC

1. Locate the current **OceanBase Cloud** offer on Alibaba Cloud Marketplace for your organization's account/Region.
2. Confirm the service provider, contract terms, SLA, support channel, deployment types, billing, backup/restore, KMS/secrets, networking, and Region coverage.
3. Verify **MySQL mode vs Oracle mode** requirements, JDBC driver/connection endpoint/tenant user format for current OceanBase Cloud.
4. Define **cluster vs tenant** and unit resources: if isolating multiple apps/customers, each tenant needs specific CPU/memory/I/O/billing plans.
5. Inspect table/primary key partitioning strategies. Benchmark **single-partition**, **cross-partition**, and **hot-partition** workloads.
6. Verify whether **OMS/DTS** migration tools support the current source/target pairs and engine versions; do not extrapolate from legacy guides.
7. Evaluate multi-zone RPO/RTO, replicas/quorum, and Region outage scenarios.
8. Plan export/offboarding to avoid vendor lock-in if products or contracts change.

**Do not execute a live purchase** in this exercise; adopting a new product requires commercial and security approval. If a company still runs legacy OceanBase, prioritize a channel transition plan before **01/07/2027**.

### 20.2. What Data Should a Distributed Benchmark Include?

Example `orders` table partitioned by `tenant_id` or `order_id` — engine-dependent; do not assume one partition syntax works across all variants:

- **Point lookup:** `WHERE tenant_id=? AND order_id=?`.
- **Local update:** write a transaction within a single partition.
- **Cross-tenant/report:** aggregate across multiple tenants/partitions.
- **Cross-partition transaction:** write across multiple tables/partitions and measure commit latency.
- **Hot key:** multiple writers updating the same account/inventory row.
- **Scale-out:** add resources/tenant units as supported by the product, recording rebalance time.
- **Node loss/failover:** only test on a vendor-supported lab with approved procedures; never intentionally break a live service cluster.

When comparing OceanBase with PolarDB-X, compare **the same partition logic, consistency guarantee, data size, failover scope, and actual resources**—never run a basic query on a 10,000-row table and conclude a distributed product is always faster.

## 21. Migration and Cutover: Correctness Before Speed

### 21.1. Common Paths

| Source | Candidate Target | Tool/Approach |
|---|---|---|
| Self-managed MySQL → RDS MySQL | Stay on MySQL | Full data import + binary log incremental via DTS/supported engine tools |
| RDS MySQL → PolarDB for MySQL | Stay in MySQL ecosystem | Official migration/upgrade procedure, DTS/clone path per edition |
| RDS PostgreSQL → PolarDB for PostgreSQL | Stay in PG ecosystem | Schema compatibility, supported full/incremental tools |
| Oracle → PolarDB PG Oracle-compatible | Convert Oracle syntax | Compatibility assessment, schema/procedure conversion, and testing |
| MySQL/Oracle → OceanBase Cloud | Distributed/compatible mode | OceanBase OMS or DTS per **current support matrix**, vendor migration plan |
| RDS MySQL → PolarDB-X | MySQL to distributed | DTS plus partition/distributed SQL evaluation |

**Data Transmission Service (DTS)** documentation frequently updates its source/target matrix and full load/incremental/CDC capabilities; check [supported database types](https://www.alibabacloud.com/help/en/dts/product-overview/supported-databases/) before designing. OceanBase's OMS has specific versions/task types; do not assume every cross-version/cross-cloud case is supported.

### 21.2. Standard Process from Assessment to Cutover

```mermaid
flowchart TD
    A["Inventory source DB\nengine, schema, data, SPs, jobs"] --> B["Compatibility assessment\nSQL dialect, types, drivers, extensions"]
    B --> C["Create destination lab\nprivate VPC, IAM, TLS, backups"]
    C --> D["Schema migration\nindexes, constraints, permissions"]
    D --> E["Full data load\nchecksums and row counts"]
    E --> F["Incremental sync / CDC\nmonitor lag and DDL"]
    F --> G["Shadow reads / integration tests\nlatency + business invariants"]
    G --> H{"Data checksum/lag/\nSLO acceptable?"}
    H -->|"No"| I["Investigate and repeat POC"]
    I --> E
    H -->|"Yes"| J["Cutover window\npause writes / drain + final sync"]
    J --> K["Switch endpoint/config\ncanary traffic"]
    K --> L{"Smoke, error rate,\nconsistency PASS?"}
    L -->|"No"| M["Rollback strategy\nreconcile writes, avoid silent data loss"]
    L -->|"Yes"| N["Observe + close\nkeep source read-only per retention"]
```

### 21.3. What Must Be Verified When Switching Engines

- **Schema:** data types, nullability, default values, identity/auto-increment/sequences, indexes, foreign keys, case sensitivity.
- **SQL dialect:** JSON, window functions, CTEs, upsert semantics, DDL syntax, stored procedures/functions, triggers.
- **Encoding/timezone:** UTF8MB4, timezone, locale, collation, and sort order.
- **Transactions:** isolation level, lock waits, deadlocks, retry/commit semantics, XA/distributed transactions if needed.
- **Data transfer:** row counts, range-based checksums, primary keys, duplicate detection, large BLOBs.
- **CDC:** binlog/WAL/log retention, replication lag, DDL compatibility, out-of-order events, and data type casts.
- **Application:** JDBC driver, ORM dialect, HikariCP, TLS, secrets, read/write splitting, health checks.
- **Operational:** backups/PITR, encryption/KMS, Region/SLA, audit, monitoring, incident escalation.
- **Business:** idempotency, reconciliation, invoice/payment correctness, cross-service events.

**Do not only compare `COUNT(*)`.** Two tables with identical row counts can still have missing or corrupted data. For critical data, compare checksums/hashes by partition/range and business invariants, plus content and uniqueness sampling.

### 21.4. Cutover and Data Rollback Are Not Trivial

Before cutover:

1. Ensure full + incremental sync has caught up with no unhandled DDL.
2. Choose a low-traffic window, pause writers or switch to read-only per runbook.
3. Record the **last source transaction/log position** and source/target checksums.
4. Switch endpoints/secrets via versioned config, and rolling-restart/reload the app.
5. Send smoke requests and verify paid transaction/enrollment invariants.
6. Monitor error budget/latency/locks/replica lag post-cutover.
7. Keep the source preserved per the approved retention period rather than deleting immediately to save money.

If the target has already accepted **new writes** and you revert to the old source, those writes **do not automatically return to the source**. You must have a reverse sync plan, outbox replay, transaction idempotency, or an approved recovery procedure—never just flip DNS and call it a rollback.

## 22. Service-Specific Monitoring and Operations

| Metric or Event | Why It Matters | RDS / PolarDB / OceanBase Considerations |
|---|---|---|
| CPU, memory, working set | Saturation, OOM, buffer misses | Instance/node/tenant scopes differ |
| QPS/TPS, p95/p99 SQL latency | Real user performance | Tag SQL fingerprints and query classes |
| Active connections/pool wait | Connection storms, pool exhaustion | Primary/proxy/tenant connection limits |
| Slow SQL/plan changes | Indexes, optimizer, and stats drift | DAS/SQL Explorer/OceanBase SQL diagnostics |
| Locks/deadlocks | Transaction contention | Long transactions, hotspots/cross-partition |
| Read replica lag/consistency waits | Stale reads or blocked reads | RDS RO, PolarDB proxy, OceanBase replicas per mode |
| Storage fullness, IOPS, latency | Throttling/write failure risk | Data/log/temp/backup accounted differently |
| Backup/log gaps, restore age | Is real RPO being met? | Backup jobs + PITR logs |
| HA failover and endpoint changes | Can the app reconnect? | Failover timeline and JDBC errors |
| Security/audit | DDL grants, public endpoints, whitelist changes | RAM/DB roles, ActionTrail, SQL audit |
| Billing spikes | Scale/RO/backup/proxy/tenant allocation | Cost Center + Marketplace invoice |

### 22.1. Minimum Dashboard for Product Selection

For a POC, build a time-windowed table:

```text
Workload: course-api [git commit, schema version, load profile]
Product/Edition: [RDS MySQL HA / PolarDB MySQL / OceanBase Cloud]
Region/AZ/VPC: [lab]
Instance/Cluster configuration: [CPU/RAM/node count/storage class]
Database dataset: [row counts, data GiB, index GiB]
Peak TPS / QPS: [...]
SQL p50 / p95 / p99: [...]
Connection pool wait p95: [...]
Read-after-write correctness: PASS/FAIL
RPO (measured/assumed): [...]
RTO restore/failover (measured): [...]
Monthly compute/storage/backup/network cost: [...]
Compatibility blockers: [...]
Operator and support owner: [...]
Decision / next test: [...]
```

**Do not include user data, private IPs, secrets, connection credentials, or full SQL containing PII in public reports.**

## 23. Troubleshooting: Isolate the Right Failure Layer Before Switching Databases

| Symptom | Likely Layer | Diagnosis |
|---|---|---|
| JDBC timeout right after creating RDS | VPC/route/whitelist/SG | Check Region, same-VPC/private endpoint, source IP, and port |
| `Access denied for user` | Database account/grants | User/host/password/schema/role; do not grant RAM admin to fix |
| Has RAM RDS permission but cannot run `SELECT` | Cloud vs SQL permissions differ | Create a database user with proper grants |
| SQL syntax error after migration | Compatibility/driver/version | Compare DDL, dialect, functions/procedures, charset |
| `SELECT` after `INSERT` misses new data | Read replica lag/proxy mode | Check read consistency, writer routing, transaction/session |
| RDS HA secondaries cannot serve reads | Confusing standby vs RO | Use read-only instances or an appropriate Cluster Edition |
| PolarDB RO nodes idle despite heavy `SELECT`s | Cluster endpoint/proxy/transaction routing | Check connection endpoint and read/write mode |
| Low CPU but rising p99 latency | Locks/IOPS/network/connection pool | Slow SQL, lock waits, disk latency, pool pending |
| App still slow after DB scale-out | Query plan/hot row/partition | Benchmark SQL and indexes, do not just add nodes |
| One OceanBase partition is hot | Partition key/data skew | Check distribution, partition policy, node/tenant load |
| OceanBase MySQL/Oracle mode procedure fails | Incomplete compatibility | Porting tests, SQL compatibility assessment |
| Legacy OceanBase purchase button missing | Product channel retired for new orders | Use OceanBase Cloud Marketplace, check contract |
| DB restore succeeds but API fails | Schema/app version, external data | Check Flyway/schema, OSS/events, and network |
| App holds stale connections after failover | Pool stale sockets/DNS cache | Connection validation, safe retry/backoff |
| Spike in 403s when app reads OSS from Pod | RAM/OSS, not necessarily DB | Check RRSA/STS/bucket policy separately |
| DB overloaded by > 1,000 Pod connections | Pool sizing / node count | Calculate total maximum Hikari connections |
| Costs rise after switching to PolarDB | Added RO nodes/backups/SQL Explorer | Billing breakdown and add-on permissions |
| OceanBase tenant throttled despite free cluster resources | Tenant resource limits/hotspots | Tenant quotas, cross-partition queries |
| DTS/OMS lag won't reach 0 before cutover | Source write rate, logs/network/DDL | Check task errors, throughput, data validation |

**Do not treat migrating from RDS to PolarDB/OceanBase as a patch for a missing SQL index.** Analyze execution plans and cardinality first.

## 24. Database Selection Test Matrix

| Test | Scenario | Result to Prove |
|---|---|---|
| T1 | Standard MySQL app, small data and moderate load | RDS MySQL HA meets SLO; no need for distributed DB |
| T2 | App requires SQL Server | RDS SQL Server is the native candidate; do not substitute PolarDB MySQL |
| T3 | RDS Basic loses its node | No hot standby like HA Edition |
| T4 | RDS HA secondary used directly for `SELECT` | Invalid for RDS MySQL HA; need RO instance/Cluster |
| T5 | PolarDB MySQL cluster with writer only, no RO node | Do not assume read splitting to RO occurs |
| T6 | PolarDB RO under heavy reads | Measure throughput gain and compute cost increase |
| T7 | Transaction just committed, read hits lagging RO | Can be stale; needs a consistency policy |
| T8 | PolarDB for PostgreSQL needs critical extensions | Check extension compatibility before selecting |
| T9 | PolarDB PG Oracle-compatible runs custom PL/SQL | Requires POC; do not assume 100% native Oracle |
| T10 | PolarDB-X distributed workload with low writes, many cross-shard joins | Measure overhead rather than relying on scale labels |
| T11 | OceanBase MySQL tenant given low CPU | Tenant limit can bottleneck even with spare cluster resources |
| T12 | OceanBase partition key creates hot partition | Uneven load distribution; needs redesign |
| T13 | Searching OceanBase Cloud on legacy 2026 DB portal | Do not use legacy purchase channel; check Marketplace |
| T14 | Legacy OceanBase without channel migration post-2026 | Needs transition plan before 2027 schedule |
| T15 | RDS private endpoint, whitelist missing app IP | Connection refused/timed out |
| T16 | DB user has `SELECT` only, attempts `DELETE` | Rejected per SQL grants |
| T17 | RAM user has RDS admin rights, DB user does not | Does not grant SQL query rights |
| T18 | Database HA failover in an approved lab | Measurable app reconnect/retry and RTO |
| T19 | Accidental deletion replicated to replica | Replica is not backup; PITR recovers |
| T20 | PITR restore to a new DB | Verify schema, row hashes, and application |
| T21 | Migrate MySQL → PolarDB, row counts match | Insufficient; test checksums + data invariants |
| T22 | Switch DB endpoint, target receives new writes, then roll back | Requires reverse sync/reconciliation |
| T23 | 30 Pods with Hikari max=12 | Account for ~360 max connections |
| T24 | SQL query p99 exceeds SLO on all 3 services | Query tuning may be the answer, not product name |
| T25 | New Region lacks an edition/storage type | Never assume availability before checking console/docs |
| T26 | Cheap price per vCPU but slow SQL p95 | Compare TCO per successful transaction |
| T27 | Cross-region DR selected | Test DB recovery, VPC/network, IAM, application |
| T28 | Backups exist but no restore test run | RTO/recoverability remain unproven |
| T29 | Database uses encryption/certs/secrets | Verify TLS, KMS, rotation, and scoped access |
| T30 | Heavy reporting workload impacts OLTP | Test read replica/HTAP/warehouse and check isolation |

**Tests T3/T18/T19/T22/T27 must only run in authorized lab environments**—never kill nodes, drop tables, or switch production just to “prove” something.

## 25. Comprehensive Case Study — Evidence-Based Decision Making

**Context:** a training management platform has 600,000 learners, storing enrollments/progress/invoices in MySQL 8.0, 800 GiB of data, growing 20% annually. The app runs Spring Boot on ACK, with document files on OSS. Daily peaks reach 10x normal traffic, mostly reading course lists, while payments require strict transactions. The engineering team has four backend developers and one platform operator; there is no dedicated DBA specializing in partitioning/sharding.

### 25.1. Selection Process

1. **Baseline:** gather current QPS/TPS/P95/P99/replica lag and top hot SQL queries.
2. **Evaluate RDS MySQL HA/Cluster:** is throughput and RPO/RTO sufficient? Are read-only instances needed?
3. **Evaluate PolarDB for MySQL:** run a shared-storage POC + 1–2 RO nodes, testing session/global consistency and peak scaling.
4. **Evaluate PolarDB-X/OceanBase:** only shortlist if there is genuine write scaling or distributed multi-tenant need; requires partition-key assessment.
5. **If considering OceanBase:** verify Marketplace offer, provider support, SLA, Region, and 2027 roadmap; do not plan new purchases on the legacy ApsaraDB OceanBase portal.
6. **Design private network:** ACK pod egress, DB whitelist, TLS, secrets, RAM/DB grants.
7. **Migration:** compatibility tests with Flyway, Hibernate, and real transactions; test CDC/dual-run and rollback plan.
8. **Benchmark:** normal load, 10x peak, and failover, comparing on identical dataset/constraints with adequate warm-up.
9. **TCO:** compute/RO/storage/backup/proxy/egress/ops/migration over 12–36 months.
10. **Decision:** choose the simplest option meeting SLOs, documenting upgrade triggers for the next 6–12 months.

### 25.2. Sample Decision Scorecard

The organization assigns weights by priority, for example:

| Criterion | Reference Weight | RDS | PolarDB | OceanBase Cloud |
|---|---:|---|---|---|
| MySQL/ORM compatibility | 25% | Measured from test | Measured from test | Measured from test |
| P95/P99 latency & TPS | 25% | Benchmark | Benchmark | Benchmark |
| HA/PITR/RPO/RTO | 20% | Verify edition | Verify topology | Verify offer/tenant/replica |
| 3-year TCO | 20% | Quote + Ops | Quote + Ops | Marketplace + support |
| Team expertise/migration | 10% | Estimated | Estimated | Estimated |

Scores must not be filled in by product reputation. Use sourced test results and mark **“Not Tested”** if evidence is missing. For this hypothetical workload, **RDS MySQL HA/Cluster or PolarDB MySQL** is a reasonable shortlist before attempting distributed testing.

### 25.3. Proposal Report Contents

```text
Decision ID / date:
Workload: course-api / Spring Boot
Current engine: MySQL 8.0 / schema version
Data & growth: 800 GiB / 20% per year (hypothetical)
Business SLO: RPO=..., RTO=..., p95 SQL=..., error budget=...
Peak read/write/TPS, concurrency:
Candidate engines + edition/Region:
Connection mode: VPC/private/TLS/whitelist
SQL compatibility: PASS/FAIL / blockers
Read consistency: eventual/session/global/primary as tested
HA and restore drill: measured RTO/RPO
Benchmarks: workload, tool, dataset, p95/p99, throughput
TCO: compute, storage, backups, proxy, network, migration, support
Security: RAM/database roles, KMS, secrets, audit
Vendor/channel: OceanBase Cloud Marketplace vs deprecated legacy
Decision and rationale:
Rollback/exit strategy:
Owner / next review:
```

## 26. Self-Check Questions

1. **Which native engines does ApsaraDB RDS support?** MySQL, PostgreSQL, SQL Server, and MariaDB depending on service/Region.
2. **How does RDS MySQL Basic differ from HA Edition?** Basic has a single node with no hot standby; HA has primary/secondary for failover.
3. **Does the secondary of RDS MySQL HA serve `SELECT` queries directly?** No; use separate read-only instances or an appropriate edition.
4. **How does PolarDB for MySQL typically scale reads?** Add read-only compute nodes behind the cluster endpoint/proxy and shared storage.
5. **Does centralized PolarDB for MySQL automatically distribute writes across multiple shards?** No; that is a different problem—see PolarDB-X/distributed.
6. **Do PolarDB-X and OceanBase share the same engine technology?** No. Both are distributed but differ in architecture/SQL semantics and vendor model.
7. **What are the main compatibility modes in OceanBase?** MySQL and Oracle; actual compatibility depth must be tested.
8. **What is a Tenant in OceanBase?** A logical resource/database isolation unit within a cluster, not simply a SQL user.
9. **Can new ApsaraDB for OceanBase instances be purchased from the legacy database portal in 2026?** No, per the published roadmap; evaluate OceanBase Cloud via Marketplace.
10. **What milestone marks the complete shutdown of ApsaraDB for OceanBase on the legacy channel?** **01/07/2027**.
11. **Does a read replica replace backups during accidental deletion?** No; errors can also replicate, requiring backup/PITR.
12. **How does PITR differ from failover?** PITR restores to a historical timestamp; failover moves active service to another node.
13. **Why is Spring Boot's connection count not just the number of backend endpoints?** Each Pod/instance maintains its own pool, so you multiply by total replicas/pool size.
14. **Does granting RAM RDS FullAccess to a Pod grant SQL `SELECT` permissions in the database?** No; cloud IAM differs from SQL grants.
15. **Is being in the same VPC enough to connect to RDS?** Not yet; whitelists/SGs, routes, user/password, TLS, and endpoints are also needed.
16. **Is a `SELECT` after `INSERT` from an RO replica guaranteed to see the new row immediately?** No, if there is replica lag; a consistency policy is required.
17. **Why is choosing a database by price/vCPU misleading?** Engine architectures, IOPS, caching, query plans, and concurrency vary.
18. **Can you trust “100% compatible” marketing and skip migration tests?** No; you must test engine versions, SQL dialects, procedures, ORMs, and data correctness.
19. **Is a distributed database necessarily faster than RDS for every small application?** No; cross-shard overhead can slow it down.
20. **Once writes have hit the target after cutover, can you simply point the endpoint back to the source to roll back?** Not safely without reverse sync or reconciliation.
21. **Does Deprecated on legacy OceanBase docs mean OceanBase Database is discontinued?** No; the purchasing/support channel changed, and OceanBase Cloud continues via Marketplace.
22. **When should you evaluate a data warehouse instead of all three RDBMS options?** When the workload is predominantly large-scan analytics/OLAP and needs isolation from transaction serving.

## 27. Official References (Verified as of 29/11/2026)

Selected links for learners to verify key claims. Before production deployment, re-check engine/Region/edition details and current commercial notices:

1. [ApsaraDB RDS — Product overview](https://www.alibabacloud.com/help/en/rds/product-overview/what-is-apsaradb-rds-what-is-apsaradb-rds): MySQL, PostgreSQL, SQL Server, MariaDB engines; managed operations.
2. [ApsaraDB RDS — Editions](https://www.alibabacloud.com/help/en/rds/product-overview/product-editions): Basic vs HA vs Cluster, readable secondaries.
3. [ApsaraDB RDS — RDS MySQL High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition): primary/secondary and automatic failover.
4. [ApsaraDB RDS — Billing overview](https://www.alibabacloud.com/help/en/rds/product-overview/billing-overview): subscription, pay-as-you-go, serverless by product.
5. [ApsaraDB RDS — Create a MySQL instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-apsaradb-rds-for-mysql-instance-1): engine/version, VPC, vSwitch, and storage.
6. [ApsaraDB RDS — Connect using CLI](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-a-client-or-cli-to-connect-to-an-apsaradb-rds-for-mysql-instance): private endpoint, whitelist, MySQL client.
7. [ApsaraDB RDS — Security group](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-security-group): associating ECS SG with RDS, limiting connections.
8. [PolarDB — Product overview](https://www.alibabacloud.com/help/en/polardb/product-introduction): MySQL/PostgreSQL/Oracle-compatible, PolarDB-X, and architecture.
9. [PolarDB — Quick Start 2026](https://www.alibabacloud.com/help/en/polardb/getting-started): versions and use cases.
10. [PolarDB — MySQL cluster endpoints](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connection-connection-endpoints): primary vs cluster endpoint.
11. [PolarDB — MySQL consistency levels](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/consistency-levels): eventual/session/global.
12. [PolarDB — PolarDB-X overview](https://www.alibabacloud.com/help/en/polardb/polardb-for-xscale/what-is-polardb-for-xscale): distributed/shared-nothing architecture and write scale-out.
13. [PolarDB — Billable items](https://www.alibabacloud.com/help/en/polardb/polardb-for-postgresql/billable-items-3): compute, storage, backup, audit.
14. [OceanBase — ApsaraDB for OceanBase migration notice (30/12/2024)](https://www.alibabacloud.com/en/notice/service_update_apsaradb_for_oceanbase_moving_to_alibaba_cloud_marketplace_435): Marketplace migration timeline and 2027 legacy shutdown.
15. [OceanBase — Channel migration guide](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/oceanbase-switch-from-aliyun-official-website-channel-to-cloud-market): management and support changes.
16. [OceanBase — Database features (legacy technical docs)](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/product-introduction-features): distributed transactions, replicas/Paxos, HTAP, multi-tenant, SQL compatibility.
17. [OceanBase — Tenant architecture](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/new-tenant): tenant isolation, CPU/memory/I/O.
18. [OceanBase — Backup overview (legacy technical docs)](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/backup-and-restoration-overview): backup/restore and limitations by instance type.
19. [Alibaba Cloud DTS — Supported databases and tasks](https://www.alibabacloud.com/help/en/dts/product-overview/supported-databases/): check migration/sync matrix and data validation.
20. [Alibaba Cloud DTS — Feature updates 2026](https://www.alibabacloud.com/help/en/dts/product-overview/2026): link/engine version changes.
21. [Alibaba Cloud — Pricing](https://www.alibabacloud.com/pricing): estimate by Region/SKU, does not replace OceanBase Cloud Marketplace quotes.

**Remember:** **RDS** is usually a clean, effective starting point when the application needs a familiar SQL engine with HA/PITR; **PolarDB** fits when cloud-native elasticity, shared-storage/read scaling, or a specific distributed variant is needed; **OceanBase Cloud** is worth evaluating when the problem requires distributed writes/multi-tenancy/HTAP and you have the resources to assess compatibility, operations, costs, and the Marketplace channel. Never select solely on labels like “cloud-native” or “distributed”: base decisions on **measured workload, data correctness, RPO/RTO, operability, and total cost of ownership**.
