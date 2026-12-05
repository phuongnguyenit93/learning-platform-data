# Batch Operations, Transactions, and Performance Must Be Verified per Store

A call to `saveAll(items)` accepts multiple entities, yet the method name alone does not prove the system sends a single statement, uses JDBC batching, creates one transaction for the entire business operation, or achieves better performance than every alternative.

In Spring Data Commons, repository contracts describe operations over the domain and their results. The storage module, provider, driver, transaction configuration, and data model determine how those operations execute.

This lesson belongs to the **CRUD Contract** chapter of the `SPRING_DATA_COMMONS` module. The goal is to distinguish the layers of batch processing, choose transaction boundaries according to business requirements, and know what to verify before drawing conclusions about atomicity or performance.

## 1. Concepts to Distinguish

| Concept | Example | What it describes |
| --- | --- | --- |
| Multi-element API | `saveAll(entities)` | A repository call accepting multiple entities |
| Application chunking | Processing 200 rows per batch | How the application splits data and organizes work |
| Provider/driver batching | Sending multiple statements via a batch mechanism | How communication with the store is reduced or grouped |
| Store bulk command | Conditional update/delete command or bulk write API | How the storage technology processes multiple changes |
| Transaction | One commit/rollback unit | Atomic boundary across supported resources and configuration |

These concepts can combine, but they are not synonymous.

Illustrative example:

```text
One job:                   5,000 rows
Application chunk:         200 rows/pass
JDBC batch size:           32 statements, if supported and enabled
Transaction boundary:      entire job or per chunk, depending on design
```

These numbers only illustrate the distinctions. They are not measured optimal settings.

One chunk can contain multiple driver batches. One transaction can span multiple chunks. Nor does a bulk command automatically create a transaction across all related data.

## 2. What Does Commons Guarantee Through the CRUD Contract?

Relevant signatures:

```java
<S extends T> Iterable<S> saveAll(Iterable<S> entities);

void deleteAll(Iterable<? extends T> entities);

void deleteAllById(Iterable<? extends ID> ids);

void deleteAll();
```

`saveAll` requires a non-`null` input containing no `null` entities. A successful result holds the saved entities, matching the input element count per the contract. Always use the returned instances because saving can change instances or state.

The contract also includes error conditions such as optimistic locking when applicable. It does not specify a universal SQL plan or network round-trip count across all modules. [CrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html)

With `ListCrudRepository`, the corresponding multi-element methods return `List`. Changing this container type does not enable batching, set a transaction boundary, or turn the call into streaming.

### Guarantees You Should Not Infer

From a `saveAll` call alone, you cannot conclude:

- Every entity is processed by a single storage statement.
- Every entity is an insert or every entity is an update.
- Round-trip count equals one.
- Operations across the entire job sit inside one transaction.
- Returning a result means outer transactions already committed.
- Callbacks, auditing, and versioning behave identically to every other bulk API.

Similarly, `deleteAll(entities)` does not universally mean a single `DELETE ... WHERE id IN (...)` statement. A module may need to iterate over entities or perform extra work to satisfy its semantics.

## 3. One Call Crosses Multiple Layers

```mermaid
flowchart TD
    A["Job or service"] --> B["Split data and choose transaction boundary"]
    B --> C["Multi-element Repository API"]
    C --> D["Storage module implementation"]
    D --> E["Mapping, entity state, and appropriate callbacks"]
    E --> F["Provider or driver"]
    F --> G["Batch, command, and communication per config"]
    G --> H["Store executes changes"]
    H --> I["Flush, results, and commit or rollback"]
```

This is a diagram of responsibilities, not a fixed order for all callbacks. Some bulk paths differ from per-entity processing paths.

Different layers make different decisions:

| Layer | Example question |
| --- | --- |
| Application | If row 701 fails, are earlier rows kept? |
| Repository/module | Loop over entities, use batch insert, or use a bulk query? |
| Mapping | Is the entity new or existing? Are there versions or callbacks? |
| Provider/driver | Can statements batch? Are there parameter-count or message-size limits? |
| Store | Does atomicity apply at document, statement, or transaction level? |

To evaluate performance, you must know the actual execution path rather than counting Java method calls.

## 4. JPA Example: One Transaction for the Entire Import

The practical section uses Java 17 or later and JPA with the `jakarta.persistence` namespace. It assumes a compatible JPA module, datasource, transaction manager, and repository scanning are configured.

Each public type in the example goes in its own file.

### 4.1. Input Data and Domain

```java
public record ImportRow(String sourceKey, String label) {

    public ImportRow {
        if (sourceKey == null || sourceKey.isBlank()) {
            throw new IllegalArgumentException(
                    "sourceKey must not be blank");
        }
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException(
                    "label must not be blank");
        }
    }
}
```

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "catalog_items")
public class CatalogItem {

    @Id
    @GeneratedValue
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, unique = true)
    private String sourceKey;

    private String label;

    protected CatalogItem() {
    }

    public CatalogItem(String sourceKey, String label) {
        this.sourceKey = sourceKey;
        this.label = label;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getSourceKey() {
        return sourceKey;
    }

    public String getLabel() {
        return label;
    }
}
```

Repository:

```java
import org.springframework.data.repository.ListCrudRepository;

public interface CatalogItemRepository
        extends ListCrudRepository<CatalogItem, Long> {
}
```

The example creates a new entity for each row. It does not look up existing entities by `sourceKey` to update them. The unique constraint prevents two records with the same key in the corresponding schema setup; it does not turn the import into an upsert or an automatic retry mechanism.

### 4.2. Service Setting the Unit of Work

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AtomicCatalogImporter {

    private final CatalogItemRepository items;

    public AtomicCatalogImporter(CatalogItemRepository items) {
        this.items = items;
    }

    @Transactional
    public List<CatalogItem> importAll(List<ImportRow> rows) {
        if (rows == null || rows.stream().anyMatch(row -> row == null)) {
            throw new IllegalArgumentException(
                    "Row list must be valid");
        }

        List<CatalogItem> entities = rows.stream()
                .map(row -> new CatalogItem(
                        row.sourceKey(), row.label()))
                .toList();

        return items.saveAll(entities);
    }
}
```

With an appropriate JPA transaction manager, a call from another bean through the service proxy can start or join a transaction spanning this method. In Spring Data JPA, inherited CRUD operations carry transaction settings from the base implementation; an outer transaction can determine the effective boundary. [Spring Data JPA — Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html)

If an error triggers rollback under the configured rules, changes inside the same transaction are not committed per individual entity.

However, `@Transactional` does not solve every case:

- The method might join an already-existing outer transaction.
- Rollback rules must match the application's exception types.
- Work sent to a system outside the transaction does not automatically roll back with the database.
- An object instantiated directly with `new` does not receive the service bean's transaction advice.

The class name `AtomicCatalogImporter` expresses intent in this JPA configuration. Real atomicity must be verified against the transaction manager, participating resources, and how the method is invoked.

### 4.3. Errors Can Appear at Flush or Commit

In JPA, many changes can be held in the persistence context before being sent to the database. Consequently, a unique constraint error may appear during flush or transaction commit rather than right on the `saveAll` line.

A log statement at the end of the method body does not prove an outer transaction already committed. When verifying, the caller must wait for the corresponding transaction boundary to finish and re-read from an independent context.

If the method joins an outer transaction, its normal return happens even earlier than that outer transaction's commit.

## 5. Splitting Chunks Does Not Split Transactions Automatically

Consider a service with a transaction spanning the entire loop:

```java
@Transactional
public void importManyChunks(...) {
    // For each chunk:
    // items.saveAll(chunk);
}
```

If repository calls join the existing transaction, all chunks still belong to the same physical transaction. Splitting the list only changes how the application processes data.

Distinguish three designs:

| Design | Commit scope | When a later chunk fails |
| --- | --- | --- |
| One transaction for the whole job | Entire job | Changes in the transaction roll back together if rules require |
| One separate transaction per chunk | Each chunk | Previously committed chunks remain |
| No suitable multi-operation transaction | Per unit the store supports | Partial success state may occur |

Chunk size is a data-organization decision. Transaction propagation and placement decide how calls join or start transactions.

## 6. JPA Example: Committing Each Chunk Independently

If business rules accept incremental progress commits, you can separate a dedicated chunk-writing bean.

### 6.1. Bean Responsible for One Chunk

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CatalogChunkWriter {

    private final CatalogItemRepository items;

    public CatalogChunkWriter(CatalogItemRepository items) {
        this.items = items;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public int writeChunk(List<ImportRow> rows) {
        List<CatalogItem> entities = rows.stream()
                .map(row -> new CatalogItem(
                        row.sourceKey(), row.label()))
                .toList();

        return items.saveAll(entities).size();
    }
}
```

### 6.2. Orchestrating Bean Calling Through Proxy

```java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class CatalogImportJob {

    private final CatalogChunkWriter writer;

    public CatalogImportJob(CatalogChunkWriter writer) {
        this.writer = writer;
    }

    public long importInChunks(
            List<ImportRow> rows, int chunkSize) {

        if (rows == null) {
            throw new IllegalArgumentException(
                    "Row list must not be null");
        }
        if (chunkSize < 1) {
            throw new IllegalArgumentException(
                    "chunkSize must be greater than 0");
        }

        long committed = 0;

        for (int start = 0; start < rows.size();) {
            int end = start
                    + Math.min(chunkSize, rows.size() - start);

            List<ImportRow> chunk =
                    List.copyOf(rows.subList(start, end));

            committed += writer.writeChunk(chunk);
            start = end;
        }

        return committed;
    }
}
```

In the example, `CatalogChunkWriter` is a separate injected bean, so calls go through the transaction proxy. `REQUIRES_NEW` requests an independent transaction when supported by infrastructure, and may suspend an outer transaction if one exists. Resources, connection pools, and the transaction manager must accommodate that execution style. [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)

When `writer.writeChunk(...)` returns successfully through the proxy, the chunk's new transaction has completed successfully. If a later chunk fails, earlier chunks are not automatically rolled back by that failure.

### What the Example Does Not Provide Out of the Box

- The `committed` counter lives only in memory, not as a durable checkpoint.
- When an exception escapes, the method does not return a job success report.
- Data committed before the failure may still remain when the job is rerun.
- Accepting a full `List<ImportRow>` is not constant-memory input streaming.
- If input data has an error in a later chunk, earlier chunks may already have committed.

An import system requiring recovery after failure typically needs a job ID, chunk status, idempotency keys, or a business-appropriate upsert policy.

Do not move the chunk-writing method into the same class, call `this.writeChunk(...)`, and assume the new propagation still applies. Under the standard proxy model, self-invocation does not pass through a proxy the way the two-bean example does.

## 7. JPA: Distinguishing `saveAll`, Flush, and JDBC Batching

### 7.1. `flush` Is Not `commit`

Inside a configured JPA transaction, you may see the pattern:

```java
// Inside a configured JPA transaction:
items.saveAll(chunk);
entityManager.flush();
entityManager.clear();
```

Meaning:

| Operation | Role |
| --- | --- |
| `saveAll` | Saves according to repository semantics and entity state |
| `flush` | Synchronizes pending persistence-context changes to the database |
| `clear` | Detaches managed entities from the persistence context |
| `commit` | Completes the transaction and confirms changes per transaction mechanism |

Flushing can surface database errors earlier, yet the transaction can still roll back afterward. Clearing also does not commit data.

Flush before clearing when pending changes still need writing. Also understand that `clear` affects that entire persistence context, not just one local list.

If the caller keeps holding all entities in large collections, `clear` does not free all application memory. It only handles the portion tied to state managed by the persistence context.

### 7.2. `saveAllAndFlush` Does Not Create a Bulk Insert

`JpaRepository` has dedicated APIs like `flush` and `saveAllAndFlush`. They provide change-synchronization capability, not a promise to turn every entity into a multi-row insert statement.

You can use flush to control synchronization timing or surface errors, yet flushing after every single entity can forfeit work-grouping opportunities. Measure under actual configuration.

### 7.3. Hibernate Batching Has Specific Conditions

If the application uses Hibernate, you can test an illustrative configuration:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=32
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

These are provider settings in a Boot application, not shared Commons properties. The value 32 is an experimental starting point, not an optimal value for every workload.

Batching capability also depends on statement type, mapping, ID strategy, provider version, and driver. The Hibernate 6.6 documentation notes that the `IDENTITY` ID-generation strategy disables Hibernate's normal insert batching for those entities. Merely adding `batch_size` does not satisfy that prerequisite. [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/)

Do not change an ID strategy just to enable a property while ignoring schema, compatibility, and business behavior.

### 7.4. SQL Logs Do Not Equal Network Round-Trips

A driver batch can contain multiple statements while a logging tool prints each statement individually. Conversely, a single repository call can issue extra queries to determine state or load data.

Inspect appropriate metrics such as batch execution counts, driver activity, database time, and actual round-trips. Counting SQL log lines alone is not enough to conclude batching is effective.

## 8. Bulk Delete/Update Can Change Entity Semantics

### 8.1. Commons APIs vs. JPA-Specific APIs

Similar method names do not carry the same execution contract:

| Example method | Contract source |
| --- | --- |
| `deleteAll(entities)` | Shared CRUD |
| `deleteAllById(ids)` | Shared CRUD |
| `deleteAllInBatch(entities)` | JPA-specific API |
| `deleteAllByIdInBatch(ids)` | JPA-specific API |
| Custom declared update/delete query | Module-specific query and configuration |

The Javadoc for `deleteAllInBatch(Iterable)` notes that the operation uses a single query, can leave the persistence context out of sync with the database, does not apply JPA cascades, and does not trigger JPA lifecycle events like the corresponding entity path. [JpaRepository API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/JpaRepository.html)

Therefore, switching from entity-based deletion to bulk delete requires re-evaluating:

- Associations relying on cascades or orphan handling.
- Entity callbacks and listeners.
- Auditing fields or behaviors tied to the execution path.
- Version checks and concurrency conflicts.
- Entities currently held in the persistence context.

### 8.2. Do Not Use "Faster" as an Excuse to Ignore Result Differences

A bulk approach with fewer queries that skips behavior the application needs is not business-equivalent.

For example, suppose the application relies on a callback when an entity is deleted. A conditional delete query does not automatically run that callback for every deleted row.

If you need to process many rows with a bulk query and still emit business events, design the corresponding event-generation path instead of assuming the method name implies it.

### 8.3. Auditing and Optimistic Locking Must Be Verified per Write Path

Having auditing or version annotations on the domain does not prove every bulk API updates fields and checks versions like `save`.

When changing the execution path, directly verify version conditions in the operation, behavior on stale versions, and callback/listener behavior. This is part of correctness verification, not merely benchmarking.

## 9. MongoDB: Bulk Write Does Not Equal a Multi-Document Transaction

MongoDB provides single-document atomicity for corresponding write operations. A task modifying multiple documents must be evaluated separately if it requires all-or-nothing success. [MongoDB — Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/)

### 9.1. Transaction Prerequisites Must Be Configured

In Spring Data MongoDB, multi-operation transactions require infrastructure such as `MongoTransactionManager`, sessions, and a MongoDB deployment capable of supporting the required transactions.

The Spring Data MongoDB documentation states that transaction support is not enabled merely by having repositories; an appropriate transaction manager is needed in the application context. [Spring Data MongoDB — Sessions & Transactions](https://docs.spring.io/spring-data/mongodb/reference/mongodb/client-session-transactions.html)

A `@Transactional` annotation using the wrong manager or an unsupported deployment does not create the desired guarantee.

### 9.2. Bulk APIs Have Distinct Semantics

`MongoOperations.bulkOps(...)` provides `BulkOperations` to group insert/update/remove operations and execute them via `execute()`.

This API has its own limits. Its Javadoc states that operations requiring per-operation results, such as optimistic locking via `@Version`, are not supported on that bulk path. Do not assume `bulkOps` is an equivalent drop-in replacement for every versioned repository `save`. [BulkOperations API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/BulkOperations.html)

### 9.3. Ordered and Unordered Are Not Two Isolation Levels

In bulk writes, ordered and unordered relate to execution order and error handling across operations. Ordered typically stops on the first error; unordered lets remaining operations continue under supported semantics.

When executing inside a transaction, you must also consider transaction rules and errors. Even choosing ordered does not automatically roll back prior writes outside a multi-document transaction. [MongoDB — Bulk Write Operations](https://www.mongodb.com/docs/manual/core/bulk-write-operations/)

Do not equate "executed in order" with "atomic for the entire list."

## 10. Reactive Flows Need Pipeline Transaction Boundaries

With reactive repositories, `saveAll` returns a publisher. Execution work is tied to subscription and pipeline lifecycle, not merely when the Java method constructs and returns the publisher.

In a configured reactive store and transaction manager, you can use `TransactionalOperator` to wrap a publisher:

```java
// Illustrative pipeline fragment in a suitable reactive flow:
Flux<T> persisted = reactiveRepository.saveAll(entities);
return persisted.as(transactionalOperator::transactional);
```

`TransactionalOperator` is the transaction-management abstraction for reactive code. Infrastructure and resources must support the corresponding transactions. [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)

Do not call `subscribe()` inside a service and return "done" on another thread. Let the caller observe pipeline completion/error and transaction boundaries.

Operators for concurrency, subscription counts, cancellation, and retries can affect how work executes. Do not carry synchronous thread-bound JPA transaction assumptions directly into reactive code merely by changing return types.

## 11. Partial Success, Retries, and Idempotency

A chunk-commit design or a non-transactional bulk write can leave partial success behind.

Before adding retries, answer:

| Question | Reason |
| --- | --- |
| Did operations before the error already commit? | Avoid repeating a change that already took effect |
| Can completed chunks or rows be identified? | Need to resume work from grounded state |
| Which key does retry use? | Need to distinguish duplicate requests from fresh data |
| Is the write an insert, update, upsert, or increment? | Operations differ in safe repeatability |
| Can database results and checkpoints diverge? | Commit can succeed before connection drops prior to saving progress |
| Can callbacks or events fire multiple times? | Need deduplication policies across involved layers |

In the lesson's example, creating a new `CatalogItem` with the same `sourceKey` on retry can hit the unique constraint. The constraint detects duplicates, yet does not make the whole job idempotent by itself.

Incrementing a counter is also not automatically safe to rerun after an error with unknown outcome. "Retry on exception" must be designed alongside operation semantics.

Do not catch all errors and report the input row count as the succeeded row count. Reports should distinguish requested, attempted, committed, and failed counts according to the chosen execution model.

## 12. What Must Be Verified per Store?

| Aspect | JPA | MongoDB | Reactive or other modules |
| --- | --- | --- | --- |
| Atomicity | Transaction manager, participating resources, and propagation | Session, transaction manager, and deployment capability | Store's manager and protocol, pipeline lifecycle |
| Write path | Persist/merge, mapping, flush | Save/insert/update or bulk API | How the module and driver execute the publisher |
| Grouping operations | Provider, driver, ID strategy | Bulk mode, command size, and driver | Corresponding batching, concurrency, and backpressure |
| In-memory state | Persistence context and references held by application | List size, mapping, and returned data | Buffers, concurrency level, and subscription count |
| Callbacks/auditing/version | Entity path vs. bulk query | Repository/template/bulk API in use | Module capabilities and operation path |
| Mid-way failures | Flush/commit, rollback, and separate transactions | Operation error, bulk error, and transaction error | Error/cancel/retry with transaction boundaries |

The table is a checklist of questions, not a matrix claiming every store provides the same level of support. When switching stores, re-verify behavior instead of keeping assumptions measured on an older store.

In particular, strong results on an embedded database do not prove identical performance or transaction mechanics in another deployment environment.

## 13. Design Correctness Verification Before Measuring Speed

### 13.1. Inject Failures Under Control

In a practice project with reproducible data, test scenarios such as:

- Input error before the first operation.
- Unique constraint failure in the middle of the list.
- Stale version when updating an entity with optimistic locking.
- Failure occurring at flush or commit.
- A later chunk failing after an earlier chunk already committed.
- Bulk operation failure in ordered and unordered modes per store.
- Retrying after a partial success.

After each case, re-read state from a suitable independent context or connection. Do not inspect only the entity list kept in memory.

### 13.2. Confirm Boundaries Through Actual Outcomes

If the design requires job-wide atomicity, verify state after rollback under the chosen transaction boundary.

If the design requires per-chunk commits, verify earlier chunks kept their data and the failed chunk follows policy. Do not assert that the entire job must remain empty under that model.

A test that adds its own enclosing transaction can alter behavior compared to the real job. Know which transaction the test participates in and when commit actually occurs.

### 13.3. Keep Comparison Conditions Equivalent

When comparing `saveAll` against a `save` loop, keep transaction boundaries equivalent. Comparing an option that starts a transaction per call against one using a single shared transaction measures multiple differences at once.

Similarly, do not compare an entity path with callbacks/versioning against a bulk path that dropped those behaviors and conclude the two are equivalent from timing alone.

## 14. Measure Performance with Explainable Criteria

| Metric group | What to record |
| --- | --- |
| Environment | Module, provider, driver, store versions, and relevant settings |
| Data | Entity count, entity size, insert/update ratio, and associations |
| Transactions | Commit scope, isolation, propagation, and resource hold duration |
| Access cost | Statement/command count, batch execution, and relevant round-trips |
| Latency | Total time caller waits until the desired boundary completes |
| Resources | Heap, GC, connection pool, locks, and CPU for the workload |
| Correctness | Post-commit data, failure counts, callbacks/version, and retryability |

Measure variable parameters individually, such as chunk size, driver batch size, and concurrency. A larger chunk can lower overhead while increasing memory, lock hold time, or rollback cost.

For synchronous JPA, measure around the proxy call and proper transaction boundaries rather than placing a timer inside the method body before commit. For reactive flows, wait for pipeline completion and account for the transaction operator's placement.

Run warm-ups and repeated measurements as needed to avoid concluding from a single run. Use workloads representative of the target, keep environment conditions describable, and verify data integrity after each variant.

Do not publish a "times faster" ratio without measured data and accompanying conditions. This lesson does not report benchmark figures from a specific project.

## 15. Reinforcement Exercises

### Scenario A: `saveAll` Means JDBC Batching Is Definitely Active

An application calls `saveAll` for 1,000 entities without checking the provider, driver, and ID strategy.

**Explanation:** That is a call accepting multiple entities. To conclude JDBC batching is active, inspect the configuration, prerequisites, and actual activity of the JPA infrastructure in use.

### Scenario B: 100 Rows per Chunk Means Every 100 Rows Commit

A service has `@Transactional` wrapping a loop that calls the repository chunk by chunk.

**Explanation:** All chunks can participate in the outer transaction. Splitting data does not automatically create new transactions.

### Scenario C: Replacing Per-Entity Delete with Bulk Delete

The development team sees fewer queries and treats the new approach as equivalent.

**What to verify:** Do cascades, callbacks, auditing, versioning, and persistence-context state still meet business requirements?

### Scenario D: Ordered MongoDB Bulk Is Atomic Across the Whole List

A bulk write stops after a failing operation, yet earlier operations already wrote successfully outside a multi-document transaction.

**Explanation:** Ordered controls execution order and stopping on error. It does not create rollback across the entire list by itself.

### Scenario E: Chunks Already Committed Before the Job Reruns

The application stores progress only in a local variable and retries the whole import after an error.

**What must be designed:** Durable state, request-identification keys, idempotency, and reconciliation with committed data. An in-memory counter is not enough to recover accurately.

When using batch operations, define business boundaries, error semantics, and required entity behaviors first. Only then choose the API, transactions, and batching/bulk techniques, and verify both correctness and performance on the real store.
