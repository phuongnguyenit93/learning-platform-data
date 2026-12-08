# CPU Time, Real Time, and Waiting Time

A data query operation taking 800 milliseconds does not necessarily keep the processor (CPU) busy continuously for 800 milliseconds. The program might use only 20 milliseconds of CPU to build the request and process the result, while spending most of the time waiting for the database to respond. Conversely, a program running in parallel across four cores might consume a total of 2 seconds of **CPU time** even though the user only waited 0.6 seconds.

To understand a program's performance, you must distinguish three concepts:

- **CPU time:** the time the processor actually spends executing work attributed to a process or thread, as measured by the operating system.
- **Real / elapsed / wall-clock time:** the duration from start to finish of an activity according to a clock measuring elapsed time.
- **Waiting time:** the duration during which work cannot continue executing because it is waiting for some condition, such as CPU scheduling, data from disk or network, a lock, or a timer.

These quantities answer **different questions**. Real time relates directly to the user's waiting experience; CPU time helps estimate computational effort; waiting time points to where progress is delayed. Understanding them accurately is foundational for algorithm analysis, operating system scheduling, diagnosing network and database applications, and designing performant, reliable systems.

> **Terminology note:** In this article, “real time” means **real time** in the sense of command duration output (elapsed/wall-clock time). This concept differs from **real-time systems**, where correctness also depends on completing before a deadline.

## 1. Three views of the same task

Consider a “view order history” feature. One request might consist of:

1. CPU validating parameters: 5 ms.
2. Sending query and waiting for the database: 40 ms.
3. CPU processing results: 10 ms.
4. Calling another service and waiting on the network: 60 ms.
5. CPU building the response: 15 ms.

In a **simplified example**, steps run sequentially on a single thread, without significant scheduling wait or overlapping work:

| Phase | Duration | Consumes program CPU? |
| --- | ---: | --- |
| Validate parameters | 5 ms | Yes |
| Wait for DB query | 40 ms | Almost none, if blocking call and thread sleeps |
| Process results | 10 ms | Yes |
| Wait for network service | 60 ms | Almost none |
| Build response | 15 ms | Yes |
| **Total** | **130 ms** | **30 ms CPU, 100 ms waiting** |

For this case:

\[
T_{\text{elapsed}}=5+40+10+60+15=130\ \mathrm{ms}
\]

\[
T_{\text{CPU}}=5+10+15=30\ \mathrm{ms}
\]

\[
T_{\text{wait}}=40+60=100\ \mathrm{ms}
\]

This is an analysis along an **ideal sequential timeline**. In real systems, processing can overlap across multiple threads, processes, and devices; there may also be waiting for scheduling, synchronization, resource allocation, or processing in other services. Therefore, you should not apply `elapsed - CPU` as a general definition for “I/O waiting time.”

### 1.1. Timeline diagram

```text
Timestamp (ms)
0      5               45        55                        115          130
| CPU  |    wait DB      |   CPU   |       wait network        |     CPU      |
|  5   |       40        |    10   |           60              |      15      |

Elapsed time: from 0 to 130 ms
CPU time: 5 + 10 + 15 = 30 ms
Described waiting time: 40 + 60 = 100 ms
```

Looking only at 130 ms real time does not tell us whether to optimize compute code or data queries. Looking only at 30 ms CPU time does not tell us how long the user waited. **The two measurements complement each other.**

## 2. Real time (elapsed/wall-clock time)

### 2.1. Definition

Real time is the interval a clock records between two points:

\[
T_{\text{elapsed}}=t_{\text{end}}-t_{\text{start}}.
\]

Common units: seconds (s), milliseconds (ms), microseconds (µs), nanoseconds (ns).

It includes intervals the user must wait for, such as:

- CPU executing application algorithms.
- Thread waiting for CPU when the machine is busy.
- Waiting for file reads/writes, external storage, and filesystem.
- Waiting for network, server, or database responses.
- Waiting for locks, queues, timers, or other tasks.
- Delays caused by the runtime environment or scheduler.

**Real time measures completion duration**, without indicating which component caused that time.

### 2.2. Choosing the right clock for the purpose

To compute execution duration inside a program, use a **monotonic clock** or a dedicated performance timer. Wall-clock calendar time can be adjusted during clock synchronization, system time edits, or configuration changes.

Python example:

```python
from time import perf_counter

start = perf_counter()
# Perform the work to measure...
end = perf_counter()

elapsed_seconds = end - start
print(f"Elapsed: {elapsed_seconds:.6f} s")
```

`time.perf_counter()` is suitable for measuring short intervals; in Python, this clock has high resolution and uses a monotonic mechanism. Do not use calendar timestamp `time.time()` as a duration benchmark when measurement reliability matters.

In JavaScript running in environments supporting the Web Performance API, `performance.now()` can be used to obtain high-resolution monotonic timestamps. Timestamps from two different processes or machines are not necessarily directly comparable.

### 2.3. “Real time” in the `time` command

When using the timing utility on Unix/Linux systems:

```bash
/usr/bin/time -f 'real=%e s, user=%U s, sys=%S s' python app.py
```

An **illustrative** output might be:

```text
real=0.82 s, user=0.06 s, sys=0.02 s
```

Here, `real` is nearly 820 ms from command start to completion. The `user + sys` portion is nearly 80 ms of CPU time recorded by the system. **You cannot assert that the remaining 740 ms is all network or disk waiting**: additional observability tools are needed to identify the cause.

Depending on the OS and `time` utility version, command syntax and metric collection can differ. In particular, `/usr/bin/time -f` is GNU time syntax and is not supported on every Unix system.

## 3. CPU time

### 3.1. What does CPU time measure?

CPU time is the duration of CPU execution recorded for a **thread** or **process**. There are typically two components:

- **User CPU time:** time the CPU spends running code in user mode, including executing computations, algorithms, and libraries within the process.
- **System CPU time:** time the CPU spends executing operating system kernel code on behalf of the process, such as part of the work associated with system calls.

For a given measurement scope:

\[
T_{\text{CPU}}=T_{\text{user}}+T_{\text{system}}.
\]

This value is not “percent CPU currently used.” **CPU time is a cumulative amount of time; CPU utilization is the proportion of CPU usage over an observation interval.**

### 3.2. Single thread vs. multiple threads

Suppose a process runs **one compute thread** almost continuously for 1 second. Results might be roughly:

- `elapsed ≈ 1.0 s`
- `CPU ≈ 1.0 s`

If the process uses **four threads** running in parallel on four cores for 1 second, the OS might record:

- `elapsed ≈ 1.0 s`
- `process CPU ≈ 4.0 s`

The reason is that process-level CPU time generally **sums the execution times of all threads**. Two threads running concurrently for 100 ms contribute roughly 200 ms of total CPU time. Therefore:

> **Process-level CPU time can exceed elapsed time when threads run concurrently across multiple cores.**

Do not conclude a measurement is wrong just because `CPU time > elapsed time`. Check the accounting scope: *one thread, one process, or an entire process tree*.

### 3.3. An idle CPU does not mean the program has finished

When a thread requests network data in a blocking manner, the OS can put it to sleep/wait and grant the CPU to another process. The thread still has unfinished work, yet it **accumulates no significant CPU time while sleeping**.

This is why a request taking several seconds might consume only tens of milliseconds of CPU in the requesting process itself. Meanwhile, the CPU of the **remote server** might be processing the request; that CPU time is not counted toward the local process's CPU time.

### 3.4. Measuring CPU time in Python

Python provides useful clocks:

```python
import time

start_elapsed = time.perf_counter()
start_cpu = time.process_time()

# Perform task to measure
time.sleep(0.25)

elapsed = time.perf_counter() - start_elapsed
cpu = time.process_time() - start_cpu

print(f"Elapsed: {elapsed:.4f} s")
print(f"CPU:     {cpu:.4f} s")
```

When running the example, `elapsed` is typically around or greater than 0.25 seconds, while `CPU` is usually tiny because `time.sleep` suspends process execution while waiting on a timer. **Actual readings depend on OS and machine load.**

- `time.process_time()` measures total CPU time of the current process; it excludes sleep time and does not include child processes' CPU.
- `time.thread_time()`, on supported platforms, measures CPU time of the current thread.
- `time.perf_counter()` measures actual elapsed duration, including waiting periods.

Do not sum `process_time` from two segments of different scopes and compare directly against a different `elapsed`. Start/end boundaries and scope (thread, process, request) must be clear.

## 4. Waiting time: waiting for what?

The phrase **waiting time** carries different meanings depending on context. When analyzing performance, specify which type of wait is under consideration.

| Wait type | Example scenario | Useful observation signal |
| --- | --- | --- |
| **CPU wait (ready-queue wait)** | Thread is runnable but CPU cores are busy | Run-queue latency, scheduling delay |
| **I/O wait** | Reading disk, waiting for data back from socket | I/O latency, pending I/O count, tracing |
| **Network/external service wait** | Making HTTP call to another API and waiting for response | Call span, DNS/connect/TTFB |
| **Lock/synchronization wait** | Two threads contending on a mutex or semaphore | Lock contention, blocked threads |
| **Queue wait** | Request arrives and waits for a worker to process it | Queue depth, queue latency |
| **Timer wait** | `sleep`, rate limit, or backoff | Traces, timer duration |
| **Resource allocation wait** | DB connection pool exhausted, waiting for a connection | Pool wait, active/idle connections |
| **Resource-limit wait** | Process/container throttled by CPU quota | CPU throttling, quota metrics |

Waiting intervals can be **nested or overlapping** when systems use multiple threads, async execution, and distributed services. Do not arbitrarily add all wait spans into a single request's elapsed time; the sum of sub-intervals can exceed actual duration because they occur concurrently.

### 4.1. Waiting in CPU scheduling theory

In process scheduling problems, **waiting time** is often strictly defined as **the time a process spends in the ready queue waiting to be granted CPU turns**. It differs from the time a process is blocked waiting for I/O.

In a simple model where each process has only **one CPU burst and no I/O**:

\[
T_{\text{turnaround}}=T_{\text{completion}}-T_{\text{arrival}}
\]

\[
T_{\text{waiting}}=T_{\text{turnaround}}-T_{\text{CPU burst}}.
\]

If a process performs I/O or blocks multiple times, the second formula **no longer isolates ready-queue wait time**. We must classify phases:

\[
T_{\text{turnaround}}
=
T_{\text{running}}
+
T_{\text{ready}}
+
T_{\text{blocked}}
\]

in a non-overlapping state-partition model ignoring other special states. Here `T_ready` is CPU waiting time, while `T_blocked` is time waiting for events such as I/O.

### 4.2. Three-process scheduling example

Suppose three processes arrive at time 0, run on **one CPU**, with no I/O; the system uses **FCFS (First Come, First Served)** in order P1, P2, P3.

| Process | CPU burst | Start | Completion | Waiting time |
| --- | ---: | ---: | ---: | ---: |
| P1 | 4 ms | 0 ms | 4 ms | 0 ms |
| P2 | 3 ms | 4 ms | 7 ms | 4 ms |
| P3 | 2 ms | 7 ms | 9 ms | 7 ms |

Average waiting time:

\[
\overline{T}_{\text{waiting}}=\frac{0+4+7}{3}=\frac{11}{3}\ \mathrm{ms}\approx 3.67\ \mathrm{ms}.
\]

```text
CPU:
0         4       7     9 ms
|--- P1 ---|-- P2 --| P3 |
P1: ready [0,0]  → waiting 0 ms
P2: ready [0,4]  → waiting 4 ms
P3: ready [0,7]  → waiting 7 ms
```

This is **scheduling** waiting time. It is not the same quantity as “60 ms network wait” in the order query example at the beginning.

### 4.3. Common confusion about `iowait`

In some Linux tools, the CPU metric `iowait` describes the period during which the CPU is idle while the system has pending I/O work, according to kernel and tool accounting conventions. It is **not** the total time all processes spent waiting for I/O.

Therefore, you cannot see `iowait = 10%` and claim “requests spent 10% of their time waiting for disk.” For distributed applications, time spent waiting on remote APIs does not necessarily show up in the application host's `iowait` metric either.

## 5. Relationship formulas among CPU, elapsed, and wait

### 5.1. Single-threaded sequential model

In an idealized **single-thread, single-request, non-overlapping** model:

\[
T_{\text{elapsed}}
\approx T_{\text{CPU}}+
T_{\text{wait-ready}}+
T_{\text{wait-blocked}}+
T_{\text{other}}.
\]

`T_other` can include measurement overhead or unclassified portions. If we only care about CPU vs. non-CPU buckets, we can estimate:

\[
T_{\text{not-running}} \approx T_{\text{elapsed}} - T_{\text{CPU}}.
\]

However, `T_not-running` **does not equal** `T_IO`. This remainder can include mutex waiting, scheduler wait, `sleep`, queues, or other causes.

### 5.2. Multi-threaded or parallel model

When two tasks run concurrently, their combined CPU work differs from the time the user waits:

```text
A request spawns 2 parallel CPU tasks across 2 cores:

Wall clock:
0 ms                  100 ms
|----------------------|

Worker A: runs CPU 100 ms
Worker B: runs CPU 100 ms (same time interval)

Elapsed ≈ 100 ms
Total CPU time ≈ 200 ms
```

In this case:

\[
T_{\text{elapsed}}-T_{\text{CPU}}\approx -100\ \mathrm{ms}.
\]

A negative result does not mean “negative waiting time.” It shows **you cannot use simple subtraction on CPU time accumulated across multiple threads**.

If threads also perform parallel I/O, analysis even more strongly requires focusing on the **critical path determining completion time** rather than summing every metric.

### 5.3. Whose CPU time?

A browser call can pass through a gateway, application, database, and payment service. **End-to-end response time** includes the request's journey through those components, whereas **CPU time measured on the application host** excludes CPU time on the DB server or network devices.

When analyzing distributed systems, you must correlate request trace data with metrics at each service. Summing CPU time across services also does not directly yield the waiting time experienced by the user.

## 6. CPU-bound vs. I/O-bound: what limits the problem?

**CPU-bound** means a task's performance is primarily limited by CPU compute capacity. **I/O-bound** means progress primarily depends on operations or data from input/output devices or services.

| Characteristic | CPU-bound | I/O-bound |
| --- | --- | --- |
| Example tasks | Encryption, image processing, simulation, large sorts | DB queries, HTTP calls, file reads |
| CPU/elapsed ratio in a single-threaded example | Usually relatively high | Usually relatively low |
| Typical bottleneck | Operation count, algorithm efficiency, core limit | Device latency, network, queries, pools |
| Common improvements | Better algorithm, multi-core usage, less computation | Fewer I/O trips, better queries, cache, overlapping independent work |
| Risks when increasing concurrency | CPU contention, context switches | DB/API overload, queues, timeouts |

This classification is based on the **actual bottleneck**, not programming language or application category. A web API can be CPU-bound if it performs heavy compression or encryption. A data analysis program can be I/O-bound if it must load terabytes from slow storage.

### 6.1. CPU-bound example

```python
from time import perf_counter, process_time

start_wall = perf_counter()
start_cpu = process_time()

result = sum(i * i for i in range(2_000_000))

print("Result:", result)
print("Elapsed:", perf_counter() - start_wall)
print("CPU:", process_time() - start_cpu)
```

For a typical single-threaded Python process doing computation, CPU time is usually close to elapsed time when the machine is not overloaded. Still, real performance can be affected by memory management, garbage collection, CPU caches, the scheduler, and CPU clock frequency.

### 6.2. I/O-bound or timer-bound example

```python
from time import perf_counter, process_time, sleep

start_wall = perf_counter()
start_cpu = process_time()

sleep(0.3)

print("Elapsed:", perf_counter() - start_wall)
print("CPU:", process_time() - start_cpu)
```

In this example, **timer waiting**—not I/O—accounts for most of the real time. The output illustrates that “low CPU but high elapsed time” is **not sufficient to conclude a task is I/O-bound**.

### 6.3. Low CPU can still mean a stalled system

If an application has only 15% CPU utilization yet very high response time, causes may include:

- Waiting for DB query results or waiting to acquire a connection from a pool.
- Waiting on application locks or database locks.
- Waiting in a queue due to worker count limits.
- Slow external API calls.
- Backing off after errors or being rate-limited.

Upgrading CPU will not necessarily fix this situation. You must measure the **time component dominating elapsed time**.

## 7. How to read measurements without wrong inferences

Consider three **illustrative** measurements:

| Scenario | Elapsed | CPU time | Reasonable initial interpretation |
| --- | ---: | ---: | --- |
| A: single-threaded compute | 1.20 s | 1.12 s | Most time spent running on CPU |
| B: single-threaded service call | 1.20 s | 0.06 s | Much time not using CPU; classify wait sources |
| C: parallel processing | 0.80 s | 2.60 s | Multiple threads/cores used CPU concurrently |

You cannot conclude B is **definitely** waiting on the network, or C **definitely** used exactly four cores, without additional metrics.

### 7.1. When is the CPU/elapsed ratio useful?

One way to estimate a process's average CPU core usage over a measurement interval is:

\[
U_{\text{cores}}=\frac{\Delta T_{\text{process CPU}}}{\Delta T_{\text{elapsed}}}.
\]

For example, `2.6 / 0.8 = 3.25` means an **average equivalent of 3.25 CPU cores running at full load** during that interval, provided the figures are CPU time for the same process over the same interval and accurately recorded.

If the machine has 8 logical cores and you want to express a **percentage of total 8-core capacity**:

\[
U_{\text{normalized}}=\frac{\Delta T_{\text{process CPU}}}{8\cdot\Delta T_{\text{elapsed}}}\times 100\%.
\]

In the example above, the result is nearly `40.6%` of 8 logical cores. However, tools like `top`, `ps`, or container monitors may use different percentage conventions. Always **read metric definitions**, especially with CPU quotas, cgroups, hyperthreading, or VM limits.

### 7.2. Why high CPU is not always a bug

High CPU can be completely normal if the system is performing legitimate heavy computation and meeting speed goals. Conversely, low CPU does not guarantee a good experience if most requests are stuck at the DB.

Evaluate simultaneously:

- **Latency:** completion time of individual requests.
- **Throughput:** requests completed per unit time.
- **CPU time and utilization:** compute resources consumed.
- **Queue depth, wait time, connection count:** signs of congestion.
- **Error rate and timeouts:** impact on reliability.
- **Workload:** volume and mix of requests during measurement.

## 8. From waiting time to response time

### 8.1. Application response time is more than CPU

For an HTTP request, user-observed time can include:

```mermaid
flowchart LR
    U["Browser"] --> N1["DNS / network / TLS"]
    N1 --> Q["Server queue"]
    Q --> APP["Application: CPU + wait"]
    APP --> DB["DB / external service"]
    DB --> APP
    APP --> N2["Response transfer"]
    N2 --> U
```

A distributed trace can highlight steps consuming real time. However, spans can be **nested**; if a 120 ms “handle request” span contains an 80 ms “call DB” span, summing them to 200 ms double-counts.

### 8.2. Which part is on the critical path?

Suppose after 20 ms of CPU data preparation, the application calls **two independent services** in parallel:

- Service A completes in 80 ms.
- Service B completes in 120 ms.
- CPU merges results for another 10 ms.

If they truly start at the same time, wait for both, and overhead is ignored:

\[
T_{\text{elapsed}}\approx 20+\max(80,120)+10=150\ \mathrm{ms}.
\]

If called sequentially:

\[
T_{\text{elapsed}}\approx 20+80+120+10=230\ \mathrm{ms}.
\]

The sum of the two call durations is 200 ms in **both cases**, yet elapsed time differs due to overlapping work. That is why you must inspect the **dependency graph and critical path** when optimizing asynchronous systems.

### 8.3. Concurrency vs. parallelism

- **Concurrency (making progress on multiple tasks):** handling multiple tasks interleaved, e.g., an event loop serving multiple sockets while waiting on network I/O.
- **Parallelism (simultaneous execution):** multiple tasks literally running at the same instant across multiple cores or processors.

Concurrency typically helps **utilize waiting gaps**; parallelism can raise capacity for completing compute work. Still, adding concurrency does not inherently make a single network request faster and can create extra queueing if too many requests hit an external service simultaneously.

## 9. Queues and latency: why high load raises waiting time

Suppose a server can process one CPU request in 10 ms. When arrival traffic increases near maximum capacity, requests may have to **wait their turn**, even though CPU time per request remains 10 ms.

Components worth observing:

- **Service time:** time a resource spends actively serving a job.
- **Queue waiting time:** time a job sits in a queue before being served.
- **Response/sojourn time:** time from when a job arrives until completion, within that queueing model.

For a simple non-overlapping queue:

\[
T_{\text{response}}=T_{\text{queue}}+T_{\text{service}}.
\]

A real web system usually involves **multiple queues in series**: gateway, worker pool, DB connections, message broker, and downstream services.

### 9.1. Little's Law

In a system stable over the long term, **Little's Law** relates the average number of jobs in the system, arrival/completion rate, and average time in the system:

\[
L=\lambda W.
\]

Where:

- `L`: average number of jobs currently in the system.
- `λ`: average steady-state arrival/completion rate, e.g., requests/second.
- `W`: average time a job stays in the system, e.g., seconds.

For example, a stable service completing 20 requests/second with each request staying in the system 0.2 seconds on average:

\[
L=20\times 0.2=4\ \text{requests}.
\]

This means roughly four requests exist on average within the measured boundary—**not** four busy CPU cores. The requests might concurrently be waiting on network/DB.

The formula does not by itself identify the cause of waiting and cannot be blindly applied to short periods while traffic is surging or queues are unstable.

### 9.2. Tail latency

Averages can hide a group of severely slow requests. Thus, systems commonly track:

- **p50:** 50th percentile of response time.
- **p95:** roughly 95% of samples have response time no greater than this value, depending on percentile calculation method.
- **p99:** highlights the slowest requests in the distribution tail.

A lock contention bug, slow DB query, or queue spike can make p99 jump sharply even when average CPU time barely changes. Service reliability also depends on meeting committed latency thresholds, not merely returning correct outputs.

## 10. Measurement and analysis in practice

### 10.1. Measurement levels: function, process, request, and system

| Measurement level | Reference tools/techniques | What can be read? |
| --- | --- | --- |
| Code snippet | `perf_counter`, `performance.now` | Elapsed time of snippet |
| Thread | `thread_time`, thread profiler | Thread CPU time |
| Process | `process_time`, `time`, process monitor | Process CPU time, memory, and resources |
| Operating system | `top`, `pidstat`, `vmstat`, `iostat` | CPU load, scheduling, disk, queues |
| API/service | Request metrics, timed logs, profiler | Latency, throughput, error rate |
| Multi-service | Distributed tracing | Call relationships and timing paths |

No single tool measures **every type of wait** from one number. Distinguishing I/O wait from lock contention requires additional data on thread states, spans, pools, system traces, or profilers.

### 10.2. Example using GNU time

```bash
/usr/bin/time -f 'real=%e user=%U sys=%S maxrss=%MKB' \
  python worker.py
```

Fields:

- `real`: elapsed time (seconds).
- `user`: CPU time in user mode (seconds).
- `sys`: CPU time in kernel mode (seconds).
- `maxrss`: peak resident set size (GNU time on Linux usually reports in KiB).

**Hypothetical** example output:

```text
real=2.10 user=0.45 sys=0.05 maxrss=53248KB
```

Total CPU is about 0.50 seconds out of 2.10 seconds elapsed. The next step is checking whether the process mostly slept/waited, experienced scheduler delays, or ran varied tasks. This measurement alone does not specify which wait type accounts for the remaining 1.60 seconds.

### 10.3. Measuring individual stages of an API

You can insert timestamps at meaningful steps:

```python
from time import perf_counter

def load_order(repo, order_id):
    start = perf_counter()

    order = repo.find_by_id(order_id)
    after_db = perf_counter()

    response = {
        "id": order.id,
        "total": order.total_vnd
    }
    end = perf_counter()

    return response, {
        "db_call_elapsed_ms": (after_db - start) * 1000,
        "response_build_elapsed_ms": (end - after_db) * 1000,
        "total_elapsed_ms": (end - start) * 1000,
    }
```

The example assumes `repo.find_by_id` is synchronous. “DB call elapsed” **includes driver library overhead**, connection acquisition, network transit, and DB processing; it is not automatically just “DB CPU time.”

In production systems, use logs/tracing with request IDs to correlate stages and measure slowness without exposing sensitive data in logs.

### 10.4. Expressing time in appropriate units

| Quantity | Example | Interpretation |
| --- | --- | --- |
| 0.0005 s | 0.5 ms | Short operation |
| 0.075 s | 75 ms | Noticeable delay in an interactive flow |
| 0.8 s | 800 ms | Can noticeably degrade user experience |
| 3.2 s CPU | 3.2 seconds CPU | May have run in parallel across multiple cores |
| 90% CPU | Utilization ratio | Not a duration; must know denominator and window |

Numbers in this table are only for practicing **unit reading**, not standard performance thresholds for all applications. Latency goals must come from product characteristics and service requirements.

## 11. Choosing optimization directions from measurements

Start from **response time and traces of slow work**, then find the dominant cause.

### 11.1. When CPU time is high

Questions to check:

- Does the algorithm perform too many operations or recompute the same results?
- Is complexity mismatched to data size (e.g., nested `O(n²)` loops)?
- Are there excessive type conversions, data copies, or memory allocations?
- Can caching, incremental computation, batching, or better data structures be used?
- Is there independent work that can run in parallel when CPU cores are available?

**Example:** finding an element by scanning a full list takes `O(n)` per query; building a hash table can bring average lookup close to `O(1)` if data characteristics fit, at the cost of memory and index construction.

Changing the algorithm can reduce **CPU time**, thereby reducing elapsed time and increasing request capacity.

### 11.2. When DB or network wait is high

Observe call count, duration per call, pool wait time, and target service workload.

Possible directions:

- Reduce N+1 query patterns via appropriate batched queries.
- Add proper indexes or optimize queries after checking execution plans.
- Use caching with clear expiration and consistency policies.
- Batch independent I/O operations or execute asynchronously when safe.
- Set timeouts, concurrency limits, backpressure, and controlled retries.

**Adding threads does not automatically make the DB faster**; excessive concurrency can exhaust pools, raise lock contention, and lengthen p99.

### 11.3. When CPU waiting is caused by system overload

If the ready queue is long and many threads contend for CPU, you can:

- Eliminate unnecessary work or improve algorithms.
- Cap concurrent CPU tasks to avoid excessive context switching.
- Separate background jobs from latency-sensitive tasks.
- Scale CPU capacity when measurements justify the need.
- Check whether container CPU limits or quotas are throttling the app.

Upgrading resources is only one option. If the bottleneck is a global lock, adding cores will not necessarily speed things up.

### 11.4. When waiting on locks or shared resources

Measure wait times on mutexes, DB transactions, connection pools, or queues. You can shrink critical sections, shorten transactions, partition data, and reduce shared state. Yet concurrency optimizations must preserve consistency and data invariants.

## 12. Reliable performance measurement: sources of noise

A single measurement is rarely sufficient for conclusions. Common sources of variance include:

1. **Warm-up:** JIT, caches, and library loading make initial runs differ from later ones.
2. **Background tasks:** OS, other software, and processes competing for resources.
3. **Load changes:** data or user counts differing between two measurements.
4. **Network and external services:** latency can fluctuate independently of application code.
5. **CPU frequency:** turbo boost, power saving, and thermal limits affect duration.
6. **GC and allocation:** garbage collection pauses can spike latency.
7. **Clock resolution:** for very short operations, clock-reading overhead becomes significant.
8. **Observation overhead:** detailed profilers or logs alter execution time.

A minimal benchmarking workflow:

- Clearly define the **scope** and **quantities** to compare.
- Use the same input types, configurations, and load conditions when possible.
- Perform appropriate warm-up and repeat multiple runs.
- Report spread or percentiles, not just a single best value.
- Record environment details, versions, and tool configuration.
- When optimizing, re-measure **both CPU time and elapsed time**, along with throughput and error rate for services.

Never use low CPU numbers alone to conclude a program is always fast; nor use a single elevated elapsed time to claim a new algorithm is worse without accounting for measurement noise.

## 13. Connection to software reliability

Performance and reliability are directly linked:

- **Timeouts:** requests that fail to finish before a limit may be treated as failed, even if the process eventually finishes.
- **Retries:** when many slow requests retry simultaneously, extra traffic can congest the service.
- **Queue buildup:** long queues raise latency, consume memory, and can lead to denial of service.
- **Cascading congestion:** a slow dependency forces callers to hold connections and workers longer.
- **CPU starvation:** background tasks hogging CPU can delay high-priority tasks.

Appropriate safeguards include **well-grounded deadlines/timeouts**, concurrency limits, **backpressure** design, circuit breakers where needed, and percentile response monitoring. However, each technique has trade-offs; unbounded retries, for instance, can worsen outages.

In **real-time systems with deadlines**, an operation is only correct if it completes before its required deadline. Small CPU time does not guarantee meeting a deadline if a process can still wait too long on scheduling or locks. One must analyze **worst-case execution time**, schedules, and blocking bounds per that system's requirements.

## 14. Integrated case study

A service handles requests to fetch product details. One measurement session records **per request**:

- 12 ms CPU validating data and authenticating.
- 75 ms elapsed calling the database.
- 8 ms CPU transforming results.
- 35 ms elapsed calling the recommendation service.
- 5 ms CPU building JSON.

Assume stages are sequential, the two external calls only wait, and there are no other delays.

**Question 1: What is the expected elapsed time?**

\[
T_{\text{elapsed}}=12+75+8+35+5=135\ \mathrm{ms}.
\]

**Question 2: What is the expected local CPU time?**

\[
T_{\text{CPU}}=12+8+5=25\ \mathrm{ms}.
\]

**Question 3: What is the total described waiting time?**

\[
T_{\text{wait}}=75+35=110\ \mathrm{ms}.
\]

**Question 4: If JSON-building CPU cost drops from 5 ms to 2 ms, how does elapsed time change in this model?**

With other durations unchanged, elapsed drops from 135 ms to 132 ms, roughly 2.2%. This optimization helps, but does not address most of the waiting time.

**Question 5: What if the DB query drops from 75 ms to 30 ms?**

Elapsed drops to 90 ms in the sequential model (a 45 ms reduction, about 33.3%). This direction has a larger impact on request latency, assuming query reduction preserves correctness and introduces no other bottleneck.

**Question 6: At 20 requests/second, how many requests are in the system on average?**

Assuming steady state and average duration 135 ms = 0.135 s:

\[
L=\lambda W=20\times 0.135=2.7\ \text{requests}.
\]

This is the **average number of requests being processed or waiting**, not the number of CPU cores used.

This scenario shows why CPU time, real time, and waiting time must be combined before deciding on optimizations.

## 15. Common misconceptions

| Incorrect claim | Why it is wrong | Correct understanding |
| --- | --- | --- |
| “Running 2 seconds means using 2 seconds of CPU” | May wait on I/O, network, or locks | Measure CPU time and elapsed separately |
| “CPU time is always less than elapsed” | Multiple threads can run in parallel | Process CPU time is the sum across threads |
| “Elapsed minus CPU equals I/O wait time” | Also includes scheduler, lock, timer waits, and overlap | Classify waits via profiling/tracing |
| “Low CPU means the app is healthy” | Could be bottlenecked on DB or queues | Inspect latency, errors, queues, and dependencies |
| “High CPU means the app is slow” | Compute work may still meet targets | Check throughput, latency, and requirements |
| “Adding threads lowers every latency” | Increases contention and dependency overload | Base decisions on measured bottlenecks |
| “A 200 ms trace means child spans add up to 200 ms” | Spans can be nested or parallel | Analyze the critical path |
| “`iowait` is how long requests waited for disk” | It is a system-level CPU metric with specific accounting | Use I/O tracing and operation durations |
| “Real time in `time` is a deadline” | Elapsed differs from real-time scheduling | Distinguish duration from deadline constraints |
| “One benchmark run is enough to conclude” | Noise and load variance | Repeat runs, control environment, measure distributions |

## 16. Practice exercises

### Exercise 1 — Classifying time

A sequential task has 20 ms CPU, 150 ms network wait, 30 ms CPU, and 50 ms lock wait. Ignore other overheads. Compute elapsed, CPU, and waiting time. If the first CPU segment is optimized from 20 to 10 ms, what is the new elapsed time?

*Hint:* elapsed = 250 ms, CPU = 50 ms, described wait segments = 200 ms; elapsed after optimization is 240 ms.

### Exercise 2 — CPU time exceeding elapsed

A program has four compute threads running in parallel across four cores for 500 ms. Assume all threads use CPU continuously during that interval. Estimate elapsed and process-level CPU time. Why can waiting time not be calculated as elapsed minus CPU?

*Hint:* elapsed ~0.5 s, total CPU time ~2 s; subtraction yields a negative number because concurrent thread times are summed.

### Exercise 3 — Distinguishing wait types

In an FCFS problem, P1, P2, and P3 arrive simultaneously with CPU bursts of 6 ms, 2 ms, and 4 ms respectively, and no I/O. Calculate each process's waiting time and the average waiting time.

*Hint:* Waiting times are 0 ms, 6 ms, 8 ms; average `14/3 ≈ 4.67 ms`.

### Exercise 4 — Diagnosing a bottleneck

API X has an average elapsed time of 900 ms and average CPU time of 40 ms. Traces show DB connection pool wait time is 600 ms. What do you propose checking and changing first?

*Hint:* Measure active connections, queues, connection hold times, long queries, and DB limits; do not blindly increase connection counts or upgrade CPU without knowing DB capacity.

### Exercise 5 — Measuring with Python

Write a program using `perf_counter` and `process_time` to measure a compute loop and a `sleep(0.2)` call. Run multiple times and explain why the numbers are not identical across runs.

*Hint:* Elapsed includes non-CPU execution time; CPU time grows mainly while CPU works; measurements are affected by load conditions, clock behavior, and resolution.

### Exercise 6 — Requests in the system

A stable service processes 50 requests/second on average, with average time in the system of 0.4 seconds. Use Little's Law to estimate the average number of concurrent requests. Does that number tell you how many CPU cores are used?

*Hint:* `L = 50 × 0.4 = 20` requests on average; does not directly imply CPU core count.

### Exercise 7 — Optimizing the critical path

A request must call two independent services A and B; A takes 150 ms and B takes 90 ms. Prep CPU is 10 ms and aggregation CPU is 20 ms. Compare approximate elapsed time when called sequentially vs. in parallel (assuming zero overhead). Is this benefit guaranteed to hold when concurrency grows very high?

*Hint:* Sequential 270 ms; parallel 180 ms. Under high concurrency across many requests, dependent services may overload or queue.

## 17. Self-check questions

1. What does CPU time measure? How do user-mode and system-mode CPU time differ?
2. Why is `real` in the `time` command not synonymous with CPU time?
3. Why can a multi-threaded application have CPU time greater than elapsed time?
4. How does waiting for CPU in the ready queue differ from I/O wait or lock wait?
5. When can the approximation `elapsed ≈ CPU + waiting` be used, and when can it not?
6. Are low CPU and high elapsed metrics enough to conclude a task is I/O-bound?
7. Why might optimizing a function taking 2 ms of CPU barely affect a request waiting 500 ms on a DB?
8. What do p95/p99 percentiles and queues explain that an average hides?
9. Why should a monotonic clock be used to measure program duration?
10. How does completing before a deadline relate to the reliability of real-time systems?

## 18. Conclusion

**CPU time** tells you how much processor work was accounted to a process or thread. **Real time** tells you how long users or callers waited for work to complete. **Waiting time** explains intervals when progress stalled, though you must specify whether it was waiting on **CPU, I/O, network, locks, queues, or timers**.

In a simple sequential model, CPU time plus wait intervals can approximate elapsed time. In parallel programs or distributed systems, overlapping intervals can make total CPU time exceed elapsed time, requiring analysis by measurement scope and critical path.

When a program is slow, do not jump to “not enough CPU.” Start from the **elapsed time of the task to improve**, measure CPU time alongside relevant wait types, pinpoint the bottleneck with data, and only then choose suitable algorithms, I/O patterns, scheduling, or resources. That is the foundation for evidence-based performance optimization and reliability engineering.
