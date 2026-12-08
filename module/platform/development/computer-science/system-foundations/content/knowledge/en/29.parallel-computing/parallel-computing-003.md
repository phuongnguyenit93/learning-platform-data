# Scaling Problem Size and the Perspective of Gustafson's Law

## 1. Why Do We Need Another Perspective on Parallel Speed?

When evaluating a program running on multiple processors, we often ask: if we keep the problem fixed and increase the number of CPU cores, how much faster will the program run? This is the question of **strong scaling** and is the familiar perspective of Amdahl's law.

However, many real-world workloads do not keep problem size fixed. When more processors become available, developers often want to solve a larger problem within roughly the same amount of time: simulating more particles, increasing grid resolution, processing more data samples, or simulating longer time spans.

**Gustafson's law** describes this perspective. Rather than asking only how much faster a fixed problem can be solved, it examines how much work can be completed when problem size scales with processor count while keeping runtime within an acceptable range.

In **Computer Science System Foundations**, Gustafson's law bridges CPU parallelism, work partitioning, synchronization, communication, and system performance. It also reminds us that evaluating parallel computers must match the type of problem the system is actually meant to solve.

## 2. Two Ways to Ask About Parallel Performance

Two common scenarios arise:

- **Keep the problem fixed, increase processors:** the goal is to finish the same amount of work in less time. This is strong scaling.
- **Scale the problem as processors increase:** the goal is to process a larger amount of work in similar time. This is the perspective of Gustafson's law and relates to weak scaling.

For instance, a fluid simulation program can be used in two ways:

1. Keep a 1-million-cell grid fixed. Increasing from 4 to 16 cores aims to finish the simulation faster.
2. When increasing from 4 to 16 cores, increase the grid to about 4 million cells for finer detail, while keeping runtime roughly the same.

The first case measures speed for a fixed problem. The second measures capacity to scale workload size. Both evaluations answer different questions and are useful.

## 3. The Model of Gustafson's Law

Suppose a program runs on \(N\) processors and finishes in total time:

\[
T_N = T_s + T_p
\]

Where:

- \(T_s\) is the time of the sequential portion, which cannot be distributed across processors in the model.
- \(T_p\) is the actual runtime of the parallel portion when executing on \(N\) processors.
- \(T_N\) is the total parallel runtime.

To estimate the time required if a single processor had to perform the entire scaled workload, we keep the sequential part unchanged and assume the parallel part takes \(N\) times as long:

\[
T_1(N) = T_s + N T_p
\]

This is an idealized model: parallel work is evenly divided, scales linearly, and excludes communication, synchronization, or load-imbalance overhead.

**Scaled speedup** is the ratio of the equivalent single-processor time to the actual time on \(N\) processors:

\[
S_G(N) = \frac{T_1(N)}{T_N}
       = \frac{T_s + N T_p}{T_s + T_p}
\]

Let \(\alpha\) be the sequential time fraction observed during the parallel run:

\[
\alpha = \frac{T_s}{T_s + T_p}
\]

Then:

\[
\boxed{S_G(N) = N - \alpha(N-1)}
\]

This formula is commonly known as Gustafson's law.

**Remember how \(\alpha\) is defined:** in this formula, \(\alpha\) is the sequential time fraction measured over the total parallel runtime of the scaled problem. It is not necessarily equal to the sequential fraction \(s\) measured on a single processor for a fixed problem in Amdahl's law.

## 4. Understanding the Formula Through a Numerical Example

Suppose a program runs on 8 processors and takes 5 seconds in total:

- Sequential portion takes \(T_s = 0{,}5\) seconds.
- Parallel portion takes \(T_p = 4{,}5\) seconds.
- Total time \(T_8 = 5\) seconds.

The sequential fraction is:

\[
\alpha = \frac{0{,}5}{0{,}5 + 4{,}5} = 0{,}1
\]

Under the ideal model, if one processor had to execute the entire scaled parallel work, that part would take \(8 \times 4{,}5 = 36\) seconds. Adding the 0.5-second sequential part gives an equivalent single-processor time of 36.5 seconds.

\[
S_G(8) = \frac{36{,}5}{5} = 7{,}3
\]

Using the formula directly:

\[
S_G(8) = 8 - 0{,}1(8-1) = 7{,}3
\]

Thus, in Gustafson's model, 8 processors complete work equivalent to 36.5 seconds of single-processor computation in just 5 seconds. Scaled speedup is 7.3×.

## 5. How Does the Sequential Fraction Affect Results?

From the formula:

\[
S_G(N) = N - \alpha(N-1)
\]

we see that speedup depends on both processor count \(N\) and sequential fraction \(\alpha\).

| Processors \(N\) | \(\alpha=0\) | \(\alpha=0{,}05\) | \(\alpha=0{,}10\) | \(\alpha=0{,}25\) |
|---:|---:|---:|---:|---:|
| 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | 2.00 | 1.95 | 1.90 | 1.75 |
| 4 | 4.00 | 3.85 | 3.70 | 3.25 |
| 8 | 8.00 | 7.65 | 7.30 | 6.25 |
| 16 | 16.00 | 15.25 | 14.50 | 12.25 |

When \(\alpha=0\), all work in the model is parallel and ideal speedup equals \(N\). When \(\alpha=1\), all time is sequential and speedup remains 1 regardless of how many processors are added.

For a fixed \(\alpha\), each added processor increases speedup by approximately \(1-\alpha\). The smaller the sequential fraction, the larger the marginal benefit of adding processors.

However, the table reflects predictions from an ideal model. In real systems, the effective \(\alpha\) may change as processor count or problem size increases.

## 6. Why Can Larger Problems Utilize More Processors?

Many scientific and engineering problems involve work repeated across independent or loosely coupled data units.

For example, weather simulation over a spatial grid:

- Each grid cell needs temperature, pressure, humidity, or velocity calculations.
- Many cells can be processed concurrently within a time step.
- When increasing processors, we can divide the grid into more subdomains and increase the total number of cells.
- Subdomains only need to exchange boundary data at specific intervals.

If cell count grows with processor count, computation increases substantially while per-step runtime remains similar, provided boundary communication and synchronization do not become bottlenecks.

Other examples:

- Increasing particle counts in physics simulations.
- Increasing image or video resolution.
- Processing more records within a time window.
- Simulating more scenarios or Monte Carlo samples.
- Increasing mesh size in finite element models.

Gustafson's law applies well when scaling problem size creates more useful parallel work and the sequential portion does not grow too rapidly.

## 7. Comparison with Amdahl's Law

Amdahl's law and Gustafson's law do not contradict each other. They make different assumptions about how the problem changes.

### 7.1. Amdahl's Law: Fixed Problem Size

Let \(s\) be the sequential work fraction of a fixed problem running on one processor. The remaining \(1-s\) can be divided evenly across \(N\) processors.

Ideal speedup under Amdahl is:

\[
S_A(N) = \frac{1}{s + \frac{1-s}{N}}
\]

As processor count approaches infinity:

\[
\lim_{N\to\infty} S_A(N) = \frac{1}{s}
\]

The sequential fraction creates a speed ceiling for a fixed problem. If 10% of the problem's time is sequential, maximum speedup under Amdahl's model is 10×.

### 7.2. Gustafson's Law: Scaling Parallel Work

Gustafson uses the fraction \(\alpha\) measured in the parallel run of the scaled problem:

\[
S_G(N) = N - \alpha(N-1)
\]

If \(\alpha\) is small, speedup can stay close to \(N\), because the parallel work expands alongside available processing capacity.

| Aspect | Amdahl | Gustafson |
|---|---|---|
| Problem size | Fixed | Scales when processors are added |
| Goal | Solve the same problem faster | Solve a larger problem in similar time |
| Sequential fraction | \(s\), measured on the single-processor problem | \(\alpha\), sequential time fraction in the parallel run |
| Formula | \(1/(s+(1-s)/N)\) | \(N-\alpha(N-1)\) |
| Question | How much does the sequential part limit speed? | How much can total workload be scaled? |

Do not take the same numerical value and assume \(s=\alpha\). The two fractions are determined by different measurements and different problem models.

## 8. Relationship to Strong Scaling and Weak Scaling

Two common measurements when evaluating parallel systems are:

**Strong scaling** keeps total problem size fixed and increases processor count. We measure how much completion time drops. The ideal goal is runtime decreasing inversely with processor count.

**Weak scaling** increases problem size with processor count, typically keeping work per processor nearly constant. We measure whether runtime stays stable as the system processes more total data.

Gustafson's perspective aligns closely with the scaling mindset of weak scaling, though the two concepts are not identical. Gustafson's law models the speedup of a scaled problem by separating sequential and parallel time; weak scaling is an experimental design that keeps per-processor load nearly constant.

| Measurement | Total Data as \(N\) Increases | Metric of Interest |
|---|---|---|
| Strong scaling | Fixed | Completion time |
| Weak scaling | Scales roughly with \(N\) | Runtime at nearly fixed per-processor load |
| Gustafson | Parallel work scales in the model | Speedup of the scaled problem |

## 9. Assumptions of Gustafson's Law

The formula \(S_G(N)=N-\alpha(N-1)\) relies on several important assumptions:

1. The sequential portion is identifiable and does not grow significantly as the problem scales.
2. The parallel work grows proportionally with problem size.
3. Parallel work is divided relatively evenly among processors.
4. Communication and synchronization costs are small enough not to significantly alter runtime.
5. Memory capacity and bandwidth suffice for the added data.
6. No new sequential bottlenecks emerge as scale increases.

These assumptions yield an easy-to-understand model, though they do not always hold. A problem may be algorithmically parallel yet scale poorly on hardware due to data movement or synchronization overhead.

## 10. Why Is Real-World Performance Lower Than Predicted?

As processor count increases, actual runtime typically includes costs beyond sequential work and ideal parallel computation:

\[
T_{\text{actual}} =
T_s + T_p + T_{\text{comm}} + T_{\text{sync}} +
T_{\text{imbalance}} + T_{\text{other}}
\]

Where:

- \(T_{\text{comm}}\): time spent exchanging data across threads, cores, or network nodes.
- \(T_{\text{sync}}\): time waiting at barriers, locks, atomic operations, or coordination primitives.
- \(T_{\text{imbalance}}\): time lost because processors receive uneven amounts of work.
- \(T_{\text{other}}\): scheduling, task creation, memory allocation, I/O, and other auxiliary overheads.

Common limitations include:

### 10.1. Communication Growing with Scale

When splitting a problem into many subdomains, subdomains must exchange data. In grid simulations, each subdomain may need to send boundary values to neighbors. If subdomain count grows too high, the ratio of boundary data to computational work can increase.

### 10.2. Synchronization and Waiting

A computational step may have to wait for all threads to finish before starting the next step. One slow core can stall all others at a barrier. Shared locks can also become points of contention.

### 10.3. Load Imbalance

If some data regions require more computation than others, equal element counts do not guarantee equal runtimes. Processors finishing early must wait for the rest.

### 10.4. Memory Bandwidth and Latency

Multiple cores may access RAM, caches, or shared regions simultaneously. Once memory bandwidth saturates, adding cores does not speed up data reads. Cache contention, false sharing, and suboptimal NUMA access also degrade performance.

### 10.5. I/O and Sequential Sections

Reading data, writing output, checkpointing, or aggregating results may be performed by only a small part of the program. If data grows while I/O paths do not scale accordingly, this section can become the bottleneck.

## 11. Grid Simulation Example as Processor Count Increases

Suppose a simulation divides a spatial domain into cells. Each time step consists of:

1. Reading the current state of cells.
2. Computing the new state for each cell.
3. Exchanging boundary values between subdomains.
4. Synchronizing before starting the next step.
5. Periodically writing checkpoints.

When increasing processors from 4 to 16, developers might increase cell count from 4 million to 16 million. Computation per processor remains roughly constant if each processor handles a similar number of cells.

However, more subdomains mean more boundaries and exchanges. If subdomains must communicate heavily or become too small, data transfer overhead can take up a large share of runtime. If each node's memory cannot hold the larger dataset, the problem cannot scale even if CPU capacity remains.

Gustafson's law indicates scaling potential in an ideal model; actual measurement reveals how far the system can actually scale.

## 12. Measuring and Applying Gustafson's Law

To use Gustafson's law meaningfully, clearly define the problem and measurement method:

1. Select a representative problem and identify its sequential and parallel portions.
2. Run on \(N\) processors at a problem scale matching your goal.
3. Measure total runtime and the sequential portion's time during the parallel run.
4. Compute \(\alpha=T_s/T_N\).
5. Compute Gustafson speedup via \(N-\alpha(N-1)\).
6. Compare against actual runtimes and analyze gaps caused by communication, synchronization, I/O, or load imbalance.
7. Repeat across multiple processor counts and data scales to find scaling limits.

Do not rely on a single short run. Use representative data, isolate or account for startup, warm-up, cache, and JIT effects if applicable, and run enough trials to assess variance.

Metrics to track:

- Program-wide wall-clock time.
- Time spent in sequential and parallel phases.
- CPU utilization and per-core usage.
- Synchronization and communication wait times.
- Memory bandwidth, cache misses, and NUMA accesses if tools support them.
- Throughput or problem size completed within a time window.
- Memory usage and total data exchanged.

## 13. Quick Calculation Example

Suppose an application runs on 12 cores. During the parallel run, the sequential portion takes 8% of total time.

\[
N=12,\quad \alpha=0{,}08
\]

Predicted Gustafson speedup:

\[
S_G(12)=12-0{,}08(12-1)
\]

\[
S_G(12)=12-0{,}88=11{,}12
\]

Under the model, 12 cores can process a scaled problem with an equivalent speedup of 11.12× compared to the time one core would need for that same workload.

Parallel efficiency by definition \(E=S/N\):

\[
E=\frac{11{,}12}{12}\approx 0{,}927
\]

That is roughly 92.7% in this model. This is an idealized efficiency based on the measured sequential fraction; actual efficiency also reflects communication, synchronization, and hardware limits.

## 14. When Is Gustafson's Perspective Useful?

Gustafson's law is useful when the system's goal is to increase output quality or scale rather than solely shortening the runtime of a fixed problem.

Examples:

- Forecast centers increasing spatial resolution as more compute nodes are added.
- Research teams increasing particle counts or simulation steps.
- Analytics systems increasing the number of records processed per batch.
- Rendering tools increasing resolution or ray samples.
- Training systems scaling dataset or model size as resources allow.

This perspective explains why parallel systems remain highly valuable even when strong-scaling speedup for a fixed problem is constrained by sequential fractions.

## 15. Common Misconceptions

- **"Gustafson proves adding cores always makes a program faster."** The law assumes problem size scales and the parallel part scales well; it does not guarantee actual performance.
- **"The sequential part can be ignored."** The sequential fraction still reduces speedup in the formula. If it grows with scale, gains can drop sharply.
- **"Gustafson and Amdahl contradict each other."** The two laws describe two problem settings: fixed scale versus expanded scale.
- **"The sequential fraction in both formulas is the same quantity."** Amdahl's \(s\) and Gustafson's \(\alpha\) are measured under different models.
- **"Weak scaling is Gustafson's law."** Weak scaling is an experimental setup; Gustafson is a speedup model for scaled problems.
- **"Speedup near N means the system has zero overhead."** A speedup number can mask communication costs or differences in work; inspect how the measurement was designed.

## 16. Takeaways

- Gustafson's law evaluates the capacity to process larger problems when adding processors while keeping runtime similar.
- The formula is \(S_G(N)=N-\alpha(N-1)\), where \(\alpha\) is the sequential time fraction in the parallel run of the scaled problem.
- The model assumes parallel work is evenly divided and communication, synchronization, and load imbalance are negligible.
- Amdahl's law examines a fixed problem; Gustafson's examines a scaled problem. The two perspectives complement each other.
- Strong scaling keeps total data fixed; weak scaling scales total data with processor count while keeping per-processor load nearly constant.
- Real systems are constrained by communication, synchronization, memory bandwidth, I/O, load imbalance, and memory capacity.
- Measure runtime, data scale, and per-phase costs to evaluate parallel scalability meaningfully.
