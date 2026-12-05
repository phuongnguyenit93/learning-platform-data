# Selecting distributions from data-generating mechanisms

In the **Probability Distributions** chapter, this lesson presents how to select a distribution model based on the mechanism that generated the data. Instead of starting from the shape of a plot and picking a curve that looks fitting, we identify the quantity being measured, the domain of values, the sampling method, the event-generation process, the degree of independence, and influencing factors. Different mechanisms lead to different distributions: the number of successes in a fixed number of trials suggests the binomial distribution; the number of events in a time interval with a stable rate suggests Poisson; the waiting time between Poisson events suggests the exponential distribution; the sum of many small effects can lead to the normal distribution.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops skills in reasoning about correctness, analyzing algorithm growth, and modeling problems with mathematical notation and structures. Selecting the right distribution helps model request counts, response times, system errors, success rates, resource usage, and random quantities in algorithms.

After this lesson, learners can:

- Distinguish discrete and continuous random variables from how the data is generated.
- Choose distributions matching the number of trials, sampling with/without replacement, event counts, and waiting times.
- Recognize mechanisms matching Bernoulli, binomial, geometric, negative binomial, hypergeometric, and Poisson.
- Recognize mechanisms matching uniform, normal, exponential, gamma, Weibull, lognormal, and beta.
- Explain the assumptions behind a distribution choice.
- Distinguish modeling the data-generating mechanism from fitting parameters from an observed sample.
- Recognize signs of overdispersion, excess zeros, group heterogeneity, and censored data.
- Validate a model using support, mean, variance, tail probabilities, and simulation.
- Articulate the rationale for choosing a model and the limitations of that model.

## 1. Starting from the data-generating mechanism

A **probability distribution** describes how probability is allocated across the possible values of a random variable. Distribution selection is the process of identifying a probability model consistent with the quantity and the mechanism generating the observations.

For example, the following questions all seem to involve “counts”, yet their generating mechanisms differ:

- The number of times a request succeeds out of 20 independent attempts.
- The number of errors in one hour on a server with a stable error rate.
- The number of defective products drawn when inspecting 10 products from a finite batch without replacement.
- The number of attempts until receiving the first success.

They suggest the binomial, Poisson, hypergeometric, and geometric distributions, respectively. Choosing the same distribution merely because all variables are integers ignores important structure of the experiment.

A model selection procedure should be able to answer:

1. **What is being measured?** A count, waiting time, proportion, continuous measurement, or sum of multiple components?
2. **What values can occur?** Non-negative integers, values in an interval, or the entire real line?
3. **What is the observation-generating mechanism?** Repeated trials, sampling from a finite population, events occurring over time, or additive/multiplicative effects?
4. **Are observations independent?** Is there dependence over time, by group, or due to sampling without replacement?
5. **Are parameters stable?** Do success probabilities, event rates, or mean levels change across observations?
6. **Is the recording process complete?** Are there detection thresholds, rounding, truncation, censoring, or missing data?

## 2. Distinguishing discrete and continuous variables

Before selecting a specific distribution, determine the value type of the random variable `X`.

### Discrete variables

A discrete variable takes a finite or countable set of values, usually counts of times, objects, or events:

\[
X\in\{0,1,2,\ldots\}.
\]

We describe it using a probability mass function:

\[
p_X(k)=P(X=k),\qquad \sum_k p_X(k)=1.
\]

Examples: number of requests arriving in one minute, number of errors in a build, or number of attempts before success.

### Continuous variables

A continuous variable usually takes values in an interval of the real line, such as time, capacity, temperature, or latency. If it has a density `f_X`, probability over an interval is computed by integration:

\[
P(a\le X\le b)=\int_a^b f_X(x)\,dx.
\]

For a continuous variable with a density, the probability at a single point equals 0:

\[
P(X=x)=0.
\]

Real time is usually modeled as a continuous variable even though systems record it in milliseconds. The resolution of a measuring device does not necessarily make the underlying nature of the quantity discrete; it may merely be a rounding or quantization process.

## 3. Selecting distributions for trial counts and success outcomes

### 3.1. Bernoulli: a single binary trial

If a trial has only two outcomes, usually called success and failure, set:

\[
X=\begin{cases}
1,&\text{success},\\
0,&\text{failure}.
\end{cases}
\]

If the success probability is `p`, we have:

\[
X\sim Bernoulli(p),
\]

\[
P(X=1)=p,\qquad P(X=0)=1-p.
\]

Basic moments:

\[
E[X]=p,\qquad Var(X)=p(1-p).
\]

**Appropriate mechanisms:** whether a request succeeds or fails; whether a packet is received or lost; whether a record is valid or invalid.

### 3.2. Binomial: number of successes in a fixed number of trials

Suppose `n` independent trials are performed, each having the same success probability `p`, and `X` counts the total number of successes. Then:

\[
X\sim Binomial(n,p),
\]

\[
P(X=k)=\binom nk p^k(1-p)^{n-k},
\quad k=0,1,\ldots,n.
\]

Expected value and variance:

\[
E[X]=np,\qquad Var(X)=np(1-p).
\]

**Appropriate mechanisms:** number of successful executions out of 100 independent requests, number of correct answers in a test of `n` questions with the same probability of answering correctly, or number of conforming components in `n` independent inspections.

The important assumptions are:

- The number of trials `n` is fixed in advance.
- Each trial has only two states by the success/failure definition.
- The success probability `p` is the same across every trial.
- Trial outcomes are independent.

If probabilities vary by trial or trials depend on one another, the standard binomial distribution may no longer fit.

### 3.3. Hypergeometric: sampling without replacement

Suppose a population has `N` elements, of which `K` elements are of the type of interest. We randomly draw `n` elements **without replacement** and count the number of elements of that type. Then:

\[
X\sim Hypergeometric(N,K,n),
\]

\[
P(X=k)=\frac{\binom Kk\binom{N-K}{n-k}}{\binom Nn}.
\]

Valid domain of values:

\[
\max(0,n-(N-K))\le k\le\min(n,K).
\]

Expected value and variance:

\[
E[X]=n\frac KN,
\]

\[
Var(X)=n\frac KN\left(1-\frac KN\right)
\frac{N-n}{N-1}.
\]

The factor `(N−n)/(N−1)` is the finite population correction. Sampling without replacement creates dependence between draws: after drawing an element, the remaining composition of the population changes.

**Appropriate mechanisms:** inspecting 10 products from a batch of 100 products with a fixed defect count; drawing cards from a deck; selecting records from a finite list without duplicates.

### 3.4. When can binomial approximate hypergeometric?

If the population is very large compared to the sample size, sampling without replacement can resemble independent trials. When the sampling fraction `n/N` is small, the hypergeometric distribution is often approximated by binomial with:

\[
p=\frac KN.
\]

This is an approximation, not a general equality. If drawing a substantial fraction of the population, the finite population correction can be important and the hypergeometric model should be retained.

## 4. Selecting distributions when the number of trials is not fixed

### 4.1. Geometric: number of failures before the first success

Suppose independent Bernoulli trials have a constant success probability `p`. Let `X` be the number of failures before the first success. Then:

\[
X\sim Geometric(p),\qquad X=0,1,2,\ldots
\]

and:

\[
P(X=k)=(1-p)^kp.
\]

\[
E[X]=\frac{1-p}{p},\qquad
Var(X)=\frac{1-p}{p^2}.
\]

Another convention counts the **total number of trials up to and including the first success**, denoted `T=X+1`. Then `T` takes values `1,2,...` and:

\[
P(T=t)=(1-p)^{t-1}p.
\]

When using the geometric distribution, clearly state whether the variable counts failures or trials.

**Appropriate mechanisms:** number of retransmissions before a request is accepted, number of login attempts before the first success (if assuming constant probability and independence), or number of trials until encountering an event.

### 4.2. Negative binomial: number of failures before the `r`-th success

If independent Bernoulli trials with success probability `p` continue until reaching `r` successes, let `X` be the number of failures before the `r`-th success. Then:

\[
X\sim NegativeBinomial(r,p),
\]

\[
P(X=k)=\binom{k+r-1}{r-1}p^r(1-p)^k,
\quad k=0,1,2,\ldots
\]

Expected value and variance:

\[
E[X]=\frac{r(1-p)}p,
\qquad Var(X)=\frac{r(1-p)}{p^2}.
\]

If the variable counts total trials until the `r`-th success, the value is `T=X+r`; indices must be shifted accordingly.

**Appropriate mechanisms:** number of failures before completing 5 independent successful tasks; number of corrupted packets before receiving `r` valid packets, if success probability is stable.

### 4.3. Distinguishing binomial, geometric, and negative binomial

| Mechanism question | Common model | Fixed quantity |
|---|---|---|
| How many successes in `n` trials? | Binomial | Number of trials `n` |
| How many failures before the first success? | Geometric | Target number of successes is 1 |
| How many failures before the `r`-th success? | Negative binomial | Target number of successes is `r` |

All three distributions are related because they all originate from independent Bernoulli trials with constant success probability. The counting question determines which distribution fits.

## 5. Selecting distributions for event counts in an interval

### 5.1. Poisson: number of events with a stable rate

The Poisson distribution describes the number of events appearing in a time interval, space, or observation region when events occur via a mechanism with a stable average rate and independence on disjoint intervals.

If `X` is the number of events in an interval of fixed length and the average intensity is `λ`, then:

\[
X\sim Poisson(\lambda),
\]

\[
P(X=k)=e^{-\lambda}\frac{\lambda^k}{k!},
\quad k=0,1,2,\ldots
\]

\[
E[X]=Var(X)=\lambda.
\]

If the rate is `λ` events per unit time and observed over an interval of length `t`, the parameter of the event count is `λt`:

\[
N(t)\sim Poisson(\lambda t).
\]

**Appropriate mechanisms:** number of requests arriving in one minute, number of bugs arising per million operations, or number of calls to a call center in a fixed interval, if the event rate is nearly stable and occurrences do not cause significant dependence.

### 5.2. Assumptions of a Poisson process

The basic Poisson model typically relies on the assumptions:

- Numbers of events in disjoint time intervals are independent.
- Average rate `λ` is constant over time within the interval under consideration.
- In a very short interval `Δt`, the probability of having one event is approximately `λΔt`.
- The probability of having two or more events in a very short interval is of smaller order than `Δt`.

If traffic varies by hour, season, or user group, a homogeneous Poisson model with a single fixed `λ` may not fit. One may need an inhomogeneous Poisson model with rate `λ(t)`, stratification by time, or a mixture model.

### 5.3. Poisson approximation to binomial

When there are `n` independent trials, `p` is small, and `np=λ` is finite, the binomial distribution can be approximated by Poisson:

\[
Binomial(n,p)\approx Poisson(np).
\]

This approximation is often useful for rare events in a large number of opportunities. One must check that `n` is sufficiently large and `p` is sufficiently small; one should not replace the exact binomial model when trial counts are small or success probability is not small.

## 6. Selecting distributions for waiting times

### 6.1. Exponential: waiting time until the first event

If events follow a homogeneous Poisson process with rate `λ`, the waiting time `T` until the next event follows an exponential distribution:

\[
T\sim Exponential(\lambda),
\]

\[
f_T(t)=\lambda e^{-\lambda t},\qquad t\ge0.
\]

Survival function:

\[
P(T>t)=e^{-\lambda t}.
\]

Expected value and variance:

\[
E[T]=\frac1\lambda,\qquad
Var(T)=\frac1{\lambda^2}.
\]

An important characteristic of the exponential distribution is **memorylessness**:

\[
P(T>s+t\mid T>s)=P(T>t).
\]

If waiting time has a constant hazard rate, the exponential distribution is a natural model. Example: time until the next request arrives in a system with a stable arrival rate.

### 6.2. Gamma: waiting time until multiple events

If waiting until the `r`-th event in a homogeneous Poisson process of rate `λ`, the waiting time follows a gamma distribution with shape `r` and rate `λ`:

\[
T_r\sim Gamma(r,\lambda),
\]

\[
f(t)=\frac{\lambda^r}{\Gamma(r)}
t^{r-1}e^{-\lambda t},\qquad t>0.
\]

For positive integer `r`, this is the sum of `r` independent waiting times following an exponential distribution with the same rate `λ`.

\[
E[T_r]=\frac r\lambda,\qquad
Var(T_r)=\frac r{\lambda^2}.
\]

**Appropriate mechanisms:** time to receive 5 requests, time to complete a number of independent events, or sum of multiple exponential waiting stages.

### 6.3. Weibull: time to failure with changing hazard

The Weibull distribution is often used for lifetime or time to failure when the hazard rate changes with age or time.

With shape `k>0` and scale `η>0`:

\[
f(t)=\frac{k}{\eta}
\left(\frac t\eta\right)^{k-1}
e^{-(t/\eta)^k},\qquad t\ge0.
\]

Survival function:

\[
S(t)=P(T>t)=e^{-(t/\eta)^k}.
\]

The hazard rate is:

\[
h(t)=\frac{k}{\eta}
\left(\frac t\eta\right)^{k-1}.
\]

- `k=1`: Weibull becomes the exponential distribution, constant hazard.
- `k>1`: hazard increases over time.
- `0<k<1`: hazard decreases over time.

Weibull is often appropriate when the failure mechanism involves effects of age, wear-out, or early-life failure phases. Domain understanding and data checks are needed to choose an appropriate shape.

## 7. Selecting distributions for continuous quantities

### 7.1. Uniform: all subintervals of equal length have equal probability

If a value is chosen uniformly at random on the interval `[a,b]`, we use:

\[
X\sim Uniform(a,b),
\]

with density:

\[
f_X(x)=\begin{cases}
\frac1{b-a},&a\le x\le b,\\
0,&\text{outside }[a,b].
\end{cases}
\]

Expected value and variance:

\[
E[X]=\frac{a+b}{2},\qquad
Var(X)=\frac{(b-a)^2}{12}.
\]

**Appropriate mechanisms:** picking a random time within a cycle when all times are equally likely; generating a continuous random number on an interval; picking a uniform position on a line segment.

One should not choose the uniform distribution just because data lies within an interval. The uniform distribution assumes constant density on that interval; measurement bounds alone do not prove this assumption.

### 7.2. Normal: sum of many small effects

The normal distribution has density:

\[
f_X(x)=\frac1{\sigma\sqrt{2\pi}}
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right),
\]

with `μ` as the mean and `σ²` as the variance:

\[
X\sim N(\mu,\sigma^2).
\]

The normal model often arises when a quantity is the sum or average of many small components, with no single component dominating too strongly, and the conditions of the central limit theorem are met to an appropriate degree.

**Appropriate mechanisms:** composite measurement error, sum of many small noises, sample mean of independent observations with finite variance when sample size is sufficiently large.

Not every bell-shaped dataset is generated by an additive mechanism; nor is every sum exactly normal. The normal distribution can be a good approximation when sample size and independence conditions are appropriate.

### 7.3. Lognormal: multiplicative effects and proportional growth

A variable `X` has a lognormal distribution if its logarithm has a normal distribution:

\[
\ln X\sim N(\mu,\sigma^2),\qquad X>0.
\]

Density:

\[
f_X(x)=\frac1{x\sigma\sqrt{2\pi}}
\exp\left(-\frac{(\ln x-\mu)^2}{2\sigma^2}\right),
\quad x>0.
\]

The lognormal distribution often appears when a quantity is the product of many positive factors or undergoes proportional growth. Taking the logarithm turns a product into a sum, and the sum of many components can be nearly normal under appropriate conditions.

**Appropriate mechanisms:** file sizes, processing times, or asset sizes when factors act proportionally; growth over multiple multiplicative stages.

Lognormal has a positive domain and is typically right-skewed. If data contains 0 or negative values, a direct lognormal model does not fit without handling the mechanism generating those values.

### 7.4. Beta: proportions or probabilities in the interval 0 to 1

The beta distribution has support on `(0,1)`:

\[
X\sim Beta(\alpha,\beta),\qquad \alpha,\beta>0,
\]

with density:

\[
f_X(x)=\frac{x^{\alpha-1}(1-x)^{\beta-1}}
B(\alpha,\beta),\qquad 0<x<1,
\]

where `B(α,β)` is the normalizing beta function.

Expected value and variance:

\[
E[X]=\frac{\alpha}{\alpha+\beta},
\]

\[
Var(X)=\frac{\alpha\beta}
{(\alpha+\beta)^2(\alpha+\beta+1)}.
\]

Beta is flexible for proportion data or true probabilities lying between 0 and 1. It is commonly used as a model for an unknown underlying rate in Bayesian statistics.

If observations are counts of successes out of a fixed total number of trials, count data is typically modeled by binomial; beta can describe uncertainty about parameter `p`, rather than automatically replacing binomial for success counts.

## 8. Quick selection table by data-generating mechanism

| Mechanism or question | Suggested distribution | Conditions to check |
|---|---|---|
| Single yes/no success trial | Bernoulli | Two outcomes and success probability `p` |
| Number of successes in `n` independent trials | Binomial | Fixed `n`, same `p`, independence |
| Number of successes when sampling without replacement from a finite population | Hypergeometric | Known `N`, `K`, `n`; without replacement |
| Number of failures before first success | Geometric | Independent trials, constant success probability |
| Number of failures before `r`-th success | Negative binomial | Independent trials, constant success probability |
| Number of events in a fixed interval | Poisson | Stable rate, independence on disjoint intervals |
| Waiting time until first event in Poisson | Exponential | Homogeneous Poisson process |
| Waiting time until `r`-th event in Poisson | Gamma | Homogeneous Poisson process |
| Time to failure with age-varying hazard | Weibull | Hazard mechanism consistent with shape |
| Value chosen uniformly on an interval | Uniform | Every position in the interval has equal density |
| Sum of many small effects | Normal or normal approximation | Independence, finite variance, and no single dominating component |
| Product of many positive factors | Lognormal may fit | Logarithm has a mechanism close to a sum of effects |
| Continuous proportion or probability in `(0,1)` | Beta | No probability mass at 0 or 1 if using standard beta |

This table is a guiding map. A mechanism may require a more complex model if basic assumptions are not satisfied.

## 9. Some useful additions and combinations of distributions

Understanding the mechanism of each component also helps select the distribution for a sum or average.

### Sum of independent Bernoulli variables with equal probability

If `X₁,...,Xₙ` are independent and identically distributed as Bernoulli(`p`), then:

\[
X_1+\cdots+X_n\sim Binomial(n,p).
\]

### Sum of independent Poisson variables

If `Xᵢ∼Poisson(λᵢ)` are independent, then:

\[
\sum_iX_i\sim Poisson\left(\sum_i\lambda_i\right).
\]

### Sum of independent normal variables

If `Xᵢ∼N(μᵢ,σᵢ²)` are independent, then:

\[
\sum_iX_i\sim N\left(\sum_i\mu_i,\sum_i\sigma_i^2\right).
\]

Independence is an important assumption in variance-addition formulas. If variables are dependent, covariance terms must be added or a joint model must be used.

## 10. Model selection example: number of requests arriving at a server

A server records the number of arriving requests in each one-minute interval. We want to model the number of requests `N` in one minute.

**Step 1 — Identify the quantity:** `N` is a non-negative count, so the model must have support `0,1,2,...`.

**Step 2 — Identify the mechanism:** suppose requests arrive independently, the average rate is nearly stable within the observation interval, and the probability of having multiple requests in an infinitesimally short interval is very small.

**Step 3 — Choose the model:** a homogeneous Poisson process is a natural model. If the average rate is 12 requests per minute, we set:

\[
N\sim Poisson(12).
\]

Then:

\[
E[N]=12,\qquad Var(N)=12.
\]

The probability of having no requests in one minute is:

\[
P(N=0)=e^{-12}.
\]

**Step 4 — Check assumptions:** if traffic surges strongly during peak hours, different minutes have different rates. We can analyze by time windows or use a time-varying rate `λ(t)`. If count variance is significantly larger than the mean, there may be rate heterogeneity across minutes, dependence, or overdispersion; simple Poisson needs to be reconsidered.

The key point is that Poisson was chosen because of the event mechanism, not just because the data consists of counts.

## 11. Model selection example: inspecting products from a batch

A batch has `N=200` products, of which `K=12` are defective. The inspection team randomly draws `n=20` products without replacement and counts the number of defective products `X`.

Because the number of defective products in the population is fixed and sampling is without replacement, the exact model is:

\[
X\sim Hypergeometric(200,12,20).
\]

Expected value:

\[
E[X]=20\cdot\frac{12}{200}=1.2.
\]

If replacing it with binomial with `p=12/200=0.06`, we have an approximate model when the sampling fraction is small. Here 10% of the population is drawn, so non-replacement can make a difference; the hypergeometric model preserves the exact sampling mechanism.

If after each draw we return the product to the batch and mix thoroughly before the next draw, the draws can be nearly independent with defect probability 0.06, in which case the binomial model is more appropriate.

## 12. Model selection example: response time

Suppose a system has response time `T>0`. Knowing only that time is positive is not enough to choose a distribution.

- If the time is waiting until the next request in an arrival process with constant rate, the exponential distribution is a natural candidate.
- If the time is the sum of multiple independent exponentially distributed waiting stages with the same rate, the gamma distribution may fit.
- If time to failure depends on device age and hazard increases over time, Weibull with shape greater than 1 may fit.
- If response time undergoes multiplicative effects from many factors and its logarithm is nearly normal, lognormal may fit.
- If time is the sum of many small additive noises around a baseline level, the normal distribution can be an approximation, but must be checked because normal allows negative values.

We need to understand how the system generates time before comparing the goodness of fit of distributions.

## 13. When simple mechanisms no longer fit

In real data, idealized assumptions can be violated. Some common signs:

### Overdispersion

For count data, basic Poisson has:

\[
E[X]=Var(X)=\lambda.
\]

If the observed variance is significantly larger than the mean, there may be intensity heterogeneity across groups or time intervals, dependent events, or an additional variance-generating mechanism. The negative binomial distribution is often used to model overdispersed counts, but the cause should be investigated rather than automatically switching models.

### More zeros than expected

If data has more zeros than a Poisson or binomial model predicts, two mechanisms may exist: one group incapable of generating events and another group capable of generating them. Zero-inflated or hurdle models may be appropriate if the two-stage mechanism is justified.

### Heterogeneity across groups

If servers, users, or observation days have different rates, pooling everything into one distribution with a single common parameter can create overdispersion. One can stratify, add explanatory variables, or use a hierarchical model.

### Time dependence

If one event increases or decreases the likelihood of the next event appearing, the independence assumption of Bernoulli or Poisson may not hold. Time-series models, self-exciting point processes, or appropriate dependent models should be considered.

### Censored and truncated data

- **Censoring:** the true time to event is not fully observed, for example ending observation before the subject fails. The end-of-observation time must not be treated as the exact failure time.
- **Truncation:** certain subjects do not appear in the data because observations are only recorded when values fall within a certain domain.

These are data observation mechanisms. They need to be incorporated into the likelihood function or observation model; merely switching to another distribution usually does not solve the problem.

## 14. Data-generating mechanism and distribution fitting are two distinct steps

**Choosing a distribution family** based on the mechanism is a modeling decision: why can Bernoulli, Poisson, normal, or Weibull describe the quantity under consideration?

**Parameter estimation** is the step of using data to determine values such as `p`, `λ`, `μ`, `σ`, or shape/scale parameters.

For example, if the mechanism is Poisson event counts in equal time intervals, we choose the Poisson family first. With independent observations `X₁,...,Xₙ`, the maximum likelihood estimate of `λ` is the sample mean:

\[
\widehat\lambda=\overline X
=\frac1n\sum_{i=1}^nX_i.
\]

Whatever value `\widehat\lambda` takes does not change why the Poisson mechanism was chosen. Conversely, a histogram that looks like Poisson does not prove the data-generating process is truly Poisson.

## 15. Checking the distribution choice after building the model

After choosing a distribution, one must check whether the model makes sense for the data and intended use.

### 15.1. Support

Check whether the distribution allows values that the mechanism cannot produce:

- Error counts cannot be negative and are usually integers.
- Proportions normally lie in `[0,1]`.
- Waiting times are non-negative.
- A variable measured around a mean level can take both negative and positive values.

If a model assigns positive probability to impossible values, the approximation must be explained or another model chosen.

### 15.2. Mean and variance

Compare observed mean and variance with the relationship predicted by the model. For example:

- Basic Poisson predicts mean equals variance.
- Binomial predicts `np` and `np(1−p)`.
- Exponential predicts mean `1/λ` and variance `1/λ²`.
- Normal is specified by `μ` and `σ²`.

Large discrepancies may indicate a wrong model, changing parameters, dependent data, or outliers.

### 15.3. Shape and tail probabilities

Histograms and density plots help detect skewness, multimodality, or long tails. However, shape is only descriptive evidence. Tail probabilities must also be checked because rare risks can matter more than the center, such as very large response times or error counts exceeding thresholds.

### 15.4. Predictive and simulation checks

One can simulate data from the chosen model and compare statistics with real data:

- Mean, variance, and quantiles.
- Proportion of zeros or extreme values.
- Number of times operational thresholds are exceeded.
- Dependence patterns over time or across groups.

If the model fails to reproduce important features, the mechanism or model structure must be re-examined.

## 16. Procedure for selecting a distribution

When modeling a random quantity, perform:

1. **Describe the quantity:** clearly state units, measurement method, and meaning of one observation.
2. **Determine the value domain:** integer, non-negative, in `[0,1]`, or continuous on the real line.
3. **Describe the mechanism:** fixed trial count, sampling without replacement, events over time, waiting time, sum of effects, or product of factors.
4. **Check dependence:** are trials independent; are rates or probabilities stable; are there differences across groups?
5. **Choose the distribution family:** use the mechanism as the basis, then identify parameters.
6. **State assumptions:** list the conditions required by the model.
7. **Estimate parameters:** use data or system information to estimate appropriate parameters.
8. **Check the model:** compare support, moments, shape, tail probabilities, and simulations.
9. **Check the observation mechanism:** examine whether there is censoring, truncation, rounding, omission, or multi-stage recording.
10. **Report limitations:** state cases where the model may no longer fit and the impact on conclusions.

Before concluding, ask yourself:

- Does the model originate from the data-generating mechanism or merely from the shape of a plot?
- Is the number of trials or observation interval fixed?
- Is there sampling without replacement or dependence?
- Are probabilities/rates stable across runs and groups?
- Does the distribution have a support matching the quantity?
- Are the mean, variance, and tail probabilities reasonable?
- Does the observation process lose or alter part of the data?

## 17. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Choosing a distribution just because the histogram has a familiar shape | Many different mechanisms can produce similar shapes | Start from how data is generated and check assumptions |
| Using binomial for sampling without replacement | Draws depend on each other in a finite population | Use hypergeometric or justify why binomial approximation is reasonable |
| Using Poisson for all count data | Basic Poisson requires stable rate and appropriate independence structure | Check overdispersion, heterogeneity, and dependence |
| Confusing number of trials with number of failures | Geometric and negative binomial have multiple counting conventions | Explicitly state whether counting before or including success |
| Using exponential for all positive times | Exponential assumes constant hazard | Check waiting mechanism and hazard rate; consider gamma or Weibull |
| Using normal for bounded or non-negative variables without checking negative mass | Normal has support on the entire real line | Check probability outside the valid domain and consider another model |
| Using beta for success counts out of trial counts | Beta describes continuous proportions or probability parameters; success count is count data | Use binomial for counts; use beta for unknown underlying rate when appropriate |
| Ignoring parameters changing over time | A homogeneous distribution can hide trends | Stratify or model time-varying parameters |
| Treating censored data as exact observations | Actual event time is unknown | Use censoring-aware methods in the likelihood model |
| Assuming a good fit proves the right mechanism | Many models can fit observed data similarly | Combine domain knowledge, measurement design, and out-of-sample checks |

## 18. Takeaways

- Choose a distribution from the data-generating mechanism, value domain, and observation method; not solely from histogram shape.
- Bernoulli describes a single binary trial; binomial counts successes in a fixed, independent number of trials.
- Hypergeometric fits sampling without replacement from a finite population.
- Geometric counts failures until the first success; negative binomial counts failures until the `r`-th success.
- Poisson describes event counts in an interval when rate and independence structure fit; exponential describes the first waiting time in a homogeneous Poisson process.
- Gamma describes waiting times until multiple Poisson events; Weibull is flexible for lifetimes with changing hazard.
- Uniform requires constant density on an interval; normal is often tied to sums of additive effects; lognormal is often tied to multiplicative effects; beta describes continuous proportions in `(0,1)`.
- Choosing the distribution family and estimating parameters are two distinct decisions.
- Overdispersion, excess zeros, heterogeneity, dependence, censoring, and truncation may require extended models.
- Always check support, moments, tail probabilities, assumptions, and predictive ability of the model.