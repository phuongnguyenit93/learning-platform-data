# Distinguishing Host, Container, and Application Resources

A slow application does not necessarily mean the host ran out of CPU. A container nearing its memory limit does not necessarily have a heap leak. Plenty of RAM on a host also does not guarantee a container is allowed to use more memory.

To read Datadog data accurately, you must identify which object each measurement belongs to, which resource boundary, which unit, and which time window. This lesson uses Linux and Kubernetes examples to explain the three layers—host, container, and application; the comparison principles apply to other deployment models as well.

## 1. Three layers answer three sets of questions

| Layer | Observed object | Primary question |
|---|---|---|
| Host or node | Physical or virtual machine and OS | Is the entire machine under resource pressure? |
| Container | Process group within runtime/cgroup boundaries | What was allocated, what is used, and is it throttled/limited? |
| Application | Runtime, business code, and service behavior | Which work consumes resources or causes slowness/errors? |

The three layers are related, not synonymous.

For example, a node has 8 logical CPUs and 32 GiB RAM. It runs multiple checkout pods, a proxy, a log forwarder, kubelet, and the Agent. A checkout pod has an app container and a sidecar. The app runs a JVM with heap, threads, connection pools, and business code.

```mermaid
flowchart TD
    H[Host or node] --> C1[App container]
    H --> C2[Sidecar container]
    H --> C3[Other workload containers]
    H --> O[System processes and Agent]
    C1 --> P[Application process]
    P --> R[Runtime: heap, GC, threads]
    P --> B[Business logic: requests, jobs, queues]
```

The diagram illustrates one deployment case, not a mandatory one-to-one mapping. One container can run multiple processes; one service can span multiple containers and hosts; multiple services can share one host.

### A habit for reading figures

Before saying "CPU is 90%", complete the sentence:

> Whose CPU, 90% relative to which denominator, over which time window, aggregated from which series?

The same question applies to memory, disk, network, and every other resource metric.

## 2. Host resources are shared capacity

Host metrics cover OS activity: CPU, memory, disk, I/O, network, swap, and related states.

The Datadog System Check provides metrics such as `system.cpu.user`, `system.cpu.system`, `system.cpu.idle`, `system.cpu.num_cores`, and memory metrics. On Linux, `system.mem.usable` uses `MemAvailable` when available. [Datadog System Check](https://docs.datadoghq.com/integrations/system/).

| Group | Meaning in investigations | What cannot be known from host metrics alone |
|---|---|---|
| CPU | Busyness and types of CPU time | Which container/function contributed |
| Memory | Used, available, cache, swap RAM | App heap or native allocations |
| Disk/I/O | Capacity, queues, device latency | Which request generated the I/O |
| Network | Traffic, errors within collection scope | Which dependency slowed requests |
| Load/pressure | Waiting work or corresponding pressure | Exact source code cause |

### Host CPU is not just the main app's sum

Beyond application containers, the host executes kernel, runtime, network, filesystem, and daemon work. Thus:

```text
Busy host CPU
  may come from the application
  or other workloads
  or system work
  or a combination of them.
```

If checkout slows down on one node, inspect other workloads on that node too. A backup task can create contention that a dashboard filtered solely to the checkout service will not show.

### "Low free memory" needs explanation

The operating system can use RAM for caches. Low free memory alone is not enough to conclude the host is running out of memory; check available/usable memory and appropriate pressure signals.

Conversely, available memory looking sufficient at one instant does not prove there was no brief spike or earlier incident. Read charts over time rather than only the latest point.

## 3. Containers are allocation and control boundaries

Container metrics typically come from the runtime, cgroups, or Kubernetes sources. They describe resources within the container scope, not the entire host.

On Linux, cgroups organize processes in a tree and enable resource accounting/control. Certain cgroup statistics include child groups; that scope must be accounted for when aggregating. [Linux cgroup v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html).

A container can:

- Be capped to less CPU than the host's capacity.
- Have its own memory limit.
- Run multiple processes or threads.
- Use filesystems, volumes, and networks per runtime configuration.
- Restart and start a new lifecycle.
- Share certain resources with other containers per deployment model.

Therefore, "the host has free resources" and "the container has headroom" are two separate questions to check individually.

### Pod is not automatically equal to the app container

A Pod can contain app, proxy, and helper containers. Total pod resources can rise because of a sidecar while the app runtime barely changes.

When reading a total number, identify whether it belongs to:

1. The app container.
2. A sidecar.
3. The whole pod.
4. The whole workload across pods.
5. The node running the workload.

Do not use pod-wide numbers to conclude the app process grew by the same amount without inspecting individual containers.

## 4. Applications have internal runtime resources

An application both consumes OS resources and manages its own pools and limits.

| Application component | Example symptom | Additional signals needed |
|---|---|---|
| Heap | Object memory rises, GC changes | Runtime metrics, allocation/heap analysis |
| Threads or concurrency | Thread pool saturated, queued work | Threads, queues, profiles |
| Connection pool | Waiting to acquire connections | Pool metrics, traces, logs |
| Event loop | Tasks delayed | Appropriate event-loop/runtime metrics |
| Cache | Hit ratio and size shift | Cache metrics alongside footprint |
| Business queues | Backlog grows | Queue depth, throughput, age |
| Business code | One CPU-heavy operation | Profiles or custom instrumentation |

Datadog runtime metrics provide data on memory, GC, and concurrency depending on language/configuration. In Java, `jvm.heap_memory` is heap used, distinct from heap committed or heap max. [Runtime metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/).

### Application limits can be tighter than container limits

An API might have a max connection pool of 20 while the container still has spare CPU and RAM. When requests hold connections long, new requests can queue even when infrastructure resources are not high.

Adding CPU will not directly solve pool waiting if the cause is slow queries or unreturned connections.

Similarly, a single-threaded processing loop can saturate one CPU while other cores on a multi-core host sit idle. Understanding that bottleneck requires checking concurrency models and profiles, not just host utilization.

## 5. Reading requests and limits in Kubernetes

In Kubernetes, requests participate in scheduling decisions; usage can exceed request when conditions permit. Limits are a different boundary: CPU is typically enforced via throttling, whereas memory can lead to OOM kills under pressure when exceeding limits. [Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

Example container configuration:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

This example illustrates semantics, not recommended allocation levels.

| Value | How to interpret |
|---|---|
| CPU request 500m | Request equivalent to 0.5 CPU |
| CPU limit 1 | Configured limit equivalent to 1 CPU |
| Memory request 512Mi | Value used in placement/scheduling decisions |
| Memory limit 1Gi | Memory boundary to verify at runtime |

Usage exceeding request is not automatically an error. A container using 700m CPU with a 500m request and 1 CPU limit can be completely valid.

Do not treat `request` as actual consumption or a meter of resources already used. Do not treat `limit` as an amount the workload is guaranteed to receive instantaneously.

### Capacity, allocatable, and requests differ

Node capacity describes machine capability. Allocatable is what can be scheduled to pods after configured system reservations. Requests are the declared demand of workloads.

A pod can stay `Pending` due to insufficient room under requests even when current usage charts look low. That is a scheduling decision, not a contradiction with instantaneous usage measurements.

When a cluster uses pod-level resource configuration or newer allocation features, check actual version and configuration. Do not always sum container limits and assume that is the only effective boundary.

## 6. CPU: one usage amount, multiple valid ratios

Suppose a checkout container has:

```text
Host: 8 logical CPUs
CPU request: 0.5 CPU
CPU limit: 1 CPU
Observed CPU usage: 0.9 CPU
```

The same 0.9 CPU produces three ratios:

| Denominator | Calculation | Result | Meaning |
|---|---:|---:|---|
| Whole host | 0.9 / 8 × 100 | 11.25% | Relative share of 8 CPUs |
| Request | 0.9 / 0.5 × 100 | 180% | Usage relative to declared demand |
| Limit | 0.9 / 1 × 100 | 90% | Usage relative to container limit |

All three ratios can be accurate. They answer different questions.

180% of request does not mean the container violated its CPU limit. 11.25% of host does not mean the container is permitted to use nearly 7 more CPUs.

### Convert units before dividing

Datadog CPU metrics use different units. For instance, `container.cpu.usage` and `container.cpu.limit` are expressed in nanocores; `kubernetes.cpu.limits` uses cores, while `kubernetes.cpu.usage.total` uses nanocores. [Container metrics](https://docs.datadoghq.com/integrations/container/), [Kubernetes data collected](https://docs.datadoghq.com/containers/kubernetes/data_collected/).

```text
1 core = 1,000 millicores = 1,000,000,000 nanocores
900,000,000 nanocores = 900 millicores = 0.9 core
```

Do not divide 900,000,000 nanocores by a 1-core limit and slap a percent sign on it. Convert to the same unit first.

A name containing `total` does not prove it is a cumulative counter requiring rate. Read metric type and description in Metrics Catalog or source documentation.

### Example formula in a dashboard

When two metrics share container identity and unit:

```text
a = avg:container.cpu.usage{env:staging,service:checkout} by {container_id}
b = avg:container.cpu.limit{env:staging,service:checkout} by {container_id}

CPU usage in cores: a / 1000000000
CPU usage vs limit (%): 100 * a / b
```

This is an illustrative query and formula pattern. Only use tags/grouping that actually exist on both sources, and confirm each group corresponds to the right container.

If limit is missing, zero, represents unbounded, or is meaningless per the runtime, the ratio must be treated as undefined per dashboard policy. Do not treat it as 0% usage.

## 7. CPU throttling and host contention are two distinct mechanisms

### Container hitting its limit

The host may have spare CPU while the container exhausts its quota during certain intervals. Multiple threads running in parallel can burn through the budget quickly and then wait.

Average usage over a long window can be below the limit while still experiencing throttling during short bursts. Therefore, inspect limit, usage, throttling data, and latency together.

Hypothetical example:

```text
Load arrives in bursts.
Container has a 1 CPU limit.
Several brief intervals exhaust quota.
Quiet intervals follow each burst.
One-minute average is only 0.6 CPU.
```

You cannot use the 0.6 average to conclude the boundary was never hit.

### Host under contention

A container that never hits its quota can still slow down when the host has heavy competing CPU work or other pressure.

| Symptom | Direction to verify |
|---|---|
| Throttling rises, host relatively idle | Container limits and bursts |
| Multiple containers slow together on one node | Shared node pressure |
| Only one process spikes CPU | Specific workload or code behavior |
| One CPU busy, host total not high | Concurrency limits or hot thread |
| Low CPU yet slow requests | Waiting on I/O, locks, pools, or dependencies |

Each row is a hypothesis to verify, not a guaranteed diagnosis.

### Why don't two CPU metric families match exactly?

Datadog explains that `kubernetes.cpu.*` and `container.cpu.*` can differ due to different underlying sources and calculation timestamps. Before concluding the Agent is wrong, compare sources, intervals, tags, and aggregations. [Discrepancies in Kubernetes CPU usage metrics](https://docs.datadoghq.com/containers/faq/cpu-usage-metrics/).

Do not sum two metric families if they describe the same usage of the same container. They may be two observations of one entity, not two independent CPU quantities.

## 8. Memory: nested layers must not be summed arbitrarily

Example observation at one instant:

```text
Host: 32 GiB RAM, usable 10 GiB
App container: usage 900 MiB, limit 1,024 MiB
App process: RSS 780 MiB
JVM: heap used 420 MiB, heap max 768 MiB
```

Do not add 900 + 780 + 420 to claim the application uses 2,100 MiB. These quantities have overlapping scopes.

| Quantity | Role |
|---|---|
| Host usable | Machine-wide memory context |
| Container usage | Accounting within container/cgroup scope |
| Process RSS | Resident portion as measured by the OS |
| Heap used | Object heap currently used by the runtime |
| Heap max | Heap limit per config/runtime |
| Memory limit | Effective container boundary limit |

### Heap is not full, yet container can still run out of memory

Beyond heap, a process holds threads/stacks, code, native regions, direct buffers, and other components. Container accounting can also include page cache or kernel structures depending on OS/cgroup.

Cgroup v2 documentation describes memory accounting for user memory, page cache, kernel structures, and socket buffers. Thus container memory is not another name for heap. [cgroup v2 memory accounting](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html#memory).

If heap max sits close to memory limit, off-heap portions may lack headroom. Yet do not rely on a fixed heap-to-limit ratio for all runtimes and workloads either. Measure footprint across load, startup, concurrency, and key behaviors.

### RSS, usage, and working set

Datadog has separate fields such as `container.memory.usage`, `container.memory.rss`, `container.memory.working_set`, and `container.memory.cache`. They are not interchangeable merely because all use bytes. [Container memory metrics](https://docs.datadoghq.com/integrations/container/).

Working set does not automatically prove "all of it is non-reclaimable memory"; cache does not automatically prove "evictable immediately with zero impact". Read definitions per measurement source and compare against actual pressure.

Do not subtract heap used from RSS and call the remainder exact native memory. The two measurements have different semantics and timestamps; use appropriate runtime/native memory tooling for deep analysis.

## 9. OOM, runtime exceptions, and eviction must be separated

Three events can produce the symptom "application stopped" yet belong to different layers:

| Event | Layer to investigate | Evidence to look for |
|---|---|---|
| Runtime out of heap or managed region | Application/runtime | Exceptions, GC, heap, and config |
| Container/process OOM killed | OS/cgroup | Termination reason, memory events, usage/limit |
| Pod evicted due to node pressure | Node/Kubernetes | Pod events, node conditions, resource pressure |

Kubelet can perform node-pressure eviction when resources such as memory, disk, or inodes come under pressure. This does not mean every case is caused by a container exceeding its individual memory limit. [Node-pressure eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/).

In a 1 GiB container limit example, 10 GiB usable on the host does not rule out an OOM inside the container boundary. Conversely, a container below its limit can still be affected when the node runs short on resources.

### Read data prior to the new lifecycle

After a restart, a process may use very little RAM and heap may look normal. Inspect the window before the restart and the prior lifecycle.

Record container identity, start time, restart count, and version. Do not stitch data from the old process onto the new process and treat it as one continuous time series.

A single exit code is insufficient to finalize root cause. Combine state, events, logs, and relevant metrics.

## 10. Disk and network also have multiple scopes

### Disk

Distinguish:

- Filesystem capacity on the host.
- Container writable layer.
- Pod/workload ephemeral storage.
- Persistent volumes or volumes from external storage systems.
- I/O generated by processes or containers.
- Latency of the device or storage service.

A container writing files can fill a shared filesystem, impacting other workloads. A volume with plenty of free capacity can still suffer high I/O latency.

Do not sum usage metrics across overlapping mounts on the same device and conclude total disk used doubled. Reconcile mounts, devices, volumes, and scope.

### Network

An application request can pass through the app process, sidecar/proxy, network stack, and host device. Traffic observed at different layers can overlap.

Total bytes sent on the host do not directly tell you bytes for a single API endpoint. Low network latency does not prove a dependency processes work quickly.

| Question | Priority signal |
|---|---|
| Is the host overloading a device or link? | Host/network metrics |
| Which container generates traffic? | Container/network attribution |
| Which dependency slows requests? | Relevant traces and network telemetry |
| Is the app waiting on pools or I/O? | Runtime/pool metrics and traces |
| Which file/volume is full? | Filesystem/volume metrics with workload metadata |

As with CPU and memory, first determine object, unit, and collection source.

## 11. Tags connect layers, yet do not automatically align scope

Datadog Unified Service Tagging uses `env`, `service`, and `version` to correlate telemetry. These tags help filter and compare data across metrics, logs, and traces. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

An investigative identifier set may include:

| Purpose | Suitable metadata |
|---|---|
| Logical service | env, service, version |
| Workload location | cluster, namespace, node |
| Deployment instance | pod/container identity |
| Process lifecycle | PID paired with host/container and start time |
| Specific request | trace ID/span ID when available |
| Storage resource | device, mount, volume |

Having `service:checkout` on a metric does not prove that metric measures only checkout request CPU. It still depends on source and how tags were attached.

For instance, a host runs multiple services. If all host metrics receive a service tag from a broad config, a service query may return host totals. Read metric scope before using tags to assign blame.

### Checking joins between usage and limits

To compute per-container ratios, usage and limit must join on the same entity. If usage groups by container while limit groups by deployment, a formula could divide one instance by the sum of limits across the entire group.

Standardize grouping and confirm group counts before creating monitors.

Do not assume VM hostnames, Kubernetes node names, and display names in another tool are always identical. Use actual metadata mapping to avoid mismatched links.

## 12. Aggregations can hide or invent problems

### Sum and average answer different questions

Suppose before scale-out there are 4 replicas, each using 0.5 CPU. After scale-out there are 8 replicas, each still using 0.5 CPU.

| Time | Replicas | CPU per replica | Total CPU |
|---|---:|---:|---:|
| Before | 4 | 0.5 | 2 CPU |
| After | 8 | 0.5 | 4 CPU |

Total doubling does not prove each instance became less efficient. Also compare throughput, latency, and work performed per instance.

Conversely, a low average can hide one hot container. Look at distributions or individual instances when hunting outliers.

### Group ratio versus per-container ratio

Two containers have:

| Container | Usage | Limit | Usage/limit |
|---|---:|---:|---:|
| A | 0.9 CPU | 1 CPU | 90% |
| B | 0.1 CPU | 3 CPU | 3.33% |

```text
Ratio of total usage / total limit
  = 1 / 4 = 25%

Average of the two ratios
  = (90% + 3.33%) / 2
  ≈ 46.67%
```

The two numbers mean different things. Both can hide A sitting near its limit if you look at just one aggregate figure.

### Do not sum overlapping parts

Common aggregation mistakes:

- Summing host memory with container memory on the same host.
- Summing container memory with RSS of processes inside it.
- Summing two CPU metric families measuring the same container.
- Summing metrics on parent and child cgroups where one includes the other.
- Mixing old and new workload data during a rollout without accounting for count.

Before summing, confirm the series represent independent parts of the total you want to measure.

## 13. Resolution and missing data affect conclusions

A restart from a memory spike can happen between two polling samples. A chart not showing the exact peak does not mean the peak never happened.

A metric with no data does not mean the resource is 0 either. Causes to distinguish:

| Possibility | How to check |
|---|---|
| Workload exited or restarted | Lifecycle and events |
| Collector/Agent error | Status, check health, submission errors |
| Filter excluded data | Active collection policy |
| Metric unsupported in environment | OS, runtime, and version |
| Tags changed after rollout | New grouping and metadata |
| Wrong time range | Timestamp and timezone |
| Pipeline latency | Fresh data after reasonable wait |

When comparing two layers, keep the same time window and understand rollups. A 2-second CPU peak cannot be compared as the same measurement against a 5-minute average.

If establishing post-deploy trends, use a window long enough to cover warm-up and realistic load. If investigating short spikes, prioritize evidence with matching resolution and lifecycle data.

## 14. Connecting resources to service experience

Resources are operational inputs and constraints. Application health must also be measured by work performed and outcomes.

| Resource signal | Compare against |
|---|---|
| CPU rises | Throughput, latency, queues, errors |
| Memory rises | Load, concurrency, process age, GC, restarts |
| I/O rises | Batches, queries, storage latency |
| Network rises | Request volume, payload size, dependencies |
| Threads rise | Workload, pools, wait times |
| Replica count rises | Throughput per replica and total footprint |

A high-CPU worker may be completing batches efficiently. A low-CPU API may be waiting on a database for a long time.

Trace View lets you inspect request paths and durations along with related context when available. Span duration reflects operation wall time in the trace; it is not directly process CPU time. [Datadog Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

For example, a request taking 2 seconds may spend most of it waiting on I/O. Do not infer "2 seconds latency" equals "2 CPU-seconds".

### Use three types of evidence

1. Service symptom: what is slow or failing?
2. Resource boundary: where is a constraint or pressure?
3. Application mechanism: what work or wait explains the symptom?

Having all three layers leads to better actions than merely seeing one line cross a threshold.

## 15. Investigation workflow across the same workload

### Step 1: fix entity and time window

Record service, environment, version, pod/container, node, and incident window. Determine whether the workload scaled or restarted during the window.

### Step 2: read application health

Check latency, errors, throughput, and queues. Pick representative requests or tasks to investigate.

### Step 3: check container

Compare usage with effective limits; inspect throttling, memory, restarts, and sidecars. Separate the app container from pod totals when needed.

### Step 4: check host

Inspect neighboring workloads, CPU/memory pressure, disk, and network. Determine whether the incident is local to one node or broader.

### Step 5: check runtime/code

Use process metrics, runtime metrics, traces, logs, or profiles to understand processing steps and waits.

### Step 6: propose changes with re-measurement

Examples:

| Hypothesis | Verification check |
|---|---|
| CPU limit too low for bursts | Compare throttling/latency in a controlled config test |
| A function consumes high CPU | Profile under representative load |
| Native memory growing | Compare RSS, heap, and proper native memory tools |
| Sidecar causing pressure | Separate per-container usage and sidecar behavior |
| Node contention | Compare affected node with a control node |
| Connection pool saturated | Pool waits, traces, and concurrent work count |

Do not simultaneously change replica count, heap, CPU limit, and thread pool and then guess which change solved the incident.

## 16. Case study: host idle yet checkout latency increases

Exercise data:

```text
Host: 8 CPUs
Checkout container:
  request = 0.5 CPU
  limit = 1 CPU
  observed usage = 0.9 CPU average in observation window

Host utilization:
  not high

Application:
  p95 rises when load arrives in bursts
  throttling increases in the same window
  heap and RSS relatively stable
```

### Correct reading

Checkout usage is only 11.25% of the host's 8-CPU capacity, yet already 90% of the container's CPU limit. An idle host does not rule out a container constrained by its quota.

This is a hypothesis consistent with the data, not yet enough to conclude that merely raising the limit is the final fix.

### Next verification steps

- Check profiles for unexpected CPU work.
- Verify whether workload bursts and concurrency match assumptions.
- Test a config change in canary while keeping load comparable.
- Measure p95, throttling, throughput, and total CPU after the change.
- Assess node capacity before rolling the configuration out to all replicas.

If latency improves while total CPU/throughput align, the hypothesis is strengthened. If throttling drops yet latency stays high, continue checking dependencies or in-app limits.

### An ungrounded action

Increasing thread count just because the host has spare CPU can make the container burn through quota faster and wait even more. Decisions must be based on the workload's actual boundaries.

## 17. Case study: heap has room yet container restarts

Exercise data:

```text
Container memory limit: 1 GiB
Heap max: 768 MiB
Heap used near incident time: ~420 MiB
Process RSS and container memory rise with load
Termination reason needs verification against OOM
Host still has plenty of usable memory
```

### Questions to ask

- Is off-heap memory growing?
- Did thread count, buffers, or concurrent work change?
- Is a memory-backed volume or cache involved?
- Did the last metric sample before restart miss a spike?
- Does the effective limit match the intended manifest?
- Was the event caused by container limit or node pressure?

Do not conclude "heap is not full so OOM is impossible". Nor conclude "RSS minus heap is exact native leak".

### Evaluating options

Raising the memory limit may reduce immediate risk if the cause fits, yet requires assessing node headroom and total replicas. Lowering heap can free room for other regions while increasing GC pressure. Fixing the source of rising allocation or concurrency can be the long-term solution.

Each option needs a test scenario, comparison baseline, and rollback criteria.

## 18. Designing a dashboard distinguishing three layers

An investigation dashboard should share filters while keeping scope labels explicit:

| Area | Suggested content |
|---|---|
| Service | Throughput, errors, latency, queues |
| Runtime/process | Heap, GC, threads, process CPU/RSS |
| Container | CPU usage/limit, throttling, memory usage/limit, restarts |
| Pod/workload | Replicas, rollouts, instance distribution |
| Host/node | CPU, usable memory, I/O, network, pressure |
| Changes | Deploys, restarts, scaling, and relevant config changes |

Title charts with explicit units and denominators:

```text
Container CPU — cores
Container CPU — % of limit
Container memory — MiB
JVM heap used/max — MiB
Host usable memory — GiB
Checkout p95 latency — ms
```

Avoid titles like just "CPU %" or "Memory" if the dashboard mixes multiple layers.

Use the same time range when comparing, yet do not force every graph to use the same aggregation if doing so destroys meaning. Document key aggregations and how missing data is handled.

You do not need every container ID on long-term metrics if the goal is tracking service trends. Keep dimensions aligned with the question to manage cardinality, while offering drill-down paths when instance investigation is needed.

## 19. Applied exercise

You receive an alert that checkout latency increased. The dashboard shows:

- Host CPU 25%.
- App container CPU 800 million nanocores.
- Container CPU limit 1 billion nanocores.
- CPU request 400m.
- Container memory 850 MiB, limit 1 GiB.
- Heap used 350 MiB, heap max 700 MiB.
- Proxy sidecar shows rising CPU.
- No container lifecycle info in the screenshot.

Complete the following:

1. Convert CPU usage to cores and millicores.
2. Calculate usage relative to request and limit.
3. Explain why 25% host CPU is not enough to conclude the app still has headroom.
4. State why container memory must not be summed with heap used.
5. Select data needed to separate app, proxy, and node contention.
6. Select data needed to check for OOM, restarts, and missed spikes.
7. Formulate three hypotheses with verification checks.
8. Propose one canary change and evaluation criteria.
9. Design a dashboard with clear scope labels, units, and grouping.

The CPU calculation yields 0.8 core, equal to 800m, which is 200% of request and 80% of limit. Each ratio must carry its exact meaning rather than being used interchangeably.

A strong operational conclusion clearly states which layer's resource is under pressure, which workload is impacted, which application evidence explains the impact, and what still needs verification.