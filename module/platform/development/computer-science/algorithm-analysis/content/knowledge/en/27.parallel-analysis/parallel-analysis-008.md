# Fixed problem size scaling versus resource-scaled problem size

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze correctness, time, and space of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions with respect to input size.

This lesson belongs to the **Parallel Analysis** chapter. When increasing the number of processors or machines, whether running time decreases proportionally depends on how problem size changes. There are two distinct questions:

- **Fixed problem size:** keep the total amount of work constant and increase processor count to complete the same job faster. This is *strong scaling*.
- **Resource-scaled problem size:** increase the total amount of work together with processor count so that each processor continues receiving a nearly constant amount of work. This is *weak scaling*.

These two evaluations answer two different operational needs. Strong scaling asks how much the time to solve a given problem can be shortened. Weak scaling asks whether a system can solve a larger problem when given more resources while keeping response time nearly constant.

To compare properly, state total input size, processor count, work per processor, sequential portion, communication, synchronization, and I/O cost. A speedup plot lacking information about how problem size changes can lead to wrong conclusions.

## 1. Notation and general model

Let:

- N: global problem size, such as number of elements, vertices, or grid cells.
- P: number of participating processors, cores, or workers.
- n₀: base amount of work assigned to one worker.
- \(T_1(N)\): sequential running time on one processor for input size N.
- \(T_P(N)\): parallel running time on P processors for the same input N.

In strong scaling, N is kept fixed as P varies. In weak scaling, N is chosen to grow with P, commonly:

\[
N(P)=P n_0
\]

if each worker receives n₀ independent units of data.

Not every problem has N proportional to P linearly. For example, on a two-dimensional grid where each worker holds a square tile of fixed side length, total cells scale with P, while the global grid side length scales with \(\sqrt P\). The exact relation between global size and resources must be determined for each problem.

### 1.1. Speedup and efficiency

For the same input N, strong speedup is defined as:

\[
S_{\mathrm{strong}}(P,N)=\frac{T_1(N)}{T_P(N)}
\]

Parallel efficiency:

\[
E_{\mathrm{strong}}(P,N)
=\frac{S_{\mathrm{strong}}(P,N)}{P}
\]

If P processors achieve ideal speedup P, efficiency equals 1. If speedup is less than P, part of the resources is lost to sequential work, communication, synchronization, load imbalance, or memory limits.

Speedup can exceed P in certain situations due to larger aggregate cache, algorithm changes, or a sequential baseline not utilizing the same memory resources. In such cases, explain the cause and verify the fairness of the measurement.

### 1.2. Time, throughput, and latency

Three quantities should not be conflated:

- **Latency:** time to complete a single request or problem.
- **Throughput:** number of problems or work units completed per unit time.
- **Efficiency:** effective utilization of processors relative to ideal scaling.

Strong scaling typically focuses on latency for a fixed input. Weak scaling typically focuses on keeping latency nearly constant as total load rises, or keeping throughput growing nearly linearly with worker count.

### 1.3. Correctness does not change with scaling mode

As P or N increases, the algorithm must still preserve output specification. Data partitioning, reductions, boundary exchanges, and aggregation orders can introduce bugs if the code assumes each worker sees the entire dataset.

Performance analysis must accompany correctness conditions: every element is processed the right number of times, no boundary region is missed, no worker's results are overwritten, and all data dependencies are properly synchronized.

## 2. Strong scaling: fixed problem, more resources

In strong scaling, total input N stays unchanged. We increase P and measure how much faster the same problem finishes.

For example, a dataset of 100 million records is processed on 1, 2, 4, 8, or 16 workers. Even as worker count increases, total records remain 100 million.

If work can be evenly divided with zero overhead, ideal time is:

\[
T_P(N)=\frac{T_1(N)}P
\]

and ideal speedup is P. In practice, time cannot shrink indefinitely because there is always an unparallelizable portion or coordination cost.

### 2.1. When is strong scaling useful?

- A simulation with fixed input size needs to complete sooner.
- A data analytics query has a deadline.
- A rendering or image-processing task needs reduced waiting time.
- A scientific problem has fixed resolution yet needs to run on more cores.

### 2.2. Limits as P increases

When N is fixed, average work per worker shrinks with P. At some point, each worker has little work left yet still pays task creation, message sending, synchronization, and data distribution costs.

If coordination cost does not shrink alongside work volume, adding workers may not help run faster and can even make execution slower.

## 3. Amdahl's law and strong scaling limits

Amdahl's law models the limit of speeding up a program when part of the work cannot be parallelized.

Suppose:
- s is the fraction of sequential time in a single-processor run.
- 1−s is the fraction of work evenly divisible across multiple processors.
- The sequential portion is not shortened when increasing P.
- The parallel portion is divided ideally, omitting communication and synchronization.

Normalize sequential running time to 1. Time on P processors is:

\[
T_P=s+\frac{1-s}{P}
\]

Hence speedup:

\[
\boxed{
S_{\mathrm{Amdahl}}(P)
=\frac{1}{s+\frac{1-s}{P}}
}
\]

As P approaches infinity:

\[
\boxed{
S_{\max}=\frac1s
}
\]

Even if the parallel portion were processed instantaneously, the sequential portion still imposes a limit.

### 3.1. Numerical example

Suppose 5% of the time is sequential, i.e., s = 0.05.

| P | Ideal speedup under Amdahl | Efficiency |
|---:|---:|---:|
| 1 | 1.00 | 100% |
| 2 | 1.90 | 95% |
| 4 | 3.48 | 87% |
| 8 | 5.93 | 74% |
| 10 | 6.90 | 69% |
| 16 | 9.14 | 57% |
| 32 | 12.55 | 39% |
| 64 | 15.42 | 24% |
| 100 | 16.81 | 17% |

With P = 100, even with 100 processors, speedup is only about 16.8x under the model. The limit as P grows without bound is 20x.

### 3.2. Deriving the formula

Sequential time is split into two parts:

\[
T_1=T_{\mathrm{serial}}+T_{\mathrm{parallel}}
\]

With fraction s:

\[
T_{\mathrm{serial}}=sT_1
\]

\[
T_{\mathrm{parallel}}=(1-s)T_1
\]

If the parallel portion is evenly divided across P processors:

\[
T_P=sT_1+\frac{(1-s)T_1}{P}
\]

Dividing T₁ by both sides to obtain speedup yields Amdahl's formula.

### 3.3. Where can the sequential portion appear?

- Reading and parsing input before splitting work.
- Building shared data structures.
- Dispatching tasks or scheduling.
- Merging results after workers finish.
- A sequentially dependent segment in the algorithm.
- Initialization or writing final output.

The sequential portion is not necessarily an explicit code block. It can appear through lock contention, a shared resource, or a mandatory communication step.

### 3.4. Amdahl on real systems

Basic Amdahl's model does not include P-dependent overhead. A more realistic model can be written as:

\[
T_P(N)=sT_1(N)+\frac{(1-s)T_1(N)}P+T_o(P,N)
\]

Where T_o includes communication, synchronization, task creation, load imbalance, and other auxiliary costs.

If T_o grows rapidly as P increases, strong scaling can saturate earlier than basic Amdahl's formula predicts.

### 3.5. Granularity and task size

If tasks are too small, scheduling and communication costs can exceed task computation time. If tasks are too large, few tasks exist and they are hard to spread evenly across P workers.

Granularity is the work size per task. In strong scaling, N is fixed so average granularity shrinks as P grows. There must be enough independent work for each worker to stay busy long enough relative to overhead.

## 4. Weak scaling: scaling the problem with resources

In weak scaling, as worker count grows, total problem size also grows to keep work per worker nearly constant.

A simple model is:

\[
N(P)=P n_0
\]

where n₀ is the amount of data each worker processes.

If each worker performs the same amount of independent work and overhead does not grow noticeably, running time can stay nearly constant as P increases.

### 4.1. Weak scaling efficiency

Let \(T_1(n_0)\) be the time for one worker to process base workload n₀. When P workers process total Pn₀ elements, define one form of weak-scaling efficiency:

\[
\boxed{
E_{\mathrm{weak}}(P)
=\frac{T_1(n_0)}{T_P(Pn_0)}
}
\]

If time stays the same, efficiency equals 1. If time increases by 20%, efficiency is 1/1.2 ≈ 0.833.

Under this definition, the corresponding scaled speedup is:

\[
S_{\mathrm{weak}}(P)=P E_{\mathrm{weak}}(P)
\]

When E_weak is near 1, total system throughput grows nearly linearly with P while work per worker stays constant.

Always state the baseline and measurement method. Some systems report weak-scaling time directly instead of an efficiency metric; numbers must not be compared if normalizations differ.

### 4.2. Record processing example

Suppose each worker processes 1 million independent records in 2 seconds. When increasing from 1 to 64 workers, total records increase from 1 million to 64 million.

If each worker still processes 1 million records and there is no global communication, ideal time stays around 2 seconds. Throughput grows 64x.

If global aggregation, synchronization, or data exchange must occur, time may rise, for instance from 2 seconds to 2.4 seconds. Then:

\[
E_{\mathrm{weak}}=\frac{2}{2.4}\approx0.833
\]

The system still scales fairly well, though global cost has become noticeable.

### 4.3. Grid simulation example

A two-dimensional stencil simulation divides a grid into tiles. Each worker holds a tile of nearly fixed area. As P increases, the number of tiles grows and the global grid becomes larger.

If a tile has side t, each tile's area is roughly t². With P tiles, total cells grow near Pt², while the square grid's side grows near t√P.

At each time step, a worker updates interior cells and exchanges boundary regions (halos) with neighboring workers. Compute work per worker can remain steady, yet boundary communication volume and neighbor counts also affect time.

### 4.4. Weak scaling does not mean all costs stay constant

Even when local data per worker stays unchanged:
- Total message count across the system may grow.
- A reduction step may need O(log P) exchange rounds.
- The network may saturate bandwidth.
- Coordination metadata may grow with P.
- A shared storage service may become a bottleneck.
- Load imbalance may worsen at large worker counts.

Weak scaling measures the ability to keep time nearly constant when scaling both problem and resources; it does not guarantee that happens.

## 5. Gustafson's law and the scaled speedup perspective

Gustafson's law describes the situation where, given more processors, resources are used to solve a larger problem in roughly constant time.

Suppose a parallel run on P processors has normalized running time equal to 1:
- The sequential portion accounts for fraction α of that running time.
- The parallel portion accounts for fraction 1−α.

If the sequential portion is kept at α while the parallel portion scales P-fold so each worker has a similar workload, the corresponding sequential time of the scaled problem is:

\[
T_1^{\mathrm{scaled}}=\alpha+P(1-\alpha)
\]

Therefore scaled speedup is:

\[
\boxed{
S_{\mathrm{Gustafson}}(P)
=P-\alpha(P-1)
}
\]

### 5.1. Example

If α = 0.05 and P = 16:

\[
S_{\mathrm{Gustafson}}
=16-0.05(15)=15.25
\]

The result is close to the ideal speedup of 16. This is a different perspective from Amdahl: instead of keeping total problem size fixed, we increase parallel work when more resources are added.

### 5.2. Amdahl and Gustafson do not contradict each other

- Amdahl holds N fixed and asks how much time drops.
- Gustafson holds parallel running time nearly fixed and asks how much problem size can grow.

The same system can saturate in strong scaling while still showing good weak scaling. For instance, a simulation with significant sequential initialization will struggle to shorten a small fixed problem, yet can handle larger grids when adding workers because grid updates dominate running time.

### 5.3. Interpreting α carefully

In Gustafson's formula, α is the sequential time fraction observed in the normalized parallel run on P workers. It does not necessarily equal the fraction s measured from a sequential program at a different size.

As work scales, the parallel portion grows with P, while the sequential portion is assumed constant. If workload or algorithm scales differently, the formula must be adjusted.

### 5.4. Choosing the appropriate law

If the goal is reducing completion time for a given input, Amdahl and strong scaling are the appropriate lens. If the goal is scaling processed data size with a larger system, weak scaling and Gustafson are usually more fitting.

Do not pick a formula merely because it produces a larger speedup number. Choose the model matching the operational question.

## 6. Comparing strong scaling and weak scaling

| Property | Strong scaling | Weak scaling |
|---|---|---|
| Total size N | Fixed | Scales with P |
| Work per worker | Decreases as P increases | Nearly constant |
| Goal | Reduce latency for the same problem | Maintain latency for a larger problem |
| Baseline | T₁(N) | T₁(n₀) |
| Common metrics | Speedup, strong efficiency | Weak efficiency, scaled speedup |
| Typical limits | Sequential portion, overly small tasks, overhead | Global communication, network, I/O, coordination |
| Question | How much faster does the same problem run? | How much more data do added resources handle? |

### 6.1. A system can excel at weak scaling yet perform poorly at strong scaling

Suppose each worker can process 10,000 independent elements in 1 second. With 100 workers, the system processes 1 million elements in about 1 second.

Yet if there are only 10,000 elements and 100 workers are still used, each worker receives only about 100 elements. Coordination and communication costs may exceed computation. Thus the system can keep good time when data scales with P yet be inefficient when splitting a small problem across too many workers.

### 6.2. A system can excel at strong scaling yet be weak at weak scaling

A program may partition a fixed matrix well, yet when increasing worker count and scaling the matrix with P, boundary exchanges or intermediate data can grow rapidly. Time per worker remains steady, yet total global communication degrades weak scaling.

### 6.3. Do not compare speedups across different problems without normalization

If T₁ measures problem N while T_P measures problem 10N, the ratio T₁/T_P is not strong-scaling speedup because the inputs differ. It may be part of a scaled-speedup evaluation, provided the right baseline and formula are used.

Every report must state N(P), P, time, metric, and normalization method.

## 7. Work, span, and parallelism limits

Strong scaling and weak scaling describe how input size changes. Work-span offers another model for understanding an algorithm's parallelism limits.

Let:
- W: total number of operations, i.e., work.
- S: length of the longest dependency path, i.e., span or critical path.
- P: number of processors.

Running time on P processors is lower-bounded by:

\[
\boxed{
T_P\geq\max\left(\frac WP,S\right)
}
\]

Hence speedup cannot exceed:

\[
S_P\leq\min\left(P,\frac WS\right)
\]

The ratio W/S is called maximum parallelism in the work-span model.

### 7.1. Implications for strong scaling

If N is fixed, W(N) and S(N) are fixed. When P exceeds W/S, span becomes the limit: adding processors cannot reduce time below S.

Even before that limit, scheduling, synchronization, and communication overhead can degrade efficiency.

### 7.2. Implications for weak scaling

If N grows with P, W(N(P)) also grows. Parallelism W/S may grow enough to utilize more processors, depending on whether span grows rapidly.

For instance, a reduction over P elements can use a reduction tree with span O(log P), while work is O(P). The tree structure keeps depth smaller than sequential summation O(P), yet still incurs rounds of communication and synchronization.

### 7.3. Distinguishing total work from time per worker

In weak scaling, each worker may receive the same number of elements yet total work grows with P. If the algorithm has a sequential step over all N, that step also grows with N and can break constant running time.

Thus, keeping local work constant is not enough; global steps must also be checked.

## 8. Overhead, communication, and load imbalance

Parallel performance depends heavily on costs outside main computation.

### 8.1. Communication

Workers may have to send data to one another or to a coordinator. Communication cost depends on:
- Message count.
- Message size.
- Startup latency per message.
- Network bandwidth.
- Interconnect topology and distance between nodes.

A simple model for a message of size m bytes is:

\[
T_{\mathrm{message}}\approx\lambda+\frac{m}{B_{\mathrm{net}}}
\]

Where λ is startup latency and B_net is effective bandwidth. Sending many small messages can be more expensive than sending fewer large messages even for equal total bytes.

### 8.2. Synchronization

Barriers force workers to wait for one another before proceeding. If one worker is slow, remaining workers may sit idle at the barrier.

Reductions, locks, and atomic operations also create dependencies or contention. As P increases, threads competing for shared resources can increase.

### 8.3. Load imbalance

If worker i receives work W_i, parallel phase completion time is typically determined by the slowest worker:

\[
T_{\mathrm{phase}}\approx\max_i T_i
\]

Dividing elements evenly does not guarantee dividing time evenly if some elements require more processing.

Dynamic scheduling can reduce imbalance yet adds task-fetching, synchronization, and data-transfer costs.

### 8.4. Memory bandwidth

When multiple workers scan data concurrently, total traffic can exceed memory bandwidth. After saturation, increasing P does not noticeably speed up data reads.

This is why strong scaling of memory-bound kernels often saturates early, even when many CPU cores remain underutilized.

### 8.5. I/O and shared storage

In weak scaling, total data grows with P. If all workers read from a shared storage system, I/O load may grow faster than data-delivery capacity. Analyze block counts, request counts, bandwidth, and device concurrency.

### 8.6. Time breakdown

A general model can be used:

\[
T_P=T_{\mathrm{compute}}+
T_{\mathrm{communication}}+
T_{\mathrm{sync}}+
T_{\mathrm{I/O}}+
T_{\mathrm{imbalance}}
\]

Components can overlap, so addition is only a decomposition model for reasoning and measurement. When overlap exists, avoid double-counting the same time interval.

## 9. Designing experiments for both scaling types

### 9.1. Strong scaling experiments

1. Choose a fixed input N.
2. Run with P = 1 to obtain baseline T₁(N).
3. Rerun the exact same data with increasing values of P.
4. Keep algorithm, precision, configuration, and measurement method unchanged.
5. Compute speedup \(T_1(N)/T_P(N)\).
6. Compute efficiency as speedup/P.
7. Record per-phase, communication, synchronization, and I/O times.
8. Identify the saturation point where increasing P stops reducing time significantly.

Never change data or input difficulty between runs when measuring strong scaling.

### 9.2. Weak scaling experiments

1. Choose local workload n₀ per worker.
2. For P workers, construct total input N(P) following the defined rule, e.g., Pn₀.
3. Ensure each worker receives equivalent local workload.
4. Measure whole-system completion time.
5. Compare against the single-worker baseline processing n₀.
6. Compute \(E_{\mathrm{weak}}=T_1(n_0)/T_P(Pn_0)\).
7. Record message counts, total bytes, barriers, I/O, and imbalance levels.
8. Verify correctness of outputs as N changes.

In weak scaling, do not keep total input constant and subdivide it more finely across more workers; that is strong scaling.

### 9.3. Factors to control

- Same CPU type, core count, and clock frequency if possible.
- Same program version and compiler flags.
- Same data partitioning strategy.
- State clearly whether startup, data loading, and preprocessing times are included.
- Repeat runs multiple times, reporting median or percentiles.
- Avoid comparing a warm-cache run with a cold-cache run.
- Record both actually active workers and configured workers.

### 9.4. Sample reporting table

| P | N | Time | Speedup/Scaled speedup | Efficiency | Notes |
|---:|---:|---:|---:|---:|---|
| 1 | N₀ | ... | 1.00 | 1.00 | Baseline |
| 2 | ... | ... | ... | ... | ... |
| 4 | ... | ... | ... | ... | ... |
| 8 | ... | ... | ... | ... | ... |
| 16 | ... | ... | ... | ... | ... |

The table must state clearly whether column N varies or stays fixed. Do not share a single “speedup” header across both experiment types without stating normalization.

### 9.5. Plotting two separate graphs

- Strong scaling: horizontal axis is P, vertical axis is speedup or time for the same N; an ideal line S=P can be added.
- Weak scaling: horizontal axis is P, vertical axis is time for fixed local workload or weak efficiency; the ideal line is constant time or efficiency equal to 1.

The two graphs visualize two different goals. Do not place them side by side and directly compare slopes without checking units and baselines.

## 10. Isoefficiency and scalability

How fast must an algorithm increase problem size with P to keep efficiency near a target value? This question is described by the isoefficiency function.

Let W be the sequential work of the problem and T_o(P,W) be parallel overhead. In a common cost model:

\[
E(P,W)=\frac{W}{W+T_o(P,W)}
\]

To keep efficiency no lower than a constant E₀, overhead must be controlled relative to work:

\[
T_o(P,W)=O(W)
\]

The isoefficiency function describes the minimum growth rate of W as a function of P to satisfy that condition. If W must grow too rapidly, the algorithm scales poorly because problems must become huge to use added resources efficiently.

### 10.1. Intuitive example

If communication overhead grows as P² while work grows only as P, efficiency can drop when P is large. To preserve efficiency, W must grow fast enough so overhead does not overwhelm work; that may require problem size to increase sharply.

If overhead grows only nearly linearly with P and work also grows linearly, the algorithm can maintain better efficiency.

This is intuition depending on a specific overhead model; computing the isoefficiency function requires substituting the algorithm's T_o expression into the efficiency formula.

### 10.2. Isoefficiency does not replace weak scaling

Weak scaling typically fixes a local workload and observes time. Isoefficiency is a theoretical analysis of how work must grow to maintain efficiency. The two views complement each other:
- Weak scaling is a workload and experimental design.
- Isoefficiency is a relationship among overhead, work, and processor count.

## 11. Choosing a scaling strategy by need

### 11.1. When a problem needs to finish faster

Prioritize strong scaling. Locate sequential portions, reduce synchronization, pick sensible granularity, improve locality, and reduce resource contention. Once near span or bandwidth limits, adding workers may not be cost-effective.

### 11.2. When larger data must be processed

Prioritize weak scaling. Keep local work steady, inspect global costs, scale storage and network, and ensure data partitioning does not create hotspots.

### 11.3. When the system needs both

A platform may need both low latency for small jobs and high throughput for large workloads. Different configurations can be used:
- Small jobs use fewer workers to avoid overhead.
- Large jobs use more workers and data partitioning.
- Independent batches run in parallel across jobs rather than splitting one small job into too many tasks.

Decisions must reflect latency, throughput, resource cost, and system SLAs.

## 12. Common mistakes

**Calling every multi-processor measurement strong scaling.** If total problem size grows with P, it is weak scaling or another scaled-size experiment.

**Computing speedup from two different-sized problems without stating it.** Strong speedup must use the same N in both baseline and parallel run.

**Assuming ideal weak scaling always has zero overhead.** Communication, reductions, I/O, and coordination can still grow with P.

**Confusing fixed local work with fixed total work.** In weak scaling, total work grows with resources; only each worker keeps work nearly fixed.

**Using Amdahl's law to draw conclusions about scaled workloads without stating assumptions.** Amdahl models fixed problems; Gustafson models scaled workloads with a normalized sequential fraction.

**Confusing α in Gustafson with s measured from a sequential program.** α is the sequential time fraction in a parallel run normalized under Gustafson's model.

**Ignoring span.** Even when work is huge, a sequential dependency path still limits speed.

**Assuming equal element counts mean equal time.** Per-element costs can differ, creating load imbalance.

**Ignoring bandwidth and I/O.** Multiple workers can contend for the same resource and saturate throughput.

**Double-counting overhead.** If communication already overlaps with computation, the time model must reflect overlap.

**Comparing benchmarks across different environments.** Different CPUs, networks, caches, runtimes, or data can make comparisons unfair.

**Omitting N(P).** Without the relation between problem size and worker count, scaling results cannot be interpreted.

## 13. Workflow for analyzing a parallel algorithm

When evaluating scalability:

1. **Define the goal:** reduce time for one problem or increase processed scale.
2. **Define N:** describe input size precisely.
3. **Define P:** number of actually participating workers.
4. **Choose strong or weak scaling:** explicitly state whether N is fixed or grows with P.
5. **Determine the baseline:** T₁(N) for strong scaling or T₁(n₀) for weak scaling.
6. **Measure speedup and efficiency:** use the corresponding formulas.
7. **Analyze the sequential portion:** apply Amdahl if assumptions fit.
8. **Analyze scaled workload:** use Gustafson's view when work scales with P.
9. **Compute work and span:** determine theoretical parallelism limits.
10. **Measure overhead:** communication, synchronization, scheduling, I/O, and imbalance.
11. **Inspect shared resources:** memory bandwidth, network, storage, and locks.
12. **Design benchmarks:** hold N fixed for strong scaling; hold local n₀ fixed for weak scaling.
13. **Report completely:** P, N(P), time, speedup, efficiency, and environment.
14. **State scope of conclusions:** tested workload, hardware, model, and limits.

### 13.1. Technical conclusion templates

A strong-scaling conclusion can be written:

“For fixed input N = ..., increasing P from ... to ... reduced time from ... to ...; speedup was ... and efficiency was .... Improvement saturated past P = ... due to dominant sequential/communication/bandwidth ... cost.”

A weak-scaling conclusion can be written:

“Holding n₀ = ... units per worker, increasing P from ... to ... scaled total size N(P) from ... to .... Time increased from ... to ..., with weak efficiency .... Added cost came primarily from ...”

These two templates help readers clearly understand what question was tested and the scope of the results.

## 14. Self-check exercises

**Exercise 1.** Distinguish strong scaling and weak scaling by describing how N changes as P increases.

**Exercise 2.** A fixed problem has T₁ = 100 seconds and runs on 10 workers in 20 seconds. Compute strong-scaling speedup and efficiency.

**Exercise 3.** With sequential fraction s = 0.1, compute Amdahl's speedup limit as P approaches infinity.

**Exercise 4.** With s = 0.05 and P = 10, compute approximate Amdahl speedup.

**Exercise 5.** One worker processes n₀ records in 2 seconds. With 32 workers, total input is 32n₀ and time is 2.5 seconds. Compute weak efficiency as defined in the lesson.

**Exercise 6.** With α = 0.1 and P = 20, compute scaled speedup under Gustafson.

**Exercise 7.** Why do Amdahl and Gustafson not contradict each other even though they can produce different speedup numbers?

**Exercise 8.** An algorithm has work W = 1200 and span S = 100. By the work-span bound, what is the upper limit on speedup?

**Exercise 9.** State two causes that degrade weak scaling even when local work per worker stays constant.

**Exercise 10.** Why must the same N be kept when measuring strong scaling?

**Exercise 11.** An algorithm processes equal numbers of elements on every worker, yet each element has different cost. What issue can occur?

**Exercise 12.** Distinguish weak scaling efficiency and scaled speedup.

### Answer hints

1. Strong scaling holds N fixed; weak scaling increases N with P to keep work per worker nearly fixed.
2. Speedup = 100/20 = 5; efficiency = 5/10 = 0.5 or 50%.
3. \(S_{\max}=1/s=10\).
4. \(S=1/(0.05+0.95/10)=1/0.145\approx6.90\).
5. \(E_{\mathrm{weak}}=2/2.5=0.8\), i.e., 80%.
6. \(S_G=20-0.1(19)=18.1\).
7. Amdahl keeps the problem fixed; Gustafson scales parallel work as P increases. The two formulas answer two different questions.
8. \(W/S=1200/100=12\); speedup does not exceed min(P,12).
9. Communication/reduction growing with P; network or I/O saturation; rising coordination, synchronization, or imbalance.
10. If N changes, the time ratio mixes effects of input size and worker count, no longer measuring speedup of the same problem alone.
11. Load imbalance; the worker receiving more expensive elements finishes late and keeps other workers waiting.
12. Weak efficiency is the ratio of local baseline time to scaled-problem running time; scaled speedup equals P times weak efficiency under the stated definition.

## Conclusion

Strong scaling keeps total problem size constant and adds resources to reduce completion time. Weak scaling grows problem size with resources to keep local work nearly unchanged. Amdahl explains limits when a sequential portion dominates a fixed problem; Gustafson describes the capacity to scale workload when more processors are available.

To evaluate properly, report N(P), P, baseline, speedup, efficiency, work, span, and overhead. Communication, synchronization, load imbalance, memory bandwidth, and I/O can degrade both scaling modes. Choose the model matching the practical goal: lowering latency for a given problem or increasing throughput and data scale as resources grow.
