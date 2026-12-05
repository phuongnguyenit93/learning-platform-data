# Testing LWT Conflicts, `@Version`, and `applied` Outcomes

## 1. Purpose and Context

In **Spring Data Cassandra**, entity mapping, repositories, and `CassandraTemplate` interact with Cassandra tables around query models. However, read-then-write operations can be executed concurrently by two clients. Cassandra does not provide general-purpose relational transactions across arbitrary tables and partitions; to perform **conditional writes**, Cassandra uses *lightweight transactions* (**LWT**) powered by Paxos consensus.

The **Testing** chapter needs to answer three distinct questions:

1. When two requests expect the same data version, **does at most one request succeed**?
2. When using Spring Data Cassandra's `@Version`, **is a stale entity copy rejected** and is the earlier writer's data preserved?
3. When CQL returns `[applied] = false` or a connection times out, **does the application properly distinguish a conflict from an unknown outcome**?

After this lesson, you will be able to design integration tests for LWTs, test optimistic locking through repositories, verify post-conflict state, build controlled contention scenarios with `CountDownLatch`, and understand the limits of single-node tests compared to real distributed clusters.

> **Key principle:** `applied = false` is a valid outcome of an unsatisfied conditional statement; a timeout is a situation where the client **does not know for sure** whether the command was applied. These two states cannot be handled the same way.

## 2. Three Layers to Understand Before Writing Tests

| Concept | Mechanism | Observable in Tests |
|---|---|---|
| LWT in CQL | `INSERT ... IF NOT EXISTS`, `UPDATE ... IF ...`, `DELETE ... IF ...` | Returns a result containing column `[applied]` indicating whether the condition was applied in the responded execution. |
| Spring Data Cassandra `@Version` | Entity-level optimistic locking; Spring Data uses conditional writes when saving a versioned entity | Saving a valid version succeeds; saving from a stale copy is rejected, usually via `OptimisticLockingFailureException`. |
| `applied` in Java Driver | Result field of conditional CQL | `ResultSet.wasApplied()` or reading `Row.getBoolean("[applied]")` from an LWT result. |

`@Version` is how **Spring Data** enforces conflict control at the entity level. `[applied]` is the signal **Cassandra/the driver** returns for a conditional CQL statement. They are related but operate at different layers: when Spring Data performs LWTs automatically for optimistic locking, a failed condition is typically translated into a Spring exception rather than returning a `ResultSet` to application code.

### 2.1. Contended Record Example

Suppose a table is designed to look up bookings by `booking_id`:

```sql
CREATE KEYSPACE IF NOT EXISTS lwt_test
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS lwt_test.booking_by_id (
    booking_id uuid PRIMARY KEY,
    status text,
    version bigint
);
```

Keyspace `lwt_test` with one replica is suitable only for **functional tests in local environments**. Fault-tolerance testing and multi-replica consistency evaluation require replication settings matching the target cluster and node count.

In direct CQL test examples, we explicitly initialize `version = 1`. When testing `@Version`, **do not assume the initial version is always 1**: let Spring Data manage the initial value, read back the actual version, and compare across subsequent saves.

## 3. How Does LWT Behave Under Conflict?

### 3.1. Inserting a Row If Absent

```sql
INSERT INTO lwt_test.booking_by_id (booking_id, status, version)
VALUES (?, 'PENDING', 1)
IF NOT EXISTS;
```

For the same `booking_id`, when no row exists, the first command receives:

```text
[applied]
---------
true
```

A duplicate creation command receiving a normal response sees `[applied] = false`. This confirms **the condition of the responded call was not applied**; to determine who created the row or whether a prior request succeeded, cross-check the request ID and persisted state.

### 3.2. Updating Against an Expected Version

```sql
UPDATE lwt_test.booking_by_id
SET status = 'CONFIRMED', version = 2
WHERE booking_id = ?
IF version = 1;
```

Suppose two workers both read `version = 1`; one worker tries to set `CONFIRMED` and the other tries to set `CANCELLED`. If both issue conditional commands with `IF version = 1`, only one command is allowed to transition the row from version 1 to 2 when both requests complete normally. The other fails the condition and receives `applied = false`.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant C as Cassandra
    participant B as Worker B
    A->>C: UPDATE status=CONFIRMED, version=2 IF version=1
    B->>C: UPDATE status=CANCELLED, version=2 IF version=1
    Note over C: LWT arbitrates on the same partition
    C-->>A: [applied]=true (e.g., A wins)
    C-->>B: [applied]=false
    Note over C: Final row: version=2, status=CONFIRMED
```

The diagram depicts **one possible outcome**. Worker B could just as easily win; tests must assert the property "exactly one wins," without hardcoding the winner based on thread creation order.

### 3.3. `SERIAL` and `LOCAL_SERIAL` Do Not Replace `@Version`

LWT uses *serial consistency* (`SERIAL` or `LOCAL_SERIAL`, depending on configuration) for the consensus phase, alongside regular read/write consistency. This setting governs replica coordination scope and availability; it **does not replace the `IF` condition**, does not auto-increment `version`, and does not turn normal writes into conditional writes.

If an application mixes unconditional `UPDATE` statements with LWTs on the same row, optimistic locking invariants can be broken. When testing, control which write paths participate in versioning and which paths could overwrite directly.

## 4. What Must Be Checked from `applied`?

In Java Driver 4.x, execute a conditional statement as follows:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public boolean createIfAbsent(CqlSession session, UUID bookingId) {
    PreparedStatement insert = session.prepare("""
        INSERT INTO lwt_test.booking_by_id
            (booking_id, status, version)
        VALUES (?, ?, ?)
        IF NOT EXISTS
        """);

    ResultSet result = session.execute(insert.bind(bookingId, "PENDING", 1L));
    return result.wasApplied();
}
```

`result.wasApplied()` is a convenient way to read a conditional statement's flag; you can also read the column directly via `result.one().getBoolean("[applied]")` when inspecting a `Row`. Do not call this method to interpret the result of a normal `UPDATE` without an `IF` clause.

When `applied = false`:

- This is **not a timeout exception**; the statement received a response and did not satisfy the condition on that attempt.
- The LWT result may include current column/condition values, yet **do not rely on it as a complete snapshot** unless your query, server version, and mapping guarantee it. Read the row back by key when current state is needed.
- Make an explicit business decision: return `409 Conflict`, refresh the entity and prompt the user, or recompute the command on the new version if valid. Never blindly overwrite state without evaluating conflict policy.

When the driver throws an exception due to a timeout, network error, or lost response, **there is no trustworthy `applied` value to interpret**. Cassandra may already have applied the operation before the client lost connectivity. Retrying the LWT can return `false` simply because the condition was already satisfied by the first call.

## 5. Setting Up the Integration Test Environment

Unit tests mocking `CqlSession` can verify branching on `applied`, but cannot test consensus, real contention, or Cassandra behavior. For this topic, prefer **JUnit 5 + Testcontainers + a real Cassandra instance** for LWT functional tests.

Depending on the Testcontainers version, the `CassandraContainer` package may vary; the following example illustrates the common API in Testcontainers 1.x. Use Docker to run the container and add dependencies matching your project's versions.

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class LwtCqlIntegrationTest {

    @Container
    static final CassandraContainer<?> cassandra =
        new CassandraContainer<>("cassandra:4.1");

    static CqlSession session;

    @BeforeAll
    static void connectAndCreateSchema() {
        session = CqlSession.builder()
            .addContactPoint(cassandra.getContactPoint())
            .withLocalDatacenter(cassandra.getLocalDatacenter())
            .build();

        session.execute("""
            CREATE KEYSPACE IF NOT EXISTS lwt_test
            WITH replication = {
                'class': 'SimpleStrategy', 'replication_factor': 1
            }
            """);

        session.execute("""
            CREATE TABLE IF NOT EXISTS lwt_test.booking_by_id (
                booking_id uuid PRIMARY KEY,
                status text,
                version bigint
            )
            """);
    }

    @BeforeEach
    void resetData() {
        session.execute("TRUNCATE lwt_test.booking_by_id");
    }

    @AfterAll
    static void close() {
        if (session != null) session.close();
    }

    @Test
    void insertIfNotExistsAppliesOnce() {
        UUID id = UUID.randomUUID();
        var insert = session.prepare("""
            INSERT INTO lwt_test.booking_by_id
                (booking_id, status, version)
            VALUES (?, ?, ?) IF NOT EXISTS
            """);

        assertTrue(session.execute(insert.bind(id, "PENDING", 1L)).wasApplied());
        assertFalse(session.execute(insert.bind(id, "PENDING", 1L)).wasApplied());

        var row = session.execute(SimpleStatement.newInstance(
            "SELECT status, version FROM lwt_test.booking_by_id WHERE booking_id = ?",
            id)).one();

        assertNotNull(row);
        assertEquals("PENDING", row.getString("status"));
        assertEquals(1L, row.getLong("version"));
    }
}
```

The example uses **Java 17 or newer** (text blocks). The CI environment needs Docker ready and must point to the right host/port, local datacenter, and keyspace; when using Spring Boot, Spring Data Cassandra connection properties must target **the same container and keyspace** in repository tests.

`TRUNCATE` isolates sequential tests inside a single class. Never run multiple parallel tests that `TRUNCATE` the same table; for parallel tests, use separate keyspaces/tables or distinct keys with appropriate cleanup.

## 6. Testing Two Writers Contending for One Version

A common mistake is executing two sequential commands and calling it a "concurrency test." Sequential commands still check failure conditions, but **do not simulate** overlapping calls. Use `CountDownLatch` so both tasks start nearly simultaneously using the **same expected version**.

Example: add the imports at the top of the file and place the test method inside `LwtCqlIntegrationTest` from the previous section:

```java
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void onlyOneConcurrentUpdateCanWin() throws Exception {
    UUID id = UUID.randomUUID();
    session.execute(SimpleStatement.newInstance("""
        INSERT INTO lwt_test.booking_by_id (booking_id, status, version)
        VALUES (?, ?, ?)
        """, id, "PENDING", 1L));

    var update = session.prepare("""
        UPDATE lwt_test.booking_by_id
        SET status = ?, version = ?
        WHERE booking_id = ?
        IF version = ?
        """);

    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch go = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    try {
        Callable<Boolean> confirm = () -> {
            ready.countDown();
            if (!go.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start gate timed out");
            }
            return session.execute(update.bind("CONFIRMED", 2L, id, 1L))
                .wasApplied();
        };

        Callable<Boolean> cancel = () -> {
            ready.countDown();
            if (!go.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start gate timed out");
            }
            return session.execute(update.bind("CANCELLED", 2L, id, 1L))
                .wasApplied();
        };

        Future<Boolean> first = pool.submit(confirm);
        Future<Boolean> second = pool.submit(cancel);
        assertTrue(ready.await(10, TimeUnit.SECONDS));
        go.countDown();

        boolean a = first.get(20, TimeUnit.SECONDS);
        boolean b = second.get(20, TimeUnit.SECONDS);
        assertEquals(1, (a ? 1 : 0) + (b ? 1 : 0));

        var row = session.execute(SimpleStatement.newInstance(
            "SELECT status, version FROM lwt_test.booking_by_id WHERE booking_id = ?",
            id)).one();

        assertNotNull(row);
        assertEquals(2L, row.getLong("version"));
        assertTrue(Set.of("CONFIRMED", "CANCELLED")
            .contains(row.getString("status")));
        assertEquals(a ? "CONFIRMED" : "CANCELLED", row.getString("status"));
    } finally {
        go.countDown(); // Release tasks if an assertion fails.
        pool.shutdownNow();
    }
}
```

**Why is this test valuable?** Both tasks specify `IF version = 1`; if both can return `true`, the application fails optimistic concurrency invariants. If both return `false` while the row stays at version 1, inspect setup/condition bugs. When exactly one succeeds, the row must hold `version = 2` and the `status` of the winning task.

`CountDownLatch` creates **controlled** contention, though it does not guarantee both requests hit every replica at the exact same instant. The invariant "at most one succeeds for the same condition" is what you should assert; never rely on thread scheduling order.

## 7. Testing `@Version` via Spring Data Cassandra Repository

In Spring Data Cassandra, `@Version` marks a property used for optimistic locking. Spring Data manages the version value when saving entities through supported mapping/repository paths. When two instances read the same version, a later save using the stale version must trigger conflict detection.

### 7.1. Entity and Repository

```java
import java.util.UUID;

import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.repository.CassandraRepository;

@Table("booking_by_id")
public class Booking {
    @PrimaryKey("booking_id")
    private UUID bookingId;
    private String status;

    @Version
    private Long version;

    public Booking() {}

    public Booking(UUID bookingId, String status) {
        this.bookingId = bookingId;
        this.status = status;
    }

    public UUID getBookingId() { return bookingId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Long getVersion() { return version; }
}

public interface BookingRepository extends CassandraRepository<Booking, UUID> {}
```

These are two Java declarations for illustration; in a real project, place `Booking` and `BookingRepository` in **two separate Java files** in the proper package. Spring Data Cassandra must be configured to point to the keyspace containing `booking_by_id`. Manual CQL write paths do not automatically apply repository `@Version` increment/check rules.

### 7.2. Testing an Update from a Stale Copy

The next example sits in a `@SpringBootTest` (or corresponding test slice) where `BookingRepository` connects to the test Cassandra instance:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.OptimisticLockingFailureException;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class BookingVersionIntegrationTest {

    @Autowired
    BookingRepository repository;

    @Test
    void staleEntityMustNotOverwriteNewerVersion() {
        UUID id = UUID.randomUUID();
        Booking created = repository.save(new Booking(id, "PENDING"));
        assertNotNull(created.getVersion());

        Booking firstReader = repository.findById(id).orElseThrow();
        Booking secondReader = repository.findById(id).orElseThrow();

        Long original = firstReader.getVersion();
        assertEquals(original, secondReader.getVersion());

        firstReader.setStatus("CONFIRMED");
        Booking updated = repository.save(firstReader);
        assertNotEquals(original, updated.getVersion());

        secondReader.setStatus("CANCELLED");
        assertThrows(OptimisticLockingFailureException.class,
            () -> repository.save(secondReader));

        Booking persisted = repository.findById(id).orElseThrow();
        assertEquals("CONFIRMED", persisted.getStatus());
        assertEquals(updated.getVersion(), persisted.getVersion());
    }
}
```

The example uses `@SpringBootTest` to initialize the context and requires appropriate Testcontainers configuration for the application's Cassandra datasource. Having `@Autowired` alone in a plain JUnit class is **not enough** for Spring to inject dependencies; use the Spring Test extension provided by the Spring Boot test starter.

**Do not reuse the same Java object as both copies.** Call `findById` twice (or construct two detached instances with the same version) to retain two independent stale snapshots. If you mutate the same object whose version was just refreshed by `save`, the test no longer represents a conflict.

Spring Data may assign different initial version values depending on the integer type and framework version; the test only asserts that the initial `version` is **non-null**, changes upon a successful save, and prevents a stale copy from overwriting it. Another layer in the application may translate the exception into an HTTP status; direct repository tests should check `OptimisticLockingFailureException`.

## 8. Testing That `applied = false` Does Not Modify Data

Beyond concurrent contention, a simple test case should prove that an unmet condition leaves data intact:

```sql
-- Seed row with version = 3.
INSERT INTO lwt_test.booking_by_id (booking_id, status, version)
VALUES (?, 'CONFIRMED', 3);

-- Client still thinks version = 2.
UPDATE lwt_test.booking_by_id
SET status = 'CANCELLED', version = 3
WHERE booking_id = ?
IF version = 2;
```

Expected outcome: `[applied] = false`, `status` stays `CONFIRMED`, and `version` stays `3`. In tests, assert **both the applied flag and final state**, because asserting only the exception or `false` fails to catch code that accidentally issues an unconditional `UPDATE` afterward.

Another scenario is `IF status = 'PENDING'`. Once a row transitions to `CONFIRMED`, another transition request with the old condition must return `false`. Status-based conditions work well for simple workflows, yet if a status can transition away and return to `PENDING`, it is vulnerable to the **ABA** problem: the condition matches again despite intermediate changes. `@Version`/monotonic versions catch such cycles better provided **every write path maintains versions properly**.

## 9. Testing Timeouts After a Write Has Already Applied

This is the hardest case and is often skipped. In distributed systems, a timeout can occur **after Cassandra has committed the LWT but before the client receives the response**. You cannot conclude `applied = false` or `true` for the lost-response call.

Example of a booking creation request using `IF NOT EXISTS`:

```mermaid
sequenceDiagram
    participant Client
    participant Cassandra
    Client->>Cassandra: INSERT booking(id, PENDING) IF NOT EXISTS
    Note over Cassandra: Applied successfully
    Cassandra--xClient: True response lost
    Client->>Cassandra: Retry same INSERT IF NOT EXISTS
    Cassandra-->>Client: [applied]=false
    Client->>Cassandra: SELECT by booking_id
    Cassandra-->>Client: Row already exists
```

If the application treats `false` on the retry as proof the first creation failed, it returns the wrong result. If another booking with the same key already existed beforehand, reading back the row **still does not prove** this specific client's request created it.

To test the reconciliation workflow, store an additional stable `operation_id`/`request_id` alongside business data:

```sql
-- Illustrative extra column to identify the creation request.
ALTER TABLE lwt_test.booking_by_id ADD operation_id uuid;

INSERT INTO lwt_test.booking_by_id
    (booking_id, status, version, operation_id)
VALUES (?, 'PENDING', 1, ?)
IF NOT EXISTS;
```

Design a two-phase test: (1) actually send the first command and confirm it applied; (2) **simulate a lost response on the application side** and replay the same key, payload, and `operation_id`. Then assert that the second command may return `false`, yet the stored row holds the `operation_id` matching the original request. In another test, pre-seed a row with a different `operation_id` before sending; the system must detect a genuine conflict.

A unit test can simulate the transport layer throwing an exception **after sending succeeded** to verify the reconciliation algorithm, while testing real dropped connections requires a fault-injection proxy able to cut the response stream at the right moment. Avoid `Thread.sleep()` hoping to reproduce timeouts deterministically.

**Limitation:** reading `operation_id` from the current row proves origin for that write only if no other writer overwrote that information. For multiple concurrent update rounds or external side effects outside Cassandra, design an immutable receipt/event log and business reconciliation mechanism; a marker table in another partition does not automatically form an atomic transaction with the main data.

## 10. Required Test Scenario Matrix

| Code | Scenario | Assertions Required |
|---|---|---|
| T01 | `INSERT ... IF NOT EXISTS` with a new key | `applied = true`; reading back shows one row with initial values. |
| T02 | Resending `INSERT ... IF NOT EXISTS` with the same key | `applied = false`; existing row is unchanged. |
| T03 | `UPDATE ... IF version = v` when version matches | `applied = true`; new `status` and new version are persisted. |
| T04 | `UPDATE ... IF version = v` when version has changed | `applied = false`; status and version remain untouched. |
| T05 | Two writers updating against the same old version | Exactly **one** call returns `true`; stored state matches the winner. |
| T06 | Two repository entities read the same version; sequential saves | First save succeeds and increments version; stale save throws `OptimisticLockingFailureException`. |
| T07 | First LWT wrote but response lost; client retries | Retry may return `false`; reconciliation identifies the request via operation ID. |
| T08 | Row exists with a different operation ID | Does not interpret existing row as success for the current request. |
| T09 | Writer issues unconditional `UPDATE` outside repository | Exposes risk of breaking version invariants; enforce policy blocking or controlling that write path. |
| T10 | Two concurrent test runs or repeated CI runs | Independent of winner order; data-isolated and finishes within configured timeout. |

Cases T01–T06 verify concurrency/locking functionality. T07–T09 check how the system **interprets outcomes** and upholds business invariants. T10 verifies suite reliability.

## 11. Pitfalls That Produce Misleading Test Results

### 11.1. Mocking the Repository and Concluding LWT Works

```java
when(repository.save(any(Booking.class)))
    .thenReturn(new Booking(id, "CONFIRMED"));
```

Mocks only confirm the stubbed test logic. They do not verify driver execution of `IF`, version increments, or consensus across concurrent requests. Use mocks for code translating exceptions into API responses; use real Cassandra for LWT behavior.

### 11.2. Asserting a Fixed Winner

When two tasks run `CONFIRMED` and `CANCELLED`, never assert that `CONFIRMED` always wins. Thread scheduling varies across CPUs and CI runners. Assert that the count of successful operations equals one and that final state **matches whichever task won**.

### 11.3. Reusing the Same Entity Whose Version Was Updated

If two variables reference the same object, the first save updates the version visible to the second variable. Then the second save is no longer using a stale snapshot. In tests, load two independent objects and capture the initial version before the first save.

### 11.4. Checking Only Exceptions Without Reading Data After Errors

An API returning a conflict error might still accidentally issue an unconditional write in its error handler. After `applied = false` or `OptimisticLockingFailureException`, read the row back to guarantee the winning writer's state is intact.

### 11.5. Treating `applied = false` as a Timeout

`false` is a valid response for an unsatisfied condition. A timeout is an exception / missing response where the operation may have succeeded. Tests need **two separate branches** for these two cases.

### 11.6. Treating Single-Node Tests as Distributed Fault-Tolerance Tests

Single-node Testcontainers verifies syntax, `IF`, optimistic locking, and mapping. It is **insufficient** to test quorum loss, split brain, multi-replica consistency, or Paxos latency under network faults. Fault-tolerance requirements need multi-node test clusters and fault injection; never extrapolate single-node results to the entire distributed system.

### 11.7. Replaying LWT with the New Version After a Conflict

An application may re-read the version and submit a new command to fulfill a business goal. That is a **new business decision**, not a safe idempotent retry. If another user already changed the state, automatically overwriting it can cause lost updates. Cap retries, validate allowed state transitions, and return a conflict when user intervention is needed.

## 12. When to Use LWT and How to Control Performance

LWTs require coordination/consensus rounds and cost significantly more than normal mutations. Cassandra tables must still be designed around **queries to serve** and appropriate partition keys; LWTs do not substitute for sound distributed data modeling.

- Use LWT where explicit contention guards are needed: unique key creation, versioned state transitions, or enforcing per-partition invariants.
- Use `@Version` when entity/repository paths need consistent optimistic locking, and ensure no other write path bypasses it.
- Do not overuse LWTs for every write or treat them as multi-table/multi-system transactions.
- Monitor P95/P99 latency, timeouts, `applied = false` rates, version conflicts, retry counts, and coordinator/replica load in production-like environments.
- When retrying transient failures, enforce appropriate deadlines and attempt budgets. Condition conflicts typically require **conflict resolution**, not infinite retries of the same request.
- Across paginated queries, batch jobs, or event streams, preserve business identifiers and never duplicate side effects when applications retry requests.

Specifically, an LWT on one partition does not provide atomic transactions across operations in other partitions or across HTTP, message brokers, payments, or email.

## 13. Practice Exercises

### Exercise A — State-Based Condition

Design a test for `UPDATE ... SET status = 'SHIPPED' WHERE booking_id = ? IF status = 'CONFIRMED'` with two cases: row is `CONFIRMED` and row is `CANCELLED`. Assert `applied` and final state. Explain why state-based conditions fail to detect ABA if status transitions away and later returns to `CONFIRMED`.

### Exercise B — Three-Client Contention

Extend the `CountDownLatch` test to three writers all expecting `version = 4` and attempting to set `version = 5`. Assert that exactly one writer wins, final state matches the winner, and the test does not depend on thread order.

### Exercise C — Failure After Commit

The initial booking creation with `operation_id = X` succeeded, yet response loss is simulated. The retry receives `applied = false`. Design a read-back function distinguishing three cases: `operation_id = X`, `operation_id = Y`, and unverifiable due to subsequent modifications. For the last case, specify a safe return state awaiting reconciliation.

### Exercise D — Repository vs. Manual CQL

Provide an example where a repository checks `@Version` while another service uses `CqlSession` to write `status` unconditionally. Write a test proving version invariants can no longer represent the full update history, and propose how to standardize write paths.

## 14. Key Takeaways

1. **LWT** uses `IF` conditions to arbitrate contention; tests must observe both `applied` and post-command data.
2. **`@Version`** helps Spring Data Cassandra catch writes from stale entities; tests need two independently read copies and assert both the exception and final state.
3. **Two writers on the same version** must yield at most one success for the same version-transition condition. Never assert a hardcoded winner.
4. **`applied = false` differs from a timeout.** When a response is lost, the operation may already have applied; LWT retries need reconciliation via stable keys and request IDs.
5. **Integration tests with real Cassandra** verify concurrency/LWT better than mocks. Single-node tests verify basic functionality; distributed fault-tolerance testing requires multiple replicas and fault injection.

A solid test suite for Spring Data Cassandra must prove that **final state is accurate after conflicts**, while ensuring the application neither falsely reports failure nor overwrites data when a conditional operation's outcome is unknown.
