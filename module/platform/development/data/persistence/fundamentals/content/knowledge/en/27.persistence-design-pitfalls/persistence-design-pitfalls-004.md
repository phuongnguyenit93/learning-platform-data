# Using Check-Before-Write Instead of a Unique Constraint

> **Chapter:** Design Pitfalls  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding data durability and correctness in Java, from data modeling, schemas, queries, indexes, transactions, isolation, and concurrency to repository design, security, migrations, operations, and testing.

## Learning Objectives

After this lesson, learners can:

1. Explain the **time-of-check to time-of-use (TOCTOU)** pitfall when an application executes `SELECT` to check before `INSERT` or `UPDATE`.
2. Demonstrate why two transactions can both observe "does not exist yet" under PostgreSQL `READ COMMITTED` and both try to write the same value despite careful application checks.
3. Place a **database unique constraint/unique index** as the enforcement mechanism for uniqueness invariants, while optionally keeping Java-layer prechecks for user experience.
4. Design `INSERT ... ON CONFLICT` operations, classify `SQLSTATE 23505`, and handle transaction rollbacks and idempotency without masking concurrency errors.
5. Scope uniqueness properly by tenant, active state, case sensitivity rules, `NULL`, and historical data.
6. Write integration tests with two real transactions/connections and plan adding unique constraints to populated tables without losing business information.

## 1. Invariants Must Be Enforced Where All Writers Meet

Suppose a ticketing system lets customers reserve a seat for an event. The business rule is:

> For the same event, at any given time, **one seat may belong to at most one active booking**.

A Java API might be implemented like:

```java
// COUNTEREXAMPLE: unsafe under concurrency if the DB lacks UNIQUE.
public BookingResult reserve(long eventId, String seatCode, long userId) {
    if (repository.existsByEventIdAndSeatCode(eventId, seatCode)) {
        return BookingResult.alreadyBooked();
    }

    repository.insert(eventId, seatCode, userId);
    return BookingResult.success();
}
```

This sequence looks reasonable for a single request. In real applications, however, multiple threads, pods, jobs, migration scripts, or consumers can concurrently write to the same database.

The **design flaw** is not asking "is the seat taken yet?"; it is **treating that answer as proof that by the time of the write, the seat is still available**. A `SELECT` reflects only a moment or snapshot; between it and `INSERT`, another transaction may have modified the data.

Key point: uniqueness invariants must be **enforced by the database** with a properly scoped constraint/index, because that is where all writers converge.

## 2. TOCTOU Race: Both Requests Pass the Check

Scenario with two transactions T1 and T2, initially seat A12 of event 9 is unbooked:

| Step | Transaction T1 | Transaction T2 |
| --- | --- | --- |
| 1 | `BEGIN` | `BEGIN` |
| 2 | `SELECT ... WHERE event_id=9 AND seat_code='A12'` -> no row | |
| 3 | | `SELECT ...` -> also no row |
| 4 | `INSERT (9, 'A12', ...)` | |
| 5 | | `INSERT (9, 'A12', ...)` |
| 6 | `COMMIT` | `COMMIT` |

If the schema **lacks the corresponding unique constraint**, both rows can be persisted. Even though both `SELECT` statements were accurate when read, the final outcome violates the invariant.

```mermaid
sequenceDiagram
    participant A as Request A / T1
    participant DB as PostgreSQL
    participant B as Request B / T2
    A->>DB: SELECT seat A12 -> not found
    B->>DB: SELECT seat A12 -> not found
    A->>DB: INSERT seat A12
    B->>DB: INSERT seat A12
    Note over DB: Without UNIQUE, two bookings may exist
    A->>DB: COMMIT
    B->>DB: COMMIT
```

This is a **time-of-check to time-of-use** bug. No attacker is required; normal legitimate traffic is enough to trigger the race.

### 2.1. Does Wrapping Both Statements in `@Transactional` Solve It?

No, **placing `SELECT` and `INSERT` inside one transaction is not enough**.

In PostgreSQL `READ COMMITTED`, each statement typically sees committed data matching that statement's snapshot. T1 and T2 can both observe no row existing before either commits. Without a unique constraint, a transaction does not invent a business rule saying "only one seat A12".

Under `REPEATABLE READ`, seeing a consistent per-transaction snapshot also **does not create a unique constraint**. PostgreSQL `SERIALIZABLE` can detect non-serializable schedules and abort one transaction, yet the application still must handle `40001`/retries, configure proper isolation across all writers, and carefully define read scope. **A constraint remains the most direct, explicit, and durable way to protect uniqueness.**

### 2.2. Can `SELECT ... FOR UPDATE` Lock a Nonexistent Row?

`SELECT ... FOR UPDATE` locks **existing rows** selected by the query. If seat A12 has no row yet, a `SELECT` returning zero rows has no A12 row to lock that way.

Protocols can be built with **guard rows**, advisory locks, or serializable transactions, but they have their own prerequisites and handling rules. Never replace them with the claim "just run `FOR UPDATE` before `INSERT`". Even when locking to optimize a business flow, keep the DB unique constraint to protect against writers not following the same locking protocol.

## 3. Correct Schema: Uniqueness Constraint Belongs in the Database

Basic PostgreSQL example, considering seat booking without cancellation yet:

```sql
CREATE TABLE seat_booking (
    booking_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id BIGINT NOT NULL,
    seat_code TEXT NOT NULL,
    user_id BIGINT NOT NULL,
    request_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_event_seat UNIQUE (event_id, seat_code),
    CONSTRAINT uq_booking_request UNIQUE (request_id)
);
```

The two constraints carry **two distinct meanings**:

- `UNIQUE (event_id, seat_code)` ensures each seat in an event cannot be booked twice in this model. Seat A12 of event 9 does not conflict with seat A12 of event 10.
- `UNIQUE (request_id)` ensures the same request ID cannot create two bookings. It supports idempotency, though **does not automatically make the API idempotent**: you must also compare payloads and return the committed result.

The database arbitrates contention inside its unique index/constraint mechanism. If two transactions concurrently `INSERT` the same `(event_id, seat_code)`, PostgreSQL cannot allow **both conflicting records** to commit. One transaction may have to wait on the other; once the outcome is known, it proceeds or receives a unique/conflict error depending on the statement and transaction state.

```sql
-- Transaction A
INSERT INTO seat_booking
    (event_id, seat_code, user_id, request_id)
VALUES
    (9, 'A12', 101, '11111111-1111-4111-8111-111111111111');

-- Transaction B: also tries to take A12 of event 9.
-- Without ON CONFLICT, a unique violation may occur.
INSERT INTO seat_booking
    (event_id, seat_code, user_id, request_id)
VALUES
    (9, 'A12', 102, '22222222-2222-4222-8222-222222222222');
```

**There is no need to run `SELECT COUNT(*)` beforehand for the constraint to work.** Every valid write statement is checked by the database.

### 3.1. How Does `UNIQUE` Differ From `PRIMARY KEY`?

- `PRIMARY KEY` uniquely identifies a row and requires key columns to be non-null.
- `UNIQUE` protects one or more business keys, such as `(event_id, seat_code)`, which may differ from the primary key `booking_id`.
- In PostgreSQL, a unique constraint is typically backed by a corresponding unique B-tree index.
- A table can have multiple unique constraints representing **independent invariants**; each index adds write, storage, and maintenance costs.

Do not treat auto-incrementing `booking_id` as proof that two identical seats cannot exist. Two rows with the same `event_id` and `seat_code` still have distinct `booking_id` values if the business unique constraint is missing.

## 4. Prechecks Still Have a Role, Just Not as Referee

An application can check beforehand to display "seat currently taken" without failing an `INSERT` in common flows. That is strictly a **UX hint**, not a correctness layer.

A sound flow:

```mermaid
flowchart TD
    A["Receive seat booking request"] --> B["Validate input and authorization"]
    B --> C["Optional: display seat status"]
    C --> D["INSERT inside transaction"]
    D --> E{"Does unique constraint allow?"}
    E -- "Yes" --> F["COMMIT and return booking"]
    E -- "No" --> G["409 Conflict / handle idempotency"]
```

If `SELECT` returned "available" yet `INSERT` returned conflict because another transaction just won, the valid outcome is **seat unavailable**. Do not treat it as a random infrastructure error and blindly retry forever.

If you only need to know "did the booking attempt succeed?", a single `INSERT ... ON CONFLICT` is often simpler than two round trips (`SELECT` then `INSERT`), while eliminating the gap between checking and writing.

## 5. PostgreSQL `ON CONFLICT`: Contention Handling at the Database Level

For seat reservation, we want "insert if absent; if already taken, return a business failure." PostgreSQL supports:

```sql
INSERT INTO seat_booking
    (event_id, seat_code, user_id, request_id)
VALUES
    (9, 'A12', 101, '33333333-3333-4333-8333-333333333333')
ON CONFLICT (event_id, seat_code) DO NOTHING
RETURNING booking_id;
```

Behavior:

- Returns **one row** (`booking_id`) when insert succeeds.
- Returns **zero rows** upon conflict on the constraint matching `(event_id, seat_code)` with `DO NOTHING`.
- Hitting a **different** constraint, such as `uq_booking_request`, can still raise error `23505`, because the conflict target specifies only the seat constraint.

Do not mistake `DO NOTHING` for "all errors are swallowed". It handles conflicts only for the declared target. `RETURNING` lets the application distinguish **booking created** from **not created due to conflict**, rather than treating 0 rows as a successful reservation.

### 5.1. Using `DO UPDATE` Is Not Always Appropriate

A statement like:

```sql
-- BUSINESS COUNTEREXAMPLE: do not use to steal someone else's seat.
INSERT INTO seat_booking
    (event_id, seat_code, user_id, request_id)
VALUES
    (9, 'A12', 102, '44444444-4444-4444-8444-444444444444')
ON CONFLICT (event_id, seat_code)
DO UPDATE SET user_id = EXCLUDED.user_id;
```

May succeed SQL-wise yet **reassign seat A12 to the later arrival**, violating business expectations. `UPSERT` does not automatically mean correct.

`ON CONFLICT DO UPDATE` fits certain status/counter updates where overwriting is explicitly defined; preconditions, concurrency control, and side effects must still be evaluated. For a seat booked once, `DO NOTHING` or a unique violation mapped to `409 Conflict` is usually the intended semantics.

### 5.2. Do Not Query Right After Conflict in the Same Statement Expecting to See the Winner

Under `READ COMMITTED`, `INSERT ... ON CONFLICT DO NOTHING` can skip inserting due to conflict with a concurrent transaction whose **row is not yet visible to the current statement's snapshot**. Therefore, do not assume a `SELECT` inside the same statement/CTE will always find the conflicting booking.

If you need to distinguish "my old request ID" from "someone else took the seat", execute a **fresh read statement after the conflict outcome is known**, against the authoritative source and within an appropriate transaction. Also use a durable request key to avoid repeating operations after a commit disconnect.

## 6. Java/Spring JDBC: Letting the Database Decide

A repository can return `OptionalLong` based on `RETURNING`, without checking `exists` beforehand.

```java
import java.util.List;
import java.util.Map;
import java.util.OptionalLong;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class SeatBookingRepository {
    private final NamedParameterJdbcTemplate jdbc;

    public SeatBookingRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public OptionalLong tryInsert(
            long eventId, String seatCode, long userId, UUID requestId) {
        List<Long> ids = jdbc.query("""
            INSERT INTO seat_booking
                (event_id, seat_code, user_id, request_id)
            VALUES
                (:eventId, :seatCode, :userId, :requestId)
            ON CONFLICT (event_id, seat_code) DO NOTHING
            RETURNING booking_id
            """,
            Map.of(
                "eventId", eventId,
                "seatCode", seatCode,
                "userId", userId,
                "requestId", requestId
            ),
            (rs, index) -> rs.getLong("booking_id"));

        return ids.isEmpty()
                ? OptionalLong.empty()
                : OptionalLong.of(ids.get(0));
    }
}
```

Service coordinating transaction and outcome:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

public class SeatAlreadyBookedException extends RuntimeException {
    public SeatAlreadyBookedException() {
        super("Seat already booked");
    }
}

@Service
public class SeatReservationService {
    private final SeatBookingRepository bookings;

    public SeatReservationService(SeatBookingRepository bookings) {
        this.bookings = bookings;
    }

    @Transactional
    public long reserve(
            long eventId, String seatCode, long userId, UUID requestId) {
        if (eventId <= 0 || userId <= 0 || requestId == null
                || seatCode == null || seatCode.isBlank()) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        return bookings.tryInsert(
                eventId, seatCode, userId, requestId)
            .orElseThrow(SeatAlreadyBookedException::new);
    }
}
```

In a real application:

- `userId` must come from an **authenticated context**, never trusting a client-declared parameter.
- `seatCode` must be normalized per business contract (e.g., whether `a12` and `A12` count as the same), consistently between Java and DB.
- `@Transactional` must be invoked **through the Spring proxy**, with matching transaction manager and `DataSource`; never call `this.reserve(...)` assuming transactions trigger under standard proxy config.
- `SeatAlreadyBookedException` can map to HTTP `409 Conflict`. When the method returns through the proxy and commits cleanly, the client receives the booking ID; however, if connectivity drops around commit, the outcome may be **unknown**.
- The unique constraint on `request_id` can still throw `DuplicateKeyException` on retries of the same request. Section 8 covers the protocol for returning the prior result; do not treat the snippet above as a complete idempotency API.

**Main benefit:** even if two pods call `tryInsert` simultaneously for seat A12, the database guarantees at most one valid booking is created. This behavior does not depend on JVM synchronization or both requests hitting the same instance.

## 7. Does Using JPA/Spring Data JPA Change Anything?

Spring Data JPA helps load/save entities, yet `existsByEventIdAndSeatCode(...)` followed by `save(...)` **still has the exact same race**. Persistence context/dirty checking is not a unique constraint.

Example entity mapping constraints:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

@Entity
@Table(
    name = "seat_booking",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uq_event_seat",
            columnNames = {"event_id", "seat_code"}),
        @UniqueConstraint(
            name = "uq_booking_request",
            columnNames = {"request_id"})
    }
)
public class SeatBooking {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "booking_id")
    private Long bookingId;

    @Column(name = "event_id", nullable = false)
    private Long eventId;

    @Column(name = "seat_code", nullable = false)
    private String seatCode;

    @Column(name = "user_id", nullable = false)
    private Long userId;

    @Column(name = "request_id", nullable = false)
    private java.util.UUID requestId;

    protected SeatBooking() {}
    // Appropriate constructors/domain methods should be added.
}
```

`@Table(uniqueConstraints = ...)` expresses mapping/schema intent, yet **does not replace controlled production migrations**. Verify that the unique constraints actually exist in PostgreSQL via DDL/migrations rather than trusting annotations alone.

Special notes when testing:

- `save(...)` might not execute SQL immediately; unique violations can surface at `flush` or `commit`.
- `saveAndFlush(...)` forces a flush yet **does not equal commit**; commit can still fail afterward.
- Once a transaction suffers a unique error, do not catch the exception inside the transaction and keep using the persistence context as if nothing happened. Roll back/close the failed transaction and handle business conflicts at an appropriate **outer boundary**.
- Using `@Transactional` on tests with default auto-rollback can make a test "pass" without observing real commits. Concurrency tests must use independent transactions and verify data after they finish.

## 8. Distinguishing Business Conflict From Idempotency

The schema in Section 3 answers two distinct questions:

1. **Does seat A12 already belong to any booking?** Answered by `UNIQUE (event_id, seat_code)`.
2. **Has request `request_id = K` already been processed?** Answered by `UNIQUE (request_id)` plus durable storage of its outcome.

If a client retries after receiving no response, it must use the **same request ID**. Generating a fresh UUID prevents unique request tracking from recognizing the prior call; seat uniqueness may still reject, yet the app cannot tell "my own seat from the prior attempt" apart from "someone else booked it".

Suggested protocol:

```mermaid
flowchart TD
    A["POST /booking with requestId K"] --> B["Look up durable result by K"]
    B --> C{"Does K exist?"}
    C -- "Yes, payload matches" --> D["Return saved result"]
    C -- "Yes, payload differs" --> E["409 Conflict: key reused with different content"]
    C -- "No" --> F["Try INSERT, database enforces UNIQUE"]
    F --> G{"INSERT succeeds?"}
    G -- "Yes and commits" --> H["Return new booking"]
    G -- "Conflict/timeout" --> I["Rollback/reconcile K in new transaction"]
    I --> B
```

The diagram depicts a **protocol**, not an infinite loop. You need timeouts/budgets, retries with backoff, and an `UNKNOWN` status if the authoritative DB is unreachable. Pre-reading by `request_id` also has races; the unique constraint remains the final arbiter.

Example reconciliation query:

```sql
SELECT booking_id, event_id, seat_code, user_id, request_id
FROM seat_booking
WHERE request_id = :requestId;
```

| Outcome | Action |
| --- | --- |
| Found `K` and payload matches event, seat, user | Return old booking, write nothing new. |
| Found `K` but payload differs | Return idempotency key conflict, do not overwrite. |
| No `K`, seat already taken by another request | Return "seat unavailable"; do not claim success for K. |
| No `K` and seat not taken | May retry write with **same K** per retry protocol. |
| Primary unreachable | Do not assume rolled back; report unknown outcome/continue reconciliation. |

Notably, a connection-loss exception **right at COMMIT** does not prove the DB rolled back. Unique constraints prevent double writes, yet the API must still read authoritative state to determine whether the earlier attempt succeeded.

## 9. Types of "Uniqueness" Must Be Defined Precisely

`UNIQUE(email)` or `UNIQUE(seat_code)` does not always match the true requirement. Define the **identity domain and comparison rules** before creating indexes.

### 9.1. Scoped by Tenant or Parent

If usernames must be unique only within each tenant:

```sql
CREATE TABLE tenant_user (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    username TEXT NOT NULL,
    CONSTRAINT uq_tenant_username UNIQUE (tenant_id, username)
);
```

Table-wide `UNIQUE(username)` would reject valid usernames across different tenants. `UNIQUE(tenant_id, username)` allows identical names across tenants, yet you must still enforce tenant/authorization predicates on reads and writes.

**Never trust a tenant ID supplied by a client** if the user lacks authorization for that tenant. Unique constraints prevent duplicate keys; they do not by themselves protect data from cross-tenant access.

### 9.2. "Active" Records vs. Canceled History

If business rules allow canceling a booking and rebooking the same seat, a unique constraint **over all history** rejects valid cases. You can use a **partial unique index** covering uncanceled records.

An **alternative** example schema (do not run alongside the global `uq_event_seat` constraint from Section 3):

```sql
CREATE TABLE seat_booking_history (
    booking_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id BIGINT NOT NULL,
    seat_code TEXT NOT NULL,
    user_id BIGINT NOT NULL,
    canceled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX uq_active_event_seat
ON seat_booking_history (event_id, seat_code)
WHERE canceled_at IS NULL;
```

Meaning: many historical canceled records can exist for the same `(event_id, seat_code)`, yet **at most one record has `canceled_at IS NULL`**. If "active" status also depends on hold expiration, payment, or time windows, design matching invariants/constraints; do not assume a partial index like the above handles every state automatically.

With a partial unique index, `ON CONFLICT` may need to specify the matching conflict target/predicate so PostgreSQL infers the unique index; you cannot default to `ON CONFLICT ON CONSTRAINT uq_active_event_seat` because this is an **index**, not a table unique constraint declared via `ADD CONSTRAINT`.

### 9.3. Case Sensitivity, Whitespace, and Normalization

Plain PostgreSQL `TEXT` compares according to configured collation/operator rules. If business rules consider `Alice` and `alice` the same name, design **one normalization rule enforced by the DB**.

Example functional unique index:

```sql
-- Illustration for tenant_user; depends on case, Unicode,
-- and collation policies used in the actual system.
CREATE UNIQUE INDEX uq_tenant_username_normalized
ON tenant_user (tenant_id, lower(btrim(username)));
```

Do not add this index while usernames differing only by case/whitespace already exist without cleaning duplicates first; index creation will fail. Nor assume `lower(btrim(...))` solves every Unicode, email normalization, or international name edge case. "Same identifier" rules must be defined in the domain and tested against the exact database/collation.

Applying normalization defaults in Java on `username` does not stop a SQL script or another service from bypassing normalization; a unique index following the same rule protects every writer.

### 9.4. Nullable Columns: `NULL` Is Not Always Treated as Duplicate

In PostgreSQL, ordinary unique constraints allow multiple rows with `NULL` in corresponding positions because `NULL` values are not treated as equal under default uniqueness checks.

```sql
CREATE TABLE external_reference (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    external_id TEXT,
    UNIQUE (tenant_id, external_id)
);

-- With standard UNIQUE, multiple rows with tenant_id = 7,
-- external_id = NULL are permitted.
```

If business rules state `NULL` must be treated as the same value for uniqueness, PostgreSQL **15+** supports `NULLS NOT DISTINCT`:

```sql
-- Alternative schema example on a supported PostgreSQL version.
CREATE TABLE external_reference_strict (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    external_id TEXT,
    CONSTRAINT uq_tenant_external_strict
        UNIQUE NULLS NOT DISTINCT (tenant_id, external_id)
);
```

Do not arbitrarily enforce "only one null `external_id` per tenant" if `NULL` genuinely means "not yet assigned" and many unassigned rows exist. In that case, ordinary nullable uniqueness is usually right.

## 10. When Writes Conflict: SQL Errors and Transactions

When using a regular `INSERT` and PostgreSQL detects a unique violation, SQLSTATE is `23505`. Spring JDBC typically translates this into `DuplicateKeyException` or a subtype of `DataIntegrityViolationException` depending on driver/translator.

```java
// Sketch at the API/application boundary, outside the failed
// transaction: do not swallow SQLException and continue using the
// same PostgreSQL transaction in an aborted state.
try {
    long bookingId = reservationService.reserve(
        eventId, seatCode, authorizedUserId, requestId);
    return httpCreated(bookingId);
} catch (SeatAlreadyBookedException conflict) {
    return httpConflict("Seat already booked");
}
```

`httpCreated` and `httpConflict` are **illustrative** HTTP mappers, not standard Java APIs. In Spring MVC, exceptions can be mapped via `@ControllerAdvice`/`@ExceptionHandler` after the transaction has ended.

Mistakes to avoid:

- **Catch and return success:** if a unique violation occurred, no new booking exists; return the accurate business result.
- **Catch inside transaction and run more SQL:** in PostgreSQL, many errors leave the transaction *aborted* until rollback or rolling back to a proper savepoint.
- **Blind retries:** a unique conflict because someone else took the seat is not a transient error solved by infinite retries.
- **Lumping all `23505` into one error:** inspect the constraint name or operation to distinguish duplicate seat, duplicate request ID, and other unique keys.
- **Treating JPA `saveAndFlush` as commit:** unique violations can be caught on flush, yet the transaction can still fail later; the API should confirm creation only when commit is verified.

`SAVEPOINT` can let an application recover from a failed statement within the same transaction when used properly; however, it does not turn conflicting data valid and does not replace service-boundary design. Absent clear business need, rolling back the failed transaction and handling at an outer layer is simpler and safer.

## 11. Adding Unique Constraints to Already-Populated Tables

A running system may already contain duplicates before the design fix. When adding a new constraint, unique index creation can fail due to invalid historical data.

### 11.1. Find Duplicates Before Changing the Schema

For a history table permitting **only one active booking**:

```sql
SELECT
    event_id,
    seat_code,
    COUNT(*) AS active_count,
    array_agg(booking_id ORDER BY created_at, booking_id) AS booking_ids
FROM seat_booking_history
WHERE canceled_at IS NULL
GROUP BY event_id, seat_code
HAVING COUNT(*) > 1
ORDER BY active_count DESC, event_id, seat_code;
```

Never automatically delete "extra" rows merely to get an index created. Each booking may tie to payments, issued tickets, emails, logs, and refund obligations. Establish an audited, approved **keep/cancel/transfer** rule backed by authoritative records and reconcilable.

### 11.2. Controlled Migration Workflow

1. **Define the real invariant:** which columns form the key, is tenant included, may canceled records repeat, how are `NULL` and normalization handled.
2. **Measure current state:** list duplicate groups, counts, write paths producing duplicates, and referencing tables/payments.
3. **Fix write paths:** deploy conflict-handling code; arrange a migration window or temporary guard so **no new duplicates** are created during cleanup.
4. **Audited data cleanup:** pick valid records per business procedure, resolve dependents, keep evidence; re-verify uniqueness condition.
5. **Create unique constraint/index:** account for lock times and write traffic. For large tables, PostgreSQL supports `CREATE UNIQUE INDEX CONCURRENTLY`, operated within its constraints.
6. **Verify DB truly protects invariant:** run two test transactions in staging, check constraint/index and application error mapping.
7. **Deploy and monitor:** track `23505`/conflicts, lock waits, latency, and errors during rollout; have a runbook if index creation fails.

Example for a **history table not yet having this index**:

```sql
-- Run as a separate DDL step outside a transaction block.
CREATE UNIQUE INDEX CONCURRENTLY uq_active_event_seat
ON seat_booking_history (event_id, seat_code)
WHERE canceled_at IS NULL;
```

`CREATE INDEX CONCURRENTLY` cannot run inside a transaction block, may wait on other transactions, and upon failure can leave behind an **invalid index** requiring investigation/cleanup per procedure. Never assume this command guarantees zero locking or zero write impact.

**Important:** keeping both duplicate-generating data and old code still creating new duplicates while the index runs can cause migration failure. Creating the index "after deleting duplicates" is insufficient if new write races are uncontrolled.

### 11.3. When a Unique Constraint Does Not Fit Historical Rules

If the business must retain all old bookings, use a partial unique index for **ACTIVE rows** instead of table-wide `UNIQUE(event_id, seat_code)`. If one seat has multiple non-overlapping booking/hold time intervals, the real problem may be a **non-overlapping exclusion constraint** rather than simple column-pair uniqueness; model time ranges, appropriate constraints, and explicit renewal/cancellation rules.

Do not distort data to fit a wrong unique constraint. Fix the **data model first**, then apply the right constraint.

## 12. Performance and Operations of Uniqueness

Unique constraints are not free, yet must be evaluated as part of data protection:

| Cost or Phenomenon | Cause | What to Monitor |
| --- | --- | --- |
| `INSERT`/`UPDATE` cost | DB updates unique index and checks conflicts | Write latency, WAL, I/O, throughput. |
| Contention waits on same key | Two writers competing for same natural key | Lock wait, p95/p99, conflict rate. |
| Large unique index | Wide text/composite keys or redundant indexes | Index size, cache hit, vacuum, and bloat. |
| Spike in `23505` | Duplicate requests, retry bugs, idempotency bugs, or traffic attacks | Constraint name, operation, sanitized request key. |
| Slow index migration | Large table, long transactions, duplicate data | Lock wait, progress, free disk space. |

A unique index can often also accelerate reads on its leading columns, yet that does not guarantee every `SELECT` uses the index or every query is fast. Inspect execution plans and real data distributions when tuning.

Never use prechecks to "avoid contention" and then drop the unique constraint. Prechecks can reduce error rates for requests where seats are already known gone, yet cannot eliminate races. If contention on one seat is extreme, consider queues, rate limiting, key-based coordination, or quota design—**still keeping the constraint as final protection**.

## 13. Testing Concurrency Properly Against Real PostgreSQL

Unit tests mocking `existsBy...` returning `false` and `save` succeeding **do not reproduce races** and do not prove DB uniqueness. Integration tests on real PostgreSQL (such as Testcontainers) are needed.

### 13.1. Expected Outcomes Matrix

| Scenario | Correct Outcome |
| --- | --- |
| One valid request for open seat | Creates exactly one booking. |
| Two requests with different `request_id` for same seat | Exactly **one** booking for that seat commits; the other receives conflict. |
| Two requests booking two different seats | Both can succeed absent other constraints. |
| Two different events with same seat code A12 | No conflict if uniqueness is scoped by `event_id`. |
| Retry with same `request_id` and matching payload | Does not create a second booking; returns saved result when API supports idempotency. |
| Retry with same key and different payload | Reports conflict, creates or modifies nothing new. |
| Java gets exception after sending `COMMIT` | Do not assume rollback; reconcile by `request_id` on authoritative DB. |
| `SELECT ... FOR UPDATE` finds no row | Do not treat as having locked an empty slot. |
| Data with `NULL` or case mismatch | Verify against domain rules and chosen unique index/constraint. |

### 13.2. Simple JUnit 5 Concurrency Test

The snippet below assumes `SeatReservationService` is Spring-injected, PostgreSQL Testcontainers is configured via `@DynamicPropertySource` or equivalent, and migrations creating `seat_booking` have run.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class SeatBookingConcurrencyTest {
    @Autowired SeatReservationService service;
    @Autowired JdbcTemplate jdbc;

    @Test
    void twoRequestsCannotBookTheSameSeat() throws Exception {
        // Run against an isolated test database/schema.
        jdbc.update("DELETE FROM seat_booking WHERE event_id = ?", 9001L);

        ExecutorService workers = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);

        try {
            java.util.concurrent.Callable<Boolean> first = () -> {
                start.await();
                return reserveOrConflict(9001L, "A12", 101L);
            };
            java.util.concurrent.Callable<Boolean> second = () -> {
                start.await();
                return reserveOrConflict(9001L, "A12", 102L);
            };

            Future<Boolean> a = workers.submit(first);
            Future<Boolean> b = workers.submit(second);
            start.countDown();

            int successes = (a.get(10, TimeUnit.SECONDS) ? 1 : 0)
                          + (b.get(10, TimeUnit.SECONDS) ? 1 : 0);

            Integer committedRows = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM seat_booking
                WHERE event_id = ? AND seat_code = ?
                """, Integer.class, 9001L, "A12");

            assertEquals(1, successes);
            assertEquals(1, committedRows);
        } finally {
            workers.shutdownNow();
        }
    }

    private boolean reserveOrConflict(
            long eventId, String seatCode, long userId) {
        try {
            service.reserve(
                eventId, seatCode, userId, UUID.randomUUID());
            return true;
        } catch (SeatAlreadyBookedException expectedConflict) {
            return false;
        }
    }
}
```

**Important test limitation:** the latch starts two tasks close together yet **does not guarantee** both passed any precheck before one inserted. It proves the invariant in the observed run, not every possible race schedule. To deterministically reproduce TOCTOU, use **two separate transactions/connections with a barrier after `SELECT` and before `INSERT`**; then both see empty and attempt insert. With the constraint, one is rejected; removing the constraint in **an isolated test schema** allows observing two duplicate rows committed.

Do not annotate the test class with `@Transactional` when the goal is verifying real commits: Spring's test transaction usually rolls back when the test finishes and can mask committed state observations. Verify data through an independent transaction/connection after futures complete.

**Do not turn tests into destructive load:** bound thread counts, timeouts, and test databases; never run `DELETE` statements or provoke races against production databases.

## 14. Common Objections and Answers

| Claim | Why Inaccurate |
| --- | --- |
| "I checked `exists`, so insert cannot duplicate." | The check's truth expires when another transaction writes between statements. |
| "`@Transactional` automatically locks every condition read." | Transactions do not lock arbitrary predicates by default; proper isolation/constraints/protocols are required. |
| "`SELECT FOR UPDATE` locks even nonexistent seats." | Row-level locks apply only to selected rows; no row means no such row lock. |
| "Java `synchronized` is enough." | It coordinates threads only within one JVM/lock scope; misses other pods, workers, scripts, or DB clients. |
| "Raising isolation always replaces unique indexes." | Requires proper isolation across every writer plus abort/retry handling; constraints still express the invariant directly. |
| "`ON CONFLICT DO UPDATE` is always better than `DO NOTHING`." | It can reassign seat/resource ownership wrongly under business rules. |
| "JPA `save` means committed." | SQL can flush late; commit can still fail. |
| "Unique `request_id` alone is enough for idempotency." | Must compare payloads, return durable results, and handle unknown commits. |
| "`UNIQUE(email)` ignores case by default." | Depends on type/collation/comparison rules; normalization must be explicitly designed. |
| "`UNIQUE(nullable_column)` allows only one NULL." | PostgreSQL treats NULLs as distinct by default under unique checks unless `NULLS NOT DISTINCT` is chosen on supported versions. |
| "Just delete duplicates and create the unique index." | Must handle business implications of existing rows, active writers, locks, and rollback plans. |

## 15. Hands-On Exercise: Fixing a Double-Booking Seat API

**Context:** an old bookings table has only `booking_id` as primary key; the API checks `exists` then calls `INSERT`. When two users book A12 simultaneously, two bookings occasionally appear. The stack uses Java/Spring JDBC and PostgreSQL.

**Requirements:**

1. Stand up the table **without business unique constraints** in a test environment. Use two connections with a barrier after `SELECT` to prove both transactions can insert A12.
2. Add `UNIQUE (event_id, seat_code)` and rerun the exact same schedule. Prove at most one booking for seat A12 commits.
3. Implement a repository using `INSERT ... ON CONFLICT (event_id, seat_code) DO NOTHING RETURNING booking_id`, mapping 0 rows to a business conflict.
4. Write an integration test with two independent transactions verifying post-commit state; do not rely on auto-rolling-back `@Transactional` tests.
5. Add `UNIQUE(request_id)` and a retry protocol using the same request ID: matching payload returns old result, differing payload returns conflict, commit disconnect triggers reconciliation.
6. Change requirements to allow canceling a seat and rebooking it. Compare table-wide unique against a partial unique index over bookings with `canceled_at IS NULL`.
7. Test seat names `a12` and `A12`; decide whether they represent the same seat and design normalization/index per that rule.
8. Given historical duplicates, plan an audited cleanup before creating the unique index; simulate a failed `CONCURRENTLY` build and how to detect/clean the invalid index.
9. Measure `23505` counts, lock waits, p95/p99 inserts, and index size as load grows. Do not drop constraints just to reduce error rates.

**Acceptance Criteria:**

| Check | Expected Outcome |
| --- | --- |
| Two concurrent requests with different request IDs for same seat | Only one active booking exists. |
| Two different events having seat A12 | Both can be booked legitimately. |
| Retry same request ID, matching payload | No duplicate write; returns original result per idempotent protocol. |
| Retry same request ID, differing payload | Reports conflict, does not reassign seat. |
| Booking canceled then allowed to rebook | Unique over active state while preserving history. |
| Duplicate historical data still present | Does not fake unique index success; migration cleans duplicates with audit. |
| Lost ACK at commit | Unknown status is reconciled, not blindly retried with new ID. |

**Self-Assessment Questions**

1. What is a TOCTOU bug? Why can two `SELECT` calls both accurately return "absent" yet produce a wrong final result?
2. Why does `@Transactional` under `READ COMMITTED` not replace `UNIQUE`?
3. Does `SELECT ... FOR UPDATE` lock a nonexistent row? What approaches are needed to coordinate before insert?
4. Why must seats be unique by `(event_id, seat_code)` rather than `seat_code` alone?
5. What does 0 rows returned from `ON CONFLICT DO NOTHING RETURNING booking_id` mean? Does it automatically swallow conflicts on `request_id`?
6. When can `ON CONFLICT DO UPDATE` cause a business bug even with valid SQL?
7. Why does JPA `@UniqueConstraint` not replace controlled DDL migrations?
8. How do "duplicate seat" and "duplicate request ID" differ in idempotency?
9. When a unique violation occurs, why shouldn't SQL continue inside the same errored PostgreSQL transaction?
10. Why does a partial unique index fit canceled booking history? What happens if a table-wide unique constraint remains?
11. How do `NULL`, letter case, and tenant scope affect uniqueness definitions?
12. To add a unique constraint to a production table actively receiving writes, what must happen before creating the index and after it is created?

## Key Takeaways

**Checking before writing is not a unique constraint.** `SELECT`/`exists` reports only state observed at one moment; another transaction can slip in before `INSERT`. `@Transactional`, `synchronized`, or adding another precheck does not solve that race. The "no duplicates" invariant must be expressed with an **appropriate `UNIQUE` constraint or unique index in the database**.

In Java, let PostgreSQL arbitrate via `INSERT`/`ON CONFLICT`, classify success and conflict per business rules, and handle commit failures/idempotency using durable keys. Choose the right tenant scope, active state, normalization, and `NULL` semantics; when evolving schemas, clean historical duplicates with audit trails and test concurrency with real transactions. This design preserves consistency even when multiple pods, workers, or clients write concurrently.
