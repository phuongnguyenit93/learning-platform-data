# Limits by Store, Query Type, and Version

## 1. Scope of the scrolling abstraction

In the Spring Data Commons module, scrolling is part of batch-by-batch data reading. This lesson helps determine **which combinations actually work** when combining repositories, query types, projections, and library versions.

Commons defines shared contracts such as `Window<T>` and `ScrollPosition`; translating those contracts into queries belongs to the store module. Therefore, being able to import a Java type is not enough to conclude that every store's repository can execute that return type.

An implementation decision needs to explicitly record:

```text
Actual library version
+ store module and execution path
+ query type
+ offset or keyset
+ sort and returned data
+ database/driver capabilities
= scrolling scope to verify
```

For example, two methods both returning `Window<Account>` can still differ in support if one is derived from the method name while the other declares JPQL via `@Query`. This lesson does not treat an example running on JPA as a compatibility guarantee for MongoDB, JDBC, R2DBC, or Elasticsearch.

## 2. Distinguishing three questions that are often conflated

| Question | Required evidence | What cannot yet be concluded |
|---|---|---|
| Does the API exist? | Javadoc of the exact version has the needed classes and methods | The store implemented that execution path |
| Is the query combination supported? | Store documentation or integration verification with the exact repository signature | Correct results when nulls, colliding sort keys, or concurrent updates occur |
| Does the read approach fit business needs? | Verify ordering, consistency, memory, and job-continuation mechanism | Built-in snapshot or exactly-once processing guarantee |

Code can compile cleanly yet fail at repository initialization. An application can also start up and only fail when invoking the query or obtaining the position for the next window.

A first batch returning accurate data proves only a tiny fraction: continuation conditions typically only appear from the second batch onward.

## 3. Limits by store and execution path

The milestones below use versioned documentation for illustration. They do not confirm the version currently used in a specific project.

| Store/read path | Reference milestone | What can be used as a basis |
|---|---|---|
| Spring Data JPA | Branch 3.5 | Documentation states Scroll API for query methods, Query by Example, and Querydsl; while excluding string-based query methods and `@Procedure` |
| Spring Data MongoDB, template | API 4.1.0 | `MongoOperations.scroll(Query, Class)` returns `Window<T>`; this API has existed since MongoDB module 4.1 |
| Spring Data JDBC, string-based query | Branch 3.5 | Documentation states limitations of pagination and special parameters on string-declared SQL; do not infer from derived query capability to `@Query` |
| Spring Data R2DBC | Must check target version's read path | An API returning `Flux<T>` does not inherently prove repository `Window<T>` support or ability to store continuation positions |
| Spring Data Elasticsearch, query API | API 5.0.3 | Has `searchAfter` and point-in-time configuration; must be used per Elasticsearch's contract |

The JPA limitations in the table are described at [JPA 3.5 — Scrolling Large Query Results](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.scrolling). Do not apply this conclusion blindly to every future release.

### 3.1. MongoDB: documents missing a field are also an issue

For the MongoDB template, you must limit element counts and configure an appropriate position. With keyset, sort fields must have non-null values; documents missing the field do not satisfy this requirement either. The Javadoc explains that building continuation conditions with `$gt`/`$lt` comparisons does not handle that case as required by keyset. See [MongoOperations 4.1.0 — scroll](https://docs.spring.io/spring-data/mongodb/docs/4.1.0/api/org/springframework/data/mongodb/core/MongoOperations.html#scroll(org.springframework.data.mongodb.core.query.Query,java.lang.Class)).

Applications should not rely solely on the Java `Instant` type to assume every document has `createdAt`. Legacy data may not have been backfilled yet. For a data-export stream requiring keyset, normalize data beforehand or pick a sort key guaranteed to exist.

### 3.2. JDBC: declared SQL has its own limits

JDBC 3.5 documentation states that string-based queries do not support pagination and do not accept `Sort`, `PageRequest`, or `Limit` by rewriting queries automatically. When limits are needed, they must be expressed in SQL and bound with appropriate parameters. This illustrates why you cannot simply add special parameters to an arbitrary SQL string and expect the framework to transform it. See [JDBC 3.5 — Query Methods](https://docs.spring.io/spring-data/relational/reference/3.5/jdbc/query-methods.html).

This is a limitation of the stated query path, not a conclusion that all batched reading with JDBC is forbidden.

### 3.3. A store's mechanism is not synonymous with the Commons contract

Elasticsearch has `searchAfter` and point in time in the query API of version 5.0.3. Their existence shows the store has its own query continuation mechanism; it does not automatically make a `Window<T>` signature valid on an arbitrary repository. See [BaseQuery 5.0.3](https://docs.spring.io/spring-data/elasticsearch/docs/5.0.3/api/org/springframework/data/elasticsearch/core/query/BaseQuery.html).

Similarly, if using Redis, Cassandra, or another store, identify the actual repository/template APIs supported by documentation. Do not classify a store as "has keyset" or "no keyset" simply because a shared documentation page is included in the store's reference.

## 4. Limits by query type

### 4.1. Derived query is a specific execution path

The following example is for a JPA repository within documented supported scope:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

interface AccountRepository extends Repository<Account, Long> {

    Window<Account>
    findFirst200ByTenantIdAndEnabledTrueOrderByCreatedAtAscIdAsc(
            String tenantId,
            ScrollPosition position);
}
```

Assume the `Account` entity maps properties `id`, `tenantId`, `enabled`, `createdAt`; `id` is the primary key, and `createdAt` is non-null. The method name expresses tenant filter, status filter, limit 200, and ascending order.

When porting the example to another store, re-verify the derived-query parser, store operators, and return type. The same method name does not replace that step.

### 4.2. Query by Example and Querydsl require the right API

"Supports Query by Example" does not tell you every executor method returns a window. Choose the right fluent query or execution path that has scroll operations in the target version.

Specifically:

- `ExampleMatcher` describes how to match properties, not limits and ordering.
- Querydsl Predicate describes conditions; you still need an execution API supporting scrolling.
- Condition-expression capabilities of different stores can vary.
- Projections and sorts still must retain keys needed to continue.

### 4.3. JPQL strings, native SQL, and stored procedures

Within the JPA 3.5 scope above, do not use the following declaration as a supported template:

```java
// Example illustrating an unsupported combination in JPA 3.5.
@Query("select a from Account a where a.tenantId = :tenantId")
Window<Account> loadDeclaredQuery(
        @Param("tenantId") String tenantId,
        ScrollPosition position);
```

Native SQL is also a string-declared path; do not infer from a native query returning `Page<T>` working that the combination returning `Window<T>` works.

If business logic requires custom SQL, you can write a repository fragment implementing continuation conditions, sorting, and limits yourself using an appropriate API. In that case, responsibility lies with the custom implementation: changing the return type to `Window<T>` or wrapping a list yourself does not generate lower-level keyset support.

### 4.4. Projections, joins, and aggregations change the problem

With keyset, the projection must supply the sort properties needed to obtain the continuation position. Commons describes a mechanism that appends primary keys to disambiguate results; when designing projections, retain the keys used by the store's execution path. See [Commons — Scrolling](https://docs.spring.io/spring-data/commons/reference/repositories/scrolling.html).

Example of a projection for ordering `createdAt, id`:

```java
import java.time.Instant;

interface AccountRow {
    Long getId();
    Instant getCreatedAt();
    String getUsername();
}
```

If the DTO retains only `username`, the application has dropped the data used as a marker. Having the first batch display username properly does not prove the next batch can continue.

With one-to-many joins, determine whether the limited unit is a joined row or the root entity. One account with five addresses can produce five SQL rows. If limiting at the row level and then aggregating into accounts, the number of accounts in a batch may differ from expectations.

With `GROUP BY`, `DISTINCT`, or aggregation, an output element may no longer correspond to an original entity and its primary key. In that case, design ordering and keys for the aggregated result itself, rather than attaching an entity cursor to a new result.

These are modeling issues to evaluate individually; this is not a statement that every query with joins or aggregations is rejected.

## 5. Offset and keyset have different limits

| Aspect | Offset | Keyset |
|---|---|---|
| Continuation marker | Position in the result | Already-read key value set |
| Going deep | May have to skip many rows | Can leverage seek-forward conditions and suitable indexes |
| Null sort keys | Depends on query and how the store sorts nulls | Does not fit the keyset condition Commons describes |
| Insertions/deletions before marker | Can shift positions | Does not shift by row count, yet still affected when data or sort keys change |
| Jumping to an arbitrary page | Better suited for numbered page navigation | Usually requires having the corresponding prior marker |

This is a comparison of how they operate, not a performance promise for every database. Examine actual query execution plans and indexes.

Offset initialization must distinguish `ScrollPosition.offset()` from `ScrollPosition.offset(0)`: the former starts before the first element; the one with 0 points to the first element's position and continuing will skip it. The factories are defined in [ScrollPosition 3.1.0](https://docs.spring.io/spring-data/commons/docs/3.1.0/api/org/springframework/data/domain/ScrollPosition.html).

### 5.1. Ordering must identify a unique marker

Suppose the data is:

| id | createdAt | username |
|---|---|---|
| 41 | 2026-01-10T08:00:00Z | an |
| 42 | 2026-01-10T08:00:00Z | binh |
| 43 | 2026-01-10T08:01:00Z | chi |

If only `createdAt` is saved as the marker after record 41, the condition `createdAt > :lastCreatedAt` skips record 42. With ascending order `createdAt, id`, the logically equivalent continuation condition is:

```sql
WHERE tenant_id = :tenantId
  AND enabled = true
  AND (
       created_at > :lastCreatedAt
       OR (created_at = :lastCreatedAt AND id > :lastId)
  )
ORDER BY created_at ASC, id ASC
LIMIT :batchSize
```

This SQL illustrates a dialect with `LIMIT` and suitable named parameter binding; it is not a JPQL string or a promise of the exact SQL Spring Data always generates.

If changing to `createdAt DESC, id ASC`, comparison directions must also change per component. Do not reuse the ascending condition verbatim.

A candidate index for this scenario is `(tenant_id, enabled, created_at, id)`. This is a starting point to evaluate on the target database, not a guarantee that the optimizer will pick that index for all data distributions.

### 5.2. Mutable keys destabilize the traversal

If an already-read account has its `createdAt` changed past the marker, it may appear again. If an unread account is moved ahead of the marker, it may be skipped.

This is especially notable with auditing fields such as `lastModifiedDate`: a field updated automatically does not mean it is suitable as a stable traversal key.

For data exports, pick keys that rarely change and fix business conditions from the start. If point-in-time data is required, design a snapshot or corresponding store consistency mechanism. Simply adding `createdAt <= :cutoff` still does not freeze updates to old records.

## 6. Example reading multiple windows without calculating markers manually

With `AccountRepository` from section 4, synchronous orchestration can be written as follows. `handler` processes each account; reading and processing sit inside appropriate transaction boundaries designed by the application.

```java
import java.util.function.Consumer;

import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

static void consumeAccounts(
        AccountRepository repository,
        String tenantId,
        Consumer<Account> handler) {

    ScrollPosition position = ScrollPosition.keyset();

    while (true) {
        Window<Account> window =
                repository
                    .findFirst200ByTenantIdAndEnabledTrueOrderByCreatedAtAscIdAsc(
                            tenantId, position);

        if (window.isEmpty()) {
            return;
        }

        for (Account account : window) {
            handler.accept(account);
        }

        if (!window.hasNext()) {
            return;
        }

        position = window.positionAt(window.size() - 1);
    }
}
```

The example intentionally uses a static limit to avoid adding a dependency on the `Limit` API. Positions are taken from actual windows; do not manually increment an offset number in a keyset flow.

The snippet does not yet implement durable checkpointing. If the program stops mid-batch, the next run needs to know where to restart. If saving the checkpoint before processing finishes, data may be lost; if saving after processing finishes yet the process crashes before saving, duplicate processing may occur.

An export design usually needs idempotent target operations or a mechanism coordinating checkpoints with processing outcomes. That is the responsibility of the business flow, outside the `Window<T>` contract.

## 7. Limits by version

### 7.1. Independent API milestones

| Milestone | Meaning | Inference to avoid |
|---|---|---|
| Commons 3.1 | `ScrollPosition` appeared in this version | Every store at that time supports every query form |
| Commons 3.2 | `Limit` appeared in this version | Code using `Limit` can compile on Commons 3.1 |
| MongoDB module 4.1 | `MongoOperations.scroll` is documented from this milestone | Milestone 4.1 is the MongoDB server or Commons version |
| JPA branch 3.5 | Has the query-type limits stated above | Those limits definitely remain unchanged in other branches |

Sources for the two Commons milestones are [ScrollPosition 3.1.0](https://docs.spring.io/spring-data/commons/docs/3.1.0/api/org/springframework/data/domain/ScrollPosition.html) and [Limit 3.2.3](https://docs.spring.io/spring-data/commons/docs/3.2.3/api/org/springframework/data/domain/Limit.html). API milestones must be kept separate from database server version numbers.

When learning from examples newer than your project, you may have to use `First`/`Top` instead of a `Limit` parameter, or use another supported API. Changing the signature is only one part; you still need to confirm the store handles that new signature.

### 7.2. Use the actually resolved versions

In projects using Spring Boot, dependency management usually dictates the version set. The Boot version number is not the version number of individual Spring Data modules.

Workflow for applying to a project:

1. Determine the actual resolved versions of Commons and the store module after dependency resolution.
2. Read the corresponding reference/Javadoc, including limits of the exact query type.
3. Check release notes when upgrading across branches.
4. Re-verify the execution path with data, rather than compiling alone.
5. Keep the compatibility of the entire library suite managed by the BOM, or verify fully yourself when overriding.

Upgrading only Commons to import a new class can misalign the library suite with the store module. Errors like `NoSuchMethodError` must be investigated in runtime dependencies before blaming query bugs.

Documentation paths like `current`, `latest`, or snapshots can change. When recording technical decisions, store the verified version, API path, and data assumptions. Long-lived stored cursors should also have their own schema version; do not assume internal library objects are a durable communication format.

## 8. How to design alternative approaches

| Obstacle | Reasonable handling approach | Cost to evaluate |
|---|---|---|
| No evidence the store supports the needed `Window<T>` signature | Choose a template API or continuation mechanism published by the store | Must manage tokens, limits, and resource lifecycle accordingly |
| String-declared query not supported by Scroll API | Switch to a supported query path or write a repository fragment | Bear responsibility for seek-forward conditions and mapping |
| Null sort key / missing field | Normalize data, change keys, or use a different read approach | Migration work and changing ordering semantics |
| Projection missing keys | Add fields in internal projection, then map to output DTO | Slight increase in read data and mapping |
| Business requires total count and page jumping | Consider `Page<T>` | Counting cost and deep offsets if any |
| Business only needs next batch, does not need keyset | Consider `Slice<T>` if supported by store/query | Still must evaluate cost and data mutations |
| Business requires export snapshot | Choose store consistency mechanism or dedicated export dataset | Resources, snapshot retention time, and operations |

`Stream<T>` or `Flux<T>` may fit another read path, yet data retrieval and resource release must be checked separately. Application-side backpressure does not automatically become a checkpoint for resuming after a process restart.

## 9. Scenarios to verify when applying

These are practical scenarios for the target project, not a claim that running a single unit test confirms store capabilities.

| Scenario | What to observe |
|---|---|
| No data | Terminates immediately, does not take position at a negative index |
| Fewer than one batch | Processes all data and stops |
| Data equals exactly one batch size | Does not infer another batch from element count alone |
| More than two batches | Every ID appears as expected on a static dataset |
| Multiple records sharing `createdAt` | Crosses boundaries cleanly across timestamp-colliding records |
| Null sort field or document missing field | Detect and handle invalid conditions before using keyset |
| Projection drops `id` or sort field | Catch combinations that fail to retain marker data |
| Changing tenant, filter, or sort mid-journey | Does not reuse old cursor for a different query context |
| Insert, delete, update between two batches | Document results under the chosen consistency level |
| Library version upgrade | Re-verify repository, second batch, and checkpoint resumption if any |

With small static data, you can compare the traversed ID list against the expected list under the same sort. With concurrently changing data, define expected outcomes beforehand; do not apply snapshot expectations to a flow not designed with snapshots.

## 10. Applied scenario: exporting accounts by tenant

Suppose you need to export one million active accounts. Each tenant has many accounts, `createdAt` is non-null and rarely changes; some accounts share the same creation timestamp.

A well-grounded choice is:

1. Use the JPA derived query path verified to be supported on the application's version set.
2. Fix tenant and `enabled` condition throughout the journey.
3. Sort by `createdAt, id`; retain both keys in the read data.
4. Read batches of 200 elements and take positions from the window.
5. Design checkpoints and target writes to tolerate reprocessing.
6. If reports require "accurate as of start time", add a consistency mechanism rather than relying solely on cursors.

If switching to MongoDB, check whether legacy data is missing `createdAt` and pick a repository/template path supported by the MongoDB module version. If switching to an aggregate query counting accounts per day, design keys for the per-day results; the account entity cursor is no longer a suitable model.

The design completion criterion is being able to state **which store, which version, which query, which keys, and which consistency level**. That information turns choosing scrolling into a verifiable and maintainable decision.
