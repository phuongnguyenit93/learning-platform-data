# Fetching the First Page and Continuing via nextPageable in Spring Data Cassandra

In **Spring Data Cassandra**, when an API needs to display "the 20 latest events" and let users click **Load more**, the application should not load the entire history into a `List` and slice it in memory. Apache Cassandra supports **paging state**: continuation metadata received by the driver from the current result to **resume** a compatible query at the next page. Spring Data provides `CassandraPageRequest.first(size)`, the `Slice<T>` result type, and especially **`slice.nextPageable()`** to continue that flow.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_CASSANDRA** module. It focuses on **fetching the first page and continuing via `nextPageable`**, tying together entity mapping, repositories, `CassandraTemplate`, CQL, projections (returning only needed properties), partition keys, clustering order, consistency, and performance in a distributed data model.

By the end of this lesson, you will be able to:

1. Distinguish `Slice<T>`, `Page<T>`, `List<T>`, `LIMIT`, page size, and paging state.
2. Write a repository accepting `Pageable`, calling `CassandraPageRequest.first(20)` and then `slice.nextPageable()` properly.
3. Use `Query.pageRequest(pageable)` with `CassandraOperations.slice(...)` when `CassandraTemplate` is needed.
4. Combine projections to shrink returned data while preserving key-based query paths.
5. Design safe cursor APIs and test common failure modes: using `OFFSET`, changing filters between pages, hot partitions, timeouts, and data changing during pagination.

## 1. Why doesn't Cassandra use OFFSET like traditional SQL?

In relational databases, you often see:

~~~sql
-- Relational SQL example, NOT valid CQL for Cassandra pagination.
SELECT * FROM events
ORDER BY occurred_at DESC
LIMIT 20 OFFSET 2000;
~~~

Cassandra **does not provide a general-purpose `OFFSET`** to jump straight to page 101 this way. Data is distributed by **partition key**; within a partition, rows are ordered by **clustering columns**. To continue reading a query, the driver receives a **paging state** (progress token) and supplies it when executing the next fetch.

~~~text
Fixed CQL + fixed bind values
                 |
                 v
            First page
          20 rows + state A
                 |
       nextPageable() carries
         continuation info
                 |
                 v
           Second page
          20 rows + state B
                 |
           nextPageable()
                 |
                 v
         ... until exhausted
~~~

This is a **one-way forward traversal** through the query's result stream. To reach "page 101" from scratch, you normally step through preceding pages or build a business-designed index/cursor mechanism. You cannot simply write `PageRequest.of(100, 20)` and expect Cassandra to jump directly to offset 2000.

> **Key point:** Paging state is neither a sort order nor a business key. It solely describes **the continuation position** of a CQL query within a specific context.

## 2. Designing the table around the read path before paginating

Suppose a device-monitoring API needs:

~~~text
GET /tenants/{tenantId}/devices/{deviceId}/events
    ?day=2026-11-25
    &pageSize=20

Display the 20 most recent events in the day,
then continue page by page if more data remains.
~~~

Table serving this read path:

~~~sql
CREATE TABLE events_by_device_day (
    tenant_id uuid,
    device_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    description text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

| Column | Role | Impact on pagination |
|---|---|---|
| `tenant_id` | Partition key component | Keeps tenants isolated |
| `device_id` | Partition key component | Identifies the target device |
| `event_day` | Partition key component | Buckets history by day |
| `occurred_at` | Clustering DESC | Newer events appear first |
| `event_id` | Clustering ASC | Tie-breaker when two events share a timestamp |
| `event_type`, `description` | Regular columns | For display; cannot be used for arbitrary sorting |

Standard query:

~~~sql
SELECT tenant_id, device_id, event_day,
       occurred_at, event_id, event_type, description
FROM events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?;
~~~

The three bind markers supply the **complete composite partition key**. They remain identical across **every page**. Data is read in the clustering order declared in the schema; do not append `ORDER BY description`, because Cassandra does not support sorting on regular columns like that.

If one device generates too many events per day, daily partitions can grow oversized or hot. In that case, consider hourly buckets or sharding while weighing the cost of reading multiple partitions. **Lowering page size does not fix a hot partition.**

## 3. Three result types: List, Slice, Page

| Return type | Knows current page row count? | Knows if a next page exists? | Knows total pages / total rows? | Fit for Cassandra |
|---|---|---|---|---|
| `List<T>` | Yes, already loaded a list | Carries no cursor metadata by default | No | Small, explicitly bounded result sets |
| `Slice<T>` | Yes | **Yes, via `hasNext()`** | No | **Very well suited** for forward-only reading |
| `Page<T>` | Yes | Yes | Typically requires total count metadata | Avoid by default since full counts can be very costly |

`Slice<T>` is enough for a **Load more** UI: the API only needs the current page's contents and **whether more data can be fetched**. It does not need to know that there are exactly 6,314 pages in the table.

**Warning about COUNT:** counting rows in a Cassandra query is not a free `COUNT(*)` like in some relational setups. If the product needs to show a total event count, evaluate a dedicated statistics/aggregation model tailored to your accuracy and consistency needs rather than scanning large tables every time a user opens the list.

### 3.1. LIMIT differs from page size

~~~sql
-- Caps total query results at 20 rows.
SELECT * FROM events_by_device_day
WHERE tenant_id = ? AND device_id = ? AND event_day = ?
LIMIT 20;
~~~

`LIMIT 20` enforces a **total row cap** on the query result. By contrast, `CassandraPageRequest.first(20)` tells the application **to fetch one page of up to 20 rows** while retaining the ability to continue to subsequent pages. Do not assume that `LIMIT 20` plus page size 20 gives you pages 2 and 3 of *the entire history*; if the goal is traversing all data, normally **do not hardcode `LIMIT 20`** in the CQL statement.

Also distinguish it from `BoundStatement.setPageSize(20)` in the Java Driver: that value tunes the row count **per fetch round trip**, without necessarily capping how many rows the driver returns if the application keeps iterating through `ResultSet`.

## 4. Entity mapping and composite primary key

To use a repository, map the CQL table to a Java entity. First, the key class:

~~~java
package example.telemetry;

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

    private static final long serialVersionUID = 1L;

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

    public DeviceEventKey() {
    }

    public DeviceEventKey(
            UUID tenantId, UUID deviceId, LocalDate eventDay,
            Instant occurredAt, UUID eventId) {
        this.tenantId = tenantId;
        this.deviceId = deviceId;
        this.eventDay = eventDay;
        this.occurredAt = occurredAt;
        this.eventId = eventId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }
    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate value) { eventDay = value; }
    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant value) { occurredAt = value; }
    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object candidate) {
        if (this == candidate) return true;
        if (!(candidate instanceof DeviceEventKey)) return false;
        DeviceEventKey other = (DeviceEventKey) candidate;
        return Objects.equals(tenantId, other.tenantId)
                && Objects.equals(deviceId, other.deviceId)
                && Objects.equals(eventDay, other.eventDay)
                && Objects.equals(occurredAt, other.occurredAt)
                && Objects.equals(eventId, other.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
                tenantId, deviceId, eventDay, occurredAt, eventId);
    }
}
~~~

Entity:

~~~java
package example.telemetry;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class DeviceEvent {

    @PrimaryKey
    private DeviceEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("description")
    private String description;

    public DeviceEvent() {
    }

    public DeviceEvent(
            DeviceEventKey key, String eventType, String description) {
        this.key = key;
        this.eventType = eventType;
        this.description = description;
    }

    public DeviceEventKey getKey() { return key; }
    public void setKey(DeviceEventKey value) { key = value; }
    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }
    public String getDescription() { return description; }
    public void setDescription(String value) { description = value; }
}
~~~

**`ordinal` ordering:** partition key components take ordinals 0, 1, 2; the two clustering columns take ordinals 3 and 4. These represent positions across the **entire key**. `PrimaryKeyType` is imported from `core.cql`, while `@PrimaryKeyColumn` resides in `core.mapping`.

`Instant` <-> CQL `timestamp` has millisecond precision, so when constructing `occurredAt`, normalize or validate timestamps per your business contract. If the same event is retried, keep the exact same `eventId` and `occurredAt` so duplicate rows are not created.

`@Table` only describes mapping. Before running the examples, the keyspace and table must exist; production should manage schema via CQL migrations rather than relying on `schema-action` to auto-create or alter primary keys.

## 5. Repository: fetching the first page with CassandraPageRequest.first

An explicit repository uses `@Query` to lock in the three partition key components:

~~~java
package example.telemetry;

import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    @Query("SELECT * FROM events_by_device_day " +
           "WHERE tenant_id = ?0 AND device_id = ?1 AND event_day = ?2")
    Slice<DeviceEvent> findInDay(
            UUID tenantId, UUID deviceId,
            LocalDate eventDay, Pageable pageable);
}
~~~

In a service with `DeviceEventRepository repository` injected:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

public Slice<DeviceEvent> firstPage(
        UUID tenantId, UUID deviceId, LocalDate day) {

    return repository.findInDay(
            tenantId, deviceId, day,
            CassandraPageRequest.first(20));
}
~~~

`CassandraPageRequest.first(20)` **initiates the first read** with page size 20. In Cassandra, this differs from `PageRequest.of(0, 20)` in a traditional SQL example: the Cassandra-specific class supports attaching paging state for subsequent pages.

`Slice<DeviceEvent>` provides:

- `slice.getContent()`: entities in the current page.
- `slice.getNumberOfElements()`: actual element count in that page.
- `slice.hasContent()`: whether any elements exist.
- `slice.hasNext()`: whether Spring Data has continuation info to fetch further.
- `slice.nextPageable()`: a `Pageable` containing the state needed to **request the next page**.

The `Slice` contents are mapped from CQL via entity mapping; it does **not** decide which tenant a user is authorized to read. The API layer must validate `tenantId` from the authenticated context and verify `deviceId` access before calling the repository.

## 6. Next page: using slice.nextPageable() properly

Once you have the first page, continue via `nextPageable()` on **the exact slice you received**:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.cassandra.core.query.CassandraPageRequest;

Slice<DeviceEvent> first = repository.findInDay(
        tenantId, deviceId, day, CassandraPageRequest.first(20));

// Use first.getContent() to return the first page to the API.
List<DeviceEvent> firstRows = first.getContent();

if (first.hasNext()) {
    Pageable continuation = first.nextPageable();

    Slice<DeviceEvent> second = repository.findInDay(
            tenantId, deviceId, day, continuation);

    // second.getContent(): data for the next page.
}
~~~

Pay attention to **three non-negotiable details**:

1. **Keep the query and bind values identical**: `tenantId`, `deviceId`, and `day` must match the previous page. A cursor from device A must never be used for device B.
2. **Use `first.nextPageable()`, never recreate `CassandraPageRequest.first(20)`**. Recreating `first(...)` restarts from the beginning, causing the application to repeat page 1.
3. **Check `hasNext()` first**. When no pages remain, do not send `nextPageable()` as a new request; across Spring Data versions, "no next page" may be represented by an unpaged or non-continuable `Pageable`.

### 6.1. Fetching up to three pages to illustrate the loop

~~~java
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Pageable;
import org.springframework.data.cassandra.core.query.CassandraPageRequest;

List<DeviceEvent> collected = new ArrayList<>();
Pageable request = CassandraPageRequest.first(20);

for (int pageIndex = 0; pageIndex < 3; pageIndex++) {
    Slice<DeviceEvent> slice =
            repository.findInDay(tenantId, deviceId, day, request);

    collected.addAll(slice.getContent());

    if (!slice.hasNext()) {
        break;
    }

    request = slice.nextPageable();
}
~~~

This snippet enforces a **three-page limit** to prevent unbounded loading. In normal APIs, do not concatenate all pages into an unbounded response: return a single page plus a cursor for the next call. `CassandraPageRequest` starts the sequence, and subsequent pages use `nextPageable()`.

### 6.2. When the first page is empty

If no records exist for `tenantId/deviceId/day`, `getContent()` is an empty list and `hasNext()` is normally `false`. This is not a CQL error. Distinguish:

- **No data:** return an empty page with no next cursor.
- **Unauthorized:** return an authorization error per API contract.
- **Missing table/keyspace or broken connection:** diagnose schema/session; never treat as an "empty list".
- **Timeout:** the request outcome is indeterminate; decide on retries based on idempotency and SLA.

## 7. Paging with CassandraTemplate when Query/Criteria is needed

Beyond repositories, Spring Data Cassandra provides `CassandraOperations.slice(Query, Class<T>)`. This API fits when a service builds predicates dynamically from validated inputs.

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public class DeviceEventQueryService {
    private final CassandraOperations operations;

    public DeviceEventQueryService(CassandraOperations operations) {
        this.operations = operations;
    }

    public Slice<DeviceEvent> readPage(
            UUID tenantId, UUID deviceId, LocalDate day,
            Pageable pageable) {

        Query base = Query.query(
                Criteria.where("tenant_id").is(tenantId))
                .and(Criteria.where("device_id").is(deviceId))
                .and(Criteria.where("event_day").is(day));

        Query paged = base.pageRequest(pageable);
        return operations.slice(paged, DeviceEvent.class);
    }
}
~~~

First page and next page:

~~~java
Slice<DeviceEvent> first = service.readPage(
        tenantId, deviceId, day,
        CassandraPageRequest.first(20));

if (first.hasNext()) {
    Slice<DeviceEvent> second = service.readPage(
            tenantId, deviceId, day, first.nextPageable());
}
~~~

**Easy-to-miss API detail:** in modern Spring Data Cassandra versions, `Query.pageRequest(pageable)` **returns a new `Query` instance**. You must capture the returned object:

~~~java
// Right: capture the Query with the page request attached.
Query paged = base.pageRequest(pageable);

// Wrong in intent: discards the returned value.
base.pageRequest(pageable);
return operations.slice(base, DeviceEvent.class);
~~~

If you need a time-range predicate on `occurred_at`, add it only when **the full partition key is already present** and in accordance with the table's clustering rules. Changing filters between pages means **a different query**—never reuse an old cursor.

`CassandraOperations.slice(Statement<?>, Entity.class)` also exists when the application builds driver statements directly. When using `BoundStatement`, ensure `pageSize` and paging state are configured properly, and do not confuse `select(...)` returning `List` with `slice(...)` returning `Slice`.

## 8. Combining projections with pagination

**Projection** means returning **a subset of properties** instead of a large full entity. For instance, an event list screen needs only the timestamp, event type, and ID; the long description is fetched only when the user opens the detail view.

Spring Data supports **interface-based projections**:

~~~java
package example.telemetry;

public interface DeviceEventPreview {

    DeviceEventKey getKey();

    String getEventType();
}
~~~

This projection exposes `key` and `eventType`, both existing properties on `DeviceEvent`. It is a **closed projection** when all accessors match mapped entity properties; Spring Data can optimize which fields are read, though the exact CQL optimization level must be verified against your framework version.

In the same repository, you can declare another method:

~~~java
@Query("SELECT tenant_id, device_id, event_day, " +
       "occurred_at, event_id, event_type " +
       "FROM events_by_device_day " +
       "WHERE tenant_id = ?0 AND device_id = ?1 AND event_day = ?2")
Slice<DeviceEventPreview> findPreviewsInDay(
        UUID tenantId, UUID deviceId,
        LocalDate day, Pageable pageable);
~~~

This snippet belongs **inside `DeviceEventRepository`**. The CQL intentionally selects all five key columns to populate `DeviceEventKey`, plus `event_type`; it omits `description` for the list screen. Nested projection mapping details can differ across Spring Data versions; write an **integration test** verifying `getKey()` and `getEventType()` values before deploying to production.

The continuation flow **remains unchanged**:

~~~java
Slice<DeviceEventPreview> first =
        repository.findPreviewsInDay(
                tenantId, deviceId, day,
                CassandraPageRequest.first(20));

if (first.hasNext()) {
    Slice<DeviceEventPreview> second =
            repository.findPreviewsInDay(
                    tenantId, deviceId, day,
                    first.nextPageable());
}
~~~

Projections **do not automatically reduce the number of partitions queried**: they only restrict mapped/transferred fields where the framework and query support it. The query still requires the full partition key. If you want all events with `event_type = 'ERROR'` across many devices, merely adding `getEventType()` does not create a read path by `event_type`; you need a dedicated access table or an appropriate index.

### 8.1. Closed projections, open projections, and DTOs

| Return style | Description | Considerations |
|---|---|---|
| Closed interface projection | Getters match entity properties | Can optimize fields read |
| Open projection using SpEL | Getters compute from `target` | May need to materialize the full entity; weaker optimization |
| DTO/record projection | Type holds exact API-needed fields | Constructor and parameter names must satisfy mapping rules |
| Full entity | Complete `DeviceEvent` | Simple, yet may read unnecessary payloads |

**Never use projections as a substitute for Cassandra data modeling.** They trim row width and tighten API contracts, yet they do not fix queries missing a partition key, add paging state on their own, or provide global ordering across partitions.

## 9. When do we stop? hasNext and nextPageable

`Slice.hasNext()` is the signal Spring Data provides to indicate whether a subsequent slice can be requested. Rely on that metadata instead of guessing from `getNumberOfElements() == pageSize`.

Examples:

| Scenario | `getNumberOfElements()` | How to handle |
|---|---:|---|
| Partition has 0 rows | 0 | Return empty content; do not fetch further when `hasNext=false` |
| First page of 47 rows, page size 20 | Typically 20 | If `hasNext=true`, use `nextPageable` |
| Second page of 47 rows | Typically 20 | If `hasNext=true`, issue new cursor |
| Last page of 47 rows | Typically 7 | Do not emit a next cursor when `hasNext=false` |
| Total rows is an exact multiple of page size | May be 20 | **Do not infer** from row count alone; check `hasNext` |

The 47-row, page-size-20 example only illustrates the flow; data can change between calls. Never assume every page will contain exactly 20 rows across all queries/configurations when filters, limits, TTLs, or concurrent changes apply.

### 9.1. Avoiding unbounded loops

A batch job may want to iterate through all pages, yet must still bound resources:

~~~java
Pageable request = CassandraPageRequest.first(100);
int fetchedPages = 0;
int maxPages = 50;

while (fetchedPages < maxPages) {
    Slice<DeviceEvent> slice =
            repository.findInDay(tenantId, deviceId, day, request);

    processPage(slice.getContent());
    fetchedPages++;

    if (!slice.hasNext()) {
        break;
    }

    request = slice.nextPageable();
}
~~~

`processPage(...)` is a batch task method you implement (e.g., writing to another store). Batch jobs need checkpointing, idempotent retries, memory bounds, and error handling. Never assume a paging state can be stored indefinitely or reused after schema/query changes.

## 10. Designing an HTTP API with cursors

`nextPageable()` is an **in-app Java object**, not JSON meant to be serialized raw to browsers. An API might look like:

~~~json
{
  "items": [
    {
      "eventId": "9d71c42f-2e41-4f04-a0b7-768a2bb7fa11",
      "occurredAt": "2026-11-25T09:10:00Z",
      "eventType": "SCAN"
    }
  ],
  "nextCursor": "opaque-signed-token",
  "hasNext": true
}
~~~

Here `nextCursor` is an **illustrative placeholder**, not a real token format. On the next request:

~~~text
GET /tenants/{tenantId}/devices/{deviceId}/events
    ?day=2026-11-25
    &pageSize=20
    &cursor=<opaque-next-cursor>
~~~

The service decodes and **verifies** the cursor, then builds a valid continuation `Pageable` for Spring Data Cassandra (or calls the driver's paging API directly). Spring Data versions provide `CassandraPageRequest.getPagingState()` and `CassandraPageRequest.of(Pageable, ByteBuffer)`; these are Java-layer APIs for carrying paging state, **not an out-of-the-box HTTP wire format**.

### 10.1. Cursor tokens must be bound to the query

Minimum logical fields to bind to a cursor:

| Logical field | Reason |
|---|---|
| Cursor version | Allows recognizing token structure across upgrades |
| Tenant identity/authorization | Prevents Tenant A's token from reading Tenant B |
| Query path / query fingerprint | Prevents reusing state with a different CQL query |
| `deviceId`, `eventDay`, and filters | Ensures bound values have not changed |
| Page size and sort policy | Prevents applying a cursor to different limits/orders |
| Raw opaque paging state | Data used by the Cassandra Driver to continue |
| Expiration time | Limits cursor lifetime and replayability |

For stateless tokens, apply an **authentication signature** against tampering; encrypt if token payload confidentiality is needed. Protect cookies/headers, redact tokens from logs, cap input token length, and verify authorization **on every request**, not only the first page. If choosing stateful cursors, store paging state server-side and issue the client a random ID bound to user, query, and expiry.

**Never invent your own paging state format.** It is opaque protocol/driver state. Do not alter its bytes, slice Base64 strings unchecked, or interpret token contents as a timestamp-based row position.

### 10.2. Never assume cursors live forever

Schema changes, prepared statement updates, cluster upgrades, or driver changes can invalidate older cursors. An API should:

- Enforce a **reasonable TTL** on cursors.
- Return a clear client error when a token is invalid, expired, or mismatched with filters.
- Provide a clean path to **restart from page one** when a cursor is unusable.
- When durable resumption across deployments or schema changes is required, design **business checkpoints** using keys and sort policies instead of relying solely on driver paging state.

## 11. Data changing during pagination: not a snapshot

Paging state preserves read progress, yet **it does not guarantee an immutable snapshot of all data** across multiple HTTP requests. While a user views page 1, another writer might:

- Insert a new event whose `occurred_at` sorts ahead of already-read events.
- Insert a late-arriving event whose timestamp lands between two pages.
- Delete rows or let TTL expire, leaving tombstones.
- Update data in a projected table being read.

Depending on the mutation and cursor position, subsequent pages may no longer match a point-in-time snapshot of page 1. Never promise **exactly-once** semantics or an unchanging row count solely from `Slice.nextPageable()`.

### 11.1. When higher stability is needed

Consider pinning an **upper bound** on the clustering key when starting history traversal—for example `occurred_at < fixedCutoff`—keeping `fixedCutoff` identical across all pages. However:

- An upper bound **does not lock data**: late writes with timestamps prior to the cutoff can still appear.
- When multiple events share a timestamp, `event_id` is the tie-breaker clustering column; define a clear ordering contract.
- If strict reconciliation is required, use a data pipeline with checkpoints, event IDs, and business-layer deduplication.

For typical "Load more" feeds, seeing updates as of read time may be acceptable. For financial exports or formal reports, explicitly define the **business consistency level** and how a stable dataset is produced.

## 12. Sorting, filtering, consistency, and multiple partitions

### 12.1. Do not change sort order between pages

Spring Data has a `CassandraPageRequest.first(size, Sort)` overload, yet Cassandra **does not support arbitrary sorting** on regular columns. In our sample table, clustering order is already `occurred_at DESC, event_id ASC`. Never pass `Sort.by("eventType")` expecting the framework to sort all events by type.

If an API needs a new high-performance sort order, consider a **dedicated read table** with matching clustering and a workload-tailored partition key. Whenever sort policy changes, paging state from the old query is invalidated.

### 12.2. Do not change filters between pages

Page 1:

~~~sql
SELECT * FROM events_by_device_day
WHERE tenant_id=? AND device_id=? AND event_day=?;
~~~

Page 2 adding `event_type = 'ERROR'` is a **different query**, not to mention `event_type` is not part of the primary key and may be rejected by Cassandra without a suitable index. Start a fresh pagination session, and if filtering by type is frequent, design an access table such as `events_by_device_type_day` keyed by type and day.

### 12.3. Consistency levels do not fix cursor errors

`LOCAL_ONE` and `LOCAL_QUORUM` specify replica response requirements according to keyspace replication. They do **not** turn paging state into a snapshot, make a `WHERE` clause missing a partition key valid, or make denormalized table updates atomic.

Consistency, request timeouts, retries, and driver execution profiles must match the query's SLA. If timeouts occur after page 1, do not raise timeouts indefinitely or retry blindly with an arbitrary paging state. Distinguish:

1. Transport/cluster errors and replica availability.
2. Oversized queries, hot partitions, or tombstone scans.
3. Paging state mismatching the query or bound values.
4. Data or schema changes between executions.

### 12.4. When a screen needs data across multiple days

Because `event_day` is part of the partition key, `day=2026-11-25` and `day=2026-11-24` are **two distinct partitions**. A `slice.nextPageable()` from the 25th cannot be used for the 24th.

To show multi-day history, the system must coordinate multiple queries and merge logic:

~~~text
Partition device-1 / day 25 --> cursor A
Partition device-1 / day 24 --> cursor B
Partition device-1 / day 23 --> cursor C
             |
             v
Application merges by time policy,
caps total rows, and stores separate cursors per stream.
~~~

Reading multiple partitions increases request count and complexity. If "30 newest events regardless of day" is a very common need, consider an appropriate access table or bucket strategy with pre-calculated size bounds and write amplification costs.

## 13. Testing first -> nextPageable against real Cassandra

Unit tests mocking the repository can exercise `hasNext()` branches, yet they **cannot verify** that Spring Data builds valid paging state or that Cassandra reads the right keys. You need integration tests against a Cassandra test instance/CI with provisioned keyspace and table—never test against production.

### 13.1. Fixtures: multiple rows, multiple partitions

Seed at least 25 events in the target partition plus a few rows in other partitions:

~~~text
Tenant T1, device D1, day 2026-11-25: 25 events
Tenant T1, device D1, day 2026-11-24:  3 events
Tenant T1, device D2, day 2026-11-25:  2 events
Tenant T2, device D1, day 2026-11-25:  2 events
~~~

Expected result with page size = 10: first page has 10 rows, second page has 10 rows, and third page has 5 rows (with a stable fixture and no concurrent mutations). Zero events from any other tenant, device, or day may leak in.

### 13.2. Integration test example

~~~java
package example.telemetry;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.time.LocalDate;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

@SpringBootTest
class DeviceEventPaginationIntegrationTest {

    @Autowired DeviceEventRepository repository;

    @Test
    void readsFirstSecondAndLastSlicesWithoutMixingPartitions() {
        UUID tenant = UUID.randomUUID();
        UUID device = UUID.randomUUID();
        LocalDate day = LocalDate.of(2026, 11, 25);
        Instant origin = Instant.parse("2026-11-25T00:00:00Z");

        // Use random UUIDs for isolated fixtures; timestamps step by seconds,
        // compatible with millisecond timestamp precision.
        for (int i = 0; i < 25; i++) {
            DeviceEventKey key = new DeviceEventKey(
                    tenant, device, day,
                    origin.plusSeconds(i), UUID.randomUUID());
            repository.save(new DeviceEvent(key, "SCAN", "event-" + i));
        }

        Slice<DeviceEvent> first = repository.findInDay(
                tenant, device, day, CassandraPageRequest.first(10));
        assertEquals(10, first.getNumberOfElements());
        assertTrue(first.hasNext());

        Slice<DeviceEvent> second = repository.findInDay(
                tenant, device, day, first.nextPageable());
        assertEquals(10, second.getNumberOfElements());
        assertTrue(second.hasNext());

        Slice<DeviceEvent> last = repository.findInDay(
                tenant, device, day, second.nextPageable());
        assertEquals(5, last.getNumberOfElements());
        assertFalse(last.hasNext());

        Set<UUID> ids = new HashSet<>();
        for (DeviceEvent item : first.getContent()) {
            assertTrue(ids.add(item.getKey().getEventId()));
            assertEquals(tenant, item.getKey().getTenantId());
            assertEquals(device, item.getKey().getDeviceId());
            assertEquals(day, item.getKey().getEventDay());
        }
        for (DeviceEvent item : second.getContent()) {
            assertTrue(ids.add(item.getKey().getEventId()));
        }
        for (DeviceEvent item : last.getContent()) {
            assertTrue(ids.add(item.getKey().getEventId()));
        }
        assertEquals(25, ids.size());
    }
}
~~~

This is a **test template to run in a project with a real Cassandra instance** and suitable Spring Boot Test/Spring Data dependencies. Within the scope of writing this lesson (STEP 4), this test suite has not been executed. Create and clean up fixtures cleanly, and use consistent consistency settings in tests; if infrastructure is unstable, distinguish environment failures from paging bugs.

### 13.3. Additional tests to add

| Test | Goal |
|---|---|
| Query returns 0 rows | `hasNext=false`, no cursor emitted |
| Query has fewer rows than page size | Single page only |
| Query has an exact multiple of page size | Do not infer page count from `List` length |
| Query has 25 rows, size 10 | 10 -> 10 -> 5, no duplicate or missing IDs on a stable fixture |
| Different tenant/device/day | No cursor reuse or cross-partition data leakage |
| Changing page size/sort/filter between pages | API rejects mismatched cursor |
| Insert or TTL expiration between pages | Clearly defines snapshot limits; never promises immutable results |
| `findPreviewsInDay` projection | Reads `getKey()`, `getEventType()` properly without missing fields |
| Hot/large partition | Measure p95/p99, payload, tombstones, and fetch counts |
| Invalid or expired cursor | Returns a clear error without leaking data |

## 14. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `PageRequest.of(10, 20)` | Falsely assumes jumping straight to page 11 works | Start with `CassandraPageRequest.first` and advance via `nextPageable` |
| Always calling `first(20)` | Repeatedly returns page 1 | Retain the current `Slice` and use `slice.nextPageable()` |
| Calling `nextPageable` when `hasNext=false` | No valid continuation exists | Check `hasNext()` first |
| Changing `tenantId`, `day`, or CQL between calls | Incompatible cursor or risk of misreading | Bind token to query and validate tenant |
| Hardcoding `LIMIT 20` for the whole list | Prevents traversing history as intended | Distinguish total cap from page size |
| Using `select(...)` to load everything then `subList` | Wastes memory/network without Cassandra-side paging | Use `Slice` or `operations.slice` |
| Calling `Query.pageRequest(...)` and ignoring return value | Original query lacks the desired state | Reassign `Query paged = base.pageRequest(pageable)` |
| Using `Sort.by("eventType")` | Violates clustering order rules | Redesign access pattern/table or restrict sorting |
| Assuming `Page<T>` is always cheap | Total row count can trigger expensive full counts | Use `Slice<T>` for "Load more" |
| Sending raw `Pageable` in JSON | Exposes framework internals and weakens cursor control | Issue an authenticated opaque cursor with expiry |
| Treating paging state as a snapshot | Sees shifts when data changes | Document contract clearly; use cutoffs/checkpoints if needed |
| Shrinking page size alone to fix a hot partition | Latency stays high | Adjust partition/buckets, bound load, inspect cluster metrics |
| Sharing one cursor across multiple partitions | Wrong results or rejected queries | Track progress per query/partition separately |
| Inferring total pages from `hasNext` | No total count available | Use separate statistics if genuinely required |

## 15. Practice exercises

A delivery system records package scan events:

~~~sql
CREATE TABLE scans_by_package_day (
    package_id uuid,
    scan_day date,
    scanned_at timestamp,
    scan_id uuid,
    hub_id uuid,
    result text,
    PRIMARY KEY ((package_id, scan_day), scanned_at, scan_id)
) WITH CLUSTERING ORDER BY (scanned_at DESC, scan_id ASC);
~~~

API:

~~~text
GET /packages/{packageId}/scans?day=2026-11-25&pageSize=15

First call: returns the 15 most recent scans.
Next call: accepts nextCursor and returns the next 15 scans.
~~~

**Exercise A — build the repository**

Create `PackageScanKey` with `package_id`, `scan_day` as `PARTITIONED`; `scanned_at`, `scan_id` as `CLUSTERED`, using ordinals 0-3. Create `PackageScan` with a `key` field. Declare:

~~~java
@Query("SELECT * FROM scans_by_package_day " +
       "WHERE package_id = ?0 AND scan_day = ?1")
Slice<PackageScan> findScans(
        UUID packageId, LocalDate day, Pageable pageable);
~~~

**Exercise B — first page and next page**

~~~java
Slice<PackageScan> first = repository.findScans(
        packageId, day, CassandraPageRequest.first(15));

if (first.hasNext()) {
    Slice<PackageScan> second = repository.findScans(
            packageId, day, first.nextPageable());
}
~~~

Explain why you **must not** call `first(15)` again on the second fetch; identify when the API should return `nextCursor=null` to the client.

**Exercise C — projection**

The screen only needs `scanned_at`, `scan_id`, and `result`. Propose an interface projection or DTO, write CQL selecting all key columns required for mapping, and verify that the next page preserves the exact order.

**Exercise D — design question**

If clients ask for:

~~~text
GET /hubs/{hubId}/scans?day=2026-11-25
~~~

then `scans_by_package_day` does **not** have a partition key by hub. `Slice`, page size, or `nextPageable` cannot fix that access path. Design `scans_by_hub_day` keyed by hub and day, evaluate hot partitions at high-volume hubs, and outline a projection sync policy.

### Self-check questions

1. Why is `CassandraPageRequest.first(20)` unlike `PageRequest.of(10, 20)`?
2. What does `Slice<T>` provide that `List<T>` does not?
3. When is it valid to call `slice.nextPageable()`?
4. Why must page 2 keep the exact same `tenant_id, device_id, event_day`?
5. How does page size 20 differ from `LIMIT 20`?
6. Can you discard the return value of `Query.pageRequest(pageable)`?
7. Does an interface projection automatically allow `WHERE event_type=?` on an unindexed table?
8. Why is paging state not an immutable snapshot?
9. Should a raw Java `Pageable` cursor be sent directly to the frontend?
10. If data spans multiple day buckets, is a single paging state enough to traverse all of them?

**Brief answers:** (1) Cassandra uses one-way forward paging state; (2) `hasNext/nextPageable` metadata; (3) only when `hasNext=true`; (4) state is bound to the exact query/parameters; (5) page size tunes per-page fetches while `LIMIT` caps total results; (6) no, keep the new `Query`; (7) no; (8) data can change between requests; (9) no, use a secured opaque cursor; (10) no, you must coordinate multiple partitions/cursors.

## 16. Pre-deployment checklist

- [ ] Read path has a **complete partition key**, with clustering order matching the query contract.
- [ ] Clearly distinguished `Slice`, `Page`, `List`, `LIMIT`, page size, and paging state.
- [ ] First page created via `CassandraPageRequest.first(pageSize)`.
- [ ] Next page uses **`slice.nextPageable()` from the just-read page**, never recreating `first`.
- [ ] Only fetches further when `slice.hasNext()` is true, keeping filters and bind values identical.
- [ ] If using a template, calls `operations.slice(base.pageRequest(pageable), Entity.class)` and captures the new `Query`.
- [ ] Projections retrieve only needed properties and are verified via integration tests.
- [ ] No sorting on regular columns or `OFFSET` workarounds against Cassandra rules.
- [ ] HTTP cursor is a verified opaque token bound to tenant/query/page size with an expiry.
- [ ] When data changes between pages, contract does not promise snapshots/exactly-once unless separately engineered.
- [ ] Never reuses one cursor across multiple partitions, days, or tenants.
- [ ] Integration tests cover at least 25 rows with page size 10, multiple partitions, and no-duplicate checks.
- [ ] Tests cover empty pages, final pages, invalid/expired tokens, changed filters, and concurrent mutations.
- [ ] Measured p95/p99, hot partitions, tombstones, paging load, and concurrency limits.
- [ ] When multiple filter/sort patterns are needed, evaluated suitable access tables or indexes rather than relying on paging to fix the schema.

## References

- [Spring Data Cassandra — CassandraPageRequest API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/query/CassandraPageRequest.html).
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html).
- [Spring Data Cassandra — Projections](https://docs.spring.io/spring-data/cassandra/reference/repositories/projections.html).
- [Spring Data Cassandra — Query API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/query/Query.html).
- [Spring Data Cassandra — CassandraOperations API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/CassandraOperations.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
