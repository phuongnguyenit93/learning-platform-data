# Connection Limits, Connection Pools, and Database Proxies

## 1. Why Do Multiple Pods Report “Too Many Connections”?

An e-commerce system on **Alibaba Cloud** runs Spring Boot in **Container Service for Kubernetes (ACK)**, APIs on ECS, order-processing workers, and **Function Compute** event handlers. The primary database is **ApsaraDB RDS for MySQL**, while reporting may run on **ApsaraDB RDS for PostgreSQL**. On ordinary days everything runs fine, yet during a flash sale HPA scales up Pod counts and functions invoke concurrently. RDS begins throwing `Too many connections`, even though database CPU has not necessarily hit 100%.

Possible root causes include:

- Each process opens too many connections; **replica count multiplied by pool size** exceeds the RDS connection limit.
- No pooling at all, forcing every request through TCP/TLS/authentication and causing connection churn.
- Connection leaks: code borrows a connection and never returns it to the pool.
- Slow SQL or long transactions: connections stay held while pool queues grow.
- Wrong proxy pooling mode; transaction/session features cause backend connections to be **pinned**.
- Read/write splitting routes queries to a node with tighter limits or unexpected latency.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud applications from RAM/VPC/ECS/OSS/databases to containers, serverless, event integration, security, monitoring, and cost control. This lesson in the **Relational Databases** chapter focuses on managing database connections as applications scale.

### Learning Objectives

1. Distinguish connections, sessions, transactions, active queries, pools, and proxy endpoints.
2. Interpret RDS MySQL/PostgreSQL connection limits across instances, DB users, and app pools.
3. Calculate connection budgets across multiple ACK Pods, ECS/FC instances, and rolling deployments.
4. Configure HikariCP in Spring Boot with max pool size, acquire timeout, idle timeout, and max lifetime.
5. Compare MySQL database proxy, PostgreSQL database proxy, and PgBouncer.
6. Distinguish session pooling vs transaction pooling and pinning conditions.
7. Apply read/write splitting without reading stale post-write data from replica lag.
8. Monitor active/idle/queued connections, query times, failures, and backend health.
9. Practice troubleshooting and controlling costs/HA through bounded tests.

**Scope:** examples use sandbox databases—never open floods of connections on production. Specs, instance types, and addresses are illustrative; select features matching your current RDS engine/edition/proxy version/Region.

## 2. Concepts: A Connection Is Not a Query

| Concept | Meaning | Example |
| --- | --- | --- |
| **TCP connection** | Network channel from client to DB or proxy | JDBC TCP socket on 3306/5432 |
| **Database session** | DB context bound to a connection | User, schema, session variables |
| **Transaction** | ACID unit committed or rolled back | `BEGIN` → `UPDATE` → `COMMIT` |
| **Query** | SQL statement; short or very slow | `SELECT`, `INSERT`, `CALL` |
| **Concurrent connections** | Open sessions | 320 open client sessions |
| **Active queries** | Queries currently executing, distinct from idle sessions | 20 running across 320 sessions |
| **Application-side pool** | Reusable connections inside one app instance/JVM | HikariCP max=10 |
| **Proxy frontend connection** | Client session into the proxy | 500 clients connected to proxy |
| **Proxy backend connection** | Connection from proxy to an RDS node | 60 backend connections |
| **Read replica** | Node serving reads, may lag primary | RDS read-only instance |

A DB with 500 open connections and only 15 active statements can still exhaust slots and reject new logins. Conversely, 40 heavy SQL queries can saturate CPU/IO/locks with hundreds of free slots remaining.

~~~mermaid
flowchart TB
    USER["HTTP/Event requests"] --> APPS["ACK Pods / ECS / FC instances"]
    APPS --> POOL["Application pool: HikariCP"]
    POOL --> ROUTE{"Direct DB or proxy?"}
    ROUTE -->|Direct| PRI["RDS primary: max_connections"]
    ROUTE -->|Proxy| FE["Proxy frontend sessions"]
    FE --> BE["Backend pooling, pinning, read/write rules"]
    BE --> PRI
    BE --> REPLICA["Read-only RDS nodes"]
    PRI --> DB["CPU / Memory / Locks / IO"]
    REPLICA --> DB
~~~

**One Pod using 10 JDBC connections does not mean the whole cluster opens only 10.** Each process runs its own pool, and proxies can fan connections out across multiple backend nodes.

## 3. Three Common Architectures

### 3.1. Direct Connection

~~~text
Spring Boot (Hikari pool 8) ─────────► RDS MySQL primary
                                      8 backend sessions from that process
~~~

Pros: fewer moving parts, clear session semantics, full JDBC/Hibernate and migration-tool compatibility. Cons: client connection count grows linearly with replica count. **Direct + Hikari fits well when app instance counts are bounded and workloads rely on stable session state.**

### 3.2. App Pool → MySQL Database Proxy

~~~text
Pod A Hikari ──┐
Pod B Hikari ──┼─► Proxy endpoint ─► RDS primary: writes
FC worker ─────┘                  └─► RDS read-only nodes: reads
~~~

The proxy supports read/write splitting, connection pooling, and failover/persistent connections depending on edition and mode. **Putting a proxy in the middle without selecting the right pooling mode does not guarantee fewer backend connections.** MySQL docs describe a **1:N** pattern when transaction-level pooling is off: one frontend session may open backend connections to the primary and all read-only nodes.

### 3.3. App → PgBouncer → PostgreSQL

~~~text
Spring Boot / Functions ─► PgBouncer endpoint (default :6432)
                        └─► pooled backends ─► RDS PostgreSQL :5432
~~~

RDS-managed PgBouncer defaults to port 6432, separate from direct PostgreSQL on 5432. RDS PostgreSQL also offers **Database Proxy** for read/write splitting and transaction-level pooling (per 2026 features). **PgBouncer and RDS Database Proxy are two separate products/configs**—never mix up their names or ports in deployment guides.

## 4. RDS MySQL: `max_connections` and Per-User Limits

Two parameters to know:

- **`max_connections`**: maximum concurrent connections allowed on the server/instance.
- **`max_user_connections`**: limit per MySQL database user per version/config rules (not Alibaba Cloud RAM users).

Alibaba Cloud docs updated **19/08/2026** explain adjusting these via RDS Console/API within instance limits dynamically. That **does not** mean raising the ceiling indefinitely is safe: each session consumes memory/threads/file descriptors, and high query concurrency can trigger OOM and latency spikes.

### 4.1. Safe MySQL Observation Commands

~~~sql
SHOW VARIABLES LIKE 'max_connections';
SHOW VARIABLES LIKE 'max_user_connections';
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL STATUS LIKE 'Max_used_connections';
SHOW GLOBAL STATUS LIKE 'Connections';
SHOW GLOBAL STATUS LIKE 'Aborted_connects';

-- Depends on DB user privileges; may display other users' sessions.
SHOW FULL PROCESSLIST;
~~~

| Metric | Meaning | Inference Limits |
| --- | --- | --- |
| `Threads_connected` | Open connections, including idle/`Sleep` | Not equal to active query count |
| `Threads_running` | Threads actively executing, not `Sleep` | Not total open connections |
| `Max_used_connections` | Historical high-water mark | Does not prove current usage |
| `Connections` | Cumulative connection attempts | Rapid growth may indicate churn |
| `Aborted_connects` | Failed handshakes/auth/network drops | Break down by error type |

Through a proxy endpoint, `SHOW PROCESSLIST` can aggregate across backend nodes; never assume every row is an active incoming request.

### 4.2. Typical MySQL Errors

| Error | Root Cause Category | First Direction |
| --- | --- | --- |
| `ERROR 1040 (HY000): Too many connections` | DB slots exhausted | Inspect max/threads/pools/idle |
| `ERROR 1203 (42000): ... max_user_connections ...` | MySQL DB user slot cap hit | Check user limit and workloads sharing that user |
| `ERROR 1045 (28000): Access denied for user` | Auth/whitelist/account host | Do not raise `max_connections` |
| `Communications link failure` | Network/failover/socket/TLS | Check endpoints, VPC/SG, timeouts |
| Query timeout/deadlock | SQL/locks/IO | Inspect SQL and transactions |

**Never mass-`KILL` production sessions** just to make `Threads_connected` look cleaner; it rolls back active transactions and causes business errors. Identify the source and follow approved change steps.

## 5. RDS PostgreSQL: Processes, Memory, and Reserved Slots

PostgreSQL normally dedicates a backend OS process per connection, so excessive idle sessions still consume memory and overhead. Limits depend on RDS instance specs, engine version, reserved slots, and roles.

### 5.1. Observing PostgreSQL

~~~sql
SHOW max_connections;
SHOW superuser_reserved_connections;
SELECT current_setting('max_connections')::int AS configured_max;

SELECT state, count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY sessions DESC;

SELECT application_name, usename, state, count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, usename, state
ORDER BY sessions DESC;

SELECT pid, application_name, state,
       now() - xact_start AS tx_age,
       wait_event_type, wait_event
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start ASC
LIMIT 20;
~~~

**`idle in transaction` is a dangerous signal**: open transactions can hold locks, block vacuum, and pin connections. Plain **`idle`** often reflects pool-warmed physical connections rather than a leak.

### 5.2. PostgreSQL Errors

- `FATAL: sorry, too many clients already` or `SQLSTATE 53300`: slots exhausted.
- `remaining connection slots are reserved ...`: app user hit the reserved-slot boundary.
- `canceling statement due to statement timeout`: SQL execution timeout, **distinct from** connection limits.
- DNS/connection refused: check endpoints, VPC/SG, readiness—do not raise max connections reflexively.

Edit RDS PostgreSQL settings via **RDS Parameters** with change/rollback tracking; some edits require restarts per engine/edition. Never run arbitrary `ALTER SYSTEM` on managed RDS.

## 6. Connection Budgeting: Accounting for Every Scaling Layer

**Configured frontend ceiling formula:**

\[
\text{Max frontend} \approx
\sum_i \left(\text{replicas}_{i,\max}\times
                  \text{poolMax}_i\right)
+ \text{batch/admin/migrations}.
\]

This is the **maximum connections apps can open**, not necessarily all open right now. Transaction-level proxies decouple frontend and backend counts, yet both tiers must stay budgeted.

| Connection Source | Max Replicas / Instances | Pool per Process | Frontend Ceiling |
| --- | ---: | ---: | ---: |
| Spring Boot `shop-api` | 20 | 12 | 240 |
| `checkout-worker` | 8 | 10 | 80 |
| `catalog-api` | 10 | 8 | 80 |
| FC order processor | 30 | 3 | 90 |
| ETL/admin tools | Limited sessions | Separate budget | 30 |
| **Total** | | | **520** |

If the DB leaves **700 slots for applications** (after reserved slots), a ceiling of 520 consumes **74.3%**, leaving 180 slots for spikes and maintenance. Never budget near 100%; post-failover reconnects, HPA, and rolling upgrades push totals higher.

### 6.1. Rolling Surge

If `shop-api` runs 20 Pods and a rolling deployment spawns **5 surge Pods**, its max connections climb to:

\[
(20+5)\times12=300,
\]

adding **60** above 240. Always combine **HPA `maxReplicas` and rollout `maxSurge`**, rather than looking at steady-state replica counts.

### 6.2. Why Backend Budgets Differ With a Proxy

- **MySQL proxy without transaction pooling:** each frontend connection can open backend connections on **multiple DB nodes**, raising backend pressure.
- **Transaction pool:** many frontend sessions multiplex onto fewer backend connections if transactions stay short and unpinned.
- **Session pool:** avoids repeated connection handshakes across short client sessions; open sessions still hold backend connections.
- **PgBouncer:** frontend max and backend pool size are separate limits governed by pool mode and user/db grouping.

Never calculate backend slots from one fixed formula across all proxy modes; measure actual backend sessions under load tests.

## 7. Bigger Pools Are Not Automatically Faster

More connections do not accelerate SQL. When DB CPU/IO or locks saturate, opening extra connections pushes queuing **inside the DB**, worsening p99 latency.

Little's Law estimates **concurrently borrowed connections**:

\[
L \approx \lambda\times W,
\]

where \(L\) is average connection concurrency, \(\lambda\) is operations/second, and \(W\) is connection hold time (seconds).

**Example:** each Pod handles 60 RPS, holding a DB connection for 40 ms on average:

\[
60\times0.040=2.4.
\]

About **2.4 connections are busy** on average per Pod before adding headroom for p95/p99 and bursts. A pool max of 8 or 10 is a reasonable test starting point, **not a universal optimum**. If a transaction makes a 3-second external HTTP call, connection hold time balloons.

### 7.1. Measure Two Separate Times

- **Pool acquisition/wait:** waiting to borrow a connection from Hikari/PgBouncer.
- **SQL execution:** running statements after acquiring the connection.

High pool wait with fast SQL and spare DB capacity hints at an undersized pool or connection leak. High pool wait alongside high DB CPU/locks/IO calls for **SQL tuning and lower concurrency**, not raising pool size.

~~~text
100 concurrent requests
  ├─ 10 borrow connections → execute SQL
  └─ 90 wait in app with timeout/backpressure

The pool caps concurrent queries hitting the DB,
but the app queue still needs its own bounds.
~~~

## 8. Application Connection Pools in Spring Boot: HikariCP

HikariCP maintains a pool of **physical JDBC connections** inside each JVM. Borrowing checks out an idle connection or opens a new one up to max; calling `close()` on the wrapper **returns it to the pool** rather than closing the TCP socket.

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP request
    participant APP as Spring Service
    participant P as HikariCP
    participant DB as RDS / proxy endpoint
    HTTP->>APP: GET /orders
    APP->>P: Borrow
    alt Idle connection available
        P-->>APP: Reuse
    else Below pool max
        P->>DB: TCP/TLS/auth
        DB-->>P: Physical connection
        P-->>APP: New connection
    else Pool full
        P-->>APP: Wait up to connectionTimeout
    end
    APP->>DB: SQL
    DB-->>APP: Result
    APP->>P: Return to pool
    APP-->>HTTP: Response
~~~

| Hikari Setting | Meaning | Risk |
| --- | --- | --- |
| `maximumPoolSize` | Cap on idle + in-use connections in **one pool** | Each Pod runs a pool; scaling replicas multiplies slots |
| `minimumIdle` | Idle connections pool tries to maintain | Too high causes idle connection storms when many Pods start |
| `connectionTimeout` | Max wait to borrow a connection | Too long piles up pending requests |
| `idleTimeout` | Evicts excess idle connections | Not a SQL query timeout |
| `maxLifetime` | Max age of a physical connection | Must stay shorter than server/network closure limits |
| `keepaliveTime` | Periodic liveness check on idle connections | Adds traffic; must be shorter than `maxLifetime` |
| `validationTimeout` | Timeout for checking connection validity | Does not replace socket/query timeouts |
| `leakDetectionThreshold` | Warns if a connection stays borrowed too long | Diagnostic only; does not auto-reclaim leaked connections |

Never set `minimumIdle=maximumPoolSize=50` across hundreds of Pods unless your budget explicitly allows it. Pools exist to **cap concurrency and reuse sockets**, not to park idle connections everywhere.

## 9. Spring Boot HikariCP: Bounded Configuration

Example Spring Boot app connecting to a **MySQL private/proxy endpoint** via environment variables instead of hardcoded secrets:

~~~yaml
spring:
  datasource:
    url: jdbc:mysql://${MYSQL_HOST}:${MYSQL_PORT:3306}/${MYSQL_DATABASE}?useUnicode=true&characterEncoding=utf8
    username: ${MYSQL_USER}
    password: ${MYSQL_PASSWORD}
    hikari:
      pool-name: shop-api-mysql
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1500000
      keepalive-time: 120000
      leak-detection-threshold: 0
  jpa:
    open-in-view: false
~~~

**Numbers are illustrative benchmark defaults, not global recommendations.** Hikari timeouts/lifetimes use **milliseconds**. `maximum-pool-size: 10` means 10 connections max **per JVM**. At 24 Pods during peak, that workload alone can hit 240 before counting batch/admin.

### 9.1. TLS and Credentials

- `MYSQL_HOST` must be the exact **private RDS endpoint or database proxy endpoint**, never an EIP/public DB endpoint “for convenience”.
- In production, enable **TLS server certificate/hostname verification** matching MySQL Connector/J and the RDS CA (e.g., `sslMode=VERIFY_IDENTITY` with proper trust config); the example snippet omits full TLS parameters.
- Fetch passwords from authorized secret stores; **RAM roles do not grant DB SQL privileges**.
- Database whitelists/SGs/VPC/DNS must pass first—pools cannot fix broken private routing.

### 9.2. Spring/JPA and Connection Hold Time

`spring.jpa.open-in-view=false` prevents holding persistence contexts through HTTP rendering in many apps, though it will not fix every leak. Keep transaction boundaries deliberate; never wrap external API calls, OSS file transfers, or queue waits inside `@Transactional`.

**Anti-pattern:**

~~~java
// Pseudocode: transaction holds a JDBC connection while waiting on HTTP.
@Transactional
public void checkout(Order order) {
    orderRepository.save(order);
    externalPaymentClient.charge(order); // Can block for seconds.
    orderRepository.markPaid(order.id());
}
~~~

**Better approach:** use a short transaction to save `PENDING_PAYMENT` and an outbox row; commit; let a worker call the payment API outside any DB transaction; then update state in a second short transaction with an idempotency key to prevent duplicate charges. Design for rollback/business consistency rather than splitting methods solely to shrink pool hold times.

### 9.3. Proper JDBC Resource Closing

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class OrderLookup {
    private final DataSource dataSource;

    public OrderLookup(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long orderId) throws Exception {
        String sql = "SELECT 1 FROM orders WHERE id = ?";
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            ps.setQueryTimeout(3); // seconds, per JDBC driver.
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }
}
~~~

When using Spring's `TransactionManager`, avoid mixing manual open/close calls with transaction-bound connections; use `JdbcTemplate`, Spring Data, or Spring-managed APIs consistently.

## 10. HPA, Rolling Updates, and Function Compute Connection Storms

HPA adds Pods, Cluster Autoscaler/GOATScaler provisions ECS nodes, each Spring Boot JVM starts a Hikari pool, and Function Compute spins up instances on event bursts. RDS **does not linearly expand its connection ceiling** as Pods scale.

~~~mermaid
flowchart TB
    PEAK["Flash sale / event burst"] --> HPA["HPA: 6 → 24 Pods"]
    HPA --> PODS["Spring Boot 24 pools × 10 = 240"]
    PEAK --> FC["FC 40 instances × 3 = 120"]
    PODS --> TOTAL["360 potential frontend connections"]
    FC --> TOTAL
    TOTAL --> C{"DB/proxy capacity enough?"}
    C -->|Yes| DB["RDS primary / proxy"]
    C -->|No| ERR["Pool wait / Too many connections / 5xx"]
~~~

**Layer multiple safeguards simultaneously:**

1. Keep `maximumPoolSize` and `minimumIdle` modest; tame startup connection storms with jitter if needed.
2. Bound HPA `maxReplicas` and scale-out speed against the **DB connection budget**.
3. Cap FC maximum on-demand instances, per-instance concurrency, and connection reuse.
4. Keep readiness checks from cascading DB blips into Pod restart loops.
5. Apply circuit breakers, backpressure, bounded retries, and job idempotency.
6. If CPU/IO saturates, tune SQL/indexes, shorten transactions, or add read replicas rather than only raising `max_connections`.

## 11. Connection Leaks and Long-Running Transactions

| Failure Pattern | Result | How to Spot |
| --- | --- | --- |
| Unclosed JDBC `Connection` | `hikaricp.connections.active` climbs steadily without dropping | Leak logs, code paths, stack traces |
| Transaction wrapping HTTP calls | Connections held long, pool waits spike | Distributed tracing, transaction duration |
| Unindexed SQL scan | Queries hog connections and CPU/IO | Slow query/SQL Explorer, `EXPLAIN` |
| PostgreSQL `idle in transaction` | Holds locks, blocks vacuum, pins backends | `pg_stat_activity` and transaction age |
| Unbounded retries | Opens waves of connections during DB failover | Request logs, retry metrics |
| Long migration sharing app pool | Starves critical user requests | Dedicated pools/jobs, maintenance windows |

Hikari's `leakDetectionThreshold` **logs warnings only**—it does not force-reclaim leaked connections. Legitimate long transactions also trip it, so inspect traces and code before changing thresholds.

### 11.1. In Production, Who Can `KILL` Sessions?

Killing SQL sessions aborts transactions, disrupts ordering, and triggers retry storms. Only authorized DBAs/SREs following an incident runbook may do so after checking session owner, state, runtime, and blast radius. This lab never requires `KILL CONNECTION` or `pg_terminate_backend`.

## 12. ApsaraDB RDS for MySQL Database Proxy

MySQL database proxy sits between apps and RDS, offering **read/write splitting, connection pooling, persistent connections, transaction splitting, SSL, and HA** depending on edition/proxy version. Docs updated **09/10/2026** note prerequisites: **MySQL RDS Basic Edition does not support this feature**; High-availability/Cluster Edition with eligible minor versions is required.

~~~mermaid
flowchart LR
    APP["Spring Boot / worker / FC"] --> END["RDS MySQL proxy endpoint"]
    END --> PRIMARY["Primary: writes / consistent reads"]
    END --> R1["Read-only node A: reads"]
    END --> R2["Read-only node B: reads"]
    RULE["Weights / replication-lag threshold / splitting"] -.-> END
~~~

| Type | Characteristics | Billing |
| --- | --- | --- |
| **General-purpose proxy** | Shared proxy tier offering basic features per edition | Docs note proxy itself is free; primary/read-only RDS still billed |
| **Dedicated proxy** | Provisioned proxy node CPU/specs, optional HA/deployment | Dedicated proxy fee billed separately from backend RDS |

**Enabling the proxy while the app still points at the primary endpoint means zero traffic goes through the proxy.** Update `MYSQL_HOST`/JDBC URL to the exact **proxy endpoint** and verify. Multiple proxy endpoints can have distinct read/write policies; **adding extra endpoints does not boost throughput**, which depends on proxy nodes and DB backends.

### 12.1. Read/Write Splitting and Replica Lag

| SQL | Typical Route | Notes |
| --- | --- | --- |
| `INSERT`/`UPDATE`/`DELETE`/DDL | Primary | Write transactions/permissions |
| Routine `SELECT` | Read replicas by weights if eligible | Can see stale data |
| Reads inside transactions, especially post-write | Primary or transaction-splitting rules | Do not assume fixed routing with special policies/hints |
| `SELECT ... FOR UPDATE` | Primary (needs lock) | Never treat as reporting read |
| Lag-tolerant reporting | Read-only endpoint/replica | Monitor replication lag |

For example, updating an order to `PAID` and immediately running a separate `SELECT` through a read/write proxy can hit a lagging replica still showing `PENDING`. **Never treat a proxy endpoint as an automatic read-after-write guarantee.** Route critical flows to primary/within transactions or enable supported consistency levels.

### 12.2. Transaction Splitting

MySQL proxy offers **transaction splitting**, letting reads *before* the first write in a transaction hit read-only nodes to ease primary load. Default behavior and toggling depend on mode/version. This feature **does not turn eventual replicas into strong consistency** for early reads; test against your ORM, isolation level, and replica lag.

### 12.3. MySQL Proxy Consistency Levels Must Be Chosen Deliberately

Alibaba Cloud **Configure a consistency level** docs (28/03/2026) define **eventual**, **session**, and **global consistency** on supported proxy/engine versions (e.g., proxy version **2.25.1+** per docs). **Eventual** is the default unless configured otherwise:

| Consistency Level | Scope Guarantee | Trade-off |
| --- | --- | --- |
| **Eventual** | Replicas catch up asynchronously; reads may be stale | Fast, carries stale-read risk |
| **Session** | Read-your-writes **within the same session** per feature rules | Proxy may wait for GTID/replica or route to primary, adding latency |
| **Global** | Stronger cross-session consistency within feature scope | Higher latency and primary fallback load |

Stronger modes track replication/GTID positions and **increase wait latency or primary load**; never blindly enable global consistency everywhere. Test version prerequisites, read/write attributes, timeouts, and exact write-then-read flows; payment processing may still prefer **direct primary** for strict control.

### 12.4. The 1:N Pattern Without Transaction Pooling

Usage notes warn that when **transaction-level connection pooling is off**, one frontend connection can maintain backend connections to the primary and **all read-only nodes** behind the endpoint, bounded by the **weakest backend**. Thus, high frontend capacity on a proxy does not mean unlimited backend slots.

## 13. MySQL Proxy Session Pool vs Transaction Pool

Per Alibaba Cloud docs updated **27/10/2026**, MySQL proxy offers two pooling modes that are **not** the same thing:

| Criterion | Session-Level | Transaction-Level |
| --- | --- | --- |
| Borrows backend | When client session connects; reusable afterward | Per transaction/request |
| Returns backend | When client session closes | After transaction completes, unless pinned |
| Cuts short-lived handshakes | Yes | Yes |
| Cuts backends for many idle sessions | Negligibly | Significantly |
| Session state | Higher compatibility | Restricted with temp tables, `PREPARE`, user vars |
| App already using long-lived HikariCP | Often minimal gain | Enable only after compatibility testing |
| Use case | Short sessions needing session semantics | FC/PHP, waves of short transactions |

**MySQL transaction pooling has pinning restrictions.** Docs list `PREPARE`, temporary tables, user variables, large packets (e.g., >=16 MB), `LOCK TABLE`, multi-statement queries, and stored procedures as pinning the backend connection until the frontend session ends. Functions like `LAST_INSERT_ID`, `ROW_COUNT`, and `FOUND_ROWS` also carry minor-version accuracy limits.

### 13.1. Commands Creating Session State (Run in Lab Only)

~~~sql
-- These statements can stop MySQL transaction pooling from multiplexing.
CREATE TEMPORARY TABLE session_items (id BIGINT);
SET @shop_tenant = 101;
PREPARE stmt FROM 'SELECT 1';
~~~

JDBC/ORMs may emit server-side prepared statements, session SQL variables, temp tables, or driver-specific state. Under transaction pooling, the backend can swap between transactions; never rely on prior-transaction session state persisting.

### 13.2. Generated Keys

Never assume `SELECT LAST_INSERT_ID()` works identically across every proxy minor version when multiplexed. Prefer **JDBC `getGeneratedKeys()` via driver/protocol**, test on your real proxy version and transaction boundaries, and fall back to direct/session pooling when long-lived session identity is essential.

### 13.3. Pairing With HikariCP

Alibaba Cloud notes **enabling proxy pooling is not strictly necessary** when apps already use Hikari/Druid/DBCP/C3P0 with steady connection counts. Proxies still add value for read/write splitting and HA, yet adding transaction pooling requires testing ORM behavior, prepared statements, and SQL state.

## 14. RDS PostgreSQL: Alibaba Cloud-Managed PgBouncer Pool

In RDS PostgreSQL, **PgBouncer** is enabled via **Database Connection → Enable PgBouncer** when engine/edition/minor version qualifies. Docs updated **28/03/2026** cite PostgreSQL 11+ with eligible minor versions and editions; never assume PostgreSQL 10 or any random edition supports it.

- Direct **PostgreSQL port** defaults to `5432`.
- **PgBouncer port** defaults to `6432`, changeable in console.
- Clients keep the **existing hostname on the PgBouncer port** with matching user/password/DB.
- Docs state the RDS-managed PgBouncer feature itself is **free**, while DB instances, networking, and add-ons remain billed.
- Disabling PgBouncer breaks apps still pointed at 6432; cut over/roll back app connection strings first.

~~~text
Direct PostgreSQL JDBC:
  jdbc:postgresql://rds-private-host:5432/shop

PostgreSQL JDBC via RDS PgBouncer:
  jdbc:postgresql://rds-private-host:6432/shop
~~~

**Note:** ports above are defaults only. Always read live values from the RDS Console and keep connections on approved VPC private paths with TLS/auth.

### 14.1. PgBouncer Pool Modes

| Mode | When Backend Returns to Pool | Suitable For | Caution |
| --- | --- | --- | --- |
| **`session`** | Client session disconnects | Workloads needing session state, `LISTEN`, temp tables, advisory locks | Does not multiplex many idle sessions well |
| **`transaction`** | Transaction ends | APIs/workers with short transactions and many clients | Prepared statements, session GUCs, temp tables, advisory locks restricted |
| **`statement`** | After each SQL statement | Simple autocommit-only loads | Breaks standard multi-statement transactions |

`transaction` is the default cited in RDS PgBouncer docs when enabled. **Never assume all Hibernate/JDBC apps work out of the box:** drivers may emit server-side prepared statements or modify `search_path`/session GUCs that break when backends rotate between transactions.

### 14.2. PgBouncer Connection Budget Parameters

| Parameter | Controls | Conceptual Example |
| --- | --- | --- |
| `pgbouncer.max_client_conn` | Max frontend client connections PgBouncer accepts | 100 |
| `pgbouncer.default_pool_size` | Backend connections per pool (grouped by user/database) | 20 |
| `pgbouncer.min_pool_size` | Minimum kept backend pool size per config | 0 |
| `pgbouncer.query_wait_timeout` | Wait limit for an available backend connection | 120 seconds (a documented default) |
| `pgbouncer.pool_mode` | `session`/`transaction`/`statement` | `transaction` |

**Distinction:** `max_client_conn=100` **does not** cap RDS at 100 backends; `default_pool_size=20` is **not** an instance-wide cap if PgBouncer serves multiple user/database pools or direct connections coexist. Measure real backend counts and respect RDS `max_connections`.

### 14.3. JDBC Prepared Statements, Session GUCs, and Schema Migrations

Transaction pooling does not keep the same PostgreSQL backend across transactions. Workloads relying on `PREPARE`, named statements, out-of-transaction `SET search_path`, `LISTEN`/`NOTIFY`, advisory locks, temp tables, cursors, or session-scoped extensions can fail or misbehave.

With **PostgreSQL JDBC**, setting `prepareThreshold=0` prevents the driver from switching to server-side prepared statements in many cases, though it **does not** guarantee universal app/proxy compatibility—test ORMs/migrations in staging. Run schema migrations (`Flyway`/`Liquibase`), `pg_dump`, long analytics, and logical replication on the **direct endpoint** or session mode as needed.

### 14.4. RDS PgBouncer Metrics

RDS **Enhanced Monitoring** exposes metrics such as:

- `db.pgbouncer.client_connections.active` / `waiting`
- `db.pgbouncer.server_connections.active` / `idle`
- `db.pgbouncer.total_pooled_connections`
- `db.pgbouncer.num_pools`

If **waiting clients** climb while server connections hit their cap, check SQL hold times, transaction pinning, and backend capacity. Raising `max_client_conn` alone just lets more clients queue without boosting DB throughput.

## 15. RDS PostgreSQL Database Proxy Is Not PgBouncer

Alibaba Cloud provides a **database proxy for RDS PostgreSQL** supporting **read/write splitting, transaction splitting, proxy endpoints**, and HA features per edition. Docs updated **13/10/2026** detail PostgreSQL version/edition/cloud-disk and proxy-node prerequisites. Notably, docs from **23/09/2026** describe **opt-in transaction-level connection pooling on the proxy endpoint**.

### 15.1. Why Do Docs Appear Contradictory?

An older RDS PostgreSQL database proxy FAQ stated “connection pooling is not supported”, while the newer **Configure a transaction-level connection pool** guide confirms **the proxy can enable transaction-level pooling**. This reflects product evolution across versions. When deploying:

1. Check live **DB proxy minor version**, edition, and region support.
2. Inspect **Database Proxy → Proxy Endpoint → Modify Configuration** to see if transaction-level pooling appears.
3. If absent, **do not** assume it exists; use PgBouncer or app pools as supported.
4. If present, test SQL/ORM compatibility in staging before production.

**Never state as an absolute rule that “PostgreSQL database proxy never supports pooling”**, nor assume pooling is on by default. Newer RDS docs state PostgreSQL proxy pooling is **disabled by default** and config changes typically apply only to new connections.

### 15.2. Which Feature Fits Which Need?

| Option | Primary Role | What to Check |
| --- | --- | --- |
| PostgreSQL **direct** | Full session semantics, zero extra proxy hop | App pool sizes and `max_connections` |
| **RDS PgBouncer** port 6432 | Backend reuse, absorbing massive client counts | `pool_mode`, `max_client_conn`, `default_pool_size`, driver |
| **RDS PostgreSQL Database Proxy** | Read/write split, proxy endpoint, HA; transaction pool if supported | Endpoint policies, lag, transaction semantics, feature version |
| App-side **HikariCP** | Reuses JDBC connections inside each JVM | Sum across replicas, timeouts, leaks |

Never assume “stacking Hikari → PgBouncer → Database Proxy → RDS is automatically better”. Extra layers add independent queues/timeouts and complicate session state, observability, TLS/credentials, and debugging. Layer only with a clear goal and load tests.

### 15.3. PostgreSQL Proxy Transaction Pooling Also Pins Backends

RDS PostgreSQL proxy docs list `PREPARE`, large packets, Copy/Flush modes, temp tables, sequences, views, cursors, and active transactions as pinning conditions. Docs also warn about compatibility with `CANCEL`, advisory locks, `LISTEN`/`NOTIFY`, and holdable cursors. `pg_backend_pid()` can change across transactions—never treat backend PID as a persistent client session ID.

## 16. Decision Matrix: Direct, Hikari, Proxy, and PgBouncer

| Workload | Initial Candidate to Test | Why |
| --- | --- | --- |
| Spring Boot API, 8 Pods, short queries | **Hikari → primary direct** or proxy if splitting/HA needed | App already pools; simple session semantics |
| Spring Boot, 80 Pods, many short transactions | Tuned Hikari + MySQL proxy transaction pool **if compatible** | Cuts backend sessions under high frontend fan-out |
| PHP/FC with bursts of very short connections to MySQL | MySQL proxy session/transaction pool | Cuts handshakes/churn, subject to session state |
| RDS MySQL needing multiple read replicas | Database proxy read/write endpoint | Read weights/lag thresholds, consistency |
| PostgreSQL web/API needing intermediate pooling | **PgBouncer** or supported proxy transaction pool | Cuts backend sessions across many clients |
| PostgreSQL migration/replication tool | **Direct PostgreSQL** | Full session features, prepared statements, long tasks |
| Heavy locks/slow SQL | Tune SQL/transactions first | Pools do not remove lock/CPU bottlenecks |
| Compliance needing real client source audit | Direct or audit-compatible proxy setup | Processlist IP/PID may show proxy backend |

### 16.1. Questions to Answer Before Changing Endpoints

1. Is the real issue **exhausted DB slots**, **connection churn**, **SQL latency**, or **read throughput**?
2. How many frontend vs backend sessions exist? What are peak, duration, and active ratios?
3. Does the app depend on **server-side prepared statements, session vars, temp tables, advisory locks**, or `LAST_INSERT_ID()`?
4. Is immediate read-after-write required, or is replica lag acceptable?
5. Are VPC networking, RDS whitelists, SGs, TLS CAs, and DB users preserved across the endpoint switch?
6. Can you **canary** a slice of traffic and roll back cleanly via connection string config?
7. What are the cost and capacity limits of added proxy nodes/read replicas?

## 17. Console Steps to Enable MySQL Database Proxy

**Illustrative** workflow per 2026 docs; UI labels may evolve:

1. Open **ApsaraDB RDS Console**, selecting Region and the **primary RDS MySQL instance**.
2. Verify **engine version, instance edition, minor version** meet proxy prerequisites, and confirm VPC/private networking.
3. Go to **Database Proxy → Enable**, choosing **General-purpose** or **Dedicated** per features/budget.
4. Choose proxy nodes/zones/specs as guided; never assume general-purpose offers Dedicated's HA or nearest-access options.
5. View/create the **proxy endpoint**, checking endpoint ID, private hostname, port, **Read/Write Attributes**, and read weights if using ROs.
6. If pooling is needed, open the endpoint's **Modify Configuration** and choose **Transaction-level**, **Session-level**, or **Disable**; read engine/minor-version limitations.
7. Confirm RDS **whitelists** and VPC/SGs cover clients. Docs note MySQL proxy **shares the primary's IP whitelist**, though proxy endpoints live in configured VPC/vSwitches; never move primary VPCs assuming proxy networking updates automatically.
8. From a sandbox workload, verify **private DNS/TCP/TLS/MySQL auth**, then `SELECT 1`, read/write transactions, and app smoke tests.
9. Canary-switch `MYSQL_HOST` on one Pod group to the proxy endpoint; watch DB connections, pool waits, replica lag, query errors, p95, 5xx, and throughput.
10. Migrate remaining traffic only when gates pass; keep a **rollback plan to the old endpoint** with graceful DB session draining.

**Important:** endpoint policy edits may apply only to **new connections**, so use controlled rolling restarts/pool drains rather than leaving stale connections on old policies or dropping all RDS sessions abruptly.

### 17.1. PostgreSQL: Enabling PgBouncer or Proxy by Purpose

- For **PgBouncer**, go to RDS PostgreSQL Console → **Database Connection → Enable PgBouncer**, check port and pool mode, switch JDBC port to `6432` if assigned, and track Enhanced Monitoring metrics.
- For **RDS PostgreSQL Database Proxy**, open **Database Proxy**, verify edition/cloud-disk/engine eligibility, create a proxy endpoint, choose read/write policy, and enable **transaction-level connection pool** only if visible on that endpoint.
- **Never enable both automatically** on the same JDBC path. Make sure connection strings target the intended product.

## 18. Security: Proxies Do Not Replace IAM, SQL Auth, or TLS

Private connectivity should follow **ECS/ACK/FC in VPC → RDS private/proxy endpoint**. Having a proxy never makes a database public, nor does it grant SQL permissions automatically.

| Layer | Control | Notes |
| --- | --- | --- |
| VPC/vSwitch/SG | Private routing, inbound/outbound rules | Never make DB public just to benchmark |
| RDS IP whitelist | Exact client/FC CIDRs | MySQL proxy shares primary's whitelist per docs |
| Database user/role | Least-privilege `SELECT`/`INSERT`/... `GRANT`s | RAM roles do not replace SQL accounts |
| TLS | Verify CA + hostname on client→proxy/DB | Check proxy→backend encryption separately if configurable |
| Secrets | KMS Secrets Manager / injection + rotation | Never hardcode credentials in manifests |
| SQL semantics | Transactions/constraints/idempotency | Proxies cannot prevent double-charges |
| Audit | RDS SQL Explorer/Audit, CloudMonitor, SLS, ActionTrail | Proxy IP/PID masks real client; log app correlation IDs |

### 18.1. Changing Endpoints Changes the TLS Target

When switching from primary hostname to proxy hostname, verify **certificate SAN/hostname**, TLS policy, CA chain, and driver settings. **Never** disable SSL verification to bypass hostname mismatches; update CA, SNI, and endpoints per product docs.

### 18.2. Separating Privileges and Quotas by Workload

Avoid sharing one DB admin account across all APIs/workers; sharing one MySQL user conflates `max_user_connections` and per-user audits. Use least-privilege DB users/roles and set PostgreSQL `application_name` for visibility, isolating migration/analytics session limits separately.

### 18.3. Least Privilege for Proxy Operations

Only platform/DBA roles should enable/disable proxies or edit endpoints, read weights, lag thresholds, DB whitelists, or parameters. App service accounts only need business-schema SQL permissions—never grant account-wide `AdministratorAccess` because of `Too many connections`.

## 19. Metrics and Monitoring: Watch Both App Pools and RDS

**Do not watch open connection counts alone.** Correlate **pool borrow/wait**, **DB backend sessions**, **query latency**, **proxy frontend/backend load**, **read replica lag**, and **errors** on the same timeline.

| Layer | Metric / Source | Diagnostic Value |
| --- | --- | --- |
| HikariCP | `hikaricp.connections.active` | Connections currently checked out by app |
| HikariCP | `hikaricp.connections.idle` | Available connections sitting idle |
| HikariCP | `hikaricp.connections.pending` | App threads waiting to borrow |
| HikariCP | `hikaricp.connections.max`/`min` | Per-process pool bounds |
| HikariCP | Acquire/usage/creation timers | Distinguishes pool wait from DB hold time |
| RDS MySQL | `Threads_connected`, `Threads_running`, `Max_used_connections` | Open sessions vs active load/peak |
| RDS PostgreSQL | `pg_stat_activity` by state/user/app | `idle`/`active`/`idle in transaction` |
| RDS SQL Explorer/slow query | SQL duration, locks, top queries | Identifies queries holding connections |
| MySQL/PostgreSQL proxy | Proxy connections, CPU, latency, backend load | Detects if proxy itself bottlenecks |
| RDS PgBouncer | `client_connections.waiting`, `server_connections.active/idle` | Backend pool slot exhaustion |
| Read-only replicas | Replication lag, SQL latency, load | Verifies read/write split health |
| VPC/SG/TLS | TCP timeouts, resets, handshake failures | Separates network faults from slot exhaustion |

With Spring Boot Actuator + Micrometer, Hikari metrics export to Prometheus/Managed Service for Prometheus (metric names normalize slightly per exporter, e.g., `hikaricp_connections_active`). Inspect your live **metrics endpoint** rather than assuming identical names across versions.

### 19.1. Essential Correlated Dashboard

~~~text
Time UTC → unified time window

API p95 / 5xx       ───────────────┐
HPA replicas        ───────────────┤
Hikari active/pending/wait         ├─ correlate together
DB max/connected/running           │
SQL p95 / lock wait                │
Proxy backend/client/pinning       │
Replica lag / proxy CPU            │
RDS CPU / memory / IO              ┘
~~~

Tag with `clusterId`, `namespace`, `deployment`, `pod`, `dbInstanceId`, `proxyEndpointId`, `application_name`, and trace ID. Never log DB passwords, credential-bearing URLs, PII SQL literals, or signed URLs.

### 19.2. Conditional Alert Examples

- MySQL `Threads_connected / max_connections` high **and** climbing steadily over minutes.
- Hikari `pending > 0` sustained alongside pool-acquisition p95 breaching SLO.
- PostgreSQL `idle in transaction` exceeding business duration limits.
- PgBouncer `client_connections.waiting` rising while backend capacity stalls.
- RDS proxy backend connections unexpectedly rising after enabling pooling.
- Read replica lag spiking during read/write splitting, or stale-read mismatches climbing.
- High SQL latency/lock waits even while `Threads_connected` stays low.
- FC burst/ACK HPA `maxReplicas` nearing approved connection budgets.

Tune **exact thresholds** from baselines and SLOs. Never apply a blanket rule like “scale DB whenever connections > 80%”—idle connections require different fixes than saturated active queries.

## 20. Timeouts and Retries: Four Distinct Timeout Layers

| Timeout | Controls | Risk |
| --- | --- | --- |
| **TCP connect timeout** | Establishing socket to RDS/proxy | Too long hides DNS/SG/VPC failures |
| **Pool acquisition timeout** | Waiting for Hikari/PgBouncer to lend a connection | Piles up pending app requests |
| **Query/statement timeout** | SQL execution time limit | Aborts slow queries/statements |
| **Network/read/socket timeout** | Waiting for network response bytes | Dead sockets hang; affects retries |
| **Transaction timeout** | Total transaction lifetime | Unclean rollbacks leave locks |
| **Server idle timeout** | DB/proxy closing idle sessions | App pool may retain stale sockets |

Build a **timeout budget** backward from user SLOs—for instance, a 3-second HTTP deadline cannot tolerate a 5-second pool timeout plus a 10-second SQL timeout. Align app, driver, proxy, and database limits.

### 20.1. Do Not Retry All Errors Identically

| Error | Auto-Retry? | Principle |
| --- | --- | --- |
| Transient network failover before transaction starts | Yes | Backoff/jitter, capped attempts |
| Pool acquisition timeout while DB overloaded | Carefully | Backpressure, retry budget, avoid avalanches |
| Deadlock/serialization failure | Can retry **entire transaction** | Clear idempotency and rollback |
| Invalid SQL, permission denied | No | Fix code/permissions |
| Post-`COMMIT` timeout with unknown outcome | Never replay blindly | Query idempotency key/durable state |
| Stale read from replica | Random retries won't guarantee freshness | Route to primary when consistency required |

**Critical for payments/orders:** losing a network response after `INSERT`/`COMMIT` does not mean rollback. Non-idempotent retries cause double charges or duplicate orders.

## 21. Separating Connection Pools by Business Purpose

In large apps, sharing one pool across latency-sensitive checkout, 30-second reporting SQL, and batch ETL invites **head-of-line blocking**. Splitting pools protects priority paths, provided total slots stay within budget.

~~~text
shop-api:
  primary DataSource (writes / consistent reads): max 8
  readonly DataSource (lag-tolerant reports): max 4

analytics-worker:
  readonly connection pool: max 3

DB connection budget =
  sum across all app instances and both pools
~~~

### 21.1. Read/Write Routing in App vs Proxy?

| Strategy | Pros | Trade-offs |
| --- | --- | --- |
| Single MySQL RW proxy endpoint | Minimal app routing code | Must understand transaction routing and lag |
| Dual primary & read-only DataSources | App enforces explicit consistency | Extra code/TxManager complexity; double pools |
| PostgreSQL PgBouncer port | Multiplexes many short transactions | Does not provide read/write splitting itself |
| PostgreSQL database proxy endpoint | Read/write policy per product | Must check minor version/transaction pool rules |

**Never rely on `@Transactional(readOnly=true)` to route to a replica automatically** when pointing at a single direct primary endpoint. Real read routing requires explicit **proxy policies or app-level routing**.

### 21.2. Bulkhead Benefits and Limits

A dedicated batch pool keeps reports from exhausting checkout's pool slots, yet batch jobs still share **CPU, locks, IO, and `max_connections`** on the same RDS. For heavy reports, consider dedicated read-only replicas, queues, rate limits, or off-peak schedules.

## 22. Lab 1: Read-Only Observation of MySQL Connection Limits

**Objective:** inspect ceilings, open counts, and session origins without stressing the DB. Prerequisites: an **RDS MySQL sandbox** with a read-status DB user and private VPC access. Do not alter RDS parameters in this lab.

### 22.1. Lab SQL Set

~~~sql
SELECT VERSION() AS mysql_version;
SHOW VARIABLES LIKE 'max_connections';
SHOW VARIABLES LIKE 'max_user_connections';
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL STATUS LIKE 'Max_used_connections';
SHOW GLOBAL STATUS LIKE 'Connections';

-- Permission-dependent: inspects sessions you are allowed to view.
SHOW FULL PROCESSLIST;
~~~

Record in table:

| Measured Value | Before Lab | After Light Queries |
| --- | --- | --- |
| `max_connections` | Learner records | Expected unchanged |
| `Threads_connected` | Live reading | May vary from other sessions |
| `Threads_running` | Live reading | Brief bumps possible |
| `Max_used_connections` | Live reading | Stays same or rises; never auto-drops |
| CPU/SQL latency | From CloudMonitor | Compare same time window |

**Exercise:** suppose `max_connections=800`, 100 slots reserved for admin/other apps, 20 Pods with Hikari max=20: max 400 slots used, leaving 300 slots in the 700 app budget. Scaling to 35 Pods gives `35 × 20 = 700`, **hitting the exact 700 ceiling** with zero margin. Reduce pool size, cap replicas, or enable compatible pooling before blindly raising `max_connections`.

### 22.2. Never Intentionally Trigger Error 1040 in Production

Error 1040 can lock out other accounts. To test limits in staging, use a **mock DB/proxy simulator** or an isolated sandbox RDS with a tight cap and budget—never open thousands of TCP connections against shared databases.

## 23. Lab 2: Spring Boot Hikari and ACK Replica Count

**Objective:** observe Hikari connections in a sandbox Deployment to verify how replica counts multiply max pools. Requires a demo app, a sandbox RDS, and namespace-scoped `kubectl` access.

### 23.1. Steps

1. Deploy Spring Boot with `maximum-pool-size=5`, `minimum-idle=1` targeting the sandbox RDS, exposing **Actuator metrics** internally/to Prometheus.
2. Observe at **2 replicas**; record `active`, `idle`, `pending`, and total connections across both Pods.
3. Run light, bounded HTTP reads; log pool-acquisition p95 and SQL latency (no destructive SQL).
4. If permitted in the sandbox, scale to **4 replicas**; compare total connections and startup time.
5. Watch MySQL `Threads_connected` concurrently. Do not assume `2×5=10` or `4×5=20` are **always open**, as `minimumIdle` and actual demand can stay below max.
6. Test a tight `connection-timeout` under simulated pool contention to observe exceptions/5xx without exceeding budget.
7. Scale back down, clean up resources, and record conclusions.

### 23.2. Observation Commands (Inside Lab Namespace)

~~~bash
kubectl -n db-pool-lab get deploy,pods -o wide
kubectl -n db-pool-lab get hpa
kubectl -n db-pool-lab get events --sort-by=.lastTimestamp
kubectl -n db-pool-lab logs deployment/shop-api --tail=100

# Only inside an approved sandbox after checking DB connection budget:
# kubectl -n db-pool-lab scale deployment/shop-api --replicas=4
~~~

Never log raw JDBC URLs containing credentials. Across multi-Pod logs, check specific Pod IDs rather than assuming `logs deployment/...` aggregates all replicas as expected.

### 23.3. Expectations

- **Each Pod owns its own pool**; max frontend pool scales with replicas.
- Peak `active` never exceeds configured pool maximum.
- As `pending` grows, acquisition wait grows; pool timeouts are distinct from RDS `Too many connections`.
- Regardless of Hikari's theoretical ceiling, RDS `Threads_connected` reflects all apps and proxy behavior.

## 24. Lab 3: Comparing Direct Endpoints With MySQL Proxy

**Prerequisites:** a sandbox RDS MySQL supporting database proxy, budget for proxy/RO instances, a **read-only** test script/app, and permissions to toggle proxy settings. Never alter production endpoints.

### 24.1. Experiment Matrix

| Run | Connection Path | Pooling | Traffic | What to Measure |
| --- | --- | --- | --- | --- |
| A | Direct primary | App-side Hikari | Light read-only SQL | DB threads/CPU, latency |
| B | MySQL proxy endpoint | **Proxy pooling disabled** | Same traffic | Frontend/backend connections, latency |
| C | MySQL proxy endpoint | **Session-level** | Short connections | Handshake rate, backend sessions |
| D | MySQL proxy endpoint | **Transaction-level** | Short transactions, no session state | Backend sessions, pinning, query correctness |
| E | MySQL RW proxy | Tested policy | Write + immediate read on **synthetic** data | Read-after-write behavior/replica lag |

**You do not need to run every mode live** if edition/minor version/budget restricts it; analyze via tables/simulated results where needed.

### 24.2. Mandatory Compatibility Tests

1. Simple `SELECT 1`.
2. Transactions with `INSERT`/`SELECT` on sandbox tables, verifying commit/rollback.
3. Prepared statements via driver/JPA.
4. Temporary tables/session variables if used by the app; watch pinning and reconnects.
5. Generated keys / `LAST_INSERT_ID()` on supported proxy versions.
6. Read-after-write consistency against lagging read replicas.
7. Failover/test switchover **only with approved change control**, verifying retries/idempotency.

**Criteria:** zero business regressions, backend connections/DB CPU/latency reduced or within SLO, and reasonable proxy/RO cost. If transaction pooling proves incompatible, revert endpoint/pool mode cleanly.

## 25. Lab 4: PostgreSQL Direct, PgBouncer, and Proxy Transaction Pool

**Objective:** contrast ports 5432 vs 6432 and inspect session semantics using a sandbox RDS PostgreSQL with test DB/user rights; never run on production.

### 25.1. Read-Only SQL

~~~sql
SHOW max_connections;
SELECT current_database(), current_user;
SELECT state, count(*)
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state;
SELECT pg_backend_pid();
~~~

### 25.2. Steps

1. Connect **directly** on port 5432; record backend PID and pool metrics.
2. If supported by edition, enable **PgBouncer** and connect on port 6432 using matching credentials; set pool mode `transaction`.
3. Execute several **short sequential transactions**, inspecting backend counts/`pg_backend_pid()`; never assume one PID stays bound across the client lifecycle.
4. Test session-state features in the sandbox (prepared statement, temp table, or `SET search_path`) to observe cross-transaction differences—never on real DBs.
5. Track `client_connections.waiting` and `server_connections.active/idle` in Enhanced Monitoring.
6. If RDS PostgreSQL **Database Proxy** offers transaction pooling for your minor version/edition, test on a **separate proxy endpoint** with a canary; never confuse it with PgBouncer.
7. Drain/close app connections before toggling modes/ports so clients don't all error together.

**Expected outcome:** distinguish client/proxy/DB connection counts and identify which tools require **direct sessions** rather than transaction pooling. If your live console differs from 2026 docs, log your exact version and escalate to DBAs rather than forcing unavailable options.

## 26. Runbook: Fixing Connection Errors Without Data Disruption

### 26.1. From Symptom to Root Cause

1. **Scope the outage:** single service, node, AZ, or entire RDS? Record UTC timestamp, Region, RDS instance ID, endpoint type, error code, and app version.
2. **Classify the error:** MySQL 1040/1203, PostgreSQL 53300, Hikari acquisition timeout, TCP timeout, or SQL query timeout? Never lump everything under “database down”.
3. **Check endpoints:** direct primary, proxy endpoint, read-only endpoint, or PostgreSQL PgBouncer 6432? Wrong host/port is a distinct fault.
4. **Measure connections:** MySQL `Threads_connected`/`Threads_running`/`Max_used_connections`; PostgreSQL `pg_stat_activity`; Hikari active/idle/pending; proxy client/backend.
5. **Audit connection sources:** HPA/ACK replicas, FC instances, cron/batch jobs, rolling surges, new releases, migrations, admin sessions—compare against approved budget.
6. **Check SQL/transactions:** slow queries, lock waits, `idle in transaction`, `@Transactional` wrapping HTTP calls, leaks; see if DB CPU/IO is saturated.
7. **If using a proxy:** check pool mode and pinning, proxy CPU, read weights, replica lag, consistency level, TLS, and endpoint rules.
8. **Shed load safely:** rate-limit traffic, cap worker/FC concurrency, pause non-critical batch jobs, lower pool sizes if needed—stop HPA/health probes from amplifying retry storms.
9. **Fix root cause:** close leaked connections, shorten transactions, tune indexes/SQL, align pools to budget, add read-only nodes for read-heavy loads, or scale RDS instance specs if warranted.
10. **Adjust parameters safely:** only with DBA approval via RDS Console, backup/rollback plan, keeping `max_connections` within instance limits.
11. **Verify recovery:** app p95/5xx, Hikari pending, DB connection ratio, proxy backends, read consistency, and transaction correctness.
12. **Write postmortem:** archive evidence, dashboards, trace IDs, root cause, and action items (caps, load tests, alerts, code fixes).

### 26.2. Quick Decision Tree

~~~mermaid
flowchart TB
    ERR["App DB connection error"] --> TYPE{"Error type?"}
    TYPE -->|DNS/TCP/TLS| NET["Check private endpoint, VPC/SG, CA, DNS"]
    TYPE -->|Auth/permission| AUTH["DB user, whitelist, password, grants"]
    TYPE -->|Hikari acquisition timeout| POOL["Check active/pending, SQL hold time, leaks"]
    TYPE -->|DB Too many connections| LIMIT["Check DB connected/limit and total replica pools"]
    TYPE -->|SQL/lock timeout| SQL["Optimize queries, locks, transactions"]
    POOL --> CAP{"DB has spare throughput/capacity?"}
    LIMIT --> CAP
    CAP -->|Yes| CFG["Right-size pools, adjust budgets"]
    CAP -->|No| OPT["Cap concurrency, tune SQL, add replica/scale DB"]
    CFG --> CHECK["Smoke test + SLO + read consistency"]
    OPT --> CHECK
    NET --> CHECK
    AUTH --> CHECK
    SQL --> CHECK
~~~

### 26.3. Errors Only During Deployments?

Suspect **rollout surge + `minimumIdle` + startup retries** causing a connection storm. Correlate Pod startup times, Hikari creation rates, RDS `Connections` deltas, and new Pod counts. Mitigate with gentle startup throttling, low `minimumIdle`, tuned readiness, and bounded `maxSurge` rather than raising `max_connections` every deploy.

### 26.4. Errors Only After Switchover/Failover?

Inspect stale pooled sockets, DNS cache TTLs, Hikari validation/keepalive, server `wait_timeout`, and JDBC driver retries. Persistent-connection proxies **can** cushion some planned disruptions, yet never guarantee in-flight transactions survive primary failover. Maintain idempotency/reconnect/transaction retry logic and SLO alerts.

## 27. Acceptance Tests Before Changing Pools or Endpoints

| ID | Scenario | Expected Result |
| --- | --- | --- |
| C01 | App connects directly to MySQL private endpoint | SQL login/reads work only with scoped user |
| C02 | Hikari max=8 on one Pod | `active <= 8`, pool wait measured |
| C03 | Scale 4 Pods with pool max=8 | App ceiling 32 frontend, actual may be lower |
| C04 | Slow SQL while DB slots still free | Identify SQL latency/locks; don't blindly raise max |
| C05 | Hikari pool exhausted | Acquisition timeout logged distinctly from MySQL 1040 |
| C06 | Low MySQL `max_user_connections` | Simulated test distinguishes user cap from global cap |
| C07 | MySQL proxy enabled yet app still points to primary | Traffic bypasses proxy; confirms JDBC host change required |
| C08 | MySQL proxy without transaction pool | Backend connections follow 1:N across nodes |
| C09 | MySQL proxy transaction pool, short txns | Backend reuse observed when unpinned |
| C10 | MySQL proxy `PREPARE`/temp tables | Pinning/semantics tested; don't ship if incompatible |
| C11 | Read/write split, immediate read after write | Staleness possible under eventual; pick matching consistency |
| C12 | Session/global consistency where supported | GTID waits/primary fallback/latency measured |
| C13 | PostgreSQL direct 5432 | Works for session-dependent tools |
| C14 | PostgreSQL PgBouncer 6432, transaction mode | Frontend vs backend measured, app verified compatible |
| C15 | PostgreSQL proxy transaction pool option | Enabled only where supported by edition/minor version |
| C16 | JDBC server-side prepared statements | Migration/ORM correctness verified under multiplexing |
| C17 | RDS primary failover in approved staging | Reconnect/retry/idempotency leaves zero duplicates |
| C18 | FC burst/ACK HPA rollout | Total pools and DB connections stay under budget |
| C19 | RDS password rotation | Pools refresh credentials without leaking secrets |
| C20 | TLS hostname/CA change on proxy | Validation succeeds; never disable TLS verification |
| C21 | Traffic drops after peak | Pending/waits return to baseline, idle pool right-sized |
| C22 | Disabling PgBouncer or proxy (rollback) | App switches port/endpoint first with zero data loss |

Acceptance requires **before/after metrics**, not just “HTTP 200”: app p95, pool acquisition p95, DB active/connected, proxy CPU/backends, replica lag, SQL correctness, 5xx/timeout rates, and cost.

## 28. Case Study: Flash Sale on ACK and Function Compute

**Hypothetical scenario:** a retailer runs `shop-api`/`checkout-worker` on ACK, Function Compute processes `order.created` events from an event bus, and private RDS MySQL stores orders. Redis/Tair provides caching and OSS stores files inside a private VPC. Every process manages its own Hikari/DB pool.

### 28.1. Estimating Frontend Connection Budget

| Workload | Normal | Peak | Max Connections/Instance | Peak Total |
| --- | ---: | ---: | ---: | ---: |
| `shop-api` | 6 Pods | 30 Pods HPA max | 10 | 300 |
| `checkout-worker` | 3 Pods | 6 Pods | 5 | 30 |
| `order-event-fc` | 5 instances | 20 instances | 2 | 40 |
| Admin/migration/BI | 10 slots | 20 slots | Scoped credentials | 20 |
| **Total frontend peak** | | | | **390** |

Suppose RDS leaves **400 application slots** after O&M/admin reserves. 390 sits at **97.5% budget**, leaving almost zero margin for rollout surge Pods, connection retries, or cron jobs. **Never approve this production config merely because 390 < 400.**

### 28.2. Remediation Plan

1. Profiling `shop-api` shows an average of 2 busy connections/Pod; lower Hikari max from 10 to **6** in staging while preserving SLOs and burst headroom.
2. `shop-api` ceiling becomes \(30 \times 6 = 180\), saving 120 theoretical slots.
3. Total system ceiling drops to \(180+30+40+20=270\) slots, **67.5%** of the 400 budget with 130 slots spare.
4. If the flash sale needs high read throughput, add **RDS MySQL database proxy + read-only instances** with tuned read weights and consistency for catalog/reporting, keeping **checkout read-after-write** on primary or strong consistency.
5. For massive short-lived FC invocations, test **transaction-level MySQL proxy pooling** after confirming business code avoids session variables/temp tables/prepared state issues.
6. Set alerts on pool pending + RDS connected/active + SQL p95; cap FC concurrency and ACK HPA max by both CPU and DB budget.
7. Verify actual connection counts on proxy primary/read-only nodes rather than assuming from app configs alone.

### 28.3. When Workloads Slow Down, Does Opening the Pool Help?

If checkout p95 spikes from **RDS row locks** during a flash sale, keeping pool size at 6 still queues requests—and rightly so. Tune transactions (lock ordering, indexes, short transactions) and apply backpressure to fix the root cause. Pools protect DB concurrency; they cannot increase commit capacity bound by CPU/IO/locks.

### 28.4. Read Replicas and Consistency

`catalog` can read replicas with eventual/session consistency as needed; `order payment status` needs fresh data. Classify read workloads by staleness sensitivity instead of sending all `SELECT`s to ROs expecting the proxy to return latest data magically.

## 29. Availability, Failover, and Proxy Costs

### 29.1. Proxies Do Not Replace Database HA

MySQL/PostgreSQL proxies help with reconnects/persistent sessions, load splitting, and proxy-node HA per edition. However:

- Primary RDS still needs **HA/backups/PITR** per approved RPO/RTO.
- Read replicas do not replace **restorable backups**; deletions replicate.
- In-flight transactions during failover can return ambiguous status; idempotent readback is mandatory.
- Proxy endpoints, AZ placement, and VPC routes must be included in direct-fallback/incident runbooks.
- Changing read weights or removing replicas requires draining active requests per guidelines.

### 29.2. Cost Model

~~~text
Total data-tier cost ≈
    RDS primary instance hours + storage + backups/snapshots
  + read-only RDS node hours/storage (if any)
  + Dedicated database proxy nodes (if chosen)
  + network/cross-zone traffic per product
  + logging, SQL Explorer/Audit, CloudMonitor/SLS
  + application cost from connection failures/retries/latency
~~~

RDS MySQL/PostgreSQL docs note **General-purpose proxy is free** while **Dedicated proxy is billed** within supported features. Managed PostgreSQL **PgBouncer** is noted as free, yet total system costs are **never free** since RDS/read replicas/networking remain billed. Check current Regional pricing rather than guessing from examples.

### 29.3. Hidden Cost of “Too Many Connections”

Connection churn burns CPU on TCP/TLS/auth; excess open sessions drive memory pressure/OOM; SQL backlogs trigger long retries, inflating ECS/ACK/FC compute bills and business failures. Right-sizing pools often **saves both DB capacity and app compute** without upgrading instances.

## 30. Common Mistakes

| Mistake | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| “`max_connections` means concurrent queries.” | Includes idle sessions | Measure `Threads_running`/active SQL separately |
| “Pool max=20 means 20 cluster-wide.” | Each Pod/JVM has its own pool | Multiply by replicas + surge + FC |
| “Just set `max_connections` huge.” | Memory/CPU/locks still bottleneck | Budget pools/tune SQL/upgrade specs |
| “Idle connections always indicate a leak.” | Pools intentionally keep idle sockets warm | Distinguish idle vs borrowed/leaked |
| “Hikari timeout means RDS Error 1040.” | Hikari maintains its own borrow queue | Classify errors and check metrics |
| “Bigger pools make SQL faster.” | Increases DB contention | Benchmark against SLOs/throughput |
| “Wrap everything in one `@Transactional` to be safe.” | Holds connections/locks across HTTP/I/O | Keep transactions short; use outbox/idempotency |
| “Proxy automatically reduces backend connections.” | Without transaction pooling, 1:N can occur | Check proxy mode; measure backends |
| “Session pooling = transaction pooling.” | Releases backends at different times | Pick based on session-state usage |
| “Transaction pooling never affects ORMs.” | Prepared/temp/session vars can pin or break | Compatibility-test in staging |
| “MySQL proxy split always sees fresh writes.” | Replica lag and eventual consistency | Primary/session/global consistency as supported |
| “Enabling proxy speeds up apps still using primary endpoint.” | Clients must actually hit the proxy endpoint | Update JDBC host/port and verify |
| “PostgreSQL Database Proxy never supports pooling.” | Sept 2026 docs add transaction pooling | Check version/endpoint options |
| “PgBouncer and RDS PostgreSQL Proxy are identical.” | Distinct products, endpoints, behaviors | Distinguish purposes and ports |
| “Use PgBouncer transaction mode for all migrations.” | Session state/advisory locks can fail | Use direct/session mode for tools |
| “DB proxy gives infinite connections.” | Backend DB still caps max/CPU/IO | Monitor client/backend/DB tiers |
| “Add read replicas to speed up writes.” | Writes still hit primary | Tune primary writes/transactions |
| “Free proxy means zero extra cost.” | Read replicas, dedicated proxies, RDS still cost | Calculate total TCO |
| “Private VPC eliminates need for TLS.” | VPC does not replace encryption/auth | Verify TLS + least privilege |
| “Lost response guarantees rollback.” | Commit may have succeeded | Idempotency and state reconciliation |

## 31. Self-Check Questions

**1. In MySQL, how do `Threads_connected` and `Threads_running` differ?** Connected counts all open connections including idle; Running counts threads actively executing work.

**2. 20 Pods with Hikari max=15 open how many connections?** Upper bound of **300 frontend connections** for that workload before adding workers/surge/other apps; live active count may be lower.

**3. What does Hikari `connectionTimeout` control?** Max time an app thread waits to **borrow a connection from the pool**, not SQL query execution timeout.

**4. Why can a DB with 500 idle connections still hit connection limits?** Idle sessions occupy slots/resources, hitting the cap before CPU saturates.

**5. Why can raising pool sizes increase latency?** The DB executes more concurrent SQL, intensifying lock/IO/CPU contention.

**6. Does MySQL database proxy always reduce connection counts to primary?** No. Depends on whether transaction pooling is enabled and pinning; unpooled modes can create 1:N connections.

**7. How do session-level and transaction-level pooling differ?** Session pooling releases the backend when the **frontend session closes**; transaction pooling releases when the **transaction ends**, unless pinned.

**8. How do `PREPARE`, temp tables, and session variables impact pooling?** They can pin backend connections or break under transaction multiplexing.

**9. What are the three consistency levels of RDS MySQL proxy?** Eventual, session, and global on supported proxy/engine versions; eventual is default per docs.

**10. What is the default RDS PostgreSQL PgBouncer port?** Typically **6432**, while direct PostgreSQL is typically **5432**; confirm in the console.

**11. Does PostgreSQL have both PgBouncer and Database Proxy?** Yes, as distinct product features depending on engine/edition/version; never treat them as identical or stack them blindly.

**12. Does PostgreSQL proxy offer transaction pooling?** Newer Sept 2026 docs confirm it, though you must check proxy minor version and endpoint settings rather than assuming every instance has it.

**13. When should you connect directly instead of via transaction pooling?** Schema migrations, long-lived session state, replication, advisory locks, complex prepared statements, or unverified compatibility.

**14. Why can a read-only replica return stale state?** Replication is asynchronous per config and lags; route reads according to consistency requirements.

**15. How does HPA/FC scaling affect RDS?** Each instance/pool adds potential connections and concurrency; stay within an approved budget.

**16. Do proxies replace TLS, SQL grants, and VPC SGs?** No. Each remains a distinct security layer.

**17. Under overload, should you `KILL` all DB sessions?** No. Identify owners/transactions and act through approved runbooks.

**18. Right after failover, is retrying `INSERT` always safe?** No. Commit may have succeeded before the response dropped; use idempotency keys and check state.

## 32. Alibaba Cloud, Kubernetes, and Spring References

Official sources used to build this lesson; product availability, pricing, engine/proxy version rules may evolve after publication. Dates highlight features updated in **2026**:

1. [RDS MySQL – Modify maximum connection parameters](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/modify-the-parameters-that-specify-the-maximum-number-of-connections-to-an-apsaradb-rds-for-mysql-instance) – `max_connections`/`max_user_connections`; updated 19/08/2026.
2. [RDS MySQL – Database proxy overview](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/what-are-database-proxies) – proxy modes, read/write split, persistent connections.
3. [RDS MySQL – Enable database proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/enable-and-configure-the-dedicated-proxy-feature-for-an-apsaradb-rds-for-mysql-instance) – engine/edition, proxy nodes, billing; updated 09/10/2026.
4. [RDS MySQL – Usage notes for database proxies](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/usage-notes-for-database-proxies) – 1:N connections, routing, processlist, whitelist.
5. [RDS MySQL – Configure connection pooling](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-the-connection-pool-type-of-an-apsaradb-rds-for-mysql-instance) – session-level/transaction-level, pinning, SQL limitations; updated 27/10/2026.
6. [RDS MySQL – Configure proxy endpoint policies](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-access-policies-for-a-database-proxy-endpoint) – read/write attributes, pool type, latency threshold.
7. [RDS MySQL – Set read weights](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-read-write-attributes-and-read-weights) – read weights, primary and read replicas; updated 16/09/2026.
8. [RDS MySQL – Configure consistency levels](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-consistency-levels) – eventual/session/global, GTID catch-up, version prerequisites.
9. [RDS MySQL – Connect through proxy endpoint](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-a-proxy-endpoint-to-connect-to-an-apsaradb-rds-for-mysql-instance) – finding endpoint/port and switching clients.
10. [RDS MySQL – Transaction splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-transaction-splitting-feature-on-an-apsaradb-rds-for-mysql-instance) – read-before-write routing.
11. [RDS PostgreSQL – Enable PgBouncer](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/use-pgbouncer-to-enable-or-disable-connection-pooling) – port 6432, pool modes, metrics.
12. [RDS PostgreSQL – Enable Database Proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/enable-and-configure-the-database-proxy-feature-for-an-apsaradb-rds-for-postgresql-instance) – read/write splitting, proxy editions, prerequisites; updated 13/10/2026.
13. [RDS PostgreSQL – Configure proxy transaction-level pool](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/configure-a-transaction-scoped-connection-pool) – pooling support, pinning, endpoint-level config; updated 23/09/2026.
14. [RDS PostgreSQL – Database proxy FAQ](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/faq-about-the-database-proxy-feature) – usage notes and items older than the transaction pool guide.
15. [RDS PostgreSQL – Excessive connections troubleshooting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/how-to-handle-excessive-connections-of-an-apsaradb-rds-for-postgresql-instance) – connection limits, diagnostics.
16. [RDS PostgreSQL – Quotas and limits](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/quotas-and-limits) – instance-dependent limits.
17. [Kubernetes – Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) – workload replica scale-out.
18. [Spring Boot – Data access properties](https://docs.spring.io/spring-boot/reference/data/sql.html) – DataSource/JDBC/Hikari configuration.
19. [HikariCP – Configuration reference](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby) – pool size, lifetime, keepalive, timeouts.
20. [PostgreSQL – Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html) – `pg_stat_activity` and session states.

**Summary:** Solving database connection errors requires looking across **process/replica counts, app pools, proxy frontends/backends, DB `max_connections`, SQL hold times, and consistency semantics**. **HikariCP** shields each JVM from opening too many connections; **RDS MySQL/PostgreSQL database proxies and PgBouncer** help multiplex backends and split reads when properly matched. Size pools, proxy modes, endpoints, and read consistency from **live measurements**, secure private/TLS paths, test failovers, bound retries, and plan rollbacks—never treating `max_connections` increases as a default cure-all.
