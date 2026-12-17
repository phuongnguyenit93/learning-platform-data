# Roles of Primary Trace Storage, Archive Storage, and Metrics Storage

Jaeger v2 requires multiple types of data to answer different operational questions. Trace storage holds traces and spans for searching, opening timelines, and investigating a specific request. Archive storage is where traces moved into a long-term or less frequently accessed storage tier are kept according to a configured archive workflow. Metrics storage stores aggregated time series such as request rate, error rate, and latency histograms for tracking trends, dashboards, and alerts.

The three types of stores can participate together in an observability platform, but they do not replace one another. A trace store is not a metrics store; a metrics store cannot reconstruct full spans; and an archive store is not by default an automatic cold storage tier that receives all old traces. When designing Jaeger v2, you must determine which data is written where, which component reads the data, retention periods, and how to recover when a backend fails.

## 1. The Three Store Types and Their Intended Purpose

| Store Type | Primary Data | Typical Queries | Purpose |
|---|---|---|---|
| Primary trace storage | Traces, spans, resource attributes, events, links, and metadata | Find traces by service, operation, time, tags, or trace ID | Serves frequent queries and investigations |
| Archive storage | Traces archived through an archive workflow | Retrieve old traces or traces saved separately for investigation | Retains data that needs preservation but is accessed less frequently |
| Metrics storage | Aggregated counters, gauges, histograms, and time series | Rate, error rate, percentiles, service performance, and dashboards | Tracks trends, SLIs/SLOs, and alerts |

Primary trace storage typically sits on Jaeger's write path: the receiver ingests OTLP, processors handle spans, and the storage exporter writes traces. Jaeger Query reads this store to serve the UI and API. Archive storage is usually optional; only traces placed into the archive workflow exist in it. Metrics storage is typically a separate metrics system, such as Prometheus, receiving metrics from OpenTelemetry SDKs or the Collector.

## 2. Primary Trace Storage: Data for Daily Queries

Primary trace storage is the backend Jaeger uses for normal trace writes and queries. Each trace shares a trace ID; spans have a span ID, parent span ID, timestamps, duration, kind, status, attributes, events, and links. Resource attributes identify the service and environment generating the telemetry.

Basic write flow:

    Applications and OpenTelemetry SDK
              |
              | OTLP/gRPC or OTLP/HTTP
              v
        Jaeger v2 receiver
              |
          processors
              |
       storage exporter
              |
              v
       Primary trace store
              |
              v
        Jaeger Query/UI

The primary store is typically optimized for common queries: finding traces by service and operation, filtering by time, viewing a specific trace ID, or searching by indexed attributes. Storage structure, search capabilities, and cost depend on the deployed backend. Elasticsearch/OpenSearch, Cassandra, and other backends have different operational characteristics; some builds or configurations may support other options. Check the component list and capabilities of the Jaeger v2 distribution in use.

Factors to evaluate when choosing primary storage:

- Write throughput: spans per second and batch sizes the backend can ingest.
- Query latency: time to find traces by service, operation, tag, and trace ID.
- Retention: number of days or hours traces are kept in the frequent-query tier.
- Indexing: which attributes are indexed and indexing cost.
- Replication and durability: tolerance to node or zone failures.
- Scaling: how capacity, shards/partitions, nodes, and throughput scale.
- Backup/restore: how data is backed up and restored.
- Cost: compute, memory, disk, network, and operations.

Not every attribute should be indexed. Indexing too broadly increases write cost and storage footprint; indexing too little makes queries difficult or slow. Choose fields with clear investigative value such as service, operation, environment, status, and a few stable attributes.

## 3. Archive Storage: Retaining Selected Traces for Longer Lookup

Archive storage serves traces that need preservation outside the normal query window. For example, an operations team might archive a trace related to a severe incident to keep evidence after the primary store enforces a short retention. Archived traces can be queried via the archive feature if the Jaeger deployment and storage backend support it.

Important point: archive does not automatically equate to lifecycle tiering. You should not assume all old traces automatically move from the primary store to the archive store just because two backends are configured. The archive mechanism is typically a deliberate action or a separate workflow; data movement, deletion of originals, scheduling, and retention policies must be designed explicitly.

Use cases for archive:

- Retaining important traces related to security incidents or production outages.
- Saving traces for post-incident analysis or technical audits.
- Preserving sample traces of rare business flows.
- Retaining data needed for lookup after the primary store has deleted it per retention.
- Separating storage costs of infrequently accessed data from frequent-query workloads.

Archive does not replace backup. Archive keeps traces selected by a workflow; backup is for restoring data when a backend is corrupted, accidentally deleted, or encounters an outage. An archive store still needs backups, access control, integrity checks, and a recovery plan commensurate with the data's value.

## 4. Metrics Storage: Storing Aggregated Metrics, Not Full Spans

Metrics storage holds aggregated or counted time series, such as:

- Request count and request rate.
- Error count and error rate.
- Duration histograms and percentiles derived from histograms.
- Number of spans received, refused, exported, or dropped.
- Queue utilization, exporter failures, and storage latency.
- Service-level metrics for SLIs/SLOs.

A metrics backend such as Prometheus typically scrapes or receives metrics from applications, the OpenTelemetry Collector, or metrics-exporting components. Jaeger can integrate with a metrics backend to provide certain service performance views depending on version and configuration. In the Service Performance Monitoring model, span metrics can be generated from trace data by an appropriate connector/processor and sent to Prometheus. Specific capabilities and configuration depend on the Collector distribution and Jaeger version.

Metrics differ from traces in granularity and purpose:

| Characteristic | Trace | Metric |
|---|---|---|
| Unit | A request/transaction and its spans | A measurement over time |
| Cardinality | Can contain trace ID, span ID, and many attributes | Must limit label cardinality |
| Queries | Find specific traces, view span tree and timeline | Compute rates, ratios, histograms, and trends |
| Detailed data | Has events, links, and parent-child relationships | Typically does not retain full per-request events |
| Cost | Depends on trace/span count, size, and retention | Depends on time series count, scrape/ingest, and retention |
| Used for | Investigating a single request | Detecting issues and measuring aggregate behavior |

Full traces cannot be reconstructed from metrics because metrics do not store every span and parent-child relationship. Conversely, computing RED from sampled traces can introduce bias; metrics should be instrumented independently at request boundaries if aggregate figures are required.

## 5. Separating Trace and Metrics Data Flows

A common architecture has two pipelines:

    Applications
       |
       +---- OTLP traces ----> Jaeger v2 ----> Primary trace storage
       |
       +---- OTel metrics ---> Metrics Collector ---> Prometheus
                                      |
                                      +----> dashboards/alerts

If using span-to-metrics, you can add a branch converting traces to metrics:

    OTLP traces
         |
      Receiver
         |
      Span metrics connector/processor
         |
         +----> Trace pipeline ----> Jaeger storage
         |
         +----> Metrics pipeline --> Prometheus

The span metrics branch must be configured and tested separately. It can generate request count, error count, and duration histograms from spans; however, you must clearly define which spans represent a request to avoid double-counting client/server or internal spans. Do not put trace ID or span ID into labels because cardinality will grow rapidly.

The metrics pipeline and trace pipeline can run in the same OpenTelemetry Collector process or in separate Collector deployments. Separating them enables independent scaling and resource isolation, but increases the number of components to operate. The decision depends on load, desired isolation, and platform complexity.

## 6. Role of Jaeger v2 Storage Components

Jaeger v2 uses an architecture based on the OpenTelemetry Collector. Storage configuration typically distinguishes backends and how components reference those backends:

- The storage extension declares one or more trace storage backends.
- The storage exporter receives traces from a pipeline and writes them to the designated backend.
- The query extension uses a storage backend to find traces and serve the API/UI.
- Archive storage, if configured and supported, is a separate backend for archived traces.
- A metrics backend can be configured separately for features requiring metrics, depending on the build and enabled features.

Conceptual example of naming backends:

    extensions:
      jaeger_storage:
        backends:
          primary_store:
            # Primary trace backend configuration
          archive_store:
            # Archive backend configuration

    service:
      extensions: [jaeger_storage]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [batch]
          exporters: [jaeger_storage_exporter]

The snippet above only illustrates separating backends by role; it is not a complete runnable configuration. The exact structure of the storage extension, exporter, and query extension depends on the Jaeger v2 version and bundled components. Use the schema of the exact distribution and verify both the write path and read path. Do not add an exporter or extension name if the binary does not contain that component.

## 7. Retention of Primary and Archive Stores

Retention defines how long data is kept. For the primary store, retention is typically set based on frequent-query needs, capacity, and cost. Traces older than the threshold can be deleted by a backend lifecycle policy or corresponding retention mechanism.

Archive retention is a separate policy. Archived traces may need to be kept longer, but the retention period must match investigative goals, internal requirements, and capacity. Archive should not become an unbounded dumping ground for all traces; selection criteria, access permissions, and deletion deadlines must be defined.

| Policy | Primary Trace Storage | Archive Storage |
|---|---|---|
| Scope | Normally ingested traces | Selected and archived traces |
| Retention period | Typically shorter to optimize queries/cost | Can be longer as needed |
| Access | Frequent queries in Jaeger | Less frequent queries via archive feature if supported |
| Data deletion | Per primary backend retention/lifecycle | Per separate retention/lifecycle |
| Goal | Recent incident investigation and daily queries | Preserving evidence or special traces |

For example, an organization keeps normal traces for 7 days in the primary store and archives traces from severe incidents for 90 days. This is only a policy example, not a Jaeger default. You must define who is allowed to archive, which traces qualify, and how to confirm the operation succeeded.

## 8. Capacity and Cost of Each Store Type

Primary trace storage cost depends on span count, attributes/events size, indexing, and retention. Archive cost depends on the number of selected traces, retention period, and storage backend type. Metrics cost depends on the number of time series, label count, scrape interval, histogram bucket count, and retention.

A rough estimate for trace storage:

    daily_trace_bytes
      = spans_per_second
        × average_span_size_bytes
        × 86,400

    retained_bytes
      ≈ daily_trace_bytes
        × retention_days
        × storage_overhead_factor

This is an initial estimate. You must factor in replication, indexing, compression, metadata, and traffic growth. Average span size must be measured from real data; a span with many attributes/events can be much larger than a simple span.

For metrics, cardinality is often the key factor. Each label combination creates a time series; adding trace ID, user ID, or request ID to labels can make series count grow with request volume. For traces, trace ID is a required data identifier; for metrics, it should be linked via exemplars if the backend supports them rather than as a label.

## 9. Backup, Restore, and Data Durability

The primary store, archive store, and metrics store need separate protection plans because their semantics differ:

- Primary trace store: backup or snapshot per backend capabilities; verify restoring indexes and trace data.
- Archive store: protect selected traces against accidental deletion or data loss; keep metadata to locate them again.
- Metrics store: define retention, replication, and time series recovery capabilities; accept that metrics can be partially regenerated from new telemetry sources, but lost history cannot be recovered without a backup.

Some pipelines have a queue or persistent buffer before storage to absorb brief outages. A queue does not replace backup and does not guarantee data durability unless persistent storage, capacity limits, and retries are configured. If the exporter queue fills up or the Collector restarts while data is only in memory, spans can be lost.

Recovery testing should include:

1. Generate a trace with a known trace ID and confirm it appears in the primary store.
2. Perform a backup/snapshot according to the backend.
3. Simulate a failure in a test environment and restore into an isolated environment.
4. Query the trace ID again and verify span count, attributes, and events.
5. Test querying an archived trace if an archive backend is configured.
6. Confirm metrics history and dashboards after restore.
7. Record actual RPO/RTO instead of relying solely on theoretical specifications.

## 10. Access Control and Security Across Stores

Traces can contain URLs, database statements, exceptions, user metadata, or business data. Metrics labels can also contain sensitive information if instrumentation is poorly designed. Archive may hold data longer, so strict access control is required.

Measures to consider:

- Separate read/write permissions for Jaeger Query, storage exporter, and archive tools.
- Use TLS or mTLS when connecting to backends over the network.
- Store credentials in a secret manager or properly managed Kubernetes Secret.
- Restrict archive/delete permissions to prevent out-of-policy deletion or preservation.
- Control sensitive data in span attributes, events, and metric labels.
- Set retention and data deletion processes matching organizational policy.
- Audit query or archive operations if the platform supports it.

Do not use a single account with full backend administrative privileges for every component. Separating permissions by function limits blast radius if a credential is leaked or a service is compromised.

## 11. Diagnosing When Traces, Archives, or Metrics Do Not Appear

| Symptom | Where to Check | Possible Causes |
|---|---|---|
| Trace does not appear in Jaeger | Receiver, processor, storage exporter, primary backend | OTLP error, filter/sampling, exporter error, or backend rejecting writes |
| Trace found by ID but not by tag | Index mapping and query capabilities | Attribute is not indexed or data type mismatch |
| Archive query returns no results | Archive operation, archive backend, and query configuration | Trace was not archived, wrong backend, or feature not enabled |
| Old traces disappear | Primary retention/lifecycle | Data expired or deleted by lifecycle |
| Metrics missing on dashboard | Metrics SDK, Collector metrics pipeline, Prometheus scrape/remote write | Instrumentation not enabled, wrong scrape endpoint, or exporter error |
| RED metrics differ from trace count | Sampling or span metrics selecting wrong span kind | Traces are not a representative sample; double-counting client/server |
| Storage grows rapidly | Span volume, attributes, index, retention, and replication | Traffic spike, large spans, or overly broad indexing |
| Archive and primary have different data | Archive/copy process and query timing | Only some traces were archived or operation has not completed |

Investigate along the data path:

1. Confirm the application generated spans and the exporter sent them to the right OTLP endpoint.
2. Check whether the Jaeger v2 receiver and processors received/kept spans.
3. Check the storage exporter and primary backend.
4. If searching archive, confirm the trace was archived and query is using the right archive backend.
5. If viewing RED or service metrics, check the metrics pipeline and separate metrics backend.
6. Compare trace ID, service, timestamp, and span count against logs/metrics of the same request.
7. Check retention, index, queue, exporter retries, and backend health.

## 12. Best Practices

- Use primary trace storage for frequently queried traces and set retention according to investigation needs.
- Use archive only for traces requiring preservation; do not assume archive is automatically a cold tier for all old traces.
- Use a separate metrics storage for time series, histograms, and RED; do not treat metrics as a copy of traces.
- If generating span metrics from traces, clearly define which span kinds represent a request and avoid double-counting.
- Evaluate backends by ingest throughput, query latency, retention, replication, indexing, and cost.
- Standardize resource attributes and restrict indexing to fields with clear query value.
- Estimate capacity from spans/s, actual span size, and retention; include indexing/replication.
- Design separate backup/restore procedures for primary, archive, and metrics backends.
- Restrict write, read, archive, and delete permissions; use TLS and manage secrets securely.
- Monitor exporter errors, queues, storage latency, disk usage, retention, and metrics scrape failures.
- Verify components/schemas against the running Jaeger v2 distribution; example configs must match the actual binary.

## 13. Summary

Primary trace storage holds traces/spans for daily queries and investigations. Archive storage holds selected traces for preservation or longer lookup via a separate archive workflow; it does not by default automatically move all old traces out of the primary store. Metrics storage stores aggregated time series such as request rate, error rate, and latency histograms, typically in a separate metrics backend like Prometheus.

In Jaeger v2, OTLP traces pass through the receiver, processors, and storage exporter to be written to the primary backend; Query reads data to serve the UI/API. Metrics can be instrumented independently or generated from spans via an appropriate pipeline, but cannot replace detailed traces. Good design requires defining each store's role, write/read flows, retention, backup, access control, and separate diagnostics for each data type.
