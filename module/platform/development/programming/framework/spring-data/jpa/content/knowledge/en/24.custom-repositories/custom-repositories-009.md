# Combining JPA and JDBC in the same transaction

A repository can use JPA for mapping, lifecycle, and entity queries, yet need JDBC for a specialized SQL statement: conditional updates, batch operations, or database features JPQL cannot conveniently express. Both access paths can participate in the same local transaction if configured on the same resource and transaction management mechanism.

The tricky part is not just adding `JdbcTemplate`. JPA holds state in the persistence context and may not have sent SQL yet, while JDBC executes directly against the database. After JDBC runs, already-loaded entities are also not automatically updated to reflect the new data.

This lesson designs a repository fragment that updates inventory using both JPA and JDBC, then tests commit/rollback and entity consistency. Examples assume Spring Boot 3.x, Hibernate, a single relational datasource, and an appropriate `JpaTransactionManager`.

## 1. When do you need to combine both access paths?

| Task | Option to evaluate |
|---|---|
| Standard CRUD and entity associations | Standard JPA/repository |
| Simple queries expressible in JPQL | `@Query` or derived query |
| Complex queries requiring target SQL | Native query or JDBC depending on mapping needs |
| Conditional update needing affected row count | JPQL bulk update or explicit-contract JDBC |
| Very large data import not needing full entity lifecycle | Suitable JDBC batch/staging/bulk load |

Do not switch an operation to JDBC merely because it is slow without measuring the cause. N+1 queries, missing indexes, overly long transactions, or inappropriate fetching are not fixed by changing the access API.

When choosing to combine them, document clearly which parts need managed entities and which parts intentionally go straight to SQL.

## 2. Conditions to truly share one transaction

In the single-database model of this lesson:

1. `EntityManagerFactory` and `JdbcTemplate` use the same managed datasource/resource.
2. Transactions are opened by the `JpaTransactionManager` bound to that `EntityManagerFactory`.
3. The provider's `JpaDialect` supports exposing the JDBC `Connection` from the JPA transaction.
4. JDBC acquires connections through a Spring transaction-aware mechanism, such as `JdbcTemplate`.
5. Calls run within the same transaction/thread scope under the imperative model in use.

`JpaTransactionManager` supports direct JDBC access on the same datasource and supplies the connection from `EntityManager` through the appropriate integration mechanism. [JpaTransactionManager API](https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/orm/jpa/JpaTransactionManager.html)

Merely having the same JDBC URL is not enough. Two independent pools/datasources, two separate transaction managers, or a connection acquired outside Spring's mechanism can create separate transactions.

Do not create a separate `JdbcTransactionManager` for the JDBC part and assume two `@Transactional` annotations will coordinate an atomic commit with JPA. Multiple independent transactional resources are a different problem requiring a suitable coordination mechanism.

## 3. JdbcTemplate keeps connection acquisition and release in the right layer

In a Spring application using a managed datasource, `JdbcTemplate` coordinates with resource synchronization. It does not require business code to manually commit or roll back connections on every statement.

Prefer:

```java
jdbcTemplate.update(
        "update inventory_item set available_quantity = ? where sku = ?",
        quantity,
        sku);
```

Avoid manually opening a new connection with `DriverManager`, flipping auto-commit, or calling `commit()` inside a method participating in a Spring transaction.

If low-level connection APIs must be used, use `DataSourceUtils` or an appropriate transaction-aware mechanism along with proper resource-release rules. Spring templates handle this lookup for the application. [Synchronizing resources with transactions](https://docs.spring.io/spring/reference/7.0/data-access/transaction/tx-resource-synchronization.html)

An imperative transaction normally binds resources to the current thread. Offloading JDBC to a new thread or `@Async` does not carry the caller's JPA transaction along. Similarly, `REQUIRES_NEW` creates a separate boundary; it is no longer an atomic unit together with the outer transaction.

## 4. Two consistency issues to handle separately

```text
JPA thay đổi entity trong bộ nhớ
  → cần flush trước khi JDBC phụ thuộc thay đổi đó

JDBC thay đổi database
  → cần đồng bộ lại entity/cache mà JPA đang giữ
```

| Direction | Potential bug | Mechanism to evaluate |
|---|---|---|
| JPA → JDBC | JDBC misses pending INSERT/UPDATE | `EntityManager.flush()` at a clear boundary |
| JDBC → JPA | `findById` returns stale entity from context | `refresh`, or flush/clear then reload per design |
| JDBC → optimistic locking | Version not updated/checked | SQL manages version per contract |
| JDBC → lifecycle/cache | Callbacks do not run, stale cache | Explicit auditing/invalidation when needed |

Sharing a connection solves DB data atomicity, yet does not automatically synchronize in-memory copies.

## 5. Business example and inventory entity

Suppose reserving inventory needs to:

- Record the reservation request reference via the entity.
- Decrement quantity via a conditional SQL statement so it never goes negative.
- Increment version and return a consistent snapshot.
- If any step fails, roll back everything.

Illustrative entity:

```java
package com.example.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_item")
public class InventoryItem {
    @Id
    @Column(name = "sku", nullable = false, length = 40)
    private String sku;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Column(name = "last_reservation_ref", length = 80)
    private String lastReservationReference;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public InventoryItem(String sku, int initialQuantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (initialQuantity < 0) {
            throw new IllegalArgumentException("initialQuantity must not be negative");
        }
        this.sku = sku;
        this.availableQuantity = initialQuantity;
    }

    public void recordReservationReference(String reference) {
        if (reference == null || reference.isBlank()) {
            throw new IllegalArgumentException("reference is required");
        }
        this.lastReservationReference = reference;
    }

    public String getSku() {
        return sku;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public String getLastReservationReference() {
        return lastReservationReference;
    }

    public Long getVersion() {
        return version;
    }
}
```

Illustrative schema:

```sql
create table inventory_item (
    sku varchar(40) primary key,
    available_quantity integer not null,
    last_reservation_ref varchar(80),
    version bigint not null,
    constraint ck_inventory_quantity_nonnegative check (available_quantity >= 0)
);
```

The DB check is an additional protection layer. The last reference is neither a full audit ledger nor a complete idempotency mechanism; real reservation systems may require a reservation table, unique keys, and dedicated retry rules.

## 6. Defining the repository fragment

Returned result:

```java
package com.example.inventory;

public record ReservationSnapshot(
        String sku,
        int availableQuantity,
        String reservationReference,
        Long version) {
}
```

Capability interface:

```java
package com.example.inventory;

public interface InventoryOperations {
    ReservationSnapshot reserve(String sku, int quantity, String reference);
}
```

Repository:

```java
package com.example.inventory;

import org.springframework.data.jpa.repository.JpaRepository;

public interface InventoryRepository
        extends JpaRepository<InventoryItem, String>, InventoryOperations {
}
```

The fragment keeps inventory-specific SQL outside a generic base repository. Other entities do not receive an extra `reserve` method that makes no sense for them.

## 7. Implementation coordinating flush, JDBC, and refresh

```java
package com.example.inventory;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityNotFoundException;
import jakarta.persistence.PersistenceContext;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;

public class InventoryOperationsImpl implements InventoryOperations {
    @PersistenceContext
    private EntityManager entityManager;

    private final JdbcTemplate jdbcTemplate;

    public InventoryOperationsImpl(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Override
    @Transactional
    public ReservationSnapshot reserve(String sku, int quantity, String reference) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        InventoryItem item = entityManager.find(InventoryItem.class, sku);
        if (item == null) {
            throw new EntityNotFoundException("inventory item not found");
        }

        item.recordReservationReference(reference);
        entityManager.flush();
        Long expectedVersion = item.getVersion();

        int updated = jdbcTemplate.update("""
                update inventory_item
                set available_quantity = available_quantity - ?,
                    version = version + 1
                where sku = ?
                  and available_quantity >= ?
                  and version = ?
                """,
                quantity,
                sku,
                quantity,
                expectedVersion);

        if (updated != 1) {
            throw new IllegalStateException("reservation could not be applied");
        }

        entityManager.refresh(item);
        return new ReservationSnapshot(
                item.getSku(),
                item.getAvailableQuantity(),
                item.getLastReservationReference(),
                item.getVersion());
    }
}
```

Under standard fragment conventions, the implementation takes the interface name plus the `Impl` suffix and sits within the repository's discovery scope. If the project changed the postfix or registers fragments differently, use the corresponding configuration.

The example assumes one datasource, one `JpaTransactionManager`, and a properly configured `JdbcTemplate`. The method has a write transaction; if a suitable service transaction already exists, it joins that transaction.

In a multi-datasource project, the constructor must receive the matching `JdbcTemplate` and `@PersistenceContext` must name the right persistence unit. A default template pointing to the wrong pool can invalidate all assumptions above.

## 8. Why flush before JDBC?

`recordReservationReference` only mutates state on the entity. Without flushing, JPA may not yet have sent the UPDATE for `last_reservation_ref` and version before the JDBC statement runs.

In the example, flushing serves two goals:

1. Write pending JPA state before the direct SQL operation.
2. Obtain the current version managed by the provider after that JPA step.

Do not expect Hibernate to detect a `JdbcTemplate` update/query and auto-flush under the same rules as a JPQL query. `JdbcTemplate` does not know about pending entities in the persistence context.

Flushing applies to pending changes across the context, not just one field of the item under consideration. Hence understand unit-of-work boundaries; do not scatter aimless flushes across every helper.

Flush does not commit. If JDBC updates zero rows and the method throws an exception, the just-flushed reference change still belongs to the same transaction and rolls back with it.

## 9. Why refresh after JDBC?

JDBC decremented the quantity and incremented the version in the table, yet `item` remains a managed object holding pre-SQL state. Another `find` with the same ID in the same context can return that same object without re-reading the row.

`refresh(item)` reloads DB state into the managed instance. It can overwrite unsynchronized changes on the entity, so call it only after handling changes that must be preserved. Jakarta Persistence clearly specifies refresh's overwriting semantics. [Refreshing an entity instance](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

Other options:

| Approach | Fits when | Trade-off |
|---|---|---|
| Refresh specific entity | Few entities and affected objects are known | Extra DB read, can overwrite unsaved state |
| Flush then clear and reload | Bulk SQL affects many entities | Detaches whole context, must manage references and other state |
| Run JDBC flow before loading entities | Unit-of-work order can be arranged | Must keep service contract clear |
| Return DTO from SQL | No need to continue using managed entities | Still must handle previously loaded entities/caches if any |

Do not call `clear` before `flush` and expect dirty data to be saved. Nor should you treat `refresh` as valid on an unmanaged or already detached entity.

## 10. Version in direct SQL must be designed explicitly

`@Version` lets the provider manage optimistic locking on JPA update paths. `JdbcTemplate` does not read that annotation automatically to add predicates or increment the version.

In the SQL example:

```text
WHERE version = expectedVersion
SET version = version + 1
```

The two clauses serve two goals:

- The version predicate guards the state expectation the operation relies on.
- Incrementing the version ensures stale copies are detected on subsequent optimistic-lock writes.

Afterward, `refresh` synchronizes the new version onto the held entity. Skipping this sync can cause a later JPA flush to use the old version and trigger optimistic locking errors or unintended behavior.

Some conditional update operations that do not depend on prior full state may choose a different concurrency contract. Still, state clearly what omitting `expectedVersion` means; do not assume raw SQL gets the same protection as `EntityManager` automatically.

Zero affected rows can result from insufficient inventory, a missing row, or a version mismatch under the specific predicates. If the API needs detailed classification, design an explicit distinction rather than treating every zero as one single cause.

## 11. Selecting the right transaction manager and datasource

In a single-datasource Spring Boot application with Hibernate, auto-configuration normally supplies the right `JpaTransactionManager` and `JdbcTemplate`. Verify the actual beans rather than only inspecting installed dependencies.

If configuring manually with Hibernate, the transaction manager bean can be written as:

```java
@Bean
JpaTransactionManager transactionManager(
        EntityManagerFactory entityManagerFactory,
        DataSource dataSource) {
    JpaTransactionManager manager = new JpaTransactionManager(entityManagerFactory);
    manager.setDataSource(dataSource);
    manager.setJpaDialect(new HibernateJpaDialect());
    return manager;
}
```

The snippet needs the corresponding imports from `jakarta.persistence`, `javax.sql`, `org.springframework.orm.jpa`, and `org.springframework.orm.jpa.vendor`, along with `EntityManagerFactory`/`JdbcTemplate` configured on that same datasource. This illustrates manual configuration for Hibernate, not a requirement to add a duplicate bean alongside Boot's auto-configuration.

With multiple transaction managers, specify the use case's manager and related datasource/template using appropriate qualifiers/configuration. An unqualified annotation may pick differently from what you intended if the project replaced the default bean.

Never call `connection.commit()` inside a fragment. Committing belongs to the enclosing transaction boundary, not an individual JDBC statement.

## 12. Rollback must be proved with data

Under standard Spring configuration, unchecked exceptions exiting a transactional boundary trigger rollback. JdbcTemplate's `DataAccessException` is unchecked; checked exceptions or customized rules require matching rollback policies.

Common mistakes that break desired atomicity:

- Catching JDBC exceptions and returning a success response.
- Running JDBC on another datasource/connection already in auto-commit mode.
- Calling a transactional method via self-invocation outside the proxy and assuming a transaction opened.
- Moving part of the work onto another thread.
- Using `REQUIRES_NEW` for one branch while expecting it to roll back with the outer transaction.

Do not check only that "an exception was thrown." Verify that both JPA and JDBC changes reverted to pre-transaction state in a fresh read.

After a DB error fails a transaction, do not continue reusing the same transaction as a retry mechanism. Perform bounded retries at an appropriate boundary with a fresh context and clear idempotency rules.

## 13. Testing commit/rollback outside a test-managed transaction

The following integration test example assumes a configured test datasource/schema. It uses `TransactionTemplate` to explicitly drive transactions, preventing an automatic test transaction from masking the boundary under verification.

```java
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class MixedJpaJdbcTransactionTest {
    @Autowired
    InventoryRepository repository;

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Autowired
    PlatformTransactionManager transactionManager;

    TransactionTemplate transactions;
    String sku;

    @BeforeEach
    void seedCommittedItem() {
        transactions = new TransactionTemplate(transactionManager);
        sku = "SKU-" + UUID.randomUUID();
        transactions.executeWithoutResult(status ->
                repository.save(new InventoryItem(sku, 10)));
    }

    @AfterEach
    void cleanUp() {
        if (sku != null) {
            transactions.executeWithoutResult(status ->
                    jdbcTemplate.update("delete from inventory_item where sku = ?", sku));
        }
    }

    @Test
    void commitsJpaAndJdbcChangesTogether() {
        ReservationSnapshot result = transactions.execute(status ->
                repository.reserve(sku, 4, "R-COMMIT"));

        assertThat(result).isNotNull();
        assertThat(result.availableQuantity()).isEqualTo(6);
        assertThat(result.reservationReference()).isEqualTo("R-COMMIT");

        assertThat(jdbcTemplate.queryForObject(
                "select available_quantity from inventory_item where sku = ?",
                Integer.class, sku)).isEqualTo(6);
        assertThat(jdbcTemplate.queryForObject(
                "select last_reservation_ref from inventory_item where sku = ?",
                String.class, sku)).isEqualTo("R-COMMIT");
    }

    @Test
    void rollsBackBothPathsAfterSuccessfulSql() {
        assertThatThrownBy(() -> transactions.executeWithoutResult(status -> {
            repository.reserve(sku, 4, "R-ROLLBACK");
            assertThat(jdbcTemplate.queryForObject(
                    "select available_quantity from inventory_item where sku = ?",
                    Integer.class, sku)).isEqualTo(6);
            throw new IllegalStateException("force rollback after both writes");
        }))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("force rollback after both writes");

        assertThat(jdbcTemplate.queryForObject(
                "select available_quantity from inventory_item where sku = ?",
                Integer.class, sku)).isEqualTo(10);
        assertThat(jdbcTemplate.queryForObject(
                "select last_reservation_ref from inventory_item where sku = ?",
                String.class, sku)).isNull();
    }
}
```

The test must use the `JpaTransactionManager` of the target datasource. If multiple managers exist, inject with a qualifier instead of letting a generic type be resolved unintentionally.

After rollback, JDBC queries execute outside the ended transaction to inspect durable data, not relying on old objects. Cleanup uses an explicit transaction because this test disables automatic rollback for cleaning committed fixtures.

In addition to the assertions above, re-read the entity in a fresh transaction to verify quantity/version and test concurrent update scenarios. Do not hard-assert version as a specific constant if what matters is proper increment and synchronization.

## 14. Caches and entity callbacks do not automatically follow JDBC

Direct JDBC does not trigger JPA entity callbacks, entity listeners, or Spring Data JPA auditing the way normal entity updates do.

In the example, JPA callbacks can fire for flushing the reference. Decrementing inventory via JDBC does not automatically trigger corresponding callbacks. If quantity changes must also be audited, design explicit audit/outbox/DB triggers or a suitable recording mechanism.

Similarly:

- `clear` handles only the current first-level persistence context.
- Second-level cache or query cache may still hold stale data.
- Other application instances are not notified merely because `JdbcTemplate` ran inside the transaction.

The example assumes no second-level/query cache is relied on for this inventory state. If the system uses caches, design synchronization/invalidation timed with commit and scoped properly. An arbitrary evict before commit can still allow another reader to re-populate stale data.

Do not use "same transaction" as an excuse to ignore caching or auditing; DB atomicity and copy consistency are two related yet distinct requirements.

## 15. Specialized operation variants

### JDBC reading data just created by JPA

If JPA just persisted an entity, call `flush` before a JDBC statement depending on that row. An assigned ID alone does not prove INSERT was already sent.

### JDBC updating many rows

Refreshing every entity one by one may be unsuitable. Consider running bulk operations before loading affected entities, or flushing/clearing at a service-managed boundary.

### JDBC reading projections

Returning DTOs/projections directly can avoid creating many managed entities. If the query needs to see pending JPA changes in the same transaction, still account for flushing.

### Stored procedures or DB-specific features

Check whether a procedure commits on its own, opens a separate transaction, or modifies tables held by the context. Do not assume every callable SQL preserves the application's local transaction contract.

### JDBC batching in the same transaction

Batching is a way to send/execute multiple statements, not per-batch committing. Keep JPA flush policy, mid-batch failures, and full unit-of-work rollback clear.

## 16. Isolation and concurrency remain part of the DB contract

Sharing a transaction does not mean every other reader sees changes immediately. Visibility depends on database isolation and commit.

An `UPDATE ... WHERE available_quantity >= ?` statement puts the check and decrement in one SQL statement. However, the whole use case still needs to consider:

- Versioning or locking when relying on previously read state.
- Lock ordering across multiple SKUs to reduce deadlocks.
- Bounded retries for deadlocks/optimistic locks.
- Idempotency when clients do not know whether an earlier reservation committed.
- Data constraints such as non-negative quantities.

Do not run an extra SELECT beforehand and assume it eliminates races between SELECT and UPDATE. If a different locking mechanism is needed, pick based on workload and verify with two independent transactions.

## 17. Verification matrix to have

| Case | What to verify |
|---|---|
| JPA dirty then JDBC read/update | Flush happens at the required boundary |
| JDBC update succeeds | Entity is refreshed or state managed per policy |
| Insufficient inventory | Failed reservation's JPA changes are not kept |
| Exception after both writes | Both JPA and JDBC data roll back |
| Successful commit | Fresh readers see both parts of the change |
| Concurrent version change | Stale state is not overwritten outside contract |
| Multiple datasources | Template/EntityManager/manager share intended resource |
| With caching | Readers do not receive stale data outside policy |
| With auditing | Direct SQL is recorded per design |
| Retries | Same business intent does not reserve twice |

To truly verify, use the target database and real transaction boundaries. A unit test mocking both `EntityManager` and `JdbcTemplate` proves only desired call order, not that they share a connection or roll back together.

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Same URL on two datasources treated as one transaction | JDBC may auto-commit or use a different resource | Verify resource config and transaction-aware lookup |
| Creating two local managers for the two paths | Commit/rollback not atomic as expected | Use one shared manager suited to JPA+JDBC on one datasource |
| Not flushing before JDBC | SQL misses pending changes or uses stale version | Place flush at coordination boundary |
| `findById` after JDBC treated as reload | Returns stale entity from context | Refresh or clear/load intentionally |
| Refreshing before keeping dirty changes | Unsaved state lost | Flush parts to keep beforehand |
| JDBC ignores version | Stale entities can overwrite or trigger confusing errors | Manage version/concurrency explicitly in SQL |
| Catching errors and returning success | Transaction may fail to roll back as business requires | Let error exit boundary or mark rollback per design |
| Offloading JDBC to Async | Loses thread-bound transaction | Keep on same thread or design separate units of work |
| Assuming ORM auditing/caches auto-update | Missing audits or reading stale state | Design explicitly for direct SQL paths |
| Test only throws exception without reading DB afterward | Has not proved both paths rolled back | Inspect committed state at a fresh boundary |

## 19. Practice exercise

Using the inventory example in a test environment:

1. Confirm `JpaTransactionManager`, `EntityManagerFactory`, and `JdbcTemplate` share the same datasource.
2. Complete a reservation and verify quantity/reference/version via both JPA and JDBC.
3. Omit `refresh` in a lab branch to observe the entity retaining stale state, then restore it.
4. Trigger an error after JDBC succeeds and verify all changes roll back.
5. Try a quantity exceeding inventory and confirm the JPA reference is not saved alone.
6. Run two transactions competing for one SKU and document error/retry policy.
7. Assess what must be added if caching is enabled or full auditing is required.

Do not rely solely on printing connection objects or seeing transaction annotations. Data results and rollback observed from fresh reads are the crucial verification.

## 20. Completion criteria

After this lesson, you should be able to:

- State the exact conditions for JPA and JDBC to join one local transaction.
- Use `JdbcTemplate` with the matching datasource and transaction manager.
- Flush JPA before direct SQL when data dependencies exist.
- Synchronize entities after JDBC, understanding `refresh` vs. `clear`.
- Keep version, concurrency, and affected-row-count contracts explicit.
- Test real commit/rollback, not just method call ordering.
- Identify which parts of JDBC do not automatically join ORM callbacks, auditing, and caches.
- Choose fragments/services with clear responsibilities to encapsulate specialized operations.

Combining JPA and JDBC is helpful when each tool handles the work it suits. Correctness comes from one unified transaction paired with clearly designed flush boundaries, state synchronization, and rollback verification.
