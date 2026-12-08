# Logging, Metrics, Retries, and Closing Resources on Application Shutdown

The Elasticsearch Java API Client typically runs long-lived inside backend services, workers, and Spring Boot applications. In production, successfully calling APIs is only part of operational readiness. Applications must also log enough detail to investigate failures, export metrics to track latency and failure rates, perform bounded retries for transient faults, and release connection pools cleanly when the process shuts down.

A sound configuration distinguishes transport-layer failures from HTTP/API errors, keeps credentials and sensitive data out of logs, avoids retrying unsafe requests, and assigns a single owner responsible for closing the transport. The Java API Client is built on a shared `ElasticsearchTransport`; this transport owns the low-level REST client and connection pool.

## 1. Layers to Observe

As requests travel from the application to Elasticsearch, they can be observed across three layers:

| Layer | What to monitor | Examples |
|---|---|---|
| Application/API | Operation, processing duration, document counts, business outcome | Search, index, bulk, reindex |
| HTTP transport | Connections, node failovers, timeouts, response statuses, and I/O errors | Connection reset, socket timeout, node marked failed |
| Elasticsearch cluster | CPU, heap, thread pools, shards, indexing/search/merge, and rejections | Growing search queue, write rejections, shard recovery |

The Java client provides visibility from the application side. Elasticsearch node/cluster stats and monitoring APIs provide the server-side view. Both sides should be correlated by timestamp and correlation ID to tell whether slow requests stem from the client, network, proxy, or cluster.

```mermaid
flowchart TD
    A[Application service] --> B[Logging + Micrometer metrics]
    A --> C[ElasticsearchClient]
    C --> D[ElasticsearchTransport]
    D --> E[Low-level REST client]
    E --> F[HTTP/TLS network]
    F --> G[Elasticsearch cluster]
    G --> H[Node/cluster metrics]
    B --> I[Observability platform]
    H --> I
```

## 2. Application-Layer Request Logging

Log inside the service method wrapping the operation, where the application knows the business intent and can attach a correlation ID. Useful log fields typically include:

- Operation name: `search`, `index`, `bulk`, `delete`, or `cluster_health`.
- Normalized index alias or resource group.
- Client-side elapsed duration and server-reported `took`.
- Hit count or bulk item count, where appropriate.
- `timed_out`, shard failures, or partial result status.
- HTTP/API error class and correlation ID.

Example with SLF4J:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class ProductSearchService {
    private static final Logger log =
        LoggerFactory.getLogger(ProductSearchService.class);

    public void logSearchResult(SearchResponse<Product> response,
                                long elapsedMs,
                                String requestId) {
        long hitCount = response.hits().hits().size();
        int failedShards = response.shards() == null
            ? 0
            : response.shards().failed();

        log.info(
            "Elasticsearch search completed requestId={} index={} " +
            "hits={} tookMs={} clientElapsedMs={} timedOut={} failedShards={}",
            requestId,
            "products",
            hitCount,
            response.took(),
            elapsedMs,
            response.timedOut(),
            failedShards
        );
    }
}
```

`requestId` should be generated or propagated from the HTTP/message consumer layer and placed in MDC if the system uses structured logging. Do not write full Query DSL, document `_source`, passwords, API keys, bearer tokens, or `Authorization` headers into default logs. Queries can contain personal data, customer records, or sensitive business criteria.

### Logging errors without losing stack traces

I/O failures typically surface as `IOException`, whereas HTTP/API errors are represented by the Java API Client's corresponding exception, usually `ElasticsearchException` or a related runtime class:

```java
try {
    SearchResponse<Product> response = client.search(
        request,
        Product.class
    );
    return response;
} catch (IOException e) {
    log.warn("Elasticsearch transport failure requestId={}", requestId, e);
    throw e;
} catch (RuntimeException e) {
    log.error("Elasticsearch API failure requestId={}", requestId, e);
    throw e;
}
```

Log exceptions with stack traces at the layer responsible for handling the failure. Avoid logging the same exception repeatedly at every layer, which creates log noise. If an exception carries request/response bodies or URLs with sensitive parameters, verify redaction policies before shipping logs to centralized storage.

### HTTP wire logging

Low-level HTTP clients can support request/response tracing for special incident investigations. Wire/trace logging can expose headers, payloads, and sensitive values; enable it only in test environments or tightly controlled, time-boxed investigation windows with redaction guarantees. Never leave verbose HTTP logging enabled continuously in production.

## 3. Tracking Node Failures in the Low-Level REST Client

When using the classic `RestClient`, you can configure a `FailureListener` to receive notifications when a node is marked dead after a failed request:

```java
import org.elasticsearch.client.Node;
import org.elasticsearch.client.RestClient;

RestClient restClient = RestClient.builder(
    new HttpHost("es-01.internal", 9200, "https"),
    new HttpHost("es-02.internal", 9200, "https")
).setFailureListener(new RestClient.FailureListener() {
    @Override
    public void onFailure(Node node) {
        log.warn("Elasticsearch node request failed node={}", node);
    }
}).setMaxRetryTimeoutMillis(30_000)
 .build();
```

This listener helps detect node endpoints encountering connection or request failures at the low-level client layer. It does not replace operation-level logs and is not a comprehensive health-checking system. Avoid logging sensitive details inside node descriptions if internal hostnames must be protected.

The REST client includes node selection and handles certain connection errors by trying another node when multiple endpoints are configured. `setMaxRetryTimeoutMillis` caps the total time spent across low-level retry attempts. This mechanism does not mean all HTTP statuses or business operations are safely retried; the application must still handle returned errors and govern business-level retries.

## 4. Application-Side Metrics with Micrometer

Metrics help track trends and set alerts. Essential metrics for a Java client include:

| Metric | Meaning | Used to detect |
|---|---|---|
| Request count | Request volume by operation and outcome | Abnormal traffic spikes or drops |
| Request duration | Client-side time waiting for operation completion | Rising latency, timeouts |
| Error count | Failures by error group | Network, API, timeout, or rejection errors |
| Retry count | Application-layer retry attempts | Unstable endpoints/cluster or overload |
| Bulk item failure | Failed items inside bulk responses | Partial write failures |
| In-flight requests | Currently active concurrent requests | High concurrency, pool or server saturation |

With Spring Boot, Micrometer is typically already wired via Actuator and a configured registry. You can use `MeterRegistry` to time a search:

```java
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public SearchResponse<Product> search(SearchRequest request)
        throws IOException {
    Timer.Sample sample = Timer.start(meterRegistry);
    String outcome = "success";

    try {
        SearchResponse<Product> response = client.search(
            request,
            Product.class
        );

        if (response.timedOut() ||
            (response.shards() != null && response.shards().failed() > 0)) {
            outcome = "partial";
        }
        return response;
    } catch (IOException e) {
        outcome = "io_error";
        throw e;
    } catch (ElasticsearchException e) {
        outcome = "api_error";
        throw e;
    } finally {
        sample.stop(Timer.builder("elasticsearch.client.request")
            .description("Time spent waiting for Elasticsearch requests")
            .tag("operation", "search")
            .tag("outcome", outcome)
            .register(meterRegistry));
    }
}
```

`SearchRequest` and `Product` are application types. The example measures total time calling the client and awaiting the response on the application side; this differs from `response.took()`, which measures server-side execution time in Elasticsearch. Tracking both distinguishes server execution from network, serialization, and client-side overhead.

### Choosing low-cardinality metric tags

Metric tags must have a small, bounded set of values. Good examples:

- `operation`: `search`, `index`, `bulk`, `delete`.
- `outcome`: `success`, `partial`, `io_error`, `api_error`.
- `cluster`: a stable configured environment or cluster name.

Never use per-request changing values as tags—such as `requestId`, user IDs, document IDs, query text, full URLs, or dynamically generated index names. High-cardinality tags explode time-series counts, memory usage, and monitoring backend costs. Use traces and logs to inspect individual requests.

### Histograms and percentiles

Timers can be configured to publish histograms or percentiles depending on registry capabilities. In Spring Boot, configure metric distributions via `MeterFilter` or Micrometer properties. Track p50, p95, and p99 alongside throughput and error rates; averages alone can hide a tail of very slow requests.

Do not enable percentile histograms across high-cardinality tag combinations. Select critical operations and buckets aligned with your service SLOs.

## 5. Correlating with Elasticsearch-Side Metrics

Client-side metrics do not reveal the full cause inside the cluster. When latency climbs, inspect node stats:

```http
GET _nodes/stats/jvm,process,fs,thread_pool,indices
GET _cluster/health
GET _cat/thread_pool?v
```

Common correlations:

| Application side | Elasticsearch side to inspect |
|---|---|
| Search latency p95/p99 climbs | Search thread pool queue/rejected, CPU, heap, shard count |
| Bulk latency and item failures climb | Write/bulk thread pool, indexing pressure, ingest pipelines, disk I/O |
| Timeouts or I/O errors climb | Node availability, network, GC pauses, transport/HTTP logs, and proxies |
| Retry count climbs | Node failures, cluster health, shard relocations, and server rejections |
| In-flight requests climb steadily | Request concurrency, pool wait, search/write queues, and application limits |

Do not collapse client and server metrics into a single number. Record the measurement source and time unit clearly so you know whether latency reflects client-observed duration or server processing time.

## 6. Retries: Distinguishing Transient Errors from Non-Recoverable Ones

Retries help requests survive brief disruptions, but improper retries amplify load and create duplicate data. Classify errors before deciding:

| Error | Usually appropriate action |
|---|---|
| `400` / request validation or mapping error | Do not retry; fix request or mapping |
| `401` authentication | Do not retry continuously; check credentials, tokens, and rotation |
| `403` authorization | Do not retry; fix roles/privileges |
| `404` missing index/document | Handle per business logic; do not retry blindly |
| `409` version/conflict | Read state and resolve conflict per application logic |
| `429` rejected/too many requests | Bounded retry with backoff while reducing concurrency |
| `502`, `503`, `504` | Possibly transient upstream failure; bounded retry if operation is safe |
| `IOException`, connection reset, or timeout | Retry if deadline remains and the operation is idempotent |

This list is a classification guide, not an absolute rule for every endpoint. For example, a `404` may be a configuration mistake or a valid outcome of an existence check. Base decisions on the specific API and business flow.

### Exponential backoff and jitter

Never retry immediately on a fixed short interval because multiple clients can stampede together. Exponential backoff lengthens delays across attempts; jitter adds randomness to spread retry bursts out.

Example formula:

```text
delay = min(maxDelay, baseDelay * 2^(attempt - 1))
wait  = random(0, delay)
```

An illustrative configuration might use `baseDelay = 100 ms`, `maxDelay = 2 s`, at most 3–5 attempts, and an overall deadline matching the request SLO. Real parameters should be benchmarked and coordinated with timeouts on HTTP clients, gateways, and upstreams.

Retries must cap both attempt counts and total elapsed time. Once the deadline expires, return an error to the caller or route the message to a retry queue/dead-letter flow according to application architecture.

### Idempotency before retrying write operations

A timeout does not prove the server did not execute the operation. The client may lose the response after Elasticsearch wrote successfully. Resending a request that creates a new document with a random ID can produce duplicate records.

Ways to reduce risk:

- Use deterministic document IDs derived from business keys when appropriate.
- Use `create` when you need to detect an already existing document ID.
- For updates, design operations so repeated runs do not corrupt state.
- Record idempotency keys in the application layer or message consumer.
- For bulk requests, retry only retryable failed items; never resend already succeeded items in the batch.

Not every write is idempotent. For instance, incrementing a counter via script can run twice and produce wrong values if retried after a timeout without verifying state.

## 7. Handling Bulk API and Partial Failures

The Bulk API can return an HTTP success for the overall request while one or more items inside fail. Always inspect `errors()` and every item:

```java
BulkResponse response = client.bulk(bulkRequest);

if (response.errors()) {
    for (var item : response.items()) {
        if (item.error() != null) {
            log.warn(
                "Bulk item failed index={} id={} status={} type={}",
                item.index(),
                item.id(),
                item.status(),
                item.error().type()
            );
        }
    }
}
```

Do not log document sources or error messages containing sensitive data unless redacted. For each failed item:

- Mapping/validation errors: route to dead-letter or fix data; do not retry raw payload.
- `429` or transient errors: retry that item with bounded backoff.
- `409` conflict: handle per create/update and versioning semantics.
- Missing index or permission errors: fix configuration or privileges before resending.

Retain the redacted document ID, operation type, and error status for investigation. Never check only the Bulk API's HTTP status and treat the whole batch as successful.

## 8. Combining Retries with Circuit Breakers and Backpressure

When Elasticsearch is overloaded, retries can add load faster than the cluster recovers. A circuit breaker pauses downstream calls once error rates or latencies cross a threshold, giving the system time to stabilize. Backpressure bounds pending requests or throttles bulk producer rates.

A common handling flow:

1. Bound concurrency at application worker or request layers.
2. On transient errors, retry with backoff and jitter within the deadline.
3. When failures exceed the threshold, open the circuit breaker and fail fast or enqueue work.
4. After a cool-down period, allow probe requests to test whether the service recovered.
5. Once the cluster stabilizes, ramp load gradually instead of replaying the entire backlog at once.

Circuit breakers do not replace timeouts and retries; all three must be tuned together. If an upstream gateway times out in 5 seconds while a client keeps retrying for 30 seconds, requests keep running after callers gave up and add background load.

## 9. Closing the Transport and Managing Client Lifecycle

`ElasticsearchClient` uses `ElasticsearchTransport`; with `RestClientTransport`, the low-level `RestClient` manages connection pools and HTTP resources. Create one shared client for the application lifecycle; never create/close a client per request.

Standalone program example:

```java
RestClient restClient = RestClient.builder(
    new HttpHost("es-prod.internal", 9200, "https")
).build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper()
);

try {
    ElasticsearchClient client = new ElasticsearchClient(transport);
    var info = client.info();
    System.out.println(info.clusterName());
} finally {
    transport.close();
}
```

Under this ownership model, the transport is responsible for closing the underlying low-level client. Do not close the same resource from multiple places or call `close()` after every request.

### Spring Boot singleton bean

In Spring Boot, register the transport as a singleton bean and let Spring close it when the application context stops:

```java
@Configuration
public class ElasticsearchConfiguration {

    @Bean(destroyMethod = "close")
    ElasticsearchTransport elasticsearchTransport() {
        RestClient restClient = RestClient.builder(
            new HttpHost("es-prod.internal", 9200, "https")
        ).build();

        return new RestClientTransport(
            restClient,
            new JacksonJsonpMapper()
        );
    }

    @Bean
    ElasticsearchClient elasticsearchClient(
            ElasticsearchTransport transport) {
        return new ElasticsearchClient(transport);
    }
}
```

In production, add CA trust, API key, timeouts, and metrics when building `RestClient`. Only the transport bean owns closing the resource; the `ElasticsearchClient` bean uses the transport without closing it itself.

### Closing the client on application shutdown

A safe shutdown sequence should:

1. Remove the application from load balancers/readiness probes so no new traffic arrives.
2. Stop consumers, schedulers, and producers generating new Elasticsearch requests.
3. Wait for in-flight requests to complete within a grace period.
4. Complete or cancel async tasks per policy; close any open PITs owned by the application.
5. Close `ElasticsearchTransport` exactly once.
6. Log the shutdown outcome and allow the process to exit.

Do not close the transport while `CompletableFuture` calls or synchronous requests are still using the connection pool. If the shutdown grace period expires, apply an explicit policy for remaining requests rather than leaving resources dangling outside the process lifecycle.

## 10. Async Operations and Shutdown

`ElasticsearchAsyncClient` shares the transport. When dispatching asynchronous requests, monitor both completion latency and errors in callbacks:

```java
CompletableFuture<SearchResponse<Product>> future =
    asyncClient.search(s -> s
        .index("products")
        .query(q -> q.matchAll(m -> m)),
        Product.class
    );

future.whenComplete((response, error) -> {
    if (error != null) {
        log.warn("Async Elasticsearch request failed", error);
        requestFailureCounter.increment();
        return;
    }

    log.debug("Async Elasticsearch request completed tookMs={}",
        response.took());
});
```

The snippet assumes `asyncClient` and `requestFailureCounter` are configured. In practice, record duration from submission to future completion, classify exceptions, and ensure callbacks never log sensitive data.

During shutdown, stop creating new futures and wait for running futures within a bounded timeout. Do not call `transport.close()` immediately after submitting requests because async operations may still be in progress.

## 11. Recommended Alerts and SLOs

Do not alert on a single failed request. Combine error rates, latency percentiles, and throughput over a time window:

| Signal | Suggested alert | Next investigation |
|---|---|---|
| Search p95/p99 persistently exceeds SLO | Latency degradation | Queries, shard fan-out, search queues, CPU/heap |
| Rising `429` rate | Rejection/backpressure | Bulk concurrency, write/search pools, and indexing pressure |
| Rising I/O errors or timeouts | Transport instability | Node failures, network, proxies, and server logs |
| Persistently elevated retry rate | Unstable downstream or overload | Failure listener, cluster health, node stats |
| Rising Bulk item failures | Partial write failures | Classify item errors, mappings, and permissions |
| In-flight requests not draining | Hung requests or concurrency exceeding capacity | Client timeouts, socket timeouts, server tasks, and pools |
| Shutdown fails to finish within grace period | Active requests/futures or unstopped consumers | In-flight tracking, PIT cleanup, and shutdown ordering |

Specific thresholds must be grounded in your service's baseline and SLOs. Separate alerts for authentication/authorization errors from transport errors so automated systems do not retry bad credentials or missing permissions.

## 12. Common Operational Mistakes

| Mistake | Consequence | Proper practice |
|---|---|---|
| Logging full requests/responses | Leaks API keys, PII, or huge payloads | Log redacted metadata, request IDs, and error classes |
| Using query/user IDs as metric tags | Explodes cardinality | Use only small-cardinality tags; use traces/logs for specifics |
| Retrying every exception | Repeats invalid requests and amplifies load | Classify errors, bound retries, and enforce deadlines |
| Retrying writes after timeout without idempotency | Duplicate documents or double updates | Use stable IDs and verify state before retrying |
| Checking only Bulk API HTTP status | Misses item-level failures in responses | Inspect `errors()` and every item |
| Creating a client per request | Wastes handshakes, sockets, and threads; leaks pools | Share a singleton client/transport |
| Closing both `RestClient` and transport from multiple places | Double-close and confusing lifecycle ownership | Designate one owner to close the transport |
| Closing transport immediately on `SIGTERM` | Breaks in-flight requests/futures | Drain in-flight work before closing |
| Leaving wire logging permanently enabled | Exposes sensitive data and inflates log volume | Enable only for time-boxed troubleshooting in controlled environments |

## 13. Production Checklist

- [ ] Log operation, request ID, elapsed time, and outcome; redact credentials and sensitive payloads.
- [ ] Track request counts, p95/p99 latencies, error rates, retries, and in-flight requests.
- [ ] Use low-cardinality metric tags; never tag by request ID or document ID.
- [ ] Correlate client metrics with Elasticsearch node/cluster stats.
- [ ] Record node failures with a listener if using the low-level REST client.
- [ ] Classify 4xx, 429, 5xx, `IOException`, and timeouts before retrying.
- [ ] Use exponential backoff, jitter, max attempts, and an overall deadline.
- [ ] Ensure idempotency for write operations that may be retried.
- [ ] Inspect every item in Bulk responses.
- [ ] Bound concurrency and apply backpressure/circuit breakers where needed.
- [ ] Share one transport/client across the application lifetime.
- [ ] Assign one owner to close the transport and avoid double-closing.
- [ ] Stop accepting new requests, drain in-flight work, and finish async tasks before shutdown.
- [ ] Close PITs and dependent resources before closing the transport.

Logging, metrics, retries, and shutdown are all parts of the same connection lifecycle. Logs need enough context without leaking data; metrics must measure latency and errors with low cardinality; retries must be bounded and applied only when operations are safe; and the transport must be reused and closed only after the application has drained active requests. Applied consistently, these practices make the Java API Client far easier to operate and troubleshoot in production.
