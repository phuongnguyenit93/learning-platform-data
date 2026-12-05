# Bootstrapping, resampling, and uncertainty quantification

Bootstrap is a statistical method that uses the currently available data sample itself to simulate many new samples, by **sampling with replacement**. From each simulated sample, we recompute the quantity of interest such as the mean, median, proportion, regression coefficient, or model accuracy. The distribution of those results approximates the sampling distribution of the estimator, thereby helping evaluate standard error, bias, and confidence intervals.

The key idea is to treat the empirical distribution of the sample as an approximation for the population distribution. Each bootstrap sample has the same size as the original sample, yet one observation may appear multiple times while another observation may not appear at all. Variation across samples yields information about how sensitive the statistic is to sampling.

In the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, bootstrap connects probability, sampling distributions, estimation, and statistical inference. This lesson presents the bootstrap algorithm, ways to estimate uncertainty, types of confidence intervals, variants suited to data designs, calculation examples, and limitations to keep in mind when interpreting results.

## 1. Why do we need resampling?

Suppose the population has an unknown distribution \(F\), and we observe a sample:

\[
X_1,X_2,\ldots,X_n
\]

From the sample, we compute a statistic:

\[
\widehat\theta=T(X_1,\ldots,X_n)
\]

to estimate a parameter or feature \(\theta\) of the population. Because the sample contains only part of the data, if another sample were drawn from the same population, the value \(\widehat\theta\) would usually change.

That fluctuation is called **sampling uncertainty**. In statistical inference, we often want to know:

- Does the estimate vary widely across samples?
- What is the standard error of the estimate?
- Does the estimate tend to be higher or lower than the true parameter?
- What range of values is likely to contain the population parameter at the chosen confidence level?

If the exact population distribution and suitable mathematical conditions are known, we can derive the sampling distribution by formula. Yet for the median, quantiles, complex regression coefficients, or a multi-step performance metric, deriving a formula can be difficult. Bootstrap provides a computational approximation.

## 2. Foundational idea: the empirical distribution

From sample \(X_1,\ldots,X_n\), we construct the **empirical distribution**:

\[
\widehat F_n(x)
=
\frac1n\sum_{i=1}^{n}\mathbf 1_{\{X_i\le x\}}
\]

Each observation in the sample receives probability mass \(1/n\). If a value appears multiple times, total probability at that value equals its occurrence count divided by \(n\).

Nonparametric bootstrap treats \(\widehat F_n\) as an approximation of the population distribution \(F\). We randomly draw \(n\) observations from \(\widehat F_n\), with replacement, to create a bootstrap sample:

\[
X_1^*,X_2^*,\ldots,X_n^*
\]

The asterisk indicates resampled data. Each \(X_i^*\) is selected independently from the original observed values, each position having probability \(1/n\) for each observation index.

A bootstrap sample can contain:

- An original observation selected multiple times.
- Some original observations not selected.
- Duplicate values, even when the original sample had no duplicate values.

From this sample, we compute:

\[
\widehat\theta^*
=
T(X_1^*,\ldots,X_n^*)
\]

Repeating the process many times yields the values:

\[
\widehat\theta_1^*,
\widehat\theta_2^*,\ldots,
\widehat\theta_B^*
\]

The empirical distribution of these \(B\) values is used to approximate the sampling distribution of \(\widehat\theta\).

## 3. Nonparametric bootstrap algorithm

### 3.1. Execution steps

Given an original data sample of size \(n\), and a statistic to evaluate \(T\).

1. Compute the statistic on the original sample:
   \[
   \widehat\theta=T(X_1,\ldots,X_n)
   \]
2. Choose the number of bootstrap repetitions \(B\).
3. For each repetition \(b=1,\ldots,B\):
   - Randomly draw \(n\) indices from \(\{1,\ldots,n\}\), with replacement.
   - Construct the bootstrap sample from observations at the selected indices.
   - Compute \(\widehat\theta_b^*=T(X_{b,1}^*,\ldots,X_{b,n}^*)\).
4. Use the set of values \(\widehat\theta_1^*,\ldots,\widehat\theta_B^*\) to estimate bias, standard error, and quantiles.
5. Report results along with sampling assumptions and how bootstrap samples were generated.

### 3.2. Pseudocode

~~~text
bootstrap(data, statistic, B):
    n = length(data)
    theta_hat = statistic(data)
    estimates = []

    for b in 1..B:
        sample_star = sample_with_replacement(data, size=n)
        theta_star = statistic(sample_star)
        estimates.append(theta_star)

    return theta_hat, estimates
~~~

Each repetition must sample with replacement. If sampling without replacement, we are simulating a different sampling design and are no longer performing standard bootstrap.

### 3.3. Number of repetitions \(B\)

\(B\) is the number of bootstrap samples generated. Increasing \(B\) reduces Monte Carlo error from finite simulation, but does not add new observations to the original sample and cannot fix an unrepresentative sample.

- A few hundred repetitions may suffice for a quick look at distribution shape.
- A few thousand repetitions is usually a practical starting point for standard errors and confidence intervals.
- For deep-tail confidence intervals or high stability requirements, more repetitions may be needed and quantile stability should be checked.

No single value of \(B\) fits every problem. Increase \(B\) until the main reported results change very little across independent runs.

## 4. Using bootstrap to estimate standard error and bias

### 4.1. Bootstrap standard error

From the bootstrap estimates, compute the mean:

\[
\overline{\theta^*}
=
\frac1B\sum_{b=1}^{B}\widehat\theta_b^*
\]

Bootstrap standard error is estimated by the sample standard deviation of the bootstrap values:

\[
\boxed{
\widehat{SE}_{boot}
=
\sqrt{
\frac1{B-1}
\sum_{b=1}^{B}
(\widehat\theta_b^*-\overline{\theta^*})^2
}
}
\]

This quantity estimates the dispersion of the statistic under repeated sampling from the population, via the empirical distribution.

Standard error is not the absolute error of a specific observation. It measures the typical variation of the estimator across samples with the same design and size.

### 4.2. Bootstrap bias

The bias of an estimator is:

\[
\operatorname{Bias}(\widehat\theta)
=
\mathbb E[\widehat\theta]-\theta
\]

Because \(\theta\) is unknown, we cannot directly compute the true bias. Bootstrap estimates it via:

\[
\boxed{
\widehat{\operatorname{Bias}}_{boot}
=
\overline{\theta^*}-\widehat\theta
}
\]

If this value is positive, the bootstrap distribution has a higher mean than the original sample estimate; if negative, the bootstrap mean is lower. This is an estimate of bias under the empirical distribution, not a guarantee that true bias has been eliminated.

A simple correction sometimes used is:

\[
\widehat\theta_{corrected}
=
\widehat\theta-
\widehat{\operatorname{Bias}}_{boot}
\]

This correction can be useful when the bootstrap approximation is good and bias is stably estimated. However, correction does not always reduce total error; it should be evaluated by theory, simulation, or validation data.

### 4.3. Example with the sample mean

Consider the sample:

\[
(2,3,3,4,8)
\]

Sample mean:

\[
\widehat\theta
=
\frac{2+3+3+4+8}{5}=4
\]

One possible bootstrap sample is:

\[
(2,3,3,8,8)
\]

and the corresponding bootstrap mean:

\[
\widehat\theta_1^*
=
\frac{2+3+3+8+8}{5}=4.8
\]

Another possible sample is:

\[
(2,2,3,4,4)
\]

with mean:

\[
\widehat\theta_2^*=3
\]

These two samples illustrate that the statistic changes according to how observations are resampled. When generating thousands of samples, the dispersion of bootstrap means approximates the standard error of the sample mean.

## 5. Bootstrap confidence intervals

Confidence intervals express uncertainty about a population parameter. At confidence level \(1-\alpha\), a confidence-interval procedure aims to cover the true parameter in proportion \(1-\alpha\) of repeated samples when the procedure's assumptions hold.

Bootstrap provides several ways to build confidence intervals. Methods differ in how they use the bootstrap distribution and can yield different results in small samples or skewed distributions.

### 5.1. Normal interval

If the sampling distribution of the estimator is nearly normal, we can use:

\[
\boxed{
\widehat\theta
\pm
z_{1-\alpha/2}\widehat{SE}_{boot}
}
\]

where \(z_{1-\alpha/2}\) is the quantile of the standard normal distribution. At the 95% confidence level, \(z_{0.975}\) is approximately 1.96.

This method is simple, but may be unsuitable if the bootstrap distribution is skewed, heavy-tailed, or the statistic lies near a domain boundary.

### 5.2. Percentile interval

Let \(q_p^*\) be the \(p\)-level quantile of the bootstrap values. The \(1-\alpha\) percentile interval is:

\[
\boxed{
[q_{\alpha/2}^*,q_{1-\alpha/2}^*]
}
\]

For example, the 95% percentile interval uses the 2.5% and 97.5% quantiles.

An advantage is that the interval preserves the shape and skewness of the bootstrap distribution, without requiring a normal distribution assumption. However, this method can have coverage bias in small samples, especially when the statistic's distribution changes with the parameter or is strongly skewed.

### 5.3. Basic bootstrap interval

The basic interval (also called reverse percentile) reflects bootstrap quantiles around the original estimate:

\[
\boxed{
[2\widehat\theta-q_{1-\alpha/2}^*,
\ 2\widehat\theta-q_{\alpha/2}^*]
}
\]

The idea is to treat the bootstrap deviation \(\widehat\theta^*-\widehat\theta\) as an approximation of the true sampling deviation, and then flip the sign to build an interval for \(\theta\).

The basic interval can differ markedly from the percentile interval when the bootstrap distribution is asymmetric.

### 5.4. Studentized bootstrap interval

If a standard error can be estimated for each bootstrap sample, we construct the studentized statistic:

\[
T_b^*
=
\frac{\widehat\theta_b^*-\widehat\theta}
{\widehat{SE}_b^*}
\]

where \(\widehat{SE}_b^*\) is the estimated standard error from the \(b\)-th bootstrap sample, usually via nested bootstrap or an appropriate standard error formula.

Let \(t_{\alpha/2}^*,t_{1-\alpha/2}^*\) be quantiles of \(T_b^*\). The confidence interval is:

\[
\boxed{
[
\widehat\theta-t_{1-\alpha/2}^*\widehat{SE},
\ \widehat\theta-t_{\alpha/2}^*\widehat{SE}
]
}
\]

with \(\widehat{SE}\) being the standard error of the original estimate.

Studentization adjusts for the statistic's variability in each sample, sometimes improving coverage. In exchange, the method is more computationally expensive and can be unstable if bootstrap standard errors are near 0 or undefined.

### 5.5. BCa interval

BCa stands for *bias-corrected and accelerated*, meaning an interval corrected for bias and acceleration. The method adjusts bootstrap quantile levels to handle bias and changes in the statistic's dispersion with the parameter.

First, compute the bias-correction factor:

\[
z_0=
\Phi^{-1}
\left(
\frac{
\#\{\widehat\theta_b^*<\widehat\theta\}
}{B}
\right)
\]

where \(\Phi\) is the standard normal cumulative distribution function. When there are many ties, a consistent tie-handling convention such as mid-rank must be used.

Next, use the jackknife to compute acceleration. Let \(\widehat\theta_{(i)}\) be the statistic computed on the sample after leaving out the \(i\)-th observation, and:

\[
\overline{\theta}_{(.)}
=
\frac1n\sum_{i=1}^{n}\widehat\theta_{(i)}
\]

When jackknife samples are non-degenerate, the acceleration factor is:

\[
\boxed{
a=
\frac{
\sum_{i=1}^{n}
(\overline{\theta}_{(.)}-\widehat\theta_{(i)})^3
}{
6\left[
\sum_{i=1}^{n}
(\overline{\theta}_{(.)}-\widehat\theta_{(i)})^2
\right]^{3/2}
}
}
\]

With standard normal quantile \(z_\alpha=\Phi^{-1}(\alpha)\), the adjusted quantile level becomes:

\[
\boxed{
\widetilde\alpha=
\Phi\left(
z_0+
\frac{z_0+z_\alpha}
{1-a(z_0+z_\alpha)}
\right)
}
\]

The BCa interval takes the two bootstrap quantiles corresponding to the adjusted levels \(\widetilde\alpha_{low}\) and \(\widetilde\alpha_{high}\).

BCa often has better coverage than percentile intervals in many smooth settings, but requires jackknife calculations and can be unstable when the statistic is non-smooth, sample size is too small, or jackknife samples degenerate.

## 6. Comparison of bootstrap confidence intervals

| Method | Construction | Points to consider |
|---|---|---|
| Normal | Original estimate ± normal quantile × bootstrap SE | Simple, sensitive to near-normal assumption |
| Percentile | Take two quantiles of bootstrap statistics | Easy to compute, reflects skewness, may have coverage bias |
| Basic | Reflect bootstrap quantiles around original estimate | Can give different bounds from percentile when skewed |
| Studentized | Use distribution of SE-normalized deviations | Flexible, computationally costly and needs stable SE |
| BCa | Adjust quantiles using bias and acceleration | Often more accurate in smooth cases, complex computation |

No method is always best. Selection depends on the statistic to estimate, sample size, distribution shape, and sampling assumptions.

## 7. Example: bootstrap confidence interval for a proportion

Suppose a sample consists of \(n=10\) Bernoulli observations, with 7 successes and 3 failures. Sample proportion:

\[
\widehat p=\frac7{10}=0.7
\]

In nonparametric bootstrap, each time we resample 10 observations from the original 10 outcomes. Because the original sample has 7 ones and 3 zeros, the number of successes \(K^*\) in a bootstrap sample satisfies:

\[
K^*\sim\operatorname{Binomial}(10,0.7)
\]

Bootstrap proportion:

\[
\widehat p^*=\frac{K^*}{10}
\]

Conditional expectation given the original sample:

\[
\mathbb E_*[\widehat p^*]=0.7
\]

Conditional bootstrap variance:

\[
\operatorname{Var}_*(\widehat p^*)
=
\frac{0.7(1-0.7)}{10}
=0.021
\]

Hence the theoretical bootstrap standard error in this example is:

\[
SE_{boot}=\sqrt{0.021}\approx0.145
\]

In practice, we can simulate \(B\) bootstrap samples, compute the proportion of each sample, and take the 2.5% and 97.5% quantiles to build a 95% percentile interval.

This example also shows that bootstrap is conditional on the original sample: it resamples from the empirical proportion 0.7. It does not know the true population proportion and cannot create information beyond the original 10 observations.

## 8. Bootstrap by data design

Standard bootstrap assumes observations are an independent, identically distributed sample. If the data has structure, one must resample the right unit and preserve important structure.

### 8.1. Paired bootstrap for paired data

Suppose each unit has two measurements \(X_i,Y_i\), such as before and after an intervention. We care about the mean difference:

\[
D_i=Y_i-X_i
\]

The sampling unit is the pair \((X_i,Y_i)\). We must resample entire pairs:

\[
(X_1,Y_1),\ldots,(X_n,Y_n)
\]

If column \(X\) and column \(Y\) are resampled separately, the within-pair relationship is broken, causing the standard error of the difference to be misestimated.

An equivalent approach in the difference problem is sampling with replacement from the differences \(D_1,\ldots,D_n\).

### 8.2. Two-independent-samples bootstrap

If there are two independent groups of sizes \(n_1,n_2\), resample separately within each group, preserving group sizes:

- Draw \(n_1\) observations with replacement from group 1.
- Draw \(n_2\) observations with replacement from group 2.
- Recompute the difference in statistics between the two groups.

Do not pool both groups and then resample if the goal is preserving the two separate group distributions.

### 8.3. Stratified bootstrap

If the population consists of distinct strata, such as geographic regions or user segments, resample within each stratum. Sample size per stratum is usually kept equal to the original observed size, or adjusted to match the sampling design.

This preserves the stratified structure and prevents a stratum from randomly disappearing in a bootstrap sample.

### 8.4. Cluster bootstrap

If observations lie within clusters, such as many transactions belonging to the same customer or many patients belonging to the same hospital, observations within a cluster can be dependent.

Then, the sampling unit should be the cluster:

1. Sample clusters with replacement.
2. Include all observations of the selected clusters in the bootstrap sample.
3. Recompute the statistic on the sampled data.

Sampling individual rows independently while ignoring cluster structure usually underestimates uncertainty.

### 8.5. Time-series bootstrap

Time-series data usually exhibits autocorrelation. Sampling individual time points independently destroys the temporal dependence structure.

One method is the **moving block bootstrap**:

1. Choose a block length \(L\).
2. Form blocks of \(L\) consecutive observations.
3. Sample blocks with replacement.
4. Concatenate blocks to form a bootstrap series of suitable length.
5. Recompute the statistic on the new series.

The block length should be large enough to retain important dependence, yet not so large that the effective number of independent blocks is too small. Variants exist such as circular block bootstrap and stationary bootstrap.

### 8.6. Regression bootstrap

In regression, a common approach is pairs bootstrap:

- Resample pairs \((X_i,Y_i)\).
- Refit the model.
- Store coefficients or metrics to evaluate.

If the design treats \(X_i\) values as fixed and errors as independent and homoscedastic, residual bootstrap can be used:

1. Fit the model and compute predicted values \(\widehat Y_i\).
2. Compute residuals \(e_i=Y_i-\widehat Y_i\), usually requiring centering.
3. Resample the residuals.
4. Form \(Y_i^*=\widehat Y_i+e_i^*\).
5. Refit the model with the bootstrap data.

Residual bootstrap relies on assumptions about the error structure. If variance changes with \(X\), a more suitable method such as wild bootstrap is needed.

## 9. Parametric bootstrap

Nonparametric bootstrap samples directly from the empirical distribution. **Parametric bootstrap** assumes data comes from a distribution family \(F_\theta\), estimates parameter \(\widehat\theta\), and then simulates new data from the fitted model.

Procedure:

1. Choose probability model \(F_\theta\).
2. Estimate parameter \(\widehat\theta\) from the data.
3. Generate bootstrap samples of size \(n\) from \(F_{\widehat\theta}\).
4. Recompute the statistic or refit the model on the bootstrap sample.
5. Repeat \(B\) times to obtain the parametric bootstrap distribution.

Advantages include the ability to simulate values not yet seen in the sample and leveraging model structure. A disadvantage is that results depend on distributional assumptions. If the model is wrong, the bootstrap distribution can misrepresent uncertainty.

For example, if waiting times are modeled with an exponential distribution, parametric bootstrap generates new waiting times from the exponential distribution with the estimated rate. If real data has heavy tails or a time-varying rate, the exponential model may be unsuitable.

## 10. Bootstrap and hypothesis testing

Bootstrap is mainly used to approximate the sampling distribution of a statistic under the empirical distribution. It can be used to build standard errors, confidence intervals, or check result stability.

When conducting hypothesis testing, distinguish:

- **Bootstrap under the estimated model:** resampling from the empirical distribution or fitted model, usually approximating the sampling distribution around the estimated parameter.
- **Bootstrap under the null hypothesis:** data is generated or transformed in a way that satisfies \(H_0\), to approximate the test statistic's distribution when \(H_0\) is true.
- **Permutation test:** swapping labels or reallocating observations under an exchangeability mechanism valid under \(H_0\), creating a reference distribution for the test statistic.

Permutation tests are not the same as bootstrap. Bootstrap samples with replacement to approximate sampling variation; permutation usually keeps the observations fixed and shuffles labels under an exchangeability assumption. Standard bootstrap distributions should not be used as a test's null distribution unless resampling is shown to match \(H_0\).

## 11. Bootstrap in evaluating models and algorithms

Bootstrap can also assess the variability of performance metrics, such as accuracy, precision, recall, AUC, or prediction error.

A basic workflow:

1. Have a test set consisting of prediction and true-label pairs.
2. Resample these pairs with replacement.
3. Recompute the performance metric on each sample.
4. Use the distribution of metrics to estimate standard error or confidence intervals.

If observations belong to the same user, session, or device, resample at the appropriate independent unit (e.g., by user) rather than by individual row.

If data is split into training and test sets, identify the evaluation goal:

- Bootstrapping on a fixed test set mainly measures variation due to the finite test set.
- Bootstrapping the entire training pipeline can also measure variation due to training data selection, but requires refitting in every repetition.
- Never allow the same unit to appear simultaneously in both training and test sets if that causes data leakage.

## 12. Assessing quality of bootstrap results

### 12.1. Inspecting shape of bootstrap distribution

Plot a histogram or density of \(\widehat\theta_b^*\) to check:

- Is the distribution symmetric?
- Are there many outliers?
- Is it bounded by natural boundaries?
- Are there many duplicate values due to a discrete statistic?
- Do some bootstrap samples make the statistic undefined?

This shape helps choose how to build confidence intervals and detect issues with the statistic.

### 12.2. Checking stability across \(B\)

Run bootstrap with increasing numbers of repetitions, such as \(B\), \(2B\), \(5B\). Compare:

- Bootstrap standard error.
- Confidence interval endpoints.
- Bias estimate.
- Key quantiles.

If results change substantially as \(B\) increases, Monte Carlo error may still be significant. However, if results stabilize across \(B\), that only shows the simulation is stable enough; it does not prove the resampling model is appropriate.

### 12.3. Monte Carlo error of quantiles

Bootstrap uses a finite number \(B\) of repetitions to estimate quantiles. For quantile level \(q\), the number of bootstrap observations falling below that quantile can be approximated as a binomial variable with parameter \(q\). The standard error of this proportion is approximately:

\[
\sqrt{\frac{q(1-q)}{B}}
\]

This is simulation error in estimating the quantile, not sampling error of the original estimator. The error of the quantile value also depends on the distribution density at the quantile point: the lower the density, the larger a change in quantile value a small change in probability can cause.

## 13. Important limitations

Bootstrap is not a substitute for every inference method. Results are good when the empirical distribution describes population characteristics well enough and resampling reflects the data design properly.

Situations requiring caution:

- **Sample too small:** the empirical distribution contains too few values, so bootstrap samples cannot reflect most unobserved variation.
- **Unrepresentative sample:** resampling repeatedly from a biased sample still produces biased samples.
- **Dependent data:** independent row-by-row bootstrap can break cluster, paired, or time-series structure.
- **Non-smooth statistics:** maximum, minimum, some boundary quantiles, and model-selection statistics can make ordinary bootstrap inconsistent or yield poor approximations.
- **Boundary parameters:** for example, an observed proportion of 0 or 1 makes a Bernoulli bootstrap distribution degenerate, failing to reflect true uncertainty of the population proportion.
- **Heavy tails or infinite moments:** bootstrap can give unstable estimates if the sample does not adequately represent the tail.
- **Rare data:** if an event type does not appear in the sample, nonparametric bootstrap cannot generate that event type on its own.
- **Wrong parametric model:** parametric bootstrap can give narrow yet wrong intervals because the data-generating model does not fit.

Bootstrap evaluates variation given the observed sample. It does not automatically fix selection bias, measurement noise, systematic missing data, or model misspecification.

## 14. Bootstrap and related methods

| Method | How repeated data is generated | Typical purpose |
|---|---|---|
| Nonparametric bootstrap | Sample with replacement from observed sample | Approximate sampling distribution |
| Parametric bootstrap | Simulate from fitted model | Assess uncertainty under a model |
| Jackknife | Leave out one observation or unit at a time | Estimate bias, standard error, BCa acceleration |
| Permutation test | Permute labels or units under \(H_0\) | Build reference distribution for testing |
| Cross-validation | Split data into training/evaluation folds | Assess out-of-sample predictive performance |

These methods can complement each other. They cannot substitute for one another when goals and assumptions differ.

## 15. Practical bootstrap workflow

When applying bootstrap to a problem, one can follow this sequence:

1. **Define the goal:** need standard error, bias, confidence interval, or metric stability?
2. **Identify the sampling unit:** individual observation, pair, cluster, stratum, or time block?
3. **Check design:** are observations independent and identically distributed? Is there dependence structure to preserve?
4. **Choose bootstrap type:** nonparametric, parametric, paired, stratified, cluster, block, or residual.
5. **Compute original statistic:** save \(\widehat\theta\) on original data.
6. **Choose repetition count \(B\):** large enough for desired Monte Carlo precision.
7. **Generate resamples:** resample the right unit, right size, and right mechanism.
8. **Recompute statistic:** store \(\widehat\theta_b^*\) for each repetition.
9. **Quantify uncertainty:** compute standard error, bias, and appropriate confidence interval.
10. **Check stability:** increase \(B\), check whether quantiles and standard error stabilize.
11. **Check assumptions:** assess small sample, outliers, dependence, and parameter boundaries.
12. **Report:** state bootstrap type, sampling unit, \(B\), confidence interval method, and limitations.

### 15.1. Result reporting template

A report can record:

| Component | Content to state |
|---|---|
| Statistic | Mean, median, proportion, coefficient, or metric |
| Original estimate | Value computed on original sample |
| Method | Nonparametric, parametric, or design-specific bootstrap |
| Repetitions | \(B\) |
| Standard error | Standard deviation of bootstrap statistics |
| Confidence interval | Percentile, basic, studentized, BCa, or normal |
| Sampling unit | Data row, pair, cluster, stratum, or block |
| Limitations | Sample size, dependence, outliers, model assumptions |

## 16. Common mistakes

1. **Sampling without replacement:** standard bootstrap must sample with replacement from the original sample.
2. **Not preserving sample size:** each standard bootstrap sample has the same size \(n\) as the original sample.
3. **Confusing repetition count with sample size:** \(B\) is the number of bootstrap samples, whereas \(n\) is the number of observations in each sample.
4. **Treating bootstrap as creating real new data:** bootstrap samples are only simulations from the empirical distribution.
5. **Using the wrong sampling unit:** paired, clustered, and time-series data require structure-preserving variants.
6. **Misinterpreting confidence intervals:** a 95% confidence interval does not mean the fixed parameter has a 95% probability of lying in the computed interval in the classical frequentist interpretation.
7. **Treating bootstrap standard error as single-observation error:** it measures variation of the statistic across samples.
8. **Choosing percentile intervals mechanically:** skewed distributions, parameter boundaries, or small samples may require another method.
9. **Ignoring degenerate bootstrap samples:** the statistic may be undefined in some resamples, requiring a clearly stated handling rule.
10. **Increasing \(B\) to cure an unrepresentative sample:** increasing repetitions only reduces simulation error, without fixing bias in original data.
11. **Using ordinary bootstrap for testing under \(H_0\):** a sampling distribution consistent with the null hypothesis must be constructed.
12. **Ignoring model refitting:** when evaluating machine learning pipelines, determine whether the model must be retrained in every bootstrap repetition.

## 17. Self-check exercises

**Exercise 1.** How does nonparametric bootstrap create new samples?

**Answer:** Randomly draw \(n\) observations with replacement from the \(n\) observations of the original sample.

**Exercise 2.** If \(B=2,000\) bootstrap repetitions are performed, what size does each sample have?

**Answer:** Each bootstrap sample has size \(n\), equal to the original sample size. \(B\) is the number of bootstrap samples generated.

**Exercise 3.** What is the formula to estimate bootstrap standard error?

**Answer:**

\[
\widehat{SE}_{boot}
=
\sqrt{
\frac1{B-1}
\sum_{b=1}^{B}
(\widehat\theta_b^*-\overline{\theta^*})^2
}
\]

**Exercise 4.** Which two quantiles does a 95% percentile interval use?

**Answer:** The 2.5% and 97.5% quantiles of the bootstrap statistics.

**Exercise 5.** When before and after data belong to the same individual, should columns be resampled separately or whole pairs resampled?

**Answer:** Resample whole pairs to preserve the paired relationship.

**Exercise 6.** Why should individual time points not be sampled independently in an autocorrelated time series?

**Answer:** That breaks temporal dependence. Block bootstrap or methods suited to time-series structure should be used.

**Exercise 7.** Does increasing \(B\) fix an unrepresentative original sample?

**Answer:** No. Increasing \(B\) only reduces Monte Carlo error of the bootstrap simulation, without generating new information about the population.

**Exercise 8.** What is the core difference between bootstrap and permutation tests?

**Answer:** Bootstrap samples with replacement to approximate sampling variation; permutation swaps labels or units under a mechanism valid under the null hypothesis to build a testing distribution.

## Conclusion

Bootstrap is a method of resampling with replacement from observed data to approximate the sampling distribution of a statistic. From bootstrap samples, we can estimate standard error, bias, and confidence intervals via normal, percentile, basic, studentized, or BCa methods.

The most important point is that the resampling mechanism must reflect the data design. Paired data requires resampling by pairs; stratified, clustered, and time-series data must preserve their respective structures. Nonparametric bootstrap relies on the empirical distribution, while parametric bootstrap relies on a fitted probability model.

Bootstrap does not create additional population observations and does not automatically fix biased samples, tiny samples, or wrong assumptions. When reporting results, clearly state the sampling unit, repetition count, confidence interval method, assumptions, and limitations so readers can properly assess the level of uncertainty.
