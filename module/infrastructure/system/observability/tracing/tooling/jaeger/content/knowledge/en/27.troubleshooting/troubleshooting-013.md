# Using Metrics, Logs, the Debug Exporter, and Synthetic Data to Pinpoint the Failing Hop

When traces do not appear in Jaeger, the fault may lie in the application, OTLP receiver, processors, exporter queue, storage backend, or Query service. Checking only the Jaeger UI is insufficient to tell where traces were dropped. The reliable diagnostic approach follows the exact same data across every pipeline boundary by combining internal metrics, contextual logs, the debug exporter, and a synthetic trace with a known identifier.

Jaeger v2 builds on the OpenTelemetry Collector architecture. Accordingly, you must inspect both Collector process health and individual receiver, processor, exporter, and storage/query component behaviors. A synthetic trace validates the path under controlled conditions; metrics reveal trends and volumes; logs explain specific errors; and the debug exporter reveals actual telemetry payloads at a chosen pipeline point.

## 1. Map the Trace Path Before Investigating

Start with a diagram of the running pipeline rather than relying on configs from another environment. A typical flow:

~~~text
Application / OpenTelemetry SDK
          |
          | OTLP gRPC or HTTP
          v
       Receiver
          |
          v
       Processor
          |
          v
    Exporter queue
          |
          v
    Storage exporter
          |
          v
 Trace storage backend
          |
          v
      Query service
          |
          v
       Jaeger UI
~~~

Deployments may include multiple receivers, processors, exporters, or pipelines—plus intermediate Collectors, Kafka, tail sampling, batch processors, auth gateways, or storage proxies. Map the exact active hops and record endpoints, protocols, ports, workloads, and owners for every segment.

At each boundary, ask:

- Did data reach the component?
- Did the component accept the data?
- Did any processor filter or transform the data?
- Did the exporter enqueue and send the data?
- Did the backend acknowledge writes?
- Can the Query service read the written data?

Do not start by cranking log levels to debug system-wide. Identify the suspect boundary first to reduce debug noise and isolate faster.

## 2. Use Metrics to Find the First Abnormal Hop

Collector/Jaeger internal metrics reveal volume and processing status across components. Depending on version and distribution, metric names vary; common names in the OpenTelemetry Collector include:

| Group | Common metric | Meaning |
|---|---|---|
| Receiver | `otelcol_receiver_accepted_spans` | Spans accepted by receiver |
| Receiver | `otelcol_receiver_refused_spans` | Spans refused by receiver |
| Processor | `otelcol_processor_accepted_spans` | Spans accepted by processor |
| Processor | `otelcol_processor_refused_spans` | Spans refused by processor |
| Exporter | `otelcol_exporter_sent_spans` | Spans successfully sent by exporter |
| Exporter | `otelcol_exporter_send_failed_spans` | Spans failing export |
| Queue | `otelcol_exporter_queue_size` | Items waiting in queue |
| Queue | `otelcol_exporter_queue_capacity` | Queue capacity if exposed |

These are reference names, not a guarantee every Jaeger v2 binary exposes all of them. Some components emit no dedicated metrics, and metric names, units, or labels can change between releases. Inspect the live metrics endpoint and docs for your exact Collector distribution before building dashboards or alerts.

Compare counter growth rates over the same time window. For example, steady `receiver_accepted` growth paired with flat `exporter_sent` and rising `exporter_send_failed` points after the receiver. Rising `receiver_refused` points to protocol, auth, payloads, rate limits, or downstream health propagating backpressure upstream.

Do not compare raw counter totals across Pods without accounting for restarts and replicas. Use `rate`/`increase` per instance, then aggregate by pipeline/component appropriately.

## 3. Interpret Metrics Hop by Hop

Common interpretation patterns:

| Observation | Suspect hop | Next step |
|---|---|---|
| Zero `receiver_accepted` | Application, routing, or receiver | Check endpoints, protocols, TLS/auth, and client exports |
| `receiver_refused` rises | Receiver or downstream backpressure | Read receiver logs, request errors, and downstream health |
| `receiver_accepted` rises, `processor_refused` rises | Processors/filters | Check sampling, filters, transforms, and memory limiter |
| `processor_accepted` rises, `exporter_sent` flat | Queues/exporters | Check queues, consumers, retries, and backend |
| `exporter_send_failed` rises | Storage/network/auth | Read exporter error logs and inspect backend |
| `queue_size` climbs steadily | Workers cannot keep up with ingest | Inspect backend latency, consumer throughput, and capacity |
| `exporter_sent` rises, Query sees nothing | Storage visibility or Query | Get-by-ID, search filters, indexes/aliases, tenants, and retention |
| Synthetic trace passes yet app traces miss | SDK/instrumentation/propagation/sampling | Inspect app exporters, context propagation, and sampling |

Metrics tell you where to look, not why it failed. For example, rising `exporter_send_failed` could mean timeouts, TLS, HTTP 401/403, mapping conflicts, or backend overload. Pair metrics with logs from the same timestamp.

## 4. Use Structured Logs to Pinpoint Specific Errors

Logs should identify component, operation, endpoint, and error type. When investigating, filter by:

- Timestamp and Pod/instance.
- Component name: receiver, processor, exporter, or extension.
- Pipeline and exporter name.
- Trace ID or request ID if logged.
- Error type, status code, and retry attempt.
- Backend endpoint/hostname, without logging credentials.
- Restart, shutdown, and queue recovery events.

Common error classes to recognize:

| Log or error | Possible meaning | Check |
|---|---|---|
| `Connection refused` | Destination not listening or wrong port | Service endpoints, listeners, and `targetPort` |
| `Deadline exceeded`/timeout | Slow backend or network | Latency, firewalls, deadlines, and capacity |
| `Unauthenticated`/401 | Invalid credentials or token | Secrets, token expiry, audience, and auth config |
| `Permission denied`/403 | Principal lacks permissions | Backend roles, index permissions, or ACLs |
| TLS handshake/`x509` | Wrong CA, SAN, hostname, or certificate | Trust bundles and certificate chains |
| `Queue full` | Exporter cannot enqueue more data | Worker throughput, backend, and queue capacity |
| Mapping/parsing error | Incompatible document or field | Backend mappings and span attributes |
| Component not found/unknown type | Distribution lacks component or wrong type | Build manifest and component registry |

Do not treat every export error as a network fault. An HTTP 403 proves the request reached the backend yet authorization blocked the action. A mapping error typically requires fixing schemas or data; infinite retries will not solve it.

## 5. Enable the Debug Exporter at the Exact Observation Point

The `debug` exporter prints telemetry passing through the point where it is wired. This directly verifies whether spans survived receivers/processors and whether fields remain intact.

In Collector config, `debug` is typically declared under `exporters` and attached to the traces pipeline as an extra branch. Conceptual example:

~~~yaml
exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [trace_storage, debug]
~~~

This example illustrates wiring position only. Exact syntax, verbosity options, and component types must be checked against the OpenTelemetry Collector version packaged in your Jaeger v2 distribution. Never assume every binary includes `debug` or shares the same config schema.

When `debug` sits after `batch`, printed output reflects data post-batching. To inspect before filters or transforms, place an observation branch at that spot in a test pipeline. Fanning out to both storage and debug preserves delivery while adding processing cost.

The `debug` exporter does not replace the storage exporter. It does not prove data was durably persisted or can be read by the Query service.

## 6. Place the Debug Exporter at the Right Position

Placement dictates which stage you observe:

~~~text
OTLP receiver
     |
     +----> Debug exporter A (if pipeline supports branching here)
     |
     v
Processor / sampling / transform
     |
     +----> Debug exporter B
     |
     v
Storage exporter
~~~

If debug output shows the trace while storage does not, the receiver and upstream pipeline likely work; focus on the storage exporter, queues, backend, and query path.

If debug output lacks the trace while `receiver_accepted` rises, check processors after the receiver, pipeline routing, sampling/filtering, and debug exporter placement. Do not conclude the receiver dropped traces based solely on a debug exporter placed downstream of a dropping processor.

If the debug exporter prints only partial spans, check verbosity, batching, and log truncation limits. Never rely on truncated logs to claim spans were lost.

## 7. Protect Sensitive Data When Enabling Debug

Spans can hold URLs, user identifiers, SQL statements, exception messages, request metadata, or business data. Detailed debug exporter output can write those fields into logs.

Before enabling:

- Use staging or a canary workload with synthetic data.
- Time-box how long debug stays enabled.
- Enable only on the exact pipeline/component under inspection.
- Limit trace counts and send rates.
- Check log read permissions and log backend retention.
- Avoid sending sensitive payloads into debug logs.
- Disable the debug exporter and revoke temporary log access once investigation ends.

Do not leave detailed debug enabled across all of production for extended periods. Log volume can spike, fill disks, or slow pipelines, while sensitive data gets copied to broader log stores.

## 8. Build a Synthetic Trace with Known Identifiers

A synthetic trace is an operator-generated test trace with known trace ID, span IDs, service name, and attributes. It tests the pipeline independently of real application traffic.

A useful fixture includes:

- One root/server span.
- One child/client or internal span.
- Recorded trace ID and span IDs.
- Explicit parent span ID.
- Service/resource attributes such as `service.name`.
- Timestamps falling within the planned query window.
- A unique marker attribute, such as `test.run_id`.
- Status and events if needed for verification.
- A fresh trace ID per run to avoid overwrites or confusion.

Do not reuse fixed trace IDs repeatedly against storage backends whose adapters upsert or overwrite by ID. Mint a new ID per run and save fixture manifests safely so you can query them back.

## 9. Send Synthetic Data Through the Exact Ingest Path

A synthetic trace is valuable only if it traverses the same endpoint, protocol, authentication, and pipeline as the workload under test. Sending directly to storage or another Collector fails to test Jaeger's actual receiver and routing.

Ways to generate test data:

- Use a small OpenTelemetry SDK script creating spans and exporting over OTLP.
- Use a telemetry generator compatible with Collector/OTLP.
- Use an instrumented test app with marker attributes.
- Send OTLP fixtures via a test tool supporting the exact protocol.

For generator tools, check `--help` on your exact version for flags, endpoints, protocols, and TLS options. Do not copy commands from other versions and mistake CLI errors for Jaeger errors.

Ensure tests hit the exact OTLP gRPC or HTTP endpoint, TLS/auth, and namespace/network path as real apps. Record send timestamp, trace ID, span count, and client response.

## 10. Use Synthetic Traces to Check Every Boundary

After sending the fixture, verify in sequence:

1. Client export returns expected success.
2. Receiver accepted counter increments appropriately.
3. Receiver logs show no refused/error entries.
4. Debug exporter after receiver prints the trace ID.
5. Debug exporter after processors still shows expected spans.
6. Exporter queue accepts items and workers process them.
7. Exporter sent climbs without abnormal send failures.
8. Storage backend confirms writes.
9. Query service retrieves the trace via get-by-ID.
10. Searching by service/time/marker attribute finds the trace if attributes are indexed.

Each step checks a boundary. If step 4 has the trace yet step 5 does not, the fault sits in processors or routing between those points. If step 7 succeeds yet step 9 fails, check storage visibility and the Query service instead of modifying the SDK.

Counters may not increment identically to sent span counts due to batching, retries, sampling, and metric units. Compare over matching intervals with exact metric semantics in mind.

## 11. Separate Ingest Failures from Query Failures

Applications can export cleanly while operators see nothing in the UI. Split into two questions:

- Ingest path: did the receiver take it, pipeline process it, and storage exporter write it?
- Query path: is the Query service reading the right backend, tenant, index pattern, and time range?

Use the fixture trace ID for a get-by-ID call first. If get-by-ID works while search returns nothing, investigate time ranges, service metadata, index mappings, aliases, and attribute indexability.

If get-by-ID fails too, check storage write logs, exporter outcomes, refresh/indexing delays, retention, and tenant context. Fresh traces may need a short visibility window before becoming searchable; distinguish write acknowledgement from search visibility.

## 12. Read Storage Backend Logs and Metrics

When exporters send requests yet traces do not persist, backends can reject at the request level or per item in bulk calls.

For OpenSearch/Elasticsearch, inspect:

- Authentication and authorization responses.
- Per-item bulk request errors.
- Mapping conflicts or field type mismatches.
- Missing indexes/aliases or insufficient permissions.
- Cluster health, shard allocation, and disk watermarks.
- Rejected requests, thread pool queues, and heap pressure.
- Refresh intervals and search visibility.
- Lifecycle policies deleting indexes prematurely.

For other backends, find equivalent signals for write rejections, transaction failures, quotas, throttling, and read visibility. A successful bulk HTTP status does not mean every item persisted; inspect item-level outcomes if exposed by the adapter/backend.

## 13. Check Queues, Retries, and Backpressure

Steadily climbing queues show ingest rates exceed what exporter workers can send to the backend. Inspect:

- Queue size and capacity.
- Active consumers/workers.
- Export duration and backend latency.
- Retry counts and retry exhaustion.
- Enqueue failures or queue-full events.
- Process memory/disk for persistent queues.
- Kafka consumer lag if Kafka sits in the pipeline.

With in-memory queues, restarts discard queued items. Persistent queues can recover backlogs if storage extensions and volumes work cleanly, though disks, checkpoints, and recovery logs still require checks.

Never grow queue capacities infinitely. When backends lack throughput, larger queues only postpone failure and can exhaust RAM/disk. Fix the backend bottleneck or throttle ingest cleanly.

## 14. Check Sampling and Processors

Processors can drop or alter data per config. When synthetic traces vanish after a processor:

- Inspect filter conditions and attribute keys.
- Confirm resource attributes carry the expected names and types.
- Check sampling decisions and processor ordering.
- Confirm batch processors are not merely buffering waiting to flush.
- Inspect memory limiters and refused telemetry.
- Confirm pipeline connectors/receivers/exporters are wired properly.
- Compare debug output before and after the processor if possible.

Tail sampling needs time to gather a trace's spans before deciding to keep or drop. Checking immediately after sending the root span may catch traces before export. Wait past the decision wait/flush window before concluding data loss.

If filters key on `service.name` while resource attributes are missing or mis-scoped, traces drop unexpectedly. Use synthetic fixtures with explicit resource and span attributes to separate config bugs from instrumentation bugs.

## 15. Check Application Code and Context Propagation

If synthetic traces traverse the pipeline cleanly while real app traces miss spans or split into multiple traces, look inside the applications:

- SDK exporter misconfigured or failing to flush on shutdown.
- SDK sampling dropping traces before export.
- Parent context not injected/extracted over HTTP, gRPC, or messaging.
- Services using separate tracer providers or missing instrumentation.
- SDK batch processors failing to flush on process exit.
- Wrong OTLP endpoint or TLS/auth on specific services.
- Inconsistent resource attributes or `service.name`.

Correlate the exact same request across app logs and traces. If logs hold a trace ID yet Jaeger misses it, run get-by-ID with that ID and check SDK exporter metrics. If trace IDs change across services, inspect propagation headers and context extraction.

## 16. A Compact Diagnostic Decision Tree

~~~text
Did synthetic trace send?
          |
          No
          |
  Check client/SDK,
  endpoint, and auth

         Yes
          |
Did receiver accepted rise?
      /         \
    No          Yes
     |           |
Receiver logs   Debug output after processor?
protocol/auth      /          \
                  No          Yes
                   |           |
              Processors/   Exporter sent?
              routing        /         \
                            No         Yes
                             |          |
                       Queue/export   Query get-by-ID?
                       logs            /         \
                                      No         Yes
                                       |          |
                                   Storage     Search filters,
                                   write       visibility,
                                   backend     and UI
~~~

This tree is a scoping aid, not a substitute for inspecting individual components. Multi-branch pipelines or queues make boundaries less strictly linear; adapt using your deployment's actual diagram.

## 17. Investigation Runbook Using One Trace ID

A consistent runbook keeps investigators aligned:

1. Record incident ID, UTC timestamp, and affected service.
2. Grab a trace ID from logs or emit a fresh synthetic trace.
3. Identify the endpoint/protocol and pipeline traversed by the trace.
4. Check receiver accepted/refused within the send window.
5. Read receiver logs by Pod and component.
6. Inspect debug output after receiver and processors if needed.
7. Compare exporter queue, retry, sent, and failed counters.
8. Check backend write outcomes and item-level failures.
9. Call Query get-by-ID.
10. If get-by-ID succeeds, inspect search filters and the UI.
11. Document the first hop showing abnormal evidence.
12. Turn off the debug exporter or lower log levels once sufficient evidence is gathered.

Log trace IDs, timestamps, Pods, components, metric queries, and error codes in the incident record. Avoid pasting full span payloads or credentials into tickets unnecessarily.

## 18. Common Faults and Actions

| Symptom | Suspect hop | Action |
|---|---|---|
| Zero receiver metrics | Client/routing/receiver | Check endpoints, protocols, DNS, TLS, and auth |
| `receiver_refused` rises | Receiver/backpressure | Read error logs, rate limits, and downstream status |
| Debug after receiver works, missing after processor | Processor | Check filters, sampling, transforms, and memory limiter |
| Queue climbs, `exporter_sent` flat | Queue/workers/backend | Check workers, retries, and storage latency |
| `exporter_send_failed` rises | Exporter/backend | Separate timeouts, 401/403, TLS, and mappings |
| `exporter_sent` rises, get-by-ID misses | Storage/query path | Check backend writes, indexes, tenants, and visibility |
| Get-by-ID works, search empty | Query filters/indexes | Check service, time range, mappings, and searchable attributes |
| Synthetic trace works, app traces missing | SDK/propagation | Check sampling, flushing, and context propagation |
| Restarts discard queued traces | In-memory queue | Verify persistent queues and recovery |
| Excessive debug logs or exposed data | Debug configuration | Disable exporter, reduce verbosity, audit log retention/access |

## 19. Best Practices

- Map the active pipeline and identify every boundary before changing settings.
- Use metrics to locate the first abnormal component; use logs to pinpoint specific faults.
- Verify metric names and schemas against your exact Jaeger v2/Collector distribution.
- Mint synthetic traces with fresh IDs, clear service names, and marker attributes.
- Route synthetic data over the exact OTLP endpoint, TLS/auth, and network path used by apps.
- Place temporary debug exporters right where observation is needed; verify binary support first.
- Time-box detailed debug verbosity and shield logs from sensitive data.
- Compare counters across matching intervals, instances, and units—accounting for batches, retries, and sampling.
- Test storage writes and Query reads independently.
- Separate write success, search visibility, and retention.
- For queues, monitor occupancy, capacity, retries, and backend throughput.
- Disable debug exporters and restore configs after investigation.
- Save trace IDs, metric queries, and log evidence so diagnostics remain reproducible.

## 20. Summary

Pinpointing failing hops in Jaeger v2 combines three evidence sources. Metrics show where volumes and errors shift; logs reveal what each component stumbled on; the debug exporter exposes actual spans at a chosen pipeline point. Synthetic traces with known identifiers test ingest and query paths independently of live app traffic.

Walk from receivers through processors, queues/exporters, storage, and the Query service. Locate the first boundary where data vanishes or errors climb. If traces persisted yet remain unsearchable, inspect indexes, refreshes, filters, tenants, and retention. If synthetic traces succeed while app traces fail, return focus to SDKs, sampling, and context propagation. Keep debug scoped tightly, time-boxed, and disable it once evidence is captured.
