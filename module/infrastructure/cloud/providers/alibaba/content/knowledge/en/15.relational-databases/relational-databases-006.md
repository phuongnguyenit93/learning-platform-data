# PolarDB and Cluster Models for Relational Workloads on Alibaba Cloud

## 1. Problem Statement: Relational Databases Must Handle Both Transactions and Read Scaling

The Orders platform runs APIs that create orders, update payments, query transaction history, and generate sales reports. As user traffic grows, a single MySQL server hits limits: heavy `SELECT`s compete with `INSERT`/`UPDATE` for CPU, connection counts climb with ACK Pod counts, instance upgrades risk disruption, and backups/recovery must meet RPO/RTO targets.

**Alibaba Cloud PolarDB** is a cloud-native relational database family. For **PolarDB for MySQL**, the signature **Cluster Edition** architecture separates **compute from storage (compute–storage separation)**, featuring **one read/write primary node and multiple read-only nodes** over **shared distributed storage**, with **PolarProxy** handling load balancing, SQL routing, read consistency levels, and node-failure switchovers. This scales read capacity without forcing every read replica to maintain a full separate data copy as in traditional replication models.

In the **Relational Databases** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson connects PolarDB to Spring Boot/APIs or workloads on ECS/ACK, VPC, RAM, OSS, database migration, observability, security, and cost governance. The hands-on focus is **PolarDB for MySQL**, because PolarDB for PostgreSQL, Oracle-compatible PolarDB, and PolarDB-X have distinct capabilities; never mechanically copy MySQL API names, node counts, replication rules, or read/write splitting assumptions to other engines.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Explain **cluster**, **primary/read-only compute nodes**, **shared storage**, and **PolarProxy**.
2. Distinguish PolarDB for MySQL **Standard Edition**, **Enterprise Cluster Edition**, **Serverless**, **Multi-master**, and GDN at an architectural fit level.
3. Choose among **primary endpoint**, **cluster endpoint**, and **custom/read-only endpoints**, understanding their effects on routing, consistency, and connection pooling.
4. Design `session consistency`, `eventual consistency`, or `global consistency` for read-after-write, transaction, and cross-session requirements.
5. Build an Orders app connecting over VPC, IP whitelists, TLS, least-privilege accounts, and bounded connection pools.
6. Pick single-AZ/multi-AZ topologies, plan failover and reserve capacity, and design cross-Region DR.
7. Plan backups, PITR, database/table restoration, MySQL/RDS migration, monitoring, query tuning, and FinOps.
8. Complete a lab involving SQL, simulated failover planning, read/write splitting, and an acceptance checklist.

## 2. How Does PolarDB Differ from MySQL on ECS or RDS?

With self-managed MySQL on ECS, ops owns MySQL installation, OS, backups, replication, patching, and monitoring. ApsaraDB RDS removes much of that toil as a managed service. PolarDB introduces a cloud-native architecture: **multiple compute nodes sharing a distributed storage layer**, letting the two resource tiers scale independently in supported editions.

| Criterion | MySQL on ECS | ApsaraDB RDS for MySQL | PolarDB for MySQL |
| --- | --- | --- | --- |
| Who manages OS/runtime | Operations team | Managed by Alibaba Cloud | Managed by Alibaba Cloud |
| Core architecture | Single VM or self-managed primary/replicas | Managed relational instance, replication per edition | Compute/storage separation, shared storage per edition |
| Read scaling | Self-provision and sync replicas | Read-only instances/replicas per edition | Add RO compute nodes, PolarProxy routes reads |
| Read/write routing | Self-built in app/proxy | Per RDS/endpoint features | Integrated read/write splitting via cluster endpoint |
| Replica sync lag | Depends on replication, network, load | Depends on RDS topology | Shared storage + metadata/redo sync still have **replica lag** |
| Failover | Self-automated/ops-run | Per RDS HA edition | Per PolarDB HA mode and node state |
| Storage scaling | Disk/instance per architecture | RDS storage plans per engine | PSL4/PSL5 can grow with usage; ESSD has capacity rules |
| Best fit | Custom DB/OS, labs | Traditional managed MySQL needs | Relational loads needing read scale, HA, or compute elasticity |

**PolarDB is not universally “better” than RDS.** For small databases, steady traffic, tight budgets, and modest read-scaling needs, an appropriate RDS MySQL tier is often simpler and more economical. For apps depending on specific MySQL versions, plugins, stored procedures, or niche behaviors, test real migration—“compatible” does not promise every extension/setting behaves identically.

### 2.1. Product Names Not to Confuse

- **PolarDB for MySQL:** MySQL-compatible engine; main focus of this lesson.
- **PolarDB for PostgreSQL:** PostgreSQL-based versions/features; does not use MySQL SQL hints, protocols, or node limits.
- **PolarDB for Oracle:** provides Oracle compatibility and service-specific behavior; do not treat as native Oracle Database.
- **PolarDB-X:** distributed relational SQL/sharding with its own architecture and transaction limits—not another name for standard PolarDB MySQL Cluster Edition.
- **RDS for MySQL:** distinct managed DB service; supports migration or sync via DTS.

## 3. PolarDB for MySQL Cluster Edition Architecture

```mermaid
flowchart TD
    WEB["Orders API / ECS / ACK Pods"] --> EP["Cluster endpoint: hostname:3306"]
    EP --> PROXY["PolarProxy\nSQL routing, load balancing, consistency"]
    PROXY -->|Write/transaction| RW["Primary compute node\nRead + Write"]
    PROXY -->|Read eligible| RO1["Read-only compute node A"]
    PROXY -->|Read eligible| RO2["Read-only compute node B"]
    RW --> STORAGE[("Shared distributed storage\ndata pages + redo logs")]
    RO1 --> STORAGE
    RO2 --> STORAGE
```

### 3.1. Compute Layer

The **Primary node (read/write)** processes data-modifying transactions and can also serve reads. **Read-only nodes** handle read queries, distributing QPS/CPU; in Cluster Edition, an eligible read-only node can be promoted to primary if the primary fails. Compute nodes run the MySQL-compatible engine with configured CPU/memory and can scale per edition/quotas.

Per **10/2026** FAQ docs, reference limits are **up to 15 read-only nodes in Enterprise Edition** and **up to 7 in Standard Edition** in supported configs; actual min/max node counts and HA behavior depend on edition, Region, and the purchase page. **Having one RO does not imply surviving an entire Availability Zone failure**, because AZ placement is a separate choice.

### 3.2. Shared Storage Layer

**Shared storage** holds data files, redo logs, and durable cluster state. Compute nodes access the same logical data without duplicating full database copies per read node. Enterprise Cluster Edition uses PolarStore with high-performance distributed storage and networking; Standard Edition offers ESSD/cloud disk or PolarStore options per product rules.

**One logical copy does not mean only one physical copy exists.** Distributed storage maintains replicas against hardware failures; enabling multi-AZ HA may also keep a hot standby copy in a secondary zone. Avoid saying “there is no replication” to imply zero durability or instant RO reads.

### 3.3. PolarProxy

**PolarProxy** sits between applications and database compute nodes. Depending on endpoints/settings, it supports:

- Read/write routing and load balancing across read-only nodes.
- Session- or transaction-level connection pooling.
- Consistency coordination: eventual, session, or global per mode/version.
- Overload protection and edition-supported proxy features.
- Keeping the logical endpoint stable during primary failover (open connections can still drop).

**Proxy is not a SQL cache and will not fix a query missing an index.** Primary write contention, locks, and I/O/network capacity remain real bottlenecks.

### 3.4. Difference Between Read Scaling and Write Scaling

```text
Read QPS rises:
  -> optimize indexes/queries
  -> check RO utilization/lag
  -> add read-only nodes (scale-out)
  -> PolarProxy distributes SELECTs per endpoint and consistency

Write TPS rises:
  -> measure transactions/locks/redo, index/write amplification
  -> tune schema, batching, and queries
  -> scale up primary/cluster specs or use serverless if fitting
  -> evaluate sharding/multi-master only when justified
```

Adding ROs **never turns one primary into multiple writers**. Multi-master is a specialized product/edition feature requiring explicit verification of data partitioning, routing, and compatibility—never add ROs and claim multi-writer support.

## 4. Choosing Edition and Cluster Topology by Workload

| Model | Meaning | Suitable Scenarios | Things to Verify |
| --- | --- | --- | --- |
| **Standard Edition, single node** | Standard compute/storage separation with only one compute node | Dev/test, cost-sensitive small systems | Single node limits HA; proxy doesn't create a second failover node |
| **Standard Edition, multi-node** | Primary + read-only nodes, storage chosen per edition | Small–medium workloads needing read scale | Node limits, ESSD/PolarStore storage, HA features |
| **Enterprise Cluster Edition** | Primary + RO nodes on shared PolarStore, PolarProxy | Production OLTP with heavy reads, HA, high throughput | RO count, hot standby/AZ, storage class and price |
| **Enterprise Multi-master** | Multiple writers via dedicated feature | Workloads needing partitioning or multi-write points | Does not replace primary/RO by default; understand transaction scope/limits |
| **PolarDB Serverless** | Dynamic CPU/memory in PCUs and bounded RO scaling | Variable/seasonal loads, spiky traffic | Min/max PCU, scaling latency, QoS, engine/Region support |
| **GDN (Global Database Network)** | Links primary cluster to secondary clusters across Regions | Regional DR, local reads, geo-distribution | Cross-region lag, write latency, failover plan, and fees |

**Starting decision:** for a 24/7 Orders system across microservices needing SLAs and read/write separation, examine **Enterprise Cluster Edition with one primary and at least one read-only node**, selecting an HA mode matching RPO/RTO. For small steady workloads, compare RDS MySQL and Standard Edition; for bursty workloads, benchmark Serverless.

### 4.1. Node Count Is Not Database Size

A cluster with two compute nodes does not double write capacity. Compute node count affects read capacity/HA, whereas storage usage comes from data pages, indexes, binlogs/redo/temp files per engine and edition. Measure **read/write mix, p95 latency, CPU, active connections, IOPS, and replication lag** before purchasing extra nodes.

### 4.2. Serverless: PCU Is Not Fixed vCPU

PolarDB Serverless configures min/max **PolarDB Capacity Units (PCU)** per node, min/max RO node counts, and load-driven compute scaling. Per **10/2026** cluster creation docs, new Serverless clusters do not support MySQL 5.6; CPU architectures and features vary by edition.

Do not assume all fixed-spec clusters share the same autoscaling rules. Per 2026 docs, **traditional auto scaling** in certain product paths applies primarily to MySQL 5.6, while newer engines offer **Serverless** or **serverless for fixed-spec clusters**. Database Autonomy Service (DAS) features carry separate rules and should not be conflated with PCU autoscaling.

## 5. Connection Endpoints: Primary, Cluster, and Custom/Read-Only

Applications must never hardcode a compute node's IP. Use the **Console-assigned hostname endpoint**, typically over private VPC networking; each endpoint has a host and port (MySQL typically `3306`).

| Endpoint | Function | When to Use | Pitfalls |
| --- | --- | --- | --- |
| **Primary endpoint** | Connects to primary node for reads/writes | Transactions strictly needing writer routing, migrations/DBA | All reads hit primary; adding ROs won't offload it |
| **Cluster endpoint — Read/Write** | Routes writes/reads through PolarProxy per policy | **Sensible default** for APIs/OLTP | Read-after-write depends on consistency and session/transaction |
| **Custom cluster endpoint** | Selects node subset with custom routing/consistency/pooling | Isolate reporting reads, BI, batch jobs from APIs | Omitting RO nodes or misconfiguring causes skewed load |
| **Read-only cluster endpoint** | Sends queries exclusively to configured read-only nodes | Dashboards/reporting tolerating lag | Never send DML/write transactions; may lack primary fallback per mode |

Per connectivity docs, **read-only endpoints contain only RO nodes**—you cannot configure a read-only endpoint holding only the primary. Cluster endpoints can run in read/write or read-only mode; check **Network and Endpoints** in the Console instead of guessing from DNS names.

### 5.1. Example Architecture: One API, Two Workload Classes

```text
Orders API (insert/update order, checkout)
  |
  +-- DB_CLUSTER_RW_HOST (PolarProxy read/write + session consistency)
  |      -> primary: writes/transactions
  |      -> RO A/B: eligible reads
  |
Reporting Job (heavy queries, different SLA)
  |
  +-- DB_REPORT_RO_HOST (custom read-only endpoint)
         -> RO B or dedicated RO
```

Configure **cluster endpoint scope and node lists** carefully; there is no guarantee heavy report reads will not affect the API if they share storage/I/O/compute. For heavy analytical reporting, evaluate indexes/IMCI or a dedicated analytics engine rather than just adding ROs.

### 5.2. Transactions and Routing

In split mode, **DML** (`INSERT`, `UPDATE`, `DELETE`), `SELECT ... FOR UPDATE`, and statements inside transactions normally route to primary per PolarProxy rules. Never open a transaction and try to force a `SELECT` onto an RO via hints unless you fully understand the engine semantics.

For a checkout flow doing `INSERT order` and `UPDATE stock`, keep the entire transaction on the writer. Splitting SQL of **one business transaction** across multiple connections/read-only nodes can violate ACID/consistency.

## 6. Read/Write Splitting and Three Common Consistency Levels

### 6.1. Why Shared Storage Still Has Read Lag

Even though compute nodes share one logical data store, RO nodes must still sync **redo/metadata and replay state**, which can lag behind the primary. An immediate `SELECT` after `INSERT` can see stale data if the proxy routes it to an RO that hasn't finished replaying.

```text
T0: Session A INSERT order=1001 -> primary COMMIT
T1: Session B SELECT order=1001 -> RO A has not replayed yet
T2: Session B sees "not found"
T3: RO A catches up -> SELECT now sees the order
```

### 6.2. Consistency Selection Table

| Level | Guarantee and Mechanism | Suitable For | Trade-off |
| --- | --- | --- | --- |
| **Eventual consistency** | ROs serve reads immediately without waiting for latest state; catch up over time | Public catalogs, lag-tolerant dashboards | Can read stale data even right after writing |
| **Session consistency** | Read-your-writes within the same session/connection on an eligible endpoint | Most OLTP APIs | Different sessions may not see new writes immediately |
| **Global consistency** | Ensures latest data across sessions via proxy/replay coordination | Workflows needing cross-session freshness | Can add wait latency/primary pressure |
| **Global consistency — high-performance mode** | Kernel-assisted optimization on specific MySQL versions | Strong consistency needs on supported versions/Regions | Must check versions, semantics, and benchmark |

Per **06/2026** PolarDB docs, **Session consistency** is a sensible default for most cases. Higher levels cost latency/CPU and carry version prerequisites. **Never turn on Global across every endpoint just because the name sounds safer**: prove cross-session requirements exist and measure the performance overhead.

### 6.3. Session Consistency and Connection Pooling

Suppose an HTTP request creates an order using DB connection X, and a subsequent HTTP request fetches it using DB connection Y from the app pool. **Those are two distinct database sessions**; `session consistency` does not promise Y immediately sees X's write. When endpoints/drivers change sessions, use global consistency, force critical queries to the writer, or return committed state directly from the write API response.

For queries requiring strict accuracy, PolarDB supports the SQL hint `/* FORCE_MASTER */` to route to primary via proxy. Hints are **scoped tools**, not an excuse to abandon consistency policies or dump all reporting onto the writer.

```sql
-- Example reading an order immediately after a write workflow in another session.
/* FORCE_MASTER */ SELECT status, total_amount
FROM orders WHERE id = 1001;
```

Verify hint syntax and SQL driver compatibility on your real PolarDB version; test execution plans, transactions, and proxy modes before production.

## 7. Connection Pooling: App and PolarProxy Are Two Separate Layers

An ACK Deployment with 20 Pods each opening a 30-connection pool can create **600 client connections** to the database. If the proxy opens backend connections per node/route, internal sessions can grow higher than expected, impacting `max_connections`, memory, or thread contention.

PolarProxy offers two pooling modes:

| Type | When to Consider | Important Limitations |
| --- | --- | --- |
| **Proxy pooling disabled** | App already maintains stable pools with few connections/Pod | Scaling app pools requires capping the total |
| **Session-level pool** | Many short-lived connections, saves handshakes | Reduces connection churn, **does not** reduce active concurrency; idle backend connections hold slots |
| **Transaction-level pool** | Many client connections from serverless/PHP/lambda with short transactions | Session state, prepared statements, temp tables, user vars can pin connections, reducing multiplexing |

**Recommendation:** if Spring Boot uses HikariCP or another app pool, start by evaluating **proxy pooling disabled** and test empirically. PolarDB **07/2026** docs note proxy pools operate independently of app pools; never stack both unverified.

### 7.1. Initial Capacity Formula

```text
upper_bound_client_connections
  = replica_count × maximum_pool_size_per_replica
  + connections for admin/jobs/BI

20 Pods × 15 connections / Pod = 300 app connections
```

This is a configured ceiling, not active query concurrency. As autoscaling adds Pods, this ceiling rises. Ensure database, proxy, network, and query latency tolerate peak load, enforce connection timeouts and circuit breakers, and prevent all Pods from reconnecting simultaneously after failover.

## 8. Sample Schema and Transactions for Orders

The SQL below uses MySQL 8-compatible syntax. Run only in an authorized lab database.

```sql
CREATE DATABASE IF NOT EXISTS orders_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

USE orders_lab;

CREATE TABLE orders (
  id BIGINT NOT NULL PRIMARY KEY,
  customer_id BIGINT NOT NULL,
  status VARCHAR(24) NOT NULL,
  total_amount DECIMAL(18,2) NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  KEY idx_customer_created (customer_id, created_at),
  KEY idx_status_created (status, created_at)
) ENGINE=InnoDB;

CREATE TABLE order_items (
  order_id BIGINT NOT NULL,
  line_no INT NOT NULL,
  sku_id BIGINT NOT NULL,
  quantity INT NOT NULL,
  unit_price DECIMAL(18,2) NOT NULL,
  PRIMARY KEY(order_id, line_no),
  KEY idx_sku_id(sku_id),
  CONSTRAINT fk_order_items_order
    FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB;
```

### 8.1. Order Creation Transaction

```sql
START TRANSACTION;

INSERT INTO orders (id, customer_id, status, total_amount)
VALUES (1001, 88, 'CREATED', 150000.00);

INSERT INTO order_items (order_id, line_no, sku_id, quantity, unit_price)
VALUES (1001, 1, 5001, 2, 75000.00);

COMMIT;

-- Use the same session or read from writer when immediate visibility is needed.
SELECT id, status, total_amount FROM orders WHERE id=1001;
```

If an error occurs between the two `INSERT`s, `ROLLBACK` prevents orphaned orders missing items. If the client loses connection during `COMMIT`, **you cannot assume the transaction failed**; use an `orderId`/request idempotency key and check state before retrying to prevent duplicate orders. Database failover never replaces safe app retry logic.

### 8.2. Heavy Queries and Indexes

```sql
EXPLAIN
SELECT customer_id, COUNT(*) AS count_orders, SUM(total_amount) AS total
FROM orders
WHERE status = 'PAID'
  AND created_at >= '2026-11-01'
  AND created_at < '2026-12-01'
GROUP BY customer_id;
```

Inspect `EXPLAIN`, cardinality/indexes, rows examined, scans, and memory; never rely on RO scale-out to cure full scans across hundreds of millions of rows. Heavy reports may belong on a **custom read-only endpoint**, IMCI features, or a separate OLAP store depending on consistency and latency needs.

## 9. VPC, IP Whitelists, TLS, and Database Accounts

```text
VPC orders-prod: 10.42.0.0/16
   |
   +-- ACK/ECS app subnet A: 10.42.0.0/24
   +-- ACK/ECS app subnet B: 10.42.1.0/24
   |
   +-- PolarDB private cluster endpoint: 3306
            |
            +-- DB app user (appropriate DML)
            +-- read-only report user
            +-- restricted migration/admin user
```

**Addresses above are examples**, not real VPCs/endpoints. Prefer **private endpoints** when ECS/ACK and PolarDB share a VPC or supported network link; never request a public IP for intra-cloud apps.

### 9.1. Four Permission Layers That Must Align

| Layer | What to Configure | Common Mistakes |
| --- | --- | --- |
| Networking | VPC/vSwitch, routes, DNS, and port 3306 | Pod cannot resolve endpoint or has no route |
| PolarDB whitelist | Allowed client IPs/CIDRs or SGs | Network reachable yet DB rejects source IP |
| DB Account / `GRANT` | App user, report user, schema-scoped rights | `Access denied for user`, missing `SELECT`/`INSERT` |
| Encryption / credentials | TLS/SSL certificates, secret lifecycle, KMS/TDE as needed | Hardcoded passwords, expired certs, unencrypted transit |

**RAM** controls who can create/delete clusters or edit whitelists/endpoints/backups via Alibaba Cloud APIs; **MySQL accounts** control who executes SQL inside the DB. A RAM Role authorized to view the PolarDB Console **does not automatically gain `SELECT` rights in MySQL**.

### 9.2. Secure Setup Procedure

1. Create the PolarDB cluster in the matching Region/VPC with private networking.
2. From ACK/ECS, verify the actual connection source IP (confirm with Terway/VPC NAT).
3. Create a whitelist group scoped to exact client IPs/subnets or security groups; **never use `0.0.0.0/0` in Production**.
4. Create a least-privilege database account for the app, separating migration/admin accounts from runtime.
5. Enable and test SSL/TLS per endpoint and policy; verify CA validation and certificate rotation.
6. Store DB credentials in a secrets manager or RBAC/encryption-protected Kubernetes Secret; never commit YAML literal secrets to Git.
7. Verify auditing, slow SQL, backups, and alerts before opening live traffic.

### 9.3. Test Connection Command from Lab Bastion/ECS

```bash
# Use the HOSTNAME from PolarDB Console, never guess an IP.
# Never supply a real password on the command line.
mysql --host="REPLACE_WITH_PRIVATE_CLUSTER_ENDPOINT" \
      --port=3306 --user="orders_app" --password \
      --database="orders_lab"
```

The client prompts interactively for the password. If SSL enforcement is enabled, add `--ssl-mode=VERIFY_IDENTITY` and the matching CA for your MySQL client/PolarDB version; never use TLS `DISABLED` just to “get logged in”. Never run MySQL clients over the public Internet when VPC access works.

## 10. Provisioning PolarDB for MySQL in Console: Decisions and Impacts

Cluster creation must be driven by **workload and failure domains**, not just picking the cheapest option on the purchase page. Console labels can evolve, yet the design sequence stays consistent.

### 10.1. Step 1 — Survey Workload and SLO Requirements

Before creating a cluster, measure or estimate:

| Question | Orders Example | Impact |
| --- | --- | --- |
| Engine/version | MySQL 8.0-compatible | SQL limits, drivers, edition, and migration |
| Current total data | 250 GiB, growing 20 GiB/month | Storage type and backup retention |
| Read/write mix | 80% `SELECT`, 20% DML | Sizing RO nodes, PolarProxy |
| Peak connections | 300 app connections | Proxy/app pools and compute node count |
| p95 SLO | Single read API below internal threshold | Session consistency and cache testing |
| HA | Survive single node loss, consider AZ loss | RO failover, hot standby, and placement |
| RPO/RTO | Business-approved targets | Backup/PITR, GDN, restore drills |
| Budget | Budget with alerts | Compute, storage, backups, DAS, network |

Numbers in the table are hypothetical, **not PolarDB commitments**. Do not treat marketing claims like “scales in seconds” as app SLOs without measuring connection warm-up, transaction backlogs, and query latency.

### 10.2. Step 2 — Choose Engine, Edition, Billing, and Region

In **PolarDB Console → Clusters → Create Cluster**, pick **PolarDB for MySQL**, engine version, **Standard or Enterprise/Cluster Edition**, and **Subscription/Pay-as-you-go/Serverless** billing per current options. Choose a Region close to ECS/ACK and dependent services, factoring in HA/GDN availability and data residency.

**Do not choose Serverless just because a batch job spikes**: evaluate scale-in/scale-out latency, minimum PCUs, warm-up behavior, and sensitivity to cold paths. For steady 24/7 loads, fixed specs can be cheaper at high utilization.

### 10.3. Step 3 — Choose Node Topology and HA Mode

For low-budget labs, pick an entry Console configuration and explicitly note it is not Production HA. For Production, prefer at least **one RO node for node-level failover** and consider **dual-zone hot standby** or multi-AZ HA modes based on DR requirements.

Verify whether the selected mode includes **compute standby in the secondary zone** or hot standby storage only. Those two differ in recovery time/post-failover capacity and cost. Having an RO in one AZ does not guarantee fast recovery if **the entire AZ** goes down.

### 10.4. Step 4 — Network and Accounts

Select the right VPC/vSwitch, tight IP whitelist or security group, and create a dedicated runtime database account. Use the **private cluster endpoint** from ACK/ECS whenever possible. Enable SSL/TLS and verify certificate validation on the real endpoint.

### 10.5. Step 5 — Initialize Schema, Backups, and Observability

Initialize databases/schemas via migration tools (Flyway/Liquibase or approved DDL workflows), set backup retention, enable slow SQL/metrics/alerts, prepare connection checks and benchmarks, and only then route app traffic to the endpoint.

## 11. High Availability: Node Failover vs AZ Failover

### 11.1. Primary Failover Within the Same Cluster

When the primary compute node fails, PolarDB can promote an eligible read-only node to primary. The logical endpoint remains valid, though **open connections and active transactions may drop** during the switch.

Per PolarDB for MySQL docs updated **15/09/2026**, failover can interrupt connections for roughly **20–30 seconds** without a hot standby read-only node, or **5–10 seconds** when enabled under product prerequisites. In extreme cases, disruption can stretch to several minutes. This is **product planning guidance**, not an RTO guaranteed to every app.

```mermaid
sequenceDiagram
    participant App as Orders API
    participant Proxy as PolarProxy endpoint
    participant P as Primary A
    participant R as Read-only B
    App->>Proxy: BEGIN; UPDATE orders...
    Proxy->>P: Write transaction
    Note over P: Primary fails
    P--xProxy: Connection lost
    Proxy-->>App: Error / disconnect
    Note over Proxy,R: Elect new primary per PolarDB mechanism
    App->>App: Reconnect + verify old transaction outcome
    App->>Proxy: Safe retry using request idempotency key
    Proxy->>R: R has become new Primary
    R-->>App: Reconciled business result
```

**Core point:** when a TCP connection drops mid-`COMMIT`, the app **cannot tell** whether the transaction committed or rolled back. Never blindly retry a payment or `INSERT` with a new ID. Use unique business keys, transaction idempotency/outbox, and check state before retrying.

### 11.2. Single-AZ, Dual-AZ, and Three-AZ Topologies

| HA Mode | Compute and Storage | Suitable For | Risk / Cost |
| --- | --- | --- | --- |
| **Single-AZ** | Primary compute and storage in primary zone, no secondary-AZ hot standby storage | Labs, dev/test, or workloads tolerating AZ outages | Slower recovery if entire AZ fails |
| **Dual-AZ hot standby storage** | Primary compute in primary AZ, standby storage copy in secondary AZ | Common production needing datacenter redundancy | Storage replica cost; AZ switchover may need time to spin up compute |
| **Dual-AZ storage + compute standby** | Standby storage and standby compute in second AZ | Production requiring immediate post-failover capacity | Compute standby and storage raise cost |
| **Three-AZ with logger node** | Sync/replication across three AZs per product | Critical transactional loads needing high HA/consistency | Limited Region support; verify SLAs and pricing |

Per **08/2026** HA docs, not every Region supports every mode. Certain HA modes can be converted, yet **not all conversion directions are supported**; three-AZ mode carries special conversion restrictions. Decide before purchasing or re-architecting.

### 11.3. Distinguishing Node Failures from AZ Failures

```text
Node A (primary) fails, AZ stays healthy:
  -> Eligible RO B in the cluster is promoted; endpoint persists, connections reset

AZ A fails completely:
  -> without secondary AZ/hot standby, cluster struggles to serve from another AZ
  -> with eligible dual-/three-AZ mode, fails over per configuration
  -> app must also have capacity, routes, DNS, and spare connections
```

**Never extrapolate primary-node failover times to full-AZ outages.** AZ-level RTO/RPO depends on hot standby mode, replication mode, network, and failure specifics. If cross-zone automatic switchover is available, verify it is enabled and rehearse within authorized bounds.

## 12. Global Database Network (GDN): Extending DR Across Regions

**Global Database Network** connects a **primary cluster** to **secondary clusters** in other Regions per supported configurations. Each secondary serves local reads; writes are normally forwarded back to the primary cluster over inter-Region links. Replication is typically **asynchronous**, so secondaries can lag and must not be assumed universally up to the millisecond.

```mermaid
flowchart LR
    UA["App Region A"] --> EA["Cluster endpoint A"]
    UB["App Region B"] --> EB["Cluster endpoint B"]
    EA --> PA["GDN Primary Cluster, Region A\nRead + Write"]
    EB --> RB["GDN Secondary Cluster, Region B\nLocal Reads"]
    RB -. "Cross-region replication" .-> PA
    EB -->|"Writes forwarded to primary"| PA
```

**Diagram note:** logical replication flows **primary → secondary**; writes sent to a secondary endpoint **forward back to primary**, rather than two clusters accepting independent writes. Internal proxy/traffic details vary by version and GDN edition.

### 12.1. When Is GDN Needed?

- Apps serving users across multiple Regions wanting lower read latency via local secondaries.
- **Regional disaster recovery** needs with controlled primary switchovers.
- Organizational policies requiring secondary data copies in another location per approved rules.

### 12.2. What GDN Does Not Solve

- **Does not turn Regions into multi-writers**: forwarded writes still incur cross-Region RTT.
- **Does not replace immutable backups**: an accidental `DELETE FROM orders` on primary replicates.
- **Does not guarantee zero data loss across all outages**: async replication has lag; align with approved RPO.
- **Does not handle app-tier API/network failover automatically**: requires global DNS, routing/circuit breakers, and runbooks.

**10/2026** docs note GDN MySQL prerequisites covering **Enterprise Cluster Edition**, engine/minor versions, RO nodes, and supported Region lists; features like database/table restore inside GDN carry constraints. **Never assume you can join any two arbitrary PolarDB Standard clusters into a GDN.**

### 12.3. Region Switchover Runbook

1. Monitor lag, data size, and primary/secondary health.
2. Before a planned switchover, throttle writes and wait for replication catch-up per product workflow.
3. Ensure target-Region security/networking and app endpoints are ready for traffic.
4. Execute switchover via **GDN Console/API**, never manually turning both into writers.
5. Verify DNS/global endpoints, connection resets, business idempotency, and check for missing writes.
6. Reconcile data, update status, and plan failback once stable.

## 13. Scaling Clusters: Read-Only Nodes, Spec Upgrades, Serverless, and Query Tuning

### 13.1. Scaling Reads via RO Nodes

When RO CPU/active queries climb, add read-only nodes via PolarDB Console within quota/edition limits. PolarProxy automatically distributes eligible reads to new nodes if included in the endpoint. Evaluate:

- **Node counts and specs**, before/after per-node metrics.
- Consistency policy: global consistency or transaction load can force reads back to primary.
- Connection distribution: proxy/client pools can skew traffic.
- Long-running queries, full scans, hot rows, and lock contention still bottleneck.
- Cost: adding RO nodes raises compute fees without necessarily duplicating data storage in Enterprise shared storage.

### 13.2. Write Scaling Requires More Than Adding ROs

When primary CPU spikes on `INSERT`/`UPDATE`, inspect slow SQL, index write amplification, transaction duration, locks/deadlocks, batch sizes, and connections. You can scale up compute node specs or move up tiers; Serverless/fixed-spec dynamic adjustments have edition-specific bounds. Only consider multi-master/sharding when write load truly exceeds one primary and the team can operate partitioning logic.

### 13.3. Setting Sensible Serverless Min/Max Bounds

Hypothetical configuration example:

```text
Workload: Checkout API + nightly reports
Primary PCU range:  2 .. 16   (illustrative only, check console)
RO node count:      1 .. 3    (depends on edition and quota)
Scale trigger:      platform-managed per CPU/workload
Observation:        checkout p95, CPU/PCU, slow SQL, cost, lag
```

Never treat these numbers as universal defaults. Serverless has limits on PCU steps, billing, node scaling, and minimum capacity per engine/Region; load-test spikes and measure p95 before/after scaling.

### 13.4. Scaling Without Adding Nodes

| Problem | First Action |
| --- | --- |
| Full-scan query | Add indexes matching selectivity and query plans |
| Long table/row locks | Shorten transaction duration, improve concurrency design |
| Many idle connections | Shrink app pools, evaluate proxy pooling by profile |
| Heavy report queries | Custom read-only endpoint/IMCI/OLAP |
| Unbounded historical tables | Partition/archive/offload to OSS per business rules |
| Stale-cache data bugs | Fix consistency and invalidation, do not buy more ROs |
| Connection burst when ACK scales out | Backpressure, pool caps, and health probe tuning |

## 14. Backups, PITR, and Restore: Shared Storage Does Not Replace Backups

Replicated storage delivers infrastructure durability and HA, yet **users can still drop tables or overwrite wrong values across all nodes**. Independent backups and recovery plans remain essential.

Per PolarDB for MySQL docs updated **12/10/2026**:

- **Data backup** snapshots cluster data at a point in time.
- **Physical log backup** captures incremental changes after snapshots.
- Combined backups + redo/logs within retention enable **Point-in-Time Recovery (PITR)**.
- **Cluster-wide** and **database/table-level** restore workflows exist per edition/version with distinct impacts; test before relying on them.
- Backup storage fees can accrue beyond free quotas/retention or for special features; backups can optionally remain in a recycle bin after cluster release.

### 14.1. Distinguishing Restore Workflows

| Scenario | Approach | Caution |
| --- | --- | --- |
| Cluster corrupted or needs reverting to time T | Cluster PITR/restore from backup set per product | May create a new cluster or restore in-place per workflow; check endpoints |
| `orders` table accidentally dropped | Database/table restore to T before incident | Avoid overwriting every table when only one broke |
| Single row updated wrongly | Restore table under temp name, compare and merge per business | Avoid full-DB restore if valid newer transactions exist |
| AZ outage | HA failover if supported by topology | Failover never undoes a bad `DELETE` |
| Full Region outage | GDN/DR + independent backups | Lag/RPO and traffic cutover runbooks |

**Caution:** database/table restores may spin up temporary nodes, take time, and incur extra fees; inside GDN, certain database/table restore methods **are unsupported directly**. Never write a runbook without verifying your actual cluster's limitations.

### 14.2. RPO and RTO

```text
RPO = maximum acceptable data loss (in time)
RTO = maximum acceptable time from failure to service recovery

Example business targets:
  RPO <= 5 minutes
  RTO <= 30 minutes
```

These are **sample targets**, not PolarDB SLAs. Verify backup log retention, replication lag, failover mode, measured restore times, and cutover procedures to prove feasibility. Raising backup frequency without testing restores does not prove RTO.

### 14.3. Rehearsing PITR in a Lab

1. Create a test table, insert data, and record timestamp T0.
2. Make a controlled bad change at T1 (lab table only) and confirm queries see the bad state.
3. Open Console **Backup and Restoration** and pick a snapshot/log timestamp before T1 per supported mode.
4. Restore to a temporary environment/table where possible; compare checksums/row counts and records.
5. Plan how to restore valid data without clobbering legitimate transactions after T0.
6. Record measured RTO, results, snapshot/restore fees, and required permissions.

Never run `DROP DATABASE` in Production as a test. Before any full-cluster restore, secure approvals and SQL/app rollback plans.

## 15. Migrating from RDS MySQL or Self-Managed MySQL to PolarDB

Alibaba Cloud supports **RDS MySQL → PolarDB MySQL** upgrades/migrations and **Data Transmission Service (DTS)** for schema/full/incremental sync per config.

```mermaid
flowchart LR
    SRC["RDS MySQL / self-managed MySQL"] -->|"Schema + full sync"| DTS["DTS migration task"]
    SRC -->|"Incremental binlog/CDC"| DTS
    DTS --> DST["PolarDB for MySQL cluster"]
    TEST["App compatibility + data validation"] --> DST
    DST --> CUT{"Cutover approved?"}
    CUT -->|Yes| APP["Orders API -> PolarDB endpoint"]
```

### 15.1. Steps Before Cutover

1. **Compatibility assessment:** MySQL version, collations, charsets, storage engines, triggers, stored procedures, events, SQL modes, transaction isolation, `binlog`, JSON/DDL, and drivers.
2. **Choose target topology:** Enterprise/Standard, compute, storage, AZ HA, VPC/whitelist, and endpoints.
3. **Configure DTS:** schema migration, full data load, and incremental sync per product capabilities. For on-prem, set up VPN/Express Connect/CEN, source binlogs, and account privileges.
4. **Measure source impact:** full copies consume I/O/CPU/network and can trigger slow queries on the source; throttle DTS speed if needed.
5. **Dual-run and test:** compare row counts, checksums, sample queries, transaction latency, write consistency, user grants, and business outputs.
6. **Approved cutover:** pause/quiesce source writes, wait for DTS lag to reach target, adjust read/write roles, and switch app endpoints.
7. **Post-switch monitoring:** watch errors, latency, deadlocks, 5xx, replication/migration state, and data consistency. Keep the source until the agreed rollback window closes.

**Never allow both source and target to take independent writes** during one-way sync, risking split-brain and corruption. Post-cutover rollback to source requires reverse replication or data reconciliation—never just flipping the hostname back.

### 15.2. Common Migration Risks

| Risk | Mitigation |
| --- | --- |
| High DTS lag | Throttle full copy, scale capacity, tune slow source SQL |
| Incompatible schema | Test DDL, collations, and SQL modes in Staging |
| Source tables lacking PK | Add PKs where feasible, verify CDC behavior |
| Stray writes on source at cutover | Freeze writes and verify final catch-up |
| App not whitelisted on target endpoint | Test connectivity/TLS before go-live |
| Reporting hits read-only endpoint causing stale reads | Set proper consistency and run read-after-write tests |
| Rollback after target accepts new writes | Requires reverse sync/reconciliation and RPO sign-off |

**09/2026** DTS docs warn about **foreign-key cascades/constraint checks** during schema/full/incremental phases in certain sync modes; verify your specific DTS task characteristics rather than promising absolute “zero-downtime” migration.

## 16. Monitoring and Performance Tuning: Inspect Primary, RO, and Proxy Separately

Checking only “cluster CPU 30%” is inadequate. You must know whether primary has write locks, an RO has a CPU spike, the proxy is saturated, or app pools hold too many connections. **PolarDB Console → Performance Monitoring** breaks down metrics by cluster, **Database Proxy**, and **compute node**; **Database Autonomy Service (DAS)** adds slow SQL, Performance Insight, and SQL analysis where supported.

### 16.1. Key Metric Groups

| Component | Metrics / Signals | Anomaly | Diagnostic Question |
| --- | --- | --- | --- |
| Primary | CPU, active sessions, TPS, row locks/deadlocks | High CPU, slow writes, rising lock waits | Which SQL locks rows? Index write amplification? |
| Read-only nodes | CPU/QPS, latency, replay/replication lag | RO A 90% vs RO B 10% | Does proxy endpoint include both? Skewed connections? |
| PolarProxy | Client/backend connections, throughput, routing | Connection spikes, errors after ACK scale-out | Pool settings, node weights, consistency level? |
| Storage | Used bytes, IOPS, throughput, read/write latency | I/O bottleneck, temp file growth | Indexes/scans, storage class/PL, query shape? |
| SQL | Slow queries, rows examined, plans, p95/p99 | Large scans, filesort/temp tables | Missing composite index? Cardinality shift? |
| HA | Node state, failover events, endpoint changes | Connection resets, role flips | Does app reconnect cleanly with idempotency? |
| Backup | Latest snapshot/log backup, retention, restore jobs | Backup gaps or short PITR window | Meets RPO and passes restore drills? |
| Security | Failed logins, whitelist/role edits, TLS expiry | Auth failures | RAM/DB privileges, cert rotation? |
| Cost | Compute node-hours, storage byte-hours, backup/traffic | Budget climbs with RO/HA | Idle nodes, retention/capacity, GDN fees? |

### 16.2. Diagnostic SQL Commands

```sql
SELECT VERSION() AS mysql_compatible_version;
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL STATUS LIKE 'Questions';
SHOW GLOBAL STATUS LIKE 'Com_select';
SHOW GLOBAL STATUS LIKE 'Com_insert';
SHOW GLOBAL STATUS LIKE 'Innodb_row_lock%';
SHOW VARIABLES LIKE 'max_connections';
SHOW FULL PROCESSLIST;
```

Run only with an observation-scoped account. `SHOW FULL PROCESSLIST` can expose sensitive SQL/usernames; avoid posting outputs publicly. Engine variables vary by version, so cross-check against Console metrics and docs.

### 16.3. Slow SQL Tuning Workflow

1. Rank top SQL templates by **total execution time**, frequency, p95, and rows examined.
2. Pick one template and run `EXPLAIN` safely; inspect index usage and join order.
3. Optimize the query, composite indexes, pagination, or transaction scope; avoid tweaking global parameters to mask bad SQL.
4. Re-measure CPU/I/O/latency before–after and write overhead from added indexes.
5. Only then consider adding ROs, raising PCUs, or upgrading storage performance tiers if bottlenecks remain.

**09/2026** Slow SQL docs note long statements may be truncated; inspect query digests and application source code for large SQL.

## 17. Connecting Spring Boot/ACK Securely to PolarDB

Sample Spring Boot configuration using MySQL Connector/J and HikariCP. **This is illustrative**, lacking complete TLS truststore setup and workload benchmarking:

```yaml
spring:
  datasource:
    url: jdbc:mysql://${POLARDB_CLUSTER_RW_HOST}:3306/orders_lab?connectTimeout=5000&socketTimeout=15000
    username: ${POLARDB_APP_USERNAME}
    password: ${POLARDB_APP_PASSWORD}
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 5000
      validation-timeout: 3000
      max-lifetime: 1500000
  jpa:
    open-in-view: false
```

Inject variables from approved runtime secrets/configs; never commit passwords to Git. Enable **SSL/TLS and verify CA/hostname** matching MySQL Connector/J, PolarDB version, and org policy. The sample URI does not enable certificate verification automatically.

### 17.1. Summing Connections Across Replicas

If ACK scales up to 25 replicas with `maximum-pool-size=12`, the app ceiling is roughly **300 connections**, excluding admin/reporting/jobs. Budget using HPA **`maxReplicas`**, not current Pod count. After primary failover, many Pods reconnect at once; use backoff/jitter and tuned readiness probes to prevent thundering herds.

### 17.2. Read-After-Write Across Multiple HTTP Requests

`POST /orders` may hit Pod A while the immediate `GET /orders/1001` hits Pod B on a different connection. Under **Session Consistency**, two requests are not guaranteed to share a database session.

- If immediate visibility is mandatory, use **Global Consistency** on the appropriate endpoint or route the query to the writer.
- If eventual consistency is acceptable, surface asynchronous status clearly and let the client poll within a deadline.
- Often the `POST` response can return committed data directly instead of issuing a second `SELECT` from an RO.
- Use order versions/revisions to detect stale responses in complex flows.

**Never insert fixed `sleep 100ms` calls after writes** to hide replica lag; load and replay times fluctuate.

### 17.3. Failover and Transaction Retries

```text
1. POST /orders carries a fixed orderId or idempotencyKey.
2. App runs BEGIN; INSERT with UNIQUE(orderId/idempotencyKey); COMMIT.
3. If connection drops mid-COMMIT:
   - reconnect with backoff,
   - SELECT by business key to check if prior transaction committed,
   - already exists: return existing result,
   - absent: conditionally retry with the same key, never minting a new ID.
4. If external payment/email side effects exist: reconcile separately to avoid repeats.
```

In Spring, retries must align cleanly with transaction boundaries; never reuse broken JDBC connections. Never retry transactions with external side effects unless downstream services are idempotent.

### 17.4. Isolating Reporting

For long analytical queries, use a **custom read-only endpoint** with a dedicated batch/reporting pool, query timeouts, and off-peak scheduling. If reports still contend for storage I/O, evaluate IMCI, a data warehouse, or precomputed aggregates instead of simply adding RO nodes.

## 18. Security: TLS, TDE, RAM, and Auditing

### 18.1. SSL/TLS Connections

Per PolarDB for MySQL docs updated **08/2026**:

- SSL carries **per-endpoint** limits; depending on version, a cluster may only enable encryption on **one endpoint at a time**.
- Certificates must be renewed/rotated before expiry, updating app CAs/truststores on schedule.
- Enabling/disabling TLS or changing certificates/endpoints can **restart the cluster**, causing brief downtime.
- TLS adds overhead, yet verification must never be disabled just to chase latency.

### 18.2. Transparent Data Encryption (TDE)

**TDE** encrypts data files at rest in storage; **it does not replace TLS for data in transit**. Per 2026 docs:

- Choose service-managed keys or custom **Key Management Service (KMS)** keys per edition.
- Enabling TDE is **irreversible** per product restrictions and triggers a cluster restart.
- Disabling or losing a custom KMS key can render the database inaccessible upon restart.
- Serverless, GDN, and specific engine versions have extra constraints; check compatibility first.

Never test breaking a KMS key on a cluster holding real data. Establish rotation runbooks, backups, and restore tests before enabling TDE.

### 18.3. Separation of Duties

| Role | Appropriate Rights | Restricted Rights |
| --- | --- | --- |
| Platform/SRE | Cluster topology, backups, endpoints per approval | Deleting clusters or cutting retention unreviewed |
| DB admin | DDL/migrations/account grants per process | Embedding admin credentials in apps |
| Orders API | Business-schema DML | Cluster-wide `DROP`/`GRANT` |
| Reporting worker | `SELECT` via custom RO endpoint | DML/DB administration |
| DTS/migration account | Scoped source read, target write | Retaining broad rights post-cutover |
| Auditor | Read logs/backup status and configurations | Editing/deleting business data |

**RAM** restricts cloud control-plane actions; **SQL `GRANT`s** restrict in-database queries. Audit edits to whitelists, endpoints, backups, accounts, and encryption. Because SQL logs can capture PII, safeguard their retention and read permissions.

## 19. FinOps: Accounting for All PolarDB and Related Costs

| Category | Driven By | Governance |
| --- | --- | --- |
| Compute nodes | Primary/RO node specs and runtime | Right-size; measure read load before adding ROs |
| Serverless compute | PCU × duration × chosen mode | Bound min/max PCU; monitor actual billing |
| Storage | PSL4/PSL5 actual usage or ESSD provisioned capacity | Track data/index/temp/log growth and storage type |
| HA hot standby | Storage replica and compute standby per topology | Buy to match RPO/RTO, not price alone |
| Backups | Snapshots/log retention past free quota, temp restore nodes | Review retention/costs/cleanup |
| GDN | Secondary clusters and cross-region bandwidth | Use only when regional DR/local read requirements exist |
| DTS | Migration tasks/incremental sync | Budget duration of parallel dual-DB operation |
| Monitoring/audits | DAS/SQL audit/CloudMonitor/SLS | Keep forensic-grade logs without bloat |
| App/networking | ECS/ACK, VPC/NAT, service traffic | Allocate costs by app/env/owner |

**Storage billing differs by model:** Enterprise PSL4/PSL5 may bill by actual data used over time, while Standard ESSD bills provisioned capacity and auto-scaling limits. Enabling dual-AZ hot standby can raise storage fees; adding compute standby also adds fees. Never apply one GiB unit price across all Regions/editions.

```text
Cost_month ≈
  sum(compute_node_hours × node_unit_price)
  + sum(serverless_PCU_seconds × PCU_unit_price)  [if applicable]
  + storage_billable_GB_hours × storage_rate
  + HA_standby + backups + DTS + GDN/network + monitoring
```

For example, one primary and two ROs running 24/7 for 30 days equals **3 × 720 = 2,160 node-hours** for a full month, before discounts and node-tier differences. This is not a bill estimate: check live pricing for your exact Region, node classes, storage, HA, and retention.

## 20. Layer-by-Layer Troubleshooting

### 20.1. Diagnostic Flow When Orders API Reports DB Errors

```text
Orders API connection error?
  -> Are private cluster endpoint hostname/port exact?
  -> Are DNS/VPC/vSwitch/routes healthy?
  -> Does PolarDB whitelist allow the exact source IP/SG?
  -> Are TLS CA/hostname certificates valid?
  -> Are MySQL account/password/grants valid?
  -> Are Proxy and database nodes Running?
  -> App pool max/connection timeout and concurrency?
  -> Separate SQL/transaction/lock errors?
```

| Symptom | Hypothesis | How to Verify |
| --- | --- | --- |
| `Communications link failure` | DNS, network, TLS, failover, or proxy | DNS/TCP checks, Console node/events, app logs |
| `Access denied for user` | DB credentials/grants, client host | Account, whitelist, role; never fix with admin password |
| `Too many connections` | ACK Pod scale-up, oversized pools, backend caps | Replicas × pool, `Threads_connected`, proxy metrics |
| Read after write misses order | Eventual/session across different connections | Endpoint mode, consistency level, SQL routing |
| Reports still slow after adding RO | Poor query plan, missing index, shared storage I/O | DAS Slow SQL, `EXPLAIN`, per-node CPU |
| RO A hotter than RO B | Proxy endpoint excludes B, skewed sessions | Custom endpoint node list, per-node QPS |
| Primary CPU 100% | Write-heavy/locks/transactions or reads hitting primary | Lock waits, query templates, proxy mode |
| App errors after failover | Old transactions/connections lost, no reconnect | Failover events, pool health, retry logs |
| Restore missing data | Insufficient backup/log retention or wrong timestamp | Backup catalog, PITR window, restore runbook |
| High DTS lag | Source load/missing PK/target IOPS/network | DTS task details and data validation |
| Unexpected bill spike | RO/HA/GDN/backups, storage growth | Billing breakdown by resource, tags, and retention |

### 20.2. Read-Only Connectivity Checks

```bash
# Run from an authorized lab ECS/bastion; substitute real hostname.
getent hosts REPLACE_WITH_PRIVATE_CLUSTER_ENDPOINT
nc -zv REPLACE_WITH_PRIVATE_CLUSTER_ENDPOINT 3306
```

```sql
SELECT NOW(6) AS observed_time;
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
```

DNS/TCP success does not prove SQL permissions, TLS, or workload correctness. **Never open `0.0.0.0/0` in Production** just because one connection failed; trace source IPs and routes, separating network faults from MySQL auth errors.

## 21. Lab Exercise: Selecting a PolarDB Cluster and Verifying Read/Write Behavior

### 21.1. Lab Environment

Provision an authorized **lab PolarDB for MySQL cluster** in the same VPC as a lab ECS or ACK workload, with database `orders_lab` and synthetic data. If quota/budget allows, include at least one read-only node to observe read/write splitting. Enable budget alerts and record edition/HA mode before creating.

**If quota or budget is unavailable, submit designs/SQL/runbooks with expected results; never present unexecuted work as live measurements.**

Initial assumptions:

```text
Workload read/write mix: 70% SELECT, 30% DML
Peak connections:       200–400 app clients
Orders API replicas:    4 current, HPA max 20
Cluster:                PolarDB for MySQL
Primary node:           one writer
Read-only node(s):      >= 1 if edition/quota permits
Application endpoint:   private cluster endpoint, RW + session consistency
Report endpoint:        custom RO if isolating load
Data:                   100% synthetic
```

### 21.2. Tasks

1. **Workload analysis:** pick Standard/Enterprise/Serverless, RO count, and HA mode with a cost/risk table.
2. **Cluster diagram:** draw primary, RO nodes, PolarProxy, shared storage, VPC, HA zones, and apps.
3. **Connectivity:** retrieve private cluster endpoint, set whitelist, least-privilege account, and TLS per policy.
4. **Consistency check:** set Session for Orders API and Eventual for approved reports; explain cross-session behavior.
5. **Create schema:** run the lesson's `orders` and `order_items` SQL, inserting at least two dummy orders.
6. **Transactions:** test `COMMIT`/`ROLLBACK` in lab, verifying no partial orders persist.
7. **Read/write load:** run bounded concurrency; record primary and RO CPU/QPS plus p95 latency.
8. **Scale reads:** if quota permits, add an RO, checking endpoint node lists and before/after metrics.
9. **SQL tuning:** run `EXPLAIN` on reporting queries, test an index, and compare plans in lab.
10. **Failover plan:** design primary switchover/reconnect and idempotency; live tests require a maintenance window.
11. **Backup/PITR:** restore test data to a timestamp, comparing content/row counts and measuring duration.
12. **Migration design:** draft a DTS plan from RDS MySQL covering source freeze, lag, cutover, and data rollback.
13. **FinOps:** itemize primary/RO, storage, standby, backup, DTS, GDN, and network costs.

### 21.3. Testing Read-After-Write Across Two Sessions

Session A via cluster endpoint:

```sql
INSERT INTO orders (id, customer_id, status, total_amount)
VALUES (2001, 99, 'CREATED', 39000.00);
COMMIT;
```

Session B **on a separate connection** via cluster endpoint:

```sql
SELECT id, status FROM orders WHERE id=2001;
```

Results can diverge under **Eventual Consistency** if the RO hasn't replayed, while Session Consistency only guarantees read-your-writes **within the same session**. To prove behavior, check proxy/metrics to confirm whether the query actually hit an RO; one `SELECT` returning fresh data does not prove staleness cannot occur.

### 21.4. Acceptance Matrix

| ID | Action | Passing Condition |
| --- | --- | --- |
| T01 | Choose edition/RO | Justified by load, HA, cost, and Region limits |
| T02 | Private networking | ECS/ACK connects, tight whitelist, no Internet exposure |
| T03 | DB accounts | Runtime lacks admin `DROP`/`GRANT` |
| T04 | Orders transaction | `COMMIT`/`ROLLBACK` atomic across both tables |
| T05 | Cluster endpoint | PolarProxy routes reads/writes per configuration |
| T06 | Cross-session read | Clearly distinguishes Session vs Eventual vs Global |
| T07 | RO scaling | Before/after per-node metrics; no unverified performance claims |
| T08 | Slow SQL | Before/after `EXPLAIN` with indexes and regression checks |
| T09 | Failover | Reconnect, idempotency, and target RTO defined |
| T10 | Backup/PITR | Lab data restored to exact timestamp |
| T11 | DTS design | Covers incremental lag, source freeze, cutover, and rollback |
| T12 | TLS/TDE security | Clear cert/KMS lifecycle, accounts, and whitelists |
| T13 | AZ HA | Distinguishes node failover from full-AZ loss |
| T14 | Cost | Compute/storage/standby/backups/other itemized |
| T15 | Cleanup | No lingering charges beyond approved retained resources |

### 21.5. Report Template

```text
Cluster ID / Region / Edition / MySQL version:
Primary + RO nodes / AZ / HA mode:
RPO / RTO requirements:
Private endpoint / proxy routing / consistency:
App max replicas × max pool size = connections upper bound:
Benchmark read QPS / write TPS / p95 latency / slow query:
Read-only load distribution:
Backup retention and restore test results:
Failover/reconnect evidence:
Expected cost by category:
Remaining risks / go-no-go decision:
```

Never include passwords, AccessKeys, real invoices, or signed credentials in submissions. Only clean up the cluster after verifying data, retention, snapshots, and remaining resource charges.

## 22. Decision Tree and Production Checklist

### 22.1. Choosing Product by Workload

```mermaid
flowchart TD
    A["Relational workload"] --> B{"Managed MySQL, small & steady load?"}
    B -->|Yes| C["Compare RDS MySQL / PolarDB Standard"]
    B -->|No| D{"Heavy reads or compute/storage elasticity needed?"}
    D -->|Yes| E["PolarDB Enterprise Cluster Edition"]
    D -->|No| C
    E --> F{"Sharp traffic spikes?"}
    F -->|Yes| S["Test PolarDB Serverless / PCU"]
    F -->|No| N["Fixed-spec Primary + RO"]
    E --> H{"Required HA level?"}
    H -->|Node| X["RO failover + reconnect"]
    H -->|AZ| Y["Dual-/three-AZ HA mode"]
    H -->|Region| Z["GDN + backups + regional DR runbook"]
```

Options are not mutually exclusive: Enterprise Cluster Edition can combine multi-AZ HA and GDN where supported by product/Region/version. Make final selections using benchmarks, compatibility tests, RPO/RTO, permissions, and live quotes.

### 22.2. Checklist

- [ ] Tested MySQL/PolarDB compatibility, charsets, collations, SQL modes, and drivers.
- [ ] Selected exact Standard/Enterprise/Serverless/Multi-master; did not confuse PolarDB-X with Cluster Edition.
- [ ] Documented diagram of primary, ROs, shared storage, proxy, and failure domains.
- [ ] Endpoint is a PolarDB hostname over private VPC with tight whitelists and least-privilege DB accounts.
- [ ] Chose session/eventual/global consistency matching same-session and cross-session needs.
- [ ] Transactions never split across wrong connections; retries enforce business idempotency.
- [ ] App/proxy connection pools sized for ACK HPA `maxReplicas` and backend caps.
- [ ] Read scaling never substituted for SQL tuning/primary write-contention fixes.
- [ ] Failover/reconnect/backoff implemented, accounting for open connection resets.
- [ ] Distinguished node-level HA from AZ HA and regional GDN DR.
- [ ] Snapshot/log retention/PITR configured with **verified restore drills**, not shared storage alone.
- [ ] TLS/CA rotation, TDE/KMS key lifecycle, and DB/RAM permissions have clear owners.
- [ ] Monitoring covers primary/RO/proxy, slow SQL, storage, failover, backups, and cost.
- [ ] DTS migration plan includes compatibility tests, incremental lag checkpoints, cutover, and rollback.
- [ ] Storage billing matches PSL4/PSL5/ESSD with HA standby/backup/GDN included.
- [ ] Decision backed by workload and SLOs, avoiding blindly enabling the most expensive features.

## 23. Alibaba Cloud Reference Documentation

Cross-check these official sources at actual deployment time. Versions, editions, node limits, HA modes, and pricing vary by Region and change over time:

- [PolarDB — Product introduction](https://www.alibabacloud.com/help/en/polardb/product-introduction) — compute/storage separation and engines.
- [PolarDB for MySQL — Enterprise editions](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/enterprise-edition-product-series) — Cluster Edition, primary/RO, and PolarStore.
- [PolarDB for MySQL — Standard Edition](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/what-is-polardb-for-mysql-standard-edition) — Standard cluster architecture.
- [PolarDB for MySQL — Connection endpoints](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connection-connection-endpoints) — primary/cluster/custom/read-only endpoints.
- [PolarDB for MySQL — Read/write splitting](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/read-or-write-splitting-2) — PolarProxy SQL routing.
- [PolarDB for MySQL — Consistency levels](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/consistency-levels) — eventual/session/global (06/2026).
- [PolarDB for MySQL — Connection pools](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connection-pools) — session/transaction pooling (07/2026).
- [PolarDB for MySQL — Connect to database](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connect-to-polardb/) — VPC, whitelist, accounts (09/2026).
- [PolarDB for MySQL — Automatic/manual failover](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-failover-and-manual-failover) — disconnects on failover (09/2026).
- [PolarDB for MySQL — High availability modes](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/cluster-hot-standby) — single-/dual-/three-AZ (08/2026).
- [PolarDB for MySQL — Cross-zone automatic switchover](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-zone-switching) — AZ switching prerequisites.
- [PolarDB for MySQL — GDN](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/global-database-network/) — regional DR and local reads.
- [PolarDB for MySQL — Create Serverless cluster](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/create-a-serverless-cluster) — PCUs and RO elasticity (10/2026).
- [PolarDB for MySQL — Backup and recovery](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/backup-and-restoration) — snapshots, redo logs, and PITR (10/2026).
- [PolarDB for MySQL — Database/table PITR](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/database-and-table-restoration-restore-data-to-a-previous-point-in-time) — scoped restore prerequisites (10/2026).
- [PolarDB for MySQL — RDS migration](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/upgrade-steps-for-rds-mysql-to-polardb-mysql) — DTS and migration testing.
- [PolarDB for MySQL — Performance monitoring](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/view-performance-monitoring-data) — cluster/proxy/node metrics (06/2026).
- [PolarDB for MySQL — Slow SQL](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/slow-sql-query) — DAS diagnostics (09/2026).
- [PolarDB for MySQL — SSL encryption](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/configure-ssl-encryption) — TLS certificate lifecycle (08/2026).
- [PolarDB for MySQL — TDE](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/configure-tde-for-a-polardb-for-mysql-cluster) — KMS and encryption at rest (08/2026).
- [PolarDB for MySQL — Storage billing](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/storage-space) — PSL4/PSL5/ESSD and HA costs.

**Final note:** Cluster IDs, CIDRs, node counts, Orders data, endpoints, and PCUs in this lesson are educational assumptions. PolarDB is a managed database, yet it never removes responsibility for transaction design, security, backups, retry/idempotency, and recovery drills. **Shared storage and failover do not by themselves guarantee the application meets RPO/RTO or reads newly written data immediately from a separate database session.**
