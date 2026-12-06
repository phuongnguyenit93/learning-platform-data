# Checking Broken Connections and Recovering After Disruptions

A Java application may be running steadily and then suddenly fail to obtain a JDBC `Connection`, hit errors executing SQL, or lose connectivity right at **COMMIT**. Causes can include a database restart, flaky network, a firewall closing idle connections, the pool handing out a broken session, hitting the allowed connection limit, or transactions holding resources too long. Proper handling depends on **what stage the transaction is in** and **whether we know the database-side outcome**.

This lesson belongs to the **Connections and Resources** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners will learn how to check connections using JDBC and connection pools, distinguish timeout/error categories, organize reconnects and safe retries, handle transactions with unknown outcomes, and monitor resources to minimize persistence-layer disruptions. Examples use Java JDBC and PostgreSQL; pool/driver parameters are explicitly marked illustrative because specific behaviors vary by version and DBMS.

## 1. What Is a JDBC Connection and Where Can It Break?

A **Connection** in JDBC is a logical communication session between the application and the DBMS. It is usually tied to a network connection and server-side session state: active transaction, isolation level, session variables, temporary tables, prepared statements, held locks, or open cursors.

~~~text
HTTP request
      |
      v
Java service / repository
      |
      v
DataSource / Connection Pool
      |          +-- connection 1 -> DB session 1
      |          +-- connection 2 -> DB session 2
      |          +-- connection 3 -> DB session 3
      v
Network / proxy / load balancer
      |
      v
PostgreSQL primary / database server
      |
      v
Transaction log + data files
~~~

When an application calls **dataSource.getConnection()** on a pool, it usually **borrows** a managed connection; when calling **close()**, it usually **returns** the connection to the pool rather than immediately closing the physical socket. The pool decides whether to reuse or discard a broken connection based on validation results and pool policy.

Distinctions to keep clear:

- **Connection is alive:** can communicate with the DBMS at check time.
- **Transaction is valid:** the server still recognizes the current transaction and allows continuing. An alive connection can still contain a transaction in an aborted/error state.
- **Business request succeeded:** the transaction committed and satisfied business conditions. Whether the connection broke does not answer this by itself.
- **Database is ready to serve:** one successful connection does not prove every query, replica, or DB feature is healthy.

A connection check only detects failure at **a single point in time**; it cannot guarantee the network will not drop right afterward.

## 2. Common Disruption Patterns and Symptoms

| Scenario | Symptom in Java | Likely cause | Handling direction |
|---|---|---|---|
| DBMS restart or failover | Old connection throws I/O error or is closed | Old server session lost | Discard broken connection, wait for endpoint recovery, borrow new connection |
| Firewall/NAT expires idle session | First SQL after idle period fails | Stale socket, silent connection drop | Appropriate pool validation/keepalive, lifetime configuration |
| Network drops during query | Timeout, socket reset, SQL exception | Query results may be incomplete | Clean up resources, classify read/write before retrying |
| Network drops right at COMMIT | Client receives no acknowledgment | Commit may already have occurred on server | **Reconcile operation ID**, do not unconditionally retry write |
| Pool exhausted | `getConnection()` waits then times out | Long transactions, connection leaks, traffic spike | Measure active/idle/pending, fix prolonged connection holding |
| DB rejects new connections | Connection limit, authentication, or startup error | Server overload, config, or permissions | Fix root cause; bounded retry if transient |
| Transaction aborted by deadlock/serialization | Conflict SQLSTATE, transaction aborted | Unacceptable concurrent execution schedule | Rollback and retry **entire** transaction if safe |

**Broken connection**, **pool timeout**, and **SQL timeout** are three distinct failure classes. They can happen together, yet must be measured and classified separately.

### 2.1. Database Restarts and Failover

When a PostgreSQL primary restarts, open backend sessions normally terminate. The application's old connection may remain as an object in the pool until the pool or a subsequent I/O call detects it is unusable. If infrastructure promotes a standby to become the new primary, new connections may have to reach a new endpoint; DNS, proxies, or multi-host drivers must support updating routes appropriately.

An open transaction on the old primary **cannot continue** on a new connection. After failover, determine whether the transaction committed, open a new transaction for subsequent work, and account for possible data loss based on your actual replication configuration.

### 2.2. Idle Connections Closed at the Network Layer

A firewall or load balancer may close long-idle sockets without notifying the application immediately. When the pool hands out such a connection, the first SQL statement fails. Modern pools typically validate connections on borrow when needed, manage lifetimes, and can run keepalives on idle connections.

Distinguish discarding one stale socket from the **database genuinely being unavailable**. If just one connection died, borrowing another may succeed; if the server has not recovered, opening thousands of new connections will only make matters worse.

## 3. Checking Broken Connections with JDBC

### 3.1. isClosed() Only Checks JDBC-Side State

~~~java
boolean closed = connection.isClosed();
~~~

**isClosed()** reports whether the JDBC object has been marked closed or unusable as far as the driver knows. It is **not a full network probe**. A socket disconnected on the server side may not yet be detected by the driver; **isClosed() == false** does not mean the next query is guaranteed to run.

### 3.2. isValid(timeoutSeconds) to Confirm Communication

JDBC provides:

~~~java
try (Connection connection = dataSource.getConnection()) {
    boolean usable = connection.isValid(2); // up to ~2 seconds per JDBC API
    if (!usable) {
        throw new SQLException("Invalid connection");
    }
}
~~~

**Connection.isValid(int timeoutSeconds)** gives the driver an opportunity to check connection health with the DBMS. The timeout parameter is in **seconds** and must be non-negative; the driver may use an appropriate protocol request or other mechanism. It may return **false** or throw `SQLException` if validation fails; exact timeout and execution details depend on the driver.

**Do not call isValid() before every SQL statement** as an absolute guarantee: after `isValid` returns true, the network can still drop before the next statement executes. This is the **time of check / time of use** problem. Normally, let the pool manage validation while still catching `SQLException` around real operations.

### 3.3. Validation Query

Some older pools/drivers or special setups use a lightweight query to check health:

~~~sql
SELECT 1;
~~~

A `SELECT` verifies the server responds, yet it still costs **one round trip**, does not guarantee an open transaction is valid, and does not prove every table or disk is healthy. Where drivers support **isValid()** well, many pools prefer JDBC's native validation over custom validation queries.

### 3.4. Do Not Run Health Checks Inside a Failed Business Transaction

A PostgreSQL transaction can be marked **aborted** after a SQL error. The connection may still be alive, yet any new SQL inside that transaction is rejected until **ROLLBACK**. Running **SELECT 1** on that failed transaction may not behave as expected; it does not prove the server is down.

The right workflow is to detect the error, rollback or discard the connection as appropriate, and **start a new transaction** if needed. The pool should receive back a connection whose transaction, isolation, and session state have been cleaned up per its contract.

## 4. Classifying Errors and Choosing Actions

Java JDBC reports errors via **SQLException**, including **getSQLState()**, **getErrorCode()**, and subclasses like **SQLTransientConnectionException** and **SQLNonTransientConnectionException**. No single criterion fits every driver and DBMS identically.

### 4.1. Key SQLSTATE Codes

| SQLSTATE or class | Common meaning in PostgreSQL | Suggested action |
|---|---|---|
| **08xxx** | Connection error class, e.g., unable to establish or lost connection | Discard broken connection, pinpoint failure stage; retry only if safe for business logic |
| **08001** | SQL client unable to establish SQL connection | Check endpoint, network, DNS, connection limits, related auth errors |
| **08006** | Connection failure | Do not continue the transaction on this connection |
| **40001** | Serialization failure | Rollback/clean up transaction and retry **entire** transaction if budget remains |
| **40P01** | Deadlock detected | Usually retry entire transaction; also standardize lock acquisition order |
| **57014** | Query canceled, possibly due to statement timeout or cancel request | Inspect deadline/cause; do not retry blindly |
| **57P01** | Admin shutdown (PostgreSQL) | Can occur when DB stops; check service health before retrying |
| **53300** | Too many connections | Shed load, check pools/limits; aggressive retries make it worse |
| **28xxx** | Authentication/authorization errors | Fix credentials/privileges; do not auto-retry like network errors |

Note that **08xxx** describes a connection error and **does not indicate whether SQL or COMMIT already ran on the server**. For instance, COMMIT may succeed before the response is lost, so even with `08006` you must still apply reconciliation for write operations.

On other DBMSs, vendor codes and states may differ. Persistence adapters can encapsulate per-driver error classification; avoid scattering raw SQLSTATE string comparisons across every repository.

### 4.2. Distinguish Three Decision Groups

1. **Failed before any transaction or SQL was sent:** may retry borrowing a new connection after a bounded wait if no business effect occurred.
2. **Transaction explicitly aborted by the DB:** e.g., clearly classified serialization failure; may re-run the entire transaction provided no non-reversible external side effects occurred.
3. **Failed after write operations were sent with unknown outcome:** especially COMMIT, INSERT, or updates that may have run; require idempotency and reconciliation rather than blindly resending.

**A transient infrastructure error does not mean business operations may be re-executed unconditionally.**

## 5. Timeouts Across Different Layers

A request can encounter multiple timeout mechanisms; setting a single value for everything is inadequate.

~~~text
HTTP request deadline
   └── Connection pool acquisition timeout
         └── Connect / login timeout when opening new socket
               └── JDBC statement/query timeout
                     └── DB lock wait / statement execution
                           └── Network socket read timeout
~~~

These timeouts **do not necessarily nest to the exact millisecond**; this diagram shows their structural relationship to locate where waits occur.

| Timeout | What it protects | Points to note |
|---|---|---|
| **Pool connectionTimeout** | Bounds time waiting to borrow a connection from pool | Expiration usually means pool busy or unable to create connections in time |
| **Connect/login timeout** | Bounds connection setup and login time | May depend on driver, DNS, TLS, and OS |
| **Statement/query timeout** | Bounds SQL runtime per JDBC/DBMS | Not every driver guarantees interrupting all socket waits |
| **Socket read timeout** | Bounds waiting for network response bytes | Timeout can leave server-side outcome unknown |
| **Lock timeout** | Bounds waiting for locks at database | Distinct from total transaction duration |
| **Transaction timeout** | Bounds transaction duration or age per framework/DB | Long transactions still consume connections and may hold locks |
| **HTTP deadline** | Bounds end-to-end request handling | Total retries/backoffs must fit within this budget |

For PostgreSQL, consider configuring **statement_timeout**, **lock_timeout**, **idle_in_transaction_session_timeout**, and **transaction_timeout** (depending on version). In JDBC, **Statement.setQueryTimeout(seconds)** is a statement-level mechanism; it does not replace connect timeouts or HTTP deadlines.

Pick values based on SLOs, observed latencies, and business operation lengths. If an API only has a 2-second budget, three attempts of 3-second queries plus backoff is an inconsistent policy.

## 6. Connection Pool: Validating, Evicting, and Recreating Connections

A pool like **HikariCP** typically handles borrowing/returning connections, limiting concurrency, validating health, and managing lifetimes. The application remains responsible for closing JDBC resources properly and deciding which transactions are safe to retry.

### 6.1. Connection Lifecycle in a Healthy System

~~~text
Create new connection -> validate -> idle state in pool
                            |
Request borrows <-----------+
   |
   +-> SQL / transaction
   |
   +-> close() on JDBC wrapper
            |
            +-> Pool cleans state/validates per policy
                      |
              +-------+-------+
              |               |
         Return to idle    Destroy broken/expired connection
                                  |
                            Create new connection when needed
~~~

Calling **close()** inside `try-with-resources` is the baseline to avoid connection leaks. With a pool, it returns the logical resource; the pool may decide to keep, reset, or close the physical connection.

### 6.2. Parameters to Understand

| Parameter (HikariCP example) | Purpose | Choices to weigh |
|---|---|---|
| **maximumPoolSize** | Caps concurrent connections from one instance | Depends on DB limits, instance count, load, and hold time |
| **connectionTimeout** | Wait time to borrow a connection | Must align with API deadlines and incident handling |
| **validationTimeout** | Budget to confirm connection validity | Should be shorter than borrow wait time per pool constraints |
| **maxLifetime** | Maximum age of a connection in pool | Should be shorter than network/DB age limits with a safety margin |
| **idleTimeout** | Caps how long surplus idle connections stay alive | Does not automatically apply to all minimum-idle configurations |
| **keepaliveTime** | Periodically probes eligible idle connections | Adds minor traffic; must match network timeouts and pool limits |
| **leakDetectionThreshold** | Aids diagnosing long-held connections | Warnings do not prove real leaks; long valid transactions can trigger them |

Example **only to illustrate parameters**, not a universal optimal config:

~~~properties
# Spring Boot + HikariCP: check exact version and infrastructure.
spring.datasource.hikari.maximum-pool-size=12
spring.datasource.hikari.connection-timeout=3000
spring.datasource.hikari.validation-timeout=2000
spring.datasource.hikari.max-lifetime=1500000
spring.datasource.hikari.keepalive-time=300000
~~~

Durations above are in **milliseconds** per HikariCP configuration. **maxLifetime=1,500,000 ms** is 25 minutes; **keepaliveTime=300,000 ms** is 5 minutes. Values only make sense when compared against DB connection lifetimes, proxy/NAT timeouts, and how many instances connect to the database.

**Do not blindly double maximumPoolSize based on CPU count.** With 20 app instances each having a pool of 30, the app alone can open 600 connections, exceeding DB capacity. DB limits must also subtract admin, replication, background job, and other software connections.

### 6.3. When Should a Broken Connection Be Discarded?

A connection experiencing network/I/O failures that leave protocol or transaction state untrustworthy generally must be **removed from reuse**. Pools/drivers normally recognize severe enough exceptions and destroy the physical connection. Applications should not write custom internal socket-closing logic or assume every `SQLException` renders the connection unusable.

**Validation before borrow** lowers the chance of encountering stale sockets, yet never replaces **exception handling during queries**. On a mid-transaction network drop, a new connection does not inherit the old transaction.

### 6.4. Notes on Session State

A connection can carry session state set by an earlier request: **autoCommit**, isolation level, read-only, schema/search path, temporary objects, or session variables. Upon return to the pool, states must be reset according to the pool contract and how the application manages transactions.

Do not pass a JDBC `Connection` across multiple request threads to run statements concurrently; let each transaction/request borrow and return connections within its designed scope. `PreparedStatement` and `ResultSet` must be closed promptly.

## 7. Java JDBC: Safe Retry for a Read-Only Query

For a pure read-only `SELECT` with no external database side effects and repeatable results, handling a connection error before receiving results can usually be done by **discarding the attempt**, borrowing a fresh connection, and re-running the query. Retries still require **attempt limits**, **jittered backoff**, and **deadlines**.

The example below assumes an **orders** table with columns **id**, **customer_id**, and **created_at**; `DataSource` is configured with a pool and driver. Using JDBC 4.x:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import javax.sql.DataSource;

public final class OrderReader {
    private static final int MAX_ATTEMPTS = 3;
    private final DataSource dataSource;

    public OrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<Long> findRecentOrderIds(long customerId)
            throws SQLException, InterruptedException {
        if (customerId <= 0) {
            throw new IllegalArgumentException("customerId must be positive");
        }

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                return queryOnce(customerId);
            } catch (SQLException failure) {
                if (!isConnectionFailure(failure)
                        || attempt == MAX_ATTEMPTS) {
                    throw failure;
                }

                // Each attempt has already closed Connection/Statement/ResultSet.
                // Wait outside any transaction without holding a connection.
                long capMillis = Math.min(250L, 50L << (attempt - 1));
                long delay = ThreadLocalRandom.current()
                        .nextLong(capMillis + 1);
                try {
                    Thread.sleep(delay);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
        throw new IllegalStateException("Unreachable branch");
    }

    private List<Long> queryOnce(long customerId) throws SQLException {
        String sql = "SELECT id FROM orders "
                + "WHERE customer_id = ? "
                + "ORDER BY created_at DESC, id DESC LIMIT 20";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            // Statement SQL timeout; socket and pool need separate config.
            statement.setQueryTimeout(3);
            statement.setLong(1, customerId);

            List<Long> ids = new ArrayList<>();
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    ids.add(rows.getLong("id"));
                }
            }
            return ids;
        }
    }

    private static boolean isConnectionFailure(SQLException exception) {
        // Narrow example for drivers emitting standard SQLSTATE.
        String state = exception.getSQLState();
        return state != null && state.startsWith("08");
    }
}
~~~

**Why is this example safer to retry than a write?** This `SELECT` only returns a list of IDs and performs no data modifications or side effects. On connection loss, that attempt's partial state is discarded; the fresh attempt builds the entire `ResultSet` anew. **Never assume every SELECT is purely read-only**: SQL functions or procedures can write data, and retrying against a newer snapshot may return updated results.

Limitations of this example:

- It only recognizes class **08** SQLSTATE errors; some drivers/pools emit other transient signals. Production code needs a DBMS-specific classification adapter plus an overall request time budget.
- It does not handle write transactions, uncertain COMMIT outcomes, or non-connection SQL errors. A **40001** error in a write transaction requires retrying the entire transaction under its own policy.
- **statement.setQueryTimeout(3)** does not guarantee all network waits end in exactly 3 seconds. Configure socket timeout/login timeout and request deadlines as well.
- **Thread.sleep** illustrates synchronous handling; in reactive/non-blocking systems, use non-blocking delay operators instead of pinning worker threads.
- After failover, a retried read may observe different data than the previous session. If the API contract requires snapshot consistency or read-your-writes, add routing and consistency policies.

### 7.1. Never Use Reconnect to Resume an In-Flight Transaction

Mistake:

~~~text
Connection A:
  BEGIN
  UPDATE accounts SET balance = balance - 100 WHERE id = 1
  -> connection lost

Connection B (new):
  UPDATE accounts SET balance = balance + 100 WHERE id = 2
  COMMIT
~~~

The two commands executed in two separate transactions. There is no atomicity guarantee between them. Determine how transaction A ended, then **re-run the entire operation in a new transaction** if safe. If connectivity dropped at COMMIT, reconcile before retrying.

## 8. Write Transactions: Indeterminate COMMIT Outcomes

This is the scenario requiring the greatest care.

~~~text
Java service                  Database
    |                            |
    |--- INSERT order ---------->|
    |<-- SQL succeeded ----------|
    |--- COMMIT ----------------->|
    |                      COMMIT completed
    |                     (transaction logged)
    |       X connection lost     |
    |<-- response never arrives --X
    |
    +--> SQLException: Java DOES NOT KNOW whether commit succeeded
~~~

An exception from **connection.commit()** **does not prove the transaction failed to commit**. The DB may have committed and the response was lost; or the transaction may have aborted. **Calling rollback on the remaining or a new connection cannot undo a commit that already completed.**

Therefore, distinguish:

- **Definitely failed before sending writes:** can retry after reconnecting per policy.
- **DBMS clearly returned an aborted transaction error** (e.g., serialization failure): rollback/clean up and retry the entire operation if safe.
- **I/O/timeout error at or after COMMIT:** **unknown outcome**; reconcile business state against the authoritative source before deciding.

### 8.1. Designing Idempotency with operation_id

A common pattern for order creation:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operation_id VARCHAR(80) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

**operation_id** must remain stable for the **same logical request**, even when the client retries after a timeout. Write `operation_id` **in the same transaction** as the primary data mutation.

After reconnecting, use a new connection reading from the **primary or a read source with appropriate guarantees**:

~~~sql
SELECT id, customer_id, amount
FROM orders
WHERE operation_id = ?;
~~~

Three scenarios to handle:

1. **Row exists and data matches the request:** return the result of the already completed operation; avoid inserting a second time.
2. **Row exists but data differs:** report an idempotency key conflict; do not treat as the same request.
3. **No row found yet:** do not immediately conclude the DB definitely did not commit if the old request could still be in flight or a replica is lagging; resolve the old transaction's status, rely on UNIQUE constraints, and apply appropriate reconciliation/timeout policies.

For payment or money-transfer systems, `operation_id` must also tie to external systems and business states to avoid repeating side effects that already succeeded.

### 8.2. Do Not Equate "Reconnect" with "Retry"

**Reconnect** only establishes a new communication channel. **Retry** is the decision to re-execute business work. A system may reconnect cleanly yet **must not** re-run a charge if the prior commit has not been verified.

If a transaction sends emails, publishes messages, or calls external HTTP APIs, those effects **do not roll back** automatically with the database transaction. Use a **transactional outbox**, partner idempotency keys, or compensating workflows instead of re-firing side effects on every attempt.

## 9. Recovering After Database Restart, Failover, or Network Outage

A resilient application needs a clearer recovery procedure than looping **getConnection()** indefinitely.

~~~mermaid
flowchart TD
    A["Detect connection error or pool timeout"] --> B["Log error type and failure stage"]
    B --> C["Close resources, evict broken connection via pool"]
    C --> D{"Is DB endpoint ready?"}
    D -->|No| E["Throttle load + backoff/circuit breaker"]
    E --> D
    D -->|Yes| F["Borrow new connection"]
    F --> G{"What type of request?"}
    G -->|Pure read SELECT| H["Bounded retry within deadline"]
    G -->|Transaction definitely aborted| I["New transaction, re-run from start"]
    G -->|Write/COMMIT outcome unknown| J["Reconcile operation_id"]
    H --> K["Return result or final error"]
    I --> K
    J --> K
~~~

The diagram summarizes the decision tree; in production, never spin in an unbounded DB health-check loop. Instead of each request probing the database independently, use **circuit breakers**, health probes, and concurrency throttling to avoid connection storms while the DB restarts.

### 9.1. DBMS Startup/Recovery State

A DB may open its TCP port before being ready for write transactions because it is still recovering or is currently a read-only standby. Verify endpoint, node role, and run appropriately scoped checks before routing write traffic.

In PostgreSQL, you can check instance role via:

~~~sql
SELECT pg_is_in_recovery() AS is_in_recovery;
~~~

- **TRUE**: instance is in recovery/standby mode and normally rejects application writes.
- **FALSE**: instance is not in recovery; still check permissions, target DB readiness, and routing rules before treating it as the valid primary.

Never build a failover algorithm on this query alone; identifying the valid primary and preventing split-brain is the job of cluster orchestration.

### 9.2. Rerouting After Failover

When the primary changes, the pool must gradually replace connections pointing to the old node with connections to the new endpoint. Appropriate DNS/driver/proxy config, TTLs, and timeouts may be required; not all drivers discover cluster topology the same way.

Even after connecting successfully to the new primary, **pre-failover transactions do not migrate**. With asynchronous replication, the new primary may lack transactions recently committed on the old primary; actual RPO depends on architecture. Critical operations must reconcile idempotency against the authoritative system.

### 9.3. Avoiding Reconnect Storms

Suppose 50 instances each have a pool max of 20 connections. When the DB comes back, if every instance fills its pool and retries immediately, the database can receive **1,000 connection attempts** simultaneously.

Measures to consider:

- Cap per-instance pool size within the total DB connection budget.
- Use jittered backoff for retries and connection creation where supported by libraries.
- Cap concurrent requests waiting on the DB; fail fast while the dependency has not recovered.
- Use a circuit breaker with limited half-open probing so not all requests probe at once.
- Monitor connection creation rates, pool pending counts, and too-many-connections errors.
- Check for connection leaks and long-held transactions before simply increasing pools.

## 10. Connection Leaks and "Fake DB Outages"

Not every **getConnection() timeout** is caused by a network outage. Common application bugs include:

~~~java
// Wrong: method borrows a connection and forgets to close on exceptions.
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement(sql);
ResultSet resultSet = statement.executeQuery();
// If an exception occurs, multiple resources may remain unreturned.
~~~

Fix with **try-with-resources**:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            // Process each row; do not hold ResultSet across requests.
        }
    }
}
~~~

The snippet assumes **sql** is a valid prepared SQL string with required parameters bound if applicable. In real code, use **PreparedStatement** placeholders for user inputs rather than concatenating user values directly into SQL.

**Connection leaks** can stem from missing closes, holding a `ResultSet` across slow HTTP response streaming, or transactions spanning slow HTTP calls. Once the pool runs out of slots, new requests continuously time out even though PostgreSQL is healthy.

### 10.1. Long Transactions and Idle in Transaction

A connection in **idle in transaction** state may still hold a transaction, snapshot, and sometimes locks. If many such sessions exist, the pool can exhaust and the DB must retain old row versions longer than necessary.

Practical rule: wrap transactions around **the reads/writes requiring atomicity**, rather than opening a transaction at the start of a request and holding it across JSON serialization, external service calls, user waits, or file uploads.

## 11. Inspecting Failures at the Application Tier and PostgreSQL

Pinpointing the root cause requires data from both Java/pool and the DBMS.

### 11.1. Application Metrics

| Metric | Signal |
|---|---|
| **pool.active / pool.idle / pool.pending** | High active, 0 idle, and rising pending: pool is exhausting |
| **connection.acquire.duration** | Time waiting to borrow a connection is climbing |
| **connection.creation.failures** | DB rejecting new connections or network/auth broken |
| **connection.validation.failures** | Many stale connections detected |
| **jdbc.query.duration** | Slow SQL, distinct from slow connection acquisition |
| **jdbc.sqlstate.errors{class}** | Classifying errors 08, 40, 53, 57... |
| **transaction.commit.unknown_total** | Count of COMMITs with indeterminate outcome |
| **transaction.retry_total{reason}** | Retry counts by cause, not just final outcome |
| **pool.connection.hold.duration** | Connections held too long, possibly due to long transactions or leaks |

Metric names are **design suggestions**, not exact names emitted by every library out of the box. When logging errors, include SQLSTATE, operation, timestamp, pool/DB endpoint, and correlation ID; never log passwords, connection strings with credentials, or sensitive parameters.

### 11.2. PostgreSQL Diagnostic SQL Queries

Check max connections limit:

~~~sql
SHOW max_connections;
~~~

Count sessions by state in the current database:

~~~sql
SELECT state, COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY sessions DESC;
~~~

Find long-running open transactions:

~~~sql
SELECT pid,
       state,
       now() - xact_start AS transaction_age,
       wait_event_type,
       wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Inspect database-level transaction totals and deadlocks:

~~~sql
SELECT datname, xact_commit, xact_rollback, deadlocks
FROM pg_stat_database
WHERE datname = current_database();
~~~

**xact_rollback** covers many causes, not only connection or serialization errors. **deadlocks** is not the count of lost connections. Correlate with SQLSTATE metrics and application logs.

**Permission note:** in PostgreSQL, viewing session details for other users depends on roles and version; only permitted info is shown.

### 11.3. Rapid Triage Procedure

1. **Classify failure point:** `getConnection`, `executeQuery`/`executeUpdate`, `commit`, or `close`.
2. **Check blast radius:** one pod, one network zone, or all instances?
3. **Inspect pool:** active/idle/pending and connection hold durations.
4. **Inspect DBMS:** restarts/recovery/failover, excess sessions, locks, or long queries?
5. **Inspect infrastructure:** DNS, TLS, firewall idle timeouts, proxies, routing, and network limits.
6. **Assess data impact:** any writes or uncertain COMMITs needing reconciliation?
7. **Recover safely:** fix cause, verify new endpoint, and retry within budget.
8. **Monitor post-incident:** error rates drop, pool stabilizes, idempotent requests do not duplicate effects.

## 12. Real-World Scenarios for Selecting a Strategy

### Scenario A — Old Connections Die After 30 Minutes Idle

**Symptom:** first request after a quiet period hits SQLSTATE 08006; subsequent requests succeed.

**Analysis:** likely firewall/NAT or DB closing idle sockets. Check timeouts across pool, DB, and network. Enable appropriate pool validation or keepalive/maxLifetime bounds. Keep catching I/O errors during SQL since validation cannot eliminate all races.

**Avoid:** calling `SELECT 1` twice before every request or enlarging the pool without investigating.

### Scenario B — Pool Exhausted While PostgreSQL Is Healthy

**Symptom:** `getConnection` timeouts, no DB restart; pool active equals `maximumPoolSize`, pending rising.

**Analysis:** measure transaction/connection hold durations, hunt for leaks or slow queries, consider DB capacity/concurrency limits. You may increase the pool after summing connections across all instances, though if the root cause is a leak, raising the pool only delays failure.

### Scenario C — Failover During Order Creation

**Symptom:** Java calls COMMIT and gets `SQLException`; new endpoint works a few seconds later.

**Analysis:** you cannot assume the transaction failed. Use the `operation_id` persisted in the same transaction, connect to the new authoritative primary to reconcile, and verify matching data. Under async replication, factor in RPO and cluster request-handling policies.

**Avoid:** generating a new `operation_id` to "retry just to be safe."

### Scenario D — Deadlock in Funds Transfer

**Symptom:** SQLSTATE 40P01, two transactions wait on two rows in opposite orders.

**Analysis:** this is a transaction conflict, not necessarily a broken connection. Rollback and retry the **entire transaction** if there are no non-idempotent side effects, and standardize lock acquisition ordering to reduce deadlocks.

**Avoid:** closing connections en masse over a single deadlock or retrying only the final credit statement.

### Scenario E — Query Slower Than HTTP Deadline

**Symptom:** user sees a timeout, yet the DB keeps executing SQL for a while afterward.

**Analysis:** client timeout does not necessarily cancel server-side SQL immediately. Review statement timeout, socket timeout, transaction timeout, and cancellation flow. For writes, treat post-timeout outcomes as unknown and reconcile instead of blindly resending.

## 13. Security and Resilience

When reconnecting, never apply "temporary" workarounds such as disabling TLS, skipping certificate verification, over-privileging DB accounts, or embedding passwords in source code. Authentication errors do not belong to the group for infinite retries.

A well-designed application:

- Loads credentials from a proper secrets mechanism supporting rotation.
- Protects connections with TLS where required by deployment model; validates certificates/hostnames per policy.
- Logs errors without exposing URIs containing passwords or sensitive query data.
- Defines least-privilege accounts/roles per service.
- Ensures pools and drivers reload valid configuration when credentials rotate.

- Uses operation IDs for reconciliation without exposing customer data in keys or logs.
- Has a plan when the DB is recovering or the authoritative source is unreachable: return a transient error, retain info for reconciliation, and never report false success.

Connection errors are also an infrastructure signal; firing unbounded operations before the system recovers can trigger a **retry storm**, hurting overall recovery.

## 14. Self-Check Exercises

### Exercise 1 — isClosed and isValid

A `Connection` returns **isClosed() == false**. An engineer concludes every subsequent SQL statement will work fine. Is the reasoning valid?

**Hint:** no. `isClosed` mainly reflects what the driver knows locally; the socket may already be stale. `isValid` or pool validation checks better at that moment, yet the connection can still drop afterward.

### Exercise 2 — Connection Pool Timeout

The application reports timeouts when calling **getConnection()**. PostgreSQL responds fast to direct queries, yet pool active is at max and pending keeps rising. What should be checked first?

**Hint:** look for long-held connections, idle transactions, unclosed `ResultSet`/`Connection`, or requests waiting on external services inside transactions. Do not assume the DB lost connectivity.

### Exercise 3 — Retry After SQLSTATE 08006

A pure read-only `SELECT` hits `08006`; the request still has time budget and policy allows three attempts. What can be done?

**Hint:** close/discard the broken connection, wait with jittered backoff if budget allows, borrow a new connection, and re-run the entire `SELECT`. Do not reuse the old `ResultSet`.

### Exercise 4 — COMMIT Fails on Java Side

A service inserts an order and calls COMMIT; the client times out and does not know whether the DB committed. Can it immediately use a new `operation_id` to INSERT again?

**Hint:** no. Reconcile the old `operation_id` against the authoritative source and verify the data; idempotency plus UNIQUE constraints prevent duplicate creation.

### Exercise 5 — Deadlock or Broken Connection?

A transaction receives PostgreSQL **40P01**. Can you conclude the socket is broken?

**Hint:** no. That is a deadlock; rollback and retry the whole transaction (if safe) and fix lock ordering. The socket may still be usable after rollback depending on transaction/driver state.

### Exercise 6 — Pool Sizing

A DB allows ~200 app sessions after subtracting other connections. There are 20 instances, each setting `maximumPoolSize=20`. What is the risk?

**Hint:** theoretical total of 400 connections exceeds the DB budget. Sum across all instances, actual usage, and reserves rather than sizing for a single instance in isolation.

### Exercise 7 — Failover and Consistency

An application reconnects cleanly to a new primary after asynchronous failover. Can we assume every COMMIT acknowledged on the old primary exists on the new primary?

**Hint:** no. Consider RPO, replication lag, and failover protocol; reconcile critical operations.

### Exercise 8 — Multi-Layer Timeouts

Statement timeout is 3 seconds, pool acquisition timeout is 10 seconds, and HTTP request deadline is 5 seconds. What can happen?

**Hint:** the request can hit its HTTP deadline before obtaining a connection or before SQL runs. Coordinate layer timeouts with the end-to-end budget.

## 15. Key Takeaways to Apply

**Checking broken connections** spans multiple layers: JDBC object state, DBMS validation via **isValid()** or pool checks, transaction state inspection, and infrastructure endpoint monitoring. No check guarantees a connection lives forever; always handle `SQLException` around real operations.

**Recovering from disruptions** starts by discarding broken connections, returning resources properly, throttling load, borrowing fresh connections once the DB is ready, and deciding retries based on **operation type**. Pure read queries may retry within a bounded budget; explicitly aborted transactions must restart from the beginning; and **COMMIT with an unknown outcome** requires idempotency and reconciliation before repeating writes.

In the Java persistence layer, establish clear transaction boundaries, use `try-with-resources` or a transaction manager, align pools and timeouts with SLOs, and monitor SQLSTATE errors and connection hold times. Together, these reduce connection errors, prevent duplicate business effects, and bring services back to steady operation after restarts, failovers, or network disruptions.
