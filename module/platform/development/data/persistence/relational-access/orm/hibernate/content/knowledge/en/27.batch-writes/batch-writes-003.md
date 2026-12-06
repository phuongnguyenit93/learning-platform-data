# Ordering INSERT or UPDATE Statements and Batch Grouping in Hibernate

In an application using Hibernate, a single transaction can create or modify hundreds to thousands of entities. Even with the same 1,000 `persist()` calls or 1,000 field modifications, the cost of interacting with the database can differ drastically depending on **the order in which Hibernate emits SQL**, **the number of distinct SQL statement templates**, and **whether the JDBC driver can group executions into batches**.

Two important settings are:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

The first setting configures the JDBC batch size; the latter two give Hibernate the opportunity to **reorder pending INSERT/UPDATE operations during flush** so that multiple SQL statements with the same structure sit next to each other and utilize batching better. They do not turn a transaction into a single `INSERT` statement, do not eliminate all round trips, do not fix mapping bugs, and do not guarantee that every kind of INSERT/UPDATE will be batched.

This lesson explains the path **from Java calls to actual JDBC statements and SQL**, why operation order matters, the prerequisites for successful batching, how to handle foreign keys and optimistic locking, and how to verify on a real application.

## 1. Three layers to keep separate

First, distinguish three kinds of "order" and "statement grouping":

1. **Java code order:** when the application calls `persist()`, modifies fields, or calls `remove()`.
2. **Action order in Hibernate flush:** the order in which ActionQueue executes INSERT/UPDATE and collection operations to satisfy mappings and internal rules.
3. **JDBC/SQL call order:** `PreparedStatement.addBatch()` and `executeBatch()` calls, followed by the driver sending requests to the database.

Example:

```java
entityManager.persist(customerA);
entityManager.persist(orderA);
entityManager.persist(customerB);
entityManager.persist(orderB);
```

You should not assume the SQL is forced to be:

```sql
INSERT INTO customers ...;        -- A
INSERT INTO purchase_orders ...;  -- A
INSERT INTO customers ...;        -- B
INSERT INTO purchase_orders ...;  -- B
```

Hibernate typically uses **transactional write-behind**: for many entity types, write operations are queued and executed at flush time. SQL can be ordered by entity/table groups or parent–child constraints. Certain cases, such as ID generation using `IDENTITY`, may require an early INSERT to obtain the ID and thus behave differently from entities with pre-known IDs.

### 1.1. Processing flow diagram

```mermaid
flowchart TD
    A["Application persists / modifies entity"] --> B["Persistence context"]
    B --> C["Dirty checking and ActionQueue"]
    C --> D["Order actions if configured"]
    D --> E{"Same SQL shape and batch-capable?"}
    E -- "Yes" --> F["PreparedStatement.addBatch()"]
    E -- "No" --> G["Execute separately or switch batch"]
    F --> H["executeBatch() at threshold/flush"]
    G --> I["Database"]
    H --> I
    I --> J["Commit / rollback within transaction"]
```

**Flush does not mean commit.** Flush synchronizes required operations into SQL, but the transaction may not be committed yet; locks and transaction constraints remain active according to the DBMS.

## 2. What is JDBC batching actually?

Suppose three invoices with the same structure need to be written:

```sql
INSERT INTO invoices (id, code, total_amount)
VALUES (?, ?, ?);
```

Without batching, conceptually the application might execute the statement three times:

```java
PreparedStatement ps = connection.prepareStatement(
    "INSERT INTO invoices (id, code, total_amount) VALUES (?, ?, ?)"
);

ps.setLong(1, 1L);
ps.setString(2, "INV-001");
ps.setBigDecimal(3, new BigDecimal("100"));
ps.executeUpdate();

ps.setLong(1, 2L);
ps.setString(2, "INV-002");
ps.setBigDecimal(3, new BigDecimal("200"));
ps.executeUpdate();

ps.setLong(1, 3L);
ps.setString(2, "INV-003");
ps.setBigDecimal(3, new BigDecimal("300"));
ps.executeUpdate();
```

With JDBC batching, the same `PreparedStatement` can accept multiple sets of bind values:

```java
PreparedStatement ps = connection.prepareStatement(
    "INSERT INTO invoices (id, code, total_amount) VALUES (?, ?, ?)"
);

for (InvoiceInput invoice : invoices) {
    ps.setLong(1, invoice.id());
    ps.setString(2, invoice.code());
    ps.setBigDecimal(3, invoice.total());
    ps.addBatch();
}

int[] counts = ps.executeBatch();
```

Hibernate manages preparing statements/binding/batching when configured appropriately; an application using the ORM does not need to call `addBatch()` itself.

**A JDBC batch is not necessarily equivalent to a single multi-VALUES SQL statement**. Drivers may combine/pipeline executions under different protocols, or optimize into multi-row INSERTs when supported and specifically configured. Therefore:

- `batch_size=50` does not guarantee exactly one network packet for 50 INSERTs.
- Not every batch yields identical savings on PostgreSQL/MySQL/Oracle.
- Counting JDBC `executeBatch()` calls differs from counting SQL statements in database logs.
- The transaction still processes each row with respect to constraints and write results.

### 2.1. Basic conditions for batch grouping

Operations eligible for grouping generally need:

- The same compatible operation type: INSERT or UPDATE.
- The same **SQL text/statement shape** and binding layout.
- The same compatible batch/persister type in Hibernate.
- Driver/database support for batching that statement.
- The action has not already been flushed/executed individually before forming a group.
- ID generation and mapping do not require fetching each INSERT result immediately.
- No intervening command or mandatory condition forces the current batch to end.

**Same table is not enough**: two UPDATEs on the same table with different sets of SET columns can be two distinct SQL shapes.

## 3. Statement order makes a big difference

Suppose there are two entities, `Invoice` and `Payment`, each needing many records inserted.

If actions execute in an interleaved order:

```text
INSERT Invoice(1)
INSERT Payment(1)
INSERT Invoice(2)
INSERT Payment(2)
INSERT Invoice(3)
INSERT Payment(3)
...
```

Hibernate has to switch back and forth between different SQL statements:

```sql
INSERT INTO invoices (...) VALUES (...);
INSERT INTO payments (...) VALUES (...);
```

This can cause the batch for the previous SQL to be executed/closed whenever the statement changes, making the effective batch size much smaller than `hibernate.jdbc.batch_size`.

If compatible operations are placed next to each other:

```text
INSERT Invoice(1)
INSERT Invoice(2)
INSERT Invoice(3)
...
INSERT Payment(1)
INSERT Payment(2)
INSERT Payment(3)
...
```

then Hibernate has the opportunity to group them into larger batches.

### 3.1. Illustrative comparison

Suppose 6 invoices, 6 payments, batch size 10, and no other constraints:

| Action order | Command pattern | Batching opportunity |
|---|---|---|
| A, B, A, B, A, B... | Alternating two SQL statements | Each group may terminate very early |
| A, A, A, A, A, A, B, B, B, B, B, B | Two uniform SQL groups | Opportunity to form around two large batches |

This is a **conceptual model**. The actual number of `executeBatch()` calls also depends on mappings, Hibernate version, callbacks, identity generation, transaction segmentation, and the JDBC driver.

### 3.2. Theoretical lower bound

If there are \(n\) operations with the same SQL shape, batch size is \(b\), and no batch breaks occur, the ideal number of batch executions is approximately:

\[
\left\lceil\frac{n}{b}\right\rceil
\]

If there are multiple SQL shape groups, calculate separately for each group. The formula cannot be used to assert the exact number of network round trips because drivers may handle batching differently.

## 4. hibernate.jdbc.batch_size

Fundamental setting:

```properties
hibernate.jdbc.batch_size=50
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
```

It sets the default JDBC batch size for the Hibernate SessionFactory. A positive value is the maximum number of operations Hibernate will group in an eligible batch; a value of 0 usually means JDBC batching is disabled.

An illustrative development configuration:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=30
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

**There is no single best number for every application.** A batch size that is too small leaves many round trips; one that is too large can increase memory/buffers, payload size, connection hold duration, and retry cost on failure.

### 4.1. Batch size is not transaction size

`batch_size=50` does not mean Hibernate commits the transaction every 50 entities. Commits occur strictly at the transaction boundaries of the application or transaction manager.

You can have:

- 1 transaction containing 5,000 INSERTs.
- 100 JDBC batches, each up to 50 operations.
- 1 commit at the end.

Conversely, 100 separate transactions, each saving one entity, provide almost no opportunity to group 100 INSERTs into a JDBC batch.

### 4.2. Batch size is not the SQL row count of a multi-value INSERT

A driver may rewrite a batch into:

```sql
INSERT INTO invoices (id, code)
VALUES (?, ?), (?, ?), (?, ?);
```

but this is a **driver optimization**, not a general guarantee of `hibernate.jdbc.batch_size`. Do not check performance merely by looking for multi-VALUES SQL in Hibernate logs.

### 4.3. Session-specific override

In some Hibernate versions, batch size can be adjusted per Session:

```java
Session session = entityManager.unwrap(Session.class);
session.setJdbcBatchSize(50);
```

This only affects that Session's scope and depends on the Hibernate API in use. Avoid mutating a Session shared across threads; `Session`/`EntityManager` is not designed to be thread-safe.

## 5. hibernate.order_inserts

Configuration:

```properties
hibernate.order_inserts=true
```

The purpose is to let Hibernate **order INSERT actions** to increase batching opportunities. It typically groups compatible INSERTs by entity type/table while still respecting required dependencies to maintain referential validity.

### 5.1. Before and after, conceptually

Code:

```java
for (int i = 0; i < 100; i++) {
    entityManager.persist(new Invoice(/* ... */));
    entityManager.persist(new AuditEntry(/* ... */));
}
```

If entities have identifiers suitable for write-behind and do not require immediate individual inserts, the application's interleaving of two entity types can keep batches small.

With `order_inserts=true`, Hibernate can plan:

```text
Invoice INSERT x100
AuditEntry INSERT x100
```

instead of:

```text
Invoice, AuditEntry, Invoice, AuditEntry, ...
```

When SQL shapes are uniform and batch size is 50, each group of 100 actions **has the opportunity** to form two batches instead of many small batches.

### 5.2. Should order_inserts always be enabled?

No. Ordering has sorting overhead and may improve nothing if:

- Only a single entity type is persisted per transaction.
- An IDENTITY generator forces individual INSERTs.
- Each operation produces different SQL.
- Batch size is not enabled or the driver does not take advantage of it.
- The dataset is very small, making sorting cost significant compared to the gain.

Benchmark on the specific workload. Hibernate typically leaves ordering disabled by default to avoid overhead for applications that do not benefit.

### 5.3. Foreign keys cannot be ignored

Suppose:

```text
Customer 1 ---< Invoice A
Customer 2 ---< Invoice B
```

If `invoice.customer_id` is a NOT NULL foreign key, the database must have the corresponding Customer before inserting the Invoice unless deferred constraints or special mechanisms exist.

Hibernate is not allowed to arbitrarily order all invoices before all customers and trigger an FK error. Action ordering respects the dependency graph as Hibernate understands it from the mapping; incorrect mappings or cyclic constraints can still cause problems.

**`order_inserts=true` does not substitute for properly mapping the owning side, cascades, and foreign keys.**

## 6. hibernate.order_updates

Configuration:

```properties
hibernate.order_updates=true
```

Hibernate can sort UPDATE actions by entity type and primary key so that UPDATE statements with the same structure appear closer together. Beyond batching opportunities, a more consistent locking order in certain workloads **can reduce the likelihood of deadlocks** caused by transactions updating multiple rows in opposite orders.

### 6.1. Example with multiple modified entities

```java
List<Customer> customers = loadCustomers();
List<Invoice> invoices = loadInvoices();

for (int i = 0; i < customers.size(); i++) {
    customers.get(i).rename(/*...*/);
    invoices.get(i).changeStatus(/*...*/);
}
```

If all entities are managed and the transaction commits/flushes, Hibernate dirty checking detects changes. When `order_updates` is enabled, actions can be grouped by entity type and identifier, reducing SQL statement switching.

### 6.2. Lock ordering and deadlocks

Two transactions:

```text
Transaction T1: UPDATE account 1; UPDATE account 2
Transaction T2: UPDATE account 2; UPDATE account 1
```

If each transaction holds a lock while waiting for the other's row, a deadlock can occur depending on DBMS/isolation.

When UPDATEs execute in a stable identifier order, some reverse-order locking scenarios become less likely.

However:

- Ordering does not guarantee eliminating all deadlocks.
- Other tables/constraints/triggers may acquire locks in their own order.
- Direct SQL update queries or native SQL outside Hibernate are unaffected by this setting.
- Concurrency and isolation, indexes, FKs, and transaction duration still determine most deadlock behavior.

### 6.3. UPDATE SQL shape determines batching

If entities A and B share the same table but have UPDATEs on different column sets:

```sql
UPDATE invoices SET status = ? WHERE id = ?;
UPDATE invoices SET total_amount = ? WHERE id = ?;
```

they are not the same prepared SQL statement. Sorting by identifier does not merge two statements with different structures into a single batch.

## 7. ActionQueue and flush ordering

Hibernate manages entity actions in an internal queue prior to flush. Entity states and associations can produce different action types:

- Entity insert.
- Entity update.
- Orphan removal.
- Collection remove/update/recreate.
- Entity delete.

Action execution order during flush follows internal mechanisms and mappings, **not necessarily matching the order of Java calls**.

Example:

```java
entityManager.remove(oldInvoice);
entityManager.persist(newInvoice);
entityManager.flush();
```

Do not assume DELETE oldInvoice always runs before INSERT newInvoice just because code called remove first. In many cases Hibernate executes entity inserts before entity deletes in the flush pipeline. With a reused unique constraint, this can cause an error:

```text
oldInvoice.code = "INV-001"
newInvoice.code = "INV-001"

DELETE oldInvoice then INSERT newInvoice (code intent)
But flush may INSERT before DELETE
=> unique constraint violation
```

This is an **action category order** issue, not just `order_inserts`/`order_updates`. If business logic requires replacing a row with a unique value, design transaction and flush boundaries carefully; sometimes you must flush DELETE before INSERT or handle it as an UPDATE, though flushing early has lock/consistency implications.

### 7.1. Flush triggers

Hibernate may flush:

- On transaction commit.
- When `entityManager.flush()` is called explicitly.
- Before certain queries needing pending changes synchronized per flush mode and query spaces.
- At other Session/transaction provider checkpoints.

If flushes occur repeatedly in between operations, INSERT/UPDATE groups are fragmented; each group can only batch the actions pending at that moment.

### 7.2. Do not overuse flush()

Example that breaks batching:

```java
for (Invoice invoice : invoices) {
    entityManager.persist(invoice);
    entityManager.flush(); // Forces per-entity processing.
}
```

Even with `hibernate.jdbc.batch_size=50`, flushing after every persist can terminate each batch prematurely.

Usually better:

```java
for (Invoice invoice : invoices) {
    entityManager.persist(invoice);
}

entityManager.flush();
```

For very large datasets, periodic flush/clear is needed to control the first-level cache; this is explained later.

## 8. Identifier generation: IDENTITY vs. SEQUENCE

This is one of the primary reasons INSERT batching becomes ineffective.

### 8.1. GenerationType.IDENTITY

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

With identity/autoincrement IDs, the database generates the ID at INSERT time. Hibernate generally needs to run the INSERT to learn the entity's identifier, so **Hibernate usually cannot use standard write-behind JDBC insert batching for entities using IDENTITY**.

Consequences:

- Even with `hibernate.jdbc.batch_size` and `order_inserts` enabled, INSERTs may still run per entity.
- Some Hibernate/driver versions have special mechanisms for generated keys or specific scenarios; do not infer batching capability for IDENTITY entities without measuring.
- When bulk ingestion truly matters, consider another ID strategy supported by the DBMS.

### 8.2. GenerationType.SEQUENCE

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "invoice_seq"
)
@SequenceGenerator(
    name = "invoice_seq",
    sequenceName = "invoice_seq",
    allocationSize = 50
)
private Long id;
```

With sequence-based IDs, Hibernate can obtain the identifier **before executing the INSERT**. Thus, INSERTs can sit in the write-behind queue and be batched if other conditions align.

`allocationSize=50` is an **ID allocation strategy**, not the JDBC batch size. It reduces the frequency of sequence calls when paired with a suitable optimizer; it does not mean every sequence fetch guarantees exactly 50 INSERTs in one batch.

Database sequence increments, Hibernate optimizers, and migrations must be configured consistently. For DBs without true sequence support, choose an appropriate generator instead of assuming `SEQUENCE` works everywhere.

### 8.3. GenerationType.TABLE or UUID

A table-based ID generator can create contention and extra SQL/locking. Application-generated UUIDs do not need an INSERT to obtain an ID, so they can support write-behind/batching at the identifier level, though they also affect index size, locality, and performance.

Choose an identifier strategy based on **domain, DBMS, indexing, and write throughput**, not solely on a single batch benchmark.

### 8.4. Summary table

| ID strategy | ID known before INSERT? | JDBC INSERT batch opportunity |
|---|---|---|
| `IDENTITY` | Usually no | Often restricted or not batched in the standard path |
| `SEQUENCE` | Can be yes | Usually favorable |
| Assigned ID | Yes | Yes if SQL shapes are compatible |
| Application-side UUID | Yes | Yes if SQL shapes are compatible |
| TABLE generator | Can be yes, needs ID-allocating SQL | Can batch INSERTs but incurs ID-allocation overhead |

## 9. SQL shape: why can the same entity type still fail to batch?

A JDBC batch primarily groups executions of the same SQL statement. Even for the same entity/table, Hibernate can generate different SQL depending on the mapping.

### 9.1. @DynamicInsert

```java
@Entity
@DynamicInsert
public class Product {
    @Id
    private Long id;

    private String code;
    private String description;
    private BigDecimal price;
}
```

Suppose entities have different null columns. Hibernate may generate:

```sql
INSERT INTO products (id, code, price)
VALUES (?, ?, ?);

INSERT INTO products (id, code, description, price)
VALUES (?, ?, ?, ?);
```

The two statements have different SQL shapes, so they do not belong in the same `PreparedStatement` batch.

`@DynamicInsert` is helpful when you want to omit null columns so database defaults apply or to write fewer columns. However, it can **reduce INSERT uniformity** on sparse data, lowering batch efficiency.

Do not remove `@DynamicInsert` just to batch if business logic depends on database defaults. Measure the trade-off and understand generated columns.

### 9.2. @DynamicUpdate

```java
@Entity
@DynamicUpdate
public class Product {
    @Id
    private Long id;

    private String name;
    private BigDecimal price;
    private int stock;
}
```

When one entity changes only price and another changes only stock:

```sql
UPDATE products SET price = ? WHERE id = ?;
UPDATE products SET stock = ? WHERE id = ?;
```

UPDATEs with different SQL text **are not grouped in the same batch**.

Without `@DynamicUpdate`, Hibernate can use a fixed UPDATE SQL per mapping (barring other factors), increasing batching opportunities while possibly writing more columns. `@DynamicUpdate` reduces SET columns for a single update and sometimes lowers DB contention/cost, but can make batching less effective when changed field sets are non-uniform.

### 9.3. Secondary tables and joined inheritance

Entities with `@SecondaryTable` or `JOINED` inheritance can emit multiple SQL statements targeting different tables. Hibernate must execute separate groups/batches per statement and FK dependency; do not assume "one entity = one SQL statement".

### 9.4. Custom SQL and generated columns

Mappings with `@SQLInsert`, `@SQLUpdate`, database-generated properties, triggers, returning clauses, or requirements to read values right after writing can alter shapes/lifecycles. Batchability must be verified for the specific mapping and Hibernate version.

### 9.5. Optimistic version columns

Entities with `@Version` usually generate UPDATEs like:

```sql
UPDATE invoices
SET status = ?, version = ?
WHERE id = ? AND version = ?;
```

Multiple UPDATEs with the same SQL text can batch, but Hibernate needs the row count of each UPDATE to detect optimistic lock conflicts. The next section explains this requirement.

## 10. Versioned updates and hibernate.jdbc.batch_versioned_data

Example entity with optimistic locking:

```java
@Entity
public class Invoice {
    @Id
    private Long id;

    @Version
    private long version;

    private InvoiceStatus status;
}
```

Hibernate wants to ensure concurrent modifications are not overwritten. The SQL may use:

```sql
UPDATE invoices
SET status = ?, version = ?
WHERE id = ? AND version = ?;
```

If another transaction has already incremented the row's version, the UPDATE may affect 0 rows. Hibernate detects the conflict and reports an optimistic locking failure.

**JDBC batching complicates row counts**: When multiple UPDATEs are sent via `executeBatch()`, Hibernate needs the driver to report accurate/sufficient update counts to determine whether any statement affected 0 rows.

The related setting in Hibernate releases:

```properties
hibernate.jdbc.batch_versioned_data=true
```

In many modern Hibernate versions, batching versioned data is enabled by default if the driver handles row counts appropriately. However, **read the documentation for your exact Hibernate release** because settings/defaults can change and drivers can return unreliable affected counts in batches.

### 10.1. Why should optimistic locking be tested under batching?

Suppose:

1. Transaction T1 reads invoice id 1 at version 4.
2. T2 updates invoice id 1 to version 5 and commits.
3. T1 modifies invoice id 1 and several other invoices.
4. T1 flushes a batch UPDATE with `WHERE version = 4`.
5. The UPDATE for id 1 affects 0 rows.

The application must receive an optimistic locking failure and the transaction should roll back per policy, rather than silently treating it as a success just because other UPDATEs in the batch succeeded.

### 10.2. Tests must include the real driver

Do not just inspect SQL logs. Write an integration test using two separate transactions and a production-like database; confirm that concurrent update conflicts are detected with batching enabled. If the driver returns `SUCCESS_NO_INFO` or has special update count behavior, check the corresponding driver/Hibernate documentation.

## 11. Parent–child relationships, cascades, and INSERT order

Suppose an order has multiple order lines:

```java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_seq"
    )
    @SequenceGenerator(
        name = "purchase_order_seq",
        sequenceName = "purchase_order_seq",
        allocationSize = 50
    )
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();

    public void addLine(OrderLine line) {
        lines.add(line);
        line.setOrder(this);
    }
}

@Entity
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    void setOrder(PurchaseOrder order) {
        this.order = order;
    }
}
```

Creating 100 orders, each with 10 lines:

```java
for (int i = 0; i < 100; i++) {
    PurchaseOrder order = new PurchaseOrder();

    for (int j = 0; j < 10; j++) {
        order.addLine(new OrderLine());
    }

    entityManager.persist(order);
}
```

There are up to 100 root INSERTs and 1,000 child INSERTs, not counting ID-generation SQL, indexes, and triggers. When `order_inserts` is enabled, Hibernate can group order and line INSERTs by SQL shape while still preserving FK dependencies.

### 11.1. Batching is still possible without cascade

Cascade PERSIST controls propagation of lifecycle operations from order to line. It is **not a prerequisite for JDBC batching**. If the application calls `persist(line)` separately, INSERTs can still batch when configured properly.

### 11.2. The owning side must be updated properly

`PurchaseOrder.lines` declares `mappedBy = "order"` and is the inverse side. The side holding the FK is `OrderLine.order`. If you only do `order.getLines().add(line)` without setting `line.order`, the SQL may lack the proper `order_id` or violate `NOT NULL`. Batch ordering will not fix this mistake.

### 11.3. FK cycles and constraints

If the schema has a bidirectional relationship with two NOT NULL FKs forming a dependency cycle, simple INSERT ordering cannot satisfy both FKs simultaneously unless the DB has deferred constraints or a different design. `order_inserts` cannot solve a schema that has no valid INSERT order.

### 11.4. Unique constraints and entity replacement

With remove + insert reusing the same unique key, flush action ordering may INSERT before DELETE. Do not attribute to `order_inserts` the ability to guarantee "delete first to free up the unique value". Resolve it with appropriate business/transaction boundaries and test on a real DB.

## 12. Chunked flush and clear when writing large datasets

The persistence context holds managed objects, snapshots, and action state. Persisting 100,000 entities in one transaction without clearing can consume a lot of memory even if the JDBC batch size is only 50.

A common pattern:

```java
@Transactional
public void importInvoices(
        List<InvoiceInput> inputs) {

    final int chunkSize = 50;

    for (int i = 0; i < inputs.size(); i++) {
        Invoice invoice = mapToInvoice(inputs.get(i));
        entityManager.persist(invoice);

        if ((i + 1) % chunkSize == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

Here:

- `flush()` executes pending inserts/updates so the action queue does not grow unbounded.
- `clear()` detaches all managed entities, shrinking the first-level cache.
- `chunkSize` is the **application's** group size, which does not have to equal `hibernate.jdbc.batch_size`.
- Because the entire method runs within a single `@Transactional`, **flushes do not commit each chunk**. A long transaction can still hold locks/resources until commit.

### 12.1. Do not clear before flush

Wrong:

```java
entityManager.clear();
entityManager.flush();
```

`clear()` detaches managed entities and can discard pending changes that have not been flushed. If you need to keep the data, flush first and then clear.

### 12.2. Watch out for references to detached entities

After `clear()`, previous entities are no longer managed. Do not continue mutating them expecting Hibernate to dirty-check automatically; if you need to link to an existing entity, obtain an appropriate managed reference in the new context.

### 12.3. Chunk size and transaction size are different

A transaction importing 100,000 rows with flush/clear every 50 can still:

- Hold locks for a long time.
- Grow redo/WAL/undo.
- Make rollbacks very expensive.
- Impact the connection pool by tying up a connection for a long time.

If the use case allows committing per chunk, use **real transaction boundaries** per group and design idempotency/retries. That is no longer all-or-nothing atomic for the whole import, so a clear business contract is required.

## 13. Bulk UPDATE with managed entities

A transaction modifying multiple managed entities:

```java
@Transactional
public void confirmInvoices(List<Long> ids) {
    List<Invoice> invoices = entityManager.createQuery(
        """
        select i
        from Invoice i
        where i.id in :ids
        """,
        Invoice.class
    )
    .setParameter("ids", ids)
    .getResultList();

    for (Invoice invoice : invoices) {
        invoice.confirm();
    }
}
```

Hibernate dirty checking detects changed fields and schedules UPDATEs at flush time. With `order_updates=true` and similar SQL shapes, there is an opportunity for JDBC batching.

Notes:

- Updating an entity multiple times before flush typically needs only a final SQL reflecting the final state.
- Dirty checking may emit no UPDATE if state did not change, depending on mapping.
- `@DynamicUpdate` can produce different SQL shapes.
- `@Version` requires proper update count/optimistic lock checks.
- Entity lifecycle callbacks and interceptors can mutate data before SQL is generated.

### 13.1. HQL bulk UPDATE is a different approach

If all invoices need the same status, a set-based update can be used:

```java
int affected = entityManager.createQuery(
    """
    update Invoice i
    set i.status = :status
    where i.id in :ids
    """
)
.setParameter("status", InvoiceStatus.CONFIRMED)
.setParameter("ids", ids)
.executeUpdate();
```

This is typically **one bulk SQL UPDATE** (or a few SQL statements depending on mapping), **not a JDBC batch of N entity UPDATEs**.

Bulk updates bypass dirty checking/callbacks on each managed entity and can leave the persistence context stale. They also do not automatically apply optimistic version checks like managed entity updates unless explicitly expressed via the query/ORM extension. Do not replace every entity update with bulk HQL just to "be faster" while bypassing business invariants.

### 13.2. Comparison

| Managed entity updates + JDBC batch | Bulk HQL/Criteria UPDATE |
|---|---|
| N entity lifecycle operations, SQL can be batched | Direct set-based DML |
| Dirty checking and mappings/callbacks | Bypasses part of the entity lifecycle |
| Standard `@Version` optimistic locking | Must explicitly handle version semantics |
| Multiple bind sets | One WHERE affecting multiple rows |
| Usually convenient with domain methods | Suitable for uniform state transitions |
| Memory cost proportional to managed entities | No need to hydrate all affected entities |
| Batch size applies | JDBC batch size is not the primary factor |

## 14. Does Spring Data JPA saveAll() batch automatically?

A common misconception:

```java
invoiceRepository.saveAll(invoices);
```

You cannot conclude that Hibernate will issue a JDBC batch simply because the method is named `saveAll`. Spring Data typically loops over entities and calls persist/merge depending on new/existing detection. Batching depends on:

- Whether there is a shared transaction.
- Hibernate JDBC batch size.
- `IDENTITY` vs. `SEQUENCE`/assigned ID.
- INSERT/UPDATE ordering.
- SQL shape.
- Flush boundaries.
- Driver/database.
- Cascade relationships.

If each `save(...)` runs in its own transaction, batching across transactions will not form. If `saveAllAndFlush(...)` flushes right after the group, it can be useful to force SQL execution, but it can also end batches prematurely and does not fix identifier/mapping issues.

### 14.1. Check persistence state

`saveAll` may call `merge()` for entities with existing IDs or misclassified new/existing state. Merge can emit extra SELECTs/SQL or handle managed copies; benchmarks must include that cost.

When importing new entities, ensure proper new-state detection and an appropriate ID generation strategy if optimizing throughput.

## 15. How do the JDBC driver and DBMS affect batching?

Hibernate is only part of the pipeline. The JDBC driver decides how to execute the batch over the DBMS protocol.

### 15.1. PostgreSQL JDBC

The PostgreSQL JDBC driver has a common option `reWriteBatchedInserts=true` to optimize certain batch INSERTs into multi-VALUES form as supported by the driver.

Illustrative JDBC URL example:

```properties
spring.datasource.url=jdbc:postgresql://localhost:5432/shop?reWriteBatchedInserts=true
```

This option does not replace `hibernate.jdbc.batch_size`, nor does it guarantee rewriting every INSERT (generated keys, SQL shape, constraints, and driver version can restrict it). Benchmark and check the PostgreSQL JDBC documentation for your running version.

### 15.2. MySQL Connector/J

MySQL Connector/J has the `rewriteBatchedStatements` option in many versions, affecting whether the driver optimizes batches when possible.

```properties
spring.datasource.url=jdbc:mysql://localhost:3306/shop?rewriteBatchedStatements=true
```

Option names, behavior, and SQL rewrites depend on the driver version. Cases involving generated keys, ON DUPLICATE KEY, RETURNING, or mixed SQL shapes can behave differently. Do not blindly copy URL parameters across DBMSs.

### 15.3. Oracle, SQL Server, and other DBs

Each vendor's JDBC driver has its own batching mechanism and parameter/statement limits. Some drivers support array binding or other batch optimizations; there are also cases where batch insert is supported yet returned row counts differ from expectations.

Always verify on the actual DBMS/driver version of the deployment environment. Do not use a single H2 benchmark as proof of production throughput.

## 16. Batching and connection pools, transactions, locks

Batching can reduce round trips, but does not automatically guarantee short transactions.

If a job holds a connection for 20 minutes to write data:

- The connection pool loses a connection for the entire duration.
- The database may hold locks/undo/WAL for a long time.
- A transaction rollback can be heavy if the 10,000th batch fails.
- Other applications may block waiting for locks or exhaust the pool.

Batch size 50 is only a way of grouping JDBC operations, not a limit on transaction duration.

### 16.1. Chunk transactions if the domain permits

An import job can be split:

```text
File of 100,000 rows
  -> Chunk 1: transaction commit
  -> Chunk 2: transaction commit
  -> Chunk 3: transaction commit
  ...
```

However, when a chunk fails, previous chunks have already committed. You need:

- An idempotency key or upsert policy.
- Progress checkpoints.
- Retries with backoff.
- Defined duplicate handling.
- Detailed error logging for recovery.
- A business contract covering partial success.

Do not split transactions arbitrarily if business logic requires all data to commit or roll back together.

### 16.2. Ordering and deadlocks

`order_updates=true` can help multiple transactions acquire row locks in a consistent ID order, reducing certain deadlock scenarios. Nevertheless, you still need:

- Transactions as short as possible.
- Indexes supporting WHERE clauses/foreign keys.
- Avoiding reverse lock order in native SQL.
- Timeouts and retry strategies for deadlock/serialization failures.
- Inspecting DB lock graphs rather than inferring solely from JVM logs.

## 17. Performance: do not optimize only SQL statement count

A benchmark needs to separate:

1. Number of `persist()` calls/entities.
2. Number of INSERT/UPDATE SQL operations.
3. Number of JDBC `addBatch()` and `executeBatch()` calls.
4. Number of network round trips if measurable.
5. Total transaction, commit, and lock wait times.
6. CPU/memory of Hibernate flushing and ordering.
7. Throughput in rows/second.
8. Error, retry, and deadlock rates.

`hibernate.generate_statistics=true` helps inspect ORM metrics like entity inserts/updates and prepared statements. However, do not assume `prepareStatementCount` equals the exact number of `executeBatch()` calls; to count JDBC batch calls, use a datasource proxy/metrics or appropriate driver instrumentation.

### 17.1. SQL logging

Spring Boot + Hibernate 6:

```properties
logging.level.org.hibernate.SQL=DEBUG
spring.jpa.properties.hibernate.generate_statistics=true
```

With bind values in Hibernate 6:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind TRACE can expose personal data, card numbers, emails, or secrets, so enable it only under strict control. SQL logs often print the SQL template once or multiple times depending on the logger; this **does not prove** whether the driver rewrote the batch into a single wire operation.

### 17.2. Observing batches with a datasource proxy

A JDBC monitoring tool might show:

```text
Prepared SQL:
  insert into invoices (id, code, total) values (?, ?, ?)

addBatch calls: 50
executeBatch calls: 1
batch parameter sets: 50
```

This is an illustrative statistics format, not mandatory output from Hibernate. Specific tools/drivers may display different fields.

### 17.3. Controlled comparison benchmarks

Using the same dataset and environment:

| Configuration | Comparison goal |
|---|---|
| batch_size = 0 | Baseline without JDBC batching |
| batch_size = 20 | Impact of moderate batching |
| batch_size = 50 | Impact of larger batching |
| batch_size = 50 + order_inserts | Benefit of grouping INSERTs |
| batch_size = 50 + order_updates | Benefit of grouping UPDATEs |
| batch_size = 50 + both | Combined evaluation |

Reset DB state and warm up the JVM, measure multiple runs, and control triggers/indexes, transaction size, pool, caches, key generation, and network latency. If a benchmark changes multiple factors at once, speedups cannot be attributed solely to ordering.

## 18. Concrete illustration with two INSERT types

Suppose an application persists `Order` and `AuditEvent` interleaved:

```java
@Transactional
public void createOrders(int count) {
    for (int i = 0; i < count; i++) {
        entityManager.persist(
            new PurchaseOrder("PO-" + i)
        );
        entityManager.persist(
            new AuditEvent("ORDER_CREATED", i)
        );
    }
}
```

With both using IDs allocated before INSERT and uniform SQL shapes:

```text
Without insert ordering:
  Order, Audit, Order, Audit, Order, Audit

With ordering opportunity:
  Order, Order, Order, Audit, Audit, Audit
```

If AuditEvent uses `IDENTITY` or requires mandatory generated-value readback, results may differ from the example. If AuditEvent has an FK to PurchaseOrder, Hibernate must also keep foreign key relationships valid when ordering.

## 19. Illustration of UPDATE by primary key

Suppose three independent operations update account rows:

```java
Account a100 = em.find(Account.class, 100L);
Account a300 = em.find(Account.class, 300L);
Account a200 = em.find(Account.class, 200L);

a300.updateDisplayName("C");
a100.updateDisplayName("A");
a200.updateDisplayName("B");
```

In a single flush, `order_updates=true` can sort UPDATE actions by entity type and PK. It does not have to follow the setter call order 300 → 100 → 200. Identical SQL shapes create batching opportunities and a more consistent lock order.

However, this does not guarantee an `UPDATE` is emitted for every object: if the new value matches the old snapshot, dirty checking may skip the operation. With `@DynamicUpdate` and differing modified fields, SQL shapes can still differ despite sharing the same entity type.

## 20. Test properly instead of guessing

An integration test for batch insert can run on the target DBMS with an entity using sequence IDs:

```java
@Test
@Transactional
void persistsManyInvoices() {
    for (int i = 0; i < 100; i++) {
        entityManager.persist(
            new Invoice("INV-" + i)
        );
    }

    entityManager.flush();
    entityManager.clear();

    Long count = entityManager.createQuery(
        "select count(i) from Invoice i",
        Long.class
    ).getSingleResult();

    assertEquals(100L, count);
}
```

The test above only verifies that 100 rows were saved; it **does not by itself prove JDBC batching**. To verify batch efficiency, use datasource or driver metrics/instrumentation alongside specific Hibernate settings.

### 20.1. Testing optimistic locking with versioned batches

T1/T2 setup:

1. T1 reads invoice version 1.
2. T2 updates and commits version 2.
3. T1 modifies the old invoice along with many other invoices and flushes the batch.
4. Verify T1 receives the appropriate optimistic locking exception/rollback.

Test on a production-like DB/driver to ensure update counts through batching do not hide conflicts.

### 20.2. Testing FK/unique errors

Test parent–child mappings with NOT NULL FKs, and DELETE/INSERT scenarios reusing a unique key within the same flush. Results help decide whether explicit flush boundaries or business logic changes are needed rather than assuming `order_inserts` fixes everything automatically.

### 20.3. Testing throughput

Use a dataset large enough that JDBC overhead is significant. Record separately:

- Rows/second.
- Batch executions.
- Total elapsed time.
- DB CPU, WAL/redo.
- JVM memory.
- Lock waits and deadlocks.

At the same time, compare `IDENTITY` and `SEQUENCE` on a suitable schema if choosing an ID strategy for a write-heavy system.

## 21. Common mistakes

### 21.1. "Just setting batch_size=50 will group all 50 INSERTs"

False. They must share the same SQL shape, be compatible with Hibernate batching, driver, flush, and ID generation. Statements with different structures will not form a single batch.

### 21.2. "order_inserts=true guarantees insertion order matches Java order"

On the contrary, it gives Hibernate the opportunity to **change the order** to group operations. Do not rely on SQL insertion order to infer business order. To query in a stable order, use `ORDER BY` on a business field.

### 21.3. "order_updates=true cures all deadlocks"

False. It can reduce some lock-order deadlocks, but does not prevent triggers/FKs/native SQL or long transactions from causing deadlocks.

### 21.4. "saveAll() means one SQL statement"

False. `saveAll()` is a repository API; underneath there can be many persist/merge calls and many SQL executions. Nor does a JDBC batch necessarily become a single multi-VALUES SQL statement.

### 21.5. "@BatchSize helps batch INSERT/UPDATE"

False. Hibernate `@BatchSize` primarily controls batch fetching when reading lazy entities/collections via SELECT. It is completely different from `hibernate.jdbc.batch_size` for DML.

### 21.6. "IDENTITY batches identically to SEQUENCE"

Usually false with Hibernate ORM. IDENTITY requires retrieving the ID after INSERT, so standard insert batching is restricted. Measure per version/driver.

### 21.7. "With DynamicUpdate, all UPDATEs are lighter"

Not necessarily. Writing fewer columns can help, but varying SQL shapes hurts batching. Measure both statement/batch counts and DB execution cost.

### 21.8. "Flush is commit"

False. Flush synchronizes SQL within a transaction; commit completes the transaction. Flushing every 50 does not turn a 100,000-row transaction into 2,000 transactions.

### 21.9. "Enabling order_inserts automatically fixes mis-mapped foreign keys"

False. Owning sides, cascades, and FKs/nullability must be correct. Ordering does not replace valid relationship design.

### 21.10. "Bulk HQL UPDATE also obeys JDBC batch_size"

Not in the sense of N managed entity updates. Bulk HQL is usually direct set-based DML, with different semantics for callbacks, versions, and the persistence context.

### 21.11. "SQL log printed once means the database executed only once"

Not necessarily. Logging may print the prepared SQL template while multiple parameter sets are batched. Conversely, multiple log lines can still have driver optimizations. Check JDBC/DB metrics.

### 21.12. "Larger batches are always faster"

Not in every workload. Huge batches can increase memory, connection hold time, error/retry cost, timeouts, and DB resource contention. Benchmark multiple sizes.

## 22. Configuration decision table

| Context | Recommended consideration |
|---|---|
| Many entity INSERTs with same SQL shape | Enable JDBC batching, measure batch size |
| Interleaved INSERTs of multiple entity types | Consider `order_inserts=true` |
| Updating many managed entities of the same type | Consider `order_updates=true` |
| Concurrent updates on many rows, lock-order deadlocks | Consider sorting UPDATEs by PK alongside transaction design |
| Entity using IDENTITY | Revisit ID strategy if high INSERT throughput is needed |
| Entity using SEQUENCE | Batching opportunity, consider pooled sequence allocation |
| Using `@DynamicInsert`/`@DynamicUpdate` | Measure SQL shapes and batch fragmentation cost |
| Using `@Version` | Verify row counts/optimistic locking with driver |
| Parent–child cascades | Ensure owning side/FKs are correct, understand dependency order |
| Writing hundreds of thousands of entities | Chunked flush/clear, review transaction boundaries |
| SaveAll in Spring Data | Do not assume batching; check SQL/JDBC metrics |
| Uniform updates on massive row sets | Consider bulk HQL/Criteria UPDATE if lifecycle allows |
| DB supports driver rewrite | Benchmark driver settings separately from Hibernate batching |

## 23. Controlled implementation workflow

1. **Identify workload:** INSERT or UPDATE, number of entity types, number of SQL shapes, average transaction size.
2. **Check ID strategy:** if using IDENTITY, understand insert batching limits upfront.
3. **Enable moderate `hibernate.jdbc.batch_size`:** e.g., 20–50 as a starting point, not a fixed production value.
4. **Consider `hibernate.order_inserts`/`order_updates`:** enable when actions interleave or update the same type.
5. **Inspect SQL mapping:** `@DynamicInsert`, `@DynamicUpdate`, secondary tables, versioning, custom SQL.
6. **Verify FKs/uniques/cascades:** actual constraints and dependencies must be valid.
7. **Check flush points:** avoid flushing after every entity; flush/clear in chunks if needed.
8. **Review transaction scope:** distinguish JDBC batches from commits, design retries/idempotency.
9. **Check driver:** batching optimization options for the real DBMS.
10. **Measure JDBC batch calls and SQL execution plans:** not just `List.size()` or INSERT logs.
11. **Test concurrency:** optimistic locks, deadlocks, FK/unique violations.
12. **Controlled benchmark:** toggle settings individually to isolate what causes improvements.

```mermaid
flowchart TD
    A["Need to write many entities"] --> B{"Same SQL shape?"}
    B -- "No" --> C["Check mapping / dynamic SQL / multiple tables"]
    B -- "Yes" --> D{"ID known before INSERT?"}
    D -- "No, IDENTITY" --> E["INSERT batching usually restricted"]
    D -- "Yes" --> F["Enable appropriate JDBC batch_size"]
    F --> G{"Actions interleave across types?"}
    G -- "Yes" --> H["Consider order_inserts/order_updates"]
    G -- "No" --> I["Measure current batching"]
    H --> J["Check FK, version, flush, driver"]
    I --> J
    C --> K["Measure SQL / query shape"]
    E --> K
    J --> L["Benchmark + integration tests"]
    K --> L
```

## 24. Conclusion

**JDBC batching capability depends on much more than setting a `batch_size` value.** Hibernate can only group compatible pending operations, typically INSERTs/UPDATEs sharing the same SQL statement shape. Action ordering determines whether those operations sit adjacent to each other or are split into many small batches.

- `hibernate.jdbc.batch_size` sets the batch size.
- `hibernate.order_inserts=true` helps group compatible INSERTs while still respecting data dependencies.
- `hibernate.order_updates=true` helps group UPDATEs by entity type/identifier, sometimes reducing deadlocks through a more consistent lock order.
- `IDENTITY`, `@DynamicInsert`, `@DynamicUpdate`, multi-table mappings, versioned updates, early flushes, and driver behavior can limit batching.
- `flush` is not `commit`; `saveAll` does not automatically guarantee batching; `@BatchSize` is for SELECT fetching.
- Bulk DML and JDBC entity batching are **two different mechanisms** with different impacts on lifecycle, versioning, and the persistence context.

The sustainable approach is to choose settings based on your mapping and workload, then **measure actual JDBC executeBatch counts, throughput, SQL plans, and correctness** on the real DBMS instead of inferring from `persist()` or `saveAll()` call counts.

### References

- [Hibernate ORM User Guide — JDBC batching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#batch) — `hibernate.jdbc.batch_size`, `hibernate.order_inserts`, `hibernate.order_updates`, persist batching, and session processing.
- [Hibernate ORM User Guide — Flushing](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#flushing) — ActionQueue, flush order, and transaction synchronization.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — Session, annotations, identifier generators, and batching APIs by version.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity lifecycle, persistence context, transactions, optimistic locking, and flush semantics.
- [PostgreSQL JDBC Documentation](https://jdbc.postgresql.org/documentation/) — batching/reWriteBatchedInserts by driver version.
- [MySQL Connector/J Documentation](https://dev.mysql.com/doc/connector-j/en/) — batching/rewriteBatchedStatements and driver configuration.

**Version note:** behavior and defaults of certain settings, identifier generation, and batch row counts can differ across Hibernate 5.x, 6.x, 7.x and driver/database versions. Consult the documentation for your exact release and verify empirically before changing production configurations.
