# Comparing CPU-Bound Work and I/O-Bound Work

## Learning Objectives

Within the **Foundational Exercises** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**, this lab helps you:

1. Distinguish CPU-intensive work (CPU-bound) from I/O-waiting work (I/O-bound).
2. Identify how much time a task actually spends using the CPU versus waiting on external resources.
3. Interpret CPU utilization, wall-clock time, CPU time, throughput, latency, and I/O wait.
4. Predict the effect of scaling worker counts for each workload type.
5. Design controlled measurements to classify workloads instead of guessing from feature names.
6. Understand why concurrency can overlap I/O wait times without speeding up a strictly sequential computation.
7. Recognize mixed workloads, shifting bottlenecks, and factors that skew benchmark results.
8. Complete exercises in reading metrics, calculating ratios, and recommending configurations.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, not belonging to a single programming language. CPU-bound and I/O-bound describe work characteristics while programs run. They apply to CLIs, desktop apps, services, workers, automated jobs, embedded systems, and software across many runtimes.

## 1. Start with the Question: Where Is Time Going?

A task may take 10 seconds to finish. Looking at elapsed time alone does not tell whether the program spent that time:

- Using the CPU nearly continuously for computation.
- Waiting for disk reads.
- Waiting for network responses.
- Waiting for a database or external service.
- Waiting on locks, queues, or other workers.
- Delayed by the scheduler due to CPU scarcity.

These scenarios can share identical wall-clock time yet require completely different optimizations.

Two foundational categories:

- **CPU-bound:** completion time is primarily limited by CPU computation capacity or compute resources close to the CPU.
- **I/O-bound:** completion time is primarily limited by waiting for data exchange with external resources such as disk, network, database, or devices.

This classification describes a workload's bottleneck under specific measurement conditions. One program can be CPU-bound at one load level and become I/O-bound at another.

## 2. CPU-Bound Work

A CPU-bound workload spends most of its execution time performing calculations or data processing on the CPU.

Examples:

- Compressing or decompressing data.
- Encrypting, hashing, or verifying signatures.
- Image, audio, or video processing.
- Numerical simulation and scientific computing.
- Parsing or transforming large data structures where compute dominates.
- Searching, sorting, or computing over in-memory datasets.
- Rendering or geometry processing.

### Common Signs

- High CPU utilization for the process or relevant cores during processing.
- CPU time close to wall-clock time for a single task running continuously on one core.
- Faster CPUs or better algorithms reduce execution time.
- Adding workers can boost throughput when independent work chunks exist and spare CPU is available.
- Once CPU is saturated, adding more workers rarely helps and can degrade performance.

These are directional clues. Low CPU utilization does not automatically prove a workload is I/O-bound; the process may be waiting on locks, the scheduler, memory, or another dependency.

## 3. I/O-Bound Work

An I/O-bound workload spends a significant share of its time waiting for data to be read, written, sent, or received from another system.

Examples:

- Reading files from local disks or network filesystems.
- Sending HTTP API requests and waiting for responses.
- Querying databases.
- Receiving messages from queues.
- Writing data to object storage.
- Waiting for devices or peripherals to complete operations.
- Waiting for socket data or remote services.

### Common Signs

- High wall-clock time with significantly lower task CPU time.
- Threads may sit in blocked or waiting states.
- Traces show most elapsed time falls between sending a request and receiving completion.
- Increasing concurrency can raise throughput by doing other work while one operation waits.
- Excessive concurrency can overload dependencies, lengthen queues, and worsen latency.

Not all waiting is I/O. Waiting on mutexes, condition variables, or the CPU scheduler also pauses threads, yet the causes and remedies differ from disk/network I/O.

## 4. Comparing the Two Workload Types

| Dimension | CPU-bound | I/O-bound |
| --- | --- | --- |
| Typical bottleneck | Compute capacity | Speed or responsiveness of I/O/dependencies |
| Primary activity | Executing instructions and processing data | Sending/receiving data and waiting for completion |
| CPU utilization | Typically high when running solo without other limits | Often low during waits |
| CPU time vs. wall time | Close for continuous single-core execution | Typically much lower than wall time |
| Adding workers | Helps up to CPU and parallelism limits | Can overlap wait times up to dependency limits |
| Typical optimizations | Algorithms, vectorization, locality, parallelism | Batching, connection reuse, async I/O, latency, concurrency |
| Risks of adding workers | Oversubscription, cache contention, CPU scheduling overhead | Server overload, pool exhaustion, rate limits, queue growth |

These represent two ends of a spectrum. Many real workloads are mixed and shift based on data, load, caching, or configuration.

## 5. Distinguishing CPU Time and Wall-Clock Time

Two fundamental measurements:

- **Wall-clock time:** actual elapsed time from start to finish.
- **CPU time:** total time the CPU spent actively executing instructions for the measured process or thread.

For example, a task starting at 10:00:00 and finishing at 10:00:05 has a wall-clock time of 5 seconds. If the thread used the CPU for only 0.4 seconds and waited on the network for the rest, CPU time will be near 0.4 seconds.

### Simple Example

~~~text
Task starts
  CPU work:       100 ms
  Wait for disk:  700 ms
  CPU work:        50 ms
  Wait for API:   900 ms
  CPU work:       250 ms
Task completes

Wall-clock time: about 2,000 ms
CPU time:           400 ms
~~~

This task spends far more time waiting than executing on the CPU. Still, check traces to confirm whether waiting time is truly disk/API wait or another wait state.

### CPU Time Can Exceed Wall Time

In multi-threaded processes, CPU time is summed across threads. If 4 threads execute on CPUs simultaneously for 1 second, the process can consume nearly 4 CPU-seconds within 1 wall-clock second.

Therefore, do not compare process-wide CPU time against wall time as if they always share single-thread scope. Clearly record whether you are measuring a process, thread, or specific operation.

## 6. What Does CPU Utilization Tell Us?

CPU utilization indicates how busy the CPU is over a chosen measurement interval and scope.

- Process utilization reflects total CPU time consumed by the process.
- Core utilization shows how busy each logical CPU is.
- System utilization aggregates multiple processes and kernel work.
- Container CPU usage may be normalized against quotas or allocated CPU shares.

A single-threaded process running continuously can saturate nearly one logical CPU while a whole-machine chart shows only a small percentage on a many-core host.

### Never Read CPU Utilization in Isolation

High CPU can stem from:

- Useful computation.
- Busy-waiting.
- Retry loops.
- Garbage collection.
- Context switching or runtime overhead.
- Unnecessary repeated processing.

Low CPU can stem from:

- Waiting on network/disk/database.
- Waiting on locks or queues.
- Scheduler throttling/limits.
- Waiting on devices.
- Process sitting idle with no work.

Always combine CPU utilization with CPU time, wall-clock time, thread states, throughput, and traces.

## 7. A First Measurement to Classify Workloads

Suppose a task processes 100 data units. Measure:

- Wall-clock duration.
- CPU time.
- I/O operation count.
- Dependency wait duration.
- Throughput.

A reference ratio for a single task:

\[
CPU\ ratio = \frac{CPU\ time}{Wall\text{-}clock\ time}
\]

Examples:

- CPU time 4 seconds, wall time 5 seconds: CPU ratio ~0.8.
- CPU time 0.5 seconds, wall time 5 seconds: CPU ratio ~0.1.

A high ratio suggests more CPU-bound work; a low ratio suggests substantial non-CPU time. However, a low ratio does not pinpoint the cause of waiting. Add thread states or event traces to separate I/O, locks, queues, and scheduler delays.

For multi-threaded processes, summed CPU time can exceed wall time, yielding a ratio above 1; keep measurement scope clear and never interpret it as a single-thread percentage.

## 8. Experiment 1 — Comparing a Computation vs. a Wait Operation

The goal is to observe the difference between compute-heavy work and I/O-waiting work.

### Preparation

Choose a test environment able to measure:

- A repetitive calculation long enough to observe CPU usage.
- A file read or test endpoint call with controlled latency.
- Consistent start/end timestamping.
- Minimal heavy background load.

No specific language is required. Any tool or program capable of performing both operation types works.

### Procedure

1. Run the CPU calculation with one worker.
2. Record wall time, CPU time, and CPU utilization.
3. Run the I/O operation for the same iteration count.
4. Record wall time, CPU time, and wait duration.
5. Repeat multiple times to reduce noise from caches, background load, and system variance.
6. Compare actual data rather than guessing whether a program feels fast or slow.

### Observations to Record

| Metric | CPU computation | I/O operation |
| --- | --- | --- |
| Wall time | Record measurement | Record measurement |
| CPU time | Record measurement | Record measurement |
| CPU utilization | Record over window | Record over window |
| I/O wait/dependency duration | Negligible if computation fits in memory | Record actual wait time |
| Throughput | Operations/sec | Completed operations/sec |

Do not draw conclusions about physical disk I/O from a cached file if the OS serves data from the page cache. Clarify whether you are measuring filesystem APIs, page cache, or physical storage hardware.

## 9. Experiment 2 — Scaling Workers on a CPU-Bound Workload

Suppose a dataset splits into independent partitions. Each worker computes on one partition and returns results.

~~~mermaid
flowchart TD
    A["Dataset"] --> B["Split into partitions"]
    B --> C["Worker pool"]
    C --> D["Worker 1"]
    C --> E["Worker 2"]
    C --> F["Worker N"]
    D --> G["Aggregate results"]
    E --> G
    F --> G
~~~

### How to Test

Run the identical workload across worker levels:

- 1 worker.
- 2 workers.
- 4 workers.
- 8 workers.
- Higher counts if hardware allows.

Record:

- Total wall-clock time.
- Process CPU time.
- Throughput.
- Per-core CPU utilization.
- Context switches.
- Memory usage.
- Whether outputs remain identical.

### Expectations

If the workload is CPU-bound and partitions are independent:

- Throughput can rise as worker count rises.
- CPU utilization spreads across more cores.
- Gains diminish as you hit CPU limits or secondary bottlenecks.
- Too many workers can increase context switches, memory usage, and contention.

If speed does not scale, investigate serial sections, locks, memory bandwidth, workload partitioning, and CPU quotas before blaming the runtime's parallelism support.

## 10. Experiment 3 — Scaling Concurrency on an I/O-Bound Workload

Suppose each operation sends a request to a test endpoint and spends most of its time awaiting the response.

~~~mermaid
flowchart TD
    A["Multiple requests"] --> B["Bounded concurrency"]
    B --> C["Operation 1"]
    B --> D["Operation 2"]
    B --> E["Operation N"]
    C --> F["Await response"]
    D --> F
    E --> F
    F --> G["Receive completion"]
    G --> H["Aggregate results"]
~~~

### How to Test

Hold total operations fixed while varying concurrency:

- 1 operation at a time.
- 2 concurrent operations.
- 5 concurrent operations.
- 10 concurrent operations.
- Higher levels within test endpoint limits.

Record:

- Total wall-clock time.
- Throughput.
- p50, p95, and p99 latency.
- CPU utilization.
- Pending operation count.
- Queue depth.
- Error, timeout, and retry counts.
- Connection pool utilization or rate-limit responses if applicable.

### Expectations

While the endpoint has spare capacity, concurrency overlaps waits and boosts throughput. Once the endpoint hits capacity, higher concurrency raises latency, increases retries, or triggers errors.

Never generate uncontrolled load against production. Use test endpoints, authorized quotas, and explicit bounds.

## 11. Reading Numbers: CPU-Bound or I/O-Bound?

The table below gives hypothetical data for analytical practice. Each row represents a workload measured over the same 10-second window.

| Workload | CPU time | Wall time | Average CPU utilization | Additional observation |
| --- | ---: | ---: | ---: | --- |
| A | 9.2 s | 10 s | 92% of one core | Minimal I/O, thread mostly running |
| B | 1.1 s | 10 s | 11% of one core | Trace shows ~8 s API wait |
| C | 5.0 s | 10 s | 50% of one core | Lock and queue wait ~4 s |
| D | 16 s | 10 s | 160% of one core | Two CPU threads partly running in parallel |

### Analysis

- **A:** strong signs of being CPU-bound under these conditions.
- **B:** strong signs of being I/O-bound since traces confirm API wait dominates.
- **C:** CPU is moderately busy, but there is no basis to call it I/O-bound; most delay is lock/queue waiting.
- **D:** process uses more than one core on average; summed multi-thread CPU time can exceed wall time.

Key point: low CPU time tells you only that the process spent most of its time off-CPU. Identify what it waited on before choosing an optimization.

## 12. Exercise 1 — Classifying Workloads

Read the scenarios and classify them as CPU-bound, I/O-bound, or mixed/other. Note what extra data is needed to confirm.

**Scenario A:** A program encrypts a large dataset in memory. Utilization of one core is near 100%, with no network or disk operations inside the main loop.

**Scenario B:** A service receives requests, queries a database, waits for results, and responds. Request CPU time is far lower than wall time.

**Scenario C:** A program reads large files, parses data, and performs calculations per record. Both disk reads and CPU processing take significant time.

**Scenario D:** A worker uses little CPU yet waits on a mutex held by another thread.

**Scenario E:** A pipeline queries multiple APIs, then compresses and aggregates results.

**Follow-up Question:** Can a single program be classified once for all environments? Why or why not?

## 13. Exercise 2 — Calculating CPU Ratio

An operation is measured three times:

| Run | CPU time | Wall-clock time |
| --- | ---: | ---: |
| 1 | 800 ms | 1,000 ms |
| 2 | 120 ms | 1,000 ms |
| 3 | 1,500 ms | 1,000 ms |

Compute the CPU ratio (CPU time divided by wall-clock time) and answer:

1. Which run has the highest CPU ratio?
2. Which run shows signs of greater waiting?
3. Why does run 3 have a ratio greater than 1?
4. Can we conclude run 2 is network-bound from these two numbers alone?

Note: run 3 may be a multi-threaded process summing CPU time across threads. If measurements were from a single thread, re-verify measurement scope and tooling.

## 14. Exercise 3 — Analyzing Worker Count Impact

A CPU-bound workload is run with these worker counts:

| Workers | Throughput | Total process CPU utilization | p95 latency |
| ---: | ---: | ---: | ---: |
| 1 | 100 units/s | 95% of one core | 10 ms |
| 2 | 185 units/s | 190% | 11 ms |
| 4 | 340 units/s | 380% | 13 ms |
| 8 | 360 units/s | 395% | 25 ms |
| 16 | 355 units/s | 400% | 48 ms |

Answer:

1. Which worker count yields highest throughput?
2. From 4 to 8 workers, by what percentage does throughput improve?
3. From 8 to 16 workers, how does throughput change?
4. Which worker count seems better balanced if latency also matters?
5. What additional metrics are needed to explain the plateau?

There is no single right configuration without knowing the SLA. The goal is spotting diminishing returns and degrading latency.

## 15. Exercise 4 — Analyzing I/O Concurrency

A job sends 100 requests to a test service. Measured data:

| Concurrency | Total time | Throughput | p95 latency | Error rate |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 20 s | 5 req/s | 210 ms | 0% |
| 5 | 5 s | 20 req/s | 240 ms | 0% |
| 10 | 3 s | 33 req/s | 420 ms | 0% |
| 25 | 2.8 s | 36 req/s | 1,100 ms | 4% |
| 50 | 4 s | 25 req/s | 2,000 ms | 18% |

Answer:

1. Which concurrency achieves the lowest total time?
2. Why is concurrency 50 slower than concurrency 25?
3. If the SLA requires p95 under 500 ms and 0% error rate, which levels qualify?
4. Should concurrency 25 be chosen solely because total time is lowest?
5. What should be inspected on the test service side?

## 16. Exercise 5 — Mixed Workload

A request executes:

1. Receive payload over the network.
2. Read metadata from a database.
3. Decode and transform data on the CPU.
4. Write output to object storage.
5. Return response.

Tasks:

- Classify each phase.
- Identify metrics to measure for each phase.
- Sketch start/end timelines.
- State how to determine which phase lies on the critical path.
- Propose optimizations if CPU processing accounts for 70% of latency.
- Propose optimizations if database and object storage account for 80% of latency.

Do not label the entire request from just one phase. A request's bottleneck can shift with payload size or cache warmness.

## 17. Exercise 6 — Diagnosing Low CPU Yet Slow System

A service reports:

- Total process CPU utilization: 18%.
- p95 latency: 2.4 seconds.
- Queue depth climbing steadily.
- Database pool at 100% connection usage.
- Rising database query latency.
- Worker count was raised from 8 to 64 in the latest deployment.

Answer:

1. Is there basis to call this workload CPU-bound?
2. Where does the bottleneck likely lie?
3. Why could increasing workers worsen the situation?
4. Which metrics should be checked first?
5. Propose a safe change to test in staging.

## 18. Exercise 7 — Designing a Controlled Measurement

Design an experiment to determine whether a file-processing program is CPU-bound or I/O-bound.

Your plan must document:

- Artifact and version.
- Data size, format, and source.
- How page caching will be controlled if targeting disk I/O.
- CPU time and wall time.
- Disk throughput, I/O wait, or file read duration.
- CPU utilization.
- Warm-up and iteration counts.
- Controlled background load.
- Stopping criteria and how results are stored.

### Design Hint

Run two scenarios:

- Files read from storage under explicitly documented conditions.
- Data already residing in memory or cache to minimize storage effects.

If elapsed time drops sharply when storage waits disappear, I/O is likely the bottleneck. If CPU time remains dominant and wall time barely shifts, computation is likely the bottleneck.

Never drop system-wide caches on shared hosts or production just to benchmark. Pick an isolated test environment and safe cache-control methods.

## 19. Exercise 8 — Selecting Optimization Directions

For each symptom, select one or more suitable initial investigation paths:

| Symptom | Initial investigation direction |
| --- | --- |
| CPU near saturation, one function dominates samples | Profile CPU, optimize algorithm or data locality |
| Low CPU, network calls dominate duration | Measure dependency latency, connection reuse, and concurrency |
| Low CPU, high lock wait | Inspect critical sections, lock ownership, and contention |
| High CPU, throughput flat when adding workers | Check oversubscription, serial fraction, and memory bandwidth |
| Low disk throughput yet high read duration | Inspect storage latency, queues, and access patterns |
| Growing queue, full dependency pool | Admission control, pool capacity, and dependency bottlenecks |
| High CPU from retry loops | Inspect error handling, backoff, and retry policies |
| p99 spikes as concurrency rises | Inspect queueing, tail latency, and rate limits |

Explain why each direction fits. A single symptom never proves root cause on its own.

## 20. Exercise 9 — Reading a Phased Trace

A request has the hypothetical timeline:

~~~text
0 ms     Request received
10 ms    Queue wait begins
110 ms   Worker starts
130 ms   Database call starts
430 ms   Database call ends
440 ms   CPU transform starts
540 ms   CPU transform ends
550 ms   Object storage write starts
1,050 ms Object storage write ends
1,060 ms Response sent
~~~

Answer:

1. What is the total wall-clock time?
2. How long was queue wait?
3. How long was the database call?
4. How long was the CPU transform?
5. How long was the object storage write?
6. Which phase took the most time?
7. If CPU transform is optimized to run twice as fast, what is the maximum total latency reduction under this timeline?
8. Can latency be cut by running the database call and CPU transform in parallel? What condition must hold?

## 21. Exercise 10 — Recognizing Under-Evidenced Conclusions

Evaluate each statement as reasonable, lacking sufficient evidence, or false:

1. "CPU utilization is low, so the program is definitely waiting on disk."
2. "CPU time is much lower than wall time, and traces show the request waits on an API; the workload is partly I/O-bound."
3. "Increasing workers raised throughput, so keep increasing them."
4. "Process CPU time can exceed wall time when multiple threads execute concurrently."
5. "A single program can be both CPU-bound and I/O-bound in different phases."
6. "If the disk cache serves the data, file read measurements do not necessarily reflect physical storage speed."
7. "Low CPU and high latency can be caused by lock contention or queueing."

Explain the missing evidence or conditions making each statement true.

## 22. Summary Dataset for Practice

Use the table below to classify cases and propose next steps:

| Case | CPU time | Wall time | CPU usage | Wait/trace | Workers |
| --- | ---: | ---: | ---: | --- | ---: |
| P1 | 8.8 s | 10 s | 88% of one core | Low I/O | 1 |
| P2 | 0.7 s | 10 s | 7% of one core | API wait 8.5 s | 1 |
| P3 | 3.5 s | 10 s | 35% of one core | Lock wait 5 s | 8 |
| P4 | 22 s | 10 s | 220% of one core | Two cores active | 4 |
| P5 | 4.0 s | 10 s | 40% of one core | Disk wait 4 s, parse CPU 3 s | 2 |
| P6 | 0.9 s | 10 s | 9% of one core | Queue wait 7 s, API wait 2 s | 64 |

For each case:

- Give a preliminary classification.
- Identify what remains unknown.
- Pick one additional tool or metric.
- Propose one testable change.
- State the risk of simply adding more workers.

## 23. Reference Answers — Classification Exercises

**Exercise 1:**

- A: CPU-bound. Confirm with CPU profiles, CPU time, and sample counts inside computation.
- B: I/O-bound if traces confirm database/API wait dominates.
- C: Mixed. Separate disk read duration from CPU parse/processing duration.
- D: Do not call this I/O-bound. It is synchronization/lock-bound or contention-bound.
- E: Mixed. Network wait and CPU compression/aggregation both contribute.
- Never attach a fixed label to an entire program; workloads and environments shift bottlenecks.

**Exercise 2:**

- Run 1: 800 / 1,000 = 0.8.
- Run 2: 120 / 1,000 = 0.12.
- Run 3: 1,500 / 1,000 = 1.5.
- Run 1 has the highest CPU ratio of the first two; run 3 has the highest overall.
- Run 2 has a larger non-CPU portion, though it is unknown whether that is network, disk, locks, or queues.
- Run 3 likely sums CPU time across multiple concurrently executing threads.

**Exercise 3:**

- Highest throughput is 8 workers at 360 units/s.
- From 4 to 8: increases by 20 units/s, roughly 5.9%.
- From 8 to 16: drops by 5 units/s, roughly 1.4%.
- If latency matters, 4 workers may be better balanced: throughput is only ~5.6% below peak while p95 latency is much lower.
- Inspect context switches, lock wait, memory bandwidth, queues, and CPU quotas to explain the plateau.

## 24. Reference Answers — Concurrency and Trace Exercises

**Exercise 4:**

- Lowest total time in the table is concurrency 25.
- Concurrency 50 likely overloads the endpoint, causing queueing, rate limits, retries, or connection contention.
- For p95 under 500 ms and 0% error rate, concurrency 10 qualifies in the sample table.
- Do not pick 25 solely for lowest total time; it incurs 1,100 ms p95 and a 4% error rate.
- Inspect server CPU, queues, rate limits, connection counts, server-side latency, and retries.

**Exercise 5:**

- Network receive, database read, and object storage write are I/O phases.
- Decode/transform is a CPU phase.
- Record start/end timestamps per phase with a correlation ID.
- The critical path is the dependency chain governing response time; if phases run sequentially as described, all sit on the completion path.
- If CPU is 70%, profile and optimize transform logic, algorithms, batching, or safe parallelism.
- If I/O is 80%, inspect dependency latency, connection reuse, batching, async I/O, and safe overlap without overloading dependencies.

**Exercise 6:**

- No clear CPU-bound evidence; CPU is low and the pool is full.
- The bottleneck is likely in the database pool/database or upstream queueing.
- Increasing workers causes more requests to contend on connections simultaneously, growing queues and database pressure.
- Inspect pool wait duration, active/idle connections, query latency, queue depth, retries, and database saturation.
- Test reducing concurrency or limiting admission in staging while re-measuring latency and throughput.

**Exercise 7:**

- Hold artifact, file, and configuration fixed.
- Measure wall time, CPU time, disk I/O throughput, read latency, and CPU utilization.
- Compare reading from storage against reading from memory/cache in a controlled setup.
- Repeat runs, isolate warm-up, and log background load.
- Never drop system-wide caches on shared hosts.

**Exercise 8:**

- CPU hotspot: start with CPU sampling/profiling and algorithm inspection.
- Network wait: event traces, dependency latency, connection reuse.
- Lock wait: lock profiling and critical-section analysis.
- CPU saturation: serial fraction, oversubscription, and memory.
- Slow disk read: storage latency, queues, and access patterns.
- Full queue/pool: admission control, pool sizing, and dependency capacity.
- Retry loop: error classification, backoff, and retry budgets.
- Spiking p99: queueing, contention, and rate limits.

**Exercise 9:**

- Total wall time: 1,060 ms.
- Queue wait: 100 ms.
- Database: 300 ms.
- CPU transform: 100 ms.
- Object storage: 500 ms.
- Object storage write is the longest phase.
- Doubling CPU transform speed saves at most 50 ms if everything else stays constant.
- Database and CPU transform can run in parallel only if the transform does not depend on database results and semantics permit; if it depends on database metadata, they must remain sequential.

## 25. Reference Answers — Evidence and Summary Data

**Exercise 10:**

1. Insufficient evidence: low CPU could be due to locks, queues, scheduler, or idleness.
2. Reasonable: trace confirms API wait dominates wall time.
3. False: throughput can hit a ceiling or latency/error rates can degrade.
4. Reasonable: summed CPU time across threads can exceed wall time.
5. Reasonable: one pipeline can contain multiple phases with differing bottlenecks.
6. Reasonable: the page cache can prevent file reads from hitting physical storage.
7. Reasonable: waiting on locks or queues causes low CPU and high latency.

**Section 22 Practice:**

- P1: CPU-bound; profile CPU regions, inspect algorithms and parallelizability.
- P2: I/O-bound per API trace; inspect dependency latency and timeouts.
- P3: Lock/contention-bound; identify lock owners and hold durations.
- P4: Multi-threaded CPU-bound; the process consumes over two CPU-seconds per wall second during the window.
- P5: Mixed; separate disk wait from parse CPU, inspect caching and pipeline overlap.
- P6: Highly likely queue/dependency-bound; 64 workers do not equate to 64 faster requests; inspect admission and pooling.

These classifications are initial hypotheses based on illustrative data. Real measurements still require verifying CPU time scope, thread states, dependency traces, and load conditions.

## 26. Lab Result Recording Template

~~~text
Workload:
  Task name and description.

Artifact and environment:
  Version, runtime, OS, architecture, CPU quota.

Input:
  Dataset, size, operation count.

Configuration:
  Worker count, concurrency, pool size, timeout.

Measurement scope:
  Process / thread / operation.

Results:
  Wall-clock time:
  CPU time:
  CPU utilization:
  Throughput:
  p50 / p95 / p99 latency:
  I/O duration / wait:
  Queue depth:
  Error and retry count:

Classification:
  CPU-bound / I/O-bound / mixed / other bottleneck.

Evidence:
  Profile, trace, log, metric.

Hypothesis:
  Mechanism that could explain the results.

Next experiment:
  Variable to change and predicted outcome.
~~~

Explicitly mark whether figures are directly measured or estimated. Never compare results across different scopes or workloads without stating the differences.

## 27. Common Mistakes

| Mistake | Why it is wrong | Better practice |
| --- | --- | --- |
| Low CPU means I/O-bound | May be waiting on locks, queues, or scheduler | Collect thread states and traces |
| High CPU means useful computation | May be retry loops or busy-waiting | Use CPU profiles to inspect hotspots |
| File reads always mean disk I/O | Data may come from page cache | Document cache state and storage layer |
| Adding workers always cuts elapsed time | Dependencies and CPUs have limits | Benchmark across concurrency levels |
| Measuring only average latency | Tail latency can degrade sharply | Track p50/p95/p99 and error rates |
| Comparing CPU time and wall time across mismatched scopes | Multi-threaded processes sum CPU time | Specify process/thread/operation |
| One benchmark run is enough | Background load and cache cause variance | Warm up, repeat, and report spread |
| Calling all off-CPU time "I/O wait" | Could be lock or scheduler wait | Classify specific wait states |
| Optimizing only the first layer | Bottlenecks can shift to dependencies | Measure end-to-end after every change |

## 28. Practice Principles

1. **Measure before classifying:** use CPU time, wall time, thread states, and traces.
2. **Separate CPU-bound from I/O-bound:** find the workload's actual constraint.
3. **Never infer from CPU utilization alone:** low CPU does not identify the wait cause.
4. **Measure at the right scope:** process, thread, and operation have different semantics.
5. **Keep workloads steady:** hold artifacts, inputs, configs, and background conditions constant.
6. **Vary one variable at a time:** step worker count or concurrency methodically.
7. **Track latency and throughput together:** include p95/p99 and error rates.
8. **Respect dependency capacity:** databases, APIs, disks, and queues all have limits.
9. **Separate I/O wait from lock wait:** apply optimizations matching the actual bottleneck.
10. **Break mixed workloads into phases:** measure each stage along the critical path.
11. **Control benchmarks:** warm up, repeat, and log background load and cache state.
12. **Never apply uncontrolled load:** test only in authorized environments and quotas.
13. **Verify after optimizing:** re-measure end-to-end and verify output correctness.

## 29. Summary

CPU-bound and I/O-bound describe two different types of constraints. CPU-bound work primarily needs compute capacity; I/O-bound work primarily waits for data or completions from external resources. CPU time, wall-clock time, CPU utilization, and traces help distinguish them, though each individual metric has limits.

Scaling workers helps CPU-bound work when independent chunks and spare CPU exist. For I/O-bound work, concurrency overlaps waits while staying within dependency capacity. Mixed workloads must be analyzed phase-by-phase because bottlenecks can shift between CPU, I/O, queues, or locks as conditions change.

## 30. Key Takeaways

Do not classify a workload by task name or a single CPU utilization number. Measure **CPU time, wall-clock time, thread state, I/O duration, throughput, and latency** under consistent conditions. CPU-bound work typically benefits from compute optimization and bounded parallelism; I/O-bound work typically benefits from concurrency, batching, or asynchronous handling while dependencies have headroom.

If CPU is low yet the system is slow, find whether the program is waiting on I/O, locks, queues, or the scheduler. If scaling workers stalls throughput or hurts tail latency, check shared downstream bottlenecks. **Classify with evidence, change one variable at a time, and re-measure end-to-end before concluding an optimization worked.**
