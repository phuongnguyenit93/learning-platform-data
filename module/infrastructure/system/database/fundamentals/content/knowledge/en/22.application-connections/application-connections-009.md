# Connection, Constraint, and Transaction Errors: Classifying to Handle Correctly

A ticketing application runs smoothly until users start seeing three different errors: sometimes "unable to connect to database," sometimes "email is already in use," and sometimes "transaction canceled, please try again." If the application lumps them all into one generic error and retries blindly, the system can amplify load, create duplicate records, or repeat an already-committed transaction. Conversely, returning raw DBMS messages directly to users can leak table names, constraint names, and internal architecture.

To handle failures properly, first determine **which layer failed, how far the DBMS progressed, and what state the transaction is in**. Connection setup failures, constraint violations, and transaction concurrency errors have entirely different causes and fixes. Some require fixing user input; some require rolling back and retrying the entire transaction; some require opening a fresh connection; and some have ambiguous outcomes requiring a status lookup by request ID.

This lesson belongs to the **Application Connections** chapter of module `DATABASE_FUNDAMENTALS`. We classify errors from network, driver, and connection pool layers down to SQL constraints and transactions, read SQLSTATE/vendor codes, design retry policies, map errors to safe application responses, and test common failure scenarios.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish connection setup errors, mid-connection errors, pool errors, and SQL execution errors.
- Identify authentication, TLS, DNS, timeout, connection refused, and database overload failures.
- Distinguish `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, `CHECK`, and other constraint violations.
- Explain why constraint violations usually require business handling rather than automatic retries.
- Classify transaction errors such as deadlocks, serialization failures, lock timeouts, and invalid transaction states.
- Explain connection loss during `COMMIT` and why the outcome can be ambiguous.
- Use SQLSTATE, vendor error codes, and constraint names for structured error classification.
- Determine when to retry a statement, when to retry an entire transaction, and when to stop.
- Manage connection pools, rollbacks, session resets, and evicting broken connections.
- Map database errors to safe, observable, and testable API responses.

## 2. Map of Error Layers

An application request passes through multiple layers before data is read or written:

```mermaid
flowchart TD
    A["HTTP request / application"] --> B["Repository / ORM / SQL client"]
    B --> C["Connection pool"]
    C --> D["Driver / protocol"]
    D --> E["DNS / network / TLS"]
    E --> F["Database listener / server"]
    F --> G["Parser / permission / optimizer"]
    G --> H["Transaction / locks"]
    H --> I["Constraints / storage engine"]
    I --> J["Commit / response"]
    B -.-> X["Application validation / business rules"]
    C -.-> Y["Pool capacity / connection lifecycle"]
    H -.-> Z["Deadlock / serialization / timeout"]
```

Errors can occur at any layer:

| Layer | Examples | First question to ask |
|---|---|---|
| Application | Invalid parameters, type mapping bug | Was the request valid? |
| Connection pool | No available connections | Is there a leak or undersized pool? |
| Driver/protocol | Connection reset, protocol error | Is the connection still healthy? |
| Network/TLS/DNS | Timeout, certificate error | Can we reach the right host/port and verify TLS? |
| Database listener | Connection refused, too many connections | Is the server accepting connections? |
| Authentication/authorization | Wrong password, missing privilege | Are identity and permissions correct? |
| Constraint | `UNIQUE`/`FK`/`CHECK` violation | Did data violate business/schema rules? |
| Transaction/concurrency | Deadlock, serialization failure | Did the transaction roll back or what state is it in? |
| Commit/response | Lost ACK after `COMMIT` | Did the server commit? |

**A single error message string is rarely enough to pinpoint the layer.** Inspect exception types, SQLSTATE, vendor codes, constraint names, connection state, and transaction state, and correlate logs across both the application and DBMS.

## 3. Distinguishing Four Timings of Connection Errors

### 3.1. Errors before a connection is established

The application has not yet opened a session with the DBMS. Examples:

- Hostname cannot be resolved.
- TCP connection fails to open.
- Port is not listening or firewall rejects traffic.
- TLS handshake fails.
- Invalid username/password.
- Database refuses additional connections.

In these cases, no SQL statement reached the DBMS. Retries only make sense if the root cause is transient and input configuration is valid.

### 3.2. Errors while acquiring a connection from the pool

The application has not sent any SQL because the pool could not supply a connection within its wait timeout.

Common causes:

- All connections are held by other requests.
- Code forgets to return connections to the pool.
- Open transactions held too long.
- Slow queries tying up connections.
- Pool cap set too low for concurrency.
- Database connection limits preventing pool expansion.

This is a resource bottleneck at the application/pool layer. Immediate retries usually lengthen the queue further. Check pool metrics, connection leaks, hold durations, and DBMS load.

### 3.3. Errors while a SQL statement is executing

A connection was established and the SQL likely reached the server. Failures can come from query timeouts, statement cancellations, database shutdown/restart, network resets, server-terminated sessions, deadlocks, or I/O/resource exhaustion.

Here, determine whether execution started, whether the DBMS canceled only the statement or the whole transaction, and whether the session remains usable.

### 3.4. Errors after sending COMMIT

This is the case requiring the greatest care:

1. The application sends `COMMIT`.
2. The DBMS may have committed the transaction.
3. The network drops before the application receives confirmation.
4. The driver reports a connection failure or timeout.

The application cannot conclude the transaction rolled back solely from the network error. This is an **ambiguous outcome**. Resending the operation as a brand-new action can create duplicate orders, double charges, or duplicate event records.

```mermaid
sequenceDiagram
    participant A as Application
    participant D as Database
    A->>D: BEGIN and write statements
    A->>D: COMMIT
    D->>D: Commit succeeds
    D--xA: Connection lost before ACK
    Note over A: App does not know if commit succeeded
    A->>D: Look up by operation_id / idempotency key
    D-->>A: Return stored state if present
```

The proper handling is using a stable operation ID/idempotency key to query existing state or replay under an idempotency contract. Never generate a fresh key simply because the previous response was lost.

## 4. Connection Errors: Classified by Cause

### 4.1. DNS and hostnames

Symptoms include host not found or resolution failure. Check:

- Is the hostname in the connection string accurate?
- Does the DNS record exist and point to the current endpoint?
- Is the container/VM using the right resolver?
- Is there a transient DNS outage or split-horizon DNS mismatch?
- Is the application caching stale IP addresses too long?

If the hostname is misconfigured, retries will not help. If the DNS resolver had a transient blip, bounded retries with backoff may recover.

### 4.2. Connection refused

The server or listener actively rejected TCP connection attempts. Causes include DBMS stopped, wrong port, listener not bound to that interface, active firewall rejection, or wrong endpoint.

Check service status, listener configuration, port, security groups/firewalls, and routes. Never retry infinitely against a shut-down server.

### 4.3. Connection timeout

Timeouts can occur when TCP fails to establish in time, TLS handshakes stall, pools wait too long, servers accept connections slowly, queries exceed statement limits, or clients wait indefinitely for a `COMMIT` acknowledgment.

Never lump these together as one "database timeout." Record clearly whether the timeout occurred at **pool acquisition, connect, TLS, read, statement, or transaction/commit**. Each has different causes and fixes.

### 4.4. Authentication and authorization

Invalid passwords, locked users, expired tokens, or mismatched auth methods are generally not transient errors.

- Do not hammer retries with a wrong password.
- Never log passwords, access tokens, or connection strings containing secrets.
- Check secret rotation timing and whether the app picked up new credentials.
- Distinguish login failure from connecting successfully and lacking `SELECT`/`INSERT`/`EXECUTE` privileges.
- Run applications with least-privilege database accounts.

Missing permission errors normally require fixing roles/grants or deployment configuration, not retrying SQL statements.

### 4.5. TLS and certificates

Common issues:

- Expired certificates.
- Hostname mismatch against SAN/CN.
- Untrusted CA.
- Incompatible TLS protocol version or cipher suite.
- Skewed system clocks failing certificate validity windows.

Never disable certificate checks to "fix" connection failures in production. Repair the trust chain, hostname, certificate, and TLS settings. Static configuration errors do not heal on retry.

### 4.6. Database overloaded or at connection limit

The server may reject new sessions because connection slots are full, resources are exhausted, or the server is starting up/shutting down.

Inspect total vs. active/idle connections, per-instance pool sizes, instance and worker counts, DBMS/proxy limits, long-holding transactions/queries, CPU/memory/I/O, and queues.

If an application runs 20 instances each with a 50-connection pool, theoretical demand reaches 1,000 connections. Size pools against system-wide limits, not per-process isolation.

## 5. Connection Pools and Connection Lifecycle

### 5.1. How do pools help?

A connection pool holds reusable connections, avoiding TCP/TLS and authentication overhead per request.

A connection typically flows through:

1. Pool creates or validates a connection.
2. Request borrows the connection.
3. Application runs statements/transactions.
4. Application commits or rolls back.
5. Session resets per policy.
6. Connection returns to the pool or is evicted if unsafe.

### 5.2. Never return a connection with an open transaction

If code throws an exception without rolling back/closing the transaction properly, the connection can return to the pool in an invalid state. The next request borrowing that connection hits confusing errors.

Use resource-management constructs equivalent to `try/finally` or context managers:

```text
borrow connection
try:
    begin transaction
    execute statements
    commit
catch error:
    rollback if transaction is active
    classify and rethrow
finally:
    reset session if required
    return healthy connection to pool
    discard connection if broken
```

This is pseudocode, not language-specific syntax. Drivers/pools may roll back or evict automatically on close, yet applications must verify the exact contract.

### 5.3. Dead connections must not be reused

A connection can be closed server-side by idle timeouts, restarts, network blips, or failovers. Pools need appropriate validation/lifetime limits and must discard broken connections when drivers report dead sessions.

Do not check only whether the local client socket appears open and assume the database session is healthy. Use lightweight pings, validation queries, or built-in driver/pool health checks.

### 5.4. Set separate timeouts per stage

| Timeout | What does it limit? | What to inspect on expiration |
|---|---|---|
| Pool acquisition | Time waiting to borrow a connection | Pool exhaustion, leaks, concurrency. |
| Connect | Network connection setup | DNS, routes, listener, firewalls. |
| TLS handshake | Encryption negotiation | Certificates, CAs, ciphers, network. |
| Login/authentication | Completing login | Secrets, user status, auth provider. |
| Statement/query | Single SQL execution time | Plans, locks, load, statement cancellation. |
| Transaction | Allowed lifetime of an open transaction | Overly long transactions, locks, snapshots. |
| Socket/read | Waiting for data from server | Slow server, network, or ambiguous outcomes. |

One outer API timeout does not replace layered timeouts. If pool wait is 5s, connect is 5s, and query is 30s, a request can overrun its overall deadline unless deadlines/cancellations propagate across layers.

## 6. What Are Constraints and Why Does the DBMS Raise Errors?

Constraints are rules enforced by the DBMS to protect data validity, ensuring multiple applications and transactions obey one shared source of truth.

Example:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    age INTEGER CHECK (age >= 0)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

When data violates a constraint, the DBMS rejects the operation. This is normally **intentional protection of data integrity**, not an infrastructure failure.

### 6.1. PRIMARY KEY and UNIQUE

- `PRIMARY KEY` uniquely identifies each row and forbids `NULL`.
- `UNIQUE` prevents duplicate values according to DBMS rules and indexes/constraints.
- `NULL` behavior inside `UNIQUE` differs across DBMSs and settings.

For example, an email is already registered. If a user submits an existing email, that is a business conflict. Retrying the same `INSERT` will never make the email unique.

### 6.2. FOREIGN KEY

Foreign keys guarantee referenced values point to valid parent rows per constraint rules.

Common violations:

- Creating an order with a non-existent `customer_id`.
- Deleting a customer still referenced by orders.
- Updating a parent key while child rows reference it.
- Concurrent transactions deleting/updating the parent while another inserts a child.

These indicate bad input, wrong operation ordering, race conditions, or data lifecycle flaws. Do not automatically retry every FK violation.

### 6.3. NOT NULL

Mandatory columns cannot accept `NULL`. Violations indicate missing required fields in the app, broken ORM mappings, defaults not applying as expected, schema/code migration drift, or triggers/write logic generating `NULL`.

Fix mappings or input data; retrying verbatim rarely helps.

### 6.4. CHECK

`CHECK` constrains values via an expression, such as positive quantities or allowed status values. Failures indicate validation gaps, business rule violations, or mapping bugs.

Note: `CHECK` behavior with `NULL` depends on SQL three-valued logic and the DBMS. To forbid `NULL`, add `NOT NULL` explicitly instead of assuming `CHECK` prohibits it.

### 6.5. Exclusion and specialized constraints

Some DBMSs support advanced constraints—for example PostgreSQL exclusion constraints to prevent overlapping time intervals. Other engines use unique indexes, triggers, or equivalent mechanisms.

Always inspect the constraint name and rule type. Not every integrity error is a duplicate key.

## 7. Classifying Constraint Violations into Business Outcomes

### 7.1. UNIQUE conflicts can arise from several cases

Suppose an email uniqueness error occurs:

- User entered an already-registered email: return an appropriate business error.
- Two concurrent registration requests for the same email: one wins, the other gets a unique conflict.
- Retry of an already-committed request whose response was lost: an idempotency key returns the stored prior result.
- Bug generating duplicate IDs: fix ID generation logic.

Never look at "duplicate key" blindly and always return "email already exists." Identify the exact constraint, operation, and data scope.

### 7.2. Upsert is not a universal fix for conflicts

Some DBMSs offer upserts like `INSERT ON CONFLICT` or `INSERT ON DUPLICATE KEY UPDATE`. They are useful when business semantics explicitly allow creating or updating on collision.

Never use upserts to hide data bugs. If a unique conflict triggers on a different column than intended, updating the wrong row corrupts data or leaks information.

### 7.3. FK conflicts can map to 404, 409, or internal errors

If a user references a missing parent object, the API may return Not Found or a validation error. If deleting an object is blocked because dependents exist, return Conflict per API contract. If the app verified the parent existed yet FK failed due to a race, re-evaluate business logic or return an appropriate conflict.

Never map DBMS error codes mechanically to HTTP codes; consider operation semantics and the API contract.

### 7.4. Never leak schema details in error messages

Public responses should state only what callers need: "This email is already registered" or "Cannot delete record while referenced." Never return raw table names, constraint names, SQL text, connection strings, or stack traces.

Internal logs can record error codes and constraint names securely for diagnostics, while omitting sensitive user data.

## 8. Transaction Errors: Failures Inside Transactions

### 8.1. Deadlocks

A deadlock occurs when transactions hold locks and wait on each other's locks in a cycle.

```mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant T2 as Transaction 2
    participant DB as Database
    T1->>DB: Lock row A
    T2->>DB: Lock row B
    T1->>DB: Wait for lock on row B
    T2->>DB: Wait for lock on row A
    DB->>DB: Detect deadlock cycle
    DB-->>T2: Pick deadlock victim and roll back
    T1->>DB: Proceed once lock is released
```

The DBMS normally detects the cycle and aborts one transaction to break the deadlock. The application must handle the victim transaction according to its error code.

Reducing deadlocks:

- Acquire locks in a consistent order across all code paths.
- Keep transactions short.
- Maintain proper indexes to avoid overly broad lock ranges.
- Never call external APIs or wait on users inside transactions.
- Update rows in deterministic order.
- Reduce contention where feasible.

Deadlocks are retryable, but normally require retrying the **entire transaction** inside a fresh transaction.

### 8.2. Serialization failures

Under `Serializable` isolation, the DBMS may abort a transaction when concurrent execution cannot be reconciled with any valid serial schedule.

This does not indicate corrupted data—it is how the DBMS preserves correctness upon detecting serialization conflicts.

Applications should:

1. Close/roll back the failed transaction per driver/DBMS rules.
2. Start a fresh transaction.
3. Re-read current data and preconditions.
4. Re-execute the entire logic.
5. Bound retry attempts and total duration.

Never rerun only the final `UPDATE`, because earlier decisions relied on a stale snapshot.

### 8.3. Lock wait timeouts

A transaction may wait for a lock longer than permitted. Unlike a deadlock, there may be no cycle—just another transaction holding a lock too long.

Post-timeout behavior varies by DBMS and settings:

- Some engines roll back only the timed-out statement.
- Some engines abort or roll back the entire transaction depending on error type/configuration.
- The session may remain open, requiring inspection of transaction state.

Do not assume lock timeouts carry identical effects as deadlocks. Read DBMS/driver documentation, explicitly roll back or finish the transaction, and only then reuse the connection.

### 8.4. Statement timeouts and cancellations

Query timeouts cause drivers to request statement cancellation. The DBMS stops the statement, yet remaining transaction state depends on the engine.

For example, in PostgreSQL, after a SQL error inside a transaction, the transaction stays in an aborted state until `ROLLBACK` or `ROLLBACK TO SAVEPOINT`. In other engines, only the statement may roll back while the transaction stays open.

A timeout also does not prove the statement had zero side effects across every engine; understand execution boundaries and commit state.

### 8.5. Invalid transaction states

Scenarios:

- Calling `COMMIT` after a transaction already rolled back.
- Reusing a connection stuck in a failed/aborted transaction.
- Returning a connection to the pool without closing an open transaction.
- Nesting transactions in ways unsupported by the driver.
- Using a savepoint after the transaction ended.
- Executing a statement on a different connection than the one that ran `BEGIN`.

These are control-flow or resource-management bugs. Retries will not fix bugs if code keeps reusing invalid state.

## 9. SQLSTATE: Structured Error Classification

SQLSTATE is a standard five-character alphanumeric code. Many DBMSs and drivers expose both SQLSTATE and vendor-specific error codes.

Useful classes:

| SQLSTATE class | Category | Interpretation |
|---|---|---|
| `08` | Connection Exception | Connection or session failure. |
| `22` | Data Exception | Invalid data/value, e.g., conversion errors. |
| `23` | Integrity Constraint Violation | Constraint violated. |
| `25` | Invalid Transaction State | Illegal transaction state. |
| `28` | Invalid Authorization Specification | Login authentication/authorization failure. |
| `40` | Transaction Rollback | Transaction rolled back, including deadlocks/serialization failures. |
| `42` | Syntax Error or Access Rule Violation | Statement-level syntax, missing object, or privilege error. |
| `53` | Insufficient Resources | Out of resources. |
| `55` | Object Not in Prerequisite State | Object/lock state conflicts. |
| `57` | Operator Intervention | Cancellations, shutdowns, or admin intervention. |

Classes are high-level groups; inspect exact subcodes and driver/DBMS docs. Not every error inside a class shares the same retry policy.

### 9.1. Common PostgreSQL SQLSTATE examples

| SQLSTATE | Common name | Suggested handling |
|---|---|---|
| `23505` | `unique_violation` | Identify constraint; handle business conflict or idempotency. |
| `23503` | `foreign_key_violation` | Check parent existence, operation order, and races. |
| `23502` | `not_null_violation` | Fix data/mapping. |
| `23514` | `check_violation` | Fix input or business logic. |
| `40001` | `serialization_failure` | Retry entire transaction in a new transaction. |
| `40P01` | `deadlock_detected` | Roll back and boundedly retry entire transaction. |
| `55P03` | `lock_not_available` | Follow lock/timeout policy; do not retry infinitely by default. |
| `57014` | `query_canceled` | Check timeout/cancellation and transaction state. |
| `08006` | `connection_failure` | Check timing; ambiguous outcome if around `COMMIT`. |
| `53300` | `too_many_connections` | Inspect pools and connection limits. |

This table is PostgreSQL-specific, not a universal mapping for every DBMS.

### 9.2. Use SQLSTATE and vendor codes together

Drivers may provide SQLSTATE, vendor error numbers, exception classes, constraint names, messages, and hints indicating whether the connection/session remains usable.

Build classifiers on structured fields. Avoid parsing message strings like `"duplicate entry"` because locales, versions, and drivers change wording.

## 10. DBMS Error Codes: Identification Examples

| DBMS | Example codes | Category | Notes |
|---|---|---|---|
| PostgreSQL | `23505`, `23503`, `40001`, `40P01` | Constraints, transactions | SQLSTATE is very useful for classification. |
| MySQL InnoDB | `1062`, `1452`, `1451`, `1205`, `1213` | Unique, FK, lock timeout, deadlock | Check both error number and driver SQLSTATE. |
| SQL Server | `2601`, `2627`, `547`, `1205` | Unique/index, FK/CHECK, deadlock | Combine error numbers with `XACT_STATE` to inspect transactions. |
| SQLite | `SQLITE_CONSTRAINT_UNIQUE`, `SQLITE_CONSTRAINT_FOREIGNKEY`, `SQLITE_BUSY`, `SQLITE_LOCKED` | Constraints, contention | Offers extended result codes; single writer at a time. |
| Oracle | `ORA-00001`, `ORA-02291`, `ORA-02292`, `ORA-02290`, `ORA-00060`, `ORA-08177` | Unique, FK, CHECK, deadlock, serialization | Inspect exact codes and affected statement/transaction scope. |

### 10.1. MySQL

- `1062` usually indicates a duplicate entry for a unique key.
- `1452` usually indicates a child row failing a foreign key check.
- `1451` usually indicates failing to delete/update a parent row referenced by children.
- `1213` is an InnoDB deadlock victim.
- `1205` is a lock wait timeout; rollback scope depends on settings like `innodb_rollback_on_timeout`.
- `2006`/`2013` relate to server gone away or lost connections; around `COMMIT`, treat outcomes as ambiguous.

### 10.2. SQL Server

- `2601`/`2627` usually indicate duplicate keys in unique indexes/constraints.
- `547` usually indicates constraint violations such as FK or `CHECK`.
- `1205` is a deadlock victim.
- Client/driver timeouts do not mean the DBMS automatically rolled back the transaction.
- Use `XACT_STATE()` and `@@TRANCOUNT` appropriately to check transaction state; `SET XACT_ABORT` alters whether certain errors abort the entire transaction.

### 10.3. SQLite

- `SQLITE_CONSTRAINT` includes extended codes for `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, `CHECK`, and `NOT NULL`.
- `SQLITE_BUSY` usually reflects lock/write-resource contention.
- `SQLITE_LOCKED` relates to other locking conflicts such as shared-cache/connection contexts.
- `busy_timeout` allows brief waits when a writer is busy, though SQLite still permits only one writer at a time.

### 10.4. Oracle

- `ORA-00001`: unique constraint/index violated.
- `ORA-02291`: parent key not found for foreign key.
- `ORA-02292`: child records found when deleting/updating parent.
- `ORA-02290`: check constraint violated.
- `ORA-00060`: deadlock detected; typically only the deadlocked statement rolls back.
- `ORA-08177`: cannot serialize access under Serializable isolation; application may need to retry the transaction.

Exact behavior varies by statement, transaction, and version. Never apply one blanket retry rule across all `ORA` errors.

## 11. Decision Matrix: Retry, Fix Data, or Stop?

| Error category | Example | Auto-retry? | Appropriate action |
|---|---|---|---|
| Persistent DNS/wrong host | Non-existent hostname | No | Fix configuration/DNS. |
| Transient network before sending SQL | Connection reset during connect | Possible | Backoff and try new connection within deadline. |
| Wrong authentication | Invalid password/username | No | Fix secrets, account, or auth config. |
| Invalid TLS certificate | Expired cert / hostname mismatch | No | Fix certificate/trust chain. |
| Pool acquisition timeout | Failed to borrow connection | No immediate retry | Check leaks, pool size, long queries/transactions. |
| DB overloaded / too many connections | Out of server connection slots | Conditional | Shed load, backoff, bound retries, address capacity. |
| `UNIQUE` conflict | Duplicate email/ID | Usually no | Return conflict or handle idempotency/upsert per contract. |
| FK violation | Missing parent / still referenced | Usually no | Fix input, operation order, or return conflict. |
| `NOT NULL`/`CHECK` | Missing field / invalid value | No | Validate and fix logic. |
| Deadlock | DBMS aborts transaction | Possible | Retry entire transaction. |
| Serialization failure | Non-serializable schedule | Possible | Retry entire transaction on fresh snapshot. |
| Lock timeout | Lock wait expired | Depends on DBMS/state | End transaction properly, then decide on retry. |
| Query timeout | Statement canceled or client stopped waiting | Depends on state | Verify transaction/session; do not assume unexecuted. |
| Connection lost around `COMMIT` | Lost commit ACK | No blind retry | Query status with same operation ID/idempotency key. |
| Syntax/permission error | Bad SQL, missing grant | No | Fix code or deployment privileges. |
| Storage/I/O failure | Disk or log write error | No infinite auto-retry | Alert operations, preserve state, follow runbook. |

## 12. Retrying at the Right Boundaries

### 12.1. Connection retries before sending commands

If connection setup fails before the DBMS receives a request, retrying on a fresh connection is valid for transient failures. Each attempt needs finite timeouts, exponential backoff and jitter, capped attempts and total deadline, no endless retries on bad passwords/certificates, and no creating a fresh pool per retry attempt.

### 12.2. Statement retry vs. transaction retry

Only retry an individual statement when the DBMS/driver confirms it failed cleanly without aborting the transaction, re-running it is safe, prior decisions and inputs remain valid, and no external side effects occurred.

For deadlocks or serialization failures, normally retry the entire transaction inside a new transaction. Even a final statement can depend on earlier reads that are now stale.

### 12.3. Transaction retries must restart from the beginning

```text
for attempt in 1..MAX_ATTEMPTS:
    begin a new transaction
    try:
        read current state
        validate business conditions
        perform all database changes
        write idempotency/outbox records if needed
        commit
        return success
    catch retryable_transaction_error:
        rollback or close failed transaction
        if deadline exhausted:
            return temporary failure
        wait with exponential backoff and jitter
        continue
    catch permanent_error:
        rollback if needed
        return mapped business/application error
```

This is pseudocode. Real code must distinguish pre-commit failures, mid-commit failures, and connection state. Keep the operation ID identical across all retry attempts.

### 12.4. Do not retry business errors as infrastructure errors

If order quantity exceeds stock, immediate retries do not create inventory. If an email already exists, retrying `INSERT` will not make it unique. If `CHECK` rejects a negative amount, retrying the same payload is pointless.

Applications can prompt users to correct inputs or submit a new business intent.

### 12.5. Bound retries to prevent retry storms

Use exponential backoff:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Add jitter:

\[
wait_n \sim Uniform(0, d_n)
\]

Enforce max attempts, deadlines, retry budgets, and cancellation. Avoid stacked retries across API, repository, ORM, and driver layers without counting total attempts. If three layers each retry 3 times, a single request can trigger far more executions than intended.

## 13. Handling Transactions and Connections After Errors

### 13.1. Always know what state the transaction is in

After any error, determine whether the transaction is still active, whether just the failed statement rolled back or the whole transaction rolled back, whether the session is failed/aborted, whether the connection remains healthy, and whether it can be reused or must be discarded.

Answers depend on the DBMS and driver. Never assume every exception closes a transaction or every connection remains usable.

### 13.2. Savepoints are only for recoverable statement-scope errors

```sql
BEGIN;

INSERT INTO import_batches(batch_id, status)
VALUES (9001, 'PROCESSING');

SAVEPOINT before_optional_row;

INSERT INTO optional_attributes(batch_id, attribute_name, attribute_value)
VALUES (9001, 'color', 'blue');

-- If this error is ignorable by business rules:
ROLLBACK TO SAVEPOINT before_optional_row;

UPDATE import_batches
SET status = 'COMPLETED'
WHERE batch_id = 9001;

COMMIT;
```

This example only applies when business rules allow skipping optional attributes and the DBMS/driver supports savepoints as expected. Never use savepoints to mask mandatory data errors or assume execution can continue after every type of transaction failure.

### 13.3. Rollback does not undo external side effects

If a transaction sent an email, charged a payment API, or published a message before rolling back, the database cannot recall those external actions. Use a transactional outbox and consumer idempotency to decouple external side effects from DBMS transactions.

### 13.4. When must a connection be evicted from the pool?

Discard a connection when the driver reports a lost session, protocol corruption, closed socket, or untrustworthy connection state. If the error was just a constraint violation and the session remains valid, the connection can stay usable after handling transaction state per DBMS rules.

Do not discard every connection just because an `INSERT` hit a `UNIQUE` conflict, and do not keep a dead connection merely because the app still holds an object reference.

## 14. Mapping Database Errors to API / Application Errors

### 14.1. Separate internal errors from external messages

```text
Database exception
    -> classify by SQLSTATE / vendor code / constraint
    -> determine transaction and connection state
    -> map to domain/application error
    -> return safe API response
    -> log structured diagnostic fields
```

Example responses:

| Scenario | Potentially suitable app response | Notes |
|---|---|---|
| Invalid/missing request field | `400` or `422` | Indicate which field needs fixing. |
| Email already exists | `409 Conflict` | Return only details allowed by privacy policy. |
| Referenced object missing | `404` or `422` | Follow API contract. |
| Cannot delete due to dependents | `409 Conflict` | Explain business precondition. |
| DB temporarily unavailable | `503 Service Unavailable` | May include `Retry-After` if appropriate. |
| Deadline / request timeout | `504 Gateway Timeout` or suitable app status | Write outcome may be ambiguous; client uses operation ID. |
| Code / schema / permission bug | `500 Internal Server Error` | Log and handle operationally; hide DBMS internals. |

HTTP codes are API contract decisions, not mandatory mappings from SQLSTATE.

### 14.2. Do not turn every error into 500

If a `UNIQUE` conflict is an expected registration outcome, return a clear conflict response. Missing required fields should be caught by validation before hitting SQL and return `400`/`422`. Still, app validation never replaces DBMS constraints because concurrent requests can race.

### 14.3. Never return raw database messages

Never expose to clients: SQL text and bind values, internal schema/table/constraint names, hostnames/IPs/ports and connection strings, stack traces or driver internals, or conflicting row data belonging to other users.

Messages should be helpful without exposing internal structure or someone else's data.

### 14.4. Use stable domain error codes

Domain error example:

```json
{
  "code": "EMAIL_ALREADY_REGISTERED",
  "message": "This email is already in use.",
  "request_id": "req-7f31"
}
```

Never expose raw vendor codes as a public contract. Keep SQLSTATE/vendor codes in internal logs and map them to stable domain codes.

## 15. Application Validation vs. DBMS Constraints

These two layers complement each other:

- **Application validation:** fast feedback, user-friendly errors, filters out invalid requests early.
- **Database constraints:** protect data against concurrency, bugs, admin scripts, and other writers.

Example of app checking whether an email exists:

```sql
SELECT 1
FROM customers
WHERE email = :email;
```

Running `INSERT` afterward still has a race:

1. Session A `SELECT`s and finds no email.
2. Session B `SELECT`s and also finds none.
3. Both run `INSERT`.
4. `UNIQUE` constraint lets only one session commit.

Therefore, never drop a `UNIQUE` constraint just because app validation exists. Applications must handle DBMS conflicts as normal outcomes under concurrency.

Similarly, pre-checking stock before decrementing is insufficient without atomic conditional updates or appropriate locks.

## 16. Distinguishing Expected Errors, Retryable Errors, and Operational Incidents

A resilient system has more than "success/failure." Categorize clearly:

| Group | Examples | Primary owner |
|---|---|---|
| Validation / business rejection | `CHECK`, unique conflict, out of stock | User / business flow |
| Transient infrastructure | Brief DNS glitch, DB restart, pre-SQL network reset | Retry policy and operations |
| Transaction concurrency | Deadlock, serialization failure | Transaction retry logic |
| Ambiguous outcome | Lost ACK around `COMMIT` | Idempotency / reconciliation |
| Configuration / permanent | Bad password, expired cert, schema mismatch | DevOps / DBA / developer |
| Resource exhaustion | Pool exhausted, connection limit, disk full | Operations and capacity design |
| Programming defect | Wrong transaction scope, bad SQL, broken mapping | Developer |
| Data integrity incident | Disabled constraints or out-of-spec persisted data | DBA / data owner and incident process |

Proper classification routes alerts to the right team and prevents retries from worsening incidents.

## 17. Observability and Structured Error Logging

### 17.1. Recommended log fields

- Request/correlation ID.
- Service name, endpoint, and operation.
- DBMS/driver version or connection pool name.
- Exception class/type.
- SQLSTATE and vendor error code.
- Constraint name if available and permitted.
- Transaction attempt number.
- Pool acquisition, connect, query, and commit durations.
- Transaction/connection state if exposed by driver.
- Affected row count.
- Retry outcomes: attempt, delay, success/failure.
- Operation ID / idempotency key in protected form.

### 17.2. Metrics to monitor

- Connection pool active/idle/pending and acquisition timeouts.
- Connection creation failures, auth failures, and TLS errors.
- Query/statement timeouts by type.
- Deadlocks, serialization failures, and lock wait timeouts.
- Constraint violations broken down by constraint type.
- Transaction durations and unclosed transactions.
- Retry rates, retry success rates, and retry budget exhaustions.
- Ambiguous commit counts and operations needing reconciliation.
- Database connection counts, CPU, I/O, memory, and replication lag.

A spike in unique conflicts might reflect changed user behavior or a retry bug; rising pool timeouts might indicate slow queries or leaks. Attach endpoint/operation tags to metrics to isolate causes.

### 17.3. Never log sensitive data

Never log passwords, tokens, full connection strings, card numbers, auth credentials, or full payloads containing PII. For SQL, avoid logging sensitive bind values. Use request IDs and operation IDs to correlate events without copying personal data.

## 18. Example Registration and Order Creation Flows

### 18.1. Account registration

Flow:

1. Validate email format and password rules in the application.
2. Attempt `INSERT`.
3. If a unique conflict matches the email constraint, return a domain error.
4. If a connection error happens before `INSERT` is sent, reconnect per policy.
5. If connection drops around `COMMIT`, look up via the registration operation ID or idempotency identifier.
6. On deadlock/serialization failure, retry the entire transaction when appropriate.

Never run `SELECT` first and assume duplicates cannot happen; the `UNIQUE` constraint is the final arbiter.

### 18.2. Creating an order and decrementing inventory

```sql
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND :quantity > 0
  AND available >= :quantity;

-- Application must confirm exactly one row was updated.
-- If zero rows: roll back and return appropriate business outcome.

INSERT INTO orders (
    order_id, customer_id, status
)
VALUES (
    :order_id, :customer_id, 'PENDING_PAYMENT'
);

INSERT INTO order_items (
    order_id, product_id, quantity
)
VALUES (
    :order_id, :product_id, :quantity
);

COMMIT;
```

If the DBMS reports a deadlock/serialization failure and rolls back the transaction, rerun the whole logic in a fresh transaction, re-reading inventory and conditions. If connectivity drops at `COMMIT`, query status using the same order operation ID/idempotency key. Never mint a new order ID/key for the same intent just because of a timeout.

### 18.3. Recording errors by category

- Insufficient stock: business rejection, do not retry repeatedly.
- Missing FK customer: verify input/concurrency, do not retry blindly.
- `UNIQUE` order operation ID: may be a duplicate request; compare fingerprint and replay stored result if idempotency contract permits.
- Deadlock: bounded full-transaction retry.
- Database unreachable before sending SQL: reconnect with backoff.
- Lost commit ACK: ambiguous outcome, reconcile by operation ID.

## 19. Checklist for Handling Production Database Errors

When alerted or catching an exception:

1. Identify the affected request, endpoint, and operation.
2. Determine whether failure occurred at pool, connect, TLS, login, query, transaction, or commit.
3. Capture SQLSTATE, vendor code, exception type, and constraint name.
4. Determine whether the statement reached the DBMS.
5. Check whether the connection remains healthy.
6. Check whether the transaction is active, aborted, or finished.
7. Classify as permanent, business, transient, concurrency, or ambiguous.
8. Retry only if both the error class and transaction state allow it.
9. Retry the entire transaction when required for concurrency conflicts.
10. Reuse the exact same operation ID/idempotency key on ambiguous outcomes.
11. Roll back/reset or discard broken connections before returning to the pool.
12. Map errors to safe client responses.
13. Log metrics/fields without exposing secrets or unnecessary PII.
14. Watch for correlations with load, deploys, DBMS restarts, or schema changes.
15. Escalate immediately via incident/data-integrity procedures if data loss or disabled constraints appear.

## 20. Scenario Exercises

**Scenario 1 — Wrong database password.** An application gets authentication failures and retries 20 times per second. How should it behave?

**Hint:** This is normally a configuration/credential error, not transient. Stop tight retries, inspect secret rotation, account status, and grants; never log the password.

**Scenario 2 — Pool acquisition timeout.** The database is up, yet requests fail to borrow connections. Did the DBMS reject connections?

**Hint:** Not necessarily. The pool may be out of available connections due to leaks, long transactions/queries, or small pool sizing. Inspect pool metrics and hold times before adding retries.

**Scenario 3 — Brief DNS glitch.** The database hostname fails to resolve briefly. When does retrying help?

**Hint:** If the configured hostname is accurate and the resolver had a transient glitch, retries with backoff/jitter can recover. If the hostname is permanently wrong, fix configuration.

**Scenario 4 — Expired TLS certificate.** Connection fails due to an expired certificate. Should verification be turned off?

**Hint:** No. Fix the certificate, CA chain, hostname, and system clock. Retries cannot fix static config defects.

**Scenario 5 — Duplicate email.** Two users register the same email nearly simultaneously. Both ran `SELECT` and found nothing. Why does one `INSERT` still fail?

**Hint:** Both checked before either committed. The `UNIQUE` constraint arbitrates concurrency; the app must handle the conflict as a business outcome.

**Scenario 6 — Foreign key.** Creating an order with a non-existent `customer_id`. Should the app retry after 100 ms?

**Hint:** Not by default. Verify the customer ID and business state. Only retry if a specific transient race is identified and logic re-reads state.

**Scenario 7 — CHECK constraint.** An API sends `quantity = -2` and the DBMS returns a check violation. Which error group is this?

**Hint:** Validation/business data error. Return an invalid-input error; do not retry the same payload.

**Scenario 8 — Deadlock.** PostgreSQL returns SQLSTATE `40P01` after two transactions lock rows in opposite orders. Should the app rerun only the final `UPDATE` or the whole transaction?

**Hint:** Retry the entire transaction in a fresh transaction, re-reading data and preconditions. Also standardize lock ordering to reduce deadlocks.

**Scenario 9 — Serialization failure.** A `Serializable` transaction hits SQLSTATE `40001`. Does this mean data was corrupted?

**Hint:** No. The DBMS rejected a schedule that could not be serialized. Roll back and retry the entire logic in a fresh transaction if policy permits.

**Scenario 10 — Lock timeout.** MySQL returns `1205`. Can you assume the whole transaction rolled back like deadlock `1213`?

**Hint:** No. InnoDB may roll back only the statement on lock wait timeout unless configuration changes that behavior. Check transaction state and terminate properly before reusing the connection.

**Scenario 11 — Disconnected during COMMIT.** Driver reports connection failure right after sending `COMMIT`. Should the client send a new request with a new idempotency key?

**Hint:** No. The transaction may have committed. Query status or retry with the same operation ID/key so effects do not apply twice.

**Scenario 12 — Aborted transaction.** PostgreSQL throws an error on an `INSERT`, and the app runs a `SELECT` on the same transaction and gets a transaction-aborted error. Why?

**Hint:** PostgreSQL marks the transaction as failed/aborted after an error; run `ROLLBACK` or `ROLLBACK TO SAVEPOINT` before continuing.

**Scenario 13 — Connection returned to pool un-rolled-back.** Request A fails mid-transaction and returns the connection to the pool. Request B borrows it and sees broken state. Where is the fix?

**Hint:** Manage transactions inside `try/finally`, roll back/reset sessions, and discard broken connections before returning to the pool. Never leak open transactions across requests.

**Scenario 14 — Query timeout.** An API times out after 2 seconds while the DBMS may still be running the query. Should the app immediately resend the same write statement?

**Hint:** Not before checking cancellation and transaction state. If execution might have completed, use an operation ID/idempotency key and inspect status; propagate timeouts/cancellations across layers.

**Scenario 15 — Exposed constraint name.** An API returns raw `duplicate key violates constraint customers_email_key`. What is the risk?

**Hint:** Leaks internal schema/constraint names and internals. Internal logs can retain diagnostics; clients should receive a safe domain error like `EMAIL_ALREADY_REGISTERED` per policy.

**Scenario 16 — DB out of connections.** Multiple app instances each run oversized pools, and the DB reports `too many connections`. Should you simply raise `max_connections`?

**Hint:** Not right away. Sum pools across all instances, inspect leaks and long queries/transactions, and evaluate poolers, concurrency caps, and server resources before raising limits.

**Scenario 17 — UNIQUE conflict on another constraint.** Code catches all unique violations and returns the previous order result. A unique constraint on SKU also tripped. Where is the design bug?

**Hint:** The app failed to check which constraint/scope violated. Only conflicts on the idempotency key indicate a replay; duplicate SKUs are a distinct data/business error.

**Scenario 18 — Stacked retries.** API retries 3 times, repository retries 3 times, and driver retries 3 times. Why is this dangerous?

**Hint:** Attempts multiply across layers, causing retry storms and heavy load. Enforce one retry policy with clear ownership, deadlines, and budgets across layers.

## Summary

**Connection, constraint, and transaction errors must be classified by root cause and actual DBMS state.** DNS/TLS/auth/pool issues normally require config or resource fixes; `UNIQUE`/`FK`/`NOT NULL`/`CHECK` usually enforce data rules; deadlocks and serialization failures may need full-transaction retries; lost connectivity around `COMMIT` is an ambiguous outcome requiring idempotency and reconciliation.

Use SQLSTATE, vendor codes, exception types, and constraint names for structured classification. After errors, verify transaction and connection state before reusing pooled connections. Only retry identified transient or concurrency errors using backoff/jitter, attempt caps, and deadlines. Never blindly retry business errors, auth errors, or ambiguous commit outcomes.

When applications map DBMS errors into clear domain errors, log diagnostic context without leaking sensitive data, and test concurrency/disconnect scenarios, error handling becomes predictable. **Classifying accurately before acting** prevents duplicate data, leaked transactions, retry storms, and misleading user messages.
