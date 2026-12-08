# Application-Side Timeouts, Bounded Retries, and Circuit Breakers

Applications connect to Elasticsearch over a network, HTTP clients, and connection pools. Even when the cluster is running, a query can fail because a connection cannot be acquired, TCP/TLS setup fails, a node is overloaded, a proxy returns an error, or a response arrives late. During prolonged incidents, waiting requests can exhaust the application's threads and connections, spreading failures to features that do not even depend on Elasticsearch.

Three mechanisms help control this situation: **timeouts**, **bounded retries**, and **circuit breakers**. They solve distinct problems:

- Timeouts bound waiting at a single stage or across the entire processing flow.
- Retries re-attempt a transient error when the operation can be safely executed again.
- Circuit breakers temporarily stop sending requests when a dependency repeatedly fails or responds too slowly, then probe again once recovery time has elapsed.

These mechanisms must work alongside connection pools, concurrency limits, rate limits, and system observability. Excessive retries can overload the cluster further; overly short timeouts can make the application give up while Elasticsearch is still processing; circuit breakers also do not independently cap concurrent in-flight requests.

## 1. Classifying error types when calling Elasticsearch

Before choosing a policy, categorize errors by root cause and recoverability.

| Scenario | Example | Appropriate action |
|---|---|---|
| Configuration or input error | Invalid Query DSL, nonexistent field, mapping conflict | Return error to caller, fix request or mapping; do not auto-retry |
| Authentication and authorization error | HTTP 401 or 403 | Fix credentials or privileges; do not retry continuously |
| Resource not found | Index or alias does not exist, HTTP 404 | Handle per business logic; retry only if an async index creation flow is underway with clear justification |
| Transient overload | HTTP 429, full queue, or thread pool rejection | Throttle rate, back off, then retry with bounds if operation is safe |
| Transient gateway or node error | HTTP 502, 503, 504 from proxy or serving tier | Can retry with bounds, backoff, and deadline |
| Connection error | Connection reset, transient DNS, unable to establish connection | Can retry after confirming the error is transient |
| Slow response | Search takes too long, connection pool waits long | Measure each stage, set proper budgets, limit concurrency, and consider a circuit breaker |
| Uncertain outcome after timeout | Write request reached cluster but app never got response | Check idempotency and data state before retrying |

Never lump every exception into "Elasticsearch unavailable." Mapping errors, permission errors, business errors, and overload errors require different handling. If every error triggers retries, the application will repeat requests guaranteed to keep failing.

## 2. Distinguishing timeout layers

A request passes through multiple stages. Each stage can have its own timeout, yet total processing time must stay within the budget committed by the application's API.

### 2.1. Connection pool acquisition timeout

HTTP clients typically maintain a connection pool to reuse TCP/TLS connections. When all connections are busy, new requests must wait for a connection to return to the pool.

Connection request timeout (or connection lease timeout) bounds the wait to acquire a connection. Without a bound, requests can sit in client queues too long and hold application threads hostage.

Monitor:

- Leased, available, and pending connection counts.
- Connection acquisition wait times.
- Requests rejected or timed out due to pool exhaustion.
- Relationship between pool size, concurrency, and Elasticsearch response time.

Do not solve pool exhaustion by increasing pool size indefinitely. Too many concurrent connections can put extra load on Elasticsearch. Find why requests hold connections too long, limit concurrency, and size the pool according to cluster capacity.

### 2.2. Connect timeout

Connect timeout limits the time spent establishing a TCP connection, including the TLS handshake in corresponding client configurations. It helps when a node is unreachable, DNS or networking has issues, or TLS handshakes stall.

Connect timeout does not bound how long Elasticsearch spends processing a query once the connection is established. The value should cover normal network latency and handshakes, especially when applications call through proxies or across regions.

### 2.3. Socket timeout and response timeout

Socket timeout generally bounds I/O waiting on an established socket. Response timeout bounds how long the client waits for response data. Exact behavior depends on the HTTP client and Elasticsearch Java client version.

One key operational detail: Elasticsearch documentation advises against setting short response timeouts in HTTP clients. Some APIs can take several minutes to complete; if the client gives up early and resends the request, the old request may still sit in the cluster's queue. Retries add load and make both calls finish even later. For non-idempotent operations, timeouts also leave the application unsure whether the prior write succeeded.

Therefore:

- Prioritize explicit bounds on connection acquisition and connection setup.
- Set socket/response timeouts only after measuring processing durations per API type and understanding the impact of client cancellation.
- Avoid applying one short response timeout to every operation, especially bulk, reindex, snapshot, or long analytical queries.
- For long-running tasks, consider async APIs and task tracking instead of holding an HTTP request open indefinitely.
- Use TCP keepalive and health checks to detect dead connections; do not rely on short response timeouts as the sole way to detect network loss.

### 2.4. Application deadline

The application deadline is the total time budget a business operation is allowed to consume. It includes pool wait, connection setup, sending the request, Elasticsearch execution, receiving the response, deserialization, backoff, and retries.

If an API gateway allots 1,000 ms for a request, the service must reserve budget for authentication, business logic, and response building. The budget dedicated to Elasticsearch must be smaller than the incoming deadline. Retries should run only when enough time remains to complete another attempt.

You can model the budget as follows:

\[
T_{total} = T_{pool} + T_{connect} + \sum_{i=1}^{n} T_{attempt_i} + \sum_{i=1}^{n-1} T_{backoff_i} + T_{application}
\]

Where `n` is the total number of attempts, including the initial call. If remaining deadline is insufficient for a meaningful attempt, stop retrying and return a handleable error rather than waiting further.

Resilience4j `TimeLimiter` can bound a `Future` or `CompletionStage`. `cancelRunningFuture: true` requests future cancellation upon timeout, but does not guarantee Elasticsearch stopped executing the request server-side. With synchronous clients wrapped in an executor, a caller giving up may only release the calling thread later while the request continues running. Prefer async APIs and transport-supported cancellation; you must still handle uncertain server-side outcomes.

Illustrative example for a fast lookup API:

| Component | Example budget |
|---|---:|
| Total endpoint deadline | 1,000 ms |
| Authentication, business logic, and response building | 150 ms |
| Elasticsearch call budget | 700 ms |
| Buffer headroom | 150 ms |

If policy allows at most two attempts, each budgeted at 250 ms with a 100 ms backoff, expected total is `250 + 100 + 250 = 600 ms`, excluding connection acquisition and application overhead. This is merely a budgeting example; real values must reflect p95/p99 latency and client cancellation support. Do not force inherently long operations into this same budget.

### 2.5. Server-side Elasticsearch search timeout is not an HTTP timeout

The Search API has a `timeout` parameter to bound search execution time per shard. When time expires, Elasticsearch can return partial results and mark `timed_out`; the response also reports succeeded or failed shard counts.

Example:

```http
POST /products/_search?timeout=500ms&allow_partial_search_results=false
{
  "query": {
    "match": {
      "name": "noise cancelling headphones"
    }
  }
}
```

The search timeout parameter does not bound TCP setup, pool acquisition, or network response transfer. Nor is it equivalent to a hard deadline for the entire HTTP request. Always inspect `timed_out`, `_shards.failed`, and partial result policies before treating a response as complete.

If the product accepts partial results, surface that status clearly in the application API. If not, set `allow_partial_search_results=false` and handle the error appropriately. Never silently pass off an incomplete result as a completely successful one.

## 3. Configuring timeouts for Java and Spring Data Elasticsearch

### 3.1. Spring Data Elasticsearch

Spring Data Elasticsearch provides `ClientConfiguration` to configure connect timeout and socket timeout. The example below uses the imperative client and HTTPS:

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.elasticsearch.client.ClientConfiguration;
import org.springframework.data.elasticsearch.client.elc.ElasticsearchConfiguration;

@Configuration
public class ElasticsearchClientConfig extends ElasticsearchConfiguration {

    @Override
    public ClientConfiguration clientConfiguration() {
        return ClientConfiguration.builder()
            .connectedTo("es.internal.example:9200")
            .usingSsl()
            .withConnectTimeout(Duration.ofSeconds(2))
            .withSocketTimeout(Duration.ofSeconds(30))
            .build();
    }
}
```

The `2s` and `30s` values are illustrative. Connect timeout limits the connection phase; socket timeout controls I/O waiting on the socket in the underlying HTTP client. Measure workloads and check Elasticsearch timeout recommendations before selecting production values. With reactive clients, never block the event loop with blocking waits or `Thread.sleep`.

Spring Data exposes callbacks to customize the underlying HTTP client further, including the connection manager and request configuration. Callback names depend on the client type and Spring Data Elasticsearch version. Verify exact `Rest5Client` or legacy client configurations before applying examples from another version.

### 3.2. Elasticsearch Java REST 5 client

With the Java REST 5 client, timeouts serve distinct roles:

| Timeout | Configuration | Purpose |
|---|---|---|
| Connect | `ConnectionConfig` | Establish TCP/TLS connection |
| Socket | `ConnectionConfig` | Wait for I/O on an established socket |
| Connection request | `RequestConfig` | Wait to lease a connection from the pool |
| Response | `RequestConfig` | Wait for response data |

Example configuring connect, socket, and connection request timeouts:

```java
import org.apache.hc.core5.util.Timeout;
import org.apache.hc.core5.http.HttpHost;
import org.elasticsearch.client.Rest5Client;

Rest5Client restClient = Rest5Client.builder(
        new HttpHost("https", "es.internal.example", 9200))
    .setConnectionConfigCallback(connection -> connection
        .setConnectTimeout(Timeout.ofSeconds(2))
        .setSocketTimeout(Timeout.ofSeconds(30)))
    .setRequestConfigCallback(request -> request
        .setConnectionRequestTimeout(Timeout.ofSeconds(1)))
    .build();
```

The example intentionally omits a short response timeout. If a specific workload needs its own response timeout, configure it per request type, test under realistic load, and verify transport cancellation behavior. Note that some Java client 9.x releases ignored per-request `RequestConfig`; this bug was fixed in 9.4.10, 9.5.7, and 9.6.0 across respective release branches. Check known issues for your exact version before relying on per-request timeouts.

## 4. Designing bounded retries

Retries help when errors are likely to resolve after a brief interval. They are not a fix for misconfigurations, mapping errors, permission issues, or malformed queries.

### 4.1. Selecting retryable errors

A policy typically starts with a narrow allowlist:

- HTTP 429: cluster is overloaded or rejecting requests; wait and retry with backoff.
- HTTP 502, 503, 504: potentially transient gateway or serving-tier errors; retry with bounds if the operation is safe.
- Certain transient connection or I/O errors: retry only after classifying HTTP transport exceptions.
- Timeouts: retry only if sufficient deadline remains and the operation is idempotent or has duplicate-write protection.

Do not retry by default for:

- HTTP 400 from invalid queries or mappings.
- HTTP 401/403 from authentication or authorization failures.
- HTTP 404 from missing indices, aliases, or documents, unless business logic includes an async resource creation flow.
- HTTP 409 from version conflicts; read the latest state and handle optimistic concurrency per business rules.
- Parsing, serialization, validation, or application logic errors.

Elasticsearch returns HTTP 429 when the cluster is too busy. Wait briefly; if 429 continues, increase wait intervals via exponential backoff. Immediate tight-loop retries pile extra load onto already overloaded nodes.

### 4.2. Bounding attempt counts

Resilience4j's `maxAttempts` includes the initial call. For example, `maxAttempts: 3` means at most three calls total: one initial attempt and two retries.

Bound all three dimensions:

1. Maximum number of attempts.
2. Wait duration between attempts.
3. Overall deadline of the business operation.

Never use unbounded retries. A good retry policy must finish before the external request deadline expires and must release connections/threads when success is no longer feasible.

### 4.3. Exponential backoff and jitter

Exponential backoff increases the wait interval after each failure. A common formula is:

\[
delay_n = \min(cap, base \times 2^{n-1})
\]

Jitter adds randomness so multiple instances do not retry simultaneously in lockstep after an error wave.

Example with `base = 100 ms`, `cap = 1,000 ms`:

| Wait # | Backoff without jitter |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,000 ms (hit cap) |

In production, full jitter can be used: randomly choose a delay from `0` to the computed backoff value. For 429 retries, prioritize honoring retry guidance from the server or gateway if provided.

### 4.4. Retries must consider idempotency

A timeout does not prove Elasticsearch did not execute the request. The server may have committed the document while the response was lost in transit. Resending a non-idempotent operation can duplicate data or apply mutations multiple times.

| Operation | Retry risk | Mitigation |
|---|---|---|
| Search/Get | Usually safe, though still consumes resources | Retry with bounds and check deadline |
| Index via `PUT` with explicit `_id` and identical payload | Usually idempotent on document state, if ingest pipelines have no side effects | Safe to retry when same ID, payload, and version semantics hold |
| Index via `POST /_doc` with auto-generated ID | Can create duplicate documents | Use deterministic business IDs or idempotency keys |
| Create with `op_type=create` | First attempt may succeed, retry returns 409 | On retry, verify whether existing document matches payload |
| Update incrementing a counter or appending to an array | Can apply multiple times | Use versions/sequences or design idempotent updates |
| Bulk | Some items succeed while others fail | Retry only failed items with retryable errors; never blindly resend the entire batch |

For bulk operations, inspect `errors` and individual elements in `items`. Overall HTTP status can succeed even when certain items failed. Retry only items with transient failures, preserve IDs, and enforce business ordering if records depend on one another.

### 4.5. Avoiding retry storms and layered retries

Retries can exist at multiple layers: HTTP transport, Elasticsearch client, service, gateway, and message consumers. If each layer retries three times, one logical request can multiply into many backend calls.

The Java API Client delegates part of transport handling such as connection pooling, node discovery, and retries to the underlying HTTP client. Check the transport's active policy before adding service-level retries. Document clearly which layer owns retries, maximum attempts per layer, and maximum requests that can hit the cluster. Avoid retrying the same failure across multiple layers without a shared deadline. For message queues, account for redelivery counts and dead-letter policies as well.

## 5. Application-side circuit breakers

An application circuit breaker tracks Elasticsearch call outcomes and temporarily blocks requests when the dependency shows signs of ill health. Resilience4j provides an implementation with three main states.

| State | Behavior |
|---|---|
| `CLOSED` | Permits calls to Elasticsearch and tracks error/slow-call rates in a sliding window |
| `OPEN` | Blocks new requests, failing fast or routing to a safe fallback |
| `HALF_OPEN` | After wait duration, permits a limited number of probe requests; closes on success, reopens on failure |

### 5.1. Choosing window and thresholds

A circuit breaker can use a count-based or time-based sliding window. Key parameters:

| Parameter | Meaning |
|---|---|
| `slidingWindowType` | Count-based (`COUNT_BASED`) or time-based (`TIME_BASED`) window |
| `slidingWindowSize` | Number of samples or time buckets observed |
| `minimumNumberOfCalls` | Minimum calls required before calculating failure/slow-call rates |
| `failureRateThreshold` | Failure percentage triggering transition to OPEN |
| `slowCallRateThreshold` | Slow-call percentage triggering transition to OPEN |
| `slowCallDurationThreshold` | Duration threshold above which a call is counted as slow |
| `waitDurationInOpenState` | Duration in OPEN before transitioning to HALF_OPEN |
| `permittedNumberOfCallsInHalfOpenState` | Number of probe calls allowed |

For example, if `minimumNumberOfCalls` is 10, the circuit breaker will not calculate failure rates until at least 10 calls exist in the window. This prevents tripping the circuit from a few sporadic initial failures.

Set `slowCallDurationThreshold` based on application latency targets. If set too low, the breaker can trip during normal load peaks; if too high, it reacts only after users have already waited too long.

### 5.2. A circuit breaker is not a concurrency limit

Resilience4j `CircuitBreaker` does not serialize calls while `CLOSED`. Many threads can invoke the dependency concurrently; `slidingWindowSize` is the measurement window size, not a cap on concurrent requests.

To limit concurrent calls, combine it with a Bulkhead. For systems with heavy resource-intensive search requests, use a semaphore bulkhead or thread-pool bulkhead to cap queued and active work.

### 5.3. Distinguishing application circuit breakers from Elasticsearch circuit breakers

Elasticsearch also has server-side circuit breakers to protect heap and reject operations risking memory limits. These protect node resources and usually return errors such as circuit breaker exceptions.

Resilience4j's circuit breaker sits on the application side, monitors dependency health, and decides whether to send new requests. The two mechanisms serve different goals; never tune Elasticsearch heap limits as a substitute for an application circuit breaker.

## 6. Configuring Resilience4j in Spring Boot

The example below configures two separate instances for an Elasticsearch search flow. Thresholds are lab starting points; tune using observed latency and failure rates.

```yaml
resilience4j:
  retry:
    instances:
      elasticsearchSearch:
        maxAttempts: 3
        waitDuration: 100ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        retryExceptions:
          - com.example.search.ElasticsearchTransportFailure
          - com.example.search.RetryableBackendFailure
        ignoreExceptions:
          - com.example.search.InvalidSearchRequest
          - com.example.search.SearchAuthorizationFailure
          - com.example.search.NonRetryableBackendFailure

  circuitbreaker:
    instances:
      elasticsearchSearch:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 50
        slowCallDurationThreshold: 800ms
        waitDurationInOpenState: 5s
        permittedNumberOfCallsInHalfOpenState: 3
        recordExceptions:
          - com.example.search.ElasticsearchTransportFailure
          - com.example.search.RetryableBackendFailure
        ignoreExceptions:
          - com.example.search.InvalidSearchRequest
          - com.example.search.SearchAuthorizationFailure
          - com.example.search.NonRetryableBackendFailure
```

`retryExceptions` includes only exceptions classified by the adapter as transient errors. `recordExceptions` makes the circuit breaker count those failures; validation and authorization errors are ignored. In real systems, add predicates to classify exceptions by exact HTTP status and cause.

Do not share a single instance across different clusters or operation types if their characteristics differ. Interactive search, bulk indexing, and snapshot management have distinct durations and criticality; give them separate policies and metrics.

## 7. Integrating with Elasticsearch Java API Client

The following example illustrates classifying errors from the Java API Client and wrapping calls with Retry and CircuitBreaker. `ElasticsearchException.status()` inspects the HTTP status returned by Elasticsearch.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerRegistry;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryRegistry;

import java.io.IOException;
import java.util.Set;
import java.util.function.Supplier;

public class ProductSearchGateway {

    private static final Set<Integer> RETRYABLE_STATUSES =
        Set.of(429, 502, 503, 504);

    private final ElasticsearchClient client;
    private final Retry retry;
    private final CircuitBreaker circuitBreaker;

    public ProductSearchGateway(
            ElasticsearchClient client,
            RetryRegistry retryRegistry,
            CircuitBreakerRegistry circuitBreakerRegistry) {
        this.client = client;
        this.retry = retryRegistry.retry("elasticsearchSearch");
        this.circuitBreaker = circuitBreakerRegistry
            .circuitBreaker("elasticsearchSearch");
    }

    public SearchResponse<Product> search(String text) {
        Supplier<SearchResponse<Product>> oneAttempt = () -> {
            try {
                return client.search(request -> request
                    .index("products")
                    .query(query -> query
                        .match(match -> match
                            .field("name")
                            .query(text))),
                    Product.class);
            } catch (IOException e) {
                throw new ElasticsearchTransportFailure(e);
            } catch (ElasticsearchException e) {
                if (RETRYABLE_STATUSES.contains(e.status())) {
                    throw new RetryableBackendFailure(e);
                }
                if (e.status() == 401 || e.status() == 403) {
                    throw new SearchAuthorizationFailure(e);
                }
                if (e.status() == 400) {
                    throw new InvalidSearchRequest(e);
                }
                throw new NonRetryableBackendFailure(e);
            }
        };

        // CircuitBreaker wraps Retry: records the final outcome of a
        // business operation after Retry has exhausted its attempts.
        Supplier<SearchResponse<Product>> retried =
            Retry.decorateSupplier(retry, oneAttempt);
        Supplier<SearchResponse<Product>> protectedCall =
            CircuitBreaker.decorateSupplier(circuitBreaker, retried);

        try {
            return protectedCall.get();
        } catch (CallNotPermittedException e) {
            throw new SearchTemporarilyUnavailable(e);
        }
    }
}
```

`Product`, `ElasticsearchTransportFailure`, `RetryableBackendFailure`, `NonRetryableBackendFailure`, and `SearchTemporarilyUnavailable` are application-defined types. Wrapper exceptions should accept the underlying cause in their constructors to preserve original error details for logging, metrics, and business handling.

In the example above:

- I/O errors are wrapped into `ElasticsearchTransportFailure`.
- Only statuses `429`, `502`, `503`, and `504` become `RetryableBackendFailure`.
- Other statuses become non-retryable errors.
- The circuit breaker wraps the entire retry chain, thus recording the final outcome of one logical operation. Retry metrics still need separate tracking for attempt counts.
- When the circuit is OPEN, `CallNotPermittedException` is translated into a temporary service error so the API tier can return HTTP 503 or an appropriate fallback.

The example groups all `IOException` instances into `ElasticsearchTransportFailure` for clarity. In production, classify deeper causes: transient DNS or connection reset errors may be retried; TLS certificate, hostname, or endpoint configuration errors will not self-heal and should be treated as configuration errors.

If Retry wraps outside CircuitBreaker, each attempt passes through the breaker and is recorded individually. That ordering can trip the breaker mid-retry chain. Choose ordering based on whether you want to measure one logical business operation or individual backend attempts.

## 8. Fallbacks and responses when Elasticsearch is unavailable

Fallbacks help applications maintain functionality when a dependency cannot serve, but should be used only when substitute data is meaningful to the business.

| Feature | Fallback to consider | What to avoid |
|---|---|---|
| Catalog search | Cache latest results with timestamp and stale-data label | Returning an empty list as if search succeeded |
| Product recommendations | Static or cached recommendation lists | Calling Elasticsearch through another code path bypassing the breaker |
| Detail page | Read from source database if available and suitable | Serving stale cached documents without indicating consistency status |
| Writing orders to projection | Put events into outbox/queue for reprocessing | Reporting success before durable storage |
| Bulk indexing | Hold failed items in bounded retry queue or dead-letter queue | Resending the entire batch containing succeeded items |
| Long reports | Report processing status and return a task ID | Holding synchronous HTTP requests open indefinitely |

Read fallbacks can tolerate stale data if the product discloses that limitation. Write paths require a source of truth or durable queue so data is not lost. Never turn dependency failures into fake success responses.

## 9. Limiting concurrency with Bulkheads

A circuit breaker stops new requests once it detects an unhealthy dependency, yet before it opens, many requests can pile into Elasticsearch simultaneously. Bulkheads cap concurrent operations to protect application threads, memory, and connection pools.

For example, a service can cap concurrent search calls at 40. Once all 40 slots are occupied, subsequent requests fail fast or wait in a short bounded queue. Never create unbounded queues because long queues spike latency and pin resources.

When choosing limits:

- Measure real concurrency and available connections in the HTTP pool.
- Reserve resources for health checks, administration, and critical requests.
- Isolate bulk indexing from interactive search if the two workloads contend for resources.
- Monitor bulkhead-rejected requests and slot wait times.
- Avoid creating large thread pools with unbounded queues.

## 10. Observing and tuning policies

You cannot set timeouts and retries once and forget them. Observe behavior under normal load, peak load, and cluster failures.

Metrics to track:

| Group | Metrics |
|---|---|
| Latency | p50, p95, p99 for full endpoints and Elasticsearch calls specifically |
| Connection pool | leased, available, pending, connection acquisition timeouts |
| Network | connect failures, TLS failures, socket/I/O errors |
| Retry | average attempts, retry attempts, retry exhaustion, error rate by status |
| Circuit breaker | CLOSED/OPEN/HALF_OPEN state, failure rate, slow-call rate, rejected calls |
| Bulkhead | active calls, available slots, queue depth, rejected calls |
| Elasticsearch | HTTP 429, search timeouts, shard failures, thread-pool rejections, circuit breaker exceptions |
| Business | fallback rate, stale cache hits, pending events, dead-letter count |

Logs should capture operation name, index/alias, request correlation ID, attempt number, elapsed time, status code, and exception category. Avoid logging full payloads containing sensitive data or queries with personal information.

Resilience4j integrates with Micrometer and Spring Boot Actuator to export metrics and events. Secure Actuator endpoints; expose only metrics needed by your monitoring system.

## 11. Incident response procedure

When the application begins timing out or circuit breakers trip, proceed in order:

1. Inspect p95/p99 latency, connection pool pending counts, and connect failures to isolate whether slowness is client-side or Elasticsearch-side.
2. Categorize status codes and exceptions; check for 429s, gateway errors, network errors, or invalid requests.
3. Inspect Elasticsearch cluster health, thread-pool queues/rejections, node CPU/heap, and shard pressure with appropriate monitoring tools.
4. Check whether retry attempts are amplifying request spikes. If a retry storm is occurring, reduce max attempts, increase backoff, or temporarily disable retries.
5. Inspect circuit breaker states and slow-call rates. Confirm thresholds fit the workload rather than tripping overly aggressively.
6. Reduce concurrency or pause lower-priority workloads via Bulkhead/RateLimiter.
7. Restore the dependency, let HALF_OPEN probes run, and monitor results before ramping traffic back up.
8. Reconcile timed-out write operations to determine which requests committed and which need replay.

Never repeatedly reset breakers to force traffic through while Elasticsearch remains overloaded. OPEN is a protective signal; find the root cause and shed load before restoring traffic.

## 12. Hands-on exercise

A Spring Boot application calls Elasticsearch to search products. The `/api/search` endpoint has a 1-second deadline. When the cluster is busy, the app receives 429s and some requests time out. Another job uses the Bulk API to update 5,000 products per batch.

Complete the following tasks in a lab environment:

1. Configure connect timeout, socket timeout, and connection request timeout for the Java client. Explain which phase each timeout covers.
2. Measure p50/p95/p99 for the endpoint and estimate the Elasticsearch budget after subtracting application processing time.
3. Create a retry policy with at most three attempts, exponential backoff, and jitter. Permit retries only for classified transient errors.
4. Write a test returning 429 twice before succeeding; verify wait durations increase and total duration stays within the deadline.
5. Write tests returning 400, 401, and 403; verify the application does not retry.
6. Send an index command with a deterministic ID, drop the response after server commit, and retry. Verify no duplicate document is created.
7. Test an update incrementing a counter and demonstrate why blind retries increment it twice. Design an idempotent alternative.
8. Configure a circuit breaker with measurement window, minimum calls, failure threshold, and HALF_OPEN probes. Simulate continuous backend errors and then recover.
9. Generate concurrent load exceeding the Bulkhead limit and verify controlled rejection.
10. For the Bulk API, craft a batch with some 429 items and some succeeded items; retry only eligible items and reconcile final outcomes.
11. Export latency, retry, circuit breaker, bulkhead, and fallback metrics; build an observability dashboard.

**Self-check questions**

1. How do connect timeout, response timeout, and application deadline differ?
2. Why does Elasticsearch advise against short response timeouts in HTTP clients?
3. Does `maxAttempts: 3` mean three retries or three total attempts?
4. Why does HTTP 429 require backoff rather than immediate retries?
5. Which write operations are typically unsafe to retry after a timeout?
6. Does a circuit breaker cap concurrent in-flight requests? Which mechanism handles that?
7. Why distinguish an application circuit breaker from Elasticsearch's heap-protection circuit breakers?
8. When the circuit breaker is OPEN, what fallbacks suit read operations versus write operations?
9. Why should you avoid independent retry policies at every system layer?
10. What data should be checked to verify whether a write request committed before the client timed out?

## 13. References

- [Elasticsearch HTTP client configuration](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/networking-settings#http-client-configuration) — recommendations on response timeouts, retries, and TCP keepalive.
- [Elasticsearch Java REST 5 client: configuring timeouts](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client/config/timeouts) — connect, socket, response, and connection request timeouts.
- [Elasticsearch Java client known issues](https://www.elastic.co/docs/release-notes/elasticsearch/clients/java/known-issues) — affected versions for per-request timeout configurations.
- [Spring Data Elasticsearch: client configuration](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/clients.html) — configuring connect/socket timeouts and client callbacks.
- [Resilience4j Retry](https://resilience4j.readme.io/docs/retry) — attempt limits, exception predicates, and interval functions.
- [Resilience4j CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker) — states, sliding windows, failure rates, and slow-call rates.
- [Resilience4j TimeLimiter](https://resilience4j.readme.io/docs/timeout) — time limits for `Future` and `CompletionStage`.
- [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) — synchronous/asynchronous Java client and transport layer.
