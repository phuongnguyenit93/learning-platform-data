# Analyzing data with estimates and uncertainty bounds

Data analysis often does not tell us the exact value of a quantity for the entire object of study. We only observe a sample, measure with instruments that have errors, or build models based on imperfect assumptions. Therefore, an analysis result needs to be accompanied by information about **uncertainty**: the degree to which the result might change if we take another sample, measure again, or change assumptions.

**Estimation** uses data to infer an unknown quantity of a population or a model. A point estimate provides a single number; an interval estimate provides a range of values along with a coverage level or probability under a specific statistical framework. This lesson belongs to the **Modeling and Practice** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, where mathematics helps model data, evaluate errors, and interpret results responsibly. We will distinguish among parameters, estimators, and estimates; explore bias, variance, standard error, confidence intervals, bootstrap, Bayesian inference, and uncertainty propagation through calculations.

## 1. Population, sample, and the quantity to estimate

Suppose we want to know the average response time of a service across all requests during a period. Call the set of requests under study the **population**. Because it is impossible or unnecessary to measure all requests, we collect a **sample** consisting of a number of observations.

A fixed but unknown quantity of the population is called a **parameter**. For example:

- \(\mu\): the population mean response time.
- \(\sigma^2\): the population variance of response time.
- \(p\): the proportion of failed requests in the population.
- \(\beta\): a coefficient in a regression model.

A sample statistic is a quantity computed from observed data, such as the sample mean \(\bar{x}\), sample variance \(s^2\), or sample proportion \(\hat p\). We use sample statistics to estimate the unknown parameter.

Three concepts must be distinguished:

1. **Parameter to estimate:** a population quantity, usually denoted by a Greek letter.
2. **Estimator:** a rule or formula that takes a sample as input to produce an estimated value.
3. **Estimate:** the specific number obtained after applying the estimator to the sample at hand.

For example, \(\bar X\) is an estimator of \(\mu\); when a sample gives \(\bar x=72\), the number 72 is the estimate from that sample.

## 2. Why do estimates always have uncertainty?

If we take two different samples from the same population, the sample means are usually not identical. For example, one sample might give a mean of 71, and another 73. This variation is called **sampling variability**.

Besides sampling variability, data can be affected by:

- Errors in measurement instruments or recording processes.
- Unrepresentative samples due to the sampling method.
- Missing or systematically excluded data.
- Mathematical models that do not fully describe the data-generating process.
- Rounding and numerical errors in computation.

Therefore, the uncertainty of a result can come from multiple sources. A correctly computed confidence interval cannot by itself fix a biased sample or an uncalibrated measurement instrument.

### Aleatory and epistemic uncertainty

Two useful classifications:

- **Aleatory uncertainty:** inherent variability of the phenomenon, such as varying processing times across requests.
- **Epistemic uncertainty:** uncertainty due to insufficient knowledge about the system, such as unknown parameters, an improperly chosen model, or insufficient measured data.

Increasing the number of observations usually reduces sampling uncertainty, but does not necessarily eliminate measurement error, sampling bias, or model misspecification.

## 3. Point estimation

A **point estimate** is a single value used to represent an unknown parameter.

### Sample mean

Given data \(x_1,\ldots,x_n\), the sample mean is:

\[
\boxed{\bar x=\frac1n\sum_{i=1}^{n}x_i.}
\]

If the observations are drawn independently from the same distribution with finite expectation \(\mu\), then:

\[
E[\bar X]=\mu.
\]

Therefore, the sample mean is an unbiased estimator of the population mean in this sampling model.

### Sample proportion

If each observation is a success or failure, let \(X_i=1\) for success and \(X_i=0\) for failure. The sample success proportion is:

\[
\boxed{\hat p=\frac1n\sum_{i=1}^{n}X_i.}
\]

For independent Bernoulli samples with common success probability \(p\), we have:

\[
E[\hat p]=p,\qquad
\operatorname{Var}(\hat p)=\frac{p(1-p)}n.
\]

### Sample median

The median is the middle value after sorting the data. For data with large outliers or skewed distributions, the median may describe the center location better than the mean.

There is no single best point estimator in all situations. The choice depends on the quantity to describe, the data distribution, the impact of outliers, and the goal of the analysis.

## 4. Sample variance and dispersion

The mean does not describe all of the data. Two datasets can have the same mean yet very different levels of dispersion.

The commonly used unbiased sample variance is:

\[
\boxed{s^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\bar x)^2.}
\]

Sample standard deviation:

\[
s=\sqrt{s^2}.
\]

The denominator \(n-1\) is Bessel's correction. For independent and identically distributed observations with finite variance, \(s^2\) is an unbiased estimator of the population variance \(\sigma^2\).

The standard deviation has the same units as the data, whereas the variance has squared units. For example, if time is measured in milliseconds, the standard deviation is also in milliseconds.

### Example

Given the data:

\[
2,\ 4,\ 4,\ 6,
\]

the sample mean is:

\[
\bar x=\frac{2+4+4+6}{4}=4.
\]

The sample variance is:

\[
s^2=\frac{(2-4)^2+(4-4)^2+(4-4)^2+(6-4)^2}{3}
=\frac83.
\]

The sample standard deviation is:

\[
s=\sqrt{\frac83}\approx1.633.
\]

## 5. Bias, variance, and mean squared error

An estimator \(\hat\theta\) can vary across samples. Its quality is often described by:

### Bias

\[
\boxed{\operatorname{Bias}(\hat\theta)
=E[\hat\theta]-\theta.}
\]

If \(E[\hat\theta]=\theta\), the estimator is **unbiased**. If the expectation differs from the parameter, the estimator is biased.

### Variance of the estimator

\[
\operatorname{Var}(\hat\theta)
=E[(\hat\theta-E[\hat\theta])^2].
\]

Small variance means that the estimated values across many samples are more concentrated around the expectation of the estimator.

### Mean squared error

The **mean squared error** (MSE) is:

\[
\boxed{
\operatorname{MSE}(\hat\theta)
=E[(\hat\theta-\theta)^2]
=\operatorname{Var}(\hat\theta)
+\operatorname{Bias}(\hat\theta)^2.
}
\]

MSE balances two aspects: bias and dispersion. An estimator with small bias but low variance sometimes has a smaller MSE than an unbiased estimator that fluctuates strongly.

### Bias–variance tradeoff

In modeling and machine learning, a model that is too simple may miss data structure (high bias); a model that is too complex may be sensitive to individual training samples (high variance). Choosing a good model means balancing representational power and generalization ability.

## 6. Standard error

The standard deviation \(s\) describes the dispersion of **the observations**. The **standard error** (SE) describes the dispersion of **an estimator across repeated samples**.

For \(n\) independent observations with common variance \(\sigma^2\), the variance of the sample mean is:

\[
\operatorname{Var}(\bar X)=\frac{\sigma^2}{n}.
\]

Therefore, the true standard error of the sample mean is:

\[
\boxed{\operatorname{SE}(\bar X)=\frac{\sigma}{\sqrt n}.}
\]

Because \(\sigma\) is usually unknown, we estimate it by:

\[
\boxed{\widehat{\operatorname{SE}}(\bar X)=\frac{s}{\sqrt n}.}
\]

If the observations are independent and identically distributed, increasing the sample size fourfold reduces the standard error of the mean by roughly half.

Do not confuse \(s\) with \(s/\sqrt n\): \(s\) tells how spread out the data are; \(s/\sqrt n\) tells how uncertain the sample mean is due to sampling.

## 7. Sampling distribution and the central limit theorem

An estimator is a random variable because it depends on a random sample. The **sampling distribution** is the distribution of the estimator when imagining repeating the sampling process many times under the same design.

If \(X_1,\ldots,X_n\) are independent, identically distributed, with expectation \(\mu\) and finite variance \(\sigma^2\), the central limit theorem states that when \(n\) is sufficiently large:

\[
\boxed{
\frac{\bar X-\mu}{\sigma/\sqrt n}
\ \text{is approximately standard normal}.
}
\]

This explains why confidence intervals for the mean are often based on the normal distribution or the \(t\)-distribution.

There is no single minimum sample size that holds for all distributions. Data with very heavy tails, strong dependence, or large outliers can cause the normal approximation to converge slowly. In such cases, one should consider the sampling design, transformations, robust methods, or an appropriate bootstrap.

## 8. Confidence interval for the mean with unknown variance

For an independent sample from a normal distribution with mean \(\mu\) and unknown variance, the two-sided \(100(1-\alpha)\%\) confidence interval for \(\mu\) is:

\[
\boxed{
\bar x\ \pm\
t_{1-\alpha/2,n-1}\frac{s}{\sqrt n}.
}
\]

Where:

- \(\bar x\): sample mean.
- \(s\): sample standard deviation.
- \(n\): sample size.
- \(t_{1-\alpha/2,n-1}\): quantile of Student's \(t\)-distribution with \(n-1\) degrees of freedom.
- \(1-\alpha\): confidence level, for example 0.95 for a 95% interval.

The interval has the form:

\[
[L,U]=
\left[
\bar x-t_{1-\alpha/2,n-1}\frac{s}{\sqrt n},
\bar x+t_{1-\alpha/2,n-1}\frac{s}{\sqrt n}
\right].
\]

When the sample is large, the \(t\)-distribution approaches the standard normal distribution; when the sample is small, the \(t\) tails are heavier and reflect the uncertainty from having to estimate the variance.

## 9. Correctly interpreting confidence intervals

A 95% confidence interval has a frequentist interpretation:

> If the process of sampling and constructing the interval by the same method is repeated very many times, about 95% of the resulting intervals will contain the true parameter.

In the classical interpretation, after observing a sample and computing a specific interval, the population parameter is treated as fixed. One should not say "the probability that the true parameter lies in the computed interval is 95%" without switching to a Bayesian probability framework.

A confidence interval also does not mean that 95% of the data lie in the interval. It describes the uncertainty of the parameter, not the spread of individual observations.

A higher confidence level usually produces a wider interval. For the same confidence level and dispersion, a larger sample size usually makes the interval narrower.

## 10. Example of computing a confidence interval for the mean

A team measures the processing time of 25 independent requests. The sample gives:

\[
n=25,\qquad \bar x=72\text{ ms},\qquad s=10\text{ ms}.
\]

We want to construct a 95% confidence interval for the population mean. With 24 degrees of freedom, the quantile \(t_{0.975,24}\) is approximately 2.064.

Margin of error:

\[
E=2.064\frac{10}{\sqrt{25}}
=2.064\cdot2.0
=4.128\text{ ms}.
\]

Confidence interval:

\[
[72-4.128,\ 72+4.128]
=[67.872,\ 76.128]\text{ ms}.
\]

We report approximately:

\[
\boxed{\mu\in[67.87,\ 76.13]\text{ ms}}
\]

according to the 95% confidence interval procedure, assuming independent samples and a sufficiently well-behaved distribution (in particular, small samples require the normality assumption or an appropriate robustness argument).

This interval does not say that 95% of requests have processing times in the range. It is about the population mean.

## 11. Confidence interval for a proportion

With \(k\) successes in \(n\) independent Bernoulli trials, the sample proportion is:

\[
\hat p=\frac kn.
\]

A simple approximate formula is the Wald interval:

\[
\hat p\pm z_{1-\alpha/2}
\sqrt{\frac{\hat p(1-\hat p)}n}.
\]

However, the Wald interval can perform poorly when the sample is small or \(\hat p\) is close to 0 or 1; it can even produce bounds outside \([0,1]\).

An often better choice is the **Wilson interval**. Let \(z=z_{1-\alpha/2}\), center and half-width:

\[
C=
\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}},
\]

\[
H=
\frac{z}{1+\frac{z^2}{n}}
\sqrt{
\frac{\hat p(1-\hat p)}n+\frac{z^2}{4n^2}
}.
\]

Wilson interval:

\[
\boxed{[C-H,\ C+H].}
\]

This interval stays within \([0,1]\) and generally has better coverage than Wald in situations where the proportion is near the boundary.

### Example

Out of 100 requests, 8 fail:

\[
n=100,\quad k=8,\quad\hat p=0.08.
\]

For a 95% Wilson interval, \(z\approx1.96\). We obtain the approximate interval:

\[
[0.041,\ 0.151].
\]

The result shows that substantial uncertainty remains about the population failure rate even though the sample rate is 8%. If operational decisions are needed, one must consider the cost of failures and the desired precision, not just the point estimate.

## 12. Prediction intervals differ from confidence intervals

A confidence interval for the mean describes uncertainty about a parameter. A **prediction interval** describes the range of values likely to occur for a new observation.

For independent normal samples, a two-sided prediction interval for a new observation has the form:

\[
\boxed{
\bar x\pm t_{1-\alpha/2,n-1}s\sqrt{1+\frac1n}.
}
\]

The factor \(\sqrt{1+1/n}\) makes the prediction interval wider than the confidence interval for the mean:

\[
\bar x\pm t_{1-\alpha/2,n-1}\frac{s}{\sqrt n}.
\]

The reason is that a new observation is subject to both uncertainty about the population mean and individual variation. One should not use a confidence interval for the mean to describe where 95% of new observations will fall.

## 13. Bootstrap: estimating uncertainty by resampling

When theoretical formulas for standard errors or confidence intervals are hard to derive, we can use the **bootstrap**.

Given an observed sample \(x_1,\ldots,x_n\), the nonparametric bootstrap proceeds as follows:

1. Draw \(n\) observations randomly with replacement from the original sample to form a bootstrap sample.
2. Compute the statistic of interest on that sample, such as the median or a regression coefficient.
3. Repeat the process \(B\) times, obtaining \(\hat\theta_1^*,\ldots,\hat\theta_B^*\).
4. Use the distribution of the bootstrap values to estimate the standard error, bias, or confidence interval.

Bootstrap standard error estimate:

\[
\widehat{\operatorname{SE}}_{\mathrm{boot}}
=
\sqrt{
\frac1{B-1}\sum_{b=1}^{B}
(\hat\theta_b^*-\bar\theta^*)^2
},
\]

where:

\[
\bar\theta^*=\frac1B\sum_{b=1}^{B}\hat\theta_b^*.
\]

The simple percentile interval uses the \(\alpha/2\) and \(1-\alpha/2\) quantiles of the bootstrap values:

\[
[Q_{\alpha/2}^*,Q_{1-\alpha/2}^*].
\]

There are several other bootstrap variants such as basic, studentized, and BCa. They have different properties; percentile is not always the best choice.

Bootstrap cannot fix an unrepresentative original sample, does not automatically handle dependence structures properly if resampled incorrectly, and can be unreliable for very small samples or non-smooth statistics. If the data have clusters, time series, or repeated measurements on individuals, a bootstrap method that preserves that structure must be chosen.

## 14. Bootstrap example for the median

The median is less sensitive to outliers than the mean, but its standard error formula can be difficult to use when the distribution is unknown. Bootstrap allows estimating uncertainty from the sample:

~~~python
import numpy as np

data = np.array([12, 13, 14, 15, 16, 18, 21, 35], dtype=float)
rng = np.random.default_rng(2026)

B = 10_000
bootstrap_medians = np.empty(B)

for b in range(B):
    sample = rng.choice(data, size=len(data), replace=True)
    bootstrap_medians[b] = np.median(sample)

estimate = np.median(data)
standard_error = bootstrap_medians.std(ddof=1)
lower, upper = np.quantile(bootstrap_medians, [0.025, 0.975])

print("median:", estimate)
print("bootstrap SE:", standard_error)
print("percentile interval:", lower, upper)
~~~

The result depends on the sample and the random seed. With only 8 observations, the bootstrap interval may be unstable; it should be viewed as an estimate based on the available data, not an exact guarantee.

## 15. Bayesian inference and posterior credible intervals

In Bayesian statistics, an unknown parameter is modeled as a random variable. We combine:

- **Prior distribution** \(p(\theta)\), representing information before observing the data.
- **Likelihood function** \(p(D\mid\theta)\), describing the probability of data \(D\) when the parameter is \(\theta\).
- **Posterior distribution** \(p(\theta\mid D)\), updated after observing the data.

Bayes' theorem:

\[
\boxed{
p(\theta\mid D)=
\frac{p(D\mid\theta)p(\theta)}{p(D)}.
}
\]

Where \(p(D)\) is a normalizing constant so that the posterior distribution sums or integrates to 1.

A 95% **credible interval** is an interval \(C\) satisfying:

\[
P(\theta\in C\mid D)=0.95.
\]

This is a probability statement about the parameter under the chosen posterior distribution. It differs from the frequentist interpretation of a classical confidence interval.

Bayesian results depend on the data and the model, and can depend substantially on the prior when data are scarce. Therefore, one should state the prior and check the sensitivity of the conclusions to reasonable prior choices.

## 16. Bayesian example for failure rate

Suppose the probability that a request fails is \(p\). Choose the prior:

\[
p\sim\operatorname{Beta}(\alpha,\beta).
\]

If we observe \(k\) failures in \(n\) independent requests, the likelihood is binomial and the posterior is:

\[
\boxed{
p\mid D\sim
\operatorname{Beta}(\alpha+k,\beta+n-k).
}
\]

With a uniform prior \(\operatorname{Beta}(1,1)\), observing 8 failures in 100 requests gives:

\[
p\mid D\sim\operatorname{Beta}(9,93).
\]

Posterior mean:

\[
E[p\mid D]=\frac9{102}\approx0.0882.
\]

A 95% credible interval can be taken using the 2.5% and 97.5% quantiles of the posterior Beta distribution. This interval answers the posterior probability about \(p\), provided the Bernoulli model and chosen prior are appropriate.

## 17. Measurement uncertainty

Not all uncertainty comes from sampling. A sensor can have calibration error, finite resolution, or measurement noise.

If a measurement is represented as:

\[
y=y_{\mathrm{true}}+\varepsilon,
\]

then \(\varepsilon\) describes the measurement error under a model. One can distinguish:

- **Systematic error:** shifts results in one direction, such as a sensor that always reads 0.5 units higher than the true value.
- **Random error:** varies across measurements, and can be reduced by averaging many independent measurements.

Averaging many measurements does not automatically eliminate systematic error. Calibration, control measurements, or bias modeling are required.

If an instrument has resolution \(q\), rounding to the nearest multiple of \(q\) usually creates a quantization error lying in approximately \([-q/2,q/2]\), assuming nearest rounding and no special tie-breaking rule at the midpoint.

## 18. Uncertainty propagation through calculations

An output quantity is often computed from multiple inputs:

\[
y=f(x_1,\ldots,x_n).
\]

If the inputs are uncertain, \(y\) is also uncertain. We need to propagate uncertainty from inputs to output.

### Addition and subtraction

If \(Y=X_1+X_2\), then:

\[
\operatorname{Var}(Y)
=\operatorname{Var}(X_1)+\operatorname{Var}(X_2)
+2\operatorname{Cov}(X_1,X_2).
\]

For the difference \(Y=X_1-X_2\), the sign of the covariance term becomes a minus sign:

\[
\operatorname{Var}(Y)
=\operatorname{Var}(X_1)+\operatorname{Var}(X_2)
-2\operatorname{Cov}(X_1,X_2).
\]

If the two inputs are independent, the covariance is 0 and the variances add.

### Multiplication by a constant

If \(Y=cX\):

\[
\operatorname{Var}(Y)=c^2\operatorname{Var}(X),
\qquad
\operatorname{SD}(Y)=|c|\operatorname{SD}(X).
\]

### Generalization via linear approximation

Let the input vector \(X\) have mean \(\mu\) and covariance matrix \(\Sigma\). If \(f\) is differentiable and input uncertainties are sufficiently small around \(\mu\), we linearize:

\[
f(X)\approx f(\mu)+\nabla f(\mu)^T(X-\mu).
\]

Hence:

\[
\boxed{
\operatorname{Var}(f(X))
\approx
\nabla f(\mu)^T\Sigma\nabla f(\mu).
}
\]

This is the first-order delta method. It accounts for both variances and correlations among inputs.

## 19. Example of propagating uncertainty for the sum of two measurements

Two independent measurements of two different components give:

\[
X_1=10.0,\quad u_1=0.2,
\qquad
X_2=12.0,\quad u_2=0.3,
\]

where \(u_i\) is the measurement standard deviation.

If we add the two values:

\[
Y=X_1+X_2=22.0.
\]

If the two measurements are independent:

\[
u_Y=\sqrt{u_1^2+u_2^2}
=\sqrt{0.2^2+0.3^2}
\approx0.361.
\]

If they are correlated, the covariance term must be added:

\[
u_Y^2=u_1^2+u_2^2+2\operatorname{Cov}(X_1,X_2).
\]

One must not assume independence merely because two measurements are recorded in two different columns; the same instrument or the same environment can create correlated errors.

## 20. Propagating uncertainty for products and quotients

For two positive quantities \(X,Y\) with small relative uncertainties that are independent, first-order approximation gives:

\[
\left(\frac{u_{XY}}{XY}\right)^2
\approx
\left(\frac{u_X}{X}\right)^2
+
\left(\frac{u_Y}{Y}\right)^2
\]

for the product \(XY\). For the quotient \(X/Y\), the first-order relative formula also has the sum-of-squares form:

\[
\left(\frac{u_{X/Y}}{X/Y}\right)^2
\approx
\left(\frac{u_X}{X}\right)^2
+
\left(\frac{u_Y}{Y}\right)^2.
\]

These formulas assume independence and errors small enough to neglect higher-order terms. If inputs are correlated, covariance terms based on partial derivatives must be included.

For example, the area of a rectangle is \(A=LW\). If \(L,W\) are independent and have small standard deviations \(u_L,u_W\), then:

\[
\left(\frac{u_A}{A}\right)^2
\approx
\left(\frac{u_L}{L}\right)^2
+
\left(\frac{u_W}{W}\right)^2.
\]

## 21. Propagating uncertainty via Monte Carlo simulation

When the function \(f\) is strongly nonlinear, inputs have non-normal distributions, or linear approximation is not accurate enough, Monte Carlo simulation can be used:

1. Specify the probability distributions of the inputs, including correlations if present.
2. Generate many input sets \(X^{(1)},\ldots,X^{(B)}\).
3. Compute \(Y^{(b)}=f(X^{(b)})\) for each set.
4. Use the distribution of the \(Y^{(b)}\) values to estimate the mean, standard deviation, and quantiles.

For example, if the output is:

\[
Y=\frac{X_1X_2}{X_3},
\]

and the inputs have substantial uncertainty, we can simulate \(X_1,X_2,X_3\) according to their specified distributions and compute the distribution of \(Y\).

Monte Carlo does not make input assumptions true. If input distributions or correlation structures are misspecified, the output distribution can also be wrong. Sensitivity to key assumptions should be checked.

## 22. Uncertainty in regression

In a regression model:

\[
Y_i=\beta_0+\beta_1X_i+\varepsilon_i,
\]

we use data to estimate the coefficients \(\beta_0,\beta_1\). The result is not only the regression line, but also the uncertainty of the coefficients and predictions.

Concepts to distinguish:

- Confidence interval for the coefficient \(\beta_1\): uncertainty about the population slope under the model.
- Confidence interval for the conditional mean \(E[Y\mid X=x_0]\): uncertainty about the mean regression line at \(x_0\).
- Prediction interval for a \(Y_{\mathrm{new}}\) at \(x_0\): includes both uncertainty of the regression line and individual noise, so it is typically wider.

A narrow confidence interval for a coefficient does not prove the model is correct. One must check residuals, functional form, heteroscedasticity, dependence among observations, and high-influence points.

## 23. Missing data and uncertainty of conclusions

When data are missing, dropping incomplete rows can introduce bias if the probability of missingness is related to unobserved values.

Three missing-data mechanisms are commonly distinguished:

- **MCAR** (*Missing Completely At Random*): the probability of being missing does not depend on observed or unobserved data.
- **MAR** (*Missing At Random*): after conditioning on observed data, the probability of being missing no longer depends on unobserved values.
- **MNAR** (*Missing Not At Random*): the probability of being missing still depends on unobserved values.

Complete-case analysis can be reasonable under assumptions like MCAR, but can introduce bias under MAR or MNAR. Assumptions should be stated, and multiple imputation or sensitivity analysis should be considered when the missingness mechanism is uncertain.

## 24. Choosing an estimation method

There is no single method suited for all data. Some guidelines:

| Situation | Methods to consider | What to check |
|---|---|---|
| Estimating mean from independent sample | Sample mean and \(t\)-interval | Outliers, distribution, sampling design |
| Skewed data or data with outliers | Median, trimmed mean, appropriate bootstrap | Target quantity and stability |
| Estimating binomial proportion | Wilson interval or exact method | Sample size, proportion near 0 or 1 |
| Complex statistic, difficult formula | Bootstrap | Resampling scheme and sample size |
| Well-grounded prior available | Bayesian inference | Sensitivity to prior and model checks |
| Output is a nonlinear function of inputs | Delta method or Monte Carlo | Degree of nonlinearity and correlation |
| Clustered or time-series data | Models/bootstrap preserving dependence structure | Do not assume rows are independent |

The method must fit the research question and data design, not just the easiest formula to compute.

## 25. Workflow for data analysis considering uncertainty

A practical workflow may include:

1. **Define the quantity of interest:** clearly specify the parameter or predicted quantity, units, and population scope.
2. **Describe the data design:** whether data come from random sampling, system observation, experiments, or operational logs; record sampling units and time period.
3. **Check data quality:** examine missing values, duplicates, outliers, units, calibration, and potential selection bias.
4. **Explore the data:** use descriptive statistics, plots, and distribution analysis before selecting a model.
5. **Choose an estimator:** consider bias, variance, robustness to outliers, and assumptions.
6. **Quantify uncertainty:** compute standard errors, confidence intervals, prediction intervals, bootstrap, or posteriors depending on the question.
7. **Propagate uncertainty:** if the result is computed from multiple inputs, account for variances and covariances or use simulation.
8. **Check sensitivity:** vary key assumptions, outlier thresholds, priors, or model structure to see if conclusions change.
9. **Interpret in context:** distinguish statistical uncertainty from systematic error and data limitations.
10. **Report reproducibly:** state the method, sample size, estimates, intervals, assumptions, units, and random seed if simulation is used.

## 26. Python example: estimating the mean and confidence interval

The following code computes the mean, sample standard deviation, standard error, and two-sided \(t\) confidence interval:

~~~python
import numpy as np
from scipy import stats

data = np.array([
    68.2, 71.4, 69.8, 73.1, 70.5,
    72.0, 74.2, 69.1, 71.8, 70.9
])

n = len(data)
mean = data.mean()
sample_sd = data.std(ddof=1)
standard_error = sample_sd / np.sqrt(n)

confidence = 0.95
alpha = 1.0 - confidence
t_critical = stats.t.ppf(1.0 - alpha / 2.0, df=n - 1)
margin = t_critical * standard_error

lower = mean - margin
upper = mean + margin

print("n:", n)
print("mean:", mean)
print("sample SD:", sample_sd)
print("standard error:", standard_error)
print("95% confidence interval:", (lower, upper))
~~~

This interval assumes independent observations from a normal population; with a sufficiently large sample, the approximation may hold under broader conditions. If the data have clusters, time series, or complex sampling designs, the formula above is not automatically appropriate.

## 27. Python example: Wilson interval for a proportion

~~~python
from statsmodels.stats.proportion import proportion_confint

successes = 8
observations = 100

lower, upper = proportion_confint(
    count=successes,
    nobs=observations,
    alpha=0.05,
    method="wilson",
)

print("sample proportion:", successes / observations)
print("95% Wilson interval:", (lower, upper))
~~~

Library names and methods should be checked against the environment version in use. The code illustrates choosing Wilson over Wald in the case of a low sample proportion.

## 28. Python example: propagating uncertainty via Monte Carlo

Suppose the area of a rectangle is \(A=LW\). We model the length and width measurements with independent normal distributions:

~~~python
import numpy as np

rng = np.random.default_rng(2026)

length = rng.normal(loc=10.0, scale=0.2, size=200_000)
width = rng.normal(loc=4.0, scale=0.1, size=200_000)

area = length * width

estimate = area.mean()
uncertainty = area.std(ddof=1)
interval = np.quantile(area, [0.025, 0.975])

print("estimated mean area:", estimate)
print("standard uncertainty:", uncertainty)
print("central 95% simulation interval:", interval)
~~~

The quantile interval from the simulation describes the output distribution under the chosen assumptions. It is not automatically a frequentist confidence interval for a parameter; its interpretation depends on the input probability model.

## 29. How to report results with uncertainty

A useful report should state:

- The estimated quantity and units.
- Sample size and data collection method.
- Point estimate.
- Measure of uncertainty, such as standard error or confidence interval.
- Confidence level or posterior probability, along with the method used.
- Key assumptions and limitations of the data.

Example phrasing:

> Across 25 independently sampled requests, the mean processing time was 72 ms. The two-sided 95% \(t\) confidence interval for the population mean is [67.87, 76.13] ms. The interval is computed under the assumption of independent observations and a sufficiently well-behaved distribution; it describes uncertainty about the population mean, not an interval containing 95% of individual request times.

Avoid reporting only a single number such as "72 ms" if the reader needs to know the precision or stability of the conclusion.

## 30. Common mistakes

**Confusing standard deviation with standard error.** Standard deviation describes the dispersion of observations; standard error describes the dispersion of an estimator across samples.

**Confusing a confidence interval with an interval containing most of the data.** A confidence interval for the mean is not a prediction interval for new observations.

**Interpreting a 95% confidence interval as a 95% posterior probability.** In the frequentist approach, the parameter is fixed and the coverage rate is considered over repeated samples.

**Assuming residuals or measurement errors vanish automatically as sample size grows.** Increasing sample size can reduce sampling error, but does not automatically eliminate systematic error or bias.

**Using the Wald interval for proportions in all cases.** Wald can perform poorly when the sample is small or the proportion is near the boundary; Wilson is often a better choice.

**Bootstrapping dependent data as if independent.** For time series or clustered data, the resampling method must preserve the dependence structure.

**Ignoring correlation when propagating uncertainty.** The variance of a sum or difference has a covariance term; omitting it can misestimate uncertainty.

**Treating Monte Carlo as a fix for input models.** Simulation only propagates the given assumptions; wrong assumptions still produce wrong results.

**Reporting too many digits.** Displayed precision should match the uncertainty and data quality.

**Ignoring the missing-data mechanism.** Dropping incomplete rows can introduce bias if data are not missing completely at random.

**Treating a point estimate as a certain conclusion.** Uncertainty bounds and key assumptions should be reported so readers can evaluate reliability.

## 31. Self-check

1. Distinguish population, sample, and parameter.
2. Distinguish estimator from estimate.
3. Write the formulas for the sample mean and sample variance.
4. Define the bias of an estimator.
5. Write the MSE decomposition into variance and squared bias.
6. Distinguish standard deviation from the standard error of the sample mean.
7. When does the standard error of the sample mean equal \(\sigma/\sqrt n\)?
8. State the significance of the central limit theorem in estimating the mean.
9. Write the \(t\) confidence interval for the mean when population variance is unknown.
10. Correctly interpret a 95% frequentist confidence interval.
11. Why is a prediction interval for a new observation wider than a confidence interval for the mean?
12. Write the Wilson interval formula for a proportion.
13. Describe the main steps of the nonparametric bootstrap.
14. Distinguish a Bayesian credible interval from a frequentist confidence interval.
15. Write the variance propagation formula for the sum of two random variables with covariance.
16. When can the first-order delta method be used?
17. Why does increasing the number of measurements not eliminate systematic error?
18. Distinguish MCAR, MAR, and MNAR.
19. Why should condition number or model sensitivity be examined when interpreting estimates?
20. What information should an estimation report include besides the central number?

**Suggested answers:**

1. The population is the entire object of study; the sample is the observed subset; the parameter is a fixed but unknown quantity of the population.
2. An estimator is a random rule applied to a sample; an estimate is the specific result on the observed sample.
3. \(\bar x=\sum_i x_i/n\), \(s^2=\sum_i(x_i-\bar x)^2/(n-1)\).
4. \(\operatorname{Bias}(\hat\theta)=E[\hat\theta]-\theta\).
5. \(\operatorname{MSE}=\operatorname{Var}(\hat\theta)+\operatorname{Bias}(\hat\theta)^2\).
6. Standard deviation describes data dispersion; standard error describes the dispersion of a statistic across samples.
7. When observations are independent with common variance \(\sigma^2\); the formula is the true standard error when \(\sigma\) is known.
8. Under independence, identical distribution, and finite variance, the standardized distribution of the sample mean approaches a normal distribution as sample size increases.
9. \(\bar x\pm t_{1-\alpha/2,n-1}s/\sqrt n\).
10. Over repeated sampling, about 95% of intervals constructed by this method contain the true parameter.
11. A new observation is subject to both the uncertainty of the mean and individual variation.
12. With \(z=z_{1-\alpha/2}\), center \(C=(\hat p+z^2/(2n))/(1+z^2/n)\), half-width \(H=z\sqrt{\hat p(1-\hat p)/n+z^2/(4n^2)}/(1+z^2/n)\); interval \([C-H,C+H]\).
13. Draw samples with replacement from the original sample, recompute the statistic, repeat many times, and use the bootstrap distribution to estimate standard error or intervals.
14. A credible interval contains the parameter with the stated posterior probability; a confidence interval has a long-run coverage rate under the sampling procedure.
15. \(\operatorname{Var}(X+Y)=\operatorname{Var}(X)+\operatorname{Var}(Y)+2\operatorname{Cov}(X,Y)\).
16. When the function is differentiable and input uncertainties are small enough that linearizing around the mean is a reasonable approximation.
17. Systematic error can maintain the same directional bias across all measurements; averaging only reduces part of the random variation.
18. MCAR does not depend on data; MAR is independent of missing values after conditioning on observed data; MNAR still depends on unobserved values.
19. Because high sensitivity can amplify input noise or cause results to change significantly when assumptions change.
20. Quantity and units, sample size, collection design, point estimate, interval or standard error, method, assumptions, and limitations.

## Conclusion

Estimation uses sample data to infer unknown parameters, but every estimate should be placed in the context of uncertainty. Bias, variance, and MSE describe different aspects of estimator quality; standard error describes the variation of a statistic across samples. Confidence intervals, prediction intervals, bootstrap, and Bayesian credible intervals answer different questions and must be interpreted within their proper frameworks. When a result is computed from multiple measurements, covariances and the sensitivity of the transformation function determine how uncertainty propagates; the delta method or Monte Carlo can assist with this. A reliable analysis must examine sampling design, measurement error, missing data, model assumptions, and numerical conditioning, and then report both the estimate and the limitations of the conclusion.
