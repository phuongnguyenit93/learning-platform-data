# CassandraScrollPosition and Version Requirements for Scrolling Support

When a Spring Data Cassandra application must read many records, three requirements are easily confused: **selecting only the columns to return (projection)**, **splitting results into manageable chunks (pagination)**, and **resuming reads after a known position (scrolling)**. Spring Data provides `Window<T>` and `ScrollPosition` abstractions for scrolling; specifically for Apache Cassandra, it offers `CassandraScrollPosition`, which wraps Cassandra's **paging state**. This mechanism differs fundamentally from `OFFSET` or keyset scrolling commonly seen in relational databases.

This lesson belongs to the **Projections and Pagination** chapter, **`SPRING_DATA_CASSANDRA`** module. Within this module, we access Cassandra using entity mapping, repositories, `CassandraTemplate`, and CQL; query-driven table design, partition keys, consistency levels, paging, and performance still govern API correctness. **`CassandraScrollPosition` does not turn a query missing a partition key into a valid query, nor does it provide a transactional snapshot across mutating data.**

**After this lesson, you will be able to:**

1. Understand what `CassandraScrollPosition` stores and how it differs from `ScrollPosition.offset()` and keyset scrolling.
2. Identify the **version threshold** for support: Spring Data Cassandra **4.2 and higher** includes `CassandraScrollPosition`; older modules must not assume that API exists.
3. Declare repository methods returning `Window<T>` with `CassandraScrollPosition` and `Limit`, starting with `initial()` and extracting the next position from `Window`.
4. Distinguish `Window`-based scrolling from `Slice`/`CassandraPageRequest` and Java Driver paging.
5. Apply window bounds, projections, and consistency/timeout controls, and build secure HTTP API cursors.
6. Recognize query/schema changes, data buckets, or environment shifts that prevent reusing paging state arbitrarily.

## 1. What is scrolling in Spring Data?

Scrolling allows an application to **read sequentially through small chunks of a large result set**. Rather than loading everything into a `List`, code receives a `Window<T>` holding a batch of elements plus whether reading can continue. The next call passes a `ScrollPosition` to fetch the subsequent portion.

```mermaid
flowchart LR
    A["First request"] --> B["CassandraScrollPosition.initial()"]
    B --> C["Repository: Window<Event>"]
    C --> D["Read/emit window 1 results"]
    D --> E{"More data?"}
    E -->|"Yes"| F["Get position from Window"]
    F --> G["Call again with CassandraScrollPosition"]
    G --> H["Next Window"]
    H --> D
    E -->|"No"| I["End"]
```

### Key components to know

| Component | Role |
| --- | --- |
| `Window<T>` | A batch of elements read in one scrolling step |
| `ScrollPosition` | Spring Data Commons' abstract contract for a continuation position |
| `CassandraScrollPosition` | Cassandra-specific implementation **backed by paging state** |
| `Limit` | Describes the query's per-step item cap at the repository level when supported by the API |
| `CassandraPageRequest` | Cassandra-specific `Pageable`, also tied to paging state yet used with `Slice` |
| Java Driver `PagingState` | CQL/driver-layer continuation state, not a page index |

**Do not equate `Window` with `List` or `Page`.** `List` simply holds elements, `Page` targets total page/element counts, while `Window` is designed for **forward traversal** from the current position.

## 2. What is CassandraScrollPosition really?

Per the Spring Data Cassandra JavaDoc, the class:

```java
org.springframework.data.cassandra.core.query.CassandraScrollPosition
```

implements `org.springframework.data.domain.ScrollPosition`, storing **position data tied to Cassandra `PagingState`**. It neither encodes `OFFSET 1000` nor stores a map of keyset values like `{occurredAt, eventId}`.

Core APIs on the **4.2+** line:

```java
import java.nio.ByteBuffer;
import org.springframework.data.cassandra.core.query.CassandraScrollPosition;

// Starting read position:
CassandraScrollPosition start = CassandraScrollPosition.initial();

// Assuming continuationBytes has been decoded and verified from a trusted cursor:
CassandraScrollPosition continuation =
        CassandraScrollPosition.of(ByteBuffer.wrap(continuationBytes));

// Only read when this is NOT the initial() position:
if (!continuation.isInitial()) {
    ByteBuffer buffer = continuation.getPagingState();
}
```

This example assumes `continuationBytes` was decoded and authenticated by the application layer. `getPagingState()` returns a **read-only `ByteBuffer`**; calling it on `initial()` throws `IllegalStateException` because no continuation paging state exists yet.

**Important version notes:**

- `CassandraScrollPosition.initial()` and `of(ByteBuffer)` have existed in the API since **4.2**.
- An overload accepting a driver `PagingState` object directly—**`CassandraScrollPosition.of(PagingState)`**—was added later in the **5.0** JavaDoc line. Do not copy that overload into a **4.2-4.5** project expecting it to compile.
- `getPagingState()` is only valid for continuations; the initial position holds no continuation bytes.

## 3. Version requirements: when is scrolling supported?

Not every Spring Boot application using Spring Data supports Cassandra `Window<T>` scrolling. **Spring Data Commons** defines `ScrollPosition`/`Window`, yet the **Spring Data Cassandra** module itself must support the parameter types, mapping, and Cassandra paging state translation.

| Component version | What to expect | How to handle |
| --- | --- | --- |
| **Spring Data Cassandra before 4.2** | Lacks `CassandraScrollPosition` per JavaDoc (class is marked **Since: 4.2**) | Use `CassandraPageRequest`/`Slice` or Java Driver; do not copy 4.2+ scrolling examples |
| **Spring Data Cassandra 4.2.x** | Includes `CassandraScrollPosition` and Cassandra-specific repository scrolling | Verify `Window`, `Limit`, `initial()`, and `of(ByteBuffer)` in resolved dependencies |
| **Spring Data Cassandra 4.3-4.5** | Continues scrolling and paging-state APIs along the same design | Follow exact version JavaDocs and integration-test repositories against real Cassandra |
| **Spring Data Cassandra 5.x** | Continues scrolling support; adds APIs such as `of(PagingState)` in 5.0 | Do not mix 5.x APIs into 4.x dependencies when copying snippets |
| **Spring Data Commons** | Provides `Window`, `ScrollPosition`, and `Limit` | Insufficient by itself to conclude the Cassandra module supports scrolling |
| **Apache Cassandra Java Driver 4.x** | Supports paging state at the driver layer | Available as a fallback if the Spring Data module is too old |

### Do not look only at the Spring Boot version in a README

When a project uses Spring Boot dependency management/BOM, `spring-data-cassandra` and `spring-data-commons` versions are normally aligned by a release train. If **dependency overrides** exist, resolved versions can differ from expectations. Therefore:

1. Check the **actually resolved** version of `spring-data-cassandra`.
2. Check the resolved `spring-data-commons` and Java Driver versions.
3. Inspect IDE/JavaDoc for your resolved dependency to confirm `CassandraScrollPosition` and `Window<...>` signatures.
4. Write an **integration test** running two consecutive windows; never take "it compiles" as proof that runtime paging works properly.

For example, a Spring Boot 3.2 project with an aligned BOM typically pairs with Spring Data Cassandra 4.2, yet **never infer backward from the Boot version if overrides or custom configs exist**. Nor should you bump only the Cassandra dependency to a newer branch while leaving Commons/Framework old without verifying the compatibility matrix.

## 4. Distinguishing three ScrollPosition families

Spring Data Commons defines **offset scrolling** and **keyset scrolling** for datastores that support them. Cassandra must be understood in terms of **paging state**.

| Type | How position is identified | Suitable for Cassandra scrolling repositories? |
| --- | --- | --- |
| `OffsetScrollPosition` | Number of skipped rows / offset | **Do not use as a substitute** for Cassandra paging state |
| `KeysetScrollPosition` | Map of sort/key values from the last row | **Not automatically equivalent** to repository Cassandra scrolling |
| `CassandraScrollPosition` | Opaque paging state of a Cassandra query | **The right type** for 4.2+ Cassandra repository scrolling |

What **not** to do:

```java
// Do not assume Cassandra APIs support SQL-style OFFSET:
// repository.findByTenantId(tenantId, ScrollPosition.offset(1000));

// Nor assume a Commons keyset position
// automatically translates into CQL paging state for Cassandra.
```

If you want **custom-designed keyset pagination** on Cassandra, write predicates on clustering columns (`occurred_at < lastSeen`, tie-breaking on `event_id`) aligned with your schema. That is a **different cursor design**, not how `CassandraScrollPosition` is constructed.

## 5. End-to-end table model for this lesson

Suppose an API needs to browse a tenant's event timeline for a single day in descending chronological order. Table design:

```sql
CREATE TABLE IF NOT EXISTS tenant_events_by_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    summary text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

**Why design it this way?**

- `(tenant_id, event_day)` is the **complete partition key**; one timeline read stays scoped to a single partition.
- `occurred_at` and `event_id` are **clustering columns**; Cassandra maintains natural ordering within the partition.
- `event_id` disambiguates events sharing the exact same timestamp.
- `summary` is short text for list views; `payload` may be large and is needed only on detail views.

Matching CQL query:

```sql
SELECT tenant_id, event_day, occurred_at,
       event_id, event_type, summary, payload
FROM tenant_events_by_day
WHERE tenant_id = 5e039fd0-19a2-4be5-a60c-d104b6fae7c1
  AND event_day = '2026-11-25';
```

Conceptually, scrolling splits **this query's results** into multiple windows. It does not magically enable `WHERE event_type = 'PAID'` without a suitable access path/index, nor does it merge all days for a tenant into a global stream.

## 6. Mapping the composite primary key in Spring Data Cassandra

Java key class:

```java
package example.timeline.data;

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
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID eventId;

    public EventKey() {
    }

    // Add constructors/getters/setters/equals/hashCode.
}
```

Entity:

```java
package example.timeline.data;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("tenant_events_by_day")
public class TenantEvent {

    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("summary")
    private String summary;

    @Column("payload")
    private String payload;

    public TenantEvent() {
    }

    // Add constructors/getters/setters for the fields.
}
```

These snippets are **annotation-focused mapping examples**, not two complete compilation units. Before running, add the remaining Java members—especially `equals`/`hashCode` for the composite key—and ensure Spring component scanning and schema match.

`ordinal` values must match key ordering in `PRIMARY KEY`. If mapping is wrong, failures happen **before scrolling even begins**: the repository builds invalid queries or reads wrong data.

## 7. Repository returning Window with CassandraScrollPosition

**Spring Data Cassandra 4.2+** documentation describes repository scrolling via signatures combining **`Window<T>`**, **`CassandraScrollPosition`**, and **`Limit`**.

Derived query method example:

```java
package example.timeline.data;

import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.query.CassandraScrollPosition;
import org.springframework.data.domain.Limit;
import org.springframework.data.domain.Window;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, EventKey> {

    Window<TenantEvent> findByKey_TenantIdAndKey_EventDay(
            UUID tenantId,
            LocalDate eventDay,
            CassandraScrollPosition position,
            Limit limit);
}
```

**Signature breakdown:**

1. `tenantId` and `eventDay` supply the **complete partition key** for the query.
2. `CassandraScrollPosition` is a **special parameter**, not a Java property mapped into `WHERE`.
3. `Limit` sets the target batch size for each scrolling step; **API-level input bounds** still must be enforced.
4. `Window<TenantEvent>` holds the rows mapped into entities by the converter.

`Key_TenantId` and `Key_EventDay` traverse from the entity's `key` property into the composite key's properties. Using underscores to separate property-path boundaries is a Spring Data convention; **integration-test the generated query** on your exact Cassandra module version.

For projects with complex schemas or derived queries, use an explicit `@Query` method (when scrolling is supported by the module for that form) or a custom gateway. **Never use `@AllowFiltering` merely to force a method name to run** without a partition key.

## 8. Reading the first window

When no cursor exists yet:

```java
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.query.CassandraScrollPosition;
import org.springframework.data.domain.Limit;
import org.springframework.data.domain.Window;

UUID tenantId =
        UUID.fromString("5e039fd0-19a2-4be5-a60c-d104b6fae7c1");
LocalDate day = LocalDate.of(2026, 11, 25);

Window<TenantEvent> first = repository
        .findByKey_TenantIdAndKey_EventDay(
                tenantId, day,
                CassandraScrollPosition.initial(),
                Limit.of(20));

for (TenantEvent event : first) {
    // Map event to DTO/response or process per API goal.
}
```

Here `CassandraScrollPosition.initial()` marks the **starting point**, not a client-chosen offset of 0. `Limit.of(20)` specifies the target size for this read step; 20 is an **illustrative** threshold that should be validated against real payloads.

In HTTP flows, return a **DTO containing only needed fields**, rather than exposing all entity properties or a full `Window` structure directly to clients. If the window is empty, finish without generating a continuation token.

## 9. Fetching the next window from the last position

`Window` provides `positionAt(index)` to obtain the `ScrollPosition` returned by the query. With 4.2+ Cassandra repositories, the paging-state-backed position should be handled as **`CassandraScrollPosition`**.

```java
Window<TenantEvent> window = repository
        .findByKey_TenantIdAndKey_EventDay(
                tenantId, day,
                CassandraScrollPosition.initial(),
                Limit.of(20));

if (!window.isEmpty() && !window.isLast()) {
    CassandraScrollPosition next =
            (CassandraScrollPosition) window.positionAt(window.size() - 1);

    Window<TenantEvent> second = repository
            .findByKey_TenantIdAndKey_EventDay(
                    tenantId, day, next, Limit.of(20));

    // Process second; continue similarly if more results remain.
}
```

**Verify with an integration test:** this snippet calls `Window.positionAt(lastIndex)` per Spring Data's scrolling contract. Confirm that your repository emits a `CassandraScrollPosition` and preserves paging state properly in your version. Never construct continuations via `ScrollPosition.offset(...)` or treat `window.size()` as "rows skipped".

### Processing loop with a safety cap

```java
int maxWindows = 10; // Cap decided by business/worker policy.
int count = 0;
CassandraScrollPosition position = CassandraScrollPosition.initial();

while (count < maxWindows) {
    Window<TenantEvent> window = repository
            .findByKey_TenantIdAndKey_EventDay(
                    tenantId, day, position, Limit.of(20));

    if (window.isEmpty()) {
        break;
    }

    for (TenantEvent item : window) {
        // Record/process item, avoiding unbounded heap accumulation.
    }
    count++;

    if (window.isLast()) {
        break;
    }
    position = (CassandraScrollPosition)
            window.positionAt(window.size() - 1);
}
```

This loop only illustrates **forward scrolling**; production code needs timeouts, cancellation, metrics, total row/byte limits, and domain error handling. Spring Data Commons' `WindowIterator` can trim boilerplate when supported by your version/module, yet **never use it while forgetting to bound window count, backpressure, and total work**.

## 10. Why shouldn't you build cursors with OFFSET?

In relational databases, you might see:

```sql
-- Illustrative relational SQL, NOT a Cassandra paging pattern:
SELECT ... ORDER BY occurred_at DESC
OFFSET 1000 ROWS FETCH NEXT 20 ROWS ONLY;
```

Cassandra does not support arbitrary offset pagination with equivalent semantics or cost. Standard approaches are using the query's paging state or designing keyset pagination over clustering columns.

| Question | Offset (SQL) | Cassandra paging state |
| --- | --- | --- |
| Where is the next page? | Count of skipped rows | Opaque continuation position supplied by Cassandra/driver |
| Jump straight to page 1000? | Syntax exists, though often expensive | **No** direct page-number jump |
| Can you add `+20` to the cursor? | Usually you can add to the offset | **No**: paging state is not a number |
| Change `WHERE`/`ORDER BY` and reuse cursor? | New query gets its own offset | **Unsafe/invalid** with an old cursor |
| Guarantees an immutable snapshot? | Not by default | **No** |

Therefore `CassandraScrollPosition` represents only **the continuation position of a specific query**, not a row ordinal in a permanent timeline.

## 11. Comparing Window with Slice/CassandraPageRequest

Even before `CassandraScrollPosition`, Spring Data Cassandra already supported **`Slice` and `CassandraPageRequest`** for iterating results.

| Aspect | `Window<T>` + `CassandraScrollPosition` | `Slice<T>` + `CassandraPageRequest` |
| --- | --- | --- |
| Abstraction | Spring Data scrolling | Spring Data pagination |
| Continuation state | Cassandra paging state inside scroll position | Cassandra paging state inside specialized `Pageable` |
| Starting | `CassandraScrollPosition.initial()` | `CassandraPageRequest.first(n)` |
| Continuing | `Window.positionAt(lastIndex)` | `Slice.nextPageable()` |
| Return container | `Window<T>` | `Slice<T>` |
| Version requirement | **From 4.2** for the Cassandra scroll class | Present in earlier versions; verify exact APIs |
| Random page access | No | No |

`Slice` example:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface TenantEventSliceRepository
        extends CassandraRepository<TenantEvent, EventKey> {

    Slice<TenantEvent> findByKey_TenantIdAndKey_EventDay(
            UUID tenantId, LocalDate eventDay, Pageable pageRequest);
}
```

Reading pages:

```java
Slice<TenantEvent> slice = sliceRepository
        .findByKey_TenantIdAndKey_EventDay(
                tenantId, day, CassandraPageRequest.first(20));

while (true) {
    // Process slice.getContent(); avoid accumulating all slices in memory.
    if (!slice.hasNext()) {
        break;
    }
    slice = sliceRepository.findByKey_TenantIdAndKey_EventDay(
            tenantId, day, slice.nextPageable());
}
```

The `Slice` snippet only illustrates the **alternative path**, without a max-page cap. In real jobs, enforce result bounds, timeouts, and cancellation just as with `Window`.

**Specific detail:** in supporting APIs, `CassandraPageRequest.getScrollPosition()` was also added **in 4.2**, providing access to the Cassandra-specific position, though generic `PageRequest` objects still do not carry valid paging state.

## 12. Window vs. Page: do you need total record counts?

In Cassandra, running `COUNT(*)` over large datasets can be very expensive, especially if scanning across partitions. Screens with only a **"Load more"** button rarely need total page counts.

- `Window` fits when you want to **scroll forward from a position** and know whether more items exist.
- `Slice` fits when you want the **next page** without computing total rows.
- `Page` carries a total element/page count contract; in Cassandra, counting over large tables is often impractical without a dedicated summary table or separate counter mechanism.

Not every Cassandra repository supports every JPA return type identically. Check **module and version support** rather than relying solely on seeing `Page` or `Window` in Spring Data Commons.

### Window limits do not replace request limits

`Limit.of(20)` bounds a single read step. If a controller loops 50,000 times inside one HTTP request, it will still read enormous data. Enforce **all** of these:

1. Max rows per window.
2. Max windows per request or max total rows.
3. Max response bytes.
4. Timeouts, cancellation, and concurrency caps.
5. Per-tenant and per-endpoint rate limits.

## 13. Projections shrink payloads during scrolling

A table may hold a large `payload` column or complex UDTs/tuples. When a timeline screen needs only timestamp, event type, and summary, reading `payload` inflates I/O, network traffic, and mapping CPU on every window.

**CQL selecting required columns:**

```sql
SELECT tenant_id, event_day, occurred_at, event_id,
       event_type, summary
FROM tenant_events_by_day
WHERE tenant_id = ? AND event_day = ?;
```

An **interface projection** in Spring Data might look like:

```java
package example.timeline.data;

import java.time.Instant;
import java.util.UUID;

public interface EventSummaryView {
    // How nested key properties are retrieved must match your specific mapping.
    EventKey getKey();
    String getEventType();
    String getSummary();
}
```

Where supported by the module and projection config, the repository can return `Window<EventSummaryView>` instead of the full entity. However, **never assume** an interface projection automatically makes Cassandra `SELECT` fewer columns in all cases: closed vs. open projections, nested properties, and Spring Data version query generation all affect which columns are actually selected.

When reducing transferred bytes matters, be sure to:

1. Inspect the **generated CQL** and which columns are `SELECT`ed.
2. Compare actual `Row`s, payload bytes, and latency—not merely JSON DTO size.
3. Use `@Query`/`CqlOperations` for explicit column selection when needed.
4. Retain required key/tie-breaker columns if mappers or cursor logic depend on them.

**Projections and scrolling solve two different dimensions:** projections narrow **the width of each row**, while scrolling bounds **the number of rows processed per step**. Combined cleanly, they improve latency, heap, and throughput.

## 14. Paging state must stay bound to the query that produced it

Imagine the first request:

```text
tenantId = A
eventDay = 2026-11-25
limit = 20
projection = eventId + occurredAt + eventType
sort = table clustering order
```

The app receives a continuation position. If the second request changes to:

```text
tenantId = B
eventDay = 2026-11-24
limit = 100
sort = a different ordering
```

you **must never reuse the old position arbitrarily**. Paging state belongs to a specific CQL statement and parameters. Attaching it to a different query risks driver/Cassandra rejection or corrupted results.

### Values that must bind to the cursor context

| Data field | Why binding is needed |
| --- | --- |
| Tenant / principal | Prevents using a cursor to read another tenant's data |
| Query identity / API version | Ensures resuming the exact same query type |
| Partition key (tenant + day) | Prevents jumping a cursor across unrelated partitions |
| Active filters | Prevents applying one filter's paging state to another filter |
| Sort / clustering direction | Changing ordering invalidates continuation |
| Projection / schema version | Altered `SELECT` or mapping may be incompatible |
| Window size / limits | Enforces consistent bounds on the next request |
| Issued-at / expiry | Prevents cursors from living indefinitely |

**Treat any client-supplied cursor as untrusted, opaque data.** Never execute queries with unverified bytes or assume possessing a paging state proves authorization.

## 15. Serializing CassandraScrollPosition for an HTTP API

`CassandraScrollPosition.getPagingState()` returns a **read-only `ByteBuffer`** when continuation state exists. To issue a token to HTTP clients, applications normally encode those bytes as an opaque string (e.g., URL-safe Base64) and then **protect its integrity and scope**.

### Copying ByteBuffer to bytes

```java
import java.nio.ByteBuffer;

static byte[] copyPagingState(CassandraScrollPosition position) {
    if (position.isInitial()) {
        throw new IllegalArgumentException(
                "Initial position has no paging-state bytes");
    }

    ByteBuffer copy = position.getPagingState().asReadOnlyBuffer();
    byte[] bytes = new byte[copy.remaining()];
    copy.get(bytes);
    return bytes;
}
```

This helper only **copies bytes**; it does not produce a secure HTTP token by itself. URL-safe Base64 encoding/decoding looks like:

```java
import java.nio.ByteBuffer;
import java.util.Base64;

String encoded = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(copyPagingState(nextPosition));

byte[] decoded = Base64.getUrlDecoder().decode(encoded);
CassandraScrollPosition next =
        CassandraScrollPosition.of(ByteBuffer.wrap(decoded));
```

**Critically important:** this Base64 snippet shows only byte conversion, **not a production token design**. Base64 neither encrypts secrets nor stops clients from altering tokens. In production, add HMAC signing or authenticated encryption, bind tokens to tenant/query shape, enforce expirations, and cap byte length before parsing/allocating.

### Recommended logical token shape

```text
tokenVersion
queryVersion
tenantBinding
partitionKeyContext / filter fingerprint
windowLimit
issuedAt / expiresAt
pagingStateBytes
integrityTag (HMAC or AEAD tag)
```

**Never send raw driver paging state and treat it as a standalone credential.** Verify authorization on **every request**. If clients must not inspect cursor contents, use authenticated encryption (AEAD) or store state server-side and emit only a short opaque reference ID.

## 16. Are cursors as durable as primary keys?

No. Cassandra paging state is **continuation state for a query**, not a permanent row identifier. Do not treat it as:

- A computable "page 500" index.
- A permanent bookmark surviving every migration and driver/server upgrade.
- Proof that data stayed untouched between requests.
- A portable token you can switch across queries, partitions, or clusters.

Changes that can invalidate continuation:

1. `CREATE/ALTER TABLE` changing schema or column reads.
2. Changing projections or API/CQL versions.
3. Changing partition keys, bucketing, or clustering order.
4. Moving to a different keyspace/cluster or upgrading protocols.
5. Inserts, deletes, or TTL expirations making cross-time page contents shift.

**Application policy should emit a clear "cursor expired/invalid" error**, allowing clients to restart from the beginning or fall back to a dedicated business cursor. Never try forcing old bytes across releases by disabling checks.

## 17. Scrolling does not guarantee a long-lived consistent snapshot

Suppose window 1 reads the 20 newest events. Before the client fetches window 2:

- A new event is added to the same partition.
- Older events are deleted or expire via TTL.
- A backfill inserts rows with historical timestamps.
- Replicas respond differently depending on consistency level and sync state.

Thus, windows across a scrolling session **do not automatically form an immutable snapshot** of the table. On continuously mutating datasets, pages can shift over time.

### When exact exports or reconciliation are needed

For jobs requiring zero omissions and zero duplicate side effects:

1. Define a **closed data window** (e.g., events prior to an ingestion watermark).
2. Choose deterministic keys and ordering with a tie-breaker.
3. Account for at-least-once semantics via retries, checkpoints, and event-ID idempotency.
4. Never assume native cursors give transactional snapshots.
5. Check consistency levels, retention/TTL, and whether compaction could purge data before the job completes.

When workflows require **resuming long after a job stops** or spanning rolling migrations, a **business keyset cursor** or checkpoint table is often easier to manage than holding driver paging state indefinitely.

## 18. Falling back to clustering-column keysets when needed

This technique **differs from `CassandraScrollPosition`**, yet clarifies the limits of native scrolling. Given:

```sql
PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
```

If a logical cursor stores `lastOccurredAt` and `lastEventId`, you can construct queries following **valid clustering order**. With multiple clustering columns of mixed sort directions, CQL range predicates must follow Cassandra's ordering and tuple restrictions; **never blindly copy relational SQL `"(time, id) < (...)"`** without verifying CQL and schema.

A simpler example uses a single clustering column:

```sql
CREATE TABLE IF NOT EXISTS simple_events_by_day (
    tenant_id uuid,
    event_day date,
    event_id timeuuid,
    summary text,
    PRIMARY KEY ((tenant_id, event_day), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
```

Reading after a marker becomes:

```sql
SELECT event_id, summary
FROM simple_events_by_day
WHERE tenant_id = ?
  AND event_day = ?
  AND event_id < ?
LIMIT 20;
```

This relies on `timeuuid` embedding timestamps inside the ID, though your system must still ensure proper ID generation and tie-breaking. This is an **application-managed keyset cursor**, not `CassandraScrollPosition`; in return you gain a potentially longer-lived business marker at the cost of designing semantics yourself.

### Comparing the two cursor styles

| Aspect | CassandraScrollPosition | Custom keyset cursor |
| --- | --- | --- |
| Position data | Opaque paging state | Last clustering/key values |
| Spring Data 4.2+ integration | Convenient `Window` support | Typically custom query/DAO |
| Coupling to exact query | Very tight | Must keep matching order and valid predicates |
| Resume across migrations | Should not rely on indefinitely | Can survive better if keys/schema stay stable |
| Duplicate/skip risk on mutating data | Still exists | Still exists; needs watermarks/idempotency |
| App complexity | Lower for standard scrolling flows | Higher due to manual cursor/query logic |

## 19. Scrolling across multiple partitions or buckets

In our example, data is bucketed by day. To return "the 100 newest events for a tenant across **7 days**", you cannot simply set `eventDay` to null and reuse one `CassandraScrollPosition`.

A workable design:

```mermaid
flowchart TD
    A["Multi-day timeline request"] --> B["Select day partitions to read"]
    B --> C["Per partition: separate query + separate paging state"]
    C --> D["Merge candidates by event time / tie-breaker"]
    D --> E["Return bounded combined window"]
    E --> F["App cursor tracks per-partition positions"]
```

The application must:

- Cap the number of days/buckets and concurrent queries.
- Track paging state **separately for each partition query**.
- Merge using a global order with an unambiguous tie-breaker.
- Never pass partition A's paging state to resume partition B.
- Bind the cursor to the requested date set and tenant permissions.

If this is a critical API, consider a **multi-day timeline read table** with a more suitable bucket size instead of fanning out across many partitions on every scroll. Choosing tables is a data-modeling decision, not a choice between `Window` and `Slice`.

## 20. LIMIT, page size, and Window size are not identical

Three settings are often conflated:

| Mechanism | Scope | What to remember |
| --- | --- | --- |
| CQL `LIMIT 100` | Max rows for **one SELECT statement** | Not a page count; may still scan tombstones before returning live rows |
| Driver `setPageSize(20)` | Target rows per **fetch page** | One query can still have subsequent pages |
| Repository `Limit.of(20)` in scrolling methods | Caps step results per Spring Data API | Exact CQL and paging-state generation depend on module/version |
| `Window<T>` | Batch of elements plus continuation info | Does not imply exactly one network round trip in every config |

When scrolling relies on paging state, resume using **the position returned by the framework**, never by multiplying `limit * pageIndex`.

### Can you raise Limit on the next page?

Do not arbitrarily vary window size between requests when reusing a cursor signed under an older query shape/limit. Paging state validity ties to query/execution options; **freeze window size in the cursor contract** or prove safe changes via integration tests on your driver/version.

**A cursor created for a query with a specific `LIMIT` is not a license to swap `LIMIT` mid-stream.**

## 21. Performance and safety bounds

An app fetching 20 rows at a time issues more round trips when datasets are huge. Conversely, a 10,000-row window spikes heap, network, and response latency.

Factors to measure:

| Metric | Question |
| --- | --- |
| Latency p50/p95/p99 | How long does each window take to return? |
| Rows / bytes per window | Do rows carry large payload, UDT, or tuple columns? |
| QPS per tenant/partition | Is a hot tenant/day overloading the same replicas? |
| Tombstones scanned | Does `LIMIT 20` scan many deletes/TTLs before finding 20 live rows? |
| Timeouts / retries | Are continuation retries amplifying load? |
| In-flight requests | Is a job coordinating too many parallel windows? |
| App CPU / GC | Are converters/projections allocating huge objects? |
| Node compaction / I/O | Does the dataset have excessive mutations/deletes? |

**Specifically:** `Window` does not solve hot partitions. If one tenant/day receives too many events, revisit hourly buckets or workload partitioning; scrolling only **bounds how many results the client processes per step**.

### Example limits for an HTTP API

- Max **50 rows** per scroll fetch.
- Do not query across more than **7 day buckets** in a single call.
- Expire cursors after a short, system-defined interval.
- Rate-limit per tenant and bound concurrent in-flight requests.
- Select only required projection fields to shrink payloads.

These thresholds are **not universal Cassandra defaults**; benchmark against representative data, partition sizes, and your project's SLAs.

## 22. Checking version support: deployment checklist

Before adopting repository scrolling code, verify:

1. Is **Spring Data Cassandra** on branch **4.2+**?
2. Does **Spring Data Commons** provide compatible `Window`, `ScrollPosition`, and `Limit`?
3. Does IDE/JavaDoc contain `org.springframework.data.cassandra.core.query.CassandraScrollPosition`?
4. Does the class expose `initial()`, `of(ByteBuffer)`, `isInitial()`, and `getPagingState()`?
5. If using `of(PagingState)`, is the version **5.0+**?
6. Does the repository accept `Window<T> findBy...(CassandraScrollPosition, Limit)`?
7. Does the query supply the **complete partition key** and matching clustering order?
8. Did you test window 1 -> `positionAt(last)` -> window 2 with zero duplicates or gaps on static data?
9. Do you handle **empty windows**, the final window, invalid cursors, and client retries?
10. Do integration tests run against the **actual schema, driver, and Cassandra cluster** used by the app?
11. Did you verify whether **Spring Boot's BOM** has dependency overrides?
12. If an older module lacks scrolling, did you choose `Slice`/`CassandraPageRequest` or a driver fallback?

### Upgrade decision table

| Scenario | Choice |
| --- | --- |
| Project is on Spring Data Cassandra 4.1 or earlier | Lacks `CassandraScrollPosition`; use `Slice`/`CassandraPageRequest` or driver |
| Project is on Cassandra 4.2+ and needs forward scroll in one partition | Use `Window` + `CassandraScrollPosition` once integration tests pass |
| Project uses `Slice` stably with no need to change APIs | Keep `Slice`; do not upgrade solely for a new name |
| Need driver-level async reads with custom backpressure | Evaluate async/reactive APIs or `CqlSession` |
| Want to jump to page 5000 by offset | Revisit API requirements; native Cassandra paging does not support random jumps |
| Cursors must outlive multiple migrations | Consider business keysets/checkpoints rather than holding raw paging state long-term |

## 23. Fallback when CassandraScrollPosition is unavailable

If your resolved dependency **lacks `CassandraScrollPosition`**, you **cannot merely import something from Spring Data Commons** to gain Cassandra-specific scrolling. Options:

**Option A — Repository `Slice` + `CassandraPageRequest`:** suits older Spring Data Cassandra projects whose pagination API is already available.

**Option B — Java Driver 4.x:** use a Spring-managed `CqlSession`, a prepared statement with the full partition key, and extract/resume paging state via driver APIs.

Driver example **reading pages asynchronously**:

```java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

BoundStatement statement = prepared.bind(tenantId, day)
        .setPageSize(20);

CompletionStage<AsyncResultSet> stage =
        session.executeAsync(statement);

stage.thenCompose(page -> {
    for (Row row : page.currentPage()) {
        // Map row to DTO, bounding memory/bytes.
    }
    if (page.hasMorePages()) {
        return page.fetchNextPage();
    }
    return java.util.concurrent.CompletableFuture.completedFuture(page);
});
```

This snippet illustrates only **fetching the first page and one follow-up page**; traversing a full result set requires bounded async orchestration plus error and cancellation handling. Never write unbounded async recursion in an HTTP endpoint. The driver still relies on **paging state**, not arbitrary offsets.

**Option C — Keyset cursor:** when schema/clustering fits and durable business bookmarks are needed, write clustering-key range queries with tie-breakers and bounds.

**Avoid:** blindly downgrading/upgrading `spring-data-cassandra` without checking compatibility; forcing `OffsetScrollPosition` onto Cassandra; or using `ALLOW FILTERING` as a fallback for unkeyed queries.

## 24. Common pitfalls

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| IDE cannot find `CassandraScrollPosition` | Spring Data Cassandra **before 4.2** or wrong dependency | Check resolved version/BOM; use fallback |
| `ScrollPosition` exists, yet Cassandra repository rejects it | Commons provides generic API, but module lacks signature support | Use matching `CassandraScrollPosition`/version |
| `getPagingState()` throws immediately on first call | Called on `initial()` | Read bytes only from continuation positions |
| Tenant A's cursor accepted for Tenant B | Token not bound to permissions/partition | Sign tokens; verify tenant and query context |
| Page 2 cursor rejected | Query, filter, sort, schema, or driver context changed | Restart cleanly; enforce cursor contract |
| Duplicates/gaps when data mutates | Expecting snapshot semantics Cassandra does not provide | Use watermarks, idempotency, keysets, or checkpoints if needed |
| `Window` returns empty | Partition has no rows or traversal finished | Stop cleanly without calling `positionAt(-1)` |
| `positionAt(...)` gives wrong position | Wrong index/cast or used on a different window | Use the position of **the last element in the returned window** and test |
| Scrolling query omits `event_day` | Incomplete composite partition key | Supply full partition key; avoid filtering workarounds |
| Oversized page causes OOM | Unbounded window size and heavy payload | Cap rows/bytes; use narrow projections |
| Scrolling by `event_type` is slow | Regular column lacks a valid access path | Design query-driven table or suitable index |
| App asks directly for page 1000 | Confused paging state with `OFFSET` | Redesign for forward cursors or different UX |
| Cursors break across deploys | Missing version/expiry/rollback strategy | Version cursors and allow clean restarts |
| Error calling `of(PagingState)` on 4.5 | Overload was added in 5.0 | Use `of(ByteBuffer)` on 4.x versions |

## 25. Practice exercise: reading multiple windows safely

**Step 1 — Create the table** `tenant_events_by_day` as in Section 5 inside a practice keyspace with appropriate replication.

**Step 2 — Insert at least 55 events** for one `tenant_id`/`event_day`. Use distinct `occurred_at` timestamps for easy order verification and valid `event_id` UUIDs per row.

**Step 3 — Verify key-based CQL:**

```sql
SELECT tenant_id, event_day, occurred_at, event_id, event_type
FROM tenant_events_by_day
WHERE tenant_id = 5e039fd0-19a2-4be5-a60c-d104b6fae7c1
  AND event_day = '2026-11-25';
```

**Step 4 — Confirm version** of `spring-data-cassandra` includes `CassandraScrollPosition` (4.2+). If absent, practice `Slice` first rather than importing a non-existent class.

**Step 5 — Fetch the first window** with `CassandraScrollPosition.initial()` and `Limit.of(20)`; record row count, first/last IDs, and `isLast()`.

**Step 6 — Fetch the next window** from `window.positionAt(window.size() - 1)`, cast to the Cassandra-specific position per API, and pass **the exact same tenant, day, limit, and sort**. Repeat until exhausted (up to the exercise's window cap).

**Step 7 — Verify results:** on static data, concatenate the read IDs and compare against the seeded dataset: zero duplicates, zero omissions, exact clustering order, and proper handling when the final window holds fewer than 20 rows.

**Step 8 — Check the initial position:** confirm `CassandraScrollPosition.initial().isInitial()` is true, and never call `getPagingState()` before a continuation exists.

**Step 9 — Test invalid cursors:** keep a cursor for tenant/day A and pass it with tenant/day B in a test environment. Production applications must reject this at the **cursor validation** layer before hitting the database, without waiting for driver errors.

**Step 10 — Test mutating data:** insert a new event between window 1 and window 2; observe that native scrolling does not promise an immutable snapshot, and discuss watermark/idempotency strategies.

**Step 11 — Compare projections:** read the full entity with `payload` vs. a query selecting only summary columns; measure bytes and latency with identical window size and data.

**Step 12 — Fallback:** repeat part of the exercise with `Slice`/`CassandraPageRequest` or the Java Driver, verifying offset-free continuation semantics.

## 26. Self-check questions

**Question 1.** Starting from which Spring Data Cassandra branch does `CassandraScrollPosition` appear?

<details>
<summary>Suggested answer</summary>

Per the JavaDoc, **Since: 4.2**. If a project uses 4.1 or earlier, you cannot assume this class or repository scrolling API exists.
</details>

**Question 2.** Can `ScrollPosition.offset(1000)` replace `CassandraScrollPosition` to fetch page 1000?

<details>
<summary>Suggested answer</summary>

No. Cassandra scrolling relies on paging state. Reaching deep positions requires stepping through preceding chunks or designing a different query/cursor; there is no efficient offset jump as if counting rows client-side.
</details>

**Question 3.** Can `getPagingState()` be called on `initial()`?

<details>
<summary>Suggested answer</summary>

No. The initial position holds no paging state; calling `getPagingState()` on `initial()` throws `IllegalStateException`. Only extract bytes from continuation positions.
</details>

**Question 4.** A `Window<T>` returns 20 rows; to read further, should you use `ScrollPosition.offset(20)` or a position from `Window`?

<details>
<summary>Suggested answer</summary>

Use `window.positionAt(window.size() - 1)` per Spring Data's scrolling contract, and pass that Cassandra-specific position into the next call. Never add row counts manually to synthesize paging state.
</details>

**Question 5.** Can Tenant A's cursor be reused to read Tenant B?

<details>
<summary>Suggested answer</summary>

No. Bind cursors to tenant permissions, partition key, query shape, and version, and authorize every request. Raw paging state is not proof of access rights.
</details>

**Question 6.** Why should scrolling and projections be used together?

<details>
<summary>Suggested answer</summary>

Scrolling bounds how many rows are processed per step; projections shrink the columns and bytes transferred and decoded. The two mechanisms optimize orthogonal dimensions of payload size.
</details>

**Question 7.** If Spring Data Commons has `Window`, is that enough for Spring Data Cassandra 4.1 to support `CassandraScrollPosition`?

<details>
<summary>Suggested answer</summary>

No. Commons provides generic abstractions; Cassandra-specific implementations and method binding must be supported by the Cassandra module itself. `CassandraScrollPosition` was added in 4.2.
</details>

**Question 8.** Do `CassandraScrollPosition.of(PagingState)` and `of(ByteBuffer)` share the same version requirement?

<details>
<summary>Suggested answer</summary>

No. `of(ByteBuffer)` is available in 4.2+, whereas the `of(PagingState)` overload is documented as **Since: 5.0**. Match your code to the exact version in use.
</details>

**Question 9.** Can all received windows be treated as a single consistent snapshot even if rows are inserted or deleted between calls?

<details>
<summary>Suggested answer</summary>

No. Paging state does not provide a long-lived snapshot transaction. When stable datasets are required, use watermarks, deterministic sort keys, checkpoints/idempotency, or a dedicated mechanism.
</details>

**Question 10.** To build a 7-day timeline of newest events, can a single `CassandraScrollPosition` simply continue sequentially across each day?

<details>
<summary>Suggested answer</summary>

Not directly. Each day/partition is a distinct query with its own paging state. Returning a combined timeline requires bounded fan-out with proper merging/composite cursors, or a table designed for multi-day timeline queries.
</details>

## 27. Key takeaways

- **`CassandraScrollPosition` is Cassandra's paging-state-backed scroll position**, not `OFFSET` or Spring Data Commons keyset scrolling.
- **Version requirements:** JavaDoc states **Since: Spring Data Cassandra 4.2**; `initial()` and `of(ByteBuffer)` apply from that branch onward. `of(PagingState)` was added in **5.0**.
- For repositories supporting scrolling, the primary signature pattern is **`Window<T> findBy...(CassandraScrollPosition position, Limit limit)`**.
- **Start with `CassandraScrollPosition.initial()`**; while more data remains, resume using the position from **`Window.positionAt(lastIndex)`**, never computing offsets manually.
- **`Window` differs from `Slice`/`CassandraPageRequest`**, though both use Cassandra's paging mechanics and support only **forward traversal**.
- **`getPagingState()` on the initial position is invalid**. Paging state consists of opaque bytes that must stay bound to query/tenant/version and be protected inside HTTP cursors.
- **Projections shrink row width; scrolling bounds rows per step.** Pair both with valid partition keys, limits, and concurrency caps.
- **No automatic snapshots and no free global cursors across partitions.** Long-lived or strict accuracy requirements call for watermarks, checkpoints, keysets, or separate tables.
- **Before deploying to production:** verify resolved dependencies, test two consecutive windows, empty/final windows, cursor compatibility, and performance on representative data.

### References

- [Spring Data Cassandra – Cassandra-specific Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra 4.5 – CassandraScrollPosition JavaDoc (Since 4.2)](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/query/CassandraScrollPosition.html)
- [Spring Data Cassandra 5.0 – CassandraScrollPosition JavaDoc](https://www.springframework.org/spring-data/cassandra/reference/5.0/api/java/org/springframework/data/cassandra/core/query/CassandraScrollPosition.html)
- [Spring Data Cassandra – CassandraPageRequest JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/query/CassandraPageRequest.html)
- [Spring Data Commons – Scrolling](https://docs.spring.io/spring-data/commons/reference/repositories/scrolling.html)
- [Spring Data Cassandra – Object mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Apache Cassandra Java Driver – Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/)
- [Apache Cassandra – Data modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
