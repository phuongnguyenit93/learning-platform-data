# Testing Lost Updates, Unique Violations, and Version Conflicts

Two Java requests updating the same record concurrently can both receive success responses while one change disappears. Two other requests creating an account with the same email can both pass the “email does not exist” check and race to INSERT. When using JPA, two transactions modifying an entity with **@Version** can cause one transaction to fail at **flush** or **commit**, rather than on the property setter line.

These scenarios cannot be reliably tested simply by calling a repository sequentially or writing a unit test with a mocked DAO. They require **real transactions, independent connections or persistence contexts, a coordinated execution schedule, and invariants verified after all transactions finish**.

This lesson belongs to the **Persistence Testing** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module: understanding Java persistence principles from data modeling, schemas, queries, and indexes to transactions, isolation, concurrency control, connection management, schema evolution, security, backups, and performance. Examples use **PostgreSQL, JDBC, JPA/Hibernate, Spring, and JUnit 5**. Specific findings regarding isolation, SQLSTATEs, or conflict detection timing are stated for PostgreSQL; do not assume all DBMSs behave identically.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish **lost updates**, **unique constraint violations**, and **optimistic version conflicts** by invariant, transaction schedule, and error signal.
- Build tests with **two independent transactions**, coordinate read/write milestones with **CountDownLatch/CyclicBarrier**, and prevent hangs with timeouts.
- Demonstrate the **read–modify–write** bug losing an update under suitable conditions; verify fixes using **atomic UPDATEs**, **locks**, or **version checks**.
- Test **UNIQUE** constraints in the DB when two writers compete; understand SQLSTATE **23505** and **ON CONFLICT** handling.
- Test JDBC **UPDATE ... WHERE version = ?** and JPA **@Version**, including conflicts occurring at flush/commit.
- Understand the effects of **READ COMMITTED, REPEATABLE READ, SERIALIZABLE**, rollbacks, and full-transaction retries.
- Avoid flaky concurrency tests caused by **sleeps, shared connections, hidden framework transactions, undersized pools, or mismatched DB engines**.
- Establish final test criteria: **DB invariants, committed transaction count, error count, idempotency, and post-commit visible state**.

## 2. Three Distinct Failures

| Situation | Characteristics | Cause or Mechanism |
| --- | --- | --- |
| **Lost update** | Two valid changes yet one outcome is overwritten | Read–modify–write based on stale state, lacking synchronization or version checks |
| **Unique violation** | Two operations try to create a value that must be unique | Database rejects one write due to **UNIQUE/PRIMARY KEY**; not a bug if handled properly |
| **Version conflict** | A writer tries to update based on an outdated version | **WHERE version = oldVersion** or **@Version** rejects the write |

Key point: a passing test sometimes must **observe an intentional error**. For instance, only one INSERT succeeds, the other gets a unique violation, and the DB holds exactly one row: that can be **the system's correct behavior**.

Do not use a blanket assertion like “both threads run without errors”. Depending on the use case, expectations may be:

- Two **independent increment** commands are both reflected: final value increases by **2**.
- Two commands **creating the same unique key** produce only **1 row**, with the other receiving a duplicate error or idempotent outcome.
- Two commands **writing from the same version** yield **1 success, 1 conflict**, or one writer retries safely so both intents apply eventually.

## 3. Defining Invariants Before Writing Tests

An **invariant** is what must always hold in the database after permissible schedules. For example:

~~~text
Counter:
  Initially value = 0.
  Two independent requests increment by 1 and both confirm success.
  Invariant: final value = 2.

Uniqueness:
  A tenant can have at most one payment request per request_key.
  Invariant: COUNT(tenant_id, request_key) <= 1.

Optimistic version:
  Two requests both read version = 7.
  Both must not silently overwrite each other based on version = 7.
  Invariant: only one UPDATE with oldVersion = 7 is accepted.
~~~

Good tests verify **final post-commit state**, not only method call counts. Also define **which operations are allowed to fail** and **which responses count as confirmed**, so valid rejections are not accidentally treated as test failures.

## 4. Minimal PostgreSQL Schema for the Lab

Use dedicated tables for testing:

~~~sql
CREATE TABLE test_counters (
    id BIGINT PRIMARY KEY,
    value BIGINT NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT test_counters_value_nonnegative CHECK (value >= 0)
);

CREATE TABLE test_payment_requests (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    request_key TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    state TEXT NOT NULL,
    CONSTRAINT test_payment_requests_uniq
        UNIQUE (tenant_id, request_key)
);
~~~

**test_counters** is used to observe lost updates and version conflicts. **test_payment_requests** tests contention when creating requests by business key.

These tables are fixtures only. Real projects may need foreign keys, constraints, schema migrations, tenant policies, authorization, and state definitions. Never arbitrarily create/drop tables on production to run tests.

For each test, use **distinct IDs or request keys**, or completely isolated databases/schemas, so other tests do not corrupt data. If using **TRUNCATE** to reset, ensure no other test accesses those tables concurrently.

## 5. Lost Updates in Read–Modify–Write Operations

Suppose the table has **value = 0**. Two transactions load the value and each computes the new value in Java:

~~~text
Time           Transaction T1             Transaction T2
------------------------------------------------------------------
t1             SELECT value -> 0
t2                                        SELECT value -> 0
t3             Java: next = 0 + 1
t4                                        Java: next = 0 + 1
t5             UPDATE value = 1
t6             COMMIT
t7                                        UPDATE value = 1
t8                                        COMMIT

Result value = 1, even though two increments committed.
~~~

This is a **lost update**: T2 writes a value calculated from a stale read, so one increment is lost.

Under PostgreSQL **READ COMMITTED**, the pattern of **SELECT then UPDATE with a Java-computed value** produces this outcome. T2 may wait on T1's row lock, yet because it still sends **SET value = 1** precomputed earlier, waiting for the lock does not turn that value into **2**.

Concurrency-buggy example:

~~~java
// Inside one transaction:
long current = selectCurrentValue(connection, counterId);
long next = current + 1;
updateValue(connection, counterId, next);
~~~

You cannot conclude code is correct merely because **SELECT** and **UPDATE** sit inside the same transaction. Isolation level and how the UPDATE is written determine the outcome.

## 6. Why Do Sequential Unit Tests Usually Miss the Bug?

A test like this tests only one execution schedule:

~~~text
T1: SELECT -> UPDATE -> COMMIT
T2: SELECT -> UPDATE -> COMMIT
~~~

Because T2 reads **after** T1 commits, it sees **1** and writes **2**. The test passes yet **never creates** two reads of the same stale value.

If you only mock the repository:

~~~java
when(repository.findValue(id)).thenReturn(0L);
service.increment(id);
service.increment(id);
verify(repository, times(2)).save(any());
~~~

then the test proves only that the mock was called; it checks neither transactions, row locks, isolation, SQL execution, nor lost updates. Mocks remain useful for testing business orchestration, yet **never replace real-DB integration tests** for concurrency anomalies.

To expose lost updates, coordinate **two transactions reading before either writes**.

## 7. Synchronizing Schedules with CountDownLatch

A reliable test schedule:

~~~text
Thread A                         Thread B                    Test coordinator
   |                                |                               |
   +-- BEGIN                         +-- BEGIN                       |
   +-- SELECT value                  +-- SELECT value               |
   +-- ready.countDown()             +-- ready.countDown()          |
   |                                |                               |
   +-- wait(go)                      +-- wait(go)                    |
   |                                |                          await(ready=0)
   |                                |                          go.countDown()
   +-- UPDATE, COMMIT                +-- UPDATE, COMMIT             |
   |                                |                               |
   +------------------ verify result after both --------------------+
~~~

**CountDownLatch** ensures both workers finish reading before allowing writes. Use timeouts on **ready.await**, **go.await**, and **Future.get** so tests fail cleanly if a thread hangs.

Never use **Thread.sleep(100)** as a guarantee for execution order. CPU scheduling, DB/network latency, GC, and CI load can prevent a worker from reaching the target point during sleep, causing tests to pass/fail randomly.

**Do not share one java.sql.Connection across two threads** to simulate two independent transactions. Each worker must acquire its own connection from the DataSource; the pool needs at least two available connections for concurrent tests.

## 8. JUnit 5 Example: Reproducing Lost Update with JDBC

The example below assumes a **DataSource dataSource** pointing to a dedicated test PostgreSQL instance, with a fixture row **id = 9001, value = 0** safely created. In real projects, fixtures must be isolated per test so IDs do not collide.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;

public class LostUpdateJdbcTest {
    private DataSource dataSource; // Fixture: dedicated PostgreSQL test DB.

    @Test
    void demonstratesLostUpdateForReadModifyWrite() throws Exception {
        long id = 9001L;
        resetCounter(id, 0L);

        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch startWrites = new CountDownLatch(1);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        Callable<Long> task = () -> {
            try (Connection connection = dataSource.getConnection()) {
                connection.setTransactionIsolation(
                        Connection.TRANSACTION_READ_COMMITTED);
                connection.setAutoCommit(false);
                try {
                    long value;
                    try (PreparedStatement read = connection.prepareStatement(
                            "SELECT value FROM test_counters WHERE id = ?")) {
                        read.setLong(1, id);
                        try (ResultSet rs = read.executeQuery()) {
                            if (!rs.next()) {
                                throw new IllegalStateException("Missing fixture");
                            }
                            value = rs.getLong(1);
                        }
                    }

                    bothRead.countDown();
                    if (!startWrites.await(15, TimeUnit.SECONDS)) {
                        throw new TimeoutException("Write gate timed out");
                    }

                    try (PreparedStatement update =
                            connection.prepareStatement(
                                "UPDATE test_counters SET value = ? WHERE id = ?")) {
                        update.setLong(1, value + 1);
                        update.setLong(2, id);
                        assertEquals(1, update.executeUpdate());
                    }
                    connection.commit();
                    return value;
                } catch (Exception failure) {
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                    throw failure;
                }
            }
        };

        try {
            Future<Long> first = workers.submit(task);
            Future<Long> second = workers.submit(task);

            assertTrue(bothRead.await(15, TimeUnit.SECONDS));
            startWrites.countDown();

            assertEquals(0L, first.get(20, TimeUnit.SECONDS));
            assertEquals(0L, second.get(20, TimeUnit.SECONDS));
            assertEquals(1L, readCounter(id));
        } finally {
            startWrites.countDown(); // Release gate if assertions above fail.
            workers.shutdownNow();
        }
    }

    // resetCounter/readCounter are fixture helpers using an independent Connection
    // and transaction, defined in the actual test class.
}
~~~

This test intentionally **proves the buggy behavior** of an implementation, so it **asserts final value = 1**. When switching to a fixed solution, update the business assertion to **final value = 2**, rather than “fixing the test” to accept lost values.

In the sample code, **dataSource**, **resetCounter**, and **readCounter** are test infrastructure to supply; this is not a standalone runnable file. On engines other than PostgreSQL or under different isolation levels, one transaction might be rejected with a serialization conflict instead of both UPDATEs committing; state DB assumptions explicitly.

## 9. Fixing Lost Updates: Atomic UPDATE Inside the Database

To increment a counter, there is no need to read the value to Java and write it back. Use:

~~~sql
UPDATE test_counters
SET value = value + 1
WHERE id = ?;
~~~

Under PostgreSQL READ COMMITTED, two UPDATEs on **the same row** are serialized by row locks. The second transaction applies the update expression to the latest committed row version after the first transaction finishes. With two valid increments, the final value is **2**, not **1**.

~~~text
Initial: value=0

T1: UPDATE value = value + 1 -> 1; COMMIT
T2: UPDATE value = value + 1 -> 2; COMMIT

Expected: value=2
~~~

Testing uses **two workers**, without forcing both to SELECT before UPDATE because the application no longer issues SELECT:

~~~java
String sql = "UPDATE test_counters SET value = value + 1 WHERE id = ?";
try (Connection connection = dataSource.getConnection();
     PreparedStatement st = connection.prepareStatement(sql)) {
    st.setLong(1, id);
    assertEquals(1, st.executeUpdate());
}
~~~

To test under load, run many workers each incrementing multiple times and verify:

~~~text
Expected final value = initialValue + totalCommittedIncrements
~~~

Count only **successfully committed** increments. If a test intentionally times out or rolls back transactions, never include rolled-back operations in the expectation.

### 9.1. Conditional updates for inventory

An important variant:

~~~sql
UPDATE inventory
SET available = available - ?
WHERE tenant_id = ?
  AND product_id = ?
  AND available >= ?;
~~~

If two requests both try to claim the last item, only one UPDATE may succeed once the condition stops holding for the other. Tests should verify **updated row count**, **non-negative available**, and that the number of confirmed requests matches actual stock.

**Atomic UPDATEs do not automatically solve every multi-row invariant**. Write skew, aggregate budget caps, or two-account transfers still require dedicated transactions/isolation/locks or design constraints.

## 10. Another Fix: Locking the Row Before Computing in Java

If multiple attributes of a row must be inspected before updating, use **SELECT ... FOR UPDATE** in PostgreSQL:

~~~sql
BEGIN;

SELECT value
FROM test_counters
WHERE id = 9001
FOR UPDATE;

-- Application computes the change from the locked value.
UPDATE test_counters
SET value = ?
WHERE id = 9001;

COMMIT;
~~~

Another transaction trying to lock or UPDATE the same row waits until the current transaction finishes. When testing, verify:

- Two transactions never compute from the same stale value and both commit overwriting results.
- Lock hold duration is bounded—no external API calls or user waits while holding locks.
- The system handles **deadlocks** or **lock timeouts** properly.
- SELECT and UPDATE actually run inside **the same transaction/Connection**, not two auto-committing methods.

**FOR UPDATE** is an option, not automatically faster than optimistic locking. Under high contention, locking may fit; under low contention, version checks usually reduce lock wait times.

## 11. Unique Constraints Are the Final Defense Against Duplicates

Suppose business rules dictate **each tenant has at most one payment request per request_key**. A common anti-pattern:

~~~text
T1: SELECT EXISTS(request_key=K) --> false
T2: SELECT EXISTS(request_key=K) --> false
T1: INSERT K
T2: INSERT K
~~~

With only an existence check in Java, both can pass the check and create two rows. This is the **time-of-check vs time-of-use (TOCTOU)** problem.

The schema needs a DB-level constraint:

~~~sql
ALTER TABLE test_payment_requests
ADD CONSTRAINT test_payment_requests_uniq
UNIQUE (tenant_id, request_key);
~~~

In the section 4 fixture, this constraint was already created in CREATE TABLE. Do not re-run **ALTER TABLE** when the constraint already exists.

With a standard **non-deferred UNIQUE** in PostgreSQL, when two transactions concurrently INSERT the same key pair, only one INSERT/transaction can succeed. The other transaction waits for the first to commit/roll back and receives error **23505** if the value committed.

**Tests must assert final DB row count, not only that HTTP returned 409.** An endpoint can return the right error while still writing unintended rows to another table if transaction boundaries are wrong.

## 12. SQLSTATE 23505 and Post-Error Transaction State

PostgreSQL uses SQLSTATE **23505 – unique_violation** for unique constraint violations. JDBC exposes SQLSTATE via **SQLException.getSQLState()**:

~~~java
try (PreparedStatement st = connection.prepareStatement(
        """
        INSERT INTO test_payment_requests
            (tenant_id, request_key, payload_hash, state)
        VALUES (?, ?, ?, ?)
        """)) {
    st.setLong(1, tenantId);
    st.setString(2, requestKey);
    st.setString(3, payloadHash);
    st.setString(4, "RECEIVED");
    st.executeUpdate();
} catch (SQLException ex) {
    if ("23505".equals(ex.getSQLState())) {
        // Handle duplicate per business contract.
    } else {
        throw ex;
    }
}
~~~

If an SQL error occurs inside a normal PostgreSQL transaction, the transaction enters an **aborted** state and requires **ROLLBACK** before executing further statements, unless you intentionally set a **savepoint** to isolate the failure. Never catch 23505 and continue running SELECT on the broken transaction without rolling back.

**23505 does not automatically prove the request matches the previous request.** The same `request_key` could carry a different payload. When building an idempotent API, read back the committed record and **verify payload_hash/business intent**, never returning an old outcome for differing inputs.

## 13. Testing Two Concurrent INSERTs with the Same Unique Key

A test scenario:

~~~text
T1 and T2 both attempt to INSERT (tenant=7, request_key='R-ABC').
Both workers open separate transactions and are released together.

Expectation with non-deferred UNIQUE:
  - Only one transaction INSERTs then COMMITs successfully.
  - The other transaction receives SQLSTATE 23505 and ROLLBACKs.
  - Final SELECT COUNT(*) returns 1.
~~~

Condensed JUnit/JDBC example:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch go = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(2);

Callable<String> insertSameKey = () -> {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            ready.countDown();
            if (!go.await(15, TimeUnit.SECONDS)) {
                throw new TimeoutException("Insert gate timed out");
            }
            try (PreparedStatement st = connection.prepareStatement(
                    """
                    INSERT INTO test_payment_requests
                        (tenant_id, request_key, payload_hash, state)
                    VALUES (7, 'R-ABC', 'hash-1', 'RECEIVED')
                    """)) {
                st.executeUpdate();
            }
            connection.commit();
            return "COMMITTED";
        } catch (SQLException ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
            if ("23505".equals(ex.getSQLState())) {
                return "UNIQUE_CONFLICT";
            }
            throw ex;
        } catch (Exception ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
            throw ex;
        }
    }
};

try {
    Future<String> f1 = pool.submit(insertSameKey);
    Future<String> f2 = pool.submit(insertSameKey);
    assertTrue(ready.await(15, TimeUnit.SECONDS));
    go.countDown();

    String a = f1.get(20, TimeUnit.SECONDS);
    String b = f2.get(20, TimeUnit.SECONDS);
    assertEquals(1, java.util.List.of(a, b).stream()
            .filter("COMMITTED"::equals).count());
    assertEquals(1, java.util.List.of(a, b).stream()
            .filter("UNIQUE_CONFLICT"::equals).count());
} finally {
    go.countDown();
    pool.shutdownNow();
}

// After both workers finish, using a new connection:
// assertEquals(1, countByTenantAndRequestKey(7L, "R-ABC"));
~~~

This snippet is a **test skeleton** assuming the fixture does not already contain key `R-ABC`, JUnit/SQL/concurrency imports are present, and **countByTenantAndRequestKey** uses a separate connection. When running multiple tests in parallel, generate a unique `request_key` per test.

Important note: never place a **barrier after INSERT yet before COMMIT for both workers**. If T2 is blocked waiting on T1's unique constraint, it cannot finish INSERT to reach the barrier, while T1 waits for T2 before COMMIT: the test deadlocks at the coordination layer. Let **whichever worker succeeds at INSERT commit** to release the other transaction.

## 14. ON CONFLICT Is a Different Contract from Exceptions

In PostgreSQL:

~~~sql
INSERT INTO test_payment_requests
    (tenant_id, request_key, payload_hash, state)
VALUES (?, ?, ?, ?)
ON CONFLICT (tenant_id, request_key) DO NOTHING;
~~~

Here, the second writer receives **0 inserted rows** rather than an SQLException 23505. If business rules choose this path, tests must confirm **one request creates the row**, the other recognizes it already exists, and the DB holds only one row.

For idempotency, **DO NOTHING alone does not verify matching payloads**:

~~~text
Request A: request_key=K, payload_hash=H1
Request B: request_key=K, payload_hash=H2

The system must not silently treat B as succeeding like A
when the same key carries a different payload intent.
~~~

The usual solution is **inserting uniquely by request ID**, then querying the existing record and comparing payload/hash. If they match, return the saved result per contract; if they differ, return **conflict**.

A **UNIQUE (tenant_id, request_key)** constraint also protects retries after a **lost commit response**, yet must be paired with result/state management to know what to return to the caller.

## 15. UNIQUE Edge Cases That Require Dedicated Tests

Not every UNIQUE declaration expresses the same rule.

### 15.1. NULL in UNIQUE

In PostgreSQL, default UNIQUE treats **NULL values as distinct**, allowing multiple rows with a nullable key set to NULL. If business rules forbid duplicate NULLs, design differently:

~~~sql
-- PostgreSQL supports this option in compatible versions:
CREATE UNIQUE INDEX ux_example_key_nulls
ON some_table(key_column) NULLS NOT DISTINCT;
~~~

This is **syntax illustration**, inoperable on unsupported tables/versions. Or use **NOT NULL** if business rules require the key to always have a value.

### 15.2. Soft delete and partial uniqueness

If only one active email is allowed per tenant:

~~~sql
CREATE UNIQUE INDEX ux_active_email
ON accounts(tenant_id, lower(email))
WHERE deleted_at IS NULL;
~~~

Tests must verify two **active** accounts cannot share the same email per chosen rules, plus re-creation policies after soft delete. Email/Unicode/collation normalization is a separate business decision; **lower(email)** does not handle all international matching rules.

### 15.3. Deferred unique constraints

With **DEFERRABLE** constraints set to deferred checking, violations surface **at COMMIT** instead of at **executeUpdate()**. Thus tests must not wrap only INSERT in exception checks and assume commit will succeed.

**ON CONFLICT** also has restrictions when using deferred constraints as conflict arbiters; test the exact syntax and setup.

## 16. Optimistic Locking: Checking Version Before Writing

When an entity must be modified after reading and validating business rules in Java, **version checking** is a common choice:

~~~sql
SELECT value, version
FROM test_counters
WHERE id = ?;

-- Example read: value=10, version=7.

UPDATE test_counters
SET value = ?,
    version = version + 1
WHERE id = ?
  AND version = ?;
~~~

The final parameter is **oldVersion = 7**. If another transaction already committed an UPDATE bumping version to **8**, this UPDATE **must affect zero rows**. A writer observing 0 updated rows must treat it as a **conflict or deleted row**, never returning false success.

~~~text
Initial: value=10, version=7

T1: SELECT -> (10, 7)
T2: SELECT -> (10, 7)

T1: UPDATE ... WHERE version=7 -> 1 row, version=8
T1: COMMIT

T2: UPDATE ... WHERE version=7 -> 0 rows
T2: ROLLBACK or handle conflict

No update silently overwrites based on stale version 7.
~~~

**Optimistic locking does not mean the database avoids row locks.** The database still uses locks/concurrency control to execute UPDATE; “optimistic” describes the strategy of **detecting conflicts at write time** instead of holding pessimistic locks from initial read.

## 17. JDBC: Testing Version Checks with Two Writers

Conditional update function:

~~~java
static boolean updateIfVersionMatches(
        Connection connection,
        long id,
        long expectedVersion,
        long newValue) throws SQLException {
    String sql = """
        UPDATE test_counters
        SET value = ?,
            version = version + 1
        WHERE id = ? AND version = ?
        """;

    try (PreparedStatement st = connection.prepareStatement(sql)) {
        st.setLong(1, newValue);
        st.setLong(2, id);
        st.setLong(3, expectedVersion);
        return st.executeUpdate() == 1;
    }
}
~~~

Test scenario:

1. Create row **value=10, version=7**.
2. Workers A and B use **two independent connections/transactions** to SELECT and save `(value, version)`.
3. Use a latch so both read **version 7** before continuing.
4. Both call **updateIfVersionMatches** with **expectedVersion=7**, one aiming for value=11 and the other for value=12.
5. Under PostgreSQL READ COMMITTED, one UPDATE affects **1 row**; the other, once the first commits, affects **0 rows**.
6. Only the worker updating 1 row **COMMITs**; the other **ROLLBACKs** and returns conflict.
7. Using a fresh connection, verify **version=8** and value equals one of the two valid values; never “both commit version 7 updates” and never returning success twice.

Do not hardcode **A always wins**. Thread scheduling does not dictate the winner; assert **success count**, **conflict count**, and **final invariant**.

### 17.1. Version must increment in the same write transaction

If the application updates **value** and **version** in separate transactions, an intervening failure breaks version checks. In JDBC, use one UPDATE statement or proper shared transaction boundaries.

Never read version outside a transaction and run an UPDATE without **WHERE version = ?** while calling it optimistic locking; reading version only matters if **enforced as a write condition**.

## 18. JPA/Hibernate and @Version

JPA supports optimistic locking via a **@Version** field:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "test_counters")
public class VersionedCounter {
    @Id
    private Long id;

    @Column(name = "value", nullable = false)
    private long value;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected VersionedCounter() {}

    public long getValue() { return value; }
    public long getVersion() { return version; }

    public void setValue(long value) { this.value = value; }
}
~~~

Inside a persistence context, the entity loads at version 7. The developer calls **setValue(...)**; Hibernate/JPA typically emits UPDATE only at **flush/commit**. Conceptual SQL:

~~~sql
UPDATE test_counters
SET value = :newValue,
    version = :newVersion
WHERE id = :id
  AND version = :oldVersion;
~~~

If UPDATE affects zero rows because version changed, the provider detects an **optimistic conflict**. Exceptions may surface as **OptimisticLockException**, **RollbackException** with a related cause, or Spring's translated **ObjectOptimisticLockingFailureException**. Inspect the **cause chain** and the abstraction under test; do not couple tests to one exact message string.

### 18.1. Why might entity-modification tests miss the error immediately?

~~~java
VersionedCounter counter = entityManager.find(
        VersionedCounter.class, counterId);
counter.setValue(12);
// May not have emitted UPDATE yet, so no optimistic lock error yet.

entityManager.flush();
// Error can surface here.
~~~

Without manual flush, the error can appear when the transaction manager **commits** after the service method returns. A test that calls a setter and asserts “no exception” **does not prove the update committed safely**.

## 19. Testing JPA with Two Real Persistence Contexts

To simulate two concurrent editors, use **two independent EntityManagers**, ideally with each thread creating and managing its own transaction:

~~~java
// Pseudocode for the worker task in a concurrency test.
Callable<String> update = () -> {
    EntityManager em = entityManagerFactory.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    try {
        tx.begin();

        VersionedCounter counter =
                em.find(VersionedCounter.class, counterId);
        long observedVersion = counter.getVersion();
        bothLoaded.countDown();
        if (!go.await(15, TimeUnit.SECONDS)) {
            throw new TimeoutException("Version gate timed out");
        }

        counter.setValue(counter.getValue() + 1);
        em.flush(); // Force conflict detection within task scope.
        tx.commit();
        return "COMMITTED@version=" + observedVersion;
    } catch (Exception ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        if (isOptimisticConflict(ex)) {
            return "VERSION_CONFLICT";
        }
        throw ex;
    } finally {
        em.close();
    }
};
~~~

This is **integration pseudocode**, not a standalone test class: **entityManagerFactory, counterId, bothLoaded, go**, and **isOptimisticConflict** must be defined. The **isOptimisticConflict** helper must recognize the provider's actual error/wrapper types and classify as conflict only with matching evidence.

The test coordinator should:

- Create fixtures and **commit** before starting both workers.
- Ensure **both loaded the same version** before releasing the latch.
- Wait on **Future.get(timeout)** and inspect both results.
- Assert **1 COMMITTED**, **1 VERSION_CONFLICT**.
- Load the entity with a **fresh EntityManager** afterward and verify version incremented once.
- Close all EntityManagers/transactions and release threads if assertions fail.

**EntityManager is not meant to be shared concurrently across threads.** Two EntityManagers pointing to the same database still maintain separate persistence contexts. That separation is exactly what needs testing.

## 20. Spring @Transactional: Avoiding Wrapping Tests in a Hidden Transaction

Spring can manage transactions around service or test methods. If you write:

~~~java
@Test
@Transactional
void concurrentUpdateTest() {
    // Read, call service, verify inside test's transaction...
}
~~~

assertions may read uncommitted data inside the same transaction, or fixtures roll back at test end; furthermore, the test thread's transaction **does not propagate to worker threads**. Consequently, the test fails to simulate two independent requests as intended.

For concurrency tests, usually:

1. **Avoid `@Transactional` on the outer test method**, or fully understand and control its transaction.
2. Create fixtures in an independent transaction and **commit before workers run**.
3. Have each worker call a **service via Spring proxy** or use its own **TransactionTemplate**.
4. Never call an **`@Transactional`** method via **`this.method()`** assuming proxies started a new transaction.
5. Finally, open a fresh read transaction/connection to verify actual committed state.
6. Check rollback rules for checked exceptions if the use case requires rollback; Spring defaults commonly favor RuntimeException/Error.

Illustrative use of **TransactionTemplate** for independent scope:

~~~java
TransactionTemplate template =
        new TransactionTemplate(transactionManager);

Callable<Long> work = () -> template.execute(status -> {
    long current = jdbcTemplate.queryForObject(
            "SELECT value FROM test_counters WHERE id = ?",
            Long.class, counterId);
    // Coordinate latches here per test scenario.
    jdbcTemplate.update(
            "UPDATE test_counters SET value = ? WHERE id = ?",
            current + 1, counterId);
    return current;
});
~~~

This code illustrates the idea; when running multiple threads with **JdbcTemplate**, ensure they bind to **the right transaction manager and DataSource**, rather than each repository grabbing connections outside the framework.

## 21. Isolation Level Changes the Observed Errors

Do not write a lost-update test and demand every database/isolation produce the exact same failure mode.

| Environment | Behavior to Consider |
| --- | --- |
| **PostgreSQL READ COMMITTED** | With SELECT followed by Java-computed UPDATE, lost update can occur as in section 5 |
| **PostgreSQL REPEATABLE READ** | A concurrent UPDATE based on an older snapshot can receive **serialization failure (40001)** instead of silently overwriting |
| **PostgreSQL SERIALIZABLE** | Database can abort a transaction with **40001** to preserve serializable order; callers must retry whole transaction when safe |
| **Other DBMSs** | Isolation implementations and row-locking mechanics differ; test on the real engine |
| **Same persistence context** | Does not simulate two independent transactions even across two repository method calls |

Tests must explicitly document: **DBMS/version, isolation level, executed SQL, explicit row locks if any, connection creation, and transaction lifecycle**.

**READ COMMITTED does not mean lock-free.** PostgreSQL still uses locks and MVCC; the lost update in our example happens because the program computed a value from a stale read and sent a fixed literal, not because the database let two UPDATEs write the exact same row simultaneously.

**SERIALIZABLE does not automatically make everything safe if the app ignores `40001`**, retries improperly, or triggers external side effects before commit.

## 22. SQLSTATEs to Know When Testing Concurrency

| PostgreSQL SQLSTATE | Meaning | Typical Handling |
| --- | --- | --- |
| **23505** | Unique violation | Check business key, return conflict or idempotent outcome |
| **23503** | Foreign key violation | Fix data/workflow, do not retry by default |
| **23514** | Check constraint violation | Data violates DB invariant |
| **40001** | Serialization failure | Can retry **entire transaction** in a new transaction |
| **40P01** | Deadlock detected | DB aborted one transaction; bounded retry possible |
| **55P03** | Lock not available | Review locking/timeout strategy and retry policy |
| **57014** | Query canceled | Could be statement timeout or cancel; determine cause |
| **08xxx** | Connection exception class | Connection broken; if near commit, outcome may be unknown |

These are **error-classification signals**, not a table saying “all these errors are retryable”. SQLSTATE may live inside an SQLException chain or framework-translated wrapper; inspect full causes and transaction details.

In PostgreSQL, after an SQL error aborts a transaction, **roll back before reusing the connection** (unless controlled with a savepoint). Never keep running queries inside a broken transaction just to force a test to finish.

## 23. Retries Must Run in a New Transaction

Example of a failed SERIALIZABLE transaction:

~~~text
Attempt 1:
  BEGIN
  SELECT data
  check business rules
  UPDATE
  COMMIT -> error 40001, transaction aborted

Attempt 2:
  new BEGIN
  SELECT fresh data
  re-check business rules
  UPDATE based on fresh state
  COMMIT
~~~

**Never retry only the old UPDATE** with values computed from the previous read; re-run the business decision against current data.

Illustrative retry loop:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        // Invoke use case in ONE fresh transaction per attempt.
        return executeBusinessTransaction(request);
    } catch (SerializationConflict ex) {
        if (attempt == maxAttempts) {
            throw ex;
        }
        // Bounded backoff with jitter outside the transaction.
        backoffBeforeRetry(attempt);
    }
}
throw new IllegalStateException("Unreachable");
~~~

**SerializationConflict**, **executeBusinessTransaction**, and **backoffBeforeRetry** are application-defined abstractions, not standard Java/JDBC classes. The error classifier must catch only retryable failures. On connection loss **right at COMMIT**, the app may not know whether the transaction committed; never repeat a non-idempotent operation without an **idempotency key and reconciliation**.

Set **maxAttempts, deadlines, backoff, and metrics** to prevent retry storms under heavy load.

## 24. Multi-Table Concurrency: Lost Updates Are Not the Only Bug

Suppose a shift has two people on duty, and the rule is **at least one person must remain on duty**. Two transactions can both read that two people are on duty, then each updates **a different row** to off duty. Zero people remain on duty even though no two writers UPDATEd the same row.

~~~text
T1: SELECT COUNT(working=true) -> 2
T2: SELECT COUNT(working=true) -> 2

T1: UPDATE doctor_A SET working=false
T2: UPDATE doctor_B SET working=false

Both may commit under some isolation levels.
~~~

This is an example of **write skew**, not a single-row lost update. **`@Version` on two separate entities may not detect conflict**, because each transaction only modifies one row's version.

Testing multi-row invariants requires another mechanism: **SERIALIZABLE** transactions with proper retries, shared locks, invariant-representing schemas/constraints, or data designs enforcing the rule in the database. Test two separate writers to see whether **both commit into a broken invariant** or the DB aborts one transaction.

Lesson: **testing the three failure groups in this topic is necessary, yet not sufficient to prove all consistency under concurrency**.

## 25. Setting Up Integration Tests with Real PostgreSQL

In Java, a practical setup uses **JUnit 5 + Testcontainers PostgreSQL** or a dedicated CI PostgreSQL instance. This verifies semantics for:

- PostgreSQL transactions and isolation.
- Row locks, unique constraints, SQLSTATE errors.
- JDBC driver, connection pool, and rollback.
- Actual JPA/Hibernate SQL and flush timing.

Lifecycle skeleton with Testcontainers:

~~~java
import org.junit.jupiter.api.BeforeAll;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PersistenceConcurrencyIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16")
                    .withDatabaseName("concurrency_test")
                    .withUsername("test_user")
                    .withPassword("test_password");

    @BeforeAll
    static void createSchemaAndFixtures() throws Exception {
        // Connect via postgres.getJdbcUrl()/getUsername()/getPassword().
        // Create both test tables, constraints, and committed fixture data.
    }
}
~~~

This is a **skeleton**, omitting Gradle/Maven dependencies and fixture implementation. Compatible dependencies for **JUnit Jupiter, Testcontainers PostgreSQL, Testcontainers JUnit Jupiter, pgJDBC**, and Java are required per project setup. The image tag is illustrative; CI should match production PostgreSQL versions with a clear upgrade policy.

**Do not use H2 or mock databases and assume concurrency outcomes match PostgreSQL.** H2 helps with certain mapping tests, yet MVCC, locks, SQLSTATEs, DDL, and isolation can differ.

For migrations/schemas, initialize the test database with **the same migration tool and schema changes used in production**, though within this authoring task no migrations are executed.

## 26. Cleaning Fixtures and Avoiding Interdependent Tests

Concurrency tests easily fail falsely when tests modify the same row or UNIQUE key concurrently.

Common isolation approaches:

1. **A dedicated PostgreSQL container/schema per suite or test group**.
2. Each test uses **distinct tenant IDs, counter IDs, request_keys**.
3. Fixture data is created and **committed before workers run**.
4. Only **TRUNCATE/DELETE fixtures** once sure no workers/transactions remain active.
5. Do not run tests sharing tables/IDs in parallel without an isolation mechanism.
6. Use **Future.get(timeout)** and clean up threads/connections in `finally` when assertions fail.
7. Verify state using a **fresh connection**, avoiding stale identity maps or snapshots.
8. Log **test ID, thread ID, transaction phase** as needed, never logging PII/credentials.

An important rule: fixtures in **the test thread's uncommitted transaction** may be **invisible** to both workers, causing them to stall or report “not found”. Never rely on end-of-method auto-rollback as the sole isolation strategy for tests spawning two real transactions.

## 27. Avoiding Flaky Concurrency Tests

| Anti-pattern | Why It Is Dangerous | Replace With |
| --- | --- | --- |
| **Thread.sleep(...)** hoping for interleaving | CI load shifts, no guarantee of reached milestone | Latches/barriers for read/write stages |
| One Connection shared across two threads | Does not create two independent transactions, interleaves JDBC state | Each worker borrows its own Connection |
| Pool size=1, two workers need concurrent connections | Second worker waits on pool before reaching latch; test times out | Pool sized for at least 2 connections plus coordinator |
| Barrier after unique INSERT for both workers | Losing worker waits on unique lock, winning worker waits on barrier | Sync only before INSERT; let winner commit |
| Asserting thread A always wins | Scheduler gives no ordering guarantee | Assert success/conflict counts and invariants |
| No timeout on Future/latch | Test can hang CI indefinitely | Deadlines, cancellation, shutdownNow |
| Test method wrapped in uncontrolled `@Transactional` | Uncommitted fixture, workers outside test transaction | Commit fixture separately; separate worker transactions |
| Mocking repository instead of real DB | Skips row locks, uniques, MVCC | PostgreSQL integration tests |
| Asserting exceptions only | Partial data changes might persist | Assert final DB state, rollbacks, row counts |
| Catching all Exceptions as conflicts | Masks network, schema, coding, timeout bugs | Accurate SQLSTATE/cause classification |
| Skipping retries and unknown commits | Tests pass yet production creates duplicates | Test idempotency and unknown outcomes |
| Forgetting to clean up threads or pools | Later tests starve for connections | Explicit try/finally, close, cleanup |

### 27.1. No need to control every nanosecond

Not every test needs strict ordering at every step. For UNIQUE, what matters is **preserving the invariant across all schedules**. For lost updates, we build **one specific schedule** to demonstrate the bug; for stress tests, we run varied schedules to uncover new defects.

Separate **deterministic interleaving tests** (few threads, targeted assertions) from **stress/soak tests** (many threads, many iterations, metric collection). Stress tests alone are not proof of correctness because they can miss rare schedules by chance.

## 28. Testing at the Service/API Layer, Not Only the Repository

A Java use case also includes transaction managers, Spring proxies, caches, HTTP retries, and exception → status mapping:

~~~text
HTTP request
   |
   v
Controller -> Application Service @Transactional
   |
   +-- Repository / EntityManager / JdbcTemplate
   |
   +-- COMMIT or ROLLBACK
   |
   v
Exception mapping -> HTTP response
~~~

Beyond DB assertions, verify:

- Lost updates are prevented or return **409 Conflict** per contract.
- Unique violations **23505** on the target constraint map to **409** or an idempotent response; never leak SQL/stack traces to users.
- Optimistic lock exceptions raised at **transaction commit** are handled at the right layer, never returning 200 before commit truly succeeds.
- Secondary UPDATE/INSERTs in the same use case roll back when a later step fails.
- Retries sharing an **idempotency key** do not create extra orders/payments/events.
- Caches and read replicas are not used as the final source when verifying the latest commit without a consistency fence.

HTTP **409** is just one common conflict choice; each API may define its own contract. Do not map every unique violation to the same message if multiple constraints and causes exist.

## 29. Testing Idempotency When Retrying Record Creation

Scenario:

~~~text
Client sends request_key=K
Server COMMITs INSERT successfully
HTTP response is lost
Client retries request_key=K
~~~

Expectations:

1. **No duplicate record or business event**.
2. If the payload matches, the app may return the **stored outcome**.
3. If the payload differs for the same key, the app **must not silently accept it as the same request**.
4. If the prior attempt is still processing, the API returns an appropriate pending/conflict state rather than executing extra effects.

Test scenarios should simulate losing the response at the API layer **without reversing the commit**, then replay the same key. This differs from testing actual transaction rollback caused by SQL failures.

When using an **outbox**, event ID/aggregate version also need uniqueness and idempotent consumers; preventing two payment request rows alone does not prevent downstream consumers from sending two emails or charging twice.

## 30. Consolidated Test Matrix

| Scenario | Where to Synchronize Both Workers? | Final Expectation |
| --- | --- | --- |
| Unprotected read–modify–write | After both SELECT the old value | Proves an increment can be lost |
| UPDATE value=value+1 | Before UPDATE | Total increment equals committed transaction count |
| SELECT FOR UPDATE | Before attempting lock acquisition; not forcing both locked | Each transaction reads valid state once locked |
| UNIQUE same key | Before INSERT | One row; one success and one conflict/no-op per contract |
| UNIQUE different keys | Before INSERT | Two rows committed |
| UNIQUE with NULL/soft-delete | Before INSERT | Matches chosen predicate/constraint |
| JDBC optimistic WHERE version | After initial version SELECT | One UPDATE=1, one UPDATE=0; version increments once |
| JPA @Version | After both EntityManagers load | One commit, one optimistic conflict |
| PostgreSQL SERIALIZABLE | After snapshot/read per scenario | `40001` conflict rolled back/retried properly |
| Failover/lost commit response | After server commit before client receives response | Retry with same key produces no duplicate effect |
| Multi-row / disjoint writes | After both check shared condition | Cross-row invariant unbroken by write skew |

This matrix is a starting point; add **affected row count checks, tenant authorization checks, logging/metrics, and deadlines** for every production use case.

## 31. Self-Check Exercises

### Exercise 1. Two increments yet only one observed

Initially counter=0. T1 and T2 both SELECT 0, then each runs UPDATE value=1 and COMMIT. What bug is this? Why doesn't row locking during UPDATE fix it automatically?

**Hint:** This is a lost update from read–modify–write. Both precomputed 1 before UPDATE; waiting for row locks does not change values already calculated in Java.

### Exercise 2. Fixing with one SQL statement

Write an UPDATE statement so two independent increments do not lose an update.

**Hint:** **`UPDATE test_counters SET value = value + 1 WHERE id = ?`**; assert final value equals successful commits plus initial value.

### Exercise 3. Check-then-insert

Two requests both check that an email does not exist, then INSERT. Is SELECT before INSERT enough to guarantee uniqueness?

**Hint:** No. That has TOCTOU; a DB UNIQUE constraint is needed, handling 23505 or ON CONFLICT per business logic.

### Exercise 4. SQLSTATE after conflict

A PostgreSQL transaction receives 23505 on INSERT. Can it keep running SELECTs in the same transaction and COMMIT as if nothing failed?

**Hint:** Normally no; the transaction aborted. Must roll back, or use an intentionally created savepoint and roll back to the savepoint.

### Exercise 5. Unique and NULL

An email column has UNIQUE yet allows NULL. Can two rows with `email=NULL` be inserted by default in PostgreSQL?

**Hint:** Yes, because default UNIQUE treats NULLs as distinct. If business rules forbid this, consider NOT NULL or an appropriate uniqueness config.

### Exercise 6. Version check

Two transactions read version=3. T1 runs `UPDATE ... WHERE version=3`, bumping version to 4 and committing. What result does T2's UPDATE with version=3 get under PostgreSQL READ COMMITTED?

**Hint:** Typically **0 rows updated** after T1 commits. The service must return optimistic conflict or retry the whole business operation per policy, never returning success.

### Exercise 7. Delayed JPA error

A service method modifies a managed entity with `@Version` and returns. When does the optimistic lock exception fire?

**Hint:** Possibly at flush or commit, after the method body exits under the transaction interceptor; tests must wait for the transaction to finish.

### Exercise 8. Tests using sleep

A test spawns two threads and sleeps 100 ms before UPDATE. Why is this unreliable?

**Hint:** No guarantee both SELECTs finished; schedules shift across environments. Use latches/barriers with timeouts to coordinate exact milestones.

### Exercise 9. Stuck unique test

T1 INSERTs K and waits for T2 to finish INSERT K before COMMIT. T2 also waits for INSERT to return before reaching the barrier. Why can this hang?

**Hint:** T2 is blocked waiting on T1's unique conflict, while T1 waits at the barrier for T2. Sync only before INSERT and let the winning transaction commit.

### Exercise 10. Different isolation level

A lost update test asserting `final=1` under READ COMMITTED hits `40001` when run on PostgreSQL REPEATABLE READ. Is the DB broken?

**Hint:** No. REPEATABLE READ can detect concurrent updates against an older snapshot and abort one transaction. Tests must declare isolation and expectations.

### Exercise 11. Safe retry

A SERIALIZABLE transaction receives `40001` after SELECTing, computing fees, and UPDATEing. Should only the UPDATE retry, or the whole use case?

**Hint:** Retry the entire transaction with freshly read data, re-checking business rules; never reuse decisions computed from a stale snapshot.

### Exercise 12. Unknown commit outcome

An order-creation API gets an SQLException after sending COMMIT. Can we conclude the order wasn't created and retry with a new request ID?

**Hint:** No. Commit may have succeeded; use a stable idempotency key, check state, and prevent duplicates in the DB.

### Exercise 13. Test outside transaction

A Spring test puts `@Transactional` on the test method and spawns two threads to read a fixture INSERTed yet uncommitted. Why might both threads fail to see the fixture?

**Hint:** The test thread's transaction and connection do not propagate to worker threads. Fixtures must commit before workers run in their own transactions.

### Exercise 14. Write skew

Two transactions both see two doctors on call and each sets one off duty. Does `@Version` per doctor guarantee both cannot commit?

**Hint:** No, because they modify two different rows. Protect the shared invariant via SERIALIZABLE isolation, a shared lock, or an appropriate model/constraint.

## 32. Checklist Before Accepting Concurrent Persistence Tests

1. **Invariants:** clearly define permissible post-transaction data states.
2. **DBMS:** use PostgreSQL/DBMS and version matching deployment, never inferring from mocks.
3. **Transactions:** workers have separate connections/persistence contexts, fixtures are committed.
4. **Isolation:** isolation level is explicitly set, not left to implicit defaults.
5. **Schedule:** latches/barriers placed properly, not relying on sleeps.
6. **Timeouts:** all awaits/gets have deadlines; cleanup releases threads, connections, and transactions.
7. **Pool:** connection pool sized for concurrency, no other tests consuming slots and skewing results.
8. **Lost updates:** test both buggy read–modify–write and fixed atomic UPDATE/version/locking.
9. **UNIQUE:** constraint scoped properly for tenant/soft-delete/NULL; test 23505 or ON CONFLICT.
10. **Optimistic:** assert updated row counts or `@Version` errors at flush/commit.
11. **Rollback:** errored transactions roll back; never continue running SQL on an aborted PostgreSQL transaction.
12. **Retry:** retry only retryable errors in a fresh transaction, bounded and idempotent.
13. **DB verification:** use a fresh connection/context to check values, versions, row counts, and constraints.
14. **API mapping:** proper responses on conflict, no leaked exceptions, no success returned before commit.
15. **Multiple write paths:** batch/native SQL, JPA, API, and consumers share the same contention strategy.
16. **Reproducibility:** tests pass repeatedly, fixtures isolated, logs trace schedules without secrets.
17. **Faults:** cover commit response loss, deadlocks/serialization failures, and retry paths.
18. **Security:** tenant authorization, unique keys, and rollback states forbid cross-tenant writes.

## 33. Summary

**Testing lost updates, unique violations, and version conflicts** means testing **real transactional behavior**, not repository call counts. For lost updates, build a schedule forcing two transactions to read stale state before writing and check invariants; fixes include **atomic UPDATEs, locks, or optimistic versions**. For UNIQUE, force two writers to compete for the same key, verifying **one final row** and **23505/ON CONFLICT** handling. For `@Version`, each worker must use an **independent persistence context**, confirming one writer is rejected at flush/commit instead of silently overwriting.

In Java, combine **JUnit 5, real PostgreSQL, separate Connections/EntityManagers, latches with timeouts, explicit transactions, and post-COMMIT assertions** for reproducible tests. State isolation levels, SQLSTATEs, rollbacks, and retries explicitly; never rely on sleeps or DB mocks to reason about MVCC/locks. Finally, pair concurrency testing with **idempotency, authorization, data constraints, and business checks** so persistence works not only for a single request, but **remains accurate under concurrent load**.
