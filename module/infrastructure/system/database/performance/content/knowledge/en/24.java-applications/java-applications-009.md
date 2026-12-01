# Persistence Context, Dirty Checking, and Flush Operations When Processing Many Records

In a Java application using JPA/Hibernate, calling `persist()` or modifying an entity attribute does not necessarily send SQL to the database immediately. The ORM typically manages entities inside a **persistence context**, tracks their state, and synchronizes changes to the database when performing a **flush**. This mechanism lets business code work with objects, yet when processing thousands or millions of records without managing the persistence context, memory can climb continuously, dirty checking burns extra CPU, and actual SQL counts can exceed expectations.

This lesson belongs to the **Java Applications** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module builds a database performance optimization methodology grounded in workload measurement, execution plans, statistics, and data access mechanics; it covers index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory, and post-change verification. Therefore, optimizing persistence context, dirty checking, and flush requires inspecting JVM-side ORM cost, JDBC round trips, database transactions/locks, and data correctness after every batch.

## 1. What Is a Persistence Context?

A persistence context is the management scope for entities tracked by an `EntityManager`. In Hibernate, the corresponding concept is commonly called the first-level cache or `Session` persistence context.

The persistence context handles several responsibilities:

- Tracking managed entities and their states.
- Maintaining an identity map: within the same persistence context, an entity with the same entity type and primary key is represented by the same managed object instance.
- Retaining information needed to detect changes against loaded or previously synchronized state.
- Scheduling INSERT, UPDATE, and DELETE operations to execute on flush.
- Coordinating cascades, relationship management, and ORM synchronization.

Example:

```java
Order first = entityManager.find(Order.class, 100L);
Order second = entityManager.find(Order.class, 100L);

assert first == second;
```

Within the same persistence context, the second lookup normally returns the already-managed object rather than creating another managed object for the same identity. This prevents multiple copies of the same row's state within one unit of work.

A persistence context is not a system-wide shared cache. It is typically scoped to a transaction or unit of work; JPA also defines extended persistence contexts in certain models. The first-level cache belongs to an individual persistence context, whereas a provider's second-level cache is a separate, broader-scoped mechanism.

### 1.1. Persistence Context and Transactions

In typical Java applications, a transactional service method uses a persistence context bound to the transaction. When the transaction ends, a transaction-scoped persistence context is normally closed or terminated according to container/framework lifecycle rules.

Never share an active `EntityManager` across multiple threads. `EntityManager` and its persistence context are not designed to be manipulated concurrently by multiple threads as thread-safe objects. Each transaction or unit of work needs a properly scoped context.

## 2. Entity Lifecycle States

JPA describes four primary entity states:

| State | Meaning | Example Operation |
|---|---|---|
| New/Transient | New object not managed by any persistence context and without a managed DB identity | `new Order()` |
| Managed/Persistent | Entity currently tracked by the persistence context | `persist()`, `find()`, queries returning managed entities |
| Detached | Entity that was previously managed but is no longer tracked by the context | After `clear()`, `detach()`, or closing the context |
| Removed | Managed entity marked for deletion on synchronization | `remove(entity)` |

Example:

```java
Order order = new Order();                 // transient
entityManager.persist(order);              // managed
order.setStatus(OrderStatus.CONFIRMED);    // mutation on managed entity
entityManager.detach(order);               // detached
```

Once an entity is detached, subsequent mutations on the object are no longer automatically detected by the current persistence context. To persist detached changes, use `merge()` according to JPA semantics.

### 2.1. `persist()` and `merge()` Are Not the Same

`persist()` transitions a new entity into the managed state. `merge()` copies state from the passed object into a managed instance and returns that managed instance. The original object does not itself become managed simply because `merge()` was called.

```java
Order detached = loadOutsideCurrentContext();
detached.setStatus(OrderStatus.PAID);

Order managed = entityManager.merge(detached);
managed.setNote("Reconciled");
```

Subsequent edits that must be tracked should happen on `managed`. If code continues mutating `detached`, the persistence context does not track those changes. Calling `merge()` on a large detached object inside a loop can increase read, copy, and synchronization work; for new batch inserts, `persist()` is usually more appropriate.

## 3. How Does Dirty Checking Work?

Dirty checking is the mechanism by which an ORM detects modified managed entities to emit SQL UPDATEs at flush time. Rather than forcing the application to call `update()` on every object, the ORM compares current state with known state or uses change-tracking hooks to identify modified properties.

Example:

```java
Order order = entityManager.find(Order.class, 100L);
order.setStatus(OrderStatus.SHIPPED);

// SQL UPDATE does not necessarily fire at the setStatus() line.
entityManager.flush();
```

On flush, Hibernate/JPA detects that `status` changed and may emit SQL similar to:

```sql
UPDATE orders
SET status = ?
WHERE order_id = ?;
```

Exact SQL depends on mapping, version columns, dynamic update settings, dialect, and provider. Some providers update all mapped columns in the UPDATE statement; do not assume SQL always contains only the single modified column.

### 3.1. Snapshot-Based Dirty Checking

A common implementation stores a snapshot of entity state upon loading or synchronization. On flush, the ORM compares current state against the snapshot to determine dirty entities. This is conceptually simple yet carries costs:

- Memory to hold entities and comparison state.
- CPU to traverse entities/properties on flush.
- Work to build SQL and bind parameters for modified entities.
- Overhead for managing collections and associations when they change too.

If a persistence context holds hundreds of thousands of managed entities, a single flush may have to inspect a huge number of objects, including unmodified ones. Actual cost depends on provider, mapping, and enhancement settings.

### 3.2. Bytecode Enhancement and Change Tracking

Hibernate can use bytecode enhancement to track property changes at a finer grain depending on configuration and version. This can cut snapshot-comparison work in some cases, yet does not eliminate the cost of retaining managed entities, associations, collections, or dirty instances. Do not enable enhancement blindly just because you heard dirty checking is slow; measure against your real mappings and workload.

### 3.3. Dirty Checking Does Not Mean Immediate Writes

A setter only mutates the object in the JVM. Dirty checking normally runs at flush time. Before flush, data in the persistence context can differ from committed database state. If the transaction rolls back, uncommitted changes do not become durable.

## 4. What Is Flush and How Does It Differ from Commit?

**Flush** synchronizes changes managed in the persistence context down to the database by emitting the required SQL statements. **Commit** completes the transaction successfully and makes its changes durable per the database's transaction semantics.

| Operation | Meaning | Ends Transaction? |
|---|---|---|
| `persist()` | Enlists a new entity into the persistence context | No |
| Mutate managed entity property | Mutates state in the JVM, tracked by ORM | No |
| `flush()` | Sends SQL synchronizing changes to the DB within the current transaction | No |
| `commit()` | Commits the transaction; providers normally flush before commit per JPA rules | Yes |
| `rollback()` | Discards uncommitted changes in the transaction | Yes |

Flush does not equal commit. After a flush, SQL has executed and constraints may have been checked, yet the transaction remains open; other transactions normally cannot see uncommitted changes depending on DB isolation level. If rollback happens afterward, flushed changes are still rolled back.

### 4.1. Why Flush Explicitly?

Explicit flushing can be useful when you want to:

- Catch constraint violations early before a subsequent processing step.
- Ensure pending changes are synchronized before a specific query or native SQL statement.
- Release part of the pending state from the persistence context using `flush()` + `clear()` in batches.
- Measure SQL synchronization cost separately instead of deferring everything until transaction end.

Do not call `flush()` after every single entity without a reason. Over-frequent flushing breaks up JDBC batches, increases round trips, and forfeits statement coalescing opportunities.

### 4.2. Flush Does Not Release Locks or Transaction Resources

Flush sends SQL to the DB while keeping the transaction open. Locks acquired by the transaction persist until commit/rollback; snapshots and transaction resources may also remain held. Thus, `flush()` does not replace splitting transactions when you need to shorten lock hold times or bound rollback work.

## 5. When Does JPA/Hibernate Auto-Flush?

Flush timing depends on flush mode, provider, and operation type.

### 5.1. `FlushModeType.AUTO`

This is the default JPA flush mode in many contexts. The provider must ensure relevant pending changes are synchronized so queries observe them per JPA semantics. Hibernate often flushes before a query when that query could be affected by pending persistence-context changes.

Example:

```java
entityManager.persist(new Product("SKU-01", "Keyboard"));

// Provider may flush before the query if needed to ensure accurate results.
List<Product> products = entityManager.createQuery(
    "select p from Product p where p.sku = :sku", Product.class)
    .setParameter("sku", "SKU-01")
    .getResultList();
```

Do not rely on provider internals flushing identically across every query type. Check SQL logs and documentation for your exact version.

### 5.2. `FlushModeType.COMMIT`

This mode aims to defer flushing until commit. Providers may still flush early in certain scenarios; do not assume `COMMIT` forbids all pre-commit flushes. Nor should you rely on a JPQL query reflecting all pending changes prior to synchronization unless semantics and provider behavior guarantee it.

### 5.3. Hibernate-Specific Flush Modes

Hibernate provides native flush modes beyond the JPA enum—such as `MANUAL`, `COMMIT`, `AUTO`, or `ALWAYS` depending on version. `MANUAL` shifts more flush responsibility onto application code and changes when data hits the DB. Use it only when transaction lifecycles are fully understood and thoroughly tested; forgetting to flush can silently drop expected synchronization.

## 6. SQL Ordering During Flush

Hibernate does not necessarily emit SQL in the exact order Java calls were invoked. The provider manages an action queue and reorders operations by action type to satisfy constraints and leverage batching. A typical order might run inserts, updates, collection operations, and deletes per internal rules, though you should not depend on exact ordering outside provider guarantees.

This matters when:

- Foreign keys link parent and child entities.
- Unique constraints exist where mutations temporarily collide on values.
- Concurrent transactions update rows in conflicting orders, causing deadlocks.
- `hibernate.order_inserts` or `hibernate.order_updates` is enabled to group compatible statements.

When business ordering matters, model relationships and constraints properly, structure transactions appropriately, and test against a real database. Do not rely on the order of `persist()` calls alone to infer exact SQL ordering.

## 7. Why Processing Many Entities in One Persistence Context Consumes Memory

When calling `persist()` per record, managed entities normally stay in the persistence context until detached, cleared, or the context closes. The ORM retains the identity map, snapshots/change tracking, collections, and linked associations.

A loop like this can steadily grow the persistence context:

```java
for (OrderInput input : inputs) {
    Order order = new Order(input.customerId(), input.totalAmount());
    entityManager.persist(order);
}
```

If `inputs` holds hundreds of thousands of items, managed entity count grows accordingly. Consequences can include:

- Growing heap usage and more frequent GC.
- Dirty checking scanning vast numbers of entities on flush.
- Snapshots and collection metadata consuming extra memory.
- A massive, slow flush at the end of the transaction.
- Long-held transaction locks, increasing blocking and rollback cost.
- Poor JDBC batching if flushing happens too late or statement shapes mismatch.

Not all entities weigh the same. Bidirectional associations, large collections, eager loading, bytecode enhancement, and dirty state can change memory cost dramatically.

## 8. Flushing and Clearing in Batches

For large batches, a standard pattern is flushing periodically and clearing the persistence context to release processed managed entities:

```java
@Transactional
public void importOrders(List<OrderInput> inputs) {
    int batchSize = 50;

    for (int i = 0; i < inputs.size(); i++) {
        OrderInput input = inputs.get(i);
        Order order = new Order(input.customerId(), input.totalAmount());
        entityManager.persist(order);

        if ((i + 1) % batchSize == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

How it works:

- `flush()` emits SQL for pending changes in the context.
- `clear()` detaches every managed entity in the current context.
- After `clear()`, already-processed entities are no longer retained as managed entities in that persistence context.
- At the end of the loop, flush and clear the trailing partial batch.

`clear()` affects all managed entities in the context, not just those created inside the loop. If the context already holds other entities whose further edits must remain tracked, clearing will detach them too. Design unit-of-work boundaries accordingly.

### 8.1. Why Flush Before Clear?

If you clear before flushing, managed entities with pending changes become detached. Unsynchronized changes may never be sent to the DB. Therefore, in standard batching, the order is:

```java
entityManager.flush();
entityManager.clear();
```

After flush, SQL has been sent inside the current transaction; clear merely evicts entities from the context. The transaction still has not committed until transaction completion.

### 8.2. After Clear, Old Objects Are Detached

Do not assume cleared entities remain under dirty checking. If an entity must be updated later, reload or merge it per proper semantics. Lazy associations may become inaccessible once the context closes or no longer has a matching session; load needed data before detaching or use projections.

### 8.3. Choosing the Batch Window

There is no single fixed optimal batch size. You can begin testing values like 25, 50, or 100, then measure:

- Heap usage and GC pauses.
- Duration of each flush.
- Actual JDBC batch sizes.
- Round trips and SQL statement counts.
- Lock duration, transaction duration, and log generation.
- Throughput and p95/p99.

Too small increases flush calls and round trips. Too large bloats the persistence context, JDBC buffers, and transactions, potentially raising lock time and rollback cost. Tune for your driver, DBMS, row width, indexes, and concurrency.

## 9. Transaction Size Differs from Flush Batch Size

A critical distinction: calling `flush()` every 50 entities while keeping one single transaction open until the end of 100,000 entities does not commit every 50 records.

| Concept | What It Controls | Consequence |
|---|---|---|
| Flush batch/window | When SQL is synchronized and context optionally cleared | Caps managed entity count and breaks up flush work |
| JDBC batch size | How many compatible statements are grouped into one JDBC batch | Reduces JDBC round trips depending on driver/DB |
| Transaction chunk size | How many records or operations belong to one transaction | Controls atomicity, lock lifetime, rollback scope, and commit frequency |

For example, `flush/clear` every 50 rows inside one 100,000-row transaction still holds the transaction, locks, and undo/WAL retention open for the entire duration. If business rules permit chunked commits, split into multiple independent transactions. Note that this changes semantics: if chunk 7 fails, earlier chunks have already committed.

Never split transactions purely for speed when business logic requires all-or-nothing atomicity. Establish replayability, idempotency, progress checkpoints, and bad-record handling before adopting chunked commits.

## 10. Enabling JDBC Batching in Hibernate

Periodic flushing bounds the persistence context; JDBC batching groups identical-shape SQL statements into a batch to cut JVM–database round trips. The two mechanisms complement each other but are distinct.

In Hibernate, you can configure properties such as:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

Meaning:

- `hibernate.jdbc.batch_size`: Hibernate's target JDBC batch size.
- `hibernate.order_inserts`: reorders inserts so statements of the same type/entity can batch together.
- `hibernate.order_updates`: reorders updates to improve batching and potentially reduce deadlocks from inconsistent update ordering in suitable workloads.

These are Hibernate settings, not standard JPA properties. Verify exact property names and effects for your Hibernate version and driver.

### 10.1. Batching Only Works When Statements Are Compatible

JDBC batching typically groups statements sharing the exact same prepared statement shape. If every entity produces a slightly different SQL structure, entity types interleave constantly, or flushes occur between individual records, batches shrink or fail to form as expected.

The driver must also batch effectively. Some drivers rewrite batched inserts into multi-row inserts or optimize the wire protocol; others simply transmit multiple statements in their own way. Check SQL logs, driver metrics, or a datasource proxy to verify actual batching.

### 10.2. IDENTITY Generation Can Inhibit Insert Batching

In Hibernate, `GenerationType.IDENTITY` usually requires executing each INSERT immediately to retrieve the generated key, which can prevent effective insert batching for entities using that strategy. Sequence-based generation or pooled/hi-lo optimizers let the ORM allocate IDs ahead of time and batch inserts better, depending on DBMS and provider.

Do not change ID generation solely to enable batching. Evaluate database capabilities, schema, ID requirements, insert ordering, and migration impact. Verify with actual batch counts.

### 10.3. Batch Updates and Optimistic Locking

Entities with `@Version` use optimistic locking. When Hibernate batch-updates versioned entities, the driver/provider must report accurate affected row counts to detect optimistic lock failures. Support and settings for batching versioned data depend on Hibernate version and JDBC driver.

Verify batching does not suppress conflict detection. If a row was updated by another transaction, the application must still receive the optimistic locking failure and handle retries or conflict reporting per business rules.

## 11. Example: Batch Updating Managed Entities

Suppose you must update status across many orders. One approach loads each entity, mutates status, and flushes in windows:

```java
@Transactional
public void markOrdersAsReviewed(List<Long> orderIds) {
    int batchSize = 50;

    for (int i = 0; i < orderIds.size(); i++) {
        Order order = entityManager.find(Order.class, orderIds.get(i));
        if (order == null) {
            continue;
        }

        order.setReviewed(true);

        if ((i + 1) % batchSize == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

This illustrates context management, yet every `find()` can still issue a SELECT if the entity is not already cached in the context. When updating large volumes without needing per-entity lifecycle callbacks or dirty checking, bulk JPQL or JDBC batching may fit better.

When updating specific entities alongside associations, entity-level dirty checking remains valuable. Avoid N+1 SELECTs via batch loading or targeted queries; flush batching alone does not solve N+1.

## 12. Bulk JPQL/SQL vs. Entity Dirty Checking

Bulk updates/deletes operate directly on many database rows without loading each entity into the persistence context.

JPQL example:

```java
entityManager.flush();

int updated = entityManager.createQuery(
    "update Order o " +
    "set o.reviewed = true " +
    "where o.createdAt < :cutoff")
    .setParameter("cutoff", cutoff)
    .executeUpdate();

entityManager.clear();
```

Advantages:

- Avoids instantiating and retaining objects per row.
- Can update rows en masse with a single SQL statement.
- Cuts dirty checking and round trips when predicates fit.

Caveats:

- Bulk JPQL update/delete bypasses standard entity lifecycle callbacks.
- Does not update state of entities already managed in the persistence context; they become stale.
- Optimistic locking/version increments are not automatic as in entity-level updates; handle versions explicitly per requirements and provider semantics.
- Entity cascades and orphan removal do not apply the same way as entity-by-entity deletion.
- Native SQL can likewise leave the persistence context out of sync with the database.

Therefore, normally flush pending changes before bulk DML and clear/refresh affected entities afterward. Clear only after accounting for all other managed entities in the same context.

## 13. Reading Many Records Without Bloating the Persistence Context

When exporting reports or moving data, you rarely need to load every row as a managed entity.

Options:

- Use DTO projections selecting only required columns.
- Use pagination or keyset pagination to read in batches.
- Use read-only query hints or provider read-only modes when appropriate.
- Flush/clear periodically if managed entities are genuinely required.
- Use direct JDBC for ETL or bulk jobs needing explicit SQL control.
- With Hibernate, consider `StatelessSession` for suitable workloads.

`StatelessSession` is a Hibernate-specific API, not a standard JPA `EntityManager`. It does not maintain a standard persistence context, so it lacks first-level caching and dirty checking like regular `Session`; cascades, lifecycle events/interceptors, and relationship handling also differ or lack identical semantics. It works well for large imports/exports while placing more responsibility on application code.

## 14. Transaction Chunking and Error Handling

For massive datasets, a single transaction can hold locks too long, generate huge logs, make rollbacks slow, and block other transactions. Splitting into transaction chunks limits blast radius and resource hold duration per chunk.

Conceptual Spring example:

```java
for (List<OrderInput> chunk : chunks(inputs, 500)) {
    transactionTemplate.executeWithoutResult(status -> {
        importChunk(chunk);
    });
}
```

`importChunk()` can use `flush/clear` and JDBC batching inside each transaction. `TransactionTemplate` is a Spring example; exact transaction management depends on your framework.

Before committing per chunk, address:

- **Atomicity:** can business logic tolerate partially committed batches?
- **Idempotency:** will re-running a chunk create duplicates or double-deduct quantities?
- **Checkpoints:** how do you track which chunks finished?
- **Ordering:** do chunks depend on execution order?
- **Foreign keys:** might referenced records exist in a different chunk?
- **Retries:** can deadlocks, timeouts, or network errors retry safely?
- **Partial failures:** how are bad records logged and skipped or isolated?

Avoid starting nested transactions inside a loop while accidentally keeping a parent transaction open longer than intended. In Spring, propagation and proxy boundaries govern `@Transactional`; self-invocation may bypass proxies in proxy-based setups. Verify actual transaction boundaries via integration tests or logs.

## 15. Persistence Context, Cascades, and Entity Relationships

During batch processing, entity associations can grow managed object counts much faster than input record counts.

For instance, each `Order` has many `OrderItem`s, mapped with cascade persist:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
private List<OrderItem> items = new ArrayList<>();
```

Persisting an order also causes the ORM to manage cascaded items. If each order has 20 items, a batch of 100 orders puts roughly 2,100 entities into the persistence context—plus customer/product references and collection state.

Things to check:

- Does cascading match business lifecycles?
- Does it assemble larger object graphs than expected?
- Does `EAGER` pull in unwanted associations?
- Are large bidirectional collections retained in heap?
- When clearing, which parent/child objects become detached?
- Do you need references to entities after `flush/clear`?

Never enable broad cascades just to save a few lines of code. Cascades dictate how ORM operations propagate across associations and can make batches much larger and harder to control.

## 16. Flush, Constraints, and Database Errors

Some errors surface only when SQL reaches the DB, not necessarily at `persist()` or setter calls:

- Unique constraint violations.
- Foreign key violations.
- NOT NULL or CHECK constraint violations.
- Optimistic locking failures.
- Deadlocks or lock timeouts.
- Data truncation, type conversion, or driver errors.

Without explicit flushes, errors may fire during provider auto-flushes before a later query or at commit time. That sometimes points stack traces away from the line that constructed the invalid data.

Flushing at batch boundaries surfaces errors earlier and ties them to that group of records. However, after a SQL error inside a transaction, the database/provider may mark the transaction rollback-only or unusable. Never catch the exception and keep reusing the same transaction as if nothing happened; roll back and handle according to DB/framework transaction rules.

## 17. Measuring Persistence Context and Flush Performance

Never evaluate batching solely by total wall-clock duration. Separate JVM, ORM, JDBC, and database costs.

| Group | Metrics | Meaning |
|---|---|---|
| JVM | Heap used, allocation rate, GC counts/pauses | Do entities and snapshots inflate memory/GC? |
| Persistence context | Managed entity count, collections, flush duration | Is the context growing unboundedly or dirty checking getting heavy? |
| ORM | Entity insert/update/delete counts, flush count, query count | Is the ORM emitting excess SQL or unexpected flushes? |
| JDBC | Actual batch size, executeBatch count, round trips | Is batching genuinely active in the driver? |
| Database | TPS, statement latency, logical/physical reads, WAL/log bytes | Is the DB receiving fewer round trips and sustaining throughput? |
| Concurrency | Lock waits, deadlocks, transaction duration | Do large batches hold locks or block other transactions? |
| Correctness | Rows inserted/updated, constraint errors, version conflicts | Are results complete without lost updates? |

### 17.1. SQL Logging and Hibernate Statistics

In dev/test environments, enable SQL logging or Hibernate statistics to inspect statement counts, flushes, and entity operations. SQL logs alter performance and can leak sensitive bind parameters; never enable verbose logging in production without evaluating volume, security, and overhead.

Hibernate exposes `SessionFactory` statistics when configured. Illustrative example:

```java
Statistics statistics = sessionFactory.getStatistics();

long flushes = statistics.getFlushCount();
long inserts = statistics.getEntityInsertCount();
long updates = statistics.getEntityUpdateCount();
long deletes = statistics.getEntityDeleteCount();
long preparedStatements = statistics.getPrepareStatementCount();
```

APIs and counters vary by Hibernate version. Statistics accumulate from enablement or last reset; capture before/after snapshots over a measurement window and compute deltas. Do not compare cumulative totals from runs of different durations.

### 17.2. Using Java Flight Recorder and Heap Analysis

If heap or GC becomes the bottleneck, Java Flight Recorder (JFR) reveals allocations, GC pauses, lock contention, and thread activity. Heap dumps or profilers pinpoint which entities, snapshots, or collections retain memory.

Avoid taking heap dumps carelessly in production when heap is huge or pauses/disk pressure could disrupt traffic. Use staging or safe observability workflows with bounded load and clear scope.

## 18. Benchmarking Workflow for Batch Persistence

A controlled experiment can follow these steps:

1. **Define the dataset:** record count, entity size, association counts, insert/update ratio, and key distribution.
2. **Define correctness:** expected row counts, constraints, dependency order, optimistic locking, and retry semantics.
3. **Measure baseline:** no batch changes; record heap, GC, SQL count, flush time, DB TPS, and transaction duration.
4. **Enable JDBC batching:** pick an initial batch size, check the driver, and confirm `executeBatch` actually occurs.
5. **Add a flush/clear window:** bound managed entity count; measure memory and flush duration.
6. **Sweep batch sizes:** step sizes up/down one configuration change at a time.
7. **Evaluate transaction chunking:** if transactions are too long, test splitting transactions only when business rules allow.
8. **Inspect execution plans and DB metrics:** verify whether indexes, foreign keys, log flushes, locks, or I/O become bottlenecks.
9. **Verify post-write state:** flush, clear, re-read from DB or run reconciliation queries rather than trusting objects still in the first-level cache.
10. **Compare holistically:** throughput, p95/p99, heap, GC, round trips, lock duration, log volume, and correctness.

Hold database, schema, indexes, data, hardware, concurrency, and warm-up steady. Repeat enough runs to separate real gains from noise.

## 19. End-to-End Example: Importing 100,000 Rows

Suppose a service must import 100,000 `CustomerEvent` records. Each event has a customer reference and a few simple fields.

### 19.1. Keeping All Entities Managed

```java
@Transactional
public void importAll(List<CustomerEventInput> inputs) {
    for (CustomerEventInput input : inputs) {
        CustomerEvent event = new CustomerEvent();
        event.setCustomerId(input.customerId());
        event.setEventType(input.eventType());
        event.setOccurredAt(input.occurredAt());
        entityManager.persist(event);
    }
}
```

This is simple, yet the persistence context retains all 100,000 entities and snapshots until transaction end. The final flush creates a huge burst of work; heap and GC can spike.

### 19.2. Windowed Flush and Clear

```java
@Transactional
public void importAll(List<CustomerEventInput> inputs) {
    int batchSize = 100;

    for (int i = 0; i < inputs.size(); i++) {
        CustomerEventInput input = inputs.get(i);

        CustomerEvent event = new CustomerEvent();
        event.setCustomerId(input.customerId());
        event.setEventType(input.eventType());
        event.setOccurredAt(input.occurredAt());
        entityManager.persist(event);

        if ((i + 1) % batchSize == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

Pair with an appropriate Hibernate JDBC batch size, such as 50 or 100 as a benchmark starting point. Here `flush/clear` caps managed entities per window while still keeping one transaction for the whole import. If a 100,000-row transaction is too long, evaluate chunked commits as an explicit business decision.

### 19.3. Post-Import Verification

Do not verify merely with `inputs.size()` or the count of Java entity objects created. Query the database after flush/commit:

```sql
SELECT COUNT(*)
FROM customer_event
WHERE import_batch_id = :batch_id;
```

If a test runs in the same persistence context, call `clear()` before re-reading or use a fresh context so results are not served from the first-level cache. Reconcile row counts, unique keys, foreign keys, per-record failures, and business checksums/aggregates as needed.

## 20. Common Mistakes

- **Assuming `persist()` sends an INSERT immediately:** SQL normally fires at flush time depending on provider and flush mode.
- **Confusing flush with commit:** flush does not end the transaction or release all locks.
- **Holding hundreds of thousands of entities in one context:** heap, snapshots, and dirty checking can explode.
- **Flushing after every entity:** defeats batching and multiplies round trips.
- **Clearing before flushing:** pending changes may be detached before synchronization.
- **Assuming `clear()` removes only newly imported entities:** `clear()` detaches every managed entity in the context.
- **Thinking `flush/clear` splits transactions:** the transaction remains open until commit or rollback.
- **Setting batch size without checking the driver:** batches may not transmit as expected.
- **Using IDENTITY and expecting insert batching to always work:** Hibernate usually must insert immediately to obtain the ID.
- **Using `merge()` for every new entity:** merge copies state and returns another managed instance, adding unnecessary work.
- **Running bulk JPQL and keeping old entities:** the persistence context may hold stale state.
- **Splitting transactions without handling partial commits:** retries can duplicate records or double-apply updates.
- **Measuring only Java method time:** fails to separate flush, JDBC, DB execution, GC, and commit.
- **Verifying data through managed entities:** first-level cache can mask actual DB state after bulk SQL or mistimed clears.

## 21. Self-Check Exercises

### Exercise 1: Dirty Checking and Flush

A service calls `find()`, updates `order.setStatus(PAID)`, and returns without calling `merge()` or `update()`.

**Question:** when is the change sent to the DB?

**Answer hint:** if `order` remains managed in the persistence context, dirty checking detects the mutation and the provider synchronizes it on flush—typically before commit or at an auto-flush point. The setter itself does not necessarily emit SQL immediately.

### Exercise 2: Flush Without Commit

A transaction calls `persist()`, `flush()`, then throws an exception and rolls back.

**Question:** does the flushed row remain in the DB?

**Answer hint:** no; once transaction rollback succeeds, the transaction's changes are undone. Flush sends SQL inside the transaction without committing it.

### Exercise 3: Large Batch Causing OOM

An import of 500,000 entities keeps all of them in one persistence context, pushing heap to its limit.

**Question:** what changes should you test, and what distinction matters?

**Answer hint:** test JDBC batching combined with windowed `flush()`/`clear()` to cap managed entities. Distinguish batch windows from transaction chunks: flush/clear does not commit. If transactions grow too long, split transactions only when business logic permits partial commits and provides idempotency/checkpoints.

### Exercise 4: Clear Losing Changes

Code calls `persist(entity)` followed immediately by `clear()`, and at transaction end no INSERT appears as expected.

**Question:** where could the issue lie?

**Answer hint:** the entity was detached before its pending insert was flushed. In batches, call `flush()` before `clear()` to synchronize SQL within the transaction before clearing the context.

### Exercise 5: Enabling JDBC Batching Yet Still Seeing Many Round Trips

After setting `hibernate.jdbc.batch_size=50`, logs still show many individual INSERTs.

**Question:** what should you inspect?

**Answer hint:** check IDENTITY key generation, over-frequent flushes, interleaved SQL shapes, mapping/cascades, driver batching support, transaction boundaries, and actual runtime configuration loaded by the framework. Measure `executeBatch` and round trips rather than trusting the config property alone.

### Exercise 6: Bulk Update and Stale Persistence Context

An EntityManager loaded `Product` with `price = 100`. A JPQL bulk update then sets the DB price to 120. Code reading the same entity from the EntityManager still sees 100.

**Question:** why, and how should you handle it?

**Answer hint:** bulk DML does not synchronize objects already managed in the persistence context. Flush pending changes before the bulk operation if needed, then clear or refresh affected entities before reading again.

### Checklist for Processing Many Records with JPA/Hibernate

- [ ] Defined persistence context and transaction scope.
- [ ] Distinguished transient, managed, detached, and removed states.
- [ ] Understood `persist()` vs. `merge()` and used the managed instance returned by merge.
- [ ] Identified when dirty checking and flush execute.
- [ ] Did not confuse flush with commit or transaction chunks.
- [ ] Selected flush mode and verified auto-flush behavior.
- [ ] Called flush before clear so pending changes are not detached unsynchronized.
- [ ] Remembered `clear()` detaches every managed entity in the context.
- [ ] Tuned batch window using heap, GC, flush time, and JDBC batch metrics.
- [ ] Enabled JDBC batching and verified the driver actually batches.
- [ ] Checked ID generation strategy, cascades, and statement ordering.
- [ ] Accounted for bulk JPQL/native SQL and persistence context staleness.
- [ ] Decided whether to split transactions or preserve whole-batch atomicity.
- [ ] Designed idempotency, checkpoints, and retries for partial failures if committing in chunks.
- [ ] Measured JVM, ORM, JDBC, DB, locks, logs, and throughput.
- [ ] Re-read data from a fresh context/database to verify correctness.

The persistence context lets the ORM manage entity identity and mutations; dirty checking detects diffs to build SQL; flush synchronizes SQL inside the transaction, while commit completes the transaction durably. When handling large record volumes, bound managed entities with windowed flush/clear, configure and verify JDBC batching, and keep batch windows distinct from transaction chunks. Measure heap/GC, round trips, flush times, lock durations, and throughput—and re-read data from the database to confirm correctness before accepting an optimization.
