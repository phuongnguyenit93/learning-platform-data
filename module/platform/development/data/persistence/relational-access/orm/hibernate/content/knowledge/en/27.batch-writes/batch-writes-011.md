# Choosing ORM, HQL Mutation, or JDBC Based on Performance Evidence

## 1. The most important decision in batch writes

In a Java application using Hibernate, a bulk writing task can be implemented in several ways:

1. **ORM entity lifecycle:** create or load entities, mutate Java state, let Hibernate generate INSERT/UPDATE/DELETE; optionally enable JDBC batching.
2. **HQL bulk mutation:** use an `update`, `delete`, or `insert ... select` statement affecting an entire set of entities matching a condition.
3. **Direct JDBC:** write SQL, bind parameters, and manage `PreparedStatement`/`executeBatch()` or leverage DBMS-specific bulk loading facilities.

No single approach is always fastest for every problem. An HQL UPDATE can vastly outperform an entity-mutation loop when setting the same status across 500,000 rows. Conversely, ORM can be the right choice when each entity needs callbacks, cascades, validation, or optimistic locking. JDBC can excel in massive ETL, yet requires the application to handle mappings, versioning, caches, errors, and business rules manually.

**Selection criteria combine correctness and measured evidence on real workloads**, not gut feelings that "ORM is slow" or "raw SQL is always fast".

## 2. Distinguish workload types before picking a tool

Knowing a task has 100,000 records is not enough information to decide.

| Workload | Example | Characteristics |
|---|---|---|
| Creating many new entities | Importing 100,000 customers from a file | Data originates in Java, each row carries distinct values |
| Updating/deleting by a shared condition | Locking accounts inactive before date X | Database identifies matching records via predicate |
| Transforming data between tables | Building a snapshot table from paid orders | Source and target live in the same database; set-based processing possible |
| Batch updating with external data | Writing 50,000 new prices from a partner API | Each row has a distinct key/value |
| Mutating aggregates with domain rules | Canceling orders and restoring inventory per order | Has invariants, lifecycles, events, and multiple associations |

For the second and third workloads, the database can usually operate on sets without shipping each entity to Java. For the first and fourth, ORM batching or JDBC batching are direct candidates. For the fifth, first establish correctness and transaction boundaries; SQL optimization comes afterward.

### 2.1. Questions you must answer

- Is the input data already in the database, or in memory/the application?
- Do all rows share the same update formula, or does each row carry its own values?
- Do you need constructors, setters, domain methods, callbacks, cascades, or orphan removal?
- Are there `@Version`, auditing, tenant filtering, soft deletes, or database triggers?
- Must the whole task be atomic, or are per-chunk commits acceptable?
- What are the row volume and per-row size?
- Is the goal throughput, latency, memory, stability, or reducing lock contention?

Only after establishing these factors can performance comparisons be meaningful.

## 3. Different data architectures across the three approaches

```text
                    BATCH WRITE REQUIREMENT
                              |
              +---------------+---------------+
              |               |               |
              v               v               v
           ORM              HQL DML         JDBC
       persist/merge/       update/        PreparedStatement
       dirty checking       delete/         addBatch()
              |             insert-select      |
              v               |               v
      Persistence Context     v          JDBC driver batch
      + entity lifecycle  Hibernate query      |
              |           translation          |
              v               |                |
      ORM-generated SQL       v                |
              |          Set-based SQL         |
              v               |                |
        JDBC batching         |                |
              +---------------+----------------+
                              |
                              v
                       Database engine
                              |
                       Index / constraint
                       lock / WAL / redo
```

Note: ORM batching **also uses JDBC** underneath. Comparing "ORM vs JDBC" here compares **having Hibernate manage the entity lifecycle** against **having the application control SQL/JDBC directly**, not implying ORM avoids JDBC.

## 4. Before measuring speed: lock down the semantics that must hold

A benchmark is only valid when all three approaches solve the **exact same business problem**.

Suppose entity:

```java
@Entity
@Table(name = "inventory_items")
public class InventoryItem {
    @Id
    private Long id;

    @Column(nullable = false)
    private int available;

    @Version
    private long version;

    protected InventoryItem() {}

    public void reserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        available -= quantity;
    }
}
```

With ORM:

```java
InventoryItem item = em.find(InventoryItem.class, itemId);
item.reserve(quantity);
// Hibernate dirty checking; checks @Version on flush.
```

With HQL:

```hql
update InventoryItem i
set i.available = i.available - :quantity,
    i.version = i.version + 1
where i.id = :id
  and i.version = :expectedVersion
  and i.available >= :quantity
```

With JDBC:

```sql
UPDATE inventory_items
SET available = available - ?,
    version = version + 1
WHERE id = ?
  AND version = ?
  AND available >= ?;
```

The three snippets are not automatically equivalent:

- ORM calls `reserve()` to validate quantity; HQL/JDBC must validate `quantity > 0` in application code or constraints.
- ORM manages version; HQL/JDBC must include version explicitly in the query when identical optimistic-locking semantics are needed.
- ORM can invoke lifecycle callbacks; HQL/JDBC bulk does not fire per-entity callbacks.
- If events/auditing/cascades exist, equivalent mechanisms must be added for HQL/JDBC.

**If an approach is faster only because it drops mandatory business rules, that is not a valid performance win.**

## 5. What is ORM batching?

With ORM, the application works with Java entities. Hibernate tracks the persistence context and generates SQL at flush time. JDBC batching groups multiple statements of the same shape into batches sent to the JDBC driver, reducing round trips.

```text
persist(entity 1) ─┐
persist(entity 2)  │
persist(entity 3)  ├── Hibernate action queue
...                │          |
persist(entity N) ─┘          v
                       flush / ordering
                              |
                              v
                     JDBC statement batches
                              |
                              v
                            Database
```

ORM batching does not turn `N` entities into a single set-based `UPDATE ... WHERE ...`. It still typically produces per-entity INSERT/UPDATE operations, yet groups similar JDBC commands for efficient transmission/execution.

### 5.1. Common Hibernate settings

Spring Boot example:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
spring.jpa.properties.hibernate.generate_statistics=true
```

Meaning:

| Configuration | Role |
|---|---|
| `hibernate.jdbc.batch_size` | Target number of JDBC statements per batch |
| `hibernate.order_inserts` | Orders inserts into groups to increase batching opportunities |
| `hibernate.order_updates` | Orders updates to increase batching opportunities, potentially reducing deadlocks in some workloads |
| `hibernate.generate_statistics` | Collects diagnostic statistics; carries overhead so enable selectively |

The value 50 is an **experimental starting point**, not the optimal setting for every system. Benchmark batch sizes such as 10, 25, 50, 100, or higher depending on DBMS, driver, statement size, locks, and memory.

Do not confuse `hibernate.jdbc.batch_size` with `@BatchSize` used for **fetching**; `@BatchSize` loads lazy entities/collections in batches, rather than setting the number of INSERT/UPDATE statements in a JDBC write batch.

### 5.2. Batches only form with sufficiently similar SQL

If a loop interleaves INSERTs across multiple tables or emits statements with differing SQL shapes, batch grouping fragments. `order_inserts` and `order_updates` usually help Hibernate group commands by entity/statement.

However, ordering adds sorting cost and can alter DML execution order. If business logic relies on ordering or complex FKs exist, verify outcomes and lock behavior.

## 6. ORM insert pattern with chunked flush/clear

Suppose importing Customer records from validated data:

```java
@Transactional
public void importCustomers(List<CustomerInput> inputs) {
    int batchSize = 50;

    for (int i = 0; i < inputs.size(); i++) {
        CustomerInput input = inputs.get(i);
        Customer customer = new Customer(
                input.externalId(), input.name());
        entityManager.persist(customer);

        if ((i + 1) % batchSize == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

This is a single transaction wrapping the whole method; `flush()` sends SQL to the database yet **does not commit** the transaction. `clear()` detaches managed instances, preventing unbounded persistence context growth.

Notes:

- Clear only when no further operations on managed instances in that chunk are needed.
- If entities have cascades/associations to objects held elsewhere, clear can detach them; design graphs and batch boundaries carefully.
- For very large imports, avoid holding the entire input list in RAM; stream inputs in chunks.
- If per-chunk commits are required, separate transaction boundaries in another service. Never confuse flush with commit.

### 6.1. Batching updates via managed entities

```java
@Transactional
public void deactivateByIds(List<Long> ids) {
    int chunkSize = 50;
    int changed = 0;

    for (Long id : ids) {
        Customer c = entityManager.find(Customer.class, id);
        if (c == null) {
            continue;
        }
        c.deactivate();
        changed++;

        if (changed % chunkSize == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

This pattern preserves domain methods and lifecycle, yet may issue one SELECT per ID before UPDATE. For large ID sets, loading entities one by one can be slow; measure read costs, association N+1s, and locking.

When business logic allows, you can query entities per chunk with `WHERE id IN :ids` to reduce SELECTs. However, queries with deep fetch graphs can also grow memory or generate heavy SQL.

## 7. Identifier generators strongly affect ORM batching

An easily overlooked point: how IDs are generated can dictate whether JDBC insert batching happens at all.

### 7.1. IDENTITY

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

With IDENTITY, Hibernate usually must execute INSERT early so the database returns the generated ID. This limits or disables standard ORM insert batching for that entity. Never assume setting `hibernate.jdbc.batch_size=50` automatically batches all IDENTITY INSERTs.

### 7.2. Pooled SEQUENCE

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "customer_seq")
@SequenceGenerator(
    name = "customer_seq",
    sequenceName = "customer_seq",
    allocationSize = 50)
private Long id;
```

A sequence generator with suitable pooled allocation reduces ID-fetching trips and lets Hibernate group INSERTs better. However, sequence configuration, allocation size, migrations, and optimizer strategy must align with the DBMS.

### 7.3. Assigned ID

If keys are generated safely in the application (e.g., UUID), Hibernate does not need to execute INSERT to learn the ID. Still, mappings/versions/drivers/dialects govern actual batching effectiveness.

Do not switch ID strategies solely to win a benchmark while violating schema compatibility, existing data, and uniqueness requirements.

## 8. ORM and optimistic locking during batch UPDATEs

Hibernate typically uses a `@Version` column to detect optimistic conflicts. Generated SQL looks like:

```sql
UPDATE inventory_items
SET available = ?, version = ?
WHERE id = ?
  AND version = ?;
```

In a JDBC batch, the driver may return per-statement update counts or the generic sentinel `SUCCESS_NO_INFO`. Hibernate inspects affected row counts to detect stale updates, though exact behavior depends on driver, Hibernate version, and configuration.

Some Hibernate versions have a setting related to batching versioned data. **Do not copy settings from old tutorials without checking your running Hibernate version**: setting names, defaults, and row-count checking behavior have evolved across releases.

If optimistic locking is required, benchmarks must keep version predicates and test real races; never drop version checks just so JDBC batching beats ORM.

## 9. What is HQL bulk mutation?

HQL bulk DML asks the database directly to locate and mutate a set of rows matching a predicate:

```hql
update Customer c
set c.active = false
where c.lastLoginAt < :cutoff
  and c.active = true
```

Executing in Hibernate 6:

```java
@Transactional
public int deactivateInactiveCustomers(Instant cutoff) {
    entityManager.flush();

    int affected = entityManager.unwrap(Session.class)
        .createMutationQuery("""
            update Customer c
            set c.active = false
            where c.lastLoginAt < :cutoff
              and c.active = true
            """)
        .setParameter("cutoff", cutoff)
        .executeUpdate();

    entityManager.clear();
    return affected;
}
```

This HQL is translated by Hibernate into matching SQL. If the entity uses inheritance or secondary tables, Hibernate may emit multiple SQL statements or use different mutation strategies; never assume one HQL equals one SQL statement across all mappings.

For hundreds of thousands of records matching a single predicate, bulk HQL drastically reduces round trips and avoids hydrating individual entities. However, it also **bypasses the per-entity lifecycle**.

## 10. HQL DELETE and INSERT ... SELECT

### 10.1. Bulk delete

```hql
delete from TemporaryToken t
where t.expiresAt < :now
```

```java
int deleted = session.createMutationQuery("""
    delete from TemporaryToken t
    where t.expiresAt < :now
    """)
    .setParameter("now", now)
    .executeUpdate();
```

No `remove()` calls occur per token. If deletion requires JPA cascades, `@PreRemove`, orphan removal, or per-entity domain events, this approach may be unsuitable.

### 10.2. Insert-select

When source and target are in the same database:

```hql
insert into OrderArchive (id, orderNumber, total)
select o.id, o.orderNumber, o.total
from Order o
where o.completedAt < :cutoff
```

Insert-select avoids pulling hundreds of thousands of rows from DB to Java and back again. This is an HQL extension, not portable JPQL INSERT.

Identifier strategies, type compatibility, non-polymorphic inserts, and target property mappings must be checked. The query does not cascade persist across an object graph.

## 11. HQL bulk is not synonymous with the ORM lifecycle

Comparison:

| Requirement | Entity-by-entity ORM | HQL bulk mutation |
|---|---|---|
| Dirty checking | Yes | No |
| Domain methods | Yes if called by code | No |
| Per-entity `@PreUpdate`/`@PreRemove` | Per lifecycle | Not invoked per entity |
| Per-entity Bean Validation | Per config | Not run per entity |
| JPA cascades, orphan removal | Per mapping | Not executed as object graph |
| Optimistic locking via `@Version` | Per dirty checking | Not applied automatically by default like managed entities |
| Hibernate persistence context | Managed state tracked | Managed state may become stale |
| Database constraints/triggers | Still run | Still run |
| Data volume through JVM | Can be large | Usually small when predicate runs in DB |

**Performance evidence must always come alongside a checklist of preserved business capabilities.**

### 11.1. Versioning with HQL bulk

Default bulk update example:

```hql
update Product p
set p.price = p.price * :factor
where p.category.id = :categoryId
```

Do not assume `@Version` increments automatically like a managed update. Hibernate has an extension:

```hql
update versioned Product p
set p.price = p.price * :factor
where p.category.id = :categoryId
```

or use explicit version predicates/increments per mapping if compare-and-set is needed. `update versioned` is HQL-specific and has restrictions with certain custom version types; test on your exact version.

## 12. Persistence context and caches after HQL/JDBC mutations

Example:

```java
Product p = em.find(Product.class, 42L);

em.createQuery("""
    update Product p2
    set p2.active = false
    where p2.id = :id
    """)
    .setParameter("id", 42L)
    .executeUpdate();

// p may still hold active=true.
```

Bulk HQL and native JDBC mutate the database without directly mutating existing managed objects. If subsequent code reads stale state, it can make wrong business decisions or overwrite fresh state on the next flush.

Common workflow:

1. `flush()` pending changes before bulk mutations when needed.
2. Execute the mutation inside the transaction.
3. `clear()` the persistence context if impacts are broad, or `refresh()` specific entities needed afterward.
4. Check second-level/query cache synchronization when using native JDBC or queries outside Hibernate.

`clear()` detaches **all** managed entities, not just updated ones. It can discard unflushed changes; never call it carelessly mid-transaction across mixed domain operations.

With native SQL via Hibernate, you can declare synchronized entity/query spaces; with raw JDBC over Hibernate's connection, the application must explicitly handle cache invalidation and persistence context state.

## 13. Direct JDBC batching

When each row has distinct values from an external source, JDBC batching is a strong candidate. Example:

```java
record PriceChange(long productId, BigDecimal newPrice) {}
```

Using a Hibernate Session inside a managed transaction:

```java
@Transactional
public void updatePrices(List<PriceChange> changes) {
    Session session = entityManager.unwrap(Session.class);
    session.flush();

    session.doWork(connection -> {
        String sql = """
            UPDATE products
            SET price = ?
            WHERE id = ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            int pending = 0;

            for (PriceChange change : changes) {
                ps.setBigDecimal(1, change.newPrice());
                ps.setLong(2, change.productId());
                ps.addBatch();

                if (++pending == 100) {
                    ps.executeBatch();
                    ps.clearBatch();
                    pending = 0;
                }
            }

            if (pending > 0) {
                ps.executeBatch();
                ps.clearBatch();
            }
        }
    });

    session.clear();
}
```

Here Hibernate supplies the JDBC connection via `Session.doWork()`, while SQL, binding, and batching are controlled by the application. Spring manages the transaction; **never call `connection.commit()` or change `autoCommit` inside `doWork()`** as it breaks the container's transaction boundaries.

The example assumes data is validated, product IDs are unique, and the task needs no JPA lifecycle callbacks. If versioning/auditing is required, this SQL is incomplete: add matching predicates/updates.

### 13.1. JDBC batch differs from set-based UPDATE

JDBC batch:

```text
UPDATE products SET price = 10 WHERE id = 1
UPDATE products SET price = 20 WHERE id = 2
UPDATE products SET price = 30 WHERE id = 3
...
```

Statements with the same shape are grouped into a batch. The DBMS still processes individual conditions/values, even if the driver optimizes protocol transmission or rewrites where supported.

HQL set-based UPDATE:

```hql
update Product p
set p.active = false
where p.discontinued = true
```

One predicate selects the entire target set; it is not a JDBC batch of N separate statements. Hence, comparing the two must verify whether they share the same inputs and semantics.

## 14. JDBC batching and `executeBatch()` results

JDBC `executeBatch()` returns an array of update counts:

```java
int[] counts = ps.executeBatch();
```

Per JDBC, elements can be:

- Non-negative integer: row count for that command.
- `Statement.SUCCESS_NO_INFO` (−2): command succeeded, yet the driver provides no specific row count.
- `Statement.EXECUTE_FAILED` (−3): command failed when the driver continues executing the batch after an error.

On failure, the driver may throw `BatchUpdateException`; `getUpdateCounts()` reports partial execution results per driver behavior. Never assume a batch is atomic outside a transaction. Inside a transaction, errors should roll back the unit of work per policy.

### 14.1. Do not rely on affected counts when the driver returns SUCCESS_NO_INFO

For compare-and-set logic, an application may need to distinguish "updated exactly one row" from "no match due to version conflict". If the driver reports `SUCCESS_NO_INFO`, you cannot confirm per-row outcomes from the count array.

When business semantics require per-item outcomes:

- Check whether the driver supports accurate per-statement counts under batching.
- Use individual UPDATE statements or result-returning APIs for operations requiring checks.
- Use a staging table + set-based UPDATE + result table to reconcile succeeded/failed IDs at scale.
- Never treat `SUCCESS_NO_INFO` as strictly one updated row.

### 14.2. Partial failure

If a batch has 100 SQL statements and the 37th fails:

- The driver may stop or continue depending on DBMS/driver.
- Some commands may have executed prior to the error.
- The transaction still determines overall commit/rollback.
- If committing per chunk, earlier chunks may have committed.

For retryable imports, define deduplication keys, unique constraints, and idempotency. Rerunning an entire batch without duplicate protection can create duplicate data.

## 15. Direct JDBC and optimistic locking

ORM updates with `@Version` generate SQL containing a version predicate. Moving to JDBC requires the application to express those semantics explicitly:

```sql
UPDATE products
SET price = ?,
    version = version + 1
WHERE id = ?
  AND version = ?;
```

Java:

```java
record VersionedPriceChange(
    long productId,
    long expectedVersion,
    BigDecimal newPrice) {}
```

When affected row count is 0, either the ID does not exist or the version changed. For a single product update, handling is simple. For tens of thousands of rows, design around balancing batch throughput and per-record error reporting.

**Never drop version checks just to make JDBC batching look faster than ORM batching** if optimistic locking is a mandatory system invariant.

## 16. JDBC is more than just `executeBatch()`

In ETL or massive imports, databases may offer:

- Bulk load protocols/commands like PostgreSQL `COPY`.
- SQL Server bulk copy or table-valued parameters.
- Database-specific array binding.
- Temporary/staging tables followed by set-based UPDATE/INSERT.
- Upsert/MERGE when the DBMS and version support suitable semantics.

These techniques can outperform both ORM batching and traditional `PreparedStatement.executeBatch()`. In return, they reduce portability and alter transaction, error-reporting, locking, and constraint behaviors.

Example data flow:

```text
CSV / partner data
      |
      v
Validate / normalize rows
      |
      v
COPY / bulk load into staging table
      |
      v
SQL validate duplicates + constraints
      |
      v
Set-based UPDATE / INSERT into target
      |
      v
Publish audit summary + commit
```

For massive datasets, a staging strategy can beat sending thousands of individual updates over JDBC. Benchmark on the real DBMS instead of treating the original three choices as the final ceiling.

## 17. Quick tool comparison

| Criterion | ORM + JDBC batching | HQL mutation | Direct/batch JDBC |
|---|---|---|---|
| Data source | Java entities | Usually already in DB via predicate | Java/external, explicit SQL |
| Unit of operation | Entity lifecycle | Set of entities by query | Statement/row or DB-specific bulk |
| Callbacks and cascades | Yes per mapping | Not per entity | Not per entity |
| Dirty checking | Yes | No | No |
| Optimistic locking | Managed by ORM | Must design explicitly | Must write explicit SQL |
| Persistence context | Integrated naturally | Can go stale after mutation | Can go stale if mixed with ORM |
| Query portability | Usually good via Dialect | Fairly good HQL, versioned extensions vary | Dependent on SQL/DBMS |
| Round trips | Reduced by batching | Very low for set-based operations | Reduced by batching/driver |
| Memory | Must control PC | Usually low | Usually low if streaming input |
| Multi-table mappings | Hibernate handles lifecycle | May need multi-table strategy | Application handles manually |
| SQL shape control | Moderate | Clear in HQL | Highest |
| Business rule maintenance | Convenient | Must express in query/DB | Higher manual responsibility |

There is no fixed "fastest" column because results depend on the workload.

## 18. A cost model to visualize

Suppose processing `N` rows with `B` statements per batch. A very rough model:

```text
ORM entity loop:
  total time ≈ reading entities
             + object creation/management
             + dirty checking/flush
             + dispatching JDBC batches
             + SQL execution/lock/index cost

HQL set-based:
  total time ≈ query preparation
             + scanning/seeking rows matching predicate
             + SQL update/lock/index cost

JDBC batch:
  total time ≈ parameter binding
             + dispatching ~ceil(N/B) batches
             + executing N DML operations
             + index/lock/log
```

This model is **not a precise latency prediction formula**. Drivers may rewrite batches, networks vary, and DBMS optimizers transform SQL. It simply highlights the cost components worth measuring.

Common observations:

- ORM is dominated by SELECTs/managed memory when entities must be loaded before updating.
- Set-based HQL is dominated by scans, index updates, row locks, and transaction logs when changing massive row sets.
- JDBC batching is dominated by binding, round trips, and DBMS per-statement processing.
- In long transactions, lock contention and log flushes can dwarf all Java execution time.

## 19. What performance evidence should you measure?

Never rely on a single "how many seconds did it take" number. Useful metrics:

| Metric | Meaning |
|---|---|
| Total completion time | End-to-end duration of the workload |
| Throughput (rows/s) | Rows completed per second |
| p50/p95/p99 latency | Operation or chunk latency, vital in online systems |
| JDBC round trips | Network/driver cost |
| SQL statements/batches | Confirms batching actually occurs |
| Peak heap/GC pauses | Cost of managed entities and mapping |
| Application CPU | Java mapping/validation cost |
| Database CPU | SQL execution/optimizer cost |
| Lock waits/deadlocks | Impact on concurrent transactions |
| WAL/redo/binlog volume | Write amplification, replication |
| Rows scanned/modified | Index/predicate efficiency |
| Error/retry rate | Stability under load |
| Constraint/audit correctness | Are all business semantics preserved? |

An option with higher throughput that holds row locks too long can degrade p95 latency for other requests. When optimizing batch jobs, consider **system-wide impact**.

## 20. Conditions for a fair benchmark

Experiments must keep identical:

1. DBMS, major version, JDBC driver, and Hibernate version.
2. Schema, indexes, constraints, triggers, and data distribution.
3. Input dataset and exact number of affected rows.
4. Transaction semantics: single transaction or per-chunk commits.
5. Versioning, validation, auditing, tenancy, and cascade requirements.
6. Pool/network topology (local vs remote can flip rankings).
7. Timing boundaries: from before reading input to after commit, or split stages clearly.
8. Warm-up, database cache state, and concurrent load environment.

If ORM runs over the network to the DB while JDBC runs locally on the DB host, results do not prove ORM is inherently slower. If HQL drops all events/auditing that ORM writes completely, results are not directly comparable.

### 20.1. Small-dataset benchmarks often mislead

A 100-row run can be dominated by startup, class loading, JIT warm-up, connection acquisition, or logging. At millions of rows, index maintenance and transaction logs dominate instead.

Therefore test across multiple scales:

- Small set representing an API request.
- Medium set representing an import chunk.
- Large set matching production batch jobs.
- Datasets with realistic skew/duplicates/nulls/constraints.

Re-measure after changing batch size, generators, indexes, or driver settings.

## 21. Designing a repeatable experiment

Suppose needing to update the status of a set of Products.

**Step 1 — Define identical outcomes:** only discontinued Products get `active=false`; versioning/auditing follow one consistent policy.

**Step 2 — Prepare fixture:** create a sufficiently large table with realistic indexes/constraints and realistic `discontinued` distribution.

**Step 3 — Reset data:** before each run, restore the database to an equivalent state; avoid later runs affecting fewer rows than earlier ones.

**Step 4 — Warm-up:** run enough iterations so JVM/JIT, connection pool, and caches stabilize; exclude warm-up timings from primary results.

**Step 5 — Run multiple iterations:** vary execution order of approaches to reduce cache and load bias. Record distributions rather than picking only the single fastest run.

**Step 6 — Collect metrics:** rows/s, total elapsed, SQL statement count, round trips, app CPU/heap, DB CPU/IO, lock waits, error counts.

**Step 7 — Compare semantics:** validate after every run that row counts and values are right, with version/callbacks/audits meeting requirements.

**Step 8 — Document environment:** DBMS, schema migrations, Hibernate/JDBC versions, batch size, dataset size, commit policy.

### 21.1. Results recording table (template, no fake numbers)

| Approach | Rows | Total elapsed | Rows/s | SQL/batches | Heap peak | Lock wait | Semantics intact? |
|---|---:|---:|---:|---|---|---|---|
| ORM + batch size 25 | Measure | Measure | Measure | Measure | Measure | Measure | Verify |
| ORM + batch size 50 | Measure | Measure | Measure | Measure | Measure | Measure | Verify |
| HQL update | Measure | Measure | Measure | Measure | Measure | Measure | Verify |
| JDBC batch size 100 | Measure | Measure | Measure | Measure | Measure | Measure | Verify |

Never fill in "illustrative" numbers and treat them as technical conclusions. Decisions must rest on measurements from your actual application.

## 22. Measuring the right time boundaries

Benchmark example:

```java
long start = System.nanoTime();

int affected = performBatchOperation();

long elapsedNanos = System.nanoTime() - start;
double seconds = elapsedNanos / 1_000_000_000.0;
double rowsPerSecond = affected / seconds;
```

This snippet is only a rough measurement. If `performBatchOperation()` returns before commit, the measurement misses commit/log-flush cost. If one approach pre-builds input before the timer while another reads input inside the timer, the comparison is unfair.

Decide explicitly on:

- **End-to-end time:** from input acquisition through commit.
- **Database write time:** from starting SQL dispatch through commit.
- **Per-chunk time:** helps spot outliers and p95.

For rigorous benchmarks, separate dataset setup and measure repeatedly using consistent tooling/metrics. JMH suits Java microbenchmarks, yet JDBC/database performance depends on I/O, concurrency, and DB state and cannot be deduced from a microbenchmark method alone.

## 23. Enabling Hibernate statistics to confirm batching

Hibernate statistics help observe session/query/JDBC activity when enabled:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

In Java:

```java
Statistics statistics = sessionFactory.getStatistics();
statistics.clear();

// Execute benchmark workload.

long entityInsertCount = statistics.getEntityInsertCount();
long entityUpdateCount = statistics.getEntityUpdateCount();
long entityDeleteCount = statistics.getEntityDeleteCount();
```

Entity-count metrics are useful for the ORM lifecycle; bulk HQL/JDBC may not increment entity counters with the same semantics. Thus, do not use `entityUpdateCount` as the affected row count of bulk HQL.

To confirm JDBC batching actually happens, combine SQL/driver logs, session metrics, JDBC instrumentation, or a datasource proxy in your test environment. Some Hibernate metrics vary by version; inspect your project's actual statistics API.

### 23.1. Do not treat log line count as round-trip count

A logger may print SQL once per bind or once per statement template while the JDBC driver batches executions. Therefore:

- Distinguish SQL statement count from JDBC `executeBatch` calls.
- Check driver rewrite behavior when enabled.
- Measure network round trips or database metrics if round-trip reduction is the goal.
- Avoid heavy bind-parameter logging during benchmarks because logging itself adds substantial overhead.

## 24. DB metrics determine the final outcome

When inserting/updating many rows, the DBMS must maintain indexes, FKs, triggers, WAL/redo/binlog, and locks. Past a threshold, Java/JDBC optimizations may yield little throughput gain.

Example:

```text
Application CPU:  15%
Database CPU:     90%
Disk/WAL:         near saturation
Lock wait:        climbing
```

In this situation, raising batch size from 50 to 500 probably will not help. It can hold locks longer, swell transaction logs, and slow down online requests.

Conversely, if the database is nearly idle while the app allocates millions of managed objects and GCs constantly, switching to set-based HQL/JDBC streaming can bring major gains.

**Optimize the measured bottleneck**, not based on bias against a technology layer.

## 25. Transaction size and chunking

A batch size of 50 does not mean each batch is a transaction.

```text
Transaction
   |
   +-- batch 1 (50 statements)
   +-- batch 2 (50 statements)
   +-- batch 3 (50 statements)
   +-- ...
   |
 COMMIT once
```

If the whole import must be atomic, one large transaction may be necessary, though it holds resources and locks longer. If partial progress is acceptable, split into multiple transactions:

```text
Chunk 1 -> transaction -> commit
Chunk 2 -> transaction -> commit
Chunk 3 -> transaction -> commit
...
```

Chunking changes semantics:

- If chunk 3 fails, chunks 1 and 2 are already committed.
- Retries must be idempotent.
- Checkpoints/progress markers may be needed.
- Source data may change between chunks.
- For predicate-based updates, new matching rows may appear and old ones may stop matching.

Hence, transaction/chunking decisions must precede timing comparisons; never benchmark an atomic approach against a per-chunk commit approach and declare the second faster without noting the semantic difference.

## 26. Spring example: separate transaction per chunk

A clean pattern is a coordinator service calling another transactional service:

```java
@Service
public class ImportCoordinator {
    private final ImportChunkService chunks;

    public ImportCoordinator(ImportChunkService chunks) {
        this.chunks = chunks;
    }

    public void runImport(Iterator<CustomerInput> source) {
        while (source.hasNext()) {
            List<CustomerInput> chunk = nextChunk(source, 500);
            chunks.saveChunk(chunk);
        }
    }
}

@Service
public class ImportChunkService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void saveChunk(List<CustomerInput> inputs) {
        for (CustomerInput input : inputs) {
            em.persist(new Customer(
                input.externalId(), input.name()));
        }
        em.flush();
        em.clear();
    }
}
```

The example assumes a `nextChunk()` helper exists. Calling another service through the Spring proxy ensures transaction advice activates; self-invoking a `@Transactional` method in the same object can bypass the proxy, resulting in unexpected transaction boundaries.

If the entire task must be atomic, do not use this per-chunk commit model. If partial progress is acceptable, ensure retries/idempotency and per-chunk failure reporting.

## 27. Deadlocks and lock contention

A bulk UPDATE touching many rows can hold locks for a long time; a JDBC batch loop updating IDs in conflicting orders across two transactions can also cause deadlocks.

Example:

```text
Transaction A                Transaction B
-------------                -------------
UPDATE row 10                UPDATE row 20
UPDATE row 20 (wait)         UPDATE row 10 (wait)
           \                  /
            \--- deadlock ---/
```

Mitigations:

- Whenever possible, update IDs in a consistent order.
- Keep transactions as short as atomicity requirements allow.
- Use good indexes to prevent unintended table scans/locks.
- Design bounded retries with backoff for deadlock/serialization failures.
- Never keep transactions open during external network/API calls.

`hibernate.order_updates` can help Hibernate order updates to improve batching and occasionally reduce deadlocks, yet does not guarantee zero deadlocks. With set-based HQL, locking order follows the DBMS execution plan; observe it on the real DB.

## 28. When is ORM batching a good choice?

Choose ORM when:

- Each entity enforces invariants via domain methods.
- Entity callbacks, validation, auditing, or ORM cascades are needed.
- Multiple associations must be maintained in the object graph.
- `@Version` is used and ORM-managed optimistic locking is required.
- Volume is moderate or cleanly split into chunks.
- Measured speed differences are not worth sacrificing maintainability.

Example: importing orders with lines, calculating totals, and checking promotions:

```java
Order order = Order.create(customer, items);
order.applyPromotion(promotion);
entityManager.persist(order);
```

When aggregates have complex rules, the entity lifecycle can be the right choice even with higher statement counts. Optimize query fetch plans, JDBC batching, ID generators, and chunk sizes before abandoning ORM.

## 29. When is HQL mutation a good choice?

Choose bulk HQL when:

- All rows satisfy the same predicate and use the same update formula.
- Per-entity callbacks/cascades/domain methods are unnecessary.
- Data selecting the target rows already resides in the database.
- You want to stay aligned with entity mappings better than raw native SQL.
- Version/cache/PC staleness can be handled explicitly.

Example:

```hql
update versioned Subscription s
set s.status = :expired
where s.status = :active
  and s.validUntil < :now
```

If `@Version` uses a supported type, `update versioned` expresses the version increment requirement. If events per Subscription are needed, design another mechanism; the HQL statement does not publish events itself.

HQL mutations also work well for `delete` on expired temporary records or `insert ... select` for building snapshots within the same DB. Never treat it as an "automatic drop-in replacement for every `entityManager.remove()`".

## 30. When is JDBC batching a good choice?

Choose JDBC when:

- External data sources supply distinct values for each row.
- SQL shapes are stable and domain rules are simple.
- ORM introduces measured overhead in heap, GC, SELECTs, or ineffective JDBC batching.
- Driver APIs like `executeBatch()` or bulk loading are needed.
- You are prepared to manage transactions, versioning, auditing, caching, and error reporting explicitly.

For example, importing partner prices can use JDBC batching after record validation. If needing PostgreSQL COPY to load 10 million rows, that is a DBMS-specific approach to benchmark alongside a staging strategy.

If transactions require Java side effects per entity, dropping down to raw JDBC can create severe technical debt despite high throughput.

## 31. Do not confuse Hibernate StatelessSession with regular Session

Hibernate provides `StatelessSession` for certain workloads processing many records without needing the persistence context/dirty checking of regular Session. It has different semantics from standard entity lifecycles, and APIs can vary across Hibernate versions.

`StatelessSession` can be a middle-ground candidate to evaluate when:

- Mapping data via Hibernate entity metadata is useful.
- Maintaining a large first-level cache is undesirable.
- Different lifecycle semantics from Session are acceptable.

However, it is **not automatically equivalent** to regular ORM Session for cascades, dirty checking, or events. If included in a benchmark, treat it as a fourth option with its own semantics and consult the guide for your specific Hibernate version.

## 32. N+1, SELECT-before-UPDATE, and fetch configuration

A common benchmark pitfall is ORM loading entities one by one:

```java
for (Long id : ids) {
    Product p = em.find(Product.class, id);
    p.changePrice(...);
}
```

If full entity data is needed for validation, the SELECT is real required work. If only flipping a single flag, loading each Product is needless overhead where HQL has a clear edge.

If the ORM also touches lazy associations inside domain methods:

```java
order.cancel();
// cancel() may iterate over lines/payments for business logic.
```

N+1 queries can dominate total time. Fix fetch plans, batch fetching, or chunked queries to cut read overhead before evaluating write batching.

Never equate `@BatchSize` for lazy fetching with JDBC write batch size; the two optimizations serve different stages.

## 33. Check schema and indexes before switching APIs

A slow HQL UPDATE might simply lack an index for its predicate:

```hql
update Customer c
set c.active = false
where c.lastLoginAt < :cutoff
  and c.active = true
```

The generated SQL might full-scan the table. With hundreds of millions of Customers where only a small fraction match, a proper index can matter far more than switching from HQL to JDBC.

Conversely, if a query updates most of the table, index maintenance can actually weigh down the workload; more indexes are not always better.

When analyzing the DBMS:

- Run EXPLAIN/execution plans on equivalent SELECT predicates and mutations using safe tools.
- Inspect rows scanned vs rows modified.
- Check lock waits, index page splits, and WAL/redo volume.
- Inspect DB triggers/FKs and cascading.
- Monitor replication lag.

With `EXPLAIN ANALYZE` on mutations, remember many DBMSs actually execute the statement to measure; run it only in controlled environments/transactions.

## 34. Benchmark with realistic data, not uniform dummy rows

Production workloads can exhibit:

- Skewed distributions: a few huge tenants, many tiny ones.
- Rows with many associations/collections.
- Large text/JSON or LOB columns.
- Varying table constraints and triggers.
- Many duplicate/existing keys during imports.
- Contention with live online transactions.

A benchmark using 10,000 identical rows rarely reveals real hotspots, lock contention, or cache misses.

Collect representative data that has been anonymized/synthesized to match production distributions. Never move sensitive production personal data into unauthorized test environments.

## 35. Impact of batch size on memory and drivers

Increasing batch size usually reduces `executeBatch()` calls, with limits:

```text
Small batch size:
  + fewer statements/parameters buffered in memory
  - more executeBatch calls and round trips

Large batch size:
  + can reduce round trips
  - larger driver buffers
  - statement/packet/parameter limits
  - longer-held transactions and locks
```

Do not pick the maximum batch size by intuition. A DBMS/driver may rewrite multi-row INSERTs yet not rewrite UPDATEs the same way. One driver may pipeline well while another hits parameter or packet caps.

Benchmark batch size under realistic network latency. Localhost benchmarks can underestimate the value of reducing round trips.

## 36. SQL and data safety when using JDBC/HQL

HQL mutation:

```java
session.createMutationQuery("""
    update Product p set p.price = :price
    where p.id = :id
    """)
    .setParameter("price", price)
    .setParameter("id", id)
    .executeUpdate();
```

JDBC:

```java
PreparedStatement ps = connection.prepareStatement(
    "UPDATE products SET price = ? WHERE id = ?");
ps.setBigDecimal(1, price);
ps.setLong(2, id);
```

Both bind values safely. Never concatenate raw inputs into SQL/HQL.

If dynamic table/column/ORDER BY clauses are needed in JDBC, use server-side whitelists of fixed identifiers/fragments; placeholders cannot represent table or column names. For multi-tenancy, tenant filters must originate from a trusted context or verified database row-level security.

Security is not independent of performance; a benchmark that skips tenant filtering to run faster is not measuring the same business operation.

## 37. Tool-selection scenarios

### 37.1. Clearing expired tokens

```hql
delete from AccessToken t
where t.expiresAt < :now
```

If tokens do not need `@PreRemove`, cascades, or per-row auditing, HQL bulk delete is a natural fit. The database needs appropriate indexes and a transaction/lock policy; for huge tables, consider chunking by key/time.

### 37.2. Importing orders with aggregate logic

If each Order has lines, discounts, callbacks, and business invariants, ORM batching usually preserves semantics better. Optimize ID generators, `order_inserts`, batch size, flush/clear, and prefetch required associations.

### 37.3. Syncing prices from a partner

If each Product receives its own price without needing entity lifecycles, JDBC batching is a strong candidate. If compare-and-set is needed, SQL must include a version predicate; if per-row failure reporting is needed, check driver update counts or use a staging table.

### 37.4. Copying data into a snapshot table

HQL `insert ... select` or native `INSERT ... SELECT` can run almost entirely inside the DB. Pulling every row into Java just to persist identical snapshot records adds needless network/memory overhead.

### 37.5. Restoring inventory on order cancellation

If logic spans Order, Payment, Reservation, Inventory, and outbox events, never replace it with a single JDBC UPDATE just for speed. Design a transaction upholding invariants and idempotency. Only after proving correctness should you choose ORM or set-based DML for each appropriate step.

## 38. Decision matrix by requirement

| Primary requirement | Initial recommendation | What else to measure |
|---|---|---|
| Updating same value across broad predicate | HQL bulk UPDATE | DB scan/locks, version, cache |
| Deleting row sets without callbacks | HQL bulk DELETE | FK, triggers, locks, chunking |
| Copying data internally within DB | HQL/native INSERT SELECT | ID mapping, constraints |
| Many entities with callbacks/cascades | ORM batching | Batch formation, PC memory |
| Many external rows, distinct values per row | JDBC batch or ORM batch | Version/audit, throughput |
| Massive loading via staging | JDBC bulk load/vendor-specific | Portability, dedup, transactions |
| DBMS-specific SQL | JDBC/native SQL | Query plan, migration, tests |
| Maximum portability via entity model | ORM or HQL | Dialect-specific limits |
| Accurate per-row error reporting | ORM or JDBC with result strategy | Driver update counts |
| Zero missed events/domain rules | ORM or dedicated workflow | End-to-end correctness |

This matrix is an **initial hypothesis for designing benchmarks**, not a final verdict.

## 39. Empirical checklist for making a decision

**Correctness**

- Do all three approaches update the exact same rows and fields?
- Are versioning, auditing, callbacks, cascades, constraints, and tenant isolation preserved?
- Are transaction atomicity, retries, and idempotency equivalent?

**Configuration**

- Are Hibernate batch size, insert/update ordering, and ID generator properly aligned?
- For JDBC, are driver batching/rewrite settings enabled and verified?
- For HQL, does generated SQL emit one or multiple statements given the mapping?

**Measurement**

- Have end-to-end duration through commit, rows/s, p95, and heap/GC been measured?
- Have DB CPU/IO, locks, WAL/redo, and index plans been measured?
- Were multiple runs repeated on the same dataset/DBMS/version?

**Operations**

- If a chunk fails mid-way, can it retry safely?
- If caches hold stale state, are clear/refresh/invalidation handled properly?
- If DB contention rises, are throttling/stop thresholds in place?
- Is there enough observability to locate bottlenecks when production diverges from benchmarks?

## 40. Tool-selection flowchart

```text
             Need to write many records
                      |
                      v
       Need per-entity lifecycle/domain logic?
               /                 \
             YES                  NO
              |                   |
              v                   v
         ORM batching      Is write data already in DB?
                                   /      \
                                 YES       NO
                                  |        |
                                  v        v
                         Same predicate?  Distinct values
                            /     \        per row?
                          YES      NO         |
                          |         |         v
                          v         v    JDBC batch or
                      HQL bulk    HQL/native  ORM batch
                      UPDATE/     set-based   (benchmark both)
                      DELETE      strategy
                          \         |         /
                           \        |        /
                            v       v       v
                         Benchmark with identical semantics
                           + target DBMS + metrics
                                     |
                                     v
                         Choose option meeting correctness
                         and SLOs at lowest operational cost
```

## 41. Summary

ORM batching, HQL bulk mutations, and JDBC batching solve different kinds of batch writing:

- **ORM batching** fits when entity lifecycles, domain methods, cascades, validation, and optimistic locking are required. Configure batch size, ordering, generators, and flush/clear to manage JDBC batching and memory.
- **HQL mutations** fit when a single predicate/formula updates or deletes a set of entities, or when both source and target reside in the DB. They bypass per-entity lifecycles and can leave the persistence context stale; handle versioning and caching explicitly.
- **JDBC direct/batch** fits when each row carries external per-row input, ORM overhead must be minimized, or bulk loading/staging is used. The application takes direct responsibility for SQL, mapping, versioning, transactions, error counts, auditing, and portability.

Never pick an approach based on hypothetical benchmarks or an article claiming "X times faster". Use the **same workload, same DBMS, same transactions, and same semantics**, measuring end-to-end duration, throughput, heap/GC, JDBC round trips, and database impact. Weigh empirical data alongside maintainability, operational risk, and business requirements.

**Core conclusion: the best approach is the one that fully satisfies correctness first and then proves its performance advantage in the real deployment environment.**
