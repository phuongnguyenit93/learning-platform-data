# Repeating experiments, controlling seeds, and reproducing results

*Chapter: Empirical Analysis*

A single run of an algorithm is not enough to reliably characterize its performance. Execution time can vary due to system load, caches, JIT compilers, memory allocation, execution order, input data, and internal random choices of the algorithm. Therefore, empirical analysis must repeat measurements, control sources of variance, and record enough information for others to reproduce the procedure.

For randomized algorithms, a **seed** (random seed) determines the pseudo-random sequence generated. Recording the seed allows re-running a trial under identical conditions, yet recording only the seed is not enough to guarantee reproducibility: one also needs to know the random number generation algorithm, library version, how random streams are initialized, configuration, data, and runtime environment.

An experimental report can be more trustworthy when:

1. Running multiple trials with a predefined seed selection rule.
2. Distinguishing variance due to a randomized algorithm from variance due to the system.
3. Using the same datasets and measurement conditions when comparing algorithms.
4. Reporting the distribution of results rather than just one favorable number.
5. Saving code, seeds, configuration, data, versions, and run commands.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while also combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions across input scales. Repeating experiments and controlling seeds helps distinguish typical performance, statistical variance, and environmental factors when evaluating algorithms.

## 1. Why repeat experiments?

Measured running time does not depend solely on the algorithm. A measurement can be affected by:

- Operating system scheduling and load from other processes.
- CPU frequency changing with temperature and boost mechanisms.
- CPU caches, filesystem caches, and memory state.
- JIT compilation, library loading, and runtime initialization.
- Garbage collection, memory allocation, and page faults.
- Data placement on disk and device cache state.
- Random seeds or random decisions inside the algorithm.
- Execution order of the versions being compared.

If an algorithm runs in 1.2 seconds once and 1.5 seconds another time, one cannot immediately conclude the code version changed. The discrepancy may come from the measurement environment.

Repeating experiments helps estimate variability. Instead of having only one measurement \(t\), we obtain:

\[
t_1,t_2,\ldots,t_r
\]

and can compute the mean, median, standard deviation, quantiles, or appropriate confidence intervals.

## 2. Distinguishing instances, runs, and replications

Three concepts must be separated:

- **Instance:** a specific problem input, consisting of data and parameters.
- **Run/trial:** one execution of an algorithm on an instance with a specific configuration and random state.
- **Replication/repetition:** a deliberate repetition to estimate variability, possibly using different seeds or re-running the same seed.

For example, a benchmark has 20 distinct graphs, each running a randomized algorithm 30 times with 30 seeds. There are 20 instances and 600 runs. Do not call 600 runs 600 independent instances.

If the goal is evaluating performance across an input distribution, sample many instances. If the goal is measuring internal variance of a randomized algorithm on one fixed instance, repeat multiple seeds on the same instance. The two designs answer two different questions.

## 3. What is a random seed?

Many randomized algorithms do not draw physical random bits for every decision. They use a pseudorandom number generator (PRNG), producing a sequence of numbers from an initial state.

A seed \(s\) initializes the PRNG state:

\[
R_1,R_2,\ldots=\operatorname{PRNG}(s).
\]

With the same PRNG algorithm, same seed, and same call sequence, the generated sequence is usually reproducible.

A seed is not proof that values are truly random or mathematically independent. It is a deterministic input to a pseudo-random process. Statistical quality of the PRNG is a separate matter.

## 4. Recording seeds to re-run an experiment

Suppose an algorithm picks pivots randomly in quicksort. One run uses seed \(s=481516\). If the environment and PRNG call pattern do not change, re-running with that seed can produce the same pivot sequence and execution path.

Pseudocode:

~~~text
run_experiment(input, seed):
    rng = PRNG(seed)
    result = randomized_algorithm(input, rng)
    return result
~~~

An experimental record should save:

- Full seed, not just a truncated portion.
- PRNG name and version.
- How the seed is converted into initial state.
- Number of random streams created.
- Rule for assigning seeds to each thread or worker.
- Algorithm and library versions.

If only the seed is recorded and the library later updates its PRNG algorithm, the number sequence can change. Thus, seeds must accompany generator metadata.

## 5. Same seed does not always guarantee same results

The same seed reproduces the PRNG sequence only under matching conditions. Final results can still differ if:

- The PRNG or library was updated.
- The number of PRNG calls changed due to code edits.
- The order of PRNG calls changed due to parallel scheduling.
- Threads share a single generator and contend for access.
- Numeric types, rounding rules, or hardware architecture changed.
- The algorithm has non-deterministic behavior due to race conditions or undefined behavior.

For parallel programs, a single global seed may not suffice. If workers draw random numbers in a schedule-dependent order, changing core count can give each worker a different sequence.

To improve reproducibility, use separate streams per worker or a splittable/deterministically indexed random number generation scheme.

## 6. What questions do fixed seeds vs. varying seeds answer?

**Using one fixed seed** is appropriate when:

- Debugging an anomalous result.
- Comparing two code versions on the exact same random decision sequence.
- Creating a repeatable example.
- Regression testing after fixing a program.

**Using multiple different seeds** is appropriate when:

- Estimating the result distribution of a randomized algorithm.
- Measuring the probability of hitting bad cases.
- Comparing stability across runs.
- Estimating expected running time or time quantiles.

Using only one fixed seed can make conclusions dependent on one particular pseudo-random sequence. Conversely, varying seeds without saving each seed makes results hard to reproduce.

A good design typically saves a pre-generated list of seeds, uses that list for all runs, and publishes the list or generation rule.

## 7. Choosing seeds before viewing results

Do not try many seeds, pick the seed giving the nicest result, and report only that seed as if it represented the algorithm.

That is a form of selection bias:

1. Run multiple trials.
2. Observe results.
3. Keep only the run with best time or quality.
4. Discard the remaining runs.

If the goal is finding the best solution within a multi-run budget, picking the best run can be a valid strategy. Yet in that case one must explicitly report the run-count budget and compare against another method with an equivalent budget. Do not substitute the best outcome for single-run performance statistics.

For average-performance benchmarks, predefine seeds, repetition count, stopping conditions, and summary metrics.

## 8. Independent replications

One design is running the algorithm multiple times with independent seeds:

\[
s_1,s_2,\ldots,s_r.
\]

We obtain the measurements:

\[
X_1,X_2,\ldots,X_r.
\]

If runs are designed independently and identically distributed, the sample mean:

\[
\overline X=\frac1r\sum_{i=1}^{r}X_i
\]

is an estimate of expectation.

The sample standard deviation:

\[
s=\sqrt{\frac{1}{r-1}
\sum_{i=1}^{r}(X_i-\overline X)^2}
\]

measures dispersion across runs.

The independence assumption must be examined. If runs share PRNG state, share caches, or depend on prior outcomes, they may not be independent replications.

## 9. Paired experiments

When comparing algorithms A and B, instead of running two completely separate groups, we can pair each measurement under identical conditions:

- Same instance.
- Same seed or corresponding random source.
- Same budget and configuration.
- Same initial state if possible.

For the \(i\)-th pair, record:

\[
A_i,\qquad B_i
\]

and compute the difference:

\[
D_i=A_i-B_i.
\]

Analyzing \(D_i\) directly often cancels common variance from instance difficulty or random sequences. This is a paired design.

For example, a particular graph may be hard for both algorithms. Running A and B on the same graph partially cancels shared difficulty when comparing differences. Using two different sets of graphs can mistake input differences for algorithmic differences.

## 10. Common random numbers

Common random numbers (CRN) is the technique of using the same random source for two systems being compared. The goal is creating positive correlation between the two measurements to reduce variance of the difference.

Let \(X_A\) and \(X_B\) be the costs of two algorithms on the same instance and corresponding random source. Variance of the difference:

\[
\operatorname{Var}(X_A-X_B)
=\operatorname{Var}(X_A)
+\operatorname{Var}(X_B)
-2\operatorname{Cov}(X_A,X_B).
\]

If covariance is positive, variance of the difference can drop compared to independent runs.

CRN is not always beneficial. If A and B consume randomness differently, pairing seeds may fail to create meaningful correspondence; covariance can even turn negative. Inspect the design and document clearly how random sources are synchronized.

## 11. Paired benchmark example for randomized quicksort

Suppose we compare two versions of quicksort:

- A selects pivots using an older PRNG.
- B uses an optimized pivot selection strategy.

Design:

1. Pre-generate 50 array instances with specified size and distribution.
2. For each instance, generate 20 seeds.
3. Run A and B on the same (instance, seed) pair.
4. Record time, comparison count, swap count, and order verification outcome.
5. Compute paired time differences.

If B is faster on most pairs and the confidence interval of the difference excludes 0 under the chosen method, that is empirical evidence of improvement under the experimental design. It still does not prove a worst-case bound for all arrays.

## 12. Warm-up and startup state

The first run may include costs absent in later runs:

- Loading libraries and code pages.
- JIT compilation.
- Initializing caches.
- Initial memory allocation.
- Creating thread pools.
- Reading data from disk into cache.

If the goal is measuring steady-state time, perform warm-up before recording official measurements.

However, warm-up must also be documented. If real applications typically run once and exit, cold-start cost is important and should not be stripped away.

Separate:

- Cold-start latency: time from launch to first result.
- Warm steady-state latency: time once runtime and caches have stabilized.
- Throughput: work units processed per unit time during continuous execution.

## 13. Cache and execution order

Caches can heavily alter measured times. A later run can be faster because data already sits in:

- CPU cache.
- OS page cache.
- Library or application caches.
- Storage device cache.

If A always runs before B, B may benefit from caches warmed by A. Results can then bias toward B.

Ways to reduce bias:

- Swap A/B order across experimental blocks.
- Randomize execution order.
- Use identical warm-up procedures.
- Separate cold-cache and warm-cache benchmarks.
- Record clearly whether caches are kept warm or cooled and how.

Do not claim all caches were cleared if merely calling a command that flushes one cache layer. Systems have many layers, and some states cannot be fully controlled from user space.

## 14. Controlling system load and environment

To reduce noise, keep the environment as stable as possible:

- Limit heavy background processes.
- Use the same machine and same power mode.
- Record CPU, RAM, storage device, and operating system.
- Control thread count and affinity when appropriate.
- Monitor temperature or thermal throttling.
- Use identical compiler, runtime, and library versions.
- Record memory limits and container/VM configuration.

It is not always necessary to lock down every factor. What matters is identifying which factors can affect the research question, controlling or measuring them, and documenting remaining limitations.

## 15. Randomizing execution order

If configuration A always runs before B, time-dependent factors like machine load, temperature, or cache can become tied to one specific algorithm.

A crossover design can:

1. Split trials into blocks.
2. Within each block, run both A and B.
3. Randomize the AB or BA order.
4. Repeat across multiple blocks.

Example order:

~~~text
Block 1: B, A
Block 2: A, B
Block 3: B, A
Block 4: A, B
~~~

This ordering reduces the impact of time trends. For more than two algorithms, balanced random permutations can ensure each algorithm appears in varied positions.

## 16. Choosing the number of repetitions

There is no fixed number of repetitions suitable for every benchmark. The required count depends on:

- Measurement variability.
- Size of difference to detect.
- Desired confidence level.
- Time distribution and outliers.
- Cost per run.

If interested in the mean and normal-approximation assumptions fit, the standard error of the mean is:

\[
\operatorname{SE}(\overline X)=\frac{s}{\sqrt r}.
\]

A \(100(1-\alpha)\%\) t-interval:

\[
\overline X\pm
t_{r-1,1-\alpha/2}\frac{s}{\sqrt r}.
\]

With few runs, skewed distributions, or strong outliers, a t-interval may be inappropriate. Consider bootstrap, alternative distributional models, or increasing repetitions.

Predefine stopping rules, such as a minimum repetition count and target confidence interval width. Do not run indefinitely until results hit a desired significance level and stop without declaring the rule, as that distorts confidence levels.

## 17. Mean, median, and quantiles

Execution time typically has a right-skewed distribution: most runs are fast, while a few runs are slowed by GC, page faults, or system load.

Commonly used statistics:

- Mean: sensitive to outliers, useful when total time/expectation is the quantity of interest.
- Median: describes the middle run, more robust against outliers.
- P90/P95/P99: describe the distribution tail and tail latency.
- Min: can reflect the most favorable conditions, yet does not represent typical performance.
- Max: reflects the slowest observed case, not the mathematical worst case.

Do not cherry-pick statistics that look favorable. Choose metrics based on application goals and report enough for readers to understand the distribution.

## 18. Seeds for parallel programs

A single PRNG shared by many workers can cause:

- Lock contention when accessing PRNG state.
- Schedule-dependent draw ordering.
- Difficulty reproducing when worker count changes.
- Workers inadvertently receiving overlapping or correlated sequences.

Commonly used strategies:

1. **One stream per worker:** initialize a dedicated PRNG for each worker.
2. **Sub-seeds from a master seed:** use a deterministic derivation function to generate sub-seeds by worker ID.
3. **Splittable PRNG:** use a generator supporting controlled stream splitting.
4. **Counter-based generator:** determine pseudo-random numbers from seed, counter, and stream ID, reducing call-order dependence.

Merely incrementing a seed by worker ID does not automatically prove streams are independent or non-overlapping. Use mechanisms designed for that purpose and record the algorithm name.

If exact reproduction of parallel results is desired, record worker count, stream assignment method, scheduler, or conditions affecting execution order.

## 19. Distinguishing repeatability, reproducibility, and replicability

Terminology can vary slightly across fields. In this lesson, we use the practical convention:

- **Repeatability:** the same team, same code, same data, and nearly identical environment can re-run and obtain consistent results.
- **Reproducibility:** others can use the provided description, code, and data to re-execute the procedure and obtain compatible results.
- **Replicability:** an independent team can test the conclusions by implementing or collecting data independently.

Some industry standards define these terms differently; therefore, when writing reports, describe the exact repeatable actions concretely rather than relying solely on labels.

## 20. Seeds do not replace an experimental record

To reproduce a run, more than the seed must be saved:

| Component | Information to save |
|---|---|
| Source code | Commit hash, tag, or archive |
| Data | Files, checksums, sources, and generation workflow |
| Algorithm | Version, parameters, feature flags |
| PRNG | Name, version, seed, and streams |
| Parallel execution | Worker count, stream splitting, scheduler config |
| Compiler/runtime | Version, flags, libraries |
| Host machine | CPU, RAM, GPU, disk, operating system |
| Environment | Container/VM, environment variables, resource limits |
| Measurement | Clock, warm-up, repetitions, timeout |
| Results | Raw logs, exit codes, time, memory, and solution quality |

A machine configuration file can change over time; save snapshots or descriptions with sufficient version details.

## 21. Example: designing an experiment for a randomized algorithm

Suppose we need to compare two graph path-finding algorithms with random edge selection steps.

Design:

1. Group instances by vertex count, edge count, and density.
2. Pre-select the instance set and save checksums.
3. Choose 30 seeds per instance.
4. Run A and B on the same (instance, seed) pair if CRN makes sense.
5. Randomize A/B order within each block.
6. Perform warm-up per a fixed rule.
7. Record time, memory, step count, path quality, and success status.
8. Repeat for the predefined number of seeds.
9. Report median, mean, P95, standard deviation, or suitable confidence intervals.
10. Save logs and configs to re-run individual cases.

If A has lower mean time than B yet substantially higher P95, conclusions must reflect both typical levels and tail latency. If A's solution quality varies widely across seeds, report the quality distribution rather than just the best value.

## 22. Checking correctness before measuring performance

A benchmark is only meaningful if the algorithm returns valid results. Before recording times:

- Verify results satisfy constraints.
- Compare against exact solutions on small instances.
- Use property-based tests or invariants when appropriate.
- Check boundary cases.
- Log failed runs, timeouts, or invalid results separately.

Failed runs must not be omitted from reports without clear disclosure. If an algorithm has a failure probability, that probability is a quality metric to measure or prove.

## 23. Outliers and anomalous runs

Outliers can arise from:

- GC or page faults.
- Background processes taking CPU.
- Cache misses or slow I/O.
- A seed producing an internally hard instance.
- Configuration errors or measurement bugs.

Do not delete an outlier merely because it makes results look bad. Before excluding, you must:

1. Identify the cause with evidence.
2. Establish exclusion rules prior to analyzing results if possible.
3. Retain raw data and log excluded runs.
4. Report statistics with and without those points if impact is substantial.

If outliers are part of the real performance distribution, they must be kept when the goal is evaluating reliability or tail latency.

## 24. Multiple runs and hypothesis testing

When comparing A and B, one can test hypotheses:

- \(H_0\): no difference under the defined metric.
- \(H_1\): there is a difference.

With a paired design, analyze the difference sequence \(D_i=A_i-B_i\). If distributional conditions fit, use a paired t-test; otherwise, consider non-parametric tests or bootstrap.

A p-value does not measure effect magnitude and does not prove one algorithm is better on all instances. Report effect size, confidence intervals, and data scope.

If testing many algorithms, configurations, or metrics and reporting only the best comparison, false positive risk increases. Predefine the primary question, or adjust for multiple comparisons when performing many tests.

## 25. Timeouts and censored data

If a run is terminated after timeout \(T_{\max}\), we do not know the actual completion time; we only know:

\[
T_{\mathrm{run}}>T_{\max}.
\]

This is a censored observation that must be recorded, never replaced by the timeout duration and treated as an exact completion.

When reporting benchmarks:

- Record number of completions and number of timeouts.
- State the timeout per configuration.
- Do not count objectives from runs without solutions as valid solutions.
- Use appropriate statistical methods when analyzing time-to-event data.

If averaging only over completed runs, an algorithm with many timeouts can look artificially fast. Report completion rates alongside conditional times.

## 26. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Running only once | Cannot estimate variability | Repeat according to a defined design |
| Recording only the seed | Insufficient to recreate PRNG, code, and environment | Save PRNG, version, stream, config, and data |
| Picking best seed after viewing results | Creates selection bias | Predefine seeds or report best-of-k budget clearly |
| Reusing same seed and claiming runs are independent | Runs may be correlated | Distinguish paired and independent replications |
| Always running A before B | Cache and machine load can bias | Randomize or balance order |
| Inconsistent warm-up | First run adds startup/JIT costs | Specify and standardize warm-up |
| Reporting only mean | Can mask tails and outliers | Report median, quantiles, and dispersion |
| Deleting outliers arbitrarily | Alters conclusions | Use rules, reasons, and keep raw logs |
| Not saving sub-seeds in parallel programs | Unknown which stream each worker used | Save stream assignment rules and worker IDs |
| Calling benchmarks a worst-case proof | Test sets do not cover all instances | Separate empirical data from theoretical guarantees |
| Dropping timeouts and failed runs | Biases statistics | Report completion rates and censored data |
| Stopping once p-value looks small enough | Causes optional-stopping bias | Predefine analysis plan or use proper sequential methods |

## 27. Reproducible experimental design workflow

1. **State the question.** Measuring time, throughput, solution quality, stability, or failure probability?
2. **Choose the experimental unit.** Instance, seed, worker, block, or complete run?
3. **Select data.** State source, size, distribution, and checksums.
4. **Choose PRNG.** Record name, version, seed, and stream creation method.
5. **Build the seed list.** Pre-select seed count and generation rules; save in full.
6. **Choose replication design.** Independent, paired, or common random numbers; explain why.
7. **Control environment.** Warm-up, cache, execution order, system load, CPU, and runtime.
8. **Predefine metrics.** Mean, median, quantiles, CI, gap, throughput, or memory.
9. **Predefine stopping rules.** Run count, timeout, and data exclusion criteria.
10. **Verify correctness.** Validate solutions and record failures.
11. **Save raw data.** Log every seed, every run, and all configurations.
12. **Analyze and publish.** Report statistics, limitations, code, and reproduction instructions.

## 28. Self-check exercises

### Exercise 1

A randomized algorithm runs 20 times on the same instance with 20 seeds. How many instances are there?

**Answer:** One instance and 20 runs. The seeds create replications to measure internal variance on that instance.

### Exercise 2

Why is the same seed not enough to reproduce results?

**Answer:** One must also know PRNG, version, stream initialization, call order, code, data, configuration, and environment; parallel programs also depend on stream assignment and execution scheduling.

### Exercise 3

What benefit does a paired experiment offer when comparing two algorithms?

**Answer:** Pairing results on the same instance/conditions removes shared variance and lets us analyze paired differences directly.

### Exercise 4

When do common random numbers reduce variance of the difference?

**Answer:** When the two paired measurements have positive covariance; the difference variance includes the term \(-2\operatorname{Cov}(X_A,X_B)\).

### Exercise 5

Why should you not report only the best time out of 100 runs?

**Answer:** The best value does not describe typical performance and can create selection bias; report the distribution or statistics aligned with the goal.

### Exercise 6

A run times out after 60 seconds. Can the exact completion time be treated as 60 seconds?

**Answer:** No. We only know completion time exceeds 60 seconds; this is a censored observation.

### Exercise 7

Do repeatability and reproducibility always share the same definitions across every field?

**Answer:** No. Conventions differ across fields; reports should explicitly describe who re-runs, using which code/data/environment, and expected similarity.

## 29. Conclusion

Repeating experiments helps estimate variability and avoid concluding from a single lucky run. Seeds allow reproducing pseudo-random sequences under defined conditions, yet PRNG, version, streams, code, data, and environment must also be saved. Independent replications suit estimating distributions; paired experiments and common random numbers can reduce noise when comparing two algorithms if pairing is meaningful.

A trustworthy benchmark must control warm-up, cache, system load, and execution order; predefine repetition counts, seeds, timeouts, and statistical metrics; and save both failed runs and raw data. Mean, median, quantiles, and confidence intervals answer different questions, so select them according to the objective. Finally, reproducing results requires complete records of code, data, configuration, versions, and procedures. When observed performance is cleanly separated from theoretical guarantees, empirical results become transparent and verifiable.
