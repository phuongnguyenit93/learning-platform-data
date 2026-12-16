# Low RAM, Swap, and Container Memory Limits

A service may run stably at low load yet degrade once concurrent requests increase, caches warm up, or a large data-processing batch starts. Process memory grows steadily, the operating system has to reclaim page cache, swap becomes active, garbage collection pauses lengthen, or the container is terminated by the OOM mechanism. In some cases, the process stays alive yet can barely serve requests because it is continuously waiting to allocate or read memory pages from disk.

Reliability testing must determine how a system behaves when RAM is constrained, when swap is enabled or disabled, and when a container hits its memory limit. It is necessary to distinguish memory actually retained by the application, memory used by the OS as cache, memory accounted to the cgroup/container, and memory still available on the node. Looking at a single memory usage chart can lead to false conclusions.

This lesson focuses on low RAM, swap, and container memory limits; it explains how to measure, apply controlled pressure, identify OOM or swap thrashing, verify recovery behavior, and relate results to the service's SLIs/SLOs.

## 1. Why Does Low RAM Reduce Reliability?

RAM holds program code, heap, stacks, buffers, caches, in-flight data, and runtime structures. When sufficient memory is available, data access is generally fast. As pressure builds, the operating system must reclaim cache, move memory pages to swap, stall allocations, or terminate a process to protect the system.

A common degradation sequence:

1. Traffic or data size increases, increasing live objects and buffers.
2. Heap, native memory, caches, or page cache consume additional RAM.
3. Free memory shrinks; the OS reclaims cache and begins swapping if enabled.
4. Page faults, major faults, and I/O rise; request processing time lengthens.
5. Requests hold workers and connections longer, increasing in-flight request count.
6. Retries and queues further increase memory consumption.
7. The cgroup or node hits its limit; the OOM killer may terminate the container or process.
8. Restarts leave caches cold, shifting workload onto remaining instances and potentially triggering cascading failures.

Low RAM does not necessarily appear as an immediate process kill. A service may still return responses while p99 latency spikes, throughput drops, queues fail to drain, or health checks time out. Testing must measure both availability and sustained performance.

## 2. Distinguishing Memory Types and Metrics

### 2.1. Virtual Memory, Resident Memory, and RSS

Every process has a virtual address space. Not every virtual address region occupies physical RAM. A region may be untouched, memory-mapped from a file, or shared with other processes.

- **Virtual size (VSZ/VIRT):** total virtual address space mapped or reserved by the process. This metric does not equate to RAM currently in use.
- **Resident Set Size (RSS):** pages currently resident in RAM and mapped into the process. RSS may include shared pages.
- **Proportional Set Size (PSS):** divides shared pages proportionally among the processes sharing them; more useful than RSS when attributing memory cost across multiple processes.
- **Private memory:** pages belonging exclusively to the process, not shared.
- **Anonymous memory:** memory not backed directly by a file, typically including heap, stacks, and runtime allocations.
- **File-backed memory:** pages mapped from files or page cache; part of it can be reclaimed and re-read from file.

When comparing processes, containers, and nodes, you must know the scope of each metric. Summing RSS across multiple processes can double-count shared pages. Cgroup memory may include page cache and kernel memory depending on version, configuration, and measurement method.

### 2.2. Heap Is Not the Entire Process Memory

A runtime may report heap usage, yet the process also consumes native memory, thread stacks, direct buffers, JIT code, allocator arenas, native libraries, and memory mappings.

For example:

- Java heap may remain stable while RSS grows due to direct buffers or native libraries.
- Node.js heap may be low while Buffer/external memory increases.
- Python object heap may not rise proportionally with RSS because the allocator retains arenas for reuse.
- An application with many threads can increase stack memory even when heap stays flat.

Therefore, when heap metrics are flat while container memory grows, inspect native/external memory, thread count, mmap, file-backed cache, and kernel memory.

### 2.3. Working Set and Page Cache

The operating system uses RAM not claimed by applications to cache files and data. Page cache can make memory usage metrics look high even when the system can still reclaim memory.

Some dashboards display working set by subtracting reclaimable cache from total usage. This is an environment-dependent calculation, not a uniform definition across every runtime or container platform.

When evaluating a container, record all of:

- Cgroup memory current/usage.
- Anonymous memory.
- File-backed memory and page cache.
- RSS or PSS of the main process.
- Memory limit and remaining headroom to the limit.
- Memory pressure and OOM events.

Do not conclude OOM is imminent solely from high page cache; nor should you ignore page cache if the workload reads files continuously and cache cannot be reclaimed fast enough.

## 3. Container Memory Limits

### 3.1. Containers Share a Kernel Yet Have Separate Accounting and Limits

A container is not a virtual machine with dedicated physical RAM. Processes inside a container share the node's kernel and RAM, while cgroups track and limit the resources of that process group.

In Linux cgroup v2, commonly inspected files include:

| File | General meaning |
|---|---|
| memory.current | Memory currently accounted to the cgroup |
| memory.max | Hard memory limit of the cgroup |
| memory.high | High pressure threshold; exceeding it can trigger process throttling/reclaim |
| memory.peak | Peak recorded usage if supported by the kernel |
| memory.events | Counters for events such as high, max, oom, and oom_kill |
| memory.stat | Breakdown of memory types such as anon, file, and kernel |
| memory.swap.current | Swap currently used by the cgroup if supported |
| memory.swap.max | Swap limit of the cgroup if supported |
| memory.pressure | Pressure Stall Information for memory if enabled |

File names and accounting details may differ in cgroup v1 or across kernel versions. Container runtimes and orchestration platforms may also expose metrics differently. Verify actual versions and metric sources before writing monitoring queries.

### 3.2. Soft Pressure and Hard Limits

In cgroup v2, `memory.high` can act as a pressure threshold: when exceeded, the kernel attempts reclaim and may throttle the process. `memory.max` is the hard limit; if enough memory cannot be reclaimed to satisfy an allocation, the cgroup can encounter OOM.

A container can degrade substantially before hitting `memory.max`. Alerting only at 95–100% of the limit may leave insufficient reaction time. Measure latency, reclaim, PSI, and memory growth rate to detect pressure early.

### 3.3. Container Limits Differ from Node Limits

Two scopes must be distinguished:

- **Container/cgroup limit:** the memory ceiling a process group is allowed to use.
- **Node capacity:** the physical RAM and swap available across the entire node.

A container can OOM even while the node still has free RAM because the container hit its cgroup limit. Conversely, a container that has not reached its own limit can still be impacted by node memory pressure or a node-level OOM.

When running multiple containers, the sum of memory requests/limits and actual usage must be evaluated together. A workload might run fine in isolation yet degrade when the node also runs sidecars, agents, log collectors, or neighboring workloads.

### 3.4. Requests and Limits in Orchestration Platforms

Some platforms such as Kubernetes distinguish memory requests from memory limits:

- Requests are typically used for scheduling decisions and expected capacity allocation.
- Limits cap container usage; exceeding the limit can trigger an OOM kill.
- A Pod can have multiple containers; total demand and individual limits affect overall behavior.
- Sidecars and agents also consume memory even when the main application is unchanged.

A Pod scheduling successfully does not prove the workload has sufficient memory at peak. Too-low requests can overcommit the node; too-low limits can cause OOM during bursts; too-high limits can allow one workload to consume most node RAM and degrade other workloads.

## 4. Swap: Mechanisms, Benefits, and Risks

### 4.1. How Swap Works

Swap is storage space used by the OS to hold less-frequently accessed memory pages when RAM is under pressure. When a process needs a page that has been swapped out, the kernel must read it back into RAM. Storage access is much slower than RAM, so swap can significantly raise latency.

Swap can help by:

- Providing an extra buffer during sudden memory spikes.
- Reducing immediate OOM risk in certain scenarios.
- Keeping rarely used pages from occupying RAM.

However, swap is not extended RAM with equivalent performance. If the actively accessed working set exceeds available RAM, the system can continuously swap pages in and out, creating **thrashing**: CPU and I/O are spent moving memory pages instead of doing useful work.

### 4.2. When Swap Helps and When It Harms

Swap can be helpful when inactive pages are moved out and the workload still has enough RAM for its hot working set. Swap can be harmful when:

- Frequently accessed working set pages are swapped out.
- Request latency has tight deadlines.
- Storage I/O competes with databases or logs.
- Swap-in/swap-out rates climb continuously.
- Multiple containers share swap and interfere with each other.
- Kernel reclaim stalls processes for long periods.

Do not evaluate swap solely by swap space used. A steady amount of used swap may be harmless if inactive. Observe swap-in/swap-out rates, major page faults, PSI, I/O wait, and application latency.

### 4.3. Swap in Container Environments

Swap availability depends on the kernel, cgroup version, container runtime, and node configuration. Some environments cap swap at the cgroup level; some allow containers limited swap; some platforms disable or forbid swap for workloads.

Before testing, determine:

- Whether the node has swap enabled and its usage policy.
- Whether cgroup v1 or v2 is used.
- Whether the container has its own swap limit.
- How the runtime accounts swap toward memory limits.
- Whether the orchestrator permits workloads to swap.
- Which metrics reflect current swap and swap I/O.

Do not infer container behavior from a developer machine's swap settings. Measure in the exact target environment and runtime.

## 5. Identifying Memory Pressure and OOM

### 5.1. Early Warning Signs

Signals that can appear prior to OOM:

- `memory.current` rising quickly or staying persistently high.
- `memory.events` counters incrementing for `high`/`max`.
- Memory PSI showing processes waiting on reclaim.
- Rising major page faults and swap I/O.
- Increasing GC frequency or pause times.
- Increasing allocation latency or allocation failures.
- Rising p95/p99 latency and falling throughput.
- Growing queue depth and in-flight requests.
- Abnormal increases in thread count or direct buffers.

Some metrics must be read by trend rather than instantaneous value alone. For example, `memory.current` at 90% of limit can be stable if the workload has plateaued; conversely, 70% rising rapidly may soon hit the limit.

### 5.2. OOM Killer and Container Restarts

When allocation demand cannot be met, the kernel may select a process to terminate. With cgroups, OOM can occur within the process group scope; depending on configuration and runtime, one or more processes may be killed, the container may restart, or the Pod may be replaced.

After an OOM, distinguish:

- Main process killed.
- Sidecar or worker killed.
- Container restarted while the Pod retained its identity.
- Pod replaced and scheduled onto another node.
- Node-level OOM impacting multiple workloads.
- Process self-exiting on allocation failure without an OOM kill.

Do not look solely at `OOMKilled` status in the orchestrator UI. Cross-check kernel logs, cgroup memory events, container exit codes, restart counts, timestamps, and pre-incident metrics.

### 5.3. PSI — Pressure Stall Information

PSI provides visibility into how long tasks are stalled waiting on resources. For memory, PSI reveals processes waiting on reclaim or memory scarcity even before OOM occurs.

PSI measurements typically include:

- **some:** at least one task in the group was stalled during the interval.
- **full:** all non-idle tasks in the group were stalled simultaneously during the interval, depending on the resource and kernel definition.
- `avg10`, `avg60`, `avg300` windows and total stall time.

PSI helps detect pressure before a container hits its hard limit. However, understand the cgroup/node scope and verify how metrics are exported to dashboards.

## 6. Distinguishing Memory Leaks, Cache Growth, and Workload Bursts

Rising memory does not automatically indicate a memory leak.

| Symptom | Likely cause | How to verify |
|---|---|---|
| Heap rises during warm-up then stabilizes | Cache or runtime initialization | Track plateau and live set after GC |
| Live set after GC grows across multiple cycles | Retained references or leak | Heap profile/snapshot and allocation trace |
| RSS rises while heap is flat | Native memory, direct buffers, thread stacks, or mmap | PSS, native allocations, thread count, and memory maps |
| Memory rises with concurrency then drops | In-flight workload buffers | Compare concurrency against `memory.current` |
| File cache grows then gets reclaimed | Page cache | Breakdown of anon/file and reclaim activity |
| Memory grows after each batch | Batch data or unreleased objects | Compare before/after batch, heap profile, and job size |
| Memory grows as thread count rises | Stacks or per-thread structures | Thread count, stack size, and native memory |
| Memory rises steadily under steady load | Leak or unbounded cache | Long-term trend, live set, and cache eviction |

To conclude a leak, observe across multiple GC cycles or equivalent workload cycles. Compare under identical load, data sizes, and configuration. Heap dumps or profilers can add memory pressure; use them only when the environment and capacity allow, and record tool overhead.

## 7. Designing Tests for Low RAM and Container Limits

### 7.1. Preparing Baselines and Criteria

Record:

- Container memory limits and requests.
- `memory.current`/peak, RSS/PSS, and anon/file breakdown.
- Heap, live set, and native/external memory.
- `swap.current`, swap-in/swap-out, and major faults.
- Memory PSI and cgroup events.
- CPU, thread count, connection pools, and file descriptors to identify confounding factors.
- p50/p95/p99 latency, throughput, error rate, and queue depth.
- Restart count, OOM kills, and recovery time.

Define criteria before testing: minimum memory headroom, maximum latency, error rate, PSI thresholds, swap activity limits, behavior at limit, and stop conditions. Do not wait until the container is killed to count detection as successful.

### 7.2. Controlled Load and Memory Escalation

Create a representative workload and gradually increase concurrency, payload size, or records held in memory. Hold each step long enough to observe trends. Measure memory growth rate and when latency begins to degrade.

You can test separately:

- Raising concurrent requests to increase live objects and buffers.
- Increasing payload or response sizes.
- Increasing cache cardinality or cached data volume.
- Running large batches while the API serves traffic.
- Increasing worker or thread count.
- Slowing a dependency so requests hold buffers/connections longer.

Change only one primary factor per run. Only after understanding each factor individually should you run combined workloads to evaluate interactions.

### 7.3. Testing Near Container Memory Limits

Increase memory pressure in the test container close to `memory.high` or `memory.max` per environment configuration. Observe:

- Do reclaim and PSI rise prior to OOM?
- Does the application throttle admission or reject new requests?
- Does GC push latency past SLO?
- Are workers and connections released?
- Is the container OOM-killed?
- If killed, does restart follow policy and remain data-safe?

The expected outcome is not necessarily zero OOMs ever. If the hard limit is set too low or workload cannot be shed, OOM may be the last-resort safeguard. What matters is early pressure detection, impact containment, data durability, and recovery within target.

### 7.4. Testing Swap

If the environment permits swap:

1. Record baseline `swap.current` and swap I/O.
2. Increase working set in a controlled manner.
3. Observe when swapping begins and swap-in/swap-out rates.
4. Measure p95/p99, throughput, I/O wait, and PSI.
5. Reduce load or release memory pressure.
6. Verify swap activity declines and latency returns.

If swap is disabled, still test behavior near the RAM limit: page cache reclaim, allocation failures, OOM, and recovery. Clearly state the environment has no swap; do not simulate swap by altering a shared node without a safe scope.

### 7.5. Testing Node-Level Pressure

A container may behave normally in isolation yet degrade on a node running multiple workloads. Use a representative multi-container test environment to check:

- Does memory growth in one workload affect other containers?
- Does the scheduler pack too many workloads onto the same node?
- Does node memory pressure cause Pod eviction or process kills?
- Are sidecars, agents, and log collectors accounted for in capacity?
- When one Pod restarts, does traffic shifting to remaining Pods trigger cascading OOMs?

Do not test containers only in isolation if production co-locates multiple workloads per node.

## 8. Hands-On Procedure

**Step 1 — Record configuration.** Save memory requests/limits, swap policy, cgroup version, runtime, replica count, and heap/native memory settings.

**Step 2 — Run baseline.** Use a representative load and record memory, PSI, swap, latency, throughput, queues, and restarts.

**Step 3 — Apply pressure per variable.** Increase concurrency, payload, cache, batch, or workers in separate runs.

**Step 4 — Track thresholds.** Record when `memory.high`, reclaim, swap, PSI, and latency begin to shift.

**Step 5 — Verify response.** Inspect admission control, load shedding, timeouts, GC, OOM behavior, and health checks.

**Step 6 — Observe recovery.** Reduce load, release working set, or restart per runbook; monitor memory plateau, swap activity, queue drain, and SLIs.

**Step 7 — Reconcile data.** Verify write requests, transactions, checkpoints, messages, and jobs were neither lost nor duplicated after restarts.

**Step 8 — Conclude.** Compare results against headroom, SLOs, and recovery objectives; document environment limits and injected faults.

## 9. Example: Image Processing API in a Container

An API receives images, resizes them, and stores objects. The container has a 1 GiB memory limit. Baseline at 20 concurrent requests:

- `memory.current` around 520 MiB.
- Process RSS around 460 MiB.
- Runtime heap around 260 MiB.
- p99 latency 350 ms.
- No significant swap activity.

When concurrency rises to 60 with larger images, each request holds decoding buffers and intermediate images. `memory.current` climbs to 900 MiB, memory PSI starts rising, and p99 hits 1.8 seconds. If the system keeps accepting requests, memory can hit the limit and the container can be OOM-killed.

Test scenario:

1. Send images across small, medium, and large size groups.
2. Step up concurrency, recording memory peak and p99.
3. Identify the threshold where admission control begins limiting requests.
4. Verify rejected requests return clear responses and leave no half-stored objects.
5. Run a test near the limit to observe cgroup events and OOM behavior.
6. After restart, verify committed uploads are neither lost nor duplicated.
7. Reduce concurrency and observe memory returning to a plateau.

If the container is killed at 1 GiB while the node still has 8 GiB of RAM free, it may be a cgroup OOM rather than node memory exhaustion. Cross-check `memory.events`, container termination reason, and node metrics before concluding.

If heap stays at 260 MiB while RSS grows to 900 MiB, inspect native image buffers, decoder allocations, direct memory, and worker counts. Raising only the heap limit can make things worse because off-heap memory still needs space.

## 10. Distinguishing Memory Pressure from CPU, File Descriptor, and Process Limits

Resource limits often interact:

- CPU throttling lengthens request processing, keeping buffers and objects alive longer, thereby raising memory usage.
- File descriptor exhaustion can prevent opening connections or files even with plenty of RAM.
- Process/thread limits can block new worker creation; thread stacks also consume memory.
- Connection pool exhaustion can build queues and cause requests to hold memory longer.
- Slow disk I/O can prolong swaps or page faults.

When latency rises alongside memory pressure, do not assume memory is the sole cause. Record CPU throttling, FD usage, thread count, connection pools, and I/O to differentiate. Test individual limits when isolating root causes.

## 11. Common Mistakes

- **Using VSZ as RAM usage:** virtual address space does not equal physical memory.
- **Looking only at heap:** misses native memory, direct buffers, stacks, and page cache.
- **Treating page cache as a leak:** page cache can be reclaimed on demand.
- **Watching only percentage of memory limit:** misses growth rate, PSI, and remaining time headroom.
- **Equating swap used with swap thrashing:** inspect swap-in/out, major faults, and I/O wait.
- **Ignoring cgroups:** the node may have free RAM while a container still OOMs at its hard limit.
- **Testing only a single container:** misses RAM contention on the node.
- **Raising heap for every OOM:** can push total memory over the container limit faster.
- **Restarting to clear symptoms:** does not fix leaks or unbounded caches.
- **Not reconciling after OOM:** in-flight requests may have committed or produced side effects before the process was killed.
- **Leaving no headroom:** health checks and recovery tasks can also run out of RAM.
- **Omitting sidecars and agents:** underestimates total Pod or node memory.

## 12. Metrics and Evidence to Collect

| Group | Metrics/evidence |
|---|---|
| Container | `memory.current`, peak, limit, request, and headroom |
| Process | RSS, PSS, VSZ, thread count, private/anonymous memory |
| Runtime | Heap, live set after GC, allocation rate, native/external memory |
| Kernel/cgroup | `memory.stat`, `memory.events`, `memory.high`/`max`, and OOM counters |
| Pressure | PSI some/full, reclaim, major/minor page faults |
| Swap | `swap.current`/`max`, swap-in/out rate, I/O wait |
| Node | Available RAM, node pressure, evictions, competing workloads |
| Application | p95/p99, throughput, error rate, timeouts, in-flight, and queues |
| Lifecycle | Restart count, exit code, OOMKilled, startup time, and readiness |
| Data | Request ID, transaction ID, object key, checkpoints, and post-restart reconciliation |

Tag with timestamps, container/Pod ID, node ID, version, and test run ID to correlate metrics with events. Do not put very high-cardinality IDs into metric labels; use logs/traces or an appropriate event store.

## 13. Stop Conditions and Test Environment Recovery

Before creating memory pressure:

- Use only bounded test containers/nodes with an explicit scope.
- Document how to stop the workload and restore configuration.
- Set stop thresholds before shared nodes or environments are affected.
- Keep management and telemetry channels adequately provisioned.
- Use test data that can be deleted or reconciled.

Stop the test if:

- The node begins impacting out-of-scope workloads.
- PSI, OOMs, or restarts exceed stop thresholds.
- Telemetry or management channels become unreliable.
- Queues, retries, or latency grow uncontrollably.
- Test data shows unexpected corruption or divergence.

After stopping, reduce load, remove pressure-inducing workloads, confirm `memory.current` and swap activity drop, and verify container readiness, queue drain, and data integrity. Do not assume a container restart means all resources have returned to their initial state.

## 14. Test Report Checklist

| Category | Verification question |
|---|---|
| Scope | Are container, node, runtime, cgroup version, and workload clearly documented? |
| Configuration | Are memory requests/limits, swap policy, heap, and native memory recorded? |
| Baseline | Were `memory.current`/peak, RSS/PSS, PSI, swap, latency, and throughput measured? |
| Pressure | Was pressure applied via concurrency, payloads, cache, batch, or competing workloads? |
| Thresholds | Were memory headroom and pre-OOM stop conditions defined? |
| OOM | Were cgroup OOM, node OOM, process exit, and allocation failure distinguished? |
| Swap | Were swap-in/out, major faults, and I/O wait measured rather than swap used alone? |
| Runtime | Does heap represent total process memory; was native/external memory checked? |
| Application | Did admission, load shedding, timeouts, and SLIs behave properly? |
| Recovery | Did memory plateau, restarts, readiness, queues, and SLIs stabilize? |
| Data | Were in-flight requests, transactions, objects, and messages reconciled? |
| Limits | Did sidecars, node contention, CPU, FDs, and process limits affect results? |

## 15. Conclusion Template

**Objective:** [behavior to verify under low RAM, swap usage, or container limit].

**Environment:** [node, container, runtime, cgroup version, memory request/limit, and swap policy].

**Baseline:** [`memory.current`/peak, RSS/PSS, heap/native, PSI, swap, p95/p99, and throughput].

**Injected pressure:** [workload, concurrency, payload, cache/batch, and duration].

**System response:** [reclaim, swap, admission, load shedding, GC, OOM, restarts, and readiness].

**Data:** [in-flight requests/transactions, objects/messages, and reconciliation results].

**Recovery:** [when pressure dropped, memory plateau, queue drain, and SLI restoration].

**Limitations and conclusion:** [what was proven, assumptions, environment differences, and next steps].

## 16. Key Takeaways

Low RAM can slow a system down well before OOM occurs. Swap can provide extra buffer space yet also cause thrashing if the hot working set no longer fits in RAM. Containers have their own cgroup limits and can OOM even when the node still has free memory.

A reliable test must distinguish heap, RSS/PSS, anonymous memory, page cache, swap, and cgroup accounting; monitor PSI, OOM events, latency, and throughput; apply controlled pressure; and verify data and SLIs after recovery. Test both isolated containers and multi-workload nodes, while accounting for native memory, sidecars, and confounding CPU/process limits. Only when you know precisely which limit was hit, what effects occurred, and how the service recovered do results provide sufficient basis to evaluate reliability under memory pressure.
