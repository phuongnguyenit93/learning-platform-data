# Query Execution, Result Consumption, and Resource Cleanup Lifecycle

A sales application needs to retrieve a customer's order details. To do this, the application must open or borrow a connection to the DBMS, send the SQL statement with parameters, receive the result rows, process the data, and release resources. If it leaves a cursor unclosed, fails to finish a transaction, or holds onto a connection for too long, the system can exhaust the connection pool, hold unnecessary locks, and force other requests to wait.

**Connecting an application to a database is a multi-step lifecycle:** acquiring a connection, executing a query, consuming results, completing the transaction, and closing or returning the connection to the pool. Each step has rules governing resources, error handling, and data integrity.

This lesson belongs to the **Application Connections** chapter of the **DATABASE_FUNDAMENTALS** module, connecting SQL, transactions, concurrency, data security, and DBMS operations. Practical examples use Python DB-API with `psycopg 3` and PostgreSQL; Java, .NET, Node.js, or Go drivers have different APIs but share the same lifecycle principles.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Describe the components involved from the application, driver, and connection pool to the DBMS.
2. Explain the lifecycle of sending SQL, binding parameters, executing, and receiving results.
3. Distinguish between connection, session, transaction, cursor, and result set.
4. Use parameterized queries to pass data safely.
5. Choose the appropriate result consumption method: single row, all rows, batched fetching, or streaming.
6. Manage commit/rollback and close cursors/connections even when errors occur.
7. Understand connection pooling, timeouts, cancellation, and common failure modes.
8. Design synchronous or asynchronous flows to avoid holding resources unnecessarily long.

## 2. Components in an Application Connection

An application normally does not implement the PostgreSQL wire protocol itself. It uses a **database driver** to manage network protocols, convert data types, send statements, and read responses.

| Component | Role |
|---|---|
| Application | Defines business logic, SQL statements, and result handling |
| Driver / client library | Manages DB protocol, parameters, data types, errors, and cursors |
| Connection pool | Reuses a group of physical connections, lending them out per unit of work |
| Connection | Communication channel between client and DBMS; typically bound to a session |
| Session | Server-side working context, including role, session parameters, transaction, and state |
| Transaction | Group of operations to be committed or rolled back as a unit |
| Cursor | Object used to execute statements and iterate over a result set |
| DBMS | Parses, plans, executes SQL, manages data, and returns results |

### 2.1. Connections differ from transactions

A **connection** can be long-lived and execute many sequential transactions. A transaction usually starts on the first SQL operation (depending on driver/autocommit settings) and ends with `COMMIT` or `ROLLBACK`.

For example, one connection can execute:

1. Transaction A: read customer profile, then `COMMIT`.
2. Transaction B: create an order and `COMMIT`.
3. Transaction C: update an address, encounter an error, and `ROLLBACK`.

The connection can continue to be used after a transaction ends. Conversely, when a connection is closed, its session terminates and any open transactions are typically rolled back.

### 2.2. Cursors and result sets

A cursor provides the interface to submit statements and fetch result rows. Depending on the driver and how the cursor is created:

- Results may be loaded into client memory by the driver.
- The driver may read results incrementally from the socket.
- Some drivers support server-side cursors to keep query state on the DBMS and fetch in batches.

Therefore, `fetchone`, `fetchmany`, and `fetchall` govern how the application consumes results; they do not necessarily dictate how many times the DBMS executes the SQL statement.

## 3. Lifecycle of a Query

```mermaid
sequenceDiagram
    participant A as Application
    participant P as Pool / Driver
    participant D as DBMS
    A->>P: Acquire connection
    P-->>A: Connection ready
    A->>P: Create cursor, send SQL + parameters
    P->>D: Send protocol messages
    D->>D: Parse / plan / execute
    D-->>P: Metadata and result rows
    P-->>A: Cursor / result rows
    A->>A: Fetch and process results
    A->>P: Commit or rollback
    A->>P: Close cursor, return connection
    P-->>A: Connection ready for another request
```

Actual execution flows may vary in round trips, prepared statements, pipelining, or streaming. However, applications must always clearly define when a connection is acquired, when the transaction ends, and when resources are returned.

### 3.1. Main steps

1. **Acquire connection:** the application opens a new connection or borrows an idle one from the pool.
2. **Establish context:** the driver authenticates, negotiates TLS if enabled, and establishes a DB session.
3. **Create cursor:** the application prepares an execution handle for SQL.
4. **Send statement and parameters:** the driver transmits SQL and bound values separately.
5. **Execute:** the DBMS parses, checks permissions, plans, and runs the statement.
6. **Receive results:** the driver reads metadata, command status, and returned rows.
7. **Consume results:** the application fetches and processes rows.
8. **End transaction:** `COMMIT` when all work succeeds, `ROLLBACK` on error.
9. **Release:** close the cursor and close the connection or return it to the pool.

## 4. New Connections and Connection Pools

### 4.1. Opening a direct connection

When opening a new connection, the application and PostgreSQL typically perform:

- TCP socket establishment.
- TLS negotiation if configured.
- User authentication.
- Backend/session creation and server-side resource allocation.
- Initialization of required session state.

These steps incur overhead. If an API opens a new connection for every small query, connection setup time can dominate latency.

### 4.2. Connection pools

A connection pool keeps several open connections for reuse. When a request needs the DB, it borrows an idle connection; when finished, the connection returns to the pool.

```mermaid
flowchart TB
    A["Application requests"] --> P["Connection pool"]
    P --> C1["Connection 1"]
    P --> C2["Connection 2"]
    P --> C3["Connection 3"]
    C1 --> D["PostgreSQL"]
    C2 --> D
    C3 --> D
    C1 -. "Return to pool when done" .-> P
    C2 -. "Return to pool when done" .-> P
    C3 -. "Return to pool when done" .-> P
```

Benefits:

- Reduces repeated TCP/TLS/session creation overhead.
- Bounds concurrent connections to the DBMS.
- Reuses authenticated connections and configuration.
- Centralizes timeout, queue, and health-check management.

Costs and risks:

- A pool that is too small makes requests wait for connections.
- A pool that is too large can overload the DBMS with too many sessions.
- Returning a connection with an open transaction can hold locks and snapshots.
- Session state such as `SET`, role, `search_path`, or temporary tables can leak to the next request if the pool does not reset properly.

### 4.3. Limiting total connections

If a service has 8 instances and each instance has a pool of up to 20 connections, total connections can reach 160, excluding DBAs, background jobs, replicas, and other services. Total pool sizes across the entire system must be planned against DBMS capacity and `max_connections`.

A pool does not allow a DBMS to handle unlimited concurrent transactions. Pool limits help control CPU, RAM, lock, and scheduler pressure.

### 4.4. When is an external pooler needed?

Some systems use a proxy/pooler like PgBouncer to multiplex a large number of client connections onto fewer PostgreSQL backends. Understand the pooling modes:

- **Session pooling:** a client holds a backend for the entire session.
- **Transaction pooling:** a backend is assigned per transaction and returned afterward; session state cannot be assumed to persist across transactions.
- **Statement pooling:** a backend may be returned after every statement; unsuitable for applications needing multi-statement transactions.

Session-dependent features such as temporary tables, session-level `SET`, named prepared statements, or advisory locks may be restricted in transaction pooling depending on configuration and version. Applications must be compatible with the pooler mode.

## 5. Sending Queries and Passing Parameters

### 5.1. Never concatenate strings to build SQL

Unsafe:

```python
sql = "SELECT * FROM customers WHERE email = '" + email + "'"
cursor.execute(sql)
```

If `email` contains quotes or malicious SQL content, the statement structure can be altered unexpectedly. This is a form of SQL injection.

Safe approach using parameterized queries:

```python
cursor.execute(
    "SELECT customer_id, email FROM customers WHERE email = %s",
    (email,)
)
```

The driver transmits parameter values separately over the protocol and handles data types. psycopg's `%s` placeholder is not Python string formatting; never use the `%` operator, `+`, or f-strings to inject values into SQL.

### 5.2. Parameters do not replace table or column names

Bind parameters are for **values**, not table names, column names, or SQL keywords. When dynamic sorting columns or directions are required, use an allowlist or the driver's composable SQL API to quote identifiers properly.

Conceptual example:

```python
allowed_sort_columns = {"created_at", "total_amount"}
if requested_sort not in allowed_sort_columns:
    raise ValueError("Invalid sort column")

sql = f"SELECT order_id, total_amount FROM orders ORDER BY {requested_sort}"
```

Here, the column name is interpolated only after verifying it belongs to a fixed allowlist. For complex dynamic identifiers, use the driver's SQL composition utilities instead of manual quoting.

### 5.3. Prepared statements

Drivers or DBMSs can prepare a statement to reuse its parse/plan structure across multiple executions. Prepared statements can reduce overhead and separate values from SQL text, though benefits depend on the driver, execution frequency, generic vs. custom plans, and how the pool manages sessions.

Not every `execute` call automatically creates a persistent server-side prepared statement. Check the documentation for your specific driver and DBMS.

## 6. Receiving Result Sets

A `SELECT` query may return one row, a few rows, or millions of rows. How results are consumed affects memory, round trips, and how long transactions remain open.

### 6.1. fetchone()

Use when only a single row is expected:

```python
cursor.execute(
    "SELECT customer_id, email FROM customers WHERE customer_id = %s",
    (customer_id,)
)
row = cursor.fetchone()

if row is None:
    print("Customer not found")
else:
    customer_id, email = row
```

`fetchone()` returns one row or `None` if no rows remain. If a query could match multiple rows but the application needs only one, consider adding `LIMIT 1` where business logic and deterministic ordering allow.

### 6.2. fetchall()

```python
cursor.execute(
    "SELECT order_id, total_amount FROM orders WHERE customer_id = %s",
    (customer_id,)
)
rows = cursor.fetchall()
```

`fetchall()` loads all remaining rows supplied by the cursor into application memory. It works well for small, clearly bounded results. Avoid using it unconditionally on large tables because it can consume large amounts of RAM, add latency, and trigger GC pressure.

### 6.3. fetchmany()

```python
cursor.execute(
    "SELECT event_id, occurred_at FROM events ORDER BY event_id"
)

while True:
    batch = cursor.fetchmany(500)
    if not batch:
        break
    process_batch(batch)
```

`fetchmany(500)` limits how many rows the application retrieves per call. With a client-side cursor, the driver may have already buffered part or all of the data from the server; fetching in batches still controls how much data application logic processes at once, though it does not guarantee the server sends only 500 rows per round trip.

In this example, `process_batch` is an application-defined function that processes a batch of rows; it is not a psycopg API.

### 6.4. Server-side cursors and streaming

For very large result sets, a server-side cursor lets the client read incrementally from the DBMS instead of loading everything into client memory at once. In return, the transaction and connection must remain open throughout the fetch process.

In psycopg 3, a named cursor acts as a server-side cursor:

```python
with conn.cursor(name="large_event_cursor") as cur:
    cur.execute(
        "SELECT event_id, occurred_at FROM events ORDER BY event_id"
    )
    while True:
        batch = cur.fetchmany(1000)
        if not batch:
            break
        process_batch(batch)
```

Server-side cursors are typically tied to a transaction; never return the connection to the pool mid-stream while rows still need to be fetched. Processing each batch should be fast and bounded. If external API calls or long processing are needed, consider splitting reads using keyset pagination into multiple short transactions instead of keeping one transaction open for a long time.

### 6.5. OFFSET vs. keyset pagination

For deep pagination, large `OFFSET` values can force the DBMS to scan and discard many preceding rows. Keyset pagination uses key values from the previous page to retrieve the next page:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE (created_at, order_id) > (%s, %s)
ORDER BY created_at, order_id
LIMIT 100;
```

This requires a deterministic sort order and matching index, such as `(created_at, order_id)`. If `created_at` can have ties, add `order_id` as a tie-breaker. Keyset pagination avoids skipping all prior rows, though it does not replace cursors in every scenario.

## 7. Transactions and Release Timing

### 7.1. Commit on success, roll back on error

Transactions ensure related operations are confirmed together or canceled together. Applications must not leave transactions open after finishing work.

```python
with conn.transaction():
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE inventory SET quantity = quantity - %s "
            "WHERE product_id = %s AND quantity >= %s",
            (amount, product_id, amount)
        )
        if cur.rowcount != 1:
            raise ValueError("Insufficient stock or product not found")

        cur.execute(
            "INSERT INTO orders (product_id, quantity) VALUES (%s, %s)",
            (product_id, amount)
        )
```

In psycopg 3, the `conn.transaction()` context manager commits when the block exits normally and rolls back if an exception occurs. If nested inside an already-open transaction, it may use a savepoint; understand the connection's transaction state before nesting.

### 7.2. Autocommit

When autocommit is off, many drivers implicitly start a transaction on the first executed statement. Even a `SELECT` can start a transaction. If the application forgets to commit or roll back, the connection can remain `idle in transaction`, holding snapshots, slowing `VACUUM`, or retaining locks.

When autocommit is on, each statement commits independently (unless an explicit transaction is opened). This suits certain standalone operations but not multi-statement atomic workflows.

Do not enable autocommit merely to "avoid forgetting to commit"; define business boundaries and manage transactions explicitly.

### 7.3. Resource release order

A common release order is:

1. Finish reading or close the cursor/result set.
2. Commit if work succeeded; roll back if it failed.
3. Return the connection to the pool or close the direct connection.

Using context managers properly allows the driver/pool to automate some of these steps. Read the specific documentation and avoid manually closing a connection via one mechanism while returning it to a pool via another conflicting mechanism.

## 8. Complete Examples with psycopg 3

The examples below demonstrate direct connections, parameterized queries, result retrieval, and resource cleanup. Install the libraries in your project environment according to your dependency management workflow:

```bash
python -m pip install "psycopg[binary]"
python -m pip install "psycopg-pool"
```

### 8.1. Direct connection using context managers

```python
import os
import psycopg

def load_customer_orders(customer_id: int):
    conninfo = os.environ["DATABASE_URL"]

    # On block exit: commit if no exception,
    # roll back on exception, then close the connection.
    with psycopg.connect(conninfo) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT order_id, created_at, total_amount
                FROM orders
                WHERE customer_id = %s
                ORDER BY created_at DESC
                LIMIT 100
                """,
                (customer_id,)
            )
            return cur.fetchall()
```

psycopg 3's connection context manager ends the transaction and closes the connection on exit. The cursor context manager closes the cursor on exit. If an exception is raised, the transaction rolls back and the error propagates to the caller.

### 8.2. Using a connection pool

For services handling many requests, a pool reuses connections:

```python
import os
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    conninfo=os.environ["DATABASE_URL"],
    min_size=2,
    max_size=10,
    timeout=5
)

def find_customer(customer_id: int):
    # Borrow connection; on exit, the pool manages commit/rollback
    # and returns the connection to the pool.
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT customer_id, email
                FROM customers
                WHERE customer_id = %s
                """,
                (customer_id,)
            )
            return cur.fetchone()

# On application shutdown:
pool.close()
```

This is a minimal example. In production applications, create the pool once over the application lifecycle rather than per request. Initialize and close the pool in your framework's startup/shutdown hooks, and configure TLS and authentication for the environment.

When `with pool.connection()` exits, the connection returns to the pool rather than necessarily closing the TCP socket. The pool manages the transaction per its policy; if an exception occurs inside the block, the transaction is rolled back before the connection is reused.

### 8.3. Reading large result sets in batches

```python
def export_events(pool):
    with pool.connection() as conn:
        with conn.cursor(name="event_export") as cur:
            cur.execute(
                """
                SELECT event_id, occurred_at, event_type
                FROM events
                ORDER BY event_id
                """
            )
            while True:
                rows = cur.fetchmany(1000)
                if not rows:
                    break
                write_batch(rows)
```

A server-side cursor holds the transaction and connection while reading. `write_batch()` is an illustrative application function responsible for writing a batch to a target destination and should complete quickly; never keep a transaction open for hours waiting on users or external services. For very long exports, consider chunking by key ranges and committing each batch if consistency requirements permit.

### 8.4. Cleaning up the pool on shutdown

The pool should be closed during graceful shutdown to stop accepting new requests, wait for or handle borrowed connections according to the library API, and release resources. Never close the pool after each request.

## 9. Timeouts, Cancellation, and Errors

No query should be allowed to hold a connection indefinitely when an application has clear SLAs. Distinguish between timeout types:

| Timeout type | Scope | Example handling |
|---|---|---|
| Connection timeout | Establishing TCP/TLS/authentication | Report connection error, bounded retry |
| Pool acquisition timeout | Waiting for an idle connection in the pool | Shed load, check for leaks, or tune pool carefully |
| Statement timeout | Time DBMS allows a SQL statement to run | Cancel statement and handle failed transaction |
| Lock timeout | Time waiting for a lock | Analyze contention, retry if appropriate |
| Network/socket timeout | Waiting for data over the network | Evaluate transaction status; do not assume rollback |

### 9.1. Setting statement_timeout in PostgreSQL

You can set a limit at the transaction level:

```sql
BEGIN;
SET LOCAL statement_timeout = '5s';

SELECT *
FROM orders
WHERE customer_id = 123;

COMMIT;
```

`SET LOCAL` applies only within the current transaction. Once the transaction ends, the setting reverts to the prior value. Choose timeouts based on query type and SLA; setting them too low can cancel valid queries.

### 9.2. Failed transactions

In PostgreSQL, when a statement fails inside a transaction, the transaction enters an aborted state and cannot execute normal statements until rolled back (or rolled back to an appropriate savepoint). Drivers raise an exception; context managers should ensure rollback.

Never catch and ignore an exception and return a connection to the pool in a failed transaction state. Always roll back or let the pool/driver reset per its contract.

### 9.3. Cancellation does not guarantee rollback

When a client cancels a query, the DBMS may receive the cancel signal and stop the statement. However:

- Cancellation only affects the running statement; the transaction may still be open and need rollback/commit.
- If the network connection dropped, the client may not know whether the server received the cancel signal.
- If failure occurred right at `COMMIT`, the outcome may be ambiguous from the client's perspective.

For write operations that might be retried, use a request ID/idempotency key or status reconciliation mechanism to avoid applying business logic twice. Never blindly retry a payment simply because the client timed out.

### 9.4. Selective retries

Certain transient failures—such as a dropped connection before sending a command or a serialization failure—can be retried, provided you:

1. Identify retryable errors and transaction boundaries.
2. Roll back or discard connections unsafe for reuse.
3. Retry the entire business unit if prior decisions relied on a stale snapshot.
4. Use bounded backoff with jitter to avoid retry storms.
5. Enforce idempotency for operations that may have committed without the client receiving the response.

## 10. Securing Application Connections

### 10.1. Use TLS and verify the server

A PostgreSQL/libpq connection string can enforce TLS and hostname verification:

```text
postgresql://app_user@db.example.internal:5432/appdb
  ?sslmode=verify-full
  &sslrootcert=/etc/myapp/certs/root-ca.crt
```

The application must trust the appropriate CA and connect using a hostname present in the certificate's SAN. `sslmode=require` encrypts the channel but does not replace hostname verification like `verify-full`.

### 10.2. Secret management

- Do not hardcode passwords in source code or container images.
- Do not log connection strings containing passwords.
- Use a secret manager or secure secret injection mechanism.
- Grant the application a dedicated role with least privilege.
- Rotate credentials and certificates according to procedure.
- Restrict source networks permitted to connect to the DBMS.

### 10.3. Do not expose sensitive data in logs

Logs should record operation type, timestamp, request ID, status, and necessary error codes. Avoid logging full result sets, passwords, tokens, PII, or sensitive parameter values. When auditing data is required, apply masking/redaction policies and separate log access controls.

## 11. Synchronous and Asynchronous Connections

### 11.1. Synchronous API

In synchronous APIs, the calling thread invokes `execute()` and blocks until results return. This is simple and easy to trace, though the thread stays occupied while waiting on I/O.

Suitable for:

- Scripts and background jobs with moderate concurrency.
- Simple applications.
- Workloads with well-controlled thread/pool models.

### 11.2. Asynchronous API

Async drivers allow coroutines to await I/O without tying up a dedicated OS thread for the entire wait duration. General example with psycopg 3:

```python
import psycopg

async def find_customer_async(conninfo, customer_id):
    async with await psycopg.AsyncConnection.connect(conninfo) as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT customer_id, email FROM customers WHERE customer_id = %s",
                (customer_id,)
            )
            return await cur.fetchone()
```

This shows a direct async connection; high-request applications should use an async pool and manage pool lifecycle through the framework. Async does not make SQL statements run faster on the DBMS or give the DBMS unlimited capacity; it helps the application handle I/O waiting more efficiently.

### 11.3. Do not share one transaction across independent tasks

A connection is normally tied to one session and transaction state. Multiple cursors on the same connection share the transaction; their actions are not isolated like two separate connections.

For concurrent requests or coroutines, borrow a separate connection from the pool for each unit of work. Do not allow multiple tasks to mutate session state or transactions concurrently on the same connection unless the driver explicitly guarantees support.

## 12. Common Mistakes in the Connection Lifecycle

| Mistake | Consequence | Prevention |
|---|---|---|
| Failing to close cursors | Holds client/server resources longer than needed | Use context managers or `finally` |
| Failing to commit/roll back | Transaction stays open, holding snapshots/locks | Manage transactions with context managers |
| Failing to return connections to the pool | Pool exhaustion, other requests wait | Use pool context managers |
| Misusing `close` on a pooled connection | Can drop or corrupt managed connections | Follow the pool API; return connections via context managers |
| Calling `fetchall()` on huge results | High RAM usage, GC pressure, high latency | Fetch in batches or use a server-side cursor |
| Concatenating values into SQL | SQL injection and quoting bugs | Parameterized queries |
| Holding transactions during external API calls | Long locks, contention, and timeouts | End DB transactions first or use an outbox |
| Oversized pool | Too many DBMS sessions, high RAM usage | Budget total pools across all instances |
| Undersized pool | Connection queuing, reduced throughput | Measure wait times and tune safely |
| Blind retries after `COMMIT` timeout | Can execute business actions twice | Idempotency keys and status lookups |
| Failing to reset session state | Subsequent requests inherit prior settings | Use proper pool resets and minimize session-scoped `SET` |

## 13. Practice: Monitoring PostgreSQL Connections and Sessions

### 13.1. Viewing active sessions

```sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE backend_type = 'client backend'
ORDER BY xact_start NULLS LAST;
```

Notable states:

- `active`: backend is executing a query.
- `idle`: waiting for the next command.
- `idle in transaction`: transaction is open but not running a statement; investigate if prolonged.
- `idle in transaction (aborted)`: transaction encountered an error and has not been rolled back.

### 13.2. Finding long-running open transactions

```sql
SELECT
    pid,
    usename,
    application_name,
    now() - xact_start AS transaction_age,
    state,
    left(query, 200) AS last_query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Long transactions are not always errors, but they should be inspected because they hold snapshots, block `VACUUM` from reclaiming old tuples, retain locks, and occupy pool connections.

### 13.3. Counting connections by state

```sql
SELECT
    application_name,
    state,
    count(*) AS connection_count
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY application_name, state
ORDER BY application_name, state;
```

Compare these counts against pool configurations across all instances, `max_connections`, admin sessions, and background jobs. Simply raising `max_connections` does not always solve the problem and can increase memory and scheduler pressure.

## 14. Process for Designing a Database Call

Before writing a database access function, determine:

1. **Unit of work:** single statement or multiple statements needing a transaction?
2. **Connection source:** direct connection or pool?
3. **Parameters:** are bind parameters used?
4. **Result size:** one row, one page, or millions of rows?
5. **Fetch strategy:** `fetchone`, `fetchmany`, `fetchall`, server-side cursor, or pagination?
6. **Transaction:** where to commit, and which errors trigger rollback?
7. **Resources:** are cursors and connections closed/returned on every branch?
8. **Timeouts:** are pool wait, connect, statement, lock, and network timeouts bounded?
9. **Retries:** which errors are retryable, and is idempotency in place?
10. **Security:** are TLS, certificate verification, secrets, and least-privilege roles configured?
11. **Observability:** do logs capture request ID, duration, SQLSTATE, and relevant metadata without leaking sensitive data?

A well-designed database call has a clear lifetime, short transactions, safe parameters, bounded results, and deterministic cleanup even when exceptions occur.

## 15. Applied Exercises

### Exercise 1. Connections and transactions

A connection executes two consecutive transactions. The first selects a customer and commits; the second inserts an order and commits.

**Question:** Why is it unnecessary to open a new connection between the two transactions? What happens if the connection closes before the second transaction commits?

### Exercise 2. Parameterized queries

Write a psycopg 3 statement to look up a customer by email using placeholders. Why should f-strings not be used to insert the email into SQL?

### Exercise 3. Consuming large results

A query returns 2 million rows. Compare `fetchall()`, `fetchmany()` on a client-side cursor, and a server-side cursor. Choose the right approach if the application must process batches.

### Exercise 4. Pool exhaustion

An API begins seeing many requests waiting for connections. Some requests hold transactions open while calling an external payment service.

**Question:** Why can the pool run dry? Propose how to shorten connection and transaction hold times.

### Exercise 5. Timeout during COMMIT

A client sends `COMMIT` and loses the connection before receiving a response.

**Question:** Why can you not be sure the transaction rolled back? How should the application design a request ID to make retries safe?

### Exercise 6. Distinguishing timeouts

Explain the differences between pool acquisition timeout, connection timeout, statement timeout, and lock timeout. What root cause does each point toward?

<details>
<summary>Suggested answers</summary>

**Exercise 1.** A connection represents a session and can be reused across sequential transactions. If it closes before a transaction commits, the DBMS normally rolls back the uncommitted transaction when the session ends; the application must not treat the change as successful.

**Exercise 2.**

```python
cur.execute(
    "SELECT customer_id, email FROM customers WHERE email = %s",
    (email,)
)
```

Parameterized queries separate values from SQL syntax, allowing the driver to pass properly typed data and preventing email contents from being interpreted as SQL syntax.

**Exercise 3.** `fetchall()` can load the entire result into RAM, which is unsuitable if 2 million rows are large. `fetchmany()` lets the application process in batches, though with a client-side cursor the driver may already buffer the rows. A server-side cursor fetches incrementally from the DBMS, reducing client memory usage while holding the transaction/connection during traversal. For large batch processing, use a server-side cursor or keyset pagination and keep each unit of work short.

**Exercise 4.** Connections are held while waiting on the external service and cannot serve other requests; open transactions can also retain locks and snapshots. Perform the lock-sensitive DB work in a short transaction, commit before calling the external service if business rules allow, use an outbox/saga or separate confirmation flow, and hold connections only during actual queries/writes.

**Exercise 5.** The server may have committed and sent a response that was lost, or the server may not have committed. The client only knows the outcome is ambiguous. Use a unique request ID with a `UNIQUE` constraint, recording the request and business outcome in the same transaction; on retry, look up the request ID and return the stored result instead of applying the operation a second time.

**Exercise 6.** Pool acquisition timeout means waiting too long for an idle connection (pool exhaustion or connection leaks); connection timeout means slow or failed TCP/TLS/auth setup; statement timeout means a SQL statement ran too long; lock timeout means waiting on a blocked lock. Investigate pool usage/waits, network/DB availability, query plans/DB load, and lock-holding transactions/deadlocks respectively.

</details>

## 16. Summary

- The lifecycle of a database call comprises borrowing a connection, creating a cursor, sending SQL and parameters, executing, receiving/fetching results, ending the transaction, and releasing resources.
- A connection is a communication session that can serve multiple sequential transactions; a cursor manages statement execution and result traversal.
- Parameterized queries pass values safely; never concatenate user data directly into SQL.
- Choose `fetchone`, `fetchmany`, `fetchall`, server-side cursors, or keyset pagination based on result size and consistency needs.
- Connection pools reduce connection overhead but require sizing limits, session state resets, and proper connection returns.
- Commit on success, roll back on error; long-lived open transactions hold locks/snapshots and exhaust pools.
- Timeouts and cancellations must be classified; dropped connections during `COMMIT` yield ambiguous outcomes, so write retries need idempotency.
- TLS, server verification, secret management, and least privilege protect application connections.
- Async improves I/O waiting efficiency, but does not give the DBMS infinite capacity or replace transaction and resource management.

Before finishing a database call, verify three things: **results have been consumed or the cursor closed, the transaction has been committed or rolled back, and the connection has been returned to the pool or closed properly**. This is the foundation for keeping applications stable as request volume and data grow.
