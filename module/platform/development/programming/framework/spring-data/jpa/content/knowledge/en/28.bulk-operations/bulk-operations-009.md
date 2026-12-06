# Impact of IDENTITY vs SEQUENCE on JDBC batching

Two entities with the same number of columns and the same JDBC batch size configuration can still exhibit very different insert behavior if they use different ID generation strategies. In Hibernate ORM 6.6, `IDENTITY` prevents Hibernate from performing JDBC insert batching for that entity, whereas `SEQUENCE` enables deferring and grouping INSERTs.

The reason lies in when Hibernate obtains the primary key: whether it must INSERT first to receive the ID, or can fetch IDs ahead of time and queue INSERTs.

This lesson uses Java 17, Spring Boot 3, Spring Data JPA, and Hibernate ORM 6.6. Schema examples use PostgreSQL to compare both strategies on the same DBMS. Conclusions about batching limits are scoped to this Hibernate version, not a universal law for every ORM or JDBC API.

## 1. The deciding question: when is the ID known?

A new entity can pass through these steps:

```text
Tạo object
    |
Đưa vào persistence context
    |
Xác định ID
    |
Thực hiện INSERT
    |
Commit transaction
```

Depending on the strategy, determining the ID can precede INSERT or be tied to it.

| Strategy | ID source per mapping | Relationship to INSERT |
| --- | --- | --- |
| `IDENTITY` | Database-generated identity column | ID is obtained through INSERT |
| `SEQUENCE` | Database sequence | Can fetch/allocate IDs before INSERT |
| `AUTO` | Decided by provider and database | Must not be inferred solely from the name AUTO |

Having an ID does not mean committed. In particular, with sequences, the object can already have an ID while the INSERT is still awaiting flush.

## 2. Why does ID timing affect batching?

JDBC batching requires multiple compatible executions accumulated together before the driver executes the group.

For INSERTs with the same structure:

```sql
insert into sequence_courses (title, version, id)
values (?, ?, ?);
```

Hibernate can prepare multiple parameter sets, each already holding its own ID:

```text
(title A, version 0, id A)
(title B, version 0, id B)
(title C, version 0, id C)
                |
                v
         JDBC executeBatch
```

If INSERT must run immediately during persist to learn each entity's ID, the opportunity to defer those INSERTs for grouping is restricted.

What must be distinguished is **driver/database support for generated keys** versus **how Hibernate 6.6 implements the generator**. You cannot infer from JDBC having generated keys that Hibernate will batch all inserts using IDENTITY.

## 3. IDENTITY: ID tied to the INSERT operation

Mapping:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

In a normal transactional persist flow, Hibernate needs to execute the INSERT to receive the database-generated ID.

Illustration:

```text
persist entity A
    -> INSERT A
    -> nhận ID A

persist entity B
    -> INSERT B
    -> nhận ID B

persist entity C
    -> INSERT C
    -> nhận ID C
```

Hibernate can use generated keys or a dialect-appropriate mechanism to obtain the ID. How SQL returns keys depends on the driver/database and is not necessarily identical across environments.

In Hibernate 6.6, JDBC insert batching is disabled for entities using the identity generator. Enabling `hibernate.jdbc.batch_size` or `hibernate.order_inserts` does not remove this restriction by itself. [Hibernate ORM 6.6: Batching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#batch).

### What does this limitation not mean?

It does not mean:

- IDENTITY cannot write multiple rows through any API.
- That database lacks multi-row insert capability.
- No UPDATE in the application can be batched.
- Identity tables are always slower than sequence tables across every workload.

This is a limitation of the IDENTITY entity-insert path in the Hibernate version under consideration. Direct JDBC, multi-row SQL statements, or another ORM are different mechanisms.

## 4. SEQUENCE: fetch IDs early, INSERTs can wait for flush

Explicit sequence mapping:

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "sequence_course_generator"
)
@SequenceGenerator(
    name = "sequence_course_generator",
    sequenceName = "sequence_course_seq",
    allocationSize = 50
)
private Long id;
```

Hibernate uses a database sequence and generator/optimizer to allocate IDs. Once IDs are available, INSERTs can accumulate in the persistence context and execute at flush.

```text
Lấy quyền cấp một nhóm ID từ sequence
    |
persist A -> gán ID A -> xếp INSERT A
persist B -> gán ID B -> xếp INSERT B
persist C -> gán ID C -> xếp INSERT C
    |
flush
    |
Gom những INSERT tương thích
    |
JDBC batch
```

Using SEQUENCE alone does not guarantee batching occurred. You still need a positive batch size, an appropriate transaction, compatible statements, and flush timing that allows accumulation.

SEQUENCE satisfies one key prerequisite for insert batching; it does not configure the entire write pipeline on its own.

## 5. allocationSize and batch_size optimize two different things

| Attribute | Work being tuned |
| --- | --- |
| `@SequenceGenerator(allocationSize = 50)` | How the generator allocates IDs from the sequence |
| `hibernate.jdbc.batch_size = 50` | Maximum compatible statements in one JDBC batch |
| Flush/clear interval | Number of entities accumulated in the persistence context |
| Transaction scope | Changes committed/rolled back together |

A hypothetical example:

```text
allocationSize = 50
jdbc.batch_size = 25
flush sau 100 entity
một transaction bao toàn method
```

These values cooperate normally. Two allocated ID batches do not mean only two JDBC batches; four INSERT batches do not mean four commits.

JPA `SequenceGenerator` has a default `allocationSize` of 50. Declaring the value explicitly shows configuration intent to readers and migrations, avoiding the assumption that omitting the attribute means allocation of 1. [SequenceGenerator API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/SequenceGenerator.html).

### allocationSize of 1 can still batch INSERTs

With a generator that does not allocate in batches, Hibernate may need to query the sequence frequently for each ID. Yet the ID is still known before INSERT, so INSERTs can still be grouped when other conditions permit.

In that case there may be many ID fetches even though the INSERTs themselves are batched. That is why you must measure both key-generation work and row-writing work.

### Large allocationSize does not automatically enable batching

If JDBC batch size is 0, or the application flushes after each entity, batching ID allocation does not automatically group INSERTs into large batches.

Conversely, increasing batch size does not reduce the number of ID fetches for a generator with allocation 1.

## 6. Two entities to compare the same workload

Entity using IDENTITY:

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "identity_courses")
public class IdentityCourse {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(nullable = false, length = 200)
    private String title;

    protected IdentityCourse() {
    }

    public IdentityCourse(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void rename(String title) {
        this.title = title;
    }
}
```

Entity using SEQUENCE:

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "sequence_courses")
public class SequenceCourse {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "sequence_course_generator"
    )
    @SequenceGenerator(
        name = "sequence_course_generator",
        sequenceName = "sequence_course_seq",
        allocationSize = 50
    )
    private Long id;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(nullable = false, length = 200)
    private String title;

    protected SequenceCourse() {
    }

    public SequenceCourse(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void rename(String title) {
        this.title = title;
    }
}
```

Place each public class in its own file within the package scanned by the application. The example keeps identical data attributes so the main difference lies in the generator and target table.

The two minimal constructors serve the experiment. Title validation and business invariants are added per product contract and do not directly affect how the generator permits batching.

## 7. PostgreSQL schema for a fresh practice environment

```sql
create table identity_courses (
    id bigint generated by default as identity primary key,
    version bigint not null,
    title varchar(200) not null
);

create sequence sequence_course_seq
    start with 1
    increment by 50;

create table sequence_courses (
    id bigint primary key,
    version bigint not null,
    title varchar(200) not null
);
```

For the sequence table, Hibernate passes the generator-allocated ID into the INSERT. The ID column does not need an identity default in this example.

With the typical sequence allocation setup above, the database sequence's initial value and increment must be compatible with the mapping. Hibernate instructs matching `initialValue`/`allocationSize` with DDL when schemas are managed outside the ORM. [An Introduction to Hibernate 6: identifier generation](https://docs.hibernate.org/orm/6.6/introduction/html_single/).

If the mapping allocation is 50 while the actual sequence increments differently, you may hit startup/validation errors or a misconfigured generator. Do not disable schema validation just to silence an ununderstood mismatch.

This is a fresh schema for practice. Never use these table/sequence creation commands as a direct migration guide for a system holding existing data.

## 8. Batching configuration for both variants

```yaml
spring:
  jpa:
    properties:
      hibernate.jdbc.batch_size: 50
      hibernate.order_inserts: true
      hibernate.order_updates: true
```

Keep the configuration identical when comparing.

In Hibernate 6.6:

| Variant | Expectation for insert batching |
| --- | --- |
| IdentityCourse | No JDBC insert batching for this entity |
| SequenceCourse | Can batch if conditions are met |
| SequenceCourse with batch_size 0 | Batching disabled |
| SequenceCourse flushing every element | Does not form large INSERT groups |

Order_inserts does not turn IDENTITY into SEQUENCE and does not replace batch_size. `batch_size` is a Hibernate setting; `allocationSize` belongs to the generator.

Property names under `spring.jpa.properties` must retain the exact format expected by the provider. Write-batching options are not `hibernate.default_batch_fetch_size` or `@BatchSize` used for reading.

## 9. Service running two independent experiments

```java
package com.example.learning;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdBatchExperiment {

    private static final int FLUSH_WINDOW = 200;

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public long insertIdentity(
            Iterable<String> titles) {

        long count = 0;

        for (String title : titles) {
            entityManager.persist(
                new IdentityCourse(title)
            );

            count++;

            if (count % FLUSH_WINDOW == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        if (count % FLUSH_WINDOW != 0) {
            entityManager.flush();
            entityManager.clear();
        }

        return count;
    }

    @Transactional
    public long insertSequence(
            Iterable<String> titles) {

        long count = 0;

        for (String title : titles) {
            entityManager.persist(
                new SequenceCourse(title)
            );

            count++;

            if (count % FLUSH_WINDOW == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        if (count % FLUSH_WINDOW != 0) {
            entityManager.flush();
            entityManager.clear();
        }

        return count;
    }
}
```

Invoke each public method through the Spring bean in separate runs. Do not write a method in the same class calling both internally and assume each internal call's annotation creates separate transactions.

In both methods:

- Same input data.
- Same flush/clear interval.
- One transaction wrapping the method.
- No queries or saveAndFlush between individual entities.
- No printing every ID to console during measurement.

Clear bounds the number of managed entities, yet does not free an input list still held by the caller. Iterable also does not automatically guarantee the data source is read lazily.

After clear, persisted entities are no longer managed in that context. The service returns only the count, not the entire list of detached objects.

## 10. Predictions before measuring

Suppose 1,000 rows are imported, each entity creates a single identically structured INSERT, and no other operations interleave:

| Strategy/configuration | ID retrieval work | INSERT grouping opportunity |
| --- | --- | --- |
| IDENTITY | Obtains ID through each INSERT | Limited by identity generator in Hibernate 6.6 |
| SEQUENCE, allocation 1 | Often needs to query sequence per ID | Can batch INSERTs |
| SEQUENCE, allocation 50 | Allocates IDs in groups | Can batch INSERTs and reduce sequence fetches |

With batch_size 50, 1,000 compatible INSERTs can form roughly 20 full groups under ideal conditions. That is not a promise that the entire transaction performs only 20 database round trips.

Exact sequence fetch counts also depend on the optimizer, allocated ID pool state, startup timing, and concurrent tasks sharing the generator. Do not write rigid tests asserting every import always emits exactly `ceil(N / allocationSize)` sequence queries.

The right mental model separates two costs:

```text
Tổng công việc liên quan ID và INSERT
    = công việc cấp ID
    + công việc thực thi INSERT
    + các công việc persistence khác
```

Do not compare only one of the two costs to conclude which strategy is optimal for the entire application.

## 11. Sequence allocation differs from database sequence cache

A database sequence can have a CACHE attribute. That is not the same configuration as `allocationSize` in Hibernate.

| Mechanism | Location |
| --- | --- |
| Hibernate allocation/optimizer | Application-side generator |
| Sequence increment | Sequence object definition in the database |
| Sequence cache | Sequence-value caching mechanism in the database |
| JDBC batch | Grouping parameters/statements through JDBC |

For instance, a good database cache can make nextval cheaper on the server. Yet if the application still calls the database to fetch every ID one by one, it does not eliminate those round trips.

Conversely, allocating IDs in batches on the application side does not mean there is one commit transaction for the entire batch of IDs.

When tuning settings, state clearly which layer you are optimizing instead of calling all of them "cache 50 IDs."

## 12. PostgreSQL identity may use a sequence underneath, so why is it different?

In PostgreSQL, an identity column is backed by a database sequence mechanism. Even so, Hibernate's IDENTITY mapping and SEQUENCE mapping have different interaction contracts.

```text
Mapping IDENTITY:
    Ứng dụng INSERT
    Database sinh ID trong quá trình INSERT
    Hibernate nhận ID

Mapping SEQUENCE:
    Hibernate cấp ID qua sequence/generator
    Ứng dụng đã có ID
    Hibernate có thể xếp INSERT chờ flush
```

What governs batching here is the execution path the ORM uses, not merely the physical structures existing inside the database.

Therefore, the claim "the database uses sequences in both cases, so the two annotations must perform identically" overlooks when the ORM learns the ID.

## 13. IDENTITY does not prevent every kind of batching

Once an entity exists and has an ID, updating it does not require generating a new ID.

If you load a group of IdentityCourse rows, modify their state in the same transaction, and flush, compatible UPDATEs can still be batched according to Hibernate configuration.

| Operation | How does IDENTITY directly affect it? |
| --- | --- |
| INSERT new entity | Must obtain ID via INSERT; restricts insert batching |
| UPDATE existing entity | No new ID generation needed; check UPDATE batching conditions |
| DELETE existing entity | No new ID generated; check corresponding delete mechanics |
| Bulk JPQL UPDATE | A set-based query; not an insert generator process |

Do not conclude "tables use identity, so disable batch_size across the whole application." Update workloads or entities using other generators can still benefit.

Similarly, a parent using identity does not mean INSERTs of every other entity in the transaction cannot be batched. Inspect the generator, dependencies, and actual actions of each entity type.

## 14. saveAll does not change the generator contract

Spring Data JPA `saveAll` does not switch an IDENTITY entity to pre-allocating IDs. Nor does it alter `batch_size` configuration automatically.

Even when save calls run inside the same transaction:

- IDENTITY still goes through the identity generator path.
- SEQUENCE still depends on sequence/optimizer mapping.
- Whether entities are considered new or merged affects generated work.
- Interleaved queries or flushes can still alter how actions accumulate.

The persist loops in the example know for certain the objects are new, reducing confounding factors when comparing generators.

Do not assign a fake ID before save to "trick" Hibernate into allowing batching. Doing so can misclassify entity state, choose merge, or cause key collisions.

## 15. Having an ID early is not proof of durable persistence

With SEQUENCE, an ID may be visible after persist while the row has not yet been inserted or committed.

With IDENTITY, an INSERT may have executed to obtain the ID while the transaction can still roll back.

```text
Có ID
    không suy ra
Đã commit thành công
```

Practical consequences:

- Do not send "created successfully" notifications to external systems just because the object has an ID.
- Do not use an allocated ID as proof that a registration durably exists.
- When testing rollback, re-read data after the transaction rather than checking only the ID on the object.
- Do not expect rollback to reclaim or erase all traces of allocated numbers.

When an ID appears also involves details depending on provider, flush mode, and persist circumstances; do not use a single observation outside a transaction to construct a general rule contradicting the generator contract.

## 16. ID gaps are expected behavior

Sequences and batch allocation can produce gaps:

- Transaction rolls back after fetching IDs.
- Application shuts down before exhausting an allocated block.
- Multiple instances allocate IDs concurrently.
- Sequence caching mechanisms.

PostgreSQL does not roll back nextval values just because a transaction later aborts; sequences are not a mechanism for gapless sequential numbering. [PostgreSQL Sequence Manipulation Functions](https://www.postgresql.org/docs/18/functions-sequence.html).

IDENTITY should also not be treated as a guarantee of gapless IDs simply because IDs are generated during INSERT.

Technical primary keys exist to identify rows uniquely. If you need document numbers obeying business rules, design a separate mechanism addressing ordering, contiguity, and concurrency requirements.

Also do not treat a smaller ID as proof that a transaction committed earlier. Across multiple instances, allocated blocks and transaction completion orders can differ.

## 17. How to verify batching capability

### Observe the two right operation types

Separate:

1. Statements fetching sequence values or key-allocation activity.
2. INSERTs sent through executeBatch.

Logging many INSERTs does not by itself prove batching is off. Hibernate may log each statement/parameter set even when JDBC execution is grouped.

### Enable statistics in a measurement environment

```yaml
spring:
  jpa:
    properties:
      hibernate.generate_statistics: true

logging:
  level:
    org.hibernate.engine.internal.StatisticalLoggingSessionEventListener: DEBUG
```

Inspect session metrics for JDBC batches, statements, and execution duration. You can add datasource/driver inspection tools to see addBatch/executeBatch if needed.

Do not confuse inserted entity count with batch count. Also do not treat prepared-statement counts as a complete proxy for executeBatch counts.

If running multiple concurrent tasks, SessionFactory-wide statistics can mix workloads. Measure each variant in isolation or use a sufficiently clear observation scope.

### Do not time only the for loop

Costs can concentrate at flush/commit. Duration from the start of the bean call until after the transaction actually completes has a different meaning from object creation time.

If a test has an outer transaction, the service call may only participate and not yet commit when it returns. When comparing, define clearly the scope being measured.

## 18. A useful experimental matrix

Variants to run with matching test data and schema:

| Variant | Generator | allocationSize | JDBC batch size | What to observe |
| --- | --- | --- | --- | --- |
| A | IDENTITY | Not applicable | 0 | Insert baseline |
| B | IDENTITY | Not applicable | 50 | Insert-batching limit does not vanish |
| C | SEQUENCE | 1 | 50 | Can batch INSERTs yet fetches IDs frequently |
| D | SEQUENCE | 50 | 50 | Distinguish ID optimization from INSERT optimization |
| E | SEQUENCE | 50 | 0 | Batch ID allocation does not enable JDBC batching |

The allocation-1 variant must have its own compatible mapping/schema. Do not let two incompatible generators allocate IDs for the same table under write and treat it as a valid test.

Keep constant:

- Row count and data width.
- Database, driver, dialect, and Hibernate version.
- Transaction size.
- Flush/clear interval.
- Logging level.
- Thread and connection counts.
- Warm-up duration.

Measure correct row count, flush/commit time, JDBC batch executions, sequence operations, and memory. Do not write a test asserting simply that SEQUENCE must be faster than IDENTITY by a fixed ratio.

## 19. Before changing ID strategies in a real system

Changing an annotation is not the entire migration.

Evaluate:

| Concern | Question to answer |
| --- | --- |
| Database | Does it support sequences in the way the mapping requires? |
| Existing data | Will new IDs avoid colliding with all existing rows? |
| Schema | How will identity/default columns and sequences be managed? |
| Multiple apps | Do other writers share the same table or generator? |
| Rolling deployment | Could two app versions run incompatible configurations? |
| Allocation/cache | Are there already-allocated yet unused ID blocks across instances? |
| Integration | Do external systems write directly or make assumptions from IDs? |
| Verification | Are there tests with real data and rollback capability after switching? |

Do not take `max(id) + 1` and reset a sequence while writers remain active as a universal recipe. Already-allocated blocks, caches, and concurrent transactions must be accounted for.

If the database lacks suitable sequences, do not force the PostgreSQL mapping verbatim. You may need to keep IDENTITY or select another key-generation design after holistic evaluation.

The goal is reducing import overhead while keeping the identifier contract sound, not just getting a pretty batch number in logs.

## 20. When should IDENTITY be kept?

IDENTITY can still be a reasonable choice when:

- Existing schemas and writers are designed around identity.
- Workloads primarily create small batches of entities.
- Insert cost is not currently a significant bottleneck.
- Database and operational complexity outweigh measured gains of another strategy.
- The application's UPDATE workload still benefits from batching independently.

If very large volumes must be written without needing entity lifecycles, you can evaluate a JDBC ingestion path or database bulk facilities. That is a different persistence choice requiring separate checks on mapping, versions, auditing, and transactions.

Do not assume SEQUENCE is a mandatory answer simply because it favors Hibernate insert batching.

## 21. Practice exercises

1. Create both entities and schemas in a fresh PostgreSQL test environment.
2. Run identical data through both methods of IdBatchExperiment.
3. Toggle batch_size on/off and record JDBC batch executions.
4. In a separate schema variant, compare SEQUENCE allocation 1 and 50.
5. Keep allocation 50 yet flush after every entity; explain why batches stay small.
6. Update a group of saved IdentityCourse rows and verify UPDATE batching independently of the insert generator.
7. Roll back after an entity already has an ID, re-read rows, and observe numbering gaps.
8. Write a migration plan for an existing table, indicating which data and writers require coordination.

The goal is the ability to explain **when IDs are allocated**, **whether INSERTs can accumulate**, and **what each optimization layer—sequence allocation vs JDBC batching—contributes to total write cost**.
