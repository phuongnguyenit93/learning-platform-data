# Reading Clustering Ranges and Tracking Position with Business Keys

## 1. The problem: how to continue loading a list without missing rows?

In **Spring Data Cassandra**, repositories, `CassandraTemplate`, and the Java Driver execute CQL, map entities or projections, and return data to the application. However, an API displaying a long history must solve another problem: **reading an ordered slice and knowing exactly where to resume on the next call**.

For example, a "customer event history by day" screen has these requirements:

- Return up to 50 newest events, then load older events incrementally.
- Preserve deterministic order when multiple events occur **within the same millisecond**.
- Read only rows belonging to **one customer and one day bucket**, avoiding cluster-wide scans.
- Avoid relying on `OFFSET 10000` pagination common in relational SQL.
- When the first response finishes, return an **application cursor** carrying enough information for the next query.

These problems connect directly to **partition keys**, **clustering columns**, **projections**, Java Driver **paging state**, and **keyset pagination** using business keys.

This lesson distinguishes three layers:

1. **Clustering range**: using `WHERE` on clustering keys to select rows within a range after locating the partition.
2. **Projection**: fetching and mapping only the columns needed by the API, while **retaining the key components needed to build a cursor**.
3. **Continuation**: tracking the last returned position using the full sort key, or using the driver's opaque paging state as needed.

> **Core point:** A single timestamp alone is usually **not a strong enough cursor**. If two rows share the same `occurred_at`, the cursor needs a tie-breaker key such as `event_id`—and the next-page query must follow the **exact clustering order**.

This lesson belongs to the **Projections and Pagination** chapter in the `SPRING_DATA_CASSANDRA` module: reading Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL while designing partition keys, consistency, paging, and performance for a distributed data model.

## 2. Partition keys, clustering keys, and ordering in Cassandra

In Cassandra, tables are normally designed **around the queries they serve**. A partition key determines the replica set storing the data; clustering columns define row ordering **within the same partition**.

```mermaid
flowchart TD
    A["API: customer + day + cursor"] --> B["Locate exact partition<br/>(customer_id, bucket_day)"]
    B --> C["Rows ordered by<br/>(occurred_at DESC, event_id DESC)"]
    C --> D["SELECT needed projection columns"]
    D --> E["Return N rows + last row position"]
    E --> F["Next page: clustering tuple less than cursor"]
```

Distinguishing the concepts:

| Concept | Purpose | Example |
|---|---|---|
| **Partition key** | Routes to a partition/replica set; normally requires full equality predicates. | `(customer_id, bucket_day)` |
| **Clustering key** | Identifies and sorts rows within a partition. | `(occurred_at, event_id)` |
| **Full primary key** | Uniquely identifies a row; combines partition key and clustering columns. | `(customer_id, bucket_day, occurred_at, event_id)` |
| **Clustering range** | Bounds an ordered slice of rows within a partition. | `occurred_at >= start AND occurred_at < end` |
| **Keyset cursor** | Describes the position issued to clients using key values. | `occurred_at` + `event_id`, bound to customer/day |
| **Driver paging state** | Opaque token used by Cassandra Driver/cluster to resume a query. | Bytes/token returned by driver |
| **Projection** | Fetches only needed fields instead of the full entity. | `occurred_at`, `event_id`, `event_type`, `summary` |

**Clustering order is not cluster-wide order.** When two customers sit in different partitions, Cassandra does not merge their rows into a single global timeline. If a product needs a multi-partition or multi-day feed, you must add a bounded merge step or build a table serving that exact query pattern.

### Why are there two clustering columns?

CQL `timestamp` stores instants at **millisecond precision**. Two distinct events can share the same `occurred_at`. If only the timestamp were part of the primary key alongside customer/day, writes within the same millisecond would target the same row.

`event_id uuid` acts as the second clustering column to disambiguate them. It carries **no chronological meaning** if generated as a random UUID; time order comes from `occurred_at`, while the UUID creates a deterministic tie-breaker when timestamps collide.

## 3. Preparing a CQL schema with pagination-friendly ordering

Suppose you have a single-node learning environment in datacenter `dc1`. Create the keyspace and table:

```sql
-- RF=1 is only for a single-node lab.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};

CREATE TABLE IF NOT EXISTS learning.events_by_customer_day (
    customer_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    summary text,
    PRIMARY KEY ((customer_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Choosing `DESC, DESC` is intentional:

- **Newer** events are read first.
- When multiple events share a timestamp, `event_id` imposes a deterministic descending order.
- "Reading after the last position" uses a **clustering tuple less than** the cursor value: `(occurred_at, event_id) < (lastAt, lastId)` under this uniform descending design.
- If you change the schema to a mixed order like `occurred_at DESC, event_id ASC`, never copy the cursor condition verbatim; verify and redesign the comparison according to the mixed order.

**Do not think of `DESC` as flipping `<`/`>` semantics.** CQL comparison operators still compare values normally; clustering order controls the traversal direction. For multi-column cursors, **verify directly** against rows with colliding timestamps on your running Cassandra version.

### Sample data with two colliding timestamps

```sql
INSERT INTO learning.events_by_customer_day (
    customer_id, bucket_day, occurred_at, event_id, event_type, summary
) VALUES (
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    '2026-11-25', '2026-11-25T11:00:00.000Z',
    66666666-6666-6666-6666-666666666666,
    'LOGIN', '11:00 event'
);

INSERT INTO learning.events_by_customer_day (
    customer_id, bucket_day, occurred_at, event_id, event_type, summary
) VALUES (
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    '2026-11-25', '2026-11-25T10:00:00.000Z',
    55555555-5555-5555-5555-555555555555,
    'VIEW', 'Event A at 10:00'
);

INSERT INTO learning.events_by_customer_day (
    customer_id, bucket_day, occurred_at, event_id, event_type, summary
) VALUES (
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    '2026-11-25', '2026-11-25T10:00:00.000Z',
    44444444-4444-4444-4444-444444444444,
    'VIEW', 'Event B at 10:00'
);

INSERT INTO learning.events_by_customer_day (
    customer_id, bucket_day, occurred_at, event_id, event_type, summary
) VALUES (
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    '2026-11-25', '2026-11-25T10:00:00.000Z',
    33333333-3333-3333-3333-333333333333,
    'PURCHASE', 'Event C at 10:00'
);

INSERT INTO learning.events_by_customer_day (
    customer_id, bucket_day, occurred_at, event_id, event_type, summary
) VALUES (
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    '2026-11-25', '2026-11-25T09:00:00.000Z',
    22222222-2222-2222-2222-222222222222,
    'PURCHASE', '9:00 event'
);

INSERT INTO learning.events_by_customer_day (
    customer_id, bucket_day, occurred_at, event_id, event_type, summary
) VALUES (
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    '2026-11-25', '2026-11-25T08:00:00.000Z',
    11111111-1111-1111-1111-111111111111,
    'LOGOUT', '8:00 event'
);
```

Reading one partition:

```sql
SELECT occurred_at, event_id, event_type, summary
FROM learning.events_by_customer_day
WHERE customer_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND bucket_day = '2026-11-25'
LIMIT 10;
```

Expected order: **11:00/66**, **10:00/55**, **10:00/44**, **10:00/33**, **09:00/22**, **08:00/11**. The two-digit suffixes are just shorthand for the sample UUIDs.

Sample `INSERT` statements are standard primary-key upserts. Re-running them in a lab overwrites the same keys; never run this seed against production data.

## 4. Reading a clustering range with clear boundaries

### 4.1. Time-bounded query within a partition

To read events in **[09:00, 11:00)**:

```sql
SELECT occurred_at, event_id, event_type, summary
FROM learning.events_by_customer_day
WHERE customer_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND bucket_day = '2026-11-25'
  AND occurred_at >= '2026-11-25T09:00:00.000Z'
  AND occurred_at < '2026-11-25T11:00:00.000Z'
LIMIT 50;
```

Result from the sample data: three events at **10:00** and one event at **09:00**. The row at exact **11:00** is excluded by `<`.

| Interval | CQL condition | Includes upper bound? |
|---|---|---|
| `[from, to)` | `occurred_at >= from AND occurred_at < to` | No |
| `[from, to]` | `occurred_at >= from AND occurred_at <= to` | Yes |
| `(from, to)` | `occurred_at > from AND occurred_at < to` | Neither endpoint |
| `(from, to]` | `occurred_at > from AND occurred_at <= to` | Includes `to` |

A **half-open** interval lets you stitch consecutive time windows together without double-counting rows sitting on the boundary: `[09:00, 10:00)` and `[10:00, 11:00)`.

### 4.2. Valid range predicates without a partition key are still insufficient

Cassandra CQL enforces primary-key restriction rules. Writing only:

```sql
-- Not a query matching the designed schema:
SELECT * FROM learning.events_by_customer_day
WHERE occurred_at >= '2026-11-25T09:00:00.000Z';
```

omits the `(customer_id, bucket_day)` partition key. Therefore, never treat this as a default API for "filtering by time across the entire system". Adding `ALLOW FILTERING` does not replace designing a table for the query pattern.

### 4.3. When do you need to read multiple partitions?

If the product asks for "customer history from the 24th to the 26th", a daily-bucketed table creates **three partitions** (assuming consistent zone bucketing). No range predicate on `bucket_day` automatically merges three partitions into one clustering scan.

Options:

1. Coordinate reading a **bounded number of buckets**, merging chronologically in the service.
2. Design a secondary table tailored to another query pattern if cross-day reads are frequent.
3. Store a **bucket-aware cursor** when spanning multiple days so you know which day you are on and when to advance to the prior day.

Add multi-bucket coordination only after getting the single-partition algorithm right and measuring partition/row/request limits. Next we build the cursor for **one partition**, then extend carefully.

## 5. Why does a timestamp-only cursor skip rows?

Suppose a page has a **2-row** limit, and page 1 returns:

```text
11:00  event 66
10:00  event 55     <-- last row of page
```

If the cursor stores only `lastOccurredAt = 10:00`, the next page queries:

```sql
-- WRONG EXAMPLE WHEN MULTIPLE ROWS SHARE A TIMESTAMP:
SELECT occurred_at, event_id, event_type, summary
FROM learning.events_by_customer_day
WHERE customer_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND bucket_day = '2026-11-25'
  AND occurred_at < '2026-11-25T10:00:00.000Z'
LIMIT 2;
```

It returns **09:00/22** and **08:00/11**, silently skipping **10:00/44** and **10:00/33** even though neither was ever sent to the client.

Changing it to `occurred_at <= 10:00` causes the next page to return `10:00/55` again—**duplicating an already-sent row**. Neither solves colliding timestamps.

**Solution:** the cursor must retain the **complete clustering tuple used for ordering**, which in this example is:

```text
lastOccurredAt = 2026-11-25T10:00:00.000Z
lastEventId    = 55555555-5555-5555-5555-555555555555
```

And retain `customer_id` and `bucket_day` to know which partition the cursor targets.

> The tie-breaker key does not have to be named `event_id`. It must be a key component that is **immutable, unique within the defined scope, and present in clustering order**. An independently generated business ID can serve that role when modeled as a clustering column.

## 6. Querying the next page with clustering tuples

Cassandra CQL supports **tuple notation** to compare multiple clustering columns in key order. With clustering columns `occurred_at` followed by `event_id`, the next page can be written as:

```sql
SELECT occurred_at, event_id, event_type, summary
FROM learning.events_by_customer_day
WHERE customer_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND bucket_day = '2026-11-25'
  AND (occurred_at, event_id) <
      ('2026-11-25T10:00:00.000Z',
       55555555-5555-5555-5555-555555555555)
LIMIT 2;
```

Under the `occurred_at DESC, event_id DESC` design, the expected output is:

```text
10:00  event 44
10:00  event 33
```

Page 2's cursor captures **event 33's key**. The following page with `(10:00, event33)` returns:

```text
09:00  event 22
08:00  event 11
```

### Tuple comparison differs from two independent predicates

To understand lexicographic (component-by-component) comparison, consider `(occurred_at, event_id)`. With both columns descending as in our table, "rows coming after" conceptually means:

```text
occurred_at < lastOccurredAt
OR
occurred_at = lastOccurredAt AND event_id < lastEventId
```

Tuple notation expresses that comparison across **uniform clustering order** cleanly with less risk on equality cases. Never write:

```sql
-- NOT EQUIVALENT to tuple comparison:
AND occurred_at < :lastAt
AND event_id < :lastId
```

The conjunctive predicate demands **both columns** be strictly smaller, wrongly filtering out valid rows. Moreover, Cassandra restricts how predicates on clustering columns can be combined, so this is not a "safer" substitute for tuples.

**Version/DDL note:** tuple comparisons must list clustering columns in **exact declared order**, supply the full partition key, and obey Cassandra's restriction rules. With mixed `DESC/ASC` ordering, or when combining multiple range predicates on the same columns, verify exact CQL and ordering on your target cluster; never copy `<` blindly.

### Keyset pagination differs from paging state

Each keyset query is **a fresh query with new comparison predicates**; it does not reuse an earlier query's opaque paging state. This is advantageous when the API wants an intelligible logical cursor tied to stable business keys.

Still, it **does not automatically provide a snapshot**: if new rows are inserted or deleted between requests, the dataset at the time of the next call can change. Keyset usually avoids "shifting-offset" duplicates when rows arrive at the head of the list, yet it cannot guarantee an immutable snapshot across multiple requests.

## 7. Projections: fetching only needed data without dropping cursor keys

### 7.1. CQL projection

A table might have dozens of columns, while a UI card needs only event type and summary. The query:

```sql
SELECT occurred_at, event_id, event_type, summary
FROM learning.events_by_customer_day
WHERE customer_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa
  AND bucket_day = '2026-11-25'
LIMIT 51;
```

is a **CQL-level projection**: it fetches the exact four columns needed for display **and** cursor construction. No `SELECT *` is needed for the card feed.

**Common mistake:** over-optimizing by removing `occurred_at` or `event_id` from `SELECT`, then losing the exact continuation point. To build a keyset cursor, **every sort/tie-breaker key must be present in the result**.

### 7.2. Java-layer DTO projection

A DTO independent of the full entity:

```java
package com.example.feed.dto;

import java.time.Instant;
import java.util.UUID;

public record EventPreview(
    Instant occurredAt,
    UUID eventId,
    String eventType,
    String summary
) {
}
```

When reading a `Row` from the Java Driver, map the columns explicitly:

```java
import com.datastax.oss.driver.api.core.cql.Row;
import com.example.feed.dto.EventPreview;

public final class EventPreviewMapper {

    public static EventPreview map(Row row) {
        return new EventPreview(
            row.getInstant("occurred_at"),
            row.getUuid("event_id"),
            row.getString("event_type"),
            row.getString("summary")
        );
    }
}
```

Do not convert timestamps into `LocalDateTime` using the server's default timezone. `Instant` represents a point in time, while display zones belong to the UI or business layer. When CQL `timestamp` is part of the key, reading `Instant` back from the database preserves the **exact millisecond precision stored**.

### 7.3. Interface projection in a Spring Data repository

If you want to leverage repositories, use an **interface-based projection** exposing the needed fields:

```java
package com.example.feed.projection;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

public interface EventPreviewView {
    UUID getCustomerId();
    LocalDate getBucketDay();
    Instant getOccurredAt();
    UUID getEventId();
    String getEventType();
    String getSummary();
}
```

Against an `EventEntity` mapping the corresponding properties, an illustrative repository:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.MapId;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventRepository
        extends CassandraRepository<EventEntity, MapId> {

    @Query(
        "SELECT customer_id, bucket_day, occurred_at, event_id, " +
        "event_type, summary " +
        "FROM events_by_customer_day " +
        "WHERE customer_id = ?0 AND bucket_day = ?1 LIMIT 51"
    )
    List<EventPreviewView> firstPreview(UUID customerId, LocalDate day);

    @Query(
        "SELECT customer_id, bucket_day, occurred_at, event_id, " +
        "event_type, summary " +
        "FROM events_by_customer_day " +
        "WHERE customer_id = ?0 AND bucket_day = ?1 " +
        "AND (occurred_at, event_id) < (?2, ?3) LIMIT 51"
    )
    List<EventPreviewView> nextPreview(
        UUID customerId, LocalDate day,
        Instant lastAt, UUID lastId
    );
}
```

This shows the **repository API shape**; integration-test it against your entity mapping and Spring Data Cassandra version—both projection/interface binding and CQL tuple syntax must match your real schema. For complex queries/DTOs or explicit statement control, Java Driver/`CqlTemplate` with a mapper can be more transparent.

`51` makes sense when the API returns **50 items** and reads **1 lookahead row** to detect whether another page exists. Never return the lookahead row to the client or derive the cursor from the lookahead row.

## 8. Entity mapping for the sample table

Spring Data Cassandra can map CQL tables using `@PrimaryKeyColumn` directly on the entity:

```java
package com.example.feed.domain;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_customer_day")
public class EventEntity {

    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 0,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID eventId;

    @Column("event_type")
    private String eventType;

    private String summary;

    protected EventEntity() {
    }

    public UUID getCustomerId() { return customerId; }
    public LocalDate getBucketDay() { return bucketDay; }
    public Instant getOccurredAt() { return occurredAt; }
    public UUID getEventId() { return eventId; }
    public String getEventType() { return eventType; }
    public String getSummary() { return summary; }

    // When writing via repository: add constructors/factories,
    // check key values are non-null, and never mutate IDs after saving.
}
```

Here `MapId` can represent the full four-part primary key. Still, **reading a page from a partition is not a `findById` operation**: a page is selected by partition-key equality plus clustering-key ranges.

Spring Boot 3.x configuration might look like:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

`schema-action: NONE` indicates the schema is created and maintained via CQL or migrations. When running inside a Docker network, `contact-points` must resolve to a host reachable from the **application container**, not blindly `localhost`.

## 9. Java Driver example: 50-row-per-page keyset pagination

To illustrate the algorithm without tying it to a specific repository overload, here is an example using a Spring-managed `CqlSession` (Java Driver 4.x).

### 9.1. Cursor and response contracts

```java
package com.example.feed.query;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

public record FeedCursor(
    UUID customerId,
    LocalDate bucketDay,
    Instant lastOccurredAt,
    UUID lastEventId
) {
}

public record FeedPage(
    List<EventPreview> items,
    FeedCursor nextCursor
) {
}
```

Both records illustrate the **contract structure**; in standard Java source, place each `public record` in its matching file (e.g., `FeedCursor.java` and `FeedPage.java`) or adjust visibility. `nextCursor == null` indicates no further page remains in the read data.

`FeedCursor` stores:

- `customerId` and `bucketDay` — partition identifier.
- `lastOccurredAt` and `lastEventId` — **the complete key position of the last returned row**, in clustering order.
- No need to store `summary` or `eventType` to track position.

### 9.2. Service reading 50 + 1 rows

```java
package com.example.feed.query;

import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import com.example.feed.dto.EventPreview;

public final class FeedReader {

    private static final int PAGE_SIZE = 50;
    private static final int QUERY_LIMIT = PAGE_SIZE + 1;

    private final CqlSession session;
    private final PreparedStatement firstPage;
    private final PreparedStatement followingPage;

    public FeedReader(CqlSession session) {
        this.session = session;

        this.firstPage = session.prepare(
            "SELECT occurred_at, event_id, event_type, summary " +
            "FROM learning.events_by_customer_day " +
            "WHERE customer_id = ? AND bucket_day = ? LIMIT 51"
        );

        this.followingPage = session.prepare(
            "SELECT occurred_at, event_id, event_type, summary " +
            "FROM learning.events_by_customer_day " +
            "WHERE customer_id = ? AND bucket_day = ? " +
            "AND (occurred_at, event_id) < (?, ?) LIMIT 51"
        );
    }

    public FeedPage read(
            UUID customerId, LocalDate day, FeedCursor cursor) {

        if (customerId == null || day == null) {
            throw new IllegalArgumentException(
                "customerId and bucketDay are required");
        }

        BoundStatement stmt;
        if (cursor == null) {
            stmt = firstPage.bind(customerId, day);
        } else {
            if (!customerId.equals(cursor.customerId())
                    || !day.equals(cursor.bucketDay())) {
                throw new IllegalArgumentException(
                    "Cursor does not belong to the partition being read");
            }

            stmt = followingPage.bind(
                customerId, day,
                cursor.lastOccurredAt(), cursor.lastEventId()
            );
        }

        // Driver page size is NOT the API page size.
        ResultSet result = session.execute(
            stmt.setPageSize(QUERY_LIMIT)
        );

        List<EventPreview> candidate = new ArrayList<>(QUERY_LIMIT);

        for (Row row : result) {
            candidate.add(new EventPreview(
                row.getInstant("occurred_at"),
                row.getUuid("event_id"),
                row.getString("event_type"),
                row.getString("summary")
            ));

            if (candidate.size() == QUERY_LIMIT) {
                break;
            }
        }

        boolean hasMore = candidate.size() > PAGE_SIZE;
        int visibleCount = Math.min(candidate.size(), PAGE_SIZE);

        List<EventPreview> items = List.copyOf(
            candidate.subList(0, visibleCount)
        );

        FeedCursor next = null;
        if (hasMore) {
            // Important: take the cursor from the LAST RETURNED row,
            // not from the 51st row read only as a lookahead.
            EventPreview last = items.get(items.size() - 1);
            next = new FeedCursor(
                customerId, day, last.occurredAt(), last.eventId()
            );
        }

        return new FeedPage(items, next);
    }
}
```

`EventPreview` is the DTO from Section 7. In production, wire this bean/service using constructor injection or register it via `@Bean`/`@Service`.

**Why read 51 and return 50?** If the query returns 51 rows, at least **one additional row exists** beyond the current page at query time. Reading only 50 rows leaves you unable to tell "1 more row remains" apart from "the partition ended cleanly at row 50". When 50 or fewer rows exist, `nextCursor` is `null`.

Caveats of this example:

- The contract fixes the API page size at `50`; `QUERY_LIMIT` must match CQL `LIMIT 51`. In real projects, if callers can vary page size, validate an allowed range and build statements safely—never concatenate raw HTTP input into CQL.
- This example performs keyset pagination within **a single partition** with no extra filters. To add filters or time windows, bind them in the cursor and verify combined CQL restrictions are valid.
- CQL `timestamp` stores millisecond precision, whereas Java `Instant` can hold nanoseconds. Building the cursor from the **read-back row** keeps values aligned with the database.
- UUID acts as a deterministic tie-breaker; event IDs do not need to be monotonically ordered by time.
- This example returns `nextCursor` as an internal Java object; public APIs must sign/encrypt it and enforce scope as described next.
- This is a synchronous API example. Under heavy traffic, evaluate the async/reactive driver and application-level backpressure.

## 10. Driver opaque paging state and Spring Data Slice

Keyset pagination with business keys is **not** the only pagination mechanism. The Cassandra Driver provides **paging state** to resume the same query, and Spring Data Cassandra provides `Slice`/`CassandraPageRequest`.

### 10.1. Driver paging state: resuming the same statement

```mermaid
sequenceDiagram
    participant Client as API client
    participant App as Application
    participant Driver as Java Driver
    participant DB as Cassandra

    Client->>App: GET /events?cursor=...
    App->>Driver: Same query + bind values + paging state
    Driver->>DB: Fetch next page
    DB-->>Driver: Rows + next paging state
    Driver-->>App: Page result
    App-->>Client: Items + opaque next token
```

Per Java Driver documentation, paging state:

- Is an **opaque value** managed by the driver/Cassandra; never decode or mutate its bytes.
- Must be applied to **the exact same statement**, query string, and bound parameters as the original execution.
- May depend on driver version, schema/query, and mutating data; never treat it as an eternal bookmark.
- Is unsafe if exposed for client modification; APIs must protect tokens, bind them to user/filters, and enforce expiration.
- When processing a page, consume every row in the current page before grabbing the next page's state; stopping mid-page and saving the "next page" state can skip unconsumed rows.

Driver docs show `result.getExecutionInfo().getPagingState()` and `setPagingState(...)`; check your exact Java Driver 4.x APIs and understand how reading the current page differs from auto-fetching iterators.

**Core difference:** driver paging state captures **a position in a query's result stream** via driver internals, whereas a keyset cursor captures **business key values** and issues a new query with clustering restrictions.

### 10.2. Spring Data Slice and CassandraPageRequest

Spring Data Cassandra supports forward paging via paging state, e.g.:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

Slice<EventEntity> first =
    repository.findAll(CassandraPageRequest.first(20));

if (first.hasNext()) {
    Slice<EventEntity> second =
        repository.findAll(first.nextPageable());
}
```

This illustrates the **paging API mechanics**, not a recommendation to run `findAll` across an entire production table. In real applications, write a **repository query scoped by partition key** and apply `CassandraPageRequest`/`Slice` where your Spring Data version supports that combination.

Cassandra does not support efficient random access to "page 1000" via offsets like many SQL databases. `CassandraPageRequest` carries state for **forward-only** movement; it does not jump straight to arbitrary pages without stepping through earlier pages.

### 10.3. When should you pick each approach?

| Criterion | Driver paging state / Spring Data Slice | Keyset cursor using business keys |
|---|---|---|
| Goal | Resume **the same query** where the driver left off. | Issue a fresh query starting **after a returned key**. |
| Cursor contents | Opaque driver/Cassandra token. | Partition + full clustering key, plus version/filters if needed. |
| Coupling to query | Strict: statement and bind values must stay identical. | Bound to query pattern, partition, and order; validate every call. |
| Debuggability | Should not interpret token internals. | Key fields are readable server-side once safely decoded. |
| Portability across driver/query changes | Not guaranteed; sensitive to changes. | Often more resilient if schema/keys/ordering stay fixed. |
| Inserts between requests | Does not create an immutable snapshot. | Does not create an immutable snapshot. |
| Long-lived resumption | Requires dedicated expiry/stability policies. | Often more convenient, yet still constrained by schema/filters/retention. |
| Best fit | Sequentially loading pages of a fixed query. | Chronological feeds ("read older items after the last one") with stable composite keys. |

Both approaches should pair with row limits, partition-level access control, and policies for rows removed by TTL or deletes.

## 11. Designing secure, well-specified cursor APIs

### 11.1. Fields to include

A logical cursor might contain:

```json
{
  "v": 1,
  "customerId": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
  "bucketDay": "2026-11-25",
  "lastOccurredAt": "2026-11-25T10:00:00.000Z",
  "lastEventId": "55555555-5555-5555-5555-555555555555",
  "sort": "occurred_at:desc,event_id:desc",
  "filterHash": "hash-of-normalized-query",
  "expiresAt": "2026-11-26T00:00:00Z"
}
```

This is an **explanatory logical structure**, not a recommendation to send plaintext JSON to clients. In a public API, serialize and **sign with managed-key HMAC** (or authenticated encryption), verifying signature, expiry, tenant/customer permissions, and filters before running any query.

Never treat `customerId` inside the token as **authorization**: every request must verify the caller has permission to read that customer. Tokens only record position and query context; they do not replace authentication/authorization.

### 11.2. Why are filter hashes and versions necessary?

If page 1 ran with `event_type = PURCHASE` (against a table or index designed for that filter) and page 2 switches filters, reusing `lastOccurredAt`/`eventId` can yield inconsistent results. Cursors must bind to **identical predicates and sort order**.

`v` inside the cursor lets the application manage format evolution over time. If you alter schema, clustering order, or how `bucketDay` is computed, reject or migrate old cursors rather than silently applying keys under a changed definition.

### 11.3. Never assume cursors guarantee a snapshot

A keyset cursor says "read keys smaller than the last returned key". If between two requests:

- A new row arrives with `occurred_at` **greater than** the cursor, it sits ahead of the already-read position and **will not appear in later pages** of the current pass.
- A new row arrives with a key **smaller than** the cursor, it may appear on a later page.
- Older rows deleted or expired via TTL can disappear.
- Mutating a **primary key** effectively creates a new row identity and can affect traversal.

This reflects continuously changing data, not a bug in `CassandraTemplate` or the driver. If a product needs a "frozen" dataset for audit reports, build a dedicated snapshot/materialized export or immutable data pipeline rather than adding a cursor alone.

## 12. Clustering ranges, keysets, and time bounds: do not combine arbitrarily

Two requirements look similar yet behave differently:

1. **Reading a fixed time window**: `occurred_at >= from AND occurred_at < to`.
2. **Resuming after the last row in a partition**: `(occurred_at, event_id) < (lastAt, lastId)`.

Inside a single CQL query, combining restrictions on the same clustering columns has strict syntax and version constraints; **never combine arbitrary comparison operators** expecting Cassandra to accept them.

Example you must not invent blindly:

```sql
-- Support/semantics must be verified on your Cassandra version;
-- DO NOT use as a default snippet for deployment:
SELECT * FROM learning.events_by_customer_day
WHERE customer_id = ?
  AND bucket_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
  AND (occurred_at, event_id) < (?, ?);
```

Deliberately designed alternatives:

- **Bucket feeds without extra time filters**: use the keyset tuple as practiced here, covering all events for the customer/day.
- **Small, bounded time windows**: query the range with `LIMIT`/driver paging state, keeping the statement and bind values fixed across pages.
- **Windowed feeds with custom keyset**: design and integration-test the exact CQL restrictions permitted by your cluster version; if unsupported, adjust the query pattern or bucketing.
- **Multi-bucket orchestration**: maintain a cursor per bucket; advance to the next bucket once exhausted while managing global ordering and request caps.

**Never default to reading an entire partition and filtering time ranges in Java** when partitions are large. That shifts cost to network/RAM and leaves hot-partition risks unsolved.

## 13. Timezones, timestamps, and business keys

### 13.1. Instant and millisecond precision

Java `Instant` can carry nanoseconds, whereas Cassandra `timestamp` normally stores **millisecond** precision. If an API builds a cursor from the original request timestamp rather than the stored row, the cursor precision can diverge from database values.

Example:

```java
import java.time.Instant;

Instant original =
    Instant.parse("2026-11-25T10:00:00.123456789Z");

Instant canonical =
    Instant.ofEpochMilli(original.toEpochMilli());
// canonical = 2026-11-25T10:00:00.123Z
```

Taking `lastOccurredAt` from `row.getInstant("occurred_at")` yields the value round-tripped through CQL `timestamp`, making it safer for cursors. If you change precision normalization logic, test `=`, `<`, and millisecond-colliding rows carefully.

### 13.2. Day buckets and ZoneId

CQL `date` represents a **calendar date** with no embedded timezone. `bucket_day` must be computed consistently from an `Instant` using a business-defined `ZoneId`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant eventTime =
    Instant.parse("2026-11-24T18:30:00Z");

LocalDate dayInVietnam =
    eventTime.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
             .toLocalDate();
// dayInVietnam = 2026-11-25
```

If writers compute `bucket_day` in UTC while readers use Vietnam local dates, queries hit **the wrong partition**. Putting a full timestamp in the cursor cannot fix that mismatch. Verify zone rules in the API contract, backfill jobs, and key-generation code.

### 13.3. Unique keys must have stable semantics

If a new event ID is minted on every retry of the same logical event, the system can write two distinct rows with identical content. Cursors only paginate **existing rows**; they do not perform deduplication.

Use a deterministic event ID / idempotency key per business event, and define explicit policies for inserts/updates, timeouts, and retries. Never assign cursor roles to mutable columns like `summary` or `event_type`.

## 14. Consistency, retries, and varying read scenarios

Even a valid keyset query executes on a distributed cluster. **RF**, **read/write consistency levels**, replica state, and concurrent writes can alter result sets between calls.

| Scenario | What to understand accurately |
|---|---|
| Single-node lab `RF=1` | Verifies queries and cursors, yet cannot simulate 2/3 quorums or replica failures in multi-node clusters. |
| Single-DC cluster `RF=3`, `LOCAL_QUORUM` read | Typically requires two local-DC replicas to respond; affects latency and availability. |
| A writer wrote at low CL | Some replicas may lack the new mutation yet; subsequent reads may see a different row set. |
| Write timed out, retried with new event ID | Risks creating duplicate rows; requires a stable idempotency key. |
| Clustering key changed after row was emitted | Effectively creates/moves row identity; can produce unexpected cursor behavior. |
| Deletes/TTLs during pagination | Rows vanish and tombstones raise read cost; no automatic snapshot. |
| Multi-DC reads | Local DC and CL must align with topology; never assume identical replica/quorum counts across deployments. |

**Never use CL as a fix for a broken cursor.** If a cursor omits `event_id` and skips colliding rows, raising CL from `LOCAL_ONE` to `LOCAL_QUORUM` will not supply the missing key component.

When strict zero-loss/zero-duplicate guarantees are needed for critical workflows like payments or auditing, define explicit consistency levels, immutable events, watermarks, checkpoints, idempotency, and reconciliation. A "load older items" UI feed and exactly-once stream processing are two separate problems.

## 15. Performance: keep partitions reasonable and queries bounded

### 15.1. Keysets avoid deep offsets but do not fix oversized partitions

Querying by `(customer_id,bucket_day)` and clustering ranges gives Cassandra directed access. Even so, a huge customer can create partitions with millions of events/day, causing:

- Rising read latency from multiple SSTables, tombstones, or data volume.
- Hot partitions when many clients read/write concurrently.
- Many pages leading to many round trips.
- Heap and GC pressure if the app collects everything into a `List`.

Mitigations:

1. Measure real cardinality and partition size; bucket by **hour** or use controlled sharding if daily buckets grow too large.
2. Keep `LIMIT` sensible (`PAGE_SIZE+1` for lookahead) and avoid `SELECT *` when unnecessary.
3. Use prepared statements to avoid repeated parsing/preparing and bind typed values.
4. Track p95/p99, timeouts, retries, tombstones, rows/page, and memory usage.
5. Rate-limit page count or crawl speed per user to protect cluster load.
6. For multi-partition APIs, cap concurrent partition queries and verify merge/dedup overhead.

### 15.2. Projections reduce data, yet they are not free

Selecting only `occurred_at`, `event_id`, `event_type`, and `summary` transfers fewer bytes than the full entity. Still, the server must read enough data to satisfy the query. In a partition packed with tombstones or large cells, a projection cannot turn a flawed schema into a cheap query.

Never drop key columns to shave off a few bytes and lose the ability to build accurate cursors. Balance **payload**, **correctness**, and **read cost**.

### 15.3. LIMIT, fetch page size, and API page size

| Setting | Where it applies | What NOT to misunderstand |
|---|---|---|
| `LIMIT 51` | CQL | Row ceiling for **one query**; not a cursor or page number. |
| `setPageSize(51)` | Java Driver | Fetch chunk hint; does not cap total query rows without `LIMIT`. |
| `PAGE_SIZE = 50` | API/service | Items returned to client; may read +1 to detect `hasMore`. |
| `CassandraPageRequest.first(20)` | Spring Data Cassandra | Starts state-based paging, unlike SQL offset/limit. |

If callers can adjust page size per request, enforce upper/lower bounds, validate cursor compatibility, and never concatenate raw request values into CQL.

## 16. Common errors and how to handle them

| Symptom | Possible cause | How to fix |
|---|---|---|
| Page 2 skips events sharing a timestamp | Cursor stores only `occurred_at`. | Store and compare the **full clustering tuple** `(occurred_at,event_id)`. |
| Page 2 repeats the last row of page 1 | Used `<=` instead of `<` for keyset position. | Use a **strict** predicate after the last returned key. |
| No rows found because query missed the day | Omitted part of partition key `bucket_day`. | Bind both `customer_id` and `bucket_day`. |
| CQL rejects tuple restriction | Wrong clustering column order, unsupported predicate combination, or version/DDL mismatch. | Check `PRIMARY KEY`, CQL docs, and integration-test on real Cassandra. |
| Results arrive in unexpected order | `DESC/ASC` clustering order mismatches cursor logic. | Check DDL and test ordering across colliding timestamps. |
| API returns 50 rows even at the end | Missing lookahead or flawed `hasMore` check. | Read 51, return 50, take cursor from the **last returned row** only when row 51 exists. |
| Rows missed between driver pages | Stopped mid-page and saved next paging state. | Consume the entire current page before saving state for the next page. |
| `paging state` fails after filter change | Token reused with different statement/bind values. | Bind token to filter/query version; never edit opaque tokens. |
| Customer A's cursor accepted for B | Missing partition/auth validation. | Bind customer, day, filters, and re-authorize every request. |
| Old cursors fail after deploy | Schema/order or cursor format changed. | Version cursors, enforce expiry, and reject/migrate incompatible tokens. |
| Missing rows near midnight | Writer/reader compute `bucket_day` in different timezones. | Unify business timezone; migrate data sitting in wrong partitions. |
| `ReadTimeout` even when returning 50 rows | Oversized partition, heavy tombstones, high CL, or slow replicas. | Measure query/cluster and adjust data model rather than only raising timeouts. |
| Duplicates/gaps under concurrent writes | Cursors do not freeze a snapshot; mutations interleave. | Define feed semantics, stable event IDs, and checkpoints if exact-once is needed. |
| `findAll(CassandraPageRequest...)` is slow | Unscoped query across partitions reading too much data. | Use a partition-scoped repository query or bounded keyset reader. |

### Short diagnostic checklist

1. Re-read `DESCRIBE TABLE learning.events_by_customer_day`; verify exact partition key and clustering order.
2. Run both first-page and next-page CQL in `cqlsh` with sample UUIDs/timestamps, confirming 10:00/44 and 10:00/33 are **neither duplicated nor skipped**.
3. Verify bound values, `?` placeholder ordering, and `UUID`/`LocalDate`/`Instant` types.
4. Confirm the cursor matches customer, day, sort, filters, and has not expired.
5. Check `LIMIT` and lookahead logic; avoid taking the cursor from row 51.
6. When CQL is valid yet slow, inspect RF/CL, node health, tombstones, partition size, and latency.
7. When results look off after concurrent writes, revisit consistency expectations instead of guessing cursor tweaks.

## 17. Practice exercises and test matrix

### 17.1. Exercise 1 — Range reads

Using the seeded data from Section 3, run CQL for `[09:00,11:00)`. Confirm:

- There are **4 rows**: three events at 10:00 and one at 09:00.
- Events at 11:00 and 08:00 are excluded.
- Order within the partition is 10:00/55, 10:00/44, 10:00/33, 09:00/22.
- Changing `< 11:00` to `<= 11:00` includes the 11:00 event.

### 17.2. Exercise 2 — Why timestamp-only cursors fail

Set API page size = 2. Fetch page 1 and use `occurred_at < lastAt` for page 2. Prove that events 10:00/44 and 10:00/33 are skipped.

Then switch to the tuple `(occurred_at,event_id) < (lastAt,lastId)` and verify:

| Page | Results | Cursor after page |
|---|---|---|
| 1 | 11:00/66, 10:00/55 | 10:00/55 |
| 2 | 10:00/44, 10:00/33 | 10:00/33 |
| 3 | 09:00/22, 08:00/11 | No page 4 |

This is the core test of the lesson. Pay special attention to events with **identical timestamps but different UUIDs**.

### 17.3. Exercise 3 — 50 + 1 lookahead

Insert more than 50 rows with distinct IDs into the same partition. Call `FeedReader.read(...)`:

1. With 51+ rows, response returns exactly 50 items and a non-null `nextCursor`.
2. Cursor must come from **item #50** delivered to the client, not item #51.
3. With fewer than 50 remaining rows, response returns all of them and `nextCursor = null`.
4. With exactly 50 remaining rows, response returns 50 and `nextCursor = null`; no false next page.
5. With an empty partition, response returns an empty list and `nextCursor = null`.

### 17.4. Exercise 4 — Projections with sufficient keys

Try replacing `SELECT occurred_at, event_id, event_type, summary` with `SELECT event_type, summary`. Explain why the API cannot build an accurate cursor without the keys. Restore the two clustering columns and compare transferred bytes against `SELECT *` if able to measure.

### 17.5. Exercise 5 — Paging state vs. business keys

Use `CassandraPageRequest.first(20)`/`Slice` on a **partition-scoped repository query** (verifying exact version APIs). Compare:

- Data stored inside opaque paging state vs. a business cursor.
- Requirements to keep query/bind values identical.
- Debuggability and expiry/versioning policies.
- Effect of inserting a new row between two requests.

### 17.6. Exercise 6 — Multiple buckets and mutating data

Seed the same customer with rows across two different days. Design an API that queries the newer day first and moves to the older day when the partition drains:

1. Cursor must record the **current bucket** and clustering tuple.
2. Advance buckets only when the current bucket is exhausted.
3. Cap how many buckets can be read in one request.
4. Merge order explicitly; never assume CQL `ORDER BY` spans multiple partitions.
5. Test TTLs/deletes and events inserted while the user loads more.

### 17.7. Boundary test matrix

| Case | Expectation |
|---|---|
| Two events in the same millisecond | Both appear exactly once across full pagination when dataset is static. |
| Page size 1 | Still never skips colliding-timestamp events. |
| Identical event ID in same timestamp/partition | Cannot be two distinct rows; primary-key collision upserts. |
| Cursor from another customer | Rejected before querying; authorization still checked. |
| Tampered `lastEventId` in cursor | Rejected by signature verification. |
| Cursor after schema/order change | Rejected / version-mismatched rather than using old comparisons. |
| `Instant` with nanoseconds | Normalized consistently with CQL `timestamp`, ideally from row readback. |
| Cursor pointing to TTL-expired/deleted row | Key-range query still continues; original row need not exist, though result is not a snapshot. |
| New row inserted ahead of cursor | May not appear in subsequent pages; document semantics clearly. |
| Partition with heavy tombstones | May slow down or time out; measure rather than blaming cursor logic. |
| Varying RF/CL | Affects read freshness/availability; does not change full clustering tuple requirement. |

## 18. Code review checklist

- [ ] Queries target the **partition key**, not arbitrary cluster-wide filtering.
- [ ] Clustering order and API ordering are explicitly documented in DDL and contract.
- [ ] Cursor carries **all clustering columns needed to fix position**, including tie-breakers.
- [ ] Next-page queries use **strict** comparisons so the last returned row is not repeated.
- [ ] For uniform `DESC/DESC` as shown, verified tuple `<` on colliding-timestamp fixtures.
- [ ] For mixed clustering order or added filters/time windows, wrote and tested valid CQL instead of combining restrictions arbitrarily.
- [ ] Projections do not drop sort keys needed for cursor creation.
- [ ] API page size, CQL `LIMIT`, and driver fetch page size are clearly distinguished.
- [ ] With `N+1` lookahead, cursor is derived from the last of the **N returned rows**.
- [ ] Never uses `OFFSET` to jump deep in Cassandra.
- [ ] Never treats paging state as an editable/eternal business token; keeps statement and bind values identical.
- [ ] Public API cursors are versioned, bound to partition/filter/sort, signature-verified, and expiring.
- [ ] Customer/tenant authorization is verified on **every request**, never trusted from token contents.
- [ ] Day-bucket `ZoneId` and millisecond timestamp precision stay consistent across writes and reads.
- [ ] Semantics for concurrent writes, deletes, and TTLs between pages are documented; never promises snapshots unless engineered.
- [ ] Bounds exist on partition size, bucket count, page size, timeouts, and concurrency.
- [ ] Integration tests on real Cassandra cover colliding timestamps, pages 1/2/3, empty/end-of-data, and concurrent writes.
- [ ] Evaluated RF, consistency levels, retries, latency, tombstones, and coordinator load.

## 19. References

- [Apache Cassandra — Data Manipulation: WHERE and tuple notation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html): valid predicates on partition/clustering keys and clustering tuple comparisons.
- [Apache Cassandra — Data Definition: Clustering order](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html): clustering columns, `ASC`/`DESC` ordering, and `ORDER BY` restrictions.
- [Spring Data Cassandra — Repository paging](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): `Slice`, `CassandraPageRequest`, and paging state.
- [Spring Data Cassandra — CassandraPageRequest API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/query/CassandraPageRequest.html): forward-only paging mechanics.
- [Apache Cassandra Java Driver — Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/): current page, paging state, and resuming the same statement.

**Conclusion:** Reading clustering ranges properly exploits data ordering **within a Cassandra partition**. When "resuming from the last row", a business cursor must carry **complete disambiguating and ordering keys**, not just a timestamp; projections must keep those keys even if the UI displays fewer fields. Choose between keyset cursors and driver paging state based on your API contract, then test thoroughly with colliding timestamps, mutating data, page sizes, RF/CL, and performance bounds.
