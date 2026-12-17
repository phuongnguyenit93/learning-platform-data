# Incomplete Traces, Orphan Spans, and Late-Arriving Data

A trace in Jaeger is assembled from spans created by multiple components and sent to the backend. In distributed systems, spans can traverse multiple processes, networks, queues, collectors, and independent storage layers. Therefore, opening a trace and seeing only part of the operations does not necessarily mean the application skipped the remaining operations. Spans might not have been created, context might not have been propagated, sampling or processors might have dropped data, exporters might not have finished sending, or storage might not yet have received and indexed them.

Jaeger v2 ingests and processes traces on top of the OpenTelemetry Collector. Receivers, processors, and exporters form a pipeline; the Jaeger Storage Extension writes spans to the backend, while the Jaeger Query Extension reads data to serve the API and Jaeger UI. Understanding missing traces, orphan spans, and late-arriving data therefore requires looking end-to-end from the OpenTelemetry SDK to storage and query, rather than checking only the UI.

This article focuses on three related yet distinct phenomena:

- **Incomplete trace**: a queried trace contains only a subset of the spans operators expect.
- **Orphan span**: a child span references a parent span absent from the queried span set.
- **Late-arriving data**: spans are recorded or become queryable after the operation actually occurred or after operators already queried the trace.

All three phenomena can appear at the same time. A late-arriving child or parent span can temporarily look like an orphan span; if the parent never arrives, the trace remains incomplete.

## Recognizing Incomplete Traces and Orphan Spans

A trace typically starts with a root span. Spans created by subsequent calls can carry the same trace ID and a parent span ID pointing to the operation that called them. In a simple flow, the structure typically looks like:

~~~text
Trace ID: T
root: api-gateway
  |
  +-- order-service
        |
        +-- inventory-service
        |
        +-- payment-service
~~~

If **payment-service** appears while **order-service** is absent from the results, the payment span may be an orphan span: its parent span ID points to a span missing from the current dataset. If the root span is absent, remaining spans may render as one or more disconnected groups.

Not every span without a parent is an orphan. A valid root span has an empty parent span ID by design. Distinguish:

| Observed State | Meaning |
| --- | --- |
| Root span without parent | Valid starting point of a trace or a new trace started at a trust boundary. |
| Child span with parent ID whose parent is not found | Orphan span in the viewed dataset; the parent may be lost, filtered, still in transit, or outside query results. |
| Multiple groups of spans sharing a trace ID | The trace may be missing connecting spans, or the workflow intentionally uses span links and asynchronous relationships. |
| No spans from a service | The SDK may not create spans, sampler may drop traces, propagation may create another trace ID, or data has not reached the backend. |
| Trace exists but misses certain branches | Part of the services or pipelines delivered data, while another branch failed, was sampled/filtered out, or arrived late. |

An orphan span describes the state of observed data, not a verdict that the span itself is wrong. Its parent may be sitting in a collector queue, waiting in a Kafka consumer, not yet flushed from the SDK, or dropped by policy. If the same trace ID has multiple spans without parents, treat it as a fragmented structure to investigate: context may have broken, the root span may not have been sent, or independent flows may have accidentally reused a trace ID.

### Trace ID, Span ID, and Parent Span ID

Each span has a trace ID identifying the shared trace, a span ID identifying the span itself, and a parent span ID representing the parent-child relationship. An identical trace ID alone does not prove parent-child integrity: the parent ID must point to the actual parent span. If a service creates a new trace by failing to extract incoming context, that service's data can appear under a different trace ID.

For HTTP, W3C Trace Context typically propagates context using the **traceparent** header. For example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

This value contains version, trace ID, parent span ID, and trace flags. The receiving service must extract context from the header and create new spans within that context. If middleware, ingress, proxies, or application code strip headers, rewrite headers improperly, or start a new root span, the relationship chain can break. **tracestate** can carry additional vendor info; it does not replace trace ID and parent span ID.

With message brokers, trace context must be injected into message metadata when the producer publishes and extracted at the consumer. If a worker processes a message without extracting context, it can start an independent trace. When a consumer aggregates multiple messages from multiple traces, one span cannot have multiple parent span IDs; use span links to connect the processing span to source message contexts.

## Why Traces Are Missing Spans

Categorize causes by data pipeline stage. This distinguishes spans that were never created from spans intentionally dropped, lost in transit, or merely not yet visible at query time.

### Instrumentation and SDK Lifecycle

Applications may fail to create spans because a library is uninstrumented, middleware did not run, a code branch is not wrapped in a span, or the SDK was not initialized properly. Common issues include:

- Instrumenting only inbound HTTP while omitting outbound HTTP/RPC, database queries, or message consumers.
- Creating spans manually without setting the right parent context or forgetting to end spans.
- Using an SDK sampler that suppresses recording; spans dropped by head sampling will not appear in the collector.
- Process exiting before **BatchSpanProcessor** flushes its queue; application fails to call shutdown/flush in time.
- Misconfigured exporter endpoint, protocol, TLS, authentication, or timeouts.

If a service produces no spans at all, inspect the SDK and sampling in that service first. If the service produces spans whose parent is missing, inspect both context propagation and the parent's data path.

### Broken Context Propagation

Broken propagation is a common cause of split traces or orphan spans. Check boundaries between:

- Ingress, API gateways, and service meshes.
- HTTP client/server or RPC interceptors.
- Producers, brokers, consumers, and workers.
- Schedulers, background jobs, and periodic processes.
- Languages or frameworks using different propagation libraries.

At each boundary, verify trace ID and parent span ID before sending, confirm metadata actually traverses the transport, and verify context extraction on the receiving end. In polyglot systems, check which propagator each SDK uses; one side using W3C Trace Context while the other reads only a different format breaks the trace.

Do not construct **traceparent** headers manually from random trace IDs. Use OpenTelemetry's inject/extract APIs to keep trace ID, span ID, and flags consistent. Baggage carries supplementary context data; do not use baggage in place of trace context.

### Sampling and Filtering Processors

Head-based sampling decides whether to keep a trace right at the start. When the SDK rejects a trace, subsequent spans are typically not exported to the collector. Consequently, tail sampling in the collector cannot recover a trace already dropped by an upstream head sampler.

Tail-based sampling waits for spans to arrive over a configured window before deciding whether to retain or drop a trace. If a span arrives after the processor has already made its decision, it may not be processed together with the original trace. In distributed deployments, route spans sharing the same trace ID to the same tail-sampling instance or a processing group with consistent state. Randomly spraying spans across multiple collectors causes each collector to see only part of a trace and make wrong decisions.

**filter** processors or custom span-dropping processors can also leave traces incomplete if match conditions apply to only some spans. Review pipeline order, match rules, and collector logs and telemetry metrics. Filtering by service name or attribute can drop one branch while keeping others; standard attributes processors only edit attributes and do not drop spans by themselves.

### Transport and Collector Failures

Spans can be lost between the SDK and Jaeger due to DNS, network policies, service endpoints, TLS, authentication, timeouts, or collector overload. Signals to check include:

- Application logs reporting OTLP export errors, timeouts, or retries.
- Collector refusing requests due to memory limits, invalid payloads, or receiver errors.
- Full exporter queues, rising retries, or exporter unable to connect to storage.
- Pods restarting or hitting OOM before in-memory queues drain.
- Kafka consumer lag, improper partition assignment, or consumers repeatedly failing storage writes.

**memory_limiter** can reject data when the collector nears memory exhaustion. It is a process protection mechanism; it does not persist rejected spans. In-memory exporter queues can also lose buffered contents on process restarts. If restart durability is required, design persistent queues and appropriate retry mechanisms, and verify acknowledgment behavior of each component.

### Storage and Querying

Spans that reach the Jaeger collector can still fail to appear in results if exporter storage writes fail, the backend hits limits, indexes have not refreshed, or the query extension reads from a different backend. Also check:

- Whether collector and query extension reference the same storage configuration.
- Whether the backend has disk capacity, healthy shards/indexes, and is not rejecting writes.
- Whether retention or deletion operations removed spans before querying.
- Whether search time range, service, operation, and tag filters exclude the trace from results.
- With distributed storage, whether index refresh intervals or query lag delay visibility of new data.

Jaeger queries the spans currently present in storage. The backend cannot synthesize spans that were never written. When verifying a specific trace, look it up by trace ID and widen the time range to rule out search filter mismatches.

## Late-Arriving Data: Event Time vs. Arrival Time

To diagnose late-arriving data, separate two concepts:

- **Event time**: span start and end timestamps according to the clock of the process creating the span.
- **Ingest/arrival time**: when the collector or storage receives the span.

A span can describe an operation that occurred at 10:00:00 yet only be received by storage at 10:00:08 due to SDK batching, network retries, queues, Kafka lag, or slow backend writes. The span's start/end times still reflect event time; transport delay does not automatically turn into span execution duration.

Example:

~~~text
10:00:00.000  payment-service performs charge operation
10:00:00.180  span ends in application
10:00:00.200  SDK enqueues span into batch queue
10:00:05.000  exporter retries after connection error
10:00:08.000  Jaeger collector receives span
10:00:09.000  storage/query can query the span
~~~

If an operator queries the trace at 10:00:03, the payment span does not appear yet. Querying again after the pipeline finishes processing reveals the span. That does not mean the payment operation ran for eight extra seconds; it means telemetry arrived at the backend later than when the operation occurred.

### Sources of Latency

1. **SDK batching**: **BatchSpanProcessor** waits until a batch fills or the export interval elapses before sending. Large batch delays increase display latency.
2. **SDK/exporter retries**: network errors, timeouts, busy servers, or transient responses cause exporters to retry after a backoff delay.
3. **Collector queues**: the collector ingests faster than the exporter can write; growing queues make spans wait longer.
4. **Kafka**: consumer lag, rebalances, hot partitions, or slow storage leave spans waiting in topics.
5. **Storage/indexing**: the backend accepts data, yet indexes or query engines are not immediately ready to return results.
6. **Tail sampling**: the processor buffers spans in memory until **decision_wait** expires or criteria trigger; spans are therefore exported later.
7. **Asynchronous tasks**: workers may start or finish long after the original request. This is real business execution latency, distinct from telemetry transport delay.

### Distinguishing Late-Arriving Data from Clock Skew

Late arrival is a gap between event time and arrival time. Clock skew is clock drift between machines creating spans. Both issues can occur simultaneously yet require different fixes.

If a worker sends a span several seconds later while its timestamps accurately reflect when it executed, that is late arrival. If the worker's clock runs ahead of the gateway, a child span can have a start timestamp earlier than its parent span even though it actually ran afterward. Display ordering and related duration calculations then become confusing. Synchronize node/container clocks with NTP or the infrastructure time-sync service, and compare timestamps against logs with reliable timestamps. Display-time clock skew adjustments do not replace proper clock synchronization.

### Impact of Search Time Range

The Jaeger UI lets you search traces by time range, service, operation, and other criteria. If a span arrives late while its event timestamp falls outside a narrow search window, queries with tight ranges may fail to return the expected trace. During investigation, widen the time range and try looking up directly by trace ID if known. Check backend retention and indexing if the trace still does not appear after the pipeline finishes processing.

## How Jaeger v2 Sees and Processes Data

Jaeger v2 uses the OpenTelemetry Collector to ingest and run pipelines. A typical path looks like:

~~~mermaid
flowchart LR
    A["OpenTelemetry SDK"] --> B["OTLP receiver"]
    B --> C["Processors: memory limit, filter, tail sampling, batch"]
    C --> D["Jaeger storage exporter"]
    D --> E[("Jaeger trace storage")]
    E --> F["Jaeger Query Extension"]
    F --> G["Jaeger UI / API"]
    C -. "Optional intermediate pipeline" .-> H[("Kafka")]
    H --> I["Ingester"]
    I --> E
~~~

Each stage can produce a different type of missing data:

| Stage | Risk | Evidence to Collect |
| --- | --- | --- |
| SDK | Spans not created, sampler drops trace, batch not flushed | Instrumentation config, sampler, exporter errors, shutdown/flush |
| OTLP receiver | Wrong endpoint/protocol, network error, or receiver refusal | App logs, collector logs, OTLP responses, and receiver metrics |
| Processors | Filter drops spans, tail sampling decides before span arrives | Processor config, pipeline order, logs, and drop/sampling metrics |
| Exporter/queue | Queue full, retries, exporter error, or queue lost on restart | Queue utilization, retries, send failures, exporter logs |
| Kafka/ingester | Consumer lag, write errors, rebalances, or poison-pill handling | Consumer lag, offsets, consumer logs, partition status |
| Storage/query | Write errors, index delay, retention, or query hitting wrong backend | Storage logs, disk space, index health, query config, and time range |

In Jaeger, the Query Extension reads spans stored in the backend. A trace is assembled from spans sharing a trace ID; querying is not a confirmation protocol that every service has finished sending. Therefore, a query result can simply be a snapshot of data present at that moment. If spans arrive later, re-query to see whether missing data has been populated.

The Jaeger UI renders parent-child relationships using trace ID and span ID. If a parent span is absent from results, child spans may look like disconnected branches. Jaeger cannot reconstruct the contents or duration of a missing parent. When a trace includes span links, check the span's links/context section to understand asynchronous relationships instead of expecting every relationship to form one parent-child tree.

## Workflow for Investigating Missing or Late Traces

Start from a specific trace ID so checks at each stage can be correlated.

### Step 1: Identify Which Spans Are Expected

Map out the business flow and list expected spans: root request, service calls, databases, producers, consumers, and workers. Note expected service names, operations, trace IDs, and parent span IDs. Determine whether the missing span is the root, an intermediate parent, or an independent branch.

Do not conclude a trace was lost merely because a service does not appear in the dependency graph. That service might be uninstrumented, not involved in that request, or sampled/filtered out.

### Step 2: Check Context at Service Boundaries

Inspect **traceparent** on incoming and outgoing requests of gateways and services. For messages, check metadata written when publishing and read when consuming. Compare trace ID and span ID on both sides:

- Unexpected trace ID changes usually suggest context was not extracted or a new root trace was started.
- Identical trace IDs where parent span ID does not point to the expected span can suggest stale context, overwritten context, or an unsent parent span.
- Correct trace ID and parent span ID while the parent span is not yet visible in Jaeger can indicate late-arriving data or loss in pipeline/storage.

### Step 3: Check SDK and Sampling

Confirm instrumentation actually creates spans and sets **service.name** accurately. Inspect SDK samplers, remote sampling if used, and the tail-sampling processor in the collector. When using tail sampling, check **decision_wait**, in-memory trace limits, new span rates, and trace-ID routing.

In test environments, you can carefully raise sampling rates or use a debug exporter to confirm spans are created and sent by the SDK. Do not alter production sampling broadly just to inspect one trace.

### Step 4: Check Collector and Transport

Compare application and collector logs around the time the span was created. Check DNS, endpoint, port, TLS, authentication, network policies, and OTLP responses. Review internal collector metrics for accepted, refused, or dropped data, growing queues, or exporter retries. Exact metric names can differ across collector versions and components; use telemetry enabled in your actual deployment.

If the collector receives traces yet the exporter errors, focus on queues, storage health, and write permissions. When using Kafka, check consumer lag, offsets, partition errors, and ingester progress.

### Step 5: Re-Query and Verify Storage

Search directly by trace ID if available. Widen the time range, remove tag filters, and confirm the query extension reads from the same storage the exporter writes to. Check backend logs, index health, retention, and refresh delays. Re-run the query after queues/consumers finish draining to tell whether spans simply arrived late or were lost.

### Step 6: Evaluate Completeness

Once the pipeline stabilizes, compare present spans against the expected business flow. Check root span, parent span IDs, span links, start/end timestamps, and service names. If spans are still missing, identify the last stage with evidence the span existed and the first stage where it is no longer seen. That boundary narrows down the root cause to address.

## Example: Worker Creates an Orphan Span After Processing a Message

Suppose **order-service** creates an order and sends an **order.created** message to Kafka. **notification-worker** consumes the message and sends an email. The producer creates a **publish order.created** span with trace ID **T**, then injects context into message metadata. The consumer must extract that metadata and create its processing span in the corresponding context.

~~~text
Correct case:
Trace T
  order-service: create-order
    |
    +-- kafka: publish order.created
          |
          +-- notification-worker: process order.created
                |
                +-- email-provider: send

Broken propagation case:
Trace T                         Trace U
  order-service                   notification-worker
    |                               |
    +-- kafka: publish              +-- process order.created
                                      |
                                      +-- email-provider: send
~~~

In the second case, the worker fails to extract context and starts trace U. Operators looking up trace T will not see the email-sending activity. Fix producer/consumer instrumentation to inject/extract W3C context in message metadata. If the worker batches multiple messages from different traces, the processing span can create a trace per business policy and link source messages using span links.

Another situation is when the worker extracts context properly and creates a child span, yet the producer span has not appeared because the SDK has not flushed or the collector is retrying. In that case, the worker span may temporarily show as an orphan. Once the producer span is written, re-querying the trace can reveal the complete relationship.

## Reducing Span Loss Risk and Handling Late Data

- Instrument key boundaries: inbound/outbound requests, databases, producers, consumers, and background workers.
- Use OpenTelemetry inject/extract context APIs instead of hand-assembling headers or message metadata.
- Standardize **service.name** and operation names for easy searching, without using high-cardinality values such as user IDs or full URLs as common labels.
- Size SDK batch processors and exporters to match load; invoke flush/shutdown during graceful process termination.
- Monitor collector queues, memory limiters, retries, exporter failures, and ingest/write rates to spot bottlenecks before queues fill.
- Choose retry/backoff, queue, and storage durability according to acceptable data loss limits. In-memory queues do not protect data across restarts; persistent queues must be configured and operated properly.
- With Kafka, monitor consumer lag, offsets, and write errors; ensure ingesters resume cleanly after restarts and do not silently discard failing records.
- When using tail sampling, allocate enough memory and **decision_wait** for actual span arrival delays; route matching trace IDs to the same decision point.
- Synchronize clocks across nodes and containers; distinguish business execution latency from telemetry transport latency.
- Choose wider time ranges when investigating late-arriving traces; keep retention long enough to re-query after incidents.
- Protect traces from carrying unnecessary tokens, passwords, payloads, or personal data; sensitive data increases risk when storing and sharing traces.

No single configuration guarantees traces are always complete. The practical goal is creating spans accurately, propagating context consistently, knowing where data is dropped, detecting queue and storage bottlenecks, and having sufficient logs and metrics to pinpoint at which stage a span stopped.

## Operational Checklist

| Question | Result to Confirm |
| --- | --- |
| Does the SDK create and end spans? | Valid spans exist with trace ID, span ID, and timestamps. |
| Does context cross every boundary? | Trace ID and parent context are injected/extracted accurately. |
| Do sampling/filters intentionally drop spans? | Policies and drop/sampling metrics account for missing parts. |
| Does the collector accept and export successfully? | No receiver refusals, full queues, or unhandled exporter errors. |
| Are Kafka/ingesters keeping up? | Consumer lag and write errors remain within controlled bounds. |
| Does storage persist and query read the right backend? | No write errors, retention still active, and query returns data after ingest. |
| Do timestamps reflect true event order? | Clocks are synchronized and time range covers span times. |
| Is the trace complete per the business flow? | Root, parent-child, and span links match instrumentation design. |

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [W3C – Trace Context](https://www.w3.org/TR/trace-context/)
