# Calling Flush After Every Operation and Losing Batching Benefits

A batch job needs to write 10,000 rows. The code calls `persist()` for each entity and calls `flush()` immediately afterward. The outcome is still correct, yet Hibernate never gets a chance to group identical INSERT statements into adequately sized JDBC batches. The application performs frequent ORM/JDBC synchronizations, lowering throughput and increasing overhead.

The same issue occurs when calling `repository.saveAndFlush()` inside a loop, invoking `EntityManager.flush()` after every minor mutation, or running a query that forces Hibernate to auto-flush frequently without the developer noticing.

To handle this properly, three concepts must be separated:

- **Flush:** synchronizing pending changes in the Persistence Context to the database via SQL within the current transaction.
- **JDBC batching:** grouping multiple executions of the same prepared statement into a batch in the JDBC driver.
- **Commit:** ending the transaction and durably confirming changes per the database's transaction semantics.

`flush()` is not `commit()`, and flushing frequently does not make the database commit faster. In write-heavy workloads sharing the same SQL shape, flushing too early splits statement groups and forfeits batching benefits.

~~~text
Poor: flushing per entity

persist(A) -> flush -> INSERT A
persist(B) -> flush -> INSERT B
persist(C) -> flush -> INSERT C
...

Better: accumulate a group then flush

persist(A)
persist(B)
persist(C)
...
persist(N)
       |
       v
     flush
       |
       v
JDBC batches by SQL shape
       |
       v
     commit
~~~

**Core principle:** Allow Hibernate to accumulate enough compatible operations before flushing; configure an appropriate JDBC batch size; flush only at boundaries with a clear reason, such as the end of a chunk, before a query needing synchronization, or right before clearing to bound the Persistence Context.

> **Scope:** Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, JDBC, and relational databases form the illustrative context. Property names, flush modes, batching behavior, and generated-key support depend on Hibernate version, dialect, and JDBC driver. Examples should be verified against your project's exact stack.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish flush, commit, and JDBC statement batching.
2. Explain why flushing after every `persist()` or `saveAndFlush()` shrinks batches.
3. Understand how Hibernate accumulates INSERT/UPDATE/DELETE actions in the Persistence Context.
4. Recognize explicit flushes vs. automatic flushes.
5. Configure `hibernate.jdbc.batch_size` and ordering options.
6. Understand the impact of `IDENTITY`, `SEQUENCE`, versioning, and SQL statement shapes.
7. Use Spring Data `save`, `saveAll`, `saveAndFlush`, and `saveAllAndFlush` with accurate semantics.
8. Choose flush/clear intervals separately from transaction chunk sizes.
9. Measure JDBC batch executions rather than counting only repository invocations.
10. Write integration tests proving data correctness and verifying batching actually occurs.

## 2. What Is Flush?

The Persistence Context tracks entity state and pending database synchronizations. Hibernate normally defers SQL so it can group and order actions.

~~~java
@Transactional
public void createOrder() {
    Order order = new Order("ORD-100");
    entityManager.persist(order);

    // SQL INSERT has not necessarily been sent at the persist() line.
}
~~~

When flushing:

~~~java
entityManager.flush();
~~~

Hibernate synchronizes pending state:

- `INSERT`ing new entities.
- `UPDATE`ing modified managed entities.
- `DELETE`ing removed entities.
- Collection/association table changes.
- Any other actions needed to sync mapping state.

A flush can execute many SQL statements. It does not touch only the most recently modified entity; essentially it synchronizes the current Persistence Context per flush semantics.

## 3. Flush Is Not Commit

~~~java
@Transactional
public void updateOrder(Long id) {
    Order order = entityManager.find(Order.class, id);
    order.confirm();

    entityManager.flush();

    // SQL UPDATE was sent inside the transaction.
    // The transaction can still roll back afterward.
}
~~~

After `flush()`:

- SQL may have executed successfully.
- Constraint errors may have surfaced.
- Locks may have been acquired.
- The database transaction remains open.
- The transaction can still roll back.
- Changes are not yet committed data visible to other transactions per isolation semantics.

~~~text
Managed state
     |
   flush()
     |
     v
SQL executes inside transaction
     |
     +---- commit ----> transaction committed
     |
     +---- rollback --> database changes undone
~~~

Therefore, calling flush repeatedly is not equivalent to committing incrementally. To commit per chunk, separate transaction boundaries must be created.

## 4. Why Does Hibernate Defer SQL?

A key benefit of ORM write-behind is that Hibernate can:

- Group multiple `INSERT`s of the same type.
- Group multiple `UPDATE`s sharing the same SQL shape.
- Order actions appropriately.
- Perform dirty checking at flush time.
- Coordinate FK dependencies and collection changes.
- Bundle prepared statement executions into JDBC batches.

Example:

~~~java
for (int i = 0; i < 100; i++) {
    entityManager.persist(new Product("SKU-" + i));
}
~~~

Inside a transaction with an eligible ID strategy/mapping, Hibernate gets the chance to accumulate many `INSERT` actions before flushing.

Adding `flush()` after every `persist` means each flush sees only a single new entity insert at that moment; batches cannot accumulate across separate flush boundaries.

## 5. Why Does Per-Operation Flushing Degrade Batching?

Code:

~~~java
for (Product product : products) {
    entityManager.persist(product);
    entityManager.flush();
}
~~~

With `hibernate.jdbc.batch_size=50`, you want many executions of the same `INSERT` statement grouped together. Instead, every loop iteration demands immediate synchronization.

The result looks roughly like:

~~~text
flush 1: INSERT 1 row
flush 2: INSERT 1 row
flush 3: INSERT 1 row
...
flush 1000: INSERT 1 row
~~~

Instead of:

~~~text
flush:
  JDBC batch 1: up to 50 INSERTs
  JDBC batch 2: up to 50 INSERTs
  ...
~~~

The JDBC driver may still apply protocol-level optimizations, yet the application prevented Hibernate from accumulating statement executions up to the expected batch size.

## 6. One Flush Can Produce Multiple JDBC Batches

Suppose:

~~~properties
hibernate.jdbc.batch_size=50
~~~

Within a single flush containing 230 `INSERT` statements of the same SQL shape and eligible batching conditions, Hibernate can split them into batches of up to 50, with the remainder in the final batch.

~~~text
230 compatible INSERT executions
       |
       v
Batch 1: 50
Batch 2: 50
Batch 3: 50
Batch 4: 50
Batch 5: 30
~~~

This is an illustrative model. Exact counts depend on action ordering, entity types, SQL shape, driver, generated keys, and other constraints.

A flush spanning multiple entity types or statement shapes creates multiple distinct batch groups, not one single batch for all SQL.

## 7. JDBC Batches Group Only Compatible Statements

Hibernate cannot bundle arbitrary SQL into a single JDBC batch. Executions generally must share the same prepared statement/SQL shape and batching context.

Statements that batch well:

~~~sql
INSERT INTO product (sku, name, price) VALUES (?, ?, ?)
INSERT INTO product (sku, name, price) VALUES (?, ?, ?)
INSERT INTO product (sku, name, price) VALUES (?, ?, ?)
~~~

SQL with differing shapes:

~~~sql
INSERT INTO product (sku, name) VALUES (?, ?)
INSERT INTO product (sku, name, price) VALUES (?, ?, ?)
UPDATE product SET price = ? WHERE id = ?
~~~

fall into separate groups.

Reasons batching efficiency drops:

- Different entity types.
- SQL differing in column count/structure.
- Dynamic insert/update producing varied SQL shapes.
- ID generators requiring immediate `INSERT`.
- Mappings or operations unsupported for batching.
- Overly frequent interleaved flushes.
- Driver/dialect limitations.

## 8. Configuring JDBC Batching

Common Hibernate property:

~~~properties
hibernate.jdbc.batch_size=50
~~~

In Spring Boot:

~~~properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
~~~

Meaning:

- `hibernate.jdbc.batch_size`: maximum statement executions Hibernate tries to group into a JDBC batch.
- `hibernate.order_inserts`: reorders insert actions to improve grouping of identical SQL.
- `hibernate.order_updates`: similarly reorders update actions and can improve batching/lock ordering on suitable workloads.

This is a batching limit/configuration, not a guarantee that every flush hits 50 statements or that every operation can be batched.

Start with a moderate value like 25 or 50 and measure. Do not pick huge batch sizes solely to minimize JDBC calls.

## 9. Flush Interval and JDBC Batch Size Are Different Things

| Parameter | Meaning |
|---|---|
| JDBC batch size | Maximum statement executions grouped in one batch |
| Flush interval | Number of operations/records after which the app calls flush |
| Clear interval | Number of records after which the app detaches all entities |
| Transaction chunk size | Number of records committed within one transaction |

Example:

~~~text
Transaction chunk = 1,000 records
Flush/Clear interval = 100 entities
JDBC batch size = 50 statements
~~~

One transaction can contain 10 flushes; each flush can emit one or more JDBC batches. These values can differ and should be tuned independently.

## 10. Proper Batch Insert Example

~~~java
@Transactional
public void importProducts(List<ProductInput> inputs) {
    int batchSize = 50;
    int count = 0;

    for (ProductInput input : inputs) {
        entityManager.persist(toEntity(input));

        if (++count % batchSize == 0) {
            entityManager.flush();
        }
    }

    entityManager.flush();
}
~~~

This illustrates a single-transaction import. Entities are persisted in groups before flushing, giving Hibernate room to batch compatible statements.

If the list is very large, the Persistence Context can accumulate too many managed entities. In that case, call `flush()` then `clear()` at an appropriate interval, provided code no longer needs old managed references.

## 11. Flush Then Clear When Bounding the Persistence Context

~~~java
@Transactional
public void importProducts(Iterable<ProductInput> inputs) {
    int batchSize = 50;
    int count = 0;

    for (ProductInput input : inputs) {
        entityManager.persist(toEntity(input));

        if (++count % batchSize == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
~~~

Order matters:

1. Accumulate a group of operations.
2. Flush to sync SQL and allow JDBC batching.
3. Clear to detach managed entities and shrink L1 context.
4. Continue with the next group.

`flush()` does not free managed entities. `clear()` before flush detaches pending changes unsynchronized. If flush fails, roll back per policy and do not keep using the `Session` as if the batch succeeded.

## 12. Do Not Clear After Every Single Entity

~~~java
for (ProductInput input : inputs) {
    entityManager.persist(toEntity(input));
    entityManager.flush();
    entityManager.clear();
}
~~~

This pattern flushes per entity and immediately clears. It keeps memory low, yet forfeits batching opportunities and incurs constant flush overhead.

Clear at an interval large enough for useful batches, such as every 50–100 entities in test workloads. If the entity graph is large, base the interval on total managed entities rather than only root object count.

No single number fits every domain; benchmark it.

## 13. Batch Updating Managed Entities

Example:

~~~java
@Transactional
public void increasePrices(List<Long> productIds) {
    int count = 0;

    for (Long id : productIds) {
        Product product = entityManager.find(Product.class, id);

        if (product != null) {
            product.increasePrice();
        }

        if (++count % 50 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
~~~

On flush, Hibernate emits `UPDATE`s for dirty entities. If many rows share the same update SQL shape, JDBC batching can group them.

Still, this example can trigger N SELECTs via per-ID `find()`. Batching `UPDATE`s does not fix read-side N+1 automatically. You can optimize input IDs, load in chunks, or use bulk updates if domain semantics permit.

## 14. Batch Update Differs from Bulk Update

**Batch update via managed entities:**

~~~java
for (Product product : products) {
    product.setActive(false);
}
entityManager.flush();
~~~

Hibernate emits multiple `UPDATE` statements eligible for JDBC batching. Entity lifecycles, dirty checking, and versioning still participate per mapping.

**Bulk JPQL update:**

~~~java
int changed = entityManager.createQuery(
    """
    update Product p
    set p.active = false
    where p.expiryDate < :cutoff
    """
)
.setParameter("cutoff", cutoff)
.executeUpdate();
~~~

This is typically a single set-based `UPDATE` statement, not a batch entity update. Bulk DML bypasses per-entity dirty checking/callbacks and can leave the Persistence Context stale.

Choose based on lifecycle and business rule requirements, not solely because both involve the word "batch."

## 15. Batch Delete

When entity removal semantics are required:

~~~java
@Transactional
public void deleteProducts(List<Long> ids) {
    int count = 0;

    for (Long id : ids) {
        Product product = entityManager.find(Product.class, id);
        if (product != null) {
            entityManager.remove(product);
        }

        if (++count % 50 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
}
~~~

Hibernate can batch compatible `DELETE` statements if mapping/provider/driver support it.

Using bulk `delete from Product` alters per-entity callbacks/cascades/orphan removal and custom delete semantics. With soft deletes or audit requirements, test each delete path separately.

## 16. Spring Data `save()` Differs from `saveAndFlush()`

Spring Data JPA:

~~~java
repository.save(product);
~~~

usually selects `EntityManager.persist()` or `merge()` depending on new-state detection. It does not mean "flush immediately."

Conversely:

~~~java
repository.saveAndFlush(product);
~~~

saves the entity and then flushes the current Persistence Context.

Therefore, this code:

~~~java
for (Product product : products) {
    repository.saveAndFlush(product);
}
~~~

forces a flush after every item, preventing Hibernate from grouping enough insert/update statements into a batch as intended.

Inside a transaction, usually call `save()` for each item or persist in chunks, and flush at the chosen boundary.

## 17. `saveAll()` Does Not Automatically Guarantee One JDBC Batch

~~~java
repository.saveAll(products);
~~~

Spring Data JPA typically iterates over the entities and runs save logic for each one. It does not guarantee the database receives a single batch, nor does it guarantee all entities persist in one JDBC batch.

JDBC batching still depends on:

- Transaction boundaries.
- Hibernate batch configuration.
- ID generation strategy.
- SQL shapes.
- Entity ordering.
- Driver support.
- Flush timing.

`saveAll()` is usually better than the caller invoking `saveAndFlush()` per row, though you should inspect implementation/version behavior and actual SQL.

## 18. `saveAllAndFlush()` Flushes Once After `saveAll`

~~~java
repository.saveAllAndFlush(products);
~~~

This Spring Data JPA method calls `saveAll` and then flushes per the implementation contract of the version in use.

If `products` is a huge `List`, every entity can stay in the Persistence Context until flush. This method does not split the list into chunks or clear the context at intervals automatically.

Use it for moderate datasets; for large imports, control chunking/flushing/clearing manually or use an appropriate Spring Batch writer.

## 19. Do Not Flush Just to Read an ID If the Generator Doesn't Require It

A common reason code flushes prematurely is wanting to read the generated ID right after `persist`.

~~~java
entityManager.persist(product);
entityManager.flush();
Long id = product.getId();
~~~

ID timing depends on `@GeneratedValue` strategy:

- `IDENTITY` usually requires an early `INSERT` to obtain the database-generated key.
- `SEQUENCE` can obtain sequence values prior to `INSERT`.
- UUID/application-generated IDs are available immediately.
- Other generators have their own semantics.

If the ID is already available from the generator, flushing just to read the ID is unnecessary. If `IDENTITY` requires an immediate `INSERT`, that is a batching limitation of the generator itself, not a reason to add explicit flushes after every entity.

## 20. `IDENTITY` Can Prevent Insert Batching

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

With `IDENTITY`, Hibernate usually must `INSERT` the row to obtain the generated identity value. This can prevent or limit JDBC insert batching for entities using that generator.

Consequently, even if you remove `flush()` from the loop, insert batching may still fall short of expectations.

Sequence-based generation:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
~~~

is generally more favorable for JDBC insert batching because IDs can be allocated before `INSERT`. Behavior still depends on database, sequence allocation, dialect, and Hibernate version. Switch ID strategies only when schema/domain allow it and after benchmarking.

## 21. Ordering Increases Batching Opportunities

A flush might contain:

~~~text
INSERT Product A
INSERT Category X
INSERT Product B
INSERT Category Y
INSERT Product C
~~~

Interleaved differing SQL splits batch groups. `hibernate.order_inserts=true` lets Hibernate reorder insert actions to group matching entities/tables/statement shapes where eligible.

Similarly, `hibernate.order_updates=true` can reorder updates.

Trade-offs:

- Hibernate spends extra work sorting actions.
- SQL execution order differs from `persist()` call order.
- Can affect lock acquisition ordering and performance.
- Does not guarantee all statements will batch.

Verify FK constraints, generated IDs, lifecycle assumptions, and DB deadlocks after enabling.

## 22. Dynamic Insert/Update Can Produce Multiple SQL Shapes

Hibernate `@DynamicInsert`/`@DynamicUpdate` can generate SQL containing only required or dirty columns.

This reduces written columns in some workloads, yet entities with different dirty field sets produce distinct SQL shapes:

~~~sql
UPDATE product SET price = ? WHERE id = ?
UPDATE product SET name = ?, price = ? WHERE id = ?
UPDATE product SET active = ? WHERE id = ?
~~~

Each shape is a separate batch group. If every entity modifies different fields, batching efficiency can fall.

Do not enable dynamic SQL solely to update fewer columns; measure both SQL shape diversity and batching impact.

## 23. Versioned Entities and Batching

An entity with an optimistic version:

~~~java
@Version
private long version;
~~~

Hibernate can batch versioned `UPDATE` statements in configurations/drivers that return reliable row counts. Check `hibernate.jdbc.batch_versioned_data` for your Hibernate version and driver.

Batching must not compromise optimistic-lock checking. Hibernate needs accurate affected row counts to detect stale updates. If a driver returns unreliable update counts or batch results, version-specific settings/behaviors can interfere.

Test concurrent updates and verify `OptimisticLockException`/provider exceptions are still raised properly.

## 24. Flushes Can Happen Automatically

Even without calling `entityManager.flush()`, Hibernate can flush according to flush mode.

Common triggers:

- Before transaction commit.
- Before a JPQL/HQL query when pending changes might affect query results and flush mode is `AUTO`.
- When application code calls explicit `flush()`.
- Certain APIs/operations whose semantics require state synchronization.

Example:

~~~java
entityManager.persist(new Product("SKU-NEW"));

Long count = entityManager.createQuery(
    "select count(p) from Product p",
    Long.class
).getSingleResult();
~~~

Under `AUTO` flush mode, Hibernate can flush the `INSERT` before the count query so the result reflects pending changes in the same persistence context.

If a query is unrelated to pending tables/query spaces, Hibernate may skip flushing in some cases. Do not assume every query always flushes or never flushes; it depends on provider, query spaces, and API.

## 25. Query-Triggered Flushes Can Split Batches Unexpectedly

Example:

~~~java
for (ProductInput input : inputs) {
    entityManager.persist(toProduct(input));

    // Existence check query after each insert.
    boolean exists = repository.existsBySku(input.sku());
}
~~~

The query can trigger an auto-flush if it needs to see pending changes. Hibernate then syncs the `INSERT` before running the query, breaking up the batch.

Options include:

- Validating data before starting the write batch.
- Using unique constraints to enforce uniqueness.
- Batching existence checks per chunk.
- Avoiding interleaved SELECTs after every persist when unnecessary.
- Designing an idempotent upsert/database-specific strategy if appropriate.

Do not lower the flush mode just to dodge query-triggered flushes if doing so breaks query correctness or consistency semantics.

## 26. Jakarta Persistence `FlushModeType.AUTO` and `COMMIT`

Standard JPA `FlushModeType` has two main modes:

~~~java
entityManager.setFlushMode(FlushModeType.AUTO);
~~~

- `AUTO`: the provider must ensure pending changes that could affect query results are visible per specification semantics; the provider may flush.
- `COMMIT`: the provider defers flushing until commit per contract; queries might not see unflushed pending changes depending on semantics/provider.

Do not use `COMMIT` to suppress per-query flushes without checking correctness. If a query must see pending inserts/updates, explicit flushing may be required.

## 27. Hibernate `FlushMode` Adds Provider-Specific Options

Hibernate `Session` has its own flush modes such as `AUTO`, `COMMIT`, `ALWAYS`, and `MANUAL` depending on version/API.

~~~java
Session session = entityManager.unwrap(Session.class);
session.setHibernateFlushMode(FlushMode.MANUAL);
~~~

`MANUAL` can minimize auto-flushes in controlled workloads, yet puts full responsibility on the application to flush at the right time. If you forget to flush, pending data may not be persisted as expected before the context closes.

`ALWAYS` can flush before every query and add heavy overhead. Use Hibernate-specific modes only when you fully understand query visibility, transaction lifecycles, and version behavior.

Do not confuse Hibernate `FlushMode` with JPA `FlushModeType`; their packages and types differ.

## 28. Native Queries and Flush Behavior Need Separate Verification

Native SQL does not necessarily share the same query-space awareness as JPQL/HQL. Auto-flush behavior can vary depending on:

- Whether the native query runs via `EntityManager` or Hibernate `Session`.
- Flush mode.
- Whether synchronized query spaces are declared.
- Hibernate version.

For instance, Hibernate `Session` can declare synchronized query spaces on a native query so the provider knows affected tables:

~~~java
NativeQuery<?> query = session.createNativeQuery(
    "select count(*) from product"
);
query.addSynchronizedEntityClass(Product.class);
~~~

Exact APIs vary by Hibernate version. If native SQL must observe pending ORM writes, design explicit flushes/synchronized spaces and test them. Do not rely on accidental behavior of a test database.

## 29. Why Not Flush Arbitrarily Inside Helper Methods?

A helper:

~~~java
public void addLine(Order order, OrderLine line) {
    order.addLine(line);
    entityManager.flush();
}
~~~

may be invoked multiple times inside one transaction. The helper forces flushing the entire Persistence Context, not just the newly added `OrderLine`.

Consequences:

- Unrelated entities also get dirty-checked/flushed.
- JDBC batches across multiple aggregates get split.
- Constraint errors surface prematurely.
- SQL execution order shifts.
- The helper introduces persistence side effects hidden from callers.

Place flushes at deliberate unit-of-work boundaries rather than scattering them across domain/helper methods.

## 30. Per-Item Flushing Also Increases Dirty-Checking Work

On every flush, Hibernate must inspect pending state in the Persistence Context. In a stateful `Session`, managed entity counts climb unless cleared.

Flushing after every item:

- Can force Hibernate to scan an ever-growing number of managed entries.
- Re-processes the action queue/collection changes repeatedly.
- Increases ORM/JDBC boundary crossings.
- Shrinks JDBC batches.
- Can add major cumulative overhead on long jobs.

Exact cost depends on bytecode enhancement, entity mappings, dirty-checking optimizations, and managed entity counts. Do not claim every flush scans all fields identically; measure on your actual mappings.

## 31. Over-Frequent Flushing Does Not Release Locks

Some developers flush after every row hoping the database is "done" and frees resources. However, flush does not commit the transaction.

Row/table locks can stay held until transaction completion. Connections may remain held; transaction logs/MVCC snapshots stay active per DB semantics.

To release locks between chunks, commit each transaction chunk and start a new transaction—and accept the corresponding partial-progress/restart semantics.

## 32. Constraint Errors Surface at Flush

~~~java
entityManager.persist(new Product("DUPLICATE-SKU"));
entityManager.flush();
~~~

A unique constraint violation can surface immediately when the `INSERT` runs. Without an explicit flush, the error may surface only at auto-flush or commit.

Frequent flushing surfaces errors earlier inside a loop, yet does not automatically make data "safer."

When flush throws an exception:

- The transaction may already be marked rollback-only or the database transaction may be in an errored state.
- Do not proceed writing remaining rows normally.
- Roll back per the transaction manager.
- Close/discard the persistence context if provider state is no longer safe.
- Retry the chunk in a fresh unit of work if the error is transient and the operation is idempotent.

## 33. Do Not Catch Flush Errors and Continue in the Same Transaction

Anti-pattern:

~~~java
for (Product product : products) {
    entityManager.persist(product);

    try {
        entityManager.flush();
    } catch (PersistenceException ex) {
        log.warn("Skip row", ex);
        // Continuing to use the same EntityManager.
    }
}
~~~

After a persistence exception, the transaction and `Session` are generally no longer safe to continue. On DBs like PostgreSQL, a statement error aborts the transaction until rollback.

To skip bad records:

- Validate prior to persisting when possible.
- Separate record validation from write transactions.
- Use small chunks so errors roll back a bounded scope.
- Use an explicitly supported savepoint strategy if genuinely required.
- Record rejected items in a separate transaction after rollback.
- Do not assume catching an exception lets you continue inside the same unit of work.

## 34. Spring Data: `saveAndFlush` in a Loop

Poor:

~~~java
@Transactional
public void importProducts(List<Product> products) {
    for (Product product : products) {
        repository.saveAndFlush(product);
    }
}
~~~

Each iteration calls `saveAndFlush()`, requesting a flush of the current Persistence Context. It can flush other pending changes in the same transaction, not only the passed entity.

Better for moderate datasets:

~~~java
@Transactional
public void importProducts(List<Product> products) {
    for (Product product : products) {
        repository.save(product);
    }

    entityManager.flush();
}
~~~

For large datasets, split by intervals:

~~~java
@Transactional
public void importProducts(List<Product> products) {
    int count = 0;

    for (Product product : products) {
        repository.save(product);

        if (++count % 50 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
}
~~~

Ensure code does not retain or mutate entities detached after `clear()`.

## 35. `saveAll()` and `saveAllAndFlush()`

| Method | General meaning |
|---|---|
| `save(entity)` | Saves entity via persist/merge decision |
| `saveAll(entities)` | Saves an iterable; does not guarantee JDBC batching on its own |
| `saveAndFlush(entity)` | Saves and flushes the Persistence Context |
| `saveAllAndFlush(entities)` | Saves the entire iterable and then flushes |

These methods belong to Spring Data JPA. Implementation details can vary by version, yet `saveAllAndFlush()` should never be mistaken for a transaction commit or an automatic chunk processor.

For batch imports, you can use `saveAll()` inside a transaction and flush once or in chunks with Hibernate JDBC batching enabled. Inspect generated SQL, entity state, and memory.

## 36. Bulk DML Does Not Need Per-Row Flushing

If all old `Product`s must become inactive:

~~~java
int count = entityManager.createQuery(
    """
    update Product p
    set p.active = false
    where p.expiryDate < :cutoff
    """
)
.setParameter("cutoff", cutoff)
.executeUpdate();
~~~

This is a set-based `UPDATE`. The database executes one statement by predicate instead of the application loading/updating each entity.

If pending managed changes exist before the bulk query, check flush semantics to avoid losing or overwriting edits. After bulk DML, the Persistence Context can become stale; typically flush pending changes beforehand (if any) and clear afterward as appropriate.

Bulk DML bypasses per-entity callbacks/cascades/dirty checking and requires separate handling for versions, auditing, and caches.

## 37. Transaction Chunking Differs from Flush Intervals

Example:

~~~java
@Transactional
public void importOneMillion() {
    for (Product product : allProducts()) {
        entityManager.persist(product);

        if (count % 100 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }
}
~~~

Even with flush/clear every 100 rows, all one million rows still belong to **one transaction**. Connections and transaction resources can be held for a long time; a failure near the end rolls back everything.

If the domain permits partial commits:

~~~text
Chunk 1: BEGIN -> 1,000 rows -> COMMIT
Chunk 2: BEGIN -> 1,000 rows -> COMMIT
Chunk 3: BEGIN -> 1,000 rows -> COMMIT
~~~

Each transaction chunk can span multiple flush/clear intervals. Checkpoints/idempotency/retries are needed for safe restarts.

## 38. A Three-Tier Batch Import Design

~~~text
Input chunk: 1,000 records
    |
    +-- ORM flush/clear every 100 entities
    |       |
    |       +-- flush
    |       +-- clear
    |       +-- next 100
    |
    +-- JDBC batch size: up to 50 compatible statements
    |
    +-- Transaction commit after chunk
    |
    +-- Save checkpoint after commit
~~~

Each boundary has its own role:

- Input chunk bounds records held in memory.
- Flush/clear interval bounds the ORM context.
- JDBC batch size controls statement grouping.
- Transaction chunk controls atomicity and lock lifetime.
- Checkpoint after commit supports restarts.

All intervals do not have to use the same number.

## 39. Batch Updates and SQL Ordering

With multiple entities:

~~~java
for (Product product : products) {
    product.changeCategory(category);
    product.updatePrice(...);
}
entityManager.flush();
~~~

Hibernate can emit `UPDATE`s of the same SQL shape from the action queue. `hibernate.order_updates=true` can sort them to improve batching and reduce some deadlock patterns caused by differing update orders.

However, ordering does not guarantee the DB will not deadlock; transaction concurrency, indexes, FK locks, and access patterns still matter.

Test under concurrent workloads if ordering is enabled for production optimization.

## 40. Batch Inserts with Parent-Child Associations

When inserting a graph:

~~~java
for (OrderInput input : inputs) {
    Order order = map(input);

    for (OrderLine line : order.getLines()) {
        line.setOrder(order);
    }

    entityManager.persist(order);
}
entityManager.flush();
~~~

Hibernate must respect FK dependencies and mapping ownership. It can emit parent `INSERT`s before child `INSERT`s, while batching groups by entity/table.

Do not flush after every child or parent needlessly. Also do not clear while a graph is mid-pending; flush completely at aggregate/chunk boundaries before clearing.

## 41. Batching Does Not Mean One Network Round Trip

JDBC `executeBatch()` lets the driver send multiple executions in a batched fashion. However:

- The driver may rewrite the batch into a multi-row `INSERT`.
- The driver may send multiple protocol messages.
- The database still checks constraints/indexes per row or per engine implementation.
- Batches may be split by packet/parameter limits.
- Generated keys can alter behavior.

Therefore, do not calculate network round trips by counting `persist()` or flush calls. Use driver/DB metrics and actual benchmarks.

## 42. Batching with Versioned Updates Must Preserve Row-Count Semantics

With `@Version`, each `UPDATE` has an optimistic-lock predicate:

~~~sql
UPDATE product
SET price = ?, version = ?
WHERE id = ? AND version = ?
~~~

Batch execution must return update counts sufficient for Hibernate to detect stale rows. Drivers may return `SUCCESS_NO_INFO` or specific batch result behaviors; Hibernate version/configuration must be compatible.

Test:

- Successfully updating multiple rows.
- One row modified concurrently.
- Optimistic lock conflict raised.
- Batch rolls back the transaction cleanly.
- Enabling batching does not drop concurrency checks.

## 43. Oversized Batch Sizes Can Also Hurt

Large values can:

- Increase memory for parameter/batch buffers.
- Lengthen each flush/`executeBatch`.
- Exceed driver packet or parameter limits.
- Lengthen transaction/lock durations.
- Increase rollback costs.
- Spike database CPU/IO pressure.
- Increase tail latency for competing workloads.

Tune in small steps: 0 (off), 10, 25, 50, 100. Hold dataset, DB, concurrency, and transaction boundaries fixed; compare throughput, p95, heap, GC, batch size distribution, and DB waits.

## 44. Undersized Batch Sizes or Overly Short Flush Intervals

If batch size is 50 yet you flush every 2 entities, each flush ends its batch with only 2 executions. You configured batch size 50, yet the workload never gives Hibernate a chance to use it.

If flush interval is 100 yet each transaction only processes 20 records, the maximum effective batch size is still capped by the records in that transaction/chunk.

Consider the relationship:

~~~text
effective batch size <=
min(configured JDBC batch size,
    compatible statements available before batch boundary)
~~~

This is a mental model, not a formula covering every driver/provider implementation.

## 45. SQL Logs Help Reveal Flush Boundaries

Hibernate 6 typically uses:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

SQL logs show whether `INSERT`/`UPDATE` statements appear after every record or in groups. However, SQL logs alone are usually not enough to prove the driver actually sent a JDBC batch.

Bind logging can expose PII/secrets; enable only under strict control on synthetic data or with redaction/access policies.

Combine datasource proxies, JDBC driver metrics, Hibernate Statistics, and DB monitoring to observe actual batch execution.

## 46. Hibernate Statistics and Batch Observations

You can enable:

~~~properties
hibernate.generate_statistics=true
~~~

Statistics provide counters such as entity inserts/updates, flush count, prepared statement count, and cache statistics depending on version.

~~~java
Statistics stats = sessionFactory.getStatistics();

long flushesBefore = stats.getFlushCount();
long insertsBefore = stats.getEntityInsertCount();

// Run one isolated batch.

long flushes =
    stats.getFlushCount() - flushesBefore;
long inserts =
    stats.getEntityInsertCount() - insertsBefore;
~~~

`prepareStatementCount` does not equal network round trips or batch executions. Statistics are `SessionFactory`-wide and concurrent workloads pollute them; use isolated tests.

Datasource proxies or JDBC instrumentation can help count `addBatch()`/`executeBatch()` calls and actual batch sizes.

## 47. Test Proving Per-Row Flushing Causes More Flushes

A test can compare two strategies against a reset test database:

~~~java
@Test
void comparePerRowFlushWithChunkFlush() {
    // Strategy A: persist + flush per entity.
    // Capture flush count and JDBC batch executions.

    // Reset test data/statistics.

    // Strategy B: persist many entities, flush once per chunk.
    // Capture the same metrics.
}
~~~

Do not assert hardcoded absolute numbers if Hibernate/driver versions vary. Tests should confirm:

- The per-row strategy creates significantly more flush boundaries.
- The chunk strategy lets Hibernate form larger batches.
- Final persisted row counts match.
- Transaction outcomes are correct.
- SQL/driver instrumentation shows actual batching when mappings support it.

## 48. Testing with `IDENTITY` and `SEQUENCE`

Create two mappings in the test schema:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

and:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
~~~

Run the same workload, batch size, and transaction settings. Compare:

- `INSERT` timing.
- JDBC batch executions.
- Generated ID availability.
- SQL count.
- Throughput.
- DB sequence/identity behavior.

Do not assume every DBMS supports `SEQUENCE` identically; MySQL uses identity/auto-increment, whereas PostgreSQL supports sequences. Test against the production dialect.

## 49. Testing Query-Triggered Automatic Flushes

Scenario:

~~~java
entityManager.persist(new Product("SKU-AUTO"));

Long count = entityManager.createQuery(
    "select count(p) from Product p",
    Long.class
).getSingleResult();
~~~

Under `AUTO` mode, the query may need to see the pending insert and trigger a flush.

Another test can query an unrelated entity/table to observe whether the provider skips flushing via query-space analysis. Exact behavior depends on Hibernate version.

Do not write tests demanding every query must flush or never flush. Test the required business behavior: does the query observe pending state under the configured flush mode?

## 50. Testing That Flush Is Not Commit

Transaction test:

1. Persist an entity.
2. Call `flush`.
3. Throw an exception or roll back.
4. Open a fresh transaction/`EntityManager`.
5. Assert the row was not committed.

This proves explicit flushing does not change a transaction's outcome to committed.

If your test framework auto-rolls back test transactions at the end of methods, design explicit commit/rollback boundaries so test transactions are not confused with service transactions.

## 51. Testing Flush Intervals and Clearing for Memory

For large batches, compare:

- Persist all then flush once.
- Flush by chunks.
- Flush + clear by chunks.
- Flush after every entity.

Observe:

- Peak heap and allocation rate.
- GC pauses.
- Managed entity count if instrumented.
- Flush duration.
- JDBC batch sizes.
- Transaction duration.
- Rows/second.

Clearing shrinks L1 context, yet application `List`s can still retain references. To test memory meaningfully, use streaming inputs and avoid keeping every processed entity in a collection.

## 52. Do Not Use `System.gc()` to Compensate for Flush Design

~~~java
entityManager.flush();
System.gc();
~~~

`System.gc()` does not stop the Persistence Context from holding managed entities, nor does it guarantee GC runs immediately. To bound L1 memory, clear at the right boundary; if heap still grows, analyze retaining paths.

Never invoke GC after every batch in production; it can trigger full-GC pauses and hurt throughput.

## 53. When Is Early Flushing Reasonable?

Early flushing is not always wrong. Valid cases for explicit flush include:

- Detecting constraint violations at a specific boundary.
- Needing a DB-generated value/trigger output before continuing.
- Ensuring native or other queries see pending changes.
- Synchronizing before `clear`/`detach`.
- Separating a write phase from a read-after-write phase within the same transaction.
- Enforcing statement ordering ahead of a DB-dependent operation.

Flush when correctness or resource boundaries require it, not after every setter/persist/save.

## 54. Flushing Before Clearing Is a Common Boundary

When shrinking the Persistence Context:

~~~java
entityManager.flush();
entityManager.clear();
~~~

This is a sensible boundary in batch processing. It still allows JDBC batching within each group prior to clearing.

Watch out for:

- `clear` detaches all managed entities in the context.
- Do not reuse old objects as managed.
- Do not `clear` while unflushed pending changes remain.
- If flush fails, roll back and handle the `Session` per proper lifecycle.
- Do not hold a huge graph in application memory thinking `clear` freed the heap.

## 55. Spring Batch Chunk Writers

Spring Batch typically models one transaction per chunk:

~~~text
ItemReader -> ItemProcessor -> ItemWriter
                         |
                    commit interval
                         |
                       commit
~~~

Conceptual example:

~~~java
new StepBuilder("productImport", jobRepository)
    .<ProductInput, Product>chunk(1000, transactionManager)
    .reader(reader)
    .processor(processor)
    .writer(writer)
    .build();
~~~

Chunk size governs the transaction commit interval. The writer still needs an appropriate Hibernate/JPA flush strategy; do not call `saveAndFlush` per item inside the writer if batching is the goal.

Spring Batch writer implementations may flush according to their own version contracts. Check the writer's behavior before adding redundant explicit flushes/clears.

## 56. TransactionTemplate for Chunk Boundaries

For applications not using Spring Batch:

~~~java
for (List<ProductInput> chunk : chunks(inputs, 1000)) {
    transactionTemplate.executeWithoutResult(status -> {
        int count = 0;

        for (ProductInput input : chunk) {
            entityManager.persist(toEntity(input));

            if (++count % 100 == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        entityManager.flush();
    });
}
~~~

This is pseudocode: ensure the transaction-scoped `EntityManager`/persistence context is managed by Spring and each callback gets a fresh transaction per your transaction manager. Do not share managed entities across callbacks.

Chunk commits create partial progress; checkpoints/idempotency/retries are needed if jobs can restart.

## 57. A Large Transaction Can Still Contain Many JDBC Batches

Example:

~~~java
@Transactional
public void importAll() {
    for (int i = 0; i < 100_000; i++) {
        entityManager.persist(createProduct(i));

        if ((i + 1) % 100 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }
}
~~~

Every 100 records are flushed/cleared, yet the whole method still runs inside one transaction. JDBC batches work inside that transaction; commit occurs only when the method exits the transaction interceptor.

This can work if all-or-nothing atomicity is required and the DB tolerates long transactions. Otherwise, split into separate transaction chunks.

## 58. Reasons Batching Might Still Fail After Removing Per-Row Flushes

If batches still hold only one or a few statements:

1. `hibernate.jdbc.batch_size` was not applied to the runtime `SessionFactory`.
2. The entity uses the `IDENTITY` generator.
3. SQL shapes differ due to dynamic insert/update or varying field sets.
4. Multiple entity/table writes are interleaved without ordering.
5. Flush/query boundaries happen too often.
6. Driver/dialect lacks support or imposes limits.
7. Generated keys/result handling blocks batching.
8. Versioned updates/row-count behavior is incompatible.
9. The transaction does not span the writes meant to be batched.
10. Code actually calls `saveAndFlush()` or hits query-triggered auto-flushes.

Inspect SQL and JDBC instrumentation before refactoring mappings wholesale.

## 59. Batch Write Design Checklist

**Flush behavior**

- [ ] Is there an explicit flush after every item?
- [ ] Is `saveAndFlush()` called inside a loop?
- [ ] Do queries interleaved between persist/updates trigger `AUTO` flushes?
- [ ] Does the chosen flush mode preserve proper query visibility?
- [ ] Do flushes happen only at necessary boundaries?

**JDBC batching**

- [ ] Is `hibernate.jdbc.batch_size` active in runtime config?
- [ ] Are SQL shapes uniform enough to group?
- [ ] Does the ID generator allow insert batching?
- [ ] Do `order_inserts`/`order_updates` help on this workload?
- [ ] Do the driver and dialect support it?
- [ ] Have actual JDBC batch executions been measured?

**Memory and transactions**

- [ ] Does the Persistence Context need interval `flush+clear`?
- [ ] Does `clear` happen only after successful flush?
- [ ] Is transaction chunk size appropriate?
- [ ] Are connections/locks kept short enough?
- [ ] Are checkpoints/idempotency present for partial commits?

**Correctness**

- [ ] Are constraint errors handled at the right boundary?
- [ ] Are chunk rollbacks and `Session` lifecycles safe?
- [ ] Is optimistic locking still checked?
- [ ] Are cascade/FK orderings valid?
- [ ] Does bulk DML preserve required callbacks/cache semantics?

## 60. Practice Exercises

1. Implement a 1,000-Product import calling `flush()` after every `persist()`; measure flush count.
2. Switch to flushing every 50 entities; compare SQL/throughput.
3. Enable `hibernate.jdbc.batch_size=50`; measure actual `executeBatch()` calls via a datasource proxy.
4. Test `saveAndFlush()` in a loop vs. `saveAll()` inside a single transaction.
5. Call `saveAllAndFlush()` with a large `List`; observe Persistence Context and heap.
6. Compare `IDENTITY` vs. `SEQUENCE` on a production-like DB.
7. Enable `order_inserts`/`order_updates`; measure batch sizes and lock behavior.
8. Interleave a query after each persist to observe auto-flush.
9. Test `FlushModeType.COMMIT`; verify query visibility and explicit flush requirements.
10. Trigger a unique constraint violation mid-chunk; verify rollback and `Session` disposal.
11. Flush + clear every 100 entities in a 1,000-row transaction; check memory and commit behavior.
12. Split transactions into 1,000-row chunks; test checkpoint/restart after a failed chunk.
13. Compare managed-entity batch updates with bulk JPQL updates; verify callbacks/version/cache behavior.
14. Test batch updates with `@Version` and a concurrent transaction.
15. Benchmark batch sizes 0, 10, 25, 50, 100 on the same workload and report rows/second, p95, heap, and DB waits.

## 61. Decision Diagram

~~~mermaid
flowchart TD
    A["Multiple write operations in a use case"] --> B{"Correctness reason requiring immediate flush?"}
    B -- "Yes" --> C["Flush at required boundary"]
    B -- "No" --> D["Let Hibernate accumulate pending actions"]
    C --> E{"Need to bound Persistence Context?"}
    D --> E
    E -- "Yes" --> F["Flush per chunk then clear"]
    E -- "No" --> G["Flush at end of unit of work"]
    F --> H["JDBC batch per SQL shape/config"]
    G --> H
    H --> I{"Transaction too long?"}
    I -- "Yes" --> J["Split into transaction chunks + checkpoint"]
    I -- "No" --> K["Commit transaction"]
    J --> L["Measure SQL batches, heap, locks, and throughput"]
    K --> L
~~~

## 62. References

- [Hibernate ORM User Guide — Batching](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html) — JDBC batching, ordering, identifier generation, and batch processing.
- [Hibernate ORM User Guide — Flushing](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html) — Persistence Context synchronization and flush modes.
- [Hibernate ORM Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/) — `Session`, `FlushMode`, query APIs, and version-specific behavior.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — `EntityManager.flush()` and `FlushModeType`.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — `save`, `saveAll`, `saveAndFlush`, modifying queries, and repository transactions.
- [Spring Batch Reference](https://docs.spring.io/spring-batch/reference/) — chunk-oriented processing, commit intervals, retry, and restart.
- [JDBC API — PreparedStatement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html) — `addBatch`, `executeBatch`, and batch update counts.

Pages marked `current` may describe newer behavior than your application. In particular, `IDENTITY` batching, native-query auto-flush, versioned batching, and Hibernate flush modes should be verified against Javadocs/release notes for your exact deployed version.

## 63. Summary

**Flushing after every operation usually costs Hibernate the chance to accumulate enough statement executions to build effective JDBC batches.**

- `flush()` syncs all pending Persistence Context state to SQL inside the current transaction; it does not commit.
- `hibernate.jdbc.batch_size` only enables grouping compatible statements; it does not guarantee every SQL statement is batched.
- Flushing after every `persist()` or `saveAndFlush()` in a loop typically yields tiny batches and adds overhead.
- `save()`/`saveAll()` do not imply JDBC batching automatically; transactions, matching SQL shapes, eligible ID strategies, and driver support are required.
- `IDENTITY`, query-triggered auto-flushes, dynamic SQL, and statement ordering can reduce batching.
- To bound L1 memory, use `flush()+clear()` per chunk; to release locks/connections between chunks, commit separate transactions.
- Constraint errors can surface at flush; after a persistence exception, roll back and use a new unit of work per policy.
- Measure JDBC `executeBatch()`, batch sizes, SQL, heap, GC, connection pool, and DB waits to verify gains.

Place flushes at **boundaries meaningful for correctness or resource management**, rather than scattering them after every operation. Only when Hibernate has enough compatible operations to group can JDBC batching reduce communication overhead and raise bulk-write throughput.
