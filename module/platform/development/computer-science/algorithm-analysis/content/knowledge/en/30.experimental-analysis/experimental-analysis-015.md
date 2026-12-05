# Reporting environment, sample counts, error bars, and unverified assumptions

A benchmark result is meaningful only when readers know under what conditions it was produced, based on how many samples, how much it fluctuates, and which assumptions remain unverified. A sentence like "algorithm A is 18% faster than B" is insufficient to evaluate without knowing the CPU, runtime, data, run counts, time aggregation method, and measurement uncertainty.

Empirical analysis provides supporting evidence for theoretical models of time, memory, I/O, and scalability. It does not replace complexity proofs. Measurement results always attach to a concrete environment, workload, and procedure; thoroughly reporting those factors helps others reproduce, spot biases, and identify the scope where conclusions apply.

This lesson guides preparing verifiable experimental reports: describing the environment, defining sample units and repetition counts, quantifying errors, stating unverified assumptions, and separating observed results from interpretation. The principles apply to sequential, parallel, I/O-processing benchmarks and systems with complex runtime states.

This lesson belongs to the **Empirical Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions across input scales.

## Learning objectives

After this lesson, you can:

- Catalog hardware, operating system, runtime, compiler, and run configuration environments.
- Distinguish a measurement sample, an independent run, and a workload unit.
- Choose repetition counts suited to variability and desired precision.
- Distinguish random error, systematic error, dispersion, and uncertainty.
- Present medians, quantiles, standard deviations, and confidence intervals in proper context.
- Distinguish statistical significance from practical significance.
- Explicitly document verified assumptions, unverified assumptions, and conclusion limits.
- Write benchmark reports containing enough information for others to reproduce.

## 1. Why do empirical results need context?

Running time is not a constant determined solely by source code. It depends on inputs, hardware, OS, compiler, runtime, configuration, cache state, background load, and measurement method. Changing one factor can alter results even when the algorithm stays unchanged.

For example, two reports both measuring sorting one million integers can differ because:

- One machine uses a CPU with larger cache or different clock speed.
- One build enables optimization while the other runs in debug mode.
- One measurement's runtime was warmed up while the other just started.
- One run reads data from RAM while the other reads from SSD.
- One measurement includes data generation time while the other times only sorting.
- One process had background tasks competing for CPU or memory.

Without recording conditions, readers cannot tell whether differences come from the algorithm or the environment. A good report must answer three questions: **what was measured, under what conditions was it measured, and how certain is the result?**

### 1.1. Measured results and theoretical models

Asymptotic analysis describes growth rate as input size increases, typically ignoring constant factors and hardware details. Benchmarks measure actual cost at finite sizes on a concrete platform.

The two perspectives complement each other:

- Theory helps predict trends in n and explain cost structure.
- Experiments reveal constant factors, allocation costs, cache, I/O, and implementation effects.

An O(n log n) algorithm can be slower than an O(n²) algorithm on small inputs due to constants and overhead. Yet a few measurements at small n do not prove the quadratic algorithm will stay faster as n grows.

### 1.2. Conclusions must be scoped to measured range

If measured on one CPU, one OS, and one dataset, direct conclusions apply only to those conditions. One may suggest results likely generalize to similar systems, yet must label that a hypothesis needing further verification.

Do not write "A is always faster than B" when measuring only one workload or machine. Write "under the described configuration and workload, A had lower median time than B; runs showed ...".

## 2. Describing the experimental environment

The environment must be described in enough detail for others to recreate conditions influencing results. Not every report needs to list every component, yet factors likely to impact measurements must be recorded.

### 2.1. Hardware

Information typically needed:

- CPU model, architecture, and physical core / logical thread counts.
- Socket count and NUMA configuration if applicable.
- RAM capacity, memory type, and speed if relevant.
- Storage device and interface type when measuring I/O.
- GPU or accelerator if used by the algorithm.
- Power limits, power profile, and thermal conditions if influential.

For cache-sensitive algorithms, also record cache tier capacities and cache line size. For parallel algorithms, available cores and thread placement matter particularly.

### 2.2. Operating system and system configuration

Record OS version, kernel, 64-bit/32-bit architecture, scheduling policy if altered, CPU affinity, memory policy, and resource limits such as container quotas.

A container may see many logical CPUs while granted a quota equivalent to only a fraction of cores. Reporting only host CPU count can mislead readers about resources the benchmark was actually allowed to use.

If changing governors, pinning CPUs, disabling background services, or isolating cores, document clearly. There is no need to claim one setup is optimal; the goal is making measurement conditions transparent.

### 2.3. Compiler, runtime, and libraries

State:

- Compiler or interpreter name and version.
- Optimization flags, debug/release mode, and target architecture.
- Runtime, VM, JIT, or garbage collector version.
- Versions of key dependent libraries.
- Heap, thread pool, GC, and thread count settings.
- Environment variables that can affect execution.

A release build and a debug build can differ dramatically. Comparing them as two algorithms is unfair if the goal is assessing algorithm quality.

### 2.4. Source code and build workflow

Reports should cite the commit, tag, or version identifier of source code, along with build commands and configs. If source code changed between measurements, state clearly which changes were introduced.

Commit hashes or artifact checksums can pinpoint the exact measured version. If builds depend on external libraries, lock versions or save a manifest.

### 2.5. Data environment

Describe input data including:

- Size n and how n is defined.
- Data type, value domain, and storage format.
- Input distribution or structure: random, sorted, skewed, sparse, dense.
- Data generation seeds if randomness exists.
- Whether data resides in RAM, page cache, or must be read from storage.
- How data is prepared, loaded, parsed, and validated.

If an algorithm has best/worst cases by input order, reporting only size n is insufficient. Describe the input properties governing execution paths.

### 2.6. Environment description table

| Group | Fields to record | Format example |
| --- | --- | --- |
| Hardware | CPU, cores, RAM, NUMA | CPU model; 8 cores; 32 GB; 2 nodes |
| Operating system | OS, kernel, architecture | Linux; kernel version; x86-64 |
| Build | Compiler, flags, commit | Compiler version; `-O2`; commit hash |
| Runtime | VM/JIT/GC/heap | Runtime version; GC mode; heap limit |
| Threads | Workers, affinity | 1/4/8 workers; pinning policy |
| Data | n, distribution, seed | n=10^6; uniform; seed=... |
| I/O | Device, cache, block | NVMe; cold/warm page cache; block size |

Values in the table are formatting examples only. Real reports must use observed or measured facts, never guesses.

## 3. Sample units and repetition counts

One of the commonest mistakes is writing "ran 100 times" without specifying what those 100 times are. A sample unit can be an operation, a batch, a fresh process, or an independent run of the full workload. These units are not interchangeable.

### 3.1. An observation, a run, and an independent repetition

Distinguish three levels:

- **Observation:** one recorded value, such as latency of a single request.
- **Run:** one benchmark execution session with a specific config and workload.
- **Independent repetition:** a newly initialized run following a defined procedure, potentially including a new process, fresh heap state, and newly prepared data.

One run can yield millions of observations, yet they typically share CPU state, heap, caches, and system load. Do not treat millions of requests in one session as millions of independent runs.

If the goal is request latency in a running service, per-request observations are meaningful. If the goal is benchmark reproducibility across sessions, independent run count is the key unit.

### 3.2. Pseudoreplication

Pseudoreplication occurs when dependent observations are treated as independent samples. For example, measuring 10,000 consecutive loop iterations in one process and computing confidence intervals as if they were 10,000 independent experiments makes uncertainty look artificially small.

Adjacent observations can correlate via shared cache, JIT state, GC cycles, or background load. Remedies include:

- Aggregating into one statistic per independent run.
- Using block designs or statistical models accounting for dependence.
- Separating run sessions over time or restarting processes when appropriate.

The unit of analysis must match sampling design and the research question.

### 3.3. There is no single right repetition count for every benchmark

Running too few times leaves results sensitive to noise. Running very many times wastes time with little gain if systematic error dominates.

Sample count should be chosen based on:

- Variability observed in exploratory tests.
- Smallest practically meaningful difference to detect.
- Desired confidence level of interval estimates.
- Cost per run and total experimental budget.
- Independence across samples.

One can start with a small pilot to estimate standard deviation or dispersion, then determine repetition counts for the main experiment. Do not stop sampling the instant results reach desired significance without a predefined stopping rule.

### 3.4. Estimating sample size for the mean

If the goal is estimating the mean with margin of error E, standard deviation σ is known or reliably estimated, and independent samples are roughly normal, an approximate planning formula is:

~~~text
n ≈ (z * sigma / E)^2
~~~

Where z is the standard normal quantile for the two-sided confidence level, σ is standard deviation, and E is desired half-width of the confidence interval. If σ is unknown, use a pilot to estimate and update the plan; for small samples use the t-distribution or suitable methods.

This formula cannot fix pseudoreplication, systematic error, or unrepresentative workloads. It only aids planning under the stated statistical assumptions.

### 3.5. Sample size example

A pilot of 12 independent runs shows time standard deviation around 4 ms. We want to estimate the mean with a margin of error around 2 ms at 95% confidence. Using z roughly 1.96 for initial planning:

~~~text
n ≈ (1.96 * 4 / 2)^2
  ≈ 15.37
~~~

We need roughly 16 samples under this approximation; in practice reserve extra because σ is a pilot estimate and small samples may need larger t-factors. If data is heavily skewed or contains outliers, consider medians, bootstrap, or other models instead of mechanically applying the mean formula.

### 3.6. Measuring multiple input sizes

When studying trends in n, each size needs enough samples to assess variability. Do not take one sample at small n, ten at medium n, and one at large n and compare without explanation.

Pick sizes representing regions of interest: data fitting in cache, exceeding cache, fitting in RAM, exceeding RAM, or points where the algorithm changes behavior. If size count is large, use an exploratory sweep first then focus samples in regions with notable shifts.

## 4. Warm-up, execution order, and comparison design

Pre-measurement state affects results. Execution-order design reduces the risk of one algorithm always being measured under more favorable conditions.

### 4.1. Cold-start and steady-state

Cold-start measures cost from a fresh process state, including library loading, runtime initialization, initial JIT compilation, or creating required data structures. Steady-state measures when the system operates more stably.

These are two different questions. A continuously running service may care about steady-state throughput and tail latency; a single-shot CLI tool may care about total cold-start time.

Never omit warm-up from reports if it has an effect. State warm-up iteration count, warm-up stopping conditions, and whether warm-up ran the same workload as measurements.

### 4.2. Paired design

When comparing A and B on the same workload, a paired design can be used: each pair runs on the same input or seed, under close conditions, then paired differences are computed.

~~~text
for each seed in planned_seeds:
    measure A on seed
    measure B on same seed
    record paired_difference(A, B)
~~~

Paired designs reduce the effect of differing input difficulty. However, A-then-B ordering can introduce bias from cache, heat, or runtime state; alternate or randomize order within each pair.

### 4.3. Randomized order and blocking

Randomizing order prevents one version from always running first or last. Blocking groups measurements close together under similar environmental conditions, comparing within blocks.

For instance, each block runs both A and B, yet order inside the block is randomized. If temperature or background load drifts over time, blocking reduces the effect of that trend.

### 4.4. Carry-over effects

One run can affect the next: heap stays warm, cache holds data, files sit in page cache, GC just ran, CPU stays hot, or the allocator retains regions.

If state cannot be reset, use identical procedures across versions, log execution order, and consider cool-down intervals or restarts. A pause does not guarantee all states return to baseline; identify which states are genuinely reset.

### 4.5. Benchmarking multiple versions

When multiple variants exist, avoid always running A, B, C in the same order every round. Use seeded random orders, Latin squares, or balanced blocks so every variant appears across positions.

With many variants, guard against multiple-comparisons issues. Testing more variants raises the chance of finding a "significant" difference purely by chance.

## 5. Types of error and uncertainty

Error is the discrepancy between a measured result and the quantity we want to know. In algorithm experiments, distinguish at least random error and systematic error.

### 5.1. Random error

Random error causes measurements to fluctuate across runs. Sources may include:

- Scheduler switching threads or processes.
- Background tasks competing for CPU, RAM, or I/O.
- GC occurring at differing times.
- CPU frequency and temperature variations.
- Network or storage device jitter.

Repetition and statistics help estimate dispersion from these sources. Yet repeating many times does not eliminate systematic error.

### 5.2. Systematic error

Systematic error shifts results in one direction or along a steady pattern. Examples:

- Low-resolution or non-monotonic timers.
- Benchmark always measuring A warm-cache and B cold-cache.
- One version built optimized, the other unoptimized.
- Setup code accidentally sitting inside one algorithm's timed region.
- Timer calls adding appreciable overhead relative to the measured operation.

Increasing sample count does not remove systematic error. Calibration, measurement redesign, or explicit documentation of limits is required.

### 5.3. Timer resolution and overhead

If an operation takes only nanoseconds while timer overhead or resolution is larger, per-operation timing is unreliable. Measure a sufficiently large batch and divide by operation count, while checking harness overhead.

Use monotonic clocks for durations because calendar clocks can jump. Avoid measuring via wall-clock timestamps if the system may sync time mid-run.

### 5.4. Precision, accuracy, and resolution

- **Precision:** how closely repeated measurements cluster together.
- **Accuracy:** how close results lie to the true quantity or reference standard.
- **Resolution:** smallest change the measurement tool can distinguish.

A timer can yield very stable samples yet stay consistently offset by overhead; high precision does not imply high accuracy.

### 5.5. Measurement uncertainty

Uncertainty describes the range of plausible values for an estimated quantity based on data and measurement model. Results should be presented with confidence intervals or appropriate uncertainty bands rather than a single decimal number.

Under frequentist interpretation, a 95% confidence interval means the interval-constructing procedure, if repeated many times under correct model assumptions, covers the true parameter in roughly 95% of runs. It does not mean the probability that a fixed parameter lies in one already-computed interval is 95% under that interpretation.

## 6. Descriptive statistics and confidence intervals

Choose statistics according to distribution and question. No single summary number fits all benchmark data.

### 6.1. Mean and standard deviation

Given samples x₁,...,xₙ, sample mean is:

~~~text
mean = (x1 + x2 + ... + xn) / n
~~~

Sample standard deviation describes spread around the mean. The mean is useful when the quantity of interest is expectation and the distribution is not heavily skewed or when suitable inferential methods apply.

If latency data has a long tail, a few large pauses can pull the mean up. Also report median and high quantiles.

### 6.2. Median and percentiles

The median is the 50th percentile. p95 is the value not exceeded by roughly 95% of observations under the percentile definition used. Quantiles suit describing tail latency.

High quantiles need sufficient samples. With only 20 observations, p99 has virtually no stable meaning; do not report many digits of precision for quantiles unsupported by data.

When comparing percentiles, use the same interpolation method or percentile definition in analysis tools.

### 6.3. Confidence interval for the mean

If independent runs are roughly normal or sample size is large under suitable conditions, a confidence interval for the mean takes the form:

~~~text
mean ± t_(n-1, 1-alpha/2) * s / sqrt(n)
~~~

Where s is sample standard deviation and t is the Student's t quantile. For large n, t approaches z of the normal distribution.

State sample count n, confidence level, calculation method, and units. If samples are strongly dependent, skewed, or contain heavy outliers, the simple formula may be inappropriate.

### 6.4. Bootstrap for median or complex statistics

Bootstrap resamples with replacement from observed data to estimate the distribution of a statistic such as median, percentile, or paired difference.

General procedure:

1. Draw a bootstrap sample of the same size from independent sample units.
2. Compute the statistic of interest.
3. Repeat many times with a recorded seed.
4. Use quantiles of the bootstrap distribution to form the interval per the chosen method.

If data has grouped structure or dependence by run, bootstrap over the true independent units (e.g., resample runs, not individual requests as if independent). Bootstrap cannot fix biased data or flawed experimental designs.

### 6.5. Standard error and standard deviation

Standard deviation describes dispersion of the data. Standard error of the mean describes uncertainty of the mean estimate and in independent cases has form s/√n.

As n grows, standard error usually shrinks while per-run standard deviation need not shrink. Do not label "standard deviation of the mean result" when actually reporting standard error.

### 6.6. Reporting significant digits

Do not report 12 decimal places when timers, variance, and sample sizes support only a few percent accuracy. Round consistently with uncertainty to avoid giving a false sense of precision.

## 7. Comparing two algorithms and significance of differences

When comparing A and B, the question is not just "does a difference appear in the sample?" but also "is the difference large enough to matter in the application?".

### 7.1. Absolute and relative differences

If A's time is t_A and B's is t_B, absolute difference can be written:

~~~text
delta = t_B - t_A
~~~

To express how much faster A is than B in percent using B's time as baseline:

~~~text
improvement_percent = (t_B - t_A) / t_B * 100%
~~~

Specify the denominator clearly. "20% faster" can be confused with "20% time reduction" or "20% throughput gain". Speedup is usually defined as t_B/t_A; percentage time reduction is (t_B-t_A)/t_B. The two expressions are not identical.

### 7.2. Speedup and throughput

If B is baseline and A is new version:

~~~text
speedup = time_baseline / time_new
~~~

A speedup of 1.25 means baseline takes 1.25 times as long as the new version. If each operation has identical work volume, throughput can rise proportionally; in load- or latency-limited systems, do not infer directly without measuring.

### 7.3. Statistical significance and practical significance

A tiny difference can become "statistically significant" when sample counts are huge, yet be operationally negligible. Conversely, a large practical improvement can have wide confidence intervals if samples are few and variance is high.

Report:

- Estimated difference or speedup.
- Confidence or uncertainty interval.
- Minimum practically meaningful improvement (if defined).
- Trade-off costs such as memory, energy, implementation complexity, or tail latency.

### 7.4. Paired analysis

With the same seed or input, compute paired differences:

~~~text
d_i = time_B_i - time_A_i
~~~

Then analyze the distribution of d_i. If pairs are independent and the design fits, confidence intervals for the mean difference can directly reflect improvement. If caring about ratios and positive times, analyze log ratios or ratios with appropriate methods.

Do not compare only mean A against mean B while discarding collected pairing structure; pairing eliminates variance from shared input difficulty.

### 7.5. Multiple tests and multiple comparisons

Testing dozens of configurations, input sizes, and versions while reporting only the best case risks picking a standout result by chance. This is the multiple comparisons and selection bias problem.

Ways to reduce risk:

- Predefine the primary hypothesis and primary metric.
- Distinguish confirmatory analysis from exploratory analysis.
- Report the number of configurations and comparisons tested.
- Apply multiple-testing adjustments where appropriate, or run an independent confirmatory experiment.
- Do not publish only winning configurations while hiding the rest.

### 7.6. Outliers and exclusion rules

A very slow sample may come from GC, context switches, page faults, or measurement error. Never delete it automatically merely because it makes results look worse.

When needing to exclude samples:

1. Set criteria before viewing final comparison results.
2. Record exact excluded counts and reasons.
3. Keep raw data for others to inspect.
4. Report results with and without excluded samples if it affects conclusions.

If outliers are a natural part of the workload (e.g., GC pauses in real services), removing them can render benchmarks meaningless.

## 8. Verified assumptions and unverified assumptions

Every experiment rests on assumptions. The issue is not eliminating every assumption, but classifying them and never presenting assumptions as confirmed facts.

### 8.1. Three states to distinguish

- **Verified:** supported by concrete measurements, checks, or evidence within the stated scope.
- **Unverified:** used for design or interpretation yet lacking direct confirming data.
- **Not applicable:** factor irrelevant to this configuration or workload, with explanation if easily misunderstood.

A "partially verified" status can be added if confirmed only on certain configurations or part of the input domain.

### 8.2. Example environment assumptions

| Assumption | Verification method | If unverified, what to state? |
| --- | --- | --- |
| Benchmark uses all 8 cores | Check quota, affinity, and CPU usage | Visible cores and unconfirmed quota |
| Data sits in RAM | Check working set, page faults, and cache state | Warm cache unconfirmed; measurements may include I/O |
| JIT is stable | Track compilation and times across rounds | Warm-up count and instability signs |
| GC did not run in timed region | Cross-check GC logs or counters | Lacks detailed trace to rule out GC |
| Both builds are equivalent | Compare compiler flags, commit, and config | Uncontrolled build differences |
| Samples are independent | Inspect sampling design and run structure | Observations in same run may correlate |

### 8.3. Assumptions about workloads

A benchmark may assume data represents real load. Without production data or an independent workload characterization, that remains an assumption.

Record:

- Workload generation source and rationale for distribution choice.
- Proportions of common and rare cases.
- Sizes, skew, locality, and correlations among elements.
- Whether worst-case or adversarial cases are included.
- Whether data was filtered or preprocessed before benchmarking.

If data is randomly generated, saving seeds reproduces one concrete sample yet does not prove that distribution represents real data.

### 8.4. Assumptions about measurement tools

Measurements may rely on assumptions that timers are accurate enough, profilers have low overhead, or hardware counters read properly. Record tool sources, versions, and calibration methods.

Profilers can alter programs: adding instrumentation, sampling stacks, recording events, or pausing threads. When measuring with profilers, run a profiler-free control measurement to estimate overhead.

### 8.5. Assumptions about cost models

If a report concludes "the algorithm is O(n log n)", clarify whether that comes from analysis or conjecture based on an empirical curve. Fitting measured data to n log n is not a mathematical proof.

Similarly, assuming a comparison takes constant time or every RAM access takes equal time may fail on real hardware. State the abstract model used and effects the model ignores.

### 8.6. Assumptions register table

An assumptions register helps track status:

| ID | Assumption | Status | Evidence or limit | Impact if false |
| --- | --- | --- | --- | --- |
| A1 | CPU quota does not throttle benchmark | Unverified | Container quota not read | Throughput may be capped |
| A2 | Data is in RAM | Partially verified | No major page faults after warm-up | Cold runs may still differ |
| A3 | JIT stabilizes after warm-up | Unverified | Compilation logs not saved | Times may continue shifting |

The rows above are presentation examples, not conclusions about any specific environment. In real reports, record statuses strictly from collected evidence.

## 9. Reproducibility and result reuse

An experiment is reproducible when others have sufficient information and artifacts to re-execute the procedure under identical or equivalent conditions. Reproducibility does not guarantee identical numerical outcomes, because environments can still harbor noise.

### 9.1. Saving raw data

Save individual samples or runs, not only summary tables. Raw data enables inspecting outliers, recomputing medians, confidence intervals, or exclusion rules.

At minimum save:

- Run ID and timestamp.
- Code version, configuration, and seeds.
- Input sizes and workload details.
- Time, throughput, latency, and memory metrics.
- GC events, page faults, or errors if applicable.
- Warm-up state and execution order.

Avoid logging only one summary number and discarding original samples.

### 9.2. Saving scripts and configurations

Save benchmark runner scripts, data-preparation scripts, build commands, runtime parameters, and machine configs. If manual steps exist, clearly describe actions and order.

Good automation scripts reduce human-operation discrepancies and make clear exactly what lies inside the timed region.

### 9.3. Versioning data

For large datasets, embedding everything in the report is unnecessary. Record internal URIs or artifact IDs, checksums, formats, and generation methods. If data cannot be shared, state reproducibility limits and provide generators/seeds when possible.

### 9.4. Recording discrepancies on reproduction

If a reproduction fails to match, do not merely state "could not reproduce". Compare environment, versions, workloads, execution order, sample counts, and measurement tools. Record what matched, what differed, and which metrics diverged.

Mismatched results can point to environment dependencies, random variance, or missing details in the original procedure.

## 10. Benchmark report template

A short report can still be complete with a clear structure. The following template helps readers verify environment, workload, sample counts, uncertainty, and inference limits.

### 10.1. Question and hypothesis

State the primary question, e.g., "Does version B reduce processing time per record compared to A on workload W?". Record hypotheses before running if the experiment is confirmatory.

State primary metric, secondary metrics, and minimum practically meaningful improvement. This curbs picking favorable metrics after viewing results.

### 10.2. Methodology

Describe:

- Algorithms/versions compared and commit.
- Inputs, sizes, distributions, seeds, and data generation.
- Hardware/software environment and configuration.
- Timed region scope: setup, parse, processing, result writing.
- Warm-up, pilot sample count, and formal run count.
- Sample unit, paired design, or randomized order.
- Timers, profilers, counters, and statistical methods.
- Predefined sample exclusion rules.

### 10.3. Results

Report actual sample counts, central statistics, dispersion, and uncertainty intervals. For A/B comparisons, give absolute differences, ratios, or speedups along with direction definition.

Illustrative example table:

| Version | Independent runs | Median (ms) | IQR (ms) | p95 (ms) | Bytes allocated/op |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 30 | 12.4 | 0.8 | 14.1 | 8,192 |
| B | 30 | 10.9 | 0.7 | 12.3 | 5,120 |

By the medians in this example, B cuts time by about (12.4−10.9)/12.4 ≈ 12.1% compared to A. This is only a sample description; concluding about populations or stable improvement requires confidence intervals, paired designs, and assumption checks. Do not treat these illustrative figures as measurements from a real system.

### 10.4. Assumptions and limitations

List verified, unverified, and not-applicable assumptions. For each unverified assumption, note its potential impact on conclusions.

Example:

- Verified: both versions used the same data commit and identical input sizes.
- Partially verified: CPU affinity matched, yet background tasks were not controlled.
- Unverified: workload represents production distribution.
- Limitation: measured only one CPU model and one runtime version.

Do not write "no noise" merely because running on a dedicated machine. One can say "no appreciable background load was observed per collected metrics", then list unmeasured factors.

### 10.5. Scoped conclusions

Conclusions should answer the posed question and stay bounded by evidence:

- Which version measured better on the tested configuration?
- What is the estimated difference and uncertainty interval?
- Are there trade-offs in memory, I/O, or tail latency?
- Which assumptions could alter conclusions?
- What follow-up experiments are needed to broaden scope?

Avoid generalizing from one benchmark to all machines, all data, or all input sizes.

## 11. Complete example: comparing two data-processing approaches

Suppose a team develops two ways to process a list of records. A creates temporary objects per field; B uses a reusable buffer. The question is whether B reduces processing time while preserving correctness and acceptable memory usage.

### 11.1. Design

- Identical input set spanning multiple sizes and identical expected output checksums.
- Identical CPU, OS, runtime, compiler flags, and commit of shared components.
- Warm-up before steady-state measurement; cold-start measured separately if needed.
- Each run processes the same seed; A/B order randomized within each block.
- 30 independent runs per configuration in this illustrative design.
- Record median, IQR, p95, allocation/op, GC counts, and RSS.

The number 30 is an illustrative design choice; real experiments must rely on pilot data, variance, and effect sizes to detect.

### 11.2. Verifying correctness before performance

Every run must verify checksums or compare outputs against reference results. If a buffer is reused with wrong lifetimes, data can be overwritten; faster time is worthless if the algorithm is no longer correct.

### 11.3. Interpretation

If B has lower median, lower allocation/op, and the difference's confidence interval excludes 0 under the chosen method, that is evidence supporting B being faster on this workload. Still, check p95/p99 and retained memory. B might cut allocations yet increase long-lived buffers or hinder parallelism.

If confidence intervals are wide, results lack precision to distinguish the two versions. More independent runs, noise reduction, or better design may be needed. Do not simply add runs if systematic errors like run order or CPU quotas remain uncontrolled.

### 11.4. Scope of conclusions

A valid report can conclude: "Under the described hardware/software configuration and workload suite, B showed roughly 12% lower median time than A while reducing allocated bytes per record. Results have not been verified on other CPUs, production workloads, or cold-start mode."

This phrasing clearly states what was observed and what scope remains unverified.

## 12. Common reporting mistakes

- **Omitting environment description:** readers cannot tell on which systems results are reproducible.
- **Recording run counts without sample units:** 100 requests in one process do not equal 100 independent runs.
- **Treating every request as independent:** within-run correlation makes confidence intervals too narrow.
- **Running too few samples yet reporting many digits:** displayed precision exceeds evidence.
- **Increasing sample count to fix systematic error:** repetition does not fix bad timers or biased run order.
- **Reporting only the mean:** overlooks medians, quantiles, and tail latency when distributions skew.
- **Reporting only p-values:** fails to show effect size or practical significance.
- **Dropping outliers after viewing results:** introduces bias and loses transparency.
- **Picking the best result across many configs:** prone to selection bias and multiple comparisons.
- **Merging cold-start with steady-state:** obscures two distinct operating modes.
- **Not recording seeds or data versions:** workloads cannot be recreated.
- **Presenting assumptions as facts:** conclusions outrun data support.
- **Inferring asymptotic complexity from a few measured points:** curve fitting does not replace proofs.
- **Not verifying outputs:** fast yet wrong versions get misreported as improvements.

## 13. Self-check exercises

### Exercise 1: Describing the environment

You measure a parallel algorithm on a machine with 16 logical threads while the process runs in a container with a 4-CPU quota. Which number should the report record and why?

**Suggested answer:** record both the 16 logical threads visible to the machine and the 4-CPU quota the process is actually permitted to use. Reporting only 16 can mislead readers about available parallelism.

### Exercise 2: Sample units

A benchmark measures 50,000 requests in a single process. Can we say we have 50,000 independent runs?

**Suggested answer:** no. Those are 50,000 request observations within one run. They can share runtime state, caches, GC, and system load.

### Exercise 3: Sample size for the mean

A pilot shows standard deviation σ ≈ 3 ms. Wanting margin of error E ≈ 1.5 ms at 95%, use z ≈ 1.96. Estimate initial sample size via the approximate formula.

**Suggested answer:** n ≈ (1.96×3/1.5)² ≈ 15.37, so about 16 independent samples are needed approximately. More may be required since σ is a pilot estimate and small samples need the t-distribution.

### Exercise 4: Systematic error

Version A always runs before B. After several rounds, B shows lower times. State one cause of bias and how to fix it.

**Suggested answer:** B may benefit from warm caches, JIT, or altered CPU states. Alternate/randomize A/B order within blocks and keep warm-up procedures equivalent.

### Exercise 5: Interpreting confidence intervals

The 95% confidence interval for mean difference is [-0.2 ms, 1.4 ms]. Can we assert A is faster than B?

**Suggested answer:** not yet in that direction if difference is defined as B−A; the interval contains 0 so data does not clearly distinguish the sign of the difference at the chosen confidence level. Inspect sign definitions and effect sizes.

### Exercise 6: Unverified assumptions

A benchmark assumes data represents production yet uses only uniformly random data. How should this be presented?

**Suggested answer:** mark the production-representativeness assumption as unverified; describe the uniform distribution and state conclusions apply directly only to the tested workload. Production workloads must be gathered or modeled to verify.

### Exercise 7: Outliers

One run is 5× slower due to a GC pause. Should that run be deleted?

**Suggested answer:** not automatically. If GC is a natural part of application behavior, the run must be kept. If there was a measurement error independent of the workload, apply predefined exclusion rules, document reasons, and report sensitivity analysis with/without the sample.

### Exercise 8: Practical significance

One million samples show B is 0.1% faster than A with a very narrow confidence interval. Is that enough to choose B?

**Suggested answer:** not necessarily. Compare against the minimum meaningful improvement, implementation cost, memory, complexity, and secondary metrics. Statistical significance does not imply substantial operational benefit.

## Conclusion

Trustworthy empirical reports must clearly record hardware/software environments, code and runtime versions, workloads, measurement methods, sample units, and repetition counts. Distinguish observations within a single run from independent runs, avoid pseudoreplication, and design execution order to limit carry-over effects.

Random error can be described by dispersion and uncertainty intervals; systematic error must be uncovered via calibration and controlled design. Choose means, medians, quantiles, confidence intervals, or bootstrap matching the distribution and sample units. Always report effect sizes alongside practical significance, never a lone p-value or percentage gain.

Finally, document verified, unverified, and not-applicable assumptions separately. Save raw data, seeds, scripts, configurations, and versions so others can reproduce. Conclusions must remain bounded by the tested environment and workloads; a handful of benchmark points neither proves asymptotic complexity nor guarantees identical results across all systems.
