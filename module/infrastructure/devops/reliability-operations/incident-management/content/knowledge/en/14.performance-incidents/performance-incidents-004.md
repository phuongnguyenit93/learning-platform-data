# Identifying CPU, Memory, Connection, and Thread Exhaustion

During a checkout incident, dashboards show p99 latency climbing from 400 ms to 6 seconds. The on-call team sees application CPU at only ~45% and assumes it cannot be a resource incident. Yet the **database connection pool is completely full at 40/40 connections**, hundreds of requests are waiting to acquire a connection, and most worker threads are blocked on database calls. Simply spinning up more pods without inspecting database capacity can increase total connections and downstream pressure, making the incident worse.

In another case, container CPU constantly hits its quota and suffers **throttling** even while host CPU sits mostly idle. Or a process uses high memory, most of which is reclaimable cache rather than a memory leak. Or total connection sockets remain low while **file descriptors** run out due to unclosed files or pipes. All four forms of resource exhaustion can trigger high latency, falling throughput, timeouts, and errors, yet **verification and mitigation methods differ completely**.

This lesson belongs to the **Performance Incidents** chapter in **DEVOPS_INCIDENT_MANAGEMENT**. The focus is pinpointing the resource genuinely constraining capacity; assessing impact and severity; running Incident Command safely; confirming recovery through user outcomes; and preparing emergency comms, blameless postmortems, runbook improvements, and game days.

**After this lesson, you will be able to:**

1. Distinguish **CPU saturation/throttling**, **memory pressure/OOM**, **connection exhaustion**, and **thread/worker starvation**.
2. Read supporting signals such as run queues, GC pauses, pool waits, rejected tasks, in-flight requests, and queue age instead of jumping to conclusions from one utilization number.
3. Locate bottlenecks across **host, container, process, application pool, database, or dependencies** using timestamped, scoped evidence.
4. Select mitigations with clear limits, approvers, verification criteria, and reversal paths.
5. Design Monitoring/Resolved conditions that never mask business impact, data risk, or low-traffic user cohorts.

## 1. What Does “Resource Exhaustion” Actually Mean?

A resource is **exhausted or saturated** when **demand exceeds supply at the moment needed**, forcing work to wait, get rejected, fail, or breach safety conditions. High utilization percentages **do not automatically** prove an incident.

| Concept | Question | Example |
|---|---|---|
| **Utilization** | How much of the allocated resource is in use? | CPU at 90% of container limit; 38/40 DB connections active. |
| **Saturation/pressure** | Is work waiting or getting rejected due to the limit? | Rising CPU runnable queue; growing pool pending count; aging worker queue. |
| **Capacity** | Under current request mix, how much accurate work can the system finish? | 500 logical checkouts/s within latency and data bounds. |
| **Headroom** | How much slack remains if traffic rises or a dependency slows? | Connection pool has 20% left, yet is the database itself capable? |
| **User impact** | Can customers complete operations on time and with valid data? | Checkout times out or money is charged without order confirmation. |

For example, a cache occupying nearly all memory allocated to it **can be completely normal** if memory is reclaimed promptly without reclaim stalls or OOMs. Likewise, a batch processor can run at 100% CPU for long stretches while easily meeting committed deadlines.

Conversely, **40% CPU** never rules out saturation. A single thread or CPU core can be pinned at 100% while other cores sit idle; or processes may be blocked waiting on DB, locks, disk, or sockets, keeping CPU low while latency soars.

### Four Questions Before Saying “Exhausted”

1. **Which limit?** CPU quota, cgroup memory, max connections, file descriptors, pool size, max workers, or provider quota?
2. **Is there queueing or rejection?** CPU scheduler wait, GC/reclaim, connection pending, task queue, lock wait, or rejected requests?
3. **Where is it measured?** Host, node, pod, container, process, JVM, application pool, DB server, or gateway?
4. **What is the user impact?** Latency, throughput/goodput, error rate, timeouts, data integrity, and affected segments?

## 2. Diagnostic Map Across Four Exhaustion Types

| Exhaustion Type | Typical Signs | Strong Supporting Signals | Common Confusions |
|---|---|---|---|
| **CPU** | Slow requests, flat throughput under load, runnable work piling up. | Per-core/quota CPU utilization, run queue, CPU throttling, CPU profiling, GC CPU. | Assuming high CPU is always root cause; low average CPU means no bottleneck. |
| **Memory** | Rising GC pauses, allocation stalls, swap/reclaim, OOM kills, restarts. | Working set/RSS/heap, heap-after-GC, memory limits/events, major page faults, OOMKilled. | High memory used is always a leak; raising heap fixes leaks. |
| **Connections** | Cannot acquire DB/HTTP connection, acquire timeouts, connection refused/reset. | Pool active/idle/pending/max, acquisition latency, DB max connections, socket/FD usage. | Raising pool size always raises throughput; all timeouts are network outages. |
| **Threads/workers** | Requests queue despite spare CPU, blocked workers, rejected tasks, event-loop lag. | Active/max threads, task queue, rejected count, thread states/dumps, lock contention, event-loop delay. | Adding threads always helps; high thread count alone is a bug. |

**One incident can exhibit all four simultaneously.** Memory pressure triggers heavy GC → CPU spikes → requests hold connections longer → thread pools fill → throughput drops. Finding the **causal chain and primary constraint** matters far more than labeling the incident by whichever metric turned red first.

## 3. Identifying CPU Saturation and Throttling

CPU saturation occurs when **CPU-ready work must wait** or receives insufficient execution time to meet latency/throughput goals.

### 3.1. Signals to Inspect

| Metric/Signal | Meaning | How to Read During Incidents |
|---|---|---|
| **CPU usage per core** | Actual CPU time consumed. | One process burning 1 full core differs from a container capped at 0.5 cores. |
| **CPU utilization vs quota/limit** | Usage relative to assigned cap. | Use cgroup quota/CPU limit as denominator, not total host CPU. |
| **CPU throttled periods/time** | Container paused by scheduler after burning its period quota. | Rising throttled ratio alongside latency and runnable queues is strong evidence to inspect. |
| **Runnable queue / scheduler wait** | Work ready to execute yet waiting for CPU. | Separates CPU contention from blocked I/O or DB waits. |
| **Per-core CPU** | Load distribution across logical CPUs. | One core at 100% can choke an event loop while aggregate CPU reads 12.5% on an 8-core box. |
| **CPU profiler / top stacks** | Where CPU goes: JSON encoding, TLS, regex, compression, crypto, GC? | Profile safely to find hotspots; high CPU may be a symptom of retries. |
| **Latency, goodput, queue** | User outcomes and serving capacity. | CPU is a candidate cause only when aligned with impact in the same window. |

### 3.2. Host CPU, Process CPU, and Container Quota Differ

A pod on a 32-core node may have a **1-CPU-core limit**. Seventy percent free node capacity gives the pod zero headroom once it hits its 1-core quota. Conversely, **container CPU usage** tracks allocated CPU consumed; under heavy throttling, usage plateaus even as requests pile up.

In Kubernetes, examine together:

- **Pod/container CPU usage** alongside CPU requests and limits.
- **Throttling** where CPU quotas apply.
- **Node CPU / CPU steal** when evidence points to host contention or virtualization noise.
- **Service latency and queues** to verify whether throttling actually harms users.

**Throttled period ratio** is the fraction of quota periods experiencing at least one throttle event; it **does not equal percentage of CPU time lost**, so never simplify “30% throttled periods = 30% capacity lost.”

### 3.3. High CPU Can Be a Downstream Consequence

Retry storms spike request attempts, error logging, TLS handshakes, and GC activity. CPU climbs during the incident, yet **the initial trigger may be dependency timeouts, a deploy, or retry policies**. Therefore:

1. Compare **logical demand vs HTTP attempts** to catch retry amplification.
2. Inspect **CPU profiles, GC, and abnormally growing operations**.
3. Cross-check **change timelines, routes/regions**, and before/after metrics.
4. Pick verifiable mitigations rather than blindly raising CPU limits while ignoring the load generator.

### 3.4. Low Aggregate CPU Can Still Hide a CPU Bottleneck

A single event-loop thread running synchronous work at 100% on one core of a multi-core host keeps pod-average CPU modest while **event-loop delay** and tail latency jump. Or a CPU-bound process constrained to a 0.25-core quota chokes at moderate traffic. Know the **concurrency model** and real caps rather than trusting a single average.

## 4. Identifying Memory Pressure, GC, and OOM

Memory matters, yet “memory used” alone says too little. A program may allocate heavily for effective caching; or leak live objects, grow its working set with active requests, or OOM even when a Java heap looks half empty due to **native/direct memory**.

### 4.1. Memory Layers

| Layer | What to Know |
|---|---|
| **Node/host physical memory** | Memory pressure, reclaim, swap, and co-located workloads. |
| **Container/cgroup memory limit** | Container memory cap, memory usage, `memory.events`, and cgroup OOM risk. |
| **Process RSS / resident memory** | Physical resident memory of the process across all region types. |
| **Runtime heap** | Managed object memory, heap used/max, allocation rate, and GC. |
| **Native/direct memory** | Thread stacks, direct buffers, mmap, native libraries, allocators, off-heap regions. |
| **File cache** | Kernel page cache reclaimable depending on pressure and state. |
| **Swap / page faults** | Reclaim or page-in signals driving latency; meaning depends on host setup. |

### 4.2. Signs of Genuine Pressure

- **OOMKilled / exit codes or rising restarts** tied to memory exhaustion; in Kubernetes, check pod events and termination history.
- **Steadily climbing heap-after-GC** under steady workload suggests unintended object retention; analyze before declaring a leak.
- **Rising GC pauses, GC CPU, and allocation rate** coinciding with p99 spikes, timeouts, or throughput drops.
- **Memory reclaim stalls / major page faults** slowing requests even when CPU looks moderate.
- **RSS/working set hugging the cgroup limit**, especially with `memory.events` showing near-OOM/reclaim and visible service impact.
- **Memory scaling with in-flight count, queues, or cache entries**, representing valid working set under heavy load that exceeds sizing assumptions.

**High working set is not automatically a memory leak.** Container working-set metrics can include page cache or non-easily-reclaimed pages depending on exporter/kernel; correlate with heap, RSS, cgroup events, GC, and traffic changes.

### 4.3. Distinguishing Leaks, High Load, and Fragmentation

| Observation | Hypothesis | How to Verify |
|---|---|---|
| Heap-after-GC climbs steadily over hours despite flat requests and cache. | Retained objects / leak. | Heap trends, retention analysis, safe allocation profiling. |
| Heap/RSS rises with in-flight load and drops once queues drain. | Concurrency-driven working set. | Correlate concurrent tasks, requests, and post-recovery memory. |
| Heap stays steady while RSS climbs sharply. | Native/direct buffers, thread stacks, allocators, or mmap. | Native memory/cgroup metrics, thread counts, direct buffers—never heap charts alone. |
| Memory hits limit, pod OOMKilled and restarts. | Limit too low, burst allocation, or leak; cause still unknown. | Pod/container events, memory events, request mix, heap/native breakdown. |
| GC pauses rise while app CPU looks normal or spiky. | Allocation pressure, heap sizing, long-lived objects. | GC logs/metrics aligned to latency; avoid blaming GC alone. |

### 4.4. Mitigations Requiring Caution

Raising memory limits helps **when data confirms legitimate memory demand and nodes have headroom**, yet never fixes an unbounded leak. Restarting pods temporarily clears leaked memory, yet drops caches, adds cold starts, interrupts in-flight requests, or pushes traffic to other regions.

**Never take massive heap dumps on saturated production instances** without assessing stop-the-world pauses, disk cost, sensitive data exposure, and storage authorization. Start with metrics/GC logs and lightweight sampling before running approved deep captures.

## 5. Identifying Connection Exhaustion: Pools, Sockets, and File Descriptors

“Connection” in an incident can refer to several distinct limits:

1. **Application pools** for DB, Redis, or HTTP clients.
2. **Server connection limits** on PostgreSQL/MySQL/vendors.
3. **TCP sockets** (`ESTABLISHED`, `SYN_SENT`, `TIME_WAIT`) and network limits.
4. **File descriptors (FDs)** per process/container, covering sockets **as well as files and pipes**.
5. **NAT/ephemeral ports/conntrack** on hosts, gateways, or cloud egress.

Each limit has different symptoms and owners; avoid vague notes like “hit max connections.”

### 5.1. Application Connection Pools

| Metric | Meaning | Read Together With |
|---|---|---|
| **Active connections** | Connections currently checked out of the pool. | Continuous `active=max` signals nearing ceiling; check pending/wait. |
| **Idle connections** | Connections sitting free in the pool. | `idle=0` alone is not an incident if queues are zero and latency holds. |
| **Pool max/min** | Concurrency cap toward dependency. | Sum across replicas can exceed server limits. |
| **Pending/acquire waiters** | Tasks waiting to borrow a connection. | Sustained growth alongside latency clearly signals saturation. |
| **Acquisition latency/timeouts** | Time waiting for a connection and acquire failures. | Separates pool wait from slow query execution. |
| **Connection hold time** | How long an operation keeps a connection checked out. | Slow queries, long transactions, or leaks keep pools pinned. |

A pool capped at 40 with `active=40`, `pending=200`, `acquisition p95=2 s`, and rising timeouts strongly indicates **pool exhaustion**. Yet if query duration jumped from 50 ms to 1 s, **each connection is simply held too long**, not “configured too small.” Raising pool max to 200 could launch 200 competing queries against the database and worsen the outage.

### 5.2. Connection Leak vs Slow Dependency

- **Leak / missing release:** active count fails to drop after work finishes or diverges from live requests; audit transaction/pool release paths.
- **Long-running transactions:** connections are properly released yet held far too long by locks, slow queries, network stalls, or missing timeouts.
- **Server quota exceeded:** app fails to open connections even below local pool max; DB logs “too many connections” or rejects increase.
- **Connection churn:** rapid open/close cycles, TLS handshakes, rising `TIME_WAIT`; pool reuse and keep-alive may be misconfigured.
- **Egress/NAT exhaustion:** one pod group fails outbound calls while its DB pool stays free; have networking SMEs inspect quotas and counters.

**High `TIME_WAIT` count alone does not prove port exhaustion.** Confirm port/FD exhaustion using actual socket/FD errors (`errno`), limits, and active utilization counters.

### 5.3. File Descriptors and Sockets Extend Beyond DB Pools

A process can throw “Too many open files” when FD counts hit limits even if TCP sockets are only a small fraction. Unclosed log files, pipes, event handles, and watchers all consume FDs.

During triage, check:

- **Process open FDs** against soft/hard OS/runtime limits.
- **Socket states** inside the relevant container/network namespace, not just host totals.
- **Connect errors, resets, timeouts**, plus ephemeral port or NAT limits where evidence points there.
- **Connection creation rate**, keep-alive reuse ratio, and long-lived sessions.

Never arbitrarily bump `ulimit` or pool sizes without checking **FD leaks, downstream capacity, and change approvals**.

## 6. Identifying Thread Pool, Worker, and Event-Loop Starvation

Workers may be **OS threads**, **thread pool tasks**, **event loops**, **worker processes**, or **coroutines/async tasks**. “Thread exhaustion” is often used loosely, so identify the exact concurrency model.

### 6.1. Signals of Thread/Worker Starvation

| Signal | When Concerning | Distinguish From |
|---|---|---|
| **Active / max workers** | Pinned at max alongside growing task queues and request timeouts. | Pool briefly hitting 100% for seconds with no queue or user impact. |
| **Task queue depth/age** | Queued tasks aging toward or past deadlines. | Queue growth from metric changes or safely deferrable jobs. |
| **Rejected tasks** | Executor rejects tasks because pool/queue is full. | Gateway 429s are not necessarily executor rejections. |
| **Thread states** | Many threads `BLOCKED`/`WAITING` on locks, I/O, or connections. | CPU-bound `RUNNABLE` threads require different remedies. |
| **Lock contention / deadlock** | Wait times climb, no forward progress or circular lock waits. | Adding workers worsens lock contention. |
| **Event-loop lag** | Synchronous work/callbacks stall other queued events. | Thread count stays flat while a single loop stalls. |
| **Worker availability** | Autoscaler shows many pods yet few workers are truly ready. | Ready pods may still be cold on caches/connections. |

### 6.2. CPU-Bound vs Blocked Threads

Two systems both show 32/32 active workers and 500 pending tasks:

- **System A:** workers are mostly `RUNNABLE`, CPU quota is saturated, profiles show CPU-heavy synchronous compression. Suspect CPU saturation or heavy algorithms.
- **System B:** workers are mostly `WAITING`/`BLOCKED` on DB connection acquisition, CPU sits at 35% of quota. Suspect **pool/lock/dependency starvation**, not CPU shortage.

Adding threads in B merely creates more tasks waiting on the DB. Adding CPU in B does nothing. In A, raising CPU quota/replicas **may** help if downstream has headroom, while still requiring checks on why CPU spiked and data safety.

### 6.3. Concurrency Capacity Example

In a simplified synchronous model, **32 workers** each taking 0.2 seconds per task with no other bottlenecks yield theoretical capacity around \(32 / 0.2 = 160\) tasks/s. If dependency waits stretch each task to 2 seconds, capacity plunges to roughly \(32 / 2 = 16\) tasks/s.

This is an **illustrative estimate**, not a benchmark: real latencies follow distributions, async code can yield workers while waiting, and competing resources plus retries complicate behavior.

### 6.4. Thread Leaks, Deadlocks, and Long Blocking

Steadily rising thread counts per request suggest thread leaks or unclosed executors, though a large fixed pool can also be intentional design. Correlate **traffic, live thread count, stacks, and thread creation limits**.

Confirm **deadlocks** via lock-cycle evidence, thread dumps, or profilers—never assume deadlock just because requests hang. Many threads waiting on one slow lock indicate lock contention, not necessarily deadlock. On event loops, one long synchronous operation stalls everything without spawning extra threads.

## 7. Amplification Loops: One Exhaustion Triggers Another

Do not treat the four exhaustion types as isolated silos:

~~~mermaid
flowchart TD
    A["Slow DB dependency / rising lock wait"] --> B["Connections held longer"]
    B --> C["Pool active hits max, pending rises"]
    C --> D["Worker threads blocked / queue grows"]
    D --> E["p99 latency and timeouts rise"]
    E --> F["Client/service retries"]
    F --> G["Attempt load climbs"]
    G --> A
    F --> H["Allocation/logging increases"]
    H --> I["GC pressure / CPU rises"]
    I --> E
~~~

The loop may start from a **query regression, traffic surge, dependency outage, or timeout/retry change**. During observation, one team sees rising CPU and GC, another sees full DB pools, and a third sees blocked threads. Each metric tells **part of the truth**, yet mitigations must break **the mechanism keeping the system degraded**.

### Do Not Infer Causality from Alert Firing Order

CPU alerts may fire first simply due to shorter rule windows, while DB lock waits started earlier under longer DB alert windows. Record separately:

- **Event time:** when symptoms/limits actually started in telemetry.
- **Detected time:** when humans or systems received actionable alerts.
- **Declared time:** when the incident was declared.
- **Mitigation/recovery time:** when actions took effect and when users recovered.

Postmortems correlate all sources afterward without **rewriting live-log hypotheses as though known from minute one**.

## 8. Building Observability That Separates Causes

An incident performance dashboard should align **all four resource layers and user outcomes** on a shared timeline:

| Observation Block | Metrics to Include | Purpose |
|---|---|---|
| **User journey** | On-time transaction success rate, client/server p50/p95/p99, 5xx/429/timeouts, goodput. | Confirm user impact; avoid optimizing resource charts while users fail. |
| **CPU** | Core/quota usage, CPU throttling, runnable queue/CPU wait, per-core hotspots, GC CPU. | CPU-bound, quota cap, or secondary consequence? |
| **Memory** | RSS/working set, live/after-GC heap, GC pauses, allocation rate, OOM events/restarts. | Leak, burst allocation, native memory, or reclaim? |
| **Connections** | Pool active/idle/pending/max, acquire p95, DB server active/limit, connect failures, FD usage. | Pool queue, server quota, socket/FD limit, or dependency hold time? |
| **Threads/workers** | Active/max, queue age/depth, rejected tasks, thread states, event-loop delay, lock waits. | Starvation, blocked I/O, contention, scheduler, or event loop. |
| **Dependencies** | DB slow queries/locks, vendor p95/errors/quotas, cache misses, queue backlog/oldest age. | Where work stalls or retries generate load. |
| **Change markers** | Deploys, feature flags, pool settings, CPU/memory limits, autoscaler events. | Narrow scope without assuming automatic causality. |

### 8.1. Segment Before Calling It “System-Wide”

Ensure filtering by **route, tenant, region, version, pod, dependency, and business method**. One heavily CPU-throttled pod can slow 5% of requests while global p95 barely moves. One payment method with a dedicated pool can fail completely while aggregate checkout looks green.

At the same time, control **metric cardinality**: never place raw user IDs, order IDs, or trace IDs in time-series labels. Use access-controlled traces/logs and protected datasets when investigating individual transactions.

### 8.2. Distinguish Missing Data from Healthy Resources

A pod that just OOMKilled vanishes from p95 metrics because it serves zero requests. A service whose traffic is blocked at the gateway reports 0% CPU. Whenever charts go blank or sample counts plunge:

- Check **scrape/telemetry health, pod restarts, and routing**.
- Check **edge/client outcomes** and synthetics on impacted flows.
- Mark state as “insufficient data,” never treating 0 errors or 0 latency as healthy.

## 9. Step-by-Step Triage: From User Impact to Constraining Resource

### Step 1 — Verify User Impact

Measure **logical operations succeeding within deadline**, errors, timeouts, queues, and business data. Identify affected endpoints/tenants/regions, approximate onset, and confidence. Never wait for root cause to classify severity once risk is clear.

### Step 2 — Compare Offered Load vs Completion Capacity

Compare **logical demand, HTTP attempts, accepted, completed, goodput, and rejections**. If attempts outpace logical demand, suspect retry amplification. If completions fall at baseline offered load, suspect capacity degradation.

### Step 3 — Find the First Queue and Real Limit

Walk the request path:

~~~text
Client → CDN/Gateway → App workers → Connection pool
       → Database / Vendor → Queue worker → Business outcome
~~~

At each hop ask: **where is work waiting?** CPU scheduler, event loop, executor queue, pool acquisition, lock wait, network, vendor quota, or background queue?

### Step 4 — Test Resource Hypotheses and Counter-Evidence

| If Suspecting... | Supporting Evidence | Counter-Evidence / Constraints |
|---|---|---|
| **CPU** | Near quota ceiling, rising throttling/run queue, CPU-bound profile. | CPU unsaturated, workers blocked on DB, p99 still high. |
| **Memory** | RSS/heap pressure, GC pauses, reclaim/OOM/restarts aligned in time. | Memory high yet flat/reclaim clean; latency sits in pool waits. |
| **Connections** | `active=max`, rising pending/acquire latency and connect failures. | `pending=0`, fast acquires; slowness happens after connection acquired. |
| **Threads** | `active=max`, rising task queue/rejections, blocked/runnable states. | Workers idle, requests blocked upstream; queue actually sits at gateway. |

### Step 5 — Separate Cause from Effect

CPU jumping **after** timeouts start may be retry/logging fallout. Pools filling **after** query duration jumps point to connections held too long. Align timestamps and traces from consistent sources, remembering **chronological order alone never proves causality**.

### Step 6 — Choose Safe Mitigations

IC and Technical Lead agree on **impact-reduction goals, hypotheses, scope, executor, approver, risks, rollback, and verification checkpoint**. In severe incidents, triage and mitigation tracks run concurrently; never delay data protection waiting for a perfect diagnosis.

## 10. Illustrative Metrics and PromQL Queries

The queries below are **thought models**, not copy-paste configs for every stack. Verify real metric exporters, labels, units, and instrumentation semantics.

### 10.1. Container CPU Usage

~~~promql
# Average CPU cores consumed by containers named checkout:
sum by (pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace="production", container="checkout"
  }[5m])
)

# Fraction of CFS periods throttled, valid only when series has data:
sum by (pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="production",container="checkout"
  }[5m])
)
/
sum by (pod, container) (
  rate(container_cpu_cfs_periods_total{
    namespace="production",container="checkout"
  }[5m])
)
~~~

**Limitations:** CPU usage in cores is not % of host. Compare against the same container's quota/limit to gauge headroom. A throttled period indicates throttling occurred in that period, **not the percentage of CPU time lost**. Series may be absent depending on runtime/monitoring; a 0 denominator means no-data.

### 10.2. Memory and OOM

~~~promql
# Working set per pod/container, in bytes per exporter:
sum by (pod, container) (
  container_memory_working_set_bytes{
    namespace="production",container="checkout"
  }
)

# OOM event counter increase if exporter/cgroup exposes this metric:
increase(container_oom_events_total{
  namespace="production",container="checkout"
}[15m])
~~~

**Note:** `container_oom_events_total` here is **hypothetical** and not guaranteed across all cAdvisor/Kubernetes setups. Reliable detection must check **pod termination reason `OOMKilled`, restart counts, node/container events**, and deployed metrics.

### 10.3. Connection Pools and Executors

Assume the app instruments `db_pool_active_connections`, `db_pool_max_connections`, `db_pool_pending_acquires`, `worker_pool_active_threads`, and `worker_pool_max_threads`:

~~~promql
# Pool utilization fraction; avoid mixing pools with different limits:
db_pool_active_connections{service="checkout"}
/
db_pool_max_connections{service="checkout"}

# Connection wait queue (per instance/pool):
db_pool_pending_acquires{service="checkout"}

# Executor busyness (useful only alongside queue/rejected metrics):
worker_pool_active_threads{service="checkout"}
/
worker_pool_max_threads{service="checkout"}
~~~

These names are **not universal across HikariCP, JDBC, Go, Node, Redis, or HTTP clients**. Actual adapters differ in names and semantics. A pool at 100% for a few seconds can be normal; **rising pending counts, acquisition latency, timeouts, and user impact** justify concluding exhaustion.

### 10.4. Measuring User Outcomes for Verification

~~~promql
# Goodput if each logical checkout increments once upon success:
sum(rate(checkout_logical_outcomes_total{
  service="checkout",outcome="success"
}[5m]))

# Error ratio over finished logical outcomes:
sum(rate(checkout_logical_outcomes_total{
  service="checkout",outcome="failure"
}[5m]))
/
sum(rate(checkout_logical_outcomes_total{
  service="checkout"
}[5m]))
~~~

Valid only when instrumented **per logical operation** with clear rules for final outcomes, retries, cancellations, and pending state. Zero samples in a window must never read as 0 failure = healthy. Checkout still needs **deadline misses, client timeouts, queues, and transaction reconciliation**.

## 11. Read-Only Diagnostic Commands and Safety Limits

During response, **read-only** commands help confirm state, provided they run **in the exact target namespace/container/process**, follow access controls, and avoid undue load.

### 11.1. Kubernetes (Examples)

~~~bash
# Current CPU/memory usage via metrics server:
kubectl top pods -n production
kubectl top nodes

# Scheduling, OOMKilled, restarts, and container limits:
kubectl describe pod checkout-example -n production

# Inspect authorized controller configs and status:
kubectl get deployments -n production
~~~

**Limitations:** `kubectl top` gives usage snapshots, not historical p99, CPU throttling, GC, connection pools, or user impact. `describe` may expose sensitive env/metadata; share selectively. **Never run** mutating production commands like rollout restart/scale simply because one metric turned red.

### 11.2. Linux/Process (Examples)

~~~bash
# OS-level CPU, memory, IO wait, scheduler overview:
top
vmstat 1 5
free -h

# Process CPU/memory/thread count (nlwp = thread count):
ps -eo pid,comm,pcpu,pmem,nlwp,stat --sort=-pcpu | head

# TCP socket state summary in current namespace:
ss -s

# Process limits (replace PID after verifying exact process):
cat /proc/1234/limits
~~~

**Limitations:** These Linux examples depend on environment, permissions, and container namespaces. `vmstat 1 5` takes brief samples with minor overhead, though live load still matters. `free` distinguishes cache and “available”; never rely on “used” alone to claim memory pressure. `ss -s` is an aggregate snapshot and cannot prove connection leaks or NAT exhaustion alone.

### 11.3. JVM or Runtimes with Thread/GC Metrics

On JVM systems with proper authorization, **thread dumps** or GC logs distinguish `RUNNABLE`, `WAITING`, `BLOCKED`, lock contention, and connection-acquisition waits. Illustrative command:

~~~bash
# Syntax example where JDK tooling exists and PID is verified:
jcmd 1234 Thread.print
~~~

Dumps and profilers can incur **CPU/IO cost, pauses, or sensitive data exposure**. Follow approved runbooks/permissions and store outputs securely; in severe incidents, prioritize raw metrics, lightweight samples, and decision logs first. Never take huge heap dumps or full profiling when near OOM.

## 12. Quick Decision Table When All Four Signals Look Off

| Symptom Pattern | Primary Candidate to Check First | Next Verification Step |
|---|---|---|
| CPU quota near ceiling, rising runnable queue, heavy throttling, pool mostly `RUNNABLE`. | CPU-bound workload or CPU quota too low. | CPU profile, per-core, retry amplification, limits, downstream headroom. |
| Memory climbs to limit, OOMKilled/restarts, GC time rose prior to errors. | Memory pressure / leak / excessive working set. | Memory events, heap-after-GC, RSS/native, changes, traffic mix. |
| Low CPU, DB pool `active=max`, high pending, acquisition p95 rising. | Connection pool exhausted by slow DB/long transactions or leak. | Query/lock waits, hold time, server connection cap, thread states. |
| Low CPU, DB pool idle, executor `active=max`, rising queue, many threads `BLOCKED` on a mutex. | Lock contention or thread starvation. | Controlled thread dump, lock profiling, queue wait, affected scope. |
| Low CPU, low connections, “Too many open files” errors. | File descriptor exhaustion beyond DB sockets. | Open process FDs, limits, descriptor types, leak rate. |
| Node has free RAM, pod repeatedly OOMKilled at limit. | Container memory limit / burst usage. | Cgroup events, memory sizing, heap/native, leaks; ignore node free RAM. |
| High app CPU yet low goodput, HTTP attempts multiply logical ops. | Retry amplification or CPU-heavy error handling. | Attempts/operation, dependency timeouts, logging, circuit breaker/retry budget. |
| High event-loop lag, total CPU < 20%, low thread count. | Synchronous blocking on single core/event loop. | Event-loop delay, blocking stack, per-core CPU, request mix. |
| DB connections modest yet query latency/lock wait jumps. | Database bottlenecked in queries/locks/IO, **not pool cap**. | DB wait events, slow queries, transaction duration. |
| Adding replicas worsens DB latency and error rates. | App scaling amplified downstream pressure. | Total concurrency/pools, DB saturation, safe scale rollback. |

In every case, **never pick a mitigation solely from one table row**. Verify impact, scope, risk, and evidence across at least one independent layer.

### Triage Decision Tree for First Investigation Focus

~~~mermaid
flowchart TD
    A["Slow users / errors / dropping goodput"] --> B["Verify cohorts, timeouts, traces, and queues"]
    B --> C{"Pod/process OOM or rising GC/reclaim?"}
    C -->|"Yes"| M["Investigate memory pressure: heap, RSS, cgroup, native"]
    C -->|"No / unclear"| D{"CPU runnable wait or quota throttling rising?"}
    D -->|"Yes"| P["Investigate CPU: per-core, profile, retries, limits"]
    D -->|"No / unclear"| E{"Pool pending/acquire wait/connect failures rising?"}
    E -->|"Yes"| N["Investigate connections: DB query/lock, pool, FD, quota"]
    E -->|"No / unclear"| F{"Worker queue, rejected tasks, event-loop lag rising?"}
    F -->|"Yes"| T["Investigate threads/workers: states, locks, blocking"]
    F -->|"No / unclear"| U["Trace client → edge → dependency; verify telemetry"]
    M --> R["Measure impact and test each hypothesis"]
    P --> R
    N --> R
    T --> R
    U --> R
~~~

These branches are **not mutually exclusive**: a single incident can combine OOMs, pool exhaustion, and thread starvation. Use the tree as an **investigation starting order**, never as a substitute for traces and causal proof.

## 13. Incident Command Coordination During Resource Exhaustion

When impact meets incident criteria, structured command prevents two teams from tuning resource knobs in opposite directions:

| Role | Decisions / Deliverables |
|---|---|
| **Incident Commander (IC)** | Severity, scope, priority goals, update cadence, action authorization, state transitions, evidence-based recovery call. |
| **Technical Lead** | Hypothesis tree, bottleneck identification, rollback-backed mitigations, verification of technical signals. |
| **App/on-call owner** | Request flow, app CPU/heap/thread/connection pools, configs, telemetry. |
| **DB/Cache/Network SMEs** | Server capacity, queries/locks, networking, quotas, dependency risk reduction. |
| **Platform/SRE** | CPU/memory limits, autoscaling, node scheduling, routing, quotas, failover options. |
| **Data/business owner** | Transaction accuracy, reconciliation, impacted user/order counts, business deadlines. |
| **Communications Lead** | Accurate messaging on affected scope, workaround limits, update schedule, recovery notice. |
| **Scribe** | Timeline, sources, confidence levels, actors, decisions, actions, results, handoffs. |

Small teams may combine roles. However, **change authority over databases, transactions, and production environments** remains governed by policy; IC coordination does not skip controlled technical approvals.

### Minimum Information at Declaration Time

- Incident ID, timestamp, provisional severity, and **user scope**.
- IC and primary channel, Technical Lead, SMEs, Comms, and Scribe.
- Suspected exhausted resources **with confidence level and evidence**, never stated as confirmed RCA.
- Urgent impact-reduction action, owner, and risks.
- Internal/external update times and next verification step.

**Never wait to confirm a memory leak or deadlock before declaring** if checkouts are failing. Investigation and mitigation run in parallel behind safety guards.

### Example Coordination & Action Card

~~~yaml
incident_id: INC-PERF-204
severity: SEV2
state: RESPONDING
impact_summary: 'Region A checkout timing out, p99 rising; goodput dropping'
incident_commander: 'On-call IC'
technical_lead: 'Checkout TL'
resource_hypotheses:
  - type: db_connection_pool_starvation
    confidence: suspected
    evidence:
      - 'Pool active=40/40, pending rising, acquisition p95 elevated'
      - 'Traces show increased query duration'
  - type: cpu_exhaustion
    confidence: not_supported_yet
    evidence:
      - 'App CPU well below quota, no rise in throttling'
mitigation:
  proposed_action: rollback_slow_query_path
  owner: 'Checkout on-call'
  approver: 'IC and change approver per policy'
  risks:
    - 'In-flight transactions require reconciliation'
    - 'Rollback must be compatible with current data'
  fallback: 'Cap concurrency and pause non-essential batches'
  verify_after:
    - 'DB query/pool acquisition latency and pending drop'
    - 'Logical checkout goodput rises, client timeouts drop'
    - 'Queues, dead-letters, and data reconciliation meet thresholds'
next_review_at: '2026-12-01T10:22:00+07:00'
~~~

This schema is **illustrative only**, not a default configuration for Kubernetes, any connection pool, or an Incident Command tool. Update cards as fresh evidence arrives while preserving decision history; disproven hypotheses stay in the live timeline rather than being deleted.

## 14. Mitigations for CPU Exhaustion

Evaluate mitigations based on **CPU work origin and downstream headroom**:

| Mitigation | When Useful | Risks / Guards |
|---|---|---|
| **Cut CPU-heavy retries/logging** | CPU climbs from attempts/operation or log floods. | Preserve minimum diagnostic visibility, audits, and idempotency. |
| **Roll back CPU-regressing feature/config** | Supported by CPU profiles or higher per-request cost. | Compatibility, sessions, in-flight transactions, rollback path. |
| **Raise CPU limits/requests appropriately** | Cgroup throttling constrains work while nodes have headroom. | Other workloads' quotas/contention; scheduling and cost shifts. |
| **Scale app along true bottleneck** | App is CPU-bound and DB/vendor have headroom. | May amplify DB connections, caches, quorums, or quotas. |
| **Shed low-priority load** | Batches/analytics compete with checkout for CPU. | Batch backlog and other deadlines need clear owners. |
| **Skip/defer expensive compute** | Non-essential features have pre-built degraded modes. | Must not alter mandatory transaction outcomes. |

Verify **after every change**: p95/p99, CPU throttling/runnable queue, goodput, errors, queues, and peer cohorts. Dropping CPU **is insufficient** if customers still hit 429/503.

## 15. Mitigations for Memory Exhaustion

### 15.1. Controlled Short-Term Actions

- **Stop non-essential workloads/batches** allocating heavy memory, provided no data loss results.
- **Roll back changes causing abnormal allocation/retention** where evidence and compatibility guards support it.
- **Cap concurrency, queue size, payload size, or cache bounds** to halt working-set growth; keep rejection/deferral transparent.
- **Adjust memory limits/heaps or replicas** once node headroom and runtime behavior are verified; avoid pushing OOMs onto sibling workloads on the node.
- **Controlled rolling restart/replacement** when leaks render instances unservable, preserving replica count, traffic draining, idempotency, and crash-loop protection.
- **Shift traffic** off degraded instances when receiving regions and data safety allow.

### 15.2. Avoid Making Matters Worse

If new pods require large cache/heap warm-ups, restarting many pods at once triggers **cache stampedes** and temporary capacity loss. Raising memory limits past node allocatable triggers evictions or starves co-located pods. Where GC is the bottleneck, blindly enlarging the heap without tuning GC/allocation can worsen pause behavior.

### 15.3. Post-Action Verification

Confirm **OOMs/restarts stop climbing**, memory pressure and GC pauses fall to acceptable levels, pods stay stable, latency/goodput recover, and restarts caused zero lost or duplicate transactions. If a leak cannot be fixed immediately, enforce **containment, an owner, and a permanent fix plan**—scheduled restarts are a risky workaround.

## 16. Mitigations for Connection Pool, Socket, or FD Exhaustion

| Situation | Candidate Response | Safety Condition |
|---|---|---|
| Pool `active=max`, acquire waits grow due to slow queries. | Optimize/roll back queries, trim workload, cap in-flight DB calls. | Never raise total connections past DB limits; preserve consistency. |
| Transactions hold connections too long. | Enforce appropriate timeouts, resolve lock contention, kill approved non-essential jobs. | Never kill money/data-writing transactions without checking rollback semantics. |
| Pool suffers a connection leak. | Audit release paths, roll back code, safe rolling restart, fix leak. | Avoid wiping evidence or restarting all pods simultaneously. |
| DB `max_connections` / server quota hit. | Shed attempts, trim per-replica pools, prioritize load, expand server capacity if authorized. | Watch DB memory/CPU and per-connection lock overhead. |
| HTTP client opens too many fresh sockets. | Reuse/keep-alive, cap concurrency, fix timeouts/retries. | Avoid stale pooled connections triggering mass resets. |
| FD limit reached, unclosed files/pipes. | Identify FD types, fix leaks, raise limit temporarily if sizing confirmed. | Never raise limits unboundedly and exhaust host resources. |
| Egress/NAT quota or ephemeral ports exhausted. | Network SMEs check reuse, pools, NAT/quotas, reduce churn, safe reroutes. | Verify at exact namespace/node/cloud boundaries. |

**Raising the connection pool size is not a default fix for “pool exhaustion.”** When the database is slow, running more concurrent queries can cut goodput further. Always check **connection hold time, DB waits, locks/IO, transaction correctness**, and aggregate pool size across all replicas.

## 17. Mitigations for Thread/Worker Pool Exhaustion

### Diagnose Before Raising Thread Counts

1. How do **active/max threads, task queues, and rejections** look?
2. Are threads `RUNNABLE` needing CPU or `WAITING`/`BLOCKED` on DB/locks/I/O?
3. Is **event-loop delay** elevated due to synchronous work?
4. Does the workload enforce **deadlines, cancellations, and backpressure**?
5. If workers increase, **which downstream dependency gets more concurrency**?

### Responses by Bottleneck Type

| Bottleneck Type | Possible Action | What to Verify |
|---|---|---|
| **CPU-bound tasks** | Optimize hotspots, shed load, scale CPU/replicas with headroom. | No DB/vendor contention; latency and goodput improve. |
| **Blocked on DB pool** | Cut DB waits/hold times, cap in-flight, fix queries/locks. | Adding workers will not cure pool waits. |
| **Lock contention** | Roll back lock-scope changes, shrink critical sections, isolate workloads. | Changing synchronization live carries race/data risks. |
| **Executor queue swelling** | Admission/backpressure, task prioritization, pause batches, add valid capacity. | Dropped/rejected tasks must produce explicit outcomes. |
| **Blocked event loop** | Move heavy sync work off the loop or roll back stalling code. | Raising thread counts does little in primarily event-loop runtimes. |
| **Thread leaks** | Fix executor lifecycle, safe containment/rolling restarts. | Drain requests cleanly; account for stack memory. |
| **Confirmed deadlock** | Mitigate and recover safely per runbook; audit lock ordering post-incident. | Never kill processes mid-data-transaction without a recovery plan. |

**Raising max threads** consumes stack memory, increases context switching, and adds pressure to connection pools. Prove **worker count is the true bottleneck and downstream has capacity** first.

## 18. End-to-End Scenario: Checkout Slow Because Connections Are Held Too Long

**Instructional scenario:** Checkout runs on 5 pods, each with a **DB connection pool max of 40**, giving 200 total potential connections aligned with pre-designed DB limits. A query change slows transactions markedly. During peak load, requests queue for connections and pin worker threads. App CPU sits near 45% of quota and RSS stays steady, so assuming “need more CPU/RAM” fails to address the real wait.

Timestamps, ratios, and thresholds below are **not real system data** and establish no default SLOs.

### 18.1. Dashboard at Impact Time

| Group | Before Incident | Incident at 10:11 | Interpretation |
|---|---|---|---|
| **p99 checkout E2E** | ~400 ms | ~6,000 ms | Many customers wait far too long. |
| **Logical checkout goodput** | ~180/s | ~65/s | Business completion rate dropped. |
| **Client timeouts** | At baseline | Spiking sharply | Requests missing complete app responses. |
| **App CPU** | ~35% quota | ~45% quota | CPU is not globally saturated, though check throttling/per-core. |
| **Memory RSS** | ~65% limit | ~70% limit, stable | No evidence of OOM or leak in this window. |
| **DB pool active** | ~15/40 per pod | ~40/40 per pod | Pools hit their cap. |
| **Pool pending** | Near 0 | ~120 waiting requests system-wide | Severe acquire pressure. |
| **Pool acquisition p95** | ~10 ms | ~1,500 ms | Requests wait before queries even begin. |
| **DB query duration p95** | ~100 ms | ~1,200 ms | Connections held 12x longer. |
| **Worker threads** | Mostly available | Many workers `WAITING` on DB acquire/query | Thread starvation is a secondary symptom. |
| **DB waits/locks** | Low | Elevated on new query | Early mechanism evidence. |

A full pool with long wait queues proves a **connection bottleneck at acquisition**. It **does not prove `max=40` was too small**. When query duration jumped 12x, each connection stayed occupied far longer and per-connection throughput fell without any pool config change.

### 18.2. Response Timeline

| Time (UTC+07:00) | Observation / Assessment | Decision and Evidence |
|---|---|---|
| **10:00** | Deployed query-path change to checkout; unknown then that it would regress. | Recorded change marker, owner, rollout scope. |
| **10:03** | p99 and client deadline misses begin rising in one transaction segment. | **Estimated** impact start; verify via telemetry. |
| **10:05** | Success-rate/latency alerts fire; on-call acknowledges. | DETECTED; compare offered/completed/goodput and samples. |
| **10:07** | IC declares provisional SEV2 by impact; assigns checkout, DB, Comms, Scribe. | Incident ID, bridge, next update, owners set. |
| **10:11** | Pool `active=max`, pending/acquire latency high; CPU unsaturated, memory steady. | **Suspect pool starvation**; leak vs slow query still open. |
| **10:13** | Traces and DB wait events show new query holding connections long; workers wait on DB. | Higher confidence in mechanism; avoid locking onto a single factor prematurely. |
| **10:18** | IC approves rolling back query path, trimming non-essential batches, capping DB in-flight. | Mitigation with executor, risks, and rollback path. |
| **10:22** | Query duration and pool acquire latency fall; goodput improves, queues still clearing. | Mitigation working; **not yet fully recovered**. |
| **10:27** | Pending queue drops steadily, E2E checkout improves; checking unconfirmed transactions. | Continue mitigation and reconciliation. |
| **10:32** | All previously failing cohorts meet baseline thresholds; queues under control. | IC enters **MONITORING** with illustrative 15-min window. |
| **10:39** | No recurrence, DB pool pending low, synthetic checkouts pass. | Continue watching and verifying data. |
| **10:47** | 15 continuous minutes passed across p99/goodput/errors, DB pool, thread queue, reconciliation. | IC confirms **RESOLVED** within scope. |
| **10:52** | Communications Lead sends recovery update. | Notification time distinct from recovery time. |
| **11:00** | Coordination closes; hands off query review, pool sizing, and runbook updates. | CLOSED; post-incident actions continue. |

### 18.3. Why Not Immediately Increase Pools and Pods?

Suppose DB headroom is tight and the new query stalls on locks/IO. Scaling from 5 to 10 pods at 40 connections/pod raises potential demand to **400 connections**, exceeding original design limits and worsening DB lock contention or server connection quotas.

Meanwhile, **query rollback** cuts connection hold time; **concurrency caps** and pausing batches cut competing queries. Effectiveness is proven by falling **DB waits, pool pending/acquire latency, and blocked workers**, paired with **rising goodput and falling client timeouts**.

### 18.4. Recording Milestones Accurately

- **Estimated impact start:** 10:03.
- **Detected:** 10:05 → **2-minute** detection delay.
- **Declared:** 10:07 → **2 minutes** from detection to declaration.
- **Action started:** 10:18; **initial improvement:** 10:22.
- **Monitoring:** 10:32–10:47 → **15-minute** illustrative stability window.
- **Confirmed recovered:** 10:47 → 10:03 to 10:47 = **44 minutes** per scenario convention.
- **Customer notice:** 10:52; **Closed:** 11:00; neither **counts automatically as downtime**.

This measures **one incident**, not multi-incident average MTTD or MTTR. If postmortem traces reveal earlier impact onset, record an audited correction with actor, source, and time rather than silently editing the live log.

### 18.5. Critical Counter-Evidence

If post-rollback pool pending drops to zero yet **client timeouts stay high for one payment method**, a secondary incident or separate bottleneck may exist. Never close the whole incident just because one pool cleared; expand scope, assign an owner, and verify every cohort's business flow.

## 19. Recovery Guards: Resources Healthy Must Also Mean Users Healthy

Enter **MONITORING** once impact is controlled enough to verify, not to claim full restoration. **RESOLVED** requires user-centric and data-centric evidence.

| Scope | Monitoring Entry Criteria | Resolved Confirmation Criteria |
|---|---|---|
| **CPU** | Quotas/throttling/runnable queues no longer climb out of control; latency improves. | CPU/queues stay within bounds over window; no CPU bottleneck violating SLO. |
| **Memory** | No repeated OOMs, GC/reclaim drops, pods stable. | No abnormal restarts/pressure; verified under representative load with valid headroom. |
| **Connections** | Pending/acquire latency falls, connect errors stop rising; DB/vendors steady. | Affected cohorts acquire connections and finish work, not merely `active<max`. |
| **Workers** | Task queues/rejections drop, blocked/runnable match capacity. | No starvation, deadline misses, or unaddressed backlog. |
| **Users** | Goodput climbs, errors/timeouts drop, initial E2E checks pass. | Transactions succeed on time across all previously failing cohorts over full window. |
| **Data** | Pending tasks have owners, risks controlled. | Queues, DLQs, duplicate/missing checks, and reconciliation pass guards. |
| **Command** | Monitoring owner, checkpoint times, and return-to-RESPONDING trigger set. | IC and technical owners sign off on evidence; appropriate comms prepared. |

### Never Auto-Close on “Green Metrics”

- Low CPU from an **app crash loop** is not recovery.
- Falling memory because a **pod just OOM-restarted** does not prove a leak was fixed.
- `pool pending=0` when **no requests are arriving** does not prove backend health.
- Idle threads because the **gateway returns 503 to everything** do not mean requests succeeded.
- `queue depth=0` because items moved to **dead-letters or dropped** does not mean valid business completion.

If faults recur during Monitoring, the IC returns to responding and **resets the stability window** per policy. For low-traffic cohorts, use synthetics or a representative business cycle; never equate **missing samples** with health.

## 20. Communicating During Resource Exhaustion Incidents

Customer updates should describe **impacted actions and recovery progress**, never reducing messaging to “CPU 100%.”

### Initial Template

> **10:09 — Investigating.** Some users are experiencing slow or incomplete checkouts. Engineering is inspecting transaction processing systems and dependent services. Next update at 10:25.

### Mitigating Template

> **10:23 — Mitigating.** We adjusted part of the checkout processing path and observed improved response times. Some earlier transactions still require processing and reconciliation, so full recovery is not yet confirmed. Next update at 10:35.

### Monitoring Template

> **10:34 — Monitoring.** Checkout is completing more steadily while engineering verifies previously delayed transaction cohorts, queues, and data accuracy before confirming recovery.

### Resolved Template

> **10:52 — Resolved.** Checkout was verified recovered at 10:47. End-to-end transactions, backlog processing, and related data checks all met recovery criteria. We continue reviewing the cause to improve reliability.

**Never declare “fully resolved” simply because memory/CPU limits were bumped or a pod restarted.** Those are technical actions; public claims must rest on **verified user impact**.

## 21. Blameless Postmortems and Preventive Actions

Postmortems must explain **how a resource limit translated into customer harm**, why dashboards or guards failed to catch it earlier, and what mechanisms prevent recurrence.

### Analysis Questions

1. Was the real cap **CPU quota, RAM/cgroup, DB pool, server connections, FDs, executor queue, or locks**?
2. Was the trigger rising load, a deploy, query regression, connection leak, GC pressure, retries, or dependency outage?
3. Where did the **first wait point** appear in traces/metrics? Were other exhausted resources causes or effects?
4. Did telemetry report accurate **units, measurement points, tenants/regions, timestamps, and sample counts**?
5. Why didn't alerts surface **pool pending/acquire waits, OOM events, runnable queues, or rejected tasks** sooner?
6. When deciding to scale or roll back, what **did the team know vs lack**? Avoid hindsight bias.
7. Did mitigations cause secondary incidents, retry amplification, cross-region overload, or data risk?
8. Why did recovery guards succeed or fail to protect user journeys, queues, and data?
9. Which runbooks, approvals, pre-prod load tests, fault injections, and sizing models need updates?
10. How will changes be verified (**tests, game days, or SLOs**), by whom, and by when?

**Blamelessness** does not mean avoiding technical scrutiny. Explain what the system encouraged or allowed: e.g., pool sizing assumed 100 ms queries with no 1.2-second slow-query test; CPU-only alerts hid pool pending counts; runbooks defaulted to scaling replicas without checking DB headroom.

### Illustrative Action Items

| Finding | Concrete Action | Illustrative Owner | Acceptance Evidence |
|---|---|---|---|
| CPU throttling hid behind idle host metrics. | Add container CPU quota/usage/throttling alongside per-pod user SLIs. | SRE/observability | Quota-throttled pod game day alerts cleanly without host-CPU confusion. |
| OOM occurred with only `memory used` visible. | Add cgroup memory events, OOMKilled, restarts, GC/heap/native splits. | Platform/runtime owners | Safe memory-pressure test yields clear event alerts and timeline. |
| Pool pending omitted from alerts. | Instrument active/max/pending, acquisition latency, DB waits. | Backend/DB owners | Slow-DB injection clearly separates pool wait from query time. |
| Scaling replicas blew past DB connection budget. | Define global DB connection budget and autoscaling guards. | Platform + DB owners | Pod-scaling load test never breaches DB connection quota. |
| Blocked workers with low CPU misled on-call. | Runbook distinguishing `RUNNABLE`/`WAITING`/`BLOCKED` and lock/pool waits. | Application owner | Worker-starvation drill picks the right bottleneck immediately. |
| Raising memory limits temporarily masked leaks. | Add retention/allocation tests and queue/payload bounds. | Runtime owner | Long-load tests confirm steady heap-after-GC and RSS without unbounded climb. |
| Resolved when pool pending cleared while queue held backlog. | Recovery checklist requiring E2E, pending, DLQ, reconciliation, cohorts. | Service/data owners | Healthy-pool yet bad-data game day blocks Resolved state. |
| Status updates only mentioned “high CPU.” | Communication templates centered on user impact and confidence. | Communications owner | Drills validate initial, mitigating, monitoring, and resolved notices at proper milestones. |

Every action needs **a real owner, deadline, priority, tracking ticket, and acceptance test**. “Raised limit” or “wrote runbook” is incomplete without proving reduced user risk.

## 22. Resource Exhaustion Triage Runbook

~~~text
1. VERIFY IMPACT
   Logical success, p95/p99, timeouts, 5xx/429, queue/data, cohorts.

2. READ LOAD AND CAPACITY
   Offered, accepted, completed, goodput, retries, concurrency.

3. IDENTIFY THE LIMIT
   Host vs cgroup quota, memory limit, DB pool/server, FDs, threads.

4. FIND THE FIRST WAIT POINT
   CPU scheduler, GC/reclaim, pool acquisition, locks, executor queue.

5. SEPARATE CAUSE FROM EFFECT
   Traces, change markers, dependencies/queues, samples and timestamps.

6. ACTIVATE COORDINATION
   Severity, IC, Technical Lead, SMEs, Communications, Scribe.

7. PICK SAFE MITIGATION
   Hypothesis, scope, owner, approver, reversal, expected signals.

8. EXECUTE STEPWISE
   Avoid unbounded pool/thread/pod increases when downstream lacks headroom.

9. MEASURE RESULTS
   Goodput, tail latency, errors/timeouts, resource pressure, backlog.

10. MONITORING
    Sufficient window, watcher, recurrence branch, coverage.

11. RESOLVED / CLOSED
    E2E + data + IC decision; notice and follow-up handoff.

12. LEARN
    Blameless postmortem, guardrails, capacity/load/fault game days.
~~~

### Coordinator Checklist

- [ ] Measured **user impact** before naming any resource as the bottleneck?
- [ ] Defined **measurement boundaries**, host/quota CPU, RSS/heap/cgroup RAM, connection/FD types, and worker pools?
- [ ] Checked **run queues/throttling** rather than CPU utilization alone?
- [ ] Checked **GC, reclaim, OOM events, restarts**, distinguishing leaks from working set?
- [ ] Checked **pool active/max/pending/acquire latency** and DB query/lock hold time?
- [ ] Checked **FD limits and socket/connect failures** before raising connection caps?
- [ ] Separated `RUNNABLE` vs `WAITING`/`BLOCKED` threads, queue/rejected tasks, and event-loop lag?
- [ ] Compared **logical demand vs retry attempts** to avoid misreading load causes?
- [ ] Every change has **owner, approver, scope, rollback, and verification checkpoint**?
- [ ] When scaling, verified **downstream headroom, quotas, and data-consistency risks**?
- [ ] Did CPU/RAM/pool/worker gains coincide with **goodput, error, latency, and timeout** gains?
- [ ] Did queues, DLQs, pending transactions, and reconciliation pass guards?
- [ ] Does Monitoring specify **window, watcher, previously failing cohorts, and return-to-responding triggers**?
- [ ] Did IC confirm **Recovered/Resolved from evidence**, not merely silenced alerts?
- [ ] Do comms and postmortems record **owners, sources, decision history, and improvement verification tests**?

## 23. Game Day: Identifying the Right Exhaustion Type

A drill should simulate **four causes producing similar HTTP symptoms**, inside an approved environment without disrupting real customers.

| Drill Round | Safe Fault Injection | What On-Call Must Prove |
|---|---|---|
| **CPU** | Cap CPU on a canary; run controlled CPU-bound load. | Detect quota/throttling or single-core hotspot; ignore idle host CPU. |
| **Memory** | Bounded allocation/working-set spike in sandbox without node-wide OOM risk. | Distinguish heap, native, GC, and OOM events; apply safe containment. |
| **Connections** | Slow a test dependency query or lower test pool max. | Inspect pool pending and query duration; resist blindly raising pool max. |
| **Threads** | Simulate long blocking/lock waits or bounded executor queues. | Separate blocked vs CPU-bound; avoid useless thread inflation. |
| **Combined** | Slow query drives pending waits, blocked workers, retries, and logging CPU. | Trace causal chain, act on the true choke point, watch secondary effects. |

### Success Criteria

- **Accurate impact detection** from user outcomes, not resource gauges alone.
- **Evidence-backed hypotheses**, stating clearly what remains unconfirmed.
- **Proper declaration and delegation** across severity, IC, technical owners, Comms, and Scribe.
- **Zero downstream damage** from unbounded scale/pool/thread bumps.
- **Rollbacks, verification metrics, and data safeguards** attached to every mitigation.
- **No premature recovery calls** while queues, timeouts, or cohorts remain broken.
- **Verifiable action items** post-drill updating runbooks and dashboards.

Never run large heap dumps, CPU stressors, thousands of sockets, or deadlock injections on live production without explicit approvals and safety plans.

## 24. Common Mistakes

| Mistake | Why Dangerous | Replace With |
|---|---|---|
| High CPU = root cause. | Retries/GC/logging may be downstream failure symptoms. | CPU profiles, timestamps, logical demand, dependencies. |
| Low CPU = cannot be CPU-bound. | Quota throttling or one pinned event loop/core. | Per-core, quotas, runnable queues, event-loop delay. |
| High memory used = leak. | Caches and working sets can be completely valid. | RSS/heap-after-GC, cgroup events, workload-correlated trends. |
| No OOM = no memory issue. | Reclaim/GC pauses can drive massive p99 spikes. | GC pauses, allocation rate, swap/reclaim, user SLIs. |
| Raising heap/RAM endlessly. | Fails to cure leaks and pressures nodes. | Verify limits, contain safely, fix retention logic. |
| Pool full → raise max immediately. | Slow queries/locks can overload DB even worse. | Pending/acquire waits, connection hold times, DB headroom. |
| Lots of `TIME_WAIT` = port exhaustion. | `TIME_WAIT` is normal TCP state, not exhaustion proof. | Socket errors, FD/port quotas, connection churn sources. |
| Raising threads clears queues faster. | Blocked DB/locks won't release faster; adds memory/context switches. | Thread states, dependency waits, backpressure. |
| Alerts cleared = recovered. | App may be crashing or gateway blocking all requests. | Synthetic E2E, logical success, sample coverage, data checks. |
| Empty queue = all work completed. | Drops/dead-letters can zero depth. | Reconciliation, DLQs, outcomes, oldest age. |
| One pod healthy = whole service healthy. | Other pods/regions/tenants may still fail. | Per-cohort recovery and full boundary coverage. |
| Restarting all pods at once. | Cold starts, cache stampedes, lost capacity and in-flight work. | Rolling containment with rollback and data guards. |
| Taking dumps/profilers at all costs. | Can trigger pauses, load spikes, or data leaks. | Lightweight tools first; strict policy for deep captures. |
| Blaming on-call for “not adding resources.” | Masks downstream limits and design flaws. | Postmortem on headroom, guards, observability, contextual decisions. |

## 25. Self-Check Exercises and Answers

### Exercise 1 — Node CPU Free Yet Container Slow

A 32-core node sits at 40% total host CPU. A checkout pod limited to 0.5 cores shows frequent throttled periods and growing runnable queues while p99 degrades. Can CPU saturation be ruled out?

**Answer:** **No.** The pod can suffer **CPU quota throttling** despite spare host CPU. Check core/quota usage, throttling, per-core hotspots, and user latency; raise quotas or scale only after checking scheduling and downstream headroom.

### Exercise 2 — Low CPU, Full Connection Pool

App CPU is 35%, DB pool `active=40/40`, `pending=180`, acquisition p95 = 2 s, and DB query duration rose from 50 to 900 ms. Which wait point must be addressed first?

**Answer:** **DB connection acquisition and hold duration.** Inspect queries/locks, transaction duration, DB capacity, and retries. Do not blindly bump CPU or pool max; slow queries are saturating the pool.

### Exercise 3 — Is 85% Memory Usage a Leak?

A cache-heavy service holds RAM at 85% of limit for days with zero OOMs, normal GC, and healthy latency/goodput meeting SLO. Can we conclude a memory leak?

**Answer:** **Insufficient evidence.** High memory may be valid working set/caching. Inspect RSS, heap-after-GC, post-traffic trends, cgroup events, and memory pressure; do not declare an incident on utilization alone without impact or notable risk.

### Exercise 4 — Heap Healthy Yet Pod OOMKilled

JVM heap sits near 50% of `-Xmx`, yet the container repeatedly hits `OOMKilled`. What should be inspected?

**Answer:** **RSS and off-heap memory** including direct/native buffers, thread stacks, mmap, cgroup memory limits/events, native leaks, or burst allocations. Heap used never accounts for total process/container memory.

### Exercise 5 — Threads Exhausted at Low CPU

A 32/32 active thread pool shows growing pending tasks; thread dumps show 27 threads `WAITING` to acquire DB connections while CPU sits at 30%. Is bumping max threads to 128 right?

**Answer:** **Not a safe first step.** Waiting on DB connections is the bottleneck; more threads add more waiters, memory, and DB pressure. Inspect pool pending, query/hold times, and cap in-flight work.

### Exercise 6 — 32/32 Active Threads with High CPU

Executor sits at 32/32 active, queues grow, many threads are `RUNNABLE`, CPU hits quota ceiling, and profiling shows synchronous payload compression. How does investigation differ from Exercise 5?

**Answer:** Evidence points to **CPU-bound work**. Examine compression necessity/cost, rollout changes, CPU limits/throttling, scaling where headroom exists, or shedding load. There is no evidence here of DB pool exhaustion.

### Exercise 7 — FD Exhaustion vs DB Pool

The app logs “Too many open files,” DB pool shows only 5/40 active, and open process FDs approach the soft limit. Which exhaustion type is this?

**Answer:** **File descriptor exhaustion**, potentially unrelated to the DB pool. Inspect FD breakdown (sockets/files/pipes), growth rate, limits, and resource lifetimes. Raising DB pool max will not fix this.

### Exercise 8 — Does High `TIME_WAIT` Prove Port Exhaustion?

A node shows thousands of TCP sockets in `TIME_WAIT`, yet zero connect errors, plenty of spare FDs, and normal app behavior. Can we claim ephemeral ports are exhausted?

**Answer:** **No.** `TIME_WAIT` is normal TCP lifecycle state. Require connect-error evidence, port-range/quota checks, NAT table/FD utilization, and namespace scoping before diagnosing port exhaustion.

### Exercise 9 — Estimating Worker Concurrency Capacity

A synchronous executor has 20 workers; each request holds a worker for 0.5 seconds on average, assuming steady operation and no other bottlenecks. Estimate theoretical capacity in this simple model.

**Answer:** \(20 / 0.5 = 40\) requests/s. This is an **assumption-bound estimate**; async execution, latency distributions, contention, and queues can shift real capacity.

### Exercise 10 — Scaling App and Total DB Connections

An app runs 5 pods × max 40 DB connections/pod. Scaling to 10 pods while keeping max 40 raises maximum potential demand to what? Why does this matter?

**Answer:** From **200 to 400 connections** maximum. That can breach server quotas or worsen lock/IO contention; check the DB budget and query behavior before scaling.

### Exercise 11 — Pod Restart Makes Memory Look Clean

Post-OOMKilled, the replacement pod shows low memory and low CPU, yet synthetic checkouts fail. Can we report Resolved?

**Answer:** **No.** Memory looks low simply because the new process has not loaded work yet—not proof of user recovery. Verify real readiness, restarts, E2E checks, timeouts/goodput, and data.

### Exercise 12 — Pool Pending Drops to Zero

After the gateway enables strict rate limiting, `pool pending=0`, yet 35% of valid checkouts get 429s. Has the incident recovered?

**Answer:** **Not yet.** The backend is shielded while users still face heavy rejections. Treat as **partial mitigation**, track rejections/goodput, and keep restoring capacity or safe serving paths.

### Exercise 13 — Distinguishing Leaks from Load-Driven Working Set

Heap grows as in-flight load climbs from 100 to 1,000, then falls back after queues drain and GC runs. Can this definitely be called a leak?

**Answer:** **No.** That reflects concurrency-driven working set. Leaks require proof of retained objects or memory failing to release proportionally after load subsides, inspecting heap/native and GC over time.

### Exercise 14 — Identifying Timestamps

Impact starts 10:03, detected 10:05, declared 10:07, rollback 10:18, entered Monitoring 10:32, recovered 10:47, notified 10:52, Closed 11:00. Find detection delay and impact-to-recovered duration.

**Answer:** Detection delay **2 minutes**; 10:03–10:47 is **44 minutes**. Rollback, notification, and Closed timestamps must stay separate and not inflate downtime.

### Exercise 15 — Four Alerts Firing in One Incident

During checkout degradation, retry CPU climbs, allocation climbs, DB pool pending spikes, and workers block. Should we open four separate incidents because four alerts fired?

**Answer:** **Not by default.** When part of one impact wave requiring unified coordination, manage one incident with dedicated workstreams/owners and trace the causal chain. Only split if evidence proves independent impact or a secondary incident needing separate scope/recovery.

## 26. Conclusion

**Identifying resource exhaustion means finding the constraint blocking useful work from finishing, not hunting for whichever chart shows the highest percentage.** CPU can be quota-throttled; memory can trigger GC/reclaim stalls or OOMs; connection pools can saturate because slow queries hold connections too long; worker threads can stall waiting on DBs or locks even while CPU stays low. Every diagnosis requires **saturation signals, queueing, errors, and proof of user impact**.

During response, trace **client → gateway → application → pool/worker → dependency → business outcome**, log timestamped hypotheses and decisions, and execute changes with named owners, reversal paths, and verification criteria. Never bump CPU, RAM, pool sizes, or thread counts blindly without checking **downstream headroom, retries, data integrity, and affected user cohorts**.

The Incident Commander confirms recovery only once **latency, goodput, errors, resource pressure, queues, and business outcomes** meet scope-verified criteria; then use blameless postmortems, runbooks, capacity planning, and game days to lower exhaustion risk before the next surge arrives.
