# slice, stream, and Incremental Result Processing

When a **Spring Data Cassandra** application needs to display an order list or process a large number of events, the simplest option is calling `CassandraTemplate.select(...)` and receiving a `List<T>`. That works well when the result set is guaranteed to be small. However, if a partition holds thousands or millions of rows, attempting to fetch everything into memory increases latency, consumes RAM, and places unnecessary load on Cassandra.

**`slice`** and **`stream`** organize incremental result reading at the application layer. They do not turn Cassandra into a database with cheap `OFFSET` pagination like traditional SQL. Cassandra still reads by **partition key**, scans **clustering columns**, transfers data in pages managed by the Java Driver, and acknowledges results according to the request's **consistency level**.

This lesson belongs to the **CassandraTemplate** chapter. The focus is understanding the differences among `Slice<T>`, `Stream<T>`, driver paging, and `LIMIT`; writing suitable queries; processing each page or entity without exhausting resources; and handling risks when data changes between reads.

> **Goal:** Choose `slice` when returning a page with the ability to load the next page; choose `stream` when sequentially processing entities from a query; use `select` to fetch all results only when the result set is safely bounded.

## 1. Why Process Result Sets Incrementally?

Suppose a service has two requirements:

1. An order history screen displays the **25 newest orders**, and the user clicks "Load more" to fetch additional items.
2. An internal job processes all orders for **one month** for reconciliation, without holding every order in memory at once.

If both features run:

```java
List<OrderEvent> events =
    cassandraTemplate.select(query, OrderEvent.class);
```

the program risks materializing the entire result set into a collection, especially if the query is unbounded or lacks a suitable paging strategy.

For the first requirement, we want **`Slice<OrderEvent>`**: a small chunk of entities plus metadata indicating whether more can be read.

For the second requirement, we can consider **`Stream<OrderEvent>`**: consuming entities one by one from the query without collecting everything into a `List`, while still bounding read scope and resources.

| Concept | Returns | Purpose | What It Does Not Guarantee Automatically |
| --- | --- | --- | --- |
| `select(...)` | Typically `List<T>` on the template API | Read a small, bounded result set | Memory efficiency on very large datasets |
| `slice(...)` | `Slice<T>` | Return one page of results and advance to the next | Exact total page count or arbitrary page jumping |
| `stream(...)` | `Stream<T>` | Process entities sequentially/lazily as a stream | Making unbounded queries safe, or built-in checkpointing |
| Driver paging | Data pages fetched on demand | Control how much data is returned per network fetch | Changing partition keys or creating a full snapshot |
| `LIMIT N` | Caps total rows returned by a query | Bound logical row count in one query | "Page N" syntax or equivalence to page size |

Depending on your Spring Data Cassandra version, exact method signatures on template/query APIs may differ. In this lesson, Spring examples follow common API idioms; before putting code into production, verify exact signatures against your project dependency and run integration tests against real Cassandra.

## 2. How Results Flow from Cassandra to Java

```mermaid
flowchart TD
    A["Service calls CassandraTemplate"]
    B["CQL query by partition key"]
    C["Cassandra Java Driver"]
    D["Coordinator & replicas"]
    E["CQL rows / driver pages"]
    F["MappingCassandraConverter"]
    G{"Consumption style?"}
    H["Slice: entities of one page"]
    I["Stream: iterate entities sequentially"]
    J["Select: materialized collection"]
    A --> B --> C --> D
    D --> E --> F --> G
    G --> H
    G --> I
    G --> J
```

From this flow, distinguish three layers:

- **Storage / CQL:** Cassandra locates partitions and rows matching `WHERE`, clustering order, and schema capabilities.
- **Driver:** Manages requests, fetches pages, handles basic value mapping and continuation state, and applies timeouts, retries, and routing policies.
- **Spring Data:** `CassandraTemplate` converts rows into Java entities, presenting them as `List`, `Slice`, or `Stream` per the invoked API.

Every application-level result remains subject to the physical schema. Creating a `Slice` does not enable arbitrary filtering on regular columns unsupported by Cassandra; creating a `Stream` does not globally sort across multiple partitions.

### Three Easily Confused "Chunk" Terms

| Term | Level | Explanation |
| --- | --- | --- |
| **Partition** | Storage model | Group of rows sharing a partition key; replicated across replicas |
| **Driver page** | Data transport | Number of rows the driver requests/fetches per network round-trip |
| **Slice** | Application API | Portion of results returned by Spring Data for one view/processing step |

One partition may span **multiple driver pages**. One API slice usually presents **one business page**. Driver page size, `LIMIT`, and slice size can interact, yet **they are not the same concept**.

## 3. Query-Driven Table Design Before Paging

Example feature: "Customer views recent order events within a month, sorted newest first."

A table designed for that exact query:

```sql
CREATE TABLE IF NOT EXISTS orders_ks.order_events_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    bucket_month text,
    event_time timestamp,
    event_id uuid,
    order_id uuid,
    event_type text,
    description text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

Explanation:

1. `(tenant_id, customer_id, bucket_month)` is the **composite partition key**. This defines the read scope of each request.
2. `event_time` and `event_id` are **clustering columns**; Cassandra maintains ordering across rows **within the same partition**.
3. `event_id` acts as a tie-breaker when multiple events share the same `event_time`.
4. `order_id`, `event_type`, and `description` are data columns, not arbitrary filter/sort keys.
5. `bucket_month` prevents accumulating years of history into a single partition, though partition sizes and hot partitions must still be evaluated on real data.

Sample query:

```sql
SELECT tenant_id, customer_id, bucket_month,
       event_time, event_id, order_id, event_type, description
FROM orders_ks.order_events_by_customer_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND customer_id = 22222222-2222-2222-2222-222222222222
  AND bucket_month = '2026-11'
LIMIT 25;
```

Cassandra can read the newest events **within the specified partition** using the default clustering order. When data spans multiple months, this is not a "25 newest events across all history" query across partitions.

**Note:** `LIMIT 25` caps the query's total row count. With CQL pagination, accessing rows beyond what was already read requires **paging state/cursors and suitable query design**, not re-running the same query with a non-existent `OFFSET`.

## 4. Entity Mapping for CassandraTemplate

The Java examples below assume an `OrderEvent` entity mapping the table above. Illustrative key structure:

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class OrderEventKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "customer_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "bucket_month",
        ordinal = 2,
        type = PrimaryKeyType.PARTITIONED
    )
    private String bucketMonth;

    @PrimaryKeyColumn(
        name = "event_time",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant eventTime;

    @PrimaryKeyColumn(
        name = "event_id",
        ordinal = 4,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private UUID eventId;

    // Constructor, accessors, equals/hashCode per project conventions.
}
```

Illustrative entity:

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_events_by_customer_month")
public class OrderEvent {

    @PrimaryKey
    private OrderEventKey key;

    @Column("order_id")
    private UUID orderId;

    @Column("event_type")
    private String eventType;

    @Column("description")
    private String description;

    // Constructor and getters/setters per project conventions.
}
```

This mapping is intentionally condensed to focus on incremental reading; add accessors/constructors and configuration appropriate for your actual Spring Data Cassandra version. For immutable entities, use a persistence constructor and `@PersistenceCreator` providing all read properties.

**Mapping matters for slice/stream:** every fetched row must materialize cleanly into the entity. A column, converter, or constructor error on a single row can throw an exception during page loading or stream iteration. Using `Stream` does not bypass mapping errors.

## 5. CassandraTemplate.select: When Is It Good Enough?

A short query guaranteed to return few rows:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query query = Query.query(
    Criteria.where("tenant_id").is(tenantId)
        .and("customer_id").is(customerId)
        .and("bucket_month").is("2026-11")
).limit(25);

List<OrderEvent> events =
    cassandraTemplate.select(query, OrderEvent.class);
```

This example uses CQL column names in criteria, full partition keys, and an explicit limit. Verify exact `Query` chaining and API signatures for your version, though the **intent** is clear: fetch at most 25 rows in that partition.

`select` is a simple choice when:

- Data is already bounded by predicates and a realistic `LIMIT`.
- The API needs only a small set with no "load next page" requirement.
- The service wants a materialized `List` to pass onward within the same request.
- There is no need to retain paging state.

Avoid unbounded `select` calls to read years of history or export large datasets. Even though the driver fetches pages at the network layer, building a single `List` still occupies memory proportional to the total entity count.

## 6. What Is Slice and How Does It Differ from Page?

In Spring Data Commons, `Slice<T>` represents **a chunk of content** along with basic navigation metadata—specifically whether a next slice exists.

`Page<T>` is typically associated with **total element count** and **total page count**. In Cassandra, computing the exact total row count of a large query can be prohibitively expensive or lack an efficient access path. Thus, for "Load more" screens, `Slice<T>` usually fits better than "Page 1 of 4,382."

| Concept | `Slice<T>` | `Page<T>` |
| --- | --- | --- |
| Entity list for current chunk | Yes | Yes |
| Navigation to next chunk | Available via `hasNext`/`nextPageable` | Available depending on implementation |
| Exact total row count | **Not part of Slice's contract** | Typically a property of `Page` |
| Direct jump to page N | Not guaranteed cheap in Cassandra | Do not assume feasible with Cassandra |
| "Infinite scroll" / "Load more" | Well-suited | Usually overkill |
| Requires `COUNT(*)` per request | No | May require counting or separate pre-aggregation |

**Key point:** `Slice` is not "a Java list sliced via `subList(...)` after loading everything." Slicing is meaningful only when **the query fetches only what is needed** and retains continuation info from Cassandra/the driver.

## 7. Reading a Slice with CassandraTemplate

Conceptual example using a template API supporting `slice(Query, Class<T>)` and `CassandraPageRequest`:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.domain.Slice;

CassandraPageRequest firstPage =
    CassandraPageRequest.first(25);

Query query = Query.query(
    Criteria.where("tenant_id").is(tenantId)
        .and("customer_id").is(customerId)
        .and("bucket_month").is("2026-11")
).pageRequest(firstPage);

Slice<OrderEvent> slice =
    cassandraTemplate.slice(query, OrderEvent.class);
```

*This demonstrates the API pattern in Spring Data Cassandra versions supporting `CassandraPageRequest` and `Query.pageRequest(...)`. Method names, packages, page request types, and page state configuration can vary across releases; check the JavaDocs/IDE for your running version and run integration tests before adopting in a project.*

After receiving `Slice`, process the chunk:

```java
List<OrderEvent> content = slice.getContent();

boolean hasNext = slice.hasNext();

// If the API version returns a Pageable for the next page:
if (hasNext) {
    var nextPageable = slice.nextPageable();
    // Use nextPageable on the next query with the exact same filters.
}
```

Frontend APIs typically return items plus a **cursor** for the next page. Do not serialize Spring Data's `Slice` object directly to JSON if its structure is unstable for clients or leaks unnecessary technical details.

### Subsequent Pages Must Keep the Exact Same Query

To fetch the next page, all of the following must match:

1. Keyspace and table.
2. Partition key and `WHERE` predicates.
3. Clustering order and sort direction.
4. Query parameters, time bounds, and any additional filters.
5. Matching page size / paging state mechanism.
6. Authorized user/tenant context.

If the user changes month, sort order, or filters, start from the **first page of the new query**; never reuse an old paging state.

## 8. Paging State: A Continuation Token, Not a Page Number

The Cassandra Java Driver supports pagination via **paging state**. This is an opaque state token letting the driver resume reading results of a query from where it left off.

```mermaid
sequenceDiagram
    participant U as Frontend
    participant S as Service
    participant T as CassandraTemplate / Driver
    participant C as Cassandra

    U->>S: GET events?month=2026-11
    S->>T: Query + page size
    T->>C: SELECT within partition
    C-->>T: Page 1 + paging state
    T-->>S: Slice 1
    S-->>U: items + nextCursor

    U->>S: GET events?month=2026-11&cursor=...
    S->>T: Same query + paging state
    T->>C: Continue SELECT
    C-->>T: Page 2 + paging state
    T-->>S: Slice 2
    S-->>U: items + nextCursor
```

The diagram depicts the **conceptual protocol**. How Spring Data exposes paging state via `CassandraPageRequest` or `Slice.nextPageable()` varies by version. Never assume an arbitrary SQL-style `Pageable` can jump to an arbitrary offset in Cassandra.

### Why Not Use OFFSET?

In SQL, some applications write:

```sql
-- Relational SQL-style syntax, not valid for the example Cassandra table:
SELECT *
FROM orders
ORDER BY created_at DESC
OFFSET 50000
LIMIT 25;
```

CQL **does not have general `OFFSET N` pagination** like the relational query above. To get "page 2," use paging state or a business cursor based on clustering keys. To reach "page 2,000," never silently read and discard 1,999 pages just to support numbered page UI.

### Protecting Cursors in the API

Paging state may embed internal driver/query state and **is not an authorization token**. When exposing it to a frontend:

- Never trust a client-supplied cursor to grant access to an arbitrary tenant.
- Bind the cursor to user/tenant, query type, filters, sort order, and expiration per service design.
- Never decode or tamper with an opaque token to synthesize offsets.
- Never log cursors or raw queries containing sensitive data to public systems.
- Consider encrypting/signing or storing references server-side depending on your API architecture and threat model.
- Handle invalid or expired cursors as controlled request errors without leaking internal exceptions.

An API can return `nextCursor: null` when no more pages remain, while verifying `hasNext` semantics in your library version.

## 9. Limit, Page Size, and Actual Entities Received

Three distinct quantities:

| Term | Example | Meaning |
| --- | --- | --- |
| **CQL `LIMIT`** | `LIMIT 100` | Caps total rows returned by **that logical query** |
| **Driver page size** | 25 rows/fetch (target) | Page chunk size requested by the driver when fetching results |
| **Slice content size** | 25 entities | Number of entities returned for one chunk at the Spring Data layer |

Do not set `LIMIT 25` and expect to fetch page 2 of **the entire history** via paging state: the query itself capped total results at 25 rows. Instead, use a safely bounded query, appropriate page size, and your version's slice/paging API. You can apply a larger overall business cap, understanding it bounds the entire dataset read across pages.

**Page size is a fetch target hint, not a guarantee that every page has that exact row count**: end-of-partition, query limits, errors, or driver mechanics can change actual row counts. When rows are deleted or TTL-expired, or filtering applies, verify behavior on your Cassandra version.

### FAQ: Do LIMIT and PageRequest Stack?

If a `Query` specifies both `limit(...)` and paging configuration, combined semantics depend on how Spring Data builds the statement and how the driver executes it. Never combine both on guesswork assuming `limit` applies per page. Inspect the generated CQL and test multi-page loads to prevent premature truncation.

## 10. What Is Stream and When Should You Choose It?

Java's `Stream<T>` allows sequential element processing without necessarily holding everything in a `List<T>`. In supporting Spring Data Cassandra APIs, `CassandraTemplate.stream(Query, Class<T>)` returns a stream of mapped entities from the query results.

Example processing a customer's events for a month:

```java
import java.util.stream.Stream;

import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query query = Query.query(
    Criteria.where("tenant_id").is(tenantId)
        .and("customer_id").is(customerId)
        .and("bucket_month").is("2026-11")
);

try (Stream<OrderEvent> events =
         cassandraTemplate.stream(query, OrderEvent.class)) {

    events.forEach(this::processEvent);
}
```

*This example shows template `Stream` lifecycle on versions supporting this method. Verify signatures and fetch-size configuration on your running release. `processEvent` is an application-defined service method; the snippet is incomplete without declaring it.*

Key points:

- `Stream` is a **Java-layer consumption mechanism**; it does not mean the server pushes everything over a dedicated persistent snapshot connection.
- The driver typically fetches pages on demand; iteration can block on I/O. Do not infer asynchronous/non-blocking execution merely from the name `Stream`.
- Each entity still undergoes mapping and type conversion. A malformed row can throw an exception mid-stream.
- **Close the stream** per API contract; use `try-with-resources` whenever a method returns a Java `Stream` that may hold underlying resources.
- Never hold a stream open across multiple HTTP requests for an indefinite Cassandra query.
- When non-blocking pipelines with Reactive Streams backpressure are required, use **`ReactiveCassandraTemplate`** or reactive repositories—do not confuse them with Java `Stream<T>`.

### Stream Does Not Automatically Bound Row Counts

Calling:

```java
events.forEach(this::processEvent);
```

can traverse every row matching the query. On a very large partition, a job may run for a long time, trigger many page fetches, create CPU/memory pressure, and load the cluster. Define business bounds, time limits, batch checkpoints, and partitioning strategies.

Java `stream.limit(100)` only restricts elements **consumed by the application from the stream**; it does not replace CQL `LIMIT`/page size/range predicates or guarantee server read cost equals 100 rows. Prefer queries with explicit partition keys and clustering ranges.

## 11. How Do Slice and Stream Differ in Real APIs?

| Criterion | `slice` | `stream` |
| --- | --- | --- |
| Processing unit in service | One **chunk** of results, often mapped to a response | One entity at a time within a single traversal |
| Metadata to load next page | May provide `hasNext`/`nextPageable` | Does not supply a business cursor for subsequent requests |
| Fits HTTP "Load more" | **Yes** | Usually not the primary choice |
| Fits single-run batch jobs | Yes, if the job loops page by page | Yes, if bounds and lifecycle are well defined |
| Java memory | Proportional to current chunk and mapping | Often lower than a huge `List`, though driver buffers still exist |
| Checkpoint / restartability | Can record state per page | Requires explicit custom checkpointing |
| Resource lifecycle | Scoped to slice fetch | Must close/release stream when finished |
| Mid-stream failures | Fails while loading current chunk | Failure may occur after some elements were already processed |
| Multi-page snapshot | Not by default | Not by default |
| Transactions / atomicity | No | No |

**Rule of thumb:** UI with a "load more" button → prefer `Slice`/cursor. Sequential single-pass job → consider `Stream`. Large job needing safe restarts → usually prefer **page/bucket loops with checkpoints** over one long-lived stream.

## 12. Page-by-Page Processing with Checkpoints

Suppose a job computes aggregates or sends records across many pages to an external system. Avoid writing just `stream.forEach(...)` if the job can be interrupted and must resume from where it stopped.

High-level design:

```text
1. Identify tenant_id, customer_id, bucket_month, and query version.
2. Read the first Slice.
3. Process each entity in the Slice with an idempotency key for side effects.
4. Only after processing succeeds, persist the checkpoint for the next chunk.
5. Read the next Slice with the exact query + paging state.
6. Repeat until no pages remain or job bounds are reached.
7. Mark job COMPLETED, record metrics, and log safely.
```

Pseudocode:

```java
Pageable request = firstPageable();
while (true) {
    Slice<OrderEvent> slice = loadSlice(
        tenantId, customerId, month, request
    );

    for (OrderEvent event : slice.getContent()) {
        processIdempotently(event);
    }

    if (!slice.hasNext()) {
        markJobComplete();
        break;
    }

    request = slice.nextPageable();
    saveCheckpoint(request);
}
```

`firstPageable`, `loadSlice`, `processIdempotently`, `saveCheckpoint`, and `markJobComplete` are **application-level abstractions**, not built-in Spring Data Cassandra methods. Ensure checkpoints remain compatible with your library's paging state and identical query filters/versions.

### Checkpoint Before or After Side Effects?

- Checkpointing **before** emitting side effects risks skipping an entity if the job crashes after checkpointing but before processing.
- Checkpointing **after** emitting side effects risks duplicate processing if it crashes after the side effect but before saving the checkpoint.
- Therefore, pair checkpoints with an **idempotency key** or deduplication at the downstream receiver—not a cursor alone.

An example idempotency key could combine `tenant_id + event_id + operation_version`. The key must be deterministic and tied to the business action, not a transient page index.

## 13. Handling Incremental Results Across Multiple Buckets/Partitions

The schema at the start of this lesson partitions by `bucket_month`. If a screen needs three months of history, you cannot use a single `Slice` with `bucket_month = '2026-11'` to return October and September data.

Two approaches:

1. **Sequential by bucket:** Read the newest month completely, then move to the prior month. Works cleanly when clustering order is descending time and buckets do not overlap in time.
2. **Merge multiple sources:** When partitions/buckets have overlapping time ranges, track separate cursors and merge results by sort key.

```mermaid
flowchart TD
    A["Request: 3-month history"]
    B["Bucket 2026-11"]
    C["Bucket 2026-10"]
    D["Bucket 2026-09"]
    E["Service coordinates pages and cursors"]
    F["Response: up to 25 sorted events"]
    A --> E
    E --> B
    E --> C
    E --> D
    B --> E
    C --> E
    D --> E
    E --> F
```

The diagram does not mean reading all three buckets concurrently on every request; issue the **minimum number of requests** needed to fill the requested page.

When crossing between partitions, never reuse the previous partition's paging state for the next partition. A business cursor in this case can include **the current bucket + the paging state for that bucket's query**, with scope and version validation.

### No Free Global Ordering

Cassandra sorts by clustering columns **within a single partition**. Adding `ORDER BY` does not merge ordering across all partitions in the cluster. If "globally sorted orders across all customers by date" is a core product requirement, design a suitable read model/index/analytics pipeline instead of merely swapping `slice` for `stream`.

## 14. Data Changing Between Pages: Is There a Snapshot?

Suppose at time T1, a user loads the first page of the 25 newest events. Before loading page 2 at T2, a new event is written to the same partition or an older event is deleted.

**There is no guarantee that two reads form an immutable snapshot.** Position-based paging state does not turn Cassandra into a multi-request MVCC snapshot.

Effects to account for:

- Newly inserted events prior to the read position may not appear in later pages of that browse session.
- Deleted or TTL-expired rows may disappear mid-pagination.
- If clustering keys or sort attributes change via insert-new/delete-old patterns, duplicates or gaps can appear across pages.
- Reads across replicas/DCs may observe un-converged data depending on consistency level and network conditions.

For an activity timeline UI, an "evolving list" is often acceptable. When business rules require a fixed audit snapshot, build **explicit data cutoffs, closing workflows, immutable records, or snapshot-backed aggregates**.

### Clustering-Key Cursors as an Alternative

Instead of driver paging state, an application can define a cursor holding the last returned `event_time` and `event_id`, then issue a schema-compatible CQL condition to fetch the next page.

Advantages:

- The cursor reflects a **business position**, often easier to reason about than an internal paging token.
- You can decide explicitly how to handle new inserts before or after the cursor.

However, with two clustering columns in `DESC` order, CQL predicates must follow Cassandra's tuple/range rules properly; you cannot simplify to `event_time < lastTime` when multiple events share the same timestamp, as that skips rows. Write queries aligned with your CQL version and test with duplicate timestamps.

## 15. Consistency Level and Paging: Two Orthogonal Axes

Cassandra uses replication factor and consistency level to determine how many replicas must acknowledge a request. Paging governs returning data **in chunks**.

Assume a keyspace with RF = 3 in `dc_hcm`, and the service uses `LOCAL_QUORUM`:

\[
\text{LOCAL\_QUORUM} = \left\lfloor \frac{3}{2} \right\rfloor + 1 = 2
\]

This states that the coordinator requires sufficient local acknowledgments per policy. It **does not** mean each page involves 2 replicas or that all pages read from the same snapshot.

| Question | Related Decision |
| --- | --- |
| Where does a partition live? | Partition key + token + replication strategy |
| How many replicas must acknowledge? | Consistency level |
| Along which axis is data sorted? | Clustering key/order within the partition |
| How many rows are read per page? | Driver page size / `CassandraPageRequest` |
| Are more pages available? | Paging state / `Slice.hasNext()` |
| Is the whole result held in Java RAM? | `select` vs. `slice` vs. `stream` |
| Is there a snapshot or exactly-once guarantee? | **Not automatic**; requires business design |

A successful first page does not guarantee the next page will not time out: nodes can fail, cluster load shifts, tokens move, or the next request hits different replica conditions. Services need retry/reconciliation policies and clear error responses.

## 16. Timeouts and Failures Mid-Processing

### Slice: Failure on a Subsequent Page

Example:

1. Page 1 returns 25 entities successfully.
2. User clicks "Load more."
3. Page 2 hits a `ReadTimeout`.
4. Page 1 is already displayed; page 2 did not complete.

Recommended handling:

- Preserve prior UI state; do not wipe already-loaded items just because one page failed.
- Allow bounded retries where appropriate using the same query/cursor.
- Distinguish invalid-cursor errors from transient Cassandra errors.
- Do not assume a read retry returns identical rows if the source changed.

### Stream: Failure After Partial Side Effects

Suppose a job uses `Stream<OrderEvent>` to send emails, write audit logs, or update read models:

```java
try (Stream<OrderEvent> events =
         cassandraTemplate.stream(query, OrderEvent.class)) {
    events.forEach(this::publishEvent);
}
```

If an error occurs after 700 events:

- The first 700 side effects have likely already occurred.
- `Stream` does not roll back side effects.
- Restarting from scratch can produce duplicates without idempotency.
- Inspecting the exception alone cannot tell you whether the last call succeeded.

For jobs with critical side effects, **checkpointed page loops** are usually easier to control than a single long-running stream. When a stream must be used, maintain stable operation IDs and idempotent handlers.

### Never Retry Infinitely

Retries must classify errors:

| Error Type | Suggested Handling |
| --- | --- |
| Transient disconnect / timeout | Bounded retry with backoff and monitoring |
| Schema / column / partition key mismatch | Fix query or migration; retries will never succeed |
| `Unauthorized` | Fix permissions or config; do not retry infinitely |
| Paging state mismatches query | Start a new paging session or return a cursor error |
| Domain data causes mapping exception | Inspect converter/constructor and the offending record |
| Overloaded cluster | Lower concurrency/page size or pause the job |
| Failure after side effects sent | Reconcile / enforce idempotency before retrying |

## 17. Stream and Resources: How to Avoid Leaks

A Java `Stream` may hold resources from the underlying data reader. Whenever the API supports closing, use `try-with-resources`.

Avoid this anti-pattern:

```java
// Discouraged example:
public Stream<OrderEvent> getEvents() {
    return cassandraTemplate.stream(query, OrderEvent.class);
}
// Callers may forget to close it and hold resources open too long.
```

Instead, bound the lifecycle within a service method:

```java
public long countMatchingInBoundedPartition(Query query) {
    try (Stream<OrderEvent> events =
             cassandraTemplate.stream(query, OrderEvent.class)) {
        return events.filter(this::matchesRule).count();
    }
}
```

*`matchesRule` is a business predicate not defined in this snippet. Naming the method "bounded" emphasizes that the query must cover a bounded read scope; this is not a recommended way to count all rows in Cassandra at scale.*

Keep in mind:

- **Stream pipelines are typically lazy**: processing occurs only when a terminal operation like `forEach`, `count`, or `collect` runs.
- Once a terminal operation runs, it may consume **multiple driver pages**.
- Do not call `parallel()` on a driver-backed stream assuming mapping, I/O, and exceptions will safely speed up.
- Never keep a stream open indefinitely across HTTP responses or past context/session closure.
- Do not force every query into a stream when workloads return only a few rows; plain `selectOne`/`select` is easier to maintain.

### Stream Is Not Reactive Streams

| Java Stream | Reactive `Flux` / `Publisher` |
| --- | --- |
| Java Stream API pipeline | Reactive Streams pipeline |
| Typically consumes synchronously when terminal op runs | Has subscriptions, backpressure, and non-blocking APIs |
| Lacks reactive protocol backpressure | Built-in backpressure semantics |
| `try-with-resources` when holding resources | Separate lifecycle, cancellation, and disposal |
| Does not change Cassandra guarantees | Also does not change Cassandra guarantees |

If a service needs thousands of concurrent non-blocking I/O requests, evaluate **`ReactiveCassandraTemplate`** and compatible reactive driver configuration; that is a distinct architectural choice, not an automatic capability of Java `Stream`.

## 18. Using CassandraTemplate to Avoid N+1 and Over-Fetching

A common anti-pattern is running a list query returning 25 IDs and then issuing 25 more queries for details—turning 25 events into **26 or more requests**.

Options to consider:

- Design the read model around the query so all displayed columns are fetched in one read.
- `SELECT` only needed columns; however, when materializing immutable entities via constructors, ensure all required constructor columns are included.
- Avoid stuffing hundreds of KB per row into a read model when the UI only displays a title; split structures appropriately.
- When multiple IDs must be looked up, use keyed access APIs, bound concurrency/ID counts, and monitor request rates.
- Never use `ALLOW FILTERING` as a substitute for proper access paths.

### Projections and Memory

Suppose each event's `description` is very large, while the screen only needs `event_time`, `event_id`, and `event_type`. A well-designed DTO/projection can reduce network transfer and mapping cost.

However, do not write `SELECT event_time, event_type` and ask the framework to instantiate a full `OrderEvent` if the entity constructor expects the partition key or extra fields. Use a projection/DTO supported by your Spring Data Cassandra version or map rows manually under an explicit contract.

## 19. Observing and Tuning Page Size

The right page size depends on row size and latency goals, not just entity counts. 25 tiny rows differ greatly from 25 rows holding large collections.

Metrics to watch:

| Metric | Meaning |
| --- | --- |
| Page size and rows/page | Data volume per fetch |
| Row size / payload bytes | Actual memory and bandwidth consumed |
| Driver request latency / p95–p99 | Latency to Cassandra |
| Pages per request/job | Total read volume |
| CPU and GC during entity mapping | Overhead of `MappingCassandraConverter` and Java processing |
| Read timeouts / unavailable | Replica, CL, network, or query issues |
| In-flight requests / pool pressure | Concurrent pressure on the driver |
| Hot partitions / partition size | Skewed read paths |
| Retry rate and invalid cursors | Pagination stability |
| Job checkpoint lag | Job recoverability |

### Page Size Tuning Process

1. Start with a query having the **exact partition key** and realistic data sizes.
2. Pick a moderate page size suited to the screen/job; do not treat example numbers as universal standards.
3. Test cases with few rows, exactly one page, multiple pages, and large partitions.
4. Measure latency, payload size, memory, and driver request counts.
5. Adjust page size in controlled steps and compare p95/p99 latency and cluster load.
6. Test under node failures or high DC latency given the application's CL.
7. Cap total data processed per request; enforce checkpoints for large jobs.

If pages are too large, the API holds many objects and responses slow down. If too small, network round-trips multiply. The sweet spot depends on your SLA and real data.

## 20. Anti-Patterns to Avoid

| Mistake | Why It Is Risky | Better Approach |
| --- | --- | --- |
| Using `select` to read years of history then calling `subList` | Loads and materializes excessive data | Use `Slice`/driver paging and bucketed queries |
| Thinking `LIMIT 25` lets you load "page 2 of all data" | `LIMIT` caps total rows of the query | Distinguish `LIMIT` from page size |
| Using `PageRequest.of(2000, 25)` like SQL OFFSET | Cassandra lacks cheap offset pagination | Use sequential paging state / cursors |
| Reusing paging state after changing month or filters | Tokens are bound to a specific query | Start at page 1 for the new query |
| Using `Stream` to hold a connection open across a user session | Streams are not meant to outlive HTTP requests | Use per-request calls and cursors |
| Failing to close `Stream` | Can leak underlying resources | Use `try-with-resources` |
| Calling `collect(toList())` on a huge `Stream` | Loads every entity back into RAM | Process incrementally or in chunks |
| Iterating a stream with side effects and no checkpoint | Mid-run crashes cause duplicates or gaps | Use page-based checkpoints + idempotency |
| Calling `parallel()` indiscriminately | Unpredictable concurrency and memory use | Use explicit concurrency and benchmarks |
| Inferring total page count from `Slice` | `Slice` does not carry exact totals | Use "Load more" UI or dedicated pre-aggregation |
| Assuming paging gives a snapshot | Data may mutate between fetches | Define freshness/cutoff semantics |
| Scanning every partition to build a latest feed | Clustering order is not global | Design a query-specific read model |
| Letting a client use another tenant's cursor | Data leakage risk | Verify scope and protect cursors |
| Raising page size to fix timeouts | Larger pages can worsen cluster load | Find the real bottleneck and re-measure |

## 21. Integration Testing for Slice and Stream

Service **unit tests** can verify cursor handling or per-entity business logic, while **integration tests** verify Spring Data, the driver, and Cassandra working together.

Prepare a test keyspace, create `order_events_by_customer_month`, insert multiple rows into **the same partition**, and add rows in another partition to ensure no cross-partition leakage.

### Minimum Test Cases

1. Empty partition: slice returns an empty list with no next page.
2. Partition smaller than page size: returns all rows and no next page.
3. Partition equal to page size: verify `hasNext` per your API/version behavior.
4. Partition spanning multiple pages: loads all rows without duplicates or gaps on static data.
5. Two rows sharing `event_time`: ordering by `event_id` is deterministic.
6. Changing `bucket_month`: old paging state is not reused.
7. Stream reading multiple pages: processes exact row count within query scope and closes resources.
8. One row with conversion failure: verify exception propagation and partial processing behavior.
9. Data mutated while loading the next page: verify documented API semantics.
10. Timeouts or node errors: service preserves processed state and retries per policy.

### Logical Slice Verification Example

```java
Slice<OrderEvent> first = loadFirstSlice(
    tenantId, customerId, "2026-11", 25
);

assertFalse(first.getContent().isEmpty());

if (first.hasNext()) {
    Slice<OrderEvent> second = loadNextSlice(
        tenantId, customerId, "2026-11",
        first.nextPageable()
    );

    // Compare EventKey values to detect duplicates or gaps
    // on fixed test data with no concurrent writes.
}
```

`loadFirstSlice` and `loadNextSlice` are **illustrative** helper methods that your test/service defines per version, not built-in API names.

### Stream Verification Example

```java
List<UUID> processed = new ArrayList<>();

try (Stream<OrderEvent> stream =
         cassandraTemplate.stream(query, OrderEvent.class)) {

    stream.forEach(event ->
        processed.add(event.getKey().getEventId()));
}

assertEquals(expectedCount, processed.size());
```

This example assumes entity accessors, `List`/`ArrayList`/`UUID`/`Stream` imports, and seeded test data. It is a test **over a partition of known size**, not a recommendation to collect all IDs of a production job into RAM.

To verify memory savings, profile with a large dataset and monitor heap/GC; simply using `Stream` in code **does not automatically prove** constant memory usage.

## 22. Designing a Paginated API for Frontends

Hypothetical endpoint:

```text
GET /customers/{customerId}/order-events
    ?month=2026-11
    &limit=25
    &cursor=...
```

Response contract:

```json
{
  "items": [
    {
      "eventId": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
      "eventTime": "2026-11-25T03:00:00Z",
      "eventType": "PAID"
    }
  ],
  "nextCursor": "opaque-token-or-null"
}
```

The JSON values are illustrative data. Contract goals:

- `items` contains only entities/DTOs verified to belong to the requested tenant, customer, and bucket.
- `nextCursor` continues **the exact same query**.
- `limit` is capped server-side; never trust arbitrary client limits.
- Display ordering follows the designed clustering order, not arbitrary field sorting.
- Expose only fields the frontend truly needs; avoid leaking internal driver metadata unnecessarily.

When no more pages remain, return `nextCursor = null`. When a cursor is invalid or out of scope, return a controlled error rather than silently applying it to another query.

## 23. When Should You Use Another Solution?

`slice` and `stream` are valuable tools, yet do not solve every problem:

| Need | Approach to Evaluate |
| --- | --- |
| Fetch top 25 in a partition by clustering | `CassandraTemplate.slice` or bounded query |
| Sequentially read a few thousand rows in a known scope | `stream` or slice loop |
| Large job needing exact crash recovery | Page/bucket loop + checkpoints + idempotency |
| System-wide feed across many partitions | Dedicated read model partitioned for the feed, or search/analytics engine |
| Total record count for UI | Dedicated counter/pre-aggregate; never run unbounded counts |
| Reading a few fields of wide rows | Targeted projection/DTO |
| Side effects requiring exactly-once | Business deduplication/idempotency beyond Slice/Stream |
| High-concurrency non-blocking reactive I/O | `ReactiveCassandraTemplate` / reactive repositories |
| Fixed snapshot for reporting | Independent snapshot/cutoff/watermark pipeline |

Never compromise pagination correctness just to use a terse API. If the product demands arbitrary page jumping, multi-field dynamic sorting, or exact total page counts, revisit the data model and UX instead of forcing Cassandra to mimic SQL offset pagination.

## 24. Practice Exercises

### Exercise 1 — Choosing select, slice, or stream

An API displays the 25 newest activities for an account on a given day and has a "Load more" button. A batch job inspects every activity in a month and may run for a long time.

**Question:** Which read approach should you pick for each case?

<details>
<summary>Suggested Answer</summary>

The API should use **Slice** and a next-cursor mechanism for the same query. The job can use **Stream** if the scope is tightly bounded and runs cleanly in one pass; if the job may crash and must resume, prefer **a Slice/bucket loop with checkpoints** instead of a long-lived Stream.

</details>

### Exercise 2 — Distinguishing LIMIT from Page Size

A developer writes `SELECT ... LIMIT 25` and sets driver page size to 25. After loading 25 rows, the user requests the next 25 rows.

**Question:** Why does the query need to be revisited?

<details>
<summary>Suggested Answer</summary>

`LIMIT 25` caps **the total results of the query**. Paging state cannot retrieve rows beyond that limit. Design multi-page fetching within a safely bounded query using appropriate page size/cursors, and avoid confusing `LIMIT` with a per-page cap.

</details>

### Exercise 3 — Data Across Two Months

The table has `PRIMARY KEY ((tenant_id, customer_id, bucket_month), event_time, event_id)`. The UI wants the 25 newest events across both November and October.

**Question:** Can you rely on a single `ORDER BY event_time DESC` across both buckets to get a unified order?

<details>
<summary>Suggested Answer</summary>

No. Clustering order is guaranteed only within each partition. The service must coordinate reading the November bucket and then October, or merge streams if time ranges overlap. The business cursor must track the active bucket rather than reusing November's paging state for October.

</details>

### Exercise 4 — Stream Emitting Events

A job calls `stream.forEach(this::sendNotification)`. After 700 records, Cassandra times out.

**Question:** What risk arises if the job restarts from the beginning?

<details>
<summary>Suggested Answer</summary>

Already-sent notifications may be sent twice. `Stream` does not roll back side effects. You need idempotency keys, bounded retries, and checkpoint/reconciliation mechanisms. For critical jobs, checkpointed page loops handle failures much more cleanly.

</details>

### Exercise 5 — Same Query, Different Cursor

Client A receives a cursor for tenant X. Client B tries submitting that cursor while requesting tenant Y.

**Question:** What should the service do?

<details>
<summary>Suggested Answer</summary>

Never accept tenant X's cursor to access tenant Y. The server must enforce authorization independently and bind cursors to user/tenant, filters, sort order, and query/version. Reject scope mismatches or require starting a fresh paging session per API contract.

</details>

### Exercise 6 — Consistency and Snapshots

A service reads page 1 at `LOCAL_QUORUM`, then reads page 2 of the same partition. A new write occurs between the two reads.

**Question:** Are the two pages guaranteed to form a point-in-time snapshot?

<details>
<summary>Suggested Answer</summary>

No. `LOCAL_QUORUM` defines replica acknowledgment requirements, not a multi-request snapshot transaction. When fixed point-in-time data is required, design an explicit cutoff/snapshot or pipeline matching business needs.

</details>

## 25. Checklist Before Deploying Incremental Processing

- [ ] Clearly determined whether the API needs **Slice** for pagination or the job needs **Stream** for sequential consumption.
- [ ] Query supplies the **complete partition key** or an explicit multi-partition read strategy.
- [ ] Clustering order matches UI/job ordering; includes a tie-breaker key when timestamps can collide.
- [ ] Distinguished `LIMIT`, driver page size, and `Slice` entity count.
- [ ] Avoided SQL-style `OFFSET` and assumptions that jumping to page N is cheap.
- [ ] Paging state/cursors are bound to the exact query, filters, sort, tenant, and authorization checks.
- [ ] Defined behavior when filters/buckets change or cursors are invalid.
- [ ] Avoided exposing raw unprotected paging state if the API carries security risks.
- [ ] Streams are consumed and closed within a bounded lifecycle, never held across HTTP requests.
- [ ] Avoided calling `collect` on a huge `Stream` into an unbounded `List`.
- [ ] Jobs include checkpoints and idempotency when emitting side effects and requiring resumability.
- [ ] Defined semantics when rows are inserted or deleted mid-pagination.
- [ ] Verified RF, CL, timeouts, and error behavior on replica/driver failures.
- [ ] Bounded page size, payload size, and concurrency based on real latency and memory metrics.
- [ ] Entity mapping/converters/constructors handle every row returned by the query.
- [ ] Integration tests cover empty, small, exact-page-size, multi-page, colliding-timestamp, and mid-run failure cases.
- [ ] Metrics track page counts, row sizes, p95/p99 latency, timeouts, heap/GC, retries, and job progress.
- [ ] Across multiple partitions/buckets, the service merges results properly and tracks per-source cursors when required.

**Key Takeaway:** `CassandraTemplate.slice(...)` returns **chunks with continuation support**, while `CassandraTemplate.stream(...)` **consumes entities sequentially within a bounded processing lifecycle**. Driver paging manages fetching rows from Cassandra, yet **does not replace partition key design, create cluster-wide ordering, support `OFFSET`, or provide multi-page snapshots/transactions**. Picking the right API, bounding data volume, closing resources, securing cursors, and checkpointing large jobs is how to use Cassandra effectively in distributed applications.
