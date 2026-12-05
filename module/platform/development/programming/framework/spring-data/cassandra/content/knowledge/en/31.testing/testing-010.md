# Testing TTL, Timestamps, `null`, and `UNSET`

In **Spring Data Cassandra**, save operations via `CassandraRepository`, `CassandraTemplate`, or CQL queries all go to **Apache Cassandra**, where data is managed at the cell (*cell*) level with timestamps and optional time-to-live (TTL). The four concepts **TTL**, **timestamp**, **`null`**, and **`UNSET`** directly affect read/write results, conflicts between records, and per-field update behavior.

Because Cassandra is a distributed database, a test that merely confirms "`save()` does not throw an exception" is not enough. This lesson in the **Testing** chapter guides you through building integration tests for those semantics, from CQL statements to Spring Data Cassandra entity mapping. We use explicit partition keys, inspect `TTL(...)`/`WRITETIME(...)`, distinguish empty values from skipped updates, and avoid flaky assertions caused by timing or cluster configuration.

After this lesson, you will be able to:

- Verify that a column with a TTL expires as expected without affecting columns that were not updated.
- Verify write ordering by **write timestamp** rather than relying on Java call execution order.
- Write tests distinguishing **CQL `null`** (deleting a value / creating a tombstone) from **`UNSET`** (sending no update for the column).
- Test Spring Data Cassandra mapping behavior against a real cluster, understanding the limits of unit tests and mocks.

## 1. Understand the Semantics Before Writing Tests

| Concept | On Write | On Read or Inspection | Common Mistakes |
| --- | --- | --- | --- |
| **TTL** | Limits a cell's lifetime, usually via `USING TTL` or table default | `TTL(column)` returns remaining seconds of a TTL cell while it still exists | Asserting exact equality to the assigned TTL; sleeping exactly N seconds and assuming expiration |
| **Write timestamp** | Cassandra uses mutation timestamps to arbitrate competing values, typically in **microseconds** | `WRITETIME(column)` returns the timestamp of the currently visible cell | Confusing with entity `createdAt` or `Instant`; confusing milliseconds and microseconds |
| **CQL `null`** | Writing `null` to a regular column represents deleting the value, creating a **tombstone** | `SELECT` no longer shows old data; column reads as `null` | Assuming `null` means "do not modify this field" |
| **`UNSET`** | Driver sends a "no value provided" state for a bind marker; Cassandra skips updating that column in supported contexts | The column's old value is preserved | Assuming `UNSET` equals `null` or can be used in every bind position |

**Scope of these tests:** use scalar columns like `text` that are not part of the primary key and not counters. `TTL()` and `WRITETIME()` cannot be used identically across all column types (such as primary keys and counters). For non-frozen collections, mutations and timestamps/TTLs can have per-element semantics and require dedicated tests.

### 1.1. Sample Table Designed for Each Test

```sql
CREATE KEYSPACE IF NOT EXISTS lesson_testing
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS lesson_testing.cell_probe (
    id uuid PRIMARY KEY,
    value_text text,
    optional_note text
);
```

This schema is **solely for single-node cluster testing**. In real applications, keyspace and replication strategy must fit topology (such as `NetworkTopologyStrategy` for multiple datacenters); business tables must be designed from queries, partition keys, and workload traits. Each test uses a fresh `UUID` to avoid interference from previous tests' data.

## 2. Choosing the Right Testing Level

Not every check needs to boot Cassandra, but semantics enforced inside Cassandra must be verified against a real database.

| Testing Level | Can Prove | Cannot Fully Prove |
| --- | --- | --- |
| Service unit test with mocked repository | Which operation the service chooses, how it handles results or exceptions | Whether Cassandra creates a tombstone; TTL expiration; timestamp rules |
| Mapping and statement tests | Table/column names, keys, CQL queries, and parameter binding | How real cells in the cluster received the mutation and returned results |
| **Integration test with real Cassandra** | TTL, `WRITETIME`, `null`/`UNSET`, reading back via Spring Data | Behavior when some replicas disconnect, large clock skew, or multi-DC failures if single-node |
| Multi-node cluster & fault-injection tests | Consistency levels, replica divergence, convergence time, failure modes | No need to run in every fast unit-test cycle |

A practical setup uses **JUnit 5 + Testcontainers Cassandra** to spin up a dedicated cluster for the suite. Check your Testcontainers and Spring Boot versions: the `CassandraContainer` package, service connection API, and keyspace setup can vary by version. The examples below use the common APIs of **Testcontainers 1.x** (`org.testcontainers.containers.CassandraContainer`), **Java Driver 4.x** (`com.datastax.oss.driver.api...`), JUnit Jupiter, and Awaitility.

Typical test dependencies: `org.testcontainers:cassandra`, `org.testcontainers:junit-jupiter`, `org.junit.jupiter:junit-jupiter`, and `org.awaitility:awaitility`. Docker must be available to run containers. Never use H2 or mocks as a substitute for testing CQL semantics.

## 3. Direct Integration Testing of CQL Semantics

The snippet below uses the driver directly to isolate **Cassandra** behavior from Spring Data's mapping mechanism. Once this test group passes, add tests going through repositories/templates to verify the application adapter.

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class CassandraCellSemanticsIT {

    @Container
    static final CassandraContainer<?> cassandra =
        new CassandraContainer<>("cassandra:4.1");

    private static CqlSession session;

    @BeforeAll
    static void createSchema() {
        session = CqlSession.builder()
            .addContactPoint(cassandra.getContactPoint())
            .withLocalDatacenter(cassandra.getLocalDatacenter())
            .build();

        session.execute("""
            CREATE KEYSPACE IF NOT EXISTS lesson_testing
            WITH replication = {
                'class': 'SimpleStrategy',
                'replication_factor': 1
            }
            """);
        session.execute("""
            CREATE TABLE IF NOT EXISTS lesson_testing.cell_probe (
                id uuid PRIMARY KEY,
                value_text text,
                optional_note text
            )
            """);
    }

    @AfterAll
    static void closeSession() {
        if (session != null) {
            session.close();
        }
    }

    @Test
    void ttlCellExpiresWithoutAssertingExactCountdown() {
        UUID id = UUID.randomUUID();
        session.execute(SimpleStatement.newInstance(
            "INSERT INTO lesson_testing.cell_probe " +
            "(id, value_text) VALUES (?, ?) USING TTL 5",
            id, "short-lived"));

        Row initial = session.execute(SimpleStatement.newInstance(
            "SELECT value_text, TTL(value_text) AS remaining " +
            "FROM lesson_testing.cell_probe WHERE id = ?", id)).one();

        assertNotNull(initial);
        assertEquals("short-lived", initial.getString("value_text"));
        assertFalse(initial.isNull("remaining"));
        assertTrue(initial.getInt("remaining") > 0);
        assertTrue(initial.getInt("remaining") <= 6);

        await().atMost(Duration.ofSeconds(12))
            .pollInterval(Duration.ofMillis(250))
            .untilAsserted(() -> {
                Row expired = session.execute(SimpleStatement.newInstance(
                    "SELECT value_text FROM lesson_testing.cell_probe " +
                    "WHERE id = ?", id)).one();
                assertNull(expired);
            });
    }

    @Test
    void higherWriteTimestampWinsEvenWhenSentFirst() {
        UUID id = UUID.randomUUID();
        long higher = 1_750_000_000_000_100L; // microseconds
        long lower = higher - 1_000L;

        session.execute(SimpleStatement.newInstance(
            "UPDATE lesson_testing.cell_probe USING TIMESTAMP ? " +
            "SET value_text = ? WHERE id = ?",
            higher, "newer", id));
        session.execute(SimpleStatement.newInstance(
            "UPDATE lesson_testing.cell_probe USING TIMESTAMP ? " +
            "SET value_text = ? WHERE id = ?",
            lower, "older", id));

        Row row = session.execute(SimpleStatement.newInstance(
            "SELECT value_text, WRITETIME(value_text) AS written_at " +
            "FROM lesson_testing.cell_probe WHERE id = ?", id)).one();

        assertNotNull(row);
        assertEquals("newer", row.getString("value_text"));
        assertEquals(higher, row.getLong("written_at"));
    }

    @Test
    void unsetKeepsOldValueWhereasNullDeletesIt() {
        UUID id = UUID.randomUUID();
        session.execute(SimpleStatement.newInstance(
            "INSERT INTO lesson_testing.cell_probe " +
            "(id, value_text, optional_note) VALUES (?, ?, ?)",
            id, "anchor", "keep-me"));

        PreparedStatement update = session.prepare(
            "UPDATE lesson_testing.cell_probe " +
            "SET optional_note = ? WHERE id = ?");

        // UNSET: skip updating the optional_note column.
        session.execute(update.boundStatementBuilder()
            .unset(0)
            .setUuid(1, id)
            .build());

        Row afterUnset = session.execute(SimpleStatement.newInstance(
            "SELECT optional_note FROM lesson_testing.cell_probe " +
            "WHERE id = ?", id)).one();
        assertNotNull(afterUnset);
        assertEquals("keep-me", afterUnset.getString("optional_note"));

        // NULL: explicitly delete optional_note value, creating a tombstone.
        session.execute(update.boundStatementBuilder()
            .setToNull(0)
            .setUuid(1, id)
            .build());

        Row afterNull = session.execute(SimpleStatement.newInstance(
            "SELECT value_text, optional_note " +
            "FROM lesson_testing.cell_probe WHERE id = ?", id)).one();
        assertNotNull(afterNull); // value_text still exists.
        assertEquals("anchor", afterNull.getString("value_text"));
        assertTrue(afterNull.isNull("optional_note"));
    }
}
```

**Why design it this way?**

1. **New partition key per test:** avoids `TRUNCATE` on a shared table and eliminates accidental cross-test interference in parallel runs.
2. **Conditional waiting for TTL tests:** outcomes depend on real Cassandra clocks and processes. `await()` polls until queries reflect expiration instead of assuming `Thread.sleep(5_000)` is exact.
3. **Fixed timestamps:** eliminates dependence on when `System.currentTimeMillis()` runs; asserts that the larger timestamp wins even when a lower-timestamp statement arrives later.
4. **An unchanged "anchor" column:** after `optional_note` becomes `null`, the row still exists thanks to `value_text`. This distinguishes "column deleted" from "no row."
5. **UNSET/NULL on the same prepared statement:** isolates the difference between the two binding modes rather than inferring it from a Java entity with a `null` property.

Note: `afterNull.isNull(...)` checks the **logical result** after deletion. It **does not directly measure tombstone count in SSTables**; observing tombstone overhead requires appropriate tools/metrics and dedicated performance tests. Expired TTLs can also leave tombstones behind until Cassandra runs the appropriate cleanup/compaction process.

## 4. Testing TTL in Detail

### 4.1. TTL Is Cell Lifetime

Example of two columns written at different times:

```sql
INSERT INTO lesson_testing.cell_probe (id, value_text, optional_note)
VALUES (11111111-1111-1111-1111-111111111111, 'active', 'stable');

UPDATE lesson_testing.cell_probe USING TTL 30
SET value_text = 'temporary'
WHERE id = 11111111-1111-1111-1111-111111111111;

SELECT value_text, optional_note,
       TTL(value_text) AS value_ttl,
       TTL(optional_note) AS note_ttl
FROM lesson_testing.cell_probe
WHERE id = 11111111-1111-1111-1111-111111111111;
```

Immediately after the second mutation, expectations are:

- `value_text` equals `temporary` and `value_ttl` is positive and decreasing.
- `optional_note` remains `stable`; `note_ttl` is `null` since that cell has no TTL.
- Once `value_text`'s TTL expires, `value_text` disappears on read; `optional_note` remains, so the row can still appear.

**Do not infer the entire row's TTL from a single column's TTL.** `INSERT ... USING TTL` and `UPDATE ... USING TTL` apply TTLs to the cells written in that statement; updating one column does not necessarily refresh other columns' TTLs. For tables configured with `default_time_to_live`, inspect both the table default and statement-level TTLs. `TTL(column)` is suitable for inspecting regular live columns; do not request TTL on a partition key.

### 4.2. Assertions to Write and Avoid

| Brittle | Better to Write |
| --- | --- |
| `assertEquals(30, row.getInt("ttl"))` right after write | `assertTrue(ttl > 0 && ttl <= 31)`, with a sensible tolerance range |
| `Thread.sleep(30_000); assertNull(...)` | Poll until final state within a buffered `atMost` deadline |
| Assuming physical deletion from SSTables immediately upon TTL expiry | Assert only that data is no longer visible at query level |
| Using the JVM clock to estimate exact TTL | Query `TTL(column)` from Cassandra, checking range/decreasing trend |
| Sharing a single row across TTL tests | One unique key per test; clean up per environment lifecycle |

Additional cases depending on business needs: overwriting a value with a new TTL, writing one column with TTL and one without, table default TTL, TTL of 0 on your Cassandra version, and reading after TTL expiry at real consistency levels. On TTL-updating operations, always check *which columns* get updated; never assume every `save()` refreshes TTL for the whole entity.

## 5. Testing Timestamps and Last-Write-Wins Rules

### 5.1. Distinguishing Three Kinds of Time

| Value | What Is It Used For? | Typical Unit |
| --- | --- | --- |
| Entity `Instant createdAt` or `updatedAt` | Business information; merely a regular data column if mapped | Java `Instant` has nanosecond precision at the API |
| CQL mutation timestamp | Cassandra decides which value wins when concurrent mutations target the same cell | **Microseconds** since epoch |
| `WRITETIME(column)` | Observes the write timestamp of the read cell | **Microseconds** since epoch |

In Java, `System.currentTimeMillis()` returns **milliseconds**. To explicitly pass a real-time-meaningful timestamp, the basic conversion is:

```java
long timestampMicros = Math.multiplyExact(
    System.currentTimeMillis(), 1_000L);
```

Do not use this conversion to generate "always unique timestamps" when multiple writes occur within the same millisecond or across processes. When testing arbitration rules, **pick two fixed, distinct microsecond constants**, like `higher` and `lower` in Section 3. A `WRITETIME` value may differ from JVM wall-clock time due to network latency, coordinator clocks, and client-supplied timestamps.

### 5.2. Why Test Timestamp Ordering?

Suppose message A carries older state yet arrives after message B. If the system writes to Cassandra with timestamps derived from events, Cassandra keeps B when B has a higher timestamp. Tests should accurately simulate the send/receive order:

```mermaid
sequenceDiagram
    participant App as Application
    participant C as Cassandra
    App->>C: UPDATE value='B' USING TIMESTAMP 200
    C-->>App: OK
    App->>C: UPDATE value='A' USING TIMESTAMP 100
    C-->>App: OK
    App->>C: SELECT value, WRITETIME(value)
    C-->>App: B, 200
```

The numbers `100`/`200` in the diagram express relative order; in real code, CQL timestamps are in microseconds. Tests must read back **both the value and `WRITETIME`**, not just assert that both `UPDATE` calls succeeded. Also test deleting a column under competing timestamps: tombstones carry timestamps and govern which value stays visible. Equal timestamps have specific tie-breaking rules, so never rely on request arrival order when two mutations share the exact same timestamp.

Do not use `USING TIMESTAMP` on operations Cassandra forbids, such as certain special statement types. Check statement types, server version, and Spring Data API support before introducing custom timestamps in production.

## 6. Testing `null` and `UNSET`

### 6.1. Four States to Separate

In Java and Cassandra, "absent value" can carry several meanings:

1. **No row:** `SELECT ... WHERE id = ?` returns zero records.
2. **Row exists, column missing or deleted:** row returns because of other columns, while the target column reads as `null`.
3. **`SET col = null` or binding `setToNull`:** creates a mutation deleting the old value, usually corresponding to a tombstone.
4. **Bind marker in `UNSET` state:** where supported, the target column is not mutated by that statement, keeping its prior value.

States (3) and (4) can both make a Java property look like "missing data," yet their effect in Cassandra differs. `UNSET` is strictly a driver bind state in supported positions; never use it arbitrarily in `WHERE`, primary keys, LWT conditions, or expressions that reject UNSET.

### 6.2. Test Flow Should Start with Existing Data

```mermaid
flowchart TD
    A[INSERT optional_note='old'] --> B{Update operation}
    B --> C[Bind UNSET]
    B --> D[Bind NULL]
    C --> E[SELECT: optional_note is still 'old']
    D --> F[SELECT: optional_note is null]
    E --> G[PASS if data is preserved]
    F --> H[PASS if old value is deleted]
```

**Never test UNSET on a column that is already `null`.** Both "preserve" and "delete" would read back `null`, letting the test pass despite broken logic. Seed a non-`null` initial value, run the mutation, and observe the resulting value. When testing column deletion, keep an "anchor" column so the entire row does not vanish.

### 6.3. Spring Data Cassandra Mapping May Differ from Assumptions

Suppose an entity:

```java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("cell_probe")
public class CellProbe {
    @Id
    private UUID id;

    @Column("value_text")
    private String valueText;

    @Column("optional_note")
    private String optionalNote;

    // No-arg constructor, getters, and setters per project conventions.
}
```

Having `optionalNote == null` does not automatically tell you whether the generated CQL **omits the column**, binds `UNSET`, or binds `NULL`. Statement generation can vary across `insert`, `update`, `save`, repository queries, custom CQL, and across framework versions/configurations. Therefore, **test the actual behavior of the code path your application uses** rather than guessing from object state.

An example testing via Spring Data (assuming `CassandraTemplate` points to keyspace `lesson_testing` and schema exists):

```java
// Data seeded via CQL or a verified fixture.
UUID id = UUID.randomUUID();
cqlSession.execute(SimpleStatement.newInstance(
    "INSERT INTO lesson_testing.cell_probe " +
    "(id, value_text, optional_note) VALUES (?, ?, ?)",
    id, "anchor", "before"));

// Call the exact Spring Data API the service actually uses.
CellProbe entity = cassandraTemplate.selectOneById(id, CellProbe.class);
assertNotNull(entity);
assertEquals("before", entity.getOptionalNote());

// After executing an update through the system's repository/template:
// 1) Read directly via CQL to see how the actual cell changed.
// 2) Read back the entity to verify mapping results.
// 3) Compare against intended semantics: preserve (UNSET) or delete (NULL).
```

To prove a code path uses `UNSET`, seed an entity with an existing value, invoke the exact update operation, and verify the old data persists; if binding proof is needed, inspect statement/query execution via controlled test logging/driver hooks. For delete operations, assert the old value is no longer visible. These two checks uncover discrepancies between business expectations and mapping behavior that mocks cannot detect.

When using `@DataCassandraTest`, point the test context to **the same Cassandra Testcontainer** and create schema/keyspace before testing repositories. Using `@ServiceConnection` (on supported Spring Boot versions) or `@DynamicPropertySource` depends on your Boot/Testcontainers version; avoid accidentally pointing tests at a locally running dev Cassandra instance. A sound test verifies both **Spring Data** and **CQL** layers when asserting TTL or tombstone semantics.

## 7. Easily Missed Edge Cases

| Scenario | What to Check | Why It Matters |
| --- | --- | --- |
| Write a column with TTL, then update it again | Is the TTL replaced/refreshed after mutation as required? | Retries or `save()` can unintentionally extend lifetimes |
| Two columns with different TTLs | Expiration of the first column does not remove the second | Cassandra tracks TTL at the cell level |
| Column without TTL in the same row | `TTL(column)` returns `null`, value remains present | Avoid interpreting `null` TTL as "expired" |
| Write a timestamp lower than existing timestamp | Newly sent value does not beat existing value | Cassandra does not treat "last request" as authoritative |
| Write equal timestamps | Do not assert arrival order determines winner | Timestamp tie-breaking does not follow arrival order |
| Write `NULL` after column has data | Old data is no longer visible; do not assert physical cleanup | Tombstones and compaction have their own lifecycles |
| Write `UNSET` after column has data | Old data stays intact | Distinguishes skipped updates from deletions |
| Write `UNSET` to a key component | Driver/server throws an error instead of silently creating data | Use UNSET only in supported positions |
| Read via repository after TTL | Entity disappears or column becomes null depending on live cells | Mapper may return `Optional.empty()` or entity with `null` fields |
| Reactive repository and TTL tests | Assertions wait for real Cassandra changes; do not use virtual time to "fast-forward TTL" | `StepVerifier.withVirtualTime` controls Reactor schedulers, not Cassandra clocks |

Especially with **paging** and query-driven tables, TTL can cause live row counts across partitions to shrink mid-traversal. Paging tests should simulate expiring data to verify handling of empty/partial pages without confusing them with pagination errors. With varying **consistency levels**, single-node tests verify only basic logic; multi-replica tests are required to verify read/write behavior when nodes lag or desynchronize.

## 8. Avoiding Flaky Tests and Isolating Data

The tests above involve real time and infrastructure. These practices keep the suite dependable:

1. **Pin Cassandra version with Testcontainers:** avoid developer machines and CI running different server versions. To test across supported versions, run an intentional CI matrix.
2. **Create keyspace/tables in setup, give each test a unique UUID:** reduces collisions in parallel runs. Never share the same row across TTL, timestamp, and null tests.
3. **Configure bounded timeouts and polling:** give TTL tests enough headroom for schedulers and cluster latency. Never turn tests into infinite wait loops.
4. **Never substitute a fake JVM clock for Cassandra's clock:** fake clocks are great for service unit tests, but they do not advance TTL inside Cassandra.
5. **Test CQL first, mapping second:** when a repository assertion fails, you immediately know whether the root cause is CQL semantics or converter/mapper behavior.
6. **Eliminate test-order dependencies:** never require `@TestMethodOrder` so one test writes data for another; fixtures must create their own required state.
7. **Distinguish timeouts from unknown outcomes:** a timed-out write may still have been applied. If testing retries, reuse the same idempotency key and verify final state to avoid duplicate data.

### Example Test Suite Structure

```text
Unit
 └─ ServiceUpdatePolicyTest
     └─ Is null input interpreted as delete or ignore per business rules?

Integration — Cassandra Testcontainer
 ├─ CassandraCellSemanticsIT
 │   ├─ ttlCellExpiresWithoutAssertingExactCountdown
 │   ├─ higherWriteTimestampWinsEvenWhenSentFirst
 │   └─ unsetKeepsOldValueWhereasNullDeletesIt
 └─ SpringDataCellMappingIT
     ├─ repositoryReadAfterTtlExpiry
     ├─ templateUpdateNullBehavior
     └─ customQueryUnsetBehavior

Cluster/multi-node (separate suite)
 ├─ readAtConfiguredConsistencyAfterMutation
 └─ behaviorDuringReplicaFailureAndClockSkew
```

Test schedules should separate fast pull-request suites from multi-node infrastructure suites run on an appropriate CI cadence. Null/`UNSET` correctness should be checked through the system's real APIs, especially when upgrading Spring Data Cassandra or Java Driver versions.

## 9. Troubleshooting Flow When Tests Fail

```mermaid
flowchart TD
    A[TTL/timestamp/null/UNSET test fails] --> B{Does direct CQL give expected result?}
    B -- No --> C[Check schema, bind markers, TTL and timestamp, Cassandra version]
    B -- Yes --> D{Does Spring Data read/write right CQL and mapping?}
    D -- No --> E[Check entity mapping, template/repository methods, and statements]
    D -- Yes --> F{Does assertion depend on timing or ordering?}
    F -- Yes --> G[Switch to bounded polling, isolated test keys, and fixed timestamps]
    F -- No --> H[Check consistency, replicas, concurrent writes, and business rules]
```

Failures should be categorized specifically: `TTL` expired before inspection; `WRITETIME` is in microseconds while test compared against milliseconds; `UNSET` test failed to seed prior data; `null` cleared a column while leaving the row alive; or Spring Data omitted `null` properties under the current statement builder.

## 10. Self-Check Questions

1. Why does testing `TTL(column)` require a range check instead of asserting the exact number of seconds written?
2. After `UPDATE value_text ... USING TTL`, why can `optional_note` outlive `value_text`?
3. Does a mutation sent later with a lower write timestamp overwrite an earlier mutation? Why?
4. How does the value returned by `WRITETIME(column)` differ from an entity's `updatedAt` property?
5. If a column starts as `null`, why will a test comparing `setToNull` against `unset` fail to catch bugs?
6. When saving an entity with `optionalNote == null`, what must you verify before concluding Cassandra received a tombstone?
7. Why cannot a test using `StepVerifier.withVirtualTime` advance TTL expiration inside Cassandra?
8. What does a single-node Testcontainers test prove, and what extra tests are needed if the application runs multiple replicas or datacenters?

**Key takeaway:** Cassandra tests must assert **cell state after mutation**, not merely Spring Data method return values. For TTL, verify lifetime with bounded polling; for timestamps, check `WRITETIME` in microseconds; for `null` and `UNSET`, always start from a non-`null` initial value to prove whether the operation **deletes** or **preserves** data.
