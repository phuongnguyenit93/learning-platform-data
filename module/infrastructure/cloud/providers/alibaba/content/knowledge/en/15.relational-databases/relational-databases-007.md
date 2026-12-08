# OceanBase and Distributed Relational Data Challenges on Alibaba Cloud

## 1. Objectives and Context

In the **Relational Databases** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, learners already have the context of applications running on ECS, ACK, or serverless, connecting via VPC, storing files on OSS, and using RAM and monitoring tools to build secure, scalable services. When relational data grows from a few small tables to billions of rows, transaction volumes surge, and post-failure recovery demands tighten, the question is no longer just “add CPU/RAM to a single MySQL instance” but **how to distribute data and transactions while protecting consistency**.

**OceanBase Database** is a **shared-nothing** distributed relational database management system supporting SQL, ACID transactions, data partitioning, multiple replicas, and multi-tenancy. OceanBase offers **MySQL** or **Oracle** compatibility modes depending on tenant/edition and version. It is valuable when horizontal scaling, high availability, and heavy OLTP volumes are required; however, migrating to OceanBase does not automatically make every query faster or lower costs.

This lesson directly addresses **“OceanBase and Distributed Relational Data Challenges”**, covering:

1. Recognizing OceanBase Database, OceanBase Cloud, and service-channel status on Alibaba Cloud.
2. Understanding **OBServer, zone, cluster, tenant, resource unit, partition, tablet, log stream, leader/follower, and ODP**.
3. Analyzing replication mechanisms, Paxos quorum, failover, and availability boundaries.
4. Designing partition keys, local/global indexes, transaction locality, and SQL access patterns.
5. Distinguishing distributed transactions, MVCC, isolation levels, and cross-node consistency.
6. Comparing OceanBase against MySQL/RDS/PolarDB and application-level sharding.
7. Selecting suitable scenarios across e-commerce, payments, multi-tenant SaaS, or HTAP.
8. Connecting Java/Spring Boot apps to tenants securely via VPC, authentication, and connection pools.
9. Evaluating scaling, hotspots, benchmarking, monitoring, backup/PITR, migration, and costs.
10. Designing a hands-on lab with SQL, query evaluation, failure simulation, and a rollback plan.

**Principle:** OceanBase spans multiple releases. SQL examples in this lesson target a **MySQL-compatible tenant**, not Oracle mode; exact view names, index/partition syntax, and features must be verified against your actual version. All IOPS, QPS, latency, RPO/RTO, replica, and cost figures in educational examples **are not SLAs or quotas for a specific Alibaba Cloud SKU**.

## 2. 2026 Note: The OceanBase Delivery Channel on Alibaba Cloud Has Changed

Distinguish clearly:

- **OceanBase Database**: the distributed database software and architecture developed by OceanBase.
- **OceanBase Cloud**: the managed cloud database service operated by OceanBase.
- **ApsaraDB for OceanBase**: the service name sold via Alibaba Cloud's legacy database product channel; many Help Center pages are now marked **Deprecated**.
- **Alibaba Cloud Marketplace**: the channel to which OceanBase Cloud was moved per official announcement.

Per the **Service Update: ApsaraDB for OceanBase Moving to Alibaba Cloud Marketplace** notice dated **30/12/2024**, the timeline is:

| Milestone | Meaning per Notice |
| --- | --- |
| 01/10/2024 | Both parties aligned on positioning OceanBase Cloud as a Marketplace product |
| 31/12/2024 | Public beta began on Marketplace |
| 30/03/2025 | Target official launch of OceanBase Cloud on Marketplace |
| From 01/04/2025 | New customers can no longer buy ApsaraDB for OceanBase via the legacy database product portal |
| From 01/01/2026 | Existing customers can no longer buy new instances via the legacy portal |
| From 01/01/2027 | Planned stop of subscription renewals and version updates via the legacy channel |
| 01/07/2027 | Planned complete shutdown of ApsaraDB for OceanBase on the legacy portal, including Console/support/tickets |

**As of writing on 29/11/2026**, learners must not be instructed to buy new instances by default through the legacy ApsaraDB for OceanBase portal. When adopting a managed service, verify **OceanBase Cloud on Alibaba Cloud Marketplace**, including vendor terms, regions, VPC connectivity, backups, SLAs, pricing, and live support. Accounts still running legacy ApsaraDB for OceanBase instances must review a **channel migration plan** ahead of the 2027 milestones.

Official source: https://www.alibabacloud.com/en/notice/service_update_apsaradb_for_oceanbase_moving_to_alibaba_cloud_marketplace_435

**Lifecycle distinction:** the Deprecated label on the **legacy ApsaraDB for OceanBase channel** does not mean **OceanBase Database technology stopped developing**. This lesson continues teaching OceanBase architecture and data engineering; provisioning/Console sections emphasize verification procedures rather than UI steps that may no longer apply.

## 3. When Do Centralized Relational Databases Hit Limits?

A single MySQL instance can serve a great many workloads. Before choosing a distributed engine, prove the current bottleneck.

| Problem | Can MySQL/RDS Handle It First? | When to Consider OceanBase? |
| --- | --- | --- |
| High CPU from unindexed SQL | Tune queries/indexes and cache | Only if load still exceeds capacity after tuning |
| Continuous storage growth | Expand storage, archive, partition | Data/throughput must spread across multiple nodes |
| High concurrent OLTP transactions | Connection pools, schema, scale-up, read replicas | Write load and data outgrow a single-writer model |
| Single table with billions of rows | Partitioning, lifecycle, or archiving | Need SQL over distributed data with unified management |
| HA on host failure | Managed primary/standby and backups | Need multi-zone quorum/consistent scale-out per requirements |
| Multi-customer SaaS | Database/schema per tenant or row-level tenancy | Many tenants needing isolation + shared cluster resources |
| Transactional + aggregate queries | Read replicas, ETL/warehouse | Need HTAP within specific product and workload limits |
| Multi-region reads | Read replicas/CDN/cache | When distributed data model and consistency design fit |

**Key distinction:** adding read replicas to a centralized database scales **reads**, not independent **concurrent writes** to the same table. OceanBase uses partitioning, data distribution, and cross-node transaction processing to scale horizontally. However, if all transactions contend on **the exact same row**, adding nodes still cannot eliminate hot-row contention.

### 3.1. Assumptions to Verify

- Read/write ratio, TPS, p95/p99 latency, working set size, table/index footprint.
- How many joins/transactions frequently span multiple shards?
- Do queries carry clear partition keys?
- Does read/write consistency demand strong consistency or tolerate staleness?
- Target RTO/RPO for recovery time and max data loss?
- Does the team have skills to operate distributed SQL, backups, migrations, and incidents?
- Does the minimum cluster/quorum resource cost justify the business value?

Never treat “distributed” as a goal in itself. Measure SLOs/costs and compare against simpler options.

## 4. Architecture Overview: Shared-Nothing OceanBase Cluster

An OceanBase cluster comprises multiple **OBServer** nodes running the **`observer`** process, typically organized into **zones**. Each server has its own CPU, RAM, local disk, and SQL/transaction/storage components. Data is split into partitions/tablets and replicated per policy; **OceanBase Database Proxy (ODP/OBProxy)** helps clients route to the right node.

~~~mermaid
flowchart TD
    APP["Spring Boot / ECS / ACK workload"] --> ODP["OceanBase Database Proxy - ODP"]
    ODP --> A1
    ODP --> B1
    ODP --> C1
    subgraph ZONE_A["Zone A"]
      A1["OBServer A1 - SQL + transaction + storage"]
      A2["OBServer A2"]
    end
    subgraph ZONE_B["Zone B"]
      B1["OBServer B1"]
      B2["OBServer B2"]
    end
    subgraph ZONE_C["Zone C"]
      C1["OBServer C1"]
      C2["OBServer C2"]
    end
    A1 <-. "Log/replica consensus" .-> B1
    B1 <-. "Log/replica consensus" .-> C1
~~~

This diagram is a **logical model**, not a guarantee that every managed instance provisions six nodes. Real clusters vary in zone/node counts, replica types, and locality by configuration/edition.

### 4.1. OBServer

Each OBServer:
- Runs SQL execution, transaction, and storage engines.
- Stores data for assigned tablets/partitions.
- Maintains logs and replica states for log streams.
- Serves reads/writes depending on leader role, replica type, and consistency level.
- Participates in load balancing, elections, and failover.

**Shared-nothing** means each node owns independent local resources rather than all nodes sharing one cloud disk. This enables scaling out by distributing data and adding nodes, though network RPCs, replication, and rebalancing carry real costs.

### 4.2. Zone

A **Zone** is a logical unit for fault isolation and replica placement. It may correspond to an AZ/datacenter/rack depending on deployment—never automatically equate every zone with an Alibaba Cloud AZ in every edition.

A typical three-zone layout:
- Zone A: leader replicas for some log streams.
- Zone B: followers for those streams and leaders for other streams.
- Zone C: additional followers or leaders.
- Leadership positions balance across zones per placement policies/resources.

Saying “Zone A is the primary for all data” can be false when tenant/`primary_zone` or distributed layouts spread leadership across zones.

### 4.3. High-Level Request Lifecycle

~~~mermaid
sequenceDiagram
    participant A as Application
    participant P as ODP
    participant S as OBServer / SQL coordinator
    participant L as Log stream leader
    participant F as Quorum replicas
    A->>P: SQL over MySQL protocol
    P->>S: Route to suitable coordinator
    S->>L: Read/write operation on target tablet
    L->>F: Persist transaction logs via consensus
    F-->>L: Majority acknowledgements
    L-->>S: Result per transaction semantics
    S-->>P: SQL response
    P-->>A: Result/Commit or error
~~~

**Conceptual diagram:** a SQL read does not necessarily traverse log replication, and a distributed transaction may involve multiple participants/2PC. Exact flow depends on operation, isolation, and version.

## 5. Multi-Tenancy: Tenant, Resource Unit, and Resource Pool

A **Tenant** is a logical database instance inside an OceanBase cluster. Each tenant has:
- Its own databases/users/objects and permission boundary.
- Policy-allocated CPU, memory, I/O, and storage resources.
- Resources spread across a set of resource units/nodes.
- A SQL compatibility mode chosen at tenant creation.

OceanBase defines resource units (called **UNIT**) representing a slice of CPU/RAM/resources on one node, and **resource pools** grouping units assigned to a tenant. Depending on version, min/max CPU, memory, IOPS, log disk, and locality are configured via cluster/tenant settings.

~~~mermaid
flowchart TD
    CL["OceanBase cluster"]
    CL --> SYS["sys tenant - metadata/admin"]
    CL --> T1["Tenant sales_mysql - MySQL mode"]
    CL --> T2["Tenant billing_mysql - MySQL mode"]
    CL --> T3["Tenant legacy_oracle - Oracle mode if edition supports"]
    T1 --> U1["Resource pool CPU/RAM/I/O"]
    T2 --> U2["Resource pool CPU/RAM/I/O"]
    T3 --> U3["Resource pool CPU/RAM/I/O"]
~~~

### 5.1. Tenant vs Database and Schema

| Scope | OceanBase MySQL-Compatible | OceanBase Oracle-Compatible |
| --- | --- | --- |
| Tenant | Logical instance, SQL mode/resource isolation | Logical instance, Oracle mode per edition |
| Database/Schema | Can create databases inside tenant | Users and schemas tightly coupled per Oracle model |
| Users/permissions | Granted per user/database/table | Compatible user/schema/role management |
| Creating tables | Inside a specific database | Inside an appropriate schema |
| Resource sharing | Tenant/resource pool | Tenant/resource pool |

A **tenant is neither a Kubernetes namespace** nor merely a standard MySQL database/schema. A tenant is a logical SQL governance and resource-allocation boundary.

### 5.2. When to Separate Tenants?

- A SaaS customer requires dedicated SLOs/cost tracking/isolation.
- Billing workloads must be shielded from shopping analytics spikes.
- Test environments need strict CPU/RAM caps so they cannot starve production.
- One app requires an Oracle-compatible tenant while another uses MySQL-compatible.

Creating too many tenants incurs minimum memory overhead, resource unit fragmentation, admin toil, backups, and connection limits. Never create one tenant per end user without concrete capacity/isolation justification.

### 5.3. Resource Planning

Suppose a hypothetical cluster spans **3 zones**, each with **4 nodes**. A tenant's resource units across zones must align with quorum/locality. Sizing is not just summing total CPU and dividing evenly: memory, unit placement, log disk, and minimum quota limits can cause allocation to fail even when aggregate CPU appears free.

In managed OceanBase Cloud/Marketplace, permissions to alter tenants/units may differ from self-managed clusters. Never try creating tenants manually with arbitrary `sys` admin commands on managed services; use the authorized Console/API.

## 6. Data Replicas: Leader, Follower, Paxos, and Quorum

A core OceanBase principle is **consensus replication** on log streams holding data. In a common **3 full replicas** layout, a replica group has a leader and followers. Because commits require a majority of replicas to persist logs per protocol, the group survives losing one replica while preserving quorum.

With $N$ voting replicas, general majority quorum is:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Examples:

| Voting Replicas $N$ | Majority Quorum $Q$ | Max Tolerated Loss (Theoretical Quorum) |
| ---: | ---: | ---: |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

**Do not apply $N=3$ blindly to every cluster/tenant.** OceanBase supports various replica types and localities; only voting replicas participating in quorum under the real topology determine fault tolerance.

### 6.1. Leader Role

- Writes and strong-consistency reads on a tablet/log stream generally go through the leader per version semantics.
- The leader ships logs and collects acknowledgements from a majority.
- If the leader fails, the group elects a new leader when quorum/lease conditions permit.
- Clients may need to retry transactions or reconnect during failover.

Quorum prevents **two leaders committing conflicting states** during a network partition under consensus assumptions, yet does not eliminate all app errors or brief pauses during leader election.

### 6.2. Failover and Losing Quorum

Suppose 3 voting replicas sit in 3 independent failure domains A/B/C. Losing node A leaves B/C able to elect a leader and keep writing. If both A and B fail, only C remains—**short of the 2/3 majority**—so the system refuses unsafe minority commits rather than corrupting consistency.

**Consistency/availability trade-off during network partitions:** without quorum, reject writes rather than allowing split-brain commits on a minority and reconciling later.

### 6.3. RPO/RTO: Do Not Overstate Guarantees

Majority-replicated commits protect committed data per product semantics and config, yet claiming “OceanBase always delivers RPO=0 and seconds-level RTO for every failure” is overly broad. Distinguish:
- Intra-cluster failover while quorum holds.
- Full-region disaster recovery.
- Simultaneous multi-failure-domain outages.
- Human mistakes (bad `DELETE`) or logical corruption.
- DR replication to another cluster with asynchronous lag.

Determine RPO/RTO from **SLAs and live failover/restore drills** matching your topology, service tier, network, and workload. **Replication does not replace backups.**

## 7. Partition, Tablet, Log Stream: Where Does Data Live?

A SQL table can be divided by partitioning rules. In modern OceanBase:

- **Table partition:** logical subset of a table defined by a partition key.
- **Tablet:** physical/logical storage unit for data/indexes in the storage layer.
- **Log stream (LS):** group of tablets sharing replication/logging/failover semantics.
- **Replica:** copy of a log stream/tablets on nodes per locality.
- **Leader:** replica serving strongly consistent operations as specified.

~~~mermaid
flowchart TD
    TABLE["orders table"]
    TABLE --> P0["Partition 0"]
    TABLE --> P1["Partition 1"]
    TABLE --> P2["Partition 2"]
    TABLE --> P3["Partition 3"]
    P0 --> T0["Tablet 0"]
    P1 --> T1["Tablet 1"]
    P2 --> T2["Tablet 2"]
    P3 --> T3["Tablet 3"]
    T0 --> LS1["Log stream 1"]
    T1 --> LS1
    T2 --> LS2["Log stream 2"]
    T3 --> LS2
    LS1 --> REPL1["Consensus replicas across zones"]
    LS2 --> REPL2["Consensus replicas across zones"]
~~~

This diagram illustrates structural relationships only; **one partition does not necessarily own a dedicated log stream**, and tablet/LS counts vary by version, indexes, and load-balancing plans.

### 7.1. Automatic Partitioning Is Not Magic

An unpartitioned table can sit on a single partition/tablet. Adding OBServers will not turn one hot row into thousands of independent writable rows. A good partition key:
- Distributes rows and load relatively evenly.
- Appears in common queries to enable **partition pruning**.
- Minimizes transactions spanning multiple partitions.
- Preserves uniqueness/ordering/join needs.
- Scales and stays maintainable safely over time.

### 7.2. Partitioning Types

| Type | Example | Suitable For | Risks |
| --- | --- | --- | --- |
| **HASH** | By numeric `customer_id` | Spreading IDs, point lookups/OLTP | Time-range scans do not prune well |
| **KEY** | Strings or composite keys per version | Internal hash distribution | Buckets aren't simple modulo arithmetic |
| **RANGE** | By date/month or ID range | Time-window queries, dropping/archiving old periods | Hot newest partition, skew |
| **LIST** | By region/business unit | Finite category sets | Overly large categories or hard-to-change mappings |
| **Composite** | `RANGE(date)` + `HASH(customer_id)` | Combines lifecycle management and distribution | Higher complexity and partition counts |

In **MySQL mode**, certain OceanBase releases restrict `HASH` partition expressions and data types; the examples below use **`BIGINT customer_id`** for clarity. For string keys, consider `KEY` partitioning and verify DDL syntax against your exact version.

## 8. Example Design: HASH-Partitioned `orders` Table

An ordering system runs these queries:
- Fetch a customer's orders by `customer_id`.
- Fetch a specific order by `customer_id` + `order_id`.
- Update one order's status inside a transaction.
- Aggregate monthly orders via a separate pipeline/report.

### 8.1. MySQL-Compatible Tenant DDL (Illustrative)

~~~sql
-- Run only inside an authorized sandbox database/tenant.
-- Verify exact syntax against your OceanBase version.
CREATE TABLE orders (
    customer_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    order_status VARCHAR(24) NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    PRIMARY KEY (customer_id, order_id),
    KEY idx_customer_created (customer_id, created_at)
)
PARTITION BY HASH(customer_id) PARTITIONS 16;
~~~

Including **`customer_id` in the primary key** satisfies a key rule for partitioned tables and local uniqueness: the partition key must be part of primary/unique keys per engine rules. On OceanBase versions with explicit local/global index syntax, omitting `LOCAL` on `KEY` may default to local—verify in your target version's docs.

### 8.2. Queries With Partition Pruning

~~~sql
-- customer_id present: optimizer can prune to target partition.
SELECT order_id, order_status, total_amount
FROM orders
WHERE customer_id = 90123
  AND order_id = 700011;

-- Fetch recent orders for a given customer_id.
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 90123
ORDER BY created_at DESC
LIMIT 20;
~~~

With `HASH(customer_id)`, specifying `customer_id` narrows the partitions scanned. Actual speed still depends on indexes, statistics, physical placement, caching, and concurrency.

### 8.3. Scatter-Gather Prone Queries

~~~sql
-- Missing customer_id in predicate.
SELECT order_id, customer_id, order_status
FROM orders
WHERE order_id = 700011;

-- System-wide report without partition key filter.
SELECT currency, SUM(total_amount)
FROM orders
WHERE created_at >= '2026-11-01 00:00:00'
GROUP BY currency;
~~~

These may scan multiple partitions, run distributed aggregation, or require a **global index**. If such queries run very frequently, revisit the data model, indexes, read models/ETL, or partitioning strategy.

### 8.4. EXPLAIN and Plan Verification

~~~sql
EXPLAIN SELECT order_id, order_status
FROM orders
WHERE customer_id = 90123
  AND order_id = 700011;

EXPLAIN SELECT order_id, order_status
FROM orders
WHERE order_id = 700011;
~~~

In live plans, inspect **partition pruning**, partition counts, table/index scans, remote access, data exchanges, and estimated cost. `EXPLAIN` operator/column names change across versions; never assume every cluster outputs the exact same plan shape.

## 9. Local Indexes, Global Indexes, and Uniqueness

A tough question in distributed SQL is: **where must a unique key be unique?**

### 9.1. Local Index

A local index follows the base table's partitioning scheme. It typically:
- Has strong locality for partition-scoped queries.
- Simplifies partition operations and rebalancing.
- Carries lower write overhead than global indexes in many workloads.
- For a local **unique index**, uniqueness constraints must include the partition key per engine rules.

Logical example: partitioned by `customer_id`, a local unique key on `(customer_id, order_id)` guarantees `order_id` does not collide **within the same `customer_id`**.

### 9.2. Global Index

A global index has its own partitioning, allowing lookups by columns **excluding the base table's partition key**, at a cost:
- Index and base table partitions can live on different nodes.
- Writes may update both the base partition and a remote index partition.
- Adds RPCs and distributed transaction coordination.
- Index and base data must remain consistent across rebalances.
- Index creation/dropping/rebuilding and backups require capacity and migration planning.

~~~mermaid
flowchart LR
    Q["SELECT by order_id, customer_id unknown"] --> G["Global index on order_id"]
    G --> LOC["Lookup base location / primary key"]
    LOC --> BASE["orders partitioned by customer_id"]
    BASE --> RES["Result"]
~~~

Do not add global indexes on every column “just in case”. Decide based on real queries and `EXPLAIN`.

### 9.3. Designing Global Uniqueness

If business rules demand **`order_id` be globally unique system-wide**, composite PK `(customer_id, order_id)` alone **does not prevent** two different customers from receiving the same `order_id`. Options:
- Use a distributed ID generator with explicit uniqueness guarantees and collision checks.
- Use a **global unique index** if supported by engine/version and the write cost is acceptable.
- Maintain a mapping table (`order_id` → `customer_id`) with global uniqueness and consistent transactions.
- Require `customer_id` in order-manipulation APIs if that matches business identity.

Never confuse “`order_id` collisions are rare” with a DB-enforced constraint.

## 10. ODP / OBProxy and Cluster Connection Paths

**OceanBase Database Proxy (ODP/OBProxy)** is the access layer receiving SQL, managing connections, and routing to the right OBServer. ODP tracks data distribution metadata and routes queries to nodes holding target leaders, sparing clients from tracking partition leaders themselves.

~~~mermaid
flowchart TD
    APP["Spring Boot / ECS / ACK"] --> VIP["Managed ODP endpoint / load balancer"]
    VIP --> P1["ODP instance A"]
    VIP --> P2["ODP instance B"]
    P1 --> N1["OBServer node A"]
    P1 --> N2["OBServer node B"]
    P2 --> N2
    P2 --> N3["OBServer node C"]
~~~

### 10.1. Does ODP Solve All Routing Issues?

No. ODP improves connectivity and node selection, yet:
- SQL lacking a partition key still hits multiple partitions.
- Cross-partition joins still incur RPC/data exchange.
- Features incompatible with routing optimizations behave differently.
- When leaders move, ODP may briefly need to refresh metadata.
- A single ODP instance becomes a bottleneck or SPOF without HA.
- Read consistency and leader/follower routing still depend on client/ODP/version configs.

### 10.2. Direct vs Proxy Connections

| Connection Path | Typical Port in Self-Managed Deployments | Notes |
| --- | --- | --- |
| **ODP / OBProxy** | Typically 2883 | Managed deployments may expose custom ports/endpoints; use provided endpoint |
| **OBServer SQL** | Typically 2881 | Direct to node; inconvenient during failover/scaling |
| **Managed OceanBase Cloud** | Published per instance/tenant endpoint | May use different ports such as 3306; **never hardcode 2883** |

Numbers 2881/2883 are **common defaults in self-managed OceanBase docs**, not fixed constants across managed offerings.

### 10.3. Tenant Login Format via ODP

For a MySQL-compatible tenant, common ODP syntax is:

~~~text
username@tenant#cluster

Illustrative example:
app_user@shop_tenant#ob_cluster
~~~

Direct OBServer connections sometimes use **`username@tenant`**. Cloud providers may issue usernames or endpoints in different formats; **copy exact values from the Console/connection info** rather than guessing strings.

### 10.4. Private Routing

To connect ACK/ECS apps in the same region to OceanBase:
- Use private/VPC endpoints where supported by the provider and bound to the right VPC.
- Configure tight allowlists/Security Groups/network ACLs—never open to the entire Internet.
- Verify endpoint DNS resolves from the target vSwitch/VPC.
- Enable TLS with CA/hostname validation where supported.
- Configure JDBC connection pool retries/failover.
- Never embed passwords in images, URLs, or logs.

## 11. Distributed Transactions: ACID Beyond a Single Node

OceanBase supports transactions across distributed data. However, transactions spanning multiple partitions/nodes require extra coordination and round-trips compared to single-partition operations.

### 11.1. From SQL to Transaction Participants

~~~mermaid
sequenceDiagram
    participant APP as Application
    participant SQL as SQL coordinator
    participant PA as Partition/LS A
    participant PB as Partition/LS B
    APP->>SQL: BEGIN / UPDATE A / UPDATE B / COMMIT
    SQL->>PA: Prepare changes / transaction participant
    SQL->>PB: Prepare changes / transaction participant
    SQL->>PA: Coordinate via distributed txn protocol
    SQL->>PB: Coordinate via distributed txn protocol
    PA-->>SQL: Participant status
    PB-->>SQL: Participant status
    SQL-->>APP: COMMIT or error per semantics
~~~

OceanBase uses transaction coordinators/participants, **two-phase commit (2PC)**, and replicated logs to ensure atomicity across distributed transactions; exact optimizations and fast paths vary by version.

### 11.2. Why Locality Matters

Compare:
- **Transaction A:** updates one order row in one partition.
- **Transaction B:** updates order, inventory, and ledger across three partitions.
- **Transaction C:** joins multiple tables across partitions without filtering by partition key.

Total latency reflects SQL execution, RPCs, leader resolution, log persistence, lock waits, and commit coordination. There is no fixed rule like “cross-partition transactions are always 3x slower”—benchmark your workload.

### 11.3. Designing Locality for Related Tables

For instance, `orders` and `order_items` both partition by `customer_id`; queries/transactions specifying `customer_id` prune nicely on both. Still, **matching partition keys do not guarantee co-location on the same physical node**: optimizing physical co-location requires checking **tablegroups, resource placement/locality**, and version features, not DDL alone.

~~~sql
-- Illustrates logical grouping by customer_id only.
-- Table order_items should use the same partition dimension.
CREATE TABLE order_items (
    customer_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    line_no INT NOT NULL,
    sku_id BIGINT NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(18,2) NOT NULL,
    PRIMARY KEY (customer_id, order_id, line_no)
)
PARTITION BY HASH(customer_id) PARTITIONS 16;
~~~

If `inventory` partitions by `sku_id`, an order spanning multiple SKUs still needs a cross-partition transaction. Never “force” `inventory` onto `customer_id`, which would duplicate SKU rows and break correctness.

## 12. MVCC, Consistency, and Isolation

**Multi-Version Concurrency Control (MVCC)** retains multiple data versions to serve consistent concurrent reads. OceanBase uses a tenant-level **Global Timestamp Service (GTS)** to generate/coordinate timestamps per engine design; transactions and SQL isolation build on timestamps, locks, logs, and consensus.

### 12.1. Snapshot Reads

A transaction reading at timestamp $T$ observes permitted versions matching its consistency/isolation level. Simplified model:

\[
VisibleVersion(x,T)=\max\{v\mid commitTS(v)\le T\}
\]

This formula illustrates the snapshot principle only; real rules depend on transaction state, isolation level, and engine internals.

### 12.2. Isolation Levels to Verify

Key concepts:
- **Read Committed:** each statement may acquire a fresh snapshot.
- **Repeatable Read:** the transaction retains a consistent snapshot across its lifetime.
- **Serializable:** enforces stricter serializability, increasing contention/retries.

Supported levels and defaults **differ between MySQL/Oracle modes and versions**. Never pick Serializable assuming it is “safer with zero performance penalty”; measure lock waits, conflicts, deadlocks, and retries.

### 12.3. Strong Consistency vs Follower Reads

Strongly consistent operations generally read from leaders per version semantics. Some follower/replica-read setups support different consistency modes or read-only endpoints; **never assume follower reads reflect the latest write**.

For payment/order apps:
- Read-after-write within the flow must read accurately.
- Reporting queries can accept bounded staleness if business allows.
- Retries, idempotency, and clear transaction boundaries remain mandatory.

### 12.4. Multi-Tenancy Does Not Mean Cross-Tenant ACID Transactions

A transaction within one tenant can span multiple partitions of that tenant. However, two tenants are separate logical database instances; **do not assume a single ACID transaction spans two tenants**. When moving funds/orders across tenants, verify exact support or use saga/outbox/idempotency patterns.

## 13. Choosing Between OLTP, HTAP, and Dedicated Analytics

OceanBase supports **OLTP** and **HTAP** (Hybrid Transactional/Analytical Processing) capabilities. Yet HTAP does not mean a small cluster can absorb unbounded OLAP reports.

### 13.1. OLTP

Characteristics:
- Short transactions, high concurrency.
- Point lookups/updates by primary key/partition key.
- Many small writes.
- Strict p95/p99 SLOs.
- Contention centered on hot rows/keys.

Examples: shopping carts, order creation, payments, status updates, loyalty wallets.

### 13.2. HTAP

Characteristics:
- Aggregations or batch calculations directly over live transactional data.
- Parallel execution/columnar/compression features vary by edition/version.
- Queries may touch many partitions, spiking CPU, RAM, and I/O.
- Evaluate tenant/resource pool/replica isolation for reporting.

Example: near-real-time regional revenue dashboards alongside live sales.

### 13.3. When Do You Still Need a Data Warehouse?

For multi-year history, heavy multi-way joins, full table scans, or petabyte-scale machine learning, evaluate a dedicated warehouse/lakehouse or OSS-based analytics. OceanBase HTAP reduces ETL needs in select cases without making dedicated warehouses obsolete.

| Requirement | OceanBase Fits When | Consider Another Service When |
| --- | --- | --- |
| Large OLTP | Distributed ACID and partition-aware queries | Moderate load where RDS is simpler |
| Near-real-time reporting | HTAP queries live transactional data directly | Heavy reports threaten transactional SLOs |
| Archiving logs | Need relational SQL querying | OSS/Lindorm/warehouse is far cheaper |
| Specialized document/graph | Need relational SQL joins | Native document/graph models fit better |
| Full-text/vector search | Depends on live version/features | Dedicated search engine is needed |

## 14. Hotspots and Three Frequently Confused Scaling Types

### 14.1. Scale-Up

Increasing CPU/RAM or tenant/instance resources. Predictable gains, though capped per node and affecting unit pricing/resize steps.

### 14.2. Scale-Out

Adding nodes/resource units so OceanBase **rebalances** data/log streams. Increases total throughput when workloads spread evenly across partitions, though:
- Data migration/rebalancing consumes network, disk, and CPU.
- Unpartitioned tables or single hot rows remain bottlenecked.
- Latency can fluctuate during rebalancing.
- Adding cluster nodes does not automatically expand every tenant's CPU quota.
- Quorum/locality and per-zone resources must stay aligned.

### 14.3. Read Scaling

Read traffic routes across paths depending on leader/follower/consistency and ODP config; never treat follower replicas as identical to MySQL async read replicas with identical defaults.

### 14.4. Hot Partition

If partitioned by **`merchant_id`** and one large merchant generates 60% of orders, its partition overloads while 15 others sit mostly idle. Mitigations:
- Hash on a higher-cardinality key.
- Use composite keys or bucketing aligned with read/write patterns.
- Isolate/split hot tenants/merchants if business allows.
- Multi-dimensional partitioning where workload requires.
- Queue/batch hot updates and avoid single-row global counters.
- Inspect distribution histograms, p99, and per-leader CPU rather than global averages.

**Never tack random suffixes onto keys to dodge hotspots without a clear read/merge/uniqueness model**; it complicates transactions and reporting.

## 15. Connecting Spring Boot and JDBC to OceanBase

Java apps on **ECS/ACK** can connect to a **MySQL-compatible tenant** via JDBC over the MySQL protocol with a compatible driver and config. OceanBase also ships official connectors; test exact driver versions, JDBC features, and failover behavior.

### 15.1. Application Connectivity Diagram

~~~mermaid
flowchart TD
    LB["ALB / API Gateway"] --> APP1["Spring Boot Pod 1 on ACK"]
    LB --> APP2["Spring Boot Pod 2 on ACK"]
    APP1 --> ODP["Private OceanBase proxy/ODP endpoint"]
    APP2 --> ODP
    ODP --> TENANT["MySQL-compatible tenant"]
    TENANT --> DATA["Partitions/LS replicas across zones"]
    APP1 --> OSS["OSS for objects/blobs"]
    APP2 --> OSS
~~~

Large payloads like images/documents belong in **OSS**, with the DB holding metadata and object keys; never stuff images into huge `VARCHAR`/`BLOB` columns expecting distributed SQL to optimize them.

### 15.2. Sample Spring Boot Config

~~~yaml
# application.yaml - non-secret configuration only
spring:
  datasource:
    url: "jdbc:mysql://ob-proxy.example.internal:2883/shop"
    driver-class-name: com.mysql.cj.jdbc.Driver
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 2000

  jpa:
    open-in-view: false

management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**`ob-proxy.example.internal`** is a dummy hostname and **`2883`** is a common self-managed ODP default, **not a universal managed endpoint**. On OceanBase Cloud, use the **provider-supplied endpoint and port** (which may differ).

Credentials come from **Kubernetes Secrets/Secret Manager** or another secure vault:

~~~text
SPRING_DATASOURCE_USERNAME=app_user@shop_tenant#ob_cluster
SPRING_DATASOURCE_PASSWORD=<provided-by-approved-secret-source>
~~~

The username illustrates a **common ODP format**; use whatever format your managed provider issues. **Never store real passwords in `application.yaml`, Java source, container images, Git repos, or logs.**

### 15.3. TLS and Connection-String Security

Public doc examples sometimes omit SSL for quick tests. **Never copy TLS-disabled settings into production.** In real systems:

- Enable SSL/TLS if supported by product/endpoint, with hostname and CA validation.
- Track cert expiration and rotation workflows.
- Use private VPC addresses; never expose DB ports publicly without strict controls.
- Restrict source IPs/SGs/CIDRs and DB account grants.
- Never place usernames/passwords in URL query strings that get logged.
- Test reconnection across failovers and certificate renewals.

### 15.4. Connection Pools Must Account for the Entire App Cluster

With **20 Pods**, each having Hikari max **12 connections**, the theoretical app ceiling is:

\[
Connections_{\max}=20\times12=240
\]

Excluding background jobs, admin sessions, migrations, analytics, and read workers. An autoscale spike from 20 to 100 Pods drives **1,200 connections**, potentially exhausting ODP/tenant limits or raising context switching.

Never raise pool sizes arbitrarily to “boost throughput”: inspect DB active sessions, wait events, transactions, CPU, and p95. Cap incoming concurrency with backpressure and proper retries.

### 15.5. Proper Failover Retries

During leader elections or node transitions, JDBC connections can time out, reset, or fail transactions. Applications must:
1. Classify transient connection/serialization/deadlock errors.
2. Retry the **entire transaction** when safe, never a single `INSERT` mid-flow.
3. Apply exponential backoff + jitter and a strict attempt cap.
4. Enforce idempotency keys on order/payment creation.
5. Avoid retrying transactions with external side effects unless backed by outbox/saga.
6. Verify request/trace status before telling users a write “failed” when commit may have succeeded.

## 16. Order Transaction Design and Idempotency

Suppose an API creates an order and its line items. If the network drops after `COMMIT` but before the client receives the HTTP response, the client retries. Never treat a timeout alone as proof the transaction failed.

### 16.1. Simple Transaction Within One Tenant

~~~sql
-- Example operations on a MySQL-compatible tenant and sandbox schema.
-- Application must use one transaction API/connection rather than mixing
-- separate connections inside one transaction.
START TRANSACTION;

INSERT INTO orders (
  customer_id, order_id, created_at, order_status, total_amount, currency
) VALUES (
  90123, 700011, CURRENT_TIMESTAMP(6), 'CREATED', 129.50, 'USD'
);

INSERT INTO order_items (
  customer_id, order_id, line_no, sku_id, quantity, unit_price
) VALUES (
  90123, 700011, 1, 100012, 1, 129.50
);

COMMIT;
~~~

Real systems also involve inventory, payments, addresses, taxes, and validation. Test **rollback** handling on mid-transaction failures, isolation/deadlocks, and uniqueness.

### 16.2. Idempotency Table in the Same Tenant

Logical structure:

~~~sql
CREATE TABLE order_requests (
  customer_id BIGINT NOT NULL,
  request_id VARCHAR(64) NOT NULL,
  order_id BIGINT NOT NULL,
  created_at DATETIME(6) NOT NULL,
  PRIMARY KEY (customer_id, request_id)
)
PARTITION BY HASH(customer_id) PARTITIONS 16;
~~~

On incoming request:
- Check business idempotency key by **`customer_id` + `request_id`**.
- Inside the transaction, attempt inserting the uniqueness record before creating the order.
- On duplicate key, read and return the prior result per policy without creating a second order.
- On ambiguous timeout, query status by idempotency key and request trace.
- A DB constraint stops races far more reliably than an unlocked **`SELECT` then `INSERT`**.

### 16.3. Why Cross-Partition/External Steps Need Care

If the payment ledger lives in another tenant or external payment gateway, the SQL transaction above **does not cover** external side effects. Use:
- Transactional outbox in the same tenant when feasible.
- At-least-once event workers paired with idempotent consumers.
- Sagas with explicit compensating actions.
- Never hold DB transactions open for seconds waiting on external HTTP calls.
- Never mark an order “paid” solely because an event published without confirmation.

## 17. Ledger Example and High-Accuracy Requirements

An e-wallet must ensure:
- Balances and ledger entries reconcile strictly per business rules.
- Retries never drop or duplicate transactions.
- Full audit trails and reconciliation processes exist.
- Never use floating-point types for money.

### 17.1. Conceptual Schema Proposal

~~~sql
-- Sandbox: store amounts in minor units or exact DECIMAL.
CREATE TABLE ledger_entries (
  account_id BIGINT NOT NULL,
  entry_id BIGINT NOT NULL,
  transfer_id VARCHAR(64) NOT NULL,
  amount_minor BIGINT NOT NULL,
  entry_type VARCHAR(12) NOT NULL,
  created_at DATETIME(6) NOT NULL,
  PRIMARY KEY (account_id, entry_id),
  KEY idx_account_transfer (account_id, transfer_id)
)
PARTITION BY HASH(account_id) PARTITIONS 32;
~~~

If a transfer moves funds between account A and B in **two different partitions**, writing both ledger entries needs either a distributed transaction or controlled compensation. You cannot avoid all cross-partition transactions by manually sharding and updating each shard independently while still calling it an atomic transfer.

### 17.2. Single-Tenant ACID Does Not Replace Accounting Rules

A distributed ACID engine enforces commit/rollback within supported transaction scopes. However, it:
- Does not enforce `sum(debits) = sum(credits)` unless your app enforces invariants/constraints.
- Does not stop external double-charges if the payment gateway lacks idempotency.
- Does not eliminate hot-account row-lock contention.
- Does not automatically produce immutable audit trails or satisfy all accounting regulations.
- Does not guarantee backups have been restore-tested.

### 17.3. Hot Account

An account receiving thousands of updates/sec on the **same balance row** still faces lock contention even with partitions spread across servers. Designs must evaluate business trade-offs: append-only ledgers, batching, account-level queues, optimistic concurrency, pre-aggregation, or sharded counters for non-exact metrics. **Never substitute eventual sharded counters for exact transactional balances** without proving invariants hold.

## 18. SaaS Design: OceanBase Tenant vs Application-Level Tenant

Suppose a commerce SaaS serves 3,000 stores. A SaaS “tenant” (store/customer) and an **OceanBase tenant** do not have to be 1:1.

### 18.1. Three Architectures

| Design | Approach | Pros | Cost / Risk |
| --- | --- | --- | --- |
| **One OceanBase tenant per customer** | Dedicated logical DB instance/customer | Clear isolation and quotas | High tenant count hits admin overhead/limits |
| **Many customers in one OceanBase tenant** | Tables include `app_tenant_id`/`merchant_id` | High resource efficiency and scale | Requires strict row-level access enforcement |
| **Hybrid** | Large customers get dedicated tenants; small ones share | Balances isolation and cost | Cross-tier migrations and monitoring add complexity |

Never equate a specific managed cluster's tenant limit with your max SaaS customer count. In practice, **one OceanBase tenant can hold thousands of business tenants**.

### 18.2. Protecting Multi-Tenant Data

Inside a shared tenant:
- Every business query must scope by **`app_tenant_id`** or verified access boundaries.
- APIs must never trust unauthenticated tenant IDs from client requests.
- Unique constraints and partitioning should account for `app_tenant_id`.
- Avoid global indexes/analytics endpoints leaking cross-tenant rows.
- Use separate DB accounts/permissions per service where feasible.
- Audit anomalous queries and run penetration/security tests.

### 18.3. Capacity Isolation

If one merchant bulk-imports 10 million rows, it can starve CPU/RAM/I/O for neighbors sharing the OceanBase tenant. Mitigations:
- Per-business-tenant queueing/rate limiting.
- Resource groups/quotas per database/managed edition features.
- Graduate large customers to dedicated OceanBase tenants.
- Isolate analytics/batch workers from the OLTP hot path.
- Track usage and chargeback.

## 19. Choosing Zone Topologies, Locality, and Read/Write Placement

A tenant configures replicas and placement. Depending on OceanBase version, **locality** defines replica counts/types across zones, while **`primary_zone`** influences leader preference.

### 19.1. Three-Zone Layout Example

~~~text
Region: hypothetical R1
Zone A: replica in 3F group
Zone B: replica in 3F group
Zone C: replica in 3F group

One log stream:
  leader:   Zone A
  follower: Zone B
  follower: Zone C
  majority: 2/3
~~~

Other log streams can hold leaders in other zones rather than pinning the whole cluster to Zone A.

### 19.2. When One Zone Fails

With 3 full voting replicas across 3 independent zones, losing one zone preserves quorum with the remaining two. Failover still incurs:
- Detection/election delays.
- Client reconnects/retries.
- Temporary latency spikes or reduced headroom.
- Post-incident rebalancing.
- Reduced fault tolerance while down to two replicas.

Test **availability SLOs** using provider-approved node/zone failure drills; never break zones or delete volumes in production to verify.

### 19.3. Cross-Region Is Not Automatically Multi-Region Active-Active

Placing replicas or DR clusters in another region impacts RTT and commit latency. **Cross-WAN Paxos quorum**, if used, needs stable networking and careful design. Never treat a 3-zone intra-region cluster as “multi-region DR” simply by renaming zones.

For multi-region:
- Verify topologies genuinely supported by OceanBase Cloud.
- Understand replication/DR modes and consistency semantics.
- Commit only to tested RPO/RTO targets.
- Maintain failover/failback runbooks and DNS/app routing.
- Budget cross-region network costs and data residency rules.

## 20. Backup, Restore, and PITR: Replication Does Not Replace Backups

Replication protects against node failures, **not logical mistakes**. If an app commits an accidental `DELETE`, that deletion replicates to every replica.

### 20.1. Backups in OceanBase

OceanBase/ApsaraDB docs describe:
- **Data backup:** baseline/SSTable backups per mechanism.
- **Log backup:** logs needed for point-in-time recovery.
- **Physical backup/restore:** physical/cluster-level restoration workflows.
- **Logical backup/restore:** database/table/schema-level backups where supported by edition.

**Managed channel note:** legacy Help Center pages noted certain backup types applied only to **cluster or serverless instances** rather than identically to **tenant instances**, with some logical backups requiring support tickets. For OceanBase Cloud via Marketplace, verify **the provider's current policies** rather than assuming legacy ApsaraDB buttons and quotas apply.

### 20.2. RPO/RTO Must Be Tested

| Metric | Meaning | Test |
| --- | --- | --- |
| **RPO** | Maximum acceptable data loss window | Restore to latest available point; reconcile records |
| **RTO** | Maximum time to restore service | Provision restore instance, switch endpoints, verify app |
| **Retention** | How long backups/logs are kept | Read policy and test restoring an older timestamp |
| **Backup success rate** | Ratio of successful backup jobs | Alert on failed/missed backups |
| **Restore integrity** | Are data and accounts/configs usable? | Query checks, permissions, app integration |

### 20.3. Recovery Schedule Example

Suppose a team sets **5-minute RPO** and **1-hour RTO**. Verify:
- Can data backups + archived logs restore to within 5 minutes?
- Do cross-region backup copies introduce extra lag and fees?
- Which user permissions, stored procedures, schemas, and configs must also be restored?
- Is there enough compute/storage provisioned to restore multi-TiB DBs in under 1 hour?
- Does the app have VPC/DNS/TLS routes to the restore endpoint?
- Who is authorized to pick the point-in-time and approve cutover?

These targets are **business assumptions**, not OceanBase SLA commitments.

### 20.4. Accidental DELETE Drill

In a sandbox:
1. Prepare a dataset and an approved backup/restore point.
2. Log record counts and logical checksums.
3. Simulate a `DELETE` on a **scoped test table**.
4. Restore to a **separate test instance/tenant**, never overwriting production.
5. Compare data/schemas/permissions.
6. Measure duration and required privileges.
7. Proceed to cutover only if validation passes.

**Never delete real production records** just to prove backups work.

## 21. Controlled Migration from MySQL/Oracle to OceanBase

**SQL compatibility does not equal a 100% drop-in replacement.** A MySQL app may rely on stored procedures, triggers, collations, transaction semantics, isolation defaults, partition syntax, or JDBC quirks that behave differently in OceanBase modes/editions. Likewise, Oracle-compatible mode does not promise every native Oracle feature exists.

### 21.1. General Migration Flow

~~~mermaid
flowchart TD
    SRC["MySQL/Oracle source"] --> ASSESS["Compatibility assessment + schema audit"]
    ASSESS --> TARGET["Provision OceanBase target tenant and VPC"]
    TARGET --> SCHEMA["Schema/DDL migration"]
    SCHEMA --> FULL["Full data copy"]
    FULL --> INCR["Incremental CDC / synchronization"]
    INCR --> VERIFY["Data checksums/counts, SQL performance test"]
    VERIFY --> CUT{"Cutover gate pass?"}
    CUT -->|No| HOLD["Keep source, fix issues and resume sync"]
    CUT -->|Yes| QUIESCE["Quiesce writes, drain CDC lag"]
    QUIESCE --> SWITCH["Switch application endpoints/credentials"]
    SWITCH --> MON["Observe errors, latency, consistency"]
    MON --> END["End sync and controlled cleanup"]
~~~

### 21.2. OceanBase Migration Service / Data Transmission

OceanBase documentation describes **OMS/data transmission** for migrating and incrementally syncing supported relational sources. In Alibaba Cloud's legacy channel, **Data Transmission** walked through configuring sources, privileges, full load, incremental sync, verification, and cutover.

Before selecting a tool, verify:
- Does current OceanBase Cloud/Marketplace support the required OMS edition?
- Are your exact source and target versions/modes/regions supported?
- Are all DDLs/columns/data types compatible?
- Does CDC log capture require enabling binlogs, grants, and retention on source?
- Are IP/VPC whitelists configured along the source–target path?
- Multi-day task failures can exceed log retention and block resuming.
- Current fees, quotas, and max concurrent tasks/connections.

### 21.3. Safe Cutover

Plan for minimal downtime:
1. Freeze **schema changes** on source during the cutover window.
2. Run full load then CDC until lag shrinks.
3. Pause/quiesce app writes per runbook.
4. Wait for incremental lag to reach near-zero target.
5. Verify record counts, key constraints, and critical financial totals.
6. Switch service discovery/JDBC endpoints via controlled rollout.
7. Smoke-test reads/writes on target and check p95.
8. Watch app/SQL errors and canary cutover if architecture allows.
9. Keep a rollback strategy accounting for any new writes on target.

**Warning:** once writes hit the target, going back to the old source is never just swapping a connection URL. You need **reverse CDC, reconciliation, write freezes, or compensation**. Never promise “instant rollback” after live target writes occur.

### 21.4. Schema Compatibility Checklist

- Data types: `DECIMAL`, `TIMESTAMP`/`DATETIME`, timezones, `JSON`, `TEXT`/`BLOB`.
- Charsets, collations, case sensitivity, index prefix lengths.
- Auto-increment, sequences, and ID generation strategies.
- Primary/unique keys and partition-key constraints.
- Stored procedures/triggers/functions and grants.
- Isolation defaults, locking, deadlocks, autocommit, transaction retries.
- Connection protocols, SSL/TLS, prepared statements, and JDBC dialects.
- `EXPLAIN`/query plans, index usability, long-running joins.
- Online DDL behavior and migration tool compatibility.
- CDC schema drift, checkpoints, and error/replay behavior.

## 22. Sizing, Scalability, and Cost

### 22.1. Rough Capacity Estimation

Suppose:
- Logical user data + indexes estimated at **2 TiB**.
- Topology uses 3 full replicas for all replicated data.
- Ignoring compression, logs, temp space, backups, compaction, and metadata.

Naive replicated size:

\[
PhysicalReplicatedData_{\text{naive}}\approx2\ \text{TiB}\times3=6\ \text{TiB}
\]

**6 TiB is not actual disk capacity or billing.** OceanBase uses compression and a specialized storage engine; logs, compaction, reserve headroom, system tenants, backups, and replica types alter real usage. Rely on **managed storage metrics and version-specific capacity planning**.

### 22.2. Headroom and Failover Capacity

If 3 zones all run at 95% CPU, losing one zone leaves the remaining two unable to absorb shifted traffic. Size not just for normal peak, but for **peak after losing one failure domain** per availability goals.

Rough model for evenly distributed load:

\[
Utilization_{\text{survivors}}
\approx\frac{U\times N}{N-1}
\]

With **$N=3$** zones and initial CPU **$U=60\%$**:

\[
Utilization_{\text{survivors}}\approx
\frac{0.60\times3}{2}=0.90=90\%
\]

This assumes **even distribution and full traffic shift**, not exact OceanBase scheduling: latency, quorum traffic, leader placement, CPU limits, and rebalancing also apply. It highlights why headroom and failure drills matter.

### 22.3. Real Cost Breakdown

Total cost can include:

| Item | What to Account For |
| --- | --- |
| Compute/instances | Node counts, CPU/RAM/tenant resources, billing mode |
| Storage | Data, indexes, logs, compression, replicas, reserves |
| Database proxy | Managed ODP instances or proxy nodes if billed separately |
| Backup/restore | Capacity, backup logs, archives/cross-region/retention |
| Network | VPC endpoints, cross-AZ/region egress, interconnects |
| Migration/OMS | Migration tasks, CDC, source/target overlap |
| Monitoring/diagnostics | Logs, metrics, auditing, retention |
| HA/DR | Secondary clusters/regions and replication |
| Engineering | Schema design, migration, tuning, incident response |

**Do not compare OceanBase “single-node” pricing against RDS primary/standby** while omitting replicas, proxies, backups, and DR. Conversely, do not assume OceanBase is pricier if the alternative demands dozens of self-managed sharded MySQL servers and proxies.

### 22.4. Cost per Transaction

You can measure:

\[
CostPerMillionTxns=
\frac{TotalCost_{\text{period}}}
{SuccessfulCommittedTransactions/10^6}
\]

Only meaningful when SLOs, consistency, recoverability, and retention are equivalent. A cheap setup with high p99 timeouts or broken backups is never optimal.

## 23. Benchmarking OceanBase on Real Workloads

Benchmarks must preserve **SQL patterns, transaction boundaries, concurrency, and representative test data**. A synthetic `SELECT 1` hitting huge QPS cannot measure distributed join or multi-partition commit costs.

### 23.1. Scenarios to Benchmark

| Test | SQL Pattern | Key Metrics |
| --- | --- | --- |
| Point lookup | `SELECT` by full partition + primary key | p50/p95/p99 latency, QPS |
| Point update | `UPDATE` row by PK | TPS, commit latency |
| Multi-row single-partition txn | `INSERT` order + items for same `customer_id` | TPS, lock waits |
| Cross-partition txn | `UPDATE` multiple accounts/SKUs | Commit p95/p99, retries |
| Scatter query | `SELECT` lacking partition predicate | CPU/RPC, scanned partitions |
| Reporting | `GROUP BY`/joins across partitions | Memory, execution time, spills |
| Hot key | Heavy updates to the same ID | Lock contention, saturation |
| Mixed workload | Concurrent OLTP and batch/reporting | SLO interference and tenant isolation |
| Failover test | Authorized test node loss | Reconnect time, errors, RPO/RTO |
| Rebalance | Sandbox tenant/cluster scale-out | Migration latency, resource overhead |

### 23.2. Load Modeling

Suppose 10,000 requests/sec, each running 2 SQL statements on average, with 15% requiring cross-partition transactions:

\[
StatementRate=10{,}000\times2=20{,}000\ \text{statements/s}
\]

With 15% cross-partition requests:

\[
CrossPartitionRequests=10{,}000\times0.15=1{,}500\ \text{req/s}
\]

**You cannot deduce exact CPU or node counts from this alone.** Transaction sizes, RPC counts, keys, lock contention, data locality, replica count, I/O, and commit protocols all matter. These numbers illustrate workload modeling only.

### 23.3. Safe Benchmarking

1. Use an authorized **sandbox tenant/cluster** or staging environment.
2. Generate synthetic test data—never real PII or payment info.
3. Bound test duration, concurrent clients, total DB writes, and budget.
4. Never run `DELETE`/`TRUNCATE` on production tables.
5. Capture baselines before changing partitions/indexes/scale.
6. Change one major variable per run (schema, node count, concurrency).
7. Watch proxy, OBServer, network, CPU, memory, disk, log/compaction, and p99.
8. Record engine version, mode, topology, tenant resources, workload, and test date.
9. Finish with integrity checks and cleanup of test data.
10. Never claim synthetic QPS transfers 1:1 to real applications.

## 24. Monitoring, Tracing, and Incident Operations

### 24.1. Minimum Dashboard Coverage

**Application layer:**
- Request throughput, error rates, p95/p99.
- JDBC pool active/idle/pending, timeouts, new connection failures.
- Transaction commit retries, deadlocks, idempotency collisions.
- Business counters: duplicate orders, failed payments, data mismatches.

**OceanBase/ODP:**
- Tenant CPU/memory/IOPS, disk usage, log disk headroom.
- SQL QPS/TPS, slow queries, latency percentiles.
- Transaction lock waits/conflicts/deadlocks.
- Partition/tablet skew, hot log stream leaders.
- Replication lag/state, leader elections, quorum health.
- ODP connections/latency/errors and routing mismatches.
- Backup/restore status, CDC/migration lag.
- Compaction/memtable pressure and resource rebalancing status.

**Infrastructure:**
- VPC latency, network errors, Security Group changes.
- Storage space, disk health, per-zone availability.
- RAM/account changes, KMS/secret expiry.
- Provider service notices, Marketplace support and incident channels.

### 24.2. SQL Trace Logging

In Spring Boot, log:
- Correlation/request ID, transaction ID where helpful.
- Query class or fingerprint—never log raw sensitive values.
- Endpoint/logical tenant, pool metrics, error codes.
- Duration and retry count.
- Whether partition key was present (as non-sensitive metadata).
- Statement execution time vs commit time.

Never log card numbers, passwords, tokens, PII, or customer payloads just for debugging.

### 24.3. Symptom Matrix

| Symptom | Hypothesis | How to Verify |
| --- | --- | --- |
| p99 spikes while scaling nodes | Rebalancing, leader moves, cold caches | Rebalance events, per-node metrics |
| Single partition high CPU | Hot key/skew | Top partitions, query key distribution |
| `UPDATE` hits lock waits | Row/transaction contention | Lock stats, transaction duration |
| Query by `order_id` very slow | Missing `customer_id`/partition pruning | `EXPLAIN`, index access |
| Low overall DB CPU yet slow API | ODP, network, pool exhaustion, locks | Pool metrics/ODP latencies |
| Failover causes 500/timeouts | Stale connections, bad retry policy | Node election events, JDBC errors |
| Read after write returns stale data | Read consistency/replica routing/transaction | Isolation, read settings, topology |
| OLAP slows OLTP | Contention on tenant resources | Tenant CPU/memory/I/O, query classes |
| Post-migration data mismatch | CDC lag, DDL drift, wrong filters | Row counts/checksums, task logs |
| Backups pass yet restore fails | Missing logs/permissions/storage/quota | Restore drills and backup chain |
| DB 403/timed out | Network/allowlist/TLS/role/credentials | VPC/endpoint, DNS, SQL auth |
| Storage grows faster than expected | Logs, indexes, replicas, retention | Per-tenant storage breakdown |
| Connections jump on ACK autoscale | Pods × pool size | Connection caps, Hikari metrics |
| Query timeout cross-zone | RTT/quorum/network | Network latency, leader locality |
| Legacy portal won't allow new purchases | Legacy ApsaraDB channel retired | Check Marketplace/vendor |

### 24.4. Investigation Flowchart

~~~mermaid
flowchart TD
    A["App slow or transactions failing"] --> B{"Recent app/schema/cluster changes?"}
    B -->|Yes| C["Compare releases, migrations, rebalance events"]
    B -->|No| D{"DB has quorum/healthy replicas?"}
    C --> D
    D -->|No| E["Failover runbook, provider incident"]
    D -->|Yes| F{"Error in app pool/ODP/network?"}
    F -->|Yes| G["Connection metrics, routing, TLS, retries"]
    F -->|No| H{"Hot SQL/partition or lock contention?"}
    H -->|Yes| I["EXPLAIN, workload skew, index/transaction scope"]
    H -->|No| J["Resource pressure, storage/log/compaction, downstream"]
    E --> K["Verify SLO/data integrity"]
    G --> K
    I --> K
    J --> K
~~~

## 25. Lab Exercise A: Partitions and Locality

**Environment:** MySQL-compatible **sandbox** tenant on self-managed or authorized managed OceanBase. Never use production `sys` tenant rights.

### 25.1. Preparation

- Confirm provider/channel and database version.
- Create a sandbox database and restricted DB user.
- Record private endpoint/port, mode, and tenant name.
- Ensure test client connects over authorized VPC/VPN, without broad public CIDRs.
- Record baseline quotas/pricing before provisioning.
- Ensure privileges cover creating/dropping **test tables only**.

### 25.2. Steps

1. Create table **`orders`** with `HASH(customer_id) PARTITIONS 16`.
2. Create matching **`order_items`** in the sandbox.
3. Seed test data with evenly distributed `customer_id`s.
4. Run `SELECT` providing both `customer_id` and `order_id`.
5. Run `SELECT` providing only `order_id`.
6. Run `EXPLAIN` on both queries, recording scanned partitions/operators.
7. Run an explicit `UPDATE` transaction, testing both commit and rollback.
8. Run a table-wide aggregation query by `created_at`.
9. Measure latency and CPU/IO for each query type.
10. Document analysis: should a new index/query fix scatter queries, or does the schema need redesign?

### 25.3. Results to Submit

| Test | Predicate | Partitions Scanned | p95 Latency | Notes |
| --- | --- | --- | --- | --- |
| Point query | `customer_id` + `order_id` | ... | ... | ... |
| Keyless lookup | `order_id` | ... | ... | ... |
| Range by customer | `customer_id` + `created_at` | ... | ... | ... |
| Reporting | `created_at` | ... | ... | ... |

**Never pre-fill measurements or partition counts before inspecting live execution plans.** Optimizer settings, plan caches, and stats can alter real plans vs textbook expectations.

## 26. Lab Exercise B: Designing and Testing Distributed Transactions

### 26.1. Problem Statement

An order must create `orders`, `order_items`, and write a ledger entry for another account. Design a transaction protecting consistency while minimizing cross-partition spans where feasible.

### 26.2. Questions to Answer

1. Which tables partition by `customer_id` vs `account_id`?
2. Can `orders` and `order_items` share a partition/log stream? If not, what must be checked?
3. If `ledger` and `orders` sit in separate partitions, what must the commit coordinator do?
4. If the client times out after `COMMIT`, how do you prevent duplicate order/ledger entries?
5. If an external payment gateway times out, does DB rollback cancel the charge?
6. If a node drops, must in-flight transactions retry?
7. If isolation rises to Serializable, what lock/conflict impacts appear?
8. Which queries/audits prove invariants hold?

### 26.3. Controlled Tests

- Run transactions across two test accounts within one tenant.
- Inject a failing statement before `COMMIT`, confirming zero partial writes persist.
- Retry with the same idempotency key, confirming no duplicates appear.
- Measure p95 transaction duration for single-partition vs cross-partition cases.
- **Never intentionally kill nodes or sever production networks.** Perform chaos/failover drills strictly in sandboxes per provider policies.

## 27. Lab Exercise C: Migration and Restore

### 27.1. MySQL → OceanBase Migration (Sandbox)

1. Provision a source MySQL schema and target MySQL-compatible tenant.
2. Seed 10,000 dummy rows including `NULL`s, Unicode, decimals, and timestamps.
3. Run compatibility assessment on DDL/data types.
4. Execute schema + full data migration with supported tooling.
5. Insert fresh writes on source; observe incremental CDC sync if supported.
6. Compare row counts, keyed hashes, or aggregate business invariants.
7. Point a test app at ODP/target endpoint.
8. Measure SQL plans/p95 and verify rollback feasibility.
9. If rolling back after target writes, plan reverse sync/reconciliation first.
10. Clean up per sandbox policy without touching unauthorized source data.

### 27.2. Backup/Restore Drill

1. Confirm a valid backup and provider restore workflow.
2. Pick a **separate restore target** with sufficient disk/quota and networking.
3. Pick a supported point-in-time or backup set.
4. Run restore and measure elapsed time.
5. Verify users, schemas, row counts, and test queries.
6. Connect a test app to the restored target.
7. Record measured RPO/RTO rather than quoting brochure figures.
8. Review backup chain/retention and full-region outage plans.

## 28. Case Study: Multi-Merchant E-Commerce Platform

### 28.1. Context

A company provides APIs for:
- **2,000 merchants**.
- **5 million orders/day**, spiking sharply during promotions.
- Spring Boot pods on ACK, product media on OSS.
- Near-real-time revenue analytics.
- Zero duplicate orders on client retries.
- Single-AZ fault tolerance and DR/restore readiness.
- Wants to stop self-managing sharded MySQL.

### 28.2. Architectural Choices

~~~mermaid
flowchart TD
    USER["Mobile/Web client"] --> ALB["ALB"]
    ALB --> API["Spring Boot / ACK"]
    API --> ODP["ODP private endpoint"]
    ODP --> OB["OceanBase MySQL-compatible tenant"]
    OB --> P["orders/order_items partitions"]
    API --> OSS["OSS images / invoices"]
    OB --> CDC["CDC / OMS / analytics integration"]
    CDC --> REPORT["Reporting/warehouse if needed"]
    OB --> BK["Backup, logs, restore plan"]
~~~

**Design decisions:**
1. Group orders into tenant(s) aligned with SLO/isolation needs.
2. Partition `orders` and `order_items` by `customer_id` if reads center on customers.
3. For merchants causing hotspots, test further distribution or isolate into dedicated tenants.
4. Add selective global indexes for `order_id` lookups lacking `customer_id`.
5. Maintain an idempotency table for create-order retries.
6. Decouple event delivery from DB transactions via outbox.
7. Place ODP behind private VPC endpoints and TLS.
8. Manage multi-zone capacity, budgets, and failover.
9. Use OMS with CDC for migration, backed by cutover/rollback plans.
10. Schedule periodic backup/PITR and DR drills.

### 28.3. Do Not Start With 1,000 Partitions Thinking “More Is Better”

Optimal partition count depends on data size, nodes, statistics, scheduling overhead, query plans, rebalancing, and engine version. Too few partitions create hotspots; too many bloat metadata, planning, and maintenance costs. **Benchmark 16, 64, 128, or appropriate configurations in a sandbox** on your real workload before committing.

### 28.4. Success Metrics

- Orders committed accurately; duplicate order rate near 0 per business invariants.
- Create-order p95/p99 latency below approved SLO.
- Zero unexpected full-partition scans on hot APIs.
- DB/ODP retains headroom through peaks and failovers.
- CDC lag and reporting freshness within bounds.
- Backups succeed and restores tested against RPO/RTO.
- Acceptable cost per successful transaction and data volume.

## 29. Quick Comparison: RDS MySQL, PolarDB, and OceanBase

| Criterion | RDS MySQL | PolarDB for MySQL (Edition-Dependent) | OceanBase Database |
| --- | --- | --- | --- |
| Core architecture | Managed MySQL primary/standby and read replicas per config | Cloud-native DB, compute/storage per PolarDB architecture | Shared-nothing distributed SQL, replicas/partitions |
| Read scaling | Read replicas | Read scaling per cluster/edition | Workload distribution and routing per topology |
| Write scaling | Centered on single writer; needs sharding if overloaded | Product/edition-dependent; do not assume multi-writer | Distributed writes across partitions/leaders |
| Multi-partition ACID | Single MySQL instance transactions; app coordinates cross-shard | Per edition/transaction scope | Distributed transactions within tenant |
| Partition design | MySQL partitioning and app sharding | DB/feature-dependent | Partitions/tablets/log streams are core architecture |
| Failure domains | Managed HA per SKU | Cluster HA per SKU | Quorum, zone placement, and topology per config |
| Operations | Simpler for moderate workloads | Highly scalable managed service with diverse features | Requires mastering tenants, locality, ODP, partitions, consensus |
| 2026 Vendor/channel | Alibaba Cloud service | Alibaba Cloud service | OceanBase Cloud via Marketplace; legacy ApsaraDB channel retiring |
| When to consider | Simplicity, high MySQL compatibility | Cloud-native scale/HA matching features | Distributed OLTP, multi-tenancy, distributed ACID, and fitting HTAP |

Never declare an absolute performance winner across the three without specifying versions, instance specs, workloads, regions, and benchmark results. “Distributed SQL” solves large-scale challenges while adding operational complexity and minimum footprint costs.

## 30. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “OceanBase is just MySQL with extra replicas.” | It is a distributed SQL engine with clusters/tenants/partitions/consensus. |
| “More nodes automatically speed up every query.” | Depends on partition spread, hotspots, locks, and SQL plans. |
| “3-replica Paxos survives every kind of failure.” | 2/3 majority tolerates losing at most one voting replica in the group. |
| “Replication is a backup.” | Logical `DELETE`/corruption also replicates; you still need backups/restore. |
| “Zone always equals an Alibaba Cloud AZ.” | Zone is a logical placement/fault domain; mapping depends on deployment. |
| “Creating one tenant per SaaS end-user is optimal.” | Tenants carry overhead and quotas; thousands of business tenants can share one tenant. |
| “Partition keys don't affect SQL application logic.” | Predicates missing the key cause scatter scans; indexes/uniqueness are affected. |
| “Local `UNIQUE(order_id)` ensures global uniqueness.” | If partitioned by `customer_id`, check local vs global unique rules. |
| “Global indexes are free because there are many nodes.” | They cost RPCs, write amplification, storage, and distributed coordination. |
| “Sharing a `HASH` key places two tables on the same node.” | Check real placement/tablegroups/partition topology. |
| “A single transaction across two tenants is always ACID.” | Transactions normally scope within one tenant; cross-tenant needs separate patterns. |
| “Follower reads are always up to date.” | Read consistency depends on mode/config; never assume strong by default. |
| “ODP automatically optimizes all cross-partition SQL.” | ODP routes; it cannot replace schema/index/query design. |
| “MySQL-compatible means skipping migration tests.” | DDL, SQL semantics, drivers, and permissions still need thorough assessment. |
| “Failover automatically recovers all in-flight requests.” | Client pools, retries, and idempotency remain critical. |
| “Backup job succeeding means DR is ready.” | You must test restores and app cutover against RTO. |
| “ApsaraDB for OceanBase can still be bought via the legacy portal.” | Per notices, the legacy channel is retiring; buy OceanBase Cloud via Marketplace. |
| “OceanBase deprecated means the technology is dead.” | The Deprecated label applies solely to the legacy ApsaraDB product channel. |

## 31. Pre-Production Decision Checklist

- [ ] Measured actual workload: TPS/QPS, read/write ratio, p95/p99, data skew.
- [ ] Clear justification why RDS/PolarDB/vertical scaling is insufficient.
- [ ] Verified OceanBase Cloud/Marketplace channel, edition, region, SLA, and pricing.
- [ ] Avoided new-purchase workflows on the legacy ApsaraDB for OceanBase portal in 2026.
- [ ] Confirmed OceanBase engine version and compatibility mode.
- [ ] Selected zone/replica-type/locality topology guaranteeing required quorum.
- [ ] Sized tenant resource pools (CPU/RAM/I/O) including failover headroom.
- [ ] Reviewed partition keys against common queries, skew, and growth.
- [ ] Ran `EXPLAIN` on SQL hot paths verifying partition pruning.
- [ ] Designed primary/unique constraints and global indexes only where needed.
- [ ] Measured cross-partition transaction rate, locks, and p99.
- [ ] Enforced idempotency for retries/timeouts in business transactions.
- [ ] Isolated external side effects via outbox/saga where needed.
- [ ] ODP/proxy HA, connection pool sizing, and retry/backoff properly configured.
- [ ] ECS/ACK apps use private VPC/TLS endpoints with zero plaintext secrets.
- [ ] Audited RAM, DB users, and tenant least-privilege controls.
- [ ] Planned full+incremental CDC migration with data consistency checks.
- [ ] Prepared cutover runbooks and target-write rollback reconciliation plans.
- [ ] Verified data+log backup retention, PITR, and restore drills against RPO/RTO.
- [ ] Configured alerts for quorum, leader elections, node drops, disk/log disk, and ODP.
- [ ] Dashboards track transaction/lock waits, SQL plans, partition hotspots, and p99.
- [ ] Benchmarked scale-out and rebalancing in a sandbox.
- [ ] Budgeted full compute, replicas, backups, proxy, DR, migration, and network costs.
- [ ] Assigned operations, support, escalation, and recurring drill owners.

## 32. Official Reference Documentation

**Alibaba Cloud Product Channel and Management:**

1. [Alibaba Cloud service notice — ApsaraDB for OceanBase moving to Marketplace](https://www.alibabacloud.com/en/notice/service_update_apsaradb_for_oceanbase_moving_to_alibaba_cloud_marketplace_435) — 30/12/2024; 2025–2027 timeline.
2. [Guide to switching OceanBase instance management channel](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/oceanbase-switch-from-aliyun-official-website-channel-to-cloud-market) — migrating off the legacy product portal.
3. [ApsaraDB for OceanBase — Manage tenants](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/new-tenant) — tenants, resource units, and isolation (legacy doc).
4. [ApsaraDB for OceanBase — Backup/restore](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/backup-and-restoration-overview) — data/log backups and restores; verify applicability per managed edition.
5. [ApsaraDB for OceanBase — Migration overview](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/data-migration) — legacy data transmission/OMS workflow.
6. [OceanBase Cloud Marketplace/channel](https://marketplace.alibabacloud.com/) — verify active listings, terms, pricing, regions, and support.

**OceanBase Database Architecture and Development:**

7. [OceanBase Database architecture](https://docs.oceanbase.com/oceanbase-database/oceanbase-architecture) — shared-nothing, zones, tenants, OBServer, Paxos, log streams, transactions, GTS, ODP.
8. [OceanBase create table — MySQL mode](https://docs.oceanbase.com/oceanbase-database/V4.2.1-create-table-mysql-compatible-mode-develop) — PKs and partitioning.
9. [OceanBase partitioned indexes](https://docs.oceanbase.com/oceanbase-database/V4.2.1-partitioned-index-mysql-compatible-mode) — local/global indexes and unique constraints.
10. [OceanBase partition operations](https://docs.oceanbase.com/oceanbase-database/V4.2.1-partition-operations-mysql-compatible-mode) — changing schemes, add/drop/truncate partitions.
11. [OceanBase Database Proxy](https://docs.oceanbase.com/odp) — ODP routing, connection management, and HA.
12. [OceanBase Spring JDBC integration](https://docs.oceanbase.com/integrations-oceanbase-database/connect-to-oceanbase-by-using-spring-jdbc) — MySQL protocol, JDBC username/tenant/cluster syntax, and proxy port.

**Version note:** engine docs may reference **V5.0.1, V4.4.x, or V4.2.x**, whereas live managed/Marketplace services run specific builds. **Never copy DDL or resource limits from another version without testing on the target tenant.** Likewise, legacy ApsaraDB for OceanBase Console UI and pricing may not reflect current OceanBase Cloud offerings.

**Conclusion:** OceanBase tackles distributed relational data using **shared-nothing clusters, partitions/tablets/log streams, multi-tenant resource isolation, Paxos quorum, distributed ACID, and SQL compatibility**. Its effectiveness depends heavily on partition-key design, index locality, transaction boundaries, client retries, backups/restore, and operational maturity. In the 2026 Alibaba Cloud ecosystem, clearly separate **OceanBase technology** from **the legacy ApsaraDB for OceanBase channel being replaced by OceanBase Cloud via Marketplace**. Adopt OceanBase only when benchmarks prove clear scale, availability, consistency, and cost advantages over simpler options.
