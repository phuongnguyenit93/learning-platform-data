# Evaluating the Impact of Key Generation Strategies on Write Performance in JPA

In a Java Persistence API (JPA) application, every entity needs an **identity** so the persistence context can distinguish objects and the database can enforce primary keys, foreign keys, and related constraints. Key generation strategies such as `IDENTITY`, `SEQUENCE`, `TABLE`, `AUTO`, and `UUID` differ in more than just how an ID value is obtained. They also affect **when `INSERT` executes, database round-trip counts, JDBC batching capability, lock contention, index size, how cascades persist graphs, and concurrent write performance**.

For example, when saving 10,000 Orders:

- If the provider must execute each `INSERT` individually to receive an ID produced by an `IDENTITY` column, it may struggle to combine multiple `INSERT`s into the same JDBC batch.
- If IDs are preallocated through a database sequence with pooling, the provider can group multiple entity `INSERT`s sharing the same SQL shape.
- If a generator table is used and each ID requires updating a row in the generator table, that row can become a contention hotspot across workers.
- If application-generated UUIDs are used, the DB ID-request step can be skipped, yet random key patterns may affect B-tree index fragmentation and size depending on DB/storage engine.
- If `AUTO` is chosen, the provider decides the strategy by dialect and version; performance may change when upgrading libraries or switching databases.

No strategy is **always fastest** for every workload. This lesson belongs to the **Performance** chapter of the **Data Persistence Relational Access ORM JPA** topic, focusing on how to evaluate key generation strategies against real workloads, real providers, real databases, concurrency requirements, and data correctness.

Goals after this lesson:

1. Understand what `@Id`, `@GeneratedValue`, and each `GenerationType` actually control.
2. Distinguish **ID assignment** from **`INSERT`, `flush`, and `commit`**.
3. Understand why the timing of ID availability affects JDBC insert batching and persisting parent–child relationships.
4. Know the role of `@SequenceGenerator(allocationSize)` and generator pooling, as well as sequence-mismatch configuration risks.
5. Recognize `TABLE` generator lock hotspots and index locality effects of integer vs. UUID keys.
6. Design fair benchmarks: SQL round trips, throughput, p95/p99 latency, lock waits, batch utilization, CPU, memory, and index size.
7. Make conditional choices for PostgreSQL, MySQL, SQL Server, Oracle, or other databases.
8. Avoid confusing an allocated ID with a committed transaction, and avoid using technical IDs as strictly gapless business sequence numbers.

---

## 1. Why Is Key Generation a Factor in Write Performance?

Suppose a service creates an Order:

```java
PurchaseOrder order = new PurchaseOrder(...);

em.persist(order);

em.flush();
```

The provider must ensure every persistent entity has a valid identity. However, the **sequence for obtaining identity** varies by strategy:

```text
Strategy A: ID from INSERT
Application -> INSERT -> Database assigns ID -> Provider reads ID

Strategy B: ID from SEQUENCE
Application -> NEXT VALUE -> Provider has ID
            -> INSERT (batchable)

Strategy C: ID from APP
Application creates UUID/ID
            -> INSERT (batchable)

Strategy D: ID from generator table
Application -> lock/read/update generator row -> Provider has ID
            -> INSERT
```

Each arrow talking to the database can represent a network round trip or part of a statement/batch. Providers, drivers, and databases can optimize different steps; the diagram shows only the fundamental mechanism.

### 1.1. ID Generation Is More Than a Number-Generating Function

Indirect effects often outweigh the cost of generating a number:

- The provider may have to `INSERT` early just to know the ID.
- The JDBC statement may need `getGeneratedKeys()`.
- Multiple entity `INSERT`s may fail to group into the same batch as desired.
- A global generator row may lock while concurrent transactions allocate IDs.
- Primary key type affects FK width and secondary index storage.
- Random-key insertions can affect B-tree page splits/cache locality.
- Having to wait for keys to wire parent–child relationships or write outbox rows.
- Generator caches/blocks can leave numeric gaps on rollback/restart.

### 1.2. Evaluation Must Include Correctness

An ID generator must never produce duplicate IDs. A fast strategy that breaks uniqueness, collides across cluster IDs, or produces invalid FKs is not a valid option.

---

## 2. Distinguishing Entity ID from Business Identifier

An Order can carry two fields:

```java
@Id
private Long id;

@Column(name = "order_number", unique = true)
private String orderNumber;
```

`id` is the **technical primary key**, used for entity identity and relationships. `orderNumber` is a **business identifier**, potentially displayed to customers and governed by rules such as tenant-wide uniqueness, year prefixes, or human readability.

### 2.1. Technical IDs Need Not Be Contiguous

Database sequences, identity counters, and UUIDs can create **gaps** due to rollbacks, restarts, cache loss, or competing transactions. Gaps are generally not bugs.

### 2.2. Do Not Use ID Gaps to Infer Failed Transactions

A sequence may allocate an ID before a transaction rolls back; that number is not returned. Having an ID value does not mean the row committed.

### 2.3. When Business Rules Require Regulated Invoice Numbers

A requirement for "non-duplicate invoice numbers following official allocation/auditing rules" needs dedicated business logic, ledgers, and concurrency controls. Never assume `@GeneratedValue` guarantees gapless numbering.

### 2.4. Surrogate Keys and Unique Business Keys Can Coexist

A usually clean design:

```sql
PRIMARY KEY (id),
UNIQUE (tenant_id, order_number)
```

Pick `id` to optimize relationships and storage, while using a separate unique constraint to protect business identity.

---

## 3. Overview of Standard JPA GenerationTypes

Common strategies:

```java
GenerationType.IDENTITY
GenerationType.SEQUENCE
GenerationType.TABLE
GenerationType.AUTO
GenerationType.UUID
```

`GenerationType.UUID` was standardized in **Jakarta Persistence 3.1**; if a codebase uses JPA 2.x or Jakarta Persistence 3.0, this enum value may not exist. Verify API version and provider support before applying it.

| Strategy | Primary ID Source | ID Usually Known Before INSERT? | What to Evaluate |
|---|---|---|---|
| `IDENTITY` | DB identity/auto-increment column | Usually no | Early INSERT, generated keys, batching |
| `SEQUENCE` | Database sequence | Usually yes | `NEXTVAL` calls, allocation/pooling |
| `TABLE` | Generator table simulating sequence | Usually yes after generator op | Contention, row locks, extra DML |
| `AUTO` | Provider/dialect decides | Not fixed | Portability, config, version upgrades |
| `UUID` | Provider/spec UUID generator | Often possible before INSERT | App/DB generation, key size, index locality |

"Usually" in the timing column describes common behavior, **not a SQL timing guarantee for every JPA implementation**.

---

## 4. @Id and @GeneratedValue

A simple entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String status;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
}
```

`@Id` defines the identifier mapping; `@GeneratedValue` tells the provider the value generation strategy.

### 4.1. GeneratedValue Does Not Equal a Database Trigger

Some strategies rely on the database assigning the ID at `INSERT`; others fetch values beforehand via a sequence/table or provider generator. Do not think of every `@GeneratedValue` as a SQL trigger.

### 4.2. Primitive vs. Wrapper IDs

A new entity usually has `Long id == null` before assignment, whereas `long id` defaults to `0`. Wrapper types make distinguishing new/assigned state easier in many designs, though you still need to check repository/provider and codebase `isNew` semantics.

### 4.3. Do Not Manually Assign Generated IDs Arbitrarily

If an entity uses provider-generated identity, manually setting an arbitrary ID can cause the provider to view the entity as detached or handle `persist`/`merge` unexpectedly. If application-assigned IDs are desired, design the strategy and new-entity detection explicitly.

### 4.4. IDs Must Stay Immutable Once Assigned

Primary keys must not be mutated by business code once an entity is managed/persistent. Relationships, equality, and persistence-context identity depend on them.

---

## 5. How Does IDENTITY Work?

Example:

```java
@Entity
public class IdentityOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String orderNumber;
}
```

Database has an identity column:

```sql
CREATE TABLE identity_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(80) NOT NULL
);
```

The SQL above uses a supporting dialect syntax such as PostgreSQL; MySQL commonly uses `AUTO_INCREMENT` and SQL Server has its own `IDENTITY` syntax.

### 5.1. ID Created by INSERT

A typical flow:

```text
em.persist(order)
    |
    v
INSERT INTO identity_order (order_number)
VALUES (?)
    |
    v
DB generates ID (e.g., 10421)
    |
    v
Provider receives generated key
    |
    v
order.id = 10421
```

The provider may execute the `INSERT` early when it needs the generated key. That gives it different SQL timing compared to sequence/app-assigned IDs whose values can be known earlier.

### 5.2. Why Does This Affect Batching?

In an ORM such as Hibernate, identity-generated IDs commonly limit or disable JDBC `INSERT` batching for those entities, because the provider needs each `INSERT`'s ID to manage identity and cascades. This is **common implementation behavior to verify per provider/version**, not a claim that no JDBC driver or database can ever batch `INSERT`s with generated keys.

### 5.3. JDBC `getGeneratedKeys()`

JDBC provides a mechanism to retrieve generated keys from `INSERT`, yet the cost and timing depend on driver and database. Some drivers handle multi-row `INSERT` and `RETURNING`/generated-key retrieval better; whether an ORM leverages them for entity identity is a separate question.

### 5.4. Advantages

- Simple and natural on DBs with auto-increment/identity.
- Database enforces ID uniqueness.
- No sequence name/allocation configuration needed in JPA entity mappings.
- Can suit low-to-moderate write workloads, especially when the database lacks native sequences.

### 5.5. Potential Costs

- Many `INSERT` round trips during bulk writes.
- Less ability to group `INSERT`s sharing the same SQL shape into one JDBC batch in some ORMs.
- Must retrieve generated keys before the provider resolves certain references.
- Hard to leverage full write-behind for entities requiring immediate identity.

### 5.6. Do Not Conclude IDENTITY Is Always Poor

If a workload creates one entity per request, network latency is low, and other business logic/I/O dominates, batching differences may be negligible. When a database/driver/provider has special optimizations, empirical results may also defy expectations.

---

## 6. How Does SEQUENCE Work?

Example:

```java
@Entity
public class SequenceOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "order_seq_generator"
    )
    @SequenceGenerator(
        name = "order_seq_generator",
        sequenceName = "order_id_seq",
        allocationSize = 50
    )
    private Long id;

    private String orderNumber;
}
```

Assume the database supports native sequences. The JPA provider can obtain the ID via the sequence before `INSERT`.

### 6.1. Basic Flow

```text
Provider needs ID
     |
     v
NEXT VALUE / NEXTVAL from database sequence
     |
     v
Provider knows entity.id
     |
     v
Queue INSERT in batch/action queue
     |
     v
Flush/commit -> INSERT per batching strategy
```

### 6.2. Why Are Sequences Often Favorable for Batching?

Because the provider knows IDs before `INSERT`, it can add multiple entity `INSERT`s sharing the same SQL shape into a JDBC batch. Fetching IDs and sending `INSERT`s are separated into two stages.

### 6.3. One Sequence Call per ID Still Costs Overhead

If the generator hits the DB for `NEXTVAL` on every entity, 10,000 entities can take ~10,000 ID-fetch steps, excluding `INSERT`s. Hence `allocationSize` and provider optimizers merit evaluation.

### 6.4. SEQUENCE Is Not Equally Ubiquitous Across All DBs

PostgreSQL and Oracle have native sequences. Some other databases/versions have comparable features with differing syntax and driver semantics. MySQL traditionally relies on auto-increment and lacks PostgreSQL-style native sequence objects, so picking `SEQUENCE` requires checking dialect/provider support.

---

## 7. @SequenceGenerator and allocationSize

Annotation:

```java
@SequenceGenerator(
    name = "order_seq_generator",
    sequenceName = "order_id_seq",
    initialValue = 1,
    allocationSize = 50
)
```

`allocationSize` describes how many ID values are allocated per group under generator semantics. JPA's default `@SequenceGenerator` value is **50**, yet do not assume every provider uses the identical optimizer algorithm.

### 7.1. Meaning When Pooling

When a provider uses allocation/pooling, it can fetch one sequence value from the DB to hand out **multiple IDs in memory** rather than making one DB round trip per ID.

One way to visualize it:

```text
Acquire block for range 1001..1050
    -> Order A = 1001
    -> Order B = 1002
    -> ...
    -> Order Z = 1050

Block exhausted -> fetch next block
```

This diagram illustrates only the concept. Optimizers like `pooled`, `pooled-lo`, or `hi/lo` compute boundaries differently depending on implementation.

### 7.2. Where Does Performance Improve?

It cuts round trips spent on ID allocation. Meanwhile IDs remain known before `INSERT`, enabling the provider to keep batching JDBC `INSERT`s.

### 7.3. allocationSize Does Not Equal batch_size

These two parameters solve two distinct issues:

- **`allocationSize`**: how the provider requests/allocates a block of IDs.
- **JDBC `batch_size`**: how many SQL executions the provider groups into one batch.

Increasing `allocationSize` does not enable JDBC batching; enabling JDBC batching does not optimize sequence allocation.

### 7.4. allocationSize=1

Typically forgoes pooling multiple IDs per sequence fetch. This can be easier to manage when migrating legacy sequences, yet increases DB calls under heavy write loads.

### 7.5. Large allocationSize

Reduces allocation round trips in many implementations, yet can **waste unused IDs** when app instances restart/crash and can widen gaps. For surrogate IDs, gaps are normally acceptable.

### 7.6. Do Not Treat allocationSize as "Rows Written per Batch"

If `allocationSize = 50` and only 1 entity is persisted, the provider does not insert 50 rows. It merely reserves **capacity to hand out IDs**.

---

## 8. Distinguishing JPA allocationSize from Database SEQUENCE CACHE

A database sequence can be configured as:

```sql
CREATE SEQUENCE order_id_seq
    START WITH 1
    INCREMENT BY 50
    CACHE 100;
```

This is **illustrative DDL** for a configuration matched to a JPA/provider optimizer; it is not mandatory syntax for every `@SequenceGenerator`.

There are at least two related but distinct mechanisms:

1. Provider-level ID allocation/pooling: the provider holds a block of IDs in the application.
2. Database sequence cache: the DB caches sequence metadata/values internally to cut internal I/O in the sequence implementation.

### 8.1. `CACHE 100` Does Not Mean Hibernate Receives 100 IDs per NEXTVAL

Database caching can make `NEXTVAL` faster inside the DB, yet does not reduce how often the application sends `NEXTVAL`. To cut network calls, check the provider allocation optimizer.

### 8.2. `INCREMENT BY` Must Match the Optimizer

Some Hibernate pooled optimizers require the DB sequence increment to match `allocationSize`, e.g., 50. If JPA configures `allocationSize=50` while the DB sequence actually increments by 1 under a strategy expecting 50, the provider may fail a startup check or risk issuing colliding IDs if misconfigured unchecked.

**Never apply "set increment=50" as a universal portable rule across all providers.** Read your provider/version's generator algorithm and match DDL/metadata accordingly. Some generator patterns use hi/lo or different pooling math.

### 8.3. Multiple Application Nodes

If multiple instances allocate IDs concurrently, the generator algorithm must prevent block overlaps. Properly configured native sequences handle this cleanly. Hand-rolling an in-memory Java block cache without proper backing locks easily produces duplicate IDs across nodes.

### 8.4. Sequence Gaps After Restarts

Database cache drops and provider local allocation drops can leave gaps even when transactions roll back or apps crash before exhausting a block. Never turn a sequence ID into a contiguous-by-law business number.

---

## 9. Example Comparing SEQUENCE allocationSize=1 vs. 50

Assume the provider uses a compatible pooling mechanism and writes 5,000 Orders.

| Component | `allocationSize=1` | `allocationSize=50` |
|---|---|---|
| IDs needed | 5,000 | 5,000 |
| DB allocation calls | Potentially near 5,000 | Potentially near 100 |
| `INSERT` rows | Still 5,000 | Still 5,000 |
| `INSERT` batching ability | Config/provider dependent | Config/provider dependent |
| Gaps on restart | Usually fewer | Potentially larger |
| Generator config sensitivity | Yes | Yes; must match DDL/optimizer |

This is a **theoretical calculation** for an optimizer allocating 50 IDs per call—not measured benchmark data and not behavior guaranteed by JPA across every implementation.

### 9.1. Bottlenecks Can Shift

Once sequence calls drop, the throughput limiter may shift to JDBC `INSERT` batching, disk WAL, index contention, FK checks, or transaction commit latency.

### 9.2. Measure Both SQL and Network

A provider may emit `NEXTVAL` via a separate statement or allocate IDs differently. SQL logs, statement counters, and driver instrumentation reveal what happens rather than guessing from annotation names.

---

## 10. How Does the TABLE Generator Work?

`TABLE` uses a table to store sequence values and simulate an identity source.

```java
@Entity
public class TableOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.TABLE,
        generator = "order_table_generator"
    )
    @TableGenerator(
        name = "order_table_generator",
        table = "id_generator",
        pkColumnName = "generator_name",
        valueColumnName = "next_id",
        pkColumnValue = "order",
        allocationSize = 50
    )
    private Long id;
}
```

Illustrative table:

```sql
CREATE TABLE id_generator (
    generator_name VARCHAR(100) PRIMARY KEY,
    next_id BIGINT NOT NULL
);
```

Containing rows such as:

```text
generator_name | next_id
order          | 10001
invoice        | 50001
```

### 10.1. Allocating IDs via Table Updates

A provider may run logic akin to:

```text
BEGIN generator operation
  SELECT next_id ... FOR UPDATE
  UPDATE id_generator SET next_id = next_id + block_size
COMMIT generator operation
```

Exact locking, transactions, and SQL strategy depend on provider/dialect. Do not treat this snippet as a universal SQL template for all `TABLE` generators.

### 10.2. Contention Hotspot

If many concurrent workers request Order IDs, operations contend on the same `generator_name='order'` row. Under concurrent writes, lock waits can dominate the simple cost of computing an integer.

### 10.3. `allocationSize` Helps Yet Does Not Remove Contention

Pooling multiple IDs per generator update reduces how often the row is locked/updated, yet shared generator state and DML overhead remain.

### 10.4. When Can TABLE Be Useful?

When the database lacks suitable sequences and portability or legacy schema demands make `TABLE` acceptable after measuring concurrency. Never pick `TABLE` by default just because it runs across many dialects.

### 10.5. Risk of a Global Generator Row

If all entity types share one generator row, contention worsens. Splitting segments/rows lowers contention at the cost of extra configuration and operational complexity.

---

## 11. AUTO: Convenient Yet No Fixed Cost Model

```java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
```

`AUTO` lets the provider pick a strategy based on database, generator metadata, mapping, and version.

### 11.1. Do Not Infer AUTO = IDENTITY

In certain Hibernate/dialect combinations, `AUTO` selects a sequence-based strategy; elsewhere it may pick table/identity or a provider-specific generator.

### 11.2. Migrations Can Alter Behavior

Switching databases or upgrading Hibernate/EclipseLink can alter generated DDL, naming conventions, default allocation sizes, or optimizers. Benchmarks should always record the **effective generator**, not merely the `AUTO` annotation.

### 11.3. When Is AUTO Acceptable?

When the application has no strict write-performance or portability requirements and the effective generator is verified. For write-intensive services, explicit strategies avoid surprises and simplify matching DDL.

### 11.4. Do Not Confuse Portability to Run with Optimality

`AUTO` helps identical code run across multiple DBs, yet each DB has its own bottlenecks and optimal strategies. Real portability requires per-dialect testing and tuning, not just a single annotation.

---

## 12. UUID Standardized in Jakarta Persistence 3.1

Example:

```java
@Entity
public class UuidOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    private String orderNumber;
}
```

Starting in Jakarta Persistence 3.1, `GenerationType.UUID` is a standard strategy. If a codebase still uses `javax.persistence` or Jakarta Persistence 3.0, inspect provider-specific UUID generator extensions.

### 12.1. How Does UUID Help the Write Path?

If the UUID is generated by the application/provider before `INSERT`, no separate DB round trip is needed to fetch an ID. The provider can batch `INSERT` operations where supported.

### 12.2. Do Not Assume the UUID Version

`GenerationType.UUID` specifies UUID generation, not that every provider always outputs UUIDv4 or UUIDv7. Check spec/version/provider behavior.

### 12.3. UUID Does Not Eliminate DB Uniqueness

You still need a primary key/unique constraint. Collision odds are tiny with compliant generators and sufficient entropy, yet correctness still rests on DB constraints and sound implementation.

### 12.4. UUID Can Suit Multi-Node Topologies

Each node can mint IDs without hitting a central database sequence, reducing network/DB dependency during ID allocation. You must still trust the RNG, library, or distributed algorithm used.

---

## 13. Application-Assigned IDs

Another approach is assigning the ID before invoking JPA:

```java
@Entity
public class AssignedUuidOrder {

    @Id
    private UUID id;

    private String orderNumber;

    protected AssignedUuidOrder() {}

    public AssignedUuidOrder(String orderNumber) {
        this.id = UUID.randomUUID();
        this.orderNumber = orderNumber;
    }
}
```

No `@GeneratedValue` is used; the application supplies the ID.

### 13.1. Characteristics

- ID is available prior to `persist`.
- Zero DB ID-allocation round trips.
- Can support batching if provider/mappings allow.
- Database still checks primary key uniqueness.
- Application owns type correctness, uniqueness, and lifecycle.

### 13.2. Spring Data `save` and New-Entity Detection

With a non-null assigned ID upon entity construction, certain `JpaRepository.save()` paths check ID nullability, `@Version`, or `Persistable` to choose `persist` vs. `merge`. Misclassification as an existing entity can cause unintended `SELECT`/`merge` work.

**Benchmarks must verify whether `persist` or `merge` actually executes**, rather than blaming "slow UUIDs" when the cause is repository new-state detection.

### 13.3. `UUID.randomUUID` Is Not Every Provider's Generator

This is a Java standard-library API; it does not necessarily match `GenerationType.UUID` or Hibernate's own UUID annotations across versions.

---

## 14. Random UUIDs and Index Performance

A UUID is typically 128 bits, or **16 bytes** in binary form. Stored as canonical text, UUID strings are **36 characters** including hyphens, consuming more bytes depending on charset and index representation.

### 14.1. Compared to BIGINT

A `BIGINT` typically takes 8 bytes. Binary 16-byte UUID keys are wider and can make:
- Primary key indexes larger.
- Foreign-key columns/indexes wider.
- Secondary indexes consume extra storage on some engines.
- Memory/cache locality and disk I/O shift.

Exact impact depends on how the DB stores clustered indexes, heaps, and secondary indexes.

### 14.2. Random Insertion vs. Sequential Insertion

Random UUIDs scatter B-tree inserts across many pages, raising page splits and cache misses on large workloads. Sequential numeric IDs favor rightmost-page locality, though under heavy concurrency they can also encounter contention on hot append pages.

### 14.3. Do Not Claim UUIDs Are Always Slow

On small or medium workloads, differences can be negligible. Database engine, fillfactor, clustering, SSDs, WAL, page cache, and indexing choices all shape outcomes.

### 14.4. UUID Storage Mapping

PostgreSQL has a native `uuid` type; some databases use `BINARY(16)` or other representations. A JPA `UUID` field does not guarantee identical physical column types across every dialect.

### 14.5. Never Treat UUID as a Security Control

An unguessable ID does not replace authentication/authorization. APIs must enforce tenant/resource access checks even when keys are UUIDs.

---

## 15. UUIDv7 and Time-Ordered Keys

Some systems adopt UUIDv7 or other time-ordered identifiers to combine distributed ID generation with better index locality than random UUIDv4.

### 15.1. Do Not Equate with Default GenerationType.UUID

Mandating UUIDv7 specifically may require an application generator, provider extension, or compatible library. Do not assume `@GeneratedValue(strategy=UUID)` yields UUIDv7 on every stack.

### 15.2. Potential Benefits

Timestamp-ordered keys keep insertion patterns roughly chronological, reducing part of the random-page writes in some indexes.

### 15.3. Trade-Offs

- Embedded timestamps leak rough creation timing.
- Clock drift and concurrency must be handled by the generator.
- Time ordering does not guarantee strict transaction commit ordering.
- Physical DB representation must preserve ordering semantics for index benefits to hold.

### 15.4. Benchmark Instead of Guessing from Algorithm Names

Compare UUIDv4, UUIDv7, and BIGINT under the **same schema, DB, indexing, and concurrency profile**. A different index layout can invert expectations.

---

## 16. Snowflake/ULID/KSUID and Other Distributed IDs

Beyond standard JPA strategies, applications can adopt distributed ID algorithms.

Example:

```java
@Id
private Long id;  // Assigned by app from ID service.
```

Or:

```java
@Id
private String id; // String ID, if schema impact was evaluated.
```

### 16.1. Benefits

IDs can be generated before `INSERT`, eliminating database round trips on the hot write path and supporting per-node distribution if implemented soundly.

### 16.2. Risks

- Colliding worker/node IDs.
- Clock rollback or clock drift.
- Per-millisecond sequence overflow.
- Centralized generator service becoming a bottleneck.
- Painful migrations if ID format changes.
- Wide string keys inflating indexes and FKs.

### 16.3. Not All Are Portable JPA Generators

JPA can map **application-assigned ID values**, yet Snowflake/ULID/KSUID are not standard `GenerationType` options. Provider extensions are required if you want automatic lifecycle invocation.

### 16.4. Uniqueness Must Still Be Enforced at the DB

Even when a generator is claimed never to collide, PK/`UNIQUE` remains the final safeguard.

---

## 17. What Costs Do Natural Keys and Composite Keys Carry?

Not every entity uses a generated surrogate ID. Example:

```java
@EmbeddedId
private OrderLineKey id;
```

or `@IdClass` with `(orderId, lineNumber)`.

### 17.1. When Beneficial

Composite keys naturally express identity in certain join tables, association entities, or models with immutable composite identifiers.

### 17.2. Costs

- Wide foreign keys/indexes if keys span multiple columns.
- Query joins requiring multiple predicates.
- Mutable business fields do not belong in primary keys.
- More complex equality/`hashCode`.
- Lack of sequence calls does not guarantee good batching.

### 17.3. Unique Natural Key + Surrogate Key

An operationally simpler design often uses a narrow generated PK for relationships alongside a separate unique constraint on the natural business key.

### 17.4. Benchmark Total Graph Cost

A BIGINT Order ID referenced by millions of OrderLines can save significant index bytes compared to a wide UUID/text key; verify on actual schema and workload.

---

## 18. How ID Timing Affects Parent–Child Relationships

Suppose:

```java
@Entity
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();

    public void addLine(OrderLine line) {
        lines.add(line);
        line.attachTo(this);
    }
}
```

```java
@Entity
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    public void attachTo(PurchaseOrder value) {
        this.order = value;
    }
}
```

### 18.1. With SEQUENCE

The provider typically knows the Order and Line IDs before `INSERT`. It can schedule `INSERT`s honoring FK dependencies and batch identical statements when batching is active.

### 18.2. With IDENTITY

The provider may have to `INSERT` the parent early to obtain its ID before inserting children referencing that FK. This hinders packing SQL into large batches.

### 18.3. Pre-INSERT IDs Do Not Bypass FK Rules

Even when an Order already has a UUID, the database still requires the parent row to exist before child inserts unless FK constraints are deferred. The provider must still order SQL properly.

### 18.4. The Owning Side Determines FK Mapping

`OrderLine.order` owns the FK in this example. Calling `order.addLine()` updates both sides before `persist`; the generator strategy does not alter JPA's owning/inverse-side rules.

### 18.5. Cascade Graphs Complicate Benchmarks

Benchmarking 10,000 single-column entities behaves differently from 1,000 Orders × 10 Lines due to FK checks, SQL shapes, multi-type allocations, and flush ordering.

---

## 19. JDBC Batching: Often a Bigger Lever Than ID Generation Overhead

JDBC batching sends multiple parameterized executions of the same SQL statement together instead of one network round trip per row.

Concept:

```text
INSERT INTO orders(id, status) VALUES (?, ?)
    Params #1
    Params #2
    Params #3
    ...
    Params #50

=> One JDBC batch, multiple row effects
```

### 19.1. JPA Does Not Require Every Provider to Batch INSERTs

JPA defines persistence operations; **SQL batching is an implementation/driver-specific capability**. Never deduce from calling `persist` in a loop that the provider batched statements.

### 19.2. Common Hibernate Properties

In certain Hibernate versions, configuration:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

can assist `INSERT`/`UPDATE` batching. These are **Hibernate-specific**, not standard JPA properties.

### 19.3. Spring Boot Mapping Example

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.generate_statistics=true
```

These settings apply only if the app genuinely uses Hibernate and runtime picks up the config. For EclipseLink, consult its separate batch-writing properties.

### 19.4. No Batching When SQL Shapes Differ

Providers normally batch SQL statements sharing the exact same shape. Interleaving entity types or dynamic `INSERT` columns degrades batch grouping. `order_inserts=true` can reorder within provider limits while preserving FK/constraint correctness.

### 19.5. Batch Size Does Not Mean Exact Rows per Network Packet

JDBC drivers encode/rewrite batches differently. Server-side executions can still occur individually; measure actual round trips and DB operations instead of inferring from settings.

---

## 20. IDENTITY and JDBC Batching: A Conditional Statement

A common saying goes: "Hibernate does not batch INSERTs when using IDENTITY." On many Hibernate ORM configurations, this accurately describes an **important practical limitation**, because the provider must fetch generated keys and commonly executes inserts one by one.

Yet to state it accurately:

1. This is **provider/version/driver-path behavior**, not an absolute limitation of SQL/JDBC.
2. A database may support `INSERT ... RETURNING`, multi-row `INSERT`, and generated keys, yet the ORM must leverage them.
3. Bulk insert/native SQL APIs can still batch effectively against an identity-column table since they **do not follow the entity lifecycle path**.
4. If an application writes one Order per request, batch utilization is inherently low; switching to `SEQUENCE` may yield little gain.
5. When writing tens of thousands of entities in a single unit of work, lost batching can become a major bottleneck.

**How to verify:** enable SQL/JDBC instrumentation and measure actual batches, prepared statements, `getGeneratedKeys()` behavior, throughput, and DB metrics.

---

## 21. Example of flush/clear When Writing Many Entities

Persisting 10,000 entities in one persistence context without clearing consumes memory for managed objects, snapshots, and dirty checking.

```java
public void insertMany(
        EntityManager em,
        List<OrderInput> inputs,
        int flushChunkSize) {

    int index = 0;

    for (OrderInput input : inputs) {
        PurchaseOrder order =
            createOrderEntity(input);

        em.persist(order);
        index++;

        if (index % flushChunkSize == 0) {
            em.flush();
            em.clear();
        }
    }

    em.flush();
    em.clear();
}
```

The snippet assumes the caller opened a transaction and `createOrderEntity` is an appropriate factory. Check relationships, cascades, and caller-retained references before clearing.

### 21.1. `flushChunkSize` Differs from JDBC `batch_size`

`flushChunkSize` governs how many managed entities accumulate per flush/clear. `batch_size` governs how the provider/driver groups SQL. They are related yet distinct.

### 21.2. `clear` Detaches Entities

After `em.clear()`, earlier entity references are no longer managed. If the app expects to keep mutating them or traversing lazy associations, behavior changes.

### 21.3. Do Not Flush/Clear Every Row When Optimizing

Flushing after every `persist` destroys batching/write-behind. Benchmark chunk sizes matching memory and transaction budgets.

### 21.4. Transaction Size Still Matters

Huge transactions hold locks longer, generate massive WAL/undo, and slow rollbacks on failure. Good benchmarks vary both batch sizes and transaction sizes rather than tuning only the ID generator.

---

## 22. Why Can Interleaved Entity Types Degrade Batching?

Consider interleaved persists:

```java
for (OrderInput input : inputs) {
    em.persist(new PurchaseOrder(...));
    em.persist(new OrderAudit(...));
    em.persist(new OutboxMessage(...));
}
```

`INSERT`s may interleave three different SQL statements:

```text
INSERT orders(...)
INSERT audit(...)
INSERT outbox(...)
INSERT orders(...)
INSERT audit(...)
INSERT outbox(...)
```

Without provider reordering, each SQL group is tiny. With `SEQUENCE`/assigned IDs, the provider has more freedom to reorder `INSERT`s; `IDENTITY` can force early execution.

### 22.1. `order_inserts` Has Trade-Offs

Hibernate `hibernate.order_inserts` helps group identical entity `INSERT`s at the expense of sorting/preparation work. FKs, cascades, and graph dependencies must still be honored.

### 22.2. Benchmark on Real Graphs

A benchmark inserting `SimpleEntity(id, name)` cannot represent a workload writing Order, Lines, Audit, and Outbox.

### 22.3. Never Reorder Relationships Against Constraints

If a child FK lacks a parent row and constraints are checked immediately, sending child `INSERT` first fails. Never hack ORM SQL queues just to get larger batches.

---

## 23. Sequence Pooling Across Multiple Application Instances

Suppose three pods simultaneously create Orders:

```text
Pod A --+
Pod B --+--> Database sequence / generator
Pod C --+
```

When the provider pools properly:

```text
Pod A gets block A
Pod B gets block B
Pod C gets block C
```

Blocks must not overlap.

### 23.1. Provider and DB Must Agree on the Algorithm

You cannot arbitrarily set an `allocationSize` in Java while keeping an incompatible DB sequence configuration. Verify DDL, generator optimizer, app versions, and migration order.

### 23.2. Rolling Deployments Risk Configuration Drift

If new pods use pooled allocation 50 while old pods use a different allocation pattern against the same sequence, migrations must be planned carefully. Do not just edit the annotation and roll out without checking compatibility.

### 23.3. Gaps Between Blocks Are Normal

Pod A restarts with 20 unused IDs left; they may be skipped. Never treat gaps as duplicate or lost business transactions.

### 23.4. No Strict Global Ordering Guarantee

Order A having a lower ID than Order B does not guarantee A committed before B. Sequence allocation, transaction durations, and concurrency make commit order diverge from key order.

---

## 24. TABLE Generator Across Multiple Nodes

When multiple pods share a generator row, you may observe:

```text
Pod A SELECT/UPDATE id_generator row -> lock
Pod B waits on row lock
Pod C waits on row lock
...
```

### 24.1. Hotspot on the Generator Table

Even when Orders write across many partitions, ID allocation funneled through a single row serializes throughput at that point.

### 24.2. `allocationSize` Reduces Lock Frequency

Allocating multiple IDs per generator operation reduces row-lock acquisitions. Still measure p95/p99 allocator latency and lock waits.

### 24.3. Do Not Confuse Row Contention with DB CPU

Low throughput paired with low DB CPU often signals lock waits or network round trips. Inspect wait events, lock queues, and transaction durations.

### 24.4. A Shared Generator Table Is an Architectural Choice

Separating rows by entity type/segment lowers contention, yet the JPA provider must still ensure multi-instance and rollback safety.

---

## 25. Comparing via a Qualitative Cost Model

Total write latency can be visualized as:

```text
Total write latency
  ~= ID allocation cost
   + SQL statement preparation
   + network/driver round trips
   + DB INSERT/constraint/index work
   + lock waits
   + flush and persistence context work
   + transaction COMMIT
   + application business work
```

This is a **qualitative model**, not an exact predictive formula.

### 25.1. Do Not Optimize the Smallest Factor

If every request calls a payment gateway taking 300 ms while ID allocation takes 1 ms, changing key strategy will not meaningfully improve endpoint p95.

### 25.2. Yet Batch Writes Have Different Cost Distributions

Creating 100,000 rows where each row triggers a separate ID-allocation call accumulates substantial network cost. Pooling/batching matters far more there.

### 25.3. Throughput and Latency Are Different

One strategy may increase total rows/s while hurting p99 under high concurrency due to lock waits. Benchmarks should measure both.

### 25.4. CPU/Disk vs. Network

A strategy that reduces network round trips while increasing random index writes can fare poorly on I/O-bound workloads. Full-stack measurements tell the truth.

---

## 26. Qualitative Pros/Cons Matrix

| Criterion | `IDENTITY` | `SEQUENCE` with Pooling | `TABLE` with Pooling | App UUID / Assigned |
|---|---|---|---|---|
| ID known before INSERT | Usually no | Usually yes | Usually yes | Yes |
| Separate SQL for ID allocation | Not strictly, ID via INSERT | Per block allocation | Via generator table | None if local |
| Typical Hibernate JDBC insert batching | Often restricted | Often favorable | Can be favorable | Can be favorable |
| Generator row hotspot | No | No single generator row | Potentially high | None if local |
| DB sequence object required | No | Yes | No | No |
| ID gaps after rollback/restart | Possible | Possible | Possible | Non-sequential; gap notion N/A |
| Index locality | Usually ascending | Usually ascending per block, not strictly commit order | Usually ascending | Depends on random vs. time-ordered |
| PK/FK width | Usually `BIGINT` | Usually `BIGINT` | Usually `BIGINT` | Binary UUID wider than `BIGINT` |
| Multi-node uniqueness | DB guarantees | DB/provider algorithm | Row lock/DB | Generator + DB constraint |
| Portability across DBs | Dialect-dependent | Depends on sequence support | Structurally wider, still vendor details | UUID type/generator mapping varies |
| Tuning levers | Identity/driver/ORM | Allocation/pooling/batching | Allocation/lock partitioning | Format/generator/indexing |

This matrix is a directional guide **and does not replace benchmarking**. Notably, "SEQUENCE with pooling" does not imply every sequence generator defaults to an optimal pooled optimizer.

---

## 27. Database-Specific Considerations

### 27.1. PostgreSQL

PostgreSQL supports identity columns, sequences, native `uuid` types, and `INSERT ... RETURNING` variants. Using JPA `IDENTITY` may still follow the ORM's identity-generated-key path even though PostgreSQL backs identity columns with sequence machinery internally. What matters is **which key-retrieval and batching path the provider picks**.

For heavy `INSERT` workloads, a properly pooled/batched sequence strategy is usually worth testing.

### 27.2. MySQL

MySQL commonly uses `AUTO_INCREMENT`. Choosing `IDENTITY` can be natural, yet if Hibernate insert batching is critical, evaluate bulk JDBC, assigned IDs, or suitable generators. Never assume a PostgreSQL `SEQUENCE` config transfers verbatim to MySQL.

### 27.3. Oracle

Oracle provides native sequences and strong driver/DB optimizations. Sequence-based generators are commonly a strong choice; `RETURNING`/batching APIs and JDBC driver version also influence throughput.

### 27.4. SQL Server

SQL Server supports identity and sequence objects in matching versions. ORM dialect and driver strategy govern generated-key retrieval/batching. Benchmark on real SQL Server with matching index design.

### 27.5. H2 and Test Databases

H2 is convenient for integration tests yet rarely reflects lock behavior, SQL dialects, network RTT, or production database optimizers. Never choose a production key strategy solely from an in-memory H2 benchmark.

### 27.6. Distributed SQL Databases

Distributed SQL engines have distinct identity/sequence/locality semantics. Understand ID allocation, hotspot distribution, and transaction retry protocols. Never assume a named `SEQUENCE` or UUID has single-node PostgreSQL costs.

---

## 28. Defining the Workload Before Benchmarking

A fair benchmark starts by answering:

- Write one entity per request or many entities per transaction?
- How many Lines per Order?
- How many tenants and app nodes?
- Write-only or mixed read/write?
- Are inserts interleaved with updates/deletes?
- Are there high-cardinality indexes or unique constraints?
- How many rows in a 95th-percentile transaction?
- Is the database in the same data center or over a WAN?
- What is target throughput in Orders/s and rows/s?
- What is the P95/P99 latency budget?
- Node count, CPU, heap, connection pool, and driver version?
- Does unrelated business I/O mask results?

### 28.1. Simulated Benchmarks Must Match Real SQL Shapes

If production writes Order + 10 Lines + 1 Audit + 1 Outbox, benchmarks should use a matching profile rather than persisting 100,000 single-field entities.

### 28.2. Do Not Substitute Query Count for Throughput

Lower query count does not guarantee lower p95 when disk I/O or index contention dominates. Conversely, an extra sequence call can be negligible if JDBC batching cuts large round trips.

### 28.3. Keep Schemas and Constraints Identical

Comparing `IDENTITY` on a heavily indexed table with `SEQUENCE` on a bare table is unfair. Keep tables, columns, indexes, FK constraints, and data distributions equivalent.

---

## 29. Designing a Minimum Benchmark Matrix

| Profile | Rows/Tx | Concurrent Workers | Strategy | Allocation | JDBC Batch | Notes |
|---|---:|---:|---|---:|---:|---|
| A | 1 | 1 | `IDENTITY` | N/A | Per provider | Single-request baseline |
| B | 1 | 1 | `SEQUENCE` | 1 | 1 | Per-ID sequence |
| C | 1 | 1 | `SEQUENCE` | 50 | 50 | Pooling may help little for 1 row |
| D | 100 | 1 | `IDENTITY` | N/A | 50 | Measure actual utilization |
| E | 100 | 1 | `SEQUENCE` | 50 | 50 | Verify pooling/batching |
| F | 100 | 16 | `SEQUENCE` | 50 | 50 | Concurrency |
| G | 100 | 16 | `TABLE` | 50 | 50 | Contention |
| H | 100 | 16 | App-assigned UUID | N/A | 50 | Index trade-off |
| I | 10 | 16 | `IDENTITY` vs `SEQUENCE` | Per config | 50 | Parent + children |
| J | 1,000 | 4 | `SEQUENCE` | 50/100 | 25/50/100 | Tuning sensitivity |

This is a **proposed matrix**, not measured results. Values like 16 workers or batch size 50 are test parameters to adjust to your production profile.

### 29.1. Warm-Up

JIT compilation, connection pools, DB buffer caches, and statement caches skew early minutes. Measure cold and steady-state separately.

### 29.2. Run Long Enough to Observe p99

A few hundred inserts are rarely enough to draw tail-latency conclusions under contention.

### 29.3. Repeat and Report Variance

If a profile runs fast once yet slowly another time due to DB background maintenance, record multiple runs and spread instead of cherry-picking the "best run."

### 29.4. Manage Benchmark Data

Each run needs a dataset strategy avoiding duplicate constraint failures, prior-run index bloat, or cleanup interference.

---

## 30. Metrics to Measure

| Metric | Why It Matters |
|---|---|
| Orders/s or rows/s | Total throughput |
| P50/P95/P99 commit latency | Tail latency seen by users/workers |
| JDBC prepared statements | Understand SQL preparation overhead |
| SQL executions/round trips | Observe ID allocation and `INSERT`s |
| JDBC batch execution count and actual batch size | Confirm whether batching happens |
| Sequence `NEXTVAL` calls | Measure allocation overhead |
| `TABLE` generator lock wait time | Detect hotspots |
| DB CPU | CPU-bound vs. lock/network-bound |
| DB WAL/redo bytes, fsync | Durable-write cost |
| Index size/page splits | Impact of key locality |
| Connection pool wait time | Connection allocation bottlenecks |
| Heap/GC allocation | Persistence context/generator footprint |
| Transaction rollback rate | Stability and failure cost |
| Duplicate PK/constraint failures | Correctness |
| ID allocation latency | Isolate generator cost |
| Network RTT | Assess value of fewer round trips |

### 30.1. Do Not Treat SQL Logs as Complete JDBC Batch Telemetry

ORM SQL logs may print the same `INSERT` repeatedly even when the driver batches them. Use proper instrumentation for JDBC batches and DB-side statements to confirm batch utilization.

### 30.2. Hibernate Statistics

Some Hibernate versions expose statistics APIs and logging for entity inserts, prepared statements, and related metrics. These are Hibernate-specific, not part of the portable JPA `EntityManager` API.

### 30.3. DB-Side Metrics

PostgreSQL has views/extensions for waits, queries, and WAL; MySQL/Oracle/SQL Server have their own diagnostics. Inspect target DB metrics directly to confirm bottlenecks.

### 30.4. Remember End-to-End Latency

If batched inserts raise throughput while degrading request p99 due to queueing or large transactions, balance against service SLOs.

---

## 31. Skeleton Benchmark Code with EntityManager

An illustrative harness for an isolated test environment:

```java
public record InsertResult(
    int inserted,
    long elapsedNanos
) {}

public InsertResult runInsertBatch(
        EntityManagerFactory emf,
        int count,
        int flushChunk) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    long start = System.nanoTime();

    try {
        tx.begin();

        for (int i = 0; i < count; i++) {
            BenchOrder order =
                new BenchOrder("batch-" + i);

            em.persist(order);

            if ((i + 1) % flushChunk == 0) {
                em.flush();
                em.clear();
            }
        }

        em.flush();
        tx.commit();

        return new InsertResult(
            count,
            System.nanoTime() - start
        );

    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw failure;

    } finally {
        em.close();
    }
}
```

`BenchOrder` must be mapped with the ID strategy under test; this code measures only a simple workload without FKs/extra effects. Transaction commit is included in the timing; to separate DB ID allocation, flush, and commit overhead, instrument each phase explicitly.

### 31.1. Choose Transaction Size Deliberately

This example uses **one transaction** for `count` entities with periodic flush/clear. Production might split across smaller transactions to cut lock durations/rollback cost; benchmark that profile as well.

### 31.2. Do Not Accidentally Exclude Commit from Measurements

Transaction completion timing governs latency and durable write throughput. A microbenchmark measuring only `em.persist()` may measure little more than in-memory scheduling.

### 31.3. Avoid Order-Number Collisions Across Runs

Using `"batch-" + i` across runs hits `UNIQUE` violations unless the schema resets or a run ID prefixes values. Benchmark harnesses must isolate data per run.

### 31.4. Never Share One EntityManager Across Threads

`EntityManager` is not thread-safe. Every worker needs its own EntityManager and transaction per framework contract.

---

## 32. Multi-Thread and Multi-Node Benchmarking

A concurrency benchmark must control:

```text
Worker 1: EntityManager A -> transactions
Worker 2: EntityManager B -> transactions
Worker 3: EntityManager C -> transactions
...
Worker N: EntityManager N -> transactions
```

### 32.1. Step Concurrency Incrementally

Test 1, 2, 4, 8, 16, 32 workers (illustrative counts) and track throughput, latency, and lock waits. Never jump straight to 500 workers and blame everything on the generator.

### 32.2. Size the Connection Pool Appropriately

If a pool has only 5 connections, 100 workers spend most of their time waiting on the pool rather than exercising sequence/table generators. Conversely, oversized pools overload the DB.

### 32.3. Multi-Node Runs Expose Certain Contention

`TABLE` generator rows and pooled sequence blocks behave differently across multiple JVMs. If production runs 10 pods, single-JVM benchmarks are insufficient.

### 32.4. CPU/Network Constraints

Running app and DB on the same host minimizes network latency, hiding the value of batching and round-trip reduction relative to production topologies.

### 32.5. Database Isolation and Lock Waits

Writing overlapping business keys causes unique conflicts that distort generator benchmarks. Distribute test data cleanly and test contention separately.

---

## 33. Comparing JPA Entity Inserts Against JDBC/Native Bulk Inserts

A high-volume ingestion app can pick among:

1. `em.persist` across managed entities.
2. Hibernate `StatelessSession` or provider-specific bulk APIs.
3. JDBC `PreparedStatement.addBatch`/`executeBatch`.
4. Native multi-row `INSERT`, `COPY`/bulk loaders, or DB-specific mechanisms.

### 33.1. Keep Comparisons Fair

JPA entity persist performs identity management, cascades, lifecycle callbacks, dirty checking, and mapping. Native bulk `INSERT` skips those layers and carries a different cost model.

### 33.2. When IDENTITY Limits JPA Batching

JDBC batch/native bulk loaders can still insert rapidly into an identity-column table via different driver/SQL paths. That does not mean JPA's `IDENTITY` path batches automatically.

### 33.3. Bulk JPQL UPDATE Does Not Generate IDs

Bulk JPQL `UPDATE`/`DELETE` acts on existing rows and is not a portable standard API for bulk-inserting new entities. Do not propose it as a direct ID-generation solution.

### 33.4. Lifecycle and Integrity

When choosing native bulk loads, ensure business validation, audit fields, versioning, unique/FK constraints, and event emission are enforced at the appropriate layer.

---

## 34. Migrating from IDENTITY to SEQUENCE

A system running on `IDENTITY` for years may want to migrate to `SEQUENCE` to improve batching. Yet migration is far more than editing an annotation.

### 34.1. Checklist for Migration

- Does the DB support sequences and matching default generator semantics?
- What is the largest existing PK?
- Do sequence start/next values avoid colliding with existing IDs?
- Does the ORM version support the chosen pooled optimizer?
- Does the DB sequence increment match `allocationSize`?
- Do other services/jobs still rely on the old identity default?
- Could rolling deployments mix both strategies during rollout?
- Are schema migrations, backup/rollback plans, and data recovery ready?
- Are foreign-key/reference semantics preserved?
- Do external consumers depend on contiguous/monotonic IDs?

### 34.2. Never Reset a Sequence to 1 on a Populated Table

Start the sequence safely past all existing IDs, with a plan protecting against concurrent inserts.

### 34.3. Never Mix Unsynchronized ID Allocators

If one service keeps using identity defaults while another uses explicit sequences without a shared allocator protocol, collisions can occur. Design system-wide migrations.

### 34.4. Deployment Rollback Is Not Just Reverting Code

Once database schema/generators change, older versions may become incompatible. Plan version compatibility carefully.

---

## 35. Migrating to UUID Requires Inspecting the Entire Schema

Switching a `BIGINT` PK to UUID can affect:

- PK columns.
- FKs in child tables.
- Join tables.
- Composite indexes.
- Message payloads.
- API identifiers and client caches.
- Data warehouse/analytics keys.
- Audit logs and external integrations.
- Backfill rules and dual-write/dual-read migrations.

### 35.1. Never Just Swap `@GeneratedValue`

Changing `Long id` to `UUID id` alters domain types, mappings, queries, and serialization contracts.

### 35.2. Cumulative Index/Storage Costs

An Order ID referenced by millions of Lines/Events can noticeably enlarge FK indexes when switched from `BIGINT` to UUID. Measure the whole schema, not just Orders.

### 35.3. Ascending Order Is No Longer Default

If the application sorts by `id DESC` to fetch recent records, random UUIDs break that assumption. Use `createdAt` + stable tie-breakers or suitable ordered ID designs.

---

## 36. Performance and Consistency During Transaction Rollbacks

Sequence/identity allocation can create unused IDs:

```text
Transaction A: gets ID 100
Transaction A: INSERT
Transaction A: ROLLBACK

Transaction B: gets ID 101
Transaction B: COMMIT
```

Row 100 does not exist; this is normal behavior for many generators.

### 36.1. Do Not Expect IDs to Be "Returned"

Database sequences are generally non-transactional in the sense of rolling back allocated `NEXTVAL`s. Reclaiming/reusing IDs causes races and risks uniqueness.

### 36.2. Having an ID Does Not Prove Commit

An assigned UUID or sequence ID prior to persist does not prove the record exists in the DB. Even a successful flush is not a commit.

### 36.3. Commit ACK Loss Is a Separate Problem

If the connection drops during `COMMIT`, the transaction may have committed even though the client receives an exception. Safe retries of Order creation require idempotency/business request keys/transaction receipts, not inspecting ID generators.

### 36.4. Reusing Generated IDs After Failure Is Non-Trivial

A detached entity from a failed transaction can still hold an ID while the row never existed—or while the row committed unbeknownst to the client. Never blindly call `persist` with the same old ID in the same EntityManager assuming rollback occurred; recovery must respect transaction and business identity contracts.

---

## 37. ID Generation and Idempotent Retries

Order-creation requests should carry a stable **business request ID**, independent of technical primary-key generation.

Example:

```java
@Entity
@Table(
    name = "purchase_order",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_order_tenant_request",
        columnNames = {"tenant_id", "request_id"}
    )
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "request_id", nullable = false)
    private String requestId;
}
```

If a client retries the same request after a network drop, `UNIQUE (tenant_id, request_id)` guarantees "one command creates at most one Order"; `SEQUENCE` or `IDENTITY` protects only technical primary-key uniqueness.

### 37.1. A New Technical ID Does Not Make a Retry a New Business Operation

A request can be resent multiple times with the same operation key, and the service should return the prior result if the first attempt succeeded.

### 37.2. Never Send Emails or Charge Cards Before Commit

Even if the ID exists early, external side effects must use outbox/after-commit or another transaction-aware design. Fast key generation does not solve distributed consistency.

### 37.3. Business Uniqueness Requires DB Constraints

Two transactions can both `SELECT` and see no existing `request_id`, then race to `INSERT`. The unique constraint arbitrates.

---

## 38. Notes on `equals`/`hashCode` with Late-Generated IDs

An entity with:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

typically has `id == null` before persist.

### 38.1. `HashSet` and Mutating IDs

If `hashCode()` relies solely on the generated ID and the object enters a `HashSet` while `id` is null, persisting assigns an ID, mutating its hash code and breaking `HashSet.contains()`.

### 38.2. Avoid Naive Mutable-Generated-ID `hashCode`

Entity equality must align consistently with lifecycle, inheritance, and proxy semantics. Multiple patterns exist; no single implementation fits every entity without trade-offs.

### 38.3. Application-Assigned IDs Simplify Part of This

UUIDs assigned in the constructor stabilize IDs before persist, though merge/detach, persistence identity, and domain equality considerations still remain.

### 38.4. Keep Equality Bugs Out of Benchmark Data Graphs

If a `Set<OrderLine>` silently loses elements because `hashCode` mutated after persist, insert counts will be wrong. Test correctness before measuring throughput.

---

## 39. ID Order and Chronological Order Are Not the Same

Even with an ascending sequence:

```text
Tx A allocates ID=100, processes slowly
Tx B allocates ID=101, commits first
Tx A commits later
```

A record with a higher ID can commit earlier. Therefore:

```sql
ORDER BY id DESC
```

is not a portable definition of "most recently committed record."

### 39.1. Use Timestamps and Tie-Breakers Appropriately

If the requirement is latest by creation time, use `created_at DESC, id DESC` when fields follow matching contracts. If true **commit order** is needed, design explicitly for DB/event-log semantics.

### 39.2. Sequence Caches Skew Cross-Node ID Ordering

One pod may hold a lower ID block while another allocates higher IDs. Cross-node allocation order is not transaction completion order.

### 39.3. UUIDv7 Is Not a Commit-Order Oracle Either

Time-ordered UUIDs reflect generator timestamps, not strict transaction start or commit order.

---

## 40. Common Configuration Mistakes

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Bulk writes still send 1 `INSERT`/round trip | `IDENTITY` path unbatched | JDBC/provider metrics |
| Switched to `SEQUENCE`, still slow | `allocationSize=1`, other bottleneck | `NEXTVAL` count, batch utilization |
| Hibernate reports sequence increment mismatch | DDL differs from optimizer allocation | Sequence DDL and annotation |
| Duplicate PK after switching generator | Misaligned allocators/migration | DB sequence state, rolling deploy |
| `TABLE` generator p99 spikes | Shared generator row lock | DB lock waits |
| High memory in UUID benchmark | Index/key size, persistence context | Heap/DB index size |
| Random UUID index queries slow | Page fragmentation/cache locality | DB physical metrics |
| `@GeneratedValue(AUTO)` changes SQL after upgrade | Provider strategy changed | Effective generator/DDL |
| Spring Data `save` issues `SELECT` before `INSERT` | Assigned ID seen as existing | `isNew`/merge semantics |
| Changed `allocationSize`, no speedup | Network/DB WRITE is real bottleneck | End-to-end tracing |
| Measuring `persist()` looks super fast | SQL deferred until flush/commit | Measure through commit |
| `batch_size=50` yet tiny actual batches | Interleaved SQL/dialect/identity | Driver/provider stats |
| EntityManager heap climbs | Too many managed entities | Flush/clear chunks |
| `OrderLine` FK failure | SQL ordering/wrong owning side | Graph mapping, flush order |
| Sequence gaps treated as data loss | Allocation/cache/rollback | Distinguish technical ID vs. business seq |
| ID exists yet Order uncommitted | ID allocated prior to commit | Transaction state/readback |
| H2 benchmark diverges from production | Different dialect/network/storage | Test on target DB |
| Throughput rises while p99 degrades | Lock contention/queueing | Tail latency/waits |
| Sequence generator hot across nodes | Pooling/config/RTT | Block allocation metrics |
| Duplicate Snowflake IDs post-deploy | Node ID/clock bug | Unique constraint/generator logs |

---

## 41. Practice Exercises

### Exercise 1. Does IDENTITY provide IDs before INSERT?

**Answer:** Normally the database assigns the key during `INSERT`; the provider needs the generated key alongside/after `INSERT`, so it may have to execute `INSERT` early.

### Exercise 2. Why does SEQUENCE aid batching?

**Answer:** The provider can usually obtain IDs before `INSERT` and queue multiple entity inserts for JDBC batching.

### Exercise 3. Is `allocationSize=50` the same as `batch_size=50`?

**Answer:** No. One governs ID allocation; the other governs SQL batching.

### Exercise 4. Does PostgreSQL sequence `CACHE 100` replace provider pooling?

**Answer:** No. Database sequence caching optimizes internally inside the DB; it does not make the provider call `NEXTVAL` only once for 100 entities.

### Exercise 5. Why check the DB sequence increment?

**Answer:** Certain pooled optimizers require the increment to match `allocationSize`. Mismatches can fail startup or risk colliding IDs depending on provider.

### Exercise 6. `TABLE` generator becomes slow at 32 workers?

**Answer:** Likely lock contention on the generator row. Measure DB lock waits and evaluate pooling or alternative generators.

### Exercise 7. Is `IDENTITY` always slower than UUID?

**Answer:** No. Workload, provider/driver, DB index strategy, and batch utilization decide.

### Exercise 8. What strategy does `AUTO` select?

**Answer:** Decided by provider/dialect/version. Verify the effective generator.

### Exercise 9. Does `GenerationType.UUID` exist in JPA 2.2?

**Answer:** Not in the JPA 2.2 standard API; UUID strategy was standardized in Jakarta Persistence 3.1.

### Exercise 10. What index costs come with UUIDs?

**Answer:** Wider keys than `BIGINT`, and random UUIDs can degrade B-tree locality; exact impact depends on DB/storage/indexes.

### Exercise 11. Does JPA `GenerationType.UUID` always generate UUIDv7?

**Answer:** No. Check spec/version/provider or supply a custom generator.

### Exercise 12. Assigned UUID + Spring Data `save` emitting `SELECT`?

**Answer:** `isNew` detection may treat non-null IDs as existing, triggering `merge`. Check repository semantics.

### Exercise 13. When benchmarking 10,000 batch inserts, what timing matters?

**Answer:** Measure end-to-end including flush/commit, not just the `persist` loop.

### Exercise 14. Why require a unique request ID?

**Answer:** Technical ID generation does not prevent retrying a business command from creating two Order IDs.

### Exercise 15. Why do gaps appear?

**Answer:** Sequence/identity allocations are non-transactional; rollbacks, restarts, and caching skip IDs. Gaps do not prove data loss.

### Exercise 16. Does `@Version` prevent duplicate creates on retry?

**Answer:** No. Two Orders with distinct IDs do not trigger optimistic locking conflicts; use a unique business operation key.

### Exercise 17. `HashSet` holding an entity whose ID starts null then changes?

**Answer:** A `hashCode` based on a mutable generated ID breaks set lookup after assignment. Use an appropriate equality strategy.

### Exercise 18. Writing Order + 10 Lines: `IDENTITY` vs. `SEQUENCE`?

**Answer:** Measure insert ordering, generated-key retrieval, FK constraints, and batching on the real graph.

### Exercise 19. Why avoid `TABLE` when sequences exist?

**Answer:** `TABLE` adds row-lock/DML overhead, though real decisions still rest on DB/provider/benchmarks.

### Exercise 20. An Order got an ID, then the transaction rolled back?

**Answer:** An in-memory Java ID does not prove a committed row; rollback drops the row while the ID gap stays.

### Exercise 21. Does `ORDER BY id DESC` return the latest commits?

**Answer:** Not guaranteed under sequence allocation and concurrency; use explicit business ordering semantics.

### Exercise 22. `batch_size=50` yet observed batch counts are low?

**Answer:** Could be `IDENTITY`, interleaved SQL shapes, per-row flushes, or provider/driver limits.

### Exercise 23. Is migrating `BIGINT` to UUID easy?

**Answer:** Not just editing an annotation; requires migrating PKs, FKs, indexes, API contracts, and rollout coordination.

### Exercise 24. Is an H2 benchmark enough?

**Answer:** Not for production performance conclusions. Benchmark against production-representative DB/dialect/topology.

### Exercise 25. Workers doubled yet throughput didn't rise?

**Answer:** Bottleneck in DB, pool, locks, generator, or I/O; inspect wait events and latency distributions.

### Exercise 26. App pod holds an unused sequence block then restarts?

**Answer:** Those IDs are skipped—a normal throughput trade-off.

### Exercise 27. Does UUID eliminate authorization checks?

**Answer:** No. Even unguessable IDs require proper authorization checks on APIs.

### Exercise 28. Single-field entity performs well on `SEQUENCE`—done?

**Answer:** Not enough to generalize to graphs with relationships, callbacks, audits, outboxes, constraints, and multiple indexes.

### Exercise 29. Using segmented rows in `@TableGenerator`?

**Answer:** Reduces contention compared to one global row, yet still needs locking and provider-strategy benchmarking.

### Exercise 30. When to use JDBC `COPY`/bulk loaders?

**Answer:** For massive ingestion where you explicitly handle validation, auditing, generated keys, and constraints separately from JPA entity persistence.

---

## 42. Checklist Before Choosing a Key Generation Strategy

1. Have you identified database/dialect, JPA provider, and versions?
2. Did you verify whether the API version supports `GenerationType.UUID`?
3. Did you distinguish technical PKs from business identifiers?
4. Do you require IDs before `INSERT`?
5. Does the workload write 1 row or many rows per transaction?
6. Are there complex parent/child graphs and cascades?
7. Is JDBC batching enabled and genuinely active?
8. Did you measure actual batches rather than reading config properties alone?
9. Did you measure sequence `NEXTVAL` calls?
10. Do you understand the provider's allocation optimizer?
11. Does `allocationSize` match DB sequence DDL/optimizer?
12. Did you distinguish DB sequence `CACHE` from provider pooling?
13. Are ID gaps on rollback/restart acceptable?
14. Do multiple app nodes share the generator?
15. Could rolling deployments span differing generator versions?
16. Is there a `TABLE` generator hotspot on a shared row?
17. Did you evaluate binary vs. text UUID physical storage?
18. Did you evaluate index width and FK index storage?
19. Did you evaluate random vs. ordered ID locality?
20. Are you mistakenly relying on `ORDER BY id` for chronological rules?
21. Did you test `@Version` and assigned-ID new-state detection?
22. Did you prevent `hashCode` from mutating once generated IDs arrive?
23. Did you measure JDBC round trips, prepared statements, WAL, and DB locks?
24. Did you measure p50/p95/p99 and throughput across concurrency levels?
25. Did you test on a production-like database topology?
26. Did you compare identical schemas/indexes/constraints?
27. Did you benchmark the full parent/child/audit/outbox graph?
28. Did you tune `flush/clear` chunks and transaction sizes?
29. Did you ensure generated IDs are never treated as proof of commit?
30. Do you have unique request/business keys for safe retries?
31. Did you test constraint violations, rollbacks, restarts, and generator gaps?
32. Do you have a migration/rollback plan if switching strategies?
33. Do you have pre/post-rollout metrics?
34. Did you document portability vs. provider-specific trade-offs?
35. Did you identify the real bottleneck before optimizing the generator?

---

## 43. Decision Flowchart

```text
               Need to pick an entity ID generation strategy
                                |
                                v
                     What do DB and provider support?
                                |
               +----------------+----------------+
               |                                 |
            Sequence                          Identity
            available?                        dominant?
               |                                 |
               v                                 v
      Many rows/transaction?            Workload mostly
           /         \                  1 row/request?
         Yes          No                 /       \
          |           |                Yes        No
          v           v                 |         |
    Try SEQUENCE    Benchmark        IDENTITY   Evaluate
    + pooling       baseline         may fit;   assigned IDs
    + JDBC batch                     still test or bulk path
          |
          v
    Verify DDL/optimizer
    and generated-key behavior
          |
          +------------------------------------------+
                                                     |
                                                     v
                                     Need DB-independent distributed IDs?
                                            /          \
                                          Yes           No
                                           |             |
                                           v             v
                                   UUID/ordered ID     Compare actual
                                   + index tests      throughput/latency
                                           |             |
                                           +------+------+
                                                  |
                                                  v
                                     Correctness + FK/index +
                                     concurrency + migration
                                                  |
                                                  v
                                      Pick profile meeting SLO,
                                      keep instrumentation, and
                                      re-test after upgrades
```

In this chart, `TABLE` is a conditional fallback when native sequence, identity, and assigned strategies are unavailable or undesired; evaluate lock contention separately. `AUTO` can serve as a starting point if the team accepts provider behavior and verifies the effective generator.

---

## 44. Conclusion

**Key generation is part of the write path, not merely choosing `Long` vs. `UUID` for `@Id`.** A strategy shapes when IDs appear, whether the provider can defer SQL `INSERT`s, batching, network round trips, lock contention, index locality, and operational costs.

Key takeaways:

1. **`IDENTITY` normally obtains IDs from `INSERT`**, causing ORMs like Hibernate to limit `INSERT` batching considerably—yet never assume it is slow for all workloads.
2. **`SEQUENCE` generally exposes IDs before `INSERT`**, aiding batching; `allocationSize`/pooling reduces `NEXTVAL` round trips.
3. **`allocationSize` differs from JDBC `batch_size`**, and DB sequence `CACHE` differs from provider-level ID pooling.
4. **Sequence increment/optimizer settings must stay compatible**, especially across migrations and multi-pod rolling deploys.
5. **`TABLE` generators can create lock hotspots** updating generator rows; pooling helps without removing contention.
6. **`AUTO` depends on provider/dialect/version**, so verify the effective generator instead of guessing from the annotation.
7. **`GenerationType.UUID` is standard from Jakarta Persistence 3.1**; do not assume UUIDv7 or any specific version by default.
8. **UUID/assigned IDs exist prior to `INSERT`**, yet key size, random index writes, FK storage, and equality/new-entity detection bring trade-offs.
9. **Parent–child writes differ from single-entity inserts**, as FK ordering, cascades, and SQL shapes govern batch utilization.
10. **JPA does not mandate provider batching**, so measure actual JDBC/DB behavior.
11. **`flush/clear` chunks and transaction size** govern memory, dirty checking, locks, and throughput independently of the generator.
12. **Benchmarks must include flush/commit**, target DBs, throughput, p95/p99, round trips, lock waits, and WAL/index metrics.
13. **ID gaps are normal**; technical sequence/identity values are neither gapless business numbers nor proof of transaction commit.
14. **`@Version` and technical ID uniqueness do not replace business idempotency keys** when clients retry create commands.
15. **Changing strategies is a data/DDL/operational migration**, not just editing `@GeneratedValue`.
16. **Choose strategies using measurements and application correctness contracts**, never slogans like "UUIDs are fast" or "IDENTITY is slow."

When evaluating write performance, start by asking **what SQL operations does the provider actually run to get IDs and `INSERT`?**, next **how many round trips and lock waits occur?**, and finally **do throughput and p95/p99 improve on production-representative workloads while preserving uniqueness, FKs, transactions, and retry semantics?** That grounds key-generation choices in evidence rather than assumptions.
