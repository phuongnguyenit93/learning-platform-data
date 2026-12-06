# Retrying Non-Idempotent Writes After Every Timeout

In the **Design Pitfalls** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, an especially dangerous pitfall is **retrying a write operation as a brand-new request whenever a timeout occurs**. Across Java/JDBC, HTTP clients, message consumers, or payment services, a timeout usually proves only that **the caller did not receive a response within the allotted time**; it does not prove the database or receiving service never executed the work.

If the operation is cumulative or creates a new entity—debiting funds, placing an order, adjusting inventory, issuing an invoice, submitting a refund—the second attempt can produce a **second side effect**. An ACID database transaction protects the local commit, yet **cannot guarantee the caller learns the commit occurred** when the network or process fails at the exact moment of returning the response.

This lesson distinguishes **retries**, **idempotency**, **unknown write outcomes**, and **reconciliation**; it also shows how to establish safe persistence boundaries in Java using PostgreSQL, JDBC/Spring, `UNIQUE` constraints, conditional operations, and transactional outboxes. The goal is not "never retry", but **retry only under a protocol that prevents the business action from happening twice**.

## 1. A Timeout Can Hide an Already-Succeeded Write

Suppose a customer requests transferring 500,000 VND. The application sends a write command to the account service:

```text
Time            Java / Client                Database / Service
-----------------------------------------------------------------------
T0              send transfer(X, 500000) --> receives command X
T1                                              checks preconditions
T2                                              writes debit/credit
T3                                              COMMIT succeeds
T4              <----- response lost --------X  sends response
T5              timeout after 3 seconds
T6              retry transfer(Y, 500000) --> receives new command Y
T7                                              writes debit/credit 2nd time
T8                                              COMMIT 2nd time
-----------------------------------------------------------------------
Result: caller intended one transfer, DB recorded two transfers.
```

If the application assigns a new ID `Y` on retry, the database treats it as a **completely new business transaction**. Even though both individual writes satisfy ACID, the overall outcome violates the customer's intent.

**Core question:** After a timeout, does the system have evidence of *non-execution* or only the fact of *no acknowledgment received*? If only missing ACK, the status must be treated as **unknown/indeterminate** until a reliable reconciliation mechanism determines otherwise.

## 2. Distinguishing Four Outcomes Observed by Callers

| Caller Observes | What Can Be Concluded? | Action to Consider |
| --- | --- | --- |
| Success response with clear contract | Receiver confirmed outcome per API/DB contract. | Persist outcome and proceed; do not resend intent. |
| Definitive business rejection (e.g., insufficient balance) | Operation not accepted per authoritative result, if guaranteed by contract. | Return rejection; do not silently flip to success. |
| Timeout, lost connection, no response | **Uncertain** whether operation occurred. | Reconcile by operation ID; if retrying, reuse same ID with idempotency. |
| Validation error before sending request | Can confirm not sent **if call path truly halted before side effects**. | Fix request; do not treat as infrastructure failure needing retry. |

Similarly, HTTP 500 can occur **after** the database already committed (e.g., response serialization failure). HTTP 502/504 at a gateway can occur when the gateway loses contact with an upstream service that already finished. An HTTP status code **never proves by itself** that backend systems had no side effects.

With JDBC, an `SQLException` from losing connection during `commit()` can leave an unknown state. Never deduce from arbitrary exceptions that Spring or PostgreSQL definitely rolled back.

## 3. Idempotency Is a Property of Business Effects, Not Repeating API Calls

An operation is **idempotent** when executing it once or multiple times for the same intent produces the same **protected effect** as executing it once, within the defined contract. Written abstractly:

\[
f(f(s, x), x) = f(s, x)
\]

where `s` is initial state and `x` is the **same identified intent**. This expression describes primary effects; metadata like access counts, observation timestamps, or technical logs may still increment and require their own policies.

| Example | Idempotent by Default? | Conditions for Safe Retry |
| --- | --- | --- |
| `SET status = 'CANCELLED'` | Possibly idempotent in column value, not necessarily all side effects. | State guard; avoid resending emails/refunds each run. |
| `UPDATE balance = balance - 100` | **No**. | Unique operation ID and deduplicating ledger/transaction. |
| `UPDATE inventory SET available = available - 1` | **No**. | Idempotency key + reservation and stock guard. |
| `INSERT INTO orders ...` with new generated ID each call | **No**. | Stable request ID or order ID with unique constraint. |
| `INSERT ... ON CONFLICT DO NOTHING` | Avoids duplicates **on the chosen conflict key**. | Key must represent business intent and payload must be compared. |
| `DELETE WHERE id = ?` | Possibly idempotent regarding row absence. | Check triggers, audits, events, cascades, and authorization. |
| Sending "Order Placed" email | Cannot recall delivered email. | Limit repeats by message ID and define delivery semantics. |
| HTTP `PUT` | Semantically oriented toward idempotency. | Implementation must still guard side effects and concurrency. |
| HTTP `POST` | Not inherently idempotent. | Explicit `Idempotency-Key` contract or stable business identifier. |

Never classify "this SQL is idempotent" just by looking at HTTP verbs or `UPSERT` syntax. Evaluate the **complete business effect**: row writes, emitted events, invoices, payment provider calls, audit updates, and user responses.

## 4. Failure Windows Between Request, Transaction, and Response

A write command traverses multiple stages:

```text
[A] Caller generates operation ID
         |
[B] Send request over network
         |
[C] Service authenticates/validates
         |
[D] DB BEGIN / write data
         |
[E] DB COMMIT
         |
[F] Service builds HTTP/message response
         |
[G] Caller receives ACK
```

| Stage Where Failure Occurs | What Caller Can Know | Danger If Issuing New Command |
| --- | --- | --- |
| Before B, definitely unsent | Receiver received no request. | Mostly input/local errors; safe to send first attempt after fix. |
| B–C, network lost | Unknown whether receiver got it. | Task may already have started. |
| D, deterministic DB rollback | No commit for that transaction. | Side effects **outside DB** may still have happened if poorly designed. |
| E, commit ACK lost | DB **may have committed**. | Double write if retried as a new intent. |
| F–G, response lost | DB and service may have finished. | Repeats business work even though first transaction succeeded. |

In distributed systems, **indeterminate** state is not a rare edge case to ignore; it is a natural consequence of two processes being unable to reliably distinguish a finished node from an unreached or slow-responding node.

A service should not turn every timeout into `FAILED`. It needs `PENDING/UNKNOWN` and a reconciliation path against the *source of truth*.

## 5. Retry Only When You Know the Error Class and Repeatability

Not all persistence errors are transient. Examples:

| Error Type | Example | Handling Direction |
| --- | --- | --- |
| Validation/domain | Negative quantity, unauthorized purchase, missing data. | Reject deterministically; do not retry verbatim. |
| Unique violation | Duplicate request ID or business key. | Look up prior operation and compare payload; never assume every unique error is a safe retry. |
| Deadlock/serialization | PostgreSQL SQLSTATE `40P01` / `40001`. | May retry **entire transaction** within limits if safe/idempotent. |
| Network timeout after sending | No ACK returned. | Outcome unknown; reconcile, keep same operation ID. |
| Connection acquisition timeout | Pool refused connection. | If certain no SQL sent on that attempt, nothing written on this path; throttle load and bounded retry. |
| Statement timeout/cancel | SQL canceled per engine/config. | Inspect transaction state and external effects; do not generalize across workflow. |
| Check constraint/foreign key violation | Data broke constraint. | Usually deterministic failure for payload; fix business state. |
| Lost ACK from payment provider | Provider may have charged. | Query status by provider operation key; never re-charge with new ID. |
| Disconnect at commit | Unknown whether local commit confirmed at caller. | Reconnect and reconcile on primary by idempotency/operation ID. |

Specific SQLSTATE codes are helpful signals, yet **do not decide business semantics by themselves**. In PostgreSQL, `40001` normally requires rerunning the whole transaction because the previous snapshot is invalid; retrying only the final statement uses stale snapshot reads and corrupts data. For unique violation `23505`, inspect which constraint failed and what condition it guards.

**A policy of "catch every `SQLException` and retry three times" is a design bug** unless send path, commit status, and idempotency are clearly separated.

## 6. Anti-Pattern Example: Retries Creating Two Orders

A simple API:

```java
// WRONG example: intentionally illustrates anti-pattern.
public UUID submitOrder(OrderRequest request) {
    for (int attempt = 0; attempt < 3; attempt++) {
        try {
            // Generates a new orderId every attempt.
            UUID orderId = UUID.randomUUID();
            return orderRepository.create(orderId, request);
        } catch (DatabaseTimeoutException timeout) {
            // Unsure whether previous attempt committed.
            // Retries anyway with a brand-new orderId.
        }
    }
    throw new IllegalStateException("Could not create order");
}
```

If the first attempt committed and the ACK was lost, the second attempt using a new ID creates another order. Even with Hibernate and `@Transactional`, transactions bind only local writes; they do not guarantee responses reach HTTP clients.

A dangerous variant:

```sql
-- Caller retries unconditionally:
UPDATE accounts
SET balance_cents = balance_cents - 50000
WHERE account_id = :account_id;
```

This `UPDATE` can be completely atomic **per execution** yet not idempotent **across retries**. Without an ID representing the same transfer intent, the database cannot tell two subtractions are actually one request.

Instead of trying to "eliminate timeouts", design a **stable identifier for the business intent**, guard side effects to execute once, and provide a result lookup path.

## 7. Business Intent IDs Differ From Attempt IDs and Message IDs

To retry safely, separate four ID types:

| Identifier | Represents | Across Retries |
| --- | --- | --- |
| `requestId` / `idempotencyKey` | **One business intent**: a specific order creation, a specific transfer. | **Unchanged** across all resends of the same intent. |
| `operationId` | A specific effect in a workflow, like initial charge or refund. | **Unchanged** when representing the exact same effect. |
| `attemptId` | One network/DB execution attempt for debugging. | Can **change** per attempt. |
| `eventId` | A published/transmitted message. | May stay same or vary per source; does not replace business keys. |
| `traceId` | Request path tracing. | May change per attempt; not a deduplication guarantee. |

Example:

```text
HTTP requestId = ORDER-REQUEST-123
        |
        +-- attempt 1 (HTTP timeout)
        +-- attempt 2 (retry)
        +-- attempt 3 (poll status)

Same requestId must map to same intent and same finalized result.
Never mint a new orderId/paymentOperationId just because attempt increments.
```

**Idempotency keys need scope:** which service, tenant, operation type, and sometimes account or resource. For instance, `UNIQUE(tenant_id, operation_type, idempotency_key)`. Never reuse the same key for **two distinct valid intents**.

### Do Not Trust UUIDs Without Constraints

Random UUIDs are unlikely enough to collide under proper practice, yet **UUIDs alone do not stop duplicate effects** if code mints a fresh UUID per retry or the database lacks unique enforcement. Correctness comes from **protocol and constraints at the authoritative source**, not string format.

## 8. Same Key, Different Payload: Must Detect Conflict

Suppose the client sends:

```text
Idempotency-Key: 7a1f...
Body: { "sku": "BOOK-1", "quantity": 2 }

Bad retry:
Idempotency-Key: 7a1f...
Body: { "sku": "BOOK-1", "quantity": 5 }
```

Merely using the key to replay the old result could fool the client into thinking 5 items were accepted while the database holds 2. Letting the old key drive the new payload breaks the idempotency contract.

**Common policy:** within the key's scope, store a **fingerprint/canonical hash** of business-significant parameters. On key collision:

- **Fingerprint matches:** return recorded state/result; do not reapply side effects.
- **Fingerprint differs:** return explicit conflict error, e.g., HTTP 409 per contract.
- **Intent still processing:** return `PENDING`/HTTP 202 or 409 per defined API; provide a tracking path.

Fingerprints should not simply hash raw JSON if two JSON payloads differ in key ordering or numeric formatting while carrying identical meaning. Define **versioned canonicalization**: identity/tenant, SKU, quantity, monetary units, currency, payment method, recipient, and rounding policy. Avoid omitting parameters that alter business effects. For sensitive data, never store plaintext tokens/card numbers in idempotency tables.

## 9. Authoritative Source: Never Infer From Cache Misses or Replica Lag

After a timeout, an application may try looking up:

```text
GET /operations/ORDER-REQUEST-123
  |
  +-- Database primary: holds SUCCEEDED result
  +-- Read replica: behind on WAL, record missing
  +-- Redis: key evicted, value missing
```

**Missing a record in cache/replica does not prove the transaction failed to commit** on the primary. Using replica lag to decide on issuing a new command can duplicate effects.

A safe reconciliation path must target the **authoritative source** for the operation ID: primary transaction-result table, payment ledger, or provider status API with clear contract guarantees. When that source is unreachable, **keep `UNKNOWN` state** and avoid issuing fresh non-idempotent commands.

In failover topologies, a "new primary" still raises durability/replication questions. Data ACKed by the old primary yet unsynced to the promoted node requires a reconciliation protocol aligned with RPO and architecture; simply reading a replica does not solve it.

## 10. Designing an Operation Ledger Against Duplicates in PostgreSQL

To give writes within **one database** deterministic outcomes, store **intent + result** in a table within the same transaction as business data.

Example:

```sql
CREATE TABLE operation_results (
    tenant_id        UUID NOT NULL,
    idempotency_key  UUID NOT NULL,
    operation_type   TEXT NOT NULL,
    payload_hash     TEXT NOT NULL,
    status           TEXT NOT NULL CHECK (
        status IN ('SUCCEEDED', 'REJECTED')
    ),
    result_payload   JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);

CREATE TABLE inventory (
    tenant_id UUID NOT NULL,
    sku       TEXT NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    active    BOOLEAN NOT NULL DEFAULT TRUE,
    version   BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id      UUID NOT NULL,
    idempotency_key UUID NOT NULL,
    sku            TEXT NOT NULL,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory(tenant_id, sku),
    UNIQUE (tenant_id, idempotency_key)
);
```

In this design, `operation_results` persists only the **final outcome of the local operation**. The row is inserted with a placeholder status inside the **uncommitted transaction** and must be updated to `SUCCEEDED` or `REJECTED` **before commit**; unfinished states are never exposed. If an unexpected error rolls back the transaction, no result row survives.

**Never use a cluster-wide `UNIQUE(idempotency_key)` alone** if two tenants can legitimately pick colliding keys. Conversely, never let clients self-declare `tenant_id` without authentication/authorization. Constraints guard against duplicates **within the chosen scope**, while access permissions must be enforced independently.

### Why Persist Rejected Results?

Suppose a request tries to reserve 4 units when only 3 remain. If the system **does not persist rejections** and the client retries the exact same key after restocking, the retry could suddenly succeed. That may violate a contract saying "a request is decided once".

One option is persisting `REJECTED` as the terminal outcome with the business reason. When the client wants to try again after circumstances change, it issues **a new intent with a new key**. Alternative policies can also be valid, provided they are explicitly defined rather than left to random TTL or retry timing.

## 11. Recording Intent, Business Preconditions, and Outcome in One Local Transaction

A PostgreSQL flow safe for **local atomicity and deduplication**:

```text
BEGIN transaction
  1. INSERT operation_results with unique key
     ON CONFLICT DO NOTHING RETURNING ...
  2. If not claimed:
        SELECT committed result for the same key
        verify payload_hash and status
        DO NOT update inventory again
  3. If new request:
        UPDATE inventory where available >= quantity
        if UPDATE 1 row:
            INSERT reservation
            UPDATE operation_results to SUCCEEDED
        if UPDATE 0 rows:
            UPDATE operation_results to REJECTED
  4. COMMIT both business data and idempotency outcome
```

The illustrative SQL below uses named-parameter placeholders; plain JDBC must use `?` or an appropriate binding library:

```sql
BEGIN;

-- Step 1: one transaction claims execution rights for the new operation.
-- Uncommitted rows from concurrent transactions are handled per
-- PostgreSQL unique constraint / wait behavior.
INSERT INTO operation_results (
    tenant_id, idempotency_key, operation_type,
    payload_hash, status, result_payload
)
VALUES (
    :tenant_id, :idempotency_key, 'RESERVE_STOCK',
    :payload_hash, 'REJECTED', '{}'::jsonb
)
ON CONFLICT (tenant_id, operation_type, idempotency_key)
DO NOTHING
RETURNING idempotency_key;

-- If INSERT returned 0 rows, DO NOT run the following UPDATE.
-- Read existing row in a fresh statement, compare payload, and return result.

-- Only when INSERT returned exactly 1 row:
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND active = TRUE
  AND available >= :quantity;

-- Application checks affected row count:
--   1: INSERT reservations then persist SUCCEEDED result.
--   0: persist REJECTED result, do not insert reservation.

COMMIT;
```

The initial `REJECTED` value is solely an **uncommitted placeholder** to satisfy the status constraint. It **must never be treated as final** until the transaction runs the entire branch and commits. Any mid-flight exception must roll back.

Under PostgreSQL `READ COMMITTED`, when two transactions concurrently run `INSERT ... ON CONFLICT DO NOTHING` on the same key, the second transaction's INSERT may **wait** on the unique conflict outcome; if it returns 0 because the earlier transaction committed, **a separate subsequent `SELECT` statement** can read the committed record. Never combine the INSERT and reconciliation SELECT into a single statement/CTE assuming the winner's row is always visible in that statement's snapshot. Under different isolation levels or failover, test and design explicit re-read/retry handling.

**Warning:** the SQL above is a skeleton with conditional branches driven by application code; **never run `UPDATE` unconditionally when `INSERT` returns 0**. The next section gives a fuller Java example.

## 12. Java/Spring JDBC Example: Retrying Same ID Creates Only One Reservation

A service using Spring `@Transactional` and `JdbcTemplate` can keep all effects **inside one PostgreSQL transaction**. The classes below are illustrative and must be wired to matching schemas, transaction managers, and Spring configuration in your project.

```java
import java.util.UUID;

public record ReserveCommand(
        UUID tenantId,
        UUID requestId,
        String sku,
        int quantity,
        String payloadHash
) {}

public record ReserveResult(
        String status,
        UUID reservationId,
        String reason
) {}
```

Service:

```java
import java.util.Objects;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReservationService {
    private final JdbcTemplate jdbc;

    public ReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public ReserveResult reserve(ReserveCommand cmd) {
        validate(cmd); // Tenant/request/sku/quantity/hash.

        Integer claimed = jdbc.query("""
            INSERT INTO operation_results (
                tenant_id, idempotency_key, operation_type,
                payload_hash, status, result_payload
            )
            VALUES (?, ?, 'RESERVE_STOCK', ?, 'REJECTED', '{}'::jsonb)
            ON CONFLICT (tenant_id, operation_type, idempotency_key)
            DO NOTHING
            RETURNING 1
            """,
            ps -> {
                ps.setObject(1, cmd.tenantId());
                ps.setObject(2, cmd.requestId());
                ps.setString(3, cmd.payloadHash());
            },
            rs -> rs.next() ? 1 : 0
        );

        if (claimed == null || claimed == 0) {
            return previouslyCommitted(cmd);
        }

        int updated = jdbc.update("""
            UPDATE inventory
               SET available = available - ?,
                   version = version + 1
             WHERE tenant_id = ?
               AND sku = ?
               AND active = TRUE
               AND available >= ?
            """,
            cmd.quantity(), cmd.tenantId(), cmd.sku(), cmd.quantity()
        );

        final ReserveResult result;
        if (updated == 1) {
            UUID reservationId = UUID.randomUUID();
            jdbc.update("""
                INSERT INTO reservations(
                    reservation_id, tenant_id, idempotency_key,
                    sku, quantity
                ) VALUES (?, ?, ?, ?, ?)
                """,
                reservationId, cmd.tenantId(), cmd.requestId(),
                cmd.sku(), cmd.quantity()
            );
            result = new ReserveResult(
                    "SUCCEEDED", reservationId, "");
        } else if (updated == 0) {
            // Exact reason may require a separate business query.
            result = new ReserveResult(
                    "REJECTED", null, "CONDITION_NOT_MET");
        } else {
            throw new IllegalStateException("Unexpected row count");
        }

        int saved = jdbc.update("""
            UPDATE operation_results
               SET status = ?,
                   result_payload = jsonb_build_object(
                       'status', CAST(? AS text),
                       'reservationId', CAST(? AS text),
                       'reason', CAST(? AS text)
                   )
             WHERE tenant_id = ?
               AND operation_type = 'RESERVE_STOCK'
               AND idempotency_key = ?
            """,
            result.status(), result.status(),
            result.reservationId() == null
                    ? "" : result.reservationId().toString(),
            result.reason(), cmd.tenantId(), cmd.requestId()
        );
        if (saved != 1) {
            throw new IllegalStateException("Operation result not persisted");
        }
        return result;
    }

    private ReserveResult previouslyCommitted(ReserveCommand cmd) {
        return jdbc.queryForObject("""
            SELECT payload_hash, status, result_payload
              FROM operation_results
             WHERE tenant_id = ?
               AND operation_type = 'RESERVE_STOCK'
               AND idempotency_key = ?
            """,
            (rs, rowNum) -> {
                if (!Objects.equals(rs.getString("payload_hash"),
                                    cmd.payloadHash())) {
                    throw new IdempotencyConflictException();
                }
                String status = rs.getString("status");
                String json = rs.getString("result_payload");
                // To stay JSON-library-independent, parse structured JSON
                // via the project's trusted mapper.
                return ResultJsonMapper.parse(status, json);
            },
            cmd.tenantId(), cmd.requestId()
        );
    }

    private void validate(ReserveCommand cmd) {
        if (cmd == null || cmd.tenantId() == null ||
            cmd.requestId() == null || cmd.sku() == null ||
            cmd.sku().isBlank() || cmd.quantity() <= 0 ||
            cmd.payloadHash() == null || cmd.payloadHash().isBlank()) {
            throw new IllegalArgumentException("Invalid command");
        }
    }
}
```

Here `IdempotencyConflictException` and `ResultJsonMapper` are **application-defined example components**, not JDK classes. Both `public record` types from the earlier snippet belong in matching Java source files. The mapper must parse persisted types and states accurately rather than relying on fragile string splitting. Hashes must be computed server-side from trusted/canonicalized payloads rather than blindly trusting a client-supplied hash.

**Important limitations and preconditions:**

1. `operation_results`, `inventory`, and `reservations` must share the **same database and transaction manager** for this local atomicity promise.
2. The method must be invoked through Spring's transactional proxy or equivalent transaction mechanism, never self-called in a way that bypasses the annotation.
3. `JdbcTemplate` must use the same `DataSource` managed by the transaction manager.
4. Results returned from the method are confirmed to callers **only after Spring completes commit**; if commit fails or ACK is lost, the API layer must not report "SUCCEEDED" as a guaranteed durable outcome.
5. For business `REJECTED` outcomes, the system **intentionally records a terminal rejection**. If business rules allow trying again after restocking, that must be a **new intent with a new request ID**.
6. Never call payment providers, brokers, or external services **inside this transaction** assuming local rollback can undo external effects.

This code is a **learning implementation skeleton**; complete authorization, mapping, concurrency tests, logging, exception translation, and rollback semantics before production use.

## 13. When Replaying Old Outcomes, Preserve Response Semantics

For an already-decided key:

- If the prior outcome was `SUCCEEDED`, retries should return the **exact same reservation/order ID**, never generating another ID.
- If `REJECTED`, return the same finalized reason/decision per contract.
- If the payload hash differs, return **conflict**, never pretending it is the same request.
- If the operation is running asynchronously, return `PENDING` with poll/status details instead of dispatching a second identical effect.
- If records were purged per retention, the API needs a defined policy for expired requests; never claim every key can be retried infinitely.

Idempotency can be viewed at two levels: **effects** (no duplicate writes) and **responses** (caller gets a stable outcome on retry). Blocking duplicate writes while returning inconsistent errors or lacking a lookup endpoint can still trigger retry storms, extended timeouts, and customer-support headaches.

## 14. Never Use `ON CONFLICT DO NOTHING` to Mask Other Business Errors

`INSERT ... ON CONFLICT DO NOTHING` is useful, yet holds two traps:

1. Omitting the conflict target can ignore **unique conflicts other than the idempotency key** per PostgreSQL behavior, silently swallowing genuine data errors.
2. Even when blocking duplicates, calling `DO NOTHING` without **reading/comparing the prior outcome** can make the API return success for a differing payload.

On `operation_results`, specify the conflict target explicitly:

```sql
INSERT INTO operation_results (
    tenant_id, idempotency_key, operation_type,
    payload_hash, status, result_payload
)
VALUES (
    :tenant_id, :idempotency_key, 'RESERVE_STOCK',
    :payload_hash, 'REJECTED', '{}'::jsonb
)
ON CONFLICT (tenant_id, operation_type, idempotency_key)
DO NOTHING
RETURNING idempotency_key;
```

If the table has additional unique constraints on other columns, violations on those constraints must be **evaluated separately**, never treating every `23505` as "already handled successfully". `UPSERT DO UPDATE` strategies also require inspecting side effects: `DO UPDATE SET counter = counter + 1` **does not become idempotent** merely because `UPSERT` is used.

## 15. Critical Boundary: DB Transactions Do Not Cover External APIs

Example order placement requiring provider payment capture:

```text
Order Service                         Payment Provider
    |
    +-- BEGIN PostgreSQL
    +-- INSERT order
    +-- call charge(orderId) ------------------------>
    |                                             Charge succeeds
    |<----- timeout / lost ACK ----------------------X
    +-- exception, ROLLBACK PostgreSQL
    |
    +-- retry creates new order, calls charge again ->
                                                  Charged twice?
```

**Mistake:** putting the payment call inside `@Transactional` and assuming PostgreSQL rollback refunds/reverses the provider. A PostgreSQL transaction rolls back only changes it manages; external providers do not automatically join it.

Moreover, holding transactions open across HTTP waits causes extra damage:

- Locks and connections are held across multi-second timeouts.
- Connection pools exhaust when many requests wait on network.
- Caller retries and client-library retries multiply with provider retries.
- DB state and provider effects drift apart.

A better design for long workflows separates:

1. Write the order as `PAYMENT_PENDING` and the payment command into a **transactional outbox** in one local transaction.
2. A relay/worker dispatches `ChargePayment` with a **stable payment operation ID**.
3. The Payment Service/provider enforces idempotency on that ID and writes the result to its authoritative source.
4. Orchestrator receives/queries the outcome and updates the order with a state guard.
5. If unable to finish, execute **compensation** (e.g., refund) with its own ID, history, and reconciliation state.

This pattern **does not create global ACID**. It creates a recoverable chain of actions, embracing intermediate states and clear contracts when ACKs go missing.

## 16. Outbox Closes the "Committed Yet Command Unsent" Gap

If Order Service does:

```text
COMMIT order(PAYMENT_PENDING)
process crashes
publish ChargePayment(...)
```

it can **never send the command** after the DB committed. Swapping the order to `publish` before `COMMIT` lets the provider charge while the order transaction later rolls back.

A **transactional outbox** persists the event/command to emit inside the same transaction as the source data:

```sql
CREATE TABLE outbox_commands (
    event_id       UUID PRIMARY KEY,
    operation_id   UUID NOT NULL UNIQUE,
    aggregate_id   UUID NOT NULL,
    command_type   TEXT NOT NULL,
    payload        JSONB NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at   TIMESTAMPTZ
);

-- Same local transaction as creating the order:
BEGIN;

INSERT INTO orders(order_id, state, ...)
VALUES (:order_id, 'PAYMENT_PENDING', ...);

INSERT INTO outbox_commands(
    event_id, operation_id, aggregate_id, command_type, payload
) VALUES (
    :event_id, :payment_operation_id,
    :order_id, 'CHARGE_PAYMENT', :payload::jsonb
);

COMMIT;
```

Here `...` omits **illustrative columns/values**; this is not standalone runnable SQL. Core lesson: creating the order and recording command intent must commit together. Production schemas need proper permissions, tenants, retry states, and cleanup policies.

If the relay sends the message and crashes before setting `published_at`, the message **can be redelivered**. Outbox solves **lost messages**, not end-to-end **exactly-once** delivery. Consumers/providers still must guard against repeated side effects via `operation_id`.

### Never Rotate Operation IDs Across Relay Attempts

A healthy relay can make multiple attempts:

```text
event_id = E1, payment_operation_id = P1
   attempt #1: broker ACK lost
   attempt #2: republish E1 or equivalent message
   attempt #3: consumer receives duplicate

All must keep payment_operation_id = P1.
```

If the relay mints `P2`, `P3` per attempt, Payment Service deduplication cannot recognize they represent the **exact same charge intent**.

## 17. Payment Service Needs Idempotency Where Effects Actually Happen

Having an outbox and request ID in Order Service is insufficient if Payment Service still runs:

```sql
INSERT INTO payment_charges(charge_id, amount_cents)
VALUES (gen_random_uuid(), :amount_cents);
```

on every incoming message. Duplicate events still create two charges.

You need a **unique constraint where the effect is applied**:

```sql
CREATE TABLE payment_operations (
    payment_operation_id UUID PRIMARY KEY,
    order_id             UUID NOT NULL,
    amount_cents         BIGINT NOT NULL CHECK (amount_cents > 0),
    currency             TEXT NOT NULL,
    state                TEXT NOT NULL CHECK (
        state IN ('PENDING', 'CHARGED', 'DECLINED', 'UNKNOWN')
    ),
    provider_reference   TEXT,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Database operations must use
-- payment_operation_id to detect reprocessing.
```

**Yet another external boundary remains:** when Payment Service calls an external payment provider over the network, writing `payment_operations` and calling the provider **do not share a transaction**. Payment Service must also supply a **provider idempotency key** if supported, or use a reliable lookup/reference API for reconciliation.

| Boundary | Recommended Deduplication Key | Authoritative Outcome Source |
| --- | --- | --- |
| HTTP client -> Order API | Order request ID scoped by tenant/user. | Order operation ledger in Order DB. |
| Order outbox -> Payment consumer | Event ID + payment operation ID. | Payment operation ledger/inbox. |
| Payment Service -> provider | Provider idempotency key per contract. | Authoritative provider/payment ledger. |
| Payment -> refund | **Separate refund operation ID**, stable on refund retries. | Confirmed refund outcome. |

Never reuse a payment operation ID for a **valid new charge** after the user changes payment method or amount. Each intent is identified separately; retries of the **same** intent reuse the key.

## 18. Post-Timeout Provider Reconciliation: "Not Found" May Still Be Insufficient

Suppose a provider API exposes:

```text
POST /charges      with Idempotency-Key = P1
GET /charges/by-operation/P1
```

This is an **illustrative API contract**, not a specific vendor's endpoints. Upon timeout:

1. Keep local state `UNKNOWN` or `PENDING`.
2. Query outcome by `P1` via the authoritative API.
3. If definitively `CHARGED`, record the completed charge without issuing a new effect.
4. If definitively `DECLINED` per contract, record the rejection.
5. If lookup has no result yet or provider is temporarily unavailable, **never arbitrarily mint `P2`**. Only resend `P1` when the provider's contract guarantees safety within the key's retention window.
6. If unable to resolve safely, route the workflow to manual reconciliation/review.

An API returning "not found" does not always prove no charge happened—especially with async processing, lookup replication lag, or delayed result indexing at the provider.

**Read the provider's actual contract:** key scope, key retention TTL, handling of same-key differing-payload retries, response during in-flight processing, lookup capabilities, and meaning of missing status. Never build a policy of "if GET returns 404, re-charge with a new ID" without guarantees.

### Refund Is a New Effect, Not a Rollback

When canceling an already-charged order:

```text
Charge operation = P1, state = CHARGED
Refund operation = R1, state = REFUND_PENDING

Retry refund after timeout: still use R1.
Never mint R2 just because the refund ACK was missed.
```

Refunds can settle asynchronously, incur fees, or need intervention. Hence `REFUND_REQUESTED` differs from `REFUNDED`, and compensation never erases the original charge from the audit ledger.

## 19. Inbox and Message Delivery: Do Not Confuse At-Least-Once With Exactly-Once

In brokered systems, messages can be redelivered if a consumer commits the DB and loses the ACK before the broker receives it.

```text
Broker delivers Event E1
     |
     v
Consumer:
  BEGIN
  UPDATE business state
  COMMIT
  --- network lost before ACK ---
     |
Broker delivers Event E1 again
```

The **transactional inbox** pattern deduplicates by event:

```sql
CREATE TABLE inbox_events (
    consumer_name TEXT NOT NULL,
    event_id      UUID NOT NULL,
    handled_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside the **same local transaction**:

1. Attempt recording event ID via `INSERT ... ON CONFLICT DO NOTHING RETURNING ...`.
2. If already handled, skip reapplying the business update.
3. If new, verify workflow state and execute conditional update.
4. Write outbox for next step if needed.
5. Commit inbox + business state + outbox.
6. ACK broker after commit succeeds.

If the transaction fails before commit, the inbox entry must roll back. **Never commit the inbox before processing business updates**, or redeliveries will be skipped despite unapplied business work.

Another pitfall: upstream may emit **two distinct event IDs** for the same payment operation. Thus an event-ID inbox prevents **redelivery of one event**; uniqueness on the **business operation ID** where charges/state transitions happen stops duplicate business effects.

## 20. Retry Policy: Backoff, Jitter, Budget, and Outcome Classification

Even with idempotency, never retry infinitely. Retries amplify load during incidents:

```text
Client retry × Gateway retry × Service retry × DB retry
    3×            3×             3×            3×
           -> Can amplify into 81 attempts
             for a single original request along some call chains.
```

A sound policy requires:

- **Retry budget:** maximum attempts or total elapsed time per intent.
- **Exponential backoff + jitter:** prevents thousands of clients retrying in lockstep.
- **Deadlines:** do not hold synchronous requests open past commitments; switch to 202/polling.
- **Error classification:** separate deterministic transient failures, business rejections, and unknown outcomes.
- **Circuit breakers/bulkheads:** throttle retries when dependencies are overloaded.
- **End-to-end idempotency:** every attempt reuses the same business operation ID.
- **Observability:** count attempts, duplicates, reconcile lag, pending age, and `UNKNOWN` outcome rates.

**Illustrative** delay sequence (not a universal default config):

```text
attempt 1: send immediately
attempt 2: wait random ~100–250 ms
attempt 3: wait random ~300–700 ms
attempt 4: stop, return PENDING or hand off to background reconciliation
```

When a dependency recovers, avoid blasting every pending operation at once. Limit concurrency and respect rate limits. **Data-safe retries are not automatically load-safe.**

### Retrying Whole Transactions After Serialization Errors

If PostgreSQL returns `40001`, the current transaction normally must roll back. A retry must start a **new transaction** and rerun the entire **read -> decide -> write** sequence per business logic. Never retain data read under the prior snapshot and retry only the final `UPDATE`.

In Spring, pay attention to interceptor ordering of `@Retryable` and `@Transactional`, self-invocation, and fresh transaction creation per attempt. A clean layout:

```text
Retry coordinator (holds no open transaction)
     |
     +-- attempt 1 -> transactional service -> rollback on 40001
     |
     +-- backoff
     |
     +-- attempt 2 -> NEW transaction -> full use-case reads/writes
```

Never wrap non-idempotent network calls inside a transaction with `@Retryable` over the whole method unless receiver-side operation IDs protect those side effects.

## 21. Java: Coordinator Example Distinguishing Timeouts From Unknown State

Illustrative payment gateway interface showing **contract shape**, assuming no specific vendor endpoint:

```java
import java.util.UUID;

public interface PaymentGateway {
    enum State { CHARGED, DECLINED, PENDING, UNKNOWN }

    record Result(State state, String providerReference) {}

    Result charge(UUID operationId, long amountCents)
            throws GatewayTimeoutException;

    Result lookup(UUID operationId)
            throws GatewayUnavailableException;
}

class GatewayTimeoutException extends Exception {}
class GatewayUnavailableException extends Exception {}
```

Single coordination pass after timeout:

```java
import java.util.UUID;

public final class PaymentCoordinator {
    private final PaymentGateway gateway;

    public PaymentCoordinator(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public PaymentGateway.Result submitOrReconcile(
            UUID paymentOperationId, long amountCents
    ) throws GatewayUnavailableException {
        try {
            return gateway.charge(paymentOperationId, amountCents);
        } catch (GatewayTimeoutException unknownOutcome) {
            try {
                PaymentGateway.Result observed =
                        gateway.lookup(paymentOperationId);
                if (observed.state() == PaymentGateway.State.CHARGED
                        || observed.state() == PaymentGateway.State.DECLINED) {
                    return observed;
                }
            } catch (GatewayUnavailableException temporarilyUnavailable) {
                // Keep UNKNOWN; do not mint a new ID/charge.
            }
            return new PaymentGateway.Result(
                    PaymentGateway.State.UNKNOWN, null);
        }
    }
}
```

This code illustrates only **one submission and one lookup**. A complete implementation also must:

1. Persist operation state before and after calls so it recovers across JVM crashes.
2. Define retries or background polling with backoff and time bounds.
3. Verify whether `DECLINED` is genuinely terminal per the provider contract.
4. Confirm the provider guarantees **idempotency for the same `paymentOperationId`** before resending `charge()`.
5. Validate amount, currency, tenant, references, and trustworthiness of returned states.
6. Never interpret `UNKNOWN` as "not charged" or "definitively failed".

In multi-service systems, `UNKNOWN` state is persisted in the workflow with an **owner and reconciliation SLA**, rather than leaving callers hanging on HTTP indefinitely or issuing fresh requests.

## 22. Designing APIs Where Callers May Retry Without Duplicating Side Effects

An HTTP contract may require `Idempotency-Key` when creating orders:

```http
POST /orders
Idempotency-Key: 8cbe3e02-a5e8-4b90-b0a2-cc30eae68c29
Content-Type: application/json

{"sku":"BOOK-1","quantity":2}
```

Reasonable responses by backend state:

| Backend State | Possible API Response | Contract to Publish |
| --- | --- | --- |
| Order just completed | `201 Created`, order ID. | Key bound to new order. |
| Retry with same key and payload already completed | `200`/`201` with same saved result. | Status and body/headers replayed per convention. |
| Processing asynchronously | `202 Accepted` with operation/status URL. | Client polls by ID; does not send a new key. |
| Same key with differing payload | `409 Conflict`. | Signals conflict without leaking prior payload. |
| Terminal business rejection | Appropriate 4xx or `REJECTED` result. | May replay same decision on retry. |
| Reconciliation source unavailable | `202`/`503` per API with operation ID. | Caller knows outcome uncertain; must keep key and avoid new intent. |

Exact HTTP codes depend on the contract; **no single status code guarantees idempotency**. What matters is that callers know **whether to resend the same key**, **where to poll**, and **when to open a new intent**.

In web UIs, double clicks, page reloads, or mobile network retries can all create duplicates. Clients should mint a key per **user-confirmed intent**, retain it across matching retries/reloads, and mint a new key when the user initiates a genuinely new action. Never hardcode one permanent key across all orders.

## 23. Key Retention Windows: TTL Is a Business Decision

Keeping every idempotency record forever costs storage; purging too early reopens replay windows:

```text
Day 1: Order request K commits; result saved in ledger.
Day 2: Client offline, missed response.
Day 3: Retention job deletes record K.
Day 4: Client retries K; system thinks this is a new request.
       -> Can create duplicate order/charge.
```

Retention policies must account for:

- **Retry windows** of clients, gateways, and brokers.
- Longest offline/disconnected duration supported by contract.
- Provider idempotency-key lifetimes (if any).
- Payment settlement, chargeback/refund, and customer-support windows.
- Audit/ledger records mandated by legal/accounting rules.
- Delayed events, DLQ replays, and restoring old backups.

You can keep unique keys long-term on main business tables while giving detailed cached response copies shorter TTLs; or retain a **tombstone** sufficient to reject/reconcile stale keys. Doing so must distinguish "existed but body expired" from "never existed".

Never prune an idempotency ledger solely because "the table got too big" without proving old retries will be safely rejected.

## 24. Securing Idempotency Keys and Reconciliation Endpoints

An idempotency key must never become a capability to read someone else's outcomes. Protect against:

- **Scoping by authenticated tenant/account**; prevent user A guessing B's key to read B's order.
- Authenticating and authorizing `GET /operations/{id}` identically to reading the underlying business resource.
- Never treating a random key as an **authentication token** replacing sessions/JWT/permissions.
- Preventing the same key from changing amount, currency, payee, or owner.
- Capping key length/format to prevent storage abuse and key injection.
- Never logging raw payment tokens, card data, or sensitive payloads in operation ledgers.
- Rate-limiting creation and lookup endpoints to curb spam/replay.

For fingerprints, hash **canonicalized data from verified parameters** with a versioned canonicalization algorithm. If inputs are sensitive or low-entropy/guessable, consider HMAC or proper protections rather than exposing raw hashes that leak secret fields.

**Business authorization must never be bypassed just because a request is a retry.** Replaying a saved order outcome leaks private data if the current sender no longer holds read permission.

## 25. Operational Observability: Detecting Retry Storms and Blocked Duplicates

Even a system with proper idempotency is hard to operate without visibility into stuck or uncertain work.

| Metric / Log | Meaning |
| --- | --- |
| `operation.started` by type | Count of new intents, separate from attempts. |
| `operation.duplicate_detected` | How many same-key replays were caught. |
| `operation.payload_conflict` | Same key, different payload; client bug or attack? |
| `operation.unknown_outcome` | Operations left inconclusive after timeouts. |
| `operation.reconcile_age_seconds` | Pending/unknown age; detects backlogs. |
| `operation.reconcile_resolved` | Unknowns later confirmed succeeded/rejected. |
| `retry.attempts_per_operation` | Amplification from clients/gateways/workers. |
| `outbox.oldest_unpublished_age` | How long committed commands wait unsent. |
| `inbox.duplicate_event` | Broker redeliveries and consumer deduplication hits. |
| `payment.duplicate_provider_response` | Provider returned existing operation or reference mismatch. |
| `database.serialization_failures` | Transaction retries from concurrency; track limits. |
| `db_pool.pending_acquire` | Are retry storms starving the connection pool? |

Logs can include `operationId`, `attemptId`, `traceId`, phase, workflow state, result category, and filtered SQLSTATE. Avoid making full `operationId` a **high-cardinality metric label**; put IDs in logs/traces while aggregating metrics by service, operation type, and result code.

### When `UNKNOWN` Alerts Spike

Do not simply increase retry counts. Investigation steps:

1. Check dependencies for timeouts/overload, failovers, or network faults.
2. Reconcile the authoritative ledger against unconfirmed events.
3. Throttle concurrency; engage backoff/circuit breakers appropriately.
4. Check for charges/refunds that occurred while workflows remain pending.
5. Identify overdue operations needing manual intervention.
6. Record final states and root causes without generating extra non-idempotent effects just to "clear the queue".

## 26. Concurrency and Fault-Injection Testing to Prove Idempotency

A unit test mocking the repository only verifies code calls `findByRequestId` before writing; it **does not prove** race safety when two requests both pass:

```text
Thread A: SELECT request K -> not found
Thread B: SELECT request K -> not found
Thread A: INSERT order K
Thread B: INSERT order K
```

You need **DB constraints** (and transaction/claim protocols) to block concurrent connections. With PostgreSQL Testcontainers and Java integration tests, verify:

| Scenario | Evidence Required |
| --- | --- |
| Two requests with same key/payload arrive concurrently | Only one operation commits; both see the same result. |
| Two requests with same key, differing payloads | One operation wins; the other receives conflict without altering finalized effects. |
| Timeout after DB commit but before HTTP ACK | Retry with same key reads saved result; does not create a second order or subtract stock twice. |
| Transaction rollback before commit | No committed side effects; retry can process the same key. |
| Unique conflict from another constraint | Not swallowed as a valid duplicate. |
| Payment provider commits then ACK lost | Re-charge with same provider operation ID or reconcile; no new charge minted. |
| Broker redelivers same event ID | Inbox and local transaction prevent duplicate side effects. |
| Two different event IDs for one payment operation | Business-operation constraint still prevents double-charge. |
| Refund commits then ACK lost | No second refund with a new ID. |
| Key table pruned between retries | Tombstone/expired-key policy prevents false replay. |
| Lagging read replica misses operation | Cache/replica miss is never treated as proof of un-committed write. |
| Stale worker runs after losing lease | State/version guard prevents stale worker from corrupting state. |

**Actively inject faults at the exact window.** Throwing an exception **before** `commit()` tests only rollback, not **durable commit with lost ACK**. Testing that hard case requires an isolated environment capable of dropping/blocking responses at a proxy/network layer and verifying via a fresh connection.

### Concurrent Two-Request Test

Test outline:

```java
// JUnit logic pseudocode; implement against a real database.
UUID requestId = UUID.randomUUID();
ReserveCommand cmd = command(tenantId, requestId, "BOOK-1", 3);

// Fixture: inventory 10 and matching intent hash.
// Two threads with separate transactions/connections; barrier aligns start.
ReserveResult resultA = invokeConcurrently(() -> service.reserve(cmd));
ReserveResult resultB = invokeConcurrently(() -> service.reserve(cmd));

assertEquals(resultA.status(), resultB.status());
assertEquals(resultA.reservationId(), resultB.reservationId());

// Query database post-commit from a separate connection:
// available = 7, reservations has exactly 1 row for requestId,
// operation_results has exactly 1 outcome for the key.
```

This is **not standalone runnable JUnit code**: `invokeConcurrently`/`command` are placeholders expressing the scenario, to be implemented with `CountDownLatch`/`ExecutorService` and project fixtures. Tests need timeouts, cleanup, and must avoid accidentally running both invocations in the **same transaction**. Some races require barriers between steps rather than merely starting two threads simultaneously.

## 27. Testing by State-Transition Matrix Instead of Error Codes Alone

To avoid mishandling `UNKNOWN` as `FAILED`, test every critical state transition:

```text
NEW
  |
  v
PROCESSING  ------> SUCCEEDED
  |                    |
  |                    +-- duplicate: return same result
  |
  +---------------> REJECTED
  |                    |
  |                    +-- duplicate: return same decision
  |
  +-- timeout ------> UNKNOWN / RECONCILING
                            |
                            +--> SUCCEEDED once confirmed succeeded
                            +--> REJECTED once confirmed rejected
                            +--> NEEDS_REVIEW when inconclusive
```

Not every workflow must store all states. A **single local transaction** might publish only `SUCCEEDED`/`REJECTED` per the sample ledger; **distributed payments** require durable pending/unknown states. What matters is that the state machine reflects actual commit boundaries.

State guard preventing stale workers from reverting terminal outcomes to pending:

```sql
UPDATE payment_operations
SET state = 'CHARGED',
    updated_at = CURRENT_TIMESTAMP
WHERE payment_operation_id = :operation_id
  AND state IN ('PENDING', 'UNKNOWN');
```

Verify updated row count as well as matching provider reference and amount. If state is already `DECLINED` or `CHARGED` from another handler, late events must not overwrite blindly: reconcile/evaluate the conflict. For multiple concurrent events, add versioning or stronger transition guards; this example provides partial protection.

## 28. Design Decisions to Document Explicitly Before Enabling Retries

| Decision | Specific Question |
| --- | --- |
| **Idempotency scope** | Is the key unique per tenant, user, service, or operation type? |
| **Finalization point** | After local DB commit, provider ACK, or full workflow completion? |
| **Reconciliation source** | Primary ledger table, payment provider, event log, or another system? |
| **Payload match** | How are fingerprints computed, schema-versioned, and compared? |
| **Pending behavior** | What does the client receive while in-flight or unknown? |
| **Timeout strategy** | Deadlines, retry budgets, backoff, rate limits, circuit breakers? |
| **Deduplication mechanism** | Unique constraints, inbox, provider keys, conditional transitions? |
| **Retention** | How long are keys and results kept relative to retry/replay windows? |
| **Unknown commit handling** | Who reconciles, within what SLA, when does it escalate to `NEEDS_REVIEW`? |
| **Irreversible side effects** | How are emails, fund transfers, and shipments deferred or governed? |
| **Security** | Who may create/query keys and results? Could replay leak data? |
| **Observability** | Are new intents, attempts, and committed effects tracked separately? |

If a system cannot answer "what happens when the same request ID is resent?", adding `retry(3)` simply makes bugs harder to detect.

## 29. Anti-Patterns to Catch in Java Code Reviews

| Anti-Pattern | Why Wrong | Replace With |
| --- | --- | --- |
| `catch (TimeoutException) { createOrder(new UUID); }` | Timeout may follow commit; spawns duplicate orders. | Keep request ID, check ledger, return prior result. |
| `catch (SQLException) { retrySameSQL(); }` | Ignores error classes and transaction boundaries. | Classify SQLSTATE, retry whole transaction when appropriate. |
| `@Retryable` wrapping method containing HTTP charge | External effects can repeat after local rollback. | Outbox, provider idempotency, reconciliation. |
| Check `existsByKey` before `INSERT` | Two concurrent requests both see "missing". | Unique constraint + atomic claim + transaction. |
| Using cache to mark "already processed" | Cache can evict/expire before valid retry. | Durable idempotency ledger at authoritative source. |
| Storing request hash without unique key | Two connections can still both write. | Scoped constraint + fingerprint comparison. |
| `ON CONFLICT DO NOTHING` then always return 200 | May have differing payload or different constraint conflict. | Specify target, read prior result, classify. |
| Commit inbox first, business state later | Retried events skipped while business work remains undone. | Inbox + business state + outbox in one local transaction. |
| Broker retry mints a new operation ID | ID-based dedup fails to block duplicates. | Operation ID stable across every attempt. |
| Payment timeout -> immediately mark failed | Provider may have charged. | `UNKNOWN`, query provider/ledger, reconcile. |
| Read replica says "not found" -> create new | Replica may lag behind commit. | Query authoritative source with right consistency. |
| Purging idempotency records too soon | Late replay recreates effects. | Contract-aligned TTL/retention, tombstones, or reject expired keys. |
| Unbounded retries when dependency fails | Amplifies load and prolongs outages. | Backoff, jitter, retry budgets, bulkheads. |
| Treating key as read-authorization credential | Guessing keys leaks others' data. | Independent authentication/authorization. |

## 30. Step-by-Step Checklist to Fix "Retry Every Timeout"

1. **List non-idempotent effects:** creating orders, reserving stock, adjusting balances, charging, refunding, sending emails, dispatching commands.
2. **Identify real commit boundaries:** which DB commits, which broker/provider may have acted, which external effects run before commit.
3. **Define a stable operation ID** per business intent, preserved across retries, distinct from attempt/event IDs.
4. **Enforce unique constraints where effects are persisted** and keep atomic claim + business write + result inside one local transaction.
5. **Persist fingerprints/canonical payloads**, rejecting same key with differing payload.
6. **Define terminal and pending/unknown states**; expose status/polling endpoints for clients.
7. **Never assume timeouts mean rollback**; reconcile against authoritative sources.
8. **For external APIs**, require idempotency-key contracts and lookups; if unavailable, add manual review or redesign the workflow.
9. **For message brokers**, use inbox/outbox and deduplicate by business operation.
10. **Classify transient errors**, retry entire transactions when valid, and never blindly replay non-idempotent side effects.
11. **Bound retries**, backoff, and concurrency; prevent retry storms.
12. **Set sufficient retention policies**, never pruning idempotency evidence before replay windows close.
13. **Enforce tenant isolation, authz, and secret hygiene** on keys/ledgers/status endpoints.
14. **Write real-DB integration tests** for concurrent identical requests, rollbacks, and unknown commits; fault-inject providers/brokers.
15. **Monitor actual business effects**, not merely HTTP 200 or attempt counts.
16. **Maintain runbooks for reconciling** `UNKNOWN`/`NEEDS_REVIEW` and post-incident auditing if duplicates ever occurred.

## 31. Self-Check Questions

**Question 1.** An `UPDATE balance = balance - 100` runs inside a PostgreSQL transaction. Can it be retried unconditionally if JDBC `commit()` times out?

**No.** The local transaction may have committed while the ACK was lost. Retrying verbatim can subtract another 100. You need an operation ID, constraints/ledger, and authoritative reconciliation.

**Question 2.** Why must the same client request keep the exact same idempotency key across retries?

Because the key identifies **one intent**, telling the server to replay the committed result rather than creating a new effect. Attempt IDs may change, operation IDs must not.

**Question 3.** What if two `POST` requests share a key yet carry different amounts?

The system must detect a payload conflict using fingerprints of business-meaningful fields, neither writing a second time nor silently returning as if the new amount succeeded.

**Question 4.** Is `SELECT existsByRequestId` before `INSERT` enough to stop duplicate writes?

**No.** Two transactions can both see it absent. You need a database unique constraint/atomic claim paired with a transaction protecting the effects.

**Question 5.** Why is `ON CONFLICT DO NOTHING` alone not a complete API solution?

Because you must specify the conflict target, compare payloads, and return the persisted status/result. Not every unique violation is a valid duplicate of the same request.

**Question 6.** The payment provider charged, yet the gateway timed out. Should we resend with a new payment ID to guarantee collection?

**No.** Query using the old operation ID; resend with the same key only if the provider's idempotency contract covers it safely. If inconclusive, keep pending/unknown and reconcile.

**Question 7.** A broker event with ID E is redelivered after the consumer committed. What must happen?

Use an inbox to detect E was already processed, inside the same local transaction as business updates and outbox. Also track business operation IDs to catch distinct event IDs representing one intent.

**Question 8.** Why shouldn't idempotency keys be purged after 24 hours if clients can retry up to seven days?

Because late retries after deletion get treated as new intents. Retention must cover replay windows or use safe tombstones/expired-key rejection.

**Question 9.** When PostgreSQL returns `40001`, is it valid to retry only the last `UPDATE` using data read in the old transaction?

**No.** Roll back and retry the entire transaction—including reads, checks, and writes—under a safe protocol with bounded attempts.

**Question 10.** Why does seeing "no operation P" in Redis or a read replica fail to prove P never committed?

Because caches can lose entries and replicas can lag. You need an authoritative source with appropriate freshness guarantees; if undetermined, retain unknown state.

**Question 11.** Once a gateway has idempotency keys, do we still need concurrency tests with two simultaneous requests sharing a key?

**Yes.** You must prove real constraints and transactions stop two concurrent workers from duplicating side effects, testing matching payloads, differing payloads, and lost ACKs after commit.

**Question 12.** An API consistently returns HTTP 200 on successful retries. Has business idempotency been proven?

**No.** Verify final persisted state: one order/charge/reservation, identical saved outcome, no repeated external effects. HTTP status codes are not deduplication proof.

## Conclusion

**"Retry writes on every timeout" is a dangerous rule when operations are non-idempotent.** Timeouts reflect missing timely responses, while the transaction or provider **may already have finished and committed**. Sound systems neither equate uncertainty with rollback nor mint fresh operation IDs just to make retrying convenient.

In Java persistence, identify **business intent**, guard effects at write boundaries using **unique constraints + transactions + state guards**, store outcomes for safe replay, and reconcile against authoritative sources after network errors. Across multiple services, add **outbox/inbox, provider-side idempotency, `UNKNOWN`-state workflows, and uniquely identified compensations**. Retries remain valuable when bounded with backoff, yet are safe only when every boundary can receive the exact same request again **without duplicating business effects**.
