# Distinguishing Transient Errors from Errors That Cannot Be Resolved by Retrying

## Learning Objectives

After this lesson, learners can:

1. Distinguish **transient errors**, **non-transient errors** that cannot be fixed by retrying the same request, and **unknown operation outcomes**.
2. Read error context and PostgreSQL `SQLSTATE` codes via `SQLException` in Java to decide whether to stop, retry, or reconcile.
3. Explain why `40001` and `40P01` usually require **retrying the entire transaction**, whereas data, schema, and permission errors usually require fixing the root cause.
4. Design retries with attempt limits, time limits, exponential backoff, jitter, and cancellation support.
5. Use idempotency keys and `UNIQUE` constraints to handle cases safely when the client does not know whether a transaction committed.
6. Combine error classification with transaction, connection pool, API, and monitoring design.

This lesson belongs to the **Errors and Retries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module focuses on durable storage in Java applications: data modeling, schemas, queries, indexes, transactions, isolation levels, concurrency control, connection error handling, schema evolution, security, backups, and performance tuning. Retries are only right when they both improve resilience and preserve the **data invariants** required by the business.

## 1. Why Shouldn't Every Error Be Retried?

Consider an order-creation API. After sending SQL, Java receives a `SQLException`. There are at least three possibilities:

- Two transactions hit a **deadlock**; PostgreSQL aborted one transaction to break the wait cycle. The transaction can succeed on a subsequent attempt if re-run safely.
- The SQL statement violated `CHECK (quantity > 0)` because `quantity = -3`. Re-running 100 times with the same data will not fix the error.
- The database committed the order, but the connection dropped right as the response was sent. Java sees an exception, yet **does not know whether the order was saved**. Creating the order again with a new key can cause duplicate writes.

It is crucial to separate **the transience of the error cause** from **the safety of repeating the operation**.

| Category | Examples | Handling Strategy |
| --- | --- | --- |
| Transient errors | Deadlock, transaction conflict, failover, brief resource exhaustion | Conditional retry, backoff, attempt and time limits |
| Errors not resolved by retrying | Invalid SQL, missing permissions, constraint violations, invalid format | Fix code, schema, permissions, data, or business rules |
| Indeterminate state | Client lost response after `COMMIT` or after an auto-committed write | Reconcile by business identifier/idempotency key before deciding next step |

An error with a transient cause **does not mean** every operation is safe to retry. For example, losing network connectivity while calling a payment gateway is a transient network failure, but the payment request may already have succeeded; repeating the request without deduplication is dangerous.

## 2. Transaction Boundaries Determine Handling

Suppose a business flow executes:

~~~text
A. Acquire Connection from DataSource
B. Begin transaction
C. Conditionally deduct inventory
D. Create order
E. COMMIT
F. Return result to HTTP client
~~~

Where the failure happens directly affects what a retry means:

| Error at Step | What Can Be Asserted | Next Decision |
| --- | --- | --- |
| A, failed to borrow a connection | This operation branch has not used a connection to send SQL | Can wait and try borrowing again, if budget remains |
| B–D, DB reports a SQL error and transaction has not committed | Changes inside the transaction can be rolled back | Roll back; classify the cause and retry only if safe |
| B–D, socket lost while writing | Client cannot be sure of every step the server executed; autocommit changes the picture | Identify the transaction boundary; reconcile if commit is possible |
| E, lost `COMMIT` response | DB may have committed and only the response packet was lost | Do not infer rollback; look up via request key |
| F, API response lost after commit | DB already holds the result, though the client may call again | Same request key must map to the same business request |

In PostgreSQL, after a SQL error inside a transaction, the session typically enters a **transaction aborted** state. Subsequent SQL commands may return `25P02` until `ROLLBACK` or recovery via an appropriate savepoint. Retrying a statement directly inside a broken transaction will not resolve the issue.

For transactions with multiple reads and writes, underlying data may have changed by the time of a retry. Especially under `SERIALIZABLE`, a retry **must recompute business decisions from the beginning** in a new transaction, rather than re-executing only the final SQL statement.

## 3. Classification by PostgreSQL SQLSTATE

`SQLSTATE` is typically a five-character code. In JDBC, read it with `SQLException.getSQLState()`. The first two characters indicate the error class; certain codes have PostgreSQL-specific meanings.

The handling strategies in this table are **conditional guidelines for PostgreSQL**, not an automatic retry list applicable to every operation or DBMS:

| SQLSTATE / Class | Common Cause | Should It Be Retried? |
| --- | --- | --- |
| `40001` — serialization_failure | Transaction rejected to preserve serializability | Usually retry **entire transaction**, if safe |
| `40P01` — deadlock_detected | Lock wait cycle; DB aborted one transaction | Retry entire transaction with limits; review lock ordering |
| `55P03` — lock_not_available | Failed to acquire lock under NOWAIT or timeout | Can retry with backoff, or may need to reduce contention |
| `08xxx` — connection exception | Cannot connect, socket dropped | Can open a new connection; must evaluate **unknown write outcome** |
| `57P01` — admin_shutdown | DB is shutting down | Can reconnect after recovery; do not assume write did not occur |
| `57P03` — cannot_connect_now | DB temporarily not accepting connections | Retry after DB is ready, with limits |
| `53300` — too_many_connections | Out of connection slots | Shed load, inspect pool; aggressive retries are harmful |
| `53200` — out_of_memory | Database out of memory | Investigate capacity/query behavior; immediate retry may worsen it |
| `57014` — query_canceled | SQL canceled due to timeout, cancel command, or other cause | Find the cause; do not retry by default |
| `25P02` — in_failed_sql_transaction | Current transaction already failed | Roll back; resolve the preceding error |
| `23505` — unique_violation | Duplicate key, possibly an idempotency conflict | Inspect existing data/result; do not retry blindly |
| `23503` — foreign_key_violation | No valid referenced record | Fix data, operation ordering, or logic |
| `23502` — not_null_violation | Missing required field | Fix input/schema |
| `23514` — check_violation | CHECK constraint violated | Fix rules/input |
| `22xxx` — data exception | Invalid type, length, arithmetic, or data | Fix data or expression |
| `42xxx` — syntax/access rule | Bad SQL, missing column/table, certain permission errors | Fix query, schema, or permissions |
| `28xxx` — invalid authorization | Authentication failure | Fix credentials/configuration |
| `0A000` — feature_not_supported | Feature not supported by DB | Adjust design or version |

Some class codes have broad meanings. For example, `23505` could mean "email already registered" or "request key already processed": same error code, yet **completely different business responses**. An `08xxx` error can happen before sending SQL or after the DB has finished processing a write; the error code alone does not tell you whether commit occurred.

### 3.1. Retry the Entire Transaction on Serialization Failure or Deadlock

Consider a funds transfer operation:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT balance FROM accounts WHERE id = 101;

UPDATE accounts
SET balance = balance - 100
WHERE id = 101 AND balance >= 100;

UPDATE accounts
SET balance = balance + 100
WHERE id = 202;

COMMIT;
~~~

If PostgreSQL returns `40001`, the transaction must be re-executed from the **balance read and check** step inside a new transaction. Balances, transaction order, and business conditions may have changed. Re-running only the final UPDATE can produce logically wrong transactions or mismatches with earlier steps.

With `40P01`, PostgreSQL detects a deadlock and chooses a victim transaction. After rolling back, you can retry; simultaneously address the root cause by standardizing lock ordering and shortening transaction duration. If one transaction always locks A then B and the opposing one locks B then A, increasing retry counts is not a fundamental fix.

### 3.2. Constraint Violations Are Not a Retry Signal

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY
);

CREATE TABLE orders (
    id          BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    quantity    INTEGER NOT NULL CHECK (quantity > 0)
);
~~~

If you attempt to create an order referencing a non-existent `customer_id = 9001`, PostgreSQL reports a foreign key violation. Immediately repeating the INSERT in the same state usually helps nothing. If quantity is negative, the issue is data or business logic.

Even if a referenced record might be created **by another job in the future**, that does not mean every foreign key error should be retried. When waiting for dependent data is required, design explicit coordination via queues, dependencies, or transaction ordering instead of infinitely looping a failing SQL statement.

### 3.3. Design and Configuration Errors

~~~sql
-- Example with a column typo.
SELECT totla_amount FROM orders;
~~~

If the correct column is `total_amount`, retrying against the same schema will not fix the error. Likewise, wrong passwords, missing `GRANT`s, non-existent table names, or incompatible migrations generally require fixing configuration, code, or deployment order.

If an error only surfaces during a migration window, treat it as a **schema compatibility** issue to be handled intentionally; do not paper over it with infinite retries.

## 4. Timeouts and Connection Errors: Same Word "Error", Different Outcomes

| Where Timeout Occurs | Possible State | Considerations |
| --- | --- | --- |
| Waiting to borrow a connection from pool | No connection acquired to send SQL on this branch yet | Wait with a bound or return overload error |
| TCP/TLS connect, login | Session not successfully established yet | Check network, certificates, credentials, DB readiness |
| Lock wait | Transaction may be contending or statement was canceled | Roll back as needed, reduce lock contention |
| Statement/query timeout | SQL may be canceled or connection errored | Determine command type and transaction state |
| Socket read timeout after sending SQL | Server may have processed it, but response never reached client | Be especially cautious if writes/autocommit are involved |
| Lost `COMMIT` response | Commit may have succeeded | Must treat outcome as unknown until reconciled |
| HTTP client timeout | Server may still be working or already committed | Do not treat HTTP timeout as DB rollback |

A request canceled by the client does not necessarily make the DB stop its transaction immediately; this depends on driver, framework, and cancellation propagation. For auto-committed write statements, losing the socket after sending the statement can also yield an uncertain outcome. Both the **failure phase** and the **operation semantics** must be understood.

### 4.1. Lost COMMIT Response

~~~text
Java client                          Database
     |                                  |
     |------- INSERT order ------------>|
     |                                  | statement succeeded
     |------- COMMIT ------------------>|
     |                                  | commit completed
     |                  response lost X |
     |<--------------- not received --- |
     |                                  |
     | SQLException/timeout             |
~~~

The client **cannot conclude the transaction rolled back**. Calling `rollback()` on a broken connection, even if possible, cannot undo a commit that already happened.

If order creation generates a new identifier on each retry, a single request can create two orders. This explains why **recoverable network errors must not allow unconditional write retries**.

### 4.2. Overload and Retry Storms

Suppose 1,000 requests hit `53300` and each retries immediately five times. The system can receive thousands of additional connection attempts in a short span, right when the DB is out of resources. Retries prolong recovery time.

Ways to reduce risk:

- Limit the number of attempts and the **total time budget**.
- Use **exponential backoff with jitter**.
- Limit concurrency, potentially using circuit breakers or load shedding.
- Measure pool active/idle/pending counts, lock waits, and I/O latency.
- Distinguish transient errors that recover naturally from errors requiring configuration, workload, or infrastructure intervention.

**Do not increase pool size as a knee-jerk reaction**: more connections can force a CPU-, I/O-, or lock-bound DB to handle even more contention.

## 5. Idempotency: The Condition for Safely Repeating Writes

A **business-level idempotent** operation can be invoked repeatedly with the same identifier without producing additional side effects.

~~~sql
-- Increase balance by 100. Running twice increases by 200.
UPDATE accounts
SET balance = balance + 100
WHERE id = 101;

-- Set a deterministic final state.
UPDATE orders
SET status = 'CANCELLED'
WHERE id = 501;
~~~

The second UPDATE may be idempotent with respect to the `status` value alone, but audit triggers, events, emails, or external integrations might still fire multiple times. Therefore, evaluate **the entire business action**, not just the SQL statement.

### 5.1. A Request Deduplication Table

Suppose an order-placement API receives a `requestKey` sent by the client and kept unchanged across every retry of the same request:

~~~sql
CREATE TABLE order_requests (
    tenant_id      BIGINT NOT NULL,
    request_key    TEXT NOT NULL,
    payload_hash   TEXT NOT NULL,
    status         TEXT NOT NULL
                   CHECK (status IN ('IN_PROGRESS', 'COMPLETED')),
    order_id       BIGINT,
    PRIMARY KEY (tenant_id, request_key)
);
~~~

The application should design the protocol as follows:

1. Authenticate the tenant, require a non-empty `request_key`, and compute `payload_hash` from normalized business content.
2. Start a transaction. Attempt to insert the request record with the unique key.
3. If the same key already exists, **do not repeat the order creation effect**; verify the payload matches and read the existing outcome.
4. If new, check/reserve inventory, create the order, record the request outcome, and write outbox events in the same transaction.
5. Commit, then return confirmation once the commit result is received.
6. If the response is lost, look up by the **same key**, reconcile, and continue the deduplication protocol.

PostgreSQL supports the pattern:

~~~sql
INSERT INTO order_requests
    (tenant_id, request_key, payload_hash, status)
VALUES
    (42, 'checkout-001', 'digest-of-request', 'IN_PROGRESS')
ON CONFLICT (tenant_id, request_key) DO NOTHING
RETURNING request_key;
~~~

When `RETURNING` yields a row, the statement created a new request **within the current transaction**; it does not yet prove the transaction will commit. When no row is returned, the key already exists: inspect status and payload. PostgreSQL may wait for a competing transaction holding the same key to resolve the conflict.

A `UNIQUE` constraint is a **necessary condition for deduplication**, not the entire idempotency protocol. You also need rules for request ownership, in-progress states, TTL, authorization to fetch outcomes, and ensuring side effects in external services are not duplicated.

### 5.2. Reconciling When the Commit Outcome Is Unknown

When a `COMMIT` response is lost, the safe procedure is:

1. Open a **new connection** to a data source with appropriate consistency—typically the primary rather than a potentially lagging replica.
2. Look up by `tenant_id + request_key` and verify the payload.
3. If `COMPLETED` with matching payload, return the recorded result; do not create a new request.
4. If the key exists with a different payload, report a conflict.
5. If no record exists yet, **do not assume the old transaction definitely failed**: it may still be processing or not yet visible. Retry only with the **same key** using the unique constraint and conflict coordination rules.
6. If time runs out without resolving the state, return an in-progress/unknown status and provide a subsequent lookup path.

If the transaction also calls a payment API, sends email, or publishes events outside the DB, design idempotency on that service, use an outbox, or build reconciliation mechanisms. A DB rollback does not automatically revoke external calls that already occurred.

## 6. Retries Need a Finite Policy

An adequate policy must answer:

| Factor | What to Define |
| --- | --- |
| Classification | Which errors are retryable in **this operation's context**? |
| Scope | Retry a read statement, connection acquisition, or the entire write transaction? |
| Attempts | Total `maxAttempts`, including the first attempt |
| Time | Overall request/job deadline, not just per-attempt timeout |
| Delay | Exponential backoff and jitter |
| Stop conditions | Cancellation, thread interrupt, circuit breaker, overload |
| Repeat safety | Idempotency key, constraints, side-effect checks |
| Observability | Attempts, error causes, retry success rate, p95/p99 |

With **full jitter**, an illustrative formula is:

`cap(attempt) = min(maxDelay, baseDelay × 2^(attempt−1))`

`sleep = random(0, cap(attempt))`

For example, with baseDelay 50 ms and maxDelay 1 second, the maximum randomized wait across retry attempts is 50, 100, 200, 400, 800, then 1000 ms. Do not apply these numbers mechanically to every application: an API with a 300 ms deadline cannot wait whole seconds just to raise success probability.

**Budget by elapsed time:** if the deadline has expired, do not start another attempt even if `maxAttempts` has not been reached. When a request is canceled, stop backoff and release connections/statements; do not keep doing pointless work.

### 6.1. Choose One Layer to Own Retries

If gateway, service, repository, and driver each retry the same error three times, effective executions can grow exponentially. Designate clearly where retries live:

- Pure `SELECT` queries can be retried at repository/service level with a shared budget.
- Multi-step write transactions should be retried at the **layer owning the entire business unit of work**.
- Asynchronous jobs can retry via queues with scheduled delays and dead-letter handling.
- Non-DB errors must coordinate with the receiving system's own idempotency contract.

Do not place blind retries beneath a service that does not know whether the operation has side effects.

## 7. Java/JDBC Example: Safely Retrying a SELECT

The following Java 17 snippet uses a `DataSource`, opens a connection per attempt, reads `SQLState`, retries up to three times with jitter, and respects interrupts. This example is **only for a pure SELECT**, not to be applied blindly to writes.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.OptionalInt;
import java.util.concurrent.ThreadLocalRandom;
import javax.sql.DataSource;

public final class SafeReadRetry {
    private final DataSource dataSource;

    public SafeReadRetry(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OptionalInt readStock(long productId)
            throws SQLException, InterruptedException {

        final int maxAttempts = 3;
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try (Connection connection = dataSource.getConnection();
                 PreparedStatement statement = connection.prepareStatement(
                         "SELECT stock FROM products WHERE id = ?")) {

                statement.setLong(1, productId);
                statement.setQueryTimeout(2);

                try (ResultSet rs = statement.executeQuery()) {
                    if (!rs.next()) {
                        return OptionalInt.empty();
                    }
                    return OptionalInt.of(rs.getInt("stock"));
                }
            } catch (SQLException error) {
                if (attempt == maxAttempts || !isRetryableRead(error)) {
                    throw error;
                }

                long capMillis = Math.min(500L, 50L << (attempt - 1));
                long delayMillis =
                        ThreadLocalRandom.current().nextLong(capMillis + 1);
                Thread.sleep(delayMillis);
            }
        }
        throw new IllegalStateException("Unreachable retry path");
    }

    private static boolean isRetryableRead(SQLException error) {
        String state = error.getSQLState();
        if (state == null) {
            return false;
        }

        return state.startsWith("08")
                || "40001".equals(state)
                || "40P01".equals(state)
                || "55P03".equals(state)
                || "57P01".equals(state)
                || "57P03".equals(state);
    }
}
~~~

In a real implementation, also integrate an overall deadline, controlled logging, metrics, and framework cancellation. `setQueryTimeout(2)` limits statement duration according to driver/DBMS capabilities; it does not replace socket timeouts or pool acquisition timeouts. The example intentionally **does not auto-retry `57014`** because the query may have been canceled by a user or already been too slow. `Thread.sleep()` fits blocking code illustrations; in event loops or async pipelines, use non-blocking scheduling.

A query starting with `SELECT` **is not guaranteed to be read-only** if it invokes functions with side effects. Use this policy only when certain that repeating the attempt causes no business side effects.

### 7.1. SQLException and Subclasses Are Only Signals

JDBC provides types such as `SQLTransientException`, `SQLNonTransientException`, `SQLRecoverableException`, and `SQLTransactionRollbackException`. These names suggest handling directions, yet drivers do not necessarily map every DBMS error to the expected class.

When classifying, consider:

- `SQLException.getSQLState()` and `getErrorCode()`.
- `getNextException()`, causes, and chained exceptions.
- Whether the running operation is a `SELECT`, a write inside a transaction, or `COMMIT`.
- Whether the command already reached the server; whether autocommit is enabled.
- Pool, network, and request deadline context.

Avoid relying on matching an English substring in `getMessage()`: messages can change across drivers, engines, versions, or locales. Never log secrets, passwords, or sensitive parameters just for error diagnostics.

## 8. Retrying the **Entire Transaction** for Writes

Suppose the business flow deducts inventory and creates an order. Key invariants: a request key executes at most once; order and inventory must commit or roll back together.

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    request_key TEXT NOT NULL,
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    UNIQUE (tenant_id, request_key)
);
~~~

A conditional stock deduction statement:

~~~sql
UPDATE products
SET stock = stock - ?
WHERE id = ?
  AND stock >= ?;
~~~

The system must check the updated row count; if 0, the product does not exist or lacks sufficient stock. Place order creation and related mutations inside the **same transaction**. Pair with the unique request key so a retried request never deducts stock a second time.

Conceptual orchestration pattern:

~~~text
loop within finite attempts:
    open new Connection / transaction
    try:
        claim processing right for request_key
        if key already processed: verify payload, return old result
        if key is new:
            check and update inventory via atomic SQL
            create order and outbox event in same transaction
        COMMIT
        return result
    if 40001 or 40P01 before commit is known to succeed:
        rollback if possible
        wait with backoff/jitter
        re-execute all checks in a new transaction
    if COMMIT response is lost:
        reconcile by request_key on a new connection
        continue idempotent protocol; do not generate a new key
    if non-retryable error:
        rollback if possible and report cause
~~~

In PostgreSQL, an aborted transaction cannot recover by continuing to run `UPDATE` on that connection as if nothing went wrong. Roll back and open a new transaction. If an error occurs **after the DB may already have committed**, retrying like a pure serialization failure is unsafe.

### 8.1. Boundaries of External Side Effects

Example inside a transaction:

~~~text
UPDATE inventory in database
CALL external payment gateway
INSERT order in database
COMMIT
~~~

If the INSERT fails and the database rolls back, the payment gateway **does not automatically roll back**. Retrying the entire transaction can hit the payment gateway a second time. Design payment workflows with idempotency, processing states, reconciliation, and compensation; or use an outbox to publish events after the DB transaction commits.

An outbox worker may deliver messages with **at-least-once** semantics, so consumers must also deduplicate by event ID or business key. Idempotency is designed **end to end**, not stopped at SQL `UNIQUE`.

## 9. Distinguishing Business Error Responses from Infrastructure Errors

| Cause | Example | API Handling Strategy |
| --- | --- | --- |
| Invalid request data | Negative quantity, missing required field | Return appropriate 4xx error, explain data to fix |
| Business conflict | Seat already taken, version changed | Report conflict, often HTTP 409 |
| User permission error | No access to tenant | Return 401/403 per auth/authz contract |
| DB role missing privilege | Application account lacks GRANT | Report system error and fix deployment config |
| Query/schema error | Wrong column name, incompatible migration | Fix code/schema; do not retry same request forever |
| Deadlock/serialization | `40P01`, `40001` | Safely retry entire transaction; report error if budget exhausted |
| Overload/failover | DB unavailable, no connections | Shed load, backoff; 503/Retry-After may be appropriate |
| Lost commit response | Unknown whether order was saved | Return status queryable by idempotency key |

HTTP status is an **API contract**, not mechanically derived solely from SQLSTATE. For instance, `23505` could be "duplicate email" or "idempotency request already exists": one is a conflict, while the other can return the prior result if the payload matches. `Retry-After` only suggests when to call again; it **does not replace an idempotency key**.

## 10. Testing and Monitoring

### 10.1. Cases to Verify

| Test Scenario | What to Verify |
| --- | --- |
| Two transactions causing deadlock | One transaction aborted, bounded retries, invariants preserved |
| SERIALIZABLE conflict | `40001` observed, data re-read, entire transaction retried |
| Duplicate request key | Does not create two orders or deduct stock twice; same payload returns same result |
| Same key with different payload | Returns conflict, does not silently reuse old result |
| CHECK/FK/SQL syntax error | Stops retrying, reports appropriate cause |
| Pool exhausted | No retry storm; requests do not hang forever |
| Connection lost before sending SQL | Connection can recover, no side effects produced |
| Lost `COMMIT` response | Reconcile then continue with same key; no duplicate effects |
| Read/write timeout | Identifies phase, transaction state, and cancellation |
| Attempts or deadline exhausted | Exits retry loop, returns observable error, closes resources |

Use two independent connections and a real database to test deadlocks/serialization. For unknown commits, inject faults at the **exact COMMIT response boundary** in a test environment; merely calling `ROLLBACK` or stopping the database normally does not adequately simulate lost responses. Never run destructive tests in production.

### 10.2. Metrics to Track

- Errors by **operation, SQLSTATE, phase** (acquire, execute, commit), and deployment version.
- Attempts per request, retry success/failure rate, and time spent retrying.
- End-to-end p50/p95/p99 latency, backoff time, and requests exceeding deadline.
- Connection pool active/idle/pending, query latency, lock waits, deadlocks, and DB resources.
- Unknown commit occurrences, reconciliation time, and duplicate requests intercepted.
- Idempotency key conflict frequency and payload mismatch errors.

Do not use retries to hide root causes; a spike in `40P01` may point to inconsistent lock ordering, while `53300` may indicate total connections across instances exceed DB capacity.

## 11. Practice Exercises

**Exercise 1 — Classify SQLSTATE.** A Java service receives codes `40001`, `23514`, `40P01`, `08006` (right after sending COMMIT), `42601`, and `53300`. For each code, indicate: is rollback needed, is retry possible, at what scope should retry happen, is state reconciliation needed, and should it wait with backoff?

*Hint:* `40001` and `40P01` typically retry the entire transaction; `23514` and `42601` require fixing data/SQL; `53300` requires shedding load and bounded waiting; `08006` after COMMIT must treat the outcome as unknown.

**Exercise 2 — Logic bug hidden under retry.** An order API reads `stock`, subtracts in Java, then executes `UPDATE SET stock = ?`; on error, it automatically retries five times. What problem can two concurrent requests cause? Propose `UPDATE ... WHERE stock >= ?`, a `UNIQUE` constraint by request key, and a transaction for order/inventory.

**Exercise 3 — Lost HTTP response.** A payment with `request_key = pay-8821` is saved by the database, but the client times out. The client resends the same key. Design the status table, payload check, result storage, and coordination with the payment gateway/outbox to avoid double charging.

**Exercise 4 — Retry budget.** A request has a 700 ms deadline. The first SQL took 250 ms then failed; the second waited 300 ms for a connection then failed. Only 150 ms remain. If an attempt typically needs 200 ms, should it try again? Explain why `maxAttempts` is not the only limit.

**Exercise 5 — Define a policy for your service.** Create a table listing operation name, side-effect level, SQLSTATE groups considered for retry, transaction scope, idempotency key, deadline, and reconciliation method. Compare a read-only `SELECT`, a funds transfer, and a request calling an external API.

## 12. Misconceptions to Avoid

**"Every SQLException should be retried."** Data, schema, permission, and constraint errors can loop forever without fixing the cause.

**"SQLTransientException means it is safe to repeat any write."** Error transience does not determine business idempotency.

**"Deadlocks only need the last statement retried."** The transaction is aborted; all dependent operations must be recomputed in a new transaction.

**"Timeout means the operation did not happen."** Especially when the socket drops after `COMMIT`, the client may not know whether the DB committed.

**"On `23505`, increase attempts."** Unique violations usually need conflict handling or returning an existing idempotent result.

**"Keep retrying and the system will self-heal."** Retry storms can prevent an overloaded DB from recovering.

**"Fixed backoff is enough."** Without jitter and deadlines, multiple clients can still retry in lockstep.

**"Having a UNIQUE key makes payments completely idempotent."** External DB side effects, responses, and event delivery must also be protected.

**"Calling rollback in catch proves commit did not happen."** After losing a `COMMIT` response, rollback may have no effect or fail to reach the DB.

## Key Takeaways

**Transient errors** can resolve when operating conditions change; **non-retryable errors** require fixing data, logic, schema, or permissions. In PostgreSQL, `40001` and `40P01` are often candidates for full-transaction retries; many `23xxx`, `22xxx`, and `42xxx` errors require addressing the root cause. The final decision depends on **the operation and transaction boundary**, not solely on the SQLSTATE code.

In Java, a reliable retry policy must limit attempts and duration, use backoff/jitter, create fresh transactions when appropriate, respect cancellation, and ensure all resources are closed properly. If a `COMMIT` response is lost, treat the outcome as **unknown** and use idempotency/reconciliation to avoid duplicating business data.
