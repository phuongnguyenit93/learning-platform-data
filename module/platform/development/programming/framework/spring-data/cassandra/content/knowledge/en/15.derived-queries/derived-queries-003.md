# Clustering Conditions Following the Designed Key Order

## Learning Objectives

In Spring Data Cassandra, a repository method such as `findByDeviceIdAndEventDayAndOccurredAtGreaterThan(...)` looks like an automatically generated filter from a function name. However, **a function name does not change Apache Cassandra's CQL query rules**. A query is only truly appropriate when the conditions on the **partition key** and **clustering columns** obey the `PRIMARY KEY` structure designed around data-reading needs.

This lesson belongs to the **Derived Queries** chapter of the `SPRING_DATA_CASSANDRA` module. The focus is on **the order of clustering columns**: why you usually must constrain preceding columns with equality before constraining subsequent columns, the boundaries of range conditions, and how to translate those rules into derived queries or `@Query`.

After this lesson, you will be able to:

- Distinguish the ordering of **partition key**, **clustering columns**, and **regular columns** in a CQL table declaration.
- Read key order to determine which `WHERE` combinations can efficiently query within a partition.
- Understand the **equality prefix first, range later** principle for clustering columns in standard CQL queries.
- Recognize when a Spring Data derived method name is syntactically valid in Java yet produces a query **unsuited for the Cassandra table**.
- Write repository methods for equality and time-range conditions; know when to write an explicit `@Query`.
- Distinguish storage clustering order, `ORDER BY`, `LIMIT` bounds, and paging state; evaluate hot partitions and performance.

## 1. From Table Design to Query Conditions

Apache Cassandra is a distributed database optimized for predetermined data access paths. A table must be designed around **query patterns**, rather than designing tables like an RDBMS and hoping a repository will automatically scan and filter arbitrarily.

When reading a CQL schema:

```sql
PRIMARY KEY ((tenant_id, device_id, event_day), occurred_at, event_id)
```

separate it into three parts:

| Group | Columns | Role |
| --- | --- | --- |
| **Composite partition key** | `tenant_id`, `device_id`, `event_day` | This entire combination identifies the logical partition, allowing the driver/Cassandra to route to the proper replicas. |
| **First clustering column** | `occurred_at` | Sorts rows inside the partition by event timestamp. |
| **Second clustering column** | `event_id` | Disambiguates events sharing the same timestamp and participates in row ordering. |
| **Regular columns** | e.g. `event_type`, `payload` | Row data; does not automatically provide partition routing. |

**The entire partition key** determines which partition data belongs to; clustering columns establish ordering **inside the partition**, and having many clustering values does not increase the number of partitions.

The condition `WHERE tenant_id=? AND device_id=? AND event_day=?` suffices to identify a partition. Within that partition, Cassandra can leverage clustering order to read matching rows without treating it as a table-wide regular column search.

## 2. Running Example: Device Events on a Single Day

Suppose an IoT system has these requirements:

1. Fetch the 50 newest events for a device on a specific day.
2. Fetch events in the `[from, to)` time range for that day.
3. When the full key is known, fetch exactly one event or verify whether it exists.
4. Never force the application to scan the entire tenant to look up `event_type` or `event_id`.

Illustrative schema:

```sql
CREATE TABLE events_by_device_day (
    tenant_id uuid,
    device_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, device_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Explanation:

- The partition is the combination `(tenant_id, device_id, event_day)`.
- Each partition holds events for **one device belonging to one tenant on one day**.
- `occurred_at DESC` places newer events first in clustering order.
- `event_id ASC` provides a secondary sort order to distinguish events with identical `occurred_at`.
- The `event_day` value is computed by the application from `occurred_at` using a **consistent timezone convention**, such as UTC; otherwise, events could be written into unexpected date buckets.

Visualizing data inside one partition:

```text
Partition (tenant=T1, device=D7, day=2026-11-25)

occurred_at DESC       event_id ASC       event_type
---------------------------------------------------
10:32:00Z              E1                 HEARTBEAT
10:32:00Z              E2                 TEMPERATURE
10:17:30Z              E3                 TEMPERATURE
09:05:10Z              E4                 ALERT
08:40:00Z              E5                 HEARTBEAT
...
```

The illustration uses labels E1–E5 for readability; the actual `event_id` column has type `uuid`.

### Query to Fetch the Latest List

```sql
SELECT occurred_at, event_id, event_type, payload
FROM events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 50;
```

The query specifies the full partition key. Because the table has a built-in clustering order, rows within the partition are returned in the declared clustering order when no other ordering is requested. `LIMIT 50` caps the number of **returned** rows, though it does not replace partition size or read/write load analysis.

## 3. Clustering Order Rule: Equality Prefix First, Range Last

With a two-column clustering key `(occurred_at, event_id)`, a helpful rule of thumb for standard queries is:

> To constrain a trailing clustering column, you must first constrain preceding clustering columns with suitable conditions. A range condition on an earlier column typically marks the end of the clustering condition chain that can be leveraged directly.

This is a practical rule for common equality/range conditions. CQL supports additional syntax forms such as tuple conditions or certain `IN` variants depending on the version; do not overgeneralize this simple rule into claiming no other syntax exists. In this lesson, focus on mastering the primary query pattern first.

### 3.1. Specifying Partition Only, No Clustering Filter

```sql
SELECT *
FROM events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25';
```

This is a **full single-partition** query. It is valid from a routing standpoint, yet it can return a huge number of rows if the partition is large. For list APIs, enforce caps and design paging.

### 3.2. Range Condition on the First Clustering Column

To find events from 09:00 up to before 10:00:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND occurred_at >= '2026-11-25T09:00:00Z'
  AND occurred_at < '2026-11-25T10:00:00Z';
```

The `occurred_at` condition applies a range comparison directly on the **first clustering column**, after the partition is identified. This is the table's natural access path.

Using a half-open interval `[from, to)` avoids duplicate data at boundaries when scanning consecutive hourly windows. Verify timezone handling and timestamp precision in both Java and Cassandra so both boundaries reflect business rules accurately.

### 3.3. Equality on the First Column, Continuing to the Next Column

If you know the exact timestamp and want to find a single event:

```sql
SELECT *
FROM events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T10:32:00Z'
  AND event_id = 33333333-3333-4333-8333-333333333333;
```

The clustering columns are constrained **in declared order**: `occurred_at` equals a fixed value, then `event_id` equals a specific value. The entire primary key is specified; the result is at most one CQL row.

If you want to filter a group of `event_id` values within the same `occurred_at`, check the supported syntax of your Cassandra version and the query purpose. Do not assume every `IN` variant behaves just like SQL.

### 3.4. Constraining a Later Column After a Range on an Earlier One

A frequent request: "Give me events from 09:00 to 10:00 **and** `event_id` equals E2".

```sql
-- Counterexample for simple clustering conditions:
-- SELECT *
-- FROM events_by_device_day
-- WHERE tenant_id = ...
--   AND device_id = ...
--   AND event_day = ...
--   AND occurred_at >= '2026-11-25T09:00:00Z'
--   AND occurred_at <  '2026-11-25T10:00:00Z'
--   AND event_id = ...;
```

`occurred_at` already uses a range condition; with individual column predicates, do not expect Cassandra to apply equality on `event_id` as a general index filter. If this is a critical query, revisit how data is identified/routed or design another table.

The same applies when **skipping the first clustering column**:

```sql
-- Missing condition on occurred_at while filtering event_id:
-- SELECT * FROM events_by_device_day
-- WHERE tenant_id = ...
--   AND device_id = ...
--   AND event_day = ...
--   AND event_id = ...;
```

With the current schema, `event_id` is not an independent routing key. Events can reside at many timestamps within the same partition; Cassandra does not automatically build a direct lookup path by `event_id` just because it belongs to the primary key.

## 4. Decision Table for Condition Ordering

Assume the partition key `(tenant_id, device_id, event_day)` is **fully specified**.

| Clustering Condition | Assessment Under Current Model | Explanation |
| --- | --- | --- |
| None | **Valid**, partition read. | Can return many rows; needs limit/paging. |
| `occurred_at = ?` | **Valid**. | Equality on first clustering column. |
| `occurred_at >= ?` | **Valid**. | Range on first clustering column. |
| `occurred_at >= ? AND occurred_at < ?` | **Valid**. | Both bounds of an interval on the same first column. |
| `occurred_at = ? AND event_id = ?` | **Valid**. | Equality prefix, identifies full row. |
| `occurred_at = ? AND event_id > ?` | **May be valid**. | Equality on first column, range on next column. |
| Only `event_id = ?` | **Unaligned with this read path**. | Skips preceding clustering column. |
| `occurred_at > ? AND event_id = ?` | **Not a reliable individual-column pattern**. | Range on earlier column followed by attempt to constrain later column. |
| Only `event_type = ?` | **Not a query by table primary key**. | `event_type` is a regular column. |

**Important point:** "valid" means the condition plus schema expresses a key-based query in these illustrative cases. It does **not** prove every partition is small, every request is fast, or every Spring Data expression is guaranteed to be supported in every version.

### When There Are Three or More Clustering Columns

If the primary key is:

```sql
PRIMARY KEY ((tenant_id, device_id, event_day),
             category, occurred_at, event_id)
```

then `category` has become the **first clustering column**:

```text
Clustering order:
  category -> occurred_at -> event_id

To filter an occurred_at range:
  partition key = complete
  category = one specific value
  occurred_at >= from
  occurred_at < to

You cannot skip category by default and search only by occurred_at.
```

Putting `category` at the start of the clustering key strongly supports queries **by category + time**, yet it alters the access path for **all device events by time, regardless of category**. That is a major table design trade-off.

## 5. Does Column Order in WHERE Match Column Order in PRIMARY KEY?

Distinguish between **the logical order of key constraints** and **the textual order of expressions in CQL**.

The following two queries express the exact same equality combination for the partition key:

```sql
SELECT *
FROM events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25';

SELECT *
FROM events_by_device_day
WHERE event_day = '2026-11-25'
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND tenant_id = 11111111-1111-4111-8111-111111111111;
```

Swapping the order of `AND` operands does not alter **the schema order of key components**. For clustering conditions, what matters is **which columns are constrained and whether each constraint is equality or range**, not writing columns strictly left-to-right line by line in `WHERE`.

This also holds for **repository method names**: Spring Data parses the name into condition components, yet writing the name in a different order cannot make Cassandra forget the declared clustering structure. Final legality is decided by CQL and the actual schema.

## 6. How Do Derived Queries Work in Spring Data Cassandra?

Spring Data lets you define repository methods without hand-writing every `SELECT`. The framework parses **the method name** (*derived query*) to determine:

- Which Java properties to filter on.
- Condition types such as equals, greater-than, or less-than if supported by the version.
- Method parameters.
- Certain sorting or result-limiting options, depending on the version's repository features.

Example method name style:

```java
findByTenantIdAndDeviceIdAndEventDay(...)

findByTenantIdAndDeviceIdAndEventDayAndOccurredAt(...)

findByTenantIdAndDeviceIdAndEventDayAndOccurredAtGreaterThanEqual(...)
```

Method names are not an "independent query language" detached from Cassandra. After parsing and mapping, the system still must generate CQL that Cassandra accepts.

### Distinguish Parsing Support from CQL Support

A method-name keyword might be:

1. Syntactically recognized by Spring Data Commons.
2. Yet unsupported by **the Spring Data Cassandra module or your exact version** in the way needed.
3. Or converted into CQL by the framework, only for **Cassandra to reject it** because the schema does not support that condition combination.

Therefore, never assume that writing `findBy...And...` or `Between` lets Cassandra execute like a relational database. For complex conditions, check supported keywords and the intended CQL; write an explicit `@Query` when necessary.

## 7. Mapping Entities and Repositories Along Clustering Keys

To make it clear how method names match Java properties, we use an entity with **directly mapped** key fields. Spring Data Cassandra supports the `@PrimaryKeyColumn` annotation for key components, along with ordinal and `PARTITIONED`/`CLUSTERED` types.

Illustrative mapping example:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class DeviceEvent {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID eventId;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    // Constructor, getters/setters, and key identification methods.
}
```

This is an **entity skeleton illustrating mapping order**; add constructors/accessors per project conventions. Ordinals must reflect exact column order in the CQL schema. With the flat composite key option, Spring Data provides `MapId` to represent IDs for full-key CRUD operations; the alternative is `@PrimaryKeyClass` with a dedicated key object.

Illustrative repository example using properties placed directly on the entity:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.MapId;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, MapId> {

    // Reads a single partition; can return many rows if unbounded.
    List<DeviceEvent> findByTenantIdAndDeviceIdAndEventDay(
            UUID tenantId, UUID deviceId, LocalDate eventDay);

    // Equality on the first clustering column.
    List<DeviceEvent> findByTenantIdAndDeviceIdAndEventDayAndOccurredAt(
            UUID tenantId, UUID deviceId, LocalDate eventDay,
            Instant occurredAt);

    // Single bound on the first clustering column.
    List<DeviceEvent>
    findByTenantIdAndDeviceIdAndEventDayAndOccurredAtGreaterThanEqual(
            UUID tenantId, UUID deviceId, LocalDate eventDay,
            Instant fromInclusive);
}
```

These methods use standard method-name query derivation syntax. **Keyword acceptance, primary-key column mapping, and return types must be verified against your actual Spring Data Cassandra version**; only an integration test against a real schema proves the access path works.

### Why Do Two Methods with Similar Property Names Differ in Performance?

`findByTenantIdAndDeviceIdAndEventDay(...)` identifies the partition. If the partition contains 200,000 events, returning an unbounded `List` can be very expensive. Adding `OccurredAt` or `OccurredAtGreaterThanEqual` narrows the clustering range, yet if that range still contains many rows, you still need result limits or pagination.

**Key validity** is a necessary condition, not a performance guarantee. You must consider row count read, page size, concurrent load, and partition size.

## 8. Reading a Time Interval: When to Use @Query?

A real-world API often needs **two bounds**:

```text
tenantId + deviceId + eventDay
AND occurredAt >= fromInclusive
AND occurredAt < toExclusive
LIMIT 100
```

Do not blindly rely on chaining multiple `GreaterThanEqual`/`LessThan` suffixes or assume `Between` always carries the exact same semantics across every Spring Data Cassandra version. When you need an explicit CQL contract, use `@Query`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.Query;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, MapId> {

    @Query("""
        SELECT * FROM events_by_device_day
        WHERE tenant_id = ?0
          AND device_id = ?1
          AND event_day = ?2
          AND occurred_at >= ?3
          AND occurred_at < ?4
        LIMIT ?5
        """)
    List<DeviceEvent> findInTimeWindow(
            UUID tenantId,
            UUID deviceId,
            LocalDate eventDay,
            Instant fromInclusive,
            Instant toExclusive,
            int limit);
}
```

The snippet above is an **interface sample meant to sit alongside the previously shown methods**, not a request to declare two same-named interfaces in one project. When integrating into real code, place all methods in **a single repository** and include any missing imports from earlier snippets.

Benefits:

- Readers immediately see the CQL conditions, including the **full partition key** and **range on the first clustering column**.
- Parameters `?0 ... ?5` have clear roles, avoiding string concatenation of inputs into CQL.
- The result limit is explicitly stated, avoiding unbounded reads caused by hard-to-manage derived query names.

For public APIs, validate `fromInclusive < toExclusive`, keep `limit` within an allowed bound, and check that both timestamps fall inside the day bucket targeted by the request (if that is the business contract). Do not treat a single `LIMIT 100` query as sufficient for multi-page pagination requirements.

### When You Need to Query Across Multiple Days

The schema includes `event_day` in the partition key. If a time window spans from 23:55 on the 25th to 00:05 on the 26th, the application must query **at least two day partitions** and merge the results as required:

```text
(tenant=T1, device=D7, day=25) -> query end of day 25
(tenant=T1, device=D7, day=26) -> query start of day 26
                                   |
                                   v
                        merge at application layer
```

You cannot omit `event_day` from `WHERE` and expect the repository to "automatically read across days" just because `occurred_at` has a time range.

## 9. ORDER BY: Following Clustering Order, Not Arbitrary Sorting

In the schema:

```sql
WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
```

Cassandra already defines the physical/logical row ordering within each partition. A query specifying the full partition key can read in the default clustering order without adding `ORDER BY`.

Explicit example:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
ORDER BY occurred_at DESC, event_id ASC
LIMIT 50;
```

Under CQL rules, `ORDER BY` sorting is constrained by **clustering columns** and the schema's declared ordering. For a table with mixed `DESC/ASC` directions, the exact full reverse direction may also be allowed per Cassandra's rules; you cannot pick arbitrary directions per column as in traditional SQL.

### Common Misconceptions

| Desire | Problem with Example Schema |
| --- | --- |
| `ORDER BY event_type` | `event_type` is a regular column, not a clustering column designed for sorting. |
| `ORDER BY event_id DESC` across the partition | `event_id` comes after `occurred_at`; you cannot arbitrarily swap/change the leading column regardless of key order. |
| Sort all tenant events chronologically across devices/days | Rows live in **many partitions** with no global clustering order. |
| Add `Sort.by("eventType")` to repository method | Spring Data does not turn a regular column into a clustering column or a sort index. |

If the API needs "latest ALERT events across the entire tenant", `events_by_device_day` cannot serve that query directly. You need a **query-driven table** with an appropriate partition key and clustering order, or a search/indexing system suited for the workload.

### Method-Name OrderBy Does Not Fix the Table

A method like:

```java
// Illustrates intent; must be verified on your Spring Data version.
// findByTenantIdAndDeviceIdAndEventDayOrderByOccurredAtDesc(...)
```

can look reasonable because `occurred_at` is the first clustering column in descending order. Yet changing it to `OrderByEventTypeDesc` will not make the query valid or fast simply because the parser accepts the name.

**Read `CLUSTERING ORDER BY` in the schema before designing `OrderBy...` methods or `Sort` parameters.**

## 10. IN, Filtering, and Regular Column Conditions

Beyond equality and range, Cassandra has several other query capabilities, each with constraints:

### 10.1. IN Does Not Mean "Unlimited Distributed Queries"

Some forms of `IN` are supported subject to key-component rules. Actual performance and support depend on column position, number of values, partitions involved, and version.

For example, "get all events across 100 days" should not become a huge `IN` list expecting Cassandra to handle it like a single cheap lookup. Even if syntactically valid, fan-out, partition count, and coordinator aggregation cost can be high.

Before using `In` in a derived query name, confirm the column's key position, actual CQL syntax, element count limits, and load testing.

### 10.2. Regular Columns Cannot Be Placed Arbitrarily in WHERE

`event_type` and `payload` are not part of the primary key. A method:

```java
// Looks like Spring Data JPA, but does not inherently fit the Cassandra table:
// List<DeviceEvent> findByEventType(String eventType);
```

does not automatically create an efficient access path on `events_by_device_day`. Do not use `ALLOW FILTERING` as a default shortcut: it can cause heavy data reads/filtering that scale unpredictably.

If querying by `event_type` is a primary requirement, consider a dedicated table such as `events_by_tenant_type_day` with suitable key components. When adding tables, account for fan-out, data duplication, and multi-view updates.

### 10.3. Changing Keys to Serve New Queries

If you frequently need "all events for a device in a time window regardless of event type", `occurred_at` should be the first clustering column after the partition key. If you frequently need "events by type then time", `event_type` may need to appear in the partition key or precede `occurred_at` in the clustering key of **another table**.

There is no single clustering order optimal for every query pattern. That is why Cassandra commonly uses multiple tables via **query-driven design**.

## 11. LIMIT, Paging, and Cursors

Even queries with valid clustering conditions can read large volumes of data. `List<DeviceEvent>` returning all results in a time window can spike memory and network usage.

Distinguish:

- **`LIMIT`:** maximum total rows requested by the CQL query.
- **Driver page size:** how the driver fetches results in pages as needed.
- **Paging state:** metadata to resume reading results of the corresponding query.
- **OFFSET:** a common SQL concept, not an efficient way to jump to deep pages in Cassandra.

For example, a UI fetching the 50 newest events of the day should cap total results at 50 or use cursor-based pagination if the user needs to load more. For long pagination:

1. Keep the partition key and query bounds consistent across pages.
2. Ensure clustering order/tie-breakers are unambiguous, such as `occurred_at DESC, event_id ASC`.
3. Never reuse paging state from one tenant/device/day for another tenant/device/day.
4. Handle newly written/deleted data between pages; paging does not necessarily provide an immutable snapshot.
5. Cap page size and concurrency according to cluster capacity.

A repository method accepting `Pageable` or `Slice` (when supported by your version for that query type) must still respect CQL partition and clustering restrictions. It does not permit arbitrary sorting/filtering like a relational repository.

## 12. Consistency and Hot Partitions Do Not Disappear with Derived Queries

Suppose one device produces one million events in a single day, all sharing:

```text
(tenant_id=T1, device_id=D7, event_day=2026-11-25)
```

That is **one logical partition**, even with many `occurred_at` and `event_id` values. A query with complete equality + valid range can still be slow if the partition is huge, workload is hot, or tombstones accumulate.

Factors to evaluate:

| Factor | Questions to Answer |
| --- | --- |
| **Partition cardinality** | How many tenant/device/day combinations are actually accessed? |
| **Partition size** | How many events does one device emit per day? Do we need hourly buckets? |
| **Hot partition** | Do many requests converge on a single device/day? |
| **TTL/tombstones** | Do events expire, and do deletions create read/compaction overhead? |
| **Consistency level** | Which replica response level matches SLAs and replication? |
| **Paging** | How many rows does the query fetch, per page, and does it span multiple days? |

Raising the consistency level does not alter clustering order. Replacing `@Query` with a derived query does not automatically distribute a hot partition. If throughput demands it, consider smaller buckets or stable sharding, while accounting for cross-bucket/cross-shard query costs.

## 13. Common Mistakes with Derived Queries on Clustering Keys

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Repository starts up, yet query fails at runtime | Method name parsed, but CQL violates key rules or module version limits. | Compare actual query against `PRIMARY KEY`. |
| Query by `event_id` alone fails/is slow | Skips `occurred_at` or partition key. | Design a lookup table by event ID or require full keys. |
| Has full partition key, yet adding `event_type` in WHERE errors/is costly | `event_type` is a regular column. | Design a table by event type or evaluate an appropriate index. |
| `Between` method lacks expected semantics | Keyword support and CQL generation differences across versions. | Use `@Query` with `>=` and `<`, verify via integration test. |
| Results lack the UI's expected order | Confusing regular column with clustering or invalid `Sort`. | Inspect `CLUSTERING ORDER BY` and actual CQL. |
| Query returns too many events | Missing LIMIT/paging, overly wide time window. | Enforce size/window bounds and proper paging/cursor. |
| Slow on high-volume devices | Huge/hot partition, tombstones, large payloads. | Measure partition size/load, revisit bucketing. |
| Events missing on expected day | `event_day` computed in different timezone, key mismatch. | Standardize bucket timezone, verify stored values. |
| New writes cause result pages to shift | Paging across a mutating dataset. | Design cursor and duplicate/skip handling per requirements. |

### Recommended Debugging Sequence

1. Open the **CQL schema of the table the entity maps to**.
2. Separate the partition key and list clustering columns **in exact order**.
3. Translate the derived query name into intended CQL conditions; mark which columns use `=` and which use `>`/`<`.
4. Verify the full partition key is present and clustering follows a valid prefix.
5. Verify `ORDER BY`, `LIMIT`, and paging behavior; avoid sorting by regular columns.
6. Verify `@Table`, `@PrimaryKeyColumn`, property names, and custom conversions.
7. Run against a Cassandra test instance with representative data, confirming errors/row counts/ordering/latency.

Do not randomly tweak method names just to "make errors go away". Start from **business queries**, then design the table and map the method to valid supported CQL.

## 14. Testing Combinations of Clustering Conditions

Integration tests against a real schema are essential. Unit tests checking method name strings or mocked repositories **do not prove** Cassandra accepts the query conditions.

### Suggested Test Matrix

| Test Case | Test Data | Expectation |
| --- | --- | --- |
| Read one partition | Multiple events for same device/day. | Returns rows of that partition in clustering order. |
| Time range | Events before, inside, and after `[09:00, 10:00)`. | Returns only events in range; excludes upper bound properly. |
| Equality on `occurred_at` | Two events sharing timestamp, different event IDs. | Returns matching group with that timestamp. |
| Equality on full key | One event with specific `occurred_at` and `event_id`. | Reads exactly the target row if present. |
| Skip first clustering column | Only `event_id` with full partition key. | Do not assume it is a supported/efficient query. |
| Omit part of partition key | Missing `event_day`. | Do not expect query to locate partition as designed. |
| Add regular column filter | `event_type` present in data. | Identify limitation; do not assume parser enables arbitrary filtering. |
| Invalid ORDER BY | Attempt to sort by `event_type`. | Error/unsupported per schema; do not expose as valid UI feature. |
| Large dataset paging | Thousands of events, paging/cursor. | Subsequent pages preserve conditions and limits. |
| Cross-day | Events at end of one day and start of next day. | Service queries proper buckets and merges when needed. |

### Sample Test Data Setup

```sql
INSERT INTO events_by_device_day (
    tenant_id, device_id, event_day, occurred_at, event_id, event_type, payload
) VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    '2026-11-25T09:15:00Z',
    33333333-3333-4333-8333-333333333333,
    'TEMPERATURE',
    '{"celsius":25.5}'
);

INSERT INTO events_by_device_day (
    tenant_id, device_id, event_day, occurred_at, event_id, event_type, payload
) VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    '2026-11-25T10:15:00Z',
    44444444-4444-4444-8444-444444444444,
    'ALERT',
    '{"message":"High temperature"}'
);
```

With the query `occurred_at >= 09:00 AND occurred_at < 10:00`, only the 09:15 row is returned. Next, insert a row with timestamp exactly 10:00 to confirm the upper bound **excludes** that event.

Run tests alongside both repository methods and `@Query` to ensure the Java layer produces the exact intended CQL. If the table uses TTL/tombstones in production, also test expired data and high row counts along clustering keys to evaluate real cost.

## 15. Practice Exercises

**Question 1.** A table has `PRIMARY KEY ((tenant_id, device_id, event_day), occurred_at, event_id)`. The API knows the full partition key and only wants events after 09:00. Which clustering condition fits?

**Hint:** `occurred_at > '2026-11-25T09:00:00Z'` following equality conditions on all three partition key components. This is a range on the first clustering column.

**Question 2.** The API knows `tenant_id, device_id, event_day, event_id` but not `occurred_at`. Can you write `findByTenantIdAndDeviceIdAndEventDayAndEventId(...)` and expect Cassandra to look it up fast?

**Hint:** No. `event_id` is the second clustering column, while the first column `occurred_at` is unconstrained. You need the full key or a dedicated lookup table by event ID.

**Question 3.** A derived query method has a long name and is recognized by Spring Data. Does that prove the CQL is valid?

**Hint:** Not yet. Separate method-name parsing, keyword support in the Cassandra module, and key rules enforced when Cassandra executes CQL.

**Question 4.** A design adds `event_type` as the first clustering column before `occurred_at`. Is the query "all events for a device over time, regardless of type" still as convenient as before?

**Hint:** Not by default. Filtering a range on `occurred_at` usually requires constraining the preceding column `event_type`; changing key order changes supported query patterns.

**Question 5.** The UI wants to sort the event list by `payload`. Does adding `OrderByPayloadAsc` to the method name make Cassandra sort validly?

**Hint:** No. `payload` is a regular column and not part of the designed clustering order. Another view or an appropriate search/analytics mechanism is needed.

**Question 6.** A query has the full partition key, a range on `occurred_at`, and `LIMIT 50`, yet it is still slow for one large device. Why?

**Hint:** Valid key conditions alone do not guarantee performance. There may be a large/hot partition, many tombstones, large payloads, high concurrency, or unsuitable consistency/page size. Measure and adjust design/bucketing if needed.

**Question 7.** The API needs data from 23:50 on the 25th to 00:10 on the 26th. Can you pass only day 25 and a timestamp range crossing midnight?

**Hint:** The table is partitioned by `event_day`, so a query for day 25 only reads day 25. You must identify and additionally query the day 26 partition, then combine results in order.

## Summary

In Spring Data Cassandra, **derived queries** are simply a way to express query intent via repository method names; they never let Cassandra bypass its `PRIMARY KEY` structure. For a fully specified partition, standard clustering conditions should follow the **designed key order**: equality on leading columns, then equality or range on the next column. You cannot arbitrarily skip leading clustering columns or treat regular columns like automatic indexes.

Before writing `findBy...`, check the table's **partition key, clustering columns, and `CLUSTERING ORDER BY`**. When method derivation becomes unclear or expresses ranges poorly, use `@Query` with explicit CQL and bound parameters. Whether using repositories, `CassandraTemplate`, or raw CQL, always manage **paging, consistency, partition sizes, hot partitions, and performance** in line with the distributed data model.
