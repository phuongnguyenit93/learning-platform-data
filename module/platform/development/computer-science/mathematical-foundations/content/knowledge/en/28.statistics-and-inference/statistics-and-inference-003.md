# Mean, median, quantiles, and dispersion measures

When describing a dataset, a single number is rarely enough. We need to know where the data centers and how far apart the observations are. The **mean** reflects the overall level by value, the **median** indicates the middle position of sorted data, **quantiles** describe thresholds dividing the data by proportion, and **dispersion measures** show variability such as range, interquartile range, variance, and standard deviation.

These measures are the foundation of descriptive statistics and statistical inference. They are used to summarize system response times, resource utilization, test scores, network traffic, and data quality. This lesson belongs to the **Statistics and Inference** chapter of the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, where mathematical notation and structures support modeling, reasoning, and data analysis. We will define each measure, compare sensitivity to outliers, and then work through a complete example.

## 1. Data and goals of descriptive statistics

Suppose we observe `n` numerical values:

\[
x_1,x_2,\ldots,x_n.
\]

This may be the entire population of interest or a sample drawn from the population. Before computing, we must distinguish:

- **Population**: the entire collection of objects or observations within the scope of study.
- **Sample**: a subset of data collected to describe or make inferences about the population.
- **Observation**: a measured value, such as the response time of a request.
- **Outlier**: an observation that differs markedly from most of the data according to a defined criterion.

Descriptive statistics usually answers two questions:

1. **Central tendency:** what value represents the typical location or level of the data?
2. **Dispersion:** how widely spread are the observations around that location?

Two datasets can have the same mean yet very different dispersion. Conversely, two datasets with the same median can still differ in range, skewness, and number of outliers. Therefore, a measure of center should be viewed together with at least one measure of dispersion.

## 2. Arithmetic mean

With `n` observations `x₁,...,xₙ`, the **sample arithmetic mean** is:

\[
\boxed{\bar{x}=\frac1n\sum_{i=1}^{n}x_i.}
\]

If the values constitute the entire population, the **population mean** is usually denoted `μ`:

\[
\boxed{\mu=\frac1N\sum_{i=1}^{N}x_i.}
\]

Where `N` is the number of observations in the population. The formula is the same; the notation emphasizes whether we are describing a sample or a population.

The arithmetic mean can be understood as the total value shared equally among the observations. It uses every value and thus reflects information from the entire dataset.

### Example

The processing times of five requests are `10, 12, 13, 15, 20` milliseconds. Mean:

\[
\bar{x}=\frac{10+12+13+15+20}{5}=14\text{ ms}.
\]

### Balance property

The sum of deviations of observations around the mean equals 0:

\[
\boxed{\sum_{i=1}^{n}(x_i-\bar{x})=0.}
\]

Indeed:

\[
\sum_{i=1}^{n}(x_i-\bar{x})
=\sum_{i=1}^{n}x_i-n\bar{x}=0.
\]

The mean is the point that minimizes the sum of squared deviations `Σ(xᵢ-c)²` as `c` varies over the real line. This property explains the role of the mean in variance and the least squares method.

## 3. Weighted mean

When each observation represents a different count or importance, we use the **weighted mean**. With values `xᵢ` and non-negative weights `wᵢ`, where the sum of weights is positive:

\[
\boxed{\bar{x}_w=\frac{\sum_{i=1}^{n}w_ix_i}
{\sum_{i=1}^{n}w_i}.}
\]

If `wᵢ` are frequencies, the formula computes the mean from a frequency table. If the weights are proportions summing to 1, the weighted mean is `Σwᵢxᵢ`.

**Example:** an exam has a component score of 8 with a weight of 40% and a component score of 6 with a weight of 60%:

\[
\bar{x}_w=0.4(8)+0.6(6)=6.8.
\]

One should not use the simple arithmetic mean `(8+6)/2=7` because the two components do not carry equal weight.

## 4. Median

The **median** is the middle value after sorting the data in ascending order. Common notation is `m` or `\tilde{x}`.

Write the sorted data:

\[
x_{(1)}\le x_{(2)}\le\cdots\le x_{(n)},
\]

where `x_(i)` is the `i`-th order statistic.

- If `n` is odd, the median is the value at position `(n+1)/2`:

\[
\boxed{\tilde{x}=x_{((n+1)/2)}.}
\]

- If `n` is even, the median is the average of the two middle values:

\[
\boxed{\tilde{x}=\frac{x_{(n/2)}+x_{(n/2+1)}}2.}
\]

### Example with odd number of observations

Sorted data `3, 5, 7, 9, 12` has median 7.

### Example with even number of observations

Data `2, 4, 8, 10` has two middle values 4 and 8, so:

\[
\tilde{x}=\frac{4+8}{2}=6.
\]

The median value 6 does not need to be an observation present in the data.

The median is less sensitive to a few extremely large or extremely small values than the mean. Therefore, it is often suitable when the data is skewed or contains outliers.

## 5. Quantiles and percentiles

**Quantiles** are values that divide a distribution into parts according to specified proportions. The quantile at level `p`, with `0<p<1`, can be defined via the cumulative distribution function `F`:

\[
\boxed{Q(p)=\inf\{x:F(x)\ge p\}.}
\]

Meaning: `Q(p)` is a threshold such that at least proportion `p` of the distribution lies at or below that threshold, according to the general quantile definition.

Some commonly used landmarks:

| Name | Quantile level | Approximate meaning |
|---|---:|---|
| First quartile `Q₁` | 0.25 | 25% mark |
| Median `Q₂` | 0.50 | 50% mark |
| Third quartile `Q₃` | 0.75 | 75% mark |
| 90th percentile | 0.90 | 90% mark |
| 99th percentile | 0.99 | 99% mark |

Percentile is a way of expressing quantiles in percentages. For instance, the 90th percentile (P90) is a threshold that about 90% of observations do not exceed, depending on the interpolation convention used.

### Quantiles in sample data

For finite data, there are several quantile interpolation conventions. Statistical software may use different methods, especially when sample sizes are small. Therefore, when reporting `Q₁`, `Q₃`, or P90, the convention should be stated if results need exact comparison.

In hand-calculated examples in this lesson, we use the **median of the two halves rule**:

1. Sort the data in ascending order.
2. Find the median of the whole dataset.
3. If the number of observations is odd, exclude the median from the two halves; if even, split into two equal halves.
4. `Q₁` is the median of the lower half; `Q₃` is the median of the upper half.

This is a valid convention, though not the only one.

## 6. Quartiles and interquartile range

The three quartiles divide data into four parts:

- `Q₁`: roughly 25% of observations lie at or below this mark.
- `Q₂`: median, roughly 50% of observations lie at or below this mark.
- `Q₃`: roughly 75% of observations lie at or below this mark.

The **interquartile range** (IQR) is:

\[
\boxed{IQR=Q_3-Q_1.}
\]

IQR describes the spread of the central 50% of the data. It is less affected by extreme values at both ends than the range and variance.

For example, if `Q₁=12` and `Q₃=20`, then `IQR=8`. The interval from 12 to 20 contains the middle portion of the data under the chosen quantile conventions.

## 7. Range

The **range** is the difference between the maximum and minimum values:

\[
\boxed{R=x_{\max}-x_{\min}.}
\]

This is the simplest measure of dispersion. It shows how many units the entire dataset spans, but uses only the two extreme observations.

For example, the data `4, 5, 6, 8, 20` has:

\[
R=20-4=16.
\]

If the value 20 is replaced by 200, the range increases sharply even though the remaining four observations do not change. Therefore, the range is sensitive to outliers and should usually be reported alongside IQR or standard deviation.

## 8. Mean absolute deviation and MAD

The name "mean/median absolute deviation" can refer to two different quantities; one must specify which quantity is being used.

### Mean absolute deviation around the mean

The mean absolute deviation around the mean is:

\[
\boxed{MAD_{mean}=\frac1n\sum_{i=1}^{n}|x_i-\bar{x}|.}
\]

This quantity averages the absolute distances from each observation to the mean.

### Median absolute deviation around the median

A robust measure also commonly abbreviated as MAD is the **median absolute deviation**:

\[
\boxed{MAD_{median}
=\operatorname{median}_i\left(|x_i-\tilde{x}|\right).}
\]

Calculation procedure:

1. Find the median `\tilde{x}`.
2. Compute the absolute deviation `|xᵢ-\tilde{x}|` of each observation.
3. Take the median of those absolute deviations.

Median MAD is less sensitive to outliers than the standard deviation. Some software calls this quantity MAD without adding the word "median"; when reading documentation or APIs, check the definition.

For data close to a normal distribution, people sometimes use the scaled MAD:

\[
\boxed{MAD_{scaled}\approx1.4826\,MAD_{median}.}
\]

The factor `1.4826` puts the measure on the same scale as the standard deviation of a normal distribution under a normal model. One should not assume this factor is suitable for every distribution.

## 9. Population variance

Variance measures dispersion using the average squared deviation around the mean. For a population of `N` values with mean `μ`:

\[
\boxed{\sigma^2=\frac1N\sum_{i=1}^{N}(x_i-\mu)^2.}
\]

For a random variable `X`, population variance is written:

\[
\boxed{\operatorname{Var}(X)=E[(X-E[X])^2].}
\]

Variance is always non-negative because it is the expectation of a square. Variance equals 0 when the variable is constant with probability 1.

An equivalent formula useful for computation:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2.}
\]

For a finite population:

\[
\sigma^2=\frac1N\sum_{i=1}^{N}x_i^2-\mu^2.
\]

Variance has squared units. If data is measured in milliseconds, variance has units of milliseconds squared, making it harder to interpret directly than standard deviation.

## 10. Sample variance and the n−1 correction

When only a sample `x₁,...,xₙ` is available and we want to estimate the population variance, we usually use the **sample variance**:

\[
\boxed{s^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2,\quad n\ge2.}
\]

The denominator `n-1` is Bessel's correction. When observations are an independent identically distributed random sample from a population with finite variance, `s²` is an unbiased estimator of the population variance.

If the data is the entire population being described, use denominator `N` instead of `N-1`. The two formulas answer two different questions:

| Goal | Denominator | Common notation |
|---|---:|---|
| Describe the variance of the entire population | `N` | `σ²` |
| Estimate the population variance from a sample | `n-1` | `s²` |

Not every dataset requires `n-1`. One must determine whether the data is the whole population or a sample used for inference.

## 11. Standard deviation

The **standard deviation** is the non-negative square root of the variance:

\[
\boxed{\sigma=\sqrt{\sigma^2},\qquad s=\sqrt{s^2}.}
\]

The standard deviation has the same units as the original data. If the standard deviation of response times is 5 milliseconds, we can interpret the dispersion around the mean as on the scale of a few milliseconds, though one should not assume that every observation lies within `\bar{x}±5`.

Standard deviation is sensitive to outliers because deviations are squared. An observation 20 units from the mean contributes a squared deviation of 400, much larger than an observation 2 units from the mean with a squared deviation of 4.

## 12. Complete example: data with one large value

Consider the sorted response times (ms) of eight requests:

\[
2,\ 3,\ 3,\ 5,\ 7,\ 10,\ 10,\ 40.
\]

### Mean

\[
\bar{x}=\frac{2+3+3+5+7+10+10+40}{8}
=\frac{80}{8}=10\text{ ms}.
\]

### Median

There are eight observations; the two middle values are 5 and 7:

\[
\tilde{x}=\frac{5+7}{2}=6\text{ ms}.
\]

The mean of 10 is greater than the median of 6 because the value 40 pulls the mean to the right.

### Quartiles and IQR

By the median of two halves rule:

- Lower half: `2,3,3,5`, so `Q₁=(3+3)/2=3`.
- Upper half: `7,10,10,40`, so `Q₃=(10+10)/2=10`.

Therefore:

\[
IQR=10-3=7\text{ ms}.
\]

### Range

\[
R=40-2=38\text{ ms}.
\]

### Median MAD

Absolute deviations around the median 6 are:

\[
4,3,3,1,1,4,4,34.
\]

Sorted:

\[
1,1,3,3,4,4,4,34.
\]

The median of the deviations is:

\[
MAD_{median}=\frac{3+4}{2}=3.5\text{ ms}.
\]

### Population variance and standard deviation

The mean is 10. Sum of squared deviations:

\[
\begin{aligned}
\sum_{i=1}^{8}(x_i-10)^2
={}&(-8)^2+(-7)^2+(-7)^2+(-5)^2\\
&+(-3)^2+0^2+0^2+30^2\\
={}&1096.
\end{aligned}
\]

If the eight values are the entire population under consideration:

\[
\sigma^2=\frac{1096}{8}=137,
\qquad \sigma=\sqrt{137}\approx11.70\text{ ms}.
\]

If the eight values are a sample used to estimate population variance:

\[
s^2=\frac{1096}{7}\approx156.57,
\qquad s\approx12.51\text{ ms}.
\]

The example shows the need to specify which denominator is used. The mean and standard deviation are substantially influenced by the value 40; the median, IQR, and median MAD are pulled much less.

## 13. The 1.5 IQR rule for flagging outliers

A common descriptive rule uses IQR to identify points needing review:

\[
\text{Lower threshold}=Q_1-1.5IQR,
\]

\[
\text{Upper threshold}=Q_3+1.5IQR.
\]

Observations falling outside the two thresholds are **flagged** as potential outliers under this rule.

With the data in the previous section, `Q₁=3`, `Q₃=10`, `IQR=7`:

\[
\text{Lower threshold}=3-10.5=-7.5,
\]

\[
\text{Upper threshold}=10+10.5=20.5.
\]

The value 40 exceeds the upper threshold and is therefore flagged. This does not automatically prove the data is erroneous or must be deleted. It only signals that the data source, measurement process, or possibility of a different behavior group should be checked.

The 1.5 IQR rule is an exploratory rule, not a probability law and not a hypothesis test with a fixed significance level for all distributions.

## 14. Comparing robustness of measures

A measure is **robust** if it changes little when a small number of observations are replaced by extreme values.

| Measure | Data used | Sensitivity to outliers | Strengths |
|---|---|---|---|
| Mean | All values | High | Uses full information, algebraically convenient |
| Median | Data order | Low | Good representative for skewed data |
| Range | Min and max | Very high | Simple, describes full width |
| IQR | `Q₁`, `Q₃` | Lower than range | Describes width of central 50% |
| Variance/standard deviation | Deviations around mean | High | Fits squared-error models and many inference methods |
| Median MAD | Absolute deviations around median | Low | Robust dispersion measure |

There is no best measure for every situation. Mean and standard deviation are useful when the distribution is not overly skewed and the goal fits squared-error models. Median and IQR are often easier to interpret when data is skewed or has outliers. Understand the data-generating mechanism before choosing how to summarize.

## 15. Distribution shape and choice of measures

### Symmetric distribution

For a unimodal, symmetric distribution without excessively heavy tails, the mean and median are usually close. Mean and standard deviation are the commonly used summary pair.

### Right-skewed distribution

A right-skewed distribution has a long tail toward large values. A few large values can pull the mean above the median. Service response times often take this shape: most requests are fast, while a few requests are very slow.

### Left-skewed distribution

A left-skewed distribution has a long tail toward small values. Extreme small values can pull the mean below the median.

In skewed data, one should look at the median and quantiles such as P90, P95, P99 instead of looking only at the mean. For instance, a low average response time does not guarantee that 99% of requests are also fast.

## 16. Quantiles in system performance measurement

When measuring *latency*, high percentiles are often important:

- **P50:** median; half of observations do not exceed this threshold.
- **P90:** roughly 90% of observations do not exceed this threshold.
- **P95:** roughly 95% of observations do not exceed this threshold.
- **P99:** roughly 99% of observations do not exceed this threshold.

For example, an API has P50 of 40 ms and P99 of 900 ms. That indicates most requests are fast, but a small group has very high latency. Reporting only the mean can obscure the experience of the slow requests.

When comparing P99 between two system versions, one must use the same data collection method, same time window, same quantile calculation rule, and a sufficient number of observations. High percentiles estimated from very few samples can fluctuate strongly.

## 17. Mean from frequency tables or grouped data

If a value `xᵢ` appears `fᵢ` times, the total number of observations is:

\[
n=\sum_i f_i.
\]

Mean:

\[
\boxed{\bar{x}=\frac{\sum_i f_ix_i}{\sum_i f_i}.}
\]

For data grouped into class intervals, the class midpoint `mᵢ` is commonly used as a representative:

\[
\bar{x}\approx\frac{\sum_i f_im_i}{\sum_i f_i}.
\]

The result is only an approximation because we do not know the exact position of each observation inside the interval. The wider the class interval or the more uneven the distribution within classes, the more significant the approximation error can be.

## 18. Coefficient of variation

When needing to compare relative dispersion between quantities on different scales, one can use the **coefficient of variation** (CV):

\[
\boxed{CV=\frac{\sigma}{|\mu|}}
\]

for the population, or `s/|\bar{x}|` for a sample. It can be multiplied by 100% to express as a percentage.

CV is dimensionless. For example, if average processing time is 100 ms and standard deviation is 10 ms, CV is 10%. If mean is 20 ms and standard deviation is 8 ms, CV is 40%; the second system has greater relative dispersion.

CV only has a suitable interpretation when the mean is nonzero and the scale has a meaningful zero origin (ratio scale). With a mean near 0, CV can become very large or unstable; with data that can be negative or has an arbitrary zero, CV is usually inappropriate.

## 19. Relationship between variance and absolute deviation

Variance uses squared deviations:

\[
\operatorname{Var}(X)=E[(X-E[X])^2].
\]

Absolute deviation uses the absolute value:

\[
E[|X-E[X]|].
\]

Squaring makes large deviations contribute more strongly. Absolute value grows linearly with distance and amplifies outliers less.

The mean is the center minimizing the sum of squared deviations; the median is a point minimizing the sum of absolute deviations:

\[
\bar{x}\in\arg\min_c\sum_{i=1}^{n}(x_i-c)^2,
\]

\[
\tilde{x}\in\arg\min_c\sum_{i=1}^{n}|x_i-c|.
\]

If there are multiple medians in some data configurations, the solution set of the absolute-deviation minimization problem can be an entire interval between two central observations.

## 20. Python code for computing basic measures

Python's `statistics` library provides functions for mean, median, variance, and standard deviation. The following example uses the data from section 12:

```python
import statistics as stats

data = [2, 3, 3, 5, 7, 10, 10, 40]
ordered = sorted(data)

mean_value = stats.mean(data)
median_value = stats.median(data)
range_value = max(data) - min(data)

# Quy tắc trung vị của hai nửa, n chẵn trong ví dụ này.
lower_half = ordered[:len(ordered) // 2]
upper_half = ordered[len(ordered) // 2:]
q1 = stats.median(lower_half)
q3 = stats.median(upper_half)
iqr = q3 - q1

absolute_deviations = [abs(x - median_value) for x in data]
median_abs_deviation = stats.median(absolute_deviations)

population_variance = stats.pvariance(data)
sample_variance = stats.variance(data)

print(mean_value)             # 10
print(median_value)           # 6
print(q1, q3, iqr)            # 3, 10, 7
print(range_value)            # 38
print(median_abs_deviation)   # 3.5
print(population_variance)    # 137
print(sample_variance)        # approximately 156.5714
```

`statistics.pvariance` divides by `n` to describe the variance of the data as a whole population; `statistics.variance` divides by `n-1` to compute sample variance. The snippet computes quartiles using the median of two halves rule, while `quantiles` functions or other software may use different interpolation conventions.

## 21. Box plots and how to read them

A **box plot** summarizes a distribution using five landmarks:

1. Minimum non-flagged value.
2. `Q₁`.
3. Median `Q₂`.
4. `Q₃`.
5. Maximum non-flagged value.

The box extends from `Q₁` to `Q₃`; the line inside the box is the median. The length of the box equals IQR. Whiskers typically extend to the extreme values still within `1.5 IQR` thresholds; points beyond the thresholds are plotted individually as potential outliers.

Box plots help compare the median, width of the central 50%, skewness, and extreme points across multiple groups. They do not show every detail of a distribution, such as multimodality or gaps inside the data.

## 22. Common mistakes

**Computing the mean before sorting is not wrong, but computing the median without sorting is wrong.** The median depends on the middle position in ascending order.

**Confusing mean with median.** The mean uses the sum of values; the median uses order. Outliers usually have a stronger effect on the mean.

**Not stating the quantile convention.** For finite samples, different interpolation methods can yield different `Q₁`, `Q₃`, or P90 values.

**Confusing IQR with range.** IQR is `Q₃-Q₁` and describes the middle 50% of data; range is `max-min` and describes the entire spread.

**Confusing the two types of MAD.** Mean absolute deviation takes the mean of absolute deviations; median absolute deviation takes the median of absolute deviations around the median.

**Using denominator `n` when estimating population variance from a sample.** In the standard unbiased estimation approach, use `n-1`; if describing the entire population, use `N`.

**Comparing variance directly with original data.** Variance has squared units; standard deviation has the same units as observations.

**Deleting every point flagged by the 1.5 IQR rule.** That point only needs to be inspected; it could be a measurement error, or it could be a valid observation in the tail of the distribution.

**Using CV when the mean is zero or close to 0.** The ratio becomes undefined or very unstable.

**Reporting only the mean for skewed data.** For latency or waiting times with long tails, also check the median and high percentiles.

## 23. Procedure for selecting and reporting measures

1. **Identify data type and units:** quantitative data, number of observations, weighted or unweighted.
2. **Check quality:** missing values, duplicates, entry errors, and outliers need to be examined in context.
3. **Inspect distribution shape:** sort, plot a histogram or box plot if appropriate.
4. **Choose central tendency measure:** mean when every value should be used and data is suitable; median when data is skewed or has outliers.
5. **Choose dispersion measure:** standard deviation/variance for squared-error analyses; IQR/MAD for robust summaries; range when full width is needed.
6. **State conventions clearly:** sample or population, denominator `n` or `n-1`, quantile calculation method, missing-value handling.
7. **Report in pairs:** for example, mean ± standard deviation or median [Q₁,Q₃].
8. **Interpret by goal:** for system performance, add P90/P95/P99 if tail latency matters.
9. **Do not delete outliers mechanically:** verify the source and meaning of the observation before removing or transforming it.

## 24. Self-check

1. Compute the mean of the data `2,4,6,8`.
2. Compute the median of the data `3,5,7,9,12`.
3. Compute the median of the data `2,4,8,10`.
4. For the sorted data `1,2,3,4,5,6,7,8`, compute `Q₁`, `Q₂`, `Q₃` using the median of two halves rule.
5. Compute IQR if `Q₁=12` and `Q₃=20`.
6. Compute the range of `4,5,6,8,20`.
7. Given the data `1,2,3`, compute the median MAD around the median.
8. Distinguish population variance and sample variance via their denominators.
9. If the sum of squared deviations of eight observations around the mean is 1096, what are the population variance and sample variance?
10. Why does standard deviation have the same units as the data while variance has squared units?
11. If `Q₁=3`, `Q₃=10`, compute the two `1.5 IQR` thresholds.
12. When response time data is right-skewed, why can P99 be more useful than reporting only the mean?

**Suggested answers:**

1. `(2+4+6+8)/4=5`.
2. `7`.
3. `(4+8)/2=6`.
4. Two halves are `1,2,3,4` and `5,6,7,8`; `Q₁=2.5`, `Q₂=4.5`, `Q₃=6.5`.
5. `20-12=8`.
6. `20-4=16`.
7. Median is 2; absolute deviations are `1,0,1`; median MAD is 1.
8. Population divides by `N`; standard sample variance divides by `n-1`.
9. Population: `1096/8=137`; sample: `1096/7≈156.57`.
10. Because variance squares deviations and therefore squares the units; the square root returns to the original units.
11. `IQR=7`; lower threshold `3-10.5=-7.5`, upper threshold `10+10.5=20.5`.
12. P99 shows the threshold that about 99% of requests do not exceed, revealing the group of very slow requests that the mean can obscure.

## Conclusion

The mean is the sum of values divided by the number of observations; the median is the middle position after sorting; quantiles describe thresholds by proportions of the distribution. Range measures total spread, IQR measures the spread of the central 50% of data, median MAD measures absolute deviation around the median, while variance and standard deviation measure squared deviations around the mean. Mean and standard deviation use all values but are sensitive to outliers; median, IQR, and MAD are usually more robust for skewed data. When reporting, clearly state whether the data is a sample or population, the variance denominator, the quantile convention, and the measurement context. For system performance, high quantiles like P95 and P99 often add critical information about experience in the tail of the distribution.
