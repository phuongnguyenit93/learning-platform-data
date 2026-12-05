# Range Comparisons with GreaterThan, LessThan, and Between

## 1. Why Range Queries Require Understanding Cassandra Before Naming Methods

In **Spring Data Cassandra**, a Spring Data repository can parse query method names like `findByOccurredAtGreaterThan(...)` to derive comparison conditions. This is the **derived queries** feature: the method name describes the condition, while the framework builds the query based on mapping metadata.

However, Apache Cassandra is **not** a relational database that lets you arbitrarily add `WHERE price > ...` or `WHERE created_at BETWEEN ...` on any table. A query is efficient when it aligns with the **partition key**, **clustering columns**, key order, and intentionally chosen indexing capabilities. Derived queries only provide an expression syntax; they cannot fix an incorrect table model.

This lesson focuses on three comparison forms:

- **`GreaterThan`** — greater than a threshold, meaning `>`.
- **`LessThan`** — less than a threshold, meaning `<`.
- **`Between`** — between two bounds; you must **verify the exact inclusive/exclusive boundary rules and version support in Spring Data Cassandra**.

We will place these comparisons inside a query that has **the full partition key** and a range on a **clustering column**, compare method derivation against explicit CQL written with `@Query`, and then handle pagination, `timestamp` precision, timezones, and performance.

After this lesson, you will be able to:

1. Identify where `>`, `<`, and two-sided intervals are allowed in a specific Cassandra table.
2. Name repository methods for single-sided comparisons; recognize when to switch from `Between` to `@Query` with explicit conditions.
3. Distinguish `>` from `>=`, `<` from `<=`, and **closed** intervals from **half-open** intervals.
4. Design time-based reads within **a single partition** or across buckets without unintended full-table scans.
5. Properly test boundary cases, timezones, milliseconds, paging, and consistency levels (CL).

> **Versioning:** Examples use Java Driver 4.x style and Spring Data Cassandra compatible with Spring Boot 3.x. Parsing/CQL generation for specific derived keywords (especially `Between`) and repository overloads can vary by version. When an exact range contract is needed, **`@Query` with explicit operators is the primary example**; for derived methods, verify the actual generated query with integration tests on your exact version.

## 2. Problem Statement and Query-Driven Table Design

### 2.1. What Data Do the Two Screens Need?

Suppose a system stores events for a tenant:

- **Recent activity screen:** fetch 50 events **after** a timestamp on a given day.
- **Time-range history screen:** fetch events from 09:00 to before 11:00 for that tenant on that day.

If we have millions of tenants, a cluster-wide scan just to filter `occurred_at` is unsuitable. We build the table around the **tenant + day** query, ordering data inside each partition by time.

Flow diagram:

```mermaid
flowchart LR
    A["API: tenant + day + from/to"] --> B["Repository / CqlSession"]
    B --> C["WHERE tenant_id = ?<br/>AND event_day = ?"]
    C --> D["Target tenant/day partition"]
    D --> E["Clustering range<br/>occurred_at >= from<br/>AND occurred_at < to"]
    E --> F["Rows in range<br/>in clustering order"]
```

The **equality part on the partition key** enables Cassandra to locate the partition before executing the range comparison inside it.

### 2.2. CQL Schema Used Throughout the Lesson

Assume a single-node Cassandra lab in data center `dc1`:

```sql
-- Replication factor 1 is solely for a single-node lab.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};

CREATE TABLE IF NOT EXISTS learning.events_by_tenant_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    description text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
```

This table has:

| Column | Key Type | Meaning |
| --- | --- | --- |
| `tenant_id` | Partition key, position 0 | Target tenant to query. |
| `event_day` | Partition key, position 1 | Business-day bucket. |
| `occurred_at` | Clustering column, position 0 | Event timestamp; sorted descending within the partition. |
| `event_id` | Clustering column, position 1 | Unique identifier when multiple events occur at the same millisecond. |
| `event_type`, `description` | Regular data columns | Event payload; not the primary range query path. |

The **primary key** is `((tenant_id, event_day), occurred_at, event_id)`. A single event can be looked up by the **full primary key**, while a day's list can be read using **both partition key components** plus a range on the clustering column `occurred_at`.

If the product needs "events for an entire week", this model must query multiple day partitions and merge results, or use another table tailored to that query pattern. There is no `BETWEEN` on `event_day` that automatically merges separate partitions into one contiguous clustering range.

### 2.3. Seeding Clear Boundary Data

To study boundaries, let us use four UTC timestamps and a single tenant:

```sql
INSERT INTO learning.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type, description)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T08:00:00.000Z',
    22222222-2222-2222-2222-222222222222,
    'LOGIN', '08:00 UTC'
);

INSERT INTO learning.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type, description)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T09:00:00.000Z',
    33333333-3333-3333-3333-333333333333,
    'VIEW', '09:00 UTC'
);

INSERT INTO learning.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type, description)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T10:00:00.000Z',
    44444444-4444-4444-4444-444444444444,
    'PURCHASE', '10:00 UTC'
);

INSERT INTO learning.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type, description)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T11:00:00.000Z',
    55555555-5555-5555-5555-555555555555,
    'LOGOUT', '11:00 UTC'
);
```

When reading one partition without specifying a different `ORDER BY`, rows appear in the declared clustering order: **11:00 → 10:00 → 09:00 → 08:00**. The return order across multiple partitions does **not** become globally sorted merely because of the table's clustering order.

## 3. GreaterThan: Values Strictly Above a Threshold

**`GreaterThan`** expresses a strict comparison: `occurred_at > threshold`. Records exactly **equal** to the threshold are excluded.

CQL example:

```sql
SELECT tenant_id, event_day, occurred_at, event_id,
       event_type, description
FROM learning.events_by_tenant_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at > '2026-11-25T09:00:00.000Z'
LIMIT 100;
```

The sample dataset returns **11:00 and 10:00**, excluding **09:00**. Because clustering order is descending, if you fetch the list without changing order, later records typically appear first.

Comparing the two operators:

| Condition | Includes exact 09:00? | Result from sample data |
| --- | --- | --- |
| `occurred_at > 09:00` | No | 11:00, 10:00 |
| `occurred_at >= 09:00` | Yes | 11:00, 10:00, 09:00 |

In Spring Data, common derived suffixes are `GreaterThan` and `GreaterThanEqual`. Method names must express **mapped Java properties**, not SQL names with underscores.

Example using the entity in Section 6:

```java
List<EventRow> findByTenantIdAndEventDayAndOccurredAtGreaterThan(
    UUID tenantId, LocalDate eventDay, Instant threshold
);

List<EventRow> findByTenantIdAndEventDayAndOccurredAtGreaterThanEqual(
    UUID tenantId, LocalDate eventDay, Instant threshold
);
```

These are **derived query** methods with no hand-written Java implementation. The framework parses the names and maps `tenantId` to `tenant_id`, `eventDay` to `event_day`, and `occurredAt` to `occurred_at` per annotations/schema.

**Warning:** A derived query is only valid if Cassandra permits the predicate on that column given the actual primary key or index. You cannot change it to `findByDescriptionGreaterThan(...)` and assume Cassandra handles it efficiently, since `description` is a regular column in this table.

## 4. LessThan: Values Strictly Below a Threshold

**`LessThan`** expresses `occurred_at < threshold`. Rows exactly equal to the threshold are excluded.

```sql
SELECT tenant_id, event_day, occurred_at, event_id,
       event_type, description
FROM learning.events_by_tenant_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at < '2026-11-25T10:00:00.000Z'
LIMIT 100;
```

With our four sample rows, the result is **09:00 and 08:00**, excluding **10:00**.

| Condition | Includes exact 10:00? | Result |
| --- | --- | --- |
| `occurred_at < 10:00` | No | 09:00, 08:00 |
| `occurred_at <= 10:00` | Yes | 10:00, 09:00, 08:00 |

Corresponding derived methods (verify keyword support on your actual Spring Data Cassandra version):

```java
List<EventRow> findByTenantIdAndEventDayAndOccurredAtLessThan(
    UUID tenantId, LocalDate eventDay, Instant threshold
);

List<EventRow> findByTenantIdAndEventDayAndOccurredAtLessThanEqual(
    UUID tenantId, LocalDate eventDay, Instant threshold
);
```

A common use case is **reading data older than what the user is currently viewing**. However, using only `occurred_at < lastSeenTime` can **skip events sharing the same timestamp** as the last row on the page. If your system can have multiple rows in the same millisecond, the cursor must account for the **secondary clustering key** (`event_id`) or use the driver's paging state. Never assume timestamps are unique.

## 5. Between: Two-Sided Interval Semantics and Derived Query Limits

### 5.1. "Between" Can Be Interpreted Under Multiple Conventions

In business requirements, the phrase "from 09:00 to 11:00" leaves ambiguity about whether endpoints are included. Three forms are common:

| Interval Type | Explicit CQL Condition | With Sample Data |
| --- | --- | --- |
| **Closed** `[09:00, 11:00]` | `occurred_at >= 09:00 AND occurred_at <= 11:00` | 11:00, 10:00, 09:00 |
| **Open** `(09:00, 11:00)` | `occurred_at > 09:00 AND occurred_at < 11:00` | 10:00 |
| **Half-open** `[09:00, 11:00)` | `occurred_at >= 09:00 AND occurred_at < 11:00` | 10:00, 09:00 |

Interval notation is a **business contract**, not CQL syntax. For time-series datasets, a **half-open** interval `[from, to)` is usually convenient because two adjacent windows never both claim an event right on the boundary.

For example: the first window `[09:00, 10:00)` and the second window `[10:00, 11:00)`. An event at exactly `10:00` belongs solely to the **second window**, preventing double-counting when aggregating both results.

### 5.2. The Between Keyword in Repositories

Spring Data in many modules offers a `Between` keyword to describe two bounds; conceptually the method name looks like:

```java
// Conceptual derived method name; must verify support in your
// project's Spring Data Cassandra version and inspect generated CQL.
List<EventRow> findByTenantIdAndEventDayAndOccurredAtBetween(
    UUID tenantId,
    LocalDate eventDay,
    Instant from,
    Instant to
);
```

**Never assume a `Between` keyword shares identical semantics across all Spring Data modules.** Cassandra support, translation into specific inequality operators, and **endpoint inclusion/exclusion** policies are version-dependent details that must be verified. If the repository parser rejects the keyword, generates unsuitable CQL, or the business requires strict boundary rules, use `@Query` below.

In particular, do not write `WHERE occurred_at BETWEEN ...` out of SQL habit and assume your current Cassandra version supports that CQL syntax. The safe way to express the requirement is writing **two explicit comparison conditions**.

### 5.3. Transparent CQL for Closed Intervals

```sql
SELECT tenant_id, event_day, occurred_at, event_id,
       event_type, description
FROM learning.events_by_tenant_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at >= '2026-11-25T09:00:00.000Z'
  AND occurred_at <= '2026-11-25T11:00:00.000Z'
LIMIT 100;
```

This is a **closed** interval. If the requirement is to read logs in a range where both boundaries count, `>=` and `<=` express the contract accurately.

### 5.4. Transparent CQL for Half-Open Intervals

```sql
SELECT tenant_id, event_day, occurred_at, event_id,
       event_type, description
FROM learning.events_by_tenant_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at >= '2026-11-25T09:00:00.000Z'
  AND occurred_at < '2026-11-25T11:00:00.000Z'
LIMIT 100;
```

With our sample data, the result is **10:00 and 09:00**. This is usually the easiest choice to test and merge when partitioning consecutive time windows.

A repository method can declare the CQL directly:

```java
@Query(
    "SELECT * FROM events_by_tenant_day " +
    "WHERE tenant_id = ?0 AND event_day = ?1 " +
    "AND occurred_at >= ?2 AND occurred_at < ?3 LIMIT 100"
)
List<EventRow> findInHalfOpenWindow(
    UUID tenantId,
    LocalDate eventDay,
    Instant fromInclusive,
    Instant toExclusive
);
```

This snippet is **not a derived query**, because it explicitly states CQL via `@Query`. In return, all ambiguity around operators and inclusivity disappears.

### 5.5. Edge Cases to Define

- If `from == to`, the half-open interval `[from, to)` is **empty**; return an empty list at the service layer rather than issuing a pointless query.
- If `from > to`, treat it as invalid input; do not silently swap the two values unless business rules explicitly specify doing so.
- For a closed interval `[from, to]`, `from == to` can match rows at that exact timestamp if any exist.
- When data has multiple events at the same timestamp, a range condition can return multiple rows at one timestamp; secondary ordering follows `event_id`.
- If you expect ascending timestamp comparison, remember `CLUSTERING ORDER BY (occurred_at DESC, ...)` governs **default presentation order**, not the meaning of `>` and `<`.

## 6. Complete Entity Mapping and Repository

### 6.1. Entity Mapping the Primary Key Properly

Below is an illustrative Spring Data Cassandra entity using **multiple `@PrimaryKeyColumn` annotations directly on the entity** so Java property names for derived queries are easy to read. In practice, you can replace this with `@PrimaryKeyClass` and nested property paths if your design prefers; in that case, method names must reflect the actual property path.

```java
package com.example.events.domain;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class EventRow {

    @PrimaryKeyColumn(
        name = "tenant_id",
        type = PrimaryKeyType.PARTITIONED,
        ordinal = 0
    )
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "event_day",
        type = PrimaryKeyType.PARTITIONED,
        ordinal = 1
    )
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "occurred_at",
        type = PrimaryKeyType.CLUSTERED,
        ordinal = 0,
        ordering = Ordering.DESCENDING
    )
    private Instant occurredAt;

    @PrimaryKeyColumn(
        name = "event_id",
        type = PrimaryKeyType.CLUSTERED,
        ordinal = 1,
        ordering = Ordering.ASCENDING
    )
    private UUID eventId;

    @Column("event_type")
    private String eventType;

    private String description;

    protected EventRow() {
    }

    // Add constructor, getters/setters, and lifecycle hooks as needed.
    // Do not mutate primary key components as if updating regular
    // fields: that represents a different row identity.
}
```

The CQL table must **match** these annotations. The `ordinal` values for partition columns and clustering columns are scoped within each key group; `ordering` describes the clustering column direction. Annotations cannot automatically alter production tables when the app runs with `schema-action: NONE`.

### 6.2. Derived Repository Methods and Explicit CQL Methods

```java
package com.example.events.repository;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.MapId;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

import com.example.events.domain.EventRow;

public interface EventRepository extends CassandraRepository<EventRow, MapId> {

    // Semantics: strictly greater than, excluding threshold.
    List<EventRow> findByTenantIdAndEventDayAndOccurredAtGreaterThan(
        UUID tenantId, LocalDate eventDay, Instant threshold
    );

    // Semantics: strictly less than, excluding threshold.
    List<EventRow> findByTenantIdAndEventDayAndOccurredAtLessThan(
        UUID tenantId, LocalDate eventDay, Instant threshold
    );

    // Explicit CQL for half-open interval [from, to).
    @Query(
        "SELECT * FROM events_by_tenant_day " +
        "WHERE tenant_id = ?0 AND event_day = ?1 " +
        "AND occurred_at >= ?2 AND occurred_at < ?3 LIMIT 100"
    )
    List<EventRow> findWindow(
        UUID tenantId,
        LocalDate eventDay,
        Instant fromInclusive,
        Instant toExclusive
    );

    // Explicit CQL for closed interval [from, to].
    @Query(
        "SELECT * FROM events_by_tenant_day " +
        "WHERE tenant_id = ?0 AND event_day = ?1 " +
        "AND occurred_at >= ?2 AND occurred_at <= ?3 LIMIT 100"
    )
    List<EventRow> findClosedWindow(
        UUID tenantId,
        LocalDate eventDay,
        Instant fromInclusive,
        Instant toInclusive
    );
}
```

Notes:

1. Both `GreaterThan`/`LessThan` methods use **derived queries**; Spring Data parses the keywords against the `occurredAt` property.
2. Both `findWindow`/`findClosedWindow` methods use `@Query`, making endpoints explicit and applying `LIMIT 100`.
3. Verify the **actual generated CQL** and compatibility with your project's Spring Data Cassandra version. Never assume a method name works just because the Java compiler accepts the interface declaration.
4. The derived methods returning `List` in this simple example **lack an explicit `LIMIT`**; if partitions can hold many rows, add limiting/paging strategies instead of loading a huge list into memory.
5. `MapId` here represents the full ID of an entity with multiple `@PrimaryKeyColumn` fields; daily list queries do **not** need all clustering columns because they are not `findById`.

### 6.3. Configuring Spring Boot to Connect to the Right Keyspace

Example with Spring Boot 3.x:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

The DC name must match the actual datacenter advertised by Cassandra, e.g., `SELECT data_center FROM system.local;`. `127.0.0.1` works when the app runs on a host with port mapping; when Spring Boot runs in another container on the same Docker network, use the Cassandra service hostname and internal port.

**Do not mix** Boot 3.x `spring.cassandra.*` properties with older snippets using `spring.data.cassandra.*` without checking versions. If the application uses a custom `AbstractCassandraConfiguration`, verify which `CqlSession` bean is the active configuration source.

## 7. Writing a Service Layer to Guard Inputs and Define Intervals

A CQL-correct repository method is not enough. The service should validate inputs, prevent overly broad scans, clarify the target window, and convert zones to instants before querying.

```java
package com.example.events.service;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.stereotype.Service;

import com.example.events.domain.EventRow;
import com.example.events.repository.EventRepository;

@Service
public class EventHistoryService {

    private final EventRepository repository;

    public EventHistoryService(EventRepository repository) {
        this.repository = repository;
    }

    public List<EventRow> readWindow(
            UUID tenantId,
            LocalDate eventDay,
            Instant fromInclusive,
            Instant toExclusive) {

        if (tenantId == null || eventDay == null
                || fromInclusive == null || toExclusive == null) {
            throw new IllegalArgumentException(
                "Tenant, date, and both timestamps are required");
        }

        if (fromInclusive.isAfter(toExclusive)) {
            throw new IllegalArgumentException(
                "Start timestamp must be less than or equal to end timestamp");
        }

        if (fromInclusive.equals(toExclusive)) {
            return List.of();
        }

        return repository.findWindow(
            tenantId, eventDay, fromInclusive, toExclusive);
    }
}
```

Even with `from/to` validation, the code above still **queries only one partition** `(tenantId, eventDay)` and caps results at 100 rows. If the client passes a range spanning multiple days, this method **does not automatically locate other day partitions**. The API must publish valid bounds (for example, requiring `from/to` to fall within the chosen day), or include an orchestration layer that splits across days and queries each bucket.

Furthermore, to prevent a day with millions of events from being drained via consecutive requests, cap page counts, rate-limit calls, bound partition sizes, and enforce backpressure. `LIMIT` caps rows for **a single query**, not all risks under thousands of concurrent requests.

## 8. CQL Rules for Range Comparisons

### 8.1. Partition Key Equality Is the Baseline Condition

All example queries contain:

```sql
WHERE tenant_id = ? AND event_day = ?
```

This condition is critical because `tenant_id` and `event_day` **together form the composite partition key**. Omitting `event_day` means you have not identified a single partition. Do not expect every derived method with `OccurredAtGreaterThan` to execute efficiently in Cassandra without specifying both tenant and day.

| Condition | Fits Example Table? | Reason |
| --- | --- | --- |
| `tenant_id = ? AND event_day = ? AND occurred_at > ?` | Yes | Full partition key; range on first clustering column. |
| `tenant_id = ? AND event_day = ? AND occurred_at < ?` | Yes | Same, time-bounded range inside partition. |
| `tenant_id = ? AND event_day = ? AND occurred_at >= ? AND occurred_at < ?` | Yes | Both bounds on the same clustering column. |
| `tenant_id = ? AND occurred_at > ?` | Should not be treated as a standard partition query | Missing `event_day`; does not identify full partition. |
| `event_day > ?` | Not an optimal date-range scan on this table | `event_day` is part of the partition key, not a clustering column supporting arbitrary cluster-wide ranges. |
| `event_type > ?` | Unsuited to this read model | `event_type` is a regular column, not a designed range query path. |
| `tenant_id = ? AND event_day = ? AND event_id > ?` | Insufficient clustering context | `event_id` follows `occurred_at`; restrictions must respect clustering key order. |

**Derived queries are syntax sugar for writing concise Java, not an automatic index builder**. A cleanly named method can still trigger `InvalidQueryException` or expensive scans if it does not fit the schema.

### 8.2. Clustering Order and Range Queries

The table uses:

```sql
WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
```

This does not invert the meaning of `occurred_at > ?`. Comparisons still evaluate timestamp values; **the order of returned rows** is what reflects clustering order. To alter returned ordering with `ORDER BY`, Cassandra enforces strict constraints tied to clustering order and partitions; always test valid queries rather than arbitrarily writing `ORDER BY event_type`.

Notes:

- A range on the **first clustering column** is the simplest and most controllable case.
- Trailing clustering columns may require suitable constraints on preceding columns; do not put arbitrary ranges on an arbitrary clustering column and expect it to be valid.
- `ALLOW FILTERING` can mask design flaws by reading and filtering extra data, yet it can cause latency to grow with data volume. Never rely on it as a default workaround for derived methods.

### 8.3. Multiple Days Do Not Merge into One Partition

If you need all events from `2026-11-24T23:00:00Z` to `2026-11-25T01:00:00Z`, that interval spans two UTC days. If `event_day` is computed in UTC, rows reside across **two partitions**: day 24 and day 25. You cannot pass `event_day = '2026-11-25'` and expect to see rows from day 24.

Two main approaches:

1. **Bucket-level orchestration**: determine the days to read, run range queries on each partition, and merge results by timestamp while bounding day count, row count, and resources.
2. **Table for another query pattern**: if the application continuously reads multi-day wide ranges, consider a different partition model or a dedicated secondary table serving that query.

Avoid generating thousands of daily partitions and firing sequential `SELECT` calls inside a single HTTP request. Distributed Cassandra does not make multi-partition scans free.

## 9. Instant, LocalDate, and Millisecond Precision

### 9.1. CQL Timestamps Do Not Store Timezones

CQL `timestamp` represents **an absolute instant in time**, typically at **millisecond** precision; Java Driver 4.x commonly maps it to `Instant`. Strings with different offsets pointing to the same instant compare identically.

```text
2026-11-25T08:30:00+07:00
            =
2026-11-25T01:30:00Z
```

When designing APIs, pass ISO 8601 timestamps with `Z` or an explicit offset. Never parse `"08:30"` into an instant using the server machine's default timezone; results can shift when containers deploy in another region.

### 9.2. Event Day Must Use the Same Bucketing Rule Across All Writers

For example, a system using Vietnam business dates:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant observedAt = Instant.parse("2026-11-24T18:30:00Z");
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate eventDay =
    observedAt.atZone(businessZone).toLocalDate();
// eventDay = 2026-11-25
```

If one writer computes `event_day` in UTC (Nov 24) while the query reader uses Vietnam time (Nov 25), data lands in **different partitions** and range queries will miss rows. This is a data modeling bug—it cannot be fixed by changing `GreaterThan` to `LessThan` or raising CL.

The seed data in Section 2 uses UTC dates and timestamps on the same day to illustrate intervals. In real applications, **pick and document** the zone used for the `event_day` partition key, including for historical backfills.

### 9.3. Timestamp Precision and Boundary Points

CQL `timestamp` stores millisecond precision, whereas `Instant` can hold nanoseconds. A query bound like:

```java
Instant threshold =
    Instant.parse("2026-11-25T09:00:00.000000500Z");
```

has sub-millisecond components. When bound to a CQL timestamp, that sub-millisecond precision cannot be preserved intact in the database. With `>` or `>=` bounds, a row at that exact millisecond may be included or excluded unexpectedly if the app relies on higher precision than CQL supports.

Recommended rules:

- Normalize/validate timestamp bounds at the API boundary to **milliseconds** when the app defines queries over Cassandra timestamps.
- Do not truncate arbitrarily if business contracts require **strictly after** an instant with microseconds/nanoseconds: define whether to step to the next millisecond or the equivalent boundary per comparison semantics.
- Include `event_id` as the second clustering column so events sharing the same millisecond remain distinct rows.
- Test **exact threshold**, **-1 ms**, and **+1 ms** cases to lock down the contract.

### 9.4. Using Half-Open Intervals for Business Days

To fetch an entire business day in a specific timezone, compute both bounds using `LocalDate` and `ZoneId`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate day = LocalDate.of(2026, 11, 25);

Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();
// [2026-11-24T17:00:00Z, 2026-11-25T17:00:00Z)
```

Using `>= start` and `< end` ensures events at the exact start of the next day are **not** pulled into the previous day. In zones with daylight saving time, a day can last 23 or 25 hours; never hardcode +24 hours for all `ZoneId` values.

Note: **an instant range does not replace the partition key**. You must still specify `event_day` matching the exact same bucketing rule. If the schema computes dates in a different zone, fix the normalization in business logic or data migration, not just in the query.

## 10. Paging, LIMIT, Cursors, and Performance

### 10.1. Range Queries Can Still Return Too Many Rows

In a large partition, `occurred_at > ?` might match hundreds of thousands of events. If a repository returns an unbounded `List<EventRow>`, the app may materialize huge numbers of objects, fetch many CQL pages, and hold them all in RAM.

Mitigations:

- Pick appropriately sized buckets; for high-volume tenants, a single day can still become a hot partition.
- Enforce a meaningful **row limit** on the API, such as 100 rows per request, via explicit `@Query` or version-appropriate repository limit features.
- Use **driver page size / paging state** when reading further pages instead of returning the entire dataset at once.
- Cap how many day buckets are read in one request and total merged payload size.
- Monitor p95/p99 latency, timeouts, retry counts, partition sizes, and tombstone warnings.

### 10.2. LIMIT Differs from Page Size

`LIMIT 100` means the query returns **at most 100 rows**. Java Driver page size, such as `setPageSize(25)`, controls **how many rows one network fetch targets**, without capping the total query at 25 rows.

An example using Java Driver directly when explicit statement control is required:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class EventRangeCqlReader {

    private final CqlSession session;
    private final PreparedStatement rangeQuery;

    public EventRangeCqlReader(CqlSession session) {
        this.session = session;
        this.rangeQuery = session.prepare(
            "SELECT tenant_id, event_day, occurred_at, event_id, " +
            "event_type, description " +
            "FROM learning.events_by_tenant_day " +
            "WHERE tenant_id = ? AND event_day = ? " +
            "AND occurred_at >= ? AND occurred_at < ? LIMIT 100"
        );
    }

    public ResultSet read(
            UUID tenantId, LocalDate day,
            Instant start, Instant end) {

        BoundStatement bound = rangeQuery
            .bind(tenantId, day, start, end)
            .setPageSize(25);

        return session.execute(bound);
    }
}
```

With Spring Data repositories, `@Query` or derived queries are usually more convenient for application CRUD and queries; direct Java Driver usage fits when low-level control over statement options, execution profiles, or paging state is needed.

### 10.3. Never Use Timestamp Alone as a Cursor When Ties Can Occur

If `occurred_at` can have multiple events in the same millisecond, using only `occurred_at < lastSeenTimestamp` can drop the remaining events at that timestamp. This issue is especially clear when the clustering key is `(occurred_at, event_id)`.

Approaches:

1. **Driver paging state** for queries keeping identical statements and bind values, managing token lifecycles and validity between calls.
2. **Full keyset cursor** along the clustering key when queries and tuple comparisons are designed to match CQL/Cassandra version support, accompanied by boundary tests.
3. **Adjusting the bucket/key model** if time-based pagination cannot satisfy volume or ordering demands.

Never turn raw paging state into a permanent business ID. It can depend on query structure, data state, and driver version. Concurrent data mutations also mean pagination patterns from relational SQL do not always carry over unchanged.

## 11. Consistency Levels and Surprising Results

The exact same range query can return different results at closely spaced times under concurrent writes and multiple replicas. `GreaterThan`/`LessThan` are only **filter conditions**, while data freshness and availability depend on RF, CL, networking, and write patterns.

| Situation | Accurate Mental Model |
| --- | --- |
| Write succeeds at low CL, immediate read at different CL | Read may hit a replica that has not seen the write yet; verify read/write CL pairing and business requirements. |
| Reading at `LOCAL_QUORUM` with local RF = 3 | Typically requires two replicas in the local DC to respond; carries corresponding latency and availability trade-offs. |
| Valid query misses an event right near the boundary | Check `>`/`>=`, `<`/`<=`, millisecond precision, date bucket, and CL rather than jumping to one conclusion. |
| Range query hits `ReadTimeout` | Can result from huge partitions, heavy tombstones, slow replicas, or CL; swapping comparators will not fix it. |
| Retrying reads after timeout | Reads can usually be retried per an appropriate policy, but cap retries to avoid retry storms when the cluster is degraded. |
| Data has two concurrent writers | Cassandra reconciles mutations by timestamp and column semantics; do not assume cluster-wide linearizable transactions. |

With a **single-node RF = 1 lab**, comparison operators can still be tested, yet a lab cannot validate quorum behavior when losing a replica in an RF = 3 cluster. `@Query` and derived methods cannot override keyspace topology or replication.

## 12. Common Mistakes with GreaterThan, LessThan, and Between

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Derived method compiles, yet startup reports parser/Unsupported keyword | Spring Data Cassandra version does not support that keyword or property path. | Check version docs/API; use explicit `@Query` if appropriate. |
| `Between` produces unexpected endpoint behavior | Ambiguous closed/open range; framework uses different semantics than expected. | Write `>= ... AND < ...` or `>= ... AND <= ...` per contract, test boundary points. |
| `InvalidQueryException` when filtering `occurred_at` | Missing part of partition key, wrong clustering restriction order, or wrong column name. | Check CQL `PRIMARY KEY`, ensure equality on `tenant_id` and `event_day`. |
| `event_day > ?` behaves nothing like SQL | `event_day` is part of the partition key, not a clustering range in this table. | Compute bucket list to read or design another table matching the query pattern. |
| `ALLOW FILTERING` makes query "work" but slowly | Cassandra filters across broad data instead of routing cleanly. | Redesign partition/index, verify query plan and volume. |
| Record at exact timestamp is missing | Used `>`/`<` instead of `>=`/`<=`, or timestamp precision mismatch. | Test equal timestamps, ±1 ms offsets, and timestamp binding. |
| Only the first page of data returns | Treated page size as total cap or ignored paging state. | Separate LIMIT from fetch page size; implement proper paging API. |
| Duplicate or skipped results during pagination | Cursor tracks only timestamp, omitting secondary clustering key. | Use paging state or full-key cursor in a controlled way. |
| Last night's data is missing | Writer and reader derived `event_day` from different `ZoneId`s. | Standardize on one business zone and inspect backfill/migration if partitions were split. |
| Query returns a massive list | Unbounded derived finder or overly wide partition. | Add limits, partition bucketing, paging, and monitor memory/latency. |
| `ReadTimeout` on wide range | Heavy query, tombstones, slow replica, or unsuitable CL. | Profile partition/query, monitor cluster, enforce limits and proper table design. |
| Two days or two tenants mix results | Wrong param order, bind values, or property mapping. | Verify `?0`/`?1` order and property/column names using isolated test data. |

### Choosing How to Handle Errors in the API

Never turn every exception into `List.of()`. Distinguish **a valid empty result** from **invalid CQL**, **mapping errors**, **timeouts**, and **insufficient replicas for CL**. When the API receives invalid bounds, return a clear validation error; when a query times out, return an SLA-aligned status and apply a retry/backoff plan rather than pretending Cassandra holds no data.

## 13. Test Matrix and Hands-On Practice

### 13.1. Mandatory Boundary Cases

Use seed data at 08:00, 09:00, 10:00, and 11:00 UTC.

| Query | Expected Result (UTC) |
| --- | --- |
| `occurred_at > 09:00` | 11:00, 10:00 |
| `occurred_at >= 09:00` | 11:00, 10:00, 09:00 |
| `occurred_at < 10:00` | 09:00, 08:00 |
| `occurred_at <= 10:00` | 10:00, 09:00, 08:00 |
| `occurred_at > 09:00 AND occurred_at < 11:00` | 10:00 |
| `occurred_at >= 09:00 AND occurred_at <= 11:00` | 11:00, 10:00, 09:00 |
| `occurred_at >= 09:00 AND occurred_at < 11:00` | 10:00, 09:00 |
| `[09:00, 09:00)` | Empty |
| `[09:00, 09:00]` | Row at exactly 09:00, if present |

Tests must assert **contents + row count + boundaries**, not merely check that the repository returned a non-null `List`.

### 13.2. Testing with Varied Data and Keys

1. Insert events for a **second tenant** on the same day and timestamp; confirm querying the first tenant never leaks them.
2. Insert events for the first tenant on a **different `event_day`**; confirm querying reads only the requested day.
3. Insert two events sharing `occurred_at` with different `event_id` values; confirm both coexist in the partition.
4. Run `GreaterThan`, `LessThan`, and `findWindow`; compare against manual CQL on the same data and CL.
5. Test `from == to` and `from > to` in the service, verifying clearly defined behavior.
6. Test a threshold at `2026-11-25T09:00:00.001Z`, verifying it is not accidentally treated as 09:00:00.000.
7. Test an instant near 00:00 UTC with business date `Asia/Ho_Chi_Minh`, confirming bucketing uses the right zone.
8. Insert over 100 rows in one partition, confirm `findWindow` returns at most 100; evaluate paging state if continuing reads are supported.
9. Intentionally declare a derived query missing `eventDay` in an isolated test branch, observe the failure or disallowed query; never ship that query to production.
10. If using derived `Between` on your project's version, test both endpoints accurately and inspect the executed CQL; if unsupported, switch to `@Query`.

### 13.3. Self-Assessment Questions

**1. Why can `findByOccurredAtGreaterThan` alone fail in Cassandra?**

Because it lacks the partition key `(tenant_id, event_day)`, so Cassandra cannot route directly to a single partition under the chosen model. Query derivation does not create indexes automatically.

**2. When should you use a half-open interval?**

When chaining consecutive intervals without double-counting rows on shared boundaries, especially for timestamps: `[from, to)` corresponds to `>= from` and `< to`.

**3. Why should you not assume `Between` is always inclusive on both ends?**

Because a keyword name alone does not prove the semantics generated by **your specific Spring Data Cassandra version**. You must verify support and the actual query; `@Query` with explicit operators eliminates this ambiguity.

**4. Why can `GreaterThan` still be slow even with the partition key provided?**

If the partition is huge, holds many tombstones, or the query matches too many rows, even accurate routing still forces heavy reads and transfers. You need limits/paging, load monitoring, and adjusted bucketing.

**5. Why can a timestamp-only cursor drop rows?**

Because multiple rows can share the same millisecond; the second clustering key `event_id` distinguishes them. Using only `occurred_at < last` can skip unseen rows sharing that timestamp.

**6. Can consistency level fix queries hitting the wrong day?**

No. CL controls replica acknowledgments and affects reading the latest writes, yet it cannot fix writers and readers computing `event_day` in different zones and querying the wrong partition.

## 14. Checklist When Reviewing Derived Range Queries

- [ ] Query patterns are identified before designing entities and repositories.
- [ ] `WHERE` includes all partition key components when reading within a partition.
- [ ] Ranges apply to clustering columns in valid key order; never rely on `ALLOW FILTERING`.
- [ ] Property names in derived methods match Java mappings; generated CQL has been tested.
- [ ] Strictly distinguish `GreaterThan` (`>`) from `GreaterThanEqual` (`>=`), and `LessThan` (`<`) from `LessThanEqual` (`<=`).
- [ ] Never blindly assume `Between` support or endpoint inclusivity; when needed, use `@Query` with explicit `>=`/`<` or `<=`.
- [ ] `from` and `to` are validated, with empty intervals and bound ordering clearly defined.
- [ ] `Instant` values are normalized to timestamp precision and passed as bind parameters.
- [ ] Day buckets and timestamps use the exact same business zone rules on both reads and writes.
- [ ] `LIMIT` and appropriate paging are applied; never load unbounded results into a `List`.
- [ ] Time-based pagination handles duplicate timestamps and secondary clustering keys.
- [ ] Tests cover at least exact thresholds, ±1 ms offsets, two tenants/days, multiple pages, and empty partitions.
- [ ] RF/CL, retries, and replica health are accounted for without confusing them with range comparisons.
- [ ] Latency, timeouts, partition sizes, and tombstone impact are monitored.
- [ ] Any method or CQL not yet verified on the actual Spring Data/Cassandra version must be integration-tested before release.

**Conclusion:** `GreaterThan` and `LessThan` cleanly express single-sided comparisons in Spring Data Cassandra repositories; `Between` expresses a two-bound intent yet requires checking version support and endpoint boundaries. For time-window APIs, `@Query` explicitly stating `>= from AND < to` makes the contract clearer and easier to test. Even more important than syntax are **complete partition keys, ranges on valid clustering columns, timezone/precision control, paging, and distributed performance**.
