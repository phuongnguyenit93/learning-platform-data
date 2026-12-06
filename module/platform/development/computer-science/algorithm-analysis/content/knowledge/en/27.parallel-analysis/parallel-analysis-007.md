# Amdahl's law and the inherently sequential portion

## Amdahl's law and the portion of work that must run sequentially

Amdahl's law describes the speedup limit of a program when only a portion of the work can be executed in parallel. For a problem of fixed size, suppose a fraction \(s\) of the single-processor running time cannot be parallelized, while the fraction \(1-s\) can be evenly divided across \(p\) processors. In the idealized model, the normalized running time is:

\[
T_p=s+\frac{1-s}{p}
\]

Therefore, the speedup is:

\[
\boxed{S(p)=\frac{1}{s+(1-s)/p}}
\]

As the number of processors grows without bound, the parallel portion approaches 0 time, while the sequential portion remains. Hence:

\[
\boxed{\lim_{p\to\infty}S(p)=\frac1s}
\]

If 10% of the initial time belongs to the unparallelizable portion, speedup cannot exceed 10x in this model, no matter how many processors are added. That limit shows that optimizing the sequential portion is often more important than merely increasing core count.

This lesson belongs to the **Parallel Analysis** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module analyzes correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Amdahl's law places quantitative limits on the benefits of parallelization, while work, span, synchronization, and data-transfer analysis explain the gap between the idealized model and actual performance.

After this lesson, learners can:

- Define the sequential fraction \(s\), the parallel fraction \(1-s\), and processor count \(p\).
- Derive Amdahl's speedup formula.
- Compute speedup and efficiency for a given number of processors.
- Explain the \(1/s\) limit as processor count grows very large.
- Compute the number of processors required to achieve a target speedup.
- Determine the reduction in sequential fraction needed for a performance target.
- Distinguish truly sequential portions from code that merely happens to be written sequentially.
- Identify data dependencies, synchronization, and I/O that can create bottlenecks.
- Incorporate communication, load imbalance, and initialization costs into a practical model.
- Relate Amdahl to work-span and the critical path.
- Distinguish Amdahl for fixed problem size from Gustafson's law for scaled problem sizes.
- Propose ways to measure and improve the sequential portion in a program.

## 1. Why does parallelization have limits?

A program may consist of many independent tasks and some mutually dependent tasks. Multiple processors can execute independent tasks simultaneously, yet dependent steps must wait for prior results.

For example, to compute the sum of an array:

\[
x=\sum_{i=1}^{N}a_i
\]

one can split the array into segments, compute local sums on each processor, and then add the local sums. Yet the program still needs some coordination, task creation, result combining, and input handling operations. If the combining step is written sequentially or data cannot be partitioned independently, speedup will be limited.

A parallel program therefore depends not only on processor count. It also depends on the fraction of work that can run concurrently.

### 1.1. Sequential work

The sequential portion is the part of work that the model under consideration assumes cannot be split across multiple processors for concurrent execution. Causes may include:

- A step must wait for the result of a previous step.
- A shared state must be updated in order.
- An initialization or finalization phase runs only once.
- A computation depends on data produced by a previous stage.
- A code block holds an exclusive lock forcing threads to pass through one by one.
- An I/O or coordination operation is performed by only one thread in the current design.

Not every piece of code running on one thread is unavoidably sequential. One can redesign the algorithm to partition or reorder computations. Amdahl describes the portion that remains sequential once a specific design is chosen.

### 1.2. Parallel work

The parallel portion is the part that can be split into independent tasks or tasks with sufficiently few dependencies for multiple processors to execute together.

Examples:

- Processing each element of an array.
- Computing many independent pixels.
- Processing many independent records.
- Computing subtrees of a search tree.
- Performing matrix multiplications on different tiles, without overwriting shared data.

In the simple Amdahl model, this portion is divided evenly across p processors so its time drops by a factor of p. The even-division assumption is idealized; on real systems, task counts and coordination costs may prevent time from scaling linearly.

### 1.3. Fixed problem size

Amdahl examines the same problem with the same total amount of work. As p increases, we distribute the parallel portion of that same problem across more processors.

If problem size also grows with processor count, the performance question has changed. That is the setting usually analyzed with Gustafson's law, which is distinguished in a later section.

## 2. Defining quantities in Amdahl's law

Let:

- \(T_1\): running time of the program on one processor.
- \(s\): fraction of time of the sequential portion in \(T_1\), with \(0\le s\le1\).
- \(1-s\): fraction of time of the parallelizable portion.
- \(p\): number of processors used.
- \(T_p\): running time on p processors.
- \(S(p)\): speedup compared to running on one processor.

We have:

\[
T_1=T_{\text{seq}}+T_{\text{par}}
\]

and:

\[
s=\frac{T_{\text{seq}}}{T_1},
\qquad
1-s=\frac{T_{\text{par}}}{T_1}
\]

In the idealized model, the sequential portion keeps the same duration; the parallel portion is divided evenly across p processors.

### 2.1. Distinguishing time fraction from code-line fraction

s is not the fraction of sequential lines of code. A short piece of code can take most of the time, such as waiting for a lock or reading data. A long piece of code may take little time.

s must be understood as the time fraction of work that cannot be parallelized under the model and algorithm under consideration. When estimating s, rely on dependency analysis and measurement, not line counts.

### 2.2. s depends on the algorithm and input

The same program can have different values of s on different inputs. If an input triggers a special processing branch, the sequential portion may grow. If data size changes, the times of initialization, processing, and aggregation phases also change.

Therefore, when reporting Amdahl results, specify clearly:

- The problem and dataset used.
- Input size.
- How the sequential portion was determined.
- Hardware model.
- Algorithm version and task-partitioning method.

## 3. Deriving Amdahl's formula

We normalize single-processor running time to 1 unit:

\[
T_1=1
\]

The sequential portion takes s units of time:

\[
T_{\text{seq}}=s
\]

The parallel portion takes \(1-s\) units of time. If evenly divided across p ideal processors, the time of this portion is:

\[
T_{\text{par}}(p)=\frac{1-s}{p}
\]

The two parts execute in order, so total time is:

\[
\boxed{T_p=s+\frac{1-s}{p}}
\]

Speedup is old time divided by new time:

\[
S(p)=\frac{T_1}{T_p}
\]

Substituting \(T_1=1\):

\[
\boxed{S(p)=\frac{1}{s+(1-s)/p}}
\]

This is Amdahl's formula in the idealized model.

### 3.1. Checking the case p=1

With one processor:

\[
S(1)=\frac{1}{s+(1-s)}=1
\]

The result is right: there is no speedup when comparing a program to itself on one processor.

### 3.2. Case with no sequential portion

If s=0:

\[
S(p)=\frac{1}{1/p}=p
\]

All work can be evenly divided so ideal speedup equals the processor count.

### 3.3. Case with no parallel portion

If s=1:

\[
S(p)=1
\]

Adding processors does not reduce time because all work must execute sequentially.

### 3.4. When both portions are present

With \(0<s<1\), speedup is less than p and approaches a finite limit as p grows.

For example, if s=0.2 and p=4:

\[
T_4=0.2+\frac{0.8}{4}=0.4
\]

\[
S(4)=\frac1{0.4}=2.5
\]

Even with four processors, speedup is only 2.5x.

## 4. Speedup limit when processor count is very large

Consider the limit:

\[
\lim_{p\to\infty}S(p)
=
\lim_{p\to\infty}
\frac{1}{s+(1-s)/p}
\]

As p grows without bound:

\[
\frac{1-s}{p}\to0
\]

Therefore, if s>0:

\[
\boxed{S_{\max}=\frac1s}
\]

This is Amdahl's speedup limit.

### 4.1. Example of 10% sequential portion

If s=0.1:

\[
S_{\max}=10
\]

No finite number of processors reaches exactly 10x in the idealized model; 10 is only the limit as p approaches infinity. For finite p, speedup is always strictly less than 10.

### 4.2. Example of 5% sequential portion

If s=0.05:

\[
S_{\max}=20
\]

Even with thousands of processors, speedup still cannot exceed 20x under this Amdahl model.

### 4.3. Limit table by sequential fraction

| Sequential fraction s | Parallel fraction | Limit \(1/s\) |
|---:|---:|---:|
| 0.20 (20%) | 80% | 5x |
| 0.10 (10%) | 90% | 10x |
| 0.05 (5%) | 95% | 20x |
| 0.02 (2%) | 98% | 50x |
| 0.01 (1%) | 99% | 100x |
| 0.001 (0.1%) | 99.9% | 1,000x |

The table shows that reducing the sequential portion from 10% to 1% raises the ideal limit from 10x to 100x.

### 4.4. Why does adding processors gradually lose effect?

When p is still small, dividing the parallel portion across additional processors can reduce time significantly. Once p is large, the term \((1-s)/p\) is much smaller than s. Continuing to increase p only shrinks an already small term, while the sequential portion stays unchanged.

This is the phenomenon of diminishing marginal returns.

## 5. Computing speedup and efficiency

Speedup measures how many times faster the program is compared to running on one processor:

\[
S(p)=\frac{T_1}{T_p}
\]

Parallel efficiency is speedup divided by processor count:

\[
\boxed{E(p)=\frac{S(p)}p}
\]

In the idealized Amdahl model:

\[
E(p)=
\frac{1}{ps+(1-s)}
\]

### 5.1. Meaning of efficiency

- \(E=1\): each processor contributes as effectively as a single processor in the idealized model.
- \(E<1\): speedup is less than p.
- Efficiency decreases as p increases whenever s>0.

Efficiency is not the absolute CPU busy percentage in the operating system. It is a measure of parallel resource utilization relative to ideal linear speedup.

### 5.2. Calculation example with 8 processors

Given s=0.1 and p=8:

\[
T_8=0.1+\frac{0.9}{8}=0.2125
\]

\[
S(8)=\frac1{0.2125}\approx4.706
\]

Efficiency:

\[
E(8)=\frac{4.706}{8}\approx0.588
\]

That is roughly 58.8% efficiency according to the definition of speedup over processor count.

### 5.3. Table by processor count

With s=0.1:

| Processor count p | Normalized \(T_p\) | Speedup \(S(p)\) | Efficiency |
|---:|---:|---:|---:|
| 1 | 1.0000 | 1.00 | 100% |
| 2 | 0.5500 | 1.82 | 90.9% |
| 4 | 0.3250 | 3.08 | 76.9% |
| 8 | 0.2125 | 4.71 | 58.8% |
| 16 | 0.1563 | 6.40 | 40.0% |
| 32 | 0.1281 | 7.80 | 24.4% |
| 64 | 0.1141 | 8.76 | 13.7% |

Increasing p from 8 to 16 still improves speedup, yet the gain is much smaller than from 1 to 8.

## 6. Computing processor count for a speedup target

Suppose we want to achieve a speedup of at least R:

\[
S(p)\ge R
\]

Substitute Amdahl's formula:

\[
\frac{1}{s+(1-s)/p}\ge R
\]

With positive quantities, the equivalent condition is:

\[
s+\frac{1-s}{p}\le\frac1R
\]

Rearranging:

\[
\frac{1-s}{p}\le\frac1R-s
\]

If \(s<1/R\), we deduce:

\[
\boxed{
p\ge
\frac{1-s}{1/R-s}
}
\]

Since p is an integer, it must be rounded up.

### 6.1. Feasibility condition

If:

\[
s\ge\frac1R
\]

then the target R cannot be reached with a finite number of processors in Amdahl's model. When s=1/R, R is the asymptotic limit and is only approached, never reached, with finite p.

In other words, to achieve speedup R, the sequential fraction must be strictly less than \(1/R\).

### 6.2. Example: target of 8x

Suppose s=0.05 and we want R=8:

\[
p\ge\frac{0.95}{1/8-0.05}
=\frac{0.95}{0.075}
\approx12.67
\]

At least 13 processors are required in the idealized model.

### 6.3. Example: target of 10x

Still with s=0.05:

\[
p\ge\frac{0.95}{0.1-0.05}
=19
\]

At least 19 ideal processors are needed to achieve a 10x speedup.

If s=0.1, a 10x target cannot be achieved with finite p, because the limit itself is 10.

## 7. Allowable sequential level for a performance target

From the formula:

\[
S(p)=\frac{1}{s+(1-s)/p}
\]

one can solve for s. With target speedup R and fixed processor count p:

\[
s+\frac{1-s}{p}\le\frac1R
\]

Multiply by p:

\[
ps+1-s\le\frac pR
\]

\[
s(p-1)\le\frac pR-1
\]

If p>1:

\[
\boxed{
s\le\frac{p/R-1}{p-1}
}
\]

This condition tells the maximum sequential fraction allowed to achieve Rx with p processors in the idealized model.

### 7.1. Example

With 16 processors and a target speedup of 8x:

\[
s\le\frac{16/8-1}{16-1}
=\frac1{15}
\approx0.0667
\]

The sequential fraction must not exceed about 6.67%.

If the current sequential fraction is 10%, one must redesign the algorithm or reduce sequential cost before the target becomes feasible.

### 7.2. Which part should be prioritized for improvement?

If p is already large, reducing s usually brings greater benefit than increasing p. While s remains large, the \(1/s\) limit is low; adding processors cannot surpass this limit.

An optimization decision should be guided by the questions:

- How much time does the sequential portion take?
- Which parts can be turned into independent tasks?
- Can a sequential computation be replaced by another algorithm?
- Can initialization, synchronization, or aggregation be reduced?
- Is data-transfer cost turning the parallel portion into a new bottleneck?

## 8. Where does the sequential portion come from?

In a real program, sequential portions can appear across many stages.

### 8.1. Initialization

Some preparation steps run only once:

- Reading configuration.
- Allocating data structures.
- Building indexes.
- Parsing input.
- Initializing shared state.

Some initialization steps can be parallelized, yet if the current design uses only one thread, they contribute to measured sequential time.

### 8.2. Data dependencies

If a later step needs the result of an earlier step, those steps cannot execute concurrently in arbitrary order.

For example, computing the sequence:

\[
x_i=x_{i-1}+a_i
\]

directly in sequence has a dependency chain across elements. A parallel prefix-sum algorithm can be used to change the dependency structure, though the new algorithm requires extra work and combining steps.

### 8.3. Synchronization and critical sections

A code block inside an exclusive lock (critical section) allows only one thread to update shared resources at a time.

If many threads continually contend for the same lock, waiting time can grow with p. Then synchronization is not merely a fixed constant; it can also grow with thread count.

### 8.4. Combining results

After threads finish, the program may need to:

- Add local results.
- Merge lists.
- Write a single output file.
- Check termination conditions.
- Update global state.

If combining runs sequentially, it creates a sequential portion. A tree reduction can be used to combine in multiple levels, reducing depth from O(p) to O(log p) in an appropriate model.

### 8.5. I/O and data transfer

Reading a single stream, writing to a single file, or transferring data through a central node can create a sequential bottleneck. Yet I/O is not inherently sequential: multiple streams, data partitioning, or asynchronous processing can be used if the device and format allow.

One must analyze the specific data path rather than labeling all I/O as sequential.

## 9. Separating the sequential portion from the parallelizable portion

When analyzing an algorithm, single-processor time can be split into phases:

\[
T_1=T_A+T_B+T_C+T_D
\]

Suppose:

- Phase A is strictly sequential.
- Phase B can be divided evenly across p processors.
- Phase C can run in parallel yet has a combining part.
- Phase D writes results sequentially.

Then one should not lump all of B and C into one ideal portion if combining cost is significant. One can model:

\[
T_p=T_A+\frac{T_B}{p}+\frac{T_C}{p}+T_{\text{combine}}(p)+T_D
\]

If T_A, T_D, and part of T_combine cannot run in parallel, they contribute to the sequential portion. If T_combine grows with p, the simple Amdahl formula no longer captures the full behavior.

### 9.1. Time decomposition diagram

    Program on a single processor
       |
       +-- Sequential portion: s*T1
       |
       +-- Parallelizable portion: (1-s)*T1
                    |
                    +-- Divided across p processors
                    |
                    +-- Waiting and synchronization (ignored in idealized model)
       |
       v
    Ideal parallel time:
    Tp = s*T1 + (1-s)*T1/p

### 9.2. The sequential portion can change upon redesign

Amdahl does not state that s is an immutable natural constant of the problem. s depends on the algorithm, work decomposition, data structures, and hardware.

For example, an O(N) sequential aggregation step can be replaced by a parallel reduction with depth O(log N). The new algorithm can shrink the sequential portion while adding work and synchronization.

Hence, parallel optimization is not merely splitting an existing program across multiple processors; sometimes the algorithm must be changed to shorten dependency chains.

## 10. Real-world costs beyond the idealized Amdahl model

The basic formula assumes the parallel portion is divided evenly, with zero time for task creation, data transfer, or synchronization. Real systems incur these costs.

A simple extended model:

\[
T_p=
T_1\left(s+\frac{1-s}{p}\right)
+T_{\text{overhead}}(p,N)
\]

Where \(T_{\text{overhead}}\) may include:

- Task creation and distribution.
- Data transfer between processors.
- Synchronization and locks.
- Waiting due to load imbalance.
- Thread startup and teardown.
- I/O and data copying.
- Cache and memory contention.

When additional costs are nonnegative, actual time is no less than ideal time under the same workload model. Measured speedup is therefore usually lower than the ideal Amdahl bound.

### 10.1. Communication

In multi-machine systems, processors may have to send data over a network. Latency and bandwidth increase running time. A small task may spend little time computing yet lots of time transferring data.

### 10.2. Synchronization

Barriers, locks, atomics, and work queues all carry costs. If many threads must wait on the slowest thread, the entire phase's time is stretched.

### 10.3. Load imbalance

If one processor receives more work than others, it can become the bottleneck. Parallel phase time is determined by the latest-finishing processor, not the average amount of work.

### 10.4. Overhead of overly small tasks

Splitting work into too many tiny tasks can make scheduling and context-switching costs exceed useful computation. One must choose a grain size large enough to amortize overhead.

### 10.5. Memory bandwidth limits

Multiple threads may read or write RAM concurrently. Once memory bandwidth saturates, adding processors does not speed up data delivery. This is a bottleneck distinct from pure sequential code, yet it likewise stops speedup from growing.

## 11. Connection to work, span, and critical path

Amdahl uses a single sequential fraction s to describe a program. Another model of parallel analysis is work-span.

- **Work \(W\):** total number of operations to perform.
- **Span \(D\):** length of the longest dependency path, i.e., number of operations on the critical path.
- **\(p\):** number of processors.

A fundamental lower bound for parallel running time is:

\[
T_p\ge\max(W/p,D)
\]

Execution cannot be faster than W/p because p processors must share total work W. Nor can it be faster than D because operations on the critical path must respect dependency order.

### 11.1. Sequential portion and span

If there is a truly mandatory sequential segment taking time sT1, the critical path has at least that length:

\[
D\ge sT_1
\]

Hence:

\[
T_p\ge sT_1
\]

and:

\[
S(p)\le1/s
\]

This is the critical-path perspective explaining Amdahl's limit.

However, span can be larger than a sequential portion estimated by a single fraction. A dependency graph with many sequential layers interleaved between parallel phases can be bounded by the critical path even without one large contiguous sequential block.

### 11.2. Parallelism

Algorithm parallelism is usually defined as:

\[
\mathcal{P}=\frac WD
\]

This is the maximum parallelism as the ratio of work to span in the idealized model. If p is much larger than \(\mathcal{P}\), the system lacks enough independent work to keep all processors busy.

### 11.3. Amdahl and work-span complement each other

Amdahl is useful for assessing the impact of the sequential portion on a fixed workload. Work-span describes the algorithm's dependency structure in greater detail.

When designing algorithms, use both:

- Use Amdahl to quantify limits from the sequential portion.
- Use span to locate the critical path and distributed dependencies.
- Use work to evaluate total work and resource cost.

## 12. Improving the sequential portion

If the sequential portion is the bottleneck, adding processors yields only limited benefit. Find ways to reduce s or change the algorithm structure.

### 12.1. Changing the algorithm

A sequential computation may have another algorithm with fewer dependencies. For example:

- Sequential prefix-sum can be turned into a parallel scan.
- Sequential sum can be turned into a tree reduction.
- A sequential search step can use an index structure or partitioning.
- A global update operation can be replaced by local updates followed by merging.

### 12.2. Shrinking critical sections

Lock hold time can be reduced by:

- Using partitioned data structures.
- Accumulating local updates and merging afterward.
- Using per-thread counters or buffers.
- Reducing accesses to shared state.
- Replacing one global lock with per-region locks where appropriate.

These techniques may increase memory or merging cost. Evaluate total time, not only lock wait time.

### 12.3. Parallelizing preparation and I/O

If input data can be split into independent parts, multiple parts can be read or decoded concurrently. If output can be partitioned, threads can write separately and then merge.

This can reduce the sequential portion, subject to device, file format, output ordering, and bandwidth constraints.

### 12.4. Reducing total work to do

A better algorithm can reduce total work W as well as the sequential portion. For example, using an index to avoid unnecessary scans or removing redundant intermediate steps.

Amdahl does not require keeping the algorithm unchanged. It helps reveal that if the sequential portion remains large, optimizing only the parallel portion is insufficient.

## 13. Amdahl's law for optimizing a single component

Amdahl's principle also applies when speeding up one part of a program via a better algorithm or hardware.

Suppose a component takes fraction f of the initial time and is sped up by a factor of r. The rest stays unchanged. Overall speedup is:

\[
\boxed{
S=\frac{1}{(1-f)+f/r}
}
\]

This is the same mathematical structure: the unimproved portion keeps its duration, while the improved portion shrinks by factor r.

### 13.1. Example

A step takes 80% of the program's time and is optimized to run 4x faster:

\[
S=\frac{1}{0.2+0.8/4}
=\frac1{0.4}=2.5
\]

Even though that component is four times faster, the whole program is only 2.5 times faster.

### 13.2. Optimizing a small component is limited

If only 10% of the time is optimized and that part becomes infinitely fast, maximum overall speedup is:

\[
S_{\max}=\frac1{0.9}\approx1.111
\]

This underscores the importance of accurately measuring the dominant component before optimizing.

## 14. Distinguishing Amdahl and Gustafson

Amdahl considers fixed problem size. As p increases, we divide the same amount of work across more processors.

In many scientific applications, when more processors become available, users want to solve larger problems in similar time. This is the scaled problem size model, commonly analyzed with Gustafson's law.

### 14.1. Gustafson's form

Let \(\alpha\) be the sequential time fraction observed in a parallel run on p processors, with total time normalized to 1. The parallel portion accounts for \(1-\alpha\).

If the sequential portion is kept at \(\alpha\) while the parallel portion scales by factor p so each processor has similar work, speedup under Gustafson's model is:

\[
\boxed{
S_G(p)=\alpha+p(1-\alpha)
=p-\alpha(p-1)
}
\]

Here \(\alpha\) is measured in the parallel running time of the scaled problem; it should not be automatically equated with s in Amdahl's formula, which is the sequential fraction in single-processor running time for a fixed problem.

### 14.2. Two different questions

| Aspect | Amdahl | Gustafson |
|---|---|---|
| Problem size | Fixed | Scales with processor count |
| Goal | Reduce time for the same problem | Solve a larger problem in similar time |
| Sequential portion | Fraction of single-processor time | Sequential fraction in the parallel run |
| Formula | \(1/(s+(1-s)/p)\) | \(p-\alpha(p-1)\) |

The two laws do not contradict each other; they model two different goals for using parallelism.

### 14.3. When to use each law?

Use Amdahl when:

- Input and total work to complete are held fixed.
- You want to know how much adding cores reduces time.
- You need to identify limits imposed by the sequential portion.

Use Gustafson when:

- Data size can scale with processor count.
- The goal is keeping processing time bounded while solving larger problems.
- The parallel portion can scale along with resources.

## 15. Measuring the sequential portion in real programs

One should not infer s from source code alone. Combine dependency analysis and measurement.

### 15.1. Profiling phases

Divide the program into meaningful phases:

- Reading and preparing data.
- Structure initialization.
- Main computation.
- Synchronization.
- Merging results.
- Writing output.

Measure each phase's time on one processor and on multiple processors. Identify which phases can divide work and which are constrained by dependencies or shared resources.

### 15.2. Estimating s from timing

If the model is appropriate and speedup S is measured on p processors, Amdahl's formula can be solved for s:

\[
S=\frac{1}{s+(1-s)/p}
\]

Yielding:

\[
\boxed{
s=\frac{1/S-1/p}{1-1/p}
}
\]

for p>1.

This is an effective estimate under the model, incorporating effects that make speedup lower than ideal if overhead is not separated out. Therefore, do not interpret s inferred from benchmarks as pure sequential dependency if communication, synchronization, and load imbalance have not been measured separately.

### 15.3. Testing multiple processor counts

Measuring with p=1, 2, 4, 8, ... helps observe:

- Near-linear speedup growth at small p.
- Where the growth rate begins to drop.
- Efficiency degradation.
- Saturation points caused by sequential portions or bandwidth.
- Where increasing p is no longer worth the cost.

### 15.4. Controlling experimental conditions

When benchmarking, ensure:

- Same data and same required output.
- Fixed code version and compiler configuration.
- Explicit documentation of physical cores and logical threads.
- Repeated runs and appropriate statistics.
- Avoiding other processes consuming CPU or memory.
- Measuring both total time and per-phase time.
- Verifying outputs to confirm versions perform the same work.

## 16. Common misconceptions

1. **Assuming adding p processors always yields speedup p.** That holds only in the idealized model with s=0 and zero overhead.
2. **Treating s as the fraction of sequential lines of code.** s is the time fraction of the unparallelizable portion under the model.
3. **Assuming the sequential portion cannot change.** Algorithm redesign can reduce dependencies or replace sequential steps with parallel computations.
4. **Thinking the \(1/s\) limit is reached with finite p.** If s>0, this is the limit as p approaches infinity.
5. **Confusing speedup with efficiency.** Speedup is \(T_1/T_p\); efficiency is speedup divided by p.
6. **Ignoring synchronization and communication.** They make actual time larger than the ideal model.
7. **Calling all I/O sequential.** I/O can be partitioned or performed concurrently; examine the specific design.
8. **Using logical processor count instead of physical cores without explanation.** SMT and physical cores share different resources.
9. **Inferring s from a single measurement.** A single measurement can be affected by noise, cache, bandwidth, or overhead.
10. **Failing to keep problem size fixed when applying Amdahl.** If input grows with p, the question may belong to Gustafson's model.
11. **Ignoring load imbalance.** Parallel phase time is dominated by the latest-finishing task.
12. **Optimizing the smallest part because it is easy to change.** Overall speedup is limited by the unimproved time portion.
13. **Thinking work-span and Amdahl are the same model.** Amdahl uses a sequential fraction; work-span describes total work and the longest dependency path.
14. **Failing to check correctness when parallelizing.** Race conditions or wrong combining order can make results non-equivalent.

## 17. Self-check exercises

### Exercise 1: Basic speedup calculation

A program has a 20% sequential portion and runs on 4 processors. What is the ideal speedup?

**Answer:**

\[
S(4)=\frac1{0.2+0.8/4}
=\frac1{0.4}=2.5
\]

### Exercise 2: Amdahl's limit

If the sequential portion is 5%, what is the maximum speedup under Amdahl?

**Answer:**

\[
S_{\max}=1/0.05=20
\]

### Exercise 3: Efficiency

With a 6x speedup on 8 processors, what is the efficiency?

**Answer:**

\[
E=6/8=0.75=75\%
\]

### Exercise 4: Sequential portion from limit

An application cannot speed up beyond 25x under Amdahl's limit. What is the corresponding minimum sequential fraction?

**Answer:**

\[
s=1/25=0.04=4\%
\]

### Exercise 5: Deriving time

Given s=0.1 and p=16. What is the normalized time \(T_p\)?

**Answer:**

\[
T_{16}=0.1+0.9/16=0.15625
\]

### Exercise 6: Computing speedup with 16 processors

Using the result of Exercise 5, what is the speedup?

**Answer:**

\[
S(16)=1/0.15625=6.4
\]

### Exercise 7: Computing processor count

The sequential portion is 5%, and we want at least an 8x speedup. How many processors are needed at minimum in the idealized model?

**Answer:**

\[
p\ge\frac{0.95}{1/8-0.05}
=\frac{0.95}{0.075}
\approx12.67
\]

At least 13 processors are needed.

### Exercise 8: Unachievable target

If s=0.1, can a 12x speedup be achieved under Amdahl?

**Answer:**

No. The limit is \(1/0.1=10\), which is below 12.

### Exercise 9: Maximum sequential portion

There are 16 processors and we want a speedup of at least 8. What is the maximum sequential portion?

**Answer:**

\[
s\le\frac{16/8-1}{16-1}
=\frac1{15}\approx6.67\%
\]

### Exercise 10: Speeding up one component

A component accounting for 60% of time is optimized to be 3x faster. What is the whole-program speedup?

**Answer:**

\[
S=\frac1{0.4+0.6/3}
=\frac1{0.6}\approx1.667
\]

### Exercise 11: Distinguishing lines of code and time

A program has 30% sequential lines of code. Can we conclude s=0.3?

**Answer:**

No. s is computed as the time fraction of the unparallelizable portion, not the fraction of code lines.

### Exercise 12: Sources of sequential portion

State three sources that can create a sequential portion in a parallel program.

**Answer:**

For example: data dependencies, a critical section using an exclusive lock, sequential initialization, sequential result aggregation, or a single I/O stream.

### Exercise 13: Impact of overhead

If real running time adds nonnegative synchronization and data-transfer costs, how does actual speedup usually compare to ideal Amdahl?

**Answer:**

Less than or equal to ideal speedup in the same work model, because overhead increases parallel running time.

### Exercise 14: Work-span

An algorithm has work W=1,000 and span D=100. With 20 processors, what is the simple lower bound for time?

**Answer:**

\[
T_p\ge\max(W/p,D)
=\max(1000/20,100)=100
\]

### Exercise 15: Distinguishing Amdahl and Gustafson

When is Amdahl appropriate?

**Answer:**

When problem size and total amount of work are kept fixed while processor count varies. If problem size grows with processor count, Gustafson can be considered.

### Exercise 16: Estimating s from speedup

A program achieves speedup S=4 on p=8 processors. What is the effective sequential fraction estimated under Amdahl?

**Answer:**

\[
s=\frac{1/S-1/p}{1-1/p}
=\frac{1/4-1/8}{7/8}
=\frac{1/8}{7/8}
=\frac17\approx14.29\%
\]

This is the effective sequential fraction under the model; if overhead has not been separated, it may also include other parallel costs.

## 18. Conclusion on Amdahl's law and the portion of work that must run sequentially

For a fixed problem, if the unparallelizable fraction of work is s and the remainder is evenly divided across p processors, ideal normalized time is:

\[
T_p=s+\frac{1-s}{p}
\]

and speedup is:

\[
S(p)=\frac1{s+(1-s)/p}
\]

As p approaches infinity, speedup approaches \(1/s\). Thus, the sequential portion imposes a hard limit on the benefit of adding processors. Efficiency \(E=S/p\) also drops as p grows if s is nonzero.

In real programs, s can come from data dependencies, initialization, critical sections, result aggregation, I/O, or algorithm design. Communication, synchronization, load imbalance, and bandwidth limits push time above the ideal model. Work-span analysis adds insight into total work and the critical path; Gustafson describes the case where problem size grows along with processor count.

When optimizing, measure the truly unparallelizable time fraction, identify the critical path, and look for algorithmic changes to shrink that portion. Adding processors only pays off when enough independent work remains and coordination costs do not outweigh the gain.
