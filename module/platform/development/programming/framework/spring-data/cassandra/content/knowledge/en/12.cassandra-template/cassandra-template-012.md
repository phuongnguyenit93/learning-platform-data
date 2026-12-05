# Combining Template with CqlTemplate or the Java Driver When Needed

In a **Spring Data Cassandra** application, not every data operation has to go through the exact same API. **`CassandraTemplate`** fits when working with entities and mapping metadata; **`CqlTemplate`** fits when the CQL query is already fixed and results should be mapped manually via a `RowMapper` or callback; and the **Java Driver with `CqlSession`** fits when you need fine-grained control over statements, asynchronous paging, or specialized Cassandra responses.

This lesson belongs to the **CassandraTemplate** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module's goal is accessing Apache Cassandra through entity mapping, repositories, `CassandraTemplate`, and CQL while understanding query-driven table design, partition keys, consistency levels, paging, and performance trade-offs in a distributed data model. Picking the right tool makes code clearer, yet **no tool can bypass partition key constraints or turn a broad scan into a good query**.

**After this lesson, you will be able to:**

1. Accurately distinguish the responsibilities of `CassandraTemplate`, `CqlOperations`/`CqlTemplate`, and `CqlSession`.
2. Use `CassandraTemplate.getCqlOperations()` to run lower-level CQL and map projections **without creating new connections**.
3. Intentionally move from entity mapping to `RowMapper`, and down to prepared statements/the driver when needed.
4. Handle paging, consistency, LWTs, errors, and timeouts in line with Cassandra semantics.
5. Structure code and tests so multiple API layers coexist without duplication or data inconsistency.

## 1. Three Access Levels, One Connection Infrastructure

Spring Data Cassandra layers multiple abstractions over the Java Driver:

```mermaid
flowchart TB
    A["Business Service"] --> B["Repository (fixed CRUD/queries)"]
    A --> C["CassandraTemplate: entity + Query/Criteria"]
    A --> D["CqlOperations / CqlTemplate: CQL + RowMapper"]
    A --> E["CqlSession: PreparedStatement, async, driver API"]
    B --> C
    C --> F["Spring Data mapping/conversion"]
    C --> D
    F --> D
    D --> G["Shared CqlSession"]
    E --> G
    G --> H["Java Driver: routing, connection pool, retry, paging"]
    H --> I["Apache Cassandra: coordinator and replicas"]
```

The diagram depicts **responsibilities**; not every method necessarily traverses every box in this exact chain. In modern Spring Data Cassandra implementations, `CassandraTemplate` uses `CqlOperations` underneath to execute CQL statements and converters to map entities. `CqlOperations` is the interface; `CqlTemplate` is its common implementation. `CqlSession` is an **application-scoped** Java Driver object, not a fresh connection opened per query.

| Component | Typical Inputs | Typical Outputs | Auto-Maps Entities? |
| --- | --- | --- | --- |
| `CassandraTemplate` | `Query`, `Criteria`, `InsertOptions`, entity class | Entities or mapped operation results | **Yes**, via `@Table` and converters |
| `CqlOperations` / `CqlTemplate` | CQL string, bound arguments, `RowMapper`/callback | DTOs, scalars, lists per mapper | **Does not infer entities** from raw CQL alone |
| `CqlSession` | `SimpleStatement`, `PreparedStatement`, `BoundStatement` | `ResultSet`, `AsyncResultSet`, `Row` | **No**, use driver APIs or convert manually |

**Key point:** regardless of which template you use, everything still rests on Cassandra's **schema, partition keys, replication factor, and consistency level**. Switching APIs changes the abstraction level and control surface, not how data is distributed.

## 2. One CQL Table Throughout the Lesson

Suppose a booking platform records events per tenant by day. One screen fetches the 20 most recent events for a tenant/day; operations tooling sometimes only needs a DTO with timestamp, event ID, and status.

```sql
CREATE TABLE IF NOT EXISTS booking_events_by_tenant_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    status text,
    source text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

**Key analysis:**

- **Partition key:** `(tenant_id, event_day)`. Both columns must be supplied to locate an exact partition.
- **Clustering columns:** `occurred_at` descending, then `event_id` ascending. They order rows inside the partition.
- **Regular columns:** `status`, `source`, and `payload`. They do not automatically serve as efficient cluster-wide search filters.

Designed query:

```sql
SELECT tenant_id, event_day, occurred_at,
       event_id, status, source, payload
FROM booking_events_by_tenant_day
WHERE tenant_id = 75c1f641-ec55-4e44-834d-a3808c913214
  AND event_day = '2026-11-25'
LIMIT 20;
```

If an API asks for "all events with `status = 'FAILED'` across all tenants," this table **does not support that directly** just because the code uses `CqlTemplate` or the driver. That requirement needs a separate table, index, or query system.

## 3. Declaring the Entity for CassandraTemplate

For Spring Data Cassandra to map this table, define the composite primary key:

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
public class BookingEventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.ASCENDING)
    private UUID eventId;

    // Add constructor, getters/setters, equals, and hashCode.
}
```

And the entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("booking_events_by_tenant_day")
public class BookingEvent {
    @PrimaryKey
    private BookingEventKey key;

    @Column("status")
    private String status;

    @Column("source")
    private String source;

    @Column("payload")
    private String payload;

    // Add constructor and getters/setters.
}
```

These snippets focus on **mapping metadata** and are not complete runnable Java classes. Before running in a project, fill in Java members and verify imports, mapping converters, and the live schema. `ordinal` ordering must match CQL; table and column names must be consistent.

**Why start with an entity?** With a stable query set and clear table, mapping keeps most business code independent of driver `Row` internals. When a specialized read path is needed, you can route just that path to `CqlOperations` without turning everything else into manual CQL.

## 4. Level 1: Using CassandraTemplate for Entities

`CassandraTemplate` uses entity metadata to construct queries and convert data between Java and Cassandra.

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class BookingEventLookup {
    private final CassandraTemplate template;

    public BookingEventLookup(CassandraTemplate template) {
        this.template = template;
    }

    public List<BookingEvent> latest(UUID tenantId, LocalDate day) {
        Query query = Query.query(
                Criteria.where("tenant_id").is(tenantId),
                Criteria.where("event_day").is(day)
        ).limit(20);

        return template.select(query, BookingEvent.class);
    }
}
```

Here `Query` supplies the full partition key. `template.select(...)` uses `@Table` and the composite key to select the table and map rows to `BookingEvent`. This lets the service work with `BookingEvent` instead of writing a `RowMapper` for every API.

### When CassandraTemplate Is a Good Fit

1. **Reading/writing entities** by primary key or valid clustering restrictions.
2. Operations needing conversions for `UDT`s, tuples, enums, or domain Java types.
3. Flexible conditions that stay within query shapes permitted by Cassandra.
4. Keeping data logic close to entity mapping and reusable across services.
5. Needing insert/update/delete options via Spring Data's supported APIs.

Example changing only `status` via `Update` instead of rewriting the whole entity:

```java
import org.springframework.data.cassandra.core.query.Update;

Query oneEvent = Query.query(
    Criteria.where("tenant_id").is(tenantId),
    Criteria.where("event_day").is(day),
    Criteria.where("occurred_at").is(occurredAt),
    Criteria.where("event_id").is(eventId)
);

template.update(
    oneEvent,
    Update.update("status", "PROCESSED"),
    BookingEvent.class
);
```

This example supplies the **complete primary key** to pinpoint a single row. Cassandra writes are timestamped mutations; updates and deletes must still account for consistency, TTL, and tombstones. Do not treat `update(...)` as a locked read-modify-write RDBMS transaction.

## 5. Why Is CqlTemplate Sometimes Needed?

Suppose an API needs only a list of **event IDs, timestamps, and statuses**, without large `payload`s or full entities:

```sql
SELECT occurred_at, event_id, status
FROM booking_events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 20;
```

You could write a template query selecting a projection, or use `CqlTemplate` to express an **explicit CQL statement** and map selected columns directly into a DTO. Benefits:

- **Makes the exact executed CQL visible** inside a DAO or query gateway.
- **`RowMapper`** builds a compact object matching the API contract without materializing the full entity.
- Callbacks handle `ResultSet` and translate exceptions into Spring's `DataAccessException` hierarchy.
- Supports specialized queries awkward to express with `Query`/`Criteria`.

`CqlTemplate` implements **`CqlOperations`** and is an underlying component already used by `CassandraTemplate`. Therefore, **you do not necessarily need to declare extra beans or open another session** just to run lower-level CQL.

## 6. Obtaining CqlOperations Directly from CassandraTemplate

A simple transition path that avoids duplicating configuration is:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.cql.CqlOperations;

CqlOperations cql = cassandraTemplate.getCqlOperations();
```

`getCqlOperations()` **returns the `CqlOperations` interface**, without forcing code to cast to `CqlTemplate`. An interface also simplifies dependency injection and mocking in unit tests.

### DTO Example with RowMapper

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.cql.CqlOperations;

public record EventSummary(
        Instant occurredAt,
        UUID eventId,
        String status) {
}

public class EventSummaryQueries {
    private final CqlOperations cql;

    public EventSummaryQueries(CassandraTemplate template) {
        this.cql = template.getCqlOperations();
    }

    public List<EventSummary> latest(UUID tenantId, LocalDate day) {
        String statement = """
            SELECT occurred_at, event_id, status
            FROM booking_events_by_tenant_day
            WHERE tenant_id = ? AND event_day = ?
            LIMIT 20
            """;

        return cql.query(
                statement,
                (row, rowNumber) -> new EventSummary(
                        row.getInstant("occurred_at"),
                        row.getUuid("event_id"),
                        row.getString("status")),
                tenantId, day);
    }
}
```

This snippet targets Java versions supporting `record` and text blocks; place classes in proper Java files before compiling. In Spring Data Cassandra versions supporting `CqlOperations.query(String, RowMapper, Object...)`, the `Object...` arguments bind to `?` placeholders in the CQL statement.

**Compared to `template.select(...)`:**

- `CqlOperations` does not infer `EventSummary` from `@Table`; the mapper is defined explicitly in code.
- The query **omits `payload`**, reducing bytes transferred and decoded when the API only needs summaries.
- The statement uses bind markers rather than concatenating user input into CQL.
- It still supplies both `tenant_id` and `event_day` to locate the partition.

This is the classic reason to **combine both APIs**: most features use `CassandraTemplate`, while specialized projections use `CqlOperations`.

## 7. CqlTemplate Is Not a Full Entity-Mapping Wrapper

`CqlTemplate` handles **CQL execution** and lets you choose how results are converted via callbacks. It **does not replace `CassandraTemplate`'s `MappingCassandraConverter`** when building entities with composite keys, UDTs, and complex tuples.

| Capability | CassandraTemplate | CqlOperations / CqlTemplate |
| --- | --- | --- |
| Table resolution via `@Table` | Yes | CQL normally specifies the table |
| `@Column`/`@PrimaryKey` mapping | Yes | Not automatic through an arbitrary `RowMapper` |
| Building `Query`, `Criteria` | Yes | Typically uses CQL strings or statements |
| `RowMapper` into small DTO | Can use projections/mapping | **Direct and explicit** |
| Using `ResultSetExtractor`/callbacks | Not its primary focus | **Yes** |
| Translating errors to Spring exception hierarchy | Yes | Yes |
| Network session management | Backed by driver | Backed by driver; **does not create a separate cluster connection** |

**Do not treat `CqlTemplate` as completely equivalent to `JdbcTemplate`.** Despite similar callback styles and method names, Cassandra does not support relational SQL JOINs and does not share RDBMS paging or transaction semantics.

### Scalar Queries and Single-Row Data

When a query genuinely returns **one row and one column**, `queryForObject` can be convenient:

```java
String status = cql.queryForObject(
    """
    SELECT status
    FROM booking_events_by_tenant_day
    WHERE tenant_id = ? AND event_day = ?
      AND occurred_at = ? AND event_id = ?
    """,
    String.class,
    tenantId, day, occurredAt, eventId);
```

This example supplies the **complete primary key of a single event**. If no row exists, the value is null, or the row count differs from expectations, handle it according to your Spring Data version's contract; never design `queryForObject` for multi-row queries expecting it to safely pick the first row.

### Using ResultSetExtractor for Special Result Processing

`CqlOperations` provides overloads accepting `ResultSetExtractor<T>`. It fits when logic needs to **inspect metadata or aggregate within a single query pass** instead of mapping rows independently.

Note: even though a callback reads results at a low level, a paged `SELECT` can still fetch additional pages as you iterate the entire result set. Bound row/byte counts and callback complexity, especially in online APIs.

## 8. When Should You Declare a Separate CqlTemplate?

If an application already has `CassandraTemplate`, **`getCqlOperations()` is usually the simplest path**. However, a DAO might need an independent `CqlOperations` bean—for example, to apply a distinct policy/monitoring configuration or in a module that does not use entity mapping.

In that case:

1. Reuse the **Spring-managed `CqlSession` or `SessionFactory`**; never open a new session per method.
2. Construct/configure `CqlTemplate` via constructors and settings supported by your Spring Data version.
3. Manage bean ownership/lifecycle clearly; if you configure a custom `CqlOperations`, be explicit about which `CassandraTemplate` uses it.
4. Avoid inconsistent configurations for timeouts, retries, consistency levels, or tracing without a clear reason.

**Design recommendation:** at call sites, depend on `CqlOperations` rather than concrete implementations whenever possible. That keeps testing and configuration changes simpler.

## 9. When Neither Template Suffices: Dropping Down to CqlSession

The Java Driver lets you work directly with `PreparedStatement`, `BoundStatement`, `ResultSet`, `AsyncResultSet`, and statement-level options. Scenarios calling for this level include:

- **Conditional writes** needing to inspect `[applied]` from CQL `IF`.
- **Asynchronous paging** and page-by-page coordination supported by the driver.
- **Execution profiles**, timeouts, idempotence flags, routing keys, or specialized driver options needing explicit control.
- Dynamic schemas where driver `Row`/`UdtValue`/`TupleValue` must be read directly.
- Administrative queries, metadata inspection, or prepared statements reused on a custom lifecycle.

This is an **intentional escape hatch**, not a recommendation to write all CRUD directly against the Java Driver.

### A Prepared Statement by Partition Key

```java
import java.time.LocalDate;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public class DriverEventQueries {
    private final CqlSession session;
    private final PreparedStatement latest;

    public DriverEventQueries(CqlSession session) {
        this.session = session;
        this.latest = session.prepare("""
            SELECT occurred_at, event_id, status
            FROM booking_events_by_tenant_day
            WHERE tenant_id = ? AND event_day = ?
            LIMIT 20
            """);
    }

    public ResultSet fetch(UUID tenantId, LocalDate day) {
        BoundStatement statement = latest.bind(tenantId, day)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setPageSize(20);
        return session.execute(statement);
    }
}
```

In a real application, manage this bean's lifecycle properly so preparing statements does not cause startup issues if Cassandra is temporarily unreachable. `CqlSession` is **injected by Spring** and must never be closed inside a request. `PreparedStatement` is reused; `BoundStatement` carries values and per-call options.

**Two points to remember:**

1. `LOCAL_QUORUM` is only an example. Actual consistency levels depend on replication factor, topology, and SLAs—and do not make partition keys more evenly distributed.
2. `setPageSize(20)` sets the target row count per **driver fetch page**; `LIMIT 20` caps the **total rows returned by the query**. They are distinct and non-interchangeable concepts.

If your goal is simply a `SELECT` mapped to a DTO, `CqlOperations` in Section 6 usually requires less code.

## 10. Java Driver Example for Conditional Writes (LWT)

Suppose business logic allows transitioning an event from `RECEIVED` to `PROCESSED` only if its current status is still `RECEIVED`.

```sql
UPDATE booking_events_by_tenant_day
SET status = 'PROCESSED'
WHERE tenant_id = 75c1f641-ec55-4e44-834d-a3808c913214
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T09:00:00Z'
  AND event_id = e85a098a-3de0-4635-b1a9-a0d417339d46
IF status = 'RECEIVED';
```

This is a **lightweight transaction / conditional mutation**. It incurs higher coordination cost than normal writes and its outcome must be checked. At the driver layer:

```java
PreparedStatement updateIfReceived = session.prepare("""
    UPDATE booking_events_by_tenant_day
    SET status = ?
    WHERE tenant_id = ? AND event_day = ?
      AND occurred_at = ? AND event_id = ?
    IF status = ?
    """);

ResultSet outcome = session.execute(updateIfReceived.bind(
    "PROCESSED", tenantId, day, occurredAt, eventId, "RECEIVED"
));

Row appliedRow = outcome.one();
boolean applied = appliedRow != null
        && appliedRow.getBoolean("[applied]");
```

**Why choose the Driver here?** The `[applied]` response determines whether the business transition succeeded. A convenience API returning only a row count or "command sent" boolean does not necessarily carry the semantics of **whether a CAS condition was applied**. If your Spring Data version's abstraction exposes full LWT results (such as `WriteResult`), you can use that; otherwise, the driver is a transparent choice.

Do not confuse **consistency level** with an `IF` condition: a write succeeding at `LOCAL_QUORUM` does not prove "written only if old status matched" unless the CQL includes a conditional clause.

## 11. Paging: When Is Driver-Level Control Needed?

In Cassandra, **LIMIT**, **page size**, and **paging state** are three distinct concepts:

| Concept | Meaning | Notes |
| --- | --- | --- |
| `LIMIT 100` | Maximum 100 matching rows returned for the entire CQL query | Does not guarantee reading only 100 physical entries when tombstones exist |
| `page size = 25` | Target row count per protocol fetch | More pages may still follow |
| `paging state` | Opaque token to fetch the next page | Must remain bound to the same query and parameters; not an `OFFSET` |

`CassandraTemplate` and Spring Data offer version-appropriate page/slice APIs. When an API needs **direct handling of state tokens, page counts, and async coordination**, the driver can be more convenient.

Example of fetching the **first page** with the asynchronous Java Driver:

```java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;

CompletionStage<AsyncResultSet> firstPage = session.executeAsync(
    latest.bind(tenantId, day).setPageSize(10)
);

firstPage.thenAccept(page -> {
    for (Row row : page.currentPage()) {
        // Map rows available in the first page.
    }
    if (page.hasMorePages()) {
        // Depending on API design, call fetchNextPage() with bounds,
        // rather than accidentally loading all pages unboundedly.
    }
});
```

This example assumes `latest` is a prepared statement with an appropriate `LIMIT`. To **actually fetch the next page**, the program invokes `page.fetchNextPage()` and manages completion stages, max page caps, timeouts, and backpressure. The comment intentionally avoids auto-fetching to prevent accidental unbounded reads.

**Key differences:**

- Synchronous `ResultSet` can fetch subsequent pages automatically while iterating.
- `AsyncResultSet` requires your code to coordinate fetching the next page.
- A "next page" API spanning multiple HTTP requests may store/pass paging state; the driver supports it, while the application must secure the token and keep the query consistent.
- If a query spans multiple daily partitions, each CQL statement has its own paging state. There is no single built-in token representing a global merged position across partitions.

**Do not drop to the Java Driver just to get `OFFSET 1_000_000`.** Cassandra pagination naturally walks forward via cursors rather than jumping to arbitrary pages in constant time.

## 12. Choosing Blocking, Async, or Reactive

The APIs discussed follow different execution models:

| Model | Common Tools | When to Use? |
| --- | --- | --- |
| **Blocking** | `CassandraTemplate`, `CqlTemplate`, `CqlSession.execute` | Synchronous services handling requests within bounded thread concurrency |
| **Asynchronous** | `AsyncCqlTemplate`/equivalent APIs, `CqlSession.executeAsync` | Integrating with `CompletionStage` to coordinate I/O without blocking caller threads |
| **Reactive** | `ReactiveCassandraTemplate`, `ReactiveCqlTemplate`, reactive repositories | End-to-end Reactor/reactive applications requiring pipeline backpressure |

**Do not mix execution models carelessly:**

- Calling blocking `execute(...)` inside a reactive event loop can stall critical threads.
- Calling `executeAsync(...)` and immediately calling `join()` everywhere forfeits async benefits.
- Reactive pipelines remain constrained by cluster capacity, in-flight limits, network latency, and partition size.
- Each execution model has its own lifecycle and APIs; verify variants in your Spring Data version.

What matters is **consistency from controller/service down to data access** and an explicit concurrency policy, not merely swapping class names.

## 13. Preserving Conversions When Dropping to Lower-Level APIs

`CassandraTemplate` understands `@Table`, `@Column`, `@PrimaryKey`, `@UserDefinedType`, `@Tuple`, and registered custom converters. When dropping down to `CqlOperations` or `CqlSession`, code may need to handle these explicitly.

| Case | CassandraTemplate | CqlOperations | CqlSession |
| --- | --- | --- | --- |
| Full row-to-entity mapping | Usually automatic via converter | Needs a `RowMapper` or explicit converter | Read `Row` directly / invoke converter |
| UDT column | Maps domain objects when configured | `RowMapper` extracts UDT values | `row.getUdtValue(...)` |
| Tuple column | Maps `@Tuple`/`@Element` when configured | Index/object mapper | `row.getTupleValue(...)` |
| Null rules / business validation | Domain layer still validates | Mapper author is responsible | Decoder author is responsible |
| Supplying valid partition key | **Still required** | **Still required** | **Still required** |

**Risk example:** a `(latitude, longitude)` tuple has two `double`s; if a manual mapper reads `getDouble(1)` into `latitude`, coordinates flip silently without throwing an exception. When migrating a read path from template to driver, write an integration test reading/writing **the exact same row** and compare objects from both paths.

### Boundaries Worth Keeping

Let repositories/templates handle primary domain entities, `CqlOperations` handle **small DTO projections**, and the driver handle specialized metadata, statements, or async/LWT details. Never reimplement three separate conversion rules for the same UDT/tuple across three layers just because three APIs exist.

## 14. Managing CqlSession and Resource Lifecycles Properly

`CqlSession` is a **shared, thread-safe** Java Driver object managing metadata, connections, and multi-node routing. Once Spring Boot/Spring Data Cassandra is configured, let the application context **own** the session.

**Recommended:**

```java
@Service
public class EventGateway {
    private final CassandraTemplate template;
    private final CqlSession session;

    public EventGateway(CassandraTemplate template, CqlSession session) {
        this.template = template;
        this.session = session;
    }
    // Use template.getCqlOperations() or session when needed.
}
```

**Avoid per HTTP request:**

```java
// Anti-pattern: creating a new session for every query.
try (CqlSession temporary = CqlSession.builder()
        // ... contact points, datacenter, credentials ...
        .build()) {
    temporary.execute("SELECT release_version FROM system.local");
}
```

Opening multiple sessions multiplies connections, threads, metadata/bootstrap work, and shutdown complexity. When a session bean is Spring-managed, **never call `session.close()`** in a service method after a query finishes, as other consumers depend on it.

If you intentionally define an additional `CqlTemplate` or multiple sessions for separate clusters, explicitly design bean ownership, `@Qualifier`s, shutdown order, and driver settings. **Customizing `CqlTemplate` does not automatically require a separate session.**

## 15. Consistency, Timeouts, Retries, and Idempotence

Driver-level parameters remain critical even when calling through a Template:

1. **Consistency level** dictates how many replicas must acknowledge each operation. `LOCAL_QUORUM` requires a local-DC quorum given that DC's RF; it is not a "lock" or CAS.
2. **Request timeout** caps client/driver wait time. Raising timeouts can mask a hot partition or backlog without reducing load.
3. **Retry policies** demand care because excessive retries amplify traffic when nodes are slow; statement idempotence determines retry safety.
4. **Execution profiles** and per-statement overrides let you tailor different query shapes without creating multiple sessions.
5. **Token-aware routing** helps once the driver knows the complete partition key, yet cannot "split" a hot partition.

Switching from `CassandraTemplate` to `CqlTemplate` or `CqlSession` **does not automatically change these defaults**. For fair performance comparisons, hold CQL, consistency level, RF, topology, page size, returned byte volume, and concurrency constant.

### Consistency and LWT

LWT uses `IF` to check update conditions; standard consistency levels control replica acknowledgments. Never treat `QUORUM`/`LOCAL_QUORUM` as a substitute for conditional statements. On an `UPDATE` without `IF`, two writers can still overwrite each other logically based on write timestamps.

## 16. Safe Queries: Bind Values, Never Concatenate Arbitrary CQL

With `CqlTemplate` and the driver, you write CQL manually. Always distinguish:

- **Data values** like `tenant_id`, `event_day`, `status`: use `?` bind markers and prepared statements.
- **Table/column names, sort order, structural clauses**: cannot be bound as values; select strictly from controlled constants or allowlists.
- **Query shapes**: must match partition keys and clustering columns; never add `ALLOW FILTERING` to make a key-less query run.

Wrong:

```java
// Never concatenate user values directly into CQL:
String cql = "SELECT * FROM booking_events_by_tenant_day WHERE tenant_id = "
        + userInput;
```

Sound in principle:

```java
String cql = """
    SELECT occurred_at, event_id, status
    FROM booking_events_by_tenant_day
    WHERE tenant_id = ? AND event_day = ?
    LIMIT 20
    """;
List<EventSummary> result = cqlOperations.query(
    cql, (row, i) -> new EventSummary(
        row.getInstant("occurred_at"),
        row.getUuid("event_id"),
        row.getString("status")),
    tenantId, day);
```

This query assumes `cqlOperations` is configured. Once CQL is prepared, the driver can infer routing keys from bound values and metadata. Never treat `session.prepare` as something to run **per request** for the exact same query; prepare and reuse statements on a proper lifecycle.

## 17. Observing Performance Across Combined APIs

A single request might:

1. Use a repository to read the main entity.
2. Use `CqlOperations` to fetch a compact projection.
3. Use the driver for a conditional mutation.

This is architecturally valid, yet can quietly trigger **many CQL requests**. Measure:

| Metric | Question |
| --- | --- |
| CQL requests per API call | How many Cassandra queries does one HTTP request emit? |
| p50/p95/p99 latency | Is delay caused by server, network, mapping, or multi-query fan-out? |
| Result rows / bytes | Are too many columns, large payloads, or excess pages fetched? |
| Timeouts / retries | Are retries amplifying load on hot replicas? |
| Partition size / hot keys | Is one customer/day partition queried disproportionately? |
| Tombstones scanned | Is `LIMIT 20` scanning through huge numbers of tombstones? |
| In-flight / pool / CPU | Are app/driver concurrency limits saturated? |
| Compaction / I/O | Are TTLs/updates creating heavy background pressure? |

Never conclude "the Java Driver is always faster than Template": with identical CQL, page size, consistency, and payload, network/replica costs easily outweigh Java mapping differences. Conversely, **selecting fewer columns** via projections and cutting decoding work can improve end-to-end latency—gains coming from **query shape and returned payload**, not the API name alone.

### Reducing Logic Scatter with a Query Gateway

One clean structure:

```text
EventController
  └─ EventService
      ├─ BookingEventRepository  : Fixed CRUD / queries
      └─ EventQueryGateway       : Dedicated read/write contract
          ├─ CassandraTemplate   : Entity / query builder
          ├─ CqlOperations       : Projection RowMapper
          └─ CqlSession          : LWT / async / driver details
```

The gateway enforces **consistent partition key rules, page size limits, consistency policies, and error handling**, preventing controllers from inventing ad-hoc CQL. Keep low-level APIs inside **a small set of controlled DAOs** instead of spreading them across business services.

## 18. Layered Error Handling and Never Recreating Sessions

| Situation | Layer to Check | Appropriate Fix |
| --- | --- | --- |
| Wrong `@Table` or `@Column` | CassandraTemplate / entity mapping | Compare metadata and DDL; fix mapping |
| `RowMapper` reads un-`SELECT`ed column | CqlOperations | Align projection and mapper; check nulls |
| Bound value has wrong CQL type | CqlTemplate / Driver | Check schema and Java types before binding |
| Query missing partition key | **Schema / query shape** | Redesign table/conditions; do not switch APIs to dodge errors |
| LWT not applied | CQL `[applied]` response | Handle business conflict; do not treat as transport failure |
| Timeout / overload | Driver / cluster / partition | Inspect retries, concurrency, replica health, hot partitions |
| Paging drops or duplicates rows on mutation | CQL + app cursor | Check query stability and paging state usage |
| Session closed | Spring / driver lifecycle | Never close shared sessions inside services |
| UDT / tuple conversion error | Mapping / driver types | Check schema, ordinals, field names, and custom converters |

`CqlTemplate` **translates exceptions** into Spring Data's exception hierarchy. Direct `CqlSession` throws the **driver exception hierarchy**; if your DAO needs a uniform contract, translate exceptions at the DAO boundary rather than coupling business services to every driver exception class.

### Never Auto-Retry Every Error

Failures from invalid CQL, wrong schemas, or unmet LWT conditions **cannot be cured by infinite retries**. On timeouts, account for idempotence and the possibility that the operation **already applied on the server before the client lost the response**. Enforce explicit retry/backoff policies, concurrency bounds, and business idempotency.

## 19. Abstraction Level Selection Matrix

| Practical Need | Preferred Option | Reason |
| --- | --- | --- |
| Keyed CRUD with clear entity mapping | Repository or CassandraTemplate | Less boilerplate; reuses converters |
| Flexible entity queries with valid clustering bounds | **CassandraTemplate** | `Query`/`Criteria`, entity mapping |
| Fixed CQL returning a compact DTO | **CqlOperations / CqlTemplate** | Explicit CQL and `RowMapper` |
| Single scalar or tightly bounded aggregate | CqlOperations | `queryForObject`/`ResultSetExtractor` when contract fits |
| LWT needing `[applied]` or special metadata | Driver, or abstraction with full support | Exact response control |
| Async page-by-page coordination | Java Driver or async/reactive APIs | Explicit `AsyncResultSet` handling |
| Per-query consistency/timeout overrides | Options-supporting API or `BoundStatement` | No separate session needed |
| UDT/tuple operations through entities | CassandraTemplate | Mapping/conversion cuts manual code |
| Querying on unpartitioned/unindexed columns | **Redesign table first** | No abstraction can fix it |
| "Faster code" with identical CQL | Benchmark before changing | Avoid guesswork optimization |

**Selection rule:** use **the highest abstraction level that cleanly expresses the required semantics and performance**. Drop down a layer only for concrete needs that higher APIs do not support conveniently.

## 20. Real-World Scenario: A Service with Three Data Flows

A booking management system has:

- **Flow A – inspect event details:** needs the full entity for business logic.
- **Flow B – timeline:** needs only the 20 latest events with a few small fields, at very high QPS.
- **Flow C – event processing:** changes status only if not already processed by another worker.

Design:

1. **Flow A:** `CassandraTemplate` or repository, leveraging entity mapping when reading by full primary key.
2. **Flow B:** `CqlOperations.query(...)` with `RowMapper<EventSummary>`, selecting exact columns and full `(tenant_id, event_day)` to trim payload.
3. **Flow C:** prepared conditional `UPDATE ... IF status = ?` via `CqlSession` when `[applied]` inspection is required.

All three share **one Spring-managed `CqlSession`**, rather than spawning three independent cluster connection managers. Each flow tracks its own metrics, retry policy, and concurrency limits.

### Why Is This Better Than "Use the Driver Everywhere"?

Entities can be complex, involving UDTs and tuples. Hand-writing all mapping on every request risks schema drift, missed null checks, and wrong ordinals. Keeping entity mapping in Flow A saves effort.

### Why Not "Use CassandraTemplate Everywhere"?

Flow B prioritizes **a small projection and explicit `RowMapper`**; Flow C needs **exact conditional statement responses**. Using lower-level APIs for those two cases can be clearer than forcing every need through one convenience method.

**Important:** all three paths must still be tested against the same schema and representative data. In particular, LWTs and normal writes have different semantics; consistency alone does not turn a normal write into a conditional write.

## 21. Common Pitfalls

| Pitfall | Consequence | Replacement |
| --- | --- | --- |
| Creating `new CqlSession` in each query DAO | Pool/metadata/thread leaks or heavy overhead | Inject the Spring-managed session bean |
| Creating a new `CqlTemplate` just to run one query API | Config/ownership duplication | Start with `template.getCqlOperations()` |
| Assuming `CqlTemplate` auto-maps full entities | Mapper misses fields or UDTs/tuples | Use `CassandraTemplate` or explicit converters |
| Concatenating `tenant_id` into CQL | Parse errors, injection risk, breaks prepare/routing | Bind `?` parameters |
| Adding `ALLOW FILTERING` to bypass missing partition keys | Broad scans, unstable latency | Query-driven tables or suitable indexes |
| Treating `queryForObject` as "take first row regardless of count" | Violates row-count contracts | Use matching keys/limits |
| Treating `setPageSize(20)` as `LIMIT 20` | May accidentally read more pages | Separate total limit from page fetch size |
| Calling `session.close()` after a query | Breaks the shared session | Let Spring close it on context shutdown |
| Treating unapplied LWT as a network error | Unnecessary retries or wrong business logic | Inspect `[applied]` and report conflict |
| Assuming API switching optimizes throughput | Leaves hot partitions, tombstones, payloads untouched | Measure and fix query/data model |
| Using callbacks to read unbounded rows | Spikes heap, latency, and network load | Bound pages, rows, and bytes |

## 22. Practice Lab: Comparing Three API Levels

**Step 1 — Create table:** use the `booking_events_by_tenant_day` DDL from Section 2 in a practice keyspace and seed data for one tenant on one day. Ensure each `event_id` is a valid UUID and `occurred_at` establishes deterministic ordering.

**Step 2 — CassandraTemplate:** invoke `latest(tenantId, day)` from Section 4 and verify the entity and composite key map accurately. Confirm at most 20 rows are returned.

**Step 3 — CqlOperations:** invoke `EventSummaryQueries.latest(...)` from Section 6. Cross-check `event_id`, `status`, and `occurred_at` against the mapped entities. Verify the DTO **excludes `payload`**.

**Step 4 — CqlSession:** prepare the CQL statement from Section 9, bind the same `tenantId/day`, and read `Row`s. Verify row count and ordering match the first two paths.

**Step 5 — Conditional update:** insert a row with `status = 'RECEIVED'`. Run the conditional update from Section 10: the first call yields `[applied] = true` (when data satisfies the condition); running it again with `status = 'RECEIVED'` yields `[applied] = false`. Practice in an isolated environment without assuming external competing writes outside the test.

**Step 6 — Benchmark:** hold query shape, page size, consistency, row count/payload, and concurrency constant while comparing client latency across all three paths. When changing projections, note that gains reflect **reduced data volume**, not purely framework overhead.

**Step 7 — Test a data-model error:** write a query filtering solely by `status` and analyze why the table rejects or poorly supports it. Do not enable `ALLOW FILTERING` to "pass" the check on large datasets.

## 23. Knowledge Self-Check

**Question 1.** When you already have `CassandraTemplate`, what is the simplest way to use lower-level CQL features without opening a new session?

<details>
<summary>Suggested Answer</summary>

Retrieve `CqlOperations` via `cassandraTemplate.getCqlOperations()`. It is already integrated by Spring Data Cassandra and supports `query(...)`/`RowMapper`.
</details>

**Question 2.** CQL returns three columns, and a service needs a compact DTO. Why can `CqlOperations` be a good fit?

<details>
<summary>Suggested Answer</summary>

`RowMapper` constructs DTOs directly from selected columns without materializing a full entity. `CassandraTemplate`/projections can also work; pick whichever is clearest to maintain.
</details>

**Question 3.** Does `CqlTemplate` automatically understand `@Table` and convert every `Row` into an entity like `CassandraTemplate`?

<details>
<summary>Suggested Answer</summary>

Not automatically from raw CQL alone. `CqlTemplate` focuses on CQL execution and callbacks/`RowMapper`; `CassandraTemplate`'s Spring Data entity mapping sits one layer higher.
</details>

**Question 4.** Why doesn't `setPageSize(10)` mean the query returns at most 10 rows total?

<details>
<summary>Suggested Answer</summary>

Page size controls fetch chunk size. When more pages exist, the driver can fetch them; only CQL `LIMIT` caps total matching rows returned by the query.
</details>

**Question 5.** An `UPDATE ... IF status = 'RECEIVED'` runs without transport errors, yet `[applied] = false`. Should you report "update succeeded"?

<details>
<summary>Suggested Answer</summary>

No. The LWT condition failed. Handle the conflict or already-processed state according to business logic rather than equating network success with an applied update.
</details>

**Question 6.** Does switching from `CassandraTemplate` to the Java Driver make a query missing `tenant_id` and `event_day` run efficiently?

<details>
<summary>Suggested Answer</summary>

No. Partition keys are dictated by the schema. Design a new table or index for that access pattern instead of dropping down an API layer to dodge Cassandra rules.
</details>

**Question 7.** Why must you never close `CqlSession` inside a `finally` block of a DAO method?

<details>
<summary>Suggested Answer</summary>

The session is a shared resource across requests and templates. Closing it breaks other queries. The Spring context or session owner manages its lifecycle.
</details>

**Question 8.** When using `CqlOperations` and the Driver, what extra checks are needed for UDTs and tuples?

<details>
<summary>Suggested Answer</summary>

Verify CQL type metadata, UDT field names, tuple ordinals, null values, and custom conversions. Bypassing entity converters puts correctness responsibility on manual mappers/decoders.
</details>

## 24. Implementation Takeaways

- **`CassandraTemplate`** is for entity mapping and query builders, suiting most operations with clear schemas and access paths.
- **`CqlOperations`/`CqlTemplate`** is for direct CQL with `RowMapper` and callbacks. Obtain it via **`CassandraTemplate.getCqlOperations()`** without creating a new session.
- **`CqlSession`** is for prepared statements, LWT responses, async paging, or driver details not conveniently exposed by higher abstractions.
- **Do not drop to lower APIs prematurely**: manual code increases responsibility for mapping, errors, paging, and observability.
- **Reuse `CqlSession` and close it only with the application lifecycle**; never create/close sessions per request.
- **Parameter binding, complete partition keys, consistency, and paging** remain essential regardless of which API you use.
- **Switching APIs cannot fix a flawed data model**: hot partitions, scans, tombstones, and excessive round-trips must still be solved at the schema and query-shape levels.
- **Using multiple abstraction levels in one application is normal** when each level has a clear role and is tested against the same schema and representative data.

### References

- [Spring Data Cassandra – CQL Template API](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
- [Spring Data Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra – CqlOperations API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/cql/CqlOperations.html)
- [Spring Data Cassandra – CassandraTemplate API](https://docs.spring.io/spring-data/cassandra/docs/4.5.9/api/org/springframework/data/cassandra/core/CassandraTemplate.html)
- [Apache Cassandra Java Driver – Core manual](https://apache.github.io/cassandra-java-driver/4.18.0/core/)
- [Apache Cassandra Java Driver – Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/)
- [Apache Cassandra – Data modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
