# Sorting with OrderBy or Sort Within Cassandra's Limits

## 1. Why Sorting in a Cassandra Repository Differs from Relational Databases

In **Spring Data Cassandra**, you can write repository method names like `findBy...OrderBy...` or pass a `Sort` object to express ordering requirements. In Java, the syntax looks quite similar to Spring Data JPA. However, **Apache Cassandra does not allow arbitrary sorting by any column**: `ORDER BY` capability is tightly bound to the **partition key**, **clustering columns**, and the ordering declared in the table schema.

Suppose a UI needs two ways to view a tenant's event history:

- View the **20 newest events** on a given day.
- View the **20 oldest events** on that day.

If the table is designed around those queries, the application can leverage clustering order to return results without sorting the entire dataset. Conversely, a requirement to "sort by `category` or `payload` across all tenants" does not become a valid query just because Java has `Sort.by("category")`.

This lesson belongs to the **Derived Queries** chapter of the **SPRING_DATA_CASSANDRA** module. Its scope covers using `OrderBy` in **derived query methods** and `Sort` parameters within Cassandra's limits, connecting them to entity mapping, repositories, `CassandraTemplate`, CQL, paging, and distributed performance.

**Learning objectives:**

1. Distinguish **table clustering order** from `ORDER BY` in CQL and `Sort` in Java.
2. Understand why standard sorted queries must **specify the full partition key**.
3. Understand the **declared order** of clustering columns and the rule of using **the schema order or its exact full reversal**.
4. Write `OrderBy` derived queries and controlled `Sort` usage, alongside explicit `@Query` alternatives.
5. Avoid anti-patterns: sorting regular columns, sorting across partitions, arbitrarily mixing `ASC/DESC`, fetching all rows to sort in memory, and `ALLOW FILTERING`.
6. Verify generated CQL via integration tests, checking empty results, tie-breakers, `LIMIT`, paging state, and error conditions.

## 2. Sample Schema Determining Sort Capabilities

To read events by tenant and day, we create a table:

~~~sql
CREATE TABLE events_by_tenant_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    category text,
    summary text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

| Column | Role | Meaning for Sorting |
| --- | --- | --- |
| `tenant_id` | First component of **composite partition key** | Scopes events to the tenant |
| `event_day` | Second component of partition key | Scopes events to a single day |
| `occurred_at` | **Clustering column 1** | Default order **DESC**: newest first |
| `event_id` | **Clustering column 2** | Default order **ASC** among events with identical timestamps |
| `category` | Regular column | Does **not** automatically allow `ORDER BY category` |
| `summary` | Regular column | Does **not** automatically allow `ORDER BY summary` |

Cassandra computes tokens from the **entire** `(tenant_id, event_day)` pair and distributes partitions across replicas per keyspace configuration. Inside a partition, rows are stored in clustering order of `(occurred_at, event_id)`. Therefore, **the same tenant on two different days has two logical partitions**, and primary-key `ORDER BY` creates no global order across partitions.

~~~mermaid
flowchart TD
    A[Repository: tenantId + eventDay + sort request] --> B[Locate partition from tenant_id, event_day]
    B --> C[Read rows by clustering key]
    C --> D[occurred_at DESC and event_id ASC]
    D --> E[Apply LIMIT or paging]
    E --> F[Event list returned to Java]
~~~

**Note:** clustering order is declared in **DDL**, not decided by a `findBy...OrderBy...` method name. The repository merely expresses how the application wants to read data already organized in Cassandra.

## 3. Core Rules of ORDER BY in Cassandra

### 3.1. Restricting the Partition Properly

With the sample table, a sensible query is:

~~~sql
SELECT occurred_at, event_id, category
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
ORDER BY occurred_at DESC, event_id ASC
LIMIT 20;
~~~

The `WHERE` clause provides **both parts of the partition key**. The server can walk rows inside one partition in clustering order and return at most 20 rows.

Conversely, the following statements **lack a valid standard primary-key read path** on this table:

~~~sql
-- Wrong for this access pattern: missing event_day.
SELECT * FROM events_by_tenant_day
WHERE tenant_id = ?
ORDER BY occurred_at DESC;

-- Wrong for this access pattern: no partition key.
SELECT * FROM events_by_tenant_day
ORDER BY occurred_at DESC;

-- Wrong for this access pattern: specifies day without tenant_id.
SELECT * FROM events_by_tenant_day
WHERE event_day = ?
ORDER BY occurred_at DESC;
~~~

Do not add `ALLOW FILTERING` to make those queries "work". Filtering after reading a wide set of partitions is **not equivalent** to a proper key lookup and can consume massive resources. Some versions or indexes provide extra access paths, but this lesson covers **direct primary-key queries**.

### 3.2. ORDER BY Relies Exclusively on Clustering Columns

On the table's standard key read path:

~~~sql
-- Valid: matches declared clustering order.
SELECT event_id, occurred_at
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
ORDER BY occurred_at DESC, event_id ASC;
~~~

Invalid examples:

~~~sql
-- category is a regular column, not clustering.
SELECT * FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
ORDER BY category ASC;

-- Skips the preceding clustering column.
SELECT * FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
ORDER BY event_id ASC;
~~~

Cassandra does not perform arbitrary global sorts like `ORDER BY arbitrary_column` in many RDBMSs. Passing `Sort.by("category")` from Java does not create a valid server-side index or sort operation.

### 3.3. Default Order and Full Reversal

In our example, the schema defines a **mixed clustering order**:

~~~sql
WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
~~~

Two complete sort orders are typically allowed when querying a single partition:

| Goal | ORDER BY | Assessment |
| --- | --- | --- |
| Newest first, ascending ID tie-break | `occurred_at DESC, event_id ASC` | **Matches schema** |
| Oldest first, descending ID tie-break | `occurred_at ASC, event_id DESC` | **Full reversal of schema** |
| Oldest first, ascending ID | `occurred_at ASC, event_id ASC` | **Not a valid full reversal** |
| Descending ID, skipping timestamp | `event_id DESC` | **Does not follow clustering prefix** |
| Sort by category | `category ASC` | **Not a clustering column** |

Detailed `ORDER BY` restrictions, allowable clustering column counts, and exact syntax depend on Cassandra version; for this **two-clustering-column** example, verify a full `ORDER BY` matching the schema or its full reversal. Never let clients arbitrarily choose directions per column.

A CQL query reading **oldest first**:

~~~sql
SELECT event_id, occurred_at, category
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
ORDER BY occurred_at ASC, event_id DESC
LIMIT 20;
~~~

### 3.4. Is ORDER BY Needed for Default Order?

Not necessarily. Because the table already defines a clustering order, reading one partition with a valid query and **no explicit `ORDER BY`** uses the table's default clustering order:

~~~sql
SELECT occurred_at, event_id
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 20;
~~~

This is a major reason to **design clustering order around the most frequent query**. If 95% of requests want "newest events", setting `occurred_at DESC` in DDL keeps both code and default reads simple. Explicit `ORDER BY` remains useful to state a clear read contract or request the reversed direction.

## 4. How Do Derived Queries Work?

A Spring Data **derived query** is a repository method whose name the framework parses to build a query. Segments like `findBy`, `And`, `OrderBy`, and `Asc/Desc` express desired conditions and ordering.

Example:

~~~java
List<EventRow>
findByKeyTenantIdAndKeyEventDayOrderByKeyOccurredAtDesc(
    UUID tenantId, LocalDate eventDay
);
~~~

The long name reflects the property paths inside the **Java entity**:

- `key.tenantId`: first partition key component.
- `key.eventDay`: second partition key component.
- `key.occurredAt`: first clustering column to sort `DESC`.

However, distinguish **three levels of validity**:

1. **Java compiles:** the method name is a valid Java identifier.
2. **Spring Data parses it:** the framework resolves the property paths and builds a query.
3. **Cassandra accepts and runs it efficiently:** generated CQL satisfies partition key and clustering-order rules.

Only when all three hold does the method satisfy the requirement. A clean method name **does not change the Cassandra schema**.

In the examples, we use `@PrimaryKeyClass` to model the key and illustrate two approaches: **static sorting with `OrderBy`** and **dynamic sorting with `Sort`**. Exact support for query keywords, nested property paths, and dynamic sorting can vary by Spring Data Cassandra version; test against your project's exact Spring Boot/Spring Data/driver stack.

## 5. Mapping the Composite Key and Entity

An entity matching `events_by_tenant_day`:

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;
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
        type = PrimaryKeyType.CLUSTERED)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    protected EventKey() {}

    public EventKey(UUID tenantId, LocalDate eventDay,
                    Instant occurredAt, UUID eventId) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.eventDay = Objects.requireNonNull(eventDay);
        this.occurredAt = Objects.requireNonNull(occurredAt);
        this.eventId = Objects.requireNonNull(eventId);
    }

    public UUID getTenantId() { return tenantId; }
    public LocalDate getEventDay() { return eventDay; }
    public Instant getOccurredAt() { return occurredAt; }
    public UUID getEventId() { return eventId; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof EventKey)) return false;
        EventKey other = (EventKey) value;
        return Objects.equals(tenantId, other.tenantId)
            && Objects.equals(eventDay, other.eventDay)
            && Objects.equals(occurredAt, other.occurredAt)
            && Objects.equals(eventId, other.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, eventDay, occurredAt, eventId);
    }
}
~~~

The key object should **remain immutable once attached to an entity**. The example exposes no public setters; if the application must change a primary key component, it must create a new key and manage moving/deleting the old row rather than expecting Cassandra to update a key in place.

Entity:

~~~java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class EventRow {
    @PrimaryKey
    private EventKey key;

    @Column("category")
    private String category;

    @Column("summary")
    private String summary;

    protected EventRow() {}

    public EventRow(EventKey key, String category, String summary) {
        this.key = key;
        this.category = category;
        this.summary = summary;
    }

    public EventKey getKey() { return key; }
    public String getCategory() { return category; }
    public String getSummary() { return summary; }
}
~~~

`@PrimaryKeyColumn` describes the **partitioned/clustering** role and `ordinal` order. CQL `DESC/ASC` ordering must be verified in the actual schema; a Java `OrderBy...Desc` method does not alter `CLUSTERING ORDER BY` on a deployed table.

For `timestamp` fields, Java `Instant` can carry nanoseconds whereas Cassandra stores millisecond precision. When using timestamps in a primary key, normalize to milliseconds before storing/comparing to avoid round-trip discrepancies.

## 6. OrderBy in Repository Method Names

### 6.1. Static Sorting by Time

Illustrative repository:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    // Illustrates derived query using composite key property paths.
    List<EventRow> findByKeyTenantIdAndKeyEventDayOrderByKeyOccurredAtDesc(
        UUID tenantId, LocalDate eventDay
    );
}
~~~

The `OrderByKeyOccurredAtDesc` suffix intends to sort descending by `key.occurredAt` after equality conditions on `key.tenantId` and `key.eventDay`. Conceptually, the CQL should match:

~~~sql
SELECT *
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
ORDER BY occurred_at DESC;
~~~

**Important:** the method name above expresses **derived query intent**. Verify on your active Spring Data Cassandra version whether nested `key.*` paths, `OrderBy`, and clustering column combinations are supported as expected. For tables with mixed `DESC/ASC` clustering order, a safer approach is **declaring the exact schema-aligned order via `@Query`** as shown in Section 8.

Do not read `Desc` as asking Spring Data to load every record and call `Collections.sort(...)`: the repository generates CQL, and Cassandra enforces what sorting is valid.

### 6.2. Deterministic Ordering When Events Share Timestamps

Looking only at `occurred_at`, two events sharing the same timestamp still need a **tie-breaker** so pagination and results remain deterministic. In our sample table, `event_id` is the second clustering column. Expected form for newest-first queries:

~~~sql
ORDER BY occurred_at DESC, event_id ASC
~~~

For a derived method name, you could express the intent as:

~~~java
List<EventRow>
findByKeyTenantIdAndKeyEventDayOrderByKeyOccurredAtDescKeyEventIdAsc(
    UUID tenantId, LocalDate eventDay
);
~~~

This method requires **verifying property path parsing and generated CQL** in your project's library version. If unsupported or if generated CQL diverges from the schema, use an explicit `@Query` method to control both clustering columns. Having a tie-breaker in both the schema and pagination matters far more than forcing an overly long method name.

### 6.3. LIMIT with Derived Queries

Some Spring Data generations support limiting keywords like `Top`/`First`; with Cassandra, support and translation to `LIMIT` must be verified:

~~~java
// Illustrates intent; does not replace Spring Data Cassandra compatibility tests:
List<EventRow>
findTop20ByKeyTenantIdAndKeyEventDayOrderByKeyOccurredAtDesc(
    UUID tenantId, LocalDate eventDay
);
~~~

If your project/version does not support that keyword combination properly, **never fetch the entire list and call `subList(0, 20)`**. Write an `@Query` with `LIMIT 20` or use a query API that supports real server limits. Apply limits on **Cassandra**, not merely in JVM memory.

## 7. Dynamic Sort: Flexible in Java, Constrained in CQL

Spring Data defines `org.springframework.data.domain.Sort` to describe one or more sort criteria. A repository method can accept `Sort` if the repository type, query method, and Spring Data Cassandra version support it:

~~~java
import org.springframework.data.domain.Sort;

// Inside EventRepository:
List<EventRow> findByKeyTenantIdAndKeyEventDay(
    UUID tenantId, LocalDate eventDay, Sort sort
);
~~~

Caller wanting newest first:

~~~java
Sort newest = Sort.by(
    Sort.Order.desc("key.occurredAt"),
    Sort.Order.asc("key.eventId")
);

List<EventRow> rows =
    repository.findByKeyTenantIdAndKeyEventDay(tenantId, eventDay, newest);
~~~

`key.occurredAt` and `key.eventId` are **Java property paths**, not CQL column names. The framework maps them to `occurred_at` and `event_id`. This is an illustrative snippet; **combining `Sort` with nested composite-key properties and specific queries must be tested on your running library version**.

**Key point:** `Sort` **does not grant Cassandra new sorting capabilities**. If `Sort` translates into:

~~~sql
ORDER BY category ASC
~~~

the query remains invalid for this table because `category` is not a clustering column.

### 7.1. Whitelist Sort Choices Instead of Accepting Arbitrary Field Names

An HTTP API should never pass raw `?sort=...` strings from clients directly into `Sort.by(userField)`. With our sample table, only two intents should be permitted:

| API Parameter | Intent | Permitted CQL |
| --- | --- | --- |
| `newest` | Newest first | `occurred_at DESC, event_id ASC` |
| `oldest` | Oldest first | `occurred_at ASC, event_id DESC` |
| `category` | Sort by event category | **Not supported on this table** |
| `summary` | Sort by summary | **Not supported on this table** |
| `mixed` | `occurred_at ASC, event_id ASC` | **Neither schema order nor full reversal** |

One clean way to represent business intent:

~~~java
public enum TimelineOrder {
    NEWEST_FIRST,
    OLDEST_FIRST
}
~~~

Rather than letting clients supply arbitrary properties and directions, the service accepts `TimelineOrder` and selects **one of two verified CQL statements**. If using `Sort`, construct it solely from the whitelisted enum—never read raw property names from JSON or URLs directly.

### 7.2. Sort.unsorted() Does Not Mean Random

`Sort.unsorted()` only signals that the client requested no extra sort clause. On a **single-partition** query against a table with declared clustering order, Cassandra still reads in the default clustering order. However, **never apply that assumption to multi-partition queries** and promise global ordering.

### 7.3. Runtime Errors Are Not Empty Lists

If a `Sort` request is invalid:

- Spring Data may reject creating/parsing the query depending on version capabilities.
- Cassandra may reject the CQL with an invalid `ORDER BY` error.
- Queries missing a partition key or referencing unmapped field names can fail distinctly.

**Never catch every exception and return `List.of()`**. An empty list means **the query succeeded and found no rows**; an invalid query is a programming or configuration bug that must be surfaced and fixed.

## 8. Reliable Alternative: @Query with Explicit ORDER BY and LIMIT

When fixed ordering is critical, the cleanest way to align with the schema is writing explicit CQL. A repository can declare:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventTimelineRepository
        extends CassandraRepository<EventRow, EventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 " +
           "ORDER BY occurred_at DESC, event_id ASC LIMIT 20")
    List<EventRow> findNewest20(UUID tenantId, LocalDate eventDay);

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 " +
           "ORDER BY occurred_at ASC, event_id DESC LIMIT 20")
    List<EventRow> findOldest20(UUID tenantId, LocalDate eventDay);
}
~~~

Here:

- `tenant_id = ?0 AND event_day = ?1` supplies the **full partition key**.
- `ORDER BY` uses **the exact two valid orders** for the sample schema.
- `LIMIT 20` runs server-side; each query returns **at most 20 rows**.
- `@Query` with `?0`/`?1` binds parameters safely instead of concatenating client strings.
- The entity must map to the right table/keyspace. With multiple keyspaces, manage the session/template or qualify `keyspace.table` explicitly.

This is a **complementary approach**, not a contradiction to derived queries: whenever complexity or Cassandra constraints make method names hard to read or verify, `@Query` expresses **exact CQL**. You can also use `CassandraTemplate`/`CqlTemplate` or the driver when extra execution options are required.

### 8.1. Service Selecting Only the Two Permitted Orders

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class EventTimelineService {
    private final EventTimelineRepository repository;

    public EventTimelineService(EventTimelineRepository repository) {
        this.repository = repository;
    }

    public List<EventRow> list(
            UUID tenantId, LocalDate day, TimelineOrder order) {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(day, "day");
        Objects.requireNonNull(order, "order");

        if (order == TimelineOrder.NEWEST_FIRST) {
            return repository.findNewest20(tenantId, day);
        }
        return repository.findOldest20(tenantId, day);
    }
}
~~~

The service never builds `ORDER BY` from arbitrary strings, never loads all events to sort in Java, and never uses `ALLOW FILTERING`. When no matching events exist, the repository returns an empty list per the multi-row query contract. CQL, connection, and timeout errors must be handled separately at the application layer.

## 9. Sorting by a Regular Column: Needs a Table for a Different Access Pattern

Suppose the product asks to "list a tenant's events for a day, **by highest priority first**". If `priority` is merely a regular column on the timeline table, the query:

~~~sql
-- Invalid against the timeline table's clustering order.
SELECT * FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
ORDER BY priority DESC;
~~~

cannot be solved with `Sort.by(DESC, "priority")`. Instead, if this is a key access pattern, design an additional table to serve it:

~~~sql
CREATE TABLE events_by_tenant_day_priority (
    tenant_id uuid,
    event_day date,
    priority int,
    occurred_at timestamp,
    event_id uuid,
    category text,
    summary text,
    PRIMARY KEY (
        (tenant_id, event_day),
        priority,
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    priority DESC,
    occurred_at DESC,
    event_id ASC
);
~~~

Now CQL can read **highest priority first** within a single partition:

~~~sql
SELECT priority, event_id, occurred_at
FROM events_by_tenant_day_priority
WHERE tenant_id = ? AND event_day = ?
ORDER BY priority DESC, occurred_at DESC, event_id ASC
LIMIT 20;
~~~

**Trade-offs of adding a table:**

1. Each event may be **written to two tables** serving two distinct read paths.
2. When `priority` changes, it is part of the priority table's **clustering key**; you must insert the row under the new key and delete the old row rather than doing an in-place `UPDATE SET priority`.
3. Multi-table updates require synchronization workflows, retries/idempotency, and data reconciliation; **cross-partition ACID transactions are not provided by default**.
4. Daily partitions can still become huge/hot if a tenant emits many events; measure volume and consider bucketing.

**Rule:** in Cassandra, **read paths dictate table structure**, rather than keeping one central table and asking the framework to optimize every sort.

## 10. Do Multi-Partition Queries Sort Globally?

Suppose an API wants "the 100 newest events for a tenant **across 30 days**". `events_by_tenant_day` is partitioned by day. Clustering order only applies **inside each partition**.

Even if the application reads 30 partitions (via multiple queries or a supported `IN` syntax in specific cases), never assume Cassandra gives a **global ORDER BY** with RDBMS semantics, bounds, and performance:

- Each daily query returns an internally ordered stream, not automatically merged into one global timeline.
- You must control fan-out, coordinator load, timeouts, and maximum allowed days.
- If the application merges data, it needs a bounded merge algorithm with an explicit tie-breaker.
- For frequent multi-day access patterns, consider adding a table **bucketed over a broader interval** to reduce partition count read.
- `IN` and `ORDER BY` carry version-specific Cassandra restrictions; never treat `IN` as a shortcut for cluster-wide sorting.

**Never** accept a `Sort` from a controller and hope Spring Data "sorts afterward" safely. If sorting in Java, you must **intentionally fetch a bounded candidate set** and recognize that sorting a single fetched page does not guarantee selecting the **global top N** across the entire dataset.

## 11. Combining ORDER BY with Clustering Range Conditions

When you only want events within a single hour, valid conditions still require the **full partition key** and a range on the **first clustering column**:

~~~sql
SELECT event_id, occurred_at, category
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
ORDER BY occurred_at DESC, event_id ASC
LIMIT 20;
~~~

Here `occurred_at` is the first clustering column, so Cassandra can scan a range within one partition in key order. Endpoints should generally follow the **half-open** rule `[fromInclusive, toExclusive)` so consecutive windows never overlap on boundaries.

~~~java
Instant fromInclusive = Instant.parse("2026-11-25T09:00:00Z");
Instant toExclusive = Instant.parse("2026-11-25T10:00:00Z");
~~~

CQL `timestamp` has **millisecond** precision; standardize `Instant` normalization before writing and comparing. `event_day` must also be computed using a consistent date/timezone convention across both writers and readers.

**Clustering prefix note:** once `occurred_at` uses a range condition, do not assume you can arbitrarily add an equality predicate on `event_id` or an independent `ORDER BY event_id`. Constraints on `WHERE` and `ORDER BY` are two connected sides of the same key structure.

## 12. LIMIT, Sort, and Paging Are Not the Same Concept

### 12.1. Capping Row Counts to Prevent Uncontrolled Loads

A repository method returning `List<EventRow>` can materialize every row returned by the query. For event-heavy partitions, reading an unbounded list wastes network bandwidth, heap memory, and mapper CPU.

In our example, `LIMIT 20` ensures the query returns at most 20 rows. Yet if users need subsequent pages, you cannot keep `LIMIT 20` and imagine Java holds a large buffered result set waiting.

| Mechanism | Meaning | Provides Next Page? |
| --- | --- | --- |
| `ORDER BY` | Row traversal order inside one partition | **No** |
| `LIMIT 20` | At most 20 rows for the **entire query** | **No** |
| `Sort` | Ordering request expressed at the Spring Data layer | **No**, still bounded by CQL |
| Driver `Page size` | Rows fetched per network round-trip | Can pair with paging state |
| `Paging state` | Continuation state to resume query | **Yes**, when API and context permit |

### 12.2. Do Not Think in Terms of Relational SQL OFFSET

Cassandra does not support random-access pagination via `OFFSET n` the way RDBMSs do. The driver uses **paging state**. A continuation token must stay paired with the exact same query shape, bind values, sort order, and data context; never pass a `newest` token to an `oldest` request.

`Page<T>` with a total count can trigger expensive counting operations. For large lists, `Slice<T>` or paging-state cursors (if supported by your Spring Data version) are usually more suitable. If you want a next-page keyset pagination query, you must handle **both `occurred_at` and `event_id`** plus the mixed DDL order; using `occurred_at < lastTimestamp` alone can drop events sharing the same timestamp.

**Never flip sort direction while continuing an old paging state.** That is a different query with a different continuation state.

### 12.3. Empty Lists Differ from Cassandra Errors

A day with no events yet → the repository can return `List.of()` or an empty collection. That is a valid outcome. By contrast, a `Sort.by("category")` request producing an invalid `ORDER BY` or a read hitting `ReadTimeout` must be classified as an error—**never swallow the exception and return `[]`**.

## 13. Consistency, Concurrent Writes, and Ordering Stability

In Cassandra, **clustering order** reads rows in order within a partition over observed data, yet **it does not provide an immutable snapshot** across multiple pages as a user paginates.

For example, a user reads the 20 newest events, and immediately afterward the system writes a new event with the latest timestamp:

- A subsequent read can return a shifted set of events due to newly inserted data.
- When paging across multiple requests, concurrent mutations can shift the observed dataset; set UI expectations accordingly (refresh, ID-based deduplication, eventual consistency).
- On a top-N query, the **tie-breaker `event_id`** keeps ordering deterministic among events sharing `occurred_at`, though it does not freeze data against writes.
- A consistency level like `LOCAL_QUORUM` governs replica acknowledgments per keyspace/topology; **it does not enable arbitrary `ORDER BY`** and cannot make a poorly partitioned table optimal.

Every query can still hit timeouts, unavailable nodes, or schema errors. Choosing `Sort` or `OrderBy` controls only the requested CQL order, not retry or idempotency policies.

## 14. Testing Both Syntax and Semantics on Cassandra

### 14.1. Dataset for Verification

Create the table from Section 2 in a test keyspace with appropriate replication. Seed data for:

- Tenant **A**, day **2026-11-25**: 25 events, with at least two sharing `occurred_at` but differing in `event_id`.
- Tenant **A**, day **2026-11-24**: several events.
- Tenant **B**, day **2026-11-25**: several other events.

Use deterministic `UUID` and millisecond-normalized `Instant` values so tests are repeatable instead of relying completely on wall-clock system time.

### 14.2. Essential Test Cases

| Check | Action | Expectation |
| --- | --- | --- |
| Default | Query full tenant/day, no `ORDER BY` | Order matches clustering `DESC/ASC` |
| OrderBy | Call derived method `OrderBy...Desc` | Supported by parser/CQL; results in right order |
| Tie-break | Two events same timestamp, different IDs | Ordered by schema `event_id` order |
| Valid Sort | Pass whitelisted newest/oldest Sort | Valid CQL and correct ordering |
| Invalid Sort | Request sort by `category` | Rejected or validated by service; not treated as empty list |
| Bad mixed order | `occurred_at ASC, event_id ASC` | Not a full reversal of the schema |
| Missing partition | Supply tenant only | No efficient primary-key ORDER BY on this table |
| LIMIT | 25 rows, query `LIMIT 20` | At most 20 rows, properly ordered |
| Empty | Valid tenant/day with no rows | Empty collection, not a timeout |
| Reverse | Fully reversed CQL `ASC/DESC` | Oldest first with proper tie-breaking |
| Paging | Continue query with same sort/bind values | Never reuse state across different sorts/partitions |
| Concurrent insert | Insert event while paging | Observe shifting behavior and verify app strategy |

### 14.3. Integration Test for Explicit CQL Methods

Abbreviated JUnit 5 example; `repository` is injected from the Spring context, table/keyspace exist, and the test prepares its own fixtures:

~~~java
@Test
void newestAndOldestUseOppositeClusteringOrders() {
    List<EventRow> newest = repository.findNewest20(tenantId, day);
    List<EventRow> oldest = repository.findOldest20(tenantId, day);

    assertFalse(newest.isEmpty());
    assertFalse(oldest.isEmpty());
    assertTrue(newest.size() <= 20);
    assertTrue(oldest.size() <= 20);

    Instant latestOfOldestQuery = oldest.get(oldest.size() - 1)
        .getKey().getOccurredAt();
    assertFalse(newest.get(0).getKey().getOccurredAt()
        .isBefore(latestOfOldestQuery));
}
~~~

This snippet illustrates the logic; add `List`/`Instant` imports, JUnit imports, declarations for `repository`/`tenantId`/`day`, and fixture setup. **To genuinely verify ordering**, iterate over **all consecutive pairs** and verify tie-breaker ordering when timestamps match. Checking only first/last elements as shown is **not enough** to prove the entire list is sorted properly.

### 14.4. Verifying Generated CQL Instead of Only Reading Method Names

For derived methods or `Sort`, verify:

1. Whether Spring resolves `key.tenantId`, `key.eventDay`, `key.occurredAt`, and `key.eventId` accurately.
2. Whether the query constrains the **full partition key** with appropriate conditions.
3. Whether `ORDER BY` fields map to the **exact CQL column names**.
4. Whether sort directions match the **schema or its exact full reversal**.
5. Whether `LIMIT`/paging actually executes on the **server**, rather than the client slicing after fetching everything.
6. When an empty list returns, whether the query genuinely succeeded with zero rows rather than swallowing an error.

A unit test with a mocked repository only proves service logic called a method; it **does not prove Cassandra accepts the CQL**. Integration tests are therefore essential, at least for every sort option exposed by the API.

## 15. Hands-On Exercise: From Method Name to Valid Query

**Prompt:** implement `GET /tenants/{tenantId}/events?day=2026-11-25&order=newest`, supporting `newest` and `oldest`.

**Steps:**

1. Create table `events_by_tenant_day` with `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)` and `CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)`.
2. Map `EventKey` and `EventRow`; check column names and key ordering.
3. Write a derived repository method with `OrderByKeyOccurredAtDesc`; run tests to verify the parser and generated CQL.
4. Try a method specifying both sort columns. If your framework/version does not support that combination cleanly, switch to `@Query` with explicit `ORDER BY`.
5. Implement dynamic `Sort` for `newest`/`oldest`, restricted **strictly** to the two valid sort patterns.
6. Implement `EventTimelineRepository` with two `@Query` methods including `LIMIT 20` for a transparent option independent of overly long method-name syntax.
7. In the service, map the API parameter to `TimelineOrder`; reject `order=category` instead of passing raw field names to the repository.
8. Seed 25 events in one partition; confirm the query returns 20 ordered rows. Seed another day/tenant to verify partition isolation.
9. Try `ORDER BY category ASC` and `ORDER BY occurred_at ASC, event_id ASC` in your CQL lab to observe the limits directly.
10. Define the pagination contract beyond 20 rows; distinguish **`LIMIT`, page size, and paging state**, avoiding `OFFSET`.
11. Document what happens if a new event is inserted while a user paginates and how the API handles refresh/deduplication.

**Completion criteria:** the learner can explain that `OrderBy`/`Sort` are merely **Java-side declarations of intent**. Real validity comes from the Cassandra schema, complete partition key, valid clustering order, and controlled limiting/paging.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Spring Data has `Sort`, so Cassandra can sort any field." | `Sort` must translate to valid CQL; Cassandra cannot `ORDER BY` arbitrary columns |
| "`OrderBy...Desc` changes the table's `CLUSTERING ORDER BY`." | DDL determines clustering order; methods only request read order |
| "Knowing `tenant_id` alone suffices to sort with a composite partition key." | You must constrain `event_day` or redesign the access pattern |
| "You can flip `ASC/DESC` independently on each clustering column." | With mixed order, follow the schema order or its exact full reversal |
| "`ORDER BY event_id` is valid because `event_id` is a clustering column." | Clustering order is a **prefix sequence**, not independent indexes |
| "An empty `Sort` means unordered results." | Inside one partition, reads still follow default clustering order |
| "`LIMIT 20` means Java buffers page two automatically." | `LIMIT` caps total query results; paging is a separate mechanism |
| "Fetching the whole list and sorting in Java equals Cassandra sorting." | Can load huge data and compute the wrong global top N |
| "`ALLOW FILTERING` enables arbitrary `ORDER BY`." | Filtering does not add clustering order or make scans cheap |
| "`ORDER BY` in one partition sorts all partitions." | No arbitrary global sort exists across distributed reads |
| "Passing mock tests proves `OrderBy` queries are valid." | Must run integration tests against real CQL and schema |
| "`Sort` guarantees consistency." | Read ordering and replica consistency levels are separate concepts |

## 17. Self-Check Questions

1. Why can an `OrderBy` derived method still fail at runtime on Cassandra even when it compiles?
2. With `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)`, which columns must be constrained to sort a single partition?
3. What does `CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)` mean when a query omits `ORDER BY`?
4. What are the two complete valid sort orders when reading along the sample schema's clustering?
5. Why is `ORDER BY occurred_at ASC, event_id ASC` not a full reversal?
6. Why does `Sort.by("category")` fail to generate a valid sorted query?
7. What is the difference between `OrderBy` in a method name and a dynamic `Sort` parameter?
8. When the composite key class is `key`, why might a derived query need property paths like `KeyTenantId` or `key.occurredAt`?
9. What advantage does explicit `@Query` offer when derived queries or `Sort` get complex?
10. Why is the tie-breaker `event_id` needed if multiple events share `occurred_at`?
11. How do `LIMIT 20` and paging state differ?
12. Can you reuse a paging token between `newest` and `oldest`?
13. Why might sorting a single fetched page in Java fail to return the global top N across the dataset?
14. If the product requires sorting by `priority`, how must the schema and update costs change?
15. Does a result properly sorted by clustering guarantee users see an immutable snapshot during concurrent writes?
16. Why are mocked unit tests insufficient to prove CQL `ORDER BY` is valid and efficient?

**Key takeaway:** **`OrderBy` and `Sort` in Spring Data Cassandra describe desired ordering; Cassandra can only execute orderings compatible with the partition key and the table's clustering order**. Design tables around query paths, whitelist sort choices, apply `LIMIT`/paging intentionally, and verify CQL with integration tests. That combines repository convenience with the real-world constraints of a distributed data model.
