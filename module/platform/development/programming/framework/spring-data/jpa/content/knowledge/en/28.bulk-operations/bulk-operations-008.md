# Configuring batch_size, order_inserts, and order_updates in Hibernate

When importing thousands of courses, each entity may still need its own INSERT statement. Hibernate JDBC batching groups executions with the same SQL structure so the driver processes them together, reducing database communication overhead.

Three settings commonly appear together: `hibernate.jdbc.batch_size`, `hibernate.order_inserts`, and `hibernate.order_updates`. They only take effect when the ID generation strategy, transaction scope, flush timing, and statement structure permit grouping.

This lesson uses Spring Boot 3, Spring Data JPA, Java 17, and Hibernate ORM 6.6. Entity examples use a PostgreSQL sequence; adjust the ID strategy for your actual DBMS. Batch size values are experimental starting points, not benchmark results for every application.

## 1. What is JDBC batching?

Example of executing the same prepared statement multiple times:

```sql
insert into courses (category, title, version, id)
values (?, ?, ?, ?);
```

Each course has a different parameter set. The driver can receive multiple parameter sets in a single JDBC batch instead of executing each one as an independent round trip.

```text
Không batching:
INSERT tham số 1 -> thực thi
INSERT tham số 2 -> thực thi
INSERT tham số 3 -> thực thi

Có batching:
INSERT cùng SQL
    + tham số 1
    + tham số 2
    + tham số 3
    -> thực thi batch
```

This does not necessarily turn into a single SQL string containing multiple VALUES clauses. The driver may optimize sending through its own mechanism. Do not equate Hibernate grouping JDBC statements with one mandatory SQL format.

The database still must check constraints, update indexes, and write row data. Batching reduces part of the communication and execution overhead; it does not eliminate write work at the database.

## 2. Distinguishing three concepts often lumped together as batch

| Concept | Example | What it controls |
| --- | --- | --- |
| JDBC batch size | `hibernate.jdbc.batch_size = 50` | Limit on compatible statements sent as a group to the driver |
| Flush/clear interval | After 200 entities | When to synchronize changes and free the persistence context |
| Transaction size | One file or 5,000 rows | Commit/rollback scope |

These three numbers do not need to be equal.

For instance, flushing after 200 entities with JDBC batch size 50 can produce multiple JDBC batches in one flush. If the entire method is inside a single transaction, the flushed groups still have not committed separately.

```text
Một transaction
    |
    +-- 200 entity -> flush -> nhiều JDBC batch -> clear
    +-- 200 entity -> flush -> nhiều JDBC batch -> clear
    +-- phần còn lại -> flush
    |
Commit toàn transaction
```

An error at the end of the transaction can still roll back changes sent in earlier flushes.

## 3. Configuration in Spring Boot

Starting configuration to measure on write workloads:

```yaml
spring:
  jpa:
    properties:
      hibernate.jdbc.batch_size: 50
      hibernate.order_inserts: true
      hibernate.order_updates: true
```

Equivalent properties format:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

Property names under `spring.jpa.properties` must match the exact names Hibernate expects. Do not change `batch_size` to `batchSize` or `batch-size` and expect relaxed binding to fix it. Spring Boot forwards these properties to the JPA provider after stripping the prefix. [Spring Boot: Configure JPA Properties](https://docs.spring.io/spring-boot/how-to/data-access.html#howto.data-access.configure-jpa-properties).

Exact configuration names are also listed in Hibernate 6.6 constants. [Hibernate Constant Field Values](https://docs.hibernate.org/orm/6.6/javadocs/constant-values.html).

If the application creates multiple EntityManagerFactory instances manually, ensure properties are passed to the right factory. A setting in application.yml does not automatically prove every persistence unit received it.

## 4. batch_size: limit on compatible group size

`hibernate.jdbc.batch_size` is the maximum number of statements in a single JDBC batch. A positive value enables batching; 0 or negative values disable this mechanism per Hibernate's documentation.

A batch size of 50 does not mean:

- Every batch is guaranteed to hold 50 elements.
- Every 50 entities trigger a commit.
- One entity always produces exactly one SQL statement.
- All SQL statements of different structures are grouped together.
- A bulk UPDATE query will be split into 50 rows per group.

Hibernate 6.6 does not enable JDBC batching with a positive batch size by default. [Hibernate BatchSettings](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/BatchSettings.html).

### Example calculating group counts under ideal conditions

Suppose 120 compatible INSERTs with no intervening operations breaking batches and flushing only at appropriate points:

```text
batch_size = 50
Nhóm có thể là: 50 + 50 + 20
```

This is a way to reason about limits, not a formula for total round trips across the whole transaction. There may still be sequence calls, relationship operations, verification queries, or other statements.

If there are only 10 entities per transaction, increasing batch size from 50 to 500 does not create 500 parameter sets to group. A higher limit helps only when the workload genuinely has large enough compatible groups.

## 5. order_inserts: increasing opportunities to group INSERTs

Suppose the application persists two independent entity types interleaved:

```text
Course A
Tag A
Course B
Tag B
Course C
Tag C
```

If actions execute interleaved, differing SQL for Course and Tag makes forming large batches harder.

`hibernate.order_inserts=true` lets Hibernate reorder insert actions to increase the chance of executing compatible statements together. Hibernate must still respect entity dependencies; it cannot arbitrarily reorder every INSERT regardless of foreign keys.

Simple illustration for independent entities:

```text
Nhóm INSERT Course
Nhóm INSERT Tag
```

A prerequisite for this setting to help is that multiple insert actions sit together within Hibernate's processing queue. If you flush immediately after each persist, future INSERTs are not yet in the queue to be ordered together.

If the workload inserts only one entity type with identical SQL, the order is already favorable. Enabling order_inserts may yield little improvement while still carrying sorting overhead.

Do not rely on Java persist order as a strict INSERT order that external logic must observe. Actual write behavior also depends on flush and action ordering.

## 6. order_updates: grouping UPDATEs and reducing write-order variance

`hibernate.order_updates=true` helps sort update actions by entity type and primary key. This increases batching opportunities and can reduce deadlocks when transactions update the same set of rows in opposite orders.

Example:

```text
Transaction A sửa ID: 10, 20, 30
Transaction B sửa ID: 30, 20, 10
```

A consistent write order can reduce one source of contention. Yet this setting does not eliminate all deadlocks: transactions can still lock other tables, update other associations, or run SQL outside Hibernate's action queue.

Hibernate also notes that order_inserts and order_updates carry overhead; measure before/after on real workloads. [Hibernate ORM 6.6: JDBC Batching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#batch).

Order_updates does not help group UPDATEs that were already executed and committed separately earlier. It can only sort actions currently within Hibernate's shared processing scope.

## 7. Critical prerequisite: ID generation strategy

A common reason batch inserts fail to appear is:

```java
@GeneratedValue(strategy = GenerationType.IDENTITY)
```

In Hibernate 6.6, the identity generator disables JDBC-level insert batching for those entities. Hibernate must execute the INSERT to retrieve the ID per identity semantics, so simply adding batch_size does not solve it.

This limitation applies to INSERTs of entities using identity; it does not mean all UPDATEs in the application have batching disabled.

With databases supporting sequences, you can use appropriate sequence allocation. However, do not change ID strategies in a running system solely to test performance: mappings, schemas, migrations, and existing data must be compatible.

### allocationSize differs from batch_size

| Configuration | Role |
| --- | --- |
| `allocationSize = 50` | How IDs are allocated from the sequence for the generator |
| `hibernate.jdbc.batch_size = 50` | How write statements are grouped through JDBC |

Both are set to 50 in the example for ease of reading, yet they are not the same mechanism. Optimizing ID retrieval does not automatically enable batching; enabling batching does not automatically fix sequence mappings.

## 8. Entity using sequence for practice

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
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "course_id_generator"
    )
    @SequenceGenerator(
        name = "course_id_generator",
        sequenceName = "course_seq",
        allocationSize = 50
    )
    private Long id;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, length = 100)
    private String category;

    protected Course() {
    }

    public Course(String title, String category) {
        rename(title);

        if (category == null || category.isBlank()) {
            throw new IllegalArgumentException(
                "Category không được rỗng"
            );
        }

        this.category = category;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getCategory() {
        return category;
    }

    public void rename(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException(
                "Tiêu đề không được rỗng"
            );
        }

        this.title = title;
    }
}
```

For a fresh PostgreSQL schema for this example, the corresponding sequence and table can be created via migration:

```sql
create sequence course_seq
    start with 1
    increment by 50;

create table courses (
    id bigint primary key,
    version bigint not null,
    title varchar(200) not null,
    category varchar(100) not null
);
```

Sequence increment and mapping allocation must be compatible with the generator/optimizer used. If the schema already holds data, migrations must account for real state; do not re-run sequence creation/reset snippets as a substitute for migrations.

This example avoids identity so observing batch inserts is not restricted by that ID strategy.

## 9. Importing with periodic flush/clear

Input data:

```java
package com.example.learning;

public record CourseInput(
    String title,
    String category
) {
}
```

Service persisting new entities:

```java
package com.example.learning;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseImportService {

    private static final int FLUSH_WINDOW = 200;

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public long importCourses(
            Iterable<CourseInput> rows) {

        long processed = 0;

        for (CourseInput row : rows) {
            Course course = new Course(
                row.title(),
                row.category()
            );

            entityManager.persist(course);

            processed++;

            if (processed % FLUSH_WINDOW == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        if (processed % FLUSH_WINDOW != 0) {
            entityManager.flush();
            entityManager.clear();
        }

        return processed;
    }
}
```

Public types are placed in separate files in the same package. The service must be called through the Spring bean for transaction advice to apply.

The code uses persist because the input here represents new entities. There is no need to merge entities known to be new; merge can incur extra work depending on state detection and mappings.

The flush window is 200 while JDBC batch size is 50. Thus, one window can supply enough compatible statements for multiple batches.

### flush before clear

`flush` synchronizes pending changes to the database. `clear` detaches managed entities and reduces state held inside the persistence context.

If you clear before flushing, unsynchronized changes can be lost from the JPA unit of work. Never use clear as a substitute for flush.

### Clear does not free all application memory

If the caller already loaded an entire file into a List, the input list remains in memory. If another collection retains references to all entities, clear does not empty that collection.

`Iterable` allows designing a streaming input source, yet does not guarantee the source is lazy. Inspect the entire ingestion pipeline, not just the persistence context.

### One transaction is still one transaction

Even with multiple flushes, the example has only one transaction spanning the method. Under matching rollback rules, an error at the end can undo portions already flushed.

If you want to commit per chunk, you need a separate chunked transaction design. That changes the contract: earlier chunks may already be committed when a later chunk fails.

## 10. Batching when updating managed entities

To update multiple entities, read a batch first, modify them, and then flush, rather than querying and flushing row by row.

Example service method processing a group of up to 500 IDs:

```java
@Transactional
public int renameGroup(
        java.util.List<Long> ids,
        String prefix) {

    if (ids.isEmpty()) {
        return 0;
    }

    if (ids.size() > 500) {
        throw new IllegalArgumentException(
            "Nhóm cập nhật không được quá 500 ID"
        );
    }

    java.util.List<Course> courses =
        entityManager.createQuery("""
            select c
            from Course c
            where c.id in :ids
            order by c.id
            """, Course.class)
            .setParameter("ids", ids)
            .getResultList();

    for (Course course : courses) {
        course.rename(prefix + course.getId());
    }

    entityManager.flush();
    entityManager.clear();

    return courses.size();
}
```

This snippet sits inside a service with an injected EntityManager as in the previous section. Null input and prefix length limits must be checked according to the actual API contract.

Entities are loaded inside the transaction, so dirty checking detects changes. There is no need to call save for each element just to generate UPDATEs.

Running the SELECT before the modification loop avoids repeatedly querying the same table amid pending changes. Interleaved queries can trigger auto-flush and fragment write batches.

The number 500 is the business batch limit in the example, not `batch_size`. Measure and tune it based on data volume, entity size, and the database.

## 11. Why does saveAll not prove batching?

`saveAll` is convenient for saving multiple entities, yet it does not mean it always turns into a multi-row INSERT or enables JDBC batching automatically.

For operations generated by saveAll to be batched, you still need:

- A positive batch size on the right EntityManagerFactory.
- An ID generator compatible with insert batching.
- Statements with compatible structure.
- Transactions and flushes that do not split work too finely.
- Driver support for the required behavior.

New-entity detection also matters: if each element passes through merge and triggers a SELECT, actual work differs from a persist loop for new entities.

`saveAllAndFlush` flushes after the saved group. Yet calling it with a single-element group inside every loop iteration still fails to create conditions for large batches.

Do not use a method name containing "All" as performance proof. Evidence must come from JDBC execution and workload measurement.

## 12. Batching differs from bulk JPQL/SQL

Compare:

```java
for (Course course : courses) {
    course.rename("Tên mới");
}
```

and:

```jpql
update Course c
set c.title = :title
where c.category = :category
```

| Approach | Mechanism |
| --- | --- |
| Mutating multiple managed entities | Multiple entity UPDATEs, potentially grouped in JDBC batches |
| One bulk UPDATE | One statement modifying a dataset directly by condition |
| Native multi-row INSERT | A SQL formulation dependent on database/driver |

`batch_size` does not automatically split a bulk UPDATE into 50-row groups. Bulk operations also do not share the same persistence context, callback, and optimistic locking behavior as mutating individual entities.

If business logic only needs a set-based update, a bulk query may fit better. If per-entity domain behavior or lifecycle is needed, batching preserves the entity model while reducing part of the write cost.

Choose the mechanism for correctness first, then optimize execution.

## 13. Versioned updates and results from the JDBC driver

The entity in this lesson has `@Version`. When updating individual entities through Hibernate, version helps detect stale data.

For batches of versioned entities, Hibernate needs accurate row-count information from the driver to check optimistic locking. In Hibernate 6.6, `hibernate.jdbc.batch_versioned_data` controls including versioned data in batching; the default is typically true, though it can vary by dialect.

If the driver returns inaccurate row counts on executeBatch, review this setting per driver/Hibernate documentation instead of disabling version checks to make batches "run fast." [Hibernate BatchSettings: BATCH_VERSIONED_DATA](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/BatchSettings.html).

Example of a configuration to use only when justified by driver capabilities:

```properties
spring.jpa.properties.hibernate.jdbc.batch_versioned_data=false
```

It is not a default configuration to add to every application and is not a way to fix business conflicts. When upgrading Hibernate or the driver, re-verify versioned batching behavior against those exact versions.

## 14. Reasons batches stay small or fail to appear

| Cause | How to inspect |
| --- | --- |
| Misspelled property or not reaching the right factory | Inspect actual persistence-unit configuration |
| Entity uses IDENTITY | Inspect ID mapping and insert-batching limits |
| Each entity has its own transaction | Check service entry points and transaction propagation |
| Flush after each element | Increase controlled accumulation window |
| Interleaved queries trigger auto-flush | Read in groups then modify/write in groups |
| Many distinct SQL structures | Check entity types, dynamic insert/update, and mappings |
| Very few write operations | Not enough statements to fill large batches |
| Driver or mapping limitations | Check documentation and JDBC evidence |
| Enabled only batch fetching for associations | Configuring a read mechanism distinct from JDBC write batching |

`hibernate.default_batch_fetch_size` and `@BatchSize` serve batch fetching when reading associations/entities. They do not replace `hibernate.jdbc.batch_size` for grouping INSERT/UPDATE statements.

If using `@DynamicUpdate`, differing sets of changed columns can produce multiple UPDATE shapes. Reducing columns in a single statement must be weighed against the ability to group compatible statements.

Order_inserts/order_updates cannot turn structurally different SQL into the same prepared statement.

## 15. Observing batching with the right evidence

### Do not just count SQL log lines

Hibernate may still log each INSERT/UPDATE individually even when JDBC batching is active. Seeing 1,000 INSERT lines is not enough to conclude 1,000 separate network executions occurred.

Conversely, tidy-looking logs do not prove the driver sent batches. Observe at the right layer.

### Enable statistics in a measurement environment

Diagnostic-supporting configuration:

```yaml
spring:
  jpa:
    properties:
      hibernate.generate_statistics: true

logging:
  level:
    org.hibernate.engine.internal.StatisticalLoggingSessionEventListener: DEBUG
```

Session metrics report separately on statement executions and JDBC batches. Log format depends on version; look for the count/duration of executed batches, not just entity insert counts.

Hibernate has a listener tracking executeBatch events separately from executeStatement. [StatisticalLoggingSessionEventListener](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/engine/internal/StatisticalLoggingSessionEventListener.html).

Statistics carry overhead and logs can grow large. Use this configuration specifically for observation, especially when comparing variants; do not let verbose logging skew benchmark numbers.

### Tools at the datasource/driver layer

A datasource inspection tool can show addBatch/executeBatch calls and parameter-set counts. Pick tools only after knowing what needs measuring; plain SQL logging above the JDBC layer does not necessarily provide it.

If the driver has a batch-rewrite option, that is a separate optimization layer. Confirm Hibernate is batching first, then evaluate driver options per official documentation.

## 16. Overriding batch size for a single Session

Hibernate allows tuning at the Session level:

```java
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);
session.setJdbcBatchSize(25);
```

Execute within the active EntityManager/transaction scope. This value overrides the factory-level batch size for that Session. [SharedSessionContract: setJdbcBatchSize](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/SharedSessionContract.html#setJdbcBatchSize(java.lang.Integer)).

It does not change order_inserts, order_updates, or transaction size. If the Session is reused for subsequent work, manage the override within an explicit scope.

This is a Hibernate API, not a pure JPA API. Do not manually close a Spring-injected Session/EntityManager simply because you unwrapped it to change a property.

## 17. Measure before choosing values

A simple measurement matrix:

| Variant | batch_size | order_inserts | order_updates |
| --- | --- | --- | --- |
| Baseline | 0 | false | false |
| Enable batching | 50 | false | false |
| Add ordering | 50 | true | true |
| Compare smaller size | 25 | true | true |
| Compare other size | 100 | true | true |

100 is an exploration point, not a recommendation to increase indefinitely. You can start with 10, 25, or 50 and adjust based on measurements.

Hold the following factors equivalent when measuring:

- Database, driver, and schema.
- Row count, data width, and relationships.
- ID strategy.
- Transaction scope and flush/clear interval.
- Cache state and warm-up phase.
- Logging level.
- Concurrency level.

Observe multiple metrics instead of total duration alone:

| Metric | What it helps explain |
| --- | --- |
| Throughput | Rows processed per unit time |
| Flush/commit time | Work during synchronization and completion |
| JDBC batch executions | Whether batching was actually used |
| Prepared statements | Statement shapes and preparation work |
| Memory/GC | Entity and input overhead |
| Connection waits | Impact on the pool |
| Lock wait/deadlock | Concurrency impact |
| Error/version-conflict count | Correctness under contention |

A workload consisting solely of Course INSERTs already has identical SQL and may not show the value of ordering. To evaluate order_inserts, add a variant interleaving appropriate entities; to evaluate order_updates, use a realistic update workload.

Do not infer from a local benchmark on an embedded database that those settings are optimal for an operational database.

## 18. Errors in a batch and rollback scope

Constraint errors may surface only at flush/executeBatch rather than at the corresponding persist line. Pinpointing the offending record can be harder than with a single write statement.

If a batch fails, do not catch and keep using the same persistence context/transaction as if no error occurred. The transaction may already be marked rollback-only and entity state is no longer suitable to continue.

Import design must choose explicitly:

| Contract | Consequence |
| --- | --- |
| Entire file succeeds or fails together | Single appropriate transaction; may roll back large work |
| Commit by chunk | Earlier chunks may already be saved when a later chunk fails |
| Skip individual failing rows | Needs explicit transaction, error-recording, and retry mechanisms |

Batch size does not dictate this policy. Also do not use a large batch size as a substitute for job checkpointing or idempotency mechanisms.

## 19. Adoption workflow

1. Confirm the workload needs batched entity writes, not merely a bulk query.
2. Check ID generators and mappings.
3. Set a positive batch_size using the exact property name.
4. Define transaction scope and flush/clear intervals.
5. Test ordering on matching operation types.
6. Inspect SQL structure and interleaved queries.
7. Observe executeBatch via metrics or JDBC tools.
8. Measure performance and memory with controlled logging.
9. Verify constraints, versions, and rollbacks.
10. Pick settings from measured data, recording exact Hibernate/driver versions.

## 20. Practice exercises

1. Create the sequence entity and schema from the example, and import a dataset large enough to span multiple batches.
2. Measure a baseline with batch_size 0, then compare against 25 and 50.
3. Keep batch_size at 50, change flush interval from every row to every 200 rows, and explain the difference.
4. Switch to IDENTITY in a separate variant and inspect insert batching.
5. Test a workload interleaving writes of two entities to observe order_inserts.
6. Update multiple managed entities and inspect order_updates together with version.
7. Trigger a constraint error after several flushes and verify the database after rollback.
8. Explain why saveAll, logging many INSERTs, and allocationSize 50 are all insufficient to prove batching happened.

After this practice, you should be able to distinguish settings that allow batching, conditions that actually produce batches, and evidence showing batches were executed by the driver.
