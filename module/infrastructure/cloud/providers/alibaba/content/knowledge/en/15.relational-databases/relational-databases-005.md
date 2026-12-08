# Read Replicas, Read/Write Splitting, and Read Consistency

## 1. Why Can Adding a Replica Still Show Users Stale Data?

A Spring Boot ordering application running on ACK successfully writes an order status to **ApsaraDB RDS for MySQL**, then calls an API to fetch the order details. With only a primary, this operation normally returns the latest data. The operations team adds a **read-only instance** and enables **read/write splitting** to lower primary CPU. Result: a newly paid order occasionally still shows `PENDING`, even though the update API returned `200` and the transaction committed.

This bug is not necessarily data loss. The primary committed, yet **the replica may not have applied the new transaction yet**; a `SELECT` routed to the replica temporarily reads an older state. This is the classic trade-off when **scaling read capacity** via asynchronous replication.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud applications from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integration, practicing secure, scalable, observable, and cost-effective architectures. This lesson in the **Relational Databases** chapter focuses on **read replicas, read/write splitting, and read consistency**, prioritizing **ApsaraDB RDS for MySQL** examples while contrasting **PolarDB for MySQL** and noting key differences for **RDS for PostgreSQL**.

After this lesson, learners can:

- Distinguish **HA standby**, **read-only replica**, **primary/RW node**, **database proxy endpoint**, and backup copies.
- Design query paths (**primary for writes / replica for reads**) and recognize cases that must never go to a replica.
- Describe **replication lag**, GTID, LSN, snapshot/transaction isolation, and the limits of measuring lag in seconds.
- Distinguish **eventual consistency**, **read-your-writes/session consistency**, **global consistency**, **monotonic reads**, and in-transaction consistency.
- Choose strategies: **proxy consistency levels**, `/*FORCE_MASTER*/`, sticky-primary after write, or separating datasources by use case.
- Handle connection pools, transaction splitting, read weights, load balancing, replica failover, and timeouts.
- Measure stale reads in test environments, monitor proxy/replica lag and p99 latency, and apply incident-mitigation runbooks.

> **Version boundaries:** Features vary by RDS edition, MySQL minor version, database proxy engine version, region, and billing method. Examples use hypothetical endpoint/table names; before production, verify the exact product edition and console settings. Do not apply MySQL docs to PostgreSQL/SQL Server/PolarDB without checking their specific mechanisms.

## 2. Primary, Standby, and Read Replicas Differ

```mermaid
flowchart TB
    APP["Spring Boot API / worker / reporting"]
    PROXY["RDS Database Proxy<br/>Read/Write endpoint"]
    PRIMARY["Primary RDS MySQL<br/>writes + critical reads"]
    STANDBY["HA standby<br/>failover, not a read replica<br/>(HA Edition)"]
    RO1["Read-only instance #1"]
    RO2["Read-only instance #2"]
    SNAP["Backup / snapshot / PITR"]
    APP --> PROXY
    PROXY -->|"INSERT/UPDATE/DDL, critical SELECT"| PRIMARY
    PROXY -->|"Eligible SELECT"| RO1
    PROXY -->|"Eligible SELECT"| RO2
    PRIMARY -. "HA replication" .-> STANDBY
    PRIMARY -. "Binlog replication" .-> RO1
    PRIMARY -. "Binlog replication" .-> RO2
    PRIMARY -. "Backup policy" .-> SNAP
```

The diagram represents **RDS MySQL High-availability Edition**. In **RDS Cluster Edition**, secondary nodes can serve read requests via proxy per edition capabilities; do not assume every standby in every edition is readable. With **PolarDB**, RW and RO nodes share a distributed storage architecture and physical replication mechanism; do not describe them like traditional RDS MySQL binlog replicas.

| Component | Role | Accepts Writes? | Serves App Reads? | Used When |
|---|---|---|---|---|
Primary / RW | Main node committing changes | **Yes** | Yes | Transactions, freshest reads, DDL |
Standby in RDS HA Edition | Standby for automatic failover when primary fails | No normal business writes | **No** per HA Edition architecture | High availability |
Read-only instance (RO) | Data copy receiving updates from primary | **No** for app transactions | Yes | Scaling read workloads |
Cluster Edition readable secondary | Secondary node able to serve reads per edition/proxy | Writes stay on primary | Yes when mode supports | Scaling reads in cluster edition |
Database proxy | Intermediate endpoint classifying/routing requests | Does not store data itself | Routes to backends | Read/write splitting, pooling, consistency policies |
Backup / PITR | Scheduled/binlog recovery points | No direct SQL traffic | After restore | Accidental deletion recovery, corruption, DR |

**A read replica is neither an HA standby nor a backup.** Replicas typically replicate accidental deletes or bad updates too. If malware runs `DELETE FROM orders` on the primary, the replica eventually reflects that deletion as well; you need independent backups, PITR, retention, binlogs, and restore testing.

## 3. Data Synchronization: Commit Does Not Mean Applied on Every Replica

In RDS for MySQL, read-only instances receive changes from the primary via a **binary log (binlog)** replication stream. Logical sequence:

```mermaid
sequenceDiagram
    autonumber
    participant U as API / JDBC
    participant P as Primary MySQL
    participant LOG as Binlog / replication
    participant R as Read-only instance
    U->>P: UPDATE order_status = 'PAID'
    P->>P: Commit transaction
    P-->>U: COMMIT OK
    P->>LOG: Send transaction log
    LOG-->>R: Replica receives log
    R->>R: Apply transaction
    U->>R: SELECT order_status
    Note over U,R: If SELECT runs before apply finishes -> may see PENDING
```

The primary returning `COMMIT OK` confirms only that the transaction committed under the primary's semantics and durability policy; **it does not by default** guarantee every read-only instance has applied the transaction. Replication lag can occur due to:

- Huge transactions, multi-row updates, bulk deletes/imports.
- DDL creating indexes, altering schemas, or locks blocking apply.
- Primary generating binlogs faster than the replica can receive/apply them.
- Replica having lower vCPU, memory, IOPS, or throughput than the primary.
- Replica running heavy reporting queries, disk/cache pressure, or locks.
- Network, replication worker, maintenance, or node availability issues.

Alibaba Cloud guides monitoring replica lag and notes it is typically small, yet **never interpret any “normally under 1 second” figure as a per-read SLA**. A stale read within a few-millisecond window suffices to break payment logic.

### 3.1. Replication Lag Has Two Dimensions

1. **Transport lag:** logs have not reached the replica or been fully received/persisted.
2. **Apply lag:** logs arrived, yet the SQL applier/replication worker has not committed the changes onto the replica.

A replica can receive logs quickly yet apply them slowly. Checking network bandwidth alone is insufficient to conclude data is fresh.

### 3.2. GTID and Transaction Ordering

**Global Transaction Identifier (GTID)** assigns a unique ID to committed transactions in MySQL. From eligible versions onward, RDS MySQL proxy consistency levels can compare the **required GTID** against a read-only instance's `Executed_Gtid_Set`, picking only replicas that have applied up to that transaction or falling back to primary if waiting exceeds a threshold.

```text
Primary just committed transaction T=GTID-42.

Replica A:
  Executed_Gtid_Set contains T -> eligible to read T.

Replica B:
  Executed_Gtid_Set lacks T    -> SELECT may return stale data.

Database proxy under session/global consistency:
  checks minimum GTID -> waits briefly -> or falls back to primary.
```

GTID represents a **transaction application position**, not a clock saying “everything newer than X milliseconds”. A lag metric rounded to seconds can report 0 while a very recent transaction has not yet been applied. For critical systems, measure **actual visibility of specific records** alongside aggregate lag metrics.

### 3.3. PolarDB Uses LSN—Do Not Confuse with RDS Binlog

Per 2026 docs, PolarDB for MySQL uses asynchronous physical replication between RW/RO nodes; its database proxy tracks the **Log Sequence Number (LSN)** applied by each RO node, comparing it with the **Session LSN** or latest primary LSN per consistency level. The implementation differs from RDS MySQL GTID/binlog, though the business symptom (“commit then read stale from RO”) is similar.

## 4. When Do You Need a Read Replica vs Fixing a Different Problem?

| Scenario | Is a Read Replica Suitable? | Rationale and Alternatives to Check |
|---|---|---|
Product catalog with 95% `SELECT` | **Likely yes** | Offload read-heavy queries to RO to free primary |
Reporting dashboards running heavy queries | **Likely yes** | Isolate queries/reporting, bounding lag and RO load |
Primary overloaded by `INSERT`/`UPDATE` | **Not directly** | Optimize writes, batching, indexes, schema, sharding/scale-up |
Checkout requiring instant post-payment state | **Never read arbitrarily from RO** | Route to primary or use strong-enough consistency |
Single `SELECT` slow due to missing index | **Not a root fix** | Indexes, query plans, pagination, cache, SQL profiling |
Millions of short-lived DB connections | **Not necessarily** | Database proxy connection pooling, app pools/capacity |
AZ failure or primary crash | Read replicas **do not replace** HA architecture | Standby/failover, endpoints, RTO/RPO, and DR |
Accidental data deletion on primary | **No** | Backups, PITR, restore |
Long-running full-text search/heavy analytics | Possibly suboptimal | OSS/analytic DB/search index/ETL per use case |
RDS PostgreSQL or SQL Server | Feature availability varies by engine/edition | Read engine-specific docs; never copy MySQL hints |

**Adding replicas only boosts read capacity if eligible `SELECT`s actually route to them.** If clients stay pointed straight at the primary endpoint, adding 3 replicas reduces primary queries by zero.

## 5. Two Ways to Implement Read/Write Splitting

### 5.1. Using RDS Database Proxy — Minimal App Code Changes

The app needs only **one proxy endpoint** configured as `Read/Write`; the proxy accepts queries and routes to primary or RO based on statement type, transaction state, read weights, consistency mode, and product rules.

```mermaid
flowchart LR
    API["Spring Boot HikariCP"]
    END["RDS Proxy Read/Write Endpoint"]
    M["Primary RDS MySQL"]
    R1["RO #1"]
    R2["RO #2"]
    API --> END
    END -->|"Writes / transactions / forced reads"| M
    END -->|"Eligible SELECT"| R1
    END -->|"Eligible SELECT"| R2
```

Pros: centralized routing rules, easy replica additions, automatic health removal for unhealthy replicas, consistency controls, and connection pooling per edition/version. Cons: proxy behavior with transactions, prepared statements, stored procedures, session variables, or temporary tables **is not always “every `SELECT` goes to replica”**; check proxy version and features. Proxies also carry separate costs depending on type and capacity.

### 5.2. Application-Level Writer/Reader DataSource Splitting

The app configures a **writer datasource** pointing to the primary endpoint and a **reader datasource** pointing to the RO endpoint/read-only proxy endpoint. Service code decides which reads tolerate staleness and which require primary.

```text
Write path:
  Controller -> OrderCommandService -> Writer DataSource -> Primary

Read path (staleness acceptable):
  Controller -> CatalogQueryService -> Reader DataSource -> RO/Read-only proxy

Read path (must be latest):
  Controller -> OrderQueryService -> Writer DataSource -> Primary
```

Pros: explicit business control, separate pools/timeouts, per-use-case read-after-write policies. Cons: extra code/connection pools, failover/replica handling, consistency tracking, and testing. If almost every business flow needs strong read-after-write, app-level splitting carelessly applied can cause more bugs than benefits.

### 5.3. Never Stack Two Routing Layers Unintentionally

If an app combines `AbstractRoutingDataSource` (picking reader when `@Transactional(readOnly=true)`) **and** points at an **RDS Read/Write proxy**, routing becomes confusing: the app thinks it picked a reader while the proxy forwards `SELECT` back to primary due to global consistency or transaction pinning. Standardize on one primary routing layer, document clear exceptions, and measure real backend traffic.

## 6. Which Reads Go to Replicas, Which Must Stay on Primary?

| SQL / Operation | Preferred Route | Why |
|---|---|---|
`INSERT`, `UPDATE`, `DELETE`, DDL | Primary | Write transactions |
Catalog `SELECT` not needing millisecond freshness | Replica | Read-heavy, eventual consistency acceptable |
`SELECT` right after `UPDATE` order status needing instant accuracy | Primary or properly scoped proxy session/global | Read-your-writes |
`SELECT ... FOR UPDATE` | Primary | Row locking for writes/exclusivity |
`SELECT` inside a write transaction | Primary per rules or tested consistency | Avoid reading stale/mismatched transaction state |
Reads on temporary/session-state tables | Primary/pinned connection | Session objects are not shared across backends |
Stored procedures, multi-statements, complex prepared statements | Check proxy rules | May pin connections or skip splitting |
DB migrations/DDL | Primary, in change window | Avoid schema skew while replicas catch up |
Payment confirmation audit, permission grants, stock deduction | Primary/strong path | Stale reads cause incorrect decisions |
Historical stats reports, catalog pagination | Replica with lag guardrail | Bounded staleness is tolerable |

On the primary, a `SELECT` after commit sees new data **according to active transaction isolation and snapshot semantics**. If an already-started `REPEATABLE READ` transaction took an earlier snapshot, subsequent statements in that same transaction will not see commits from other transactions; **routing to primary does not bypass MVCC isolation**. Distinguish “reading primary” from “ignoring transaction rules”.

## 7. Consistency Models Applications Must Understand

| Concept | Desired Guarantee | Example |
|---|---|---|
**Eventual consistency** | Absent new writes and with healthy replication, replicas eventually catch up to primary | Catalog updates appear a few seconds later |
**Read-your-writes** | After a user commits a write, subsequent reads in that user's scope see that write | After paying, viewing the order shows `PAID` |
**Session consistency** | Proxy ensures reads within **one DB session** see writes from that session per implementation | `UPDATE` + `SELECT` on the same session/proxy |
**Monotonic reads** | A client should never see data revert to an older version after observing a newer one | Page refresh never flips `PAID` back to `PENDING` |
**Global consistency** | Queries across multiple DB sessions observe commits meeting the proxy's global rule | Request B reads after Request A wrote |
**Strong / linearizable-style read** | Reads reflect all prior completed writes within the system's guaranteed scope | Ledger balance, inventory allocation |
**Transaction isolation** | How reads/writes inside a transaction interact with concurrent transactions | `REPEATABLE READ`, `READ COMMITTED` |

**Do not equate DB “session consistency” with a web “user session”.** One user can call API A and API B, and HikariCP may hand the two HTTP requests **two different JDBC connections**. The proxy tracks GTID per **DB session**, not across separate pooled connections. If read-after-write must span HTTP requests, use **global consistency**, route critical reads to primary, or pass a consistency token/watermark via an explicitly designed mechanism.

## 8. Consistency Levels in RDS MySQL Database Proxy

Alibaba Cloud docs (**27/10/2026**) describe **three levels** for the RDS for MySQL database proxy: `Eventual`, `Session`, and `Global`. Availability depends on engine/proxy version: docs require **database proxy engine 2.25.1+**, RDS MySQL 5.7 minor **20210630+** or MySQL 8.0 minor **20210930+**, with the endpoint in **Read/Write (Read/Write Splitting)** mode.

| Mode | What Must the Replica Have Caught Up To? | When Replica Is Behind | Suitable For |
|---|---|---|---|
**Eventual** (default per 2026 docs) | No latest-GTID requirement before reads | May return stale data if lagging | Catalogs, reports, analytics tolerating lag |
**Session** | Latest committed GTID **of that same DB session** | Waits up to timeout; can fall back to primary | Write/read chains on the same connection/session |
**Global** | Latest cluster-wide committed GTID at check time | Waits; can fall back to primary, raising primary load | Reads needing consistency **across multiple DB sessions** |

### 8.1. Eventual: Fast, With a Stale-Data Window

```sql
-- Suppose primary just committed:
UPDATE orders SET status = 'PAID' WHERE id = 1001;

-- A SELECT hitting a replica right after commit may still see PENDING.
SELECT status FROM orders WHERE id = 1001;
```

This does not mean every `SELECT` lags; replicas often catch up in milliseconds. Yet **rarity of failure does not substitute for a consistency guarantee**, especially on flows sensitive to a single misread.

### 8.2. Session: Read-Your-Writes Within One DB Session

The proxy tracks the GTID of the last transaction committed in the current **DB connection/session** and picks a replica that has applied that GTID. If no replica qualifies within the **read consistency timeout** (default **10 ms** per docs), the proxy can fall back to the primary.

```mermaid
flowchart TD
    W["Session S writes, commits GTID T"]
    R["Session S sends SELECT"]
    CHECK{"Does any RO have T applied?"}
    RO["Select eligible RO"]
    WAIT["Wait up to consistency timeout"]
    P["Fall back to primary read"]
    W --> R --> CHECK
    CHECK -- "Yes" --> RO
    CHECK -- "No" --> WAIT
    WAIT -->|"RO catches up"| RO
    WAIT -->|"Timed out"| P
```

**Connection pool trap:** the write executes on JDBC connection X, while a subsequent HTTP `GET` borrows connection Y. The proxy sees two distinct DB sessions; **session consistency does not force Y to see X's write**. This surprises teams assuming “the user is in the same login session”.

### 8.3. Global: Cross-Session Guarantees Have a Cost

The proxy inspects the cluster's latest committed GTID before reads, choosing only replicas that applied up to that point, or falling back to primary past the timeout. This handles **Request A writes, Request B reads** across separate connections.

Trade-offs:

- Increases read wait times and p95/p99 latency.
- When ROs lag, **many `SELECT`s fall back to primary**, spiking primary CPU/I/O.
- Even with read/write splitting on, primary read share can exceed expectations.
- Does not replace transaction isolation, cache invalidation, queue ordering, or idempotency.

If primary is already busy, turning on Global for all `SELECT`s can overload it when only 5% of queries need latest data. Using **hints/primary paths for critical queries** is often more efficient.

### 8.4. Two Thresholds Not to Confuse

Per RDS MySQL docs:

- **Latency threshold**: lag limit beyond which the proxy removes an RO from normal read distribution; default **30 seconds** in documented cases, configurable for Eventual/Session.
- **Read consistency timeout**: max time the proxy waits for an RO to reach the required GTID under Session/Global, default **10 ms**.

An RO with 100 ms lag **has not crossed the 30-second latency threshold**, yet a read needing a brand-new GTID can **exceed the 10 ms timeout** and fall back to primary. These two settings govern **two separate problems**, and example defaults are not SLAs.

## 9. PolarDB for MySQL: Four Consistency Levels and LSN

PolarDB offers **eventual**, **session**, **global**, and **global consistency (high-performance mode)** on eligible clusters/endpoints. These are **not** interchangeable copy-paste settings for RDS MySQL.

| PolarDB Level | Guarantee / Mechanism | Trade-off |
|---|---|---|
Eventual | Reads RO immediately without waiting for latest LSN | Stale reads possible |
Session | Compares **Session LSN** with RO applied LSN | Read-your-writes within same DB session |
Global | Checks latest primary LSN before read, waits for RO; timeout action per policy | Cross-session; can raise primary load/latency |
Global high-performance | Dedicated feature using PolarTrans/CTS/RDMA per engine prerequisites | Strong consistency on RO where supported; verify version and config |

Per **10/2026** docs:

- At least **one RO node** must exist for consistency level settings to appear.
- **Session consistency** is often recommended as a balanced starting point.
- Under **Global consistency**, `ConsistTimeout` is in milliseconds (default **20 ms**) and `ConsistTimeoutAction` either falls back to primary or returns a timeout error per policy.
- High-performance global mode has **engine version/architecture** prerequisites; e.g., docs cite PolarDB for MySQL 5.7, 8.0.1, 8.0.2 when strict strong consistency is needed. Never assume any arbitrary PolarDB cluster includes it.

```mermaid
flowchart LR
    APP["Client + connection pool"]
    END["PolarDB cluster endpoint<br/>Read/Write"]
    RW["RW primary node"]
    ROA["RO node A: applied LSN"]
    ROB["RO node B: applied LSN"]
    APP --> END
    END -->|"Writes / primary reads"| RW
    END -->|"Consistency-qualified reads"| ROA
    END -->|"Consistency-qualified reads"| ROB
    RW -. "Physical replication" .-> ROA
    RW -. "Physical replication" .-> ROB
```

For **zero-lag read requirements** or strict consistency constraints, PolarDB docs recommend using the **primary endpoint** for both reads and writes if the active cluster mode cannot guarantee it. Never equate “replication usually takes milliseconds” with “stale reads will never happen”.

## 10. Read Weights, Query Routing, and Replica Isolation

RDS MySQL proxy supports **Read/Write** mode (writes to primary, eligible reads by weights) and **Read-only** mode (reads only, rejects writes). When dedicating ROs to reporting, a Read-only proxy endpoint isolates reporting traffic from application write paths.

### 10.1. Weights Are Not Fixed Per-Request Percentages

Suppose primary has read weight `0`, and two read-only instances have weights `100` and `200`:

```text
Total RO weight: 100 + 200 = 300.
Under pure weighted balancing:
  RO-A: 100/300 ≈ 33.3% of eligible reads
  RO-B: 200/300 ≈ 66.7% of eligible reads

Actual ratios diverge due to:
  - Transactions / forced primary reads
  - Replica health, replication lag, temporary removal
  - Active-request-aware routing and proxy engine version
  - SQL/connection state, session pinning, request duration
```

Alibaba Cloud docs (**16/09/2026**) specify custom read weights in **0–10,000** with **Automatic Distribution** or **Custom**. Under Custom, **new ROs can start with weight 0**, so set weights explicitly before expecting them to receive read traffic.

### 10.2. Active-Request-Aware Routing

Newer proxy versions (RDS MySQL 2.25.4+ per docs) support distributing queries based on **active requests / node weight** to avoid piling onto busy nodes. This is not strict connection-count round-robin. Never assume every 100 queries will hit RO-A exactly 33 times and RO-B 67 times.

### 10.3. Setting Weight to 0 During Maintenance

For a read-only instance needing an upgrade:

1. Verify remaining ROs and primary reserve capacity are sufficient.
2. Set the target RO's weight to **0** via console/API.
3. Monitor active sessions/requests, sync config, and allow graceful draining.
4. Remove/upgrade the instance per official workflow; avoid killing it mid-long-query.
5. Afterward, re-add with a small weight, watch query errors/lag, and ramp up gradually.

**Impact on active connections depends on proxy minor version and protocol**—do not assume weight `0` immediately drops existing sessions. RDS docs for version 2.8.41+ detail specific RO removal rules; check your exact version before production changes.

### 10.4. What Happens If an RO Dies?

| Proxy Endpoint | RO Failure | Behavior to Evaluate |
|---|---|---|
Read/Write | One RO fails | Proxy can route eligible reads to another RO or primary |
Read/Write | All ROs fail/exceed lag threshold | RDS MySQL can **fall back to primary** to keep reads alive |
Read-only | No healthy RO remains | Typically returns connection/query errors instead of routing to primary |
App connects directly to one RO | That RO fails | App must handle retries/alternate endpoints |

Falling back to primary preserves availability yet **creates a thundering herd risk**: thousands of reporting `SELECT`s flooding the primary while it handles writes. Enforce connection limits, read timeouts, rate limiting, reporting quotas, and circuit breakers—never configure read weights and skip failure tests.

## 11. SQL Hints to Force Fresh Reads

On RDS MySQL database proxy and PolarDB endpoints supporting SQL HINTs, the query:

```sql
/*FORCE_MASTER*/ SELECT id, status, updated_at
FROM orders
WHERE id = 1001;
```

forces execution on the **primary/RW node**, useful for critical post-write reads. **Hints are not standard universal MySQL syntax** and work only through supporting proxies/endpoints. Connected straight to MySQL without a supporting proxy, the comment is simply ignored.

### 11.1. Other Hints Carry Risks

| Hint | Effect on Supporting Products | Warning |
|---|---|---|
`/*FORCE_MASTER*/` | Forces one statement to primary | Increases primary load; reserve for critical queries |
`/*FORCE_SLAVE*/` | Forces read to a replica | Can **bypass consistency safeguards**, causing stale reads |
`/*force_node='...'*/` | Routes to a specific node ID | Node failure/change can fail the query |
`/*force_proxy_internal*/` | Affects multiple statements in session | Risks connection pinning and losing splitting |

**Never use `FORCE_SLAVE` for payment, inventory, or authorization checks** just to save primary CPU. Hints carry high routing precedence and can override consistency/transaction rules as noted in PolarDB/RDS docs.

### 11.2. MySQL CLI Must Preserve Comments

When testing hints via the `mysql` CLI, RDS MySQL docs note adding `-c` so comments are not stripped:

```bash
# Illustrates a TEST endpoint and a read-only SQL query.
# -c preserves comments/hints on compatible MySQL CLIs.
mysql -c \
  -h <RDS_PROXY_ENDPOINT> \
  -P 3306 \
  -u <READ_ONLY_TEST_USER> -p \
  -D app_test \
  -e "/*FORCE_MASTER*/ SELECT id, status FROM orders WHERE id=1001;"
```

Never place passwords directly on the command line or in shell history. **Never copy placeholder endpoints/users into production**; use private VPC endpoints, TLS, and credentials via a secrets manager with rotation.

### 11.3. ORMs and SQL Parsers May Strip Hints

Hibernate/JPA, MyBatis, SQL builders, or middleware proxies can rewrite or strip comments. Inspect the **final SQL actually reaching the database** via safe logs and query behavior rather than assuming comments in repository code arrive intact. When high reliability is needed and hints are hard to verify, routing critical reads through a **writer datasource / primary endpoint** is often cleaner.

## 12. Transactions, Locking, and Transaction Splitting

Not every `SELECT` sits outside a transaction. Within a write transaction, sending reads to a separate RO can violate data integrity: the RO cannot see uncommitted updates, lock/temporary states differ, and snapshot isolation diverges.

### 12.1. Basic Safety Rules

- An order/inventory write transaction should stay on a **primary connection** throughout.
- `SELECT ... FOR UPDATE` is a locking read and must run on a node supporting write locks; never send it to an RO.
- Once a transaction writes, subsequent reads **must share the same transactional context**.
- Never open a writer transaction on connection X while reading via reader connection Y and pretend they are “the same transaction”.
- An outer Spring `@Transactional` does not atomically commit across two different `DataSource`s unless true distributed transactions (XA) are configured; never confuse propagation with XA.

### 12.2. Transaction Splitting in RDS MySQL Proxy

RDS MySQL supports **transaction splitting** to route reads occurring *before* the first write in a transaction to RO nodes when eligible. Example per 2026 docs:

```text
Inside a transaction with autocommit disabled:

SELECT product ...     -> Can route to RO (before first write)
SELECT category ...    -> Can route to RO
UPDATE order ...       -> Primary; write transaction starts
SELECT order ...       -> Primary
COMMIT                 -> Primary
```

**This feature does not guarantee global consistency.** If business logic requires several `SELECT`s to see the very latest state *before* the write, transaction splitting can break assumptions. RDS MySQL docs note differences in explicit/implicit transaction support depending on whether instances were created **before or after 31/07/2024**, plus isolation/settings; verify on your real instance rather than assuming “all `BEGIN`s stay primary” or “all early `SELECT`s hit RO”.

### 12.3. PostgreSQL Proxy Differs from MySQL Proxy

Per 2026 RDS for PostgreSQL docs, proxy transaction splitting follows distinct rules: **explicit `BEGIN/START TRANSACTION` blocks are not split**, and the feature may be enabled automatically without an independent disable toggle. Thus, runbooks assuming MySQL-style toggling **cannot be reused** for PostgreSQL. PostgreSQL also has its own MVCC snapshots, replication views/functions, and SQL features.

### 12.4. `@Transactional(readOnly=true)` Does Not Enable RDS Read Routing

In Spring:

```java
@Transactional(readOnly = true)
public Product getProduct(long id) {
    return productRepository.findById(id).orElseThrow();
}
```

The annotation supplies **transaction metadata/hints to the framework/driver**, yet **does not create replicas, enable RDS proxy, or pick a reader endpoint on its own**. With a single `DataSource` pointing at primary, the `SELECT` stays on primary; pointed at a proxy endpoint, the proxy decides routing from SQL/transaction state. With dynamic `AbstractRoutingDataSource`, watch closely when Spring's transaction manager acquires the connection relative to when the routing key is resolved.

## 13. Spring Boot/JDBC Integration: Single Proxy DataSource vs Two DataSources

### 13.1. Option A — One DataSource Pointing to RDS Read/Write Proxy

With an RDS for MySQL database proxy configured for routing and consistency, Spring Boot can use a single JDBC URL:

```yaml
# application.yml — placeholders, DO NOT use directly.
spring:
  datasource:
    url: jdbc:mysql://<RDS_PROXY_ENDPOINT>:3306/app_db?sslMode=VERIFY_IDENTITY
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 3000
      max-lifetime: 1800000
```

**This is an illustrative template**; verify TLS CA/truststore, hostname/driver versions, and supported `sslMode`. Never place plaintext passwords in repositories; inject `DB_PASSWORD` from KMS Secrets Manager or an approved secret mechanism supporting rotation/refresh. Connections must use the **proxy endpoint DNS**, never pinning a current IP.

Pros: the app delegates replica balancing; consistency is governed by the **RDS proxy consistency level** with critical reads using writer paths/hints. Cons: one misconfigured setting (e.g., `Eventual` instead of `Session`/`Global`) impacts many endpoints; test consistency across MyBatis/JPA and JDBC drivers.

### 13.2. Option B — Explicit Writer and Reader DataSources

If strict business separation is needed and critical reads must hit primary without relying on SQL hints, configure **two separate pools**:

```yaml
# application.yml — reference config for custom beans.
app:
  database:
    writer:
      jdbc-url: jdbc:mysql://<PRIMARY_ENDPOINT>:3306/app_db
      username: ${WRITER_DB_USER}
      password: ${WRITER_DB_PASSWORD}
      maximum-pool-size: 12
    reader:
      jdbc-url: jdbc:mysql://<READ_ONLY_PROXY_ENDPOINT>:3306/app_db
      username: ${READER_DB_USER}
      password: ${READER_DB_PASSWORD}
      maximum-pool-size: 16
```

Spring Boot **does not auto-create two DataSources** from custom `app.database.*` keys above. You must define `@ConfigurationProperties`/`HikariDataSource` beans and two separate `JdbcTemplate`s or repository configurations, plus TLS/truststore settings. Remember to sum pool sizes across replicas:

```text
12 writer connections/pod × 10 API pods = 120 writer connections
16 reader connections/pod × 10 API pods = 160 reader connections

Total excludes workers/jobs or other proxy backend connections.
```

Connection pools bound **each process**, not the cluster. If HPA scales from 3 to 30 Pods, theoretical connections jump 10x. RDS proxy connection pooling can cushion some load, yet does not eliminate connection budgets or transaction concurrency limits.

### 13.3. Java Example Selecting Read Path by Use Case

```java
// ARCHITECTURAL PSEUDOCODE — illustrates JDBC wiring once two JdbcTemplates exist.
// Not a standalone buildable Spring Boot file.
@Service
public class OrderQueryService {
    private final JdbcTemplate writerJdbc;
    private final JdbcTemplate readerJdbc;

    public OrderQueryService(
            @Qualifier("writerJdbcTemplate") JdbcTemplate writerJdbc,
            @Qualifier("readerJdbcTemplate") JdbcTemplate readerJdbc) {
        this.writerJdbc = writerJdbc;
        this.readerJdbc = readerJdbc;
    }

    // Client must see newly committed transaction: read from primary.
    public OrderSummary findForCheckoutConfirmation(long orderId) {
        return queryOrder(writerJdbc, orderId);
    }

    // Historical reporting list tolerates stale data: offload to replica.
    public OrderSummary findForHistoricalReport(long orderId) {
        return queryOrder(readerJdbc, orderId);
    }

    private OrderSummary queryOrder(JdbcTemplate jdbc, long orderId) {
        return jdbc.queryForObject(
            "SELECT id, status, updated_at FROM orders WHERE id = ?",
            (rs, rowNum) -> new OrderSummary(
                rs.getLong("id"),
                rs.getString("status"),
                rs.getTimestamp("updated_at").toInstant()),
            orderId);
    }
}
```

Production code must define `OrderSummary`, handle zero/multiple rows, configure datasource/transaction manager beans, pool lifecycles, and retry policies. This pseudocode intentionally **avoids** `@Transactional(readOnly=true)` magic and makes the `JdbcTemplate` choice **explicit at the method level**.

### 13.4. Writer Transactions Must Stay on One DataSource

Order-creation inventory-deduction example:

```java
// PSEUDOCODE; transactionManager must be bound to the writer DataSource.
@Transactional(transactionManager = "writerTxManager")
public long placeOrder(Checkout checkout) {
    inventoryWriter.reserve(checkout.productId(), checkout.quantity());
    return orderWriter.insertOrder(checkout);
}
```

**Never call reader JDBC** inside this transaction to verify remaining stock after reservation, because the reader uses **a separate connection** outside the writer transaction. All invariant checks and locking reads must stay on the primary inside that transaction. `@Transactional(readOnly=true)` also does not automatically enforce read-only DB users; use read-only DB accounts and resource policies as defense-in-depth.

### 13.5. Timing Traps in Dynamic Routing and Transaction Interceptors

An `AbstractRoutingDataSource.determineCurrentLookupKey()` checking `TransactionSynchronizationManager.isCurrentTransactionReadOnly()` **does not always route accurately**, because the transaction manager may acquire the JDBC connection **before** the read-only flag is bound depending on internal execution order. Self-invocation also bypasses Spring AOP proxies, silently skipping annotations.

Safer approaches:

- Separate services/repositories by explicit writer/reader beans.
- Or order a custom routing annotation/aspect **strictly before the transaction interceptor** and verify order with tests.
- Or rely on the DB proxy middleware and its consistency modes instead of custom dynamic routing.

Always write **integration tests against a real test RDS** verifying which backend executed a `SELECT`, never just unit tests asserting annotations exist.

## 14. Read-After-Write in HTTP Flows and Application Strategies

### 14.1. Three Distinct Scenarios

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API Pod A
    participant B as API Pod B
    participant P as Primary
    participant R as Replica
    C->>A: POST /orders/1001/pay
    A->>P: UPDATE status=PAID, COMMIT
    P-->>A: Success
    A-->>C: 200 PAID
    C->>B: GET /orders/1001
    B->>R: SELECT status
    R-->>B: PENDING (if lagging)
    B-->>C: 200 PENDING
```

Distinguish:

1. **Same JDBC transaction/connection:** can use session semantics or writer transaction; post-write queries inside the same transaction should use primary.
2. **Two separate JDBC sessions on the same Pod:** proxy session consistency **does not** preserve read-your-writes across pooled connections.
3. **Two HTTP requests across two Pods:** besides separate DB sessions, local or distributed caches need invalidation; consistency must be designed at the **business-flow level**.

### 14.2. Strategy A — Strong Reads on Primary

For `GET /orders/{id}` right after payment, route to primary via writer DataSource or `/*FORCE_MASTER*/` through a supported RDS proxy. Keeping critical reads on primary still lets you offload catalog/reporting to ROs for read scaling.

Pros: easy to reason about, minimizes stale reads within primary isolation rules. Cons: adds primary load, requires classifying endpoints; does not guarantee external caches are fresh.

### 14.3. Strategy B — Proxy Session/Global Consistency

RDS MySQL `Session` helps within one DB session, while `Global` spans sessions per proxy guarantees. PolarDB provides its own levels. Measure **p99 read latency, primary fallback ratio, and write pressure** before enabling strong modes globally.

Pros: minimal app changes. Cons: consistency waits/primary fallbacks add cost; certain SQL/transaction states still need special handling.

### 14.4. Strategy C — Time-Bounded Sticky-Primary After Write

The application can store a short-lived **freshness hint** in the user's context or a signed token/cookie:

```text
POST /orders
  -> COMMIT on primary
  -> API returns response with "recent write" marker

Subsequent GET /orders (within short TTL)
  -> verify signed hint scoped to that user/resource
  -> route sensitive read to primary

After TTL / once replica catches up
  -> route non-critical reads to reader
```

**A TTL does not prove the replica caught up.** With a 2-second TTL and 10-second replication lag, a `GET` after 3 seconds is still stale. For strict business correctness, never rely solely on “wait 2 seconds then read RO”. Sticky-primary is a **UX optimization** for bounded-staleness flows; strict correctness needs primary reads or GTID/version watermarks.

### 14.5. Strategy D — Checked Version/GTID Watermark

The app can maintain a monotonically increasing `version` column on the entity or issue a consistency token. On read, require `version >= minimumExpectedVersion`; if RO returns an older version, fall back to primary or wait within a bounded deadline.

```text
Client holds minVersion = 42 for order 1001.
Replica returns order version 41:
  -> Do not return stale data as final success.
  -> Bounded retry/fallback to primary, or return 202 PENDING per business flow.

Replica returns version >= 42:
  -> Satisfies read-your-writes for this object/version.
```

Design monotonic version generation cleanly—avoid using coarse `updated_at` timestamps subject to clock skew as absolute proof. One **order's** version does not prove unrelated tables in a transaction have synced unless schema/transaction semantics align. Using raw GTID tokens requires explicit backend/proxy/driver support; never assume every Alibaba SDK automatically exposes GTID on every HTTP write.

### 14.6. Monotonic Reads and Caching

Even with proxy Global consistency, a Redis cache with a 30-second TTL can serve order `PENDING` after the DB is `PAID`. If a client saw `PAID` and a later request serves `PENDING` from cache, that is an **application-level monotonic read violation**, not just replica lag.

Mitigations:

- Invalidate/update caches *after* transaction commit (never before commit in case of rollback).
- Use outbox/event-driven invalidation to shrink stale-cache windows.
- Tag cached values with entity version and check minimum expected version.
- Never let a read replica repopulate cache with stale rows overwriting newer data.
- Classify data: catalogs tolerate eventual consistency, payments/balances need strict paths.

## 15. Measuring Replica Lag and Data Freshness

### 15.1. Metrics in Alibaba RDS

For RDS MySQL, check replication status and latency in the **RDS console / read-only instance details** or CloudMonitor if available for your account/edition. Useful metrics:

| Metric | Source | Usefulness |
|---|---|---|
Replica synchronization latency | RDS/CloudMonitor | Spot when RO falls behind primary |
Replica CPU, memory, IOPS, disk throughput | RDS/CloudMonitor | Identify why apply is slow |
Binlog generation/replication status | RDS and MySQL status if permitted | Check transport/apply backlog |
Primary CPU/QPS/TPS | RDS/CloudMonitor | Spot fallback reads overloading primary |
Proxy read/write QPS, active connections | RDS database proxy metrics | Verify read traffic actually offloaded |
Read weight/RO health | RDS proxy endpoint | Spot ROs dropped from routing |
Query p95/p99/slow SQL | DAS/ARMS/app metrics | Distinguish lag from slow SQL |
Business stale-read mismatch | App-level tests/counters | Verify per-entity read-your-writes |
DB connection errors/reconnect time | JDBC Hikari/driver metrics | Monitor failover/proxy cutover |

Depending on MySQL version and privileges, SQL diagnostics like `SHOW REPLICA STATUS` or `SHOW SLAVE STATUS` may be restricted on managed RDS. Never grant `SUPER`/DB admin just to fetch metrics if the console exposes equivalent data.

### 15.2. MySQL Replication Status

```sql
-- Run only on a read-only test instance if authorized.
SHOW REPLICA STATUS;

-- On older versions/compatibility modes:
SHOW SLAVE STATUS;
```

Fields such as `Seconds_Behind_Source`/`Seconds_Behind_Master`, `Replica_IO_Running`/`Slave_IO_Running`, `Replica_SQL_Running`/`Slave_SQL_Running`, and apply state show replication health. **Some fields may be `NULL` or absent** depending on engine, permissions, managed service, or replication mode. Never treat a single metric as proof that every individual transaction is fresh.

### 15.3. Measuring Record Visibility via Test Probe

In a test database, create an event-marker table:

```sql
CREATE TABLE IF NOT EXISTS replica_probe (
    probe_id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;
```

Procedure:

1. Through the **primary endpoint**, write a marker with a dedicated test `probe_id` (avoid colliding with others).
2. Commit and record the timestamp using a single client's monotonic clock.
3. Poll `SELECT version` via the **read-only endpoint** with a short deadline and small backoff; count stale reads until the new version appears.
4. Record elapsed time **post-commit → replica visibility**; collect p50/p95/p99 across multiple runs, idle and under load.
5. Repeat through RDS proxy under Eventual/Session/Global, separating **same JDBC session** vs **different JDBC sessions**.
6. Correlate with CloudMonitor metrics and primary CPU/QPS to measure the latency/cost of stronger consistency.

Illustrative test SQL, for a dedicated test DB only:

```sql
-- Run on PRIMARY TEST endpoint and COMMIT.
INSERT INTO replica_probe(probe_id, version)
VALUES (90001, 1)
ON DUPLICATE KEY UPDATE
    version = VALUES(version),
    updated_at = CURRENT_TIMESTAMP(6);

-- On READ-ONLY TEST endpoint:
SELECT version, updated_at
FROM replica_probe
WHERE probe_id = 90001;
```

**Do not** run write stress tests on production or let concurrent test workers share one `probe_id` without isolation. To measure **true visibility lag**, use distinct probe IDs with timestamps measured by one monotonic process rather than comparing un-synchronized server clocks across two machines.

### 15.4. Never Use Fixed `sleep` as a Consistency Guarantee

```text
Bad:
  write(); Thread.sleep(1000); reader.select();

Why:
  replica lag can exceed 1s during DDL/I/O pressure,
  or after a failover,
  so "wait one second" does not guarantee correctness.

Better:
  writer.readCritical();
  or proxy global consistency,
  or bounded version polling with deadline/fallback.
```

## 16. Failover, Replica Lag, and Availability in Read Routing

Read replicas can fail independently, lag past thresholds, or go offline during maintenance. A `Read/Write` database proxy can route reads back to primary to preserve availability, yet you must account for **capacity and data freshness** during fallback.

### 16.1. Scenarios and Required App Actions

| Event | Possible Outcome | What the App Must Do |
|---|---|---|
One RO dies | Proxy routes to another RO or primary | Bounded retry, monitor RO health |
All ROs lag/exceed threshold | Read/Write proxy falls back to primary | Shed heavy queries, alert on primary CPU |
Read-only proxy loses all ROs | Zero read backends left | Have an approved alternate reporting endpoint or degrade |
Primary HA failover | Brief disconnect, primary role moves | JDBC reconnect, safe retries, never pin IPs |
In-flight transaction during failover | Fails or commit outcome unknown to client | Verify idempotency/transaction outcome |
RO lag spikes during large DDL | Freshness drops, proxy fallback, stale reports | Schedule DDL, monitor lag/I/O |
Connection pool retains old backend | Query errors, stale DNS/connections | Pool validation, reconnect backoff |
New replica added | Initial sync takes time before ready | Raise weight only after replica is healthy |

### 16.2. Commit Outcome Uncertainty

If a client sends `COMMIT` and the connection drops, you cannot assume the transaction **rolled back**. Blindly retrying a non-idempotent `POST /orders` can create two orders or deduct stock twice.

Design:

- Enforce unique **idempotency keys** per business request with unique DB constraints.
- On post-write timeout, verify state via a **primary strong read** before retrying side effects.
- Configure distinct timeouts/retries for idempotent `SELECT`s vs side-effecting DML.
- For message consumers, use outbox, deduplication, and transaction state checks.

Replicas scale read throughput—they **do not** provide exactly-once business semantics across network/failover faults.

### 16.3. Post-Failover Recovery Must Never Depend on IPs

RDS proxy endpoints and primary endpoints are cloud-managed **DNS names**. Never pin an IP from `nslookup` into app config; underlying addresses change during maintenance/failover. Use drivers supporting reconnection and TLS hostname validation. When pooled connections fail, let HikariCP evict/replace them safely without tight retry loops lacking backoff.

## 17. Data Security and Access Control in Read/Write Split Architectures

### 17.1. Database Account Roles

Separate accounts by workload:

| DB Principal | Recommended Privileges | Should NOT Have |
|---|---|---|
Application writer | Schema-scoped `SELECT`/`INSERT`/`UPDATE`/`DELETE` | `SUPER`, `CREATE USER`, unnecessary `DROP DATABASE` |
Application reader | `SELECT` on required tables/views | `INSERT`, `UPDATE`, `DELETE`, DDL |
Schema migration | `ALTER`/`CREATE`/`DROP` per deploy workflow | Regular runtime request traffic |
Reporting reader | `SELECT` on reporting views/tables | Access to all PII tables if unneeded |
Backup/maintenance | Scoped backup and monitoring rights | Reused credentials in APIs |

A proxy endpoint in Read-only mode may reject writes, yet a **read-only DB user is still required** for defense-in-depth so SQL injection in a reporting query cannot mutate data. Never confuse cloud RAM policies for RDS APIs with MySQL `GRANT` privileges.

### 17.2. Private Connectivity and TLS

- Apps on ECS/ACK should use the **RDS private endpoint** in a VPC or supported private link; restrict RDS source IP/SG/whitelists.
- Enable and **verify TLS certificates** per MySQL connector/version; never set `useSSL=false` to silence handshake errors without fixing root cause.
- Store DB passwords/connection strings in KMS Secrets Manager or equivalent, never committed in real `application.yml`.
- Separate read/write DB credentials and rotate/reload pools per runbook.
- Connecting via a proxy does not replace Spring Boot authorization: User A must never view User B's orders.

### 17.3. Replicas Hold Sensitive Data Identical to Primary

Read-only replicas hold full copies of data, including customer PII. This increases the **number of data locations** and readable principals/endpoints. Scaling reads must include access controls, auditing, encryption at rest/TDE per service, backup/retention alignment, and data residency checks.

### 17.4. Never Run Uncontrolled DDL Through the Proxy

Schema migrations must run against the writer/primary under deployment orchestration keeping backward compatibility across old/new code. While ROs have not yet applied DDL, `SELECT`s referencing new columns will fail even though primary updated. For complex changes, use **expand → backfill → switch → contract**, monitoring replication lag and rollback rather than breaking compatibility right before a rolling deploy.

## 18. SLOs and Control Policies When Replica Lag Rises

### 18.1. Define Targets Per Query Class

A single SLO like “all `SELECT`s under 100 ms” cannot tell you whether reads are *correct*. Track at least two dimensions:

| Workload | Freshness SLO | Latency SLO | Policy |
|---|---|---|---|
Catalog pages | Few seconds acceptable per business | Low p95/p99 | Eventual RO + CDN/cache |
Newly paid order | Must never show pre-commit state on new request | Checkout API p99 | Primary read or properly scoped global/session |
Wallet/ledger balance | Strict financial correctness | Never trade correctness for latency | Strong primary/transactional path |
Operations dashboard | E.g., 5–15 seconds acceptable | Reports run in seconds | RO with lag threshold and “as of” label |
Historical BI/reports | Per ETL schedule | Minutes | Dedicated reporting replica or analytic store |
Permission revocation check | Must not use stale permissions after revoke | Auth SLO p99 | Primary/strong read; check caches |

Thresholds in this table are **illustrative examples requiring business-owner sign-off**, not Alibaba Cloud guarantees. Freshness SLOs must state **which entity/event** must be visible, not just average replication lag.

### 18.2. Graceful Degradation During Read-Only Lag

A system can:

1. Accept seconds of catalog staleness and show an `asOf` timestamp on dashboards.
2. Temporarily shift **critical reads only** to primary.
3. For heavy reports, return `202 Accepted` and queue jobs when RO lag is high—never dump all BI queries onto primary.
4. Apply rate limiting and circuit breakers to shed load on primary.
5. Enter degraded UI mode warning users of delayed updates instead of presenting stale figures as real-time.

### 18.3. Route-Level Circuit Breakers

If the reader datasource fails, the app can fall back to primary **only for permitted queries**. Bound fallback explicitly:

```text
Critical order read:
  reader error / stale version -> primary (bounded retry)

Heavy reporting:
  reader error -> 503/202/report delayed
  Never auto-fallback 100 heavy queries onto primary.

Lightweight catalog:
  reader error -> controlled stale cache,
  or primary only if CPU budget and SLO allow.
```

This is a **use-case routing policy**, not “catch Exception and hit writer DB for every `SELECT`”. If reporters overload the primary, checkout transactions slow down or fail.

## 19. Capacity Planning and Total Cost of Read Scaling

Adding ROs incurs compute/storage, networking per setup, and potentially database proxy costs. An **RDS read-only instance** typically has dedicated CPU, RAM, and storage; do not size cost merely by comparing primary price against replica count.

| Cost / Resource | Why It Arises | Optimization |
|---|---|---|
RDS read-only instance | Compute/RAM and storage per replica | Size by query/replication load |
RDS database proxy | Proxy instances/vCPU or billing tier | Size for connections/QPS without undersizing |
Primary fallback load | Strong consistency or RO lag | Per-query critical hints, scale RO/apply speed |
Connection pools | Many Spring Boot Pods × pool size | Bound pools and DB `max_connections` |
Cross-zone/network | App↔DB/proxy/replica across zones per billing | AZ routing/nearest access where supported |
Monitoring/DAS/SLS | Slow queries, logs, traces, metrics | Tune retention and sampling |
Backups/PITR | Primary backups/binary logs and storage rules | Align RPO/RTO and retention |
Replication/DDL operations | I/O/CPU during replica catch-up | Shrink large transactions, tune schemas |
Operational overhead | Weight changes, failover drills, testing | IaC/runbooks, alerts, permission reviews |

### 19.1. Simple Throughput Exercise

Assume **all figures are educational**, not RDS benchmarks:

```text
Current primary:
  1,500 write TPS
  4,500 read QPS
  Primary CPU ~85% at peak

Target: offload 70% of eligible reads:
  4,500 × 70% = 3,150 read QPS to replicas
  4,500 × 30% = 1,350 read QPS remain on primary

With two equal replicas:
  ~1,575 eligible read QPS / replica (rough estimate)
```

Adjust estimates for **pinned transaction reads**, forced-primary queries, global fallbacks, unequal query costs, weights, cache hits, and SQL execution times. 1,000 reporting queries scanning 10 million rows outweigh 10,000 primary-key `SELECT`s. **QPS alone is insufficient to size CPU/I/O.**

### 19.2. When Consistency Modes Undermine Read Scaling

If Global is enabled while replicas lag frequently and 60% of `SELECT`s fall back to primary, primary CPU can remain nearly as high as before splitting. Before buying more ROs:

- Measure latency/GTID-wait distributions and primary fallback ratios.
- Check whether RO apply bottlenecks stem from IOPS/CPU/DDL.
- Audit what share of reads truly needs global consistency.
- Use session consistency/primary hints for the small critical subset and eventual for the rest.
- Optimize SQL, caching, or async reporting before just adding hardware.

### 19.3. RDS and PolarDB Have Different Pricing/Architectures

Do not build a spreadsheet assuming “1 RO always costs 100% of primary”. PolarDB shared-storage and RDS read-only instances have distinct billing/scaling models. Use the **pricing calculator for the exact product/edition/region**, verifying proxy fees, RO capacity, backups, node storage, and discounts on deployment day.

## 20. Runbook for Safely Enabling RDS MySQL Read/Write Splitting

### 20.1. Pre-Change Checklist

1. **Check edition:** supported RDS High-availability or Cluster Edition; Basic Edition does not support database proxy per 2026 docs.
2. **Check versions:** RDS MySQL minor engine, database proxy engine, and consistency/transaction splitting prerequisites per release notes.
3. **Measure baseline:** primary/RO CPU, IOPS, memory, QPS/TPS, slow queries, active connections, app p95/p99, error rate.
4. **Catalog critical reads:** orders, payments, inventory, identity/authorization, session queries; set explicit primary/consistency rules.
5. **Provision RO:** create at least one RO (High-availability Edition), verifying region/zone, storage class, vSwitch/IP, replica lag, and proper sizing. Docs for HA Edition RDS MySQL RO note a limit of **up to 10 read-only instances** per primary under those conditions; do not apply to all other cluster engines.
6. **Verify access controls:** DB accounts, RDS IP whitelist/SG, TLS, KMS secrets, and connectivity from ACK/ECS.
7. **Prepare rollback:** keep old DNS/connection strings, pool retries, acceptable RTO, and maintenance window; disabling splitting can cause brief disconnects.

### 20.2. Creating and Enabling the Proxy

In **RDS Console**:

1. Open **Instances**, selecting the exact region and RDS for MySQL instance.
2. Under **Read-only Instances**, create RO(s) if required by edition; wait for initial sync and healthy status.
3. Open **Database Proxy**, enabling proxy per instance spec and edition.
4. Select/create a proxy endpoint with **Read/Write (Read/Write Splitting)**.
5. Configure **read weights** (system-assigned or custom); if custom, ensure new ROs do not stay at weight `0` accidentally.
6. Configure **consistency level**: Eventual/Session/Global per data freshness and latency/RTO needs.
7. Set **latency threshold**, consistency timeout, and transaction splitting per version as needed.
8. Verify DNS endpoint, SSL, and login grants; test queries with a least-privilege account.

**Important:** menu names vary by product/console; do not assume every RDS MySQL instance shows a consistency selector. If missing, check edition, MySQL minor version, and proxy engine. Never cut production over solely because a proxy endpoint exists; test behavior under load first.

### 20.3. Application Canary

```mermaid
flowchart TD
    BASE["Measure primary-only baseline"]
    RO["Create RO & check replication"]
    PR["Enable proxy & consistency"]
    TEST["Integration tests: write/critical read/report"]
    CAN["Canary 1-5% API traffic via proxy"]
    OK{"Lag, 5xx, p99 & freshness meet SLO?"}
    EXP["Expand traffic in phases"]
    RB["Revert canary to old endpoint + investigate"]
    BASE --> RO --> PR --> TEST --> CAN --> OK
    OK -- "Pass" --> EXP
    OK -- "Fail" --> RB --> TEST
```

Maintain a direct primary endpoint path **inside protected test/ops tooling** to compare outputs and restore routing if needed. Never expose the primary endpoint publicly or grant DB admin credentials to canary users.

### 20.4. Adjusting Read Weights Under Live Traffic

For every weight change, record:

- Before/after weights and proxy version.
- Per-node RO lag and capacity.
- Proxy read distribution and primary fallback rate.
- DB connections and active transactions.
- App p95/p99 latency, 5xx rate, and staleness checks.

If one RO saturates, lower its weight gradually; never dump all traffic onto primary without CPU headroom. For ROI/cost validation, observe across several full daily load cycles rather than concluding from a 5-minute canary.

### 20.5. Rollback Does Not Mean Disabling Proxy Immediately

During an incident, **switching the app back to the primary endpoint or routing critical reads to primary** is often faster and safer than immediately disabling the proxy. Some shared-proxy modes can cause disconnects when disabled. Follow a tested rollback plan in a change window when possible and verify transaction states/idempotency.

## 21. Troubleshooting When Read Metrics Look Wrong

| Symptom | Possible Cause | Investigation / Fix |
|---|---|---|
After `POST /orders`, `GET` returns stale status | RO lag, Eventual mode, two DB sessions | Primary/Global path or watermark; measure lag |
Session consistency still stale across two HTTP requests | Hikari picked different connections | Global mode or primary for critical reads |
RO created yet primary CPU unchanged | App still points to primary endpoint, pinned SQL/transaction reads | Check JDBC URL, proxy routing, and read weights |
RO CPU very low | Weight `0`, no eligible `SELECT`s, app uses primary only | Check proxy config, transaction mode |
Primary CPU rises after enabling Global | GTID waits / fallbacks when RO lags | Measure consistency timeout, RO lag, primary read QPS |
Query p99 slows behind proxy | Consistency waits, proxy capacity, extra hop | Proxy metrics, timeouts, optimize routing |
Read-only endpoint rejects writes | Expected behavior of read-only proxy | Use writer path; do not relax RO write locks |
`SELECT FOR UPDATE` fails/doesn't lock | Query misrouted to RO | Force primary and keep inside transaction boundary |
Report `SELECT` times out | Overloaded RO or slow query/missing index | `EXPLAIN`, query tuning, RO capacity |
Added RO yet one node gets almost all traffic | Weights, active-request algorithm, connections, pinned sessions | Inspect proxy engine/mode and distribution |
RO lag spikes after DDL | Large transaction/index build, apply backlog | Schedule schema changes, measure apply rate |
RO lag metric low yet read-after-write still stale | Metric granularity vs back-to-back transaction timing | Use version marker/GTID-level checks |
`/*FORCE_MASTER*/` has no effect | Bypassed proxy or comment stripped by driver/CLI | Check proxy endpoint, `mysql -c`, actual sent SQL |
Reader DataSource used in wrong transaction | Routing interceptor/AOP order, mixed DataSources | Explicit bean split; integration tests |
Connections fail after failover | Pool keeps stale connections, DNS/IP pinning | Reconnect/backoff/TLS endpoint |
New deploy hits unknown-column errors on RO | DDL not yet applied on RO, routed too early | Check schema sync, expand/contract migrations |
Read-only proxy loses all ROs, report API errors | No read backend left; missing degraded path | Return `202`/delayed report, circuit breaker |
SSL certificate error | Wrong hostname/CA/driver SSL config | Fix TLS trust; never blindly disable verification |

### 21.1. Order for Isolating Stale-Read Bugs

```mermaid
flowchart TD
    A["API returns stale data"]
    B{"Does primary direct endpoint have fresh data?"}
    C["Check transaction commit, cache, write failure"]
    D{"Did read go to RO/proxy or primary?"}
    E["Check JDBC URL, hints, proxy weights"]
    F{"Has RO applied the transaction?"}
    G["Check lag, GTID, replication status"]
    H{"Are session/global consistency scopes right?"}
    I["Check connection pool, sessions, fallback"]
    J["Check cache/CDN, MVCC isolation, client stale state"]
    A --> B
    B -- "No" --> C
    B -- "Yes" --> D
    D -- "Unclear" --> E
    D -- "RO" --> F
    D -- "Primary" --> J
    F -- "No" --> G
    F -- "Yes" --> H
    G --> H
    H --> I
    I --> J
```

Never fix stale reads by **adding `sleep` in the API**. If a stale cache is the culprit, even primary reads remain masked by the cache. If the write never committed or rolled back, reading primary will not reveal non-existent changes either.

### 21.2. Suggested Production Alerts

- **Replica lag** > reporting freshness SLO for a sustained interval; distinguish p95/p99 and metric resolution.
- **Sudden jump in primary read QPS** after switching consistency modes, alongside rising proxy fallback ratios.
- **RO unavailable / replication stopped**, or proxy read weights altered outside change windows.
- **Critical stale-read mismatch** (read version < expected) > 0, per business classification.
- **App p99 + DB p99** rising together as replica query load/I/O nears saturation.
- **Connection errors** spiking during failovers and retry storms.
- **Proxy/RO costs** rising while read-offload percentage stays low.

Base alerts on metrics actually exposed by your account/engine/version; if fallback ratio isn't exposed directly, estimate by correlating app queries with primary metrics over the same window and note the uncertainty.

## 22. Lab Exercise: Scaling Reads Without Corrupting Order Status

### 22.1. Context and Objectives

An e-commerce team runs a **Spring Boot `order-api`** on ACK/ECS backed by **ApsaraDB RDS for MySQL** in a **test** account. Catalog traffic is 85% reads, while checkout and order confirmation require **read-after-write**. The team plans to add RO instances, enable database proxy, and evaluate impact.

Lab requirements:

- Separate **read-heavy eventual workloads** from **critical reads needing committed data**.
- Demonstrate that a query routed to RO can return stale data without equating to data loss.
- Compare Eventual/Session/Global where supported by engine/proxy, testing **same DB session** vs **different JDBC sessions**.
- Measure primary CPU/QPS, query latency, replica lag, fallbacks, and response correctness.
- Verify fallback/rollback, read-only accounts, and schema migration safety.

**Environment:** use only RDS/OSS/ACK in a **test account**, dummy data, and approved permissions. Provisioning ROs and proxies incurs fees. **Never disable or alter production consistency for testing**, run heavy lag-inducing transactions/DDL on shared RDS, or delete real data.

### 22.2. Preparation

| Resource | Config / Requirement | Notes |
|---|---|---|
RDS MySQL primary | High-availability Edition or proxy-supporting edition | Check engine/version, private endpoint |
RO #1, RO #2 | At least one, add second if budget allows | Matching storage/edition, healthy replicas |
RDS database proxy | Read/Write endpoint, metrics enabled | Verify supported consistency levels |
ACK/ECS app | Test Spring Boot, HikariCP | Separate namespace/roles and credentials |
Database schema | `app_test`, `orders`/`replica_probe` tables | Test data only |
DB users | Writer and read-only/reporting accounts | TLS, proper MySQL `GRANT`s |
Metrics | CloudMonitor/RDS proxy + app latency logs | Never log passwords or customer data |
Test SLO | Critical reads must see latest version; hypothetical p99 target | Documented before running tests |

### 22.3. Create Test Data

Simple example schema:

```sql
-- Run on PRIMARY TEST using an authorized account/schema.
CREATE TABLE IF NOT EXISTS orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL,
    updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

INSERT INTO orders(id, status, version)
VALUES (1001, 'PENDING', 1)
ON DUPLICATE KEY UPDATE
    status = VALUES(status),
    version = VALUES(version);

-- Write statement runs only on PRIMARY TEST:
UPDATE orders
SET status = 'PAID', version = version + 1
WHERE id = 1001;

-- Post-commit: SELECT on primary; record actual version.
SELECT id, status, version FROM orders WHERE id = 1001;
```

This is a baseline experiment with no real payments. If multiple learners share a lab, use distinct `id`s or add a namespace/run ID to avoid overwriting each other's rows.

### 22.4. Experiment A — Eventual Reads Can Be Stale

1. Set proxy read/write splitting to **Eventual** in the test environment.
2. Using a writer connection, commit `version=N`.
3. Immediately afterward, use **another connection** via the read-only endpoint or eventual proxy to run `SELECT version` repeatedly within a tight deadline.
4. Record which reads see `N-1` vs `N`; failing to reproduce staleness **does not** prove Eventual has strong guarantees.
5. Correlate with lag metrics; raise load only within approved quotas/permissions.

### 22.5. Experiment B — Session Consistency Does Not Cross Pooled Connections

1. Configure RDS MySQL proxy **`Session`** mode if version supports it.
2. On the **same JDBC connection**, commit a write and read immediately; confirm the read sees the commit.
3. Across **two different JDBC connections**, perform a write then read; observe behavior. Getting the right result most of the time does not mean the proxy guarantees it across sessions.
4. Enable **`Global`** on the **test proxy** and repeat; measure freshness, read latency, and fallback rate.
5. Contrast proxy consistency guarantees against coincidence when replicas happen to keep up.

**Never conclude a system is “globally consistent” because 10 test requests passed.** Verify configs/versions and repeat under controlled load spikes.

### 22.6. Experiment C — Critical Reads via Primary

On the checkout API path, right after the writer transaction commits:

```sql
-- Critical query via RDS MySQL proxy supporting HINT:
/*FORCE_MASTER*/ SELECT status, version
FROM orders
WHERE id = 1001;
```

Compare results against the reader datasource. Do not apply `FORCE_MASTER` to thousands of catalog `SELECT`s when only order confirmation requires guaranteed freshness.

### 22.7. Experiment D — Read Weights and Read-Only Account

1. Set custom read weights `RO1=100`, `RO2=100`; primary weight `0` for eligible reads; observe QPS distribution.
2. If RO2 has double RO1's capacity, test `RO1=100`, `RO2=200`; explain why actual traffic split is not strictly 1:2.
3. Run `SELECT` with the read-only DB account; verify success on the reader path.
4. Attempt `UPDATE` or `DELETE` in the **test schema using the read-only account**; expect **permission denied**. Never grant write rights just to “make the test pass”.
5. Set RO2 weight to `0`, wait for sessions to drain per version rules, and verify read distribution before removing RO2 from the test endpoint.

### 22.8. Experiment E — RO Outage Without Overloading Primary

Instead of killing a production instance, in the **lab** with proper authorization:

1. Lower weights or detach a test RO from the proxy using supported workflows.
2. Measure read QPS and primary CPU as healthy RO count drops.
3. Verify critical reads stay accurate.
4. Test reporting quotas or circuit breakers on heavy queries to prevent flooding primary.
5. Restore baseline configuration and verify system stability.

### 22.9. Lab Submission Matrix

| Scenario | Evidence | Expected Outcome |
|---|---|---|
Primary write commit | DB log/test marker version, request ID | New version exists on primary |
Eventual RO read | Time to see version, stale count | Can be stale; lag mechanism understood |
Same-session read | Single connection, proxy `Session` mode | Read-your-writes holds in session |
Cross-session read | Two connections, proxy `Session` vs `Global` | Distinct guarantees demonstrated |
Forced primary | `FORCE_MASTER` via proxy | Query returns matching committed data |
Weight change | Before/after RO QPS/active metrics | Distribution shifts per configuration |
Replica unhealthy | Primary fallback/load; report status | Service avoids uncontrolled overload |
DB reader account | Attempt `SELECT` and `UPDATE`/`DELETE` | `SELECT` allowed, writes denied |
Schema compatibility | DDL deploy plan and RO lag | No code released needing unapplied schema |
Cost | RDS RO + proxy + connections + logs | Monthly estimate and guardrails |

### 22.10. Passing Evaluation

The lab **passes** when the learner clearly explains that:

- **Scaling reads does not directly scale writes.**
- **Commit on primary** does not imply instant visibility on every RO.
- **Session consistency** binds to a **DB session**, not a website login session.
- **Global consistency** trades latency/fallbacks/primary load.
- **Critical reads** have a guaranteed path even during replica lag.
- Unhealthy or lagging replicas do not let unbounded reporting queries crush the primary.
- Credentials/ACLs and backup/DR are never relaxed when adding data copies.

## 23. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
“The standby in RDS High-availability Edition is a read replica.” | HA standby is for failover; separate read-only instances scale reads. |
“Once ROs exist, all `SELECT`s automatically go to RO.” | Apps must use the right proxy/read-only endpoint and eligible queries. |
“Read replicas serve as backups against accidental deletion.” | Replicas usually replicate bad deletes/updates too; you need backups/PITR. |
“Read-only instances can process `INSERT`s.” | Writes go to primary; RO accounts/endpoints must guard against writes. |
“Commit OK means ROs have already applied it.” | Replication is asynchronous; lag can still exist. |
“Lag metric = 0 means reads are never stale.” | Metric resolution and exact transaction timing differ. |
“Replicas are faster than primary because they only read.” | Depends on instance size, IOPS/CPU, cache, query plans, and backlog. |
“Session consistency holds across all HTTP requests from one user.” | Scope is **DB connection/session**; connection pools rotate connections. |
“Global consistency has zero latency cost.” | Involves GTID/LSN checks, waits, fallbacks, and primary load. |
“PolarDB and RDS MySQL synchronize identically.” | PolarDB uses LSN/physical replication and distinct modes; RDS MySQL uses binlog/GTID. |
“Enabling proxy fixes write bottlenecks.” | All writes still execute on the primary/RW node. |
“Weights 100 and 200 guarantee an exact 1:2 split every second.” | Active-request routing, session pinning, lag, transactions, and SQL cost shift ratios. |
“Primary weight 0 means zero `SELECT`s hit primary.” | Critical hints, transactions, and fallbacks still route to primary. |
“Read-only proxy always falls back to primary if ROs die.” | Read-only endpoints reject writes and often fail when all ROs are gone. |
“Every `SELECT` inside a transaction hits RO under transaction splitting.” | Routing depends on write order, isolation, explicit/implicit mode, and version. |
“`@Transactional(readOnly=true)` automatically picks the reader datasource.” | The annotation does not configure RDS routing itself. |
“Dynamic DataSource only needs to inspect Spring's read-only flag.” | Connection acquisition timing/AOP interceptor order can misroute. |
“`FORCE_MASTER` is portable syntax across all MySQL servers.” | Hint relies on supporting proxies/endpoints; clients may strip comments. |
“`FORCE_SLAVE` is always safe because it's just a `SELECT`.” | Can bypass consistency safeguards and read stale data. |
“Adding `Thread.sleep(1000)` after write gives strong consistency.” | Lag can exceed sleep duration under load or incidents. |
“Reading primary bypasses all MVCC snapshots.” | Transaction isolation still applies; no magic bypass exists. |
“Proxy Global fixes stale caches too.” | External caches require separate versioning/invalidation. |
“Draining an RO to weight 0 immediately disconnects all sessions.” | Depends on proxy version and connection state. |
“Dropping connection before commit response guarantees rollback.” | Commit outcome is ambiguous; use idempotency and check primary. |
“Granting RAM read permissions to a DB user is enough.” | Cloud IAM and MySQL `GRANT` are separate permission layers. |
“Adding replicas needs no data-privacy review.” | ROs hold full copies of sensitive data; apply TLS, encryption, ACLs, and audits. |

## 24. Review Questions

1. Distinguish primary, HA standby, read-only instance, and database proxy in RDS MySQL.
2. Why can a replica receive binlogs quickly yet still serve stale data?
3. How does replication lag differ from end-to-end HTTP request latency?
4. How do MySQL GTID and PolarDB LSN support consistency checks?
5. When does a read replica reduce primary CPU, and when does it fail to solve the bottleneck?
6. Compare app-level dual datasources with RDS database proxy.
7. Compare Eventual, Session, and Global consistency in terms of guarantees and costs.
8. Why doesn't session consistency guarantee read-after-write across two HTTP requests using different pooled JDBC connections?
9. Which consistency policy fits a catalog page vs a payment confirmation page? Explain the trade-offs.
10. What two distinct problems do RDS MySQL `latency threshold` and `read consistency timeout` address?
11. Why can enabling Global consistency raise primary CPU?
12. Which extra mode does PolarDB offer beyond RDS MySQL, and what prerequisites must be checked?
13. Why don't read weights 100/200 guarantee an exact 1:2 split?
14. When does a `Read-only` proxy endpoint return an error instead of falling back to primary?
15. What does `/*FORCE_MASTER*/` do? Why verify endpoints/drivers and comment retention?
16. Why shouldn't `/*FORCE_SLAVE*/` be used to verify inventory right after deducting stock?
17. Which connection should reads inside a write transaction use to preserve semantics?
18. Where does transaction splitting route `SELECT`s before the first write, and what are its version/isolation limits?
19. Why isn't `@Transactional(readOnly=true)` enough to turn on replica routing automatically?
20. With Spring Boot running multiple Pods, how do you calculate total JDBC connections from pool size?
21. Can caching make a user see `PENDING` after `PAID` even when RDS Global consistency works? Why?
22. How can an entity `version` selectively catch stale reads on an RO?
23. Why does a fixed `sleep` after writes fail to provide strong read correctness?
24. How do you measure how long a replica takes to reflect a newly committed transaction without touching production data?
25. When removing an RO with active queries, what weight/session-drain/proxy-version rules apply?
26. If primary fails over between `COMMIT` and HTTP response, how do you prevent double charges or duplicate orders?
27. When RO lag forces reads back to primary, what policies shield primary from reporting overload?
28. Why do added ROs still require data privacy, least-privilege accounts, and TLS checks?
29. Describe how to canary roll out read/write splitting testing Eventual/Session/Global and rollback.
30. Which metrics prove read scaling **is effective without breaking business correctness**?

## 25. Official References

The following sources were verified against **2026** Alibaba Cloud documentation, prioritizing RDS MySQL and PolarDB; real implementations must re-check **engine/edition, database proxy minor version, region, quotas, feature support, and pricing**:

### ApsaraDB RDS for MySQL

- [RDS MySQL — Overview of read-only instances](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/mysql-read-only-instance/)
- [RDS MySQL — Create a read-only instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-a-read-only-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Use read/write splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-read-writing-splitting)
- [RDS MySQL — Introduction to read/write splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/what-is-read-or-write-splitting)
- [RDS MySQL — Enable and configure database proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/enable-and-configure-the-dedicated-proxy-feature-for-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Configure read/write attributes and weights](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-read-write-attributes-and-read-weights)
- [RDS MySQL — Configure a consistency level](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-consistency-levels)
- [RDS MySQL — Execute SQL hints](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/execute-hints-on-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Use transaction splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-transaction-splitting-feature-on-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Database proxy usage notes](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/usage-notes-for-database-proxies)
- [RDS MySQL — Database proxy FAQs](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/faq-about-database-proxies)
- [RDS MySQL — Solve synchronization latency](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-my-read-only-apsaradb-rds-for-mysql-instance-synchronizes-data-from-its-primary-instance-at-a-latency)
- [RDS MySQL — Ensure timeliness after write](https://www.alibabacloud.com/help/en/rds/support/how-do-i-ensure-the-timeliness-of-reading-data-on-an-apsaradb-rds-for-mysql-instance-when-the-read-or-write-splitting-feature-is-enabled)

### PolarDB for MySQL and RDS PostgreSQL

- [PolarDB MySQL — Read/write splitting](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/read-or-write-splitting-2)
- [PolarDB MySQL — Consistency levels](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/consistency-levels)
- [PolarDB MySQL — SQL HINT syntax](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/hints)
- [PolarDB MySQL — Database proxy FAQ](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/faq-about-polarproxy)
- [RDS PostgreSQL — Read/write splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/what-is-read-write-separation)
- [RDS PostgreSQL — Transaction splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/transaction-split)
- [RDS PostgreSQL — Database proxy usage notes](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/database-agent-considerations)

### Application and Transactions

- [Spring Framework — Transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework — AbstractRoutingDataSource](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jdbc/datasource/lookup/AbstractRoutingDataSource.html)
- [MySQL — InnoDB transaction isolation levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html)

**Verification date:** November 2026. RDS Consistency Levels docs updated **27/10/2026**, Read Weights **16/09/2026**, PolarDB Consistency Levels **12/10/2026**, RDS proxy enable **09/10/2026**. Latency/timeout/minor-version thresholds in this lesson must be verified on your specific instance/proxy; they **do not guarantee synchronizing every replica within a fixed millisecond bound**.

**Conclusion:** Read replicas expand **read** capacity and database proxies facilitate **read/write splitting**, yet neither turns asynchronous replication into strong consistency automatically. Sound design classifies **which `SELECT`s tolerate staleness and which must see commits**, configures matching proxy consistency or writer paths, guards transaction/connection pools, measures replication apply lag and read-after-write via versions, tests failovers, and shields the primary during fallbacks. A system scales well only when it **offloads reads while preserving business correctness and SLOs**.
