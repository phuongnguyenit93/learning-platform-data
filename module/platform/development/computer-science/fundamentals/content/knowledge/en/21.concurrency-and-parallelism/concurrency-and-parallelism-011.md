# Coordination Overhead, Serial Fractions, and Amdahl's Speedup Limit

A program processing one million records on one core takes 100 seconds. With 8 cores, will it finish in 12.5 seconds? Is a grading app running 16 workers guaranteed to double speed when bumped to 32 workers? When multiple threads increment one counter, why can adding threads make a program **slower**? And why can an algorithm that is 95% parallelizable still never speed up indefinitely as CPUs are added?

Answering these questions requires separating three sources of limits:

1. **Mandatory serial fractions:** steps that must run sequentially or cannot be split.
2. **Coordination overhead:** task creation, work partitioning, communication, synchronization, merging results, and orchestration.
3. **Resource contention and imbalance:** CPU, memory bandwidth, cache, disk, network, locks, or a slow straggler worker.

**Amdahl's law** gives an idealized upper bound on speedup for a problem of **fixed workload**, when a portion of the program remains serial. It is a tool for **reasoning about optimization choices**, not a promise that a formula accurately predicts real execution time.

This lesson belongs to the **Concurrency and Parallelism** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Following the module's approach, learners build computer science foundations through computational thinking, data representation, logic, algorithms, data structures, and complexity, connecting them to operating systems, networking, databases, and practical engineering. Examples use mathematical formulas, tables, diagrams, Python 3.10+, and learning-platform data-processing scenarios.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **concurrency** (interleaved progress) from **parallelism** (simultaneous execution).
2. Define **elapsed time, speedup, efficiency, throughput, latency**, and measurement boundaries.
3. Identify the **serial fraction `s`** and **parallel fraction `p = 1 - s`** in Amdahl's model along with its assumptions.
4. Derive Amdahl's formula, compute speedup at `N` processing units, and evaluate the limit as `N` approaches infinity.
5. Explain **diminishing returns** when adding workers/cores and why speedup is **not necessarily linear**.
6. Estimate an **effective serial fraction** cautiously from measured benchmarks.
7. Analyze **task-creation, scheduling, lock, barrier, communication, reduction, cache, bandwidth, and I/O overhead**.
8. Connect Amdahl to the **work–span model**, critical paths, load imbalance, and task granularity.
9. Distinguish **strong scaling**, **weak scaling**, **Gustafson's view**, and resource-bottleneck models.
10. Design benchmarks with baselines, warm-up, fixed inputs, consistent metrics, and evaluation of parallel slowdowns.
11. Match threads, processes, async I/O, GPUs, and distributed systems to workload characteristics.
12. Propose evidence-backed improvements for grading pipelines, data processing, and loaded services.

## 2. Concurrency Is Not Parallelism

**Concurrency** describes a system where multiple tasks make logical progress over an overlapping interval, potentially **interleaved** on a single core. **Parallelism** describes multiple computations genuinely running **at the exact same time** on multiple execution units.

```text
One CPU core, two tasks interleaved:
Time --->
Core 0:  [AAA][BB][AA][BBB][AAA]

Two CPU cores, tasks executing simultaneously:
Time --->
Core 0:  [AAAAAAAAAAAAAAA]
Core 1:  [BBBBBBBBBBBBBBB]
```

Concurrency structures **control flow and waiting**; parallelism is a property of **physical simultaneous execution**. A single-threaded event loop handles thousands of I/O sockets by interleaving during waits, even while only one CPU-bound Python callback executes at an instant. Conversely, multiple worker processes can genuinely run across separate cores.

### 2.1. Many Workers Do Not Prove Parallelism

A program configured with 32 workers may fail to utilize 32 cores because:

- The machine has only 4 cores or the container hits a CPU quota.
- Workers block on I/O, locks, or a shared queue.
- The runtime limits parallel execution of CPU-bound bytecode across threads.
- Tasks are too tiny to amortize scheduling overhead.
- Most runtime sits inside one serial stage.

**Configured worker count is not the number of independent physical execution units.**

### 2.2. Using Concurrency May Target Goals Other Than CPU Speedup

An HTTP server uses async I/O to avoid blocking while waiting on DBs or sockets; its goal is serving many connections within bounded resources, improving responsiveness or throughput. That differs from **computing a matrix multiplication faster** across multiple cores.

| Goal | Typical Approach | Key Metrics |
| --- | --- | --- |
| Speed up a CPU task | Genuine compute partitioning | Time-to-solution, speedup |
| Serve many I/O connections | Async I/O, bounded concurrency | Throughput, p95/p99 latency |
| Cut dependency wait stalls | Cancel or overlap waits when safe | End-to-end latency |
| Increase batch capacity | Worker pools / processes / GPUs | Total batch time, utilization |
| Preserve safety across concurrent operations | Transactions, locks, queues | Invariants, error rates, recovery |

## 3. Defining Speedup and Efficiency

Holding **the exact same input and valid total work**, measure:

- `T1`: completion time using the single-unit baseline configuration.
- `TN`: completion time using `N` processing units under comparison.

**Speedup**:

\[
S(N)=\frac{T_1}{T_N}.
\]

**Parallel efficiency**:

\[
E(N)=\frac{S(N)}{N}=\frac{T_1}{N T_N}.
\]

In an ideal zero-overhead, perfectly divisible model, `S(N) = N` and `E(N) = 1` (100%).

### 3.1. Basic Example

A computation takes 80 seconds on one unit and 20 seconds on four units:

\[
S(4)=80/20=4,\qquad E(4)=4/4=1.
\]

If four units take 25 seconds:

\[
S(4)=80/25=3.2,\qquad E(4)=3.2/4=0.8.
\]

That gives a **3.2× speedup**, not 4×, at roughly 80% efficiency.

### 3.2. Speedup Below One

If `T1 = 10 s` and `T8 = 13 s`:

\[
S(8)=10/13\approx 0.769.
\]

The program **slowed down** with eight units—known as *parallel slowdown*. Causes include overhead, contention, imbalance, or the parallel version performing extra work.

### 3.3. Never Compare Differing Workloads and Call It Speedup

If a 1-core run processes 1,000 items while an 8-core run processes 8,000 items, the ratio is not **fixed-size workload** speedup. That measures **weak scaling** or throughput scaling and must be reported separately.

## 4. Wall Time, Throughput, and Latency

Three metrics frequently conflated:

| Quantity | Meaning | Example |
| --- | --- | --- |
| **Elapsed time / wall time** | Total time from job start to final completion | Grading a batch takes 12 seconds |
| **Throughput** | Work units completed per second | 300 submissions/sec |
| **Latency** | Wait time experienced by one single request from arrival to reply | p95 latency 800 ms |

Adding workers can increase **throughput** while worsening **per-request latency** as queues, locks, or shared downstream resources saturate.

### 4.1. Example: Higher Throughput Yet Worse Latency

| Configuration | Throughput | p95 Latency | Interpretation |
| --- | --- | --- | --- |
| 2 workers | 100 req/s | 80 ms | Light load |
| 8 workers | 250 req/s | 180 ms | Both throughput and tail latency rise |
| 32 workers | 260 req/s | 1,200 ms | Near saturation and heavy contention |

**Table values are hypothetical illustrations.** Concluding "32 workers is best" solely from peak throughput violates latency SLOs.

### 4.2. Service Rate vs. Queued Work

When producers emit requests faster than consumers finish them over long spans, queues grow. Even with many workers, an unscaled DB or disk bottleneck can dictate final throughput.

To estimate realistic gains, identify **which portion speeds up** and **which portion stays constant or grows heavier**.

## 5. Serial Fraction vs. Parallel Fraction

Suppose a job consists of:

```text
Read configuration (serial)     5 seconds
Process independent chunks     90 seconds
Merge & write output (serial)   5 seconds
-----------------------------------------
Single processing unit        100 seconds
```

If only the 90-second block splits evenly across units while the rest stays **unchanged**, then:

\[
s=\frac{5+5}{100}=0.10,\qquad p=0.90.
\]

Across `N` units, ideal runtime is:

\[
T_N=T_1\left(s+\frac{p}{N}\right).
\]

For `N=10`:

\[
T_{10}=100\left(0.10+\frac{0.90}{10}\right)=19\ \text{seconds}.
\]

Speedup is:

\[
S(10)=\frac{100}{19}\approx 5.263,
\]

not 10.

### 5.1. Serial Work Is More Than Single-Threaded Syntax

Serial bottlenecks arise from:

- Preparing input data before workers start.
- Steps with strict **data dependencies**.
- Reading/writing an exclusive resource when design forbids concurrency.
- A global lock on the hot path.
- Aggregating outputs in a single sequential merge pass.
- Unpartitioned startup initialization or final cleanup.

Conversely, a loop that looks "serial" might still shrink via better algorithms, data structures, or batching—so `s` is not necessarily immutable forever.

### 5.2. Never Estimate `s` by Line Count

If 2% of code lines account for 70% of runtime, optimizing those lines dominates gains. `s` measures **fraction of baseline runtime**, never fraction of source lines, functions, or files.

## 6. Deriving Amdahl's Law

Let:

- `T1`: total runtime on the single-unit baseline.
- `s`: fraction of time spent in the **unaccelerated serial part**, `0 ≤ s ≤ 1`.
- `p = 1 - s`: fraction of time spent in the ideally parallelizable part.
- `N ≥ 1`: effective processing units considered.

Assumptions:

1. Total problem size and inputs stay **fixed**.
2. The serial part takes exact time `sT1` regardless of `N`.
3. The parallel part divides evenly, shrinking from `pT1` to `pT1/N`.
4. Task spawning, communication, locking, contention, imbalance, and cache/memory shifts add zero overhead.
5. Processing units contribute equally across the parallel portion.

Then:

\[
T_N=sT_1+\frac{(1-s)T_1}{N}.
\]

Dividing `T1` by `TN`:

\[
\boxed{S_A(N)=\frac{T_1}{T_N}
=\frac{1}{s+\frac{1-s}{N}}}.
\]

This is **Amdahl's law** for the two-part fixed-workload model.

### 6.1. Equivalent Algebraic Form

Multiplying numerator and denominator by `N`:

\[
S_A(N)=\frac{N}{1+s(N-1)}.
\]

This highlights directly: if `s = 0`, `S_A(N) = N`; if `s > 0`, the denominator grows with `N`, capping speedup.

### 6.2. Boundary Checks

- At `N = 1`: `S_A(1) = 1`.
- At `s = 0`: `S_A(N) = N` in the ideal model.
- At `s = 1`: `S_A(N) = 1` for all `N`.
- For `0 < s < 1` as `N` grows: `S_A(N)` increases with diminishing marginal gains.

These properties hold **within the idealized model**, not as guarantees that every real `N`-worker run beats 1 worker.

## 7. Asymptotic Limit as Units Approach Infinity

When `s > 0`:

\[
\lim_{N\to\infty}S_A(N)
=\frac{1}{s}.
\]

As the parallel part ideally shrinks toward zero, the serial time `sT1` remains as an unbreakable lower bound.

| Serial Fraction `s` | Parallelizable Fraction `p` | Ideal Max Speedup |
| --- | --- | --- |
| 50% | 50% | 2× |
| 20% | 80% | 5× |
| 10% | 90% | 10× |
| 5% | 95% | 20× |
| 2% | 98% | 50× |
| 1% | 99% | 100× |
| 0% | 100% | No finite `1/s` cap in model |

Division by zero at `s=0` never implies 0-second execution on real hardware; it simply states the ideal formula imposes no finite ceiling when *assuming zero serial work and zero overhead*.

### 7.1. The Asymptote Is Not Attained at `N = 1/s`

If `s = 0.05`, the ceiling is 20×. That does **not** mean 20 cores reach 20×:

\[
S_A(20)=\frac{1}{0.05+\frac{0.95}{20}}
\approx 10.256.
\]

Approaching 20× takes vastly larger `N`, while real overhead and resource bottlenecks intervene well before then.

## 8. Amdahl Table: Diminishing Returns from Additional Cores

For `s = 0.10`, ideal values:

| `N` | Relative Time `T_N/T_1` | Speedup `S_A(N)` | Efficiency `E(N)` |
| ---: | ---: | ---: | ---: |
| 1 | 1.00000 | 1.000× | 100.0% |
| 2 | 0.55000 | 1.818× | 90.9% |
| 4 | 0.32500 | 3.077× | 76.9% |
| 8 | 0.21250 | 4.706× | 58.8% |
| 16 | 0.15625 | 6.400× | 40.0% |
| 32 | 0.128125 | 7.805× | 24.4% |
| 64 | 0.1140625 | 8.767× | 13.7% |
| ∞ | 0.10000 | Approaches 10× | Not defined for finite `N` |

These figures are **model calculations**, not live benchmark runs. Observe:

- Jumping from 1 to 2 units yields ~1.818× speedup.
- Doubling from 8 to 16 units raises speedup only from ~4.706× to 6.4×.
- Doubling from 32 to 64 adds little relative improvement.
- Efficiency falls steadily as fixed serial time dominates parallel runtime.

### 8.1. Marginal Return Principle

The marginal gain from adding one more core is:

\[
\Delta S(N)=S_A(N+1)-S_A(N).
\]

Whenever `s > 0`, `ΔS(N)` shrinks as `N` climbs: each extra core buys less speedup for a fixed task.

Thus worker sizing should optimize **latency/throughput targets against resource cost**, rather than aiming for "more is always better."

## 9. Efficiency and Resource Cost

In Amdahl's model:

\[
E_A(N)=\frac{S_A(N)}{N}
=\frac{1}{1+s(N-1)}.
\]

For `s = 0.1`:

- `N = 2`: efficiency ≈ 90.9%.
- `N = 8`: efficiency ≈ 58.8%.
- `N = 32`: efficiency ≈ 24.4%.

Efficiency gauges **how well extra capacity contributes to speeding up this job**, without capturing worker RAM, power, software licensing, networking, or tail latency.

### 9.1. Low Efficiency Is Not Automatically Wrong

For strict deadlines, a team may gladly accept lower efficiency to trim runtime from 30 seconds to 20 seconds. Conversely, overnight batch jobs run on fewer cores to save compute costs.

Decisions balance:

\[
\text{Value of finishing sooner}
\quad \text{vs.}\quad
\text{CPU, RAM, network, and complexity costs}.
\]

No single efficiency percentage is optimal across all applications.

## 10. Estimating Serial Fraction from Measurements

Sometimes `N`, `T1`, and `TN` are measured while `s` is unknown. Assuming the ideal Amdahl curve fits, solve inversely:

\[
S_A(N)=\frac{N}{1+s(N-1)}.
\]

Yielding:

\[
\boxed{s=\frac{\frac{N}{S_A(N)}-1}{N-1}}
\quad\text{for }N>1.
\]

### 10.1. Example

A workload runs 100 seconds on one unit and 25 seconds on four units:

\[
S(4)=100/25=4.
\]

Inverting gives:

\[
s=\frac{4/4-1}{4-1}=0.
\]

That reflects ideal linear scaling. If instead `T4 = 40` seconds:

\[
S(4)=2.5,\qquad
s=\frac{4/2.5-1}{3}=0.20.
\]

### 10.2. Inverted `s` Is Only an "Effective" Fraction

In real benchmarks, locks, cache misses, network delays, and task spawning also depress `S(N)`. Attributing all lost speedup to `s` estimates a **model-effective serial fraction**, **not** literally how much code is inherently sequential.

For example:

```text
Truly sequential code:        4% of T1
Overhead across N workers:   12 seconds
Parallel portion:            uneven work distribution
Measured result:
  speedup falls well below s=0.04 ideal curve.
```

Inverting Amdahl folds multiple bottlenecks into one composite number. Pinpointing root causes requires **profiling and measuring overhead directly**.

### 10.3. Out-of-Range `[0, 1]` Estimates

If a benchmark shows `S(N) > N` (superlinear speedup), the inverse yields `s < 0`. Never claim "negative serial code"—it simply flags that **model assumptions broke** or comparisons differed in cache fit, inputs, or algorithms.

If `S(N) < 1`, the formula yields `s > 1`, indicating **slowdown**, not over 100% serial code.

## 11. Why Ideal Amdahl Is Usually Optimistic

Simple Amdahl ignores parallel execution overhead. In reality:

```text
Total parallel runtime =
    Mandatory serial work
  + Divisible work / effective throughput
  + Task creation & dispatch cost
  + Synchronization, communication & merge cost
  + Contention stalls & load imbalance
  + Other runtime / OS / hardware overhead
```

An extended fixed-workload model referenced to `T1`:

\[
T_N = sT_1+\frac{(1-s)T_1}{N}+O(N),
\]

where `O(N)` is **non-negative extra coordination overhead** in this illustrative model.

Then:

\[
S_{\mathrm{real}}(N)
=\frac{T_1}{sT_1+\frac{(1-s)T_1}{N}+O(N)}
=\frac{1}{s+\frac{1-s}{N}+\frac{O(N)}{T_1}}.
\]

### 11.1. Sample Calculation

Given `T1 = 100` s, `s = 0.1`, `N = 8`:

\[
T_{8,\mathrm{ideal}}=10+90/8=21.25\ \mathrm{s}.
\]

If coordination adds `O(8) = 8` seconds:

\[
T_8=21.25+8=29.25\ \mathrm{s},
\]

\[
S(8)=100/29.25\approx 3.419.
\]

Compared with the ideal `100/21.25 ≈ 4.706`, coordination noticeably trims realized speedup.

### 11.2. Do Not Treat `O(N)` as a Universal Formula

Real overheads vary with:

- `N` and task count.
- Bytes transferred.
- Lock/barrier frequency.
- Cache and NUMA layout.
- OS and runtime specifics.
- Input scale and distribution skew.

Some algorithms scale roughly as `O(N)`, `O(\log N)`, or near constant **within a given design**, yet `O(N)` in the equation above is simply **function notation for overhead**, not a claim of Big-O linear growth in `N`.

### 11.3. Why Can Real Speedup Occasionally Exceed Ideal Models?

Sometimes a parallel version runs **faster than predicted** because the combined dataset fits across `N` cores' caches rather than thrashing one core's cache, or because the algorithm/memory layout changed—violating the constant-work, constant-per-operation-speed assumption.

**Superlinear speedups do occur**, yet warrant inspecting cache fit, NUMA, measurement noise, or differing algorithms/inputs rather than disproving Amdahl within its stated assumptions.

## 12. Taxonomy of Coordination Overheads

Common sources:

| Overhead | Where It Arises | Impact |
| --- | --- | --- |
| **Spawn / setup** | Creating threads/processes, loading modules, opening sockets | Raises startup cost |
| **Scheduling / context switch** | OS/runtime dispatching tasks | CPU overhead and evicted caches |
| **Partitioning** | Splitting inputs and tasks | Copying, routing, metadata |
| **Communication** | Moving data between workers/hosts | Latency, bandwidth, serialization |
| **Synchronization** | Locks, atomics, barriers, conditions | Blocking waits, lost parallelism |
| **Reduction / merge** | Combining partial outputs | Extra time / critical path |
| **Load imbalance** | Uneven work or varying task costs | Fast workers sit idle awaiting slow ones |
| **Contention** | Competing for CPU, cache, RAM, disk, DB | Capped throughput, higher latency |
| **Coordination faults** | Retries, timeouts, cancelled/duplicated tasks | Rework, wasted cycles, correctness bugs |

These costs overlap: lock contention causes context switches, while waiting inflates wall time. When profiling, avoid **double-counting** overlapping counters reported differently across tools.

### 12.1. "Waiting" Still Counts Against Wall Time

A worker blocked at a barrier burns zero CPU cycles yet still extends **job completion time**. Because speedup measures **wall time**, blocked waits directly cap scaling.

## 13. Thread/Process Spawning and Worker Lifecycles

Creating threads or processes incurs:

- Task control structures, stacks, and metadata.
- Runtime setup or module imports.
- Virtual address space / handle / IPC channel allocation.
- Startup and shutdown scheduling/synchronization.

### 13.1. Over-Fine Partitioning Loses to Setup Overhead

Suppose a unit takes 50 microseconds to compute yet 200 microseconds to spawn and coordinate. Spawning a process per item makes overhead **exceed the work itself**.

Multi-second computations easily amortize dispatch overhead. **Task granularity** must comfortably exceed orchestration cost.

### 13.2. Reusable Worker Pools

Rather than spawning/killing processes per item, spawn a fixed worker pool once and dispatch tasks from a queue:

```text
Spawn N workers once
      |
      v
Bounded job queue
      |
      +--> Worker 1: job 1, job 4, job 7...
      +--> Worker 2: job 2, job 5, job 8...
      +--> Worker N: ...
      |
      v
Merge results
```

Pools **amortize startup**, yet still need bounded queues, crash recovery, retries, and resource cleanup.

### 13.3. Pools Do Not Erase IPC Costs

In process pools, sending huge Python objects still incurs pickling/copying or explicit shared memory setup. If a task just adds two integers, IPC dwarfs compute.

Never assume "separate processes = guaranteed CPU speedup" for arbitrary tasks.

## 14. Synchronization: Locks, Atomics, and Barriers

Concurrent mutations to shared mutable data must protect **invariants**, often at a performance cost.

### 14.1. Locks Enforce Mutual Exclusion

```python
import threading


class SafeCounter:
    def __init__(self) -> None:
        self._value = 0
        self._lock = threading.Lock()

    def add(self, amount: int) -> None:
        with self._lock:
            self._value += amount

    def value(self) -> int:
        with self._lock:
            return self._value


counter = SafeCounter()
workers = [
    threading.Thread(target=lambda: [counter.add(1) for _ in range(1_000)])
    for _ in range(4)
]
for worker in workers:
    worker.start()
for worker in workers:
    worker.join()
assert counter.value() == 4_000
```

This guarantees thread-safe increments, **not parallel speedup**. If workers grab a shared lock on virtually every step, the lock turns into a **hot serial bottleneck**.

### 14.2. Algorithmic Restructuring Beats a Global Lock

Summing one million numbers:

- Design A: every worker locks and updates `global_sum` **per element**.
- Design B: each worker accumulates a private `local_sum`, merging once at the end.

Design B drops global coordination from ~**one million** lock operations to **`N` partial-sum additions**—illustrating a core rule:

**Eliminate hot-path coordination points rather than simply adding more workers.**

### 14.3. Barriers

A **barrier** pauses faster workers until all participants arrive. If three workers take 1, 1, and 10 seconds in one phase, fast workers wait 9 seconds:

```text
Worker A: [work 1s][wait 9s] | barrier
Worker B: [work 1s][wait 9s] | barrier
Worker C: [work 10s]        | barrier
```

Barriers may be essential for correctness, yet frequent barriers turn **load imbalance** into system-wide wait latency.

### 14.4. Deadlock and Livelock

- **Deadlock:** cyclic waits stop involved workers permanently.
- **Livelock:** workers keep reacting without making useful progress.
- **Starvation:** one worker repeatedly misses execution opportunities while others run.

These failures collapse speedup toward zero or hang forever. **Amdahl assumes programs terminate correctly**, offering no guarantee against deadlock.

## 15. Communication and Data Distribution

Parallel jobs must ship inputs to workers and gather outputs back.

### 15.1. Data Transfer Is Not Free

Example:

```text
Coordinator holds 2 GiB dataset
     |
     +--> sends 2 GiB to Worker A
     +--> sends 2 GiB to Worker B
     +--> sends 2 GiB to Worker C
     +--> sends 2 GiB to Worker D
```

Broadcasting 2 GiB to every worker saturates memory and network links even when worker math is fast. Partitioning **disjoint slices** or using controlled shared memory avoids redundant transfers.

### 15.2. Latency + Bandwidth Model

Simple estimate for sending an `m`-byte message:

\[
T_{\mathrm{message}}\approx\alpha+\beta m,
\]

where:

- `α` is fixed per-message latency/setup cost.
- `β` is marginal serialization/transmission time per byte.

Splitting transfers into tiny messages inflates total `α`; batching too aggressively raises temporary buffers and batch latency. This idealized equation omits congestion and compute/transfer overlap.

### 15.3. Can Compute and Communication Overlap?

Yes, **when** algorithms, APIs, and hardware support pipelined chunking. Blocking until 100% of data arrives places transfer strictly on the critical path; streaming chunks lets transfer and processing overlap partially.

Never subtract all I/O time magically from wall time just because `async` is used.

## 16. Load Imbalance and the Slowest Worker

Splitting inputs evenly by **item count** when per-item cost varies leaves workers finishing at very different times.

### 16.1. Example

Four workers processing uneven chunks:

```text
Worker A:  2 seconds
Worker B:  2 seconds
Worker C:  2 seconds
Worker D: 14 seconds
```

If all four must finish before merging, the stage takes **at least 14 seconds**, not the 5-second average. Ideal even splitting of 20 work-seconds could finish in 5 seconds; imbalance nearly **triples the critical path**.

### 16.2. Static vs. Dynamic Scheduling

| Strategy | Strengths | Weaknesses |
| --- | --- | --- |
| **Static partition** | Minimal overhead, strong locality when costs match | Suffers badly under skewed costs |
| **Dynamic task queue** | Idle workers pull next task, cutting idle waits | Queue contention and scheduling cost |
| **Work stealing** | Idle workers steal queued work from busy peers | Metadata/sync overhead and lost locality in some cases |
| **Cost-weighted partitioning** | Balances by predicted work cost | Inaccurate estimates still skew |

No balancing strategy wins every workload: dynamic queues add excessive overhead if chunks are tiny.

### 16.3. "Stragglers" in Distributed Clusters

On clusters, one node may drag due to noisy hardware, GC pauses, network jitter, slow disks, or host overload. Speculative execution launches backup replicas for lagging tasks, though that **increases total work**, risks duplicate side effects, and is unsafe for non-idempotent operations.

## 17. Work–Span Model: Total Work and Critical Path

Amdahl's model is clean yet coarse. For a **task dependency DAG**, analyze:

- **Work `W`:** total work units executed sequentially across all nodes once.
- **Span `D`** (*critical path length*): longest dependency path in work units—an **unbreakable runtime lower bound** even with infinite processors.
- **`P`:** available processors.

```mermaid
flowchart LR
    A["Read input: 2"] --> B["Process chunk 1: 6"]
    A --> C["Process chunk 2: 8"]
    A --> D["Process chunk 3: 4"]
    B --> E["Merge: 3"]
    C --> E
    D --> E
```

In this DAG:

- `W = 2 + 6 + 8 + 4 + 3 = 23` work units.
- Critical path passes **Read 2 → Chunk 2 (8) → Merge 3**, so `D = 13`.

With `P` processors, every valid schedule obeys:

\[
\boxed{T_P\ge \max(W/P,\ D)}.
\]

Total work `W` takes at least `W/P` time on `P` units, and **mandatory sequential dependencies take at least `D`**.

### 17.1. Speedup Bound from Work–Span

With unit execution and fixed work `T1 = W`:

\[
S(P)=W/T_P\le\min(P,\ W/D).
\]

`W/D` is called **average parallelism** or **available parallelism** of the DAG: the ceiling imposed by task dependencies regardless of `P`.

Here `W/D = 23/13 ≈ 1.769`. Even on 16 cores, this dependency graph cannot exceed ~1.77× without restructuring the algorithm/dependencies.

### 17.2. Greedy Schedule Upper Bound

Under ideal DAG and zero-overhead work-conserving greedy scheduling assumptions, Brent's theorem / greedy bound gives:

\[
T_P\le W/P+D.
\]

This mathematical bound holds in the idealized work–span model, **not as a latency SLA on real operating systems** with I/O, caches, networks, and heterogeneous nodes.

### 17.3. How Amdahl and Work–Span Relate

Amdahl's serial portion `sT1` traverses every execution path and forms part of **span `D`**; span also captures dependency chains inside seemingly "parallel" DAG stages.

**Adding cores never shortens the critical path; major speedups require shrinking dependencies or redesigning the DAG.**

## 18. Algorithmic Serial Dependencies

Many algorithms inherently encode ordering dependencies for correctness.

### 18.1. Prefix Sum

Given:

```text
Input:  [2, 5, 1, 3]
Prefix: [2, 7, 8, 11]
```

Straightforward sequential implementation:

```python
def prefix_sums(values: list[int]) -> list[int]:
    out: list[int] = []
    acc = 0
    for value in values:
        acc += value
        out.append(acc)
    return out


assert prefix_sums([2, 5, 1, 3]) == [2, 7, 8, 11]
```

Splitting slices naively without propagating carries produces wrong results. Yet **parallel prefix scan** algorithms restructure additions via tree up-sweep and down-sweep phases with completely different work/span tradeoffs—showing "unparallelizable" often describes **one naive implementation**, not **the mathematical problem**.

### 18.2. Data Structures Shape Serial Bottlenecks

Storing all state inside one global dictionary guarded by one global lock creates a huge serial choke point. Sharding into independent partitions, key-level locks, or data-parallel layouts reduces contention when invariants permit.

Such refactoring must still preserve **correctness guarantees**, ensuring concurrent updates to the same student never corrupt grades.

## 19. Task Granularity and Break-Even Coordination Overhead

**Task granularity** is the average size of work dispatched to a worker. Too coarse leaves workers starved; too fine wastes cycles on dispatch overhead.

Given `M` independent sub-tasks each taking `c` compute time and `h` dispatch/collect time on `N` workers, a simple parallel-dispatch cost model yields:

\[
T_N\approx T_{\mathrm{setup}}+\frac{Mc}{N}+\frac{Mh}{N}
+T_{\mathrm{merge}},
\]

**only if** overhead `h` parallelizes across workers proportionally. If a **serial dispatcher** incurs `h` per task, the model becomes:

\[
T_N\gtrsim Mh+\frac{Mc}{N},
\]

plus additional serial setup/merge phases.

### 19.1. Why Where Overhead Sits Changes Scaling

- If overhead **distributes evenly and overlaps**, raising `N` shrinks both `c` and portions of `h`.
- If a **single coordinator** must serialize and enqueue every task, `Mh` sets a hard sequential floor.
- If workers contend on one job-queue lock, wait delays climb under contention.

Knowing "each task costs 1 ms overhead" is insufficient to predict scaling without knowing **where on the critical path** that overhead sits.

### 19.2. Chunking Multiple Items per Task

Suppose per-item compute is 10 µs and per-task dispatch is 100 µs:

| Chunk Size | Compute / Chunk | Dispatch / Chunk | Dispatch / Compute Ratio |
| ---: | ---: | ---: | ---: |
| 1 | 10 µs | 100 µs | 1000% |
| 10 | 100 µs | 100 µs | 100% |
| 100 | 1,000 µs | 100 µs | 10% |
| 1,000 | 10,000 µs | 100 µs | 1% |

Numbers are **model illustrations**. Larger chunks cut dispatch ratio yet worsen **load imbalance and peak memory**—never tune chunk size from one column alone.

### 19.3. Match Chunk Size to Variance

Uniform-cost items favor larger chunks for low dispatch cost; wildly varying item costs favor smaller chunks so idle workers rebalance easily. Optimal granularity trades off **orchestration cost, locality, and tail-worker wait**.

## 20. Contention on Shared Mutable State vs. Correctness

Parallelizable computations still often update **shared counters, caches, or queues**. Requiring locks adds **lock acquisition, contention stalls, and cache coherence traffic**.

### 20.1. One Global Counter Bottleneck

```text
Worker 1: compute -> lock -> counter += 1 -> unlock
Worker 2: compute -> wait lock -> counter += 1 -> unlock
Worker 3: compute -> wait lock -> counter += 1 -> unlock
...
```

When computation is shorter than lock coordination, adding workers simply lengthens the lock queue. A far better pattern:

1. Give each worker a **private local counter**.
2. Compute independently without locking.
3. Combine all `N` partial counters in one final reduction.

### 20.2. Synchronization Is the Price of Invariants

Never "optimize" by dropping locks if races corrupt state. **Redesign data ownership or algorithms** to reduce sharing rather than trading correctness for faster benchmarks.

### 20.3. Lock Contention Differs from Deadlock

- **Contention:** workers compete on a lock yet continue making forward progress.
- **Deadlock:** cyclic dependencies halt progress indefinitely.
- **Starvation:** a task goes unserved despite available work elsewhere.

Contention caps throughput; deadlock can hang forever. Diagnosis and fixes differ completely.

## 21. Cache, Memory Bandwidth, and False Sharing

Even lock-free code shares **memory controllers, cache hierarchies, NUMA interconnects, and RAM bandwidth**.

### 21.1. Memory-Bound Workloads

Adding 1 to array elements streams huge volumes of bytes with negligible ALU math. Once RAM bandwidth saturates, extra cores **cannot pull bytes faster**.

Simple bandwidth lower bound:

\[
T_{\mathrm{memory}}\gtrsim
\frac{\text{Bytes required across the target memory tier}}
{\text{Sustained memory bandwidth}}.
\]

When tier bandwidth fails to scale with `N`, memory-bound workloads hit a **bandwidth ceiling** despite idle ALU units.

### 21.2. Cache Locality

Giving each worker contiguous memory chunks boosts **spatial locality** and cuts scattered misses—though overly large chunks risk load imbalance.

### 21.3. False Sharing

**False sharing** happens when workers modify **logically distinct variables** located on the **same CPU cache line**, forcing hardware cache-coherence traffic to bounce ownership between cores.

```text
Cache line (e.g., 64 bytes, CPU-dependent)
┌──────────────────────────────────┐
│ counter_A │ counter_B │ padding  │
└──────────────────────────────────┘
      ^             ^
   Worker A      Worker B

Distinct variables, shared cache line.
```

This is not a correctness data race if each thread owns its variable cleanly, yet **throughput craters** due to coherence invalidations. Fixes include **padding/alignment or per-thread local storage**.

### 21.4. NUMA

On multi-socket / NUMA servers, accessing local-node RAM outperforms remote-node RAM. Pinning workers away from their memory or letting OS migration bounce threads inflates memory latency and cuts bandwidth.

Optimal worker tuning on large servers accounts for **memory placement** too.

### 21.5. Superlinear Speedup via Caches

A dataset overflowing one core's cache may fit cleanly inside `N` cores' aggregate caches, slashing main-memory misses so **`S(N) > N`**.

There is no magic: the aggregate cache architecture **changed** or wasted I/O disappeared, stepping outside Amdahl's constant-per-operation-speed assumption.

## 22. Parallelizing I/O and Shared Downstream Bottlenecks

Concurrent socket/disk operations overlap wait latency, yet hitting **one saturated disk or DB** hits a hard ceiling.

### 22.1. Two Contrasting Cases

**Case A: Many Independent Remote Network Calls**

```text
Request 1: [wait remote 1 s]
Request 2: [wait remote 1 s]
Request 3: [wait remote 1 s]
Request 4: [wait remote 1 s]
```

Issuing all four concurrently cuts batch time ~4× vs. sequential calls—by **overlapping waiting intervals**, not running 4× faster CPU math.

**Case B: One Database Capped at 100 Transactions/Sec**

Throwing 1,000 tx/sec at that DB does not raise DB capacity to 1,000 tx/sec; queues, lock waits, timeouts, and retries **spike latency** sharply.

### 22.2. Little's Law and In-Flight Concurrency

Under steady state and consistent boundaries:

\[
L=\lambda W,
\]

where `L` is mean in-flight items, `λ` is throughput, and `W` is mean residence time.

If wait time `W` climbs while keeping throughput `λ` fixed, in-flight requests `L` rise—consuming **RAM, file descriptors, and connection pools**.

Little's Law **never promises** raising concurrency boosts `λ` past a saturated dependency.

### 22.3. Match Metrics to Workload Goals

- **I/O batch:** track wall time and effective concurrency.
- **Online service:** track throughput, p95/p99 latency, error rates, and latency budgets.
- **Data pipeline:** track queue pressure, inter-stage bandwidth, backpressure, and bottlenecks.

Never collapse these into an undefined single "speedup" number.

## 23. Pipeline Parallelism and the Slowest Stage Rule

A pipeline `A → B → C` executes different stages on distinct items simultaneously:

```text
Time:        t0     t1     t2     t3     t4
Stage A:     A(1)   A(2)   A(3)   A(4)
Stage B:            B(1)   B(2)   B(3)
Stage C:                   C(1)   C(2)
```

Once filled, stages run concurrently on **different items**, lifting throughput—while **single-item latency** still spans all stages end-to-end.

### 23.1. Throughput Capped by the Bottleneck Stage

In a zero-overhead model handling one item per stage at a time:

- Stage A: 100 items/s.
- Stage B: 40 items/s.
- Stage C: 80 items/s.

Sustainable pipeline throughput **cannot exceed 40 items/s** without scaling Stage B or redesigning.

### 23.2. Why Doubling Stage A Fails

Speeding A from 100 to 200 items/s while B stays at 40 yields zero end-to-end gain—instead flooding queues ahead of B unless backpressure throttles A.

This mirrors Amdahl practically: **optimizing non-bottleneck stages cannot lift system-wide capacity**.

### 23.3. Pipelines Scale Item Throughput, Not Single-Item Compute Splitting

Pipelining runs **across multiple items**, distinct from dividing **one item** internally. When claiming "3× faster," specify **multi-item throughput** vs. **single-item latency**.

## 24. Python: Threads, Processes, GIL, and Async

Choosing a concurrency mechanism in Python depends on **runtime and workload**.

### 24.1. Threads for I/O-Bound Tasks

Multiple threads interleave I/O waits effectively for blocking APIs that release runtime locks or wait in the kernel.

```python
from concurrent.futures import ThreadPoolExecutor
import time


def wait_for_simulated_io(value: int) -> int:
    time.sleep(0.05)  # Simulates wait only; no real network I/O.
    return value * value


def run_thread_example() -> list[int]:
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(wait_for_simulated_io, range(8)))


assert run_thread_example() == [i * i for i in range(8)]
```

This illustrates **structuring independent concurrent waits**—not proof that every live network workflow scales 4×, since `sleep` omits socket/pool contention.

### 24.2. CPU-Bound Threads and the GIL

In standard CPython builds with a **Global Interpreter Lock (GIL)**, multiple threads generally cannot execute pure-Python **CPU-bound bytecode** in parallel across cores. Native libraries can release the GIL, and **free-threaded** Python builds or alternative runtimes behave differently—always tie claims to **exact Python build/version and task type**.

**The GIL never guarantees multi-step business logic is atomic**; explicit synchronization remains mandatory.

### 24.3. Processes for CPU-Bound Work

Multiple Python processes compute across independent cores while paying:

- Process startup and module import costs.
- Data serialization / marshalling.
- IPC or explicit shared memory setup.
- Separate heap memory and platform copy-on-write effects.
- Result gathering and worker failure handling.

For tiny tasks, IPC and startup make process pools **slower than single-process execution**.

### 24.4. Async I/O

`asyncio` multiplexes coroutines **across I/O waits** on one or a few threads. The `async` keyword never turns CPU-bound Python math parallel across cores.

```python
import asyncio


async def one_operation(value: int) -> int:
    await asyncio.sleep(0.05)  # Simulates async I/O.
    return value + 1


async def main() -> list[int]:
    return list(await asyncio.gather(
        *(one_operation(i) for i in range(5))
    ))


assert asyncio.run(main()) == [1, 2, 3, 4, 5]
```

Use `asyncio.run` as an entry point when **no event loop is currently running**; inside notebooks or servers with active loops, schedule onto the existing loop API.

### 24.5. Initial Selection Table

| Workload | Primary Options to Evaluate | Extra Measurements Needed |
| --- | --- | --- |
| Pure-Python CPU-bound | Process pools, better algorithms, vectorization | IPC bytes, transfer cost, startup overhead |
| Blocking I/O APIs | Bounded thread pools | FDs, queue wait, latency, GIL behavior |
| Native async I/O APIs | `asyncio` / event loops | Backpressure, queued task count |
| Native numerical kernels | Vectorized / multi-threaded native libs | Internal threads, RAM bandwidth |
| Cross-machine batches | Distributed worker clusters | Serialization, network shuffles, stragglers |

## 25. GPUs and Hardware Accelerators

GPUs execute thousands of uniform parallel operations cleanly, yet are not universal accelerators:

- **Host ↔ device memory transfer** costs time.
- **Kernel launch**, allocation, and sync add overhead.
- Divergent branches and irregular access hurt SIMD/SIMT efficiency.
- Device VRAM size and bandwidth impose hard caps.
- Kernels often hit memory-bandwidth or occupancy limits.

### 25.1. Applying Amdahl Thinking

Consider a workload profiled as:

```text
10%: CPU data prep and validation
80%: Matrix kernel accelerated on GPU
10%: Result download and aggregation
```

Even making the GPU portion infinitely fast still leaves the other 20%, capping ideal speedup at **5×** before counting transfer overhead.

If copying data to/from VRAM dominates runtime, GPU offloading can run slower end-to-end than staying on CPU.

### 25.2. Data Residency

Chaining multiple consecutive kernels **while keeping tensors on device** eliminates repeated host–device round trips. Copying back and forth every step wastes transfers.

Optimize **end-to-end data pipelines**, not isolated single-kernel speeds.

## 26. Distributed Systems and Network Costs

Scaling across machines unlocks massive aggregate CPU/RAM at the cost of:

- Inter-host network latency and bandwidth.
- Serialization / deserialization.
- Metadata, scheduling, and partitioning.
- Slow stragglers and network partitions.
- Cross-stage barriers.
- Replaying failed worker tasks.

### 26.1. Map–Reduce Conceptually

```text
               Input dataset
               /     |      \
              v      v       v
            Map A  Map B   Map C
              \      |      /
               v     v     v
             Shuffle / partition
                     |
                     v
               Reduce / output
```

Map phases parallelize easily, while **shuffle and reduce** bottleneck on network links, disk I/O, skew, or hot keys.

### 26.2. Data Skew

If 90% of records share one hot key assigned to one reducer, spawning 100 reducers still forces that single reducer to process 90% of data—**load imbalance from input distribution**, not weak hardware.

Mitigations like **pre-aggregation, key salting (when mathematically valid), algorithm shifts, or custom partitioning** require care: non-associative or non-commutative operations break under arbitrary regrouping.

### 26.3. Worker Faults and Correctness

Distributed retry after worker failure risks **duplicate side effects** (e.g., recording grades twice). Require idempotency or transactional writes alongside speedup tuning.

### 26.4. Shared Network Links as Bottlenecks

Streaming 10 GiB from each worker back to one coordinator chokes the coordinator's NIC into a **serial bottleneck**. Pre-aggregate compact summaries on workers whenever semantics permit.

## 27. Strong Scaling vs. Weak Scaling

**Strong scaling:** keep **total problem size fixed**, increase processing units `N`, and measure how runtime decreases.

**Weak scaling:** scale problem size proportionally with `N` so **work per unit stays roughly constant**, measuring stability of runtime / growth of throughput.

### 27.1. Strong Scaling Illustration

```text
Fixed 1,000,000 records:
N = 1, 2, 4, 8, 16
Every configuration processes the exact same 1,000,000 records.
Measure T1, T2, T4, T8, T16.
```

This is **fixed-size Amdahl** territory. As `N` rises, work per worker shrinks while serial fractions and coordination dominate.

### 27.2. Weak Scaling Illustration

```text
N = 1: 100,000 records
N = 2: 200,000 records
N = 4: 400,000 records
N = 8: 800,000 records
```

Steady elapsed time indicates **strong weak scaling**: handling proportionally bigger datasets in equal wall time.

Never call `T(100,000, 1) / T(800,000, 8)` strong-scaling speedup because total work changed.

### 27.3. Gustafson's Law: Larger Problems on More Processors

Normalizing **runtime of the scaled problem on `N` processors**, let `s'` be the serial fraction observed during that parallel run. **Gustafson's scaled speedup** is:

\[
\boxed{S_G(N)=s'+N(1-s')=N-s'(N-1)}.
\]

Key contrast with Amdahl:

- Amdahl holds **problem work fixed** and watches runtime drop.
- Gustafson **scales the problem** alongside extra hardware so parallel work grows with `N`.

Neither law contradicts the other—they answer **different questions**.

### 27.4. Gustafson Example

At `N = 16` with `s' = 0.05`:

\[
S_G(16)=16-0.05(15)=15.25.
\]

This represents **scaled speedup under Gustafson's model**, not a promise that a fixed small job runs 15.25× faster. Note that `s'` must be measured on the **scaled configuration and workload**.

### 27.5. Picking the Right Model for the Question

| Question | Preferred Model |
| --- | --- |
| How much faster does one fixed job finish with more cores? | Amdahl, strong scaling |
| Can more workers process larger datasets in the same time? | Weak scaling, Gustafson |
| Which dependency paths bound DAG runtime? | Work–span |
| How long does shipping `m` bytes across nodes take? | Communication models and profiling |
| What happens as services saturate a DB or disk? | Queueing theory, throughput, bottleneck analysis |

## 28. Generalized Amdahl for a `k`-Fold Component Speedup

Not every optimization adds `N` cores to a parallel block. Optimizing **one component costing fraction `p`** of original time by factor `k`, while `1 - p` stays unchanged, yields overall speedup:

\[
\boxed{S_{\mathrm{improve}}=\frac{1}{(1-p)+p/k}}.
\]

This is Amdahl applied to **targeted component optimization**.

### 28.1. Picking Where to Optimize

Suppose a program spends:

```text
Parsing inputs:     20%
Core computation:   70%
Writing outputs:    10%
```

Speeding parsing up **10×** alone:

\[
S=\frac{1}{0.8+0.2/10}
=\frac{1}{0.82}\approx 1.220.
\]

Speeding core computation up **2×** alone:

\[
S=\frac{1}{0.3+0.7/2}
=\frac{1}{0.65}\approx 1.538.
\]

Making the 70% phase merely **2×** faster outperforms optimizing the 20% phase **10×**.

### 28.2. Multi-Phase Version

If `T1` splits across phases `f_i` (`Σ f_i = 1`), sped up by `k_i` with new coordination cost `O`:

\[
T_{\mathrm{new}}
=T_1\sum_i \frac{f_i}{k_i}+O,
\qquad
S=\frac{1}{\sum_i f_i/k_i+O/T_1}.
\]

This additive model holds **only when phases are non-overlapping under the measurement boundary and preserve assumptions**. Overlapping stages require pipeline/DAG modeling.

### 28.3. Optimize the Hot Path, Not the Easy Path

Making a function 100× faster when it consumes 0.1% of runtime barely moves the needle—even eliminating it entirely saves 0.1%. **Profile before optimizing** to focus on what governs end-to-end runtime.

## 29. When Overhead Grows with `N`, Optimal Workers Can Be Finite

Ideal Amdahl approaches an asymptote monotonically as `N` grows. In real systems, extra workers add overhead that can eventually dominate.

Consider an illustrative function:

\[
T_N=10+\frac{90}{N}+0.4(N-1),
\]

in seconds for positive integer workers `N`, with 10 s serial time, 90 s divisible work, and 0.4 s extra coordination overhead per added worker. This is a **hypothetical teaching formula**, not a universal OS law.

### 29.1. Sample Table

| Workers `N` | Serial | Ideal Parallel | Overhead | Total Time |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 10 s | 90 s | 0 s | 100 s |
| 2 | 10 s | 45 s | 0.4 s | 55.4 s |
| 4 | 10 s | 22.5 s | 1.2 s | 33.7 s |
| 8 | 10 s | 11.25 s | 2.8 s | 24.05 s |
| 15 | 10 s | 6 s | 5.6 s | 21.6 s |
| 16 | 10 s | 5.625 s | 6 s | 21.625 s |
| 32 | 10 s | 2.8125 s | 12.4 s | 25.2125 s |
| 64 | 10 s | 1.40625 s | 25.2 s | 36.60625 s |

Here 15 workers beat 32 and 64 workers because **rising overhead outweighs further division gains**.

### 29.2. Continuous Optimum

Treating `N` temporarily as a positive real variable:

\[
\frac{dT_N}{dN}=-\frac{90}{N^2}+0.4.
\]

Setting derivative to 0:

\[
N^2=\frac{90}{0.4}=225,\qquad N=15.
\]

Since the second derivative `180/N³ > 0` for `N > 0`, this is a global minimum. Checking integer neighbors 14, 15, and 16 confirms `N = 15` minimizes runtime in this model.

### 29.3. Real-World Optima

Do not hardcode 15 anywhere else. Real overheads are **non-linear** with sharp knees at NUMA boundaries, CPU quotas, socket counts, I/O pools, and memory bandwidth ceilings. Use models to **form hypotheses**, then benchmark across candidate worker counts.

## 30. Python: Reproducibly Computing Amdahl Tables

These pure helpers compute idealized Amdahl values without spawning workers:

```python
import math


def amdahl_speedup(serial_fraction: float, workers: int) -> float:
    if not 0.0 <= serial_fraction <= 1.0:
        raise ValueError("serial_fraction must lie in [0, 1]")
    if workers < 1:
        raise ValueError("workers must be >= 1")
    return 1.0 / (
        serial_fraction + (1.0 - serial_fraction) / workers
    )


def amdahl_efficiency(serial_fraction: float, workers: int) -> float:
    return amdahl_speedup(serial_fraction, workers) / workers


def amdahl_limit(serial_fraction: float) -> float:
    if not 0.0 <= serial_fraction <= 1.0:
        raise ValueError("serial_fraction must lie in [0, 1]")
    return math.inf if serial_fraction == 0 else 1.0 / serial_fraction


assert amdahl_speedup(0.1, 1) == 1.0
assert math.isclose(amdahl_speedup(0.1, 8), 4.705882352941177)
assert math.isclose(amdahl_efficiency(0.1, 8), 0.5882352941176471)
assert amdahl_limit(0.1) == 10.0
assert math.isinf(amdahl_limit(0))
```

### 30.1. Printing a Theoretical Scaling Table

```python
def show_table(serial_fraction: float) -> None:
    print(f"s = {serial_fraction:.2f}")
    print(f"{'N':>4} {'speedup':>12} {'efficiency':>12}")
    for workers in (1, 2, 4, 8, 16, 32, 64):
        speedup = amdahl_speedup(serial_fraction, workers)
        efficiency = amdahl_efficiency(serial_fraction, workers)
        print(f"{workers:4d} {speedup:12.3f} {efficiency:12.1%}")


show_table(0.10)
```

Outputs reflect **the ideal Amdahl curve**. Notice how trimming `s` from `0.10` to `0.01` dramatically transforms large-`N` scaling.

### 30.2. Inverting Measured Speedup to Effective `s`

```python
def effective_serial_fraction(speedup: float, workers: int) -> float:
    if workers <= 1:
        raise ValueError("At least 2 units are required to estimate s")
    if speedup <= 0 or not math.isfinite(speedup):
        raise ValueError("speedup must be finite and positive")
    return (workers / speedup - 1.0) / (workers - 1.0)


assert math.isclose(effective_serial_fraction(2.5, 4), 0.2)
assert math.isclose(effective_serial_fraction(4.0, 4), 0.0)
```

**Warning:** this computes **model-effective `s`**, not actual serial source code share. Values outside `[0, 1]` show real behavior stepped outside Amdahl's ideal assumptions.

### 30.3. Modeling Explicit Extra Overhead

```python
def modeled_time(
    baseline_seconds: float,
    serial_fraction: float,
    workers: int,
    extra_overhead_seconds: float = 0.0,
) -> float:
    if baseline_seconds <= 0 or not math.isfinite(baseline_seconds):
        raise ValueError("baseline must be finite and positive")
    if extra_overhead_seconds < 0:
        raise ValueError("overhead must be non-negative in this model")
    speedup_ideal = amdahl_speedup(serial_fraction, workers)
    return baseline_seconds / speedup_ideal + extra_overhead_seconds


assert math.isclose(modeled_time(100, 0.1, 8, 8), 29.25)
```

Extra overhead must come from **assumptions or empirical profiling**; it cannot be guessed purely from worker count.

## 31. Designing Practical Benchmarks

Reliable benchmarks answer: **"Did we measure identical work, and did it produce completely valid outputs?"**

### 31.1. Fix One Speedup Definition

For strong scaling:

\[
S_{\mathrm{measured}}(N)
=\frac{\operatorname{time}(\text{same workload},1)}
{\operatorname{time}(\text{same workload},N)}.
\]

Integrity rules:

- Inputs and verified business results must match identically.
- Never omit records or validation in parallel runs.
- Await full worker completion—never stop the clock after merely submitting jobs.
- Include work splitting, result merging, and required cleanup.

### 31.2. Standard Measurement Protocol

1. **Define the workload:** inputs, `n`, algorithm, output checksum, error handling.
2. **Define environment:** worker/core counts, runtime build, CPU affinity, quotas, RAM, storage.
3. **Controlled warm-up:** warm caches/JIT/imports explicitly and record whether warm-up is excluded.
4. **Pick right timer:** `time.perf_counter()` for wall time, plus profilers when diagnosing.
5. **Repeat trials:** report median and dispersion under consistent conditions.
6. **Monitor system health:** CPU% / throttling, RAM, queues, lock waits, I/O.
7. **Verify correctness:** assert exact output, zero races, zero dropped items or swallowed errors.
8. **Compute speedup & efficiency:** against one shared baseline.
9. **Sweep `N`:** e.g., 1, 2, 4, 8, 16, 32 within hardware limits.
10. **Explain knees:** analyze why scaling bends rather than reporting only the fastest row.

### 31.3. Helper Timing Synchronous Runs

```python
from statistics import median
from time import perf_counter
from collections.abc import Callable


def measure_runs(action: Callable[[], object], repeats: int = 7) -> list[float]:
    if repeats <= 0:
        raise ValueError("repeats must be positive")
    samples: list[float] = []
    for _ in range(repeats):
        start = perf_counter()
        action()
        samples.append(perf_counter() - start)
    return samples


def summarize(samples: list[float]) -> float:
    if not samples:
        raise ValueError("Need at least one sample")
    return median(samples)


measurements = measure_runs(lambda: sum(range(10_000)))
assert len(measurements) == 7
assert all(sample >= 0 for sample in measurements)
print("Median elapsed seconds:", summarize(measurements))
```

This demonstrates measurement methodology, **not a multi-core benchmark**. `measure_runs` assumes `action` needs no state reset between runs; side-effecting jobs need fresh state/processes per trial.

### 31.4. Never Benchmark Future Submission Alone

Invalid scope:

```python
# WRONG if measuring total execution time:
# start = perf_counter()
# futures = [executor.submit(work, x) for x in inputs]
# elapsed = perf_counter() - start
# "elapsed" only timed job submission, not completion.
```

Valid end-to-end timing **awaits all Futures/results**, collects outputs, and handles worker exceptions before stopping the timer.

### 31.5. Watch Out for Nested Parallelism

An 8-process pool where each worker invokes a linear algebra library spawning 8 internal threads launches **up to 64 active compute threads** fighting over 8 cores, causing oversubscription slowdowns.

Inspect **actual thread counts and native library env settings**, not merely `max_workers=8`.

### 31.6. Control Cache and Input State

If Run 1 reads cold disk while Run 2 hits warm OS page cache, apparent speedup measures **cache warming**, not parallelism. Isolate cold vs. warm runs intentionally.

### 31.7. Never Claim Victory from One Sample

Noise sources include OS scheduling, frequency scaling, GC pauses, background I/O, antivirus, and thermal throttling. Report medians alongside dispersion/percentiles (or confidence intervals), never cherry-picked best runs.

## 32. Sample Speedup Report Table

| `N` | Median Time (s) | Speedup vs. `N=1` | Efficiency | CPU Throttled? | Notes |
| ---: | ---: | ---: | ---: | --- | --- |
| 1 | 100.0 | 1.00× | 100.0% | No | Baseline |
| 2 | 55.0 | 1.82× | 90.9% | No | Two chunks |
| 4 | 32.0 | 3.13× | 78.1% | No | IPC visible |
| 8 | 22.0 | 4.55× | 56.8% | No | Near memory saturation |
| 16 | 25.0 | 4.00× | 25.0% | Yes | Likely oversubscription / throttling |

**Hypothetical reporting example only**, not real system telemetry. Speedup divides against the 100-second baseline; `100/32 = 3.125` rounds to `3.13×`.

### 32.1. Reading the Table

- From 1 to 8 workers, runtime drops sharply even as efficiency declines.
- From 8 to 16 workers, runtime **increases**—pointing to throttling, memory bandwidth, locks, scheduler overhead, or oversubscription.
- "CPU Throttled?" is one clue among many; confirm root cause via profiling.

### 32.2. When Input Sizes Differ

Never present differing input counts per row in this strong-scaling table unless explicitly reframing as **weak scaling** or **normalized throughput**.

## 33. Evaluating Overhead via Empirical Residuals

Suppose independent profiling measured baseline serial fraction `s = 0.08` and `T1 = 200 s`. Ideal Amdahl prediction for `N` workers is:

\[
T_{A}(N)=200\left(0.08+\frac{0.92}{N}\right).
\]

Define the **model residual**:

\[
R(N)=T_{\mathrm{measured}}(N)-T_A(N).
\]

### 33.1. Residuals Guide Investigation

| `N` | Ideal Amdahl (s) | Hypothetical Measured (s) | Residual (s) |
| ---: | ---: | ---: | ---: |
| 2 | 108 | 112 | +4 |
| 4 | 62 | 70 | +8 |
| 8 | 39 | 53 | +14 |
| 16 | 27.5 | 54 | +26.5 |

Growing residuals as `N` scales signal increasing overhead, contention, partitioning flaws, or broken per-unit throughput assumptions.

### 33.2. Residuals Do Not Equal "Lock Wait Time" Directly

Residuals lump together:

- Synchronization, IPC, caches, NUMA.
- Load imbalance.
- Unmatched benchmark workloads.
- Algorithmic/allocation/GC shifts.
- CPU frequency/quota shifts across configs.

Separate causes by measuring **lock waits, CPU cycles, IPC bytes, cache misses, memory bandwidth, worker skew, and queue lag** with dedicated tools.

### 33.3. Negative Residuals

If `T_measured < T_A`, look for improved cache fit, reduced real work, unwarmed baseline, or measurement bias—never call negative residuals "negative physical overhead."

## 34. Case Study: Practical Grading on a Learning Platform

A platform must grade **20,000 submissions** in a batch:

```text
Load submission manifest
     |
     v
Verify config & load test suites
     |
     v
Grade each submission independently (parallelizable)
     |
     v
Aggregate scores, compute stats, write DB
     |
     v
Send notifications
```

### 34.1. Baseline Profiling and Phase Breakdown

Single-process breakdown:

| Phase | Duration |
| --- | ---: |
| Startup / config load | 10 s |
| Submission grading | 160 s |
| Result aggregation / export | 20 s |
| DB commit & finalization | 10 s |
| **Total** | **200 s** |

If only the 160-second grading block splits evenly:

\[
s=\frac{10+20+10}{200}=0.20.
\]

Ideal ceiling:

\[
S_{\max}=1/s=5.
\]

At 8 workers:

\[
T_{8,\mathrm{ideal}}=40+160/8=60\ \mathrm{s},
\quad S_A(8)=200/60\approx 3.333.
\]

### 34.2. Adding Realistic Coordination Costs

Suppose with 8 workers:

- 15 s distributing inputs, spinning up worker environments, and shipping outputs.
- 8 s barrier wait caused by a few harder submissions.
- 12 s miscellaneous validation, coordination, and I/O overhead.

Assuming these do **not overlap** the 60-second model time:

\[
T_8=60+15+8+12=95\ \mathrm{s},
\quad S(8)=200/95\approx 2.105.
\]

**Hypothetical non-overlapping illustration.** Any overlap between coordination and compute must be measured rather than added rigidly.

### 34.3. Scaling Workers Alone Can Choke the DB

If every worker hits the DB after **every single test case**, the DB turns into the serial critical path. Better design:

1. Workers evaluate test cases locally in private state.
2. Emit **compact** result records back.
3. Writers persist via **bounded batches/transactions**.
4. Key commits with **idempotency keys** so retries never double-score.
5. Confirm student completion only past published commit boundaries.

This trims DB round-trips while keeping batch sizes bounded to avoid memory spikes or overly long locks.

### 34.4. Deadlines and Fault Recovery

A student submission can **infinite-loop or burn excessive RAM/CPU**. Grading workers must enforce:

- Sandboxed CPU time, wall time, and RAM limits.
- Reliable termination of timed-out jobs.
- Durable job checkpoints for worker-crash retries.
- Isolation preventing untrusted student code from touching host secrets.
- Clear distinction between **wrong answer, grading timeout, and infra failure**.

Here Amdahl connects **performance** to **correctness, security, and resource bounds**: fast parallel grading is worthless if it leaks data or loses grades.

### 34.5. Optimizing the Serial Fraction

If aggregation/commit shrinks from 30 s down to 10 s while startup stays 10 s and grading stays 160 s:

\[
T'_1=10+160+10=180\ \mathrm{s}.
\]

New Amdahl ceiling:

\[
S'_{\max}=180/(10+10)=9.
\]

**Takeaway:** trimming serial stages **lifts the maximum speedup ceiling** dramatically compared with merely adding workers to the old layout—always verify gains via **absolute wall time**, not solely normalized speedup ratios.

## 35. Case Study: Locating Bottlenecks in a Concurrent Web Service

An API serving lesson content executes:

```text
Receive request -> authenticate -> query DB -> format response
```

Under high load:

| Layer | Symptom | Will Adding Workers Help? |
| --- | --- | --- |
| App CPU | CPUs pegged parsing/serializing | Possibly, if core/quota headroom exists and work divides |
| DB pool | Long waits leasing connections | Adding workers often worsens contention |
| DB query | Missing indexes, slow scans | Query/index optimization matters far more |
| Sockets | Exhausted FDs or ephemeral ports | Fix pooling, lifecycles, and connection limits |
| Memory | Per-request buffers balloon with concurrency | Lower concurrency, stream payloads |
| Locks | Global mutex blocking cache | Reduce sharing / redesign data access |

### 35.1. Do Not Equate "Requests/Sec" with Single-Request Speedup

Raising workers from 4 to 8 might lift throughput 1.5× while tripling p99 latency. You cannot simply call the system "1.5× faster" across all goals: it serves **more req/s** while **slowest requests get much worse**.

### 35.2. Excess Workers Inflate Queueing

Once the DB hits max throughput, letting more workers submit concurrent queries raises **`W`** in `L = λW`, expanding in-flight requests, RAM, and open sockets—producing apparent OOM crashes whose true root cause is **DB saturation**.

### 35.3. Decision Process

1. Measure throughput and p95/p99 latency across candidate worker counts.
2. Check actual CPU usage, quotas, lock waits, and DB pool waits.
3. Track queue depth and failure/retry rates.
4. Fix the bottleneck stage or apply backpressure.
5. Add workers only when **real downstream headroom exists** and end-to-end SLOs improve.

## 36. Practice Exercises with Solutions

### Exercise 1 — Concurrency vs. Parallelism

**Prompt:** A single-threaded event loop serves 1,000 sockets by switching tasks during I/O waits. Must 1,000 Python CPU execution blocks run at the exact same instant?

**Solution:** No. It achieves **concurrency** via interleaved waiting without guaranteeing multi-core CPU **parallelism**. One single-threaded event loop executes at most one Python callback at a time.

### Exercise 2 — Speedup and Efficiency

**Prompt:** A task runs 120 seconds on one unit and 40 seconds on 6 units. Compute speedup and efficiency.

**Solution:**

\[
S(6)=120/40=3,\qquad E(6)=3/6=0.5.
\]

Speedup is 3×; efficiency is 50%.

### Exercise 3 — Slowdown

**Prompt:** A job runs 8 seconds on one core and 12 seconds across 8 workers. What is speedup?

**Solution:** `S(8) = 8/12 ≈ 0.667`. Since `S < 1`, eight workers ran **slower**, indicating overhead or contention (profiling is needed to isolate the specific cause).

### Exercise 4 — Amdahl with 20% Serial

**Prompt:** `s = 0.20`, `N = 8`. Ideal speedup?

**Solution:**

\[
S_A(8)=\frac{1}{0.2+0.8/8}
=\frac{1}{0.3}\approx 3.333.
\]

Far below 8× because 20% remains unaccelerated.

### Exercise 5 — Asymptotic Cap

**Prompt:** With `s = 0.05` and infinite cores, what is Amdahl's max speedup?

**Solution:** `1/0.05 = 20×`, constrained by the remaining serial 5%.

### Exercise 6 — Four-Core Runtime

**Prompt:** `T1 = 100 s`, `s = 0.10`, `N = 4`, ignoring overhead. Find `T4`.

**Solution:** `T4 = 100(0.1 + 0.9/4) = 32.5 s`; speedup `100/32.5 ≈ 3.077×`.

### Exercise 7 — Not Reaching the Ceiling at `N = 1/s`

**Prompt:** `s = 0.05`, `N = 20`. Why isn't speedup 20×?

**Solution:** `S_A(20) = 1/(0.05 + 0.95/20) ≈ 10.256×`. 20× is the **asymptote as `N → ∞`**, not the value at `N = 20`.

### Exercise 8 — Model Efficiency

**Prompt:** For `s = 0.1` and `N = 16`, compute ideal efficiency.

**Solution:** `S_A(16) = 6.4`, so `E(16) = 6.4/16 = 0.4 = 40%`.

### Exercise 9 — Inverting Serial Fraction

**Prompt:** Running 1 unit takes 100 seconds; 4 units take 40 seconds. Use Amdahl's inverse to estimate `s`.

**Solution:** `S(4) = 2.5`; `s = (4/2.5 - 1)/(4 - 1) = 0.2`. This is an **effective model serial fraction**, likely absorbing real runtime overhead.

### Exercise 10 — Another Measurement

**Prompt:** `T1 = 100 s`, `T8 = 30 s`. Estimate `s_eff` via Amdahl.

**Solution:** `S(8) = 10/3 ≈ 3.333`; `s_eff = (8/(10/3) - 1)/7 = (2.4 - 1)/7 = 0.2`.

### Exercise 11 — Superlinear Speedup

**Prompt:** A job runs 100 s on 1 core and 20 s on 4 cores. What does Amdahl inversion yield for `s`, and how should you interpret it?

**Solution:** `S = 5 > 4`; `s = (4/5 - 1)/3 ≈ -0.0667`. Negative serial fractions do not exist: **the ideal model assumptions broke**. Inspect cache effects, inputs, algorithms, warm-up, or noise.

### Exercise 12 — Component Optimization

**Prompt:** One component takes 70% of runtime and improves 2× while the rest stays fixed. Overall speedup?

**Solution:** `S = 1/(0.3 + 0.7/2) = 1/0.65 ≈ 1.538×`.

### Exercise 13 — Multi-Phase Improvements

**Prompt:** Phase A takes 20% and speeds up 5×; Phase B takes 80% and speeds up 2×. Ignore overhead. Overall speedup?

**Solution:** `T_new/T1 = 0.2/5 + 0.8/2 = 0.04 + 0.4 = 0.44`; `S = 1/0.44 ≈ 2.273×`.

### Exercise 14 — Coordination Cost

**Prompt:** `T1 = 100 s`, `s = 0.1`, `N = 8`, plus 8 s non-overlapping overhead. Find total time and speedup.

**Solution:** `T_A = 10 + 90/8 = 21.25 s`. `T8 = 29.25 s`; `S ≈ 3.419×`.

### Exercise 15 — Observed Residual

**Prompt:** `T1 = 100 s`, `s = 0.1`, `N = 4`, measured time 40 s. What is the Amdahl residual?

**Solution:** `T_A = 32.5 s`; `R = 40 - 32.5 = +7.5 s`. Positive residual signals unmodeled overhead or broken assumptions, **without proving all 7.5 s came from lock waits**.

### Exercise 16 — Tiny Tasks

**Prompt:** Tasks compute for 10 µs while dispatching takes 100 µs in the same model. What multiple of compute is dispatch overhead?

**Solution:** `100/10 = 10×` (1000%). **Batch chunks** or reduce dispatch overhead.

### Exercise 17 — Barriers

**Prompt:** Four workers run a phase taking 2, 2, 2, and 14 seconds before meeting at a barrier. At least how long does the stage take?

**Solution:** At least **14 seconds** starting together; three workers wait ~12 seconds. **Mean worker time never sets barrier completion time.**

### Exercise 18 — Work–Span

**Prompt:** A DAG has `W = 23`, `D = 13`, and `P = 4`. Give time lower bound and speedup upper bound.

**Solution:**

\[
T_4\ge\max(23/4,13)=13,\qquad S_4\le 23/13\approx 1.769.
\]

The dependency critical path caps speedup before core count becomes limiting.

### Exercise 19 — Available Parallelism

**Prompt:** A DAG has `W = 120`, `D = 20`. Even with 1,000 cores, what is max speedup in the work–span model?

**Solution:** `W/D = 120/20 = 6×` holding work and graph fixed. Extra cores cannot shorten `D`.

### Exercise 20 — Pipeline Throughput

**Prompt:** Three stages A, B, C sustain 60, 20, and 40 items/sec respectively. Ignoring overhead, what is max sustainable throughput?

**Solution:** `min(60, 20, 40) = 20` items/sec. Raising A from 60 to 120 adds nothing while B stays at 20.

### Exercise 21 — Strong or Weak Scaling?

**Prompt:** 1 core processes 100k items; 8 cores also process 100k items. Strong or weak scaling?

**Solution:** **Strong scaling**, because total work stayed constant as cores increased.

### Exercise 22 — Weak Scaling

**Prompt:** Across 1, 2, 4, 8 workers, input sizes are 100k, 200k, 400k, 800k and runtimes match closely. What can you conclude?

**Solution:** **Good weak scaling** across tested sizes, maintaining steady runtime as workload scales with capacity. Do not report runtime ratios across differing inputs as strong-scaling speedup.

### Exercise 23 — Gustafson

**Prompt:** `N = 16`, `s' = 0.05` in Gustafson's model. Compute scaled speedup.

**Solution:** `S_G(16) = 16 - 0.05(15) = 15.25`. This applies to scaled problems, not fixed-size workloads shrinking 15.25×.

### Exercise 24 — Python GIL

**Prompt:** Under standard CPython with a GIL, does increasing threads from 1 to 8 on a pure-Python CPU loop speed it up 8×?

**Solution:** **No.** The GIL and scheduling overhead prevent pure-Python CPU bytecode from scaling across cores this way. Evaluate processes, GIL-releasing native libs, or algorithms, benchmarking on target Python builds.

### Exercise 25 — GPU

**Prompt:** 80% of runtime moves to GPU and hypothetically becomes instantaneous while 20% stays unchanged. Max speedup?

**Solution:** `1/0.2 = 5×`, before counting host↔device transfer and kernel-launch overhead.

### Exercise 26 — False Sharing

**Prompt:** Two workers increment distinct variables `counter_A` and `counter_B` with zero data races yet slow down across two cores. Likely cache-layer cause?

**Solution:** **False sharing**: both variables sit on one cache line, causing inter-core coherence invalidations. Fix with padding/alignment or thread-local variables and confirm with cache-coherence profiling.

### Exercise 27 — Nested Parallelism

**Prompt:** An 8-process pool has each worker call a matrix library spawning 8 threads on an 8-core machine. What happens?

**Solution:** ~**64 compute threads** thrash 8 cores, suffering oversubscription, context switches, and cache/bandwidth contention. Cap internal threads / pool workers and benchmark.

### Exercise 28 — DB Bottleneck

**Prompt:** Web workers quadruple while the DB is already saturated at 100 tx/sec. Will end-to-end throughput quadruple?

**Solution:** No. The DB stays the **bottleneck**, spiking queues and latency. Optimize queries, batch round-trips, shed load, or scale the DB tier.

### Exercise 29 — Benchmarking Submission Instead of Completion

**Prompt:** Someone times only creating `futures = [pool.submit(...)]` and claims 1 million tasks ran in 10 ms. What went wrong?

**Solution:** They timed **submission/queueing only**, without awaiting execution, verifying results, merging outputs, or catching exceptions.

### Exercise 30 — Optimal Workers Under Linear Overhead

**Prompt:** `T_N = 10 + 90/N + 0.4(N - 1)` for positive `N`. Approximate continuous optimum `N`.

**Solution:** `dT/dN = -90/N² + 0.4 = 0 ⇒ N = 15`. Check adjacent integers; `N = 15` minimizes this **specific model**, not arbitrary real systems.

### Exercise 31 — Optimizing the Critical Path

**Prompt:** Choose between investigating doubling workers while blocked behind an exclusive 40-second merge step vs. cutting that merge step to 10 seconds. Which first?

**Solution:** Profile to confirm, yet the exclusive 40-second merge sits directly on the **critical path**. Cutting it raises speedup bounds sharply, whereas more workers never shrink that 40 seconds—prioritize reducing coordination/merge time.

### Exercise 32 — Never Trade Correctness for Speedup

**Prompt:** Removing a mutex doubles throughput while submission counts randomly undercount by 1–2%. Is this a valid optimization?

**Solution:** **No.** Broken outputs invalidate comparisons. Use correct techniques such as per-worker local aggregation, properly scoped atomics/locks, or transactions.

### Exercise 33 — Memory Bandwidth Wall

**Prompt:** Throughput climbs cleanly up to 8 cores then plateaus while memory bandwidth hits 100%. Explain.

**Solution:** The job is **memory-bandwidth-bound** across shared DRAM controllers; extra cores cannot fetch memory faster. Improve cache blocking, locality, and data layouts instead.

### Exercise 34 — Message Transfer Time

**Prompt:** Using `T_msg = α + βm` with `α = 2 ms`, `β = 1 µs/KiB`, and `m = 1000 KiB`, estimate transfer time.

**Solution:** `βm = 1000 µs = 1 ms`; `T_msg ≈ 2 + 1 = 3 ms` in the simple model ignoring congestion and overlap.

### Exercise 35 — Throughput Up, Tail Latency Wrecked

**Prompt:** Moving from 8 to 32 workers lifts throughput 250→260 req/s while p95 latency climbs 100→900 ms. Is 32 workers "strictly better"?

**Solution:** **No.** Throughput rose 4% at a 9× latency penalty. Evaluate against SLOs, inspect queues/contention/bottlenecks, and compare multiple metrics together.

## 37. Common Mistakes Applying Amdahl's Law

| Mistake | Why It Is Wrong / Incomplete | Remedy |
| --- | --- | --- |
| `N` workers automatically give `N×` speedup | Ignores serial fraction and overhead | Compute `S_A(N)`, then benchmark |
| Concurrency always means multi-core CPU parallelism | May merely interleave I/O waits | Separate concurrency vs. parallelism |
| `s` equals percentage of serial code lines | Depends on runtime share, not line count | Profile representative workloads |
| `s = 0.1`, `N = 10` ⇒ speedup 10× | Serial 10% still executes | Plug into Amdahl's formula |
| Limit `1/s` is reached right at `N = 1/s` | It is an asymptote as `N → ∞` | Evaluate `S_A(N)` at finite `N` |
| Amdahl accounts for lock/network costs | Basic formula omits overhead | Add overhead models and profiling |
| Residual equals lock wait time directly | Absorbs IPC, skew, caches, noise, etc. | Measure locks, IPC, cache, queues explicitly |
| Tinier tasks always balance load better | Dispatch/setup overhead can explode | Tune chunk granularity |
| Spawning threads is free | Costs stack RAM, scheduling, metadata | Reuse pools and bound concurrency |
| CPU-bound Python threads scale across cores | Depends on GIL/runtime build | Measure and use processes/native kernels |
| `async` parallelizes CPU math | Async yields on I/O, not CPU cores | Offload CPU work appropriately |
| Broadcasting full inputs per worker is free | Costs IPC, serialization, RAM, network | Partition data and maximize locality |
| Dropping locks improves speedup safely | Races corrupt invariants | Reduce sharing without breaking correctness |
| Barriers cost nothing | Fast workers stall on slow workers | Balance work and trim barriers |
| FIFO queue guarantees FIFO completion | Different worker speeds reorder outputs | Enforce explicit ordering if required |
| More cores increase RAM bandwidth proportionally | RAM/NUMA/cache paths are shared | Profile memory bottlenecks and optimize locality |
| Fast GPU kernel makes the whole app equally fast | Host prep and transfers dominate | Measure end-to-end and device residency |
| Distributed clusters carry no overhead | Network, shuffle, skew, retries add cost | Minimize data movement and measure |
| Weak and strong scaling are identical | Problem size behavior differs | State scaling mode explicitly |
| Gustafson disproves Amdahl | Different questions and fixed vs. scaled sizes | Apply each in its proper scope |
| `N = 32` wins one benchmark ⇒ optimal everywhere | Workload, input, affinity vary | Test across representative ranges |
| Timing `submit()` measures execution | Work hasn't finished yet | Await all futures and verify outputs |
| Good speedup proves correctness | Can mask silent drops or races | Test invariants, retries, and edge cases |
| Optimizing CPU% alone suffices | Throughput, p99, durability differ | Measure end-to-end against SLOs |

## 38. Parallelization Design & Evaluation Checklist

Before deciding to add more workers, check:

1. **Objective:** cutting single-job latency or boosting multi-job throughput?
2. **Workload profile:** CPU-bound, I/O-bound, memory-bound, or mixed?
3. **Scaling mode:** fixed workload (strong) or scaled workload (weak)?
4. **Correctness:** do parallel outputs match sequential results completely?
5. **Baseline:** was `T1` measured on identical runtime, algorithm, and inputs?
6. **Serial share:** profiled and mapped true serial steps?
7. **Critical path:** what DAG span `D` or exclusive step sets the lower bound?
8. **Load balance:** do partitions match true execution cost?
9. **Task granularity:** does compute comfortably outweigh dispatch cost?
10. **Pooling:** are thread/process pools reused rather than spawned per item?
11. **IPC overhead:** how many bytes, messages, and serializations occur?
12. **Synchronization:** hot locks, frequent barriers, or deadlock cycles?
13. **Locality:** cache misses, false sharing, NUMA node, unnecessary copies?
14. **Memory bandwidth:** approaching shared DRAM saturation?
15. **Effective cores:** how many physical cores/quotas are genuinely available?
16. **Nested parallelism:** are native libs spawning hidden threads?
17. **Shared I/O:** are DBs, disks, or networks saturated?
18. **Backpressure:** are queues and pending tasks bounded?
19. **Fault tolerance:** do worker crashes/retries avoid drops and duplicates?
20. **Timing boundaries:** awaited workers, merges, and cleanup before stopping timers?
21. **Noise control:** accounted for warm-up, cache state, GC, frequency scaling?
22. **Statistics:** enough repeats reporting median and percentiles/dispersion?
23. **Consistent formulas:** speedup and efficiency computed from shared baseline and effective `N`?
24. **Residuals:** separated broken assumptions from measured overheads?
25. **Target phase:** focusing optimization on high-share phases or critical paths?
26. **Costs:** RAM, machines, and operational complexity justified?
27. **SLOs:** did p95/p99 latency, error rate, and deadlines improve?
28. **Simpler wins:** can algorithm or data-structure improvements beat scaling?
29. **Wide sweep:** tested large enough `N` to observe knees and slowdowns?
30. **Honest reporting:** documented assumptions, limits, and unproven claims?

### Quick Reference Table

| Concept | Formula / Meaning |
| --- | --- |
| Speedup | `S(N) = T1 / TN` |
| Parallel efficiency | `E(N) = S(N) / N` |
| Amdahl's law | `S_A(N) = 1 / [s + (1 - s)/N]` |
| Amdahl asymptote | `S_max = 1 / s` (for `s > 0`) |
| Amdahl with overhead | `T_N = sT1 + (1 - s)T1/N + O(N)` in stated model |
| Inverted Amdahl | `s = (N/S - 1)/(N - 1)` for `N > 1` |
| Work–span bound | `T_P ≥ max(W/P, D)` |
| DAG speedup bound | `S_P ≤ min(P, W/D)` |
| Gustafson's law | `S_G(N) = N - s'(N - 1)` for scaled problems |
| Single-phase speedup | `S = 1 / [(1 - p) + p/k]` |
| Little's Law | `L = λW` in steady state |

## 39. Conclusion

**Parallelizing does not automatically multiply runtime by `1/N`.** Whenever programs contain serial portions, Amdahl's law limits ideal fixed-workload speedup to:

\[
\boxed{S_A(N)=\frac{1}{s+\frac{1-s}{N}}},
\qquad
\lim_{N\to\infty}S_A(N)=\frac{1}{s}\quad(s>0).
\]

Moreover, **critical paths, task creation, communication, locks/barriers, imbalance, caches, NUMA, memory bandwidth, and shared I/O** pull real speedups lower—and can even trigger slowdowns as workers grow. Cache or algorithmic changes can exceed naive predictions; when that happens, revisit **assumptions and measurement integrity** rather than claiming "negative serial code."

An effective methodology **defines clear goals and fixed workloads, measures baselines, identifies serial bottlenecks and critical paths, partitions data thoughtfully, minimizes coordination points, sizes workers empirically, protects correctness, and measures end-to-end**. For scalable batch sizes, distinguish Amdahl's strong scaling from Gustafson's weak scaling; for live services, weigh throughput alongside **latency, error rates, and resource bounds**.

Across a learning platform—from batch grading thousands of submissions to serving DB-backed APIs—Amdahl thinking answers a deeper question than "how many workers should I add?": **which portion of work actually dictates completion time, and what architecture shrinks it without needlessly sacrificing correctness, reliability, or resources?**
