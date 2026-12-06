# Time-vs-n plots and normalizations by n, n log n, and n^2

## Learning objectives

After this lesson, you can:

- Collect and plot running time \(T(n)\) against input size \(n\).
- Distinguish raw time plots from normalized plots.
- Use ratios \(T(n)/n\), \(T(n)/(n\log n)\), and \(T(n)/n^2\) to test growth hypotheses.
- Interpret near-horizontal, rising, or falling curves in normalized plots.
- Compare time growth ratios when input size doubles.
- Use log-log plots to estimate exponents of power-law models.
- Recognize effects of constants, lower-order terms, startup costs, cache, and I/O.
- Design repeated measurements under identical conditions and report dispersion.
- Avoid concluding complexity solely from a few data points or a nice-looking plot.
- Combine empirical plots with mathematical analysis to evaluate algorithms.

## 1. Why plot time against input size?

A timing figure at a single size describes only one specific situation. It does not tell how the algorithm will behave as data grows larger.

Suppose an algorithm runs in 2 ms with 1,000 elements. This result does not indicate whether, upon scaling to 10,000 or 1,000,000 elements, time will grow nearly linearly, close to \(n\log n\), or close to quadratic.

To study trends, we measure multiple sizes:

\[
(n_1,T(n_1)),(n_2,T(n_2)),\ldots,(n_m,T(n_m)).
\]

Where:

- \(n_i\) is the input size at the \(i\)-th measurement.
- \(T(n_i)\) is the corresponding running time.
- \(m\) is the number of measured size configurations.

Time-vs-\(n\) plots help answer:

- How fast does time grow as data increases?
- Are there regime transitions due to cache, RAM, or I/O?
- Do two algorithms swap performance order across sizes?
- Does large data expose costs hidden by small data?

Plots are exploratory and hypothesis-testing tools. They do not replace complexity proofs for all inputs.

## 2. Defining \(T(n)\) and \(n\)

The notation \(T(n)\) commonly denotes running time as a function of input size. Yet before plotting, \(n\) must be clearly defined.

Examples:

- For sorting: \(n\) is the number of elements.
- For graphs: two variables \(V\) and \(E\) may be needed, not just one \(n\).
- For strings: \(n\) may be character count or byte count.
- For hash tables: \(n\) is key count, while load factor also matters.
- For Knapsack: \(n\) is item count, while integer magnitude can affect bit cost.

If a graph algorithm takes \(O(V+E)\) time, plotting time solely against \(V\) without recording \(E\) can mislead. Two graphs with identical vertex counts yet different edge counts can yield very different times.

In this lesson, \(n\) is the primary size of a defined workload. If auxiliary parameters remain, hold them fixed or group separately when comparing.

## 3. Measuring time consistently

For plots to reflect the algorithm, define the timed region.

A basic workflow:

1. Create or load inputs before the timed region if the goal is solely measuring the algorithm.
2. Use the same logical data for comparisons.
3. Initialize required state under identical rules.
4. Start the clock immediately before the measured work.
5. Run the algorithm.
6. Stop the clock immediately after the work.
7. Verify outputs outside the timed region if verification is not part of the workload.
8. Repeat to observe variance.

If the real application must read files, decode, parse, and write results, full pipeline time can also be measured. Yet separate algorithm time from I/O time if studying computational complexity specifically.

Use the same time unit across the entire table and plot. One can use ns, µs, ms, or s, without mixing units without conversion.

## 4. Raw time plot \(T(n)\)

A basic plot places:

- Horizontal axis: input size \(n\).
- Vertical axis: running time \(T(n)\).

Each point corresponds to one size configuration. Points can be connected to aid visual trend reading, yet connecting lines are only visual guides; the algorithm does not necessarily vary continuously between two measured sizes.

For example, if doubling \(n\) roughly doubles time, the algorithm may exhibit a linear trend in the measured region. If time nearly quadruples, a substantial quadratic component may be present.

Raw plots are useful for answering operational questions: how long does an input of this size take? However, comparing trends is difficult when algorithms have different constants or times span vastly different scales.

## 5. Why normalize?

Suppose two algorithms have approximate models:

\[
T_A(n)=100n
\]

and:

\[
T_B(n)=5n\log_2 n.
\]

At small sizes, algorithm B can be faster due to its small coefficient 5. When \(n\) grows large enough, the \(n\log n\) term can grow faster than \(n\), and performance order can reverse.

Raw plots show absolute times, while normalization helps test a specific growth model.

The idea is dividing measured time by the growth function being tested:

\[
\boxed{
R_g(n)=\frac{T(n)}{g(n)}.
}
\]

If the approximate model is:

\[
T(n)\approx c\,g(n),
\]

then:

\[
R_g(n)\approx c.
\]

Then, plotting \(T(n)/g(n)\) against \(n\) tends to stay nearly horizontal in the region where the model fits.

Normalization does not remove all confounding factors. It merely clarifies how time changes relative to a reference function.

## 6. Normalizing by \(n\)

Consider:

\[
\boxed{
R_1(n)=\frac{T(n)}n.
}
\]

This is measured time per element under a simple average model.

If:

\[
T(n)=an+b,
\]

then:

\[
\frac{T(n)}n=a+\frac bn.
\]

As \(n\) increases, the term \(b/n\) decays toward 0 and the ratio approaches \(a\). The \(T(n)/n\) curve can therefore approach a plateau.

Interpretation:

- Near horizontal: compatible with linear growth in the measured region.
- Steadily rising: may contain terms growing faster than \(n\), such as \(n\log n\) or \(n^2\).
- Falling: may be a sublinear component, or fixed startup cost being amortized over more elements.

Do not conclude \(O(n)\) just because a few \(T(n)/n\) points are close. Inspect a sufficiently wide size range and system factors.

## 7. Normalizing by \(n\log n\)

Consider:

\[
\boxed{
R_{n\log n}(n)=\frac{T(n)}{n\log n}.
}
\]

The logarithm base does not change the asymptotic class because:

\[
\log_b n=\frac{\log_a n}{\log_a b}.
\]

However, the base changes the constant of the normalized ratio. When plotting and comparing, use a consistent base, such as \(\log_2 n\).

If:

\[
T(n)=a n\log_2 n+b n+c,
\]

then:

\[
\frac{T(n)}{n\log_2 n}
=
a+\frac{b}{\log_2 n}
+\frac{c}{n\log_2 n}.
\]

As \(n\) increases, the latter two terms decrease and the ratio approaches \(a\).

Interpretation:

- Near horizontal: compatible with \(n\log n\).
- Falling toward 0: time may grow slower than \(n\log n\), e.g., linearly.
- Rising: time may contain a term growing faster than \(n\log n\), e.g., quadratic.

At \(n=1\), \(\log n=0\) for any base, so the ratio is undefined. Empirical \(n\log n\) normalizations usually start from \(n\geq2\), or use a separately defined reference function for tiny sizes.

## 8. Normalizing by \(n^2\)

Consider:

\[
\boxed{
R_2(n)=\frac{T(n)}{n^2}.
}
\]

If:

\[
T(n)=an^2+bn+c,
\]

then:

\[
\frac{T(n)}{n^2}
=
a+\frac bn+\frac{c}{n^2}.
\]

As \(n\) increases, the two lower-order terms decay toward 0 and the ratio approaches \(a\).

Interpretation:

- Near horizontal: compatible with quadratic growth.
- Falling toward 0: time may grow slower than \(n^2\).
- Rising: may contain a super-quadratic component, or the system has transitioned to another regime.

A falling \(T(n)/n^2\) ratio alone cannot distinguish linear from \(n\log n\). To distinguish them, check the other normalized ratios and doubling growth rates.

## 9. Interpretation table for the three normalizations

The table below assumes time has roughly the form \(c g(n)\), with \(c>0\), ignoring measurement noise:

| Time model | \(T(n)/n\) | \(T(n)/(n\log n)\) | \(T(n)/n^2\) |
|---|---|---|---|
| \(T(n)\sim an\) | Approaches \(a\) | Decays to 0 | Decays to 0 |
| \(T(n)\sim an\log n\) | Grows like \(\log n\) | Approaches \(a\) | Decays to 0 |
| \(T(n)\sim an^2\) | Grows like \(n\) | Grows like \(n/\log n\) | Approaches \(a\) |

This table suggests a procedure:

1. Plot all three ratios over the same size sequence.
2. Identify which ratio stabilizes better as \(n\) increases.
3. Verify whether the remaining ratios trend consistently with the predicted model.
4. Check the raw plot to ensure results remain meaningful in actual time.

Do not simply pick the flattest curve over a very short segment. Noise, constants, and insufficiently large size ranges can make multiple models look alike.

## 10. Numerical example: time close to \(n\log n\)

Suppose time is modeled by:

\[
T(n)=2n\log_2 n+15n+1000
\]

with time in microseconds. This is synthetic illustrative data for normalization, not measurements from a specific machine.

| \(n\) | \(\log_2 n\) | \(T(n)\) (µs) | \(T(n)/n\) | \(T(n)/(n\log_2 n)\) | \(T(n)/n^2\) |
|---:|---:|---:|---:|---:|---:|
| 1,024 | 10 | 36,840 | 35.977 | 3.598 | 0.03513 |
| 2,048 | 11 | 76,776 | 37.488 | 3.408 | 0.01830 |
| 4,096 | 12 | 160,744 | 39.244 | 3.270 | 0.009581 |
| 8,192 | 13 | 336,872 | 41.122 | 3.163 | 0.005020 |
| 16,384 | 14 | 705,512 | 43.061 | 3.076 | 0.002628 |

Observations:

- \(T(n)/n\) rises slowly.
- \(T(n)/(n\log_2 n)\) gradually decreases toward 2.
- \(T(n)/n^2\) drops sharply.

The model was built from leading term \(2n\log_2 n\) plus linear and constant terms. As \(n\) increases, the relative impact of \(15n+1000\) shrinks compared to \(n\log n\), so the \(n\log n\)-normalized ratio approaches 2.

This example shows a plateau may not appear clearly at moderate sizes. The ratio is decreasing yet trending toward a constant.

## 11. How to read normalized plots

When drawing normalized plots, the horizontal axis remains \(n\), while the vertical axis is the divided ratio.

Label axes clearly:

- \(T(n)/n\), units µs/element.
- \(T(n)/(n\log_2 n)\), units µs/(element · \(\log_2 n\)).
- \(T(n)/n^2\), units µs/element².

Do not call all ratios "average time" without explaining the denominator. They are normalized metrics for testing a growth hypothesis.

If plotting all three curves on one vertical axis, scale differences may obscure some curves. Use three separate charts or faceted panels sharing the horizontal axis. If using a logarithmic vertical axis, state so clearly so readers do not misread slopes.

## 12. Doubling growth ratios

Another check is comparing:

\[
\boxed{
Q(n)=\frac{T(2n)}{T(n)}.
}
\]

For ideal models:

### Linear

If \(T(n)=cn\):

\[
Q(n)=\frac{2cn}{cn}=2.
\]

### \(n\log n\)

If \(T(n)=cn\log_2 n\):

\[
Q(n)
=
\frac{2n\log_2(2n)}{n\log_2 n}
=
2\left(1+\frac1{\log_2 n}\right).
\]

The ratio exceeds 2 yet approaches 2 as \(n\) increases.

### Quadratic

If \(T(n)=cn^2\):

\[
Q(n)=\frac{c(2n)^2}{cn^2}=4.
\]

Doubling ratios help compare trends without knowing constant \(c\). Yet with empirical data, use closely matched size pairs and consistent measurement conditions.

If \(T(n)\) contains large startup costs, \(Q(n)\) at small sizes can lie below the asymptotic ratio.

## 13. Estimating exponents via log-log plots

For a power-law model:

\[
T(n)\approx cn^\alpha,
\]

taking logarithms on both sides:

\[
\log T(n)\approx\log c+\alpha\log n.
\]

On a log-log plot, the horizontal axis is \(\log n\) and the vertical axis is \(\log T(n)\). If the power-law model fits, points lie near a line with slope \(\alpha\).

A two-point estimate:

\[
\boxed{
\hat\alpha=
\frac{\log T(n_2)-\log T(n_1)}
{\log n_2-\log n_1}.
}
\]

If choosing \(n_2=2n_1\):

\[
\hat\alpha=\log_2\left(\frac{T(2n)}{T(n)}\right).
\]

Approximate interpretation:

- \(\hat\alpha\approx 1\): compatible with a linear model.
- \(\hat\alpha\approx 2\): compatible with a quadratic model.
- \(\hat\alpha\) between 1 and 2: may be another model, a mixture of terms, or a transition region.

With \(n\log n\), the effective exponent approaches 1 yet exceeds 1 at finite sizes. Hence, one cannot rely solely on a log-log slope to cleanly distinguish \(n\) from \(n\log n\).

## 14. \(n\log n\) is not a fixed power

The function \(n\log n\) grows faster than \(n\), yet slower than \(n^{1+\delta}\) for every constant \(\delta>0\) once \(n\) is large enough.

Over a narrow size range, \(n\log n\) can look very similar to \(n^{1.1}\), \(n^{1.2}\), or another power function.

This is why you should combine:

- Log-log plots to observe effective slope.
- The \(T(n)/n\) ratio.
- The \(T(n)/(n\log n)\) ratio.
- The \(T(n)/n^2\) ratio.
- Algorithm analysis to identify dominant operations.

Plots provide only empirical evidence within the measured range. Mathematical analysis explains why the algorithm has that growth form.

## 15. Constants and lower-order terms

A realistic timing model often has multiple terms:

\[
T(n)=an^2+bn\log n+cn+d.
\]

If \(a>0\), the \(an^2\) term eventually dominates for large enough \(n\). Yet at moderate sizes, \(bn\log n\), \(cn\), and \(d\) can be significant.

Normalizing by \(n^2\):

\[
\frac{T(n)}{n^2}
=
a+b\frac{\log n}{n}+\frac cn+\frac d{n^2}.
\]

Terms after \(a\) diminish as \(n\) grows, so the ratio may gradually approach \(a\).

If measuring only in a region where \(d\) or \(cn\) dominates, one can misidentify the leading term.

Hence, span a wide enough size range to observe the transition from fixed costs to data-dependent costs, and then to the asymptotic term.

## 16. Why does a flat curve not prove complexity?

If \(T(n)/n\) is nearly flat across measured points, that is compatible with linear growth in that region. It does not prove the algorithm is \(O(n)\) for all sizes and all inputs.

There are many reasons:

- The range of \(n\) is too narrow.
- Higher-order costs have not yet dominated.
- CPU caches hide access counts.
- Selected inputs were too favorable.
- Operation count does not depend solely on a single parameter \(n\).
- Measurement noise flattens or bends the curve.
- The algorithm has multiple execution regimes.

An algorithm may run linearly up to a threshold and then shift to another behavior when data exceeds memory.

Complexity conclusions must rest on algorithmic models and proofs, while plots check whether the model aligns with observed behavior.

## 17. Comparing multiple algorithms on the same plot

When comparing two algorithms, use:

- Same logical input.
- Same sizes.
- Same machine and runtime conditions.
- Same warm-up and repetition rules.
- Same timed region.
- Same output verification method.

Both \(T_A(n)\) and \(T_B(n)\) curves can be plotted on the same axes. If times span multiple orders of magnitude, use a logarithmic vertical axis to see both.

Beyond raw time plots, one can plot the speed ratio:

\[
S(n)=\frac{T_A(n)}{T_B(n)}.
\]

If \(S(n)>1\), algorithm B is faster than A at that size. If the curve crosses 1, a size region exists where performance order swaps.

Do not conclude which algorithm is "better" from a single size. One algorithm may have lower constants yet faster growth; another may be slower on small inputs yet better on large inputs.

## 18. Normalization does not mean dividing arbitrarily

The denominator must come from the hypothesis being tested.

If suspecting linear time, inspect \(T(n)/n\).

If suspecting \(n\log n\), inspect \(T(n)/(n\log n)\).

If suspecting quadratic time, inspect \(T(n)/n^2\).

Dividing by an unrelated function can produce a rising or falling curve without helping explain the algorithm.

Also maintain the exact definition of \(n\). If the denominator uses edge count \(E\) while the horizontal axis uses vertex count \(V\), explain the relation between the two variables. For graphs, normalizing \(T(V,E)\) by \(V+E\) can be more appropriate than dividing only by \(V\) if the algorithm traverses both vertices and edges.

## 19. Units of normalized ratios

Suppose \(T(n)\) is measured in microseconds and \(n\) is element count:

- \(T(n)/n\) has units of microseconds per element.
- \(T(n)/(n\log_2 n)\) has units of microseconds per (element times log).
- \(T(n)/n^2\) has units of microseconds per element squared under the normalized model.

These ratios are not universal physical constants; they are empirical indicators depending on size definitions and time units.

When converting time from µs to ms, all time ratios scale by the same factor. Curve shapes stay unchanged, while plateau values shift.

When changing logarithm base, \(n\log n\)-normalized values shift by a constant factor. Hence, specify the base if comparing constants across experiments.

## 20. Mean, median, and dispersion bands

Each size \(n\) is typically measured multiple times:

\[
T_1(n),T_2(n),\ldots,T_r(n).
\]

One can use the mean:

\[
\bar T(n)=\frac1r\sum_{i=1}^{r}T_i(n)
\]

or the median to reduce the impact of a few anomalous runs.

Also report dispersion, such as:

- Standard deviation.
- Interquartile range.
- p10 and p90 quantiles.
- Confidence intervals if the statistical design fits.

When normalizing, normalize consistent statistics. For instance, if using median time, use that median to compute all three ratios.

Do not divide one algorithm's mean time by a denominator while using another algorithm's minimum time when comparing.

## 21. Measurement errors and anomalous points

A data point can deviate due to:

- Another process using CPU.
- CPU frequency or thermal changes.
- Cache not in an equivalent state.
- Memory allocator expanding the heap.
- OS performing background tasks.
- JIT or runtime compiling mid-measurement.
- Unusually slow I/O.
- Generated data failing to match the expected distribution.

Do not automatically delete anomalous points. First inspect logs and run conditions. If excluding a point, record exclusion criteria beforehand or explain the cause clearly.

An anomalous point may be noise, or it may signal a resource threshold or special input case.

## 22. Linear plots vs. logarithmic plots

Linear plots use uniform spacing on value axes. They make absolute times and differences at small regions easy to read.

Logarithmic plots use proportional spacing. They are useful when:

- Input sizes span multiple orders of magnitude.
- Times across algorithms differ vastly.
- Checking power-law models via log-log plots.

Three common choices exist:

1. Linear \(x\)-axis, linear \(y\)-axis: absolute time by size.
2. Logarithmic \(x\)-axis, linear \(y\)-axis: observing time shifts across size scales.
3. Both axes logarithmic: checking approximate \(T(n)=cn^\alpha\) models.

Do not take logarithms of 0 or negative values without a separately defined transform. When data has 0 time due to clock resolution, lengthen measurement duration or batch multiple runs rather than arbitrarily adding an unexplained constant.

## 23. Using normalized plots to detect transition points

An algorithm can change behavior at a certain size.

For example:

- While data fits in cache, \(T(n)/n\) stays nearly steady.
- Once data exceeds cache, the ratio climbs.
- Once data exceeds RAM, time can surge due to I/O.
- When a hash table must rehash, some sizes can show sharp cost spikes.

A normalized curve need not stay flat across the entire range. One may see:

- A plateau in the small region.
- A rise in the out-of-cache region.
- A new plateau once the system enters another steady regime.

When seeing a breakpoint, measure nearby sizes and log cache misses, page faults, I/O bytes, or allocation counts if tools allow.

Do not force all data into one model if execution mechanics changed.

## 24. Choosing normalizing functions for specific algorithms

Some examples:

| Algorithm or structure | Model to test | Suggested normalization |
|---|---|---|
| Single-pass array scan | \(n\) | \(T(n)/n\) |
| Merge sort | \(n\log n\) | \(T(n)/(n\log n)\) |
| Heap sort | \(n\log n\) | \(T(n)/(n\log n)\) |
| Two nested loops over all pairs | \(n^2\) | \(T(n)/n^2\) |
| Basic square matrix multiply | \(n^3\) | \(T(n)/n^3\) |
| BFS with \(V,E\) | \(V+E\) | \(T(V,E)/(V+E)\) |
| Bit-dependent algorithm | \(L\) or function of \(L\) | Normalize by suitable bit model |

The table suggests hypothesis checks, not guarantees that every implementation exhibits that exact shape at all sizes.

For example, Merge sort carries extra allocation and memory access costs; normalized ratios may not stabilize on small inputs.

## 25. Example comparing three hypothetical models

Suppose three algorithms have times:

\[
T_A(n)=4n,
\]

\[
T_B(n)=0.8n\log_2 n,
\]

\[
T_C(n)=0.0002n^2.
\]

Coefficients are chosen for illustration. At some small sizes, C can be faster due to its tiny coefficient. Yet as \(n\) grows, the \(n^2\) term grows faster.

Compute ratios:

\[
\frac{T_A(n)}n=4,
\qquad
\frac{T_B(n)}{n\log_2 n}=0.8,
\qquad
\frac{T_C(n)}{n^2}=0.0002.
\]

All three corresponding ratios stay constant in the ideal model. This is the target picture of a proper normalization once the leading term dominates.

In practice, we do not know coefficients and leading functions beforehand. We measure, plot ratios, and compare against algorithm analysis.

## 26. Estimation via regression

Timing models can be fitted to measured data.

For example:

\[
T(n)=a n+b
\]

or:

\[
T(n)=a n\log_2 n+b n+c.
\]

For a power-law model:

\[
T(n)=cn^\alpha,
\]

take logarithms to fit a line:

\[
\log T(n)=\log c+\alpha\log n.
\]

The slope estimates \(\alpha\).

Regression helps summarize data, yet results depend on the chosen model. If the model omits terms, fitting error can yield a misleading exponent.

You should:

- Choose models based on algorithm analysis.
- Use many sizes.
- Inspect residuals.
- Compare models on the same dataset.
- Report uncertainty intervals if available.
- Avoid extrapolating far beyond the measured size range without justification.

## 27. Checking model residuals

If the predicted model is \(\hat T(n)\), residuals are:

\[
e(n)=T_{\text{measured}}(n)-\hat T(n).
\]

Structured residuals can show the model does not yet fit.

For example:

- Residuals growing with \(n\): may be missing a growth term.
- Suddenly positive residuals at large sizes: may indicate cache or I/O transition points.
- Residuals oscillating randomly around 0: the model likely describes data better in the measured region.
- Periodic residuals: may relate to block allocations, page sizes, or memory cycles.

Do not report a high \(R^2\) alone and conclude the model is true. A model can fit well over a narrow interval yet extrapolate poorly.

## 28. When to normalize by other functions?

The three functions \(n\), \(n\log n\), and \(n^2\) help for many basic algorithms, yet do not cover every model.

One may need to test:

- \(n^3\) for some triple-loop algorithms.
- \(2^n\) for subset exhaustion.
- \(\log n\) for binary search or balanced tree operations.
- \(n+m\) for two-parameter graphs.
- \(nB\) for algorithms depending on bits or capacity.
- \(n^2/w\) for bit-parallel algorithms with word size \(w\).

Choose the normalizing function from a hypothesis on operation counts or cost models, not from whichever curve looks prettiest after trying many functions.

If trying very many functions and reporting only the best fit, note this as exploratory data analysis and confirm on an independent set of sizes.

## 29. Workflow for creating time and normalized plots

A practical workflow:

1. Define size \(n\) and auxiliary parameters to hold fixed.
2. Choose a sufficiently wide sequence of sizes.
3. Choose representative workloads and input distributions.
4. Generate data before the timed region if measuring only the algorithm.
5. Run warm-up per a consistent rule.
6. Measure repeatedly at each size.
7. Save all raw samples, not just means.
8. Compute representative statistics like median or mean.
9. Plot \(T(n)\) against \(n\).
10. Compute \(T(n)/n\), \(T(n)/(n\log_2 n)\), and \(T(n)/n^2\) for \(n\geq2\).
11. Plot each ratio along the same size axis.
12. Also compute \(T(2n)/T(n)\) when size pairs exist.
13. Plot log-log if testing a power-law model.
14. Annotate breakpoints, outliers, and machine conditions.
15. Compare against mathematical analysis before drawing conclusions.

A data table should retain columns: size, repetition count, raw times, representative statistic, dispersion, and normalized ratios.

## 30. Sample results table

A minimal table can take the form:

| \(n\) | Runs | Median \(T(n)\) | \(T(n)/n\) | \(T(n)/(n\log_2 n)\) | \(T(n)/n^2\) |
|---:|---:|---:|---:|---:|---:|
| 1,024 | 15 | ... | ... | ... | ... |
| 2,048 | 15 | ... | ... | ... | ... |
| 4,096 | 15 | ... | ... | ... | ... |
| 8,192 | 15 | ... | ... | ... | ... |
| 16,384 | 15 | ... | ... | ... | ... |

Ellipses are replaced by measured results. Do not put fake numbers into empirical reports.

Alongside the table, record:

- CPU, RAM, and operating system.
- Compiler or runtime.
- Source code version.
- Seed and data generator.
- Time unit.
- Warm-up rule.
- Statistical method.
- Input distribution.

## 31. Common mistakes

- **Plotting time at only one size.** One point does not describe growth trends.
- **Not defining \(n\).** Vertex count, edge count, byte count, and element count cannot be swapped arbitrarily.
- **Normalizing by the wrong function.** Denominators must come from complexity hypotheses.
- **Forgetting the logarithm base.** Base does not change asymptotic class, yet alters ratio constants.
- **Computing \(T(n)/(n\log n)\) at \(n=1\).** Denominator is 0; exclude or define separately for this point.
- **Treating a plateau as a proof.** A finite range provides only empirical evidence.
- **Ignoring lower-order terms.** Fixed costs can dominate small inputs.
- **Ignoring constants.** Two algorithms of the same order can have vastly different times.
- **Using a single run.** System noise can distort trends.
- **Reporting only minimum time.** The minimum does not reflect normal variability.
- **Comparing data from different distributions.** Differences may come from workloads rather than algorithms.
- **Extrapolating too far.** Plots in one region do not guarantee models at much larger sizes.
- **Using log-log plots without checking models.** A near-straight slope does not prove a power law.
- **Ignoring resource transition points.** Cache, RAM, and I/O can create multiple growth regimes.
- **Confusing empirical analysis with worst-case proofs.** A finite input set does not cover all inputs.

## 32. Self-check

### Question 1

If \(T(n)/n\) stays nearly constant over a wide size range, what does that suggest?

**Answer:** Time may grow nearly linearly in the measured region. This is empirical evidence, not a proof of an \(O(n)\) bound for all inputs.

### Question 2

If \(T(n)/(n\log_2 n)\) approaches a positive constant, which model fits?

**Answer:** A \(T(n)\) model close to \(c n\log n\), with \(c\) a positive constant in the observed asymptotic region.

### Question 3

For ideal linear time, what does \(T(2n)/T(n)\) equal?

**Answer:** Equals 2.

### Question 4

For ideal quadratic time, by what factor does doubling size increase time?

**Answer:** By a factor of 4.

### Question 5

Why can \(n\log n\) look like \(n^{1.1}\) over a small data range?

**Answer:** Over a finite interval, the effective slope of \(n\log n\) varies slowly and can lie close to a fixed exponent. Multiple sizes and normalizations are needed to distinguish them.

### Question 6

If \(T(n)/n^2\) decays toward 0, can we conclude the algorithm is linear?

**Answer:** No. The result only suggests time grows slower than \(n^2\); both \(n\) and \(n\log n\) have ratios divided by \(n^2\) approaching 0.

### Question 7

Why must the same workload be kept when comparing two algorithms?

**Answer:** Distribution, locality, and input structure affect running time. If data differs, not all differences can be attributed to the algorithm.

## Conclusion

Plots of \(T(n)\) show actual running time as input size grows, while normalizations help test growth-form hypotheses. \(T(n)/n\) suits checking linear trends; \(T(n)/(n\log n)\) checks near-\(n\log n\) models; \(T(n)/n^2\) checks quadratic models. A ratio approaching a positive constant indicates compatibility with the corresponding normalizing function, yet is not a complexity proof for all inputs. Doubling ratios \(T(2n)/T(n)\), log-log plots, and regression add perspectives on growth rates. Constants, lower-order terms, noise, cache, RAM, and I/O can bend curves away from ideal models. Reliable conclusions need multiple sizes, repeated measurements, consistent workloads, raw and normalized plots, and mathematical analysis explaining dominant mechanisms.
