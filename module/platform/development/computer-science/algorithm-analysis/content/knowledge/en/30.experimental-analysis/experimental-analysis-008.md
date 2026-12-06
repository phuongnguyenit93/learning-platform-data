# Medians, quantiles, dispersion, and outlier runs

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions across input scales.

This lesson belongs to the **Empirical Analysis** chapter. When measuring an algorithm multiple times, results rarely match identically. The operating system schedules processes differently, caches may be warm or cold, the garbage collector may run mid-measurement, storage devices have fluctuating latency, and workers may contend for resources. A table listing only average times fails to show stability or behavior in the tail of the distribution.

Statistics such as median, quantiles, interquartile range, and median absolute deviation help describe benchmark data from multiple perspectives. They also help detect anomalous runs, yet a divergent value is not automatically an error to delete. It might be measurement noise, or it might be a real event that users will encounter in operation.

This lesson explains how to summarize running-time distributions, clearly define quantile calculation methods, measure dispersion, identify outliers, distinguish warm-up from anomalies, and report uncertainty when comparing algorithms. The goal is drawing verifiable conclusions rather than picking a favorable number from many runs.

## 1. Empirical data and unit of observation

Suppose we measure the running time of an algorithm on the same input configuration multiple times. The result is a sequence of positive numbers:

\[
x_1,x_2,\ldots,x_n
\]

where x_i is the time of the i-th run and n is the number of recorded runs. One can measure in microseconds, milliseconds, or seconds; all calculations must use the same unit.

### 1.1. Defining a single run properly

A run can be:
- One program launch processing an entire dataset.
- One independent request sent to a running service.
- One benchmark loop of many operations, taking total time divided by operation count.
- One pass processing a dataset on a worker.

Do not mix these observation types in the same sample. For example, process startup time and time of a single request after the service is ready measure two different phases.

If a benchmark run executes thousands of operations in one process, those operations may share cache, JIT, allocator, and runtime state. They are not necessarily thousands of independent observations. The statistical unit should reflect how the real workload executes.

### 1.2. Recording metadata alongside time

Each observation should accompany enough information to explain results:
- Program version, commit, or build.
- Input size and characteristics.
- CPU, memory, operating system, and runtime.
- Compiler settings and run flags.
- Number of workers, threads, or processes.
- Cache state and whether startup time is included.
- Measurement timestamp, system load state, and notable events.
- Measurement unit and timing method.

Without metadata, a slow run can be misattributed to the algorithm when the cause was a background process or a page fault.

### 1.3. Time distributions are often right-skewed

Running time is a non-negative quantity. Many benchmarks have most runs clustered around one region, while some runs are substantially slower due to resource contention, garbage collection, or I/O. The distribution therefore often has a long right tail.

With right-skewed data, the arithmetic mean can be pulled up by a few large runs. The median and quantiles usually better describe typical levels and tail behavior.

### 1.4. Descriptive statistics do not replace complexity models

A benchmark may show the median growing nearly linearly as n increases, yet that does not prove an O(n) bound for all inputs. Asymptotic analysis is reasoning about the algorithm; empirical statistics describe observed inputs, environments, and runs.

The two approaches complement each other:
- Theoretical analysis explains mechanisms and limits.
- Experiments check constants, cache effects, runtime behavior, and specific workloads.

## 2. Mean and median

### 2.1. Arithmetic mean

The mean of n observations is:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

The mean uses all values and has useful algebraic properties. However, it is sensitive to very large or very small values.

For example, times of five runs are:

\[
10,\ 10,\ 11,\ 12,\ 57\text{ ms}
\]

Mean:

\[
\bar{x}=\frac{10+10+11+12+57}{5}=20\text{ ms}
\]

Four runs lie in 10–12 ms, yet the mean is 20 ms due to one run taking 57 ms.

### 2.2. Median

The median is the middle value after sorting the data in ascending order.

Let the sorted sequence be:

\[
x_{(1)}\leq x_{(2)}\leq\cdots\leq x_{(n)}
\]

If n is odd:

\[
\operatorname{Median}(x)=x_{((n+1)/2)}
\]

If n is even, a common convention is averaging the two middle values:

\[
\operatorname{Median}(x)
=\frac{x_{(n/2)}+x_{(n/2+1)}}{2}
\]

In the example above, the sorted sequence is 10, 10, 11, 12, 57 ms. The median equals 11 ms, reflecting the typical level of most runs better than the mean.

### 2.3. When to report the median?

The median is suitable when:
- Data is skewed or contains some very slow runs.
- We want to describe the run in the middle of the distribution.
- The benchmark experiences hard-to-control system noise.
- Some runs may be interrupted without sufficient basis to exclude them.

The median does not show dispersion. Two algorithms can share the same median while one has very stable times and the other has a long slow tail. Therefore, the median should not be reported alone.

### 2.4. The mean remains useful

If every run matters and the goal is total expected time over a workload distribution, the mean can be an important metric. The mean is also suited when summing costs across many tasks: total time of many tasks relates directly to the sum of observations.

Good presentation typically gives the median alongside a dispersion measure, adding the mean if it answers a specific operational question.

## 3. Quantiles and percentiles

Quantile p describes the threshold at or below which a fraction p of the data lies. In benchmarks, commonly used percentiles include P50, P90, P95, and P99.

- P50 usually coincides with the median under common conventions.
- P90 is the threshold that roughly 90% of observations do not exceed.
- P95 describes a slower tail than P90.
- P99 focuses on very slow runs, yet requires many observations for stable estimation.

### 3.1. Nearest-rank method

A simple convention is nearest-rank. For quantile p in (0, 1], sort the data ascending and pick:

\[
k=\lceil pn\rceil
\]

using 1-based indexing. Then:

\[
Q_p=x_{(k)}
\]

For example, given 20 observations and computing P90:

\[
k=\lceil 0.9\cdot 20\rceil=18
\]

P90 is the value at position 18 from smallest to largest.

### 3.2. Multiple quantile conventions exist

Some libraries use linear interpolation between two sorted points. Different methods can yield different results, especially when n is small.

Therefore, reports must state:
- The software or function used to compute them.
- The quantile convention or interpolation method.
- How duplicate values are handled.
- Number of observations n.

Do not compare two P95 values computed under two different conventions without noting it.

### 3.3. Reading P90, P95, and P99

If P95 = 18 ms, one can interpret that roughly 95% of observations do not exceed 18 ms under the chosen estimation method; about 5% lie in the upper tail.

Quantiles do not mean every request completes within that threshold. P99 is also not an absolute upper bound; about 1% of observations can be larger.

In online services, tail quantiles matter because users are affected by rare slowdowns. A system with good P50 yet very high P99 can still deliver an unstable experience.

### 3.4. Sample size affects tail quantiles

With n = 100, the 1% tail corresponds to only one expected observation on average. P99 is thus very sensitive to a single value.

With n = 1,000, the 1% tail has about 10 expected observations. Estimates can still fluctuate appreciably. Assessing P99 stably typically requires more runs while ensuring observations represent the workload and are not overly correlated.

No single sample size fits every system. Choose n based on the target quantile, variance level, acceptable confidence interval width, and experimental cost.

### 3.5. Quantiles cannot be added arbitrarily

P95 of the total time of two phases does not necessarily equal the sum of P95 of each phase. Phases may correlate or their tails may occur in different runs.

If end-to-end latency quantiles are needed, measure end-to-end time directly on each observation. Do not add component quantiles and treat that as the total quantile without justification about distributional relationships.

## 4. Dispersion: how much does the data vary?

Dispersion tells how close or far observations lie from the center. The same central value can accompany very different levels of variability.

### 4.1. Range

Range is:

\[
R=x_{\max}-x_{\min}
\]

It is easy to compute and gives the distance between the two extreme values. However, just one anomalous observation can sharply inflate R. Thus, range is sensitive to outliers and depends on sample size.

### 4.2. Interquartile range (IQR)

Q1 is the 25th percentile, Q3 is the 75th percentile. Interquartile range:

\[
\boxed{IQR=Q_3-Q_1}
\]

IQR describes the width of the middle 50% of observations. It is less sensitive to extreme values than range and standard deviation.

When reporting IQR, state the convention used to compute Q1 and Q3. With small samples, different quantile methods can produce different IQRs.

### 4.3. Median absolute deviation (MAD)

MAD is computed by taking the absolute deviation of each observation from the median, then taking the median of those deviations:

\[
\boxed{
MAD=\operatorname{Median}(|x_i-\operatorname{Median}(x)|)
}
\]

MAD is a robust measure against a few outlier values. If one extremely slow run occurs, MAD typically changes less than standard deviation.

For nearly normal data, a normalized version can be used:

\[
MAD_{\mathrm{normal}}\approx 1.4826\cdot MAD
\]

The factor 1.4826 scales normalized MAD to match standard deviation under normality assumptions. Benchmark times are typically right-skewed, so do not assume data is normal merely because this factor was applied.

### 4.4. Sample variance and standard deviation

Let the sample mean be \(\bar x\). Sample variance:

\[
s^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2
\]

Sample standard deviation:

\[
s=\sqrt{s^2}
\]

Denominator n−1 is commonly used to estimate population variance from independent samples. If the data is the entire population to describe, denominator n can be used; reports must state the convention.

Standard deviation uses all observations and emphasizes large deviations because deviations are squared. It is useful when the distribution is not heavily skewed and questions concern fluctuation around the mean, yet it can be dominated by one very slow run.

### 4.5. Coefficient of variation

The coefficient of variation is:

\[
CV=\frac{s}{\bar{x}}
\]

CV is dimensionless, helping compare relative dispersion across quantities with different scales. For instance, a 2 ms standard deviation means different things if the mean is 5 ms versus 500 ms.

CV is unsuitable when the mean is 0 or very close to 0. For positive times with strongly skewed distributions, CV can also be distorted by a long tail; examine alongside median, IQR, or MAD.

### 4.6. Choosing the right measure

| Measure | Focuses on | Sensitive to outliers? | When useful |
|---|---|---|---|
| Range | Two extremes | Very high | Checking overall span |
| IQR | Middle 50% of data | Lower | Robust dispersion description |
| MAD | Deviations around median | Low | Skewed data or spikes present |
| Standard deviation | Deviations around mean | High | Relatively stable distributions |
| CV | Relative standard deviation | High if mean is pulled | Comparing proportional variance |

No single measure fits every distribution. For timing benchmarks, median + IQR or median + MAD is an often useful robust summary; P95/P99 add perspective on the tail.

## 5. Identifying anomalous runs

An anomalous run is an observation differing noticeably from the rest or from the expected model. In statistics, it is often called an outlier. In benchmarks, distinguish at least three situations:

1. **Measurement error:** clock misread, logs misaligned, inconsistent units, or process crashed.
2. **Environmental noise:** background process, context switch, page fault, GC, or sudden device load spike.
3. **Valid yet rare behavior:** cache miss, slow I/O, hard data branch, or large request that real systems can still encounter.

All three can produce values far from the center, yet handling differs. Measurement errors require fixing the procedure; environmental noise should be logged and possibly re-run; valid rare behavior typically must be retained in tail-latency evaluation.

### 5.1. The 1.5×IQR rule

A common exploratory rule defines fences:

\[
L=Q_1-1.5IQR
\]

\[
U=Q_3+1.5IQR
\]

Observations smaller than L or larger than U are flagged for investigation. For non-negative running times, the lower fence can be negative; in that case no positive observations are flagged on the low side.

This rule is not a universal probabilistic test. It is a descriptive heuristic based on sample distribution. With small samples or naturally heavy-tailed distributions, many valid observations can exceed the fences.

### 5.2. Modified z-score based on MAD

If MAD > 0, one can compute:

\[
M_i=0.6745\frac{x_i-\widetilde{x}}{MAD}
\]

where \(\widetilde{x}\) is the median. A commonly used exploratory threshold is:

\[
|M_i|>3.5
\]

Values exceeding the threshold are flagged for inspection. This is not an automatic exclusion rule. If MAD = 0, the formula is undefined; that can occur when many runs tie due to clock resolution or rounded timings. In that case use another method or revisit measurement resolution.

### 5.3. Why not delete outliers immediately?

Suppose 99 runs finish in 10 ms and one run takes 200 ms. If 200 ms came from a GC pause, real users may also hit GC; removing it from all reports hides tail latency.

If that run happened because someone else consumed CPU during the benchmark, it may not represent the target environment. Yet evidence such as CPU load logs or system events is needed, and handling rules must be defined beforehand.

Reasonable procedure:
- Retain raw data.
- Flag using published rules.
- Investigate metadata and logs.
- Classify the cause.
- Exclude only when measurement error or protocol violation is proven.
- Report excluded observation count and reasons.
- Keep separate results with and without excluded observations if they affect conclusions.

### 5.4. Outliers can appear on both sides

An overly slow run may stem from noise or hard workloads. An unusually fast run also needs investigation:
- Was the result served from cache instead of recomputed?
- Did the benchmark inadvertently skip work?
- Did the compiler eliminate code because the result went unused?
- Was data preloaded or state already warmed up?
- Was the clock or timer used incorrectly?

Not only large values are suspicious.

## 6. Common causes of spikes in benchmarks

### 6.1. Operating system scheduling

A process may be paused to run other tasks. Context switches, interrupts, and CPU contention make some measurements longer.

Noise can be reduced by using a lightly loaded machine, recording background load, and running multiple repetitions. Pinning a process to a CPU sometimes helps control variance yet can alter scheduler behavior; record configuration if used.

### 6.2. CPU frequency and state changes

CPUs can raise or lower frequency according to temperature, power, and load. Turbo boost speeds up some runs; thermal throttling can slow down later runs.

Monitor temperature, frequency, and power state when benchmarks are sensitive to hardware fluctuations. Running continuously for too long can heat the system and create an upward timing trend.

### 6.3. Cache and memory

First data access can incur cache misses, TLB misses, or page faults. Subsequent runs can be faster because data sits in cache.

Decide whether the goal is:
- **Cold run:** measuring cost when data is not yet in cache.
- **Warm run:** measuring performance after the system has warmed up.
- **Mixed workload:** modeling cold/warm ratios per real operation.

Do not mix these modes and report only one median.

### 6.4. Garbage collection and allocation

Runtimes with GC can pause or slow a process when reclaiming memory. An allocation-heavy benchmark may have some runs containing GC pauses.

If production workloads allocate similarly, GC is part of performance to measure. If the goal is measuring only computational kernel time, separate allocation and GC time while clearly stating measurement scope.

### 6.5. JIT and warm-up

Just-in-time compiling runtimes can optimize code after several invocations. Initial runs may include:
- Loading classes or modules.
- JIT compilation.
- Building internal caches.
- Initializing connection pools.
- Loading data or indexes.

Warm-up is not always an "outlier". If users frequently launch the program cold, startup cost is important. If a service runs long-term, measure startup latency and steady-state latency separately.

### 6.6. I/O and networking

Filesystem, SSD, network, and dependent service latencies can fluctuate. Reading data from OS cache differs from reading physically from the device.

For distributed algorithms, request time can depend on network load, retransmissions, and queues. Record per-phase latencies or system info when explaining spikes.

### 6.7. Heterogeneous input data

Not all inputs of the same size incur identical costs. One dataset may trigger more hash collisions; one graph has a different degree distribution; one query may traverse deeper in a tree.

If runs use different inputs, variance can arise from the algorithm processing data rather than measurement noise. Keep input fixed when measuring noise of a single workload, then vary workloads in a separate experiment.

## 7. Warm-up, steady state, and independent runs

### 7.1. Separating the startup phase

If the system requires warm-up, a procedure may include:
1. Launching the process or service.
2. Running a number of warm-up rounds not included in steady-state samples.
3. Waiting for the system to stabilize per defined criteria.
4. Collecting primary measurements.
5. Recording startup time separately if that metric is of interest.

Warm-up round count should not be chosen arbitrarily. Plot time by run order to see when results stabilize, while avoiding dropping slow runs merely because they look unfavorable.

### 7.2. New process vs. same process

Running each sample in a new process observes startup and cold state, yet adds process-creation overhead. Running many samples in the same process lowers overhead, yet samples can depend on one another via cache, GC, JIT, and allocator.

Choose the method fitting the goal and clearly state the observation unit.

### 7.3. Independence and autocorrelation

Consecutive runs are not necessarily independent. For example:
- CPU heats up gradually over time.
- Caches still retain data from the previous run.
- GC occurs periodically.
- Background load rises or falls over time.
- Services accumulate queues.

If autocorrelation exists, treating every repetition as an independent sample can make confidence intervals too narrow. Split data into time blocks, run multiple independent sessions, or use analysis suited to dependent sequences.

### 7.4. Randomizing execution order

When comparing versions A and B, do not always run all of A first and all of B second if the system tends to warm up or background load shifts.

One can:
- Interleave A and B.
- Randomize order within each pair.
- Use the same datasets for both versions.
- Record timestamps and environment state.

Paired benchmark designs help reduce the effect of shared variance when two measurements in a pair experience similar conditions.

### 7.5. Do not use repeated loops to fake sample size

If a process runs the same operation one million times in a loop and measures only total time, that can be a high-precision observation of average loop throughput. It does not produce one million independent samples for estimating P99 latency.

To measure request latency quantiles, collect per-request timings or use a properly designed sampling method. Avoid measurement instrumentation overhead altering the workload itself; sampling can be used, provided sampling rate and limitations are disclosed.

## 8. Confidence intervals and uncertainty

A sample statistic like median or P95 is only an estimate from observed data. If the experiment is repeated with another sample, results can change.

A confidence interval expresses estimation uncertainty under a specific statistical method and assumptions. For instance, a 95% confidence interval for the median does not mean 95% of runs fall within that interval. It describes uncertainty of the median estimate.

### 8.1. Bootstrap for the median

Bootstrap is a resampling method from observed data:
1. Start with n original observations.
2. Randomly draw n observations with replacement to form a bootstrap sample.
3. Compute the median of that sample.
4. Repeat many times to build the distribution of bootstrap medians.
5. Take appropriate quantiles of the bootstrap distribution as the confidence interval.

For example, at the 95% level, a simple percentile method takes P2.5 and P97.5 of the bootstrap medians.

Bootstrap cannot fix biased data or flawed experimental designs. If observations are time-dependent, independent per-observation resampling may be invalid; consider block bootstrap or collecting independent sessions.

### 8.2. Confidence intervals for tail quantiles

Estimating P95 or P99 usually requires more samples than the median. Quantiles can be bootstrapped, yet with small samples the tail holds too few points, making intervals wide or unstable.

A good report should include:
- Estimated quantile value.
- Sample size.
- Confidence interval or commentary on uncertainty.
- Quantile computation method.
- Measurement conditions and collection duration.

### 8.3. Median across multiple sessions

If a benchmark runs in multiple independent sessions, compute the median within each session and compare across sessions. This prevents one long session with too many iterations from drowning out others.

State clearly whether statistics are computed over:
- All observations pooled together.
- Per-session medians and then the median across sessions.
- Per-session means and then aggregated.

These aggregation methods answer different questions and can yield different values.

### 8.4. When is data insufficient?

If P99 shifts sharply when adding a few runs, or confidence intervals are very wide, conclusions should state there is insufficient data for stable estimation. Do not pick one value and present it as a firm bound.

## 9. Comparing two versions using paired data

Suppose we want to compare versions A and B. Running A on input i gives time a_i, and running B on the same input gives time b_i.

One can compute the speed ratio for each pair:

\[
r_i=\frac{a_i}{b_i}
\]

If r_i > 1, B is faster than A on that pair; if r_i < 1, B is slower than A.

The set of ratios r_i shows variability across inputs or run pairs. One can report the median of r_i and quantiles of the ratio.

### 9.1. Why is pairing useful?

If input i is harder than input j, both A and B may run slower on i. Comparing A_i against B_i on the same input removes variability caused by input difficulty.

For valid pairing:
- Both versions use the same data and configuration.
- A/B order is alternated or randomized.
- Measurements in a pair happen close enough together for similar system conditions.
- Never let one version always run warm-cache while the other runs cold.

### 9.2. Median of ratios vs. ratio of medians

The following two quantities are not necessarily equal:

\[
\operatorname{Median}\left(\frac{a_i}{b_i}\right)
\]

and:

\[
\frac{\operatorname{Median}(a_i)}
{\operatorname{Median}(b_i)}
\]

When data is paired by design, the median of paired ratios usually directly answers "how much faster is B than A on a corresponding pair?". The ratio of two medians describes two separate centers without preserving pairing information.

Reports must clearly state which quantity is used.

### 9.3. Percentage speedup

If A's median time is 100 ms and B's is 80 ms, time reduction is:

\[
\frac{100-80}{100}\cdot 100\%=20\%
\]

The A/B speedup ratio is 100/80 = 1.25, meaning B has 25% higher theoretical throughput given equivalent work and conditions. "20% latency reduction" and "1.25× speedup" are two different expressions; do not confuse percentage reduction with percentage throughput gain.

### 9.4. Conclusions must account for uncertainty

If the confidence interval of improvement includes no improvement, data does not provide clear evidence that one version is faster. This does not automatically prove the two versions are equal; more samples or appropriate tests may be needed.

Do not rely merely on two medians differing by a few percent to claim a meaningful improvement.

## 10. Example analysis of a benchmark dataset

Suppose nine runs of an algorithm have times:

\[
9.8;\ 10.0;\ 10.1;\ 10.2;\ 10.3;\ 10.4;\ 10.5;\ 10.7;\ 18.0\text{ ms}
\]

The data is already sorted ascending.

### 10.1. Median and mean

With n = 9, the median is the 5th value:

\[
Median=10.3\text{ ms}
\]

Sum of observations equals 100 ms, so:

\[
\bar x=\frac{100}{9}\approx 11.11\text{ ms}
\]

The mean is higher than the median due to the 18 ms run.

### 10.2. Q1, Q3, and IQR

In this example, using the convention of medians of the lower half and upper half excluding the overall median:
- Lower half: 9.8; 10.0; 10.1; 10.2.
- Upper half: 10.4; 10.5; 10.7; 18.0.

Since each half has four values:

\[
Q_1=\frac{10.0+10.1}{2}=10.05
\]

\[
Q_3=\frac{10.5+10.7}{2}=10.6
\]

\[
IQR=10.6-10.05=0.55\text{ ms}
\]

This is one specific quantile convention. Software using other interpolation methods may give slightly different Q1 and Q3.

### 10.3. Flagging via IQR fences

Upper fence:

\[
U=10.6+1.5\cdot 0.55=11.425\text{ ms}
\]

Lower fence:

\[
L=10.05-1.5\cdot 0.55=9.225\text{ ms}
\]

The 18 ms observation exceeds U and is flagged. That does not prove it is a measurement error; check logs, GC, CPU load, or I/O at that time.

### 10.4. MAD

Absolute deviations from the 10.3 ms median are:

\[
0.5;\ 0.3;\ 0.2;\ 0.1;\ 0;\ 0.1;\ 0.2;\ 0.4;\ 7.7
\]

Sorting the deviations:

\[
0;\ 0.1;\ 0.1;\ 0.2;\ 0.2;\ 0.3;\ 0.4;\ 0.5;\ 7.7
\]

Median of deviations is:

\[
MAD=0.2\text{ ms}
\]

Modified z-score of the 18 ms observation:

\[
M=0.6745\frac{18-10.3}{0.2}\approx 25.95
\]

This value far exceeds the exploratory threshold of 3.5. We have reason to investigate the run, yet still should not delete it automatically.

### 10.5. P90 with a small sample

By nearest-rank:

\[
k=\lceil 0.9\cdot 9\rceil=9
\]

P90 is 18 ms. With only nine observations, a single run determines all of P90. This illustrates why tail quantiles need sufficiently large sample sizes.

### 10.6. Sample report

A careful report might read:

"Nine runs yielded a median of 10.3 ms, mean of 11.11 ms, IQR of 0.55 ms, and MAD of 0.2 ms. One run of 18 ms exceeded the 1.5×IQR fence and had a modified z-score of about 25.95. That run is retained in the raw dataset and flagged for investigation; nearest-rank P90 equals 18 ms yet is unstable due to small sample size."

This phrasing states typical level, dispersion, anomalous observations, and data limitations.

## 11. Workflow for collecting and reporting benchmark statistics

An applicable workflow:

1. **Choose observation unit:** request, process run, batch, or benchmark session.
2. **Define workload:** size, input distribution, and system state.
3. **Choose measurement mode:** cold start, warm-up, steady state, or mixed.
4. **Collect sufficient samples:** run count suited to median or tail quantiles to report.
5. **Record metadata:** version, hardware, runtime, system load, and timestamp.
6. **Keep raw data:** do not store only means or medians.
7. **Sort and compute center:** median, and mean if helpful.
8. **Compute quantiles:** P50, P90, P95, or P99 per stated method.
9. **Compute dispersion:** IQR, MAD, standard deviation, or CV per the question.
10. **Flag anomalous observations:** use IQR fences or modified z-score as an investigative tool.
11. **Investigate causes:** inspect logs, GC, CPU, cache, I/O, and input data.
12. **Decide handling with justification:** keep, group, re-run, or exclude per published rules.
13. **Estimate uncertainty:** confidence intervals or bootstrap when appropriate.
14. **Compare fairly:** use matched data pairs and controlled execution order.
15. **Report limitations:** sample size, quantile convention, environment, and remaining noise sources.

### 11.1. Sample results table

| Metric | Version A | Version B |
|---|---:|---:|
| Run count n | ... | ... |
| Median (ms) | ... | ... |
| P90 (ms) | ... | ... |
| P95 (ms) | ... | ... |
| P99 (ms) | ... | ... |
| IQR (ms) | ... | ... |
| MAD (ms) | ... | ... |
| Mean (ms) | ... | ... |
| Standard deviation (ms) | ... | ... |
| Flagged runs | ... | ... |
| Excluded runs and reason | ... | ... |

If two versions are measured paired, also include the distribution of ratios a_i/b_i, confidence interval of improvement, and order-randomization method.

### 11.2. Useful charts

- **Histogram:** shows distribution shape, skewness, and multimodality.
- **Box plot:** displays median, Q1, Q3, IQR, and points beyond fences.
- **Violin plot or density plot:** depicts distribution shape when enough data exists.
- **Empirical CDF:** shows the proportion of observations not exceeding a time threshold.
- **Run-order plot:** plots time by run order to spot warm-up, drift, or GC cycles.
- **Scatter plot by input size:** shows how time and variance change with n.

Charts should accompany numbers and sample counts. Box plots do not show the full distribution; histograms with poor binning can hide clusters or tails.

## 12. Common mistakes

**Reporting only the mean.** A few slow runs can pull the mean upward; the mean does not show distribution shape.

**Reporting only the median.** Median does not describe dispersion or slow tails. Supplement with IQR, MAD, or quantiles.

**Calling P95 a maximum bound.** P95 gives a threshold for most observations; roughly 5% still exceed it by definition.

**Reporting P99 with too few samples.** One or a few points can dictate the entire tail estimate.

**Failing to state quantile calculation method.** Nearest-rank and interpolation can yield different values on the same data.

**Deleting all outliers.** A slow run may be valid behavior real users encounter. Investigate before excluding.

**Treating only large values as anomalous.** An unusually fast run can also stem from skipped work or cached data.

**Mixing cold runs and warm runs.** The two modes have different goals; separate them or specify their proportions.

**Treating loops in one process as independent samples.** Cache, JIT, and GC can introduce dependence across observations.

**Running A first, B second in all trials.** Thermal drift or system load can be mistaken for an improvement in B.

**Comparing the ratio of two medians as if it were the median of ratios.** The two aggregations are not equivalent with paired data.

**Not saving raw data.** Keeping only a summary number makes investigating outliers and recomputing quantiles impossible.

**Confusing a confidence interval with an interval containing 95% of runs.** A median's confidence interval describes uncertainty of the median estimate, not the distribution of individual observations.

**Ignoring autocorrelation.** Independent bootstrap on dependent samples can underestimate uncertainty.

**Drawing conclusions beyond the data.** Benchmarks on one machine and one workload do not prove an algorithm is faster on all systems or all inputs.

## 13. Self-check exercises

**Exercise 1.** Given the time sequence 8, 9, 10, 12, 40 ms, compute the mean and median.

**Exercise 2.** Why is the median usually less affected by one extremely slow run than the mean?

**Exercise 3.** By nearest-rank, at which sorted position does P90 of 20 observations lie?

**Exercise 4.** For what reason can P99 of 100 observations be unstable?

**Exercise 5.** Define IQR and state which portion of the data it describes.

**Exercise 6.** Define MAD.

**Exercise 7.** Write the formulas for sample variance and sample standard deviation.

**Exercise 8.** What is the 1.5×IQR rule used for? Does it automatically prove an observation is a measurement error?

**Exercise 9.** When MAD = 0, why can the modified z-score not be used directly?

**Exercise 10.** State three hardware or runtime causes that can produce an unusually slow run.

**Exercise 11.** Why separate startup latency and steady-state latency?

**Exercise 12.** When comparing two versions on the same inputs, which ratio preserves pairing information?

**Exercise 13.** Why should you not add P95 of two phases to deduce end-to-end P95?

**Exercise 14.** What principle does bootstrap median follow, and what role does the independence assumption play?

**Exercise 15.** At minimum, what statistics and metadata should a benchmark report record?

### Suggested answers

1. Mean (8+9+10+12+40)/5 = 15.8 ms; median is 10 ms.
2. Median depends on ordering and middle position, so one extreme value does not pull up the middle position the way it pulls the mean.
3. k = ceil(0.9×20) = 18, the 18th position.
4. The 1% tail has only about one expected observation; changing one point can swing the estimate wildly.
5. IQR = Q3 − Q1, describing the width of the middle 50% of data.
6. MAD = Median(|x_i − Median(x)|).
7. s² = sum((x_i − x̄)²)/(n−1), s = sqrt(s²).
8. Flags observations outside Q1−1.5IQR and Q3+1.5IQR; it is an investigative heuristic, not proof of measurement error.
9. The formula divides by MAD so it is undefined when MAD equals 0; another method is needed or data resolution should be checked.
10. Context switches, cache/TLB misses, page faults, GC pauses, CPU throttling, slow I/O, or slow networking.
11. Startup may include module loading, JIT, and initialization; steady-state measures operation after warm-up. The two metrics serve different goals.
12. r_i = a_i/b_i on the same input or measurement pair.
13. Phases may correlate and tails do not occur on the same observations; direct end-to-end measurement is needed.
14. Resample with replacement, compute median of each sample, then take quantiles of the median distribution to form a confidence interval. Dependence across observations requires block bootstrap or independent sessions.
15. n, median, selected percentiles, IQR/MAD, percentile calculation method, input data, versions, hardware, runtime, warm/cold state, and outlier handling rules.

## Conclusion

The median describes typical performance more robustly than the mean when benchmarks contain a few extreme runs. Quantiles like P90, P95, and P99 reveal tail behavior; IQR and MAD describe robust dispersion; standard deviation and CV add perspectives around the mean. Each statistic answers a different question and must accompany sample size and computation conventions.

An anomalous run is a signal to investigate, not a reason to automatically delete data. Distinguish measurement errors, environmental noise, and valid rare behavior; retain raw data and disclose all exclusion rules. When comparing algorithms, use paired designs, control execution order, account for autocorrelation, and report uncertainty. Empirical conclusions are valid only within the scope of measured workloads, devices, and protocols; combine them with theoretical analysis to explain both trends and anomalous cases.
