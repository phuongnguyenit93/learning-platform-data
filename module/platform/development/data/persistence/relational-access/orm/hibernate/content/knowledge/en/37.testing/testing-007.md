# Deliberately Flushing Then Clearing to Force Verification of Persisted Data

## 1. Why Can save Followed by find End Up Testing the In-Memory Object Itself?

A repository test often looks like this:

```java
PurchaseOrder order = new PurchaseOrder("NEW", new BigDecimal("250.00"));
repository.save(order);

PurchaseOrder found = repository.findById(order.getId()).orElseThrow();
assertThat(found.getStatus()).isEqualTo("NEW");
```

The test can pass, yet it may not prove the database actually holds the expected state. Hibernate manages entities in a **Persistence Context** (first-level cache). If an entity was loaded or remains managed, a subsequent lookup can return that exact Java object without issuing a fresh SELECT.

This easily happens when:

- The test runs inside a single transaction.
- The entity is persisted/saved and queried immediately afterward.
- `find()` locates the entity in the first-level cache.
- The test asserts solely on the object whose fields were just set.
- SQL has not yet flushed to the database at assertion time.

A clearer verification sequence:

1. Create or modify the entity.
2. Call **flush()** to force Hibernate to sync pending changes to the database within the current transaction.
3. Call **clear()** to detach all managed entities from the Persistence Context.
4. Reload the entity by ID or query.
5. Assert the values read back from the database.

```text
Managed object
   |
   | persist/update
   v
Persistence Context (pending changes)
   |
   | flush()
   v
SQL INSERT / UPDATE / DELETE in transaction
   |
   | clear()
   v
Persistence Context empty; old object detached
   |
   | find/query again
   v
SELECT from database -> new object
   |
   v
assert persisted state
```

This is an essential testing technique with Hibernate ORM: **deliberately flushing then clearing to force verification of persisted data**. This lesson distinguishes flush, commit, clear, and detach; demonstrates how to apply them in Spring Data JPA; and explains the limits of verifying inside a rolled-back test transaction.

## 2. What Does the Persistence Context Hold?

The Persistence Context is the management scope for entity instances within a unit of work. For the same entity type and primary key inside one context, Hibernate maintains identity: the application normally works with the same managed instance.

Example:

```java
PurchaseOrder first = entityManager.find(PurchaseOrder.class, 10L);
PurchaseOrder second = entityManager.find(PurchaseOrder.class, 10L);

assert first == second;
```

After the first call, the second call usually needs no new SELECT while the entity remains managed in the context.

### Dirty Checking and Write-Behind

Hibernate tracks managed entity state. When a field changes:

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 10L);
order.setStatus("PAID");
```

Hibernate records dirty state and emits UPDATE at flush time. Calling a setter does not mean SQL UPDATE ran immediately on that line.

Hibernate typically defers SQL until flush time. It batches changes in the Persistence Context and synchronizes them in an order compatible with mappings, cascades, and constraints.

Therefore:

```java
order.setStatus("PAID");
assertThat(order.getStatus()).isEqualTo("PAID");
```

only proves the Java object holds PAID. It does not prove the DB row received that value.

## 3. What Is Flush?

`flush()` asks the persistence provider to synchronize pending changes in the Persistence Context with the database.

```java
entityManager.flush();
```

In Hibernate, this operation can emit:

- INSERT for new entities.
- UPDATE for dirty entities.
- DELETE for removed entities.
- SQL for association/collection tables.
- Statements required to synchronize mappings.

Flushing often happens automatically at specific points, such as before commit or before a query needing to see pending changes per the flush mode. In tests, explicit flush makes the verification point clear and less timing-dependent.

### Flush Is Not Commit

| Operation | Meaning |
|---|---|
| `persist()` | Places a new entity into managed state; SQL may not have run yet |
| Mutating a managed entity | Dirty state is recorded |
| `flush()` | Emits SQL syncing pending changes within the transaction |
| `commit()` | Ends the transaction successfully; changes commit per database semantics |
| `rollback()` | Cancels uncommitted changes in the transaction |

After flush, SQL may have run, yet the transaction has still not committed. Another transaction generally cannot see uncommitted data, depending on isolation/database.

### Flush Does Not Guarantee Every Constraint Was Checked

Many constraints are checked immediately by the database when INSERT/UPDATE executes, so errors surface at flush. However, constraints declared as deferred may only be checked at commit. Flush catches many persistence bugs earlier, yet does not replace commit testing for deferred semantics.

## 4. What Is Clear?

`entityManager.clear()` detaches **all** managed entities from the current Persistence Context.

```java
entityManager.clear();
```

After clear:

- Previous entity instances are no longer managed.
- Dirty checking no longer tracks old objects.
- Java objects remain in memory if local variables still reference them, yet they are detached.
- A subsequent `find()` must fetch the entity back into the context unless satisfied by another cache/path.

Example:

```java
PurchaseOrder original = entityManager.find(PurchaseOrder.class, 10L);
entityManager.clear();

assertThat(entityManager.contains(original)).isFalse();

PurchaseOrder reloaded = entityManager.find(PurchaseOrder.class, 10L);
assertThat(entityManager.contains(reloaded)).isTrue();
assertThat(reloaded).isNotSameAs(original);
```

`clear()` does not delete rows from the database. It only removes managed references from the Persistence Context.

### Clear Does Not Automatically Flush

If pending changes exist and you call clear before flush, entities are detached and unsynced changes may not be saved:

```java
PurchaseOrder order = new PurchaseOrder("NEW", amount);
entityManager.persist(order);

entityManager.clear(); // Pending state detached before synchronization.
```

When the goal is confirming data was saved, the required order is **flush first, clear second**.

## 5. Why Call Both Flush and Clear?

The two operations solve two different problems:

| Operation | Problem solved |
|---|---|
| `flush()` | Forces Hibernate to emit SQL for pending changes |
| `clear()` | Evicts managed objects from the first-level cache so the next read cannot rely on the old instance |

If you flush without clearing:

```java
entityManager.persist(order);
entityManager.flush();

PurchaseOrder found = entityManager.find(PurchaseOrder.class, order.getId());
```

`find()` may still return the same order from the Persistence Context. SQL INSERT executed, yet the assertion did not necessarily re-read the row via SELECT.

If you clear without flushing:

```java
entityManager.persist(order);
entityManager.clear();

PurchaseOrder found = entityManager.find(PurchaseOrder.class, order.getId());
```

The new entity may have been detached before INSERT was emitted. The test may receive null or an outcome dependent on ID generation/earlier SQL. This is not a reliable verification pattern.

Explicit pattern:

```java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, order.getId());
```

## 6. Basic Test Pattern with JPA EntityManager

Suppose entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String status;

    @Column(name = "total_amount", nullable = false,
            precision = 18, scale = 2)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {}

    public PurchaseOrder(String status, BigDecimal totalAmount) {
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public Long getId() { return id; }
    public String getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

Test:

```java
@DataJpaTest
class PurchaseOrderPersistenceTest {

    @Autowired
    private TestEntityManager entityManager;

    @Test
    void reloadsInsertedStateAfterFlushAndClear() {
        PurchaseOrder order = new PurchaseOrder(
            "NEW",
            new BigDecimal("250.00")
        );

        entityManager.persist(order);
        entityManager.flush();

        Long id = order.getId();
        assertThat(id).isNotNull();

        entityManager.clear();

        PurchaseOrder reloaded =
            entityManager.find(PurchaseOrder.class, id);

        assertThat(reloaded).isNotNull();
        assertThat(reloaded).isNotSameAs(order);
        assertThat(reloaded.getStatus()).isEqualTo("NEW");
        assertThat(reloaded.getTotalAmount())
            .isEqualByComparingTo("250.00");
    }
}
```

`TestEntityManager` is a Spring Boot/Spring Test utility for JPA slice tests. It provides operations like `persist`, `flush`, `clear`, and `find`, making the Persistence Context lifecycle explicit in tests.

## 7. Verifying an UPDATE, Not Just INSERT

Tests often need to confirm dirty checking emits UPDATE and the new value reloads from the database.

```java
@Test
void reloadsUpdatedStateAfterFlushAndClear() {
    PurchaseOrder order = new PurchaseOrder(
        "NEW",
        new BigDecimal("250.00")
    );

    entityManager.persist(order);
    entityManager.flush();

    Long id = order.getId();

    order.setStatus("PAID");
    entityManager.flush();

    entityManager.clear();

    PurchaseOrder reloaded =
        entityManager.find(PurchaseOrder.class, id);

    assertThat(reloaded).isNotSameAs(order);
    assertThat(reloaded.getStatus()).isEqualTo("PAID");
}
```

This verifies:

1. The entity is inserted.
2. The entity transitions from managed to dirty state.
3. Flush synchronizes the UPDATE.
4. Clear detaches the old object.
5. Find reloads state.

Omitting clear lets assertions read the exact object whose setter was called without forcing Hibernate to SELECT.

## 8. Checking Actual SQL Values via JdbcTemplate

Sometimes the test goal is not just reloading the entity, but confirming the **physical column value** in the database.

JDBC can be used inside the same transaction after flush:

```java
@DataJpaTest
class PurchaseOrderColumnTest {

    @Autowired
    private TestEntityManager entityManager;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Test
    void verifiesStoredColumnValue() {
        PurchaseOrder order = new PurchaseOrder(
            "PAID",
            new BigDecimal("125.50")
        );

        entityManager.persist(order);
        entityManager.flush();

        String storedStatus = jdbcTemplate.queryForObject(
            "select status from purchase_orders where id = ?",
            String.class,
            order.getId()
        );

        assertThat(storedStatus).isEqualTo("PAID");
    }
}
```

JDBC queries read DB columns directly without relying on entity getters. However:

- JDBC still runs inside the current transaction if sharing the transaction-managed DataSource.
- The transaction may not have committed yet.
- That transaction sees its own writes.
- JDBC here does not prove another transaction sees the data.

When verifying SQL mappings, column types, converters, or triggers, direct JDBC assertions are useful. When verifying cross-transaction visibility after commit, test commits and a new transaction.

## 9. How Do detach(), clear(), and refresh() Differ?

JPA provides:

```java
entityManager.detach(order);
```

`detach(order)` detaches only one specific entity instance. `clear()` detaches all managed entities.

| API | Scope |
|---|---|
| `detach(entity)` | One entity |
| `clear()` | Entire Persistence Context |
| `refresh(entity)` | Reloads state of one managed entity from DB, overwriting its current state |

### Why Do Tests Usually Prefer clear?

Tests usually want assurance that no previously loaded entities, including earlier loaded associations, can skew outcomes. `clear()` creates an easy-to-reason-about boundary: the current context holds zero managed entities.

### When to Use detach?

If only one entity needs reloading while keeping other entities in the context managed, detach that entity:

```java
entityManager.flush();
entityManager.detach(order);

PurchaseOrder reloaded = entityManager.find(PurchaseOrder.class, id);
```

For simple persistence tests, `flush(); clear();` is usually clearer.

### Refresh Differs from Clear Then Find

`refresh()` reloads state from the database into the **same managed entity instance**:

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, id);
order.setStatus("UNSAVED-LOCAL-CHANGE");

entityManager.refresh(order);
assertThat(order.getStatus()).isEqualTo("PAID");
```

Refresh can overwrite unflushed changes on the entity. Never call refresh casually after mutating an entity.

| Technique | Result |
|---|---|
| `flush(); clear(); find()` | Syncs pending state, detaches all, then creates/loads a new entity instance |
| `flush(); detach(entity); find()` | Syncs, detaches one entity, then reloads that entity |
| `refresh(entity)` | Reloads state into the same managed instance; may overwrite local changes |

## 10. Why Is Spring Data JPA save() Insufficient to Prove SQL Ran?

`JpaRepository.save(entity)` normally calls `persist()` for new entities or `merge()` for detached entities as determined by Spring Data.

```java
PurchaseOrder saved = repository.save(order);
```

Returning from the method does not necessarily mean SQL INSERT/UPDATE was emitted. Flushing may happen later on transaction commit, explicit flush, or when a query triggers auto-flush per flush mode.

Spring Data offers `saveAndFlush()`:

```java
PurchaseOrder saved = repository.saveAndFlush(order);
```

It requests a flush after save, yet **does not clear the Persistence Context**. To force a reload:

```java
PurchaseOrder saved = repository.saveAndFlush(order);
Long id = saved.getId();

entityManager.clear();

PurchaseOrder reloaded = repository.findById(id).orElseThrow();
```

Do not confuse `saveAndFlush()` with commit.

## 11. TestEntityManager in @DataJpaTest

Spring Boot `@DataJpaTest` normally:

- Builds an application context focused on JPA components.
- Configures a test database via auto-configuration.
- Wraps each test in a transaction that rolls back at completion by default.
- May use an embedded database if matching dependencies/configurations are present.

Example:

```java
@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    TestEntityManager entityManager;

    @Autowired
    OrderRepository repository;

    @Test
    void filtersAndReloadsPersistedOrders() {
        PurchaseOrder order = new PurchaseOrder(
            "NEW",
            new BigDecimal("99.00")
        );

        entityManager.persist(order);
        entityManager.flush();
        Long id = order.getId();

        entityManager.clear();

        PurchaseOrder actual = repository.findById(id).orElseThrow();
        assertThat(actual.getStatus()).isEqualTo("NEW");
    }
}
```

To use a real DB vendor, configure Testcontainers or the target datasource. Do not assume every `@DataJpaTest` runs against the same database type as production.

## 12. Test Transaction Rollback: Flushed Data Can Still Disappear

`@DataJpaTest` normally runs tests inside a transaction and rolls back when the test finishes.

```java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, id);

assertThat(reloaded).isNotNull();
```

The assertion passes because the current transaction sees its own writes. Yet when the test ends and rolls back, the row is no longer committed.

Therefore distinguish:

**Flushed and readable within the same transaction** does not mean **committed and durable after the transaction**.

Flush-clear suffices when verifying Hibernate emitted INSERT/UPDATE, column mappings, entity reloading within the transaction, converters, or immediate constraints.

Real commits are needed when verifying visibility to other transactions, commit callbacks, deferred constraints, or transaction-completion behavior.

## 13. Testing Cross-Transaction Visibility

`TransactionTemplate` can explicitly create two transactions in a test without an outer test transaction.

```java
@SpringBootTest
class CommittedOrderVisibilityTest {

    @Autowired
    PlatformTransactionManager transactionManager;

    @Autowired
    EntityManager entityManager;

    @Test
    void committedRowIsVisibleInANewTransaction() {
        TransactionTemplate tx =
            new TransactionTemplate(transactionManager);

        Long id = tx.execute(status -> {
            PurchaseOrder order = new PurchaseOrder(
                "PAID",
                new BigDecimal("125.00")
            );
            entityManager.persist(order);
            entityManager.flush();
            return order.getId();
        });

        PurchaseOrder reloaded = tx.execute(status ->
            entityManager.find(PurchaseOrder.class, id)
        );

        assertThat(reloaded).isNotNull();
        assertThat(reloaded.getStatus()).isEqualTo("PAID");
    }
}
```

`TransactionTemplate.execute()` commits the transaction if the callback completes normally; the next `execute()` runs a new transaction. This proves cross-transaction visibility.

### Beware of Test Data

This test lacks an outer `@Transactional` auto-rollback wrapping the first transaction. The row really commits and must be cleaned up via a dedicated test schema/database, a cleanup transaction, or dataset isolation. Do not let committed test data cause unique key collisions on subsequent runs.

## 14. Using TestTransaction to Commit Intentionally in a Test Transaction

With Spring Test, a test can use `TestTransaction` to end the current transaction and start another:

```java
@DataJpaTest
class OrderCommitTest {

    @Autowired
    TestEntityManager entityManager;

    @Test
    void committedDataCanBeReadInNextTestTransaction() {
        PurchaseOrder order = new PurchaseOrder(
            "PAID",
            new BigDecimal("80.00")
        );

        entityManager.persist(order);
        entityManager.flush();
        Long id = order.getId();

        TestTransaction.flagForCommit();
        TestTransaction.end();

        TestTransaction.start();

        PurchaseOrder reloaded =
            entityManager.find(PurchaseOrder.class, id);

        assertThat(reloaded).isNotNull();
        assertThat(reloaded.getStatus()).isEqualTo("PAID");
    }
}
```

The second transaction remains managed by the test framework and normally rolls back at test end. The first transaction really committed, so the test needs proper data isolation/cleanup.

Do not use `TestTransaction` just to replace `flush(); clear();` in every test. Pick the verification level matching the question.

## 15. Verifying DB Defaults and Triggers

A valuable reason to flush then clear is verifying values generated or transformed by the database.

Example:

```sql
CREATE TABLE audit_records (
    id BIGINT PRIMARY KEY,
    event_type VARCHAR(40) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

If mappings let the database populate `created_at`, tests need to:

1. Insert row.
2. Flush so INSERT executes.
3. Clear the Persistence Context.
4. Reload row.
5. Assert `created_at` holds a valid value.

Mapping example:

```java
@Column(
    name = "created_at",
    insertable = false,
    updatable = false
)
private Instant createdAt;
```

With database-generated properties, Hibernate mappings may require appropriate generated-value annotations/configuration so the provider knows when to re-read values. `clear()` followed by re-querying verifies the persisted value without relying on the old object.

### Triggers Modifying Columns

A trigger can normalize values or update timestamps on INSERT/UPDATE. If the entity in the Persistence Context was not refreshed, the Java object may not reflect post-trigger values.

```java
entityManager.persist(record);
entityManager.flush();
entityManager.clear();

AuditRecord reloaded =
    entityManager.find(AuditRecord.class, recordId);

assertThat(reloaded.getCreatedAt()).isNotNull();
assertThat(reloaded.getNormalizedCode()).isEqualTo("ABC-123");
```

When triggers/defaults depend on a DB vendor, run tests on that exact DB vendor. Embedded databases may not emulate production triggers/DDL faithfully.

## 16. Testing AttributeConverter and Data Types

An `AttributeConverter` transforms Java values into DB representations:

```java
@Converter
public class OrderStatusConverter
        implements AttributeConverter<OrderStatus, String> {

    @Override
    public String convertToDatabaseColumn(OrderStatus status) {
        return status == null ? null : status.getCode();
    }

    @Override
    public OrderStatus convertToEntityAttribute(String code) {
        return code == null ? null : OrderStatus.fromCode(code);
    }
}
```

A test calling the getter on a freshly persisted object does not prove converter round-tripping.

```java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, id);

assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.PAID);
```

This is a round-trip test: Java → DB representation → Java. Additional JDBC assertions can inspect the actual literal code stored in the column.

## 17. Testing Generated IDs and INSERT Timing

Some ID generation strategies require an early INSERT to retrieve the ID; others pre-allocate IDs from a sequence before INSERT.

Therefore:

```java
entityManager.persist(order);
Long id = order.getId();
```

does not prove INSERT ran. The ID may be assigned while SQL remains pending.

Call `flush()` to synchronize the INSERT. Then clear and reload to verify the row.

Do not write tests tied to a specific ID strategy unless the test aims to verify that strategy. Even when IDENTITY emits INSERT earlier, explicit flush keeps intent consistent.

## 18. Testing Database Constraints with Flush

Unique constraint example:

```sql
ALTER TABLE customers
ADD CONSTRAINT uk_customers_email UNIQUE(email);
```

Test:

```java
entityManager.persist(new Customer("same@example.test"));
entityManager.flush();

entityManager.persist(new Customer("same@example.test"));

assertThatThrownBy(() -> entityManager.flush())
    .isInstanceOf(PersistenceException.class);
```

In real tests, the exception may be wrapped by Hibernate/Spring and the transaction marked rollback-only. Never continue using the Persistence Context after a persistence exception as if the transaction were still healthy.

If the constraint is configured `DEFERRABLE INITIALLY DEFERRED` on a supporting DB, violations may surface only at commit. Do not assert that every database error necessarily throws at `flush()`.

## 19. Flush Mode Affects SQL Timing

JPA defines flush modes, with AUTO typically as the default:

```java
entityManager.setFlushMode(FlushModeType.AUTO);
```

In AUTO, the provider may flush before queries when needed so queries see relevant pending changes. With COMMIT, the provider may defer flushing until commit per API/provider semantics.

Hibernate also has more granular modes and behaviors. When a test needs certainty that SQL executed before an assertion, **call explicit flush** instead of relying on auto-flush.

Do not change the flush mode for the whole test suite just to make one test pass. Flush mode is part of persistence semantics and can alter query results.

## 20. JPQL/HQL Bulk DML: Flush-Clear Has Special Significance

Bulk UPDATE/DELETE acts directly on database rows without updating individual managed entities in the Persistence Context.

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, id);

entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.id = :id
    """)
    .setParameter("status", "EXPIRED")
    .setParameter("id", id)
    .executeUpdate();

// order may still hold stale state in the Persistence Context.
```

After bulk DML, managed `order` entities can be stale. Test pattern:

```java
entityManager.flush();

int changed = entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.id = :id
    """)
    .setParameter("status", "EXPIRED")
    .setParameter("id", id)
    .executeUpdate();

assertThat(changed).isEqualTo(1);

entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, id);

assertThat(reloaded.getStatus()).isEqualTo("EXPIRED");
```

Flushing before a bulk query ensures pending changes in the Persistence Context sync before bulk SQL executes. Clearing after bulk DML discards stale managed entities. JPA bulk DML has specific persistence-context and lifecycle-callback semantics; do not assume bulk UPDATE runs entity listeners, cascades, or Envers auditing like managed entity updates.

## 21. Native SQL and JDBC Should Also Be Verified by Reloading

Native query:

```java
entityManager.createNativeQuery("""
    update purchase_orders
    set status = 'CANCELLED'
    where id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
```

Previously managed entities may still hold PAID. Tests need:

```java
entityManager.flush();
// native UPDATE
entityManager.clear();

PurchaseOrder actual =
    entityManager.find(PurchaseOrder.class, id);

assertThat(actual.getStatus()).isEqualTo("CANCELLED");
```

Native DML must specify explicit transaction/tenant predicates and sync the persistence context. Across multiple database connections/transactions, verify the appropriate visibility boundary.

## 22. Cascade and Orphan Removal

An aggregate:

```java
PurchaseOrder order = new PurchaseOrder(...);
order.addLine(new OrderLine(...));
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, order.getId());

assertThat(reloaded.getLines()).hasSize(1);
```

This test verifies cascade persist, owning side/foreign key, and collection reloading from the DB.

With orphan removal:

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, id);
order.removeLine(lineId);

entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded = entityManager.find(PurchaseOrder.class, id);
assertThat(reloaded.getLines())
    .noneMatch(line -> line.getId().equals(lineId));
```

This verifies the child is absent from the re-queried collection. To confirm the child row was physically DELETEd, add a JDBC query:

```sql
SELECT COUNT(*)
FROM order_lines
WHERE id = ?;
```

Expect count 0 inside the current transaction.

## 23. Lazy Relations: Do Not Accidentally Assert on the Old Object Graph

To confirm foreign key/association mappings after persistence:

```java
entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, id);

assertThat(reloaded.getCustomer().getId())
    .isEqualTo(expectedCustomerId);
```

If the relation is lazy, calling getters may emit a SELECT; the test must remain inside an open transaction. If the session closed, `LazyInitializationException` can occur, which is a separate fetch/lifecycle concern.

Separate verifying the saved foreign key, whether the association initializes, query counts, and post-transaction behavior. Do not lump every objective into a single assertion that obscures diagnostics.

## 24. Spring Data save() and Injected EntityManager

```java
@DataJpaTest
class OrderRepositoryPersistenceTest {

    @Autowired
    OrderRepository repository;

    @Autowired
    TestEntityManager testEntityManager;

    @Test
    void saveFlushClearReload() {
        PurchaseOrder order = new PurchaseOrder(
            "NEW",
            new BigDecimal("100.00")
        );

        PurchaseOrder saved = repository.save(order);
        testEntityManager.flush();

        Long id = saved.getId();
        testEntityManager.clear();

        PurchaseOrder reloaded =
            repository.findById(id).orElseThrow();

        assertThat(reloaded.getStatus()).isEqualTo("NEW");
    }
}
```

Do not inject a manually created real EntityManager and hold it across tests. Use Spring-managed proxies/`TestEntityManager` tied to the test context lifecycle.

## 25. Do TestEntityManager Helpers Replace Clear?

`TestEntityManager` provides helpers like `persistFlushFind()` in Spring Boot versions offering that API. Such helpers can persist, flush, and find an entity in a predefined sequence.

However, when the goal is **explicitly proving the Persistence Context no longer holds the old entity**, writing explicitly:

```java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

PurchaseOrder actual =
    entityManager.find(PurchaseOrder.class, order.getId());
```

is easier to read and verify. Do not assume a helper named `persistFlushFind` always clears the entire context unless its API contract states so; consult the Javadocs for your Spring Boot version.

## 26. Second-Level Cache Can Complicate Reload Tests

`clear()` only clears the **first-level Persistence Context**. It does not necessarily clear Hibernate's second-level cache or query cache.

If an entity is cached at the `SessionFactory` level:

```text
flush()
clear()   -> L1 empty
find()    -> may be served from L2 cache depending on mapping/config
```

The test may still get the right value without necessarily issuing a DB SELECT.

When you need to prove a real DB SELECT:

- Disable L2 cache for test entities/test profiles; or
- Evict the entity/region from L2 cache via appropriate APIs; or
- Use a direct JDBC query after flush; or
- Enable SQL logging/statistics and assert actual statements stably.

Example:

```java
entityManagerFactory.getCache()
    .evict(PurchaseOrder.class, id);

entityManager.clear();
PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, id);
```

JPA Cache API eviction semantics depend on the provider/cache implementation. To test cache behavior, write a separate dedicated test. Never clear production caches just to run a persistence test.

## 27. Query Cache Is Also Another Layer

Hibernate's query cache can store query results, often working alongside the second-level cache. `clear()` does not mean the query cache was cleared.

A basic persistence round-trip test usually needs no query cache. Keeping caches disabled in test profiles yields clearer behavior when production cache behavior is not the target.

## 28. Flush/Clear and Transaction Isolation

Within the same transaction, after flushing and clearing, that transaction can read back its own writes. This is standard read-your-own-writes behavior.

```text
Transaction A:
  INSERT order
  FLUSH
  CLEAR
  SELECT order -> sees row in A

Transaction B:
  SELECT order -> does not necessarily see row before A commits

Transaction A:
  COMMIT

Transaction B (new statement/transaction):
  SELECT order -> sees row per isolation semantics
```

Under READ COMMITTED, each statement in B after commit can usually see the new data. With repeatable read/snapshot isolation, a transaction B started before commit may keep using its older snapshot.

Therefore, visibility tests between transactions must control start/commit timing and isolation levels.

## 29. Do Not Use Sleep to Wait for Committed Data

A flawed test approach:

```java
service.saveOrder(order);
Thread.sleep(1000);
assertThat(repository.findById(id)).isPresent();
```

Sleeping does not guarantee a transaction committed, a message consumer finished, or another connection sees the row. It just slows tests down and remains flaky.

Wait for `Future`/`CompletionStage` completion, use explicit transaction boundaries, use latches/events with timeouts when testing async processing, or poll with explicit conditions when testing eventual consistency. Flush/clear only solves persistence-context visibility within the current transaction; it does not replace synchronization for async workflows.

## 30. Standard Operation Order for Scenarios

### Insert

```java
entityManager.persist(entity);
entityManager.flush();
entityManager.clear();
Entity actual = entityManager.find(Entity.class, id);
```

### Update Managed Entity

```java
Entity entity = entityManager.find(Entity.class, id);
entity.changeValue(newValue);
entityManager.flush();
entityManager.clear();
Entity actual = entityManager.find(Entity.class, id);
```

### Remove

```java
Entity entity = entityManager.find(Entity.class, id);
entityManager.remove(entity);
entityManager.flush();
entityManager.clear();
assertThat(entityManager.find(Entity.class, id)).isNull();
```

### Bulk DML

```java
entityManager.flush();
int affected = query.executeUpdate();
entityManager.clear();
Entity actual = entityManager.find(Entity.class, id);
```

### Native SQL/JDBC

```java
entityManager.flush();
// Execute native/JDBC DML.
entityManager.clear();
Entity actual = entityManager.find(Entity.class, id);
```

### DB-Generated Values

```java
entityManager.persist(entity);
entityManager.flush();
entityManager.clear();
Entity actual = entityManager.find(Entity.class, id);
assertThat(actual.getDatabaseGeneratedValue()).isNotNull();
```

Each template should be tailored to the specific mapping, transaction manager, and DB.

## 31. What Flush Does Not Do

Flush does not:

- Commit the transaction.
- Guarantee data is visible to other transactions.
- Remove managed objects from the Persistence Context.
- Refresh every entity's state from DB triggers/defaults.
- Guarantee external messages/emails were sent.
- Automatically fix stale entities after bulk DML.
- Replace database backups or durability policies.

Some database-generated values need refresh/generated-property mapping. External side effects need outbox/after-commit workflows. Bulk DML needs deliberate clear/refresh.

## 32. What Clear Does Not Do

Clear does not:

- Emit SQL for pending changes.
- Commit or roll back the transaction.
- Delete rows from the database.
- Clear L2/query caches.
- Close the EntityManager or JDBC connection.
- Null out Java references held in local variables.
- Change the tenant/schema of an already created Session.

To clean a Persistence Context after a batch chunk, clear can fit. To release resources, close the EntityManager/Session per lifecycle.

## 33. Error Testing: What If Flush Throws an Exception?

Duplicate key example:

```java
entityManager.persist(duplicate);

assertThatThrownBy(entityManager::flush)
    .isInstanceOf(RuntimeException.class);
```

After a persistence exception, the transaction may be marked rollback-only. Do not continue querying/saving in the same context to see if things are fine.

Safe pattern:

- Test exceptions in a dedicated test.
- Let the test transaction roll back.
- Or catch errors outside the transaction boundary and verify the transaction rolled back.
- Never reuse a failed context for normal persistence assertions.

Some errors only surface at commit (deferred constraints, transaction completion callbacks). Tests must assert at the exact right boundary.

## 34. How Do SQL Logging and Hibernate Statistics Help?

To confirm `clear()` caused a SELECT, enable SQL logging in the test profile or inspect Hibernate statistics.

Configuration example:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Never enable bind parameter TRACE in environments with sensitive data or production without strict log controls.

Statistics:

```java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);
Statistics statistics = sessionFactory.getStatistics();

statistics.clear();

// Run defined workload.
entityManager.persist(order);
entityManager.flush();
entityManager.clear();
entityManager.find(PurchaseOrder.class, id);

long statements = statistics.getPrepareStatementCount();
```

Statistics are usually `SessionFactory`-scoped and can be skewed by concurrent tests/threads. Use an isolated test context or measure deltas without concurrent workloads. SQL logging is diagnostic evidence; asserting exact SQL strings easily breaks across dialects/provider versions.

## 35. Flush Then Clear in Batch Processing Tests

A test creating many entities:

```java
for (int i = 0; i < 1000; i++) {
    entityManager.persist(new Customer("Customer " + i));

    if ((i + 1) % 100 == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}
```

This pattern limits Persistence Context growth while verifying chunks sync SQL.

However, if the test runs inside a single transaction:

- Flushes do not commit.
- Clears detach entities, yet the transaction remains open.
- Locks/log volume can still accumulate until commit.

If the goal is independent transaction chunks, give each chunk its own transaction boundary, not just clear.

## 36. Checking Data After Clear Can Still Hit L2 Cache

If you want to inspect the real DB via JDBC, querying with `JdbcTemplate` after flush is more direct:

```java
entityManager.flush();

String status = jdbcTemplate.queryForObject(
    "select status from purchase_orders where id = ?",
    String.class,
    id
);

assertThat(status).isEqualTo("PAID");
```

To verify ORM materialization, use clear then find. The two assertions complement each other:

- JDBC checks physical values.
- JPA reload checks mapping round trips.

You do not need both in every test; choose based on the goal to keep tests lean.

## 37. Testing Against a Real Database Vendor

Several critical differences:

- Constraint timing.
- Trigger/default behavior.
- Sequence/identity generation.
- Timestamp precision/time zones.
- Decimal precision/rounding.
- Locking/isolation.
- Native SQL and generated columns.

If production uses PostgreSQL, a `@DataJpaTest` running H2 can confirm basic mappings yet is insufficient for PostgreSQL-specific behavior.

Testcontainers lets you launch the real database vendor in integration tests. Match the production version and run real migrations before tests.

Skeleton example:

```java
@DataJpaTest
@Testcontainers
class PurchaseOrderPostgresTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void datasourceProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    TestEntityManager entityManager;

    @Test
    void reloadsFromPostgresAfterFlushAndClear() {
        PurchaseOrder order = new PurchaseOrder(
            "PAID",
            new BigDecimal("125.50")
        );

        entityManager.persist(order);
        entityManager.flush();
        Long id = order.getId();

        entityManager.clear();

        PurchaseOrder actual =
            entityManager.find(PurchaseOrder.class, id);

        assertThat(actual.getTotalAmount())
            .isEqualByComparingTo("125.50");
    }
}
```

This is a skeleton example. Projects need Testcontainers/JUnit dependencies, migration config, and preventing embedded datasources from overriding container properties. In newer Spring Boot versions, declaring service connections can be shorter; use the mechanism matching your project version.

## 38. Testing Transaction Boundaries Without Relying on Test Rollback

Some behaviors require real transactions: commit callbacks, deferred constraints, cross-transaction reads, isolation/snapshot visibility, and transactional event listeners.

A test method with `@Transactional` and default rollback does not verify these behaviors automatically. Use `TransactionTemplate` or Spring Test transaction controls to commit intentionally.

```text
Transaction A:
  persist
  flush
  commit

Transaction B:
  clear/new persistence context
  SELECT
  assert visible
```

When testing an async consumer, wait for the consumer to finish and read in a new transaction. `flush(); clear();` inside transaction A does not prove consumer B saw the row before commit.

## 39. Distinguishing Persistence Tests from Business Behavior Tests

A flush-clear test answers:

> How did mappings and the current transaction write data, and does reloading via ORM produce that state?

It does not automatically answer:

- Is the user authorized to create the Order?
- Is the transition NEW → PAID valid?
- Was the email sent?
- Did the outbox dispatcher publish?
- Did another transaction commit successfully?
- Does the API return the right DTO?

Those questions require corresponding service/security/integration tests. Do not cram every behavior into one persistence test.

## 40. Common Mistakes

| Mistake | Consequence |
|---|---|
| Only saving then asserting on old object | Only tests Java state |
| Flushing without clearing | Find can return the L1 managed instance |
| Clearing before flushing | Pending changes may detach without writing |
| Confusing flush with commit | Test mistakenly assumes data is durable |
| Using refresh instead of clear without understanding semantics | Local changes may be overwritten |
| Clearing while keeping old object references | Old objects still exist yet are detached |
| Testing only in same transaction | Does not prove cross-transaction visibility |
| Relying on `@DataJpaTest` default rollback | Does not test real commits |
| Ignoring L2/query cache | Reload may not emit a DB SELECT |
| Testing PostgreSQL triggers on H2 | Semantics differ from production |
| Reusing context after persistence exception | Transaction may be rollback-only |
| Bulk DML without clear | Managed entities can be stale |
| Native SQL without flushing first | Pending ORM changes may remain unsynced |
| Asserting only entity getters | Does not verify physical columns |
| Using sleep to wait for async commits | Slow and flaky tests |

## 41. Workflow for Choosing Verification Depth

```mermaid
flowchart TD
    A["Need to verify saved data?"] --> B{"Pending ORM changes?"}
    B -->|"Yes"| C["entityManager.flush()"]
    B -->|"No"| D["Ensure write source finished"]
    C --> E{"Need to reload entity via ORM?"}
    D --> E
    E -->|"Yes"| F["entityManager.clear()"]
    F --> G["find/query again and assert"]
    E -->|"Need to inspect DB column"| H["JDBC/native SELECT"]
    G --> I{"Need to prove another transaction sees it?"}
    H --> I
    I -->|"No"| J["End test; transaction may roll back"]
    I -->|"Yes"| K["Commit transaction A"]
    K --> L["Open transaction B"]
    L --> M["Reload and assert visibility"]
```

## 42. Exercise 1: Insert Then Reload

Create a `PurchaseOrder` with ID, status, and amount.

1. Persist entity.
2. Assert ID if the generation strategy allocates early.
3. Flush.
4. Clear.
5. Assert the old entity is no longer managed.
6. Find by ID.
7. Assert the new object is a different instance from the old object.
8. Assert status/amount match.

Explain why omitting clear can cause the test to test only the first-level cache.

## 43. Exercise 2: Dirty Checking and Update

1. Persist Order in status NEW.
2. Flush.
3. Find Order and change to PAID.
4. Flush.
5. Clear.
6. Reload.
7. Assert PAID.
8. Add a JDBC query reading the `status` column directly.

Try omitting flush and observe when SQL runs depending on transaction/flush mode.

## 44. Exercise 3: Proving Clear Before Flush Discards Pending State

In a dedicated test:

1. Persist a new entity.
2. Record the ID if already assigned.
3. Clear immediately without flushing.
4. Attempt finding again in the same transaction.
5. Observe whether the row was inserted depending on ID strategy/provider.
6. Compare with persist → flush → clear → find.

Do not write a generic assertion across all ID strategies based on INSERT timing; the goal is proving `clear()` is not `flush()`.

## 45. Exercise 4: Bulk UPDATE and Stale Persistence Context

1. Load an Order with status PAID.
2. Run a JPQL bulk UPDATE setting EXPIRED.
3. Read getter on the old object.
4. Observe the object may still return PAID.
5. Clear.
6. Reload and assert EXPIRED.
7. Try flushing before bulk DML when pending managed changes exist.

Explain why bulk DML does not automatically sync all managed instances.

## 46. Exercise 5: DB Defaults and Triggers

On a real DB vendor:

1. Create column `created_at DEFAULT CURRENT_TIMESTAMP`.
2. Map the column as DB-generated.
3. Insert entity.
4. Flush then clear.
5. Reload.
6. Assert the DB-generated timestamp.
7. Cross-check with JDBC SELECT.
8. Try the same test on an embedded DB and explain any differences.

## 47. Exercise 6: Commit and New Transaction

1. Create a test using `TransactionTemplate`.
2. Transaction A persists/flushes/commits an Order.
3. Transaction B re-queries the Order.
4. Assert state.
5. Add a `@DataJpaTest` using default rollback.
6. Compare the two tests and explain why flush-clear in a rollback test does not prove commit durability.

## 48. Exercise 7: L2 Cache

1. Enable L2 cache for Order.
2. Persist/flush.
3. Clear L1.
4. Reload and observe cache hit.
5. Evict entity or disable L2 in a test profile.
6. Reload and observe SQL.
7. Separate persistence round-trip tests from cache behavior tests.

## 49. Self-Check Questions

1. What is the Persistence Context?
2. Why can two finds for the same ID return the same object?
3. When does dirty checking operate?
4. What does flush do?
5. How does flush differ from commit?
6. What does clear do?
7. Does clear automatically flush?
8. Why flush before clear when verifying saved data?
9. Why might flushing without clearing fail to force a SELECT?
10. Is a detached entity still a Java object?
11. How does `detach(entity)` differ from `clear()`?
12. How does `refresh(entity)` differ from clear then find?
13. Does `saveAndFlush()` commit?
14. How does `@DataJpaTest` end transactions by default?
15. Why can a row present after flush disappear when the test ends?
16. Why can the same transaction read its own writes?
17. When is a second transaction needed?
18. How does `TransactionTemplate` help test commits?
19. What does `TestTransaction.flagForCommit()` do?
20. Why is JDBC SELECT useful alongside ORM reload?
21. Why might L2 cache keep clear-then-find from emitting a SELECT?
22. How does bulk DML affect managed entities?
23. Why flush before native/bulk DML?
24. Why clear after bulk DML?
25. When can DB deferred constraints fail?
26. Why can refresh lose local changes?
27. Does clear close the JDBC connection?
28. Does flush send emails or publish messages?
29. Why avoid sleep to wait for commits?
30. How do you test DB-generated defaults/triggers?

**Hints:** (1) entity management area; (2) identity map; (3) when flush syncs dirty state; (4) emits pending SQL; (5) flush does not end the transaction; (6) detaches all managed entities; (7) no; (8) avoid detaching pending changes; (9) L1 cache returns the old object; (10) yes, though detached; (11) one entity vs. whole context; (12) reload same instance vs. new context; (13) no; (14) usually rolls back; (15) uncommitted; (16) read-your-own-writes; (17) cross-transaction visibility; (18) successful callback leads to commit; (19) marks test transaction to commit; (20) reads physical columns; (21) L2/query cache; (22) can become stale; (23) SQL ordering; (24) discard stale managed state; (25) commit; (26) refresh overwrites state; (27) no; (28) no; (29) gives no synchronization guarantee; (30) flush, clear, reload, and/or JDBC.

## 50. Principles to Remember

1. **Persist/save does not mean SQL has executed.** Hibernate typically uses write-behind and dirty checking.
2. **Flush syncs pending changes to the database within the current transaction.** It does not commit.
3. **Clear detaches all managed entities.** It does not flush, commit, roll back, or close connections.
4. **The basic verification order is flush → clear → reload → assert.** Never clear before pending changes sync.
5. **Clear prevents the first-level cache from returning the old object.** The old Java object remains in memory, yet detached.
6. **Refresh differs from clear then find.** Refresh overwrites state on the same managed instance.
7. **`saveAndFlush()` still neither commits nor auto-clears.**
8. **JDBC SELECT can verify physical columns**, while ORM reload verifies mapping round trips.
9. **`@DataJpaTest` normally rolls back the transaction at test end.** Flush-clear in the same transaction does not prove other transactions see committed data.
10. **To test cross-transaction visibility, commit the write transaction and read in a new transaction.**
11. **L2/query caches are separate layers.** Clearing L1 does not necessarily force a database SELECT.
12. **Bulk/native DML can leave managed entities stale.** Flush before and clear/refresh after per required semantics.
13. **Database-generated defaults, triggers, and deferred constraints need testing on a matching DB vendor.**
14. **After a persistence exception, do not keep using a transaction/context that may be rollback-only.**
15. **Flush-clear tests verify persistence state; they do not replace business, security, async, or commit-boundary tests.**

The purpose of flush-then-clear is not calling two extra APIs out of habit. The goal is **establishing a clear boundary between Hibernate-managed Java state and data synchronized to the database**. Reloading after clear lets tests verify mappings, dirty checking, cascades, bulk updates, and database-generated values without being masked by the first-level cache. When commit or another transaction is also in question, create a second transaction boundary to verify the exact property required.

### Official References

- [Hibernate ORM User Guide — Flushing](https://docs.hibernate.org/orm/current/userguide/html_single/#flushing)
- [Hibernate ORM User Guide — Persistence Context](https://docs.hibernate.org/orm/current/userguide/html_single/#architecture)
- [Hibernate ORM Javadocs — Session](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/Session.html)
- [Jakarta Persistence API — EntityManager](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/entitymanager)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
- [Spring Boot Reference — Testing Spring Data JPA](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Framework Javadocs — TestTransaction](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/context/transaction/TestTransaction.html)
- [Spring Framework Javadocs — TransactionTemplate](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionTemplate.html)
- [Testcontainers for Java](https://java.testcontainers.org/)
