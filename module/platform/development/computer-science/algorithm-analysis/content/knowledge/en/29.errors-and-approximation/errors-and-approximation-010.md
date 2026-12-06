# Confidence probability, estimation error, and sampling cost

Many randomized algorithms do not promise that every run returns an exact result. Instead, they provide a probabilistic guarantee: the result is correct with probability at least \(1-\delta\), or an estimate lies within \(\varepsilon\) of the true value with probability at least \(1-\delta\).

Two commonly used parameters are:

- \(\varepsilon\): the acceptable error level.
- \(\delta\): the maximum failure probability.

A typical guarantee statement has the form:

\[
P\left(|\widehat{\theta}-\theta|\le\varepsilon\right)
\ge 1-\delta,
\]

where \(\theta\) is the unknown target quantity and \(\widehat{\theta}\) is an estimate computed from a random sample.

To achieve this guarantee, one must choose the right sampling method, number of samples, and computation method. In many cases, error decreases as the square root of sample size: halving the error requires about four times as many samples. To make failure probability smaller, sample count typically grows as \(\log(1/\delta)\). Thus, accuracy, confidence, and computational cost always trade off against each other.

This lesson distinguishes the correctness probability of Monte Carlo algorithms from statistical uncertainty due to sampling; presents bias, variance, mean squared error, absolute error, and relative error; develops Hoeffding, Chebyshev, and normal approximation bounds; computes sample size in terms of \(\varepsilon,\delta\); and examines confidence amplification, rare events, stratified sampling, importance sampling, and execution cost.

This lesson belongs to the **Error and Approximation** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Therefore, when designing an estimator, one must clearly state the target quantity, sampling model, independence assumptions, error level, failure probability, and total sampling, computation, memory, and I/O costs. There are no additional notes for this lesson.

## 1. Target quantity and estimator

An estimation problem begins by identifying the quantity to measure.

Let \(\theta\) be the target parameter. This value could be:

- The proportion of defective records in a dataset.
- The mean value of a variable.
- The probability a query times out.
- The number of distinct elements in a data stream.
- The total weight of edges satisfying a condition.
- The fraction of users completing an action.
- The value of a sum or integral too large to compute exactly.

We observe random samples \(X_1,\ldots,X_m\), then compute an estimate:

\[
\widehat{\theta}=g(X_1,\ldots,X_m).
\]

\(m\) is the sample size. The result \(\widehat{\theta}\) varies with the chosen sample, so it is a random variable.

### 1.1. Unbiased estimator

An estimator is called unbiased if:

\[
E[\widehat{\theta}]=\theta.
\]

This says that on average over many samplings, the estimate equals the true value. It does not mean each individual sample yields the exact result.

For example, if \(X_i\) is a Bernoulli variable taking 1 when a record is defective and 0 otherwise, the sample proportion:

\[
\widehat p=\frac1m\sum_{i=1}^{m}X_i
\]

is an unbiased estimator of the defect rate \(p\), when samples are drawn from the same distribution as the population.

### 1.2. Bias

Bias is:

\[
Bias(\widehat{\theta})
=
E[\widehat{\theta}]-\theta.
\]

Nonzero bias can arise from:

- Non-representative sample selection.
- Omitting a group of subjects.
- Data truncation/censoring at thresholds.
- Measuring instruments rounding or saturating.
- Estimators intentionally designed to reduce variance.
- Using a model that does not match the true distribution.

Increasing sample size does not automatically eliminate systematic bias. If all samples are drawn from a biased source, the estimate may converge to the wrong value.

### 1.3. Variance

Variance measures the spread of an estimator around its expectation:

\[
Var(\widehat{\theta})
=
E\left[
(\widehat{\theta}-E[\widehat{\theta}])^2
\right].
\]

Small variance means repeated samplings give more consistent results. It does not detect bias if all runs are shifted in the same direction.

### 1.4. Mean squared error

Mean squared error (MSE) combines bias and variance:

\[
MSE(\widehat{\theta})
=
E[(\widehat{\theta}-\theta)^2]
=
Var(\widehat{\theta})+Bias(\widehat{\theta})^2.
\]

This identity shows that an estimator with low variance can still be poor if bias is large. When comparing two estimators, do not look only at spread.

## 2. Absolute error and relative error

An approximate result needs to specify clearly what counts as close enough to the true value.

### 2.1. Absolute error

Absolute error is:

\[
e_{\mathrm{abs}}=|\widehat{\theta}-\theta|.
\]

An absolute error guarantee \(\varepsilon\) has the form:

\[
P(|\widehat{\theta}-\theta|\le\varepsilon)
\ge1-\delta.
\]

For example, if the true error rate is \(0.08\), an estimate of \(0.075\) has absolute error \(0.005\).

Absolute error is suitable when the quantity has a fixed scale or when a difference of a specific amount is meaningful.

### 2.2. Relative error

When \(\theta\ne0\), relative error is:

\[
e_{\mathrm{rel}}
=
\frac{|\widehat{\theta}-\theta|}{|\theta|}.
\]

A relative error guarantee \(\varepsilon\) has the form:

\[
P\left(
|\widehat{\theta}-\theta|
\le\varepsilon|\theta|
\right)
\ge1-\delta.
\]

Relative error is suitable when the magnitude of the quantity varies across many orders of magnitude. A deviation of 1 unit can be huge if the true value is 2, yet negligible if the true value is one million.

### 2.3. When the true value is near 0

Relative error is unstable when \(\theta\) equals or approaches 0. In that case, use:

- Absolute error.
- Mixed error \(\varepsilon_{\mathrm{abs}}+\varepsilon_{\mathrm{rel}}|\theta|\).
- A separate metric tailored to the application.

Do not divide by a near-zero value and interpret a huge ratio as the sole quality indicator.

### 2.4. One-sided error

Some applications only care that the estimate is not lower than the true value, or does not exceed the true value. For example, a safe capacity estimator might need an upper bound with high probability.

A one-sided statement has the form:

\[
P(\widehat{\theta}\ge\theta)\ge1-\delta.
\]

One must specify the allowed error direction. A two-sided confidence interval does not automatically substitute for a one-sided bound requirement.

## 3. Correctness probability of Monte Carlo algorithms

Monte Carlo algorithms use randomness and may answer incorrectly with bounded probability.

For decision problems, the algorithm takes input \(x\) and returns YES or NO. A two-sided guarantee may be:

\[
P(A(x)\ne f(x))\le\delta
\]

for every valid input \(x\).

### 3.1. One-sided error

An algorithm has one-sided error if one type of answer is always exact, while the other type may be wrong.

For example:

- If the algorithm returns YES, the answer is definitely YES.
- If the algorithm returns NO, it could be a true NO or a false negative.

This error type is often convenient when repeating the algorithm to reduce miss probability.

### 3.2. Two-sided error

An algorithm has two-sided error if both false positives and false negatives can occur, yet total error probability is bounded.

For example, a randomized test may return a wrong YES or a wrong NO, each with controlled probability.

### 3.3. Monte Carlo and Las Vegas

| Algorithm type | Correctness | Runtime |
|---|---|---|
| Monte Carlo | Bounded error probability | Usually has a deterministic time bound |
| Las Vegas | Always correct | Runtime is a random variable, usually analyzed in expectation |

With Monte Carlo, we control the probability of returning a wrong answer. With Las Vegas, we control expected runtime or tail latency probability, while the returned result is always correct.

### 3.4. Error probability differs from estimation error

The following two statements are not the same:

\[
P(A(x)=f(x))\ge0.99
\]

and:

\[
P(|\widehat{\theta}-\theta|\le0.01)\ge0.99.
\]

The first statement says the algorithm returns the exact discrete answer. The second statement says a numerical estimated value is close to the true value. An algorithm can return the right decision yet a poor numerical estimate, or vice versa depending on how outputs are defined.

## 4. Uncertainty from sampling

When estimating from a subset, we do not observe the entire population. Error arises because the sample represents only part of the data.

Suppose \(X_1,\ldots,X_m\) are independent and identically distributed with mean \(\mu\) and variance \(\sigma^2\). The sample mean is:

\[
\overline X=\frac1m\sum_{i=1}^{m}X_i.
\]

Then:

\[
E[\overline X]=\mu,
\qquad
Var(\overline X)=\frac{\sigma^2}{m}.
\]

The standard deviation of the sample mean is:

\[
SE(\overline X)=\frac{\sigma}{\sqrt m}.
\]

\(SE\) is called the standard error.

### 4.1. Square-root law

To cut standard error in half, sample size must increase fourfold:

\[
\frac{\sigma}{\sqrt{4m}}
=
\frac12\frac{\sigma}{\sqrt m}.
\]

To cut standard error to one-tenth, about 100 times as many samples are needed.

This is why increasing accuracy usually gets expensive faster than linear intuition suggests.

### 4.2. Independence is a crucial assumption

The variance formula \(\sigma^2/m\) relies on independent samples. If samples are positively correlated, the variance of the mean can be larger.

For example, taking 10,000 consecutive records during a low-load period is not equivalent to taking 10,000 records spread evenly across the whole day if load is periodic.

### 4.3. Representative samples

A large sample selected poorly can still lead to wrong conclusions. Common sources of bias:

- Sampling data from only one server.
- Sampling only active users.
- Dropping failed or timed-out requests.
- Sampling during off-peak hours.
- Picking only easily accessible records.
- Excluding rare tenants or regions.

Sample size addresses random noise; sampling design addresses representativeness.

## 5. Hoeffding bound for bounded variables

Hoeffding provides a probabilistic bound without needing to know the exact distribution, provided samples are independent and bounded.

Suppose \(X_1,\ldots,X_m\) are independent, with:

\[
a\le X_i\le b.
\]

Set:

\[
\overline X=\frac1m\sum_{i=1}^{m}X_i,
\qquad
\mu=E[X_i].
\]

Then:

\[
P(|\overline X-\mu|\ge\varepsilon)
\le
2\exp\left(
-\frac{2m\varepsilon^2}{(b-a)^2}
\right).
\]

This is a two-sided bound.

### 5.1. Choosing sample size

To keep the probability of error exceeding \(\varepsilon\) at most \(\delta\), set:

\[
2\exp\left(
-\frac{2m\varepsilon^2}{(b-a)^2}
\right)
\le\delta.
\]

Take logarithms and solve for \(m\):

\[
\boxed{
m\ge
\frac{(b-a)^2}{2\varepsilon^2}
\ln\frac2\delta
}
\]

The formula shows:

- \(m\) is proportional to \(1/\varepsilon^2\).
- \(m\) grows as \(\ln(1/\delta)\).
- The wider the value range \(b-a\), the more samples are needed.

### 5.2. Score estimation example

Suppose each transaction score lies in \([0,100]\). We want to estimate the average score with absolute error at most 2 points, and failure probability at most 5%.

We have:

\[
a=0,\quad b=100,\quad
\varepsilon=2,\quad\delta=0.05.
\]

Therefore:

\[
m\ge
\frac{100^2}{2\cdot2^2}
\ln\frac2{0.05}.
\]

\[
m\ge1250\ln40\approx4611.1.
\]

Choose at least 4612 samples according to Hoeffding's bound.

This is a guaranteed sample size under independence and boundedness conditions. If scores are correlated by user or time, the model must be adjusted.

### 5.3. Hoeffding bounds can be conservative

Hoeffding uses only the limits \(a,b\), without exploiting actual variance. If data concentrates within a narrow region, this bound may demand more samples than necessary.

Bernstein or empirical Bernstein bounds can be used when variance information and suitable conditions are available.

## 6. Chebyshev bound when variance is known

Chebyshev provides a general bound based on finite variance.

For a random variable \(Y\) with mean \(\mu\) and variance \(\sigma^2\):

\[
P(|Y-\mu|\ge\varepsilon)
\le
\frac{\sigma^2}{\varepsilon^2}.
\]

For the mean of \(m\) independent samples with the same variance \(\sigma^2\):

\[
Var(\overline X)=\frac{\sigma^2}{m}.
\]

Therefore:

\[
P(|\overline X-\mu|\ge\varepsilon)
\le
\frac{\sigma^2}{m\varepsilon^2}.
\]

To keep the probability of error exceeding \(\varepsilon\) at most \(\delta\), it suffices to choose:

\[
\boxed{
m\ge\frac{\sigma^2}{\delta\varepsilon^2}
}
\]

### 6.1. Comparison with Hoeffding

- Chebyshev only requires finite variance.
- Hoeffding requires bounded variables but does not need to know variance.
- Chebyshev's bound typically decays as \(1/\delta\).
- Hoeffding's bound decays as \(\ln(1/\delta)\), usually much stronger when \(\delta\) is very small if boundedness holds.

### 6.2. Example

Suppose sample standard deviation is \(\sigma=10\), absolute error \(\varepsilon=1\) is needed, and failure probability is \(\delta=0.05\).

Chebyshev's bound requires:

\[
m\ge\frac{10^2}{0.05\cdot1^2}=2000.
\]

This bound is conservative yet requires no normality assumption.

### 6.3. Do not treat sample variance as if known exactly

In practice, \(\sigma^2\) is usually unknown and estimated from data. Directly substituting sample variance into a bound that assumes true variance is known can lose the probabilistic guarantee.

One must use a method that accounts for variance uncertainty or explicitly state that this is an empirical estimate, not a worst-case proof.

## 7. Normal approximation and confidence intervals

When sample size is sufficiently large and conditions of the central limit theorem hold, the distribution of the standardized sample mean is close to a normal distribution.

If samples are independent and identically distributed with mean \(\mu\) and finite variance \(\sigma^2\), then approximately:

\[
\frac{\overline X-\mu}{\sigma/\sqrt m}
\approx N(0,1).
\]

For a two-sided confidence level near 95%, the standard factor commonly used is about 1.96:

\[
\overline X\pm1.96\frac{\sigma}{\sqrt m}.
\]

If \(\sigma\) is unknown, sample standard deviation and the t-distribution can be used under appropriate conditions.

### 7.1. What does a confidence interval mean?

A 95% confidence interval is an interval-construction procedure such that if sampling and interval construction are repeated identically, about 95% of the generated intervals will contain the true parameter in the model.

In the frequentist interpretation, once a specific interval has been observed, the fixed parameter is not treated as a random variable having a 95% probability of lying inside that specific interval. Saying "we have 95% confidence in the procedure" is more accurate.

### 7.2. When is the normal approximation unreliable?

- Sample size is too small.
- The distribution is very heavy-tailed.
- Samples are strongly dependent.
- Extreme outliers exist.
- Data is censored or selectively filtered.
- The parameter lies near a boundary, such as a proportion near 0 or 1.

In these cases, one can use distribution-free bounds, bootstrap under appropriate assumptions, or specialized models.

### 7.3. Sample size from standard error

To ensure the half-width of an approximate confidence interval \(z_{\alpha/2}\sigma/\sqrt m\) does not exceed \(\varepsilon\), one can choose:

\[
m\ge
\left(
\frac{z_{\alpha/2}\sigma}{\varepsilon}
\right)^2.
\]

The formula requires a prior estimate of \(\sigma\), typically from a pilot study or historical data.

## 8. Estimating proportions with Bernoulli variables

One of the most common cases is estimating the rate at which an event occurs.

Each sample:

\[
X_i=
\begin{cases}
1,&\text{event occurs},\\
0,&\text{event does not occur}.
\end{cases}
\]

If \(P(X_i=1)=p\), then \(X_i\) is Bernoulli with:

\[
E[X_i]=p,\qquad Var(X_i)=p(1-p).
\]

Sample proportion estimator:

\[
\widehat p=\frac1m\sum_{i=1}^{m}X_i.
\]

### 8.1. Variance

With independent samples:

\[
Var(\widehat p)=\frac{p(1-p)}m.
\]

Standard error:

\[
SE(\widehat p)=\sqrt{\frac{p(1-p)}m}.
\]

Since \(p(1-p)\le1/4\), we have the bound:

\[
SE(\widehat p)\le\frac1{2\sqrt m}.
\]

### 8.2. Hoeffding bound

Since \(X_i\in[0,1]\):

\[
P(|\widehat p-p|\ge\varepsilon)
\le2e^{-2m\varepsilon^2}.
\]

Therefore it suffices to choose:

\[
\boxed{
m\ge\frac{\ln(2/\delta)}{2\varepsilon^2}
}
\]

This bound does not require knowing \(p\) beforehand.

### 8.3. Error rate example

To estimate an error rate with absolute error at most 0.02 and failure probability at most 0.05:

\[
m\ge
\frac{\ln(40)}{2(0.02)^2}
\approx4611.1.
\]

At least 4612 independent samples are needed under Hoeffding's bound.

### 8.4. Pseudocode

~~~text
ESTIMATE_RATE(stream, m):
    errors = 0

    repeat m times:
        record = draw_sample(stream)

        if is_error(record):
            errors = errors + 1

    return errors / m
~~~

The pseudocode only specifies the point estimator. To report a guarantee, clearly state the sampling method, independence assumption, \(m\), \(\varepsilon\), \(\delta\), and the bound used.

## 9. Relative error when proportions are small

A fixed absolute error may be insufficient when the true rate is very small.

For example, estimating an error rate \(p=0.001\) with absolute error \(0.01\) allows a result of 0.011, many times larger than the true value.

### 9.1. Sample size for relative error

For Bernoulli variables, variance is \(p(1-p)\). By normal approximation, to get relative error around \(\varepsilon p\), sample size usually scales as:

\[
m=
O\left(
\frac{\ln(1/\delta)}{p\varepsilon^2}
\right)
\]

under suitable conditions and constants.

Sample size depends inversely on \(p\). The rarer the event, the more samples are needed to estimate the rate with relative accuracy.

### 9.2. When p is unknown beforehand

If \(p\) is unknown, one can:

- Use a conservative upper bound based on the domain \(p\in[0,1]\).
- Collect a pilot sample and design the main stage with valid adjustments.
- Use sequential confidence intervals or adaptive methods with proofs.
- Use stratified sampling or importance sampling if rare groups can be identified.

Do not observe a small sample, see few events, and then shrink the sample size while keeping the original guarantee intact.

### 9.3. Observing zero events

If \(m\) independent Bernoulli samples are drawn and zero events are observed, that does not prove \(p=0\).

A commonly used approximate rule is an approximate 95% upper bound:

\[
p\lesssim\frac3m.
\]

This is an approximate rule for the zero-successes case, not an exact claim for every sampling design.

For example, seeing zero errors in 3000 samples only suggests the error rate may be below about 0.001 at roughly the 95% level; it does not prove errors do not exist.

## 10. Amplifying confidence of Monte Carlo algorithms

If a Monte Carlo algorithm has per-run error probability less than \(1/2\), we can run it independently multiple times and combine the results.

### 10.1. Majority voting

Suppose each run has error probability at most \(p<1/2\), runs are independent, and each yields one answer. Run \(r\) times and return the majority answer.

The probability of a wrong majority decreases exponentially with \(r\). Using Hoeffding's bound:

\[
P(\text{majority wrong})
\le
\exp\left(
-2r(1/2-p)^2
\right).
\]

To keep error probability at most \(\delta\), it suffices to choose:

\[
r\ge
\frac{\ln(1/\delta)}
{2(1/2-p)^2}.
\]

If each run errs with probability at most \(1/3\), the repetition count is \(O(\log(1/\delta))\).

### 10.2. Voting pseudocode

~~~text
AMPLIFY_BY_MAJORITY(input, r):
    yes = 0
    no = 0

    repeat r times:
        answer = RUN_MONTE_CARLO(input)

        if answer == YES:
            yes = yes + 1
        else:
            no = no + 1

    if yes > no:
        return YES
    else:
        return NO
~~~

This approach assumes runs use independent randomness and have sufficiently large correctness probability on the same input.

### 10.3. One-sided error

If an algorithm never returns a false YES, yet can miss a true YES with probability at most \(p\), run independently \(r\) times and return YES if any run returns YES.

For a YES input, the probability that all runs miss it does not exceed:

\[
p^r.
\]

To keep \(p^r\le\delta\), we need:

\[
r\ge\frac{\ln\delta}{\ln p}.
\]

With \(0<p<1\), both numerator and denominator are negative, so the ratio is positive.

### 10.4. When is amplification invalid?

- Runs use the same seed or correlated randomness.
- Not every run shares the same error bound.
- The algorithm mutates state so subsequent runs are not independent.
- The aggregation method does not match one-sided vs. two-sided error.

Repeating a systematic bug does not make it disappear.

## 11. Sample size, runtime, and cost

Sample complexity is the number of samples needed to achieve a guarantee level. It differs from overall runtime.

Suppose each sample incurs cost \(C_s(n)\), including reading, preprocessing, and computation. If \(m\) samples are needed, total cost has the form:

\[
T(n,m)=mC_s(n)+C_{\mathrm{setup}}(n)+C_{\mathrm{aggregate}}(m).
\]

If each sample requires reading \(B_s\) bytes, I/O cost also grows with sample count:

\[
I/O(m)=\Theta(mB_s)
\]

when each sample must be read independently without reuse.

### 11.1. Epsilon trade-off

With Hoeffding's bound:

\[
m=O(1/\varepsilon^2).
\]

Halving the target error typically increases sample count roughly fourfold.

### 11.2. Delta trade-off

Sample count grows as:

\[
m=O(\ln(1/\delta)).
\]

Reducing failure probability from 0.1 to 0.01 does not increase sample count tenfold; it grows only by a logarithmic factor, if other assumptions remain fixed.

### 11.3. Cost example

If one sample takes 2 ms to process and 5000 samples are needed, sample processing alone takes about 10 seconds of sequential CPU, excluding data reading, initialization, and aggregation.

If each sample must query a remote service with 20 ms latency, sequential time can reach 100 seconds. Parallel sampling can reduce wall-clock time, yet does not necessarily reduce total work or load on the service.

### 11.4. Parallel sampling

The \(m\) samples can be split into \(P\) groups. If samples are independent and have similar cost, ideal time drops by nearly \(P\) times until limited by:

- Data bandwidth.
- Connection count.
- Server resources.
- Worker startup overhead.
- Aggregation phase.
- Memory and I/O contention.

Do not draw duplicate samples or accidentally alter the distribution merely because workload is split across workers.

## 12. Sampling with and without replacement

The sampling method affects independence and variance.

### 12.1. With replacement

After selecting an element, that element is returned to the population. Each draw has the same distribution if sampling is properly executed.

Draws can be independent.

### 12.2. Without replacement

A selected element will not be selected again. Draws are dependent, yet for a finite population, the variance of the mean is usually smaller than sampling with replacement of the same sample size.

For a finite population of size \(N\), drawing \(m\) elements uniformly without replacement, the variance of the mean includes the finite population correction factor. Under the convention where \(S^2\) is the population variance with denominator \(N-1\):

\[
Var(\overline X)
=
\left(1-\frac mN\right)\frac{S^2}{m}.
\]

The factor:

\[
1-\frac mN
\]

reduces variance when the sampling fraction \(m/N\) is large.

### 12.3. When is correction needed?

If the population is very large and \(m\ll N\), the factor is close to 1 and can be omitted in some approximations. If sampling a substantial fraction of the population, the correction can save sample size.

## 13. Stratified sampling

If the population consists of clearly distinct groups, it can be partitioned into strata, and samples drawn within each stratum.

Suppose stratum \(h\) accounts for proportion \(W_h\), with mean \(\mu_h\) and variance \(\sigma_h^2\). The population mean is:

\[
\mu=\sum_{h=1}^{H}W_h\mu_h.
\]

Stratified estimator:

\[
\widehat\mu_{st}
=
\sum_{h=1}^{H}W_h\overline X_h.
\]

If sampling independently within each stratum, variance has the form:

\[
Var(\widehat\mu_{st})
=
\sum_{h=1}^{H}
W_h^2\frac{\sigma_h^2}{m_h}
\]

in the with-replacement model or when ignoring finite population correction.

### 13.1. Benefits

Stratification helps:

- Ensure small groups are still observed.
- Reduce variance if strata are internally homogeneous yet differ across strata.
- Compare separately by region, user type, or request type.
- Prevent random samples from missing rare groups.

### 13.2. Sample allocation

Samples do not have to be split equally across strata. If costs and variances differ, more samples can be allocated to strata with high variability or high impact on the result.

A Neyman allocation when per-sample costs are equal is:

\[
m_h\propto W_h\sigma_h.
\]

If per-sample cost in stratum \(h\) is \(c_h\), optimal allocation for a variance objective under a budget typically takes the form:

\[
m_h\propto\frac{W_h\sigma_h}{\sqrt{c_h}}.
\]

Clearly identify objectives and constraints before using the formula.

## 14. Importance sampling

Importance sampling is useful when the event of interest is very rare under the original distribution.

Suppose we need to compute:

\[
\theta=E_p[f(X)]
=
\int f(x)p(x)\,dx.
\]

We choose a proposal sampling distribution \(q(x)\) so that important regions are sampled more frequently, then reweight:

\[
\widehat\theta
=
\frac1m\sum_{i=1}^{m}
f(X_i)\frac{p(X_i)}{q(X_i)},
\qquad X_i\sim q.
\]

If \(q(x)>0\) everywhere \(f(x)p(x)\) contributes, the estimator can be unbiased under appropriate integrability conditions.

### 14.1. Why is it useful?

If an event has probability \(10^{-6}\), direct sampling might take huge numbers of draws just to observe it. Importance sampling increases the probability of sampling rare regions and corrects weights to preserve the target expectation.

### 14.2. Risk of large weights

If \(q(x)\) is too small in a region with large contribution, the ratio \(p(x)/q(x)\) can be huge. Then estimator variance grows sharply.

Importance sampling does not automatically guarantee variance reduction. One must design \(q\) carefully and measure weight stability.

### 14.3. Checking support

If there is a region where \(p(x)>0\) yet \(q(x)=0\), the sampler never observes that region. The estimator can miss contributions and become biased.

## 15. Adaptive sampling and early stopping

In many applications, we want to keep drawing samples until error is small enough.

A simple strategy is:

1. Draw an initial batch.
2. Compute the estimate and uncertainty interval.
3. If the interval is too wide, draw more samples.
4. Stop when reaching the criterion.

However, continuously peeking at results and stopping as soon as the confidence interval meets a threshold can break the guarantee of fixed-sample confidence intervals.

### 15.1. Optional stopping

A confidence interval proved for a fixed sample size \(m\) does not necessarily preserve its coverage level if we inspect after every sample and stop conditionally on the data.

If adaptive stopping is needed, use:

- Confidence sequences.
- Alpha spending or test-level adjustment for multiple peeks.
- Appropriate martingale bounds.
- Batch designs with a predetermined inspection schedule and statistical adjustment.

### 15.2. Increasing sample size in batches

Batches of increasing sizes, such as \(m,2m,4m\), can be drawn to avoid calling services too frequently. Yet stopping criteria still require statistical methods valid for multiple inspections.

### 15.3. Do not stop merely because results "look fine"

An observed sample proportion close to the target does not mean uncertainty is small enough. Use predefined standard errors, confidence intervals, or probability bounds.

## 16. Multiple estimates simultaneously

If a report produces multiple estimates, the probability that each individual estimate is wrong is not the same as the probability that all are right.

Suppose we need to estimate \(K\) quantities and want the probability that at least one estimate fails to be at most \(\delta\).

By the union bound, if each quantity has failure probability at most \(\delta/K\), then:

\[
P(\text{at least one error})
\le
\sum_{i=1}^{K}\frac{\delta}{K}
=\delta.
\]

### 16.1. Adjusting sample size

With Hoeffding's bound per quantity, replace \(\delta\) with \(\delta/K\):

\[
m\ge
\frac{(b-a)^2}{2\varepsilon^2}
\ln\frac{2K}{\delta}.
\]

This is a simple simultaneous guarantee, often conservative if estimates are correlated or share structure.

### 16.2. Dashboard example

A dashboard tracks 100 metrics, each with an individual 95% confidence interval. One cannot conclude the probability that all 100 intervals simultaneously contain their true values is 95%.

If a simultaneous 95% guarantee is needed, error levels must be adjusted or suitable multivariate methods used.

### 16.3. Selecting metrics after seeing the data

If after examining many results we report only the metric that looks most anomalous, false positive probability increases. Account for multiple testing and post-observation selection procedures.

## 17. Correlation and effective sample size

Simple standard error formulas assume independent samples. In time-series data, nearby observations are often correlated.

### 17.1. Positive correlation

If one error tends to trigger subsequent errors, taking many consecutive records can provide less independent information than the raw record count suggests.

### 17.2. Effective sample size

For a stationary series with suitable correlation structure, a commonly used approximation is:

\[
m_{\mathrm{eff}}
\approx
\frac{m}{1+2\sum_{k=1}^{\infty}\rho_k},
\]

where \(\rho_k\) is the autocorrelation at lag \(k\). The formula requires technical conditions and an appropriate method to estimate the correlation sum; it is not a universal formula for every series.

If positive correlation is strong, \(m_{\mathrm{eff}}\) can be much smaller than the observation count.

### 17.3. Cluster sampling

When sampling clusters such as users, sessions, or servers, items within the same cluster are often correlated. Analysis must account for cluster structure rather than treating every record as independent.

### 17.4. Improving design

- Spread samples evenly over time.
- Stratify by server or tenant.
- Sample clusters but analyze at the cluster unit level.
- Avoid taking only contiguous records if the target is the full cycle.
- Use block bootstrap or time-series models when appropriate.

## 18. Sample lower bounds

Not only upper bounds exist: in many problems, achieving a certain accuracy and confidence requires at least some minimum number of samples.

For estimating a Bernoulli proportion in the general domain, required sample size usually scales as:

\[
m=
\Omega\left(
\frac1{\varepsilon^2}
\right)
\]

to achieve absolute error \(\varepsilon\) in hard cases. If small failure probability is needed, a \(\log(1/\delta)\) factor also appears in many models.

For relative error when proportion \(p\) is small, sample size usually scales as:

\[
m=
\Omega\left(
\frac1{p\varepsilon^2}
\right)
\]

under standard Bernoulli assumptions and an appropriate parameter domain.

### 18.1. Meaning

One cannot always reduce sample size by writing a cleverer algorithm if the information in each sample itself is insufficient to distinguish close cases.

### 18.2. Model-dependent lower bounds

Sample lower bounds depend on:

- Permitted distributions.
- Target quantity to estimate.
- Absolute or relative error.
- Failure probability.
- Whether adaptive sampling is allowed.
- How much information each query provides.

There is no single sample bound valid for every problem.

## 19. Designing an estimation algorithm from scratch

A practical procedure:

1. Identify target quantity \(\theta\).
2. Choose absolute or relative error.
3. Choose failure probability \(\delta\).
4. Define population and sampling frame.
5. Check bias sources and representativeness.
6. Choose sampling with replacement, without replacement, stratified, or weighted.
7. Specify independence assumptions and value bounds.
8. Choose Hoeffding, Chebyshev, CLT, or specialized methods.
9. Compute sample size \(m\).
10. Estimate costs of reading, sampling, computation, memory, and I/O.
11. Run a pilot if variance or cost estimation is needed.
12. Collect samples and compute \(\widehat\theta\).
13. Compute confidence intervals or error bounds.
14. If multiple metrics exist, adjust simultaneous error probabilities.
15. If using adaptive sampling, use methods supporting adaptive stopping.
16. Record seeds, sampling method, and data version for reproducibility.
17. Report estimate, error, confidence level, and assumptions.

### 19.1. Report template

A report can present:

| Field | Value to record |
|---|---|
| Target quantity | Error rate \(p\) |
| Estimate | \(\widehat p\) |
| Sample size | \(m\) |
| Target error | \(\varepsilon\) |
| Failure probability | \(\delta\) |
| Method | Hoeffding, CLT, Chebyshev... |
| Design | Simple random, stratified, without replacement... |
| Assumptions | Independence, boundedness, distribution... |
| Cost | CPU, wall time, I/O, memory |
| Reproducibility | Seed, data version, timestamp |

## 20. Comprehensive example: estimating failed request rate

A service wants to estimate the failed request rate \(p\). We sample requests using simple random sampling, labeling each sample as failed or not failed.

Requirements:

\[
\varepsilon=0.01,\qquad\delta=0.05.
\]

Since Bernoulli variables lie in \([0,1]\), use Hoeffding:

\[
m\ge
\frac{\ln(2/0.05)}{2(0.01)^2}.
\]

\[
m\ge
\frac{\ln40}{0.0002}
\approx18444.4.
\]

Choose at least 18445 samples.

### 20.1. Estimate after sampling

Suppose 173 failed requests are observed:

\[
\widehat p=\frac{173}{18445}\approx0.00938.
\]

The point estimate is about 0.938%.

Under the chosen design and Hoeffding's bound, the probability that absolute error exceeds 1 percentage point is at most 5%, if independence and representative sampling assumptions are satisfied.

### 20.2. Cost

If each sample requires reading a 2 KB record, total data read is approximately:

\[
18445\times2\text{ KB}\approx36.0\text{ MB}.
\]

If each record takes 0.1 ms CPU to inspect, total sequential CPU is about 1.845 seconds. Wall-clock time may differ due to I/O, source queries, synchronization, and parallel processing.

### 20.3. Limitations of the conclusion

If requests were sampled consecutively during off-peak hours, the sample may not represent the entire day. If failures concentrate on a single tenant, unstratified sampling may miss that tenant.

Probabilistic bounds are only meaningful when the sampling design and its assumptions match reality.

## 21. Common mistakes

- **Confusing correctness probability with estimation error.** One statement says the output is right; the other says a numeric value is close to a parameter.
- **Reporting only a point estimate.** An error bound or uncertainty interval is needed.
- **Increasing sample size to fix bias.** Large samples do not fix a flawed sampling frame.
- **Using independence formulas for correlated data.** Standard errors can be underestimated.
- **Confusing bias with variance.** Bias is systematic offset; variance is spread.
- **Optimizing only variance while ignoring MSE.** An estimator with high bias can still be poor.
- **Using absolute error when the quantity is very small.** Relative or mixed error may be needed.
- **Using relative error when the true value is near 0.** Ratios can become unstable.
- **Using Hoeffding when data is unbounded.** The bound's assumptions no longer hold.
- **Using Chebyshev with estimated variance as if known.** Variance uncertainty must be accounted for.
- **Misinterpreting frequentist confidence intervals.** Coverage belongs to the repeated procedure, not the probability a fixed parameter lies in the observed interval.
- **Repeating Monte Carlo without independence.** Confidence amplification can fail.
- **Ignoring one-sided/two-sided error.** Result aggregation must match error type.
- **Estimating rare events with samples that are too small.** Observing no event does not mean probability is 0.
- **Stopping sampling when results look good.** Optional stopping can invalidate confidence levels.
- **Omitting multiple-testing adjustment.** Many individual 95% intervals do not form a simultaneous 95% guarantee.
- **Treating observation count as effective sample size.** Correlation reduces independent information.
- **Ignoring I/O cost.** Large-scale sampling can be bottlenecked by reading data.
- **Reporting seeds without recording data versions.** Reproducibility requires both randomness generation and data sources.
- **Omitting assumptions.** Mathematical guarantees hold only within the stated model.

## 22. Self-check exercises

1. Distinguish target quantity \(\theta\) and estimator \(\widehat\theta\).
2. Define an unbiased estimator.
3. How do bias and variance differ?
4. Write the decomposition of MSE into variance and squared bias.
5. Distinguish absolute error and relative error.
6. State an \((\varepsilon,\delta)\) guarantee.
7. How does a Monte Carlo algorithm differ from Las Vegas?
8. Why does the probability an algorithm answers right differ from the probability an estimate lies near the true value?
9. Write the standard error formula for the mean of independent samples.
10. State Hoeffding's bound for variables in \([a,b]\).
11. Derive Hoeffding sample size in terms of \(\varepsilon,\delta\).
12. Write Chebyshev's bound for the mean of \(m\) independent samples.
13. For a Bernoulli proportion, why is the variance of the estimator \(p(1-p)/m\)?
14. To halve target error, how does sample size usually change?
15. Why do small event rates require many samples for relative error estimation?
16. What assumptions does amplification by majority voting require?
17. Why does seeing zero events in a sample not prove probability is 0?
18. How can stratified sampling reduce variance or bias?
19. Why can adaptive stopping invalidate fixed-sample confidence interval guarantees?
20. Name the cost components to account for when choosing sample size.

**Suggested answers**

1. \(\theta\) is the unknown true value; \(\widehat\theta\) is the random variable computed from the sample.
2. \(E[\widehat\theta]=\theta\).
3. Bias measures offset of expectation from true value; variance measures spread around expectation.
4. \(MSE=Var(\widehat\theta)+Bias(\widehat\theta)^2\).
5. Absolute is \(|\widehat\theta-\theta|\); relative is the ratio of absolute error to \(|\theta|\), when \(\theta\ne0\).
6. \(P(|\widehat\theta-\theta|\le\varepsilon)\ge1-\delta\).
7. Monte Carlo has bounded wrong-answer probability; Las Vegas is always right with random runtime.
8. One measures output right/wrong; the other measures numerical closeness to a parameter.
9. \(SE=\sigma/\sqrt m\).
10. \(P(|\overline X-\mu|\ge\varepsilon)\le2\exp(-2m\varepsilon^2/(b-a)^2)\).
11. \(m\ge (b-a)^2\ln(2/\delta)/(2\varepsilon^2)\).
12. \(P(|\overline X-\mu|\ge\varepsilon)\le\sigma^2/(m\varepsilon^2)\).
13. Because the sum of \(m\) independent Bernoulli variables has variance \(mp(1-p)\), divided by \(m^2\).
14. Increases roughly fourfold by the \(1/\varepsilon^2\) law.
15. Expected occurrence count is low; relative standard deviation depends inversely on the square root of \(mp\).
16. Runs are independent and each has correctness probability greater than one-half.
17. A finite sample can miss a rare event.
18. It ensures groups are observed and allocates samples by variability/impact.
19. Repeated checking and data-dependent stopping change the distribution of the interval-selection procedure.
20. Sampling, data reading, CPU, initialization, aggregation, memory, I/O, and communication costs.

## 23. Takeaways

An estimator must be described by its target quantity, sampling method, sample size, error, and failure probability. Bias, variance, and MSE are distinct concepts; large samples reduce random noise yet do not automatically fix bias or correlation.

For independent bounded samples, Hoeffding gives sample size scaling as \(O(\varepsilon^{-2}\log(1/\delta))\). With finite variance, Chebyshev gives a more general yet usually conservative bound. Monte Carlo algorithms can amplify confidence through independent runs, while data-based estimation must account for sampling uncertainty.

Finally, cost is not just sample count. One must account for per-sample processing time, data reading, memory, communication, and aggregation; while also checking representativeness, rare events, multiple testing, and stopping rules. A probabilistic guarantee is only trustworthy when its assumptions match how data is generated and sampled.
