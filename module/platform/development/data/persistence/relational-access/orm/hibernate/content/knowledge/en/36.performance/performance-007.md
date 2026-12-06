# Optimizing Write Operations with Batching, Sequences, and Statement Ordering

A service importing 1,000 orders may call `persist()` 1,000 times. If Hibernate sends each INSERT separately, the application repeatedly pays the cost of preparing statements, binding parameters, sending network requests, and waiting for database responses. As record counts climb into the tens of thousands, this overhead can become a major bottleneck even when each individual SQL statement executes quickly.

Hibernate offers three mechanisms commonly combined to optimize write workloads:

- **JDBC batching** groups multiple INSERT/UPDATE/DELETE operations with the same SQL shape into a single batch execution.
- **Sequence allocation** pre-allocates identifiers so Hibernate can defer INSERTs and accumulate multiple write operations.
- **Statement ordering** orders write operations by entity type/identifier to increase batching opportunities and make lock acquisition order more consistent in certain workloads.

They complement each other yet solve different problems. Sequences make IDs known before INSERT; ordering forms compatible statement groups; JDBC batching reduces execute calls at the driver layer. **Enabling a single property does not guarantee the entire pipeline batches effectively.**

This lesson explains how to combine them in Hibernate ORM and Spring Data JPA, choose identifier strategies, design transactions and batch loops, understand JDBC driver limits, measure before/after, and identify cases where batching does not fit.

---

## 1. Why Can Multi-Row Write Operations Be Slow?

A simple loop:

```java
@Transactional
public void importOrders(List<OrderInput> inputs) {
    for (OrderInput input : inputs) {
        PurchaseOrder order = new PurchaseOrder(
            input.code(),
            input.total()
        );
        entityManager.persist(order);
    }
}
```

From Java's perspective, the loop simply calls `persist()` repeatedly. When Hibernate flushes, it must:

1. Track new entities in the persistence context.
2. Determine the SQL INSERT matching the mapping.
3. Obtain an identifier if the generator requires it.
4. Prepare the statement and bind parameters.
5. Send the statement or batch through the JDBC driver.
6. Database checks constraints, indexes, foreign keys, and writes data.
7. Driver returns update counts/generated values.
8. Hibernate updates managed entity state.

If every entity triggers a separate INSERT execution, the application incurs many round-trips.

### 1.1. Model Without Batching

Suppose 1,000 rows, with each INSERT execution averaging a 4 ms round-trip:

```text
1,000 executions × 4 ms = 4,000 ms
```

This is purely an example. Actual latency depends on network, driver, DB load, transaction, statement, and payload. Still, it shows how the overhead of many round-trips can dominate even when the database writes each row quickly.

### 1.2. Model With Batching

With batch size 50:

```text
1,000 logical INSERT operations
        |
        v
20 JDBC executeBatch() calls (ideal)
        |
        v
Driver / database
```

The driver may optimize the wire protocol or rewrite batches depending on DBMS and configuration. Do not assert that 20 batch calls always equal exactly 20 network packets; JDBC batching is an abstraction, while wire-level behavior depends on the driver.

### 1.3. Quantities That Must Be Distinguished

| Quantity | Example with 1,000 Entities |
|---|---:|
| Java persist calls | 1,000 |
| Logical INSERT operations | 1,000 |
| Prepared SQL shapes | Possibly 1 |
| PreparedStatement instances | Depends on Hibernate/driver |
| JDBC addBatch entries | Possibly 1,000 |
| JDBC executeBatch calls | Ideally ~20 if batch size is 50 |
| Database rows inserted | 1,000 |
| Network round-trips | Depends on driver/protocol |

A JDBC batch does not mean the database receives only one row, nor is it necessarily rewritten into a single SQL multi-values INSERT.

## 2. What Is JDBC Batching?

JDBC provides a batching API:

```java
PreparedStatement ps = connection.prepareStatement(
    "INSERT INTO purchase_orders (id, order_code) VALUES (?, ?)"
);

for (OrderInput input : inputs) {
    ps.setLong(1, input.id());
    ps.setString(2, input.code());
    ps.addBatch();
}

int[] counts = ps.executeBatch();
```

`addBatch()` calls add parameter sets to the batch. `executeBatch()` asks the driver to execute the accumulated operations.

Hibernate uses this mechanism when there are multiple compatible DML statements and batching is enabled.

### 2.1. Configuring Batch Size

Hibernate setting:

```properties
hibernate.jdbc.batch_size=50
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
```

A value of 50 means Hibernate tries to group up to about 50 compatible DML statements per batch before executing/flushing under lifecycle rules. This is not a guarantee that every batch always contains exactly 50 operations.

Batches may be smaller because:

- Flush occurs before reaching batch size.
- Different SQL shapes interleave.
- Identifier generation requires immediate INSERT.
- Statements require generated values in a non-batchable way.
- Entity/collection operations have differing ordering/dependencies.
- The transaction ends or persistence context flushes.
- The driver/provider does not support or use batching for that statement.

### 2.2. Batch Size Equal to 0

`hibernate.jdbc.batch_size=0` typically disables JDBC batching. Do not accidentally leave production at 0 if workloads require bulk writes, yet do not set a huge number without benchmarking either.

### 2.3. Batch Size Is Not the Row Count of One Multi-Values SQL

A JDBC batch may hold 50 executions of the same prepared statement:

```sql
INSERT INTO purchase_orders (id, order_code)
VALUES (?, ?)
```

The driver can transmit the batch using an optimized protocol. Some drivers offer options to rewrite INSERT batches into multi-values SQL, which is driver-specific behavior.

Consequently, when inspecting SQL logs, you may see a single SQL template repeated without clearly seeing batch boundaries. Use JDBC instrumentation/driver metrics when you need to observe `executeBatch()` counts.

### 2.4. Batch Fetching Is a Different Mechanism

`hibernate.jdbc.batch_size` controls DML batching (INSERT/UPDATE/DELETE).

The settings:

```properties
hibernate.default_batch_fetch_size=32
```

and annotation:

```java
@BatchSize(size = 32)
```

relate to batch fetching when reading lazy entities/collections. They are not JDBC write batching.

## 3. Configuring Hibernate Batching in Spring Boot

An illustrative configuration:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
spring.jpa.properties.hibernate.jdbc.batch_versioned_data=true
```

Meaning:

| Property | Effect |
|---|---|
| `hibernate.jdbc.batch_size` | Maximum DML operations Hibernate attempts to group into a batch |
| `hibernate.order_inserts` | Orders INSERT actions to group compatible SQL shapes/entity types |
| `hibernate.order_updates` | Orders UPDATE actions to increase batching opportunities and reduce certain deadlocks |
| `hibernate.jdbc.batch_versioned_data` | Enables batching versioned DML when the driver returns reliable update counts |

This is a starting point for benchmarking, not an optimal preset for every database.

### 3.1. Equivalent YAML

```yaml
spring:
  jpa:
    properties:
      hibernate:
        jdbc:
          batch_size: 50
          batch_versioned_data: true
        order_inserts: true
        order_updates: true
```

### 3.2. Do Not Confuse with Spring Data `saveAll`

```java
repository.saveAll(orders);
```

`saveAll()` does not mean Spring Data emits a single multi-row SQL INSERT. In standard JPA implementations, it iterates over entities and calls the corresponding save/persist/merge operation. Hibernate is the layer that groups DML into JDBC batches on flush.

`saveAllAndFlush()` triggers a flush after `saveAll`; it likewise does not turn multiple inserts into one multi-values SQL statement. Proper Hibernate batching config and a suitable generator are still required.

### 3.3. `saveAll` Does Not Chunk Automatically

If a list contains 500,000 entities, `saveAll` can retain many objects in the persistence context and cause memory pressure. Use a service loop in chunks, `flush()/clear()`, or Spring Batch chunk-oriented processing.

## 4. Why Do Sequences Help INSERT Batching?

A key detail is that Hibernate needs to know an entity's ID before writing or before completing persistence operations.

### 4.1. Sequence Generator

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_seq_gen"
    )
    @SequenceGenerator(
        name = "purchase_order_seq_gen",
        sequenceName = "purchase_order_seq",
        allocationSize = 50
    )
    private Long id;

    private String orderCode;
}
```

A sequence is a database object that generates identifiers. With an appropriate sequence optimizer, Hibernate can fetch a single value representing a range of IDs and then assign IDs in memory to multiple entities before INSERT.

Because Hibernate knows the IDs upfront, it can defer INSERTs and group multiple rows into batches.

### 4.2. Sequence DDL and Allocation Size

An illustrative PostgreSQL migration for a pooled strategy with matching increment:

```sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1
    INCREMENT BY 50;
```

Mapping:

```java
@SequenceGenerator(
    name = "purchase_order_seq_gen",
    sequenceName = "purchase_order_seq",
    allocationSize = 50
)
```

The physical sequence increment and optimizer must be compatible. Exact semantics of `pooled` and `pooled-lo` differ in how sequence values are interpreted, and Hibernate selects optimizers based on mapping/configuration/version.

**Do not copy `INCREMENT BY 50` DDL to every generator without checking the optimizer and schema validation.** Read Hibernate startup logs and the sequence mismatch strategy of your release.

### 4.3. Allocation Size Is Not Batch Size

| Setting | Purpose |
|---|---|
| `@SequenceGenerator(allocationSize = 50)` | Pre-allocates identifier values |
| `hibernate.jdbc.batch_size=50` | Groups JDBC DML operations |
| `hibernate.order_inserts=true` | Orders INSERT actions |
| `hibernate.default_batch_fetch_size=50` | Groups lazy SELECT fetching |

Using the same number 50 is just a convenient comparison choice, not a requirement that these settings be equal.

### 4.4. Sequence Allocation Reduces Sequence Round-Trips

If every ID required a separate `nextval` call, 1,000 entities could generate many sequence calls. With `allocationSize = 50`, Hibernate can fetch one sequence value for a block and assign IDs in the JVM.

This reduces sequence access overhead and allows INSERTs to be batched. On JVM restart or transaction rollback, some pre-allocated IDs may go unused; **sequence gaps are normal**.

### 4.5. Sequence IDs Are Not Contiguous

Do not use primary-key sequences as invoice or document numbers that require strict continuity:

- Transaction rollbacks do not return sequence values.
- Pooled allocation can discard unused IDs when a process stops.
- Multiple application instances allocate different blocks.
- Sequence caches and failovers can create gaps.

If the domain requires sequential numbering, design a dedicated allocator with explicit locking/transaction policies, independent of the PK.

## 5. IDENTITY Usually Restricts INSERT Batching

Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

With identity/autoincrement, the database assigns the ID when the INSERT executes. Hibernate usually must run the INSERT immediately to retrieve the generated key, so it cannot defer all inserts the way sequence pre-allocation allows.

In Hibernate, using `IDENTITY` typically **disables JDBC insert batching for that entity**. This is an important performance difference for bulk writes.

### 5.1. Comparing Identifier Strategies

| Strategy | ID Known Before INSERT? | JDBC Insert Batching Opportunity |
|---|---|---|
| SEQUENCE + pooled optimizer | Yes | Good |
| UUID generated in application/provider | Yes | Good |
| IDENTITY/AUTO_INCREMENT | Usually no | Restricted/standard insert batching disabled |
| TABLE generator | Possible | Yes, though carries generator contention cost |
| Assigned ID | Yes | Yes if IDs are assigned safely |

### 5.2. UUIDs Can Support Batching

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
```

If UUIDs are generated in the application/provider before INSERT, Hibernate knows identifiers early and can batch inserts. However, UUID storage/index size and locality differ from `BIGINT` sequences; weigh DBMS and workload characteristics.

### 5.3. TABLE Generator

A `TABLE` generator stores counters in a table and updates/locks rows to allocate IDs. It can be more portable than sequences in some environments, yet contention on the generator table can become a bottleneck under multiple concurrent writers.

### 5.4. AUTO Is Not a Fixed Performance Strategy

`GenerationType.AUTO` leaves the choice to the provider. The actual strategy depends on Dialect, Hibernate version, and DB capabilities. When optimizing bulk writes, verify the actual generator in mappings/runtime logs rather than inferring from `AUTO`.

## 6. Sequence Optimizers and Multiple Application Instances

In a system with multiple replicas:

```text
Instance A fetches ID block: 1..50
Instance B fetches ID block: 51..100
Instance A fetches next block: 101..150
```

Blocks are allocated via the database sequence so they do not collide when configured properly.

### 6.1. Pooled and Pooled-Lo

Hibernate offers optimizers such as:

- `none`: does not pool identifiers.
- `pooled`: uses sequence values and allocation blocks per optimizer semantics.
- `pooled-lo`: interprets the low boundary of the block per its strategy.

The optimizer is chosen from mapping/configuration and allocation size. Do not assume looking at `allocationSize` alone tells you how every sequence value is used.

### 6.2. Sequence Increment Mismatch

If the database sequence has `INCREMENT BY 1` while the mapping/optimizer expects an increment of 50, Hibernate may report a mismatch or apply the configured mismatch strategy.

Check:

1. Actual sequence name.
2. Physical increment/start/current value.
3. `allocationSize` in the mapping.
4. Optimizer selected by Hibernate.
5. `hibernate.id.sequence.increment_size_mismatch_strategy` if supported by your release.
6. Whether multiple application versions are writing concurrently.

Do not disable validation just to make the app boot without understanding the consequences.

### 6.3. When Changing `allocationSize`

Changing `allocationSize` from 1 to 50 changes generator behavior. Before deploying:

- Check the existing sequence and increment.
- Check co-existing application versions.
- Avoid one version expecting increment 1 while another expects 50.
- Choose a safe migration/rollout plan.
- Verify uniqueness under concurrency.
- Accept gaps.

## 7. INSERT Ordering: `order_inserts`

Hibernate can order insert actions to group statements with the same SQL shape.

Enable:

```properties
hibernate.order_inserts=true
```

Suppose a transaction creates:

```text
Order A
OrderLine A1
Order B
Customer C
OrderLine B1
Customer D
```

When operations are ordered appropriately by entity/table, Hibernate can group inserts by SQL shape:

```text
INSERT Customer ...
INSERT Customer ...
INSERT Order ...
INSERT Order ...
INSERT OrderLine ...
INSERT OrderLine ...
```

This increases opportunities to group same-type statements into JDBC batches.

### 7.1. Why Is Grouping Useful?

A batch usually requires the same SQL statement template. If INSERTs into tables A and B alternate:

```text
INSERT A
INSERT B
INSERT A
INSERT B
```

Hibernate cannot place all of them into one batch using a single statement template. Ordering can turn them into:

```text
INSERT A
INSERT A
INSERT B
INSERT B
```

forming larger batches.

### 7.2. Ordering Does Not Alter Dependency Graphs

If `OrderLine` has an FK to `Order`, the database requires `Order` to exist before inserting lines (barring appropriate deferred FKs). Hibernate's action queue must respect persistence model dependencies.

`hibernate.order_inserts` is not a command to “sort by table name and ignore FKs”. It optimizes ordering within action dependencies and SQL semantics.

### 7.3. Ordering Has Overhead

Hibernate must organize/sort actions, typically by entity type and identifier. For small transactions, ordering may yield no clear benefit while adding CPU overhead.

Benchmark with realistic workloads; do not enable every ordering setting just assuming “more inserts are always faster”.

### 7.4. Does Not Guarantee Business Order

If the application needs a specific business ordering, do not rely on Hibernate's internal INSERT order. Database rows have no inherent natural order; only `ORDER BY` guarantees read order.

## 8. UPDATE Ordering: `order_updates`

Enable:

```properties
hibernate.order_updates=true
```

Suppose a transaction updates 100 orders and 100 customers interleaved. Ordering actions by entity type/identifier can:

- Group UPDATEs with the same SQL shape into batches.
- Reduce switching between statement templates.
- Reduce the likelihood of transactions locking rows in conflicting orders, thereby lowering deadlock risk in certain workloads.

### 8.1. Example with Two Transactions

Without ordering:

```text
Transaction A: UPDATE Order#1 -> Order#2
Transaction B: UPDATE Order#2 -> Order#1
```

If each transaction locks the first row and waits for the second, a deadlock can occur.

If every transaction updates in a consistent ID order:

```text
Transaction A: Order#1 -> Order#2
Transaction B: Order#1 -> Order#2
```

deadlocks caused by lock-order inversion can be reduced.

This is illustrative; database lock behavior and business transaction structure determine real outcomes. `order_updates` does not guarantee eliminating all deadlocks, especially when transactions touch multiple tables or logic outside Hibernate.

### 8.2. Ordering Does Not Replace Optimistic Locking

Entity with:

```java
@Version
private long version;
```

Hibernate uses the version column to detect lost updates. Batching and ordering do not bypass optimistic locking checks. If a batch updates a row with a version mismatch, driver update-count/exception semantics must be handled properly.

## 9. Batching UPDATEs with `@Version`

Example:

```java
@Entity
public class InventoryItem {
    @Id
    private Long id;

    @Version
    private long version;

    private int quantity;
}
```

Each UPDATE looks similar to:

```sql
UPDATE inventory_item
SET quantity = ?, version = ?
WHERE id = ? AND version = ?;
```

Hibernate needs update counts to detect whether a row was concurrently modified. The JDBC driver must return reliable update counts for batches.

### 9.1. `hibernate.jdbc.batch_versioned_data`

```properties
hibernate.jdbc.batch_versioned_data=true
```

This setting enables batching DML operations on versioned data when the driver returns accurate update counts. In many modern Hibernate releases, the default is `true`; verify against your exact version/driver.

If a driver returns unreliable batch counts, Hibernate may fail to detect optimistic locking failures accurately. In that case, consider disabling the setting and testing behavior against your actual driver/DB.

### 9.2. Batch Failures and Optimistic Locks

If a batch has multiple updates and one row's version mismatches, the driver may report a `BatchUpdateException` or an unexpected update count. Hibernate translates this into the corresponding exception depending on the case.

The transaction may need to roll back entirely. Do not continue committing partial state just because some batch entries succeeded at the JDBC level.

### 9.3. Test Version Conflicts

Run two transactions reading the same `InventoryItem` version, each updating it, and committing concurrently. Verify one transaction hits a conflict as expected. Repeat with batching enabled to confirm driver update counts work accurately.

## 10. SQL Shape: A Key Requirement for Effective Batching

Batching works efficiently when DML statements share **the same SQL structure**.

For example:

```sql
INSERT INTO customers (id, name, email)
VALUES (?, ?, ?);
```

repeated multiple times can batch under the same PreparedStatement shape.

However:

```sql
INSERT INTO customers (id, name)
VALUES (?, ?);

INSERT INTO customers (id, name, email)
VALUES (?, ?, ?);
```

are two different SQL shapes, so they cannot share a single JDBC batch statement.

### 10.1. `@DynamicInsert` Can Cause Batch Fragmentation

```java
@Entity
@DynamicInsert
public class Customer {
    @Id
    private Long id;

    private String name;
    private String email;
    private String phone;
}
```

`@DynamicInsert` generates INSERTs containing only non-null columns. If entities have varying null patterns, Hibernate may emit multiple SQL shapes:

```text
INSERT (id, name)
INSERT (id, name, email)
INSERT (id, name, phone)
INSERT (id, name, email, phone)
```

This shrinks or fragments batches.

`@DynamicInsert` is not forbidden; it may be needed for database defaults to trigger. Weigh SQL shape stability against default/insert semantics.

### 10.2. `@DynamicUpdate` Is Similar

`@DynamicUpdate` updates only modified columns. It can reduce written column data yet produces varying UPDATE shapes depending on changed fields, reducing batch-grouping opportunities.

Choose by workload: if most updates share the same shape, static UPDATEs batch better; if updates are sparse and highly varied, dynamic SQL may save write overhead while batch fragmentation should be measured.

### 10.3. Secondary Tables and Inheritance

An entity mapped across multiple physical tables (secondary tables/joined inheritance) may require multiple SQL statements for a single logical entity operation. Batching can still occur per statement shape, though one entity does not always correspond to one DML statement.

Count SQL at the JDBC layer to observe reality.

## 11. Flushing and the Persistence Context in Large Writes

The JPA persistence context retains managed entities for its identity map and dirty checking. Importing 100,000 entities in one transaction without chunked flush/clear can substantially inflate memory and dirty-checking cost.

Example:

```java
@Transactional
public void importOrders(List<OrderInput> inputs) {
    int flushInterval = 50;

    for (int i = 0; i < inputs.size(); i++) {
        PurchaseOrder order = map(inputs.get(i));
        entityManager.persist(order);

        if ((i + 1) % flushInterval == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

### 11.1. What Does `flush()` Do?

`flush()` synchronizes pending changes in the persistence context to the database. It can emit INSERT/UPDATE/DELETEs and execute pending JDBC batches.

**Flush does not commit the transaction.** The transaction can still roll back after a flush. Flush only pushes SQL to the DB inside the current transaction.

### 11.2. What Does `clear()` Do?

`clear()` detaches all managed entities in the persistence context. It reduces memory usage and dirty-checking overhead in large imports.

After `clear()`:

- Old entity references are no longer managed.
- Unloaded lazy associations can no longer be initialized once the Session closes/context changes.
- Unflushed changes are no longer managed normally.
- Code must not keep mutating old objects expecting Hibernate to dirty-check them.

Therefore, flush before clear so pending changes are not lost.

### 11.3. Choosing Chunk Size

Chunk/flush intervals might be 25, 50, 100, or larger depending on:

- JDBC batch size.
- Memory budget.
- Entity graph/cascades.
- DB latency/lock duration.
- Transaction timeouts.
- Retry/failure granularity.
- Driver packet limits.

The flush interval does not always have to equal JDBC batch size. A single flush can execute multiple batches; chunk size bounds managed entities in context, while batch size bounds DML group size.

### 11.4. One Transaction or Multiple Transactions?

The example above still uses **one large transaction** despite multiple flush/clear cycles. For a 1-million-row import, one large transaction can hold locks/logs/undo resources for a long time and make rollbacks costly.

You can split into per-chunk transactions, though then:

- Earlier chunks may commit before a later chunk fails.
- Idempotency/checkpoints/retries are required.
- The file import is no longer atomic as a whole.
- Audit/revision behavior may produce one revision per transaction rather than one shared revision.
- Unique constraints/business invariants must be designed across chunks.

Do not split transactions merely to “go faster” while ignoring business semantics.

## 12. Be Careful with Cascades and Parent-Child Relationships

Example:

```java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "order_seq")
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();
}
```

Persisting an order can cascade-persist its lines. When orders and lines are created in bulk:

- Hibernate must generate parent/child actions.
- FK dependencies require inserting orders before lines.
- Sequences supply IDs upfront without removing FK dependencies.
- `order_inserts` can group within dependency limits.
- Multiple collections/join tables can add extra DML.

### 12.1. Keep Both Sides of Bidirectional Associations Synchronized

For bidirectional relationships, helpers should keep both sides synced:

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.setOrder(this);
}
```

If you only add to the inverse collection without setting the owning side, the FK may not be written as expected.

### 12.2. Multiple Entity Types in the Same Transaction

Hibernate orders the action queue to respect FK dependencies and group compatible SQL. Do not guess statement order purely from the Java `persist()` call order.

If business logic depends on side effects from DB triggers, generated columns, or external observers, understand actual flush/ordering semantics and test thoroughly.

## 13. Batching with Spring Data JPA

Repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

Service:

```java
@Transactional
public void importOrders(List<PurchaseOrder> orders) {
    repository.saveAll(orders);
}
```

`saveAll()` generally calls save for each entity and returns an iterable/list. Hibernate batching happens at flush time if:

- JDBC batch size > 0.
- ID strategy permits batching.
- SQL shapes are compatible.
- Transaction/session is active.
- Driver supports appropriate batching.

### 13.1. `saveAllAndFlush`

`saveAllAndFlush()` saves the iterable and flushes the persistence context. It does not automatically clear, nor does it turn the operation into a single SQL statement.

If bounding memory is a goal, manage the EntityManager explicitly.

### 13.2. Persist or Merge?

Spring Data JPA `save()` determines whether an entity is new or existing via its strategy (e.g., version/id detection or `Persistable`) and calls `persist` or `merge` accordingly.

`merge` can incur extra reads/state copying and returns a different managed instance from the input object. For bulk imports of new entities, ensure Spring Data recognizes entities as new to avoid unnecessary merge paths.

### 13.3. Entity State After Clear

Do not continue using old objects after `clear()` as if they were still managed. If a chunk processor needs to update them again, reload or instantiate entities by ID/business key inside a fresh transaction.

## 14. Bulk HQL UPDATE/DELETE Differs from JDBC Batching

A JDBC batch groups multiple DML statements sharing the same SQL shape. Bulk HQL is a single set-based statement affecting multiple rows.

Bulk HQL example:

```java
int affected = entityManager.createQuery(
    """
    update PurchaseOrder o
    set o.status = :newStatus
    where o.status = :oldStatus
    """
)
.setParameter("newStatus", OrderStatus.ARCHIVED)
.setParameter("oldStatus", OrderStatus.DONE)
.executeUpdate();
```

This is a single set-based DML statement, not 1,000 managed entity updates batched via JDBC.

### 14.1. Bulk HQL Is Usually Faster When Applying the Same Rule

The database processes the set-based operation without hydrating each entity. However, it skips per-entity lifecycle/dirty checking, introduces persistence-context stale-state caveats, and can bypass Envers/listeners/cascades.

### 14.2. Clear/Synchronize After Bulk DML

If the persistence context holds previously loaded `InventoryItem`s, a bulk UPDATE may not update those managed Java objects. Flush beforehand and clear/refresh afterward per transaction semantics, or use appropriate query API synchronization.

Do not use bulk DML when per-entity callbacks/validation/auditing are needed unless an equivalent mechanism is designed.

### 14.3. Entity-Based Batch Updates Preserve Different Lifecycle Semantics

Iterating over managed entities and mutating fields lets Hibernate perform dirty checking, version checks, and emit batchable DML. Bulk DML cuts ORM overhead yet has different semantics. Choose based on domain requirements, not speed alone.

## 15. Statement Ordering and Deadlocks

Two transactions modifying multiple rows can deadlock if lock acquisition order differs.

Example:

```text
Transaction A:
  UPDATE account #10
  UPDATE account #20

Transaction B:
  UPDATE account #20
  UPDATE account #10
```

One transaction holds lock #10 waiting for #20; the other holds #20 waiting for #10.

If operations are ordered consistently:

```text
Transaction A:
  UPDATE account #10
  UPDATE account #20

Transaction B:
  UPDATE account #10
  UPDATE account #20
```

deadlocks due to inverted lock order can be reduced.

### 15.1. `order_updates`

`hibernate.order_updates=true` lets Hibernate order update actions by entity type/identifier according to its strategy. This both increases batching opportunities and can improve lock ordering.

### 15.2. Does Not Eliminate Every Deadlock

Deadlocks can still arise from:

- FK checks and indexes.
- Triggers updating other tables.
- Transactions using native SQL in different orders.
- Multiple tables/lock modes.
- Concurrent DDL.
- DBMS-specific lock escalation.

The application must still handle deadlock exceptions and retry transactions with appropriate idempotency/backoff.

### 15.3. Retry at the Transaction Boundary

When the DB reports a deadlock/serialization failure, the current transaction usually cannot continue as if nothing happened. Retries should re-run the entire transactional operation via a proxy/new transaction, rather than catching the exception and continuing inside a rollback-only transaction.

## 16. Flushing and Batch Boundaries

Hibernate flushes automatically when state must be synchronized, typically:

- Before transaction commit.
- Before certain queries per flush mode/overlap rules.
- When the application calls `flush()`.
- On relevant lifecycle/transaction events.

### 16.1. Premature Flushes Shrink Batches

Example:

```java
for (PurchaseOrder order : orders) {
    entityManager.persist(order);
    entityManager.flush();
}
```

Every flush can push pending actions to the DB before the batch fills, defeating batching.

### 16.2. Queries Mid-Import Loop

If code executes queries between `persist` calls, Hibernate may auto-flush before the query so the query sees current state per semantics. This fragments batches into small groups.

Avoid interleaving bulk `persist` calls with unnecessary queries. If lookups are needed, preload/build reference maps upfront or batch lookups appropriately.

### 16.3. FlushMode COMMIT Is Not a Cure-All to Suppress Flushes

Changing flush mode affects query visibility/semantics and can cause code to read stale state or behave subtly differently. Do not switch to `FlushMode.COMMIT` just to increase batch size without understanding JPA/Hibernate flush contracts.

## 17. Bulk Inserts: Choosing the Right Strategy

| Approach | Advantages | Limitations |
|---|---|---|
| `EntityManager.persist` + JDBC batch | Preserves ORM lifecycle/cascades/dirty checking | Entity hydration/state overhead |
| Spring Data `saveAll` + batch config | Convenient repository API | Does not chunk/clear automatically; generator matters |
| HQL bulk DML | Set-based, minimal hydration | Bypasses per-entity lifecycle |
| Hibernate `StatelessSession` | Low persistence-context overhead | No normal L1/dirty-checking/cascade semantics |
| Native multi-values INSERT | DB/driver optimized, can be fast | DB-specific SQL, manual mapping/lifecycle |
| Database bulk loader/`COPY` | Very fast for huge data imports | Requires separate mapping/validation/staging workflow |

### 17.1. `StatelessSession`

Hibernate `StatelessSession` provides a lighter-state API than standard `Session`. It lacks a persistence context/first-level cache and does not provide the same cascade/automatic dirty-checking semantics as a standard `Session`.

It can fit large ETL/import tasks when the application explicitly manages entity state and relationships. Do not swap a standard `Session` for `StatelessSession` without checking listeners, interceptors, cascades, optimistic locking, and audit behavior in your release.

### 17.2. Native SQL Multi-Values

```sql
INSERT INTO inventory (id, sku, quantity)
VALUES
    (1, 'A', 10),
    (2, 'B', 20),
    (3, 'C', 30);
```

Can be effective for bulk loads, though you must handle:

- IDs and sequence state.
- FK/unique/check constraints.
- Default/generated columns.
- Audit/outbox behavior.
- Persistence context/cache invalidation.
- DBMS-specific limits and parameter counts.
- Transaction/retry semantics.

After native DML, clear/refresh the persistence context and evict caches when necessary.

## 18. Batch Size: Choose by Benchmark, Not Guesswork

Small batch sizes:

- Less memory/driver buffering.
- More `executeBatch` calls.
- May not amortize round-trip overhead well.

Large batch sizes:

- Fewer batch executions.
- Larger parameter buffers/memory.
- Can hit driver/database packet/parameter limits.
- Can lengthen transaction/lock duration.
- Can widen the impact of a batch failure.

Testing progression:

```text
hibernate.jdbc.batch_size = 10
hibernate.jdbc.batch_size = 25
hibernate.jdbc.batch_size = 50
hibernate.jdbc.batch_size = 100
```

Keep dataset, DB resources, driver, and concurrency identical; measure throughput, p95/p99, rows/second, `executeBatch` counts, heap/GC, and transaction duration.

### 18.1. Do Not Increase Batch Size to Cure Pool Saturation

Batching reduces round-trips per transaction, yet overly large batches can lengthen transactions/locks and consume more buffers. Pool saturation requires analyzing connection usage and concurrency.

### 18.2. Do Not Batch Unboundedly Inside One Transaction

For very large imports, split into chunks/transactions per semantics. A long-running transaction can bloat logs/WAL/undo, hold locks, and make rollbacks expensive.

## 19. Spring Boot Example: Sequence, Batching, and Flush/Clear

Entity:

```java
@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "inventory_seq_gen"
    )
    @SequenceGenerator(
        name = "inventory_seq_gen",
        sequenceName = "inventory_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, length = 80)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected InventoryItem() {}

    public InventoryItem(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }
}
```

Illustrative PostgreSQL migration:

```sql
CREATE SEQUENCE inventory_seq
    START WITH 1
    INCREMENT BY 50;

CREATE TABLE inventory_items (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL
);
```

Properties:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
spring.jpa.properties.hibernate.jdbc.batch_versioned_data=true
```

Chunked persistence service:

```java
@Service
public class InventoryImportService {

    private final EntityManager entityManager;

    public InventoryImportService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public void importItems(List<InventoryInput> inputs) {
        int flushInterval = 50;

        for (int i = 0; i < inputs.size(); i++) {
            InventoryInput input = inputs.get(i);

            entityManager.persist(
                new InventoryItem(input.sku(), input.quantity())
            );

            if ((i + 1) % flushInterval == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        entityManager.flush();
        entityManager.clear();
    }
}
```

This uses a single transaction with multiple flush/clear intervals. If per-chunk transactions are needed, invoke each chunk through a transactional bean/proxy call or use Spring Batch chunk processing; do not just put `REQUIRES_NEW` on a self-invoked method inside the same bean.

### 19.1. Expected Mechanical Outcome

With 1,000 entities, batch size 50, and a stable SQL shape:

- Hibernate allocates IDs via sequence blocks.
- Entity INSERT actions accumulate.
- Hibernate groups same-shape INSERTs.
- Roughly 20 JDBC batch executions occur in an ideal run.
- Flush/clear bounds managed entity counts.
- Transaction commit durably writes all rows if no errors occur.

Actual batch counts depend on action ordering, FK dependencies, driver, flush timing, sequence optimizer, and mapping. Measure actual behavior rather than asserting fixed numbers in production.

## 20. INSERT/UPDATE Ordering and Complex Dependencies

A transaction involving:

```text
Tenant
Customer
PurchaseOrder
OrderLine
Payment
PaymentEvent
```

has FK dependencies requiring ordering:

```text
Tenant -> Customer -> PurchaseOrder -> OrderLine
                         |
                         +-> Payment -> PaymentEvent
```

Hibernate's action queue organizes insert/update/delete actions to satisfy mapping dependencies. `order_inserts` optimizes grouping within those constraints.

### 20.1. Circular Foreign Keys

If two rows reference each other via non-nullable FKs, insert ordering cannot resolve the cycle alone. Options include:

- Nullable FK + subsequent update.
- Database deferrable constraints if supported by the DBMS.
- Adjusting the domain/schema design.
- An insert phase followed by an update phase.

Do not expect `order_inserts` to solve circular constraints automatically.

### 20.2. Database Triggers

Triggers can update other tables after INSERT/UPDATE. Hibernate does not know about side effects omitted from mappings. Batching may still work, yet trigger behavior, generated values, and locking must be tested.

### 20.3. Delete Ordering

Deleting a parent before its child can violate FKs. Hibernate's action ordering/cascades must align with mappings and DB constraints. Bulk DML/native SQL must manage dependencies manually.

## 21. Generated Columns, Defaults, and Returned Values

An entity with a database-generated field:

```java
@ColumnDefault("CURRENT_TIMESTAMP")
private Instant createdAt;
```

DDL defaults run only when the column is omitted from the INSERT per database semantics. If Hibernate sends `NULL`, the default may not trigger. `@DynamicInsert` or generated-property mappings can change SQL shapes and batching opportunities.

### 21.1. Generated Keys Can Affect Batching

Certain insert strategies require retrieving generated keys after every INSERT. `IDENTITY` is the classic example that restricts batching. DBMSs/drivers differ in returning/batched generated value capabilities; test with your actual Dialect/driver.

### 21.2. `@ColumnDefault` Does Not Populate Java Fields Automatically

DDL defaults only define database behavior when a column is omitted from INSERT. Hibernate does not necessarily re-read the default value back into the entity right after `persist`. Map generated values appropriately or refresh/re-read when needed.

## 22. Batching and Audit Listeners/Envers

If entities use `@Audited` (Hibernate Envers), normal Hibernate lifecycle operations can be audited. JDBC batching does not mean auditing is skipped; Envers hooks into ORM events and revision handling.

However:

- Bulk HQL UPDATE/DELETE can bypass per-entity lifecycle/auditing.
- Native SQL/direct JDBC writes do not go through Envers automatically.
- One batched transaction can group multiple audited entity changes into a single revision.
- Splitting an import into multiple transactions can generate multiple revisions.
- Custom listeners/validation can add overhead.

If auditing is required, benchmark with Envers enabled and test rollback/commit semantics. Do not switch to native bulk paths and forget audit contracts.

## 23. Batch Failures, Rollbacks, and Retries

A batch can fail partially at the JDBC level. The driver may return update counts for some operations before throwing an exception, or mark entries as `SUCCESS_NO_INFO`/`EXECUTE_FAILED`.

### 23.1. Transaction Rollback

In an atomic transaction, when a batch failure rolls back the transaction, database changes executed in the transaction roll back per DB semantics. External side effects (emails, sent messages) do not automatically roll back.

Use the outbox pattern or after-commit hooks for side effects requiring consistency.

### 23.2. Retry the Entire Unit of Work

When hitting a deadlock/serialization failure:

1. The current transaction may already be rollback-only/aborted.
2. Do not continue reusing the same persistence context normally.
3. Retry inside a fresh transaction.
4. Ensure operations are idempotent.
5. Cap retries and use backoff/jitter.
6. Do not retry constraint violations or business validation failures as if they were transient.

### 23.3. Batch Size Affects Failure Scope

A large batch can cause multiple operations in a single execute call to fail when one entry fails, though the transaction boundary still governs commit/rollback. If pinpointing the exact failing row is required, driver update counts and error details must be handled carefully.

## 24. Measuring Batching Effectiveness

Do not rely on “enabling config felt faster”. Measure:

- Number of JDBC `executeUpdate`/`executeBatch` calls.
- Batch size distribution.
- Number of prepared statement shapes.
- Rows inserted/updated/deleted.
- Database time/CPU/IO.
- Connection acquisition and usage time.
- Transaction duration.
- Heap usage and GC.
- Error/rollback/deadlock rate.
- Throughput (rows/second) and p95/p99.

### 24.1. Hibernate Statistics

Enable:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Observe:

```java
Statistics stats = entityManagerFactory
    .unwrap(SessionFactory.class)
    .getStatistics();

long prepared =
    stats.getPrepareStatementCount();

long inserts =
    stats.getEntityInsertCount();

long updates =
    stats.getEntityUpdateCount();
```

Statistics expose ORM operations, yet `getPrepareStatementCount()` is not the count of JDBC batch calls or network round-trips. To observe batch boundaries, use JDBC datasource instrumentation/driver metrics.

### 24.2. SQL Logging

```properties
logging.level.org.hibernate.SQL=DEBUG
```

SQL logs reveal SQL shapes yet do not always show how many parameter sets each `executeBatch()` held. Heavy logging adds overhead and can expose data.

### 24.3. JDBC Proxy/Tracing

A JDBC proxy can capture:

```text
SQL fingerprint
prepare count
addBatch count
executeBatch count
batch entry count
execute duration
update counts
errors
```

This is a reliable way to prove batching actually occurred. Instrumentation also has overhead; use sampling or test environments.

### 24.4. Database Metrics

Use DB-side monitoring to observe:

- Rows affected.
- Lock waits/deadlocks.
- WAL/redo/undo volume.
- Index maintenance.
- Transaction duration.
- Buffer/cache hits.
- Disk IO.
- Slow statements.

JDBC batching reduces client/round-trip overhead, yet does not eliminate the cost of updating indexes, constraints, WAL, or triggers.

## 25. Controlled Benchmarking

Suppose importing 100,000 inventory rows. Compare these options:

| Scenario | ID Strategy | Batch Size | Ordering | Flush Interval |
|---|---|---:|---|---:|
| A | IDENTITY | 0 | off | 100 |
| B | SEQUENCE allocation 50 | 0 | off | 100 |
| C | SEQUENCE allocation 50 | 50 | off | 100 |
| D | SEQUENCE allocation 50 | 50 | on | 100 |
| E | SEQUENCE allocation 50 | 50 | on | 500 |
| F | UUID app-generated | 50 | on | 500 |

Keep constant:

- Database version/instance.
- Schema/indexes/constraints.
- Driver version/config.
- JVM/heap/GC.
- Input dataset and data distribution.
- Transaction boundaries.
- Concurrent load.
- Cache state and DB warm-up.

Measure:

```text
Elapsed time
Rows per second
JDBC batch executions
Average/percentile batch size
Connection acquisition wait
Connection usage time
Transaction duration
Heap/GC
Database CPU/IO/WAL
Deadlocks/rollbacks
```

### 25.1. Benchmark Write Contention Too

Single-threaded imports can make sequence+batch look very fast. When multiple application instances write to the same table, sequence contention, index hotspots, lock waits, and DB capacity can change results.

### 25.2. Do Not Use H2 to Conclude Production Batching

Driver behavior, sequence support, identity semantics, batch rewriting, and locking differ. Use Testcontainers or staging with a production-like DBMS/driver for final conclusions.

### 25.3. Warm-Up and Repetition

JVM JIT, connection pool startup, and database caches affect initial runs. Execute multiple iterations, record distributions, and separate warm-up from measurements.

## 26. Cases Where Batching Does Not Help Much

- Writing only 1–5 rows per transaction.
- Continuously changing SQL shapes.
- Every INSERT needs a generated identity immediately.
- Very low network latency where the DB bottleneck is indexes/IO.
- Constraints/triggers dominate execution time.
- Database is bottlenecked on lock contention.
- Overly large batch sizes increase memory/packet overhead.
- Frequent flushes fragment batches.
- The application makes remote calls inside the transaction.
- The driver does not support the expected batching behavior.

Batching is an optimization tool, not a universal guarantee that every write workload speeds up.

## 27. Common Misconceptions

### 27.1. “`hibernate.jdbc.batch_size=50` means one SQL statement inserts 50 rows”

No. It configures JDBC batch grouping. The driver may rewrite statements, yet there is no guarantee of a single multi-values SQL statement.

### 27.2. “Spring Data `saveAll` automatically emits one bulk INSERT”

No. `saveAll` typically iterates save operations; Hibernate JDBC batching groups DML on flush if eligible.

### 27.3. “IDENTITY and SEQUENCE have identical write performance”

No. IDENTITY requires executing INSERTs to retrieve generated IDs and usually restricts insert batching; sequences can pre-allocate IDs.

### 27.4. “`allocationSize` and `batch_size` are the same setting”

No. One allocates ID blocks; the other groups DML executions.

### 27.5. “Sequence IDs have no gaps”

False. Rollbacks, pooled blocks, restarts, and caches create gaps.

### 27.6. “`order_inserts` preserves `persist()` call order”

No. It reorders actions to optimize grouping per ORM strategy, respecting dependencies.

### 27.7. “`order_updates` eliminates all deadlocks”

No. It can reduce lock-order inversions in some workloads; triggers, FKs, native SQL, and multi-table writes can still deadlock.

### 27.8. “`flush()` commits the transaction”

No. Flush syncs pending state to the DB inside the current transaction; commit is a separate step.

### 27.9. “`clear()` only clears a cache”

No. It detaches managed entities in the persistence context. Old object references are no longer dirty-checked as before.

### 27.10. “Flushing after every entity is safe and optimal”

No. It typically shrinks batches or prevents batching altogether.

### 27.11. “`@DynamicInsert` always makes inserts faster”

No. Varying SQL shapes can fragment batches; weigh against DB defaults.

### 27.12. “Bulk HQL updates are equivalent to JDBC batching”

No. Bulk DML is set-based SQL bypassing many entity lifecycle semantics; JDBC batching groups multiple DML statements.

### 27.13. “Enabling batching needs no testing for versioned entities”

False. Driver update counts must be reliable enough for Hibernate to detect optimistic locking failures.

### 27.14. “One giant import transaction is always fastest”

No. Long transactions increase locks, log volume, rollback cost, and memory. Chunk transactions trade off atomicity.

### 27.15. “Larger batch sizes are always better”

No. Packet/parameter/memory limits and lock durations exist; benchmark.

### 27.16. “Counting SQL logs reveals batch calls”

No. Use JDBC instrumentation/driver metrics to observe `addBatch` and `executeBatch`.

### 27.17. “Native SQL bulk inserts are still automatically audited by Envers”

No. Native SQL does not pass through Hibernate entity events/Envers automatically.

### 27.18. “UUID is always slower than BIGINT”

Cannot generalize. UUIDs carry storage/index locality trade-offs while offering favorable generation and batching properties. Benchmark on your actual DBMS/workload.

## 28. Implementation Checklist for a Write Workload

### Mapping and Identifiers

- Choose ID strategy based on DBMS and insert throughput.
- If using sequences, verify optimizer, `allocationSize`, and physical increment.
- Ensure ID generation does not force premature INSERTs unnecessarily.
- Check whether `@DynamicInsert`/`@DynamicUpdate` fragments SQL shapes.
- Review relationships/FK dependencies.

### Hibernate Configuration

- Configure `hibernate.jdbc.batch_size` intentionally.
- Benchmark `hibernate.order_inserts`.
- Benchmark `hibernate.order_updates`.
- Verify `hibernate.jdbc.batch_versioned_data` with your driver.
- Avoid flushing too frequently.
- Pick flush/clear intervals matching memory/transaction needs.

### Spring/Service Design

- Clear transaction boundaries.
- Avoid long remote I/O inside write transactions where possible.
- Do not confuse `saveAll` with one-statement bulk inserts.
- Split large imports into chunks; design retries/idempotency.
- Account for native/bulk DML and cache/audit side effects.

### Measurement/Testing

- Measure JDBC batch executions and entry counts.
- Measure rows/second, latency, pool usage, and DB load.
- Test with the production DBMS/driver.
- Test optimistic version conflicts.
- Test FK/unique violations mid-batch.
- Test rollbacks and retries.
- Test Envers/listeners if auditing is enabled.
- Verify heap/GC and connection pool under concurrency.

## 29. Optimization Workflow from Simple to Advanced

```mermaid
flowchart TD
    A["Write workload is slow"] --> B["Measure SQL count, batch calls, rows, latency"]
    B --> C{"Is JDBC batching active?"}
    C -- "No" --> D["Check batch_size, SQL shape, IDENTITY"]
    C -- "Yes" --> E{"Batch size/flush reasonable?"}
    E -- "No" --> F["Benchmark batch + flush intervals"]
    E -- "Yes" --> G{"Bottleneck in DB?"}
    G -- "Yes" --> H["Indexes, constraints, locks, WAL/IO"]
    G -- "No" --> I["Hydration, memory, pool, transaction"]
    D --> J["Re-measure"]
    F --> J
    H --> J
    I --> J
```

Practical sequence:

1. **Baseline:** measure import duration, rows/second, JDBC statements, connection usage, and DB load.
2. **Identify SQL shapes:** group INSERT/UPDATEs by table and columns.
3. **Check identifier strategy:** if using `IDENTITY`, evaluate sequences/UUIDs for your DBMS.
4. **Enable small-to-medium batch size:** try 25/50 while keeping transactions/mappings unchanged.
5. **Enable ordering one setting at a time:** measure `order_inserts` and `order_updates`.
6. **Add flush/clear:** if the persistence context grows large, pick an interval independent of batch size.
7. **Inspect driver behavior:** confirm `executeBatch` calls and update counts.
8. **Benchmark concurrency:** multiple transactions/instances, optimistic locking, and deadlocks.
9. **Verify side effects:** Envers, cascades, triggers, caches, generated values.
10. **Select configuration:** based on throughput, tail latency, memory, and correctness, not a single elapsed-time run.

## 30. Conclusion

Write optimization in Hibernate works best when three mechanisms align:

- **Sequence/identifier allocation** provides IDs before INSERT, cutting sequence calls and enabling JDBC insert batching. `IDENTITY` typically limits insert batching because INSERT must execute to obtain generated keys.
- **JDBC batching** groups compatible DML statements into batch executions. `hibernate.jdbc.batch_size` controls batch size; it does not equate to a single multi-values SQL insert or a single network packet.
- **Statement ordering** via `hibernate.order_inserts` and `hibernate.order_updates` arranges actions to increase batching opportunities and can reduce some lock-order deadlocks, without replacing dependency constraints or transaction design.
- **Flush/clear** bounds persistence-context memory in large imports. Flush does not commit; clear detaches entities, so flush first and do not keep using old objects as managed.
- **Driver and DBMS** govern critical details: batch rewriting, generated keys, update counts, packet limits, and locking. Test on a production-like driver/database.
- **Transaction boundaries** govern atomicity, rollbacks, and revision/audit behavior. Chunking improves retry granularity yet shifts semantics from a single transaction to multiple commits.

Start from measurement: **how many logical writes, how many JDBC batch executions, how many entries per batch, how many rows written, and how long are connections/transactions held?** Knowing these quantities enables the team to pick sequence, batch size, ordering, and flush intervals methodically rather than toggling settings by guesswork.

### References

- [Hibernate ORM User Guide — JDBC batching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#batch) — JDBC batch size, ordering, and batch processing.
- [Hibernate ORM User Guide — Identifiers](https://docs.hibernate.org/orm/6.6/userguide/html_single/#identifiers) — sequences, identity, and identifier optimizers.
- [Hibernate ORM User Guide — Batch processing](https://docs.hibernate.org/orm/6.6/userguide/html_single/#batch-session-batch) — flush/clear and handling many entities.
- [Hibernate ORM Javadocs — AvailableSettings](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/AvailableSettings.html) — Hibernate configuration settings per release.
- [Hibernate ORM Javadocs — SequenceStyleGenerator](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/id/enhanced/SequenceStyleGenerator.html) — sequence/table-backed generators.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — EntityManager persist/flush/clear, `@SequenceGenerator`, and transaction semantics.
- [JDBC Tutorial — Batch Updates](https://docs.oracle.com/javase/tutorial/jdbc/basics/batch.html) — `addBatch()` and `executeBatch()`.
- [HikariCP Documentation](https://github.com/brettwooldridge/HikariCP) — connection pooling and resource usage.
- [PostgreSQL Documentation — CREATE SEQUENCE](https://www.postgresql.org/docs/current/sql-createsequence.html) — sequence increment/cache semantics.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — repository `save`/`saveAll` behavior and transaction integration.

Setting names, optimizer defaults, generated-key support, and batching behavior can differ by **Hibernate ORM version, Dialect, JDBC driver, database version, and Spring Boot configuration**. Cross-check your running release, verify actual sequence schemas, and benchmark on representative workloads before rollout.
