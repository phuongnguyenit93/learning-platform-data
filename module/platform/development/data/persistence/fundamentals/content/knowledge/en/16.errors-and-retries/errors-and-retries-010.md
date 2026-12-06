# State Reconciliation After Ambiguous Write Outcomes

In the **Errors and Retries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, there is a situation more dangerous than a SQL statement returning an explicit error: **the Java application sends a write operation, yet loses the response before knowing whether the transaction committed**. Treating every timeout as a failure and rewriting from scratch can debit money twice, create two orders, or submit the same job multiple times. Conversely, treating a timeout as success can falsely claim a change was saved when it never was.

The solution is **state reconciliation**: using a stable business identifier to check durably persisted outcomes, distinguishing confirmed outcomes from still-uncertain states, and only then deciding whether to answer the user or retry. This is an essential skill when designing Java persistence boundaries, handling connection failures, transactions, isolation, and durability.

## 1. When Does a Write Outcome Become Ambiguous?

Suppose an API transfers 500,000 VND from account A to B. The application has executed the update statements and sent `COMMIT`. Immediately afterward, the TCP connection drops:

```text
Java Application               Database
     |                            |
     | BEGIN                      |
     |--------------------------->|
     | UPDATE A, UPDATE B         |
     |--------------------------->|
     | COMMIT                     |
     |--------------------------->|
     |                       WAL written
     |                       COMMIT completed
     |               X  Connection lost before response
     |<--------- missed ACK ------|
     |
     | SQLException / timeout
     | Yet the transaction may HAVE COMMITTED!
```

The application knows only that **it did not receive confirmation**. That is different from **the database rejecting or rolling back**. After a connection error, any of these realities may hold:

| Possibility | Reality at Database | Observed by Application |
| --- | --- | --- |
| Request never reached server | No transaction executed | Timeout/network error |
| Server received request but failed before commit | Transaction rolled back or did not finish | Timeout/connection error |
| Server still processing when connection dropped | Transaction may still be running or resolving | Timeout/connection error |
| Server committed successfully but ACK was lost | Changes committed per durability policy | Timeout/connection error |
| Server committed, then failover occurred | Outcome depends on replication policy and promoted node | Timeout, interruption, or seemingly inconsistent reads |

These cases can look **identical from the client's perspective**. Thus, an I/O exception is not strong enough evidence to conclude the operation failed.

`COMMIT` is not the only source of ambiguity. Calling database APIs in auto-commit mode lets a single `INSERT` or `UPDATE` commit right before the statement's response is lost. For writes through message brokers or external services, ACKs can go missing in the exact same way.

## 2. Three Outcome Categories to Distinguish

A system with clear recovery mechanics should distinguish at least three categories:

| Category | Meaning | Handling |
| --- | --- | --- |
| **Confirmed succeeded** | Evidence from an authoritative data source proves the operation committed. | Return the stored outcome; do not repeat side effects. |
| **Confirmed rejected/failed** | Evidence proves the operation was not accepted—e.g., a durably stored rejection or a confirmed transaction rollback. | Return the reason; create a new request only if business rules allow. |
| **Unknown / indeterminate** | Client lacks reliable evidence for either of the two cases above. | Reconcile, perform bounded waits, or retry with the **same identifier** through a safe protocol. |

**An unknown state is a valid outcome in a distributed system.** Never force the program to turn it into `SUCCESS` or `FAILED` just to return HTTP 200 or 500 faster.

An API-layer model can separate **processing** from **indeterminate**:

```text
                  POST operation with request_id
                              |
                              v
                      RECEIVED / PROCESSING
                         /           \
                        v             v
                  APPLIED          REJECTED
                       \             /
                        \           /
                 Durable final state

If ACK lost or lookup source unavailable:
  UNKNOWN → reconcile → APPLIED / REJECTED / remain UNKNOWN
```

`RECEIVED`, `PROCESSING`, or `UNKNOWN` may be **application orchestration states**; they do not necessarily represent committed rows in the database. When persisting intermediate states, define who is allowed to take over abandoned requests and when processing leases expire.

## 3. Reconciliation Requires a Stable Business Identifier

Before sending a write command, the client or API layer must create a **unique request identifier** (*request ID* or *idempotency key*). This identifier represents **one business intent**, such as "transfer 500,000 VND from A to B once."

Example HTTP request:

```http
POST /transfers HTTP/1.1
Idempotency-Key: 18d7e862-283a-4ae1-9d52-b2a277d1f96d
Content-Type: application/json

{
  "fromAccount": 101,
  "toAccount": 202,
  "amount": "500000.00"
}
```

If the client hits a timeout, **the retry must reuse this exact identifier and the exact same business payload**. Generating a fresh random ID on each retry makes the server see distinct requests and can execute the transfer multiple times.

A good idempotency key has these properties:

1. **Stable across attempts:** generated before the first send; persisted across application restarts if recovery is required.
2. **Unique within a clear scope:** system-wide or scoped by tenant/account per design; database has a matching `UNIQUE` or `PRIMARY KEY`.
3. **Bound to request content:** if the same key arrives with a different amount or accounts, reject and report conflict; never silently apply new content.
4. **Durably persisted with the business outcome:** not held only in RAM or a Redis cache that can be lost before reconciliation.
5. **Has a retention policy:** retention must cover maximum retry windows, queue delays, and dispute/audit periods; financial transactions may require longer history.

**Request ID differs from trace ID.** Trace IDs help search logs and follow a single call path, yet each retry can have its own trace ID. Request ID ensures **the business operation is not executed twice**.

Never use bare timestamps, per-process local counters, or IDs regenerated after restarts as deduplication keys unless guaranteed unique across the system.

## 4. Persist the Evidence and Business Changes in the Same Transaction

Reconciliation is trustworthy only if the **outcome record** and the **business mutation** share the same commit fate. Suppose balance updates commit first, while the operation status row is written in another transaction:

```text
Transaction 1: debit, credit → COMMIT
Application crashes
Transaction 2: INSERT request_status → never ran
```

On retry, `request_status` is missing; the system may transfer money **a second time**. That is a reconciliation-point design bug.

A more reliable pattern is:

```text
One database transaction
  ├─ Deduplicate via UNIQUE(request_id)
  ├─ Write outcome / processed-intent record
  ├─ Mutate business data
  └─ (If needed) write outbox event
          |
          v
      COMMIT all together
```

If the transaction rolls back, neither the outcome record nor the business changes exist. If it commits, both appear together from a consistent committed point of observation. This **does not turn two databases or an external API into a single transaction**; atomicity covers only the resources managed within that same transaction.

### Example Table Design in PostgreSQL

Suppose this is an internal transfer between two accounts in **the same database**:

```sql
CREATE TABLE accounts (
    id      BIGINT PRIMARY KEY,
    balance NUMERIC(19, 2) NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_operations (
    request_id        UUID PRIMARY KEY,
    from_account_id   BIGINT NOT NULL REFERENCES accounts(id),
    to_account_id     BIGINT NOT NULL REFERENCES accounts(id),
    amount            NUMERIC(19, 2) NOT NULL CHECK (amount > 0),
    status            TEXT NOT NULL
                      CHECK (status IN ('APPLIED', 'REJECTED')),
    rejection_code    TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account_id <> to_account_id),
    CHECK (
        (status = 'APPLIED' AND rejection_code IS NULL)
        OR
        (status = 'REJECTED' AND rejection_code IS NOT NULL)
    )
);
```

This is an illustrative schema for learning transactions, not a complete accounting ledger. Real financial systems also need immutable ledgers, access control, limits, audits, currency rules, and balance reconciliation.

In this table, a **committed row** with `APPLIED` means the transfer succeeded; a committed row with `REJECTED` means the request was declined under a specific rule. `request_id` is the unique key, and `from_account_id`, `to_account_id`, and `amount` let you re-verify parameters when the same key is resent.

### Write Workflow With Duplicate Protection

The application uses one transaction and runs the steps below. The `if/else` branches are **application logic**, not monolithic SQL:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

INSERT INTO transfer_operations (
    request_id, from_account_id, to_account_id,
    amount, status, rejection_code
)
VALUES (
    :request_id, :from_id, :to_id,
    :amount, 'REJECTED', 'INSUFFICIENT_FUNDS'
)
ON CONFLICT (request_id) DO NOTHING
RETURNING request_id;
```

**If the INSERT returns 0 rows:**

- Another transaction already accepted or is resolving the same key. In PostgreSQL, the unique check may **wait** for the competing transaction to finish.
- End the current transaction and **query by `request_id` on the primary** in a fresh statement, then verify whether the business parameters match.
- If parameters match, return the **committed outcome**. If they differ, return an **idempotency key conflict**. If no reliable outcome can be read, the state remains **unknown** and requires continued reconciliation.

**If the INSERT returns 1 row:** the application owns the key in the current transaction; execute the conditional balance update:

```sql
UPDATE accounts
SET balance = balance - :amount
WHERE id = :from_id
  AND balance >= :amount;
```

If that statement updates **0 rows**, the database did not debit funds. The application can `COMMIT` the transaction with the `REJECTED / INSUFFICIENT_FUNDS` record already inserted, making the rejection a **stable final outcome** for that `request_id`. Resending the same key still receives the rejection, even if the account is topped up later. If the product wants the user to try again after depositing funds, that must be **a new intent with a new request ID**.

If that statement updates **1 row**, continue:

```sql
UPDATE accounts
SET balance = balance + :amount
WHERE id = :to_id;
-- Require exactly 1 row; otherwise ROLLBACK.

UPDATE transfer_operations
SET status = 'APPLIED', rejection_code = NULL
WHERE request_id = :request_id;
-- Require exactly 1 row in the same transaction.

COMMIT;
```

If any mandatory step fails, **roll back the entire transaction**, including both the `transfer_operations` row and the debit. The row initially inserted with `REJECTED` is **uncommitted**, so other transactions never observe a bogus rejection while the transfer is still executing.

Several important details:

- `:request_id`, `:from_id`, `:to_id`, and `:amount` are **bound parameters** passed via PreparedStatement or a SQL library; never concatenate user strings.
- Foreign key constraints in the example ensure both accounts exist when creating the operation. Authorization and limit checks remain business logic.
- Every SQL statement must use the **same connection/transaction**. Never borrow a new connection to write the outcome record after committing balance changes.
- `ON CONFLICT DO NOTHING` is only a deduplication tool; **checking fields on key collision** is what prevents reusing a key for different content.
- If storing additional transfer history or outbox events, write them in the same transaction before `COMMIT`.
- This deduplication guarantees behavior within **one primary/database with proper uniqueness and durability**. It does not automatically prevent data loss during failover to a replica missing the commit.

## 5. When a Commit Response Is Lost, How Should You Reconcile?

Suppose the client misses the ACK after the first send with `request_id = X`. Safe reconciliation starts by **querying an authoritative data source**, not relying on RAM variables from the old request:

```text
Client times out after write request X
              |
              v
Query status of X from a read source with suitable consistency
              |
       +------+-------+
       |              |
   Row found      No row found yet
       |              |
       v              v
Compare params    Do not immediately conclude failure
       |              |
  +----+----+         v
  |         |     Transaction may still be in-flight,
Match     Differ  replica lagging, or failover happened
  |         |         |
  v         v         v
Return   Reject   Retry with SAME request_id
commit-  key      through deduplication protocol,
ted      mismatch or keep waiting/reconciling
outcome           within finite deadline
```

**Committed APPLIED row found** with matching parameters: return success from the existing record without re-running the transfer. **REJECTED row found**: return the stored rejection reason. **Row found with different parameters**: return a conflict; do not reuse that key for a new request.

**No row found** only means "no committed outcome visible on the queried source"—it **does not prove the initial write rolled back**. The old transaction might still be running or the read view might not see the commit yet. Thus, the next step must be **safe even if the prior write actually succeeded**.

With the schema in Section 4, retrying with the **same request ID on the primary** passes through the same database's unique constraint. If the prior attempt committed, the new request will not re-run updates; if the prior attempt never committed, one request can execute the business logic. If the earlier transaction still holds the unique lock, the later request may wait or time out and stay in an unknown state.

### Choosing the Right Read Source During Reconciliation

In systems with asynchronous replicas, querying a read replica and seeing "no request X" **does not prove** the primary did not commit. The replica may simply be lagging.

Guidelines:

1. When determining the **final outcome of a write operation**, prefer the primary or a read path configured with appropriate freshness/consistency guarantees.
2. If you must read a replica, use a mechanism to **wait for a known WAL/LSN position or commit watermark** before interpreting results; exact mechanisms depend on DBMS and topology.
3. During failover, verify the new primary contains committed writes within your commitment scope; with asynchronous replication, a commit acknowledged on the old primary **can be lost** once the old primary becomes unreachable.
4. Never claim "exactly once across all disasters" just because one node has a unique key; durability and multi-node replication policies still govern survival.

In standard PostgreSQL, a new query at `READ COMMITTED` on the primary sees data committed before that statement's snapshot. However, if the originating transaction is **still running**, the status query will not see it yet; run bounded reconciliation loops or let a retry with the same key meet the unique constraint.

## 6. Java/JDBC: Writing and Querying by the Same Request ID

The next example shows how to structure the persistence API. First, separate the outcome-lookup query from the write operation; it must connect to the **authoritative primary**, rather than accidentally routing to a read replica just because it is a `SELECT`.

### 6.1. Reading a Committed Outcome Record

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.UUID;
import javax.sql.DataSource;

public final class TransferReconciliationRepository {
    private final DataSource primaryDataSource;

    public TransferReconciliationRepository(DataSource primaryDataSource) {
        this.primaryDataSource = primaryDataSource;
    }

    public record StoredOutcome(
            UUID requestId,
            long fromAccount,
            long toAccount,
            BigDecimal amount,
            String status,
            String rejectionCode
    ) {
        public boolean matches(long from, long to, BigDecimal requestedAmount) {
            return fromAccount == from
                    && toAccount == to
                    && amount.compareTo(requestedAmount) == 0;
        }
    }

    public Optional<StoredOutcome> findCommitted(UUID requestId)
            throws SQLException {
        String sql = """
            SELECT request_id, from_account_id, to_account_id,
                   amount, status, rejection_code
            FROM transfer_operations
            WHERE request_id = ?
            """;

        // DataSource configured to route to primary.
        try (Connection connection = primaryDataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, requestId);
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new StoredOutcome(
                        (UUID) rows.getObject("request_id"),
                        rows.getLong("from_account_id"),
                        rows.getLong("to_account_id"),
                        rows.getBigDecimal("amount"),
                        rows.getString("status"),
                        rows.getString("rejection_code")
                ));
            }
        }
    }
}
```

This Java example uses `record` and text blocks. `Optional.empty()` means **no committed row was visible at query time**. Never convert it automatically into "the old transaction definitely failed." If the reconciliation query itself throws `SQLException`, the state remains **unknown**; handle the read failure and perform bounded retries.

In multi-tenant systems, queries must enforce appropriate ownership/tenant filters; never allow users to guess someone else's `request_id` to read transfer outcomes. Parameter comparison in `matches()` should also use normalized monetary representations and check every business field that affects the outcome.

### 6.2. Exception Handling at the Commit Boundary

JDBC pattern for a write transaction:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // 1. Register request_id via UNIQUE inside this transaction.
        // 2. Handle duplicate branch: do not re-execute business logic.
        // 3. Mutate data, write status, and write outbox if needed.
        connection.commit();
        // Only here is commit confirmed by the server.
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback(); // Attempt cleanup of unfinished transaction.
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

**Critical decision note:** `rollback()` after a `commit()` error is best-effort cleanup, **not proof the earlier commit did not occur**. The application layer must recognize connection drops/timeouts around commit time and route the request into reconciliation rather than re-running business logic with a new ID.

A transaction explicitly rejected by the database with a serialization error or deadlock typically needs rollback and retrying the **entire transaction**. **Lost commit ACKs** are different: check by request ID or use a sufficiently strong idempotent protocol before retrying.

### 6.3. Reconciliation Orchestration Logic

The pseudocode below highlights the difference between **observing state** and **re-executing business logic**:

```text
reconcile(request_id, original_payload):
    retry_budget = finite

    while retry_budget remains:
        try reading from authoritative primary source
        if committed outcome found:
            if payload differs: return CONFLICT
            if APPLIED: return APPLIED from existing record
            if REJECTED: return REJECTED from existing record

        if no outcome found yet:
            may re-call submit(original_payload, SAME request_id)
            submit must enforce UNIQUE(request_id) inside write transaction
            and produce no extra side effects if request_id already exists

        if timed out, network errored, or transaction still running:
            wait with backoff + jitter, then keep reconciling

    return UNKNOWN / PROCESSING with request_id and status lookup endpoint
```

In production, set an **overall deadline**, cap query attempts, cap submit attempts, bound lock waits, protect against an unavailable primary, and support resuming reconciliation after process restarts. Never hold a JDBC connection open across wait intervals between reconciliation attempts.

## 7. Setting Retry Rules by Error Type

Not every SQL error needs a retry, and not every unknown outcome is safe to retry freely:

| Situation | What Can Be Concluded | Handling |
| --- | --- | --- |
| Business check declines and `REJECTED` commits | Final state exists | Return rejection by request ID; do not resubmit as new operation. |
| Duplicate `request_id` | Key was or is being used by another transaction | Wait/reconcile and compare payload; never overwrite old data. |
| PostgreSQL `40001` (*serialization_failure*) | Transaction rejected and must re-run | Roll back, bounded retry of entire transaction keeping same request ID. |
| PostgreSQL `40P01` (*deadlock_detected*) | Database aborted a conflicting transaction | Roll back and consider retrying entire transaction if business-safe. |
| Definite validation/constraint violation | Data invalid under constraints | Return appropriate error; create a new request only after fixing data. |
| Pool connection acquisition timeout before starting SQL | Connection never borrowed for this attempt | Can try again later while keeping a stable request ID. |
| Connection drop or timeout while sending writes/commit | May not have run, rolled back, still running, or committed | Reconcile and retry only through an idempotent protocol. |
| Reconciliation query cannot reach primary | Outcome unknown | Keep `UNKNOWN`, do not flip to `FAILED`. |
| Replica lacks row while primary has it | Replica is lagging | Never conclude failure from a replica. |

Some drivers/gateways provide specific SQLSTATEs or error codes, yet **never infer exact commit state solely from a network exception message**. The same timeout can appear at completely different points on the wire.

### What Conditions Make Retries Safe?

- **Same intent:** request ID and payload remain unchanged; never create a new request simply because an ACK was missed.
- **Durable deduplication constraint:** database rejects or identifies the same key right inside the transaction.
- **No uncoordinated side effects before knowing the outcome:** sending emails, calling payment gateways, or publishing messages require dedicated coordination.
- **Limits and backoff:** avoid overloading an impaired system; factor in pool, query, and HTTP timeouts.
- **A way to query outcomes:** if clients cannot look up status by request ID, users are tempted to resubmit as a fresh request.
- **Monitoring and alerting:** expired `UNKNOWN` requests need takeover/reconciliation workflows or manual intervention.

## 8. Be Careful With Pre-Committed PROCESSING States

Some systems choose to write a `PROCESSING` record in a separate transaction, then call another service, and finally update to `SUCCEEDED` or `FAILED`. This pattern is not wrong, yet **a durably persisted PROCESSING state proves neither that the external effect happened nor that it did not**.

Dangerous example:

```text
T1: INSERT operation(status='PROCESSING'); COMMIT
T2: call payment gateway; gateway may have captured funds
App crashes before UPDATE operation(status='SUCCEEDED')
```

After restart, status stays `PROCESSING`. Automatically "re-processing every PROCESSING item" with a new charge request can double-charge customers.

To design safe worker takeover, you need:

1. **Time-bounded leases/ownership** or locking so multiple workers do not process one operation concurrently.
2. **A stable request ID sent to external systems**, if those systems support idempotency.
3. **An external status-lookup API** to reconcile when responses are lost.
4. **Conditional state transitions** and rules for expired operations; never treat "lease expired" as proof the external side did not execute.
5. **A durable final outcome record** that cannot be overwritten by a slow old worker after another worker already finished.

When work can finish inside **one transaction on the same database**, the Section 4 pattern is simpler because it avoids committing an intermediate state and recovering mid-flight.

## 9. When the Operation Also Involves Payment APIs or Message Brokers

Database atomicity **does not cover** an independent payment API, email service, or message broker.

### 9.1. Charging via an External Provider

Suppose the charge step uses a provider supporting idempotency keys and a transaction-status API:

```text
Ordering App
    |
    +-- Create stable order_id / payment_request_id
    |
    +-- Call provider with payment_request_id
    |        |
    |        +-- Provider executes, ACK is lost
    |
    +-- Unsure whether payment was captured
             |
             +-- Query provider by payment_request_id
             +-- If still unknown: retry with same ID per provider contract
             +-- Save final outcome in application's database
```

Read the provider's contract for **idempotency key scope and TTL**, transaction states, retries, and webhooks. Never assume every API enforces exact single charging across arbitrary time windows. If a provider lacks reliable reconciliation, `UNKNOWN` requests may require manual operations review before retrying an action that could charge again.

If a webhook arrives before the API response or is delivered multiple times, handle webhooks by **unique event ID or transaction ID** and enforce valid state transitions. Never let an old webhook overwrite a newer state.

### 9.2. Publishing Events After Commit and Transactional Outbox

If an app commits an order and then calls `broker.publish`, there is a gap:

```text
Order COMMIT succeeds
Application crashes
OrderCreated never sent to broker
```

**Transactional outbox** stores business data and the pending outbound event inside **one database transaction**:

```sql
CREATE TABLE outbox_events (
    event_id    UUID PRIMARY KEY,
    request_id  UUID NOT NULL,
    event_type  TEXT NOT NULL,
    payload     JSONB NOT NULL,
    sent_at     TIMESTAMPTZ
);

-- Inside the same transaction applying business logic:
INSERT INTO outbox_events (
    event_id, request_id, event_type, payload
)
VALUES (
    :event_id, :request_id, 'TransferApplied', :event_payload
);
```

A worker reads the outbox to send messages. If it sends successfully and crashes before marking `sent_at`, it may resend. Thus consumers must **handle events idempotently by event ID**. An outbox prevents dropping events when an app crashes after commit, though it does not by itself guarantee broker/consumer single-delivery on every failure path.

### 9.3. Sagas and Per-Step State

When a workflow spans independent systems like inventory hold → payment capture → shipment creation, persist **per-step state** and a cross-cutting ID. If step two has an unknown outcome, never immediately run compensation or re-run payment before reconciling. In distributed systems, "global rollback" may not exist; use workflows, conditional compensations, and per-step idempotency.

## 10. Designing APIs So Clients Can Resume When Outcomes Are Unknown

A good API for side-effecting writes lets clients **retrieve outcomes by request ID**:

```http
POST /transfers
Idempotency-Key: 18d7e862-283a-4ae1-9d52-b2a277d1f96d

GET /transfer-operations/18d7e862-283a-4ae1-9d52-b2a277d1f96d
```

One status mapping option:

| Business Outcome | Potential HTTP Status | Returned Body |
| --- | --- | --- |
| Applied | `200 OK` or `201 Created` per contract | `requestId`, `status=APPLIED`, transaction reference |
| Rejected | `200` with business result or appropriate `4xx` | `requestId`, `status=REJECTED`, reason code |
| Processing / pending reconciliation | `202 Accepted` | `requestId`, status, polling URL or `Retry-After` |
| Same idempotency key with different payload | `409 Conflict` is one option | Conflict code, do not apply different request |
| Unable to query status due to DB interruption | `503` or `504` depending on layer and contract | Stable request ID and guidance to keep reconciling |

These are **API design suggestions**, not a single mandatory HTTP mapping. What matters is that clients **never interpret a network error or `5xx` as proof the operation definitely did not run**. On timeout, clients must preserve the request ID.

If an API returns `202` while a worker has not finished, the lookup endpoint must have consistent semantics and authorization protection. Never allow another user's operation to be read via a guessable URL.

User interfaces should also display "Checking result" while inconclusive rather than showing "Failed" and letting the user resubmit with a brand-new key. For sensitive workflows, prolonged states need a support/reconciliation path.

## 11. Conditions for Reliable Reconciliation After Failover

Reconciliation is often described against a stable primary. During server outages, revisit the definition of "authoritative source":

- A **durable commit on one node** does not guarantee an asynchronous replica received that commit.
- If the application reported success on the old primary yet failed over to a lagging replica, both `transfer_operations` and business mutations can vanish on the new primary.
- Not finding a request after failover can be **loss of an acknowledged commit**, not merely "the initial send never arrived."
- To guarantee no acknowledged transactions are lost across a specific failover class, you need appropriate replication/synchronous acknowledgment policies, primary election rules, and durability settings.
- Backups, point-in-time recovery, independent logs, and reconciliation with external systems aid disaster recovery, yet do not replace real-time synchronous guarantees.

If a system has two primaries able to accept writes concurrently without proper consensus/exclusivity, the same request ID could be accepted twice on split branches. A unique key **on one machine** does not automatically prevent duplicates **across split primaries**.

Therefore, whenever architecture docs mention "idempotent retry," document the **idempotency scope**, where keys live, which failover modes are protected, and state retention durations.

## 12. Observability, Periodic Reconciliation, and Rescuing Stuck Requests

To know whether a system truly handles network errors properly, measure **unresolved business operations**, not just SQL errors.

| Metric or Signal | What to Watch |
| --- | --- |
| Requests ending in `UNKNOWN` | How many write outcomes remain unconfirmed? |
| Age of `UNKNOWN/PROCESSING` requests | Are operations hanging longer than business deadlines? |
| Retries per `request_id` | Are there retry loops or excessive client pressure? |
| `APPLIED/REJECTED` outcomes after reconciliation | Is automatic recovery effective? |
| Same-key different-payload conflicts | Are clients misusing or reusing keys improperly? |
| Commit-time network errors and primary lookup failures | Where along the write path are failures happening? |
| Replication lag, failovers, and primary availability | Are missing outcomes caused by stale read sources? |
| Outbox pending and consumer duplicate counts | Are external events delivered and deduplicated properly on retry? |

Logs should capture `request_id`, transaction ID, error/SQLSTATE codes, key timestamps, and handling steps; avoid logging secrets, card data, or unnecessary personal data. Traces can include spans for `submit`, `commit`, `reconcile`, and `retry` to tell attempts apart.

A periodic reconciliation job can find expired intermediate operations, acquire leases, and query authoritative sources. The job itself must be **idempotent**, concurrency-bounded, and stop when success and failure cannot be distinguished.

Systems also need a **manual intervention path** when external sources provide unreliable status, data was lost during failover, or invariants broke. Reconciliation is not always solvable with a single `SELECT`.

## 13. Deliberately Testing Failure Windows

A test verifying only that `COMMIT` succeeds in the absence of faults misses the hardest scenarios. Build scenarios with the **same request ID** and verify final business state:

| Fault Injection Point | Possible Outcome | What to Prove |
| --- | --- | --- |
| Before request reaches database | No transaction | Retrying with same ID executes once. |
| After `INSERT transfer_operations` and before balance update, then roll back | No committed outcome row, no balance change | No bogus success trace or partial update left behind. |
| After debiting A and before crediting B, then roll back | Entire transaction rolls back | Total balances remain unchanged. |
| After commit succeeds and before sending ACK | Final outcome exists on primary | Reconciliation returns old result; never debits twice. |
| Two requests with same ID arrive concurrently | One transaction gets write ownership; the other waits or gets conflict | Side effect never runs twice. |
| Same ID with different amount or accounts | Payload conflict | Never returns another request's outcome as if valid for the new intent. |
| Read from lagging replica | New record not visible yet | Never concludes failure based on a replica. |
| Error during reconciliation query | Indeterminate | State remains `UNKNOWN`; never reports definite FAILED. |
| Lost ACK from payment provider | Provider may have captured funds | Look up by idempotency key before attempting another charge. |
| Outbox worker sends then crashes | Broker may have event, outbox unmarked | Consumer deduplicates by event ID. |
| Async failover loses ACKed commit | New primary may lack both data and record | Detect guarantee gap, trigger recovery/reconciliation process. |

### A Meaningful Concurrency Test Case

Suppose account A has 1,000,000 VND and B has 0 VND. Send **the same 300,000 VND transfer request** via two parallel clients, then drop one client's ACK:

1. Both clients use the **exact same UUID and same payload**.
2. The database must commit **one** outcome record for that UUID.
3. Valid final balances are A = **700,000**, B = **300,000**; never A = 400,000, B = 600,000.
4. The client that lost the ACK queries status, sees the committed outcome, and receives the same transaction ID.
5. Resending that UUID after an application restart still creates no new transfer.
6. Sending the same UUID with amount = 400,000 must report a **conflict**, executing no new transfer.

To reproduce in-progress cases, use synchronization barriers in tests to hold transaction A open while B attempts to INSERT the same key; verify B waits/times out cleanly and creates no duplicate outcome. When testing timeouts, watch for the fact that **client timeouts do not instantly make database transactions vanish**.

## 14. Misconceptions That Cause Severe Bugs

| Misconception | Correct Understanding |
| --- | --- |
| "Receiving `SQLException` means the database definitely did not write." | SQL may have committed before the response was lost. |
| "Calling `rollback()` after a commit error undoes everything." | If commit completed, client-side rollback cannot reverse it. |
| "Not seeing the request in cache means it never ran." | Cache may be stale or lost; an authoritative durable source is required. |
| "Replica returning 0 rows means primary did not commit." | Asynchronous replicas can lag. |
| "Retrying with a fresh UUID makes tracing easier." | A new UUID turns a retry into a brand-new business operation. |
| "`UNIQUE(request_id)` suffices even if outcome saves in another transaction after commit." | Evidence and side effects must share the same atomicity boundary, or use proper recovery protocols. |
| "`ON CONFLICT DO NOTHING` means the duplicate request always has a valid payload." | Check existing request parameters; same key with different params is an error. |
| "Empty SELECT proves the earlier transaction rolled back." | Old transaction may still be running or read source may be stale. |
| "DB idempotency makes payment APIs automatically once-only." | External systems need their own keys and reconciliation per their contract. |
| "Any expired PROCESSING state can simply be re-run." | External non-DB side effects may have run; need leases, idempotency, and outcome lookups. |
| "One successful event publish guarantees consumer processes once." | Brokers/workers can redeliver; consumers need deduplication. |
| "Async replica + unique key prevents commit loss after failover." | Unique keys do not replace durability and inter-node replication mechanisms. |

## 15. Self-Check Questions

**Question 1.** Java calls `connection.commit()` and receives a connection-lost error. May it return "transfer failed" and generate a new request ID to retry?

**No.** Commit may have completed. Reconcile using the original request ID; if resending, use the **same ID** with reliable deduplication.

**Question 2.** After the error above, querying a replica returns no `transfer_operations` row. Can you conclude the transaction did not commit?

**No.** The replica may lag. Query the primary or a read path with guaranteed freshness; even if the primary shows nothing yet, the original transaction might still be running.

**Question 3.** Why must the operation record share the same transaction as balance updates?

Because if balances commit while the operation record is not yet saved, subsequent reconciliation may assume the request was unprocessed and execute the transfer a second time.

**Question 4.** What should happen if the same request ID is resent with a different amount?

**Reject as a conflict.** Do not transfer new money, and do not return the prior request's outcome as confirmation for a different payload.

**Question 5.** If two submissions with the same request ID arrive simultaneously, why does `INSERT ... ON CONFLICT DO NOTHING` inside a transaction help?

Because the unique constraint is enforced directly in the database and coordinates competing transactions. Only one transaction can insert the row for that key; the other detects the conflict or waits and then looks up the stored outcome.

**Question 6.** A payment webhook reports success, yet the application already received the same event earlier. Should the balance be credited again?

**No.** Webhooks must be identified by event/transaction ID and processed idempotently. The same event can be delivered multiple times.

**Question 7.** A transaction committed durably on the old primary, yet the promoted async replica lacks it. What kind of failure is this?

That is a **data guarantee gap across failover**. Consult replication/ACK policies and run recovery procedures rather than naively concluding the original write never happened.

## Conclusion

**Ambiguous write outcomes do not mean failure.** When responses drop around write or commit time, applications must separate **storage reality** from **what the client knows**, then reconcile using a stable request ID and an authoritative data source.

In Java's persistence layer, a dependable design combines: **a unique idempotency key**, **an outcome record atomically committed with business logic**, **replication-aware reconciliation queries**, **bounded retries using the same ID**, and **separate mechanisms for external system side effects**. Test lost-ACK windows, concurrent transactions, and failovers to ensure operations recover cleanly without accidental errors or duplicates.
