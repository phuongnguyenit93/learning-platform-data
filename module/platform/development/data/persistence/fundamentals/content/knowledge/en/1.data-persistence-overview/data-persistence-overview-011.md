# Learning Roadmap: From Simple Saves to Error Handling and Concurrency

## 1. Why Follow a Structured Persistence Learning Path?

When building a Java application, writing a single record to a database is usually easy. What is far harder is ensuring the record **survives application restarts**, **satisfies business rules**, **never corrupts under concurrent requests**, and **can be recovered when the system fails**.

Persistence is the capability to move state that must endure long-term out of transient process memory, read it back, and maintain its correctness across runs. A single successful `INSERT` is only the beginning. The rest involves data models, schemas, queries, indexes, transactions, isolation, concurrency control, connections, security, backups, and operations.

This lesson is the learning map for the `DATA_PERSISTENCE_FUNDAMENTALS` module. The ultimate goal is designing Java persistence boundaries, explaining tradeoffs, and handling production failure modes rather than merely writing CRUD operations.

### Running Scenario

Consider a workshop registration application with limited capacity. A user selects an event and clicks **Register**. The system must uphold three rules:

1. Remaining seats must never become negative; total registrations must never exceed capacity.
2. Under a one-seat-per-person-per-event policy, one person cannot hold two registrations for the same event.
3. On successful registration, **decrementing seats** and **creating the registration record** must take effect together; if either step fails, the system must not remain half-updated.

These three rules guide every stage of learning. As the system grows, the second rule can later expand into request deduplication (idempotency keys) if one person is allowed to book multiple seats.

## 2. Roadmap of Learning Stages

Follow this sequence: create valid data first, read accurately, update consistently, and then tackle failures and concurrency. You can revisit and optimize earlier stages once real bottlenecks are measured.

| Stage | Question to answer | Practice artifact | Mastery signal |
| --- | --- | --- | --- |
| 1. Save and read | Where does data live after the Java process exits? | Create, read, update, and delete a record | Restart the app and still read back saved data |
| 2. Model and schema | Which constraints must hold regardless of write path? | `events` and `reservations` schema | Keys, relationships, and constraints reject invalid data |
| 3. Queries and indexes | How do we retrieve the right data at acceptable cost? | Queries by event and by user | Able to explain why to add or drop an index |
| 4. Java boundaries | Where do SQL, mapping, and DB errors belong? | Repository/gateway using `DataSource` | Business code stays independent of raw SQL details |
| 5. Transactions | How do multiple related changes succeed together? | Registration flow with `commit`/`rollback` | Mid-operation errors never desynchronize seat counts |
| 6. Errors and recovery | What if connections drop or `commit` outcome is unknown? | Error classification, deduplication, bounded retries | Resubmitting a request never duplicates outcomes |
| 7. Concurrency and isolation | How do two requests competing for the last seat resolve? | Concurrent registration tests | Never exceeds capacity; can explain how the DB enforces rules |
| 8. Evolution and operations | How does data stay safe during deploys and long-term operation? | Migrations, access control, backup restores | Schema changes and restores are tested and verified |
| 9. Performance | Is the slowdown in SQL, connections, or contention? | Measure latency, query plans, and concurrent load | Before-and-after metrics validate each change |

## 3. Stage 1 — Start with a Complete Write–Read Cycle

Before adopting frameworks, walk through a simple cycle: open a connection, insert an event, read it back by identifier, update its title, and delete a test record. Re-run the read after shutting down and restarting the application.

Distinguish these concepts from day one:

- **Java memory:** heap objects vanish when the process exits.
- **Cache:** speeds up reads but does not inherently guarantee durable persistence.
- **Durable data store:** for example, a relational database; post-`commit` guarantees still depend on durability settings and storage mechanics.
- **Backups:** copies used to restore when primary data is lost or corrupted; writing successfully to a database does not replace backups.

A minimal check: insert a record, close the connection, restart the application, and read the exact record back. Then intentionally try saving an invalid record to observe where errors surface.

**Exercise:** create an event with `id = 42`, title “Java Workshop”, and capacity two. Implement create and lookup-by-`id` methods; observe what happens when `id` already exists.

## 4. Stage 2 — Turning Business Rules into a Data Model

Each table should represent a meaningful entity or relationship. Every record needs a stable identifier. Use foreign keys, unique constraints, `NOT NULL`, and `CHECK` for rules expressible directly at the data layer; UI or Java checks remain helpful yet cannot protect integrity alone across multiple writers.

The example below uses PostgreSQL-like syntax; auto-increment columns, timestamp types, and constraint syntax differ across DBMSs.

```sql
CREATE TABLE events (
    id              BIGINT PRIMARY KEY,
    title           VARCHAR(200) NOT NULL,
    capacity        INTEGER NOT NULL CHECK (capacity >= 0),
    seats_remaining INTEGER NOT NULL
        CHECK (seats_remaining >= 0 AND seats_remaining <= capacity)
);

CREATE TABLE reservations (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id   BIGINT NOT NULL REFERENCES events(id),
    user_id    BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_reservation_event_user UNIQUE (event_id, user_id)
);

INSERT INTO events (id, title, capacity, seats_remaining)
VALUES (42, 'Java Workshop', 2, 2);
```

Here:

- `events.id` is the primary key. Production apps can choose an appropriate ID generation strategy; a fixed ID keeps practice simple.
- `reservations.event_id` is a foreign key; you cannot register for a non-existent event.
- `UNIQUE (event_id, user_id)` prevents one user from holding two registrations for the same event.
- `CHECK` rejects negative `seats_remaining` or values exceeding `capacity`, yet **does not by itself guarantee** `seats_remaining` matches the count of reservations. Cross-table consistency requires transactions and proper update logic.

Distinguish **single-row rules** from **multi-row/multi-table invariants**. “Seats are non-negative” fits a `CHECK` constraint; “decrementing seats and adding a reservation happen together” requires a transaction.

**Exercise:** try inserting two reservations with the same `(event_id, user_id)`, try a non-existent `event_id`, and try setting `seats_remaining = -1`. Explain why each fails.

## 5. Stage 3 — Read Correctly Before Optimizing Queries

A query can return right results yet crawl as data grows. Start with concrete read requirements:

```sql
-- Fetch an event by primary key
SELECT id, title, seats_remaining
FROM events
WHERE id = 42;

-- List a user's registrations
SELECT id, event_id, created_at
FROM reservations
WHERE user_id = ?;
```

The primary key on `events.id` already has a supporting index in most relational DBMSs. The unique constraint on `(event_id, user_id)` generally creates an index accelerating lookups by `event_id` or the pair; never assume it equally optimizes queries filtering solely on `user_id`. To list registrations by user, consider:

```sql
CREATE INDEX idx_reservations_user_id ON reservations(user_id);
```

Indexing workflow: identify actual queries → measure runtime and inspect execution plans via `EXPLAIN` → add an index if beneficial → re-measure. Indexes consume space and slow down writes and maintenance; indexing every column usually backfires.

Also practice pagination and result limits. An API returning millions of rows unbounded exhausts Java heap and holds DB connections open needlessly.

**Exercise:** generate enough test rows to compare the query plan for listing registrations by `user_id` before and after adding the index. Document measurement conditions rather than drawing conclusions from a single run.

## 6. Stage 4 — Designing Persistence Boundaries in Java

Business code should express intent—such as “reserve a seat”—rather than scattering `UPDATE` and `INSERT` statements across controllers. A minimal structure:

```text
HTTP/API
   |
Application service: reserve(eventId, userId)
   |
Persistence boundary: repository / gateway
   |
JDBC + DataSource + SQL
   |
Database
```

`DataSource` provides connections; `PreparedStatement` binds parameters; repositories own data mapping and DB access details. The application layer governs business rules and transaction scopes. Operations spanning multiple repositories need one coordinator sharing **the same transaction**, rather than opening separate connections and committing each step independently.

Start with plain JDBC to see connection and transaction lifecycles clearly. Once you grasp those mechanics, move to JPA/Hibernate or framework transaction managers—knowing precisely what they manage for you.

The JDBC example below illustrates one transaction for learning purposes; production apps using Spring or similar frameworks should let the framework's transaction manager coordinate transactions.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ReservationService {
    private final DataSource dataSource;

    public ReservationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void reserve(long eventId, long userId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                int updated;
                try (PreparedStatement statement = connection.prepareStatement(
                        "UPDATE events "
                      + "SET seats_remaining = seats_remaining - 1 "
                      + "WHERE id = ? AND seats_remaining > 0")) {
                    statement.setLong(1, eventId);
                    updated = statement.executeUpdate();
                }

                if (updated != 1) {
                    throw new IllegalStateException(
                        "Event not found or sold out");
                }

                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO reservations (event_id, user_id) "
                      + "VALUES (?, ?)")) {
                    statement.setLong(1, eventId);
                    statement.setLong(2, userId);
                    statement.executeUpdate();
                }

                connection.commit();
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
```

Things to observe:

1. `PreparedStatement` separates bound parameters from SQL syntax, avoiding raw input string concatenation.
2. Conditional update `seats_remaining > 0` runs inside the DB rather than reading seats in Java and subtracting from a potentially stale copy.
3. Both statements execute on **the same connection and same transaction**. If inserting the reservation violates `UNIQUE`, rollback undoes the seat decrement as well.
4. `try-with-resources` closes statements and connections. Production apps need properly configured connection pools and health monitoring.
5. An error during `commit` can happen after the DB already confirmed the transaction server-side yet dropped the response; calling `rollback` then does not undo a committed transaction. The error-handling stage addresses this.

**Exercise:** intentionally submit a duplicate registration. After the app throws an error, verify that the event's `seats_remaining` did not decrease.

## 7. Stage 5 — Understanding Transactions Through Invariants

A transaction is a unit of work combining multiple changes that are either accepted together or canceled together. In workshop registration, the transaction wraps two statements: decrementing seats and inserting the registration.

Core properties are commonly summarized by ACID:

| Property | Practical meaning |
| --- | --- |
| Atomicity | Never end up with only seats decremented or only a registration inserted after rollback |
| Consistency | Transactions and constraints jointly transition data from one valid state to another |
| Isolation | Defines to what extent concurrent transactions can observe each other's effects |
| Durability | Once `commit` is acknowledged, the DB provides durability per its guarantees and configuration |

Do not equate a **DB transaction** with a business flow involving external side effects. For example, a DB cannot roll back an already sent email or a completed HTTP request to another system. When you must publish events alongside saving data, study **transactional outbox**: persist outbound event records in the same DB transaction, then have a separate relay process them with idempotent consumers.

**Exercise:** inject a deliberate exception right after decrementing seats and before inserting the reservation. After rollback, inspect both `events` and `reservations`.

## 8. Stage 6 — Handling Connection Errors, Retries, and Duplicate Requests

Persistence errors go beyond “SQL failed”. Categorize them to pick the right response.

| Scenario | Appropriate response | What to avoid |
| --- | --- | --- |
| Unique or foreign-key violation | Translate to clear business error; keep DB constraints intact | Retrying invalid requests forever |
| Cannot acquire connection or DB temporarily overloaded | Set wait timeouts; retry with bounds, backoff, and overload visibility | Opening unlimited connections to “save” the system |
| Deadlock or serialization failure | Roll back and safely retry the **entire transaction** | Re-running only half the sequence |
| Network drops before sending request | Safe to resend once confirmed no effect occurred, per idempotency policy | Treating every timeout identically |
| Connection drops right at `commit` | Outcome may be **unknown**; verify via request ID or business record | Assuming failure and deducting seats a second time |

A registration request may be sent twice due to double-clicks, client retries, or proxy retries. Under a one-seat-per-user policy, `UNIQUE(event_id, user_id)` blocks duplicate rows. Still, error responses to clients must distinguish “already registered” from “sold out” after checking current state.

If a user is allowed to book multiple seats, add a client-supplied **idempotency key** per logical request, such as a unique `request_id`. Save that key in the same transaction as the business outcome; on retries with the same key, return the stored result instead of executing twice. That gives business-level idempotency rather than relying on an impossible “exactly-once” network guarantee.

Logs should include correlation IDs, error categories, query durations, and diagnostic context—never passwords, tokens, or unneeded personal data. Broken connections should be closed/evicted per driver and pool mechanics; never reuse a connection whose transaction state is uncertain.

**Exercise:** simulate a client resending the same request. Verify only one registration exists and seats decrement once; then simulate dropping the connection around `commit` and explain why the client alone cannot determine the outcome.

## 9. Stage 7 — Transaction Isolation and Concurrency Control

Suppose only **one** seat remains and two users register simultaneously. This pattern risks a race condition:

```text
Request A reads seats_remaining = 1
Request B reads seats_remaining = 1
A decides booking is allowed
B decides booking is allowed
A writes 0 and inserts registration
B writes 0 and inserts registration
=> Potentially two registrations for one seat
```

The flaw is deciding “seat available” from an earlier read left unprotected during the write. The JDBC example above uses `UPDATE ... WHERE seats_remaining > 0` and checks the affected row count. On relational DBs supporting atomic conditional updates and row write locks, competing updates to that row serialize so both cannot decrement from 1 to 0 successfully.

Common isolation levels are `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`; identical names do not guarantee identical implementations across DBMSs. Study anomalies such as dirty reads, non-repeatable reads, phantom reads, lost updates, and write skew against your target database's documentation.

| Strategy | When to consider | Tradeoffs |
| --- | --- | --- |
| Atomic conditional update | Rule lives on a single row, like remaining seats | Simple, yet insufficient for multi-row invariants |
| Pessimistic locking (`SELECT ... FOR UPDATE`) | Need a stable set of rows while deciding | Increases lock waits and deadlock risk |
| Optimistic locking (`version`, versioned updates) | Conflicts are relatively rare | Must detect conflicts and handle retries |
| `SERIALIZABLE` | Complex invariants needing equivalence to serial execution | Higher abort/retry rate or execution cost |

High isolation does not replace constraints, consistent lock ordering, or checking update counts. For rules spanning **multiple rows**—like capping registrations across an event series—explicitly evaluate write skew risks and how to guard the invariant.

Verify concurrency by final state, not “the test passed once”. With a 2-seat event, fire many parallel requests from distinct users. Once all finish, verify:

- `seats_remaining = 0` assuming at least two valid requests and normal DB operation.
- Exactly two successful registrations; remaining requests rejected or queued per policy.
- Zero duplicate registrations and total seats never exceed capacity.
- Injecting a failure on insert rolls back every part of the transaction.

Concurrency tests matter most when run against the **real DB engine matching production**, because locking and isolation differ from in-memory test databases.

## 10. Stage 8 — Schema Evolution, Security, and Recoverability

Live applications eventually need schema updates—adding registration status, cancellation timestamps, or idempotency keys. Learn versioned migrations; when multiple application versions coexist during rollout, use **expand → migrate → contract**:

1. Add columns, tables, or indexes in ways older running app versions still tolerate.
2. Deploy app code reading/writing compatibly and backfill legacy rows in batches if needed.
3. Verify data, finish switching traffic/versions, and only then drop legacy structures.

Inspect migration plans for table locks, runtime duration, and rollback feasibility before running them. Never assume large schema changes are instantaneous or non-blocking to writes.

Foundational operational requirements alongside migrations:

- **Security:** parameterize queries; grant least privilege to app accounts; keep secrets out of source code; encrypt connections and sensitive stored data as required; enforce per-user data authorization.
- **Backups and recovery:** set RPO (tolerable data loss) and RTO (target recovery time); test actual backup restores rather than just checking backup file existence. Consider point-in-time recovery where supported.
- **Connection management:** tune pools, timeouts, max connections, and error/wait monitoring; never hold transactions open across external API calls or slow tasks.
- **Observability:** track committed/failed transactions, slow queries, connection wait times, lock waits, and deadlocks. Alert on user-impacting symptoms.

**Exercise:** add a `status` column to `reservations` via a versioned migration. Describe how to deploy while the older Java version is still serving traffic. Then practice restoring a test DB from a backup.

## 11. Stage 9 — Evidence-Based Optimization

Before optimizing, identify where time is actually going:

- **Queries:** examine execution plans, indexes, filters, sorting, scanned rows, and returned payload size.
- **Connections:** acquisition wait times, pool sizing, DB connection caps, and pool-exhaustion behavior.
- **Transactions:** lock hold durations, retry counts, deadlocks, and external work lengthening transactions.
- **Access patterns:** avoid N+1 queries, over-fetching columns, or unbounded pages; consider batch/bulk ops when semantically valid.
- **Environment:** test with realistic data volumes, write rates, and concurrency; watch tail latency percentiles, not averages alone.

For instance, adding an index accelerates `user_id` registration lookups yet adds overhead to inserting registrations. Measure both read and write paths. An optimization succeeds only when it improves measurable targets while preserving all invariants from stage one.

## 12. Capstone Practice and Completion Criteria

Build a workshop registration API using Java and a relational database. Keep features small to focus on persistence:

1. Create events with fixed capacity; read details and registration lists.
2. Include migrations creating tables, keys, constraints, and justified indexes.
3. Registration decrements seats and creates a record in one transaction; mid-flight errors revert all state cleanly.
4. Handle already-registered, sold-out, dropped-connection, and duplicate-request cases with explainable outcomes.
5. Run concurrent requests competing for the last seat; inspect final state and rollback counts.
6. Monitor slow queries, configure timeouts/pool bounds, restore a test backup, and describe a compatible migration.

**Self-assessment questions:**

- Does data survive application restarts? When could data still be lost despite a prior success response?
- Which rules belong as DB constraints, which in business logic, and why?
- If `INSERT reservations` fails after `UPDATE events`, what protects `seats_remaining`?
- Why can `SELECT`ing seats then `UPDATE`ing in two steps fail under concurrent requests?
- When the client misses a `commit` response, how do we know whether retrying is safe?
- As isolation increases, which anomalies diminish and what costs may rise?
- Has the latest backup been **restore-tested**, and did restore time meet targets?
- Which metrics prove an index or pool tweak genuinely improved the system?

Completing this roadmap means you can connect **data design → Java access → transactions → error handling → concurrency control → operations** into reliable system behavior. What counts is not how much SQL you wrote, but your ability to **name the invariant, explain the mechanism protecting it, and demonstrate the test proving it works**.
