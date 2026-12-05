# Impact of ID generation strategies on batch inserts

A job importing several hundred thousand records can use the same entity and repository as everyday APIs yet exhibit very different performance characteristics. Beyond validation, indexes, and transactions, the moment the primary key is obtained determines whether Hibernate can hold multiple INSERTs to send as a JDBC batch or must execute early INSERTs per entity.

Therefore, adding `hibernate.jdbc.batch_size` is not enough to assert that an import is batching effectively. You need to cross-check the ID generation strategy, how Spring Data JPA detects new entities, the flush schedule, and transaction boundaries.

This lesson uses Hibernate ORM 6.x as the illustrative provider and Jakarta Persistence annotations. Statements about Hibernate batching are not claims that every ORM, driver, or SQL import tool shares the same limitations.

## 1. Distinguish the meanings of "batch"

| Concept | What is grouped or bounded | Does not guarantee by itself |
|---|---|---|
| Input data batch | A group of rows from a file/API | That JDBC batching is used |
| `saveAll` | A repository call accepting multiple entities | A multi-row INSERT or single SQL transmission |
| JDBC batch | Multiple executions of the same PreparedStatement shape | That the transaction committed |
| Sequence allocation | A range of IDs allocated by the provider for gradual use | That INSERTs are grouped at that exact size |
| Flush window | Number of entities before synchronizing/clearing context | A commit boundary |
| Transaction chunk | Group of work committed/rolled back together | That all chunks of the whole file are atomic together |

Example of a design that might be used:

```text
allocationSize của sequence: 50
JDBC batch size:              50
flush/clear sau:             100 entity
mỗi transaction chunk:     1.000 dòng
```

These four numbers can match or differ depending on goals. Do not refer to all of them collectively as "batch size" and change one number expecting the entire pipeline to synchronize automatically.

## 2. Why does the timing of knowing the ID matter?

A new entity being written typically passes through:

```text
Tạo entity
  → xác định/lấy ID
  → đưa thao tác INSERT vào lịch thực thi
  → flush và thực thi SQL
  → commit transaction
```

If the provider has the ID before INSERT, it can prepare multiple entities of the same type and group compatible statements. If it must INSERT to obtain the ID, the execution schedule of that operation is tied to retrieving the generated key.

Knowing the ID does not mean the row already exists in the database or that the transaction committed. With sequences or UUIDs, the ID can appear earlier than the INSERT. Conversely, an issued ID may never become a committed row if the transaction rolls back.

Keys also serve parent-child linking, identity maps, and entity tracking in the persistence context. Hence generator choice affects the entire import structure, not just one statement fetching the next number.

## 3. IDENTITY: requires INSERT to receive the key

Common mapping:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

The database generates the key upon INSERT. In Hibernate's regular entity persist path, the identity generator prevents Hibernate from using JDBC insert batching for the corresponding entity inserts. Enabling batch size does not remove that limitation. [Hibernate ORM: batching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#batch)

Consequences for importing:

- Each entity insert may need to execute early to receive the generated key.
- The cost of many round-trips/executions can stand out when latency to the database is high.
- Associations needing a parent key can tie object-creation flow more tightly to the parent INSERT.
- Using `saveAll` does not automatically turn these inserts into a JDBC batch.

Do not interpret this as "database identity cannot be bulk-imported in any way." A JDBC tool or dedicated bulk-load mechanism may have a different execution path and different generated-key capabilities. The limitation examined here is Hibernate's ORM/entity-insert path within the scope of the illustration.

Nor should you conclude that all UPDATEs on an entity with identity cannot be batched. The issue here is inserts needing ID generation; other DML operations have their own conditions.

IDENTITY can still be the right choice for the system's schema and workload. If imports run only occasionally, changing the entire key strategy may not be more sensible than a dedicated import path.

## 4. SEQUENCE: obtains keys beforehand and allocates in ranges

Illustrative mapping:

```java
@Id
@GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "import_item_id_gen")
@SequenceGenerator(
        name = "import_item_id_gen",
        sequenceName = "import_item_seq",
        allocationSize = 50)
private Long id;
```

The provider can obtain IDs before INSERT. With a suitable range-allocation mechanism, it does not need to call the sequence for every entity. Afterward, INSERTs of the same shape have the opportunity to be JDBC-batched if other conditions are met.

`allocationSize=50` refers to ID allocation, not that each INSERT contains 50 rows. One ID range may be used across multiple flushes or transactions; details depend on the generator and provider lifecycle.

If the schema is managed by migrations, the sequence configuration must match the provider's optimizer mechanism. Hibernate documentation illustrates coordinating `allocationSize` and the sequence's `increment by`. [Hibernate identifier generation guide](https://docs.jboss.org/hibernate/orm/7.2/introduction/pdf/Hibernate_Introduction.pdf#page=30)

PostgreSQL DDL example for the illustrative configuration:

```sql
create sequence import_item_seq
    start with 1
    increment by 50;
```

Do not copy `allocationSize=50` into a mapping using a sequence with `increment by 1` and skip compatibility checks. Depending on provider/configuration, a mismatch can cause validation errors, unintended allocation behavior, or risks with multiple writers.

Database sequence cache and Hibernate-side allocation are two separate layers. Changing database cache does not automatically change JDBC batch size; changing allocation also does not automatically commit per range.

## 5. UUID and pre-assigned keys: no need to wait for INSERT to know ID

With Jakarta Persistence 3.1 or later and a supporting provider:

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private java.util.UUID id;
```

Another option is for the application to assign the UUID before persisting:

```java
@Id
private java.util.UUID id;
```

In the second option, the application must supply a valid ID and manage new-entity detection. Do not use both approaches simultaneously as if they shared the same ownership of ID generation.

Standard strategies and the meaning of `IDENTITY`, `SEQUENCE`, `TABLE`, `UUID`, and `AUTO` are defined in Jakarta Persistence; detailed optimization behavior is implemented by the provider. [GenerationType API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/GenerationType.html)

Pre-known keys have potential benefits:

- Create source→target links or mappings before sending INSERTs.
- No separate database round trip solely to fetch UUIDs.
- Enable grouping inserts when supported by provider, statements, and driver.

However, they are not free:

- UUIDs have different size and index impact than small numeric keys.
- Random UUIDs can create poorer locality in some index structures/workloads.
- Generating a UUID does not automatically make import retries idempotent.
- Pre-assigning an ID can send `save` down the `merge` branch if new-entity detection is not properly configured.

Do not claim a particular UUID or numeric key is always fastest. Measure INSERT cost, index size, and post-import queries on the target database.

## 6. TABLE and AUTO must be observed specifically

### TABLE

`GenerationType.TABLE` uses a key-allocation table. Fetching/updating generator values can create extra operations and contention when multiple workers request keys concurrently.

Range allocation can reduce table access frequency but does not eliminate all lock/transaction costs of that mechanism. When increasing concurrent importers, monitor wait time on the allocation table rather than just increasing the connection pool.

### AUTO

`AUTO` lets the provider choose a mechanism based on ID type and database capabilities. Do not treat it as a guarantee of "using a pooled sequence."

If import performance depends on a specific generator, inspect the effective mapping, DDL, and actual SQL. When a stable deployment contract is needed, configure explicitly to match the chosen database/provider.

## 7. The saveAll trap when data already has IDs

Spring Data JPA uses state detection to choose `persist` or `merge`. Under the JPA module's default mechanism, it checks a non-primitive version property first, then inspects the ID if no suitable version exists. With a pre-assigned ID and no version supporting new detection, the entity may be treated as not new. [Spring Data JPA: persisting entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html)

Example:

```java
Customer customer = new Customer(externalId, name);
repository.save(customer);
```

If `externalId` is non-null, the call may use `merge` instead of `persist`. Depending on mapping/provider, that can incur data reads, state copying, or errors when state is misidentified.

`merge` is not an atomic database upsert. Nor does it turn a source record into "definitely an insert" simply because the import author knows the row does not exist yet.

Options to consider:

| Situation | Appropriate direction |
|---|---|
| Entity is definitely new with clear transaction boundaries | Use `EntityManager.persist` in a dedicated write path |
| Entity uses pre-assigned ID and repository needs new detection | Design `Persistable.isNew()` matching lifecycle |
| Entity has genuine optimistic locking | A wrapper `@Version` can participate in detection per defaults |
| Data includes both inserts and updates | Separate classification step or choose an upsert mechanism with its own contract |

Do not add a fake version field or return `isNew=true` for every object just to speed up imports. Doing so can break updates, cause duplicate keys, or misbehave after load/rollback.

If using `Persistable`, test newly created, persisted, reloaded, detached, and retried states. An in-memory flag is not proof that a prior transaction committed.

## 8. Configuring JDBC batching and preserving statement-grouping opportunities

Example Hibernate configuration via Spring Boot:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        jdbc:
          batch_size: 50
        order_inserts: true
```

`batch_size` caps the number of compatible executions in a JDBC batch. `order_inserts` can increase opportunities to group inserts but also has sorting overhead; measure with real graphs and load.

Affecting conditions:

- Does the generator allow insert batching in the ORM path being used?
- Do INSERT statements have the same SQL shape to share a prepared statement?
- Do multiple entity types or secondary tables fragment batches?
- Do early flushes or interleaved queries force pending inserts to be dispatched?
- Do the driver and transport configuration execute batches efficiently?

A JDBC batch does not necessarily appear in logs as a single `INSERT ... VALUES (...), (...)` statement. The driver may use a specific protocol or rewrite mechanism. Seeing multiple similar SQL INSERT lines in logs is not enough to conclude batching is inactive.

Conversely, merely seeing `batch_size=50` in config is not enough to conclude real `executeBatch` calls occurred.

## 9. Example entity using a sequence for import

```java
package com.example.importing;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

@Entity
@Table(
        name = "import_item",
        uniqueConstraints = @UniqueConstraint(
                name = "uk_import_item_external_code",
                columnNames = "external_code"))
public class ImportItem {
    @Id
    @GeneratedValue(
            strategy = GenerationType.SEQUENCE,
            generator = "import_item_id_gen")
    @SequenceGenerator(
            name = "import_item_id_gen",
            sequenceName = "import_item_seq",
            allocationSize = 50)
    private Long id;

    @Column(name = "external_code", nullable = false, length = 80)
    private String externalCode;

    @Column(name = "label", nullable = false, length = 200)
    private String label;

    protected ImportItem() {
    }

    public ImportItem(String externalCode, String label) {
        this.externalCode = externalCode;
        this.label = label;
    }

    public Long getId() {
        return id;
    }
}
```

Corresponding PostgreSQL DDL for the illustrative environment:

```sql
create sequence import_item_seq start with 1 increment by 50;

create table import_item (
    id bigint primary key,
    external_code varchar(80) not null,
    label varchar(200) not null,
    constraint uk_import_item_external_code unique (external_code)
);
```

The unique constraint on `external_code` protects part of the non-duplicate source code rule. It does not automatically choose the re-run policy: skip, update, fail, or resume from checkpoint remains a decision of the import job.

Do not manually assign IDs onto an entity using a generator just to mirror source IDs. If you need to keep a link to the source system, store a separate external key as in the example or intentionally design a source→target mapping.

## 10. Writing a chunk and controlling the persistence context

Example input data record:

```java
public record ImportRow(String externalCode, String label) {
}
```

Illustrative writer:

```java
import java.util.List;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ImportItemWriter {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void writeChunk(List<ImportRow> rows) {
        int pending = 0;

        for (ImportRow row : rows) {
            entityManager.persist(
                    new ImportItem(row.externalCode(), row.label()));
            pending++;

            if (pending == 100) {
                entityManager.flush();
                entityManager.clear();
                pending = 0;
            }
        }

        entityManager.flush();
        entityManager.clear();
    }
}
```

Conditions for using the example:

- The caller passes a bounded chunk, such as `1.000` rows.
- The caller is in another bean invoking through the Spring proxy so `@Transactional` takes effect.
- The caller does not accidentally wrap the entire file in an outer transaction causing all calls to join one huge transaction.
- Data validation and error policy are designed before treating this writer as a complete importer.

`flush` sends pending changes via the provider's mechanism; `clear` detaches entities to bound persistence context memory. They do not commit the transaction. If a later row causes the transaction to fail, INSERTs already flushed in the chunk can still be rolled back with the chunk.

Do not call `clear` before `flush` and expect pending entities to be written automatically. After `clear`, also do not assume prior objects remain managed for further updates without appropriate handling.

The example has no parent-child associations. With graphs containing relationships, `clear` also affects references and cascades; design graph/aggregate boundaries before copying this flush schedule.

## 11. Do not flush every row or hold the entire file in memory

The following pattern easily reduces batching opportunities:

```java
for (ImportItem item : items) {
    repository.saveAndFlush(item);
}
```

Each iteration requests an immediate flush. Even if IDs are known beforehand and batching is enabled, a window with only one or a few compatible operations can yield very low statement-grouping benefit.

In the opposite direction, reading the entire file into millions of entities and calling `saveAll` once can increase:

- Memory of input and result lists.
- Number of entities/snapshots in the persistence context.
- Duration for holding transactions, connections, and database resources.
- Rollback cost when an error appears near the end.

Use streaming parsers/readers and bounded chunks. If you need to store ID mapping results, consider durable storage rather than keeping a giant map in RAM for the whole job.

Flush/clear manages context memory, but does not free lists still held by the caller and does not shorten a transaction wrapping the entire file.

## 12. Parent-child relationships and early-allocated keys

When importing orders together with order lines, knowing the parent ID beforehand helps build references without an identity INSERT just to get a number. However, that alone is not enough to guarantee all statements can be sent together.

Check:

- Does the INSERT order satisfy foreign keys?
- Are appropriate cascades configured for the new graph?
- Do child IDs also have a generator causing early INSERTs?
- How many SQL shapes does each entity type produce?
- Does flush/clear cut across an aggregate that must stay in the same context?

Do not disable foreign keys just to make a benchmark faster and then use those results to represent production. Indexes, constraints, and triggers are part of the real schema's cost and correctness.

A pre-known key also does not mean the parent object has already been persisted. A reference to an unhandled transient entity can still fail, even if its ID field is non-null.

## 13. Estimate to understand, measure to conclude

Suppose importing `10.000` single-table entities, all INSERTs of the same shape, no unexpected flushes, and batch size `50`.

| Illustrative option | ID acquisition | INSERT grouping opportunity |
|---|---|---|
| Hibernate IDENTITY | INSERT to obtain key per entity | Does not use JDBC insert batching for this path |
| SEQUENCE, allocation 1 | May require many sequence fetches | Opportunity to batch INSERTs, still incurs ID fetch cost |
| SEQUENCE, allocation 50 | Range fetches reduced substantially | Roughly 200 full batches in an ideal model |
| Pre-generated UUID | No sequence round trips needed | Opportunity to batch, still incurs UUID generation/index cost |

With allocation `50`, range-allocation calls roughly scale as `N/50`, but optimizer initialization, remaining ranges, session factory restarts, and multiple instances affect the real number. Do not use this formula as a strict assertion on the exact count of sequence queries observed.

Similarly, "200 batches" is the `10.000/50` model under ideal conditions, not a promise of exact round trips for every driver.

Final cost also includes:

```text
parse/validate
+ nhận diện trạng thái entity
+ cấp phát ID
+ thực thi INSERT/batch
+ index/constraint/trigger
+ flush/dirty checking
+ commit và I/O database
```

Optimizing key generation does not fix every bottleneck in this list.

## 14. Fair benchmarking

When comparing generators, keep relevant conditions consistent:

1. Database, driver, network latency, and pool configuration.
2. Row count, record width, and input data.
3. Indexes, foreign keys, triggers, and validation rules.
4. Transaction chunk, flush window, and JDBC batch size.
5. Importer concurrency and other database load.
6. Cache/warm-up state and existing table/index size.

Measure at least:

- Rows/second and total duration.
- Time spent acquiring IDs, batch execution count, and observed batch sizes.
- Prepared statement counts, flushes, and transactions/commits.
- Memory, GC, and number of managed entities.
- Database CPU/I/O, lock waits, and constraint errors.
- Data results after commit, retry, and rollback.

SQL logs are useful for understanding behavior but are not the sole tool for counting network calls. Use Hibernate statistics together with appropriate JDBC/database instrumentation when verifying `executeBatch`; avoid logging all sensitive data or letting verbose logging distort benchmarks.

`prepareStatementCount` does not directly equate to batch count or round-trip count. Pick metrics matching the hypothesis under test.

## 15. Rollback, ID gaps, and retries

Sequences, identity columns, or range allocation can leave gaps in IDs upon rollback, unused allocated ranges, or restarts. Do not use continuity of technical keys as a criterion for correct import.

Do not subtract `min(id)` from `max(id)` to infer how many rows were imported. Count rows by job/business key or query the target table within a defined scope.

For retries:

- A new UUID on each retry does not prevent business duplicates.
- A different sequence ID after rollback does not tell you whether the source row was already processed.
- Previously committed chunks still exist if a later chunk fails.
- Checkpoints and idempotency keyed by external key or job identifier are needed.

If importing historical IDs directly into a schema using a sequence, synchronize the generator according to a plan and account for existing writers/allocated ranges. Do not run a command "setting sequence to max ID + 1" while the system is still writing and expect it to always be safe with every optimizer.

Changing allocation or generators also requires evaluating running instances. A rollout with incompatible key-allocation mechanisms can cause harder-to-detect bugs than a benchmark slowdown.

## 16. When to choose a dedicated import path?

If the import mainly copies very large amounts of flat data and does not need full entity lifecycle/cascades, consider evaluating:

- JDBC batching with explicit transaction management.
- Staging tables with validation/transformation steps.
- Database-specific bulk load utilities.
- Explicit-contract upserts when data mixes inserts and updates.

These paths can reduce ORM overhead, but they also do not automatically run entity callbacks, auditing, or application-level rules in the same way. You must deliberately preserve required business guarantees.

Do not change the entire system's primary key just because one ETL job fits a different write path better. Nor should you bypass ORM if the import genuinely needs domain graph and lifecycle handling. Choose based on total cost and correctness requirements.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Turning on batch size is enough | IDENTITY inserts still do not batch on Hibernate's path | Check the generator and actual execution |
| `saveAll` is one multi-row INSERT | Misjudges execution counts | Distinguish repository loop, JDBC batch, and SQL bulk |
| Allocation size equals transaction chunk | Tuning the wrong layer | Set and measure each parameter independently |
| Pre-assigned ID is always treated as new | Can take the merge branch and incur different cost/behavior | Design new detection or use persist for insert-only paths |
| Flush means commit | Retries/rollbacks yield unexpected results | Identify real transaction boundaries |
| Clearing context frees all memory | Caller still holds huge lists/maps | Design readers and results in chunks |
| Two sides of sequence mismatch | Validation or key allocation issues | Synchronize mapping, DDL, and optimizer |
| IDs must be contiguous without gaps | Wrongly infers row counts or data errors | Use counts/business keys/job state |
| Measuring only SQL logs | Unknown batch/driver/network behavior | Combine proper-layer stats and DB results |
| Every import should use the same generator | Ignores schema, indexes, and writer ecosystem | Evaluate entire workload and pipeline |

## 18. Practice exercise

In an isolated test environment:

1. Create two equivalent tables/entities, one using IDENTITY and one using SEQUENCE as supported by the target schema.
2. Import the same row count with batch size `50`, flush window `100`, and a defined transaction chunk.
3. Verify actual batching, ID allocation counts, duration, and memory; do not just read annotations.
4. Test sequence allocation `1` then a compatible pooling configuration, keeping other variables constant.
5. Create a pre-assigned ID case through `saveAll`, comparing new-entity detection branches with an insert-only `persist` path.
6. Trigger a constraint error in a lab chunk and inspect committed rows, rolled-back rows, and retry state.
7. Evaluate whether increasing worker count increases generator or database contention.
8. Write a recommendation based on results, including benchmark limitations and impact if changing schema.

You do not need and should not run this benchmark on production data for a "quick test." Lab results should retain important schema/load characteristics while having separate data and control.

## 19. Completion criteria

After this lesson, you should be able to explain and do:

- Relate the timing of ID availability to INSERT grouping opportunities.
- Understand Hibernate's identity insert batching limitation without overgeneralizing to all SQL tools.
- Distinguish sequence allocation, JDBC batch, flush window, and transaction chunk.
- Synchronize generator mappings with schemas and other writers.
- Recognize the persist/merge trap when importing pre-assigned keys.
- Control persistence context and transactions for large datasets.
- Design retries around business keys/checkpoints, accepting gaps in technical keys.
- Select an appropriate import path based on measured evidence and business requirements.

Key strategy shapes how the ORM can schedule writes, while import performance also depends on many layers. Good design coordinates generators, batching, transactions, and rerunnability to import quickly while preserving correct results when mid-run failures occur.
