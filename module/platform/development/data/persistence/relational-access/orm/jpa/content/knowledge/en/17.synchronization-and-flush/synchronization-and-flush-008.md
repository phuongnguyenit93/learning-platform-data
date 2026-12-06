# Impact of Key Generation Strategies on Write Operations

In the Java Persistence API (JPA), a primary key does more than identify an entity. **How the primary key value is generated determines many critical details of the write path:** when JPA knows the ID, when `INSERT` must be sent, whether multiple `INSERT`s can be grouped into a JDBC batch, whether database round-trips occur before flush, and in what order entities with foreign key relationships are written.

An application can write the exact same code:

~~~java
entityManager.persist(order);
entityManager.persist(invoice);
entityManager.flush();
~~~

yet the path down to the database can differ substantially depending on whether the entity uses:

- `GenerationType.IDENTITY`: the database typically assigns the key during `INSERT`.
- `GenerationType.SEQUENCE`: values can be fetched from a sequence before `INSERT`, deferring writes until flush.
- `GenerationType.TABLE`: uses an allocation table, potentially locking/updating a counter row.
- `GenerationType.AUTO`: the provider chooses an appropriate mechanism based on dialect and version.
- `GenerationType.UUID`: can generate UUID identifiers without waiting for an auto-increment database column.
- Assigned keys: the application supplies the ID directly; no JPA generator is needed, though the application bears responsibility for uniqueness and key lifecycle.

The goal of this lesson is to understand **the relationship between key generation strategies, the persistence context, flush, commit, actual SQL, and write performance**, rather than assuming `@GeneratedValue` variants only differ in how an integer is produced.

---

## 1. Context: persist(), flush(), and commit() are three separate tasks

Suppose we have an entity:

~~~java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String description;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {}

    public PurchaseOrder(String description, Instant createdAt) {
        this.description = description;
        this.createdAt = createdAt;
    }

    public Long getId() {
        return id;
    }
}
~~~

At the API level, a transaction might look like:

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    PurchaseOrder order =
        new PurchaseOrder("New order", Instant.now());

    em.persist(order);
    // Entity is placed into the persistence context.
    // When ID appears and when INSERT runs depend on strategy/provider.

    em.flush();
    // Synchronizes pending changes to the database.
    // Still not synonymous with commit.

    tx.commit();
    // Transaction is confirmed.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

Three concepts must not be conflated:

| Operation | Purpose | Must INSERT immediately? | Committed? |
|---|---|---|---|
| `persist(entity)` | Brings a new entity under management and registers a save operation | **Not necessarily**; may need early insert depending on key strategy | No |
| `flush()` | Synchronizes pending changes via SQL | Usually yes, for unwritten entities | No |
| `commit()` | Ends the transaction successfully, performing needed flushes | May trigger unflushed SQL | Yes if successful |
| `rollback()` | Undoes DB changes in an uncommitted transaction | Not a key allocation operation | No |

A subtle point: **flush is not necessarily the first time the database is accessed to write or allocate an ID**. When keys are DB-generated during `INSERT` (like IDENTITY), the provider may have to send the INSERT early just to learn the primary key. With SEQUENCE, the provider may call `nextval()` before flush, though that is an **ID allocation** operation, not inserting the business data row.

### 1.1. Three questions to ask when reading a mapping

When you see:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
~~~

ask:

1. **Who generates the ID?** The application, ORM, or database?
2. **When can the ID be known?** Before INSERT, as INSERT executes, or via a database return mechanism?
3. **When is row-write SQL sent?** At persist, at flush, before a query, or at commit?

The answers directly affect transactions, batching, parent–child relationships, and bulk write performance.

---

## 2. Overview of key generation strategies

Standard JPA declares:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

or:

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "order_id_generator"
)
@SequenceGenerator(
    name = "order_id_generator",
    sequenceName = "order_id_seq",
    allocationSize = 50
)
private Long id;
~~~

Practical comparison table:

| Strategy | Typical ID generation site | Can ID be known before INSERT? | Impact on write operations |
|---|---|---|---|
| `IDENTITY` | DBMS identity/auto-increment | Usually no | Provider often needs INSERT to get ID; restricts JDBC insert batching in many Hibernate setups |
| `SEQUENCE` | Database sequence, optionally with ORM optimizer | Yes | Allocates ID beforehand, allowing deferred INSERTs and better batching |
| `TABLE` | An allocation counter table | Yes | Adds counter table read/update operations; can cause contention |
| `AUTO` | Chosen by provider | Depends on chosen strategy | Do not guess behavior without checking resolved mapping/dialect |
| `UUID` | UUID generator, often in JVM | Usually yes | No identity insert needed to get key; index/storage effects depend on UUID format and DB |
| **Assigned ID** | Assigned by business code | Yes | No generator needed, though uniqueness/non-reuse must be protected |

Version note: `GenerationType.UUID` was standardized in **Jakarta Persistence 3.1**. In projects using older JPA/Jakarta Persistence versions, UUIDs can be configured via provider features or manual assignment. Examples below use the `jakarta.persistence` namespace; older projects using `javax.persistence` should adjust imports accordingly.

No strategy automatically guarantees **contiguous, gapless** primary key numbers. Pre-allocation, rollbacks, caches, and failed transactions can leave values missing from the table.

---

## 3. IDENTITY: why can INSERT happen very early?

With IDENTITY:

~~~java
@Entity
@Table(name = "identity_orders")
public class IdentityOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String description;

    protected IdentityOrder() {}

    public IdentityOrder(String description) {
        this.description = description;
    }

    public Long getId() {
        return id;
    }
}
~~~

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE identity_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    description VARCHAR(255) NOT NULL
);
~~~

In this database, the identity column allocates a value when a row is inserted. An SQL flow might be:

~~~sql
INSERT INTO identity_orders (description)
VALUES ('Order A')
RETURNING id;
~~~

`RETURNING` is one PostgreSQL mechanism for retrieving the ID; providers/drivers may also use JDBC generated keys or other SQL syntax. **Exact SQL is not fixed by JPA.**

### 3.1. Common sequence of events in Hibernate

Suppose:

~~~java
tx.begin();

IdentityOrder a = new IdentityOrder("A");
em.persist(a);

System.out.println(a.getId());

tx.commit();
~~~

With Hibernate in a typical transaction setup, `IDENTITY` generation can lead to:

~~~text
persist(a)
   |
   | Needs database-generated ID
   v
INSERT identity_orders ...
   |
   | Driver/provider receives generated key
   v
a.id is assigned
   |
   v
commit() confirms transaction
~~~

This explains why Hibernate often sends `INSERT` **immediately when `persist()` is called** instead of waiting for `flush()` at the end of the transaction. However, do not turn this description into an absolute guarantee across all of JPA: Hibernate has scenarios where identity inserts are deferred, and exact timing depends on version, transaction, flush mode, session API, and dialect.

**Key implication:** if the provider cannot allocate an ID without an INSERT, it struggles to hold all INSERTs until transaction end and batch them the way it can with pre-known keys.

### 3.2. Impact on JDBC batching

Consider:

~~~java
tx.begin();

for (int i = 0; i < 100; i++) {
    em.persist(new IdentityOrder("Order " + i));
}

tx.commit();
~~~

If Hibernate must execute each INSERT individually to obtain the generated ID, it cannot easily perform standard JDBC batch inserts. In many Hibernate versions, JDBC **insert batching is disabled for entities using IDENTITY**, even if `hibernate.jdbc.batch_size` is configured.

Distinguish between:

- **JDBC batch**: the driver accepts multiple statements/parameter sets to execute in a batch.
- **Service-layer batch**: a Java method processing 100 entities in one transaction.
- **Multi-row INSERT**: a single SQL statement inserting multiple rows, like `INSERT INTO ... VALUES (...), (...)`.

Writing a `for` loop inside one transaction does not imply JDBC batching is happening. With IDENTITY, INSERT statements may execute individually one by one.

Do not conclude that IDENTITY is **always slow**. For a few records per request, this mechanism is simple and fast enough. Bottlenecks mainly arise in high-volume write workloads with high DB latency where batch inserts are needed.

### 3.3. Impact on observing IDs and errors

When INSERT executes early:

- The ID may already be populated right after `persist()` in a given configuration.
- Constraints like `NOT NULL`, `CHECK`, and `UNIQUE` may throw errors earlier than expected.
- However, **having an ID does not mean the transaction committed successfully**.
- On rollback, allocated identity IDs may not be reclaimed.

Example:

~~~java
tx.begin();

IdentityOrder order = new IdentityOrder("A");
em.persist(order);

Long generatedId = order.getId();

tx.rollback();
// Do not use generatedId as proof of a committed record.
~~~

Even if `generatedId != null` when checked, the database may still have no row with that ID after rollback.

### 3.4. IDENTITY on other DBMSs

MySQL typically uses `AUTO_INCREMENT`, SQL Server has identity columns, and PostgreSQL has `GENERATED ... AS IDENTITY`. Each DBMS/driver differs in how generated keys are retrieved and how batching behaves.

From `@GeneratedValue(strategy = GenerationType.IDENTITY)` alone, you cannot assume every system emits **identical SQL**, the same round-trips, or the same batching behavior. Inspect actual SQL and dialect/driver configuration.

---

## 4. SEQUENCE: allocate key first, write row later

With SEQUENCE, the provider can obtain IDs from a **database sequence** before executing the entity INSERT. Thus, the entity already has an ID in the persistence context before necessarily being written as a table row.

Example:

~~~java
@Entity
@Table(name = "sequence_orders")
public class SequenceOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "sequence_order_gen"
    )
    @SequenceGenerator(
        name = "sequence_order_gen",
        sequenceName = "sequence_order_id_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(nullable = false)
    private String description;

    protected SequenceOrder() {}

    public SequenceOrder(String description) {
        this.description = description;
    }

    public Long getId() {
        return id;
    }
}
~~~

Schema:

~~~sql
CREATE SEQUENCE sequence_order_id_seq
    START WITH 1
    INCREMENT BY 1;

CREATE TABLE sequence_orders (
    id BIGINT PRIMARY KEY,
    description VARCHAR(255) NOT NULL
);
~~~

An illustrative sequence with PostgreSQL/Hibernate:

~~~text
em.persist(sequenceOrder)
      |
      v
SELECT nextval('sequence_order_id_seq')
      |
      v
sequenceOrder.id = 1
      |
      | Entity is managed; INSERT can remain pending
      v
em.flush() or commit()
      |
      v
INSERT INTO sequence_orders (id, description)
VALUES (1, 'A')
~~~

Here, **ID allocation** and **row INSERT** are two separable actions. This is a major advantage for flush ordering, dependent entities, and JDBC batching.

### 4.1. Not having to call nextval() after every persist()

With `allocationSize = 1`, the provider may need to hit the sequence frequently for each key.

With `allocationSize > 1`, Hibernate can use an optimizer to allocate values in **chunks**:

~~~java
@SequenceGenerator(
    name = "sequence_order_gen",
    sequenceName = "sequence_order_id_seq",
    allocationSize = 50
)
~~~

One trip to the sequence lets the ORM prepare multiple ID values without hitting the database for every entity. That reduces key-allocation round-trips and lets many INSERTs queue up in the action queue for flush.

Conceptually:

~~~text
Trip 1: ORM obtains range info for a batch of IDs
        |-- Order A gets ID
        |-- Order B gets ID
        |-- Order C gets ID
        ...
        |-- Only requests next range once current range is exhausted

Flush: INSERTs with known IDs are sent to the DB.
~~~

Exact details of `pooled`, `pooled-lo`, sequence increments, ID range math, and restart behavior depend on the Hibernate/provider version. Do not assume "`allocationSize = 50` strictly produces 1..50 in memory" across every setup.

### 4.2. Matching allocationSize with the database sequence

A mapping:

~~~java
@SequenceGenerator(
    name = "order_gen",
    sequenceName = "order_id_seq",
    allocationSize = 50
)
~~~

typically needs the physical sequence and optimizer to be **compatible on allocation step**. In a common Hibernate pooled configuration, the sequence might be created as:

~~~sql
CREATE SEQUENCE order_id_seq
    START WITH 1
    INCREMENT BY 50;
~~~

Yet this is an example for one matching pooled mechanism, not a mandatory rule that every provider or optimizer expects `INCREMENT BY 50`. Some optimizers have different expectations for physical sequence increments.

If Java code assumes batch allocation of 50 while the actual sequence operates with an incompatible step, the system can fail schema validation or risk broken ID allocation. **Never change `allocationSize` or sequence DDL in isolation without checking your provider, optimizer, and migrations.**

### 4.3. How does SEQUENCE improve batching?

Example:

~~~java
tx.begin();

for (int i = 0; i < 100; i++) {
    em.persist(new SequenceOrder("Order " + i));
}

tx.commit();
~~~

Once Hibernate has allocated IDs for all 100 entities, the INSERTs can be held in the persistence context/action queue. At flush time, Hibernate has favorable conditions to group identically shaped INSERTs into a JDBC batch:

~~~text
persist A -> knows ID -> INSERT queued
persist B -> knows ID -> INSERT queued
persist C -> knows ID -> INSERT queued
...
flush     -> executes INSERTs in batch
~~~

Even so, **SEQUENCE does not automatically guarantee batching**. It also depends on:

- Whether `hibernate.jdbc.batch_size` is enabled.
- Hibernate version, JDBC driver, and dialect.
- Whether entities share the same INSERT/SQL shape.
- Action queue ordering and `hibernate.order_inserts`.
- Whether queries/flushes interleave in between.
- Whether other attributes/value generation strategies force early INSERT and RETURNING.
- Whether there is a valid transaction, compatible connection, and batch-capable driver.

This is why benchmarks must inspect **SQL statement counts, JDBC batch counts, and round-trips**, not just count `persist()` calls.

### 4.4. Sequence gaps and rollback

In PostgreSQL, `nextval()` does not roll back with the transaction:

~~~sql
BEGIN;
SELECT nextval('order_id_seq');
ROLLBACK;
~~~

The allocated number is not necessarily returned. Cached sequences or ORM preallocation can also leave gaps when an application shuts down or leaves an ID range unused. Hence, **SEQUENCE is not an uninterrupted voucher numbering system**.

---

## 5. TABLE: using a table to allocate IDs

When no suitable sequence exists or a degree of portability is desired, JPA offers `GenerationType.TABLE`.

Mapping example:

~~~java
@Entity
@Table(name = "table_orders")
public class TableOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.TABLE,
        generator = "table_order_id_gen"
    )
    @TableGenerator(
        name = "table_order_id_gen",
        table = "id_generators",
        pkColumnName = "generator_name",
        valueColumnName = "next_value",
        pkColumnValue = "table_orders",
        allocationSize = 20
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

The allocation table may look like:

~~~sql
CREATE TABLE id_generators (
    generator_name VARCHAR(100) PRIMARY KEY,
    next_value BIGINT NOT NULL
);
~~~

Let the provider/schema migration initialize **initial values according to `@TableGenerator` and optimizer semantics**, rather than assuming `next_value` always means "the exact next ID to use".

General mechanism:

~~~text
Create new entity
    |
    v
Provider needs an ID
    |
    v
Read/lock and update a row in id_generators table
    |
    v
Receive allocated value or value range
    |
    v
Assign ID to entity
    |
    v
INSERT entity at appropriate flush/commit time
~~~

Strength: usable across many relational databases without relying on native sequences in the same way.

Trade-offs:

- Requires an **extra table** and operations against it.
- One or a few generator rows can become lock contention hotspots when many transactions allocate IDs concurrently.
- Large batch allocations reduce counter hits yet can still discard unused numbers.
- Exact ID-allocation transactions and ordering depend on provider; do not assume TABLE generators are gapless.
- Can add write load and lock contention compared to native database sequences.

In many projects with DBMSs supporting sequences well and heavy write workloads, SEQUENCE is usually worth evaluating before TABLE. Always evaluate real system conditions.

---

## 6. AUTO: provider-chosen strategy

Mapping:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
~~~

or when no strategy is specified in a declaration:

~~~java
@Id
@GeneratedValue
private Long id;
~~~

This delegates strategy selection to the provider according to its rules. With Hibernate, the choice can vary by:

- Hibernate/JPA/Jakarta Persistence version.
- Java type of the ID, e.g., `Long` vs. `UUID`.
- Database dialect and sequence/identity support.
- Other generators/custom annotations applied.
- Legacy compatibility configuration properties.

**Never state that AUTO always uses IDENTITY on MySQL or SEQUENCE on PostgreSQL across all versions.** To know actual behavior, inspect the resolved mapping/generator chosen by the provider and the generated SQL.

### 6.1. AUTO and stability across environments

If development uses H2 while production uses PostgreSQL/MySQL, the provider may select different key-generation strategies. Consequences:

- When IDs become populated can differ.
- SQL INSERTs may flush at different times.
- Batch insert capability may differ.
- Sequence/identity DDL differs.
- Some synchronization or constraint errors may surface at different times.

Therefore, for systems needing high predictability, **declaring the strategy explicitly and running integration tests against a DBMS close to production** is better than relying entirely on AUTO.

That does not mean AUTO is always wrong: it can fit small systems, uniform environments, or when the chosen provider has a stable policy. The key point is **understanding that selection authority was delegated to the provider**.

---

## 7. UUID and assigned keys: knowing the ID without an identity INSERT

An entity using UUID per Jakarta Persistence 3.1:

~~~java
import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(name = "events")
public class EventRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false)
    private String eventType;

    protected EventRecord() {}

    public EventRecord(String eventType) {
        this.eventType = eventType;
    }

    public UUID getId() {
        return id;
    }
}
~~~

When the provider generates a UUID on the application side, it can assign the ID without sending an INSERT just to obtain a key. INSERTs can therefore be deferred and batched, similar to the "already known ID" advantage of SEQUENCE.

However, UUIDs are not compact sequential numbers by default:

- Storage types can be native UUID, binary, or string depending on DBMS/provider/mapping.
- Random UUIDs can affect index locality, index size, and write performance.
- Time-ordered UUID variants have different characteristics from purely random UUIDs; generation, configuration, and supported UUID versions depend on the provider.
- UUIDs do not let you infer record counts or commit order by looking at values.

### 7.1. Assigned ID: application provides the key

If a system uses stable business keys:

~~~java
@Entity
@Table(name = "countries")
public class Country {

    @Id
    @Column(name = "iso_code", length = 2)
    private String code;

    @Column(nullable = false)
    private String name;

    protected Country() {}

    public Country(String code, String name) {
        this.code = code;
        this.name = name;
    }
}
~~~

Code:

~~~java
Country country = new Country("VN", "Viet Nam");
em.persist(country);
~~~

Because `code` is already assigned, JPA needs no generator to know the key. However:

- The application must ensure values are unique and satisfy constraints.
- Never mutate the ID of a managed entity like a normal field update.
- Business keys can change over time; if used as PKs, changes ripple through FKs and integrations.
- How Spring Data JPA detects new vs. detached entities with assigned IDs may require explicit configuration or conventions.

Knowing an ID before INSERT **does not mean the row already exists in the database**.

### 7.2. Database-generated UUID via default/trigger

If the ID has a DB default/trigger instead of JVM generation, the provider may need INSERT/RETURNING or generated-keys retrieval to get the ID. Thus, "ID type is UUID" **does not automatically guarantee pre-INSERT generation**; what decides is **where and when the generator actually runs**.

---

## 8. Illustrating SQL emission timing per strategy

Suppose there are three new records and the application calls:

~~~java
tx.begin();

em.persist(a);
em.persist(b);
em.persist(c);

em.flush();
tx.commit();
~~~

### 8.1. A common IDENTITY flow

~~~text
BEGIN
persist(a) -> INSERT a -> DB returns id(a)
persist(b) -> INSERT b -> DB returns id(b)
persist(c) -> INSERT c -> DB returns id(c)
flush()    -> processes any other changes if present
COMMIT
~~~

### 8.2. A common SEQUENCE flow with allocationSize = 1

~~~text
BEGIN
persist(a) -> fetches sequence value -> assigns id(a)
persist(b) -> fetches sequence value -> assigns id(b)
persist(c) -> fetches sequence value -> assigns id(c)
flush()    -> INSERT a, INSERT b, INSERT c (batchable)
COMMIT
~~~

### 8.3. A SEQUENCE flow with pooled allocation

~~~text
BEGIN
persist(a) -> obtains a range of IDs when needed -> assigns id(a)
persist(b) -> takes pre-allocated ID             -> assigns id(b)
persist(c) -> takes pre-allocated ID             -> assigns id(c)
flush()    -> INSERT a, INSERT b, INSERT c (batchable)
COMMIT
~~~

### 8.4. A JVM-generated UUID flow

~~~text
BEGIN
persist(a) -> generates UUID(a) in app
persist(b) -> generates UUID(b) in app
persist(c) -> generates UUID(c) in app
flush()    -> INSERT a, INSERT b, INSERT c (batchable)
COMMIT
~~~

**These diagrams are typical flows for explanation.** JPA does not promise the exact SQL statement counts shown. Providers can flush early, queries can intervene, RETURNING clauses can be used, driver batching varies, and different key allocation approaches exist.

### 8.5. Summary impact table

| Question | IDENTITY | SEQUENCE | TABLE | JVM-generated UUID |
|---|---|---|---|---|
| Needs INSERT to know ID? | Usually yes | Usually no | Usually no | No |
| Can allocate ID before entity INSERT? | Usually difficult | Yes | Yes | Yes |
| Can hold INSERT until flush? | Constrained by ID generation | Usually favorable | Usually favorable after ID allocation | Usually favorable |
| Needs DB operation to allocate ID? | INSERT | nextval or range allocation | Read/update generator table | No |
| Can reduce ID-allocation round-trips via allocation? | Not via standard sequence allocation | Yes | Yes | No DB allocation round-trips needed |
| Batch INSERT in Hibernate? | Often restricted | Usually favorable if configured right | Depends on config and generator cost | Usually favorable |
| Can ID gaps occur? | Yes | Yes | Possibly | Integer sequence gaps N/A |
| Behavior predictability | Depends on DB/provider | Depends on provider/optimizer | Depends on provider | Depends on generator/provider |

---

## 9. FlushMode and when INSERT must be sent

Key generation strategies do not operate independently of `FlushModeType`. Common JPA modes:

~~~java
em.setFlushMode(FlushModeType.AUTO);
~~~

or:

~~~java
em.setFlushMode(FlushModeType.COMMIT);
~~~

Under `AUTO`, the provider must ensure consistent persistence context semantics for queries executed within the transaction. It can flush before a query if needed so the result reflects pending changes.

Example:

~~~java
tx.begin();

SequenceOrder order = new SequenceOrder("A");
em.persist(order);

Long count = em.createQuery(
        "SELECT COUNT(o) FROM SequenceOrder o",
        Long.class
    )
    .getSingleResult();

tx.commit();
~~~

With `AUTO` and Hibernate on an appropriate mapping, the `COUNT` query can cause the provider to flush the pending INSERT before running SELECT, because the query result must account for the new order.

With IDENTITY, meanwhile, the INSERT may **already have been sent at `persist`** to obtain the ID, so the timeline differs.

### 9.1. COMMIT does not mean all INSERTs definitely wait until commit

`FlushModeType.COMMIT` primarily adjusts automatic pre-query synchronization timing; the effect of pending changes on query results is unspecified compared to AUTO. However, if IDENTITY requires an INSERT to obtain a key, the provider may still have to execute the INSERT earlier.

Similarly, explicit `em.flush()` still requests synchronization per API semantics even when flush mode is COMMIT.

Do not use `COMMIT` thinking it "forces IDENTITY to batch" or "never writes to DB before commit". Those conclusions are false.

### 9.2. Constraint error timing

With SEQUENCE:

~~~java
em.persist(order); // May only allocate ID, not INSERT yet.
em.flush();         // NOT NULL/UNIQUE errors may appear here.
~~~

With IDENTITY, the provider may send INSERT inside `persist()`, so the error can surface earlier. If the database has deferrable constraints, some errors may only appear at commit.

**When an exception surfaces is an important detail for error handling**, yet the application must still handle transactions properly: if the transaction failed or is rollback-only, do not catch the exception and try to commit anyway.

---

## 10. Parent–child relationships and INSERT order with generated IDs

A common scenario is creating an `Order` along with multiple `OrderItem`s in a single transaction.

Parent entity:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_gen"
    )
    @SequenceGenerator(
        name = "purchase_order_gen",
        sequenceName = "purchase_order_seq",
        allocationSize = 50
    )
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    private List<OrderItem> items = new ArrayList<>();

    protected PurchaseOrder() {}

    public void addItem(OrderItem item) {
        items.add(item);
        item.setOrder(this);
    }

    public Long getId() {
        return id;
    }
}
~~~

Child entity:

~~~java
@Entity
@Table(name = "order_items")
public class OrderItem {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "order_item_gen"
    )
    @SequenceGenerator(
        name = "order_item_gen",
        sequenceName = "order_item_seq",
        allocationSize = 50
    )
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_sku", nullable = false)
    private String productSku;

    @Column(nullable = false)
    private int quantity;

    protected OrderItem() {}

    public OrderItem(String productSku, int quantity) {
        this.productSku = productSku;
        this.quantity = quantity;
    }

    void setOrder(PurchaseOrder order) {
        this.order = order;
    }
}
~~~

These code blocks assume imports for `jakarta.persistence.*`, `java.util.List`, and `java.util.ArrayList`. Real applications should include domain-appropriate constructors and validation.

Write code:

~~~java
tx.begin();

PurchaseOrder order = new PurchaseOrder();
order.addItem(new OrderItem("BOOK-001", 2));
order.addItem(new OrderItem("BOOK-002", 1));

em.persist(order);
em.flush();

tx.commit();
~~~

Thanks to `cascade = PERSIST`, JPA can persist the OrderItems via the relationship from the parent, while the foreign key is mapped through the **owning side `OrderItem.order`**.

### 10.1. When parent ID is known before INSERT

With SEQUENCE, the provider can allocate the Order ID and Item IDs before sending INSERTs. Data-wise, the foreign keys are already known when organizing the action queue.

A conceptual SQL schedule:

~~~text
Obtain order ID from sequence/allocator
Obtain item1, item2 IDs from sequence/allocator

flush:
  INSERT purchase_orders (id, ...) ...
  INSERT order_items (id, order_id, ...) ...
  INSERT order_items (id, order_id, ...) ...
~~~

This helps the provider order operations to satisfy FK constraints and provides an opportunity to batch similar INSERTs.

### 10.2. When parent ID is generated by IDENTITY

With IDENTITY, the provider generally must insert Order first to obtain its ID:

~~~text
persist Order
  -> INSERT parent -> receive order.id

persist/cascade Item 1, 2
  -> needs order.id to populate FK
  -> INSERT items at appropriate time
~~~

This is another reason IDENTITY affects write ordering and batching capability. If both Order and Items use IDENTITY, retrieving generated keys on each can disrupt batching compared to pre-known IDs.

Still, providers have various optimizations and dependency-handling mechanisms. **Do not predict exact SQL counts or timing solely from Java call order.**

### 10.3. Do not manually assign raw FKs if the entity already has an association

Avoid a two-sources-of-truth model that can conflict:

~~~java
private Long orderId;

@ManyToOne
private PurchaseOrder order;
~~~

If you both assign `orderId` manually and use `order` without clearly defining read-only/updatable mapping, the two fields can contradict each other or cause duplicate column mapping errors.

In standard relational JPA models, control relationships through:

~~~java
item.setOrder(order);
~~~

and let the provider map `order_id` from the Order's entity identity, instead of reading `order.getId()` and writing raw FKs before an ID is even available. Using raw FK IDs can make sense in other architectures, but must be an intentional choice.

---

## 11. @MapsId and derived primary keys

A special case: a child entity uses a **shared primary key** with the parent entity. For instance, each `User` has at most one `UserProfile` where `user_profiles.user_id` is both PK and FK.

~~~java
@Entity
@Table(name = "users")
public class User {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    protected User() {}

    public Long getId() {
        return id;
    }
}
~~~

~~~java
@Entity
@Table(name = "user_profiles")
public class UserProfile {

    @Id
    @Column(name = "user_id")
    private Long id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "user_id", nullable = false)
    private User user;

    @Column(nullable = false)
    private String displayName;

    protected UserProfile() {}

    public UserProfile(User user, String displayName) {
        this.user = user;
        this.displayName = displayName;
    }
}
~~~

On `UserProfile`:

- No independent ID generator is needed.
- `@MapsId` expresses that the profile's ID is derived from the referenced User's ID.
- The provider must ensure the User has an identity to write the Profile row and valid FK.

If User uses IDENTITY, it may need to be INSERTed to obtain an ID before Profile is written. If User uses SEQUENCE/UUID, the ID can be known earlier without inserting yet, though the database must still receive the User row before the Profile row to satisfy the FK.

**Already knowing an ID does not mean the child can be INSERTed before the parent.** Final SQL ordering must satisfy data constraints and provider semantics.

---

## 12. Hibernate batching: key generation strategy is one of several conditions

Suppose you want to import 10,000 rows. You configure Hibernate:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

In Spring Boot, Hibernate properties can be passed through the framework configuration namespace, such as:

~~~properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
~~~

Understand each property:

- `hibernate.jdbc.batch_size`: maximum JDBC batch size Hibernate considers for eligible statements.
- `hibernate.order_inserts`: can reorder INSERTs to increase the number of same-type statements batchable together, while respecting necessary dependencies.
- `hibernate.order_updates`: similarly orders batchable UPDATEs.
- Some DBMSs/drivers require additional driver settings to optimize batch transmission over the network.

**Setting `batch_size=50` does not mean all INSERTs are grouped into exact 50-row chunks.** If entities use IDENTITY or SQL shapes are scattered, results differ.

### 12.1. Batch example with periodic flush/clear

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    int batchSize = 50;

    for (int i = 0; i < 10_000; i++) {
        SequenceOrder order =
            new SequenceOrder("Order " + i);

        em.persist(order);

        if ((i + 1) % batchSize == 0) {
            em.flush();
            em.clear();
        }
    }

    em.flush();
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
}
~~~

Goals:

1. Limit how long managed entities accumulate in the first-level cache.
2. Give Hibernate opportunities to send pending statements in batches.
3. Avoid a persistence context holding tens of thousands of objects simultaneously.

Warnings:

- `clear()` detaches all entities; do not continue modifying old instances expecting dirty checking to save them.
- Must flush before clear if pending changes need to be kept.
- The Java loop batch size is not automatically equal to the JDBC batch size.
- If the loop involves multiple entities with FK dependencies, ensure you do not break object graphs or boundaries needing the same context.
- A single transaction with 10,000 rows can still be heavy on locks, WAL/redo logs, and rollback time; design according to workload.

### 12.2. Comparison with IDENTITY

If every `SequenceOrder` is replaced by `IdentityOrder`:

~~~java
for (int i = 0; i < 10_000; i++) {
    em.persist(new IdentityOrder("Order " + i));
}
~~~

In standard Hibernate setups, each IDENTITY entity may require an individual INSERT to retrieve its key, losing the main benefit of JDBC insert batching. Flush/clear still helps manage memory, but it cannot restore batching restricted by the generator.

Do not change key strategies based on a single benchmark on H2. Measure using a database, driver, transaction size, and mapping close to production.

### 12.3. Order inserts does not solve every constraint

If the application interleaves:

~~~java
em.persist(orderA);
em.persist(itemA);
em.persist(orderB);
em.persist(itemB);
~~~

Hibernate can reorder SQL to group same-table INSERTs within dependency limits. However, FKs require parents to be written before children; unique constraints, triggers, generated columns, and custom callbacks can impose further constraints. Do not assume `order_inserts=true` guarantees combining all INSERTs of the same type into a single batch.

---

## 13. @GeneratedValue and when the ID appears

A common question:

~~~java
em.persist(order);
System.out.println(order.getId());
~~~

Is this value guaranteed to be non-`null`?

**Do not turn one observed timing into a universal contract for all strategies and providers.** However, useful tendencies exist:

- **SEQUENCE**: Hibernate typically allocates the ID at persist to manage the entity and can defer INSERT.
- **IDENTITY**: Hibernate typically sends INSERT to receive the generated ID, so it may appear early, though deferral conditions exist.
- **JVM-generated UUID**: usually can allocate the ID before INSERT.
- **TABLE**: can allocate the ID after accessing the generator table before INSERT.
- **Assigned ID**: application assigns the key upon object construction.

If the application **truly needs the ID at a specific point**:

1. Identify your chosen provider, version, and key generation strategy.
2. Design transactions appropriately.
3. Use `em.flush()` when you must force synchronization of writes inside the transaction.
4. Verify behavior via integration tests on the real DBMS.
5. Never treat `id != null` as proof of a successful commit.

### 13.1. Can an ID existing before INSERT be used to build URLs immediately?

An allocated ID can be used to build an internal URL or link within the object graph. However, if the transaction rolls back, that URL points to a nonexistent resource. Do not send emails or "Order created successfully" events based purely on `getId() != null` prior to commit.

Reliable systems emit notifications after commit or use a transactional outbox to tie events to transaction outcomes.

### 13.2. persist() does not automatically write every column immediately

Even if IDENTITY causes an early INSERT for a parent entity, operations on other entities can still remain pending; Hibernate does not force every entity in the context to write immediately just because one ID had to be retrieved early. Understand the distinction between **a key-generation operation prompting SQL** and **flushing the entire persistence context**.

---

## 14. Distinguishing flush, commit, and rollback per strategy

Inside a transaction:

~~~java
tx.begin();

SequenceOrder order = new SequenceOrder("New order");
em.persist(order);

Long id = order.getId();

em.flush();
// INSERT has been synchronized if successful.

tx.rollback();
// Database does not retain the just-INSERTed order record.
~~~

With SEQUENCE, `id` may already have been allocated before flush. After rollback:

- The uncommitted Order record does not exist in the database.
- The allocated sequence value may not be returned.
- The Java object may still hold the ID value, yet must not be treated as a committed entity.
- The EntityManager/context after rollback must be handled per provider rules; usually end the unit of work and create a new one.
- A business retry may receive a different ID; there is no gapless contract.

With IDENTITY, the database may have allocated an identity during an early INSERT; rolling back the record does not guarantee returning the identity value.

### 14.1. Do not use auto-incrementing IDs as gapless document numbers

Some business domains require official sequential invoice numbers:

~~~text
INV-2026-000001
INV-2026-000002
INV-2026-000003
~~~

`IDENTITY` and `SEQUENCE` generators do not guarantee every allocated number ends up in a committed row. If you need an uninterrupted issuance series within a defined scope and policy, build a **dedicated business code** allocated per issuance transaction with proper auditing and VOID/cancellation rules.

Technical primary keys should focus on uniqueness, FKs, and ORM identity; document numbers may require transactional counters or a dedicated numbering service. Never compromise consistency by trying to "backfill" skipped sequence numbers after rollbacks.

---

## 15. Generated keys and UNIQUE/NOT NULL/foreign key errors

Database errors can appear at different times depending on the generator:

### Case A — IDENTITY

~~~java
tx.begin();
em.persist(new IdentityOrder(null));
~~~

If `description` is `NOT NULL` and the provider executes INSERT immediately to get the ID, an error may arise at `persist()` or inside it.

### Case B — SEQUENCE

~~~java
tx.begin();
em.persist(new SequenceOrder(null));

em.flush(); // INSERT may happen here and report the NOT NULL error.
~~~

With SEQUENCE, ID allocation can succeed while INSERT fails later.

These are simply common scenarios; the DB can check deferred constraints at commit, the provider can flush early, and error paths depend on the dialect.

### 15.1. Do not catch exceptions and continue committing

Transactionally broken pattern:

~~~java
try {
    em.flush();
} catch (PersistenceException ex) {
    // Do not assume the transaction is still safe.
}

// Trying to continue writing other entities and commit...
~~~

If SQL failed, the database transaction may be in an error state and the JPA provider/transaction manager may mark it rollback-only. The right approach is usually rolling back, releasing the unit of work, and retrying in a new transaction if business rules permit.

### 15.2. UNIQUE constraints remain mandatory

Regardless of which generator produces the ID, rules like `UNIQUE(sku)` or `UNIQUE(order_code)` must be enforced in the database if uniqueness is required. Generators only produce primary keys per their policy; they do not make arbitrary business attributes unique.

---

## 16. Generated identifiers and equals()/hashCode() in collections

An auto-generated ID may be `null` before `persist()`. If an entity uses `id` to compute `hashCode()`, having the ID populated after the object was already placed in a `HashSet` can break collection behavior.

Bug-prone example:

~~~java
@Override
public int hashCode() {
    return Objects.hashCode(id);
}
~~~

Event sequence:

~~~text
new Product(...) -> id = null, hashCode = h1
add to HashSet
persist -> id is assigned, hashCode = h2
contains/remove using new hash may fail to find the object
~~~

This is a general issue with generated identifiers, and the key generation strategy affects **when the transition from null to populated ID happens**.

When implementing equality for JPA entities:

- Two new entities with `id == null` should not be considered equal merely because both are null.
- Do not blindly put Lombok's `@Data` on JPA entities, which can make `equals/hashCode/toString` traverse lazy associations.
- Consider a stable, immutable business key if genuinely fitting the domain.
- Or use an equality strategy based on assigned identity with a stable hash and proper proxy/provider support.
- Test with transient, managed, and detached entities in `HashSet`/`HashMap`.

There is no single `equals/hashCode` recipe fitting all JPA models. What must be understood is that **a generated ID can transition from unknown to known during an object's lifecycle**, so equality checks must not corrupt collections.

---

## 17. Spring Data JPA: save(), saveAndFlush(), and generators

A Spring Data JPA service often calls:

~~~java
@Service
public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public Long createOrder(String description) {
        PurchaseOrder order =
            new PurchaseOrder(description, Instant.now());

        PurchaseOrder managed = orders.save(order);

        return managed.getId();
    }
}
~~~

Depending on Spring Data JPA setup and new/detached state, `save()` usually delegates to JPA `persist()` or `merge()`. However, `save()` **does not default to flush or commit**.

When the transactional method completes normally, the transaction manager commits. With IDENTITY, INSERT may be pushed early to get the ID; with SEQUENCE, the ID may be allocated beforehand while INSERT waits for flush.

### 17.1. How does saveAndFlush() differ from save()?

~~~java
PurchaseOrder persisted = orders.saveAndFlush(order);
~~~

This requests flushing changes in the persistence context per repository semantics. It can help catch constraint violations earlier before the transactional method ends.

However:

- Flush **does not commit**.
- An error after `saveAndFlush()` can still cause the transaction to roll back.
- Having an ID after `saveAndFlush()` does not prove the record is durable.
- Calling `saveAndFlush()` inside a loop can hurt JDBC batching if each flush only contains one INSERT.

### 17.2. saveAll() does not guarantee batch inserts

~~~java
orders.saveAll(listOfOrders);
~~~

This method processes a collection of entities at the repository layer, yet **does not itself guarantee the driver sends JDBC batches**. With IDENTITY, Hibernate may still execute individual INSERTs to retrieve generated IDs.

To optimize, check strategy, `hibernate.jdbc.batch_size`, transaction boundaries, SQL logs, driver, and real performance metrics.

### 17.3. Transaction propagation can change flush/commit counts

If saving each Order enters an independent transaction, the ability to group multiple INSERTs into one batch is limited even when using SEQUENCE.

Conversely, a `@Transactional` service wrapping multiple repository calls gives Hibernate a chance to group flushes into one unit of work. Yet large transactions also carry costs and risks; do not grow transactions endlessly just to batch.

---

## 18. Observing real SQL instead of guessing

To verify how key generation strategies affect write operations, create two entities with identical structure but different generators and run the same operations.

A simple experiment:

1. Create `IdentityOrder` with `GenerationType.IDENTITY`.
2. Create `SequenceOrder` with `GenerationType.SEQUENCE`.
3. In separate transactions, persist 10 entities of each type.
4. Record timestamps/points of `persist()`, `flush()`, `commit()`, and observed ID values.
5. Enable SQL logging and Hibernate statistics appropriately.
6. Compare statement counts, sequence calls, and actual JDBC batching.

Common Spring Boot/Hibernate logging configuration example:

~~~properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
spring.jpa.properties.hibernate.generate_statistics=true
~~~

Logger names and statistics output can vary across Hibernate versions. Hibernate 5 bind-parameter logger names typically differ from Hibernate 6. Never copy logging configuration without verifying your version and environment data-security levels.

**Do not enable bind-parameter logging in production without evaluating sensitive data.** Logged values can contain PII, tokens, or business payloads.

### 18.1. SQL logs do not necessarily reveal batch round-trips

When Hibernate logs multiple identical-looking `INSERT` statements, that does not necessarily mean the JDBC driver sent each statement as a separate round-trip. Batching can occur at the JDBC/driver layer even if the logger prints individual SQL statements.

To measure batching properly:

- Use Hibernate/provider statistics if available.
- Use a JDBC profiler or datasource proxy supporting batch visibility.
- Monitor execution time and network round-trips where tools permit.
- Compare execution plans/throughput on a real DBMS.
- Run sufficiently large workloads with warm-up and stable configuration.

### 18.2. Do not assume "fewer SELECTs" means "faster writes"

SEQUENCE with `allocationSize = 1` may issue extra `nextval` commands; IDENTITY avoids separate sequence calls yet must INSERT early. With pooled SEQUENCE, allocation trips drop and batching rises; final performance depends on latency, driver, indexes, triggers, DB load, and concurrency.

Only benchmark total elapsed time once configuration and per-step costs are understood.

---

## 19. Common misconceptions

### 19.1. "persist() only writes to memory, never runs SQL immediately"

Not true for all strategies. IDENTITY may need to execute INSERT immediately to obtain the generated key.

### 19.2. "flush() creates the ID"

Not always true. SEQUENCE, TABLE, or UUID can allocate IDs before INSERT; IDENTITY typically needs INSERT to obtain the ID, sometimes before flush.

### 19.3. "Having an ID means commit succeeded"

False. IDs can be allocated in a transaction that later rolls back or before the row is INSERTed. Only a successful commit confirms the transaction.

### 19.4. "IDENTITY never batches on any stack"

In many Hibernate versions, JDBC insert batching for IDENTITY entities is restricted/disabled. Yet this is an ORM/driver implementation behavior, not a theorem for every JPA provider and DBMS. Verify on your specific stack.

### 19.5. "SEQUENCE is always faster than IDENTITY"

Not for every workload. SEQUENCE favors preallocation and batching, but for a handful of small INSERTs, misconfigured sequences, or DB-specific overhead, benchmark outcomes can vary.

### 19.6. "allocationSize = 50 means 50 rows INSERTed at once"

False. Allocation size governs **ID range allocation**, not the number of records in a JDBC batch. `hibernate.jdbc.batch_size` is a separate setting with its own SQL-shape/driver conditions.

### 19.7. "AUTO is a fixed strategy"

No. AUTO delegates to the provider; dialect, ID type, and version can alter the actual choice.

### 19.8. "Setting FlushModeType.COMMIT defers all INSERTs"

No. Key generation or dependencies can still drive early SQL. COMMIT does not turn IDENTITY into SEQUENCE.

### 19.9. "Switching IDENTITY to SEQUENCE only takes editing the annotation"

No. You must evaluate DDL, existing data, safely synchronizing the sequence with max ID, concurrency, other writers, migrations, and FK mappings.

### 19.10. "Database sequences guarantee order numbers never skip"

No. Rollbacks, caching, allocation, and restarts can leave gaps. Build a dedicated business numbering service if true gapless sequences are required.

### 19.11. "saveAll() is JDBC batching by default"

No. `saveAll` is simply a repository API handling multiple entities. Batching depends on generator, Hibernate, and driver.

### 19.12. "One logged SQL statement equals one round-trip"

Not necessarily. Drivers can batch statements or use optimized protocols. Measure at the right layer.

---

## 20. Choosing a key generation strategy by need

No single strategy fits every application. A guideline table:

| Scenario | Suggestion to evaluate | Why |
|---|---|---|
| Small CRUD app, DB with good identity | `IDENTITY` | Simple; batching is not a primary requirement |
| Heavy INSERTs needing JDBC batching | `SEQUENCE` + suitable allocation | Can know ID before INSERT, enabling write batching |
| DB with native sequences and high latency | Pooled SEQUENCE | Reduces ID-allocation round-trips |
| DBMS lacking suitable sequences | `IDENTITY` or TABLE if justified | Weigh performance/portability/locking |
| Multi-node distributed identifiers | UUID or distributed ID generator | Can allocate IDs without coordinating a single DB identity column |
| Reference data with stable codes | Assigned business key | No generator needed if code is an immutable unique identity |
| Documents needing strict continuous serials | Dedicated business serial, not PK generator | PK generators have no gapless contract |
| Heavy parent–child graphs and bulk inserts | SEQUENCE/UUID can help | Early IDs and dependency-ordered SQL capability |
| Switching DBMS/provider | Declare strategy explicitly + integration tests | AUTO/identity/sequence semantics may differ |

### 20.1. Checklist before changing generators

Before migrating from IDENTITY to SEQUENCE or changing allocation size in production:

1. Identify DBMS, dialect, and Hibernate/JPA versions.
2. Inspect actual schema and existing data.
3. Determine generators **per entity**, not just a global annotation habit.
4. Check sequence/table generators and corresponding migrations.
5. Identify other applications writing to the table or sharing the sequence.
6. Assess effects on batching and INSERT/FK ordering.
7. Verify idempotency, events, external IDs, and rollback impact.
8. Verify optimistic locking, duplicate keys, and transaction concurrency.
9. Run integration tests on a DBMS close to production.
10. Execute controlled migrations without resetting IDs or colliding with sequences while writers remain active.

### 20.2. Separate generator tuning from optimizing the entire write path

Even with pooled SEQUENCE, write throughput still depends on:

- Number of indexes and unique constraints.
- Transaction isolation/locking.
- Entity size and column types.
- Triggers, computed columns, and callbacks.
- FKs and parent–child write order.
- Network latency, connection pool, and driver.
- Batch size, flush cadence, and persistence-context memory.
- Concurrent writers and DB capacity.

Do not pick a key generation strategy as a "speed trick" while ignoring the rest of the write pipeline.

---

## 21. Practice exercises

### Exercise 1 — When does IDENTITY execute INSERT?

Given an entity with:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

After calling `em.persist(entity)`, why might Hibernate have to send INSERT before `flush()`? How does that affect batching?

**Hint:** The ID is generated by the database on INSERT; the provider must retrieve the generated key. In common Hibernate setups, this restricts JDBC insert batching.

### Exercise 2 — SEQUENCE and flush

Given entity:

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "product_seq_gen"
)
@SequenceGenerator(
    name = "product_seq_gen",
    sequenceName = "product_id_seq",
    allocationSize = 1
)
private Long id;
~~~

Explain why the ID can exist before INSERT, what `flush()` will do, and how `rollback()` can cause sequence gaps.

### Exercise 3 — allocationSize differs from jdbc.batch_size

A team configures:

~~~properties
hibernate.jdbc.batch_size=40
~~~

and mapping:

~~~java
@SequenceGenerator(
    name = "my_gen",
    sequenceName = "my_seq",
    allocationSize = 50
)
~~~

Do the numbers 40 and 50 mean the same thing? Which controls ID range allocation, and which controls JDBC statement batching?

**Hint:** They are two independent mechanisms. ID allocation does not automatically dictate INSERT batching.

### Exercise 4 — Parent–child write order

Order uses IDENTITY; OrderItem has a NOT NULL FK to Order. When persisting Order with three Items, why might the ORM need to INSERT Order early to get its ID? If Order uses SEQUENCE, what changes regarding when IDs are known and action queue organization?

### Exercise 5 — saveAndFlush is not commit

A service calls `repository.saveAndFlush(order)`, observes an ID and success, then throws an exception causing the transaction to roll back. Does the Order exist in the database afterward? Should an "Order created" event be sent right after `saveAndFlush`?

**Hint:** Flush does not commit; rely on transaction outcomes or an outbox.

### Exercise 6 — AUTO between H2 and PostgreSQL

An application uses AUTO, running integration tests on H2 and production on PostgreSQL. Explain why different behavior in INSERT timing and batching can occur, and propose how to verify it.

### Exercise 7 — Benchmarking 1,000 INSERTs

Design an experiment comparing IDENTITY and pooled SEQUENCE for 1,000 entities:

- What should the transaction scope be?
- Which Hibernate settings should be enabled?
- Which metrics besides total time should be observed?
- Why must it run on a real DBMS?
- How should flush cadence and the first-level cache be controlled?

### Exercise 8 — Migrating strategies in production

A table has 10 million rows and uses IDENTITY. The dev team wants to switch to SEQUENCE to support batching. List the minimum migration steps before changing the annotation: determining where the new sequence starts, checking concurrent writers, schema changes, provider version, deployment, and rollback plan.

### Exercise 9 — Missing numbers in an ID sequence

A table has IDs 101, 103, 104. Can you conclude row 102 was deleted? Which factors in generators/transactions can create gaps?

**Hint:** Rollbacks, caching, allocation, failed inserts, and restarts; do not conclude from IDs alone.

---

## 22. Key takeaways

- **Key generation strategies affect the write path**, not just ID values.
- **IDENTITY** usually needs INSERT for the DB to allocate the ID; with Hibernate it can force early INSERTs and restrict JDBC insert batching.
- **SEQUENCE** can allocate IDs before INSERT, allowing INSERT deferral until flush and enabling batching.
- **`allocationSize`** manages ID range allocation; **`jdbc.batch_size`** manages JDBC statement batching—they are not the same setting.
- **TABLE** uses an allocation table, adding update operations and potential contention.
- **AUTO** depends on provider, dialect, version, and ID type; do not guess the true strategy from the annotation alone.
- **JVM-generated UUIDs** and **assigned IDs** can be known before writing rows, yet say nothing about durability or record order.
- **`persist()`, `flush()`, and `commit()` differ.** Having an ID or having flushed does not mean data committed.
- **`FlushMode.AUTO/COMMIT`** influences synchronization timing, without removing ID-allocation requirements of the chosen strategy.
- **Parent–child relationships** can enforce INSERT ordering via FKs. Pre-allocated IDs help organize write queues, but do not allow inserting children before parents if FKs forbid it.
- **Rollbacks can leave key gaps**; do not use IDENTITY/SEQUENCE as gapless business voucher codes.
- **`saveAll()` is not synonymous with JDBC batching.** Inspect SQL, driver, Hibernate statistics, and the real database.
- Before changing generators in production, review **schema, data, sequence increments, Hibernate version, transactions, concurrency, and migrations**.

**Conclusion:** JPA writes data using a persistence context and transaction model, while the key generation strategy determines when an entity can receive its identity. IDENTITY typically couples key allocation with INSERT; SEQUENCE and several other generators decouple these two steps, thereby shaping flushing, SQL ordering, and batching. Understanding these differences helps select generators based on real workloads, preserve relationship correctness, and avoid mistaking an allocated ID for a committed record.
