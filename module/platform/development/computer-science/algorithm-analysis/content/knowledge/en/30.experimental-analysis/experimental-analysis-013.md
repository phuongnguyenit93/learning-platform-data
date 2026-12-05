# Fair comparisons across implementations under identical output criteria

A benchmark is meaningful only when implementations solve the same problem, under identical input conditions, and by the same evaluation criteria. If one program processes less data, returns less accurate results, runs on different hardware, or is measured in a more favorable cache state, shorter running time does not prove the algorithm is better.

Empirical comparison must start from equivalence of outputs. Both implementations must preserve identical semantics, satisfy identical correctness constraints, and reach the same quality level. Only then should one design workloads, choose metrics, fix the environment, control noise, repeat measurements, and analyze uncertainty.

For instance, an approximation algorithm may run faster than an exact algorithm, yet comparing their times directly without reporting error is unfair. A multithreaded implementation may cut wall-clock time while consuming more CPU; if the goal is response time, that may be an improvement, whereas if the goal is compute cost, CPU time and resource consumption are also needed.

This lesson constructs a reproducible comparison workflow: defining the problem and output contract, building representative datasets, verifying quality, picking metrics and units, fixing the environment, running warm-up and multiple repetitions, using paired designs or randomized order, reporting distributions and uncertainty intervals, and interpreting speedups alongside auxiliary costs. The goal is drawing well-founded conclusions about trade-offs across time, memory, I/O, quality, and resources.

This lesson belongs to the **Empirical Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also examining lower bounds, computational complexity, parallel algorithms, I/O cost, and empirical measurement. Therefore, benchmarks must combine performance measurement with result verification and descriptions of input scale. There are no additional notes for this lesson.

## 1. Objective of a comparison

Suppose we have two implementations \(A\) and \(B\) for the same task. We want to know which is more suitable under defined usage conditions.

A trustworthy comparison must answer four questions:

1. Do both implementations perform the same function and return equivalent results?
2. Are they run on the same workloads and measurement conditions?
3. Do the metrics reflect the objective to optimize?
4. Is the observed difference larger and more stable than measurement noise?

If the first question goes unanswered, speed comparisons can be meaningless. If the second goes unanswered, differences may come from data or environment. If metrics mismatch, conclusions may optimize the wrong goal. If noise is ignored, one faster run may simply be luck.

### 1.1. Separating algorithmic questions and implementation questions

Two common comparison types exist:

- **Algorithm comparison:** two different algorithms solving the same problem, such as Merge Sort and Heap Sort.
- **Implementation comparison:** the same algorithm differing in data structures, language, compiler, memory management, or parallelism.

Both algorithm and implementation can be compared simultaneously, provided which factors change is clearly documented. If A uses a different algorithm, different language, and different hardware from B, the entire difference cannot be attributed to one cause.

### 1.2. Defining hypotheses before measuring

A specific hypothesis helps pick the right measurements.

Examples:

- B uses less wall-clock time than A on large arrays.
- B reduces peak memory without increasing error counts.
- B increases throughput under concurrent load while keeping p99 latency within threshold.
- B uses less I/O when data exceeds main memory.

Do not formulate vague hypotheses like "B is better". An implementation can be faster yet consume more memory, or save CPU yet worsen tail latency.

## 2. Defining the same problem and same semantics

Before benchmarking, write a functional contract for the task.

The contract should describe:

- Input types and value domains.
- Output format.
- Validity conditions and boundary input behavior.
- Error-handling rules.
- Result ordering if order matters.
- Required numerical precision.
- Memory, time, or state constraints.
- Permitted side effects.

### 2.1. Semantically identical outputs

Two implementations need not produce identical bytes if the contract allows multiple equivalent representations. For instance, two result sets can be returned in different orders if the API specifies order does not matter.

Conversely, if order is part of the contract, comparing only element sets is insufficient.

Define explicit equivalence checks:

- Exact comparison for integers or discrete results.
- Structural comparison after canonicalization when order does not matter.
- Floating-point comparison within absolute/relative tolerances if permitted by the contract.
- Comparing solution sets or objective values when multiple valid solutions exist.

### 2.2. Identical handling of boundary cases

Test suites must include:

- Empty inputs.
- Single element.
- Minimum and maximum permitted values.
- Duplicate elements.
- Already sorted or reversed data.
- Negative values, zeros, or special values if allowed by domain.
- Sizes right at branch-switching thresholds.
- Malformed inputs or missing fields.

An implementation running fast because it skips input validation or mishandles edge cases is not a better implementation.

### 2.3. Separating correctness checks from timing

A benchmark harness should have two phases:

1. Run correctness tests on test inputs and confirm equivalent results.
2. Run performance measurements on selected workloads under the same contract.

Do not count result-comparison time for one implementation while omitting it for another. If verification cost is part of the real product, measure it separately or include it in both under identical rules.

## 3. Identical quality levels for approximation algorithms

Not every algorithm returns an identical exact result. An approximation algorithm may run faster by accepting larger errors.

In that case, the fair condition is equal quality levels or equal error budgets.

### 3.1. Quality must be quantified

Examples:

| Problem | Quality criteria |
|---|---|
| Optimization | Objective value or approximation ratio |
| Approximate search | Recall, precision, accuracy rate |
| Numerical estimation | Absolute/relative error |
| Data compression | Compression ratio and reconstruction error |
| Machine learning | Metrics on the same test set |
| Graphs | Validity of paths, matchings, or cuts |
| Service systems | Error rate and latency SLO |

### 3.2. Comparing at the same quality threshold

Suppose A has 0.1% error and B has 2% error. Comparing time alone can make B look faster simply because it performs less work.

Two suitable presentation methods:

- Fix the error threshold, tune parameters so each implementation reaches the same quality, then compare cost.
- Plot time–quality trade-off curves rather than picking one point.

For approximation algorithms, record both empirical quality and theoretical guarantees if available.

### 3.3. Quality across input distributions

An algorithm can achieve good quality on common data yet poor quality on rare groups. Thus, beyond aggregate metrics, inspect quality by group:

- Input size.
- Data type.
- User group.
- Difficulty level.
- Frequency or skew.
- Boundary cases.

Reporting only the average can mask a group with very poor outcomes.

## 4. Identical workloads and datasets

A workload is the set of inputs and how they arrive during use. Using the same dataset is a baseline requirement for reducing variance between A and B.

### 4.1. Stratifying by size

Do not measure only one size \(n\). Choose multiple levels representing operational scale:

- Small: checks initialization cost and overhead.
- Medium: represents common tasks.
- Large: reveals growth trends.
- Very large: finds memory, I/O, or scalability limits.

Specify sizes in meaningful units: elements, edges, queries, bytes, records, or tasks.

### 4.2. Covering diverse input shapes

Two inputs of the same size can incur different costs. For sorting, for example:

- Already ascending.
- Descending.
- Random.
- Many duplicate elements.
- Nearly sorted.
- Skewed distributions.

For graphs, distinguish sparse/dense graphs, community structure, long paths, large hubs, or small connected components.

### 4.3. Using the same dataset

Generate datasets once, save them or fix seeds, then feed identical data to A and B.

Do not generate new random data per implementation if aiming for paired comparisons on the same input. To assess sensitivity across multiple datasets, create a fixed set of seeds and run both A and B on each seed.

### 4.4. Synthetic workloads and real traces

- **Synthetic workloads:** allow controlling size, distribution, and boundary cases.
- **Real traces:** reflect data structures observed in operation.

The two complement each other. Synthetic workloads help control variables; real traces help assess representativeness. Describe how data was generated or collected, and avoid test sets tailored exclusively to favor one implementation.

## 5. Choosing metrics and units

Metrics must match the goal. A good benchmark can measure multiple dimensions, yet must designate the primary metric upfront.

### 5.1. Wall-clock time

Measures time from task start to completion, including waiting and any costs within the measured scope.

Appropriate when caring about user wait time or pipeline completion time.

### 5.2. CPU time

Measures total CPU time consumed. For parallel programs, CPU time can exceed wall-clock time because multiple cores work simultaneously.

Appropriate when caring about CPU work or compute cost.

### 5.3. Throughput

Throughput is completed work units per unit time, e.g.:

\[
Throughput=\frac{\text{completed requests}}{\text{measurement duration}}.
\]

Define work units clearly and count only valid completed requests.

### 5.4. Latency and quantiles

Latency measures duration of a single request. For multi-request systems, report:

- Median (p50).
- p90 or p95.
- p99 or p99.9 when tail latency matters.
- Timeout and error rates.

The mean does not fully describe distributions. A few very slow requests may barely affect the mean while sharply elevating p99.

### 5.5. Memory

One can measure:

- Peak resident memory (RSS).
- Heap allocation.
- Total allocated bytes.
- Allocation counts.
- Temporary memory.
- Long-lived retained data volume.

Keep measurement methods consistent and distinguish process memory from whole-system memory.

### 5.6. I/O and traffic

For large-data algorithms, also measure:

- Bytes read/written.
- Disk access counts.
- Page faults.
- Network round trips.
- Bandwidth utilized.
- Cache misses if measurement tools are reliable.

### 5.7. Energy and cost

If operational goals apply, measure energy, CPU-hours, cloud cost, or cost per request. Document conversion methods and calculation scope.

### 5.8. Metric selection table

| Objective | Primary metric | Secondary metrics |
|---|---|---|
| Single task | Wall time | CPU time, peak memory |
| Interactive service | p95/p99 latency | Throughput, error rate |
| Batch processing | Total wall time | CPU time, I/O |
| Resource optimization | CPU-hours or peak memory | Throughput |
| Approximation algorithm | Time at same error bound | Error distribution |
| Parallel algorithm | Speedup, efficiency | Work, CPU time, memory |

Do not pick metrics after seeing results and retain only metrics making a favorite implementation look better.

## 6. Fixing the measurement environment

Hardware and software directly impact results.

### 6.1. Hardware

Record:

- CPU model and core count.
- RAM and NUMA configuration.
- Disk type.
- GPU if present.
- Architecture and instruction sets.
- CPU frequency or frequency scaling policy.
- Operating system and kernel.
- Container or VM resource limits.

If A runs on a faster machine than B, results cannot be used to conclude about code alone.

### 6.2. Software

Record:

- Compiler or runtime version.
- Optimization flags.
- Library versions.
- Build configuration.
- OS version.
- Thread configuration.
- Garbage collector or JIT settings if relevant.

Do not build A in release mode and B in debug mode and compare times.

### 6.3. Background load

Other tasks on the machine can compete for CPU, RAM, cache, and I/O. Whenever possible:

- Use a dedicated benchmark machine or environment.
- Disable unnecessary background tasks.
- Keep background load equal between A and B.
- Monitor CPU utilization and I/O wait.
- Document noisy runs rather than silently dropping them.

If the goal is performance in a real multitasking environment, describe background load as part of the workload instead of trying to eliminate it.

### 6.4. Identical resource limits

Comparisons must use identical core counts, memory limits, CPU quotas, thread counts, and timeouts. If one implementation is permitted GPUs or more machines, present that as a separate configuration and include resource costs.

## 7. Warm-up, JIT, and cache state

The first run may include startup costs absent in subsequent runs.

### 7.1. Warm-up

Warm-up runs several iterations before measuring to:

- Load libraries.
- Initialize the runtime.
- Warm up the JIT compiler.
- Populate caches and data structures.
- Complete lazy initialization.

If the real workload consists mainly of single short runs, initialization cost is part of the product and should not be stripped away. Measure both cold-start and steady-state when both matter.

### 7.2. Warm cache and cold cache

Warm caches can speed up subsequent runs. Decide whether measuring:

- Cold-cache: starting with cache cooled by a defined procedure.
- Warm-cache: measuring under cached data conditions.
- Mixed workload: simulating operational hot/cold access ratios.

Never cool caches for A while keeping caches warm for B.

### 7.3. JIT and garbage collection

For runtimes with JIT or garbage collectors:

- Separate startup time from steady-state time.
- Run warm-up under identical rules.
- Log GC pauses and allocations.
- Do not delete GC cycles if they genuinely occur in production workloads.
- If measuring pure kernel, state excluded scope clearly.

### 7.4. Initialization and preprocessing

If one implementation needs data preprocessing while another does not, determine the goal:

- If each dataset is queried many times, measure both setup cost and per-query cost.
- If processed only once, count setup in total time.
- If measuring core separately, report both kernel time and end-to-end time.

## 8. Repeating measurements and controlling order

A single run is insufficient to draw conclusions because systems have noise.

### 8.1. Running multiple times

Perform multiple independent repetitions or follow a defined design. Repetition count depends on variability and difference magnitude to detect.

No single fixed number fits every benchmark. One can start with a pilot batch, estimate variability, and then pick repetition counts for reporting goals.

### 8.2. Randomizing order

If always running A first then B, B can benefit from warm caches or suffer from CPU temperature and background load.

Randomize A/B order by block:

- Block 1: B then A.
- Block 2: A then B.
- Block 3: random choice.
- Continue per saved schedule.

The goal is avoiding tying a fixed implementation to a favorable machine state.

### 8.3. Paired experiments

In a paired design, A and B run on the same input or same workload block. For each pair \(i\), record:

\[
d_i=t_{A,i}-t_{B,i}.
\]

Analyzing differences \(d_i\) typically removes variance due to differing input difficulty.

Paired designs are especially helpful when execution time depends strongly on data.

### 8.4. Using the same seed

For randomized algorithms, predefined seeds can create paired trials. However, the same seed does not always produce the same effective random sequence if two implementations consume different numbers of random values.

Distinguish:

- Same seed for reproducibility.
- Same random input for paired comparison.
- Same random value stream, if algorithms can share it without altering semantics.

Do not assume setting the same seed completely controls randomness.

## 9. Designing reproducible benchmarks

A benchmark must save enough information for others to re-run it.

### 9.1. Recording inputs

Save or describe:

- Datasets and checksums.
- Sizes.
- Data generation method.
- Seeds.
- Distributions.
- Trace versions.
- Applied preprocessing.

### 9.2. Recording environment

Save machine config, OS, compiler, flags, libraries, thread count, CPU affinity, and memory limits.

### 9.3. Recording run commands

A benchmark script should contain build commands, parameters, execution order, warm-up, repetitions, and output storage.

Example layout:

~~~text
benchmark/
  datasets/
  build/
  scripts/
    run_all.sh
  results/
    raw.csv
    summary.csv
  environment.txt
  README.md
~~~

This is an illustrative layout. Folder names can differ, yet raw data and environment info must be stored alongside results.

### 9.4. Saving raw data

Do not store only means or a single speedup figure. Retain each individual measurement so you can:

- Inspect outliers.
- Plot distributions.
- Recompute statistics.
- Detect run-order drift.
- Compare different aggregation methods.

## 10. Benchmark harness and output verification

A harness should apply the same sequence to every implementation.

~~~text
BENCHMARK(implementations, datasets, repetitions):
    for dataset in datasets:
        reference = trusted_result(dataset)

        for impl in implementations:
            output = run_correctness_check(impl, dataset)

            if not equivalent(output, reference):
                mark_invalid(impl, dataset)
                continue

    schedule = randomized_paired_schedule(
        implementations,
        datasets,
        repetitions
    )

    for run in schedule:
        warm_up_if_required(run.implementation, run.dataset)

        result = execute_and_measure(
            run.implementation,
            run.dataset
        )

        save_raw_measurement(
            implementation = run.implementation,
            dataset = run.dataset,
            order = run.order,
            seed = run.seed,
            metrics = result.metrics,
            output_digest = digest(result.output)
        )

    summarize_by_metric_and_dataset()
~~~

### 10.1. Reference oracle

If a simple yet trusted implementation exists, use it as an oracle to check outputs. Oracles need not be fast because they sit outside performance timing.

Without an oracle, use:

- Property-based checks.
- Problem invariants.
- Feasibility checks.
- Cross-checking multiple independent implementations.
- Verified standard test suites.

### 10.2. Checking outside the timed region

Output verification time can be large or vary. One approach is checking separately on correctness runs and storing digests during benchmarks. However, if the product must serialize or validate outputs on every run, measure end-to-end including that cost for both A and B.

### 10.3. Do not benchmark wrong outputs

An implementation returning wrong answers must be marked invalid for that workload. Do not put its timing on leaderboards as if it solved the same problem.

For approximation algorithms, replace exact checks with predefined quality-constraint checks.

## 11. Statistical analysis of results

After measuring, do not take just a mean and conclude.

### 11.1. Mean

Mean is:

\[
\overline t=\frac1r\sum_{i=1}^{r}t_i.
\]

Useful when total cost across many runs is the goal, yet sensitive to large outliers.

### 11.2. Median

Median is the middle value. It is less sensitive to a few very slow runs and often useful when time distributions are skewed.

Median does not replace p99 if tail latency is the objective.

### 11.3. Quantiles

p90, p95, and p99 show tail latency thresholds. Enough samples are needed to estimate high quantiles stably. For instance, 100 measurements provide little reliable information on p99.

### 11.4. Dispersion

One can report:

- Standard deviation.
- Interquartile range (IQR).
- Median absolute deviation (MAD).
- Min/max as supplemental information, not the sole summary.

### 11.5. Confidence intervals

Confidence intervals for the mean or paired difference express uncertainty. Methods must fit the distribution and design:

- t-intervals when approximation conditions fit.
- Bootstrap when sampling units and dependence structures are handled properly.
- Non-parametric methods for paired data or skewed distributions.
- Confidence intervals for ratios or quantiles using specialized methods.

Do not apply simple t-formulas to dependent or clustered measurements without adjustment.

### 11.6. Statistical significance and practical significance

A difference can reach statistical significance yet be too small for operational value. Conversely, a practically large improvement may lack enough data to conclude firmly.

Report:

- Estimated difference.
- Uncertainty interval.
- Effect size.
- Meaningful improvement threshold for the product.

## 12. Computing speedup and efficiency

Given A's time \(T_A\) and B's time \(T_B\), speedup of B over A is:

\[
S=\frac{T_A}{T_B}.
\]

- \(S>1\): B is faster than A.
- \(S=1\): equal times.
- \(S<1\): B is slower than A.

If A takes 10 seconds and B takes 8 seconds:

\[
S=\frac{10}{8}=1.25.
\]

B is 1.25 times faster in time ratio, corresponding to a 20% time reduction compared to A.

### 12.1. Percentage improvement

Percentage time reduction:

\[
Improvement=
\frac{T_A-T_B}{T_A}\times 100\%.
\]

In the example above:

\[
\frac{10-8}{10}\times 100\%=20\%.
\]

Do not call 1.25× "125% faster" when meaning time reduction. State speedup and percentage reduction separately.

### 12.2. Aggregating speedup across multiple workloads

With multiple datasets, do not sum speedups and divide arbitrarily. Speedup is a ratio; geometric mean is usually appropriate when aggregating positive ratios:

\[
G=
\left(\prod_{i=1}^{k}S_i\right)^{1/k}.
\]

The geometric mean treats reciprocal ratios symmetrically: a 2× speedup and a 2× slowdown yield a geometric mean of 1.

Report speedup per workload as well, because an aggregate figure can hide severe regressions in one group.

### 12.3. Weighting by workload

If real workloads have differing frequencies, expected time can be computed by weights:

\[
E[T_A]=\sum_i w_iT_{A,i},
\qquad
\sum_iw_i=1.
\]

Then compare:

\[
S_{\mathrm{weighted}}
=
\frac{\sum_iw_iT_{A,i}}
{\sum_iw_iT_{B,i}}.
\]

Weights must come from the target workload and be published upfront. Do not pick weights after seeing which implementation benefits.

## 13. Multi-criteria comparison

One implementation is rarely best across every metric.

Example:

| Metric | A | B | C |
|---|---:|---:|---:|
| Wall time | 10 s | 8 s | 9 s |
| CPU time | 8 s | 14 s | 7 s |
| Peak memory | 2 GB | 3 GB | 1 GB |
| Output error | 0 | 0 | 0.5% |
| I/O read | 5 GB | 2 GB | 7 GB |

B is fastest in wall time yet uses more CPU and memory. C uses less CPU and memory yet incurs error. One cannot declare a single best choice without knowing product constraints.

### 13.1. Hard constraints and optimization objectives

One can define:

- Hard constraints: correct output, error within threshold, memory under limit.
- Objective: minimize wall time or cost.
- Secondary metrics: CPU, I/O, energy, tail latency.

First eliminate options violating constraints; then compare objectives among valid candidates.

### 13.2. Pareto frontier

An option is dominated if another option is no worse on every criterion and strictly better on at least one criterion.

Non-dominated options form the Pareto frontier. Designers pick along the frontier based on application needs.

### 13.3. Normalizing metrics

If combining multiple metrics with different units, normalize and state weights. Seconds, bytes, and joules cannot be added directly.

A single composite score can help for a concrete decision, yet retain the raw metric table so readers can inspect trade-offs.

## 14. Benchmarking parallel algorithms

Comparing sequential and parallel implementations requires clarifying worker count, core count, and speedup type.

### 14.1. Speedup by processor count

With sequential time \(T_1\) and time on \(P\) processors \(T_P\):

\[
S_P=\frac{T_1}{T_P}.
\]

Parallel efficiency:

\[
E_P=\frac{S_P}{P}.
\]

If \(S_P=6\) on 8 cores:

\[
E_P=0.75.
\]

75% efficiency means achieved speedup equals 75% of ideal linear scaling under this definition.

### 14.2. Comparing under equal resources

Record actual permitted cores, CPU quota, thread count, and affinity. A program running 16 threads on a 16-core machine cannot be compared directly against one given only 4 cores if the goal is comparing implementations.

### 14.3. Work and span

A parallel algorithm may have larger total work yet smaller span. Wall time may drop while CPU time rises.

Therefore, report:

- Wall time.
- CPU time or total work proxy.
- Worker count.
- Speedup and efficiency.
- Memory and communication overhead.

### 14.4. Oversubscription

Spawning more threads than cores can increase context switching, contention, and memory pressure. Measure thread count as an experimental variable rather than assuming more threads is always better.

## 15. Benchmarking I/O and external-memory algorithms

When data exceeds RAM, time can be dominated by I/O.

### 15.1. Identical data state

One implementation reading from OS cache while another reads from disk holds an unfair advantage.

Define cold-cache, warm-cache, or mixed-cache clearly and apply the same procedure.

### 15.2. Identical format and preprocessing

If A must parse JSON while B receives pre-parsed binary data, end-to-end benchmarks do not share the same scope.

Measure separately:

- Parse/deserialize.
- Preprocessing.
- Kernel.
- Serialize/write output.
- End-to-end.

### 15.3. Counting I/O bytes and operations

Beyond time, measure bytes read/written, request counts, page faults, and disk accesses. An algorithm with low wall time in warm cache can be very I/O-heavy on large datasets.

## 16. Common sources of bias

- **Different inputs:** implementations receive different datasets or seeds.
- **Different quality:** one option returns rougher answers yet is compared as exact.
- **Non-equivalent builds:** differing debug/release or compiler flags.
- **Different measurement scopes:** one counts setup while the other counts only kernel.
- **Fixed order:** later-running implementation gains cache benefits or suffers thermal effects.
- **Uneven warm-up:** JIT or lazy initialization handled on only one side.
- **Changing background load:** CPU, RAM, or I/O consumed by other tasks.
- **Cherry-picking runs:** dropping slow runs of a favored option without predefined rules.
- **Reporting only best time:** best times rarely represent steady performance.
- **Overly short measurements:** timer and scheduler overhead occupy a large share.
- **Too few repetitions:** quantiles and confidence intervals become unstable.
- **Wrong units:** mixing ms with s, MB with MiB, or bytes with elements.
- **Skipping output verification:** benchmark runs fast yet returns wrong answers.
- **Omitting versions:** unable to reproduce compiler, library, or dataset.
- **Benchmark-specific hacks:** code detects benchmark inputs and takes special paths unrepresentative of production.
- **Selecting only favorable workloads:** omitting input groups where an implementation struggles.
- **Combining metrics without justified weights:** a single composite score hides trade-offs.

## 17. Fair benchmarking workflow

A practical workflow usable for both algorithms and implementations:

1. Write the functional contract and correctness conditions.
2. Identify implementations to compare.
3. Lock down primary metrics, secondary metrics, and quality thresholds.
4. Select representative datasets and workloads.
5. Cover sizes, distributions, and boundary cases.
6. Create fixed datasets or save seeds and checksums.
7. Confirm all implementations return valid results.
8. Fix hardware, software, and resource limits.
9. Decide whether measuring cold-start, warm-state, or both.
10. Define warm-up and repetitions before viewing results.
11. Use randomized order or paired blocks.
12. Save each raw measurement alongside metadata.
13. Compute mean, median, quantiles, and suitable dispersion.
14. Estimate uncertainty intervals for differences.
15. Compute speedups per workload and predefined aggregation methods.
16. Inspect CPU, memory, I/O, and quality to explain trade-offs.
17. Analyze regressions or outliers.
18. Save scripts, datasets, configs, and results for reproducibility.
19. Write conditional conclusions scoped by workload and metrics.

### 17.1. Pre-run checklist

| Question | Passing condition |
|---|---|
| Same problem? | Identical functional contract |
| Same quality? | Same pass/fail or error threshold |
| Same input? | Dataset, seed, and request order controlled |
| Same environment? | Equivalent hardware, build, and limits |
| Same measurement scope? | Setup, I/O, kernel accounted consistently |
| Repeated? | Repetition count predefined |
| Order controlled? | Randomized or paired schedule |
| Raw data saved? | Every measurement and metadata stored |
| Uncertainty reported? | Suitable distributions/confidence intervals |
| Reproducible? | Scripts, versions, configs, and seeds saved |

## 18. Example: comparing two sorting algorithms

Suppose we compare Quick Sort and Merge Sort on the same integer array type.

### 18.1. Contract

Both must:

- Receive the same input array.
- Return an array containing the exact original elements.
- Sort in ascending order.
- Neither drop nor duplicate elements.
- Handle duplicate elements.
- Follow the same rule on mutating the input array.

### 18.2. Workload

Use the same datasets for both:

- Random array.
- Ascending array.
- Descending array.
- Array with many duplicates.
- Nearly sorted array.
- Small, medium, and large sizes.

Record seed, size, and checksum of each dataset.

### 18.3. Metrics

Measure:

- Wall time.
- Peak memory.
- Comparison count if instrumentation does not distort measurements.
- Element writes or moves if needed for analysis.
- End-to-end time if the API copies input.

Instrumentation adds overhead, so run separately for behavior analysis and uninstrumented for performance measurement.

### 18.4. Interpretation

If Quick Sort is faster on random arrays yet much slower on sorted arrays due to poor pivot selection, conclusions must state workload dependency. Do not take only random arrays and declare Quick Sort always faster.

## 19. Example: comparing two approximate estimators

Suppose A and B estimate distinct element counts in a data stream.

A uses large memory and small error; B uses smaller memory yet higher error.

### 19.1. Identical quality criterion

Choose a relative error threshold, e.g.:

\[
P\left(
\frac{|\widehat N-N|}{N}\le\varepsilon
\right)\ge 1-\delta.
\]

Both must be evaluated at identical \(\varepsilon,\delta\), or error–memory–time trade-off curves must be presented.

### 19.2. Multiple seeds and workloads

For each dataset, run multiple independent seeds. Measure:

- Absolute and relative error.
- Threshold violation rate.
- Per-element update time.
- Peak memory.
- Sketch merge or aggregation cost if distributed.

### 19.3. Do not compare only mean error

An estimator can have low average error while some seeds yield very large errors. Inspect quantiles, violation probabilities, and theoretical bounds if available.

## 20. Interpreting results and scope of conclusions

A benchmark supports conclusions only within the measured workloads, environment, and metrics.

### 20.1. Conditional conclusions

Instead of saying "B is faster than A", write:

"On workloads X, Y, and Z, with machine config M and quality threshold Q, B has median wall time about r% lower than A; p95 latency and peak memory change as follows..."

This tells readers where the conclusion applies.

### 20.2. Do not overgeneralize

A result at \(n=10^5\) does not automatically accurately predict behavior at \(n=10^9\). Multiple sizes and trend inspection are needed.

Benchmarks also do not replace asymptotic analysis. Theoretical analysis explains growth at large \(n\); empirical measurement reveals constants, caches, compilers, and overhead in a specific environment.

### 20.3. Performance is not overall quality

An implementation may be faster yet harder to maintain, consume more energy, increase bug risk, or violate resource constraints. Those factors belong in the decision if part of system objectives.

## 21. Self-check exercises

1. Why must two implementations share the same functional contract before comparing speed?
2. Distinguish algorithm comparison from implementation comparison.
3. Name four components that should appear in a functional contract.
4. Why must an approximation algorithm be compared at the same quality level?
5. Name the workload types to include when benchmarking sorting algorithms.
6. Distinguish wall-clock time and CPU time.
7. When is throughput more appropriate than latency?
8. Why can the mean hide tail latency?
9. What does warm-up do, and when should cold-start cost not be excluded?
10. Why must cache state be controlled?
11. What kind of variance does a paired experiment reduce?
12. Why might using the same seed not generate the same random value sequence?
13. Why randomize A/B execution order?
14. List environment details to save for benchmark reproducibility.
15. Define speedup and percentage time reduction.
16. Why is geometric mean suited to aggregating positive speedups?
17. When should CPU time, memory, and I/O be reported alongside wall time?
18. Is an implementation with low wall time yet wrong output considered better?
19. Why is a benchmark at a single size insufficient for generalizing?
20. Write a benchmark conclusion conditioned on workload, metric, and configuration.

**Suggested answers**

1. If functionality differs, measured times do not represent the same amount of work.
2. Algorithm comparison changes the solving method; implementation comparison changes the realization or configuration.
3. Input domain, output format, boundary cases, error rules, ordering, precision, and constraints.
4. An option might be faster merely by returning less accurate answers.
5. Random, sorted, reversed, many duplicates, nearly sorted, and multiple sizes.
6. Wall time is elapsed real time; CPU time is total CPU time consumed.
7. Throughput when aiming for units completed per unit time; latency when caring about individual request duration.
8. A few very slow requests can be masked by the mean.
9. Warm-up initializes runtime, JIT, libraries, and caches; cold-start still must be measured if the product reflects initial runs.
10. Warm/cold caches change data access times.
11. Input difficulty differences or workload blocks across runs.
12. Two implementations may consume different numbers of random values.
13. To avoid tying an implementation to a favorable or unfavorable machine state.
14. CPU, RAM, OS, compiler, flags, libraries, thread count, quotas, datasets, and seeds.
15. \(S=T_A/T_B\); percentage time reduction is \((T_A-T_B)/T_A\times 100\%\).
16. It aggregates ratios and handles reciprocal ratios symmetrically.
17. When objectives include resource costs, scalability, or out-of-memory performance.
18. No; outputs must be valid under the same contract and quality threshold.
19. Constants, cache, distributions, and resource limits can change with size.
20. State workload, hardware/software, metrics, repetition method, difference, uncertainty, and generalization limits.

## 22. Key takeaways

Fair comparison begins with the same problem, same semantics, same quality level, and same workload. Only then does comparing time, memory, throughput, latency, CPU, I/O, or energy make sense.

A trustworthy benchmark fixes and documents the environment, controls warm-up and caches, repeats sufficiently, randomizes order or uses paired designs, stores raw data, and reports uncertainty. Speedup must be computed by a clear definition; when aggregating multiple workloads, publish weighting rules.

Final conclusions are always conditional: which implementation is better, on which workload, by which metric, at which quality level, and in which configuration. Asymptotic analysis explains growth trends; experiments measure real costs. Using both prevents mistaking one fast run for general proof.
