# Log-log plots and limitations of inferring exponents from data

A log–log plot is a common tool for observing how running time, memory, or a measured quantity grows with input size. If data obeys a power law \(T(n)=a n^k\), taking logarithms on both axes turns that relationship into a straight line with slope \(k\). Therefore, the slope can be used to empirically estimate a growth exponent.

However, the measured slope only describes data within the observed size range and experimental conditions. It does not by itself prove the algorithm has asymptotic complexity \(O(n^k)\), nor does it guarantee the same exponent will appear as size grows further. Constants, additive terms, cache phase transitions, startup costs, I/O, measurement noise, and choosing the wrong model can all shift the slope.

This lesson belongs to the **Empirical Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also examining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. Log–log plots are one way to connect measured data with hypotheses about growth rates, yet empirical conclusions must be placed alongside theoretical models and measurement-environment limits.

## 1. What is a log–log plot?

A log–log plot uses a logarithmic scale on both the horizontal and vertical axes. In algorithm analysis, the horizontal axis typically represents input size \(n\), while the vertical axis represents a positive quantity such as:

- Running time \(T(n)\).
- Memory usage \(M(n)\).
- Counted number of operations.
- Disk access count or volume of transferred data.
- Another cost metric measured under the same procedure.

Instead of plotting points \((n,T(n))\) on two linear axes, we plot:

\[
(\log n,\log T(n)).
\]

On the plot, equal distances represent equal ratios. For example, from \(n=100\) to \(n=200\) and from \(n=1000\) to \(n=2000\) are both doublings, so they span the same distance along the logarithmic axis.

This fits studying growth rates: algorithms are commonly compared by how much cost multiplies when input size increases by a factor.

## 2. Why does a power law form a straight line?

Suppose the measured quantity follows:

\[
T(n)=a n^k,
\]

with \(a>0\), \(n>0\), and \(k\) as the exponent.

Taking logarithms on both sides:

\[
\log T(n)=\log(a n^k).
\]

Applying logarithm rules:

\[
\boxed{\log T(n)=\log a+k\log n.}
\]

Setting:

\[
x=\log n,\qquad y=\log T(n),
\]

we obtain:

\[
y=\beta_0+kx,\qquad \beta_0=\log a.
\]

This is the equation of a straight line. The slope equals \(k\), and the intercept equals \(\log a\).

Therefore:

- A nearly horizontal line suggests slow growth in the measured range.
- A line with slope near 1 suggests a near-linear law.
- A slope near 2 suggests a near-quadratic law.
- A slope near 3 suggests a near-cubic law.

This is a descriptive interpretation. Concluding asymptotic complexity requires additional algorithm analysis or an appropriate proof.

## 3. Slope does not depend on the logarithm base

We can use base-10 log, natural log \(\ln\), or any base \(b>1\). If both axes use the same base, the slope of a power-law line still equals \(k\).

For example:

\[
\log_b T(n)=\log_b a+k\log_b n.
\]

Hence:

\[
\text{slope}=k.
\]

Changing the base scales coordinates and the intercept by a factor, without changing the exponent.

When presenting results, record the log base or state clearly whether software uses natural logs. This matters especially when comparing intercepts, though it does not alter slope interpretation.

## 4. Slope from two points

Given two positive measurements \((n_1,T_1)\) and \((n_2,T_2)\), the slope on a log–log plot is:

\[
\hat k=
\frac{\log T_2-\log T_1}
{\log n_2-\log n_1}.
\]

Simplifying:

\[
\boxed{
\hat k=\frac{\log(T_2/T_1)}{\log(n_2/n_1)}.
}
\]

This is the effective exponent between the two measured sizes.

If size doubles, \(n_2=2n_1\), and time quadruples, \(T_2=4T_1\), then:

\[
\hat k=\frac{\log 4}{\log 2}=2.
\]

If time doubles when size doubles, the slope equals 1. If time stays nearly constant, the slope is near 0.

Two-point estimates are very sensitive to measurement noise. One unusually slow measurement can shift the slope considerably. When multiple sizes exist, use regression and report uncertainty.

## 5. Local slope

In empirical data, the relationship is usually not a perfect straight line. One can compute the slope between two consecutive points:

\[
\hat k_i=
\frac{\log T(n_{i+1})-\log T(n_i)}
{\log n_{i+1}-\log n_i}.
\]

This is the local slope over that size interval.

If the \(\hat k_i\) values are close to one another, data aligns better with a single power law in the measured range. If they rise or fall systematically, it may be that:

- The algorithm is transitioning from one operating regime to another.
- An additive term or constant still dominates.
- Data has not yet reached a stable growth regime.
- Hardware or storage is creating a performance threshold.
- A single power-law model is inappropriate.

Local slopes help reveal curvature that a single regression line can conceal.

## 6. Example data with exponent 1.5

Suppose a program has time following an illustrative model:

\[
T(n)=0.01n^{1.5}
\]

with measured time in a conventional unit.

| Size \(n\) | Model \(T(n)\) |
|---:|---:|
| 100 | 10 |
| 200 | 28.28 |
| 400 | 80 |
| 800 | 226.27 |
| 1600 | 640 |

When \(n\) doubles:

\[
\frac{T(2n)}{T(n)}=2^{1.5}\approx 2.828.
\]

Therefore, on a log–log plot, the points lie on a straight line of slope 1.5.

In real experiments, times need not match these values exactly. System noise, clock resolution, and fixed costs can pull points off the line. The goal of analysis is assessing fit and uncertainty, not forcing data to match a pre-selected exponent.

## 7. Estimating the exponent via linear regression

Given multiple measurements \((n_i,T_i)\), set:

\[
x_i=\ln n_i,\qquad y_i=\ln T_i.
\]

Fit the model:

\[
y_i=\beta_0+\beta_1x_i+\epsilon_i.
\]

Ordinary least squares estimate for the slope:

\[
\boxed{
\hat\beta_1=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2}.
}
\]

Intercept estimate:

\[
\hat\beta_0=\bar y-\hat\beta_1\bar x.
\]

The estimated empirical exponent is:

\[
\hat k=\hat\beta_1.
\]

The power-law constant is:

\[
\hat a=e^{\hat\beta_0}
\]

when using natural logarithms.

Regression uses all measured points and is less sensitive to a single point than two-point calculation, yet still depends on the model, error distribution, and data quality.

## 8. Understand what log regression is assuming

When fitting:

\[
\ln T=\beta_0+k\ln n+\epsilon,
\]

we are modeling additive errors on the log scale. On the original time scale, this corresponds closely to multiplicative noise:

\[
T(n)=a n^k e^\epsilon.
\]

Therefore, log–log regression often fits when errors are proportional, such as measurements fluctuating by a few percent.

If errors are mainly additive by a near-constant time offset, a model on the log scale may be inappropriate. The log transform also alters the relative weight of observations: a 1 ms discrepancy means something very different on a 2 ms measurement versus a 2-second measurement.

Do not choose log–log regression merely because the plot looks straight. Consider the noise-generation mechanism, scale, and question to answer.

## 9. Reading the intercept and constant factor

In the model:

\[
\log T=\log a+k\log n,
\]

the intercept represents \(\log a\). Constant \(a\) depends on time units, hardware, implementation, and fixed coefficients.

Changing time from seconds to milliseconds shifts \(a\) by a factor of one thousand, while slope \(k\) stays unchanged. Hence slopes are usually more useful when comparing growth shapes across measurements with different units.

However, do not ignore the intercept. While sizes are small, startup costs, function calls, memory allocations, or environment initialization can dominate running time. The intercept and additive terms can determine practical performance in the size range the application actually uses.

## 10. Additive terms alter the observed slope

Suppose actual time is:

\[
T(n)=a n^k+b,
\]

with \(a,b>0\).

The instantaneous log–log slope is defined as:

\[
k_{\mathrm{local}}(n)
=\frac{d\ln T(n)}{d\ln n}
=\frac{nT'(n)}{T(n)}.
\]

Since:

\[
T'(n)=ak n^{k-1},
\]

we get:

\[
\boxed{
k_{\mathrm{local}}(n)
=\frac{ak n^k}{an^k+b}.
}
\]

When \(n\) is small and \(b\) dominates, the slope is close to 0. When \(n\) is large enough for \(an^k\) to dominate, the slope approaches \(k\).

Thus an algorithm with a quadratic growth term can look nearly constant or linear at small sizes if fixed overhead is large. Conversely, measuring over too narrow a range can lead to inferring the wrong exponent.

## 11. Multiple growth terms coexisting

Suppose:

\[
T(n)=a n^p+b n^q,\qquad a,b>0,\quad p>q.
\]

Local slope:

\[
k_{\mathrm{local}}(n)
=\frac{apn^p+bqn^q}{an^p+bn^q}.
\]

This is a size-dependent weighted average of \(p\) and \(q\). When \(n\) grows large enough, the \(an^p\) term dominates and the slope approaches \(p\).

At small sizes, the lower-order term can dominate so the observed slope lies near \(q\). Data may exhibit a gradually rising slope even though the algorithm has not changed.

This explains why a single straight line does not always describe the entire size range.

## 12. The \(n\log n\) function has no fixed exponent on a log–log plot

Consider:

\[
T(n)=a n\log n.
\]

Taking the natural logarithm:

\[
\ln T(n)=\ln a+\ln n+\ln\ln n.
\]

The local slope is:

\[
\boxed{
k_{\mathrm{local}}(n)=1+\frac{1}{\ln n}.
}
\]

The slope exceeds 1 for \(n>1\), yet decreases gradually toward 1 as \(n\) increases.

In a finite data range, an \(O(n\log n)\) algorithm can produce an empirical slope noticeably greater than 1. Looking solely at slope, one might mistake it for an \(n^{1.2}\) or \(n^{1.3}\) law within the measured range.

Similarly, for:

\[
T(n)=a n^k(\log n)^q,
\]

the local slope under natural logs is:

\[
k_{\mathrm{local}}(n)=k+\frac{q}{\ln n}.
\]

The effective exponent can differ from \(k\) at finite sizes, even though the long-run limit approaches \(k\).

## 13. Exponential functions and how they appear on log–log plots

Consider:

\[
T(n)=a c^n,\qquad c>1.
\]

Taking logarithms:

\[
\ln T(n)=\ln a+n\ln c.
\]

This is a straight line if plotting \(\ln T\) against \(n\), yet not a straight line against \(\ln n\). On a log–log plot, exponential functions curve sharply upward.

This helps distinguish a power law from an exponential law, provided the measured range is wide enough and data is not yet cut off by timeouts or resource limits.

A small dataset can make a curve look nearly straight. Hence candidate models must be compared rather than relying on visual shape alone.

## 14. A straight line on a log–log plot does not prove asymptotic complexity

A finite number of points can always be approximated closely by many different functions. For example, over \(n\in[100,1000]\), an \(n\log n\) function, an \(n^{1.2}\) function, and a function with a transition can give very close values.

Asymptotic complexity concerns behavior as \(n\to\infty\). Experiments observe only a finite range:

\[
n_{\min}\le n\le n_{\max}.
\]

Therefore:

- An estimated slope is a property of the measured range and regression model.
- It is not a proof for all input sizes.
- It does not replace loop analysis, recurrence relations, or bound proofs.
- It does not definitively establish worst-case behavior if measured data consists only of random or favorable inputs.

An appropriate conclusion is "within the measured range, the data is compatible with an effective exponent around \(k\)", not "the algorithm has been proven to have \(O(n^k)\) complexity".

## 15. Size range and finite-size effects

The size range must be reported alongside the exponent. An estimate \(\hat k=1.8\) from \(n=20\) to \(n=500\) carries different meaning from the same estimate from \(n=10^5\) to \(n=10^7\).

Small sizes can be dominated by:

- Startup overhead.
- Data structure initialization.
- JIT or compilation.
- Caching.
- Function call and allocation overhead.

Large sizes can be dominated by:

- RAM exhaustion and paging.
- Cache misses.
- Memory bandwidth.
- Disk or network I/O.
- Bandwidth or core-count limits.
- Garbage collection time.

Two regions can have different slopes even though source code and algorithm are unchanged. This is real whole-system behavior, not necessarily measurement error.

## 16. Phase transitions from caches and storage systems

A data array may fit in cache at small sizes yet exceed cache at larger sizes. Memory access time then shifts markedly.

Similarly, data may fit in RAM in one range yet require external memory in a larger range. Time can jump abruptly due to paging or I/O.

On a log–log plot, these phase transitions can produce:

- A nearly straight segment with low slope.
- A breakpoint or jump region.
- A new segment with steeper slope.

Do not force all points into a single regression line when system reasons point to two distinct operating regimes. Report phase-transition thresholds and describe the relevant resources.

## 17. Choosing input sizes geometrically

To observe growth laws, sizes are commonly chosen spaced by ratios, e.g.:

\[
n,\ 2n,\ 4n,\ 8n,\ 16n,\ldots
\]

or:

\[
n,\ 10n,\ 100n,\ldots
\]

These points are evenly or nearly evenly spaced on a logarithmic axis. That helps observe proportional changes and estimate slopes.

However, do not choose too few points. Five sizes may not suffice to detect curvature or phase transitions. Nor should sizes grow so fast as to skip the region where the system changes regimes.

A good plan combines:

- Multiple points across the range of interest.
- Repetitions at each size.
- A few sizes near cache or RAM thresholds.
- A range wide enough to separate candidate models.

## 18. Repeating measurements and describing variance

Running time is a noisy quantity. The same input can yield different times due to CPU scheduling, OS, cache, GC, background load, or random data.

At each size \(n\), perform multiple measurements:

\[
T_1(n),T_2(n),\ldots,T_r(n).
\]

One can report:

- Median, less sensitive to a few anomalous runs.
- Mean, useful when interested in expected total time.
- Standard deviation or interquartile range.
- Confidence intervals or bootstrap intervals when appropriate.

Do not report only the fastest run because it discards most noise in a favorable direction and can make results overly optimistic.

If the goal is forecasting real-world timing, median and high quantiles can be more informative than a mean alone.

## 19. Multiplicative noise and statistic selection on log scales

Suppose measured time is:

\[
T_i(n)=T(n)\cdot Z_i,
\]

where \(Z_i\) is a multiplicative noise factor. Taking logs:

\[
\ln T_i(n)=\ln T(n)+\ln Z_i.
\]

If multiplicative noise has a stable distribution, log-scale analysis can be easier to interpret. The mean of logs corresponds to the log of the geometric mean, not the log of the arithmetic mean.

Since:

\[
\exp\left(\frac1r\sum_i\ln T_i\right)
\]

is the geometric mean of the measurements.

If needing to report the arithmetic mean of time, compute it on the original scale. If fitting a log regression, state clearly which statistic was used to form \(y_i\). The two choices can yield different results when variance is large.

## 20. Confidence intervals for the exponent

A slope estimate should accompany uncertainty. In linear regression on logs, one can compute the standard error of \(\hat\beta_1\) and a confidence interval:

\[
\hat\beta_1\pm t_{\alpha/2,\nu}
\operatorname{SE}(\hat\beta_1),
\]

where \(\nu\) is the appropriate degrees of freedom and \(t_{\alpha/2,\nu}\) is the t-distribution quantile at the chosen confidence level.

Confidence intervals are meaningful only when model and error assumptions fit. If measured points are correlated, variance changes strongly, or the model has the wrong functional form, ordinary OLS confidence intervals can be too narrow.

Bootstrap across repetitions or experimental sessions can assess uncertainty, provided resampling respects the independent units. Resampling correlated rows as if independent underestimates uncertainty.

## 21. Heteroscedasticity and weighted regression

On a log scale, dispersion can vary with size. For example, large sizes may induce wider running-time fluctuations due to paging or system load.

If residual variance is non-uniform, OLS regression can still yield coefficient estimates under certain conditions, yet ordinary standard errors may be unreliable.

Options:

- Use robust standard errors.
- Use weighted regression if a variance model is justified.
- Report dispersion at each size.
- Use bootstrap over runs or sessions.
- Increase repetitions in high-variance regions.

Do not choose weights merely to make the regression line look prettier. State the basis for weights and the statistical goal.

## 22. Correlation across measurements

Measurements are not necessarily independent. For instance, consecutive runs on the same machine may share thermal state, CPU frequency, or background load. Data generated from the same seed or dataset can also correlate.

Ignoring correlation can narrow confidence intervals and exaggerate certainty in the exponent.

Problems can be reduced by:

- Shuffling measurement order across sizes.
- Running multiple independent sessions.
- Recording system state.
- Using controlled seeds and datasets.
- Analyzing by block or session rather than treating every run as independent.

A plot with many points does not mean having many independent observations.

## 23. Zero, negative, or censored data

Logarithms are defined only for positive values. If measured time is 0 due to clock resolution or counter rounding, it cannot enter a log–log plot directly.

Do not arbitrarily add a small constant \(\epsilon\) to all values and pretend the result is unchanged. Adding it can alter the slope, especially in small-time regions.

Better options:

- Increase measurement duration by batching operations.
- Use a higher-resolution clock.
- Report data below the measurement floor as censored data.
- Use a statistical model suited to measurement limits.

Negative values are generally unsuitable for time or memory. If a quantity can be negative, choose a meaningful alternative transform rather than taking logs directly.

If a run times out, actual time is known only to exceed the threshold. Do not replace a timeout with an exact arbitrary value and regress as if fully measured.

## 24. Comparing growth models

A near-straight line on log–log suggests a power law, yet should be compared against other models:

| Model | Form | Observed characteristics |
|---|---|---|
| Constant | \(a\) | Nearly horizontal |
| Linear | \(an+b\) | Slope approaches 1 as \(an\) dominates |
| \(n\log n\) | \(an\log n\) | Slope slowly approaches 1 |
| Power law | \(an^k\) | Straight log–log line with slope \(k\) |
| Power with log | \(an^k(\log n)^q\) | Slope slowly varies around \(k\) |
| Exponential | \(ac^n\) | Curves sharply upward on log–log |

Inspect residual plots, out-of-sample prediction errors, and algorithmic knowledge. A model with high \(R^2\) is not automatically the mechanistically right model.

In particular, do not directly compare \(R^2\) from regressions on differently transformed scales as if they measured the same target. Evaluate on the same prediction scale or use appropriate statistical criteria.

## 25. Checking residuals of the power-law model

After fitting:

\[
\hat y_i=\hat\beta_0+\hat kx_i,
\]

residuals on the log scale are:

\[
r_i=y_i-\hat y_i.
\]

Plotting residuals against \(\log n\) can reveal:

- Systematic curvature: single power-law model may be misspecified.
- Two clusters: may indicate two operating regimes.
- Increasing spread: changing variance.
- One far-off point: outlier or measurement error.

If residuals show clear structure, do not report only regression coefficients. Consider additive terms, \(n\log n\) models, piecewise models, or system causes.

## 26. Piecewise regression and regime-change thresholds

A system may have two regimes:

\[
T(n)=
\begin{cases}
a_1n^{k_1},&n\le n_0,\\
a_2n^{k_2},&n>n_0.
\end{cases}
\]

Threshold \(n_0\) may relate to cache, RAM, core count, batch size, or an algorithmic branch.

Piecewise regression can describe data better than one shared exponent. However, if choosing the threshold after viewing data, account for model selection and validate on independent data.

A slope change does not necessarily prove the algorithm changed complexity. It may simply reflect a shift in the execution environment.

## 27. Do not infer worst-case from random input data

Worst-case complexity is an upper bound over all inputs of size \(n\). Experiments on a random dataset describe behavior only on the chosen distribution.

For example, a sorting algorithm may run fast on near-random data yet slowly on adversely structured data. A log–log plot of random data does not prove a worst-case bound.

When measuring, record:

- Input distribution or generation method.
- Random seed.
- Input data structure.
- Favorable, average, and unfavorable cases if possible.
- How size \(n\) is defined.

If the goal is average-case, define the distribution. If the goal is worst-case, establish a strategy for generating or proving adverse inputs.

## 28. Measurement cost and the cost of the experiment itself

A measurement can contain both algorithm cost and measurement cost:

\[
T_{\mathrm{observed}}(n)
=T_{\mathrm{algorithm}}(n)
+T_{\mathrm{harness}}(n)
+T_{\mathrm{I/O}}(n)
+T_{\mathrm{setup}}(n).
\]

If harness or setup costs are substantial, the observed slope does not reflect the algorithm alone.

For example:

- Creating input data inside the timed region.
- Logging or serializing results.
- Allocating and freeing memory.
- Launching processes or network connections.
- Reading data from disk.

If measuring the compute kernel, separate preparation time from execution time. If measuring the whole application, keep them in the measurement while documenting scope clearly.

## 29. Impact of parallelism and core count

Running time of a parallel algorithm can be approximated by:

\[
T_p(n)\approx\frac{T_1(n)}{p}+T_{\mathrm{overhead}}(n,p),
\]

where \(p\) is the number of processors or workers.

As \(n\) grows, synchronization, data transfer, and sequential portions can dominate. The log–log slope against \(n\) can vary with \(p\), and data from different core counts should not be pooled into one line if aiming to estimate a single model.

Record core count, thread count, affinity policy, load level, and how parallel work is handled. If measuring throughput instead of latency, define the vertical axis metric accurately.

## 30. Time, memory, and I/O can have different exponents

An algorithm can have:

\[
T(n)\approx an^2,\qquad
M(n)\approx bn,\qquad
I(n)\approx cn\log n,
\]

where \(I(n)\) is the number of I/O operations.

Do not use the time slope to infer memory or I/O exponents. Each metric needs its own measurements and model.

For external-memory algorithms, block read/write counts can reflect performance better than CPU operation counts. For data systems, network transfer volume may be the bottleneck.

An experimental report should clearly state the plotted quantity, units, counting method, and measurement scope.

## 31. Effective slope and comparing algorithms

Suppose two algorithms have times:

\[
T_A(n)=a n\log n,\qquad T_B(n)=b n^{1.2}.
\]

Over a finite size range, algorithm B can be faster or slower than A depending on constants \(a,b\). Log–log slopes can also be close over a narrow range.

Therefore, separate:

- Growth exponent.
- Constants and fixed costs.
- Crossover point where one algorithm starts outperforming the other.
- Practical size range.
- Non-time resources.

An algorithm with a smaller exponent is not necessarily faster at the sizes currently in use. Conversely, an algorithm with a large constant can excel at very large sizes.

## 32. Experimental workflow to estimate exponents

A procedure can proceed as follows:

1. **Define the metric:** choose time, memory, operation count, or I/O and record units.
2. **Define size:** state clearly whether \(n\) is elements, vertices, edges, bits, or another quantity.
3. **State the hypothesis:** e.g., \(T(n)=an^k\), \(an\log n+b\), or a piecewise model.
4. **Choose measurement range:** wide enough to observe growth while staying within resource budgets.
5. **Generate inputs:** control seeds, distributions, and structure.
6. **Control environment:** hardware, software, background load, cache, and I/O.
7. **Repeat measurements:** collect multiple runs at each size.
8. **Summarize variance:** use median, mean, dispersion, or suitable confidence intervals.
9. **Plot log–log:** inspect shape, curvature, breakpoints, and outliers.
10. **Estimate slope:** use log regression or local slopes.
11. **Inspect residuals:** check whether the model misses structure.
12. **Compare models:** consider \(n\log n\), power laws, additive terms, or exponentials.
13. **Evaluate out-of-sample:** use sizes or seeds withheld from fitting.
14. **Report limits:** state measured range, uncertainty intervals, and what cannot be concluded.

## 33. Example computing slope from doubling ratios

Suppose we measure:

| \(n\) | Median time |
|---:|---:|
| 500 | 4 ms |
| 1000 | 8.4 ms |
| 2000 | 17.1 ms |
| 4000 | 34.8 ms |

From the first two points:

\[
\hat k_1=\frac{\ln(8.4/4)}{\ln(1000/500)}
=\frac{\ln 2.1}{\ln 2}\approx 1.07.
\]

From the last two points:

\[
\hat k_3=\frac{\ln(34.8/17.1)}{\ln 2}
\approx 1.03.
\]

Slopes near 1 suggest the data is compatible with near-linear growth in this range. Yet this is not a proof of \(O(n)\). Check residuals, variance across runs, input domain, and algorithm analysis.

## 34. Why not infer exponents by eye?

An observer might look at a curve and say "slope is around 2". Yet visual inspection is easily swayed by:

- Aspect ratio of the chart.
- Axis limits.
- Outlier points.
- Few measurement points.
- Unlabeled log scales or bases.
- High-variance data.

Slopes must be estimated by a reproducible method. Save raw data, transforms, regression models, and plotting configs.

Plots serve diagnosis and communication. They do not replace statistical calculations or mathematical proofs.

## 35. When is an empirical exponent useful?

Empirical exponent estimation is useful when:

- Comparing two implementations of the same algorithm.
- Detecting performance regressions after code changes.
- Checking whether data is compatible with a growth hypothesis.
- Identifying thresholds where cost rises rapidly.
- Capacity planning for a specific input range.
- Detecting phase transitions due to cache, RAM, or I/O.
- Estimating performance when scaling inputs near measured data.

It is less reliable when:

- The size range is too narrow.
- Data has only a few points.
- The model is misspecified.
- Inputs do not represent the target.
- System configuration changes between measurements.
- Most points time out or sit below clock resolution.

## 36. Writing a responsible empirical conclusion

A good conclusion should take the form:

> Over the range \(n\) from 500 to 4000, with the described dataset and environment, log–log regression gives an estimated slope around 1.05. Residuals show no strong curvature in this range. The result is compatible with near-linear growth within the measured range; it does not prove the algorithm's worst-case asymptotic bound.

A weak or overstated conclusion:

> The slope equals 1.05, therefore the algorithm has complexity \(O(n^{1.05})\).

The second conclusion turns a finite estimate into an unproven asymptotic claim.

## 37. Common mistakes

- **Equating slope with Big-O:** an empirical slope does not prove an asymptotic bound.
- **Using two points to conclude an exponent:** two points cannot detect curvature or phase transitions.
- **Ignoring additive terms:** startup costs can make the slope smaller than the long-term exponent.
- **Confusing \(n\log n\) with a fixed power:** its slope varies with size.
- **Pooling multiple operating regimes:** cache, RAM, and I/O can create breakpoints.
- **Reporting only a single regression line:** check residuals and uncertainty.
- **Not repeating measurements:** noise can dominate the slope.
- **Using the fastest value:** can create systematically optimistic results.
- **Logging zero or negative values:** log is undefined; do not arbitrarily add a constant.
- **Replacing timeouts with exact measurements:** timeouts only show time exceeded the threshold.
- **Ignoring correlation:** multiple runs in one session are not necessarily independent.
- **Using \(R^2\) as proof of the right model:** high fit does not prove mechanism or asymptotic laws.
- **Inferring worst-case from random data:** corresponding distributions or adverse inputs are needed.
- **Omitting hardware and environment:** results cannot be reproduced or fairly compared.
- **Confusing time exponents with memory exponents:** each metric requires separate analysis.

## 38. Self-check

**Question 1.** Why does \(T(n)=an^k\) form a straight line on a log–log plot?

**Answer:** Because \(\log T(n)=\log a+k\log n\), which is the equation of a line with slope \(k\).

**Question 2.** What is the formula for slope computed from two points on a log–log plot?

**Answer:** \(\hat k=\log(T_2/T_1)/\log(n_2/n_1)\), for positive values.

**Question 3.** Why is the slope of \(n\log n\) not constant at finite sizes?

**Answer:** Its local slope is \(1+1/\ln n\), greater than 1 yet decreasing gradually toward 1.

**Question 4.** How does an additive term \(b\) affect the slope in \(T(n)=an^k+b\)?

**Answer:** At small sizes, \(b\) can dominate and pull the slope near 0; at large sizes, the slope approaches \(k\).

**Question 5.** What error form on the original scale does log–log regression model?

**Answer:** Additive error on the log scale corresponds to multiplicative noise on the original scale.

**Question 6.** Why does a straight log–log line not prove an algorithm has \(O(n^k)\) complexity?

**Answer:** Data covers only a finite range; different functions can stay close over that range. Asymptotic bounds require analysis or proof.

**Question 7.** When a measurement times out, should it be replaced by the exact timeout value for regression?

**Answer:** It should not be treated as an exact time. It is censored data, showing only that time exceeded the threshold.

**Question 8.** What limitations should an empirical exponent report state?

**Answer:** Size range, input generation method, measurement environment, repetition count, regression method, uncertainty, residuals, and the fact that results do not prove asymptotic complexity.

## Conclusion

A log–log plot turns a power law \(T(n)=an^k\) into a straight line of slope \(k\), thereby offering a way to estimate a growth exponent from data. Two-point slopes, local slopes, and log–log regression help describe trends, yet additive terms, other growth components, \(n\log n\), hardware phase transitions, noise, and finite size ranges can cause observed slopes to differ from long-term behavior. Empirical analysis must repeat measurements, check residuals, compare models, report uncertainty intervals, and specify the environment. The proper conclusion is that data aligns with a trend within the measured range; proving asymptotic complexity still requires independent algorithmic reasoning.
