# Turning analytical questions into testable hypotheses

Theoretical analysis gives us predictions about how time, memory, or I/O count grows as input size changes. Empirical measurement helps test that prediction on a specific implementation, dataset, and environment. For an experiment to be meaningful, the initial question must be turned into a testable hypothesis: clearly stating which algorithm, which inputs, which metric is measured, what quantitative prediction is made, and what result would cause us to reject the prediction.

A statement like "algorithm A is faster than B" is still too vague. It is necessary to specify faster in terms of wall-clock time, CPU time, or quantile latency; on which input sizes and distributions; with which compiler version and hardware; and what minimum difference has practical significance. A good hypothesis connects the complexity model to a repeatable measurement, while not claiming more than the data supports.

This lesson belongs to the **Empirical Analysis** chapter of the module analyzing correctness, time, and memory of algorithms. The module combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, learners can:

- Turn a performance question into a concrete measurement question.
- Identify independent variables, dependent variables, controlled variables, and experimental units.
- Write a null hypothesis, an alternative hypothesis, and a quantitative prediction.
- Relate hypotheses to \(O\), \(\Theta\), \(\Omega\) models, recurrence relations, or cost models.
- Choose appropriate input sizes, distributions, and structures.
- Design benchmarks with repetition, randomization, and noise control.
- Interpret confidence intervals, effect sizes, and limits of inference.
- Distinguish empirical evidence over a measured range from an asymptotic proof.

## 1. Why do we need a testable hypothesis?

Algorithm analysis often yields conclusions of the form:

\[
T_A(n)=O(n\log n),\qquad
T_B(n)=O(n^2)
\]

This is a statement about the asymptotic growth rate in a cost model. It does not automatically tell us which algorithm runs faster at all practical sizes. Hidden constants, initialization overhead, memory allocation, cache, I/O, and implementation quality can cause an algorithm with a lower growth order to still be slower on small inputs.

A good experiment does not merely ask "is it faster?" but must determine:

1. What is predicted from the analysis?
2. Which observable quantity reflects that prediction?
3. Which inputs and environment factors are held fixed or varied?
4. Which results would be consistent with the hypothesis?
5. Which results would contradict the hypothesis?
6. How large is the uncertainty of the measurement?

A hypothesis must be capable of being falsified by an observable result. If every outcome can be explained as "consistent with the hypothesis", the statement is not specific enough to test.

## 2. Starting from an analytical question

A good analytical question identifies a phenomenon to explain or a choice to evaluate.

For example:

- Does the time of sorting algorithm A grow closer to \(n\log n\) or closer to \(n^2\)?
- When the input size doubles, how much does peak memory increase?
- Does batching read requests reduce the number of I/O operations?
- Does increasing the number of threads from 4 to 8 improve wall-clock time?
- Does the new data structure reduce the p95 query latency?
- Does task creation overhead account for a significant share of execution time?

A question should avoid bundling multiple issues. If you change the algorithm, the data structure, and the compiler all at once, the results will not tell you which change caused the difference.

### 2.1. Conversion pattern

A question can be converted along the chain:

\[
\text{Question}
\rightarrow
\text{Metric}
\rightarrow
\text{Model}
\rightarrow
\text{Prediction}
\rightarrow
\text{Test criterion}
\]

Example:

| Component | Content |
|---|---|
| Question | Does algorithm A scale better than B as \(n\) increases? |
| Metric | Median wall-clock time \(T(n)\) |
| Model | A has cost close to \(n\log n\), B close to \(n^2\) |
| Prediction | The time ratio B/A increases when \(n\) grows sufficiently large |
| Test criterion | Measure across predefined sizes and check the trend of the ratio along with confidence intervals |

This pattern helps the experimenter know in advance what data to collect and avoid choosing an interpretation after seeing the results.

## 3. Identifying the metric to measure

There is no single metric that represents "performance". Choosing the wrong metric can cause the experiment to answer a different question from the original one.

### 3.1. Time

Commonly used metrics:

- **Wall-clock time:** actual elapsed time from start to completion.
- **CPU time:** total CPU time used; in a multithreaded program this can exceed wall-clock time.
- **Latency:** time to complete an individual request.
- **Throughput:** number of requests or elements processed per unit of time.
- **Latency quantiles:** p50, p90, p95, or p99 to describe the tail of the distribution.

If a user waits for a single query, latency is usually more appropriate than throughput. If the system processes a continuous stream of work, throughput may matter more.

### 3.2. Memory

One can measure:

- Peak memory.
- Total bytes allocated.
- Number of allocations.
- Heap size after completion.
- Auxiliary memory of the algorithm relative to input size.

Peak memory should not be equated with total bytes allocated. A program can allocate and free many small regions, resulting in a large total allocation volume but low peak memory.

### 3.3. I/O and locality

Appropriate metrics may include:

- Number of blocks read/written.
- Total bytes read/written.
- Number of cache misses or page faults.
- Number of random I/O requests.
- Device wait time.

To test a hypothesis about locality, measuring wall-clock time alone may not suffice. Additional I/O or hardware counters are needed if tools support them.

### 3.4. Parallelism

For parallel algorithms, one can measure:

- Time with \(P\) processors or threads.
- Speedup \(S_P=T_1/T_P\).
- Efficiency \(E_P=S_P/P\).
- Throughput by thread count.
- Synchronization and communication wait time.
- Load imbalance across threads.

A hypothesis that "increasing threads will speed things up" must specify the expected speedup rate, the range of thread counts, and the input size.

## 4. Identifying independent, dependent, and controlled variables

An experiment can be described by the following types of variables:

- **Independent variable:** factor actively varied by the experimenter, e.g., size \(n\), thread count \(P\), block size \(B\), algorithm, or configuration.
- **Dependent variable:** measured outcome, e.g., time, peak memory, I/O count, or throughput.
- **Controlled variable:** factor kept constant, e.g., compiler version, hardware, operating system, runtime configuration, and input generation method.
- **Confounding variable:** uncontrolled factor that may affect results, e.g., background tasks, CPU temperature, frequency scaling, or warm/cold cache.

Example of testing the effect of input size:

| Role | Variable |
|---|---|
| Independent | \(n\in\{10^3,2\cdot10^3,4\cdot10^3,\ldots\}\) |
| Dependent | Wall-clock time of one run |
| Controlled | Same CPU, compiler, flags, seed, and input distribution |
| Confounding to monitor | Temperature, background processes, CPU frequency, cache state |

If multiple independent variables are changed simultaneously, a factorial design or another plan is needed to separate their effects.

## 5. Experimental units and sampling subjects

An experimental unit is the entity to which a single independent observation is attached. In algorithm benchmarking, the unit may be:

- One run with an independently generated input.
- One complete dataset.
- One query drawn from a query set.
- One newly launched process.

Every inner loop iteration within the same run should not be treated as independent samples if they share cache state, temperature, or system load. Measuring one million operations in a single process does not mean having one million independent samples.

When comparing two algorithms, a paired design can be used: run both A and B on the same input or the same seed under equivalent conditions. Then analyze the difference or ratio for each pair. This reduces the effect of varying difficulty across inputs.

## 6. Writing null and alternative hypotheses

In statistical testing, one typically specifies:

- \(H_0\): the null hypothesis, describing the baseline state or no effect under the chosen definition.
- \(H_1\): the alternative hypothesis, describing the effect the experiment aims to find evidence for.

Example comparing the execution time of two algorithms on a specified input distribution:

\[
H_0:\operatorname{median}(T_A-T_B)=0
\]

\[
H_1:\operatorname{median}(T_A-T_B)<0
\]

The alternative hypothesis is directional because the question is whether A is faster than B. If the question is only "are they different?", one can use:

\[
H_1:\operatorname{median}(T_A-T_B)\ne0
\]

Whether the test is one-sided or two-sided must be chosen before looking at the results. The test direction should not be changed after observing the data.

### 6.1. Statistical hypotheses do not replace algorithmic hypotheses

The statement "A has \(O(n\log n)\) time" is a hypothesis about a growth model. The statement "the median time of A is lower than B at \(n=10^6\)" is an empirical hypothesis about a metric under a specific condition.

The two statements are related but not equivalent. A finite experiment does not prove an asymptotic bound for all \(n\), and an asymptotic bound does not guarantee an algorithm has small constants at all finite sizes.

## 7. A hypothesis must have a quantitative prediction

A useful hypothesis states what will happen when the independent variable changes.

Example:

> When \(n\) doubles in the range \(n\geq n_0\), the time of A increases approximately by a factor of 2, while the time of B increases close to a factor of 4.

This statement can be tested using the ratios:

\[
R_A(n)=\frac{T_A(2n)}{T_A(n)},\qquad
R_B(n)=\frac{T_B(2n)}{T_B(n)}
\]

If A has the form \(T_A(n)\approx c n\log n\), then:

\[
R_A(n)\approx
\frac{2n\log(2n)}{n\log n}
=2\left(1+\frac{\log2}{\log n}\right)
\]

The ratio approaches 2 as \(n\) grows.

If B has the form \(T_B(n)\approx d n^2\), then:

\[
R_B(n)\approx\frac{d(2n)^2}{dn^2}=4
\]

At finite sizes, A does not necessarily have a ratio equal to 2 because the logarithmic factor and lower-order cost terms still have an effect.

## 8. Choosing the growth model to test

Some common models:

| Model | Predicted form |
|---|---|
| Constant | \(T(n)=c\) |
| Logarithmic | \(T(n)=c\log n+d\) |
| Linear | \(T(n)=cn+d\) |
| Linearithmic | \(T(n)=cn\log n+d\) |
| Polynomial of degree \(p\) | \(T(n)=cn^p+d\) |
| Exponential | \(T(n)=c\alpha^n+d\), \(\alpha>1\) |

These are approximate models over the measured range, not exact formulas for every run. \(c,d\) are parameters to be estimated; additional terms may be needed when data indicates a simple model does not fit.

### 8.1. Do not choose a model just because the curve looks good

Many models can fit a narrow range of \(n\) well. For instance, over a small size interval, \(n\log n\) and \(n^{1.2}\) can have very similar curves.

You should:

- Choose models based on algorithm analysis before looking at the results.
- Measure over a sufficiently wide range of sizes if resources permit.
- Compare prediction error and residuals, not just \(R^2\).
- Test the model on sizes not used for fitting.
- Report that conclusions apply only within the measured range.

## 9. Normalizing time by the model

If a model predicts \(T(n)\) is proportional to \(g(n)\), one can inspect:

\[
Q(n)=\frac{T(n)}{g(n)}
\]

If \(Q(n)\) stabilizes around a level as \(n\) increases, the data is consistent with the model in the observed range.

For example:

- For a linear hypothesis, inspect \(T(n)/n\).
- For an \(n\log n\) hypothesis, inspect \(T(n)/(n\log n)\).
- For a quadratic hypothesis, inspect \(T(n)/n^2\).

If the normalized ratio systematically increases or decreases, the model may be missing a term, the range of \(n\) may not be large enough, or the input assumptions may not hold.

Normalization alone does not prove an asymptotic order. Constants, cache, allocators, and phase-transition effects can cause the ratio to fluctuate over a finite range.

## 10. Designing meaningful inputs

Size \(n\) does not fully describe the difficulty of all inputs. Two inputs with the same \(n\) can produce very different branch counts, comparison counts, duplication levels, or locality.

For example, with sorting algorithms, one should distinguish:

- Random data.
- Already ascending data.
- Descending data.
- Many duplicate elements.
- Nearly sorted data.

With graph algorithms, besides the number of vertices \(V\) and edges \(E\), one must consider:

- Sparse graphs and dense graphs.
- Degree distribution.
- Connected components.
- Diameter or community structure.

With hash algorithms, one needs to vary load factor and key distribution. With online algorithms, one must construct representative request sequences and adversarial sequences according to the stated model.

A hypothesis must specify the input domain to which it applies. If only random data is tested, the same conclusion cannot be drawn for structured inputs.

## 11. Selecting input sizes

A sequence of sizes can be chosen geometrically:

\[
n_i=n_0r^i,\qquad r>1
\]

For example, \(r=2\) helps observe the ratio when doubling the input. If running time grows very rapidly, a smaller ratio can be used to avoid overly expensive points.

You should choose:

- Small sizes to observe fixed overhead.
- Medium sizes to see the transition region.
- Large sizes to observe the growth trend.
- Additional sizes around the point where algorithms A and B swap performance order.

You should not select only sizes where one algorithm happens to run well. If an algorithm cannot finish at large sizes, record timeouts or resource limits according to a predefined rule, rather than dropping samples without explanation.

## 12. Controlled variables and running conditions

The following factors can alter results:

- CPU, core count, cache, and memory.
- Operating system, kernel, and runtime version.
- Compiler, compiler version, and optimization flags.
- Math libraries, data structures, and allocator.
- CPU frequency, turbo state, and thermal limits.
- Background tasks and system load.
- Warm or cold cache state.
- Data placement, filesystem, and storage device.
- Thread count, affinity, and NUMA policy.

A benchmark report should record enough configuration details for others to understand the conditions of the results. If compiler or hardware changes between two algorithms, the entire difference cannot be attributed to the algorithm.

## 13. Warm-up, cache, and execution order

Some environments have startup time:

- JIT compilation or dynamic optimization.
- Library loading and memory initialization.
- Warming caches and page tables.
- Creating thread or connection pools.

If the goal is to measure steady state, warm up according to a predetermined rule before collecting samples. If the goal is to measure cold start time, the startup portion must be kept inside the measurement.

A fixed execution order of A then B can introduce bias if the machine heats up or background load shifts. One can randomize the order or alternate in paired blocks:

~~~text
round 1: B, A
round 2: A, B
round 3: B, A
...
~~~

With a paired design, A and B should use the same input data or inputs paired by difficulty characteristics.

## 14. Number of repetitions and sample quality

A single measurement does not show variability. Repetitions are needed to estimate the distribution of results.

The number of repetitions depends on:

- System noise.
- Magnitude of the difference to detect.
- Cost of a single run.
- Variability across inputs.
- Statistical analysis method.

There is no fixed number of repetitions suitable for every experiment. A pilot study can be run to estimate variability, then sample size chosen for the main experiment. Stopping rules should be decided in advance; one should not arbitrarily add repetitions until reaching the desired result.

If execution time is too short relative to timer resolution, measure multiple executions in a batch or increase the work size, while ensuring batching does not alter the state being measured.

## 15. Randomization and pairing

Randomizing execution order helps spread out the effects of time-varying fluctuations. Pairing helps reduce noise from input differences.

For example, for each seed \(s_i\):

1. Generate an input \(x_i\).
2. Run A on \(x_i\), record \(T_{A,i}\).
3. Run B on the same \(x_i\), record \(T_{B,i}\).
4. Randomize the A/B order across seeds.
5. Compute the difference or ratio for each pair.

Difference:

\[
D_i=T_{A,i}-T_{B,i}
\]

Ratio:

\[
R_i=\frac{T_{A,i}}{T_{B,i}}
\]

If times have a right-skewed distribution, analyzing log ratios may be more appropriate:

\[
Z_i=\log T_{A,i}-\log T_{B,i}
=\log R_i
\]

Pairing is only valid when the pairs are genuinely equivalent by design; two completely different inputs must not be paired just to make a nice table.

## 16. Analyzing measured data

After collecting data, summarize both central tendency and dispersion.

Commonly used statistics:

- Mean.
- Median.
- Standard deviation.
- Interquartile range (IQR).
- p90, p95, or p99 quantiles.
- Confidence intervals for differences, ratios, or model parameters.

The mean is sensitive to extreme values. The median is more robust when a few runs are interrupted. For user-facing systems, tail quantiles may matter more than the mean.

A slow sample should not be deleted merely because it "looks unusual". Only exclude samples if there is a predefined exclusion rule and evidence of measurement error, such as another process hogging CPU or a failed run.

## 17. Confidence intervals and uncertainty

A point estimate does not convey certainty. A confidence interval indicates how compatible the data is with a range of parameter values under the chosen statistical method.

For example, if the median time ratio:

\[
R=\frac{T_A}{T_B}
\]

has a 95% confidence interval of \([0.82, 0.91]\), the data supports that A uses less time than B under the measured conditions, because the entire interval lies below 1.

If the interval is \([0.92, 1.08]\), the data does not clearly distinguish whether A is faster or slower. That does not prove the two algorithms are equivalent; the experiment may lack sufficient precision to detect a difference.

Confidence intervals must be computed according to the data design. For paired samples, compute the interval for the paired difference or log ratio, rather than assuming two completely independent groups.

## 18. Statistical significance and practical significance

A difference can be statistically significant yet too small to matter in practice. Conversely, a practically large difference may fail to reach statistical significance because sample size is small or data fluctuates heavily.

Before the experiment, determine the minimum effect threshold of interest:

\[
\delta_{\min}
\]

For example, a development team might consider only a time reduction of 5% or more operationally meaningful. Then the question is not just whether the difference differs from 0, but whether the effect is large enough to exceed the 5% threshold.

One should report:

- Effect estimate.
- Confidence interval.
- Pre-selected practical threshold.
- Sample size and sampling method.
- Experimental conditions.

A p-value alone should not be used to decide which algorithm is better.

## 19. Checking growth models

Suppose pairs \((n,T(n))\) are measured. Models can be checked in several ways:

### 19.1. Doubling ratio

\[
R(n)=\frac{T(2n)}{T(n)}
\]

Some ideal trends:

| Model | Approximate ratio at large n |
|---|---|
| \(T(n)=\Theta(1)\) | 1 |
| \(T(n)=\Theta(\log n)\) | Approaches 1 |
| \(T(n)=\Theta(n)\) | 2 |
| \(T(n)=\Theta(n\log n)\) | Approaches 2 from above |
| \(T(n)=\Theta(n^2)\) | 4 |
| \(T(n)=\Theta(n^p)\) | \(2^p\) |

Ratios are useful for detecting trends, though finite values can be affected by fixed overhead and cache.

### 19.2. Log-log slope

If:

\[
T(n)\approx cn^p
\]

then:

\[
\log T(n)\approx\log c+p\log n
\]

The slope of the regression line on log-log axes estimates the exponent \(p\). For models with logarithms or multiple terms, the slope can vary with \(n\); a line fitted over a small range should not be interpreted as conclusive proof of a polynomial degree.

### 19.3. Residuals and out-of-sample prediction

After fitting a model, compute residuals:

\[
e_i=T_i-\widehat T(n_i)
\]

Residuals showing structure with respect to \(n\) indicate the model may be missing a term. Hold out some sizes as a test set, not used for initial parameter estimation, then evaluate how well the model predicts them.

## 20. Complete example: testing the prediction that A grows like n log n

Suppose source code analysis predicts:

- A splits data into two halves, solves recursively, then merges linearly, so \(T_A(n)=\Theta(n\log n)\).
- B uses two nested loops, so \(T_B(n)=\Theta(n^2)\).

### 20.1. Question

When input size increases from \(n\) to \(2n\), does A's time grow close to a factor of 2 and B's close to a factor of 4 in a sufficiently large size range?

### 20.2. Hypotheses

Trend hypotheses:

\[
H_A: \frac{T_A(2n)}{T_A(n)}
\text{ approaches }2
\]

\[
H_B: \frac{T_B(2n)}{T_B(n)}
\text{ approaches }4
\]

Comparison hypotheses:

\[
H_0:\text{ the ratio }T_B(n)/T_A(n)
\text{ does not increase with }n
\]

\[
H_1:\text{ the ratio }T_B(n)/T_A(n)
\text{ increases with }n
\]

These are trend statements over the measured range; the method for estimating ratios and confidence intervals must be defined in advance.

### 20.3. Design

- Select sizes doubling from \(2^{10}\) up to the level where both algorithms can still run.
- Generate multiple independent inputs from the same distribution.
- Use the same input for A and B in each pair.
- Fix compiler, optimization flags, machine, and data type.
- Warm up according to a uniform rule.
- Randomize the A/B execution order.
- Repeat enough times as determined from pilot variability.
- Record wall-clock time, CPU time, and peak memory.

### 20.4. Analysis

For each size, compute the median and confidence interval of:

\[
R_A(n)=T_A(2n)/T_A(n)
\]

\[
R_B(n)=T_B(2n)/T_B(n)
\]

Also compute:

\[
Q(n)=T_B(n)/T_A(n)
\]

If \(R_A(n)\) approaches 2, \(R_B(n)\) is close to 4, and \(Q(n)\) increases systematically, the results align with the predictions within the measured range. If not, examine overhead, input data, memory, compiler, or initial analytical assumptions.

### 20.5. Permissible conclusions

A reasonable conclusion:

> On the described configuration and input distribution, the doubling ratios and the \(T_B/T_A\) ratio are consistent with the \(n\log n\) prediction for A and \(n^2\) for B within the measured size range.

One should not conclude:

> The experiment proves A is always \(O(n\log n)\) and B is always \(O(n^2)\) for all inputs.

Asymptotic complexity must be proven from the algorithm and assumptions; benchmarks only provide empirical evidence for specific implementations and input domains.

## 21. Testing hypotheses about memory

Suppose space analysis predicts auxiliary memory of algorithm A is \(O(n)\). This can be turned into a hypothesis:

> When \(n\) doubles, peak auxiliary memory increases approximately twofold after removing fixed runtime memory overhead.

The measured quantity must be defined:

- Total process memory or algorithm-specific auxiliary memory?
- Are input and output buffers included?
- Is temporary library memory included?
- Is peak memory or cumulative allocated bytes measured?

If only the process resident set size is measured, runtime and library memory can mask the growth due to the algorithm. One can run across multiple \(n\), measure peak memory, and use the model:

\[
M(n)=M_0+cn
\]

where \(M_0\) is the fixed portion. If \(M(n)-M_0\) grows nearly linearly in the measured range, the results match the linear prediction in that range.

## 22. Testing hypotheses about I/O

Suppose algorithm X sequentially scans a file of \(N\) elements with blocks containing \(B\) elements. The model predicts:

\[
IO_X(N)\approx\left\lceil\frac NB\right\rceil
\]

An algorithm Y reading individual elements at random addresses may require nearly one block read per request if requests touch different blocks and are not cached.

Empirical hypothesis:

> Holding \(N\) and the number of processed elements equivalent, X has fewer block reads than Y on datasets larger than cache.

To test this, one must:

- Use the same set of records and identical logical output.
- Define warm or cold cache.
- Measure block I/O count or page faults if tools support it.
- Record block size and relevant cache capacity.
- Separate bytes read from number of requests.

If only time is measured, results may reflect device latency and system load rather than I/O count alone.

## 23. Testing hypotheses about parallelism

Suppose work \(W\), span \(S\), and an ideal model predicts:

\[
T_P\approx W/P+S
\]

One can ask:

> As \(P\) increases, does time decrease according to the work-span model until span and overhead dominate?

The design should measure:

- \(P=1,2,4,8,\ldots\) within hardware limits.
- Wall-clock time and CPU time.
- Speedup \(T_1/T_P\).
- Efficiency \(T_1/(P T_P)\).
- Barrier/lock wait time and communication.
- Number of ready tasks over time.

If speedup stops increasing, one should not immediately conclude the algorithm has a large span. Causes could be scheduling overhead, memory contention, false sharing, RAM bandwidth, or load imbalance. Further measurements are needed to distinguish them.

## 24. Rejection criteria and decision rules

Before running, state clearly which results are considered inconsistent with the hypothesis.

Example:

- Hypothesis: time of A grows nearly linearly when \(n\) doubles.
- Metric: ratio \(T_A(2n)/T_A(n)\).
- Measured range: \(n\geq n_0\).
- Practical agreement region: ratio lies in \([1.8, 2.3]\) with reported uncertainty.
- Revision criterion: ratio systematically exceeds the predicted region across multiple consecutive sizes.

An acceptance interval like the above is an empirical threshold chosen by the researcher, not a mathematical constant of the \(O(n)\) notation. It must be justified based on measurement noise and application goals.

If data lacks sufficient precision to distinguish two models, the proper conclusion is "insufficient evidence", not automatically accepting \(H_0\).

## 25. Reproducibility and reporting

An experimental report should record:

- Predefined question and hypothesis.
- Source code version or commit.
- Compiler, optimization flags, and libraries.
- Hardware, operating system, and runtime.
- Input generation method, seed, and distribution.
- Input sizes and repetition counts.
- Warm-up, randomization, and sample exclusion rules.
- Exact definitions of measured metrics.
- Raw data and analysis code if available.
- Effect estimates, confidence intervals, and limitations.

A seed reproduces a random input, but does not guarantee identical running times because the system environment can change. Both the seed and execution conditions must be saved.

## 26. Complete workflow from question to conclusion

1. Write a narrow question focusing on a single relationship to test.
2. State the theoretical model or rationale for the prediction.
3. Choose primary and secondary metrics.
4. Identify independent, dependent, controlled, and confounding variables.
5. Write \(H_0\), \(H_1\), or an appropriate trend hypothesis.
6. Provide a quantitative prediction and domain of applicability.
7. Choose representative and boundary datasets.
8. Choose sizes, repetition counts, and experimental units.
9. Define warm-up, pairing, randomization, and sample exclusion rules.
10. Collect raw data along with environment information.
11. Compute descriptive statistics, confidence intervals, and effect sizes.
12. Compare results against predefined criteria.
13. Analyze causes if results deviate from predictions.
14. Write conclusions scoped to the implementation, data, and measured range.

## 27. Common mistakes

- **Asking overly broad questions.** "A is better than B" does not specify better in which metric.
- **Failing to specify the input domain.** Conclusions from random data do not automatically apply to structured data.
- **Changing hypotheses after viewing results.** This increases the risk of cherry-picking conclusions to fit the data.
- **Confusing statistical hypotheses with asymptotic bounds.** Testing on finite samples does not prove \(O\), \(\Theta\), or \(\Omega\).
- **Measuring only once.** Variability cannot be estimated from a single observation.
- **Treating loops within the same run as independent samples.** They typically share system state.
- **Changing multiple factors simultaneously without factorial design.** Causes of differences cannot be separated.
- **Reporting only the mean.** Skewed distributions and latency tails can be masked.
- **Deleting slow samples without a rule.** This creates bias favoring the desired conclusion.
- **Reporting only p-values.** Effect size, confidence intervals, and practical significance are also needed.
- **Fitting a model over too narrow a range.** Different growth functions can look similar over a small range.
- **Failing to record seeds and configurations.** Others cannot recreate the experimental conditions.
- **Interpreting correlation as causation.** A confounding variable may produce the observed difference.
- **Concluding beyond the scope of the data.** Benchmarks do not represent every input, computer, and implementation version.

## 28. Self-study exercises

**Exercise 1.** What information is missing from the question "is algorithm A faster than B?" for it to become a testable empirical question?

**Suggested answer:** It needs the time metric (wall-clock, CPU, or latency), input size and distribution, hardware/software configuration, sampling method, repetition count, and the difference considered meaningful. It must also specify which implementation versions of A and B are used.

**Exercise 2.** An algorithm is predicted to have \(T(n)=\Theta(n^2)\). If \(n\) doubles, approximately what ideal time ratio is expected? State at least two reasons why the measured ratio might differ.

**Suggested answer:**

\[
\frac{T(2n)}{T(n)}\approx\frac{(2n)^2}{n^2}=4
\]

The actual ratio may differ due to fixed overhead, cache, memory allocation, compiler, CPU temperature, or \(n\) not being large enough.

**Exercise 3.** When comparing A and B, why run both on the same inputs in a paired design?

**Suggested answer:** Input difficulty can affect execution time. Pairing on the same input reduces variability caused by data, focusing on the difference between the two algorithms. Execution order should be randomized to reduce time-based bias.

**Exercise 4.** The 95% confidence interval for the time ratio \(T_A/T_B\) is \([0.94, 1.06]\). Can we conclude A is faster than B?

**Suggested answer:** Not yet. The interval contains 1, so the data does not clearly distinguish whether A is faster or slower. This does not prove the two algorithms are equivalent; one should examine variability, sample size, and the practical effect threshold to detect.

## Conclusion

To test a prediction about an algorithm, turn the question into a quantitative hypothesis with clear measured metrics, independent variables, input domain, and decision criteria. Benchmark design needs to control running conditions, use appropriate inputs, repeat sufficiently, pair or randomize when necessary, and report uncertainty. Growth ratios, model normalization, and regression can show which prediction the data aligns with in the measured range. Empirical conclusions must be limited to the implementation and experimental conditions; they provide supporting evidence for theoretical analysis rather than replacing proofs of asymptotic complexity.
