# Recovering Java Connections After Database Failover on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud—from accounts, RAM, VPC, ECS, OSS, and RDS to containers, serverless, and event integration—while practicing secure, scalable, observable, and cost-controlled architectures. This lesson in the **Service Integration in Java** chapter focuses on a critical scenario: **a Spring Boot/JDBC application is using ApsaraDB RDS or PolarDB when the primary database fails over to another node**.

Running scenario: an online learning platform runs `order-service` and `enrollment-service` on **Alibaba Cloud Container Service for Kubernetes (ACK)**, storing orders in **ApsaraDB RDS for MySQL**. When the primary fails or undergoes maintenance, RDS promotes the secondary. **The RDS endpoint hostname can stay the same**, yet **existing TCP/JDBC connections may drop, hang, or still point to a node that is no longer writable**. HikariCP must detect and replace physical connections; the application must distinguish connection errors from **unknown business outcomes** when a `COMMIT` response is lost.

Three independent questions must be solved:

1. **Connectivity:** Does the JVM/driver resolve the hostname properly, pick up the new IP/backend, and open physical connections to the **current primary**?
2. **Resilience:** Does the pool evict stale connections, enforce timeouts/backoff, and avoid a connection storm when many pods reconnect simultaneously?
3. **Data correctness:** Did the in-flight transaction roll back, commit, or end up unknown; how do you avoid creating **two orders, two charges, or two ApsaraMQ events** on retry?

**No `autoReconnect=true` flag solves all three issues.** MySQL Connector/J advises against enabling `autoReconnect` because session state and transaction semantics can become inconsistent; applications should handle `SQLException` at transaction boundaries, let the pool manage physical connections, and rely on idempotency/reconciliation for business correctness.

> **Versions and scope:** This lesson prioritizes **ApsaraDB RDS for MySQL**, **MySQL Connector/J**, and **Spring Boot/HikariCP**, extending to **PolarDB for MySQL** with dedicated notes for **RDS for PostgreSQL**. RDS MySQL switchover docs updated **2026-09-28**, RDS proxy persistent connections **2026-10-12**, PolarDB MySQL failover **2026-09-15**. Parameters, RTO, and proxy support vary by Region, edition, endpoint type, and version. Numeric configurations below are **lab experiments**, not SLAs or executed benchmarks. Written **2026-11-29**.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **automatic/manual failover**, database proxy switchover, planned maintenance, migration, and cross-Region DR.
2. Explain why **an unchanged endpoint does not mean uninterrupted JDBC sessions**, and why backend IPs can change.
3. Choose the right **RDS instance endpoint** or **PolarDB primary/cluster endpoint**, never hardcoding IPs or old nodes.
4. Trace DNS, TCP, TLS, pool lease, SQL execution, query response, and **commit-ACK loss**.
5. Distinguish **JDBC `connectTimeout`/`socketTimeout`**, HikariCP `connectionTimeout`/`validationTimeout`/`keepaliveTime`/`maxLifetime`, and business deadlines.
6. Configure **Spring Boot DataSource/HikariCP** and MySQL Connector/J for controlled self-recovery.
7. Explain connection validation, evicting/replenishing physical connections, pool metrics, and when `isValid` is used.
8. Explain why **not to enable `autoReconnect=true`** to continue old transactions.
9. Classify errors by SQLState/vendor code/cause chain; identify transient, permanent, and **unknown outcome** cases.
10. Design bounded retries with **exponential backoff + jitter**, retrying from a fresh transaction rather than reusing a broken connection.
11. Use a **unique idempotency key + state query** to handle `POST /orders` when the `COMMIT` response is lost.
12. Combine **transactional outbox + idempotent consumers** when publishing ApsaraMQ events after commit.
13. Distinguish **primary/replica**, replica lag, read/write splitting, session consistency, and false negatives after failover.
14. Understand **RDS proxy persistent connection** limitations: active TXs, incomplete result sets, temporary tables, and writes.
15. Design readiness/liveness probes, bulkheads, circuit breakers, queues, and admission control in ACK.
16. Measure **failover downtime, connection recovery latency, error rate, p95, unknown commits**, and business RTO.
17. Run local fault-injection/test doubles and RDS manual switchover only in **approved environments**.
18. Write a runbook for non-recovering pools, stale DNS, auth/whitelist errors, or proxy anomalies.
19. Evaluate **HA vs backup/PITR vs cross-Region DR** and RPO/RTO.
20. Produce a production-readiness checklist covering safety, observability, security, and cost.

## 2. Database HA architecture on Alibaba Cloud

### 2.1. RDS for MySQL: primary/secondary switchover

According to official Alibaba Cloud documentation **Manage primary/secondary switchover**:

- **High-availability/Cluster/Enterprise editions** support primary/secondary role switchover per product conditions; **Basic Series lacks an equivalent secondary**.
- When the primary becomes unavailable or enters maintenance, RDS switches roles automatically; **the hostname/endpoint stays the same while the underlying IP may change**.
- Applications must **reconnect automatically**; never connect to physical IPs directly or store primary IPs in configuration.
- Some connections/in-flight SQL calls **may be interrupted**, depending on direct endpoint vs proxy, networking, and the fault scenario.
- Read-only replicas can experience **replication delay after switchover**, so avoid using a replica as the sole authority to conclude a write failed.
- Actual switchover duration varies by instance class/edition, data volume, load, and failure mode.

~~~mermaid
flowchart LR
  APP["Spring Boot/HikariCP on ACK"] --> EP["RDS endpoint: stable hostname"]
  EP --> OLD["Primary A before failover"]
  OLD --> REP["Standby B"]
  FAULT["A fails / maintenance"] -.-> SW["RDS promotes B"]
  SW --> NEW["New primary B"]
  EP -->|"new connection"| NEW
  APP -.->|"old socket to A"| DEAD["Reset / timeout / stale connection"]
~~~

**"Unchanged endpoint" does not mean TCP connections migrate transparently from A to B.** A JDBC session is bound to the physical connection established earlier.

### 2.2. PolarDB for MySQL: picking the right endpoint

PolarDB offers a **cluster endpoint** (via PolarProxy, supporting read/write splitting per mode/consistency) and a **primary endpoint** (direct to the current primary). Per **Automatic failover and manual failover** (updated **2026-09-15**):

- Without hot standby on a read-only node: typical interruption is roughly **20–30 seconds**.
- With hot standby: typical interruption is roughly **5–10 seconds**.
- Exceptional cases can take up to **3 minutes** per documented limits.
- These describe the **PolarDB topology behavior**, not an SLA for RDS MySQL/PostgreSQL or your application.

A **single-node custom endpoint** may lack automatic HA. If you need primary writes or read-after-write consistency, select the endpoint and consistency level per contract rather than assuming all cluster endpoints behave identically.

### 2.3. RDS PostgreSQL: same problem, different driver

ApsaraDB RDS for PostgreSQL High-availability/Cluster editions offer automatic/manual failover and stable endpoints per **2026-09-28** docs. However, **pgJDBC** measures `connectTimeout`/`socketTimeout` in **seconds**, whereas MySQL Connector/J uses **milliseconds**. Multi-host pgJDBC `targetServerType=primary` is only appropriate when configuring **officially provided host lists**; with managed RDS, you typically use a single managed endpoint. Never copy SQLStates, MySQL session queries, or JDBC URLs verbatim to PostgreSQL.

### 2.4. Recovery layers

~~~mermaid
flowchart TD
  USER["Client web/mobile"] --> GW["Gateway timeout and backpressure"]
  GW --> API["Spring Boot on ACK / ECS"]
  API --> POOL["HikariCP lease / validate / evict"]
  POOL --> JDBC["MySQL Connector/J TCP + TLS"]
  JDBC --> ENDPOINT["RDS stable endpoint / optional proxy"]
  ENDPOINT --> DB["Current writable primary"]
  API --> IDEM["Idempotency ledger + outbox"]
  API -.-> MET["CloudMonitor + SLS + traces"]
  DB -.-> MET
  IDEM --> DB
~~~

HikariCP manages the pool **without knowing the business intent of the SQL just executed**. Gateway retries **cannot distinguish** whether a transaction committed before its response was lost.

## 3. Failover timeline

### 3.1. Steps and failure windows

~~~mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant A as Spring Boot
  participant H as HikariCP
  participant DB as RDS old primary
  participant HA as RDS HA controller
  participant NEW as New primary
  C->>A: POST order + Idempotency-Key
  A->>H: getConnection()
  H-->>A: Reused physical connection
  A->>DB: INSERT order in TX
  HA->>NEW: Promote standby to primary
  DB--xA: Socket reset / ACK lost
  A-->>C: Retry-later or unknown outcome
  H->>H: Mark broken connection for eviction
  H->>NEW: New connection via RDS endpoint
  NEW-->>H: Ready JDBC session
  A->>NEW: Query durable order by business key
  NEW-->>A: Current order state
~~~

This diagram is logical: failover can strike before insert, after commit, or during pool acquire; **never assume every connection fails instantaneously**.

### 3.2. Request types and impact

| Request | Failover timing | Possible outcome | Safe action |
| --- | --- | --- | --- |
| Read-only `SELECT` | Before sending | Cannot borrow connection | Bounded retry on a new connection |
| Read-only `SELECT` | Mid-stream | Partial result/connection reset | Discard partial data; retry full query per consistency contract |
| `INSERT/UPDATE` before commit | Session drops | DB usually rolls back, though caller may be unsure of timing | Query state if outcome cannot be classified |
| `COMMIT` response lost | Commit may have succeeded on DB | **UNKNOWN** | Look up by idempotency/business key and reconcile |
| Read-only replica query | Replication lag after switch | Misses latest write | Query primary/stronger consistency; never blindly recreate |

### 3.3. Logical vs physical connections

The `java.sql.Connection` returned by HikariCP is a **proxy handle**; calling `close()` returns the handle to the pool rather than necessarily closing TCP. Failover can leave idle broken sockets, threads hung on dead sockets, or a live proxy frontend whose backend switched. **Never store a `Connection` in a singleton/static field**, and never carry a half-completed transaction over to another connection.

## 4. Endpoints, DNS, and database roles

### 4.1. Use endpoints, not IPs

For RDS MySQL, endpoints look like `rm-xxx...rds.aliyuncs.com`—always copy the **real hostname and port** from the RDS Console. After a switchover:

- The endpoint hostname usually **remains unchanged**.
- Behind-the-scenes IPs **can change**; never hardcode IPs discovered via `nslookup`.
- **Open JDBC connections** do not re-query DNS; only new connections resolve again.
- The JVM's **DNS cache**, CoreDNS/node-local DNS, and OS resolvers each have their own TTLs.
- Use the **private VPC endpoint** when ACK/ECS and RDS topology permits; never expose RDS publicly just to "reconnect easier".

### 4.2. JVM DNS caching: configure at the right layer

The JDK provides Java security properties **`networkaddress.cache.ttl`** and **`networkaddress.cache.negative.ttl`**. Overly long TTLs can keep **new sockets connecting to the old IP** after failover; overly short TTLs increase DNS lookup load. Per Oracle, defaults depend on JDK implementation and security policy.

~~~properties
# Example Java security properties override in managed runtimes.
# ONLY apply after confirming DNS caching is an actual bottleneck.
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
~~~

These are **Java security properties**, not `application.yml`; do not assume passing `-Dnetworkaddress.cache.ttl=30` works identically across all JVMs. Configure via startup security files/overrides per JDK docs, and check CoreDNS/NodeLocal DNS on ACK. **Lowering DNS TTL does not force old idle JDBC connections to reconnect**; you still need pool validation/eviction and driver exception handling.

### 4.3. Choosing RDS/PolarDB endpoints by purpose

| Endpoint | Path | Notes |
| --- | --- | --- |
| **RDS instance endpoint** | Managed primary/secondary topology | Standard RDS app connection; never pin current IP |
| **RDS proxy endpoint** | Frontend proxy → backend RDS | Read/write split; persistent connections have edition/proxy restrictions |
| **PolarDB primary endpoint** | Direct to current primary | Direct read/write; failover still causes transient errors |
| **PolarDB cluster endpoint** | PolarProxy → primary/read-only nodes per policy | Replication/consistency/read routing affects read-after-write |
| **RDS PostgreSQL managed endpoint** | Primary/standby HA service | Use pgJDBC with its own semantics |

**Never build a custom multi-host JDBC URL from two primary/standby IPs** if those nodes are not documented stable endpoints. **Never expect `@Transactional(readOnly=false)` to make a read-only endpoint writable.**

### 4.4. Same-Region HA is not cross-Region DR

Cross-Region DR can involve separate endpoint switches, replication checkpoints, RPO/RTO, split-brain prevention, and **business reconciliation**. If Region A fails before changes replicate, Region B may lack committed rows; merely pointing `jdbcUrl` to B **does not guarantee zero data loss**. Backups/PITR are likewise separate mechanisms that automatic failover cannot replace.

## 5. Timeouts govern failure detection and reconnection

### 5.1. Do not confuse JDBC and pool timeouts

| Parameter | Unit | Scope |
| --- | --- | --- |
| MySQL Connector/J `connectTimeout` | **ms** | TCP socket connect timeout |
| MySQL Connector/J `socketTimeout` | **ms** | Socket read timeout; not the whole transaction deadline |
| Connector/J `tcpKeepAlive` | boolean | OS TCP keepalive; does not replace query timeout |
| HikariCP `connectionTimeout` | **ms** | Time caller waits for the **pool to lend a connection** |
| HikariCP `validationTimeout` | **ms** | Time to check connection liveness; must be less than `connectionTimeout` |
| HikariCP `maxLifetime` | **ms** | Max connection age in pool; never forcefully kills an in-use connection |
| HikariCP `keepaliveTime` | **ms** | Pings **idle** connections; must be less than `maxLifetime` |
| HikariCP `idleTimeout` | **ms** | Retires idle connections when the pool shrinks |
| JDBC `Statement.setQueryTimeout` | **s** | Driver-level SQL statement timeout |
| Spring TX timeout | **s** | Framework transaction budget per integration |
| Gateway HTTP timeout | duration | Caller's total response budget |

**Common mistake:** raising `spring.datasource.hikari.connection-timeout` from 3s to 30s **only extends pool wait time**; it leaves driver `connectTimeout` unchanged. A thread already holding a connection can still hang up to `socketTimeout`.

### 5.2. Official guidance for RDS MySQL

In the Alibaba Cloud FAQ for **Manage primary/secondary switchover**, for certain OLTP workloads the docs suggest **`connectTimeout` 1–2 seconds and `socketTimeout` 60–90 seconds** to prevent infinite hangs. **This is not mandatory** for an HTTP API with a 2-second SLO: waiting 60 seconds on a socket read holds transaction threads long after the client timed out. Enforce **business deadlines, query timeouts, bulkheads/cancellation**, and unknown-outcome reconciliation.

### 5.3. Why adding two timeouts does not equal total request time

~~~text
Client budget 3s
  -> pool acquire (Hikari connectionTimeout)
  -> hostname resolution, TCP connect, TLS/auth
  -> SQL write or read (driver socketTimeout)
  -> transaction commit ACK
  -> optional retry/backoff on a NEW transaction
~~~

Steps can overlap, reused connections skip TCP connect, socket read timeouts apply per read operation, and retries multiply budgets. **Never assume `connectTimeout=2s` + `socketTimeout=15s` caps the total call at ≤17 seconds.**

### 5.4. HikariCP validation and idle keepalive

- JDBC4 `Connection.isValid(timeout)` lets HikariCP validate physical connections before reuse; `connection-test-query` is unnecessary when the driver supports it properly.
- `validationTimeout < connectionTimeout` (required by HikariCP); setting it too low can trigger false rejections during failover.
- `keepaliveTime` pings only **idle connections**; it **cannot rescue an in-flight transaction** or detect whether a `COMMIT` succeeded.
- Once the pool flags a dead connection, it **evicts** it and attempts to open a new physical connection, though **availability depends on DB/network recovery**.
- Always return connection handles via `try-with-resources` or Spring TX lifecycles; never hold connections across threads or HTTP requests.

### 5.5. Pool recovery model

~~~mermaid
stateDiagram-v2
  [*] --> Healthy
  Healthy --> Suspect: Broken socket or validation failure
  Suspect --> Evict: Confirm dead connection
  Evict --> Create: Remove and replenish
  Create --> Healthy: New primary reachable
  Create --> Wait: No endpoint/network yet
  Wait --> Create: Bounded retry/backoff
  Suspect --> Healthy: Connection still valid
~~~

This diagram models monitoring concepts, **not HikariCP's exact internal state machine**. Do not drain the whole pool just because one query raised a business validation error.

## 6. Configuring Spring Boot + HikariCP + MySQL Connector/J

### 6.1. Dependencies and versions

In Spring Boot 3.x, use `spring-boot-starter-jdbc` or `spring-boot-starter-data-jpa` alongside `com.mysql:mysql-connector-j`. Spring Boot auto-configures HikariCP as the default pool when present on the classpath.

~~~xml
<!-- Dependencies excerpt; let Spring Boot BOM manage versions. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>com.mysql</groupId>
    <artifactId>mysql-connector-j</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
</dependencies>
~~~

Do not mix the legacy `mysql:mysql-connector-java` artifact with `com.mysql:mysql-connector-j`, and do not override driver versions against the BOM without testing. Spring Boot 2.x/4.x, JDBC, and Hibernate require matching version matrices; **never** assume sample code is production-ready as-is.

### 6.2. `application.yml` and lab connection environment

~~~yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      pool-name: order-rds-lab
      maximum-pool-size: 12
      minimum-idle: 3
      connection-timeout: 3000       # ms: wait for pool slot
      validation-timeout: 1000       # ms: validate connection
      idle-timeout: 300000          # ms: retire idle if minIdle<maxPool
      max-lifetime: 1500000         # ms, 25 minutes
      keepalive-time: 120000        # ms, 2 minutes; ping idle
      initialization-fail-timeout: 1
  jpa:
    open-in-view: false
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
~~~

Example **lab environment values**, not real endpoints/credentials:

~~~text
DB_JDBC_URL=jdbc:mysql://rds-lab.internal.example:3306/learning_lab?connectTimeout=2000&socketTimeout=15000&tcpKeepAlive=true
DB_USERNAME=learning_app_lab
DB_PASSWORD=<injected-secret>
~~~

**The RDS host is an Alibaba Cloud-provided DNS endpoint, not a primary IP.** MySQL Connector/J `connectTimeout`/`socketTimeout` and Hikari `connection-timeout` all use **milliseconds**, yet **bound completely different stages**. Production requires TLS per version/endpoint, such as `sslMode=VERIFY_IDENTITY` with proper truststore and certificate hostname; never disable verification because proxy/RDS failover threw errors. Supply credentials via Kubernetes Secrets or Alibaba Cloud Secrets Manager with strict access control, never commit them to Git, and never expose `/actuator/env` publicly.

**Pool sizing note:** 12 connections per pod is illustrative; if HPA scales from 4 → 12 pods, the theoretical app maximum jumps from 48 → 144 connections. RDS also serves batch jobs, DBAs, and other services, so keep headroom. `minimum-idle=3` lets the pool shrink when quiet, though Hikari docs often recommend fixed-size pools (omitting `minIdle`) for throughput-sensitive workloads; choose based on workload profiles and DB quotas.

### 6.3. How each setting behaves

| Property | Lab value | Meaning |
| --- | ---: | --- |
| `maximum-pool-size` | 12 | Ceiling of physical connections for **one pool/pod** |
| `minimum-idle` | 3 | Keeps a baseline of idle connections while allowing scaling |
| `connection-timeout` | 3000ms | Max caller wait for a pooled connection |
| `validation-timeout` | 1000ms | Budget to check connection liveness; must be less than `connectionTimeout` |
| `idle-timeout` | 300000ms | Retires idle connections above `minIdle` |
| `max-lifetime` | 1500000ms | Retires old connections once no longer in use |
| `keepalive-time` | 120000ms | Pings idle connections; must be less than `maxLifetime` |
| `initialization-fail-timeout` | 1ms | Behavior if pool startup cannot acquire an initial connection |
| Connector/J `connectTimeout` | 2000ms | New TCP connection timeout |
| Connector/J `socketTimeout` | 15000ms | Socket read wait, not a transaction deadline |

**Numbers are lab values, not universal recommended defaults for every Alibaba Cloud instance.** HikariCP enforces constraints such as `validationTimeout < connectionTimeout` and `keepaliveTime < maxLifetime`. Recent versions enforce minimums like 30s on `maxLifetime` and 30s on `keepaliveTime` when enabled; never set a 100ms keepalive trying to "auto-reconnect" and cause a ping storm. **In-use connections are never severed mid-query by `maxLifetime`**; long-running SQL requires dedicated query/transaction timeout policies.

### 6.4. Startup while the database is failing over

- With `initializationFailTimeout > 0`, startup can fail if no connection is acquired within that period per Hikari semantics—appropriate for services useless without a DB.
- With a negative value, startup continues without a seed connection while subsequent requests fail; **readiness** must reflect this degraded state.
- If Flyway/Liquibase migrations run at startup, they still need the DB; tuning Hikari initialization **does not bypass migration dependencies**.
- **Liveness** should check process health rather than killing every pod during a temporary DB failover; **readiness** can check DB reachability if the service cannot handle traffic without it, using thresholds to prevent flapping.
- HPA/Kubernetes must avoid restarting/scaling pods en masse and opening 100% of pool connections simultaneously (reconnect storm).
- Do not set `minimum-idle=maximum-pool-size` on every pod merely to "warm connections" without measuring RDS switchover impact.

### 6.5. Connection lifecycle in Java

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class JdbcReadProbe {
    private final DataSource dataSource;

    public JdbcReadProbe(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean dbIsResponsive() throws Exception {
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement("SELECT 1");
             ResultSet rs = ps.executeQuery()) {
            return rs.next() && rs.getInt(1) == 1;
        }
    }
}
~~~

`try-with-resources` returns the JDBC connection to the Hikari pool, even on SQL exceptions. **Inside Spring transaction-managed methods**, let `JdbcTemplate`/`EntityManager`/transaction manager handle connections; never close a framework-bound connection manually.

~~~java
// ANTI-PATTERN: never store Connection/EntityManager in a singleton/static field.
class BadDao {
    static java.sql.Connection heldForever;
    // Not thread-safe, stale after failover, bypasses pool lifecycle.
}
~~~

If a connection breaks **mid-transaction**, never grab a different physical connection and try to finish the remaining SQL statements of the old transaction.

## 7. Detecting dead connections: JDBC exceptions and validation

### 7.1. Inspecting SQLState/vendor code/cause chains properly

SQLState class `08` denotes **connection exceptions**, such as `08001`, `08006`, and in some drivers `08007` (transaction resolution unknown). MySQL Connector/J may wrap network errors in `CommunicationsException`/`CJCommunicationsException`; Spring Data/JPA may wrap them further in `DataAccessException`/`PersistenceException`.

**Do not merely grep for the string `Communications link failure`.** Inspect:

- `SQLException#getSQLState()`, `getErrorCode()`.
- `getCause()`, `getNextException()` to find the root cause.
- Whether the operation is **read-only or mutating**, and whether the transaction reached `COMMIT`.
- `SQLTransientConnectionException` may be retried if idempotent; `SQLNonTransientConnectionException` usually signals config/permission problems to fix first.
- `40001`/deadlock permits retrying the **entire transaction** per DB contract, never retrying only the failing SQL statement.
- `28000`/AccessDenied and `42xxx`/syntax/schema errors **cannot be fixed by timeouts or infinite retries**.

### 7.2. Why not enable `autoReconnect`?

Oracle/MySQL Connector/J documents that `autoReconnect` (false by default) is not recommended because it causes **session state and data consistency issues** when apps fail to handle `SQLException` properly. A connection lost mid-transaction throws an error; reconnecting transparently before the next statement **does not** restore the original transaction.

~~~text
# ANTI-PATTERN — DO NOT COPY into production JDBC URLs:
autoReconnect=true
~~~

Do not enable `autoReconnectForPools` to dodge transaction idempotency. Let Hikari manage physical connections while the application drives **new transactions + state reconciliation**.

### 7.3. HikariCP validation and eviction

HikariCP uses JDBC4 `Connection.isValid(timeout)`; `connection-test-query="SELECT 1"` is unneeded when the driver implements validation properly.

- Validating a connection before lending it does not guarantee it **won't fail 5ms later**.
- `keepaliveTime` pings **idle** connections; it does not check whether an in-flight transaction committed.
- `maxLifetime` prevents sockets from aging past infrastructure idle timeouts, but cannot eliminate errors during failover.
- When Hikari observes a fatal connection failure and marks a physical connection broken, it evicts and replenishes based on capacity/DB availability.
- Hikari `softEvictConnections()` is an evidence-based operational action, not a default handler for every SQL error.
- If using **Druid**, Alibaba Cloud notes that older versions may fail to reconnect cleanly after switchover; consult docs and upgrade to a supported release rather than applying Hikari settings to Druid.

### 7.4. Pool exhaustion vs failover

| Symptom | Hypothesis | Checks |
| --- | --- | --- |
| Hikari `Connection is not available...` | Pool active slots full, leaks, or DB down | Active/idle/pending + root failure |
| `SQLState 08xxx` | Broken physical connection/network/failover | Switchover logs, RDS endpoint, DNS, TCP |
| `Too many connections` | App pods×pool exceeds DB quota | RDS current connections, HPA, other apps |
| Stale socket after idle | LB/NAT/DB timeout differs from Hikari lifetime | Keepalive/maxLifetime/network metrics |
| Slow query with healthy connection | Locks/SQL/CPU/IOPS/replica lag | Slow query/lock analysis, RDS metrics |
| `Access denied` | DB username/password/whitelist/RAM secret rotation | Auth/SG/VPC; do not increase retries |
| `Read-only database` | Wrong endpoint/role/read replica | Current primary, proxy routing |
| `UnknownHostException` | DNS/endpoint issue or stale negative cache | DNS TTL, Console hostname |
| `SSLHandshakeException` | CA/certificate/SNI mismatch | TLS trust chain; never disable SSL |

**A pool-acquire timeout does not prove RDS is failing over.** The app might be leaking JDBC connections, slow SQL might be holding slots, or `maximum-pool-size` might be too small. Before enlarging the pool, separate **pending vs leased vs physical connection errors**.

## 8. Retry boundary: retry only a fresh, safe transaction

### 8.1. Mistake: retrying a single SQL statement inside a broken transaction

~~~java
// ANTI-PATTERN: after a connection error, the JDBC TX is no longer trustworthy.
@Transactional
public void badTransfer() {
    debitAccount();
    try {
        creditAccount();
    } catch (RuntimeException e) {
        creditAccount(); // May hit the same aborted connection/TX!
    }
}
~~~

**Rule:** Let the exception exit the **transaction boundary** so Spring rolls back if a connection remains (best effort), and then an **outer orchestrator** decides whether to retry the **entire business operation in a new transaction**. **Never retry non-DB external side effects** like payment captures or emails inside a transaction without provider idempotency.

### 8.2. Java read-only retry helper: only for safe queries

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;
import java.util.concurrent.ThreadLocalRandom;

public final class ReadOnlyRetryProbe {
    private final DataSource ds;

    public ReadOnlyRetryProbe(DataSource ds) {
        this.ds = ds;
    }

    public int run() throws SQLException, InterruptedException {
        SQLException last = null;
        for (int attempt = 1; attempt <= 3; attempt++) {
            try (Connection connection = ds.getConnection();
                 PreparedStatement ps =
                     connection.prepareStatement("SELECT 1");
                 ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new SQLException("No result");
                return rs.getInt(1);
            } catch (SQLException ex) {
                last = ex;
                if (!isConnectionFailure(ex) || attempt == 3) {
                    throw ex;
                }
                long baseMs = 100L * (1L << (attempt - 1));
                long jitterMs = ThreadLocalRandom.current().nextLong(50);
                Thread.sleep(baseMs + jitterMs);
            }
        }
        throw last;
    }

    private static boolean isConnectionFailure(SQLException ex) {
        for (SQLException next = ex; next != null;
             next = next.getNextException()) {
            String sqlState = next.getSQLState();
            if (sqlState != null && sqlState.startsWith("08")) return true;
            if (next instanceof SQLTransientConnectionException) return true;
        }
        return false;
    }
}
~~~

**Intentional limitations:**

- Runs only `SELECT 1`; **never** wrap `INSERT/UPDATE/COMMIT` blindly with this.
- Hikari pool-acquisition errors can wrap causes/SQLStates deeper in the chain; a production classifier must walk the entire cause chain.
- Allows at most **3 total attempts**, never infinite; callers need deadlines larger than or aligned with the business SLO.
- Preserves thread interruption by propagating `InterruptedException` rather than swallowing it.
- During failover, many pods retrying together can cause a reconnect storm: combine **per-service bulkheads, global rate budgets, and jitter**.

### 8.3. Retries with Spring `@Transactional`: interceptor ordering matters

- `@Transactional` works through a Spring AOP proxy. **Self-invocation** (`this.doWork()`) bypasses transactional advice.
- If `@Retryable`/Resilience4j Retry sits **inside** transaction advice, retries can execute on the **same broken transaction/persistence context**.
- Prefer **an outer retry orchestrator bean calling an inner transaction service bean**, so each call starts a fresh transaction.
- With `TransactionTemplate`, ensure each `execute` attempt creates a **new transaction boundary** rather than joining an already-broken outer `REQUIRED` transaction; use `REQUIRES_NEW` when business semantics demand it.
- With Hibernate/JPA after a severe `PersistenceException`, discard the broken persistence context/`EntityManager`.
- Test wiring and traces rather than assuming two annotations just work.

~~~java
// PSEUDOCODE showing two distinct Spring beans.
// Retry layer sits OUTSIDE TX. Not production code without
// idempotency, error classification, and transaction-boundary tests.
@Service
class OrderTxService {
    @Transactional
    public void performOneAttempt(CreateOrderCommand cmd) {
        // INSERT with unique tenant + business idempotency key.
        // No external network calls that cannot be rolled back.
    }
}

@Service
class OrderRetryFacade {
    private final OrderTxService txService;

    OrderRetryFacade(OrderTxService txService) {
        this.txService = txService;
    }

    public void submit(CreateOrderCommand cmd) {
        // Check previously committed order first by stable business key.
        // On error, classify SQLState and UNKNOWN commit outcome.
        // Then, if safe, call txService.performOneAttempt(cmd) again.
        // Every call goes through @Transactional proxy in separate bean.
    }
}
~~~

`CreateOrderCommand` is an **illustrative business type**, not from Spring or Alibaba SDKs; mutating retry logic is intentionally left unimplemented to avoid suggesting unsafe patterns.

### 8.4. Retry decision matrix

| Operation | Safe to retry after reconnect? | Conditions |
| --- | --- | --- |
| `SELECT 1` | Yes | Bounded attempts/new connection |
| `GET /courses` SELECT from primary | Usually yes | Account for snapshot/consistency |
| `SELECT ... FOR UPDATE` | Only in a new transaction | Old locks/transactions are gone |
| `INSERT order` with stable idempotency key | Yes after state lookup | DB unique constraint blocks duplicates |
| `UPDATE balance = balance - 100` | Never retry blindly | Could execute twice |
| CAS `UPDATE ... WHERE version=n` | Conditional | Atomic optimistic locking + expected version |
| `COMMIT` response lost | **UNKNOWN** | Query authoritative primary/ledger |
| DB migration DDL | Never auto-retry per request | DBA schema state/lock inspection |
| External payment API | Not via JDBC retry | Payment provider idempotency/lookup |
| ApsaraMQ publish | Outbox dispatcher retry | Fixed event ID, idempotent consumer |

### 8.5. Backoff + deadline and retry multiplication

~~~text
On DB connection loss:
  1. Reject/admit work according to business priority
  2. One retry owner, no gateway + app + DAO triple retry
  3. New connection and new transaction on each safe attempt
  4. Exponential backoff with bounded jitter
  5. Total request deadline checked before every attempt
  6. Unknown COMMIT -> verify business state; never assume rollback
  7. Max attempts exhausted -> PENDING / RETRY_LATER / incident
~~~

If three tiers—**client/gateway/DAO**—each allow **3 total attempts**, one business request can trigger **3×3×3=27** backend attempts. With **3 retries after the initial attempt**, worst-case becomes **4×4×4=64 attempts**. While RDS promotes a new primary, retry storms **lengthen** recovery instead of shortening it.

## 9. Lost `COMMIT` ACK: data safety comes first

### 9.1. Why you cannot conclude rollback from a timeout

~~~mermaid
sequenceDiagram
  participant A as Java order-service
  participant OLD as RDS old primary
  participant HA as RDS HA controller
  participant NEW as RDS new primary
  A->>OLD: BEGIN; INSERT order
  A->>OLD: COMMIT
  OLD->>OLD: May durably commit
  OLD--xA: Response lost / socket reset
  HA->>NEW: Promote and recover
  Note over A: Outcome UNKNOWN, not automatically ROLLED_BACK
  A->>NEW: New connection; SELECT by stable business key
  NEW-->>A: Row found / not found / temporarily unavailable
~~~

If the DB never received `COMMIT`, dropping the session causes a rollback. If the DB committed `COMMIT` and the response packet was lost, the row **already exists**. Both appear to the client as `SQLState 08xxx`/socket reset. **Applications must never generate a new `orderId` or `paymentAttempt` on retry without verifying first.**

### 9.2. Business idempotency schema for orders

~~~sql
-- For MySQL lab only; run with approval, never in production.
CREATE TABLE orders (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL,
  course_id VARCHAR(64) NOT NULL,
  request_hash BINARY(32) NOT NULL,
  status VARCHAR(24) NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_tenant_request (tenant_id, idempotency_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
~~~

Rules:

1. The client sends a **stable `Idempotency-Key` for one business attempt**; the server scopes the key by **authenticated tenant**, never raw headers alone.
2. The server hashes the **canonical payload**; same key with a different payload returns **409** or a policy error.
3. In a single RDS transaction, insert `orders` with unique `(tenant_id, idempotency_key)` alongside local business rows.
4. If `COMMIT` response is lost, **reconnect and `SELECT`** by key on the **current writable primary**, never relying on an eventually consistent replica as final proof.
5. If the row exists and the payload matches: return the existing `order_id`/`status` without inserting a new order.
6. If the row is missing while the DB/replica/cutover is still unstable: return **PENDING / RETRY_LATER** and reconcile rather than generating a new key.
7. When retrying an insert with the same key, the DB **unique constraint** stops duplicate writes; handle duplicate-key errors with a **lookup**, not an endless 500.
8. External payment/email side effects require **their own provider idempotency keys** or a durable outbox.

### 9.3. `@Transactional` behavior when connections drop

- Spring attempts rollback on exception, yet if the socket is already dead, **rollback itself can fail**.
- Commit failures typically occur **after the business method has returned**, inside the transaction interceptor. A `try/catch` inside the method misses commit exceptions.
- Place retry and unknown-outcome handling **outside the transaction proxy**.
- Never add `@Transactional(noRollbackFor=SQLException.class)` to "keep the connection"; once the physical session dies, annotations cannot fix commit/rollback status.
- With JPA, discard the broken `EntityManager`/session rather than calling `flush()` and retrying on the same persistence context.
- Do not assume RDS failover guarantees data loss; check authoritative state and the HA contract.

### 9.4. From RDS commit to ApsaraMQ: transactional outbox

When order creation must emit `OrderCreated`:

~~~mermaid
sequenceDiagram
  participant API as Spring Boot
  participant DB as RDS MySQL
  participant PUB as Outbox dispatcher
  participant MQ as ApsaraMQ
  participant CON as Enrollment consumer
  API->>DB: BEGIN; insert order + outbox event
  DB-->>API: COMMIT (may lose ACK)
  API->>DB: Reconcile key if unknown
  PUB->>DB: Claim PENDING outbox rows
  PUB->>MQ: Publish stable event_id
  MQ-->>PUB: ACK or timeout UNKNOWN
  PUB->>DB: Mark SENT after ACK
  MQ->>CON: Deliver at least once
  CON->>CON: processed_event unique key + business DB commit
  CON-->>MQ: ACK after DB commit
~~~

An **outbox** in the same local transaction prevents losing event intent between RDS commit and MQ publish. If the broker ACK is lost or the dispatcher crashes before marking `SENT`, a **duplicate message** can be published; the consumer inbox/unique business key prevents **duplicate business effects**.

Never generate a new `event_id` on retries. For external payments, a provider charge that succeeded **cannot be undone by an RDS rollback**; rely on provider idempotency/transaction lookup and reconciliation.

### 9.5. Scenario classification table

| Failover point | DB order state | Caller response | Action |
| --- | --- | --- | --- |
| Before `BEGIN` | Not created | Error | Safe retry with same key |
| After `BEGIN`, before DML | Not created | Error | Safe retry with same key |
| After DML, before commit | Likely rolled back on disconnect | Error | Query by key if state uncertain |
| Commit processed, ACK lost | **Row exists** | Timeout/503 | Lookup, return existing result, no double insert |
| Commit + outbox done | Order/event intent durable | HTTP timeout | Query by key, let dispatcher continue |
| Consumer committed, ACK lost | Business effect committed | Redelivery | Durable consumer dedupe |
| DR Region B behind Region A | Row may not have replicated | No row in B | **Never** assume uncommitted in A; check RPO/replay |

### 9.6. Business takeaway

**A connection pool can recover from failover, yet it cannot tell you whether the customer was charged.** Guarantee correctness via:

- Stable business keys, unique constraints, and ledgers.
- Authoritative primary state lookups after unknown outcomes.
- Transactional outbox/inbox for events.
- Bounded retry budgets, operator alerts, and scheduled reconciliation.
- Realistic RPO/RTO aligned with HA/DR product scope rather than promising zero-RPO under every fault.

## 10. RDS MySQL database proxy: persistent connections do not preserve all transactions

### 10.1. Frontend socket and backend session are two separate things

A **database proxy** sits between the application and the RDS database:

~~~mermaid
flowchart LR
  APP["Spring Boot / HikariCP"] --> FRONT["Proxy frontend JDBC/TCP session"]
  FRONT --> PROXY["RDS MySQL Database Proxy"]
  PROXY --> BACK["Proxy-to-database backend connection"]
  BACK --> OLD["Old primary"]
  FAIL["Failover"] -.-> PROXY
  PROXY --> NEW["New primary"]
  FRONT -.-> KEEP["Frontend socket may survive if eligible"]
  TX["Active TX / session state"] -.-> RISK["Not guaranteed to survive"]
~~~

The **Configure persistent connections** documentation (updated **2026-10-12**) explains that the proxy can preserve the **frontend connection** during backend node transitions in eligible scenarios. However, **keeping the frontend TCP socket alive does not preserve transaction state on the MySQL server**.

### 10.2. Key restrictions per official documentation

RDS MySQL persistent connections depend on **engine version, RDS edition, storage type, proxy type, and proxy version**:

- For **planned switchovers**, eligible proxies can keep frontend connections persistent.
- For **unplanned failovers when the primary fails**, docs distinguish: **dedicated database proxies** support persistent connections across both switchovers and failovers per the product matrix; **general-purpose proxies** support switchovers only.
- **Active/uncommitted transactions** are not preserved across a backend switch: if an active transaction remains when the blocking period expires, the proxy can terminate the connection and the DB rolls back uncommitted work.
- **Incomplete result sets**, connections holding temporary tables, `LOAD DATA`, `change user`, binlog subscriptions, and certain session functions may not survive or behave differently.
- User-defined session variables can become **invalid** when the proxy re-establishes the backend session.
- `CONNECTION_ID()`/thread ID can change even while the frontend connection stays open; never use MySQL thread IDs as durable business identities.
- **Write requests are not guaranteed to succeed during failover**, even with persistent connections enabled; idempotency and reconciliation remain mandatory.

**Never assume "enabling persistent proxy = 0 SQL errors".** Always check the feature matrix and restrictions for your **exact edition and proxy version**.

### 10.3. The proxy can keep the socket while losing session state

Example transaction:

~~~sql
START TRANSACTION;
UPDATE account_balance SET balance_minor=balance_minor-1000
WHERE account_id='learner-lab-7' AND balance_minor>=1000;
-- Proxy/primary failover strikes right here.
COMMIT;
~~~

If the backend session disappears, the application has no guarantee whether `COMMIT` executed or rolled back. A surviving frontend socket **does not** resume the prior transaction on the new primary. Handle via **unknown-outcome lookup and unique ledgers** per Section 9.

Avoid relying on session-scoped state such as `SET @tenant_id=...` or temporary tables spanning transaction boundaries. When session properties (time zone, isolation, charset) are needed, configure **`connectionInitSql`** or ORM/Hikari init/transaction settings purposefully and verify behavior with the proxy; never run arbitrary init SQL to "reset" everything blindly.

### 10.4. When should you use a proxy?

| Scenario | How the proxy helps | What the app must still do |
| --- | --- | --- |
| Supported HA switchover | Reduces frontend disconnects | Handle active TX errors/unknown outcomes |
| Read/write splitting | Distributes reads with consistency levels | Read-after-write routing, replica lag policy |
| Many client connections | Proxy pooling/connection management | Cap Hikari pools/pods and DB `max_connections` |
| Credential rotation | Backend connection orchestration (feature-dependent) | Verify auth and session re-auth |
| Cross-AZ database availability | Decouples from node IPs | Test AZ failures and app RTO |
| Cross-Region DR | **Does not replace DR replication** | RPO/RTO, endpoint orchestration, data reconciliation |

General-purpose proxies have different pricing from dedicated proxies; **never assume every proxy is free**. Check Cost Center, edition, proxy node count, and region-specific billing.

### 10.5. Inspecting the proxy in the Console

1. Open **ApsaraDB RDS Console → instance → Database Proxy** on an authorized instance.
2. Record **proxy type (general-purpose/dedicated)**, version, endpoint, edition, storage engine, and **Persistent Connection** status.
3. Verify prerequisites in product docs (planned switchover vs failover differ).
4. Confirm the app uses the **actual proxy endpoint**, not the **RDS direct endpoint**; enabling a proxy does nothing if the app still points directly.
5. Check read/write routing, session consistency, and connection limits.
6. Never toggle proxy settings on production just to test failover; use labs and approved change windows.
7. In a lab, test **active transactions**, idle connections, and incomplete result sets separately to observe limits firsthand.
8. Record root cause and recovery evidence rather than stopping at "client TCP never disconnected".

## 11. Read/write splitting, replica lag, and state after promotion

### 11.1. "Read succeeded" does not mean "saw latest write"

With RDS read-only replicas or PolarDB cluster endpoint read/write splitting, reads can hit replicas. After failover:

- A new primary is promoted; read-only nodes may resync or change roles.
- A read query can observe **stale state** if routing/consistency isn't controlled.
- In saga/order workflows, querying a replica to verify an `Idempotency-Key` **may miss a freshly committed order** that already exists on the primary.
- The app might create duplicates if it treats "row missing on lagged replica" as "not committed" and triggers another charge.
- Never infer from `@Transactional(readOnly=true)` that the proxy automatically picks "the right up-to-date replica without losing writes" across all products.

### 11.2. Stale read diagram and mitigation

~~~mermaid
sequenceDiagram
  participant API as Order service
  participant P as RDS current primary
  participant R as Read replica
  API->>P: INSERT order; COMMIT
  P-->>API: Connection response lost
  P-->>R: Replication delayed
  API->>R: SELECT by idempotency key
  R-->>API: No row yet (stale)
  Note over API: Danger: false "not committed" conclusion
  API->>P: Query authoritative primary
  P-->>API: Row exists
  Note over API: Return existing order, no duplicate payment
~~~

**To reconcile an unknown commit, query the current primary / strong-consistency path** alongside durable uniqueness constraints. If the primary is unreachable, return `PENDING` or schedule a delayed state check rather than declaring the row missing.

### 11.3. RDS direct endpoint vs proxy read/write?

| Workload type | Preferred route to consider | Reason |
| --- | --- | --- |
| Create/Update payment/order | Primary/write-capable endpoint | Strongest correctness; unique keys/transactions |
| Read order right after write | Primary or documented session/strong consistency | Avoids replica lag |
| Catalog search tolerating a few seconds of lag | Read replica/cluster endpoint read splitting | Scales reads, offloads primary |
| Reconciliation after `COMMIT` timeout | Authoritative primary | Never trust stale replicas |
| Heavy analytics export | Dedicated read-only endpoint or warehouse | Avoids starving transactional primary |
| Background metadata polling | Cache/replicas per TTL | Reduces primary DB load |
| Schema migrations | DBA-managed primary path | Never run DDL on read-only routes |

For **PolarDB cluster endpoints**, the **Read/write splitting** docs explain that the proxy routes writes to the primary and reads per selected nodes/consistency settings. Verify **session consistency/strong consistency** for your edition/mode; never assume all cluster-endpoint reads are universally causal-consistent.

### 11.4. Application routing is not role election

If an app maintains separate `writeDS` and `readDS` DataSources:

- Configure DataSources using **documented endpoints**, never arbitrary primary/replica node IPs.
- When the primary switches, writes still go to the **write endpoint**; never guess new nodes from `SHOW SLAVE STATUS`.
- Read-after-write flows and invariant-checking transactions should use the write DataSource; avoid hopping across two connections within one logical transaction without a consistency guarantee.
- Never parse SQL strings naively to split read/write: `SELECT ... FOR UPDATE` is a **locking read** requiring the primary, and stored procedures can write data too.
- Track replica lag, consistency policies, and request priorities via metrics.

### 11.5. Read replica catch-up delay is not data loss

A lagging replica catching up may omit recent rows without the primary having lost any data. By contrast, when DR Region B is promoted after Region A fails, a real **RPO gap can exist** under asynchronous replication. Distinguish **replication lag in an HA cluster** from **RPO after a real DR cutover**; measure both against product contracts.

## 12. Spring Boot/ACK resilience: preventing reconnect storms

### 12.1. RDS recovery does not mean the application has recovered

Suppose RDS fails over for 20 seconds. As soon as the new primary accepts connections, 12 Spring Boot pods each with max 30 Hikari connections can simultaneously open **up to 360 sockets**, plus batch jobs and traffic retries. If the DB's `max_connections`, CPU, memory, or TLS handshake capacity is smaller than that burst, the cluster can collapse **immediately upon recovery**.

Combined defenses:

- **Bounded pool size** per pod leaving **headroom for DBA/batch/other services**.
- Appropriate `minimumIdle`/warm-up, avoiding opening 100% of pools simultaneously against a fragile DB.
- **Circuit breaker** on the service dependency to fail fast while the DB is unhealthy.
- **Bulkhead** capping threads/requests waiting on the DB.
- **Exponential backoff + jitter** so retries stagger over time.
- **Queues/outboxes** for long or eventual work with bounded backlogs and admission control.
- **Application-level deadlines** shorter than user timeouts; never hold connections for requests the client already abandoned.
- Monitor DB + pool at both **node/pod and cluster-aggregate** levels.

### 12.2. Using Little's Law to quantify pool pressure

\[
L = \lambda W
\]

- `L`: average number of in-flight queries/work units.
- `λ`: accepted work throughput per second.
- `W`: average DB operation duration (seconds).

Suppose the app normally runs **150 DB operations/s** with mean latency **120ms**:

\[
L_{\text{normal}}=150\times0.12=18.
\]

During failover/overload, mean latency climbs to **1.5 seconds** while the app keeps admitting 150/s:

\[
L_{\text{degraded}}=150\times1.5=225.
\]

If 6 pods × 12 Hikari connections yield only **72 connections** total (shared with other services), a concurrency demand of 225 causes **pending pool waits, timeouts, and retries**. Raising `connectionTimeout` from 3s to 30s merely stretches the waiting queue; instead, enforce **admission control**, throttle arrival rate, and recover gradually.

**Little's Law is a steady-state average**, not exact p99 or peak connection count. Test RDS row locks, transaction durations, batch jobs, and HPA distribution in staging.

### 12.3. Bounded DB access and load shedding

~~~java
// Synchronous Spring MVC/Spring Boot pseudocode, NOT a
// distributed limiter. Each pod gets 12 slots for heavy operations.
import java.util.concurrent.Semaphore;

public final class DbAdmissionGate {
    private final Semaphore slots = new Semaphore(12, true);

    public <T> T withSlot(java.util.concurrent.Callable<T> work)
        throws Exception {
        if (!slots.tryAcquire()) {
            throw new IllegalStateException("DB_BUSY_RETRY_LATER");
        }
        try {
            return work.call();
        } finally {
            slots.release();
        }
    }
}
~~~

This is **structural pseudocode**; do not leak `IllegalStateException` directly to clients as HTTP 500. In production, map it to **503 Service Unavailable**/429 per API contract with `Retry-After` and bounded retries. This semaphore is **per JVM/pod**, not global; cluster capacity scales with HPA. In reactive R2DBC apps, never block the event loop with blocking semaphores or synchronous JDBC calls.

### 12.4. Kubernetes liveness/readiness during DB failover

- **Liveness** should check that the service process is not deadlocked; **never make liveness execute heavy DB queries every 5 seconds**, or DB outages trigger cascading crash/restart storms.
- **Readiness** can depend on DB health if the service cannot serve requests; add hysteresis/rate-limiting to keep replicas from flapping together over one RDS outage.
- If serving cached read-only catalog data, certain endpoints may stay up when the write path is down; readiness and gateway routing should reflect **degraded mode**.
- **Startup probes** cover slow warm-ups or migrations; never bypass startup checks pretending the DB is healthy.
- **Graceful shutdown** on ACK scale-down: stop taking traffic, finish in-flight work within budget, and release pool connections.
- Use pod anti-affinity/topology spread across Availability Zones so services retain healthy replicas if an AZ drops, though RDS failover still triggers reconnects.

### 12.5. Circuit breakers cannot help if underlying retries are unbounded

Opening a circuit breaker when DB connection failures spike reduces load on RDS. However, if callers run **30 SQL retries inside a JDBC wrapper**, an HTTP-route breaker never sees that amplified load. Designate **one retry owner**, track attempts, cap half-open probes, and apply backoff. For payments/orders during DB outages, **never return fake success**; return 503, or 202 only if **processing intent was durably persisted** elsewhere by design.

### 12.6. Tuning timeouts by operation class

| Operation | Suggested policy | Rationale |
| --- | --- | --- |
| Simple read/status | Short connect/read, bounded retry | Few side effects, safe to retry |
| Order insert/commit | Idempotency, status lookup, no blind retry | Unknown commit outcome |
| Long report `SELECT` | Dedicated query timeout, pool isolation | Avoids starving transactional threads/DB |
| Batch job | Longer budget, queue/backoff, checkpoints | Never hold an HTTP client waiting |
| Admin migration | DBA-run, separate connection/maintenance window | Never auto-retry DDL in web requests |
| Payment provider callback | Durable ledger, provider idempotency | External side effects cannot roll back |

## 13. Observability: knowing precisely which layer recovered

### 13.1. At least four dashboards

| Layer | Metrics | Purpose |
| --- | --- | --- |
| **Alibaba RDS** | Role/switchover logs, connections, QPS/TPS, CPU, IOPS, disk, replication lag | Track failover progress and remaining bottlenecks |
| **HikariCP per pod** | Active/idle/pending connections, max pool, acquire p95, timeout count | Spot stale/full pools and replenishment |
| **JDBC/Spring** | SQLState `08` errors, connect/socket read timeouts, TX rollback/commit unknown, retry attempts | Separate network faults from business SQL issues |
| **Business/E2E** | Order completion, duplicate charge count, outbox oldest pending, enrollment lag, reconciliation count | Prove users are served accurately |

Additional system signals:

- **CoreDNS/JVM DNS cache:** re-resolution timing, hostname/IP pointing to current primary.
- **VPC/NAT/SG:** egress drops, DNS/resolver errors, AZ network paths.
- **Spring API:** accepted RPS, 503/504, p95/p99, circuit open, bulkhead rejections.
- **Proxy:** frontend/backend connections, proxy node health, persistent eligibility.
- **PolarDB:** primary role, read/write routing, replica lag, PolarProxy failover.
- **CloudMonitor/SLS/APM:** correlate `requestId`/`traceId`, Region, DB instance/endpoint, and primary switch timestamp.
- **Cost Center:** RDS instance/proxy, ACK/ECS nodes, logs, cross-AZ traffic, and backups.

### 13.2. Structured logging without leaking data

~~~json
{
  "trace_id": "trace-lab-44ad",
  "service": "order-service",
  "db_product": "ApsaraDB RDS for MySQL",
  "db_instance": "rds-lab-instance-alias",
  "endpoint_type": "instance-private",
  "pool": "order-rds-lab",
  "operation": "CreateOrder",
  "attempt": 2,
  "jdbc_sqlstate": "08006",
  "db_failure_stage": "commit_response_unknown",
  "business_key_hash": "sha256-redacted",
  "action": "RECONCILE_ON_PRIMARY",
  "retryable": false,
  "eventual_status": "PENDING"
}
~~~

**This is a reference log schema**, not automatic output from Hikari or Alibaba. Never log **raw DB passwords, access tokens, full JDBC URLs with credentials, PII SQL bind parameters, payment details, or sensitive outbox payloads**. Log hashed keys or sanitized statement IDs; enforce retention and least-privilege log access.

### 13.3. Measurable SLOs

| SLO/KPI | Illustrative target | Evidence |
| --- | --- | --- |
| DB reconnect first successful query | < 60s from switchover event | Probe & switchover timeline |
| HTTP request failure spike | < 1 minute | 5xx, accepted RPS |
| Hikari pending connection age | < 3 seconds when healthy | Pool metrics p95 |
| Reconnect storm attempts | Within DB capacity/quota | New connections/s + RDS CPU |
| Unresolved unknown commits | 0 after reconciliation window | Business idempotency ledger |
| Duplicate payment/order effects | **0** | Unique constraints/payment ledger |
| Outbox oldest pending event | < 30 seconds when healthy | RDS outbox monitor |
| Replica read lag | Per product consistency SLO | Replication metric |
| DR RPO/RTO | Per approved design | Drill + checkpoint evidence |

**Figures like 60s/3s/30s are examples** for setting targets, not Alibaba Cloud guarantees. Agree on SLOs per workload and edition; failovers are rare, so run scheduled incident drills and measure end-to-end.

### 13.4. Capture before, during, and after failover

- **T−5 minutes:** pool connections, DB role/endpoint, healthy baseline, open transactions.
- **T=0:** switchover event/timestamp logged in RDS Console/CloudMonitor.
- **T+1..N:** connection failures/validations, DNS re-resolution, retries, new primary status.
- **T+N:** first successful query, first successful write, p95 recovery, circuit half-open → closed.
- **T+N+reconcile:** unknown commits resolved, outbox drained, zero duplicate effects.
- **Postmortem:** measured RTO, impacted users, error budget, cost, and action items.

Never declare "business is back to normal" solely because the console says "RDS Running": pools may still hold stale sockets or event consumers may still be catching up.

## 14. Lab A — Simulating connection loss and unknown `COMMIT` locally

### 14.1. Goals and safety

**Requires no Alibaba credentials and never touches production RDS.** Lab A uses a **fake repository** and **business idempotency key** to prove that **"did not commit"** and **"committed but response lost"** produce the exact same exception at the caller. This is a **business-level simulation**, not an exact simulation of InnoDB replication or HA protocols.

Goals:

1. Retrying after a lost response reuses the **exact same business key**.
2. If data committed before the exception, the system **never inserts a second row**.
3. If the first attempt never committed, the retry creates the row **once**.
4. Never assume "rollback succeeded" just because `SQLException` was caught.
5. Every test is standalone, deterministic, and makes zero cloud API calls.
6. Build on this lab concept later with **Hikari/Connector/J** in staging.

### 14.2. Java test double showing both failure windows

~~~java
import java.sql.SQLException;
import java.util.HashMap;
import java.util.Map;

public final class CommitAckLossSimulation {
    enum FailureMode { BEFORE_COMMIT, AFTER_COMMIT_RESPONSE_LOST }

    static final class FakeDatabase {
        private final Map<String, String> committedOrders = new HashMap<>();

        String create(String idempotencyKey, String orderId, FailureMode mode)
            throws SQLException {
            // In real DB: UNIQUE(tenant_id, idempotency_key).
            String existing = committedOrders.get(idempotencyKey);
            if (existing != null) return existing;

            if (mode == FailureMode.BEFORE_COMMIT) {
                throw new SQLException("network dropped before commit", "08006");
            }

            // Fake "DB commit" happened.
            committedOrders.put(idempotencyKey, orderId);
            // Simulate lost COMMIT ACK.
            throw new SQLException("COMMIT ACK lost", "08007");
        }

        String findByKey(String key) {
            return committedOrders.get(key);
        }

        int rowCount() {
            return committedOrders.size();
        }
    }

    static String recover(FakeDatabase db, String key, String orderId,
                          FailureMode mode) throws SQLException {
        try {
            return db.create(key, orderId, mode);
        } catch (SQLException uncertain) {
            // NEW CONNECTION + SELECT BY BUSINESS KEY in real RDS.
            String found = db.findByKey(key);
            if (found != null) return found;

            // Fake DB is deterministically available here. In production:
            // wait for PRIMARY recovery and do not conclude from stale replica.
            return db.create(key, orderId, FailureMode.AFTER_COMMIT_RESPONSE_LOST);
        }
    }

    public static void main(String[] args) throws Exception {
        for (FailureMode mode : FailureMode.values()) {
            FakeDatabase db = new FakeDatabase();
            String key = "tenant-lab-1/enroll-attempt-1001";
            try {
                recover(db, key, "order-lab-1001", mode);
            } catch (SQLException retryAckLost) {
                // Simulate retry also committed but ACK lost: reconcile again.
                if (db.findByKey(key) == null) throw retryAckLost;
            }
            if (db.rowCount() != 1) {
                throw new AssertionError("Expected exactly one committed order");
            }
            System.out.println(mode + ": one business order (PASS)");
        }
    }
}
~~~

**This is a pure in-memory Java test double**, not production JDBC code. A `HashMap` is neither durable nor thread-safe; **real DBs require unique constraints**, transactions, auth/tenant scoping, and primary lookups after failover. The lab proves that **"`SQLException` on `COMMIT`" does not carry enough information to decide whether to repeat an operation**.

### 14.3. Additional test cases

| Test | Fault injected | Result to prove |
| --- | --- | --- |
| A1 | Exception before transaction commit | Retry with same key creates at most one row |
| A2 | Commit succeeds, ACK response lost | Lookup finds row, never creates a second row |
| A3 | Two concurrent attempts with same key | DB unique constraint picks one winner; simple fake `HashMap` is **insufficient** |
| A4 | Same key, different payload | 409/semantic error, never returns wrong order |
| A5 | Read-only `SELECT` timeout | Bounded retry on new connection |
| A6 | Connection fails validation | Pool evicts socket and health metrics increment |
| A7 | Stale read replica | Never conclude "order does not exist" from replica |
| A8 | Outbox publisher ACK lost | Consumer dedupes by event ID |
| A9 | Client cancels request after DB commit | Operation may still exist; query status |
| A10 | Retry budget exhausted | Returns `RETRY_LATER`/`PENDING`, never fakes business success |

### 14.4. Why fake tests are not enough

Fakes cannot test **MySQL Connector/J TCP/read timeouts**, **HikariCP eviction**, **RDS DNS cutover**, **proxy persistent connections**, **XA/Seata**, or **real DB isolation**. Integration tests on a **real lab database** with **authorized switchovers** are required to verify those layers. Never run fault injection on production.

## 15. Lab B — Approved RDS MySQL failover and HikariCP observation

### 15.1. Prerequisites

| Component | Requirement |
| --- | --- |
| RDS | **RDS MySQL HA/Cluster lab instance** supporting manual switchover; **not Basic Edition** |
| Network | ECS/ACK lab app in private VPC, proper Security Group/whitelist |
| JDBC | Verified MySQL Connector/J + Spring Boot/HikariCP versions |
| Credentials | **Least-privilege** DB account on lab schema, injected via Secrets |
| Schema | Idempotent `orders`/`outbox` tables in the **lab database** |
| Switchover | Executed solely by DBA/authorized operator in change window on a **dedicated lab** instance |
| Load | 1–5 read-only queries/s or approved rate; no stress testing |
| Monitoring | RDS switchover logs, connections, Hikari active/idle/pending, error counters |
| Rollback | Plan to stop test, restore connections, reconcile lab data |
| Budget | RDS/ACK/ECS/SLS/CloudMonitor/DB proxy if enabled, alerts, and cleanup |

**Never run on a shared database**: manual switchover disrupts all other applications sharing that RDS instance, even in separate databases.

### 15.2. Step 1 — Inspect endpoint and primary

1. Open RDS Console, select the **Region** and exact **lab instance**.
2. Record **RDS private endpoint hostname and port**, edition, storage type, primary AZ, secondary AZ, and proxy status.
3. Confirm the app JDBC URL uses the **hostname**, not a hardcoded IP.
4. Inspect `DriverManager`/Hikari pool settings and JDK DNS caching policy.
5. On the lab DB, run **read-only** SQL checks:

~~~sql
SELECT 1 AS alive;
SELECT @@server_uuid AS server_uuid;
SELECT @@read_only AS read_only;
SELECT NOW(6) AS db_time;
~~~

**`@@server_uuid`/`@@read_only` are supporting evidence**, not the sole authority on HA role, especially behind proxies/read-write splitting. Check **RDS Console topology** when interpreting results.

### 15.3. Step 2 — Warm the pool and measure baseline

Start the service, send a **small, paced load** (e.g., 1–5/s), and measure:

- JDBC connection borrow time and successful `SELECT 1` latency.
- Hikari active/idle/pending counts and total physical connections.
- SQLState/`SocketTimeout`/connection validation warnings (if any).
- JVM threads, CPU, memory/FDs; RDS active connections.
- RDS endpoint hostname and resolved IP (for evidence only; **never put the IP into JDBC URL**).
- Order count and unique idempotency keys prior to fault injection.

### 15.4. Step 3 — Manual switchover via Console, never destructive scripts

Once the DBA confirms no other users share the lab instance, in the Console:

1. **RDS → Instances → target lab instance → Service Availability**.
2. Select **Switch Primary/Secondary Instance** (menu label varies by Console/edition) with an approved maintenance window.
3. Record **event start time, switchover logs, and new primary info**.
4. **Never use `kill -9`, `iptables drop`, or stop a production database** to simulate failure.
5. During the switch, let the app continue sending **capped read-only health queries** and record errors.
6. Once RDS shows `Running`, monitor **first new successful connection/query**, Hikari pending count, and error rates.
7. If recovery exceeds the deadline, halt the test and follow the incident runbook rather than increasing load.

**Requirement:** Console actions must be run by authorized personnel in a lab environment. STEP 4 provides lesson instructions only and **does not perform live switchovers**.

### 15.5. Step 4 — Controlled write idempotency test

Once the DB is healthy, a test worker inserts a **lab** order using a stable key matching Section 9's schema. In a separate test case, inject a **fault at the repository/commit boundary** in the test harness to simulate a lost ACK without needing millisecond timing between `COMMIT` and switchover.

~~~sql
-- Lab schema only; never use production payment/order data.
INSERT INTO orders (
  order_id, tenant_id, idempotency_key, course_id, request_hash, status
) VALUES (
  'order-lab-1001', 'tenant-lab-1', 'enroll-attempt-1001',
  'course-lab-java', UNHEX(SHA2('canonical-request-lab', 256)), 'CREATED'
);

SELECT order_id, status FROM orders
WHERE tenant_id='tenant-lab-1'
  AND idempotency_key='enroll-attempt-1001';
~~~

Repeating the `INSERT` with the same `(tenant_id, idempotency_key)` must trigger the unique constraint; the handler verifies the payload hash and returns the existing order. **Never re-run an `INSERT` and treat duplicate-key errors as automatic success** when the business payload differs.

### 15.6. Step 5 — Measure before and after

| Measurement | Before | During switchover | After | PASS condition |
| --- | --- | --- | --- | --- |
| DB endpoint hostname | Record | Record | Record | Endpoint unchanged, no hardcoded IP |
| New primary/role | Record | Changed | Record | Role change verified |
| Query success p95 | Measure | Measure | Measure | Recovers per SLO |
| SQLState `08`/socket failures | 0/baseline | May spike | Back to baseline | Bounded outage |
| Hikari pool active/idle/pending | Measure | Measure | Measure | No stuck pending threads |
| First successful new connection | Measure | Measure | Measure | RTO calculated |
| Reconnect attempts | Measure | Measure | Measure | No RDS connection storm |
| Duplicated orders | 0 | 0 | 0 | Unique business effect |
| Unresolved unknown outcomes | 0 | May be >0 | 0 after reconcile | Reconciliation PASS |
| Outbox backlog | Measure | May grow | Drains | No lost event intent |

**Never fabricate test results.** One request failing and recovering does not prove "production failover is handled in all cases": test pool exhaustion, long transactions, role routing, DNS caching, startup during outages, and DR separately.

### 15.7. Step 6 — Cleanup

Stop the test app/load generator, and delete only **test orders, test schemas, test pods, and lab RDS/proxy instances** with resource owner approval. Never delete shared RAM roles, VPCs, RDS instances, Nacos namespaces, or SLS projects. Check Billing/Cost Center and archive redacted log evidence. If manual switchover altered HA settings, restore normal/auto-failover settings afterward.

## 16. Troubleshooting: accurately identifying post-failover errors

### 16.1. Real-world symptom table

| Symptom | Possible cause | Verification steps |
| --- | --- | --- |
| `Communications link failure` | RDS failover, network reset, stale JDBC connection | RDS switchover log, SQLState, host, Hikari eviction |
| `Connection is not available` from Hikari | Pool full, DB down, JDBC leak, long TX | Active/idle/pending, RDS connections, slow queries |
| `connect timed out` | IP/route/SG/whitelist/DNS/proxy | Endpoint/VPC/DNS, driver `connectTimeout` |
| `SocketTimeoutException: Read timed out` | Old socket hung, RDS unresponsive, slow SQL | Driver `socketTimeout`, query/lock waits, DB status |
| DNS resolves old IP | JVM/security DNS cache/CoreDNS TTL | Resolve from same pod/runtime, TTL evidence |
| `UnknownHostException` | Endpoint typo, DNS outage, negative cache | Console endpoint, CoreDNS, JDK security properties |
| TLS handshake failed | CA/SNI/cert rotation/hostname mismatch | Truststore, `sslMode`, endpoint; **never disable TLS** |
| Only writes fail after failover | Read-only endpoint/role or proxy routing | Current primary, `@@read_only`, Console |
| Reads stale data from replica | Replication lag/consistency | Query primary, replication lag dashboard |
| Pool recovers but orders duplicate | Blind retries/fresh idempotency keys | Business ledger, unique constraints |
| Order exists but event missing | Non-atomic DB → MQ dual-write | Outbox; reconcile pending events |
| RDS proxy frontend alive, transaction lost | Persistent connection limits | Uncommitted TX restrictions, proxy version |
| Persistent connections unavailable in Console | Edition/proxy type/engine unsupported | Product feature matrix |
| DB recovers but app stays broken | Stale pool, DNS cache, auth rotation, connection leak | JVM/pod logs, Hikari metrics, DNS/client config |
| App pods restart every 5s | Liveness probe checks DB | Separate readiness and liveness |
| Too many connections right after recovery | Pods×pool restart storm | RDS `max_connections`, HPA, admission control |
| Requests hang past gateway timeout | Driver `socketTimeout` exceeds caller deadline | Query timeout/cancel/async handling |
| `Access denied` after role change | Account grants/secret rotated | DB users, RDS whitelist, credential provider |
| Unclear transaction rollback | Connection lost during `COMMIT` | Query primary by stable key |
| Proxy looks healthy, SQL errors persist | Backend session state lost or read/write mode | Proxy logs/connection type, transaction state |
| Failover switched primary Region, data missing | Async DR replication RPO gap | Check replication checkpoint, reconcile |
| Repeated deadlocks after switch | Contention/batch retry storm | SQL locks, transaction sizes, retry budgets |
| Billing spike | Proxy/extra nodes/log volume/retries | Resource inventory, SLS/CloudMonitor/billing |

### 16.2. Read-only SQL diagnostic snippets

~~~sql
-- On the RIGHT lab endpoint/primary after access approval:
SELECT @@hostname AS node_host;
SELECT @@server_uuid AS server_uuid;
SELECT @@read_only AS is_read_only;
SELECT @@global.max_connections AS max_connections;
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';

-- Other slow-query/replication/status commands vary by RDS engine/version.
-- Never run KILL PROCESSLIST or alter global server variables
-- on production just to inspect connection failover.
~~~

`@@hostname` may differ from the DNS endpoint, and proxies can alter backend session presentation; **never treat a single variable as absolute truth**. PostgreSQL requires different SQL (`pg_is_in_recovery()`, `pg_stat_activity` if permitted); never run MySQL snippets on RDS PG.

### 16.3. Separating connectivity from correctness

- **Connectivity recovered:** `SELECT 1` succeeds over a new connection.
- **Write path recovered:** An **idempotent write** succeeds on the current writable primary.
- **Transaction state resolved:** Unknown commits have authoritative status.
- **Business recovered:** Payment/order/enrollment/outbox reconciliation completes and SLOs return to baseline.
- **DR recovered:** Region/replication state/RPO/failback are measured and approved.

A dashboard showing "RDS Running" only confirms service status; **it does not prove the steps below succeeded**.

## 17. Database failover recovery runbook for Java services

### 17.1. Phase A — Detect and protect the system

1. **Scope the incident:** Region, RDS/PolarDB instance/cluster, edition, proxy type, primary AZ, affected apps/pods.
2. Collect **RDS/PolarDB switchover logs**, planned maintenance events, HA status, and timestamps; do not assume every error is failover.
3. **Measure user impact:** affected requests, 503/504s, p95, unknown-outcome orders/charges, outbox backlog.
4. Throttle incoming DB work with **bulkheads/route throttling**; prevent infinite client retries.
5. Separate **read-only/cacheable traffic** from critical writes; degrade cleanly via approved cached reads instead of faking success.
6. Preserve redacted incident evidence, Request IDs, SQLStates, and root causes without logging credentials.
7. Avoid **restarting all pods/RDS simultaneously**; that triggers reconnect storms and destroys forensic state.

### 17.2. Phase B — Diagnose why connections haven't recovered

8. Check the **RDS endpoint in Console**, hostname/port/VPC/whitelist, and DNS resolution from the same pod/VM.
9. Confirm the **new primary/role** is ready; check read-only mode, replication delay, proxy endpoint, and persistent-connection eligibility.
10. Distinguish **Hikari pool acquire** errors from **JDBC connect/socket timeouts** using active/idle/pending metrics, not a single log line.
11. Inspect JVM DNS cache, CoreDNS/NodeLocal DNS, networking, TLS/certs, credential rotation, DB `max_connections`, and RDS CPU.
12. For stale connections, let Hikari **evict/replenish** via validation/exceptions; run pool-wide soft eviction only with evidence and approval.
13. If pods open too many sockets, tighten **concurrent admission** and stagger recovery/backoff rather than raising pool sizes arbitrarily.
14. Never disable TLS or pin a primary IP as a "temporary fix"; both break security and HA contracts.

### 17.3. Phase C — Recover data and business workflows

15. Confirm **first successful read** and **first safe write**; record true application RTO from incident start.
16. Classify transaction errors into **safe retry / unknown commit / permanent failure** and trigger reconciliation for unknowns.
17. Query the **authoritative primary** by stable key; never conclude "row missing" from a lagged read replica.
18. Drain **pending outbox** rows, monitor MQ lag and consumer inboxes, and prevent duplicate payment/enrollment effects.
19. Reconcile orders, seat inventory, charges, grants, and external provider ledgers; **never report business complete** without proof.
20. Confirm RDS/proxy/replica topology stability, DNS TTLs, pool health, and closed circuits.
21. Write the postmortem: timeline, fault cause, RTO, RPO/data loss if any, unknown outcomes, retries, errors, cost, and preventive actions.

### 17.4. What NOT to do during an incident

- Never `DROP TABLE` or delete `orders` to clear "unknown state".
- Never enable `autoReconnect=true` and assume rollbacks work.
- Never raise `socketTimeout` indefinitely, trapping Java threads longer.
- Never retry `POST /payments` or `INSERT order` with a new key.
- Never disable auth/TLS or open a public RDS endpoint due to VPC failover.
- Never wipe Hikari pools or restart the whole app reflexively on a business error.
- Never fail over to Region B without checking replication checkpoints and split-brain risks.
- Never delete pending outbox rows or consumer DLQ messages just to make dashboards green.
- Never trigger manual switchover or disrupt a shared production DB to "test resilience".
- Never announce "100% recovered" solely because `SELECT 1` succeeded.

## 18. HA, DR, security, and cost

### 18.1. HA failover ≠ backup/PITR ≠ cross-Region DR

| Mechanism | Goal | Does NOT guarantee |
| --- | --- | --- |
| **RDS HA primary/secondary** | Restore availability after node failure | Zero exceptions for in-flight TXs; immunity to every data-loss fault |
| **PolarDB cluster failover** | Promote new primary in the same cluster | Zero interruption or survival of all sessions/TXs |
| **Database proxy** | Frontend availability, routing, pooling, conditional persistent connections | Survival of uncommitted TXs or exact-once writes |
| **Backup/PITR** | Restore data after deletion/corruption to a supported point in time | Instant zero-downtime failover |
| **Cross-Region DR** | Recover from a full Region outage | Zero-RPO under async replication or unsynced source/target |
| **Business ledger/outbox** | Reconcile lost-response transactions and emit events safely | Self-healing data corruption without backups/audits |

**RPO** is the maximum acceptable data loss under a fault model; **RTO** is the acceptable recovery duration. Measure RTO from the **user/business service perspective**, not merely the Cloud Console showing `Running`. RPO cannot be assumed from "primary changed successfully".

### 18.2. Cross-AZ and cross-Region planning

- Spread ACK pods across multiple Availability Zones where capacity permits, avoiding single-AZ failure correlation.
- Choose an appropriate RDS HA/cluster edition and **private VPC endpoint**.
- Evaluate DB proxy type/HA against the feature matrix rather than building a single-node proxy bottleneck.
- For cross-Region DR, build **replication/checkpoint observability, DNS/gateway switching, writer fencing, and split-brain prevention**.
- When shifting write authority to DR Region B, services must **stop writing to A** per failover protocol; never run two active writable primaries over shared data.
- Reconcile DB orders/outbox with ApsaraMQ, payment providers, and app ledgers after failover; **failback** requires its own dedicated runbook.
- Rehearse regularly instead of discovering flawed recovery assumptions during a real Region outage.

### 18.3. Security for JDBC and RDS

1. **Private VPC endpoints** for ACK/ECS accessing RDS; least-privilege Security Groups, DB whitelists, and network policies.
2. **TLS/hostname verification** per engine/endpoint; never use `sslMode=DISABLED` or `trustServerCertificate=true` to work around timeouts.
3. **Least-privilege DB accounts** (`SELECT/INSERT/UPDATE` on specific schemas); never run apps with root/admin credentials.
4. **Secrets Manager/Kubernetes Secrets** with proper access controls; never log `DB_PASSWORD` or sensitive query params.
5. **Planned secret rotation** covering connection/pool transitions; changing passwords breaks **new connections** while old sessions linger.
6. Never build **JDBC URLs** from client-supplied hostnames (SSRF/exfiltration/credential theft). Read endpoints from trusted config.
7. Never trust **session state or tenant context** across proxy backend reconnects; enforce app-layer authorization and row-level tenant scoping.
8. **Audit operations:** who toggles proxies, fails over RDS, changes endpoints, edits Security Groups/whitelists, or alters pool configs.
9. Redact **logs/traces**, enforce retention and minimal access, and log trace IDs/hashed business keys instead of raw PII.
10. Prepare **DR credentials/networks** beforehand; never open Region B's DB publicly for emergency speed.

### 18.4. Cost model for HA and recovery

\[
C_{\text{monthly}} \approx
C_{\text{RDS edition/storage/backup}}+
C_{\text{proxy if billed}}+
C_{\text{ACK/ECS capacity}}+
C_{\text{cross-AZ/Region traffic}}+
C_{\text{monitoring+logs}}+
C_{\text{DR/operations}}.
\]

This is a **planning model**, not an official billing formula. Raising pool size from 12 → 40 does not directly charge per socket, yet it increases **required DB instance capacity, CPU/memory, proxy nodes, blocked threads, and cloud networking load**. Enabling dedicated proxies, multi-AZ, DR replication, or SLS retention all carry product/Region-dependent fees.

**Performance vs cost:** a read cache reduces DB queries, a global rate limit stops connection storms, and an outbox adds disk/index writes while protecting event intent. Evaluate **cost per successful business transaction** and outage impact, not just hourly instance price.

### 18.5. GO/NO-GO checklist

| Question | GO condition |
| --- | --- |
| Does the app use the right managed endpoint? | Yes, hostname with no pinned IP |
| Do TCP/TLS/DNS work from every AZ? | Tested inside the private VPC |
| Do driver/Hikari timeouts match SLAs? | Pool acquire, connect, read, query, and deadlines separated |
| Does pool capacity fit DB max connections? | `Pods × pool` accounts for HPA and headroom |
| Does Hikari detect dead connections? | Staging failover proves eviction and new connections |
| Are retries bounded and in fresh TXs? | Never retries inside a broken transaction |
| Are unknown `COMMIT`s handled? | Stable idempotency key + primary lookup |
| Are MQ/orders/events accurate post-failover? | Outbox/inbox/reconciliation tests PASS |
| Are RDS proxy persistent limits understood? | Edition/type/restrictions verified |
| Is read replica lag accounted for? | Critical read-after-write hits the right endpoint |
| Is monitoring/alerting sufficient? | Pool + SQLState + RDS logs + business effects |
| Are liveness/readiness probes safe? | DB outages never cause pod restart storms |
| Are Security/VPC/TLS/Secrets solid? | Least-privilege auth, no public exposure |
| Are manual switchover/DR drills approved? | Lab/staging only, never shared prod |
| Are runbook, owner, and rollback ready? | Clear RTO/RPO, unknown reconciliation, and failback |
| Is cost controlled? | Budget alerts and cleanup plans active |

## 19. Case study: Incomplete enrollments after an RDS failover

### 19.1. Context

A Java learning platform on Alibaba Cloud:

- 10 `order-service` pods on ACK, each with Hikari `maximumPoolSize=30`.
- RDS MySQL High-availability Edition, accessed via private instance endpoint.
- `POST /orders` API has a normal p95 SLO of **400ms**.
- Peak **300 incoming requests/s**, 40% writing to the DB; many users enrolling in the same course.
- During a planned switchover, primary moves across AZs; Hikari logs `Communications link failure` and `Connection is not available`.
- Clients get HTTP 504 on some requests and retry with a **new order ID**.
- `read-service` queries a read replica right after failover and misses several committed orders.
- Spring Boot liveness probe runs `SELECT 1` every 5 seconds, causing pods to restart together.
- An ops team turns on `autoReconnect=true` and sets `socketTimeout=120000ms` without handling unknown `COMMIT`s.
- The outbox is currently inserted only after calling `KafkaProducer.send()`, leaving a dual-write window.
- Monitoring tracks only RDS CPU and `Running` state, lacking pool pending and unknown business metrics.

All numbers are **hypothetical inputs for architecture training**, not measured Alibaba Cloud results.

### 19.2. Identifying failure modes

1. Total theoretical max app connections = **10 × 30 = 300**, excluding batch jobs and other apps.
2. Primary switch invalidates old sockets; a stable endpoint does not save active sessions.
3. Hikari acquire failures may stem from **RDS unavailability**, **pool saturation**, or **restart storms**; measure to separate them.
4. `autoReconnect=true` does not restore transaction atomicity after a `COMMIT` timeout.
5. Read replicas lag after switchover; reconciliation must query the **current writable primary**.
6. Clients generating new order IDs/idempotency keys create duplicates when retrying a single logical request.
7. DB-dependent liveness kills/restarts pods while RDS is recovering, multiplying connection attempts.
8. Non-atomic DB → MQ dual-write loses events if the process crashes between commit and publish.
9. A 120s socket timeout traps threads far past the HTTP deadline.
10. Without status lookup, neither client nor app can resolve unknown outcomes.

### 19.3. Improved architecture

~~~mermaid
flowchart TD
  CLIENT["Client with stable Idempotency-Key"] --> GW["Gateway bounded retries/deadline"]
  GW --> ORDER["order-service on ACK"]
  ORDER --> GATE["Bulkhead / circuit breaker / controlled retry"]
  GATE --> HIKARI["HikariCP / MySQL Connector/J"]
  HIKARI --> EP["RDS private HA endpoint"]
  EP --> PRIMARY["Current writable primary"]
  ORDER --> TX["Order + outbox in one DB TX"]
  TX --> PRIMARY
  TX --> PUB["Outbox dispatcher"]
  PUB --> MQ["ApsaraMQ"]
  MQ --> ENROLL["Idempotent enrollment consumer"]
  ORDER -.-> OBS["Pool+RDS+business metrics"]
  PRIMARY -.-> OBS
~~~

**Key changes:**

- Never pin RDS IPs; verify DNS cache/driver settings; let Hikari evict and replace broken physical connections.
- Size pool max against **RDS `max_connections` and replica count**; dropping pool 30 → 12 across 10 pods lowers theoretical max from 300 to **120**, though it must be **load-tested** for potential pool waits.
- Bounded 2–3 attempts for safe reads; writes use **unique keys and primary status lookups**.
- Combine order + outbox in a single RDS transaction; MQ publisher retries/dedupes.
- Decouple liveness from the DB; give readiness hysteresis and degraded modes.
- Cache/queue long tasks; return `503`/`Retry-After` when capacity is saturated.
- Canary connection settings on 1–2 pods before rolling out cluster-wide.
- Define SLOs around **application connection RTO** and **business reconciliation**, not merely `RDS Running`.

### 19.4. Quantitative exercise

At peak 300 incoming RPS, 40% write to the DB ⇒ **120 write requests/s**. With normal DB transaction duration 0.08s, average concurrency is 120 × 0.08 = **9.6**. When failover/lock contention pushes average duration to 2s while still admitting 120/s, average in-flight demand becomes 120 × 2 = **240**. A 120-socket Hikari pool cannot absorb 240 in-flight requests **without queuing/admission control**.

With 30 slots per pod and HPA scaling 10 → 20 pods, theoretical demand hits **600 connections** while **RDS `max_connections` remains fixed**, crashing recovery. Cap total pool sizing and add circuit breakers/bulkheads.

**Little's Law is a steady-state approximation**, not a p99 or transient overload predictor. All numbers are hypothetical; validate through load tests and incident drills.

### 19.5. Learner design tasks

1. Draw the timeline: client call → JDBC transaction → RDS switch → `COMMIT` response loss.
2. Build a table contrasting Hikari `connectionTimeout`, Connector/J `connectTimeout`/`socketTimeout`, and Spring TX timeout.
3. Explain why the pool cannot preserve old transaction sessions across failover.
4. Pick RDS instance endpoint, proxy endpoint, or PolarDB primary/cluster endpoint for each operation.
5. Identify stale DNS risks and how to verify TTLs in JVM/CoreDNS.
6. Classify SQLState `08`, deadlock `40001`, auth errors, and duplicate-key errors.
7. Design a single bounded retry owner/budget with jitter, avoiding 3-tier retry multiplication.
8. Design an order schema with unique tenant + idempotency key and request hash.
9. Explain how to handle lost `COMMIT` ACKs by querying the primary before retrying.
10. Replace dual-write with a transactional outbox and consumer inbox/dedupe.
11. Design an RDS proxy persistent strategy and list cases where active TXs do not survive.
12. Fix liveness/readiness probes to stop pod restart storms.
13. Build a dashboard showing pool active/idle/pending, SQLState errors, RDS role, and outbox lag.
14. Plan an approved staging switchover drill with zero production impact.
15. Write a recovery runbook covering app RTO, reconciliation RTO, and business correctness.
16. Calculate connections/headroom under HPA scaling and define a NO-GO threshold when RDS `max_connections` is tight.
17. Explain how to guarantee zero duplicate charges despite client retries.
18. Plan Region B DR with RPO targets and split-brain prevention.
19. Compare dedicated proxy/HA/backup costs against downtime impact.
20. Prepare a rollback strategy in case an overly short `socketTimeout` triggers false timeouts.

### 19.6. Acceptance rubric

| Criterion | Evidence |
| --- | --- |
| Connection architecture | Managed hostname, no IP pinning |
| Pool lifecycle | Broken eviction, reconnect, metrics |
| Timeout semantics | JDBC vs Hikari vs business deadline |
| Transaction correctness | Unknown `COMMIT` never assumed rolled back |
| Idempotency | Unique key/fingerprint and primary lookup |
| Retries | Fresh TX, bounded backoff/jitter, single owner |
| Read consistency | Replica lag never used to prove missing committed row |
| Proxy | Persistent connection restrictions understood |
| ACK resiliency | Liveness/readiness/bulkhead, no restart storm |
| E2E messaging | Outbox/inbox and reconciliation |
| Security | VPC/TLS/least-privilege credentials |
| Observability | App RTO + unknown outcomes + business state |
| Cost/DR | RPO/RTO and SKU/proxy economics |
| Safety | Tests run strictly in authorized labs |

## 20. Self-check questions

1. Does an RDS primary/secondary switchover preserve the endpoint hostname?
2. If the endpoint stays the same, why can open JDBC connections still fail?
3. Should you put the RDS primary IP directly in the JDBC URL?
4. Does RDS Basic Series offer the same primary/secondary HA as High-availability Edition?
5. How does a PolarDB cluster endpoint differ from a primary endpoint?
6. Is PolarDB interruption time with hot standby always 0?
7. Which Java security property controls caching of successful DNS lookups?
8. Does lowering DNS TTL force existing open JDBC sockets to reconnect?
9. What does Hikari `connectionTimeout` bound?
10. Does Connector/J `connectTimeout` share the same scope as Hikari `connectionTimeout`?
11. What unit does Connector/J `socketTimeout` use and what does it bound?
12. What relationship must `validationTimeout` have with `connectionTimeout`?
13. Does Hikari `keepaliveTime` check idle or active connections?
14. Does `maxLifetime` forcefully sever an in-flight transaction?
15. Does Hikari `minimumIdle` affect connection counts under HPA scaling?
16. Why is `autoReconnect=true` not recommended?
17. Which error category do SQLStates starting with `08` indicate?
18. Can you retry every `SQLException` infinitely after failover?
19. When a JDBC connection fails mid-transaction, should you reuse the same `EntityManager`?
20. What risk arises when `@Retryable` sits inside `@Transactional`?
21. Why must retries sit **outside the transaction boundary**?
22. If RDS committed yet the `COMMIT` response is lost, what does the client observe?
23. Why does a timeout not prove the DB rolled back?
24. Does a stable `Idempotency-Key` stop a business operation from creating two orders, and what constraint is required?
25. Why must reusing a key with a different payload be rejected?
26. When reconnecting after an unknown commit, should you query the primary or a stale read replica?
27. If a replica lacks the row right after failover, can you conclude the primary never committed?
28. Do RDS proxy persistent connections preserve active/uncommitted transactions?
29. Are general-purpose and dedicated proxies identical for failover persistent connections?
30. If the proxy frontend socket survives, are server session variables guaranteed to remain?
31. Is a successful `SELECT 1` enough to declare business recovery?
32. With 10 pods each capped at 30 Hikari connections, what is the theoretical pool ceiling?
33. If HPA doubles pods while RDS `max_connections` stays fixed, what risk emerges?
34. What damage does a DB-dependent liveness probe restarting pods repeatedly cause?
35. Do circuit breakers + unbounded retries automatically reduce load storms?
36. Can an outbox publisher create duplicate messages if an MQ ACK is lost?
37. What must consumers do to prevent granting access twice?
38. Can cross-Region DR lose data under asynchronous replication?
39. How does backup/PITR differ from HA failover?
40. When should you shed load proactively instead of extending JDBC `socketTimeout`?
41. Why should you never disable TLS hostname verification to "fix" connection timeouts?
42. How should `Access denied` errors be resolved?
43. Which metric indicates the Hikari pool is running out of slots?
44. What is the risk of using a physical RDS IP during failover?
45. Can a lab manual switchover impact other databases on the same instance?
46. When is a dedicated database proxy preferred over general-purpose, and which feature must you check?
47. How do RPO and RTO differ across database and business layers?
48. Why is deleting pending outbox records just to clear a dashboard dangerous?
49. How do you verify failover has ended for **user business transactions**?
50. What can cause an app to still return 503 even after the pool reconnects?

**Answer hints:** 1 Yes; 2 old sockets/sessions are bound to the physical node; 3 No; 4 No; 5 proxy read/write split vs direct primary; 6 No, brief transient downtime remains; 7 `networkaddress.cache.ttl`; 8 No; 9 waiting for a pool slot; 10 No, driver TCP connect; 11 milliseconds and socket read; 12 validation < `connectionTimeout`; 13 idle; 14 No; 15 Yes, total `pods × connections`; 16 session/transaction correctness; 17 connection exceptions; 18 No; 19 No; 20 retries may reuse broken TX; 21 fresh TX per attempt; 22 error/timeout, outcome unknown; 23 `COMMIT` may have persisted; 24 PK/unique `(tenant, key)`; 25 prevents returning wrong results; 26 current primary; 27 No; 28 No; 29 No, check product matrix; 30 No; 31 No; 32 300; 33 reconnect storm/DB capacity; 34 cascading liveness restarts; 35 No; 36 Yes; 37 durable inbox/idempotent effects; 38 Yes; 39 data recovery vs service availability; 40 when queues/pools are full/throttled; 41 MITM/credential risk; 42 permissions/credentials/whitelist; 43 active/pending/acquire timeouts; 44 stale IP after role switch; 45 Yes; 46 check planned vs failover persistence and cost; 47 data-loss budget vs recovery time; 48 loses event intent; 49 reconciliation + E2E SLOs; 50 stale replicas, missing credentials, proxy state, app circuits, DB locks, event backlog.

## 21. Summary and official references

### 21.1. Core principles

**Connection recovery is a necessary condition, not a sufficient one, for business transaction recovery.**

1. **Use managed endpoints** for RDS/PolarDB, never pin IPs; primary roles and backend DNS change.
2. **Existing TCP/JDBC sessions can die** during failover even when the endpoint hostname is stable; pools must evict and reconnect.
3. **Separate JDBC driver `connectTimeout`/`socketTimeout` from Hikari `connectionTimeout`/`validationTimeout`** and overall transaction deadlines.
4. **Never rely on `autoReconnect=true` for transactions**; never continue a transaction whose connection dropped.
5. **Use bounded retries with fresh transactions** and jitter; never blindly retry all SQL/POSTs or multiply retries across tiers.
6. **Lost `COMMIT` ACK ⇒ `UNKNOWN` outcome**; use unique business keys + authoritative primary lookups to avoid duplicates.
7. **Outbox/inbox** prevents lost events after RDS commits and duplicate side effects from ApsaraMQ redeliveries.
8. **RDS proxy persistent connections have limits**: frontend TCP survival does not preserve active transactions.
9. **Replica lag/async DR** means a missing row on a read does not prove a write never committed; distinguish consistency from RPO.
10. On ACK, **`HPA × pool size`, readiness/liveness, backpressure, DNS caching, and credential rotation** all govern recovery.
11. **Measure business RTO** by successful processing and post-outage reconciliation, not just RDS status `Running`.
12. Run chaos/failover tests **in authorized labs** with rollback and billing cleanup; never break production DBs.

### 21.2. Alibaba Cloud — ApsaraDB RDS

- [RDS MySQL — Manage primary/secondary switchover, stable endpoint, reconnect and timeout guidance (2026-09-28)](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/switch-workloads-over-between-primary-and-secondary-apsaradb-rds-for-mysql-instances)
- [RDS MySQL — Persistent database proxy connections, eligibility and limitations (2026-10-12)](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-persistent-connection-feature)
- [RDS MySQL — Dedicated proxy: failover persistent connection support and restrictions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/the-dedicated-database-proxy-supports-persistent-connections-during-a-passive-primary-secondary-switchover)
- [RDS MySQL — Database endpoints and ports](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/view-and-change-the-internal-and-public-endpoints-and-port-numbers-of-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Why primary/secondary switchovers occur](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/reasons-for-primary-or-secondary-switchovers)
- [RDS MySQL — Troubleshoot database connection failures, DNS and endpoint usage](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-i-fail-to-connect-to-an-apsaradb-rds-instance)
- [RDS MySQL — GAD cross-Region DR promotion and possible data loss](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/perform-primary-secondary-role-switchover-for-disaster-recovery)
- [RDS PostgreSQL — Automatic/manual failover, endpoint continuity (2026-09-28)](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/switch-workloads-over-between-primary-and-secondary-apsaradb-rds-for-postgresql-instances)

### 21.3. Alibaba Cloud — PolarDB for MySQL

- [PolarDB MySQL — Automatic and manual failover, hot standby and transient disconnections (2026-09-15)](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-failover-and-manual-failover)
- [PolarDB MySQL — Cluster and primary endpoints (2026-10-08)](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/apply-for-a-cluster-endpoint-or-a-primary-endpoint)
- [PolarDB MySQL — Read/write splitting and consistency modes](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/read-or-write-splitting-2)
- [PolarDB MySQL — Endpoint behavior and failover](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connection-connection-endpoints)

### 21.4. Java/MySQL/HikariCP/Spring Boot

- [MySQL Connector/J — Networking properties (connectTimeout, socketTimeout, tcpKeepAlive)](https://dev.mysql.com/doc/connector-j/en/connector-j-reference-configuration-properties.html)
- [MySQL Connector/J — High Availability/Clustering: why autoReconnect is not recommended](https://dev.mysql.com/doc/connector-j/en/connector-j-connp-props-high-availability-and-clustering.html)
- [HikariCP — Official configuration documentation (pool limits, validation, lifetime, keepalive)](https://github.com/brettwooldridge/HikariCP)
- [Spring Boot — Common application properties (spring.datasource.hikari.*)](https://docs.spring.io/spring-boot/appendix/application-properties/)
- [Java networking properties — DNS address cache TTL](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/doc-files/net-properties.html)
- [pgJDBC — Connection parameters and multi-host handling](https://jdbc.postgresql.org/documentation/use/)
- [Spring Framework — Transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)

### 21.5. Alibaba Cloud operations

- [Container Service for Kubernetes (ACK)](https://www.alibabacloud.com/help/en/ack/)
- [CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/)
- [Simple Log Service (SLS)](https://www.alibabacloud.com/help/en/sls/)
- [Resource Access Management (RAM)](https://www.alibabacloud.com/help/en/ram/)
- [ApsaraDB RDS documentation](https://www.alibabacloud.com/help/en/rds/)

**Before applying to production**, verify your exact **RDS/PolarDB edition, primary/proxy endpoints, driver/Hikari/Spring versions, DNS/TLS, switchover constraints, SQL/transaction retry semantics, read consistency, quotas, and billing**. Deploy only after an **authorized staging failover drill, measured RTO, and reconciled business invariants**. This document is STEP 4 knowledge material, **not evidence of executed fault injection or production testing**.
