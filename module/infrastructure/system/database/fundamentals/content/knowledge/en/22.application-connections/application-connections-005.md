# Session State, Transaction Configuration, and Risks of Reusing Connections

A backend receives a request from customer A, opens a PostgreSQL connection, sets the timezone and tenant, and queries orders. Once finished, the connection returns to the pool. A subsequent request from customer B may receive that exact same physical connection. If A's session state remains intact, B's query could run under A's timezone, role, search schema, or tenant context.

This is a critical risk when applications **reuse database connections**. A connection is not a stateless pipe: it carries the active transaction, session parameters, role, temporary objects, prepared statements, and other state. Pools save connection-opening costs, but applications must enforce clear boundaries between requests.

This lesson belongs to the **Application Connections** chapter of the **DATABASE_FUNDAMENTALS** course. It explains connection lifecycles, session state, transaction settings, connection pools, failure behavior, and ways to prevent state leakage across reuses. SQL examples focus on PostgreSQL; other poolers and drivers may behave differently, so always verify documentation for your running version.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish a physical DBMS connection from a logical connection borrowed by an application from a pool.
2. Distinguish **session state** from **transaction state** and identify the lifetime of each.
3. Explain autocommit, `BEGIN`/`COMMIT`/`ROLLBACK`, `SAVEPOINT`, and isolation level configuration.
4. Recognize session states that can leak across requests: roles, `search_path`, timezone, session variables, temporary objects, prepared statements, and advisory locks.
5. Describe the differences between session pooling, transaction pooling, and statement pooling.
6. Understand limitations when using PgBouncer or similar poolers, especially with session-dependent features.
7. Design a workflow for checkout, transaction execution, error rollback, and connection reset prior to reuse.
8. Handle timeouts, dropped connections, aborted transaction states, and ambiguous `COMMIT` outcomes.
9. Monitor pool saturation, long transactions, idle-in-transaction sessions, and connection leaks.
10. Write a testing checklist ensuring prior request state does not affect subsequent requests.

## 2. Physical Connections vs. Logical Connections

### 2.1. A connection is stateful

When an application connects to PostgreSQL, the server spawns a backend process to serve that session. A session can preserve many forms of state across statements:

- Current role and session authorization.
- Configuration parameters such as timezone, `search_path`, and `statement_timeout`.
- Open transactions or aborted transaction states.
- Temporary tables, cursors, and prepared statements.
- `LISTEN` subscriptions and session-level advisory locks.
- Protocol state, client metadata, and session statistics.

An authenticated connection does not automatically revert to initial state after every SQL statement. If an application executes `SET search_path` or `SET ROLE`, those changes can persist past `COMMIT`. To scope a setting to a single transaction, use `SET LOCAL`; standard `SET` inside a transaction can still persist after `COMMIT`. If a transaction containing `SET` is rolled back, that change is also undone.

### 2.2. Logical connections in an application

Applications typically use a pool to manage a set of physical connections. Each request borrows a connection for as long as needed and returns it to the pool:

~~~text
Request A                 Connection Pool                 PostgreSQL
   |                            |                              |
   |---- acquire connection --->|                              |
   |                            |---- borrow backend --------->|
   |---- SQL / transaction ----------------------------------->|
   |<--------------------------- results ----------------------|
   |---- release connection --->|                              |
   |                            |---- keep backend available ->|
   |                                                           |
Request B                                                       |
   |---- acquire connection --->|                              |
   |                            |---- reuse same backend ------>|
   |---- SQL / transaction ----------------------------------->|
~~~

Here, Request A and Request B can end up using the exact same database session even though they are two distinct logical requests. Therefore, request boundaries require explicit rules for transactions and session state.

In many pool APIs, calling `close()` on a connection wrapper only returns the connection to the pool; it does not close the PostgreSQL socket/backend. Only the pool decides when a physical connection is truly discarded. Thus, never treat calling `close`/`release` as proof that session state has vanished.

### 2.3. Why are pools used?

Creating a database connection can require:

- Establishing TCP and TLS.
- Authenticating the principal.
- Initializing a backend/session.
- Loading configuration and allocating server-side resources.

If every request opens and closes a new connection, handshake and authentication overhead rises and traffic spikes can cause connection storms.

Pools keep connections ready for requests to borrow. Benefits include:

- Reducing repeated connection setup costs.
- Bounding concurrent connections from an application.
- Queuing requests when the database has connection limits.
- Centralizing timeouts, validation, and reset policies.

A pool does not make slow queries faster, fix broken transactions, or automatically protect against session state leakage if reset policies are incomplete.

### 2.4. Three lifecycles to distinguish

| Object | Starts | Ends | Example state |
|---|---|---|---|
| Logical request | Application receives request | Request completes or fails | User/tenant, correlation ID |
| Transaction | `BEGIN` or implicit transaction | `COMMIT`/`ROLLBACK` | Snapshots, locks, writes |
| Database session | Physical connection established | Backend disconnects | `SET`, role, temp tables, prepared statements |

A request can be far shorter than a session. A transaction may live inside one request, whereas a session can live across thousands of requests as a pool reuses connections.

## 3. Session State vs. Transaction State

### 3.1. What is session state?

Session state is state bound to a database connection that can survive across multiple transactions. PostgreSQL example:

~~~sql
SET TIME ZONE 'Asia/Ho_Chi_Minh';
SET search_path TO app, public;
SET statement_timeout = '5s';
SET ROLE report_reader;
~~~

These changes typically remain active after `COMMIT` until explicitly reset, modified again, or the session closes. Hence, do not set request-dependent values with plain `SET` and assume the pool will clear them automatically.

### 3.2. What is transaction state?

Transaction state exists within a single transaction:

- Snapshots/visibility rules.
- Row/table locks held by the transaction.
- Uncommitted data modifications.
- Savepoints.
- Transaction-local settings such as `SET LOCAL`.
- Error/aborted state after a statement fails.

When a transaction ends via `COMMIT` or `ROLLBACK`, transaction state is released according to DBMS rules. Session state is not necessarily cleared.

### 3.3. Comparison table

| Change | Typical scope | Automatically cleared after COMMIT? |
|---|---|---|
| `SET TIME ZONE` | Session | No |
| `SET search_path` | Session | No |
| `SET ROLE` | Session | No, unless reset |
| `SET LOCAL ...` | Transaction | Yes |
| `SET TRANSACTION ISOLATION LEVEL ...` | Current transaction | Expires when transaction ends |
| Temporary table | Session, depending on `ON COMMIT` | Not by default |
| SQL prepared statement `PREPARE` | Session | No |
| Transaction row locks | Transaction | Yes |
| Session advisory lock | Session | No, must unlock or close session |
| Transaction advisory lock | Transaction | Yes |

This is a general classification; exact syntax and scope can vary by DBMS. In PostgreSQL, clearly distinguishing `SET`, `SET LOCAL`, and `SET TRANSACTION` is especially crucial when using pools.

### 3.4. Example of state leakage

Request A's session:

~~~sql
BEGIN;
SET search_path TO tenant_a, public;
SET TIME ZONE 'Asia/Ho_Chi_Minh';
COMMIT;
~~~

Request B borrows the same connection:

~~~sql
SELECT * FROM orders;
~~~

If `search_path` has not been reset, the unqualified `SELECT` could access an object in an unintended schema. If the timezone persists, B's timestamp display or interpretation could also diverge.

For tenant context, the consequence can be reading the wrong data or crossing tenant boundaries. Treat session state as part of your security boundary.

## 4. Transaction Boundaries and Autocommit

### 4.1. Autocommit

In autocommit mode, every statement outside an explicit transaction runs as its own transaction and commits automatically on success. This is the default behavior in many SQL clients and drivers, though specific APIs and defaults vary.

Example in `psql`:

~~~sql
UPDATE app.orders
SET status = 'PAID'
WHERE order_id = 100;
~~~

If autocommit is on and the statement succeeds, the change commits immediately upon completion. When multiple operations must succeed or fail together, open an explicit transaction.

### 4.2. Explicit transactions

~~~sql
BEGIN;

UPDATE app.accounts
SET balance = balance - 100
WHERE account_id = 1;

UPDATE app.accounts
SET balance = balance + 100
WHERE account_id = 2;

COMMIT;
~~~

Transactions ensure operations share one commit/rollback unit. Applications must still check business conditions and updated row counts; `BEGIN`/`COMMIT` will not prevent transfer bugs if statements lack proper `WHERE` clauses or target accounts do not exist.

### 4.3. Rollback on error

In PostgreSQL, after a statement fails inside a transaction, the transaction enters an aborted state. Subsequent statements are rejected until you roll back or roll back to a suitable savepoint.

~~~sql
BEGIN;

UPDATE app.orders
SET status = 'PAID'
WHERE order_id = 100;

-- A subsequent statement raises an error.
-- Transaction enters aborted state.

ROLLBACK;
~~~

Applications must ensure every exit path terminates the transaction. If an exception occurs and code returns the connection to the pool without rolling back, the connection may become unusable or break the next request.

### 4.4. Savepoints do not replace transaction cleanup

~~~sql
BEGIN;

SAVEPOINT before_optional_step;

-- Optional operation that might fail.
UPDATE app.orders
SET status = 'REVIEW'
WHERE order_id = 100;

ROLLBACK TO SAVEPOINT before_optional_step;

COMMIT;
~~~

Savepoints permit partial rollback of work. After rolling back to a savepoint, the outer transaction remains open and must still `COMMIT` or `ROLLBACK` before returning the connection to the pool.

Some ORMs call nested blocks "nested transactions" while mapping them under the hood to `SAVEPOINT` inside one physical transaction. Never assume nested transaction blocks create independent database transactions; verify your ORM/driver semantics.

### 4.5. Keep transaction boundaries short and explicit

Do not hold a transaction open while:

- Waiting for user input or confirmation.
- Calling slow HTTP APIs or waiting on external services.
- Waiting on tasks unrelated to the DB.
- Processing large files or running long computations that do not need snapshots/locks.

Long transactions hold locks longer, block other transactions, retain old snapshots, increase vacuum pressure, and exhaust pool slots.

## 5. Scoping Configuration Properly

### 5.1. SET, SET LOCAL, and SET TRANSACTION in PostgreSQL

**SET** modifies session configuration:

~~~sql
SET TIME ZONE 'UTC';
~~~

**SET LOCAL** modifies configuration only for the current transaction:

~~~sql
BEGIN;
SET LOCAL TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT now();
COMMIT;
~~~

After `COMMIT` or `ROLLBACK`, the local setting reverts to the pre-transaction value. Running `SET LOCAL` outside an explicit transaction creates no lasting effect; place it after `BEGIN`.

**SET TRANSACTION** sets properties for the current transaction:

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT COUNT(*) FROM app.orders;
COMMIT;
~~~

In PostgreSQL, the isolation level must be set before the first query or data-modifying statement in the transaction. Check call ordering in your driver/ORM; if a framework implicitly runs a statement first, it may be too late to change the isolation level.

### 5.2. Scope isolation levels per transaction

If specific operations need stronger isolation, set it per transaction rather than changing shared session defaults:

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
-- Execute the full business unit requiring serializable isolation.
COMMIT;
~~~

`SERIALIZABLE` can trigger serialization failures requiring full transaction retries. Do not elevate every request to `SERIALIZABLE` simply to avoid analyzing a specific business invariant.

### 5.3. Timeout parameters

PostgreSQL provides helpful parameters:

| Parameter | Purpose |
|---|---|
| `statement_timeout` | Limits execution duration of a single statement. |
| `lock_timeout` | Limits time waiting to acquire a lock. |
| `idle_in_transaction_session_timeout` | Terminates sessions sitting idle inside an open transaction past the limit. |
| `idle_session_timeout` | Terminates sessions idle outside transactions; use carefully with pools. |
| `transaction_timeout` | Limits total transaction duration in supporting PostgreSQL versions. |

Transaction-local example:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '3s';
SET LOCAL lock_timeout = '500ms';
-- Queries inside the transaction
COMMIT;
~~~

Do not arbitrarily set timeouts too low: doing so can cause false failures under load or cancel valid queries that need time. Align timeouts across driver, pool, pooler, DBMS, and upstream callers.

### 5.4. Pool timeouts differ from DBMS timeouts

- **Pool acquisition timeout:** how long a request waits to borrow a connection.
- **Connect timeout:** time to establish a physical connection.
- **Statement/query timeout:** time a query is allowed to run.
- **Lock timeout:** time waiting for a lock.
- **Idle-in-transaction timeout:** time an open transaction may remain inactive.
- **Socket/network timeout:** time waiting for data over the network.

Timeouts should follow a sensible hierarchy. For example, a caller's request timeout shouldn't be shorter than the time the app waits on the pool; query timeouts and socket timeouts should align so the app receives and handles errors cleanly.

## 6. Connection Pooling Modes

### 6.1. Session pooling

In **session pooling**, the pooler dedicates a database backend to a client for the entire lifetime of the client session:

- One client binds to one server connection.
- Session state persists across multiple transactions.
- Session-dependent features like temporary tables, `LISTEN`, session advisory locks, and prepared statements work with normal semantics.
- Server backend counts still must be bounded and monitored.

Session pooling offers high compatibility with legacy apps but reduces the ability to multiplex a small backend pool across many long-lived idle clients.

### 6.2. Transaction pooling

In **transaction pooling**, the pooler assigns a server connection to a client only for the duration of one transaction. When the transaction ends, the backend returns to the pool and can serve another client:

~~~text
Client A -- BEGIN / statements / COMMIT --> Server connection 1
                                               |
                                               v
                                        returned to pool
                                               |
Client B -- BEGIN / statements / COMMIT --> Server connection 1
~~~

Benefits:

- Serves more logical clients than physical backends.
- Server connections are shared between clients as soon as transactions end.
- Fits applications with short transactions and no session-state dependencies.

Limitations:

- Never assume the next request gets the same backend session.
- Session state is not guaranteed to survive between transactions of the same client.
- Features like session-level advisory locks, `LISTEN`, cross-transaction temporary tables, session-dependent SQL `PREPARE`, or session-scoped `SET` changes can be incompatible.
- Verify prepared statement support for your exact pooler version and configuration; do not assume all prepared statements behave like session pooling.

### 6.3. Statement pooling

In **statement pooling**, the backend returns to the pool after every statement. This mode is far more restrictive:

- Does not support multi-statement application-controlled transactions.
- Cannot rely on session state between statements.
- Unsuitable for most ORMs or business workflows needing multiple SQL statements in one transaction.

Only choose statement pooling when workloads and drivers are explicitly built for these constraints.

### 6.4. Comparison

| Feature | Session pooling | Transaction pooling | Statement pooling |
|---|---|---|---|
| Backend bound to client | Entire session | During transaction | During statement |
| Multi-statement transactions | Yes | Yes | No |
| Session `SET`/`SET ROLE` | Yes, per session | Do not rely on | Do not rely on |
| Cross-transaction temp tables | Yes | Not guaranteed | No |
| Session advisory locks | Yes | Do not use | No |
| `LISTEN` subscriptions | Yes | Do not use | No |
| Transaction advisory locks | Yes within transaction | Yes within transaction | Not usable across statements |
| Prepared statements | Per DBMS/session | Depends on pooler/version/config | Depends on pooler/version/config; usually unsuitable |

This table reflects architectural principles. Specific features may be emulated or added in newer pooler versions; always check deployment documentation and configuration.

## 7. PgBouncer and Session-Dependent Features

### 7.1. What does PgBouncer solve?

PgBouncer is a connection pooler for PostgreSQL. It accepts client connections and multiplexes server connections to PostgreSQL according to the configured pool mode.

Common modes:

- `session`: server connection stays bound to the client session.
- `transaction`: server connection is bound during a transaction.
- `statement`: server connection is bound for one statement.

The pooling mode is an architectural choice. Applications must know whether they connect directly to PostgreSQL or through PgBouncer and which pool mode is active.

### 7.2. Features commonly incompatible with transaction pooling

| Feature | Why is it risky? | Mitigation |
|---|---|---|
| Session `SET`/`RESET` | Subsequent transactions may land on a different backend; session state isn't preserved per client. | Use transaction-local settings inside transactions or parameters supported by the pooler. |
| `SET ROLE`/`SET SESSION AUTHORIZATION` | Role/session identity can break when backends rotate. | Design stable login roles; scope via pooler-supported mechanisms. |
| Cross-transaction temp tables | Another backend won't have that temp table; the old backend keeps it. | Use permanent scoped tables, or `ON COMMIT DROP` temp tables within one transaction if suitable. |
| Session advisory locks | Locks attach to the backend session, not the logical client. | Use transaction-level advisory locks if locking is only needed per transaction. |
| `LISTEN` | Subscriptions attach to server sessions. | Use session pooling or a dedicated listener service. |
| Cross-transaction cursors | Cursors depend on session and transaction state. | Scope cursors within one transaction or redesign. |
| `currval()`/session sequence state | Current value attaches to the server session. | Use `INSERT ... RETURNING` to retrieve generated keys. |
| `pg_backend_pid()` | Backends can switch between transactions. | Never use backend PID as a client or request identifier. |

### 7.3. Transaction-local settings are safer

Under transaction pooling, settings needed only for one transaction should be placed inside that transaction:

~~~sql
BEGIN;

SET LOCAL search_path = app, public;
SET LOCAL TIME ZONE 'UTC';
SET LOCAL statement_timeout = '3s';

SELECT order_id, status
FROM app.orders
WHERE order_id = 100;

COMMIT;
~~~

Schema-qualifying table names remains clearer and less dependent on session state. `SET LOCAL` prevents values from persisting past the transaction, aligning cleanly with transaction poolers that may rotate backends after `COMMIT`.

### 7.4. Prepared statements and pooler versions

Drivers may use protocol-level prepared statements or SQL `PREPARE` statements. These are not always the same mechanism.

- Traditional SQL prepared statements are created inside a session and live for that session's lifetime.
- Newer PgBouncer versions support protocol-level prepared statements in transaction pooling when configured (e.g., `max_prepared_statements`).
- Support depends on pooler version, settings, and driver behavior; never assume universal support across all prepared statements or poolers.

If your application requires prepared statements through a pooler, verify the exact driver, protocol mode, and PgBouncer version. Test across multiple transactions and multiple server backends before deploying to production.

### 7.5. Do not expect the pooler to reset all application state

Poolers may run server reset queries or track certain parameters, but that does not replace an application's connection usage contract. Do the following:

1. Identify the pool mode.
2. List every session feature the application uses.
3. Cross-check features against your pooler version's documentation.
4. Prefer transaction-local mechanisms or eliminate session dependencies.
5. Test against the exact pooler configuration deployed in production.

## 8. States Prone to Leakage on Connection Reuse

### 8.1. search_path and object resolution

`search_path` controls which schemas are searched when statements omit schema qualifiers:

~~~sql
SET search_path TO tenant_a, public;
SELECT * FROM orders;
~~~

If the next request inherits that session and runs `SELECT * FROM orders`, it could query a table inside `tenant_a`'s schema. This is both a data-correctness bug and a potential security breach.

Mitigations:

- Prefer schema-qualified object names, e.g., `app.orders`.
- When per-transaction overrides are needed, use `SET LOCAL search_path`.
- Never grant untrusted roles `CREATE` privileges on schemas listed in the `search_path` of higher-privileged functions.
- Reset session state per your pool's contract.

### 8.2. Role and session authorization

`SET ROLE` changes the effective privileges of a session and can remain active after `COMMIT`:

~~~sql
SET ROLE report_reader;
-- Subsequent statements execute as that current role.
RESET ROLE;
~~~

If code forgets `RESET ROLE` before returning the connection, the next request may lack permissions or run under an unintended role. Even worse is leaving elevated or administrative privileges active.

When changing roles for only one transaction, use `SET LOCAL ROLE`:

~~~sql
BEGIN;
SET LOCAL ROLE report_reader;
SELECT order_id, status FROM app.orders;
COMMIT;
~~~

The local role reverts when the transaction ends. Prefer stable login roles and pre-designed memberships; if session-scoped `SET ROLE` is unavoidable, always call `RESET ROLE` before releasing the connection and verify the resulting state.

### 8.3. Timezone, locale, and runtime parameters

Parameters such as timezone, `datestyle`, `search_path`, `statement_timeout`, `lock_timeout`, `application_name`, or planner settings can alter how queries behave.

Example:

~~~sql
SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT now();
~~~

`timestamptz` represents a point in time; the session timezone affects formatting and interpretation of certain input/output values. If Request A changes the timezone unbeknownst to Request B, B's display or date/time calculations may break expectations.

For request-dependent settings, use transaction-local settings or handle timezone conversions explicitly in application logic.

### 8.4. Temporary tables

PostgreSQL temporary tables normally persist for the session:

~~~sql
CREATE TEMP TABLE work_items (
    item_id BIGINT PRIMARY KEY
);
~~~

If a temporary table persists until the session closes, another request reusing that backend can see it. Conversely, transaction pooling can switch backends so the temporary table vanishes on the next transaction.

If a temporary table is needed only within a single transaction:

~~~sql
CREATE TEMP TABLE work_items (
    item_id BIGINT PRIMARY KEY
) ON COMMIT DROP;
~~~

The table drops automatically on commit. Still verify that your pooler supports keeping the sequence of operations on one backend within the transaction, and never rely on the temp table after the transaction ends.

### 8.5. Prepared statements and cursors

Prepared statements can cache plans/statements per session, and cursors have lifetimes tied to transactions/sessions. If a pool switches backends between transactions, prepared state on the old backend may not exist on the new one.

Never assume an application-level statement/cursor handle remains pinned to a fixed backend under transaction pooling. Use drivers/poolers that support the chosen mode, close cursors properly, and test backend-switching scenarios.

### 8.6. Advisory locks and LISTEN

PostgreSQL offers two advisory lock scopes:

- Session-level: e.g., `pg_advisory_lock`, held until unlocked or session termination.
- Transaction-level: e.g., `pg_advisory_xact_lock`, released automatically when the transaction ends.

~~~sql
BEGIN;
SELECT pg_advisory_xact_lock(12345);
-- Perform synchronized operation
COMMIT;
~~~

With transaction pooling, transaction-level locks are much safer when locking is scoped to a transaction. Session advisory locks can stay held by a backend long after the logical client releases its connection.

`LISTEN` registers notifications on a session. Long-lived listeners should use a dedicated, explicitly managed connection/session—typically with session pooling or a direct connection.

## 9. Resetting Connections Before Reuse

### 9.1. Safe workflow when returning a connection to a pool

General sequence:

1. End the active transaction with `COMMIT` when work succeeds.
2. On error, run `ROLLBACK`; if the transaction is aborted, do not execute further business queries.
3. Close cursors and free driver-level resources.
4. Reset any session settings the application may have modified.
5. Clean up temporary objects, prepared statements, or locks per pool policy.
6. Return the connection to the pool only when the session is clean and reusable.

A pool driver may roll back open transactions automatically on release; do not rely on that assumption unless confirmed by pool documentation. Application code should still terminate transactions explicitly.

### 9.2. RESET and RESET ALL

In PostgreSQL:

~~~sql
RESET TIME ZONE;
RESET search_path;
RESET ALL;
~~~

`RESET` restores a runtime parameter to its default value according to parameter scope. `RESET ALL` resets session configuration parameters.

However, `RESET ALL` **does not clear all session state**. It does not close cursors, release advisory locks, drop temporary tables, unlisten channels, deallocate prepared statements, or clear session sequence state.

### 9.3. DISCARD ALL

PostgreSQL provides:

~~~sql
DISCARD ALL;
~~~

This command clears extensive session state, including runtime parameters, prepared statements, temporary objects, cursors, `LISTEN` registrations, and advisory locks; it is equivalent to running a broad suite of reset commands. `DISCARD ALL` cannot run inside a transaction block.

Do not blindly run `DISCARD ALL` after every request in every pool:

- It can wipe prepared statements the driver intended to reuse.
- It incurs reset overhead that may affect performance.
- Some poolers manage server connection resets using their own configured queries.
- Under transaction pooling, a backend may switch clients right after a transaction; pooler and application must agree on reset semantics.

Select reset queries based on driver/pooler documentation, benchmark overhead, and test with every session feature your application uses.

### 9.4. Cannot reset while a transaction is open

If a transaction has not ended, do not run arbitrary session reset commands and assume state is clean. `COMMIT` or `ROLLBACK` first. PostgreSQL forbids running `DISCARD ALL` inside a transaction block.

### 9.5. Baseline session and connection initialization

Pools often configure connection initialization—for example setting `application_name`, timezone, or default parameters. Distinguish:

- **Initialization on connection creation:** establishes the baseline for a new session.
- **Reset on connection return:** removes changes made by a borrower.
- **Transaction-local settings:** configuration used only within one transaction.

Initializing once at creation time is not enough if requests mutate session state. Resets must restore the exact baseline before the next borrower uses the connection.

### 9.6. Checking connection health before lending

Pools can verify liveness via validation queries or driver mechanisms. Liveness does not equal cleanliness:

- A connection can answer `SELECT 1` while still holding `SET ROLE`.
- A backend can be alive while sitting in an aborted transaction.
- A session can still hold advisory locks or temporary tables.

Therefore, you need both **liveness validation** and **state cleanup**.

## 10. Safe Connection Usage Patterns in Applications

### 10.1. Acquire – transaction – release

A general pattern:

~~~text
connection = pool.acquire()
try:
    begin transaction
    set transaction-local configuration
    execute parameterized statements
    validate business rules
    commit
catch error:
    rollback if transaction is active
    propagate or classify error
finally:
    close cursors and statements
    release connection through pool cleanup
~~~

Principles:

- Borrow connections as late as possible and return them as early as possible.
- Every transaction must have an explicit `COMMIT` or `ROLLBACK` path.
- Never let exceptions bypass cleanup.
- Never hold connections while doing non-database work.
- Never retain references to a connection after releasing it back to the pool.

### 10.2. Using driver transaction contexts / RAII

Many drivers and ORMs provide transaction context managers, callbacks, or RAII objects that automatically roll back on exception and commit on normal completion. Prefer standard library mechanisms over manually tracking transaction flags across complex branches.

Pseudocode example:

~~~text
with pool.acquire() as connection:
    with connection.transaction():
        connection.execute(
            "SET LOCAL statement_timeout = '3s'"
        )
        connection.execute(
            "UPDATE app.orders SET status = $1 WHERE order_id = $2",
            ["PAID", order_id]
        )
~~~

This is conceptual pseudocode; placeholders, transaction syntax, and release APIs vary by driver. Never copy this syntax verbatim into a specific library without checking its documentation.

### 10.3. Transactions must encompass the complete atomic unit

If a request must update an order and write an outbox event:

~~~sql
BEGIN;

UPDATE app.orders
SET status = 'PAID'
WHERE order_id = 100
  AND status = 'PENDING';

INSERT INTO app.outbox_events(event_type, aggregate_id)
VALUES ('ORDER_PAID', 100);

COMMIT;
~~~

The application must verify the `UPDATE` actually modified one row before inserting the event. If the condition is not met, roll back or handle per business rules. A worker dispatches the event externally after commit; an outbox avoids calling external services while the database transaction is open.

### 10.4. Never return connections with unread results

Some drivers use streaming results, server-side cursors, or portals. If an application returns a connection to the pool while results remain unread or cursors remain open, the backend may retain resources or open transactions. Drain/close results and cursors per driver API before releasing.

### 10.5. Never share one connection concurrently across multiple requests

A connection normally supports only one sequential transaction flow at a time. Never use the same connection to run independent requests concurrently unless the driver and usage model explicitly support it. Sharing connections can mix transactions, query results, and session settings across threads.

## 11. Connection Failures and Ambiguous Transaction Outcomes

### 11.1. Connections can drop at any moment

Causes:

- Network outages or timeouts between application and database.
- Database restarts, failovers, or backend termination.
- Proxies/load balancers closing idle connections.
- Pool returning a stale connection already closed by the server.
- Client process killed or redeployed mid-transaction.

Applications must handle errors during acquisition, query execution, result reading, and commit.

### 11.2. Disconnecting before sending COMMIT

If the server detects client disconnection before a transaction commits, the transaction is typically rolled back when the backend session ends. However, applications should not rely solely on assumptions about when the network broke; understand which commands the driver sent and what the server received.

### 11.3. Losing the response after sending COMMIT

This is a difficult case:

1. Client sends `COMMIT`.
2. PostgreSQL may have committed the transaction.
3. Network drops before the client receives the acknowledgment.
4. Client does not know whether the transaction committed or not.

**Never infer a rollback simply because the client lost the COMMIT response.** Blindly retrying the entire operation can create duplicate transactions, such as charging twice or creating two orders.

Solutions:

- Use idempotency keys or unique business IDs backed by `UNIQUE` constraints.
- Design operations so status can be queried after reconnecting.
- Use transaction logs/outboxes to reconcile side effects.
- For financial operations, enforce unique transaction IDs and reconciliation workflows.

### 11.4. Distinguishing safe retries from unsafe retries

| Error | Typical handling |
|---|---|
| Serialization failure | Roll back and boundedly retry the entire transaction. |
| Deadlock victim | Roll back and consider retrying the entire transaction. |
| Lock timeout | Identify blocker; boundedly retry if operation remains valid. |
| Query timeout | Transaction may be canceled or in an aborted state; roll back/check per driver. |
| Connection refused on acquire | May retry with backoff since no transaction ran yet. |
| Connection lost mid-query | Operation status must be verified; do not blindly retry queries with side effects. |
| Connection lost after `COMMIT` | Commit outcome is unknown; reconcile using idempotency key or business state. |

Retries should be bounded in count, use backoff/jitter, classify errors, and emit metrics. Never retry infinitely or retry data/authorization errors that cannot self-heal.

### 11.5. Stale connections and validation

A pool may hold connections longer than firewall, NAT, proxy, or database idle timeouts. Upon checkout, the socket may already be closed at one end.

Mitigations:

- Configure max lifetime/idle timeout to fit network infrastructure.
- Validate on borrow or enable keepalives as supported by the driver.
- Evict broken connections from the pool instead of returning them for reuse.
- Retry acquire/connect failures with backoff.
- Never retry write statements with unknown execution status without idempotency.

## 12. Managing Pool Size and Connection Pressure

### 12.1. More connections does not mean higher throughput

Every PostgreSQL backend consumes memory and CPU. Too many connections can:

- Increase context switching and CPU contention.
- Increase memory consumed by backends and sort/hash operations.
- Increase concurrent transactions contending on the same data or locks.
- Increase pressure on caches, vacuum, and storage.
- Make recovery harder after connection storms.

The goal is choosing enough connections for the workload and database capacity—not maximizing backend counts.

### 12.2. Calculating total connections across all instances

With multiple application replicas, total pool connections equal the sum across all replicas:

\[
Connections_{app,max}
=Instances\times PoolSizePerInstance.
\]

Example: 8 instances, each with a max pool of 15 connections:

\[
8\times15=120\text{ connections}.
\]

This excludes workers, migrations, reporting, administration, monitoring, and pooler overhead. Reserve capacity for admin/reserved connections and other workloads according to server limits.

If applications connect directly to PostgreSQL, pooled connections consume matching backend connections. If connecting through PgBouncer, that product represents client connections into PgBouncer; server backends to PostgreSQL are governed separately by pooler configuration and do not necessarily equal 120.

### 12.3. Pools create queues

When all connections are borrowed, new requests wait in the pool queue. If wait time exceeds acquisition timeout, the application fails even though the database never rejected a query.

Metrics to monitor:

- Active/in-use connections.
- Idle connections.
- Pending/waiting requests.
- Acquisition wait time and timeout count.
- Connection creation, validation, and eviction failures.
- Connection hold time (borrow duration).
- Concurrent transactions and queries.

If pending requests rise persistently, investigate long connection hold times, slow queries, prolonged transactions, or undersized pools. Raising pool size without verifying database capacity can worsen the problem.

### 12.4. Using a pooler with many logical clients

With many application instances or serverless workloads opening brief connections, a pooler like PgBouncer can multiplex many clients onto a smaller set of server connections. However, applications must be designed to match the pool mode and supported session features.

Do not configure oversized per-instance pools and then stack a pooler on top without totaling backends. Monitor both client connections into the pooler and actual server connections into PostgreSQL.

## 13. Observing Sessions and Transactions in PostgreSQL

### 13.1. Viewing active sessions

~~~sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    now() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

Useful columns:

- `pid`: backend process ID; not a stable request identifier.
- `usename`: connected role.
- `application_name`: application name declared by the client.
- `state`: states such as `active`, `idle`, `idle in transaction`.
- `wait_event_type`/`wait_event`: wait details if blocked/waiting.
- `xact_start`: timestamp when the current transaction started.

Viewing query text and session details of other users may require monitoring roles; do not grant broad admin privileges solely to view stats.

### 13.2. Idle in transaction

`idle in transaction` means a session is inside a transaction but not currently running a statement. For example, the application ran `BEGIN`, read data, and then waited on a user or HTTP response before continuing.

Risks:

- Locks may remain held.
- Old snapshots can block vacuum from reclaiming dead tuples.
- Pool connections remain tied up.
- Other transactions can be blocked or suffer increased latency.

The solution is keeping transactions short, never waiting outside the DBMS with an open transaction, and configuring an appropriate `idle_in_transaction_session_timeout`.

### 13.3. Setting application_name

Applications can set `application_name` to distinguish workloads:

~~~sql
SET application_name = 'orders-api';
~~~

Configure this at connection initialization or via the driver. It is an observability label, not security identity proof since clients can set it arbitrarily.

### 13.4. Observing lock waits and pools

Combine `pg_stat_activity`, lock views, and pool metrics to identify:

- Which backends are waiting on locks.
- Which transactions have been open too long.
- Which requests hold connections too long.
- Whether the pool is exhausting connections.
- Whether queries are slow in the DBMS or requests are just waiting on the pool.

Never conclude the database is slow solely from total API response time. Time may be spent in pool acquisition, network, query execution, lock waits, or application processing.

## 14. Design and Operations Checklist

### 14.1. Before choosing a pool

1. Which driver does the application use, and at which layer(s) does pooling live?
2. Is PgBouncer, a proxy, or a cloud pooler present?
3. Is the pool mode `session`, `transaction`, or `statement`?
4. Does the application depend on session `SET`, `SET ROLE`, temp tables, cursors, prepared statements, `LISTEN`, or advisory locks?
5. Does total pool size across all instances fit within database limits?
6. Are timeouts configured for acquire, connect, query, lock, and transaction?
7. How does the pool reset session state?

### 14.2. Within each request

1. Borrow connections just in time with a timeout.
2. Start a transaction when multiple statements share an atomic commit unit.
3. Set isolation and transaction-local settings before the first statement.
4. Use parameterized queries.
5. Never trust tenant/user context directly from clients.
6. Never call external services or wait on users while holding a transaction.
7. Verify updated row counts and business conditions.
8. Commit on success; roll back on error.
9. Close results, cursors, and statements per driver rules.
10. Release connections through the pool so cleanup/validation runs.

### 14.3. Before releasing a connection

- Has the transaction ended?
- Are there any unread cursors/portals or results?
- Are any session `SET` or `SET ROLE` changes left unreset?
- Are temp tables, prepared statements, `LISTEN` subscriptions, or advisory locks handled?
- Is a transaction left in an aborted state?
- Is the pool's reset query compatible with the driver and pool mode?
- Is the connection alive and clean for reuse?

### 14.4. Testing for state leakage

Simulate two logical requests reusing the exact same physical connection in a test environment:

**Request A**

~~~sql
BEGIN;
SET LOCAL TIME ZONE 'Asia/Ho_Chi_Minh';
SET LOCAL search_path = tenant_a, public;
SELECT current_setting('TimeZone'), current_setting('search_path');
COMMIT;
~~~

**Request B**

~~~sql
BEGIN;
SELECT current_setting('TimeZone'), current_setting('search_path');
COMMIT;
~~~

If the pool establishes a baseline of UTC and a safe `search_path`, Request B must observe the defined baseline. Do not test only the happy path; test exceptions before `COMMIT`, timeouts, rollbacks, dropped connections, and reuse after reset.

Note: this example uses `SET LOCAL`, so values expire when Transaction A ends. To test leakage caused by session-level `SET`, run a dedicated test on an isolated connection and verify the pool resets state before lending it to the next borrower.

## 15. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Thinking releasing a connection closes the session | Session state can still persist in the pool. | Treat release as returning a backend to the pool; run cleanup/reset. |
| Using session `SET` for request-specific values | Later requests can inherit stale settings. | Use `SET LOCAL` inside transactions or explicit resets. |
| Starting a transaction then calling an HTTP API | Holds connections, snapshots, and locks during network waits. | Commit before side effects or use an outbox. |
| Failing to roll back on exceptions | Connection can stay in an aborted transaction state. | Use transaction contexts and roll back in cleanup. |
| Using transaction pooling with cross-transaction temp tables | Next backend may lack the temp table. | Keep operations within one transaction or redesign. |
| Using session advisory locks through a transaction pooler | Locks remain on a backend reused for another client. | Use transaction advisory locks if appropriate. |
| Using `SET ROLE` and forgetting to reset | Next request can run under an unexpected role. | Use `SET LOCAL ROLE` or controlled resets. |
| Thinking `SELECT 1` proves a connection is clean | Connection can still hold roles, temp tables, or locks. | Separate liveness validation from state cleanup. |
| Retrying every connection error | Can repeat already-committed operations. | Classify errors and use idempotency/reconciliation. |
| Setting oversized pools on every replica | Total backends overwhelm database capacity. | Budget connections system-wide and benchmark load. |
| Failing to monitor pending acquisitions | Pool wait timeouts are misdiagnosed as slow queries. | Track pool wait times and DB query times separately. |
| Enabling `idle_session_timeout` without checking pools | Server may close connections held idle by pools. | Align timeouts or disable per policy. |
| Using backend PID as a request ID | Backend PID can change between transactions via a pooler. | Use application-generated request/correlation IDs. |

## 16. Self-Check Exercises

### Question 1. Logical connections and sessions

Two different requests are granted the exact same physical connection by a pool. Are they using the same database session?

**Answer:** Yes. A request is a logical application unit; the physical connection holds a database session and can span many requests.

### Question 2. SET and SET LOCAL

In PostgreSQL, Request A executes `SET TIME ZONE 'Asia/Ho_Chi_Minh'` and then `COMMIT`. Request B borrows the same session. Does the timezone revert to UTC automatically?

**Answer:** No. `SET` modifies session state. To scope within a transaction, use `SET LOCAL` after `BEGIN` or have the pool reset sessions to baseline.

### Question 3. Failed transactions

A statement fails inside a PostgreSQL transaction. The application catches the exception and returns the connection to the pool without rolling back. What can happen?

**Answer:** The transaction is in an aborted state; subsequent statements are rejected until rollback. The pool may have to discard the connection, or the next request will fail if cleanup is missing.

### Question 4. Transaction pooling

Why should you not create a temp table in Transaction A and use it in Transaction B when PgBouncer runs in transaction pooling mode?

**Answer:** Transaction B may be assigned a different server backend where the temp table does not exist. Session-persistent temp tables violate backend-switching semantics.

### Question 5. Session advisory locks

An application calls `pg_advisory_lock()` and releases the connection back to the pool. Why is this risky?

**Answer:** Session advisory locks belong to the backend session until unlocked or the session ends. The backend continues holding the lock even after the logical client returns the connection.

### Question 6. Unacknowledged COMMIT

An application sends `COMMIT` and loses network connectivity before receiving a response. Can it conclude the transaction rolled back?

**Answer:** No. The server may have committed. Reconcile using an idempotency key or business state; never blindly retry write operations.

### Question 7. RESET ALL

Does `RESET ALL` clear temporary tables, advisory locks, and prepared statements?

**Answer:** No. `RESET ALL` resets runtime configuration parameters; `DISCARD ALL` clears broader session state and cannot run inside a transaction block.

### Question 8. Session pooling vs. transaction pooling

What is the core difference between the two modes?

**Answer:** Session pooling holds a server connection for the entire client session; transaction pooling holds a server connection only for one transaction and returns it to the pool afterward.

### Question 9. Pool saturation

An API times out waiting to acquire connections, yet the database shows no slow queries. Where could the cause lie?

**Answer:** The pool has run out of idle connections; requests are waiting in the acquisition queue. Inspect connection borrow durations, long transactions, pending requests, and pool sizing.

### Question 10. Idle in transaction

A session remains `idle in transaction` for several minutes. Why investigate?

**Answer:** Open transactions can hold locks and stale snapshots, occupy pool connections, block vacuum, and delay other transactions.

### Question 11. SET LOCAL

Why is `SET LOCAL` safer than `SET` for tenant context needed only within one transaction?

**Answer:** `SET LOCAL` expires automatically when the transaction ends, reducing context leakage risk across connection pools. The backend must still set context from trusted sources and prevent users from injecting arbitrary SQL.

### Question 12. Pool size

An application has 6 replicas, each with a max pool of 20 connections. How many connections can the app pools open at most toward the pooler/database at configuration limit?

**Answer:** 6 × 20 = 120 client connections. Add workers, migrations, reporting, and administration; if a pooler sits in front, distinguish client connections from server backend connections.

## 17. Key Takeaways

1. A physical connection maintains a **stateful database session**; releasing to a pool does not mean closing the session.
2. **Session state** such as `SET`, `SET ROLE`, `search_path`, timezone, temp tables, prepared statements, and session advisory locks can persist across transactions.
3. **Transaction state** such as snapshots, row locks, uncommitted changes, and `SET LOCAL` ends on `COMMIT`/`ROLLBACK`.
4. Every transaction needs clear boundaries; roll back on error and never release connections in an aborted transaction state.
5. Session pooling, transaction pooling, and statement pooling have distinct semantics. Only use session-dependent features when your pool mode and pooler version support them.
6. Use `SET LOCAL` for transaction-scoped settings; reset session state per your driver/pooler contract. `RESET ALL` is not equivalent to `DISCARD ALL`.
7. Lost responses after `COMMIT` yield ambiguous outcomes; use idempotency keys and reconciliation instead of blind retries.
8. Pool sizes must be budgeted across all instances and workloads. Monitor active/idle/pending, acquisition wait, borrow duration, `idle in transaction`, and lock waits.
9. Short transactions, parameterized queries, explicit cleanup, and tests simulating two requests reusing the same backend prevent state leakage.

## 18. Official References

1. [PostgreSQL – SET](https://www.postgresql.org/docs/current/sql-set.html): session and transaction scopes of `SET`/`SET LOCAL`.
2. [PostgreSQL – SET TRANSACTION](https://www.postgresql.org/docs/current/sql-set-transaction.html): isolation levels, read-only, and transaction properties.
3. [PostgreSQL – DISCARD](https://www.postgresql.org/docs/current/sql-discard.html): resetting session state and `DISCARD ALL` restrictions.
4. [PostgreSQL – Client Connection Defaults](https://www.postgresql.org/docs/current/runtime-config-client.html): timezone, statement/lock timeouts, and idle session/transaction timeouts.
5. [PostgreSQL – Monitoring Statistics](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity` and session details.
6. [PgBouncer – Features](https://www.pgbouncer.org/features.html): feature differences across session, transaction, and statement pooling.
7. [PgBouncer – Configuration](https://www.pgbouncer.org/config.html): pool modes, reset queries, and prepared statement configuration.
