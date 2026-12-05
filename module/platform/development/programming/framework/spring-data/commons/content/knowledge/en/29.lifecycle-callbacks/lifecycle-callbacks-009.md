# Repository/Template Operation Scope That Triggers Callbacks

## 1. Purpose and Scope

In the **Lifecycle and Callbacks** chapter of the **Spring Data Commons** module, this lesson answers the question: does a specific data-access operation actually pass through entity callbacks?

After this lesson, you should be able to:

- Classify entity save operations, entity reads, and direct query-based updates.
- Explain why both repositories and templates can pass through callbacks.
- Identify bypass paths when using modifying queries, custom mappers, or direct drivers.
- Distinguish callbacks from a write operation from callbacks triggered by a verification read.
- Verify scope by store, result type, and synchronous/reactive API.

The key principle is that **callbacks bind to the store's processing path**, not automatically to every method named `save`, `update`, `find`, or `delete`.

Spring Data Commons provides the callback mechanism, while store modules determine checkpoints and invocation behavior. The [Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html) documentation describes callback integration by entity type and the separation between synchronous and reactive APIs.

## 2. Follow the Execution Path Rather Than Just Method Names

An entity write path typically has this shape:

```text
repository.save(entity)
    -> repository implementation
    -> store entity operation
    -> BeforeConvert
    -> map write data
    -> BeforeSave
    -> driver writes data
    -> AfterSave
```

A template can enter directly into the middle of this processing path:

```text
template.save(entity)
    -> store entity operation
    -> same module-supported checkpoints
```

Therefore, "only repositories trigger callbacks" is a misconception. At the same time, you must not conclude "every template call triggers callbacks," because templates also offer count APIs, query-based updates, or collection access.

Another update path might look like:

```text
template.update(query, updateDefinition)
    -> map field names and values of query/update
    -> driver executes update
    -> returns affected record count
```

This path does not necessarily have a full entity to pass through write callbacks.

Using mapping metadata or custom converters when processing query values also does not prove that `EntityCallback` was invoked. Type conversion and entity lifecycle are two distinct mechanisms.

## 3. Classify Operations Before Building a Callback Matrix

| Operation Group | Input or Output Data | Callbacks to Consider |
| --- | --- | --- |
| Write a single entity via store-supported API | Domain object to convert to write data | BeforeConvert, BeforeSave, AfterSave |
| Read and materialize domain object | Entity constructed from document/row | AfterConvert |
| Standard store count or exists | Count or boolean | No per-record entity to run read callbacks on |
| Update via query and update values | Predicate plus Update/SQL | Does not inherently run entity write callback chain |
| Delete | Entity, ID, or predicate depending on API | Store-specific delete mechanism |
| Projection, DTO, or scalar | Result type may differ from domain type | Depends on mapping and actual type |
| Bulk/batch | Multiple operations, potentially spanning groups above | Must classify each operation |
| Native driver or direct SQL access | Data below the entity layer | Does not automatically pass through Spring Data entity callback infrastructure |

This table is a way to ask questions, not a guarantee that all stores share the same callback set.

Also distinguish database-computed counts from loading entities into the application and calling `list.size()`. The second case involves an entity read and may have executed read callbacks before counting in memory.

## 4. MongoDB: Which Paths Do Repositories and Templates Have?

The examples below assume domain entities and synchronous MongoDB callbacks registered in actual infrastructure.

| Operation | Expected Callback Scope |
| --- | --- |
| `MongoRepository.save(entity)` via standard implementation | Write callback chain of the entity save path |
| `MongoTemplate.insert(entity)` or `save(entity)` | Write checkpoints integrated by the template |
| `findById` or `findOne` with result materialized into domain object | AfterConvert for loaded object and type-compatible callbacks |
| `findAll` returning domain objects | Read callbacks while materializing results |
| Standard `count`, `exists` | Does not run AfterConvert per document just to compute count or boolean |
| `updateFirst`, `updateMulti` with Query and UpdateDefinition | No BeforeConvert/BeforeSave/AfterSave chain of an entity save |
| Native `MongoCollection` | Does not automatically invoke Spring Data entity callbacks |
| Aggregation or projection | Inspect result type and specific mapping path |

The [MongoDB Lifecycle Events and Entity Callbacks](https://docs.spring.io/spring-data/mongodb/reference/mongodb/lifecycle-events.html) documentation describes checkpoints during write and data materialization.

For `updateFirst` and `updateMulti`, `MongoTemplate` source in branch 4.5.x shows a path mapping query/update and calling the driver, distinct from the entity save chain. See [MongoTemplate 4.5.x](https://github.com/spring-projects/spring-data-mongodb/blob/4.5.x/spring-data-mongodb/src/main/java/org/springframework/data/mongodb/core/MongoTemplate.java).

### 4.1. Having `entityClass` Does Not Mean Having an Entity Instance

The call:

```java
template.updateFirst(query, update, Customer.class);
```

takes `Customer.class` to determine metadata, collection, and how to map fields. It does not mean the framework must read each `Customer` from the database and invoke callbacks before updating.

This is the difference between **knowing the entity type** and **executing an entity instance's lifecycle**.

### 4.2. Do Not Treat a Read Callback as Proof of a Write Callback

If you run:

```text
updateFirst(...)
findById(...)
```

the read callback observed in the second step does not prove the update step ran write callbacks.

Similarly, an API combining an update with returning an object may include a result-mapping step. Separate the question "does it materialize the result?" from "does it use the entity save chain?".

### 4.3. Delete Must Be Examined Separately

Do not treat `BeforeSave` as a callback "before every database change", including deletes.

A store may provide query-based delete events or aggregate delete callbacks. Having `BeforeDeleteEvent` in one API does not prove every delete callback interface exists in other stores.

## 5. Bulk Is Not a Single Uniform Lifecycle

Two assumptions to avoid:

```text
bulk -> always skips all callbacks
bulk -> always runs callbacks like single-entity save
```

You must distinguish operations inside the batch.

Specifically: MongoDB's `DefaultBulkOperations` implementation in branch 4.5.x invokes callbacks for insert/replace paths that have a source object, whereas query-based update/upsert paths use a different write model. See [DefaultBulkOperations 4.5.x](https://github.com/spring-projects/spring-data-mongodb/blob/4.5.x/spring-data-mongodb/src/main/java/org/springframework/data/mongodb/core/DefaultBulkOperations.java).

Therefore, when inspecting a batch, explicitly note:

| Component in Batch | Question to Answer |
| --- | --- |
| Insert domain object | Are BeforeConvert and appropriate write callbacks present? |
| Replace with domain object | Is the replacement processed through entity callbacks? |
| Update with Query/Update | Is there a source entity or only update descriptors? |
| Remove by query | Which delete mechanism exists, and what data is provided? |

Callback timing can also differ from thinking "everything only runs at execute": in the referenced implementation, pre-conversion handling for inserts can happen when adding the operation.

When a batch partially fails, inspect actual results and error flows before inferring post-write callback counts.

`BulkOperations` also has other limitations compared to single operations, such as features requiring per-operation results. See [BulkOperations API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/BulkOperations.html). Do not pick bulk solely because it looks like fewer method calls.

## 6. JDBC: Aggregate Operations and Direct Queries

Spring Data JDBC has an aggregate root lifecycle across supported operations.

| Operation Path | Scope to Consider |
| --- | --- |
| Repository save or `JdbcAggregateTemplate` saving aggregate | Callbacks of the aggregate save process |
| Reading aggregate via default mapping | Callback after constructing the aggregate |
| SELECT in `@Query` using default mapping | May participate in read callbacks via the module's mapping path |
| `@Modifying` with UPDATE/DELETE | Executes directly; no corresponding entity callbacks |
| Custom RowMapper or ResultSetExtractor via query customization | Does not automatically preserve default callback/event chain |
| Direct access via JdbcTemplate | Does not automatically become an aggregate lifecycle operation |

The [JDBC Lifecycle Events](https://docs.spring.io/spring-data/relational/reference/jdbc/events.html) documentation defines callbacks/events per aggregate root and distinguishes save/delete paths from query methods.

### 6.1. Do Not Misread "Queries Have No Callbacks"

Be explicit about callback type and query type:

- SELECTs that materialize aggregates via supported mapping can pass through read callbacks.
- Direct UPDATE/DELETE does not mean each affected aggregate is loaded to run write/delete callbacks.
- A query returning a count does not materialize all counted aggregates.

Thus, do not use modifying-query limitations to conclude every `@Query` SELECT skips `AfterConvert`.

### 6.2. Custom Mappers Change Read-Path Responsibility

Spring Data JDBC allows custom `RowMapper` or `ResultSetExtractor`. Documentation states that using these customization hooks on a query disables the default entity callbacks and lifecycle events chain for result mapping; custom mapping can integrate manually if needed.

Additionally, modifying queries execute directly against the database, so auditing does not automatically update fields if the query does not handle them. See [JDBC Query Methods](https://docs.spring.io/spring-data/relational/reference/jdbc/query-methods.html).

The takeaway is that keeping return type `Customer` is not enough to prove the same mapping pipeline is preserved. How that object is constructed also determines whether callbacks are invoked.

## 7. R2DBC: Distinguishing Entity Operations from Modifying Queries

R2DBC uses reactive entity callbacks, including checkpoints before conversion, before save, after save, and after reading an entity. See [R2DBC EntityCallbacks](https://docs.spring.io/spring-data/relational/reference/r2dbc/entity-callbacks.html).

Two update approaches must be distinguished:

```text
Entity-based update:
entity -> before-convert/before-save callbacks -> write -> after-save callback

Query-based update:
query + update values -> SQL UPDATE -> affected row count
```

A repository method using `@Modifying` and `@Query` does not automatically materialize affected entities.

Sample declaration for an R2DBC repository with existing model and schema:

```java
import reactor.core.publisher.Mono;

import org.springframework.data.r2dbc.repository.Modifying;
import org.springframework.data.r2dbc.repository.Query;
import org.springframework.data.repository.query.Param;

@Modifying
@Query("UPDATE customers SET name = :name WHERE id = :id")
Mono<Integer> renameDirectly(
        @Param("id") Long id,
        @Param("name") String name);
```

This is a method declaration inside a repository interface. The returned number is the count of affected rows, not entities that passed through callbacks.

The [R2DBC Modifying Queries](https://docs.spring.io/spring-data/relational/reference/r2dbc/query-methods.html#r2dbc.modifying-queries) documentation explicitly states that modifying queries do not invoke events/callbacks; auditing fields are also not automatically updated unless the query updates them.

### 7.1. An Unsubscribed Publisher Does Not Prove the Operation Executed

With the R2DBC API, statements are actually sent when the publisher is subscribed. See [Persisting Entities](https://docs.spring.io/spring-data/relational/reference/r2dbc/entity-persistence.html).

A test that only creates a publisher and then reads callback counters may not have executed any operation yet.

When testing, await pipeline completion or observe its error. Do not add a separate `subscribe()` inside a callback just to make counters "seem to run", as that can detach work from the persistence pipeline.

### 7.2. Right Callback Type

Synchronous MongoDB callbacks do not run in place of `ReactiveMongoTemplate` callbacks. Synchronous JDBC callbacks also do not replace R2DBC callbacks even when working against a relational database.

When a callback does not run, verify package/interface and API style before concluding the store skipped the checkpoint.

## 8. Query Results Affect Read Callback Scope

### 8.1. Domain Objects vs. Scalar Results

Reading an entity via the default mapper differs from reading a number or boolean:

```text
SELECT columns to construct Customer
    -> domain object exists to evaluate read callbacks

SELECT COUNT(...)
    -> numeric result
    -> no individual Customer instances to run AfterConvert on
```

Do not treat `AfterConvert<Customer>` as an automatic filter applied to every count or existence check.

If tenant scoping or data access conditions are query requirements, express them in the appropriate query path. Modifying objects after reading does not replace count/exists predicates.

### 8.2. DTOs and Projections

A callback with generic type `Customer` does not automatically apply to every DTO containing some `Customer`-like properties.

With projections, determine:

- Does the store build the domain object first or map directly to the result type?
- Which object type is passed to the callback?
- Is the callback's generic type compatible with that object?
- Does custom mapping alter default behavior?

Do not assert that all projections run or all projections skip callbacks. Inspect the specific projection type and implementation.

### 8.3. Pagination and Streams

A `Page<Customer>` can be built from a content query and a count query. Entity read callbacks do not automatically run for rows that are only counted.

With `Slice`, streams, or reactive queries, extra reads, prefetching, or stream cancellation can occur. Therefore, the final count of objects seen by the consumer is not always sufficient to deduce materialization counts.

Place observation at the callback layer itself if the goal is measuring callback invocation counts, rather than inferring from displayed element counts.

## 9. MongoDB Example: Counting Callbacks per Operation

The following example uses Java 17 or newer. It is intended for a standalone practice environment already configured with MongoDB, repositories, and component scanning. The classes are separate declarations in the same package.

The goal is observing the **execution path**, not building a production monitoring mechanism.

### 9.1. Model and Repository

```java
package com.example.callbackscope;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("callback_customers")
public record CallbackCustomer(
        @Id String id,
        String name) {
}
```

```java
package com.example.callbackscope;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface CallbackCustomerRepository
        extends MongoRepository<CallbackCustomer, String> {
}
```

### 9.2. Probe with Explicit Generic Type

```java
package com.example.callbackscope;

import java.util.concurrent.atomic.AtomicInteger;

import org.bson.Document;
import org.springframework.data.mongodb.core.mapping.event.AfterConvertCallback;
import org.springframework.data.mongodb.core.mapping.event.AfterSaveCallback;
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.data.mongodb.core.mapping.event.BeforeSaveCallback;
import org.springframework.stereotype.Component;

@Component
public class CallbackProbe
        implements BeforeConvertCallback<CallbackCustomer>,
                   BeforeSaveCallback<CallbackCustomer>,
                   AfterSaveCallback<CallbackCustomer>,
                   AfterConvertCallback<CallbackCustomer> {

    private final AtomicInteger beforeConvert = new AtomicInteger();
    private final AtomicInteger beforeSave = new AtomicInteger();
    private final AtomicInteger afterSave = new AtomicInteger();
    private final AtomicInteger afterConvert = new AtomicInteger();

    @Override
    public CallbackCustomer onBeforeConvert(
            CallbackCustomer entity, String collection) {

        beforeConvert.incrementAndGet();

        String name = entity.name();

        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                    "name must not be blank");
        }

        return new CallbackCustomer(entity.id(), name.strip());
    }

    @Override
    public CallbackCustomer onBeforeSave(
            CallbackCustomer entity,
            Document document,
            String collection) {

        beforeSave.incrementAndGet();
        return entity;
    }

    @Override
    public CallbackCustomer onAfterSave(
            CallbackCustomer entity,
            Document document,
            String collection) {

        afterSave.incrementAndGet();
        return entity;
    }

    @Override
    public CallbackCustomer onAfterConvert(
            CallbackCustomer entity,
            Document document,
            String collection) {

        afterConvert.incrementAndGet();
        return entity;
    }

    public Counts snapshot() {
        return new Counts(
                beforeConvert.get(),
                beforeSave.get(),
                afterSave.get(),
                afterConvert.get());
    }

    public void reset() {
        beforeConvert.set(0);
        beforeSave.set(0);
        afterSave.set(0);
        afterConvert.set(0);
    }

    public record Counts(
            int beforeConvert,
            int beforeSave,
            int afterSave,
            int afterConvert) {
    }
}
```

The counters use `AtomicInteger` to avoid losing individual updates. However, `reset` and `snapshot` do not form a consistent measurement across multiple concurrent operations. The scenario below must run sequentially with no other traffic sharing the probe.

### 9.3. Executing Each Operation Path Separately

The snippet below assumes the corresponding `repository`, `template`, and `probe` beans have been obtained:

```java
import java.util.Objects;

import org.bson.Document;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

// 1. Save entity.
probe.reset();

CallbackCustomer saved = repository.save(
        new CallbackCustomer("scope-demo-1", "  An  "));

System.out.println(probe.snapshot());

// 2. Read an existing entity.
probe.reset();

repository.findById(saved.id()).orElseThrow();

System.out.println(probe.snapshot());

// 3. Count and exists.
probe.reset();

repository.count();
repository.existsById(saved.id());

System.out.println(probe.snapshot());

// 4. Direct query-based update.
probe.reset();

Query byId = Query.query(
        Criteria.where("id").is(saved.id()));

template.updateFirst(
        byId,
        new Update().set("name", "  Binh  "),
        CallbackCustomer.class);

System.out.println(probe.snapshot());

// 5. Inspect raw document without reading through entity mapper.
Document raw = Objects.requireNonNull(
        template.getCollection("callback_customers")
                .find(new Document("_id", saved.id()))
                .first());

System.out.println(raw.getString("name"));
System.out.println(probe.snapshot());
```

The ID `scope-demo-1` is chosen as a string without ObjectId formatting so raw driver reads do not need to convert identifier types.

Assuming all operations succeed, a single callback bean as above, and no extra operations occur, the expected outcome is:

| Step | BeforeConvert | BeforeSave | AfterSave | AfterConvert |
| --- | --- | --- | --- | --- |
| Save one entity | 1 | 1 | 1 | 0 |
| FindById with one result | 0 | 0 | 0 | 1 |
| Standard count and exists | 0 | 0 | 0 | 0 |
| UpdateFirst by query | 0 | 0 | 0 | 0 |
| Read document via raw driver following update | Still 0 | Still 0 | Still 0 | Still 0 |

The `name` value in the raw document after update is expected to retain leading/trailing spaces: `"  Binh  "`. The normalization callback on the save path did not process this direct update.

This is why you must verify both callbacks and actual data. Merely seeing a new value in the database does not prove normalization or auditing ran.

The numbers in the table are expectations for the constrained scenario above, not an exactly-once guarantee for every operation, version, or configuration.

## 10. Repository Fragments and Custom Templates Can Change Scope

A method in a repository fragment can:

```text
A. Call template.save(entity)
B. Call template.updateFirst(query, update, Type.class)
C. Call the driver directly
```

All three can be exposed from the same repository interface, yet they do not share the same callback path.

If refactoring from A to B to reduce reads/writes, treat it as a lifecycle-behavior change in addition to a performance change.

Manually constructed templates must also be wired with appropriate callback infrastructure. A callback existing as a bean in a context does not prove every manually created template sees it.

When using multiple databases or multiple templates, document which instance each operation runs through. A probe working on the primary template does not verify the remaining template.

## 11. Conditions Required for a Callback to Have a Chance to Run

You can trace the chain of conditions:

```text
Right store and right sync/reactive API?
    -> Is callback registered with the active infrastructure?
    -> Does generic type match the actual object?
    -> Does the operation pass through the checkpoint?
    -> Was the stream/path actually executed?
    -> Is there a result/entity to process at that checkpoint?
```

A read callback not running when no entity is returned is not necessarily an error. A post-write callback not running when an error blocked the operation earlier also does not mean the callback lost registration.

Do not treat a lifecycle event name resembling a callback name as a substitute proof. Event listeners and entity callbacks have distinct integration mechanisms; event publication configuration must be kept distinct from callback configuration.

## 12. Implications for Auditing, Validation, and Data Invariants

If a rule lives only inside a callback, its protection scope equals the execution paths that actually invoke that callback.

For example:

- A name-normalization callback runs on entity save yet may be skipped by query-based updates.
- Callback-integrated auditing does not automatically update timestamps on modifying queries.
- Checks inside AfterConvert do not alter count or exists predicates.
- Native drivers can write data that Spring Data callbacks never observe.

When both entity saves and direct updates are needed, rules can be organized as follows:

1. Place shared business rules in an appropriate component.
2. Apply them explicitly on update paths that lack callbacks.
3. Use database constraints for conditions that must be enforced at the storage level.
4. Test different data paths with corresponding integration scenarios.

Do not work around this by arbitrarily calling a callback manually and assuming you recreated the store's entire pipeline. Callbacks may depend on checkpoints, ordering, returned entities, and data representations prepared by infrastructure.

Also do not use AfterSave as proof the transaction committed or as an exactly-once notification guarantee. Retries, repeated subscriptions, and error flows can change execution counts.

## 13. Building a Scope Matrix for a Real Application

A useful table identifies concrete APIs and mapping paths:

| Actual Operation | Store/API | Is There an Entity Instance? | Expected Checkpoint | Evidence to Collect |
| --- | --- | --- | --- | --- |
| Save customer | Standard repository save | Yes | Write callbacks | Probe and raw data |
| Rename by query | Template update | No full entity to save | Does not use entity save chain | Dedicated probe for update |
| Read details | Query returning domain type | Yes when found | Matching read callback | Result type and probe |
| Count results | Count query | Does not materialize entities | No per-record read callback | Dedicated count path |
| Batch import | Specific bulk operation | Depends on model | Per insert/replace/update | Test each branch and version |
| SQL with custom mapper | Customized JDBC query | Built by mapper | Does not preserve standard lifecycle by default | Custom mapper contract |

Before confirming a row, record the store version and callbacks under observation. If a conclusion rests on implementation details, keep the conclusion scoped to that version.

## 14. Practice Exercise

Pick one store in use and perform the following:

1. List the repository, template, and native API operations the application actually invokes.
2. Group them into entity operations, direct queries, domain-object reads, and scalar results.
3. Register a callback probe with an explicit generic type.
4. Test each operation separately without mixing writes with verification reads.
5. With reactive APIs, await publisher completion before reading observed results.
6. Test an intentional bypass path and explain how business rules are protected on that path.
7. If using bulk, custom mappers, or projections, add dedicated scenarios for each operation/result type.

The exercise meets the standard when you can describe **the execution path**, **which checkpoints are or are not invoked**, **the object types passing through callbacks**, and **the impact on actual data**, rather than relying only on repository or template names.