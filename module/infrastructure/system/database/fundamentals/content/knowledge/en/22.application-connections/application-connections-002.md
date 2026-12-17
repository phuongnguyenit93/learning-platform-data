# Connections, Sessions, and Server-Side Resources

> **Chapter:** Application Connections  
> **Module:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrency control, indexing, connectivity, and data warehouse operations.  
> **Reference DBMS:** PostgreSQL. Application examples use Python `psycopg 3`, Node.js `pg`, and Java JDBC.

An application does not send SQL directly into database memory. It opens a **connection** via a driver or client library, authenticates with the server, and exchanges statements and results over a **session**. On the PostgreSQL side, the server must allocate a backend process and associated resources to serve that connection. As the connection count grows, the server must manage more backends, memory, session states, transactions, locks, sockets, and I/O activity.

Understanding connections is therefore more than knowing how to write a connection string. Applications must know when to open and close connections, when to reuse them through a connection pool, which connection a transaction is bound to, how long session state persists, and how server-side resources are consumed.

This lesson focuses on the connection lifecycle, differences between connections, sessions, and transactions, pool management, pooling modes, safe coding patterns in three common environments, PostgreSQL resource limits, monitoring, and connection error handling.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between client, driver, connection, session, backend process, and transaction.
2. Describe the main steps when an application establishes a connection to PostgreSQL.
3. Explain why connections are reused instead of opened fresh for every SQL statement.
4. Describe connection pools and the borrow/return lifecycle of a connection.
5. Calculate a connection budget when an application runs multiple instances and multiple pools.
6. Distinguish between session pooling, transaction pooling, and statement pooling.
7. Write safe code for acquiring and releasing connections in Python, Node.js, and Java.
8. Understand why all statements in a transaction must use the same connection.
9. Identify session state such as `search_path`, role, prepared statements, temporary tables, and advisory locks.
10. Explain server resources such as backend processes, memory, locks, WAL, temporary files, and sockets.
11. Distinguish between connection timeout, statement timeout, lock timeout, and idle-in-transaction timeout.
12. Monitor connections via `pg_stat_activity`, `pg_stat_database`, and pool metrics.
13. Handle connection failures, reconnects, shutdowns, and ambiguous `COMMIT` outcomes.
14. Design connection configurations that are bounded, observable, and operationally safe.

## 2. Concepts to Distinguish

| Concept | Meaning |
|---|---|
| **Client** | The application or process sending requests to the database |
| **Driver/client library** | Library implementing the protocol, encoding parameters, reading results, and managing connections |
| **Connection** | The active communication channel established between client and server |
| **Session** | The working context of a connection on the database side, including identity and session state |
| **Backend process** | The PostgreSQL process serving a standard client connection |
| **Transaction** | A unit of database work starting and ending with commit/rollback |
| **Connection pool** | A set of pre-created or on-demand connections held for reuse |
| **Pooler/proxy** | An intermediary managing many client connections and multiplexing server connections |

In standard PostgreSQL, one client connection is served by a dedicated backend process. An application may handle hundreds of concurrent requests without needing hundreds of open database connections; a connection pool bounds the connection count and queues waiting requests.

### 2.1. Connection and session go together, but are not synonymous with transaction

A single connection can outlive many transactions:

1. Client opens a connection.
2. Session is established and authenticated.
3. First transaction begins and commits.
4. Connection stays open; session remains intact.
5. Second transaction begins and rolls back.
6. Client returns the connection to the pool or closes it.

Therefore, **COMMIT does not close a connection**. Similarly, returning a connection to a pool does not normally close the TCP socket; it hands usage rights back for another request after the pool handles session state.

### 2.2. An application request does not necessarily map 1:1 to a session

An HTTP request may borrow a connection for a few milliseconds and return it to the pool. The next request may borrow a different connection. One database session can serve many requests over time.

Consequently, do not rely on leftover session state to store user or tenant context across requests unless the pool guarantees the same session and manages state resets.

## 3. Connection Establishment Lifecycle

A PostgreSQL connection generally follows these high-level steps:

1. The application reads configuration for host, port, database, user, TLS, and timeouts.
2. The client resolves the hostname via DNS if a hostname is specified.
3. The client opens a TCP connection to the server or proxy.
4. Both sides negotiate TLS if required by configuration.
5. The client sends session startup parameters and connection identity.
6. PostgreSQL checks authentication rules, such as in `pg_hba.conf`, and verifies credentials/certificates.
7. The server spawns or attaches a backend to serve the session.
8. The server sends a ready status; the client starts sending SQL statements.

Not all deployments are identical. With PgBouncer, a proxy, a service mesh, or a cloud database gateway, the client connects to the intermediary first, which manages server connections separately.

### 3.1. New connections carry overhead

Establishing a connection can involve a TCP handshake, TLS handshake, authentication, backend creation, and session initialization. If an application opens and closes a connection for each SQL statement, this overhead can account for a significant share of total query latency.

Connection pools reduce new connection setups by reusing ready connections. Pools also cap the number of concurrent connections an application opens.

### 3.2. TLS protects transport

Over a network, TLS encrypts traffic and verifies server identity. With libpq/PostgreSQL clients, `sslmode=verify-full` requires verifying both the certificate and hostname. The client needs the appropriate trusted CA.

Do not assume enabling TLS alone is sufficient if the client does not properly verify the server. A production connection string should configure TLS according to the environment's security policy.

For internal CAs, provide the right certificate authority to the driver/client (for example `sslrootcert` in libpq or `ca` in Node.js TLS options). Never downgrade certificate verification just to bypass a configuration error.

### 3.3. Authentication vs. authorization

- **Authentication:** verifying connection identity, such as via password, certificate, or other methods.
- **Authorization:** determining what that identity is allowed to do on databases, schemas, tables, and functions.

A successful connection does not mean a `SELECT` or `UPDATE` will succeed. Database permissions are still enforced by roles and privileges.

## 4. Connection Strings and Client Configuration

A connection string typically specifies:

- Host or socket directory.
- Port.
- Database name.
- Username.
- Password/credential or authentication method.
- TLS mode and CA certificate.
- Connection timeout.
- Application name.
- Startup/session parameters.

Illustrative URI without real credentials:

~~~text
postgresql://app_writer:REDACTED@db.example.internal:5432/shopdb?sslmode=verify-full&application_name=orders-api
~~~

The username, hostname, and parameters above are illustrative only. Never commit passwords to Git, and never log full connection strings containing secrets in logs, exception trackers, or metric labels.

### 4.1. Setting application_name

`application_name` helps identify the connection source in `pg_stat_activity`:

~~~sql
SET application_name = 'orders-api';
~~~

You can pass `application_name` at connection startup via the driver or connection string to avoid running an extra statement. Use a stable name per service and environment, and never embed personal data or tokens in this value.

### 4.2. Separating configuration by environment

Development, staging, and production may differ in:

- Host/database and service identities.
- TLS/CA configuration.
- Pool sizes.
- Timeouts.
- Application names.
- Authentication policies and secret rotation.

Do not copy production configurations containing secrets into development environments. Store secrets in a secret manager or an organization-approved secure configuration mechanism.

## 5. Sessions and Server-Side State

A PostgreSQL session can retain many types of state after a SQL statement finishes:

| State | Typical scope | Example |
|---|---|---|
| Session identity | Session | `session_user` |
| Effective role | Session until reset/changed | `SET ROLE` |
| Session parameter | Session | `SET search_path` |
| Transaction parameter | Transaction | `SET LOCAL statement_timeout` |
| SQL prepared statement | Session | `PREPARE` |
| Temporary table | Session | `CREATE TEMP TABLE` |
| Cursor | Transaction or session depending on declaration | `DECLARE CURSOR` |
| Transaction lock | Transaction | Row/table lock |
| Session advisory lock | Session | `pg_advisory_lock` |
| Transaction advisory lock | Transaction | `pg_advisory_xact_lock` |
| LISTEN registration | Session | `LISTEN channel` |

Some states are released when the transaction ends; others persist until the session closes or is reset. When a connection returns to a pool, the next request may inherit that exact same session.

### 5.1. SET and SET LOCAL

`SET` modifies a parameter for the session and can persist after a request returns the connection to the pool:

~~~sql
SET search_path = app;
~~~

If the connection is reused, the next request could inherit that setting. For parameters needed only within a single transaction, use `SET LOCAL`:

~~~sql
BEGIN;

SET LOCAL statement_timeout = '5s';
SET LOCAL lock_timeout = '1s';

-- Statements belonging to this transaction.

COMMIT;
~~~

`SET LOCAL` values expire automatically when the transaction ends. This is usually the safer choice for settings scoped to a single unit of work.

### 5.2. Resetting state before reuse

A pool or driver may validate or reset a connection upon return. Exact mechanisms depend on the library and configuration. Never assume every pool automatically clears all custom state.

Principles:

- Do not store long-lived tenant/user context in shared sessions without explicit resets.
- Avoid `SET ROLE` without `RESET ROLE` or rollback.
- Avoid creating temporary tables with names that could collide across requests.
- Use transaction-scoped state whenever appropriate.
- Test state resets by returning a connection and borrowing that exact connection again.

### 5.3. Session-bound prepared statements

SQL `PREPARE` creates a prepared statement in the current session:

~~~sql
PREPARE find_customer(BIGINT) AS
SELECT customer_id, display_name
FROM app.customers
WHERE customer_id = $1;

EXECUTE find_customer(42);

DEALLOCATE find_customer;
~~~

If an application uses a connection pool, server-side prepared statements can be bound to individual connections and not exist on others. Drivers may manage prepared statements internally; behavior depends on the library and configuration.

With transaction pooling via PgBouncer, support for protocol-level and named prepared statements depends on pooler version and configuration. Do not assume all session state survives across transactions.

## 6. What Is a Connection Pool?

A **connection pool** is a managed group of connections that an application borrows and returns. Rather than each request opening and closing a connection, a request acquires an idle connection, performs its database work, and returns the connection to the pool.

Simple lifecycle:

~~~mermaid
flowchart TD
    A["Request needs DB access"] --> B{"Idle connection in pool?"}
    B -->|Yes| C["Borrow connection"]
    B -->|No| D["Wait in queue / timeout"]
    D --> C
    C --> E["Execute SQL and transaction"]
    E --> F["End transaction, reset state"]
    F --> G["Return connection to pool"]
    G --> H["Another request can reuse it"]
~~~

A pool typically manages:

- Minimum/maximum connection counts.
- Wait time to acquire a connection.
- Connection max lifetime and idle timeout.
- Health checks for broken connections.
- Eviction or replacement of unusable connections.
- Returning connections when requests finish.

### 6.1. Borrowing a connection is a bounded resource

If a pool has a maximum of 10 connections and all 10 are busy, the 11th request must wait or fail with a timeout. This is intentional: the pool applies backpressure rather than opening unbounded connections to the database.

A well-instrumented pool exposes active connections, idle connections, waiting requests, and average/p95 wait times.

### 6.2. Returning a connection is not closing the connection

In an application pool, `release` or `close` on the connection wrapper usually returns the connection to the pool. The pool decides whether to keep it for reuse or close it if it is expired or broken.

Follow the library's API contract. Failing to return a connection in an exception branch can exhaust the pool even when the database still has capacity for new connections.

## 7. Why Not Open a Connection for Every SQL Statement?

Inefficient pattern:

~~~python
def get_customer(customer_id):
    conn = psycopg.connect(DSN)
    try:
        return conn.execute(
            "SELECT customer_id FROM app.customers WHERE customer_id = %s",
            (customer_id,)
        ).fetchone()
    finally:
        conn.close()
~~~

If this function runs hundreds of times per second, the application constantly creates new TCP connections, authenticates, and spawns backends. This increases latency, CPU, socket churn, and server load.

The standard pattern is to create a pool at application startup, borrow connections as needed, and close the pool at application shutdown.

Not every application strictly requires an internal pool. A single-threaded worker, a short-lived script, or an environment using an external pooler may choose a different strategy. What matters is bounded connection counts and clear lifecycles.

## 8. Calculating the Connection Budget

PostgreSQL enforces a server-wide `max_connections` limit. Every client backend consumes resources, so raising `max_connections` is not free.

With multiple application instances, the maximum application connections can be estimated as:

\[
C_{\text{app}} = N_{\text{instances}} \times P_{\text{max per instance}}
\]

Then add connections for workers, migrations, monitoring, reporting, administration, and other services.

If the application connects through PgBouncer, calculate client connections to PgBouncer separately from server connections that PgBouncer opens to PostgreSQL. Both pool layers have separate queues and limits; monitor both to see where requests wait.

Example:

| Component | Instances | Max pool per instance | Total |
|---|---:|---:|---:|
| Orders API | 4 | 8 | 32 |
| Customer API | 3 | 6 | 18 |
| Background workers | 2 | 4 | 8 |
| Reporting | 1 | 4 | 4 |
| **Application total** | | | **62** |

If PostgreSQL allows 100 connections, do not budget all 100 for application pools. Leave headroom for migrations, monitoring, DBAs, background tasks, and incident handling. Reserved slots and special connection permissions also depend on server version and configuration.

### 8.1. Scaling out multiplies total pool connections

A common mistake is setting `max=20` per instance and later scaling from 2 to 10 instances. The connection budget jumps from 40 to 200 even though per-instance configuration did not change.

Pool sizes must be calculated against the **maximum number of instances that can run simultaneously**, including rolling deployments, autoscaling, and worker replicas.

### 8.2. Larger pools are not necessarily faster

If the server is already saturated on CPU, I/O, or lock contention, adding connections can increase query contention and reduce throughput. Too small a pool causes requests to wait; too large a pool overloads the database.

Tune with metrics: pool wait time, query latency, CPU, I/O, active backends, lock waits, and throughput.

### 8.3. Limiting by role or database

PostgreSQL supports connection limits per role or database within configuration scope:

~~~sql
ALTER ROLE app_writer_login CONNECTION LIMIT 30;
~~~

This serves as an additional safeguard. It does not replace the overall connection budget and does not automatically distribute connections evenly across instances.

## 9. Pooling Modes

When using a pooler like PgBouncer, understand **when a server connection is assigned to a client**.

| Mode | How long is the server connection held? | Key behavior |
|---|---|---|
| Session pooling | Until client disconnects | One client holds one server session for the entire connection |
| Transaction pooling | Until transaction ends | Server connection returns to the pool after COMMIT/ROLLBACK |
| Statement pooling | Until statement ends | Each statement runs independently; unsuitable for multi-statement transactions |

### 9.1. Session pooling

Session pooling assigns a server connection to a client for the entire duration the client connection remains open. It is more compatible with session state, temporary tables, prepared statements, and `LISTEN`.

The downside is that many idle clients can still hold server connections. Backend savings are lower than with transaction pooling.

### 9.2. Transaction pooling

Transaction pooling assigns a server connection to a client only for the duration of a transaction. After `COMMIT`/`ROLLBACK`, the connection returns to the pool and the same client's next transaction may run on a different backend.

Benefits:

- Many client connections can share fewer server connections.
- Fits applications with short transactions and clear boundaries.
- Reduces PostgreSQL backend count when many clients are idle.

Limitations:

- Session state is not guaranteed to persist on the same backend across transactions.
- Temporary tables, session-level advisory locks, `LISTEN`, and certain session-bound features may not work as expected.
- Session-scoped `SET` can cause unpredictable behavior; use `SET LOCAL` inside transactions where appropriate.
- Prepared statement support depends on the PgBouncer version and configuration.
- Every transaction must be self-contained; you cannot begin a transaction on one server connection and continue it on another.

Because the backend can change between two transactions, `pg_backend_pid()` for the same client across transactions may return different values. Never use the backend PID as a long-lived identifier for a client or request.

### 9.3. Statement pooling

Statement pooling returns the server connection after every single statement. Therefore, it does not allow multi-statement transactions to stay on the same server connection as applications normally expect. This mode is very restrictive and unsuitable for most business applications.

### 9.4. Choosing a mode based on application behavior

If an application needs session state, temporary tables, or long-lived `LISTEN`, verify compatibility before enabling transaction pooling. If an application uses short transactions, does not depend on session state, and has been tested, transaction pooling can significantly improve server connection efficiency.

Do not pick a mode purely by how many connections it saves; verify driver and application semantics.

## 10. Python psycopg 3: Using a Connection Pool

The Python, Node.js, and JDBC examples below share two illustrative tables. Run the DDL using a migration/owner role in your lab database first; the examples assume login role `orders_api` already exists and has `CONNECT` on database `shopdb`.

~~~sql
CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE app.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE app.audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

GRANT USAGE ON SCHEMA app TO orders_api;
GRANT SELECT, UPDATE ON app.customers TO orders_api;
GRANT INSERT ON app.audit_events TO orders_api;
~~~

In real environments, owner and runtime roles should be separated; grant only the privileges required by the service's statements. You can use the `psycopg_pool` package with `psycopg 3`. Create the pool once at application startup:

~~~python
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    conninfo=(
        "host=db.example.internal "
        "port=5432 dbname=shopdb user=orders_api "
        "sslmode=verify-full application_name=orders-api"
    ),
    min_size=2,
    max_size=10,
    timeout=5,
    open=True,
)

pool.wait()
~~~

The password is intentionally omitted from `conninfo`; supply credentials through a secret manager, service file, or secure environment mechanism. The pool's `timeout` limits how long to wait for a connection from the pool; it does not replace PostgreSQL's `statement_timeout`.

Example borrowing a connection:

~~~python
def get_customer(customer_id):
    with pool.connection() as conn:
        row = conn.execute(
            """
            SELECT customer_id, display_name
            FROM app.customers
            WHERE customer_id = %s
            """,
            (customer_id,),
        ).fetchone()
        return row
~~~

When exiting `with pool.connection()`, the connection is returned to the pool. The context manager handles commit/rollback according to transaction state; exceptions inside the block should propagate out so the transaction rolls back properly.

### 10.1. Multi-statement transaction

~~~python
def rename_customer(customer_id, new_name):
    with pool.connection() as conn:
        with conn.transaction():
            conn.execute(
                """
                UPDATE app.customers
                SET display_name = %s
                WHERE customer_id = %s
                """,
                (new_name, customer_id),
            )

            conn.execute(
                """
                INSERT INTO app.audit_events(event_type)
                VALUES (%s)
                """,
                ("customer.renamed",),
            )
~~~

Both statements execute on the same connection and in the same transaction. If the second statement fails, the transaction rolls back and the name update is not committed.

### 10.2. Closing the pool on application shutdown

~~~python
pool.close()
~~~

Production applications must close the pool during controlled shutdown, after stopping incoming work and draining in-flight requests. Depending on the library version, you can configure wait timeouts or appropriate close behavior.

## 11. Node.js pg: Borrowing Clients and Returning to the Pool

Create the pool once:

~~~javascript
const { Pool } = require("pg");

const pool = new Pool({
  host: process.env.DB_HOST,
  port: Number(process.env.DB_PORT || 5432),
  database: process.env.DB_NAME,
  user: process.env.DB_USER,
  password: process.env.DB_PASSWORD,
  ssl: {
    rejectUnauthorized: true
  },
  application_name: "orders-api",
  max: 10,
  connectionTimeoutMillis: 5000,
  idleTimeoutMillis: 30000
});

pool.on("error", (err) => {
  // Log in a controlled manner; never log secrets or connection strings.
  console.error("Unexpected idle PostgreSQL client error", err.message);
});
~~~

`rejectUnauthorized: true` requires Node.js to verify the server certificate. If the database uses a private CA, configure the trusted CA via the `ca` property; never disable verification to bypass certificate errors.

For a single query, `pool.query` can be used:

~~~javascript
async function getCustomer(customerId) {
  const result = await pool.query(
    "SELECT customer_id, display_name " +
    "FROM app.customers WHERE customer_id = $1",
    [customerId]
  );
  return result.rows[0] ?? null;
}
~~~

For a multi-statement transaction, you must check out a single client:

~~~javascript
async function renameCustomer(customerId, newName) {
  const client = await pool.connect();
  let destroyClient = false;

  try {
    await client.query("BEGIN");

    await client.query(
      "UPDATE app.customers " +
      "SET display_name = $1 WHERE customer_id = $2",
      [newName, customerId]
    );

    await client.query(
      "INSERT INTO app.audit_events(event_type) VALUES ($1)",
      ["customer.renamed"]
    );

    await client.query("COMMIT");
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch (rollbackError) {
      destroyClient = true;
    }
    throw error;
  } finally {
    client.release(destroyClient);
  }
}
~~~

`client.release()` returns the client to the pool. If rollback fails or the connection is broken, pass the error/destroy flag so `pg` discards the client instead of reusing it. In real code, log rollback failures separately without exposing credentials.

### 11.1. Common mistake with pool.query

~~~javascript
// Do not use this pattern for a multi-statement transaction.
await pool.query("BEGIN");
await pool.query("UPDATE app.customers SET display_name = $1 WHERE customer_id = $2", ["Lan", 42]);
await pool.query("COMMIT");
~~~

Each `pool.query` call can be served by a different client. A transaction must use the exact same `client` obtained from `pool.connect()` for all of its statements.

### 11.2. Closing the pool on shutdown

~~~javascript
await pool.end();
~~~

Before calling `pool.end()`, the application should stop accepting new requests, wait for or cancel in-flight work according to shutdown policy, and then close the pool.

## 12. Java JDBC and HikariCP

In Java applications, a `DataSource` typically represents the pool. HikariCP configuration example:

~~~java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(System.getenv("DB_JDBC_URL"));
config.setUsername(System.getenv("DB_USER"));
config.setPassword(System.getenv("DB_PASSWORD"));
config.setMaximumPoolSize(10);
config.setConnectionTimeout(5000);
config.setPoolName("orders-api-pool");

HikariDataSource dataSource = new HikariDataSource(config);
~~~

`DB_JDBC_URL` should include TLS parameters appropriate for the PostgreSQL JDBC driver and environment, including server certificate/hostname verification per deployment policy. Fetch secrets from secure configuration rather than embedding them in source code.

Borrowing a connection with try-with-resources:

~~~java
try (Connection conn = dataSource.getConnection()) {
    try (PreparedStatement stmt = conn.prepareStatement(
            "SELECT customer_id, display_name " +
            "FROM app.customers WHERE customer_id = ?")) {

        stmt.setLong(1, customerId);

        try (ResultSet rs = stmt.executeQuery()) {
            if (rs.next()) {
                String name = rs.getString("display_name");
            }
        }
    }
}
~~~

Closing a `Connection` borrowed from HikariCP returns it to the pool. The pool handles reuse of the underlying physical connection.

### 12.1. Multi-statement transaction

~~~java
try (Connection conn = dataSource.getConnection()) {
    conn.setAutoCommit(false);

    try {
        try (PreparedStatement update = conn.prepareStatement(
                "UPDATE app.customers " +
                "SET display_name = ? WHERE customer_id = ?")) {
            update.setString(1, newName);
            update.setLong(2, customerId);
            update.executeUpdate();
        }

        try (PreparedStatement audit = conn.prepareStatement(
                "INSERT INTO app.audit_events(event_type) VALUES (?)")) {
            audit.setString(1, "customer.renamed");
            audit.executeUpdate();
        }

        conn.commit();
    } catch (SQLException error) {
        try {
            conn.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
~~~

All statements share the same `Connection`. Never borrow a new connection per statement. When the connection returns to the pool, the pool/driver manages restoring appropriate state.

### 12.2. Closing the DataSource

When the application shuts down, close `HikariDataSource` according to the framework lifecycle:

~~~java
dataSource.close();
~~~

Do not close the pool after each request; only close it when the application stops or when the pool is intentionally replaced.

## 13. Transactions Are Bound to Connections

A transaction is state on a specific session/connection. If `BEGIN` runs on connection A, all SQL statements belonging to that transaction must run on connection A until `COMMIT`/`ROLLBACK`.

This is especially important with:

- Application connection pools.
- PgBouncer transaction pooling.
- JDBC/HikariCP.
- Multiple concurrent requests.
- Asynchronous code with multiple branches.

### 13.1. Do not split a transaction across two connections

Suppose:

1. Connection A runs `BEGIN`.
2. Connection B runs `UPDATE`.
3. Connection A runs `COMMIT`.

The `UPDATE` on B does not belong to transaction A. If B uses autocommit, that change may already be committed independently.

Keep the borrowed connection across the entire transaction, even if the code calls helper functions. Pass the connection/client into functions or use your framework's transaction context.

### 13.2. Do not hold connections while waiting on non-database work

Do not hold a transaction/connection while:

- Waiting for user input.
- Calling slow HTTP APIs.
- Sending emails.
- Downloading or uploading files.
- Waiting on message queues.
- Performing long computations that do not need the database.

Holding connections too long reduces pool capacity. Holding transactions too long also holds snapshots and locks, hindering vacuum and blocking other transactions. When coordinating external side effects, design an outbox or suitable workflow.

### 13.3. Connection lost mid-transaction

If a TCP connection drops, the backend may detect it immediately or after timeouts/keepalives. When the session terminates, uncommitted transactions are rolled back. The application must handle the error and acquire a new connection.

If the connection drops right while sending `COMMIT`, the client may not know whether the server committed. Do not blindly retry non-idempotent operations; look up the status by request ID or an idempotency mechanism.

## 14. Server-Side Resources Consumed by Connections

An open connection can hold or consume:

- A backend process and baseline memory.
- Sockets and TCP state.
- Session context, role, and configuration parameters.
- Prepared statements, cursors, and temporary objects.
- Transaction snapshots and locks if a transaction is open.
- Memory for query execution, sorts, hashes, and intermediate operations.
- I/O, WAL, and temporary files during read/write activity.

An idle session typically uses less CPU than a session running a query, but it still occupies a backend and some resources. An `idle in transaction` session can also retain snapshots and locks, causing far greater impact.

### 14.1. Shared memory and process memory

PostgreSQL uses shared memory areas like `shared_buffers` to cache database pages. Each backend also allocates private memory for session/query processing. The OS also maintains its own page cache.

Do not simply multiply a fixed "RAM per connection" number and treat it as exact across every workload. Memory usage varies with query complexity, concurrent operations, extensions, version, and configuration.

### 14.2. work_mem is not a per-connection memory cap

`work_mem` is an advisory memory budget per operation—such as a sort or hash—before spilling to disk. A single query can have multiple operations requiring `work_mem`; parallel workers and concurrent sessions multiply total demand.

For example, setting `work_mem` too high globally can cause total memory usage to exceed expectations when many queries run concurrently.

### 14.3. Temporary files

When a sort or hash exceeds its memory budget, or an operation needs temporary storage, PostgreSQL may create temporary files. Temporary I/O can slow queries and increase storage load.

You can inspect temp statistics per database:

~~~sql
SELECT
    datname,
    temp_files,
    pg_size_pretty(temp_bytes) AS temp_written
FROM pg_stat_database
WHERE datname = current_database();
~~~

These counters are cumulative since the last stats reset; compare across time intervals and workloads.

### 14.4. WAL and I/O

`INSERT`, `UPDATE`, and `DELETE` generate WAL writes according to PostgreSQL mechanics. Many idle connections do not generate WAL on their own, but many concurrent write transactions can increase WAL generation, I/O, and checkpoint pressure.

Monitor write throughput, latency, WAL volume, and replication lag if replicas exist.

## 15. Idle Transactions and Resource Locking

A session in the `idle in transaction` state has started a transaction but is not currently executing a SQL statement. It can still hold locks and snapshots.

Consequences can include:

- Other transactions blocking on locks.
- Vacuum struggling to reclaim old row versions still visible to the snapshot.
- Pool connections occupied by requests doing no database work.
- Increased risk of deadlocks or timeouts.
- Prolonged rollbacks when failures occur.

### 15.1. Inspecting long-running transactions

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event,
    LEFT(query, 160) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Pay special attention to sessions with `state = 'idle in transaction'` and high transaction age.

### 15.2. Timeout for idle transactions

You can configure `idle_in_transaction_session_timeout` per policy:

~~~sql
ALTER ROLE app_writer_login
SET idle_in_transaction_session_timeout = '60s';
~~~

The 60-second value is an example only. When triggered, PostgreSQL terminates the idle-in-transaction session; the application must handle the closed connection and rolled-back transaction. Choose thresholds based on workload and framework behavior.

## 16. Different Types of Timeouts

Do not collapse all timeouts into a single parameter:

| Timeout | What does it protect? | Example |
|---|---|---|
| Connection timeout | Time waiting to establish/borrow a connection | Driver or pool |
| Statement timeout | Execution time of one SQL statement | `statement_timeout` |
| Lock timeout | Time waiting to acquire a lock | `lock_timeout` |
| Idle-in-transaction timeout | Time a session stays in an open transaction without running commands | `idle_in_transaction_session_timeout` |
| TCP keepalive | Detecting dead/unresponsive network connections | Client/OS/server |
| Pool idle timeout | Reclaiming idle connections per pool policy | Application pool |

Example limiting statement and lock waits inside a transaction:

~~~sql
BEGIN;

SET LOCAL statement_timeout = '8s';
SET LOCAL lock_timeout = '1s';

SELECT customer_id, display_name
FROM app.customers
WHERE customer_id = 42;

COMMIT;
~~~

If a SQL statement times out inside a PostgreSQL transaction, the application must roll back or handle the error via a savepoint before reusing the connection.

### 16.1. Connection timeout is not query timeout

A connection may be established quickly while a query runs far too long. Connection timeout does not solve that. Conversely, statement timeout does not bound how long an application waits to borrow a connection from a pool.

Configure each timeout for its intended purpose and align them with the application's request deadline.

## 17. Monitoring Connections and Sessions in PostgreSQL

`pg_stat_activity` is a primary observability view for backend state.

~~~sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    backend_start,
    xact_start,
    query_start,
    wait_event_type,
    wait_event,
    LEFT(query, 160) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY backend_start;
~~~

Useful columns:

- `pid`: backend ID.
- `usename`: connected role.
- `application_name`: source application.
- `client_addr`: client address if applicable.
- `state`: `active`, `idle`, `idle in transaction`, or other states.
- `backend_start`: timestamp when the backend started.
- `xact_start`: timestamp when the current transaction started.
- `query_start`: timestamp when the current query started.
- `wait_event_type`/`wait_event`: wait event details.
- `query_text`: running or most recent statement, depending on state.

Viewing query text for other sessions may require specific monitoring privileges; grant an appropriate monitoring role rather than superuser just to view dashboards.

### 17.1. Counting connections by state

~~~sql
SELECT
    state,
    count(*) AS connections
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY connections DESC;
~~~

Count total backends for the current database:

~~~sql
SELECT count(*) AS current_connections
FROM pg_stat_activity
WHERE datname = current_database();
~~~

Compare `active`, `idle`, and `idle in transaction` counts to see how many connections pools are holding and whether transactions are stuck.

### 17.2. Tracking database-level activity

~~~sql
SELECT
    datname,
    numbackends,
    xact_commit,
    xact_rollback,
    blks_read,
    blks_hit,
    temp_files,
    temp_bytes
FROM pg_stat_database
WHERE datname = current_database();
~~~

Counters in this view are cumulative statistics. Sample them over time to compute rates; do not infer single-query latency from a single cumulative counter.

### 17.3. Observing the pool on the application side

The database only sees server connections. The application pool also needs its own metrics:

- Total connections.
- Idle connections.
- Active/leased connections.
- Pending requests/waiters.
- Connection acquisition latency.
- Connection creation/error counts.
- Timeouts and connection validation failures.

Looking only at `pg_stat_activity` can hide hundreds of requests queuing in an application-side pool.

### 17.4. PgBouncer has its own metrics

When using PgBouncer, its admin console provides commands such as `SHOW POOLS`, `SHOW CLIENTS`, `SHOW SERVERS`, and `SHOW STATS`. These metrics distinguish client connections from server connections and expose requests queued at the pooler.

Exact command names and column details depend on the PgBouncer version; connect to the admin console using authorized operational credentials.

## 18. Handling Connection Failures and Reconnects

Common errors:

| Error | Possible cause | What to check |
|---|---|---|
| Connection refused | Server not running, wrong port, firewall, or proxy rejection | Host/port, service, network |
| Connection timeout | Slow network, route/firewall, or pool exhaustion | DNS, route, pool wait, server load |
| Authentication failed | Wrong credentials, locked role, or `pg_hba.conf` mismatch | Role, secret, auth config |
| Too many connections | Total pools/clients exceed budget | `max_connections`, pool sizing, leaked connections |
| Server closed connection | Restart, failover, network reset, or terminated backend | Server logs, failover events, driver state |
| Query canceled | Statement/lock timeout or client cancel | SQLSTATE, timeout config, plan |
| Connection stale | Long-idle connection closed by network/proxy | Pool validation, lifetime, keepalive |

### 18.1. Reconnecting creates a new session

When a connection breaks, the old session is gone. Reconnecting creates a new connection/session and preserves none of the old session state, such as:

- `SET ROLE`.
- Custom `search_path`.
- Temporary tables.
- Prepared statements.
- Session advisory locks.
- `LISTEN` registrations.

The application must safely re-initialize any needed state, or better yet, design requests so they do not depend on pre-existing session state.

### 18.2. Do not retry every error the same way

- Authentication or configuration errors: fix the root cause rather than retrying continuously.
- Pool exhausted: investigate leaks, pool sizing, and connection hold times.
- Serialization failure / deadlock: retry the transaction per designed rules.
- Connection reset mid-query: verify transaction boundaries and retry safety.
- Lost response on `COMMIT`: outcome may be unknown; look up via idempotency key.

Retries must be bounded, use backoff/jitter, and emit metrics to avoid creating retry storms while the server is overloaded.

### 18.3. Health checks

A lightweight statement like:

~~~sql
SELECT 1;
~~~

can verify that a connection responds, though overly frequent health checks also create load. Pools and drivers often provide built-in borrow-time validation or replacement of aged connections; configure them per your version's documentation.

Do not conclude the entire database system is healthy from one passing health check: a database might answer `SELECT 1` while being out of capacity, suffering high lock contention, or running business queries slowly.

## 19. Graceful Shutdown and Application Lifecycle

When an application stops or deploys a new version, shut down the pool in sequence:

1. Stop accepting new requests or deregister the instance from the load balancer.
2. Wait for in-flight requests to finish within a grace period.
3. Cancel or roll back any remaining hung work per policy.
4. Return borrowed connections.
5. Close the pool.
6. Log canceled requests and errors if any occurred.

If the process is killed abruptly, the server will eventually detect the dropped connection and clean up the backend, though transactions may roll back or requests may fail without returning a response.

### 19.1. Do not close the pool after each request

The pool belongs to the application or worker lifecycle, not a single request's lifecycle. Creating a new pool per request defeats connection reuse and causes connection storms.

### 19.2. Pools need lifetime limits

Long-lived connections can be dropped by networks, proxies, or failovers. Pools can use max lifetime/idle timeout and validate connections before handing them out. Avoid configuring short lifetimes that cause all connections to close simultaneously, which triggers reconnect spikes.

## 20. Lab: Observing Sessions and Connection States

Run this in a lab database using two independent connections.

### Step 1 — Identify PID and application name

Session A:

~~~sql
SET application_name = 'lab-session-a';
SELECT pg_backend_pid(), current_user, current_database();
~~~

Session B:

~~~sql
SET application_name = 'lab-session-b';
SELECT pg_backend_pid(), current_user, current_database();
~~~

The two PIDs must differ.

### Step 2 — Observe from a monitoring/admin session

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    backend_start,
    xact_start
FROM pg_stat_activity
WHERE application_name IN ('lab-session-a', 'lab-session-b')
ORDER BY application_name;
~~~

The output shows two distinct backends and application names.

### Step 3 — Observe transaction states

Session A:

~~~sql
BEGIN;
SELECT pg_sleep(5);
COMMIT;
~~~

While A runs `pg_sleep`, query `pg_stat_activity` from the monitoring session and observe `state = 'active'`. If A opens a transaction and executes no further statements, the state transitions to `idle in transaction`.

To clearly observe `idle in transaction`, run separately in Session A and pause after the `SELECT`:

~~~sql
BEGIN;
SELECT 1;
-- Pause without COMMIT or ROLLBACK yet.
~~~

During the pause, inspect `pg_stat_activity` from the monitoring session. Afterward, return to Session A:

~~~sql
ROLLBACK;
~~~

Do not run long sleeps in production; this is for lab demonstration only.

### Step 4 — Observe session state

Session A:

~~~sql
SET application_name = 'lab-session-a-custom';
SHOW application_name;
~~~

Then return the connection to a pool and borrow the same connection again if possible. Without a reset, the session value may persist. This demonstrates why pools must reset state or applications must avoid relying on arbitrary session state.

### Step 5 — Compare with SET LOCAL

~~~sql
BEGIN;
SET LOCAL application_name = 'temporary-lab-operation';
SHOW application_name;
COMMIT;

SHOW application_name;
~~~

After `COMMIT`, the transaction-local setting reverts to the prior session value.

### Step 6 — Observe temporary tables

Session A:

~~~sql
CREATE TEMP TABLE temp_session_demo (
    id INTEGER PRIMARY KEY
);

INSERT INTO temp_session_demo VALUES (1);

SELECT * FROM temp_session_demo;
~~~

Session B tries:

~~~sql
SELECT * FROM temp_session_demo;
~~~

Session B cannot see A's temporary table because temporary tables belong to the session that created them. When A closes its session, the temporary table is dropped with the session lifecycle.

### Step 7 — Finish and clean up the lab

~~~sql
DROP TABLE IF EXISTS temp_session_demo;
~~~

If it is a temporary table, simply closing Session A lets PostgreSQL clean it up. There is no need to run `DROP` from Session B.

## 21. Common Mistakes in Connection Management

| Mistake | Consequence | Fix |
|---|---|---|
| Opening a new connection per SQL query | Repeated handshake/auth overhead and backend churn | Use a pool or appropriately scoped connections |
| Forgetting to return connections to the pool | Pool exhaustion even after queries finish | `finally`/`try-with-resources`/context managers |
| Using `pool.query` for separate `BEGIN`/`UPDATE`/`COMMIT` | Statements may run on different connections | Borrow one client for the entire transaction |
| Sizing per-instance max pool without autoscaling | Total connections exceed `max_connections` | Budget across the entire system |
| Oversized pool to "speed things up" | More backends competing for CPU/memory/locks | Benchmark and bound concurrency |
| Leaking session state across requests | Wrong role/`search_path`/tenant context | `SET LOCAL`, state resets, test pool reuse |
| Holding transactions during external API calls | Long-held connections/locks and higher contention | Short commits, outbox/workflows |
| Transaction pooling with temp tables/session locks | State disappears or lands on wrong backend | Session pooling or redesign |
| Confusing connection timeout with statement timeout | Misdirected timeout tuning | Configure separate timeouts per purpose |
| Infinite retries when DB is overloaded | Retry storms worsen server load | Backoff, jitter, bounded retries |
| Assuming reconnect preserves the old session | Old session state and transactions are lost | Re-initialize new sessions deliberately |
| Ignoring lost `COMMIT` responses | Retries can duplicate operations | Idempotency keys and status lookups |
| Overly aggressive health checks | Unnecessary load | Appropriate frequency and pool validation |
| Abrupt shutdowns | Interrupted requests/transactions | Drain requests and close pools cleanly |

## 22. Self-Practice Exercises with Answers

### Exercise 1 — Connection and transaction

After `COMMIT`, does a connection automatically close?

**Answer:** No. `COMMIT` ends the transaction; the connection/session can continue to be used for subsequent transactions.

### Exercise 2 — Session

A connection executes `SET search_path = app` and returns to the pool. What `search_path` might the next request borrowing that same connection see?

**Answer:** It may still see `app` if the pool does not reset session state. Never assume a returned connection clears all changes automatically.

### Exercise 3 — SET LOCAL

To set `statement_timeout` only for one transaction, should you use `SET` or `SET LOCAL`?

**Answer:** Use `SET LOCAL` inside the transaction. The value reverts when the transaction finishes.

### Exercise 4 — Pool

A pool has `max=8` and all 8 connections are currently borrowed. What happens to the 9th request?

**Answer:** The request waits for a connection to be returned or receives a timeout error when the wait limit expires, depending on pool configuration.

### Exercise 5 — Total budget

There are 5 API instances, each with `pool max=12`. Excluding workers, what is the maximum connection count from the API?

**Answer:** 5 × 12 = 60 connections. Add workers, reporting, migrations, monitoring, and admin access when comparing against the database budget.

### Exercise 6 — Large pools

Does raising `pool max` from 20 to 100 always increase throughput?

**Answer:** No. If the database is already saturated on CPU, I/O, or locks, adding connections can worsen contention. Measure latency and throughput.

### Exercise 7 — Transaction across two connections

`BEGIN` runs on client A, `UPDATE` runs on client B, and `COMMIT` runs on A. Is the `UPDATE` part of transaction A?

**Answer:** No. Transactions are bound to a session/connection. All statements must use the same connection.

### Exercise 8 — Node pg

For a multi-statement transaction, should you call `pool.query` repeatedly or borrow `client = await pool.connect()`?

**Answer:** Borrow one client and use it for `BEGIN`, all statements, and `COMMIT`/`ROLLBACK`; finally release the client.

### Exercise 9 — Python pool

When exiting `with pool.connection()`, is the connection physically closed or returned to the pool?

**Answer:** Per the `psycopg_pool` API, the connection is returned to the pool for reuse; the context manager also manages transactions according to library rules.

### Exercise 10 — JDBC

With HikariCP, what does calling `Connection.close()` on a connection borrowed from a `DataSource` typically mean?

**Answer:** It returns the connection to the pool rather than necessarily closing the physical socket. The pool manages the actual lifecycle.

### Exercise 11 — Session pooling and transaction pooling

An application uses temporary tables across multiple transactions. Is transaction pooling safe under a fixed-session assumption?

**Answer:** No. Backends can change between transactions, and temporary tables belong to the server session. Use session pooling or a different, tested design.

### Exercise 12 — Statement pooling

A workflow needs `BEGIN`, three `UPDATE` statements, and `COMMIT`. Is statement pooling suitable?

**Answer:** No. This mode assigns a server connection per statement and does not support multi-statement transactions the way applications require.

### Exercise 13 — work_mem

If `work_mem` is set to 64 MB, is a backend capped at 64 MB total for an entire query?

**Answer:** No. `work_mem` applies per eligible sort/hash operation; one query can have multiple operations and parallel workers, and multiple concurrent sessions increase total memory usage.

### Exercise 14 — Idle in transaction

Why can a long `idle in transaction` session cause harm even when using zero CPU?

**Answer:** It can hold locks, snapshots, and pool connections, blocking other transactions and preventing vacuum from reclaiming dead row versions.

### Exercise 15 — Timeouts

A connection opens successfully, but a `SELECT` runs for 30 seconds. Will a connection timeout cancel that `SELECT`?

**Answer:** No. Connection timeout applies to establishing the connection; you need `statement_timeout` or an application-level query deadline.

### Exercise 16 — Reconnect

After a connection drops, do old prepared statements and temporary tables still exist on the new session?

**Answer:** No. Reconnecting creates a new session; states tied to the old session are not preserved.

### Exercise 17 — Lost COMMIT response

A client sends `COMMIT` and loses connectivity before receiving a response. Can it be sure the transaction rolled back?

**Answer:** No. The server may have committed. Look up the outcome via a request ID or idempotency key before retrying non-idempotent operations.

### Exercise 18 — Shutdown

Should an application close its pool immediately upon receiving a shutdown signal, or after draining requests?

**Answer:** Stop accepting new requests, wait for or cancel in-flight work within a grace period, return connections, and then close the pool cleanly.

## 23. Application Connection Design Checklist

1. Are the driver and client version supported?
2. Are host, port, database, and authentication configured accurately?
3. Does TLS verify certificates/hostnames as required?
4. Are secrets kept out of source code and logs?
5. Does `application_name` help identify connection sources?
6. Is the pool created once per application lifecycle?
7. Do all code paths return connections to the pool?
8. Do multi-statement transactions use the same connection/client?
9. Does the sum of max pools across all instances fit within the server budget?
10. Are workers, migrations, reporting, monitoring, and DBA connections included in the budget?
11. Are pool acquisition timeout and connection timeout configured appropriately?
12. Have statement timeout, lock timeout, and idle-in-transaction timeout been considered?
13. Can session state leak across requests?
14. Is `SET LOCAL` used for transaction-scoped configuration?
15. Is the pooling mode compatible with prepared statements, temporary tables, `LISTEN`, and advisory locks?
16. Are `active`/`idle`/`idle in transaction` states and pool waiters monitored?
17. Are backends, memory, temp files, WAL, locks, and query latencies tracked?
18. Do reconnects re-initialize required state?
19. Are retries bounded with backoff and proper idempotency?
20. Does shutdown drain requests, return connections, and close pools in order?

## 24. Key Takeaways

**A connection is a communication channel; a session is the server-side working context; a transaction is a unit of work bound to a specific session.** A connection can outlive multiple transactions, and a connection returned to a pool can be reused by other requests.

In PostgreSQL, remember:

- A normal client connection is served by a dedicated backend process; too many connections consume server resources.
- Connection pools reuse connections and bound concurrency; pool size must be calculated across all instances.
- Multi-statement transactions must use the same connection/client.
- Session state can persist after a request; transaction pooling does not guarantee the same backend across transactions.
- `work_mem` applies per operation; total memory can exceed the configured value across multiple operations, parallel workers, and sessions.
- `idle in transaction` sessions can hold locks and snapshots; keep transactions short.
- Connection, statement, lock, and idle-in-transaction timeouts solve different problems.
- Monitor both PostgreSQL backends and application pool queues/metrics.
- When a connection drops, the old session is gone; if a `COMMIT` response is lost, verify the outcome before retrying.
- Shutdown requires draining requests and closing pools cleanly.

A well-connected database application **bounds connection counts, manages session state, keeps transactions short, returns connections promptly, and maintains visibility into server resources**. This is the foundation for building data services that are stable, scalable, and operationally reliable.
