# Monte Carlo methods and estimator uncertainty

## 1. Idea of the Monte Carlo method

The Monte Carlo method uses random sampling to approximate a quantity that is difficult to compute directly. Instead of enumerating all cases or evaluating a complex integral, we generate many samples from a specified distribution, evaluate the target quantity on each sample, and take the average.

This method appears in many computer science problems:

- Estimating the probability that a system fails when many random conditions are present.
- Approximating multidimensional integrals in simulations.
- Evaluating the reliability of an algorithm on random inputs.
- Estimating the expected value of cost, latency, or resource consumption.
- Simulating systems with many uncertain input variables.

A Monte Carlo result needs more than just a single estimated number. We also need to assess sampling variability and answer the question: if a different sample set were drawn, how much could the result change?

This lesson presents how to construct Monte Carlo estimators, compute variance and standard error, form confidence intervals, choose sample sizes, and reduce variance. These tools help distinguish computational accuracy from the inherent uncertainty of the model.

## 2. Estimating an expectation using a sample mean

Suppose \(X\) is a random variable with distribution \(P\), and the quantity to compute is

\[
\theta=E[g(X)],
\]

where \(g\) is a function with finite expectation.

We generate \(N\) independent and identically distributed (i.i.d.) samples:

\[
X_1,X_2,\ldots,X_N\sim P.
\]

For each sample, compute \(Y_i=g(X_i)\). The Monte Carlo estimator of \(\theta\) is the sample mean:

\[
\boxed{
\hat\theta_N=\frac1N\sum_{i=1}^{N}g(X_i)
=\frac1N\sum_{i=1}^{N}Y_i.
}
\]

If the samples are drawn properly from \(P\), identically distributed, and \(E[|g(X)|]\) is finite, then

\[
E[\hat\theta_N]=\theta.
\]

Thus, this estimator is unbiased: its average over many repeated experiments equals the quantity being estimated.

If \(Y=g(X)\) has finite variance \(\sigma^2\) and the samples are independent, we have

\[
\boxed{
\operatorname{Var}(\hat\theta_N)=\frac{\sigma^2}{N}.
}
\]

Variance decreases inversely proportional to the number of samples. The standard deviation of the estimator, also called the theoretical standard error, is

\[
\boxed{
\operatorname{SE}(\hat\theta_N)=\frac{\sigma}{\sqrt N}.
}
\]

In practice, \(\sigma\) is usually unknown. We use the sample variance to estimate it.

## 3. Law of large numbers and central limit theorem

Two probability results explain why Monte Carlo works and why uncertainty intervals can be constructed.

### 3.1. Law of large numbers

For independent and identically distributed variables \(Y_i=g(X_i)\) with finite expectation, the law of large numbers states

\[
\boxed{
\hat\theta_N\xrightarrow{P}\theta
\quad\text{as }N\to\infty.
}
\]

In other words, as the number of samples increases, the sample mean approaches the true expectation in probability. This is the basis for using the sample mean as an estimator.

The law of large numbers does not say that every increase in sample count decreases the error monotonically. A new sample can temporarily push the estimate farther from the true value; what is guaranteed is the convergence trend as sample size grows.

### 3.2. Central limit theorem

If \(Y_i\) are i.i.d. with finite variance \(\sigma^2>0\), the central limit theorem states

\[
\boxed{
\sqrt N\,
\frac{\hat\theta_N-\theta}{\sigma}
\xrightarrow{d}N(0,1).
}
\]

For sufficiently large \(N\), the distribution of the estimation error is approximated by a normal distribution:

\[
\hat\theta_N\approx
N\left(\theta,\frac{\sigma^2}{N}\right).
\]

This result forms the basis for standard errors and approximate confidence intervals. The quality of the approximation depends on the distribution of \(Y\), the sample size, and the degree of heavy tails or skewness of the distribution.

The law of large numbers concerns convergence of the estimator; the central limit theorem describes the approximate shape of the error when the sample size is large. The two results play different roles.

## 4. Estimating variance and standard error from data

Once we have the values \(Y_1,\ldots,Y_N\), compute the mean:

\[
\bar Y=\frac1N\sum_{i=1}^{N}Y_i.
\]

The unbiased sample variance is

\[
\boxed{
s^2=
\frac1{N-1}\sum_{i=1}^{N}(Y_i-\bar Y)^2.
}
\]

The sample standard deviation \(s=\sqrt{s^2}\) estimates the spread of a single observation \(Y_i\). The estimated standard error of the sample mean is

\[
\boxed{
\widehat{\operatorname{SE}}(\bar Y)
=\frac{s}{\sqrt N}.
}
\]

One must distinguish:

- **Standard deviation \(s\):** variability of individual \(Y_i\) values.
- **Standard error \(s/\sqrt N\):** expected variability of the sample mean across repeated sampling runs.

Increasing the number of samples reduces the standard error by \(1/\sqrt N\), even though the standard deviation of individual observations does not necessarily decrease.

If \(N=1\), sample variance cannot be estimated by the formula above because there is not enough data to measure dispersion.

## 5. Confidence intervals for Monte Carlo estimators

A point estimate does not indicate uncertainty. We usually also report a confidence interval (CI).

With independent samples, finite variance, and sufficiently large sample size, an approximate \(100(1-\alpha)\%\) confidence interval for \(\theta\) is

\[
\boxed{
\bar Y\pm z_{1-\alpha/2}\frac{s}{\sqrt N}.
}
\]

Where \(z_{1-\alpha/2}\) is a quantile of the standard normal distribution. At the 95% confidence level:

\[
z_{0.975}\approx1.96.
\]

Hence,

\[
\boxed{
CI_{95\%}\approx
\left[
\bar Y-1.96\frac{s}{\sqrt N},
\bar Y+1.96\frac{s}{\sqrt N}
\right].
}
\]

This is an approximate confidence interval based on the central limit theorem, not an exact guarantee for every sample size and every distribution.

If the observations \(Y_i\) are independent and normally distributed with unknown variance, Student's t-distribution can be used:

\[
\bar Y\pm t_{N-1,1-\alpha/2}\frac{s}{\sqrt N}.
\]

For non-normal Monte Carlo samples, the \(t\)-interval is often used as an approximation when appropriate conditions are met; one should not assume it is exact for every small sample.

### 5.1. Proper interpretation of confidence intervals

A 95% confidence interval under the frequentist interpretation means: if the entire sampling and interval-construction procedure were repeated very many times under the same conditions, about 95% of the generated intervals would contain the true parameter.

Once a specific interval has been computed, it should not be interpreted as meaning the fixed parameter has a 95% probability of lying in that interval. Making direct probability statements about a parameter is the interpretation of a Bayesian credible interval, which requires a prior and posterior model.

### 5.2. When might normal intervals be inappropriate?

Normal intervals can be unreliable when:

- The sample size is too small and the distribution of \(Y\) is strongly skewed.
- The distribution has very heavy tails or infinite variance.
- Data is correlated yet the standard error formula for independent samples is used.
- The quantity being estimated is bounded, such as a probability in \([0,1]\), yet the normal interval extends outside that domain.

For estimating a binomial proportion with small sample sizes or proportions near 0 or 1, the Wald interval \(\hat p\pm1.96\,\widehat{SE}\) can have poor coverage. Wilson intervals or exact binomial intervals can be used instead.

## 6. Example: estimating the failure probability of a service

Suppose each independent request has failure probability \(p\). We send \(N=1000\) test requests and observe 327 failed requests.

Set

\[
X_i=
\begin{cases}
1,&\text{if request }i\text{ fails},\\
0,&\text{if request }i\text{ succeeds}.
\end{cases}
\]

Then \(X_i\) follows a Bernoulli distribution with expectation \(p\). The estimated failure probability is

\[
\hat p=\bar X=\frac{327}{1000}=0.327.
\]

The plug-in standard error is estimated by

\[
\widehat{SE}(\hat p)
=\sqrt{\frac{\hat p(1-\hat p)}{N}}
=\sqrt{\frac{0.327\cdot0.673}{1000}}
\approx0.01483.
\]

Approximate 95% normal confidence interval:

\[
0.327\pm1.96(0.01483).
\]

It follows that:

\[
\boxed{CI_{95\%}\approx[0.298,\ 0.356].}
\]

We report an estimated failure rate of about 32.7%, with an approximate confidence interval from 29.8% to 35.6%.

This result relies on the assumption that requests are independent and have the same failure probability. If requests arrive in bursts, share the same software version, or depend on system load, the standard error above can underestimate uncertainty.

## 7. Estimating integrals using Monte Carlo

An important application is approximating definite integrals. Suppose we need to compute

\[
I=\int_a^b f(x)\,dx.
\]

Draw \(U\) uniformly distributed on \([a,b]\). The density of \(U\) equals \(1/(b-a)\), so

\[
E[f(U)]
=\frac1{b-a}\int_a^b f(x)\,dx.
\]

Hence,

\[
\boxed{I=(b-a)E[f(U)].}
\]

Generating independent samples \(U_1,\ldots,U_N\sim\operatorname{Uniform}(a,b)\), we have the estimator:

\[
\boxed{
\hat I_N=
\frac{b-a}{N}\sum_{i=1}^{N}f(U_i).
}
\]

Setting \(Y_i=f(U_i)\), the estimated standard error of the integral is

\[
\boxed{
\widehat{SE}(\hat I_N)
=(b-a)\frac{s_Y}{\sqrt N}.
}
\]

Therefore, a confidence interval for \(I\) can be constructed by multiplying the standard error of the sample mean by \(b-a\).

### 7.1. Multidimensional integrals

For a box domain \(D=\prod_{j=1}^{d}[a_j,b_j]\), the volume of the domain is

\[
V_D=\prod_{j=1}^{d}(b_j-a_j).
\]

If \(U\) is uniformly distributed on \(D\), we have

\[
\int_D f(x)\,dx=V_D E[f(U)].
\]

Monte Carlo estimator:

\[
\boxed{
\hat I_N=\frac{V_D}{N}\sum_{i=1}^{N}f(U_i).
}
\]

This is one reason Monte Carlo is useful in multidimensional integration: the convergence rate in standard error typically has the form \(O(N^{-1/2})\), not depending directly on dimension in the same way that uniform grids suffer rapid point explosion as dimension grows. The variance constant can still grow sharply depending on the problem, so Monte Carlo is not automatically fast for every multidimensional integral.

## 8. Example: approximating \(\pi\)

Consider the unit square \([0,1]\times[0,1]\) and a quarter circle of radius 1 inside the square. The area of the quarter circle is \(\pi/4\), while the area of the square is 1.

Generate points \((X_i,Y_i)\) independently and uniformly in the square. Define the indicator variable:

\[
Z_i=
\begin{cases}
1,&X_i^2+Y_i^2\le1,\\
0,&X_i^2+Y_i^2>1.
\end{cases}
\]

The probability that a point falls inside the quarter circle is

\[
p=P(Z_i=1)=\frac{\pi}{4}.
\]

Hence,

\[
\boxed{
\hat\pi=4\bar Z
=\frac4N\sum_{i=1}^{N}Z_i.
}
\]

Suppose we draw \(N=10000\) points and 7854 points fall inside the quarter circle. Then:

\[
\bar Z=0.7854,\qquad
\hat\pi=4(0.7854)=3.1416.
\]

Since \(Z_i\) is a Bernoulli variable, the estimated standard error of \(\hat\pi\) is

\[
\widehat{SE}(\hat\pi)
\approx4\sqrt{\frac{\bar Z(1-\bar Z)}{N}}
\approx0.0164.
\]

Approximate 95% normal confidence interval:

\[
3.1416\pm1.96(0.0164)
\approx[3.1094,\ 3.1738].
\]

The true value of \(\pi\) lies within this interval. In another run, the number of points falling inside the quarter circle will vary, so both the estimate and confidence interval will change.

This example shows how Monte Carlo turns an area problem into a probability estimation problem. Standard error helps quantify variability due to a finite number of sample points.

## 9. Sample size required to achieve desired accuracy

With independent samples having standard deviation \(\sigma\), the standard error of the mean is

\[
SE=\frac{\sigma}{\sqrt N}.
\]

To cut the standard error in half, the number of samples must be increased fourfold:

\[
\frac{\sigma}{\sqrt{4N}}
=\frac12\frac{\sigma}{\sqrt N}.
\]

In general, to reduce standard error by a factor \(c>1\), the number of samples must be multiplied by \(c^2\). This is a key characteristic of Monte Carlo: accuracy improves with the square root of the sample count.

If we want the half-width of the approximate confidence interval not to exceed \(\varepsilon\), we need

\[
z_{1-\alpha/2}\frac{\sigma}{\sqrt N}
\le\varepsilon.
\]

Solving for \(N\):

\[
\boxed{
N\ge
\left(\frac{z_{1-\alpha/2}\sigma}{\varepsilon}\right)^2.
}
\]

Because \(\sigma\) is usually unknown, a pilot run of initial samples can be executed to estimate the standard deviation, and then the planned sample size computed. The standard error must be updated once additional data is collected.

### 9.1. Sample size for estimating proportions

For a Bernoulli variable, the variance is \(p(1-p)\le1/4\). Therefore, for the half-width of the normal interval to be at most \(\varepsilon\), a conservative sample size is

\[
\boxed{
N\ge\frac{z_{1-\alpha/2}^2}{4\varepsilon^2}.
}
\]

For example, with 95% confidence and target absolute margin 0.02:

\[
N\ge\frac{1.96^2}{4(0.02)^2}
=\frac{3.8416}{0.0016}
=2401.
\]

This is a conservative sample size based on the worst-case Bernoulli variance. If a reliable initial estimate of \(p\) is available, \(p(1-p)\) can be used for less conservative planning.

## 10. Variance reduction to improve accuracy

Increasing sample size reduces standard error by \(1/\sqrt N\), but can be computationally expensive. **Variance reduction** seeks to construct an estimator with the same target expectation yet smaller variability.

### 10.1. Stratified sampling

Partition the sampling domain into strata \(D_1,\ldots,D_H\). Let \(W_h\) be the probability weight or volume weight of stratum \(h\), with \(\sum_h W_h=1\).

Within stratum \(h\), draw \(n_h\) samples and compute the mean \(\bar Y_h\). Combined estimator:

\[
\boxed{
\hat\theta_{\mathrm{strat}}
=\sum_{h=1}^{H}W_h\bar Y_h.
}
\]

If sampling is independent across strata, the estimator variance is

\[
\operatorname{Var}(\hat\theta_{\mathrm{strat}})
=\sum_{h=1}^{H}W_h^2\frac{\sigma_h^2}{n_h}.
\]

Stratification can reduce variance when samples within the same stratum are relatively homogeneous and different strata have different means. How strata are divided and sample counts allocated should be based on the problem's structure.

### 10.2. Antithetic variates

If \(U\sim\operatorname{Uniform}(0,1)\), the pair \(U\) and \(1-U\) share the same marginal distribution. One can use the pair average:

\[
Y_{\mathrm{pair}}
=\frac{g(U)+g(1-U)}2.
\]

If the two values in the pair have negative covariance, the variance of the pair average can be smaller than the variance when using two independent samples. This method is often helpful for functions with an appropriate monotonic relationship, though not every function produces negative correlation.

### 10.3. Control variates

Suppose we need to estimate \(\theta=E[Y]\), while having a variable \(C\) correlated with \(Y\) whose exact expectation \(\mu_C=E[C]\) is known.

With coefficient \(\beta\), form a new variable:

\[
Y_{\mathrm{cv}}=Y-\beta(C-\mu_C).
\]

Since \(E[C-\mu_C]=0\),

\[
E[Y_{\mathrm{cv}}]=E[Y]=\theta.
\]

Hence, the mean of \(Y_{\mathrm{cv}}\) remains an unbiased estimator of \(\theta\). The variance-optimal coefficient is

\[
\boxed{
\beta^*=\frac{\operatorname{Cov}(Y,C)}
{\operatorname{Var}(C)}
}
\]

when \(\operatorname{Var}(C)>0\). If \(C\) is strongly correlated with \(Y\), control variates can significantly reduce variance.

### 10.4. Importance sampling

Sometimes the target distribution \(p(x)\) rarely generates regions that contribute heavily to the expectation. We can sample from another distribution \(q(x)\) that is easier to sample from and adjust with weights:

\[
\theta=E_p[g(X)]
=\int g(x)p(x)\,dx
=E_q\left[g(X)\frac{p(X)}{q(X)}\right].
\]

With \(X_i\sim q\), the estimator is

\[
\boxed{
\hat\theta_{\mathrm{IS}}
=\frac1N\sum_{i=1}^{N}
g(X_i)\frac{p(X_i)}{q(X_i)}.
}
\]

The support condition is critical: \(q(x)\) must be positive everywhere that \(g(x)p(x)\) can make a nonzero contribution. If the weight \(p(x)/q(x)\) is too large or varies wildly, variance can become very high. Choosing a good \(q\) is the hardest part of importance sampling.

## 11. Correlated samples and Markov simulation

The basic formulas above assume independent samples. Some simulation methods, especially Markov chain Monte Carlo (MCMC), generate a sequence of dependent samples:

\[
X_1,X_2,\ldots,X_N.
\]

When samples have positive correlation, the variance of the mean is usually larger than the \(\sigma^2/N\) formula for independent samples. Directly using \(s/\sqrt N\) can underestimate standard error.

For a stationary sequence with autocorrelation \(\rho_k\) at lag \(k\), under appropriate conditions, the asymptotic variance of the mean has the form

\[
\operatorname{Var}(\bar Y)
\approx\frac{\sigma^2}{N}
\left(1+2\sum_{k=1}^{\infty}\rho_k\right).
\]

Set

\[
\tau_{\mathrm{int}}
=1+2\sum_{k=1}^{\infty}\rho_k,
\]

giving the approximate effective sample size

\[
\boxed{
N_{\mathrm{eff}}\approx\frac{N}{\tau_{\mathrm{int}}}.
}
\]

If autocorrelation is positive, \(N_{\mathrm{eff}}\) is usually smaller than \(N\): one thousand correlated samples may contain an amount of information equivalent to fewer than one thousand independent samples.

In MCMC practice, standard errors can be estimated using batch means, spectral estimation, or chain diagnostic tools. Convergence and autocorrelation should be checked before interpreting uncertainty intervals.

## 12. Distinguishing sampling error from other sources of uncertainty

Monte Carlo standard error measures only variability due to finite sample count, given that the model and sampling procedure are fixed.

In a real system, other sources of error exist:

- **Model error:** the assumed distribution does not accurately describe the real system.
- **Input parameter error:** model parameters are estimated from uncertain data.
- **Measurement error:** input data contains noise or bias.
- **Arithmetic error:** rounding, overflow, or inaccurate computational algorithms.
- **Discretization error:** replacing a continuous model with a finite grid or time step.

Increasing the number of Monte Carlo samples only reduces sampling error within the chosen model. It does not automatically fix a wrong model or biased input data.

For example, if a model assumes independent requests yet in reality failures occur in bursts due to an auxiliary service outage, a confidence interval based on the independence assumption can be too narrow. Drawing more requests under the same flawed mechanism does not resolve that issue.

A good report should clearly state what kind of error the uncertainty interval measures and what assumptions are used.

## 13. Reproducibility and checking a Monte Carlo simulation

Simulations typically use a pseudorandom number generator. The generator produces a deterministic sequence from an initial state, commonly called a seed. The same algorithm, same seed, and same call order will usually reproduce the same sequence of numbers.

A seed helps reproduce results for debugging and comparing program versions. However, fixing a seed does not prove that the samples follow the correct distribution or are statistically independent.

A reliable simulation workflow should:

1. Clearly specify the target distribution and quantity to estimate.
2. Select an appropriate number generator and record the seed along with configuration.
3. Generate samples following the exact probabilistic mechanism of the model.
4. Compute the estimate, sample variance, and standard error.
5. Check sensitivity using multiple seeds or multiple independent runs when appropriate.
6. Evaluate whether the result stabilizes as sample count grows.
7. Save the sample count, seed, sampling algorithm, and model assumptions.

When comparing two simulation algorithms, use the same test conditions and equivalent sampling schemes. If runs deliberately use common random numbers, analyze the error of the difference between the two results rather than treating the two means as independent samples.

## 14. Practical workflow for uncertainty assessment

A basic workflow for a Monte Carlo problem can include:

1. **Identify the quantity:** write clearly \(\theta=E[g(X)]\), the probability to estimate, or the integral to compute.
2. **Specify the distribution:** state the sampling distribution and assumptions of independence, identical distribution, or dependence structure.
3. **Generate samples:** draw \(N\) observations from the proper distribution.
4. **Evaluate on each sample:** compute \(Y_i=g(X_i)\) or indicator variables for events.
5. **Compute the estimate:** take the mean or apply appropriate weights.
6. **Estimate variance:** compute \(s^2\) from the transformed values.
7. **Compute standard error:** use \(s/\sqrt N\) if samples are independent; use an appropriate method if correlated.
8. **Construct uncertainty interval:** choose normal, Student's t, Wilson, exact, or another interval method according to distribution and sample size.
9. **Evaluate accuracy:** compare the half-width of the interval with the target error.
10. **Check the model:** examine sources of bias, correlation, heavy tails, and reproducibility.
11. **Report:** state the estimate, standard error, confidence interval, sample count, and key assumptions.

Do not report merely a long decimal number. The number of displayed digits should match the standard error and confidence interval.

## 15. Common misconceptions

- **Assuming Monte Carlo results are exact:** the result is an estimate with sampling error.
- **Confusing standard deviation with standard error:** standard deviation describes variation of observations; standard error describes variation of the estimator.
- **Assuming doubling sample size halves the error:** standard error decreases with the square root; sample size must be quadrupled to halve it.
- **Assuming the estimate must approach monotonically:** individual additional samples can temporarily increase the error.
- **Misinterpreting a 95% confidence interval:** the 95% level refers to the coverage of the procedure across repeated runs.
- **Using independence formulas for correlated samples:** autocorrelation alters the variance of the mean.
- **Assuming a fixed seed guarantees a correct simulation:** a seed only supports reproducing a pseudorandom sequence.
- **Using Wald intervals for proportions in every case:** small samples or proportions near boundaries may need Wilson or exact intervals.
- **Assuming increasing sample size fixes model error:** Monte Carlo reduces only sampling error, not wrong assumptions.
- **Using importance sampling while ignoring the support condition:** the sampling distribution must cover every region contributing to the target expectation.

## 16. Self-check exercises

**Exercise 1.** Let \(Y_i=g(X_i)\) be independent and identically distributed variables with expectation \(\theta\) and variance \(\sigma^2\). Write the Monte Carlo estimator of \(\theta\), its variance, and its standard error.

**Exercise 2.** If the current standard error is 0.04, by what factor must the sample count be increased so that the expected standard error becomes 0.01?

**Exercise 3.** A Bernoulli simulation has 2000 trials and observes 120 successes. Compute the estimated success proportion and plug-in standard error.

**Exercise 4.** Why can a Monte Carlo confidence interval based on normal approximation be unreliable when the sample size is small and the distribution is strongly skewed?

**Exercise 5.** Write the formula for estimating \(\int_a^b f(x)\,dx\) using uniform samples on \([a,b]\), along with its estimated standard error.

**Exercise 6.** An MCMC simulation produces 10,000 samples yet has strong positive autocorrelation. Why should the standard error not be assumed to be \(s/\sqrt{10000}\)?

**Exercise 7.** Explain the difference between Monte Carlo sampling error and model error.

**Exercise 8.** State the support condition required when using importance sampling from distribution \(q\) to estimate an expectation under distribution \(p\).

**Check answers:**

- Exercise 1:

\[
\hat\theta_N=\frac1N\sum_{i=1}^{N}Y_i,
\qquad
\operatorname{Var}(\hat\theta_N)=\frac{\sigma^2}{N},
\]

\[
s^2=\frac1{N-1}\sum_{i=1}^{N}(Y_i-\bar Y)^2,
\qquad
\widehat{SE}(\hat\theta_N)=\frac{s}{\sqrt N}.
\]

- Exercise 2: The standard error needs to decrease by a factor of 4. Since \(SE\propto1/\sqrt N\), the sample count needs to increase by \(4^2=16\) times.

- Exercise 3:

\[
\hat p=\frac{120}{2000}=0.06,
\]

\[
\widehat{SE}(\hat p)
=\sqrt{\frac{0.06(1-0.06)}{2000}}
\approx0.00531.
\]

- Exercise 4: The central limit theorem is an asymptotic result. When sample size is small, the distribution of the mean may not yet be close to normal; heavy tails or strong skewness make normal intervals have coverage different from the nominal level.

- Exercise 5: With independent uniform \(U_i\) on \([a,b]\),

\[
\hat I_N=\frac{b-a}{N}\sum_{i=1}^{N}f(U_i).
\]

If \(s_f\) is the sample standard deviation of the values \(f(U_i)\), then

\[
\widehat{SE}(\hat I_N)
=(b-a)\frac{s_f}{\sqrt N}.
\]

- Exercise 6: Correlated samples do not carry the same amount of information as the same number of independent samples. Autocorrelation makes the variance of the mean depend on lag correlation coefficients; one must estimate the effective sample size or use standard error methods for dependent chains.

- Exercise 7: Sampling error is the fluctuation due to using only finitely many samples instead of the full distribution in the model. Model error arises when the assumed distribution or relationship does not accurately describe the real system. Increasing sample size reduces sampling error but does not automatically eliminate model error.

- Exercise 8: We must have \(q(x)>0\) everywhere that \(g(x)p(x)\) can be nonzero, so that the weight ratio \(p(x)/q(x)\) is well-defined over the entire contributing region of the expectation.

Monte Carlo turns expectations, probabilities, and integrals into sample means computable by simulation. The law of large numbers explains convergence, the central limit theorem supports assessing standard errors and confidence intervals, and variance reduction techniques help use computational budgets more efficiently. A reliable result should report both the estimate and its uncertainty, while distinguishing sampling error from discrepancies caused by the model and input data.
