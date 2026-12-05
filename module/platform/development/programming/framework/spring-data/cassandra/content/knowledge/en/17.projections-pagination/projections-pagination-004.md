# Fetch Size and the Amount of Data Fetched in One Round Trip

When a **Spring Data Cassandra** method returns thousands of records, the Java driver does not necessarily load all of the data in a single network response. It can split the result into **multiple pages** and fetch them incrementally as the application iterates. This setting—often called **fetch size** in older documentation and tools, or **page size** in Apache Cassandra Java driver 4.x—governs **the target number of rows per fetch round trip**.

The most common misconception: **`pageSize(100)` does not mean the query returns only 100 rows.** If the query matches 50,000 rows and the application iterates to the end, the driver can still retrieve all 50,000 rows across multiple network round trips. To cap the total row count, restrict the **partition key**, **clustering columns**, use `LIMIT`, and/or stop iterating at the right time. To fetch only a single page for an HTTP API, use **`Slice` + `CassandraPageRequest`**, rather than materializing the full result set and slicing the list in Java.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_CASSANDRA** module, where applications work with entity mapping, repositories, `CassandraTemplate`, and CQL queries on a distributed Cassandra cluster. The examples target **Java driver 4.19** and **Spring Data Cassandra 4.5**, while also explaining how earlier versions' APIs behave.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what **fetch size/page size** controls during a client-Cassandra interaction.
2. Distinguish **`LIMIT`, page size, the row count of a `Slice`, total row count, and response byte size**.
3. Configure page size at the **Java driver configuration** level, per **`Statement`**, or via Spring Data Cassandra's **`QueryOptions`**.
4. Recognize why looping over a `ResultSet` or calling `all()` can fetch **multiple pages**, even when page size is small.
5. Paginate at the repository/`CassandraTemplate` layer using `CassandraPageRequest` and paging state.
6. Understand how **`AsyncResultSet.currentPage()`** differs from synchronous results.
7. Reduce transferred data using **projections** (selecting only required columns), `LIMIT`, and partition-scoped queries.
8. Choose a page size based on measured latency, network, row width, and heap usage—not a fixed "magic number".

## 2. Four commonly confused quantities

| Concept | Controls | Does NOT guarantee |
|---|---|---|
| **CQL `LIMIT 20`** | **Maximum** number of rows returned by one statement | Query reads only 1 partition; top 20 newest rows cluster-wide; only 1 network round trip |
| **Driver page size = 20** | Target row count in **one network result page** | Entire query returns only 20 rows; every page has exactly 20 rows |
| **`Slice<T>` size = 20** | Amount of data returned by one Spring Data API call, with continuation support | Total number of pages or total rows for the entire query |
| **Returned Java list** | Objects the application chooses to hold in RAM | That the driver/Cassandra read only that many rows; no prefetching occurred |

Another distinction: `pageSize(20)` counts **rows**, not **20 KiB or 20 MB of data**. If each row contains a huge `payload` column, a 20-row page can be far heavier than a 200-row page containing only three small columns.

### 2.1. Thought experiment

Suppose a valid query matches **350 rows** in a single partition.

- With `pageSize = 50`, intuitively the result splits into **about seven pages**. This is only an estimate; the server may return a different number of rows than the target.
- If Java iterates over the **entire** `ResultSet`, the application processes **350 rows**, not stopping at 50.
- If CQL includes `LIMIT 20`, the application receives **at most 20 rows** for that statement, even if page size is 50.
- If Spring Data returns a `Slice` of size 20, the caller receives part of the result and can request the **next slice** using paging state instead of counting everything.

**Conclusion:** page size controls how data is *transferred*, `LIMIT` and partition restrictions control the *query* scope, and the code consuming the results decides the total amount of data actually retrieved.

### 2.2. Pagination flow diagram

```mermaid
sequenceDiagram
    participant App as Java / Spring Data
    participant Driver as Cassandra Java driver
    participant Node as Cassandra node
    App->>Driver: SELECT by partition key (pageSize=3)
    Driver->>Node: Request first page
    Node-->>Driver: Rows 1..3 + paging state
    Driver-->>App: First page
    Note over App: Stop here if only 3 rows are needed
    App->>Driver: Continue iterating / next slice
    Driver->>Node: Next request + paging state
    Node-->>Driver: Rows 4..6 + paging state
    Driver-->>App: Next page
    App->>Driver: Continue while data remains
    Driver->>Node: Final request
    Node-->>Driver: Remaining rows; no more pages
```

This diagram illustrates logical steps. The driver may proactively prefetch the next page to improve throughput when synchronous code iterates through results; do not assume each Java `next()` call maps one-to-one to a single network request.

## 3. Setting up a sample table to observe

Use an event table keyed by **device and day**, since user queries already know those two values. `event_time` is ordered descending so recent events appear first.

### 3.1. CQL schema

```sql
-- Single-node lab; do not use this replication setting in production.
CREATE KEYSPACE IF NOT EXISTS sdc_paging_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_paging_lab.events_by_device_day (
    device_id uuid,
    event_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (device_id, event_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

- **Partition key**: `(device_id, event_day)`.
- **Clustering columns**: `event_time` then `event_id`; they determine ordering within the partition.
- **Regular columns**: `event_type`, `payload`.
- `event_day` is CQL `date`; `event_time` is CQL `timestamp`.

This design fits browsing events **for one device on one day**. It does not automatically optimize requests like "all events across the entire platform" or "filter events by type across all devices".

### 3.2. Seeding test data

```sql
INSERT INTO sdc_paging_lab.events_by_device_day
(device_id, event_day, event_time, event_id, event_type, payload)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T08:08:00Z',
    00000000-0000-0000-0000-000000000008,
    'OPEN', 'small payload 8'
);

INSERT INTO sdc_paging_lab.events_by_device_day
(device_id, event_day, event_time, event_id, event_type, payload)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T08:07:00Z',
    00000000-0000-0000-0000-000000000007,
    'CLOSE', 'small payload 7'
);

INSERT INTO sdc_paging_lab.events_by_device_day
(device_id, event_day, event_time, event_id, event_type, payload)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T08:06:00Z',
    00000000-0000-0000-0000-000000000006,
    'OPEN', 'small payload 6'
);

INSERT INTO sdc_paging_lab.events_by_device_day
(device_id, event_day, event_time, event_id, event_type, payload)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T08:05:00Z',
    00000000-0000-0000-0000-000000000005,
    'ALERT', 'small payload 5'
);

INSERT INTO sdc_paging_lab.events_by_device_day
(device_id, event_day, event_time, event_id, event_type, payload)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T08:04:00Z',
    00000000-0000-0000-0000-000000000004,
    'OPEN', 'small payload 4'
);

INSERT INTO sdc_paging_lab.events_by_device_day
(device_id, event_day, event_time, event_id, event_type, payload)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T08:03:00Z',
    00000000-0000-0000-0000-000000000003,
    'CLOSE', 'small payload 3'
);

INSERT INTO sdc_paging_lab.events_by_device_day
(device_id, event_day, event_time, event_id, event_type, payload)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T08:02:00Z',
    00000000-0000-0000-0000-000000000002,
    'OPEN', 'small payload 2'
);

INSERT INTO sdc_paging_lab.events_by_device_day
(device_id, event_day, event_time, event_id, event_type, payload)
VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25', '2026-11-25T08:01:00Z',
    00000000-0000-0000-0000-000000000001,
    'ALERT', 'small payload 1'
);
```

The dataset contains **eight rows in the same partition**. Another process could still insert or delete rows during exercises, so all row counts below assume no concurrent mutations.

### 3.3. Sample CQL targeting a valid partition

```sql
SELECT device_id, event_day, event_time, event_id, event_type, payload
FROM sdc_paging_lab.events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25';
```

The query returns **eight rows**, newest first. **Without `LIMIT`**: if the partition grows to 80,000 rows and the client iterates to the end, it can process 80,000 rows even if the page size is only 50 or 100.

Query fetching only the three newest events:

```sql
SELECT device_id, event_day, event_time, event_id, event_type
FROM sdc_paging_lab.events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
LIMIT 3;
```

Now **the total number of returned rows will not exceed three**. This is a CQL constraint, not equivalent to `pageSize(3)`.

## 4. Configuring page size in Java driver 4.x

### 4.1. Driver default configuration

Java driver 4.x uses the option:

```hocon
datastax-java-driver {
  basic.request.page-size = 5000
}
```

According to the Java driver 4.19 documentation, the **default value is 5,000 rows**. This is simply the driver's default, **not advice that every query should use 5,000**. An application with very wide rows or latency-sensitive requests may need a much smaller page size.

When using Spring Boot, where the HOCON file lives and how precedence works depend on the driver configuration loaded by Boot (for example `spring.cassandra.config` in supported versions). Inspect the runtime config of `CqlSession` rather than assuming editing any random `application.conf` affects every session.

### 4.2. Setting page size per Statement

In Java driver 4.x, `setPageSize(int)` sets the target row count per page for **that statement**:

```java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public class EventReader {

    private final CqlSession session;
    private final PreparedStatement findByDeviceAndDay;

    public EventReader(CqlSession session) {
        this.session = session;
        this.findByDeviceAndDay = session.prepare("""
            SELECT device_id, event_day, event_time, event_id,
                   event_type, payload
            FROM sdc_paging_lab.events_by_device_day
            WHERE device_id = ? AND event_day = ?
            """);
    }

    public ResultSet query(UUID deviceId, LocalDate day) {
        BoundStatement statement = findByDeviceAndDay.bind(deviceId, day)
            .setPageSize(3);

        return session.execute(statement);
    }
}
```

**Watch out for immutability:** Driver 4.x's `BoundStatement` is immutable; `setPageSize(3)` **returns a new statement**. Never call the setter and ignore its return value:

```java
BoundStatement statement = findByDeviceAndDay.bind(deviceId, day);

// Wrong: discards the new BoundStatement.
statement.setPageSize(3);
session.execute(statement);
```

Fix it with `statement = statement.setPageSize(3)` or chain calls as in the complete example above.

### 4.3. Page size is only a hint

Do not write logic assuming "if configured to 3, the first page is guaranteed to have 3 rows", because Cassandra may return **fewer or more** rows than the target in a single frame. Heavy tombstones, large rows/cells, resource limits, and server-side query execution can all affect actual page sizes.

Therefore:

- Page size is a **tuning hint**, not a contract for an exact row count.
- If an API must return at most N rows, enforce query/API limits at the appropriate layer.
- **Do not treat page size as a byte cap**; byte volume depends on column types, row width, and selected columns.
- Do not calculate exact network round trips simply by dividing `totalRows / pageSize`.

### 4.4. Does the name fetchSize still exist?

In Java driver 4.x, the standard API is:

```java
statement = statement.setPageSize(100);
```

`setFetchSize(int)`/`getFetchSize()` may still appear as **deprecated legacy aliases** to ease migration from driver 3.x. In new driver 4.x code, use `setPageSize`. In Spring Data Cassandra 4.5, `QueryOptions.builder().fetchSize(int)` is also **deprecated**; use `pageSize(int)` instead.

The key point is that **the meaning is unchanged**: the number of rows fetched per page/chunk, not `SELECT LIMIT`.

## 5. Synchronous results: for-each can fetch all pages

This is a common root cause of the bug "we set a low fetch size, yet the app still consumes lots of RAM and time".

### 5.1. Normal synchronous iteration

```java
ResultSet resultSet = eventReader.query(
    UUID.fromString("11111111-1111-1111-1111-111111111111"),
    LocalDate.of(2026, 11, 25)
);

int total = 0;
for (Row row : resultSet) {
    System.out.println(row.getString("event_type"));
    total++;
}
System.out.println("Processed: " + total);
```

With eight rows in the lab and `pageSize(3)`, the loop **iterates through all eight rows**. The driver automatically handles fetching subsequent pages as needed; the application does not call `fetchNextPage()` in the synchronous API.

According to the Java driver documentation, moving from one page to the next may be done by the driver in the background or as the iterator approaches the end of a page. So do not hardcode exact round-trip counts or assume no prefetching occurs.

### 5.2. all() can materialize the entire result set

```java
ResultSet resultSet = eventReader.query(deviceId, day);
List<Row> allRows = resultSet.all();
```

`ResultSet.all()` consumes **all remaining rows** and puts them into a `List<Row>`. If a query returns millions of rows, this call can cause heavy heap/GC pressure or an `OutOfMemoryError`.

In `CassandraTemplate` and repositories, APIs returning `List<T>` such as `select(Query, Entity.class)` or `findAll()` can also materialize large datasets. Network-layer paging by the driver **does not guarantee the final list is small**.

### 5.3. Processing only currently available rows without triggering the next fetch

`ResultSet.getAvailableWithoutFetching()` reports how many rows are ready to consume **without waiting for another page fetch**:

```java
ResultSet resultSet = eventReader.query(deviceId, day);

int ready = resultSet.getAvailableWithoutFetching();
for (int i = 0; i < ready; i++) {
    Row row = resultSet.one();
    if (row != null) {
        System.out.println(row.getString("event_type"));
    }
}
```

This illustrates the difference between **currently buffered rows** and **the full result set**. It is not a complete HTTP cursor API, nor does it guarantee how many network requests the driver may have already sent while prefetching.

If the product requirement is "one page, with the ability to continue in a later call", `CassandraPageRequest` or the driver's paging state mechanism is far better suited than slicing an iterator manually.

## 6. Asynchronous results: receiving one explicit page at a time

Java driver 4.x returns an **`AsyncResultSet`** from `session.executeAsync(...)`. Unlike synchronous `ResultSet`, `AsyncResultSet.currentPage()` exposes only **the rows in the current page**; to retrieve the next page, the application must call **`fetchNextPage()`**.

Illustrative code example:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public class AsyncEventReader {

    private final CqlSession session;

    public AsyncEventReader(CqlSession session) {
        this.session = session;
    }

    public CompletionStage<Void> readAll(BoundStatement statement) {
        return session.executeAsync(statement.setPageSize(3))
                .thenCompose(this::consumePages);
    }

    private CompletionStage<Void> consumePages(AsyncResultSet page) {
        for (Row row : page.currentPage()) {
            // In practice, only perform short, non-blocking work here.
            String type = row.getString("event_type");
            System.out.println(type);
        }

        if (!page.hasMorePages()) {
            return CompletableFuture.completedFuture(null);
        }

        return page.fetchNextPage().thenCompose(this::consumePages);
    }
}
```

Key observations:

- `currentPage()` does not automatically iterate across all pages.
- `hasMorePages()` indicates whether another page can be fetched.
- `fetchNextPage()` returns a `CompletionStage<AsyncResultSet>`, enabling chaining.
- This example still **intentionally reads everything** because it recurses until no pages remain; if you only want one page, stop before calling `fetchNextPage()`.
- Callbacks may execute on **driver I/O threads**: never run blocking JDBC calls, synchronous HTTP calls, thread sleeps, or heavy CPU work inside the callback. Offload heavy work to an appropriate executor and design backpressure.

If your system uses Reactor/Reactive Cassandra, check the request/backpressure behavior of the corresponding abstraction; do not assume a reactive stream always reads only the exact N rows requested by an HTTP client.

## 7. Spring Data Cassandra: pageSize in QueryOptions

`CassandraTemplate`/`CassandraOperations` allows configuring queries via `QueryOptions`.

### 7.1. Per-query configuration

Suppose the `DeviceEvent` entity class is properly mapped to `events_by_device_day`. You can construct a `Query` like this:

```java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class EventTemplateReader {

    private final CassandraTemplate template;

    public EventTemplateReader(CassandraTemplate template) {
        this.template = template;
    }

    public java.util.List<DeviceEvent> list(
        UUID deviceId, LocalDate day
    ) {
        QueryOptions options = QueryOptions.builder()
            .pageSize(3)
            .build();

        Query query = Query.query(
                Criteria.where("device_id").is(deviceId),
                Criteria.where("event_day").is(day)
            )
            .queryOptions(options);

        return template.select(query, DeviceEvent.class);
    }
}
```

**Core warning:** `.pageSize(3)` here only tunes **each chunk** received by the driver. `template.select(query, DeviceEvent.class)` returns `List<DeviceEvent>`, so it can **consume many pages to build the list**. If the partition has 20,000 rows, setting page size to 3 **does not limit the list to three entities**.

If you want at most three entities returned in total, use:

```java
Query limited = query.limit(3);
java.util.List<DeviceEvent> firstThree =
    template.select(limited, DeviceEvent.class);
```

Here `query` is the `Query` object built in the previous snippet, and `Query.limit(3)` returns a new `Query` (Spring Data Cassandra's immutable API). The generated CQL includes `LIMIT 3`. If you want a cursor-enabled slice, see Section 8.

### 7.2. fetchSize(int) is deprecated

With **Spring Data Cassandra 4.5**, the builder provides:

```java
QueryOptions options = QueryOptions.builder()
    .pageSize(100)
    .build();
```

`fetchSize(100)` still shows up in older articles, but it was marked **deprecated** starting in Spring Data Cassandra 3.0 and replaced by `pageSize(100)`.

When reading legacy code:

```java
// Legacy API; avoid in new code.
QueryOptions.builder().fetchSize(100).build();
```

Understand that this still configures the **target number of rows per page**.

### 7.3. Passing QueryOptions to repository methods

Spring Data Cassandra repository query methods support a special `QueryOptions` parameter. For example:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    @Query("""
        SELECT device_id, event_day, event_time, event_id,
               event_type, payload
        FROM events_by_device_day
        WHERE device_id = ?0 AND event_day = ?1
        """)
    List<DeviceEvent> findByDeviceAndDay(
        UUID deviceId, LocalDate day, QueryOptions options
    );
}
```

Calling it:

```java
QueryOptions options = QueryOptions.builder()
    .pageSize(50)
    .build();

List<DeviceEvent> events =
    repository.findByDeviceAndDay(deviceId, day, options);
```

**`QueryOptions` is a special parameter**, not a bind variable for marker `?2`. The method still binds only `deviceId` to `?0` and `day` to `?1`.

Because the return type is `List`, **50 is not a cap on the total row count**. If you need at most 50 rows returned, choose a query with `LIMIT 50` or a `Slice` API.

### 7.4. Query.pageRequest and QueryOptions can overlap

In Spring Data Cassandra 4.5, `Query.pageRequest(Pageable)` takes the **page size from `Pageable`** and writes it into query options for paging. If you call `.queryOptions(QueryOptions.builder().pageSize(200).build())` and then `.pageRequest(CassandraPageRequest.first(20))`, do not assume the page size remains 200.

**Practical rule:** use a single **primary source** for a query's page size. For `Slice`-based paging APIs, use `CassandraPageRequest.first(size)` and advance with `nextPageable()`; for long-running streaming driver queries, configure page size on the statement.

## 8. Paginating with Slice and CassandraPageRequest

`Slice<T>` lets an application fetch part of a result set and resume using **paging state**. It is the standard choice for "Load more" or "Next page" endpoints, because Cassandra **does not support arbitrary offset paging like `OFFSET 100000`**.

### 8.1. Entity and composite primary key

Suppose Java classes map `PRIMARY KEY ((device_id, event_day), event_time, event_id)`:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class DeviceEventKey implements Serializable {

    @PrimaryKeyColumn(
        name = "device_id", ordinal = 0, type = PrimaryKeyType.PARTITIONED
    )
    private UUID deviceId;

    @PrimaryKeyColumn(
        name = "event_day", ordinal = 1, type = PrimaryKeyType.PARTITIONED
    )
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "event_time", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING
    )
    private Instant eventTime;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING
    )
    private UUID eventId;

    public DeviceEventKey() {}

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }

    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate value) { eventDay = value; }

    public Instant getEventTime() { return eventTime; }
    public void setEventTime(Instant value) { eventTime = value; }

    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof DeviceEventKey key)) return false;
        return Objects.equals(deviceId, key.deviceId)
            && Objects.equals(eventDay, key.eventDay)
            && Objects.equals(eventTime, key.eventTime)
            && Objects.equals(eventId, key.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(deviceId, eventDay, eventTime, eventId);
    }
}
```

Entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class DeviceEvent {

    @PrimaryKey
    private DeviceEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public DeviceEvent() {}

    public DeviceEventKey getKey() { return key; }
    public void setKey(DeviceEventKey value) { key = value; }

    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }

    public String getPayload() { return payload; }
    public void setPayload(String value) { payload = value; }
}
```

These classes assume the application has configured `CqlSession` with keyspace `sdc_paging_lab`. If `@Table` names only the table while the session uses another keyspace, queries will not find the right schema.

### 8.2. Repository returning Slice instead of List

In the repository (replacing or alongside the method in Section 7.3):

```java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.cassandra.repository.Query;

@Query("""
    SELECT device_id, event_day, event_time, event_id,
           event_type, payload
    FROM events_by_device_day
    WHERE device_id = ?0 AND event_day = ?1
    """)
Slice<DeviceEvent> pageByDeviceAndDay(
    UUID deviceId, LocalDate day, Pageable pageable
);
```

With Cassandra, `Pageable` needs to support `CassandraPageRequest` and paging state. `CassandraPageRequest.first(3)` requests the first slice of size three:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

Slice<DeviceEvent> first = repository.pageByDeviceAndDay(
    deviceId, day, CassandraPageRequest.first(3)
);

for (DeviceEvent event : first.getContent()) {
    System.out.println(event.getEventType());
}

if (first.hasNext()) {
    Slice<DeviceEvent> second = repository.pageByDeviceAndDay(
        deviceId, day, first.nextPageable()
    );
}
```

Key points:

- `first.getContent()` contains only the entities in the **current slice**, not the entire table.
- `first.hasNext()` indicates whether a next slice can be fetched without counting total rows.
- `first.nextPageable()` carries the paging state needed to continue.
- Never use `PageRequest.of(4, 3)` to jump directly to page 5. Cassandra paging state is **forward-only**.
- Never reuse paging state from one `deviceId/day` for a different `deviceId/day`.

### 8.3. CassandraTemplate.slice also supports paging

If you prefer `CassandraTemplate` over a repository:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.domain.Slice;

Query base = Query.query(
    Criteria.where("device_id").is(deviceId),
    Criteria.where("event_day").is(day)
);

Slice<DeviceEvent> first = template.slice(
    base.pageRequest(CassandraPageRequest.first(3)),
    DeviceEvent.class
);

if (first.hasNext()) {
    Slice<DeviceEvent> next = template.slice(
        base.pageRequest(first.nextPageable()),
        DeviceEvent.class
    );
}
```

Spring Data Cassandra's `Query` is immutable across builder-like calls; `base` retains the same partition restrictions across pages. `pageRequest(...)` creates a new query carrying the page size and paging state.

In a real service, use either the repository **or** the template as appropriate; you do not need both for the same request.

### 8.4. Do not confuse Slice with Page

| Type | Includes total element count? | Implication |
|---|---|---|
| `List<T>` | No | Can hold the entire materialized result set |
| `Slice<T>` | Not required | Provides current chunk contents and `hasNext()` |
| `Page<T>` | Includes total element/page count | May require `COUNT(*)`, which is very expensive in Cassandra |

A "Load more" UI only needs to know **whether more data exists**. Demanding total page counts just to render "Page 1 of 12,345" usually forces expensive full-dataset counting or a separate statistics read model.

### 8.5. Nature of paging state

Cassandra uses an **opaque paging state** representing the continuation position of a query. The Java driver exposes it via `ResultSet.getExecutionInfo().getPagingState()` or `getSafePagingState()`; Spring Data wraps that concept inside `CassandraPageRequest`.

Follow these rules:

1. Only reuse state with **the exact same CQL, bind parameters, and query configuration**.
2. Never treat state as an offset, page index, or editable timestamp.
3. Never reuse state to piece together a "next page" against a different partition.
4. Do not expect an immutable snapshot when inserts or deletes occur between page fetches.
5. If exposing a cursor over HTTP, **encrypt/sign and integrity-check it**, binding it to the query, user/tenant, expiration, and page limits. Never trust a client-supplied paging state without authorization checks.

An API cursor like `nextCursor` is an **application-designed contract**, not a field Spring Data safely serializes out of the box.

## 9. Projection: fewer columns means fewer bytes

In the **Projections and Pagination** chapter, you should consider **rows per page** together with **columns and size per row**.

### 9.1. SELECT * vs. SELECTing required columns

Suppose an event history screen needs only `event_time` and `event_type`. Full query:

```sql
SELECT device_id, event_day, event_time, event_id, event_type, payload
FROM sdc_paging_lab.events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25';
```

Query selecting only display columns:

```sql
SELECT event_time, event_id, event_type
FROM sdc_paging_lab.events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25';
```

Both can return **the same number of rows** with the same page size. However, the second query does not send the `payload` column over the network, reducing bytes transferred, decoding cost, and materialization overhead. If `payload` is several KB per row, the savings can be substantial.

### 9.2. Never pass a partial entity blindly into save

If a repository returns `DeviceEvent` while `@Query` selects only a subset of columns, omitted properties may be `null` or uninitialized depending on the mapper/constructor. A partially loaded entity **must not be saved back arbitrarily with `save()`**, because writing it can affect unloaded columns.

For read-only display screens, use a **projection/DTO supported by your Spring Data Cassandra version**, or map manually via `CqlSession`. Example using the Java driver to read only needed columns:

```java
PreparedStatement summary = session.prepare("""
    SELECT event_time, event_id, event_type
    FROM sdc_paging_lab.events_by_device_day
    WHERE device_id = ? AND event_day = ?
    """);

BoundStatement statement = summary.bind(deviceId, day)
    .setPageSize(20);

for (Row row : session.execute(statement)) {
    Instant time = row.getInstant("event_time");
    UUID id = row.getUuid("event_id");
    String type = row.getString("event_type");
    // Build the display DTO only from the SELECTed columns.
}
```

The code above still iterates through all pages if the `for` loop runs to completion. If the UI needs only 20 rows, add `LIMIT 20` or stop after a single page using `Slice`/cursors.

### 9.3. When does changing column count affect performance?

| Case | How to handle |
|---|---|
| Narrow rows, few columns, many rows | Measure page size and round trips; projection may have minor impact |
| Wide rows with large `payload` | `SELECT` only needed columns; use projection/DTO |
| Large collections/blobs | Avoid `SELECT *` when UI needs only metadata |
| Partition with many tombstones | Shrinking page size does not remove tombstones; review TTL/deletes/data modeling |
| Full-table query | Projection can cut bytes/row, yet **does not eliminate a wide scan** |

Never optimize "bytes returned" by dropping **primary key** columns needed to build a full entity and then using that object for writes.

## 10. LIMIT, page size, batching, and backpressure are not interchangeable

### 10.1. Comparison table on the same schema

| CQL/API | Maximum results | Fetching behavior |
|---|---|---|
| `SELECT ... WHERE partition = ... LIMIT 20` | 20 rows | May paginate; CQL caps total rows |
| `SELECT ... WHERE partition = ...` + `setPageSize(20)` + full iteration | All matching rows | Multiple pages; can fetch everything |
| `SELECT ... WHERE partition = ...` + `setPageSize(20)` + process current page only | Rows available on the current page | Requires proper state/continuation handling |
| Repository `Slice` size 20 | Contents of one slice | Can fetch next via paging state |
| `CassandraTemplate.select(query.limit(20), ...)` | 20 entities | `LIMIT` caps total query rows |
| `SELECT * FROM table LIMIT 20` | 20 rows | May still touch multiple partitions; **does not mean 20 newest rows cluster-wide** |

### 10.2. Paging is not batch writing

In Cassandra, a **batch** refers to **writing multiple mutations** via `BEGIN BATCH ... APPLY BATCH` with its own semantics and costs. `Page size` refers to **reading results**. Do not tweak batch sizes when the actual issue is a `ResultSet` loading too many rows.

### 10.3. Paging does not replace backpressure

If an endpoint receives thousands of concurrent requests, and each fetches multiple pages, total cluster load can still be overwhelming even with a small page size. Beyond page size, manage:

- Concurrent request count and how long sessions/streams stay open.
- Per-row processing time and stopping conditions.
- Cursor expiration, page quotas, and max page size.
- Isolating bulk/batch export pipelines from interactive traffic.
- Cancellation when a client disconnects or a deadline expires.

An interactive endpoint serving 20 rows is completely different from a job processing 20 million rows, even if both use `pageSize = 20`.

## 11. Choosing page size based on measurements

No single page size fits every workload. **5,000** is a well-known historical default in the Java driver; measure against realistic data before raising or lowering it.

### 11.1. Trade-offs

| Page size | Benefits | Risks |
|---|---|---|
| **Small** (e.g., 20-50) | Lowers target rows per round trip; fits small UIs and wide rows | More round trips for long scans; network/latency overhead |
| **Medium** (e.g., 100-500) | Can balance network and memory | Must evaluate row size, load, and concurrency |
| **Large** (e.g., 1,000-5,000) | Fewer fetch round trips when scanning many narrow rows | Large pages, heap/network pressure, higher time-to-first-page |
| **Unpaged** | Consider only for strictly bounded, tiny datasets | Easy to trigger huge responses and resource exhaustion |

These ranges are **illustrative bands for testing**, not mandatory Cassandra thresholds.

### 11.2. Thinking in bytes

Rough estimate:

```text
Page memory/payload ~ rows in page * actual row size
```

For example, with an average row size of **2 KiB** and a target page size of **200**, raw data is around **400 KiB/page**. This is not an exact measurement: protocol framing, serialization, Java objects, heap overhead, compression, and server behavior can make actual usage differ considerably.

When picking a page size, inspect the **distribution of row widths** (p95/p99), not just the average. A handful of huge rows can dominate heap and latency spikes.

### 11.3. Metrics to monitor

- Latency of the **first page**, subsequent pages, and total business request (p50/p95/p99).
- Number of page fetches/round trips and bytes received from Cassandra.
- Per-row size and number of projected columns.
- JVM heap allocation, GC pauses, and memory pressure.
- Driver in-flight requests, connection pool utilization, and timeouts.
- Cassandra CPU, disk I/O, network, tombstone scans, and SSTable reads.
- Share of users who actually click "Load more" to pages 2, 3, etc.

A helpful experiment is comparing `pageSize=50`, `200`, and `1000` on production-like data while holding consistency level, CQL, projection, and concurrency constant so other variables do not skew results.

### 11.4. Do not patch a bad query with page size

These queries remain dangerous when they violate the access pattern:

```sql
-- Can scan widely when the table is very large:
SELECT * FROM sdc_paging_lab.events_by_device_day;

-- No access path by event_type in the defined schema:
SELECT * FROM sdc_paging_lab.events_by_device_day
WHERE event_type = 'ALERT';
```

Even with `pageSize(20)`, the first query is still a **full-table scan if the application iterates to the end**, while the second query can be rejected by Cassandra because `event_type` is a regular column without a suitable index.

First design tables around queries—complete partition key, valid clustering restrictions, appropriately sized buckets—then optimize the data transferred per page.

## 12. Avoiding common mistakes

| Symptom | Common cause | How to fix |
|---|---|---|
| Set `pageSize(20)` yet got a `List` of thousands | `select()`/`findAll()` keeps consuming pages | Use `LIMIT` or `Slice` instead of an unbounded `List` |
| `ResultSet.all()` causes memory spikes | Loads all remaining rows into a single list | Iterate page by page and process/release incrementally |
| Page has 17 rows despite page size 20 | Page size is a hint; fewer rows left or server ended page early | Never treat 20 as a guaranteed row count |
| 20 rows consume megabytes of memory | Wide rows, large blobs/collections/payloads | Use projections, drop unneeded columns, measure bytes |
| Throughput drops sharply at page size = 1 | Too many network round trips and framing overhead | Pick a moderate value and measure latency |
| Spring `fetchSize(...)` warns deprecated | Legacy API | Use `QueryOptions.builder().pageSize(...)` |
| Java driver `setFetchSize(...)` is deprecated | Migration alias from 3.x | Use `setPageSize(...)` and keep the returned object |
| No page 2 even though expected | Query `LIMIT` too small, little data, or no paging state left | Check query, row count, and `hasNext()` |
| `PageRequest.of(10, 20)` fails or is rejected | Cassandra does not support random-jump offsets | Use `CassandraPageRequest.first` and `nextPageable` |
| Page 2 returns wrong data or state error | Bind values or query shape changed between pages | Keep the query and matching paging state unchanged |
| Query on regular column only is rejected | Missing partition key or index | Design schema/read model to match the query |
| Async API runs heavy CPU work in callback | Driver I/O thread blocked | Offload to an executor and manage backpressure |
| Later page shows duplicates or shifted items | Concurrent writes/deletes; paging is not an immutable snapshot | Define consistency/cursor expectations; deduplicate if needed |
| Raising page size leaves latency high | Oversized partition, many tombstones, overloaded coordinator | Inspect schema, SSTables, compaction, and metrics |

### 12.1. Diagnostic checklist

1. Identify the **actual CQL** and how many partitions the query can touch.
2. Separate **`LIMIT`** (total rows) from **page size** (rows per fetch) in code and config.
3. Check whether the caller uses **`List`, `Slice`, `ResultSet`, or `AsyncResultSet`**.
4. Verify the code does not accidentally call `all()`, `forEach` to the end, or `findAll()`.
5. Measure **row width and column list**; compare `SELECT *` against a projection.
6. Inspect pages fetched, network latency, and memory; tune page size with benchmarks.
7. If using cursors, verify valid paging state, identical query, and access authorization.
8. Test with realistic data volumes; eight lab rows prove mechanics, not production performance.

## 13. Practice exercises

### Exercise 1 — Predict the row count

A table has 130 rows in one partition. There is no `LIMIT`. The code uses `setPageSize(25)` and runs `for (Row row : resultSet)` to the end.

**Question:** How many rows will the code process? Can we state with certainty that it takes exactly six round trips?

**Answer:** Assuming no concurrent data changes or errors, the code iterates **130 rows**. You cannot guarantee the exact round-trip count by division because page size is a hint, and the server/driver may prefetch or apply internal execution thresholds.

### Exercise 2 — Distinguishing LIMIT and page size

A query has `LIMIT 12`, and the statement has `pageSize(50)`. At most how many rows does the application receive from the query?

**Answer:** **12**. `LIMIT` caps total results, while `pageSize` only hints at the size of a single page.

### Exercise 3 — CqlTemplate/CassandraTemplate

```java
QueryOptions options = QueryOptions.builder().pageSize(10).build();
Query query = Query.query(
    Criteria.where("device_id").is(deviceId),
    Criteria.where("event_day").is(day)
).queryOptions(options);

List<DeviceEvent> events = template.select(query, DeviceEvent.class);
```

**Question:** If the partition contains 5,000 rows, is `events` guaranteed to have only 10 elements?

**Answer:** No. `template.select` materializes all rows matching the query; `pageSize(10)` does not cap total rows. To cap at 10, add `query.limit(10)` or use `Slice`.

### Exercise 4 — Per-statement configuration

Write a `PreparedStatement` querying by `device_id` and `event_day`. Bind `UUID` and `LocalDate`, then call `setPageSize(30)`. Explain why you must reassign or chain the result of `setPageSize` in Java driver 4.x.

### Exercise 5 — Repository Slice

Write a repository method returning `Slice<DeviceEvent>` with a `@Query` filtering on the composite partition key and accepting `Pageable`. Fetch the first page with `CassandraPageRequest.first(3)`, then fetch the next page via `first.nextPageable()` only when `first.hasNext()` is true.

**Explain:** Why must you never reuse device A's paging state for device B?

### Exercise 6 — Projection and row width

Two queries share page size **100**. Query A selects `event_time, event_type`; Query B also selects a large `payload`.

**Question:** Does having the same target row count mean the bytes received from the server are the same? Measure and explain the difference.

### Exercise 7 — No offset pagination

A UI asks to "jump straight to page 500" of device history. Cassandra does not provide efficient random-access offsets. Propose a **"Load more" API with a cursor** or a design based on clustering keys/time windows.

### Exercise 8 — Diagnosing OOM

An application configures `pageSize = 100` yet occasionally throws `OutOfMemoryError`. The code calls `repository.findAll()` and returns a JSON list.

**Task:** Point out two root causes: an overly broad query and full-result materialization; fix by querying a valid partition + adding limits/slicing and shrinking payloads with projections where appropriate.

### Exercise 9 — Comparing sync and async

Explain why synchronous `ResultSet` can automatically fetch subsequent pages during iteration, whereas `AsyncResultSet` requires calling `fetchNextPage()` to advance pages. State the risk of performing blocking I/O inside an async callback.

## 14. Self-check questions

1. **Does fetch size limit a query's total rows?** No. It primarily controls the target rows per fetch round trip.
2. **Which standard names does Java driver 4.19 documentation use?** `page size` and `Statement.setPageSize(...)`.
3. **What is Java driver 4.x's default `basic.request.page-size`?** Typically **5,000** per driver default configuration; it can be overridden.
4. **Does `pageSize(50)` guarantee a page contains exactly 50 rows?** No, the server treats it as a hint.
5. **When does `LIMIT 50` make sense?** When you want to cap the maximum total rows returned by the statement; a valid partition-scoped `WHERE` clause is still required.
6. **What happens with `ResultSet.all()`?** The driver consumes all remaining rows, potentially spanning multiple pages and building a large list.
7. **Does `AsyncResultSet.currentPage()` iterate through the entire query?** No; only the current page.
8. **Should you still use Spring Data `QueryOptions.builder().fetchSize(20)`?** No; that API is deprecated—use `pageSize(20)` instead.
9. **Does `CassandraTemplate.select(query)` + pageSize 20 limit results to 20 entities?** No; you need `LIMIT`/`Slice`.
10. **Does `Slice<T>` need `COUNT(*)` to know the total page count?** No. It reports whether a next page exists without counting total rows.
11. **Can you use `PageRequest.of(99, 20)` to jump to page 100?** Not with Cassandra paging state.
12. **What do projections reduce?** Returned columns/bytes, decoding work, and object allocation cost; they do not automatically reduce total partitions read.
13. **Does fetch size change the consistency level?** No. They are independent settings.
14. **Why must the query remain unchanged when using paging state?** The state encodes the continuation position of **the exact same query**, not a generic offset.
15. **If the UI only needs the first 20 results, what is the right approach?** Partition-scoped query with `LIMIT 20` or a 20-row `Slice`; never run a full scan and truncate in Java.

## 15. Summary

- **Fetch size/page size** governs *the desired size of a single fetch batch*, not *the total row count* of a query.
- **Java driver 4.x** uses `setPageSize(...)`; `setFetchSize(...)` methods are deprecated legacy aliases. Because `BoundStatement` is immutable, keep the returned object after setting it.
- **Synchronous `ResultSet`** automatically fetches subsequent pages while iterating; `all()` materializes everything remaining. **`AsyncResultSet`** separates each page explicitly via `currentPage()` and `fetchNextPage()`.
- **Spring Data Cassandra** supports `QueryOptions.builder().pageSize(...)`, `CassandraTemplate.slice(...)`, and repository `Slice<T>` paired with `CassandraPageRequest`.
- **`LIMIT`, projections, and `WHERE` with the full partition key** reduce total data read and transferred; paging state advances forward across fetches.
- Optimize **schema and access patterns** first, then tune page size using measured **row width, network, latency, concurrency, and heap**; never assume one config value is optimal for every workload.

## References

- [Apache Cassandra Java Driver 4.19 — Paging](https://apache.github.io/cassandra-java-driver/4.19.0/core/paging/): default page size, synchronous/async paging, paging state, offsets, and performance warnings.
- [Apache Cassandra Java Driver 4.19 — Statement API](https://apache.github.io/cassandra-java-driver/4.19.0/api/com/datastax/oss/driver/api/core/cql/Statement.html): `setPageSize`, `getPageSize`, and deprecated `setFetchSize`.
- [Apache Cassandra Java Driver 4.19 — Asynchronous Programming](https://apache.github.io/cassandra-java-driver/4.19.0/core/async/): `CompletionStage`, asynchronous callbacks, and I/O threads.
- [Spring Data Cassandra 4.5 — CassandraPageRequest API](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/query/CassandraPageRequest.html): paging state and forward-only navigation.
- [Spring Data Cassandra 4.5 — QueryOptions Builder API](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/cql/QueryOptions.QueryOptionsBuilder.html): `pageSize`, deprecated `fetchSize`, and query options.
- [Spring Data Cassandra 4.5 — Query API](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/query/Query.html): `queryOptions`, `limit`, `pageRequest`.
- [Spring Data Cassandra — Persisting Entities / CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): `select`, `slice`, and immutable query builder.
- [Spring Data Cassandra 4.5 — CassandraRepository API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/repository/CassandraRepository.html): `findAll(Pageable)` returning `Slice`.
- [Spring Data Cassandra 4.5 — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/repositories/query-methods.html): `Pageable`, `QueryOptions`, and result types.
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `WHERE`, `LIMIT`, and partition/clustering requirements.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): query-driven table design and partition sizing.
