# Slow Queries, Oversized Traces, and UI Out-of-Memory Issues

Jaeger helps find traces, inspect span relationships, and identify slow services. As data grows, three problems often appear together: queries take a long time, a single trace contains too many spans or huge attributes, and the browser consumes excessive memory when rendering traces. Although these three phenomena can be related, they must be diagnosed separately.

Slow queries can originate from storage, overly broad filters, indexes, or Query service resources. Oversized traces usually come from instrumentation creating too many spans, wide fan-out, loops, or payloads written into attributes. UI out-of-memory errors typically occur when users open traces containing thousands of spans, many events, or huge values, forcing the browser to hold and render a large volume of data.

This article explains how to recognize each problem, collect evidence, narrow queries, reduce trace size, and protect Jaeger v2 resources.

## Objectives

After completing this article, you can:

- Distinguish a slow Query service, slow storage, and oversized traces.
- Narrow queries by service, operation, time range, and appropriate conditions.
- Measure trace size via span counts, events, links, and attribute sizes.
- Identify causes driving high browser memory consumption in the Jaeger UI.
- Optimize instrumentation, sampling, Collector pipelines, and storage.
- Set alert thresholds and operational workflows when Query or the UI degrades.

## 1. Distinguish the Three Symptoms

| Symptom | Common indicators | Area to check first |
|---|---|---|
| Slow queries | Trace searches take long, service/operation lists load slowly, API responds late or times out | Query filters, Jaeger Query, storage backend, and indexes |
| Oversized traces | A single trace has thousands of spans, many events/links, or attributes with long payloads | Instrumentation, fan-out, loops, propagation, and pipeline |
| UI out-of-memory | Browser tab RAM climbs, scrolling/zooming lags, tab freezes or crashes | Returned trace size, spans to render, browser, and extensions |

Symptoms can cascade. For example, a broad query returning multiple large traces forces the Query service to read and serialize large amounts of data; the browser then renders many spans and can exhaust memory. Conversely, if a single trace is already huge, even a query returning one trace can stall the UI.

Before changing configurations, determine the scope:

- Do all users experience slow queries or only one specific query?
- Does only one service or operation produce huge traces, or do all services?
- Is the API slow to respond, or does the API respond quickly while the browser freezes when opening the trace?
- Did storage latency increase at the same time, or is the Query Pod starved of CPU/memory?
- Did the issue start after traffic growth, instrumentation changes, enabling debug mode, or a backend upgrade?

Pinpointing the starting point avoids increasing browser RAM to compensate for slow storage, or scaling Query replicas to mask a trace with tens of thousands of spans.

## 2. Understand the Query Flow in Jaeger v2

In Jaeger v2, the `jaeger_query` extension receives requests from the UI or Query API, reads data through the backend declared in `jaeger_storage`, and returns results to the client. Searching for traces typically requires finding traces matching service, operation, time range, and tags.

    User / application calls Query API
                 |
                 v
          Jaeger Query HTTP/gRPC
                 |
                 v
       Storage backend and index
                 |
                 v
        Read matching traces
                 |
                 v
        Serialize return payload
                 |
          +------+------+
          |             |
          v             v
       Jaeger UI     Query client

Total latency can comprise:

1. Time for the client to send the request and receive the response.
2. Time for the Query service to authenticate, parse filters, and dispatch the query.
3. Time for storage to search indexes and read traces.
4. Time for the Query service to convert, assemble, and serialize results.
5. Time for the browser to download, parse, and render data.

Measure each segment separately if possible. High API response times point investigation toward Query/storage/network. Fast API responses paired with a frozen UI point toward data volume to render, JavaScript performance, or browser memory.

## 3. Narrow Queries Before Optimizing Infrastructure

The broader the query, the more data storage must scan and the Query service must process. When investigating, start with a specific service and a short time window, then widen gradually.

An effective search workflow:

1. Select the exact service.
2. Select the operation if the request type is known.
3. Bound the time range around when the error occurred.
4. Add tags or duration conditions when further narrowing is needed.
5. Limit the number of returned traces.
6. Open one representative trace before selecting additional traces.

Do not use a whole day or multiple days as a default when looking for a recent error. Use timestamps from logs, metrics, or application events to establish the search window.

### 3.1. Use the Query API with Narrow Filters

Compatible Jaeger Query APIs typically expose a trace search endpoint at `/api/traces`. The following example queries service `checkout` over a short lookback and caps returned traces:

    curl -G 'http://localhost:16686/api/traces' \
      --data-urlencode 'service=checkout' \
      --data-urlencode 'operation=POST /orders' \
      --data-urlencode 'lookback=1h' \
      --data-urlencode 'limit=20'

Check supported endpoints and parameters against your running Jaeger version. If Query is protected by TLS or authentication, use HTTPS and issued credentials. Never store tokens in shell history or operational docs.

You can compare query response timings:

    curl -sS -o /tmp/jaeger-traces.json \
      -w 'http_status=%{http_code} total_seconds=%{time_total} size_bytes=%{size_download}\n' \
      'http://localhost:16686/api/traces?service=checkout&lookback=1h&limit=20'

Response size and API duration distinguish slow server-side processing from clients downloading an oversized response. Response files may hold sensitive span data; store them in controlled locations and delete them per policy after investigation.

### 3.2. Use Stable Time Ranges and Operations

Querying solely by service over a wide time range can return many traces. If operation names contain dynamic IDs, the operation list also grows huge and hard to navigate. Use stable operation names based on route templates or RPC methods.

When hunting a specific request, prefer the trace ID captured from application logs or correlation context. Looking up by trace ID avoids scanning large trace sets with broad filters.

Do not raise `limit` just to “be sure you see” a trace. Increasing `limit` enlarges responses and can drive higher Query/UI memory usage. If you need to analyze many results, split queries across time windows or services.

## 4. Diagnose Slow Queries

Start by determining whether the Query service or storage is the bottleneck. Inspect API response times, Query logs, Pod CPU/memory, concurrent requests, and backend metrics.

Common indicators:

- Query Pod uses high CPU while serializing responses or handling many concurrent requests.
- Query Pod memory grows with concurrent requests or large responses.
- Storage search latency climbs, thread pools/queues saturate, or the backend returns errors.
- Missing indexes, unsuitable mappings, or fragmented data make queries expensive.
- Queries without service/operation/time range force broad storage scans.
- Network latency or connection errors exist between Query and storage.
- The backend is merging, compacting, rebalancing shards/partitions, or running maintenance.

### 4.1. Inspect Kubernetes Workloads

Inspect Query resources and Pods managed by the OpenTelemetry Operator:

    kubectl get opentelemetrycollectors -n observability
    kubectl get deployments,pods,services -n observability
    kubectl top pods -n observability
    kubectl describe pod <jaeger-query-pod> -n observability
    kubectl logs <jaeger-query-pod> -n observability --since=15m

If Query and Collector share one all-in-one Jaeger v2 process, trace ingestion load can compete for CPU and memory with query load. When needed, consider separating ingest and Query roles into dedicated workloads backed by supported shared storage.

Check resource requests/limits. If containers regularly hit CPU limits, response times increase due to throttling. If memory hits its limit and Pods get `OOMKilled`, Query can restart under heavy load.

Do not raise resource limits blindly. First measure request rate, response size, concurrency, and backend latency to see which resource is actually constrained.

### 4.2. Inspect the Storage Backend

The storage backend supplies Query's data. Depending on backend type, monitor:

| Backend | Metrics or conditions to inspect |
|---|---|
| Elasticsearch/OpenSearch | Search latency, rejected requests, thread pool queues, shard health, heap, disk, and merge/refresh |
| Cassandra | Read latency, pending compactions, tombstones, consistency errors, node health, and disk |
| Kafka in streaming topologies | Consumer lag, broker request latency, partition distribution, and auth errors |
| Other backends | Read/write latency, connection pools, queues, retries, timeouts, and resource state per vendor guidance |

If storage has multiple shards or partitions, inspect data distribution and skew. Do not raise shards, replicas, or concurrency without knowing backend limits; those changes can increase management overhead and slow the system further.

Compare the same query at two times: low load vs. during the incident. If Query latency rises alongside storage search latency, investigate the backend and indexes first. If storage responds fast yet the Query API stays slow, inspect CPU, memory, concurrency, and serialization in the Query service.

### 4.3. Inspect Service and Operation Lists

Service/operation lists can load slowly if data holds many distinct values or the backend must aggregate over large datasets. Operation names containing UUIDs, emails, full URLs, or user IDs fragment the catalog.

Standardize operation names in instrumentation:

- `GET /orders/{orderId}` instead of `GET /orders/12345`.
- `inventory.v1.InventoryService/GetItem` instead of method names embedding item IDs.
- `process-payment` instead of `process-payment-<transactionId>`.

Do not collapse genuinely distinct business operations. The goal is removing dynamic parts while keeping meaningful methods and routes.

## 5. Identify Oversized Traces

A trace can become large due to span count, event/link count, attribute size, or a combination of these. Examine both span count and payload size.

Common causes:

- One request fans out to hundreds or thousands of downstream calls.
- Loops create a span per item in a huge batch.
- Instrumentation records spans for overly granular or frequent internal operations.
- Nested retries add many spans to the same request.
- Messaging consumers process large batches and emit a span per message/item.
- Events contain stack traces, payloads, SQL literals, or request/response bodies.
- Attributes are duplicated across many spans despite already existing at the resource level.
- A long-lived trace accumulates unbounded background tasks.

For instance, an aggregator API calls 500 sub-services and each creates 20 spans. The trace can exceed 10,000 spans. Even if each span is small, the total trace is huge and hard to display.

### 5.1. Analyze Trace Structure

When opening a representative trace, inspect:

- Total span count and span tree depth.
- Which service or operation generates the most spans.
- Unusually large sibling span counts.
- Loops producing identical operation names under the same parent.
- Event count and link count per span.
- Attributes with long or repeated values.
- Spans with extreme durations or traces stretched by background tasks.
- Retries producing repeated branches or errors.

Locate the parent span spawning excessive children first, then identify the instrumentation or loop generating them. Do not drop spans merely because counts are high if they are needed for dependency analysis; pick the right level of detail.

### 5.2. Measure Size Instead of Counting Spans Alone

Two traces of 1,000 spans each can differ dramatically in byte size. Trace A has only a few short attributes per span; trace B carries bodies, stack traces, and large events. Therefore, track:

- Spans per trace.
- Event and link counts.
- Average and high-percentile attribute sizes.
- OTLP payload size before and after batching/compression.
- Response size returned by Query.
- Time for Query to read, serialize, and return the trace.

Not every Jaeger version exposes trace-size metrics under the same names. When needed, measure at the SDK/exporter or Collector internal telemetry. Avoid creating metrics labeled by trace ID or span ID because cardinality explodes rapidly.

## 6. Reduce Trace Size at the Source

Trimming data at instrumentation is usually most effective because spans are dropped or shrunk before serialization and OTLP transmission.

### 6.1. Create Spans Only for Valuable Operations

Keep spans for meaningful boundaries: incoming requests, RPCs, database queries, messaging operations, service calls, and significant business stages. Do not create spans for every variable assignment, tiny loop iteration, or internal step that adds no diagnostic value.

For a loop processing many items, create one span for the whole batch recording item count, duration, and success/failure counts. Create per-item child spans only when per-item error or latency diagnostics are needed and their cost has been evaluated.

### 6.2. Avoid Recording Large Payloads

Never log entire request bodies, response bodies, message bodies, SQL with literals, or huge stack traces into spans. Substitute compact metadata:

| Large value | Replace with |
|---|---|
| Request/response body | Content type, size, outcome code, and operation type |
| Item list | Count, success/failure counts, and summary stats |
| SQL with literals | Operation name or normalized query |
| Message payload | Message type, destination, size, and non-sensitive correlation ID |
| Long exception | Exception type, error code, and sanitized message |

Do not include passwords, tokens, cookies, authorization headers, or unnecessary personal data in traces. If payloads are needed for investigation, store them in an access-controlled system with dedicated retention; keep only an appropriate reference ID in the trace.

### 6.3. Limit Attributes, Events, and Links

OpenTelemetry SDKs typically provide limits on span attribute counts, value lengths, event counts, and link counts. Example environment variables supported depending on language/SDK:

    OTEL_ATTRIBUTE_COUNT_LIMIT=64
    OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
    OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=64
    OTEL_SPAN_EVENT_COUNT_LIMIT=32
    OTEL_SPAN_LINK_COUNT_LIMIT=32

These are starting points for testing, not universal thresholds for all systems. Check SDK docs and exact versions to verify which variables are supported, which limits override general limits, and truncation/drop behavior when limits are exceeded.

Count limits do not replace selective instrumentation. A span with 64 attributes holding 64 huge payloads can still be massive.

## 7. Use the Collector to Protect the Pipeline

Jaeger v2 uses OpenTelemetry Collector configuration. Processors can strip unneeded attributes, truncate remaining values, and batch before export.

The following example deletes query strings and sensitive headers, then truncates string attributes:

    processors:
      attributes/minimize:
        actions:
          - key: url.query
            action: delete
          - key: http.request.header.authorization
            action: delete
          - key: http.request.header.cookie
            action: delete
      transform/bound-values:
        error_mode: ignore
        trace_statements:
          - context: span
            statements:
              - truncate_all(attributes, 1024)
      batch: {}

    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [attributes/minimize, transform/bound-values, batch]
          exporters: [jaeger_storage_exporter]

This is an illustrative snippet to merge into an active Jaeger v2 config. The image must include the corresponding `attributes` and `transform` processors. Check component availability in your pinned image; if the binary lacks a component, the process will fail to start with that config.

Delete sensitive fields via `delete` before applying truncation. Truncating a token can still expose its prefix or suffix depending on handling. Processors also run only after the Collector receives the payload; if huge requests already strain the application or network, trim them at the SDK.

If a trace contains too many spans due to fan-out, `attributes` processors will not reduce span count. Fix instrumentation, cap batch/fan-out, apply appropriate sampling, or adjust the processing model.

## 8. Tune Sampling Intentionally

Sampling caps how many traces are kept, yet does not replace fixing oversized traces. A single sampled trace can still contain thousands of spans and huge payloads.

- Head sampling in the SDK reduces trace volume sent from the source. Choose ratios and rules aligned with SLOs while giving critical errors a path to be kept.
- Tail sampling in the Collector can retain traces based on error status, latency, or attributes after spans arrive. This requires buffering data during the decision window and sufficient memory.
- With distributed tail sampling, route spans sharing a trace ID to the same decision point; otherwise, Collectors see only fragments of a trace.

Do not lower sampling rates to hide a single huge trace before finding its root cause. If a single request generates too many spans, sampling only lowers how often the symptom appears without shrinking the trace itself.

## 9. Reduce Pressure on the Jaeger UI and Browser

The Jaeger UI fetches trace data and constructs span trees, timelines, and attribute details. A huge trace generates many DOM nodes, connecting edges, and text blocks. As a result, the browser can consume heavy RAM and CPU even when the Query API returned cleanly.

Mitigations:

1. Narrow service, operation, and time range before opening traces.
2. Inspect one representative trace rather than opening batches of huge traces simultaneously.
3. Use a trace ID from logs or requests to open the exact trace under investigation.
4. Avoid keeping multiple tabs open with massive traces.
5. Close unused tabs and retry in an extension-free browser if extensions might leak memory.
6. Check response size and API timing before blaming the UI.
7. If the UI freezes on a specific trace, record its trace ID, span count, and response size, then investigate the span source.

There is no universal span count ceiling that guarantees smooth rendering across all browsers. Limits depend on RAM, CPU, browser version, event counts, tree depth, and attribute sizes. Do not work around oversized traces by raising workstation or browser memory limits while ignoring why the trace is huge.

If the Query API responds fast yet the UI tab's RAM spikes sharply, focus on trace size and client rendering. If both the API and UI are slow, keep investigating the Query service and storage.

## 10. Optimize Storage and Query Workloads

When broad queries and large volumes are regular requirements, optimize storage and workloads rather than merely asking users to narrow searches.

Measures to consider:

- Use a Jaeger v2-supported backend and configure indexes/partitions per backend guidance.
- Set appropriate retention to bound searchable data volume.
- Monitor shard/partition health, compactions, merges, disk, and heap.
- Size CPU/memory requests and limits for Query and Collector from measured load.
- Separate Query from ingest if both roles contend for resources in the same process.
- Scale Query replicas horizontally when supported by the backend and architecture, while checking connection pools and storage limits.
- Use caching or query optimizations if supported by your version/backend, after measuring hit ratios and real impact.
- Rate-limit concurrent requests at gateways or reverse proxies if certain clients issue excessive parallel queries.

Adding Query replicas will not always speed up an individual query if storage is the bottleneck. More replicas can also increase concurrent connections to storage. Base scaling on backend metrics and connection pool limits.

Retention also requires balance. Shorter retention shrinks datasets and speeds searches over recent data, yet can hinder delayed incident investigations. Agree on retention windows with operational and compliance stakeholders before changing them.

## 11. Investigation Workflow from Symptom to Cause

Follow this sequence to avoid modifying multiple layers at once.

### Step 1: Record the Scope

Record timestamps, services, operations, affected users, trace IDs if available, query time ranges, response sizes, and display errors.

### Step 2: Measure the Query API

Call the API with narrow filters, recording HTTP status, total time, and response size. Repeat the same query during low load for comparison.

### Step 3: Compare Query vs. Storage

Inspect Query logs and backend search/read metrics. If storage is slow, investigate indexes, shards/partitions, disk, heap, and backend queues. If storage is fast yet Query is slow, check CPU, memory, concurrency, and serialization.

### Step 4: Analyze a Representative Trace

Record span count, event count, link count, long attributes, and repeated operations. Find parent spans spawning many branches or loops. Omit sensitive payloads from reports.

### Step 5: Separate Server vs. Browser

Compare API response time and payload size against UI render time. If the API is fast while the browser hangs, reduce trace size and open tabs; if the API is slow, focus on Query/storage.

### Step 6: Change One Policy Group

Prioritize fixing instrumentation and route naming, then SDK limits, then Collector processors, and finally Query/storage tuning. Record before/after configs to allow rollback.

### Step 7: Verify

Send a test trace, confirm essential spans remain, Query returns accurate data, and the UI stays responsive. Compare CPU, memory, storage latency, response size, and dropped spans.

## 12. Quick Diagnostic Table

| Phenomenon | Possible cause | Check and resolution |
|---|---|---|
| Searching traces by service takes seconds | Overly wide time range or huge indexes | Limit lookback, add operation, and check storage search latency |
| Service/operation list loads slowly | Many dynamic values or costly backend aggregations | Standardize resource/service/operation naming and review retention/indexes |
| API slow before UI even renders | Query service or storage slow | Measure API timing, Query CPU/memory, storage latency, and queues |
| API fast yet UI freezes | Large response or trace with too many spans | Inspect response size, span count, events, and long attributes |
| Opening one trace spikes browser RAM | Heavy fan-out, loops, or huge payloads | Analyze span tree, trim instrumentation and attributes |
| Trace has thousands of identical spans | Spans created inside loops or repeated retries | Reduce granular spans, aggregate stats, or cap fan-out |
| Query Pod `OOMKilled` | Large responses, high concurrency, or low memory limit | Identify query patterns, shrink responses/concurrency, measure memory before raising limits |
| Query timeouts during high storage load | Saturated backend queues, shards/partitions, or disk | Inspect backend health, search queues, and maintenance jobs |
| Collector queues and dropped spans rise | Slow storage or oversized payloads | Trim payloads, check exporter retries, queues, and backend latency |
| UI shows trace missing spans | Sampling, propagation, or pipeline loss | Inspect trace ID, parent/child links, exporter errors, and tail-sampling routing |
| Tokens still visible after truncation | Truncated values instead of deleting sensitive fields | Use `delete` at source/Collector and rotate exposed credentials |
| Scaling Query replicas yields no gain | Storage or network is the bottleneck | Measure storage latency, connection pools, and network before scaling more |

## 13. Monitoring and Alerting

To detect issues early, watch these metric groups:

| Group | Signals to observe | Indicators requiring investigation |
|---|---|---|
| Query | Request rate, error rate, latency percentiles, response size | Rising p95/p99, timeouts, or unusually large responses |
| Collector | Accepted/refused spans, exporter failures, send queue, dropped spans | Sustained queue growth, export retries, or rising drops |
| Resources | CPU, memory, throttling, `OOMKilled`, restart count | Pods hitting limits or climbing restarts |
| Storage | Read/write latency, rejected requests, queues, disk, heap, shard health | Rising search latency or backend rejections |
| Trace data | Spans/trace, event/link counts, operation counts, payload size | One service producing huge traces or surging operation names |
| Browser | Response size, UI render time, tab RAM/CPU | UI hangs when opening a specific trace |

Never label metrics with trace ID, span ID, request ID, or high-cardinality dynamic values. To monitor oversized traces, use histograms/counts or controlled diagnostic logs/events grouped by service and stable operation type.

Set thresholds against your system's baseline and SLOs. For example, alert when p95 Query latency climbs steadily over baseline, exporter errors exceed approved thresholds, or dropped spans occur during an observation window. Avoid universal numbers across clusters since traffic, backends, and retention differ.

## 14. Checklist for Slow Queries and Oversized Traces

- [ ] Determined whether the issue lies in Query API, storage, or browser.
- [ ] Queries specify sufficiently narrow service, operation, and time range.
- [ ] Response time and response size have been measured.
- [ ] Query Pods are not suffering CPU throttling, `OOMKilled`, or abnormal restarts.
- [ ] Storage search/read latency, queues, disk, and index health were inspected.
- [ ] Representative trace analyzed for span, event, link counts, and attribute sizes.
- [ ] Operation names contain no IDs or dynamic values.
- [ ] Instrumentation does not generate redundant spans in loops/fan-out.
- [ ] SDK caps attribute, event, link counts, and value lengths appropriately.
- [ ] Collector deletes unneeded fields and truncates values per policy.
- [ ] Sampling and routing do not drop spans unexpectedly.
- [ ] UI tested with a small trace before opening large traces.
- [ ] Verified optimized traces still retain information needed for investigations.
- [ ] Dashboards/alerts monitor Query latency, exporter errors, dropped spans, and resources.

## References

- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — Query, storage, and pipeline configuration in Jaeger v2.
- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/apis/) — Query API and querying traces.
- [Jaeger - Storage](https://www.jaegertracing.io/docs/2.23/deployment/storage/) — storage backends and operational factors.
- [OpenTelemetry - General SDK Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/general/) — limiting attributes, events, and links in the SDK.
- [OpenTelemetry - Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/) — conventions for stable attributes and operation names.
- [OpenTelemetry Collector - Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor) — deleting and modifying span attributes.
- [OpenTelemetry Collector - Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor) — transforming attributes with OTTL.
- [Kubernetes - Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, and CPU/memory management.
