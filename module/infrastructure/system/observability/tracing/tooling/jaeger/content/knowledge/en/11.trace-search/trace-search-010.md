# Distinguishing Missing Traces from Unwritten, Unfound, or Expired Data

When searching for a request in Jaeger yields no trace, an empty search result is insufficient to conclude the application did not generate a trace. Data may never have been created, may have been dropped by sampling, may still sit in export queues, may have been rejected at the Collector, may not have finished writing to storage, may exist in storage yet fail to match wrong query filters, may remain unindexed, or may have expired past retention.

In Jaeger v2, data flows through multiple stages: the OpenTelemetry SDK/agent creates spans, the OTLP receiver ingests them, processors handle them, the exporter writes to trace storage, and the Jaeger Query Extension reads storage to serve the UI and APIs. Each stage can produce a different state. Accurate diagnosis requires identifying **which stage the span stopped at** and distinguishing four situations:

1. **Not created or not sent:** the application has not instrumented the operation, a sampler dropped the trace, or the exporter failed to flush or send.
2. **Sent but not yet written:** the Collector received the OTLP request, yet the pipeline/exporter or storage has not completed persisting it.
3. **Written but not yet found:** the trace exists in storage, yet the query uses the wrong trace ID, service, operation, tag, or time range, or Query reads a different backend.
4. **Expired or deleted:** the trace was previously stored, yet retention, TTL, or administrative action removed the data.

A fifth case to separate explicitly is **Query service or storage failure**. When the API returns errors, times out, or cannot reach the backend, that is not evidence that the trace does not exist.

## What stages does a trace pass through before appearing in Jaeger?

Jaeger v2 uses an OpenTelemetry Collector-based architecture. An all-in-one or split collector/query deployment typically follows this general pipeline:

~~~mermaid
flowchart LR
    A["Application / OpenTelemetry SDK"] --> B["OTLP receiver"]
    B --> C["Processors"]
    C --> D["Jaeger storage exporter"]
    D --> E[("Trace storage")]
    E --> F["Jaeger Query Extension"]
    F --> G["Jaeger UI / Query API"]
~~~

At each stage, look for concrete evidence:

| Stage | Evidence to look for | If evidence is missing |
| --- | --- | --- |
| SDK/instrumentation | Span created with valid trace ID and span ID | Check instrumentation, context, and span-creation code |
| Sampling | Sampler decided to keep the trace | Check head sampler, parent-based sampler, or remote policy |
| Export from SDK | OTLP export succeeded without prolonged retry errors | Check endpoint, protocol, TLS, timeout, and shutdown/flush |
| Collector receiver | Receiver accepted the data | Check network, receiver config, request rejections, and logs |
| Processor | Spans passed through required processors | Check filters, tail sampling, memory limiter, and pipeline order |
| Storage exporter | Exporter writes succeeded and queue is not stuck | Check queue, retries, write permissions, backend, and exporter logs |
| Storage/query | Backend holds trace and Query Extension reads right backend | Check storage config, indexes, retention, and query health |

A successful response from the OTLP receiver only confirms ingestion up to the receiver's semantics. It does not automatically prove every span was durably written to storage. For pipelines with queues or asynchronous processors, inspect downstream exporter results and backend state.

## Classifying the state before investigating

Do not start by immediately changing sampling rates or extending retention. First identify what kind of symptom you are observing:

| Symptom | Initial interpretation | Next check |
| --- | --- | --- |
| Trace ID unknown and service search returns nothing | App may not be creating/sending traces, or search criteria are wrong | Check SDK, sampling, collector, and time range |
| Trace ID found in logs yet Jaeger cannot open trace | Trace may not be written yet, expired, or query reads wrong storage | Query directly by trace ID, inspect exporter logs and backend |
| Search returns nothing, yet direct trace ID lookup succeeds | Trace is stored; search criteria or index do not match | Clear tag filters, widen time range, and inspect indexes/search |
| Trace appears after several seconds | Data arrived late due to batching, retries, queues, tail sampling, or index refresh | Measure delay from event time to ingest/query visibility |
| Trace exists yet misses some spans | Partial data arrived; remaining spans may be sampled/filtered or lost in pipeline | Compare parent IDs, span IDs, and logs per service |
| Trace existed earlier but is now gone | Retention/TTL or deletion removed data | Check retention policies and backend operational history |
| Query returns 5xx, timeout, or storage error | Query path is failing | Check Query Extension, connectivity, and backend health |

**Empty search results** and **missing data in storage** are two distinct conclusions. Gather evidence from a trace ID query or the backend before concluding a trace was never written.

## Step 1: verify the query and trace ID

### Check the trace ID

Trace IDs are typically recorded in application or gateway logs. Copy the exact 32-character hex string intact without confusing it with a span ID or an application request ID.

Some log systems emit lowercase trace IDs while some tools display uppercase; normalize to the hex format accepted by your Jaeger client. If logs only hold an application-specific request ID, find how to map that request ID to a trace ID via log correlation or response metadata.

With Jaeger v2, you can query a trace by ID via HTTP Query API v3:

~~~bash
curl -i "http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736"
~~~

This endpoint illustrates the Jaeger Query HTTP listener on port 16686. If TLS, authentication, or a reverse proxy prefix is enabled, use the matching URL and credentials. HTTP API v3 returns trace data in JSON format based on the OTLP model. When the response contains data, the query service successfully read the trace from storage; when the response is empty or not found, still check time range, retention, and backend before concluding the trace was never written.

### Broaden search criteria

When searching in the Jaeger UI, try in this order:

1. Search by trace ID if the ID is known.
2. Clear tag filters and optional conditions.
3. Verify the exact service name, including hyphens or environment suffixes.
4. Choose an operation matching the span name actually produced by instrumentation.
5. Expand the search time range.
6. Retry the query after allowing pipeline processing to finish.

Searching by service/operation often relies on backend-indexed fields. If operation names change across instrumentation versions or `service.name` is misconfigured, traces may exist yet fail to appear under expected filters.

### Distinguish trace ID from search timestamps

A trace ID identifies one trace; search time ranges generally evaluate span timestamps, especially start times. This is **event time**, not when the Collector received the span or when storage finished indexing.

Example:

~~~text
10:00:00.000  Request starts, span is created
10:00:00.250  Request ends, SDK holds span in batch
10:00:05.000  Exporter retries after network error
10:00:08.000  Collector receives span
10:00:09.000  Storage/query can find the trace
~~~

If you search the interval 10:00:07–10:00:10, the trace may not appear because the span's timestamp sits at 10:00:00. Search around event time and widen the time range enough to cover the actual operation. Do not substitute ingest time for span timestamps.

## Step 2: verify whether the application creates spans

If no trace ID exists, verify at the source first. An application can serve requests normally yet emit no spans for an operation because:

- Instrumentation for the framework, HTTP client, database, or messaging library is missing or disabled.
- The SDK was not initialized, the exporter was not registered, or the resource lacks `service.name`.
- Business code does not create custom spans for the observed operation.
- Spans are not closed cleanly in their lifecycle or the process exits before flushing batches.
- Context was not extracted, causing downstream services to start new trace IDs outside the original trace.

For the Java agent, verify the JVM loaded `-javaagent`, the agent version supports the framework in use, and check agent startup logs. For SDK setups, inspect `TracerProvider`, exporter, `BatchSpanProcessor`, sampler, and shutdown hooks. For Spring Boot or framework integrations, confirm the starter/bridge is enabled without a second conflicting SDK.

In test environments, a debug exporter or log exporter can confirm whether the SDK creates spans. Do not enable verbose telemetry logging across production without evaluating cost and sensitive data risks.

### Check service name and resource

Jaeger UI groups data by service. If `service.name` is missing or wrong, the service may appear under a default name or fail to match what operators search for. Inspect resource attributes:

~~~text
service.name = "checkout-api"
service.version = "1.4.2"
deployment.environment.name = "production"
~~~

`service.name` should remain stable and distinguish services cleanly. Do not embed request IDs, user IDs, or trace IDs into service names, as that makes the service list unmanageable.

## Step 3: check sampling at the application

Head-based sampling decides whether to keep a trace right at the start. If the sampler drops the trace, spans are normally not exported to the Collector. Consequently, Jaeger cannot find the trace even though the request succeeded.

Check environment variables or SDK configuration:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

This example retains approximately 10% of new traces; traces with a parent follow the parent's decision. When sampling rates are low, a given request may go unrecorded while other requests for the same service still appear.

With remote sampling, confirm the SDK fetches policies from Jaeger, check default policies, service/operation names, and error logs contacting the sampling endpoint. With tail sampling, verify the Collector receives spans before making decisions; a tail sampler cannot recover traces already dropped by an application head sampler.

For controlled verification, you can temporarily use `always_on` locally or in a test environment to prove the pipeline works. Do not alter production sampling broadly just to locate one trace; keep any change tightly scoped and time-bounded.

## Step 4: check the SDK exporter and OTLP transport

Even when the SDK creates spans and the sampler keeps the trace, the exporter may still fail to transmit data. Check:

- Does the OTLP endpoint specify the right host, port, and protocol: gRPC typically uses 4317, HTTP/protobuf typically uses 4318.
- Can the application resolve DNS and connect to the Collector/Jaeger?
- Are TLS certificates, CAs, authentication headers, and network policies accurate?
- Do exporter logs report timeouts, connection refused, unauthenticated, unavailable, or rejected payloads?
- Are retries climbing, queues filling up, and batch processors flushing on shutdown?

Inside containers or Kubernetes, `localhost` within an application usually points to that container/Pod itself. If Jaeger runs in another workload, use a DNS/service name resolvable from the application's namespace and network.

`BatchSpanProcessor` exports spans asynchronously in batches. When a process terminates abruptly, spans left in the queue may never be sent. Applications should invoke shutdown/flush via proper lifecycle hooks and allow enough grace period before container termination.

## Step 5: check whether the Collector received and processed data

The Collector may ingest OTLP yet fail to push data to storage. Inspect Collector logs and internal telemetry per pipeline stage:

### Receiver

Confirm the OTLP receiver listens on the right address, port, and protocol. If requests fail to reach the receiver, inspect DNS, Services/Ingress, firewalls, TLS, authentication, and network policies. If the receiver rejects payloads, read the specific error instead of checking only application send counts.

### Processors

Check processor ordering and configuration:

- **memory_limiter** can apply back-pressure or refuse data when the Collector nears memory limits.
- **filter** may drop spans matching attributes, service names, or conditions.
- **tail_sampling** may drop entire traces per policy or miss late-arriving spans.
- Custom processors may rename, strip, or alter attributes used in search queries.

If only certain spans are missing, look for per-span filtering policies. If the entire trace is missing, examine sampling decisions, queues, and pipeline errors.

### Exporter and queue

Check whether the exporter writing to Jaeger storage or forwarding OTLP can reach the backend. Monitor queue utilization, retries, send failures, dropped data counters, and exporter logs. Internal metric names vary by Collector distribution and version; rely on the actual telemetry exposed in your deployment.

In-memory queues can lose data on process restarts or OOM kills. Persistent queues reduce this risk when supported by the exporter and configuration, though you must monitor filesystem capacity, write permissions, and acknowledgment behavior.

A success response from the receiver does not replace proof that the exporter completed its write. Cross-check exporter logs and backend state to verify spans exited the Collector.

## Step 6: verify storage and the Query Extension

When the Collector reports successful writes yet the Jaeger UI cannot find the trace, inspect storage and query components.

### Do Collector and query use the same backend?

In Jaeger v2, storage is declared through the Jaeger Storage Extension. The exporter writes to a named backend; the Query Extension must reference that exact same trace backend. Example:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_main:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

  jaeger_query:
    storage:
      traces: traces_main

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

This snippet illustrates backend naming and how query references storage; connection, auth, index, and schema settings must be completed for your real backend. If the exporter writes to `traces_main` while query reads a different backend, traces are persisted elsewhere and will not appear in the UI you are viewing.

In split collector and query architectures, compare active storage configurations across both processes. Verify they target the same cluster, index/keyspace, namespace, and credentials. With in-memory storage, separate processes do not share memory; a query process cannot read spans residing solely inside another collector process's memory.

### Check whether the backend holds the data

If you have backend access, query or inspect indexes by trace ID using storage-appropriate administrative tools. Never modify or delete indexes during diagnostics. Your goal is to confirm:

- Whether the trace ID has records/spans in the backend.
- Whether relevant indexes, shards, partitions, or keyspaces are healthy.
- Whether the backend is rejecting writes, out of disk space, or recovering.
- Whether the query service holds read permissions and uses matching config.
- Whether index refresh or eventual consistency delays keep new data temporarily unsearchable.

Some distributed search backends introduce a delay between accepting a document and making it searchable. During that window, ID lookups or searches may miss data even after writes succeeded. Measure ingest-to-search latency and inspect backend logs before concluding data loss.

### Is the Query service healthy?

If the UI throws errors or API calls time out, inspect Jaeger Query Extension logs, HTTP/gRPC endpoints, backend health, DNS, and access permissions. If the query service cannot reach storage, empty responses or errors reflect read failures rather than missing traces.

Distinguish:

- **200 with trace payload:** query found the trace.
- **404 or empty result:** the ID may not exist in the queried backend, may have expired, or the query path may be wrong; verify against the backend.
- **401/403:** authentication or authorization failure.
- **5xx/timeout:** query service, storage, or network error; do not conclude the trace was lost.

Specific status codes may vary across reverse proxies, API versions, and backend not-found handling. Always inspect the response body and server logs to locate the error source.

## Step 7: determine whether the trace expired or was deleted

If a trace previously appeared yet is now gone, check storage retention. Retention is typically enforced by the backend or index management layer, such as:

- Elasticsearch/OpenSearch: index lifecycle or age-based index deletion policies.
- Cassandra: TTL on trace data or corresponding compaction/expiry mechanisms.
- Other backends: retention policies, object lifecycle rules, or scheduled cleanup jobs configured by operations.

Jaeger Query can only return data remaining in storage. Once TTL deletes records, expanding the time range or looking up by trace ID cannot recover them. Investigating further requires backups/snapshots or external telemetry archives if retained.

Distinguishing a trace never written from an expired trace requires historical evidence: storage write logs, audit logs, backups, snapshots, ingestion dashboards, or prior query outputs. A trace missing right now does not reveal whether it ever existed.

### Correlating retention with event time

Retention is generally calculated from data timestamps or index age per backend rules. If an application has severe clock skew or exports spans very late, data may land in unexpected indexes. Verify span timestamps, ingest timestamps, and backend rollover/TTL rules.

Do not arbitrarily extend retention to troubleshoot search failures. First confirm whether the trace was truly deleted versus misqueried. When changing retention, evaluate storage capacity, cost, compliance rules, and required lookback duration.

## Distinguishing causes with evidence

| Case | Strong evidence | Do not conclude solely from |
| --- | --- | --- |
| No span created | SDK debug/logs show no spans; instrumentation inactive | Empty UI search |
| Head sampler dropped trace | Sampler decision is DROP or sampling ratio excludes trace | Trace missing in storage |
| SDK failed to send | Exporter logs errors or queue never flushed | Application returned HTTP 200 |
| Collector never received | Receiver shows no requests, network/endpoint error | Only checking app logs for no exceptions |
| Processor dropped span/trace | Logs/policies and telemetry confirm filter/tail sampler drop | Collector returned OTLP success |
| Exporter failed to write | Queue/retries/send failures or backend rejected writes | Receiver returned success |
| Written but wrong search | Query by trace ID returns data or backend holds record | Service search returns empty |
| Unindexed or delayed | Backend accepted write, search visibility appears later | Single query right after request |
| Expired | TTL/index lifecycle/audit confirms deletion | Trace ID currently returns nothing |
| Query/storage failing | 401/403/5xx/timeouts, backend or query extension logs | Empty results in UI |

## Diagnostic decision tree

~~~mermaid
flowchart TD
    A["Trace not found in Jaeger"] --> B{"Have trace ID from logs or response?"}
    B -->|"Yes"| C["Query directly by trace ID"]
    B -->|"No"| D["Check SDK, instrumentation, and sampling"]
    D --> E{"SDK creating and exporting spans?"}
    E -->|"No"| F["Fix instrumentation, sampler, or exporter"]
    E -->|"Yes"| G["Check OTLP receiver and Collector"]
    C --> H{"Query returns trace?"}
    H -->|"Yes"| I["Wrong search filter, service, operation, or time range"]
    H -->|"No"| J["Check storage, indexes, and retention"]
    J --> K{"Backend holds record?"}
    K -->|"Yes"| L["Check Query Extension, backend mapping, and indexes"]
    K -->|"No"| M["Check exporter, processors, TTL, and write history"]
    G --> N{"Collector export succeeding?"}
    N -->|"No"| O["Check queue, retries, filters, and backend"]
    N -->|"Yes"| J
~~~

This flowchart illustrates a scope-narrowing sequence. In practice, you may inspect application logs, Collector telemetry, and storage concurrently using the same trace ID and timeframe.

## Example: investigating a missing trace

Suppose `checkout-api` logs:

~~~text
timestamp=2026-12-08T10:00:00Z
level=INFO
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
message="checkout completed"
~~~

An operator searches service `checkout-api` in Jaeger and sees nothing. Steps:

1. Use the trace ID from logs to query directly, bypassing service/operation/tag filters.
2. If the query returns the trace, the trace was stored; check the time range, service name, operation, and indexes of the initial search.
3. If the query returns nothing, inspect Java agent/SDK exporter logs around 10:00:00.
4. If the exporter sent cleanly, search Collector logs for the trace ID and verify the receiver accepted spans.
5. If the Collector received spans yet the exporter errored, check queues, retries, backend endpoints, and write permissions.
6. If the Collector wrote cleanly, check whether the query extension reads the right cluster/index and whether the backend holds records.
7. If the backend holds no record, inspect retention/TTL and index deletion history.

Suppose they eventually discover the app sends OTLP to `jaeger-collector`, while Jaeger Query reads a different Elasticsearch cluster. After fixing storage configuration so collector and query use the same backend, traces appear immediately without touching instrumentation or sampling. This illustrates how a trace can be persisted yet absent in the UI simply because read and write paths point to different places.

## Operational checklist to reduce mean time to root cause

- Log trace ID and span ID at key application boundaries.
- Keep `service.name`, service version, and environment consistent.
- Monitor SDK export failures, queues, and flush/shutdown behavior.
- Monitor Collector OTLP receiver, processor drops, memory limiter, exporter queues, and retries.
- Monitor storage write success/errors, index health, capacity, and query latency.
- Query by trace ID before concluding a service search has no data.
- Expand time ranges because search typically evaluates span event time rather than ingest time.
- Document retention/TTL, index lifecycles, and deletion history.
- Synchronize clocks across services and nodes to avoid timestamp skew.
- Separate empty results from 401/403/5xx errors or Query Extension timeouts.
- Use independent metrics to compare request rates against stored trace counts; never treat sampled trace counts as total requests.

## Best practices

1. When a trace is missing, grab the trace ID from logs or response metadata before altering configuration.
2. Query directly by trace ID first, then try searching by service, operation, and tags.
3. Identify event time vs. ingest time; widen the time window if data arrives late.
4. Check sequentially: SDK -> sampling -> OTLP -> Collector -> exporter -> storage -> Query Extension.
5. Use logs/metrics from each stage to prove how far data traveled.
6. Confirm collector and query share the exact same storage backend, index/keyspace, and namespace.
7. Conclude expiration only when backed by retention/TTL evidence or deletion history.
8. Include trace IDs in logs to link application events with Jaeger.
9. Protect traces and logs since they may carry sensitive information; never log tokens, passwords, or personal payloads.
10. Record timestamps, trace IDs, services, query filters, and stage-by-stage evidence so later investigations remain reproducible.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [OpenTelemetry – Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
