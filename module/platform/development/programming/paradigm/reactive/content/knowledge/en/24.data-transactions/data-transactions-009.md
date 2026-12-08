# Pagination, Streaming Reads, and Data Consistency

A reactive service may need to return hundreds of thousands of records, export data for reports, or read a continuously growing event table. Loading all data into a list before returning causes application memory consumption to scale with the entire dataset and forces waiting until the query finishes. Splitting data into pages keeps only a small slice in memory per read. Using a publisher for streaming reads lets data be processed incrementally according to downstream demand.

These two reading patterns solve different problems. Pagination produces finite slices of data so APIs and clients can continue across multiple requests. Streaming reads keep a pipeline open so elements flow through gradually. Both require deterministic ordering and a consistency strategy when data changes while being read.

In reactive Java, Spring Data R2DBC and Reactor can represent query results with Mono and Flux. Reactive Streams adds backpressure between publisher and subscriber. However, backpressure alone does not guarantee the database driver avoids buffering, and reading page by page does not automatically create an immutable data snapshot. Design must consider queries, transactions, drivers, and subscriber lifecycles together.

## 1. How Do Pagination and Streaming Reads Differ?

Pagination divides a result set into finite chunks. A client requests the first page, receives a batch of records along with info to fetch the next page, and each request typically ends after fetching one page.

Streaming reads emit records one by one through a publisher. Subscribers can process records as soon as they arrive, request more based on demand, and cancel when results are no longer needed.

| Criterion | Pagination | Streaming Read |
|---|---|---|
| Return unit | One finite page | Stream of elements emitted incrementally |
| Lifecycle | Usually one request per page | A single subscription can remain open long-term |
| Application memory | Bounded by page size | Can stay low if processed element-by-element with bounded buffers |
| Resuming after interruption | Uses page number or cursor | Usually requires an explicit checkpoint or cursor |
| Database resources | Can be released after each page | Cursor/connection may remain held during the stream |
| Consistency | Different pages may observe different snapshots | One stream may sit inside one long transaction/snapshot |

Choose pagination for list APIs, screens with a next button, search, and tasks that resume from a cursor. Choose streaming reads for large processing pipelines, controlled exports, or streaming endpoints when clients genuinely need incremental delivery.

Do not default to using a Flux to read an entire table and then call collectList. Doing so ends up holding all data in memory, negating the benefits of streaming processing.

## 2. OFFSET/LIMIT Pagination

Offset pagination selects a number of records while skipping a number of preceding records:

    SELECT id, created_at, payload
    FROM event_log
    WHERE tenant_id = :tenantId
    ORDER BY created_at ASC, id ASC
    LIMIT :pageSize
    OFFSET :offset;

If pageSize is 50:

- The first page uses offset 0.
- The second page uses offset 50.
- The third page uses offset 100.

OFFSET/LIMIT is easy to understand, integrates easily with page-numbered UIs, and suits small datasets or cases where users need to jump to a specific page.

However, large offsets can be costly. The database still has to locate and walk past skipped rows before returning the requested slice. Deeper pages require more skipping work depending on the database's execution plan and indexes.

OFFSET is also sensitive to data mutations between requests. Suppose page one returned rows 1 to 50. Before the client requests page two, a new row is inserted near the start of the ordering. When offset 50 is applied again, a previously seen row may reappear. If a row before the offset position is deleted, the client may skip a row.

Therefore, OFFSET/LIMIT requires:

- A deterministic ORDER BY.
- A bounded page size.
- Clear awareness that separate page requests may observe data at different points in time.
- A clear policy for rows inserted, deleted, or modified while users paginate.

## 3. Ordering Must Be Stable with a Tie-Breaker Key

Never paginate a query without an ORDER BY. Databases do not guarantee row ordering if the query does not request a specific order.

Sorting solely on a non-unique column is also insufficient. For instance, multiple records can share the same created_at. The database may return records with identical timestamps in different orders across executions.

Add a unique tie-breaker key:

    ORDER BY created_at ASC, id ASC

In this example, the pair created_at and id defines a total order if id is unique. When paginating, this ordering must stay identical between the first page query and subsequent queries.

Ideally, sort key columns should not accept NULL values. If business rules allow NULLs, define explicitly whether NULLs sort first or last and write matching cursor predicates; ordinary comparisons against NULL do not produce correct seek conditions. NULL ordering rules must also stay consistent across all pages.

When sorting descending, flip all cursor conditions in the same direction:

    ORDER BY created_at DESC, id DESC

    WHERE created_at < :lastCreatedAt
       OR (
            created_at = :lastCreatedAt
            AND id < :lastId
       )

Never mix sort directions with mismatched cursor comparison operators. For multi-column sorts with mixed directions, write exact seek predicates per component and test boundary cases.

## 4. Keyset Pagination (Seek Pagination)

Keyset pagination fetches the next page based on values from the last record of the previous page. Instead of saying "skip 10,000 rows", the client says "give me rows after this key".

For ascending order by created_at and id:

    SELECT id, created_at, payload
    FROM event_log
    WHERE tenant_id = :tenantId
      AND (
          created_at > :lastCreatedAt
          OR (
              created_at = :lastCreatedAt
              AND id > :lastId
          )
      )
    ORDER BY created_at ASC, id ASC
    LIMIT :pageSize;

This condition finds rows following the previous page's final key pair. The first page has no cursor yet, so it uses a separate query with only tenant, filters, and ORDER BY.

Keyset pagination is generally more efficient than offset on deep pages when the database has an appropriate index. For the query above, an index can lead with the filter and sort columns:

    CREATE INDEX idx_event_tenant_created_id
        ON event_log (tenant_id, created_at, id);

Actual indexing must be grounded in the database, cardinality, filters, and execution plans. Do not add indexes blindly by template without measuring queries.

### 4.1. Why Is Keyset Less Prone to Page Drift?

Suppose a client has read up to created_at = 10:00 and id = 500. A new record inserted near the top of the table with an earlier timestamp does not alter the "greater than cursor" predicate; the client still resumes after key 500.

Keyset avoids offset shift when rows are inserted before the current position. However, it does not create an absolute snapshot:

- New rows inserted after the cursor can appear on later pages.
- Rows deleted before being read will no longer be returned.
- If sort columns are mutable, a row can move from before the cursor to after it or vice versa.
- Changes to filtered columns can cause records to enter or leave the result set.

Therefore, prefer immutable sort keys such as a monotonically increasing sequence or creation timestamp paired with an immutable ID. If business needs an export reflecting data at an exact point in time, add a snapshot or watermark.

## 5. Cursors as a Contract Between API and Client

A cursor API typically returns a list of items alongside a token for the next page:

    {
      "items": [
        { "id": "e-101", "createdAt": "2026-01-01T10:00:00Z" },
        { "id": "e-102", "createdAt": "2026-01-01T10:00:01Z" }
      ],
      "nextCursor": "eyJjcmVhdGVkQXQiOi..."
    }

The client sends the token in the next request. The server decodes the cursor to retrieve the last key and reapplies matching filters and ordering.

A safe cursor should carry enough information to resume the same query:

- Values of the last sort keys, such as created_at and id.
- Cursor format version.
- Query filters or query fingerprint.
- Tenant or data scope matching the authenticated identity.
- Snapshot marker or watermark if applicable.

Cursors are often serialized or Base64-encoded for convenient transport, though Base64 is not a security mechanism. If clients can tamper with tokens, sign them with HMAC or use opaque random tokens referencing server-side state. The server must still enforce authorization on every request; never trust a tenant ID inside a cursor in place of authentication.

Do not place sensitive data inside readable cursors. Enforce token length limits and reject malformed, expired, or unsupported-version cursors.

## 6. Using pageSize + 1 to Determine If More Pages Exist

If an API only needs to know whether a next page exists, running COUNT(*) over the entire dataset is often unnecessary. You can query one extra record:

    SELECT id, created_at, payload
    FROM event_log
    WHERE tenant_id = :tenantId
      AND (
          created_at > :lastCreatedAt
          OR (
              created_at = :lastCreatedAt
              AND id > :lastId
          )
      )
    ORDER BY created_at ASC, id ASC
    LIMIT :pageSizePlusOne;

If pageSize is 50, the query fetches at most 51 rows. If 51 rows arrive, return the first 50 rows and set hasNext = true. The next cursor must be derived from the 50th row returned to the client, not from the 51st row used only to probe for more data.

If at most 50 rows arrive, hasNext = false. This avoids a separate count query and fits UIs with a "Load more" button.

If the product requires an exact total count, COUNT(*) may still be necessary. However, count and page retrieval are two separate statements; under default isolation levels, they can observe two different data states. If total and items must reflect the same snapshot, execute them inside a transaction with matching database isolation.

## 7. Representing Pages with Explicit Data Types

A page type can hold the list of items, next cursor, and a flag indicating more data:

    record EventCursor(
        Instant createdAt,
        UUID id
    ) {}

    record EventPage(
        List<Event> items,
        String nextCursor,
        boolean hasNext
    ) {}

    interface EventRepository {
        Flux<Event> findFirstPage(
            String tenantId,
            Instant since,
            int limit
        );

        Flux<Event> findAfter(
            String tenantId,
            Instant since,
            EventCursor cursor,
            int limit
        );
    }

The two repository methods illustrate two queries: the first page and a cursor-based page. Both return Flux because reactive drivers emit rows as a stream. The service collects at most pageSize + 1 rows to construct one bounded page:

    Mono<EventPage> loadPage(
        String tenantId,
        Instant since,
        EventCursor cursor,
        int pageSize
    ) {
        if (pageSize < 1 || pageSize > 500) {
            return Mono.error(
                new IllegalArgumentException("Invalid pageSize")
            );
        }

        Flux<Event> rows = cursor == null
            ? repository.findFirstPage(
                tenantId, since, pageSize + 1
            )
            : repository.findAfter(
                tenantId, since, cursor, pageSize + 1
            );

        return rows.collectList()
            .map(found -> {
                boolean hasNext = found.size() > pageSize;
                int returnedCount =
                    Math.min(found.size(), pageSize);

                List<Event> items = List.copyOf(
                    found.subList(0, returnedCount)
                );

                String next = hasNext
                    ? cursorCodec.encode(
                        cursorOf(items.get(items.size() - 1))
                    )
                    : null;

                return new EventPage(items, next, hasNext);
            });
    }

The example assumes Event has createdAt and id fields, and cursorCodec is an application component responsible for encoding/decoding and signing cursors. Because the query fetches at most pageSize + 1 rows, collectList here has a clear bound. Never apply this collection pattern to an entire table or an unbounded stream.

List.copyOf creates an unmodifiable list for the returned reference. This keeps the page DTO from being accidentally mutated after construction.

## 8. Streaming Reads with Flux

When many records must be processed continuously, a reactive repository can return Flux:

    Flux<Event> events =
        eventRepository.findAllByTenantIdAndCreatedAtAfterOrderByCreatedAtAscIdAsc(
            tenantId,
            since
        );

Downstream can process element by element:

    Flux<ProcessedEvent> processed =
        events
            .filter(Event::isRelevant)
            .map(this::toProcessedEvent);

If the next processing step involves asynchronous I/O, use flatMap with bounded concurrency:

    Flux<DeliveryReceipt> receipts =
        processed.flatMap(
            event -> deliveryClient.send(event),
            16
        );

Concurrency bounds how many inner publishers are processed simultaneously. If processing order must be preserved, use concatMap or an appropriate sequential strategy, accepting lower throughput.

A Flux can emit a huge number of elements without holding all of them in a List. However, that only holds true if downstream also processes incrementally and intermediate operators do not buffer unboundedly.

## 9. Backpressure and Memory Bounds

In Reactive Streams, a subscriber sends request(n) to signal how many elements it can accept. A publisher must not emit beyond granted demand. When downstream slows down, demand can drop or pause, helping regulate data flow.

Example:

    Flux<Event> controlled =
        eventRepository.streamEvents()
            .limitRate(64);

limitRate regulates how Reactor requests data from upstream in batches. It helps bound how many signals are pushed into subsequent operators, though it is not a guarantee that the database driver holds only 64 rows in memory.

At the database boundary, also verify:

- Does the driver use cursors or fetch in batches?
- Does Statement support fetch size?
- Is fetch size a strict configuration or merely a driver hint?
- Does the connector buffer data already read from the socket?
- Does the query need to sort or materialize the entire result on the database side?

The R2DBC SPI and individual drivers offer different levels of support. A fetch size setting may be treated as a hint by a driver or have no effect if the database/driver lacks corresponding cursor support. Read driver docs and measure memory, round trips, and connection hold time in realistic environments.

Operators that can increase memory usage:

| Operator/Usage | Impact |
|---|---|
| collectList | Holds all elements until the source completes |
| buffer(n) | Holds up to n elements per active buffer |
| sort | Usually must retain data to sort before emitting results |
| flatMap with high concurrency | Can maintain many active inner publishers and in-flight data |
| Unbounded onBackpressureBuffer | Memory can grow continuously if upstream never pauses |
| limitRate | Throttles batch requests, does not replace driver configuration |

If the source cannot pause, choose bounded buffering, drop, latest, or spill to durable queues according to data semantics. Never drop critical business events just to relieve memory pressure.

## 10. Streaming Over HTTP and Connection Lifecycle

A WebFlux controller can return Flux to stream responses progressively, such as NDJSON:

    @GetMapping(
        value = "/events/stream",
        produces = MediaType.APPLICATION_NDJSON_VALUE
    )
    Flux<Event> streamEvents(
        @RequestParam String tenantId
    ) {
        return eventService.streamEvents(tenantId);
    }

The framework can write each element as the publisher emits it. If the client is slow, backpressure can propagate partially through the pipeline. However, a database cursor or transaction might have to remain open for as long as the client takes to receive data.

This presents an important trade-off:

- Direct streaming avoids accumulating data in memory.
- A slow client can prolong connection and transaction hold times.
- Client disconnect must propagate cancellation to close cursors and release resources.
- If an export lasts several minutes, a background job may fit better than a long-lived HTTP stream holding a connection.

For large exports, consider a worker reading page by page, writing a file to object storage, and returning a job ID or download link. This decouples data processing time from browser connection duration.

## 11. Transactions and Single-Page Consistency

A page is typically fetched via one query or a small group of queries such as items and count. If two queries must reflect the same data state, execute them in a transaction with matching isolation.

With Spring reactive transactions, you can use TransactionalOperator:

    Mono<EventPage> page =
        transactionalOperator.transactional(
            loadPage(tenantId, since, cursor, pageSize)
        );

The transaction attaches to the reactive subscription. When the publisher completes, the transaction manager commits; on error, it rolls back per manager configuration and semantics. When the subscription is canceled, transaction/resource cleanup must also be executed by the transaction manager.

The transaction covers only the publisher within the wrapped scope. If you call a reactive method and subscribe elsewhere independently, that work may fall outside the initial transaction. Return the publisher end to end and let the transaction operator or framework own subscription.

One transaction per page keeps connection hold times short. However, when each page is a separate request, the previous page's transaction does not hold a snapshot for the next page. Two pages can observe two different data states.

## 12. Why Don't Multiple Pages Naturally Form One Snapshot?

Suppose a client fetches page one at 10:00:00 and the next page at 10:00:05. Meanwhile, another transaction may insert, delete, or update data. Under isolation levels like READ COMMITTED, each statement can observe a snapshot as of that statement's execution time.

Consequences:

- OFFSET/LIMIT can duplicate or skip records when rows preceding the offset change.
- Keyset is more stable when data is inserted before the cursor, yet can still see new rows after the cursor.
- Records whose sort key changes can cross the cursor boundary.
- Records whose filtered columns change can appear or disappear between pages.
- COUNT(*) and the items list can reflect different timestamps without a shared snapshot.

Pagination and isolation solve two different layers. Keyset defines where to resume in data order. Isolation defines which changes are visible within a transaction. No Reactor operator automatically creates a consistent snapshot across multiple independent requests.

## 13. Strategies for Maintaining Consistency Across Multiple Pages

Choose a strategy based on business requirements:

### 13.1. Accept Data Changing Between Pages

This is the simplest approach for standard list screens. Use keyset with stable ordering, accepting that new records may appear on later pages and deleted records will no longer appear.

Document these semantics clearly if lists can mutate while users browse. Never promise that all pages form an immutable snapshot.

### 13.2. Use a Watermark or Cutoff

When starting an export, the system records a boundary such as created_at <= cutoff or sequence <= highWatermark. Every subsequent page uses the same boundary.

A watermark prevents records newer than the boundary from entering results, provided the chosen column/sequence has reliable semantics and is not backdated. It does not automatically protect against updates or deletes of older records.

Example:

    SELECT id, created_at, payload
    FROM event_log
    WHERE tenant_id = :tenantId
      AND created_at <= :cutoff
      AND (
          created_at > :lastCreatedAt
          OR (
              created_at = :lastCreatedAt
              AND id > :lastId
          )
      )
    ORDER BY created_at ASC, id ASC
    LIMIT :pageSize;

The cursor must store the cutoff alongside the final sort key. If the cutoff comes from an application clock, account for clock skew and write commit delays. A database-assigned sequence or a source-generated snapshot marker can be more reliable.

### 13.3. Use Snapshot Isolation or Repeatable Read

If all queries must see the exact same snapshot, execute them inside one transaction with an isolation level such as REPEATABLE READ or the database's equivalent snapshot mechanism. Exact behavior depends on the RDBMS and transaction manager configuration.

Holding a transaction open across a multi-page traversal can pin connections, snapshots, and row versions for a long time. This increases pressure on connection pools and database vacuum/cleanup mechanisms. Never hold a transaction open across multiple user HTTP requests.

For large exports needing strict snapshots, consider database-specific snapshot export/import mechanisms, staging tables, or materializing the set of IDs to process. These require database-specific design and attention to snapshot retention.

### 13.4. Use Versioned or Immutable Data

If the domain records history instead of mutating in place, queries can target versions or effective timestamps. For instance, an append-only event table with a monotonically increasing sequence makes cursors and watermarks much steadier.

For mutable data, you can store versions, valid_from/valid_to, or audit logs to query state at a point in time. In exchange, schemas and queries become more complex.

## 14. Choosing a Reading Strategy by Requirement

| Need | Approach |
|---|---|
| Small screen needing page numbers and page jumping | OFFSET/LIMIT with stable ORDER BY |
| Large list continuing from previous position | Keyset pagination |
| Exact total count not required | Fetch pageSize + 1 to compute hasNext |
| Processing many rows in one pipeline | Flux with element-by-element processing |
| Large export needing connections freed between batches | Background job reading page by page |
| Export must reflect a single data point in time | Watermark, versioned data, or database snapshot |
| Client needs results immediately as available | HTTP streaming with clear lifecycle and timeouts |

No single choice is optimal for every scenario. OFFSET is convenient but costly on deep pages. Keyset is efficient for sequential continuation but does not support jumping to arbitrary page numbers. Streaming saves memory when processed incrementally but can hold resources longer. Snapshots give strong consistency at higher operational cost.

## 15. Testing Pagination and Consistency

Tests should verify query invariants:

- Each page has at most pageSize elements.
- Ordering between elements is determined by the sort key and tie-breaker.
- The next cursor is derived from the last returned item.
- The last page has hasNext = false and emits no next cursor.
- Malformed, expired, or filter-mismatched cursors are rejected.
- Two rows with the same timestamp are still paginated completely thanks to the tie-breaker key.
- Behavior upon insert, update, or delete between two requests matches documented semantics.

Example testing a pagination service with StepVerifier:

    StepVerifier.create(
            eventService.loadPage(
                "tenant-A",
                cutoff,
                null,
                2
            )
        )
        .assertNext(page -> {
            assertEquals(2, page.items().size());
            assertTrue(page.hasNext());
            assertNotNull(page.nextCursor());
        })
        .verifyComplete();

To test keyset, create multiple records sharing the same created_at but different ids. Fetch consecutive pages and verify each ID appears exactly once in order. Then insert a record before the cursor between two reads to verify the next page does not shift like offset does.

To test transactions and snapshots, write integration tests with a real database or suitable Testcontainers. Mock repositories can verify how the service passes cursors, but cannot simulate database isolation, indexes, cursor fetching, and concurrent commit behavior.

For streams, test cancellation to confirm the upstream publisher is canceled and resources are released. You can use TestPublisher or a test source with an onCancel hook. With R2DBC drivers, add integration tests verifying connections return to the pool after complete, error, and cancel.

## 16. Common Mistakes

**Paginating without ORDER BY.** Databases do not promise stable ordering; pages can duplicate or miss records even when the table is unchanged.

**Sorting by a non-unique column.** Rows with equal sort values can change order. Add a unique tie-breaker.

**Using OFFSET for very deep pages without measuring cost.** The database may have to skip many rows. Consider keyset and appropriate indexes.

**Using keyset with a mutable sort key.** Records can cross the cursor and appear twice or be skipped. Prefer immutable keys or snapshots.

**Assuming keyset creates a snapshot.** Keyset only marks where to resume; it does not prevent inserts, updates, or deletes.

**Calling collectList on an entire stream.** Memory grows with total row count. Only collect a bounded page.

**Assuming backpressure controls all database buffers.** Drivers and connectors can buffer independently. Read docs and measure actual behavior.

**Keeping a transaction open while a client downloads data very slowly.** Connections and snapshots can be held too long. Consider batching or background jobs.

**Running count and page query without considering isolation.** The two results may reflect two different snapshots.

**Using cursors as an authorization mechanism.** Cursors must be signed and scope-checked; the server must still authenticate and authorize every request.

## 17. Pre-Deployment Checklist

Before shipping pagination or streaming to production, answer:

1. Do clients need to jump to page numbers or just continue from the previous position?
2. Is ORDER BY deterministic and does it include a unique tie-breaker key?
3. Are cursor columns immutable throughout a record's lifecycle?
4. Does the query have an index matching filters and ordering?
5. Can pageSize + 1 replace COUNT(*)?
6. Is the cursor bound to matching filters, tenant, sort version, and watermark?
7. Does the server authenticate and authorize every continuation request?
8. How can data change between pages?
9. Does business logic need eventual consistency, a watermark, or a strict snapshot?
10. How long is a transaction open and who owns the connection?
11. Do Flux and intermediate operators have unbounded buffers or collect everything?
12. Does the R2DBC driver support cursors/fetch size as expected?
13. Do cancellation, timeouts, and disconnects release resources?
14. Do tests cover inserts, updates, deletes, cursor boundaries, and transaction isolation?

Pagination, streaming reads, and data consistency must be designed together. OFFSET/LIMIT suits small sets and page-number navigation; keyset suits large sets and stable sequential continuation; Flux helps process data incrementally on demand. Transactions, watermarks, or snapshots determine what data is visible during reads. When semantics, buffer bounds, and resource ownership are defined clearly, reactive Java applications can process large datasets while keeping memory and result correctness under control.
