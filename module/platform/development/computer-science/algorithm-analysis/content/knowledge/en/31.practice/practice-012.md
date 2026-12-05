# Comparing theoretical predictions against reproducible measurements

Asymptotic analysis and empirical measurement answer two different yet complementary questions. Theoretical analysis predicts how resource usage grows as input size increases under a stated model. Empirical measurement reveals how a specific program performs on specific data, hardware, compiler, and environment. To reconcile both sides, we must turn theoretical results into testable hypotheses, design reproducible measurements, and explain both agreements and discrepancies.

A timing plot that looks like an n log n curve does not prove an algorithm has n log n complexity. Conversely, a few measurements not matching a theoretical curve do not automatically refute an analysis. At small sizes, constants, startup overhead, and timer resolution can dominate. At large sizes, caches, memory, I/O, allocation, parallelism, and resource limits can alter observed growth curves.

The goal of this lesson is to build a reproducible workflow: state predictions, select input sizes and workloads, take repeated measurements under controlled conditions, aggregate data, compare against growth models, analyze discrepancies, and publish enough details for others to rerun. Empirical results should be verifiable, not merely a chart screenshot or a single average number.

In module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, we analyze correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; we also examine lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Capstone Practice** chapter and focuses on comparing theoretical predictions against reproducible measurements.

After this lesson, you can:

- Translate an asymptotic result into a testable measurement hypothesis.
- Distinguish theoretical models, cost models, and actual running times.
- Design size sequences and workloads to observe growth trends.
- Control data, seeds, initial state, and measurement scope.
- Collect multiple samples and describe variance with appropriate statistics.
- Use growth ratios, normalization, and regression models to compare hypotheses.
- Analyze residuals and recognize regime shifts caused by caches, RAM, or I/O.
- Distinguish discrepancies caused by constants, overhead, noise, and model mismatch.
- Verify correctness and avoid optimizations that render measurements meaningless.
- Produce reports with code, data, and configuration sufficient for others to reproduce.

## 1. Two kinds of evidence and the questions they answer

### 1.1. Theoretical analysis

Theoretical analysis starts from an algorithm description, input assumptions, and a computation model. A result might be:

\[
T(n)=\Theta(n\log n)
\]

This statement says that for sufficiently large sizes and under the chosen model, time grows at the same order as n log n. It does not state milliseconds on a specific machine. Nor does it say the timing curve must look perfectly like n log n at every size.

### 1.2. Empirical measurement

Empirical measurement records time, memory, reads/writes, or throughput of a concrete program. A result like “median 42 ms at n=100,000” is meaningful only alongside:
- Program version.
- Machine and environment configuration.
- Data and data-generation method.
- Clock start/stop boundaries.
- Warm-up count and sample count.
- Reported statistics.

A few measurements do not by themselves prove asymptotic complexity.

### 1.3. Reconciling does not mean forcing two results to match

The goal is testing whether measured trends are compatible with predictions in the stated domain and conditions. When they differ, investigate causes:
- Domain of n not yet large enough for dominant terms to take over.
- Large hidden constants.
- Measurement or setup costs not separated out.
- Workload unrepresentative of the analyzed case.
- RAM model omitting cache, allocation, or I/O.
- Implementation bug or executing a different algorithm than described.
- Measurement noise or bias.

### 1.4. Three questions to keep separate

1. Is the algorithm correct?
2. How does the theoretical model predict resource usage grows?
3. How does the implementation run in a specific environment?

Fast results cannot substitute for correctness proof, nor can benchmarks substitute for worst-case bounds.

## 2. Turning asymptotic results into empirical hypotheses

O, Omega, or Theta notation alone is usually insufficient to design an experiment. One must specify observable quantities and test ranges.

### 2.1. From Theta to growth shapes

If analysis yields:

\[
T(n)=\Theta(n)
\]

we expect time to grow linearly in regions where the model and workload apply. When n doubles, the ratio T(2n)/T(n) tends toward 2, provided constants and overhead do not distort the measured range.

If:

\[
T(n)=\Theta(n^2)
\]

the corresponding ratio tends toward 4.

If:

\[
T(n)=\Theta(n\log n)
\]

the ratio is:

\[
\frac{T(2n)}{T(n)}
\approx
\frac{2n\log(2n)}{n\log n}
=
2\left(1+\frac{\log 2}{\log n}\right)
\]

The ratio exceeds 2 and decreases toward 2 as n increases.

### 2.2. From O to upper-bound hypotheses

If only:

\[
T(n)=O(n^2)
\]

is proved, time does not have to grow near n². The algorithm might actually be linear on the measured workload or have a tighter smaller bound. Thus hypotheses should reflect what was actually proved: do not refute O(n²) merely because data grows slower.

### 2.3. Stating the domain of applicability

A prediction should look like:

> For random inputs of n elements, array representation in RAM, and measuring only core processing, the algorithm's comparison count is expected to grow as Theta(n log n). Experiments will test timing trends across sizes fitting in RAM.

This sentence specifies:
- Workload.
- Parameters.
- Theoretical quantity.
- Measurement scope.
- Hardware regime.

### 2.4. Distinguishing operation counts from running time

If comparison count is proved to be Theta(n log n), empirical running time can still incur memory access and branch costs. To reconcile directly, one can measure both:
- Counted comparisons or operations.
- Actual running time.

Operation counts align closer with theoretical models; running time reflects the full system.

### 2.5. Falsifiable hypotheses

A useful hypothesis must state what counts as consistent or inconsistent. Examples:
- Ratio T(2n)/T(n) approaches 2.
- Comparisons divided by n log n stabilize over sufficiently large sizes.
- Once data exceeds RAM, running time exhibits a sharp inflection point.
- Auxiliary space grows linearly with n.

Arbitrary percentage thresholds are unnecessary. However, charts, statistics, and interpretation criteria must be defined beforehand.

## 3. Choosing input variables and size ranges

### 3.1. Varying the right parameters

If theory depends on n and m, do not vary only n and conclude about both. Designs can include:
- Holding m fixed and increasing n.
- Holding n fixed and increasing m.
- Scaling both in fixed proportion.
- Testing skewed regimes like m much smaller than n.

For graphs, vary both V and E to separate sparse and dense graphs.

### 3.2. Size sequences

A geometric sequence helps observe growth ratios:

\[
n\in\{n_0,2n_0,4n_0,8n_0,\ldots\}
\]

Its advantage is equal proportional step size. Its drawback is fewer points in transition zones. A hybrid sequence can be used: denser around cache or RAM thresholds.

### 3.3. Small, medium, and large sizes

Select three regimes:
- Small: fixed overhead, function calls, and timer precision can dominate.
- Medium: data fits in cache or RAM, convenient for observing the kernel.
- Large: may exceed cache, RAM, or I/O limits.

Not every experiment needs to hit all regimes. Resource limits must be stated upfront.

### 3.4. Avoiding cherry-picked convenient sizes

Certain sizes can coincide with:
- Block or cache-line sizes.
- Powers of two.
- Dynamic array expansion thresholds.
- Library algorithm-switching thresholds.
- Exact memory capacities.

These thresholds can create real inflection points. Do not pick sizes solely to make plots look smooth.

### 3.5. Repetitions by size

For small n, a single run is too fast so a batch of operations or many repetitions can be timed. For large n, one run may take long enough yet still require multiple samples to characterize variance.

Keep measurement methods consistent or explicitly document how batch counts change per sample.

## 4. Designing representative workloads

### 4.1. Input structure affects execution paths

At the same n, different data can produce different operation counts:
- Sorted arrays.
- Random arrays.
- Reverse-sorted arrays.
- Many duplicate elements.
- Skewed distributions.
- Sparse or dense graphs.
- Strings with long or short common prefixes.

If an algorithm has differing best-case, average-case, and worst-case behavior, craft datasets for each case.

### 4.2. Tying workloads to the analysis model

If analyzing worst-case, construct or describe inputs triggering worst-case behavior. Ordinary random datasets do not suffice to test worst-case.

If analyzing expectation under a uniform distribution, the data generator must genuinely produce that distribution or have documented bias.

### 4.3. Seeds and data reproduction

Record random generator seeds. The same seed, generator algorithm, and version normally allow regenerating identical inputs.

If data comes from real datasets, record version identifiers, sources, cleaning rules, and checksums when shareable.

### 4.4. Identical inputs when comparing

When comparing two algorithms, use the same input set or identical copies. If an algorithm mutates its input, create fresh copies outside the timed region for each sample.

Never give algorithm A a random array while giving B a sorted array.

### 4.5. Synthetic vs. real workloads

Synthetic data provides parameter control and reproducibility. Real workloads evaluate representativeness. A solid study can use both:
- Synthetic data for controlled trend verification.
- Real workloads for operational value assessment.

State clearly which conclusions apply to which data type.

## 5. Controlling scope and measurement conditions

### 5.1. Defining the timed region

Before running, write explicitly:
- Which operation immediately precedes timer start.
- Which operation precedes timer stop.
- Whether data generation is inside.
- Whether preprocessing is inside.
- Whether allocation or copying is inside.
- Whether validation and output printing are inside.

### 5.2. Timing stages separately

If an application has a pipeline, time each stage:
- Data loading.
- Normalization.
- Preprocessing.
- Core algorithm.
- Verification.
- Output emission or transfer.

The sum of independent stage times may not equal end-to-end time due to overlap, cache effects, or synchronization. Measure end-to-end directly if that is the reported metric.

### 5.3. Clocks and synchronization

Use monotonic clocks for elapsed intervals. For asynchronous tasks, stop the timer only after work actually completes if measuring completion time.

For parallel programs, include waiting for all workers to finish. For GPUs, use appropriate runtime events or synchronization.

### 5.4. Warm-up vs. cold-start

Measure cold-start if users genuinely pay startup overhead. Measure steady-state if targeting continuous processing after warm-up. Do not mix both sample types into one statistic without separation.

### 5.5. Cache state

Document whether data is reused or refreshed. Warm cache and cold cache are distinct scenarios. If cache state cannot be controlled, record it as a source of variance.

### 5.6. Resource isolation

Limit background processes, avoid concurrent benchmarks, and record CPU/worker policies if any. A completely idle machine is not always mandatory; what matters is documenting the environment and keeping comparisons consistent.

## 6. Collecting multiple samples and describing variance

### 6.1. One measurement is insufficient

Running time is affected by schedulers, caches, GC, page faults, thermals, and other processes. A single sample cannot describe a distribution.

### 6.2. Warm-up and formal samples

Separate warm-up runs from analyzed samples. Record counts of each. If each measurement times a batch of K operations, record K as well.

### 6.3. Median and mean

Mean:

\[
\bar t=\frac{1}{r}\sum_{i=1}^{r}t_i
\]

Median is less sensitive to extreme slow runs. Report both when useful. For services, high percentiles like P90 or P99 may matter more than the mean.

### 6.4. Dispersion

Report standard deviation, IQR, or appropriate confidence intervals. When samples are skewed, mean and standard deviation may poorly summarize distribution shape.

### 6.5. Do not drop outliers arbitrarily

If a sample is unusually slow:
1. Check logs and system state.
2. Determine whether harness bugs or interfering processes occurred.
3. Apply predefined exclusion rules if any exist.
4. Record how many samples were excluded and why.

When studying real-world latency, outliers can be a critical part of the result.

### 6.6. Sample size and stability

No single repetition count suits every benchmark. Increase sample count until median estimates or confidence intervals are stable enough for the goal. State how sample size was chosen rather than merely saying “ran many times.”

## 7. Normalizing data to compare models

Absolute times carry machine and implementation factors. Normalization reveals growth shapes.

### 7.1. Normalizing by predicted function

If predicting g(n), compute:

\[
Q(n)=\frac{T(n)}{g(n)}
\]

If T(n)=Theta(g(n)) and conditions fit, Q(n) can stay within a constant range for sufficiently large n.

Examples:
- For linear prediction, inspect T(n)/n.
- For n log n, inspect T(n)/(n log n).
- For quadratic, inspect T(n)/n².

Do not expect Q(n) to be flat across all n because lower-order terms and overhead can dominate.

### 7.2. Normalizing by counted operations

If theory predicts comparison count C(n), measure C(n) directly and compute:

\[
R(n)=\frac{C_{\text{measured}}(n)}{g(n)}
\]

This often checks the algorithmic model more closely than wall time. Ensure counters do not alter program behavior significantly; use a separate instrumented build.

### 7.3. Doubling ratios

Compute:

\[
\rho(n)=\frac{T(2n)}{T(n)}
\]

Reference trends in the asymptotic regime:
| Model | Ideal ratio for large n |
|---|---:|
| Theta(1) | 1 |
| Theta(log n) | approaches 1 |
| Theta(n) | 2 |
| Theta(n log n) | approaches 2 from above |
| Theta(n²) | 4 |
| Theta(n³) | 8 |

For logarithms, exact ratios depend on base while ratios of same-base expressions do not change.

### 7.4. Ratios can mislead at small n

If:

\[
T(n)=a+bn
\]

then:

\[
\frac{T(2n)}{T(n)}
=
\frac{a+2bn}{a+bn}
\]

When a is large relative to bn, the ratio is near 1 even though the n-dependent part is linear. As n grows, the ratio approaches 2.

Thus complexity cannot be identified from a single ratio at small sizes.

### 7.5. Baseline normalization

One can divide algorithm A's time by baseline B on the same inputs:

\[
S(n)=\frac{T_A(n)}{T_B(n)}
\]

This ratio indicates relative performance on the measured environment and workload. It does not by itself tell the asymptotic order of A or B.

## 8. Comparing via growth models and regression

### 8.1. Model with coefficients and overhead

A simple empirical model can be:

\[
T(n)=a+b\,g(n)+\varepsilon
\]

Where:
- a represents roughly fixed overhead.
- b is an implementation- and machine-dependent coefficient.
- g(n) is the hypothesized growth function.
- \(\varepsilon\) is noise or model error.

This is an approximate model for the measured range, not the definition of Big-O.

### 8.2. Comparing hypotheses

Several candidate functions can be tested:
- 1.
- log n.
- n.
- n log n.
- n².
- n³.

For each function, fit coefficients on the same dataset and compare residuals or fit criteria. Do not pick a model solely for highest R²; multi-parameter functions can overfit.

### 8.3. Log-log transformation

If:

\[
T(n)\approx c n^p
\]

take logarithms:

\[
\log T(n)\approx\log c+p\log n
\]

The slope of log T against log n estimates p. However, if overhead a exists or data crosses cache regimes, the log-log curve bends and slope shifts.

### 8.4. n log n is not a fixed power

Over a narrow range of n, n log n can look like n^p with p slightly above 1. Therefore log-log regression on few points cannot reliably distinguish linear, n log n, and n^1.1.

Combine ratios, normalization, wide size ranges, and algorithmic reasoning.

### 8.5. Splitting data for model selection

Testing many functions on the same dataset and picking the prettiest risks overfitting. One can:
- Use a subset of sizes to select the model.
- Use held-out sizes to test predictions.
- Compare predictive accuracy on points unused during fitting.

The goal is testing explanatory and predictive power, not making charts look tidy.

## 9. Analyzing residuals and inflection points

### 9.1. What is a residual?

For a predicted model \(\hat T(n)\), the residual is:

\[
e(n)=T_{\text{observed}}(n)-\hat T(n)
\]

Residuals show where the model deviates. Inspect residuals across n, not just a single aggregate number.

### 9.2. Relative error

One can compute:

\[
e_{\text{rel}}(n)=
\frac{T_{\text{observed}}(n)-\hat T(n)}
{\hat T(n)}
\]

Relative error is useful when times span orders of magnitude. However, if \(\hat T(n)\) is tiny or near zero, the ratio becomes unstable.

### 9.3. Structured residuals

If residuals are positive at all small sizes and shrink, the model may lack fixed overhead. If residuals jump sharply past a threshold, a regime change such as cache misses, paging, or I/O may have occurred.

Random residuals around 0 are more consistent with a model capturing the main trend, though they do not prove the model correct.

### 9.4. Inflection points

A timing curve can span multiple regimes:
- L1/L2 cache.
- Last-level cache.
- RAM.
- External storage.

When data crosses a tier, latency or throughput changes. One simple function may fail to describe the entire domain.

### 9.5. Do not force a single curve

If an inflection point exists, report piecewise models or explain the system cause. Splitting domains must have technical grounds such as working-set size, memory limits, or workload changes—not merely improving curve fit.

## 10. Hidden constants and overhead

### 10.1. Asymptotic notation drops constants

Two algorithms both Theta(n log n) can have times:

\[
T_A(n)=5n\log n+20n
\]

\[
T_B(n)=40n\log n+2n
\]

Over a finite range of n, A can be substantially faster. Asymptotics do not predict specific constants.

### 10.2. Fixed overhead

A program can spend time initializing runtime, spawning workers, allocating buffers, or invoking APIs. At small n, this portion dominates.

An empirical model can include constant a for overhead, yet do not confuse a with a general theoretical guarantee.

### 10.3. Cache and memory costs

Identical operation counts with different access orders can yield different running times:
- Sequential access leverages locality.
- Random access incurs cache misses.
- Pointer-heavy structures incur many dereferences.
- Working sets exceeding cache shift throughput.

### 10.4. Vectorization and compilers

Compilers can:
- Vectorize loops.
- Inline functions.
- Eliminate redundant computations.
- Reorder instructions.
- Select different library paths or algorithms by size.

Record compiler, optimization flags, and version. When comparing, do not vary multiple factors at once.

### 10.5. Branch prediction

Predictable branches can run faster than random data-dependent branches despite similar comparison counts. If benchmarks reveal gaps, measure branch misses or design workloads controlling branch predictability.

## 11. Comparing time, space, and operation counts separately

### 11.1. Time

Measure wall-clock time when interested in completion time; measure CPU time when interested in CPU work. For parallel algorithms, total CPU time can exceed wall time.

### 11.2. Space

Measure peak resident memory, heap allocation, allocated bytes, or auxiliary space depending on the question. Do not conflate:
- Total bytes allocated.
- Live memory.
- Peak memory.
- Logical structure capacity.

### 11.3. Operation counts

Counters can be instrumented for:
- Comparisons.
- Assignments.
- Element accesses.
- Recursive calls.
- Logical read/write counts.

Instrumented counters add overhead; use a separate build and do not compare wall times directly against optimized builds if instrumentation alters behavior.

### 11.4. I/O

Record blocks or bytes read/written, request counts, throughput, and latency. One logical read does not necessarily correspond to one physical device access.

### 11.5. Parallelism

Measure work, span if tooling permits, wall time, CPU time, speedup, efficiency, and communication. Do not infer parallel efficiency from worker count alone.

## 12. Example 1: reconciling a linear algorithm

Suppose an algorithm scans an array and counts positive elements.

### 12.1. Prediction

Pseudocode:

    count = 0
    for x in A:
        if x > 0:
            count = count + 1

There are n elements, each checked once. Check count is n and RAM time is Theta(n). Auxiliary space is O(1).

### 12.2. Measurement design

- Generate the array before the timed region.
- Use identical arrays across builds.
- Time only the scan loop.
- Verify count after stopping the timer.
- Use multiple n and multiple seeds.
- Report median and quantiles.

### 12.3. Ratio prediction

When n doubles, check count doubles exactly. Wall time does not necessarily double exactly due to overhead and cache.

### 12.4. Normalization

Compute T(n)/n. If the measured range is large enough and workload is steady, the ratio can fluctuate around a relatively stable level.

If T(n)/n drops sharply at small sizes, fixed overhead is likely being amortized across more elements.

### 12.5. Interpretation

If time grows nearly linearly while peak memory jumps unusually, the benchmark or runtime may be copying data. Memory results require separate explanation.

## 13. Example 2: reconciling n log n and n²

Suppose we compare two sorting methods on identical inputs.

### 13.1. Prediction

Algorithm A has a Theta(n log n) comparison model. Algorithm B has Theta(n²) worst-case, and the chosen workload triggers near-worst-case behavior.

### 13.2. Choosing the n sequence

Use multiple growing sizes, e.g., n, 2n, 4n, 8n, stopping before hitting resource limits. Add denser points around where the two algorithms swap time rankings.

### 13.3. Normalization

For A, inspect:

\[
Q_A(n)=T_A(n)/(n\log_2 n)
\]

For B, inspect:

\[
Q_B(n)=T_B(n)/n^2
\]

If the model and range are large enough, the ratios can stabilize relatively. They are not required to equal each other or a specific theoretical constant.

### 13.4. Crossover point

Even though A has a better asymptotic order, B can be faster at small n due to lower constants and simpler code. The crossover depends on implementation and machine.

### 13.5. Avoiding overstatement

If B cannot run at very large n, data cannot directly measure the asymptotic regime. One can combine theoretical analysis with data from feasible sizes, while stating the bounds clearly.

## 14. Example 3: sparse and dense graphs

Suppose BFS uses adjacency lists.

### 14.1. Prediction

Time:

\[
T(V,E)=\Theta(V+E)
\]

Auxiliary space for visited and queue is O(V), excluding input adjacency lists.

### 14.2. Two data families

- Sparse graphs: E=Theta(V).
- Dense graphs: E=Theta(V²).

Using only sparse graphs shows near-linear scaling in V. That does not mean BFS has O(V) worst-case.

### 14.3. Design

Increase V within each family, keeping edge-generation rules and seeds consistent. Record actual E for each graph. Measure traversal time and peak memory separately.

### 14.4. Normalizing by V+E

Compute:

\[
Q(V,E)=T(V,E)/(V+E)
\]

If representation and workload are steady, the ratio can stay relatively stable. If not, check cache locality, degree distribution, list allocations, and queue overhead.

### 14.5. Properly scoped conclusions

Report both data families separately. Do not use sparse graphs to claim performance on dense graphs.

## 15. Example 4: memory-induced inflection points

An array-scanning algorithm has Theta(n) RAM time, yet the working set grows steadily.

### 15.1. Simple prediction

If each element is read once, operation count is n. The RAM model gives a linear bound.

### 15.2. Possible observation

At small n, the array fits in cache. At larger n, data sits in RAM and incurs higher access latency. Beyond RAM, paging or I/O can cause time to spike sharply.

### 15.3. Analysis

The timing curve may consist of multiple linear segments with different slopes, or an inflection point. Operation count remains linear, yet wall time is no longer captured by a single constant cost per access.

### 15.4. Follow-up experiments

Measure:
- Cache misses if tools support it.
- Bytes read from RAM or storage.
- Page faults.
- Peak working set.
- Time vs. size across cache and RAM thresholds.

Collect only counters tied to the hypothesis rather than every available counter.

## 16. Example 5: amortized vs. per-operation time

A dynamic array appends elements and grows capacity geometrically.

### 16.1. Theoretical prediction

A normal append costs O(1). A resizing append can cost O(n). Across m operations, total cost is O(m), so amortized cost per operation is O(1).

### 16.2. Measurement

Record per-append time or batched times. Large spikes appear at capacity expansions. Cumulative average:

\[
A(m)=\frac{\sum_{i=1}^{m}t_i}{m}
\]

can be much smoother than individual operation times.

### 16.3. Avoiding misinterpretation

A few slow appends do not refute O(1) amortization. However, if total time across m operations grows faster than linear under controlled conditions, check the allocation strategy or growth-factor assumptions.

### 16.4. Measuring both latency and total cost

Report:
- Per-append time distribution.
- Number of expansions.
- Total time for m operations.
- Average cost.
- Capacity and copied bytes.

This shows both latency spikes and sequence-level guarantees.

## 17. Reconciling probability and expectation

### 17.1. Identifying the source of randomness

There can be two sources:
- Input data drawn from a distribution.
- Random numbers generated by the algorithm.

State clearly which source is varied and which is fixed.

### 17.2. Estimating expectation

For r independent runs with times t_i:

\[
\hat{\mu}=\frac{1}{r}\sum_{i=1}^{r}t_i
\]

This is the sample estimate of expectation under the sampled distribution. Use enough samples and document the distribution.

### 17.3. Failure probability

For Monte Carlo algorithms, alongside time measure error rate or failure probability per configuration. Increasing repetitions helps estimate small probabilities yet cannot confirm tiny probabilities from few samples.

### 17.4. High-probability vs. expected

Low expected time does not guarantee every run is fast. Reporting high quantiles or tail probability bounds may be necessary.

### 17.5. Seeds and independence

Using the same seed across runs makes samples non-independent in the desired sense. Using different seeds requires recording the list or generation rule. Balance reproducibility and diversity.

## 18. Reconciling parallel algorithms

### 18.1. Work and span predictions

With work W and span S, time on P ideal processors is bounded below by:

\[
T_P\geq\max(W/P,S)
\]

Actual time also incurs scheduling, synchronization, communication, and contention overhead.

### 18.2. Measuring across P levels

Hold workload fixed and vary worker count P over a meaningful sequence. Record wall time and CPU time.

### 18.3. Speedup and efficiency

\[
Speedup(P)=T_1/T_P
\]

\[
Efficiency(P)=Speedup(P)/P
\]

If speedup flattens as P increases, span, communication, or bandwidth may be dominating.

### 18.4. Beware mismatched benchmarks

T1 and TP must measure the exact same work, input, and scope. If T1 excludes setup while TP includes pool creation, speedup is distorted.

### 18.5. Strong scaling vs. weak scaling

- Strong scaling: hold total problem size fixed, increase P.
- Weak scaling: scale problem size with P to keep per-worker workload roughly constant.

These two experiments answer different questions. State the scaling type explicitly.

## 19. Analyzing memory and other resources

### 19.1. Reconciling auxiliary space

If theory predicts O(n), measure peak memory against n. The ratio peak/n can stabilize for large n, though allocator and runtime add overhead.

### 19.2. Total allocation is not peak

Total bytes allocated over time can vastly exceed simultaneous live memory. Specify the metric:
- Allocation volume.
- Live heap.
- Peak resident set.
- Stack usage.
- GPU memory.

### 19.3. Non-time resources

Algorithms with similar running times can differ in:
- Comparison counts.
- Allocation counts.
- Bytes transferred.
- I/O blocks.
- Locks or synchronization events.

Pick metrics matching the bottleneck under investigation.

### 19.4. Units and measurement methods

Specify bytes, KiB, MiB, or GiB; distinguish decimal and binary units if needed. Record the tool and sampling instant.

## 20. Investigation workflow when theory and measurements diverge

When data mismatches predictions, do not rush to alter conclusions. Follow a systematic checklist.

### 20.1. Confirm program correctness

- Check outputs on small tests.
- Compare against a reference solution.
- Check edge cases.
- Verify no bugs or skipped branches exist.

### 20.2. Confirm benchmark measurement accuracy

- Check start/stop boundaries.
- Exclude out-of-scope data generation or output emission if needed.
- Wait for asynchronous tasks to finish.
- Ensure the compiler did not optimize computations away.
- Verify input state across repeated runs.

### 20.3. Confirm parameters

- Does n truly measure data size?
- Was an m or q parameter omitted?
- Does bit count grow with n?
- Does data have unexpected structure?
- Does edge count E actually obey the assumed relation?

### 20.4. Inspect the size range

The measured range may be too small to see dominant terms, or too large so cache, RAM, and I/O shift regimes. State the range and locate inflection points.

### 20.5. Check constants and overhead

If the curve has form a+b g(n), a can dominate small n. Measure a suitable baseline to estimate overhead, while avoiding mechanically subtracting measurements taken under mismatched conditions.

### 20.6. Check access patterns

Two implementations can share operation counts while differing in locality. Inspect cache misses, branch misses, allocations, or transferred bytes if evidence warrants.

### 20.7. Check the model

The RAM model may be too simple. For external-memory data, use I/O; for big integers, use bit complexity; for operation sequences, use amortized analysis; for randomized algorithms, use probability; for parallel programs, use work/span.

### 20.8. Record negative results

If a hypothesis is unsupported, document it. Negative results are valuable when experimental design, data, and limits are transparent.

## 21. Avoiding bias in design and interpretation

### 21.1. Cherry-picking sizes

Reporting only n values that make curves look nice creates false impressions. Define size sequences beforehand or explain every excluded point.

### 21.2. Running repeatedly and picking only the fastest

Best observed time ignores noise and misrepresents typical latency. Choose statistics upfront and report distributions.

### 21.3. Changing multiple factors simultaneously

Changing algorithm, compiler, optimization flags, thread counts, and inputs at once makes it impossible to tell what caused differences. Vary one factor at a time or use controlled experimental designs.

### 21.4. Reusing mutated data

Already-sorted inputs, warm caches, or updated states make subsequent runs differ from the first. Refresh state according to the goal and document the procedure.

### 21.5. Overfitting models

A multi-parameter function can fit a few points perfectly. Prefer simple models grounded in theory, validate on held-out sizes, and interpret parameters.

### 21.6. Confusing correlation with causation

A sudden timing jump at larger sizes does not prove cache caused it. Counters, intervention experiments, or independent evidence are needed to support explanations.

### 21.7. Generalizing beyond workloads

Results on random data do not automatically represent worst-case or production data. State conclusion scope clearly.

## 22. Reproducible reporting

A reproducible report lets others know precisely what to run and how to interpret results.

### 22.1. Algorithm description

Record:
- Description or source code.
- Commit version or hash.
- Data structures.
- Compiler/runtime.
- Optimization flags.
- Library dependencies.

### 22.2. Environment description

Record:
- CPU, core and thread counts.
- RAM and storage devices.
- GPU if any.
- OS and kernel.
- Runtime, compiler, and versions.
- Power policies, affinity, and worker counts if relevant.

### 22.3. Data description

Record:
- Sizes of each parameter.
- Distribution and structure.
- Seeds.
- Data source.
- Generation, cleaning, and storage rules.
- Checksums or version IDs when possible.

### 22.4. Measurement description

Record:
- Measurement scope.
- Timer or tool.
- Warm-up.
- Iteration counts.
- Operations per sample.
- Run ordering.
- Statistics.
- Outlier handling rules.
- Secondary metrics.

### 22.5. Publishing raw data

When possible, archive:
- Every timing sample.
- Corresponding sizes and seeds.
- Environment metadata.
- Error logs and excluded samples.
- Aggregation scripts.
- Charts and tables generated from data.

Do not save only chart images; raw data lets others verify statistics.

### 22.6. Saving run commands

Record exact benchmark commands or configs. If CLI parameters exist, record both defaults and actual values.

### 22.7. Separating observations from interpretation

Report observed results first, then interpretation. Never write a hypothesis as if it were measured data.

## 23. Table and chart templates

### 23.1. Timing table template

| n | Samples | Median | P90 | Min | Max | Unit |
|---:|---:|---:|---:|---:|---:|---|
| 1,000 | r | measured | measured | measured | measured | ms |
| 2,000 | r | measured | measured | measured | measured | ms |
| 4,000 | r | measured | measured | measured | measured | ms |
| 8,000 | r | measured | measured | measured | measured | ms |

Cells marked “measured” must be replaced by actual experimental numbers. Tables are not fabricated data.

### 23.2. Log-log plots

Log-log plots help spot power-law shapes. X-axis is log n, Y-axis is log T(n). Slope near p suggests an n^p model in the observed range.

Do not use this slope as proof; overhead, inflection points, and n log n can bend curves.

### 23.3. Normalized plots

Plot T(n)/g(n) against n for each hypothesis. If a model fits, the ratio may stabilize over large enough sizes. Compare functions on the same axes or separate panels to avoid misleading scales.

### 23.4. Residual plots

Plot absolute or relative residuals against n. Structured trends signal missing model terms or inflection points.

### 23.5. Error bars

Use confidence intervals, IQR, or quantiles to show variance. Label clearly what error bars represent; never label generically as “error.”

## 24. End-to-end practice workflow

1. **State the question.** Testing a theoretical bound, comparing two implementations, or measuring end-to-end performance?
2. **Record assumptions.** Computation model, input types, distributions, state, and size ranges.
3. **Select parameters.** Identify n, m, V, E, q, bit counts, B, or P to vary.
4. **Formulate predictions.** Write function g(n,...) and specify predicted quantities.
5. **Select workloads.** Include representative, edge, and worst-case inputs as appropriate.
6. **Generate reproducible data.** Record seeds or dataset identifiers.
7. **Define boundaries.** Separate generate, setup, core, verify, and output.
8. **Verify correctness.** Run tests before collecting performance data.
9. **Warm-up and sample.** Record warm-up counts and formal sample counts.
10. **Measure relevant metrics.** Time, memory, operation counts, I/O, or work/span.
11. **Compute summary statistics.** Median, quantiles, dispersion, and appropriate confidence intervals.
12. **Normalize.** Compute T/g(n), doubling ratios, or operations per predicted function.
13. **Compare models.** Inspect residuals and test predictive power on held-out sizes.
14. **Investigate discrepancies.** Check benchmark, parameters, constants, cache, I/O, and models.
15. **Report.** Archive code, data, run commands, environment, raw data, and conclusion limits.

## 25. Self-check exercises

### Exercise 1: Meaning of Theta

An analysis proves T(n)=Theta(n log n). What does that predict when n doubles in a sufficiently large regime?

**Reference answer:** Ratio near \(2(1+\log 2/\log n)\), above 2 and approaching 2 from above as n grows. Constants and real overhead can cause deviations in finite ranges.

### Exercise 2: Upper bound

An algorithm is proved only O(n²), yet benchmarks show near-linear time. Is there a contradiction?

**Reference answer:** No. O(n²) is only an upper bound; the algorithm may run faster on the measured workload or have a tighter smaller bound.

### Exercise 3: Size sequences

Why is the sequence n, 2n, 4n, 8n useful?

**Reference answer:** Each step doubles size, making it convenient to observe growth ratios and compare with ideal ratios of common functions.

### Exercise 4: Two parameters

An algorithm has T(n,m)=Theta(n+m). If only n increases while m stays fixed, can we conclude the effect of m?

**Reference answer:** No. m must be varied independently or a multi-regime design used to observe contributions of both.

### Exercise 5: Doubling ratios

With T(n)=a+bn, why can T(2n)/T(n) be near 1 at small n?

**Reference answer:** Fixed overhead a dominates both samples; as n grows, the bn term becomes larger and the ratio approaches 2.

### Exercise 6: Normalization

If predicting Theta(n²), which ratio should be inspected?

**Reference answer:** T(n)/n². In a suitable range, the ratio may stay relatively stable if the model and workload accurately capture costs.

### Exercise 7: Worst-case workload

A benchmark uses random arrays for an algorithm with O(n²) worst-case. Can we say worst-case has been tested?

**Reference answer:** No. Inputs triggering worst-case must be constructed, or a proof must show random data triggers that behavior under a specific model.

### Exercise 8: Outliers

One sample is several times slower. Should it be deleted before computing the median?

**Reference answer:** No. Median is already insensitive to outliers. Investigate the cause and exclude only by predefined, documented rules.

### Exercise 9: Inflection points

Running time jumps rapidly when an array crosses a specific size. What is one likely cause?

**Reference answer:** The working set exceeded cache or RAM, causing changes in cache misses, paging, or I/O. Counters or follow-up experiments are needed to confirm.

### Exercise 10: Log-log regression

Does a slope near 1.2 over a few points prove the algorithm is Theta(n^1.2)?

**Reference answer:** No. Narrow observation ranges, overhead, n log n, and inflection points can produce similar slopes. Combine theory with out-of-sample checks.

### Exercise 11: Amortization

An individual append takes O(n) when expanding the array. Does this refute O(1) amortization?

**Reference answer:** No. Amortized analysis applies to total sequence cost; occasional expensive operations are offset by many cheap operations.

### Exercise 12: Reproducibility

To reproduce a random workload, what information must be saved?

**Reference answer:** Seed, data-generation algorithm, version, and parameters; if using real data, version IDs or checksums plus preprocessing rules.

### Exercise 13: Parallel comparison

Why must T1 and TP measure the exact same scope?

**Reference answer:** If one measurement includes startup or synchronization while the other omits it, speedup is distorted and no longer reflects equal work.

### Exercise 14: Memory

An algorithm allocates 2 GB total yet has 300 MB peak resident memory. Can one report O(2 GB) auxiliary space?

**Reference answer:** One cannot infer that. Total allocation and peak live memory are different metrics; state clearly which quantity and model are used.

### Exercise 15: Negative results

Is a result contradicting a prediction valuable?

**Reference answer:** Yes. When experiments are transparently designed and reported, mismatched results expose wrong assumptions, inflection points, or model limits.

### Exercise 16: Benchmarks vs. proof

If running time quadruples when n doubles across five sizes, is Theta(n²) proved?

**Reference answer:** Not yet. That is empirical evidence over measured samples; asymptotic bounds require theoretical proof.

### Exercise 17: Residuals

What might positive and rapidly growing residuals at large sizes suggest?

**Reference answer:** The model underpredicts, possibly omitting costs or hitting inflection points such as cache, RAM, I/O, or allocation.

### Exercise 18: Model selection

An algorithm manipulates integers with millions of bits. Is the word-RAM model sufficient?

**Reference answer:** Not if arithmetic cost by representation length needs to be captured. Bit complexity analysis or a suitable big-integer model is required.

## 26. Key takeaways

Reconciling theory and experiments starts with a clear hypothesis: which growth function, parameters, workload, resource, and range. Asymptotic notation describes model-based trends; benchmarks measure one implementation in one environment. Both sides need not match pointwise, yet every discrepancy should be explained with evidence or noted as unresolved.

Reproducible experimental design requires controlling data, seeds, state, timing boundaries, warm-up, sample counts, and configuration. Use multiple sizes, workloads matched to the analyzed case, and separate measurements for time, memory, operation counts, I/O, or work/span. Report medians, quantiles, dispersion, and raw data; do not cherry-pick nice points or drop outliers arbitrarily.

To compare models, inspect T(2n)/T(n) ratios, T(n)/g(n) normalization, regression, and residuals. These tools help spot trends and inflection points, yet do not replace proof. Constants, overhead, caches, compilers, locality, and resource limits can alter measured shapes over finite domains.

A solid result lets others rerun and verify: providing code, data or generators, configs, run commands, measurement methodology, raw data, and conclusion limits. When theory and experiments diverge, check correctness, benchmarks, parameters, workloads, models, and environment in order. Record mismatches as well; they serve as evidence to refine models and deepen understanding of the algorithm.
