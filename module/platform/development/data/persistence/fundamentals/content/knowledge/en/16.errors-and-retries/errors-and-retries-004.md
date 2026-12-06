# Indeterminate State When Losing Connection During Commit

> **Chapter:** Errors and Retries  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding durable data storage and persistence boundaries for Java applications; transaction design, connection error handling, isolation, concurrency control, security, backups, and resilient operations.

## Learning Objectives

After this lesson, learners can:

1. Explain why losing connection or timing out **during `COMMIT`** can leave the application unsure whether a transaction committed or rolled back.
2. Distinguish an **indeterminate transaction outcome** from an explicitly rejected business error, a serialization/deadlock error, and a confirmed commit.
3. Design write operations with a **durable idempotency key**, consistently validated inputs, and outcomes stored **in the same transaction** as the business effect.
4. Build a verification workflow using a new connection and retrying with the **same request key** without creating duplicate payments, orders, or transfers.
5. Apply these principles to Java/JDBC, Spring `@Transactional`, queues/outbox, monitoring, and fault testing right at the commit boundary.

## 1. The Problem: The Database May Have Committed Without the Application Knowing

Consider an API transferring 200,000 VND from account A to B. The application has executed the `UPDATE` and `INSERT` statements within the same transaction, then sends `COMMIT` to PostgreSQL. Immediately afterward, the network connection drops. Java receives only a `SQLException` or timeout message.

There are at least two critical possibilities:

- **The transaction did not commit:** the `COMMIT` command never reached the server, or the transaction was aborted. Once the connection/session ends and the DB cleans up, uncommitted changes do not become committed data.
- **The transaction committed:** PostgreSQL completed the commit under its current durability configuration, but the success acknowledgment never reached Java. The changes already exist even though the client saw an error.

Both cases can produce the exact same symptom on the client side: **"connection lost while waiting for result"**. You cannot deduce from the network error itself whether money was transferred or not.

```mermaid
sequenceDiagram
    participant C as Java Client
    participant DB as PostgreSQL
    C->>DB: BEGIN and write statements
    DB-->>C: Statements succeed
    C->>DB: COMMIT
    Note over DB: DB decides commit/abort
    DB--xC: Connection lost before receiving result
    Note over C: Final outcome uncertain
```

This is an **indeterminate state** (*commit outcome unknown*, *in-doubt outcome*) from the client's perspective. It is a fundamental **outcome-knowledge problem** in a distributed system: the application and database are two processes communicating over an unreliable channel.

**Key takeaway:** `COMMIT` may have succeeded even though the Java method threw an exception. Calling `rollback()` on a broken connection cannot undo a committed transaction, nor does it prove the transaction did not commit.

## 2. Classify the Error Accurately Before Deciding to Retry

Not every transaction error represents an indeterminate state.

| Timing and Signal | What Can Be Concluded? | Appropriate Action |
|---|---|---|
| Invalid input, DB never received a write | Request was rejected before a write transaction started | Return business error; do not auto-retry. |
| DB explicitly returns `UNIQUE` or `CHECK` error before commit | Statement was rejected; transaction must roll back per DB/framework | Explain business/design error; do not retry by default. |
| PostgreSQL explicitly signals `40001` (*serialization_failure*) or `40P01` (*deadlock_detected*) | Transaction was chosen by DB to abort under concurrency control | Roll back, then may retry **entire transaction** in a new attempt. |
| Java receives `COMMIT` success acknowledgment | Per DB configuration, transaction committed successfully | Return success outcome; do not write again. |
| Connection drop/timeout around `COMMIT` time | **Unknown** whether server received and committed the command | Verify using a new connection and request key; do not automatically generate a new request. |
| DB committed, but HTTP response to client was lost | Backend may know it committed; API client does not | Retry with same idempotency key, return stored result. |
| Failure while calling an external payment system outside the DB | External outcome may also be uncertain | Reconcile by provider transaction code; do not invoke again as a new transaction. |

In JDBC, `SQLException` type, `SQLState`, or broken-connection indicators help **classify the failure and trigger investigation**, but a connection error code alone is never definitive proof of commit or non-commit. Timeouts can happen before the command is sent, while the server processes it, after the server commits, or while the client waits for return packets. Place the failure in its **execution phase** and verify the outcome via durable state.

A transaction aborted by PostgreSQL with an explicit signal differs from a transaction whose **outcome cannot be known**. Their retry strategies therefore differ: serialization failures generally allow re-running the entire logic; unknown-commit errors require **reconciliation or the same idempotency key** before initiating any potentially duplicate effect.

### 2.1. Why Atomic Transactions Are Not Enough

Atomicity guarantees that within a database, all operations of a transaction are accepted together or rolled back together. For example, a transfer transaction must not leave a debit without a credit if all steps belong to the right transaction.

However, atomicity **does not guarantee the client receives the answer**. The DB can save both steps atomically while Java loses its connection at the moment of commit. Therefore:

- **Data invariant:** never transfer funds on only one side.
- **Request invariant:** the same `request_id` must never transfer funds twice.
- **Observability:** the application can determine or continue reconciling a request's outcome after an incident.

These three requirements are related but require complementary mechanisms.

## 3. What Consequences Can a Retry Cause?

Suppose a transfer request is for 200,000, but the client does not attach a stable request ID:

1. Application records -200,000 on A and +200,000 on B; DB commits successfully.
2. Success response is lost on the network.
3. Client sees a timeout and sends a **new** request with the same transfer details.
4. Database processes the second request as another valid command, debiting/crediting another 200,000.

Total money across the two accounts remains balanced after each transaction; `CHECK (balance >= 0)` and foreign keys can all pass. Yet the user was transferred **twice**.

```mermaid
flowchart TD
    A["Send request R, transfer 200,000"] --> B["DB commits R"]
    B --> C["Response lost"]
    C --> D{"How does client handle timeout?"}
    D -->|"Send new request R2"| E["Risk of transferring another 200,000"]
    D -->|"Resend with same request_id R"| F["DB recognizes already-processed request"]
    F --> G["Return stored result for R"]
```

**Retries must preserve the operation's identity**, rather than merely repeating the `from_account`, `to_account`, and `amount` fields. Two identical transfers can be two legitimate separate actions; `(from, to, amount)` cannot arbitrarily serve as a unique key.

## 4. Design Principle: One Request ID, One Durable Outcome

A design that can reconcile after failures needs at minimum:

1. **Stable idempotency key:** a `request_id` unique to one business intent. The client creates and persists the key before the first send, or the backend issues a key and returns it to the client **before creating side effects**.
2. **`UNIQUE`/`PRIMARY KEY` constraint in the DB:** every Java instance and every worker is bound by one shared rule; `synchronized` inside one JVM does not coordinate multiple instances.
3. **Content binding:** store business fields or a canonicalized payload hash. Same `request_id` with a different payload must be rejected, e.g., HTTP `409 Conflict`.
4. **Store business outcome in the same transaction:** the transfer operation and the `SUCCEEDED` or `REJECTED` outcome row commit together; avoid situations where the effect committed without an identifying record.
5. **Re-readable:** a fresh connection can query `request_id` after an error to retrieve the outcome. Do not rely on RAM, application logs, or a broken JDBC session as the single source of truth.
6. **Controlled retry:** if the outcome is unknown, retry with the **same key** through a unique-constrained protocol. If still inconclusive, return a verifying status and continue reconciling per policy.

Do not confuse **idempotency** with "ignoring all duplicate errors." A duplicate request key with a different payload is a business conflict or a sign of key misuse; detect it before returning a cached result.

### 4.1. Invariant to Protect

For request `R` and database effect `E(R)`:

\[
\text{Number of effects for the same request } R \leq 1
\]

This invariant is **local to a database sharing the same unique key and transaction**. It does not automatically extend to email, banks, HTTP, or other databases. External systems require separate coordination/idempotency mechanisms.

## 5. PostgreSQL Model for a Reconcilable Transfer Operation

Illustrative schema:

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_request (
    request_id UUID PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES account(id),
    to_account_id BIGINT NOT NULL REFERENCES account(id),
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    state TEXT NOT NULL CHECK (
        state IN ('PROCESSING', 'SUCCEEDED', 'REJECTED')
    ),
    reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    CHECK (from_account_id <> to_account_id)
);

CREATE TABLE transfer_entry (
    request_id UUID NOT NULL REFERENCES transfer_request(request_id),
    account_id BIGINT NOT NULL REFERENCES account(id),
    delta NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (request_id, account_id)
);

INSERT INTO account(id, balance)
VALUES (101, 500000.00), (202, 300000.00);
```

`request_id` represents **one transfer intent**, not each HTTP retry. Columns `from_account_id`, `to_account_id`, and `amount` verify that a retried key matches the original request. `transfer_entry` creates a trace of every account balance change and must be written in the same transaction as `account` and `transfer_request`.

In this example, `PROCESSING` exists only **inside an uncommitted transaction**. Before a successful commit, code must transition it to `SUCCEEDED` or `REJECTED`. If the transaction rolls back, the `PROCESSING` row disappears as well. Hence, a committed `PROCESSING` row in this model indicates code violated the protocol or needs investigation; a multi-transaction workflow design may deliberately allow committed in-progress states, but requires its own protocol.

### 5.1. Claiming the Key and Writing Effects in the Same Transaction

PostgreSQL `READ COMMITTED` algorithm:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

-- 1. Register the key at the start of the transaction.
INSERT INTO transfer_request
    (request_id, from_account_id, to_account_id, amount, state)
VALUES
    ('00000000-0000-4000-8000-000000000042', 101, 202,
     200000.00, 'PROCESSING')
ON CONFLICT (request_id) DO NOTHING
RETURNING request_id;

-- 2a. If RETURNING yields no row:
--     This request key was already committed by another transaction.
--     Use a new SELECT statement by request_id, compare the entire payload,
--     return the stored outcome, and DO NOT update accounts again.
--
-- 2b. If INSERT returns one row: this transaction owns the key.
--     Lock both accounts in ascending id order before evaluating balance:
SELECT id, balance
FROM account
WHERE id IN (101, 202)
ORDER BY id
FOR UPDATE;

-- 3. Verify both accounts exist and source has at least 200000.
--    If insufficient funds, UPDATE state='REJECTED', reason, and COMMIT
--    the rejection outcome; DO NOT run the UPDATE/INSERT statements below.

UPDATE account
SET balance = balance - 200000.00
WHERE id = 101 AND balance >= 200000.00;

UPDATE account
SET balance = balance + 200000.00
WHERE id = 202;

-- Must verify each UPDATE actually affected exactly 1 row.
INSERT INTO transfer_entry(request_id, account_id, delta)
VALUES
    ('00000000-0000-4000-8000-000000000042', 101, -200000.00),
    ('00000000-0000-4000-8000-000000000042', 202,  200000.00);

UPDATE transfer_request
SET state = 'SUCCEEDED',
    finished_at = now()
WHERE request_id = '00000000-0000-4000-8000-000000000042';

COMMIT;
```

This is a **conditional success path**, not a SQL script that automatically executes all branches. The application must stop, commit a rejection outcome, or roll back at the appropriate point. If an account is missing, a write fails mid-way, or affected row counts do not match expectations, roll back the entire transaction. Business errors like "insufficient funds" can be **stored as `REJECTED` and committed as a final outcome** so retries with the same key receive the original decision.

**When two requests with the same key run concurrently:** the unique index on `request_id` forces the later transaction to arbitrate with the transaction holding the key. Under `READ COMMITTED`, `INSERT ... ON CONFLICT DO NOTHING` may wait for the first transaction. If the first transaction **commits**, the second inserts no key, and its subsequent `SELECT` reads the committed outcome; if the first transaction **rolls back**, the second can insert and execute the request. If a lock timeout or connection error occurs while waiting, do not assume the request went unprocessed: keep the same key and reconcile.

### 5.2. Looking Up the Outcome With a Fresh Connection

```sql
SELECT
    request_id,
    from_account_id,
    to_account_id,
    amount,
    state,
    reason,
    finished_at
FROM transfer_request
WHERE request_id = '00000000-0000-4000-8000-000000000042';
```

Outcomes:

| Observation from DB | What Can Be Inferred | Next Step |
|---|---|---|
| One `SUCCEEDED` row, matching payload | Transaction saved a successful outcome | Return success outcome; do not write a second time. |
| One `REJECTED` row, matching payload | Transaction saved a rejected outcome | Return the stored reason; do not re-evaluate as a new request. |
| Row exists with different payload | Key was reused for a different intent | Reject conflict; do not reuse old outcome for new content. |
| No row found | **Cannot conclude from this query alone** that old commit failed | Retry with same key via unique-claim protocol, or wait/reconcile further. |
| Committed `PROCESSING` row exists | Violates this example's single-transaction protocol, or is a separate multi-step workflow | Investigate state/protocol; do not assume success. |
| Unable to connect to read | Outcome still indeterminate | Return pending/unknown, keep key; continue controlled reconciliation. |

Why does **"no row" not prove rollback**? The read query might run while the prior transaction is still executing and has not published its row, or the server/connection may be transitioning state. Thus, running `SELECT` once and then sending a write with a **new key** is dangerous. Re-sending with the **same key** through a unique constraint lets the database make the final arbitration.

## 6. Java and Spring: Commit Errors Can Arise Outside the Method Body

In Spring, `@Transactional` is typically coordinated by a proxy and transaction manager. The method body can finish normally while the **actual commit occurs when the proxy call is about to return**. If the connection drops then, an exception can be thrown **after the body has finished**.

Therefore:

- Catching exceptions **only around `jdbc.update(...)` inside a `@Transactional` method** is insufficient to detect commit failures.
- Do not place external API calls between write steps thinking a database rollback will undo that API call.
- The orchestration layer calling the transactional bean must distinguish business errors, definite transaction failures, and potentially unknown commit outcomes.
- When the commit outcome is unknown, do not start a new transfer with `UUID.randomUUID()` and retry.

### 6.1. Service Example With an Idempotency Key

The Java 17+ with Spring JDBC example below implements the protocol from Section 5; it assumes `JdbcTemplate` participates properly in PostgreSQL's transaction manager:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

record TransferCommand(
        UUID requestId, long fromId, long toId, BigDecimal amount) {}

record TransferResult(String state, String reason) {}

@Service
public class TransferTransactionService {
    private final JdbcTemplate jdbc;

    public TransferTransactionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private record Stored(
        long fromId, long toId, BigDecimal amount,
        String state, String reason) {}

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public TransferResult execute(TransferCommand cmd) {
        if (cmd.requestId() == null || cmd.fromId() == cmd.toId()
                || cmd.amount() == null || cmd.amount().signum() <= 0
                || cmd.amount().scale() > 2) {
            throw new IllegalArgumentException("Invalid request");
        }

        int claimed = jdbc.update("""
            INSERT INTO transfer_request
              (request_id, from_account_id, to_account_id, amount, state)
            VALUES (?, ?, ?, ?, 'PROCESSING')
            ON CONFLICT (request_id) DO NOTHING
            """,
            cmd.requestId(), cmd.fromId(), cmd.toId(), cmd.amount());

        if (claimed == 0) {
            // A new statement under READ COMMITTED after conflict arbitration.
            Stored previous = jdbc.queryForObject("""
                SELECT from_account_id, to_account_id,
                       amount, state, reason
                FROM transfer_request
                WHERE request_id = ?
                """,
                (rs, row) -> new Stored(
                    rs.getLong(1), rs.getLong(2),
                    rs.getBigDecimal(3), rs.getString(4), rs.getString(5)),
                cmd.requestId());

            if (previous == null
                    || previous.fromId() != cmd.fromId()
                    || previous.toId() != cmd.toId()
                    || previous.amount().compareTo(cmd.amount()) != 0) {
                throw new IllegalArgumentException(
                    "Idempotency key reused with different payload");
            }
            if (!previous.state().equals("SUCCEEDED")
                    && !previous.state().equals("REJECTED")) {
                throw new IllegalStateException(
                    "Persisted operation is not in final state");
            }
            return new TransferResult(
                previous.state(), previous.reason());
        }

        // Lock both accounts in fixed order to reduce deadlocks.
        long first = Math.min(cmd.fromId(), cmd.toId());
        long second = Math.max(cmd.fromId(), cmd.toId());
        BigDecimal firstBalance = jdbc.queryForObject(
            "SELECT balance FROM account WHERE id = ? FOR UPDATE",
            BigDecimal.class, first);
        BigDecimal secondBalance = jdbc.queryForObject(
            "SELECT balance FROM account WHERE id = ? FOR UPDATE",
            BigDecimal.class, second);

        BigDecimal sourceBalance = cmd.fromId() == first
                ? firstBalance : secondBalance;
        if (sourceBalance.compareTo(cmd.amount()) < 0) {
            jdbc.update("""
                UPDATE transfer_request
                SET state = 'REJECTED',
                    reason = 'INSUFFICIENT_FUNDS', finished_at = now()
                WHERE request_id = ?
                """, cmd.requestId());
            return new TransferResult(
                "REJECTED", "INSUFFICIENT_FUNDS");
        }

        int debited = jdbc.update("""
            UPDATE account SET balance = balance - ?
            WHERE id = ? AND balance >= ?
            """,
            cmd.amount(), cmd.fromId(), cmd.amount());
        int credited = jdbc.update("""
            UPDATE account SET balance = balance + ?
            WHERE id = ?
            """,
            cmd.amount(), cmd.toId());
        if (debited != 1 || credited != 1) {
            // RuntimeException causes Spring to roll back everything by default.
            throw new IllegalStateException("Unexpected account update");
        }

        jdbc.update("""
            INSERT INTO transfer_entry (request_id, account_id, delta)
            VALUES (?, ?, ?), (?, ?, ?)
            """,
            cmd.requestId(), cmd.fromId(), cmd.amount().negate(),
            cmd.requestId(), cmd.toId(), cmd.amount());
        jdbc.update("""
            UPDATE transfer_request
            SET state = 'SUCCEEDED', finished_at = now()
            WHERE request_id = ?
            """, cmd.requestId());
        return new TransferResult("SUCCEEDED", null);
    }
}
```

In the branch that first claims the key, the debit, credit, ledger entries, and outcome all commit **together**. If an error happens before commit, the transaction rolls back. If commit succeeds but the response is lost, a later call with the **same `requestId`** reads the stored outcome row and performs no extra writes.

The example uses `IllegalArgumentException` when reusing a key with a mismatched payload; in a real API, map this to a dedicated business error (typically `409`), distinct from invalid input and infrastructure failures. `REJECTED` is an **intentionally committed final outcome** for insufficient funds; unexpected SQL errors must roll back and leave no bogus rejection record.

Limitations of the example:

- Illustrates only a single PostgreSQL database, two pre-existing accounts, and currency with up to two decimal places. Real systems must verify sender authorization, currency, limits, holds, closed accounts, and fee/refund policies.
- When `queryForObject` finds no account, Spring throws an exception and rolls back. Never convert that event into "balance equals 0".
- If transactions have multiple write paths outside this service (jobs, imports, other APIs), all must follow the same protocol. A single `transfer_request` table alone does not guarantee every write path behaves correctly.
- The snippet does not provide a status-check endpoint and does not implement protocol-level commit error detection; that belongs to an orchestrator outside the transaction.
- Spring's default rollback rules handle `RuntimeException`/`Error`; checked exceptions require configuring `rollbackFor` appropriately if used.
- In practice, you may need to store the full response payload (transfer ID, status, timestamp) and payload schema version so retries receive the exact response rather than only `state`/`reason`.

### 6.2. Separating Transactions and the Orchestration Layer

The application flow can be designed as follows:

```text
HTTP /transfer with request_id R and payload P
  |
  v
Orchestration layer (no transaction yet)
  |
  +--> Call @Transactional bean: execute(R, P)
  |       |
  |       +--> Return committed SUCCEEDED / REJECTED
  |       |
  |       +--> Throw definite error (validation, conflict, rollback)
  |       |
  |       +--> Connection lost at COMMIT: outcome may be unknown
  |
  +--> If commit outcome is unknown:
          Open NEW read connection/transaction
          Look up transfer_request(request_id = R)
          If final outcome found + matching payload: return outcome
          If no outcome yet / cannot connect:
             return "verifying" status,
             keep R for subsequent retry/reconciliation
```

Do not automatically treat every `DataAccessException` as an unknown-commit error: a constraint violation or SQL syntax error means something different. Classification must examine error location, DB SQLSTATE/diagnostics, transaction state, and logs; when evidence is insufficient, **keep the outcome unknown** and preserve the request key.

**In Spring, retrying inside the same `@Transactional` method is usually wrong:** the transaction may already be marked rollback-only or commit happens in the proxy after the method body returns. Retry/reconciliation must be orchestrated **outside the transaction boundary**, so each attempt runs as a fresh transaction with the same durable key.

## 7. How to Reconcile After Losing Connection at Commit

A practical algorithm:

1. **Keep the original key `R` and payload `P`:** from the client, job, or durably persisted message. Never change `R` just because of a timeout.
2. **Do not trust the old connection's state:** borrow a new connection from the pool; if the old connection suffered a fatal error, let the driver/pool evict it.
3. **Read by key `R`:** if a committed final outcome exists and the payload matches, return that exact result.
4. **If no row exists yet, do not assume rollback:** the old transaction may still be running. When continuing, reuse `R` in a unique-constrained insert; conflict arbitration will resolve once the old transaction commits or rolls back.
5. **If lock timeout, DB unavailability, or insufficient information occurs:** return an unknown/pending status and keep reconciling later within bounded deadlines/backoff.
6. **Record the decision trail:** `request_id`, failure scenario, check timestamp, retry count, verified outcome, and evidence source. Avoid logging sensitive details such as account numbers or credentials unnecessarily.

An API might return these outcomes:

| API Response | System-Defined Meaning |
|---|---|
| `200 OK` or `201 Created` | Confirmed success outcome and can return a durable reference ID. |
| `409 Conflict` | Same request key with different payload, or business conflict needing a distinct response. |
| `202 Accepted` with `request_id` and status lookup path | System accepted the request or cannot yet determine the final outcome; **does not promise** the transaction committed or is still running. |
| `4xx` definite business error | Invalid data or a recorded/verified rejection decision. |
| `5xx` / timeout without final outcome | Client must assume the outcome **may have occurred** and retry only with the same idempotency key. |

HTTP status codes are API design choices; what matters is a **clear contract**: a "pending/unknown" status must never be presented as a completed transaction. If exposing `GET /transfers/{request_id}`, enforce authentication and authorization so users cannot probe other users' outcomes by UUID.

### 7.1. How Long Should Idempotency Keys Be Retained?

Keys must remain stored **at least as long as the system may receive replays of the same request or need to reconcile outcomes**, per API contract and business retention rules. Deleting keys too early lets a late retry create a duplicate effect. For financial or critical operations, maintain durable transaction history and audit retention policies; if older records are archived, design key-recognition mechanisms accordingly.

Do not assume a 24-hour TTL fits every system. Choosing TTL requires considering client retry windows, queues, offline/mobile clients, incident recovery, and legal retention obligations. A UUID key never replaces authentication/authorization; possessing someone else's key must not grant permission to view or execute their operation.

## 8. How Far Can "Exactly Once" Be Guaranteed?

Within **a single database**, a unique key plus a transaction and co-located outcome record can achieve a business effect **at most once per request key**. However:

- You cannot guarantee a network/HTTP message is delivered **exactly once**; clients may resend, time out, and receive duplicate responses.
- A database transaction **does not automatically cover** external payments, emails, event buses, or other databases.
- "Executed once" at the handler is not "created one effect"; applications must tolerate handlers running multiple times.

To emit events after commit, use a **transactional outbox**:

```sql
CREATE TABLE transfer_outbox (
    event_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE
        REFERENCES transfer_request(request_id),
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    delivered_at TIMESTAMPTZ
);

-- In the SAME transaction as the successful transfer:
INSERT INTO transfer_outbox
    (event_id, request_id, event_type, payload)
VALUES
    ('00000000-0000-4000-8000-000000000043',
     '00000000-0000-4000-8000-000000000042',
     'TRANSFER_SUCCEEDED',
     '{"request_id":"00000000-0000-4000-8000-000000000042"}'::jsonb);
```

A background worker reads committed outbox rows and publishes events. If the worker sends successfully and crashes before marking `delivered_at`, the event may be resent: consumers must handle it idempotently by `event_id`/`request_id`. `UNIQUE(request_id)` in the outbox table fits this **example model of one event per transfer**; systems emitting multiple event types for one transaction need a different business key.

When calling a **payment provider**, use the provider's own idempotency key if supported, store the reference ID, and implement their status-query flow. When connection drops during a payment API call, reconcile against the provider's state before automatically charging again. Your database and the provider can have two separate "commit outcomes"; a key in your internal table does not prove the provider never received the request.

## 9. COMMIT Durability and the Difference Between Acknowledgment and Storage

Indeterminate commit status is an **outcome-observation problem**, whereas post-commit durability relates to storage and recovery configuration:

- PostgreSQL relies on **WAL (write-ahead log)** and disk sync mechanisms to persist commits per configuration.
- When `synchronous_commit` is configured differently, the meaning of when the client receives acknowledgment versus local durable flush or standby acknowledgment also changes.
- Asynchronous replication can leave a transaction acknowledged by the primary **absent from a standby** promoted after a crash; that is a separate RPO/failover concern.
- On server crashes, recover/reconcile from durable transaction records and the actual timeline, never assuming "HTTP returned 200 so every replica has the data."

Do not alter `synchronous_commit` or replication policies just to mask lost-response issues. Even when a commit is durably acknowledged per configuration, **acknowledgment packets can still be lost on the network**. Idempotency and reconciliation remain necessary.

## 10. Testing Failures at the Commit Boundary

Tests must distinguish database errors **before commit**, errors at commit, and errors **after commit but before returning the HTTP response**. Randomly cutting the network without timing synchronization may never hit the right scenario.

| Scenario | How to Simulate | What to Verify |
|---|---|---|
| Write error before `COMMIT` | Intentionally violate a constraint between writes | Transaction rolls back, no partial effects, uncommitted key is gone. |
| Two concurrent requests with same `request_id` | Two distinct connections/transactions inserting `transfer_request` simultaneously | Only one effect; the other request reads the outcome after conflict resolution. |
| DB commits then HTTP response is lost | Server finishes commit, intentionally drop before sending response | Client retries with same key; no second transfer created. |
| Connection lost right as client awaits `COMMIT` | Fault injection via proxy/network or test hook on commit path | Client outcome stays unknown until reconciled; do not infer rollback from IOException/SQLException. |
| Server rolls back before commit applies | Trigger an error with provable rollback/abort | Retry with same key can proceed when appropriate; only one final outcome commits. |
| Same key with different payload | Resend with altered amount/source/destination | Rejected as conflict; never mistakenly return outcome for new payload. |
| Unable to query after failure | Cut reconciliation connection as well | System keeps unknown/pending, creates no new key; bounded reconciliation retries. |
| Payment provider executed but backend lost connection | Simulate provider saving command then dropping response | Reconcile by provider transaction/idempotency key; never double-charge. |

Verify **invariants after every final outcome**: total balance before/after, two matching ledger entries, exactly one `transfer_request` per `request_id`, and identical returned results across retries with matching payload. A test that only checks "API returned 500" proves nothing about safety.

In operations, monitor commit-time connection failure rate, unknown-outcome request count, reconciliation duration, retry counts, payload-conflict counts on idempotency keys, and replayed outbox events. Alert on requests exceeding reconciliation deadlines instead of letting "pending" records sit forever with no owner.

## 11. Common Mistakes

| Error-Prone Handling | Why It Is Dangerous | Better Approach |
|---|---|---|
| Assuming rollback on `SQLException` at commit | DB may have committed and only lost the response | Record outcome unknown, verify via durable state. |
| Resending operation with a new `request_id` | Can create a second transfer/order | Resend with the original key and original payload. |
| Checking `SELECT` once and creating a new request if absent | Old transaction might still be in flight before commit | Keep the same unique key; let DB arbitrate or continue reconciling. |
| Using `synchronized` in one Java app | Does not coordinate across instances, workers, or processes | Shared DB unique constraint; proper transaction boundaries. |
| Writing `transfer_request` in another transaction after committing funds | Funds may transfer without any request trace | Write effect, ledger, status, and outbox in the same transaction. |
| Storing `request_id` solely in an in-memory RAM cache | Cache loss or restart forgets processed requests | Use durable constraints and outcomes in persistence. |
| Reusing a key with a different payload | Can return old outcome for an unrelated operation | Compare normalized payload, return conflict error. |
| Auto-retrying all error types | Business errors loop forever; external retries duplicate effects | Classify errors; retry conditionally with deadlines. |
| Catching errors inside `@Transactional` thinking it covers commit | Commit can happen when the proxy exits the method | Orchestrate errors and reconciliation outside the transaction. |
| Confusing at-least-once delivery with exactly-once effect | Messages/outbox items can be redelivered | Idempotent consumer, durable processed-state tracking. |

## 12. Practice Lab: Handling a Transfer With an Indeterminate Outcome

**Context:** a user submits a 200,000 transfer with `request_id = R`. Both balance updates and ledger entries run in one transaction. The PostgreSQL connection drops right as the backend waits for the `COMMIT` response. The client does not know the outcome and automatically retries after 2 seconds.

**Lab requirements:**

1. Create `account`, `transfer_request`, and `transfer_entry` tables with `PRIMARY KEY(request_id)` and appropriate `CHECK`/FK constraints.
2. Write a `@Transactional` service handling a transfer, storing `request_id` and final state in the same transaction as account updates.
3. Open two independent connections to run concurrently with **the same key**; prove two successful transfers cannot happen for one `request_id`.
4. Simulate commit succeeding while the HTTP response is lost; resend with the same key and compare balances, ledger entries, and transfer rows before/after retry.
5. Simulate a rollback failure before commit; verify the same key can be re-processed safely with no partial data left behind.
6. Resend the same key with a different amount and verify the API returns a conflict error.
7. Implement a status lookup endpoint by `request_id`, with auth/access control, returning `SUCCEEDED`/`REJECTED` or an unknown status per available evidence.
8. Mark cases **unable to reconcile because the database is unavailable** as unknown/pending and design a tracking mechanism until resolved.

**Self-check questions**

1. Why does Java receiving an exception from `Connection.commit()` not prove the DB rolled back?
2. If `SELECT transfer_request WHERE request_id = R` returns empty after a timeout, may the application generate a new request `R2`? Why or why not?
3. Why must idempotency keys live in the database rather than only in RAM?
4. When a retry with the same `R` arrives while the first transaction has not yet committed, how do the unique constraint and `ON CONFLICT` handle it?
5. Why should a `REJECTED` state sometimes be persisted as a final outcome instead of rolling back the entire request record?
6. Which transaction outcome must reside in the same transaction so retries do not re-execute the effect?
7. Why can adding `@Retryable` directly onto a `@Transactional` method without controlling proxy order lead to wrong behavior?
8. If an email is sent or a payment provider is called inside a transaction and commit fails, can rollback revoke the external effect?
9. How does losing the HTTP response **after commit** differ from losing the DB connection **during commit** on the server side? Why does the client still need idempotency in both cases?
10. Why are WAL/replica confirmation and reconciling outcomes by request ID related problems that do not replace one another?

## Takeaways

**Losing connection during commit does not mean the transaction failed.** The database may have committed while Java sees only a timeout or network error. Distinguishing **confirmed commit**, **confirmed abort/rollback**, and **indeterminate** outcomes is the first prerequisite for proper retry handling.

For operations that must not execute twice, put a **durable idempotency key** in your schema, save payload and outcome in the **same transaction** as the business effect, and use a new connection to reconcile when responses are lost. Without sufficient evidence, keep using the **same key** via unique conflict arbitration or return a verifying status; never create a new transaction simply because an answer was not received. External side effects require an outbox, receiver-side idempotency, and dedicated reconciliation workflows.
