# Return Types: Single Entity, Optional, List, Stream, and Slice

When declaring a repository method such as `findByProfileId(...)` or `findByKey_SessionId(...)`, **Spring Data Cassandra** can derive the query from the method name (*derived query*). Yet another critical decision remains: should that method return **a single entity**, **`Optional<T>`**, **`List<T>`**, **`Stream<T>`**, or **`Slice<T>`**?

The return type is not merely Java syntax sugar. It explicitly defines the contract for **result cardinality, missing-record handling, memory consumption, resource lifecycle, and pagination mechanics**. Choosing poorly can trigger errors when multiple rows return, pin a massive list in RAM, or break loading the next page.

This lesson belongs to the **Derived Queries** chapter of the **Spring Data Cassandra** module. We will choose return types according to real read patterns, connecting them to entity mapping, repositories, `CassandraTemplate`, and CQL, while remembering that Apache Cassandra distributes data by partition key, orders by clustering key, and enforces its own consistency and paging constraints.

> **Principle:** Choose return types based on the **cardinality of the read pattern** and **how the client consumes results**, not out of hope that the framework will fix an unsuitable CQL query.

## 1. What Do Derived Queries Actually Do?

Spring Data can parse repository method names to identify filter properties, comparison operators, and sometimes sort order.

For example, with an entity `CustomerProfile` having property `profileId`:

```java
public interface ProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {

    Optional<CustomerProfile> findByProfileId(UUID profileId);
}
```

`findByProfileId` expresses a lookup by property `profileId`. The framework uses mapping metadata to translate the Java property name into the corresponding CQL column name.

However:

- **Method names** describe query conditions.
- **Entity mappings** specify the table, primary key, and columns.
- **Return types** indicate whether the service expects one or many results and in what form.
- **The Cassandra schema** determines which CQL is valid and how partition/clustering keys can be used.
- **The driver and consistency level** govern how the query executes and which replicas must respond.

```mermaid
flowchart TD
    A["Method name: findBy..."] --> B["Spring Data query derivation"]
    C["Entity mapping: @Table / keys / columns"] --> B
    B --> D["CQL compatible with Cassandra?"]
    D -->|Yes| E["Java Driver reads rows"]
    D -->|No| F["Query error / needs different read model"]
    E --> G["MappingCassandraConverter instantiates entities"]
    G --> H["Return type: T / Optional / List / Stream / Slice"]
```

**Do not confuse derived queries with unrestricted queries.** Spring Data may parse `findByStatus(...)`, yet if `status` is just a regular column on a table without status-filtering support, the final CQL can be invalid or fail performance requirements.

## 2. Preparing Two Sample Datasets to Distinguish Cardinality

To keep examples self-contained, we use **two tables** with two distinct read contracts.

### Table A — Look Up Exactly One Profile by ID

```sql
CREATE TABLE IF NOT EXISTS training_ks.profiles_by_id (
    profile_id uuid PRIMARY KEY,
    display_name text,
    locale text
);
```

Each `profile_id` identifies **at most one logical row**. If data exists, an ID lookup returns one entity. If absent or deleted, the query returns zero rows.

Representative query:

```sql
SELECT profile_id, display_name, locale
FROM training_ks.profiles_by_id
WHERE profile_id = 11111111-1111-1111-1111-111111111111;
```

### Table B — Multiple Events Within a Session

```sql
CREATE TABLE IF NOT EXISTS training_ks.events_by_session (
    session_id uuid,
    event_time timestamp,
    event_id uuid,
    event_type text,
    summary text,
    PRIMARY KEY ((session_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

For this table:

- `session_id` is the **partition key**. Each session can contain many events.
- `event_time` and `event_id` are **clustering columns**. Rows inside a partition are sorted by time and tie-breaker key.
- `event_type` and `summary` are **regular columns**. They do not automatically become efficient filters or sort axes.
- The example assumes **each session has a reasonably bounded size**. If a single session can emit unbounded events, bucketing or a different partitioning strategy is required.

Query by session:

```sql
SELECT session_id, event_time, event_id, event_type, summary
FROM training_ks.events_by_session
WHERE session_id = 22222222-2222-2222-2222-222222222222;
```

This query can return **0, 1, or many rows**. Hence using a single entity or `Optional<SessionEvent>` as its return type is usually **incorrect for its cardinality**.

**Environment note:** `training_ks` is solely an illustrative keyspace, assumed to already exist with an appropriate replication strategy and RF. Examples do not expect the application to auto-create production keyspaces at startup.

## 3. Quick Map: Which Return Type to Choose?

| Return Type | Expected Cardinality / Outcome | Primary Use Case |
| --- | --- | --- |
| **`T` — single entity** | At most one row; may be null if missing per nullability contract | ID lookup where the caller handles absence explicitly |
| **`Optional<T>`** | 0 or 1 row, explicitly representing absence | Lookup API where not-found is normal |
| **`List<T>`** | 0 to many rows, materialized as a collection | Small / cleanly bounded result sets |
| **`Stream<T>`** | 0 to many rows, consumed sequentially as a stream | Sequential processing without retaining a full `List` |
| **`Slice<T>`** | A chunk of a multi-row set, with next-page info | Infinite scroll, "Load more", page-by-page reading |

Return types **never alter how many rows live in the table**. They specify how the framework converts CQL-returned rows into Java objects. If a query can return 50 rows, declaring `Optional<T>` does not tell Cassandra there should only be one row.

### Practical Decision Tree

```mermaid
flowchart TD
    A["New read pattern"] --> B{"At most one row by key/condition?"}
    B -->|Yes| C{"Is not-found normal?"}
    C -->|Yes| D["Optional<T>"]
    C -->|No / handled by caller| E["T, with clear nullability/exception"]
    B -->|No| F{"Does client load page by page?"}
    F -->|Yes| G["Slice<T> and cursor/paging state"]
    F -->|No| H{"Small, size-bounded set?"}
    H -->|Yes| I["List<T>"]
    H -->|No| J["Stream<T> or Slice page loop"]
    J --> K["Bound scope + close resources + checkpoints"]
```

This governs how you choose the **data access interface**. Afterward, still verify that the derived query uses valid partition keys, clustering keys, and sort directions.

## 4. Sample Entities and Repositories

### Profile Entity with Single Key

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("profiles_by_id")
public class CustomerProfile {

    @PrimaryKey("profile_id")
    private UUID profileId;

    @Column("display_name")
    private String displayName;

    @Column("locale")
    private String locale;

    // Constructor, getters, and setters per project conventions.
}
```

In this example, `profileId` is the Java property mapped to column `profile_id`. Query derivation uses **Java property names**, without requiring snake_case column names in method names.

### Composite Primary Key for Events

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class SessionEventKey implements Serializable {

    @PrimaryKeyColumn(
        name = "session_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID sessionId;

    @PrimaryKeyColumn(
        name = "event_time",
        ordinal = 1,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant eventTime;

    @PrimaryKeyColumn(
        name = "event_id",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private UUID eventId;

    // Constructor, getters/setters, equals/hashCode.
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_session")
public class SessionEvent {

    @PrimaryKey
    private SessionEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("summary")
    private String summary;

    // Constructor, getters, and setters per project conventions.
}
```

Both classes are abbreviated to highlight metadata and are not complete Java source files: before running, add constructors/accessors and configure the proper Spring Data version. For the key class, `equals/hashCode` must incorporate **all key components**.

### Method Names When Properties Live Inside a Key

Because `sessionId` lives **inside** the `key` object, the derived method name should express the property path:

```java
findByKey_SessionId(UUID sessionId)
```

The `_` character here cleanly separates the `key.sessionId` property path per Spring Data parsing rules. Camel-case forms without `_` can also parse in some cases, yet explicit separators reduce ambiguity when entities have long property names. Verify the method parser of your **active Spring Data Cassandra version** in a real project.

## 5. Returning a Single Entity `T`

Contract:

```java
public interface ProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {

    CustomerProfile getByProfileId(UUID profileId);
}
```

Because `profile_id` is the primary key, conceptually equivalent CQL is:

```sql
SELECT profile_id, display_name, locale
FROM training_ks.profiles_by_id
WHERE profile_id = ?;
```

This query matches at most one logical row by key. If the row exists, the framework materializes a `CustomerProfile`.

### What If No Row Exists?

With a method returning **`CustomerProfile` directly**, Spring Data may return **`null`** when missing, depending on the method's nullability contract. However, if the project enables non-null rules such as package/method nullability annotations, the framework may react by throwing an exception instead of allowing null. Thus **never write service code as if returning `T` guarantees non-null data**.

Safe handling when a method may return null:

```java
CustomerProfile profile = repository.getByProfileId(profileId);

if (profile == null) {
    throw new ProfileNotFoundException(profileId);
}

// Only use profile after verifying non-null.
```

`ProfileNotFoundException` is a domain exception your project declares. If the codebase enforces non-null validation at the repository layer, align the contract with services rather than mixing null checks and assumptions that the framework always throws.

### What If the Query Returns Multiple Rows?

A method returning **one entity** whose actual query matches multiple rows has **wrong cardinality**. Spring Data typically throws an error like **`IncorrectResultSizeDataAccessException`** or an equivalent exception depending on method and version. Never rely on the driver or mapper arbitrarily picking the first row.

Unsuitable example:

```java
// Semantically wrong if a session holds multiple events:
SessionEvent findByKey_SessionId(UUID sessionId);
```

To fetch **the first event**, explicitly define result limits and ordering per the clustering schema. Never simply change the return type to `SessionEvent` and assume the query implies `LIMIT 1`.

### When to Use `T`?

- Keys/conditions guarantee at most one row.
- Callers have a clear rule for handling absence.
- The project enforces clear nullability standards.
- There is no need to model "not found" as a dedicated wrapper type.

For public APIs and services with frequent not-found branches, `Optional<T>` usually expresses the contract more clearly.

## 6. `Optional<T>`: Expressing Absence Explicitly

Derived query declaration:

```java
public interface ProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {

    Optional<CustomerProfile> findByProfileId(UUID profileId);
}
```

Typical usage:

```java
Optional<CustomerProfile> result =
    repository.findByProfileId(profileId);

CustomerProfile profile = result.orElseThrow(
    () -> new ProfileNotFoundException(profileId)
);
```

When no row is found, the method returns `Optional.empty()`. When one row matches, it returns `Optional.of(profile)` after mapping.

**`Optional<T>` does not mean "take the first item of a list."** If the query matches multiple rows, it still enforces a 0-or-1 contract; the framework can raise a cardinality error. Never use `Optional` to mask an underspecified `WHERE` clause.

### Built-In `findById` Is Often Sufficient

`CassandraRepository<CustomerProfile, UUID>` inherits standard CRUD operations, where `findById(profileId)` normally returns `Optional<CustomerProfile>`.

```java
Optional<CustomerProfile> profile =
    repository.findById(profileId);
```

When a standard primary-key method already exists, there is no need to add a derived query just to rename the method. Derived queries are useful when expressing a distinct read pattern over other properties, provided that pattern is valid in Cassandra.

### Meaning of "Not Found" in a Distributed System

`Optional.empty()` reflects **the outcome of that read request at that moment**, given the consistency level, replicas, and current data state. It is not absolute proof that the ID never existed:

- Data may have been deleted or expired via TTL.
- Writes from another datacenter may not have converged yet to the queried replicas.
- The application may be checking a different keyspace or tenant than intended.
- CQL errors or timeouts raise **exceptions**, not `Optional.empty()`.

Avoid writing:

```java
// Avoid: masking all failures as "not found".
try {
    return repository.findById(profileId);
} catch (Exception ex) {
    return Optional.empty();
}
```

This erases the distinction between **valid absence** and **system failure**. Services should handle those two cases separately.

## 7. `List<T>`: When a Query Can Return Many Rows

With `events_by_session`, a session can hold many events. A collection-returning derived query:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface SessionEventRepository
        extends CassandraRepository<SessionEvent, SessionEventKey> {

    List<SessionEvent> findAllByKey_SessionId(UUID sessionId);
}
```

Since `session_id` is the partition key, the corresponding query has a valid read path:

```sql
SELECT session_id, event_time, event_id, event_type, summary
FROM training_ks.events_by_session
WHERE session_id = ?;
```

`List<T>` represents **0 to many entities**. When no rows exist, per Spring Data's collection return-type contract, it normally returns an **empty collection**, not `null`. That is convenient for loops or APIs serving small sets.

### Does `List<T>` Hold All Results in Memory?

A `List<SessionEvent>` holds every entity the framework materialized for that call. If a query can match millions of rows without limits, building a massive list can:

- Consume heavy heap memory and trigger GC pressure.
- Slow down HTTP responses or exceed payload limits.
- Force the driver to fetch many pages in a single call.
- Overload coordinators/replicas on broad queries.
- Leave batch jobs without checkpoints, making recovery hard on failure.

**A single partition does not automatically mean a small dataset.** Sessions may be bounded in event count, yet if the real system does not guarantee that bound, adopt bucketing, bounded queries, or pagination.

### Do Not Switch to List to Fix an Invalid Derived Query

Example:

```java
// Do not expect efficient execution just because it returns List:
List<SessionEvent> findByEventType(String eventType);
```

`event_type` is a **regular column**, whereas the sample table is partitioned by `session_id`. If the goal is "view all `event_type = PAYMENT`", design a table read by type/day, an index suited for the workload, or another search architecture; never treat a `List` return type as permission to scan the entire cluster.

### When to Use List?

- The query includes the **full partition key**.
- Data size has a real upper bound, such as a few dozen events in one session.
- The service needs all items of that small set in a single request.
- No "load more" cursor is needed.

If the UI has a "Load more" button, `Slice<T>` fits far better than loading everything and calling `subList` in Java.

## 8. `Stream<T>`: Iterating Entity by Entity Without Holding a Giant List

In the Spring Data repository family, query methods can support **Java `Stream<T>`** depending on datastore capabilities and library version. Illustrative declaration:

```java
import java.util.UUID;
import java.util.stream.Stream;

public interface SessionEventRepository
        extends CassandraRepository<SessionEvent, SessionEventKey> {

    Stream<SessionEvent> streamByKey_SessionId(UUID sessionId);
}
```

Consumption example:

```java
try (Stream<SessionEvent> events =
         repository.streamByKey_SessionId(sessionId)) {

    events.forEach(this::processEvent);
}
```

`processEvent` is a service method; the snippet assumes your repository/mapper/version supports streaming return types on derived queries. If the datastore module or version does not support streaming return types on derived queries, use a supported `CassandraTemplate` API or iterate page by page; **never simply change the signature to `Stream` and assume the framework executes it properly**.

### What Does Stream Help With?

- The service can process items one by one via the Java Stream API.
- You avoid manually building a `List` holding all data before running logic.
- You can compose `filter`, `map`, `forEach`, and `limit` operations over returned entities.
- It keeps small sequential processing jobs clean and readable.

### What Stream Does Not Guarantee

- **Does not automatically make queries non-blocking/reactive**. Java `Stream` differs from `Flux`/Reactive Streams.
- **Does not guarantee strictly constant memory**: drivers buffer pages, Spring Data maps objects, and pipelines may retain state.
- **Does not provide a cursor persisted across HTTP requests**.
- **Does not provide a data snapshot** as pages are fetched over time.
- **Does not provide automatic retries or checkpoints** after partial entity processing.
- **Does not change CQL**: queries missing a partition key remain problematic.

### Closing Streams and Keeping Lifecycles Bounded

Scope the lifecycle tightly inside a service method using `try-with-resources`:

```java
public void processSession(UUID sessionId) {
    try (Stream<SessionEvent> events =
             repository.streamByKey_SessionId(sessionId)) {

        events.forEach(this::processEvent);
    }
}
```

Streams can hold underlying query resources; closing them is the safe pattern when supported by the module. Never return an open `Stream` to a controller and let framework serialization hold it open for an unbounded duration.

### Avoid Collecting the Entire Stream into a List

```java
// If results are huge, this still loads every entity into RAM.
List<SessionEvent> all =
    repository.streamByKey_SessionId(sessionId).toList();
```

Besides leaving the stream unclosed, this throws away incremental consumption benefits. When a small set suffices, use a bounded `List`; when sequential processing is needed, preserve the stream lifecycle and enforce clear bounds.

## 9. `Slice<T>`: Returning a Resumable Chunk of Results

**`Slice<T>`** fits infinite scroll screens, activity feeds, or "Load more" APIs.

A repository can declare a method taking a paging parameter:

```java
import java.util.UUID;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface SessionEventRepository
        extends CassandraRepository<SessionEvent, SessionEventKey> {

    Slice<SessionEvent> findByKey_SessionId(
        UUID sessionId,
        Pageable pageable
    );
}
```

**Difference from `List`:** `Slice` exposes `getContent()` along with `hasNext()` and `nextPageable()` per Spring Data's contract. You do not need to count every row globally just to decide whether a next chunk can be loaded.

### Using CassandraPageRequest

Spring Data Cassandra implements paging using driver state; in versions supporting `CassandraPageRequest`, common API usage looks like:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

Pageable request = CassandraPageRequest.first(25);

Slice<SessionEvent> first =
    repository.findByKey_SessionId(sessionId, request);

List<SessionEvent> items = first.getContent();

if (first.hasNext()) {
    Pageable nextRequest = first.nextPageable();

    Slice<SessionEvent> second =
        repository.findByKey_SessionId(sessionId, nextRequest);
}
```

*Version note:* package names, `CassandraPageRequest` factory methods, and extracting/passing the next state must be verified against your Spring Data Cassandra version. The pattern above illustrates **cursor-based sequential paging**, not a guarantee that every release uses identical signatures. Never use `PageRequest.of(1000, 25)` assuming Cassandra jumps cheaply to deep SQL-style offsets.

### How Do Slice and Page Differ?

| Trait | `Slice<T>` | `Page<T>` |
| --- | --- | --- |
| Current chunk content | Yes | Yes |
| Knows whether a next chunk exists | Yes via Slice contract | Typically yes |
| Exact total row / total page count | **Not Slice's responsibility** | Usually included |
| Fits "Load more" UX | **Yes** | Possible, though total count is usually unnecessary |
| Fits large Cassandra queries | Usually better than global counting | Count and total-page logic can be costly or unsupported like SQL |
| Jump directly to page N | Not built in | Do not assume Cassandra does this cheaply |

`Slice` is not "read everything then call `subList`." When used with the proper API, it bounds per-fetch data and resumes from paging state.

### Why Not Use `LIMIT 25` Instead of Paging?

CQL:

```sql
SELECT *
FROM training_ks.events_by_session
WHERE session_id = ?
LIMIT 25;
```

`LIMIT 25` caps the **total rows of the query**. It does not create "the next page of the full event set." Driver **page size** and **paging state** are what read across pages within a query; keep the two distinct.

If a derived method uses `Top`/`First` limits per your version, inspect the final CQL so you do not accidentally cap total rows at 25 when the API intends to page through hundreds of pages.

## 10. Paging State: A Continuation Cursor, Not a Page Number

In Cassandra, result pages are linked via **paging state**—an opaque token managed by the driver and Cassandra to resume reading at the right spot.

```mermaid
sequenceDiagram
    participant UI as Client
    participant API as Service
    participant Repo as Repository/Driver
    participant DB as Cassandra

    UI->>API: GET /sessions/S/events
    API->>Repo: Derived query + initial page request
    Repo->>DB: SELECT by session_id
    DB-->>Repo: Results + paging state
    Repo-->>API: Slice 1
    API-->>UI: items + nextCursor

    UI->>API: GET /sessions/S/events?cursor=...
    API->>Repo: Same query + next cursor
    Repo->>DB: Resume query
    DB-->>Repo: Next page
    Repo-->>API: Slice 2
    API-->>UI: items + nextCursor
```

Never:

- Tamper with a paging token to "jump" to another page.
- Use a cursor from one `session_id` for a different session.
- Reuse a cursor when filters, sort orders, query text, or parameters change.
- Treat paging state as proof that the user is authorized to read data.
- Assume all pages belong to an **immutable snapshot**.

If the API lets clients hold cursors, bind them securely to user, tenant, query version, and filters, while enforcing authorization independently. You can sign/encrypt tokens or store server-side cursor references per your threat model; avoid logging or exposing internal metadata unnecessarily.

### Data Changing Between Two Pages

Suppose a user loads page 1 at 10:00 and page 2 at 10:05. Meanwhile, Cassandra receives a new event with a higher `event_time`.

Pages **do not automatically form a snapshot as of 10:00**. New events inserted ahead of the cursor position may not appear in the ongoing pagination pass. Deleted/TTL-expired rows or writes arriving from another DC can also alter results.

If you need a fixed audit view, design immutable time-stamped records, event watermarks, or dedicated snapshot pipelines. Never rely on `Slice` to replace a snapshot mechanism.

## 11. Stream vs. Slice: Both Handle Many Results, Different Lifecycles

| Perspective | `Stream<T>` | `Slice<T>` |
| --- | --- | --- |
| Primary object | Sequential entity stream | One chunk of results + next-page info |
| Best suited for | Bounded sequential processing jobs | "Load more" HTTP APIs, UI pagination |
| Lifecycle | Typically within one operation/service call | Each request fetches one slice |
| Resuming in a later request | No built-in token | Supports `nextPageable`/paging state |
| Resource handling | Must close stream after use | Slice fetch completes per API call |
| Memory | Avoids giant `List`, still involves buffers | Proportional to current chunk size |
| Failure mid-way | May have already processed many entities | Prior pages already displayed/processed |
| Resume after crash | Design custom checkpoints | Easy to loop page-by-page, checkpointing still needed |
| Snapshot/transaction | None built in | None built in |

**Rule of thumb:** Screen wants 25 rows then load more → `Slice`. Job sequentially processes one small partition → consider `Stream`. Large job needing crash recovery → looping `Slice`/buckets with checkpoints and idempotency is usually easier to control than a long-lived stream.

## 12. Derived Queries Cannot Bypass Partition Key Rules

What you must verify **before** choosing `List`, `Stream`, or `Slice` is whether the CQL can read data efficiently.

With `events_by_session`:

| Illustrative Derived Method | Expected CQL Path | Assessment |
| --- | --- | --- |
| `findByKey_SessionId(...)` | `WHERE session_id = ?` | Valid: equality on full partition key |
| `findByKey_SessionIdAndKey_EventTimeGreaterThanEqual(...)` | `WHERE session_id = ? AND event_time >= ?` | Valid key pattern: partition equality + range on first clustering column |
| `findByEventType(...)` | `WHERE event_type = ?` | Unsuited to default table; regular column with no optimal filter path |
| `findByKey_EventTimeGreaterThanEqual(...)` | `WHERE event_time >= ?` | Missing partition key; not an efficient read pattern |
| `findBySummaryOrderByKey_EventTimeDesc(...)` | Filter summary, sort by clustering across partitions | No free cluster-wide sorting |

Note: this table **describes the intent** of method names, without claiming every keyword is supported by the parser/module in every version. For a specific query, verify generated CQL and run integration tests. If Spring Data lacks support for a needed derived operator or limiting syntax, use `@Query`, `CassandraTemplate`, or controlled driver calls—while obeying **the exact same CQL rules**.

### Do Not Habitually Fix with `ALLOW FILTERING`

`ALLOW FILTERING` lets Cassandra evaluate queries needing extra filtering, yet can trigger large, unpredictable reads. It never turns arbitrary filters/sorts into efficient queries. If a screen regularly filters by `event_type` across sessions, design a **read model by event type and time range** instead of letting one repository method scan everything.

### Prefix and Range Rules in Clustering Keys

The clustering key has order `(event_time, event_id)`. Range queries on `event_time` inside a partition follow a natural read path. However, you cannot arbitrarily filter `event_id` alone without constraining preceding clustering columns; Cassandra enforces strict prefix/range rules.

Nor does a `Slice` return type **turn an invalid condition into a valid one**. If the schema does not support the read pattern, fix the query or design another table.

## 13. Does a Single-Entity Method Need LIMIT 1?

With `profiles_by_id`, the **single-column primary key** guarantees at most one row. No `LIMIT 1` is needed to protect cardinality: `WHERE profile_id = ?` already identifies the row.

With `events_by_session`, `WHERE session_id = ?` can match many events. If you genuinely need "the latest event":

1. Check clustering order: the table uses `event_time DESC, event_id DESC`.
2. Build a query capped at `LIMIT 1` or a **`First`/`Top` derived method when supported by your module/version**.
3. Verify the CQL and returned value on multi-event data, including duplicate timestamps.
4. Return `Optional<SessionEvent>` when a partition can be empty.

Explicit CQL example:

```sql
SELECT session_id, event_time, event_id, event_type, summary
FROM training_ks.events_by_session
WHERE session_id = 22222222-2222-2222-2222-222222222222
LIMIT 1;
```

Because clustering order is declared DESC, the query returns the first row in the partition per schema. Note that `LIMIT 1` delivers "newest" only when schema and query genuinely maintain that order; do not blindly apply the same assumption to every table.

### When to Use @Query Instead of Method Derivation?

An explicit way to state the limit when needed and supported by the module:

```java
import org.springframework.data.cassandra.repository.Query;

@Query("""
    SELECT session_id, event_time, event_id, event_type, summary
    FROM events_by_session
    WHERE session_id = ?0
    LIMIT 1
    """)
Optional<SessionEvent> findLatestInSession(UUID sessionId);
```

This is a **declared query**, no longer pure method derivation. It demonstrates that **return type and query shape are two independent decisions**. In production, pick whichever style is easier to test and verify against the schema.

## 14. Designing API Contracts Around Return Types

A repository method is an internal API. Services and controllers must decide how to turn its results into clear external responses.

### Reading One Profile

```java
public CustomerProfile getProfileOrFail(UUID profileId) {
    return repository.findByProfileId(profileId)
        .orElseThrow(() -> new ProfileNotFoundException(profileId));
}
```

- `Optional.empty()` → service can return HTTP 404.
- Cassandra `ReadTimeout`, `Unavailable`, or schema/permission exceptions → never fake a 404; handle infrastructure errors properly.
- In distributed systems, 404 means data was not found in the request's read context, not a permanent historical guarantee.

### Short Lists

```java
public List<SessionEvent> getSessionEvents(UUID sessionId) {
    return repository.findAllByKey_SessionId(sessionId);
}
```

This only makes sense when the service enforces **bounds on events per partition** or caps results appropriately. For public APIs, consider response size limits and multi-page navigation.

### Lists with a "Load More" Button

```json
{
  "items": [
    {
      "eventId": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
      "eventTime": "2026-11-25T03:00:00Z",
      "eventType": "LOGIN"
    }
  ],
  "nextCursor": "opaque-cursor-or-null"
}
```

`Slice` tells the service both the content and whether more items exist. Never serialize Spring Data's `Slice` directly to JSON: map it to a service-owned DTO/API contract with a safe cursor.

### Sequential Processing Jobs

```java
try (Stream<SessionEvent> events =
         repository.streamByKey_SessionId(sessionId)) {
    events.forEach(this::indexEvent);
}
```

When jobs perform side effects like indexing to search or sending notifications, enforce idempotency/checkpoints. A stream failing after the 900th item will not roll back the preceding 899 side effects.

## 15. Error Handling Across List, Stream, and Slice

| Scenario | `List<T>` | `Stream<T>` | `Slice<T>` |
| --- | --- | --- | --- |
| No rows | Empty list | Empty stream | Empty content, no next page |
| Mapping failure on one row | Call may fail before returning complete list | May fail when iterating to that row | May fail when loading/mapping that slice |
| Read timeout | Exception; never assume partial list exists | Some items may already be processed | Earlier pages succeeded, next page fails |
| Data mutates during read | Not a snapshot by default | Not a snapshot by default | Not a snapshot across requests |
| Multiple partitions | Does not merge globally | Does not merge globally | No single unified cursor across partitions |
| Client aborts | Synchronous call limitations apply | Must close/cancel underlying resources | Client stops requesting next pages |
| Retrying | Not exactly-once | Side effects may repeat | Cursor, query, and checkpoints must stay consistent |

When a repository throws an exception, **never** convert Cassandra errors into an empty collection or `Optional.empty()`. Doing so could report "no orders" while the cluster is actually `Unavailable`.

With `Stream`, never treat `onClose` or `try-with-resources` as rollback mechanisms. They only manage resource lifecycles; side effects executed by the service persist.

## 16. Reading Multiple Partitions and Global Ordering

Suppose a user has multiple sessions and wants "the 30 newest events across all sessions."

`events_by_session` sorts by `event_time DESC` **within each `session_id` partition**. If a service calls `findByKey_SessionId` for 10 sessions and concatenates the `List` results, they are **not globally sorted**.

```mermaid
flowchart LR
    S1["Session A: 09:40, 09:10, ..."] --> M["Service merges by event_time + event_id"]
    S2["Session B: 09:35, 09:20, ..."] --> M
    S3["Session C: 09:50, 09:05, ..."] --> M
    M --> O["Bounded merged feed"]
```

If this feed is a primary read path, you likely need an **`events_by_user_day`** table or another read model partitioned by user/day, with synchronized writes and partition size bounds. Switching `List` to `Stream` or `Slice` does not change where rows live on disk.

If the service merges results from multiple sources:

- Define a tie-breaker when events share identical timestamps.
- Track separate per-source cursors or design a unified read model.
- Avoid loading every session's entire history just to sort in RAM.
- Account for latency and consistency while sources receive concurrent updates.

## 17. Pageable, Sort, and Cassandra's ORDER BY Constraints

Spring Data allows many repository methods to accept `Pageable` or `Sort`. However, Cassandra does not support arbitrary `ORDER BY` on any column like an RDBMS.

With `events_by_session`:

```sql
PRIMARY KEY ((session_id), event_time, event_id)
-- declared clustering order: event_time DESC, event_id DESC
```

Default order inside a partition is **descending time**, then descending `event_id`. A UI request `sort=summary,asc` cannot become `ORDER BY summary ASC` on this table simply because a controller accepts a sort parameter.

**Practical rules:**

1. Define supported UI sort choices directly from the real schema.
2. Only pass sorts matching clustering order and your Cassandra version's CQL rules.
3. Never use SQL-style offset `PageRequest` to jump to arbitrary pages.
4. When sort or filter changes, restart paging from page one; never reuse an old cursor.
5. If opposing sort orders are required, consider multiple read models or dedicated search/analytics engines.

`Slice<T>` defines **how results are paginated**, not extra server-side sorting permissions.

## 18. Consistency Level and Return Types Are Orthogonal

Suppose a keyspace has replication factor **RF = 3** in the local datacenter. A service reads at `LOCAL_QUORUM`, meaning it requires responses from at least **2 local replicas** per quorum rules.

Even when:

```java
Optional<CustomerProfile> profile =
    profileRepository.findById(profileId);
```

returns `Optional.of(...)` cleanly, that does not mean every datacenter has converged, nor does it guarantee future requests will never time out.

Similarly, a `Slice` loaded over multiple requests can observe different replica states over time. `List` does not increase consistency; `Stream` does not turn pages into a snapshot.

| Decision | Responsibility |
| --- | --- |
| `T` / `Optional` / `List` / `Stream` / `Slice` | Return contract and Java consumption model |
| Partition key | Partition identity and token placement |
| Clustering key | In-partition ordering and scan range |
| RF / consistency level | Replica quorum and availability/latency trade-offs |
| Driver page size / paging state | Fetch chunk size and resume position |
| TTL / tombstones | Data lifecycle / expiration / deletion |
| Schema migrations | Planned table structure changes |

Aligning expectations at each layer makes debugging much clearer when data goes missing, pages drop items, or queries get rejected.

## 19. Comparing Repositories with CassandraTemplate

Return types are not limited to derived queries. `CassandraTemplate` can also read entities using explicitly constructed queries, for example:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query query = Query.query(
    Criteria.where("session_id").is(sessionId)
).limit(20);

List<SessionEvent> events =
    cassandraTemplate.select(query, SessionEvent.class);
```

This is helpful when the service needs finer control over query conditions or statement options. With compatible Spring Data Cassandra versions, the template also supports slice/stream reads.

| Repository Derived Query | CassandraTemplate |
| --- | --- |
| Expresses conditions via method names | Builds conditions via `Query` or fluent APIs |
| Best for simple, stable queries | Flexible for dynamic conditions or explicit options |
| Uses Spring Data mapping | Also uses Spring Data mapping/converters |
| Return type is fixed in method contract | Service chooses appropriate read API |
| Still constrained by CQL | Still constrained by CQL |

No tool automatically turns a query missing a partition key into an optimal read path. If you need prepared statements or specialized CQL, `@Query` or direct driver calls still must obey the schema and bind parameters safely.

## 20. Practice: Writing a Clear-Contract Repository

A sample interface combining these patterns. Methods sharing property paths for different purposes should have **distinct names** rather than relying on Java overloads differing solely by return type.

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import java.util.stream.Stream;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface SessionEventRepository
        extends CassandraRepository<SessionEvent, SessionEventKey> {

    // Returns the partition's rows; use only when size is bounded.
    List<SessionEvent> findAllByKey_SessionId(UUID sessionId);

    // Range read from a timestamp; still requires full partition key.
    List<SessionEvent>
        findAllByKey_SessionIdAndKey_EventTimeGreaterThanEqual(
            UUID sessionId,
            Instant fromTime
        );

    // Stream traversal for jobs with bounded scope.
    Stream<SessionEvent> streamByKey_SessionId(UUID sessionId);

    // Chunked return using Cassandra paging state.
    Slice<SessionEvent> findByKey_SessionId(
        UUID sessionId,
        Pageable pageable
    );
}
```

Keep in mind:

- `sessionId` must be a **valid key value** authorized against the system's user/tenant scope.
- Queries with `fromTime` should enforce practical time bounds/limits to avoid reading too many rows.
- Derived keywords and `Stream`/`Slice` support must be verified against your project's **module/version** and generated CQL.
- In multi-tenant tables, partition keys must isolate tenants properly; the example simplifies to session ID.
- For crash-prone jobs, `Stream` provides no automatic checkpoints. Page-by-page slice loops or progress-tracked batches may be safer.

## 21. Integration Testing Each Return Type

Mock-repository unit tests are not enough. Run against a test Cassandra instance with the right schema, RF, and CL to verify query derivation and mapping end to end.

### Preparing Data

Set up scenarios:

- `profiles_by_id` has one existing profile and one non-existent UUID.
- `events_by_session` has an empty session, a 1-row session, a 3-row session, and a session spanning over 2 pages.
- Two events sharing `event_time` with different `event_id` values to verify clustering order.
- Events belonging to another session to catch missing partition key predicates.
- Nullable columns or custom converters to catch materialization bugs.

### Test Matrix

| Type | Scenario | What to Verify |
| --- | --- | --- |
| `T` | Key exists | Entity maps accurately |
| `T` | Key missing | Nullability contract matches project rules |
| `Optional<T>` | Key missing | `Optional.empty()`, not an infrastructure exception |
| `Optional<T>` | Key exists | `Optional.of(entity)` |
| `List<T>` | Empty partition | Empty list |
| `List<T>` | Multiple rows | All rows returned, schema order if clustering-driven |
| `Stream<T>` | Multiple rows | Fully consumed, exceptions/closing handled |
| `Slice<T>` | Fewer than page size | `hasNext() == false` |
| `Slice<T>` | More than one page | Cursor continues with no duplicates/gaps on static test data |
| Any type | CQL missing partition key or auth error | Error surfaced, **never** converted to "empty" |
| Any type | Cassandra timeout | Infrastructure error path kept separate from "not found" |

### Example Checking Optional

```java
UUID id = UUID.randomUUID();

Optional<CustomerProfile> missing =
    profileRepository.findByProfileId(id);

assertTrue(missing.isEmpty());
```

This assumes the random UUID was never written to the test keyspace. For production-like tests, avoid keys that could collide with real data and pick an appropriate CL.

### Example Checking List

```java
List<SessionEvent> events =
    sessionEventRepository.findAllByKey_SessionId(sessionId);

assertEquals(3, events.size());
```

Only conclude success if the test seeded **exactly three events** in that session. Rows from other partitions must never appear.

### Example Checking Slice

```java
Pageable request = CassandraPageRequest.first(2);

Slice<SessionEvent> first =
    sessionEventRepository.findByKey_SessionId(sessionId, request);

assertEquals(2, first.getContent().size());
assertTrue(first.hasNext());

Slice<SessionEvent> second =
    sessionEventRepository.findByKey_SessionId(
        sessionId, first.nextPageable()
    );
```

This is an illustrative test body; add imports, assertions for the second page, and seed at least three rows. On other API versions, adapt `CassandraPageRequest` construction to match actual capabilities.

### Testing the "Single Entity vs. Multiple Rows" Failure

If you declare a single-result method on `session_id` (without a limit) and seed three rows, an integration test should demonstrate that **a 0/1 contract is invalid**. Depending on version and implementation, the exact exception may vary; the core point is never silently picking an arbitrary row as the business result.

## 22. Common Errors and How to Fix Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Method returning `T` yields null when data is absent | Missing branch unhandled | Use `Optional<T>` or an explicit nullability contract |
| Used `Optional<T>`, yet query matches multiple rows | Cardinality mismatch | Choose `List`/`Slice` or properly cap the query |
| `List` consumes huge RAM | Unbounded query, large partition | Bound the query or use scoped `Slice`/streaming |
| `Stream` fails mid-iteration | I/O, mapping, or later page fetch error | Handle partial failure, close stream, use checkpoints/idempotency |
| `Slice` fails to load next page | Wrong `PageRequest`, mismatched cursor query, or too-low `LIMIT` | Check `CassandraPageRequest` API, paging state, and generated CQL |
| `PageRequest.of(page, size)` slow or wrong | Confused SQL `OFFSET` with Cassandra paging | Iterate sequentially via cursor |
| `findByEventType` fails with CQL error | Regular column has no filter path | Add a workload-matched read model or index |
| `findByKey_SessionId` fails to parse | Wrong property path or parser version | Verify entity properties and `key.sessionId` naming |
| `findAllById` returns different order than input | No guaranteed input ordering across multiple IDs | Reorder via a `Map` keyed by ID |
| Recent write from another DC not visible | Replication/CL has not converged | Analyze consistency policy and replica topology |
| Duplicate event times cause skipped rows in paging | Missing tie-breaker / incomplete cursor | Use secondary clustering key and verify paging |
| Cannot tell 404 apart from timeout | Caught exception and returned empty `Optional`/`List` | Keep infrastructure errors separate from not-found |
| Query parses, yet `ORDER BY summary` fails | Sort incompatible with clustering | Use supported sort or create a new read model |

## 23. Practice Exercises

### Exercise 1 — Looking Up a Profile That May Not Exist

A screen opens a profile by `profile_id`, though the user might pass a deleted ID.

**Question:** Should you return `CustomerProfile` or `Optional<CustomerProfile>`? When no row returns, how does that differ from `ReadTimeout`?

<details>
<summary>Suggested Answer</summary>

`Optional<CustomerProfile>` explicitly expresses that the record may be absent. `Optional.empty()` means the query succeeded and found no entity. `ReadTimeout` is an infrastructure/availability error and must never be turned into `Optional.empty()`.

</details>

### Exercise 2 — A Session with 5,000 Events

A service wants to return all events using `List<SessionEvent>` in a single HTTP response.

**Question:** What risks arise, and which API should you choose?

<details>
<summary>Suggested Answer</summary>

`List` can materialize a huge dataset and produce an oversized response. If the UI loads incrementally, use `Slice<SessionEvent>` with page size and cursors. If a job needs to scan them, consider `Stream` or a slice loop with checkpoints. Check partition sizes and consider bucketing if sessions grow truly large.

</details>

### Exercise 3 — Using Optional for a Multi-Row Query

A repository declares:

```java
Optional<SessionEvent> findByKey_SessionId(UUID sessionId);
```

A session holds three events.

**Question:** Is the return type correct?

<details>
<summary>Suggested Answer</summary>

No. `session_id = ?` allows multiple rows within a partition. `Optional` is only valid when the query guarantees at most one row or is explicitly capped via CQL/method supporting `LIMIT 1` in clustering order. To inspect the whole set, choose `List`/`Slice`/`Stream`.

</details>

### Exercise 4 — Jumping to Page 100

An API tries to jump straight to page 100 via `PageRequest.of(99, 25)`.

**Question:** Why should you not assume Cassandra supports this cheaply?

<details>
<summary>Suggested Answer</summary>

Cassandra uses paging state to resume queries and has no general SQL-style `OFFSET`. `Slice` and `CassandraPageRequest` fit sequential reads; arbitrary page jumping requires a custom API/data model design or a system built for that requirement.

</details>

### Exercise 5 — Stream Fails After Partial Processing

A job reads events via `Stream` and sends notifications; after 300 events, the connection drops.

**Question:** Is simply re-running the `Stream` from the start safe?

<details>
<summary>Suggested Answer</summary>

Not necessarily. Some already-sent notifications could be duplicated. You need idempotency keys, checkpoints, or reconciliation. `Stream` does not roll back side effects or provide exactly-once delivery.

</details>

### Exercise 6 — Switching from List to Slice to Filter event_type

A developer has an invalid query filtering on `event_type` and wants to change `List<SessionEvent>` to `Slice<SessionEvent>` to eliminate the error.

**Question:** Does that fix the CQL?

<details>
<summary>Suggested Answer</summary>

No. Return types only affect how results and paging are received. Cassandra still requires a valid access path via partition keys, clustering keys, or indexes. Design a read table by event type or another query solution suited to the workload.

</details>

## 24. Checklist for Choosing Derived Query Return Types

- [ ] Determined whether the read pattern expects **0/1 row** or **many rows** from schema and query conditions.
- [ ] Query includes the full partition key or a clearly designed valid access path.
- [ ] `T`/`Optional<T>` used only when cardinality is genuinely at most one.
- [ ] Clear rule for "not found", never conflating absence with infrastructure exceptions.
- [ ] `List<T>` avoided for unbounded result sets.
- [ ] If using `Stream<T>`, verified module/version support, bounded query scope, and resource closing.
- [ ] If `Stream` iteration triggers side effects, idempotency/checkpoints or recovery procedures are in place.
- [ ] If UI needs incremental loading, `Slice<T>`/paging state used instead of loading everything and slicing.
- [ ] Distinguished `LIMIT` from driver page size and total query row count.
- [ ] Avoided offset-style pagination or assuming direct jumps to page N.
- [ ] Cursors are bound appropriately to user, tenant, query, filters, sort, and version.
- [ ] Accepted or designed around the lack of cross-page snapshots.
- [ ] Derived query ordering/sorting stays within Cassandra's supported clustering order.
- [ ] Tie-breaker included for results sharing equal timestamps.
- [ ] Verified Java property names, nested `key.sessionId` paths, and generated CQL.
- [ ] Tested entities/constructors/converters with real data for each return type.
- [ ] Measured heap usage, page counts, latency, and replica load on representative data.
- [ ] Tested queries in an environment with matching RF, CL, and topology.
- [ ] Multi-partition merges designed explicitly rather than assumed from `List`/`Stream`/`Slice`.
- [ ] Integration tests cover empty/one/many rows, multi-result cardinality errors, timeouts, and next-page fetching.

**Key takeaway:** **`T`** and **`Optional<T>`** belong to queries returning at most one entity; **`List<T>`** fits small, bounded sets; **`Stream<T>`** supports sequential consumption within a tightly controlled lifecycle; and **`Slice<T>`** serves resumable chunked loading. Regardless of return type, **Spring Data Cassandra still must generate valid CQL aligned with partition keys, clustering order, and consistency policies**. Designing tables around read patterns comes first; picking the right return type then makes the Java API safe, clear, and operable at distributed scale.
