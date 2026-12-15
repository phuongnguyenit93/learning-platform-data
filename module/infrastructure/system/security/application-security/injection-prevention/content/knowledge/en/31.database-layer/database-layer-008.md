# Query timeout: bounding query duration and reclaiming database resources

## 1. What is a query timeout and why does it belong in injection defense?

A **query timeout** is a time limit applied to a query operation or a portion of the database access lifecycle. When the budget is exceeded, the system can send a cancellation request, terminate server-side execution, return an error to the caller, or close the connection, depending on the mechanism and database driver. The goal is to stop a single request from holding CPU, memory, locks, or connections for too long, slowing other requests and potentially causing **denial of service (DoS)**.

In the **Database layer** chapter of the **Injection Prevention** module, query timeouts serve as a **defense-in-depth measure**. A SQL/NoSQL injection flaw can allow untrusted input to alter query syntax, create costly joins, scan large ranges, or hold locks indefinitely. A query timeout can **limit the duration and resources exposed**, yet **does not stop input from becoming SQL syntax** and does not replace parameterized queries, authorization checks, result caps, or index design.

This lesson also applies to legitimate slow queries: missing indexes, poor pagination, lock contention, N+1 bugs, slow networks, pool exhaustion, or query plan regressions. Even a system with proper timeouts must measure, optimize, and fix root causes.

### After this lesson, you should understand

1. How to distinguish **server-side statement timeout**, **lock wait timeout**, **client/driver timeout**, **connection timeout**, **transaction timeout**, **HTTP deadline**, and **idle-in-transaction timeout**.
2. Why a timeout error does not always mean the query stopped or the transaction rolled back.
3. Setting budgets layer by layer, leaving headroom for rollback, cleanup, and response handling.
4. Applying matching mechanisms in PostgreSQL, MySQL, SQL Server, and MongoDB.
5. Pairing timeouts with parameterized queries in Node.js, Go, Python, or Java JDBC.
6. Preventing session settings from leaking across requests when using connection pools.
7. Testing **actual query cancellation, connection release, transaction integrity**, and business authorization.
8. Observing timeouts without logging sensitive data or triggering retry storms.

## 2. Problem model: how does one request tie up resources?

Suppose an order lookup API receives `orderId` and queries the database. If the query uses an unindexed condition or gets altered into an overly broad scan, one request can hold a DB connection and consume CPU/I/O for seconds or minutes. Multiple similar requests can exhaust the connection pool, forcing benign requests to queue.

```mermaid
flowchart TD
    A["HTTP input / queue event"] --> B["Validation + authorization"]
    B --> C["Parameterized query / typed query builder"]
    C --> D["DB pool: wait to acquire connection"]
    D --> E["Driver sends query"]
    E --> F["DB parse/plan, wait for locks, execute"]
    F --> G["Read rows / stream response"]
    G --> H["Commit/rollback + cleanup"]
    C -.-> I["Overall request deadline"]
    D -.-> J["Pool acquisition timeout"]
    E -.-> K["Client/driver timeout"]
    F -.-> L["Server statement + lock timeouts"]
    H -.-> M["Transaction/idle guards"]
```

**A single timeout does not protect every step.** For example:

- Server `statement_timeout` does not necessarily bound time spent **waiting for a connection from the app's pool**.
- A driver timeout may stop waiting on the client, while canceling work **on the DB server** depends on the driver, protocol, and connection state.
- `lock_timeout` handles lock wait time only, not CPU consumed by an unlocked scan.
- An HTTP timeout ending the response does not guarantee the worker or DB query stopped.
- Slow `SELECT` queries, though read-only, can still consume CPU/I/O or hold snapshots, connections, and read locks.

**Principle:** design **an overall request budget** and meaningful **sub-budgets**, while verifying that both client and database release resources.

## 3. Terminology and easily confused limits

| Mechanism | Usually starts when | Primary limit | Does not protect automatically |
| --- | --- | --- | --- |
| **HTTP request deadline** | Request arrives or handler starts | Total time user waits on API | DB query keeps running if cancellation is not propagated |
| **Pool acquisition timeout** | Waiting for a connection in pool | Queue wait time for connection | SQL processing time once sent |
| **Connection/login timeout** | Attempting DB connect and auth | Establishing connection | Queries after connection is established |
| **Client command/query timeout** | Driver begins command | Client wait duration, per driver | Guaranteeing DB always stops exact millisecond client gives up |
| **Server statement timeout** | DB receives/runs command per engine semantics | Server-side statement execution budget | Time before DB receives statement or client cleanup |
| **Lock wait timeout** | Statement must wait for a lock | Lock wait duration | CPU-intensive scans that are not blocked on locks |
| **Transaction timeout** | Transaction begins, per engine/setting | Total duration of transaction | Rollback/commit policy if engine lacks matching guard |
| **Idle-in-transaction timeout** | Transaction is open while client sends no commands | Connection holding idle transaction too long | Actively running statements |
| **Socket/network timeout** | A network read/write operation | Network communication | Overall business/database work |
| **Job/worker deadline** | Worker begins task | Background task lifecycle | Abandoned DB calls if worker skips cancellation |

Option names and scopes differ by database, version, and driver. **Never set similarly named parameters across different systems expecting identical behavior.**

### Points that must be verified

1. Does the timeout apply to **a single statement**, **a transaction**, **a network read**, or **the entire request**?
2. Is the unit **milliseconds, seconds**, or an interval type?
3. Does the timeout **prevent ahead of time, interrupt mid-flight, or merely stop waiting**?
4. When a transaction hits a timeout, does it auto-roll back completely or only mark the statement failed?
5. Does the driver actually send a cancel signal to the server? Could the cancel arrive late?
6. After a timeout, is the connection healthy to reuse or must it be closed/evicted from the pool?
7. Could the server have already **committed** an operation before the client saw the timeout error?

## 4. Timeouts and SQL injection: which defense solves which problem?

Consider an application containing:

```js
// UNSAFE: raw input becomes SQL syntax.
const sql = "SELECT id, state FROM orders WHERE order_id = '" +
  rawOrderId + "'";
await db.query(sql);
```

Setting a 2-second command timeout **does not fix string concatenation**. If the user controls `rawOrderId`, data can influence the query. Timeouts only curb how long a query can tie up resources; they do not stop unauthorized data reads or fast-completing malicious queries.

Proper design:

```js
// Query structure decided by server; values passed separately.
const result = await db.query(
  "SELECT id, state FROM orders " +
    "WHERE tenant_id = $1 AND order_id = $2",
  [trustedTenantId, validatedOrderId]
);
```

Combine:

- **Parameterized queries/typed query builders:** keep data out of SQL syntax.
- **Structural allowlists:** table/column names, sort directions, and operators only from approved choices.
- **Authorization:** verify user/tenant permissions on the record.
- **Least-privilege DB accounts:** restrict reading/writing out-of-scope objects.
- **Indexes/pagination/query plans:** minimize cost of legitimate queries.
- **Timeouts, quotas, concurrency controls:** bound impact of slow queries or design bugs.

**Never treat an interrupted query as proof of zero data leakage.** An unauthorized query can still return sensitive results before timing out; stop it upfront with ACLs and query scoping.

## 5. Designing time budgets from the outside in

Suppose a service targets ~**3 seconds** API response time under normal conditions; an illustrative budget might look like:

| Step | Example limit | Notes |
| --- | --- | --- |
| Waiting for pool connection | 200 ms | Fail fast when pool exhausted; avoid unbounded queuing |
| Server-side DB statement | 1,200 ms | Stop queries holding DB too long |
| Dedicated lock wait | 250 ms | Shorter than statement timeout |
| Service processing, serialization | 500 ms | Keep response sizes bounded |
| Total request deadline | 2,500 ms | Leaves headroom for rollback, cleanup, proxy |
| Proxy/load balancer | 3,000 ms | Must understand all upstream/downstream deadlines |

Numbers are **examples only**, not universal defaults for every service. If a request runs multiple sequential queries, total budgets change. If a service calls two upstreams in parallel, budgets must account for real elapsed time and shared resources.

### Deadline propagation

An endpoint has an absolute deadline `T`. Entering each step, use **remaining time**, rather than granting a fresh 2 seconds to every DB query. If a request already spent 1.9 seconds before reaching the database, the query should not receive a fresh 2-second budget and blow past the overall deadline.

```text
Remaining overall deadline: 2,500 ms
  -> pool wait
  -> query #1
  -> business check
  -> query #2
  -> commit / rollback
  -> response

Each step consumes remaining budget,
never resetting "2 seconds" indefinitely at every hop.
```

Set deadlines **from empirical measurements**: p95/p99, data sizes, API SLAs, and workload priority. Too tight causes retry spikes; too loose clogs pools. Both performance tuning and capacity planning are required.

## 6. PostgreSQL: statement_timeout and lock_timeout

PostgreSQL offers distinct timing settings:

- `statement_timeout`: interrupts a statement if it exceeds the configured duration, per version/protocol semantics.
- `lock_timeout`: interrupts a statement if a single lock wait exceeds the limit; not total query runtime.
- `idle_in_transaction_session_timeout`: terminates a session that remains **idle** inside a transaction too long, reducing held locks/snapshots.
- `idle_session_timeout`: on supported versions, bounds idle sessions outside transactions; evaluate pool impact carefully.
- Other transaction-level limits may exist in newer versions; verify features and semantics for your **deployed version**, rather than copying settings from arbitrary articles.

### 6.1. Configuring inside a transaction

```sql
-- Illustrates a short transaction in PostgreSQL.
BEGIN;

SET LOCAL statement_timeout = '1200ms';
SET LOCAL lock_timeout = '250ms';

-- Illustrative query below; applications use
-- driver parameters instead of variable interpolation.
SELECT id, state
FROM orders.orders
WHERE tenant_id = 'tenant_test'
  AND id = 'order_test';

COMMIT;
```

`SET LOCAL` remains active **within the current transaction** and expires once the transaction ends. This helps when a connection pool shares one session across requests with varying budgets.

**Never run illustrative SQL snippets against real data without adjusting schemas, privileges, and IDs.** In applications, queries must use parameters. When a transaction hits a timeout, ending with `COMMIT` as on the happy path is no longer valid: code must catch the error and **`ROLLBACK`**.

### 6.2. Inspecting session configuration

```sql
SHOW statement_timeout;
SHOW lock_timeout;
SHOW idle_in_transaction_session_timeout;

SELECT current_user, session_user, current_database();
```

Defaults can be set per role/application via provisioning policies, with transaction-local overrides at permitted endpoints. Do not set a tiny database-wide `statement_timeout` just to patch one slow query; impact on admin jobs/migrations can differ drastically.

### 6.3. Timeout errors and transaction state

PostgreSQL commonly uses SQLSTATE **`57014`** for `query_canceled`, including canceled statements. **Code 57014 alone does not prove the exact cause was `statement_timeout`**: it can reflect user cancellation or other cancellation reasons; correlate server logs/messages and context.

When a statement fails **inside an ordinary transaction**, the transaction enters an aborted state and subsequent commands are generally rejected until `ROLLBACK` (or savepoint handling by design). A catch block returning an HTTP error without rolling back can leave the connection/transaction in a broken state.

## 7. PostgreSQL: safety with pools and Node.js pg

Example using Node.js `pg`, with `tenantId` and `orderId` already verified by authentication, schema validation, and authorization layers. Each request checks out a client from the pool, opens a transaction, and sets **transaction-local** timeouts:

```js
import pg from "pg";

const pool = new pg.Pool({
  connectionString: process.env.DATABASE_URL,
  max: 12,
  connectionTimeoutMillis: 500,
});

export async function findOrder(trustedTenantId, validatedOrderId) {
  const client = await pool.connect();
  let inTransaction = false;
  let discardConnection = false;

  try {
    await client.query("BEGIN");
    inTransaction = true;

    await client.query("SET LOCAL statement_timeout = '1200ms'");
    await client.query("SET LOCAL lock_timeout = '250ms'");

    const result = await client.query({
      text: "SELECT id, state FROM orders.orders " +
            "WHERE tenant_id = $1 AND id = $2",
      values: [trustedTenantId, validatedOrderId],
    });

    await client.query("COMMIT");
    inTransaction = false;
    return result.rows;
  } catch (error) {
    if (inTransaction) {
      // End the transaction, even when a statement timed out.
      try {
        await client.query("ROLLBACK");
      } catch {
        // Never return a connection with an ambiguous
        // transaction state back to the pool.
        discardConnection = true;
      }
    }
    throw error;
  } finally {
    client.release(
      discardConnection ? new Error("rollback failed") : undefined
    );
  }
}
```

### What the example demonstrates

1. `connectionTimeoutMillis` governs **establishing/acquiring a connection per pg pool semantics**, not server query timeouts.
2. `SET LOCAL` prevents this request's query budget from leaking into the shared session for the next request.
3. `$1` and `$2` are PostgreSQL placeholders, keeping raw input out of SQL syntax.
4. `ROLLBACK` runs when queries error, terminating the transaction before returning the connection to the pool.
5. `client.release(...)` must be called on all branches; when rollback fails, the example instructs the pool to **evict the connection from reuse** per the `pg` API.

### Limits to handle in production

- If the driver reports a **connection/network error** even when rollback succeeded, or if commit outcome is uncertain, classify connection health and consider evicting it; this example marks only failed rollbacks. Verify release/discard APIs for your `pg` version.
- This pattern does not depict the **overall request deadline** or network-level cancellation. PostgreSQL server timeouts protect statements even if the HTTP caller disconnects, yet pool waiting, command transmission, and rollback still need separate policies.
- Never run `BEGIN`/`COMMIT` through separate `pool.query` calls: the pool may pick different connections. Use **one checked-out client** across the whole transaction.
- When pools saturate and wait queues grow, cap concurrency/queues and fail fast.
- If a resolver runs multiple queries, each statement has its budget, yet the **total transaction** can still exceed the request deadline. Enforce overall deadlines and transaction lifecycle bounds.
- If the server role carries a stricter default timeout, understand override rights and semantics; never let callers arbitrarily dictate timeouts via a request field.

**Common failure:** an app returns HTTP 504 and leaves a waiting connection orphaned in the pool. That is an application lifecycle bug, never fixed by simply raising `statement_timeout`.

## 8. Python and psycopg: transaction-local timeouts

With PostgreSQL and psycopg (modern API), transaction context managers ensure commits on success and rollbacks on exceptions.

```python
import psycopg

def load_order(
    dsn: str,
    trusted_tenant_id: str,
    validated_order_id: str,
):
    # DSN comes from secret manager/config, never from requests.
    with psycopg.connect(dsn, connect_timeout=3) as conn:
        with conn.transaction():
            conn.execute(
                "SET LOCAL statement_timeout = '1200ms'"
            )
            conn.execute(
                "SET LOCAL lock_timeout = '250ms'"
            )

            rows = conn.execute(
                """
                SELECT id, state
                FROM orders.orders
                WHERE tenant_id = %s AND id = %s
                """,
                (trusted_tenant_id, validated_order_id),
            ).fetchall()

            return rows
```

In this example:

- `connect_timeout` bounds **connection establishment**, not the whole query.
- `SET LOCAL` establishes PostgreSQL budgets inside the transaction.
- `%s` are psycopg placeholders for **values**, not Python string formatting into SQL.
- The context manager rolls back when exceptions raise inside the transaction, per library semantics.
- `fetchall()` is appropriate when results are **tiny and bounded**, not by default for queries lacking `LIMIT` or scope.

**Note:** a function loading one order by unique key may return one row, yet real indexes/unique constraints and tenant permissions must be verified. Network waits, returned row limits, memory quotas, pool timeouts, and retry policies must also be configured outside this snippet. Once a request's deadline expires, never open a fresh connection to keep querying indefinitely.

## 9. Go database/sql: context deadlines and cancellation

Go's `database/sql` provides `context.Context`-aware APIs, letting requests propagate deadlines/cancellations to queries, transactions, or connection acquisition as supported by the driver.

```go
package orders

import (
    "context"
    "database/sql"
    "errors"
    "net/http"
    "time"
)

type Order struct {
    ID    string
    State string
}

func LoadOrder(
    r *http.Request,
    db *sql.DB,
    tenantID string,
    orderID string,
) (Order, error) {
    ctx, cancel := context.WithTimeout(
        r.Context(), 1500*time.Millisecond,
    )
    defer cancel()

    var out Order
    err := db.QueryRowContext(
        ctx,
        `SELECT id, state FROM orders.orders
         WHERE tenant_id = $1 AND id = $2`,
        tenantID,
        orderID,
    ).Scan(&out.ID, &out.State)

    if err != nil {
        if errors.Is(err, context.DeadlineExceeded) {
            return Order{}, err
        }
        if errors.Is(err, context.Canceled) {
            return Order{}, err
        }
        return Order{}, err
    }

    return out, nil
}
```

### Points to understand

- `r.Context()` cancels if the client disconnects or server finishes the request; the derived context adds a hard deadline cap.
- `QueryRowContext` lets the driver observe context during the call; **how statement cancellation executes on the DB depends on the driver**.
- `defer cancel()` releases context resources; it does not replace `rows.Close()` when using multi-row `QueryContext`.
- `$1`/`$2` placeholders here use PostgreSQL syntax; adapt placeholders to the dialect for other DBs/drivers.
- Specify quotas for **pool waits, row counts, server timeouts, and transactions** separately, never expecting one context to solve every risk.

### When returning multiple rows

```go
rows, err := db.QueryContext(ctx, query, args...)
if err != nil {
    return err
}
defer rows.Close()

for rows.Next() {
    // Scan and process within bounded record limits.
}
if err := rows.Err(); err != nil {
    return err
}
```

This snippet illustrates lifecycle only: `ctx`, `query`, and `args` must be defined by the caller. A service must not stream unbounded results just because the query received a context deadline; `LIMIT`/pagination and output caps remain necessary.

### Relation to transactions

When a mutation runs multiple DB statements, use `BeginTx(ctx, ...)` and ensure rollback unless committed. Driver/context cancellation can render a transaction unusable; never commit a transaction after its deadline expires without verifying state. For operations requiring idempotency, design separate retry/commit-outcome handling.

## 10. Java JDBC: setQueryTimeout does not replace the full deadline

JDBC's `Statement.setQueryTimeout(int seconds)` and `PreparedStatement.setQueryTimeout` request a query time limit in **seconds**. How drivers enforce cancellation and limit accuracy vary by JDBC driver/database.

Example with a pooled `DataSource` and least-privilege runtime account:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderReader {
    public static String stateFor(
            DataSource dataSource,
            String trustedTenantId,
            String validatedOrderId
    ) throws SQLException {
        String sql = """
            SELECT state
            FROM orders.orders
            WHERE tenant_id = ? AND id = ?
            """;

        try (Connection connection =
                dataSource.getConnection();
             PreparedStatement statement =
                connection.prepareStatement(sql)) {

            statement.setQueryTimeout(2);
            statement.setString(1, trustedTenantId);
            statement.setString(2, validatedOrderId);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return null;
                }
                return result.getString("state");
            }
        }
    }
}
```

Checkpoints:

1. `?` placeholders keep data out of SQL syntax.
2. `setQueryTimeout(2)` is **2 seconds** in JDBC, **not 2 milliseconds**.
3. Drivers may abort the statement, send cancel, or return errors per their behavior; test against the real DB.
4. `Connection.close()` on a pooled connection returns it to the pool; the pool must decide when to discard broken connections.
5. `dataSource.getConnection()` may **wait on the pool** before `setQueryTimeout` applies; configure pool acquisition timeouts separately.
6. Network timeouts, connect/login timeouts, and transaction timeouts are not synonymous with command timeouts.
7. If running multiple statements in a transaction, implement explicit `rollback` on error paths rather than assuming from this short SELECT example that transactions always auto-roll back.

**Specific caveat:** if middleware/ORMs set their own query timeouts, verify precedence and actual scope. Never assume an annotation like "timeout=2" means seconds across every framework.

## 11. MySQL: MAX_EXECUTION_TIME and lock waits

MySQL supports several time-limiting mechanisms, yet **their scope differs from PostgreSQL**. Specifically, `max_execution_time` and optimizer hint `MAX_EXECUTION_TIME(N)` target **read-only SELECTs** in supported MySQL versions; never treat them as general timeouts for all `INSERT`, `UPDATE`, or `DELETE` statements.

### 11.1. Time-bounded SELECT pattern

```sql
-- MySQL: hint N is in milliseconds,
-- applicable to SELECTs supported by engine/version.
SELECT /*+ MAX_EXECUTION_TIME(1200) */
       id, state
FROM orders
WHERE tenant_id = ?
  AND id = ?;
```

`?` are prepared-statement/driver placeholders. Optimizer hint syntax and enforcement must be verified on your exact MySQL version; an ignored or unsupported hint **is not a reliable safeguard without testing**.

### 11.2. Lock waiting differs from execution time

- `innodb_lock_wait_timeout` governs wait time for **InnoDB row locks** in supported scenarios.
- `lock_wait_timeout` covers waits on **metadata locks** and other mechanisms; semantics are not uniform.
- `max_execution_time` does not replace those two settings or driver deadlines.
- Lock wait timeouts in MySQL often **do not roll back the entire transaction by default** in all configurations/cases. Applications must decide rollback, retry, or error responses based on SQLSTATE/error code and transaction state.

### 11.3. When mutations need an overall deadline

In MySQL, pair driver/transaction APIs supporting cancellation or deadlines with query limits, lock-wait budgets, and **transaction rollbacks**. If a driver merely stops waiting or closes the connection, never assume the mutation definitely did not commit. Test thoroughly against your storage engine, isolation level, and deployed version.

**Never treat a MySQL SELECT optimizer hint as proof that write operations are time-bounded.**

## 12. SQL Server: CommandTimeout and SET LOCK_TIMEOUT

In SQL Server, `SET LOCK_TIMEOUT` controls session lock wait duration (in **milliseconds**). It does not cap CPU across the whole statement. Most client drivers maintain a separate **command timeout**.

### 12.1. Lock wait timeout

```sql
-- SQL Server, within the current session.
SET LOCK_TIMEOUT 500;

SELECT Id, State
FROM dbo.Orders
WHERE TenantId = @tenantId
  AND Id = @orderId;
```

This can halt lock waiting past the limit per SQL Server semantics. Yet a query can burn CPU for a long time **without waiting on locks**, so command/deadlines, indexes, and resource governance are still needed.

### 12.2. C# with Microsoft.Data.SqlClient

```csharp
using System;
using System.Data;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Data.SqlClient;

public static class OrdersDb
{
    public static async Task<string?> ReadStateAsync(
        string connectionString,
        string trustedTenantId,
        string validatedOrderId,
        CancellationToken cancellationToken)
    {
        await using var connection =
            new SqlConnection(connectionString);

        await connection.OpenAsync(cancellationToken);

        await using var command = new SqlCommand(
            "SELECT State FROM dbo.Orders " +
            "WHERE TenantId = @tenantId AND Id = @orderId",
            connection);

        command.CommandTimeout = 2; // Seconds

        command.Parameters.Add(
            "@tenantId", SqlDbType.NVarChar, 64).Value =
            trustedTenantId;

        command.Parameters.Add(
            "@orderId", SqlDbType.NVarChar, 64).Value =
            validatedOrderId;

        object? value = await command.ExecuteScalarAsync(
            cancellationToken);

        return value is null || value is DBNull
            ? null
            : (string)value;
    }
}
```

- `CommandTimeout` applies to the command per API/driver, **not the HTTP deadline**.
- `CancellationToken` lets callers request cancellation, yet server/transaction state post-cancel still requires verification per driver.
- `@tenantId`/`@orderId` are parameters, never dynamic SQL from input.
- Parameter sizes and types should match the actual schema to avoid implicit conversions breaking indexes; `NVarChar(64)` is illustrative only.
- When running multiple writes in a `SqlTransaction`, provide explicit rollback branches and handle uncertain outcomes after timeouts.

**Distinction:** `SET LOCK_TIMEOUT` is a server-side lock-wait policy; `CommandTimeout` is a client-side command execution policy; both complement each other.

## 13. MongoDB: maxTimeMS and client deadlines

MongoDB offers `maxTimeMS` to bound execution time of certain operations. Some newer drivers also support separate client-side operation timeouts/deadlines, with API names varying by language and version.

Node.js MongoDB driver example:

```js
export async function findOrders(
  collection,
  trustedTenantId,
  validatedCustomerId
) {
  const cursor = collection.find(
    {
      tenantId: trustedTenantId,
      customerId: validatedCustomerId,
    },
    {
      projection: { _id: 0, orderId: 1, state: 1 },
      limit: 50,
      maxTimeMS: 1200,
    }
  );

  return await cursor.toArray();
}
```

This example combines multiple layers:

1. Query predicates are **code-defined**, never passing a raw JSON filter from the client.
2. `tenantId` comes from authentication context.
3. `projection` limits returned fields.
4. `limit: 50` caps expected fetched documents.
5. `maxTimeMS` sets an execution budget per server/driver support.

**Limitation:** `maxTimeMS` must not be interpreted as a guarantee on total wall-clock time from HTTP request arrival to final byte delivery. It has semantics tied to operations, cursor/`getMore`, server interruption points, and versions. Test driver behavior on real operations; pair with client-side deadlines/cancellation and connection/pool settings.

Time limits also cannot prevent an operator injection from quickly reading unauthorized data. Never pass `req.body.filter` straight to `find` or an aggregation pipeline, even with `maxTimeMS`.

## 14. Timeouts, transactions, and data-write impacts

One of the most dangerous misconceptions is concluding:

> "The client timed out, so the database definitely did not execute the operation."

That is **not always true**. The query might have committed while the response was delayed/lost; the server might have canceled a statement while the transaction remained unrolled-back; or the driver closed the socket before the DB received cancellation.

### 14.1. Outcomes to distinguish

| Situation | Client-side outcome | Database-side possibility | Handling |
| --- | --- | --- | --- |
| DB cancels statement before commit | Timeout/cancel error | Statement stops; transaction may enter errored state | Rollback, verify state |
| Client deadline expires while server still runs | Timeout/HTTP 504 | Query may keep running | Propagate cancellation, server timeouts, and monitoring |
| Commit succeeds yet response drops | Timeout/network error | Data **already committed** | Idempotency key/operation status |
| Lock wait timeout inside transaction | DB error | Engine-dependent; transaction may stay open | Proactive rollback and test semantics |
| Pool wait timeout | No connection acquired | Query not sent on that attempt | Fail fast, no unbounded retry queuing |
| Network timeout | I/O error | Command outcome uncertain | Never auto-retry non-idempotent mutations |

### 14.2. Idempotency for mutations

Payment or order-creation APIs can use a **server-scoped idempotency key** backed by a database unique constraint to prevent duplicate creation when clients retry after timeouts.

```text
POST /orders
Idempotency-Key: key_123

Service:
  authenticate caller + tenant
  validate payload and idempotency key
  store operation key + state inside transaction
  create only one order for the same key and request intent
  return outcome of completed operation
```

**Never treat an idempotency key as an authorization token**; it must still be scoped by principal/tenant and validated against mismatched payloads for the same key. If a timeout leaves outcome unknown, provide a status-lookup API rather than firing unbounded fresh mutations.

### 14.3. Transactions holding locks after errors

Catching an exception and continuing to use the connection without ending the transaction prolongs lock contention and leaks resources. Standardize a transaction helper that always:

- Commits only after required steps succeed.
- Rolls back on exception or cancellation.
- Never runs further queries inside an already-failed transaction.
- Closes/evicts broken connections from the pool.
- Logs audits and metrics without secrets.
- Handles commit uncertainty when responses or networks fail.

## 15. Lock contention: why timeouts do not replace transaction design

A transaction that updates a row and then waits on an external HTTP call can hold locks far longer than necessary. Other requests' queries must wait even though the SQL itself takes only milliseconds when uncontended.

### Anti-patterns

- Opening a transaction before calling external APIs and waiting on network inside the transaction.
- Reading many rows via a cursor while the app processes slowly or waits on users.
- Executing huge batches in a single undivided transaction.
- Using lock hints or overly strong isolation without evaluation.
- Missing indexes on update predicates, expanding locked or scanned rows.
- Holding a pool connection checked out while handling non-DB responses/files.
- Failing to roll back immediately when business validation fails.

### Better design

1. Prepare/validate inputs before starting the transaction where possible.
2. Separate non-atomic external network calls from the DB transaction window.
3. Keep transactions **short**, updating exact indexed rows.
4. When external coordination is needed, use outbox/sagas/idempotent operations rather than holding DB locks across external calls.
5. Set appropriate `lock_timeout` values and return handleable errors or controlled retries.
6. Measure **lock wait time**, transaction open duration, deadlocks, and row contention.
7. Benchmark on production-like workloads, rather than extrapolating from one isolated query.

**Timeouts are the final safety net**, not the normal scheduler for coordinating transactions by letting them wait on each other until thresholds trip.

## 16. Query plans, indexes, and pagination: eliminating slow queries at the root

A query using proper placeholders and timeouts can still be slow if its plan is poor:

```sql
SELECT id, state, created_at
FROM orders.orders
WHERE tenant_id = $1
ORDER BY created_at DESC
LIMIT $2;
```

Review:

- Indexes matching the tenant filter and sort order per actual schema.
- Bounded pagination, avoiding arbitrary client-supplied `LIMIT`s.
- For large datasets, keyset pagination often outperforms very deep offsets.
- Select exact columns, avoiding `SELECT *` fetching sensitive data and inflating I/O.
- Avoid N+1 queries; batch within data access policy.
- Maintain accurate statistics/maintenance.
- Account for cardinality, per-tenant skew, parameter-sensitive plans, and shifting workloads.
- Set max rows/output size limits alongside timeouts.

### What can EXPLAIN do?

In PostgreSQL, `EXPLAIN` shows the estimated plan. `EXPLAIN ANALYZE` **actually executes the query** and can cause DML side effects or heavy resource consumption, so use it only in controlled environments, on dummy data, or under approved operational procedures.

Never let users submit `EXPLAIN` or raw SQL through public APIs as a "slow-query check". If DBA diagnostics are needed, isolate privileges, auditing, and quotas.

## 17. Testing: proving timeouts are enforced and cleanup is clean

Timeout tests must verify both **response time** and **DB/pool state after errors**. A mock driver throwing `TimeoutError` does not prove the real database canceled the query.

### 17.1. Test matrix

| Case | Test condition | Expected |
| --- | --- | --- |
| Fast query | Indexed lookup with dummy data | Succeeds within budget |
| Statement exceeds budget | Short PostgreSQL `pg_sleep` in lab | Server cancels statement, controlled error |
| Lock held | Two test transactions contend on a row lock | `lock_timeout` blocks at intended threshold |
| Pool exhausted | Small pool limit, many requests | Bounded pool wait and zero leaks |
| Slow network | Simulated network proxy with quota | Client deadline, driver-appropriate cleanup |
| Client disconnect | HTTP request canceled | Query/worker does not run unbounded |
| Transaction timeout | Mid-transaction statement error | Rollback; connection retains no failed transaction |
| Rollback failure | Simulated disconnect during cleanup | Evicts connection from pool |
| Lost commit response | Mutation simulates network error post-commit | Never duplicates mutation; idempotent |
| Multiple queries | Endpoint runs 3 statements | Overall deadline does not reset per statement |
| Nested service call | One service calls another + DB | Remaining deadline propagated |
| Long SELECT | High-cost query in lab | DB/server timeout takes effect |
| Read-only injection regression | SQL-fragment-like input | Does not alter SQL source; timeout is secondary |
| Huge row count | Query returns excessive rows | Pagination/row/byte quotas block |
| Idle transaction | Test session sits idle in transaction | Idle timeout/cleanup per policy |
| Lock vs. CPU | Lock-waiting query and CPU-bound query | The two timeouts are not confused |
| Multi-tenant | Caller A probes tenant B ID | Authorization holds even if timeout never fires |
| Parallel load | Many queries exceed budget | No retry storm/pool exhaustion |
| Session reuse | Next request shares pooled connection | `SET LOCAL` does not leak settings |
| SQLSTATE classification | Manual cancel vs. statement timeout | Never attributes every `57014` to same cause |
| MySQL SELECT limit | Query exceeds `MAX_EXECUTION_TIME` in lab | Exact version applies hint or has fallback |
| MongoDB maxTimeMS | Suitably costly query in lab | Driver/server behavior confirmed |
| Slow external API | Fast DB query yet slow HTTP call | Request deadline still holds |
| Monitoring | Real timeout in integration | Metrics/traces log accurately, no secrets leaked |

### 17.2. Testing PostgreSQL in an isolated environment

A simple test query:

```sql
-- Use only on a test DB and isolated connection.
BEGIN;
SET LOCAL statement_timeout = '100ms';

-- Non-mutating query used to check the threshold.
SELECT pg_sleep(0.3);

-- Statement above is expected to cancel; after error must ROLLBACK.
ROLLBACK;
```

**Never run this raw SQL snippet in production.** Because the statement is expected to error, a test runner with "stop on first error" might not reach `ROLLBACK`; integration tests need **catch/finally** to guarantee cleanup.

Vitest example with PostgreSQL `pg`, using a dedicated test database and account:

```js
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import pg from "pg";

if (process.env.RUN_QUERY_TIMEOUT_TESTS !== "1" ||
    !process.env.TEST_DATABASE_URL) {
  throw new Error("ISOLATED_TEST_DATABASE_REQUIRED");
}

const pool = new pg.Pool({
  connectionString: process.env.TEST_DATABASE_URL,
  max: 1,
  connectionTimeoutMillis: 500,
});

beforeAll(async () => {
  const check = await pool.query("SELECT current_database() AS name");
  if (!check.rows[0].name.startsWith("test_")) {
    throw new Error("UNEXPECTED_DATABASE_NAME");
  }
});

afterAll(async () => {
  await pool.end();
});

describe("PostgreSQL statement timeout", () => {
  it("cancels statement and allows connection reuse", async () => {
    const client = await pool.connect();
    let broken = false;

    try {
      await client.query("BEGIN");
      await client.query("SET LOCAL statement_timeout = '100ms'");

      await expect(
        client.query("SELECT pg_sleep(0.3)")
      ).rejects.toMatchObject({ code: "57014" });

      // Transaction is aborted: must roll back.
      await client.query("ROLLBACK");

      const check = await client.query("SELECT 1 AS alive");
      expect(check.rows[0].alive).toBe(1);
    } catch (error) {
      broken = true;
      try { await client.query("ROLLBACK"); } catch {}
      throw error;
    } finally {
      // pg supports release(err) to evict connections depending on version;
      // always verify the deployed driver API.
      client.release(broken ? new Error("connection suspect") : undefined);
    }
  });
});
```

### Test limitations

- This is a **behavior test**, not a precise latency benchmark under load and CI jitter; avoid asserting "must take exactly 100ms".
- `57014` matches timeout cancellation here, yet telemetry classification requires correlating command/setting and error.
- `current_database()` checking a `test_` prefix is only **one guard layer**; test environments must be provisioned and verified independently. Never treat a database name starting with `test_` as absolute proof it is not production.
- Tests must never put URLs containing secrets into logs. Never run heavy stress tests in shared environments.
- When rollback/cancel corrupts a connection, eviction policies must be checked against your actual `pg` version.
- Similar tests for MySQL, SQL Server, or MongoDB must exercise **each engine's own timeout behavior**, never extrapolating from PostgreSQL tests.

## 18. Observability and safe timeout error handling

Timeouts are important operational signals with many causes. Simply raising thresholds whenever errors appear gradually strips an application of overload protection.

### Structured event logging

```json
{
  "event_type": "db_query_timeout",
  "service": "orders-api",
  "db_system": "postgresql",
  "operation": "find_order_by_id",
  "query_fingerprint": "sha256:example",
  "timeout_layer": "server_statement",
  "budget_ms": 1200,
  "elapsed_ms": 1207,
  "principal_scope": "tenant_A",
  "outcome": "CANCELED",
  "request_id": "req_42"
}
```

`query_fingerprint` above is an illustrative label, not a real computed hash. **Never log raw SQL containing literal secrets, database passwords, DSNs, access tokens, or full request bodies.** If logging query text for diagnostics, enforce redaction and separate access controls.

### Metrics and traces

- Statement timeout rate by operation/endpoint/tenant.
- Pool acquisition latency, queue length, active/idle connections.
- DB execution time, lock wait time, transaction duration, and timeout layer.
- Deadlocks, canceled queries, retries, and circuit breaker activity.
- Query plan/hash shifts, index scans, and rows read/returned.
- Gap between HTTP timeout and actual DB cancellation.
- Rollback failures and connections evicted from pools.
- Retry amplification: how many requests automatically retry after one timeout.

### Error classification at HTTP/API

A timeout caused by service overload, slow database, or client cancellation may require distinct handling. Never return stack traces or verbatim SQL. Return consistent errors with a request ID and retryable status only when the action is idempotent or carries an idempotency key.

**Never turn every timeout into HTTP 500 and immediately retry at every layer.** If service A retries 3 times, proxy retries 2 times, and client retries 3 times, a transient glitch amplifies load dramatically.

## 19. Incident response when query timeouts spike

When timeout rates jump suddenly, a helpful troubleshooting workflow:

1. **Identify the timeout layer:** HTTP, pool, connect, client query, server statement, lock, or job.
2. **Assess scope:** which operation, tenant/region, request volume, and start time.
3. **Inspect query fingerprints and metrics:** DB time, lock waits, rows scanned, connection counts, queue lengths.
4. **Check recent changes:** schemas/indexes, migrations, deploys, query shapes, ORM versions, traffic.
5. **Inspect plans and indexing** in permitted environments; never run `EXPLAIN ANALYZE` on destructive queries casually.
6. **Review RLS/authorization/query binding:** did a new endpoint allow overly broad filters or raw SQL?
7. **Inspect transaction lifecycles:** idle connections, missing rollbacks, long-running transactions, or lock chains?
8. **Investigate retry behavior:** is multi-layer retrying amplifying the outage?
9. **Apply safe load shedding:** cap concurrency, tighten query scopes, cap pagination, pause non-essential jobs.
10. **Fix root causes:** optimize queries/indexes, adjust batches/transactions, patch permissions/injection if present.
11. **Recalibrate budgets empirically** after optimizing; never use timeout bumps as the sole patch.
12. **Add regression tests and alerts** covering the observed failure mode.

### Choosing the right fix

| Symptom | Do not do immediately | Investigate instead |
| --- | --- | --- |
| `SELECT` timeout from large scan | Bump timeout from 2s to 60s | Indexes, filters, pagination, query plan |
| Query waiting on lock | Raise all statement timeouts | Lock-holding transactions, update ordering, lock budgets |
| Long pool wait | Increase `max` unboundedly | Connection leaks, concurrency, query latency |
| Retry storm | Add retry loops | Backoff + jitter, circuit breakers, idempotency |
| Overly broad user query | Only set a low timeout | Schema constraints, auth, result caps, and query cost |
| Mutation timed out | Immediately resend with new key | Check commit outcome and idempotency |

## 20. Common misconceptions

- **"Query timeouts prevent SQL injection."** They only cap part of the time impact; queries must be parameterized.
- **"Client timeout means the DB canceled the query."** Driver/protocol-dependent; verify cancellation and server-side budgets.
- **"HTTP 504 means the transaction didn't commit."** The response may drop after commit; use idempotency and status lookups.
- **"Lock timeout caps query CPU too."** Lock waits and statement execution are two separate budgets.
- **"Statement timeout includes waiting for a pool connection."** Usually two distinct stages/options.
- **"Each query gets 2 seconds, so the request always finishes under 2 seconds."** Sequential queries and queue waits add up past the total.
- **"After a timeout, the transaction can continue normally."** Many engines require rollback or state inspection.
- **"Rollback is needed only for DELETE/UPDATE."** Read transactions can also hold snapshots/locks or enter errored states.
- **"Setting session timeouts is safe for all pooled requests."** Session state can leak unless reset; use transaction-local config where fitting.
- **"A read-only query cannot cause DoS."** CPU/I/O/locks/connections can all exhaust on SELECTs alone.
- **"PostgreSQL 57014 always means statement_timeout."** It covers the broader query-cancellation class.
- **"MySQL MAX_EXECUTION_TIME bounds all DML."** Scope is SELECT/version-specific.
- **"SQL Server LOCK_TIMEOUT equals CommandTimeout."** One caps DB lock waits; the other caps driver commands.
- **"MongoDB maxTimeMS is the overall HTTP request deadline."** Distinguish server operations from pool/network/client steps.
- **"setQueryTimeout(2) is 2 milliseconds."** JDBC `setQueryTimeout` uses seconds.
- **"Switching drivers leaves timeout behavior unchanged."** Drivers/versions differ on cancellation and connection health.
- **"Timeouts are a query optimization tool."** Indexes, transaction design, and plans cut root costs.
- **"Increasing pool size always fixes timeouts."** It can raise concurrent queries and worsen DB congestion.
- **"Retrying every timeout error is harmless."** It can create retry storms and duplicate mutations.
- **"A unit test mocking timeout proves the DB stops running."** Integration tests with the real engine are required.
- **"Timeouts stop data exfiltration."** Unauthorized queries can finish fast; enforce ACLs/tenant scope.
- **"One global timeout config fits all workloads."** Read APIs, batch exports, migrations, and admin jobs need distinct budgets/rights.

## 21. Implementation checklist: Query timeout

1. Have you defined an **overall deadline** for HTTP/workers and sub-budgets for pool, connect, DB, lock, and response?
2. Have you verified time units (**ms/seconds**) and scope of each timeout on your actual driver/database version?
3. Are pool waits/acquisition bounded so requests never queue indefinitely?
4. Does the database enforce server-side statement limits fitting the workload, not client timeouts alone?
5. Do queries risking lock contention have dedicated `lock_timeout`/lock-wait settings shorter than the statement budget where appropriate?
6. Are transaction lifetimes bounded, with idle-in-transaction monitored and cleaned up?
7. With PostgreSQL pools, do you use `SET LOCAL` inside transactions or properly reset sessions to prevent timeout leakage?
8. Are parameterized SQL/typed NoSQL predicates and allowlisted identifiers/operators in place before relying on timeouts for defense?
9. Are callers/tenants authorized prior to DB queries, and do DB accounts hold least privilege?
10. Do queries have indexes, pagination, result/byte limits, avoiding N+1s and unbounded scans?
11. Is client cancellation propagated to drivers/workers, and is DB server execution termination tested?
12. Are timeouts handled as exceptions that roll back transactions and never continue using errored connections?
13. When rollback/cancellation fails, does the pool evict suspect connections rather than reusing them?
14. For mutations, do idempotency keys, transaction outcome/status lookups, and separate retry policies exist?
15. Do retries use exponential backoff/jitter, max attempts, and overall deadlines without multiplying load across proxy/client/service?
16. Is PostgreSQL `57014` correlated by context instead of assuming every cancellation is `statement_timeout`?
17. Is MySQL `MAX_EXECUTION_TIME` used accurately on supported SELECTs/versions, with separate deadlines/rollbacks for DML?
18. Does SQL Server distinguish `SET LOCK_TIMEOUT` from client `CommandTimeout` and transaction timeouts?
19. Is MongoDB `maxTimeMS` tested on real operations/cursors/drivers, not conflated with overall HTTP wall-clock?
20. Do JDBC/Go/Python drivers use proper timeout/cancellation APIs and close `Rows`/`ResultSet`/connections?
21. Are metrics tracked by **timeout layer**, query fingerprint, pool wait, lock wait, and transaction duration?
22. Do logs and error responses avoid leaking raw SQL, DSNs, tokens, PII, or internal stack traces?
23. Do integration tests cover positive queries, server timeouts, lock contention, pool saturation, rollbacks, and connection reuse?
24. Do tests run on an **isolated DB with dummy data**, guarded against hitting production and avoiding uncontrolled stress?
25. When timeout spikes appear, does operations prioritize finding root causes (plans/locks/pools/retries) before raising thresholds?
26. After DB/driver upgrades, are regression tests rerun for cancellation, timeout units, and session cleanup?

**Core principle:** **query timeouts are resource usage limits, not syntax filters and not authorization**. Keep queries parameterized, data scope authorized, execution plans sound, and DB accounts least-privileged. Then combine **overall request deadlines, database-side timeouts, lock-wait budgets, genuine cancellation, rollback/cleanup, and monitoring**. What must be proven is not merely that the client errors on time, but also that **the database stops consuming out-of-budget resources, transactions are not left open, and data is never modified unexpectedly**.
