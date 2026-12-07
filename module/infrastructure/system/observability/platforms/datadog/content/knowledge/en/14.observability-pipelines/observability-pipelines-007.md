# Memory Buffers, Disk Buffers, and Backpressure

In Observability Pipelines, logs can arrive faster than they can be processed or delivered to a destination. When that happens, data must wait in a staging area called a **buffer**. If the waiting area runs out of space and the system restricts accepting more from upstream, that phenomenon is **backpressure**.

This lesson helps you choose between memory and disk buffers, calculate buffer runway, understand behavior when full, and verify recovery flows. The running scenario is a Worker receiving application logs and sending them to a destination that is occasionally slow or interrupted.

Capacities, rates, and thresholds in this lesson are illustrative numbers. They are not default configurations, performance forecasts, or guarantees of Datadog fault-tolerance durations.

## 1. Following data flow when output slows down

Simple model:

```mermaid
flowchart LR
    A["Originating source"] --> B["Source"]
    B --> C["Processors"]
    C --> D["Destination buffer"]
    D --> E["Destination"]
    E --> F["Target system"]
```

When the destination operates normally, events pass through the flow with low wait time. When the destination sends slower than ingress, backlog builds up. The buffer absorbs that difference within its capacity.

For Observability Pipelines, components have internal buffers; the destination buffer is the configurable part that helps absorb output disruptions. Backpressure can propagate back toward the source when buffers can no longer accept more data. [Buffering and Backpressure Documentation](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/)

Three operational questions to separate:

| Question | Quantity to inspect |
|---|---|
| How much data is currently queued? | Bytes or event count in the buffer |
| How long until it fills up? | Free capacity divided by backlog growth rate |
| After the destination recovers, how long to catch up? | Backlog divided by net drain capacity over ingress |

A larger buffer extends time before filling up, but does not make the destination faster.

### Backlog vs. data loss

When logs have not appeared at the destination yet, they may be waiting in a buffer. When some logs have been dropped, the buffer may no longer retain them for later delivery.

Therefore, distinguish between:

```text
Generated
Entered source
Waiting for processing or sending
Sent to destination
Accepted by destination
Dropped or no longer retryable
```

Looking at a single Count graph at the destination cannot distinguish all of these states.

## 2. Understanding buffers at each stage

Not every buffer in a pipeline is the same configuration.

| Location | Primary role | How to approach it |
|---|---|---|
| Source | Absorbs data exchange at ingress | Monitor usage and source behavior |
| Processor | Supports handoff between processing steps | Inspect ordering, processing load, and bottlenecks |
| Destination | Queues before outbound delivery | Configure type, capacity, and full-buffer behavior |
| Upstream sender | May retain data when Worker is not accepting | Check separately per Agent, queue, or application |

Do not sum capacities across everywhere and assume it forms a single flexible pool. Free space on another Worker cannot automatically take over backlog written to the local disk of a failing Worker.

When planning, identify the accountable unit:

```text
Which pipeline?
Which Worker?
Which destination component?
Which buffer type?
Which physical device or volume holds the data?
Can the upstream sender retain data?
```

If you only know "the pipeline has 100 GB of buffer" without knowing Worker count and storage placement, it is very hard to predict what happens when a replica is replaced.

## 3. What goals fit a memory buffer?

A memory buffer keeps data in the process's RAM. The core trade-off is performance versus durability across the Worker lifecycle: data in a memory buffer is not preserved across restarts like a durable disk buffer. [Buffering and Backpressure Documentation](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/#choosing-buffer-types)

Choosing a memory buffer can make sense when:

- The main need is smoothing brief bursts.
- The stream can tolerate losing queued items if the Worker restarts.
- A durable upstream source exists and replay has been verified.
- Operations prioritize bounded latency and resources under an explicit policy.

These are design criteria; do not assume every source has replay capability by default.

### Do not allocate all RAM to the buffer

Suppose a Worker container has a 4 GiB memory limit. Setting the memory buffer alone to 4 GiB does not mean the process fits comfortably.

The Worker also needs memory for:

```text
Event structures and metadata
Processors and processing state
In-flight batches
Network connections
Libraries and runtime processes
Other buffers or destinations
```

An illustrative lab plan might allocate 1 GiB to a destination buffer and observe actual usage. The 1 GiB figure is just a trial choice, not a universal recommended ratio for every Worker.

Buffer limits do not replace monitoring RSS, memory limits, restarts, and OOMs. When a process is killed for running out of RAM, the buffer itself may not be the only component creating memory pressure.

### Adding destinations can increase resource demand

An event sent to multiple destinations can create multiple queued copies per branch. Evaluate memory across the whole Worker rather than looking at a single buffer.

Datadog's scaling guide notes that memory demand can grow with destination count and batching activity. [Best Practices for Scaling Documentation](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/best_practices_for_scaling_observability_pipelines/)

## 4. Disk buffers increase durability but require matching infrastructure

A disk buffer writes data to on-disk storage, helping retain backlog across supported Worker lifecycles. Durability also depends on the volume and deployment method, not just a UI dropdown choice.

Destinations such as Datadog Logs offer options to choose Memory or Disk, set size, and configure behavior when full. Capacity limits can vary by Worker version, so check documentation and the running version before configuring. [Datadog Logs Destination Documentation](https://docs.datadoghq.com/observability_pipelines/destinations/datadog_logs/#buffering)

Questions to answer:

| Aspect | What to verify |
|---|---|
| Location | Which directory or volume holds the buffer data? |
| Capacity | Is actual free space sufficient for the configured size? |
| Performance | Can the disk sustain writes during outages and reads during recovery? |
| Lifecycle | Do restarts, container replacements, or node changes preserve storage? |
| Permissions | Can the Worker read and write the required path? |
| Recovery | Does a new Worker reattach to the exact old buffer data? |
| Cleanup | Do scale-down or resource deletion procedures wipe backlog? |

The Worker has a data directory for local state, configured via `DD_OP_DATA_DIR` per instructions. Verify actual mounts and paths rather than just naming a volume. [Advanced Worker Configurations Documentation](https://docs.datadoghq.com/observability_pipelines/configuration/install_the_worker/advanced_worker_configurations/#bootstrap-options)

### A disk buffer is not an archive

A buffer serves to forward queued data. An archive serves to store and access historical data under its own policy.

Do not:

- Use the buffer directory as historical storage for users to query.
- Arbitrarily copy active buffer files and treat them as a valid archive.
- Delete buffer files to free space without evaluating queued data.
- Equate "written to buffer" with "present at destination".

If long-term retention or independent replay is needed, design a dedicated storage source for that goal.

### Durability has boundaries

A disk buffer reduces the risk of losing queued items on process restart, but does not make the disk immune to failures or accidental deletion.

In operational planning, distinguish:

```text
Process restarts, storage intact
Container replaced, volume reattached
Pod moves nodes, volume can reattach
Node lost along with local disk
Volume or claim deleted
Hardware device failed
```

Do not lump all of these under "restart" and apply a single test result to all of them.

## 5. When full: block or drop newest?

Two policies solve two different goals:

| Policy | When buffer cannot accept more | Priority goal |
|---|---|---|
| Block | Restricts accepting more from upstream | Preserve queued items and propagate pressure upstream |
| Drop newest | Drops new events arriving at a full buffer | Allow upstream components to keep operating as designed |

Choose full-buffer behavior in the destination configuration. Drop newest accepts discarding new data on the full branch; it is not uniform sampling across all events. [Datadog Logs Destination Documentation](https://docs.datadoghq.com/observability_pipelines/destinations/datadog_logs/#buffering)

### Example of the time-skew impact of drop newest

Suppose the buffer already holds events from 10:00 to 10:05. The destination stops accepting, and the buffer fills at 10:05.

With drop newest, part of the events generated after 10:05 may be dropped while older data remains waiting to be sent.

Investigative consequences:

- You may retain plenty of older logs from before the incident.
- You may miss new logs right as the incident continues.
- Once the path clears, the destination may receive older data first.
- Events arriving at the destination do not automatically mean newly generated logs.

Do not interpret the remaining dataset as a complete random sample of the entire period.

### Block does not mean logs cannot be lost

If the Worker temporarily stops accepting, upstream must have explicit behavior:

- How long can it wait?
- Are there timeouts?
- Are there retries?
- Does it have its own buffer or queue?
- What happens when the upstream queue fills?
- Does the application slow down on log writes?

A UDP source does not have the same ability to wait and acknowledge as a backpressure-aware source. Inspect the actual protocol and connector before making guarantees.

Blocking protects part of the data path per policy, but the overall system can still lose data elsewhere if capacity is insufficient or outage duration exceeds tolerance.

## 6. How does backpressure propagate?

An illustrative chain:

```text
Destination sends slowly
    → destination buffer grows
    → upstream stages cannot push more
    → processors wait
    → source slows intake
    → upstream senders must wait or handle errors
```

Symptoms can appear in different orders due to batching, sending sources, and topologies. What matters is tracing the gap between intake and egress.

Do not inspect only CPU:

| Symptom | Suspected direction |
|---|---|
| Buffer grows, Worker CPU low, destination reports errors | Destination or network path may be the bottleneck |
| Buffer grows, sustained high CPU | Inspect processing capacity and processors |
| Disk buffer grows, I/O latency rises | Inspect storage or read/write load |
| Source slows, upstream queues grow | Pressure has reached upstream |
| Buffer flat while drops increase | Policy may be dropping data to hold queue depth |

A flat buffer chart does not prove the system is healthy. It could reflect zero input, drops, a stalled source, or a stopped pipeline.

### Buffers only buy time

If ingress persistently exceeds egress, every finite buffer will eventually fill.

Address one or more root causes:

```text
Increase processing or sending capacity
Reduce data under an intentional policy
Fix destination or authentication errors
Resolve destination-side limits
Distribute load appropriately
Adjust collection sources
```

Switching from memory to disk can extend runway and durability, but does not fix a long-term imbalance on its own.

## 7. Calculating time until full

Use consistent units for all quantities:

```text
B: usable buffer capacity
Q: current queued amount
R_in: rate of data entering buffer
R_out: rate of data leaving buffer

If R_in > R_out:
T_full ≈ (B - Q) / (R_in - R_out)
```

This is an approximate model when rates are steady and measurements share the same byte basis.

### Example: destination completely stopped

Suppose:

```text
Capacity: 20 GiB
Used: 2 GiB
Ingress: 8 MiB/s
Egress: 0
```

Free space:

```text
18 GiB = 18 × 1024 MiB = 18,432 MiB
```

Expected time:

```text
18,432 / 8 = 2,304 seconds
           = 38.4 minutes
```

If the destination is down for one hour, this buffer is insufficient under the lesson's assumptions.

### Example: destination only slowed down

Keep the same setup, with egress reduced to 3 MiB/s:

```text
Backlog growth rate = 8 - 3 = 5 MiB/s
T_full ≈ 18,432 / 5 = 3,686.4 seconds
                    ≈ 61.44 minutes
```

The large difference between complete destination loss and degraded throughput shows why actual measurements are essential.

### Do not confuse bytes on the wire with bytes in the buffer

A log may be parsed, enriched with fields, re-encoded, or compressed on send. Compressed network throughput does not necessarily equal the buffer growth rate.

For planning, measure near the buffer stage and confirm units. If you only have events/second, estimate size at that stage:

```text
R_bytes ≈ R_events × average_size_per_event
```

Average size does not cover large log bursts such as stack traces. Check actual variance and leave headroom.

## 8. Sizing for a target outage window

Suppose you want to absorb 30 minutes of destination outage at 12 MiB/s ingress:

```text
Minimum queued capacity per model:
12 × 30 × 60 = 21,600 MiB
             ≈ 21.09 GiB
```

Applying an illustrative headroom factor of 1.5:

```text
21.09 × 1.5 ≈ 31.64 GiB
```

Do not treat `31.64 GiB` as a complete configuration. Account for existing backlog, filesystem capacity, metadata, and deployment limits.

A planning table:

| Estimated component | Example to account for |
|---|---|
| Existing backlog | 2 GiB |
| Data arriving during outage | ~21.09 GiB |
| Burst headroom | Based on measurements and operational target |
| Space for other systems | Filesystem, Worker state, other apps |
| Operational margin | Prevent filesystem from hitting 100% full |

Configured buffer capacity and provisioned volume capacity should not be treated as identical values.

### Distribution across Workers

If four Workers exist yet one receives three times the log volume of the others, dividing total buffer by four hides which Worker fills first.

Calculate per Worker and per destination, then look at the aggregate. Pay special attention to long-lived connections or large sources causing uneven load distribution.

Workers operate independently under the product's scaling architecture; adding replicas does not automatically transfer local backlog from an old replica to a new one. [Best Practices for Scaling Documentation](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/best_practices_for_scaling_observability_pipelines/)

## 9. Destination recovery does not mean the backlog is gone

Suppose after an outage the buffer holds 12 GiB. New ingress remains 8 MiB/s.

If total post-recovery egress capacity is 14 MiB/s:

```text
Backlog drain rate = 14 - 8 = 6 MiB/s

T_drain ≈ 12 × 1024 / 6
        = 2,048 seconds
        ≈ 34.13 minutes
```

If the destination only accepts 8 MiB/s, the backlog barely shrinks under this model. If it only accepts 6 MiB/s, the backlog keeps growing even though the destination is back online.

States to distinguish:

| State | Interpretation |
|---|---|
| Destination reconnected | Can send, speed unknown |
| Destination sending steadily | Outbound flow active, may not be catching up |
| Backlog shrinking | Surplus drain capacity exists |
| Backlog back to baseline | Queued backlog reduced to target |
| No new drops | Does not prove earlier data is complete |

### Watch log latency

During backlog drain, logs arriving at the destination may carry old timestamps. An investigator filtering "Past 15 minutes" by event time may miss replayed data.

During verification, use test IDs and known event time windows. Also observe intake timestamps or latency indicators matching the source and destination.

Do not immediately attribute "logs missing in the current window" to incomplete delivery without checking the time range.

## 10. Multiple destinations can share backpressure risk

In fan-out topologies described in the documentation, backpressure from one destination can block further sends through the fan-out to other destinations. Choosing drop newest on a full branch can keep that branch from propagating blocks back into the fan-out. [Buffering and Backpressure Documentation](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/#using-buffers-with-multiple-destinations)

Example:

```mermaid
flowchart LR
    S["Source and processors"] --> X["Fan-out"]
    X --> A["Destination A: critical"]
    X --> B["Destination B: experimental copy"]
```

If B fails for an extended period, policy decisions for B must factor in A.

A way to frame the question:

| Goal | What to design |
|---|---|
| Both A and B must retain data | Sufficient capacity and upstream behavior for outages |
| A has priority, B may drop during failures | Evaluate drop policy on B |
| Both paths need high isolation | Re-evaluate topology and upstream storage |
| Application must not slow down | Define drop-acceptance point or durable storage outside the app |

This is a business and architectural choice. Never assume a "secondary" branch is allowed to drop data without an explicit decision.

After choosing, test the exact topology. A single-destination test does not prove cross-destination impact when one branch fills up.

## 11. Disk buffers in Kubernetes require checking volume lifecycle

In Kubernetes, selecting Disk in the pipeline is not enough. You must enable persistence and configure an appropriate volume for the Worker per deployment instructions. Data survives process or pod replacement only when the corresponding storage remains intact and reattaches properly. [Worker Kubernetes Persistent Volumes Documentation](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/#kubernetes-persistent-volumes)

Example intent in Helm values:

```yaml
persistence:
  enabled: true
```

This is an illustrative excerpt of one option. It does not specify StorageClass, size, mount, or lifecycle policy.

Before operating, confirm:

- The PVC is Bound, not merely declared.
- The Pod mounts the right volume at the path the Worker uses.
- Actual capacity suffices for the configured buffer.
- The StorageClass supports the required reattachment model and performance.
- Scale-down or deletion policies preserve backlog.
- Upgrade procedures do not unexpectedly delete volumes.

PersistentVolumes may use network or local storage; durability on node loss differs by storage type. [Kubernetes Persistent Volumes Documentation](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)

### Scale-down must treat backlog as state to handle

A replica about to terminate may still hold data on its own volume. Before scaling down replicas, check:

```text
Does that replica still have backlog?
Does it have a chance to drain completely?
Is the volume retained?
Who or which process will continue reading the backlog?
When is it safe to clean up resources?
```

Do not call scale-down successful just because the pod count dropped to the desired number. For data flows, you must also check queued events.

## 12. Observing via metrics, errors, and test events

Useful destination buffer metrics include:

| Metric | What it observes |
|---|---|
| `pipelines.buffer_size_bytes` | Queued bytes |
| `pipelines.buffer_size_events` | Queued event count |
| `pipelines.buffer_max_size_bytes` | Reported byte limit |
| `pipelines.buffer_discarded_events_total` | Events dropped by buffer |
| `pipelines.component_received_events_total` | Events entering component |
| `pipelines.component_sent_events_total` | Events sent by component |

Cross-check metadata and tags such as pipeline, Worker, and component in your account. Product `_total` metrics report interval counts rather than monotonically increasing raw counters. [Pipelines Usage Metrics Documentation](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/pipeline_usage_metrics/)

An illustrative utilization formula:

```text
Utilization_percent =
100 × buffer_size_bytes / buffer_max_size_bytes
```

Compute this only when both metrics belong to the same buffer, share the same measurement basis, and have a valid denominator. Do not sum across Workers first and let an empty Worker mask a full one.

### Alerting on remaining time

70% utilization does not mean the same thing at every growth rate.

Example:

```text
Buffer A has 10 GiB free, growing at 1 MiB/s:
About 170.67 minutes remaining

Buffer B has 10 GiB free, growing at 20 MiB/s:
About 8.53 minutes remaining
```

An actionable alert should combine utilization, backlog trend, destination errors, and latency. Choose thresholds based on how much reaction time operations needs, not just because 80% is a familiar number.

### Distinguishing intentional drops from errors

Buffer discard metrics may include tags showing configured drops versus error drops. Both must be understood, even when drop newest was chosen intentionally. [Pipelines Usage Metrics Documentation](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/pipeline_usage_metrics/#buffer)

When seeing source-send interrupted mid-flight errors, troubleshooting documentation notes remaining events in the batch may be dropped. Correlate timestamps with restarts, shutdowns, and backpressure. Do not assume a destination disk buffer guarantees every event ever sent to a source is durably stored. [Troubleshooting Documentation](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/troubleshooting/#source-send-interrupted-mid-flight)

## 13. Testing disruptions in a lab

Use a test pipeline and destination under your control. You do not need to disrupt production destinations to learn buffer behavior.

### Baseline setup

Record:

```text
Worker and configuration version
Buffer type
Capacity
Block or drop newest
Storage and lifecycle
Event/sec and bytes/sec rates
Test run marker
Test duration
```

Example test logs:

```text
OPWBUFFERLAB42 seq=0001
OPWBUFFERLAB42 seq=0002
OPWBUFFERLAB42 seq=0003
```

Use sequence numbers and a counted generator to reconcile. Identical messages cannot reveal duplicate or missing events.

### Scenario A — temporarily slow output

1. Send a steady lab stream.
2. Slow down the test destination via a controlled test mechanism.
3. Track backlog and growth rate.
4. Compare with the ingress-egress difference formula.
5. Restore capacity.
6. Measure backlog drain rate and catch-up time.

Record measured figures as results, not just "no errors seen".

### Scenario B — buffer full

Test block and drop newest separately using supported capacities and lab-appropriate load.

| Policy | What to observe |
|---|---|
| Block | When source or upstream begins waiting, timing out, or queueing |
| Drop newest | Which `seq` values are missing, where discard metrics rise |
| Both | CPU, RAM, disk, latency, and impact on other destinations |

Do not run a test too short to ever hit full capacity and conclude full-buffer behavior is verified.

### Scenario C — restart with backlog

In a lab using a disk buffer with persistent storage:

1. Build up an identifiable backlog.
2. Record counts and IDs before restarting.
3. Perform a controlled restart.
4. Confirm volume and configuration still match.
5. Restore the destination.
6. Reconcile which `seq` values are delivered afterward.

Results verify only the tested lifecycle type. They do not prove data survives node loss, PVC deletion, or hardware failure.

## 14. Choosing configurations and responding when backlog grows

A sample decision matrix:

| Need | Evaluation direction |
|---|---|
| Bursts of a few seconds, restart queue loss acceptable | Memory may be appropriate |
| Must keep backlog across Worker restarts | Disk with retained and verified storage |
| Secondary branch must not block priority branch | Evaluate drop newest and topology |
| Drops unacceptable on primary branch | Block with durable upstream source and sized capacity |
| Destination cannot keep up long-term | Fix capacity or data policy, not just buffer size |
| Unclear whether source retries | Verify before claiming zero data loss |

When backlog grows, prioritize answering:

1. Is the destination failing or just slow?
2. Did ingress spike unusually?
3. Is there a processor bottleneck?
4. How much time until full?
5. Is upstream impacted yet?
6. Are there new drops or errors?
7. After fixing, is surplus capacity enough to drain?

Restarting the Worker is not a way to drain backlog. With memory, it can lose queued data; with disk, the backlog can remain intact and return after restart. Fix the slow send cause or excess ingress instead.

### Configuration record for handover

```text
Outage tolerance target:
E.g., 30 minutes at measured load

Scope:
Pipeline, Worker, and destination

Buffer:
Type, capacity, full behavior

Storage:
Path/volume, capacity, lifecycle

Upstream:
Wait capability, retries, durability, and drop points

Recovery:
Target send capacity and estimated drain time

Observability:
Metrics, thresholds, test markers, and owners

Results:
Tested scenarios, metrics, unverified limits
```

## 15. Exercises and self-check

### Exercise A — time until full

Free buffer space is 6 GiB. Ingress is 10 MiB/s, egress is 4 MiB/s.

```text
Backlog growth = 6 MiB/s
T_full ≈ 6 × 1024 / 6 = 1024 seconds
                      ≈ 17.07 minutes
```

This result is valid only when rates and units match the assumptions.

### Exercise B — recovery time

Backlog is 9 GiB. Ingress is 6 MiB/s, total send capacity is 9 MiB/s.

```text
Backlog drain = 3 MiB/s
T_drain ≈ 9 × 1024 / 3 = 3072 seconds
                       = 51.2 minutes
```

The destination has regained connectivity, yet still needs nearly an hour under the model to catch up.

### Exercise C — choosing disk on ephemeral volume

A Worker uses a disk buffer on a filesystem wiped when the container is replaced. Can you claim backlog survives container replacement?

No. Inspect actual storage and lifecycle. Selecting Disk does not replace deployment persistence.

### Exercise D — two destinations

Destination A is critical, destination B is experimental. B uses block and fails long enough to fill its buffer. Why can A be affected?

Backpressure can propagate to the shared fan-out depending on topology. Test per-branch policies and pick isolation matching requirements.

### Self-check questions

1. Which rate difference does a buffer buy time against?
2. How do memory and disk buffers differ in durability and resources?
3. Why should disk buffer capacity not equal total volume capacity?
4. How does block push data-retention responsibility upstream?
5. How does drop newest skew time coverage in remaining logs?
6. When does increasing buffer size only delay filling up?
7. Why might a destination resume accepting data while backlog does not shrink?
8. What must be verified for a disk buffer to survive pod or node replacement?
9. Why can a full Worker be hidden when looking only at pipeline-wide averages?
10. What does a controlled restart test prove, and what does it not prove?

You have mastered this topic when you can calculate buffer runway, explain full-buffer choices, and verify data from queuing through post-recovery delivery.