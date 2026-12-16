# Avoiding False Positives from Unflushed, Uncommitted, or Unreloaded Data

An integration test that creates an order using Spring Data JPA, calls `repository.save(order)`, and checks that `order.getStatus()` equals `PAID` can pass even though the database **never received an SQL UPDATE**, the transaction **never committed**, or the checked state is merely an entity sitting in Hibernate's memory. A green result here is a **false positive**: the assertion passes against an intermediate state layer yet fails to prove the persistence behavior the test claims to guard.

In applications spanning APIs, services, databases, and messaging, three questions must be separated:

1. **Has it flushed?** Have pending changes in the persistence context been synchronized into SQL statements sent to the database?
2. **Has it committed?** Did the database transaction containing those changes complete successfully so results become visible under the isolation level?
3. **Was data reloaded properly?** Did the assertion truly read state from the database, or merely retrieve an object already sitting in the JPA first-level cache?

This lesson belongs to the **Transactions** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, aimed at designing integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies. The examples use JUnit Jupiter, Spring TestContext, Spring Data JPA, Testcontainers, fixtures, and transaction control to build reliable CI tests.

**Learning goal:** distinguish `persist/save`, `flush`, `commit`, and `clear/refresh/reload`; write assertions observing the right boundary; recognize bugs masked by test `@Transactional`; and test post-commit side effects such as outbox events or async consumers.

## 1. Recognizing False Positives Across Three Layers

Suppose a system has an order-creation flow:

```mermaid
flowchart LR
    A["HTTP / OrderService"] --> B["JPA EntityManager"]
    B --> C["Persistence context (first-level cache)"]
    C --> D["JDBC / SQL on flush"]
    D --> E[("PostgreSQL transaction")]
    E --> F["COMMIT / ROLLBACK"]
    F --> G["Other transaction reads data"]
    F --> H["Outbox / AFTER_COMMIT event"]
    H --> I[("Message broker / consumer")]
```

Each layer yields a different kind of assertion:

| Observed assertion | What it proves | What it does **not** yet prove |
|---|---|---|
| `assertThat(order.getStatus()).isEqualTo("PAID")` right after setter | Java object has field `PAID` | JPA sent SQL, database accepted it, transaction committed |
| `repository.findById(id)` in same persistence context | Entity can be looked up by context identity | That a fresh row was necessarily re-read from the database |
| `entityManager.flush()` throws no error | JPA attempted to synchronize pending flush changes | Transaction committed and is durable to other transactions |
| JDBC query in the **same** transaction | Database sees uncommitted changes of that transaction | Other transactions can see them too |
| Query after **service transaction commits** in a new transaction | Record was published for reads per matching isolation | Async messages reached consumers or downstream finished |
| Read final downstream state by correlation ID | Post-processing integration outcome | Does not automatically prove all intermediate states if unobserved |

**False positives** arise when a test claims more than it observed: "durably saved" from `save()` alone; "event emitted after commit" from `verify(publisher).publish(...)` alone; or "DB stored it right" from an entity that was never reloaded.

## 2. The JPA Persistence Context Is a Stateful Cache with Its Own Rules

`EntityManager` tracks **managed entities** inside a *persistence context*. In Hibernate, this implements the identity map, dirty checking, and write-behind buffering.

Once an entity with a given ID is managed inside a persistence context:

- Looking up the same entity typically returns **the exact same managed object**, without necessarily issuing a `SELECT`.
- Mutating a field on a managed entity may merely mark the entity *dirty*.
- On flush, Hibernate computes and sends the needed SQL per mapping and flush mode.
- On commit, the transaction manager completes the transaction; with standard JPA/Hibernate, pending changes are synchronized before commit in the matching context.
- `clear()` detaches managed entities from the persistence context; subsequent queries can force reloading from the database.
- `refresh(entity)` reloads the persistent state of a **managed entity** from the database.

### 2.1. Entity Lifecycle and Behaviors to Distinguish

| Operation | Primary effect | Common trap |
|---|---|---|
| `new OrderEntity(...)` | Creates an unmanaged Java object | Getters reflect memory only, unrelated to DB |
| `persist(entity)` | Enlists a new entity in the persistence context | Does not guarantee SQL INSERT ran immediately |
| `repository.save(entity)` | Calls persist or merge per entity state and Spring Data JPA | Returning an object does not mean committed |
| Mutating field on managed entity | Tracked by dirty checking per JPA provider | Successful setter does not mean DB updated |
| `entityManager.flush()` | Synchronizes pending changes to DB in current transaction | **Does not commit** |
| `entityManager.clear()` | Detaches all managed entities | Can discard pending changes if not flushed first |
| `entityManager.refresh(entity)` | Reloads a managed entity from DB | Cannot be called on detached entities depending on API/provider |
| `findById(id)` | Fetches entity per JPA rules | May be served from the first-level cache |
| Transaction `commit` | Completes transaction per DB/transaction manager | Does not prove async consumers finished |

Do not state a rigid rule like "`save()` never sends SQL." Certain ID generation strategies such as `IDENTITY` can cause `INSERT` to run early to obtain an ID; queries or flush modes can also trigger auto-flushes. Remember that **`save()` is not an API promising a committed transaction**, and SQL emission timing depends on mappings, providers, and context.

### 2.2. Timeline of an UPDATE

```mermaid
sequenceDiagram
    participant T as JUnit Test
    participant S as Spring Service
    participant PC as JPA Persistence Context
    participant PG as PostgreSQL
    T->>S: changeStatus(orderId, PAID)
    S->>PC: load order / setStatus(PAID)
    Note over PC: Java field = PAID
    S->>PC: flush()
    PC->>PG: UPDATE orders SET status='PAID'
    Note over PG: Row changed inside transaction, uncommitted
    S->>PG: COMMIT
    PG-->>S: Commit succeeds
    S-->>T: Return
    T->>PG: SELECT from new transaction/connection
    PG-->>T: PAID
```

If a test checks right after `setStatus`, it misses any error during UPDATE or COMMIT. If a test flushes yet rolls back at teardown, it fails to prove the state persists **after the service returns** in a real transaction.

## 3. Mistake #1: Asserting Before Flush

Consider an `OrderEntity` with `id`, `externalRef`, and `status`. Suppose a domain service updates the status:

```java
OrderEntity order = orders.findById(id).orElseThrow();
order.setStatus("PAID");

// Anti-pattern: checking only the managed object's in-memory state.
assertThat(order.getStatus()).isEqualTo("PAID");
```

This test can pass even when:

- The `status` mapping is wrong or marked non-updatable.
- The SQL UPDATE violates a check constraint.
- Optimistic locking detects a conflict at flush.
- Database columns or schema migrations mismatch.
- The service bean sits inside a transaction that later rolls back.

**What to do:** establish a point forcing the persistence layer to talk to the database, typically via `flush`, and check further at an appropriate read boundary.

### 3.1. Which Errors Does `flush` Catch?

Issues commonly deferred until SQL executes:

| Error | Can surface only at flush/SQL? | Condition |
|---|---|---|
| `NOT NULL` constraint | Yes | INSERT/UPDATE executes |
| Standard unique constraint | Yes | When PostgreSQL checks the constraint; some constraints can be deferred |
| Foreign key | Yes | For immediate constraints; deferred constraints can wait for commit |
| Column length/type | Yes | When database evaluates the value |
| Optimistic lock version mismatch | Yes | When conditional versioned UPDATE/DELETE runs |
| Wrong column/table mapping | Yes | When SQL actually runs |
| Commit-bound listeners | **Insufficient** | Requires a real transaction commit |
| Deferred database constraints | **Not always** | May only be checked at COMMIT |
| Broker consumer receiving event | **Insufficient** | Requires publishing/delivery and async handling |

**Flush is a useful checkpoint, not the finish line for integration tests that need commits.**

### 3.2. Example: Testing a Unique Constraint on Real PostgreSQL

Assume a migration creates a unique constraint on `users.email`, `UserEntity` has an email constructor, and Spring Data `UserRepository` exists. A JPA slice test can be written as:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class UserUniqueConstraintIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("users_it");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    UserRepository users;

    @Test
    void duplicateEmailIsRejectedWhenSqlIsExecuted() {
        String email =
            "it-" + UUID.randomUUID() + "@example.test";

        // Send the first INSERT to the database.
        users.saveAndFlush(new UserEntity(email));

        // Do not just call save() and assume both objects exist.
        // Force the database to check the unique constraint.
        assertThatThrownBy(() ->
                users.saveAndFlush(new UserEntity(email))
        ).hasRootCauseInstanceOf(java.sql.SQLException.class);
    }
}
```

This is a directional example requiring the application's actual entities/repositories, schemas, migrations, and dependencies. `hasRootCauseInstanceOf(SQLException.class)` illustrates checking JDBC cause categories; in real projects, verify wrappers, SQLSTATEs, or exception types matching your Spring/Hibernate versions. With a **non-deferred** PostgreSQL unique constraint, the error occurs when the violating statement runs. If the constraint is `DEFERRABLE INITIALLY DEFERRED`, the error may appear only at commit—requiring a differently designed test.

After an exception on flush, the transaction may be marked rollback-only or unable to continue normal operations. **Do not attempt further DB assertions inside the same failed transaction.** Let the test transaction roll back and start a fresh transaction/test for independent checks.

### 3.3. Is `saveAndFlush` Always the Right Choice?

`saveAndFlush` is a handy Spring Data JPA method, yet:

- It flushes the whole persistence context, not just one field of the saved entity.
- It can push other pending context changes down to the database.
- It does not commit on behalf of the transaction manager.
- Overusing `flush` after every step can slow tests and alter timing compared to production code.

When targeting constraints at the SQL boundary, deliberate flushing fits well. When testing **service transaction** behavior, it is usually better to invoke the application's `@Transactional` method, let it commit normally, and observe the result from outside.

## 4. Mistake #2: Calling `findById` Without Reloading from the Database

A common test:

```java
OrderEntity order = orders.save(new OrderEntity(ref, "CREATED"));
order.setStatus("PAID");

OrderEntity found = orders.findById(order.getId()).orElseThrow();

// May return the same managed object without running a DB SELECT.
assertThat(found.getStatus()).isEqualTo("PAID");
```

`findById` does not guarantee an SQL SELECT if an entity with that ID is already in the `EntityManager`'s first-level cache. The test checks in-memory object consistency, not a database round-trip.

### 4.1. Reliable Round-Trip Inside One Transaction: Flush → Clear → Query

```java
OrderEntity order = orders.save(
    new OrderEntity("it-" + UUID.randomUUID(), "CREATED")
);

order.setStatus("PAID");

// (1) Force JPA to send pending SQL inside the transaction.
entityManager.flush();

UUID id = order.getId();

// (2) Detach all managed entities to bypass the identity map.
entityManager.clear();

// (3) Force reading the row from the database (still in same transaction).
OrderEntity reloaded = orders.findById(id).orElseThrow();

assertThat(reloaded.getStatus()).isEqualTo("PAID");
assertThat(reloaded).isNotSameAs(order);
```

**This tests a database round-trip within the same transaction.** It proves data can be written and reloaded through mappings in that transaction; **it does not prove COMMIT**. If the test uses default `@Transactional` rollback, the row will disappear after the test finishes.

### 4.2. Never `clear` Before `flush` When Pending Changes Must Be Saved

`EntityManager.clear()` detaches all managed entities. If a managed entity had mutated fields that were not flushed, clearing discards pending changes; re-querying the DB then returns stale values. That can cause a test to fail falsely (*false negative*) or silently skip verifying the intended update.

The safe order when verifying mappings is:

```text
Make changes via JPA
    -> flush
    -> clear (or detach the specific entity)
    -> find/query again from DB
    -> assert
```

When verifying **database triggers or defaults** on a managed entity, consider `refresh(entity)` after the relevant SQL executes; `refresh` still reads inside the current transaction and **does not commit**.

### 4.3. How Does `refresh` Differ from `clear`?

| Option | How it works | When appropriate | Limitation |
|---|---|---|---|
| `entityManager.refresh(entity)` | Reloads persistent state into the managed entity | Verifying DB triggers/defaults updated an entity | Entity must be managed; does not prove commit |
| `entityManager.clear()` then query | Detaches everything; query loads a fresh managed entity | Testing read mappings from DB without first-level cache | Detaches all entities; must flush beforehand |
| `entityManager.detach(entity)` then query | Detaches one specific entity | Avoiding clearing the whole context | Watch other references and cascades |
| Reading via `JdbcTemplate` | Executes SQL directly, bypassing JPA first-level cache | Checking exact DB rows/columns in matching transaction | If inside same test transaction, still sees uncommitted changes |
| New transaction after service commit | Queries from another transaction post-commit | Verifying committed data | Requires explicit transaction and cleanup management |

A repository query returning projections or a native query may issue SQL even when entities are managed; however, entity-returning queries still interact with the persistence context. Choose an **explicit** observation mechanism rather than assuming "refreshed" from a repository method name.

## 5. Example: JPA Cache Causes a Test to Misread Real State

Suppose the database has a trigger or another actor modifying `orders.status`. Inside a test transaction, `JdbcTemplate` updates the row directly, bypassing the JPA persistence context holding that entity:

```java
@Test
void readsDatabaseStateRatherThanStaleManagedEntity() {
    String ref = "it-" + UUID.randomUUID();

    OrderEntity order =
        orders.save(new OrderEntity(ref, "CREATED"));

    entityManager.flush();
    UUID id = order.getId();

    // Direct SQL via JDBC; JPA context is not auto-refreshed.
    jdbcTemplate.update(
        "UPDATE orders SET status = ? WHERE id = ?",
        "CANCELLED", id
    );

    // Checking order.getStatus() here may still return CREATED.
    // A JPA query in the same context can still return the managed entity.
    entityManager.clear();

    OrderEntity reloaded = orders.findById(id).orElseThrow();
    assertThat(reloaded.getStatus()).isEqualTo("CANCELLED");
}
```

This example assumes the test runs inside a Spring-managed transaction and JPA/JDBC share the same datasource/transaction manager. It demonstrates that the JPA first-level cache **does not automatically track SQL updates made outside JPA**. The database holds `CANCELLED` in the transaction while the stale managed object still reports `CREATED`.

With bulk query/update operations (`@Modifying` JPQL, bulk updates), pay special attention because bulk operations typically bypass synchronizing managed entities. Some Spring Data JPA versions support `@Modifying(flushAutomatically = true, clearAutomatically = true)`; enable options deliberately and understand their effect on pending changes.

### 5.1. Default Values and Triggers

For example, PostgreSQL has `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP` or a trigger setting `normalized_email`. After `INSERT`:

- If JPA explicitly sends `NULL`, the database default may **not apply** as it would when omitting the column from `INSERT`.
- When defaults/triggers fire, the managed object may lack DB-generated values depending on mappings and generation strategies.
- Flush then `refresh` or clear/reload verifies **real DB values**, not merely values assigned in the Java constructor.

Never equate "the database has a default" with "Hibernate definitely uses that default." Inspect the generated SQL INSERT and column-generation mappings.

## 6. Mistake #3: Flushed, Yet Transaction Never Committed

`flush` sends SQL to the database inside the current transaction. Those changes are usually **readable by the same transaction**, yet not visible to other transactions.

A typical schedule:

```mermaid
sequenceDiagram
    participant A as Test transaction A
    participant PG as PostgreSQL
    participant B as Independent transaction B
    A->>PG: INSERT order, FLUSH
    PG-->>A: SQL OK (not COMMITted)
    A->>PG: SELECT order by id
    PG-->>A: Finds order
    B->>PG: SELECT order by id
    PG-->>B: Invisible under READ COMMITTED
    A->>PG: COMMIT
    PG-->>A: Commit OK
    B->>PG: SELECT again in fresh transaction
    PG-->>B: Finds order
```

Under PostgreSQL `READ COMMITTED` isolation, another transaction cannot see A's uncommitted data. Keep in mind each query uses a snapshot governed by isolation semantics; if B uses `REPEATABLE READ` with an older snapshot, it will continue not seeing the row even after A commits until B starts a new transaction.

Therefore:

- Querying in the same transaction after flush **tests an SQL round-trip**, not committed state.
- Querying from another transaction **before** commit rightly fails to see the row.
- Querying from a fresh transaction **after** commit provides stronger evidence that state was published to other transactions.
- Even a successful commit does not prove downstream events were processed, since messaging is usually asynchronous.

### 6.1. `@Transactional` on Tests and Default Rollback

Spring TestContext supports test-managed transactions. In many `@DataJpaTest` classes or tests annotated with `@Transactional`, the framework rolls back the transaction by default after the method.

```java
@DataJpaTest
class OrderRepositoryIT {

    @Test
    void findsOrderAfterSaving() {
        // Under default transactional test rollback,
        // save/flush/query still run inside the test's transaction.
    }
}
```

This is **not a flaw** if the test targets mappings, queries, or constraints checked inside a transaction. Trouble starts when the test name or claim states **the service committed** or **an `AFTER_COMMIT` event fired**, while the test transaction never committed.

**Do not fix this by adding `@Commit` to every test.** That leaves persistent data across runs and risks collisions in parallel CI. Separate the few tests that genuinely need commit verification, establish fixture ownership, and clean up.

### 6.2. Non-`@Transactional` Test Calling a Real Transactional Service

Suppose `OrderService.createOrder(...)` is a **public method invoked through a Spring proxy**, annotated `@Transactional`, returning the order ID on completion. When the test method **has no `@Transactional`**, the transaction opened by the service commits before the call returns to the test.

Example:

```java
@Service
public class OrderService {

    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public UUID createOrder(String externalRef) {
        OrderEntity order =
            orders.save(new OrderEntity(externalRef, "CREATED"));
        return order.getId();
    }
}
```

Test:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class OrderCommittedStateIT {

    @Autowired
    OrderService service;

    @Autowired
    JdbcTemplate jdbc;

    // Do NOT place @Transactional on the test method.

    @Test
    void createdOrderIsCommittedAndVisibleFromNewRead() {
        String ref = "it-" + UUID.randomUUID();

        UUID id = service.createOrder(ref);

        try {
            Long count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE id = ? AND external_ref = ?",
                Long.class, id, ref
            );

            assertThat(count).isEqualTo(1L);
        } finally {
            // Example schema has only an orders table without incoming FKs.
            // Real schemas need child -> parent cleanup or a dedicated DB.
            jdbc.update(
                "DELETE FROM orders WHERE id = ? AND external_ref = ?",
                id, ref
            );
        }
    }
}
```

This is an illustrative skeleton requiring domain classes, migrations, datasource configuration, and imports. Pair it with PostgreSQL Testcontainers for a real engine. What it verifies is that **the service transaction finished when the method returned** under standard Spring setup; afterward `JdbcTemplate` runs outside any test transaction to read committed state.

Watch out for **self-invocation**: a `@Transactional` method called from another method on the same instance without passing through a Spring proxy may not activate the transaction interceptor by default. Always call services through Spring-managed beans or use explicit transaction APIs when verifying transaction boundaries.

If the service uses special propagation, reactive transactions, or async behavior, adjust the observation model. Never assume a method returning means all external side effects finished.

## 7. Two Deliberate Ways to Test Commit Boundaries in Spring TestContext

### 7.1. Approach A: Let the Service Commit Like Production

This is usually the clearest approach when testing **service transactions**:

1. The test method opens no outer transaction.
2. Call the Spring service owning the real transaction boundary.
3. Wait for the synchronous call to complete.
4. Query from an independent read context/transaction or JDBC outside any open transaction.
5. Assert committed rows and side effects per contract.
6. Clean up data belonging to the test's scope.

Advantage: interferes less with production transaction semantics, and aligns naturally with `RANDOM_PORT` API tests. Drawback: requires managing cleanup of committed transactions.

### 7.2. Approach B: Use `TestTransaction` When You Must Control the Test Transaction

Spring TestContext provides `TestTransaction` to interact with an active test-managed transaction. In `@Transactional` test classes, you can explicitly flag commit and end the transaction:

```java
import org.springframework.test.context.transaction.TestTransaction;

// Inside a test with an active test-managed transaction:
entityManager.flush();                // SQL, uncommitted
TestTransaction.flagForCommit();      // Opt to commit instead of default rollback
TestTransaction.end();                // End the test transaction

// From here on, the prior test transaction has ended.
// Run a fresh query to verify committed data.
```

`TestTransaction` is valid only inside an active test-managed transaction; never call it as a general transaction API in arbitrary Spring tests. If `end()` hits a commit error, the test must receive that error and not claim success. Once committed, data does not vanish automatically; cleanup is required.

You can call `TestTransaction.start()` to begin a new test transaction within a valid lifecycle after ending one. Still, starting a new transaction for cleanup must be designed carefully to avoid accidentally re-reading from an old snapshot.

### 7.3. `@Commit` and `@Rollback(false)`

`@Commit` and `@Rollback(false)` override default rollback of a test-managed transaction where supported. They help in specific edge cases, yet:

- Should not be the default across the whole suite.
- Do not cover side effects outside the DB.
- Once committed, data persists and requires ownership/cleanup.
- Commits can raise errors different from flush, especially with commit-time constraints or listeners.

When testing a commit followed by reading data and cleanup in the same test, a **non-transactional** test is usually easier to reason about than stacking annotations and manually restarting transactions.

## 8. Flush-Time Constraints vs. Commit-Time Constraints

Not all SQL errors surface at the same moment.

### 8.1. Immediately Checked Constraints

Most `NOT NULL`, standard `UNIQUE`, `FOREIGN KEY`, or `CHECK` constraints are checked when the statement runs. Flushing is enough to expose those errors, provided the statement was emitted.

Illustrative example:

```sql
CREATE TABLE customer_accounts (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);
```

Inserting two rows with duplicate emails into this schema normally makes PostgreSQL fail immediately when the violating statement runs, unless the constraint is configured otherwise.

### 8.2. Constraints Deferred Until Commit

PostgreSQL supports `DEFERRABLE` constraints—such as foreign keys or unique constraints—configured to be checked at transaction end.

```sql
CREATE TABLE settlement_refs (
    id UUID PRIMARY KEY,
    external_ref TEXT NOT NULL,
    CONSTRAINT uq_settlement_external
        UNIQUE (external_ref)
        DEFERRABLE INITIALLY DEFERRED
);
```

With this constraint, two INSERTs with duplicate `external_ref` pass `flush()` and fail only **at COMMIT**. A `@DataJpaTest` that always rolls back cannot reliably catch commit-time errors as production would.

Design the test to:

- Use a transaction that really commits.
- Insert two rows with duplicate keys in the same transaction.
- Assert the commit operation fails with the appropriate exception.
- Verify no invalid data remains after rollback.
- Never continue using the failed transaction.

**Do not claim all unique constraints are deferred.** This applies specifically when the schema declares deferred checking.

### 8.3. Errors Can Appear After Flush, Yet Before the Service Returns

Beyond deferred constraints, transaction completion involves transaction synchronizations, callbacks, or persistence infrastructure. Place assertions at the right boundary: test flush when validating statement rules; test committed state when validating durable service behavior.

## 9. Testcontainers Tests the Right Engine, Yet Does Not Fix Transaction Semantics

Real PostgreSQL in a container is valuable for catching:

- Incompatible SQL dialects and schema migrations.
- PostgreSQL constraints, indexes, and defaults.
- Isolation, locking, and optimistic/pessimistic concurrency.
- Deferred constraints and commit behavior.
- Real JDBC/JSON/UUID and timestamp mappings.

A JPA slice test can use PostgreSQL Testcontainers:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class OrderJpaRoundTripIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository orders;

    @PersistenceContext
    EntityManager entityManager;

    @Test
    void writesAndReloadsOrderStateInsideTestTransaction() {
        String ref = "it-" + UUID.randomUUID();

        OrderEntity order =
            orders.save(new OrderEntity(ref, "CREATED"));
        order.setStatus("PAID");

        entityManager.flush();
        UUID id = order.getId();
        entityManager.clear();

        OrderEntity reloaded = orders.findById(id).orElseThrow();

        assertThat(reloaded.getStatus()).isEqualTo("PAID");
        assertThat(reloaded).isNotSameAs(order);
    }
}
```

This illustrates Spring Boot, Spring Data JPA, and Testcontainers under compatible versions, backed by real migrations and entities/repositories. A runtime PostgreSQL JDBC driver and a container runtime on the machine/CI are required. In Testcontainers Java 2.x, artifact/package names may differ, so check your project's dependencies.

**Exact meaning:** `flush → clear → find` proves data went through PostgreSQL and reloaded per mappings **inside the test transaction**. Because `@DataJpaTest` normally rolls back by default, this test makes no committed-state claim. To test commits, write a separate test like the non-`@Transactional` service call in section 6.

### 9.1. Why Not Substitute H2 When Bugs Involve Commits or Constraints?

H2 can give fast feedback in some tests, yet SQL dialects, deferred constraints, data types, isolation, and locking behavior differ from PostgreSQL. When target bugs live in PostgreSQL behavior, testing against the real engine is far more reliable.

Using Testcontainers does not automatically guarantee identical production configuration: versions, extensions, collations, timezones, isolation, and topology still need proper management when relevant.

## 10. After Commit: Event Listeners and Transactional Outbox

False-positive risks do not stop at the database. A service may save an order and emit an event where commit timing dictates whether the event is allowed to appear.

### 10.1. `@TransactionalEventListener(AFTER_COMMIT)`

In Spring, a listener registered for `AFTER_COMMIT` executes after its bound transaction commits successfully, under matching synchronization mechanics.

Conceptual example:

```java
@Component
class OrderEventListener {

    private final OrderEventPublisher publisher;

    OrderEventListener(OrderEventPublisher publisher) {
        this.publisher = publisher;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    void onOrderCreated(OrderCreatedDomainEvent event) {
        publisher.publish(event);
    }
}
```

If the test method carries `@Transactional` and rolls back by default, **the `AFTER_COMMIT` listener never runs**, even though the test invoked `eventPublisher.publishEvent(...)` inside the service.

A test asserting only `verify(applicationEventPublisher).publishEvent(...)` does not prove a downstream listener handled the event after commit. Clarify whether you are testing in-JVM event registration or post-transaction broker publishing.

### 10.2. Commit and Event Processing Completion Are Not the Same Milestone

```mermaid
sequenceDiagram
    participant API as Order Service
    participant PG as PostgreSQL
    participant PUB as Outbox Publisher
    participant MQ as Broker
    participant C as Consumer
    API->>PG: INSERT order + outbox inside transaction
    API->>PG: COMMIT
    PG-->>API: Commit OK
    API-->>API: Return response
    Note over PUB: May run after a delay
    PUB->>PG: Read committed outbox
    PUB->>MQ: Publish event
    MQ->>C: Deliver event
    C->>C: Execute business logic
```

With a transactional outbox, **committing order + outbox** is milestone one; **broker accepting the message** is milestone two; **consumer finishing processing** is milestone three. Tests must state explicitly which milestone is asserted.

Examples:

| Assertion | What it proves |
|---|---|
| Order and outbox record in DB after commit | Transaction wrote both atomically |
| Broker observes event with test's `eventId` | Publisher forwarded event to broker |
| Inventory DB has exactly one reservation | Consumer processed event and created side effect |
| Rollback leaves no outbox record | No event persisted from aborted transaction |
| Duplicate delivery creates no second reservation | Consumer's real idempotency |

Tests using a real broker need matching producers/consumers/serializers plus topic/group/event-ID isolation. Never use fixed `Thread.sleep` waiting on consumers: use bounded polling and unique correlation IDs.

### 10.3. Awaitility for Final Consumer Outcomes

```java
UUID orderId = service.createOrder("it-" + UUID.randomUUID());

// Service transaction committed when method returned,
// yet publisher/consumer may still execute asynchronously.
await()
    .atMost(Duration.ofSeconds(20))
    .untilAsserted(() ->
        assertThat(
            reservationRepository.existsByOrderId(orderId)
        ).isTrue()
    );
```

This illustrative snippet requires Awaitility and a real repository, not standalone code. 20 seconds exemplifies a finite timeout, **not a recommended CI default**. On timeout, log `orderId`, `eventId`, broker topic/group, and outbox state to distinguish publish failures from consume failures.

To prove **no event after rollback**, querying the broker once right after rollback rarely suffices in an async system. Assert the outbox row is absent, define a bounded observation window and publish policy, and filter by correlation ID to avoid interference from other workers.

## 11. Test Transactions vs. HTTP Request Transactions

Spring Boot integration tests typically send API requests in two ways:

| Test style | Execution path | Transaction impact |
|---|---|---|
| `MockMvc` with `webEnvironment = MOCK` | DispatcherServlet/MVC logic runs in-JVM without opening an HTTP port | Can join a test-managed transaction when running synchronously on the same thread |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` + HTTP client | Request enters embedded server over HTTP socket, typically on another thread | Test transaction does not auto-rollback server-opened transactions |
| Direct service bean call | Test calls Spring proxy/service | Depends on outer test transaction and service propagation |
| Kafka consumer / `@Async` | Asynchronous execution | Separate transaction; test rollback usually does not apply |

For example, a `@Transactional` `MockMvc` test can yield behavior that real TCP tests do not: the service joins the test's outer transaction, preventing post-commit callbacks from running until the test rolls back.

**Sound reasoning:** determine **where the transaction starts, who owns it, when it commits, and which transaction the assertion reads in**. Never glance at `@Transactional` on a service and assume the service committed.

### 11.1. Quick Decision Table

| What needs to be proven | Should the test method `@Transactional` roll back? | How to observe |
|---|---|---|
| Queries/mappings/constraints checked immediately at flush | Can do | `flush + clear + SELECT` inside transaction |
| Service transaction committed | Usually no | Call service via proxy, read after method returns |
| `AFTER_COMMIT` listener ran | No if test always rolls back | Real commit, observe event/side effect |
| Independent HTTP server transaction | Test annotation cannot control server transaction | HTTP client + post-response query + cleanup |
| Kafka consumer updates DB | Test transaction does not cover consumer | Poll target DB by correlation ID |
| SQL behavior with deferred constraints | Needs real commit | Assert exception from commit |
| Rollback protects DB when service fails | Trigger service transaction and read from fresh transaction | Verify zero committed rows/outbox rows |

## 12. Reading True State Across Multiple Transactions or Caches

A test can inadvertently read from several cache layers:

1. Java objects in local variables.
2. JPA `EntityManager` first-level cache.
3. Hibernate second-level cache if enabled.
4. Spring Cache/Redis.
5. Replicas or query services with sync lag.
6. Primary database in a fresh transaction.

`flush + clear` solves first-level caching, **yet does not bypass second-level caches, application caches, or replica lag**. When verifying real rows in PostgreSQL, issue direct JDBC queries against the primary datasource or use cache-bypassing reads in a clearly defined transaction scope.

### 12.1. When Is JDBC Verification Appropriate?

JDBC is ideal for checking:

- Real column values after insert/update.
- Database engine constraints.
- Columns populated by triggers/defaults.
- Outbox records in the database.
- Committed state without passing through JPA's entity identity map.

Example:

```java
String storedStatus = jdbc.queryForObject(
    "SELECT status FROM orders WHERE id = ?",
    String.class,
    id
);

assertThat(storedStatus).isEqualTo("PAID");
```

**Note:** `JdbcTemplate` still joins the active Spring transaction if called inside a test-managed transaction on the matching datasource. Bypassing the first-level cache **does not mean** you switched transactions. To verify committed state, query after the service commits without an outer test transaction, or explicitly create an independent transaction/connection by design.

### 12.2. Transaction Propagation and Self-Invocation

In standard proxy-based `@Transactional`:

- `REQUIRED` joins an existing transaction, if one exists.
- `REQUIRES_NEW` suspends an existing transaction and starts a new one with the matching resource/transaction manager.
- `readOnly = true` is an optimization hint/convention and does not block all SQL writes across all configurations.
- Calling a `@Transactional` method within the same instance (*self-invocation*) can bypass the Spring proxy so the transaction annotation is not applied as expected.

In tests with an outer transaction, calling a `REQUIRED` service does not make the service commit on return: it merely joins the test's open transaction. That is a major source of false positives when testing API/service transactions.

### 12.3. Isolation Levels Change What Readers Observe

| Isolation | Key aspect for re-read tests |
|---|---|
| `READ COMMITTED` | Fresh queries can see commits completed before the statement starts, depending on DB |
| `REPEATABLE READ` | A long-lived reading transaction can keep reading an old snapshot despite other commits |
| `SERIALIZABLE` | A transaction may abort/retry due to serialization conflicts |
| Read uncommitted | Effective semantics depend on engine; PostgreSQL behaves close to `READ COMMITTED` |

Never conclude "commit failed" just because a transaction holding an old snapshot did not see the new row. To observe committed state, start a fresh read transaction or use a connection not bound to a stale snapshot.

## 13. Fixtures and Cleanup When Tests Must Truly Commit

Tests that commit **leave data behind**, so ownership must be explicit:

```text
testRunId        = CI run identifier
workerId         = shard/worker ID if any
testInvocationId = fresh UUID per invocation
externalRef      = it-<testInvocationId>
correlationId    = testInvocationId
```

Rules:

- Each logical request has its own `idempotencyKey`; **reuse the exact key** when testing retries of the same request.
- Each logical event has its own `eventId`; **reuse that eventId** when deliberately testing duplicate delivery.
- Query by `externalRef`/`orderId`/`correlationId`, never `SELECT COUNT(*)` over a shared table.
- Clean up only test-owned rows/queues/keys; avoid `TRUNCATE` or `FLUSHDB` on shared resources.
- Wait for consumers or publishers to reach the asserted condition before deleting orders/outboxes, avoiding timing errors from premature fixture deletion.
- If a test fails before cleanup, end-of-job policies or TTLs can sweep orphaned resources.
- When testing migrations/DDL or wiping schemas, use a dedicated database/container rather than sharing one DB across workers.

### 13.1. A Scoped Cleanup Example

```sql
-- Example only for a schema with child tables order_items and outbox.
DELETE FROM order_items
WHERE order_id IN (
    SELECT id FROM orders WHERE external_ref = :external_ref
);

DELETE FROM outbox_events
WHERE correlation_id = :correlation_id;

DELETE FROM orders
WHERE external_ref = :external_ref;
```

Exact order and SQL depend on foreign keys, outbox structure, and business rules; never copy this blindly to every schema. In jobs using dedicated databases, destroying the database/container after collecting logs and assertions is often simpler than row-by-row cleanup.

### 13.2. What If an Assertion Fails Before Cleanup?

Use `try/finally` or lifecycle cleanup hooks, taking care never to mask the original assertion failure with a cleanup exception. If deletion fails, log ownership details and the error for investigation. When CI kills a process hard, `@AfterEach`/`finally` may not run; rely on job-level infrastructure cleanup for long-lived resources.

## 14. Scenario Matrix for Avoiding False Positives

| Code | Problem | Assertion prone to false positive | Appropriate verification boundary |
|---|---|---|---|
| T01 | Saving a new order | Checking object right after `save` | Flush, clear, re-query row |
| T02 | Updating status | Checking getter after setter | Flush + reload or JDBC query |
| T03 | Unique constraint | Seeing `save` throw nothing | Flush/SQL; commit if constraint is deferred |
| T04 | Deferred foreign key | Successful flush | Real commit and catch error at commit |
| T05 | Optimistic locking | Setter on stale entity | Flush/commit across two independent transactions |
| T06 | Database default/trigger | Checking constructor values | Flush + refresh/clear, verify DB-generated values |
| T07 | JPA bulk update | Same-context `findById` returns stale state | Clear/refresh, re-query |
| T08 | Service transaction | `@Transactional` test reads in same transaction | Service commits without outer test TX, then read in fresh TX |
| T09 | `AFTER_COMMIT` event | Verifying `publishEvent` | Real commit and inspect listener/side effect |
| T10 | Outbox | Row visible inside test transaction | Read outbox after commit and verify contrast after rollback |
| T11 | Kafka consumer | Verifying producer method | Real broker, await final state by event ID |
| T12 | `RANDOM_PORT` HTTP server | Trusting test rollback cleans DB | Query committed state and clean up explicitly |
| T13 | Stale cache/replica | Query returns cached data | Target primary datasource / bypass cache or await consistency |
| T14 | Parallel tests | Counting whole table | Query scoped to test or use dedicated database |
| T15 | `REQUIRES_NEW` transaction | Assuming outer rollback undoes everything | Inspect independently committed transaction |
| T16 | Self-invoked `@Transactional` method | Assuming annotation applied | Verify real proxy/transaction and inspect external commits |

This matrix also guides test layering: there is no need to boot Kafka for T01–T07, whereas T11 needs a real broker if verifying messaging integration.

## 15. Common Test Design Mistakes

| Anti-pattern | Why it is wrong or weak | How to improve |
|---|---|---|
| `save(); assertThat(entity.getStatus())` | Tests local Java object only | Flush, clear, re-query |
| `findById(id)` in same context assuming DB SELECT ran | First-level cache can return stale/in-memory object | Clear/refresh or JDBC per goal |
| Calling `flush` and claiming "committed" | Flush does not commit | Finish real transaction, read from fresh transaction |
| `@DataJpaTest` rollback while testing `AFTER_COMMIT` | No real commit occurs | Test commits at service boundary |
| `@Transactional` on all integration tests | Masks real transactions and independent side effects | Use only when matching the test goal |
| Testing unique constraint without flush/commit | SQL/constraint may not have executed | Explicitly flush or commit per constraint |
| Continuing to query after flush exception | Transaction may be aborted/rollback-only | End transaction, start fresh test/transaction |
| Using `@DirtiesContext` to clean DB | Resets only Spring context | Clean DB or use dedicated DB/container |
| Querying JDBC in same transaction claiming other TXs see it | Query is still inside the test's transaction | Read after commit via independent transaction |
| Calling internal service method assuming `@Transactional` intercepts | Self-invocation bypasses proxy | Call via Spring proxy or explicit transaction API |
| Using `Thread.sleep` to await consumer | Unstable timing | Await final state with bounded timeout |
| Using H2 to test PostgreSQL commit/locking errors | Semantics can differ | PostgreSQL Testcontainers |
| Whole-table cleanup on shared DB | Deletes other tests' data | Ownership scoping or dedicated resources |
| Asserting only mocked repository calls | Does not verify persistence | Real repositories + DB for integration |
| Concluding no event after rollback from one broker read | Does not rule out async delay | Check outbox, correlation, and a defined observation window |

## 16. Practice Exercise: Upgrading a False-Green Test

**Context:** A Checkout service uses PostgreSQL, Spring Data JPA, and a publisher emitting `OrderCreated` after the order-saving transaction commits. Initial test:

```java
@Test
@Transactional
void createOrder() {
    OrderEntity order =
        orders.save(new OrderEntity("test-1", "CREATED"));

    assertThat(order.getStatus()).isEqualTo("CREATED");
    assertThat(orders.findById(order.getId())).isPresent();
}
```

This test has several flaws:

1. Fixed `externalRef`, prone to collisions in parallel CI.
2. `save` guarantees neither flush nor commit.
3. `findById` may read from the persistence context.
4. The test transaction rolls back after the method.
5. Does not check `AFTER_COMMIT` events or outbox if those are goals.
6. Has no cleanup for committed side effects once transaction strategy changes.

### 16.1. Upgrade Requirements

Write **two independent tests** with distinct goals.

**Test A — SQL/mapping round-trip:**

- Use `@DataJpaTest` wired to PostgreSQL Testcontainers.
- Generate a unique `externalRef`.
- `save`, then `flush`, then `clear`.
- Re-query via repository or SQL and assert state.
- Allow test transaction rollback since the test targets persistence mappings only.

**Test B — Service commit and event:**

- Use a Spring Boot context with `OrderService`, repository, and outbox/publisher as appropriate.
- Do not wrap the service transaction in an outer test-managed transaction when verifying service commits.
- Call the service through its real bean/proxy so the transaction commits.
- Read the row and outbox in a fresh transaction; if testing the consumer, await final state by correlation ID.
- Perform scoped cleanup without affecting other workers.

| Test | Milestone proven | Can test transaction roll back? | What does not need checking |
|---|---|---|---|
| A | SQL executed and entity reloaded inside transaction | Yes | `AFTER_COMMIT` listeners, broker |
| B | Service committed; downstream received state if in contract | Never use test rollback to simulate commit | Unrelated JSON variants |

### 16.2. Self-Check Questions

1. Why does `entityManager.flush()` not prove the order committed?
2. Why might `repository.findById(id)` not issue a fresh `SELECT`?
3. What can `entityManager.clear()` before `flush()` do to dirty entities?
4. When is `refresh(entity)` more appropriate than `clear()`?
5. Why can a deferred unique constraint throw an error only at commit?
6. Does a default-rollback `@Transactional` test trigger `@TransactionalEventListener(AFTER_COMMIT)`?
7. With `RANDOM_PORT`, can a test method's rollback clean up orders committed by the HTTP server?
8. Does `JdbcTemplate` guarantee reading in an independent transaction? Why or why not?
9. Why does an event sitting in the outbox not prove the consumer finished handling it?
10. If a suite passes standalone yet fails in parallel, what must you check across fixtures, cleanup, context cache, and transaction boundaries?

### 16.3. Evidence Required in Test Reports

```text
Test name: createOrder_isCommittedAndPublished
Test scope: OrderService -> PostgreSQL -> Outbox -> Broker
Test run / correlation ID: <unique ID>
Transaction boundary: service @Transactional, no outer test transaction
Database assertion: order row readable after commit
Outbox assertion: event row has matching eventId/correlationId
Broker assertion: event appeared and consumer processed per contract
Cleanup: by orderId/eventId, no deletion of other workers' data
Limitations: did not test TLS/ingress or out-of-scope provider sandbox
```

Such a report lets maintainers see **which boundary assertions actually observe** and prevents overclaiming from passing tests.

## 17. Checklist Before Trusting a Transactional Integration Test

- [ ] Clarified whether assertions must prove in-memory state, flushed SQL, or committed data.
- [ ] Never treated `save()` or getters as proof of a committed transaction.
- [ ] When checking constraints/SQL, forced SQL execution at the right moment.
- [ ] For deferred constraints, tested a real commit rather than flush alone.
- [ ] For DB round-trips, bypassed first-level cache with clear/refresh or suitable queries.
- [ ] Never called `clear` and discarded pending changes before flushing.
- [ ] For committed state, read data from a transaction/connection outside the uncommitted transaction.
- [ ] Distinguished JDBC reads inside the test transaction from reads in a fresh transaction.
- [ ] Accounted for `@Transactional`, propagation, and self-invocation across services/tests.
- [ ] Never relied on default test rollback to verify `AFTER_COMMIT` events.
- [ ] `RANDOM_PORT` API tests include dedicated cleanup for server-committed transactions.
- [ ] When testing outbox/messaging, asserted post-commit rows and awaited async work at the right milestone.
- [ ] Used the real DB engine when testing dialects, triggers, locking, or deferred constraints.
- [ ] Fixtures use unique IDs/correlations, avoiding collisions across parallel CI workers.
- [ ] Cleanup is strictly ownership-scoped, avoiding `TRUNCATE` on shared environments.
- [ ] On flush/commit failure, never reused the aborted transaction for subsequent assertions.
- [ ] Context caching and container lifecycles never leave tests pointing at stopped datasources.
- [ ] Logs, final state, and transaction metadata suffice to diagnose false positives/false negatives.
- [ ] Test names accurately describe the verified milestone: *flushed*, *reloaded*, *committed*, or *consumed*.

## Conclusion

**Flush, commit, and reload are three distinct boundaries.** Flush forces JPA to synchronize changes to the database within the current transaction; commit ends the transaction and publishes outcomes per database semantics; clear/refresh/reload determines whether assertions read real persisted state or merely in-memory managed entities. A test built with Spring/JPA/Testcontainers can pass at one boundary without having proved the next.

To prevent false positives, match observation depth to your goal: `flush → clear → query` for in-transaction mappings/constraints; **real service commit → fresh-transaction query** for durable persistence; and **commit → outbox/broker → consumer state** for asynchronous side effects. Combined with clear fixture ownership, accurately scoped transactions, and safe CI cleanup, your integration test suite will reflect real system behavior rather than merely confirming intermediate objects that look right in memory.
