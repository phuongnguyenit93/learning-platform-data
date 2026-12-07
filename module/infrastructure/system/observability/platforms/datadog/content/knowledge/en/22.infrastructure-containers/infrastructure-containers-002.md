# Monitoring CPU, Memory, Disk I/O, Network, and Filesystems

## 1. Learning Objectives

A slow service may be caused by insufficient CPU, a throttled container, memory pressure, high storage latency, or network connectivity problems. However, "high CPU", "full RAM", or "disk nearly full" are only symptoms at a given scope, not root-cause conclusions.

Monitoring infrastructure in Datadog requires connecting measurements to the right entity, the right unit, and the impact on workloads. Available CPU on a host does not mean a container still has quota. Free bytes on a filesystem do not mean inodes remain. Low network throughput does not prove downstream connections are fast.

After this lesson, you will be able to:

- Select the right scope across host, process, container, filesystem, device, and interface.
- Distinguish CPU utilization from signs of saturation or throttling.
- Read available memory, cache, RSS, container limits, and OOM in context.
- Separate disk I/O performance from filesystem capacity and state.
- Read network throughput, errors, drops, and connections without double counting.
- Design dashboards, alerts, and an investigation loop connecting metrics with APM/logs.

Conceptual examples focus primarily on Linux and containers. Windows, runtimes, cgroup versions, and storage/network stacks may provide different measurements. Specific metric names must be verified against your integration, Agent, and actual collected data.

## 2. Start from the right entity

```mermaid
flowchart TD
    A[Service and requests] --> B[Process or container]
    B --> C[Host or node]
    C --> D[CPU and memory]
    C --> E[Block device and storage backend]
    C --> F[Network interface and connection path]
    B --> G[Filesystem mount or volume]
    G --> E
```

One service can run across multiple hosts; one host can run multiple containers. A filesystem can reside on a logical volume or remote storage. An interface can be physical, virtual, or loopback.

Before reading a chart, note:

```text
Resource being viewed:
Which host/node/container/process:
Related service/env/version:
Which integration or source provides the metric:
Unit and metric type:
Limit or denominator:
Time window and aggregation method:
```

If a CPU metric is node-wide while latency belongs to a single container with a small limit, the two numbers do not share the same denominator. If a disk metric is for a block device while write errors happen on a remote volume, determine the storage relationship first.

## 3. Usage, saturation, and errors

Each resource can be read across three categories:

| Category | Meaning | Examples |
|---|---|---|
| Usage | How much of the resource is being used? | CPU time, memory bytes, I/O bytes/second |
| Saturation or pressure | Is work waiting for the resource? | Queues, throttling, memory pressure, I/O latency |
| Errors and impact | Is work failing or slowing down? | OOM, write errors, packet drops, timeouts, P95 latency |

A heavily utilized resource may be working efficiently without causing saturation. Conversely, low average utilization can hide a single core, a single container, or a brief window hitting a limit.

Do not pick one universal threshold across all five resource groups. Alerts should match capacity, workload, response time, and acceptable impact.

## 4. Measurement sources in Datadog

The Datadog Agent provides system checks; container integrations add container/runtime perspectives. Some metrics are only available on certain operating systems or configurations.

Examples of metric names from the System check:

| Metric | Meaning to read |
|---|---|
| `system.cpu.user` | Percentage of CPU time in user space |
| `system.cpu.system` | Percentage of CPU time in kernel space |
| `system.cpu.idle` | Percentage of CPU time idle |
| `system.mem.pct_usable` | Usable RAM over total, as a fraction |
| `system.io.await` | Average I/O time including wait and service, on supported platforms |

Verify units and conditions at [System Check](https://docs.datadoghq.com/integrations/system/). A metric that is already a percentage or rate should not have an extra rate function mechanically applied to it.

If you use host metrics via OpenTelemetry or cloud sources, names, units, and collection intervals may differ. Do not treat two metrics both containing the words CPU or memory as interchangeable before checking their semantics.

## 5. CPU: what is running and is anything waiting?

CPU metrics by state help distinguish application work, kernel work, and other states. However, you must understand how they are normalized per core, host, or quota.

Investigation questions:

- Did CPU rise because traffic increased or because each request costs more processing?
- Did user time or system time rise?
- Is one core busy while other cores are idle?
- Are there run queues, scheduler delays, or throttling matching the symptoms?
- Is a background job competing for the same resource?
- Does the VM show signs of waiting for hypervisor resources according to supported metrics?

`100 - idle` does not always equate to CPU actually running application code; states like iowait have distinct semantics. Likewise, do not add every state from any source and assume the sum must be exactly 100%, as categorization and potential overlap depend on the OS.

On Linux, load average is not a CPU percentage. It relates to runnable tasks along with certain waiting states as defined by the system. High load must be read alongside core count, task states, and I/O—do not automatically conclude you simply need more CPU.

## 6. Container CPU and quotas

A 16-core host may run a container limited to the equivalent of 2 cores. If the container uses 1.2 cores:

```text
Relative to 16-core host: 1.2 / 16 = 7.5%
Relative to 2-core limit: 1.2 / 2 = 60%
```

Same CPU amount, two different ratios. If the application hits its limit, a low host chart does not rule out a container problem.

In Datadog container data, for example `container.cpu.usage` and `container.cpu.limit` may be expressed in nanocores; convert them to the same unit before dividing. Throttling metrics have their own units and semantics. [Container data collected](https://docs.datadoghq.com/containers/docker/data_collected/).

For unit conversion:

```text
1 core = 1,000,000,000 nanocores
```

In Kubernetes, CPU request and CPU limit serve different roles. Request is used in placement/allocation decisions per platform mechanics and is not itself a usage ceiling. Limits and quota mechanisms can throttle the workload.

Read throttled time/periods according to the source and data type. Do not arbitrarily divide to call it "percentage of slowed requests"; requests and throttling time do not have a one-to-one relationship.

## 7. Connecting CPU to the application

If CPU rises alongside latency, use APM to identify the endpoint or stage. Continuous Profiler can help pinpoint CPU-consuming stacks when configuration/runtime supports it.

Example hypothesis:

```text
After deploy, throughput is similar but CPU/request increased.
APM shows in-app processing takes longer.
CPU profile has a prominent data-parsing path.
```

This is a chain of evidence worth checking, not yet proof that all latency increases come from parsing. Compare request mix, payloads, caches, and background work.

If CPU is low while latency is high, pivot to queues, I/O, locks, pools, and local limits. A thread waiting on the network may consume almost no CPU while still keeping users waiting.

Do not increase worker counts just because you want to saturate cores. For I/O-bound work, adding workers can overload downstream services; for CPU-bound work, adding threads beyond capacity can increase scheduling overhead and contention.

## 8. Memory: low free memory differs from running out of RAM

The operating system can use RAM for caches and reclaim part of it when needed. Therefore, seeing low free memory alone is usually not enough to conclude memory exhaustion.

On Linux, `MemAvailable` is an estimate of memory available for starting new applications without swapping according to the system model. It differs from `MemFree`, which only represents completely unused memory. See [Linux proc_meminfo](https://www.kernel.org/pub/linux/docs/man-pages/book/man-pages-6.16.pdf) when you need to check platform definitions.

Perspectives to include:

| Perspective | Question |
|---|---|
| Available/usable | How much headroom remains per system definition? |
| Anonymous/process memory | How much data is the application holding? |
| File cache/buffers | Which portion relates to cache and is reclaimable? |
| Swap/page activity | Is there notable memory pressure and paging activity? |
| Reclaim/pressure if available | Are tasks delayed due to memory? |
| OOM/restart | Did the system terminate a process or container? |

Do not sum memory metrics if one encompasses another. RSS, working set, cache, and usage may be calculated differently; similar names across runtimes do not guarantee identical formulas.

## 9. Container memory and limits

A container can hit its memory limit while the host still has RAM available. Check usage under cgroup/runtime mechanics, limits, OOM events, and container lifecycle.

For JVM applications, heap does not represent all process memory. There are also thread stacks, metaspace, code cache, direct/native buffers, and other regions. Raising heap close to the container limit can starve off-heap headroom.

Distinguish between:

```text
Container memory limit.
Memory accounted to that scope.
Runtime heap and live objects.
RSS/process memory.
File cache or shared pages per source semantics.
```

Working set is not automatically "absolute minimum non-reclaimable memory". Nor does an OOM automatically prove a memory leak; a large workload or an undersized limit can cause OOM without abnormal retention.

Conversely, if live memory climbs across multiple comparable processing cycles, investigate caches, object lifecycles, and appropriate memory tools. Do not call high allocation a leak without evidence that objects are retained abnormally long.

## 10. Reading restarts and counter resets

A container restart can cause memory usage to drop sharply. Looking only at the chart after the restart might make you think an optimization succeeded when the process was actually OOM-killed.

Cross-check:

- Lifecycle/restart count and termination reason if provided by the source.
- Application, runtime, and platform logs.
- Usage/limit right before disappearance.
- Traffic and tasks that were affected.
- Old/new instance identifiers.

CPU, I/O bytes, or network counters can reset when a process, container, or interface changes. Rate queries need to handle resets according to the data type and integration; do not treat a downward jump as real negative throughput.

A metric displayed as a gauge may also carry cumulative values from the source. Read metadata and usage documentation rather than guessing solely from a name containing "total".

## 11. Disk I/O differs from filesystem capacity

Two completely different questions:

```text
I/O performance: are reads/writes slow or throttled?
Filesystem capacity: are there space, inodes, and write permissions to store data?
```

A volume with 80% free capacity can still suffer high I/O latency. A nearly full filesystem may write fast into its remaining space yet be about to fail due to insufficient capacity.

Block devices, partitions, logical volumes, RAID, filesystems, and network volumes do not have a one-to-one mapping in every system. Determine the mapping from the application path to the mount/volume and storage backend before picking charts.

In containers, the writable layer, bind mounts, persistent volumes, and tmpfs have different semantics. A volume on tmpfs also consumes memory. An overlay layer may share backing storage across multiple containers, so summing capacity per container can double count.

## 12. Dimensions of disk I/O

| Measurement | What it helps ask | Interpretation limitation |
|---|---|---|
| Read/write throughput | How many bytes are transferred per second? | High does not mean saturated; low does not mean healthy |
| Read/write IOPS | How many I/O requests per second? | Not equivalent to business request count |
| I/O latency/await | How long does each request take in the measured scope? | Averages can hide tail latency; know whether queueing is included |
| Queue/in-flight | How much work is queued or in progress? | Must be read with concurrency and device capability |
| Busy/utilization | How much time is the device active per source definition? | Not automatically percent of remaining bandwidth or capacity |
| Errors/timeouts | Is storage returning errors or failing to respond in time? | Needs comparison across application layer and backend |

One large sequential request and many small random requests create different pressure. Two workloads both at 100 MiB/sec can differ dramatically in IOPS and latency.

With cloud storage, IOPS, throughput, or burst credit limits may require provider-specific data. Host I/O metrics alone do not fully describe backend limits.

Do not read device utilization near 100% as a universal conclusion that every device has exhausted capacity. Devices have varying concurrency and queue depths; you need latency, backlog, and capacity configuration to evaluate them.

## 13. Cache, fsync, and measurement boundaries

An application write may complete in cache before data is flushed to the device, depending on the API and durability requirements. An operation requiring durable synchronization may wait longer. Consequently, bytes written by the application, bytes written by the device, and request duration do not necessarily align in every window.

Questions to verify:

```text
At which API is the application measuring?
Is flush/fsync or transaction commit required?
What caching, compression, or batching does data pass through?
Is storage local or remote?
Are there retries or write amplification?
```

A slow database span can include storage waits, locks, or other server work. Low I/O on the application host does not rule out the database server being slow on its own storage.

Do not automatically add I/O of both a logical device and a physical device backing the same work and call it total business bytes. Pick the measurement layer that answers your question and document the scope.

## 14. Filesystems: bytes, inodes, and write state

Track at minimum remaining space, growth rate, and inodes if the filesystem uses that concept. Running out of inodes can prevent creating new files even when plenty of bytes remain.

Example Disk integration metrics include `system.disk.free`, `system.disk.in_use`, `system.fs.inodes.free`, and `system.fs.inodes.in_use`. `in_use` is described as a fraction; do not confuse 0.9 with 0.9%. Available metrics and service checks also depend on configuration/platform. [Disk integration](https://docs.datadoghq.com/integrations/disk/).

Beyond capacity, check:

- Did the filesystem switch to read-only?
- Does the required mount or volume still exist?
- Is a user/project/container quota smaller than the total filesystem capacity?
- Does the process have write permissions and available file descriptors?
- Which logs, caches, temporary files, or spools are growing?

Do not assume that a filesystem with plenty of free bytes guarantees the application can write. Permissions, quotas, read-only state, and backend errors are separate conditions.

## 15. Forecasting headroom instead of just a percentage

A 500 GiB volume at 95% usage has roughly 25 GiB left by simple arithmetic. Whether that is critical also depends on growth rate and response time.

Suppose usable headroom is 120 GiB and it grows steadily at 2 GiB/hour:

```text
Time until headroom runs out ≈ 120 / 2 = 60 hours
```

This is a linear forecast based on assumptions. Bursts, retention jobs, reserved space, quotas, and workload growth can change the outcome.

Use absolute thresholds, percentages, and trends together where appropriate. For inodes, file count growth rate may also be needed. A large-capacity host may need different alerting from a small volume holding critical data.

Do not automatically delete data just because a metric crosses a threshold without a policy. In particular, deleting a file still held open by a process may not free disk space until the file handle is closed; check system state and how the application manages files.

## 16. Network: throughput is not latency

Network metrics can include bytes/packets sent and received, errors, drops, and connection states per source. They do not by themselves show full DNS, connect, TLS, or server-side processing time.

For example, Network check metrics `system.net.bytes_sent` and `system.net.bytes_rcvd` represent bytes per second on a device. Do not apply an extra rate function just because the name contains "bytes"; check source metadata. [Network integration](https://docs.datadoghq.com/integrations/network/).

If you need to convert bytes/second to bits/second:

```text
bits/second = bytes/second × 8
```

Keep decimal and binary units clear when comparing bandwidth. A chart in MiB/sec and a limit in Gbit/sec require consistent conversion.

Low throughput can still accompany DNS failures, packet loss, retransmissions, or a slow downstream service. High throughput may simply reflect a legitimate batch transfer. Read it alongside latency, errors, and platform quotas if available.

## 17. Interfaces, virtual networks, and double counting

A packet can traverse multiple interfaces in a host/container topology. Summing host NIC, bridge, veth, and container interfaces can count the same traffic across multiple layers.

Before summing:

```text
Which interface is the boundary to measure?
Are loopback or tunnels present?
Is the metric per host or per namespace/container?
Are there old/new interfaces due to restarts?
Is there bonding or multiple network paths?
```

Comparing against capacity must also use the right layer. A virtual interface does not necessarily have a meaningful finite line rate like a physical NIC. Cloud instances also have their own bandwidth or packets/second limits.

Drops, errors, and TCP retransmissions are distinct signals. A drop counter at one layer does not prove end-to-end packet loss for every request. Inspect the location, cause, and correlation with relevant connections.

High connection counts are also insufficient to conclude a leak. Read connection states, churn, workload, and limits such as conntrack or file descriptors where relevant.

## 18. Designing dashboards around questions

An investigation dashboard should allow filtering by service/env, host/node, workload/container, and time range within the scope of tags that actually exist.

You can structure it as:

| Section | Content |
|---|---|
| Impact | Request rate, errors, P95/P99 latency, or business outcomes |
| CPU | Host states, container usage/limit, relevant throttling/queues |
| Memory | Usable, process/container usage/limit, GC, OOM/restarts |
| Storage I/O | Read/write throughput, IOPS, latency, queues/errors |
| Filesystem | Free bytes, fraction used, inodes, mount/volume |
| Network | Throughput by interface, errors/drops, connections, and app data |
| Changes | Deploys, scaling, restarts, and scheduled jobs with evidence |

Some metric queries to start checking hosts in Metrics Explorer:

```text
avg:system.cpu.user{*} by {host}
min:system.mem.pct_usable{*} by {host}
max:system.disk.in_use{*} by {host,device}
```

Confirm that tags like `device` exist on the metric you use, then replace `*` with an appropriate scope. This is a starting point for reading data, not a complete alerting configuration.

Do not attach a service tag to every host metric if the host runs multiple services and then treat that resource as belonging exclusively to one application. Host tags and service identity have different scopes.

## 19. Avoid averages hiding local problems

Suppose one host is at 100% CPU and nine others are at 10%. The simple average is 19%. A dashboard showing only the fleet average can hide the busy host.

Similarly, averaging filesystem usage across multiple mounts can hide a small critical volume that is full. Total fleet memory headroom also does not help a container hitting its own memory limit.

Use group-by on the right entity together with top/bottom, max/min, or distributions depending on the question. Do not use max for every metric out of habit; it can also reflect just a brief spike or noisy data.

When computing aggregate ratios, distinguish:

```text
Average of ratios.
Ratio of total usage to total capacity.
Ratio of a single resource.
```

They can yield different results when capacities are unequal. State your objective before choosing the aggregation.

## 20. Operationally meaningful alerts

Alerts should tie to actionable situations, such as:

- Sustained CPU pressure/throttling accompanied by impact or significantly reduced headroom.
- Low memory headroom, rising pressure, or relevant OOM/restarts.
- I/O latency/backlog exceeding baseline while workloads slow down.
- Filesystem/inodes approaching an actionable threshold, or growth rate leaving too little time remaining.
- Network errors/drops or platform limits coinciding with connection impact.

Thresholds and durations must match the system. A multi-minute window can reduce noise for steady resources yet miss brief bursts that cause errors; check collection resolution and detection goals.

Design no-data behavior around resource lifecycles. An old container disappearing during a rollout differs from a critical host losing its Agent. Do not convert missing data to zero by default because zero can be misread as a healthy resource.

Separate symptom alerts from impending exhaustion alerts when helpful. Alerts should name the exact host/container/device/mount along with investigation details, avoiding generic "high disk" alerts across the whole fleet.

## 21. Investigation loop connecting signals

A practical workflow:

1. Identify impact and time range using APM or application metrics.
2. Select the relevant service/env/version and instances.
3. Navigate to the host/container using matching metadata; check CPU, memory, I/O, network, and filesystems.
4. Look for concurrent changes: deploys, scaling, restarts, jobs, data growth, or downstream changes.
5. State a concrete hypothesis and pick evidence that distinguishes it from alternative hypotheses.
6. Apply a properly scoped change, then re-measure workload and outcomes.

For example, API latency rises, host CPU is low, but container throttling increases: check container quota and CPU demand. Write errors increase, disk I/O is not busy, yet inodes are nearly exhausted: check file counts and retention policies. Network bytes are low while HTTP clients time out: inspect DNS/connect/TLS/downstream rather than merely increasing bandwidth.

Time correlation alone does not prove causation. If multiple resources change at the same time, determine order, dependency paths, and a verification check that can falsify the hypothesis.

## 22. Bounded lab practice

Use a lab environment, synthetic data, and isolated resources. Do not fill up a shared filesystem, intentionally trigger OOM, or saturate a shared network for this exercise.

Prepare small scenarios:

| Scenario | What to observe |
|---|---|
| Bounded computation | Host/container CPU and latency |
| Small, controlled allocation | Memory/GC compared with a leak conclusion |
| Reading/writing a bounded set of lab files | Throughput, IOPS, and cache boundaries |
| Creating a finite number of small files | Bytes and inodes as two distinct dimensions |
| Sending a synthetic payload of known size | Bytes/sec, units, and selected interface |
| Planned lab restart | Lifecycle, counter resets, and old/new data |

For each case, record:

```text
Host/container/process and metric source:
Resource limits:
Workload and timing:
Metric/unit/query/grouping:
Application outcome:
Observed resource changes:
What cannot yet be inferred:
Lab resources/files cleaned up within scope:
```

If a metric is missing due to OS/runtime/configuration, document the limitation rather than substituting a similarly named metric whose semantics you have not verified.

## 23. Self-check questions

1. Does low host CPU rule out a container running out of CPU quota?
2. Do CPU request and limit play the same role in container environments?
3. Why is load average not a CPU percentage?
4. How does low free RAM differ from memory pressure?
5. Does JVM heap equal total process/container memory?
6. Why does a restart dropping memory not prove the application has been fixed?
7. How does I/O throughput differ from filesystem capacity?
8. What error can happen when bytes remain but inodes are exhausted?
9. Does high device utilization automatically prove all storage is out of capacity?
10. Why should you not arbitrarily sum bytes across NIC, bridge, and container interfaces?
11. If a network metric is already in bytes/second, do you need to apply rate just because the name contains "bytes"?
12. Which local resources can a fleet average hide?

Read every measurement together with its entity, unit, limits, and workload impact. When you accurately connect CPU, memory, disk I/O, network, and filesystems with traces and logs, you can move from an anomalous chart to a testable operational hypothesis.