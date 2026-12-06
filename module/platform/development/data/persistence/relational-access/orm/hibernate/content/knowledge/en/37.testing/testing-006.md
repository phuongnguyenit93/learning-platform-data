# Testing persist, merge, detach, refresh, and Post-Rollback State in Hibernate ORM

Testing Hibernate/JPA is not merely calling a repository and asserting on the returned object. `persist()`, `merge()`, `detach()`, `refresh()`, and rollbacks affect the entity, persistence context, and database transaction differently. Without separating these three layers, a test can "pass" because the first-level cache returns an object holding in-memory state even though the database never committed; or a test may mistakenly assume a detached object merged into a managed one.

This lesson explains the entity lifecycle, each operation's contract, flush vs. commit, Java state after rollback, cascades, lazy associations, optimistic locking, and how to write integration tests with explicit transaction boundaries using Spring/JUnit.

Each test should answer three independent questions:

1. What state is the Java object in: new, managed, detached, or removed?
2. Have database changes been flushed, committed, or rolled back?
3. Is the assertion reading from the current persistence context, a cache, or a new context?

## 1. Entity Lifecycle and the Persistence Context

JPA manages entities through a persistence context. In Hibernate, a persistence context is typically bound to a `Session`; in JPA, applications interact via `EntityManager`.

| State | Meaning | Managed by context? |
|---|---|---|
| New / transient | Newly created via `new`, not yet persisted | No |
| Managed / persistent | Entity managed in the current persistence context | Yes |
| Detached | Formerly managed entity after `detach`/`clear`/`close` or context end | No |
| Removed | Managed entity marked for deletion, awaiting flush | Yes |

```text
new object
   |
   | persist(entity)
   v
managed entity
   | \
   |  +-- remove(entity) ------> removed
   |
   +----- detach(entity) ------> detached
   |
   +----- clear()/close() -----> detached

detached entity
   |
   | merge(entity)
   v
managed COPY (returned value)
   |
   +---- flush / commit -------> database changes
```

### 1.1. The Persistence Context Is an Identity Map

Within the same persistence context, an entity type and primary key typically have one representative managed instance:

```java
Customer first = em.find(Customer.class, 10L);
Customer second = em.find(Customer.class, 10L);

assertSame(first, second);
```

The second find can return the object from the first-level cache without issuing a SELECT. Therefore:

```java
Customer customer = em.find(Customer.class, 10L);
customer.rename("New name");

Customer again = em.find(Customer.class, 10L);
assertEquals("New name", again.getName());
```

That assertion only proves the managed object holds the new value. It **does not prove the database executed an UPDATE or the transaction committed**.

### 1.2. Three Layers to Separate

- **Java object state:** what values the fields currently hold on the heap.
- **Persistence-context state:** whether the entity remains managed and dirty-checked.
- **Database transaction state:** whether SQL has flushed and whether the transaction committed or rolled back.

Lifecycle operations must be tested at the exact layer being verified.

## 2. Flush, Commit, and Rollback

`flush()` tells Hibernate to synchronize pending changes in the persistence context to the database via SQL. It does not end the transaction.

`commit()` completes the transaction. `rollback()` undoes that transaction's transactional changes per database semantics.

```text
managed entity changed
        |
        v
dirty checking
        |
        v
flush -> SQL INSERT / UPDATE / DELETE
        |
        +---- commit   -> transaction succeeds
        |
        +---- rollback -> database changes are undone

Java object in memory:
  may still contain changed values after rollback
```

Example:

```java
@Transactional
public void rename(Long id, String name) {
    Customer customer = em.find(Customer.class, id);
    customer.rename(name);

    em.flush(); // SQL may have executed, transaction has not committed yet.
}
```

If the transaction rolls back after flush, the database reverts the UPDATE. Yet the Java object may still contain the new name.

### 2.1. Why Flush in Tests?

Many errors only appear when Hibernate sends SQL:

- NOT NULL, unique, or foreign-key violations.
- SQL type/conversion errors.
- Optimistic locking conflicts.
- Batch execution failures.

Asserting on objects before flush may never trigger any database checks.

### 2.2. Flush Can Occur Automatically

Hibernate may flush prior to a query or at transaction completion depending on flush mode and query spaces. Consequently, SQL/exception timing in tests depends on mappings, generators, and provider version.

## 3. persist(): Managing a New Entity

`EntityManager.persist(entity)` places a new entity into the persistence context.

```java
Customer customer = new Customer("An");

em.persist(customer);

assertTrue(em.contains(customer));
```

After persist:

- The exact passed instance becomes managed.
- Hibernate tracks dirty changes.
- INSERT may wait until flush/commit.
- Cascade `PERSIST` can propagate across associations.
- The identifier may be issued immediately or later, depending on generator/dialect.

### 3.1. Do Not Assume INSERT Always Runs at persist()

With sequence/table/pooled generators, Hibernate may fetch the ID and defer INSERT. With `IDENTITY`, the provider usually must INSERT earlier to obtain the generated key. Tests should only lock down SQL timing if that timing is the behavior under test.

To trigger constraints, call `flush()`:

```java
em.persist(customer);
em.flush(); // Constraint/SQL errors may appear here.
```

### 3.2. Basic Persist Test

```java
@Test
void persistMakesEntityManaged() {
    Customer customer = new Customer("An");

    em.persist(customer);

    assertThat(em.contains(customer)).isTrue();

    em.flush();

    assertThat(customer.getId()).isNotNull();
}
```

This test checks managed state and flush. It does not prove durable commit.

### 3.3. Post-Commit Verification

To prove data committed:

1. Persist in transaction A.
2. Commit and close context A.
3. Open transaction/EntityManager B.
4. Load by ID.
5. Assert values from the new context.

Do not use a `find()` right after persist in the same context as proof the database saved the row.

### 3.4. Persisting a Detached Entity

`persist()` is for new entities. Passing a detached entity that already has an identity may raise `EntityExistsException` or a provider-specific exception at call/flush time. Do not use `persist` to update detached state; choose the proper merge use case or load a managed entity and update it.

### 3.5. Cascade PERSIST

```java
@OneToMany(
    mappedBy = "customer",
    cascade = CascadeType.PERSIST
)
private List<Address> addresses = new ArrayList<>();
```

Persisting Customer can cascade-persist new Addresses. For bidirectional associations, set the owning side so the FK is written properly:

```java
public void addAddress(Address address) {
    addresses.add(address);
    address.setCustomer(this);
}
```

Tests should flush and check child rows in a fresh context, not merely assert the Java collection contains Address.

## 4. merge(): Merging State into a Managed Instance

The most important rule of `merge()`:

**`merge(detached)` returns a managed instance with the merged state. The input object remains detached.**

```java
Customer detached = loadCustomerInPreviousContext(10L);
detached.rename("Updated");

Customer managed = em.merge(detached);

assertThat(em.contains(managed)).isTrue();
assertThat(em.contains(detached)).isFalse();
assertThat(managed).isNotSameAs(detached);
```

### 4.1. Always Use the Return Value

Wrong:

```java
em.merge(detached);
detached.rename("Another value");
```

The detached object is not dirty-checked by the new context.

Right:

```java
Customer managed = em.merge(detached);
managed.rename("Another value");
```

### 4.2. Testing Identity and State

```java
@Test
void mergeReturnsManagedCopy() {
    Customer detached = loadDetachedCustomer();
    detached.rename("New name");

    Customer merged = em.merge(detached);

    assertThat(em.contains(merged)).isTrue();
    assertThat(em.contains(detached)).isFalse();
    assertThat(merged).isNotSameAs(detached);
    assertThat(merged.getName()).isEqualTo("New name");
}
```

To verify DB state, flush/commit and load in a fresh context.

### 4.3. Merging a New Entity

With a transient entity, `merge()` can create a corresponding managed copy. The input still does not become the returned managed instance. Do not use `merge` blindly for every kind of object.

### 4.4. Merge Is Not a Safe PATCH

Suppose an entity has name, email, and phone. A client sends only name, yet a mapper constructs a detached entity with null email/phone. Merge can copy those nulls onto the managed state and overwrite existing data.

A safer pattern:

```java
@Transactional
public void updateCustomer(
        Long id,
        UpdateCustomerRequest request) {

    Customer customer = em.find(Customer.class, id);

    if (request.name() != null) {
        customer.rename(request.name());
    }

    if (request.phoneProvided()) {
        customer.changePhone(request.phone());
    }
}
```

Distinguish omitted fields from fields explicitly sent as null. DTOs should not be treated as complete detached entities.

### 4.5. Cascade MERGE

`CascadeType.MERGE` can propagate merges across associations. Test:

- Are detached children merged with the right identity?
- Does a missing element in an association interact with orphan removal?
- Does it cascade into shared reference data?
- How are uninitialized lazy associations handled?
- Is the user authorized to mutate every object in the graph?

Never merge an entire client-supplied graph if it contains associations outside the caller's update permissions.
## 5. detach(): Stopping Dirty Checking

`EntityManager.detach(entity)` removes a single entity from the persistence context:

```java
Customer customer = em.find(Customer.class, 10L);

assertThat(em.contains(customer)).isTrue();

em.detach(customer);

assertThat(em.contains(customer)).isFalse();
```

After detach, the Java object remains and holds its field values, yet subsequent changes are not automatically dirty-checked in that context. SQL already flushed before detach remains part of the transaction and can commit. Unflushed changes after detach are not automatically written by that context. Uninitialized lazy proxies/collections may no longer load once the context closes.

### 5.1. Testing That Detach Prevents Dirty Checking

```java
@Test
void detachedChangesAreNotAutomaticallyPersisted() {
    Customer customer = em.find(Customer.class, 10L);

    em.detach(customer);
    customer.rename("Memory only");

    em.flush();
    em.clear();

    Customer reloaded = em.find(Customer.class, 10L);

    assertThat(reloaded.getName()).isNotEqualTo("Memory only");
}
```

Tests need proper fixtures and a new context to avoid L1 state. If L2 cache is enabled, control the cache when the goal is strict DB verification.

### 5.2. Distinguishing Changes Before vs. After Detach

```java
customer.rename("Before detach");
em.flush();

em.detach(customer);

customer.rename("After detach");
```

The pre-detach flushed value belongs to the transaction. The post-detach value is not auto dirty-checked. Commit may save the pre-detach value; rollback undoes the flushed SQL.

### 5.3. detach() vs. clear()

```java
em.detach(customer); // One entity
em.clear();          // All managed entities
```

`clear()` does not delete rows, does not roll back transactions, and does not evict L2 cache.

### 5.4. Cascade DETACH

If an association declares `CascadeType.DETACH`, detaching the owner can detach related entities. Tests should check `em.contains` on each important instance.

### 5.5. Lazy Loading After Detach

If a collection is uninitialized, calling `size()` after the context closes typically throws `LazyInitializationException`. If the collection was already initialized, in-memory data remains readable.

Do not let debuggers, loggers, `toString()`, or recursive assertions accidentally initialize proxies before the test runs.
## 6. refresh(): Syncing Managed State from the Database

`EntityManager.refresh(entity)` reloads the state of a managed entity from the database as visible to the current transaction.

```java
Customer customer = em.find(Customer.class, 10L);
String databaseName = customer.getName();

customer.rename("Unsaved local change");

em.refresh(customer);

assertThat(customer.getName()).isEqualTo(databaseName);
```

Refresh normally requires a managed entity, issues a SELECT, and overwrites unflushed local changes.

### 6.1. Refresh Is Not Merge

- Merge brings state from a detached object into a managed instance.
- Refresh pulls state from the database and overwrites the managed instance.

If the user has local edits to preserve, never call refresh as a "safe reload."

### 6.2. Testing After an External Update

A JDBC scenario:

```java
Customer customer = em.find(Customer.class, id);

jdbcTemplate.update(
    "update customers set name = ? where id = ?",
    "JDBC value",
    id
);

em.refresh(customer);

assertThat(customer.getName()).isEqualTo("JDBC value");
```

Conditions: JDBC and JPA must share the appropriate transaction manager/DataSource and transaction-bound connection for the same transaction to see the update. If using a separate transaction B, commit B first; transaction A must have an isolation level permitting it to see that commit.

### 6.3. Isolation Level Affects Refresh

Under READ COMMITTED, the next statement can normally see another transaction's fresh commit. Under REPEATABLE READ/snapshot isolation, the current transaction may keep seeing its old snapshot. Refresh does not bypass database isolation semantics.

If the goal is to verify the latest state after another transaction, ending the current transaction and reading in a new transaction is clearer.
### 6.4. Refreshing a Detached Entity

Refresh requires a managed entity. Calling refresh on a detached entity may throw `IllegalArgumentException` per the JPA contract. Do not use refresh to "reattach" an object.

### 6.5. Cascade REFRESH and Caches

`CascadeType.REFRESH` can propagate refresh to associations. Refreshing an entity does not automatically invalidate all L1/L2/query caches, Redis, or search indexes. Check specific cache behavior per provider/version.
## 7. Rollback: Database State Differs from Java Object State

Service example:

```java
@Transactional
public void changeThenFail(Long id) {
    Customer customer = em.find(Customer.class, id);

    customer.rename("Changed");
    em.flush();

    throw new IllegalStateException("Failure");
}
```

Spring rolls back transactions by default on unchecked exceptions like `IllegalStateException`. The database UPDATE that flushed without committing gets rolled back. The `customer` object in memory may still hold "Changed".
### 7.1. Rollback Does Not Undo the Java Object Graph

After rollback:

- Database transaction changes are undone.
- Java objects may retain the new field values.
- The persistence context may be closed/cleared or unsuitable for further use, depending on provider/integration.
- Lazy proxies may lack a Session.
- Generated identifiers/sequence values do not necessarily revert.
- External side effects do not auto-rollback.

After a rollback or flush failure, close the context per the transaction manager and open a new transaction to verify data.

### 7.2. Do Not Assert That Objects Automatically Revert to Old State

Do not write tests like:

```java
customer.rename("Changed");
em.flush();

rollbackTransaction();

assertThat(customer.getName()).isEqualTo("Original");
```

JPA does not guarantee heap objects are restored. Assert database state using a fresh EntityManager.

### 7.3. Rollback Before vs. After Flush

Test both cases:

- Exception before flush: SQL may not have been sent yet.
- Exception after flush: SQL was sent yet the transaction rolled back.

Both may leave the same final database state, while verifying flush timing and constraint behavior.
## 8. Spring Rollback Rules

Spring `@Transactional` rolls back by default on unchecked exceptions (`RuntimeException`) and `Error`. Checked exceptions do not trigger rollback by default without an explicit rule.

```java
@Transactional(rollbackFor = IOException.class)
public void importData() throws IOException {
    // ...
    throw new IOException("Import failed");
}
```

If a test expects a checked exception to roll back, define `rollbackFor` or the active transaction rules explicitly.

### 8.1. Caught Exceptions

```java
@Transactional
public void updateButCatch(Long id) {
    try {
        doSomethingThatFails(id);
    } catch (RuntimeException ex) {
        log.warn("Ignored", ex);
    }
}
```

If the exception is caught and the method returns normally, the transaction interceptor may not roll back solely because an exception occurred earlier. However, an inner transaction scope may have already marked rollback-only; final commit can throw `UnexpectedRollbackException`.

Tests must invoke across the real transaction boundary and catch outcomes outside that boundary.
### 8.2. REQUIRED and Rollback-Only

An inner method with propagation REQUIRED joins the outer transaction. If the inner scope marks rollback-only, the outer method can exit normally yet the overall transaction still rolls back. Do not merely assert the exception was caught inside.
## 9. Testing Persist and Commit with Explicit Transaction Boundaries

`@DataJpaTest` normally runs tests in a transaction and rolls back at the end. This helps isolation yet does not prove data committed.

`TransactionTemplate` gives explicit control:

```java
@Autowired
PlatformTransactionManager transactionManager;

@Autowired
CustomerRepository repository;

@Test
void committedEntityIsVisibleInNewTransaction() {
    TransactionTemplate tx =
        new TransactionTemplate(transactionManager);

    Long id = tx.execute(status -> {
        Customer customer = new Customer("An");
        repository.save(customer);
        return customer.getId();
    });

    String name = tx.execute(status ->
        repository.findById(id)
            .orElseThrow()
            .getName()
    );

    assertThat(name).isEqualTo("An");
}
```

This is an illustrative skeleton. When repositories/services already manage transactions, go through the real Spring proxy and the persistence unit's transaction manager. Avoid manually creating an EntityManager that fails to join the intended transaction-bound context.

### 9.1. Pass IDs Instead of Entities Across Transaction Boundaries

Capture the ID before the transaction ends. Entities returned from an old transaction become detached; use the ID to reload in the new transaction.

### 9.2. Do Not Re-Read Using the Old EntityManager

If the context still manages the object, `find` can return the L1 instance. A new context verifies post-commit state.

If L2 cache is enabled and strict database state is the goal, disable/evict cache in the test or verify using an appropriate JDBC connection.

## 10. Testing Merge with Two Persistence Contexts

A merge test needs a detached entity from an old context:

```java
Customer detached = loadCustomerAndDetach(id);
detached.rename("Merged name");

Customer managed = transactionTemplate.execute(status -> {
    Customer result = em.merge(detached);

    assertThat(em.contains(result)).isTrue();
    assertThat(em.contains(detached)).isFalse();

    em.flush();
    return result;
});
```

This is pseudo-code: `loadCustomerAndDetach` must genuinely close/detach the earlier context; `em` must be the transaction-bound EntityManager inside the proper transaction callback.

After commit, open a new transaction and verify the persisted value.

### 10.1. Checking Optimistic Locking

If the entity has `@Version`, merging stale detached state after another transaction updated it can raise an optimistic locking failure at merge/flush/commit. Catch errors around the full transaction boundary, then verify the winning state in a new context.

### 10.2. Merge Is Not a Solution for Partial Updates

If a DTO lacks fields, a mapper may populate null values and merge overwrites state. For PATCH APIs, load the managed entity and apply only the submitted fields, with authorization and validation.

## 11. Testing Optimistic Locking with Two Contexts

Entity with optimistic version:

```java
@Version
private long version;
```

Scenario:

```text
T1 loads Customer(version=1)
T2 loads Customer(version=1)
T1 changes and commits -> version=2
T2 changes stale copy -> version conflict
T2 rolls back
T3 loads final state -> sees T1's committed value
```

Two `find` calls in the same EntityManager do not simulate two transactions; they can return the same managed object. Use two independent EntityManagers and transaction boundaries, then verify with a third context.

### 11.1. Exceptions Can Appear at Flush or Commit

Optimistic locking failures are detected when Hibernate sends an UPDATE with a version predicate. If flush happens at commit, the exception can surface at transaction completion. Tests should wrap the entire transaction execution and assert at the right boundary.

### 11.2. Check the Winning State with a Fresh Context

After the losing transaction rolls back, open a third transaction, load the entity, and verify the winning transaction's value/version. Never treat the failed transaction's detached object as the source of truth.

## 12. Testing Collection Changes and orphanRemoval

Mapping:

```java
@OneToMany(
    mappedBy = "customer",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<Address> addresses = new ArrayList<>();
```

Removing a child from a managed collection marks the orphan for deletion on flush. Tests need to:

1. Persist parent/child and commit.
2. Open a fresh context, load parent and collection.
3. Remove child, flush.
4. Commit.
5. Read DB in a fresh context and confirm the row was deleted.
6. Repeat with rollback and confirm the row still exists.

The Java collection may already lack the child even when the transaction rolled back; do not assert memory state in place of DB state.

### 12.1. Owning Side Still Matters

In bidirectional OneToMany, the collection is typically the inverse side while the child's ManyToOne is the owning side. When removing/adding a child, update both sides in helper methods so the object graph and FK stay aligned.

### 12.2. Cascade REMOVE vs. orphanRemoval

Cascade REMOVE propagates remove from parent to child when the parent is deleted. Orphan removal marks a child removed from the relationship as an orphan per the mapping. Test both behaviors separately and check rows after flush/commit/rollback.

## 13. Testing Bulk DML and Native SQL Separately

Bulk HQL/JPQL UPDATE/DELETE and native SQL do not go through per-entity dirty checking like managed entity changes.

```java
int changed = em.createQuery("""
    update Customer c
    set c.active = false
    where c.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
```

Do not use `entityUpdateCount` or managed-update callback expectations to assume bulk DML was audited entity-by-entity. Bulk DML can leave the persistence context stale; flush before and clear/refresh deliberately after bulk operations. Test native/JDBC paths separately if used by the application.

### 13.1. Verify Row Count and Context State

Assert the return value of `executeUpdate()` per query contract, then open/clear the persistence context before re-reading the entity. A managed instance loaded before the bulk update may still hold old state.

### 13.2. Rolling Back Bulk Mutations

Execute bulk DML inside a transaction and mark rollback. Beyond the transaction boundary, query in a fresh context to confirm database state is unchanged.
## 14. Testing Constraint Violations on Flush

Example of two rows violating a unique constraint:

```java
repository.save(new Customer("same@example.com"));
repository.save(new Customer("same@example.com"));

em.flush();
```

The exception can be wrapped by Hibernate/Spring and the transaction may be marked failed/rollback-only. End the transaction before issuing further queries; do not reuse a persistence context as if only a single statement failed in isolation.

Tests should:

- Create fixtures beforehand in a separate transaction.
- Perform the violating mutation.
- Flush where the failure should be observed.
- Catch the exception around the transaction boundary.
- Open a new transaction and verify no rows committed.

## 15. Rollback and Generated Identifiers

Sequence allocation is usually non-transactional unlike row data. A rolled-back transaction can leave ID gaps. Hibernate pooled optimizers allocate blocks of IDs and can widen gaps.

**Never test that the next ID equals the rolled-back ID plus one.** Test uniqueness, row existence, and appropriate identity semantics.

## 16. Rollback Does Not Undo External Side Effects

A service may update the DB and then send an email, publish a Kafka message, call an HTTP service, or write to object storage. Database rollback does not retract those side effects.

If a side effect may only happen after commit, use transaction synchronization/after-commit listeners or a transactional outbox to write events in the same DB transaction and publish with retries/idempotency.

Rollback tests must verify both DB state and side effects per the application's design.
## 17. Spring @DataJpaTest and Test-Managed Transactions

`@DataJpaTest` typically:

- Creates a JPA test slice.
- Uses an embedded DB if dependencies/configuration permit.
- Runs tests inside a transaction.
- Rolls back the test transaction at completion.
- Provides `TestEntityManager` in matching Spring Boot configs.

Example:

```java
@DataJpaTest
class CustomerRepositoryTest {

    @Autowired
    TestEntityManager testEntityManager;

    @Autowired
    CustomerRepository repository;

    @Test
    void persistFlushFind() {
        Customer customer = new Customer("An");

        Customer result =
            testEntityManager.persistFlushFind(customer);

        assertThat(result.getName()).isEqualTo("An");
    }
}
```

`persistFlushFind` helps persist, flush, and find via the `TestEntityManager` utility. The test still runs inside a test-managed transaction and normally rolls back at the end; it does not prove durable commit on its own.

### 17.1. When Testing a Real Commit Is Needed

You can use `TransactionTemplate` with an isolated transaction boundary, `TestTransaction.flagForCommit()/end()` in Spring Test, or a non-transactional test invoking a transactional service through a Spring proxy.

Do not slap `@Commit` onto every test just to make assertions pass; commits can leak test data and break subsequent tests.

### 17.2. TestTransaction

```java
Long id = customer.getId();

TestTransaction.flagForCommit();
TestTransaction.end();

TestTransaction.start();

Customer reloaded = em.find(Customer.class, id);
assertThat(reloaded.getName()).isEqualTo("An");
```

This is an illustrative pattern. Save scalar IDs before ending the transaction, ensure a proper fresh context, and do not keep using the old entity.

### 17.3. @Commit and @Rollback(false)

You can commit a test transaction with `@Commit`/`@Rollback(false)`, provided data is cleaned up. When a test does not need a real commit, default rollback provides cleaner isolation.

## 18. TransactionTemplate and Propagation

`TransactionTemplate` creates explicit transaction boundaries. However, if the test already has an active transaction and the template uses REQUIRED, it joins the outer transaction. Know which transaction the test is running in.

One pattern:

1. Test has no outer transaction.
2. `TransactionTemplate` executes the mutation.
3. Callback finishes commit/rollback.
4. A second `TransactionTemplate` opens a new context to verify.

Intentional rollback example:

```java
transactionTemplate.executeWithoutResult(status -> {
    Customer customer = repository.findById(id)
        .orElseThrow();

    customer.rename("Temporary");
    em.flush();

    status.setRollbackOnly();
});
```

After the callback, open a new transaction and confirm the database still holds the old value.

### 18.1. Do Not Unintentionally Mix Outer Transactions

If a test method already has `@Transactional`, `TransactionTemplate` with default REQUIRED joins the test transaction instead of creating an independent boundary. Use a non-transactional test or intentionally select propagation.

### 18.2. Call Services Through the Spring Proxy

When testing `@Transactional` on a service, inject the real Spring bean and call it through the proxy. Instantiating objects with `new` or self-invoking within the same bean bypasses proxy interception.

### 18.3. REQUIRES_NEW and Self-Invocation

```java
@Service
public class ImportService {

    public void importAll() {
        saveOne(); // self-invocation
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void saveOne() {
        // ...
    }
}
```

With proxy-based Spring AOP, internal calls usually bypass the proxy; `REQUIRES_NEW` may not apply as expected. Place the boundary in another bean or structure accordingly and test the public call path.

## 19. Testing Transaction Rollback in a Spring Service

Service:

```java
@Service
public class CustomerService {

    private final CustomerRepository repository;
    private final EntityManager em;

    @Transactional
    public void renameThenFail(Long id) {
        Customer customer = repository.findById(id)
            .orElseThrow();

        customer.rename("Changed");
        em.flush();

        throw new IllegalStateException("force rollback");
    }
}
```

Test calling through the Spring bean:

```java
@Test
void serviceFailureRollsBackDatabaseChange() {
    assertThatThrownBy(
        () -> customerService.renameThenFail(10L)
    ).isInstanceOf(IllegalStateException.class);

    String name = transactionTemplate.execute(status ->
        repository.findById(10L)
            .orElseThrow()
            .getName()
    );

    assertThat(name).isEqualTo("Original");
}
```

### 19.1. Prevent Outer Transactions from Masking Outcomes

If the test method has `@Transactional`, a REQUIRED service joins the outer transaction. When the service throws, the test transaction becomes rollback-only; querying in the same context does not prove post-commit state.

Write the test without an outer transaction, or explicitly end the transaction before verifying in a fresh context.

### 19.2. Exceptions at the Commit Boundary

Some failures only appear at commit, such as deferred constraints, serialization failures, or optimistic lock conflicts. Assertions must wrap the complete transaction execution, not merely the method body before proxy commit.

## 20. L1/L2 Cache During Verification

- **L1 cache:** belongs to the EntityManager/Session; re-finding can return the same object.
- **L2 cache:** can supply entity state to a fresh EntityManager.
- **Query cache:** caches cacheable query results per Hibernate configuration.

```java
em.clear(); // detach managed entities
```

does not evict L2. `Statistics.clear()` resets counters and does not clear persistence contexts/caches either.

When tests need strict DB state verification, control caches (disable/evict) or read via an appropriate JDBC connection. Never use an old EntityManager as the source of truth after a rollback.

### 20.1. Refresh and Caches Outside the ORM

Refreshing a managed entity does not automatically invalidate Redis, HTTP caches, search indexes, or read models. If the application uses external cache layers, test invalidation/synchronization around transaction commits separately.

## 21. Testing Lazy Proxies and Associations After Detach

```java
Customer customer = em.find(Customer.class, id);
Department department = customer.getDepartment();

assertThat(Hibernate.isInitialized(department)).isFalse();

em.detach(customer);
```

If the proxy is uninitialized and no Session remains, calling a getter requiring data loading can throw `LazyInitializationException`. If already initialized, in-memory state remains readable.

Debugger evaluation, logging, `toString()`, or recursive assertions can inadvertently initialize associations and skew tests.

OSIV can keep the Session open through HTTP response rendering, hiding lazy-loading issues. Verify OSIV configuration and favor DTO mapping inside transactional services when appropriate.

## 22. Testing Bulk DML and Native SQL Separately

Bulk HQL/JPQL UPDATE/DELETE and native SQL do not go through per-entity dirty checking like managed entity updates.

```java
int changed = em.createQuery("""
    update Customer c
    set c.active = false
    where c.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
```

Do not use `entityUpdateCount` or managed-update callback expectations to conclude bulk DML was audited entity-by-entity. Bulk DML can leave the persistence context stale; flush before and clear/refresh deliberately afterward. Test native/JDBC paths separately if used by the application.

### 22.1. Verify Row Count and Context State

Assert the return value of `executeUpdate()` per query contract, then open/clear the persistence context before re-reading entities. A managed instance loaded before the bulk update may still retain old state.

### 22.2. Rolling Back Bulk Mutations

Run bulk DML inside a transaction and mark rollback. Outside the transaction boundary, query in a fresh context to confirm database state did not change.
## 23. Things You Should Not Assert

Do not rely on these assumptions:

- INSERT always runs immediately at `persist()`.
- `merge()` returns the exact input object.
- Detached objects become managed after merge.
- `detach()` undoes flushed SQL.
- `clear()` rolls back a transaction.
- `refresh()` sees another transaction's commit regardless of isolation.
- Rollback restores Java fields automatically.
- Sequence IDs never gap after rollback.
- L2 cache is always cleared by refresh.
- Every constraint error surfaces at persist rather than flush/commit.
- Optimistic locking errors always throw on one specific line.
- `@DataJpaTest` proves commit by default.
- EntityManager can always be reused after rollback/flush failure.

Assert the JPA contracts, transaction outcomes, and database states the use case relies on.

## 24. Common Mistakes

| Mistake | Why it is wrong | How to test |
|---|---|---|
| Asserting object after persist means DB wrote it | Object may still only sit in L1 | Commit and load in a new context |
| Ignoring return value of merge | Input stays detached | Use the managed copy |
| Merging DTO with missing fields | Nulls may overwrite state | Load managed entity and apply patch |
| Persisting a detached entity | Wrong lifecycle operation | Choose merge or load/update |
| Thinking detach undoes flush | SQL already belongs to transaction | Separate detach from rollback |
| Thinking clear rolls back | Clear only detaches objects | Roll back via transaction manager |
| Refreshing a detached object | Refresh requires managed entity | Load in new context or merge per use case |
| Refreshing expecting to keep local edits | Refresh can overwrite | Clarify source of truth |
| Thinking rollback undoes Java heap | Database and object memory differ | Query DB in a fresh context |
| Asserting consecutive IDs | Sequence allocation can gap | Assert identity/row existence |
| Testing only with outer `@Transactional` | Never really commits | Dedicated boundary |
| Catching error then querying same transaction | Transaction may be failed/rollback-only | End transaction first |
| Not flushing constraint test | Error has not occurred yet | Explicit flush |
| Finding again in same EntityManager | May hit L1 | Clear/new EntityManager |
| Ignoring L2 cache | New context can still cache hit | Evict/disable or verify via JDBC |
| Not checking lazy initialization | Test accidentally loads association | `Hibernate.isInitialized` |
| Calling transactional method via self-invocation | May bypass proxy | Call through Spring bean proxy |
| Sending email before commit | Rollback does not retract email | Outbox/after-commit |
| Using embedded DB for locking tests | Semantics differ from production | Production-equivalent DB |
| Using `entityUpdateCount` for bulk rows | Bulk bypasses lifecycle | Use `executeUpdate`/DB metrics |
## 25. Hands-On Exercises

### Exercise 1: persist and flush

```java
Customer customer = new Customer("An");
em.persist(customer);
assertThat(em.contains(customer)).isTrue();
em.flush();
```

**Question:** Has the transaction committed after flush?

**Answer:** No. SQL may have been sent, yet the transaction can still roll back. Commit and read from a new context to prove durable persistence.

### Exercise 2: merge return value

```java
Customer detached = loadDetached();
detached.rename("New");
em.merge(detached);
assertThat(em.contains(detached)).isTrue();
```

**Question:** Is the last assertion correct?

**Answer:** No. Use the return value of merge; the input stays detached.

### Exercise 3: detach after flush

```java
customer.rename("A");
em.flush();
em.detach(customer);
customer.rename("B");
```

**Question:** If the transaction commits, which value is saved?

**Answer:** "A" was flushed inside the transaction; "B" after detach is not auto dirty-checked. If rolled back, "A" is not committed either.

### Exercise 4: refresh

```java
customer.rename("Local");
em.refresh(customer);
```

**Question:** Does it preserve "Local"?

**Answer:** Do not expect it to. Refresh overwrites managed state with database data visible to the current transaction.

### Exercise 5: rollback after flush

```java
customer.rename("Changed");
em.flush();
throw new IllegalStateException();
```

**Question:** Is the Java object guaranteed to revert to its old name?

**Answer:** No. The database rolls back, while the heap object may still hold "Changed". Open a new context to verify.

### Exercise 6: checked exception

A `@Transactional` method persists an entity and throws `IOException`.

**Question:** Does Spring roll back by default?

**Answer:** By default it rolls back on unchecked exceptions and Error. Checked exceptions need a rollback rule like `rollbackFor` to roll back.

### Exercise 7: lazy collection after detach

Load Customer without initializing `addresses`, close the context, and call `addresses.size()`.

**Answer:** Hibernate normally throws `LazyInitializationException` because the collection needs a Session to load. If already initialized, in-memory state remains readable.

### Exercise 8: sequence after rollback

Persist an entity with a sequence ID, flush, then roll back. A test asserts the next ID equals the rolled-back ID + 1.

**Answer:** Invalid assertion. Sequence allocation may not roll back, and Hibernate optimizers can allocate ID blocks.
## 26. Lifecycle and Transaction Testing Checklist

1. Is the entity new, managed, detached, or removed?
2. Which EntityManager/Session manages it?
3. Was the merge return value used?
4. Is persist applied only to new entities?
5. Which cascade operations are configured?
6. Is the association owning side updated?
7. At what point does the test need to flush?
8. Does the goal require a real commit or only in-transaction testing?
9. Is rollback verified using a fresh context?
10. Do tests avoid assuming rollback undoes the Java object graph?
11. Are detach and clear clearly distinguished?
12. Is the refresh target still managed?
13. Can refresh overwrite local changes?
14. Can DTO partial updates overwrite fields during merge?
15. Are lazy proxies/collections already initialized?
16. Does L1 cache mask database reads?
17. Do L2/query caches need disabling/evicting?
18. Did constraint tests flush?
19. After an error, is the transaction ended before subsequent queries?
20. Are checked/unchecked rollback rules clear?
21. Is REQUIRED/REQUIRES_NEW propagation right?
22. Do tests invoke Spring beans through proxies when needed?
23. Do test-managed transactions roll back at test end?
24. Do commit verifications use a fresh transaction?
25. Do generated ID checks avoid assuming gapless sequences?
26. Does optimistic locking use two persistence contexts?
27. Are bulk/native DML paths tested separately?
28. Are external side effects handled after commit/via outbox?
29. Is the test database production-equivalent when needed?
30. Does cleanup handle data committed during tests?

## 27. Key Takeaways

- **`persist()`** brings a new entity into the persistence context; INSERT may wait until flush/commit depending on the identifier strategy.
- **`merge()`** copies state into a managed instance and returns that instance; the input remains detached.
- Use the **return value of `merge()`**, never the detached request object as a managed entity.
- **`detach()`** stops dirty checking; it does not undo flushed SQL.
- **`clear()`** detaches all managed entities; it does not roll back transactions or evict L2 cache.
- **`refresh()`** reloads a managed entity's state from database data visible to the current transaction; local edits may be overwritten.
- **`flush()` is not commit**; SQL may have executed yet the transaction can still roll back.
- **Rollback restores the database transaction, not necessarily the in-memory Java object graph**.
- After rollback or flush failure, end the context properly and verify in a new transaction.
- Spring rolls back unchecked exceptions/Errors by default; checked exceptions need explicit rules.
- Cascade PERSIST/MERGE/DETACH/REFRESH/REMOVE must be tested per association; cascade does not replace owning-side mappings.
- Uninitialized lazy proxies/collections may be inaccessible after detach/close.
- Tests sharing one EntityManager are easily masked by L1 cache; use flush/clear or a fresh context.
- `@DataJpaTest` normally rolls back the test transaction at test end; it does not prove commit on its own.
- `TransactionTemplate`/`TestTransaction` help control transaction boundaries; understand propagation if the test has an outer transaction.
- Optimistic locking needs two independent transactions/contexts and winner-state verification from a fresh context.
- Sequence/ID allocations can gap after rollbacks.
- Database rollback does not retract emails, messages, HTTP calls, or out-of-transaction caches; use after-commit/outbox when needed.

**Conclusion:** Hibernate lifecycle testing is reliable when separating **object state, persistence context, and database transaction outcome**. `persist` manages new entities; `merge` returns a managed copy; `detach` stops dirty checking; `refresh` overwrites managed state from the database; rollback undoes transactions without rewinding the Java heap. Use flush to trigger SQL/constraints at the right moment, reload in a fresh context to verify commit/rollback, and test across real Spring transaction boundaries.
