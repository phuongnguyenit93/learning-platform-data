# Distinguishing Provider Write Batching from JPA Standard Guarantees

When importing thousands of records with Jakarta Persistence (JPA), developers often ask: "If I call `persist()` 1,000 times, will the ORM send 1,000 `INSERT` statements or automatically group them into one batch?" The answer cannot be inferred from the JPA API name alone.

**JPA defines how entities are managed, how the persistence context works, how changes are synchronized, and how transactions are joined; JPA does not require a provider to group write operations into JDBC batches, nor does it guarantee the number of round trips to the database.**

Example:

```java
em.getTransaction().begin();

for (int i = 0; i < 1_000; i++) {
    em.persist(new SensorReading("sensor-A", i));
}

em.getTransaction().commit();
```

The code above expresses the intent to create 1,000 entities within one transaction. It **does not prove by itself** that the provider will send 1,000 separate network round trips, 20 batches, one multi-row `INSERT`, or any other specific write form.

Conversely, enabling a property such as:

```properties
hibernate.jdbc.batch_size=50
```

is an optimization request for **Hibernate**, not a mandatory option in the Jakarta Persistence specification. Actual effectiveness also depends on key generation strategy, SQL shape, ordering, JDBC driver, dialect, transaction, and database.

This lesson belongs to the topic **Data Persistence Relational Access ORM JPA**, chapter **Performance**, with the direct subject **"Distinguishing Provider Write Batching from JPA Standard Guarantees"**.

After this lesson, you will be able to:

- Distinguish `persist`, dirty checking, `flush`, `commit`, a JDBC batch, and a transaction.
- State accurately what is a JPA guarantee and what is a provider implementation optimization.
- Understand why `hibernate.jdbc.batch_size`, `order_inserts`, and `order_updates` may or may not improve a workload.
- Distinguish `IDENTITY`, `SEQUENCE`, application-assigned keys, and their impact on `INSERT` batching.
- Design a `flush`/`clear` loop suitable for memory and transaction semantics.
- Recognize obstacles: foreign-key relationships, multiple SQL shapes, optimistic locking, cascades, dynamic insert/update, and native bulk DML.
- Properly measure JDBC batch executions, prepared statements, SQL rows, and transaction outcomes.
- Test **correctness** separately from testing **provider-specific performance**.
- Avoid drawing wrong conclusions from SQL log line counts or annotations such as `@BatchSize`.

**Core message:** *A transaction, a `flush`, a `saveAll` call, and a JDBC batch are four different concepts. Write correctness is governed by JPA and database transactions; how SQL is batched is an optimization decision of the provider/driver that must be configured and measured.*

---

## 1. Five Layers of a Write Operation

A write operation in a JPA application typically passes through these layers:

```text
Application code
    |
    | persist / setter / remove / saveAll
    v
Persistence context
    |
    | managed entities, dirty checking,
    | action queue, pending mutations
    v
Flush / SQL generation
    |
    | INSERT / UPDATE / DELETE
    v
JDBC
    |
    | prepareStatement / addBatch / executeBatch
    | or individual executeUpdate
    v
Database transaction
    |
    | constraints, locks, commit / rollback
    v
Committed data
```

Not every step in an upper layer corresponds one-to-one with a single step in a lower layer.

### 1.1. `persist()` Is a JPA Operation, Not a Promise of an Immediate `INSERT`

```java
em.persist(entity);
```

When it succeeds under JPA semantics, the call puts the new entity into the managed state and makes it eligible to be written within the unit of work.

However, the provider may:

- Defer the SQL `INSERT` until flush.
- Send the `INSERT` early because it needs a generated ID or due to another implementation constraint.
- Generate extra SQL statements for sequence/identifier generation.
- Order pending inserts to satisfy foreign keys.
- Group SQL into batches when conditions permit.

Do not predict SQL count solely from the number of `persist()` calls.

### 1.2. Dirty Checking Does Not Mean One `UPDATE` per Setter

```java
order.setStatus(OrderStatus.CONFIRMED);
order.setNote("Checked");
```

Multiple setters on the **same managed entity** can be consolidated into one SQL `UPDATE` at flush time.

If the final values do not differ from the snapshot per the dirty-checking mechanism, the provider may omit the `UPDATE` altogether.

This differs from **JDBC batching**: dirty checking reduces the number of operations that need to be written, whereas batching groups multiple already-generated SQL operations to execute them more efficiently.

### 1.3. `flush()` Synchronizes the Persistence Context; It Does Not Commit

```java
em.flush();
```

Flush synchronizes pending changes down to the database within the transaction context.

It does **not** guarantee:

- Data is committed.
- Exactly one SQL statement was issued.
- Exactly one JDBC batch occurred.
- A fixed `INSERT`/`UPDATE`/`DELETE` order.
- Only one network round trip occurred.
- Exceptions cannot still arise at commit.

### 1.4. `commit()` Ends the Transaction; It Is Not `flush()`

```java
em.getTransaction().commit();
```

When successful, the transaction completes under DB/JPA transaction handling guarantees. The provider may flush pending changes before commit.

One transaction can contain multiple flushes. One flush can contain multiple batches. One batch can contain only a single SQL statement type and still remain uncommitted.

### 1.5. JDBC Batch Is a JDBC-Layer Mechanism

A direct JDBC example:

```java
try (PreparedStatement ps = connection.prepareStatement(
        """
        INSERT INTO sensor_readings
            (sensor_key, reading_value)
        VALUES (?, ?)
        """)) {

    for (int value = 0; value < 1_000; value++) {
        ps.setString(1, "sensor-A");
        ps.setInt(2, value);
        ps.addBatch();
    }

    int[] updateCounts = ps.executeBatch();
}
```

The code calls `addBatch()` repeatedly and `executeBatch()` so the driver processes the group of statements.

JPA **does not require** a provider to execute this JDBC call sequence for any given number of `persist()` calls.

---

## 2. Comparison Table of Commonly Conflated Concepts

| Concept | Unit | What Can Be Asserted | What Cannot Be Asserted |
| --- | --- | --- | --- |
| `persist(entity)` | Entity lifecycle operation | Puts new entity under management per JPA semantics | An immediate `INSERT` |
| Dirty checking | Managed entity state | Tracks changes for synchronization | Each setter triggers an `UPDATE` |
| `flush()` | Persistence context synchronization | Synchronizes pending changes to DB | Transaction is committed |
| `commit()` | Transaction | Completes transaction successfully or reports failure | A single JDBC batch |
| JDBC `addBatch()` | Statement parameters/commands | Adds operation to JDBC batch | SQL already sent/committed |
| JDBC `executeBatch()` | Driver batch execution | Requests batch execution | Exact network round trips underneath driver |
| ORM SQL ordering | Provider optimization | May group similar statements | Preserves source-code call order |
| `saveAll()` | Spring Data repository API | Processes entity collection per implementation | Uses JDBC batching |
| JPQL bulk `UPDATE` | Query-level mutation | May update many rows in one query | Per-entity lifecycle/dirty checking |

**Counting entities, SQL statements, prepared statements, JDBC batch executions, database rows, and transactions measures different things.**

---

## 3. Guarantees of Jakarta Persistence

JPA provides valuable standard contracts, yet they are not a performance specification forcing a provider to emit SQL in a fixed pattern.

### 3.1. Persistence Context and Entity States

Entities typically transition through:

```text
new / transient
      |
      | persist
      v
managed
      |
      | remove
      v
removed

managed --detach/clear/close--> detached
```

The provider is responsible for managing identity, changes on managed entities, and transaction-consistent synchronization.

A managed entity can be modified multiple times before flush:

```java
Order order = em.find(Order.class, id);
order.setStatus(OrderStatus.PROCESSING);
order.setStatus(OrderStatus.CONFIRMED);
```

If only the final state is synchronized as SQL, that is the effect of unit-of-work/dirty checking; **it does not prove JDBC batching**.

### 3.2. Flush Mode

JPA defines:

```java
FlushModeType.AUTO
FlushModeType.COMMIT
```

With `AUTO`, the provider is responsible for ensuring persistence-context changes that could affect query results are reflected appropriately per flush-mode semantics; the provider may flush before executing a query.

With `COMMIT`, the timing of synchronizing changes relative to pre-commit queries has different semantics and should not be assumed to expose pending changes to queries the same way as `AUTO`.

**Flush mode is not batch size.**

### 3.3. Flush Can Happen Multiple Times

```java
em.persist(a);
em.flush();

em.persist(b);
em.flush();

em.getTransaction().commit();
```

There are two explicit flushes inside the same transaction. JDBC batching configuration cannot combine two statements into one JDBC batch if they were already executed at separate flush boundaries.

### 3.4. There Is No JPA Standard for `hibernate.jdbc.batch_size`

There is no portable promise that:

```java
for (...) {
    em.persist(x);
}
```

will turn into a fixed batch of 20, 50, or 100 operations.

Properties like `hibernate.jdbc.batch_size` or `hibernate.order_inserts` belong to Hibernate and may not exist or may have different syntax in EclipseLink, OpenJPA, or another provider.

### 3.5. There Is No Strict SQL Ordering Matching Java Call Order

```java
em.persist(child);
em.persist(parent);
```

does not prove the provider will send the child `INSERT` before the parent. The provider must synchronize in accordance with mappings, foreign-key constraints, and lifecycle semantics, and may order/group SQL according to its own plan.

**The order in which an application calls setters/`persist` is not a portable contract for SQL log order.**

### 3.6. Transactions Must Still Be Correct When Batching Is Disabled

If the provider does not batch, the application must still remain correct regarding entity relationships, constraints, rollback, and committed state.

**Batching is an optional optimization; it must never become a prerequisite for business invariants to hold.**

---

## 4. Illustrative Model: Writing Many Sensor Readings

Use an entity with minimal relationships to analyze `INSERT` batching without interference from cascades or foreign keys.

```java
package com.example.metrics.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import java.time.Instant;

@Entity
@Table(name = "sensor_readings")
public class SensorReading {

    @Id
    @SequenceGenerator(
        name = "sensor_reading_seq_gen",
        sequenceName = "sensor_reading_seq",
        allocationSize = 50
    )
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "sensor_reading_seq_gen"
    )
    private Long id;

    @Column(name = "sensor_key", nullable = false)
    private String sensorKey;

    @Column(name = "reading_value", nullable = false)
    private int readingValue;

    @Column(name = "recorded_at", nullable = false)
    private Instant recordedAt;

    protected SensorReading() {
    }

    public SensorReading(
            String sensorKey,
            int readingValue,
            Instant recordedAt) {

        this.sensorKey = sensorKey;
        this.readingValue = readingValue;
        this.recordedAt = recordedAt;
    }

    public Long getId() {
        return id;
    }

    public String getSensorKey() {
        return sensorKey;
    }

    public int getReadingValue() {
        return readingValue;
    }

    public Instant getRecordedAt() {
        return recordedAt;
    }
}
```

Illustrative PostgreSQL schema:

```sql
CREATE SEQUENCE sensor_reading_seq
    START WITH 1
    INCREMENT BY 50;

CREATE TABLE sensor_readings (
    id BIGINT PRIMARY KEY,
    sensor_key VARCHAR(255) NOT NULL,
    reading_value INTEGER NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
);
```

**Note:** Sequence increment/optimizer/allocation must match the Hibernate version, configuration, and migration in use. Setting `INCREMENT BY 50` in the example illustrates the related configuration; do not apply it arbitrarily to an existing sequence or one shared across applications.

### 4.1. Why Choose SEQUENCE for This Example?

When a provider can obtain/assign identifiers before sending `INSERT`, it is usually more convenient to group multiple `INSERT` statements sharing the same SQL shape.

`SEQUENCE` also **does not guarantee batching by itself**: you still need provider configuration, driver support, enough mutations in the same flush window, and no grouping-breaking factors.

### 4.2. The Goal Is Writing Many Rows Correctly Under Transactions

Example creating 1,000 readings in one transaction:

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    for (int i = 0; i < 1_000; i++) {
        em.persist(new SensorReading(
            "sensor-A",
            i,
            Instant.now()
        ));
    }

    em.getTransaction().commit();

} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;

} finally {
    em.close();
}
```

The desired business outcome is 1,000 rows committed when the transaction succeeds, **not "exactly 20 JDBC batches" under a JPA standard**.

---

# Part I — How Does a Provider Implement Write Batching?

## 5. Hibernate JDBC Batching

Hibernate has a common setting:

```properties
hibernate.jdbc.batch_size=50
```

A positive value allows Hibernate to consider grouping multiple statement operations into JDBC batches per its provider implementation.

**A value of 50 does not mean Hibernate always groups exactly 50 rows in every execution.**

A batch may be smaller when:

- Only 17 pending `INSERT`s remain at the end.
- SQL shape changes.
- Entity type changes.
- Another flush boundary intervenes.
- Database/generated-key strategy forces early execution.
- Dependencies or ordering require splitting groups.
- Driver/provider/dialect does not fully support a case.
- Dynamic SQL/optimistic locks alter grouping.

### 5.1. Related Settings

In Hibernate, for example:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

These properties are Hibernate-specific. Exact names and support should be verified against **the Hibernate version in use** before deploying to production.

`order_inserts` and `order_updates` allow Hibernate to **consider reordering mutation statements** to improve grouping. No strict order is guaranteed, and reordering can incur extra CPU/memory overhead.

### 5.2. Example of Grouping the Same SQL Shape

Suppose Hibernate needs to execute:

```sql
INSERT INTO sensor_readings
  (id, sensor_key, reading_value, recorded_at)
VALUES (?, ?, ?, ?)
```

1,000 times with different parameter sets.

When JDBC batching is active, the same prepared statement shape can receive multiple parameter sets via `addBatch`, then execute via `executeBatch`.

This differs from a SQL statement like:

```sql
INSERT INTO sensor_readings (...) VALUES
    (...),
    (...),
    (...);
```

A JDBC batch is **not necessarily** logged as a single multi-row SQL `INSERT`. The JDBC driver may use protocol batching, rewrite statements, or send multiple operations differently.

### 5.3. Batch Size Is a Workload-Specific Choice

A starting point such as 20–50 operations is common in practice, yet **no single size is optimal for every application**.

Overly large batches can:

- Increase memory for pending statements/parameters.
- Prolong transactions and lock retention.
- Risk hitting driver/DB packet or message size limits.
- Make error attribution within a batch harder.
- Increase tail latency under database contention.
- Lose effectiveness if most SQL shapes differ.

Benchmark with realistic row counts, row widths, network RTT, DB capacity, and SLOs.

---

## 6. What Do `order_inserts` and `order_updates` Solve?

Suppose the same persistence context holds:

```text
INSERT Order A
INSERT Reading A
INSERT Order B
INSERT Reading B
INSERT Order C
INSERT Reading C
```

If the provider executes interleaved SQL shapes, each group may stay tiny. When ordering is valid, it can become:

```text
INSERT Order A
INSERT Order B
INSERT Order C

INSERT Reading A
INSERT Reading B
INSERT Reading C
```

Batching per prepared statement then becomes easier.

### 6.1. SQL Ordering Is an Optimization, Not Business Logic

Do not rely on log order to express:

> "Order A must be created before Reading A because Java called `persist(Order A)` first."

If business logic requires causal ordering, express it with appropriate relationships, constraints, application workflows, and transaction semantics.

### 6.2. Ordering Affects Deadlocks

Consistent ordering by identifiers can **reduce** deadlocks in some workloads. However, reordering also has costs and does not eliminate all deadlocks.

Measure:

- Actual batch sizes.
- Throughput/latency.
- Deadlock rate.
- Lock wait time.
- CPU/memory overhead.

### 6.3. Relationship Dependencies Take Precedence

If `OrderLine` has a foreign key to `PurchaseOrder`, SQL must respect the constraint. A provider cannot arbitrarily emit all child `INSERT`s before the parent when the database checks FKs immediately.

Ordering optimizations must still obey dependencies and database constraints.

---

## 7. Auto-Generated Keys Affect Batching

This is a common reason why "batch size is set to 50 yet logs show single `INSERT`s."

JPA supports identifier generation options including:

```java
GenerationType.IDENTITY
GenerationType.SEQUENCE
GenerationType.TABLE
GenerationType.AUTO
```

Actual impact depends on the provider and database.

### 7.1. IDENTITY Often Makes INSERT Batching Harder in Hibernate

Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

In many Hibernate configurations, the `INSERT` must run early to fetch the database-generated identity value; thus Hibernate may not batch `IDENTITY`-based entity `INSERT`s the way it batches `SEQUENCE`-based writes.

**Do not turn this into a universal rule of the JPA standard or every Hibernate version/driver.** The key point is that generated-ID requirements directly affect SQL deferral and statement batching.

### 7.2. SEQUENCE Can Provide IDs Before INSERT

Example:

```java
@Id
@SequenceGenerator(
    name = "reading_seq",
    sequenceName = "sensor_reading_seq",
    allocationSize = 50
)
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "reading_seq"
)
private Long id;
```

If the provider/DB supports sequences and an appropriate allocation strategy, the entity can receive an ID before inserting the row.

### 7.3. `allocationSize` Is Not JDBC Batch Size

```java
allocationSize = 50
```

concerns the sequence generator's identifier allocation strategy; it does **not** mean one `executeBatch()` will contain 50 `INSERT`s.

The two numbers may happen to match while solving **two independent concerns**.

### 7.4. TABLE Generator Does Not Automatically Optimize INSERT Batching

`GenerationType.TABLE` can use a dedicated table to allocate identifiers. It introduces its own contention/SQL overhead depending on provider/configuration and is not a guarantee of efficient batch inserts.

### 7.5. AUTO Does Not Behave Identically Across Every Database

`GenerationType.AUTO` delegates strategy selection to the provider/dialect. PostgreSQL has sequence support, whereas MySQL commonly has identity-style options; do not assume identical `AUTO` code yields identical batching behavior.

### 7.6. Application-Assigned Keys

An entity using an application-preassigned ID can avoid needing an earlier `SELECT`/`INSERT` solely to obtain a key. Yet self-assigned UUID/snowflake/keys also carry trade-offs regarding index locality, index size, and uniqueness correctness.

Do not swap identifier strategies solely for a small benchmark without checking migration and operational impacts.

---

## 8. When Is SQL Generated in a Loop?

Two code snippets can perform quite differently:

**Loop without manual flush:**

```java
for (int i = 0; i < count; i++) {
    em.persist(new SensorReading(
        "sensor-A", i, now
    ));
}

em.flush();
```

**Flush after every entity:**

```java
for (int i = 0; i < count; i++) {
    em.persist(new SensorReading(
        "sensor-A", i, now
    ));
    em.flush();
}
```

In the second snippet, every flush can force the provider to execute the pending statement early, losing the opportunity to batch multiple `INSERT`s within one flush window.

### 8.1. `flush` Inside a Loop Does Not Mean "Faster"

You might need an early flush to:

- Detect a constraint violation before a subsequent business step.
- Synchronize SQL ahead of a dependent query.
- Manage memory per chunk.
- Satisfy specific foreign-key/identifier flows.

However, flushing after every record is generally detrimental to batching and can increase round trips.

### 8.2. Do Not Call `flush` Thinking It Guarantees Commit

Flush remains inside the transaction. If the transaction rolls back, flushed SQL never becomes committed data.

---

## 9. `flush()` and `clear()` per Chunk

When importing many entities, the persistence context retains many managed instances/snapshots. Holding hundreds of thousands of objects until transaction end can inflate memory and dirty-checking overhead.

A common Hibernate/JPA pattern is chunked flush and clear.

```java
EntityManager em = emf.createEntityManager();

int chunkSize = 50;

try {
    em.getTransaction().begin();

    Instant recordedAt = Instant.now();

    for (int i = 0; i < 10_000; i++) {
        em.persist(new SensorReading(
            "sensor-A", i, recordedAt
        ));

        if ((i + 1) % chunkSize == 0) {
            em.flush();
            em.clear();
        }
    }

    // Synchronize the remaining unflushed remainder.
    em.flush();

    em.getTransaction().commit();

} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;

} finally {
    em.close();
}
```

### 9.1. `chunkSize` and JDBC `batch_size` Are Two Separate Parameters

Both may be set to 50 for illustration, yet:

- `chunkSize` controls application flush/clear boundaries and managed-entity memory.
- `hibernate.jdbc.batch_size` controls provider-side JDBC batching opportunities.

Do not treat the two values as identical in logic or tests.

### 9.2. `clear()` Detaches All Managed Entities

After:

```java
em.clear();
```

entity references held outside become detached. Mutating their fields afterward **is not automatically synchronized** via the context as before.

If the loop interacts with entities still needed later, `clear()` can break code relying on `em.contains(...)`, lazy access, or subsequent cascades.

### 9.3. Flush/Clear Does Not Split the Transaction

The code above still uses **one large transaction**. If record 9,999 throws an error and the transaction rolls back, all 10,000 uncommitted rows can roll back.

Diagram:

```text
BEGIN
  persist 50 -> flush/clear
  persist 50 -> flush/clear
  ...
  persist 50 -> flush/clear
COMMIT

A single transaction.
```

**Flush/clear chunking** does not equal **commit chunking**.

### 9.4. Committing per Chunk Is a Separate Decision

If you want every 500 records to commit independently, you need separate transaction boundaries:

```text
Transaction A: rows 1..500 -> commit
Transaction B: rows 501..1000 -> commit
...
```

When one chunk fails, earlier chunks are already committed. The entire import is no longer all-or-nothing; it requires its own business contract, checkpoints, idempotency, and retry policy.

---

## 10. Spring Data JPA `saveAll` Does Not Guarantee JDBC Batching

A repository:

```java
public interface SensorReadingRepository
        extends JpaRepository<SensorReading, Long> {
}
```

Usage:

```java
List<SensorReading> items = ...;
repository.saveAll(items);
```

`saveAll` is a **multi-entity processing API**, not a JPA standard JDBC batching guarantee.

Spring Data JPA typically processes entities via persistence operations like `save`; whether Hibernate batches SQL depends on the setup beneath the repository.

### 10.1. One `saveAll` Can Still Cause Many `INSERT` Executions

Contributing factors:

- `hibernate.jdbc.batch_size`.
- Key generation: `IDENTITY` vs. `SEQUENCE`.
- Transaction boundaries.
- SQL shape.
- Cascades and associations.
- Provider/dialect.
- Driver settings.

### 10.2. `saveAllAndFlush` Is Also Not "Batch All"

```java
repository.saveAllAndFlush(items);
```

Triggers flushing at a different moment, **without promising batch size or number of network calls**.

### 10.3. Outer Transaction Matters

When importing:

```java
@Transactional
public void importData(List<ReadingInput> inputs) {
    List<SensorReading> items = ...;
    repository.saveAll(items);
}
```

The whole import can share the service's transaction/context. Calling the repository record-by-record without an outer transaction changes transaction boundaries and reduces batching opportunities.

Do not mistakenly think `@Transactional` turns multiple repository methods into a single prepared statement; it only coordinates the transaction boundary.

### 10.4. Spring Proxy Self-Invocation

In Spring proxy-based mode:

```java
this.importData(inputs);
```

can bypass `@Transactional` advice on the internally invoked method. If the transaction boundary is not what you expect, batching/flushing behavior also changes.

Verify that the service actually executes through its proxy or use appropriate transaction orchestration.

---

## 11. Insert Batching Differs from Update Batching

### 11.1. Batch INSERT

Many new entities:

```java
for (ReadingInput input : inputs) {
    em.persist(new SensorReading(
        input.sensorKey(),
        input.value(),
        input.recordedAt()
    ));
}
```

The provider can batch `INSERT`s having the same SQL shape.

### 11.2. Batch UPDATE

Many managed entities loaded and modified:

```java
for (Long id : readingIds) {
    SensorReading reading =
        em.find(SensorReading.class, id);

    // Assume entity has a domain method adjusting data.
    reading.correctValue(newValue);
}
```

Provider dirty checking can generate multiple `UPDATE` statements and batch them when conditions allow.

This snippet illustrates a scenario with an extra domain method; the `SensorReading` entity in Section 4 has an immutable-style API and does not define `correctValue`. In a real project, declare the method or use an appropriate mutable entity.

### 11.3. N `SELECT`s Before `UPDATE` Are a Separate Cost

If looping over N IDs calls `em.find()` N times, you might optimize the `UPDATE`s via JDBC batching while still issuing N `SELECT`s whenever IDs are absent from L1/L2.

When optimizing, measure all of:

- `SELECT` count/rows.
- `UPDATE` batch executions.
- Entity hydration overhead.
- Database lock contention.
- Total latency.

### 11.4. Bulk JPQL UPDATE Is a Different Mechanism

```java
int affected = em.createQuery(
    """
    UPDATE InventoryItem i
    SET i.quantity = i.quantity + :increment
    WHERE i.category = :category
    """
)
.setParameter("increment", 1)
.setParameter("category", category)
.executeUpdate();
```

A bulk JPQL `UPDATE` can affect many rows with **one SQL `UPDATE`**, which is not equivalent to batching many managed-entity `UPDATE`s.

Bulk DML typically bypasses per-row normal entity dirty checking/lifecycle callbacks and can render managed entities in L1 stale. Check versioning, auditing, cache invalidation, and transaction correctness.

### 11.5. Do Not Use Bulk DML to Sidestep Business Invariants

If each entity update requires domain validation/callbacks or optimistic version checks, switching wholesale to bulk SQL can alter correctness. Performance gains must be evaluated alongside correctness.

---

## 12. Batch DELETE and Foreign-Key Relationships

Multiple `em.remove(entity)` calls can emit multiple `DELETE` statements. The provider can batch them if SQL shapes and dependencies permit.

However, deletion involves:

- Foreign-key constraints.
- `REMOVE` cascades.
- Orphan removal.
- Join tables.
- Child rows needing deletion before parents.
- Entity lifecycle callbacks.
- Versioned `DELETE` semantics.

### 12.1. One Remove Can Generate Multiple SQL Statements

```java
em.remove(order);
```

on an aggregate with children may require:

```text
DELETE order_lines ...
DELETE order_tags ...
DELETE orders ...
```

Do not infer from removing one entity that JDBC executes only one `DELETE`.

### 12.2. SQL Ordering Must Respect Dependencies

The provider may have to handle child rows/association tables before the parent to satisfy foreign keys. This limits arbitrarily batching all `DELETE`s in a single order.

### 12.3. Bulk DELETE Differs from Entity Remove

```java
em.createQuery(
    "DELETE FROM PurchaseOrder o WHERE o.status = :status"
)
.setParameter("status", OrderStatus.CANCELLED)
.executeUpdate();
```

Bulk `DELETE` lacks the same per-entity lifecycle/cascade semantics as calling `em.remove()` on each managed entity. Understand database cascading, JPA cascades, orphan removal, versioning, and L1 state before using it.

---

## 13. Relationships/Cascades and Batching

Suppose:

```java
@Entity
class PurchaseOrder {

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();
}
```

Each order has 10 lines. Creating 100 orders can actually produce:

```text
100 INSERT purchase_orders
1000 INSERT order_lines
```

not counting IDs, join tables, or additional mapped tables.

### 13.1. One `persist(order)` Does Not Equal One INSERT

Cascades can cause the provider to persist many child entities.

### 13.2. Dependencies Affect Ordering

`OrderLine` has FK `order_id`. When the provider does not yet know the parent ID or the database requires the parent to exist first, SQL order may have to be coordinated.

### 13.3. `IDENTITY` on the Parent Can Affect Children

If the parent ID must come from an early `INSERT`, batching opportunities can be lower than with preallocated identifiers.

### 13.4. Be Careful When Calling `clear` During Aggregate Processing

After flush/clear, parent and children become detached. Domain methods like `order.addLine(...)` on a detached graph will not automatically generate managed child `INSERT`s without appropriate reattachment/persist calls.

### 13.5. Relationships Must Remain Correct Even with Batching Off

Do not rely on an SQL ordering optimization to accidentally avoid a foreign-key violation. Mappings and transaction design must be valid regardless of whether the provider reorders statements.

---

## 14. Dynamic INSERT/UPDATE Can Produce Different SQL Shapes

JDBC batching works best when operations share the exact same prepared SQL form.

Suppose two entities of the same type cause Hibernate to emit different SQL:

```sql
INSERT INTO products (id, sku, name)
VALUES (?, ?, ?);

INSERT INTO products (id, sku, name, description)
VALUES (?, ?, ?, ?);
```

When SQL text differs, they cannot straightforwardly use the **same prepared statement batch**.

### 14.1. Hibernate `@DynamicInsert`

Hibernate offers the `@DynamicInsert` extension in certain scenarios, making the `INSERT` column set depend on non-null values/dynamic generation semantics. This can produce many SQL shapes and reduce batching opportunities.

### 14.2. Hibernate `@DynamicUpdate`

`@DynamicUpdate` can emit `UPDATE`s containing only dirty columns, causing SQL forms to vary across entities. It can reduce updated bytes/columns while trading off prepared-statement reuse and batching.

### 14.3. Do Not Claim Dynamic SQL Is Always Slow

With wide rows and few changing columns, dynamic update can be beneficial. Benchmark end-to-end on the specific workload.

---

## 15. Optimistic Locking and JDBC Batch Update Counts

JPA `@Version` enforces optimistic concurrency:

```java
@Version
private Long version;
```

During `UPDATE`, the provider typically needs to verify the row updated cleanly against the expected version.

Conceptual SQL example:

```sql
UPDATE inventory_items
SET quantity = ?, version = ?
WHERE id = ? AND version = ?;
```

If the affected row count is 0, the provider can detect an optimistic conflict.

### 15.1. Batch UPDATE Needs Compatible Results

A JDBC driver may return batch update counts containing values like `SUCCESS_NO_INFO` or driver-specific semantics. The provider must enforce optimistic locking properly within driver/dialect capabilities.

Consequently, batching on versioned entities may be adjusted or restricted by provider/version. Do not assume all versioned updates batch identically to non-versioned updates.

### 15.2. Do Not Disable Optimistic Locking to Boost Throughput

If business logic needs concurrent-update detection, removing `@Version` just to boost batch rates can cause lost updates.

### 15.3. Roll Back the Entire Transaction When One Entity Conflicts

When a batch hits an optimistic conflict or SQL violation, the transaction may have to roll back. Even though some SQL statements in the batch executed within the transaction, they are not necessarily committed.

Proper recovery means rolling back the failed attempt, using a fresh context, reloading state, and applying business retry/merge decisions; do not keep flushing on a broken context.

### 15.4. Do Not Use `rowCount == batchSize` as a Portable Invariant

Some drivers return counts lacking per-operation detail, and providers vary in strategy. Test competing-transaction conflict behavior, not just raw counts.

---

## 16. SQL Batching Does Not Replace Transaction Isolation

Two transactions updating/inserting the same business key can still contend even with batching enabled.

Example:

```text
Transaction A: batch INSERT 50 order codes
Transaction B: batch INSERT 50 order codes

One key appears in both batches
```

Database `UNIQUE` constraints must protect the invariant. Batching does not by itself resolve:

- Duplicate business keys.
- Race conditions.
- Optimistic conflicts.
- Foreign-key references.
- Deadlocks.
- Serialization failures.
- Read/write isolation.

### 16.1. A Batch Can Fail Mid-Way

JDBC `BatchUpdateException` can include update counts for certain operations. Never treat those counts as committed results while the transaction has not committed.

### 16.2. Batching and Idempotency

If an import transaction loses its connection at commit, the application may not know whether the database committed. Retrying the same payload can cause duplicates or conflicts.

The solution lies in business idempotency keys, `UNIQUE` constraints, reconciliation, or staging workflows—not increasing `batch_size`.

---

# Part II — Proper Measurement

## 17. Do Not Count `persist` Calls and Call That SQL Count

Example:

```java
for (int i = 0; i < 100; i++) {
    em.persist(...);
}
```

The Java counter sees 100 calls. Yet:

- No `INSERT` may have been sent yet.
- Sequence `SELECT` operations may be emitted.
- Flushing may wait until commit.
- The provider may batch prepared statements.
- Mappings may produce multiple SQL statements per entity.
- Business code may throw before flush, sending zero `INSERT`s.
- The whole transaction may roll back.

**100 `persist` calls do not equal 100 JDBC executions or 100 committed rows.**

---

## 18. Hibernate Statistics Do Not Directly Equal JDBC Batch Execution Counts

Hibernate provides an API:

```java
SessionFactory sessionFactory =
    emf.unwrap(SessionFactory.class);

Statistics statistics =
    sessionFactory.getStatistics();

statistics.setStatisticsEnabled(true);
statistics.clear();
```

Common counters:

```java
long inserts =
    statistics.getEntityInsertCount();

long updates =
    statistics.getEntityUpdateCount();

long deletes =
    statistics.getEntityDeleteCount();

long prepared =
    statistics.getPrepareStatementCount();
```

This is a **Hibernate-specific API**.

### 18.1. Entity Counters Measure Entity-Level Events

If `getEntityInsertCount()` rises by 1,000, that shows Hibernate recorded entity insert events; **it does not mean `executeBatch()` was called 1,000 times or once**.

### 18.2. Prepared Statement Count Is Not Batch Count

`getPrepareStatementCount()` counts prepared statements under Hibernate statistics semantics. It is not the count of `executeBatch()` calls and certainly not network round trips.

A single prepared statement can be reused across many parameter sets.

### 18.3. Statistics Require Isolation

`Statistics` is typically scoped at `SessionFactory`. Concurrent tests or background requests sharing the factory pollute counters.

Measure within an isolated window; `statistics.clear()` only resets counters—it does not truncate tables, close connections, or clear DB caches.

---

## 19. SQL Logs Still Display Multiple INSERTs When Batching Works

If Hibernate logs:

```sql
insert into sensor_readings (...) values (?, ?, ?, ?)
insert into sensor_readings (...) values (?, ?, ?, ?)
insert into sensor_readings (...) values (?, ?, ?, ?)
```

you cannot conclude three network round trips occurred.

The provider may log the SQL form per ORM operation while the JDBC driver groups executions via `addBatch`/`executeBatch`.

### 19.1. SQL Log and Executed JDBC Calls Are Two Layers

```text
ORM generated SQL text:
  INSERT (parameters set A)
  INSERT (parameters set B)
  INSERT (parameters set C)

JDBC:
  prepareStatement(SQL)
  addBatch(A)
  addBatch(B)
  addBatch(C)
  executeBatch()
```

This is a conceptual diagram; it does not promise every provider calls JDBC in these exact steps.

### 19.2. The Driver Can Rewrite Batches

Some JDBC drivers optimize by rewriting batches into multi-row SQL or wire-protocol operations. Behavior depends on driver configuration.

Therefore even the `executeBatch()` call count **does not necessarily equal** physical network round trips.

---

## 20. Use JDBC-Level Instrumentation to Observe Batching

To verify whether a Hibernate/JDBC configuration actually batches:

- Use a `DataSource` proxy/wrapper or JDBC observer capable of recording `addBatch` and `executeBatch`.
- Record batch-size distributions.
- Distinguish `SELECT`/`INSERT`/`UPDATE`/`DELETE`.
- Count affected DB rows.
- Track SQL errors, retries, and transaction outcomes.
- Supplement with DB-side metrics and latency.

### 20.1. Do Not Treat `StatementInspector` as a JDBC Batch Counter

Hibernate's `StatementInspector` observes SQL prepared/adjusted by the provider at the ORM layer, not a guaranteed exact counter of `executeBatch` at the JDBC boundary.

It helps inspect query shapes, yet **is insufficient to prove batch counts or wire round trips**.

### 20.2. Place the DataSource Proxy in the Right Position

Diagram:

```text
Hibernate
   |
   v
JDBC DataSource proxy
  - record prepareStatement
  - record addBatch
  - record executeBatch
   |
   v
JDBC Driver
   |
   v
Database
```

If a test query runs against a different `DataSource` than the observed proxy, counts will be wrong. Ensure the real application uses the instrumented `DataSource`.

### 20.3. Be Explicit About Units of Measurement

| Metric | What It Can Tell You | What It Cannot Prove Alone |
| --- | --- | --- |
| Entities persisted | Java intent count | Number of `INSERT`s/round trips |
| Hibernate entity insert count | ORM entity insert events | JDBC batch executions |
| JDBC `addBatch` calls | Parameter sets added | Commit/success |
| JDBC `executeBatch` calls | Driver batch API invocations | Exact physical network RTT |
| JDBC `executeUpdate` calls | Non-batched executions | Rows committed |
| DB rows inserted | Rows affected/observed | Number of round trips |
| Transaction commits | Committed transaction count | Batch size |
| p95 latency | User-facing performance | Whether cache/batching worked |
| DB lock wait | Contention | Data correctness |

---

## 21. Properly Reporting Experiment Results

Suppose running 10,000 sensor readings; record:

| Field | Example |
| --- | --- |
| Provider | Hibernate 6.x |
| Database | Target PostgreSQL version |
| Driver | Recorded PostgreSQL JDBC version |
| ID generation | SEQUENCE `allocationSize` 50 |
| Entity mapping | No cascades/collections |
| Transaction | One `RESOURCE_LOCAL` transaction |
| JDBC batch config | 50 |
| Insert ordering | Enabled |
| Flush chunk | 50 |
| Entity input | 10,000 |
| JDBC batch executions | **Actual measured value** |
| Batch sizes observed | **Actual distribution** |
| INSERT count | **Actual measured value** |
| Rows committed | 10,000 if succeeded |
| Total duration | **Actual measured value** |
| Memory/GC | **Actual measured value** |
| SQL errors | 0 or specific error |

Never fabricate batch execution counts just because `10000 / 50 = 200`. That is **an ideal estimate**, not a measured result.

---

## 22. Comparing Batching Enabled vs. Disabled

A useful benchmark compares at least two configurations:

**Case A — batching off:**

```properties
hibernate.jdbc.batch_size=0
```

**Case B — batching enabled:**

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
```

These properties are Hibernate-specific. Results depend on provider version and entity mapping batchability.

Keep all other factors equal:

- Same database and schema.
- Same entity model.
- Same ID generator.
- Same row count and payload size.
- Same transaction boundaries.
- Same connection pool settings.
- Same indexes/constraints.
- Same machine/network conditions.
- Same warm-up/caching conditions.

### 22.1. Do Not Look at a Single Run's Timing

The first run may include JVM JIT, connection pool startup, DB buffer/cache warm-up, and query plan compilation. Run multiple iterations and examine distributions instead of concluding from one run.

### 22.2. Throughput and p95 Latency Can Trade Off

A large batch can raise records/second while making an individual request wait longer. Choose according to SLOs: bulk ingestion and online create APIs have different targets.

### 22.3. Track Both Rows/s and Resource Usage

Report:

- Rows committed/s.
- Time to commit N rows.
- JDBC batch execution count.
- Lock waits and deadlocks.
- Connection occupancy.
- Heap/GC.
- DB CPU/I/O/network.
- SQL errors/retry counts.

"Fewer lines in the SQL log" is not a benchmark.

---

# Part III — Correctness and Transactions

## 23. SQL Order Is Not Business Event Order

If you call:

```java
em.persist(orderA);
em.persist(orderB);
em.persist(orderC);
```

the provider may defer/group `INSERT`s. Business logic must never infer external event emission ordering from JDBC execution ordering.

### 23.1. Triggers Can Observe SQL Execution Order

If a database trigger depends on `INSERT` ordering, provider SQL ordering can influence concrete behavior. That is even more reason to:

- Design trigger logic without depending on unguaranteed order.
- Enforce clear data constraints.
- Test on the target provider/database.
- Avoid using `order_inserts` as a business sequencing mechanism.

### 23.2. Timestamps Should Not Be Inferred from SQL Ordering

An entity has `createdAt` set in Java before flush. SQL statements may execute in a different sequence. Timestamps/business ordering should be defined via data/domain contracts, not provider log order.

### 23.3. Generated IDs Do Not Necessarily Match Business Order

Sequence values can have gaps due to caching/rollback, and ID assignment order does not guarantee commit order.

Do not treat ascending `id` as proof of transaction completion order if business rules demand a strict sequencing contract.

---

## 24. Errors in a JDBC Batch Do Not Mean Half the Transaction Committed

If one statement in a batch hits a unique constraint violation:

```text
BEGIN
  Batch:
    INSERT A
    INSERT B
    INSERT C -> UNIQUE violation
  ...
  ROLLBACK
```

The database may have executed earlier statements prior to the exception, yet if they belong to the same uncommitted transaction and the transaction rolls back, those changes do not become committed state.

### 24.1. `BatchUpdateException` Update Counts Have Limits

JDBC `BatchUpdateException` can provide `getUpdateCounts()` or related metadata. Depending on the driver, entries may be `SUCCESS_NO_INFO` or `EXECUTE_FAILED`.

Do not rely on update counts alone to conclude **committed rows**.

### 24.2. Never Continue Using a Failed EntityManager/Transaction

After a Hibernate/JPA flush error, the transaction may be marked rollback-only or the database transaction aborted.

Do not write:

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    log.warn("Skip one record", ex);
    em.persist(nextRecord);
}
```

inside the same broken context.

Roll back/discard the context, then apply an appropriate transaction/chunk retry policy.

### 24.3. Per-Row Skipping Must Be Designed Up Front

If business rules require "skip 10 bad rows, import 990 valid rows," you can:

- Validate before writing.
- Use a staging table with error reporting.
- Split transactions into smaller chunks/records.
- Use database-specific conflict handling with clear semantics.
- Use savepoints/nested transactions only when supported and tested on your provider/driver.

Do not turn catching a flush exception into ambiguous "partial success."

---

## 25. Committing a Batch Does Not Always Mean External Effects Succeeded

The database transaction may commit while an email, message broker, search index, or external API has not yet received the change.

If a batch import needs to publish 1,000 events, firing events directly inside entity callbacks can emit events before commit. If commit rolls back, external side effects do not roll back automatically.

Options:

- Write internal audit records in the same transaction.
- Use a transactional outbox recording event intent alongside business rows.
- Have a worker publish events post-commit with retries/idempotency.
- Combine with CDC if architecturally suitable.

JDBC batching provides no distributed atomicity with external systems.

---

## 26. Hibernate `@BatchSize` Is Not Write Batching

A common point of confusion:

```java
@org.hibernate.annotations.BatchSize(size = 20)
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

In Hibernate, `@BatchSize` primarily relates to **batch fetching**—reducing the number of `SELECT` statements when loading lazy (`LAZY`) entities/collections in groups.

It does **not** configure 20 `INSERT`/`UPDATE` statements to be grouped into one JDBC write batch.

### 26.1. Read vs. Write

| Tool | Primary Purpose |
| --- | --- |
| Hibernate `@BatchSize` | Batch fetch on reads |
| `hibernate.default_batch_fetch_size` | Default fetch batching |
| `JOIN FETCH` | Query fetch plan |
| JPA `EntityGraph` | Graph-based fetch control |
| `hibernate.jdbc.batch_size` | JDBC write batching |
| `hibernate.order_inserts` | SQL insert ordering optimization |
| `hibernate.order_updates` | SQL update ordering optimization |

Never answer "how do I speed up 10,000 INSERTs?" simply by putting `@BatchSize` on a collection.

### 26.2. N+1 `SELECT`s Differ from N `INSERT`s

If a request reads 100 orders and touches lazy children, N+1 `SELECT`s can arise; the fix involves fetch plans/batch fetching. If a request creates 1,000 rows, write batching addresses a different cost.

---

# Part IV — Illustrative Tests

## 27. Portable Test: Verify Committed Rows, Do Not Assert Batch Count

An integration test **targeting the JPA contract** should verify data correctness:

```java
@Test
void persistingManyReadingsCommitsExpectedRows() {
    String sensorKey =
        "test-" + UUID.randomUUID();

    int count = 120;

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        for (int i = 0; i < count; i++) {
            em.persist(new SensorReading(
                sensorKey,
                i,
                Instant.now()
            ));
        }

        em.getTransaction().commit();

    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;

    } finally {
        em.close();
    }

    EntityManager verify = emf.createEntityManager();

    try {
        Long rows = verify.createQuery(
            """
            SELECT COUNT(r)
            FROM SensorReading r
            WHERE r.sensorKey = :key
            """,
            Long.class
        )
        .setParameter("key", sensorKey)
        .getSingleResult();

        assertEquals((long) count, rows);

    } finally {
        verify.close();
    }
}
```

This is a functional test. It **does not assert that Hibernate called `executeBatch` exactly three times**.

### 27.1. Why Not Assert SQL Execution Count in a Portable Test?

JPA does not specify SQL statement counts, JDBC batch sizes, or network round trips. Portable tests should not break merely because a provider changes implementation while keeping data accurate.

### 27.2. Verify Actual Data, Not Just Count

If the use case requires all `readingValue`s from 0 to 119, a stronger test verifies values and mappings as well. `COUNT` is only a baseline assertion.

### 27.3. The Transaction Must Commit Before Verification

Never query the same uncommitted EntityManager to conclude rows committed. Close the write transaction and verify in a new context.

---

## 28. Provider-Specific Test: Instrumenting JDBC Batching

To confirm a Hibernate configuration actually batches:

1. Create a `DataSource` proxy/wrapper recording `addBatch` and `executeBatch`.
2. Boot the JPA provider with `hibernate.jdbc.batch_size=50`.
3. Execute 120 `INSERT`s of the same SQL shape in one transaction.
4. Measure actual batch executions and batch-size distributions.
5. Assert a **provider/driver-version-conditional target**, not a portable JPA assertion.
6. Verify 120 committed rows in the DB.
7. Document DB/driver/dialect/ID generator/flush plan.

### 28.1. Conceptual Test Harness

```java
record BatchObservation(
    long addBatchCalls,
    long executeBatchCalls,
    List<Integer> observedBatchSizes
) {
}
```

This is only a DTO holding instrumented measurements, **not a built-in Jakarta Persistence counter**.

A test could make assertions like:

```java
assertEquals(120, rowsCommitted);
assertTrue(observation.addBatchCalls() > 0);
assertTrue(observation.executeBatchCalls() > 0);
```

When no JDBC proxy is configured, **do not invoke** those assertions. With a different provider/driver, `addBatch` might not be the optimization strategy used; assertions must fit the target stack.

### 28.2. Do Not Compute `ceil(120/50)` as a Fact

Ideally, 120 operations with batch size 50 might form groups of 50, 50, 20. Yet SQL shapes, flush windows, generated IDs, and driver choices can alter results.

An assertion like "exactly 3 `executeBatch` calls" only belongs in a test where harness and provider settings are pinned and behavior is confirmed—not as a JPA standard condition.

---

## 29. Testing `IDENTITY` vs. `SEQUENCE`

To compare fairly:

- Create two data-equivalent entity mappings differing only in ID strategy.
- Use the same database/driver/provider version.
- Use the same transaction/row count.
- Use the same JDBC batch setting.
- Instrument `executeBatch` and SQL.
- Verify committed rows.
- Measure throughput and memory.

### 29.1. Do Not Alter a Production Table's ID Strategy Just to Experiment

Switching from `IDENTITY` to `SEQUENCE` can involve:

- Schema migrations.
- Handling current sequence values.
- Checking key allocation across multiple app instances.
- Changing insert ordering and generated-key handling.
- Planning a migration rollback path.

Benchmark on a dedicated test schema first.

### 29.2. `SEQUENCE` Also Has Costs

The provider may still invoke the sequence to obtain IDs even with allocation optimization. Report sequence fetches and `INSERT` batch executions separately.

---

## 30. Testing `flush/clear` Chunking

Scenario:

1. Create 125 readings.
2. Chunk size = 50.
3. `flush/clear` at 50, 100, and end 125.
4. Commit.
5. Query from a fresh EntityManager.
6. Assert exactly 125 rows and values.

### 30.1. Test Detached Java Object State

After `clear()`:

```java
SensorReading first = ...;
em.persist(first);
em.flush();
em.clear();

assertFalse(em.contains(first));
```

The object `first` is detached. Even if you still hold the Java reference, mutating its fields after `clear` is not dirty-checked in the current context.

### 30.2. Test Rollback at Transaction End

Even after flushing multiple chunks, if an exception forces the whole transaction to roll back, the DB must retain none of the rows from that transaction.

Do not confuse `flush/clear` with chunk commits.

### 30.3. Testing Per-Chunk Commits Is a Different Contract

If 3 chunks commit in 3 transactions, chunks 1 and 2 can remain committed when chunk 3 fails. Tests must verify checkpoint/resume and idempotency rather than expecting batch-wide all-or-nothing.

---

## 31. Testing Optimistic Locking During Batch Updates

A provider-specific test should cover:

- Entities having `@Version`.
- Two transactions reading the same entity version.
- Transaction A updates and commits.
- Transaction B holds the stale version and tries to flush/commit.
- Assert optimistic conflict per provider.
- Verify database state from a fresh context.
- Never allow batching to hide or bypass version conflicts.

This verifies **optimistic locking correctness** with or without batching.

### 31.1. Do Not Count Updated Rows as a Substitute for Optimistic Guarantees

Drivers may report batch counts differently; the provider must still enforce version checks properly. Use competing-transaction tests to prove state cannot be silently overwritten.

### 31.2. When a Conflict Occurs

Roll back/discard the failed persistence context; to retry, reload entities in a new transaction. Never continue flushing a broken context.

---

## 32. SQL Constraints and Failure Attribution in a Batch

When 100 records are batched and record 73 violates a unique key:

- The exception may be a JDBC `BatchUpdateException`/provider wrapper.
- The driver may expose `getUpdateCounts()` and `getNextException()`.
- Hibernate may wrap it in `ConstraintViolationException`.
- The transaction may be rollback-only.
- Pinpointing the failing record may not be as straightforward as single-row inserts.

### 32.1. Split Chunks for Operational Recovery

If per-row error reporting is required, import via a staging table or chunks with error tracking.

### 32.2. Never Run Diagnostic SQL Inside a Failed Transaction

In PostgreSQL, after a SQL error a transaction enters an aborted state. Roll back before querying further, or use a fresh context/transaction.

### 32.3. State the Partial-Success Contract Explicitly

An import can pick:

- Whole-file all-or-nothing.
- Commit per chunk.
- Independent per-row operations.
- Policy-driven conflict ignoring.
- Staging + validation + publish.

JDBC batching does not decide those business contracts for you.

---

# Part V — Operational Scenarios

## 33. When Enabling Batching Fails to Improve Throughput

Common causes:

| Observation | Possible Cause | Investigation |
| --- | --- | --- |
| Batch size 50 yet no JDBC batches | `IDENTITY`/driver/config inactive | Check ID strategy, JDBC instrumentation |
| Small batch executions | Interleaved SQL shapes | `order_inserts`, dynamic SQL |
| Writes slow despite active batching | Indexes/constraints/I/O/locks | DB execution metrics |
| Heap climbs sharply | L1 holding too many managed entities | Chunked flush/clear |
| Many `SELECT`s during insert flow | Sequences/lookups/validation/associations | SQL breakdown |
| `saveAll` still very slow | Transaction boundaries or generated IDs | Service transaction/driver |
| Good batching yet slow commit | Huge transaction, WAL/constraints/locks | DB wait/commit latency |
| Batch update still issues N `SELECT`s | Loading entities one by one by ID | Fetch plan/DTO/bulk alternative |
| `@BatchSize` fails to cut `INSERT`s | Annotation is for fetching | Use write batching settings |
| SQL log still shows N `INSERT`s | Logs print ORM statements | Count JDBC `executeBatch` |
| Versioned updates do not batch as hoped | Driver/provider version row-count handling | Test versioned behavior |
| Deadlocks rise with larger batches | Lock duration/ordering | Measure lock waits, shrink chunk/batch |

### 33.1. The Biggest Factor Might Not Be Batching

For instance, a 10,000-row workload hitting a table with 20 indexes and multiple triggers still forces the database to maintain all indexes/triggers even if JDBC batching cuts protocol overhead.

Batching does not eliminate per-row CPU/I/O costs on the database.

### 33.2. Database Connection Pools Do Not Batch Automatically

Increasing HikariCP pool size does not make each connection group more `INSERT`s. Pool size addresses concurrency/connection reuse, not JDBC batch construction.

### 33.3. Driver Rewrite Options Are a Separate Layer

Some drivers offer parameters to rewrite batched `INSERT`s; check your driver version's documentation. Enabling them is not a JPA guarantee and can affect SQL shape, returning clauses, or generated-key behavior.

---

## 34. When to Consider JDBC/Native Bulk Instead of Entity Persistence?

JPA entity persistence fits when:

- Lifecycle/cascades/managed relationships are needed.
- Dirty checking is needed.
- Per-entity optimistic locking is needed.
- Domain methods/validation are needed.
- Record volume is moderate or batching suffices.

JDBC/native bulk fits better when:

- Ingestion is massive and mapping overhead dominates.
- Per-entity callbacks are unnecessary.
- Schema is stable.
- Database-specific multi-row `INSERT`/`COPY`/bulk loaders are desired.
- Transactions, idempotency, and error handling can be managed directly.

### 34.1. PostgreSQL `COPY` Is a Different Mechanism

`COPY` can be highly effective for bulk data loading, yet **it is not JPA `persist` batching**. It has its own constraint/transaction semantics and requires testing domain rules.

### 34.2. Native SQL Is Not Automatically Safer

Native bulk operations can:

- Bypass the entity lifecycle.
- Make the persistence context stale.
- Skip application domain validation.
- Require manual versioning/caching handling.
- Tie code tightly to database dialects.

Switch approaches only after identifying the bottleneck and assessing correctness implications.

---

## 35. Distinction Table: JPA Standard, Hibernate, and Database

| Concern | JPA Standard | Hibernate / Provider | JDBC / DB |
| --- | --- | --- | --- |
| Entity lifecycle `persist/remove` | Standardized contract | Implementation | N/A |
| Managed state dirty checking | Standardized semantics | Implementation algorithm | SQL |
| `flush()` | API and semantics | Chooses SQL generation/order | Executes in transaction |
| `FlushModeType.AUTO/COMMIT` | Standardized | Specific strategy | N/A |
| Transaction commit/rollback | JPA/JTA integration | Resource coordination | Database ACID |
| Batch size setting | **Not mandated** | `hibernate.jdbc.batch_size` | JDBC supports batching API |
| Reordering `INSERT`/`UPDATE` | **No SQL order promise** | `order_inserts`/`order_updates` | Driver/DB order |
| Identity/sequence generation | Mapping API | Chooses optimizer/SQL | `IDENTITY`/`SEQUENCE` support |
| JDBC `addBatch/executeBatch` | Not exposed directly | May invoke | JDBC API |
| Physical network RTT | Not promised | Depends on execution | Driver/protocol/network |
| Multi-row `INSERT` rewrite | Not promised | May depend on driver | Driver/dialect |
| `UNIQUE`/FK/`CHECK` enforcement | Mapping metadata | May generate DDL | DB enforces constraints |
| Optimistic locking | Standardized contract | Version check implementation | Update counts/constraints |
| SQL log format | Not specified | Provider logging | Driver/DB logs |
| `@BatchSize` | Not a JPA standard | Batch fetching | `SELECT` optimization |

**Never report a provider-specific benchmark as "the JPA specification guarantees X batches."**

---

# Part VI — Practice Exercises and Solutions

## 36. Scenarios

### Exercise 1. Does calling `persist` a thousand times mean a thousand immediate `INSERT`s?

**Answer:** No. The provider may defer SQL, send it early for ID generation, or generate multiple SQL statements per entity. JPA makes no guarantees on exact timing or statement counts.

### Exercise 2. Does `flush()` commit?

**Answer:** No. Flush synchronizes pending changes within the transaction; rollback can undo them.

### Exercise 3. Is `hibernate.jdbc.batch_size=50` part of JPA?

**Answer:** No. It is a Hibernate-specific configuration.

### Exercise 4. Does `saveAll(1_000 items)` guarantee a JDBC batch?

**Answer:** No. It is a Spring Data API processing multiple entities; batching depends on provider, driver, and ID strategy.

### Exercise 5. Is `saveAllAndFlush` a transaction commit?

**Answer:** No. Flush does not equal commit.

### Exercise 6. Using `IDENTITY` stops `INSERT` batching from working

**Answer:** Under many Hibernate configurations, `IDENTITY` forces early `INSERT` to get the ID and restricts batching. Check your provider/version instead of treating it as a portable JPA law.

### Exercise 7. Does `allocationSize=50` mean JDBC batch size 50?

**Answer:** No. Allocation optimizes identifier generation.

### Exercise 8. SQL log displays 100 `INSERT` lines

**Answer:** You cannot conclude 100 network round trips occurred. Use JDBC instrumentation to measure `addBatch`/`executeBatch`.

### Exercise 9. Hibernate Statistics `EntityInsertCount=1000`

**Answer:** Does not mean 1,000 JDBC executions occurred.

### Exercise 10. Does one JDBC `executeBatch` guarantee one network RTT?

**Answer:** No. Drivers/protocols may execute differently.

### Exercise 11. Calling `flush` after each `persist`

**Answer:** Can break batching opportunities because every flush forces early synchronization.

### Exercise 12. Calling flush/clear every 50 rows

**Answer:** Bounds persistence-context memory and flush windows; does not create 50-row transactions.

### Exercise 13. The final record fails after 10 flushes in the same transaction

**Answer:** If the entire transaction rolls back, previously flushed rows were still uncommitted and can roll back.

### Exercise 14. Enabling `@BatchSize(size=20)` on a collection

**Answer:** That is batch fetching, not JDBC write batching.

### Exercise 15. `DynamicUpdate` produces varying SQL shapes

**Answer:** Can reduce grouping opportunities; weigh fewer updated columns against prepared-statement reuse.

### Exercise 16. An Order has 20 OrderLines; calling `persist` once

**Answer:** Cascades can generate many entity `INSERT`s and SQL dependencies.

### Exercise 17. Hibernate reorders `INSERT`s

**Answer:** Never rely on SQL log order to express business event sequence; the provider is allowed to optimize within correctness constraints.

### Exercise 18. Enable `order_updates` to reduce deadlocks?

**Answer:** Can help in some workloads via consistent lock ordering, yet does not eliminate all deadlocks and requires trade-off measurement.

### Exercise 19. Batch `UPDATE` on versioned entities

**Answer:** The provider must preserve optimistic locking semantics; batch support/row counts depend on driver/provider.

### Exercise 20. An entity is not dirty

**Answer:** The provider may skip issuing an `UPDATE`; dirty checking is distinct from JDBC batching.

### Exercise 21. Calling `em.find` for each ID then updating

**Answer:** Batch `UPDATE` may still pay the cost of many `SELECT`s; measure end-to-end.

### Exercise 22. Using bulk JPQL `UPDATE` instead of per-entity updates

**Answer:** Can emit less SQL, yet bypasses lifecycle/dirty checking and can leave L1 stale.

### Exercise 23. Batch `DELETE` with FK dependencies

**Answer:** SQL ordering must satisfy constraints; deletes cannot be grouped arbitrarily.

### Exercise 24. A JDBC batch hits a unique constraint violation

**Answer:** Do not treat partial update counts as committed rows. Roll back/close the broken context and follow a chunk retry/error-handling policy.

### Exercise 25. Commit chunks of 500 records each

**Answer:** Exhibits partial success across chunks. Different from flush/clear chunks within one transaction.

### Exercise 26. A portable test asserts exactly three JDBC batches

**Answer:** Out of scope. JPA does not guarantee batch counts; that assertion belongs only in a strictly configured provider-specific test.

### Exercise 27. Is PostgreSQL `COPY` JPA batching?

**Answer:** No. It is a DB-specific bulk import path.

### Exercise 28. A transaction rolls back after multiple flushes

**Answer:** The database holds no committed rows from the rolled-back transaction; Java objects may still hold mutated in-memory state.

### Exercise 29. `GenerationType.AUTO` across multiple databases

**Answer:** Provider/dialect can select different key strategies, changing batchability.

### Exercise 30. Batch size increases yet p95 latency worsens

**Answer:** Larger is not always better; measure transaction length, locks, memory, and JDBC/DB timings.

### Exercise 31. JDBC driver rewrites batch into multi-row SQL

**Answer:** Driver optimization, not a JPA contract. Test on the driver/version in use.

### Exercise 32. One `UPDATE` statement affects 1,000 rows

**Answer:** That may be bulk SQL, not 1,000 JPA managed-entity `UPDATE`s batched over JDBC.

### Exercise 33. Email sent inside `@PostPersist` during batch import

**Answer:** May fire before DB commit; rollback does not retract emails. Use transaction-aware design/outbox.

### Exercise 34. Retrying a batch after connection loss at commit

**Answer:** Commit outcome may be unknown. Use idempotency/reconciliation, not blind retries.

### Exercise 35. Increase connection pool to replace batching?

**Answer:** No. Pools manage connections/concurrency; batching groups operations at the JDBC layer.

---

## 37. Checklist Before Concluding "JPA Batched Writes"

1. Have you distinguished `persist`, flush, commit, and JDBC batches?
2. Is the actual provider Hibernate, EclipseLink, or another?
3. Are provider, version, and dialect documented?
4. Is the batch size setting actually taking effect?
5. Does ID generation use `IDENTITY`, `SEQUENCE`, or `AUTO`?
6. Does sequence allocation/optimizer match DB migrations?
7. Does a single transaction span the operations intended to batch?
8. Are you flushing too frequently?
9. Does `clear()` detach entities still needed afterward?
10. Is L1 memory growing unchecked?
11. Are there many different SQL shapes?
12. Are `DynamicInsert`/`DynamicUpdate` affecting grouping?
13. Are multiple entity types interleaved?
14. Are `order_inserts`/`order_updates` appropriate?
15. Are there foreign-key/cascade dependencies?
16. Do generated IDs force early SQL?
17. Do provider and driver properly support batching versioned updates?
18. Is Hibernate `@BatchSize` being mistaken for write batching?
19. Is `saveAll` being treated as a JDBC batch guarantee?
20. Does instrumentation show actual `addBatch`/`executeBatch` calls?
21. Are SQL logs being mistaken for network round-trip counts?
22. Are Hibernate statistics being misread as JDBC batch counts?
23. Did you verify committed rows post-commit from a fresh context?
24. Did you test rollback when a batch hits a constraint failure?
25. Did you test optimistic locking with batching enabled?
26. Did you distinguish flush chunks from commit chunks?
27. Is there a partial-success/error-reporting plan for imports?
28. Is idempotency handled if transactions are retried?
29. Are throughput, p95, memory, and lock waits measured together?
30. Did you benchmark against the real production JDBC driver/DB engine?
31. Did you avoid relying on SQL execution order for business rules?
32. Are events/audits/external side effects controlled relative to transactions?
33. Did you evaluate bulk JPQL/JDBC/`COPY` options and their correctness implications?
34. Did you document clearly what is a JPA contract vs. provider behavior?

---

## 38. Write Strategy Selection Flowchart

```text
                Need to write many records
                         |
                         v
             Need per-entity lifecycle/
             cascades/optimistic checks?
                  /             \
                Yes              No or minimal
                |                     |
                v                     v
            JPA entity          Consider bulk JPQL,
            persistence         JDBC/native/COPY
                |                     |
                v                     v
       Check key strategy       Check transaction,
       SEQUENCE / IDENTITY      cache/lifecycle semantics
                |
                v
       Provider batching supported?
           /              \
         Yes               No
         |                   |
         v                   v
   Configure provider     Choose another ID strategy/
   + JDBC instrumentation approach if needed
         |
         v
   Flush/clear in reasonable chunks
         |
         v
   Measure JDBC batch executions,
   rows committed, latency/locks/memory
         |
         v
   Correctness + performance verified
```

**The ultimate goal is not a pretty JDBC batch count, but writing data accurately, with strong performance, and recovering cleanly from failures.**

---

## 39. Summary

Two contract layers must be kept distinct.

**Layer 1 — Jakarta Persistence standard:**

- `persist()` places an entity into the managed lifecycle.
- Dirty checking tracks changes on managed state.
- `flush()` synchronizes pending changes.
- Transaction `commit()`/`rollback()` decides outcome.
- Mappings, relationships, cascades, and optimistic locking follow standard semantics.
- JPA **does not promise specific SQL counts, SQL execution order, or JDBC batch sizes**.

**Layer 2 — provider/JDBC/driver optimization:**

- Hibernate can use `hibernate.jdbc.batch_size`, `order_inserts`, and `order_updates`.
- Generated-key strategy, SQL shape, and flush windows affect statement grouping.
- JDBC `addBatch()`/`executeBatch()` is a separate API from `EntityManager` operations.
- JDBC drivers may apply protocol optimizations or SQL rewriting.
- Performance results must be measured on the target database and driver.

Most important principles:

1. **A transaction is not a batch**.
2. **A `flush` is not a `commit`**.
3. **`saveAll` does not guarantee JDBC batching**.
4. **`allocationSize` is not `batch_size`**.
5. **Hibernate `@BatchSize` primarily concerns batch fetching, not write batching**.
6. **SQL logs showing N `INSERT`s do not prove N network round trips**.
7. **`IDENTITY` can limit `INSERT` batching in Hibernate; `SEQUENCE` is often more favorable when suitable**.
8. **Chunked `flush/clear` controls memory, yet does not split a transaction when there is only one commit**.
9. **Optimistic locking, constraints, and cascades must stay correct whether batching is on or off**.
10. **Only instrumentation at the JDBC/driver/DB layer provides evidence of actual batching; never infer it from JPA API calls**.
11. **Retrying after a batch failure must use a fresh transaction/context and a clear idempotency policy**.
12. **Benchmarks must measure rows committed, throughput, latency, and resource usage together**.

**Write batching is an optimization choice of the provider and JDBC driver; JPA's guarantee lies in how entity state is managed and synchronized accurately with transactions. Understanding this boundary lets you optimize performance without accidentally turning Hibernate-specific behavior into a promise of the JPA standard.**
