# Potential Data Loss Points from SDK to Backend

A trace only appears in Jaeger when data successfully traverses multiple stages: the application creates spans, the SDK makes sampling decisions, processors process the data, the exporter sends OTLP, the Collector or Jaeger receives the data, the pipeline forwards it, and storage writes succeed. Each stage can drop, reject, temporarily buffer, or lose data during overload, timeouts, restarts, or misconfigurations. Therefore, when a trace is missing, you must identify where the data stopped instead of immediately concluding that storage failed.

Jaeger v2 ingests traces using the OpenTelemetry data model and can run pipelines based on the OpenTelemetry Collector. Depending on the architecture, applications can send OTLP directly to Jaeger v2 or via a Collector gateway. The Collector can perform batching, filtering, tail sampling, enrichment, and exporting to Jaeger. Backend storage can also reject writes, run out of disk space, or encounter index errors. Every handoff needs observability signals showing how many spans were received, processed, exported, rejected, and successfully written.

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module. It maps out potential data loss points from the SDK to the backend, distinguishes sampling from transport errors, explains queuing/retries/acknowledgements, guides you through reading metrics and logs at each stage, and establishes an end-to-end data durability testing procedure in Kubernetes environments.

## 1. Trace Path from Application to Jaeger

A common architecture consists of the following stages:

~~~mermaid
flowchart LR
    A["Application / OpenTelemetry SDK"] --> B["Sampler and span processor"]
    B --> C["OTLP exporter"]
    C --> D["Collector agent or gateway"]
    D --> E["Processor pipeline"]
    E --> F["OTLP exporter"]
    F --> G["Jaeger v2 receiver"]
    G --> H["Jaeger v2 pipeline"]
    H --> I["Storage exporter"]
    I --> J[("Elasticsearch / OpenSearch / other backend")]
    J --> K["Jaeger Query / UI"]
~~~

In some deployments, the Collector and Jaeger v2 may be the same process or an integrated pipeline; in others, the Collector is a standalone gateway. Regardless of architecture, it is essential to identify ingestion boundaries and where data is buffered.

| Stage | Where is the data? | Examples of data loss points |
|---|---|---|
| Span creation | In application and SDK | Uninstrumented code, unended spans, span limits |
| Sampling | SDK sampler | Trace intentionally dropped |
| SDK processor/exporter | Application memory or queue | Queue full, exporter error, process restart |
| OTLP transport | gRPC/HTTP connection | Timeout, DNS, TLS, network reset |
| Collector receiver | Collector process | Request rejected, overload, invalid payload |
| Collector processor | Pipeline and transient state | Filter/drop, memory limiter, tail sampling |
| Collector exporter | Queue and retry state | Queue full, retry exhausted, backend not accepting |
| Jaeger receiver/pipeline | Jaeger v2 process | Receiver failure, processor drop, incorrect pipeline |
| Storage exporter/backend | Write request and index | Write rejected, shard unavailable, disk full |
| Query/UI | Search results | Trace stored, but query/filter/time range mismatch |

The crucial distinction is that **data loss** and **unseen data** are not the same thing. Sampling can intentionally drop traces; the Collector can drop spans due to filters; the exporter might not have sent them yet; storage may have written them, yet queries miss them due to wrong time ranges or index mappings. Use per-stage metrics to classify the cause.

## 2. Distinguishing States Often Lumped Together as "Trace Loss"

Before investigating, standardize the terminology:

| State | Meaning | Is it an error? |
|---|---|---|
| Not instrumented | Application does not create spans for the operation | Possibly missing instrumentation |
| Not sampled | Sampler intentionally decides not to keep the trace | No, if aligned with policy |
| Filtered | Processor or policy intentionally drops spans/traces | No, if intentional and accounted for |
| Dropped | Component discards data due to limits, errors, or config | Usually requires investigation |
| Rejected | Receiver or backend refuses the data | Yes |
| Queued | Data is waiting to be sent/written | Not lost yet; monitor backlog |
| Retried | Component is retrying delivery | Not necessarily lost; retries may expire |
| Exported/accepted | Upstream component received a success response | Does not guarantee trace is queryable across all downstream layers |
| Stored | Backend has written the data | Must be verified via query/backend |
| Not queryable | Data exists but queries return no results | May be a query, retention, or index issue |

An "export success" log in the SDK usually only indicates that the exporter received a success response from the next hop endpoint. If that endpoint is a Collector, this does not prove Jaeger storage has written the data. Similarly, Collector acceptance does not prove the downstream exporter has finished.

Define the boundary of every acknowledgement. Metrics/logs from the exporter, receiver, storage, and query layers are needed to close the loop.

## 3. Data Loss Points in the Application and OpenTelemetry SDK

### 3.1. Failure to Create or Properly End Spans

Data cannot be exported if spans are never created or are not ended properly. Common causes include:

- Instrumentation does not cover the operation to be traced.
- Auto-instrumentation is not loaded or is disabled.
- Code creates a span without calling end upon completion.
- Scope/context is not closed properly, breaking parent-child relationships.
- Async tasks do not propagate context to threads or callbacks.
- Exception paths bypass span-ending logic.
- SDK is uninitialized or the tracer is obtained from the wrong provider.

In Java, use try-with-resources for `Scope` and a `finally` block to end the span. Do not let span completion depend on a branch that executes only on success.

~~~java
Span span = tracer.spanBuilder("order.process").startSpan();

try (Scope scope = span.makeCurrent()) {
    processOrder();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR, "Order processing failed");
    throw exception;
} finally {
    span.end();
}
~~~

This is an illustrative example. In production applications, prefer automatic instrumentation for HTTP, databases, and messaging; create custom spans only for business operations that require additional context.

### 3.2. SDK Sampling Drops Traces

Head samplers make decisions when the root span is created. If the sampler returns DROP, the SDK does not export that trace. Neither the Collector nor Jaeger can recover data dropped at the SDK.

Example ratio configuration:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

With a 10% ratio, a fraction of traces is selected based on `TraceId`. Consistent parent-based sampling must be used across services so child spans follow the parent's sampling decision.

When traces do not appear, check the sampler before investigating storage. If a sampling policy is intentional, distinguish the number of traces created from the number of traces selected for export.

### 3.3. Span Limits and Processors in the SDK

The SDK may enforce limits on the number of attributes, events, or links per span. When exceeded, detail data may be dropped while the span itself is still exported. This is partial loss of span content, not necessarily loss of the entire trace.

Check dropped attribute/event/link counts if exposed by the SDK and backend. Do not raise limits immediately; determine whether instrumentation is recording excessive data and which fields are actually needed for troubleshooting.

### 3.4. BatchSpanProcessor and Full Queues

`BatchSpanProcessor` buffers spans in memory before exporting in batches. Key parameters to understand:

- Queue size: maximum number of spans waiting in the queue.
- Max export batch size: maximum number of spans per export call.
- Scheduled delay: wait time before exporting a batch.
- Export timeout: time limit for a single export call.

If span creation rate exceeds export rate for a sustained period, the queue can fill up. New spans may be dropped depending on SDK behavior. Process restarts or crashes also lose spans still residing in the in-memory queue.

To diagnose, compare span creation rate, export rate, queue utilization, and dropped span counts. Specific metric names depend on SDK language and version; inspect exporter metrics or diagnostic logs of the running SDK.

### 3.5. Shutdown and Flush

When an application receives SIGTERM or a container is stopped, the SDK needs an opportunity to flush pending spans. If the process exits before `forceFlush`/shutdown completes, the unsent queue can be lost.

In Java, close the OpenTelemetry SDK/provider according to the application lifecycle and allocate adequate shutdown time. In Kubernetes, the termination grace period must be sufficient for the application to stop receiving requests, complete in-flight operations, and flush telemetry.

Do not call shutdown as soon as the final request begins processing if spans are still being created. Coordinate readiness, graceful shutdown, and exporter timeouts.

### 3.6. Endpoint and Protocol Configuration

Incorrect endpoints or protocols prevent the exporter from connecting:

- SDK sends gRPC to a port listening only for HTTP/protobuf.
- Endpoint is missing the required scheme or path.
- Incorrect Service DNS name.
- Service port does not match container port.
- Invalid TLS certificate.
- Missing or invalid authentication headers.
- NetworkPolicy blocks the connection.
- Proxy or service mesh resets the stream.

Common OTLP environment variables:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc.cluster.local:4317
~~~

If using OTLP/HTTP protobuf, the protocol and endpoint must match the HTTP receiver configuration. Do not infer the protocol solely from the port number; verify the Service, receiver config, and startup logs.

## 4. Data Loss Points on the OTLP Transport Path

OTLP typically uses gRPC or HTTP/protobuf. In transit, data can fail to reach the receiver due to DNS, network, TLS, authentication, or timeouts.

### 4.1. DNS and Service Discovery

Verify:

- Whether the exporter hostname resolves from the application pod.
- Whether the Kubernetes Service exists and selects the correct pod endpoints.
- Whether EndpointSlices contain ready addresses.
- Whether the Service `targetPort` matches the receiver endpoint.
- Whether NetworkPolicies allow traffic from the application to the Collector.

A Service can exist without any ready endpoints. In that case, DNS still resolves, but connections have no backend to receive them.

### 4.2. TLS and Authentication

TLS handshake failures or rejected authentication prevent the receiver from accepting requests. Check the certificate chain, SANs, CA bundle, certificate expiration, client certificates if mTLS is used, and tokens/headers.

Do not disable TLS verification as a production fix. If temporary testing is needed, perform it in an isolated environment and restore secure configuration afterward.

### 4.3. Timeouts and Request Size

Oversized batches can exceed message size limits or request timeouts at proxies or receivers. Conversely, overly small batches increase request counts and overhead. Tune batch sizes based on throughput, latency, and per-hop limits.

Check these limits:

- gRPC max message size.
- HTTP request/body size.
- Proxy timeouts and idle timeouts.
- Receiver timeouts.
- Exporter timeouts.
- Network bandwidth and packet loss.

If the receiver rejects oversized payloads, reduce batch size or adjust limits carefully. Do not blindly increase every timeout, as that can prolong backlogs and mask slow backends.

### 4.4. Retries and Acknowledgements

Exporters may retry certain transient errors based on status codes and configuration. Retries do not guarantee infinite success. If errors persist beyond the retry window, queues can fill or data may be dropped.

A success response from an OTLP receiver only confirms that the receiver boundary accepted the request according to the endpoint's semantics. It is not proof that every downstream component has durably written the data. In multi-tier pipelines, track acknowledgements and exporter queues at each boundary.

Do not assume exactly-once delivery across SDK, Collector, Jaeger, and storage. Retries or replays can result in retransmission; backends and pipelines must handle them according to product semantics. When conducting investigations, do not rely on successful exporter request counts as the exact count of unique stored traces.

## 5. Data Loss Points at Collector Receiver and Processors

The Collector is a critical boundary. It can ingest data from many applications, perform batching, enrichment, filtering, sampling, and forward to Jaeger.

### 5.1. Receiver Not Accepting or Rejecting Data

Common causes:

- Receiver is not declared in an active pipeline.
- Protocol/port mismatch.
- Incorrect TLS/authentication.
- Invalid payload or size limit exceeded.
- Collector overloaded or out of resources.
- Connection refused because the pod is not ready.
- Requests reset by a proxy or load balancer.

Check startup logs to confirm the receiver bound to the right address/port. Check pipeline configuration to confirm the receiver is actually referenced in the traces pipeline.

### 5.2. Memory Limiter

The memory limiter processor can refuse telemetry when memory approaches limits to protect the Collector from OOM. This is a protective mechanism, yet refusing data still reduces traces reaching the backend.

Place the memory limiter early in the pipeline per your Collector distribution's guidance, and monitor refusal counts, process RSS, GC, container memory limits, and restart counts. If the limiter triggers frequently, investigate root causes such as oversized queues, excessive tail sampling state, large batches, or ingestion bursts.

Increasing the memory limit without accounting for pod limits and node capacity can cause Kubernetes to OOMKill the Collector. Adjustments must be based on measured load metrics.

### 5.3. Filter and Transform Processors

Filter processors can drop spans based on conditions. Transform or attributes processors can delete or modify data. This may be intentional for privacy protection or cost reduction, but misconfigured rules can accidentally drop an entire service or operation.

For every processor capable of dropping or mutating data, document:

- Applied conditions.
- Which pipelines use it.
- Number of spans dropped or modified if metrics are available.
- Owner and policy rationale.
- Pre-rollout testing method.

If a trace is missing a specific span while others remain, check filters matching `service.name`, span name, attributes, or status. If entire traces disappear, check policies dropping by `TraceId`, resource, or route.

### 5.4. Tail Sampling

Tail sampling holds state for traces awaiting a decision. If the Collector restarts before the decision, in-memory state can be lost. If spans arrive late after the decision window, the sampler may have already decided based on an incomplete trace.

Factors to review:

- `decision_wait`.
- `num_traces` and `expected_new_traces_per_sec`.
- Memory usage.
- Span arrival delay.
- Routing all spans with the same `TraceId` to the same sampler instance.
- Exporting after the decision.
- Behavior during pod rollouts or scaling.

Tail sampling may intentionally drop traces that do not match policies. If an error trace does not reach Jaeger, determine whether head sampling dropped it, it never reached the Collector, it arrived after the decision window, or tail policies dropped it.

### 5.5. Inconsistent Routing by TraceId

When tail sampling runs across multiple Collector replicas, all spans of a trace must be routed to the same sampler instance. A standard Kubernetes Service balancing connections does not automatically guarantee `TraceId` affinity for all requests/spans.

Use a load-balancing exporter or a routing tier that supports consistent hashing by `TraceId`. Test during scale up/down, rollouts, and pod restarts. If client spans go to replica A while server spans go to replica B, each sampler may see only part of the trace.

## 6. Exporter Queue, Retries, and Backpressure

After processors, the Collector exporter sends spans to Jaeger v2 or the next backend. This is where backlogs commonly build when storage is slow or endpoints are unavailable.

### 6.1. Sending Queue

The sending queue holds requests/batches awaiting export. The queue may reside in memory or use a storage extension for a persistent queue if supported by the exporter and distribution.

| Queue type | Advantages | Risks |
|---|---|---|
| In-memory queue | Fast, simple | Pending data lost on process restart/OOM |
| Persistent queue | Can retain requests across restarts if storage is durable | Requires volumes, capacity, permissions, and storage operations |
| No queue | Minimal state and low latency | Backend errors can cause immediate request failures |

A persistent queue only protects data that has been successfully enqueued. It does not recover spans dropped prior to the queue, undecided tail sampling state, or data that never reached the Collector.

### 6.2. Queue Full

If the exporter sends slower than data arrives, the queue grows. Upon reaching capacity, new requests may be refused or dropped depending on component/version/configuration.

Monitor:

- Queue size and capacity.
- Enqueue failed or refused counts.
- Exporter send failures.
- Retry counts.
- Backend request latency.
- Collector memory/disk usage.
- Queue storage errors.

Do not simply increase queue capacity. A larger queue helps absorb short bursts, but increases how long data sits waiting and the storage/memory capacity required. If the backend remains disconnected for a long period, the queue will still eventually fill.

### 6.3. Retry Window and Exponential Backoff

Retries help handle transient errors such as backend restarts or network interruptions. However, retries are bounded by timeouts, backoff, queue capacity, and process lifecycle. If the backend does not recover before the queue fills or data expires its retry budget, traces can be lost.

When tuning retries, review all of the following:

- Maximum retry elapsed time.
- Exponential backoff and jitter.
- Request timeout.
- Queue capacity.
- Backend recovery time.
- Persistent queue retention duration.
- Time horizon over which data remains valuable.

Infinite retries are impractical; they can hold backlogs indefinitely and prevent the system from recovering after a long outage.

### 6.4. Backpressure

Backpressure occurs when a downstream component cannot keep up with an upstream component. A Collector can receive more spans than it can export to Jaeger. Without a queue sized to absorb bursts or a load-shedding mechanism, data is refused or dropped.

Compare input rate against output rate and monitor queue growth. When the backend is slow, fix bottlenecks in storage/exporters rather than just scaling receiver replicas. If scaling the Collector, ensure routing and stateful processors remain correct.

## 7. Jaeger v2 Receiver and Pipeline

Jaeger v2 ingests OTLP via configured receivers and processes traces in its pipeline. Verify the exact distribution and configuration running, because Jaeger v2 is Collector-based but does not necessarily package every Contrib component.

### 7.1. Receiver and Endpoint

Confirm:

- OTLP gRPC and/or HTTP receivers are enabled.
- Kubernetes Service/ports point to the right receiver.
- TLS/authentication is correct.
- NetworkPolicy permits traffic from the Collector.
- Jaeger pod readiness reflects receiver readiness.
- Resource limits are adequate for ingestion.

A Running container does not guarantee the receiver has bound or the pipeline initialized cleanly. Inspect startup logs and health/readiness endpoints per your deployment configuration.

### 7.2. Processors in the Jaeger Pipeline

The pipeline may contain batch, memory limiter, filter, or other processors depending on the distribution. Each processor can affect data. Check the actual configuration to know:

- Which spans are kept.
- Which attributes are removed.
- Which processors can drop data.
- Processing order.
- Memory and batch limits.
- Which metrics/logs reflect dropped/refused data.

If an upstream Collector already performs tail sampling, do not apply another policy inside Jaeger without understanding the combined retention probability. Two-tier sampling can drastically reduce the rate of stored traces.

### 7.3. Storage Exporter and Write Path

Jaeger v2 sends data via the corresponding storage extension. The exporter can return errors when the backend is unavailable or rejects writes. Monitor exporter errors, queues, retries, and latency alongside the health of Elasticsearch/OpenSearch or other backends.

A receiver can return success to upstream after receiving spans while the downstream exporter is still retrying. Therefore, receiver success does not equate to completed storage writes.

## 8. Data Loss Points in Elasticsearch/OpenSearch

When Jaeger uses Elasticsearch/OpenSearch, data may fail to be written due to:

- Cluster health insufficient to accept writes.
- Primary shard unavailable.
- Disk watermark causing indices to turn read-only or blocking writes.
- Mapping conflicts or rejected documents.
- Bulk requests rejected because thread pool queues are full.
- Network timeouts or authentication failures.
- Incompatible index templates/mappings.
- Overload from shard relocation, recovery, or merges.
- Reached storage quotas or limits.

### 8.1. Checking Cluster and Shard Health

Example APIs:

~~~http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/shards?v
GET /_cat/indices?v
~~~

Check write rejections, bulk failures, and backend logs. Exact syntax and metrics depend on the Elasticsearch/OpenSearch version. Correlate the timestamps of exporter errors with times when the cluster experienced unavailable shards, disk watermarks, or node pressure.

### 8.2. Disk Watermark and Read-Only Indices

When disk usage crosses watermarks, the backend can restrict allocation or block writes to indices. The Jaeger exporter can receive errors even while the OTLP receiver continues operating.

Monitor disk usage, watermark state, index blocks, and write failures. Free up space following backend procedures, then verify that indices allow writes again. Do not delete critical trace indices just to free disk space without verified retention/backups.

### 8.3. Bulk Rejection and Overload

The exporter can send bulk writes. When backend thread pools or write queues are overloaded, some requests may be rejected. Check bulk responses, rejected counters, thread pool queues, and indexing latency.

Increasing bulk size can reduce overhead, but increases memory and processing time per request. Reducing bulk size can increase request rate. Tune based on load tests and backend documentation.

### 8.4. Mapping Conflicts and Schema Drift

Jaeger version, storage extension, and backend mappings must be compatible. Mapping conflicts can cause a subset of documents in a bulk request to be rejected. If the exporter only logs a generic bulk request failure, inspect item-level failure details and backend logs.

Do not modify production mappings ad hoc. Compare templates against the Jaeger version's schema, test migrations in staging, and back up before making changes.

## 9. Distinguishing Unsaved Data from Jaeger Query Errors

A trace may exist in storage yet not appear in Jaeger UI because:

- The time range does not cover the trace timestamp.
- Wrong service or operation selected.
- Search filters use unindexed attributes.
- Query service points to the wrong backend or index prefix.
- Index is closed, alias is missing, or mapping is mismatched.
- Retention already deleted older data.
- Trace was dropped by sampling and never stored.
- Query backend is slow or returning errors.

Verification procedure:

1. Record `TraceId` and timestamp from the application/test client.
2. Open Jaeger UI with a time range covering that timestamp.
3. Remove extra service/operation/tag filters.
4. Check Jaeger Query logs and storage connections.
5. Check index inventory and backend health.
6. If operationally permitted, verify documents/records in storage using the supported schema.
7. Compare against Collector exporter metrics and Jaeger storage write metrics/logs.

Do not query indices directly using an assumed schema or index patterns from older releases. Determine the actual schema of the deployment before using backend APIs.

## 10. Metrics and Logs to Pinpoint Data Loss

Monitor every stage rather than relying on a single aggregate dashboard. The OpenTelemetry Collector provides internal telemetry for receivers, processors, exporters, and queues. Metric names can vary by version, distribution, or configuration; check the actual telemetry endpoint and documentation for the running build.

Essential metric groups:

| Group | What to monitor | Anomaly indicators |
|---|---|---|
| SDK | Spans created/exported/dropped, queue utilization | Rising drops, low export rate |
| OTLP receiver | Accepted/refused requests or spans | Rising refusals, high receiver latency |
| Processor | Accepted/dropped spans, memory usage | Unexpected filter drops, memory limiter refusals |
| Tail sampling | Pending traces, kept/dropped, decision latency | Growing pending count, decisions before all spans arrive |
| Exporter | Sent/failed requests, queue size/capacity, retries | Growing queue, sustained send failures |
| Jaeger | Receiver/pipeline/exporter errors | Pipeline or storage export errors |
| Storage | Write rejections, shard health, disk usage | Bulk rejects, disk watermarks, unavailable shards |
| Query | Query errors/latency, index availability | Data may be stored but unqueryable |

### 10.1. Collector Internal Metrics

Depending on the Collector version, you may encounter metrics in these categories:

- Receiver accepted/refused spans.
- Processor accepted/refused/dropped spans.
- Exporter sent/failed spans.
- Exporter queue size/capacity.
- Process memory usage.
- Exporter enqueue failures.

Exact names may vary across Collector versions and telemetry stability levels. Do not hardcode a metric name before checking the Prometheus endpoint of the running binary.

### 10.2. Time-Based Log Correlation

When a gap in traces is detected:

1. Record the request timestamp and span-emitting service.
2. Search application logs around that timestamp.
3. Search Collector receiver/exporter errors at the same timestamp.
4. Search Jaeger receiver/storage errors.
5. Search Elasticsearch/OpenSearch rejections or shard events.
6. Cross-check rollouts/restarts/OOMKills and network changes.

If all errors start precisely at a Collector restart, examine queue persistence and tail sampling state. If errors begin when storage disk fills up, focus on the backend write path.

## 11. End-to-End Data Durability Testing

Pipeline durability cannot be proven merely by seeing a single trace appear in Jaeger. You must generate a workload with known counts and identifiers, then compare span counts across boundaries.

### 11.1. Designing the Test Workload

Use a test service that generates traces with:

- `TraceId` or test correlation ID recorded on the test harness side.
- Expected number of spans per trace.
- Stable service and operation names.
- Both successful traces and error traces.
- Concurrent requests to generate load.
- Start/end timestamps.

If sampling is used, document the sampling policy and expected count of selected traces. Do not compare generated request counts against trace counts in Jaeger while ignoring sampling.

### 11.2. Stage-by-Stage Count Reconciliation

Example reconciliation table:

| Measurement point | Expected count | Observed count |
|---|---:|---:|
| Spans created in test harness | 10,000 | Recorded from workload |
| Spans selected by SDK for export | Per sampling policy | SDK diagnostics |
| Spans accepted by Collector receiver | Equals spans reaching receiver | Receiver metrics |
| Spans after processors | After filter/sampling policy | Processor metrics |
| Spans successfully sent by exporter | Per queue/retry outcome | Exporter metrics |
| Spans written by Jaeger storage | Per backend write outcome | Storage/backend evidence |
| Queryable traces | Per sampling and retention | Jaeger Query/UI |

Counts across stages can differ due to sampling, filtering, batching, retries, and trace grouping. Always compare in matching units: spans to spans, traces to traces, requests to requests. Since one trace contains multiple spans, trace counts cannot be compared directly to span counts.

### 11.3. Controlled Failure Testing

In staging:

- Briefly pause the Jaeger receiver.
- Induce a network interruption between Collector and Jaeger.
- Slow down the backend to observe queue growth.
- Restart the Collector while the queue holds data.
- Restart the application while the SDK holds spans awaiting export.
- Generate a short burst exceeding normal throughput.
- Test tail sampling policies with late-arriving spans.
- Test storage when disk approaches warning thresholds.

Each test must define beforehand what data loss is acceptable, how recovery works, and stop criteria. Never inject intentional faults in production without a controlled plan and operational approval.

### 11.4. Evaluation Criteria

A test run should record:

- Rates of spans/traces created, sampled, received, exported, and queryable.
- Counts of drops/refusals/retries.
- Queue high-water mark and backlog drain time.
- Recovery time after the backend resumes operation.
- Data lost during restarts/OOMs or rollouts.
- Ability to distinguish intentional drops from unintended drops.
- Restore/replay results if a persistent queue or Kafka buffer is present.

Equal counts across every stage are not required when sampling/filtering is enabled. The requirement is that every discrepancy is explainable and matches policy.

## 12. Improving Data Durability in Kubernetes

### 12.1. Graceful Shutdown

Configure applications and Collectors to handle SIGTERM, stop accepting new work, flush data, and exit within the termination grace period. Ensure readiness transitions to not-ready before the pod terminates to reduce incoming requests.

If flushing takes longer than the grace period, Kubernetes may kill the process before completion. Monitor shutdown logs and pending span counts on stop.

### 12.2. Persistent Queue

If the exporter supports a persistent queue and an appropriate storage extension, mount a persistent volume for the queue. Confirm:

- Items are enqueued before the process acknowledges receipt.
- The volume survives pod restarts/rescheduling.
- Only one writer uses the queue if required by the backend.
- Volume capacity is sufficient for the target outage duration.
- Permissions and the filesystem operate reliably.
- Alerts exist when queue storage nears capacity.

A persistent queue improves recoverability, but is not a long-term trace storage system. Queues can still fill up, suffer volume corruption, or expire data per policy.

### 12.3. Replicas and Stateful Processors

Scaling Collector replicas increases throughput, but stateful processors such as tail sampling or servicegraph require appropriate routing and state management. A Service performing random load balancing can send spans of the same `TraceId` to multiple replicas.

Use consistent routing by `TraceId` when traces must converge on a single sampler. Verify behavior during rollouts and hash ring changes. Do not simply add replicas to resolve a backlog if the issue is improperly partitioned state.

### 12.4. Resource Requests and Limits

Collectors need CPU, memory, and disk sized for peak ingestion. Memory limits set too low cause OOMKills; limits set too high can cause node pressure. Set requests based on measured load and monitor throttling, GC, RSS, and restart counts.

The storage backend also needs capacity for shard allocation, indexing, merges, and snapshots. A durable Collector queue does not help if the backend runs out of disk space for an extended period.

## 13. Investigation Checklist When a Trace Disappears

Follow sequentially from source to destination:

1. **Application:** is the operation instrumented and is the span ended?
2. **Sampling:** did the SDK select the trace for export?
3. **SDK queue:** are spans dropped or is the queue full?
4. **Exporter:** are endpoint, protocol, TLS, authentication, and timeouts correct?
5. **Network:** are DNS, Service endpoints, NetworkPolicies, and proxies functioning?
6. **Collector receiver:** did the receiver accept or refuse?
7. **Processors:** did filter, memory limiter, or tail sampling drop the data?
8. **Routing:** did spans sharing the same `TraceId` reach the right tail sampler?
9. **Exporter queue:** does the queue have capacity and are retries active?
10. **Jaeger receiver:** did Jaeger v2 receive OTLP?
11. **Jaeger pipeline:** did processors or exporters error/drop?
12. **Storage:** did the backend experience write rejections, disk watermarks, or mapping conflicts?
13. **Query:** are time range, service, filters, and index path correct?
14. **Retention:** has the trace expired or has the index been deleted?

Once you pinpoint the first stage with an unexplained discrepancy, focus on that stage and the next one. Avoid changing sampling, queues, and storage all at once, as that destroys the ability to identify the root cause.

## 14. Symptom and Root-Cause Matrix

| Symptom | First place to check | Supporting data |
|---|---|---|
| No traces from one service | Instrumentation, SDK init, sampler | SDK logs, spans created/exported |
| Trace missing some spans | Context propagation, span limits, processor filters | Trace tree, dropped counts |
| Traces lost only on app restart | SDK batch queue and shutdown | Shutdown logs, flush results |
| Traces lost on Collector restart | Memory queue, persistent queue, tail sampler state | Queue metrics, pod events |
| Traces lost during backend outage | Exporter retries and queue capacity | Send failures, queue fullness |
| Error traces not retained | Head/tail sampling policy | Sampling decision and trace context |
| Missing only client or server side | Routing, propagation, instrumentation | `TraceId`, `SpanKind`, peer attributes |
| Jaeger receives but storage lacks data | Jaeger storage exporter and backend | Exporter errors, bulk rejections |
| Trace in storage but UI shows nothing | Query path, index, filters, time range | Query logs, index inventory |
| Traces lost during high-load bursts | CPU/memory, queue, receiver refusals | Resource metrics, dropped/refused |
| Traces disappear after several days | Retention/TTL | Lifecycle policy, index deletion |
| Fewer traces than requests | Sampling and spans-per-request | Sampling rate, test harness counts |

## 15. Durable Pipeline Design Principles

- Document the path and acknowledgement boundaries from SDK to storage.
- Use consistent parent-based sampling across services.
- Distinguish intentional sampling from unintended drops/refusals.
- Size queues for bursts and target backend outage durations.
- Monitor queue utilization, retries, and exporter failures.
- Use a persistent queue when data must survive restarts and components support it.
- Configure graceful shutdown for both applications and Collectors.
- Ensure OTLP endpoint, protocol, TLS, and authentication are correct.
- Set memory limiter and resource limits based on measured load.
- Do not filter sensitive data with overly broad rules that drop needed spans.
- Route by `TraceId` when using multi-replica tail sampling.
- Monitor backend write rejections, disk watermarks, and shard health.
- Test the query path separately from the write path.
- Test outages, restarts, overloads, and restores in staging.
- Document sampling policies, retention, and every point where data can be dropped.

## 16. Completion Checklist

- [ ] Can diagram the path from SDK to Jaeger storage.
- [ ] Distinguish not sampled, filtered, dropped, rejected, queued, and stored.
- [ ] Verify instrumentation and span lifecycle.
- [ ] Understand head sampling and its impact on data never reaching the Collector.
- [ ] Check `BatchSpanProcessor` queue and dropped spans.
- [ ] Configure `forceFlush`/shutdown and Kubernetes termination grace period.
- [ ] Confirm OTLP protocol, endpoint, port, TLS, and authentication.
- [ ] Check receiver accepted/refused spans in the Collector.
- [ ] Check filter, memory limiter, and tail sampling processors.
- [ ] Route all spans sharing a `TraceId` to the same tail sampler when needed.
- [ ] Monitor exporter queue, retries, and send failures.
- [ ] Confirm Jaeger v2 receiver/pipeline and storage exporter are working.
- [ ] Check Elasticsearch/OpenSearch write rejections, shards, and disk.
- [ ] Distinguish storage writes from query visibility.
- [ ] Reconcile counts in matching units (spans/traces/requests).
- [ ] Have tested outages/restarts/overloads in staging.
- [ ] Have a persistent queue or suitable buffer if durability requires it.
- [ ] Have dashboards and alerts for every critical stage.

## References

- [OpenTelemetry — Collector resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry — Trace SDK sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling)
- [OpenTelemetry — OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry — Trace data model](https://opentelemetry.io/docs/specs/otel/trace/data-model/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Elasticsearch — Index and shard allocation](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-modules-allocation.html)
- [OpenSearch — Cluster health](https://opensearch.org/docs/latest/api-reference/cluster-api/cluster-health/)
- [Kubernetes — Pod lifecycle and termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
