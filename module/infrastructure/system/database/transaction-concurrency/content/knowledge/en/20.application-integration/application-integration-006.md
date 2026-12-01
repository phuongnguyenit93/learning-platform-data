# ORM: flush, COMMIT, and When SQL Statements Actually Execute

When using an ORM such as JPA/Hibernate, calling a Java method to save an entity does not mean the corresponding SQL statement is sent to the database immediately on that line of code. The ORM typically holds entity state in a persistence context, tracks in-memory changes, and synchronizes them to the database at a point called **flush**.

`flush` and `COMMIT` are two distinct milestones. Flushing synchronizes managed changes into SQL statements and executes them inside the current transaction. Committing ends the transaction and confirms the committed changes according to the DBMS's durability guarantees. A transaction can flush multiple times before committing; even after a flush, the transaction can still roll back.

Understanding when SQL actually executes explains why constraint errors or optimistic locking failures can surface on a seemingly unrelated line of code, why a query can trigger `INSERT`/`UPDATE` statements before running its `SELECT`, and why `saveAndFlush()` is not synonymous with committing.

## 1. Persistence Context: The ORM Tracks Changes in Memory

In JPA, `EntityManager` manages a persistence context. Hibernate implements the persistence context by tracking entities and their state. When an entity is managed, the ORM can detect attribute modifications and schedule writes to the database.

Example:

```java
@Transactional
public void renameProduct(Long id, String newName) {
    Product product = entityManager.find(Product.class, id);
    product.setName(newName);
}
```

In this snippet:

1. `find()` typically issues a `SELECT` if the entity is not yet in the persistence context or cached.
2. `product` becomes a managed entity.
3. `setName()` mutates the object in memory.
4. The ORM detects that the entity differs from its initial snapshot via dirty checking.
5. The SQL `UPDATE` is typically generated and executed when a flush occurs, either before commit or due to a query that triggers a flush.

There is no need to call a separate `update()` method after `setName()` in the standard managed-entity model. The ORM detects changes when synchronizing the persistence context. However, this applies only to entities managed within the appropriate persistence context. A detached object is not automatically tracked just because the application modifies its properties.

### Basic entity states

| State | Meaning | Does the ORM track changes automatically? |
| --- | --- | --- |
| New / transient | New object, not yet added to the persistence context | Not yet, until `persist()` or equivalent |
| Managed | Entity actively managed by the persistence context | Yes, via dirty checking |
| Detached | Entity that was once managed but is no longer in the persistence context | No |
| Removed | Managed entity marked for deletion | ORM schedules a `DELETE` on flush |

Example:

```java
Product product = entityManager.find(Product.class, 10L); // managed
product.setName("Mechanical Keyboard");                   // tracked

entityManager.detach(product);                             // detached
product.setName("New Name");                               // this change is not flushed automatically
```

If detached data needs to be brought back into the persistence context, JPA provides `merge()`. `merge()` returns a managed instance containing the merged state; the object passed in does not necessarily become managed itself. Continue working with the returned object.

## 2. What Is Flush?

Flush is the process by which the ORM synchronizes changes in the persistence context with database state by generating and executing the necessary SQL statements.

A single flush can include:

- `INSERT` for new entities passed to `persist()`.
- `UPDATE` for modified managed entities.
- `DELETE` for entities passed to `remove()`.
- Additional statements required by relationships, foreign keys, or mapping strategies.

Example:

```java
@Transactional
public void createProduct() {
    Product product = new Product("Mouse", 250_000);
    entityManager.persist(product);

    // Here the entity has been added to the persistence context.
    // SQL INSERT may not have been sent to the database yet.

    entityManager.flush();

    // After flush, the ORM has synchronized changes via SQL in the transaction.
    // The transaction has not committed yet.
}
```

Flushing does not mean the database has finalized the transaction. The executed changes still belong to the current transaction and can be rolled back. Other transactions normally do not see uncommitted changes, or may have to wait depending on the isolation level and lock types.

### Flush is not commit

| Milestone | What happens | Can transaction changes be rolled back? |
| --- | --- | --- |
| Mutate entity in memory | ORM records the new state | No corresponding SQL in the database to roll back yet |
| Flush | SQL `INSERT`/`UPDATE`/`DELETE` executes inside the transaction | Yes |
| COMMIT | Database finalizes the transaction per durability configuration | Cannot roll back a committed transaction with a normal `ROLLBACK` |

For example, after a flush:

```java
@Transactional
public void updateThenFail(Long id) {
    Product product = entityManager.find(Product.class, id);
    product.setPrice(100_000);

    entityManager.flush(); // UPDATE has executed inside the transaction.

    throw new IllegalStateException("Business validation failed");
}
```

If the exception triggers a rollback according to the transaction manager configuration, the flushed `UPDATE` is also undone. SQL having executed does not mean the data has committed.

## 3. COMMIT Usually Triggers Flush First

When a transaction completes successfully, the ORM must synchronize pending changes before the database commits. Therefore, committing through JPA/Hibernate normally performs a flush first and only then asks the database to commit.

General flow:

```text
Application          ORM / EntityManager              Database
    |                         |                           |
    | persist(entity)         |                           |
    |------------------------>| record new entity         |
    |                         |                           |
    | setName(...)            |                           |
    |------------------------>| record change             |
    |                         |                           |
    | commit transaction      |                           |
    |------------------------>| flush persistence context |
    |                         |------ INSERT/UPDATE ------>|
    |                         |<----- SQL result ----------|
    |                         |------ COMMIT ------------->|
    |                         |<----- commit result -------|
    |<------------------------| transaction complete      |
```

If flush fails due to a constraint, deadlock, or optimistic locking conflict, commit cannot finish normally. If the database commit fails, the transaction may roll back or the client may enter an indeterminate state if connection is lost while awaiting the response.

With Spring `@Transactional`, the method body runs inside a transaction managed by the proxy/transaction manager. When the method finishes normally, the transaction interceptor performs the commit; that commit may trigger a flush after the `return` line inside the method has already run. Consequently, flush/commit errors can appear at the boundary exiting the called method rather than on the `setName()` or `save()` line.

If the method joins an already existing outer transaction, returning from the method does not necessarily commit the transaction. The transaction only commits when the transaction owner finishes according to the propagation and configuration.

## 4. When Can the ORM Flush Automatically?

The application does not always have to call `entityManager.flush()`. ORMs have automatic flush rules so that the database and query results do not contradict pending changes in the persistence context.

### Before transaction commit

This is the most common point. When a transaction is committed, the JPA provider must synchronize the necessary changes before committing in the database.

```java
@Transactional
public void createOrder() {
    Order order = new Order();
    entityManager.persist(order);

    // No explicit flush call.
    // ORM will flush when the transaction commits if changes are still pending.
}
```

### Before a query when FlushMode is AUTO

With JPA `FlushModeType.AUTO`, the provider must ensure pending changes that could affect query results are synchronized so the query sees consistent state. The provider usually flushes before a JPQL/Criteria query when needed.

Example:

```java
@Transactional
public long countProducts() {
    Product product = new Product("Keyboard", 500_000);
    entityManager.persist(product);

    // The query may trigger a flush before running SELECT.
    return entityManager.createQuery(
            "select count(p) from Product p", Long.class)
        .getSingleResult();
}
```

If the query can be affected by the new entity, the ORM must ensure the result reflects pending changes per JPA semantics. Depending on the provider and query type, flush may occur immediately before the query, or the provider may use an equivalent mechanism to preserve semantics.

Do not assume every SQL query across every API always triggers a flush. Native queries, queries via Hibernate `Session`, flush modes, and providers may follow different rules. Check the documentation for your specific version when ordering affects correctness or performance.

### Explicit flush

The application can call:

```java
entityManager.flush();
```

to force the ORM to synchronize pending changes at a defined point. This is useful when you want to catch constraint violations early, obtain database-generated results before the next step, or ensure SQL has executed before an operation that depends on it.

An explicit flush does not commit the transaction. Do not call it after every setter or every entity without reason, as frequent flushing can increase SQL statement counts, network round trips, lock hold durations, and dirty-checking overhead.

## 5. Flush Modes in JPA and Hibernate

The flush mode determines when the provider synchronizes the persistence context.

### JPA FlushModeType.AUTO

`AUTO` is the default mode in JPA. The provider must ensure queries inside a transaction do not return stale results due to pending changes that could affect the query. Providers usually flush before relevant queries and before commit.

### JPA FlushModeType.COMMIT

`COMMIT` tells the provider to defer flushing until commit within the bounds allowed by the specification. However, applications should not rely on an assumption that the provider will strictly never flush earlier. The specification allows early flushes, and queries before commit may not reflect all pending changes in the way the application expects.

Example:

```java
entityManager.setFlushMode(FlushModeType.COMMIT);
```

This is neither a commit command nor a guarantee that SQL will only be sent at a single instant.

### Hibernate-specific flush modes

Hibernate provides modes beyond the two JPA values, depending on version. Common names include:

- `AUTO`: automatically flushes when needed to keep query results consistent and before commit.
- `COMMIT`: prefers flushing at commit; the provider may still need to synchronize earlier in some situations.
- `ALWAYS`: flushes before every query per Hibernate semantics.
- `MANUAL`: the application is responsible for calling flush; typically used in specialized scenarios such as batch processing.

Hibernate-specific modes are not portable JPA enums. APIs and semantics can vary across Hibernate versions; consult the documentation for your project's exact version.

## 6. How Do `persist()`, `save()`, `saveAndFlush()`, and `flush()` Differ?

Method names can be misleading because they do not represent the same milestone in a transaction's lifecycle.

| Method | Common Meaning | Guarantees Database Commit? |
| --- | --- | --- |
| JPA `persist(entity)` | Makes a new entity managed; `INSERT` is scheduled | No |
| JPA `merge(entity)` | Merges state into a managed instance and returns that instance | No |
| Spring Data `save(entity)` | Saves via `EntityManager`; usually calls `persist` or `merge` depending on whether entity is new/existing | No |
| Spring Data `saveAndFlush(entity)` | Saves and then requests a persistence context flush | No |
| JPA `flush()` | Synchronizes pending changes to the database within the transaction | No |
| Transaction `commit()` | Finalizes the transaction; ORM usually flushes before database commit | Yes, if commit succeeds |

Spring Data JPA example:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    @Transactional
    public void create(Product product) {
        repository.save(product);
        // Usually no guarantee SQL has run at this line yet.

        repository.flush();
        // Pending SQL is synchronized, but the transaction is still open.
    }
}
```

`saveAndFlush()` is useful when you need to push SQL to the database early within the same transaction, e.g., to catch a unique constraint error before executing subsequent logic. However, if the method is still inside a transaction, the changes can still roll back afterward.

## 7. When Does SQL Actually Run? Not Always in Java Line Order

ORMs typically batch changes into an action queue and execute them during flush. The order of generated SQL may depend on dependencies, operation type, entity relationships, constraints, and the provider's internal ordering strategy. Therefore, never assume SQL statements always execute in the exact order Java methods were invoked.

Example:

```java
entityManager.remove(oldProduct);
entityManager.persist(newProduct);
entityManager.flush();
```

The application calls `remove()` before `persist()`, yet the ORM may reorder SQL operations according to provider rules. If both rows share a unique value, the outcome depends on the actual SQL execution order and constraint type. For changes like swapping two unique values, you may need a deferrable constraint or an intermediate value to avoid violating the constraint mid-flush.

### JDBC batching

Hibernate or the provider can group multiple `INSERT`/`UPDATE` statements of the same form into a JDBC batch. In that case:

- The ORM determines the operations to perform.
- The provider adds statements and parameters to the batch.
- The driver executes the batch when an appropriate threshold or boundary is reached.
- Errors may be reported when the batch is sent/executed or when batch results are inspected.

Thus, `persist()` may only register the entity, while the actual SQL is sent during flush. Even during flush, the driver may combine multiple statements into one or a few network round trips. Exact timing also depends on the provider, driver, batching settings, and ID generation strategy.

### Primary key generation can cause INSERTs to run early

The ID generation strategy affects whether the ORM can defer `INSERT`.

- With a sequence, the provider can fetch sequence values ahead of time and defer the `INSERT` until flush.
- With identity/auto-increment, the provider typically must execute the `INSERT` so the database returns the generated ID. Hence the `INSERT` may execute earlier, right during `persist`/`save`.

This behavior depends on the database, provider, and generator configuration. When exact timing matters, enable SQL logging and verify with your actual versions rather than relying on a blanket rule.

## 8. Why Can Errors Surface at Flush or COMMIT?

Some errors are only detected by the database when SQL actually runs. If the ORM defers SQL, the exception is also deferred.

### Constraint violations

Suppose the `email` column has a unique constraint. Two entities are constructed in memory, yet only at flush time is the `INSERT` sent to the database where uniqueness is checked.

```java
@Transactional
public void createCustomer(String email) {
    entityManager.persist(new Customer(email));

    // Without a flush here, the duplicate error may appear
    // when a query triggers AUTO flush or at commit time.
}
```

The error can appear when:

- The application explicitly calls `flush()`.
- The ORM auto-flushes before a query.
- The transaction commits and the ORM flushes before commit.
- The database checks a deferred constraint at commit.

Do not wrap only the `persist()` line in a try-catch if the provider can defer the `INSERT`.

### Optimistic locking failures

For entities with `@Version`, the ORM typically generates a conditional `UPDATE` matching the old version:

```sql
UPDATE product
SET name = ?, version = 8
WHERE product_id = ?
  AND version = 7;
```

If another transaction has already incremented the version, the `UPDATE` affects 0 rows. The ORM detects stale state and throws an optimistic locking exception. Because `UPDATE` usually runs at flush time, the error can surface on a query that triggers a flush or at commit, rather than on the setter line.

### Foreign key violations

If an entity references a nonexistent parent row, the `INSERT`/`UPDATE` may be rejected at flush. For entity relationships, the ORM may order `INSERT` statements by dependency to write parent rows before child rows; however, if referenced data is invalid or an operation outside the ORM causes a race condition, errors can still happen.

### Deadlocks and lock timeouts

SQL `UPDATE`/`DELETE` statements sent during flush may have to wait for locks. Deadlocks or lock timeouts can therefore appear during flush. If the ORM only sends SQL at commit, the error may be observed during the commit call.

## 9. How Does Flush Affect Locks and Concurrency?

Flushing can cause the database to acquire locks before the transaction commits. If a transaction flushes an `UPDATE` on a row, the write lock is typically held according to engine rules until the transaction ends. Other transactions may be blocked even while the Java application continues performing additional work after the flush.

Example:

```java
@Transactional
public void updateProduct(Long id) {
    Product product = entityManager.find(Product.class, id);
    product.setPrice(200_000);

    entityManager.flush(); // UPDATE and write lock may already be executed/acquired.

    callRemoteService();   // Do not hold transaction/lock during network wait.

    // Commit happens after the method finishes.
}
```

If `callRemoteService()` takes several seconds, the transaction may hold the lock for the entire wait. Other transactions needing to update the same row must wait. If the external service hangs, lock waits prolong and throughput drops.

Best practices:

1. Compute values or call external services before opening the transaction if atomicity with the database is not required.
2. Open the transaction close to the point of reading/writing.
3. Flush only when there is a clear reason, not "just to be safe" after every change.
4. Commit early once all database changes are complete.
5. If external side effects must be coordinated, consider an outbox or workflow instead of holding a transaction open during network waits.

## 10. Flush and Visibility: Who Sees Data After Flush?

After a flush, the SQL has executed within the current transaction. Therefore:

- The current transaction can read back its own changes under read-your-writes rules.
- Other transactions normally do not see uncommitted changes under common isolation levels such as `READ COMMITTED` or higher.
- Other transactions may block if they need a conflicting lock, or continue reading the previously committed version if the engine uses MVCC.
- After commit, other transactions can see the changes according to their snapshot and isolation level.

Two-transaction example:

```text
T1: UPDATE product SET price = 200000 WHERE id = 10
T1: FLUSH (SQL ran, not yet COMMIT)

T2: SELECT price FROM product WHERE id = 10
    -> usually sees previously committed price or has to wait,
       depending on engine/isolation; does not see 200000 by default.

T1: COMMIT
T2: subsequent query may see 200000,
    depending on T2's snapshot/isolation level.
```

In `REPEATABLE READ` or snapshot isolation, T2 may continue seeing its old snapshot throughout its transaction even after T1 commits. Flushing does not make data globally visible; commit and isolation semantics govern visibility.

## 11. Flush, Clear, Refresh, and Detach

These methods affect the persistence context differently:

- `flush()`: synchronizes pending changes to the database within the transaction.
- `clear()`: evicts all entities from the persistence context; entities become detached.
- `detach(entity)`: evicts a specific entity from the persistence context.
- `refresh(entity)`: reloads entity state from the database, overwriting in-memory state.

Batch processing example:

```java
@Transactional
public void importProducts(List<ProductInput> inputs) {
    int batchSize = 100;

    for (int i = 0; i < inputs.size(); i++) {
        Product product = map(inputs.get(i));
        entityManager.persist(product);

        if ((i + 1) % batchSize == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

Batch flushing periodically pushes SQL to the database. Clearing frees entities from the persistence context to prevent excessive memory growth. If you call `clear()` without flushing first, pending changes can be lost from the persistence context without ever being sent to the database.

After `clear()`, the old objects in lists still exist in Java memory, but they are detached. Further modifications on them are not automatically tracked by the ORM. If updates are needed, reload or merge them properly.

`refresh()` can be useful when you need values generated or modified by the database, but it overwrites unflushed state on the entity. If pending changes should be kept, consider flushing before refreshing.

## 12. Bulk UPDATE/DELETE and Native SQL

JPQL bulk updates/deletes and native SQL typically go straight to the database without performing per-entity dirty checking like operations on managed objects.

Example:

```java
@Modifying
@Query("update Product p set p.active = false where p.lastSoldAt < :cutoff")
int deactivateOldProducts(Instant cutoff);
```

The bulk update modifies many rows in the database, yet corresponding `Product` entities already in the persistence context may still hold old values. This creates divergence between the database and memory.

You can handle this by flushing before the bulk operation if pending change ordering must be preserved, then clearing or refreshing affected entities:

```java
entityManager.flush();

int updated = repository.deactivateOldProducts(cutoff);

entityManager.clear(); // Caution: all managed entities become detached.
```

Some Spring Data APIs offer `flushAutomatically` or `clearAutomatically` options; check semantics for your version. Native queries and Hibernate `Session` queries also have flush rules depending on the API and flush mode. Do not assume all native SQL always auto-flushes or never flushes.

Bulk updates also usually do not automatically apply `@Version` checks like standard entity dirty checking. If optimistic locking is needed, include the version condition and version increment in the SQL/JPQL statement, and check the updated row count.

## 13. Where Do Errors Occur in Spring/JPA?

A tricky aspect in Spring applications is that an exception can be thrown after the service method body has already finished running. Example:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    @Transactional
    public void create(Product product) {
        repository.save(product);
        // May only place the entity into the persistence context.
    }
}
```

The transaction interceptor normally executes commit when the proxied method call returns normally. If the flush at commit encounters a unique constraint violation, the caller may receive the exception from the proxy boundary after the method body has returned.

Thus, the following snippet may fail to catch commit-time errors:

```java
@Transactional
public void create(Product product) {
    try {
        repository.save(product);
    } catch (DataIntegrityViolationException ex) {
        // Not guaranteed to catch the error if INSERT only runs at commit.
    }
}
```

If you need to catch an error at a specific spot inside the method, you can flush explicitly and handle it according to transaction rules:

```java
@Transactional
public void create(Product product) {
    repository.save(product);

    try {
        repository.flush();
    } catch (DataIntegrityViolationException ex) {
        // Error is detected at flush if the constraint is checked immediately.
        // Transaction may already be marked rollback-only.
        throw ex;
    }
}
```

It is not always possible to continue a transaction after a flush error. With many databases/providers, an SQL error renders the transaction uncommittable. The safe approach is usually to let the error escape, roll back the transaction, and translate it into a business response at an appropriate layer outside the transaction.

If you need to handle an error and still continue a larger transaction, use a savepoint or a secondary transaction with clearly supported semantics. Do not catch an exception and continue writing as if the persistence context and transaction were still healthy.

## 14. How to Observe When SQL Actually Executes

When you need to know where SQL runs, enable ORM logging and inspect both SQL statements and bind parameters. Looking only at Java method logs is not enough.

With Hibernate, common logging configurations include the SQL and bind parameter categories; exact logger names vary by version. In development environments, you can enable:

```properties
# Example logging configuration for Hibernate 6 in Spring Boot.
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Keep in mind:

- SQL logs show statements sent/executed by the ORM, not proof that the transaction committed.
- Bind parameter logs reveal actual values but can expose sensitive data; do not enable them in production without controls.
- JDBC batching can make actual execution time differ from when the ORM schedules individual statements.
- Transaction or datasource logs must be correlated to see `commit`/`rollback`.
- Database-side monitoring, transaction logs, or tracing may be needed when investigating connection drops during commit.

A useful verification test is to log at `persist`, `flush`, query, method return, and transaction completion milestones, then compare against the SQL log. You can use a datasource proxy or JDBC instrumentation to observe when the driver invokes `execute`, `executeBatch`, and `commit`.

## 15. End-to-End Example: Unique Error Surfacing at Flush

Suppose `email` has a unique constraint:

```sql
ALTER TABLE customer
ADD CONSTRAINT uq_customer_email UNIQUE (email);
```

The application registers a customer:

```java
@Transactional
public void register(String email) {
    Customer customer = new Customer(email);
    entityManager.persist(customer);

    auditService.recordRegistrationAttempt(email);

    entityManager.flush();

    // Only reaches here if flush succeeded.
}
```

If another transaction has already inserted that email and committed, the `INSERT` at flush will be rejected. The error does not necessarily appear at `persist()`. If the explicit flush is omitted, the error may surface when a query triggers an `AUTO` flush or when the transaction commits.

If `auditService` participates in the same transaction, the audit record will also roll back when the registration transaction fails. If the audit must persist even for failed registration attempts, it must be written in an independent transaction or an appropriate logging mechanism; do not assume data inside the same transaction will survive a rollback.

## 16. Best Practices for Working with Flush and Commit

1. Understand the persistence context and dirty checking: changes to managed entities may stay in memory until flush.
2. Treat flush as the SQL synchronization point, not the commit point.
3. Set clear transaction boundaries and avoid long-running transactions.
4. Use explicit flush when you need early error detection or need SQL executed before the next step.
5. Do not flush mechanically after every change; frequent flushes increase round trips and lock hold times.
6. Verify flush mode and query behavior for your JPA provider/version; do not assume native SQL follows the same rules as JPQL.
7. When using batch processing, pair `flush` and `clear` per batch; do not clear before synchronizing changes you need to keep.
8. With bulk updates/native SQL, manage divergence between the database and persistence context; consider manual version checks.
9. Catch errors at the right boundary. Commit errors can occur after the `@Transactional` method body has returned.
10. When flush fails, usually roll back the entire transaction instead of continuing to use the persistence context as normal.
11. Use SQL logging and transaction tracing to verify when statements actually run.
12. Do not hold a transaction open while calling external services after flushing and acquiring database locks.

## 17. Key Takeaways

- ORMs typically hold managed entity changes in the persistence context and use dirty checking to determine which SQL to execute.
- `persist()` or `save()` does not always send an `INSERT` immediately; timing depends on flush, queries, ID generation, and the provider.
- Flush synchronizes pending changes via SQL within the active transaction; flushed changes can still roll back.
- Commit usually triggers a flush first, and only afterward does the database finalize the transaction.
- JPA `AUTO` can flush before a query when pending changes affect results; `COMMIT` defers flushing but is not an absolute guarantee against early flushes.
- `saveAndFlush()` and `EntityManager.flush()` do not commit the transaction.
- Constraint violations, optimistic locking failures, deadlocks, or lock timeouts can surface at flush rather than on the Java line that mutated the entity.
- Flush can acquire locks and start wait timers before commit; avoid holding transactions open for long after a flush.
- JDBC batching, provider action ordering, and ID generation strategies make SQL execution timing vary across systems.
- Bulk JPQL/native SQL may not synchronize managed entities or automatically apply `@Version`; manage the persistence context and versioning explicitly.
- SQL logs confirm statements were executed, but only the commit outcome confirms the transaction completed.
