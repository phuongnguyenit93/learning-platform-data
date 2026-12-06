# Distinguishing Connection Wait, Query Wait, and Transaction Wait

A Java API reporting "database timeout" does not tell you what failed in the system. Perhaps the request **failed to obtain a connection from the pool**, connected but the **SQL statement was waiting on a lock**, or individual SQL statements were fast while the **transaction was held open too long**. These three situations require three different ways of observing, bounding time, and remediating.

This lesson belongs to the **Connections and Resources** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal of the module is to understand durable data persistence in Java applications—from data modeling, queries, and indexes to transactions, isolation, connection error handling, security, and performance. This lesson focuses on **time boundaries** and **JDBC resource lifecycles**, illustrated with **HikariCP, PostgreSQL, and Spring**. Parameter names, units, and cancellation mechanics vary by driver, pool, transaction manager, and database version; verify your actual stack rather than applying one configuration across every platform.

## 1. Learning Objectives

After this lesson, learners can:

- Pinpoint the start and end of **connection wait timeout**, **query timeout**, and **transaction timeout**.
- Distinguish **waiting to acquire a connection from the pool**, **establishing a network connection to the DB**, **waiting on locks**, **waiting for SQL results**, and **connections sitting idle inside a transaction**.
- Choose where to apply timeouts in **HikariCP**, **JDBC**, **Spring**, and **PostgreSQL**.
- Predict what happens to an **open transaction** after a SQL statement or connection times out.
- Design time limits accounting for HTTP deadlines and safe error handling prior to retry.
- Use metrics, logs, and diagnostic queries to identify real root causes instead of arbitrarily raising timeouts.

## 2. What Stages Does a Request Pass Through?

Consider the **POST /orders** API: the service must acquire a connection, check and deduct inventory, insert an order, and then commit.

~~~text
HTTP request
    |
    v
[ Wait for pool to issue connection ] ------ pool acquisition timeout
    |
    v
[ Open TCP/TLS + authenticate ] ----------- physical connect timeout
    |        (if pool must create new connection)
    v
[ BEGIN / transaction starts ]
    |
    +--> [ SQL 1: lock wait + execute + receive results ] -- query/statement timeout
    |
    +--> [ Java logic / SQL 2 / SQL 3 ... ]
    |
    +--> [ COMMIT, including required sync steps ]
    |
    v
[ Close or return connection to pool ]
    |
    v
HTTP response
~~~

This diagram shows a **possible** path; not every request opens a new network connection. Pools normally reuse open connections; with some transaction managers, acquiring a physical connection may happen at transaction start or be deferred until the first SQL statement. Know the actual starting point before setting timeouts.

The three time budgets do not necessarily start at the same moment:

| Type | Primary time interval | Who usually configures it? | When time expires |
| --- | --- | --- | --- |
| **Pool connection wait** | From borrowing connection until pool issues one | Pool, e.g., HikariCP **connectionTimeout** | Fails to borrow connection in time; usually no new SQL executed yet |
| **Physical connection setup** | TCP/TLS/login when creating a connection | Driver/OS, e.g., PostgreSQL JDBC **connectTimeout** and related login timeouts | New connection not created; pool may continue retry strategy up to its own limit |
| **Query wait (statement/query)** | From SQL submission/execution to completion per limiting component's contract | JDBC **Statement.setQueryTimeout**, PostgreSQL **statement_timeout** | SQL requested to cancel or terminated by DB per its mechanism; transaction may need rollback |
| **Transaction wait** | A transaction from start until end or deadline exceeded | Transaction manager or DBMS itself if supported | May be marked rollback-only, reject operations, or cancel depending on implementation; does not automatically interrupt arbitrary Java code |

**Lock wait timeout** is a separate limit counting only while SQL waits to acquire a lock; it is a possible sub-interval of query time. **Socket read timeout** and **idle-in-transaction timeout** are also distinct mechanisms—never lump their names together for convenience.

## 3. Pool Connection Wait Timeout

Java applications typically use a **DataSource** backed by a connection pool such as HikariCP. The pool maintains physical connections for multiple requests to borrow and return.

Suppose a pool has at most 10 connections. All 10 are held by other requests when the 11th request calls **dataSource.getConnection()**. It must wait for a connection to be returned or supplied by the pool within the configured limit. In HikariCP, **connectionTimeout** is the **maximum time a client waits to obtain a connection from the pool**, in **milliseconds**.

Example Spring Boot configuration using HikariCP:

~~~properties
spring.datasource.hikari.maximum-pool-size=10
spring.datasource.hikari.connection-timeout=2000
~~~

Under this configuration, a request normally will not wait forever inside **getConnection()**: if the pool cannot provide a connection within the limit, it throws an error. This **does not mean a SQL statement can run for at most two seconds**, and **does not mean the network connect timeout to the DB is two seconds**.

### 3.1. Why Does a Pool Run Out of Connections?

Possible causes:

- More concurrent requests than the pool's serving capacity.
- Slow SQL statements or lock waits holding connections too long.
- Open transactions while the service calls HTTP APIs, sends emails, or does non-DB work.
- Failing to close **Connection/ResultSet/Statement** properly, or a framework holding resources beyond expected scope.
- Slow database or connection limit issues slowing down creating/validating new connections.
- Pool sized too small for traffic **or** too large for database capacity.

Point to remember: **pool timeout is usually a symptom of insufficient available connections**, not proof the database host cannot accept TCP connections. When 10 connections are already blocked on locks, raising the pool from 10 to 50 may simply cause **more transactions to contend for the same locks** without fixing the root cause.

### 3.2. Resource Lifecycle Directly Tied to Pool Timeouts

In plain JDBC, use **try-with-resources**:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT id FROM orders WHERE tenant_id = ?")) {

    statement.setLong(1, tenantId);
    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            // Read required results.
        }
    }
} // Closes resources; with a pool, usually returns logical connection to pool.
~~~

When using Spring-managed **@Transactional**, the connection may be bound to the current transaction and returned to the pool by the transaction manager upon completion. Do not manually **close()** a framework-owned connection, and do not open another connection via **DriverManager** expecting it to join the existing transaction.

Parameter names **idleTimeout**, **maxLifetime**, **keepaliveTime**, **validationTimeout**, and **leakDetectionThreshold** in HikariCP are not synonymous with **connectionTimeout**:

| Parameter name | General purpose |
| --- | --- |
| **connectionTimeout** | Limits time spent waiting to borrow a connection |
| **validationTimeout** | Limits time checking whether a connection is still usable |
| **idleTimeout** | Governs idle connection lifecycle when the pool can shrink |
| **maxLifetime** | Caps connection age before replacement per pool policy; normally does not actively kill in-use connections |
| **keepaliveTime** | Helps check/keep idle connections alive per pool mechanism |
| **leakDetectionThreshold** | Diagnoses connections held too long; warnings alone do not prove an actual leak |

Do not increase **maximumPoolSize** before inspecting **active, idle, pending** metrics, SQL latencies, and DB health.

## 4. Network Connect Timeout vs. Connection Borrow Timeout

The pool may have to create physical connections, especially at startup, when old connections drop, or when load rises. Those cases add extra steps:

~~~text
getConnection()
   |
   +--> wait for a slot/connection in the pool
   |
   +--> if pool needs to create a new one:
          DNS -> TCP connect -> TLS -> authentication -> session setup
~~~

With PostgreSQL JDBC, **connectTimeout** is a parameter for socket connection establishment, measured in **seconds**. Illustrative URL example:

~~~text
jdbc:postgresql://db.example.internal:5432/app?connectTimeout=3
~~~

Distinguish clearly:

- **HikariCP connectionTimeout=2000** means **2,000 ms waiting for the pool to grant a connection**.
- **PostgreSQL JDBC connectTimeout=3** means **3 seconds for socket connection setup** within driver-supported scope.
- **DataSource/DriverManager loginTimeout** is another mechanism/limit related to connection establishment, with support depending on the driver and how `DataSource` is constructed.
- **TCP keepalive**, DNS timeouts, TLS handshakes, and other network components may have separate timing rules. Never assume a single `connectTimeout` parameter governs every step and every host retry attempt.

When connection errors occur, logs should indicate whether the request was **waiting for the pool**, **opening TCP**, **authenticating**, or **already running SQL**. Misclassification leads to futile fixes: increasing query timeout accomplishes nothing if the request never borrowed a connection.

## 5. Query Timeout: Duration of a Single Statement

Once a connection is obtained, a SQL statement can still be slow due to:

1. **Waiting on locks** held by other transactions.
2. **Scanning, joining, sorting, or aggregating** too much data or using a poor execution plan.
3. Slow **disk/network access**.
4. **Returning too many rows**, prolonging transfer and consumption depending on the timeout mechanism.

In JDBC, you can set **Statement.setQueryTimeout(int seconds)** before running the statement:

~~~java
String sql = """
    SELECT id, created_at
    FROM orders
    WHERE tenant_id = ?
    ORDER BY created_at DESC
    LIMIT 50
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, tenantId);
    statement.setQueryTimeout(2); // JDBC: seconds, applies to this statement.
    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            // Map each row to result object.
        }
    }
}
~~~

Per the JDBC contract, **setQueryTimeout(0)** usually means no time limit enforced by this property. How drivers **implement, cancel, and report errors** on timeout varies. This is not a guarantee that every blocking I/O call or Java `ResultSet`-processing loop is always interrupted after exactly two seconds.

### 5.1. Database-Side Timeout: PostgreSQL statement_timeout

PostgreSQL provides **statement_timeout** to cap statement execution time on the server side:

~~~sql
-- Example in a test session.
SET statement_timeout = '2s';

SELECT pg_sleep(3);
-- PostgreSQL typically cancels the statement for exceeding statement_timeout.
~~~

For a specific transaction, scope the setting narrowly:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '2s';

-- Subsequent statements in this transaction obey that limit.
SELECT count(*) FROM orders;
COMMIT;
~~~

**SET LOCAL** takes effect only within the current transaction and reverts to the prior setting once the transaction ends. Avoid session-level **SET** before returning a connection to the pool without guaranteed reset; subsequent requests may inherit unwanted timeouts.

**statement_timeout** is measured on the PostgreSQL side over the server's statement lifecycle; exact start and end points have technical differences between the simple query and extended query protocols. Never use it as a master clock for an entire HTTP request or for Java work between SQL statements.

### 5.2. Query Timeout and Socket Timeout Are Not the Same

PostgreSQL JDBC also has a **socketTimeout** property (in seconds), governing **waiting to read data on the socket**. This is network-layer I/O protection; it is not a switch to "let SQL run for N seconds and cancel safely," and when triggered it can render the connection unusable.

A server-handled statement timeout can cancel just the SQL statement while keeping the connection alive; a socket timeout can stem from the network failing to deliver packets even while the server is still running. Post-error connection and transaction handling must reflect actual state.

## 6. Lock Timeout: A Distinct Reason SQL "Hangs"

Suppose T1 updates an order and leaves its transaction open. T2 tries to modify that same row:

~~~text
T1                              T2
BEGIN;
UPDATE orders WHERE id=100;
                                BEGIN;
                                UPDATE orders WHERE id=100;
                                --> waits for lock held by T1
   ... not COMMITted yet ...
~~~

For T2, total statement duration includes lock wait time. PostgreSQL provides **lock_timeout** to limit only the time spent waiting to acquire a lock:

~~~sql
BEGIN;
SET LOCAL lock_timeout = '500ms';
SET LOCAL statement_timeout = '3s';

UPDATE orders
SET status = 'PROCESSING'
WHERE id = 100;

COMMIT;
~~~

If the UPDATE waits on a lock longer than **500 ms**, PostgreSQL can cancel the statement due to **lock_timeout** before hitting **statement_timeout**. If it is not waiting on locks and merely executes slowly, **statement_timeout** is the meaningful limit. Setting **lock_timeout >= statement_timeout** is usually unhelpful, as `statement_timeout` may fire first.

In PostgreSQL, **lock_timeout** does not mean "wait for the entire transaction to finish holding locks," nor does it tune connection borrow timeout. A single statement may acquire multiple locks; the timeout relates to lock-wait attempts per server rules.

**Post-error reaction:** in PostgreSQL, if a statement inside a transaction fails, the transaction usually enters an **aborted** state. Subsequent statements are rejected until **ROLLBACK** (or proper recovery via an established savepoint). Never catch a timeout error and proceed to COMMIT as if nothing happened.

## 7. Transaction Timeout: Boundary Spanning Multiple Statements

An order placement operation requires three steps:

~~~text
BEGIN transaction
    UPDATE inventory             1.2 seconds
    INSERT orders                0.7 seconds
    INSERT order_audit           1.4 seconds
COMMIT
~~~

If each statement has **query timeout = 2 seconds**, all three SQL statements can succeed; yet SQL time alone already totals **3.3 seconds**, excluding Java logic, commit, or delays between statements. **A two-second limit per statement is not a two-second limit for the entire transaction.**

**Transaction timeout** aims to set a deadline on the **transaction scope**, which may span multiple SQL statements and intervals between them. However, enforcement mechanisms differ:

- A **transaction manager** may record a deadline, propagate remaining time to statements, and mark the transaction rollback-only or throw an error once the deadline passes.
- A **DBMS** may provide a parameter for total transaction duration or only for **idle in transaction**; scope and connection termination behavior vary by engine.
- Do not assume a framework transaction timeout can **immediately interrupt a CPU-bound Java loop** or reliably cancel external service calls. Those steps require their own timeouts/cancellation.

### 7.1. Spring @Transactional(timeout = ...)

With an appropriate Spring transaction manager:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderDao dao;

    public OrderService(OrderDao dao) {
        this.dao = dao;
    }

    @Transactional(timeout = 5)
    public void placeOrder(long tenantId, long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be > 0");
        }

        int changed = dao.decreaseStockIfAvailable(
                tenantId, productId, quantity);
        if (changed != 1) {
            throw new IllegalStateException("Insufficient stock");
        }

        dao.insertOrder(tenantId, productId, quantity);
    }
}
~~~

The annotation requests a **5-second** deadline for a **new transaction** managed per the transaction manager's contract. It **does not** turn every individual SQL statement into a fixed five-second query timeout across all drivers, nor does it guarantee a timer will abruptly halt arbitrary running Java code.

Points easily overlooked:

- If the method joins an already open parent transaction under **REQUIRED** propagation, the child method's timeout usually **does not override the parent transaction's deadline**. Configure timeout at the **actual transaction-opening boundary**.
- With standard Spring proxies, **self-invocation** such as **this.placeOrder(...)** can bypass the **@Transactional** interceptor.
- The DAO must participate in the same transaction manager; if it opens an independent connection, the parent transaction's limit may not cover that query.
- After timeout/rollback-only, attempting to commit may fail at the end of the method; depending on the manager and driver behavior, exceptions may appear during statement execution or at transaction completion.
- Timeout does not replace rollback rules: Spring normally rolls back on **RuntimeException**/**Error** by default; define how checked exceptions are handled and avoid swallowing errors and returning "success."

### 7.2. Idle-in-Transaction Timeout Is Not Total Transaction Duration

PostgreSQL provides **idle_in_transaction_session_timeout** to terminate sessions **remaining idle inside a transaction** longer than a threshold. Example:

~~~sql
SET idle_in_transaction_session_timeout = '10s';
~~~

This limit helps when an application opens a transaction, executes a SELECT, and then **leaves the connection sitting without running SQL**. It **does not** mean "every transaction must finish within 10 seconds": a long-running active statement is not counted as *idle in transaction* time. When the session is closed, the uncommitted transaction rolls back per DB mechanics; the connection pool must detect and replace the broken connection.

Some versions or DBMSs offer a dedicated **transaction_timeout** feature. Before using it, check your actual PostgreSQL version and parameter scope; never treat **idle_in_transaction_session_timeout**, **statement_timeout**, and transaction timeout as three names for the same thing.

## 8. Comparing Across a Real-World Scenario

Suppose an order-creation request comes from a service with a max pool of 20 connections:

| Event | Most likely timeout involved | Cause to investigate |
| --- | --- | --- |
| Request waits on **getConnection()** then fails | **Pool acquisition timeout** | Pool active/pending, leaks, long transactions, slow SQL |
| Pool tries opening new connection, DB host does not answer TCP | **Physical connect timeout** | DNS, firewall, routing, DB listener, connection limits |
| SQL UPDATE waits on a row locked by another transaction | **Lock timeout** or **statement timeout** | Which transaction holds the lock; why it commits slowly |
| SQL SELECT runs full scan or large sort | **Statement/query timeout** | Indexes, execution plan, data, and statistics |
| SQL sent, but client receives no data over network | **Socket read/network timeout** | Network, driver, server; determine if connection is still usable |
| Three SQL statements all finish, yet transaction stays open too long | **Transaction timeout** or **idle-in-transaction timeout** depending on state | Non-DB work, logic between statements, service boundaries |
| Client times out while sending COMMIT | **Network/commit uncertainty** | Determine whether server committed using request ID |

For example, the same "request took over 5 seconds" error could stem from **4s pool wait + 1s SQL** or **0s pool wait + 5s lock wait**. Adding an index may fix a full-scan SQL query, yet will not fix a transaction holding locks too long; enlarging the connection pool will not fix a deadlock or hot-row contention.

## 9. How to Budget Time for an API

Suppose an API's service target is **at most 6 seconds** under normal conditions and the reverse proxy/client has a matching deadline. An **illustrative** set of limits to adjust with real measurements:

~~~text
Total HTTP deadline:                      6.0 s
   |
   +-- Max pool wait:                     0.8 s
   +-- Open physical connection:          separate driver limit
   +-- Business transaction:              4.0 s
          |
          +-- Each lock wait:             0.5 s
          +-- Each SQL statement:         2.0 s
          +-- Logic and commit:           remaining time
   |
   +-- Buffer for serialization, logging, HTTP response
~~~

**These numbers are nested limits, not durations to add all together.** A 2-second query timeout may apply multiple times within a 4-second transaction; transaction timeout does not interrupt arbitrary Java code by default, so HTTP deadlines and external-call timeouts must still be managed independently.

When designing:

1. Define **end-to-end SLOs and deadlines** for the request, then budget each phase holding resources.
2. Set **pool acquisition timeout** short enough to fail fast when the pool is overloaded, yet not shorter than realistic borrow/return fluctuations.
3. Set **statement timeout** based on normal query latency and acceptable high-load cases; measure both p95 and p99.
4. Set **lock timeout** when the business prefers failing/retrying over waiting long for a lock.
5. Set **transaction timeout** at the service boundary, matching the full sequence of operations and isolation level.
6. Leave headroom for **commit**, response, and error handling so HTTP timeout does not trigger right before the DB concludes the transaction.
7. Define **retry/backoff/idempotency** for recoverable errors; do not turn one timeout into a retry storm.

Deadlines across layers can race: a client may give up before JDBC or the DB stops its work. Design cancellation, transaction cleanup, and correlation IDs so canceled requests do not hold connections/locks indefinitely.

## 10. Running a JDBC Transaction with Statement Timeout and Explicit Rollback

The following snippet illustrates **a transaction containing two steps**, where the UPDATE has a query timeout and any error triggers an attempted rollback. The example assumes **inventory** and **orders** tables exist, unique tenant/product keys, and positive quantity.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void createOrder(long tenantId, long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                String decrease = """
                    UPDATE inventory
                    SET available = available - ?
                    WHERE tenant_id = ?
                      AND product_id = ?
                      AND available >= ?
                    """;
                try (PreparedStatement st = connection.prepareStatement(decrease)) {
                    st.setQueryTimeout(2);
                    st.setInt(1, quantity);
                    st.setLong(2, tenantId);
                    st.setLong(3, productId);
                    st.setInt(4, quantity);
                    if (st.executeUpdate() != 1) {
                        throw new IllegalStateException("Insufficient stock");
                    }
                }

                String insert = """
                    INSERT INTO orders(tenant_id, product_id, quantity)
                    VALUES (?, ?, ?)
                    """;
                try (PreparedStatement st = connection.prepareStatement(insert)) {
                    st.setQueryTimeout(2);
                    st.setLong(1, tenantId);
                    st.setLong(2, productId);
                    st.setInt(3, quantity);
                    st.executeUpdate();
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

**Read the example's boundaries accurately:** these are **two statements each with `setQueryTimeout(2)`**, not a transaction guaranteed to finish after two or four seconds. To cap the whole transaction, use a transaction manager and/or appropriate DBMS features. With pooled connections, this code owns the connection for this call and closes it when done; if a framework owns the connection, let the framework coordinate it.

If a timeout occurs inside a PostgreSQL transaction, rollback is crucial before returning the connection to the pool. When **rollback also fails**, the connection may no longer be trustworthy; do not try reusing it for the next query. The pool must detect and discard/recover the connection according to its capabilities.

**Do not blindly retry** the entire **createOrder()** method after a connection error during **commit()**: the server may have committed while the response was lost. Order creation needs a **request_id**/idempotency key and unique constraint to verify status before retrying.

## 11. Timeout Rules When Using Spring, JPA, and ORMs

A Spring application typically has multiple configuration layers:

~~~text
HTTP client/reverse proxy deadline
          |
Service @Transactional(timeout = ...)
          |
Repository / JPA query hints / JdbcTemplate
          |
HikariCP / DataSource
          |
PostgreSQL JDBC driver
          |
PostgreSQL server statement_timeout, lock_timeout, ...
~~~

No single property above automatically covers and deterministically terminates every layer underneath. For example:

- **@Transactional(timeout = 5)** binds to the transaction managed by the transaction manager. Whether remaining time propagates down to SQL depends on **Spring JDBC/JPA**, the transaction manager, and participating APIs.
- **JPA query timeout hint** (such as **jakarta.persistence.query.timeout**, in milliseconds per JPA) is query-scoped, with support depending on provider/driver; verify the final translation to JDBC or DB.
- **JdbcTemplate.setQueryTimeout(...)** sets limits on statements created by the template per Spring/JDBC contract; when a transaction timeout exists, Spring may apply the remaining time appropriately to statements.
- **HikariCP connectionTimeout** governs only borrowing a connection, not JPA query execution duration.
- **PostgreSQL statement_timeout** runs in the DB and can block statements from other clients if set at the database/role/session level. With pools, avoid session settings leaking from one request to the next.

When reviewing Spring configurations, always check the **actual execution path**: does the call go through the `@Transactional` proxy, does the DAO use the right `DataSource`/`EntityManager` participating in the transaction, and is SQL flushed to the DB before the deadline?

### 11.1. Timeouts Do Not Automatically Become HTTP 504

A pool, JDBC, or DB timeout normally raises a **persistence-layer exception**. The service/controller must translate it into an API response matching the product contract, log traces, and enforce client retry policies. HTTP **504 Gateway Timeout** is typically a gateway/proxy decision when no timely response arrives, not the default status code for every SQL timeout.

## 12. Timeout vs. Cancellation and Rollback

These concepts are related yet distinct:

| Concept | Meaning |
| --- | --- |
| **Timeout** | A layer's permitted time threshold has been exceeded |
| **Cancellation** | A component requests aborting a SQL statement or task |
| **Rollback** | Undoing uncommitted changes belonging to a transaction |
| **Connection close / invalidate** | Closing or discarding a connection session, which may abort uncommitted transactions |
| **HTTP request canceled** | Client/gateway stopped waiting; DB may still be processing unless cancellation is propagated |

For example, when PostgreSQL raises a **statement timeout** error, the running SQL statement is canceled. If inside a transaction, the transaction usually enters an aborted state and must roll back. The HTTP client disconnecting does not automatically guarantee SQL and transactions stopped; the application must properly manage resource lifecycle cleanup.

When a **socket timeout** leaves the client ignorant of connection state, be cautious with transactions that have already sent commit. If connection dropped **before starting the transaction**, no business changes exist to roll back; if the error happened at **COMMIT time**, the outcome may be unknown from the client's perspective.

## 13. Classify Errors Before Retrying

Not every timeout should be handled by "retrying immediately":

| Error/situation | What is known | Appropriate reaction |
| --- | --- | --- |
| Pool acquisition timeout before running SQL | Request did not borrow a connection to run the new operation | Fail fast, apply backpressure, tune load/pool, retry with jitter if suitable |
| Connect timeout creating new connection | Failed to connect to DB | Check network/DB, bounded retry and circuit breaker |
| PostgreSQL **statement_timeout** | Statement canceled by server per timeout | Rollback failed transaction, optimize query or pick sensible timeout; retry only if safe |
| PostgreSQL **lock_timeout** | Failed to acquire lock in time | Find lock-holding transaction, shorten lock hold duration; retry with backoff if business permits |
| Transaction timeout/rollback-only | Unit of work missed allowed duration | Finish/rollback, inspect transaction scope and prolonging steps |
| Connection lost during COMMIT | Client unsure whether server committed | Reconcile via request ID, unique constraint, idempotency before retrying |
| Deadlock/serialization failure | DBMS aborted one transaction to preserve correctness | Retry **entire transaction** with limits and backoff |

In PostgreSQL, helpful SQLSTATE codes for diagnosis include **57014** (query canceled, possibly from statement timeout or cancellation), **55P03** (lock not available, possibly lock timeout), **40001** (serialization failure), and **40P01** (deadlock detected). Never infer root cause from a single code when multiple triggers exist; read the message, metadata, server logs, and corresponding traces.

If a transaction holds multiple business steps, retrying only the final UPDATE inside an already aborted transaction is **not** valid recovery. Start a fresh transaction, re-read relevant state, and handle external side effects via idempotent mechanisms or an appropriate outbox.

## 14. Observe the Right Pool and Database Signals

To find the root cause, record per-stage latencies:

~~~text
request_latency
  pool_acquire_latency
  sql_execute_latency
    lock_wait_latency (if measurable)
    db_execution/IO
  transaction_duration
  response_latency
~~~

Meaningful metrics:

- **Pool:** **active/idle/pending** connection counts, borrow wait time, connection acquisition timeouts, connections created/closed, long-hold warnings.
- **JDBC/ORM:** per-SQL latency, retry counts, rows read/returned, canceled statements, and exceptions.
- **Transaction:** duration from BEGIN to COMMIT/ROLLBACK, idle transactions, transactions rolled back due to timeout, deadlock and serialization failure rates.
- **Database:** lock waits, wait events, statement statistics, bloat/IO from long transactions, current connections vs. configured limits.
- **HTTP:** deadline, cancellation, and remaining budget when DB access begins.

### 14.1. PostgreSQL Diagnostic Examples

In an environment with appropriate monitoring privileges:

~~~sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       now() - xact_start AS transaction_age,
       now() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

The field **state = 'idle in transaction'** can indicate a connection holding an open transaction without running SQL. **wait_event_type = 'Lock'** helps identify certain lock-wait situations. **query_age** and **transaction_age** use different start timestamps; do not treat every row with a large `query_age` as a continuously running SQL query, since **query_start** also depends on session state.

Inspect which PIDs are waiting and which PIDs are blocking (PostgreSQL function returning an array of blocker PIDs):

~~~sql
SELECT pid,
       pg_blocking_pids(pid) AS blocking_pids,
       state,
       wait_event_type,
       wait_event
FROM pg_stat_activity
WHERE wait_event_type = 'Lock';
~~~

Never automatically **terminate backends** based solely on one statistics snapshot. Identify the owning transaction, related business request, and impact of termination first.

### 14.2. Do Not Log Sensitive Data in Timeout Logs

Logs should contain **request ID, transaction/correlation ID, timeout type, stage where it occurred, latency, and error code**. Logging full SQL with parameters can expose customer IDs, tokens, or personal data; use structured logging, mask sensitive data, and restrict access.

## 15. Quick Decision Table for Troubleshooting

| Initial symptom | First question | Next investigation step |
| --- | --- | --- |
| "Connection is not available, request timed out" from Hikari | Are any connections active for too long? | Pool metrics, unclosed connections, long transactions |
| Error right at application startup | Are DB host/port/DNS/auth working? | Driver connect/login, connection limits, network |
| SELECT usually fast, occasionally hangs | Are there locks, I/O spikes, or plan changes? | `pg_stat_activity`, wait events, appropriate `EXPLAIN` |
| UPDATE canceled after 500 ms | Is `lock_timeout` configured? | Lock-holding transactions, update ordering, transaction duration |
| Several SQL statements are fast, yet service times out | What is the transaction waiting on between statements? | Step-by-step logging, external APIs, CPU, `@Transactional` boundaries |
| API returned error, yet record was created | Did the error occur right when receiving the COMMIT response? | Request ID status, idempotency, prevent re-execution |
| Out of connections under higher load | Is pool busy due to queries/locks or sizing? | Active/pending counts, DB resources, backpressure |

## 16. Design Mistakes to Avoid

1. **Using one phrase "connection timeout" for two different things.** HikariCP borrow wait is in milliseconds, while PostgreSQL JDBC **connectTimeout** is usually in seconds and applies to socket connect.
2. **Raising query timeout to fix pool exhaustion.** If requests never ran SQL, raising query timeout only lets existing holders keep connections even longer.
3. **Assuming every timeout is a missing index.** The SQL statement may be waiting on a lock, the session may have lost network connectivity, or the transaction may have been left idle.
4. **Treating three 2-second statement timeouts as a 2-second transaction timeout.** Statements can run sequentially; transaction time also includes Java logic and commit.
5. **Using idle-in-transaction timeout to cap total transaction runtime.** It only governs idle intervals inside a transaction per server rules.
6. **Swallowing exceptions and trying to commit after statement timeout.** PostgreSQL typically requires rolling back an aborted transaction.
7. **Running session-level `SET statement_timeout` without resetting before returning connection to pool.** Subsequent requests may inherit leftover limits.
8. **Placing `@Transactional(timeout)` on an internal method and assuming it applies.** Under common Spring proxies, self-invocation bypasses the interceptor.
9. **Retrying a transaction after an unknown commit error without idempotency.** Risks creating orders, transferring funds, or emitting events twice.
10. **Scaling pool size with traffic without considering DB limits.** Too many connections increase contention and server memory usage.
11. **Holding transactions open while calling external APIs or waiting for users.** Occupies pool slots and holds locks too long; design short transaction boundaries.
12. **Setting HTTP timeouts shorter than required commit paths without reconciliation.** The client giving up does not mean the DB rolled back.

## 17. Practice Exercises

### Exercise 1. Waiting on Pool or Waiting on Database?

HikariCP has **maximumPoolSize=5**, and all five connections are in use by other requests. A sixth request waits on **getConnection()** for two seconds and fails. Which timeout occurred? Should you raise **statement_timeout** on PostgreSQL to fix it right away?

**Hint:** That is a **pool acquisition timeout**, with no evidence the request ran SQL. Check active/pending counts, long-held connections, and query/transaction latencies before tuning the pool. Increasing statement timeout does not solve borrowing a connection and can make things worse.

### Exercise 2. Three Queries All Below Threshold

A transaction runs SQL A taking 1.8 s, SQL B taking 1.5 s, and SQL C taking 1.7 s. Each statement has a 2-second query timeout. Can you guarantee the entire transaction always finishes under two seconds?

**Hint:** **No**. SQL execution alone totals 5 seconds, excluding Java logic and commit. You need a transaction timeout or service-layer deadline if bounding the entire business unit of work is required.

### Exercise 3. Lock Wait

T1 opens a transaction, UPDATEs row 10, and waits 20 seconds before COMMIT. T2 UPDATEs the same row with **lock_timeout='500ms'** and **statement_timeout='5s'**. Which timeout is T2 more likely to hit first?

**Hint:** If T2 must wait on the lock, the 500 ms **lock_timeout** normally triggers before the 5-second statement timeout. Find and shorten T1 rather than just raising T2's thresholds.

### Exercise 4. Spring Transaction Timeout

A **@Transactional(timeout=5)** service calls a DAO method taking 1 second, then calls an external HTTP API taking 10 seconds. Can you trust the transaction manager to definitely abort the HTTP call right at second five?

**Hint:** **No**. Transaction timeout is not a timer capable of interrupting arbitrary Java code or HTTP calls. Set dedicated timeouts on the HTTP client and avoid non-DB external calls inside transactions.

### Exercise 5. Statement Error in PostgreSQL

Inside transaction T1, a SELECT is canceled by PostgreSQL due to **statement_timeout**. The application catches `SQLException`, runs an INSERT next, and then COMMITs. Why is this wrong?

**Hint:** In PostgreSQL, a statement error normally puts the transaction in an aborted state. You must rollback or recover via a validly created savepoint; never continue as if the transaction were still healthy.

### Exercise 6. Timeout During Commit

The application sends COMMIT for a payment, the network drops, and the HTTP client receives an error. Should you immediately re-run the entire transaction?

**Hint:** **No**, unless a mechanism prevents duplicates. The DB may have committed. You need a unique request ID, unique constraints, status verification, and a safe retry strategy.

### Exercise 7. Distinguishing Idle Timeout

A PostgreSQL transaction stays open 30 seconds, where the first SQL statement runs 25 seconds and then the session sits idle for 5 seconds. If only **idle_in_transaction_session_timeout='10s'** is enabled, is the session guaranteed to be killed at second 10 from BEGIN?

**Hint:** **No**. This parameter measures **idle intervals inside a transaction** per server rules; active SQL execution time is not counted as idle. You need a separate mechanism to bound total transaction duration if that is the goal.

### Exercise 8. Budget Design

An API has a 4-second deadline, yet pool timeout is 10 seconds and statement timeout is 15 seconds. What can happen when the client gives up?

**Hint:** The DB or service may keep holding the connection, executing SQL, or running the transaction after the client has stopped waiting. Design per-stage timeouts shorter than the appropriate deadline, propagate cancellation where possible, and handle uncertain commit outcomes.

## 18. Key Takeaways

**Connection timeout** answers "could the application acquire/open a connection in time?". **Query timeout** answers "did one SQL statement finish in time?". **Transaction timeout** answers "did the entire multi-step unit of work conclude within allowed time?". These three boundaries relate to one another, yet **differ in scope, start time, configuration layer, and error handling**.

When designing the Java persistence layer, observe **pool wait, network connect, lock wait, statement execution, transaction duration, and HTTP deadline** as distinct signals. Use timeouts to bound resource occupation and fail cleanly; after an error, **rollback/close resources properly**, resolve transaction status when commit is uncertain, and retry only when safe. Reliability comes from clear resource boundaries, real measurements, and protected business invariants—not simply from larger timeout numbers.
