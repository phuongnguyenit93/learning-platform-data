# Clock Skew, Adjustment Warnings, and Limits of Temporal Inference

Distributed traces record span start and end timestamps across multiple processes, hosts, and services. To read a waterfall accurately, timestamps must maintain trustworthy temporal relationships. If clocks on different nodes drift apart, a child span may appear to start before its parent, a downstream call may seem to occur before the upstream request, or the event sequence in a trace becomes confusing. This phenomenon is commonly called **clock skew**.

Jaeger can detect certain anomalies in temporal relationships and, depending on the UI version, apply clock skew adjustment to make the chart easier to read. An adjustment warning is a signal to investigate, not absolute proof that a specific machine's clock is wrong. UI adjustment also does not resynchronize nodes, fix source timestamps, or recover true chronological order in every case.

## 1. How Are Span Timestamps Generated?

A span typically includes at least the following timing data:

- **Start time:** timestamp when the span starts.
- **End time:** timestamp when the span ends.
- **Duration:** time interval between start and end timestamps.

In the OpenTelemetry model, start time and end time are represented as Unix epoch nanoseconds. The trace backend stores these timestamps alongside trace ID, span ID, parent span ID, service, and attributes. The Jaeger UI uses them to sort spans and draw timeline bars in the waterfall.

Conceptually:

\[
\text{duration} = \text{end time} - \text{start time}
\]

Unix epoch timestamps rely on the system's wall-clock calendar time. To measure the duration of an operation within the same process, the SDK can use a monotonic clock when available, because monotonic clocks are unaffected by system clock adjustments. However, timestamps exported in telemetry must still map to epoch time so systems can place spans on a shared time axis.

Two clock types to distinguish:

| Clock type | Characteristics | Used for |
|---|---|---|
| Wall clock / calendar clock | Represents current time relative to epoch; can be synced or stepped | Assigning absolute timestamps to spans and logs |
| Monotonic clock | Only moves forward with runtime; does not represent calendar date/time | Measuring elapsed intervals within the same process unaffected by wall-clock changes |

Not all custom instrumentation uses monotonic clocks properly. If an application manually computes timestamps from the wall clock or if the clock jumps between span start and end, durations can also become inaccurate. Use the OpenTelemetry SDK and supported instrumentation instead of computing timestamps manually unless there is a specific reason.

## 2. How Clock Skew Distorts the Waterfall

Clock skew is the difference between the times recorded by two machines or processes at the same real instant. For example, the node running `orders-api` is 140 ms ahead of the node running `inventory-api`. When `orders-api` calls `inventory-api`, the destination service's server span may be recorded with a timestamp earlier than real time.

Illustrative example:

```text
Real time ------------------------------------------------>

orders-api (client)       10:00:00.100 [--------------------]
inventory-api (server)    10:00:00.030       [----------]
                          ^
                          server span appears to start earlier
                          than client span due to node clock drift
```

In this example, `inventory-api`'s clock lags by roughly 140 ms. A server span that in reality starts after the request leaves the client may be recorded with a timestamp earlier than the client span. The Jaeger UI may render the child span shifted left of its parent span.

Common symptoms:

- A child span has a start timestamp earlier than its parent span.
- A server call appears to complete before the client began calling it.
- The waterfall displays hard-to-explain overlaps or chronological ordering.
- Temporal relationships between services shift abnormally when requests hit different nodes.
- Span duration on the same machine remains reasonable, while absolute position on the timeline shifts relative to other services.

Clock skew does not necessarily corrupt every span's duration. If a machine's clock is off by a nearly constant offset during the span, subtracting start from end on that same machine can still yield a valid duration. The main problem arises when comparing absolute timestamps across machines. If the wall clock jumps while a span is running and instrumentation does not use a monotonic clock for duration, duration can also become inaccurate or negative.

## 3. Distinguishing Clock Skew from Valid Span Relationships

Not every child span that starts before, ends after, or overlaps its parent span indicates a clock error. Before concluding, understand span semantics and execution flow.

| Phenomenon | Potentially valid behavior when | When to suspect clock skew |
|---|---|---|
| Child span overlaps parent span | Parent includes waiting and child execution time | Child starts before parent across many traces for the same host/service pair |
| Child ends after parent | Asynchronous work continues after parent completes or parent ended early | Multiple synchronous children have timestamps extending past parent by a nearly constant offset |
| Two spans run in parallel | Downstream calls were launched concurrently | Absolute chronological order contradicts verified call order consistently |
| Span sits in another trace | Work connected via span link or parent context was not propagated | Trace context was lost or regenerated unexpectedly; this is a propagation issue before suspecting skew |
| Negative or near-zero duration | Bad timestamp data or invalid instrumentation | Wall clock stepped during span or timestamps manually forged incorrectly |

Span links express relationships between spans without claiming one span is a child of the other. Message queues, scheduled jobs, fan-out/fan-in, and asynchronous processing have different timing relationships than synchronous HTTP calls. Do not enforce a blanket rule that "every child must fit strictly inside its parent" across all traces.

For HTTP client/server pairs, the client span normally starts before the server span because the request must cross the network. The server span normally ends before the client span because the client still has to receive the response and complete the call. If the server span consistently appears to start significantly before the client span, that is a strong signal to check clock skew or propagation/instrumentation.

## 4. Clock Skew Adjustment Warnings in Jaeger

Some Jaeger UI versions include a mechanism to detect abnormal timing relationships between parent and child spans. When heuristic conditions trigger, the UI may apply **clock skew adjustment** and display a warning or indicator noting that span times were adjusted for presentation.

This adjustment is meant to make the waterfall easier to read. Depending on the Jaeger version, the UI may shift child span positions based on parent relationships while keeping durations represented according to its algorithm. Check the warning and adjustment behavior for your exact UI version; display format and toggle options can vary.

When you see a warning:

1. Record the trace ID and the service/operation of the adjusted spans.
2. Inspect raw timestamps, duration, span kind, parent ID, and process/service metadata if exposed by the UI.
3. Determine whether the two spans ran on the same host or different hosts.
4. Check clock offsets on the corresponding nodes.
5. Cross-check against application logs, metrics, and other traces from the same time window.
6. Verify whether the anomaly repeats for the same service/node pair or appears in only one trace.

Do not treat the UI warning as an official NTP alert. Jaeger observes timestamps inside the trace and infers likely clock drift from span relationships; it does not directly measure OS clock offset between two nodes.

## 5. Clock Skew Adjustment Is a Heuristic, Not Clock Synchronization

Jaeger's clock skew adjustment has important limitations:

- **Based on span relationships:** adjustment usually relies on timestamps and parent-child relationships. If parent relationships are wrong or span context was mispropagated, adjustment can produce a misleading layout as well.
- **Does not know the true offset:** from a pair of timestamps, the UI cannot always separate clock skew from network delay, async execution, queueing, or faulty instrumentation.
- **Does not fix the data source:** adjustment is for display; it does not replace host time synchronization and should not be treated as a repair of raw timestamps in storage.
- **Not guaranteed for every span:** spans lacking clear parents, span links, incomplete traces, or complex graphs may lack sufficient data to infer a correction.
- **Does not restore global ordering:** even after adjustment, you cannot claim every event in the trace is placed in exact real chronological order.
- **Can mask operational issues:** relying solely on an adjusted waterfall can hide nodes drifting out of time sync.

Therefore, use the adjustment as an aid for reading traces and narrowing scope, but always investigate clock sources when warnings recur. When precise conclusions about event order across hosts are needed, combine time synchronization, logs, metrics, and node operational state.

## 6. Identifying Which Node Is Likely Out of Sync

A single trace is rarely enough to determine which host is fast or slow. Look for recurring patterns:

1. Collect multiple traces sharing the same call path between two services.
2. Inspect the client span and server span for the same request.
3. Record the difference between the two start timestamps and check whether the offset stays nearly constant.
4. Check whether the target service runs on a specific subset of nodes.
5. Verify node clock offsets using time synchronization tools.
6. Re-check after remediation to confirm warnings drop or disappear.

For example, if every request to `inventory-api` on node `worker-3` shows a server span starting 120–150 ms earlier than the client span while requests to other replicas look normal, that node or environment is the first place to inspect. However, if the offset fluctuates with load, also examine queueing, network delay, retries, and instrumentation.

Do not deduce exact clock offset merely by subtracting client/server timestamps. The client span includes request dispatch, network transit, server handling, response transmission, and scheduling. Timestamp differences include all of those factors, not just clock skew.

## 7. Time Synchronization on Linux and Kubernetes

Machines running services, Collectors, and storage should synchronize against a reliable time source within the infrastructure. On Linux, systems commonly use `chrony` or `systemd-timesyncd`; environments needing high precision may use PTP or dedicated time sources per operational standards.

Useful Linux inspection commands:

```bash
# System time synchronization status
timedatectl status

# Time source tracking status if using chrony
chronyc tracking

# Time sources and sync state
chronyc sources -v
```

`chronyc` commands are only available when chrony is installed and active. Check `System clock synchronized`, the currently selected reference source, estimated offset, and reachability. Do not inspect just one node; compare nodes hosting the services involved in the trace.

In Kubernetes, standard containers share the kernel clock of the node hosting the Pod. Running multiple Pods on the same node does not create independent clocks. When Pods run on different nodes, ensure node clocks stay synchronized. Check:

- Which node hosted each service's Pod when the trace occurred.
- Whether the time sync daemon on nodes is healthy and able to reach its time source.
- Whether a node experienced suspend/resume, lost NTP connectivity, or underwent time config changes.
- Whether workloads were rescheduled across nodes right around the incident.
- Whether clocks on control plane, worker nodes, and log/metric systems diverge noticeably.

Do not install or run separate NTP daemons inside individual containers as a routine fix for clock skew. Time synchronization should be managed at the host/node layer according to platform standards. In managed clusters, coordinate with the infrastructure provider's time sync mechanism.

## 8. Checking Windows, VMs, and Mixed Environments

If services or infrastructure run on Windows, check Windows Time status using:

```powershell
w32tm /query /status
w32tm /query /source
```

In VM environments, check both the guest time sync service and the host/hypervisor configuration. Running multiple sync mechanisms simultaneously can cause erratic clock adjustments. When a VM is paused, snapshotted, or resumed, guest time may need resynchronization.

In mixed Linux/Windows/cloud environments, standardize time sources, sync policies, and offset monitoring. Different display timezones do not by themselves cause clock skew if timestamps are stored properly as epochs. For example, one log showing UTC and another showing UTC+7 can represent the exact same instant; normalize timezones before comparing.

## 9. Why Different Timezones Do Not Mean Clock Skew

A timezone is a rule for converting an epoch instant into a local date/time representation. Clock skew is a divergence between the instants recorded by different clocks. If two hosts are tightly synchronized while one formats logs in UTC and the other in UTC+7, their underlying epoch timestamps can still point to the exact same moment.

When correlating logs and traces:

- Identify whether logs record timestamps in UTC or local timezone.
- Check whether logs include an explicit timezone offset.
- Convert timestamps to a single standard, usually UTC, before comparing.
- Do not manually add or subtract 7 hours to OpenTelemetry epoch timestamps just because the UI renders a different timezone.
- Separate timezone formatting issues from OS clock errors.

If trace span timestamps diverge from logs, check timezone and log formatting first before concluding node clock drift.

## 10. Analyzing Durations Under Clock Skew

Clock skew affects timing inferences to varying degrees:

| Inference | Reliability under clock skew | How to handle |
|---|---|---|
| Duration of a single span in one process | Often still reliable if SDK uses a monotonic clock and wall clock did not jump abnormally | Verify SDK/instrumentation and compare against in-process latency metrics |
| Start order between two spans on two hosts | Can be wrong if host clocks differ | Check node offsets and client/server relationship |
| Time between client span and server span | Mixes clock skew with network/scheduling delay | Do not use raw timestamp difference as a network latency measurement |
| Total time of trace root span | Usually useful if root starts and ends in the same process with a stable clock | Cross-check with request duration metrics at the ingress service |
| Sum of all span durations | Does not reflect total request time if spans nest or run in parallel | Read the waterfall and parent-child tree; do not sum mechanically |
| Time between events on the same span | Usually useful if timestamps come from the same stable clock | Verify instrumentation and wall-clock stability during the span |

An API gateway root span can provide overall request time measured at the gateway. That is usually a sounder baseline for comparing overall latency than summing child span durations across multiple hosts. Still, if the root span received bad timestamps or the gateway clock is unstable, verify that figure as well.

You cannot subtract child span durations from the parent span duration and call the remainder network latency. Child spans may run in parallel, overlap, retry, or omit uninstrumented work; clock skew further breaks cross-host timestamp alignment.

## 11. Workflow for Investigating Time Adjustment Warnings

When Jaeger UI reports clock skew adjustment or the waterfall shows a span preceding its parent, proceed in order:

1. **Preserve evidence:** record trace ID, timestamps, services, operations, span IDs, and parent span IDs of affected spans.
2. **Inspect raw data:** check span timestamps and durations if exposed by the API or export; note whether the UI is showing adjusted positions.
3. **Verify relationships:** check span kinds, parent-child links, span links, async execution, and trace context propagation.
4. **Look for recurring patterns:** inspect multiple traces for the same service pair and check whether the offset is steady.
5. **Identify the nodes:** map Pods back to the nodes active when the trace occurred.
6. **Check clocks:** use chrony, systemd-timesyncd, Windows Time, or infrastructure tooling to measure offsets.
7. **Fix at the source:** correct time sync configuration on hosts/nodes and verify the time reference.
8. **Verify:** issue new requests and compare raw timestamps, waterfall, and warning status after syncing.

If only one trace shows anomalies, verify instrumentation and span relationships before changing cluster-wide time config. If multiple traces repeat the same offset on one node, prioritize investigating that node.

## 12. Conclusions Not to Draw Solely from the Waterfall

- A child span starting before its parent does not automatically prove the request was processed before it was sent; it could be clock skew or wrong parent context.
- A server span longer than a client span does not automatically prove the server took longer than the whole request; timestamps can come from different clocks and spans may be instrumented differently.
- A clock skew adjustment warning does not tell you exactly which node is fast or slow or by how much.
- An adjusted waterfall is not a record of resynchronized timestamps in storage.
- Display order across spans is insufficient to deduce true distributed event order when clocks are unsynchronized.
- A trace with plausible timestamps does not prove every node in the cluster is synced; check multiple nodes and traces.
- Timezone differences in logs are not proof of clock skew if epochs and timezone offsets are recorded properly.

Traces are critical evidence of call structure and instrumentation-recorded timing. When clocks drift, separate direct observations from inferences. Combine span durations, parent-child structure, service metadata, logs, and time-sync telemetry to reach solid conclusions.

## 13. Practice Lab: Reproducing and Addressing Clock Skew

Perform this in a test environment with at least two services running on two nodes or two distinct time environments. Do not intentionally alter clocks on production.

1. Send requests from `orders-api` to `inventory-api` and confirm client/server spans appear in the same trace.
2. Record raw timestamps, durations, and parent-child relationships for both spans.
3. Check time synchronization status on both nodes using appropriate tools.
4. In an isolated lab, use synthetic trace data or skewed timestamp fixtures to observe how the waterfall renders a child span starting before its parent without needing to alter real system clocks.
5. Open the trace in Jaeger UI and note any adjustment warning/indicator if supported by your UI version.
6. Compare the rendered view with raw timestamps to see what is display adjustment.
7. Synchronize node clocks in the lab, resend requests, and compare the new trace.
8. Document the limitation: Jaeger UI cannot determine true clock offset from a single span relationship alone.

Completion criteria are met when you can explain how clock skew distorts cross-host timestamp order, distinguish it from async execution and timezone formatting, recognize Jaeger's adjustment warning as a heuristic, and inspect node time sync to fix the root cause.

## 14. Checklist for Reading Traces Under Suspected Clock Skew

- [ ] Identified which spans have abnormal timestamps and their parent/child spans.
- [ ] Checked span kinds, links, and possible asynchronous execution.
- [ ] Distinguished epoch timestamps from display timezones.
- [ ] Checked raw timestamps and Jaeger UI clock skew adjustment status if available.
- [ ] Compared multiple traces from the same service/node pair.
- [ ] Mapped Pods to nodes at the time the trace occurred.
- [ ] Checked NTP/chrony/PTP or Windows Time on corresponding hosts.
- [ ] Checked for wall-clock step/jump or VM suspend/resume events.
- [ ] Avoided inferring network latency from timestamp differences across unsynchronized hosts.
- [ ] Verified with a new trace after fixing the clock source.

Clock skew can make Jaeger's waterfall hard to read and lead to wrong conclusions about processing order, yet adjustment warnings are only hints inferred from span data. Synchronize node clocks, verify instrumentation, and understand parent-child semantics before inferring latency. Use clock skew adjustment as a viewing aid, while basing operational conclusions on raw timestamps corroborated by time-sync systems, logs, and metrics.
