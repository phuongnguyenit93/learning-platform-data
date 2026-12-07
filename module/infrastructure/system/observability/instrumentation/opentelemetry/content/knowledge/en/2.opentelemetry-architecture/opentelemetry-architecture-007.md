# Storage and Analysis Systems (Backends) in the Overall Architecture

## Learning Objectives

After this lesson, learners will be able to:

- Explain the role of the backend in the telemetry lifecycle and distinguish the backend from the OpenTelemetry SDK, exporter, and Collector.
- Describe how traces, metrics, and logs are ingested, stored, indexed, queried, and visualized.
- Analyze architectural options for deploying centralized, distributed, and hybrid backends.
- Evaluate factors affecting scalability, query latency, data durability, security, and cost.
- Design a data flow from Java/Spring Boot applications through the Collector to backends to support cross-service incident investigation.

## 1. Where Does the Backend Sit in the OpenTelemetry Architecture?

An application emitting telemetry is not enough for operators to search and analyze data. Telemetry must be ingested, processed, stored, and exposed via query interfaces or dashboards. Systems handling these responsibilities are commonly referred to as observability backends or telemetry backends.

A backend can be a unified platform handling multiple signal types, or a collection of specialized systems: one system storing traces, one storing metrics, and one managing logs. Regardless of organization, the backend sits on the data reception and analysis side of the overall architecture.

Components to distinguish:

- **Application and instrumentation:** application code, instrumentation libraries, or the Java agent generating spans, metrics, and logs. In Java/Spring Boot applications, instrumentation can automatically track HTTP servers, HTTP clients, and supported libraries; business code can add spans as needed.
- **OpenTelemetry API and SDK:** the API provides interfaces for creating telemetry; the SDK manages context, processes data, samples, and exports per configuration.
- **Exporter:** transfers signals from the SDK or Collector to a receiving destination. OTLP is the common protocol for transporting telemetry.
- **OpenTelemetry Collector:** ingests, processes, and routes telemetry. The Collector can run near applications or at a shared gateway tier.
- **Backend:** receives exported data, stores, indexes, executes queries, and provides results to analysis tools.
- **Analysis and alerting interfaces:** dashboards, trace explorers, log search, metric queries, and alerting systems enabling humans or automated workflows to consume data.

The Collector is not a storage backend. The Collector can receive data from multiple applications, apply batching, filtering, sampling, or attribute transformations, and export onward. The backend is responsible for retaining data long enough and providing appropriate query capabilities. Separating these two roles allows changing backends with minimal edits to individual applications, while allowing a telemetry stream to be routed to multiple destinations when needed.

## 2. Data Flow from Application to Analysis

A common architecture for Java/Spring Boot systems can be described as follows:

~~~text
Java / Spring Boot services
  |  OpenTelemetry API, SDK, auto/manual instrumentation
  |  OTLP
  v
Collector agent (near application or node)
  |  batch, memory limit, filter, sampling
  v
Collector gateway (centralized, routing)
  |-------------------- traces --------------------> Trace backend
  |-------------------- metrics -------------------> Metrics backend
  |-------------------- logs ----------------------> Logs backend
                                                       |
                                                       v
                                          Query / dashboards / alerts
~~~

Not every system needs both agents and gateways. In small environments, applications can send directly to a Collector gateway. In large environments, node-level Collector agents ingest telemetry close to the source; gateways can centralize policy enforcement, authentication, routing, and export. Choose the model based on traffic volume, network constraints, isolation requirements, and operational capacity.

Data flow typically follows these steps:

1. The application instruments operations and produces telemetry with matching resources, attributes, and context.
2. The SDK applies configurations such as samplers, batch span processors, or metric readers, then sends data via exporters.
3. The Collector receives data through receivers, processes it with processors, and forwards it to configured exporters.
4. The backend receives data, authenticates senders, validates formats, and writes to the corresponding storage tier.
5. The query engine reads data by time, service, attributes, or trace ID.
6. Dashboards and analysis tools combine results to detect anomalies, investigate requests, or evaluate service level objectives.

OTLP defines how telemetry is encoded and transmitted; it does not dictate which physical structure backends use to store data, which query language they expose, or how they render visualizations. A backend may ingest OTLP directly, or receive data from the Collector via a dedicated exporter and protocol. Therefore, verify compatibility across Collector versions, exporter types, and deployed backends.

## 3. Backends for Each Signal Type

Traces, metrics, and logs have distinct data characteristics. Consequently, storage, indexing, and querying also differ, even when a platform offers a unified UI.

### 3.1. Trace Backend

A trace backend stores spans belonging to traces to reconstruct the journey of a request. A span typically contains:

- Trace ID and Span ID to identify the trace and span.
- Parent Span ID to represent parent-child relationships.
- Operation name, start time, duration, and status.
- Resource attributes to identify service, version, instance, and environment.
- Span attributes, events, and links to add context.

The backend uses these fields to build span trees, sort chronologically, and visualize relationships across services. Operators commonly search traces by service, operation name, time range, error status, duration, or an indexed attribute.

Key design considerations:

- **Storage by trace and time:** spans of the same trace must be retrievable to reconstruct the journey. Backends may partition by time or other partition keys to balance writes and reads.
- **Selective indexing:** indexing every attribute can sharply increase storage footprint and cost. Frequently searched attributes—such as service name, operation, status, or environment—are generally more valuable than individual identifiers.
- **Lookup by Trace ID:** when a user obtains a trace ID from a log or event, the backend should support retrieving the full trace by ID with acceptable latency.
- **Sampling and missing data:** the backend can only display spans that were successfully sent and stored. If head sampling drops a trace early or part of the spans are lost in transit, the displayed trace may be incomplete.

A trace backend helps answer "where did this request go and which step was abnormal?". It does not replace aggregated metrics for tracking trends across total traffic.

### 3.2. Metrics Backend

A metrics backend stores numeric measurements over time. A time series is typically identified by a metric name and a set of attributes (labels or dimensions), paired with data points containing timestamps and values.

Examples of measurements:

- HTTP request counts by service, route, and status code.
- Request processing duration as a histogram.
- Open connection counts per instance.
- Memory usage or queue depth over time.

Metrics backends are typically optimized for continuous writes and aggregated queries over time ranges. Common capabilities include:

- Computing counter increase rates and aggregating over time windows.
- Aggregating by service, route, deployment region, or status code.
- Calculating percentiles from histograms or corresponding distribution data.
- Downsampling or rollup to retain long-term trends at lower granularity.
- Evaluating alerting expressions and powering dashboards.

Cardinality is a particularly critical factor. Every combination of attribute values can form a distinct time series. If HTTP metrics attach user IDs, order IDs, or URLs containing identifiers, the number of time series can grow rapidly. This increases memory consumption, index size, storage space, and query latency. Use normalized routes and dimensions with controlled value sets; use traces or logs when needing to look up a specific request or entity.

For histograms, understand how the backend represents and aggregates distribution data. Not every percentile calculation can be accurately merged from pre-computed percentiles. Retain raw histogram data or suitable distribution structures so aggregated queries remain meaningful.

### 3.3. Logs Backend

A logs backend stores event records, typically including timestamp, severity, body, and attributes. Logs can be unstructured text or structured data like JSON. Structured logs enable backends to index by field and filter using explicit conditions.

An illustrative log record:

~~~json
{
  "timestamp": "2026-12-05T07:30:12.481Z",
  "severity": "ERROR",
  "service.name": "order-service",
  "service.version": "2.3.1",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "body": "Inventory reservation timed out",
  "attributes": {
    "dependency.name": "inventory-service",
    "error.type": "TimeoutException"
  }
}
~~~

A logs backend typically needs to support:

- Searching by time range, severity, service, and structured fields.
- Content search when looking up messages or stack traces.
- Filtering by trace ID or span ID to open the corresponding trace.
- Managing indexes, partitioning, compression, and retention periods.

Not every log requires full-text indexing. Overly broad indexing increases write and storage costs. Some systems index only key fields while storing remaining content on cheaper storage tiers. Balance search speed, analytical capability, and cost.

Logs can contain sensitive information accidentally written by applications. Filtering should occur as close to the source as possible, alongside control layers at the Collector or backend to minimize the risk of storing unauthorized information.

### 3.4. Unified Platforms vs. Specialized Backends

A unified observability platform can provide a single interface to explore traces, metrics, and logs. Under the hood, however, data may still reside in different storage engines or tiers. An organization may also use specialized backends per signal to optimize cost, performance, or operational requirements.

| Criterion | Unified Platform | Specialized Backends |
|---|---|---|
| Query experience | Can correlate signals within a single interface | May require integration across multiple interfaces |
| Storage optimization | Optimized according to the platform's design | Select an engine tailored to each data type |
| Operations | Fewer systems to manage directly | Must manage multiple components and data flows |
| Replaceability | May couple to platform APIs and data models | Easier to swap one component if data contracts are clear |
| Cost | Depends on service tier and ingest volume | Can optimize individually but increases operational overhead |

No single model fits every organization. Base the decision on throughput, team skills, query requirements, data policies, integration capability, and total cost of ownership.

## 4. Correlating Traces, Metrics, and Logs in the Backend

The greatest value of observability architecture emerges when operators pivot from one signal to another without losing context.

### 4.1. Correlating Logs with Traces

When an application logs while processing an active span, the log can carry the trace ID and span ID. The log backend allows opening the corresponding trace from a record; the trace backend can also display related logs if both systems are configured to integrate.

For reliable correlation:

- Trace ID and Span ID must come from the active context, never randomly generated per log line.
- Identifier fields must use consistent formatting across applications, the Collector, and backends.
- Timestamps must be accurate enough to align logs within the span's time window.
- Access permissions and retention periods across backends must be aligned so correlation does not expose data outside authorized scopes.

### 4.2. Correlating Metrics with Traces

Aggregated metrics can detect a time window or route experiencing elevated latency. To move from an anomaly to a concrete example, systems can use exemplars. An exemplar is a reference attached to a measurement—typically carrying a trace ID—allowing operators to open a representative trace from a metric chart.

Exemplars do not replace trace sampling and do not guarantee every measurement has a corresponding trace. They create a useful link between an aggregated measurement and a collected detailed example.

### 4.3. Sharing Resource Context

Resource attributes such as `service.name`, `service.version`, and `deployment.environment.name` group data from multiple signals under the same service, version, and environment. If each signal uses a different service name or environment spelling, pivoting from dashboards to traces or logs easily breaks or misaligns.

Therefore, define resource conventions early, verify values generated by the Java agent and manual instrumentation, and normalize in the Collector when justified. Avoid arbitrarily renaming attributes across multiple layers, which makes tracing data provenance difficult.

## 5. Storage Organization, Indexing, and Retention

Backends must satisfy two competing demands: ingesting continuous data at high speed and serving interactive queries. Good storage design balances both the write path and the read path.

### 5.1. Storage Tiers

An architecture may divide data into tiers:

- **Hot storage:** recent data, queried frequently, prioritizing write and read speed.
- **Warm storage:** older data, still needed for investigation, accepting slower queries or fewer indexes.
- **Cold storage:** long-term retention for auditing, historical analysis, or compliance; lower cost but slower retrieval.

All three tiers are not mandatory. Retention policies should differ by signal type and usage goal. Detailed traces may only require short retention; aggregated metrics can remain useful long-term; logs may be governed by specific business or legal policies.

### 5.2. Retention and Lifecycle

Retention is how long data remains in the system before expiring or transitioning tiers. When designing retention, determine:

- How far back do operations teams need to investigate incidents?
- Are there audit or compliance mandates dictating retention duration?
- Which data can be aggregated or compressed after a period?
- Which data must be deleted early because it contains sensitive information or is no longer needed?
- How do storage and query costs scale with retention duration?

Data deletion should follow a controlled lifecycle, covering replicas, indexes, and secondary storage. Setting retention only in the query UI without enforcing it on the underlying storage tier can leave data persisting longer than intended.

### 5.3. Partitioning and Indexing

Partitioning splits data into segments to scale writes, reads, and deletions by time or partition key. Indexes speed up lookups on key fields but consume resources during writes and storage.

Key principles:

- Choose partition keys aligned with common query patterns and data distribution.
- Avoid creating hot partitions caused by concentrated traffic.
- Only index fields with genuine search value.
- Monitor index sizes, query latency, and inefficient query ratios.
- Evaluate the impact of high-cardinality attributes before enabling broad indexing.

For traces, queries by Trace ID and service/time fields are typically vital. For metrics, queries by metric name, attributes, and time windows dominate. For logs, queries by time, severity, service, and structured fields are frequently used.

## 6. Backend Scalability and Reliability

As service counts and traffic grow, backends must handle concurrent increases in ingest rate, storage volume, queries, and active users. An architecture optimized solely for writes can make dashboards sluggish; one optimized solely for queries can choke ingestion.

### 6.1. Ingest and Backpressure

Backends can slow down or become temporarily unavailable due to overload, maintenance, or network failures. When that happens, the Collector and SDK need appropriate retry, timeout, queue, and memory limit policies.

Common mechanisms:

- Batching to reduce send calls and improve transmission efficiency.
- Retries with backoff to handle transient errors without creating aggressive retry storms.
- Queues in the Collector to absorb brief fluctuations between send and receive rates.
- Persistent queues if needed to preserve data across certain Collector restarts when storage configuration permits.
- Memory and queue limits to protect processes when the backend does not recover in time.

Queues do not have infinite capacity. If ingest rate consistently exceeds backend processing speed, queues will fill up and data may be dropped. Monitor queue depth, retry counts, export errors, wait times, and resource utilization.

### 6.2. Horizontal Scaling

Backends commonly scale by adding nodes to ingestion, storage, or query tiers. However, adding nodes does not automatically make a system faster. Understand whether bottlenecks lie in networking, CPU, I/O, indexing, partitioning, or querying.

When scaling, consider:

- Load balancing across Collector gateways and ingest endpoints.
- Routing spans of the same trace to the right processor, especially when using tail sampling.
- Data partitioning and shard or partition distribution.
- Independent scaling of the query tier so dashboards do not compete for resources with ingestion.
- Recovery when a node or availability zone fails.

Tail sampling requires spans of the same trace to converge on the same sampler within the necessary window. If spans are distributed inconsistently, the sampler may decide based on an incomplete trace. Therefore, load balancing configuration for pipelines using tail sampling must account for trace IDs.

### 6.3. Durability and Availability

Backends need replication, failure recovery, and self-monitoring. Distinguish:

- **Durability:** whether acknowledged data survives after a process or node failure.
- **Availability:** whether users can query and send data while a component experiences an outage.
- **Consistency:** the extent to which replicas or queries see newly ingested data.
- **Recovery:** time required and potential data loss during restoration.

No system guarantees every piece of data is saved under all conditions. Understand backend guarantees, Collector queue limits, retry windows, and scenarios that can cause telemetry loss. For incident investigations, accurately noting windows of lost data is equally critical to avoid wrong conclusions.

## 7. Security, Authorization, and Data Governance

Telemetry can reveal system topology, service names, internal routes, errors, and user information. The backend must therefore be protected like any critical data system.

Control layers to consider:

- **Transport encryption:** use TLS between applications, the Collector, and backends whenever data traverses networks requiring protection.
- **Sender authentication:** issue credentials or service identities to components permitted to send telemetry; manage lifecycles and credential rotation.
- **Query authorization:** restrict users by organization, environment, service group, or tenant.
- **Tenant isolation:** ensure one team's data cannot be queried by another when isolation policies require it.
- **Data filtering and masking:** strip tokens, passwords, payment details, and unnecessary personal data prior to storage.
- **Auditing:** record access activities or critical policy changes when governance mandates tracking.
- **Retention and deletion:** enforce retention limits, deletion workflows, and data residency requirements.

Do not rely solely on hiding fields in dashboards to protect data. If sensitive data has already been sent and stored in the backend, users with lower privileges might still retrieve it via APIs or other queries. Minimize sensitive data at the source and re-verify at ingestion layers.

## 8. Querying, Dashboards, and Incident Analysis

The backend provides the data; query tools turn data into answers. Each signal has its own query patterns:

- **Metrics:** select metric, time range, attribute filters, and aggregations. For instance, tracking error rate or p95 latency of the order creation route by service version.
- **Traces:** filter traces by service, operation, status, duration, or attributes; open a trace to see which span consumed time.
- **Logs:** filter by time, severity, service, and message content; then locate the trace ID to jump to the related trace.

Dashboards should focus on operational questions and actionable indicators. A dashboard packed with charts that fails to highlight abnormal thresholds or next investigation steps is difficult to use during an incident.

### 8.1. Combining Backends in a Scenario

Suppose the p95 latency of the `POST /orders` endpoint spikes suddenly after a new version deployment.

1. The metrics dashboard shows latency rising primarily in `order-service` and timeout error rates increasing in the production environment.
2. Operators filter traces by route, error status, and the affected time window. Several traces reveal the span calling `inventory-service.reserve` consumes most of the duration.
3. From that span, operators open logs sharing the same trace ID and find timeout messages when calling the inventory service.
4. Resource attributes indicate error traces are concentrated in the new `order-service` version.
5. Inventory service metrics are cross-checked to determine whether the target service experienced rising latency or overload.
6. The operations team inspects deployment changes and timeout configurations, then monitors metrics, traces, and logs to confirm recovery.

Each step uses the backend suited to the question. Metrics detect scope and trends; traces pinpoint the path and timing of operations; logs supply event details. Resource metadata and trace context enable switching across signals without losing context.

## 9. Configuring the Collector to Export Telemetry to Backends

The following example illustrates a Collector receiving OTLP and exporting all three signal types to a shared OTLP endpoint. Replace the endpoint and TLS settings with the backend's actual configuration:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp:
    endpoint: observability-backend.example.internal:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

This configuration illustrates receiver, processor, exporter, and pipeline structure. Endpoints, certificates, authentication, component names, and configuration fields depend on the Collector version and backend. For backends requiring tokens or mTLS, add authentication settings and manage secrets via the deployment environment's secret mechanism. Never place real credentials directly in configuration files committed to repositories.

In production, additionally configure retries, sending queues, resource limits, Collector monitoring, and data filtering policies. If backends receive each signal separately at different endpoints, configure matching exporters and pipelines. Verify with sample data that the backend actually receives traces, metrics, and logs, rather than only confirming the Collector starts up.

## 10. Evaluating and Selecting a Backend

When choosing or designing a backend, evaluate against realistic usage patterns rather than merely comparing feature checklists.

| Criterion | Questions to Answer |
|---|---|
| OpenTelemetry compatibility | Does it ingest OTLP directly or via a suitable exporter? Does it support resources, attributes, and needed signals? |
| Ingest | Can the system sustain average, peak, and projected growth throughput? Are there payload size or rate limits? |
| Querying | Does it handle common queries by service, time range, trace ID, labels, and log content? |
| Signal correlation | Does it link traces, metrics, and logs via trace IDs, exemplars, or resources? |
| Storage | Does it offer retention, tiering, compression, replication, and deletion as required? |
| Security | Does it provide proper TLS, authentication, authorization, tenant isolation, and auditing? |
| Operations | Can you monitor ingest, queues, query errors, capacity, and node health? |
| Cost | How do ingest, storage, query, indexing, and operational costs scale with load? |
| Portability | Can data be exported or backends swapped without deep lock-in to proprietary formats? |

A meaningful benchmark should use telemetry close to production: representative service and instance counts, multi-span traces, metrics with realistic cardinality, structured logs, and operator queries. Measure ingest throughput, query latency, storage footprint, resource utilization, and recovery behavior when the backend is temporarily unavailable.

## 11. Observing the Backend Itself

The backend is itself a distributed system that must be monitored. If the backend becomes overloaded or drops data, operations teams lose visibility precisely when they need it most. This is why meta-observability is needed: using telemetry to monitor the observability pipeline and platform itself.

Operational metrics to track include:

- Ingest rate per signal and per tenant.
- Counts of refused, dropped, or failed-write records.
- Queue depth, age of queued data, and Collector retry counts.
- Ingest-to-query latency (time from emission until queryable).
- Storage capacity, index growth rate, and remaining time before full.
- Query latency, timeout rate, and CPU, memory, network, and I/O utilization.
- Replication health, unavailable partitions, and backup/restore results.

These metrics help distinguish an application failing to emit telemetry from telemetry that was emitted but dropped at the Collector, rejected by the backend, or delayed in querying due to ingest lag. Maintain an independent monitoring channel or alerting mechanism outside the primary backend to detect when the observability platform itself fails.

## 12. Common Backend Architectural Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating the Collector as long-term storage | Data can be lost when the Collector restarts or queues fill | Use a backend with durable storage and configure Collector queues properly |
| Sending every signal directly from each app to multiple backends | Scattered configuration, hard to change, and hard to manage credentials | Use the Collector as an ingestion and routing tier when appropriate |
| Indexing all attributes | Increased cost, storage footprint, and ingest latency | Choose frequently queried fields; control cardinality |
| Using metrics for individual identifiers | Creates excessive time series | Use metrics for trends; use traces and logs for per-request details |
| Not setting retention per signal | Rising costs or essential data deleted too early | Establish lifecycles matching investigation and compliance needs |
| Not monitoring the Collector and backend | Unaware when telemetry is delayed, dropped, or lost | Add meta-observability across the entire pipeline |
| Configuring tail sampling after arbitrary span distribution | Traces split across multiple samplers, yielding incomplete decisions | Route spans by trace ID to the same sampler |
| Failing to filter sensitive data prior to storage | Risk of data exposure via queries or exports | Filter near the source, verify at the Collector, and enforce backend access controls |

## Conclusion

The backend is the ingestion, storage, and analysis tier in the OpenTelemetry architecture. Trace backends store span journeys; metrics backends optimize for time series and aggregations; logs backends support searching events and structured content. Backends can be unified in a single platform or deployed as specialized systems, but must correlate via resources, trace IDs, and exemplars so operators can pivot across signals. A sound architecture guarantees stable ingestion, useful queries, sensible retention, data security, and observability of the pipeline itself.
