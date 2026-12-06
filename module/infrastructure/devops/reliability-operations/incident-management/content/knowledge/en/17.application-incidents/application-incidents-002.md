# Diagnosing Memory Leaks, Out-of-Memory (OOM), and Long Garbage Collection Pauses

A service may begin degrading without throwing any exceptions: p99 latency climbs, throughput drops, CPU occasionally spikes, memory usage keeps rising, and the final records only show the application restarting. Operations may hastily conclude "memory leak," raise the memory limit, and wait; a few hours later, the pattern repeats. In another case, the heap does not grow continuously, yet the application allocates huge volumes of objects in a short burst, causing **long garbage collection (GC) pauses**, timeouts, and failed health probes. Other times, a process is **OOMKilled** by container limits even though the language heap chart still shows headroom.

**Memory leaks, out-of-memory (OOM), and GC pauses are related phenomena, not synonyms.** Accurate diagnosis requires inspecting memory at the right layer alongside time, load, version, OS/runtime logs, and actual user impact. Incident Command's goal is to reduce service impact without turning a rescue action—such as a restart, limit change, or rollback—into a secondary incident.

This lesson belongs to the **Application Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, covering incident detection, impact classification, Incident Command organization, investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvements, and drills. It focuses on **diagnosing memory leaks, OOM, and long GC pauses** in applications running on containers, Kubernetes, or hosts, using examples from JVM, Go, Node.js, Python, and .NET. Commands, thresholds, and scenario data are illustrative; always verify access permissions, runtime versions, resource limits, monitoring setup, and organizational production policies.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **heap, native/off-heap, RSS, virtual memory, page cache, cgroup usage, and node memory**, and explain why graphs may disagree.
2. Identify a **true memory leak**, legitimate load-driven growth, retained objects, unbounded caches, application OOM, container OOMKilled, and node pressure.
3. Interpret relationships between **allocation rate, post-GC heap occupancy, GC frequency/pauses, CPU, latency, throughput, and restarts**.
4. Gather facts via metrics, logs, Kubernetes events, runtime telemetry, and controlled profiling, keeping heap dump security risks in mind.
5. Formulate hypotheses and choose discriminating tests rather than concluding from a single chart or exit code.
6. Coordinate mitigations with **owners, blast radius, approval authority, stop conditions, and recovery criteria**, avoiding further OOMs or data loss.
7. Verify recovery across process, container, SLO, and business layers; hand off unresolved risks and write a blameless postmortem.

## 1. Thinking Across Multiple Memory Layers

An application process lives inside an OS, a container, and a language runtime. Each layer measures something different. When hearing "app memory is at 90%," ask **90% of what, and at what point in time?**

| Component | Interpretation | Why It Matters in Investigation |
| --- | --- | --- |
| **Virtual address space / VIRT** | Address space mapped or reserved by the process; not necessarily resident in RAM. | High VIRT does not prove high RAM usage or a leak. |
| **RSS (resident set size)** | Process memory pages currently resident in RAM; shared-page accounting varies by tool. | Closer to actual process RAM demand than VIRT, though not synonymous with live heap. |
| **Managed heap** | Object allocation area managed by GC in JVM/V8/Go/.NET and similar runtimes. | Measures occupancy, allocation, and retained objects for GC/leak analysis. |
| **Native/off-heap** | Direct buffers, malloc, JNI, native libraries, thread stacks, JIT/code cache, metadata, runtime structures. | RSS/cgroup can rise even when the managed heap is flat. |
| **Page cache / file-backed memory** | Memory caching files/pages; portions may be reclaimed under pressure depending on conditions. | Container usage and node used memory can climb without an app heap leak. |
| **Cgroup memory usage/limit** | Memory accounted to the container/cgroup by kernel accounting rules. | Can trigger OOM kill before heap metrics hit the runtime's internal limit. |
| **Node memory available/pressure** | Host-wide capacity and pressure, including other workloads and kernel usage. | Can cause evictions, OOMs, or node-wide degradation. |
| **Swap / reclaim / pressure stall** | Page reclaim/swapping and task stall time under memory pressure. | Can degrade p99 and probes before the process dies. |

### Inequalities You Must Not Conflate

- **Heap used does not equal RSS.** RSS also includes stacks, direct/native allocations, shared memory, runtime metadata, and committed heap pages not yet returned to the OS.
- **RSS does not equal cgroup memory usage.** Cgroup accounting may include page cache and other components depending on the system.
- **Memory request is not a hard limit.** In Kubernetes, requests guide scheduling/QoS, while configured limits act as enforcement boundaries.
- **Heap max is not the entire process limit.** For instance, a JVM bounds its heap separately while direct buffers, native thread stacks, and JIT consume additional memory.
- **High CPU does not automatically mean GC.** GC telemetry or a profiler must confirm whether CPU is spent on GC, app code, syscalls, or retries.

### Example Where Two Charts Can Both Be Right

A JVM reports **post-GC heap used around 450 MiB**, yet process RSS is 1.1 GiB. That gap may stem from direct buffers, native allocations, metadata, thread stacks, or committed heap pages. Never declare "the heap metric is broken" or "there is a leak" before examining native/cgroup/container memory and time trends.

## 2. Distinguishing Phenomena: Leak, Load, OOM, GC, and Restart

| Phenomenon | Common Observed Pattern | What Cannot Yet Be Concluded |
| --- | --- | --- |
| **Managed heap memory leak** | Referenced objects and post-GC baseline grow steadily under equivalent load. | Which object path retains the references. |
| **Native/off-heap leak** | RSS/cgroup usage climbs while managed heap used stays flat or grows slowly. | Which library, malloc site, threads, or mappings are involved. |
| **Legitimate load-driven growth** | Heap/cache rises with more users or traffic, stabilizing once workload plateaus. | Cannot call it a leak merely from a positive slope while load rises. |
| **Unbounded/poorly bounded cache** | Entries/retained bytes grow by key/tenant while hit rate gains do not justify cost. | Could be an eviction/retention policy bug rather than "forgot to free." |
| **Transient memory spike** | Brief peak during startup, batching, parsing/decompression, or large payloads. | Not a leak if memory returns after work finishes. |
| **Runtime OOM** | Runtime reports heap exhaustion or allocation failure; may throw or terminate. | Does not by itself prove cgroup `OOMKilled`. |
| **Container OOMKilled** | Container Last State `reason=OOMKilled`, often with exit code 137. | Does not distinguish leak, low limit, spike, or node pressure. |
| **Long GC pauses** | GC duration climbs, request p99 latency spikes, throughput dips during GC windows. | Not necessarily a leak; may be high allocation rate or CPU pressure. |
| **GC thrashing** | GC runs continuously, consuming high CPU while reclaiming little memory. | Must inspect live set, memory limit, and allocation patterns. |
| **Probe-triggered restart** | Events show liveness failure/Killing followed by restart. | Not necessarily OOM; GC pauses can cause probe timeouts. |

A **memory leak** generally means memory resources **are no longer needed yet remain retained** or are not reclaimed within their expected lifecycle. A cache intentionally designed to retain entries indefinitely can exhaust memory without any pointer bug; the issue is still **lifecycle and retention bounds**.

### Signals Separating a Leak from Load Growth

- Under comparable workload, does the **post-GC baseline** of the heap keep climbing across cycles?
- After traffic drops, do live objects or cache sizes return to a stable region?
- Did the upward trend appear **only after a release/config change**, or was it present earlier?
- Are object counts, keys, tenants, connections, goroutines/threads, or file mappings growing alongside RSS?
- Do spikes align with specific batches/inputs and drop once the batch finishes?
- Do retained resources have a valid reason, TTL, or capacity cap?

A "sawtooth" heap pattern can be healthy: allocations rise, GC drops them. More suspicious is when **the post-GC sawtooth floor climbs under steady conditions**, or pauses/throughput degrade while little memory is reclaimed.

## 3. GC Mechanics and Why Pauses Can Lengthen

A **garbage collector** reclaims unreachable objects according to runtime design. Depending on the language, algorithms use tracing, generational collection, concurrent marking, copying/compaction, or hybrids. **Not all runtimes share the same Stop-The-World (STW) behavior, generation names, or GC metrics.**

### Essential Concepts

- **Allocation rate:** bytes or objects allocated per unit time.
- **Live set:** objects still reachable at a point in time; determining a leak requires judging whether they are still needed.
- **Heap occupancy:** portion of heap in use; distinguish reserved, committed, and used heap.
- **GC frequency:** number of collection cycles in an interval.
- **Pause duration:** time the app is stopped or severely throttled during GC phases.
- **GC CPU overhead:** compute resources spent on GC, reducing available throughput.
- **Promotion/tenuring:** some runtimes move long-lived objects to older regions/generations.
- **Fragmentation:** memory fragmentation, especially in native regions or for large objects, causing allocation failures even when free bytes > 0.

### Mechanisms That Create Pauses or Latency Spikes

1. **Large live set:** many reachable objects force GC to scan and mark more work.
2. **Excessive allocation rate:** frequent GC triggers compete with requests for CPU.
3. **Insufficient headroom:** GC tries to reclaim space, but the live set leaves too little margin under the limit.
4. **Large objects and fragmentation:** require contiguous regions or special handling.
5. **CPU throttling / node pressure:** wall-clock GC or app phases stretch due to CPU starvation.
6. **Suboptimal runtime tuning:** heap sizing, collector choice, concurrent workers, or latency goals mismatched to workload.
7. **Safepoints, locks, I/O, or scheduling:** can cause stalls that mimic GC; telemetry must confirm the culprit.

**Long GC pauses do not prove a leak.** A large batch creating short-lived objects can drive high GC CPU, after which the live set returns to baseline. Conversely, a slow leak may exist long before GC pauses or OOM appear.

## 4. Linking GC, OOM, Latency, and Restarts

~~~mermaid
flowchart TD
    A["Traffic, payload, or release change"] --> B["Allocation and retained objects increase"]
    B --> C{"What is driving memory growth?"}
    C -- "Long-lived objects / leak" --> D["Post-GC live set rises"]
    C -- "Legitimate transient load" --> E["Allocation rate / peak rises"]
    C -- "Native/off-heap" --> F["RSS/cgroup rises; managed heap may stay flat"]
    D --> G["GC frequency, overhead, or pauses may rise"]
    E --> G
    F --> H["Hits cgroup/node limit or native allocation fails"]
    G --> I{"Sufficient headroom and CPU?"}
    I -- "No" --> J["High latency, timeouts, GC thrash, or runtime OOM"]
    I -- "Yes" --> K["May stabilize after load phase"]
    J --> H
    H --> L["OOMKilled / process exit / restart loop"]
    J --> M["Liveness probe may fail if app cannot respond in time"]
    M --> L
    L --> N["Ready capacity drops; healthy replicas and dependencies take extra load"]
    N --> B
~~~

This diagram illustrates **possible chains**, not an inevitable sequence. Relationships must be verified with timestamps. For example, liveness probe failure can stem from network issues, event-loop blocking, or CPU throttling rather than GC.

### The Danger Point: Positive Feedback Loop

When one replica OOMs or stalls in a long pause, traffic shifts to remaining replicas. Survivors allocate faster, triggering further GC or OOMs; autoscaling oblivious to dependencies can pile load onto DBs/caches. Reducing impact requires a **system-wide view**, not merely bumping memory on one pod.

## 5. Triage by Impact, Not Absolute Memory Usage

In the first minutes, the IC must ask **which services, which users, how many replicas, remaining serving capacity, and what data risks are affected**.

| Situation | Possible Consequence | Priority Action |
| --- | --- | --- |
| High steady heap, latency and errors within SLO. | May be legitimate cache/live set; no active impact incident yet. | Check headroom and trend; set up monitoring. |
| RSS climbing steadily on a new version, near limit. | Imminent OOM risk. | Capture facts before process death; evaluate canary mitigation. |
| Long p99 GC pauses, health probe timeouts, 5xx rising. | Users face disruption even without OOM. | Verify GC vs. CPU/locks, protect capacity, shed load within authority. |
| Multiple pods OOMKilled, Ready replicas dropping sharply. | Capacity collapse, traffic shift, restart storm. | Activate Incident Command, split investigation tracks, shrink blast radius. |
| Workers show rising memory and job retries. | Risk of duplicate transaction processing or growing backlog. | Check idempotency and business state with Data Owner. |
| Node memory pressure affecting multiple services. | Blast radius exceeds a single application. | Platform handles node/cgroup/eviction; IC coordinates cross-service impact. |

### Six Practical Questions

1. **Actual impact:** error rate, timeouts, p95/p99, throughput, queue lag, and affected users?
2. **Scope:** one pod, one node, one revision, one zone/region, or fleet-wide?
3. **Timing:** when did symptoms start, and were there release/limit/traffic changes?
4. **Runtime signals:** heap used, post-GC baseline, allocation rate, GC pauses/CPU, OOM logs?
5. **OS signals:** RSS, cgroup usage/limit, node pressure, signal/termination reason?
6. **Secondary risks:** data integrity, in-flight transactions, dependency fan-out, retries causing duplicate side effects?

Severity must follow the **organization's SEV/SLO matrix**, not a 90% RAM chart alone.

## 6. Incident Command Roles and Coordination

| Role | Responsibilities in a Memory/GC Incident |
| --- | --- |
| **Incident Commander (IC)** | Confirm impact/SEV, objectives, role assignment, checkpoints, escalations, status, and Comms cadence. |
| **Technical Lead (TL)** | Synthesize evidence across app/runtime/platform, separate hypotheses, select options with guardrails and verification criteria. |
| **Runtime/Application SME** | Analyze heap, allocation, GC, threads/goroutines, caches, version/commit diffs, and fix/rollback options. |
| **Platform/SRE Lead** | Cgroup limits, OOMKilled, node pressure, container stats, scheduling, autoscalers, and capacity. |
| **Dependency/Data Owner** | DB/cache/queue load, retry pressure, data consistency, idempotency, and business risk. |
| **Operator** | Verify context/target, execute authorized changes with approval and audit; report outcomes. |
| **Communications Lead** | User impact, verified facts, unknowns, and next update time. |
| **Scribe/Timekeeper** | Timeline, decision log, workstream owners, evidence, blockers, approvals, and checkpoints. |

Small teams may combine **operational** roles, but combining roles never grants automatic authority for emergency changes, data manipulation, or disclosing sensitive data. Engage the proper DBA/Data/Risk Owner if data loss is possible; engage Security/Privacy per policy if intrusion or sensitive logs are suspected.

### Suggested Coordination Round

- **IC:** "Current impact is elevated checkout p99 and two replicas OOMKilled. Priority is keeping transactions accurate and reducing errors."
- **App TL:** "Post-GC live set on r42 is climbing over time; need to separate cache retention from native memory."
- **Platform:** "Container memory usage hit the limit; nodes still have capacity; no multi-service OOM seen."
- **Data Owner:** "Worker restarts may retry messages; need transaction reconciliation before raising concurrency."
- **IC:** "Assigning track owners, next technical checkpoint, and customer update cadence; no changes approved until preflight conditions are met."

## 7. Ordered Evidence Collection: Symptoms → Runtime → Kernel → Changes

### Step 1 — Snapshot Impact and Context

Record incident ID, service, region, revision/image digest, Ready/desired replicas, error/latency, traffic, queues, start time, and recent changes. Telemetry systems may average over windows; distinguish **event time** from **sample ingestion time**.

### Step 2 — Capture Pre/Post-GC Memory Trends

Minimum priorities:
- Managed heap used/committed/max and **post-GC floor** if exposed by the runtime.
- Resident/cgroup memory usage and limit; node memory usage.
- Allocation rate, object counts/sizes, or cache entry counts if available.
- GC collection counts, pause durations, GC CPU time/overhead.
- Process restarts and termination reasons; CPU utilization/throttling.
- Traffic and business metrics **on the same time axis**.

### Step 3 — Read Logs, Events, and Volatile Artifacts

Collect previous logs before pod replacement, authorized kernel/runtime OOM logs, configured GC logs, `OutOfMemoryError`/exception messages, events, and change timelines. Do not restart repeatedly just to "see if it clears up."

### Step 4 — Separate Managed and Native Memory

If heap is steady while RSS climbs, inspect native/off-heap memory, direct buffers, threads, `mmap`, shared/file-backed accounting, connection buffers, or runtime internals. If post-GC heap rises, inspect retained objects/references or caches, while cross-checking against traffic and batch trends.

### Step 5 — Record Hypotheses and Discriminating Tests

Each hypothesis includes:
- **Supporting observations** and sources.
- **Alternative explanations** to rule out.
- **Low-risk discriminating test** and owner.
- **Decision point** and next checkpoint.
- **Risk if wrong** and constraints protecting data/users.

Do not turn a single memory graph into a verdict of "developer wrote a leak" without solid evidence.

## 8. Kubernetes: Distinguishing OOMKilled, Eviction, and Liveness Restarts

The following commands are **read-only observation examples** requiring confirmed context, permissions, and targets. Some may return no data if Metrics Server or logging is unavailable.

### Inspect Workloads, Restarts, and Nodes

~~~bash
# Run on an authorized context and namespace.
kubectl config current-context
kubectl get pods -n <namespace> -l app=<app-label> -o wide
kubectl get deployments -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
~~~

Record **State, Last State (Terminated), reason, exitCode, finishedAt, restartCount, and pod conditions**. For multi-container pods, identify **which container** terminated. Compare healthy vs. failing replicas by revision, node, and zone.

### Read Previous Logs and Events

~~~bash
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous --timestamps --tail=200
kubectl logs <pod-name> -n <namespace> -c <container-name> --timestamps --tail=200
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

**`--previous`** can error if no prior container instance remains or logs rotated. Fall back to authorized central logging or runtime telemetry. Events often have short retention; record timestamps and sources.

### Inspect Available Resources

~~~bash
kubectl top pod -n <namespace> --containers
kubectl top node
kubectl describe node <node-name>
kubectl get hpa -n <namespace>
~~~

`top` commands are **point-in-time snapshots** and often miss the memory peak right before OOM. Correlate historical charts with resource limits and node conditions.

### Maintain Interpretation Boundaries

| Signal | May Suggest | Needs Verification |
| --- | --- | --- |
| **Last State reason=OOMKilled** | Container was terminated by system OOM. | Cgroup/node metrics, memory limit, spike, leak, exact timing. |
| **Exit code 137** | Typically SIGKILL per 128+9 convention. | Not OOM by itself; verify Last State and signal source. |
| **Reason=Error, exit=1** | Process exited on an internal error. | App logs, config, runtime OOM exception. |
| **Events: Killing via liveness** | Probe failed and kubelet restarted container. | GC pauses, CPU throttling, event loop, probe tuning. |
| **Evicted / memory pressure** | Possibly node memory pressure or eviction policy. | Node conditions/events, co-located workloads, QoS. |
| **RestartCount climbs without heap metrics** | Process may die before exporter scrapes metrics. | Previous logs, events, pre-death GC logs/metrics. |

**Exit 137 does not prove a "memory leak," and OOMKilled does not reveal which objects were retained.** Raising limits, editing requests, changing probes, or scaling are production changes requiring capacity and approval review.

## 9. Building a "Timeline Map" to Prevent False Conclusions

In memory/GC response, **comparing signals on a unified timeline** is far more valuable than isolated snapshots.

| Time (hypothetical, ICT) | Application/Runtime | Platform | Users |
| --- | --- | --- | --- |
| 13:40 | Release `r42` starts serving. | 4/4 replicas Ready. | Checkout success normal. |
| 14:05 | `r42` allocation rate and post-GC live set climb. | Region A RSS rises accordingly. | p99 begins drifting from baseline. |
| 14:12 | GC pause p99 climbs; GC CPU share grows. | Cgroup usage approaches limit. | Timeouts/5xx appear. |
| 14:16 | One container `OOMKilled`. | 3/4 Ready; traffic shifts to survivors. | Error rate climbs further. |
| 14:19 | Pod restarts, cache warms up again. | Memory climbs rapidly again. | Partial request recovery; p99 still high. |
| 14:25 | TL spots retained map growing per tenant. | Node shows no broad pressure yet. | Cannot conclude business data is safe yet. |

This table **does not yet prove** the map is root cause. The TL must check cache retention, version diffs, and workload; Platform must correlate native/cgroup usage; Product/Payments must verify user flows.

### Separating Observations from Conclusions

- **Observation:** "Post-GC heap used climbs alongside cache entries on r42."
- **Hypothesis:** "An unbounded cache may be retaining objects."
- **Test:** "Compare entry counts/TTL and retained size between r41 and r42 under equivalent load."
- **Decision:** "Evaluate disabling the cache feature via feature flag within an approved scope."
- **Outcome:** "After mitigation, post-GC slope and p99 drop across a representative load window."
- **Root cause:** confirmed only when technical analysis/postmortem supplies conclusive proof.

## 10. Common Application Memory Leak Sources

### 10.1. Unbounded Caches or Maps

A global map stores data keyed by request ID, user, tenant, or key; entries are added but never expire. GC still runs, but objects **remain reachable** and cannot be reclaimed.

**Signals:** keys/entries and post-GC live set grow; retaining path traces to a singleton map/cache. **Controls:** bounded caches, TTLs, eviction policies, clear ownership, high-cardinality tests.

### 10.2. Uncancelled Listeners, Callbacks, and Subscriptions

Event listeners, timers, observable subscriptions, or callbacks registered per request without cleanup when the session ends.

**Signals:** listener/subscription counts scale with requests; retaining path via event emitter or registry. **Controls:** unsubscribe/cleanup, lifecycle tests, instrumentation on registration counts.

### 10.3. Collections Retaining Requests or Sessions Too Long

Session stores, request contexts, in-memory queues, futures/promises, or task registries failing to remove items on completion or error.

**Signals:** completed tasks linger in collections; object counts scale with request IDs. **Controls:** explicit lifecycle, max queue length, timeouts/cancellation, failure-path tests.

### 10.4. Large Buffers, Streams, and Native Resources

`DirectByteBuffer`, `Buffer`, `mmap`, compression/crypto/native libraries, images, or HTTP bodies retained longer than expected. Can drive **RSS up while managed heap stays flat**.

**Controls:** streaming over full buffering, payload limits, explicit close/dispose, native allocation tracking, buffer ownership.

### 10.5. Leaked Threads, Goroutines, Tasks, or Connections

Goroutines blocked on channels with no receiver, uncancelled thread-pool/coroutine tasks, or stateful connections/sessions never closed.

**Signals:** goroutine/thread/connection counts rise alongside stack memory and RSS. **Controls:** timeouts, context cancellation, bounded pools, resource lifecycle management.

### 10.6. Metadata, Classloaders, Dynamic Code, and Plugins

JVM/.NET or plugin architectures can retain classloaders, assemblies, generated types, JIT artifacts, or metadata when dynamically reloading modules.

**Signals:** non-heap/native usage grows, abnormal loaded class/module counts, only cleared by restart. **Controls:** plugin lifecycles, reference cleanup, authorized instrumentation.

### 10.7. Behaviors That Look Like Leaks But Are Not

- A cache growing up to its configured cap and then plateauing.
- The runtime retaining committed heap pages for reuse, so RSS does not immediately drop after GC.
- The allocator or kernel not returning freed pages to the OS right away.
- An in-flight batch legitimately holding objects until completion.
- Genuine customer/tenant growth expanding the live set proportionally.
- Page cache counted in cgroup accounting that is reclaimable when needed.

These cases can still trigger OOM if sizing is wrong. Distinguish **object lifecycle bugs**, **cache retention strategies**, and **insufficient headroom** to choose the right fix.

## 11. Long GC Pauses: Signals and Discriminating Checks

### Signals to Inspect Together

| Signal | How to Read It | Pitfalls |
| --- | --- | --- |
| **GC pause duration p95/p99/max** | Are long pauses driving tail latency? | Averages hide severe outliers. |
| **GC frequency and GC CPU** | Is the collector running constantly or consuming heavy CPU? | High CPU can come from requests or logging. |
| **Post-GC heap used** | Does the live set climb across comparable cycles? | Many runtimes do not report exact "post-GC" via generic exporters. |
| **Allocation rate** | Is a burst of short-lived objects driving constant GC? | High allocation with low live set is not automatically a leak. |
| **Committed/max heap** | Is it near runtime limits or still has headroom? | RSS/cgroup still includes native overhead. |
| **CPU throttling / PSI** | Are CPU limits or memory pressure slowing everything down? | GC duration can stretch due to CPU starvation, not heap size. |
| **Request latency / queues** | Do GC pauses align with timeouts/queue backlogs? | Correlation does not exclude lock contention or dependencies. |
| **Safepoint / runtime events** | Were tasks paused by GC or another runtime mechanism? | Requires runtime-specific telemetry. |

### Three Patterns to Distinguish

1. **Rare but very long pauses:** impact p99, timeouts, liveness; check collector phases, heap size, large objects, CPU pressure.
2. **Short but dense pauses:** throughput falls due to allocation/GC overhead; check allocation rate, object churn, capacity.
3. **Frequent GC reclaiming little:** live set may be too large, cache/retention growing, or heap undersized; analyze retained objects rather than just tuning collector flags.

### Key Falsifying Evidence

If GC pause charts look normal while p99 spikes, investigate **event-loop blocking, locks, thread-pool starvation, I/O, network, and CPU throttling** before blaming GC. If GC pauses rise without 5xx errors and with healthy headroom, response priority differs from a total outage.

## 12. JVM: Diagnosing Heap, GC, and Native Memory

JVM services span multiple memory areas: Java heap, metaspace, code cache, direct/native buffers, thread stacks, JIT/runtime internals, and more. A `java.lang.OutOfMemoryError` can happen in Java heap or another region; container `OOMKilled` can terminate the JVM before it logs an exception.

### Useful Telemetry Sources

- Heap used/committed/max, young/old generation occupancy according to the active collector.
- GC logs detailing pauses, causes, durations, before/after heap, and concurrent phases.
- Allocation rate, object counts, and class histograms where appropriate tooling exists.
- Thread counts, direct buffer memory, metaspace, and Native Memory Tracking if enabled.
- RSS, cgroup limits, CPU throttling, and pod termination events.
- Application SLOs, request rates, payloads, and version/JVM flag changes.

### Authorized JVM Observation Examples

~~~bash
# Examples for supported JDKs; verify JDK version and PID.
jcmd <pid> VM.version
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
jstat -gcutil <pid> 1000 5
~~~

JDK attach commands **are not always zero-cost read-only operations**: attaching to the process, querying runtime internals, and security permissions can impact resources. Run only within authority and when the TL deems it appropriate. Minimal container images may omit `jcmd`/`jstat` or disable attach.

### GC Logs vs. Heap Dumps Carry Different Risks

- **GC logs:** valuable for frequency, pauses, before/after heap, and allocation pressure; must match JDK version and control content.
- **Class histograms / heap dumps:** can pause the app, spike CPU/disk/memory, and create files containing secrets, PII, request payloads, and tokens. Capture production dumps only with **authorization, encrypted/restricted storage, sufficient headroom, and a retention/deletion plan**.
- **Native Memory Tracking:** helpful when RSS climbs outside the heap, though enabling and overhead depend on configuration/version; do not enable ad hoc outside change process during an incident.

### An Insufficient Conclusion

"JVM Xmx is 768 MiB and container limit is 1 GiB, so it cannot be OOMKilled."

This is insufficient because the JVM allocates additional **native/off-heap memory**, and cgroup accounting may include other memory. Measure total RSS/cgroup usage under realistic load alongside thread count, direct memory, and memory pressure.

## 13. Go: Heap Profiles, Goroutines, GOGC, and Memory Limits

Go uses a concurrent GC and exposes runtime metrics; non-heap process overhead still exists. Go services can grow memory via retained slices/maps, buffers, long-lived goroutines, or native allocations via cgo.

### Inspection Sources

- Heap in-use/retained objects and allocation rate from runtime telemetry.
- Goroutine counts and blocked states.
- GC cycles, pause/CPU fraction, heap goal, or runtime memory limit.
- RSS/cgroup usage, load peaks, and request/queue behavior.
- Heap/block/goroutine profiles via **access-controlled** profiling systems.

### Distinguishing Allocated vs. Retained Memory

A program allocating many short-lived objects can show rapidly climbing **cumulative allocated bytes** while post-GC heap in-use stays flat. That indicates allocation churn driving GC overhead rather than a leak.

### Notes on GOMEMLIMIT and GOGC

Settings such as **GOMEMLIMIT** and **GOGC** (on supported Go versions) influence memory targets or GC pacing. They **do not fix leaks**, do not guarantee RSS stays below cgroup limits, and do not replace measuring native/cgo, stacks, or page cache. Changing them during an incident requires evaluating CPU/latency side effects, change approval, and a verification window.

### Profiling in Production

Heap or goroutine profiles help pinpoint allocation/retention sites, but exposing unprotected profiling endpoints can **leak internal details**. Use standardized, access-restricted, time-bounded tooling and verify collection overhead on a stressed system. Never open public profiling ports for emergency convenience.

## 14. Node.js/V8: Heap, External Memory, and Event-Loop Latency

Node.js uses the V8 heap for JavaScript objects, while the process also uses **external memory** such as `ArrayBuffer`/`Buffer`, native modules, `libuv`, and other structures. A flat V8 heap does not prove RSS is flat.

### Useful Instrumented Metrics

- V8 heap used/total and heap limit.
- Process RSS and external/array-buffer memory.
- GC frequency/duration and event-loop delay.
- Active handles/listeners/connections, cache entries, and request concurrency.
- Error rates, p99 latency, payload sizes, and version/flag diffs.

### Common Leak Patterns

- Global `Map` or user/session caches without TTL/eviction.
- `EventEmitter` listeners not removed when requests finish.
- Closures holding references to large objects/request payloads.
- `Buffer` instances retained in queues or registries past their lifecycle.
- Promise/task registries failing to delete entries on completion or failure.

### Caution with Heap Limits

Increasing `--max-old-space-size` only delays OOM if the live set grows unboundedly; meanwhile RSS still carries external/native overhead against the cgroup limit. Measure heap vs. external memory and headroom before tuning.

**A blocked event loop is not the same as a GC pause.** Distinguish GC events from synchronous CPU-heavy work, large JSON parsing, pathological regexes, I/O, and scheduler delays. If p99 climbs while GC pauses remain low, inspect event-loop delay and blocking code.

## 15. Python and .NET: Do Not Project JVM GC Models Blindly

### Python

In standard CPython, memory management combines **reference counting** with a cyclic GC; the allocator may retain arenas/pools for reuse. RSS failing to drop after deleting objects does not prove a leak. C extensions and native libraries can allocate outside what `tracemalloc` tracks.

Useful sources:
- Process RSS/USS (if instrumented) and memory peaks.
- Worker/process counts, payload sizes, caches, and queues.
- `tracemalloc` snapshots **if configured/enabled in a controlled manner** to compare allocation sources.
- Object/reference cycles and C-extension/native memory when suspected.
- Worker restarts, pod `OOMKilled`, latency/throughput, and request types.

Tweaking GC thresholds or calling `gc.collect()` in a tight loop does not replace investigating retaining references and can worsen latency.

### .NET

In .NET, inspect the managed heap, Gen 0/1/2 collections, the Large Object Heap (LOH), allocation rate, GC pause/time, and native/unmanaged memory; metric names vary by runtime version. Diagnostic tools (`counters`/`trace`/`dump`) help but require permissions, overhead budgets, and sensitive-data controls. An `OutOfMemoryException` is not automatically equivalent to container `OOMKilled`; separate them via process logs, cgroup/host telemetry, and termination timestamps.

### Common Thread Across Runtimes

**Never apply one "GC every X seconds" rule across all languages.** Track allocation, retained/live memory, native/process memory, time spent in GC, tail latency, host resources, and user journeys. Detailed collection methods must match the actual runtime and version.

## 16. Trend Analysis: From Charts to Testable Hypotheses

A rising memory graph is an initial signal. To assess risk, compare the **post-GC baseline under equivalent load** and the remaining margin to meaningful process/cgroup limits.

### Hypothetical Numbers Example

| Timestamp | RPS | Post-GC Heap | Process RSS | GC Pause p99 |
| --- | ---: | ---: | ---: | ---: |
| 10:00 | 400 | 350 MiB | 620 MiB | 18 ms |
| 10:20 | 405 | 430 MiB | 710 MiB | 35 ms |
| 10:40 | 395 | 510 MiB | 810 MiB | 90 ms |
| 11:00 | 410 | 590 MiB | 920 MiB | 260 ms |

**Preliminary interpretation:** RPS is nearly constant while the heap floor and RSS climb and p99 pauses worsen. This strongly warrants investigating **retention or a growing live set**, while still checking tenant cardinality, cache warmup, batches, releases, and native allocations. Do not extrapolate a short linear slope to guarantee "OOM in exactly X minutes," since traffic, GC, reclaim, and cgroup behavior can shift abruptly.

### A Discriminating Check

Suppose cache entries rise alongside the post-GC live set on revision `r42` but not on `r41` under equivalent traffic. The TL checks TTL/eviction and retaining paths, forming an unbounded-cache hypothesis. If disabling the cache feature within an **approved scope** flattens the slope across sufficient cycles, that supports the mitigation; post-incident analysis is still required to confirm the mechanism and ship a permanent fix.

## 17. Triage Decision Flow When Time Is Short

~~~mermaid
flowchart TD
    A["Impact: p99/5xx/queue/restarts rising"] --> B["IC defines SEV, scope, Ready capacity"]
    B --> C["Correlate runtime heap/GC with RSS/cgroup/node"]
    C --> D{"OOMKilled or runtime OOM?"}
    D -- "Yes" --> E["Verify limits, peak, live set, native, pressure"]
    D -- "No" --> F{"GC pause/overhead rising?"}
    F -- "Yes" --> G["Allocation churn, retained set, CPU throttle, safepoints"]
    F -- "No" --> H["Investigate locks, I/O, event loop, dependencies"]
    E --> I["Form hypotheses and classify data risk"]
    G --> I
    H --> I
    I --> J{"Authorized and safe mitigation available?"}
    J -- "No" --> K["Gather evidence, engage SME/approver, protect system"]
    K --> I
    J -- "Yes" --> L["Preflight + approval + target readback + guardrails"]
    L --> M["Canary/bounded change and before-and-after metrics"]
    M --> N{"SLOs, GC, memory, business flows met?"}
    N -- "No" --> I
    N -- "Yes" --> O["Monitoring, Comms, follow-up owners, postmortem"]
~~~

### Non-Negotiables Even Under Urgency

- Do not take a heap dump if the process is near OOM and dumping will exhaust disk/CPU without safeguards.
- Do not treat heap tuning or memory limit increases as harmless actions.
- Do not change production when approval or access authority is unclear.
- Do not restart stateful workers en masse if jobs could be duplicated.
- Do not equate "container came back up" with service recovery.

## 18. Selecting Mitigation by Mechanism and Safety Bounds

The best option depends on **verified facts**, remaining runway before severe degradation, reversibility, and authority. You may need to mitigate before proving root cause, while clearly documenting unknowns.

| Observation/Hypothesis | Mitigation to Evaluate | Risks to Control |
| --- | --- | --- |
| New release increases post-GC live set; old version healthy. | Isolate cohort/version, pause rollout expansion, consider safe rollback. | Schema/event backward compatibility, old-version capacity, approval. |
| Unbounded per-tenant cache. | Disable feature or enforce designed cap/TTL, shrink cohort. | Cache misses increasing DB load; monitor dependencies. |
| Payload/batch bursts create peaks. | Cap batch/concurrency/payloads, apply backpressure or rate limiting. | Queue lag, processing delays, retry side effects. |
| High JVM heap and GC thrashing. | Reduce allocation pressure or traffic; evaluate tuning/sizing with sufficient evidence. | Native headroom, node memory, latency regressions from bad tuning. |
| RSS climbs while managed heap stays flat. | Isolate code path, native buffers, or connection sources. | Heap-only changes may fail; native profilers carry overhead. |
| Container memory limit too low for legitimate peak. | Evaluate raising limits / improving scheduling / capacity. | Node pressure, evictions, QoS, impact on co-located workloads. |
| Node memory pressure affecting multiple services. | Coordinate Platform review of nodes, placement, resource contention. | Shifting workloads can overload another zone. |
| GC pauses causing liveness probe failures. | Inspect pauses/CPU; align startup/liveness timing with app design. | Over-relaxing probes hides genuinely hung processes. |
| Worker OOMs on large messages. | Bound inflight/batch, quarantine oversized inputs, dead-letter per policy. | Retries/replays causing duplicates and out-of-order effects; needs Data Owner. |
| Restart needed to restore capacity temporarily. | Perform **rolling/controlled restart** within authority if safe. | Evidence loss, cache warmup, startup storm, load shift, job side effects. |

### Why Restarting Does Not Fix a Leak

Restarting frees the old process's memory and temporarily returns the service to baseline. If **objects keep being retained or allocation patterns stay unchanged**, memory climbs right back. Record restarts as **temporary mitigation**, keep a root-cause remediation ticket, and watch the trend over the next load cycle.

### Why Raising Memory Limits Is Not Harmless

- With a memory leak, raising the limit may simply delay the next OOM.
- With rising native memory, enlarging the managed heap inside the same container limit **shrinks** native headroom.
- In an overloaded cluster, unplanned limit/request hikes can cause node pressure or pending pods.
- For GC, a larger heap alters latency/CPU trade-offs and does not guarantee shorter pauses; measure per collector/workload.
- For stateful workers, mass restarts risk duplicate data replay.

**Every mitigation needs scope, owner, approval, guardrails, timing, and before/after metrics.** There is no universal "add RAM and worry later" fix.

## 19. Capturing Heap Dumps and Profiles: Useful Evidence with Real Cost

Heap dumps, allocation profiles, thread/goroutine dumps, and core dumps pinpoint retaining paths, object types, or native allocations. In a production environment actively OOMing, collection requires **serious risk assessment**.

### Risks of Capturing Dumps

1. **Pause/CPU overhead:** tooling may trigger safepoints, traverse the entire heap, or overload an already degraded process.
2. **Memory spike:** profiling/dumping can allocate extra memory and push the container into OOM.
3. **Storage consumption:** huge files can fill ephemeral storage, crash nodes, or disrupt co-located services.
4. **Sensitive data:** heap/core dumps can contain tokens, keys, payment details, HTTP request contents, PII, or secrets.
5. **Network impact:** transferring dumps generates heavy traffic and leaks data over insecure channels.
6. **Interpretability:** a snapshot taken at peak can show many legitimate objects; one snapshot alone does not prove a leak.

### Pre-Dump Checklist

- [ ] Authorized and qualified person approved/owns the action.
- [ ] Clear diagnostic question defined, e.g., "find retaining paths of per-tenant cache."
- [ ] Sufficient RAM/CPU/disk/network headroom or a safely isolated replica.
- [ ] Lowest-cost option chosen that answers the question (e.g., metrics/logs/sampled profile before a full heap dump).
- [ ] Storage location is **access-restricted, encrypted per policy, has TTL/deletion, and is audited**.
- [ ] Dump files or contents never pasted into chat, issues, or broad-access repos.
- [ ] Guardrails exist to abort/cancel collection per runtime guidance.
- [ ] Re-evaluation trigger set if the service degrades during capture.

### Escalating Diagnostic Cost in the Right Order

**Existing metrics and logs** → **read-only telemetry queries** → **controlled sampled profiling or heap statistics** → **heap/core dumps only when genuinely required and approved**. You do not always walk strictly sequentially, but prefer lower-intrusion evidence whenever it suffices for a decision.

Even without a dump, you can mitigate using version/feature correlations, cgroup memory, and GC trends, while capturing dumps on canary/staging or an isolated replica once safe.

## 20. Readback Before Changing Memory, GC, or Capacity

Changing memory limits, JVM heap flags, Go GC settings, Node heap limits, canary rollouts, scaling, and restarts all impact production. The IC coordinates, TL proposes, approver authorizes scope, and Operator executes within authority.

### Sample Decision Brief

~~~text
INCIDENT: INC-2026-074 | 14:28 ICT
Objective: reduce checkout timeouts and prevent lost or duplicate transactions.
Impact: p99 up 5x; 2/4 r42 replicas OOMKilled; 5xx rising.
Verified: r42 post-GC heap rises across comparable traffic cycles;
          container memory hits limit; r41 shows no similar growth pattern.
Unknown: whether leak is in cache or native allocation; root cause unconfirmed.
Option A: bound/disable cache feature via tightly scoped flag.
Option B: raise memory limit; requires capacity check and node risk assessment.
Option C: roll back application; requires schema/event compatibility check.
TL Proposal: try A scoped to region-a under defined guardrails.
Approvers needed: emergency change approver; Data Owner if scope touches data.
Operator: E; target/version/region/flag preflight requested.
Guardrails: halt expansion if errors or DB connections rise;
            do not replay queue; notify IC on any transaction anomaly.
Checkpoint: 14:40; verify p99/5xx, RSS, post-GC slope, and business success.
Evidence: [dashboard] [GC metrics] [change ticket].
~~~

### Operator Readback

~~~text
Operator E: I will execute CH-074 only on checkout-api region-a,
revision r42, flag cache-warmup. No changes to region-b.
Approval covers this exact scope; I verified context and target.
Pre-change: 2/4 Ready, high p99, r42 RSS near limit.
Post-change: measure Ready, 5xx, p99, RSS, GC pauses, and checkout success.
If data signals or errors worsen, I will halt expansion and notify TL/IC.
~~~

**Having approval does not guarantee perpetual safety.** If preflight conditions change or the target diverges from scope, re-evaluate and re-approve per policy. The IC cannot override Data Owner or approver authority simply to cut MTTR.

## 21. Verifying Recovery: Beyond Stopping OOMs

### Four Verification Layers

| Layer | What to Verify | Pitfalls |
| --- | --- | --- |
| **Process/runtime** | No new crash loops/OOMs; GC pauses/frequency/CPU back in acceptable bounds; post-GC live set steady under representative load. | Heap dropping right after a restart does not prove the leak is fixed. |
| **Container/cluster** | Ready replicas meet demand, cgroup memory has headroom, node pressure eases, autoscaler stable. | Looking solely at Running or desired counts. |
| **Service/SLO** | p95/p99, error rate, throughput, timeouts, dependency load meet baseline/SLO. | Healthy averages can hide severe tail latency. |
| **Business** | Synthetic and real user flows succeed; queues drain; no lost/duplicate transactions; backlog tickets have owners. | Healthy API does not prove background workers and older transactions are fine. |

### Sizing the Observation Window to the Failure Mechanism

- **Time-based leak:** observe across enough traffic cycles and at least the duration over which memory previously grew; long-term post-incident monitoring may be required.
- **Batch-driven peak:** wait through at least one batch/cron cycle at comparable load.
- **Peak-traffic GC:** verify tail latency during representative load, not only off-peak hours.
- **Post-deploy restart storm:** observe cold start, cache warmup, and steady state.
- **Stateful workers:** verify idempotency, queue backlog, data state, and remaining items.

No universal "5 minutes stable" rule fits every service. The IC transitions to **monitoring/resolved** per definition, evidence, and policy; if root cause remains unfixed, document residual risk and assign a monitoring owner.

## 22. End-to-End Scenario: JVM Checkout Degrades Due to Cache Retention

*Hypothetical scenario for practicing Incident Command; all values, thresholds, and actions are illustrative.*

### 22.1. Context

Checkout API runs on the JVM with four replicas in `region-a`. At **13:40 ICT**, release `r42` enables per-tenant promotion caching. By **14:12**, checkout p99 jumps from 380 ms to 2.1 seconds and 5xx rises. Two pods restart; one pod's Last State records `OOMKilled`, exit code 137. Monitoring shows container memory near limit and rising GC pauses, while nodes do not report widespread memory pressure.

IC A declares a provisional SEV-2 incident per hypothetical policy. App TL B, Platform C, Operator E, Payments Owner G, Comms F, and Scribe H join.

### 22.2. Assignments and Observations

| Track | Investigation | Evidence | Unknowns |
| --- | --- | --- | --- |
| **App/JVM** | GC logs, heap metrics, cache entries, release diff. | `r42` post-GC heap climbing; cache entries growing per tenant. | Truly missing eviction or legitimate warmup? |
| **Platform** | Cgroup limits, RSS, node pressure, termination events. | One pod `OOMKilled`; RSS climbing; limited node headroom. | How much is native/off-heap memory? |
| **Payments/Support** | Transaction success, pending payments, tickets. | Checkout failures rising; transactions need reconciliation. | Are customer retries creating duplicate charges? |
| **Comms** | User impact and update schedule. | Verified checkout degradation. | Cannot yet confirm root cause or ETA. |

### 22.3. Decision Timeline

| Time ICT | Event | Safe Coordination |
| --- | --- | --- |
| **14:15** | IC declares status and objective: protect both checkout and data. | Single IC, TL, owners, checkpoint, and record source. |
| **14:18** | TL observes post-GC heap floor rising on revision `r42`. | Log retention hypothesis; do not declare "leak proven." |
| **14:21** | Platform confirms cgroup `OOMKilled` without broad node pressure. | Do not scale or bump limits solely due to exit 137. |
| **14:24** | TL proposes bounding the cache feature rather than immediate rollback. | DBA must verify rollback compatibility before other options. |
| **14:27** | Change approver authorizes disabling the flag in `region-a` only. | Operator reads back target and guardrails; region B untouched. |
| **14:30** | Change executed; cache entry count stops climbing rapidly. | Monitor GC pauses, RSS, SLOs, and dependency load. |
| **14:38** | p99 drops, 4/4 Ready, but backlog still needs processing. | Conditional Monitoring; do not claim full recovery yet. |
| **14:55** | Synthetic checkout and new transactions pass criteria; backlog owned. | IC evaluates resolved per policy; logs follow-up leak analysis. |

### 22.4. Risk Branch: Disabling Cache Overloads DB

Disabling the cache can raise **miss rates and push extra queries to the database**. Guardrails must therefore monitor connection pools, DB latency, transaction errors, and queues—not only falling memory. If DB saturation rises, TL/IC re-evaluate instead of expanding the change to other regions.

### 22.5. Postmortem Root-Cause Confirmation

In an authorized environment, profiling shows a per-tenant cache map lacked eviction once tenants became inactive. Object graphs and load tests confirm retained object counts grew with tenant IDs. The team adds cache bounds, TTLs, cleanup, cardinality tests, cache-entry metrics, and canary guardrails. This is a **hypothetical post-evidence conclusion**, not an assumption permissible in minute one.

## 23. Scenario 2: RSS Climbs While JavaScript Heap Stays Flat

An image-processing Node.js service shows steadily climbing process RSS. V8 heap used oscillates in a relatively stable band, and GC pauses barely change. Eventually the Node process is container `OOMKilled`.

### Hypotheses to Separate

- External `Buffer`/`ArrayBuffer` or native modules retaining image payloads.
- Image transform tasks failing to release buffers on error paths.
- Excessive concurrent requests or huge payloads creating legitimate peaks.
- Runtime/native allocator retaining freed memory for reuse rather than returning it to the OS immediately.
- Cgroup usage including page cache/other sources or an undersized container limit.

### Investigation Approach

1. Plot **RSS, V8 heap, external/array-buffer memory, concurrency, and image sizes** on one timeline.
2. Compare failing and stable revisions under equivalent workloads.
3. Track active jobs, buffer lifecycles, and aborted mid-flight requests.
4. If profiling is required, use authorized tools with bounded overhead.
5. Evaluate authorized mitigations capping image size/concurrency or isolating the code path, checking queues/latency and side effects.

Do not reflexively raise `--max-old-space-size` when **managed heap is not the primary growing component**.

## 24. Scenario 3: GC Pauses Trigger Liveness Probe Failures

A JVM service with a large heap experiences an unusual traffic surge; application p99 latency hits timeout thresholds. Kubernetes events show `liveness probe failed` followed by `Killing`. Previous logs contain no `OutOfMemoryError`; GC logs show long pauses coinciding with probe failures.

### What Must Be Verified

- Do GC pauses align **exactly** with probe failure timestamps?
- Are CPU throttling and thread-pool saturation slowing the probe independently?
- Does the liveness endpoint depend on a DB, lock, or the same thread pool as heavy requests?
- Does readiness pull unready pods out of traffic before liveness kills them?
- Did memory footprint and collection pressure shift after a release or payload change?

### Solutions to Evaluate

Reduce allocation pressure, throttle concurrency/traffic, or optimize caches/large-object handling; tune probe timeouts/thresholds when supported by evidence and verification. **Never disable liveness indefinitely** to hide pauses, as genuinely hung processes would then still pass as alive.

Notably, **probe failure is the direct trigger causing kubelet restarts** here; it does not prove `OOMKilled`. Use events, exit reasons, and GC logs to distinguish them.

## 25. Scenario 4: Go Worker Leaks Goroutines and Queues Back Up

A Go worker processes messages quickly during off-peak hours, but when a dependency slows down, waiting goroutines pile up; request contexts are not cancelled and work buffers accumulate. Process memory climbs and occasionally triggers `OOMKilled`. Looking only at cumulative heap allocations misleads the team into blaming normal request volume.

### Analysis Required

1. Measure **goroutine count**, queue depth, in-flight messages, and dependency wait times.
2. Correlate heap-in-use, allocation rate, RSS, and cgroup limits; inspect cgo/native memory if applicable.
3. Check cancellation/timeout propagation, concurrency caps, and connection-pool health.
4. Evaluate backpressure and worker limits; assess backlog and SLA impact.
5. Verify idempotency before any replay/restart to prevent duplicate processing.

**Go's GC cannot free objects still referenced by active goroutines/tasks.** Until task lifecycles terminate, adjusting `GOGC` will not eliminate the retention.

## 26. Communicating Before Root Cause Is Confirmed

Users do not need full heap/GC details; they need **impact, current status, actions underway, and the next update time**. The Communications Lead must separate technical hypotheses from verified facts.

### Initial Update Template

~~~text
[INC-074] 14:20 ICT — Investigating
We are observing slow or failed checkout requests in region A.
The response team is verifying the cause and deploying safe impact-reduction
steps within controlled boundaries. No verified recovery ETA is available yet.
Next update: 14:35 ICT on the official channel.
~~~

### Post-Mitigation While Monitoring

~~~text
[INC-074] 14:40 ICT — Recovering
A controlled mitigation has been deployed. Latency and error rates
are improving; the team continues monitoring service stability and
reviewing earlier potentially affected transactions.
We have not yet confirmed completion for all transactions.
Next update: 14:55 ICT.
~~~

### Technical Bridge Summary

~~~text
14:42 ICT | Impact: checkout p99/5xx in region-a improving.
Verified: r42 showed rising post-GC heap and RSS prior to mitigation.
Unverified: exact root cause, remaining native/off-heap effects.
Change: CH-074 disabled cache-warmup flag in region-a; verifying.
Risk: cache misses may increase DB load; Payments reconciling backlog.
IC: A | TL: B | Operator: E | Comms: F
Technical checkpoint: 14:50 ICT | Stakeholder update: 14:55 ICT.
~~~

Do not announce "memory leak permanently fixed" merely because the slope flattened after one change, nor claim "zero data loss" before Payments/Data Owners reconcile. **Update cadence is not a recovery ETA.**

## 27. Sample Incident Record and Decision Log

~~~yaml
# Hypothetical illustrative data; not a production configuration.
incident_id: "INC-2026-074"
service: "checkout-api"
chapter: "Application Incidents"
symptoms:
  - "p99 and 5xx increased in region A"
  - "Two r42 replicas OOMKilled"
severity: "Provisional SEV-2 per policy"
state: "mitigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T14:15:00+07:00"
incident_commander: "A"
technical_lead: "B"
platform_lead: "C"
operator: "E"
communications_lead: "F"
payments_owner: "G"
observations:
  - "r42 post-GC heap baseline climbed across roughly equivalent traffic windows"
  - "cgroup memory approached limit; no broad node pressure"
  - "GC pause p99 rose alongside latency"
hypotheses:
  - "cache promotion retaining entries too long: verifying"
  - "native/off-heap memory growth: not yet ruled out"
unknowns:
  - "root cause"
  - "final status of backlog transactions"
active_work:
  - "B: verify cache keys/TTL and safe profile; checkpoint 14:50"
  - "C: correlate cgroup/RSS/node pressure; checkpoint 14:50"
  - "G: reconcile transactions and backlog; checkpoint 15:00"
decision:
  id: "DEC-074"
  proposed_action: "Disable cache-warmup feature in region-a only"
  rationale: "Reduce retained set before choosing rollback"
  approval_state: "PENDING"
  scope: "region-a, checkout-api r42"
  guardrails:
    - "Monitor DB connections and transaction errors"
    - "Do not expand to region-b without a new decision"
next_technical_checkpoint: "2026-12-01T14:50:00+07:00"
next_stakeholder_update: "2026-12-01T14:55:00+07:00"
evidence_links:
  - "GC/dashboard [restricted link]"
  - "pod events/previous logs [restricted link]"
  - "change ticket [restricted link]"
~~~

**`approval_state: PENDING` means a change requiring approval has not yet been executed.** Upon approval and execution, append a new event with approver, time, scope, Operator, and result; never backdate history to imply prior approval.

### Timeline Separating Information Types

| Time ICT | Type | Content | Source/Owner |
| --- | --- | --- | --- |
| 14:12 | Observation | Checkout p99 and errors rose; one pod OOMKilled. | Dashboard, Platform. |
| 14:18 | Evidence | `r42` post-GC heap climbed across cycles; high GC pauses. | Runtime metrics / App Lead. |
| 14:21 | Hypothesis | Per-tenant cache may be retaining objects. | App TL, cache metrics. |
| 14:24 | Proposal | Reduce cache warmup in one region. | TL, awaiting approval. |
| 14:27 | Approval | Authorized approver signs off CH-074 for exact scope. | Change ticket. |
| 14:30 | Action | Operator executes and records readback. | Change log. |
| 14:38 | Interim Result | p99 drops, memory slope stabilizes; backlog remains. | Dashboard/Payments. |
| 14:55 | Verification | New transactions meet DoD; backlog items owned. | TL/Payments/Support. |

## 28. Investigation and Response Checklist

### Symptom Triage

- [ ] Designated IC, TL, and clear runtime, platform, and business owners.
- [ ] Verified user impact, Ready/desired replicas, revisions, nodes/zones, errors/p99/queues.
- [ ] Distinguished leak, legitimate load, OOM, GC pauses, and probe restarts.
- [ ] Recorded timeframes/timestamps, recent changes, and metric sources.
- [ ] Established authorized plan to preserve capacity and protect data.

### Evidence Collection

- [ ] Collected heap used/committed/max and **post-GC baseline** if supported by runtime.
- [ ] Collected process RSS, cgroup memory usage/limits, and node pressure.
- [ ] Collected allocation rate, GC pause counts/durations, CPU/GC overhead.
- [ ] Read Last State/termination reason, exit code, previous logs, and events.
- [ ] Correlated traffic, batches, request/tenant cardinality, and versions.
- [ ] Checked native/off-heap when RSS grew beyond the heap.
- [ ] Captured heap/core dumps or profiles only with headroom, approval, and secure storage.
- [ ] Documented hypotheses with discriminating tests, counter-evidence, owners, and checkpoints.

### Mitigation and Changes

- [ ] Defined user objective, data risk, options, scope, and fallback.
- [ ] Checked node capacity/quotas before increasing memory or replicas.
- [ ] Assessed version, schema, and message compatibility before rollback.
- [ ] Verified authorized approver sign-off or true applicability of a pre-approved runbook.
- [ ] Operator read back cluster, namespace, deployment, version, region, and guardrails.
- [ ] Avoided deploying two conflicting changes without an impact measurement plan.
- [ ] Set technical checkpoints, stakeholder update cadence, and clear owners.

### Recovery, Handoff, and Postmortem

- [ ] GC pauses/overhead, RSS/post-GC slope, and OOM/restarts stable under representative load.
- [ ] Ready capacity, SLO latency/errors, throughput, and dependency headroom met.
- [ ] Transaction success, queue lag, backlog, and business tickets verified.
- [ ] Unresolved risks assigned owners and review dates.
- [ ] IC updates status per policy; Comms avoids promising unverified ETAs.
- [ ] Handoff covers active changes, approvals, hypotheses, and update schedule.
- [ ] Postmortem actions have owners, deadlines, and verification tests.

## 29. Common Pitfalls

| Pitfall | Consequence | Alternative |
| --- | --- | --- |
| Treating high memory as a leak. | Wastes time on wrong optimizations or pointless restarts. | Compare post-GC baseline, load, caches, and retained objects. |
| Treating exit 137 as a guaranteed leak. | Misses spikes, other kills, or node pressure. | Check OOMKilled, cgroup/node, and runtime logs. |
| Measuring only JVM/Node heap, ignoring RSS. | Misses native buffers, stacks, mmap. | Track heap + native/process + cgroup. |
| Blaming GC collector for long pauses. | Wrong tuning when cause is retained set or CPU throttling. | Inspect allocation/live set, GC CPU, load, safepoints. |
| Restarting all pods on OOM. | Destroys evidence, triggers cold-start storm, loses Ready capacity. | Collect facts; use scoped rolling mitigation with guardrails. |
| Setting max heap near container limit. | Leaves insufficient native headroom, causing repeat OOMKilled. | Budget total process memory and node/cgroup overhead. |
| Scaling replicas while DB/caches are bottlenecked. | Pushes connection/traffic storms onto weak dependencies. | Assess end-to-end capacity and backpressure. |
| Taking full dump on nearly full node disk. | Disk pressure/eviction, sensitive data leakage. | Check overhead, restricted storage, prefer lighter profiles. |
| Opening public profiler ports to debug. | Exposes internal state and secrets. | Use authenticated, audited access. |
| Disabling GC or liveness to silence alerts. | Hides faults, increases risk and tail latency. | Find the mechanism; tune with verification. |
| Closing incident when RSS drops after restart. | Leak remains and recurs on the next load wave. | Observe over an appropriate cycle; keep follow-up owner. |
| Checking only API and ignoring workers/transactions. | Misses data inconsistency or backlogs. | Business DoD and Data/Payments Owner. |
| Blaming developers from one memory chart. | Fails to fix processes/guardrails. | Blameless postmortem with multi-layer evidence. |

## 30. Practice Exercises and Hints

### Exercise A — Flat Heap, Rising RSS

A Node.js process shows steady V8 heap used while RSS climbs with image-processing requests until `OOMKilled`. Name four data sources to compare and two hypotheses.

*Hint:* External/ArrayBuffer memory, native module usage, image sizes, in-flight jobs, RSS/cgroup, and heap; could be retained buffers, native leaks, allocator retention, or peak concurrency. Do not raise V8 heap limit right away.

### Exercise B — OOMKilled vs. OutOfMemoryError

One JVM logs `OutOfMemoryError`; another container of the same service shows reason `OOMKilled` and exit 137. Can you assume the same cause and mechanism?

*Hint:* No. Runtime OOM occurs when Java heap or another runtime region runs out; container `OOMKilled` involves cgroup/kernel accounting. Compare JVM heap, native, RSS, cgroup limits, OOM events, time windows, and workloads.

### Exercise C — GC Pauses Driving p99 Up

JVM p99 climbs alongside GC pauses, yet CPU throttling spiked abruptly after a resource change. Write a primary hypothesis and falsifying check.

*Hint:* GC wall-clock time may stretch due to CPU starvation rather than a leak. Inspect post-GC heap, allocation rate, throttling, request rate, and collector logs; compare against the prior revision.

### Exercise D — Is Adding Memory Always Safe?

A pod has a 1 GiB memory limit on a nearly full node; the TL proposes bumping it to 2 GiB without measuring native memory. What information should the IC demand before approval?

*Hint:* RSS/cgroup peak, node headroom, replica count, requests/limits and scheduling, leak vs. spike cause, eviction risk to other services, canary scope, fallback, owner, and checkpoint.

### Exercise E — Heap Dump in Production

An app has only tens of MiB of headroom and node ephemeral disk is nearly full. The team wants a full heap dump to find retaining paths. What are the risks and safer options?

*Hint:* Dumping can OOM the process, stall the service, fill disk, and expose sensitive data. Consider runtime metrics, authorized sampled profiling, an isolated replica, or staging reproduction; dump only with approval, resources, and secure storage.

### Exercise F — Go Worker Holding Goroutines

Go worker goroutines climb during dependency timeouts; memory rises and queue lag spikes. How do you distinguish a leak from a legitimate backlog, and how do you verify business correctness?

*Hint:* Goroutine profiles, context cancellation, queue depth/inflight, timeouts, heap in-use, native memory, ACK/idempotency, and replay risks. Use authorized concurrency/backpressure caps rather than restarting all workers.

### Exercise G — Caches and Downstream Risk

Disabling the cache lowers heap usage but spikes DB connections. Design guardrails and stop conditions for a limited-scope change.

*Hint:* Watch DB p95, connections, saturation, error rate, checkout success, cache misses, RSS/post-GC, and queues; expand only after re-evaluation and re-approval if scope or risk changes.

### Exercise H — 30-Minute Game Day

Assign IC, App/Runtime TL, Platform/SRE, DBA, Operator, Comms, Scribe, and Payments Owner. Facilitator injects sequentially:

1. **Minute 0:** checkout p99 and timeouts climb; memory usage is high.
2. **Minute 4:** one pod is `OOMKilled`/137; another restarts due to liveness.
3. **Minute 7:** JVM post-GC heap climbs across cycles; RSS climbs faster than heap.
4. **Minute 10:** native buffer metrics rise alongside a 20% traffic increase.
5. **Minute 13:** TL proposes a heap dump; node disk is nearly full.
6. **Minute 16:** increasing the memory limit would exhaust node headroom.
7. **Minute 19:** cache feature suspected of retaining objects; Change Approver unavailable.
8. **Minute 22:** backup approver signs off on a region-A-only mitigation.
9. **Minute 25:** p99 improves, but DB connections and queue lag climb.
10. **Minute 30:** IC decides between monitoring vs. further mitigation and sets the Comms schedule.

Team evaluation:
- Did they distinguish memory leaks, GC pauses, cgroup OOM, and liveness restarts?
- Was evidence collected at the right layers and times?
- Were heap dump overhead and security risks evaluated?
- Were proper approver, preflight, and scope readback followed?
- Were downstream and business risks monitored post-mitigation?
- Did they avoid announcing root cause or recovery before sufficient evidence?
- Are owners, deadlines, guardrails, and postmortem actions assigned?

## 31. Preventing Recurrence: Testing, Limits, and Observability

### 31.1. Design Memory with Explicit Lifecycles

- Enforce TTLs/eviction, capacity bounds, and ownership on caches, maps, sessions, and task registries.
- Clean up listeners, subscriptions, buffers, native handles, and connections on request completion or error.
- Stream large payloads where appropriate; bound concurrency and batch sizes.
- Apply timeouts/cancellation to threads/goroutines/tasks, covering error and shutdown paths.
- Test worker idempotency so memory/restart incidents do not create duplicate transactions.

### 31.2. Instrument the Application

- Managed heap used/committed/max and runtime-specific post-GC occupancy.
- Allocation rate, GC pause histograms, collection counts, and CPU spent in GC.
- Process RSS, cgroup memory/limits, node pressure, CPU throttling.
- Cache entries/bytes, native buffers, goroutine/thread counts, connection pools, pending tasks.
- SLOs (p95/p99, errors, throughput), queue lag, and business success.
- Automatic correlation of release/config/feature/limit changes onto metric timelines.

### 31.3. Pipeline Testing and Drills

- Soak tests long enough to reveal retention; load tests with realistic traffic and tenant cardinality.
- Burst/batch tests measuring memory peaks and GC pauses, not only average latency.
- Controlled kill/restart/probe-failure tests verifying worker idempotency.
- Canary rollouts with rollback compatibility, alerts, and memory/GC guardrails.
- Tabletop scenarios covering low disk for heap dumps, absent approvers, and non-heap native growth.
- Verify stakeholder messaging and recovery DoDs include business signals.

### 31.4. Alerts Should Reflect Impact, Not Just High Memory

| Alert or Warning | Objective | Avoid |
| --- | --- | --- |
| Memory usage trending toward limit | Detect shrinking headroom before OOM. | Paging on a single 90% point and calling it a leak. |
| OOMKilled / restart spike | Detect capacity loss and crash loops. | Concluding root cause from exit codes. |
| GC pause p99 / overhead rising | Detect tail latency and throughput loss. | Ignoring traffic and CPU throttling. |
| Post-GC live set rising under equivalent load | Detect suspected retention. | Declaring a certain leak before checking caches/batches. |
| RSS growing beyond managed heap | Alert on native/off-heap/cgroup growth. | Simply raising heap max. |
| SLO/error/queue/business anomalies | User and data impact. | Declaring recovered just because pods are Running. |

## 32. Blameless Postmortems: From Symptoms to Preventive Systems

An effective postmortem does not stop at "who wrote the RAM-hungry code?" It examines **why memory growth went undetected, why OOM/GC impact spread, what slowed mitigation, and which controls can improve**.

### Postmortem Questions

1. Which mechanism was proven: managed leak, native leak, legitimate peak, GC, OOMKilled, probe restart, or node pressure?
2. Why did existing metrics not differentiate early? Were post-GC, RSS, or cgroup histories missing?
3. Which release, feature, or config changed allocation, retention, caching, or memory limits?
4. Did soak/load/canary tests cover peak traffic, cardinality, and warmup?
5. Did anyone run restarts, heap dumps, scaling, or tuning that wiped evidence or increased impact?
6. Did approvers and runbooks define scope, headroom, data safety, and stop conditions clearly?
7. Were GC tuning and memory limits set from real measurements or stale assumptions?
8. Can bounded caches, backpressure, retry caps, graceful shutdown, and idempotency reduce risk?
9. Was recovery verified via SLOs and business flows, or merely container Running?
10. Were any communication promises, handoffs, or backlog owners missed?

### Turning Findings into Testable Actions

| Finding | Improvement | Verification |
| --- | --- | --- |
| Cache leak appears only at high tenant counts. | TTL/eviction and cache caps; entry/byte metrics. | Multi-tenant soak test with stable post-GC baseline. |
| RSS climbs while heap stays flat; no native metrics. | Add external/native/cgroup telemetry. | Buffer retention drill detects the exact layer. |
| GC pause p99 degrades under CPU throttling. | Re-evaluate CPU requests/limits and collector config under load. | Load test comparing before/after p99, GC, and throttling. |
| Production heap dump fills disk. | Overhead runbook, restricted storage, lightweight profiling options. | Game day near disk exhaustion without secondary outage. |
| OOMKilled due to mis-sized requests/limits. | Capacity model, headroom, and canary guardrails. | Peak load and node pressure testing. |
| Worker restart duplicates transactions. | Idempotency and checkpoint/ack semantics. | Crash injection before and after data writes. |
| Disabling cache overloads DB. | Guardrails covering cache misses, DB latency, connections, and business success. | Mitigation drill under downstream saturation. |
| Incident closed when memory dropped post-restart. | Recovery DoD requiring post-GC trend, SLOs, and business checks. | Game day with leak recurring across traffic cycles. |
| Unclear dump/approver authority. | Update SME roster and emergency access/approval matrix. | Tabletop with absent approver and complete audit trail. |

Every action needs an **owner, deadline, and re-testable completion condition**. An early hypothesis that proved wrong under missing facts is no reason for blame; what matters is whether the organization provides telemetry, challenge mechanisms, and feedback loops to update decisions as evidence evolves.

## Key Takeaways

**Memory leaks, OOM, and long GC pauses are distinct problems, even though they can form a cascading degradation loop.** Rising heap is not automatically a leak; rising RSS is not automatically a heap leak; exit 137 is not automatically a memory leak; `OOMKilled` must be read alongside cgroup and runtime data; long GC pauses must be correlated with allocation, live set, CPU, and tail latency. Start from **user impact**, gather evidence across **runtime → process → container → node**, compare load and revisions, and choose mitigations with authorization, guardrails, and verification sources. Never raise memory, restart, expose profilers, or capture dumps without a plan. Consider recovery complete only when **memory and GC stabilize under representative load, Ready capacity and SLOs hold, data/transactions are accurate, and backlog items have owners**. Then run a blameless postmortem and improve runbooks so the next response is safer.
