# Comparing IDENTITY, SEQUENCE, TABLE, and AUTO Strategies in Hibernate

When saving a new entity with Hibernate, the application needs a **primary key** to identify the record. If the primary key is automatically issued by the system, developers often simply write `@Id` and `@GeneratedValue` without manually constructing ID values. However, choosing between `GenerationType.IDENTITY`, `SEQUENCE`, `TABLE`, or `AUTO` significantly affects **when Hibernate obtains the ID**, **the SQL sent to the database**, **JDBC batching capability**, **coupling to the database management system**, and **concurrent multi-row insert performance**.

These four strategies belong to the Jakarta Persistence (JPA) API, while Hibernate is the provider implementing them. Therefore, you must distinguish **annotation-level intent** from **how Hibernate and the database actually execute it**. Having an ID value in Java does not mean data has been committed; calling `persist()` does not necessarily correspond to exactly one `INSERT` sent immediately.

> **Scope:** Examples use `jakarta.persistence` and common behavior of Hibernate ORM 6.x. Hibernate 5 uses the `javax.persistence` package; different versions, dialects, and generator optimizers can produce different SQL. Illustrative SQL statements mainly use PostgreSQL and one MySQL example; always verify the mapping, configuration, and DDL of your actual runtime environment.

## 1. How Do the Four Strategies Differ?

| Strategy | Where ID Is Supplied | When Does Hibernate Typically Know the ID? | JDBC Insert Batching | Key Considerations |
|---|---|---|---|---|
| `IDENTITY` | Identity/auto-increment column of the data table | After DB executes `INSERT` and generates the key | Usually limited / entities using identity cannot be batched as standard entity inserts | Depends on DB identity support; insert may occur early to obtain the ID. |
| `SEQUENCE` | Database sequence or equivalent mechanism supported by generator | Can know **before insert** by fetching value from sequence | Usually favorable for insert batching | Pay attention to `@SequenceGenerator`, `allocationSize`, and optimizer/sequence DDL. |
| `TABLE` | Dedicated table holding ID counter/values | Can know **before insert**, after generator accesses ID table | Can batch entity inserts, though generator table has its own cost | Row/lock contention and round trips on the counter table under heavy write load. |
| `AUTO` | Provider chooses based on ID type, dialect, and config | **Depends** on the actually selected strategy | **Depends** on the selected generator | Convenient for simple code, though behavior varies across environments/providers. |

General example:

~~~java
import jakarta.persistence.*;

@Entity
public class Invoice {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    // Remaining fields ...
}
~~~

Changing `SEQUENCE` to `IDENTITY`, `TABLE`, or `AUTO` can keep the application's `persist()` call unchanged, while altering how Hibernate handles ID issuance.

### How Does a Database-Issued ID Differ from a Business ID?

The primary key `id` is usually a **surrogate key** used to link tables and identify entities. Customer-facing order codes, legal invoice numbers, transaction codes, or codes required to **never have gaps** belong to different business concerns. Values from identity or sequences should not be used as proof that a transaction committed, or as a strictly gapless business sequence number.

IDs must be **unique within the primary key scope**, but they do not necessarily increase in exact commit order, are not guaranteed to be contiguous, and carry no inherent chronological guarantee.

## 2. Overview of ID Issuance and SQL Writing Flow

~~~mermaid
flowchart TD
    A["Java: new Entity()"] --> B["entityManager.persist(entity)"]
    B --> C{"ID issuance strategy"}
    C -- "IDENTITY" --> D["INSERT so DB generates ID value"]
    D --> E["Hibernate receives ID from JDBC/DB"]
    C -- "SEQUENCE" --> F["Fetch ID/ID block from sequence"]
    C -- "TABLE" --> G["Read/update counter table"]
    C -- "AUTO" --> H["Provider picks generator"]
    H --> D
    H --> F
    H --> G
    F --> I["Enqueue entity INSERT into flush pipeline"]
    G --> I
    I --> J["flush: may batch and send INSERTs"]
    E --> K["Entity has ID in persistence context"]
    J --> K
    K --> L["Transaction commit or rollback"]
~~~

This diagram is only a conceptual reading: in certain contexts Hibernate may defer `IDENTITY` inserts; `SEQUENCE` may use an optimizer preallocating multiple IDs, and generator SQL operations can occur at different times. `AUTO` does not try all three branches at runtime: the provider decides the generator from metadata when initializing mappings.

Distinguish three milestones:

1. **Identifier assigned:** the entity has an `id` value in memory.
2. **Entity INSERT executed:** the DB has received the write operation, possibly inside an open transaction.
3. **Commit completed:** the transaction confirms the operation; the new data becomes committed data.

For example, `entity.getId() != null` only proves Hibernate has an identifier; **it does not prove the record is committed**, which is especially clear with `SEQUENCE` and `TABLE`.

## 3. Common Syntax of `@GeneratedValue`

To tell Hibernate an ID is auto-generated, place `@GeneratedValue` alongside `@Id`:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class Shipment {
    @Id
    @GeneratedValue(strategy = GenerationType.AUTO)
    private Long id;

    protected Shipment() {}
    public Long getId() { return id; }
}
~~~

`@GeneratedValue` has these commonly used attributes:

| Attribute | Role |
|---|---|
| `strategy` | Selects `GenerationType.IDENTITY`, `SEQUENCE`, `TABLE`, `AUTO` (or another strategy supported by the current API). |
| `generator` | Name of a declared generator bound to a specific strategy, e.g., `@SequenceGenerator(name = "shipment_gen", ...)`. |

The declared `generator = "..."` must match a registered generator name. Do not confuse the **generator name in JPA metadata** with the **physical database sequence/table name**.

Example:

~~~java
@SequenceGenerator(
    name = "shipment_gen",         // logical name in JPA
    sequenceName = "shipment_seq", // physical sequence name
    allocationSize = 1
)
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "shipment_gen"
)
private Long id;
~~~

In examples accompanied by SQL schemas, explicitly write the generator name, database object name, and allocation settings to accurately understand the model being studied. When writing only `@GeneratedValue` or `AUTO`, default generator names and types depend on provider/naming conventions.

### Choosing a Java Type for the Identifier

`Long` and `Integer` generally fit numeric keys; `Long` has a much larger value range. Using wrapper `Long` instead of primitive `long` represents the **no-ID-yet** state with `null` while the entity is transient. Do not rely on `0` or `-1` as a universal "unsaved" convention because generators/providers may have differing unsaved-value rules.

Modern JPA also has `GenerationType.UUID` for suitable cases, though that is a **different strategy**, outside the four strategies being compared here. `UUID` is not a form of `SEQUENCE` or `IDENTITY`.

## 4. IDENTITY: ID Generated on INSERT into the Data Table

With `GenerationType.IDENTITY`, Hibernate relies on the database column's auto-generation capability. The insert operation must execute so the DB can return the generated ID.

### Java Mapping

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "identity_order")
public class IdentityOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "description", nullable = false)
    private String description;

    protected IdentityOrder() {}

    public IdentityOrder(String description) {
        this.description = description;
    }

    public Long getId() { return id; }
}
~~~

### DDL by Database

Modern PostgreSQL supports identity columns:

~~~sql
CREATE TABLE identity_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    description VARCHAR(255) NOT NULL
);
~~~

MySQL uses `AUTO_INCREMENT`:

~~~sql
CREATE TABLE identity_order (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    description VARCHAR(255) NOT NULL
);
~~~

Both DDL examples share the concept of "database generates key on insert", yet exact syntax and explicit insert/returning capabilities differ across DBMSs. Hibernate dialects select a key-retrieval method compatible with the DB and JDBC driver.

### Execution Flow

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

IdentityOrder order = new IdentityOrder("New laptop");
entityManager.persist(order);

Long generatedId = order.getId();
tx.commit();
~~~

In a typical transaction and provider environment, Hibernate needs to insert to obtain the key from the DB, potentially generating:

~~~sql
INSERT INTO identity_order (description) VALUES (?);
-- driver / DB returns generated key, e.g., id = 123
~~~

Hibernate retrieves the value via database/JDBC key-return capabilities, such as generated keys or dialect-supported returning clauses. Depending on version and context, the insert may run immediately inside `persist()` or be deferred until an appropriate point; **do not write business logic assuming every `persist()` call in every environment immediately executes SQL**.

### Why Does IDENTITY Limit JDBC Batching?

To obtain each entity's ID, Hibernate normally must retrieve the generated key result of each `INSERT`. Because this mechanism is tightly coupled to the insert operation, Hibernate typically **does not group entity inserts using IDENTITY into JDBC batches** the way it can with sequence/preallocated IDs.

~~~java
tx.begin();
for (int i = 0; i < 1_000; i++) {
    entityManager.persist(new IdentityOrder("Order " + i));
}
tx.commit();
~~~

Even with `hibernate.jdbc.batch_size=50` configured, do not expect 1,000 identity insert statements to be grouped into 20 JDBC batches. That is why this strategy can become a performance bottleneck in high-volume write applications.

### When Is IDENTITY Reasonable?

- The schema already has identity/auto-increment columns and the application needs direct compatibility.
- Insert volume is moderate without high batch throughput demands.
- The DBMS supports identity well and the architecture does not need IDs allocated before insert.

Do not choose it simply because the annotation syntax is short. For workloads importing tens of thousands of rows, measure insert performance and consider an ID strategy allowing preallocation if the DB supports it.

## 5. SEQUENCE: Requesting ID from a Sequence Before Inserting the Entity

`GenerationType.SEQUENCE` uses a sequence to supply identifier values. A database sequence is a number-issuing object independent of the data table, typically allowing multiple transactions to draw numbers concurrently. Hibernate can fetch the ID before running the entity `INSERT`, and then order/batch write operations.

### Java Mapping

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "sequence_order")
@SequenceGenerator(
    name = "sequence_order_gen",
    sequenceName = "sequence_order_seq",
    allocationSize = 1
)
public class SequenceOrder {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "sequence_order_gen"
    )
    private Long id;

    @Column(nullable = false)
    private String description;

    protected SequenceOrder() {}

    public SequenceOrder(String description) {
        this.description = description;
    }

    public Long getId() { return id; }
}
~~~

### PostgreSQL DDL

~~~sql
CREATE SEQUENCE sequence_order_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE sequence_order (
    id BIGINT PRIMARY KEY,
    description VARCHAR(255) NOT NULL
);
~~~

With `allocationSize = 1` and a sequence incrementing by 1, a simple flow might look like:

~~~sql
SELECT nextval('sequence_order_seq');       -- id = 41
-- Hibernate has assigned id=41 to the entity in memory.

INSERT INTO sequence_order(id, description)
VALUES (?, ?);                               -- bind (41, 'Order A')
~~~

`nextval(...)` is PostgreSQL syntax; Oracle or other systems have their own syntax. The Hibernate dialect translates sequence requests into the appropriate syntax.

### When Is the ID Assigned?

~~~java
tx.begin();
SequenceOrder order = new SequenceOrder("Order A");

entityManager.persist(order);
Long idAfterPersist = order.getId(); // usually already has ID

entityManager.flush();               // entity INSERT typically runs here
tx.commit();
~~~

The ID value can appear right after `persist()` because Hibernate retrieves the sequence value beforehand, **even though the row in `sequence_order` has not been inserted yet**. This is the core difference from IDENTITY.

### Benefit for JDBC Batching

When multiple IDs are known beforehand, Hibernate can defer insert statements until flush and group statements with matching SQL shapes:

~~~java
tx.begin();
for (int i = 0; i < 1_000; i++) {
    entityManager.persist(new SequenceOrder("Order " + i));
}
tx.commit();
~~~

With JDBC batching enabled and compatible drivers/mappings, inserts for these entities have the opportunity to execute in batches. However, **do not confuse insert batching with ID issuance**: if `allocationSize=1`, Hibernate may still have to call the sequence for each ID; preallocation helps reduce trips to fetch values from the database.

## 6. `allocationSize`: Generating a Block of IDs Instead of Requesting One at a Time

`@SequenceGenerator` has `allocationSize`, describing the identifier allocation size under the generator mechanism. The default value in JPA is **50** if unspecified. Depending on the Hibernate generator and optimizer, the provider can fetch one sequence value to allocate a **block of IDs** for multiple entities, rather than querying for a number on every `persist()`.

~~~java
@SequenceGenerator(
    name = "bulk_order_gen",
    sequenceName = "bulk_order_seq",
    allocationSize = 50
)
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "bulk_order_gen"
)
private Long id;
~~~

Allocation concept:

~~~text
Application needs to save 120 entities
        |
        v
Generator fetches/allocates an ID block (size ~50)
        |
        +--> Internal IDs for many entities without a round trip per entity
        |
        +--> When block runs out, request the next block
        |
        v
Entity INSERTs are still synchronized at flush/commit
~~~

Do not assume IDs issued within a block are necessarily consecutive matching the exact `nextval()` values returned. Hibernate supports several optimizers, such as `pooled` and `pooled-lo`, which interpret the sequence value as the upper or lower bound of the block. Exact rules depend on the generator and Hibernate version.

### DDL Configuration and Mapping Must Agree

With common pooled optimizers, the database sequence may need an `INCREMENT BY` matching the allocation size. For example, a Hibernate configuration expecting an allocation size of 50 can pair with:

~~~sql
CREATE SEQUENCE bulk_order_seq START WITH 1 INCREMENT BY 50;
~~~

If the actual schema uses `INCREMENT BY 1` while the mapping specifies `allocationSize = 50` with an optimizer requiring step 50, Hibernate may detect the discrepancy at boot/validation or encounter issues when multiple processes allocate IDs under incompatible assumptions.

**Do not edit only one side** by changing `allocationSize` while ignoring the sequence DDL or other systems calling that same sequence. For an existing sequence, verify the generator algorithm, pooled optimizer configuration, next-value conventions, and migrations. `allocationSize = 1` keeps examples simple but incurs extra round trips and is not the optimal default for every workload.

### Why Do IDs Have Gaps?

Suppose an instance was allocated ID block 1001–1050, used only 10 numbers, and then restarted. The remaining numbers can be skipped. Likewise, database sequences typically **do not roll back issued values** when a transaction rolls back; DB sequence caching can also cause numbers to jump after a restart or failover. That is normal behavior for surrogate keys:

~~~text
Issued IDs:        1001 1002 1003 1004 1005 ...
Committed rows:    1001 ---- 1003 ---- 1005 ...
                      rollback   unused ID
~~~

Do not treat gaps as evidence that Hibernate lost data or deleted records. If gapless legal invoice numbers are required, design a **separate business numbering mechanism** with appropriate commit/recovery rules.

## 7. TABLE: Issuing IDs via a Dedicated Generator Table

`GenerationType.TABLE` does not mean "use the entity's own table to issue IDs". It uses **a table storing counter/allocation state**, usually as rows identified by a segment key. Hibernate must read/update this table to obtain an ID before inserting the entity.

### Java Mapping

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "table_order")
@TableGenerator(
    name = "table_order_gen",    // JPA generator name
    table = "id_generator",      // physical ID-issuing table name
    pkColumnName = "segment_key",
    valueColumnName = "next_value",
    pkColumnValue = "table_order",
    allocationSize = 1
)
public class TableOrder {
    @Id
    @GeneratedValue(
        strategy = GenerationType.TABLE,
        generator = "table_order_gen"
    )
    private Long id;

    @Column(nullable = false)
    private String description;

    protected TableOrder() {}

    public TableOrder(String description) {
        this.description = description;
    }
}
~~~

In `@TableGenerator`:

| Attribute | Meaning |
|---|---|
| `name` | Logical generator name in JPA referenced by `@GeneratedValue(generator = "...")`. |
| `table` | Physical table holding allocated numbers, e.g., `id_generator`. |
| `pkColumnName` | Column identifying each counter/segment. |
| `valueColumnName` | Column holding the generator value. |
| `pkColumnValue` | Segment value corresponding to the entity/entity group using the generator. |
| `allocationSize` | Number of IDs allocated per batch/mechanism of the generator. |
| `initialValue` | Initial value per generator semantics; inspect when seeding data and mappings manually. |

`@TableGenerator` also has other metadata attributes such as schema, catalog, and unique constraints; the exact structure of the generator table must stay consistent with the provider.

### Illustrative Schema

~~~sql
CREATE TABLE id_generator (
    segment_key VARCHAR(100) PRIMARY KEY,
    next_value BIGINT NOT NULL
);

CREATE TABLE table_order (
    id BIGINT PRIMARY KEY,
    description VARCHAR(255) NOT NULL
);
~~~

The `id_generator` table might hold:

~~~text
segment_key       | next_value
------------------+-----------
table_order       | 101
customer_account  | 401
payment_record    | 901
~~~

These numbers are illustrative. `next_value` may represent a bound or allocation value depending on the provider's algorithm; **do not assume** the row holds "the next ID to be used" without knowing the optimizer's semantics. For generator tables created/initialized by Hibernate, the structure and seed values must follow what Hibernate expects.

### Illustrative SQL Flow

To prevent two transactions from obtaining the same ID, the generator must coordinate concurrency on the counter row. A conceptual model is:

~~~sql
-- Conceptually equivalent, not Hibernate's fixed SQL:
SELECT next_value
FROM id_generator
WHERE segment_key = 'table_order'
FOR UPDATE;

UPDATE id_generator
SET next_value = ?
WHERE segment_key = 'table_order';

-- After the generator has allocated an ID:
INSERT INTO table_order(id, description)
VALUES (?, ?);
~~~

Hibernate may use a separate transaction for ID issuance, compare-and-swap mechanisms, or other locking/SQL forms depending on dialect, isolation, and generator. Thus, the SQL above illustrates the requirement of **concurrent non-duplicate issuance**, not an implementation guarantee.

### Pros and Cons of TABLE

Its advantage is working in environments without database sequences and being able to issue IDs before insert. However, the generator table becomes a **contention hotspot** when many transactions/instances update the same segment row simultaneously:

- Multiple transactions need to read/update a shared row and may wait on locks.
- Extra round trips and transaction work are incurred to issue numbers.
- Initial row/seed/counter creation in the table generator must be deployed consistently across instances.
- In systems where multiple applications share a generator, misconfigured `pkColumnValue` or allocation algorithms can cause ID collisions.

Increasing `allocationSize` reduces interaction frequency with the generator table in many configurations, yet does not eliminate contention entirely and can also produce gaps like sequence preallocation.

### When to Use TABLE?

Suitable when a legacy DBMS or schema does not support or cannot use sequences, yet the application needs a pre-insert ID issuance strategy and can accept the overhead of a counter in a separate table. With databases that support sequences well and heavy write workloads, `SEQUENCE` is usually the better starting point.

## 8. AUTO: Provider Decides, Not a Fourth Algorithm

`GenerationType.AUTO` asks the JPA provider to pick an appropriate strategy. When you write:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
~~~

You **have not directly specified** whether the ID source is an identity column, a sequence, or a generator table. Hibernate inspects the identifier type, version, dialect, generator configuration, and metadata to determine the actual mechanism.

In many modern Hibernate configurations, `AUTO` for numeric identifiers uses a **sequence-style** mechanism: preferring a database sequence when the dialect supports it, or a fallback table mechanism when needed. Yet this is not an immutable JPA rule; Hibernate's historical behavior, version upgrades, and different DB environments can alter the selection. Do not claim "AUTO is always IDENTITY on MySQL" or "AUTO is always SEQUENCE on every database".

### Why Is AUTO Convenient?

- Demo examples or simple applications do not have to decide the physical generator upfront.
- The provider can pick a generator matching the dialect.
- Entity code is less coupled to specific sequence/table naming syntax.

### Why Can AUTO Be Surprising?

- Switching DBMS or Hibernate versions can change the DDL and SQL types.
- One environment might have sequences while another falls back to a generator table.
- Insert/batching performance differs due to the actual generator chosen.
- Data migration and resetting sequence/table counters become more complex if automatic naming conventions shift.

**When production applications need consistent SQL and schemas**, explicitly declaring the strategy and generator generally makes migrations, performance tests, and operations more predictable. `AUTO` remains valid and useful, provided the application understands Hibernate's actual selection instead of equating "automatic" with "identical across every environment".

### Does `AUTO` Select IDENTITY When Encountering an Existing Auto-Increment Column?

You cannot infer that from the annotation alone. If the schema has an identity column while Hibernate decides to use a sequence or table, the SQL may mismatch the DDL or expect a nonexistent generator object. When mapping a legacy table with an identity column, explicitly choosing `GenerationType.IDENTITY` usually reflects the schema more accurately.

## 9. Comparing the Four Strategies Across One `persist()` Operation

Consider the application code:

~~~java
var tx = entityManager.getTransaction();
tx.begin();

var order = new ExampleOrder("Purchase A");
entityManager.persist(order);
System.out.println("ID: " + order.getId());

entityManager.flush();
tx.commit();
~~~

Suppose `ExampleOrder` uses each strategy in turn with no triggers or other customizations:

| Point in Time | IDENTITY | SEQUENCE | TABLE | AUTO |
|---|---|---|---|---|
| `new ExampleOrder()` | ID usually null. | ID usually null. | ID usually null. | Per ID type/generator, usually null before persist. |
| `persist()` | May need to insert to fetch generated key. | Usually fetches ID/ID block, may run sequence SQL. | Usually accesses generator table to issue ID. | Depends on actual generator. |
| Before flush | Entity row may already be inserted. | ID usually present, but entity row not yet inserted. | ID usually present, but entity row not yet inserted. | Depends on generator. |
| `flush()` | Synchronizes pending operations; insert may have already run. | Usually executes entity insert. | Usually executes entity insert. | Depends on generator and flush. |
| `commit()` | Commits the transaction. | Commits the transaction. | Commits the transaction. | Commits the transaction. |

For `IDENTITY`, early SQL insert is common due to needing the ID immediately, though exact timing has exceptions depending on configuration and transaction state. For `SEQUENCE`/`TABLE`, having the ID before insert is the primary goal, while optimizations and generator requirements determine the number of database accesses.

### What If `persist()` Runs Before a Transaction Begins?

Do not use that as a test to deduce ID issuance timing. With a transaction-scoped persistence context, persisting outside a transaction has restrictions under JPA and the environment. Some Hibernate session modes may defer IDENTITY inserts when no transaction is active. Resulting behavior also varies by `EntityManager`/`Session`, flush mode, connection, and provider version. To inspect the actual strategy, use an explicit transaction.

## 10. JDBC Batching: A Major Difference in High-Volume Write Workloads

JDBC batching allows Hibernate to group multiple statements with matching SQL shapes and send them via the JDBC batch API. This can reduce round trips between the application and the DB during bulk inserts or updates.

Example common configuration:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

Explanation:

- `hibernate.jdbc.batch_size` sets the batch size Hibernate uses where applicable.
- `hibernate.order_inserts` can sort similar inserts to increase batching opportunities.
- `hibernate.order_updates` does the same for updates, though sorting has its own cost and should be measured.

With 1,000 entities having the same insert SQL:

~~~java
tx.begin();
for (int i = 0; i < 1_000; i++) {
    entityManager.persist(new SequenceOrder("Line " + i));
}
tx.commit();
~~~

**SEQUENCE:** Hibernate can usually allocate IDs upfront, defer inserts until flush, and group them into batches. If the optimizer preallocates 50 IDs, it can also reduce the number of sequence queries.

**TABLE:** Entity inserts can be batched since IDs are allocated beforehand, yet the generator-table row locking/update cost remains. Batching entity inserts does not mean the total cost of TABLE is low.

**IDENTITY:** Usually has to insert each entity individually to obtain its ID, so Hibernate does not group identity inserts as traditional entity insert batches. Even if Hibernate or a JDBC driver has specific optimizations, verify empirically rather than assuming `batch_size` will take full effect.

**AUTO:** Batching depends on the generator Hibernate actually selects.

### Qualitative Performance Comparison Table

| Criterion | IDENTITY | SEQUENCE with Pooling | TABLE with Pooling | AUTO |
|---|---|---|---|---|
| ID issued before insert | Usually no | Yes | Yes | Depends |
| Insert batching opportunity | Usually low | Usually good | Yes, but generator has overhead | Depends |
| DB trips to fetch ID | Coupled with insert | Fewer trips via block allocation | Fewer trips via block allocation, but must update table | Depends |
| Contention at ID source | Handled by DB identity mechanism | Sequences typically suit high concurrency | Counter row in generator table can become a hot row | Depends |
| Simplicity with legacy auto-increment schema | Good | Needs different schema/sequence | Needs generator table | Uncertain |

You cannot conclude from this table that sequence is always faster than identity for every row count or every DB. For small inserts, overhead from the ORM, connection/transaction, indexes, constraints, and network can outweigh generator differences. Benchmark on your real workload.

## 11. Flush, Commit, and Rollback with Auto-Generated IDs

A common misconception is that **an entity having an ID means it was saved successfully**. In reality, a sequence can issue an ID before insert, IDENTITY can insert before commit, and both can roll back.

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

SequenceOrder order = new SequenceOrder("Will rollback");
entityManager.persist(order);
Long allocatedId = order.getId();

entityManager.flush(); // INSERT may have already executed.
tx.rollback();         // Record is not committed.
~~~

After a rollback, issued IDs may not be reused:

- **SEQUENCE:** Database sequences typically do not participate in transaction rollback the way regular table row inserts/updates do.
- **IDENTITY:** DB auto-increment/identity counters may advance even if the transaction rolls back; details depend on the DBMS.
- **TABLE:** Number issuance may be managed via a separate transaction/locking or specialized mechanism; do not assume rolling back an entity insert reliably reverts the counter.
- **AUTO:** Inherits the behavior of the chosen ID source.

**Do not choose an ID generation strategy aiming for "never missing a number".** If the business requirement is strictly contiguous numbering without gaps, it requires a dedicated design for serialization, commits, and recovery. Technical primary keys generally only need uniqueness and stability.

## 12. ID Order Is Not Commit Order

Example of two transactions drawing IDs concurrently:

~~~text
Transaction A: gets ID=100 ----- long processing ----- commits later
Transaction B:        gets ID=101 -- commits first
~~~

When querying:

~~~sql
SELECT *
FROM sequence_order
ORDER BY id DESC;
~~~

A larger ID does not necessarily mean "most recently committed". With sequence caching, block allocation across application instances, and transaction rollbacks, the divergence becomes even more pronounced. If you want to sort by business timestamp, store an appropriate timestamp column (and handle equal timestamps), or use an explicitly designed commit/event ordering if strict order is needed.

The same can occur with IDENTITY due to transaction concurrency. `AUTO` provides no additional ordering guarantee.

## 13. Parent-Child Relationships and When IDs Are Needed

Suppose `PurchaseOrder` has many `OrderLine` items with foreign key `order_id`:

~~~java
@Entity
class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    Long id;

    @OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
    List<OrderLine> lines = new ArrayList<>();

    void addLine(OrderLine line) {
        lines.add(line);
        line.order = this;
    }
}

@Entity
class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    Long id;

    @ManyToOne(optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    PurchaseOrder order;
}
~~~

When executing:

~~~java
PurchaseOrder order = new PurchaseOrder();
order.addLine(new OrderLine());
entityManager.persist(order);
entityManager.flush();
~~~

Hibernate needs `order.id` to populate `order_id` for the line. With `SEQUENCE`, the order's ID can be allocated before insert SQL is sent; Hibernate can order inserts by dependency and batch them. With `IDENTITY`, needing the order's ID typically forces Hibernate to insert the order to obtain its generated key before inserting order lines.

This explains why the ID strategy affects SQL ordering, statement round trips, batching opportunities, and behavior observed in the ActionQueue, even though the **Java relational model does not change**.

### Note on Cascade

`CascadeType.PERSIST` governs propagating the persist operation from parent to child, whereas the ID strategy governs how each entity obtains its key. These are separate mechanisms; cascading does not turn IDENTITY into a generator capable of issuing IDs before insert.

## 14. Database Compatibility and Portability

| Database / Environment | IDENTITY | SEQUENCE | TABLE |
|---|---|---|---|
| Modern PostgreSQL | Has identity column | Strong sequence support | Standard generator table |
| Modern Oracle | Has identity column | Has sequence | Standard generator table |
| Typical MySQL | Has `AUTO_INCREMENT` | No standalone PostgreSQL/Oracle-style sequence in standard MySQL | Standard generator table |
| SQL Server | Has identity column | Has sequence in modern versions | Standard generator table |
| H2 for testing | Has equivalent mechanisms | Has sequence | Has generator table |

This table illustrates common capabilities and does not imply every version, edition, or dialect shares identical syntax and behavior. **MariaDB** supports sequences in certain versions and should not be completely conflated with MySQL when choosing a generator.

On the Java side, `GenerationType` is a standard enum, yet **actual schema/SQL portability** still depends on the database:

- IDENTITY requires columns created with the DB's proper identity/auto-increment attributes.
- SEQUENCE requires sequences compatible with the generator and optimizer, or a provider-supported sequence-style mechanism.
- TABLE requires a generator table with the exact expected structure/counter/locking.
- AUTO delegates to the provider, so generated schemas can vary across environments.

An application running H2 in tests while using PostgreSQL/MySQL in production **does not guarantee** that all DDL, batching, and ID allocation assumptions are verified. For decisions impacting concurrency or migrations, include integration tests on the same database engine as production.

## 15. Legacy Schemas: Choosing a Generator from Existing DDL

In ongoing projects, the database often exists before mappings are written. Start from the schema:

**Case A – Table with IDENTITY/AUTO_INCREMENT:**

~~~sql
-- PostgreSQL example:
CREATE TABLE legacy_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    description VARCHAR(255)
);
~~~

The most straightforward mapping is usually:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

**Case B – Database already has a sequence used to issue keys:**

~~~sql
CREATE SEQUENCE legacy_order_seq START WITH 1 INCREMENT BY 1;
~~~

Map `SEQUENCE` and configure `@SequenceGenerator(sequenceName = "legacy_order_seq", allocationSize = 1)` if matching per-ID allocation. If the sequence uses `INCREMENT BY 50`, align optimizer/allocation settings and how other applications share it.

**Case C – Legacy system uses an `id_generator` table:**

Map `TABLE` with the matching table name, columns, segment, and initial value. Do not arbitrarily add a `@TableGenerator` with a default segment without checking existing counters; two apps issuing IDs under conflicting rules can collide.

**Case D – Physical details don't matter because Hibernate manages the schema in a demo:**

`AUTO` can be convenient, though you should inspect the actual schema and not carry that default to production without a migration review.

## 16. Common Sequence Design Mistakes

### 16.1. `allocationSize` and `INCREMENT BY` Mismatch

Example:

~~~java
@SequenceGenerator(
    name = "order_seq_gen",
    sequenceName = "order_seq",
    allocationSize = 50
)
~~~

Yet:

~~~sql
CREATE SEQUENCE order_seq INCREMENT BY 1;
~~~

Depending on the selected optimizer, Hibernate may report this mismatch during validation or cause block allocation to malfunction. To fix it, inspect the optimizer and how the sequence is used, then run a migration **aligning the mapping and the DB**. Do not disable validation just to hide the discrepancy.

### 16.2. Seeding the Sequence Lower Than Existing IDs

Suppose a table imported rows with `id` up to 50,000, yet the sequence still issues 1, 2, 3... Hibernate will send duplicate IDs to the DB and hit unique/primary-key violations.

When importing/migrating data:

1. Check `MAX(id)` in the corresponding table.
2. Identify the sequence value and active optimizer/allocation.
3. Adjust the sequence/counter per rules compatible with all writing applications.
4. Ensure no concurrent writer can consume the old ID range during cutover.

Do not copy a random `setval(...)` statement without understanding the `is_called` parameter, `START`, `INCREMENT`, and required ID headroom.

### 16.3. Multiple Instances Using One Sequence with Different Configurations

Instance A may use a pooled optimizer with `allocationSize=50` while instance B allocates one ID at a time from the same sequence. Certain combinations can create incompatible allocation ranges; therefore, unify sequence DDL, optimizers, and value rules across all writers. Also prevent the application from manually assigning IDs inside ranges the generator is actively issuing.

### 16.4. Assuming Sequences Revert Issued Numbers on Rollback

PostgreSQL/Oracle database sequences generally do not roll back like table rows. Seeing gaps is normal; do not use gaps in ID ranges to count failed transactions.

## 17. Common Mistakes When Using the TABLE Generator

### 17.1. Not Creating or Seeding the ID-Issuing Table

If the Hibernate mapping requires `id_generator` but the schema migration does not create the table or corresponding segment, the first persist may fail with an SQL error or force Hibernate to perform provider-specific initialization. In production, manage migrations explicitly rather than relying on Hibernate to fix the schema.

### 17.2. Unintentionally Sharing `pkColumnValue`

~~~java
@TableGenerator(
    name = "a_gen",
    table = "id_generator",
    pkColumnValue = "shared"
)
~~~

Two entities may intentionally share a counter or need two independent counters. Choose `pkColumnValue` explicitly. If multiple entities share a segment, they share the same number space per generator settings and must accept ID distribution from a common series.

### 17.3. Generator Table Becoming a Hotspot

In systems with many write transactions, the counter row may be continuously locked and updated. Symptoms include rising latency, lock waits, or flat throughput when adding workers. Measure connection/DB metrics, increase allocation size appropriately, or switch to a database sequence when possible.

### 17.4. Choosing TABLE Solely Because It Is "Most Portable"

TABLE works across many DBMSs, yet portability must be balanced against locking, SQL overhead, migrations, performance, and operability. Annotation-level portability does not mean lowest total cost.

## 18. Common Mistakes with IDENTITY and AUTO

### 18.1. Enabling Batch Size Yet Still Seeing Thousands of Individual INSERTs

~~~properties
hibernate.jdbc.batch_size=100
~~~

If the entity uses IDENTITY, needing the generated ID from every insert restricts Hibernate's normal insert batching. Verify the actual generator, SQL logs, and driver before concluding Hibernate "ignored the config" due to a bug.

### 18.2. Reading the ID After Persist and Concluding Data Is Committed

An IDENTITY entity may have inserted within the transaction without committing; a sequence may issue an ID before insert even happens. Do not use `getId() != null` as a business-success flag.

### 18.3. Using AUTO and Changing Hibernate Version or DBMS

When upgrading Hibernate, default sequence names, generator selection, or optimizers may change. An existing schema may no longer match the name/structure expected by the new Hibernate version. Compare DDL/mappings and migrations before deploying, especially when upgrading from older identifier generation setups.

### 18.4. Manually Mutating `@Id` After Entity Becomes Managed

The primary key represents entity identity. Do not arbitrarily change `entity.id` after persisting; doing so can corrupt the identity map, FK relationships, or cause ORM errors. If a business code needs to change, keep a separate business key field rather than mutating the surrogate primary key.

### 18.5. Manually Assigning an ID on a Generated-Strategy Entity

~~~java
Order order = new Order();
order.setId(42L); // inappropriate if ID is managed by a generator
entityManager.persist(order);
~~~

For entities using `@GeneratedValue`, let the provider control ID values. Passing an object carrying a fixed ID may cause it to be treated as detached, throw an error, or collide with the DB depending on the generator/session API. To import data with fixed IDs, establish a separate migration plan and resynchronize the generator afterward.

## 19. `persist()`, `merge()`, and Entity State

Identifier generation is tied to **creating new entities**. It is not a mechanism for issuing a new ID every time an object is updated.

~~~java
// New/transient:
SequenceOrder fresh = new SequenceOrder("A");
entityManager.persist(fresh); // generator issues a new ID

// Managed:
SequenceOrder existing =
    entityManager.find(SequenceOrder.class, 100L);
// modify existing fields: ORM uses existing identity for UPDATE
~~~

For detached entities, `merge()` copies state onto the appropriate managed instance and returns that managed instance. Do not call `persist()` on a detached object that already has identity expecting Hibernate to create a new record with a different ID.

~~~java
SequenceOrder managed = entityManager.merge(detachedOrder);
// managed is the instance to continue working with in the persistence context.
~~~

With generated IDs, **an object having an ID is not sufficient to conclusively treat it as detached** in all cases, nor does lacking an ID resolve every relationship/cascade rule. Hibernate checks mappings, unsaved-value, persistence context state, and the DB as needed. In regular business code, separate **creation** flows from **existing-record update** flows rather than manipulating IDs directly.

### `equals()` and `hashCode()` with Auto-Generated IDs

If an entity uses generated IDs, `id` may be null before `persist()` and change to a number afterward. Writing `hashCode()` purely around a changing ID can cause the entity to become lost inside a `HashSet` if added before persist.

~~~java
Set<SequenceOrder> orders = new HashSet<>();
SequenceOrder order = new SequenceOrder("A");
orders.add(order);             // id may be null here
entityManager.persist(order);  // id is assigned
~~~

Equality design must consider entity lifecycle, immutable business keys, and Hibernate proxy characteristics. Do not pick an ID strategy merely to "fix" an unstable `equals()/hashCode()` implementation; the two concerns are related yet have distinct responsibilities.

## 20. Observing the Actual Strategy via SQL Logs

Do not read annotations alone and assume the entire execution path. In test environments, enable Hibernate SQL and bind logging:

~~~properties
# Example in Spring Boot + Hibernate 6:
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

In Hibernate 5, the category name for logging bind values may differ. Parameter logs may contain sensitive data; enable them only according to appropriate environment and security policies.

Common log patterns:

**IDENTITY:**

~~~sql
INSERT INTO identity_order (description) VALUES (?);
-- Driver/DB returns auto-generated ID.
~~~

**SEQUENCE:**

~~~sql
SELECT nextval('sequence_order_seq');
INSERT INTO sequence_order (description, id) VALUES (?, ?);
~~~

**TABLE:**

~~~sql
-- Actual SQL varies by dialect/generator:
SELECT next_value FROM id_generator
WHERE segment_key = ? FOR UPDATE;
UPDATE id_generator SET next_value = ?
WHERE segment_key = ?;
INSERT INTO table_order(description, id) VALUES (?, ?);
~~~

**AUTO:** Observe whether Hibernate emits a sequence query, accesses a generator table, or inserts to retrieve a generated key, then cross-check with metadata and dialect.

### Using Hibernate Statistics to Inspect Batching

You can enable statistics during testing:

~~~properties
hibernate.generate_statistics=true
~~~

And use `SessionFactory.getStatistics()` or framework monitoring tools to inspect statement counts, entity inserts, and related metrics; different Hibernate versions expose different counters and logging. To verify true round trips and batching, combine Hibernate statistics with JDBC/driver monitoring and database logs. One printed SQL line does not necessarily equal one standalone round trip.

## 21. Process for Choosing a Strategy for a Project

There is no single right choice for every schema. Base the decision on these ordered questions:

1. **How do the DBMS and current schema issue IDs?** If fixed auto-increment exists, IDENTITY is usually clear; if standard sequences exist, SEQUENCE is a natural choice.
2. **How large is the write workload?** If inserting thousands/millions of entities, evaluate JDBC batching, pooling, and identity limitations.
3. **How many applications/instances issue IDs concurrently?** Understand block allocation, locking, sequence caching, and consistency across writers.
4. **Who manages DDL/migrations?** With Flyway/Liquibase, declare and verify that the schema matches the Hibernate generator.
5. **Is portability to other DBs required?** AUTO/TABLE can help in certain contexts, yet weigh performance and migration semantics too.
6. **Is gapless business numbering required?** If yes, decouple that problem from the surrogate primary key.

### Situational Recommendations

| Scenario | Preferred Candidate | Why |
|---|---|---|
| PostgreSQL/Oracle, write-heavy, JDBC batching desired | `SEQUENCE` with suitable allocation/optimizer | Can allocate IDs upfront and reduce DB number-fetching trips. |
| Legacy MySQL schema using `AUTO_INCREMENT` | `IDENTITY` | Directly matches existing table key-generation mechanism. |
| DB/schema lacks sequences, do not want identity | `TABLE` if counter overhead is acceptable | Pre-insert ID issuance via a dedicated table. |
| Quick demo, provider controls schema | `AUTO` | Concise syntax, lets provider pick the generator. |
| Large multi-instance system, DB supports sequences | Usually start with `SEQUENCE` | Strong concurrent allocation, preallocation options. |
| A few records per minute, simple identity schema | `IDENTITY` | Easy compatibility; batching limitations may not matter. |

These are recommendations, not an absolute ranking. Measure on your actual database, driver, Hibernate version, connection pool configuration, and business workload.

## 22. Migration When Changing ID Generation Strategies

Changing `IDENTITY` to `SEQUENCE` or `TABLE` is not just editing an enum:

~~~java
// Before:
@GeneratedValue(strategy = GenerationType.IDENTITY)

// After:
@GeneratedValue(strategy = GenerationType.SEQUENCE,
                generator = "order_seq_gen")
~~~

If the DB uses an identity column, adding a sequence does not automatically bring Hibernate and the schema into alignment. Things to consider:

- Create the sequence/table generator object with appropriate permissions.
- Adjust the entity table's DDL to match the new ID issuance intent, avoiding overlapping issuance from two sources.
- Set the starting value higher than existing IDs and higher than ranges already reserved by other instances.
- Ensure `allocationSize`, `INCREMENT BY`, and optimizer match.
- Handle rolling deployments where old and new instances write concurrently during a transition window.
- Run the migration in a way that controls concurrent writers to prevent duplicate ID issuance.
- Inspect logic relying on ID availability timing, such as event payloads, parent-child cascades, and batch jobs.

If switching away from `AUTO`, first **identify which generator it currently uses** in your environment. Switching strategies without knowing the old ID source easily causes unique key errors or "sequence/table does not exist".

### When Upgrading Major Hibernate Versions

Hibernate versions may change default sequence naming, generator semantics, and configuration assumptions. Thus, migrations must inspect the DDL expected by the new version rather than just verifying annotations compile. Using `hibernate.hbm2ddl.auto=validate` can catch some mismatches; still perform migration reviews and corresponding integration tests.

## 23. Hands-On Exercise: Observing All Four Generators

Create four entities `IdentityOrder`, `SequenceOrder`, `TableOrder`, and `AutoOrder` with the same `description` field, each using a different strategy. Prepare the schema via migrations so DB objects exist and match the mappings.

### Experiment A — When Does the ID Appear?

~~~java
tx.begin();
var obj = new SequenceOrder("Experiment A");
System.out.println("before persist = " + obj.getId());

entityManager.persist(obj);
System.out.println("after persist  = " + obj.getId());

entityManager.flush();
System.out.println("after flush    = " + obj.getId());
tx.rollback();
~~~

Repeat with IDENTITY, TABLE, and AUTO, recording the SQL sequence. The key question is not just "Is the ID null?", but **whether the DB inserted the entity or only issued an ID**.

### Experiment B — Inserting Many Entities

~~~java
tx.begin();
for (int i = 0; i < 500; i++) {
    entityManager.persist(new SequenceOrder("Batch " + i));
    if (i > 0 && i % 50 == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}
tx.commit();
~~~

Try with `hibernate.jdbc.batch_size=50`, then repeat with IDENTITY and TABLE. Track total duration, generator SQL, round trips, JDBC batches, and DB lock waits if any. `clear()` detaches entities from the persistence context; use it only when code no longer needs those entities managed.

### Experiment C — `allocationSize = 1` vs. `allocationSize = 50`

With sequences whose DDL is configured appropriately for each test, insert several hundred entities and compare how many times sequence values are fetched. Adjust sequence/optimizer/mapping together; never change `allocationSize` alone on an active production schema.

### Experiment D — Does Rollback Create Gaps?

~~~java
tx.begin();
SequenceOrder order = new SequenceOrder("Rollback");
entityManager.persist(order);
Long allocatedId = order.getId();
entityManager.flush();
tx.rollback();

System.out.println("allocated ID = " + allocatedId);
~~~

In another transaction, insert a new order and compare IDs. Observe the gap, without deducing exact rollback counts from gaps alone.

### Experiment E — AUTO Across Two Databases

Run the same `@GeneratedValue(strategy = AUTO)` on two supported DBMSs/dialects with properly prepared schemas. Record generator objects, SQL, and batching. The goal is to observe that AUTO is a provider decision rather than a fixed ID algorithm across all DBs.

## 24. Frequently Asked Questions

**Q: Does `allocationSize = 50` mean Hibernate always inserts 50 rows at once?**

No. `allocationSize` relates to **identifier allocation**, while `hibernate.jdbc.batch_size` relates to **JDBC statement batching**. You can use `allocationSize=50` with `batch_size=20`, or vice versa. They optimize two separate parts of the pipeline.

**Q: Does IDENTITY always execute INSERT immediately inside `persist()`?**

Not strictly. It is common behavior because the DB must insert to generate the ID, yet Hibernate has exceptions depending on transaction/session and version. In all cases, never equate `persist()` with `commit()`.

**Q: Does SEQUENCE lose IDs on rollback?**

Sequences/caching/optimizers can cause numbers to be skipped. This is usually a design property of the ID source; database records protected by the transaction still roll back cleanly.

**Q: Does TABLE mean mapping an entity across multiple tables?**

No. `GenerationType.TABLE` is an **ID-issuing table**. It differs from `@SecondaryTable`, which maps attributes of a single entity to an auxiliary table.

**Q: Is AUTO more portable than every other strategy?**

AUTO lets the provider pick a generator per environment, yet the application must still match the resulting DDL and runtime semantics. If switching DBMS changes the chosen generator, migrations and batching can be affected.

**Q: With `SEQUENCE`, is a pre-existing sequence unnecessary?**

That depends on the Hibernate generator, dialect, and schema generation configuration. With manually managed schemas, prepare the generator object used by the mapping. Do not assume Hibernate will create it in production.

**Q: Does a generated ID keep an entity permanently managed?**

No. Managed/detached is the entity's state in a persistence context. Once the session closes or the entity is detached, having an ID does not mean the object remains dirty-checked and automatically updated.

**Q: Can auto-generated IDs be used to sort transactions strictly chronologically?**

There is no absolute commit-order guarantee. With concurrent transactions, preallocated blocks, and DB caches, IDs may not reflect completion order.

## 25. Mental Checklist When Choosing

Start with the question: **"Who generates the ID, and does Hibernate need to INSERT first to learn the ID?"**

- **IDENTITY:** the data table/DB generates the key on insert; easily fits auto-increment schemas but usually restricts entity insert batching.
- **SEQUENCE:** a sequence issues IDs independently of inserts; Hibernate can know the ID upfront, use allocation optimizers, and batch inserts effectively when configured properly.
- **TABLE:** a counter table issues IDs before insert; works across many DBs but adds operations/locking on the counter row.
- **AUTO:** Hibernate/provider picks a generator from mapping and environment; verify the real choice before relying on performance or DDL.

These four strategies solve **how surrogate primary keys are issued**, not transactions, business data concurrency control, or gapless numbering requirements. Once you understand the boundaries between **receiving an ID**, **sending INSERT**, and **committing**, you can better predict SQL, explain gaps in ID series, choose suitable batching, and build consistent migrations between entity mappings and the database.
