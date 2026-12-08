# Defining SLOs, p95/p99 Latency, and Realistic Search Workloads

Optimizing Elasticsearch begins by defining **what the search service must deliver, under what load, and how it is measured**. A query that runs fast in Dev Tools does not prove the system meets production requirements. Under many concurrent requests, large datasets, shard fan-out, cold caches, aggregations, and concurrent indexing, the latency of a small fraction of requests can spike sharply even when the average latency still looks good.

This lesson belongs to the **Search Optimization** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It covers defining SLIs/SLOs for a search API, reading p50/p95/p99 percentiles, distinguishing client-side latency from Elasticsearch's `took`, characterizing realistic workloads, collecting node/index metrics, tracking queues and rejections, building steady-load benchmarks, and using the results to drive optimization decisions.

The goal is to establish a repeatable baseline: **clear SLO → representative workload → reliable measurements → identify bottleneck → controlled change → re-measure**. Without a baseline, increasing shards, replicas, heap, or thread pools often just shifts the bottleneck to another resource.

## 1. Why Define SLOs Before Optimizing?

Elasticsearch can answer a query in a few milliseconds in a test environment yet take hundreds of milliseconds under hundreds of concurrent requests. The two results do not contradict each other: they describe two different workloads.

Simply saying "search must be fast" gives development and operations teams no shared criterion for evaluation. You need to specify:

- Which endpoint do users call, and what results do they receive?
- How many requests per second occur during normal hours and peak hours?
- What is the mix of simple queries, multi-condition queries, aggregations, and autocomplete?
- What are the maximum allowed p95 and p99 latencies?
- How many errors, timeouts, or HTTP 429 responses are acceptable?
- Is the measurement boundary at the application, gateway, or Elasticsearch?
- Over what time window is the SLO evaluated?

An SLO defines the service's success criteria. The workload defines the load conditions the system must withstand. Percentiles expose the latency tail, where the slowest requests typically degrade user experience.

### 1.1. The Path of a Search Request

A request from a browser or service usually passes through multiple layers:

~~~mermaid
flowchart LR
    U["Client"] --> G["API Gateway"]
    G --> A["Application"]
    A --> Q["Client queue / connection pool"]
    Q --> C["Elasticsearch coordinator"]
    C --> S["Shard query and fetch"]
    S --> C
    C --> A
    A --> G
    G --> U
~~~

User-observed latency may include:

- Network time from the client to the gateway and back.
- Wait time at the gateway, application queue, or connection pool.
- Time for the application to validate inputs, build Query DSL, and serialize the request.
- Time for Elasticsearch to accept, queue, and execute the search.
- Time for shards to execute the query and fetch phases.
- Time for the coordinator to merge results and serialize the response.
- Time for the application to transform results and return the response.

If the SLO is defined at the API level while the dashboard only measures `took` from Elasticsearch, the two sides are measuring two different quantities.

## 2. SLI, SLO, and SLA

These three terms are related but not synonymous:

| Term | Meaning | Example |
| --- | --- | --- |
| SLI (Service Level Indicator) | Metric measuring actual service quality | Proportion of search requests completing under 200 ms |
| SLO (Service Level Objective) | Target set for an SLI over a time window | At least 95% of search requests under 200 ms over 30 days |
| SLA (Service Level Agreement) | Contractual commitment to customers, potentially with commercial consequences | Availability commitment and service credit terms |

An SLO is typically an internal target used to guide product and engineering decisions. An SLA is a formal commitment; you should not automatically turn every internal SLO into an SLA.

### 2.1. Choosing Appropriate SLIs for Search

A search API typically needs at least the following SLI categories:

| Category | Measurable SLIs | What It Should Reflect |
| --- | --- | --- |
| Latency | Client-side p50, p95, p99 | How long users wait |
| Availability | Successful request ratio | Whether the service returns results |
| Correctness | Proportion of valid results per business checks | Whether results meet the API contract |
| Saturation | Queue, active tasks, CPU, heap, breakers | Whether the system has headroom left |
| Throughput | Requests/second and queries by class | How much work the system is serving |
| Rejection | HTTP 429, search thread-pool rejected | Whether load exceeds admission capacity |

Not every metric is a user-facing SLI. CPU, heap, and queues are typically diagnostic signals or early warnings; latency, availability, and correctness are closer to user-perceived service quality.

### 2.2. Defining Which Requests Are Counted

Before computing an SLI, define the denominator and the successful-request numerator:

- Which requests belong to the search service?
- Are health checks, warm-ups, and internal maintenance counted?
- Are client retries counted as one request or one logical operation?
- Are HTTP 4xx errors caused by invalid input counted as service failures?
- How are HTTP 429, timeouts, shard failures, and partial results classified?
- Are requests canceled when a user navigates away included in latency?

For example, for a product search API, you can count valid requests from the gateway to the final response. HTTP 400 requests due to malformed user syntax are separated from system errors; HTTP 429, 5xx, and timeouts are counted as unsuccessful requests. If search returns HTTP 200 with a shard failure and the API requires complete data, the application should classify that response as partial/failure according to its business contract.

### 2.3. Example of a Verifiable SLO

Suppose the `GET /catalog/search` API has the following initial targets:

| SLI | Example SLO | Window |
| --- | --- | --- |
| Latency p95 | ≤ 180 ms | 30 days |
| Latency p99 | ≤ 450 ms | 30 days |
| Successful request ratio | ≥ 99.9% | 30 days |
| Search rejections | Monitored; no sustained increase | 5 minutes and 1 hour |

These are illustrative examples, not default Elasticsearch thresholds. SLO levels must come from user experience requirements, infrastructure budget, dependencies, and baseline measurements. If the application has an autocomplete endpoint requiring very low latency and a reporting aggregation endpoint that can tolerate longer waits, define separate SLOs per request group.

## 3. Understanding p50, p95, and p99

Percentiles describe the latency distribution. With p95 = 180 ms, roughly 95% of requests in the sample have latency no greater than 180 ms; the remaining 5% are slower. With p99 = 450 ms, roughly 99% of requests do not exceed 450 ms; the remaining 1% lie in the slow tail.

| Percentile | How to Read It | Question It Helps Answer |
| --- | --- | --- |
| p50 | Median; half of requests are faster than or equal to this mark | What does a typical request experience look like? |
| p95 | 95% of requests fall at or below this mark | How is the slower group of requests starting to affect users? |
| p99 | 99% of requests fall at or below this mark | Is the very slow tail degrading the user experience? |
| p99.9 | 99.9% of requests fall at or below this mark | Are there extreme tail latency outliers? |

### 3.1. Example of Reading a Distribution

Suppose a window has 10,000 requests:

| Metric | Value |
| --- | ---: |
| p50 | 35 ms |
| p95 | 160 ms |
| p99 | 620 ms |
| p99.9 | 2,400 ms |
| Average | 78 ms |

An average of 78 ms looks fine, yet p99 = 620 ms and p99.9 = 2,400 ms show that a segment of users is waiting a long time. Looking only at the average hides the slow requests behind the majority of fast ones.

The gap between p50 and p99 is also a signal. A stable p50 with a spiking p99 often suggests an issue that appears only under specific conditions: rare but heavy queries, cache misses, hot shards, queue backlogs, GC pauses, disk I/O contention, or large fan-out.

### 3.2. Percentiles Are Not Averages

Do not compute p99 by averaging the p99 values across multiple nodes, routes, or time intervals. Percentiles are not additive like counters. For example, the p99 of two groups can differ vastly; the average of two p99 numbers is not the p99 of the combined requests.

To aggregate properly, you need mergeable histogram buckets or sufficiently detailed latency observations. With a Prometheus histogram, you can compute percentiles by summing buckets across the required dimensions:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(search_request_duration_seconds_bucket[5m])
  )
)
~~~

Example for p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(search_request_duration_seconds_bucket[5m])
  )
)
~~~

The metric and label names are examples; the application must emit an appropriate histogram. If the system only stores per-instance summary percentiles, you cannot simply sum or average those percentiles to produce a cluster-wide percentile.

### 3.3. Enough Samples Are Required to Read p99

p99 is estimated from the slowest 1% of requests. If there are only 100 requests in a window, p99 depends almost entirely on a single observation at the end. With 10,000 requests, the 1% tail contains roughly 100 observations, making the estimate more stable, though you still need to examine the distribution and variance over time.

Practical rules:

- Always display the request count alongside percentiles.
- Avoid interpreting p99 from windows with very few requests.
- For low-traffic endpoints, use a longer window or supplement with per-request analysis.
- Do not rely on p99.9 when sample counts are too small; a very high number may just be a single outlier.
- Keep histogram buckets sufficiently granular around the SLO thresholds.

### 3.4. Track Latency Together With Request Volume

A dashboard showing p99 dropping from 500 ms to 100 ms while traffic fell from 1,000 RPS to 10 RPS does not prove the system was optimized. Always view latency alongside throughput, concurrency, error rate, and node load for full context.

## 4. Defining Latency at the Right Boundary

There are several types of timing to distinguish:

| Quantity | Measured Where | Includes |
| --- | --- | --- |
| Client end-to-end latency | Client or API gateway | Network, queue, application, Elasticsearch, and response |
| Application processing time | Application | Internal processing time via instrumentation |
| Elasticsearch `took` | Search response | Time Elasticsearch reports spending on the request |
| Rally `service_time` | Load generator | Time from sending the request to receiving the response |
| Rally `latency` | Load generator | May also include scheduled wait time before dispatch |
| Shard slow-log duration | Elasticsearch shard | Query or fetch phase duration at the shard |
| Profile timings | Search Profile API | Detailed timing of query execution components |

### 4.1. `took` Is Not the Time the User Waits

A search response includes the `took` field, for example:

~~~json
{
  "took": 42,
  "timed_out": false,
  "_shards": {
    "total": 8,
    "successful": 8,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 120,
      "relation": "eq"
    },
    "hits": []
  }
}
~~~

`42` is the time in milliseconds that Elasticsearch reports for processing the request on the server clock. The client still has to send the request over the network and receive the response; the application may also wait in queues, parse JSON, or execute additional logic. Therefore, client latency is usually higher than `took`, and you should not assume the difference is constant.

Rally also distinguishes `took`, `service_time`, and `latency`. In throughput mode, the next request is sent immediately after a response, so latency and service time may align. With a scheduled request rate, latency also reflects how long a request had to wait before being served. Always check the metric definitions of the specific tool you are using.

### 4.2. Measure at Both Ends

You should measure simultaneously:

1. Client-side histograms to know the API experience.
2. Elasticsearch `took` or query logs to know server-side duration.
3. Shard-level slow logs to pinpoint slow query/fetch phases.
4. Queue and node metrics to detect queuing delays or resource saturation.

If client latency increases while server duration stays flat, investigate the network, gateway, connection pool, application queue, retries, and response processing. If both client latency and server duration rise together, dig into Elasticsearch queries, shard fan-out, queues, CPU, heap, disk, and caches.

## 5. Characterizing Realistic Search Workloads

A benchmark is only valuable when it reflects the production workload. You cannot describe load with a single RPS number.

### 5.1. Cataloging Query Classes

Group requests by function and cost:

| Query Class | Example | Characteristics to Record |
| --- | --- | --- |
| Exact lookup | Looking up an order code or ID | Single document, keyword filter |
| Full-text search | Searching product names or articles | Analyzers, scoring, many results |
| Autocomplete | Suggestions while typing | Very frequent requests, low-latency requirement |
| Filtered listing | Filtering by category, price, availability | Bool/filter, sort, and pagination |
| Faceted search | Counting categories, brands, price ranges | Aggregations and cardinality |
| Reporting | Aggregating over time or groups | Many buckets, large datasets |
| Nested search | Searching inside nested objects | Document-level join-like work |
| Vector/hybrid search | KNN combined with lexical queries | Vector computation and candidate selection |
| Multi-index search | Searching across multiple indices or data streams | Fan-out and coordinator merge |

Do not lump every query under a single `search` label. An autocomplete endpoint may account for most of the RPS while querying only a prefix; a reporting endpoint may receive very few requests yet consume most of the CPU.

### 5.2. Query Mix Ratios

Example catalog workload:

| Query Class | Request Share |
| --- | ---: |
| Full-text search | 35% |
| Filtered listing | 30% |
| Autocomplete | 20% |
| Faceted search | 10% |
| Product lookup | 5% |

These proportions must come from sanitized production logs or traces, not chosen arbitrarily just to make benchmarking easier. If the query mix shifts by hour of day or during campaigns, capture those distinct profiles.

### 5.3. Traffic Patterns

Record:

- Average, p95, and peak RPS per minute.
- Short bursts lasting seconds or minutes.
- Concurrent requests and connection hold times.
- Seasonality by hour, day, holiday, or promotional campaign.
- Number of clients, tenants, user sessions, and cache hit ratio.
- Client retry rates and timeouts.
- Rate of requests canceled when users navigate away.

A steady 500 RPS workload behaves very differently from a workload averaging 100 RPS that spikes to 1,000 RPS for 20 seconds.

### 5.4. Request and Response Sizes

For each query class, record these characteristics:

- JSON request size.
- Number of fields returned and `_source` filtering.
- `size`, `from`, `search_after`, or PIT usage.
- Number of aggregations and buckets.
- Sort fields and sort direction.
- `track_total_hits` and exact counting requirements.
- Highlighting, suggestions, scripts, or runtime fields.
- Median and tail response sizes.
- Number of indices, shards, and data streams queried.

A request returning 10 small hits differs significantly from one returning 500 hits with a large `_source`.

### 5.5. Data and Topology

The benchmark must closely match real data in:

- Total document count and primary data volume.
- Primary shard count, replica count, and shard sizes.
- Cardinality of keyword fields.
- Proportion of documents missing fields, having long arrays, or containing nested objects.
- Timestamp distribution and data recency.
- Number of indices/backing indices queried.
- Hot/warm/cold tiers and node roles.
- Mappings, analyzers, ingest pipelines, and index settings.

Overly uniform synthetic data often produces artificially optimistic results: caches perform better, term distributions differ, and fewer edge cases appear compared to production.

### 5.6. Concurrent Activities

Search does not run in a vacuum. Describe activities running concurrently:

- Bulk indexing or ingest pipelines.
- Refreshes and segment merges.
- Rollover, ILM, or snapshots.
- Shard recovery/relocation.
- Scheduled aggregations/reporting.
- Other workloads sharing the same nodes or storage.
- Query cache and filesystem cache warm/cold state.

If production simultaneously ingests logs and serves dashboards, a search-only benchmark will miss CPU, disk, and filesystem cache contention.

## 6. Using Production Data to Build a Representative Workload

The best baseline usually starts from access logs, distributed traces, gateway metrics, and Elasticsearch monitoring.

### 6.1. Collecting Sufficient Metadata

A measurement record might look like:

~~~json
{
  "timestamp": "2026-11-29T10:15:30.123Z",
  "route": "/catalog/search",
  "query_class": "filtered_listing",
  "duration_ms": 142,
  "status_code": 200,
  "request_bytes": 920,
  "response_bytes": 18400,
  "result_count": 24,
  "retry_count": 0,
  "es_took_ms": 57,
  "tenant_tier": "standard"
}
~~~

This is an illustrative schema. Do not log raw queries containing personal data, access tokens, emails, sensitive keywords, or document sources into telemetry without proper justification and safeguards.

### 6.2. Use Query Classes Instead of Raw Query Labels

Do not attach every raw query string as a metric label because cardinality can grow unboundedly. Instead, classify by route, query template, operation name, or feature group. You can store query fingerprints in access-controlled logs/traces, while metric labels should have a bounded set of values.

### 6.3. Distinguish Original Requests From Retries

If a client retries a request three times, the dashboard may see three HTTP attempts while the user experiences one logical operation. Track separately:

- Logical request count.
- Attempt count.
- Retry count.
- Total duration of the logical operation.
- Retry counts broken down by 429, timeout, or network error.

Unbounded retries can worsen an overload. Use exponential backoff with jitter and retry limits; do not retry invalid inputs or malformed queries.

### 6.4. Identifying Representative Query Templates

For each query class, select representative templates based on frequency and cost. Preserve realistic parameter distributions such as popular categories, large tenants, short/long time ranges, queries with/without results, and different sort orders. A query matching one document is not representative of a query matching thousands of results.

## 7. Measuring Latency and Throughput in the Application

The application should emit duration histograms and request/error counters. Example neutral metric names:

- `search_requests_total{route,query_class,status}`
- `search_request_duration_seconds_bucket{route,query_class,le}`
- `search_request_retries_total{route,reason}`
- `search_response_bytes_bucket{route,le}`
- `search_inflight_requests{route}`

Do not add user IDs, raw search terms, or document IDs as labels. Use properly access-controlled traces/logs for high-cardinality details.

### 7.1. Example: Computing p95 by Route

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(search_request_duration_seconds_bucket[5m])
  )
)
~~~

### 7.2. Example: Computing Request Rate

~~~promql
sum by (route) (
  rate(search_requests_total[5m])
)
~~~

### 7.3. Example: Computing Server Error Ratio

~~~promql
sum(rate(search_requests_total{status=~"5.."}[5m]))
/
sum(rate(search_requests_total[5m]))
~~~

In production, define precisely which status codes count as SLI errors and avoid treating all 4xx responses as infrastructure failures. If counter metrics reset on process restarts, use `rate()` or `increase()` appropriately rather than raw differences.

## 8. Collecting Search Metrics From Elasticsearch

Elasticsearch exposes Node Stats and Index Stats. These counters are typically cumulative since node/index startup; take deltas over a time interval to derive rates or averages.

### 8.1. Node Stats

~~~http
GET /_nodes/stats/indices/search,thread_pool,jvm,breaker,fs
~~~

Key groups to observe:

| Group | Metrics | Meaning |
| --- | --- | --- |
| `indices.search` | `query_total`, `query_time_in_millis` | Query-phase operation count and total time |
| `indices.search` | `fetch_total`, `fetch_time_in_millis` | Fetch-phase operation count and total time |
| `indices.search` | `query_current`, `fetch_current` | Currently executing operations |
| `indices.search` | `open_contexts` | Open search contexts |
| `thread_pool.search` | `active`, `queue`, `rejected`, `completed` | Search thread pool status |
| `jvm` | heap used, GC count/time | Heap pressure and garbage collection |
| `breaker` | estimated/limit, tripped | Circuit breaker pressure |
| `fs` | disk read/write, available bytes | Storage pressure and capacity |

Field names and response structure may vary by version. Check your cluster's API reference before building fixed dashboards.

### 8.2. Index Stats

~~~http
GET /products/_stats/search,query_cache,request_cache
~~~

Index Stats lets you inspect metrics per index and shard. You can examine:

- Query/fetch counts and times.
- Query cache hits, misses, evictions, and memory.
- Request cache hits, misses, evictions, and memory.
- Open search contexts.
- Differences across shards or indices.

Never divide total `query_time_in_millis / query_total` and call it p95. That is only an aggregate counter average and says nothing about the request distribution.

### 8.3. Computing Averages From Counters

If `query_time_in_millis` increases by 12,000 ms and `query_total` increases by 600 over the same window, the counter-based average query-phase time is roughly 20 ms. This is not end-to-end latency because a single search can fan out to multiple shards, and the counters aggregate shard operations.

Use counters to observe trends and compare nodes/shards. Use client histograms or query logs to evaluate request latency.

### 8.4. Inspecting the Search Thread Pool

~~~http
GET /_cat/thread_pool/search?v&h=node_name,name,active,queue,rejected,completed
~~~

- `active`: workers currently running tasks.
- `queue`: tasks waiting in the queue.
- `rejected`: tasks rejected because no more can be accepted.
- `completed`: completed tasks.

Sustained queue growth means requests wait longer before processing. Increasing `rejected` indicates search pressure exceeded admission capacity at that moment. A larger queue size does not create more CPU; enlarging the queue may merely lengthen wait times and hold more work in memory.

### 8.5. Checking Circuit Breakers and Hot Threads

~~~http
GET /_nodes/stats/breaker
~~~

~~~http
GET /_nodes/hot_threads?threads=3
~~~

Breaker trips, high CPU, and hot threads help pinpoint causes such as heavy aggregations, scripts, large fetches, or other tasks. Capture hot threads while the issue is actively occurring; snapshots taken after load subsides may not reflect the bottleneck.

## 9. Tracking Slow Queries and Query Logs

Distinguish between two logging mechanisms:

| Mechanism | Time Scope | Best Suited For |
| --- | --- | --- |
| Search slow logs | Query/fetch phase per shard | Finding slow shards and execution phases |
| Query logging | End-to-end duration measured by Elasticsearch for a search request | Finding slow search requests at the request level |

Slow logs may omit portions of client-observed time, such as network delay, queue wait, or coordinator merge time. Query logging provides an Elasticsearch-side end-to-end view for query operations on supported versions/deployments. Check the feature availability for your Elasticsearch version.

### 9.1. Search Slow Log

By default, slow log thresholds are usually disabled. When investigating, enable them with limits on a specific index:

~~~http
PUT /products/_settings
Content-Type: application/json

{
  "index.search.slowlog.threshold.query.warn": "2s",
  "index.search.slowlog.threshold.query.info": "800ms",
  "index.search.slowlog.threshold.fetch.warn": "1s",
  "index.search.slowlog.threshold.fetch.info": "500ms"
}
~~~

These thresholds are configuration examples only. Choose thresholds based on your baseline and enable them only as long as needed. Logging too many queries increases I/O, log volume, and ingest costs. Never set `0ms` cluster-wide in production without assessing the impact.

### 9.2. Query Logging

Where supported by version and deployment, query logging records search request duration at the coordinator. Current Elastic documentation recommends query logging as a unified option for search operations; slow logs remain useful for indexing and shard-level analysis.

Query logging can apply to Query DSL and query languages supported by the respective version. Check log schemas, thresholds, and configuration permissions for your deployment.

### 9.3. Attaching a Request ID

Send `X-Opaque-Id` from the application to correlate requests between application logs and Elasticsearch logs:

~~~http
GET /products/_search
X-Opaque-Id: catalog-search-req-7f12
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
~~~

Use IDs that contain no personal information. Propagate a traceable ID across the gateway, application, and Elasticsearch so you can locate a specific request without writing raw user queries into every metric.

## 10. Using the Profile API Appropriately

The Profile API provides detailed timing of query execution components:

~~~http
GET /products/_search
Content-Type: application/json

{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "wireless keyboard"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  }
}
~~~

Profiling exposes the query tree, collectors, rewrites, scorers, and per-shard timings. It is a debugging tool to see where a query spends its time.

The Profile API carries significant overhead and does not measure network latency, search thread pool queue wait time, or the full coordinator merge time across shard responses. Therefore:

- Do not enable `profile: true` for all production traffic.
- Run it on reproducible requests in a test environment.
- Use query profiling after metrics/logs identify a suspicious query class.
- Compare profiles of query variants against the same data and conditions.
- Read profiles alongside node stats, shard distribution, and client latency.

Profiling does not replace SLO monitoring or load testing.

## 11. Building a Benchmark That Reflects Real Load

A benchmark should answer a concrete question, for example: "How many search RPS can this cluster serve with p95 under 180 ms, p99 under 450 ms, and error rate under 0.1% while indexing runs at normal levels?"

### 11.1. Preparing the Environment

Document:

- Elasticsearch and JVM versions.
- Node count, roles, CPU, RAM, disk, and network.
- Primary/replica counts and shard sizes.
- Mappings, analyzers, index settings, and templates.
- Data volume and document count.
- Refresh interval and indexing workload.
- Cache warm/cold state.
- Query mix, request rate, and concurrency.
- Load generator CPU/network to ensure it does not become the bottleneck.

Do not compare two benchmarks if hardware, data, query mix, or cache conditions differ without documenting those differences.

### 11.2. Test Phases

| Phase | Purpose | How to Run |
| --- | --- | --- |
| Warm-up | Load classes, open connections, and warm caches | Run the workload before sampling |
| Ramp-up | Increase load in a controlled manner | Step up RPS in stages |
| Steady state | Measure the system under stable load | Hold target RPS/concurrency long enough |
| Burst | Test short spikes | Increase load abruptly per scenario |
| Soak | Detect degradation over time | Sustain load for tens of minutes or hours |
| Recovery | Observe recovery behavior | Reduce load and watch queues/latency return to normal |

Do not treat the first few seconds after startup as representative results. Also, do not measure only once; repeat runs to understand variance.

### 11.3. Open-Loop vs. Closed-Loop

**Closed-loop**: the load generator sends the next request only after the previous one completes. When the system slows down, the request sending rate automatically drops. This is useful for measuring throughput at fixed concurrency, but it can mask overload if your production target is an arrival rate independent of response time.

**Open-loop**: the load generator dispatches requests on a schedule or predefined arrival rate regardless of whether earlier requests have finished. This better simulates systems with continuous incoming traffic. When Elasticsearch slows down, backlogs and latency grow rather than reducing offered load.

If using closed-loop, be aware of coordinated omission: when the system slows down, the generator also slows down, missing samples during intervals when requests should have arrived. This makes tail latency appear better than reality. For workloads requiring guaranteed arrival RPS, use an appropriate dispatch schedule and track scheduled latency, service time, and queues.

### 11.4. Do Not Let the Load Generator Become the Bottleneck

Monitor CPU, memory, network, and connection counts on the benchmark runner. If the generator cannot issue requests at the scheduled rate, the results do not prove Elasticsearch met the load target. Run the generator separately from the cluster and verify offered RPS versus achieved RPS.

## 12. Using Elasticsearch Rally

Elasticsearch Rally is a benchmarking tool that executes workloads defined by tracks and challenges. A track describes the data, operations, and schedule; a challenge selects the tasks to execute.

A typical Rally workflow:

1. Choose a track close to production schema and data scale, or create a custom track.
2. Select query operations corresponding to each query class.
3. Configure target throughput or concurrency based on your traffic profile.
4. Run warm-up and measure steady state.
5. Collect latency percentiles, service time, throughput, and error rates.
6. Save race parameters so future runs repeat under matching conditions.
7. Compare baseline and candidate using the same track, data, hardware, and load.

Rally can report latency, service time, and `took`. Latency in scheduled mode may include wait time until the scheduled send time; service time measures the send/receive round trip; `took` is the server processing time reported by Elasticsearch. Read Rally's FAQ for your version to understand the exact metrics and modes running.

Do not treat Elastic's public benchmarks as performance guarantees for your own cluster. Public benchmarks use specific environments, datasets, and goals; their primary value is methodology reference and detecting performance regressions under identical conditions.

## 13. Evaluating Load, Concurrency, and Capacity

RPS alone does not reveal the full load picture. Combine arrival rate, processing time, and in-flight requests.

### 13.1. Little's Law

In a stable system, Little's Law states:

\[
L = \lambda W
\]

Where:

- `L`: average number of requests inside the system.
- `λ`: average arrival rate (requests/second).
- `W`: average time a request spends in the system (seconds).

For example, if an API receives 800 RPS with an average latency of 120 ms (0.12 seconds):

\[
L = 800 \times 0.12 = 96
\]

On average, about 96 requests are in-flight in the system. This is an estimate for the entire measured boundary—not the number of Elasticsearch threads or shard tasks.

Do not substitute p99 for `W` in Little's Law. The formula describes steady-state averages; p95/p99 describe tail latency.

### 13.2. Offered Load and Achieved Load

- **Offered load**: the rate the load generator or clients intend to send.
- **Achieved throughput**: the number of requests actually completed per unit time.
- **In-flight**: requests sent but not yet completed.
- **Queue backlog**: requests/tasks waiting to be processed.
- **Rejection**: requests refused when the system cannot accept more work.

If offered load rises while achieved throughput plateaus and queues and latency climb, the system is approaching or past saturation. Pushing higher RPS will not necessarily increase throughput.

### 13.3. Shard Fan-Out

A single search request may be dispatched to many shards. The coordinator must orchestrate the query, gather results, and merge them. As participating shards increase, coordination and network overhead can grow; a single slow shard can also delay the overall response.

Record the number of shards queried, shards skipped, query/fetch times, shard failures, and load distribution across nodes. Do not count only total shards in the cluster; what matters is how many shards each query touches and how those shards are distributed.

## 14. Reading Bottleneck Signals From Metrics

Use combinations of symptoms rather than a single isolated metric:

| Symptom | Likely Areas to Inspect |
| --- | --- |
| p50 stable, p99 spiking | A subset of heavy queries, hot shard, cache misses, GC pauses, or queuing |
| Client latency up, `took` flat | Network, gateway, application queue, connection pool, retries, or response processing |
| `took` up alongside CPU | Heavy queries/aggregations, scripts, scoring, fan-out, or CPU contention |
| Search queue and rejections rising | Search thread pool saturated; inspect query mix, node capacity, and hotspots |
| Fetch time increasing | Many hits, large `_source`, stored fields/highlighting, or disk I/O |
| Query phase increasing | Query DSL, analyzers, scoring, filters, aggregations, or shard fan-out |
| Heap/GC rising with p99 | Allocation pressure, aggregation buckets, fielddata, request payloads, or query contexts |
| Breaker trips | Request memory usage exceeded safety limits |
| One node noticeably slower | Shard skew, hot node, differing hardware, or uneven workload |
| Low CPU but high latency | Disk I/O, network, queuing, locks/contention, or downstream waits |
| Cache misses jump after deploy | Changes to query shape, routing/preference, or cache warm-up |
| Rejections rising with 429s | Clients need backoff; cluster needs load shedding/throttling or added capacity |

### 14.1. Computing Deltas for Counters

Counters such as `query_total`, `query_time_in_millis`, and `rejected` are typically cumulative. Take two snapshots at times `t1` and `t2`:

\[
rate = \frac{counter(t2)-counter(t1)}{t2-t1}
\]

If a node restarts between two readings, counters can reset; handle counter resets before computing rates. Do not use cumulative counters since boot to compare nodes with different uptimes.

### 14.2. Queues and 429 Responses

When the search thread pool queue grows persistently, new requests must wait. When no more tasks can be accepted, Elasticsearch may return HTTP 429 `TOO_MANY_REQUESTS`. Clients should retry boundedly with exponential backoff and jitter, while you investigate the root cause: overly expensive queries, traffic spikes, insufficient capacity, or node hotspots.

Merely increasing queue size usually just makes the backlog longer. First eliminate unnecessary work, regulate concurrency, fix queries, or add capacity after pinpointing the bottleneck.

## 15. Optimizing Queries Toward SLO Targets

Once you know which query class violates its SLO, optimize from lowest risk to architectural changes.

### 15.1. Reducing Unnecessary Work

- Return only fields the client uses; consider `_source` filtering.
- Choose an appropriate `size`; avoid returning hundreds or thousands of hits if the UI displays one page.
- Use `track_total_hits: false` or a threshold when exact counts are unnecessary.
- Avoid deep pagination with `from`/`size`; use PIT with `search_after` for deep traversal.
- Avoid script scoring/sorting if standard queries satisfy requirements.
- Limit aggregation bucket counts and time ranges.
- Choose proper field mappings for exact match, sorting, and aggregations.

### 15.2. Caching the Right Workload

Elasticsearch has the filesystem cache, query cache, and shard request cache. They are not a single cache:

- The filesystem cache holds index data pages in the OS cache.
- The query cache stores results of eligible filter queries per segment.
- The request cache stores shard-level results of eligible requests; by default it primarily caches searches with `size: 0`.

Cache hits depend on query shape, shards, nodes, and data mutations. You can use a stable `preference` per user/session for sequences of similar queries to improve the chance of hitting the same shard copies' caches. Measure hits/misses/evictions and latency before and after changes; never assume enabling a cache improves every query.

### 15.3. Shard and Index Layout

Shard count affects fan-out, parallelism, memory, and filesystem cache. Too many small shards increase overhead; too few huge shards can limit parallelism or create shard hotspots. Benchmark with production-like data and measure shard distribution across nodes.

### 15.4. Aggregations and Cardinality

Aggregations on high-cardinality fields or with many buckets can consume heavy CPU and heap. Measure bucket counts, response size, and breakers. For terms aggregations, consider `size`, `shard_size`, composite aggregations for bucket pagination, or pre-aggregation if business logic permits.

### 15.5. Do Not Optimize by Breaking Correctness

Do not disable exact hit counts, drop filters, alter analyzers, or shrink bucket counts if doing so breaks product semantics. Every optimization needs a correctness check: identical inputs must satisfy the result contract before and after the change.

## 16. Building SLO Dashboards and Alerts

A search dashboard should include these layers:

| Panel | Metrics | Breakdown |
| --- | --- | --- |
| User experience | p50/p95/p99 client latency | Route, query class, region |
| Traffic | RPS, concurrency, request count | Route, tenant tier |
| Reliability | Error ratio, timeouts, 429s, partial results | Status, failure class |
| Elasticsearch | `took`, query/fetch time, query count | Index, node, shard when needed |
| Saturation | Search queue, active, rejected | Node |
| Resources | CPU, heap, GC, breakers, disk I/O | Node |
| Cache | Query/request cache hits, misses, evictions | Index/node |
| Data layout | Shard count/size, open contexts | Index/data stream |

### 16.1. Alerting on SLOs

Primary alerts should reflect user experience:

- p95 or p99 exceeding thresholds in a window with sufficient samples.
- Rapidly increasing error budget burn rate.
- Rising timeout or HTTP 429 rates.
- Search API returning partial results outside policy.

Diagnostic alerts can watch queue backlogs, rejections, breaker trips, heap/GC, and node imbalance. A spike in a single metric does not always warrant paging; correlate with SLO impact to reduce alert noise.

### 16.2. Error Budget

If the successful request ratio SLO is 99.9%, the error budget is 0.1% of requests over the evaluation window. With 10 million requests over 30 days, the theoretical budget is 10,000 unsuccessful requests as defined by the SLI.

Error budgets balance velocity and stability. When the budget burns quickly, prioritize risk reduction and fix latency/error root causes before shipping major performance changes.

### 16.3. Multi-Window Burn Rate

Use a short window to detect incidents quickly and a long window to avoid paging on transient spikes. For instance, track the error ratio over 5 minutes and 1 hour against the error budget burn rate. Specific thresholds depend on your SLO, volume, and service criticality.

## 17. Controlled Optimization Workflow

Each optimization iteration should maintain a before/after record:

1. Pick one violating SLO and query class.
2. Verify sufficient sample counts and the right measurement boundary.
3. Collect the workload, query fingerprints, and node/index metrics.
4. Reproduce in a benchmark with similar data and concurrency.
5. Profile a representative request if needed to locate expensive query components.
6. Formulate a concrete hypothesis, such as reducing `track_total_hits` or limiting fetched fields.
7. Change an attributable group of variables.
8. Re-run the benchmark under identical workload, cache conditions, and hardware.
9. Compare p50/p95/p99, RPS, errors, queues, CPU, heap, and correctness.
10. Canary or phased rollout, continuing to monitor production SLOs.

Do not change shard count, replica count, Query DSL, refresh interval, and heap simultaneously and then claim one of them improved latency. Changing multiple variables at once destroys attribution.

## 18. Lab: Defining SLOs and Building a Catalog Search Baseline

This lab simulates how an engineering team establishes a baseline for a product search API. The target numbers are hypothetical for practicing the workflow; replace them with your real system's metrics and requirements.

### Step 1. Write the SLO

Define the API scope:

| Component | Lab Value |
| --- | --- |
| Route | `GET /catalog/search` |
| Window | 30 days |
| Latency p95 | ≤ 180 ms |
| Latency p99 | ≤ 450 ms |
| Successful request ratio | ≥ 99.9% |
| Peak traffic | 600 RPS |
| Query classes | Full-text, filter listing, autocomplete, facets |

Specify that latency is measured at the gateway or application. Do not use Elasticsearch `took` as the SLI in place of client latency.

### Step 2. Define the Query Mix

~~~json
{
  "query_mix": {
    "full_text": 0.35,
    "filtered_listing": 0.30,
    "autocomplete": 0.20,
    "facets": 0.10,
    "lookup": 0.05
  },
  "peak_rps": 600,
  "burst_rps": 900,
  "steady_state_minutes": 30
}
~~~

Construct the workload from sanitized query templates. Preserve distributions of categories, price ranges, zero-result queries, popular queries, and rare queries.

### Step 3. Record Client Metrics

The application needs duration histograms and request counters. Record route/query class, status, retries, and response size. Ensure histogram buckets cover around 180 ms and 450 ms to evaluate the SLO.

### Step 4. Collect Elasticsearch Stats

~~~http
GET /_nodes/stats/indices/search,thread_pool,jvm,breaker,fs
~~~

~~~http
GET /products/_stats/search,query_cache,request_cache
~~~

~~~http
GET /_cat/thread_pool/search?v&h=node_name,name,active,queue,rejected,completed
~~~

Save snapshots before, during, and after steady state. Compute counter deltas per window; compare individual nodes to spot hotspots.

### Step 5. Run Warm-Up and Steady Load

- Warm up the workload for a few minutes.
- Step up load through stages, e.g., 100, 250, 400, and 600 RPS.
- Hold each stage long enough for latency to stabilize.
- Run a brief 900 RPS burst to observe queues and rejections.
- Run a soak test to detect degradation over time.
- Record offered RPS and achieved RPS at each stage.

If using Rally, choose a track or custom track with a matching query mix and read latency, service time, and `took` separately.

### Step 6. Build the Baseline Table

Record actual measured results in the table:

| Load | Offered RPS | Achieved RPS | p50 | p95 | p99 | Error % | Search queue/rejected |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Warm-up | — | — | — | — | — | — | — |
| 100 RPS | — | — | — | — | — | — | — |
| 250 RPS | — | — | — | — | — | — | — |
| 400 RPS | — | — | — | — | — | — | — |
| 600 RPS | — | — | — | — | — | — | — |
| 900 RPS burst | — | — | — | — | — | — | — |

Do not fill in predicted estimates as measured results. Also record versions, hardware, data size, shard layout, and cache state so runs can be reproduced later.

### Step 7. Analyze Violations

Suppose at 600 RPS, p50 = 55 ms, p95 = 210 ms, p99 = 800 ms, and the search queue grows. Check:

- Which query class creates the slow tail.
- Which node has high queue or rejections.
- Query/fetch times and participating shard counts.
- CPU, GC, breakers, and disk.
- Cache hits/misses.
- Request/response sizes and hit counts.
- Client connection pools, retries, and gateway queues.

Do not conclude the root cause from a summary table alone. Drill down by route/query class and node/shard.

### Step 8. Test One Change

For instance, if listing queries are computing exact counts over millions of hits while the UI only renders paginated results, test changing `track_total_hits` to an appropriate threshold. Re-run the identical workload, verify correctness against the UI contract, and compare p95/p99, RPS, CPU, and responses.

### Step 9. Rollout Decision

Promote the change to production only when:

- SLOs improve or remain within target.
- Error rate and correctness do not regress.
- No new queue, heap, or breaker pressure is introduced.
- Benchmark results have sufficient samples and are reproducible.
- A canary/rollback plan and monitoring dashboards are in place.

## 19. Common Mistakes in Measuring and Optimizing

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Looking only at average latency | Hides the slow tail | Track p50/p95/p99 and sample counts |
| Averaging p99 across nodes | Percentiles do not aggregate like counters | Use histogram buckets or raw samples |
| Using `took` as the client SLO | Ignores network, gateway, and application | Measure end-to-end at client/gateway |
| Running a single query in Dev Tools | Ignores concurrency and query mix | Benchmark a representative workload |
| Testing only warm caches | Misses cold caches or cache churn | Test warm/cold matching production behavior |
| Using closed-loop for arrival-rate workloads | Load drops when the system slows | Use scheduled/open-loop tests when appropriate |
| Underpowered load generator | Offered RPS falls below target | Monitor and scale the generator |
| Tiny or overly uniform datasets | Cache and term distributions differ from production | Use realistic data scale and distributions |
| Lumping all queries into one percentile | Heavy query classes are masked by light ones | Segment by route/query class |
| Using raw queries or user IDs as metric labels | Unbounded cardinality and sensitive-data risks | Use bounded labels; put details in access-controlled logs/traces |
| Setting slow log thresholds too low | Increases log volume and I/O | Enable per index with selective thresholds |
| Profiling every request | Profiling adds significant overhead | Profile reproducible requests in test environments |
| Growing the search queue to stop 429s | Longer backlogs and wait times | Fix expensive queries, shed/throttle load, or add capacity |
| Unbounded retries on 429 | Amplifies overload | Exponential backoff, jitter, and retry budgets |
| Changing multiple settings at once | Cannot tell which change had an effect | Change one variable group at a time and re-benchmark |
| Treating public benchmarks as cluster guarantees | Hardware and workloads differ | Benchmark with your own data, topology, and traffic |

## 20. Pre-Publication Checklist for SLOs and Benchmarks

- [ ] Defined routes and logical operations belonging to the search service.
- [ ] Defined successful requests, errors, timeouts, retries, and partial results.
- [ ] Selected a latency measurement boundary aligned with user experience.
- [ ] Recorded p50, p95, p99 alongside request counts.
- [ ] Used histograms or raw samples to aggregate percentiles.
- [ ] Split query classes by functionality and cost.
- [ ] Measured normal, peak, and burst RPS as well as concurrency.
- [ ] Documented request/response sizes, pagination, sorting, and aggregations.
- [ ] Used production-like data volume, mappings, and shard layout.
- [ ] Accounted for indexing, refreshes, merges, and concurrent workloads.
- [ ] Tracked client latency alongside Elasticsearch `took`.
- [ ] Collected Node Stats, Index Stats, and search thread pool metrics.
- [ ] Checked 429s, rejections, queues, breakers, CPU, heap, GC, and disk.
- [ ] Used slow logs/query logs and the Profile API appropriately.
- [ ] Verified the load generator is not the bottleneck.
- [ ] Executed warm-up, ramp-up, steady state, burst, and soak phases.
- [ ] Documented versions, hardware, data, and benchmark parameters.
- [ ] Verified correctness after every change.
- [ ] Prepared dashboards, alerts, error budgets, and a rollback plan.

## 21. Self-Check Exercises

1. Distinguish SLI, SLO, and SLA in the context of a search API.
2. Why must an SLO specify the measurement boundary and which requests are counted?
3. What does p95 = 200 ms mean? How is the remaining 5% of requests described?
4. Why can average latency look good while p99 is terrible?
5. Why can't you average per-node p99 values to get the cluster-wide p99?
6. How many samples are needed for p99 to be meaningful, and why must sample counts be displayed?
7. Distinguish client latency, Elasticsearch `took`, Rally service time, and shard slow-log duration.
8. What factors must be recorded to describe a realistic query mix?
9. Why can workloads with the same RPS but different query mixes generate completely different loads?
10. Distinguish open-loop and closed-loop load testing.
11. How can coordinated omission skew tail latency results?
12. What search metrics do Node Stats and Index Stats provide?
13. Why is `query_time_in_millis / query_total` not p95?
14. What do rising search thread pool queues and rejections indicate?
15. When should you use slow logs, query logs, and the Profile API?
16. Why doesn't the Profile API replace client-side latency measurement?
17. How does Little's Law help estimate average concurrency?
18. When should SLOs be split by query class?
19. Design a benchmark for a catalog search with 600 peak RPS, 5 query classes, and concurrent indexing.
20. If p50 is stable but p99 triples, what data will you inspect before changing configuration?

## 22. Summary

Search SLOs must describe the quality users receive at a defined load. Use latency, availability, and correctness SLIs; set p95/p99 targets alongside error rates and evaluation windows. Percentiles capture tail latency, whereas averages only show the mean. Always read percentiles alongside sample counts and never average percentiles across nodes.

Measure client-side latency to evaluate the API while using `took`, query logs, slow logs, the Profile API, and Node/Index Stats to locate root causes inside Elasticsearch. Characterize workloads by query mix, RPS, concurrency, bursts, request/response sizes, data, shard layout, caches, and concurrent indexing. Benchmarks need warm-up, ramp-up, steady state, burst, and soak phases; choose open-loop or closed-loop based on your traffic model, and ensure the load generator has sufficient capacity.

When optimizing, pick a specific SLO and query class, reproduce the load, identify the bottleneck, apply controlled changes, and re-measure latency, throughput, errors, resource usage, and correctness. This workflow separates query, queue, shard, cache, storage, and application-path issues and turns search optimization into measurable, repeatable engineering work.

### References

- [Google SRE Workbook – Monitoring](https://sre.google/workbook/monitoring/)
- [Elasticsearch – Tune for search speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/search-speed)
- [Elasticsearch – Node Stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-nodes-stats)
- [Elasticsearch – Index Stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-stats)
- [Elasticsearch – Query logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/query-logs)
- [Elasticsearch – Slow query and index logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs)
- [Elasticsearch – Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)
- [Elasticsearch – Thread pool settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings)
- [Elasticsearch – Rejected requests](https://www.elastic.co/docs/troubleshoot/elasticsearch/rejected-requests)
- [Elasticsearch – Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Elasticsearch – The shard request cache](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/shard-request-cache)
- [Elasticsearch Rally – FAQ](https://esrally.readthedocs.io/en/stable/faq.html)