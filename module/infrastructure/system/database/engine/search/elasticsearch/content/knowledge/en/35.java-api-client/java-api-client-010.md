# Asynchronous APIs, CompletableFuture, and Timeout Management

The Elasticsearch Java API Client provides two ways to invoke APIs: synchronously via `ElasticsearchClient` and asynchronously via `ElasticsearchAsyncClient`. Methods on the async client return `CompletableFuture`, allowing the application to continue doing other work while the HTTP request is sent and awaits Elasticsearch's response.

Using the async API increases concurrent request throughput for I/O-bound workloads. However, it does not make Elasticsearch execute a single query faster, nor does it allow firing unbounded concurrent requests. Applications must still bound concurrency, handle future errors, manage transport lifecycles, and configure timeouts at the proper layers.

This lesson belongs to the **Java API Client** chapter of the DATABASE_ENGINE_SEARCH_ELASTICSEARCH module. It focuses on using `CompletableFuture`, composing multiple operations, controlling backpressure, distinguishing timeouts, and handling expired or cancelled requests.

## 1. Distinguishing Synchronous and Asynchronous Clients

Both clients use the same request/response models and can share a single `ElasticsearchTransport`:

| Client | Call pattern | Result | When suitable |
|---|---|---|---|
| `ElasticsearchClient` | Invokes method and waits for response | Returns response directly or throws exception | CLIs, small batches, simple tasks, or threads dedicated to blocking I/O |
| `ElasticsearchAsyncClient` | Invokes method and continues executing | Returns `CompletableFuture<T>` | Web servers, high-concurrency I/O apps, asynchronous processing pipelines |

Synchronous example:

~~~java
ElasticsearchClient client = new ElasticsearchClient(transport);

ExistsResponse response = client.exists(e -> e
    .index("products")
    .id("bk-1")
);

if (response.value()) {
    System.out.println("Product exists");
}
~~~

Asynchronous example:

~~~java
ElasticsearchAsyncClient asyncClient =
    new ElasticsearchAsyncClient(transport);

CompletableFuture<ExistsResponse> future =
    asyncClient.exists(e -> e
        .index("products")
        .id("bk-1")
    );

future.whenComplete((response, error) -> {
    if (error != null) {
        System.err.println("Request failed: " + error.getMessage());
    } else {
        System.out.println("Exists: " + response.value());
    }
});
~~~

The async call returns immediately after submitting the request to the transport. The result populates the future once the response is received and decoded. There is no need to spawn a separate thread per request; the transport manages asynchronous HTTP sending and receiving.

### Async client is not the Async Search API

These two concepts have similar names but solve different problems:

- **ElasticsearchAsyncClient:** a client-side asynchronous API. A standard search call still hits the Search API endpoint; Java receives the result via `CompletableFuture`.
- **Elasticsearch Async Search API:** a server-side API used to submit long-running searches, store intermediate state/results, and poll back using a search ID.

Use the async client when you want to avoid blocking application threads while waiting for responses. Use the Async Search API when you need server-side management of a long query, intermediate results, or deferred retrieval by ID.

## 2. Creating ElasticsearchAsyncClient and Sharing Transport

The async client is created from the same transport as the synchronous client:

~~~java
ElasticsearchClient syncClient =
    new ElasticsearchClient(transport);

ElasticsearchAsyncClient asyncClient =
    new ElasticsearchAsyncClient(transport);
~~~

Both can be used within the same application. For example, rare administrative operations can use the synchronous client on a worker thread, while web-serving requests use the async client.

The transport manages the HTTP connection pool, TLS, node selection, transport-layer retries, and I/O resources. Create the transport in the application lifecycle, reuse it throughout the application's uptime, and close it when the application shuts down.

Example configuring the REST 5 Client with default timeouts:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchAsyncClient;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest5_client.Rest5ClientTransport;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.rest5_client.low_level.Rest5Client;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.util.Timeout;

Rest5Client restClient = Rest5Client.builder(
        new HttpHost("https", "es.example.net", 9200)
    )
    .setConnectionConfigCallback(c -> c
        .setConnectTimeout(Timeout.ofSeconds(5))
        .setSocketTimeout(Timeout.ofSeconds(30))
    )
    .setRequestConfigCallback(r -> r
        .setConnectionRequestTimeout(Timeout.ofSeconds(2))
        .setResponseTimeout(Timeout.ofSeconds(45))
    )
    .build();

ElasticsearchTransport transport =
    new Rest5ClientTransport(restClient, new JacksonJsonpMapper());

ElasticsearchAsyncClient asyncClient =
    new ElasticsearchAsyncClient(transport);
~~~

This illustrates transport configuration. In TLS-enabled environments, configure CA trust and authentication per your cluster's security setup; never disable certificate verification to bypass connection errors.

If synchronous and asynchronous clients share a transport, do not close the transport while the other client is still processing requests. Manage closing in one single place on application shutdown and wait for in-flight requests to complete or cancel per application policy.

## 3. CompletableFuture and Basic Operations

`CompletableFuture<T>` represents a result that will complete in the future. It has three key states:

- **Incomplete:** request is running or awaiting response.
- **Completed normally:** holds a response of type `T`.
- **Completed exceptionally:** request failed, was cancelled, or timed out.

Avoid calling `get()` or `join()` right after creating the future. Doing so blocks the current thread and defeats the purpose of an asynchronous API.

### Handling results with whenComplete

`whenComplete` runs a callback when the future completes, whether normally or exceptionally. It is suitable for logging, metrics, and releasing resources:

~~~java
CompletableFuture<IndexResponse> future = asyncClient.index(i -> i
    .index("products")
    .id("bk-1")
    .document(product)
);

future.whenComplete((response, error) -> {
    if (error != null) {
        logger.error("Could not index product", error);
        return;
    }

    logger.info("Indexed product with version {}", response.version());
});
~~~

The callback must handle both branches. If you handle only the success response, asynchronous errors can go unnoticed because no exception is thrown at the method call site.

### Transforming results with thenApply

`thenApply` takes the future's result and transforms it into another value:

~~~java
CompletableFuture<String> productName =
    asyncClient.get(g -> g
            .index("products")
            .id("bk-1"),
        Product.class
    )
    .thenApply(response -> {
        if (!response.found() || response.source() == null) {
            return "unknown";
        }
        return response.source().name();
    });
~~~

`thenApply` does not call Elasticsearch again. It only transforms the received response. If the callback performs CPU-heavy work, use the `thenApplyAsync` variant with a dedicated executor so you do not occupy I/O completion threads.

### Chaining asynchronous operations with thenCompose

If the next step depends on the result of the previous step and itself returns a future, use `thenCompose`. This avoids nested `CompletableFuture<CompletableFuture<T>>` types:

~~~java
CompletableFuture<String> productDescription =
    asyncClient.get(g -> g
            .index("products")
            .id("bk-1"),
        Product.class
    )
    .thenCompose(response -> {
        if (!response.found() || response.source() == null) {
            return CompletableFuture.completedFuture("Product not found");
        }

        String name = response.source().name();

        return asyncClient.exists(e -> e
                .index("product-details")
                .id("bk-1")
            )
            .thenApply(exists -> exists.value()
                ? name + " has detail"
                : name + " has no detail"
            );
    });
~~~

In this example, the second request is dispatched only after the first completes. If two operations do not depend on each other, dispatch them in parallel instead of chaining sequentially.

### Error handling with exceptionally and handle

`exceptionally` converts a failed future into a fallback result:

~~~java
CompletableFuture<Product> productFuture =
    asyncClient.get(g -> g
            .index("products")
            .id("bk-1"),
        Product.class
    )
    .thenApply(response -> response.source())
    .exceptionally(error -> {
        logger.warn("Could not load product", error);
        return null;
    });
~~~

Use fallback values only when acceptable to business logic. For write operations, returning `null` after an error can mislead callers into believing the write succeeded. Represent outcomes explicitly with a dedicated result type or propagate the error.

`handle` receives both the result and the exception, allowing both branches to be normalized:

~~~java
CompletableFuture<OperationResult> resultFuture =
    asyncClient.index(i -> i
            .index("products")
            .id(product.sku())
            .document(product)
        )
        .handle((response, error) -> {
            if (error != null) {
                return OperationResult.failed(error);
            }
            return OperationResult.success(response.id());
        });
~~~

`OperationResult` in the example is an application-defined type. Its advantage is giving callers a uniform result type, though error details must be preserved for proper logging and retry decisions.

## 4. Combining Multiple Parallel Requests

When requests are independent, dispatching them concurrently reduces total wait time.

Example checking multiple documents:

~~~java
List<String> ids = Arrays.asList("bk-1", "bk-2", "bk-3");

List<CompletableFuture<ExistsResponse>> futures = ids.stream()
    .map(id -> asyncClient.exists(e -> e
        .index("products")
        .id(id)
    ))
    .collect(Collectors.toList());

CompletableFuture<Void> allDone =
    CompletableFuture.allOf(
        futures.toArray(new CompletableFuture<?>[0])
    );

CompletableFuture<List<Boolean>> results = allDone.thenApply(ignored ->
    futures.stream()
        .map(CompletableFuture::join)
        .map(ExistsResponse::value)
        .collect(Collectors.toList())
);
~~~

`CompletableFuture.allOf` completes when all input futures complete. It returns `CompletableFuture<Void>` and does not aggregate responses automatically. After all succeed, read each future to build the result list.

If one future fails, `allDone` also completes exceptionally and the downstream `thenApply` callback will not run. If you need per-request outcomes even when some requests fail, transform each future into a success/failure result type using `handle` before calling `allOf`.

Do not dispatch hundreds of thousands of futures simultaneously just because the API is non-blocking. Every request still consumes connections, memory, processing slots, and Elasticsearch resources. Limit in-flight requests using a semaphore, bounded queue, or framework concurrency controls. When the producer hits the limit, wait or slow down reading input data.

### When ingesting many documents

For large document volumes, the Bulk API is normally more efficient than sending individual requests per document. You can send multiple Bulk requests asynchronously, but still must bound:

- Number of concurrent Bulk requests.
- Documents and bytes per batch.
- Batches awaiting responses.
- Capacity of queues holding items for retry.
- Retry attempt count and backoff duration.

A Bulk response can contain both succeeded and failed items in the same HTTP response. Inspect the `errors` flag and each item, then retry only retryable items. Do not retry an entire batch if some items already succeeded.

## 5. Concurrency Limits and Backpressure

Async does not mean unlimited concurrency. If the application creates futures faster than Elasticsearch can process them, client- or server-side queues grow, leading to:

- Longer waits acquiring connections from the pool.
- Rising memory consumption holding unfinished requests/responses.
- Higher latency and timeouts.
- HTTP 429s from overloaded thread pools or indexing pressure.
- Cascading retries adding further load.

A simple approach uses a semaphore to cap concurrent requests. The example below assumes the producer runs on a dedicated worker thread, not an event-loop thread:

~~~java
Semaphore permits = new Semaphore(32);

for (Product product : products) {
    try {
        permits.acquire();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        break;
    }

    try {
        asyncClient.index(i -> i
                .index("products")
                .id(product.sku())
                .document(product)
            )
            .whenComplete((response, error) -> {
                try {
                    if (error != null) {
                        logger.error("Index failed: {}", product.sku(), error);
                    } else {
                        logger.debug("Indexed: {}", response.id());
                    }
                } finally {
                    permits.release();
                }
            });
    } catch (RuntimeException e) {
        permits.release();
        throw e;
    }
}
~~~

`acquire()` blocks the producer until a slot is available. Do not run this producer loop on a WebFlux event-loop thread or an I/O completion callback thread. In reactive pipelines, use the framework's backpressure/concurrency limits so the event loop is never blocked.

A semaphore is only an example. In production, use bounded queues, slot acquisition timeouts, and full-queue policies. If unable to accept more work, delay, return a busy error, or persist to a durable queue; never hold unbounded work in heap.

## 6. Distinguishing Timeout Types

An Elasticsearch request goes through multiple stages: waiting for a connection, establishing a connection, sending the request, Elasticsearch processing, receiving the response, and completing callbacks. Each timeout governs a different stage.

| Timeout | Layer | Meaning |
|---|---|---|
| Connection request timeout | HTTP connection pool | Maximum time waiting to lease a connection from the pool |
| Connect timeout | TCP/TLS | Time to establish the connection, including TLS handshake |
| Socket timeout | HTTP connection | Maximum I/O wait time on an established socket |
| Response timeout | HTTP request | Maximum duration waiting for response data |
| Application deadline | Java application | Maximum time the caller is willing to wait for the result |
| Server-side API timeout | Elasticsearch API | Server processing or wait limit per endpoint semantics |

No single timeout replaces all these limits. For example, a 5-second connect timeout does not help if a connected search runs for 90 seconds; a 2-second application deadline likewise does not replace the transport response timeout.

## 7. Configuring Timeouts in the REST 5 Client

With the REST 5 Client, timeouts are configured when constructing the client:

~~~java
Rest5Client restClient = Rest5Client.builder(
        new HttpHost("https", "es.example.net", 9200)
    )
    .setConnectionConfigCallback(c -> c
        .setConnectTimeout(Timeout.ofSeconds(5))
        .setSocketTimeout(Timeout.ofSeconds(30))
    )
    .setRequestConfigCallback(r -> r
        .setConnectionRequestTimeout(Timeout.ofSeconds(2))
        .setResponseTimeout(Timeout.ofSeconds(45))
    )
    .build();
~~~

Meaning of the illustrative values:

- Wait up to 2 seconds to acquire a connection from the pool.
- Wait up to 5 seconds to establish TCP/TLS.
- Cap socket I/O wait at 30 seconds.
- Cap response wait at 45 seconds.

These values are examples only. Tune them according to latency budgets, network characteristics, response sizes, query types, and upstream gateway timeouts. A heavy aggregation search may need a longer response timeout than a document existence check.

### Per-request timeouts

The REST 5 transport supports passing custom `RequestConfig` via `RequestOptions`/`Rest5ClientOptions`. Example increasing the response timeout for a reporting search:

~~~java
RequestConfig requestConfig = RequestConfig.custom()
    .setResponseTimeout(Timeout.ofSeconds(90))
    .setConnectionRequestTimeout(Timeout.ofSeconds(1))
    .build();

Rest5ClientOptions options = new Rest5ClientOptions.Builder(
    RequestOptions.DEFAULT.toBuilder()
        .setRequestConfig(requestConfig)
).build();

ElasticsearchAsyncClient reportingClient =
    asyncClient.withTransportOptions(options);

CompletableFuture<SearchResponse<Product>> reportFuture =
    reportingClient.search(s -> s
            .index("products")
            .size(1000),
        Product.class
    );
~~~

The derived client shares the underlying transport with the original client and overrides only transport options for calls made through it. There is no need to spin up an extra connection pool per timeout profile.

### Note on per-request timeout bug in certain 9.x patches

Elastic's Known Issues documentation records a bug in the REST 5 Client: several Java API Client 9.x releases ignored `RequestConfig` passed through `RequestOptions`, causing requests to fall back to the settings configured when `Rest5Client` was built.

Affected versions and fix milestones documented publicly:

| Client branch | Affected versions | Fixed in |
|---|---|---|
| 9.0–9.3 | Releases in the listed branches | 9.4.10 |
| 9.4 | 9.4.0–9.4.9 | 9.4.10 |
| 9.5 | 9.5.0–9.5.6 | 9.5.7 |

If you must run an affected release, configure timeouts at `Rest5Client` creation time to guarantee they take effect. For production, prefer a patched release and read Known Issues before relying on per-request timeouts.

## 8. Application Deadlines with CompletableFuture

Java 9+ provides `orTimeout` and `completeOnTimeout` on `CompletableFuture`.

`orTimeout` completes the future exceptionally with `TimeoutException` if the deadline expires:

~~~java
CompletableFuture<SearchResponse<Product>> searchFuture =
    asyncClient.search(s -> s
            .index("products")
            .query(q -> q
                .match(m -> m
                    .field("name")
                    .query("bike")
                )
            ),
        Product.class
    );

searchFuture.orTimeout(3, TimeUnit.SECONDS)
    .whenComplete((response, error) -> {
        if (error != null) {
            logger.warn("Search exceeded application deadline", error);
        } else {
            logger.info("Hits: {}", response.hits().total());
        }
    });
~~~

`orTimeout` bounds how long the application waits for the future's result. It does not replace connect/socket/response timeouts on the HTTP transport. Nor does a future completing with `TimeoutException` automatically prove Elasticsearch stopped processing the request. If you need to abort the request, use cancellation mechanisms supported by the transport and endpoint.

`orTimeout` and `completeOnTimeout` mutate the future instance they are invoked on. If multiple callers share one future with different deadlines, create a dependent future per caller before applying a timeout:

~~~java
CompletableFuture<SearchResponse<Product>> callerView =
    searchFuture.thenApply(Function.identity())
        .orTimeout(3, TimeUnit.SECONDS);
~~~

`callerView`'s deadline does not automatically apply to other dependent futures. Nor does it turn a timeout into an HTTP request cancellation.

`completeOnTimeout` completes the future with a default value instead of throwing `TimeoutException`:

~~~java
CompletableFuture<List<Product>> products =
    loadProductsAsync()
        .completeOnTimeout(Collections.emptyList(), 2, TimeUnit.SECONDS);
~~~

Use fallback values only when the substitute result makes business sense. Never return an empty list to hide write failures or trick callers into thinking an operation succeeded.

### Difference from get(timeout)

`get(timeout, unit)` waits for the result while blocking the calling thread:

~~~java
SearchResponse<Product> response =
    searchFuture.get(3, TimeUnit.SECONDS);
~~~

This fits tests, CLIs, or boundaries that are already blocking. Never call `get()` or `join()` on event-loop threads, servlet threads needed to serve other requests, or callback threads of the async pipeline itself.

`join()` also blocks, throwing `CompletionException` instead of `ExecutionException` on failure. Both should be used only at intentional async-to-sync boundaries.

### Java 8 and orTimeout

`orTimeout` and `completeOnTimeout` were introduced in Java 9. If an application runs Java 8 with the legacy 8.x client branch, these two methods are unavailable. You can rely on transport timeouts or a `ScheduledExecutorService` to enforce application deadlines; manage the scheduler and cancel scheduled tasks once requests complete.

## 9. Server-Side Elasticsearch Timeouts vs. Client-Side Timeouts

Some Elasticsearch APIs have their own timeout parameters. For instance, the Search API can limit search execution on the server:

~~~http
POST /products/_search?timeout=2s
{
  "query": {
    "match": {
      "name": "bike"
    }
  }
}
~~~

The search timeout is Elasticsearch's server-side search execution limit. If it expires, the response may contain partial results and `timed_out: true`. Applications must check this flag if business logic needs to know whether results are complete.

Other endpoints may have `master_timeout`, `timeout`, or wait conditions like `wait_for_active_shards` with their own semantics. Read each API's documentation; do not assume all of them represent total HTTP request duration.

All three can be configured together:

- Server-side API timeout to bound the work Elasticsearch executes per API semantics.
- Transport response timeout to bound waiting for the HTTP response.
- Application deadline to bound how long the caller waits for the result.

For example, an application might set a 5-second application deadline, a 6-second response timeout, and a 4-second search timeout. When a search hits the server limit, Elasticsearch gets a chance to return a response with timeout metadata before the application deadline expires. Real values must also budget for network, queuing, and response processing.

## 10. Cancelling Futures and Cancelling Elasticsearch Tasks

Distinguish three actions:

1. **Caller stops waiting:** the caller ignores the result or exceeds its deadline.
2. **Cancel HTTP request:** the client aborts the in-flight request on the transport and frees associated resources.
3. **Cancel Elasticsearch task:** the server receives a cancel command for a cancellable task and stops work according to that task's capabilities.

Calling `future.cancel(true)` requests cancellation of the future. The REST 5 transport is designed so that cancelling the request future aborts the in-flight HTTP request and releases resources. However, cancelling a wrapper future or a future already completed by `orTimeout` does not necessarily propagate to the root request. Verify behavior on your exact client version and do not treat application timeouts as server-side cancellations.

Even when an HTTP request is aborted, Elasticsearch may already have received and started executing the operation. Some server-side tasks do not stop immediately or do not support cancellation. For APIs that expose task IDs and support cancellation, use the Task Management API to send an explicit cancel request. Cancellation can still take time before the task finishes.

### Handling outcomes after cancellation

A future may complete with `CancellationException` or `CompletionException` wrapping the cancellation cause. Do not treat cancellation like a normal data error, and do not retry immediately if the caller simply no longer wants the result.

For write operations, timeout/cancellation does not prove the document was not written. If the client lost the response after Elasticsearch succeeded, retrying can duplicate the operation. Use stable IDs, idempotent operations, or version checks to determine state before resending.

## 11. Asynchronous Error Handling and Retries

Exceptions from `CompletableFuture` are often wrapped in `CompletionException` or `ExecutionException`. When logging, unwrap the root cause to classify it:

~~~java
static Throwable unwrap(Throwable error) {
    Throwable current = error;

    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }

    return current;
}
~~~

Error classification example:

~~~java
future.whenComplete((response, error) -> {
    if (error == null) {
        handleSuccess(response);
        return;
    }

    Throwable cause = unwrap(error);

    if (cause instanceof CancellationException) {
        logger.info("Request was cancelled");
    } else if (cause instanceof TimeoutException) {
        logger.warn("Application deadline expired", cause);
    } else {
        logger.error("Elasticsearch request failed", cause);
    }
});
~~~

Different error types require different policies:

| Error | Resolution |
|---|---|
| 400 mapping/validation | Fix the request or data; do not retry the same payload |
| 401/403 | Check credentials and privileges |
| 404 | Check index, alias, or document per API semantics |
| 409 conflict | Re-read state and handle concurrency/versioning |
| 429 rejected execution | Reduce concurrency and retry with backoff |
| 5xx | Evaluate transient errors, retry within bounds |
| Connect/response timeout | Check network, load, and whether the request may have executed |
| Cancellation | Stop the corresponding pipeline or record that caller no longer needs the result |

Retries must have a maximum attempt limit, exponential backoff, and jitter. Retry only recoverable errors. For the Bulk API, retry only failed items; for timeouts with uncertain outcomes, verify idempotency before resending.

## 12. Integrating with Spring MVC and WebFlux

Spring MVC can return `CompletableFuture` or `CompletionStage` from controllers so the Servlet container processes requests asynchronously:

~~~java
@GetMapping("/products/{id}")
public CompletableFuture<ProductDto> getProduct(@PathVariable String id) {
    return asyncClient.get(g -> g
            .index("products")
            .id(id),
        Product.class
    ).thenApply(response -> {
        if (!response.found() || response.source() == null) {
            throw new ProductNotFoundException(id);
        }
        return ProductDto.from(response.source());
    });
}
~~~

In Spring WebFlux, you can wrap the future into a `Mono`:

~~~java
@GetMapping("/products/{id}")
public Mono<ProductDto> getProduct(@PathVariable String id) {
    return Mono.fromFuture(
        asyncClient.get(g -> g
                .index("products")
                .id(id),
            Product.class
        )
    ).map(response -> {
        if (!response.found() || response.source() == null) {
            throw new ProductNotFoundException(id);
        }
        return ProductDto.from(response.source());
    });
}
~~~

Never call `block()` or `join()` on the WebFlux event loop to wait for Elasticsearch. Keep the pipeline asynchronous across the entire request path, and align transport timeouts and application deadlines with upstream gateway timeouts.

## 13. Monitoring Performance and Operations

After adopting the async client, measure both latency and pending work volume:

- In-flight request count and active connections.
- Connection pool wait time, connect time, and response time.
- p50, p95, p99 latencies by endpoint and workload type.
- Future completion rates: success, error, timeout, and cancellation.
- Retried requests, retried Bulk items, and retry backlog.
- Concurrent tasks, application-side queues, and producer backpressure events.
- HTTP 429s, thread pool rejections, indexing pressure, and breaker metrics in Elasticsearch.

Do not measure only total callback time. If callbacks perform heavy CPU processing, callback duration can look high even after the HTTP response arrived quickly. Separate network/response latency from post-response processing to pinpoint bottlenecks accurately.

When timeouts spike, correlate client timeouts with Elasticsearch logs, node stats, thread pool queues, GC, and load balancers. Increasing timeouts can hide visible errors without fixing growing queues or under-provisioned nodes.

## 14. Common Mistakes

- Calling `get()` or `join()` immediately after every async call, making code block again.
- Ignoring exceptions by registering only a success callback.
- Spawning one future per document without bounding concurrency.
- Using `allOf` and expecting it to automatically return a list of results.
- Treating `orTimeout` as if it were the HTTP transport's response timeout.
- Assuming a future timeout means Elasticsearch stopped executing the task.
- Retrying non-idempotent write operations after a timeout.
- Setting one very short timeout for every query type.
- Failing to account for connection pool wait time and TLS handshake time.
- Closing the transport while futures are still running.
- Using the async client with CPU-heavy callbacks running on I/O completion threads.
- Confusing the Elasticsearch Async Search API with `ElasticsearchAsyncClient`.

## 15. Implementation Checklist

- [ ] Create `ElasticsearchAsyncClient` from a shared transport and manage lifecycle at application scope.
- [ ] Use `whenComplete`/`handle` to handle both success and failure.
- [ ] Use `thenApply` to transform responses and `thenCompose` to chain dependent requests.
- [ ] Use `allOf` for independent request groups and collect responses explicitly.
- [ ] Cap in-flight requests with bounded queues or concurrency controls.
- [ ] Use the Bulk API for multi-document ingestion and handle item-level errors.
- [ ] Configure connection-request, connect, socket, and response timeouts on the REST 5 Client.
- [ ] Set application deadlines per latency budget; distinguish `orTimeout` from transport timeouts.
- [ ] Use server-side timeouts where supported and inspect partial/`timed_out` responses.
- [ ] Check Known Issues for your Java API Client patch, especially per-request `RequestConfig`.
- [ ] Cancel requests only when the caller truly no longer needs the result; verify cancellation effects.
- [ ] Ensure safe retries using stable IDs/idempotency and backoff with jitter.
- [ ] Never block event-loop threads with `get`, `join`, or `block`.
- [ ] Track in-flight counts, queues, timeouts, cancellations, 429s, and latency percentiles.
- [ ] Close the transport only after in-flight requests are handled per shutdown policy.

## References

- [Elastic: Blocking and asynchronous clients](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/blocking-async)
- [Elastic: Indexing single documents — asynchronous client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/indexing)
- [Elastic: REST 5 Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client)
- [Elastic: Initializing the REST 5 Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client/usage/initialization)
- [Elastic: Configuring REST 5 Client timeouts](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client/config/timeouts)
- [Elastic: Java client known issues](https://www.elastic.co/docs/release-notes/elasticsearch/clients/java/known-issues)
- [Elastic: Elasticsearch Async Search API](https://www.elastic.co/docs/solutions/search/async-search)
- [Elastic: Task management API](https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-tasks)
