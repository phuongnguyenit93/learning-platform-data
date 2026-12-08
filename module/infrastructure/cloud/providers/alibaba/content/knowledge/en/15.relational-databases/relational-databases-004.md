# RDS High Availability and Failover Mechanisms on Alibaba Cloud

## Learning Objectives

After this lesson, learners can:

1. Explain High Availability (**HA**) in **ApsaraDB RDS** and distinguish **primary**, **secondary/standby**, **read-only instance**, **Cluster Edition**, **backup**, and **disaster recovery (DR)**.
2. Choose **Basic, High-availability, or Cluster Edition** and **single-zone/multi-zone** placement based on the application's fault tolerance and budget.
3. Describe **semi-synchronous/asynchronous** data replication, failure detection, **automatic failover**, and **manual primary/secondary switchover**.
4. Understand the difference between an **unchanged RDS instance endpoint** and **dropped active TCP/JDBC connections** when the primary role shifts.
5. Design retries, **HikariCP connection pools**, timeouts, idempotency, and transaction handling in **Spring Boot** applications so service continues through RDS switchovers.
6. Distinguish **RTO/RPO, HA, multi-zone, cross-region DR, data backup, log backup, and point-in-time recovery (PITR)**.
7. Use the RDS console, CloudMonitor, switchover logs, database metrics, and controlled testing to detect and minimize disruptions.
8. Plan a manual switchover experiment in a lab environment with stop criteria, recovery time measurement, data verification, and cost calculation.

## 1. Context: A Running Database Does Not Mean the App Can Always Connect

In the **CLOUD_PROVIDERS_ALIBABA** module, an e-commerce website runs Spring Boot APIs on ECS or ACK, stores images in OSS, routes requests through ALB, and keeps order data in **ApsaraDB RDS for MySQL/PostgreSQL**. A database node can suffer hardware failure, network loss, kernel bugs, security-patch restarts, or configuration changes. Running a single DB node with no redundancy could halt payment and order processing until the DB recovers.

**High Availability (HA)** is an architecture that reduces service downtime when a component fails. With RDS High-availability Edition, the platform manages a **primary** and a **secondary/standby**; data replicates according to the supported mode, and the system can promote the standby to primary upon detecting failure. Still, HA does not eliminate every disruption and **does not replace backups, application-level consistency, or cross-Region disaster recovery**.

~~~mermaid
flowchart TB
    CLIENT["Client / Browser"] --> ALB["ALB / API Gateway"]
    ALB --> APP1["Spring Boot API - ECS/ACK AZ A"]
    ALB --> APP2["Spring Boot API - ECS/ACK AZ B"]
    APP1 --> ENDPOINT["RDS instance endpoint (DNS)"]
    APP2 --> ENDPOINT
    ENDPOINT --> PRIMARY["RDS Primary - Zone A\nReads and writes"]
    PRIMARY --> REPL["Log replication\nsemi-sync or async"]
    REPL --> STANDBY["RDS Secondary - Zone B\nStandby, no app SQL"]
    HEALTH["RDS HA monitoring / failover"] -. "Promote if primary fails" .-> STANDBY
    BACKUP["Data backup + log backup / PITR"] -. "Recover logical errors" .-> PRIMARY
~~~

**Note:** This illustrates the **High-availability Edition** model; not every RDS edition or database engine shares the exact same topology. If **single-zone HA** is chosen, primary and standby may sit in the same AZ, meaning an entire-AZ outage can still take both down.

### 1.1. What Can HA Help With?

- Reduces reliance on a single DB host when a node/system fails.
- Enables **automatic switchover** when the primary suffers an RDS-detected failure.
- Supports **planned maintenance** by switching roles before/after changes where supported by product and instance.
- Allows placing primary and standby in **different AZs within the same Region** to mitigate single-AZ failures.
- Preserves the instance's **logical database endpoint** across role switches, avoiding manual connection-string edits.

### 1.2. What Cannot HA Fix Alone?

| Scenario | Does HA Handle It Automatically? | What Else Is Needed? |
| --- | --- | --- |
| Primary node fails | Usually **yes**, if HA and standby are healthy | Client reconnect + proper retry |
| Entire Availability Zone lost | Can protect if configured **multi-zone** | Test AZ failover and multi-AZ app |
| Entire Region lost | **No** for an intra-Region primary/standby pair | Cross-region DR, backups, or separate replication |
| Table accidentally dropped with `DROP TABLE` | **No**; statement may replicate to standby | Independent PITR/restore/backup |
| App sends bad SQL corrupting data | **No** | Code review, migrations, PITR, permissions |
| Database overloaded by CPU/locks | Does not fix logic/queries | SQL tuning, indexes, capacity |
| Existing TCP connections during switchover | Can drop or reset | Connection pool validation/reconnect |
| `COMMIT` succeeds but HTTP times out | Cannot infer outcome | Idempotency/reconciliation |
| Compromised credentials | HA does not block unauthorized deletes/edits | RAM, database grants, networking, audit |
| Need reporting reads on replica | HA secondary is **not readable** | Read-only instance or Cluster Edition |

**Principle:** HA addresses DB infrastructure **availability**, while application consistency, logical recovery, and compliance are separate problems.

## 2. Choosing the Right RDS Edition

### 2.1. Basic, High-availability, and Cluster Editions Are Distinct

Per RDS MySQL docs (25/08/2026) and 2026 PostgreSQL/SQL Server docs, editions differ significantly:

| Criterion | **Basic Edition** | **High-availability Edition** | **Cluster Edition** |
| --- | --- | --- | --- |
| Architecture | Single primary node, no HA standby | One primary + one standby | Primary and one/more secondaries per engine |
| Automatic primary/standby failover | **No** (no HA pair) | **Yes** | **Yes** per cluster capabilities |
| Does standby serve the app? | No standby exists | **No**: standby is strictly for failover | Some secondaries are **readable** |
| Read scaling | Limited | MySQL can attach separate **read-only instances**; varies by engine | Readable secondaries/RO endpoints per engine |
| Typical use case | Lab/dev, non-critical systems | Production OLTP needing high availability | Production needing HA and read scalability |
| Cost | Usually lower | Higher than Basic due to HA | Varies by node count, disks, and proxy |

**Do not treat an RDS High-availability standby as a free read replica.** In RDS MySQL, the standby **cannot be connected to or queried directly**, though you can purchase separate **read-only instances** to scale reads. RDS SQL Server High-availability Edition likewise forbids applications from reading the standby. If readable secondaries are needed, verify **Cluster Edition** and engine-specific features.

### 2.2. Do Not Confuse the Two Replica Types

~~~mermaid
flowchart LR
    PRIMARY["RDS MySQL Primary (RW)"] --> HA["HA Secondary\nStandby, no app access"]
    PRIMARY --> RO1["Read-only Instance 1\nApplication SELECT"]
    PRIMARY --> RO2["Read-only Instance 2\nApplication SELECT"]
    APP["Application"] --> PRIMARY
    APP --> PROXY["Database Proxy\nRead/write splitting per config"]
    PROXY --> RO1
    PROXY --> RO2
~~~

**HA secondaries** protect availability when the primary fails. **Read-only instances** primarily expand read capacity and usually incur their own **replication delay**. During a primary/secondary switchover, replication to read-only instances may need rebuilding and **lag by several minutes** per documentation; never route queries needing strict read-your-writes to a lagging replica.

### 2.3. Differences Across Engines

- **RDS for MySQL:** High-availability Edition uses a primary + secondary with semi-sync/async; supports separate read-only instances; MySQL Cluster Edition offers replication options such as MGR in compatible configurations.
- **RDS for PostgreSQL:** High-availability Edition provides primary/standby; Cluster Edition provides multiple readable secondaries and its own managed topology. Cross-region DR uses dedicated products/solutions.
- **RDS for SQL Server:** High-availability Edition uses primary/secondary with unreadable standby; Cluster Edition supports readable secondaries within engine/edition limits.
- **RDS for MariaDB:** verify version/edition/topology against the current product catalog; do not blindly copy all MySQL commands to MariaDB.

Limits on **engine version, minor engine version, disk type, Region, and product edition** vary. For example, a SQL query identifying the primary in MySQL cannot be pasted verbatim into PostgreSQL or SQL Server.

### 2.4. When to Choose HA Over Basic?

For **orders, payments, and inventory** data, evaluate HA from initial design. A store with high peak traffic does not just need multiple ECS nodes behind an ALB: if RDS Basic is a single point of failure, adding API replicas will not save order-write requests. For labs or reproducible data, Basic reduces cost, provided learners recognize its RTO and risks.

## 3. AZ Placement: Single-Zone, Multi-Zone, and Region Boundaries

### 3.1. Single-Zone HA Is Not Multi-Zone HA

| Architecture | Primary | Secondary | Failure Better Mitigated |
| --- | --- | --- | --- |
| **Single-zone HA** | AZ A | AZ A | Single node/host failure in AZ A |
| **Multi-zone HA** | AZ A | AZ B (same Region) | Node failure and **single AZ** failure under supported conditions |
| **Cross-region DR** | Region A | Region B | Region A disaster, requiring separate failover |

Per RDS MySQL High-availability Edition docs updated **27/10/2026**, primary/secondary **can sit in the same or different AZs**, but **cannot sit directly in two different Regions inside a single HA pair**. Surviving an entire Region outage requires a separate DR setup.

~~~mermaid
flowchart TB
    subgraph REGION["Region Singapore"]
      subgraph ZA["AZ A"]
        APPA["API Pods/ECS-A"]
        DBP["RDS Primary"]
      end
      subgraph ZB["AZ B"]
        APPB["API Pods/ECS-B"]
        DBS["RDS Standby"]
      end
      DBP -- "Replication" --> DBS
      APPA --> EP["RDS endpoint"]
      APPB --> EP
      EP --> DBP
    end
    REGION -. "Cross-region backup / DR solution" .-> DR["Region Tokyo\nRDS DR / backups per design"]
~~~

**Do not confuse RDS Multi-zone with Cross-region DR.** Multi-zone still shares the administrative/geographical scope of **one Region**. You need standby app stacks, networking, DNS, credentials, and DR databases in another Region to shift the entire application if the primary Region goes down.

### 3.2. Multi-AZ Application Architecture Matters Too

If RDS HA spans AZ A/B while Spring Boot runs only **one ECS in AZ A**, losing AZ A still takes the API offline even after the DB fails over to AZ B. Ensure:

1. ECS/ACK pods/ALB span multiple AZs with balanced real capacity.
2. Connections target the **RDS internal endpoint** over VPC, never hardcoding a node's private IP.
3. VPCs, vSwitches, security groups/whitelists, routes, and DNS permit traffic across AZs.
4. API capacity suffices to survive losing one AZ per SLO.
5. Applications reconnect cleanly to the DB at the new primary location.

### 3.3. Distinguishing HA from Zone Migration

**Primary/secondary switchover** swaps roles between two existing nodes. **Migrate Zone** changes where nodes or topologies sit per service capabilities; it may provision new instances/nodes, copy data, and perform a distinct cutover. Do not invoke “Switch Primary/Secondary” expecting it to move a single-zone deployment into another AZ.

## 4. Data Synchronization Between Primary and Standby

### 4.1. Two Modes in RDS High-Availability

RDS MySQL High-availability Edition supports **semi-synchronous** and **asynchronous** replication depending on version, disk type, and parameter template. The mode affects write latency and the risk of losing recent transactions when the primary fails.

~~~mermaid
sequenceDiagram
    participant App as Spring Boot
    participant P as Primary
    participant S as Secondary
    App->>P: COMMIT transaction
    P->>S: Send binary log
    alt Semi-synchronous
      S-->>P: Acknowledge log received
      P-->>App: COMMIT success
      Note over P,S: Secondary may not have finished replaying/applying
    else Asynchronous
      P-->>App: COMMIT success before S ack
      S-->>P: Receive log later
      Note over P,S: Early primary crash may lose unreplicated writes
    end
~~~

| Mode | When Does Primary Return COMMIT Success? | Pros | Trade-offs |
| --- | --- | --- | --- |
| **Semi-synchronous** | After standby confirms **log receipt** per supported semantics | Usually better RPO than async | Higher write latency, depends on standby/network health |
| **Asynchronous** | After primary completes local transaction; replication follows | Fast writes without waiting on standby | Replication lag and risk of losing final writes |

**Important note per RDS MySQL docs:** default parameter templates may use **semi-sync**, yet if standby/network replication stalls, RDS can **degrade to asynchronous** so the primary keeps serving. Therefore, never claim **absolute RPO = 0** merely because HA or semi-sync is active.

### 4.2. Semi-Sync Does Not Mean Standby Has Fully Replayed

The standby can acknowledge **receiving** a log before finishing replaying it into its storage engine. Normally the system maintains failover readiness, though exact durability/consistency guarantees depend on the engine docs and active mode. Never use a read-only replica's lag metric as a direct proxy for HA standby health.

### 4.3. MGR and Cluster Edition Are a Different Model

In eligible **RDS MySQL Cluster Edition** configurations, **MySQL Group Replication (MGR)** can use quorum/majority acknowledgments to protect consistency across a node group. This is **not** the general replication mode for High-availability Edition. Enable it only when edition/version/Region support it and latency, complexity, and cost trade-offs are evaluated.

### 4.4. Inspecting Replication Mode in the Console

On an authorized instance:

**RDS Console → Instances → select Region/instance → Service Availability → Availability Information → Data Replication Mode**.

If changing modes, check engine/disk/version prerequisites and change procedures; switching can affect write latency or data protection levels. Never “experiment” by flipping replication modes in production during peak hours.

### 4.5. Distinguishing Three Data-Related Concepts

| Concept | Purpose | Example |
| --- | --- | --- |
| **HA replication** | Keeps a standby ready for failover | Primary MySQL → secondary MySQL in same Region |
| **Read replica replication** | Offloads `SELECT` queries | Primary → read-only instance |
| **Backup/PITR** | Reverts to a historical data state | Restore before an accidental `DELETE` |

If valid SQL deletes data on the primary, HA replication **replicates that bad change** to the secondary. Only tested backups/PITR with sufficient retention can recover data from before the mistake.

## 5. Automatic Failover: How RDS Detects Failures and Switches Roles

### 5.1. Events That Can Trigger a Switchover

Per **Primary/secondary switchover reasons (20/06/2026)** docs, RDS MySQL may switch primary/standby due to:

1. **Primary node failure:** the primary process or host fails health checks.
2. **Security/maintenance:** the platform applies patches to reduce risk; may switch within the maintenance window.
3. **Emergency maintenance:** critical bugs may require urgent switchovers without waiting for the scheduled window.
4. **Manual switchover:** an authorized admin initiates a proactive switch, e.g., for HA drills or pre-change risk reduction.

These are switchover **causes**, not a promise that every SQL bug, CPU spike, or app deadlock triggers automatic failover. A Running database slowed by bad queries usually requires performance tuning, not HA.

### 5.2. Sequence of Events When Primary Fails

~~~mermaid
sequenceDiagram
    participant API as Spring Boot / HikariCP
    participant DNS as RDS instance endpoint
    participant OLD as Old Primary
    participant STBY as Standby
    participant HA as RDS HA control
    API->>DNS: Connect to endpoint
    DNS-->>API: Route to current primary
    API->>OLD: SELECT / INSERT / COMMIT
    Note over OLD: Primary fails
    HA->>OLD: Detect failure
    HA->>STBY: Promote standby to primary
    Note over API: Existing SQL sessions may drop/reset/timeout
    HA-->>DNS: Endpoint remapped to new primary
    API->>DNS: Open new connection, resolve endpoint
    DNS-->>API: New primary (old standby)
    API->>STBY: Retry appropriate operation
    STBY-->>API: Response
~~~

In reality, the HA controller runs more complex health checks, storage/replication management, promotion, and standby rebuilding than shown. **There is no guarantee all in-flight requests survive** switchover. The endpoint recovers, while open JDBC connections must be handled.

### 5.3. What Happens to the Old Primary?

Once the secondary becomes the **new primary**, the old primary must not continue accepting parallel writes in a split-brain state. RDS runs recovery/rebuild workflows to turn the old node into a standby or reconfigure the HA topology. Users **must never** manually route applications to the old node's address.

**Only one primary accepts writes at a time** in standard HA models. Never build custom DNS/IP tricks allowing two DB nodes to take concurrent `INSERT`s hoping to achieve “zero disruption”.

### 5.4. Does Automatic Failover Have Downtime?

Per RDS MySQL switchover management docs updated **28/09/2026**, service interruption during a typical switchover is **around 15 seconds or less**, however:

- This is a **typical documented figure**, not an absolute upper bound for every failure.
- Severe failures can take longer.
- Reset app connections, DNS caching, connection pool validation, and retry policies can make **application-observed outage longer** than HA completion time.
- Read-only instances may experience **several minutes of replication lag** post-switchover.
- In-flight transactions may roll back or leave commit status ambiguous to the caller.

Hypothetical example:

~~~text
12:00:00  Primary begins failing
12:00:03  HA confirms primary unavailable
12:00:11  Standby promoted, RDS endpoint recovers
12:00:12  Connection pool tries old TCP connection -> error
12:00:16  HikariCP opens new connection, app SQL resumes

Infrastructure failover: ~11 seconds
Application-observed outage: ~16 seconds
~~~

**These timestamps are a learning scenario**, not Alibaba Cloud measurements or SLA commitments.

### 5.5. Endpoint Stays Fixed, Yet IP and Sessions Can Change

An RDS High-availability instance has an endpoint like:

~~~text
rm-example123.mysql.rds.aliyuncs.com:3306
~~~

During a primary/secondary switchover:

- **The RDS instance endpoint stays unchanged**, so app database URLs usually need no editing.
- **The underlying IP address may change**; never hardcode old IPs in Java, container images, `/etc/hosts`, or private DNS.
- TCP sockets to the old primary may reset, time out, or hang in error states.
- Session state, temporary tables, prepared statements, locks, and **uncommitted transactions** can be lost.
- The connection pool must evict broken connections and establish fresh ones.

Use the **RDS DNS endpoint**, right VPC/private endpoint, and console-assigned port. Never assume an unchanged endpoint means **every SQL request keeps running seamlessly**.

### 5.6. Instance Endpoint vs Database Proxy Endpoint

| Endpoint | Target | When Suitable |
| --- | --- | --- |
| **RDS instance internal endpoint** | Primary per HA topology | OLTP from ECS/ACK in same VPC, simplest path |
| **RDS public endpoint** | RDS via public address if enabled | Only when necessary and access-controlled; widens exposure |
| **Database proxy endpoint** | Proxy layer ahead of RDS primary/read-only instances | Read/write splitting, connection management, some persistent-connection features |
| **Read-only instance endpoint** | Individual read replica | Queries not needing immediate read-after-write |

**A database proxy does not fully replace application retries and transaction logic.** Supported proxy features depend on edition, engine version, proxy type/version, and storage type. Do not switch production to a proxy expecting timeouts to vanish; test your workload and limits first.

## 6. Manual Primary/Secondary Switchover: Drills and Planned Changes

### 6.1. What Is Manual Switchover Used For?

Manual switchover is primarily used for:

- **HA drills** verifying Spring Boot reconnection and transaction error handling.
- Testing the impact of shifting roles between two AZs.
- Proactive switching inside a change window aligned with maintenance or operational needs.
- Assessing service readiness when the current primary becomes standby.

**Do not trigger manual switchovers to fix slow queries caused by missing indexes**: data and SQL plans remain slow on the new node while causing unnecessary disruption.

### 6.2. Prerequisites Before Operating

1. Instance is a supported **High-availability/Cluster/Enterprise Edition**, not Basic.
2. Standby/replication/instance status shows healthy in the console.
3. Exact **Region, instance ID, and environment** verified; RAM permissions and change approval secured.
4. **Recent backups, log backups/PITR**, and an application/transaction recovery plan ready.
5. Application has **proper retries, idempotency**, pool validation, and monitoring.
6. **Maintenance window, observers, stop criteria, and rollback/cutover** agreed upon.
7. Baseline RDS CPU/QPS/latency, RDS endpoint, primary AZ, app error rate, and connection counts recorded.

### 6.3. Console Procedure

Per **Manage primary/secondary switchover (28/09/2026)**:

1. Open **ApsaraDB RDS Console → Instances**.
2. Select the right **Region** and open the target **instance ID**.
3. Go to **Service Availability**.
4. Under **Availability Information**, click **Switch Primary/Secondary Instance**.
5. Choose the switch timing per policy and confirm.
6. Monitor **Primary/Secondary Switching Logs**, instance status, and application metrics.

While switchover is in progress, actions like database/account management or network-type changes may be blocked. **Do not click switchover repeatedly** if you see service delays; inspect events/logs first.

In **Cluster Edition**, certain operations can also run from topology management. Menu labels can vary by engine/console, so verify on the actual instance.

### 6.4. Can Automatic Switchover Be Temporarily Disabled?

RDS MySQL allows **temporarily disabling automatic switchover** in special cases, such as a major sales campaign wanting to avoid unexpected switches. However, this **increases downtime risk if the primary fails**. Only use with:

- An approved decision explicitly documenting the risk.
- A short validity window, alerts, and an accountable owner.
- A plan to **re-enable** and verify status.
- Never as a permanent “HA optimization”.

For continuous-uptime services, make the application **resilient to switchover** rather than turning off self-healing.

## 7. Spring Boot and JDBC: Designing for Failover Resilience

### 7.1. Connection Pools Are Not Magic

In Spring Boot, **HikariCP** typically manages database connections. Pooling avoids socket setup overhead, yet connections pointing to the old primary become unusable after switchover.

Using a broken connection can throw:

~~~text
Communications link failure
SQLTransientConnectionException
Connection is not available, request timed out
Connection reset
Read timed out
SQLSTATE 08xxx
~~~

Exact error codes depend on MySQL Connector/J, PostgreSQL JDBC, SQL Server drivers, and failure point. **Do not retry every `SQLException`**, because errors like SQL syntax errors, authorization errors, or constraint violations cannot be fixed by retrying.

### 7.2. Illustrative Datasource Config with RDS MySQL

Assuming RDS internal endpoint and app inside a valid VPC; credentials come from **Secrets/KMS/secure environment mechanisms**, never hardcoded in Git.

~~~yaml
# Illustrative application.yml for Spring Boot + MySQL Connector/J.
# Replace endpoint, database, and credentials with real secure configuration.
spring:
  datasource:
    url: jdbc:mysql://rm-example123.mysql.rds.aliyuncs.com:3306/shopdb?connectTimeout=2000&socketTimeout=60000&tcpKeepAlive=true
    username: shop_app
    hikari:
      pool-name: shop-rds-pool
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1800000
      keepalive-time: 120000
  jpa:
    open-in-view: false
~~~

**Important notes:**

- Passwords are omitted from the example; supply via an approved **secrets manager/secure env var/credential provider**.
- **MySQL Connector/J `connectTimeout`/`socketTimeout`** are in **milliseconds**, as are the illustrated Hikari settings.
- **`connectTimeout`** bounds connection establishment, **`socketTimeout`** bounds socket reads; neither sets a business deadline for the whole transaction.
- Numbers like **2s, 60s, pool size 10** are **lab starting configs** for measurement, not universal OLTP defaults.
- **`maxLifetime`** should be shorter than any database/network idle closure limit so the pool replaces connections before unexpected termination; calculate against real RDS settings.
- With TLS enabled, configure Connector/J **`sslMode`** and trust verification securely; never skip certificate verification to fix failover errors.

### 7.3. Why Pool Timeouts Matter

Example:

~~~text
HTTP request timeout:     5 seconds
Hikari connectionTimeout: 3 seconds
JDBC connectTimeout:      2 seconds
JDBC socketTimeout:      60 seconds
~~~

If a SQL socket read hangs for **60 seconds**, the HTTP request has long timed out; the JDBC thread can remain blocked unless the app enforces cancellation/deadlines. Coordinate:

- HTTP server request timeout/API gateway timeout.
- HikariCP connection acquisition timeout.
- JDBC connect/socket timeout.
- Database statement/query/transaction timeout.
- Overall deadline and request cancellation.

Do not “solve” HA by raising **`connectionTimeout`** to one minute—during an RDS outage, web threads stack up and stall the entire API.

### 7.4. Pool Validation and DNS After Switchover

HikariCP evicts dead connections on return or during borrow/validation; drivers typically implement **`Connection.isValid()`**. However:

- Connections mid-transaction can fail between SQL statements.
- The pool may take time to clear all old sockets.
- JVM DNS caches, resolver caches, OS network paths, and DNS TTLs affect reconnection.
- The RDS endpoint keeps its hostname while the underlying private IP changes.
- Oversized pools can trigger a **connection storm** on the new primary when all API replicas reconnect simultaneously.

**Never hardcode RDS IPs**; avoid extreme hacks that disable DNS caching globally. Verify **DNS resolution behavior** of your JVM/driver, use the official endpoint, and test in a production-like staging environment.

### 7.5. Knowing Which Requests Are Safe to Retry

| Error Category | Retryable? | Conditions |
| --- | --- | --- |
| Cannot connect / SQLSTATE connection exception | Yes | Bounded attempts, backoff/jitter, deadline |
| Connection reset before sending SQL | Usually yes | Retry on a fresh connection |
| Deadlock/serialization failure | Can retry **entire transaction** | Logic is idempotent and attempt-bounded |
| Duplicate key/unique constraint | Never blind-retry | Resolve duplicate request/idempotency |
| Authentication/permission denied | No | Fix credentials/grants |
| Syntax error/schema mismatch | No | Fix application/migrations |
| Timeout when `COMMIT` may have happened | **Uncertain state** | Query idempotency record/DB state before retrying |

### 7.6. The Hardest Problem: Ambiguous COMMIT Outcome

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Spring Boot
    participant DB as RDS Primary
    C->>API: POST /orders (idempotency-key=K)
    API->>DB: BEGIN + INSERT order(K)
    API->>DB: COMMIT
    DB-->>DB: Commit succeeds
    Note over DB,API: Network/failover drops COMMIT response
    API-->>C: Timeout / 503
    C->>API: Retry POST /orders (K)
    API->>DB: SELECT order WHERE idempotency_key=K
    DB-->>API: Order already exists
    API-->>C: Return same result, no second order
~~~

If a transaction **commits** and TCP resets before the app receives the ACK, retrying an **`INSERT` of a new order** creates duplicate orders, duplicate payments, or duplicate invoices—far worse than an HTTP 500.

Idempotency design in DB:

~~~sql
-- Illustrative DDL; run only on a lab database.
CREATE TABLE orders_lab (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  customer_id BIGINT NOT NULL,
  idempotency_key VARCHAR(100) NOT NULL,
  status VARCHAR(30) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_orders_lab_idempotency (idempotency_key)
);
~~~

Safe flow:

1. Caller sends a unique **idempotency key** representing one order-creation intent.
2. Inside the DB transaction, insert the key and order under a **unique constraint**.
3. If connection drops before receiving `COMMIT` outcome, **reconnect** and query by key.
4. If the record exists, return the **same result** instead of inserting a new one.
5. If absent, consider retrying the **whole transaction** with bounds, handling concurrent requests with the same key.
6. With external payments, enforce idempotency with the **payment provider** or outbox/saga; a DB unique key **cannot prevent double-charging** if an external API was already called before commit.

Never assume a retry library knows which SQL committed. **The application owns side-effect control.**

### 7.7. Transaction Boundaries, Rollback, and Retry

What NOT to do:

~~~text
BEGIN
UPDATE stock ...       -- success
DB connection reset
Retry only UPDATE ...  -- May run in a separate transaction or double-decrement
COMMIT
~~~

Instead, for retryable failures:

- Let the failed transaction **roll back** or verify its outcome.
- Acquire a fresh connection/transaction.
- Retry the **entire business unit** designed to be idempotent.
- Use unique keys/optimistic locks or DB constraints to protect consistency.
- Cap retries and apply backoff with jitter.
- Transition to **`PENDING_RECONCILIATION`** if `COMMIT` outcome remains unknown.

When a Spring method uses **`@Transactional`**, internal self-invocation within the same bean or misordered `@Retryable` AOP proxies can alter transaction boundaries unexpectedly. Integration-test with real network drops/switchovers in lab rather than mocking exceptions in unit tests alone.

### 7.8. Spring Boot Readiness and Overload During Failover

If all API pods treat **DB unavailable** as a liveness failure, Kubernetes can restart every Pod during a 15-second DB failover, slowing recovery and causing a connection storm. Recommendations:

- **Liveness** checks whether the API process is alive/non-deadlocked, independent of transient external outages.
- **Readiness** reflects ability to serve core traffic, avoiding thundering herds as the DB recovers.
- Circuit breakers on optional endpoints; return **`503 Retry-After`** or graceful degradation when DB is down.
- Bound concurrent reconnect attempts with jitter and request queues.
- Monitor error budgets, p95/p99, and connection recovery post-switchover.

**ALB/ACK HA and RDS HA must be designed together.** Even with healthy backend pods, DB failover can still cause brief 500/503 responses during the switch.

## 8. Database Proxy and Persistent Connections: Helpful Within Limits

### 8.1. Why Use a Proxy?

**RDS for MySQL Database Proxy** is an intermediate layer with its own endpoint managing frontend client connections and backend DB connections. Depending on edition, engine/minor version, proxy type, and settings, it can offer **read/write splitting, connection pooling, and persistent connections** during primary/secondary switches.

~~~mermaid
flowchart TB
    API["Spring Boot app / HikariCP"] --> FRONT["RDS Database Proxy endpoint"]
    FRONT --> PROXY["Proxy frontend connection state"]
    PROXY --> PRIM["Primary RDS - RW"]
    PROXY --> READ["Read-only instances - RO"]
    PRIM --> STANDBY["HA standby - no app traffic"]
    PROXY -. "Backend reconnect on failover" .-> STANDBY
~~~

**A proxy is neither a database backup nor an HA standby.** It is a connectivity component with its own configuration/quotas/fees and must be benchmarked against your workload.

### 8.2. What Do Persistent Connections Preserve?

Per **Configure persistent connections (12/10/2026)** docs, when supported, the database proxy can **keep frontend connections to the app open** while tearing down backend connections to the old primary and re-establishing them to the new primary.

During a planned switchover:

1. The proxy briefly pauses certain new requests during the switch.
2. Rebinds backend connections to the new primary.
3. Restores supported session state elements.
4. Eligible client connections to the proxy can continue seamlessly.

However, **proxies cannot preserve every transaction and session**. Limitations include:

- **Uncommitted transactions:** may be aborted/rolled back.
- In-progress result sets not yet fully streamed to the client.
- Sessions using temporary tables or certain **`LOAD DATA`** / **`CHANGE USER`** operations.
- Binary log subscriptions or specialized session state.
- Functions/cached values like **`LAST_INSERT_ID()`, `ROW_COUNT()`** may not preserve expected state.

**Crucial:** during **unplanned failover**, the proxy cannot verify whether **write requests committed**, so persistent connections for **write requests are not guaranteed**. Eligible read requests may recover/reroute. **Idempotency and application error handling remain mandatory.**

### 8.3. General-Purpose Proxy vs Dedicated Proxy

Per 2026 MySQL docs:

| Database Proxy Type | Persistent Connections on Planned Switchover | On Unplanned Failover |
| --- | --- | --- |
| **General-purpose proxy** | Yes where engine/version supports | **No** same persistent failover guarantee |
| **Dedicated proxy** | Yes if eligible | Supports persistent connections in listed versions/editions |

Persistent connections across unplanned failover with dedicated proxy require **proxy version 2.9.1+** and eligible MySQL/edition/storage. Planned switchovers have broader support, yet still not every engine/version. **Do not assume Basic/General-purpose proxies carry Dedicated proxy guarantees.** Check **Database Proxy → Persistent Connection** in the console; if missing, your instance is ineligible.

### 8.4. Read/Write Splitting and Consistency

When **read/write splitting** is enabled, the proxy can route `SELECT`s to read-only instances:

- Read-after-write can return stale data if replicas lag.
- Multi-statement transactions usually pin to primary to protect consistency.
- During primary failover, read-only replicas can fall behind in replication.
- SQL using session variables, temporary tables, stored procedures, or locks can break naive read/write splitting.

For **order/checkout** pages, prioritize consistency on immediate post-write lookups. Do not send all `SELECT`s to read replicas merely because primary CPU is high; classify queries by **staleness tolerance**.

### 8.5. How to Evaluate Using a Proxy

1. Verify edition, engine version, proxy version/type, and available features.
2. Measure baseline with direct RDS endpoint: p95 latency, reconnect duration, SQL error counts.
3. Enable database proxy in the lab, switch to the **proxy endpoint**, and replay the same workload.
4. Rehearse planned switchover both idle and with in-flight transactions.
5. Measure failed read/write requests, transaction recovery, session state, and cost.
6. With dedicated proxy, test compatible workloads for **persistent failover** per docs—**never break the primary using unsupported methods**.
7. Adopt the proxy only if availability/read-scaling/capacity gains outweigh cost and complexity.

## 9. Evaluating RPO, RTO, and Data Loss Exposure

### 9.1. Two Distinct Objectives

- **Recovery Time Objective (RTO):** maximum acceptable duration to restore service after an outage.
- **Recovery Point Objective (RPO):** maximum acceptable data loss window measured backward from the failure point.

Example:

~~~text
12:00:00  Primary fails
11:59:58  Last transaction confirmed received by standby
12:00:15  RDS new primary operational
12:00:23  Spring Boot API reconnects and returns stable 200s

Observed DB promotion/recovery: ~15 seconds
Observed app recovery:         ~23 seconds
Potential last-write gap:       ~2 seconds
~~~

**These are hypothetical figures illustrating measurement**, not Alibaba Cloud RPO/RTO SLAs. Under healthy semi-sync, loss may be lower; when degraded to async or in severe outages, inspect commit timestamps and replication status.

### 9.2. Formula for Availability and Downtime

Measured availability over an observation period:

\[
\text{Availability (\%)} =
  \frac{T_{\text{total}}-T_{\text{unavailable}}}{T_{\text{total}}}\times100\%.
\]

For a 30-day month (**43,200 minutes**) with **20 minutes** total app downtime:

\[
\text{Observed availability} =
  \frac{43{,}200-20}{43{,}200}\times100\%
  \approx99.9537\%.
\]

This observed figure **does not directly equal the RDS SLA**, since it includes ALB, app, DNS, code bugs, maintenance, and SLA exclusions. When reporting real RTO/RPO, break down:

| Quantity | How to Measure |
| --- | --- |
| **Time to detect** | From failure occurrence until monitor/controller detects it |
| **Time to promote** | From detection until new primary is ready |
| **Time to reconnect** | From endpoint readiness until pool acquires healthy connections |
| **Application outage** | From first failed request until SLO stabilizes |
| **Last committed record observed** | Verify critical data after failover |
| **Actual RPO** | Gap relative to pre-incident business data state |

Crucially, **measure RPO by transaction outcome**, not just a “Failover completed” notice. Reconcile payments/orders around the switchover window via idempotency keys and transaction audits.

### 9.3. API SLO Can Differ from DB HA Switchover Time

RDS may promote in seconds while the web tier stays degraded longer due to:

- DNS/IP caching in JVM or network layers.
- Stale connections lingering in pools.
- Thousands of API workers reconnecting simultaneously, causing connection saturation.
- Retries lacking jitter triggering thundering herds.
- Bad readiness probes or unnecessary Pod restarts.
- Read replica lag causing inconsistent reads.
- Background queues backing up and cold caches.

**Design and measure SLOs from the end user's perspective** rather than looking only at the RDS console status.

### 9.4. When Is HA Alone Insufficient for RPO/RTO?

| Business Goal | Solution to Consider |
| --- | --- |
| Survive single DB node loss | RDS High-availability/Cluster Edition |
| Survive single AZ loss | **Multi-zone** RDS and multi-AZ app/ALB |
| Survive entire Region loss | Dedicated **cross-region DR**, supported backups/replication |
| Recover before accidental `DELETE`/`DROP` | PITR/log backups and restore drills |
| Prevent duplicate DB writes on reconnect | Idempotency/unique constraints/transaction recovery |
| Strict RPO = 0 for all transactions | Examine specialized durability/consensus architectures; do not infer from HA semi-sync |

## 10. Backups, PITR, and Cross-Region Disaster Recovery

### 10.1. Backups Differ from HA Standby

**HA secondary** receives primary changes nearly in real time to fail over rapidly on hardware failure. If the app accidentally runs:

~~~sql
-- DANGEROUS COMMAND; DO NOT RUN ON A REAL DB.
-- DELETE FROM orders;
~~~

that change **replicates to the standby**. You cannot “fail over to secondary” to recover deleted rows.

**Backups** preserve historical point-in-time copies. In RDS MySQL, **data backups** plus **log backups/binlogs** enable **point-in-time recovery (PITR)** to before a logical mistake within the retention window.

### 10.2. Data Backup, Log Backup, and PITR

| Mechanism | Recovery Scope | Requirements |
| --- | --- | --- |
| **Data backup** | Snapshot/backup set at creation time | Completed backup within retention |
| **Log backup** | Transactions/changes since backup | Unbroken log chain and base full backup |
| **Point-in-time recovery** | Restore to exact timestamp in valid window | Earlier full backup and continuous logs |
| **Cross-region backup** | Backup copy stored in another Region | Feature enabled, target Region and retention set |
| **DTS/DR replication** | Live sync to DB in another location | Multi-component setup, replication lag, separate cutover |

Per RDS MySQL **Configure a point-in-time recovery policy (08/06/2026)**, MySQL PITR offers a supported **Log Backup Retention Period** and manages backup dependencies within that window. Older/newer instances and Regions follow different feature rollout schedules; verify in the console.

**Never delete log backups** without knowing your RPO/retention impact. Disabling log backups generally limits recovery to discrete **data backup points**, losing arbitrary timestamps in between.

### 10.3. Procedure for Recovering Accidentally Deleted Data

Suppose an erroneous operation occurred at **15:02 UTC**:

1. Pinpoint the timestamp and **halt further edits/deletes** if possible.
2. Check retention and verify PITR covers **15:01:59 UTC**.
3. Restore to a **new/temporary/clone RDS instance** per engine/edition capability.
4. Use a read-only DB role to inspect records, schemas, and data before the error.
5. Migrate only the **affected tables/rows** back to production under data governance, avoiding overwriting valid transactions after 15:02.
6. Reconcile primary/foreign keys, ledgers/payments, and audit logs.
7. Write a postmortem and tighten `DELETE`/schema migration permissions.

**Never assume PITR restores directly over the live serving RDS primary.** Most restore workflows spin up a **new instance** to safeguard live data; copying back requires a dedicated procedure and incurs charges.

### 10.4. Multi-Zone HA and Cross-Region DR

~~~mermaid
flowchart TB
    subgraph R1["Region A: Production"]
      APP["ALB + ECS/ACK"]
      P["RDS Primary AZ A"]
      S["RDS Standby AZ B"]
      APP --> P
      P --> S
    end
    subgraph R2["Region B: Disaster Recovery"]
      APP2["Standby application stack"]
      DB2["RDS DR instance / restored DB"]
      APP2 --> DB2
    end
    P -. "DTS / DR data sync if supported" .-> DB2
    P -. "Cross-region backup" .-> B["Backup storage in Region B"]
    B -. "Restore" .-> DB2
~~~

Two common strategies:

**Cross-region backup:**

- RDS backups in Region A copy to Region B where supported.
- When Region A fails, provision/restore a new RDS in Region B.
- RTO can be longer because database restore and app startup are needed.
- Fits workloads tolerating data lag matching backup/retention schedules.

**Cross-region synchronization/DR:**

- Use **DTS** or DR/GAD features per RDS engine and edition to keep a target instance continuously synced.
- Shortens data-prep time, though **lag** still risks losing unreplicated recent writes.
- Activating DR may require DNS/endpoint switching and **fencing the old primary**; not automatic like local HA.
- Must design **failback** because Region B may hold new writes absent in Region A.

For RDS PostgreSQL, 2026 docs list specialized DR options including cross-Region deployments, with workflows and limits differing from MySQL. **Never apply MySQL console commands blindly to PostgreSQL/SQL Server.**

### 10.5. Hypothetical DR Timeline

~~~text
14:00  Region A outage begins
13:59  Last point replicated to Region B RDS DR
14:05  Incident commander confirms Region A status
14:15  Stop Region A writers (if reachable), verify consistency in B
14:25  Cut over API/ALB/DNS to Region B
14:30  Order creation flows resume in B

Potential RPO: ~1 minute if replica confirmed up to 13:59
Observed DR RTO: 30 minutes, including application cutover
~~~

This is a **hypothetical example**, not an RDS DR commitment. Failover/failback must enforce a **single-writer policy**, verifying RDS status, app health, RDS users/privileges, TLS, whitelists, backups, and linked OSS objects.

### 10.6. RTO/RPO and Backup Costs

Longer PITR windows, more frequent full backups, and cross-region backups raise **backup storage and data transfer charges**. RDS MySQL cross-region backup is typically **off by default**; enable it proactively to survive Region outages. Billing depends on storage, Region, and backup type—do not assume HA instance fees include free DR.

## 11. Networking, Identity, and Security When Primary Switches AZs

### 11.1. VPC Connectivity and Whitelists

A Spring Boot app inside a VPC needs:

- An **RDS internal endpoint** with VPC/network reachability.
- RDS **IP whitelist** or security group policy per product, permitting only ECS/ACK nodes/Pod CIDRs or authorized sources.
- Exact DB port (MySQL typically **3306**, PostgreSQL typically **5432**, SQL Server typically **1433**, unless customized).
- Routes, DNS, network ACLs, and outbound SGs from the workload to the endpoint.
- TLS when encrypted connections are required; CA chain and hostname verification.

**Never add `0.0.0.0/0` to the RDS whitelist** to fix reconnection issues, especially if a public endpoint exists. HA needs a valid network path to the **new primary**, not Internet-wide access.

### 11.2. Database Users, RAM Roles, and Applications

**RAM** governs who can act on **RDS resources/APIs** (create/modify/backup/switchover). **Database accounts** govern who can run `SELECT`/`INSERT`/`UPDATE`/`DELETE` inside the DB. An ECS instance RAM role does not become a database admin automatically.

| Identity | Recommended Rights | Should NOT Have |
| --- | --- | --- |
| **Shop API DB user** | `SELECT`/`INSERT`/`UPDATE` on required tables | `SUPER`, `DROP SCHEMA`, global admin |
| **Migration job** | Controlled DDL inside release windows | Auto-running on every API replica startup |
| **Read-only reporting account** | `SELECT` on required reporting schemas | `INSERT`/`DELETE` or unnecessary write rights |
| **Platform operator RAM role** | RDS read/monitor, manual switchover after approval | Unnecessary account-wide `FullAccess` |
| **Backup/DR automation role** | Scoped backup, restore, DR actions | Unauthorized backup/instance deletion |

Never hardcode DB passwords in source/manifests. Use **KMS Secrets Manager** or an enterprise-approved secrets solution, rotating safely alongside connection pools. **Rotating/changing passwords** can also cause new connection failures; distinguish auth failures from failover events.

### 11.3. TLS After Switchover

RDS keeps its logical endpoint, yet the app must still verify certificates. With Java JDBC:

- Use driver and RDS-compatible SSL/TLS settings.
- Verify CA trust/hostname, especially if endpoints change during cross-region DR.
- Never set **`trustServerCertificate=true`** or disable TLS verification just to bypass connect errors.
- Track certificate expiry/rotation and test before production deployment.

Changing endpoints, CA certificates, and switching primary simultaneously makes debugging very hard. Apply one change at a time with observability and rollback.

## 12. Monitoring HA and Operating Under Control

### 12.1. Monitor Both RDS and the Application

RDS Console, **CloudMonitor**, performance diagnostics, SQL Explorer/slow query logs, and **Service Availability → Primary/Secondary Switching Logs** provide distinct perspectives. **Never rely solely on `Running` status**: RDS may be `Running` while the app is disconnected by pool or whitelist issues, or SQL latency is severely degraded.

| Signal | Where to Observe | Question |
| --- | --- | --- |
| **Primary/secondary role and AZ** | RDS Basic Information / Service Availability | Which AZ holds primary; is standby healthy? |
| **Switchover event/log/time** | Primary/Secondary Switching Logs | Did a switch happen, why, and how long? |
| **Data replication mode** | Service Availability | Is semi-sync, async, or another mode actually active? |
| **CPU utilization** | RDS monitoring / CloudMonitor | Is DB CPU saturated? |
| **Active/current connections** | RDS metrics, DB monitoring | Reconnect storm or pool leak? |
| **Disk usage/IOPS/IO latency** | RDS storage metrics | I/O bottleneck or disk full? |
| **QPS/TPS and slow SQL** | Performance monitoring/SQL diagnostics | Slow due to queries, locks, or failover? |
| **InnoDB lock/deadlock metrics** | MySQL monitoring | Transaction contention? |
| **Read-only instance replication delay** | RDS metrics | Is the reporting/read path serving stale data? |
| **HTTP 5xx, p95/p99** | ALB/SLS/APM | How long did users experience errors? |
| **Hikari active/idle/pending connections** | Spring Boot Actuator/Micrometer | Pool exhausted or failing to recreate connections? |
| **Timeout/retry/idempotency outcomes** | App logs/RDS audit | Any duplicate orders or ambiguous transactions? |
| **Backup/PITR availability** | Backup and Restoration | Is recovery data available for logical errors? |

In multi-Region setups, add **DR replication delay, last committed watermark, cross-region backup age**, and standby app health. Never mix HA standby metrics with read-only instance delay.

### 12.2. Suggested Alert Chain

| Alert | Example Priority | Action |
| --- | --- | --- |
| **RDS switchover event** | Notice/Incident depending on timing | Check cause, API errors, RDS endpoint |
| **Rapid rise in DB connectivity errors** | High | Check RDS HA, whitelist, pool, DNS |
| **Prolonged Hikari pending connections** | High | Check connection storm, DB CPU/QPS |
| **RDS storage nearly full** | High | Expand capacity, purge data per policy |
| **Read replica lag exceeds SLO** | Medium/High | Route critical reads to primary |
| **API 5xx > error budget** | High | Incident + rollback/retry policy |
| **No valid backup/PITR** | Critical for vital DBs | Freeze risky changes, restore backup policy |
| **Cross-region DR lag exceeds RPO** | High/Critical | Investigate replication and assess failover readiness |

Thresholds **must be tuned to SLOs, workloads, engines, and baselines**—no single CPU/QPS threshold fits all instances.

### 12.3. RDS Maintenance Window

Alibaba Cloud RDS performs periodic maintenance for stability. Per **Set a maintenance window (21/06/2026)** docs, the default maintenance window is listed as **02:00–06:00** in the interface under its time rules; operators must confirm the **timezone shown in the console** before scheduling with teams in Vietnam.

Within a maintenance window, **one or two switchovers** can occur depending on the change. Pick low-traffic hours, yet never assume maintenance will have zero app impact:

1. Pick a maintenance window matching user traffic patterns.
2. Ensure alerts route to the right account contacts/on-call rotation.
3. Measure health checks, connection retries, and API metrics across the window.
4. Avoid scheduling large schema migrations or major app deploys during the window.
5. Keep app rollback or non-critical traffic shedding ready.

### 12.4. Standby Failure Can Still Impact Primary

Per **RDS MySQL High-availability Edition (27/10/2026)**, when the secondary fails, RDS may take a fresh backup from the primary to rebuild the standby. During one backup phase, the system may apply **`FTWRL` (`FLUSH TABLES WITH READ LOCK`)** on the primary briefly—typically **no more than 5 seconds** per docs—making the primary temporarily read-only.

This explains a subtle scenario: **no full switchover occurred**, yet the app logged brief write failures or latency spikes while RDS rebuilt the secondary. Never treat every write timeout as proof of a primary role change; inspect events, backups, and HA topology.

### 12.5. Post-Automatic-Failover Runbook

1. Confirm the **automatic failover** event in RDS and its exact timestamps.
2. Record **old/new primary AZ**, standby/rebuild status, and replication mode.
3. Confirm the **RDS endpoint is unchanged** and the app uses the endpoint rather than an old IP.
4. Verify HikariCP created fresh connections, error rates dropped, and backend readiness recovered.
5. Run a **non-destructive read/write test** or idempotent transaction on a lab DB/dedicated schema.
6. Reconcile transactions from just before the failure: orders/payments/invoices via idempotency keys.
7. Check read-only instance lag and temporarily route critical reads to primary if needed.
8. Confirm PITR/backups and HA standby are healthy; if failover reduced redundancy, monitor the rebuild.
9. Record the incident timeline, **actual application outage**, count of reconciled transactions, and root cause.
10. Do not trigger extra promotions/migrations once stable without an approved plan.

## 13. Diagnosing App Failures After HA Has Switched

### 13.1. Symptom Matrix

| Symptom | Possible Cause | First Check |
| --- | --- | --- |
| RDS status Running, API still hits Connection reset | Pool retains stale sockets | JDBC errors, Hikari metrics, test fresh connection |
| DB endpoint unchanged, yet connections fail | Underlying IP changed, DNS cache or network | Resolve endpoint, check IP cache, SG/whitelist |
| RDS Basic has no switch button | No standby exists | Verify edition; stop looking for a hidden API |
| Primary/secondary switch rejected | Ineligible instance status/edition/permissions | Service Availability, RAM role, state |
| Switchover takes longer than expected | Severe failure or backlog/recovery | Events/logs and Alibaba Cloud Support if needed |
| `SELECT` returns stale data after failover | Read replica lag or proxy routing | Read primary, check replication delay |
| Hikari pending connections spike | Undersized pool, DB slots full, reconnect storm | Pool metrics, RDS connection count |
| MySQL Too many connections | Too many pods/instances × pool size | Limit pools, HPA, FC instances |
| 60s SQL timeout after DB recovers | Stale socket/read timeout | JDBC `socketTimeout`, validation, retry budget |
| API returns 500 duplicate key on retry | Previous request may have committed | Query idempotency key, return existing result |
| Double charge after failover | Non-idempotent payment side effect | Payment provider reconciliation, outbox/saga |
| Database Proxy still drops write requests | Unplanned failover does not guarantee writes | Check proxy limits, transaction logic |
| RDS Running yet CPU 100% | Slow SQL, lock contention, thundering herd | SQL diagnostics, traffic protection |
| Inserts blocked briefly when secondary fails | Standby backup/rebuild, brief `FTWRL` | RDS HA/backup events |
| TLS handshake error after DR | Wrong hostname/CA/Region B endpoint | Cert trust, DNS, JDBC `sslMode` |
| PITR cannot select desired timestamp | Log backup off or insufficient retention | Backup/PITR policy, backup chain |
| Entire Region lost despite multi-zone | Primary and standby still in same Region | Trigger cross-region DR plan |
| Manual failover not yet confirmed | Task still Running or logs delayed | Watch Service Availability, do not repeat command |

### 13.2. Layered Troubleshooting Workflow

~~~mermaid
flowchart TD
    START["Spring Boot /orders DB error"] --> N{"DNS + VPC network to RDS OK?"}
    N -- "No" --> NET["Endpoint, SG/whitelist, VPC, DNS"]
    N -- "Yes" --> R{"RDS instance / HA status OK?"}
    R -- "No" --> HA["Service Availability / switchover logs"]
    R -- "Yes" --> C{"JDBC/Hikari can open new connection?"}
    C -- "No" --> POOL["Pool, stale socket, TLS, DB connections"]
    C -- "Yes" --> SQL{"SQL and transaction logic OK?"}
    SQL -- "No" --> TX["Deadlock, COMMIT ambiguity, retries"]
    SQL -- "Yes" --> SLO["Analyze SQL latency, downstream, and app SLO"]
~~~

**Never “fix” errors with risky security changes**, such as opening a public RDS endpoint/Internet-wide whitelist or disabling TLS just to test. Troubleshoot step by step with logs and authorized lab users.

### 13.3. Read-Only Diagnostic Commands

On an authorized Linux/ECS host:

~~~bash
# Never use hardcoded IPs; take endpoint from RDS console.
getent hosts rm-example123.mysql.rds.aliyuncs.com
nc -vz rm-example123.mysql.rds.aliyuncs.com 3306
date -u
~~~

In lab MySQL with an authorized read-only account:

~~~sql
SELECT NOW() AS server_time, @@hostname AS db_host, @@version AS engine_version;
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL VARIABLES LIKE 'read_only';
~~~

**Do not assume `@@hostname` or `server_id` is a stable API identifier across switchovers.** They only help compare backends before/after per engine mechanics. Checking **`read_only`** is also not the sole proof of role: engines, grants, super privileges, and managed failovers have distinct semantics; prioritize **Service Availability/instance topology**.

### 13.4. Distinguishing 3 Common DB Error Classes

**Connection error:** inability to establish/maintain TCP or authenticate; usually related to failover, network, DNS, TLS, limits, or credentials.

**SQL execution error:** DB receives the request but SQL fails—e.g., deadlock, duplicate key, permission, syntax; some are retryable, others are not.

**Slow query/lock wait:** DB responds slowly due to indexes, I/O, transaction contention, or locks; HA cannot tune slow queries.

Each group requires different fixes. Always log **SQLSTATE/vendor code**, `requestId`, duration, and DB instance/transaction correlation when possible, while **never logging raw SQL containing PII/passwords/payment data**.

## 14. Real-World Scenario: E-Commerce During a Flash Sale

### 14.1. Proposed Architecture

A Spring Boot application handles **catalog reads, order checkout, and payment webhooks**.

~~~mermaid
flowchart TB
    USER["Client"] --> ALB["ALB HTTPS"]
    ALB --> API1["Shop API AZ A"]
    ALB --> API2["Shop API AZ B"]
    API1 --> DB["RDS MySQL internal endpoint"]
    API2 --> DB
    DB --> P["Primary AZ A"]
    P --> S["Secondary AZ B"]
    P --> RO["Read-only instance for catalog/reports"]
    API1 --> OSS["OSS product images"]
    API2 --> OSS
    MON["CloudMonitor / SLS / Application metrics"] -. "Monitor" .-> DB
    BACKUP["RDS backup + PITR / Cross-region DR"] -. "Recover" .-> DB
~~~

**Orders/checkout** require transactional consistency and idempotency. **Catalog** tolerates brief staleness and can use a read-only instance or cache. **Payment webhooks** must verify signatures, process idempotently, and reconcile across DB failovers.

### 14.2. Incident Timeline Under High Traffic

~~~text
10:00:00  API handles 1,000 requests/s
10:00:03  RDS primary AZ A becomes unavailable
10:00:06  API connection errors spike
10:00:15  HA promotes secondary AZ B to primary
10:00:19  App pools reconnect, new requests begin succeeding
10:00:26  Retry backlog drains, API p95 returns to baseline
~~~

All timestamps are **purely hypothetical**. Under high load and many API replicas, a reconnect storm can last longer. Implement:

- Rate limiting and circuit breakers at the API.
- Bounded retries with **exponential backoff/jitter**.
- HikariCP max pool size sized to total API replicas.
- Idempotency to avoid duplicate orders/charges.
- Monitoring separating DB recovery from application recovery.
- Outbox/queues to isolate external side effects during errors.

### 14.3. Why HA Alone Is Insufficient During Sales

HA can restore a primary, yet if all APIs slam the new primary with simultaneous SQL retries, the DB can instantly hit max connections/CPU and destabilize again. Safeguards:

| Measure | Goal |
| --- | --- |
| **Max pool size × API replicas** | Keep total DB connections under budget |
| **Backoff with jitter** | Prevent simultaneous reconnect/retry storms |
| **Idempotency key** | Prevent duplicate orders/payments |
| **Read/write separation** | Offload non-critical reads from primary |
| **Query optimization** | Avoid lock contention and full table scans |
| **Queue non-sync tasks** | Do not block users on multi-step external calls |
| **Graceful degradation** | Keep catalog available in degraded mode if checkout pauses |
| **Traffic shaping** | Smooth traffic surge once backend recovers |

## 15. Costs and Architectural Trade-offs

### 15.1. Counting HA in Total System Cost

RDS edition/disk/instance class/backup policies all affect billing:

| Item | When Incurred | Notes |
| --- | --- | --- |
| **RDS HA instance** | Compute/storage by class and Region | Standby resources are bundled per edition model; price differs from Basic |
| **Multi-zone deployment** | Placing primary/standby in two AZs | Per product docs there may be no extra surcharge for multi-zone; verify current pricing |
| **Cluster/read-only instances** | When read scaling is needed | Adds node/compute/storage per engine |
| **Database Proxy** | Dedicated capacity/proxy by type | General-purpose may be free conditionally; dedicated incurs fees |
| **Backup storage** | Exceeding free quota/long retention | Longer PITR retains more full/log backups |
| **Cross-region backup/DR** | Copies in another Region, DTS/DR solution | Storage, replication, network transfer, and target instance |
| **CloudMonitor/SLS** | Logs, query analysis, retention | Avoid unbounded logging of sensitive data |
| **Multi-AZ App HA** | ECS/ACK/ALB/network | Database HA does not include app-tier costs |

**Never hardcode unit prices in a long-lived lesson.** Alibaba Cloud pricing varies by Region, engine, storage type, subscription, and discounts. Calculate total cost from real configs and enforce owner/budget alerts.

### 15.2. Illustrative Calculation

Suppose:

- Basic Edition: **$C_{\text{basic}}$**/month.
- High-availability Edition: **$C_{\text{ha}}$**/month.
- Read-only instance: **$C_{\text{ro}}$**/month.
- Database Proxy: **$C_{\text{proxy}}$**/month.
- Additional backup: **$C_{\text{backup}}$**/month.
- Cross-region DR: **$C_{\text{dr}}$**/month.

Cost model:

\[
C_{\text{total}} = C_{\text{ha}} + C_{\text{ro}} + C_{\text{proxy}}
 + C_{\text{backup}} + C_{\text{dr}}
 + C_{\text{app HA/monitoring}}.
\]

This is an illustrative expression, not an official tariff. If order RTO/RPO cannot tolerate hours of downtime, compare the delta between **$C_{\text{basic}}$ and $C_{\text{ha}}$** against **business revenue lost during DB downtime**, not just raw server prices.

### 15.3. Avoiding Unnecessary Spend

1. Choose **High-availability Edition** when HA is needed; do not add multiple read-only instances without read load.
2. Use **multi-zone** when AZ fault tolerance is required and supported by feature/Region.
3. Provision cross-region RDS DR only when RPO/RTO genuinely demands it; avoid paying for hot standby on easily rebuilt environments.
4. Set backup retention from compliance and restore tests—neither overly long nor dangerously short.
5. Enable database proxy only with clear benefits and understanding of proxy-type fees.
6. Size instance classes from CPU/connection/IOPS baselines; scale up on evidence, never mistaking HA for throughput.
7. Enforce resource groups/owner/project/costcenter tags and billing alerts.

## 16. Lab Exercise: Rehearsing Primary/Secondary Switchover and Measuring App Recovery

### 16.1. Context and Scope

An e-commerce team runs **orders-api** on Spring Boot across two ECS instances or two ACK Pods in two AZs backed by **RDS for MySQL High-availability Edition**. The app writes orders to **`orders_lab`** with endpoints:

~~~text
GET  /health/ready
GET  /orders/{orderId}
POST /orders  (Idempotency-Key request header)
~~~

Requirements:

- **HA topology:** primary and standby in different AZs within the same Region where supported.
- **RDS endpoint:** internal connection string only, no hardcoded IPs.
- **Database correctness:** retries must not create duplicate orders, payments, or invoices.
- **Target API RTO:** e.g., **60 seconds** (lab target only).
- **RPO:** verify all acknowledged orders exist after the drill; do not assume zero blindly.
- **Observability:** capture `requestId`, transaction/idempotency key, `SQLSTATE`, p95, pool state, switchover logs.
- **Safety:** never stop production nodes/hosts/networks; use only **service-supported manual switchover** on an approved lab RDS.

If you lack lab access or budget, complete the exercise via **diagrams, SQL/pseudocode, expected measurement tables, and runbooks**. Executing a live switchover is not mandatory to achieve the learning goals.

### 16.2. Task A – Verify Topology and Edition

In the RDS Console:

1. Record **Region**, **instance ID**, and database engine/version.
2. Confirm **Type and Edition** is High-availability Edition; if Basic, **do not attempt switchover**.
3. Under **Service Availability**, record primary/secondary AZs and replication mode.
4. Inspect **instance internal endpoint** and port.
5. Verify automatic failover is Enabled per policy.
6. Verify backups and PITR under **Backup and Restoration**.
7. Check RAM permissions for manual switchover, maintenance schedule, and owner.

Fill in the table:

| Field | Value to Record |
| --- | --- |
| RDS instance / Region | From console |
| Engine / major/minor version | From console |
| Edition | Basic/High-availability/Cluster |
| Primary AZ / Secondary AZ | A/B |
| Replication mode | Semi-sync/Async/... |
| Endpoint/port | DNS name, never copy passwords |
| Backup/PITR window | Valid restore range |
| Switchover permission | Authorized RAM role |
| App deployment | Replica count, AZs, Service |
| DB pool size | Hikari `maxPoolSize` × replicas |

### 16.3. Task B – Verify Application Before Failover

Spring Boot must have:

- An **`Idempotency-Key`** or unique business key per request.
- Clear transaction boundaries, DB unique constraints, and bounded retries with backoff.
- HikariCP metrics tracking **active, idle, and pending connections**.
- Health endpoints that do not restart Pods unnecessarily on brief DB blips.
- Per-hop timeouts and DLQs if workflows emit async events.

In lab MySQL:

~~~sql
CREATE TABLE orders_lab (
  order_id BIGINT PRIMARY KEY AUTO_INCREMENT,
  idempotency_key VARCHAR(100) NOT NULL,
  customer_id BIGINT NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  status VARCHAR(30) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_orders_lab_idempotency (idempotency_key)
);

-- Run using a lab account; never use real payment data.
INSERT INTO orders_lab (idempotency_key, customer_id, amount, status)
VALUES ('LAB-ORDER-001', 101, 250000.00, 'CREATED');

SELECT order_id, idempotency_key, amount, status
FROM orders_lab
WHERE idempotency_key = 'LAB-ORDER-001';
~~~

On a second request with **`LAB-ORDER-001`**, the API should return the existing order/idempotent response per policy without inserting a second row. You can use **`INSERT ... ON DUPLICATE KEY`** or equivalent, provided you validate payload/tenant consistency: **the same key with a different payload** must never silently succeed as the same request.

### 16.4. Task C – Collect Baseline

For at least a few minutes before the drill:

1. Send authorized low-rate, steady **read** traffic.
2. Send **several `POST`s** with unique idempotency keys.
3. Record response times, statuses, and request IDs.
4. Record Hikari active/idle/pending and RDS connections.
5. Record p50/p95/p99 SQL and API latency, 5xx counts, and connection errors.
6. Snapshot RDS **primary AZ / secondary AZ**, replication mode, and backup readiness.

Template table:

| Metric | Before Failover | During Failover | After Failover |
| --- | --- | --- | --- |
| HTTP success rate | Fill in | Fill in | Fill in |
| HTTP 5xx/timeout | Fill in | Fill in | Fill in |
| API p95 latency | Fill in | Fill in | Fill in |
| JDBC connection errors | Fill in | Fill in | Fill in |
| Hikari active/pending | Fill in | Fill in | Fill in |
| RDS active connections | Fill in | Fill in | Fill in |
| Database primary AZ | Fill in | Fill in | Fill in |
| Last valid order ID | Fill in | Fill in | Fill in |
| SQL `read_only` flag | If checked | If checked | If checked |

Different metrics must use synchronized clocks or unified timestamps to build an accurate timeline. Across multiple ECS/Pods, NTP sync aids log correlation, though it does not replace distributed tracing.

### 16.5. Task D – Safe Manual Switchover

**Execute only when authorized and on a lab instance.** Never alter host states directly, kill the RDS daemon, or run destructive infrastructure chaos.

1. Confirm app health, backups ready, and owner/on-call observing.
2. In the console, navigate to **Service Availability → Switch Primary/Secondary Instance**.
3. Read the interruption warning and choose timing per change plan.
4. Confirm **exact lab instance** and trigger.
5. Watch **Primary/Secondary Switching Logs** and instance status.
6. Do not make further config edits or trigger a second switchover while unstable.
7. Log when requests begin failing, when the new primary serves, and when HTTP/API stabilizes.
8. Verify primary/secondary AZs swapped while the DB endpoint **kept the same DNS name**.

**Stop criteria:** unexpected data loss, 5xx failing to drop within the window, DB failing to recover, duplicate orders created, or pool/proxy stuck reconnecting. Halt load tests, protect data, and follow incident/support runbooks.

### 16.6. Task E – Measure Exact Results

Post-switchover:

- Use the **RDS console** to confirm primary/secondary roles and instance state.
- Use **fresh JDBC connections** to confirm lab `SELECT`/`INSERT` work.
- Confirm **HikariCP pending** returns to baseline with no lingering stale sockets.
- Replay a `POST` with an **old idempotency key**, confirming no duplicate order is created.
- Reconcile every request acknowledged as successful before failover against DB rows.
- Document failed requests needing client retry or reconciliation—never mask errors.
- Compare measured RTO/RPO against targets and explain any gap.

Hypothetical data example:

| Milestone | Timestamp |
| --- | --- |
| Manual switchover started | 11:00:00 |
| First HTTP database errors | 11:00:01 |
| RDS event completed | 11:00:12 |
| Fresh JDBC connection succeeded | 11:00:15 |
| HTTP API stabilized | 11:00:19 |
| Transactions needing reconciliation | 2 requests with ambiguous COMMIT outcome |

Calculate **application-observed outage** as roughly **18 seconds** (11:00:01→11:00:19), rather than quoting RDS event completion as full-system RTO. **The two transactions needing reconciliation** must be verified by idempotency key—never assume them failed or succeeded unchecked.

### 16.7. Task F – Compare Direct Endpoint and Database Proxy

Where supported by instance and approved:

1. Run the lab against the RDS **direct internal endpoint**.
2. Enable a supported **database proxy** type/version on the lab instance.
3. Switch the app to the **proxy endpoint** via managed secrets/config.
4. Repeat the planned switchover per approved procedure.
5. Measure connection resets, p95, successful read requests, and ambiguous write requests.
6. Check whether sessions used temporary tables, large result sets, or active transactions.
7. Weigh proxy cost against real gains; note whether the proxy is **general-purpose** or **dedicated**.

**Do not expect the proxy to preserve write transactions across unplanned failover.** Even when persistent connections remain active, if `COMMIT` outcome is ambiguous, the app must still apply idempotency/reconciliation.

### 16.8. Task G – Paper Drill: Accidental Deletion and PITR

An operator accidentally deletes lab orders at **15:02**. Describe:

1. Why can't the HA secondary restore the “pre-`DELETE` version”?
2. Does the backup/PITR policy retain full backups and logs prior to 15:02?
3. Which instance and timestamp (e.g., **15:01:59**) will you restore to?
4. How do you copy back only lost data without overwriting orders created after 15:02?
5. If the whole Region fails, are intra-Region backups enough?
6. Which Region needs cross-region backup/DTS/DR?

If using a live lab, only test **restoring dummy data into a new instance** when authorized—never drop a production schema to “test”.

### 16.9. Task H – Cost Estimation

Compare:

| Architecture | Fault Tolerance | Costs to Budget |
| --- | --- | --- |
| RDS Basic + multi-AZ app | DB remains a single point of failure | Basic DB + app HA |
| RDS single-zone HA + multi-AZ app | Node failover, vulnerable to full AZ outage | RDS HA + app HA |
| RDS multi-zone HA + multi-AZ app | Better node/AZ protection | RDS HA + app HA, networking |
| RDS Cluster + read scaling | HA and read capacity per engine | Extra nodes/read capacity/proxy |
| RDS multi-zone HA + cross-region backup | Off-Region backup copy | RDS HA + backup storage/transfer |
| RDS HA + DR instance in another Region | Potentially better RPO/RTO if synced properly | RDS HA + DR compute/storage/network |

Base conclusions on **actual pricing and quotas** in your account's Region—never treat estimates as official tariffs.

### Completion Criteria

Learners submit:

- Diagram of primary/secondary/RDS endpoint and full API/ALB/VPC stack.
- Table of edition, replication mode, AZs, backup/PITR, and permission scopes.
- HikariCP/timeout configurations and idempotency strategy.
- Manual switchover test results or plan with timeline.
- Measured **actual API downtime** and before/after transaction reconciliation.
- Table of connection errors, read replica lag, RTO/RPO, and mitigations.
- Analysis of Database Proxy, PITR/DR, and costs.
- Rollback/reconciliation runbook, accountable owners, and explicit note of anything **not yet tested**.

## 17. Architecture Decision Table

| Requirement | Start With | Do Not Expect |
| --- | --- | --- |
| Small website for learning | RDS Basic with backups | Automatic primary/standby failover |
| Production OLTP requiring HA | RDS High-availability multi-zone | Absolute 0-second downtime |
| Increase read capacity | Read-only instance/Cluster Edition | HA standby to serve app `SELECT`s |
| Survive entire AZ outage | Multi-AZ DB and app | Adding ALB alone to suffice |
| Survive entire Region outage | Cross-region DR/backups | Intra-Region multi-zone |
| Reduce connection errors on planned switchover | Hikari reconnect, suitable proxy | Proxy preserving every transaction |
| Protect against accidental `DELETE`/`DROP` | Backups, PITR, least privilege | HA replication keeping old data |
| Protect payments/orders on retry | Unique keys, idempotency, outbox | Blindly retrying `INSERT` to be safe |
| High RDS CPU | SQL tuning, indexes, capacity/read scaling | Swapping secondary to primary to fix bad queries |
| App still failing while RDS Running | Pool/DNS/driver/backend metrics | Unchanged endpoint meaning old sockets still work |
| Budget protection | Measure HA/backup/DR/proxy fees | Free hot DR bundled with RDS HA |

## 18. Self-Check Questions

**1. How many nodes does ApsaraDB RDS High-availability Edition have, and which serves the application?**

Typical topology is **one primary and one standby**. The app accesses the primary; the standby is for failover and does not directly take application SQL traffic.

**2. Can RDS Basic Edition perform manual primary/secondary switchover?**

Not via HA mechanisms, because Basic has no secondary node. You must select a supported edition.

**3. Is the High-availability Edition secondary a read-only instance for running reports?**

No. The HA secondary cannot be accessed directly by apps; read-only instances are separate resources, or readable secondaries can be used in Cluster Edition depending on engine.

**4. Can a multi-zone primary/secondary pair survive losing an entire Region?**

No. Both remain in the same Region; cross-region DR/backups and standby app infrastructure are required.

**5. How does Multi-zone differ from Single-zone High-availability?**

Multi-zone places primary and standby in two different AZs within the same Region, reducing full-AZ outage risk. Single-zone HA protects against node failures but shares AZ risk.

**6. Why doesn't semi-synchronous replication guarantee RPO = 0 in all situations?**

The standby acknowledges log receipt without necessarily completing replay; if standby or network fails, RDS MySQL can degrade to asynchronous. Durability depends on failure timing and replication state.

**7. If the primary fails, must the application change the RDS instance endpoint?**

During primary/secondary switchover of the same RDS instance, **the endpoint stays the same**. However, the underlying IP may change and old JDBC connections can reset.

**8. Why does HikariCP still need reconnect logic if RDS fails over automatically?**

Sockets to the old primary break; the pool must detect/evict stale connections and open fresh ones, while in-flight transactions require separate handling.

**9. What is the 15-second figure in RDS MySQL documentation?**

A **typical** primary/secondary switchover interruption duration—not an absolute upper bound or guarantee that web apps always recover in 15 seconds.

**10. `COMMIT` sent, then connection resets before response: can you immediately retry `INSERT`?**

No. `COMMIT` may have succeeded; use an **idempotency key/unique constraint**, reconnect, and query state before re-executing.

**11. Do Database Proxy persistent connections protect every SQL write across unplanned failover?**

No. The proxy cannot be sure whether a write succeeded; in-flight transactions and certain session features cannot survive. The app must still handle business errors.

**12. Do General-purpose proxy and Dedicated proxy support persistent failover identically?**

No. Per current MySQL docs, only Dedicated proxy meeting engine/version prerequisites supports persistent connections across unplanned failover; General-purpose primarily covers planned switchovers.

**13. Why can an application stay degraded longer than RDS HA downtime?**

Due to DNS caching, stale sockets, connection pool validation, connection storms, bad retries, readiness probes, or read replica lag.

**14. If a table is accidentally dropped, can you switch to the HA standby to retrieve old data?**

No. The bad change replicates. Use **PITR/backups**, restore into a separate instance, and recover selectively.

**15. What is needed for PITR to a timestamp between two full backups?**

A valid base full backup and an unbroken chain of **transaction log/binlog backups** covering the target timestamp, per engine/feature capabilities.

**16. How do RTO and RPO differ?**

RTO is acceptable service recovery time; RPO is acceptable data loss measured in time. Fast failover alone does not guarantee zero RPO.

**17. Why might a read-only instance return stale data after switchover?**

Replication to read-only replicas can pause/rebuild after a primary role change and build lag; queries needing fresh data must route to primary or check a watermark.

**18. With 20 API pods each having Hikari `maxPoolSize=20`, what is the potential DB connection count?**

Roughly **400 connections** from the API pool alone, excluding monitoring, background tasks, or other apps. This is an upper bound, not necessarily active at all times.

**19. Why shouldn't every Pod's liveness probe depend directly on RDS?**

A brief DB blip could restart all Pods, causing a reconnect storm and extending app downtime. Liveness should check process health; readiness checks serving ability.

**20. If primary is in AZ A and standby in AZ B, should all API instances sit only in AZ A?**

No, if aiming for AZ fault tolerance. Losing AZ A would still take the API down even if the DB fails over to AZ B.

**21. Are default intra-Region backups enough for full-Region DR?**

Never assume so. Enable cross-region backups or compatible DR replication and rehearse recovery in the second Region.

**22. Why record both RDS Switching Logs and HTTP 5xx?**

Switching Logs measure DB-layer HA events; HTTP 5xx/p95 reflect real user impact. The two durations often differ.

**23. Should automatic switchover be disabled permanently to avoid 15-second interruptions?**

No. Disabling auto-failover turns primary failures into much longer outages; use only very briefly in approved special events and re-enable afterward.

**24. Does RDS HA increase CPU or IOPS for queries on the primary?**

Not directly. Tune queries/indexes/instance class, add read scaling, or partition workloads.

**25. After failing back from Region B to Region A, what is most critical?**

Ensure only **one valid writer** exists, reconcile transactions created in B, sync data back to A, and verify before shifting traffic. Never let two primaries write the same dataset concurrently.

## 19. Key Terms to Remember

| Term | Definition |
| --- | --- |
| **ApsaraDB RDS** | Managed relational database service on Alibaba Cloud |
| **High Availability (HA)** | Design reducing downtime when a component fails |
| **Basic Edition** | RDS edition with a single primary, no HA standby |
| **High-availability Edition** | RDS edition with primary and standby supporting automatic switchover |
| **Cluster Edition** | Edition with primary/secondaries cluster and read scalability per engine |
| **Primary** | Main node handling application reads/writes |
| **Secondary/Standby** | Failover backup node for the primary in HA |
| **Read-only Instance** | Instance serving reads, distinct from HA standby |
| **Availability Zone (AZ)** | Isolated infrastructure fault domain within a Region |
| **Multi-zone** | Primary and standby placed in different AZs in the same Region |
| **Automatic Failover** | Automated primary promotion when RDS detects eligible failures |
| **Manual Switchover** | Administrator-initiated swap of primary/secondary roles |
| **Promotion** | Elevating a standby to become primary |
| **Endpoint** | Logical DNS name/port apps use to connect to RDS |
| **Semi-synchronous replication** | Primary waits for standby acknowledgment of log receipt per mode semantics |
| **Asynchronous replication** | Primary returns commit before waiting on standby |
| **MGR** | MySQL Group Replication, consensus-based node group per edition |
| **Replication lag** | Data propagation delay from primary to replica |
| **Database Proxy** | Intermediate connectivity/read-write routing layer between app and RDS |
| **Persistent Connection** | Proxy feature keeping client connections open across eligible switchovers |
| **JDBC** | Java Database Connectivity API |
| **HikariCP** | Connection pool commonly used in Spring Boot |
| **Stale Connection** | Broken TCP connection not yet detected by pool/app |
| **SQLSTATE** | SQL error class code aiding retry classification |
| **Idempotency Key** | Key allowing safe request retries without duplicate side effects |
| **Ambiguous Commit** | `COMMIT` may have succeeded while caller lost the response |
| **RTO** | Recovery Time Objective, acceptable recovery duration |
| **RPO** | Recovery Point Objective, acceptable data loss window |
| **PITR** | Point-in-Time Recovery, restoring to a specific historical timestamp |
| **Binlog/Log Backup** | Transaction logs used for replication and PITR per engine |
| **DTS** | Data Transmission Service, data synchronization/migration |
| **Cross-region DR** | Continuity plan when an entire Region goes down |
| **Read-after-write consistency** | Ability to immediately read newly written data; replica lag can violate it |
| **Split-brain** | Two nodes accepting writes simultaneously when only one primary should exist |
| **Circuit Breaker/Backoff** | Mechanisms limiting requests/retries when dependencies fail |
| **CloudMonitor** | Alibaba Cloud metrics/alerting service |
| **SLS** | Simple Log Service, log storage/querying |
| **FTWRL** | MySQL `FLUSH TABLES WITH READ LOCK`, brief write lock |
| **Maintenance Window** | Scheduled time slot for RDS maintenance |

## Official Reference Documentation

The following **Alibaba Cloud Documentation Center** sources reflect updates **through 11/2026**. Limits, menus, editions, pricing, and features vary by **Region, engine version, minor version, and disk type**. Always verify directly on your instance's console before production changes.

1. [RDS MySQL – High-availability Edition: topology, standby, and replication](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition).
2. [RDS MySQL – Basic, High-availability, and Cluster Editions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/product-editions).
3. [RDS MySQL – Manage primary/secondary switchover](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/switch-workloads-over-between-primary-and-secondary-apsaradb-rds-for-mysql-instances).
4. [RDS MySQL – Reasons for primary/secondary switchovers](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/reasons-for-primary-or-secondary-switchovers).
5. [RDS MySQL – Query and change data replication mode](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/change-the-data-replication-mode-of-an-apsaradb-rds-for-mysql-instance).
6. [RDS MySQL – View/change internal and public endpoints](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/view-and-change-the-internal-and-public-endpoints-and-port-numbers-of-an-apsaradb-rds-for-mysql-instance).
7. [RDS MySQL – High availability architecture guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/build-a-high-availability-architecture).
8. [RDS MySQL – Multi-zone and instance disaster recovery](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery).
9. [RDS MySQL – Configure persistent connections in database proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-persistent-connection-feature).
10. [RDS MySQL – Dedicated proxy and unplanned failover](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/the-dedicated-database-proxy-supports-persistent-connections-during-a-passive-primary-secondary-switchover).
11. [RDS MySQL – Enable and configure database proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/enable-and-configure-the-dedicated-proxy-feature-for-an-apsaradb-rds-for-mysql-instance).
12. [RDS MySQL – Set maintenance window](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-the-maintenance-window-of-an-apsaradb-rds-for-mysql-instance).
13. [RDS MySQL – Backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide).
14. [RDS MySQL – Automatic/manual full backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup).
15. [RDS MySQL – Point-in-time recovery policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection).
16. [RDS MySQL – Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance).
17. [RDS MySQL – Cross-region backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-cross-region-backup-feature-of-an-apsaradb-rds-for-mysql-instance).
18. [RDS – HA and disaster recovery design](https://www.alibabacloud.com/help/en/rds/product-overview/high-availability-and-disaster-recovery).
19. [RDS PostgreSQL – High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/rds-high-availability-edition).
20. [RDS PostgreSQL – Cluster Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/rds-cluster-edition).
21. [RDS PostgreSQL – DR solutions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/disaster-recovery-scheme/).
22. [RDS SQL Server – High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/rds-high-availability-edition).
23. [RDS SQL Server – Editions overview](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/product-editions/).

**Remember:** **High-availability Edition recovers automatically when a node fails, yet does not preserve open JDBC sessions, guarantee zero data loss, or undo bad `DELETE`s.** Reliable design requires combining **RDS multi-zone, official DNS endpoints, proper reconnect/timeouts, idempotent transactions, CloudMonitor/SLS, backup/PITR, and cross-Region DR when needed**. Measure **application downtime and transaction integrity** during drills rather than watching RDS `Running` status alone.
