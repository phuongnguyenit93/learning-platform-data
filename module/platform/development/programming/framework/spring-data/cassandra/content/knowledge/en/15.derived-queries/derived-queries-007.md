# First, Top, and Limiting Result Counts

In **Spring Data Cassandra**, you can cap the number of returned rows directly in a Repository method name using the **`First`** and **`Top`** keywords. For example, `findFirstBy...` requests at most one result, while `findTop5By...` caps results at five. This is part of **derived queries**: Spring Data parses the method name, builds a datastore query, and binds conditions from parameters.

However, limiting the result count **does not mean Cassandra automatically finds "the 5 newest records across the whole cluster."** Whether the result makes sense depends on **partition keys, clustering order, `WHERE` conditions, paging mechanics, and data state**. When the table is not designed to support the query shape, a `Top5` call will not make the query any more efficient.

This lesson belongs to the **Derived Queries** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module covers accessing Apache Cassandra via entity mapping, Repositories, `CassandraTemplate`, and CQL, alongside query-driven table design, partition keys, consistency levels, paging, and performance control in a distributed datastore. Here we focus on **using `First`, `Top`, and result-limiting options** on an appropriate Cassandra data model.

**After this lesson, you will be able to:**

1. Write valid `findFirstBy...`, `findTopBy...`, `findFirst10By...`, and `findTop10By...` patterns.
2. Distinguish **result limit**, **sorting**, **page size**, and **paging state**.
3. Design tables with clustering order so "first/newest" carries a deterministic meaning.
4. Choose between **static limits in method names** and **dynamic limits** via `Limit` or `CassandraTemplate`.
5. Combine `Top` with `Slice`/`Pageable` when supported by your API version, without misinterpreting it as SQL `OFFSET`.
6. Recognize when to change the data model or switch to explicit CQL/Java Driver instead of overusing Repositories.

## 1. How Are First and Top Syntax Parsed?

Spring Data Commons parses the **subject** part before `By`. The `First` and `Top` keywords in this section serve to **limit results**; they can be used interchangeably.

| Method Name | Max Limit | Meaning |
| --- | ---: | --- |
| `findFirstBy...` | 1 | Fetch at most one matching row |
| `findTopBy...` | 1 | Equivalent to `First` without a number |
| `findFirst3By...` | 3 | Fetch at most three rows |
| `findTop3By...` | 3 | Equivalent to `First3` |
| `readTop10By...` | 10 | `read` is also a query prefix recognized by Spring Data |
| `queryFirst5By...` | 5 | `query` can also serve as a query prefix |

General pattern:

```text
find + [First|Top] + [N] + By + <PropertyConditions>

findFirstByKey_TenantIdAndKey_EventDay(...)
findTop5ByKey_TenantIdAndKey_EventDay(...)
findFirst10ByKey_TenantIdAndKey_EventDay(...)
```

In the method name, `N` is a **compile-time integer constant baked into the method name**, not an argument passed at call time. Omitting the number defaults to `N = 1`. The two keywords `First` and `Top` **do not differ in chronological order**; getting "newest" requires establishing proper **ordering**.

### Misconceptions to Drop Immediately

- `First` **is not always the earliest created record**: it is the first item in the query's result order.
- `Top` **does not mean descending sort on a numeric column**: it only applies a limit; you must consider `ORDER BY` or clustering order.
- `Top5` **does not let you find a cluster-wide top 5** if the query lacks a proper data routing path.
- A limit of **"at most 5" does not guarantee 5 rows always exist**; a partition may contain only 0–4 rows.
- When multiple rows match without deterministic ordering, "first" **is not a stable business choice**.

## 2. Illustrative Data Model: Tenant Events by Day

Suppose a booking platform needs the feature: "View the latest event and 5 recent events for **one tenant on one day**."

Design the Cassandra table directly around that read path:

```sql
CREATE TABLE IF NOT EXISTS tenant_events_by_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    description text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

| Column | Role | Why Needed? |
| --- | --- | --- |
| `tenant_id` | First component of partition key | Isolates data by tenant |
| `event_day` | Second component of partition key | Daily bucket, bounding partition growth |
| `occurred_at` | Clustering column | Timestamp; ordered **descending** inside partition |
| `event_id` | Clustering column | Disambiguates events sharing a timestamp and stabilizes order |
| `event_type`, `description` | Regular columns | Displayed data; does not alter partitioning |

A suitable query:

```sql
SELECT tenant_id, event_day, occurred_at,
       event_id, event_type, description
FROM tenant_events_by_day
WHERE tenant_id = 850bbb81-3e2c-4dd2-8691-96ef5a6b7e8c
  AND event_day = '2026-11-25'
LIMIT 5;
```

**Because the table has a default clustering order of `occurred_at DESC`**, the first five rows of **that single partition** are the five with the highest timestamps, using `event_id ASC` as a secondary tie-breaker when timestamps match. `LIMIT 5` caps returned rows in CQL.

Note: the name `tenant_events_by_day` and bucket `event_day` are purely illustrative. If an ultra-hot tenant generates millions of events/day, you still need to measure and consider hourly buckets or appropriate sharding. `First`/`Top` do not solve hot partitions on their own.

## 3. Entity and Composite Primary Key

Spring Data Cassandra can map a multi-column key using `@PrimaryKeyClass`:

```java
package example.events.data;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class TenantEventKey implements Serializable {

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

    public TenantEventKey() {
    }

    // Add constructor/getters/setters/equals/hashCode per CQL key.
}
```

Entity representing a row:

```java
package example.events.data;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("tenant_events_by_day")
public class TenantEvent {

    @PrimaryKey
    private TenantEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("description")
    private String description;

    public TenantEvent() {
    }

    // Add constructor and getters/setters for key/eventType/description.
}
```

These snippets show the **core mapping metadata**; before running a project, add the Java members noted in comments, especially key `equals` and `hashCode`. The condition `find...ByKey_TenantIdAndKey_EventDay` traverses the **nested** properties `key.tenantId` and `key.eventDay`.

### Underscores in Method Names

Spring Data Commons uses `_` to **explicitly mark traversal boundaries between properties**. Thus `Key_TenantId` instructs the parser to resolve `key.tenantId` instead of a flat `keyTenantId` property.

```text
findTop5ByKey_TenantIdAndKey_EventDay
            └─ key.tenantId └─ key.eventDay
```

When a method relies on nested properties, explicit traversal names make code easier to read. Verify property-path parsing on **your actual Spring Data Cassandra version**; if the query shape grows complex or mappings mismatch, use explicit CQL `@Query` rather than endlessly lengthening method names.

## 4. Repository with First, Top, First5, and Top10

Repository for the table above:

```java
package example.events.data;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    // Limit 1 row in the tenant/day partition:
    Optional<TenantEvent> findFirstByKey_TenantIdAndKey_EventDay(
            UUID tenantId, LocalDate eventDay);

    // Top without N also defaults to 1:
    Optional<TenantEvent> findTopByKey_TenantIdAndKey_EventDay(
            UUID tenantId, LocalDate eventDay);

    // Up to 5 rows:
    List<TenantEvent> findTop5ByKey_TenantIdAndKey_EventDay(
            UUID tenantId, LocalDate eventDay);

    // Up to 10 rows, First syntax equivalent to Top:
    List<TenantEvent> findFirst10ByKey_TenantIdAndKey_EventDay(
            UUID tenantId, LocalDate eventDay);
}
```

**Explanation:**

1. `TenantEventRepository` uses `TenantEventKey` as its ID type because the table has a composite primary key.
2. Every method above supplies **both `tenant_id` and `event_day`**, scoping the query to a single partition.
3. Because the schema declares `occurred_at DESC`, the first row read from the partition is the newest by timestamp, with `event_id ASC` as tie-breaker.
4. `findFirstBy...` and `findTopBy...` return at most **one** entity; `Optional` cleanly represents an empty partition.
5. `findTop5By...` and `findFirst10By...` return a `List` of at most N elements, never requiring exactly N elements to exist.

### Calling from a Service

```java
UUID tenantId =
    UUID.fromString("850bbb81-3e2c-4dd2-8691-96ef5a6b7e8c");
LocalDate eventDay = LocalDate.of(2026, 11, 25);

Optional<TenantEvent> newest =
    repository.findFirstByKey_TenantIdAndKey_EventDay(tenantId, eventDay);

List<TenantEvent> recentFive =
    repository.findTop5ByKey_TenantIdAndKey_EventDay(tenantId, eventDay);

newest.ifPresent(event -> {
    // Can read timestamp/eventId from event.getKey() once getters are added.
});
```

Never create a new `CqlSession` per call: the Repository reuses the Spring Data Cassandra infrastructure and application-managed session.

## 5. What Queries Do First and Top Translate To?

**Semantically**, a result-limiting method name produces queries equivalent in meaning to:

```sql
-- Semantics of findFirstBy...
SELECT tenant_id, event_day, occurred_at,
       event_id, event_type, description
FROM tenant_events_by_day
WHERE tenant_id = ?
  AND event_day = ?
LIMIT 1;

-- Semantics of findTop5By...
SELECT tenant_id, event_day, occurred_at,
       event_id, event_type, description
FROM tenant_events_by_day
WHERE tenant_id = ?
  AND event_day = ?
LIMIT 5;
```

This is **CQL illustrating semantics**, not a claim that every framework version emits that exact text or statement structure. Spring Data controls parameter binding, quoted identifiers, projections, options, and execution details per version.

**What stays constant:** the number in `Top5`/`First5` is the **query result limit**, matching the semantics of `SELECT ... LIMIT 5` in Cassandra. `LIMIT` does not change replication factor, remove tombstones, alter partitioning, or impose a new sort order.

## 6. First Is Not the Same as Finding a Unique Record

Suppose a partition holds 100 events:

- A method **returning a single entity** without **limiting the query** can fail an expected-result-size check when multiple rows match (depending on API/query semantics).
- `findFirstBy...`, while still subject to execution failures, explicitly requests **at most one row**, so it does not require the search criteria to match uniquely.

Spring Data Cassandra distinguishes these two cases in its query methods documentation: an unbounded single-result query method can throw `IncorrectResultSizeDataAccessException` when multiple rows match; `First` limits the query before mapping a single result.

| Need | How to Express It |
| --- | --- |
| Full key lookup, at most one row by schema | `findById(fullKey)` |
| Possibly multiple rows, need only the first in valid order | `findFirstBy...` |
| Must verify exactly one row matches condition | Do not use `First` to mask duplicates; use a dedicated verification contract |
| Need to know "does any row exist?" | Consider supported `exists...` by key/query |

**Important:** `First` **does not prove uniqueness**. If a business rule states "a promo code has only one record system-wide", enforce uniqueness in the **data model / write path**. Never use `findFirst...` to silently ignore duplicate data.

### Optional and Missing Data

`Optional<TenantEvent>` lets callers handle absent rows cleanly:

```java
TenantEvent latest = repository
        .findFirstByKey_TenantIdAndKey_EventDay(tenantId, eventDay)
        .orElse(null);
```

Or return HTTP 404 / an empty response per API contract. Never treat a partition with no events yet as a Cassandra error.

## 7. "Newest" Requires Explicit Ordering, Not Just Top

Suppose DDL uses ascending clustering order:

```sql
-- Conceptual example, not changing the table in Section 2.
PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
WITH CLUSTERING ORDER BY (occurred_at ASC, event_id ASC);
```

Then `findFirstBy...` using default ordering would return the **earliest** row, not the newest. By contrast, the table in Section 2 uses `occurred_at DESC`, so `First` returns the row with the highest timestamp in the partition, provided it has not been deleted/TTL-expired or excluded by other filters.

### ORDER BY in Cassandra Is Not Free-Form Like Relational SQL

In Cassandra, standard result sorting is only valid **along clustering columns within a single partition**, subject to strict column-order and direction rules. Never add sorting on an arbitrary regular column just because Spring Data supports `OrderBy...Desc`.

An example compatible with our table:

```sql
SELECT occurred_at, event_id, event_type
FROM tenant_events_by_day
WHERE tenant_id = ?
  AND event_day = ?
ORDER BY occurred_at DESC, event_id ASC
LIMIT 5;
```

Ensure `ORDER BY` aligns with **clustering order and your Cassandra version's CQL rules**, especially with multiple clustering columns. With the schema in this lesson, since DDL already specifies DESC for `occurred_at`, you usually **do not need an extra `ORDER BY`** for a "latest" API.

### Tie-Breakers to Prevent Unstable Results

If two events share `occurred_at`, `event_id` in the primary key distinguishes them and establishes secondary order. Never rely on a **lone timestamp** as a unique key if multiple events can occur at the same instant.

If the business asks for "the most recently written record" by **actual commit order**, an application-supplied `occurred_at` field might not match the exact time written to the cluster (clock skew, backfills, late events). Explicitly define whether the business wants **event time** or **ingestion time** and design keys/ordering accordingly.

## 8. Using Top N as a Static Limit

A **static** limit makes sense when the API contract is fixed:

- Display the 1 newest event.
- Display 5 recent events on a dashboard card.
- Display 10 events on a preview screen.

```java
Optional<TenantEvent> findFirstByKey_TenantIdAndKey_EventDay(
        UUID tenantId, LocalDate day);

List<TenantEvent> findTop5ByKey_TenantIdAndKey_EventDay(
        UUID tenantId, LocalDate day);

List<TenantEvent> findTop10ByKey_TenantIdAndKey_EventDay(
        UUID tenantId, LocalDate day);
```

**Pros:** method names state the output contract; reviewers easily spot the upper bound with minimal code. **Trade-off:** if you need a dynamic N per user request, adding `Top5`, `Top10`, `Top25`, `Top50` bloats the repository interface.

Never pick a huge N just to "read everything in one shot": measure payload sizes, partition sizes, tombstone ratios, and p99 latency. Even `Top1000` can return huge byte payloads if rows carry large blob/UDT/text columns.

## 9. Dynamic Limits with Limit

Recent Spring Data versions support a dedicated **`org.springframework.data.domain.Limit`** parameter on query methods. Per modern Spring Data Cassandra and Spring Data Commons documentation, an example is:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.Limit;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    List<TenantEvent> findByKey_TenantIdAndKey_EventDay(
        UUID tenantId, LocalDate eventDay, Limit limit);
}
```

Invocation:

```java
List<TenantEvent> events = repository
    .findByKey_TenantIdAndKey_EventDay(
        tenantId, eventDay, Limit.of(20));
```

**Meaning:** pass the result cap **at runtime** instead of hardcoding 20 into the method name. `Limit.of(20)` illustrates dynamic limiting.

### Validate Limits at the API Boundary

Never forward an unchecked HTTP query parameter directly:

```java
int requested = requestLimit; // e.g. from API input.
int safeLimit = Math.max(1, Math.min(requested, 100));

List<TenantEvent> events = repository
    .findByKey_TenantIdAndKey_EventDay(
        tenantId, eventDay, Limit.of(safeLimit));
```

100 is purely an **illustrative policy**: pick an appropriate ceiling based on row size and SLAs. If non-positive inputs should be rejected rather than clamped, validate at the API layer with `@Min`/`@Max` and return HTTP 400; clamping here illustrates bounding resource consumption.

**Compatibility note:** `Limit` is a modern Spring Data API; if your project uses an older Spring Data Cassandra/Commons version without this signature, use static Repository `TopN` methods or `CassandraTemplate` with `Query.limit(n)`. Never silently upgrade dependencies just to copy an example.

### Do Not Combine Top with Limit in the Same Method

In modern Spring Data Commons, `Top`/`First` and a `Limit` parameter are **mutually exclusive alternatives**; do not mix both in one query method:

```java
// Avoid: both Top5 in the name and dynamic Limit in parameters.
// List<TenantEvent> findTop5ByKey_TenantIdAndKey_EventDay(
//     UUID tenantId, LocalDate day, Limit limit);
```

Choose either a **static limit (`TopN`)** or a **dynamic limit (`Limit`)**. Avoid ambiguous APIs regarding which limit takes precedence.

## 10. Combining Top N with Pageable and Slice

When stepping through a result set across multiple pages, Spring Data Cassandra uses **Cassandra paging state**. Per Spring Data Commons documentation, `Top` can pair with `Pageable`: `Top` sets the **maximum total bounded result count**, while `Pageable` controls individual page size within that cap.

Example signature:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

Slice<TenantEvent> findTop20ByKey_TenantIdAndKey_EventDay(
        UUID tenantId, LocalDate eventDay, Pageable pageable);
```

A Cassandra-specific usage:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

Slice<TenantEvent> first = repository
    .findTop20ByKey_TenantIdAndKey_EventDay(
        tenantId, eventDay, CassandraPageRequest.first(5));

if (first.hasNext()) {
    Slice<TenantEvent> second = repository
        .findTop20ByKey_TenantIdAndKey_EventDay(
            tenantId, eventDay, first.nextPageable());
}
```

The idea is moving forward across `Slice` instances via **paging state**, not jumping by offset like a relational SQL database. Verify your exact Spring Data Cassandra version and behavior when pairing `TopN` with `Slice`, including total cap enforcement, paging state creation, and query/parameter stability.

### Why Prefer Slice over Page in Many Cassandra Flows?

`Slice` focuses on **whether a next page exists**. `Page` typically entails total element/page count semantics, which can require an extra `COUNT` query; distributed counting over large datasets is expensive or unsuited to OLTP workloads.

Never assume `Pageable.ofSize(5).withPage(1000)` jumps straight to page 1000 cheaply. In Cassandra, **paging state is a forward-only cursor**, not constant-cost random `OFFSET`. If a dashboard only needs at most 5 rows, `Top5` + `List` is simpler than pagination.

### Cases Where Special Parameters Should Not Be Mixed

Per Spring Data Commons, combinations like `Pageable` and `Limit` can **conflict** because `Pageable` already carries a limit; `Pageable` and `Sort` also have specific rules. Consult your version's API docs rather than stacking `Pageable`, `Limit`, and `Sort` in one signature. `TopN` paired with `Pageable` is a combination documented in Commons.

## 11. LIMIT Differs from Fetch Size and Page Size

Three concepts are frequently conflated:

| Concept | Scope | Example |
| --- | --- | --- |
| **Query limit** | Maximum total matching rows for the CQL statement | `SELECT ... LIMIT 10`, `Top10` |
| **Driver page size / fetch size** | Target size of **one page** fetched over the network | `boundStatement.setPageSize(10)` |
| **Paging state** | Continuation state to resume a query across pages | Token managed by driver/Spring |

Java Driver example:

```java
PreparedStatement prepared = session.prepare("""
    SELECT occurred_at, event_id, event_type
    FROM tenant_events_by_day
    WHERE tenant_id = ? AND event_day = ?
    LIMIT 100
    """);

BoundStatement bound = prepared.bind(tenantId, day)
    .setPageSize(20);
```

`LIMIT 100` is the **query result ceiling**. `setPageSize(20)` targets fetching **around 20 rows per round-trip**, meaning the query may take multiple pages to deliver up to 100 rows. Cassandra may return fewer rows on a given page due to protocol or payload-size limits.

Conversely, `Top5` normally means **at most five rows total**, not "five rows per page across infinite pages" of that query. When spanning multiple day buckets, the application executes separate queries and caps each query independently.

## 12. Dynamic Sort and OrderBy in Derived Queries

Spring Data can parse `OrderBy<Property>Asc/Desc` suffixes or `Sort` parameters on supported APIs. However, Cassandra **has no arbitrary `ORDER BY` on regular columns** and does not perform global sorts across partitions like SQL analytics engines.

### OrderBy Methods Do Not Alter Clustering Keys

Example expressing intent in a method name:

```java
// Pattern to test against your schema and Spring Data version:
List<TenantEvent>
findTop5ByKey_TenantIdAndKey_EventDayOrderByKey_OccurredAtDesc(
        UUID tenantId, LocalDate eventDay);
```

With the DDL in Section 2, `occurred_at DESC` is already the **default clustering order**; `findTop5ByKey_TenantIdAndKey_EventDay(...)` is shorter and usually sufficient. If adding `ORDER BY`, verify the generated query and Cassandra's valid sorting rules, especially when clustering columns mix ASC/DESC directions.

Avoid writing:

```java
// Wrong expectation: event_type is a regular column, with no
// arbitrary ORDER BY event_type on tenant_events_by_day.
// findTop5ByKey_TenantIdAndKey_EventDayOrderByEventTypeAsc(...)
```

To rank by `event_type` or another "score", **design a matching table/query**, or handle it inside a small bounded dataset with clear semantics. Fetching Top5 by timestamp and sorting in Java by type **does not yield the partition-wide Top5 by type**.

### Tie-Breaking Warning

When deterministic ordering is required, account for `event_id` as well. If two rows share `occurred_at`, `event_id` defines the relative order among equal timestamps. Never build a cursor on an incomplete sort order if duplicates or skipped rows are unacceptable.

## 13. First/Top with Clustering Column Range Conditions

A practical requirement: "Fetch the 5 events **before** a timestamp for a tenant/day." When the table has the full partition key and clusters by `occurred_at`, a CQL query can look like:

```sql
SELECT tenant_id, event_day, occurred_at,
       event_id, event_type, description
FROM tenant_events_by_day
WHERE tenant_id = ?
  AND event_day = ?
  AND occurred_at < ?
LIMIT 5;
```

At the Repository layer, a derived query can take the shape:

```java
import java.time.Instant;

List<TenantEvent>
findTop5ByKey_TenantIdAndKey_EventDayAndKey_OccurredAtLessThan(
        UUID tenantId, LocalDate eventDay, Instant before);
```

Semantically, `occurred_at < before` scans only data prior to that threshold within the identified partition. **Result ordering** still follows the clustering order applied to the query. Verify property-path parsing and generated CQL with integration tests when using embedded primary-key entities.

### Avoid Ranges on Unsupported Columns

`findTop5ByEventType...` does not become a good query just because `Top5` is present. `event_type` is neither a partition key nor a clustering column; filtering by it needs another query path (such as a `tenant_events_by_type_day` table or an appropriate index if workload allows). Especially never enable `@AllowFiltering` just to force an arbitrary query to "run" during peak traffic.

## 14. Top N Across Multiple Partitions Is Not Global Top N

`tenant_events_by_day` buckets by day. If a screen needs "the 10 newest events for a tenant over **7 days**", no single `findTop10ByKey_TenantId(...)` method automatically merges all days into a global sort order, because `event_day` is missing from the composite partition key.

A reasonable strategy when the bucket count is bounded:

```mermaid
flowchart TD
    A["List of 7 days to read"] --> B["Query each (tenant_id, event_day)"]
    B --> C["Each partition: TopK by occurred_at DESC"]
    C --> D["Merge by occurred_at + event_id"]
    D --> E["Return at most 10 total rows"]
```

To achieve an accurate **global Top10**, the application must control:

1. The allowed list of days/buckets to query (never scan unbounded history).
2. Parallel request count and QPS limits toward Cassandra.
3. Each partition must fetch enough candidates so the global Top10 is not missed; for disjoint buckets, up to 10 candidates per bucket is normally a sufficient upper bound for a merged Top10 if ordering is consistent.
4. Tie-breaker ordering (timestamp + event ID, and possibly day/partition for total order).
5. Per-bucket paging state when paging deeply, plus a cursor strategy across HTTP requests.

**When cross-partition global Top N is frequent**, maintaining a materialized query-driven table (e.g., a tenant timeline bucketed within reasonable limits) is often better than fanning out across many partitions on every request.

## 15. LIMIT Does Not Guarantee Low Read Cost

A `LIMIT 5` query can still be slow if:

- The partition holds many rows and numerous **tombstones** ahead of live rows.
- Replicas are experiencing compaction backlogs, I/O contention, or high CPU.
- A partition is hot, with many clients concurrently reading the same replica set.
- Rows contain very large `description` or payload columns.
- Consistency level requires multiple replicas and one replica is slow.
- The application fanned out across dozens or hundreds of partitions only to keep 5 final results.

**`LIMIT` caps returned rows, not how many physical cells or tombstones the server reads.**

For example, if the 500 newest records were deleted or TTL-expired, Cassandra may have to scan past hundreds of tombstones before finding 5 live rows. Switching `findTop5...` to `findFirst5...` does not address that root cause.

### Metrics to Monitor

| Group | Suggested Metrics |
| --- | --- |
| API | p50/p95/p99 latency, error rate, QPS |
| Query | Rows/bytes returned, LIMIT, WHERE condition pattern |
| Driver | Timeouts, retries, in-flight requests, page fetches |
| Cluster | CPU, disk I/O, compaction, replica health |
| Data model | Partition size, hot keys, tombstone scans |

If many events use short TTLs with frequent writes/deletes, revisit bucketing, TTLs, compaction strategies, and retention policies. Never treat `Top5` as a data-cleanup mechanism or substitute for compaction.

## 16. When to Move to CassandraTemplate or CqlSession

Prefer Repository `First/Top` when the query shape is **fixed and clear**. When requirements become more dynamic, consider the API levels below.

### 16.1. CassandraTemplate with Dynamic Limits

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

int limit = Math.max(1, Math.min(requestedLimit, 100));

Query query = Query.query(
    Criteria.where("tenant_id").is(tenantId),
    Criteria.where("event_day").is(day)
).limit(limit);

List<TenantEvent> events =
    cassandraTemplate.select(query, TenantEvent.class);
```

Template helps build optional time predicates, set per-request limits, and map results to entities. It **does not relax CQL constraints**: queries still must obey partition and clustering keys. When the `Limit` parameter is unavailable in your Repository version, `CassandraTemplate` offers a clear dynamic solution.

### 16.2. Java Driver for Custom Prepared Statements and Page Sizes

```java
PreparedStatement prepared = session.prepare("""
    SELECT occurred_at, event_id, event_type
    FROM tenant_events_by_day
    WHERE tenant_id = ? AND event_day = ?
    LIMIT 20
    """);

BoundStatement statement = prepared.bind(tenantId, day)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(10);

ResultSet result = session.execute(statement);
```

**Distinguish:** `LIMIT 20` is the query cap; `setPageSize(10)` governs fetch chunk size; `LOCAL_QUORUM` is an illustrative consistency choice that must match RF, topology, and business needs. `CqlSession` is a shared bean—never create/close it per method call.

### 16.3. When Not to Switch APIs?

If you only need `Top5` by full partition key with standard entity mapping, using `CassandraTemplate` or the driver writes **more code** with no speed guarantee. Keep the Repository and measure end-to-end on the same query shape.

## 17. First, Top, and Data Consistency

A `findFirst...` call can return different results across two consecutive calls even with identical arguments:

- A new event is written to the same partition with a newer timestamp.
- A row is deleted or expires via TTL.
- Backfill data arrives with older/newer event timestamps.
- Under specific replication/consistency settings, replicas expose different visible states at query time.

**This does not mean `First` is broken**; the result is "first according to visible state and query order at execution time." Never treat "first event" as an immutable historical snapshot.

### Consistency Level Does Not Create Ordering

Choosing `LOCAL_QUORUM` or another level controls replica quorum requirements, not `CLUSTERING ORDER BY`. Correctness of "newest" relies primarily on **timestamp column values and key ordering**. If the business needs read-your-writes or conflict control, pick appropriate consistency and write paths rather than increasing Top N.

### Paging While Data Mutates Continuously

If a user clicks "load more", new inserts or deletes can shift the result set between reads. Cursors must fit the contract (boundary timestamp/ID, paging state, bucket list, snapshot expectations). Cassandra paging state does not provide a **long-lived transactional snapshot** over a mutating timeline.

## 18. Common Mistakes and How to Fix Them

| Mistake / Confusion | Consequence | Fix |
| --- | --- | --- |
| `findTop5ByStatus(...)` on regular column without index/query model | Query error or broad data scan | Design table/index for the query |
| Treating `First` as "earliest" regardless of ordering | Returns wrong business record | Verify clustering order / `ORDER BY` |
| Assuming `Top` implies descending sort | Returns 5 rows in unexpected order | Define ordering explicitly |
| Omitting `event_day` from composite partition key | Query fails to locate a single partition as intended | Supply full partition key |
| Creating `Top1234` methods per UI input | Bloated repositories, hard to review | Use `Limit`/Template with validation cap |
| Mixing `TopN` and `Limit` parameter | Conflicting limits or unsupported signature | Pick one limiting mechanism |
| Assuming `Top5` always returns 5 items | Index errors when partition has fewer rows | Handle lists shorter than N, including empty |
| Treating `Top10` as page size 10 | Conflates query limit with fetching | Separate LIMIT, page size, and paging state |
| Jumping to page 1000 via `Pageable` | Wrong `OFFSET` assumption on Cassandra | Use cursors / `Slice.nextPageable()` |
| Adding `Sort.by("eventType")` on regular column | Invalid CQL `ORDER BY` | Sort only along supported clustering order |
| Using `findFirst` to hide duplicate bad data | Missed uniqueness violations | Enforce uniqueness in data model / write path |
| Increasing timeouts endlessly when `Top5` is slow | Masks hot partitions / tombstones | Measure p99, partition size, retries, and compaction |

## 19. Hands-On Exercise: Verifying First and Top

**Step 1 — Prepare schema.** Create `tenant_events_by_day` as in Section 2 inside a practice keyspace. Ensure clustering is `occurred_at DESC, event_id ASC`.

**Step 2 — Insert sample data** for one tenant/day. Example:

```sql
INSERT INTO tenant_events_by_day
    (tenant_id, event_day, occurred_at, event_id, event_type, description)
VALUES
    (850bbb81-3e2c-4dd2-8691-96ef5a6b7e8c, '2026-11-25',
     '2026-11-25T08:00:00Z', 11111111-1111-4111-8111-111111111111,
     'CREATED', 'Event A');

INSERT INTO tenant_events_by_day
    (tenant_id, event_day, occurred_at, event_id, event_type, description)
VALUES
    (850bbb81-3e2c-4dd2-8691-96ef5a6b7e8c, '2026-11-25',
     '2026-11-25T09:00:00Z', 22222222-2222-4222-8222-222222222222,
     'UPDATED', 'Event B');

INSERT INTO tenant_events_by_day
    (tenant_id, event_day, occurred_at, event_id, event_type, description)
VALUES
    (850bbb81-3e2c-4dd2-8691-96ef5a6b7e8c, '2026-11-25',
     '2026-11-25T10:00:00Z', 33333333-3333-4333-8333-333333333333,
     'PAID', 'Event C');
```

**Step 3 — Read via CQL:**

```sql
SELECT occurred_at, event_id, event_type
FROM tenant_events_by_day
WHERE tenant_id = 850bbb81-3e2c-4dd2-8691-96ef5a6b7e8c
  AND event_day = '2026-11-25'
LIMIT 2;
```

Expected result: the two events at **10:00 then 09:00 UTC** assuming no other writes/deletes.

**Step 4 — Read via Repository:** complete the entity from Section 3 and call `findFirstByKey_TenantIdAndKey_EventDay` and `findTop5ByKey_TenantIdAndKey_EventDay`. With three rows, `First` returns the 10:00 event; `Top5` returns only **three** rows without inventing two padding entries.

**Step 5 — Check empty partition:** pass an `eventDay` with no rows. `Optional` returns empty and `List` returns an empty collection (per repository contract) rather than throwing a query error.

**Step 6 — Dynamic limit:** if your library version supports `Limit`, test `Limit.of(2)` and `Limit.of(5)` on the same method and compare results. Otherwise use `CassandraTemplate` with `Query.limit(2)`.

**Step 7 — Range:** test `findTop5ByKey_TenantIdAndKey_EventDayAndKey_OccurredAtLessThan` with threshold 09:30. Expect events at 09:00 and 08:00 in DESC order.

**Step 8 — Observe:** measure latency and row counts for N = 1, 2, 5; inspect CQL, partition keys, fetch round-trips, and applied consistency. Never compare performance across different payloads or query shapes without noting the differences.

## 20. Self-Check Questions

**Question 1.** Does `findTopBy...` differ from `findFirstBy...` in maximum returned rows?

<details>
<summary>Suggested Answer</summary>

No. Without a number, both cap results at **one** row. You can use `Top5` or `First5` to request up to five.
</details>

**Question 2.** A table has clustering `occurred_at ASC`. Does `findFirstBy...` return the newest event by default?

<details>
<summary>Suggested Answer</summary>

No. Under ASC ordering, the first row is usually the smallest timestamp in the result set. To get the newest, design or apply a valid DESC order.
</details>

**Question 3.** `findTop5ByKey_TenantIdAndKey_EventDay` hits a partition containing only 3 rows. How many elements are in the result?

<details>
<summary>Suggested Answer</summary>

At most **three** elements if all three are live and not excluded by filters. `Top5` sets an upper bound; it does not fabricate rows to reach five.
</details>

**Question 4.** Why does `findTop5ByEventType` not solve finding all events by type on the example table?

<details>
<summary>Suggested Answer</summary>

Because `event_type` is a regular column, not a partition key or clustering column. Cassandra needs a table, index, or query model supporting that filter; `Top5` only caps results and does not create an access path.
</details>

**Question 5.** Can you combine `findTop5...(..., Limit limit)` to let users choose up to 20 items?

<details>
<summary>Suggested Answer</summary>

No. Per modern Spring Data Commons, `Top`/`First` and `Limit` are alternative limiting mechanisms and should not be mixed in the same query method. Use `findBy...(..., Limit.of(20))` or `CassandraTemplate` with a validated limit.
</details>

**Question 6.** What does `Top20` combined with a `Slice` of size 5 mean?

<details>
<summary>Suggested Answer</summary>

`Top20` caps the total result set at 20 rows, while `Slice`/`Pageable` walks smaller pages within that bounded range, depending on Cassandra module version support. Progress forward via paging state rather than random offset jumps.
</details>

**Question 7.** Why might `LIMIT 5` still scan a lot of data?

<details>
<summary>Suggested Answer</summary>

Because the partition may hold many tombstones, TTL-expired data, or suffer slow compaction/I/O. `LIMIT` caps returned rows, not internal cell/tombstone scans.
</details>

**Question 8.** To get the 10 newest events **across 7 daily partitions**, is calling `findTop10ByKey_TenantId` enough?

<details>
<summary>Suggested Answer</summary>

No. The composite partition key also includes `event_day`. You must bound and coordinate multiple partition queries, merge with proper ordering/cursors, or create a table designed specifically for multi-day reads.
</details>

## 21. Key Takeaways

- **`First` and `Top` are result-limiting keywords** in derived query names; omitting a number defaults to **1**, and `FirstN`/`TopN` are equivalent ways to set a limit.
- **"First" only has meaning relative to actual result order.** In Cassandra, getting "newest" requires designing proper clustering order and locating the partition.
- **`Top5` returns at most 5 rows, never guaranteeing 5**; `Optional` fits `First` well when no rows exist.
- **`Limit` provides dynamic limits** on supported Spring Data versions; never mix `Limit` with `Top/First` in one method, and always validate API limits.
- **`TopN` can pair with `Pageable`** per Spring Data contracts, yet Cassandra paging must rely on **forward paging state**, not OFFSET.
- **Query limit differs from page size.** `LIMIT 20` caps total rows of the CQL statement; `setPageSize(10)` targets fetch chunk size.
- **There is no free global Top K across partitions.** For multiple buckets/days, use bounded fan-out and proper merging or a dedicated query-driven table.
- **You cannot fix a data model with a method name.** Hot partitions, tombstones, unindexed regular columns, and invalid `ORDER BY` orders still obey Cassandra's rules.

### References

- [Spring Data Cassandra – Cassandra-specific Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra – Defining Query Methods: Limiting Query Results](https://docs.spring.io/spring-data/cassandra/reference/repositories/query-methods-details.html)
- [Spring Data Cassandra – Cassandra Repositories: Paging](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html)
- [Spring Data Cassandra – Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Apache Cassandra – Data modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra – CQL SELECT](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
