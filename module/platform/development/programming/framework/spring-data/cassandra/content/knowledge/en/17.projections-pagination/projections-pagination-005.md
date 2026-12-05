# PagingState and Forward-Only Reading in Spring Data Cassandra

**PagingState** is the continuation metadata returned by Cassandra and the Java driver to resume a read query at the **next page**. Unlike `OFFSET` in many relational databases, Cassandra favors **forward-only pagination**: read the first page, keep the continuation state, and pass that state to read the next page with **the exact same query and bound parameters**.

In **Spring Data Cassandra**, this principle applies when using a `CassandraRepository` returning `Slice<T>`, `CassandraPageRequest`, `CassandraTemplate`, or the Java driver directly. Understanding `PagingState` properly helps you build list APIs with predictable performance, avoid loading whole partitions into memory, and avoid confusing **page size** with **total row limits**.

This lesson belongs to the **Projections and Pagination** chapter in the **SPRING_DATA_CASSANDRA** module: accessing Cassandra via entity mapping, repositories, templates, and CQL in a distributed data model.

## 1. Why doesn't Cassandra use OFFSET like an RDBMS?

In a relational database, an API might paginate like this:

```sql
-- Illustrative relational SQL mindset; NOT CQL pagination syntax.
SELECT *
FROM orders
ORDER BY created_at DESC
LIMIT 20 OFFSET 10000;
```

For page 501, the engine has to skip 10,000 rows before returning 20. In Cassandra, data is distributed by **partition key** across replicas; skipping an arbitrary number of rows typically requires reading or scanning substantial prior data.

CQL does not provide a general-purpose SQL-style `OFFSET`. Instead:

1. The client sends a valid `SELECT` query with a partition key and configures a **page size**.
2. Cassandra returns part of the result set along with continuation state if more data exists.
3. The driver uses that state when fetching the next page.
4. The client repeats until results are exhausted or its read budget is reached.

```mermaid
flowchart LR
    Q["SELECT + partition key"] --> P1["Page 1"]
    P1 -->|"PagingState A"| P2["Page 2"]
    P2 -->|"PagingState B"| P3["Page 3"]
    P3 -->|"No state left"| END["End"]
```

This is a journey **moving forward from an already executed query**, not an operation that "jumps straight to page 501".

| Criterion | Offset-based pagination | Cassandra PagingState |
| --- | --- | --- |
| How the next slice is identified | `OFFSET`/page number. | Opaque continuation state from the previous read. |
| Jumping to an arbitrary page N | Can be requested, though large offsets can be very costly. | Cannot compute page N's token from the number N. |
| Sequential reading | Yes. | Yes—the most natural model. |
| Going backward | Can use offset. | Requires retaining prior cursors/pages or designing another query. |
| Concurrent data changes between pages | Can cause duplicates or skipped rows. | Can also cause duplicates or skipped rows; **no automatic snapshot**. |
| Data routing | Follows relational DB mechanisms. | Follows partition keys and Cassandra topology. |

## 2. Design the CQL before discussing paging

Suppose a multi-tenant system needs to display an event log by **tenant and day**, newest first.

```sql
-- Assumes keyspace commerce already exists.
CREATE TABLE commerce.events_by_tenant_day (
    tenant_id text,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Analysis:

- `(tenant_id, event_day)` is the **composite partition key**. A tenant/day pair locates a logical partition.
- `occurred_at` and `event_id` are **clustering columns**, defining ordering and row identity within the partition.
- `event_type` and `payload` are regular columns. You can fetch only the columns needed for display to reduce transferred data.
- Paginated queries should keep the **same partition key** across pages.

CQL example:

```sql
SELECT occurred_at, event_id, event_type
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25';
```

This query matches the table design and follows the schema's clustering order. Selecting only three columns is **CQL-level projection**; it reduces returned data compared to `SELECT *` with `payload`, yet it **does not create automatic paging** and does not alter partition placement.

Conversely, the following query does **not** become efficient merely by setting a small page size:

```sql
-- Missing event_day; lacks the full composite partition key.
SELECT * FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42';
```

Cassandra still requires a valid query model. `PagingState` does not replace partition keys, indexes, or query-driven table design.

## 3. What actually is PagingState?

`PagingState` is an **opaque token** returned by Cassandra through the driver so it knows where to resume a query. The client **must never parse, guess, or modify the bytes** inside the token as though it were a row count.

Distinguish three concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Page size / fetch size** | Target size of a single fetch; driver/server may return a different row count depending on conditions. | 20 or 50 rows/page. |
| **PagingState** | Continuation data for the next page of the **exact same query**. | Opaque binary state/token. |
| **CQL LIMIT** | Cap on the **total number of rows** a query is allowed to return. | `LIMIT 100`. |

A page is not guaranteed to contain **exactly** `pageSize` rows. When the server encounters tombstones, range boundaries, internal limits, or other conditions, the returned row count may be smaller than the target. **The proper termination condition** is the API's signal that no more pages exist, not a rule like "fewer than 20 rows means we reached the end".

### 3.1. What is PagingState bound to?

When requesting the next page, keep these consistent:

- The CQL text and statement structure; do not change `SELECT`, `WHERE`, `ORDER BY`, or `LIMIT` mid-stream.
- Bound values such as `tenant_id`, `event_day`, and time boundaries.
- Paging state decoding and required driver settings; typically also keep the page size consistent throughout the traversal.
- Security context: the same tenant/user and API-verified access permissions.

A state produced while reading tenant `shop-42` is not a "shared cursor" to switch over to `shop-99`. In some driver versions, applying a state to a different query may be detected and rejected; **never rely on driver rejection as your application authorization layer**.

### 3.2. PagingState is not a data snapshot

Suppose a user reads page 1 at 10:00, then reads page 2 at 10:02. Meanwhile, a new event is written or an older row is deleted. Cassandra does not lock the entire result set until the user finishes paging.

Consequently:

- **Skipped or duplicated items** can occur when the dataset changes during pagination, depending on write/delete positions and sort order.
- Each fetch is a separate request subject to the consistency level and replica state at that moment.
- Page 2 is not guaranteed to be "the remainder of the 10:00 snapshot".
- `PagingState` is not a transaction identifier or a consistent snapshot session ID.

When business requirements demand a strict snapshot, design for it explicitly (for example, pinning the input dataset to a timestamp cutoff or an immutable export job), rather than assuming paging provides it.

## 4. Forward-only mechanics in Java driver 4.x

Java driver 4.x has two common usage modes:

- **Synchronous:** `ResultSet` can automatically fetch subsequent pages as the application iterates rows. Convenient, but iterating through a large result set issues many requests and risks reading more data than intended.
- **Asynchronous:** `AsyncResultSet` lets you process the **current page** and explicitly call `fetchNextPage()` to obtain the next page.

Crucially, **never treat an `execute` call returning a result set as meaning all rows are already loaded**; the driver may continue fetching as the application consumes rows.

### 4.1. Example: reading page by page with AsyncResultSet

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.LocalDate;

// session is the shared CqlSession managed by Spring.
PreparedStatement prepared = session.prepare(
    "SELECT occurred_at, event_id, event_type " +
    "FROM commerce.events_by_tenant_day " +
    "WHERE tenant_id = ? AND event_day = ?"
);

BoundStatement statement = prepared
    .bind("shop-42", LocalDate.parse("2026-11-25"))
    .setPageSize(20);

AsyncResultSet page = session.executeAsync(statement)
    .toCompletableFuture()
    .join();

int processedPages = 0;
while (true) {
    // currentPage(): only the rows in the just-fetched page.
    for (Row row : page.currentPage()) {
        System.out.println(
            row.getInstant("occurred_at") + " " +
            row.getUuid("event_id") + " " +
            row.getString("event_type")
        );
    }

    processedPages++;

    // Illustrative limit of at most 2 pages in one pass.
    if (!page.hasMorePages() || processedPages >= 2) {
        break;
    }

    // Explicitly request the next page; do not jump to an arbitrary page.
    page = page.fetchNextPage().toCompletableFuture().join();
}
```

This snippet intentionally stops after at most two pages; if you want to process the full result set, the termination condition differs. In production, avoid unbounded `join()` calls inside threads that require non-blocking execution. You can chain `CompletionStage` stages to process each page and fetch the next without blocking the event loop.

**Method meanings:**

- `executeAsync(statement)` initiates the query read.
- `currentPage()` iterates rows in the current page.
- `hasMorePages()` indicates whether the driver can fetch further pages.
- `fetchNextPage()` fetches the next page and returns a new `AsyncResultSet`.
- `setPageSize(20)` affects page size, **not the query's total result count**.

### 4.2. Reusing PagingState across two HTTP requests

Inside a `fetchNextPage()` loop, the driver carries the state forward automatically. However, if page 1 is returned in one HTTP response and page 2 is requested later, the API needs a **continuation token**.

At the driver 4.x level, continuation data is exposed through the query's **execution information / paging state**. You can build a statement carrying a driver-accepted paging state to resume execution. The exact type and serialization/deserialization APIs depend on your Java driver version; **do not invent an offset number or decode the token internals yourself**.

Design flow:

```mermaid
sequenceDiagram
    participant Client as HTTP Client
    participant API as Spring API
    participant Driver as Java driver
    participant Cass as Cassandra
    Client->>API: GET /events?tenant=shop-42&day=2026-11-25
    API->>Driver: SELECT + pageSize=20
    Driver->>Cass: First page
    Cass-->>Driver: Rows + paging state
    Driver-->>API: Rows + next state
    API-->>Client: items + nextCursor
    Client->>API: GET /events?...&cursor=nextCursor
    API->>API: Verify cursor, tenant, query
    API->>Driver: Same SELECT + verified state
    Driver->>Cass: Next page
    Cass-->>API: Rows + next state (if any)
    API-->>Client: items + nextCursor/null
```

Here `nextCursor` is an **API-defined format** embedding or referencing the continuation state—not a CQL field named `nextCursor`.

## 5. Spring Data Cassandra: Slice and CassandraPageRequest

When working with entities, `CassandraRepository` and `CassandraTemplate` avoid manual `Row` handling. Spring Data Cassandra provides pagination via `Pageable`/`Slice<T>` and types like `CassandraPageRequest`, depending on the API and version in use.

One key difference from relational pagination: **`Slice` is better suited than `Page` when you only need to know whether a next page exists**. Cassandra cannot count all rows across partitions as cheaply as a primary-key lookup.

### 5.1. Entity and composite key

Mapping the table from Section 2 with its full primary key containing two partition columns and two clustering columns:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class TenantEventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    public TenantEventKey() {}

    public String getTenantId() { return tenantId; }
    public void setTenantId(String v) { tenantId = v; }

    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate v) { eventDay = v; }

    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant v) { occurredAt = v; }

    public UUID getEventId() { return eventId; }
    public void setEventId(UUID v) { eventId = v; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TenantEventKey)) return false;
        TenantEventKey that = (TenantEventKey) other;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(occurredAt, that.occurredAt)
            && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, eventDay, occurredAt, eventId);
    }
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class TenantEvent {
    @PrimaryKey
    private TenantEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public TenantEvent() {}

    public TenantEventKey getKey() { return key; }
    public void setKey(TenantEventKey v) { key = v; }

    public String getEventType() { return eventType; }
    public void setEventType(String v) { eventType = v; }

    public String getPayload() { return payload; }
    public void setPayload(String v) { payload = v; }
}
```

Because the table is already created via CQL, the clustering order `occurred_at DESC, event_id ASC` lives in the schema. If you use annotation-based schema generation, configure the corresponding `ordering` attributes; `@PrimaryKeyColumn` alone does not express the `DESC` ordering.

### 5.2. Repository returning Slice

```java
import java.time.LocalDate;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1")
    Slice<TenantEvent> findInDay(
        String tenantId,
        LocalDate eventDay,
        Pageable pageable
    );
}
```

The repository method declares **two partition key values** and a `Pageable` parameter controlling pagination. `Pageable` is not a third bind value in `WHERE`. Spring Data uses query metadata, entity mapping, and Cassandra paging to assemble the `Slice` result.

### 5.3. Reading the first page, then reading the next page

In Spring Data Cassandra versions providing `CassandraPageRequest.first(int)`, the flow typically looks like:

```java
import java.time.LocalDate;
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

LocalDate day = LocalDate.parse("2026-11-25");
Pageable request = CassandraPageRequest.first(20);

Slice<TenantEvent> slice =
    repository.findInDay("shop-42", day, request);

// Process slice.getContent() as the first page.
for (TenantEvent event : slice.getContent()) {
    System.out.println(event.getEventType());
}

// Request more only when slice signals another page exists.
if (slice.hasNext()) {
    Pageable next = slice.nextPageable();
    Slice<TenantEvent> second =
        repository.findInDay("shop-42", day, next);
    // Process second.getContent() as needed.
}
```

This illustration uses standard Spring Data Cassandra pagination APIs; **verify against your version** for exact package/method signatures of `CassandraPageRequest` and how `nextPageable()` is issued. In production services, these calls are typically wrapped inside a service that caps the maximum pages per request and returns only the needed fields.

Contrast this with:

```java
// Not the right way to jump directly to page 100 in Cassandra.
Pageable request = PageRequest.of(99, 20);
```

`PageRequest.of(99, 20)` reflects a "skip 99 * 20 rows" mindset. Cassandra has no general-purpose `OFFSET`; reaching page 100 requires stepping through prior continuation states or designing an appropriate seek/keyset approach.

**Note:** Never pass `shop-42`'s `nextPageable` into a query for `shop-99` or change the date/filter predicates. The state belongs to the original query, not a global cursor.

## 6. Slice, Page, List, and projections: choosing the right result type

Different return types carry different semantics:

| Result type | When to use | Points to watch |
| --- | --- | --- |
| `List<T>` | Small, bounded result set read in one pass. | If the query is unbounded, it can accumulate huge numbers of rows. |
| `Slice<T>` | "Load more" or "Next" APIs needing only to know if another page exists. | Fits forward-only paging; does not promise a total page count. |
| `Page<T>` | APIs requiring total record count and total pages. | Total counts can be very costly or unsupported efficiently in Cassandra; avoid by default. |
| Driver `AsyncResultSet` | Low-level per-page/`Row` processing with fine control. | You manage conversion, fetching, and resource budgets manually. |
| Projection DTO/interface | Fetching/exposing only needed fields. | Shrinks payload, yet does not change partition/paging rules. |

For example, if the UI displays only timestamp and event type, it does not need `payload`. At the CQL layer you can use:

```sql
SELECT occurred_at, event_id, event_type
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25';
```

Reducing transferred columns benefits I/O and bandwidth, especially when `payload` is large. Still, ensure the mapping/projection receives all fields needed for identity and ordering, and do not confuse "narrow-column projection" with "reading fewer rows".

**Do not run** `COUNT(*)` over a large data range merely to render "Page 1 of 9,999" if the workload has no dedicated summary/counter table designed for counting. A "Load more" UI usually aligns much better with Cassandra.

## 7. LIMIT and page size: two distinct bounds

Suppose `('shop-42', 2026-11-25)` contains 3,000 rows.

**Scenario A — setting only page size:**

```sql
SELECT occurred_at, event_id, event_type
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42' AND event_day = '2026-11-25';
```

If the driver uses page size 20, it can fetch page after page until all 3,000 rows are read; **total results are not capped at 20**.

**Scenario B — also adding LIMIT:**

```sql
SELECT occurred_at, event_id, event_type
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25'
LIMIT 100;
```

With page size 20, this query may still take multiple pages, yet **the total row count will not exceed 100** due to the CQL cap. The final page may be shorter than page size, and the actual number of pages may differ from expectations.

| Property | Page size 20 | `LIMIT 100` |
| --- | --- | --- |
| Role | Target page size per fetch. | Ceiling on total rows returned. |
| Stops automatically at 20 results? | No. | No; caps at 100 maximum. |
| Prevents a single request from returning huge data? | Yes, if the app processes/returns one page at a time. | Yes, by capping total rows. |
| Replaces the partition key predicate? | No. | No. |

In APIs, beyond page size, enforce **a total work budget** per call and limit how many pages a client can traverse within a time window.

## 8. Designing nextCursor for a REST API

Browser-facing APIs often look like:

```text
GET /api/events?tenantId=shop-42&day=2026-11-25&size=20
```

Illustrative response (cursor value is a placeholder, not real state):

```json
{
  "items": [
    {
      "occurredAt": "2026-11-25T09:30:00Z",
      "eventId": "11111111-1111-1111-1111-111111111111",
      "eventType": "ORDER_CREATED"
    }
  ],
  "nextCursor": "<opaque-signed-continuation-token>"
}
```

When no more pages remain, `nextCursor` can be `null`. Clients **must never edit, increment, or decrement** the token contents.

### 8.1. What constraints should an API-layer cursor enforce?

Tokens can be designed in two ways:

- **Stateful:** the client holds only a short ID; the server stores paging state, query fingerprint, tenant, user, and expiry in a TTL-backed cache.
- **Stateless:** the token carries an integrity-protected payload (e.g., MAC/AEAD-signed) containing the driver paging state or reference data; the server verifies it before use.

Recommended bindings:

1. **Identity/tenant:** the cursor is valid only for the user and tenant to whom it was issued, per security policy.
2. **Query fingerprint:** a hash or fixed descriptor of the CQL, bound values, sort/filters, and page limit; never reuse state for a different query.
3. **Expiry:** a reasonable TTL so tokens do not live indefinitely across schema and data changes.
4. **Version:** handles changes in API contract, driver, or schema.
5. **Size:** cap maximum cursor length; reject oversized or malformed tokens before passing anything to the driver.
6. **Security and logging:** avoid logging raw state, and avoid putting unprotected sensitive fields in cursors; encrypt if payload confidentiality is needed.

**Signing a token does not automatically enforce authorization.** The server must still verify the user is authorized to access the requested tenant/partition even when the token carries a valid MAC.

### 8.2. Never accept raw paging state from untrusted sources unchecked

Paging state is opaque storage-layer data. Never simply Base64-encode raw state and blindly accept whatever token the client sends back. Beyond incompatibility with other queries, driver docs warn about token tampering and scope misuse.

Safe processing path:

```mermaid
flowchart TD
    IN["Incoming HTTP cursor"] --> AUTH["Authenticate user + verify tenant"]
    AUTH --> VERIFY{"Verify signature/session, expiry, query fingerprint?"}
    VERIFY -->|"No"| ERR["400/403 depending on failure"]
    VERIFY -->|"Yes"| RESTORE["Restore valid PagingState"]
    RESTORE --> EXEC["Run identical CQL + bind params + page size"]
    EXEC --> OUT["Return items and new nextCursor"]
```

If the cursor has expired, the schema changed, or the driver rejects the state, return a handleable error (typically instructing the client to **restart from page one**) rather than silently applying the cursor to another query.

## 9. Instabilities when reading across multiple pages

### 9.1. New writes during pagination

Suppose the table orders by `occurred_at DESC`. After a client reads page 1, a new event is inserted at the head of the partition. When requesting page 2, the state resumes the old query against an altered dataset. There is no snapshot across the entire result set.

If the UI needs a steadier experience, you can:

- Pin an **upper timestamp bound** at the start (e.g., `occurred_at <= snapshotTime`) and hold it constant across pages; this excludes data *written with an event timestamp after the cutoff*, though it does not prevent backfills or updates to older rows.
- Avoid mutating clustering keys; primary keys cannot be updated in place.
- For strict snapshot requirements, use an immutable dataset or session-based export job.

### 9.2. Deletes, TTL, and tombstones

If rows expire via TTL or are deleted between pages, subsequent reads may shift. Tombstones can also raise scan costs within a partition, so page size does not necessarily equal the number of live rows returned.

**Never stop merely because the current page returned fewer rows than page size.** Rely on `hasMorePages()`/`Slice.hasNext()` or the API's continuation flag.

### 9.3. Pages hitting replicas at different states / CL

Cassandra replication and consistency affect read results. If a client hits replicas that have not fully converged, pages can observe differing states. Raising page size is not a fix for consistency; choose an appropriate CL, repair strategy, and data model for business requirements.

### 9.4. Schema, driver, or query changes

An opaque state can become invalid after changing CQL, schema, driver/protocol version, or execution context. Do not treat the token as a durable identifier like a primary key. For public APIs, enforce a **short cursor TTL**, handle stale-cursor errors cleanly, and support restarting from the beginning.

## 10. When to choose PagingState vs. keyset/seek?

Two pagination patterns commonly arise in API design:

**PagingState** fits when users continue through a specific Cassandra query, the server/driver preserves the query context, and only **Next** navigation is needed. It is the natural way to read large result sets incrementally without designing custom boundary predicates.

**Keyset/seek pagination** fits when you want cursors built from **sort key values** controlled by the application—for instance, an `occurred_at` boundary plus a tie-breaker key. The application issues a fresh query with clustering predicates:

```sql
-- Illustrates simple seek by timestamp only; does not yet handle
-- multiple events sharing the same occurred_at.
SELECT occurred_at, event_id, event_type
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25'
  AND occurred_at < '2026-11-25T09:30:00Z'
LIMIT 20;
```

**Warning:** The predicate above can **skip** rows sharing the exact same `occurred_at` as the last row of the previous page. If you need a total order, carefully design and test the seek predicate across the entire clustering key and `CLUSTERING ORDER BY`, accounting for duplicate timestamps, mixed sort directions, and CQL restrictions. Never guess tuple comparisons or relational `OR` predicates.

| Criterion | PagingState | Keyset/seek |
| --- | --- | --- |
| Cursor representation | Server/driver opaque state. | Application-defined key/sort values. |
| Must keep the same statement? | Yes, in principle. | Fresh query using key boundaries. |
| Natural navigation | Forward to the next page. | Forward by sort key; sometimes backward via an inverted query. |
| Application complexity | Low with driver/Slice; higher when issuing secure API tokens. | Must define total order and CQL-valid boundary conditions. |
| Automatic snapshot | No. | Also no. |
| Resilience across driver upgrades | Not guaranteed. | Depends on app/schema contract; often easier to control. |

Neither wins universally. **`PagingState` is best for continuous pagination of a specific Cassandra query**; seek works well when the access pattern allows defining boundaries via stable clustering keys and the application wants explicit cursor control.

## 11. Troubleshooting and performance tuning

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| First page succeeds, next page fails | Cursor mismatches query, bind values, version, or state is corrupt. | Check fingerprint/expiry; return an error asking to restart. |
| Trying to jump straight to page 50 | Cassandra lacks random-access `OFFSET`. | Use sequential state or design a seek query. |
| Changed day/tenant while keeping old cursor | `PagingState` belongs to the prior query. | Reset cursor whenever filters change. |
| API returns far too much data | Confused page size with `LIMIT` or consumed entire iterator. | Return one page at a time; enforce request budgets and bounded streaming. |
| UI demands total page count | Cassandra does not offer cheap counts over large datasets. | Use "Load more", or a dedicated summary table if business needs totals. |
| Page has fewer rows than page size yet more pages remain | Server/driver can return short pages during complex reads. | Check `hasMorePages`, not just list size. |
| Duplicate or missing items while paging | Concurrent writes/deletes; no snapshot. | Pin stable filters/ranges; handle UI idempotency if needed. |
| High latency despite small page size | Hot partition, tombstones, large payloads, high CL, or many round trips. | Measure partition size, query by key, trim columns, and benchmark page size. |
| Cursor tokens fail right after deployment | Schema, query, driver, or token format changed. | Version tokens, set short TTLs, handle stale cursors explicitly. |
| User A uses User B's cursor | Missing authorization/query binding at the API. | Verify tenant, user, signature, and query fingerprint. |

### Pre-deployment checklist

1. Does `WHERE` include the **full partition key** or another valid access pattern?
2. Does clustering order cleanly define the traversal path?
3. Are you using `Slice`/`AsyncResultSet` or page-by-page APIs instead of loading an entire table into a `List`?
4. Is page size backed by benchmarks rather than an arbitrary guess?
5. Is there a `LIMIT` or budget on total rows/pages read?
6. Do you distinguish `hasNext`/`hasMorePages` from the current page's row count?
7. Is the cursor bound to the query, tenant, user, expiry, and version?
8. Are invalid/expired cursors handled and cursors reset when filters change?
9. Have you tested concurrent inserts, deletes, and TTL expirations during paging?
10. Have you evaluated hot partitions, tombstones, consistency levels, and how projections affect bandwidth?

## 12. Practice and exercises

### Practice exercise: paging without tenant leakage

Seed data:

```sql
INSERT INTO commerce.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type)
VALUES ('shop-42', '2026-11-25', '2026-11-25T10:00:00Z',
        11111111-1111-1111-1111-111111111111, 'A');

INSERT INTO commerce.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type)
VALUES ('shop-42', '2026-11-25', '2026-11-25T09:00:00Z',
        22222222-2222-2222-2222-222222222222, 'B');

INSERT INTO commerce.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type)
VALUES ('shop-42', '2026-11-25', '2026-11-25T08:00:00Z',
        33333333-3333-3333-3333-333333333333, 'C');

INSERT INTO commerce.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type)
VALUES ('shop-99', '2026-11-25', '2026-11-25T09:30:00Z',
        44444444-4444-4444-4444-444444444444, 'OTHER_TENANT');
```

Use a small page size, such as 2, to make a `shop-42` query span at least two reads when the environment/driver pages by the target row count. While reading subsequent pages, verify:

- `shop-99` never appears in `shop-42`'s pages.
- Pages arrive in `occurred_at DESC` clustering order.
- Reusing `shop-42`'s state for `shop-99` is blocked at the API layer before reaching Cassandra.
- Changing `event_day` discards the old cursor.
- Once data is exhausted, the API returns `nextCursor = null` or equivalent.

Do not check only total row counts: verify **identities, ordering, and tenant isolation**.

### Self-check questions

**Question 1.** Why can't Cassandra use `PageRequest.of(99, 20)` to jump efficiently to page 100 like a SQL query with `OFFSET`?

**Question 2.** What is the difference between page size 20 and CQL `LIMIT 20`?

**Question 3.** Can you reuse the `PagingState` of `('shop-42', 2026-11-25)` for `('shop-99', 2026-11-25)`? Why or why not?

**Question 4.** If `AsyncResultSet.currentPage()` returns 15 rows when `pageSize=20`, can you conclude the data is exhausted?

**Question 5.** Why is `Slice<T>` usually a better fit for a "Load more" button than `Page<T>` when reading from Cassandra?

**Question 6.** A client reopens page 2 after three days using an old cursor. What can go wrong and how should the API respond?

**Question 7.** Why can't a report requiring an immutable snapshot rely solely on `PagingState`?

**Question 8.** When seeking with `occurred_at < lastTimestamp`, what risk appears if multiple events share the exact same timestamp?

**Suggested answers:**

1. `PagingState` cannot be derived from a page number, and Cassandra does not support arbitrary `OFFSET`; reaching page 100 typically requires stepping through prior continuation states.
2. Page size targets how many rows are fetched per page; `LIMIT` caps the total rows a CQL query can return.
3. No. State is tied to the query and bind parameters, and the API must preserve tenant and authorization boundaries.
4. No. Rely on `hasMorePages()` or the next-page signal, not merely counting rows in the current page.
5. `Slice` returns page contents and whether another page exists without requiring expensive global counts or total page counts.
6. The state may have expired per policy, become incompatible with the query/schema/driver, or the data may have changed. The API should reject it cleanly and ask the client to start over.
7. Page requests execute at different points in time; inserts, updates, deletes, and TTL expirations can occur between requests.
8. Rows sharing the boundary timestamp can be skipped; you need a total order/tie-breaker and a matching CQL predicate.

**Takeaway:** `PagingState` is an **opaque continuation cursor**, not a page number or `OFFSET`. In Spring Data Cassandra, favor **forward-only** reading with `Slice`/`CassandraPageRequest` or the driver's `AsyncResultSet`, keep the query and bound values identical across pages, cap total data loaded, protect cursors at the API boundary, and remember that pagination **does not automatically provide a consistent snapshot**.

### References

- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra — Repository API and paging](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories.html)
- [Apache Cassandra Java Driver 4.x — Paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/index.html)
