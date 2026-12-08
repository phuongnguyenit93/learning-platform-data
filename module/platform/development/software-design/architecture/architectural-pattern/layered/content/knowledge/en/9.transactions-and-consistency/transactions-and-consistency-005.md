# Controlling Concurrent Writes with Optimistic Locking and Pessimistic Locking

When multiple requests simultaneously read and then update the same data, execution order can lose changes or produce invalid state. For example, two staff members edit a product's inventory quantity at the same time; if both read 10 and then write 8 and 7 respectively, the final result may be 7 even though both changes were calculated from the same initial state. This is a form of lost update.

In layered architecture, the application layer coordinates use cases and transaction boundaries; the data access layer uses JPA and database mechanisms to detect or prevent concurrent writes. Two common strategies are **optimistic locking** and **pessimistic locking**. They solve the same class of problems with different coordination approaches: optimistic locking detects conflicts at write time, whereas pessimistic locking acquires a lock on data before making changes.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at learning how to organize software using layered architecture. Examples use Java, Spring, and JPA for illustration. Choosing a strategy depends on contention levels, transaction duration, consistency requirements, and the use case's retry tolerance; no single option fits every system.

## 1. Why Is Concurrency Control Needed for Writes?

Suppose a product has `availableQuantity = 10`. Two concurrent requests want to deduct quantities:

~~~text
Time        Transaction T1                   Transaction T2
---------   ------------------------------   ------------------------------
t1          Read availableQuantity = 10
t2                                           Read availableQuantity = 10
t3          Compute 10 - 2 = 8
t4                                           Compute 10 - 3 = 7
t5          Write availableQuantity = 8
t6                                           Write availableQuantity = 7
~~~

If both writes succeed without proper control, the later write can overwrite the earlier result. The system ends up with 7, even though the total quantity deducted across both requests is 5 and the correct remaining quantity should be 5. One transaction lost the other transaction's update.

This is a concurrency problem, not merely an input validation bug. Each request may be valid when checked individually, yet together they produce an incorrect outcome. Transactions group operations into an atomic unit, but `@Transactional` alone does not automatically solve every kind of concurrent write. You must select isolation levels, locks, version checks, or update statements tailored to the invariant being protected.

## 2. Optimistic Locking — Detecting Conflicts at Write Time

Optimistic locking assumes conflicts occur infrequently. Multiple transactions can read the same record without holding an exclusive lock throughout processing. At write time, the system checks whether the data is still at the version the transaction originally read. If another transaction updated it first, the stale write is rejected.

In JPA, the common approach is adding a version field annotated with `@Version`:

~~~java
@Entity
@Table(name = "products")
public class ProductEntity {
    @Id
    private UUID id;

    @Column(nullable = false)
    private int availableQuantity;

    @Version
    private long version;

    protected ProductEntity() {}
}
~~~

The application does not manually increment or assign the version value. The JPA provider manages this field. Upon reading, the persistence context records the current version. When updating, the provider issues a statement equivalent to:

~~~sql
UPDATE products
SET available_quantity = ?, version = version + 1
WHERE id = ? AND version = ?
~~~

If the statement updates zero rows because the version has changed, the provider detects a conflict and throws an optimistic locking error, typically represented as JPA's `OptimisticLockException` or a Spring-translated exception like `OptimisticLockingFailureException`.

### 2.1. Illustrating Two Competing Transactions

Suppose a record starts at version 12:

~~~text
T1 reads quantity=10, version=12
T2 reads quantity=10, version=12

T1 updates quantity=8 where version=12
   -> update succeeds, version becomes 13

T2 updates quantity=7 where version=12
   -> no rows match version=12
   -> optimistic locking conflict occurs
~~~

Thanks to the version check, T2 cannot silently overwrite T1's change. The application can ask the user to reload data, merge changes, or retry the entire use case under a safe policy.

### 2.2. Updating Entities in Spring Data JPA

A repository can declare product lookup:

~~~java
public interface ProductJpaRepository
        extends JpaRepository<ProductEntity, UUID> {
}
~~~

The application layer executes changes inside a transaction:

~~~java
@Service
public class ReduceStockService {
    private final ProductJpaRepository products;

    public ReduceStockService(ProductJpaRepository products) {
        this.products = products;
    }

    @Transactional
    public void reduce(UUID productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        ProductEntity product = products.findById(productId)
            .orElseThrow(() -> new ProductNotFoundException(productId));

        if (product.getAvailableQuantity() < quantity) {
            throw new InsufficientStockException(productId);
        }

        product.setAvailableQuantity(
            product.getAvailableQuantity() - quantity
        );
        // The entity is managed; JPA dirty checking writes the change.
    }
}
~~~

This code assumes the entity has suitable getters and setters. When the transaction flushes or commits, JPA checks the version. If another transaction has updated the same entity, the current transaction may fail with an optimistic locking exception. Calling `save()` is not strictly necessary for an entity already managed in the persistence context; dirty checking detects the modification. Calling `save()` may still be valid depending on the repository abstraction, but it is not a prerequisite for JPA to persist a managed entity.

### 2.3. Handling Conflicts and Retries

Optimistic locking detects conflicts rather than resolving them automatically. When an error occurs, the current transaction usually cannot proceed as if nothing happened. To retry, catch the error at a boundary outside the transaction, start a new transaction, reload the latest state, and recompute the entire business logic.

Do not simply re-invoke `save()` with the stale entity, because that entity may still carry the old version and its business decision was based on stale data. In the inventory example, the retry must read the fresh quantity, check whether stock is sufficient, and only then deduct the quantity.

Retrying is only appropriate if the operation can be safely re-executed. Use bounded retry counts, increasing delays, and jitter if multiple clients contend concurrently. If after reloading, the quantity is no longer sufficient, the proper outcome is rejecting the order rather than continuing to retry.

## 3. Pessimistic Locking — Locking Before Updating

Pessimistic locking assumes conflicts are likely enough to require locking data before reading or writing. A transaction asks the database to lock the relevant rows; other transactions seeking a conflicting lock typically must wait, or receive a timeout if they cannot wait long enough.

In JPA, commonly used lock modes include:

- `PESSIMISTIC_READ`: requests a lock preventing other transactions from modifying the locked data while the current transaction is reading.
- `PESSIMISTIC_WRITE`: requests a write lock preventing other transactions from acquiring conflicting locks and updating the row until the transaction finishes.
- `PESSIMISTIC_FORCE_INCREMENT`: requests a write lock and increments the version of a versioned entity; useful when representing a version-level change even if no business fields change.

Providers map lock modes to database-specific mechanisms. Read locks may be implemented differently depending on the DBMS; do not assume every database uses the exact same SQL statement or locking behavior. Actual locks may also affect related rows depending on the query, relationships, and lock scope.

### 3.1. Declaring Write Locks in Spring Data JPA

Example repository fetching a product with `PESSIMISTIC_WRITE`:

~~~java
public interface ProductJpaRepository
        extends JpaRepository<ProductEntity, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select p from ProductEntity p where p.id = :id")
    Optional<ProductEntity> findByIdForUpdate(@Param("id") UUID id);
}
~~~

The application layer calls the method within a transaction:

~~~java
@Transactional
public void reduce(UUID productId, int quantity) {
    ProductEntity product = products.findByIdForUpdate(productId)
        .orElseThrow(() -> new ProductNotFoundException(productId));

    if (quantity <= 0 || product.getAvailableQuantity() < quantity) {
        throw new InsufficientStockException(productId);
    }

    product.setAvailableQuantity(
        product.getAvailableQuantity() - quantity
    );
}
~~~

The transaction holds the lock until commit or rollback. Another transaction needing a conflicting lock on the same row may have to wait. Hence, reading, checking, and updating belong in the same transaction boundary. If you lock and read in one transaction and end it before updating, concurrency protection is lost.

### 3.2. Timeouts, Deadlocks, and Lock Hold Duration

Pessimistic locking can cause transactions to wait. If T1 locks row A and waits for row B, while T2 locks row B and waits for row A, the two transactions can create a deadlock. Databases typically detect deadlocks and abort one transaction to break the wait cycle.

Measures to reduce risk:

- Keep transactions short; do not call external HTTP services, send emails, or wait for users while holding locks.
- If multiple rows must be locked, acquire locks in a consistent order across all execution paths.
- Lock only the necessary rows for only the necessary duration.
- Configure appropriate timeouts so requests do not wait indefinitely.
- Monitor lock wait times, deadlocks, and rollback rates in production.

JPA supports the `jakarta.persistence.lock.timeout` hint in milliseconds in appropriate contexts. Providers or databases may have limitations in supporting this hint, so verify real behavior on the target deployment system. Timeouts do not replace designing short transactions and consistent lock ordering.

## 4. Comparing Optimistic Locking and Pessimistic Locking

| Criterion | Optimistic Locking | Pessimistic Locking |
|---|---|---|
| How it works | Detects changed data at write time | Locks data before operating on it |
| Conflicts | Transactions can read concurrently; one write may be rejected | Transactions seeking conflicting locks usually wait or time out |
| Primary overhead | Version checking and handling retries/conflicts | Lock hold times, lock waiting, deadlocks |
| Best suited for | Read-heavy, write-light workloads, low contention, or acceptable conflicts | High write contention where operations on specific rows must be serialized |
| User experience | May require reloading or retrying | May increase latency due to lock waits |
| Key considerations | Retries must reload and recompute business logic | Transactions must be short and locks acquired in consistent order |

Do not conclude that optimistic is always faster or pessimistic is always safer. Under low-contention workloads, optimistic locking usually avoids lock-wait overhead. On a very hot resource, optimistic locking can produce many failures and retries; pessimistic locking can serialize access but increases wait times and deadlock risk. Measure on realistic workloads.

## 5. Choosing a Mechanism Based on Business Invariants

Start from what the system must protect, not from annotations:

- **User profiles rarely updated concurrently:** optimistic locking with `@Version` is usually sufficient. If two people edit the same profile, the later updater gets a conflict and can reload.
- **Products with many concurrent stock-deduction requests:** if contention is moderate, optimistic locking can detect and retry; if certain SKUs are very hot, consider pessimistic write locks or conditional atomic updates.
- **Transferring balances between two accounts:** requires a transaction covering both changes, consistent lock ordering, and ensuring no negative balance is created. Adding a version to one row alone does not protect a multi-row invariant.
- **Resources reserved briefly:** pessimistic locking may fit if exclusive manipulation is needed inside a short transaction; for workflows lasting minutes, holding a database lock across the process is usually unsuitable.

For inventory problems, another option is a conditional atomic update statement:

~~~sql
UPDATE products
SET available_quantity = available_quantity - :quantity
WHERE id = :productId
  AND available_quantity >= :quantity
~~~

After executing the statement, inspect the updated row count. If it equals 1, stock deduction succeeded; if it equals 0, either the product does not exist or stock is insufficient (an extra query is needed if the business must distinguish the two cases). This lets the database check and update in a single atomic operation, avoiding the gap between reading and writing. However, it does not automatically protect invariants spanning multiple tables or requiring complex logic.

## 6. Protection Scope and Important Limitations

Optimistic locking via `@Version` protects the entity/version updated through JPA's mechanism. It does not automatically protect invariants spanning multiple rows. For instance, two transactions can both check that total reservations for an event equal 99 against a limit of 100, and then each insert a separate reservation row. Without locking/versioning an aggregate summary row, a database constraint, or an atomic update, both could exceed the limit.

Pessimistic locking likewise protects only the resources and actual lock scope applied by the database/provider. Locking one product row does not automatically lock all reservation rows or related products. Identify precisely which data establishes an invariant and lock a sufficient scope to preserve it.

Important caveats:

- **Bulk updates:** JPQL bulk updates or native SQL usually bypass entity dirty checking and may not automatically check/increment `@Version` like regular entity updates. If using bulk operations, manage versions and the persistence context explicitly.
- **Detached entities:** updating an entity detached from the persistence context still requires proper version handling. Never manually overwrite a version just to "make the update succeed."
- **Isolation level:** database transaction isolation levels and entity locking are related but not identical. A higher isolation level may prevent certain anomalies but does not replace defining business invariants.
- **Multiple storage systems:** JPA locks only apply within the database/transaction managed by the provider; they do not automatically lock a cache, message broker, or remote service.
- **Distributed workflows:** do not hold database row locks while waiting on a workflow spanning multiple services. Processes like ticket booking, payments, or long holds may require reservations, expirations, idempotency, or sagas instead of a long locking transaction.

## 7. Testing Concurrent Writes

Sequential unit tests cannot prove that optimistic or pessimistic locking works properly. Integration tests with a compatible database and two genuinely concurrent transactions are required.

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Optimistic conflict | Two transactions read the same entity/version; the first commits first, the second attempts to write | The second transaction receives an optimistic locking conflict; the first transaction's data is not overwritten |
| Pessimistic wait | T1 acquires `PESSIMISTIC_WRITE`; T2 requests a lock on the same row | T2 waits until T1 finishes or times out per configuration |
| Deadlock handling | Two transactions acquire multiple locks in opposite order | The database detects and aborts one transaction; the application logs and handles it appropriately |
| Inventory invariant | Multiple concurrent requests deduct quantities | Quantity stays non-negative and total deducted never exceeds stock |
| Retry | Deliberately induce an optimistic conflict and retry in a new transaction | Retry reloads fresh data and recomputes the outcome |

To create real contention, use two threads and a barrier/latch to synchronize read or lock acquisition timing. Avoid an outer test transaction that accidentally pulls all operations inside the test into one shared transaction. Verify that transactions are independent and commit/rollback genuinely takes place.

The test database should match the deployment database in locking, isolation, and constraint behavior. H2 or in-memory mock databases can help with fast tests, but they do not guarantee faithful reproduction of `SELECT FOR UPDATE`, timeout, or deadlock behavior of a production DBMS.

## 8. Practical Guidelines for Handling Concurrent Writes

Before choosing a locking strategy, answer:

1. Which invariant needs protection? A single row, multiple rows, or an aggregate limit?
2. How many concurrent requests write to the same resource, and what is the actual contention level?
3. When a conflict is detected, can the user be asked to reload, or must the system retry automatically?
4. Can the entire operation run inside a short transaction?
5. How do the database and provider in use support lock modes, timeouts, and isolation?
6. Is there an integration test proving two concurrent transactions cannot create invalid state?

Optimistic locking fits when conflicts are rare and the application has clear conflict handling. Pessimistic locking fits when operations on hot data must be serialized and transactions can stay short. For some rules, conditional atomic updates or database constraints are simpler and stronger. Multiple mechanisms can be combined as long as each protects a clearly defined invariant.

The key is keeping responsibilities in the right layers: the application layer defines the use case, transaction boundary, and conflict response; the data access layer declares appropriate versioning, locking, or update statements; and the database enforces atomicity and locking. When these three parts work together properly, concurrent requests can be handled without lost updates or corrupted business data.
