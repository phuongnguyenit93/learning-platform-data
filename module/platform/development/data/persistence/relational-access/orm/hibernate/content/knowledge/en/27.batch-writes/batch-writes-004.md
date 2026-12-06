# How Identifier Generation Strategies Affect INSERT Batching in Hibernate

## 1. The problem: saving many entities yet vastly different speeds

Suppose an inventory import system receives 10,000 products and needs to write them to the database. The code may look very simple:

```java
for (Product product : incomingProducts) {
    entityManager.persist(product);
}
```

However, execution time does not depend solely on entity count. It also depends on **how Hibernate generates primary keys (identifiers)**, when the ID value must be known, the ability to group INSERTs at the JDBC layer, SQL ordering, and the number of database round trips.

Two entities with the same business columns, the same record count, the same transaction, and the same `hibernate.jdbc.batch_size` configuration can exhibit vastly different performance if one uses `GenerationType.IDENTITY` while the other uses `GenerationType.SEQUENCE` with pooled ID allocation.

**Core focus of this lesson:** choosing an identifier generation strategy can force Hibernate to send individual INSERTs one by one, or allow Hibernate to know IDs upfront, defer INSERTs until flush, and group statements of the same type into JDBC batches.

### 1.1. Distinguishing three concepts

**Identifier generation** is how an entity acquires its primary key value, such as from an identity column, database sequence, table generator, UUID, or application assignment.

**JDBC insert batching** is Hibernate placing multiple SQL operations with compatible structure into a group of `PreparedStatement.addBatch()` calls followed by `executeBatch()`. The goal is typically to reduce overhead and database round trips.

**Set-based bulk insert** is when the database executes a single SQL command for many rows, such as `INSERT INTO ... SELECT ...` or a single `INSERT ... VALUES (...), (...), ...`. It is not synonymous with JDBC batching. A JDBC driver may optimize/rewrite a batch into multi-VALUES form depending on configuration, but the application should not assume that happens automatically.

A rule of thumb to remember:

```text
ID Strategy
       |
       v
Is the ID known before INSERT?
       |
       +-- No, ID only exists after INSERT -> may need immediate INSERT
       |                                   -> hard to batch JDBC INSERTs
       |
       +-- Yes -> Hibernate can wait until flush
                  -> group INSERTs with same SQL into batches
```

This is a conceptual diagram. Actual decisions also depend on Hibernate version, generator, dialect, flush mode, relationship graph, and JDBC driver.

## 2. How does JDBC batching work?

### 2.1. 100 INSERTs does not automatically mean Hibernate calls the database 100 times

If JDBC batching is enabled, Hibernate can prepare one INSERT statement and sequentially add multiple parameter sets to the batch:

```java
PreparedStatement ps = connection.prepareStatement(
        "insert into products (id, sku, name) values (?, ?, ?)"
);

for (ProductData item : items) {
    ps.setLong(1, item.id());
    ps.setString(2, item.sku());
    ps.setString(3, item.name());
    ps.addBatch();
}

ps.executeBatch();
```

This is illustrative JDBC, not how you write a repository when Hibernate manages persistence. The point is that the SQL text can stay the same while the bind values vary.

In Hibernate, the typical way is:

```java
for (Product product : products) {
    entityManager.persist(product);
}
```

At flush time, Hibernate organizes database operations through an action queue and can use JDBC batching if configuration and mappings permit.

### 2.2. Basic configuration

Example Hibernate configuration:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
```

- `hibernate.jdbc.batch_size=50`: allows Hibernate to group up to about 50 compatible JDBC operations in one batch; this is not a guarantee that every batch reaches 50.
- `hibernate.order_inserts=true`: allows Hibernate to sort INSERTs to increase grouping of statements of the same type, within ordering and relationship constraints.
- Without configuring a valid batch size greater than 0, standard JDBC batching cannot be expected to activate automatically.
- In some environments, properties are passed as `jakarta.persistence.jdbc.*` or Hibernate properties in `persistence.xml`; the batch size property name remains a Hibernate property.

Example `persistence.xml`:

```xml
<properties>
    <property name="hibernate.jdbc.batch_size" value="50"/>
    <property name="hibernate.order_inserts" value="true"/>
</properties>
```

Batch size should be chosen based on workload, driver, database, statement limits, and memory; 50 is just an example value.

### 2.3. Batching requires compatible statements

Hibernate usually groups operations sharing the same SQL statement shape. If the queue alternates across multiple entity types:

```text
INSERT Product
INSERT Category
INSERT Product
INSERT Category
INSERT Product
```

grouping potential can be lower than the order:

```text
INSERT Product
INSERT Product
INSERT Product
INSERT Category
INSERT Category
```

`hibernate.order_inserts` can improve this, but cannot "patch around" an IDENTITY generator or all FK dependencies.

### 2.4. A batch may still show multiple INSERT lines in logs

When `hibernate.show_sql` is enabled, learners often see hundreds of INSERT lines and conclude batching is off. That conclusion is **insufficiently grounded**: SQL logs show statements being prepared/executed, not necessarily each `addBatch` and `executeBatch` call. To confirm batching, measure JDBC executions/batches or use appropriate driver/datasource-level logging.

## 3. Why does Hibernate need to know the ID?

Hibernate identifies a managed entity by its entity type and identifier. Within the persistence context, the ID must be determined to manage the identity map, FK links, cascades, flush ordering, and entity state.

Example:

```java
PurchaseOrder order = new PurchaseOrder();
entityManager.persist(order);

OrderLine line = new OrderLine();
line.assignOrder(order);
entityManager.persist(line);
```

If the primary key `order.id` only appears when the database executes the INSERT, Hibernate may need to INSERT order to obtain the ID before writing lines containing the FK. If the ID is already generated upfront (sequence preallocation, UUID, or assigned ID), Hibernate can queue many INSERTs in the action queue and flush them in an appropriate order.

This explains why **when the identifier becomes available** directly affects when SQL INSERTs must be sent.

## 4. GenerationType.IDENTITY: convenient yet often breaks JDBC INSERT batching

### 4.1. How IDENTITY works

`IDENTITY` uses a database mechanism that generates the key upon row INSERT, such as an identity column or auto-increment.

Entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String code;

    protected PurchaseOrder() {}

    public PurchaseOrder(String code) {
        this.code = code;
    }

    public Long getId() { return id; }
}
```

Illustrative DDL on PostgreSQL:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    code VARCHAR(100) NOT NULL
);
```

With IDENTITY, Hibernate does not know the exact ID until the database processes the INSERT. The provider usually must send the INSERT early and retrieve the generated key via JDBC or a dialect-specific SQL mechanism.

### 4.2. Illustrative behavior

```java
for (int i = 0; i < 100; i++) {
    entityManager.persist(
        new PurchaseOrder("PO-" + i)
    );
}
```

Even with:

```properties
hibernate.jdbc.batch_size=50
```

Hibernate in a typical IDENTITY setup **cannot group IDENTITY-generated INSERTs into JDBC batches the way it does with pre-known IDs**. The Hibernate guide explicitly describes how IDENTITY-style identifier generators disable insert batching for those entities.

The SQL may look like:

```sql
INSERT INTO purchase_orders (code) VALUES (?);
-- Receive generated id for the first entity.

INSERT INTO purchase_orders (code) VALUES (?);
-- Receive generated id for the second entity.

INSERT INTO purchase_orders (code) VALUES (?);
-- Continue...
```

There are still 100 INSERTs, and each ID must be retrieved after its corresponding INSERT. Do not set batch size=50 and assume Hibernate will perform two JDBC batches.

### 4.3. "Sending INSERT early" does not mean every persist always INSERTs immediately

Exact SQL timing can depend on transaction state, flush mode, and Hibernate version. Some cases may defer identity operations until flush. More importantly, **having to retrieve the generated ID from the INSERT** usually prevents Hibernate from grouping IDENTITY INSERTs via standard JDBC batching.

This is guidance on common Hibernate mechanics, not a claim that no provider or future version could ever support any insert-returning/batching technique.

### 4.4. When is AUTO_INCREMENT/IDENTITY suitable?

IDENTITY still has advantages:

- Simple schema understood across many databases.
- The database assigns keys directly, avoiding managing separate sequence objects on systems without sequence support.
- Fits write flows with few records per transaction.
- No need to configure allocation pools or coordinate sequence increments.

If an application creates only one order at a time, the cost of lacking batching may be negligible. If importing hundreds of thousands of rows, IDENTITY can become a throughput bottleneck.

### 4.5. order_inserts does not fix the IDENTITY limitation

Enabling:

```properties
hibernate.order_inserts=true
hibernate.jdbc.batch_size=50
```

can help group INSERTs of other entities with pre-known IDs; it **does not cause IDENTITY to be generated before INSERT**. Thus `order_inserts` cannot be treated as a workaround for choosing an appropriate generator.

## 5. GenerationType.SEQUENCE: knowing the ID before INSERT

### 5.1. Basic mechanism

A database sequence is a number-generating object independent of row INSERTs. Hibernate can query the sequence to obtain IDs **before** writing entities.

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

    @Column(nullable = false)
    private String code;

    protected PurchaseOrder() {}

    public PurchaseOrder(String code) {
        this.code = code;
    }

    public Long getId() { return id; }
}
```

Illustrative PostgreSQL DDL:

```sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1
    INCREMENT BY 50;

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    code VARCHAR(100) NOT NULL
);
```

**Important note:** the DDL example above illustrates pooled allocation with a matching optimizer. Sequence increment, allocation size, and optimizer configuration must be mutually compatible. Do not copy `INCREMENT BY 50` into every database while ignoring your project's Hibernate schema generation/validation and generator configuration.

### 5.2. Processing flow

```text
Hibernate needs an ID for PurchaseOrder
            |
            v
Fetch or allocate ID from database sequence
            |
            v
ID already known in Java before INSERT
            |
            v
persist(entity) -> place INSERT into action queue
            |
            v
flush -> order/group INSERTs into batches
            |
            v
Database receives INSERTs with bound IDs
```

Illustrative SQL:

```sql
-- May issue a query to fetch sequence value.
SELECT nextval('purchase_order_seq');

-- INSERTs already have IDs as bind parameters.
INSERT INTO purchase_orders (id, code) VALUES (?, ?);
INSERT INTO purchase_orders (id, code) VALUES (?, ?);
INSERT INTO purchase_orders (id, code) VALUES (?, ?);
```

Hibernate has the opportunity to group INSERTs because it does not need to wait for the database to return an ID from each INSERT.

### 5.3. SEQUENCE enables batching, but does not guarantee it

Using SEQUENCE solves one major barrier: the ID can be determined before INSERT. However, batching still requires:

- `hibernate.jdbc.batch_size` enabled.
- Multiple compatible INSERTs occurring within a flush interval.
- Driver/dialect and Hibernate batching support.
- No other special generator/SQL requiring per-row execution.
- Entity/association ordering allowing sensible statement grouping.

Accurately stated: **SEQUENCE generally creates favorable conditions for JDBC INSERT batching**, not that SEQUENCE automatically turns every insert into a batch.

## 6. Sequence allocationSize: reducing ID-fetching cost, not just grouping INSERTs

### 6.1. allocationSize=1

Example:

```java
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "order_id_seq",
    allocationSize = 1
)
```

Without pooled ID allocation, Hibernate generally has to query the database sequence for every ID:

```text
Fetch ID 1 from sequence
Fetch ID 2 from sequence
Fetch ID 3 from sequence
...
Then INSERTs can still be JDBC batched
```

Because the ID is known before INSERT, **`allocationSize=1` does not itself disable JDBC INSERT batching**. However, it adds many database round trips for IDs, which can hurt throughput even when the INSERT portion is batched.

### 6.2. allocationSize greater than 1

Example:

```java
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "order_id_seq",
    allocationSize = 50
)
```

Hibernate can use a **pooled optimizer** to fetch a range of values from the sequence and allocate multiple IDs in the JVM from the pool. In a properly coordinated setup, 100 entities might need roughly two block allocations instead of 100 `nextval` calls.

This is a **qualitative illustration**: the exact number of sequence calls depends on the optimizer (`pooled`, `pooled-lo`, etc.), initial sequence value, pool state, Hibernate version, and number of application instances.

### 6.3. Two independent batching layers

Suppose there are 100 orders:

- JDBC batch size: 25.
- Sequence allocation size: 50.
- Compatible entity insert SQL.
- No special association breaking the batch.

Conceptual execution path:

```text
100 entities
  |
  +-- Obtain IDs:
  |      using pooled sequence, ~2 block allocations
  |
  +-- INSERT:
         ~4 JDBC batches, up to 25 rows each
```

**Do not equate allocationSize with jdbc.batch_size**:

- `allocationSize` controls **ID allocation**.
- `hibernate.jdbc.batch_size` controls **grouping JDBC operations**.

You can have `allocationSize=50` and `jdbc.batch_size=0`: few ID fetches, yet INSERTs are not batched. Conversely, `allocationSize=1` and `jdbc.batch_size=50`: INSERTs can be batched, yet every entity still fetches its ID separately.

### 6.4. Pooled optimizer and sequence increment

Optimizers like pooled or pooled-lo keep blocks of IDs in the JVM. To prevent duplicate ID allocation, Hibernate's ID generator and the database sequence must agree on the step size.

A mapping:

```java
@SequenceGenerator(
    name = "order_seq_gen",
    sequenceName = "order_id_seq",
    allocationSize = 50
)
```

must not be paired carelessly with an existing sequence having `INCREMENT BY 1` assuming every strategy is safe. Hibernate has mismatch checks in many configurations; schema validation may throw an error, or the generator must be configured appropriately.

When managing the database with Flyway/Liquibase, keep sequence DDL, allocationSize, and optimizer synchronized. With multiple application instances, they must use compatible strategies so each instance receives non-overlapping ID ranges.

### 6.5. Gaps are normal

If a JVM pre-allocates a block of 50 IDs, uses only 13, and crashes, the remaining IDs in that block may be skipped. Database sequences in general can also leave gaps due to rollbacks or caching. **Primary keys are not contiguous numbers to display to customers**.

If business logic requires gapless document numbers, design a separate numbering mechanism meeting legal/business rules; do not abuse the primary key generator to guarantee continuity.

## 7. GenerationType.TABLE: can pre-allocate IDs, yet often causes contention

When database sequences are unavailable, Jakarta Persistence supports table generators: using a table to store ID allocation values.

Example:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(
        strategy = GenerationType.TABLE,
        generator = "order_table_gen"
    )
    @TableGenerator(
        name = "order_table_gen",
        table = "id_generators",
        pkColumnName = "generator_name",
        valueColumnName = "next_value",
        pkColumnValue = "purchase_order",
        allocationSize = 50
    )
    private Long id;

    private String code;
}
```

The generator table might contain:

| generator_name | next_value |
|---|---:|
| purchase_order | 1501 |
| invoice | 801 |

Hibernate must read/update the allocation value in this table using an appropriate synchronization/locking mechanism. With multiple threads or multiple nodes requesting IDs, the generator table can become a point of contention.

### 7.1. Can TABLE do JDBC INSERT batching?

Yes, potentially: because Hibernate usually determines IDs via the generator table before inserting the entity. Hence business INSERTs **can** be grouped into JDBC batches.

However, overall throughput is affected by ID acquisition:

- SELECT/UPDATE or lock operations on the generator table.
- Transaction/lock contention.
- Frequency of block allocations.
- System load with concurrent instances.

A large `allocationSize` reduces hits to the generator table, but does not eliminate contention entirely. If the database has native sequences, sequences are usually a better choice for write-heavy workloads.

### 7.2. TABLE is not a business table

`id_generators` only manages ID allocation values, not the order table. Batching INSERTs into `purchase_orders` does not turn generator-table update operations into the same batch.

## 8. UUID or application-generated IDs: identifiers known before INSERT

### 8.1. UUID generated prior to writing

Jakarta Persistence 3.1 introduced `GenerationType.UUID`; Hibernate also has its own tools such as `@UuidGenerator` depending on version.

Example:

```java
@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false, unique = true)
    private String sku;
}
```

In common application-side UUID generation, the ID is known before INSERT, so Hibernate can group JDBC INSERTs if other batching conditions are satisfied.

**Do not infer that every UUID column batches by default.** If the UUID is actually generated in the database at INSERT time via a default function and Hibernate must read back the generated key, the mechanism can resemble a post-INSERT generated ID. Check the actual generator.

### 8.2. Assigned ID: application assigns the ID directly

```java
@Entity
@Table(name = "warehouse_items")
public class WarehouseItem {
    @Id
    private String id;

    private String sku;

    protected WarehouseItem() {}

    public WarehouseItem(String id, String sku) {
        this.id = id;
        this.sku = sku;
    }
}
```

```java
WarehouseItem item = new WarehouseItem("WH-00001", "SKU-123");
entityManager.persist(item);
```

Since the ID is already supplied, Hibernate does not need to issue an INSERT to receive a key. Batching can work as configured.

However, assigned IDs carry other responsibilities:

- The application must guarantee uniqueness and handle collisions.
- ID ordering and index design affect B-tree locality/fragmentation.
- Business IDs can change or contain sensitive data; do not make them PKs purely for batching.
- When using repository APIs with `merge`/`saveOrUpdate` mechanics to detect entity existence, unnecessary SELECTs may occur; when explicitly creating new entities, `persist` usually expresses the intent properly.

### 8.3. Random UUIDs and index performance

Random UUID v4 values can increase index write overhead compared to monotonically increasing integers in some schemas/indexes. UUIDs are convenient when generated across independent nodes, yet come with storage and locality trade-offs depending on database/type.

Look at the overall goal: **adding JDBC batching capability does not guarantee UUIDs are faster than a pooled sequence**. If using UUIDs for distributed IDs, compare index size, INSERT throughput, backups, replication, and how the database stores UUIDs.

## 9. GenerationType.AUTO is not a promise of batching

`GenerationType.AUTO` lets the persistence provider choose a suitable strategy. With Hibernate, the choice depends on the Java identifier type, dialect, generator mapping, and version.

Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
```

You cannot conclude for certain that AUTO will always use IDENTITY, or always use SEQUENCE, or batch across all databases. To optimize insert throughput, **confirm which generator is selected** via mapping, metadata, and SQL logs.

If explicit control is needed, explicitly configure `SEQUENCE` on sequence-capable databases with a suitable allocation size. Do not blindly change AUTO to SEQUENCE when production data/schema already exists; plan a proper migration.

## 10. Comparing the strategies

| ID Strategy | ID available before INSERT? | Hibernate JDBC INSERT batching potential | Trade-offs |
|---|---|---|---|
| `IDENTITY` | Usually no, needs INSERT to learn key | **Usually no** for entities using identity generator | Simple, but restricts write grouping |
| `SEQUENCE`, allocationSize=1 | Yes, usually fetches sequence per ID | **Possible** | Adds many sequence round trips |
| `SEQUENCE`, large/pooled allocationSize | Yes, block allocation | **Possible**, usually favorable | Requires aligned increment/optimizer; has gaps |
| `TABLE` generator | Yes, from ID table | **Possible** | Lock/contention on generator table |
| Application-generated UUID | Yes | **Possible** | ID/index size, key locality |
| Assigned ID | Yes | **Possible** | Application responsible for assigning IDs |
| `AUTO` | Depends on actual generator | **Depends** | Dependent on provider/dialect/version |

The table above describes **JDBC INSERT batching for the entity being persisted**, not the general speed of each PK type across all databases.

## 11. Quantitative example: 100 INSERTs, batch size 25

Assume exactly 100 new entities, one INSERT type, one transaction, and no extra statements from cascades or lifecycle callbacks. This is an illustrative model to highlight differences, **not a guarantee of database round-trip counts**.

| Mapping | Pre-INSERT ID fetches | INSERT executions | Observable batch executions |
|---|---|---|---|
| IDENTITY | ID received after each INSERT | 100 INSERTs | Typically 100 unbatched insert operations |
| Non-pooled SEQUENCE | ~100 sequence requests | 100 INSERTs | Possibly ~4 JDBC batches × 25 |
| Pooled SEQUENCE, allocationSize=50 | ~2 block allocations in simple conditions | 100 INSERTs | Possibly ~4 JDBC batches × 25 |
| Assigned ID or pre-generated UUID | No DB ID fetch per row | 100 INSERTs | Possibly ~4 JDBC batches × 25 |

**Points to read carefully:**

- All still create **100 rows**; JDBC batching does not reduce the number of rows inserted.
- "4 batches" means 4 JDBC batch dispatches under ideal settings, not that the database necessarily receives exactly four network packets.
- Drivers can rewrite SQL batches or communicate with the server in their own way.
- Hibernate can split batches when statement shapes change, other entities interleave, or flush boundaries shift.
- Block allocation counts for a pooled sequence depend on pool/optimizer; do not treat the number 2 as invariant.
- Databases and drivers can differ in instrumentation for prepared statements, execution calls, and network round trips.

## 12. Configuring Hibernate so JDBC batching actually occurs

In a simple persistence unit:

```xml
<persistence-unit name="inventoryPU" transaction-type="RESOURCE_LOCAL">
    <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

    <properties>
        <property name="hibernate.jdbc.batch_size" value="50"/>
        <property name="hibernate.order_inserts" value="true"/>
        <property name="hibernate.generate_statistics" value="true"/>
    </properties>
</persistence-unit>
```

The XML example highlights only batching properties; a real persistence unit needs datasource/JDBC connectivity, entity discovery or class registration, dialect/schema management, and other environment-specific settings.

### 12.1. What batch_size is good?

Common numbers used for testing are 20, 30, 50, 100, yet **there is no single universal optimal batch size**:

- Small batches: less memory, more group dispatches.
- Large batches: can reduce overhead, yet increase memory, parameter handling, and resource hold times.
- Wide rows/BLOBs can make very large batches inefficient.
- Drivers/databases have their own limits and optimizations.
- A transaction with many entity types can produce smaller batches than configured.

Choose the value through benchmarks using production-like data.

### 12.2. Session-level batch size

In Hibernate 6, `Session` may provide APIs like `setJdbcBatchSize(int)` to adjust batch size on a specific session, if supported by your version.

```java
Session session = entityManager.unwrap(Session.class);
session.setJdbcBatchSize(50);
```

This is a Hibernate-specific API, not a standard `EntityManager` API. Use it only when your architecture and version fit; unnecessary if the global batch size configuration already suffices.

### 12.3. order_inserts and FK dependencies

Enabling `hibernate.order_inserts=true` can group INSERTs by entity type/PK to create longer batches. However, Hibernate must still preserve ordering required by FKs, cascades, or other constraints. Do not assume SQL will align strictly with Java `persist` order.

If you need a guaranteed business sequence for document numbers or auditing, do not rely on action queue order or generated ID order instead of a transaction/business sequence.

## 13. Bulk import pattern with pooled SEQUENCE

### 13.1. Entity

```java
package com.example.inventory;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "inventory_item_id_gen"
    )
    @SequenceGenerator(
        name = "inventory_item_id_gen",
        sequenceName = "inventory_item_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false, precision = 16, scale = 2)
    private BigDecimal price;

    protected InventoryItem() {}

    public InventoryItem(String sku, BigDecimal price) {
        this.sku = sku;
        this.price = price;
    }

    public Long getId() { return id; }
}
```

If managing DDL manually, create `inventory_item_id_seq` with an increment/optimizer compatible with Hibernate's configuration. Sequence names, dialects, and schemas may differ when running on H2, PostgreSQL, Oracle, or other databases.

### 13.2. Transaction and windowed flush/clear

Java SE example using a resource-local transaction:

```java
public void importItems(
        EntityManagerFactory emf,
        List<ItemInput> inputs
) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    final int flushWindow = 250;

    try {
        tx.begin();

        for (int i = 0; i < inputs.size(); i++) {
            ItemInput input = inputs.get(i);

            InventoryItem item = new InventoryItem(
                input.sku(),
                input.price()
            );

            em.persist(item);

            if ((i + 1) % flushWindow == 0) {
                em.flush();
                em.clear();
            }
        }

        em.flush();
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

Input DTO:

```java
public record ItemInput(
        String sku,
        BigDecimal price
) {}
```

In this example:

- `hibernate.jdbc.batch_size=50` can group INSERTs into batches of up to 50.
- `flushWindow=250` caps how many managed entities accumulate before flush/clear.
- Every 250 items, Hibernate flushes pending INSERTs and clears the persistence context.
- All INSERTs remain in one overarching transaction until `commit`.
- `em.flush()` after the loop handles the final items not divisible by 250.
- `em.clear()` turns previous entities into detached entities; do not continue operating on them as managed entities without explicitly reattaching.

**flushWindow and batch_size are two different parameters.** Setting flushWindow=250 does not mean Hibernate forms a single 250-item JDBC batch. With batch_size=50, a 250-item window can be split into multiple smaller JDBC batches.

### 13.3. Why clear periodically?

The persistence context retains managed entities and snapshots to support dirty checking, cascades, and the identity map. Persisting 500,000 entities in one transaction without clearing can grow memory drastically even while JDBC batching is active.

`flush()` pushes changes to the database; `clear()` releases entity state management in the context. When using parent-child associations, be careful: clearing a parent too early can leave new entities referencing a detached parent; the flush/clear strategy must fit the object graph lifecycle.

### 13.4. Flush is not commit

`em.flush()` instructs Hibernate to synchronize SQL with the database within the transaction; it **does not** commit automatically. If the transaction rolls back, flushed INSERTs usually roll back as well per transaction and database rules.

If the goal is to split commits into smaller transactions to reduce transaction logs/locks, that is a different design, with trade-offs regarding atomicity and partial failure. Do not confuse `flush/clear` with splitting transactions.

### 13.5. Do not expect IDENTITY to benefit like SEQUENCE

Changing the entity above to:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

and keeping the same import loop, batch size, and flush/clear still **does not eliminate IDENTITY's need to receive the ID after every INSERT**. Windowed flushing can help memory/lifecycle, but does not restore JDBC INSERT batching for an identity generator.

## 14. Parent-child, cascades, and INSERT order

### 14.1. IDENTITY parent, SEQUENCE child

Example: PurchaseOrder has many OrderLines:

```java
@Entity
class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(
        mappedBy = "purchaseOrder",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();
}

@Entity
class OrderLine {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "order_line_gen"
    )
    @SequenceGenerator(
        name = "order_line_gen",
        sequenceName = "order_line_seq",
        allocationSize = 50
    )
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "purchase_order_id", nullable = false)
    private PurchaseOrder purchaseOrder;
}
```

When persisting an order and cascading to lines, Hibernate generally needs `purchase_order.id` to bind the FK on the lines. Because order uses IDENTITY, Hibernate may have to INSERT the parent early; line INSERTs using SEQUENCE still **have the potential** to be batched if the action queue has enough statements of the same type.

This shows batching depends on **each entity mapping and relationship**, not just a single annotation on the aggregate root.

### 14.2. Both parent and child SEQUENCE

If both obtain IDs prior to INSERT, Hibernate can queue insert actions for multiple parents and children and execute them in a safe FK order. Enabling `order_inserts` can improve grouping by entity type, though the extent still depends on order and constraints.

Do not deduce that having pre-known IDs for both entities allows inserting children before parents in every database. FKs must still be satisfied.

### 14.3. Bidirectional relationships: remember the owning side

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.setPurchaseOrder(this);
}
```

The `@ManyToOne` side usually holds the FK and is the owning side. Adding only to the inverse collection without setting the FK properly can cause INSERTs missing the FK or extra UPDATEs. Batching does not fix relationship mapping errors.

### 14.4. Cascades can interleave multiple statement shapes

A loop of `persist(order)` can add Order, OrderLine, Shipment, AuditRecord, etc., into the action queue. Each entity has its own generator, table, and constraints. One entity using IDENTITY in the middle of the graph can force part of the SQL to execute early, creating extra batch boundaries.

Optimization should start from measuring the actual statements of the use case, not just looking at the batch size in config.

## 15. Scenarios that fragment batches

### 15.1. INSERTing into different tables

Two statements:

```sql
INSERT INTO products (id, sku) VALUES (?, ?);
INSERT INTO categories (id, name) VALUES (?, ?);
```

cannot be grouped into the same JDBC PreparedStatement batch because their SQL texts differ.

### 15.2. Dynamic insert

If `@DynamicInsert` is used, Hibernate may generate SQL containing only the columns needing writes for each entity. When entities have varying combinations of null/populated columns, SQL texts differ, splitting into multiple batch groups.

```java
@DynamicInsert
@Entity
class Product {
    // ...
}
```

Do not automatically enable `@DynamicInsert` thinking it always makes inserts faster. It can reduce columns written yet increase statement shape count, hurting batch efficiency. Benchmark with real data.

### 15.3. Secondary tables and entity inheritance

An entity mapping `@SecondaryTable` or an inheritance strategy may require multiple INSERT statements for a single logical entity. Those statements target different tables and may have dependencies. Batching can work within compatible groups, but cannot merge all SQL into one batch.

### 15.4. Flushing inside the loop

```java
for (Product p : products) {
    em.persist(p);
    em.flush(); // Each flush can cut off the chance to group multiple INSERTs.
}
```

If every flush has only a single INSERT of that type, batch size=50 will not produce large batches. Flush in sufficiently large windows when memory and domain rules permit.

### 15.5. Queries between persist operations

In FlushMode.AUTO, a query can cause Hibernate to flush before running to ensure consistency per query spaces/semantics. If a persist loop occasionally runs queries, batches can execute prematurely.

Do not recklessly change flush mode to "dodge" SQL; flush mode is a decision about the correctness of data queried within the transaction.

### 15.6. Constraints, triggers, and generated columns

Unique constraints, FKs, triggers, generated columns, or insert-returning requirements can make write performance vary. A failing batch may report an exception at `executeBatch`/flush/commit time; the failing row index is not always as clear as per-row INSERTs. Design transaction retries/idempotency and proper exception handling.

## 16. Verifying whether Hibernate is truly batching

### 16.1. SQL logs are only an indicator

You can enable in development:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
hibernate.generate_statistics=true
```

Or use your logging backend for Hibernate SQL/bind categories. Do not unconditionally enable bind logs containing PII/secrets in production.

SQL logs show which SQL appeared; **they are not enough to confirm how each JDBC batch executed**.

### 16.2. Hibernate Statistics

Example:

```java
SessionFactory sessionFactory =
        entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();
stats.setStatisticsEnabled(true);
stats.clear();

// Run the import use case to measure.

long insertedEntities = stats.getEntityInsertCount();
long preparedStatements = stats.getPrepareStatementCount();

System.out.println("entities inserted = " + insertedEntities);
System.out.println("prepared statements = " + preparedStatements);
```

`getEntityInsertCount()` shows the number of inserted entities, not the number of JDBC batches. `getPrepareStatementCount()` is the number of prepared statements, which also **does not automatically equal network round-trips or executeBatch calls**. Depending on Hibernate version, session metrics logs may show batch execution time/count stats; use a datasource proxy/JDBC instrumentation to count `addBatch`/`executeBatch` when solid evidence is needed.

SessionFactory-scoped statistics can be skewed if other requests/tests run concurrently; isolate the workload when measuring.

### 16.3. Measuring the right things

A good benchmark should record:

- Number of new entities and row size.
- Generator strategy and allocationSize.
- `jdbc.batch_size` and `order_inserts` configuration.
- Number of sequence calls, INSERT statements, and JDBC batch executions.
- Total transaction time and throughput in rows/s.
- Database CPU/IO, locks, WAL/redo logs, connection pool.
- Actual batch sizes and how many batches were cut short by statement changes.
- Memory/GC and persistence context size.

Run at least two configurations on the same machine/dataset, with warm-up and proper data resets. Do not compare 1,000 IDENTITY records on a remote database against 1,000 SEQUENCE records on an embedded database and conclude the difference is due to ID strategy.

### 16.4. Inspecting sequence SQL

On PostgreSQL, you may see:

```sql
select nextval('inventory_item_id_seq');
```

With a non-pooled sequence, this may appear nearly once per entity; with a pooled optimizer, call counts can drop significantly. Exact SQL depends on dialect and Hibernate.

### 16.5. Testing each mapping separately

An integration test can create 200 entities under each strategy in a transaction, flush, and use a datasource proxy to count:

1. Bound INSERT statements.
2. `executeBatch` count and batch sizes.
3. Sequence access count.
4. Execution time and memory.
5. Final row count in the database.

When tests involve caches or multiple threads, isolate measurements. With IDENTITY, expect not to see the same JDBC INSERT batching as SEQUENCE; if the provider/driver has a special mechanism, document it as a property of the current stack.

## 17. Constraints when migrating from IDENTITY to SEQUENCE

Changing a generator is not just editing an annotation.

### 17.1. The database must support sequences

Not every database supports sequences in the same way. If the dialect/database lacks support, `GenerationType.SEQUENCE` may not be usable as expected. `TABLE` or assigned IDs may be alternatives, each with its own trade-offs.

### 17.2. Synchronizing the sequence with existing data

Suppose a table's highest ID is 5,000. When switching to a sequence, ensure the next ID does not collide with already-used values. In PostgreSQL, adjusting the sequence can be based on `setval(...)`, though the exact script depends on sequence name, increment, optimizer, and active writes.

Do not run a migration assuming the sequence starts at 1 on a database already containing data.

### 17.3. Synchronizing allocationSize and DDL

If a mapping uses `allocationSize=50`, the DB sequence and optimizer must match. Systems running old/new node versions concurrently during rollout need a safe rollout plan; two incompatible generators can allocate duplicate IDs or cause schema validation failures.

### 17.4. Do not treat primary keys as business sequence numbers

Pooled sequences can skip numbers, and IDs allocated before INSERT do not reflect transaction commit order. If regulated or business-ordered document numbers are required, design a dedicated field and proper numbering workflow.

### 17.5. Impact on replication, triggers, and other applications

If other applications insert directly into the table via identity/defaults/triggers, ensure they coordinate with the sequence strategy. A system with both Hibernate and ETL scripts needs a consistent ID source; do not let clients assign IDs inside a range that could overlap the sequence.

### 17.6. Is switching always necessary?

No. For applications mostly writing 1–3 entities per transaction, IDENTITY may be simple and meet SLAs. Only change generators when a significant bottleneck is measured, a migration plan exists, and total impact has been assessed.

## 18. Bulk HQL, StatelessSession, and JDBC batching are three different problems

### 18.1. INSERT ... SELECT in HQL

Hibernate supports certain forms of HQL insert-select:

```hql
insert into ArchivedOrder (id, code)
select o.id, o.code
from PurchaseOrder o
where o.archived = true
```

This is a database set-based operation, unlike an `em.persist(entity)` loop with JDBC batching. It has constraints on target entities, identifier generation, and HQL syntax per Hibernate version; it is not a general replacement for CSV/API imports.

If copying data between tables, set-based SQL may fit. If domain events, entity callbacks, or per-object validation must run, review bulk operation semantics carefully.

### 18.2. StatelessSession

Hibernate has `StatelessSession` for data operations not needing a standard persistence context. It carries trade-offs: it lacks the same dirty checking/cascades/event behavior as a stateful Session, and batching behavior varies by version/API.

**Do not assume StatelessSession bypasses IDENTITY limits or automatically batches all SQL.** Choose it after verifying semantics, generators, and JDBC behavior in your stack.

### 18.3. Native JDBC/driver-specific bulk loaders

For massive ETL, a database loader like PostgreSQL COPY or a driver bulk protocol can outperform an ORM persist loop. In return, you may bypass entity lifecycles, cascades, validation, and certain ORM mechanisms.

The choice must rest on transaction requirements, validation, auditing, data integrity, and throughput. Do not equate "bulk loader is faster" with "Hibernate should always be bypassed".

## 19. Failure cases and troubleshooting

| Symptom | Possible cause | Action to take |
|---|---|---|
| Set `batch_size=50` yet each INSERT is still individual | Entity uses IDENTITY generator | Check mapping and generated-key path; consider SEQUENCE/assigned if suitable |
| SEQUENCE yet inserts are slow | Fetching sequence ID per record | Check allocationSize/optimizer and sequence calls |
| Enabled pooled allocation yet startup fails sequence validation | DB increment mismatches mapping/optimizer | Align DDL migration and mapping |
| Generator produces duplicate IDs across nodes | Clients use incompatible generators/sequences | Unify ID allocation strategy across the system |
| Large batch size yet actual batches are small | Varying SQL shapes, interleaved entities, mid-loop flushes | Inspect order_inserts, dynamic insert, flush windows |
| Enabled order_inserts yet IDENTITY doesn't batch | ID still available only after INSERT | Change strategy when performance justifies |
| TABLE generator slow across multiple nodes | Lock/contention on generator table | Consider pooled database sequence |
| High query count even though INSERTs batch | Each SEQUENCE ID needs a separate SELECT | Use pooled allocation if valid |
| Memory grows when importing many entities | Persistence context retains too many entities | Flush/clear in appropriate windows |
| Flushed yet transaction rolled back | Flush is not commit | Check transaction boundaries and retries |
| Batch failure hard to pinpoint row | Driver throws BatchUpdateException at executeBatch | Log business IDs, chunking, and retry mechanism |
| UUID batches yet index writes degrade | Random key locality/size | Benchmark UUID strategy and index layout |
| UI displays skipped IDs | Pooled sequence/rollback/cache creates gaps | Separate business number from PK |
| AUTO yields different performance across DBs | Provider/dialect picks different generators | Configure explicitly or verify actual mapping |
| SQL log still shows N INSERT lines | Statement logs don't directly show executeBatch | Use JDBC proxy/statistics appropriately |

## 20. Approach to choosing a strategy for a system

If the database supports sequences and the workload writes many new entities per transaction, **SEQUENCE combined with pooled allocation** is usually a good baseline to benchmark:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
```

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "item_seq_gen"
)
@SequenceGenerator(
    name = "item_seq_gen",
    sequenceName = "item_seq",
    allocationSize = 50
)
private Long id;
```

Ensure sequence DDL/optimizer compatibility, wrap the persist loop in a transaction, and manage flush/clear. Do not avoid sequences just to prevent gaps; primary key gaps are normal.

If sequences are unavailable, compare assigned IDs, UUID generators, or TABLE with their respective costs and constraints. If write throughput is low or migration is too risky, keeping IDENTITY can also be the right choice.

Base decisions on **measured workloads**, not on the slogan "IDENTITY is always bad, SEQUENCE is always good".

## 21. Practical exercises

**Exercise 1 — IDENTITY.** Create an entity with `@GeneratedValue(IDENTITY)`; enable batch size 25 and persist 100 records in one transaction. Use a JDBC proxy or session metrics to observe batch executions rather than just counting SQL log lines.

**Exercise 2 — Non-pooled SEQUENCE.** Switch to `SEQUENCE` with `allocationSize=1` on a supported database; repeat the test. Also count sequence calls.

**Exercise 3 — Pooled SEQUENCE.** Change `allocationSize=50` and align DDL sequence increment/optimizer. Persist 100–1,000 entities. Measure ID block fetches and JDBC batch executions.

**Exercise 4 — order_inserts.** Persist Product and Category interleaved with pre-known IDs. Compare batch counts with `hibernate.order_inserts` on vs off; inspect SQL shapes.

**Exercise 5 — flush window.** Compare flushing every row, every 25 rows, and every 250 rows in one transaction. Observe batching, memory, and total time.

**Exercise 6 — IDENTITY in a graph.** Create an IDENTITY Order and SEQUENCE OrderLines, persisting via cascade; observe when the parent must INSERT and whether child INSERTs can still group.

**Exercise 7 — TABLE generator.** Create a generator table with allocationSize 1 and 50 across multiple threads; observe lock contention and compare with sequence if supported.

**Exercise 8 — UUID.** Use `GenerationType.UUID` and benchmark against a numeric pooled sequence. Compare insert batching, PK/index size, and performance.

**Exercise 9 — AUTO.** Use `GenerationType.AUTO` on two test dialects; observe which generator Hibernate picks rather than guessing.

**Exercise 10 — Migration.** Plan migrating a table with 5,000 existing rows from IDENTITY to SEQUENCE: align sequence position, allocationSize, triggers/defaults, multiple nodes, and rollback plan.

**Exercise 11 — Batch failure.** Make one row violate a unique constraint in a batch; observe when the exception occurs and how rollback/retry avoids duplicating data.

**Exercise 12 — Bulk load alternative.** Compare JDBC batching against a set-based insert or database bulk loader in a test environment; note which ORM lifecycles are bypassed.

## 22. Self-check questions

**1. Why doesn't IDENTITY usually batch INSERTs in Hibernate?**

Because the ID is available only after INSERT; Hibernate usually must send the statement and receive the generated key before continuing to manage the entity.

**2. What is the decisive difference between SEQUENCE and IDENTITY?**

A sequence can allocate IDs before INSERT, allowing Hibernate to defer/group INSERTs.

**3. Does `allocationSize=1` automatically disable JDBC batching?**

No. INSERTs can still batch, though each ID may require its own sequence fetch.

**4. Do `allocationSize=50` and `hibernate.jdbc.batch_size=50` mean the same thing?**

No. One allocates IDs in blocks; the other groups JDBC operations.

**5. Can a TABLE generator batch?**

Yes, because the ID is known beforehand; however, the generator table can create locks/contention.

**6. Can application-generated UUIDs batch INSERTs?**

Yes, because the ID is known beforehand; index performance is a separate concern.

**7. Does enabling `order_inserts` fix the IDENTITY limitation?**

No. It helps group compatible statements rather than pre-generating IDENTITY keys.

**8. Does an SQL log with 100 INSERTs prove there is no batching?**

No. You must observe JDBC batch executions or driver instrumentation.

**9. Why flush/clear periodically during bulk imports?**

To avoid keeping too many managed entities in the persistence context, while flushing commands in controlled groups.

**10. Is flush synonymous with commit?**

No. Flush executes SQL within the transaction; commit completes the transaction.

**11. Do sequence primary keys guarantee continuity and commit order?**

No. Pooled blocks, caches, rollbacks, and concurrency can create gaps and ordering different from commit order.

**12. When should you not switch IDENTITY to SEQUENCE?**

When the database lacks support, migration is risky, or write volume is low enough that benefits do not justify the cost, unless other requirements dictate it.

## 23. Key takeaways

- JDBC INSERT batching and ID generation strategies are connected because **when Hibernate knows the identifier** dictates whether INSERTs can be deferred.
- `IDENTITY` normally forces Hibernate to retrieve the ID after INSERT and **prevents grouping INSERTs via standard JDBC batching for that entity**.
- `SEQUENCE` can supply IDs before INSERT, enabling batching; `allocationSize` and pooled optimizers independently reduce ID-fetching cost.
- `allocationSize=1` does not disable INSERT batching, but can cause many sequence round-trips.
- `TABLE` and assigned/UUID IDs can allow batching, yet carry their own risks such as contention, collisions, or index locality.
- `AUTO` depends on the generator Hibernate selects; never infer batching merely from the word AUTO.
- Enable `hibernate.jdbc.batch_size` and consider `hibernate.order_inserts`, yet remember batching still depends on SQL shape, flush boundaries, relationship mappings, and the driver.
- Windowed flush/clear controls the persistence context, is not commit, and does not fix IDENTITY.
- SQL logs showing multiple INSERTs are not enough to judge batching; use JDBC instrumentation/Statistics and controlled benchmarks.
- Choose a generator based on database traits, migration safety, uniqueness, concurrency, throughput, and business requirements—not just a single batch size figure.

### References

- [Hibernate ORM 6.6 User Guide — JDBC batching](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#batch)
- [Hibernate ORM 6.6 User Guide — Identifiers](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#identifiers)
- [Hibernate ORM 6.6 User Guide — Generated identifier values](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#identifiers-generators)
- [Hibernate ORM 6.6 JavaDoc — SequenceStyleGenerator](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/id/enhanced/SequenceStyleGenerator.html)
- [Hibernate ORM 6.6 JavaDoc — Optimizer](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/id/enhanced/Optimizer.html)
- [Jakarta Persistence 3.1 Specification — Identifier generation](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [PostgreSQL Documentation — Sequence manipulation](https://www.postgresql.org/docs/current/functions-sequence.html)
