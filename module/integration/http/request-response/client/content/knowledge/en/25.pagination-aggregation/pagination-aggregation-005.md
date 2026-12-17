# Bounded Sequential or Parallel Loading

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must manage URIs, methods, headers, responses, authentication, timeouts, retries, and connection pools. When an API returns data across multiple pages, the client must also decide **when to call the next page, how far it can load in parallel, how to preserve result ordering, and how to handle page failures**.

This lesson belongs to the **Pagination and Aggregation** chapter and focuses on **bounded sequential or parallel loading**. We will distinguish offset pagination from cursor/keyset pagination, identify when pages can be loaded independently, build bounded concurrency with JDK HttpClient and Spring WebClient, use RestClient for sequential cursor flows, aggregate data with bounded memory, and design retries, cancellation, and partial failures according to deadlines and API contracts.

Examples use Java 17+, Jackson, Spring Framework 6.1+, Spring WebFlux/Reactor, and JUnit 5. DTO and endpoint names are illustrative and should be adapted to the upstream's actual response contract.

> **Principle:** Load in parallel only when the API guarantees pages can be read independently within the same snapshot or stable partition. For cursors where the next page depends on `nextCursor` from the previous page, load sequentially. Whichever approach you choose, **bound concurrency, queues, page counts, overall deadlines, and memory**; never spawn thousands of futures or requests at once.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish offset/page-number, cursor, and keyset pagination.
2. Explain why cursor pagination typically has sequential dependencies.
3. Identify the conditions under which offset pages can be loaded in parallel without skipping or duplicating data.
4. Choose page size, concurrency, pool size, and request rate based on upstream limits.
5. Write sequential loops that terminate properly on EOF, detect repeating cursors, and cap page counts.
6. Use JDK HttpClient `sendAsync` to load in bounded windows.
7. Use Spring RestClient for sequential cursor pagination.
8. Use WebClient `concatMap`, `flatMap`, and `flatMapSequential` with the right semantics.
9. Preserve result ordering when requests complete out of order.
10. Aggregate via batches or streaming sinks instead of holding all records in the heap.
11. Handle 429/503, `Retry-After`, timeouts, retry budgets, and cancellation.
12. Classify single-page failures, whole-job failures, and partial results.
13. Test bounded concurrency, ordering, cursor loops, and cancellation.
14. Observe page latency, active requests, pool pending, retries, and aggregation lag.

## 2. Pagination Is a Data Contract

An API may split a large list into multiple small responses. For example:

~~~http
GET /v1/orders?page=0&size=100 HTTP/1.1
Host: api.partner.example
Accept: application/json
Authorization: Bearer ACCESS_TOKEN
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"A-101","status":"PAID"},
    {"id":"A-102","status":"PENDING"}
  ],
  "page": 0,
  "size": 100,
  "totalElements": 245,
  "totalPages": 3
}
~~~

The client needs to know:

- Whether the first page is 0-indexed or 1-indexed.
- Whether `size` is a maximum limit or always matches the returned element count.
- Whether `totalPages`/`totalElements` are present.
- Whether sort order is stable.
- Whether the dataset can mutate while reading.
- Whether the next page is identified by page number, cursor, or `next` link.
- Whether an empty page means end-of-data or is simply a valid empty page.
- Whether the API provides a snapshot token or consistent read.
- Whether dedicated rate limits or concurrency limits apply.

Do not infer end-of-data solely because `items.size() < requestedSize` unless the contract explicitly states so. An API can return a shorter page due to shards, filters, or internal limits while more data remains.

### 2.1. Offset/Page-Number Pagination

Example:

~~~text
GET /v1/orders?offset=0&limit=100
GET /v1/orders?offset=100&limit=100
GET /v1/orders?offset=200&limit=100
~~~

Or:

~~~text
GET /v1/orders?page=0&size=100
GET /v1/orders?page=1&size=100
GET /v1/orders?page=2&size=100
~~~

Pages can be computed before knowing the contents of each page, especially when the first page returns `totalPages`. This makes offset/page-number pagination **potentially parallelizable**.

However, offset pagination can be unstable when the dataset mutates. If a new order is inserted at the head of the list after page 0 is read, subsequent offsets shift, causing a record to appear twice or be skipped. Parallel requests make timing even harder to predict.

### 2.2. Cursor Pagination

Example:

~~~http
GET /v1/orders?limit=100
~~~

Response:

~~~json
{
  "items": [
    {"id":"A-101","status":"PAID"},
    {"id":"A-102","status":"PENDING"}
  ],
  "nextCursor": "opaque-cursor-001"
}
~~~

The client must use the received cursor to fetch the next page:

~~~http
GET /v1/orders?limit=100&cursor=opaque-cursor-001
~~~

The page 3 request can only be constructed after receiving `nextCursor` from page 2. Therefore, typical cursor chains must be **loaded sequentially**:

~~~mermaid
flowchart LR
    A["Request page 1"] --> B["Response + cursor 1"]
    B --> C["Request page 2 with cursor 1"]
    C --> D["Response + cursor 2"]
    D --> E["Request page 3 with cursor 2"]
    E --> F["..."]
~~~

Cursors are usually opaque: do not decode, edit, increment, or derive them from page numbers. They may encode sort keys, snapshot IDs, shard state, or internal data.

### 2.3. Keyset/Seek Pagination

Keyset pagination uses a stable sort value to locate the next slice, for example:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE (created_at, id) > (:lastCreatedAt, :lastId)
ORDER BY created_at, id
LIMIT 100;
~~~

The client sends the last key pair from the previous page. This is normally a sequential dependency flow, though it can support **partition/range parallelism** if the API explicitly designs independent ranges and consistent snapshots.

The sort key must be deterministic. If you only sort by `created_at` and multiple records share the same timestamp, the cursor may skip or duplicate items. Add a unique tie-breaker like `id` to the ordering.

### 2.4. Comparing Pagination Types

| Type | Next Page Determined By | Parallelizable? | Main Risk |
| --- | --- | --- | --- |
| Page number | `page=0,1,2...` | Conditionally | Dataset shifting |
| Offset/limit | `offset += limit` | Conditionally | Inserts/deletes skew offsets |
| Cursor | `nextCursor` from previous response | Usually no | Cursor expiry, broken chain |
| Keyset | Last sort key of previous page | Usually sequential | Non-unique/mutable sort key |
| Partition/range | Independent ranges | Yes if allowed by contract | Range overlap/gap, snapshot mismatch |
| Server-provided next links | URL/link from previous response | Depends on contract | Link depends on previous page or untrusted host |

**Do not choose parallel loading just because an endpoint has a `page` parameter.** You must verify ordering, snapshot semantics, total count, rate limits, and behavior during data mutations.

## 3. Deciding Between Sequential and Parallel

### 3.1. Load Sequentially When

- The next page requires a cursor/token from the current response.
- The API does not guarantee snapshot consistency.
- The upstream requires ordered requests.
- Server rate limits are low or capped at one export/job at a time.
- Reading subsequent pages has side effects or depends on previous page state.
- You need to stop immediately upon encountering a page/schema/business error.
- Preserving response order and simple checkpointing are top priorities.

### 3.2. Load with Bounded Parallelism When

- The API supports offset/page numbers or independent partitions.
- Total pages/ranges can be determined.
- Pages belong to the same snapshot/version or the dataset is immutable per contract.
- Each request is independent and idempotent.
- The upstream permits adequate concurrency and rate.
- The client can preserve ordering or does not require ordering.
- Both in-flight requests and pending pages can be bounded.

### 3.3. Decision Matrix

| Condition | Sequential | Bounded Parallel |
| --- | --- | --- |
| Cursor depends on previous response | **Choose** | Cannot pre-schedule |
| Offset with stable snapshot ID | Possible | **Suitable** |
| Mutating dataset, no snapshot | Safer, though contract still needed | Prone to duplicates/skips |
| Output ordering required | Easy to preserve | Use ordered merge/bounded buffer |
| Strict API rate limits | **Preferred** | Low concurrency within quota |
| Thousands of independent pages | Slower | Bounded windows/batches |
| Non-idempotent side effects | **Controlled sequential** | Only if supported by server contract |

## 4. Sequential Loading: Simple and Easy to Control

A typical cursor loop looks like:

~~~text
cursor = null
repeat:
    page = fetch(cursor)
    process(page.items)
    if page.nextCursor is null:
        stop
    cursor = page.nextCursor
~~~

Advantages:

- Only one page request is in flight at a time.
- No need to reorder results.
- Clear cursor chain and checkpointing.
- Easy to honor backpressure from downstream consumers.
- Lower pressure on the partner API.

The drawback is that total duration approaches the sum of page latencies. With 100 pages at 200 ms each, minimum time is roughly 20 seconds before processing or backoff.

### 4.1. Stopping on the Right Condition

Do not rely solely on `items.isEmpty()` if the contract allows empty pages that still carry a cursor. More reliable stop conditions are:

- `nextCursor == null` or `hasNext == false` per contract.
- `next` link is absent.
- Page index reaches verified `totalPages`.
- Explicit completion marker/snapshot metadata per contract.

Include `maxPages` to prevent infinite loops if the server returns repeating cursors or bad metadata.

### 4.2. Detecting Repeating Cursors

Opaque cursors should not be logged verbatim, but the client can detect previously seen cursors using an internal hash or identifier. If the server returns the same cursor consecutively or loops back to an earlier cursor, fail the job with a protocol error. Bound the number of cursors held in memory; for massive exports, use a bounded set or checkpoint store.

## 5. DTO Examples and Page Contracts

A general-purpose DTO:

~~~java
import java.util.List;

public record PageResult<T>(
        List<T> items,
        String nextCursor,
        boolean hasNext,
        Integer page,
        Integer totalPages,
        String snapshotId) {

    public PageResult {
        items = items == null ? List.of() : List.copyOf(items);
    }
}
~~~

`PageResult` illustrates two patterns:

- Cursor: `nextCursor` and `hasNext`.
- Offset/page: `page`, `totalPages`, `snapshotId`.

In production, prefer dedicated DTOs per API rather than one multi-purpose record with many nullable fields. Snapshot IDs must be server-issued or contract-defined; never fabricate fake snapshots on the client.

A business record:

~~~java
public record Order(
        String id,
        String status,
        String createdAt) {}
~~~

### 5.1. Validating Response Metadata

After each response, verify:

- The returned page index matches the requested page (if guaranteed by the API).
- `totalPages` is non-negative and does not exceed the `maxPages` policy.
- `nextCursor` is non-empty when `hasNext=true`.
- Cursor does not repeat.
- `snapshotId` does not change within the same export if required by contract.
- `items` is non-null or normalized per contract.
- No duplicate IDs beyond what semantics allow.

Do not immediately allocate massive arrays or lists based on server metadata. `totalPages=2_000_000_000` must be rejected by policy before creating work.

## 6. Spring RestClient: Sequential Cursor Pagination

RestClient is a blocking client suited for a single worker thread processing sequentially. Each request is constructed only after receiving the cursor from the prior response.

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.client.RestClient;

import java.util.HashSet;
import java.util.Set;
import java.util.function.Consumer;

public final class OrdersCursorReader {
    private static final int PAGE_SIZE = 100;
    private static final int MAX_PAGES = 10_000;

    private final RestClient client;

    public OrdersCursorReader(RestClient client) {
        this.client = client;
    }

    public long readAll(Consumer<Order> consumer) {
        String cursor = null;
        Set<String> seenCursors = new HashSet<>();
        long processed = 0;

        for (int pageNumber = 0; pageNumber < MAX_PAGES; pageNumber++) {
            final String requestedCursor = cursor;

            PageResult<Order> page = client.get()
                    .uri(builder -> {
                        var uri = builder.path("/v1/orders")
                                .queryParam("limit", PAGE_SIZE);
                        if (requestedCursor != null) {
                            uri.queryParam("cursor", requestedCursor);
                        }
                        return uri.build();
                    })
                    .retrieve()
                    .body(new ParameterizedTypeReference<
                            PageResult<Order>>() {});

            if (page == null) {
                throw new IllegalStateException("Empty page response");
            }

            for (Order order : page.items()) {
                consumer.accept(order);
                processed++;
            }

            if (!page.hasNext()) {
                return processed;
            }

            String next = page.nextCursor();
            if (next == null || next.isBlank()) {
                throw new IllegalStateException(
                        "hasNext=true but nextCursor is missing");
            }

            if (!seenCursors.add(next)) {
                throw new IllegalStateException(
                        "Pagination cursor repeated");
            }

            cursor = next;
        }

        throw new IllegalStateException(
                "Pagination exceeded max pages=" + MAX_PAGES);
    }
}
~~~

`RestClient` should be created once and reused; configure base URL, connection pool, authentication, connect/response timeouts, and observability in a configuration bean. Here the consumer runs on the same thread. If `consumer.accept` writes to a DB, you can wrap each page/batch in a transaction, but you must define checkpoint commit semantics.

**Never log cursors verbatim** if they contain tokens or snapshot internals. Do not append cursors to queries via string interpolation; the URI builder encodes values per the API contract.

### 6.1. Stopping and Checkpointing After Every Page

If you save the next cursor only after processing 100 records, the checkpoint should commit alongside the page results or via an appropriate transaction/outbox. Saving the cursor before committing records risks data loss on crash. Committing records first and crashing before checkpointing may replay the page; the sink must be idempotent or deduplicating.

## 7. JDK HttpClient: Loading Offset Pages in Bounded Batches

When an API provides `totalPages` and a stable snapshot, page numbers can be fetched in parallel in bounded windows.

For example:

- Read page 0 to get `totalPages` and `snapshotId`.
- Load at most 4 pages per batch.
- Wait for the batch to finish.
- Process results in page-number order.
- Move to the next batch.

This bounds the number of futures and response bodies alive at any given moment. It also preserves page ordering when the consumer processes items.

### 7.1. Fetching One Page with sendAsync

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class OffsetPageClient {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI baseUri;
    private final String token;

    public OffsetPageClient(
            HttpClient http, ObjectMapper mapper,
            URI baseUri, String token) {
        this.http = http;
        this.mapper = mapper;
        this.baseUri = baseUri;
        this.token = token;
    }

    public CompletableFuture<PageResult<Order>> fetchPage(
            int page, int size, String snapshotId) {

        String separator = baseUri.toString().contains("?") ? "&" : "?";
        String query = "page=" + page + "&size=" + size;
        if (snapshotId != null) {
            query += "&snapshotId="
                    + URLEncoder.encode(snapshotId, StandardCharsets.UTF_8);
        }

        URI uri = URI.create(baseUri + separator + query);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Authorization", "Bearer " + token)
                .header("Accept", "application/json")
                .GET()
                .build();

        return http.sendAsync(
                        request, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> {
                    if (response.statusCode() / 100 != 2) {
                        throw new IllegalStateException(
                                "Page " + page + " HTTP "
                                        + response.statusCode());
                    }
                    try {
                        return mapper.readValue(
                                response.body(),
                                mapper.getTypeFactory().constructParametricType(
                                        PageResult.class, Order.class));
                    } catch (Exception e) {
                        throw new IllegalStateException(
                                "Cannot decode page " + page, e);
                    }
                });
    }
}
~~~

This is a simplified example illustrating async requests. Production code should use a proper URI builder to encode each query parameter; string concatenation is only safe here because base URI is controlled, page/size are integers, and snapshotId is URL-encoded. Base URI must still be validated against a scheme/host allowlist.

**Snapshot note:** If the API uses `snapshotId`, page 0 must return that ID and every subsequent page must send the same ID. Only use this field when the API actually supports snapshots; never invent parameters.

### 7.2. Bounded Batch Fetch, Ordered Processing

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.function.Consumer;

public final class BoundedPageLoader {
    private final OffsetPageClient client;

    public BoundedPageLoader(OffsetPageClient client) {
        this.client = client;
    }

    public long loadAll(
            int pageSize,
            int maxPages,
            int concurrency,
            Consumer<Order> consumer) {

        if (pageSize <= 0 || maxPages <= 0 || concurrency <= 0) {
            throw new IllegalArgumentException("Invalid page limits");
        }

        PageResult<Order> first =
                client.fetchPage(0, pageSize, null).join();

        validateFirstPage(first, maxPages);
        String snapshotId = first.snapshotId();

        long processed = consume(first, consumer);
        int totalPages = first.totalPages();

        for (int start = 1; start < totalPages; start += concurrency) {
            int end = Math.min(start + concurrency, totalPages);

            List<CompletableFuture<PageResult<Order>>> futures =
                    new ArrayList<>(end - start);

            for (int page = start; page < end; page++) {
                futures.add(client.fetchPage(page, pageSize, snapshotId));
            }

            try {
                CompletableFuture.allOf(
                        futures.toArray(CompletableFuture[]::new)).join();

                // join in futures/page-number order, not completion order.
                for (CompletableFuture<PageResult<Order>> future : futures) {
                    PageResult<Order> result = future.join();
                    validateSnapshot(snapshotId, result);
                    processed += consume(result, consumer);
                }
            } catch (CompletionException failure) {
                // allOf only completes once every future in the batch finishes;
                // request timeouts/deadlines bound the remaining requests.
                throw failure;
            }
        }

        return processed;
    }

    private static long consume(
            PageResult<Order> page, Consumer<Order> consumer) {
        long count = 0;
        for (Order order : page.items()) {
            consumer.accept(order);
            count++;
        }
        return count;
    }

    private static void validateFirstPage(
            PageResult<Order> page, int maxPages) {
        if (page == null || page.totalPages() == null
                || page.totalPages() < 1
                || page.totalPages() > maxPages) {
            throw new IllegalStateException(
                    "Invalid or excessive totalPages");
        }
    }

    private static void validateSnapshot(
            String expected, PageResult<Order> page) {
        if (page == null || !java.util.Objects.equals(
                expected, page.snapshotId())) {
            throw new IllegalStateException(
                    "Pagination snapshot changed");
        }
    }
}
~~~

`concurrency=4` means at most four page futures are created per batch. Each batch holds only a bounded number of `PageResult` objects and body strings. Results are consumed in page-index order even if requests finish out of order.

**Trade-off:** The batch approach waits for all pages in the current window before starting the next window. One slow page delays the next batch (inter-batch head-of-line blocking), but the implementation is simple and memory bounds are clear. If higher utilization is needed, use a sliding window/CompletionService with a bounded reorder buffer and stop scheduling when the buffer reaches capacity.

### 7.3. Important Note on Cancellation

`CompletableFuture.cancel(true)` does not guarantee that socket or server work stops across all HTTP client implementations. It requests future cancellation; transport cancellation is best-effort. Use per-request timeouts and overall deadlines, and never treat cancellation as a rollback. If a page was already processed/committed, retrying the batch can create duplicates; sinks need idempotency.

### 7.4. URI Construction Must Be Safe

The URI concatenation in the `fetchPage` example only simplifies illustrating page/size queries. In production:

- Use a URI builder to encode every parameter.
- Validate `baseUri` host/scheme against an allowlist.
- Do not take arbitrary `next` URLs from upstream and attach a Bearer token.
- Do not decode/re-encode opaque cursors multiple times.
- Keep `snapshotId`/cursors true to the contract and do not log sensitive values.

## 8. Spring WebClient: Bounded Concurrency and Ordering

WebClient supports reactive pipelines. For offset pages with a known count, `Flux.range` combined with `flatMap` or `flatMapSequential` can bound concurrent requests.

### 8.1. Fetching One Page

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<PageResult<Order>> fetchPage(
        WebClient client, int page, int size, String snapshotId) {

    return client.get()
            .uri(builder -> builder
                    .path("/v1/orders")
                    .queryParam("page", page)
                    .queryParam("size", size)
                    .queryParamIfPresent(
                            "snapshotId",
                            java.util.Optional.ofNullable(snapshotId))
                    .build())
            .retrieve()
            .bodyToMono(new ParameterizedTypeReference<
                    PageResult<Order>>() {});
}
~~~

`WebClient` should be reused; configure connection provider, response timeout, TLS, authentication, codecs, and observability on the client bean.

### 8.2. Bounded Parallelism, No Ordering Requirement

~~~java
import reactor.core.publisher.Flux;

int concurrency = 4;
int prefetch = 1;

Flux<Order> unordered = Flux.range(1, totalPages - 1)
        .flatMap(page ->
                fetchPage(client, page, pageSize, snapshotId)
                        .flatMapMany(result ->
                                Flux.fromIterable(result.items())),
                concurrency,
                prefetch);
~~~

This snippet assumes page 0 was already fetched and validated separately. `flatMap` lets inner publishers run concurrently and **emits results in completion order**. Page 4 may emit records before page 2 if its request finishes faster. Use this when ordering does not matter or records carry a sort key for downstream sorting/merging.

`prefetch` is a demand/buffer hint for inner publishers, not concurrency. `concurrency` caps the number of active inner subscriptions. Additionally, the HTTP connection pool and upstream quotas must be configured compatibly.

### 8.3. Bounded Parallelism Preserving Page Order

~~~java
Flux<Order> ordered = Flux.range(1, totalPages - 1)
        .flatMapSequential(page ->
                fetchPage(client, page, pageSize, snapshotId)
                        .flatMapMany(result ->
                                Flux.fromIterable(result.items())),
                concurrency,
                prefetch);
~~~

`flatMapSequential` subscribes to inner publishers concurrently while preserving output emission in source page order. If a later page finishes earlier, its results may have to wait in a buffer until the preceding page completes emission. Therefore, concurrency/prefetch and page size must be bounded.

If you want strictly sequential loading, use:

~~~java
Flux<Order> sequential = Flux.range(1, totalPages - 1)
        .concatMap(page ->
                fetchPage(client, page, pageSize, snapshotId)
                        .flatMapMany(result ->
                                Flux.fromIterable(result.items())));
~~~

`concatMap` subscribes to the next page only after the current inner publisher completes. This is appropriate when the API or consumer requires order and pages load independently by page number.

### 8.4. Cursor Chains Using Concat Semantics

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Order> readCursorPages(String cursor) {
    return Mono.defer(() -> fetchCursorPage(cursor))
            .flatMapMany(page -> {
                Flux<Order> current =
                        Flux.fromIterable(page.items());

                if (!page.hasNext()) {
                    return current;
                }

                String next = requireNextCursor(page.nextCursor());

                return current.concatWith(
                        Flux.defer(() -> readCursorPages(next)));
            });
}
~~~

`fetchCursorPage` and `requireNextCursor` are application helpers. `Mono.defer` defers the request until subscription; `concatWith` ensures the current page emits before subscribing to the next page. Add max page count and cursor-cycle detection in your implementation. Never use `flatMap` on a cursor chain if it could launch subsequent requests concurrently from the same cursor state.

## 9. Parallel Loading Does Not Mean Unbounded Parallel Aggregation

A pipeline with concurrency 4 can still retain huge amounts of data if downstream accumulates all records:

~~~java
Mono<List<Order>> allOrders = ordered.collectList();
~~~

`collectList()` holds the entire result in the heap. With 10 million records, bounding HTTP concurrency will not stop the final list from causing OOM.

Aggregation options:

- **Streaming sink:** validate and write each record/batch to a DB or file.
- **Bounded batches:** collect at most N records, flush, then release.
- **Incremental aggregate:** count/sum/min/max/group by bounded keys.
- **External sort/merge:** if ordering exceeds RAM.
- **Partitioned sink:** write by tenant/date/shard and merge later.

### 9.1. Bounded Batch Sink

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public final class BatchingConsumer<T> implements Consumer<T> {
    private final int batchSize;
    private final Consumer<List<T>> writer;
    private final List<T> batch;

    public BatchingConsumer(
            int batchSize, Consumer<List<T>> writer) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }
        this.batchSize = batchSize;
        this.writer = writer;
        this.batch = new ArrayList<>(batchSize);
    }

    @Override
    public void accept(T item) {
        batch.add(item);
        if (batch.size() >= batchSize) {
            flush();
        }
    }

    public void flush() {
        if (batch.isEmpty()) {
            return;
        }
        writer.accept(List.copyOf(batch));
        batch.clear();
    }
}
~~~

Call `flush()` after pagination finishes successfully. If a stream or page fails, decide explicitly whether to commit the in-progress batch or discard/roll back per transaction policy. `writer` must have idempotent semantics if batches can be re-sent.

### 9.2. Incremental Metric Aggregation

For example, when only counting statuses without retaining all orders:

~~~java
Map<String, Long> countByStatus = new HashMap<>();

Consumer<Order> aggregator = order ->
        countByStatus.merge(order.status(), 1L, Long::sum);
~~~

If the number of statuses/categories is unbounded or upstream-generated, the map can still grow without bound. Control cardinality or persist aggregates to storage.

### 9.3. Preserving Order Without Retaining All Pages

`flatMapSequential` may buffer early-completing pages while waiting on an earlier page. Concurrency 4 and prefetch 1 limit part of that pressure, but each page can still be very large. Choose an appropriate page size and max response bytes. When strict ordering is required, sequential loading can save memory and remain simpler.

## 10. Choosing Concurrency and Page Size

Higher concurrency is not always faster. Increasing from 1 to 4 can improve throughput if upstream and client still have capacity. Increasing further to 100 can cause:

- 429 rate-limit responses.
- Growing queue/pool pending counts.
- Rising tail latency from upstream overload.
- Retry amplification.
- Higher memory consumption from many open response bodies.
- Overloaded CPU or DB sink.
- Impact on other clients sharing the same upstream.

### 10.1. Start from the Downstream Budget

Suppose the API allows at most 10 concurrent requests per client registration and the service runs 3 replicas. If each replica uses concurrency 10, the total can reach 30 requests. You must understand whether quotas are tracked per client, IP, tenant, or connection, and divide the concurrency budget across replicas per real policy.

A starting formula:

~~~text
per_instance_concurrency
    <= floor(upstream_global_concurrency_budget / replica_count)
~~~

This is only a rough upper bound. Subtract other HTTP calls sharing the registration, leave headroom for interactive traffic, and adjust for rate limits.

### 10.2. Page Size and Concurrency Jointly Determine Memory

If each page has up to 500 records averaging 2 KB per record, the page body is roughly 1 MB before object overhead. With 8 concurrent pages, response payloads alone reach several MB; parsing into objects typically takes more heap than raw JSON.

~~~text
in_flight_payload
    ≈ page_size × average_record_bytes × concurrency
~~~

Add codec buffers, object overhead, downstream queues, decoded strings, and retry copies. Cap response size/page size per contract; do not cap only request count.

### 10.3. Rate Limit vs. Concurrency

- **Concurrency limit:** number of requests running simultaneously.
- **Rate limit:** number of requests started per unit of time.
- **Connection pool limit:** number of connections available to use.
- **In-flight bulkhead:** number of logical operations allowed concurrently.
- **Page size:** maximum number of records in a single response.

Low concurrency with very fast requests can still yield high QPS. If the upstream enforces a QPS quota, you need a token bucket, leaky bucket, or scheduler in addition to bounded concurrency.

## 11. Timeouts, Retries, and Retry-After

One page may time out while other pages succeed. Retry policy must account for the **overall deadline of the pagination job**, not just individual requests.

### 11.1. Multi-Layer Timeouts

| Timeout | Scope |
| --- | --- |
| Pool acquire | Waiting for a connection/slot |
| Connect timeout | TCP/TLS setup |
| Response/header timeout | Waiting for status/headers |
| Read/response body timeout | Waiting for response data per client semantics |
| Page deadline | Entire single-page request |
| Job deadline | All pages, retries, backoff, and sink |
| Consumer deadline | Processing/committing a page/batch |

`HttpRequest.timeout` applies to one request. It does not create an overall deadline across 100 pages. Use a monotonic deadline at the orchestration layer and only schedule a new page when budget remains.

### 11.2. Selective Retries

Consider retrying a GET page when:

- Connection reset or transient network failure occurs.
- 429 with `Retry-After` or policy backoff.
- 502/503/504 per upstream contract.
- The request is still within the deadline.
- Retrying does not break snapshot/cursor semantics.

Do not retry indefinitely on:

- 400 from invalid query/parameters.
- 401/403 from invalid auth/authorization.
- 404 per business contract.
- Invalid cursor/expired snapshot if the API requires restarting the flow.
- Repeated JSON/schema corruption.
- 429 if `Retry-After` exceeds the remaining deadline.

### 11.3. Exponential Backoff with Jitter

A typical policy looks like:

~~~text
delay = random(0, min(maxDelay, baseDelay × 2^attempt))
~~~

If `Retry-After` is present, honor it per contract and deadline; do not retry earlier just because local backoff is shorter. Jitter prevents multiple instances from retrying at the exact same moment.

### 11.4. Do Not Unconditionally Retry the Entire Aggregation

If 7 pages have committed and page 8 fails, retrying from page 0 can write duplicate data. Instead:

- Save the checkpoint of committed pages/cursors.
- Retry the failed page if the snapshot is still valid.
- Make the sink idempotent by ID/version.
- If the snapshot expired, start a new job with a new run ID and reconciliation.
- Mark the result partial/incomplete if continuation is impossible.

### 11.5. Parallel Retries Can Multiply Load

If 4 requests all return 503 and each retries 3 times, the upstream can receive 12 extra requests in a short window. Retries must share a budget with concurrency/rate limiters and circuit breakers; never configure independent retry policies at multiple layers (HTTP transport + service + job scheduler) without knowing total attempts.

## 12. Partial Failure and Result Completeness

A pagination job should not just return `List<Order>` while silently dropping failed-page info. Results should expose:

- Job ID/snapshot ID.
- Pages expected/completed/failed.
- Records read/committed.
- First/last cursor or page index.
- Retry attempts.
- Error category.
- `COMPLETE`, `PARTIAL`, or `FAILED`.
- Checkpoint for resume if supported by the contract.

Status example:

~~~json
{
  "jobId": "export-2026-04-17",
  "snapshotId": "snap-88",
  "pagesExpected": 20,
  "pagesCompleted": 19,
  "pagesFailed": [12],
  "recordsCommitted": 1876,
  "state": "PARTIAL"
}
~~~

Never return HTTP success or log "export completed" just because some pages arrived. If the caller accepts partial results, explicitly report what is missing and how to resume.

### 12.1. Page-Level Atomicity

You can process and commit each page as a unit:

1. Fetch page.
2. Validate metadata and all records in the page.
3. Write batch via transaction/idempotent upsert.
4. Commit.
5. Update checkpoint.
6. Schedule next page.

If processing a page record-by-record fails mid-page, the checkpoint must reflect **which records committed**, not just the page index. If a page transaction is too large, split into batches and use cursors/sequences for granular resume.

### 12.2. Snapshot Consistency

With continuously mutating datasets, page 0 at 10:00 and page 10 at 10:05 may not reflect the same data state. Options include:

- Server-provided snapshot token/version.
- Immutable sort key + keyset pagination.
- An export job that creates a snapshot first and paginates over it.
- Accepting eventual consistency and deduplicating/reconciling.

Do not rely on `totalPages` from the first response as proof the dataset keeps the same page count throughout the job if the server does not guarantee a snapshot.

## 13. Server-Provided Next Links and Credential Protection

Some APIs return a next link:

~~~json
{
  "items": [],
  "links": {
    "next": "https://api.partner.example/v1/orders?page=2"
  }
}
~~~

Following contract links spares the client from building queries manually. However, the link comes from an external response, so before sending the next request:

- Accept HTTPS only.
- Verify hostname/port against an allowlist.
- Never send Bearer tokens to external hosts.
- Cap redirects and page counts.
- Disallow other schemes unless explicitly permitted.
- Enforce base path/tenant boundaries per contract.

Never assume a `next` URL is always safe just because the initial server was trusted; API responses can be buggy, compromised, or contain invalid URLs.

## 14. Spring WebClient: Error Handling and Cancellation

When an inner page publisher errors, `flatMap`/`flatMapSequential` normally terminates the outer Flux with that error. Other subscriptions may be cancelled per reactive semantics. If you must continue independent pages after one error, convert errors into explicitly typed outcomes and define a partial-result policy; avoid indiscriminate use of `onErrorContinue`.

Wrapping page outcomes:

~~~java
record PageOutcome<T>(
        int page,
        PageResult<T> result,
        Throwable error) {}

Flux<PageOutcome<Order>> outcomes =
        Flux.range(0, totalPages)
                .flatMap(page ->
                        fetchPage(client, page, pageSize, snapshotId)
                                .map(result -> new PageOutcome<>(
                                        page, result, null))
                                .onErrorResume(error ->
                                        Mono.just(new PageOutcome<>(
                                                page, null, error))),
                        4,
                        1);
~~~

With this pattern, the outer stream still emits a `PageOutcome` per page, and the job orchestrator must inspect errors and mark `PARTIAL`/`FAILED`. Never silently drop failed pages and report complete.

When the caller cancels the subscription, schedule no more pages and cancel active requests best-effort. If earlier pages committed, persist the checkpoint before ending the job.

## 15. Aggregation Ordering and Duplicate Records

There are three distinct ordering concepts:

1. **Request order:** order in which the client dispatches page requests.
2. **Completion order:** order in which responses finish.
3. **Output order:** order in which downstream receives/commits records.

Parallel loading often causes completion order to differ from request order. If output needs stable ordering, use:

- `flatMapSequential` in Reactor.
- Batch `CompletableFuture` calls and consume in page-index order.
- A bounded reorder buffer.
- External merge by sort key if data exceeds memory.

### 15.1. Stable Sort Requires a Unique Tie-Breaker

If the API sorts by `createdAt ASC`, many records can share the same timestamp. To prevent non-deterministic ordering, require sorting by `(createdAt, id)` or another unique key. Otherwise, pages can overlap or gap when the dataset changes.

### 15.2. Deduplicate by Business Identity/Version

Deduplicate using `(orderId, version)` or event IDs. Only deduplicate by `orderId` alone if the API guarantees a single version per order within the snapshot; if an order has multiple states/versions, deduplicating by ID alone can drop updates.

### 15.3. Do Not Sort the Entire List Unnecessarily

`allOrders.sort(...)` requires holding all records in RAM. If the API already provides a stable order and parallel fetching preserves page order, re-sorting is unnecessary. If merging multiple pre-sorted partitions, use a k-way merge with bounded buffers.

## 16. Testing Pagination with MockWebServer

Tests should prove **actual concurrency never exceeds configured bounds**, verify output ordering, terminate properly, and never issue infinite requests.

### 16.1. Counting Concurrent In-Flight Requests

MockWebServer can delay responses. Use a counter so the server tracks peak in-flight requests; tests should release responses in a controlled manner to induce concurrency.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class BoundedPaginationTest {

    @Test
    void neverExceedsConfiguredConcurrency() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();
        CountDownLatch allArrived = new CountDownLatch(3);
        CountDownLatch release = new CountDownLatch(1);

        try {
            for (int i = 0; i < 6; i++) {
                server.enqueue(new MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBodyDelay(100, TimeUnit.MILLISECONDS)
                        .setBody("{\"items\":[],\"page\":"
                                + i + ",\"totalPages\":6}"));
            }

            // Test idea:
            // instrument the server handler/dispatcher to increment active when
            // a request starts and decrement active when the response completes.
            // Call the loader with concurrency=3 and verify peak <= 3.
        } finally {
            release.countDown();
            server.shutdown();
        }
    }
}
~~~

Simple MockWebServer `enqueue` calls do not provide direct hooks across all request/response lifecycle points. To measure peak accurately, use a custom `Dispatcher` or a test HTTP server whose handler increments/decrements counters around the response. Do not assert peak concurrency based on incidental timing just from setting `bodyDelay`.

### 16.2. Testing Order Under Reversed Response Completion

- Page 1 responds slowly.
- Page 2 responds quickly.
- Page 3 responds at medium speed.
- `flatMap` may emit page 2 before page 1.
- `flatMapSequential` must emit in source order.

Use latches or a custom dispatcher to control response timing rather than fixed `Thread.sleep` calls for synchronization.

### 16.3. Testing Cursor Chains

Mock responses:

1. First page returns `cursor-A`.
2. Second request must contain `cursor-A`.
3. Second page returns `cursor-B`.
4. Third request must contain `cursor-B`.
5. Last page returns `hasNext=false`.

Assert that **only one request runs at a time** when the client uses a sequential cursor flow, and that cursors are not mis-encoded or mis-decoded.

### 16.4. Testing Repeating Cursors and maxPages

Return `cursor-A` across two consecutive responses and verify the job stops with a protocol error rather than looping forever. Return `hasNext=true` continuously up to `maxPages` and verify the page cap takes effect.

### 16.5. Testing Partial Failure

Simulate page 3 returning 503:

- Pages 0–2 committed.
- Page 3 retried within budget or marked failed.
- Pages 4+ not scheduled under a fail-fast policy.
- Outcome is `PARTIAL` or `FAILED`, never `COMPLETE`.
- Checkpoint reflects committed pages/records.

If policy permits continuing independent pages after page 3, assert that the error outcome is still recorded and reported in full.

## 17. Observability and Operations

Track metrics by upstream/endpoint template:

| Metric | Meaning |
| --- | --- |
| `http.client.pagination.pages.requested` | Total pages requested |
| `http.client.pagination.pages.completed` | Completed pages |
| `http.client.pagination.pages.failed` | Failed pages |
| `http.client.pagination.active` | Currently active pages |
| `http.client.pagination.max_active` | Peak concurrency |
| `http.client.pagination.page.duration` | Per-page latency |
| `http.client.pagination.records` | Records received/committed |
| `http.client.pagination.retry_attempts` | Retry amplification |
| `http.client.pagination.cursor_loop` | Repeated cursors |
| `http.client.pagination.snapshot_mismatch` | Snapshot inconsistency |
| `http.client.pagination.partial` | Partial/incomplete jobs |
| `http.client.pool.pending` | Connection pool waits |
| `http.client.rate_limit.wait` | Quota wait time |

These are illustrative metric names, not automatic framework defaults. Use low-cardinality tags: downstream, page strategy, status class, job type. Never attach cursors, access tokens, order IDs, or raw next URLs to labels.

### 17.1. Logging by Page Index and Job ID

Logs should include:

- Job/correlation ID.
- Downstream logical name.
- Page index or sequence range.
- Strategy: `OFFSET`, `CURSOR`, `KEYSET`.
- Safe snapshot identifier if permitted by contract.
- Attempt count/status/error category.
- Active concurrency/records committed.
- Job state `COMPLETE/PARTIAL/FAILED`.

Never log raw cursors if they may contain signed tokens or sensitive state.

### 17.2. Distinguishing Pool Pending from Slow Upstream

If page latency rises, inspect:

- Pool acquire wait time.
- DNS/connect/TLS setup.
- Time to response headers.
- Body read/decode.
- Consumer processing/DB commit.
- Retry/backoff wait.

Increasing concurrency when the pool already has pending acquires or upstream is returning 429 usually makes things worse. Identify the bottleneck before changing concurrency.

## 18. Common Mistakes

**"Having a page number makes parallel loading safe."** False. You need snapshots/stable ordering and an API contract.

**"A cursor is a page index you can increment yourself."** False. Cursors are usually opaque and must come from the previous response.

**"More parallel loading always means faster."** False. It can trigger 429s, pool starvation, tail latency spikes, and retry storms.

**"flatMap preserves source order."** False. It emits in completion order; use `flatMapSequential` if source order is required.

**"flatMapSequential does not buffer."** False. It may buffer early-completing page results while waiting on an earlier page.

**"Concurrency 4 means only 4 records in memory."** False. Each page can hold many records, plus codec buffers and downstream prefetch.

**"collectList is safe because HTTP concurrency is bounded."** False. It still accumulates all records.

**"Total pages from the first response is always accurate."** Only true if a snapshot/contract guarantees dataset stability.

**"An empty page always means end of data."** Not if the API allows empty pages while still returning a cursor/next link.

**"If one page fails, retry the entire job."** That can duplicate side effects and add load; prefer per-page/snapshot retries and checkpoints.

**"Cancelling a future means the server stopped processing."** False. Cancellation is best-effort and does not roll back business work.

**"Connection pool max connections is a global request limit."** False. HTTP/2 multiplexing, multiple routes, and in-flight logical requests have different semantics; use a separate admission/concurrency limit.

**"Rate limit and concurrency limit are the same."** False. One caps simultaneously running requests; the other caps request start rate over time.

**"Next URLs from the server are always trustworthy."** False. Validate scheme/host/port before sending credentials.

**"Sorting by timestamp alone is enough."** False if multiple records share timestamps; a unique tie-breaker is required.

**"Receiving HTTP 200 means the whole job succeeded."** False. A mid-stream page may fail or a downstream commit may fail.

## 19. Production Checklist

- [ ] Identified whether the API uses offset, page number, cursor, keyset, or next links.
- [ ] Verified 0-based vs 1-based first page, max page size, and termination condition.
- [ ] Enforced stable sort/unique tie-breaker when ordering is required.
- [ ] Parallelized only when pages/ranges are independent and snapshot consistency is guaranteed.
- [ ] Processed cursor/keyset chains sequentially when the next token depends on the previous response.
- [ ] Bounded `maxPages`, max records, and job deadline.
- [ ] Bounded concurrency relative to upstream quota and replica count.
- [ ] Bounded queues/prefetch/reorder buffers and response body sizes.
- [ ] Separated concurrency limits from rate limits and pool limits.
- [ ] Configured appropriate connect/response/page/job timeouts.
- [ ] Retried only transient errors with bounded attempts, backoff/jitter, and `Retry-After`.
- [ ] Avoided blindly retrying 400/401/403 or invalid cursors.
- [ ] Kept `snapshotId`/cursors consistent throughout the job.
- [ ] Updated checkpoints only after successful commits.
- [ ] Used idempotent/deduplicating sinks when pages may be replayed.
- [ ] Reported partial results explicitly rather than marking complete when pages are missing.
- [ ] Selected `flatMap`/`flatMapSequential`/`concatMap` based on ordering and dependency requirements.
- [ ] Avoided `collectList` on large datasets without an explicit memory budget.
- [ ] Validated server-provided next links before sending tokens.
- [ ] Never treated cancellation as a rollback.
- [ ] Instrumented metrics for pages requested/completed/failed, active concurrency, retries, and partial state.
- [ ] Tested bounded concurrency, out-of-order completion, cursor loops, 429/503, and partial failures.
- [ ] Avoided logging raw cursors, access tokens, or sensitive data.

## 20. Comprehensive Lab Exercise

A partner exposes `/v1/orders` in two modes:

- Offset: `page`, `size`; response includes `totalPages`, `snapshotId`.
- Cursor: `limit`; response includes `nextCursor`, `hasNext`.
- Upstream limits to 8 concurrent requests per client registration.
- The service runs 4 replicas, and interactive traffic shares the same API.

Tasks:

1. Write a decision record on when to use parallel offset loading vs sequential cursor loading.
2. Calculate the per-replica concurrency budget after reserving interactive traffic and headroom.
3. Write a RestClient cursor loop with `maxPages` and cursor-cycle detection.
4. Test that the second request is sent only after receiving the first `nextCursor`.
5. Write a JDK HttpClient bounded batch loader with concurrency 3 that consumes pages in order.
6. Intentionally make page 2 complete before page 1 and verify output order.
7. Write WebClient `flatMap` and `flatMapSequential` pipelines and compare completion/output order.
8. Use `concatMap` for a cursor chain and verify no concurrent requests are issued.
9. Simulate `snapshotId` changing between pages and mark the job failed/incomplete.
10. Simulate dataset inserts during offset pagination and identify duplicate/skip risks.
11. Add `Retry-After` handling for 429 and bounded retries with a deadline.
12. Simulate page 5 failing after pages 0–4 committed; produce a partial result and checkpoint.
13. Build a 500-record batch sink with idempotent commits by order ID/version.
14. Measure memory under concurrency 1, 4, 8 and varying page sizes.
15. Measure active requests, pool pending, page latency, retry attempts, and records/sec.
16. Supply a next link pointing to another host and verify the client rejects it before sending the Bearer token.
17. Cancel the job mid-batch and verify no additional pages are scheduled and checkpoints remain consistent.
18. Emit a completion report with pages expected/completed/failed, records committed, and snapshot ID.

### Self-Check Questions

**1.** Why is cursor pagination usually loaded sequentially?  
**Answer:** The next page's request requires `nextCursor`, which is only available after the current page's response completes.

**2.** When can offset pages be loaded in parallel?  
**Answer:** When the API guarantees independent pages within the same snapshot/stable ordering, total page count is known, and quotas allow it.

**3.** How does `flatMap` differ from `flatMapSequential`?  
**Answer:** `flatMap` emits in completion order; `flatMapSequential` allows concurrent subscriptions while preserving source order, potentially buffering early-completing results.

**4.** When is `concatMap` appropriate?  
**Answer:** When inner publishers must be serialized sequentially, such as cursor chains dependent on the prior response.

**5.** Is a concurrency limit the same as a rate limit?  
**Answer:** No. Concurrency caps in-flight requests; rate limit caps requests started within a time interval.

**6.** Why shouldn't you create a future for every page upfront?  
**Answer:** Even if active requests are capped elsewhere, a huge list of futures/closures/responses can consume substantial memory and make cancellation hard to control.

**7.** Is `totalPages` from the first response always safe for parallelization?  
**Answer:** No. You need a snapshot/consistency contract ensuring the dataset does not shift during loading.

**8.** What happens if page 4 fails after pages 0–3 have committed?  
**Answer:** Record partial state, retry/resume from the checkpoint if the snapshot remains valid, and rely on an idempotent sink to avoid duplicates.

**9.** Can `flatMapSequential` use more memory than `concatMap`?  
**Answer:** Yes. Pages that complete early may be buffered to preserve ordering.

**10.** Does cancelling a `CompletableFuture` guarantee server rollback?  
**Answer:** No. Cancellation is best-effort; already-committed side effects must be handled via idempotency or reconciliation.

> **Remember:** Choose your pagination strategy based on **dependencies and the consistency contract**. Cursor chains are usually sequential; offset/page pagination can be parallelized if pages share a snapshot and are independent. Use `concatMap` for sequential execution, `flatMap` for unordered concurrency, and `flatMapSequential` when you need concurrency while preserving source order. Always bound requests, response memory, retries, and deadlines; aggregate via batches/checkpoints and explicitly report partial outcomes.
