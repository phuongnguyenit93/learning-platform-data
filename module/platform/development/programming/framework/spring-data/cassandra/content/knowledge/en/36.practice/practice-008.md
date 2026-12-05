# Testing `@Version` Against Already-Updated Data

In **SPRING_DATA_CASSANDRA**, we access Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL queries. Cassandra prioritizes scalability by partition key and per-operation configurable consistency; consequently, a **read -> modify object -> write back** code flow can suffer lost updates when two requests edit the same row concurrently.

This practice belongs to the **Practice** chapter and asks you to build an entity with `@Version`, save it via Spring Data Cassandra, fetch **two independent reads of the same record**, let one update succeed, and prove the other is rejected as stale (*stale entity*). You will then inspect the state stored in Cassandra, retry the update properly, and explore the limits of optimistic locking in a distributed database.

> **Expected outcome:** The test must prove all three conditions: an actual version conflict occurred, the stale write was rejected, and the newly written data was not overwritten. Merely asserting an exception without re-reading persisted data is insufficient.

## 1. Learning Objectives and Deliverables

Upon completion, you will be able to:

1. Distinguish **optimistic locking** from exclusive locks, ACID transactions, and Cassandra consistency levels.
2. Map `@Version` to a numeric column in a Cassandra table; understand the `null -> 0 -> 1 -> 2` lifecycle of a `Long` version.
3. Write integration tests using `@DataCassandraTest`, real Cassandra via Testcontainers, repositories, and `CassandraTemplate`.
4. Intentionally create stale data via **two reads before any update**, avoiding reliance on accidental thread race timing.
5. Catch `OptimisticLockingFailureException` when a write carrying an outdated version is rejected.
6. Re-read the record to verify correctness; perform the subsequent update by **reloading and reapplying the business rule**.
7. Identify write paths that bypass `@Version`, retry implications, and LWT overhead in distributed environments.

### Practice Deliverables

| Component | Role | Completion Criteria |
| --- | --- | --- |
| `stock_by_sku` | Cassandra table with `version bigint` column. | Schema builds cleanly with a clear partition key. |
| `StockItem` | Entity with `@Table`, `@PrimaryKey`, and `@Version`. | Proper mapping; Spring reads/writes version. |
| `StockRepository` | Repository operating on one entity by SKU. | `save`/`findById` work against test Cassandra. |
| `StockOptimisticLockingTest` | Integration test suite reproducing stale writes. | Includes both exception assertions and persisted-data assertions. |
| Results notes | Explains why the stale write failed. | Distinguishes version conflict, timeout, stale read, and retry. |

No controllers, Kafka, or full system startup are needed. The direct goal here is **single-row Cassandra save semantics through Spring Data**.

## 2. Context: Two Editors Modifying Inventory Simultaneously

Suppose each SKU has one row in `stock_by_sku`. Two staff members, A and B, open the stock edit screen when quantity is 10:

```text
T0  Cassandra: SKU-01, available = 10, version = 0
T1  A reads:   available = 10, version = 0
T2  B reads:   available = 10, version = 0
T3  A saves:   available = 8,  version = 1  -> succeeds
T4  B saves:   available = 6,  version = 0  -> MUST fail
T5  Cassandra still holds: available = 8, version = 1
```

If B performs a blind unconditional `UPDATE` without checking version, 6 can overwrite A's result. This is the **lost update** problem.

Spring Data Cassandra supports **optimistic locking** via `org.springframework.data.annotation.Version`. As documented by Spring Data Cassandra:

- When creating a new entity, the write path is guarded by a conditional operation equivalent to `INSERT ... IF NOT EXISTS`.
- When updating, the operation checks that **the stored version equals the version carried by the entity**; if it wins, the version increments.
- When deleting by a versioned entity, the delete also checks the version condition.
- If the condition no longer holds, Spring Data throws `OptimisticLockingFailureException`.
- The mechanism uses Cassandra **lightweight transactions (LWT)**, incurring extra replica coordination round-trips compared to unconditional writes.
- Guarantees are documented for **single-entity operations**, not as multi-entity optimistic locking across batches.

```mermaid
sequenceDiagram
    participant A as Staff A
    participant B as Staff B
    participant C as Spring Data Cassandra
    participant DB as Cassandra

    A->>C: findById(SKU-01)
    C->>DB: SELECT
    DB-->>A: available=10, version=0
    B->>C: findById(SKU-01)
    C->>DB: SELECT
    DB-->>B: available=10, version=0
    A->>C: save(available=8, version=0)
    C->>DB: UPDATE ... IF version=0
    DB-->>C: applied=true
    C-->>A: success, version=1
    B->>C: save(available=6, version=0)
    C->>DB: UPDATE ... IF version=0
    DB-->>C: applied=false
    C-->>B: OptimisticLockingFailureException
    Note over DB: available=8, version=1 remains intact
```

Key point: **you do not need two threads running truly in parallel** to prove lost-update protection. Keeping two objects holding the old version loaded before any update, then saving sequentially, reliably reproduces a deterministic conflict.

## 3. Lab Environment

The detailed examples target:

- Java 17 or later.
- Spring Boot **3.5.x** with Spring Data Cassandra from its matching BOM.
- JUnit Jupiter, AssertJ, Testcontainers (**1.x** branch managed by Boot 3.5's BOM).
- Apache Cassandra 4.1 in a container dedicated to testing.
- Docker capable of running Testcontainers.

This is an illustrative version set to keep imports consistent. With Spring Boot **4.x**, the `@DataCassandraTest` package and test-slice dependencies differ from Boot 3.x; Testcontainers 2.x also changes certain artifacts/packages. Pick one compatible dependency set instead of mixing imports across major versions.

### 3.1. Gradle Dependencies

Example `build.gradle` when the project already configures the Spring Boot plugin and dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:cassandra'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Do not pin standalone versions for the Java Driver, Spring Data, or Testcontainers if your project BOM manages them. Consistent dependency versions avoid issues unrelated to `@Version`.

### 3.2. Illustrative Directory Layout

```text
src/
  main/
    java/com/example/stock/
      StockApplication.java
      StockItem.java
      StockRepository.java
  test/
    java/com/example/stock/
      StockOptimisticLockingTest.java
    resources/
      cql/
        stock-schema.cql
```

Place tests in the same package or under the package hierarchy of `@SpringBootApplication` so Spring Boot finds the bootstrap configuration. `@DataCassandraTest` loads only Cassandra-slice components; it does not load regular services/controllers by default.

**Do not substitute H2 for Cassandra:** the `@DataCassandraTest` slice still requires a reachable Cassandra instance. LWT semantics, partition keys, and CQL data types cannot be proved using a relational database emulator.

## 4. Step 1 — Create the Keyspace and Table with a Version Column

Create `src/test/resources/cql/stock-schema.cql`:

```sql
CREATE KEYSPACE IF NOT EXISTS stock_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS stock_lab.stock_by_sku (
    sku       text PRIMARY KEY,
    available int,
    note      text,
    version   bigint
);
```

In this table:

- `sku` is both the primary key and **partition key**; each SKU identifies a unique row.
- `available` holds the inventory count for the domain problem.
- `note` helps distinguish editors and supports asserting that the newer record was not overwritten.
- `version bigint` stores the version Spring Data uses for optimistic locking. This is a **domain/entity-mapping value**, not a Cassandra-generated write timestamp.

`SimpleStrategy` with RF=1 is only for running single-node Cassandra in a container. Multi-datacenter production must evaluate `NetworkTopologyStrategy`, RF, consistency levels, and fault tolerance. Never copy lab RF numbers into production configuration.

### Why Does the Test Create the Schema Explicitly?

`@Table` or `@Version` annotations in Java are **not a guarantee** that Cassandra already has the keyspace and table. To prevent tests from passing/failing due to leftover local data, create the schema before Spring Data runs queries. Testcontainers executes the init script and supplies connection details to Spring Boot.

Schemas can be managed via another migration tool, but tests must know the exact live schema being used.

## 5. Step 2 — Create the `StockItem` Entity

Create `src/main/java/com/example/stock/StockItem.java`:

```java
package com.example.stock;

import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("stock_by_sku")
public class StockItem {

    @PrimaryKey
    private String sku;

    private int available;

    private String note;

    @Version
    private Long version;

    public StockItem() {
        // Constructor used by Spring Data entity materialization.
    }

    public StockItem(String sku, int available, String note) {
        this.sku = sku;
        this.available = available;
        this.note = note;
        // version = null so Spring Data detects a new entity.
    }

    public String getSku() {
        return sku;
    }

    public int getAvailable() {
        return available;
    }

    public void setAvailable(int available) {
        this.available = available;
    }

    public String getNote() {
        return note;
    }

    public void setNote(String note) {
        this.note = note;
    }

    public Long getVersion() {
        return version;
    }
}
```

Details easily overlooked:

1. **Correct import:** `@Version` here is `org.springframework.data.annotation.Version`; do not confuse it with another library's version annotation.
2. Use `Long` (the wrapper type) so a **new** entity's version is `null`. Spring Data uses the version field in its new-entity detection strategy.
3. After the initial insert, Spring Data sets version to **0**. After one successful update, version increments to **1**.
4. The lab omits a setter for `version`. Business code should not mutate version directly; Spring Data manages it when persisting through supported APIs.
5. The Cassandra column must match the type, e.g., `bigint` corresponding to `Long`.
6. The entire demo uses a single partition key `sku`. In real applications, composite partition keys require `@PrimaryKeyClass`/`@PrimaryKeyColumn` mapping matching the design.

**Important note on entity state:** with `Long`, `null` signals a new entity; an entity loaded from Cassandra with version 0 is an existing entity. With primitive `long`, 0-value detection semantics can behave differently due to the lack of `null`; this practice uses the wrapper to avoid confusing insert vs. update phases.

## 6. Step 3 — Create the Repository

Create `src/main/java/com/example/stock/StockRepository.java`:

```java
package com.example.stock;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface StockRepository
        extends CassandraRepository<StockItem, String> {
}
```

`StockRepository` exposes:

- `save(entity)`: writes using Spring Data's mapping and version handling.
- `findById(sku)`: reads one entity from the partition identified by SKU.
- `delete(entity)`: when invoked through an API supporting entity version checks, applies optimistic locking per Spring Data's mechanism.

The lab uses `save` and `findById` for maximum clarity. `deleteById` takes only the key and has no object version to compare; never assume every delete path behaves like a versioned entity delete.

## 7. Step 4 — Create an Integration Test Against Real Cassandra

Create `src/test/java/com/example/stock/StockOptimisticLockingTest.java`. The code below targets the Spring Boot 3.5 and Testcontainers 1.x dependencies listed earlier.

```java
package com.example.stock;

import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.cassandra.DataCassandraTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@DataCassandraTest(properties = "spring.cassandra.keyspace-name=stock_lab")
class StockOptimisticLockingTest {

    @Container
    @ServiceConnection
    static final CassandraContainer<?> cassandra =
            new CassandraContainer<>("cassandra:4.1")
                    .withInitScript("cql/stock-schema.cql");

    @Autowired
    StockRepository repository;

    @Autowired
    CassandraTemplate template;

    @Autowired
    CqlSession session;

    @BeforeEach
    void cleanTable() {
        // Use only on a dedicated test cluster/keyspace.
        // Do not run concurrently with other tests sharing this table.
        session.execute("TRUNCATE stock_lab.stock_by_sku");
    }

    @Test
    void firstInsertStartsAtVersionZero() {
        StockItem created =
                repository.save(new StockItem("SKU-01", 10, "initial"));

        StockItem persisted =
                repository.findById("SKU-01").orElseThrow();

        assertThat(created.getVersion()).isEqualTo(0L);
        assertThat(persisted.getVersion()).isEqualTo(0L);
        assertThat(persisted.getAvailable()).isEqualTo(10);
    }

    @Test
    void rejectsStaleEntityAfterAnotherUpdate() {
        repository.save(new StockItem("SKU-02", 10, "initial"));

        // Two independent objects: both observe version 0.
        StockItem editorA = repository.findById("SKU-02").orElseThrow();
        StockItem editorB = repository.findById("SKU-02").orElseThrow();

        assertThat(editorA).isNotSameAs(editorB);
        assertThat(editorA.getVersion()).isEqualTo(0L);
        assertThat(editorB.getVersion()).isEqualTo(0L);

        // A writes first; Cassandra transitions version 0 to 1.
        editorA.setAvailable(8);
        editorA.setNote("editor A");
        StockItem savedA = repository.save(editorA);

        assertThat(savedA.getVersion()).isEqualTo(1L);

        // B still holds version 0 and attempts to overwrite A's new value.
        editorB.setAvailable(6);
        editorB.setNote("editor B - stale");

        assertThatThrownBy(() -> repository.save(editorB))
                .isInstanceOf(OptimisticLockingFailureException.class);

        // Rejection means A's written data remains intact.
        StockItem persisted =
                repository.findById("SKU-02").orElseThrow();

        assertThat(persisted.getAvailable()).isEqualTo(8);
        assertThat(persisted.getNote()).isEqualTo("editor A");
        assertThat(persisted.getVersion()).isEqualTo(1L);
    }

    @Test
    void reloadsThenReappliesTheBusinessChange() {
        repository.save(new StockItem("SKU-03", 10, "initial"));

        StockItem editorA = repository.findById("SKU-03").orElseThrow();
        StockItem editorB = repository.findById("SKU-03").orElseThrow();

        editorA.setAvailable(8);
        repository.save(editorA);  // Version 0 -> 1.

        editorB.setAvailable(7);
        assertThatThrownBy(() -> repository.save(editorB))
                .isInstanceOf(OptimisticLockingFailureException.class);

        // B reloads data after A's write.
        StockItem latest = repository.findById("SKU-03").orElseThrow();

        // For example, B wants to decrement by 1 more unit (instead of forcing absolute 7).
        assertThat(latest.getAvailable()).isGreaterThanOrEqualTo(1);
        latest.setAvailable(latest.getAvailable() - 1);
        latest.setNote("editor B after reload");
        StockItem retried = repository.save(latest);

        assertThat(retried.getAvailable()).isEqualTo(7);
        assertThat(retried.getVersion()).isEqualTo(2L);

        StockItem persisted = repository.findById("SKU-03").orElseThrow();
        assertThat(persisted.getAvailable()).isEqualTo(7);
        assertThat(persisted.getVersion()).isEqualTo(2L);
    }

    @Test
    void templateAlsoRejectsStaleData() {
        template.insert(new StockItem("SKU-04", 10, "initial"));

        StockItem editorA =
                template.selectOneById("SKU-04", StockItem.class);
        StockItem editorB =
                template.selectOneById("SKU-04", StockItem.class);

        assertThat(editorA).isNotNull();
        assertThat(editorB).isNotNull();

        editorA.setAvailable(9);
        template.save(editorA);

        editorB.setAvailable(5);
        assertThatThrownBy(() -> template.save(editorB))
                .isInstanceOf(OptimisticLockingFailureException.class);

        StockItem persisted =
                template.selectOneById("SKU-04", StockItem.class);

        assertThat(persisted).isNotNull();
        assertThat(persisted.getAvailable()).isEqualTo(9);
        assertThat(persisted.getVersion()).isEqualTo(1L);
    }
}
```

### Why Use `@DataCassandraTest`?

This test slice initializes Spring Data Cassandra components such as entity mapping, repositories, `CassandraTemplate`, and the connection infrastructure. Regular controllers/services are not scanned by default. We still execute **CQL against real Cassandra**, since only that environment verifies LWT behavior.

In this example:

- `@Container` and `@Testcontainers` manage the Cassandra container lifecycle for the test class.
- `@ServiceConnection` provides container connection details to Spring Boot without assuming Cassandra runs on host port `9042`.
- `withInitScript` creates the keyspace/table before tests use them.
- `spring.cassandra.keyspace-name=stock_lab` selects the session's default keyspace.
- `@BeforeEach` clears test data so every test starts from a repeatable state.

**Isolation warning:** `TRUNCATE` mutates the connected keyspace for real. Use it only in a dedicated test environment; never run tests sharing a table in parallel while truncating one another. `@DataCassandraTest` also does not provide `@DataJpaTest`-style transaction rollbacks to reset data between tests.

### Why Are These Tests Deterministic?

The sequence is strictly controlled:

1. Insert a new row at version 0.
2. Read **two separate objects** before anyone updates.
3. Save object A, advancing the version in Cassandra to 1.
4. Save object B still carrying version 0.
5. Assert B throws `OptimisticLockingFailureException`.
6. Re-read state to ensure the stale write did not lose A's data.

No scheduler luck is needed. Assigning `StockItem editorB = editorA` from a single object points both variables to the same instance and fails to reproduce two stale snapshots.

## 8. Step 5 — Run the Tests and Read the Results

In a project with Gradle wrapper, run the exact test class:

```bash
./gradlew test --tests "com.example.stock.StockOptimisticLockingTest"
```

On Windows PowerShell you can run:

```powershell
.\gradlew.bat test --tests "com.example.stock.StockOptimisticLockingTest"
```

Example expected output once container and schema initialize cleanly:

```text
StockOptimisticLockingTest
  firstInsertStartsAtVersionZero()           PASSED
  rejectsStaleEntityAfterAnotherUpdate()    PASSED
  reloadsThenReappliesTheBusinessChange()   PASSED
  templateAlsoRejectsStaleData()            PASSED

BUILD SUCCESSFUL
```

This is the **expected output**, not the log of an execution run inside this documentation. Your environment requires Docker/Testcontainers, compatible dependencies, image pull access, and enough resources to start Cassandra.

### How to Read Version Values

| Moment | `available` | Version in Cassandra | Behavior |
| --- | ---: | ---: | --- |
| Before insert | Row absent | Row absent | Entity has `Long version = null`. |
| After insert | 10 | 0 | `IF NOT EXISTS` applied. |
| Both editors read | 10 | 0 | Both A and B hold version 0 in memory. |
| A saves | 8 | 1 | Matched version 0, update succeeded. |
| B saves stale copy | Wants to write 6 | Still 1 | B's version 0 no longer matches; throws exception. |
| B reloads and decrements 1 | 7 | 2 | Reapplies logic to new value; update succeeds. |

When testing optimistic locking, more important than memorizing 0 and 1 is **comparing the object's version at read time against the row's version at write time**.

## 9. Understanding the CQL Behind `@Version`

Spring Data Cassandra relies on LWT to enforce version conditions. Conceptually, for row `SKU-02` at version 0, the logical update corresponds to:

```sql
UPDATE stock_by_sku
SET available = 8,
    note = 'editor A',
    version = 1
WHERE sku = 'SKU-02'
IF version = 0;
```

Cassandra reports the condition outcome via the `[applied]` flag:

```text
[applied]
---------
true
```

If editor B sends the same condition `IF version = 0` when the actual version is already 1:

```sql
UPDATE stock_by_sku
SET available = 6,
    note = 'editor B',
    version = 1
WHERE sku = 'SKU-02'
IF version = 0;
```

The condition returns `[applied] = false`. Spring Data translates the failed version match into `OptimisticLockingFailureException`.

These CQL statements illustrate **semantics**, not the exact query string every Spring Data version emits. Column order, bind markers, execution options, and exact CQL vary by version. To inspect the actual emitted statements, use controlled Java driver and Cassandra logging/tracing.

### How Does `@Version` Differ from Consistency Levels?

| Mechanism | What Question Does It Answer? | Example |
| --- | --- | --- |
| `@Version` + LWT | "Does the stored version still match to allow this update?" | B writes version 0 after A wrote version 1 -> B is rejected. |
| `LOCAL_QUORUM` | "How many replicas in the local datacenter must acknowledge this operation?" | With RF=3 in one DC, local quorum requires 2 replicas. |
| `LOCAL_SERIAL` / `SERIAL` | "What serial consistency scope is used for LWT consensus?" | Chosen by topology and conditional operation requirements. |
| Partition key | "How is the row and its owning replicas determined?" | `sku` is the partition key. |
| `@Transactional` | "Which transactional resources does Spring's transaction manager coordinate?" | Does not automatically create ACID rollbacks across multi-partition CQL. |

Even when reading and writing at quorum, two clients can still both read version 0. **Quorum does not perform compare-and-set**; LWT checks the update condition at write time.

LWT adds coordination round-trips and consensus overhead, so latency/throughput must be measured. Do not slap `@Version` onto every entity just because "versioning feels safer"; apply it when a **business invariant** needs lost-update protection and LWT cost is acceptable.

## 10. Step 6 — Deliberate Failure Experiments

These side exercises show what causes tests to stop protecting data.

### 10.1. Remove `@Version`

In a copy of the lab, remove `@Version` and re-run the stale update test. When two requests perform regular writes to the same row, **Spring Data no longer emits a version check condition from that annotation**. The last write can overwrite under Cassandra timestamp semantics, and the exception assertion fails.

Do not modify your working code without keeping the original state. The goal is observing the contrast between **conditional writes** and **unconditional writes**.

### 10.2. Keep Only One Object in Memory

Replace the two `findById` calls with:

```java
StockItem editorA = repository.findById("SKU-02").orElseThrow();
StockItem editorB = editorA; // Same object reference.
```

You no longer have two independent snapshots of the row. Mutating A simultaneously mutates what B sees in memory, yielding a test that fails to simulate real contention.

### 10.3. Retry Saving the Stale Object Without Reloading

After catching `OptimisticLockingFailureException`, calling `repository.save(editorB)` again with the stale version continues to fail. **Retrying a stale object does not fix stale state.** You must read the latest version and reapply the business rule against the fresh state.

### 10.4. Modify Data via CQL Bypassing `@Version`

For example, after loading an entity, another component runs:

```sql
UPDATE stock_by_sku
SET available = 100
WHERE sku = 'SKU-02';
```

This statement **does not** check or increment the `version` column. If Cassandra's version still matches the entity already loaded in memory, a subsequent `repository.save(entity)` can **overwrite the direct CQL change** without reporting a version conflict.

Lesson learned: all write paths sharing **the same invariant** must agree on the version/CAS protocol. An `@Version` entity cannot stop writers that bypass the version column, such as batch jobs, CQL scripts, direct driver DAOs, or services using a different mapper.

### 10.5. Manually Override Version

Do not do this:

```java
// Breaks the optimistic locking contract:
StockItem latest = repository.findById("SKU-02").orElseThrow();
// ... manually setting latest.version = 999 via reflection or setter ...
repository.save(latest);
```

Version is concurrency-control metadata. Manually mutating version to force a write through defeats `@Version`. To resolve conflicts, **reload the entity and recompute the change**, or notify the caller to decide.

## 11. Extension — Two Threads Genuinely Racing

The sequential test in section 7 suffices to verify stale updates. To observe real concurrency, spin up two workers and use a `CountDownLatch` to ensure **both read version 0 before either writes**.

Example additional test method in the same class (requires importing `Callable`, `CountDownLatch`, `ExecutorService`, `Executors`, `Future`, `TimeUnit`, `List`):

```java
@Test
void twoThreadsAllowOnlyOneWriterFromTheSameVersion() throws Exception {
    repository.save(new StockItem("SKU-05", 10, "initial"));

    CountDownLatch bothLoaded = new CountDownLatch(2);
    CountDownLatch releaseWrites = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    try {
        java.util.concurrent.Callable<String> update = () -> {
            StockItem current =
                    repository.findById("SKU-05").orElseThrow();

            bothLoaded.countDown();
            if (!releaseWrites.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timed out at test barrier");
            }

            current.setAvailable(current.getAvailable() - 1);
            try {
                repository.save(current);
                return "SAVED";
            } catch (OptimisticLockingFailureException ex) {
                return "CONFLICT";
            }
        };

        Future<String> first = pool.submit(update);
        Future<String> second = pool.submit(update);

        assertThat(bothLoaded.await(10, TimeUnit.SECONDS)).isTrue();
        releaseWrites.countDown();

        assertThat(java.util.List.of(
                first.get(20, TimeUnit.SECONDS),
                second.get(20, TimeUnit.SECONDS)))
                .containsExactlyInAnyOrder("SAVED", "CONFLICT");

        StockItem persisted =
                repository.findById("SKU-05").orElseThrow();
        assertThat(persisted.getAvailable()).isEqualTo(9);
        assertThat(persisted.getVersion()).isEqualTo(1L);
    } finally {
        releaseWrites.countDown();
        pool.shutdownNow();
    }
}
```

Here both workers share Spring-managed repository/session beans; the barrier only coordinates **read-before-write** ordering. This verifies one invariant: **two updates starting from the same version cannot both win** when the cluster and LWT are properly configured.

A race test without a barrier can accidentally serialize both threads: worker B reads after A already wrote, so both succeed and version increments sequentially. That is not an optimistic locking bug—it just means the test failed to force contention on the same snapshot.

This extension can take longer if the container is resource-constrained. Use reasonable timeouts and log anonymized inputs when investigating failures.

## 12. Error Handling at the Service and API Layer

A real system needs predictable behavior when two users edit the same record:

| Situation | Detection | Appropriate Response |
| --- | --- | --- |
| Outdated version changed concurrently | `OptimisticLockingFailureException` | Return conflict (e.g., HTTP 409) or allow controlled reload and reapply. |
| Current data still satisfies business rules on reload | Fresh read yields valid version | Bounded retry using new version; record contention metric. |
| Fresh data violates invariant | E.g., remaining stock is 0 but decrement 1 requested | Reject per business rules; never force version to write. |
| Cassandra write timeout | Unknown whether mutation applied | Check status via operation ID; never assume "total failure." |
| LWT fails because nodes/serial consistency unavailable | Driver returns timeout/unavailable | Treat as infra failure; log/metric and apply policy-bounded retries. |
| Constant conflicts | Many writers hitting the same partition/key | Limit concurrency; reconsider data model and coordination strategy. |

### 12.1. Do Not Blindly Auto-Retry Every Case

In the stock example, "set `available = 7`" differs from "decrement `available` by 1." On conflict, reloading and overwriting with 7 can clobber the other editor's intent. For decrement-by-1, reloading and subtracting 1 must **re-check available stock bounds**. If the action triggers payment/checkout, retries must carry an **idempotency key** so side effects do not execute twice.

Conceptual service pattern:

```java
public StockItem decreaseOnce(String sku, int units) {
    if (units <= 0) {
        throw new IllegalArgumentException("units must be positive");
    }

    for (int attempt = 0; attempt < 3; attempt++) {
        StockItem latest = repository.findById(sku).orElseThrow();

        if (latest.getAvailable() < units) {
            throw new IllegalStateException("Not enough stock");
        }

        latest.setAvailable(latest.getAvailable() - units);

        try {
            return repository.save(latest);
        } catch (OptimisticLockingFailureException conflict) {
            if (attempt == 2) {
                throw conflict;
            }
            // Next attempt reloads version and re-checks inventory.
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

This is a **retry pattern strictly for confirmed version conflicts**, not a complete checkout inventory deduction function. If a client retries the same request after a timeout, a prior deduction might have already succeeded. To enforce **exactly-once effect per operation**, the system also needs business-level idempotency, such as a durable ledger/operation ID and proper coordination protocol.

### 12.2. Distinguishing Optimistic Locks from Transactions

`@Version` guards a single entity's state on write. It does not make the following actions an atomic transaction:

```text
Update stock_by_sku(SKU-01)        -- LWT on one row
Write order_by_id(Order-123)       -- different partition
Publish Kafka event                -- external system
Call payment gateway               -- external system
```

If the inventory update succeeds and the order write fails, Spring Data Cassandra will not automatically roll back the committed LWT just by adding `@Transactional`. Multi-step workflows need a state machine/saga, a designated source of truth, explicit write preconditions, and reconciliation.

## 13. Technical Limits of `@Version`

### 13.1. Only Protects Write Paths That Actually Check Version

The annotation only takes effect when the persistence API executes a version-conditioned operation. Hand-written CQL `UPDATE ...`, raw driver statements, and some custom queries can **bypass** the version column. When writing `@Query` updates or custom batch jobs, inspect the actual executed CQL; never assume an annotated entity makes every CQL statement safe.

### 13.2. Single-Entity Scope and Batches

Spring Data Cassandra documentation notes optimistic locking is supported for **single-entity operations**, not batch operations. If you must write across multiple tables for query patterns, design corresponding data-consistency safeguards (source of truth, scoped outbox/events, idempotency, and reconciliation).

Never bundle a group of `@Version` entities into a CQL batch expecting the framework to check/roll back all of them atomically like a SQL transaction.

### 13.3. Distinguishing Conflicts from Transient Errors

- **Conflict:** Cassandra returns an unmet condition; Spring Data may throw `OptimisticLockingFailureException`. The application should reload or inform the user.
- **Timeout/unavailable:** never immediately conclude the update did not apply. It may have succeeded while the response was lost.
- **Stale read:** an unconverged replica under your chosen consistency level can yield unexpected reads; align CL and LWT with topology.
- **Hot partition:** heavy contention on a single SKU causes LWT latency and retry spikes; performance tuning requires real load testing, not just green unit tests.

### 13.4. Deleting and Recreating Rows

When a versioned entity is deleted via an API supporting version checks, conditional deletes can prevent stale deletions. However, `deleteById` or raw `DELETE` statements may specify only the key without the version. Furthermore, if a row is deleted and recreated under the same SKU, version resets to a new lifecycle. If business logic must prevent a stale request from affecting a newly recreated resource, an incrementing version per lifecycle may not suffice: use a generation ID, operation ID, or explicit lifetime invariant.

### 13.5. TTL and Tombstones

Cassandra uses TTLs and tombstones; applying TTLs to data/version columns without lifecycle design can break version comparisons or leave rows in unexpected states. Do not rely on version TTL as a "cleanup mechanism" while stale writers or retries still exist. When combining deletes and recreation, account for retry windows, anti-entropy repair, and primary key lifecycle.

## 14. Common Test Failures and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for repository | Test outside component scan package or missing dependency. | Verify test package location, `@DataCassandraTest`, and repository interface. |
| `Keyspace ... does not exist` | Init script did not run or keyspace name differs. | Check `withInitScript`, `spring.cassandra.keyspace-name`, and CQL DDL. |
| `unconfigured table stock_by_sku` | Table not created or entity uses wrong keyspace. | Inspect schema via CQL, `@Table`, and session keyspace. |
| Insert does not yield version 0 | Incorrect entity mapping/type or new-entity detection. | Check `@Version Long`, `bigint` column, and insert/save calls. |
| Stale test does not throw exception | Both variables reference same object; B read after A; or write bypassed version. | Ensure two reads occur before A updates and use version-aware Spring Data APIs. |
| Exception on very first insert | Row already exists or schema/new-entity detection mismatch. | Clean test table properly and ensure initial version is `null`. |
| Conflict fires, but post-test value is wrong | Concurrent writer, shared table across tests, or blind raw CQL. | Isolate keyspace/keys, disable parallel table sharing, audit write paths. |
| Passes alone, fails in suite | Shared-table `TRUNCATE`, container/context lifecycle, or fixture bleed. | Use unique SKUs with key-based cleanup, or run sequentially. |
| Testcontainers fails to start | Insufficient Docker resources/unavailable or image pull issue. | Check Docker, Testcontainers, and Cassandra startup logs. |
| `@DataCassandraTest` import errors after upgrade | Package/module reorganization between Boot 3.x and 4.x. | Check dependency docs and imports for your exact Boot major version. |
| Production API slower after enabling `@Version` | LWT overhead or hot partition contention. | Measure p95/p99, contention rate, and serial consistency on realistic topology. |

**Note:** if removing an assertion still lets a test pass, the test is not proving data protection. The minimum test must assert **the persisted post-conflict value**.

## 15. Comparison Experiment With and Without Version

To understand the trade-off, run a small comparison in your test environment:

| Criterion | Without `@Version` | With `@Version` |
| --- | --- | --- |
| Write path | Typically unconditional CQL mutation. | LWT, checks version before updating. |
| Two writers holding stale reads | Risk of lost updates. | One writer must handle conflict when both write from the same version. |
| Exception on stale write | No version-check guarantee. | `OptimisticLockingFailureException` per Spring Data semantics. |
| Replica coordination round-trips | Lower for normal writes. | LWT generally requires extra coordination rounds. |
| Best suited for | Independent data, intentional overwrites, or external conflict handling. | Single entities needing invariant protection against concurrent edits. |
| Boundaries | Does not prevent data-losing overwrites. | Does not protect multiple partitions or side effects outside Cassandra. |

Do not conclude optimistic locking is universally "faster" or "better." Measurement must separate **correctness** from **cost**. On an extremely hot SKU where every update hits the same row, LWT failure rates climb; you may need to redesign the write model, add queuing/serialization, or adopt a specialized storage pattern.

### Metrics Worth Tracking

- `optimistic_lock_conflicts_total` (application-defined metric): count of conflict events handled.
- p50/p95/p99 latency of versioned `save` vs. regular writes.
- Rates of timeouts, unavailable errors, retries, and in-flight requests.
- Average retries per operation and retry-exhaustion rate.
- Load distribution across SKUs/partition keys to spot hot keys.
- Count of operations reconciled after timeouts or multi-step failures.

Avoid logging sensitive keys or putting unbounded-cardinality SKU/ID values into metric labels. Aggregate by query shape, error class, and workload tier instead.

## 16. Self-Assessment Checklist

Before marking this practice complete, confirm:

- [ ] Created keyspace/table with primary key `sku` and column `version bigint`.
- [ ] Entity uses `org.springframework.data.annotation.Version` and `Long version` initialized to `null`.
- [ ] Tests run against real Cassandra rather than mocking the entire repository.
- [ ] Two editors are **two independent object instances** both reading version 0.
- [ ] A updates successfully and version increments to 1.
- [ ] B's stale write is rejected with `OptimisticLockingFailureException`.
- [ ] Re-reading Cassandra confirms A's value remains intact, unoverwritten by B.
- [ ] On retry, B **reloads** and reapplies business logic to the latest data.
- [ ] Understand how retrying after a timeout differs from retrying after an optimistic conflict.
- [ ] Understand `@Version` protects single-entity operations via Spring Data, not arbitrary CQL, batches, or external systems.
- [ ] Can explain LWT overhead and contention effects on p99 latency.
- [ ] Tests are isolated via dedicated keyspaces/fixtures rather than relying on `@Transactional` rollbacks.

### Self-Check Questions

1. Why do we need **two `findById` calls before updating**, instead of fetching one object and assigning it to two variables?
2. What is the version value when an entity is new, after its first insert, and after its first successful update?
3. Why does `OptimisticLockingFailureException` indicate a version mismatch rather than all Cassandra timeout failures?
4. How does LWT differ from increasing read/write consistency levels?
5. If B wants to "decrement 1 more unit" after A already decremented 2 units, how should B handle the conflict?
6. Why can a CQL `UPDATE` script that ignores `version` invalidate `@Version` protection?
7. Can `@Version` make updates to both `stock_by_sku` and `orders_by_id` transactional together?
8. Why doesn't `@DataCassandraTest` automatically roll back data between tests?
9. Which test detects two writers genuinely trying to update concurrently from the same version?
10. Which metrics help decide whether optimistic locking fits a SKU receiving thousands of updates per second?

### References

- [Spring Data Cassandra — Persisting Entities: Optimistic Locking](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — Core Concepts: Entity State Detection](https://docs.spring.io/spring-data/cassandra/reference/repositories/core-concepts.html)
- [Spring Boot 3.5 — Auto-configured Data Cassandra Tests](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [Spring Boot 3.5 — Testcontainers / Service Connections](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html)

**Key takeaway:** a `@Version` test succeeds when you prove a stale read **cannot overwrite** a newer version in Cassandra. Spring Data Cassandra uses LWT for single-entity optimistic locking; applications must account for its cost, reload data on conflict, and design retries and side effects around business contracts. Testing against real Cassandra with two independent reads and persisted-state assertions is the concise, reliable way to verify this behavior.
