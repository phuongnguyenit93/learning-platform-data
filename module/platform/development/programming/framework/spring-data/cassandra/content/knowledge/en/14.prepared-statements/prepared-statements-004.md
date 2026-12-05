# Preparing Statements via CqlTemplate, CassandraTemplate, and Repository

**Prepared statements** are a key Apache Cassandra mechanism: the application prepares the **CQL statement structure** and then **binds parameter values** for each execution. For repeated queries, this avoids rebuilding CQL strings containing concrete values, leverages data type metadata, and helps the Java Driver compute the routing key when the statement supplies the full partition key. However, **merely using `?` parameters is not enough to assert that every query path is server-side `PREPARE`d and cached identically**.

This lesson belongs to the **Prepared statement** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module covers accessing Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL; it also emphasizes query-driven table design, understanding partition keys, consistency, paging, and controlling performance in a distributed model. We will compare **`CqlTemplate`/`CqlOperations`**, **`CassandraTemplate`**, **Repository**, and **`CqlSession`** so you know at which layer to prepare and execute statements.

**Objectives after this lesson:**

1. Distinguish `PREPARE`, `PreparedStatement`, `BoundStatement`, bind markers, and parameterization.
2. Write safe parameterized queries via `CqlOperations`, `CassandraTemplate`, and Repository.
3. Know when to use `CqlSession.prepare(...)` for **explicit prepared statement control**.
4. Avoid building statements with per-request literals, creating new sessions, or preparing pointlessly.
5. Control routing keys, consistency level, page size, null/UNSET, schema changes, and error handling.
6. Choose the right API without expecting prepared statements to fix a flawed data model.

## 1. Why use prepared statements?

Suppose an API fetches a tenant's events for a given day. Concatenating values directly into CQL creates a new string on every request:

```java
// DO NOT: CQL string assembled directly from input data.
String cql = "SELECT event_id, status FROM events_by_tenant_day " +
    "WHERE tenant_id = " + tenantInput +
    " AND event_day = '" + dayInput + "' LIMIT 25";
```

This approach introduces several risks:

- **Data and CQL syntax are mixed**, risking syntax errors and CQL injection when input is mishandled.
- Different tenant/day values produce many **distinct statement strings**, preventing reuse of a single prepared query shape.
- Formatting UUIDs, dates, timestamps, and strings is pushed onto manual code, which is error-prone.
- It is harder to observe and group queries by **query shape** when logs contain constantly changing literals.

Instead, use a CQL statement with **bind markers**:

```sql
SELECT event_id, status
FROM events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?
LIMIT 25;
```

To Cassandra, this is a single **fixed query shape**; each call differs only in two typed values. In the Java Driver, the application can `prepare` that statement once and `bind` values for each request.

### Two related but distinct concepts

**Parameterization (parameter binding)** means passing values separately from the CQL text. **Server-side preparation (prepare)** is the step where Cassandra processes the statement structure and returns metadata/an ID for a prepared statement. A framework may provide an API that accepts parameters and then **manage the execution path internally**; do not assume a framework always sends `PREPARE`, caches everything, or uses the exact same mechanism across all versions just because a method accepts arguments.

## 2. How prepared statements work via the Java Driver

```mermaid
sequenceDiagram
    participant A as Spring service
    participant D as CqlSession / Driver
    participant C as Cassandra node
    A->>D: prepare(CQL with bind markers)
    D->>C: PREPARE (when needed)
    C-->>D: Prepared ID + variable/result metadata
    D-->>A: PreparedStatement
    A->>D: prepared.bind(tenantId, day)
    D->>C: EXECUTE with bound values
    C-->>D: Rows / paging state
    D-->>A: ResultSet / Rows
    Note over D,C: Driver handles caching/reprepare depending on node, session, and version
```

Key objects:

| Object | Role | Typical lifecycle |
| --- | --- | --- |
| `CqlSession` | Logical interface to the cluster, managing driver/pool/metadata | Shared bean across the application lifecycle |
| `PreparedStatement` | Prepared CQL query along with parameter metadata | Reused for the **same query shape** |
| `BoundStatement` | Prepared statement bound with **concrete values** and execution options | Created per operation/request |
| `ResultSet`/`AsyncResultSet` | Returned rows and pagination state | Scoped to each statement execution |
| Spring `CqlOperations` | API for running CQL, binding args, `RowMapper`, and callbacks | Reused with Spring infrastructure |
| Spring `CassandraTemplate`/Repository | Entity mapping and query abstractions | Beans reused with Cassandra infrastructure |

In Java Driver 4.x, `PreparedStatement` can be shared across threads. Driver v4 statement/builder types follow an **immutable** design; customization methods such as `setConsistencyLevel(...)` typically **return a new statement**. Therefore, always keep the returned value:

```java
BoundStatement bound = prepared.bind(tenantId, day)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(25);
```

Never call a setter and discard its return value assuming a shared object was mutated. Likewise, **never create a new `CqlSession` to execute each bound statement**: the session already manages connections and topology.

### The server side is not an unconditional "cluster-wide cache"

Prepared statements are tied to **CQL and keyspace/schema context**; the driver supports caching and can auto-reprepare when a node no longer remembers a prepared ID (e.g., after a node restart). Do not assume every node in the cluster holds the same prepared metadata forever. Too many shifting query shapes increase prepare work, cache entries, and the risk of resource pressure on Cassandra.

## 3. CQL schema used across examples

The application stores tenant booking events by day:

```sql
CREATE TABLE IF NOT EXISTS events_by_tenant_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    status text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

**Meaning of the keys:**

- `(tenant_id, event_day)` is the **composite partition key**, determining the token and replicas.
- `occurred_at` and `event_id` are **clustering columns**, defining row ordering and position within the partition.
- `status` and `payload` are regular columns. Having a prepared statement **does not turn these columns into search indexes**.

Primary query:

```sql
SELECT occurred_at, event_id, status
FROM events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?
LIMIT 25;
```

This query includes the full partition key, selects only the needed columns, and bounds the result size. It is a strong candidate for preparing and reusing because many tenants and days share **one CQL structure**.

### A prepared query can still be very expensive

```sql
-- Unsuitable for this table without a dedicated access path/index:
SELECT * FROM events_by_tenant_day
WHERE status = ?;
```

Even though a prepared statement binds `status`, Cassandra **still needs a partition condition or a designed query path**. If a query lacks the partition key, Cassandra may reject it or perform wide scans via inappropriate filtering/indexing. **Preparing a statement does not alter data distribution.**

## 4. Explicit preparation via CqlSession

This is the most transparent approach when you need to prove that code **explicitly calls driver prepare**.

```java
import java.time.LocalDate;
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public class EventQueries {
    private final CqlSession session;
    private final PreparedStatement latestByDay;

    public EventQueries(CqlSession session) {
        this.session = session;
        this.latestByDay = session.prepare("""
            SELECT occurred_at, event_id, status
            FROM events_by_tenant_day
            WHERE tenant_id = ? AND event_day = ?
            LIMIT 25
            """);
    }

    public ResultSet latest(UUID tenantId, LocalDate day) {
        BoundStatement query = latestByDay.bind(tenantId, day)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setPageSize(25);
        return session.execute(query);
    }
}
```

This example assumes `CqlSession` is already a Spring-managed bean and the schema/keyspace is ready when `EventQueries` is constructed. Real applications must decide whether to prepare at startup or lazily on demand, especially to handle cases where the cluster is not yet ready; **do not catch initialization errors and silently report the service as ready** if every API depends on Cassandra.

### Execution sequence

1. Spring injects the **shared `CqlSession`** into `EventQueries`.
2. The constructor calls `prepare(...)` **once for the query shape**. `PreparedStatement` is stored as a reusable field.
3. On each request, `bind(tenantId, day)` binds values matching the **CQL types** of the two bind markers.
4. The bound statement applies execution options if needed.
5. `session.execute(...)` returns results; the DAO layer maps `Row` to DTOs or forwards them in a controlled way.

This snippet demonstrates the Java Driver contract; in real projects, return DTOs or bounded slices rather than letting `ResultSet` leak across service/controller boundaries.

### Positional vs. named binding

With `?` markers, `bind(tenantId, day)` assigns values in order of appearance. The driver also provides APIs to set values by variable name/ID from prepared metadata when appropriate. Note that **variable names might not match Java property names**, and if a column appears multiple times in a CQL statement, named binding requires extra care. For simple examples with two markers, positional binding is clear and easy to test.

## 5. Via CqlTemplate / CqlOperations: parameterized CQL

`CqlOperations` is the interface for CQL operations in Spring Data Cassandra; `CqlTemplate` is the standard implementation. When you already have a `CassandraTemplate`, you can obtain low-level CQL operations via:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.cql.CqlOperations;

CqlOperations cql = cassandraTemplate.getCqlOperations();
```

This **does not open a new session**. The CQL API still uses the application's configured Cassandra infrastructure.

Example parameterized query with `RowMapper`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

public record EventSummary(
        Instant occurredAt,
        UUID eventId,
        String status) {
}

public class EventSummaryGateway {
    private final CqlOperations cql;

    public EventSummaryGateway(CassandraTemplate template) {
        this.cql = template.getCqlOperations();
    }

    public List<EventSummary> latest(UUID tenantId, LocalDate day) {
        return cql.query("""
            SELECT occurred_at, event_id, status
            FROM events_by_tenant_day
            WHERE tenant_id = ? AND event_day = ?
            LIMIT 25
            """,
            (row, rowNumber) -> new EventSummary(
                    row.getInstant("occurred_at"),
                    row.getUuid("event_id"),
                    row.getString("status")),
            tenantId, day);
    }
}
```

This snippet uses Java `record` and text blocks; add the `CqlOperations`/`CassandraTemplate` imports shown above, place each public class in its proper Java file, and configure beans appropriately. The overload accepting **CQL, `RowMapper`, and bind arguments** is a common way to run parameterized CQL via Spring Data Cassandra's `CqlOperations`.

### What is guaranteed, and what needs verification?

**Guaranteed at the code level:** `tenantId` and `day` **are not concatenated into the CQL string**; the program passes them as typed arguments through the Spring Data API. Values are bound in marker order.

**Do not automatically assume:** the fact that `cql.query(...)` accepts arguments does not prove every version of Spring Data will **cache a `PreparedStatement` identically** or that a given call will skip sending `PREPARE` to a node. If your requirements demand explicit control over prepare/cache/reprepare, use `CqlSession.prepare(...)` directly or the prepared-statement/callback APIs documented for **your exact version**, and verify with metrics and logs.

### When CqlTemplate is a good fit

- Fixed CQL queries using bind markers and returning compact DTOs.
- Need a `RowMapper` to read columns by name, handle nulls, and validate results explicitly.
- Do not want to tie every projection to a full `@Table`/entity class.
- Want Spring Data exception translation for low-level CQL operations.

If most of your workload is standard CRUD/entity mapping, there is no need to rewrite every method to `CqlTemplate` just to see `?` markers.

## 6. PreparedStatement via CqlTemplate: limits of control

In Spring Data Cassandra, `CqlOperations`/`CqlTemplate` also provides **callbacks and overloads for prepared statement operations**, with details varying by version. An operation path may look like:

```text
CqlTemplate / CqlOperations
    → accepts CQL and arguments or callback
    → executes via Spring-configured CqlSession
    → returns Row / DTO / operation result
```

If the goal is simply passing parameters and reading data, `query(String, RowMapper, Object...)` is usually sufficient. If the goal is:

- **holding a `PreparedStatement` field cached strictly according to your strategy**;
- configuring `BoundStatement` with execution profiles, tracing, idempotence, or specific routing options;
- controlling when preparation happens and how re-preparation is handled;
- executing batches of multiple bound statements or driver-specific APIs;

then **direct `CqlSession`** has a clearer contract and is easier to verify.

**Do not call `session.prepare(...)` inside a per-request loop** just "to be sure it's prepared." The driver may cache by query shape, but calling it repeatedly is no better than intentional reuse and makes the code harder to reason about.

## 7. CassandraTemplate: query builder and entity mapping

`CassandraTemplate` is a higher-level abstraction that understands `@Table`, `@PrimaryKey`, `@Column`, UDT/tuple conversions, and Spring Data options. First declare the entity:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class EventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID eventId;

    // Add constructors, getters/setters, equals, and hashCode.
}
```

Entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class TenantEvent {
    @PrimaryKey
    private EventKey key;

    @Column("status")
    private String status;

    @Column("payload")
    private String payload;

    // Add constructors and getters/setters.
}
```

These are **illustrative mapping snippets**, not complete compilation units. Ensure the key class, column ordinals, and partition/clustering types match the CQL schema; add constructors, getters/setters, `equals`, and `hashCode` per your project's Spring Data conventions.

### Querying with the full partition key

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query query = Query.query(
    Criteria.where("tenant_id").is(tenantId),
    Criteria.where("event_day").is(day)
).limit(25);

List<TenantEvent> events =
        cassandraTemplate.select(query, TenantEvent.class);
```

`CassandraTemplate` uses metadata to translate objects and criteria into CQL and map `Row` back to `TenantEvent`. The table name comes from `@Table("events_by_tenant_day")`, and both key values are converted according to type mapping.

**Regarding statement preparation:** building `Query` and `Criteria` expresses intent in a type-aware manner, but **do not assert from this snippet that an explicit `PreparedStatement` has been cached in a field**. The template's CQL generation, prepare, and bind pipeline can depend on Spring Data Cassandra version, statement factory, and execution options. When you need exact control over driver preparation, use the `CqlSession` path in section 4 or check the API of your current version.

## 8. Repository: query methods and @Query with bound arguments

Repositories fit CRUD operations and repeated queries with fixed query shapes. You can use `@Query` to express CQL with **parameter markers** bound by Spring Data Cassandra:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventRepository
        extends CassandraRepository<TenantEvent, EventKey> {

    @Query("""
        SELECT tenant_id, event_day, occurred_at,
               event_id, status, payload
        FROM events_by_tenant_day
        WHERE tenant_id = ?0 AND event_day = ?1
        LIMIT 25
        """)
    List<TenantEvent> latest(UUID tenantId, LocalDate day);
}
```

`?0` and `?1` in `@Query` are **Spring Data**'s positional method parameter notation, distinct from raw `?` in a Java Driver `PreparedStatement`. They allow the framework to bind input values without concatenating literals.

Repositories also support derived queries (e.g., methods based on property names). In Cassandra, however, whether using a derived method or `@Query`, the query must still satisfy **valid partition key and clustering restrictions**.

### Does Repository guarantee each method is server-side prepared once?

Do not infer that solely from `@Query` or method names. The **primary contract** of Repository is entity mapping, parameter binding, and executing queries via Spring Data's abstraction; internal details of preparing, caching, and statement generation are implementation details of **a specific version**. Verify them if an optimization depends directly on the prepared statement cache.

If a query is already stable and normal options are supported by the API, **keeping the Repository** is usually easier to maintain than switching to raw driver code just on the assumption that "prepared is faster."

## 9. Comparison table of the three Spring paths and the driver

| Criterion | CqlOperations / CqlTemplate | CassandraTemplate | Repository | Direct CqlSession |
| --- | --- | --- | --- | --- |
| Abstraction level | CQL + callback/RowMapper | Entity + Query/Criteria | CRUD/query interface | Java Driver |
| How values are passed | Bind args / prepared callbacks per API | Criteria/entity mapping | Method params, `@Query` markers | `PreparedStatement.bind(...)` |
| Explicit `PREPARE` control | Depends on API overload/callback/version | Typically not exposed at call site | Not exposed in interface | **Most explicit** |
| App-field `PreparedStatement` cache | May require explicit driver path | Not primary focus | Not interface contract | **Easy to control directly** |
| Entity mapping | Manual via RowMapper or converter | **Yes** | **Yes** | Manual `Row` mapping / converters |
| Per-statement options | API-dependent | Via supported Query/options | Via annotations/config/version | **Broadest** |
| Clarity for CRUD | Medium | Good | **Best** | More boilerplate |
| Small projections | **Very suitable** | Suitable when mapping supports it | Suitable if projections/query methods support it | Suitable, requires manual mapping |
| Special paging needs | Version-dependent callbacks/APIs | Spring Data paging APIs | Slice/paging depending on version | **Direct control** |

You do not have to pick a single API for the entire application. A maintainable architecture can use Repository for CRUD, `CassandraTemplate` for flexible queries, `CqlOperations` for projections, and `CqlSession` for cases that genuinely need full prepare/driver control.

## 10. Reusing prepared statements and avoiding cache overflow

**Prepared statements are most effective when the same query shape is executed many times** with different values:

```text
Query shape A: WHERE tenant_id = ? AND event_day = ? LIMIT 25
    → tenant A, day X
    → tenant B, day X
    → tenant A, day Y

PreparedStatement A: one structure, many BoundStatements.
```

Conversely, if code changes the **CQL syntax** on every request:

```sql
SELECT ... FROM events_by_tenant_day WHERE tenant_id = ... LIMIT 10;
SELECT ... FROM events_by_tenant_day WHERE tenant_id = ... LIMIT 11;
SELECT ... FROM events_by_tenant_day WHERE tenant_id = ... LIMIT 12;
```

then many query shapes are created. The goal is not to forbid all dynamic queries, but to **bound the number of structural variants**, separate values from CQL, and cache/reuse genuinely repeated statements.

### Three variable groups that often alter query shape

1. **Table, column, keyspace names, or sort direction**: these are not bindable data like a `UUID`. Use controlled allowlists/configuration.
2. **Optional condition lists**: adding/removing `WHERE` predicates changes the CQL statement. Bound valid query combinations and test each one.
3. **`LIMIT`, TTL, or options**: certain syntactic positions and versions allow bind markers; do not generalize that every CQL token can be bound. If flexible limits are required, use APIs and syntax supported by **your Cassandra/driver version**, or cap the allowed query shapes.

**Operational warning:** "preparing every generated statement" is not a cure for slowness. It can increase preparation work and tracked statements when query shapes proliferate.

## 11. Prepared statements and routing keys

In Cassandra, the driver can prefer appropriate replicas when it can determine the partition's token. For the table:

```sql
PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
```

a query needs **both `tenant_id` and `event_day`** to determine the full partition key.

```java
BoundStatement query = latestByDay.bind(tenantId, day);
```

When `PreparedStatement` contains column metadata for the relevant bind markers, the driver has the basis to compute the **routing key** and select a coordinator/replica via its load-balancing policy. However:

- Having a prepared statement **does not guarantee** the driver always has routing key info for every CQL statement.
- Without the full partition key, a single token cannot be derived under the table's design.
- **Token-aware routing does not split a hot partition**; heavy traffic for the same key still hits the same replica set.
- Contact points are only for bootstrap; the driver does not route all requests solely through the initial contact point.

**Lesson:** Prepared statements support efficient routing when paired with a **good schema and query shape**; they do not replace partition key design.

## 12. Binding the right types: UUID, date, timestamp, null, and UNSET

Bind markers have **CQL types** inferred from prepared statement metadata. Common Java types:

| CQL type | Typical Java Driver type | Example |
| --- | --- | --- |
| `uuid` | `UUID` | `UUID.fromString(...)` |
| `date` | `LocalDate` | `LocalDate.of(2026, 11, 25)` |
| `timestamp` | `Instant` | `Instant.parse("2026-11-25T03:00:00Z")` |
| `text`/`varchar` | `String` | `"CREATED"` |
| `int` | `Integer`/`int` | `25` |
| `bigint` | `Long`/`long` | `250000L` |

### Null and UNSET are not the same

In Cassandra write operations:

- **Binding null** to a column can write a null / delete the value, creating a **tombstone** depending on the mutation.
- **UNSET** (where supported by CQL/version/operation) tells the server to **ignore** that bind marker, leaving the column unchanged.
- **Not passing a value** and **passing null** behave differently; framework convenience methods can dictate how the mutation is built.

Example from Java Driver 4.x (illustrating the concept; do not apply blindly to primary keys):

```java
BoundStatement statement = prepared.bind()
        .setUuid(0, tenantId)
        .setLocalDate(1, day);

// For a CQL UPDATE with a marker on a non-key column:
// statement = statement.setToNull(index);
// statement = statement.unset(index);
```

Before calling `setToNull`/`unset`, verify the **statement, column, marker index, and support** in Cassandra/driver. **Never bind null or UNSET for required partition key components** expecting the query to search all partitions.

### Named markers, ordering, and schema evolution

If a statement has multiple `?` markers, keep the bind order well tested. Two markers that are both `uuid`—if `tenantId` and `eventId` are swapped—may not trigger a type error yet read or write the wrong data. For tuples/UDTs, use the exact keyspace type and accurate ordinals/field names.

## 13. Consistency, TTL, and per-execution parameters

A prepared statement only describes **query structure and metadata**; operational choices belong on the **bound statement or execution profile** depending on the use case:

```java
BoundStatement query = latestByDay.bind(tenantId, day)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setPageSize(25);
```

`LOCAL_QUORUM` is an example, **not a universal default for every cluster**. With multi-datacenter replication, local quorum governs replica responses in the local DC; weigh business requirements, RF, and topology when choosing consistency. One `PreparedStatement` can be executed with many `BoundStatement` instances carrying different options.

TTL is a **write** option that logically expires data after a duration; it does not immediately reclaim physical disk space. In Spring Data, you can use insert/update options supported by your version or controlled CQL with `USING TTL`. **Do not change multiple parameters simultaneously during a benchmark** and attribute the result solely to "preparing the statement."

### Difference between prepared statements and idempotence

A `prepare`d statement does not automatically become **idempotent**. For example:

- An `INSERT`/`UPDATE` setting deterministic values behaves differently from a counter increment or LWT.
- Retrying after a timeout can resend an operation that the server already applied on the prior attempt.
- Idempotence and retry policies are **separate decisions** grounded in the CQL statement and business rules.

Do not enable unbounded retries just because you use prepared statements; doing so can amplify load during traffic spikes.

## 14. Paging: LIMIT is not page size

This is a common point of confusion when moving from Repository to the driver:

| Mechanism | Meaning |
| --- | --- |
| `LIMIT 25` | Maximum total rows returned by the CQL statement |
| `setPageSize(25)` | Target size of **each fetched page** |
| `paging state` | Opaque token used to resume reading the next page |
| `OFFSET 1000` | Not Cassandra's random-access pagination model |

With `LIMIT 25` and `setPageSize(25)`, the query typically returns results in one page when row sizes and limits permit; however, **do not deduce** the entire paging system from those two numbers alone.

If you omit `LIMIT` and keep page size 25:

```java
// Without LIMIT in the CQL query, there may be many pages.
BoundStatement query = prepared.bind(tenantId, day)
        .setPageSize(25);
```

Synchronous `ResultSet` automatically fetches the next page while iterating. `AsyncResultSet` requires explicitly calling `fetchNextPage()`; when building multi-page APIs, manage paging state in strict accordance with query shape, parameters, and driver version.

### Repository/Template does not enable OFFSET

Spring Data's `Slice`, paging APIs, or query builders make pagination more convenient, yet Cassandra still operates via **cursors/paging state** and does not support jumping to high page numbers in constant time.

If a query reads across multiple day partitions, one partition's paging state **is not a global cursor** across all buckets. You must implement multi-source merging/cursor tracking and limit concurrent queries.

## 15. Preparing statements for writes and LWT

Prepared statements are also useful for `INSERT`, `UPDATE`, and `DELETE` when commands repeat with the same structure:

```sql
UPDATE events_by_tenant_day
SET status = ?
WHERE tenant_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
```

Java example:

```java
PreparedStatement updateStatus = session.prepare("""
    UPDATE events_by_tenant_day
    SET status = ?
    WHERE tenant_id = ? AND event_day = ?
      AND occurred_at = ? AND event_id = ?
    """);

session.execute(updateStatus.bind(
        "PROCESSED", tenantId, day, occurredAt, eventId));
```

The CQL statement specifies the **full primary key** and is parameterized. However, if two workers update concurrently, an unconditional write follows Cassandra's timestamp/conflict-resolution semantics, **not compare-and-swap**.

### LWT: must inspect the applied result

```sql
UPDATE events_by_tenant_day
SET status = ?
WHERE tenant_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?
IF status = ?;
```

```java
PreparedStatement conditional = session.prepare("""
    UPDATE events_by_tenant_day
    SET status = ?
    WHERE tenant_id = ? AND event_day = ?
      AND occurred_at = ? AND event_id = ?
    IF status = ?
    """);

ResultSet result = session.execute(conditional.bind(
        "PROCESSED", tenantId, day, occurredAt, eventId, "RECEIVED"));

Row row = result.one();
boolean applied = row != null && row.getBoolean("[applied]");
```

LWT requires checking `[applied]`, rather than treating a completed network call as **mutation applied**. It carries higher replica coordination cost than normal writes; do not overuse LWT just because the statement can be prepared. `CqlTemplate`, `CassandraTemplate`, or repositories may support certain conditional operations depending on API/version, but when the app needs **exact driver feedback**, direct `CqlSession` is the clearest choice.

## 16. When schema changes or nodes lose prepared metadata

Cassandra's distributed model can encounter these situations:

1. **Node restart** or server-side prepared cache eviction loses the old ID; the driver may auto-reprepare according to its mechanism.
2. **Schema migration** changes tables, columns, types, or keyspaces; old prepared metadata may no longer be valid.
3. **Multi-node cluster** is mid-migration without schema agreement, or client metadata is stale.
4. **Dynamic queries** generate too many distinct prepared statements, reducing cache effectiveness.

Never write an infinite `prepare → execute → catch → prepare` loop on every error. Let the driver handle missing prepared IDs within its version's capabilities while you:

- Roll out schema migrations in a controlled way and wait for schema agreement when needed.
- Monitor schema/type mismatch errors, `PREPARE`/reprepare events, and timeouts via logs and metrics.
- Recreate statements or restart components when **the schema genuinely changes** and the app needs updated metadata.
- Bound input-driven query shapes; never prepare arbitrary table/column names.

### PreparedStatement can be tied to keyspace context

The same string `SELECT ... FROM events_by_tenant_day` executed under two different keyspaces **is not necessarily interchangeable**. Fully qualified `keyspace.table` names or session context matter for metadata, routing, and parameter types. Target the right schema/keyspace; never pass a `PreparedStatement` created on session/cluster A to session/cluster B without careful evaluation.

## 17. When to use CqlTemplate, CassandraTemplate, or Repository?

| Need | Preferred Choice | Reason |
| --- | --- | --- |
| CRUD by ID and standard entity mapping | **Repository** | Concise, easy to test; binds per Spring Data contract |
| Fixed query with clear conditions | **Repository + @Query** | Parameterized CQL and readable interface contract |
| Dynamic query still honoring partition/clustering keys | **CassandraTemplate** | `Query`/`Criteria` and entity mapping |
| Compact projection from fixed CQL | **CqlOperations/CqlTemplate** | Explicit `RowMapper` and bind arguments |
| Strict control over `session.prepare` and PS field reuse | **CqlSession** | Clear app-level lifecycle and cache control |
| LWT needing detailed `[applied]` handling | **CqlSession** or full-featured Spring API | Accurate conditional mutation semantics |
| Async paging / driver-specific options | **CqlSession** or appropriate async/reactive API | Control over bound statements and paging state |
| Query missing partition key or needing JOIN | **Redesign data model** | Switching APIs or preparing cannot bypass CQL limits |

**Guiding principle:** use the highest abstraction that faithfully expresses your data, query shape, and semantics. Do not rewrite every Repository into raw Driver calls just to see `prepare(...)` in the code.

## 18. Common mistakes and how to fix them

| Mistake or misconception | Consequence | Fix |
| --- | --- | --- |
| Concatenating UUID/date/text directly into CQL | Formatting/injection bugs, poor query shape reuse | Use bind markers and typed parameters |
| Calling `CqlSession.builder().build()` per request | Expensive connections/metadata, socket/thread exhaustion | Share one Spring-managed session bean |
| Calling `prepare(...)` per request despite fixed shape | Verbose code and unnecessary prepare/cache paths | Reuse a `PreparedStatement` field or suitable Spring API |
| Treating `CqlTemplate.query(...)` with args as proof of a single cached PS | False assumptions about implementation | Distinguish binding from explicit prepare; verify version/logs/metrics |
| Creating prepared statements with tenant/day literals | Many query shapes, poor caching, higher resource use | Use `?` for values |
| Swapping two bound parameters of the same type | Wrong query results with no type error | Test marker order/names and expected values |
| Binding null/UNSET for a partition key | Query cannot locate a partition | Always supply all required key components |
| Treating `setPageSize(25)` as `LIMIT 25` | Can still read extra pages/bytes | Distinguish page fetch size from total limit |
| Ignoring `[applied]` on LWT | Reports write success when condition failed | Inspect conditional response |
| Retrying all prepared statement errors infinitely | Amplifies load during cluster instability | Classify schema/reprepare/timeout errors and bound retries |
| Changing APIs to fix an unindexed `status` query | Incorrect reads or wide scans | Design tables/indexes for the query |
| Logging all sensitive bind values | Application data leakage | Log query shape/latency, redact sensitive values |

## 19. Measuring prepared statement effectiveness

To know whether a change helps, measure the **same CQL**, same data, and same load before and after:

| Metric | Question |
| --- | --- |
| QPS and query shape count | Are literals or arbitrary predicates multiplying CQL variants? |
| Prepare/reprepare events | Is excessive re-preparation happening during node restarts or schema changes? |
| p50/p95/p99 client latency | Did end-to-end latency actually improve? |
| Server-side latency | Is the bottleneck in replica query execution or client mapping? |
| Timeouts/retries | Is load being amplified during peak hours? |
| Bytes/rows per response | Are we selecting large `payload` when the API only needs a summary? |
| Partition size/hotness | Is a single `(tenant_id,event_day)` receiving concentrated reads/writes? |
| App CPU/GC | Are we allocating too many objects, CQL strings, or costly conversions? |
| Compaction/tombstones | Does the prepared query still scan many tombstones due to the data model? |

When comparing APIs:

1. Keep the **same query shape**, partition key, `LIMIT`, page size, and projected columns.
2. Keep the **same consistency level, RF/topology**, data, and concurrency.
3. Warm up connections/sessions and repeat runs to reduce noise.
4. Separate **initial prepare time** from **repeated bound-statement execution time** when measuring caching benefits.
5. Do not conclude "Driver is faster than Template" if the Driver test selects fewer columns or skips conversions without counting downstream DTO mapping cost.

**Note:** not all prepared-cache metrics are enabled out of the box in the driver or Spring Boot; check metrics configuration, version, and observability support. Never infer a "cache hit" purely from low latency.

## 20. Hands-on lab: the same query across three APIs

The goal is to read the 25 newest events for one tenant on one day using **CqlOperations**, **CassandraTemplate**, and **Repository**, and compare them against the driver's **explicit prepared statement**.

**Step 1 — Prepare the table and data:** create `events_by_tenant_day` per section 3 and insert events for two tenants across multiple days. Run only in a lab or authorized test environment.

**Step 2 — Driver explicit prepare:**

```java
PreparedStatement ps = session.prepare("""
    SELECT occurred_at, event_id, status
    FROM events_by_tenant_day
    WHERE tenant_id = ? AND event_day = ?
    LIMIT 25
    """);

ResultSet a = session.execute(ps.bind(tenantId, day));
```

**Step 3 — CqlOperations:**

```java
List<EventSummary> b = cql.query("""
    SELECT occurred_at, event_id, status
    FROM events_by_tenant_day
    WHERE tenant_id = ? AND event_day = ?
    LIMIT 25
    """,
    (row, i) -> new EventSummary(
        row.getInstant("occurred_at"),
        row.getUuid("event_id"),
        row.getString("status")),
    tenantId, day);
```

**Step 4 — CassandraTemplate:** use `Query.query(Criteria.where("tenant_id").is(...), Criteria.where("event_day").is(...)).limit(25)`. If the template returns the entity with `payload` while `CqlOperations` projects a DTO without `payload`, note that these are **two different projections**; for a fair benchmark, align them to return identical data.

**Step 5 — Repository:** use `EventRepository.latest(tenantId, day)` from section 8. Verify exact IDs, clustering order, and row count.

**Step 6 — Try different inputs:** supply various valid `tenantId` and `day` values while **keeping the CQL structure unchanged**; ensure values are bound cleanly without embedding literals in query text.

**Step 7 — Distinguish prepare vs. binding:** only the Driver in step 2 calls `prepare(...)` **explicitly in example code**. For steps 3–5, verify internal preparation behavior via your version's docs, traces, or metrics before drawing caching conclusions.

**Step 8 — Test null/missing keys:** do not pass null for tenant/day; try a query omitting `event_day` in the test environment to see why **preparing cannot bypass partition key rules**.

**Step 9 — Measure realistically:** separate initial prepare latency from subsequent executions; keep page size, consistency, schema, and payload identical when comparing.

## 21. Self-check questions

**Q1.** Are parameterizing a CQL query with `?` and server-side `PREPARE` the exact same concept?

<details>
<summary>Suggested answer</summary>

No. Parameter binding separates values from CQL structure. `PREPARE` is a server step that processes the statement and returns metadata/an ID. Frameworks may handle prepare details differently depending on the API and version.
</details>

**Q2.** Given a `@Query` containing `?0` and `?1` in a Repository, can we conclude a single Java Driver `PreparedStatement` is cached in an interface field?

<details>
<summary>Suggested answer</summary>

No. `?0` and `?1` are Spring Data binding markers; how the framework generates CQL, prepares, and caches is a version-specific implementation detail that must be verified. Repositories do not declare `PreparedStatement` fields on the interface.
</details>

**Q3.** Why is calling `CqlSession.prepare(...)` in a gateway constructor a transparent way to reuse a query shape?

<details>
<summary>Suggested answer</summary>

It explicitly creates and stores a `PreparedStatement` and calls `bind` on each request. You still need to manage startup/schema readiness, session lifecycle, and potential exceptions.
</details>

**Q4.** Does a prepared query with only `WHERE tenant_id = ?` on a table with partition key `(tenant_id,event_day)` guarantee targeting a single partition?

<details>
<summary>Suggested answer</summary>

No. The partition key is the composite of both `tenant_id` and `event_day`. To target one partition as designed, both components must be provided regardless of whether the query is prepared.
</details>

**Q5.** How do `setPageSize(25)` and `LIMIT 25` differ?

<details>
<summary>Suggested answer</summary>

Page size caps the target size of a single page fetch; `LIMIT` sets the maximum total rows the CQL query returns. Having a page size of 25 does not mean the whole query has only 25 rows.
</details>

**Q6.** How does binding null in an update differ from `UNSET`?

<details>
<summary>Suggested answer</summary>

Null can mean deleting a value and creating a tombstone; `UNSET` (when supported) skips that column/marker. Choose based on business semantics and never apply it to required partition keys.
</details>

**Q7.** A prepared `UPDATE ... IF status = ?` finishes executing with no network error. Is the update guaranteed to have succeeded?

<details>
<summary>Suggested answer</summary>

Not yet. You must read `[applied]` from the LWT result. `false` means the condition was not met; it is not a transport error.
</details>

**Q8.** When should you keep `CassandraTemplate`/Repository instead of moving every query to `CqlSession`?

<details>
<summary>Suggested answer</summary>

When the higher abstraction already expresses the right query shape, semantics, and mapping, it keeps code concise and maintainable. Drop down to the driver only when you need fine-grained control over prepare, statements, options, or specific responses.
</details>

## 22. Key takeaways

- A **prepared statement** is a prepared CQL structure; a **BoundStatement** is a single execution with concrete values. `CqlSession` is long-lived and shared; `PreparedStatement` should be reused by query shape.
- **Bind markers are necessary for parameterization**, but not sufficient proof that every Spring Data path **PREPAREs/caches** the exact same way. Clearly distinguish **API contract** from **version-specific implementation details**.
- **CqlOperations/CqlTemplate** offers CQL APIs with bind arguments suited for projections + `RowMapper`. It can be obtained via `CassandraTemplate.getCqlOperations()`.
- **CassandraTemplate** uses `Query`/`Criteria` and entity mapping; **Repository** uses CRUD, derived queries, and `@Query`. Both can pass parameters safely without application code holding `PreparedStatement` fields.
- When you need exact control over `prepare`, reusing a specific PS, per-statement options, LWT `[applied]`, or async paging, **direct `CqlSession`** is the clearest choice.
- Prepared statements **cannot fix queries missing a partition key**, hot partitions, wide scans, tombstones, or broken paging logic.
- Always check **UUID/date/timestamp types, null vs. UNSET, consistency, page size, retries, schema agreement**, and node re-prepare behavior.
- Benchmark with the **same CQL, data, consistency, RF, page size, and load**, separating the initial prepare step from repeated executions.

### References

- [Spring Data Cassandra – CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
- [Spring Data Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra – Repository query methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra – Object mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Apache Cassandra Java Driver – Prepared statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Apache Cassandra Java Driver – Statement execution](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/)
- [Apache Cassandra – Data modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
