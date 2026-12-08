# Connecting to RDS or PolarDB with JDBC and HikariCP

## 1. Context and goals

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud: covering VPC networking, ECS, access control, databases, containers, monitoring, and cost control. In the **Service Integration in Java** chapter, this lesson focuses on connecting a Java/Spring Boot application safely and reliably to **ApsaraDB RDS** or **PolarDB** over **JDBC**, using **HikariCP** to reuse connections.

Running example: an order service deployed on ECS or ACK inside a VPC reads and writes order data in RDS for MySQL or PolarDB for MySQL. Choosing the PostgreSQL variant swaps the JDBC driver and URL while retaining the exact same `DataSource` and pool management principles.

After this lesson, you can:

- Choose the right engine, endpoint, port, network path, and access permissions when connecting to RDS/PolarDB.
- Distinguish JDBC drivers, `DataSource`, physical connections, HikariCP pools, and transactions.
- Configure Spring Boot with MySQL or PostgreSQL JDBC drivers, externalize passwords, and verify TLS.
- Query data safely via JDBC, close resources properly, and manage transactions with Spring.
- Choose pool limits and timeouts on a sound basis, and recognize common connection errors.
- Test network failures, failover, pool exhaustion, credential rotation, and monitor connection health.

## 2. Where do JDBC and HikariCP fit in the architecture?

**JDBC** is Java's standard API for relational databases: opening a `Connection`, running a `PreparedStatement`, reading a `ResultSet`, and managing transactions. The **JDBC driver** translates Java calls into a specific engine's wire protocol. **HikariCP** is a connection pool: it creates and retains reusable connections so the application avoids a fresh TCP/TLS handshake and authentication on every query.

```mermaid
flowchart LR
    A["Java / Spring Boot service<br/>ECS or ACK"] --> B["DataSource: HikariCP<br/>connection pool"]
    B --> C["JDBC driver<br/>MySQL or PostgreSQL"]
    C --> D["VPC / internal endpoint<br/>TLS + IP access control"]
    D --> E["ApsaraDB RDS<br/>or PolarDB"]
    S["Secret manager / env vars"] -. "DB credentials" .-> A
    O["Metrics, logs, traces"] -. "Observability" .-> B
```

A `Connection` returned by HikariCP is typically a **wrapped proxy handle**. When Java code calls `connection.close()`, HikariCP returns it to the pool if still valid; that does not necessarily close the underlying physical socket. The pool cannot guarantee an in-flight transaction survives if the network or primary node fails.

### RDS and PolarDB differ in endpoint selection

| Service/engine | JDBC driver | Reference port | Appropriate endpoint |
| --- | --- | --- | --- |
| RDS for MySQL | MySQL Connector/J, `com.mysql.cj.jdbc.Driver` | 3306 (common) | Internal instance endpoint; proxy endpoint when database proxy is enabled. |
| PolarDB for MySQL | MySQL Connector/J | 3306 (common default) | **Cluster endpoint** recommended by Alibaba Cloud; primary/custom endpoint when explicit routing is needed. |
| RDS for PostgreSQL | PostgreSQL JDBC, `org.postgresql.Driver` | 5432 for new instances; older ones may differ | Internal instance endpoint or endpoint matching the edition/proxy. |
| PolarDB for PostgreSQL | PostgreSQL JDBC (per engine variant) | Check **actual port** in console; varies by version/architecture | Cluster/primary endpoint per cluster type and app needs. |

Never construct hostnames from resource IDs or hardcode ports from a table: **copy the exact endpoint and port from Database Connections in the target instance or cluster console**. For RDS PostgreSQL and PolarDB PostgreSQL, Alibaba Cloud changed the default port from 1921 to 5432 for newer instances/clusters, and certain editions/versions use different ports. The rest of this lesson uses **3306 for MySQL examples** and **5432 purely as a PostgreSQL example**.

With PolarDB for MySQL, the cluster endpoint can route reads and writes through a proxy. This does not automatically guarantee every read-after-write sees the latest data if read/write splitting and replica lag settings are unsuitable; understand consistency policies and transaction routing.

## 3. Preparing Alibaba Cloud resources

Before writing Java, verify step by step:

1. **Right engine and database:** RDS/PolarDB created, database (e.g., `orders`) and dedicated app database account provisioned with least-privilege schema/table grants. Avoid running services with admin accounts.
2. **Right VPC and route:** prefer **private/internal** endpoints from ECS/ACK on a network routed to the database; deploy in the same region/VPC when feasible. Across VPCs, configure peering/CEN, routes, and security policies. Private endpoints are unreachable from external laptops without VPN/bastion/private connectivity.
3. **Right access control:** add exact app source IPs/CIDRs to the database whitelist, or attach security groups where supported by the edition. Check outbound rules on the app host and firewalls/NACLs. Never use `0.0.0.0/0` as an operational whitelist.
4. **Right endpoint/port:** copy the internal hostname and port from the console; request a public endpoint only with valid justification, restricted IPs, and TLS. Never pin physical IPs, as DNS targets change during maintenance or failover.
5. **Right TLS and permissions:** enable SSL/TLS on the database per engine capabilities, obtain the right CA chain/cert, enforce server verification, and supply passwords via secret managers or platform secret injection. Plan password rotation and pool connection renewal.

Quick checks from an authorized ECS host, **never putting passwords on the command line**:

```bash
# Check DNS resolution (hostname copied from console):
getent hosts <db-private-endpoint>

# Check TCP reachability to the configured port:
nc -vz <db-private-endpoint> 3306
```

A successful TCP check proves only that **the port is reachable**; it does not verify database accounts, TLS, or SQL grants. Use DMS/`mysql`/`psql` with the right tools and CA to separate network errors from authentication errors.

## 4. Declaring the JDBC driver

Spring Boot auto-configures HikariCP when `spring-boot-starter-jdbc` and a matching driver are present. In Maven, use the Spring Boot parent or BOM to manage compatible versions, selecting **one** driver matching your engine.

**Common starter:**

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
```

**RDS/PolarDB for MySQL:**

```xml
<dependency>
    <groupId>com.mysql</groupId>
    <artifactId>mysql-connector-j</artifactId>
    <scope>runtime</scope>
</dependency>
```

**RDS/PolarDB for PostgreSQL:**

```xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

These rely on Spring Boot dependency management; without the BOM, pin driver and HikariCP versions verified against your JDK and database engine. Specialized variants like PolarDB for PostgreSQL (Compatible with Oracle) may require specific drivers or guidance—never apply defaults blindly.

## 5. Building the JDBC URL and enabling TLS verification

The JDBC URL tells the driver the **protocol, endpoint, port, database**, and connection options. Never put usernames, passwords, or tokens in the query string, as URLs frequently surface in logs, traces, and diagnostic screens.

### 5.1. MySQL: RDS or PolarDB

```properties
# Illustrative example: replace <host> with the private endpoint from console.
DB_JDBC_URL=jdbc:mysql://<host>:3306/orders?sslMode=VERIFY_IDENTITY&connectTimeout=5000&socketTimeout=30000
DB_USERNAME=orders_app
DB_PASSWORD=<platform-provided-secret>
```

- `sslMode=VERIFY_IDENTITY` requires TLS and verifies both the CA certificate chain and hostname. **Enable SSL/TLS on RDS/PolarDB**, install a compatible CA/truststore, and use an endpoint matching the certificate. If TLS is misconfigured, the connection should fail so operators fix it—never disable verification just to bypass errors.
- `connectTimeout=5000` is the connection establishment timeout in MySQL Connector/J, measured in **milliseconds**.
- `socketTimeout=30000` bounds socket read waits once connected, in **milliseconds**; tune to actual query durations and SLAs without cutting off legitimate long queries.
- `sslMode=PREFERRED` can silently fall back to unencrypted connections, while `sslMode=REQUIRED` encrypts without full server identity verification; prefer `VERIFY_IDENTITY` when security policies mandate it.

RDS for MySQL provides official instructions for downloading the CA chain and configuring SSL. In MySQL Connector/J, when the CA is not in the default truststore, configure the JVM/driver truststore per docs and manage files/secrets through deployment automation—**never commit internal certs or truststore passwords** to repositories. For PolarDB, check SSL support for your engine/version.

### 5.2. PostgreSQL: RDS or PolarDB

```properties
# Copy port from console; 5432 is only an example.
DB_JDBC_URL=jdbc:postgresql://<host>:5432/orders?sslmode=verify-full&sslrootcert=/etc/db-certs/ca.pem&connectTimeout=5&socketTimeout=30
DB_USERNAME=orders_app
DB_PASSWORD=<platform-provided-secret>
```

- `sslmode=verify-full` verifies both the CA **and hostname** in the PostgreSQL JDBC driver (pgJDBC); `sslrootcert` must exist on the Java host/container with minimal read permissions.
- `connectTimeout=5` and `socketTimeout=30` in PostgreSQL are measured in **seconds**. Never copy MySQL millisecond timeout values into PostgreSQL without converting units.
- TLS/server certificate configuration can vary by edition; use certificate-covered endpoints and the right CA per RDS/PolarDB guidance.
- If paths contain spaces or special characters, URL-encode parameters properly, or pass properties via driver `DataSource`/`Properties` instead of string concatenation.

**Do not confuse `sslmode=require` with `verify-full`:** `require` enforces encryption without verifying CA/hostname identity. With PostgreSQL JDBC, prefer `verify-full` in production.

## 6. Configuring Spring Boot for HikariCP

In `src/main/resources/application.yml`, define a **template configuration** populated from runtime environment variables:

```yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      pool-name: orders-db-pool
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1500000
      keepalive-time: 120000
```

Spring Boot selects HikariCP automatically when it is on the classpath (pulled in by `spring-boot-starter-jdbc`). You **do not need to instantiate a manual `HikariDataSource`** when using a single database and auto-configuration suffices. The JDBC driver is usually inferred from `jdbc:mysql:` or `jdbc:postgresql:`; set `spring.datasource.driver-class-name` explicitly if needed.

Parameter breakdown (all Hikari YAML durations here are in **milliseconds**):

| Property | Example | Meaning |
| --- | --- | --- |
| `maximum-pool-size` | `8` | Maximum connections HikariCP maintains/leases in **one app instance**. |
| `minimum-idle` | `2` | Target minimum idle connections; lower than max so the pool can shrink under light load. |
| `connection-timeout` | `3000` | Time spent **waiting to borrow** a connection from the pool before timing out; not the JDBC TCP connect timeout. |
| `validation-timeout` | `1000` | Time budget for validating a connection; must be less than `connection-timeout`. |
| `idle-timeout` | `600000` | Idle time before the pool shrinks excess connections; applies mainly when `minimum-idle < maximum-pool-size`. |
| `max-lifetime` | `1500000` | Maximum age of a pooled connection; set shorter than database/proxy/network timeouts. In-use connections are never evicted mid-query simply for hitting this limit. |
| `keepalive-time` | `120000` | Periodic health check on **idle** connections; must be less than `max-lifetime` and meet HikariCP's minimum threshold. |

These numbers are **initial baselines for measurement**, not universal standards. For steady workloads, HikariCP recommends leaving `minimumIdle = maximumPoolSize` as a fixed-size pool; setting `minimum-idle: 2` here illustrates dynamic pool sizing. Avoid tweaking numerous knobs without empirical metrics.

### 6.1. Distinguishing three timeout groups

1. **Pool wait:** `spring.datasource.hikari.connection-timeout`. If all connections are busy, callers time out even while the DB and network are healthy.
2. **TCP/TLS handshake:** driver `connectTimeout` (units differ between MySQL and PostgreSQL). Wrong endpoints, blocked whitelists, or broken routes fail here.
3. **Query/data wait:** driver `socketTimeout` plus statement execution time. HikariCP does not cap individual SQL execution times; use `Statement#setQueryTimeout` or transaction/query timeouts at the proper layer.

A `socketTimeout` that is too short breaks legitimate heavy queries; a `connectionTimeout` that is too long leaves HTTP requests hanging when the pool is exhausted. Align timeouts with the inbound API's time budget.

### 6.2. Outside Spring Boot

In plain Java applications, configure HikariCP directly. Create the pool **once** on startup and close it on shutdown—never per request:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.PreparedStatement;

public class DbSmokeTest {
    public static void main(String[] args) throws Exception {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(System.getenv("DB_JDBC_URL"));
        config.setUsername(System.getenv("DB_USERNAME"));
        config.setPassword(System.getenv("DB_PASSWORD"));
        config.setMaximumPoolSize(8);
        config.setConnectionTimeout(3_000);

        try (HikariDataSource pool = new HikariDataSource(config);
             Connection connection = pool.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement("SELECT 1");
             ResultSet rows = statement.executeQuery()) {
            if (!rows.next() || rows.getInt(1) != 1) {
                throw new IllegalStateException("Database ping failed");
            }
            System.out.println("JDBC connection OK");
        }
    }
}
```

Requires `com.zaxxer:HikariCP`, a JDBC driver, and a compatible logging adapter. In long-lived services, `pool` spans the application lifetime while each request merely borrows and returns a `Connection`.

## 7. Executing JDBC queries properly in an application

### 7.1. Borrowing and returning connections

To test connectivity at the JDBC layer, inject Spring Boot's managed `DataSource` and use `try-with-resources`:

```java
import org.springframework.stereotype.Component;
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

@Component
public class DatabaseProbe {
    private final DataSource dataSource;

    public DatabaseProbe(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean check() throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement("SELECT 1");
             ResultSet result = statement.executeQuery()) {
            return result.next() && result.getInt(1) == 1;
        }
    }
}
```

`try-with-resources` closes `ResultSet`, `PreparedStatement`, and returns `Connection` to the pool whether the call succeeds or throws. Run this check in tests or a protected health indicator; avoid exposing a public `/ping-db` endpoint or executing a probe query on **every** HTTP request.

### 7.2. Reading business data and managing transactions

In Spring Boot, `JdbcTemplate` shares the `DataSource` and integrates with `PlatformTransactionManager`, reducing transaction bugs on methods annotated with `@Transactional`.

Assuming an `orders` table with `id` and `status` columns:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import java.util.List;
import java.util.Optional;

@Repository
public class OrderRepository {
    private final JdbcTemplate jdbc;

    public OrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<String> statusById(long orderId) {
        List<String> statuses = jdbc.query(
                "SELECT status FROM orders WHERE id = ?",
                (rs, rowNum) -> rs.getString("status"),
                orderId
        );
        return statuses.stream().findFirst();
    }
}
```

The `?` placeholder is bound via parameters by the driver, preventing SQL injection from user input. For multi-table updates, place `@Transactional` at the **service layer**, using the same `JdbcTemplate`/transaction manager so JDBC operations share the Spring-managed transaction connection.

**Transaction note:** never call `dataSource.getConnection()` manually inside a `@Transactional` method to open a separate JDBC transaction; that connection will bypass the active Spring transaction. Prefer `JdbcTemplate` or `DataSourceUtils` per Spring conventions. Never hold a DB connection open across slow HTTP/gRPC calls or user interactions.

## 8. Pool sizing, retries, and handling failover

### 8.1. Pool size multiplies across all replicas

Suppose the system runs 6 Spring Boot pods, each with `maximum-pool-size: 8`:

```text
Configured max connections ≈ 6 pods × 8 = 48 connections
```

Add background workers, a batch app, and admin sessions, and total connections exceed 48. Factor in database/cluster/proxy limits, autoscaling replica maximums, active query ratios, and headroom for admin/failover operations. **Never raise `maxPoolSize` arbitrarily** to cure slow queries: oversized pools waste DB memory, increase context switching, and worsen lock contention.

An initial capacity check formula:

```text
Σ (instances per service × maximumPoolSize of service)
    + batch/BI/admin connections
    < actual database connection limit after subtracting headroom
```

Not every slot is always open simultaneously; this formula exposes the **upper bound** before scaling replicas upward.

### 8.2. Failover does not mean in-flight transactions finished

During an RDS/PolarDB primary switchover:

- Existing TCP connections can reset, running queries fail, uncommitted transactions roll back, or **commit outcome becomes unknown** if the fault hits after server processing before the client receives the response.
- DNS/proxy endpoints route **new connections** per service architecture; the driver and pool must still replace broken connections while respecting DNS TTLs and platform rules.
- HikariCP detects and evicts dead connections on borrow or use; it does not decide for the app whether to retry a write.
- Automatic retry is safe only when the operation is **idempotent** (such as a read-only query or a write guarded by an idempotency key/unique constraint plus state verification). Never blindly retry balance deductions, order creation, or inserts when commit status is uncertain.
- With PolarDB cluster endpoints using read/write splitting, test read-after-write, transactions, replica lag, and consistency settings on the actual endpoint/proxy. Never assume every `SELECT` always hits the primary.

Combine sensible timeouts, bounded retries with jitter, circuit breakers, and queues to absorb brief disruptions, grounded in actual business semantics and observed errors.

## 9. Monitoring and protecting connections

In a Spring Boot app with Micrometer/Actuator and observability configured, track these metric groups:

| Group | Metrics/signals | Meaning |
| --- | --- | --- |
| Pool | `active`, `idle`, `pending`, `total` connections | Shows in-use, waiting, and spare pool capacity. |
| Pool acquisition | connection borrow wait time, timeout count | Measures pool exhaustion/app bottlenecks. |
| Database | session count, CPU, memory, slow SQL, locks, IOPS | Separates pool bottlenecks from database bottlenecks. |
| Driver/network | TLS errors, timeouts, connection resets, DNS errors | Surfaces resolution, network, or failover issues. |
| Business | query/transaction latency, API error rate | Measures end-user impact. |

Hikari metrics typically appear under `hikaricp.connections.*` when Micrometer is wired; exact names depend on registry/version and should be verified directly. If `pending` remains high alongside `active` near max, investigate slow SQL, leaks, long transactions holding connections, and DB limits before enlarging the pool.

**Log security:** record only error category, SQLState, vendor error code, sanitized endpoint, timestamp, and trace/correlation ID; never log `spring.datasource.password`, JDBC URLs with secrets, sensitive query results, or SQL with raw bind values. `SQLException` messages and stack traces can also leak internal details; restrict access to log stores.

**Credentials:** use dedicated accounts, least privilege, and scheduled password rotation. During rotation, already-open connections stay authenticated under the old session; update the secret source and refresh/recreate the pool in a controlled rollout so new connections do not fail.

## 10. Diagnosing common connection errors

| Symptom | Possible cause | Priority checks |
| --- | --- | --- |
| `Connection timed out`, `Communications link failure`, `The connection attempt failed` | Wrong endpoint/port, DNS, VPC route, security group, whitelist, proxy, or firewall | Verify private/public endpoint; check DNS and TCP from **the app host itself**; check outbound rules and whitelists. |
| `Access denied` (MySQL) or `password authentication failed` (PostgreSQL) | Wrong username, password, host restriction, or login grants | Inspect database account and runtime secret without printing passwords in logs/terminals. |
| `SSLHandshakeException` / `certificate verify failed` | Server TLS disabled, wrong CA, expired cert, hostname mismatch | Check cert/CA against endpoint, sync clocks; keep CA/hostname verification enabled. |
| `Connection is not available, request timed out` from HikariCP | Pool out of idle slots, long queries/transactions, connection leaks | Check `active/pending`, slow SQL, thread dumps, exception paths, pool size. |
| `Too many connections` / session limit | Too many replicas/pools, batch jobs, or admin tools | Recalculate total pool across instances; check DB/proxy max connections and leaked connections. |
| `Connection is closed` / broken pipe / socket reset after maintenance | Stale connection, primary switchover, proxy/LB idle timeout | Tune lifetime/keepalive, DNS/reconnect, bounded idempotent retries. |
| Writes fail on cluster endpoint while reads succeed | Read-only endpoint, missing account privileges, read/write routing | Check endpoint type and app grants; verify writes hit a writable endpoint. |

Diagnostic order to minimize noise:

1. **Network layer:** DNS → TCP → VPC/route/whitelist → port.
2. **Security layer:** TLS handshake and certificates → account/password → SQL privileges.
3. **Pool/driver layer:** Hikari borrow timeout → driver connect/socket timeout → JDBC driver version.
4. **Query/DB layer:** locks, slow queries, session limits, disk/CPU, and execution plans.
5. **Failover layer:** incident timestamp, old connections, retries, and transaction/idempotency state.

During incidents, separate **borrowing a connection** from **executing SQL**. A single long-running query can drain the pool and cause new requests to report "cannot acquire connection"; raising `connection-timeout` only masks and delays the symptom.

## 11. Practice labs

### Lab A — Successful connection

1. Provision an RDS or PolarDB instance with an `orders` database and a least-privileged account. Pick MySQL or PostgreSQL.
2. Ensure the ECS/ACK pod has internal routing and is allowed in the database whitelist/security group.
3. Install the matching JDBC driver; set `DB_JDBC_URL`, `DB_USERNAME`, and `DB_PASSWORD` via env or secret store with CA/TLS verification.
4. Run `DatabaseProbe.check()` executing `SELECT 1`. Confirm `true` and zero secrets in logs.
5. Repeat with the other engine by swapping the dependency and JDBC URL; note differences in port, TLS options, and timeout units.

### Lab B — Safe pool and SQL verification

1. Create an `orders` table in a test schema with dummy rows; invoke `OrderRepository.statusById(id)` with various IDs.
2. Verify parameterized binding; observe connections returning to the pool via `active` before and after calls.
3. Send 5–10 concurrent requests in a test environment and measure connection borrow time. Never run exhaustion tests against a production database.
4. Intentionally vary `maximum-pool-size` and measure app latency vs DB session count. Explain why larger pools do not automatically boost throughput.

### Lab C — Fault tolerance testing

1. In a test environment, briefly block network access or point to a wrong endpoint; distinguish TCP errors from pool acquire timeouts.
2. Test wrong password, missing whitelist, and wrong CA in a test setup. Confirm diagnostics are actionable without exposing secrets.
3. Kill an idle connection and confirm the pool recovers with a new one. If a failover test environment is available, run switchover tests only under an approved plan.
4. For writes, add an idempotency key/unique constraint before testing retries; verify state lookup when commit outcome is uncertain.

### Acceptance checklist

- [ ] Right JDBC driver and endpoint/port copied from the console.
- [ ] Connects over restricted internal network; no open Internet whitelists.
- [ ] Credentials come from a secure secret source; TLS enabled with cert/hostname verification.
- [ ] Exactly one pool per application lifecycle (per DataSource), never created per request.
- [ ] Queries use `PreparedStatement`/parameter binding, close resources, and use Spring transactions where appropriate.
- [ ] Pool size is calculated across replicas and DB limits; driver and pool timeout units are not confused.
- [ ] Logs/metrics support investigation without containing passwords or sensitive bind parameters.
- [ ] Reconnect/failover plan in place; write retries occur only with verified idempotency.

## 12. Self-check questions

1. Why is `getConnection()` from HikariCP faster than opening a new JDBC connection per query, and what does `close()` actually do?
2. A service runs 12 pods, each with `maximum-pool-size=20`: what is the theoretical pool connection total? What other connection sources must be counted?
3. If TCP to the RDS endpoint succeeds yet Spring Boot reports `Access denied`, what should you investigate next?
4. How does MySQL `connectTimeout=5000` differ from PostgreSQL `connectTimeout=5`?
5. Why is `sslMode=VERIFY_IDENTITY` or `sslmode=verify-full` safer than encryption-only modes?
6. After a primary switchover, an order-creation command loses connection right at commit. Why can't it be retried blindly?
7. When Hikari `pending` is high, what negative consequences can raising `maximumPoolSize` cause on RDS/PolarDB?

## 13. References

Read further per your exact engine, edition, and driver version:

1. [Alibaba Cloud — Connect to an RDS for MySQL instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-a-client-or-cli-to-connect-to-an-apsaradb-rds-for-mysql-instance) — private endpoints, networking, whitelists, accounts.
2. [Alibaba Cloud — Connect to PolarDB for MySQL](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connect-to-polardb/) — cluster endpoints and Java JDBC.
3. [Alibaba Cloud — Connect to PolarDB for PostgreSQL](https://www.alibabacloud.com/help/en/polardb/polardb-for-postgresql/connect-to-polardb/) — endpoints, ports, psql/Java.
4. [Alibaba Cloud — RDS for PostgreSQL: endpoint and port](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/view-and-change-the-endpoints-and-port-numbers-of-an-apsaradb-rds-for-postgresql-instance) — internal, public, and proxy addresses.
5. [Alibaba Cloud — RDS for MySQL over SSL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/ssl-connect-to-the-rds-mysql-database) — CA, TLS, and Connector/J.
6. [MySQL Connector/J — Connecting securely using SSL](https://dev.mysql.com/doc/connector-j/en/connector-j-reference-using-ssl.html) — `sslMode` and server verification.
7. [PostgreSQL JDBC — Using SSL](https://jdbc.postgresql.org/documentation/ssl/) — `verify-full`, `sslrootcert`, and TLS.
8. [Spring Boot — SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html) — `spring.datasource`, JDBC, and HikariCP auto-configuration.
9. [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby) — pool sizing, `maxLifetime`, `keepaliveTime`, and timeouts.
