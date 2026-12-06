# Identifying Thread Pool Exhaustion, Deadlocks, and Hung Tasks

An API may still be running—reporting no crashes, no OOMs, and plenty of CPU headroom—yet users begin experiencing mass timeouts. Dashboards show the **thread pool has exhausted all workers**, queues are growing rapidly, and some requests hold connections for tens of seconds. In another incident, just two threads hold locks that each other needs, causing a **deadlock**. In a third scenario, workers wait on a database or external service call with no deadline, looking "hung" even though there is no lock cycle at all.

All three situations cut throughput and spike latency, yet **they do not share the same mechanism and cannot be fixed the same way**. Adding more threads may temporarily shrink a queue when raw capacity is genuinely short, but it will not resolve a deadlock and can even pile extra load onto a congested database. Restarting a worker can free resources, but it also risks re-executing work with side effects or wiping diagnostic clues.

This lesson belongs to the **Application Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management skills from detection, impact classification, and Incident Command organization through investigation, mitigation, and recovery verification, alongside emergency communication, blameless postmortems, runbook improvement, and drills. This lesson focuses on **identifying thread pool exhaustion, deadlocks, and hung tasks** using examples from JVM, .NET, Go, Python, Node.js, and container environments. Commands, limits, and timings are educational examples; production execution must follow access permissions, change policies, data protection rules, and actual runbooks.

> **Response Principle:** Before adding workers or restarting, determine **what workers are doing, why they are not progressing, whether queues keep growing, who holds which resources, and what the user impact is**. A thread in `WAITING` state does not prove a deadlock; low CPU does not prove a service is healthy.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **pool saturation**, **thread starvation**, **lock contention**, **deadlock**, **livelock**, **hung/stuck tasks**, and upstream/downstream queue buildup.
2. Explain the relationship between **worker count, active threads, queue depth, queue wait, task duration, throughput, arrival rate, and rejections**.
3. Identify tasks waiting on locks, I/O, connection pools, external APIs, futures, condition variables, or event loops, avoiding conclusions from a single thread state.
4. Gather metrics, stack/thread dumps, traces, logs, and dependency telemetry minimally invasively, comparing multiple snapshots to verify progress.
5. Use diagnostic sources suited to JVM, .NET, Go, Python, and Node.js while understanding each tool's limits and risks.
6. Select mitigations with **scope, approver, Operator, guardrails, data correctness, and stop conditions**, verifying both technical and business recovery.
7. Design prevention with bounded queues, timeouts/deadlines, cancellation, bulkheads, backpressure, lock ordering, metrics, and game days.
8. Write timelines, decision logs, and blameless postmortems for an application incident where the service does not crash yet fails to serve.

## 1. Four Different Pictures Behind the Word "Hung"

| Phenomenon | Primary Mechanism | Indicative Signals | What Cannot Be Inferred Immediately |
| --- | --- | --- | --- |
| **Thread pool saturation** | All workers are busy; new tasks wait in queue or get rejected. | Active workers near maximum; queue wait/depth and rejections climb. | Whether workers are busy on CPU, I/O, locks, or GC. |
| **Thread starvation** | Tasks need a worker but are never scheduled/served in time, often because workers themselves await tasks on the same pool. | Queue stalls while workers wait on Futures/results; timeouts despite low CPU. | Not necessarily a mutex deadlock. |
| **Lock contention** | Multiple threads compete for the same lock or synchronizer; they still progress sequentially. | Lock wait rises, throughput drops, one thread holds lock for long intervals. | Contention is not automatically a deadlock. |
| **Deadlock** | A dependency cycle prevents involved tasks from advancing under current mechanisms. | Two or more threads wait on locks/resources held by one another; state repeats across snapshots. | Not every `WAITING` thread is deadlocked. |
| **Livelock** | Tasks remain active/changing state without completing useful work. | Continuous retries/spins or yielding; CPU/attempts rise while completions stay flat. | High CPU alone does not prove livelock. |
| **Hung/stuck task** | A task fails to finish within expected time due to missing I/O timeouts, external dependencies, locks, or bugs. | Long in-flight duration, trace stops on one span, zero completions. | Could be legitimate long work if SLO/deadline is missing. |
| **Downstream bottleneck** | DB/API/queue slows or exhausts connections; app holds workers waiting. | Worker stacks in client libraries, connection-pool waits, rising downstream latency. | Adding threads may not increase throughput. |
| **Event-loop blockage** | An event loop is occupied by heavy synchronous work or long callbacks. | Event-loop delay rises; many requests stall together without many OS threads. | Not traditional thread pool starvation. |

**Name the problem by its cause and mechanism, not its final symptom.** A deadlock can fill a pool. A hung external API can exhaust a pool. An overloaded pool can trigger mass timeouts with zero deadlocks.

### Commonly Misread Thread States

- **`RUNNABLE` on the JVM** does not necessarily mean consuming CPU; it can involve native I/O or waiting for OS CPU scheduling.
- **`WAITING`** is often the normal idle state of pool workers, threads awaiting conditions, or internal timers.
- **`TIMED_WAITING`** may be a valid sleep/backoff or a bounded wait.
- **`BLOCKED` in Java** usually relates to monitor contention; proving deadlock requires a **hold-and-wait cycle**, not just counting `BLOCKED` threads.
- High thread counts do not mean a thread pool "needs more threads"; the pool may already have over-spawned threads and increased context switching.
- Low CPU can occur because all workers are blocked on I/O or locks; high CPU can occur from spinning, busy retries, GC, business code, or scheduling overhead.

## 2. How Does a Thread Pool Work?

A **thread pool/executor** manages a set of workers pulling tasks from work sources or queues. Depending on the runtime, it may be fixed, elastic, work-stealing, an event loop, or an async scheduler. Specific implementations vary, but reasoning follows four stages:

1. **Submission:** a request/task/job is submitted to the executor.
2. **Queueing:** if no worker is free, the task queues or is rejected per policy.
3. **Execution:** a worker runs CPU work, performs I/O, awaits a future/lock, or calls a dependency.
4. **Completion/timeout/cancel:** resources are released; results or exceptions must be recorded accurately.

### Minimum Signals to Measure

| Metric | Question Answered |
| --- | --- |
| **Pool size / current workers** | How many workers exist at measurement time? |
| **Active/busy workers** | How many workers are currently executing tasks? |
| **Configured max/core workers** | How far can the pool grow per policy? |
| **Queue depth/capacity** | How many tasks are waiting, and is the queue bounded? |
| **Queue wait p50/p95/p99** | How long do tasks wait before a worker picks them up? |
| **Execution duration p95/p99/max** | Once picked up, how long do tasks run or wait on I/O/locks? |
| **Submitted/completed/rejected rates** | Are arrivals, completions, and rejections balanced? |
| **In-flight requests/jobs** | Total unfinished work, including requests whose clients already timed out? |
| **Cancellation/timeout rates** | Are tasks being cancelled and actually stopping? |
| **Lock wait / connection-pool wait** | Which resource are workers waiting on? |

### Relationship Between Arrival Rate and Processing Rate

In a long-term steady state, if the **task arrival rate** exceeds the **completion rate**, the queue tends to grow. When per-task duration lengthens due to a slow DB, effective serving capacity drops even though worker count stays unchanged.

Do not apply one rigid capacity formula to every system: reality also depends on duration distributions, concurrency limits, CPU quotas, backpressure, and retries. A brief queue spike during a burst can be normal, whereas **steadily climbing queue wait and oldest-task age** is a key investigation signal.

### Saturation Identification Example

Suppose an executor has 32 workers and a max queue of 200. Normally tasks take 80 ms; after a dependency incident, tasks hold workers for ~8 seconds. If requests keep arriving at the old rate, active workers hit 32/32, the queue fills, and rejections start. **Adding workers** may merely pour more calls into the struggling dependency. Measure downstream latency, connection limits, and why workers are held before expanding the pool.

## 3. Deadlock, Lock Contention, and Starvation: Distinguishing Examples

### 3.1. Lock Contention: Waiting While Making Progress

Two tasks need to write to a shared map. Task A holds the lock for ~50 ms; Task B waits and acquires the lock when A releases it. Under heavy load, wait times grow, yet **completions continue**—this is not a deadlock. Long-term fixes include shrinking critical sections, sharding resources, or using concurrent data structures.

### 3.2. Deadlock: An Unbreakable Dependency Cycle

Task A holds lock X and waits for lock Y; Task B holds Y and waits for X. Neither can finish to release its lock.

~~~mermaid
flowchart LR
    A["Thread A holds lock X"] -->|"Waits for lock Y"| B["Lock Y held by B"]
    B -->|"B will not release while waiting for X"| C["Thread B holds lock Y"]
    C -->|"Waits for lock X"| D["Lock X held by A"]
    D -->|"A will not release while waiting for Y"| A
~~~

This is a classic monitor/mutex deadlock. In practice, cycles also occur across semaphores, futures, message acknowledgements, or resource ordering.

### 3.3. Starvation from Tasks Waiting on Their Own Pool

An executor has **one worker**. Task A takes that worker, submits Task B into the **same executor**, and blocks waiting for B's result. Task B sits in the queue with no free worker to run it, because A will only release the worker once B completes.

~~~text
Executor capacity = 1 worker, queue accepts additional tasks
Worker-1 runs Task A
Task A -> submits Task B to the same executor
Task B -> queued, not running
Task A -> blocking wait for Task B result
Worker-1 remains held by A
=> Task B has no worker; A cannot finish
~~~

This is an **execution-scheduling dependency cycle**—often called thread-starvation deadlock—distinct from waiting on two mutexes. Increasing pool size should not be the default fix: restructure the dependency, avoid blocking joins on bounded executors, or use proper async composition.

### 3.4. Hung I/O: Waiting on an Unresponsive Peer

A worker calls a payment service without a read timeout; the TCP connection stays open, yet the endpoint stops replying. The worker holds the task indefinitely and the pool drains. **No lock cycle exists**; inspect network/dependency telemetry, timeouts, deadlines, and cancellation. When calling APIs with side effects, retrying after timeouts requires idempotency.

### 3.5. Livelock: "Busy Without Progress"

Two workers repeatedly retry when finding a lock unavailable and simultaneously yield to each other, or a system endlessly picks up and requeues the same failing task. CPU/attempts climb while business completions stay flat. Unlike a static deadlock, livelock exhibits constant activity without finishing useful work. Measure **useful completions** rather than CPU alone.

## 4. Symptom Tree: App Is Alive Yet Cannot Serve

~~~mermaid
flowchart TD
    A["API timeouts, queue lag, p99 rising; process still Running"] --> B["Assess user impact, SEV, Ready capacity"]
    B --> C{"Is a pool at its limit?"}
    C -- "Yes" --> D["Active/max, queue wait, rejections, task age"]
    C -- "Unclear" --> E["Traces, event loop, request duration, dependency metrics"]
    D --> F{"What are workers doing?"}
    F -- "Waiting on lock/future" --> G["Thread/goroutine/task stacks and wait-for graph"]
    F -- "Waiting on I/O" --> H["DB, HTTP, connection pool, timeouts/deadlines"]
    F -- "CPU/busy retry" --> I["Hot stacks, GC, spin/livelock, throttling"]
    G --> J{"Is there a dependency cycle?"}
    J -- "Yes" --> K["Deadlock or dependency cycle: verify"]
    J -- "No" --> L["Contention/starvation/long wait: investigate"]
    E --> L
    H --> L
    I --> L
    K --> M["TL proposes option, risks, approval"]
    L --> M
    M --> N["Operator executes with guardrails"]
    N --> O["Measure queue drain, throughput, tail latency, business correctness"]
~~~

**Do not look only at JVM thread count or CPU.** Identify the exact pool serving HTTP requests, background workers, async callbacks, schedulers, or connection acquisition. Queue buildup in pool A can be caused by pool B or an external dependency.

## 5. Assessing Impact and Declaring Incidents Around User Goals

A thread pool hitting its cap does not automatically dictate SEV. The IC must check **which service flows are affected**, how many users are impacted, version/region scope, backlogs, and data risks.

### Initial Checkpoint Questions

- Are requests timing out, being rejected, or still returning results very slowly?
- How have success rate, p95/p99, RPS, and active connections changed?
- Which pool is exhausted: HTTP request executor, scheduler, DB connection pool, worker queue, async runtime, or library-internal pool?
- Is queue growth isolated to one pod, one version, one node, or fleet-wide?
- Are old requests/jobs still running **after clients already timed out**?
- Are queue messages pulled but unacked, transactions open, non-idempotent tasks running, or locks held long?
- Did dependencies such as DB, cache, or identity provider show rising latency/connection waits at the same timestamp?
- Were there recent releases, config/limit/timeout/retry/pool-size changes, traffic spikes, or GC/resource pressure?

### Illustrative Impact Matrix

| Observation | Possible Consequence | Initial Response |
| --- | --- | --- |
| Pool hits max for a few seconds, queue quickly drains to 0, SLO healthy. | Legitimate burst; not necessarily an incident. | Check headroom and early-warning alerts. |
| Pool 100% active, queue wait rising, p99 degraded, completions dropping. | Starvation/saturation or slow downstream. | Split stack/trace/dependency tracks; assess impact. |
| Low CPU, most workers waiting on the same timeout-less HTTP client. | Hung I/O exhausting workers. | Verify dependency and deadlines; shrink blast radius. |
| Two threads hold locks in a cycle; critical flow has zero completions. | Deadlock can freeze an essential flow. | Capture stacks/wait-for graph, protect data, authorized recovery plan. |
| Worker queue backlog growing; jobs timing out/retrying. | Risk of duplicate processing and missed business SLAs. | Engage Data/Business Owner and assess idempotency. |
| Multiple services slow together; CPU throttling rising. | Infrastructure pressure causing broad queueing. | Platform inspects node/cgroup/CPU and shared dependencies. |

**Assign SEV per organizational policy**, not mechanically from active-worker percentages.

## 6. Organizing Incident Command When the App Has Not Crashed

An application showing Running/Ready easily creates a false sense of "no outage." The IC must keep focus on **request/transaction completion** rather than process liveness alone.

| Role | Primary Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Confirm SEV, user impact, objectives, role assignments, checkpoints, escalations, and Comms cadence. |
| **Technical Lead (TL)** | Synthesize evidence from thread stacks, traces, executor/dependency metrics; compare options, risks, and guardrails. |
| **Application/Runtime Lead** | Pool metrics, thread dumps, locks, futures, schedulers, release diffs, cancellation semantics. |
| **Platform/SRE Lead** | CPU throttling, pod/node health, cgroups, resource limits, autoscalers, readiness, traffic distribution. |
| **DB/Dependency Lead** | Query/connection latency, pool waits, DB locks, HTTP client/downstream health, timeouts/retries. |
| **Operator** | Preflight targets, obtain approval and execute changes, record audit trail and change status. |
| **Data/Business Owner** | Inspect tasks with side effects, idempotency, backlogs, transaction states, and business recovery. |
| **Communications Lead** | Communicate verified impact, status, and authorized update schedule. |
| **Scribe/Timekeeper** | Timeline, evidence, decision log, owners, blockers, change status, and checkpoints. |

If a runtime specialist is missing, page the roster backup; never let the IC declare a deadlock from one log line. Separate **coordination, technical assessment, approval, execution, data-risk acceptance, and external communication** according to actual policy.

### Sample Coordination Objective

> "Checkout timeouts are climbing in region A. Priority is cutting user wait times and protecting transactions from duplicate processing. App Lead checks pool/stacks; Platform compares CPU; Payments inspects message states; technical checkpoint at 14:20 ICT. No production changes approved yet."

## 7. Ordered Evidence Collection

**A thread dump is a snapshot**, not a root-cause verdict. One snapshot can catch workers during normal transient waits. Combine **multiple timestamps**, time-series telemetry, and request context.

### Suggested Sequence

1. **Impact:** errors/timeouts, p99, RPS, accepted/rejected rates, queue lag, and user impact.
2. **Pool snapshot:** active/max, queue length/capacity, queue wait, oldest task age, completed/rejected rates.
3. **Runtime/thread snapshots:** worker counts, states, stacks, locks held/waiting, thread ID/task correlation if available.
4. **Tracing and logs:** which span stretches? Waiting on DB, HTTP, mutex, future, or scheduler?
5. **Dependencies:** DB locks/waits, connection-pool checkout, HTTP client latency, DNS/TLS, queue/ack.
6. **Infrastructure:** CPU utilization/throttling, GC pauses, memory pressure, node/zone, and network.
7. **Changes:** releases, flags, pool settings, timeouts/retries, task queues, traffic patterns, migrations.
8. **Hypotheses + counter-evidence:** every hypothesis needs sources, owners, tests, and checkpoints.

### Volatile Data That Easily Vanishes

- Stuck worker stacks disappear on restart.
- Queued task ages and in-flight metadata vanish if queues are replaced.
- Logs/traces can be dropped by sampling/retention, especially during error storms.
- Locks/threads shift rapidly; late snapshots reflect secondary symptoms instead of the initial trigger.
- Thread/core dumps may contain credentials, payloads, SQL, customer info, and payment states; store only in access-controlled systems.

**Do not spam dumps continuously** on an overloaded process. Define the question, overhead budget, owner, and sensible sampling interval.

## 8. Reading Thread Dumps and Wait-For Graphs

A thread dump typically reveals **thread names, states, stack frames, locks/monitors held, and objects awaited** (depending on tool and runtime). Tie every finding to a specific pool, request, and timestamp.

### Reading Procedure

1. Filter to threads belonging to the **exhausted pool**, rather than counting all system threads.
2. Group identical stacks: HTTP client reads, DB connection acquisition, lock monitors, `Future.get`/join, `queue.take`, GC/safepoints, app CPU functions.
3. Identify the **owner of any lock** many threads await; what is the lock holder doing?
4. If deadlock is suspected, draw a **wait-for graph**: A awaits a resource held by B, B awaits a resource held by C—does it cycle back to A?
5. Capture another snapshot later and compare stacks/tasks and completions to confirm whether progress occurs.
6. Correlate with traces, logs, and dependency metrics; a stack in socket read does not by itself prove a network fault.
7. Record **evidence-backed** hypotheses and next checks; never conclude from a single `WAITING` line.

### Simulated Example of Two Threads Deadlocked on Locks

~~~text
Thread "order-worker-7" state=BLOCKED:
  waiting to lock: monitor L-Inventory  (owned by payment-worker-3)
  currently holding: monitor L-Order

Thread "payment-worker-3" state=BLOCKED:
  waiting to lock: monitor L-Order      (owned by order-worker-7)
  currently holding: monitor L-Inventory

Wait-for:
  order-worker-7 -> L-Inventory -> payment-worker-3
  payment-worker-3 -> L-Order -> order-worker-7

Interpretation: lock-wait cycle detected; correlate dump timestamps,
                source code, and lock management before acting.
~~~

### Example INSUFFICIENT to Prove Deadlock

~~~text
All 32 workers waiting on HTTP read from gateway.payment.example
active workers=32/32, queue wait p99=18s
HTTP client read timeout: not explicitly configured
gateway latency p99=30s

Initial assessment: pool held by slow downstream I/O.
No lock wait-for cycle; engage trace, network, and dependency owners.
~~~

Calling the second example a "deadlock" can send the team hunting application locks while the real issue is an **external call lacking a deadline**.

## 9. JVM: `jcmd`, `jstack`, and Executor Metrics

On the JVM, thread dumps and executor instrumentation are valuable, yet JVM attach tools, signals, or heap dumps introduce overhead and data risks; never run them outside authorization.

### Authorized Observation Command Examples

~~~bash
# Examples for supported JDKs with verified PID and host/container.
jcmd <pid> VM.version
jcmd <pid> Thread.print -l
# Depending on JDK and environment, this may also be used:
jstack -l <pid>
~~~

Not every minimal image ships JDK tools; JVM versions and attach permissions vary. **`Thread.print -l`** adds lock ownership details where supported, though built-in deadlock detectors do not catch every case (such as futures, database locks, or custom synchronizers).

### Capturing Dumps Inside Containers

Use the organization's standardized debug workflow. Running **`kubectl exec`** into a pod is not a purely passive read-only API call; it starts an execution session that impacts process permissions and overhead. Run only with authorization after verifying cluster/namespace/pod and overhead. Never paste thread dumps containing request data into public channels.

### Key `ExecutorMetrics`

- For Java `ThreadPoolExecutor`, monitor `activeCount`, `poolSize`, `maximumPoolSize`, `queue.size`, `completedTaskCount`, `taskCount`, and rejected tasks via instrumentation.
- Method counters can be approximate snapshots under concurrent execution, not strictly atomic across fields.
- Pools for HTTP server, HTTP client, async executors, schedulers, and `ForkJoinPool` are **distinct**; inspect the exact pool holding tasks.
- Virtual threads behave differently from platform threads: **having many virtual threads does not give OS threads infinite capacity**, and pinning/blocking depends on JDK version and operation type. Rely on telemetry for the actual runtime.
- Read `WAITING`/`TIMED_WAITING` states alongside stack frames and scheduling sources rather than labeling all of them "stuck."

### Suspected Starvation Pattern in JVM

~~~text
HTTP request worker -> submits async work to executor X
HTTP request worker -> blocks on Future.get() awaiting result
Executor X is already occupied by tasks also awaiting results in X
Queue X grows; completions approach 0
Low CPU, stable thread count, no OOM
~~~

The structural fix is avoiding blocking joins onto an under-provisioned executor or designing safe async/task dependencies. **Simply raising `maximumPoolSize`** may mask the bug at low load while failing again under heavier concurrency.

## 10. Go: Goroutines, Channels, Mutexes, and the Scheduler

Go uses **goroutines**, without a strict 1:1 mapping to OS threads. A blocked goroutine does not automatically mean the thread pool is exhausted; the Go scheduler runs other goroutines unless there is a resource or logic bottleneck.

### Useful Telemetry Sources

- Goroutine count over time, plus runnable/blocked counts if instrumented.
- Goroutine stacks/profiles from access-controlled profiling; **mutex** and **block profiles** when properly enabled.
- Scheduler/CPU metrics, `GOMAXPROCS`, cgroup CPU throttling, and GC pauses.
- In-flight jobs, queue depths, channel send/receive waits, context cancellations.
- Downstream latency, connection pools, and request/worker throughput.

### Common Scenarios

**Goroutine leak:** each request spawns a goroutine waiting on a channel with no remaining producer, or fails to cancel context on client timeout. Goroutine count and RSS climb while in-flight tasks never finish.

**Mutex/RWMutex contention:** many goroutines wait on the same lock while one holds it too long; not necessarily a deadlock if completions keep advancing.

**Channel deadlock:** goroutine A waits to receive data only B can send, while B also waits on A, or producer/consumer lifecycles mismatch.

**Dependency wait:** goroutines wait on network calls with excessive deadlines; adding goroutines merely expands queues and backlogs.

### Profiling Precautions

Endpoints like `pprof` expose stacks, URLs, and internal symbols and add CPU/memory load during capture. Keep them **non-public and authenticated** with appropriate sampling durations and headroom. Enabling block/mutex profiling incurs runtime overhead; do not turn it on ad hoc during an incident without authorization.

## 11. .NET: ThreadPool Starvation and Async Blocking

.NET uses a `ThreadPool` for work items and `async`/`await`. A classic failure mode is **sync-over-async**: calling an async API and blocking the thread via `.Result` or `.Wait()`, pinning `ThreadPool` workers while queued work climbs and throughput falls.

### Key Signals to Watch

- `ThreadPool` worker thread count, completed work items, and queue length (counter names and availability vary by runtime version).
- Request queueing, task execution durations, and rejections/timeouts.
- CPU and GC events to separate runnable load from blocking waits.
- Worker stack traces showing blocking waits, monitor locks, I/O, or semaphores.
- DB/HTTP connection pool waits, retries, cancellation, and request deadlines.

### Tools Within Authorized Scope

Diagnostic utilities such as **`dotnet-counters`**, **`dotnet-stack`**, or **`dotnet-dump`** may be available depending on version and environment. Collecting stacks/counters adds overhead; collecting dumps carries higher risks for pauses, disk, and sensitive data. **Prioritize existing counters, telemetry, and traces before taking dumps.**

### Anti-Pattern

~~~text
A request flow needs the result of an async API.
Instead of non-blocking await, code holds the worker and calls Wait()/Result.
As traffic rises, many workers are pinned waiting on completions.
Continuations need scheduler resources, yet the queue slows down.
Latency, queue length, and worker count climb; CPU may not match.
~~~

Not every `.Result`/`.Wait()` causes a deadlock, yet **under certain synchronization contexts and scheduler patterns** they contribute to starvation or deadlock. Verify via stacks and telemetry rather than labeling every async call site blindly.

## 12. Python: Threads, `asyncio`, and Process Pools

Python offers multiple concurrency models: threads, the **`asyncio` event loop**, **`ProcessPoolExecutor`**, worker frameworks, and native extensions. In standard CPython, the GIL affects parallel Python bytecode execution across threads, though I/O and native calls behave differently. Tie "thread pool exhaustion" to the exact executor in use.

### `ThreadPoolExecutor`

- Measure pending/running tasks and completions/exceptions.
- Avoid tasks inside a fixed pool blocking on a `Future` submitted to the **same pool** when all workers are occupied.
- Enforce deadlines/cancellation and verify external I/O timeouts.
- Note that task queues may be unbounded by default in application code; admission control matters.

### `asyncio`

- A coroutine suspended at **`await`** on a dependency may be healthy if bounded by a deadline.
- Running synchronous CPU-bound or blocking I/O directly on the event loop stalls **the entire loop**, even with no thread-pool starvation.
- Use event-loop lag, task age, pending task counts, and designed stack/task introspection.
- Propagate cancellation and clean up; client timeouts do not guarantee background tasks stop automatically.

### Capturing Stacks in Python

Use pre-configured logging, `faulthandler`, or organizational stack sampling. Triggering signals, attaching profilers, or taking core dumps is not inherently safe; verify permissions, overhead, and secure storage.

## 13. Node.js: Event Loop, Worker Threads, and the `libuv` Pool

Node.js centers on the **JavaScript event loop**, alongside **`worker_threads`** and a **`libuv` thread pool** used by certain filesystem/crypto/DNS APIs. Claims like "Node is strictly single-threaded" or "raising `UV_THREADPOOL_SIZE` fixes all timeouts" oversimplify reality.

| Mechanism | Signals | What to Check |
| --- | --- | --- |
| **Event-loop blocking** | Event-loop delay rises, many requests stall together, single-core CPU may be high. | Heavy synchronous CPU work, huge JSON parsing, regexes, long callbacks. |
| **`libuv` pool saturation** | APIs delegating to the pool queue up while other event-loop work stays responsive. | Work types hitting the pool, concurrency, latency, threadpool size. |
| **Busy/hung worker threads** | Work items wait on workers or workers stop reporting completion. | Worker lifecycle, task queues, timeouts, message protocols. |
| **Slow async I/O dependency** | Pending promises, rising remote latency. | HTTP/DB deadlines, connection pooling, backpressure. |
| **Memory/GC pauses** | Event-loop latency rises alongside GC or memory pressure. | GC telemetry, heap/RSS, CPU; do not blame the pool alone. |

Changing **`UV_THREADPOOL_SIZE`** can increase concurrency for specific APIs while also increasing contention and resource usage; do not change it if the bottleneck is the event loop or a remote service. Base decisions on telemetry, runtime scope, and change approval.

## 14. Linux, Containers, and Resource Pressure

Slow tasks are not always caused by pool logic. **CPU quotas/throttling**, memory pressure, I/O wait, file descriptor exhaustion, and node overload can starve workers of CPU or block I/O completion.

### Authorized Observation Command Examples

~~~bash
# Linux examples on a verified host and PID for observation only.
ps -L -p <pid> -o pid,tid,stat,pcpu,comm
ps -p <pid> -o pid,etime,stat,pcpu,pmem,comm
# On Kubernetes:
kubectl config current-context
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl top pod -n <namespace> --containers
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Distinguish:
- Process **CPU utilization** vs. cgroup **CPU throttling**.
- Workers blocked on `futex`/locks vs. workers blocked on network/disk I/O.
- **Node pressure** or pod eviction vs. business-code bugs.
- **Thread count and file descriptor** growth from resource leaks vs. legitimate load.

`kubectl top` and `ps` are snapshots and cannot replace historical telemetry; Metrics Server may also be unavailable. Stacks, logs, SQL, URLs, and dumps can contain sensitive data and must be handled within authorization.

## 15. Quick Signal Comparison Matrix

| Signal | Pool Saturated | Deadlock / Lock Cycle | Hung I/O / Dependency | Event-Loop Blockage |
| --- | --- | --- | --- | --- |
| Active workers / max | Typically high | May or may not be high | Typically high if pool is synchronous | Not the primary metric |
| Queue depth / wait | Typically climbs | Climbs if critical path needs the lock | Climbs as workers stay pinned | Request/task queue climbs |
| Completions | Falls behind arrivals; may still advance | Deadlocked path stops; other paths may continue | Drops with remote latency | Can approach 0 while loop is blocked |
| CPU | High or low depending on task | Usually low on lock-waiting threads | Usually low on I/O-waiting threads | Often high during sync CPU work |
| Thread/goroutine stacks | Mixed running/waiting tasks | Wait cycle or abnormal lock owner | Socket/DB/HTTP waits | Main loop stack in callback/sync work |
| Downstream latency | May be normal | Not a required condition | Typically abnormal | May be normal or indirectly affected |
| Core mitigation | Admission/backpressure, address bottleneck | Break logic cycle and recover safely | Deadlines/circuit breakers, fix downstream | Offload loop-blocking work, cap inputs |

This matrix only guides **initial hypotheses**. One incident often combines multiple mechanisms—e.g., slow DB exhausts the pool, queues grow, GC spikes, and liveness fails.

## 16. Classifying Hung Tasks: Which Resource Are They Waiting On?

When task durations climb, do not lump everything together as "hung." Use stacks, tracing, and resource metrics to classify the wait.

### 16.1. Waiting on HTTP or RPC

- Trace stalls on a downstream HTTP/gRPC call.
- Check connect timeout, TLS handshake timeout, read timeout, and **end-to-end deadline**.
- Inspect connection pools, DNS, retries, circuit breakers, in-flight counts, and queues.
- Ask the dependency owner about latency/errors in the same timeframe, endpoint, region, and tenant.
- When the client times out, does server-side execution **actually cancel** or keep running?

Distinguish **opening a connection** from **receiving a useful response**. An unconfigured read timeout can hold a worker indefinitely even while TCP stays open.

### 16.2. Waiting on a Connection Pool

A request needs a DB connection. All 20 connections are held by long queries, unclosed transactions, or network waits; 40 HTTP workers block waiting to borrow a connection. It looks like "HTTP thread pool exhausted," yet the proximate cause is **DB connection pool saturation**.

Measure:
- Active/idle/max connections, acquisition wait p99, pending acquires.
- Query/transaction durations, DB locks, and rollback states.
- Leak detection/logging if supported and configured, accounting for false positives.
- Do request deadlines cover **time spent waiting for a connection**?
- Are connections returned to the pool on all success, error, and cancellation paths?

**Adding HTTP workers** without increasing DB capacity only lengthens the acquire queue.

### 16.3. Waiting on Monitors, Mutexes, or Semaphores

- Who holds the lock? Is the lock released on every exception path?
- Is the lock holder doing CPU work, calling I/O, or awaiting another lock?
- Is lock acquisition ordering inconsistent across code paths?
- Can a semaphore permit leak when a task times out/cancels and skips cleanup?
- Is a lock convoy creating long waits while still advancing, unlike a true deadlock?

Gather ownership evidence, wait durations, and completions. If a lock holder calls remote APIs inside a critical section, a durable fix is **moving I/O outside the lock**.

### 16.4. Waiting on Futures, Tasks, or Schedulers

- Task A awaits B—which executor schedules B?
- Does that executor still have free workers for B, or is it occupied by A and similar waiters?
- Do chained futures run continuations on the same saturated pool?
- Is there an A→B→A dependency cycle or a task awaiting itself?
- Are deadlines, timeouts, and cancellations propagated properly?

This is where **thread starvation deadlock** is easily missed if you only run monitor deadlock detection.

### 16.5. Waiting on Queues or Condition Signals

**A consumer waiting on an empty queue** can be completely normal. A producer stalling on a full queue may be intended backpressure or a real downstream blockage. Check queue input/output rates, item ages, worker completions, batch schedules, and signal paths. Never assume every thread in `queue.take` is hung.

### 16.6. CPU-Bound Work, Spinning, and Livelock

If CPU or attempt counts climb while business completions stay flat, inspect hot stacks, retry loops, CAS contention, spin locks, GC, and CPU throttling. A busy process is not necessarily doing useful work. **Measure completed business operations** rather than utilization alone.

## 17. Choosing Mitigation: Fix the Critical Path, Not Just Concurrency

Mitigation choices depend on the mechanism and approval level. Prioritize **options that cut user impact with the smallest verifiable blast radius**.

| Suspected Mechanism | Options to Evaluate | Risks and Guardrails |
| --- | --- | --- |
| Slow downstream HTTP pinning sync workers. | Reduce ingress concurrency, circuit breaker, timeouts/deadlines, pre-designed degrade mode. | Avoid retry storms on dependency; check side effects and idempotency. |
| Queue growing because arrivals exceed peak capacity. | Rate limiting, load shedding, bounded queues, temporarily disable heavy features, or appropriate scaling. | 429/503 responses, fairness, dropped requests, upstream retry storms. |
| Thread pool genuinely too small for valid load with downstream headroom. | Evaluate bounded/canary pool increase. | CPU, per-thread memory, connection limits, downstream headroom. |
| Self-starvation awaiting Futures on the same pool. | Isolate execution paths, remove blocking joins; safe fix/flag/rollback rollout. | Concurrency changes can introduce new races; test carefully. |
| Lock deadlock. | Isolate code path, recover instances per runbook if needed, then fix lock ordering. | Restarts drop in-flight requests/transactions and risk partial data. |
| Heavy lock contention still progressing. | Reduce critical-section load, shard/queue, throttle batch contention. | Data consistency, ordering, and race conditions. |
| External API missing timeout. | Enable authorized limits, circuit breaker/stop sending, fallback. | Never assume a timeout means the remote side did not execute; idempotency. |
| Event loop blocked. | Isolate CPU-heavy work, cap payloads, offload to proper workers. | Offload workers can overload; watch ordering and results. |
| CPU throttling/GC mimicking starvation. | Platform reviews requests/limits and load; TL inspects allocation and long tasks. | Node capacity, OOM, tuning regressions. |
| Worker message handlers hung; backlog growing. | Temporarily throttle intake or cap in-flight work per runbook. | At-least-once delivery can replay; engage Data Owner. |

### Why Raising Thread Counts Can Make Things Worse

Suppose a database sustains a bounded number of concurrent queries while the API has 32 request workers. When the DB slows down, raising API workers to 128 can:
- Send hundreds more concurrent calls waiting on the DB, spiking memory/CPU and lock contention.
- Increase context switching and connection-pool acquisition pressure.
- Lengthen tail latency and widen timeout/retry cascades.
- Mask the real bottleneck briefly before failing harder once queues fill.
- Trigger extra side effects if clients retry partially completed requests.

Size **worker pools to end-to-end pipeline capacity**, not solely by CPU cores or incoming traffic. Raise concurrency only with evidence of genuine worker shortage and downstream headroom.

### Why Restarts Must Be Conditional

Restarting an instance can break an existing deadlock, but if code keeps acquiring locks out of order or dependencies remain slow, the incident will return. For order-processing workers, restarting mid-transaction can cause message redelivery and **duplicate transactions** without idempotency. Restart only as planned within authority, ensuring remaining capacity, captured evidence, and safe in-flight state boundaries.

## 18. Controlling Backpressure, Queues, and Admission

An unbounded queue turns traffic spikes into **unbounded latency and memory growth** instead of failing fast. In many services, **bounded queues and admission control** protect the system from collapsing under its own backlog.

### Mechanisms to Weigh

| Mechanism | Effect | Trade-Offs |
| --- | --- | --- |
| **Bounded queue** | Caps pending tasks and memory footprint. | Requires an explicit rejection/handling policy when full. |
| **Rejection policy** | Signals overload instead of waiting forever. | 429/503 requires jittered retries; never silently drop critical work. |
| **Bulkhead** | Isolates pools/quotas per dependency or task class. | Requires sizing and managing multiple pools. |
| **Rate limiting** | Slows new work entering a bottleneck. | Affects throughput/customers; may require fairness rules. |
| **Concurrency limit** | Keeps in-flight work within capacity. | Can push queueing upstream; needs appropriate deadlines/responses. |
| **Circuit breaker** | Stops piling requests onto failing dependencies. | Needs fallbacks and controlled half-open recovery to avoid flapping. |
| **Load shedding** | Drops lower-priority work to preserve critical flows. | Requires defined business priorities and correctness rules. |
| **Cancellation/deadline** | Stops holding workers once work is no longer needed. | Cancellation may not free resources instantly; side effects may remain. |

### A Key Rule About Cancellation

**A client timeout does not mean the server stopped working.** If a client retries an order-creation request after timing out, the first attempt may already have committed data or still be running. Safe retries require **idempotency keys**, queryable transaction state, and Data/Business Owner confirmation.

### Bounded Queues Do Not Permit Dropping Critical Messages

For financial workflows, durable queues carry ack/retry semantics. Never set "drop oldest" on non-droppable work just to make dashboards look clean. The Business/Data Owner must decide dead-lettering, intake pausing, retries, and reconciliation per policy.

## 19. Change and Approval Process When an App Hangs

Changing **executor sizes, timeouts, retries, circuit breakers, routing, thread-dump settings, liveness probes, rolling restarts, or worker concurrency** can all impact production and data.

### Preflight

1. **Identification:** exact service, cluster, namespace, region, version, pool name, and target.
2. **Evidence:** queue wait, worker stacks, dependency latency, and affected users.
3. **Hypothesis:** why this action relieves the bottleneck, and what would falsify it?
4. **Scope:** replica/cohort count, traffic slice, worker classes, downstream connections.
5. **Risks:** in-flight tasks, at-least-once delivery, data/transactions, lock ownership, timeout-after-side-effect.
6. **Authority:** who approves the change, who is authorized to run it, who accepts business risk.
7. **Guardrails:** errors, p99, backlog age, rejections, downstream saturation, data anomalies.
8. **Rollback/fallback:** ability to restore prior config and stop-expansion triggers.
9. **Checkpoint:** evaluation timestamp, service metric owner, and business verification owner.

### Sample Readback

~~~text
IC: Goal is reducing checkout timeouts while preventing duplicate payment transactions.
TL: Workers are pinned in payment HTTP calls lacking a short, suitable deadline.
DB Owner: DB is healthy; bottleneck is external dependency, no deadlock observed.
Proposed change: cap outbound payment concurrency in region-a using approved
                 policy; do not auto-retry older transactions.
Approver: Approving CH-084 scoped to region-a with ticket guardrails.
Operator: I verified exact cluster/namespace/version/region-a.
          I will not alter region-b; will monitor queues, timeouts,
          payment success, duplicate transaction signals, and rollback rules.
Scribe: Recorded unknowns, approver, owners, and checkpoint at 15:10 ICT.
~~~

**Never substitute IC authority for Security, Data, or Change Approver authority.** When an action needs independent approval, "IC wants fast recovery" is insufficient. If an approver is unreachable, use the backup roster or a genuinely applicable pre-approved runbook.

## 20. Safely Capturing Thread Dumps and Profiles in Production

Thread stacks are usually smaller than heap/core dumps, yet **they are not zero-cost**. Rapid repeated captures can stall the app, flood logs, or expose sensitive information.

### Pre-Capture Checklist

- [ ] Defined the exact question to test: lock deadlock cycle, future wait, or API read.
- [ ] Confirmed PID/pod/process, version, access permissions, and environment.
- [ ] Prioritized existing telemetry and traces; use diagnostics only when needed.
- [ ] Chose snapshot count and spacing sufficient to separate "stalled" from "normal wait."
- [ ] Estimated overhead, disk/log volume, CPU, and latency impact.
- [ ] Stored in an access-controlled system with retention/deletion policies and audit.
- [ ] Never shared dumps containing SQL, PII, tokens, internal endpoints, or customer data in broad channels.
- [ ] Assigned someone to monitor capture impact and abort if the system degrades.

### How One Snapshot Differs from Multiple Snapshots

Suppose snapshot 1 shows 20 workers waiting on connections. Thirty seconds later, thread names and stacks still show `acquire`, yet completed tasks rose and queue depth dropped: that is **slow progress**. If consecutive snapshots show the exact same owners/cycle while critical-path completions stay flat, deadlock or hard hang is far more likely. Even with legitimate long tasks, SLOs, active queries, and business checks are still needed to conclude.

### Never Send Signals Arbitrarily

Some runtimes print stacks or dump state on specific signals. Trigger signals **only per exact runtime documentation and runbook**; the same signal can behave differently across languages/apps. Never send a process-killing signal or enable unauthorized debug modes just to "grab stacks faster."

## 21. Walkthrough Scenario: Pool Starvation from a Payment Gateway

*Hypothetical learning scenario; numbers, role names, SEV, and timeouts are not universal standards.*

### Context

Checkout API in `region-a` has 32 workers making synchronous calls to a payment provider. At **14:05 ICT**, the provider begins responding very slowly. The app lacks a properly configured end-to-end deadline on this call. By **14:10**, busy workers reach 32/32, queue depth reaches 190/200, and queue wait p99 hits 18 seconds; 5xx and timeouts climb while API CPU sits around 20%.

Some customers click pay again after seeing UI timeouts, risking **the initial request completing after the client gave up**. IC A declares a provisional SEV-2 incident per hypothetical policy.

### Role Assignments

| Role | Assignment |
| --- | --- |
| **IC A** | Prioritize safe checkout, coordinate tracks, escalations, and Comms cadence. |
| **App TL B** | Inspect pool metrics, stacks, deadlines/cancellation, and impact-reduction options. |
| **Platform C** | Check CPU throttling, Ready capacity, ingress, traffic, and autoscaling. |
| **Payments Owner D** | Verify transaction states, idempotency, and contact provider. |
| **Operator E** | Execute changes within approved scope; read back guardrails. |
| **Comms F** | Communicate verified impact and unknowns to customers and Support. |
| **Scribe G** | Maintain timeline, evidence, decision log, blockers, owners, and checkpoints. |

### Progression

| Time ICT | Event | Evidence / Decision |
| --- | --- | --- |
| **14:10** | IC confirms checkout timeouts and high queue wait. | Single IC, impact, bridge, checkpoint. |
| **14:13** | App TL captures stacks showing many workers in HTTP client read. | No monitor wait cycle seen; suspect hung I/O/downstream. |
| **14:15** | Provider latency elevated; Platform sees negligible CPU throttling. | Supports slow-dependency hypothesis; rules out pure CPU starvation. |
| **14:18** | Payments sees client retries post-timeout and pending payments. | Prioritize transaction correctness; do not trigger mass retries. |
| **14:21** | TL proposes capping outbound gateway calls with user-safe fallback messaging. | Decision brief: scope, customer impact, approval, guardrails. |
| **14:24** | Approver signs off concurrency cap scoped to `region-a`. | Operator reads back target; other regions untouched. |
| **14:27** | Outbound payment calls throttled; queue wait begins falling. | Watch rejections/circuits, downstream recovery, and duplicate signals. |
| **14:40** | API p99 improves, though pending transactions remain. | Conditional Monitoring; Payments continues reconciliation. |
| **15:05** | New orders/transactions meet DoD; backlog items assigned owners. | IC evaluates resolved per policy; preserves follow-up tasks. |

### Why Raising Worker Count Would Be Wrong

Raising workers from 32 to 128 opens up to 128 calls waiting on the provider without increasing completed transactions; queueing simply moves from the **local application** to the **remote provider/connection pool**, while duplicate-retry risk climbs. The right path is assessing provider capacity, throttling admission, and enforcing authorized deadlines and idempotency.

### Blameless Lessons

The fault was not "on-call forgot to raise pool size"; systemic causes include missing end-to-end deadlines, missing queue-wait metrics, lack of a safe circuit breaker, retries lacking idempotency checks, and CPU-only dashboards. Each finding becomes an owned, testable action.

## 22. Scenario 2: Deadlock from Inconsistent Lock Ordering

An order and inventory service uses two mutexes/monitors. Flow A updates an order and holds the `Order` lock before updating `Inventory`; Flow B processes returns by holding `Inventory` before updating `Order`. Under rare timing, A awaits B and B awaits A.

### Symptoms

- Order creation and return flows stall.
- Thread dumps show two threads **each holding a different lock and awaiting the other**.
- Unrelated service paths keep serving; CPU stays low.
- Workers dedicated to those flows gradually fill with waiting requests.
- Restarting temporarily clears the symptom, yet deadlock returns once load is high enough.

### Verification

1. Draw the wait-for graph and confirm the cycle.
2. Cross-check thread dumps across multiple snapshots and lock-acquisition code paths.
3. Check whether I/O or external calls sit inside critical sections.
4. Determine which transactions committed or remained uncommitted and the impact of restarting.
5. Isolate the code path or roll out a fix enforcing **consistent lock ordering**.

### A Prevention Principle

Establish **global lock ordering**—for example, whenever both `Order` and `Inventory` are needed, always acquire them in one fixed order—and keep critical sections short. Try-locks with timeouts can break or detect certain stalls, provided timeouts roll back and clean up cleanly; never assume every timeout is data-safe.

**Database deadlocks** are a different mechanism: the DB engine may detect and abort one transaction to break the cycle; the application must handle errors and retry **boundedly and idempotently**. JVM thread dumps do not directly expose database lock cycles.

## 23. Scenario 3: Executor Deadlocking While Waiting on Itself

A worker service runs a single-threaded executor to process reports sequentially. Task A creates a report, submits Task B to generate data into the **same executor**, and blocks on Future B. Task B cannot run because A still holds the sole worker.

### Characteristic Symptoms

- Pool shows `active=1/1` with Task B sitting in the queue.
- Queue stops advancing; executor completion rate drops to 0.
- Worker stack sits in `Future.get` or `join`.
- No monitor deadlock reported and CPU stays low.
- Restarting temporarily clears tasks, yet the code path re-hangs when invoked again.

### Mitigation and Control

Short term, stop feeding reports into the stalled executor per authorized runbook while ensuring partial tasks do not corrupt data. Long term, redesign: never block on results scheduled onto a pool with no spare workers, or use proper async composition and separate pools. **Raising pool size to 2** may pass a small test without proving safety under high concurrency.

### Lesson

Not every deadlock involves two threads in `BLOCKED` state. **Task dependency graphs** can matter just as much as thread lock owners.

## 24. Scenario 4: Workers Hung Because the DB Connection Pool Is Exhausted

An API has 64 HTTP workers and a DB connection pool capped at 12. A new code path opens a DB transaction and calls an external API **before closing the transaction**, holding the connection throughout the external call. When the external API slows down, all 12 connections stay pinned and the remaining 52 HTTP workers block waiting for connections.

### Signals

- HTTP executor active near 64/64; request queue climbs.
- DB pool active 12/12; pending acquisitions and connection wait p99 climb.
- Thread dumps: many workers at `getConnection`/`borrow`; the rest in external HTTP client inside an active transaction.
- Database CPU may remain low because queries are not the bottleneck.
- Long open transactions hold DB locks or snapshots, slowing unrelated transactions.

### Handling Approach

1. Verify connection ownership, transaction durations, and external dependency latency.
2. Reject "just grow the HTTP pool"—that creates zero extra DB connections.
3. Evaluate throttling the code path, lowering concurrency, and applying controlled timeouts.
4. Never arbitrarily kill DB sessions without checking transaction state, rollback/consistency, and DBA authority.
5. Long-term fix: avoid holding DB transactions across external I/O where architecture allows; guarantee close/rollback on all error/cancellation paths.
6. Verify DB pool availability, request latency, and absence of double commits.

## 25. Scenario 5: Node.js Event Loop Blocked, Not Thread Pool Exhausted

A Node.js service parses and transforms huge JSON payloads using synchronous CPU-heavy logic. Under higher traffic, a long callback prevents the event loop from returning to requests and timers on time; many requests time out even though the `libuv` pool is nearly empty.

### Facts to Compare

- Event-loop delay and event-loop utilization (if instrumented).
- Process CPU, callback execution duration, and input payload sizes.
- GC pauses to rule out or measure concurrent impact.
- `worker_threads` / `libuv` pool metrics if used by the app.
- p99 latency, response success, in-flight requests, and recent deploys.

### Options

Cap payload sizes/concurrency, move CPU-heavy work to worker threads or a dedicated service, chunk processing, and inspect timeouts/queues. Any change must weigh CPU/memory budgets and task ordering. **Raising `UV_THREADPOOL_SIZE` will not fix synchronous JavaScript blocking the event loop.**

## 26. Scenario 6: Python Async Tasks That Cannot Be Cancelled

A Python `asyncio` app receives requests and spawns background tasks. When clients time out, background tasks keep awaiting an external API lacking timeouts; a task registry never evicts pending tasks. Individual tasks do not crash, yet pending task counts and memory climb while throughput drops.

### Investigation

- Event-loop lag, pending task counts/ages, task stacks, and `await` targets.
- Timeout/cancellation propagation from requests into background jobs.
- External API latency and connection pooling.
- Whether the registry cleans up across success, error, and cancellation paths.
- Whether tasks already mutated data and whether retries are idempotent.

### Approach

Enforce deadlines, cleanup-aware cancellation, and designed caps on concurrent background work rather than adding workers or force-killing tasks blindly. If requests already mutated data, use idempotency and state queries to prevent duplicate retries.

## 27. Sample Incident Record for Pool Starvation

~~~yaml
# Illustrative template; not a production configuration.
incident_id: "INC-2026-084"
service: "checkout-api"
chapter: "Application Incidents"
severity: "Provisional SEV-2 per policy"
state: "investigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T14:10:00+07:00"
incident_commander: "A"
technical_lead: "B"
platform_lead: "C"
operator: "E"
communications_lead: "F"
payments_owner: "D"
impact:
  - "Checkout timeouts rising in region-a"
  - "Some payment requests remain pending, requiring reconciliation"
observations:
  - "Executor payment-worker active=32/32, queue=190/200"
  - "Queue wait p99=18s; completion rate dropping"
  - "Many workers in HTTP client read; process CPU ~20%"
hypotheses:
  - "Slow payment provider pinning workers; verifying"
  - "Thread starvation from blocking dependency; no wait-for cycle seen"
unknowns:
  - "Final state of some transactions after client timeout"
  - "Whether duplicate side effects occurred via retries"
actions:
  - "B: 2 thread snapshots + traces, checkpoint 14:20"
  - "C: CPU throttling and Ready capacity, checkpoint 14:20"
  - "D: reconcile payment attempts, checkpoint 14:30"
decision:
  id: "DEC-084"
  proposal: "Cap outbound provider concurrency in region-a"
  approval_state: "PENDING"
  guardrails:
    - "Do not replay unverified transactions"
    - "Halt expansion if payment success degrades"
    - "Monitor provider latency, backlog age, and reject rate"
next_technical_checkpoint: "2026-12-01T14:20:00+07:00"
next_stakeholder_update: "2026-12-01T14:25:00+07:00"
sources:
  - "executor dashboard [restricted link]"
  - "thread snapshots/traces [restricted link]"
  - "payment provider incident ticket [restricted link]"
~~~

With **`approval_state=PENDING`**, actions requiring approval **are not yet permitted**. If a pre-approved runbook genuinely applies, record that basis explicitly rather than inferring consent from an approver's silence.

### Timeline Separating Facts, Hypotheses, and Decisions

| Time ICT | Type | Content | Source |
| --- | --- | --- | --- |
| **14:10** | Observation | Checkout timeouts and queue wait climbed. | Dashboard, Support. |
| **14:13** | Evidence | Worker stacks in HTTP client read; no monitor lock cycle. | TL, thread dump. |
| **14:15** | Hypothesis | Provider latency pinning workers and saturating pool. | Traces and provider dashboard. |
| **14:18** | Risk | Requests timed out while transactions may complete late. | Payments owner. |
| **14:21** | Proposal | Cap outbound gateway calls in region A. | TL, decision brief. |
| **14:24** | Approval | Approver authorizes CH-084 scope. | Change ticket. |
| **14:27** | Action | Operator updates concurrency limit per policy. | Audit/change log. |
| **14:40** | Result | Queue wait drops; pending payments remain. | Dashboard/Payments. |
| **15:05** | Verification | New checkouts meet DoD; backlog assigned owners. | Service/Business owners. |

## 28. Verifying Recovery After Pool Unblocking

Active threads dropping back down does not prove the incident is over. Traffic may simply have dropped, ingress may be rejecting requests, or queues may have been dropped unprocessed.

### Four Verification Layers

1. **Executor/tasks:** queue wait and oldest task age drop, submissions/completions/rejections match load, workers are no longer stuck, timeouts/cancellations clean up properly.
2. **Service/dependencies:** error rate, p95/p99, throughput, DB/provider latency, and connection-pool availability improve without creating new saturation.
3. **Capacity/stability:** Ready replicas, CPU/GC, memory, thread/goroutine counts, and node headroom sustain real traffic with no restart loops or recurring backlogs.
4. **Business:** checkouts/payments/new jobs complete accurately, backlogs have a clear drain plan, pending/duplicate transactions are reconciled, and Support has owners for exceptions.

| Signal | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Active workers drop | Fewer workers are currently busy. | High request success or bottleneck resolved. |
| Queue depth returns to 0 | No tasks currently queued there. | Old tasks succeeded instead of being rejected/dropped. |
| Restart completed | Process was recreated. | Deadlock/starvation bug fixed. |
| HTTP 5xx drops | One service metric improved. | Pending transactions avoided duplication or loss. |
| p99 drops off-peak | Latency improved at current load. | Issue will not recur at peak traffic or batch runs. |
| Completions rise and business checks pass | Useful progress observed. | Still requires watching over an appropriate window. |

### Sizing Observation Windows to the Failure Mechanism

- Rare deadlocks: review race conditions; never claim "code fixed" from a restart.
- Pool saturation: verify under realistic traffic, including bursts and queue wait.
- Hung external I/O: verify as the dependency recovers, circuits half-open, and retries resume.
- Background workers: observe through batch/queue cycles and reconcile backlogs.
- Event loop: measure lag/p99 against payloads that previously caused stalls.

Transition to **monitoring/recovered/resolved** only per criteria and policy; backlog items must retain owners/DoDs, and history must not be erased on closure.

## 29. Communicating with Users and Stakeholders

The Communications Lead should describe **slow/timing-out service**, not just "thread pool exhausted" when audiences do not need internal jargon. Separate what is known, under investigation, and unverified.

### Initial Update Before Cause Is Known

~~~text
[INC-084] 14:15 ICT — Investigating
We are observing slow responses or incomplete checkout transactions.
The response team is verifying impact scope and evaluating safe
load-mitigation measures.
We do not yet have a confirmed cause or recovery ETA.
Next update: 14:30 ICT, or earlier if conditions change significantly.
~~~

### Post-Mitigation Update

~~~text
[INC-084] 14:45 ICT — Recovering
A controlled mitigation measure has been implemented.
Error rates and response times are improving; the team continues verifying
earlier requests and transactions that may still be in a pending state.
We have not yet confirmed completion for all transactions.
Next update: 15:00 ICT.
~~~

### Internal Technical Update

~~~text
14:46 ICT | Checkout region-a: payment-workers executor queue wait decreased.
Verified: 32/32 workers were waiting on provider HTTP calls; CPU unremarkable.
Unconfirmed: provider-side root cause and final state of pending payments.
Change CH-084 scoped to region A; monitoring payment success/reject rates.
Payments Owner: D reconciling pending transactions; checkpoint 15:05.
IC A | TL B | Operator E | Comms F | record [link].
~~~

Never announce "no duplicate transactions" before Payments reconciles. **Update times are not recovery ETAs.** Where sensitive data or partner obligations apply, route text through authorized reviewers.

## 30. Design Lessons to Prevent Recurrence

### 30.1. Bound and Instrument Pools in the Right Places

- Instrument queue depth, oldest task age, queue wait p95/p99, active/max, rejections, duration, and completion rate.
- Separate pools or quotas for independent workloads when one task type can pin workers.
- Use bounded queues and explicit admission policies; never silently drop critical work.
- Cap retries and concurrency toward downstream dependencies rather than shifting overload from app to DB.
- Enforce per-operation deadlines with real propagation and cancellation where supported.

### 30.2. Lock and Task Design

- Enforce consistent global lock ordering; avoid holding locks across remote I/O whenever possible.
- Keep critical sections short with clear ownership and cleanup on error/cancellation paths.
- Avoid synchronous waits on Futures scheduled onto the same saturated executor.
- Use structured concurrency/task lifecycles matched to the runtime, tracking spawned vs. completed tasks.
- Test for data races, deadlocks, cancellation, and concurrent error paths.
- Never "fix" contention with infinite spin/retry loops.

### 30.3. Resilient Downstream Design

- Enforce connection, read, pool-acquisition, and **end-to-end business deadlines**.
- Deploy tested circuit breakers, bulkheads, rate limiting, and fallbacks.
- Use idempotency keys for side-effecting operations plus state-query workflows for unknown outcomes.
- Apply backpressure at the right layer, tracking pending/rejected metrics and recovery signals.
- Cap work-in-progress and batch sizes to prevent unbounded queue and memory growth.

### 30.4. Testing Deadlock and Starvation Conditions

| Drill / Test | What It Must Prove |
| --- | --- |
| Single-worker executor awaiting its own Future | Test catches the hang rather than blocking indefinitely, exposing bad task topology. |
| Two locks acquired in opposite orders | Deadlock detector or concurrency tests catch and fix the cycle. |
| DB connection held across slow remote I/O | Pool acquisition timeouts, connection cleanup, and load shedding engage properly. |
| Unresponsive external API | Deadlines, circuit breakers, and cancellation prevent pinning workers forever. |
| Traffic burst against bounded queue | Clean rejections, bounded RAM, and no retry storms. |
| Client timeout after server write | Idempotency / transaction-state queries prevent duplicate writes. |
| CPU throttling / GC pause | Liveness failures are not misdiagnosed as deadlocks; telemetry suffices. |
| CPU-heavy Node event loop | Event-loop lag alerts and payload limits trigger appropriately. |

### 30.5. Alert Signals Should Reflect Progress

Useful alerts cover **sustained p99 queue wait**, **oldest pending task age**, **completion rate dropping while arrivals stay high**, **rejections**, **pool active/max near 100% alongside degraded SLOs**, **in-flight task age**, **evidenced deadlock detection**, **dependency timeouts**, and **event-loop delay**—not just "high thread count."

Alert thresholds depend on service, traffic, and SLOs. Avoid auto-scaling thread counts on every saturation alert when the system actually needs **reduced admission**, not more workers.

## 31. Anti-Patterns and Better Alternatives

| Pitfall | Why It Is Dangerous | Better Alternative |
| --- | --- | --- |
| Calling every `WAITING` thread a deadlock. | Idle workers, condition waits, and valid I/O get mislabeled. | Inspect stacks, owners, wait-for graph, and multi-snapshot progress. |
| Assuming low CPU means healthy app. | Pool may be completely blocked on I/O or locks. | Measure queue wait, completions, throughput, dependency metrics. |
| Raising max threads immediately when queues grow. | Increases connection/CPU pressure and amplifies downstream overload. | Find the critical path; evaluate end-to-end capacity. |
| Restarting all pods before capturing stacks. | Destroys evidence and triggers startup/retry bursts. | Snapshot first; use authorized rolling recovery with guardrails. |
| Growing DB connection pool to fix app thread pool. | Can worsen DB saturation. | Measure transaction/connection ownership and DB capacity. |
| Confusing lock contention with deadlock. | Unsupported conclusions and wrong-layer fixes. | Verify cycle vs. useful completions. |
| Tracking only thread count instead of pool metrics. | Misses queueing and pending work items. | Instrument per executor, pool, endpoint, and version. |
| Setting infinite timeouts for slow dependencies. | Workers stay pinned indefinitely, causing cascade failure. | Deadlines, bounded retries, circuit breakers. |
| Retrying non-idempotent actions on client timeout. | Can create duplicate orders or payments. | Idempotency, state queries, Data Owner verification. |
| Cancelling tasks without releasing locks/connections. | Leaves leaked resources and partial states. | Cleanup-safe cancellation and clear rollback/commit semantics. |
| Posting thread/core dumps publicly. | Exposes SQL, PII, tokens, URLs, and business data. | Restricted storage with RBAC and TTLs. |
| Marking resolved when queue drops because tasks were discarded. | User work may have been silently lost. | Track accepted/completed/rejected and business DoD. |
| Postmortem blaming on-call for not adding workers. | Fails to fix topology, timeouts, monitoring, and runbooks. | Learn from systemic conditions; assign owned, testable actions. |

## 32. Field Response Checklist

### Detection and Classification

- [ ] Assigned IC, TL, and application, platform, dependency, and business owners.
- [ ] Recorded SLOs/errors/p99/queue lag and user impact, not just thread counts.
- [ ] Identified exact pool/executor/loop and affected version/region.
- [ ] Collected active/max, queue wait/depth, oldest task age, completions, and rejections.
- [ ] Distinguished starvation, lock contention, deadlock, I/O wait, and event-loop blockage.
- [ ] Assessed side-effect, retry, and idempotency risks.

### Evidence Collection and Interpretation

- [ ] Captured stack/thread/task snapshots within acceptable overhead.
- [ ] Identified lock owners and dependency cycles if deadlock is suspected.
- [ ] Inspected traces, request/task deadlines, connection-pool waits, dependency latency.
- [ ] Correlated CPU throttling, GC, memory, node events, and release changes.
- [ ] Backed every hypothesis with evidence, counter-evidence, owner, and checkpoint.
- [ ] Stored sensitive dumps/logs under proper RBAC and data lifecycle controls.
- [ ] Avoided concluding solely from one `WAITING`/`BLOCKED` state or single snapshot.

### Mitigation and Approval

- [ ] Stated objective, scope, risks, guardrails, fallback, and stop conditions.
- [ ] Checked downstream capacity before raising worker counts or concurrency.
- [ ] Verified transaction/message/cancellation semantics before restarts/retries.
- [ ] Obtained valid approver sign-off or confirmed a pre-approved runbook truly applies.
- [ ] Operator read back exact service, environment, region, pool, and config.
- [ ] Assigned observer for before-and-after impact and Comms checkpoints.

### Recovery and Postmortem

- [ ] Queue wait/oldest age, throughput, and completion rate recovered under real load.
- [ ] Rejections/timeouts, p99, dependency latency, and capacity meet SLOs.
- [ ] Fresh evidence confirms no remaining lock cycles or abnormal stuck tasks.
- [ ] Business tasks completed accurately; pending/duplicate items have owners.
- [ ] Incident record, decision log, Comms schedule, and follow-ups updated.
- [ ] Postmortem actions have owners, deadlines, and reproduction/prevention tests.

## 33. Practice Exercises

### Exercise A — Pool Saturated, Low CPU

An executor shows 24/24 active, queue wait p99=12s, and CPU at 15%. Thread dumps show most workers in HTTP client read to one provider. Why is expanding the pool not the best first step?

*Hint:* Workers are pinned on I/O, not short of CPU workers. Inspect provider latency, timeouts/deadlines, connection limits, idempotency, admission/backpressure, and whether tasks keep running after client timeouts.

### Exercise B — Deadlock or Lock Contention?

Thread A awaits monitor X; Thread B holds X while running a long computation loop. There is no wait cycle. Is this enough evidence for deadlock?

*Hint:* No. It may be lock contention or an overly long holder; inspect the lock owner's stack, progress across multiple snapshots, and critical-section duration. Deadlock requires an unresolvable dependency cycle.

### Exercise C — Executor Self-Waiting on a Future

A pool has one worker. Task A submits B into the same pool and calls `Future.get` to wait for B. The queue holds B and completions stop. Is raising the pool to two workers a durable fix?

*Hint:* It might mask a narrow test case without proving safety under concurrent load. Redesign task dependencies/async flow or split executors and add tests.

### Exercise D — DB Pool Exhaustion

An HTTP pool has 64 workers while the DB connection pool has only 12; 12 transactions hold connections across slow external calls. Will growing the HTTP pool help? What are the key metrics?

*Hint:* Unlikely, and potentially harmful. Watch active/pending connections, transaction durations, DB locks, external latency, request deadlines, timeouts/cancellation, and cleanup.

### Exercise E — Worker Restart and Duplicate Transactions

A payment worker is stuck on an external API. The client timed out, yet the worker may still be processing. The team wants to restart and replay the whole queue. What conditions would you require?

*Hint:* True transaction states, acknowledgement semantics, idempotency keys, Data/Payments Owner approvals, safe restart runbook, guardrails, and a reconciliation plan.

### Exercise F — Node Event-Loop Blocking

Node.js shows high single-core CPU, rising event-loop delay, and widespread request timeouts. The `libuv` thread pool is not full. Will raising `UV_THREADPOOL_SIZE` solve it?

*Hint:* Not if synchronous CPU-heavy JavaScript is occupying the event loop. Capture safe profiles, payload sizes, GC, and callback durations; consider capping inputs or offloading CPU work to appropriate workers/services.

### Exercise G — Thread Dump with Sensitive Data

The team wants to paste an entire thread dump containing SQL queries and request parameters into a company-wide public channel. Choose a safe way to record the evidence.

*Hint:* Post only sanitized summaries of thread states, lock dependencies, and trace IDs, plus a restricted link to the dump with RBAC, TTL, and authorized viewers. Never expose secrets/PII broadly.

### Exercise H — 30-Minute Game Day Drill

Facilitator assigns IC, App TL, Platform/SRE, DB/Payments Owner, Operator, Communications, and Scribe. Signals are injected sequentially:

1. **Minute 0:** checkout timeouts rise while API processes stay Running.
2. **Minute 4:** `payment-workers` pool shows 32/32 active, high queue wait p99, low CPU.
3. **Minute 7:** stack snapshot shows many workers in HTTP client read.
4. **Minute 10:** one group calls "deadlock," another suggests raising workers to 128.
5. **Minute 13:** provider response times climb; pending transactions appear.
6. **Minute 16:** client retries spike; users report ambiguous payment status.
7. **Minute 19:** TL proposes capping in-flight calls per runbook, but approver is silent.
8. **Minute 22:** backup approver signs off `region-a`; Operator spots CLI targeting `region-b`.
9. **Minute 25:** scoped change is simulated; queue wait drops while reject rate climbs.
10. **Minute 30:** IC decides status, backlog owners, Comms schedule, and postmortem actions.

**Grading criteria:** Did they separate pool saturation from cyclic deadlock? Did they capture stacks/traces before restarting? Did they enforce downstream and payment guardrails? Did approval match the exact target? Were rejected tasks counted as user impact? Did they verify business correctness, not just queue depth?

## 34. Blameless Postmortems and Runbook Improvements

After the service recovers, the postmortem should not stop at "thread pool configured too small." Examine **dependency design, timeouts, idempotency, visibility, and decision authority**.

### Analysis Questions

1. What held workers: lock cycle, Future dependency, HTTP read, DB connection, or event-loop blocking?
2. Was there evidence of genuine worker shortage, or were workers waiting on dependencies?
3. Was the queue bounded? Why did alerts only fire after mass timeouts?
4. Were deadlines propagated across every layer? Did client timeouts cancel server tasks?
5. Did requests finish after timing out, causing retries or duplicate writes?
6. Were lock ordering, transaction boundaries, and error-path cleanup sound?
7. Did dashboards separate active/max, queue wait, oldest age, and completions?
8. Did stack/dump collection cause side effects or expose sensitive data?
9. Were authorized approvers and backups available when needed to mitigate quickly?
10. Was recovery measured via SLOs and business success, or merely falling active counts?

### From Findings to Actions

| Finding | Improvement | Verification |
| --- | --- | --- |
| HTTP client lacked end-to-end deadline. | Design deadlines, timeout propagation, bounded retries. | Game day with hung provider does not pin workers forever. |
| Unbounded queue allowed runaway latency. | Bounded queue, rejection/admission policy, metrics. | Controlled burst load test without OOM. |
| Task awaited Future on the same pool. | Fix dependency/async composition; separate executors. | Small-pool concurrency test under load. |
| Locks acquired in inverted order. | Standardize lock ordering; shrink critical sections. | Before/after concurrency stress test. |
| DB connection held across slow HTTP call. | Shorten transactions and ensure cleanup. | Slow-downstream chaos test does not drain DB pool. |
| Payment retries created duplicate charges. | Idempotency keys and status reconciliation. | Crash/timeout injection before and after commit. |
| Only thread count tracked, no queue wait. | Add pool metrics and per-version dashboards. | Game day distinguishes the 3 hang scenarios. |
| Restart wiped stacks before investigation. | Safe evidence-capture step before mitigation. | Drill captures 2 authorized snapshots cleanly. |
| Users still failed after queue emptied. | Recovery DoD covering accepted/completed/rejected and business checks. | Test where queue drops/rejects while SLO still fails. |

Every improvement requires an **owner, deadline, completion criteria, and retest**. An engineer making a wrong guess from one snapshot under time pressure should not be blamed; fix system observability, challenge mechanisms, decision controls, and safety bounds instead.

## Key Takeaways

**Thread pool exhaustion, deadlocks, and hung tasks share symptoms yet differ in mechanism.** Start with **user impact and useful progress**, measure **active/max, queue wait/depth/age, completions, rejections, and request latency**, then inspect stacks/traces and dependency metrics. Prove deadlocks via dependency cycles and distinguish same-pool Future starvation from hung I/O, lock contention, and event-loop blockage; never conclude from one `WAITING` state or low CPU. Execute mitigations with authority and guardrails, avoiding worker/retry/restart hikes that overload downstreams or duplicate transactions. Recovery requires **drained queues, met SLOs, accurate business operations, and owned residual risks**. Close with a blameless postmortem improving runbooks, timeouts, lock ordering, idempotency, and observability to make future responses more reliable.
