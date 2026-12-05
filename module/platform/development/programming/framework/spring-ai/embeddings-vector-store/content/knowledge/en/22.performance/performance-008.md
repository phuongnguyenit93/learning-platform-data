# Measuring p95, p99 Latency and Throughput Under Realistic Load

A Spring AI vector search system may respond quickly when serving only a handful of queries, yet slow down noticeably when many users search concurrently or when ingestion loads large volumes of chunks. To evaluate it accurately, measure **tail latency** such as p95 and p99, **completion throughput** such as requests/second, error rates, and resource utilization under a production-like workload.

For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, response time does not reside solely inside `VectorStore.similaritySearch`. A single request may pass through authentication, query embedding generation, database connections, metadata filtering, vector search, reranking, and source lookups. Therefore, measure both end-to-end latency and individual stages while generating load at rates and data distributions matching how the application is actually used.

## 1. Why Measure p95 and p99?

Average latency can hide very slow requests. For instance, 95 requests taking 100 ms and 5 requests taking 2 seconds yield an average of roughly 195 ms. The average reveals nothing about the experience of that slow group.

Percentiles describe the position of an observation within a measured latency distribution:

- **p50 (median):** 50% of requests complete at or below this duration.
- **p95:** 95% of requests complete at or below this duration; 5% are slower.
- **p99:** 99% of requests complete at or below this duration; 1% are slower.
- **max:** the slowest request in the measurement window; highly sensitive to single outliers and sample count.

Example from a measurement run of 10,000 requests:

| Metric | Illustrative Result | How to Read It |
|---|---:|---|
| p50 | 120 ms | Half of requests are faster than or equal to 120 ms. |
| p95 | 420 ms | 95% of requests do not exceed 420 ms. |
| p99 | 1,100 ms | 1% of requests are slower than 1,100 ms. |
| max | 3,800 ms | At least one request took 3.8 seconds. |

In this example, most requests are fast while a small subset is much slower. p95 helps evaluate the experience of the vast majority of users; p99 exposes rare issues that can still trigger timeouts, retries, and cascading delays in upstream services.

No single p95/p99 threshold fits every application. Define SLOs from product requirements, dependency timeouts, and target user experience. The values in this lesson are illustrative examples demonstrating measurement methodology.

## 2. Distinguishing Latency, Throughput, and Error Rate

These three metric groups must be interpreted together:

| Metric | Definition | Question Answered |
|---|---|---|
| Latency | Elapsed time from request start to response receipt at the chosen measurement boundary. | How long does the user wait? |
| Throughput | Requests completed per unit of time. Report successful throughput separately from total completed requests. | How much work does the system complete per second? |
| Error rate | Failed requests divided by total processed requests. | Does the system remain reliable under load? |
| Saturation | Utilization or queue depth of the resource constraining the system. | Which resource is nearing capacity? |

For throughput, distinguish **offered load** from **achieved throughput**:

- Offered load is the rate the load generator attempts to send requests, such as 50 requests/second.
- Achieved throughput is the number of requests actually completed per second, including both successful and failed responses; isolate successful throughput to evaluate useful processing capacity.
- If the generator sends 50 requests/second while the system completes only 32 requests/second, the remaining 18 requests/second may be queued, dropped, or still in flight at window end.

A system can keep p50 low while throughput plateaus as load keeps climbing. That indicates you need to examine concurrency, queues, connection pools, and saturated resources.

## 3. Reading p95 and p99 with an Example

Suppose the `/api/search` API returns semantic search results. A measurement window of 1,000 requests yields p95 = 600 ms and p99 = 1,800 ms.

- At least 950 requests completed within 600 ms.
- About 50 requests exceeded the p95 mark.
- About 10 requests exceeded the p99 mark.
- You cannot infer the slowest request from p99 alone; inspect max and traces of slow requests.

If p50 stays nearly flat while p95 and p99 climb rapidly under higher load, queueing is usually occurring at a component such as the embedding provider, connection pool, or database. If p50, p95, and p99 all climb together, the system may be broadly resource-constrained.

Percentiles summarize a sample set over a time window. Ensure enough samples so p99 is meaningful. With only 100 requests, the top 1% represents roughly a single observation; p99 becomes overly sensitive to outliers. Increase sample counts and test duration before drawing conclusions.

## 4. Measuring the Right Latency Boundaries

Before comparing results, define the exact start and end points of every measurement. Client latency and server stage latency are not the same thing.

```mermaid
flowchart LR
    A["Client sends request"] --> B["Gateway / HTTP server"]
    B --> C["Authentication + validation"]
    C --> D["Query embedding"]
    D --> E["VectorStore query"]
    E --> F["Rerank / source lookup"]
    F --> G["Serialize response"]
    G --> H["Client receives response"]
```

**End-to-end latency** should be measured from when the load generator sends the request until the full response arrives. This metric sits closest to user experience.

**Stage latency** measures each stage independently to pinpoint bottlenecks:

- HTTP server: request processing time inside the application.
- Embedding: time spent calling `EmbeddingModel` to generate the query vector.
- Vector search: time spent by `VectorStore` querying the database.
- Reranking/source lookup: time spent reranking and reading source records if applicable.
- Queue wait: time a request/job waits before a worker or executor begins processing it.

Do not add stage p95s together to derive end-to-end p95. The percentile of a sum depends on distributions and correlations across stages. Measure end-to-end directly, and use stage metrics plus distributed traces to explain why requests are slow.

## 5. Little's Law and the Relationship Between Load, Duration, and Concurrency

Little's Law relates average work inside a system, throughput, and residence time:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests being processed or waiting in the system.
- \(\lambda\): average throughput, in requests/second.
- \(W\): average time a request spends in the system, in seconds.

For example, if the system completes an average of 40 requests/second and each request takes an average of 0.5 seconds, average in-flight requests are approximately 20:

\[
L = 40 \times 0.5 = 20
\]

When latency rises without throughput rising, in-flight requests and queues can swell. This increases memory consumption, timeouts, and retries, worsening overload.

Little's Law uses averages in a steady-state system; do not plug `p95` or `p99` into the formula to calculate average concurrency. Use it to understand load-and-queue dynamics, then measure latency distributions separately.

## 6. Closed Workloads vs. Open Workloads

How the load generator issues requests directly shapes benchmark outcomes.

### 6.1. Closed Model: Fixed Virtual Users

In a closed model, each virtual user sends a request, waits for the response, optionally pauses for think time, and only then sends the next request. When the server slows down, that virtual user automatically sends fewer requests. Offered load drops alongside system responsiveness.

This model fits simulating a fixed group of users who wait for each response before taking the next action. However, it can mask a system's inability to sustain a fixed incoming request rate.

### 6.2. Open Model: Request Rate Independent of Response

In an open model, the load generator attempts to start requests at a predetermined arrival rate regardless of whether prior requests finish quickly or slowly. This model fits testing whether an API can sustain an expected RPS.

In k6, the `constant-arrival-rate` executor starts iterations at a steady pace per `timeUnit`. It requires enough virtual users to sustain that pace; if VUs run out, k6 reports `dropped_iterations`.

| Criterion | Closed Model | Open Model |
|---|---|---|
| Load control | Concurrent VU count. | Request/iteration arrival rate. |
| When server slows | VUs wait longer; offered load usually drops. | Continues issuing at arrival rate while VUs remain. |
| Best suited for | Simulating sequential user sessions. | Testing target RPS and sustained capacity. |
| What to monitor | VUs, iteration rate, response time. | Arrival rate, completed throughput, dropped iterations, and active VUs. |

Neither model is universally right for every test. Choose according to real workload behavior and state the model clearly in reports so readers know how load was generated.

## 7. Preparing a Production-Like Workload

A benchmark can look impressive yet remain unrepresentative if data and behavior are overly simplistic. For embedding/vector store systems, prepare the following dimensions.

| Component | What to Simulate |
|---|---|
| Corpus size | Document/chunk count close to current or target scale. |
| Chunk distribution | Short/long chunks, documents with many/few chunks, and varied content. |
| Queries | Short/long questions, varied languages, terminology, and popularity skew. |
| Metadata filters | Tenant, category, status, access permissions, and varying selectivity. |
| Search parameters | Realistic `topK`, threshold, metric, and ANN search mode. |
| Embedding model | Same provider, model, dimensions, and configuration as the target environment. |
| Cache | Distinguish warm cache, cold cache, and realistic query repetition distribution. |
| Concurrency | Peak-hour concurrent requests and arrival rates. |
| Background ingestion | With and without concurrent chunking, embedding, and vector writes alongside queries. |
| Dependencies | Network, database, provider quotas/rate limits, and connection pools. |

If production runs ingestion concurrently with queries, include a scenario measuring queries while ingestion is active. Ingestion competes for CPU, I/O, connection pools, and embedding provider quotas. A query-only test misses that contention.

Do not repeat a single query endlessly if production sees diverse questions. Repeating one query keeps caches artificially hot and makes numbers look better than real workloads.

## 8. Types of Performance Tests

Separate test goals so results remain easy to interpret:

| Test Type | Objective | How to Run |
|---|---|---|
| Smoke | Confirm system and scripts work. | Very low load, few requests. |
| Baseline | Measure behavior under normal traffic. | Arrival rate near expected average load. |
| Load | Validate target load capacity. | Ramp up to expected peak RPS and hold steady. |
| Stress/breakpoint | Find capacity limits. | Step up load until SLOs or error rates fail. |
| Spike | Verify reaction to sudden bursts. | Jump rapidly from low load to peak. |
| Soak | Detect cumulative issues. | Hold steady load over a long window to watch memory, pools, and queues. |

Do not cram every objective into a single test run. A failed smoke test requires fixing functionality first; a stress test intentionally pushes past limits and does not represent normal operating SLOs.

## 9. Repeatable Load-Testing Process

A foundational workflow:

1. **Frame the question:** e.g., "Can the search API sustain 40 RPS with p95 under 700 ms and error rate under 1%?".
2. **Fix the environment:** record CPU/RAM, replica counts, JVM settings, PostgreSQL/PGvector settings, indexes, embedding provider, and network topology.
3. **Prepare data:** load a representative corpus and verify vector counts, metadata, and indexes are ready.
4. **Warm-up:** send light traffic to warm JVM/JIT, connection pools, model clients, and caches.
5. **Ramp-up:** gradually increase arrival rate to observe where latency starts climbing.
6. **Steady state:** hold target load long enough to gather sufficient p95/p99 samples.
7. **Ramp-down:** reduce load smoothly and let in-flight requests complete.
8. **Correlate:** compare client metrics, application metrics, database metrics, and traces.
9. **Repeat:** rerun the exact same workload after configuration changes to confirm stability.

Record application version, commit/build, model, index settings, dataset revision, and load test scripts. Changing any of those factors marks a separate benchmark run.

## 10. Measuring Stages in Spring AI

Spring AI 2.1 provides Micrometer observability for components such as `EmbeddingModel` and `VectorStore`. Observations measure operation durations and propagate trace context. In the current documentation version, `EmbeddingModel` instrumentation is supported for Mistral AI, Ollama, and OpenAI implementations; other providers may not emit this observation yet. `VectorStore` implementations all include store operation instrumentation.

Key metrics:

| Meter/Metric | Scope | Used to Investigate |
|---|---|---|
| `http.server.requests` | HTTP requests in Spring Boot. | Server-side end-to-end latency by route/status. |
| `gen_ai.client.operation` | Instrumented model operations. | Embedding/model call latency and completed operations. |
| `db.vector.client.operation` | `VectorStore` query/add/upsert/delete. | Vector store query or write duration. |
| `jvm.memory.*`, `jvm.gc.*` | Heap, non-heap, and garbage collection. | Memory pressure, GC pauses, and allocations. |
| `executor.*`, `tomcat.*` | Executor/thread pools and web server when enabled. | Queue depth, busy threads, and request admission capacity. |

Spring AI uses Micrometer naming conventions. When exported to Prometheus, timers become series such as `_seconds_count`, `_seconds_sum`, `_seconds_max`, and `_active_count`; histogram buckets appear when enabled. Vector store metrics carry tags for operation (`query`, `add`, `upsert`, `delete`) and backend system (`pg_vector`, `qdrant`, `milvus`, ...).

Note: default timers report count, sum, max, and active count; to query aggregatable p95/p99 across multiple instances, enable appropriate histograms. Never derive p95 from `seconds_sum / seconds_count`; that division only produces the average. If an embedding provider is not yet instrumented, wrap the `EmbeddingModel` call with a `Timer` or use HTTP client metrics/tracing to measure the dependency.

## 11. Enabling Metrics and Histograms with Spring Boot Actuator

Add Actuator and the Prometheus registry using Spring Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
        gen_ai.client.operation: true
        db.vector.client.operation: true
      slo:
        http.server.requests: 100ms,250ms,500ms,1s,2s
```

`percentiles-histogram` enables aggregatable histograms so the metrics backend can compute percentiles. `slo` defines bucket boundaries matching service thresholds to track. Pick buckets around realistic SLOs; avoid generating hundreds of meaningless buckets.

The Prometheus endpoint is `/actuator/prometheus`. The metrics endpoint supports inspecting meters at `/actuator/metrics`. Expose only necessary endpoints and protect them with network policies or Spring Security; never expose metrics endpoints publicly to the Internet without controls.

Meter names, tags, and properties can change across Spring Boot/Spring AI versions. Inspect `/actuator/metrics` and actual scrape output before writing fixed dashboards or PromQL queries.

## 12. Creating Custom Timers for Business Stages

Built-in metrics provide visibility into the embedding model and vector store. To isolate query normalization, authorization, or source lookup duration, add a `Timer` using `MeterRegistry`.

```java
import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.stereotype.Service;

@Service
public class MeasuredSearchService {

    private final VectorStoreRetriever retriever;
    private final Timer searchTimer;

    public MeasuredSearchService(
            VectorStoreRetriever retriever,
            MeterRegistry registry) {
        this.retriever = retriever;
        this.searchTimer = Timer.builder("knowledge.search.stage")
            .description("Time spent retrieving relevant documents")
            .publishPercentileHistogram()
            .tag("stage", "vector_retrieval")
            .register(registry);
    }

    public List<Document> search(SearchRequest request) {
        return searchTimer.record(() -> retriever.similaritySearch(request));
    }
}
```

This is an example of adding a service-level timer. If Spring AI already instruments the `VectorStore` operation, this timer wraps the service-layer invocation around it; do not add both metrics together as if they were two independent intervals. Choose names and boundaries so dashboards clearly distinguish the outer stage from the inner operation.

Use only bounded-cardinality tags such as `stage`, `operation`, `backend`, or `result`. Never attach query text, user ID, source ID, request ID, or unbounded tenant IDs as metric tags, because doing so explodes cardinality and risks leaking sensitive data. Use traces/spans for per-request investigation data.

## 13. Querying Histograms with PromQL

Once histograms are enabled and Prometheus scrapes the endpoint, calculate percentiles using `histogram_quantile`.

Example p95 of the HTTP search endpoint:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{uri="/api/search", method="POST"}[5m])
  )
)
```

p99 of vector store operations, broken down by operation:

```promql
histogram_quantile(
  0.99,
  sum by (le, db_operation_name) (
    rate(db_vector_client_operation_seconds_bucket[5m])
  )
)
```

HTTP throughput in requests/second:

```promql
sum(
  rate(http_server_requests_seconds_count{uri="/api/search", method="POST"}[5m])
)
```

HTTP 5xx error ratio:

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
```

Exact label names depend on conventions and versions. Inspect actual series in Prometheus before adopting these queries. If `_bucket` series are missing, histograms are not enabled or the registry does not support that configuration.

## 14. Load Testing APIs with k6

The following example uses an open model with `constant-arrival-rate`: starting 30 iterations per second for 5 minutes and checking p95/p99, error rate, and dropped iterations.

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    semantic_search: {
      executor: 'constant-arrival-rate',
      rate: 30,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 50,
      maxVUs: 150,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<800', 'p(99)<1500'],
    http_req_failed: ['rate<0.01'],
    dropped_iterations: ['count==0'],
  },
};

const queries = [
  'How do I generate embeddings for documents?',
  'How do I filter vector results by tenant and status?',
  'When should I use HNSW instead of exact search?',
];

export default function () {
  const query = queries[__ITER % queries.length];
  const payload = JSON.stringify({
    query,
    topK: 8,
    filters: { status: 'PUBLISHED' },
  });

  const response = http.post(
    `${__ENV.BASE_URL}/api/search`,
    payload,
    {
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${__ENV.ACCESS_TOKEN}`,
      },
    }
  );

  check(response, {
    'search returns HTTP 200': (res) => res.status === 200,
  });
}
```

Run the example:

```bash
k6 run -e BASE_URL=https://test.example.internal -e ACCESS_TOKEN=YOUR_TEST_TOKEN search-load-test.js
```

Thresholds of 800 ms, 1,500 ms, and 1% errors are illustrative. Replace them with your agreed SLOs. `preAllocatedVUs` and `maxVUs` must be large enough to sustain the arrival rate; otherwise `dropped_iterations` rises and the test fails to deliver the desired offered load. Do not add `sleep()` inside `constant-arrival-rate` iterations because the executor already regulates dispatch pace.

The script must use test accounts and non-sensitive data. Adapt the endpoint, payload, filters, and token to your actual API. If measuring a multi-tenant API, provision corresponding test identities and never let the load generator bypass authorization.

## 15. Designing Load Scenarios Based on Application Behavior

A vector search scenario may combine multiple request categories:

| Request Group | Example Share | Characteristics to Preserve |
|---|---:|---|
| Popular queries | 50% | Controlled repetition reflecting realistic caching. |
| New/rare queries | 25% | Reduce cache advantage and exercise broader data regions. |
| Metadata-filtered queries | 15% | Tenant/category/status filters with varying selectivity. |
| Large Top K queries | 10% | Evaluate cost when fetching many candidates. |

The shares above are examples. Derive proportions from anonymized logs/telemetry or simulate product behavior. If production runs both ingestion and search, include a scenario with background ingestion workers running at realistic rates.

Maintain separate scenarios:

1. Search-only to measure the query path baseline.
2. Search with a live embedding provider to observe remote latency and rate limits.
3. Search with warm database cache and cold database cache.
4. Search concurrent with batch ingestion to observe resource contention.
5. Search across varying filter selectivities and Top K values.

## 16. Interpreting Results and Locating Bottlenecks

Do not look solely at p95 and immediately scale up resources. Cross-reference latency, throughput, error rate, active calls, queues, and resource metrics.

| Observation | Possible Cause | Investigation Steps |
|---|---|---|
| Stable p50, sharp rise in p95/p99 | Queueing, heavy query subset, provider throttling, or pool hitting limits. | Inspect slow traces, active calls, queues, and query distribution. |
| Embedding latency rises, vector query stable | Slow provider, rate limits, network, or embedding concurrency. | Check `gen_ai.client.operation`, HTTP client metrics, and provider responses. |
| Vector store latency rises | DB CPU/I/O, indexes, connection pool, or filter/query plan. | Check `db.vector.client.operation`, PostgreSQL metrics, and `EXPLAIN`. |
| Throughput stalls despite adding VUs | Bottleneck saturated or load generator under-provisioned. | Inspect CPU, pools, DB connections, VUs, and dropped iterations. |
| Error rate rises with p99 | Timeouts, rate limits, pool exhaustion, or retry storms. | Group errors by status/exception and inspect traces. |
| Heap climbs steadily during soak test | Retained objects, unbounded caches, or growing buffers/queues. | Monitor heap, GC, queue sizes, and capture heap dumps if needed. |
| Queries slow down during ingestion | Contention for CPU, I/O, DB connections, or provider quotas. | Measure concurrency, batch size, and resource budgets per flow. |
| High client latency but low server timers | Network, gateway, TLS, client queueing, or response transfer time. | Compare client timings, server timings, and distributed traces. |

A slow trace identifies which stage consumed time for a specific request. Metrics show overall trends; traces explain an individual request's path. Use both to isolate root causes.

## 17. Histograms, Percentiles, and Aggregation Limits

Across multiple instances, histogram buckets can be summed and percentiles computed in the monitoring system. Computing percentiles separately per instance and averaging them does not produce a system-wide percentile.

For example, do not compute cluster p95 by averaging Pod A's p95 and Pod B's p95. Aggregate bucket counts by `le` first and then apply `histogram_quantile`.

Histograms carry storage and cardinality costs. Enable histograms only on meters needed for SLOs or latency analysis; pick useful bucket ranges and SLO boundaries. If using client/application-side percentiles without histograms, understand that percentiles cannot be aggregated across multiple instances.

For p99, ensure sufficient samples inside the measurement window. Too short a window, too long a scrape interval, or low traffic causes percentiles to fluctuate noisily. Widen the PromQL range or collect samples over a longer load test run.

## 18. Setting SLOs and Pass/Fail Thresholds

SLOs should capture both latency and load capacity. Example for an internal search API:

| SLI | Illustrative SLO |
|---|---|
| End-to-end latency | p95 under 800 ms at 30 RPS. |
| Tail latency | p99 under 1,500 ms at 30 RPS. |
| Availability | Error rate under 1%. |
| Throughput | Complete at least 30 requests/second in steady state. |
| Correctness | All successful responses match valid schema and enforce access permissions. |

Achieving target latency only at low load does not prove SLO compliance at target load. Document the exact arrival rate, duration, dataset, and environment attached to every SLO.

In k6, `thresholds` convert SLOs into automated pass/fail criteria. For example:

```javascript
thresholds: {
  http_req_duration: ['p(95)<800', 'p(99)<1500'],
  http_req_failed: ['rate<0.01'],
  dropped_iterations: ['count==0'],
}
```

These are sample thresholds; a passing test only proves the configured metrics met targets during that run. It does not prove the system will hold those numbers under every workload shape or after future data changes.

## 19. Common Mistakes

- **Reporting only the average:** averages mask slow requests. Report p50, p95, p99, max, and sample counts.
- **Confusing p99 with the slowest request:** p99 marks the 99% boundary; slower requests can still exist. Track max and traces.
- **Leaving latency boundaries undefined:** comparing client latency with vector-store latency as the same number. Explicitly state start and end points.
- **Using a closed model for fixed-RPS targets:** offered load shrinks when the server slows, masking overload. Use an open model when maintaining arrival rate matters.
- **Ignoring dropped iterations:** the load generator fails to issue full load while reported latency looks healthy. Add thresholds on dropped iterations.
- **Testing with an overly small corpus:** caches and indexes stay unrealistically hot. Use corpus sizes and distributions close to production.
- **Repeating a single query:** caching makes results look far better than reality. Use diverse queries and filters.
- **Skipping warm-up or mixing warm-up into results:** JIT, connection pools, and caches skew early numbers. Separate the warm-up phase.
- **Not testing while ingestion runs:** overlooks resource contention between indexing and querying. Run combined workloads as well.
- **Averaging p95 across multiple Pods:** percentiles cannot be aggregated by simple averaging. Aggregate histogram buckets instead.
- **Summing stage p95s:** the percentile of a total is not the sum of stage percentiles. Measure end-to-end separately.
- **Adding too many metric tags:** query/user/source IDs explode cardinality and leak data. Use low-cardinality tags only.
- **Ignoring load generator capacity:** generator CPU/network can become the bottleneck. Monitor resource usage on the k6 host.
- **Adding VUs without gaining throughput:** indicates saturation or queueing. Find the limiting resource before scaling further.
- **Failing to record configuration:** results cannot be reproduced. Save versions, dataset, model, index settings, and load profile.

## 20. Performance Measurement Checklist

- [ ] Defined SLOs for p95, p99, error rate, and throughput.
- [ ] Distinguished offered load from achieved throughput.
- [ ] Selected open or closed workload matching real user behavior.
- [ ] Measured client-side end-to-end latency and in-app stage latency.
- [ ] Prepared realistic corpus, queries, filters, Top K, and ingestion rates.
- [ ] Separated warm-up, ramp-up, steady state, and ramp-down phases.
- [ ] Collected sufficient samples and recorded the measurement window.
- [ ] Enabled Micrometer/Actuator and histograms for meters requiring percentiles.
- [ ] Monitored Spring AI `EmbeddingModel` and `VectorStore` observations.
- [ ] Monitored HTTP, JVM, GC, executors, connection pools, PostgreSQL, and provider quotas.
- [ ] Checked `dropped_iterations` and load generator resources.
- [ ] Used traces to investigate requests with high tail latency.
- [ ] Measured both search-only and search alongside active ingestion.
- [ ] Compared p50/p95/p99, throughput, errors, and resource saturation after every change.
- [ ] Saved benchmark configurations so runs can be repeated and compared.

Performance testing is valuable when results answer concrete operational questions: how many requests per second the system can sustain, what percentage stay under SLO, which stage causes tail latency, and which resource caps throughput. Combining p95/p99, throughput, error rates, histograms, and traces enables tuning `EmbeddingModel`, `VectorStore`, and PostgreSQL based on realistic workloads.

## References

- [Spring AI Reference: Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring Boot Reference: Metrics and Micrometer](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Grafana k6: Constant arrival rate executor](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
- [Grafana k6: Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/)
- [Grafana k6: API load testing](https://grafana.com/docs/k6/latest/testing-guides/api-load-testing/)
