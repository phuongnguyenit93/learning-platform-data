# Sequences, Allocation Size, and the Risk of Database Configuration Mismatch in Hibernate

When an entity is saved, Hibernate needs to determine its **primary key** to distinguish it from other entities. With relational databases that support **sequences**, Hibernate can request a value from the sequence before executing the `INSERT` statement, or request one value to allocate an entire **ID range** for multiple entities. The latter reduces the number of database round trips, but requires Hibernate's configuration and the database sequence configuration to be compatible.

A common mistake when deploying applications is setting:

```java
@SequenceGenerator(
    name = "order_id_generator",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 50
)
```

while the database has:

```sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 1;
```

The two numbers `50` and `1` **do not describe the same allocation scheme**. With a pooled optimizer, this discrepancy can cause Hibernate to refuse to start during schema validation, or in configurations without full validation, cause ID ranges to overlap and trigger duplicate primary key errors when writing data.

This lesson explains how sequences work; the meaning of `allocationSize`, `INCREMENT BY`, and `CACHE`; allocation optimization strategies; and how to design and change configurations consistently.

## 1. What Is a Sequence and How Does Hibernate Use It?

A **database sequence** is an object managed by the DBMS to issue numeric values, commonly used as primary keys. It is independent of any table: multiple statements or connections can request values from a sequence simultaneously without reading `MAX(id)` from a table.

PostgreSQL example:

```sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 1;

SELECT nextval('purchase_order_id_seq'); -- 1
SELECT nextval('purchase_order_id_seq'); -- 2
SELECT nextval('purchase_order_id_seq'); -- 3
```

`nextval(...)` is an operation that **consumes a sequence value**: each call advances the sequence according to its defined rules. It is not a harmless status check; even during hands-on practice, calling `nextval` advances subsequent allocated values.

When using `GenerationType.SEQUENCE`, Hibernate can obtain a number from the sequence and assign it to the entity's primary key. Because Hibernate already has the ID, it can include that ID in the `INSERT` statement:

```text
Java:
  new PurchaseOrder()
          |
          v
  persist(order)
          |
          v
Hibernate:
  fetches/allocates ID from sequence
          |
          v
  order.id = <allocated value>
          |
          v
  INSERT INTO purchase_orders(id, ...)
          |
          v
Database:
  stores row with that primary key
```

When `INSERT` actually executes still depends on flushing, transactions, and provider behavior. An entity already having an ID **does not mean** the transaction has committed or that the row exists in a committed state.

### How Does Sequence Differ from `IDENTITY`?

| Characteristic | `SEQUENCE` | `IDENTITY` |
|---|---|---|
| Key source | Dedicated database sequence | Column-bound auto-increment/identity mechanism |
| Can Hibernate know ID before `INSERT`? | Yes, by fetching or allocating from the sequence | Usually needs to execute insert to get the DB-generated ID |
| Can an ID range be allocated on the Hibernate side? | Yes, with an appropriate optimizer | Not via this sequence pooling mechanism |
| JDBC insert batching capability | Generally more favorable | Depends on how Hibernate retrieves keys; `IDENTITY` usually restricts insert batching |
| Database dependency | Requires DB/dialect sequence support | Requires DB/dialect identity support |

Not all databases support sequences identically. The Hibernate dialect determines which sequence operations can be performed. Illustrative SQL in this lesson mainly uses PostgreSQL; for Oracle, SQL Server, or other DBMSs, check the corresponding syntax.

## 2. Mapping Sequences with Jakarta Persistence

An entity using `@Id`, `@GeneratedValue`, and `@SequenceGenerator`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_id_generator"
    )
    @SequenceGenerator(
        name = "purchase_order_id_generator",
        sequenceName = "purchase_order_id_seq",
        allocationSize = 50
    )
    private Long id;

    private String referenceCode;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String referenceCode) {
        this.referenceCode = referenceCode;
    }

    public Long getId() {
        return id;
    }
}
```

Meaning of the key attributes:

- `@Id`: the entity identifier property.
- `strategy = GenerationType.SEQUENCE`: requests the sequence strategy.
- `generator` in `@GeneratedValue`: references the declared **logical generator** name.
- `name` in `@SequenceGenerator`: the **logical generator** name at the persistence layer; it does not have to match the database object name.
- `sequenceName`: the physical sequence name used by the generator.
- `allocationSize`: the number of IDs Hibernate expects to allocate from a single source value fetch under the corresponding allocation strategy.

In `@SequenceGenerator` under Jakarta Persistence, the default value of `allocationSize` is **50**. Thus, omitting this attribute **does not mean** allocating one ID at a time. If your project needs a different value, specify it explicitly rather than relying on the default.

Simplest mapping example, allocating one value at a time:

```java
@SequenceGenerator(
    name = "purchase_order_id_generator",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 1
)
```

This is easier to follow when learning and when integrating with an existing sequence configured with `INCREMENT BY 1`. The trade-off is more sequence requests over JDBC when inserting many entities.

### What Is `initialValue` Used For?

`@SequenceGenerator` also has `initialValue`, indicating the starting value when generating a sequence from mapping metadata. Example:

```java
@SequenceGenerator(
    name = "purchase_order_id_generator",
    sequenceName = "purchase_order_id_seq",
    initialValue = 1,
    allocationSize = 50
)
```

**Do not interpret** `initialValue = 1` as a command that resets a sequence with existing data every time the application starts. When schemas are managed by migrations, the sequence object already exists in the database and its current state dictates the next issued value. Editing the annotation does not automatically or safely alter an existing production sequence.

## 3. Three Easily Confused Parameters: `allocationSize`, `INCREMENT BY`, and `CACHE`

All three relate to performance or how sequences issue numbers, yet they operate at **different layers**.

| Parameter | Definition | Layer | What Changes? |
|---|---|---|---|
| `allocationSize` | Number of IDs Hibernate expects to allocate from one source fetch per generator/optimizer | Hibernate/JPA mapping | How Hibernate assigns IDs to entities |
| `INCREMENT BY` | Step size of the sequence value on each call to the value generator function | Database sequence | Values directly returned from the sequence |
| `CACHE` | Number of sequence values the database may pre-reserve internally to reduce sequence management overhead | Database sequence | How the DB optimizes issuing sequence values |

Example:

```sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 50
    CACHE 20;
```

Here:

- Direct calls to the sequence return `1`, `51`, `101`, `151`, … assuming no intervening calls.
- `INCREMENT BY 50` defines the **step size** between values emitted by the database.
- `CACHE 20` is a database mechanism to pre-hold sequence values for faster issuance. It **does not mean** Hibernate receives 20 IDs per call.
- If Hibernate uses an optimizer compatible with allocating 50-ID ranges, one source fetch can serve many subsequent `persist` calls.

**Key point:** `CACHE 50` does not substitute for `INCREMENT BY 50`. A sequence with `INCREMENT BY 1 CACHE 50` still emits direct values incrementing `1, 2, 3, ...` by step 1; it does not make a Hibernate pooled generator safe when allocating 50 IDs per range.

### Table of Three Illustrative Configurations

| Hibernate | Database Sequence | Notes |
|---|---|---|
| `allocationSize = 1` | `INCREMENT BY 1` | Basic, easy-to-understand setup; each source value is typically used for one ID |
| `allocationSize = 50` with pooled optimizer | `INCREMENT BY 50` | Compatible pool setup when all participating components share the same convention |
| `allocationSize = 50` with pooled optimizer | `INCREMENT BY 1` | Misconfiguration to fix; may fail validation or issue overlapping ranges |

The rows above apply to the **pooled optimizer family** that expects a matching database sequence increment. Hibernate has other optimizers that interpret source values differently; you cannot deduce every optimizer's exact requirements solely from the name `allocationSize`.

## 4. Per-ID Allocation vs. Range-Based Allocation

### 4.1. Without Pooling: One Sequence Value per ID

Typical configuration:

```java
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 1
)
```

Database:

```sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 1;
```

Simple flow:

```text
persist(order A) -> nextval(...) = 1 -> ID 1
persist(order B) -> nextval(...) = 2 -> ID 2
persist(order C) -> nextval(...) = 3 -> ID 3
```

In this model, to issue IDs for 1,000 new entities, Hibernate may have to query the sequence roughly 1,000 times. JDBC/database round-trip overhead can become significant when creating large numbers of entities, even when database `CACHE` optimizes internal DB work.

### 4.2. Pooling: Allocating Multiple IDs from One Source Value

The goal of pooling is:

> One sequence request to the database lets Hibernate issue IDs for **multiple entities**, reducing sequence round trips.

With a range size of 50, each time Hibernate fetches a source value, it can use a range of 50 IDs for new entities within that generator's scope. When the range runs out, Hibernate requests the next source value.

Conceptual diagram:

```text
Database sequence
        |
        | nextval
        v
+--------------------------+
| Hibernate ID optimizer   |
|  allocated ID range      |
|                          |
|  issue ID for entity A   |
|  issue ID for entity B   |
|  ...                     |
|  issue ID for last entity|
+------------+-------------+
             |
     ID range exhausted
             |
             v
    request new nextval
```

When no reserved range exists, ID generation calls trigger a DB request. While the range still has values, Hibernate issues IDs from the generator's memory without making a new sequence request for each entity.

This difference reduces key-generation overhead, especially when inserting many records.

### 4.3. Pooled and Pooled-Lo

Hibernate includes several **optimizers** for identifier generators. Two common optimizers:

- **`pooled`**: the value fetched from the sequence is interpreted according to an **upper-bound** convention for the ID range. Handling of the initial value and subsequent ranges follows the optimizer's rules.
- **`pooled-lo`**: the value fetched from the sequence is interpreted as the **lower bound** of the ID range. With size 50, source value `1` can represent range `1..50`, and source value `51` represents `51..100`.

Illustration specifically for **pooled-lo**, assuming the sequence starts at 1, increments by 50, and no other process consumes the sequence:

| Fetch from Database | `nextval` Value | ID Range Used by pooled-lo Optimizer |
|---|---:|---|
| 1 | 1 | 1–50 |
| 2 | 51 | 51–100 |
| 3 | 101 | 101–150 |

With `pooled`, computing the range from the source value **differs** from `pooled-lo`; do not apply the table above to `pooled`. Hibernate can choose the optimizer based on configuration and version; `@SequenceGenerator(allocationSize = 50)` by itself does not describe every detail about the first range.

Despite differing endpoint conventions, when using standard pooled mechanisms, the **database sequence increment must be compatible with the allocation size** expected by the optimizer.

### 4.4. Hi/lo in Hibernate History

Another approach is the *hi/lo* algorithm: using the database value as the `hi` part while incrementing a `lo` value in memory to produce multiple IDs. Depending on the optimizer, the database sequence may increment by 1 while Hibernate issues multiple IDs.

Therefore, the rule "`INCREMENT BY` always equals `allocationSize`" **is not a law applying to all generators in all versions**. It is the expectation of common modern pooled mechanisms. When reading legacy systems or `hilo` configurations, identify the **actual generator and optimizer** instead of altering a sequence based solely on an annotation.

## 5. Consistent Configuration Example with PostgreSQL

Suppose a new application uses Hibernate with a sequence allocating in blocks of 50.

### 5.1. Creating the Schema via Migration

PostgreSQL SQL example for a **new database**:

```sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 50
    MINVALUE 1
    NO CYCLE
    CACHE 20;

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    reference_code VARCHAR(80) NOT NULL UNIQUE
);
```

In this example, the primary key is created by Hibernate upfront and passed into `INSERT`, so the `id` column does not require `DEFAULT nextval(...)`. If another application inserts data directly, establish clear rules for how it uses the sequence so it does not break the system-wide allocation strategy.

`NO CYCLE` indicates the intent not to wrap around to old values once the sequence reaches its limit. If a sequence were configured with `CYCLE` while old data remains, reusing IDs would collide with primary keys.

### 5.2. Entity Mapping

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_generator"
    )
    @SequenceGenerator(
        name = "purchase_order_generator",
        sequenceName = "purchase_order_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(name = "reference_code", nullable = false, length = 80)
    private String referenceCode;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String referenceCode) {
        this.referenceCode = referenceCode;
    }

    public Long getId() {
        return id;
    }
}
```

If Hibernate uses a standard pooled optimizer, a sequence with `INCREMENT BY 50` matches `allocationSize = 50`. Verify your actual Hibernate version's configuration, especially if the project uses a custom identifier generator or custom optimizer settings.

### 5.3. Usage Inside a Transaction

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;

public void createOrders(EntityManager em) {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        for (int i = 1; i <= 100; i++) {
            PurchaseOrder order = new PurchaseOrder("PO-" + i);
            em.persist(order);
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

This code assumes `EntityManager` is configured with **resource-local transactions**. When using JTA or Spring `@Transactional`, transactions are typically managed by the container/framework and code does not call `getTransaction()` like this.

With an allocation size of 50, creating 100 entities can require far fewer sequence calls than issuing one ID at a time. The exact number of trips and fetch timing depend on the optimizer, any remaining range already held, and Hibernate's execution behavior.

## 6. Why Is `allocationSize = 50` with Database `INCREMENT BY 1` Dangerous?

This is a foundational mistake that must be clearly understood.

Suppose the **pooled-lo** optimizer is configured to allocate 50 IDs, while the database sequence still increments by 1.

```text
Hibernate: allocationSize = 50
Database:  INCREMENT BY 1

Fetch 1: nextval = 1
  => Hibernate believes it can use range [1..50]

Fetch 2: nextval = 2
  => Hibernate believes it can use range [2..51]
                                         ^^^^^
                            Huge overlap between two ranges
```

This illustrates how a mismatch can cause **duplicate IDs**, even though the database never returns two identical `nextval` values. The bug is not in the uniqueness of source sequence values; the bug is that the application **expands each source value into an ID range using a rule incompatible with the actual increment**.

With two application processes or two Hibernate `SessionFactory` instances drawing IDs from the same sequence:

```text
App A receives source value 1 -> believes it holds range 1..50
App B receives source value 2 -> believes it holds range 2..51

App A can issue ID 2
App B can also issue ID 2
-> One of the two INSERTs can fail with a PRIMARY KEY violation
```

The example assumes `pooled-lo`; `pooled` computes bounds differently, yet the **core risk of overlapping ranges still exists** under incompatible configurations.

### Hibernate May Report an Error Before INSERT

In Hibernate configurations and versions with sequence increment checking, the framework can detect that the DB sequence has increment 1 while the mapping expects 50. With schema validation enabled, the system may fail at startup or generator initialization rather than waiting for duplicate ID errors during writes.

The message may state that the actual sequence has `increment-size = 1` while the expected value is `50`. The exact exception type and timing depend on version, bootstrap method, and mismatch handling settings.

**Do not treat the fact that an application starts up as proof the configuration is safe.** Some environments disable validation, some generators are non-pooled, or special settings change behavior. Always cross-check the mapping, optimizer, and actual database sequence.

## 7. What If Using `allocationSize = 1` While the Database Has `INCREMENT BY 50`?

This is the reverse situation:

```text
Hibernate issues one ID per nextval call.
Database sequence returns 1, 51, 101, 151, ...
-> New IDs have large gaps.
```

If each source sequence value is used only once, this mismatch usually does not cause overlapping ranges via that simple mechanism, yet it **creates large gaps and can be flagged by validation**. Do not treat it as an intended configuration merely because duplicate keys have not appeared.

If the system also has multiple applications sharing the same sequence with differing optimizers, the analysis becomes more complex. You must guarantee all ID-issuing components agree on range boundaries and never reuse values belonging to ranges allocated to another component.

### One Sequence Shared by Multiple Applications

A sequence is a shared database object, while each application may have its own codebase and Hibernate configuration.

Risk increases if:

- One service uses `allocationSize = 50` while another uses `allocationSize = 1` on the same sequence.
- A new deployment changes the optimizer while an old version is still running.
- Data import scripts generate IDs using their own formula.
- A migration job resets or `RESTART`s the sequence while applications are actively writing.
- Multiple entities/generators share a sequence while assuming different range sizes.

The safe approach is establishing **one consistent ID-issuance contract across all producers** using that sequence, including side-by-side deployments, background jobs, and operational scripts.

## 8. ID Gaps Do Not Mean Lost Data

A sequence is generally designed to issue **non-duplicate values within operational rules**, not to guarantee that committed record IDs form a gapless series.

### 8.1. Rollback Does Not Return IDs to the Sequence

Example:

```text
Transaction A:
  receives ID 101
  INSERTs into table
  ROLLBACK

Transaction B:
  receives ID 102 or an ID from another range
  INSERTs
  COMMIT
```

ID 101 will not appear in the table. This is normal behavior because DBMSs typically do not roll back sequence issuance state the way they roll back table row mutations. If sequences rolled back alongside transactions, concurrent key issuance across transactions would struggle to stay non-duplicate and performant.

### 8.2. Allocated Pool Not Fully Consumed

Suppose Hibernate reserved a block of 50 IDs, used only 12 IDs, and then the application process terminated. The remaining values in that block may **never be written as rows**.

```text
Allocated range: 1..50
Used:            1..12
App shuts down:  13..50 may remain unused
Next range:      may start at another point per optimizer
```

This does not indicate a broken generator or lost records. It is the trade-off of reserving ranges to reduce database round trips.

### 8.3. Database `CACHE` Can Also Create Gaps

The database can pre-allocate sequence values internally. If the database restarts or fails over before exhausting its cache, unused cached values may be skipped, depending on the DBMS and configuration.

**Conclusion:** Technical IDs should be used for identification and references; **do not use them to infer order counts, strict commit order, or gapless document numbers**.

If business regulations require contiguous invoice numbers, design a dedicated business numbering mechanism with appropriate transactions and rules. Do not force a sequence-backed primary key to be "gapless".

## 9. `allocationSize` and Bulk Insert Performance

One major reason to use a pooled optimizer is to reduce database round trips to fetch IDs.

Suppose you need to create `N = 10,000` new entities with an allocation range `A = 50`.

With a fresh generator holding no reserved IDs, source value requests are roughly on the order of:

```text
allocationSize = 1:
  approximately 10,000 sequence fetches

allocationSize = 50, pooled:
  approximately 10,000 / 50 = 200 sequence fetches
```

This calculation measures **sequence fetches**, not `INSERT` statements. Request timing, remaining reserved ranges, and algorithm details can vary the exact count.

Hibernate still must insert 10,000 rows if 10,000 entities are saved. However, knowing IDs beforehand generally gives Hibernate a better opportunity to **batch JDBC inserts** compared to strategies that wait for the DB to return an ID after each insert.

### Fast ID Generation Does Not Automatically Make `INSERT` Fast

Insert performance also depends on:

- Whether JDBC batching is enabled and its batch size.
- Flushing and persistence context management.
- Network latency to the DB.
- Indexes, constraints, triggers, and table locking rules.
- Connection pool configuration and concurrency capacity.
- Number of rows managed within a single Session.

Two parameters that are easily confused:

```properties
hibernate.jdbc.batch_size=50
```

and:

```java
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 50
)
```

**`hibernate.jdbc.batch_size`** controls batching of eligible JDBC operations; **`allocationSize`** controls identifier generation. Both can be set to 50, yet they **are not the same mechanism** and do not always need to be equal.

### How to Choose an Allocation Size?

- Small apps, few inserts, or prioritizing simplicity: `allocationSize = 1` is straightforward.
- Insert-heavy apps or noticeable app–DB latency: consider a larger allocation size with a pooled optimizer.
- Apps that restart frequently or run many instances: larger allocation sizes increase the potential number of skipped reserved IDs when processes exit.
- Multi-producer systems sharing one sequence: prioritize consistent configuration and safety; never optimize one service in isolation.

There is no single "best number for every project". Start from throughput needs and operational constraints, measure actual costs, and pick a fitting range.

## 10. How to Inspect the Current Sequence Configuration?

Cross-check three sources of information:

1. **Entity/generator metadata in Java code or Hibernate config:** `sequenceName`, `allocationSize`, strategy, and actual optimizer.
2. **Existing sequence object in the database:** name/schema, `INCREMENT BY`, `MINVALUE`, `MAXVALUE`, `CYCLE`, `CACHE`, and current state.
3. **How the application bootstraps Hibernate:** version, dialect, generator configuration, and schema validation/mismatch behavior.

### Inspecting a Sequence in PostgreSQL Without Consuming Values

Example:

```sql
SELECT
    schemaname,
    sequencename,
    start_value,
    min_value,
    max_value,
    increment_by,
    cycle,
    cache_size
FROM pg_sequences
WHERE sequencename = 'purchase_order_id_seq';
```

This query reads catalog metadata without calling `nextval`. In practice, if multiple schemas have similarly named sequences, filter by `schemaname` as well.

You can check existing primary keys:

```sql
SELECT MAX(id) AS largest_existing_id
FROM purchase_orders;
```

However, **`MAX(id)` does not prove what the sequence's next value will be**. The sequence may have unconsumed reserved ranges, concurrent transactions, or unused cache entries. Likewise, `last_value` may reflect caching/reservations rather than the last inserted ID.

When investigating incidents, interpret these numbers in the context of live generators and concurrent transactions.

### Do Not Call `nextval` Just to "Check"

```sql
-- Not a read-only status check:
SELECT nextval('purchase_order_id_seq');
```

That call advances the sequence to a new value. Running it repeatedly in an operational environment **consumes** values that could have been used later. To inspect configuration, query the appropriate catalog/database metadata.

### Inspecting SQL Logs

To see whether pooling is active, compare the frequency of sequence-fetching SQL against the number of persisted entities. On PostgreSQL, Hibernate typically issues statements equivalent to `select nextval('...')`; exact SQL and logging vary by version and dialect.

If Hibernate fetches from the sequence nearly once per entity in a large use case, pooling may not be active or the pool may be configured differently than expected. If only a few sequence calls appear for hundreds of entities, pooling is likely working.

Do not rely solely on log counts to assert safety: inspect metadata and database configuration.

## 11. What Errors Reveal Mismatches?

| Symptom | Causes to Investigate | Investigation Steps |
|---|---|---|
| Application fails to start, reporting increment mismatch | Mapping `allocationSize` differs from sequence increment for an optimizer expecting alignment | Cross-check annotation, generator, and `INCREMENT BY` |
| `Duplicate key` on entity insert | Overlapping ID ranges; sequence reset; multiple producers using different rules | Check all producer configs and migration history |
| IDs jump far ahead or skip many numbers | Unused pool, rollbacks, restarts, DB cache, other producers | Distinguish normal gaps from overlapping-range bugs |
| Hibernate repeatedly requests sequence values | No pooling, `allocationSize = 1`, or unexpected generator/optimizer | Check mapping, SQL logs, and version |
| "sequence does not exist" error | Wrong sequence name, schema, DB permissions, or naming strategy | Check physical name, schema, and access privileges |
| Old version ran fine, new version throws error | Changed Hibernate version, naming strategy, or optimizer/mismatch validation | Read migration guide and schema metadata |
| After data import, new inserts fail with duplicate ID | Manual IDs exceed the sequence's safe allocation state | Plan controlled sequence synchronization |

### Duplicate Key Errors Are Not Always Sequence-Related

Also check whether the application manually assigns IDs on an auto-generated entity, migrated data had duplicates, a table trigger writes IDs, or insert/upsert logic is buggy. A sequence mismatch is **one likely cause**, not the sole explanation for every `Duplicate key`.

## 12. Handling Sequences When the Database Already Exists

There are two basic configuration directions. Choose based on business needs and how data is currently written.

### Direction A: Keep Sequence `INCREMENT BY 1`, Lower `allocationSize` to 1

If the system already has a step-1 sequence and insert volume is modest, you can use:

```java
@SequenceGenerator(
    name = "purchase_order_generator",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 1
)
```

Database:

```sql
-- Represents target configuration:
-- purchase_order_id_seq INCREMENT BY 1
```

The advantage is simple rules without changing the sequence step just to accommodate pooling. The limitation is more frequent sequence fetches.

If an older application version running a pooled generator is still active, you cannot just update one instance and call it done: account for ranges still held in memory by other instances during concurrent deployments.

### Direction B: Keep `allocationSize = 50`, Set Database Sequence `INCREMENT BY 50`

If you want range-based allocation optimization, configurations must be compatible:

```java
@SequenceGenerator(
    name = "purchase_order_generator",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 50
)
```

A PostgreSQL migration might need an operation like:

```sql
ALTER SEQUENCE purchase_order_id_seq
    INCREMENT BY 50;
```

**This only illustrates the syntax for changing the increment**, not a complete migration procedure safe to run directly on an actively written system. Changing `INCREMENT BY` does not verify that the next issued value is safely beyond all existing IDs and all ranges already reserved by Hibernate.

In production, account for sequence state, existing IDs, in-memory IDs held by instances, concurrent traffic, side-by-side deployments, and rollback plans.

### Note on `RESTART` and `setval`

PostgreSQL allows administrative operations such as `ALTER SEQUENCE ... RESTART WITH ...` or `setval(...)`, yet misusing them can cause the sequence to reissue existing values or values already reserved by a Hibernate process.

Do not mechanically apply a formula like "`MAX(id) + 1`" for a pooled generator while multiple instances remain active. A value higher than the highest committed ID **can still fall inside an ID range already reserved—but not yet inserted—by another application instance**.

## 13. Safe Migration Strategy When Changing Allocation Size

Example scenario: the system currently runs `allocationSize = 1` with database `INCREMENT BY 1`. The team wants to switch to blocks of 50 to reduce round trips.

A controlled rollout plan typically includes:

**Step 1 — Inventory ID producers.** Locate all applications, workers, batch jobs, SQL/ETL scripts, and frameworks using the sequence. Identify whether they generate IDs via Hibernate, `DEFAULT nextval`, or other means.

**Step 2 — Define target configuration.** Choose allocation size, optimizer, and database increment. For modern `pooled`/`pooled-lo`, establish a clear compatibility contract. Never change only one service's annotation.

**Step 3 — Inspect live data and state.** Record maximum committed ID, sequence settings, running instance counts, and potential in-memory reserved ID ranges. Distinguish committed rows from unconsumed reservations.

**Step 4 — Schedule cutover.** For systems that cannot tolerate duplicate ID risks, typically pause or cleanly drain active ID-issuing producers so two incompatible generators never issue overlapping ranges during the transition.

**Step 5 — Execute sequence migration and deploy applications together.** Update `INCREMENT BY` and, if needed, advance the issuance watermark to a safe state using a formula verified for the selected optimizer. Never reset a sequence below values that could still be used.

**Step 6 — Enable schema validation and monitor.** Confirm startup passes without mismatch errors, inserts across producers work normally, sequence fetch frequency drops, and rollback/restart behavior matches expectations.

**Step 7 — Prepare an architectural rollback plan.** Returning to `allocationSize = 1` still requires accounting for already-reserved ranges, current sequence increment, and reverse migration. Rolling back code alone without coordinating DB state can reintroduce a mismatch.

Exact steps depend on the database, optimizer, zero-downtime requirements, and number of producers. No single `ALTER SEQUENCE` statement applies safely to every production system.

## 14. Multiple Hibernate Instances Sharing One Sequence

One benefit of sequences is serving multiple concurrent connections and processes. When pooling is configured correctly, each Hibernate instance requests one source value and holds **its own ID range**, avoiding per-ID contention in memory.

Conceptual example using `pooled-lo` with a step-50 sequence:

```text
                        Database
                  purchase_order_id_seq
                       INCREMENT 50
                        /         \
                 nextval()     nextval()
                    1              51
                    |              |
                  App A          App B
                  1..50          51..100
```

In practice, the order in which instances request sequence values is not fixed, and an instance under heavy load may request multiple ranges. The database ensures source values advance per sequence rules; a proper optimizer turns those source values into non-overlapping ranges.

That is why consistent configuration across all instances is essential.

### What Happens If Two Instances Run Different Versions?

Suppose A uses `allocationSize = 50` and B uses `allocationSize = 1`. During an uncoordinated sequence-step or optimizer change, A and B may interpret source values differently. Depending on the combination, the system can experience huge gaps, validation failures, or overlapping ranges.

**Rolling deployments** are not always safe when simultaneously changing key-generation strategies. Treat such migrations as changing an ID-issuance protocol across producers, not merely tweaking an application property.

## 15. Do Not Use Primary Keys as Sequential Business Codes

A common requirement is "order numbers must be 1, 2, 3, 4… with no missing numbers". Using technical sequence IDs to satisfy this easily fails because:

- Transaction rollbacks can skip numbers.
- Pooled allocation can abandon unused ranges on app restart.
- DB caches can introduce gaps after crashes.
- ID fetch order does not necessarily match transaction commit order.
- In distributed systems, different instances receive different ranges.

A decoupled model:

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "order_seq")
private Long id;

@Column(name = "business_order_number", unique = true)
private String businessOrderNumber;
```

`id` serves identification, foreign key relationships, and internal lookups. `businessOrderNumber` serves display or business-specific constraints. If business numbers must be contiguous, numbering needs a dedicated synchronization design, number-assignment timing, and cancellation handling per regulations.

Separating them also keeps the application flexible to switch generators or migrate data without altering user-visible codes.

## 16. Common Misconceptions

### "`allocationSize = 50` means Hibernate inserts 50 rows in one statement"

No. It controls **ID allocation**, not the number of rows in a JDBC batch. Batch inserts and sequence allocation are two independent optimizations.

### "DB `CACHE 50` means Hibernate gets to use 50 IDs"

No. `CACHE` is an internal optimization of the database sequence. Hibernate needs a matching generator/optimizer and source values to hold ID ranges on the application side.

### "Hibernate will automatically alter existing sequences to match annotations"

Do not assume so. Schema generation settings may emit DDL in certain environments, yet production systems using migrations and pre-existing schemas require explicit database migrations. Hibernate cannot safely deduce a zero-conflict cutover while multiple processes hold ID ranges.

### "If `nextval` values never collide, primary keys can never collide"

No. When the application **derives multiple IDs from one sequence value**, two derived ranges can still overlap even if source values are distinct. That is the core of pooled-allocation mismatch bugs.

### "Non-contiguous IDs mean the database lost data"

No. Rollbacks, sequence caches, pooling, and restarts all normally create gaps. Audit business records directly instead of judging data integrity by ID contiguity.

### "Changing `allocationSize` only affects performance"

No. With pooled optimizers, it directly governs the rule converting source sequence values into ID ranges. Changing it may require DB migrations and coordinated deployments.

### "Every Hibernate version uses the same default optimizer"

No. Hibernate generations and generator configurations differ. Inspect your version, current mapping, and optimizer attributes if set. Especially with legacy code, never change an optimizer and conclude it works just because a few inserts succeed.

## 17. Hands-On Practice to Observe the Difference

To understand the mechanics using a separate test database, run two **isolated** configurations:

**Experiment A — one sequence value per ID**

- Create a test database/schema with sequence `INCREMENT BY 1`.
- Set `allocationSize = 1`.
- Persist a batch of entities in a transaction and check SQL logs to count sequence fetches.
- Roll back a transaction and observe that IDs can be skipped.

**Experiment B — pooled allocation**

- Create a new test schema with `INCREMENT BY 50`.
- Set `allocationSize = 50` and ensure the generator uses a compatible pooled optimizer.
- Persist 100 entities and compare sequence fetch frequency with Experiment A.
- Restart the application while IDs remain in the allocated range to observe gaps appearing.

Do not change `INCREMENT BY` on a sequence simultaneously used by another test, since the goal is understanding each strategy in a consistent state.

### Interpreting Results Correctly

- Sequence call count reflects **key generation**.
- `INSERT` statement count reflects entities actually sent to the database.
- The last ID value does not necessarily equal the row count.
- Committed data in the table determines which rows actually exist.
- Sequence state can sit far ahead of `MAX(id)` and still be completely normal.

## 18. Key Takeaways When Designing Generators in a Project

1. **A sequence is a source of values**, while a Hibernate generator can turn one source value into **an ID range**.
2. **`allocationSize` belongs to Hibernate; `INCREMENT BY` belongs to the database; `CACHE` optimizes internal DB sequence issuance.** These three settings are not interchangeable.
3. With standard **pooled/pooled-lo** optimizers, ensure the database sequence increment **is compatible with the allocation size** expected by the optimizer.
4. `@SequenceGenerator` defaults to `allocationSize = 50` if unspecified; do not assume it defaults to 1.
5. A step-1 sequence paired with a pooled optimizer assuming range 50 can cause **overlapping ID ranges**, triggering duplicate-key failures or validation mismatches.
6. Pooling reduces sequence fetches, yet does not reduce rows to insert and is not the same mechanism as JDBC batching.
7. **ID gaps are normal** across rollbacks, restarts, caching, or unused ranges; primary keys are not gapless document counters.
8. All services, jobs, and scripts consuming a sequence must follow a mutually compatible ID-allocation convention.
9. Changing a generator in production is a **coordinated change between application and database state**, requiring clear cutover and migration plans.
10. Inspect mappings, optimizers, database metadata, and actual SQL; never infer safety from a single annotation or a few successful inserts.

**Core message:** `allocationSize` is an architectural decision affecting both correctness and performance. Hibernate only allocates IDs safely in ranges when its interpretation of sequence values aligns with how the database issues numbers and with every other component sharing that sequence.
