# Point estimation, bias, and consistency

In the **Computer Science Mathematical Foundations** module, statistical inference uses sample data to draw conclusions about a population or a random process. **Point estimation** replaces an unknown parameter with a statistic computed from the sample. To evaluate an estimator, we usually examine bias, variance, mean squared error, and consistency as sample size grows. These concepts help distinguish a formula that gives a plausible result on one sample from a method with good long-run properties.

## 1. Population, parameter, and sample

Suppose data is generated from a distribution belonging to a model family `P_θ`, where `θ` is an unknown parameter. Examples:

- `θ=μ`: expectation of response time.
- `θ=p`: probability that a packet has an error.
- `θ=σ²`: variance of the number of operations.
- `θ=(μ,σ²)`: a parameter vector containing both mean and variance.

We observe a random sample `X₁,...,Xₙ`. In the independent and identically distributed (i.i.d.) sampling model, the `Xᵢ` are independent and share the same distribution `P_θ`.

The goal is to use sample data to infer the value of `θ`. Because the sample varies across collections, the result computed from the sample also varies. Therefore, before observing the data, an estimator is a random variable.

## 2. Statistic and point estimator

A **statistic** is a function of the sample data that does not depend on unknown parameters. A **point estimator** of `θ` is a statistic:

```text
Tₙ = T(X₁, X₂, ..., Xₙ)
```

used to estimate the parameter `θ`.

After observing a concrete sample `x₁,...,xₙ`, we substitute the data into the formula and obtain a number `tₙ`. One must distinguish:

- **Estimator:** the formula or random variable `Tₙ` before observing the sample.
- **Estimate:** the number `tₙ` obtained from an observed sample.

For example, the sample mean is:

```text
X̄ₙ = (X₁ + X₂ + ... + Xₙ) / n
```

`X̄ₙ` is an estimator of the population mean `μ`. If the observed data is `8, 10, 12, 10`, the estimate is `10`.

Point estimation produces a single number. Confidence intervals are another form of inference, aimed at expressing the uncertainty of the estimate as well; this lesson focuses on the properties of point estimators.

## 3. Bias

The bias of estimator `Tₙ` with respect to parameter `θ` is defined as:

```text
Bias_θ(Tₙ) = E_θ[Tₙ] - θ
```

The expectation `E_θ` is computed under the sampling distribution when the true parameter is `θ`.

- If `Bias_θ(Tₙ)=0` for all `θ` in the parameter space, the estimator is called **unbiased**.
- If `Bias_θ(Tₙ)>0`, the estimator is biased upward in the sense that its expectation is greater than the parameter.
- If `Bias_θ(Tₙ)<0`, the estimator is biased downward in the sense that its expectation is smaller than the parameter.

Bias is a property of the sampling method and estimator formula within the model, not merely the difference between one observed estimate and the true value.

### 3.1. Example: sample mean is unbiased

Suppose `X₁,...,Xₙ` are i.i.d. with finite expectation `μ`. Then:

```text
E[X̄ₙ]
= E[(1/n) Σᵢ Xᵢ]
= (1/n) Σᵢ E[Xᵢ]
= (1/n) · nμ
= μ
```

Therefore `X̄ₙ` is an unbiased estimator of `μ`. The proof uses only linearity of expectation and the assumption that observations have the same expectation; to compute the variance later, we will also need independence and finite variance.

### 3.2. Example: variance estimator with denominator n

Suppose `X₁,...,Xₙ` are i.i.d. with expectation `μ` and finite variance `σ²`. Consider:

```text
Vₙ = (1/n) Σᵢ₌₁ⁿ (Xᵢ - X̄ₙ)²
```

We have the identity:

```text
Σᵢ (Xᵢ-X̄ₙ)²
= Σᵢ (Xᵢ-μ)² - n(X̄ₙ-μ)²
```

Taking expectations of both sides:

```text
E[Σᵢ (Xᵢ-X̄ₙ)²]
= nσ² - n Var(X̄ₙ)
= nσ² - n(σ²/n)
= (n-1)σ²
```

Hence:

```text
E[Vₙ] = ((n-1)/n) σ²
Bias(Vₙ) = -σ²/n
```

`Vₙ` is biased downward when estimating `σ²` with finite sample size. The bias shrinks toward `0` as `n` increases.

### 3.3. Bessel's correction

To obtain an unbiased estimator of the population variance, we use denominator `n−1`:

```text
S² = (1/(n-1)) Σᵢ₌₁ⁿ (Xᵢ-X̄ₙ)², n≥2
```

From the result above:

```text
E[S²] = (1/(n-1)) (n-1)σ² = σ²
```

Using `n−1` instead of `n` is called **Bessel's correction**. It compensates for the fact that the sample mean `X̄ₙ` has already been estimated from the data itself, causing deviations around the sample mean to have a smaller expected sum of squares than deviations around the true mean.

## 4. Variance of an estimator

Bias measures the systematic deviation of an estimator's expectation; variance measures the fluctuation of the estimator across samples:

```text
Var_θ(Tₙ) = E_θ[(Tₙ - E_θ[Tₙ])²]
```

Small variance means estimated values tend to concentrate close to the estimator's own expectation. However, if that expectation is far from the true parameter, an estimator with small variance can still be substantially off.

### 4.1. Variance of the sample mean

Suppose `X₁,...,Xₙ` are independent with the same expectation `μ` and the same finite variance `σ²`. Then:

```text
Var(X̄ₙ)
= Var((1/n) Σᵢ Xᵢ)
= (1/n²) Σᵢ Var(Xᵢ)
= (1/n²) · nσ²
= σ²/n
```

The standard deviation of the sample mean estimator, commonly called the **standard error**, is:

```text
SE(X̄ₙ) = σ/√n
```

If `σ` is unknown, we usually estimate it with the sample standard deviation `S`, yielding the estimated standard error `S/√n`.

Variance decreases at rate `1/n`, while standard error decreases at rate `1/√n`. To cut the standard error in half, with model conditions held fixed, the sample size needs to increase by roughly four times.

### 4.2. Variance of the mean when observations are dependent

If observations are not independent, covariances cannot be ignored:

```text
Var(X̄ₙ)
= (1/n²) [Σᵢ Var(Xᵢ) + 2Σᵢ<ⱼ Cov(Xᵢ,Xⱼ)]
```

Positive correlation among observations can make the variance of the mean larger than in the independent case. Thus, collecting many strongly dependent records does not necessarily provide the same amount of information as the same number of independent observations.

## 5. Mean squared error (MSE)

An estimator can be both biased and variable. To combine the two sources of error, we use the **mean squared error** (MSE):

```text
MSE_θ(Tₙ) = E_θ[(Tₙ-θ)²]
```

Bias–variance decomposition:

```text
MSE_θ(Tₙ) = Var_θ(Tₙ) + Bias_θ(Tₙ)²
```

Proof by adding and subtracting the estimator's expectation:

```text
Tₙ-θ = (Tₙ-E[Tₙ]) + (E[Tₙ]-θ)
```

When squaring and taking expectations, the cross term equals `0` because `E[Tₙ-E[Tₙ]]=0`. The remaining two terms are the variance and the squared bias, respectively.

Small MSE indicates small mean squared error under the model. When comparing two estimators, one should not look only at unbiasedness; a slightly biased estimator with sufficiently smaller variance can have lower MSE.

## 6. Example comparing two estimators

Suppose `T₁` is an unbiased estimator of `θ` with variance `4`. Another estimator `T₂` has bias `1` and variance `1`.

```text
MSE(T₁) = 4 + 0² = 4
MSE(T₂) = 1 + 1² = 2
```

`T₂` is biased upward by one unit, but its MSE is smaller. If the goal is to minimize mean squared error, `T₂` is better by this criterion.

There is no single best estimator across all criteria. One may care about unbiasedness, MSE, robustness to outliers, computational cost, or generalizability; the choice depends on the goal and model.

## 7. Consistency

A sequence of estimators `Tₙ` of parameter `θ` is called **consistent in probability** (weakly consistent) if as sample size grows, the probability of differing from the true parameter by a fixed amount goes to `0`:

```text
∀ ε>0: P_θ(|Tₙ-θ|>ε) → 0 khi n→∞
```

Notation:

```text
Tₙ →ᵖ θ
```

Meaning: with a sufficiently large sample size, the estimator has an increasingly high probability of lying within an arbitrarily small neighborhood around the true parameter.

Consistency is an asymptotic property describing the behavior of the entire sequence of estimators as more data arrives. It does not guarantee that every finite sample yields a result close to the true parameter.

### 7.1. Almost sure convergence

A stronger condition is almost sure convergence:

```text
P(limₙ→∞ Tₙ = θ) = 1
```

Almost sure convergence implies convergence in probability. In introductory statistics, consistency is usually stated in probability; when almost sure convergence is proved, we have a stronger result.

## 8. The sample mean is a consistent estimator

Suppose `X₁,...,Xₙ` are i.i.d., `E[Xᵢ]=μ` and `Var(Xᵢ)=σ²<∞`. The sample mean:

```text
X̄ₙ = (1/n) Σᵢ Xᵢ
```

has:

```text
E[X̄ₙ]=μ
Var(X̄ₙ)=σ²/n
```

By Chebyshev's inequality, for every `ε>0`:

```text
P(|X̄ₙ-μ|≥ε)
≤ Var(X̄ₙ)/ε²
= σ²/(nε²)
```

As `n→∞`, the right-hand side goes to `0`. Because probability is always non-negative, we have:

```text
P(|X̄ₙ-μ|≥ε) → 0
```

Thus `X̄ₙ` is consistent in probability for `μ`. This result is also a consequence of the weak law of large numbers.

## 9. Estimating success proportion

Suppose `Xᵢ` is the indicator variable for the `i`-th trial succeeding:

```text
Xᵢ = 1 nếu lần thử i thành công
Xᵢ = 0 nếu lần thử i thất bại
P(Xᵢ=1)=p
```

If Bernoulli trials are independent with the same probability `p`, the sample success proportion is:

```text
p̂ₙ = (1/n) Σᵢ Xᵢ
```

Since `E[Xᵢ]=p` and `Var(Xᵢ)=p(1-p)`, we have:

```text
E[p̂ₙ] = p
Var(p̂ₙ) = p(1-p)/n
```

Hence `p̂ₙ` is unbiased and consistent in probability. This is the natural estimator for error rate, request success rate, or test pass rate.

For example, in `200` independent requests there are `12` failed requests; the estimated error rate is:

```text
p̂ = 12/200 = 0.06 = 6%
```

The number `6%` is the estimate on the sample; the true population proportion remains unknown exactly.

## 10. Unbiasedness does not imply consistency

An unbiased estimator has expectation equal to the true parameter at every sample size, yet its fluctuation may still fail to decrease as `n` grows.

For example, if `X₁,...,Xₙ` are i.i.d. with expectation `μ` and finite variance, set:

```text
Tₙ = X₁
```

For all `n`, we have `E[Tₙ]=μ`, so `Tₙ` is unbiased. However, the distribution of `Tₙ` does not change as new observations are added; its variance remains `σ²` instead of going to `0`. If `σ²>0`, the probability `P(|X₁-μ|>ε)` generally does not go to `0`. Therefore `Tₙ` is not consistent.

This example shows that merely increasing data size does not help an estimator if the formula still uses only a single fixed observation.

## 11. Consistency does not require unbiasedness at every sample size

An estimator can be biased at every finite sample size yet still be consistent if both its bias and variability vanish as `n` increases.

Returning to the variance estimator with denominator `n`:

```text
Vₙ = (1/n) Σᵢ (Xᵢ-X̄ₙ)²
E[Vₙ] = ((n-1)/n)σ²
Bias(Vₙ) = -σ²/n
```

The bias goes to `0`. If the i.i.d. sample has finite variance and appropriate moment conditions, the law of large numbers applies to the sample mean and the mean of squares; hence `Vₙ` converges to `σ²` in probability (and under corresponding standard conditions, almost surely). Therefore `Vₙ` is a consistent estimator even though it is biased at finite sample sizes.

## 12. Common sufficient condition for proving consistency

A simple criterion uses MSE. If:

```text
MSE_θ(Tₙ) = E_θ[(Tₙ-θ)²] → 0
```

then for every `ε>0`, by Markov's inequality applied to `(Tₙ-θ)²`:

```text
P_θ(|Tₙ-θ|≥ε)
= P_θ((Tₙ-θ)²≥ε²)
≤ MSE_θ(Tₙ)/ε²
→ 0
```

Thus `Tₙ` is consistent in probability.

Because `MSE=Var+Bias²`, a common proof strategy is to show:

```text
Bias_θ(Tₙ) → 0
Var_θ(Tₙ) → 0
```

This is a convenient sufficient condition, not a necessary condition in all cases. A sequence of estimators can still converge in probability even if MSE is not finite or does not go to `0`.

## 13. Maximum likelihood estimation and the variance example

The **maximum likelihood estimation** (MLE) method chooses the parameter that maximizes the likelihood function of the observed data:

```text
L(θ; x₁,...,xₙ) = ∏ᵢ f_θ(xᵢ)
θ̂_MLE = argmax_θ L(θ; x₁,...,xₙ)
```

In practice, one usually maximizes log-likelihood because a sum of logs is easier to compute and more numerically stable than a product of many small probabilities.

MLE can have finite-sample bias. For example, with an i.i.d. sample from a normal distribution `N(μ,σ²)` where both `μ,σ²` are unknown, the MLE of variance is:

```text
σ̂²_MLE = (1/n) Σᵢ (Xᵢ-X̄ₙ)²
```

This is precisely `Vₙ`, with expectation:

```text
E[σ̂²_MLE] = ((n-1)/n)σ²
```

Therefore the variance MLE is biased downward at finite sample sizes. Multiplying by `n/(n−1)` yields the unbiased estimator `S²`.

In many regular models, MLE has consistency and good asymptotic properties, but this must not be assumed true for every model. One must check parameter identifiability, model correctness, and regularity conditions.

## 14. Bias, variance, and sample size

As sample size increases, the variance of many estimators decreases, though the rate of decrease depends on data structure and method.

- For an i.i.d. sample mean with finite variance, `Var(X̄ₙ)=σ²/n`.
- The standard error decreases at rate `1/√n`.
- An estimator can have finite-sample bias that converges to `0`.
- An unbiased estimator can still have large variance.
- Increasing the number of observations does not fix bias from unrepresentative sampling, systematic measurement error, or model misspecification.

Therefore, sampling error must be distinguished from errors due to study design and model assumptions. Consistency under a model does not automatically guarantee that data collected in practice is free of bias.

## 15. Comparing properties

| Property | Question answered | Definition or criterion |
|---|---|---|
| Unbiasedness | Does the average of the estimator equal the true parameter? | `E[Tₙ]=θ` |
| Bias | How far does the expectation deviate from the parameter? | `E[Tₙ]-θ` |
| Variance | How strongly does the estimator fluctuate around its expectation? | `Var(Tₙ)` |
| MSE | What is the mean squared error relative to the true parameter? | `Var(Tₙ)+Bias(Tₙ)²` |
| Consistency | As more data arrives, does the estimator approach the true parameter? | `Tₙ→ᵖθ` |

No single property fully describes the quality of every estimator. One must choose criteria aligned with the inference goal.

## 16. Synthesis example: monitoring a service's error rate

An operations team samples `n` independent requests from a service. Set `Xᵢ=1` if the `i`-th request fails, and `0` if it succeeds. Suppose the true error rate is a constant `p` during the sampling period.

Error rate estimator:

```text
p̂ₙ = (1/n) Σᵢ Xᵢ
```

Properties:

```text
E[p̂ₙ] = p
Bias(p̂ₙ) = 0
Var(p̂ₙ) = p(1-p)/n
MSE(p̂ₙ) = p(1-p)/n
```

Because variance goes to `0`, by Chebyshev:

```text
P(|p̂ₙ-p|≥ε) ≤ p(1-p)/(nε²) → 0
```

Hence the sample error rate is an unbiased and consistent estimator in this model.

If the system changes configuration midway through sampling, the failure probability may no longer stay constant. In that case, the sample may mix multiple regimes and a single average rate no longer accurately describes the current state. One must redefine the target population or build a time-varying model.

## 17. Common mistakes

1. **Confusing estimator with estimate:** the formula is a random variable; the number computed from a sample is a concrete outcome.
2. **Calling an estimator unbiased just because one sample is close to the parameter:** unbiasedness is an equality of expectation over the sampling distribution.
3. **Assuming unbiasedness means accuracy in every sample:** an unbiased estimator can still fluctuate strongly.
4. **Assuming unbiasedness implies consistency:** for example `Tₙ=X₁` is unbiased but does not converge to `μ` if variance is positive.
5. **Assuming consistency requires unbiasedness:** the variance estimator using denominator `n` is finite-sample biased yet consistent under suitable conditions.
6. **Confusing variance with standard error:** standard error is the square root of the estimator's variance.
7. **Forgetting the squared-bias term in MSE:** MSE includes both variance and squared bias.
8. **Using the formula `Var(X̄ₙ)=σ²/n` when data is dependent:** when dependence exists, covariances must be included.
9. **Treating MSE converging to `0` as a necessary condition:** it is a convenient sufficient condition for implying consistency.
10. **Assuming MLE is always unbiased:** MLE can be biased at finite sample sizes.
11. **Assuming MLE is always consistent:** MLE consistency requires appropriate model conditions.
12. **Confusing increasing sample size with eliminating all bias:** unrepresentative data or systematic measurement errors still cause bias.
13. **Failing to state the parameter and model:** bias and consistency are always evaluated relative to a parameter and an assumed distribution.

## 18. Procedure for evaluating an estimator

1. Identify the target parameter `θ` and the data-generating model.
2. State the sample `X₁,...,Xₙ` and assumptions such as i.i.d., finite moments, or dependence structure.
3. Write the estimator formula `Tₙ` and identify what random variable it is.
4. Compute `E_θ[Tₙ]` to determine bias.
5. Compute `Var_θ[Tₙ]` to assess variability.
6. Combine into `MSE=Var+Bias²` if the criterion is mean squared error.
7. Examine the limit as `n→∞` to check consistency.
8. If using the sufficient condition of MSE going to `0`, prove it via Markov or Chebyshev.
9. Check whether model conditions are reasonable in the application.
10. Interpret the result according to the practical objective, without generalizing beyond assumptions.

## 19. Self-check

1. What is a point estimator? Answer: a statistic computed from a sample used to estimate an unknown parameter.
2. How is bias defined? `Bias(Tₙ)=E[Tₙ]-θ`.
3. When is an estimator unbiased? When its expectation equals the true parameter for all parameter values in the model.
4. What does variance measure? The degree of fluctuation of an estimator around its own expectation.
5. Into what components does MSE decompose? `Var(Tₙ)+Bias(Tₙ)²`.
6. What is the expectation of the sample mean? `μ` if observations have the same finite expectation `μ`.
7. What is the variance of the i.i.d. sample mean? `σ²/n` if variance is finite.
8. What does consistency in probability mean? For every `ε>0`, the probability of differing by at least `ε` goes to `0` as `n` increases.
9. Is an unbiased estimator necessarily consistent? No.
10. Can a finite-sample biased estimator be consistent? Yes; for example, the variance estimator using denominator `n`.
11. Why is denominator `n−1` used in the unbiased sample variance? Because the sum of squared deviations around the sample mean has expectation `(n−1)σ²`.
12. Does MSE going to `0` imply consistency? Yes, by Markov's inequality applied to squared error.
13. Which denominator does the MLE of variance for a normal sample with unknown mean use? Denominator `n`; therefore it is biased downward at finite sample sizes.
14. Does increasing sample size eliminate selection bias? No; proper sampling design and control of systematic bias are required.

Point estimation is a statistic used to infer an unknown parameter. Bias describes systematic deviation of the expectation, variance describes fluctuation, MSE combines the two error sources, and consistency describes the ability to approach the true parameter as sample size grows. When evaluating a method, clearly state the model and assumptions, compute finite-sample quantities, and then check asymptotic limits.
