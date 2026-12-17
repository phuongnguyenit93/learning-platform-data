# Clock Skew, Late-Arriving Spans, and Abnormal Time Displays

When viewing traces in Jaeger v2, spans can appear before their parent span, fall outside the request's time window, or show negative durations and confusing timelines. One common cause is clock skew: clocks on the hosts generating spans do not match real wall-clock time. Another cause is late-arriving spans: span timestamps may be accurate, yet data reaches the Collector, storage, or Query service after a delay. These two issues look similar in the UI yet require different diagnostics.

Jaeger displays the timestamps recorded inside each span. In OpenTelemetry, span start and end times are represented in Unix epoch time; parent-child relationships are determined by trace ID and span ID, not by comparing clocks between two machines. Therefore, clock skew can make a timeline look as though a child ran before its parent even when actual execution order was right. Late-arriving spans instead relate to batching, retries, queues, network, tail sampling, or storage visibility. Inspect timestamps, ingest times, and data paths separately before adjusting clocks or pipelines.

## 1. How Are Span Timestamps Interpreted?

A span typically contains:

- Trace ID: identifies the trace.
- Span ID: identifies the span.
- Parent Span ID: references the parent span if present.
- Start timestamp: start time in Unix epoch.
- End timestamp: end time in Unix epoch.
- Events: events occurring during the span, each with a timestamp.
- Attributes and status: context and outcome of the operation.

Duration is calculated as end time minus start time. In OpenTelemetry, canonical timestamps are represented in Unix epoch nanoseconds. This is real wall-clock time, not a process-local monotonic counter. SDKs may use internal monotonic clocks to measure duration, yet exported data still needs timestamps comparable across systems.

Example span:

~~~text
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
span_id:  00f067aa0ba902b7
parent:   7a1c9e8d5f001234
start:    2026-12-08T10:15:30.100Z
end:      2026-12-08T10:15:30.450Z
duration: 350 ms
~~~

A span's timestamp is when the event happened according to the host creating that span. It is not when the Collector received the span, when the exporter wrote to storage, or when a user opened the Jaeger UI.

## 2. Distinguish Clock Skew from Late-Arriving Spans

Both issues can occur simultaneously, yet their underlying manifestations differ:

| Phenomenon | Clock skew | Late-arriving span |
|---|---|---|
| Core issue | Clocks of span-producing hosts diverge | Data takes time to reach the pipeline/storage |
| Span timestamps | May be wrong relative to real time | May be completely accurate |
| Ingest time | May be normal | Noticeably later than event time |
| Parent/child on timeline | May overlap or appear inverted | May miss spans initially, then complete later |
| Causes | NTP/chrony, VM pause, host clock drift, time config | Batching, retries, queues, network, Kafka, tail sampling, storage |
| Resolution | Synchronize clocks and verify timestamps | Restore throughput, queues, export, or storage visibility |

Do not adjust clocks simply because spans were stored late. Likewise, do not increase batch timeouts to fix a child span whose timestamp sits before its parent due to host clock drift.

## 3. How Clock Skew Distorts Timelines

Suppose Service A creates a parent span on a node whose clock runs 250 ms slow. Service B creates a child span on a node whose clock runs 180 ms fast. Comparing timestamps, the child appears to start over 400 ms before the parent even though the call actually happened after the parent began.

~~~text
Real time:
Service A parent:  |-------------------------------|
Service B child:        |-------------|

Span timestamps recorded when clocks diverge:
Service A parent:       |---------------------------|
Service B child: |-------------|
                    ^
                    child appears to start before parent
~~~

Common signs:

- Child span starts before parent span.
- Child span ends after parent even though parent waited for child completion.
- Spans from one service always shift in the same direction relative to another service.
- A single span's duration looks reasonable, yet timing between two hosts is abnormal.
- Event timestamps fall outside the span's start/end bounds.

Clock skew does not necessarily corrupt an individual span's duration if the SDK measures duration via an internal monotonic clock and records appropriate timestamps. However, absolute timestamps and cross-host comparisons remain skewed. If spans are created manually with application-supplied start/end timestamps, negative or abnormal durations can appear directly.

## 4. Different Timezones Are Not Clock Skew

Unix epoch represents an absolute instant in time. One host displaying UTC and another displaying UTC+7 still share the exact same epoch timestamp. Different timezones mainly affect how logs or UIs format time, not the stored instant itself.

Distinguish:

- **Timezone:** local time display formatting rule.
- **Clock offset:** system clock running ahead or behind a reference time source.
- **Clock drift:** offset changing over time due to oscillator variance or unstable sync.
- **Timestamp conversion bug:** application misconverting seconds, milliseconds, microseconds, or nanoseconds.

For example, taking a Unix timestamp in milliseconds and interpreting it as nanoseconds shifts timestamps by orders of magnitude. Changing a container's timezone will not fix a timestamp unit bug.

## 5. Sources of Clock Skew in Distributed Environments

Common causes:

- NTP client not running or unable to reach time servers.
- Nodes using different NTP sources or misconfigured servers.
- VMs experiencing suspend/resume, snapshot/restore, or hypervisor clock issues.
- Newly booted nodes that have not synchronized time yet.
- Container images or applications misinterpreting timezones/timestamps.
- Host clocks adjusted manually.
- Legacy devices or systems relying on independent time sources.
- Workloads spanning regions with differing time-sync quality.

In Kubernetes, standard containers share the node kernel's clock. Changing a container's timezone does not synchronize the node clock. Therefore, when multiple Pods on one node have consistent timestamps while Pods on another node skew, inspect the node and virtualization layer before changing application configs.

## 6. Checking Time Synchronization on Nodes

On Linux, common tools include `chrony`, `timedatectl`, or the OS NTP client. Example:

~~~bash
timedatectl status
chronyc tracking
chronyc sources -v
~~~

Details to inspect:

- Whether `System clock synchronized` reports synchronized.
- Whether the NTP service is active.
- System time offset and root dispersion.
- Whether selected time sources are reachable and stable.
- Stratum and leap indicator status.
- Whether offset grows steadily or jumps abruptly.

Exact field names and formatting vary by OS version and time daemon. Run commands on nodes using approved administrative workflows; you do not need to run them inside every container. In managed Kubernetes services, check provider-managed time synchronization and supported node diagnostics.

Never perform manual time jumps on production nodes just to tidy up traces. Sudden clock steps can disrupt TLS, leases, schedulers, databases, token expiry, and other applications. Restore sync per infrastructure NTP/chrony policies.

## 7. Required Accuracy and Time Sources

NTP typically suffices for most general observability workloads when nodes are properly configured and monitored. Workloads requiring higher precision may use PTP or dedicated managed time services.

Choose sync targets based on:

- The smallest latency you intend to analyze.
- Number of hosts/regions participating in a trace.
- Regulatory or audit requirements on timestamps.
- Network and infrastructure capabilities.
- Acceptable error margins in dashboards and alerts.

Do not demand nanosecond clock accuracy merely because OpenTelemetry encodes timestamps in nanoseconds. Representation resolution does not equal physical clock precision. Measure actual clock offsets and set sync goals suited to the latencies you observe.

## 8. What Is a Late-Arriving Span?

A late-arriving span is a span whose event time belongs to an earlier interval yet is received or persisted by the pipeline after other spans in the same trace. This can cause the Query service to return an incomplete trace on an initial query, then a fuller trace once remaining spans hit storage.

Example:

~~~text
10:00:00.000  SDK creates span A
10:00:00.020  SDK creates span B
10:00:00.100  Collector receives span A
10:00:00.120  Collector receives span B
10:00:00.150  Exporter writes span A
10:00:05.000  Exporter writes span B after retries
~~~

Span B's timestamp may still be `10:00:00.020`. Only when data arrived and was stored was delayed. Querying at `10:00:01` shows only span A; after `10:00:05`, span B appears.

Late arrival is usually a pipeline delivery or visibility issue, not a clock fault.

## 9. Causes of Late-Arriving Spans

### SDK and Application

- Batch span processor waits for a full batch or export timeout.
- Exporter retries because the receiver was temporarily unavailable.
- Application fails to call flush/shutdown properly on exit.
- Process is killed before buffers export.
- Export thread or event loop is blocked.

### Collector and Jaeger Pipeline

- Batch processor buffers spans until batch size or timeout is reached.
- Memory limiter introduces backpressure.
- Exporter retries while storage is unavailable.
- Persistent queue or in-memory queue is draining a backlog.
- Tail sampling waits for the decision window.
- Filters or routing send data down different pipelines.

### Infrastructure and Storage

- Network latency, packet loss, or intermittent DNS.
- Slow Kafka brokers or high consumer lag.
- Rising storage write latency.
- Backend index/refresh delay keeping data from becoming query-visible.
- Query service reading from out-of-sync replicas or partitions.
- Resource saturation slowing worker processing.

During diagnosis, pinpoint which boundary delayed the span: SDK export, receiver accepted, processor output, exporter send, Kafka produce/consume, storage write, or Query visibility.

## 10. Batching and Retries Create Intentional Delay

The batch processor groups spans before sending to reduce request counts and boost efficiency. That adds a small intentional delay. If the batch timeout is too long or batch sizes are rarely met under low traffic, spans can wait a long time before leaving the Collector.

Retries add delay when receivers or backends suffer transient errors. Upon recovery, exporters may flush backlogs faster than normal ingest rates. During that time, newer and older traces can arrive at storage out of event-time order.

Check:

- Batch timeout and send batch size.
- Exporter timeout, retry intervals, and retry budget.
- Queue capacity and queue utilization.
- Active request counts.
- Elapsed time from receiver accepted to exporter success.

Do not zero out batch timeouts or disable retries just to make traces show up faster. Doing so can spike request rates, CPU, and storage pressure. Balance ingest latency against throughput and outage resilience.

## 11. Kafka and Backlogs

If the pipeline uses Kafka, producers may write spans to a topic while consumers process slowly. In that situation:

- Producer acknowledgements may still succeed.
- Consumer lag climbs.
- Spans in older partitions are processed after newer spans.
- Storage receives data at the consumer drain rate.

Monitor per-partition consumer lag, record age in topics, produce errors, consumer restarts, and offset commit rate. Do not inspect total record counts alone; one hot partition can create major delays even while aggregate consumer throughput looks fine.

Once consumers recover, traces can finish populating late. Verify using a known trace ID and confirm records were consumed, written to storage, and became query-visible. Kafka retention must be long enough to hold backlogs across expected outage scenarios.

## 12. Tail Sampling and Spans Arriving After Decisions

Tail sampling needs to observe a trace's spans for a window before deciding to keep or drop it. A `decision_wait` shorter than trace completion time can cause spans arriving past the decision window to be handled differently from earlier spans.

Factors to review:

- `decision_wait`.
- `expected_new_traces_per_sec`.
- `num_traces` and memory limits.
- Long-duration or wide fan-out traces.
- Routing ensuring the same trace reaches the right sampler instance.
- Exact processor behavior for late-arriving spans per Collector version.

Exact behavior depends on the tail sampling processor version and config. Do not assume every span arriving post-decision gets appended to a retained trace. Read docs for your exact release and test with a trace whose child span is intentionally exported late.

Increasing `decision_wait` raises memory usage and wait times. Decreasing it decides faster at higher risk of missing late spans. Choose values from real trace duration distributions and delivery delays.

## 13. Storage Visibility and Index Refresh

A span may be exported successfully yet not appear in query results right away. Some storage backends refresh/index asynchronously; data is written first, then becomes searchable via indexes later.

Distinguish:

- Export success: exporter sent cleanly per backend or client ack.
- Durable write: backend acknowledged per its durability semantics.
- Query visibility: data is searchable/readable via the Query API.

These three points in time do not necessarily coincide. Check backend write metrics, refresh/indexing behavior, and Query service logs. Never increase OTLP exporter retries when the actual cause is index visibility delay.

## 14. Querying by Trace ID and Time Range

When traces arrive late, searching by trace ID is typically the most direct check if the ID is known. Searching by service and time range may filter on span/trace timestamps rather than Collector arrival times. Exact semantics depend on your deployment's Query API and storage backend.

Procedure:

1. Grab the trace ID from logs or test harnesses.
2. Query the trace ID directly via Jaeger UI/API.
3. Verify the time range brackets actual event times.
4. Wait a short interval matching measured ingest/refresh latency, then re-query.
5. Compare span counts, IDs, and timestamps across both queries.
6. Check pipeline metrics to see whether spans remain queued or already wrote.

Do not widen time ranges infinitely to hide faults. Use an appropriate window and verify exact query semantics. If the trace appears on the second query, record it as visibility/delivery delay and locate the slow layer.

## 15. Signs of Wrong Timestamp Units or Conversion Bugs

Beyond clock skew, timestamp bugs can come from code:

- Passing milliseconds into a field expecting nanoseconds.
- Multiplying Unix seconds to milliseconds twice.
- Parsing ISO-8601 strings while dropping timezone offsets.
- Treating local time as if it were UTC.
- Creating an end timestamp earlier than the start timestamp.
- Emitting zero/default values when a clock is uninitialized.

Example:

~~~text
Unix seconds:      1796724930
Unix milliseconds: 1796724930000
Unix nanoseconds:  1796724930000000000
~~~

These represent the same instant in different units. Supplying the wrong unit can place spans in another year, yield huge durations, or hide spans outside searched time ranges.

Inspect raw OTLP payloads or masked instrumentation logs to verify timestamp field types and units. If an application passes custom timestamps into span creation APIs, compare against default SDK instrumentation and remove unnecessary custom conversions.

## 16. Diagnosing Clock Skew Using Related Spans

Pick a trace with parent-child spans running on two different hosts. Record:

- Host/node of each service.
- Start/end timestamps of parent and child.
- Duration of each span.
- NTP offset of the nodes near the incident time.
- Actual request times in logs if available.
- Trace ID and span IDs.

If every span on node B shifts relative to node A in the same direction and roughly the same magnitude, clock offset is a strong hypothesis. If only one span shows odd timestamps, inspect instrumentation or custom timestamps on that span.

A simple sanity check:

~~~text
offset_B_minus_A ≈
  timestamp_B_from_same_event - timestamp_A_from_same_event
~~~

This estimate is meaningful only when both timestamps refer to the same event or transmission delay is accounted for. Do not subtract start times of two unrelated requests to infer clock offset.

## 17. Checking NTP/Chrony in Kubernetes

In Kubernetes, Pod clocks normally come from the node kernel. Therefore, check:

1. Whether the node running the Pod is time-synchronized.
2. Whether cluster nodes share the same managed time source.
3. Whether VMs/hypervisors suffer suspend/resume or clock drift.
4. Whether Pods moved between nodes with different offsets.
5. Whether workloads outside the cluster use a compatible time source.

You can locate a Pod's node with `kubectl` and check time sync via node admin tools:

~~~bash
kubectl get pod -n observability -o wide
kubectl describe node NODE_NAME
~~~

These commands identify which node hosts the Pod; checking `chrony`/NTP requires host access or platform node diagnostics. Never run separate time daemons inside individual containers to adjust clocks.

## 18. Clock Skew Adjustment in the UI

Some Jaeger UI versions provide clock skew adjustment when displaying span relationships. When available, it is a visual heuristic based on parent-child links to aid timeline interpretation; it does not alter stored timestamps or synchronize host clocks.

When using this feature:

- Compare the raw display against the adjusted display.
- Check whether time shifts remain consistent across multiple traces.
- Never use adjusted times for audit data or official latency measurements.
- Report clock sync issues to node/service owners.
- Verify availability and behavior on your exact Jaeger UI version.

If the UI lacks this option, do not assume a config flag turns it on. Use raw span timestamps and NTP data to diagnose root causes.

## 19. Impact on Durations and Service Dependencies

Clock skew primarily affects absolute time comparisons across hosts. A single span's duration can stay accurate if the SDK computes elapsed time with a suitable clock. However, if an application sets start/end timestamps manually or the clock jumps mid-span, durations can also become wrong.

Consequences:

- Waterfall renders child spans outside parent bounds.
- Inter-service intervals look negative or unrealistic.
- Dependency latency or critical path analysis misleads if based on skewed timestamps.
- Sorting spans by start time may no longer reflect causal order.
- Alerts driven by mis-timestamped span durations become noisy.

Do not add parent and child durations as independent intervals; they usually overlap. When analyzing request latency, inspect spans representing request boundaries and overlapping intervals rather than summing all durations.

## 20. Distinguishing Late-Arriving Spans from Incomplete Traces

An incomplete trace can result from:

- Spans still buffered in an SDK batch.
- Collector not yet receiving all spans.
- Exporter retries or queue backlogs.
- Tail sampler waiting or having already decided.
- Storage not yet query-visible.
- Spans permanently dropped or sampled out.
- Process crashing before flushing.

Only some cases are recoverable late arrivals. If spans were dropped or SDK buffers vanished when a process was killed, waiting longer will not bring them back.

To distinguish, trace the same trace ID across pipeline boundaries. If the receiver has not seen spans, inspect SDK/export/network. If the receiver accepted them yet the exporter has not sent them, inspect processors/queues. If the exporter succeeded yet Query misses them, inspect storage visibility and the Query path.

## 21. Workflow for Investigating Abnormal Trace Timings

Proceed in order:

1. Save the trace ID and timestamp when users noticed the issue.
2. Query the trace by ID and save raw span timestamps.
3. Identify which spans have abnormal ordering or durations.
4. Record service, host/node, and parent-child IDs of involved spans.
5. Compare raw timestamps against application logs and OS time.
6. Check NTP/chrony offsets on span-producing nodes.
7. Check SDK/exporter and Collector batch/retry/queue metrics.
8. If using Kafka, inspect produce time, consumer lag, and record age.
9. Check tail sampling decision window and late-span behavior.
10. Check storage write acknowledgements, refreshes, and Query visibility.
11. Re-query after a measured interval to verify whether spans arrived late.
12. Document separate findings for clock skew, delivery delay, timestamp conversion, or data loss.

Do not change multiple settings simultaneously. Fixing NTP, lowering batch timeout, and restarting the Collector at once obscures which change actually resolved the fault.

## 22. Mitigations for Clock Skew

- Standardize NTP/chrony sources across all nodes and VMs.
- Monitor clock offsets, synchronization state, and time sources.
- Remediate nodes whose drift exceeds operational thresholds.
- Check hypervisor suspend/resume and time-sync integrations.
- Use PTP when workloads require high precision and infrastructure supports it.
- Normalize timestamps to Unix epoch in the right units.
- Avoid constructing timestamps from timezone-less local times.
- Rely on standard SDK instrumentation rather than supplying manual timestamps.

After fixing, inspect new traces across the same service pair. Historical data already saved with skewed timestamps will not retroactively heal when clocks sync; document the affected time window. Never bulk-edit timestamps in storage without a supported data migration procedure.

## 23. Reducing Late-Arriving Spans

- Tune batch timeouts to balance target latency and throughput.
- Configure bounded, observable exporter timeouts and retries.
- Increase queue capacity when memory/disk and outage budgets allow.
- Use persistent queues or Kafka if surviving longer outages is needed.
- Monitor queue age, consumer lag, and exporter send failures.
- Ensure SDK `ForceFlush`/`Shutdown` runs on controlled application exits.
- Set tail sampling `decision_wait` from observed trace duration and delivery delay distributions.
- Verify storage refresh/visibility behavior.
- Avoid scaling down or restarting many Collectors simultaneously while backlogs are large.

Do not treat retries as an absolute zero-loss guarantee. In-memory queues can be lost on abrupt process or node stops. Persistent queues and Kafka have their own durability semantics; verify acknowledgements, replication, retention, and replay.

## 24. Designing Synthetic Tests

Create a test trace crossing at least two services:

- Parent span starts in Service A.
- Child span starts after A calls Service B.
- Record trace ID, span IDs, and expected parent relationships.
- Log timestamps in both services.
- Send a trace with a normal batch.
- Induce one controlled slow export in a test environment.
- Query the trace immediately after sending and after the backlog drains.

To test clock skew, use a test environment with offset-monitored nodes/VMs; never intentionally skew clocks on production nodes. To test late arrival, simulate delay in an exporter or queue without altering span timestamps.

Expected outcomes:

- With delivery delay only, raw span timestamps remain consistent; the trace completes once data arrives.
- With clock skew, timestamp ordering between hosts can look wrong despite zero delivery delay.
- With timestamp unit bugs, epoch values or durations are off by orders of magnitude.
- With dropped spans, the trace stays incomplete after queues drain and no retries remain pending.

## 25. Metrics and Logs to Monitor

Metric names depend on the Jaeger v2 image, OpenTelemetry Collector version, and exporters. Verify your deployment's metric exposition before writing alerts. Useful signal groups:

| Layer | Signals |
|---|---|
| SDK | Export failures, batch queues, `ForceFlush`/`Shutdown` errors |
| Receiver | Accepted/refused spans, request errors |
| Processor | Dropped spans, memory limiter, batch state |
| Exporter | Send failures, retries, queue utilization |
| Kafka | Record age, consumer lag, produce errors |
| Storage | Write latency/errors, indexing/refresh delay if exposed |
| Query | Query latency, not-found rate, backend errors |
| Node | NTP offset, sync state, node restarts, VM events |

Logs should include trace ID or correlation ID where appropriate, component, retry attempt, and connection errors. Never log full span payloads or sensitive data solely to debug timing.

## 26. Diagnosing by Symptom

| Symptom | Possible cause | Check |
|---|---|---|
| Child starts before parent | Clock skew between hosts | Compare node clock offsets and raw timestamps |
| Negative or huge duration | Wrong timestamp units or bad start/end | Check raw OTLP timestamps and instrumentation |
| Trace initially misses spans, completes later | Late arrival or storage visibility | Monitor queues, exporters, and re-query by ID |
| Trace permanently misses spans | Sampling, drops, process crash, or export failure | Check SDK, processor drops, and exporter errors |
| Only one service has skewed times | Wrong clock on that node/VM or app | Check co-located Pods on the node and NTP status |
| Multiple services skew after node reboot | Node unsynced or time daemon error | Check node boot time and `chrony` |
| Time-range query misses trace yet ID lookup finds it | Filtering on event time differs from ingest time | Widen to exact range and verify query semantics |
| Kafka lag grows, traces arrive late | Consumer backlog | Check partition lag and record age |
| Exporter succeeds yet Query misses it | Storage indexing/refresh delay or Query path | Check backend writes and visibility |
| UI timeline differs from raw timestamps | UI adjustment or timezone formatting | Compare raw data with UI version/settings |

## 27. Operational Checklist

Before concluding a trace suffers from clock skew or late-arriving spans:

- Saved the trace ID and raw span timestamps.
- Distinguished event time, ingest time, storage write time, and query visibility.
- Checked Unix epoch units and timezone conversions.
- Identified hosts/nodes creating the involved spans.
- Checked NTP/chrony synchronization and offsets.
- Checked SDK batching, exporter retries, and `ForceFlush`.
- Checked Collector batching, queues, processors, and exporters.
- Checked Kafka lag if the pipeline includes Kafka.
- Checked tail sampling decision windows and late-span behavior.
- Checked storage write acknowledgements and index visibility.
- Re-queried by trace ID after the backlog cleared.
- Distinguished recoverable missing spans from dropped spans.
- Documented the affected time range and services.

## 28. Conclusion

Clock skew causes timestamps across hosts to stop reflecting true real-time order; late-arriving spans are a delivery or visibility delay even when span timestamps are accurate. Display timezones, timestamp unit bugs, and dropped data are distinct cases that must be separated. Never apply one blanket fix such as bumping retries or tweaking timezones to resolve every timeline anomaly.

In Jaeger v2, start from raw timestamps and trace IDs, inspect node clocks, then follow spans across the SDK, OTLP receiver, processors, exporters, Kafka if present, storage, and the Query service. Synchronize clocks at the infrastructure layer, tune batch/retry/queue/tail sampling from measurements, and verify traces post-recovery. Separating clock drift from data latency lets operations fix the right layer without adding load or masking lost spans.
