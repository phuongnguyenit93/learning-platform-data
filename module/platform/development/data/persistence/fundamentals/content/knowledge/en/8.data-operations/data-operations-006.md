# Conditional Updates Based on Current State

In the **Data Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, an update command does not merely answer "what new value should be written?"—it must also answer **"should this write be allowed only if the current state still permits this transition?"** For instance, confirm a reservation only while pending and unexpired, cancel an order only before shipment, approve a request only once, or deduct inventory only when enough stock remains.

If a Java application reads state, checks it in memory, and then executes an unconditional `UPDATE`, two concurrent requests can both decide based on stale data. As a result, a valid operation is overwritten, a forbidden state transition occurs, or a business effect executes twice. A **conditional update** pushes the acceptance predicate directly into the write statement at the authoritative data store.

This lesson integrates state models, schemas, queries, indexes, transactions, isolation, and concurrency control with Java/JDBC persistence boundaries, connection-error handling, retries, idempotency, audit/outbox patterns, security, migrations, and performance tuning.

**Learning objectives**

- Formulate valid state-transition predicates instead of merely overwriting column values.
- Distinguish *checking before writing* from an `UPDATE ... WHERE` statement that enforces invariants at write time.
- Use `state`, `version`, ownership, and expiration predicates to prevent overwrites and illegal transitions.
- Understand affected row counts, `RETURNING`, uncertain commit outcomes, and retries.
- Write Java/JDBC code that updates state and records an outbox event in one transaction, and recognize limits across multiple services.
- Test concurrent contention and observe performance when multiple requests target the same object.

## 1. Start with invariants and a state machine

Suppose a booking service has a **Reservation** with four states:

| State | Meaning | Allowed transitions? |
| --- | --- | --- |
| `PENDING` | Hold created; unconfirmed and not yet expired | Can transition to confirmed, cancelled, or expired under conditions |
| `CONFIRMED` | Reservation confirmed | Terminal in this simplified model |
| `CANCELLED` | Cancelled by user/system before confirmation | Terminal |
| `EXPIRED` | Timed out without confirmation | Terminal |

A simple state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: Confirm before expiry
    PENDING --> CANCELLED: Cancel
    PENDING --> EXPIRED: Expiry sweep
    CONFIRMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
~~~

In this example, transitions `CANCELLED → CONFIRMED`, `EXPIRED → CONFIRMED`, and `CONFIRMED → EXPIRED` **do not exist**. If the product allows refunds or reopening a booking, that is a **new business flow** requiring its own states and events rather than allowing arbitrary writes to overwrite states.

The confirmation rule can be stated precisely:

> Transition a reservation from `PENDING` to `CONFIRMED` only when owned by the authorized tenant, the version observed by the caller still matches, and the confirmation deadline has not passed at the moment the write decision is evaluated.

This is a **conditional transition invariant**, distinct from a `CHECK (state IN (...))` constraint: `CHECK` blocks invalid state strings, but it has no history to forbid illegal transitions from an old value to a new value.

## 2. Why read, check, then write can fail

A common flawed implementation:

~~~java
// Broken concurrency code, shown only for failure analysis.
Reservation current = repository.findById(reservationId);
if (current.state().equals("PENDING")) {
    repository.updateState(reservationId, "CONFIRMED");
}
~~~

Between `findById` and `updateState`, another request may cancel the reservation.

| Time | Request A: confirm | Request B: cancel |
| --- | --- | --- |
| T1 | Reads state `PENDING` | |
| T2 | | Reads state `PENDING` |
| T3 | | Writes `CANCELLED`, commits |
| T4 | Writes `CONFIRMED` **unconditionally** | |
| T5 | Commits | |
| Outcome | A cancelled reservation becomes confirmed | |

This is a variant of **time-of-check to time-of-use (TOCTOU)** and causes *lost updates*: a decision made on stale data overwrites newer state.

Merely wrapping `SELECT` and `UPDATE` in a transaction does not guarantee correctness across all common isolation levels. Two transactions can still read the same value before either writes. To enforce the rule, use row locking with a consistent protocol or, for a simple single-row invariant, put the predicate directly into the update statement.

~~~sql
UPDATE reservation
SET state = 'CONFIRMED'
WHERE reservation_id = :id
  AND state = 'PENDING';
~~~

Here, **the condition belongs to the write statement itself**. If another transaction transitioned the row to `CANCELLED` and committed before the confirm command updates it, `state = 'PENDING'` no longer matches. Confirming cannot be treated as succeeding when it failed to modify the row.

## 3. Illustrative schema for stateful data

The following examples use **PostgreSQL** and a reservation with a global ID, tenant, expiration timestamp, and version. When porting to another DBMS, adapt `TIMESTAMPTZ`, `RETURNING`, clock functions, and verify concurrency semantics.

~~~sql
CREATE TABLE reservation (
    reservation_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('PENDING', 'CONFIRMED', 'CANCELLED', 'EXPIRED')
    ),
    expires_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1),
    confirmed_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT confirmed_requires_time CHECK (
        state <> 'CONFIRMED' OR confirmed_at IS NOT NULL
    )
);

CREATE INDEX idx_reservation_pending_expiry
ON reservation (expires_at, reservation_id)
WHERE state = 'PENDING';
~~~

**Role of each column:**

- `state` represents the current business phase; never allow undeclared strings.
- `version` increments on every accepted change for **optimistic locking**.
- `tenant_id` protects ownership boundaries; derive it from the authentication context, never trusting client-supplied tenants blindly.
- `expires_at` is an absolute instant for verifying confirmation eligibility; use a type with unambiguous time-zone semantics.
- `confirmed_at` and `cancelled_at` record when the corresponding transitions executed.
- The partial index helps background workers locate expired `PENDING` reservations. Single-row lookups by `reservation_id` already use the primary key; do not blindly add a separate `state` index for that write path.

`CHECK` constraints keep individual column values valid **but do not replace transition rules**. If an import path or admin SQL script can run an unconditional `UPDATE reservation SET state = 'CONFIRMED'`, it bypasses application-service rules. Restrict direct write privileges, route writes through unified repositories/procedures, or add triggers where every write path must enforce the rules.

## 4. UPDATE by state, version, and time

### 4.1. Conditional confirmation with returned result

~~~sql
-- PostgreSQL; :parameter notation is used for readability;
-- standard JDBC PreparedStatement uses ?.
UPDATE reservation
SET state = 'CONFIRMED',
    confirmed_at = clock_timestamp(),
    updated_at = clock_timestamp(),
    version = version + 1
WHERE reservation_id = :reservation_id
  AND tenant_id = :tenant_id
  AND state = 'PENDING'
  AND version = :expected_version
  AND expires_at > clock_timestamp()
RETURNING reservation_id, version, confirmed_at;
~~~

This command combines **acceptance predicates** and **write effects** in one SQL statement. If a row returns, it found and updated exactly one reservation matching the predicates at update time. Even so, the outcome is only **durably committed once the transaction commits**; if the transaction must also write an audit or outbox row and that step fails, everything must roll back.

If zero rows return (or `executeUpdate()` returns `0` without `RETURNING`), several causes are possible:

- No reservation exists for that ID/tenant.
- The reservation is no longer `PENDING` (already confirmed, cancelled, or expired).
- Current `version` differs from `expected_version`: the client acted on stale data.
- The confirmation deadline passed before the predicate was evaluated.

**An affected count of 0 does not distinguish these causes.** The application can perform an authorized diagnostic read to craft an appropriate response. Also never treat `0` automatically as "system error": it is usually an expected business conflict outcome.

### 4.2. Why are both state and version needed?

When only blocking illegal state transitions, `WHERE state = 'PENDING'` may suffice for one row. When a client inspects multiple attributes before acting, `version` also catches changes where **the state remained the same**:

1. Client A reads reservation version 3, state `PENDING`, `expires_at = T1`.
2. An administrator extends the deadline to `T2`, bumping version to 4 while keeping state `PENDING`.
3. Client A submits confirmation with version 3. Checking only `state` would accept A's command even though A's decision rested on the old deadline. Checking `version` rejects the stale write so A re-reads.

This corresponds to row-level **compare-and-set (CAS)** or **compare-and-swap**: "write the new state only if current data still matches expected conditions." In SQL, there is no special CAS keyword required; `WHERE` predicates and the affected row count define the result.

### 4.3. Clocks and deadline boundaries

The example uses PostgreSQL's `clock_timestamp()` to compare against `expires_at` when evaluating the condition. Never rely on client clocks, which can drift or be forged. Two calls to `clock_timestamp()` inside a single statement can return slightly different instants because it reads the wall clock per invocation; that preserves the predicate's expiry rule, though you should account for it if a single exact timestamp is needed across the entire decision.

If business rules require **one authoritative decision timestamp** for both expiry comparison and `confirmed_at`, compute one authoritative timestamp appropriately and verify how its semantics behave while waiting on locks. Define precisely whether "expired" is measured at command start, row-update time, or commit time. The pattern above accepts confirmation if **unexpired when the predicate evaluates**; it does not promise commit itself completes before `expires_at` if the transaction stalls afterward.

## 5. Two competing transitions: confirm and expire

Alongside confirmation requests, a background worker may mark reservations expired:

~~~sql
UPDATE reservation
SET state = 'EXPIRED',
    updated_at = clock_timestamp(),
    version = version + 1
WHERE reservation_id = :reservation_id
  AND state = 'PENDING'
  AND expires_at <= clock_timestamp()
RETURNING reservation_id, version;
~~~

When two statements target the same row concurrently, the database arbitrates via row write locks. Under PostgreSQL `READ COMMITTED`, an `UPDATE` waiting on another transaction that modifies the same row re-evaluates its `WHERE` condition against the newly committed row version once the first transaction finishes. Consequently, if confirm moved the row to `CONFIRMED`, the expiry worker no longer satisfies `state = 'PENDING'`; if the worker moved it to `EXPIRED`, confirm no longer satisfies the predicate.

~~~mermaid
sequenceDiagram
    participant C as Confirm request
    participant D as Database
    participant E as Expiry worker
    C->>D: UPDATE ... WHERE state=PENDING AND not expired
    E->>D: UPDATE ... WHERE state=PENDING AND expired
    Note over D: Serialize writes on the same row
    D-->>C: May update 1 or 0 rows
    D-->>E: May update 1 or 0 rows
    Note over C,E: Two distinct terminal states cannot both succeed for the same version
~~~

At the exact boundary, both predicates must agree: confirmation uses `expires_at > now` and expiration uses `expires_at <= now`. Never let two services evaluate deadlines using different time zones, rounding rules, or unsynchronized clocks.

**Note:** "confirmation succeeded" means only that the database accepted a state transition. It does not prove an external payment was processed exactly once. Side effects outside the database may require workflows, idempotency, and separate reconciliation.

### 5.1. Cancellation must also be conditional

In this state machine, cancellation is permitted only while still `PENDING`:

~~~sql
UPDATE reservation
SET state = 'CANCELLED',
    cancelled_at = clock_timestamp(),
    updated_at = clock_timestamp(),
    version = version + 1
WHERE reservation_id = :reservation_id
  AND tenant_id = :tenant_id
  AND state = 'PENDING'
RETURNING reservation_id, version;
~~~

If post-confirmation cancellation is allowed, add dedicated transitions and compensating actions such as refunds; never silently flip `CONFIRMED → CANCELLED` and pretend the entire business workflow is done.

## 6. Executing transaction and outbox in Java/JDBC

In Java applications, write paths should sit in the application service/repository owning the state. The following example uses PostgreSQL, Java 17+, and JDBC to update a reservation **and insert an outbox record** in one transaction. If writing the outbox fails, the confirmation state change also rolls back.

Minimal outbox schema:

~~~sql
CREATE TABLE reservation_outbox (
    event_id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL
        REFERENCES reservation(reservation_id),
    version_after BIGINT NOT NULL,
    event_type TEXT NOT NULL CHECK (
        event_type IN (
            'ReservationConfirmed',
            'ReservationCancelled',
            'ReservationExpired'
        )
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ,
    UNIQUE (reservation_id, version_after)
);
~~~

Java example:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;
import javax.sql.DataSource;

record Confirmation(UUID reservationId, long version, Instant confirmedAt) {}

public final class ReservationWriter {
    private final DataSource dataSource;

    public ReservationWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<Confirmation> confirm(
            UUID tenantId, UUID reservationId, long expectedVersion)
            throws SQLException {

        if (expectedVersion < 1) {
            throw new IllegalArgumentException("Invalid expected version");
        }

        String updateSql = """
                UPDATE reservation
                SET state = 'CONFIRMED',
                    confirmed_at = clock_timestamp(),
                    updated_at = clock_timestamp(),
                    version = version + 1
                WHERE reservation_id = ?
                  AND tenant_id = ?
                  AND state = 'PENDING'
                  AND version = ?
                  AND expires_at > clock_timestamp()
                RETURNING version, confirmed_at
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                Confirmation confirmed;
                try (PreparedStatement statement =
                        connection.prepareStatement(updateSql)) {
                    statement.setObject(1, reservationId);
                    statement.setObject(2, tenantId);
                    statement.setLong(3, expectedVersion);

                    try (ResultSet result = statement.executeQuery()) {
                        if (!result.next()) {
                            connection.rollback();
                            return Optional.empty();
                        }
                        confirmed = new Confirmation(
                                reservationId,
                                result.getLong("version"),
                                result.getTimestamp("confirmed_at").toInstant()
                        );
                    }
                }

                String outboxSql = """
                        INSERT INTO reservation_outbox
                            (event_id, reservation_id, version_after, event_type)
                        VALUES (?, ?, ?, 'ReservationConfirmed')
                        """;
                try (PreparedStatement statement =
                        connection.prepareStatement(outboxSql)) {
                    statement.setObject(1, UUID.randomUUID());
                    statement.setObject(2, confirmed.reservationId());
                    statement.setLong(3, confirmed.version());
                    statement.executeUpdate();
                }

                connection.commit();
                return Optional.of(confirmed);
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
~~~

**Reading this example properly:**

- Before calling the repository, the application layer must authenticate actor and tenant, authorize confirmation, and validate inputs.
- `Optional.empty()` means **no row matched the update conditions**; it does not distinguish missing, cancelled, expired, or version conflict.
- When the update returns a row, the outbox records an event tied to the **post-update version** in the same transaction.
- This code does not publish directly to a message broker inside the transaction. A separate publisher reads the outbox **after commit** and retries on failure; consumers must handle duplicate messages.
- `result.getTimestamp(...).toInstant()` reads the confirmation timestamp; verify your driver's `TIMESTAMPTZ` mapping and UTC/time-zone policies.
- This snippet omits **idempotency keys**, actor auditing, HTTP error mapping, timeouts, metrics, and uncertain commit-outcome classification; the next section covers those patterns.

At `connection.commit()`, if connectivity drops, the application may **not know whether the transaction committed**. Never blindly turn any `SQLException` into "retry creating/executing the operation again" without reconciliation.

## 7. Reaching the target state is not proof of the same request

Suppose request A confirms successfully, but the response is lost. The client resends the same command; `state = 'PENDING'` no longer holds, so 0 rows are updated. If the API immediately reports "cannot confirm," the user may mistakenly think the first attempt failed.

Conversely, if the state is `CONFIRMED` because a **different request** succeeded, the API must not reply "here is your confirmation" just because the target state happens to match.

**Idempotency** requires identifying *the same business intent*, typically via a stable `request_id` and payload fingerprint:

~~~sql
CREATE TABLE reservation_command (
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    reservation_id UUID NOT NULL,
    command_type TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    outcome TEXT NOT NULL,
    reservation_version BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, request_id)
);
~~~

A complete command flow should:

1. Accept a `request_id` kept stable by the client/origin across retries, along with a validated payload.
2. Inside the transaction, ensure only one execution processes that key (e.g., insert a unique command row and lock/check via a clear protocol).
3. If the key is already completed, compare payload hashes and return **the stored outcome**; if the payload differs, reject the misused key.
4. If the key is new, run the conditional update, record command status/outcome, and write the outbox **in the same transaction**.
5. If connectivity drops at commit, retries look up the outcome by key once the database recovers rather than issuing an independent command with a new ID.

`reservation_command` illustrates the table structure, **not a complete idempotency implementation**. Declaring `PRIMARY KEY(request_id)` alone does not handle concurrent in-flight attempts, pending states, timeouts, and response replay. You must design the read/write protocol and conflict rules accordingly. `reservation_outbox` and `reservation_command` also serve distinct purposes: **reliable event publishing** versus **remembering the outcome of an intent**.

## 8. Comparing concurrency-control strategies

| Strategy | Usage | Strengths | Limits to understand |
| --- | --- | --- | --- |
| **Conditional UPDATE** | `UPDATE ... WHERE state = ...`; check affected rows | Concise, atomic for one command, blocks invalid transitions | May lack scope for multi-row invariants |
| **Optimistic locking** | Add `WHERE version = :expected`, increment version | Blocks overwriting decisions based on stale reads | Conflicts rise on hot rows; requires re-reading |
| **Pessimistic locking** | `SELECT ... FOR UPDATE` in transaction, then check/write | Clear for multi-step logic on the same row | Lock waits, deadlocks, timeouts; transactions must stay short |
| **Serializable transactions** | Database verifies serial-equivalent execution schedules | Protects complex multi-row invariants if used consistently | Must handle serialization failures with safe retries |
| **Unique / foreign key / CHECK** | Schema constraints | Enforces correctness across all write paths within scope | Cannot express all historical state-transition rules alone |

"Strongest" is not always best. `UPDATE inventory SET available = available - ? WHERE available >= ?` can suffice for a non-negative single-row quantity invariant. Moving money between two accounts requires updating both balances, writing ledger entries, and protecting related invariants **in the same transaction**; a single-row predicate is not enough.

### 8.1. Conditional inventory deduction example

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
RETURNING available, version;
~~~

Validate `quantity > 0` before writing and enforce `CHECK (available >= 0)` where supported. If `quantity = -5`, `available >= -5` evaluates true and subtracting a negative number **increases inventory**, so input validation cannot be skipped. Likewise, never assume order creation and payment capture committed solely because the inventory deduction succeeded: use clear transactions and business boundaries.

## 9. APIs, authorization, and outcome classification

An application should not return the same generic message for every `UPDATE` affecting 0 rows:

| Verified outcome | Suitable response | Notes |
| --- | --- | --- |
| ID missing within authorized scope | `404 Not Found` | Do not leak another tenant's existence |
| Object exists, state disallows transition | `409 Conflict` | May include current state if caller is authorized |
| Client sent stale version | `409 Conflict` or `412 Precondition Failed` | `412` is standard when HTTP preconditions like `If-Match` fail |
| Request already processed under same idempotency key | Return recorded outcome | Only after matching key and payload |
| Invalid payload | `400` or `422` per API contract | Do not attempt DB write on obvious validation failures |
| Database unreachable, infrastructure failure | `5xx` / retry per policy | Never misreport as "cancelled" or "not found" |

When APIs expose ETag/version, clients send `If-Match` meaning "update only if the version I saw is still current." The server maps that precondition into `WHERE version = :expected` or equivalent. **ETags must be generated and compared per API contract**—never use low-resolution `updated_at` timestamps as concurrency tokens.

**Authorization is an independent requirement:** `tenant_id`, owner, and action permissions must be verified from the authenticated identity. Putting `tenant_id` in `WHERE` narrows update scope but does not replace full authorization policies, and tenant must never be accepted blindly from unverified request fields.

## 10. When rules span multiple rows or systems

### 10.1. Multiple rows in the same database

Suppose confirming a booking must atomically:

- Transition the reservation state.
- Deduct event quota or mark a seat taken.
- Write a receipt and outbox event.

Every write must carry appropriate predicates. If quota runs out, **roll back the entire transaction** rather than leaving the reservation `CONFIRMED` with no seat. Use consistent lock ordering to minimize deadlocks, and add schema constraints for expressible invariants (e.g., a unique index preventing a seat from being claimed twice).

A single `UPDATE reservation ... WHERE state = 'PENDING'` does not protect a one-to-one seat-to-holder invariant if multiple reservations target the same seat. Correct design enforces conditions on **the authoritative record** owning that invariant, backed by appropriate locks/constraints and transactions.

### 10.2. Across multiple services or databases

Suppose confirming a reservation calls an external payment gateway. The database and payment gateway **do not share an ACID transaction**. Never hold a database transaction open across unbounded network calls, and never assume `connection.rollback()` reverses a captured charge.

A sound pattern is:

~~~mermaid
flowchart LR
    A["Confirm command"] --> B[("DB: conditional update + outbox")]
    B --> C["Publisher / worker"]
    C --> D["External service"]
    D --> E["Webhook / result with idempotency key"]
    E --> F["Conditional update to next state"]
~~~

Real workflows often need intermediate states like `PAYMENT_PENDING`, `PAYMENT_CONFIRMED`, and compensating actions on failure. The diagram illustrates the general pattern—**not a mandate to mark `CONFIRMED` before payment conditions are truly met**. Choose transition timing to match business commitments; every webhook and retry must be deduplicated/reconciled by ID, version, and state.

## 11. Batch workers with state predicates

An expiry worker can process reservations individually, yet across millions of rows it must avoid one giant statement that spikes lock duration, WAL, and transaction API latency. A PostgreSQL batching strategy:

~~~sql
WITH due AS (
    SELECT reservation_id
    FROM reservation
    WHERE state = 'PENDING'
      AND expires_at <= clock_timestamp()
    ORDER BY expires_at, reservation_id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
UPDATE reservation AS r
SET state = 'EXPIRED',
    version = version + 1,
    updated_at = clock_timestamp()
FROM due
WHERE r.reservation_id = due.reservation_id
  AND r.state = 'PENDING'
  AND r.expires_at <= clock_timestamp()
RETURNING r.reservation_id, r.version;
~~~

This selects a bounded slice of due rows, locks available ones, and skips rows locked by other workers so multiple workers can run concurrently. **`SKIP LOCKED` does not guarantee strict fairness or draining every row in a single pass**; workers must loop and monitor backlog. The snippet also omits outbox writes; in production, write required events/tasks **in the same transaction** before committing if downstream systems depend on expiry notices.

Measure batch size, transaction duration, lock waits, and worker throughput. If rows are repeatedly skipped due to hot locks, add alerting and retry policies. Never bulk-delete stateful entities when audit history must be preserved.

## 12. Migrations, auditing, and security

### 12.1. Evolving a state machine across application versions

Suppose you later add `PAYMENT_PENDING`. That is not merely adding a string to `CHECK`: audit all write paths, `WHERE state IN (...)` clauses, UIs, consumers, dashboards, and reports.

Follow **expand–migrate–contract**:

1. Expand schema/contract so running versions can read the new state without failing.
2. Update producers/consumers and repositories to support new transitions while remaining backward-compatible during rolling deploys.
3. Backfill historical rows **only when evidence supports it**; never guess past states from timestamps alone.
4. Roll out new write logic and test mixed application versions running concurrently.
5. Only after confirming no legacy writer can violate invariants, tighten constraints and retire old transitions/fields.

Never let an older worker keep running `UPDATE ... WHERE state = 'PENDING'` under legacy rules once `PENDING` requires new payment preconditions in the new version.

### 12.2. State logs and intervention permissions

Useful audit fields include `reservation_id`, old/new state, version, actor, command source, request ID, timestamp, and reason. Having only current state cannot explain the sequence of transitions.

When auditing is mandatory, **write it in the same transaction** as the update or via an outbox event carrying the full contract payload. An outbox meant for message delivery is not automatically a long-term audit log: it may be purged after publishing, lack actor metadata, or lack immutability guarantees.

Update paths must enforce authorization; never accept a client-supplied `state = 'CONFIRMED'` into an unconditional SQL update. Restrict direct SQL privileges for components that do not own the state machine. Corrupted records caused by admin mistakes or migrations must be repaired via audited, backed-up, verified procedures rather than silently patching history.

## 13. Observing performance and common failure modes

| Symptom | What to inspect | Remediation |
| --- | --- | --- |
| Many updates return 0 rows | State/version conflict rate, duplicate retries, past deadlines | Classify by business cause, tune UX/retries; do not blindly raise timeouts |
| p99 latency spikes under concurrent writes | Hot rows, lock waits, long transactions, pool waiting | Shorten transactions, reduce contention, rethink data boundaries |
| Expirations fall behind | Worker backlog, partial index usage, batch size, long-held locks | Monitor lag, tune batch sizes, shard work, cap batch time |
| API returns success with no event | Outbox outside transaction, publisher failure | Write outbox atomically and monitor publish/replay |
| Duplicate events delivered | At-least-once delivery, publisher retries | Idempotent consumers keyed by event ID/version |
| Transaction committed, client got error | Connection drop at commit | Reconcile via request ID/receipt; never rerun blindly |
| Replica data differs from primary state | Replication lag or uninvalidated cache | Route read-your-writes decisions to primary/fresh source |

**Indexes:** updating by `reservation_id` (primary key) finds the row quickly via the PK index and checks `state`, `tenant_id`, and `version`. Avoid adding indexes for every column in `WHERE`, as each index slows writes. For worker queries `WHERE state='PENDING' AND expires_at <= ...`, a partial index on expiry time helps; verify with query plans and real metrics.

When transactions contend on the same row, **indexes cannot eliminate contention caused by an invariant requiring serialized decisions on that row**. If one event receives tens of thousands of reservations, redesign quota partitioning, sharding, or write distribution rather than merely tuning SQL.

## 14. Testing concurrency and connection failures

Sequential tests cannot prove a conditional update works under race conditions. Use multiple independent connections and synchronization barriers to induce contention:

| Scenario | Expected outcome |
| --- | --- |
| Two clients concurrently confirm `PENDING` reservation v1 | Only one modifies the row and commits; the other gets conflict or valid no-op |
| Client A confirms while worker B expires | Never commit two terminal states; outcome respects the chosen deadline boundary |
| Client sends stale version after admin extends expiry | Row unchanged; caller re-reads new version per permissions |
| Cancel an already `CONFIRMED` reservation | Blocked by current state machine |
| Confirm right at or past `expires_at` | Strictly honors the chosen `>` and `<=` boundary |
| Outbox INSERT fails after UPDATE | Both state change and outbox roll back |
| Connection drops at commit | Do not assume failure; request ID reconciliation path works |
| Retry with same request ID and payload | Returns prior outcome; no duplicate events or side effects |
| Same request ID with different payload | Rejected as conflict instead of reusing prior outcome |
| Tenant B probes Tenant A's reservation ID | No data modified and no forbidden info leaked |
| Millions of expired reservations | Bounded batch processing; track lag without breaking API p99 |

After requests complete, assert **committed DB state**, version, outbox event counts, and receipts/idempotency records—not just HTTP status codes. Repeat race tests across controlled schedules to catch intermittent bugs.

### 14.1. Applied exercise

An order follows `CREATED → PAID → SHIPPED`; buyers can cancel while `CREATED`, and a payment worker updates `CREATED → PAID`. A user and a webhook act concurrently while the network is flaky.

**Complete the following:**

1. Write the valid state-transition table and define exact preconditions for cancellation.
2. Write `UPDATE ... WHERE` to transition `CREATED → PAID` only if the version matches, and the corresponding cancel update.
3. Explain the outcome if cancel and payment confirmation arrive simultaneously; state business precedence if any.
4. Explain why reading `SELECT status` first and running an unconditional `UPDATE` is wrong.
5. Design a request ID scheme so duplicate payment callbacks never apply twice, even if the first committed and lost its response.
6. Propose three monitoring metrics and five concurrency or connection-failure test cases.

**Solution guidance:** both updates require `status = 'CREATED'` plus matching version/permission predicates; exactly one transition wins per database serialization on that row. Payment callbacks need idempotency keyed by the provider's event ID and a procedure for handling payments captured after the order was already cancelled. Never treat a failed state update as having refunded the payment; refunds are a separate business step requiring reconciliation and possible compensation.

## 15. Conditional update design checklist

- [ ] Defined the state machine, terminal states, and legal transitions.
- [ ] Every state-changing command carries `WHERE state = ...` directly at the authoritative writer.
- [ ] Added `version` predicates whenever decisions depend on previously read attributes.
- [ ] Tenant, owner, permission, and deadline checks come from trusted context.
- [ ] Distinguished `0` affected rows from SQL/timeout errors, diagnosing causes when needed.
- [ ] Never treat `UPDATE` return values as committed while remaining transaction steps can fail.
- [ ] State transitions, dependent rows, and mandatory audit/outbox entries commit atomically.
- [ ] Designed idempotency, request IDs, and reconciliation for commit-time connection losses.
- [ ] Prevented workers, imports, or migrations from bypassing state-machine rules or authorization.
- [ ] Measured lock waits, hot rows, p95/p99 latency, worker backlog, and index impact.
- [ ] Tested concurrent writes, stale versions, boundary expirations, rollbacks, and retries.
- [ ] Planned state-machine migrations, backups/restores, and monitoring for invalid states.

**Takeaway:** Checking whether a transition from current state to target state is allowed must happen **inside the authoritative write operation itself**, not solely in Java beforehand. `UPDATE ... WHERE state ... AND version ...` combined with affected-row checks forms the foundation for safe state transitions under concurrent load. Protecting the full business operation still requires transactions, constraints, authorization, idempotency, audits/outbox, commit-failure reconciliation, and concurrency testing.
