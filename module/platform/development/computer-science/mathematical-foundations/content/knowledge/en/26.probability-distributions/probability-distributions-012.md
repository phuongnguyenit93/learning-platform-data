# Approximations between distributions and validity conditions

In probability problems, we often know an exact model, yet computing probabilities from that model can be time-consuming or difficult with large parameters. In such cases, another distribution with a simpler formula can be used to **approximate** the original distribution. For example, the Poisson distribution approximates the binomial distribution when events are rare; the normal distribution approximates the binomial distribution when the number of trials is sufficiently large; the binomial distribution approximates the hypergeometric distribution when the sample accounts for only a small fraction of the population.

Choosing an approximation must be based on the data-generating mechanism, the parameters, and the quantity to compute. A rule of thumb such as “sufficiently large parameters” does not guarantee every probability is well approximated, especially in the tails of the distribution. This lesson presents commonly used approximation relationships, conditions for application, continuity correction, and how to verify results.

## 1. Why approximate distributions?

A probability distribution describes the law of a random variable. If the exact distribution is known, we can compute probabilities, expected values, variances, or tail probabilities. However:

- The exact formula may contain very large combinatorial coefficients.
- Direct computation may cause numerical overflow or loss of precision.
- Many probability values may need to be computed for large parameters.
- A simpler model may give an approximate result that is accurate enough for the analysis goal.

For example, if \(X\sim\operatorname{Binomial}(n,p)\), the probability of exactly \(k\) successes is:

\[
P(X=k)=\binom nkp^k(1-p)^{n-k}.
\]

When \(n\) is large, computing binomial coefficients and powers can be inconvenient. Under certain conditions, we can replace the binomial distribution with Poisson or normal to compute more quickly.

**Approximating a distribution** means using another distribution to estimate probabilities or characteristics of the original distribution. It does not make the two distributions identical.

## 2. Distributions to remember

### 2.1. Binomial distribution

A random variable \(X\) has a binomial distribution with \(n\) independent trials, each trial succeeding with probability \(p\):

\[
X\sim\operatorname{Binomial}(n,p).
\]

Probability mass function:

\[
P(X=k)=\binom nkp^k(1-p)^{n-k},
\quad k=0,1,\ldots,n.
\]

Expected value and variance:

\[
E[X]=np,\qquad
\operatorname{Var}(X)=np(1-p).
\]

Set \(q=1-p\) to write the variance compactly as \(npq\).

### 2.2. Poisson distribution

A random variable \(Y\) has a Poisson distribution with parameter \(\lambda>0\):

\[
Y\sim\operatorname{Poisson}(\lambda).
\]

Probability mass function:

\[
P(Y=k)=e^{-\lambda}\frac{\lambda^k}{k!},
\quad k=0,1,2,\ldots.
\]

Expected value and variance both equal \(\lambda\):

\[
E[Y]=\lambda,\qquad
\operatorname{Var}(Y)=\lambda.
\]

Poisson typically models the number of occurrences of an event in a time interval, spatial region, or observation unit when events are relatively rare and have a stable average intensity.

### 2.3. Normal distribution

A random variable \(Z\) has a normal distribution with mean \(\mu\) and variance \(\sigma^2\):

\[
Z\sim N(\mu,\sigma^2).
\]

Standardization:

\[
W=\frac{Z-\mu}{\sigma}\sim N(0,1).
\]

The cumulative distribution function of the standard normal is denoted \(\Phi(z)\). Because the normal distribution is continuous whereas binomial and Poisson are discrete, approximating probabilities at integers usually requires continuity correction.

### 2.4. Hypergeometric distribution

Consider a population of \(N\) elements, of which \(K\) elements belong to the type being counted. Randomly select \(n\) elements **without replacement**. The number of elements of the target type in the sample follows a hypergeometric distribution:

\[
X\sim\operatorname{Hypergeometric}(N,K,n).
\]

Probability mass function:

\[
P(X=k)=
\frac{\binom Kk\binom{N-K}{n-k}}{\binom Nn}.
\]

Set \(p=K/N\). Expected value and variance:

\[
E[X]=np,
\]

\[
\operatorname{Var}(X)
=np(1-p)\frac{N-n}{N-1}.
\]

The factor:

\[
\frac{N-n}{N-1}
\]

is called the finite population correction. It reflects that sampling without replacement makes selections dependent on one another.

## 3. Approximating binomial by Poisson

### 3.1. Conditions and formula

If:

- The number of trials \(n\) is large.
- The success probability \(p\) in each trial is small.
- The product \(\lambda=np\) is finite and computable.

then:

\[
\boxed{
\operatorname{Binomial}(n,p)
\approx
\operatorname{Poisson}(\lambda=np).
}
\]

Therefore:

\[
\boxed{
P(X=k)\approx e^{-np}\frac{(np)^k}{k!}.
}
\]

The idea is that each trial rarely succeeds, yet there are many trials; the total number of successes can be approximately described by the number of events in a Poisson process.

### 3.2. Why is the parameter \(np\)?

The binomial distribution has expected value \(np\). The Poisson distribution has expected value \(\lambda\). Choosing:

\[
\lambda=np
\]

gives both distributions the same expected value. When \(p\) is small, the binomial variance:

\[
np(1-p)\approx np=\lambda,
\]

is also close to the Poisson variance.

### 3.3. Rule of thumb

A commonly used guideline is \(n\) fairly large and \(p\) small, such as \(n\ge100\), \(p\le0.05\), while \(\lambda=np\) is not too large. This is only a rule of thumb, not a sufficient condition for every problem.

Accuracy also depends on the value \(k\), the tail probability to compute, and the acceptable error. If \(p\) is not small or very accurate probabilities are needed, the exact binomial formula or a numerically stable computation tool should be used.

### 3.4. Example: number of lost packets

A system sends \(n=100\) independent packets. Each packet has a loss probability \(p=0.02\). Let \(X\) be the number of lost packets:

\[
X\sim\operatorname{Binomial}(100,0.02).
\]

We have:

\[
\lambda=np=100\cdot0.02=2.
\]

Approximation:

\[
X\approx\operatorname{Poisson}(2).
\]

Probability that no packets are lost:

\[
P(X=0)\approx e^{-2}\approx0.1353.
\]

Probability that at most one packet is lost:

\[
\begin{aligned}
P(X\le1)
&\approx P(Y=0)+P(Y=1)\\
&=e^{-2}+2e^{-2}\\
&=3e^{-2}\\
&\approx0.4060.
\end{aligned}
\]

These are approximate values. If operational decisions depend on a small error, compare with exact binomial probabilities.

## 4. Approximating binomial by normal

### 4.1. Conditions and formula

When the number of trials is sufficiently large and both the expected number of successes and expected number of failures are sufficiently large:

\[
np\quad\text{and}\quad n(1-p)
\]

then the normal approximation can be used:

\[
\boxed{
\operatorname{Binomial}(n,p)
\approx N(np,np(1-p)).
}
\]

The mean and variance of the approximating normal distribution are taken equal to the mean and variance of the binomial distribution.

A common rule of thumb requires:

\[
np\ge5,\qquad n(1-p)\ge5.
\]

In problems requiring better accuracy, a threshold of 10 or larger is often used. This is not a theorem guaranteeing small error for every probability; skewness and tail regions must be considered.

### 4.2. Continuity correction

The binomial distribution takes only integer values, while the normal distribution takes all real values. When converting a discrete probability to an area under the normal curve, use a **continuity correction** of \(0.5\).

If \(X\) is an integer variable and \(Y\) is the approximating normal variable, we commonly use:

| Discrete probability | Continuous approximation |
|---|---|
| \(P(X\le k)\) | \(P(Y\le k+0.5)\) |
| \(P(X<k)\) | \(P(Y\le k-0.5)\) |
| \(P(X\ge k)\) | \(P(Y\ge k-0.5)\) |
| \(P(X>k)\) | \(P(Y\ge k+0.5)\) |
| \(P(a\le X\le b)\) | \(P(a-0.5\le Y\le b+0.5)\) |

This correction generally improves the approximation, especially for cumulative probabilities or integer intervals.

### 4.3. Example: number of successes

Suppose:

\[
X\sim\operatorname{Binomial}(100,0.5).
\]

Then:

\[
\mu=np=50,\qquad
\sigma^2=np(1-p)=25,\qquad
\sigma=5.
\]

We want to estimate:

\[
P(45\le X\le55).
\]

Using continuity correction:

\[
P(44.5\le Y\le55.5),
\qquad Y\sim N(50,25).
\]

Standardize:

\[
P\left(
\frac{44.5-50}{5}\le W\le
\frac{55.5-50}{5}
\right)
=P(-1.1\le W\le1.1).
\]

Therefore:

\[
\begin{aligned}
P(45\le X\le55)
&\approx\Phi(1.1)-\Phi(-1.1)\\
&\approx0.7287.
\end{aligned}
\]

### 4.4. When should the normal approximation to the binomial not be used?

Do not rely on a simple normal approximation if:

- \(np\) is too small or \(n(1-p)\) is too small.
- \(p\) is very close to 0 or 1, making the distribution strongly skewed.
- The probability at a rare tail value is needed.
- Small errors have a major impact on decisions.

In the case where \(p\) is small and \(np\) is moderate, the Poisson approximation may be more suitable.

## 5. Approximating Poisson by normal

### 5.1. Conditions and formula

If:

\[
Y\sim\operatorname{Poisson}(\lambda)
\]

and \(\lambda\) is sufficiently large, we can use:

\[
\boxed{
Y\approx N(\lambda,\lambda).
}
\]

The Poisson distribution has:

\[
E[Y]=\lambda,\qquad
\operatorname{Var}(Y)=\lambda.
\]

As \(\lambda\) increases, the Poisson distribution becomes less right-skewed and has a shape closer to normal. The standardized skewness of Poisson is \(1/\sqrt{\lambda}\), so skewness decreases as \(\lambda\) increases.

### 5.2. Rule of thumb and continuity correction

The threshold \(\lambda\ge10\) is often used as a preliminary check; \(\lambda\ge20\) or larger typically gives a better approximation. No single threshold fits every tail probability.

Because Poisson is discrete, continuity correction should still be applied. For example:

\[
P(Y\le k)\approx
P(Z\le k+0.5),
\quad Z\sim N(\lambda,\lambda).
\]

### 5.3. Example

Suppose the number of requests arriving in a time interval follows:

\[
Y\sim\operatorname{Poisson}(100).
\]

We want to estimate \(P(90\le Y\le110)\). Use:

\[
Z\sim N(100,100),\qquad \sigma=10.
\]

Continuity correction:

\[
P(89.5\le Z\le110.5).
\]

Standardize:

\[
P(-1.05\le W\le1.05)
=\Phi(1.05)-\Phi(-1.05)
\approx0.7063.
\]

## 6. Approximating hypergeometric by binomial

### 6.1. Sampling mechanism

The hypergeometric distribution arises when sampling **without replacement** from a finite population. Selections depend on one another because after each draw, the remaining composition of the population changes.

If the population is large and the sample size is small compared to the population, the effect of not replacing will be small. Then the selections can be approximated as independent:

\[
\boxed{
\operatorname{Hypergeometric}(N,K,n)
\approx
\operatorname{Binomial}\left(n,p=\frac KN\right).
}
\]

Where \(p=K/N\) is the proportion of elements of the counted type in the population.

### 6.2. Conditions for use

A common rule of thumb is a sampling fraction:

\[
\frac nN\le0.05
\]

(sample size at most 5% of the population). Some contexts accept a 10% threshold, but accuracy depends on requirements and population composition.

Comparing variances:

\[
\operatorname{Var}(X_{\text{hyper}})
=np(1-p)\frac{N-n}{N-1},
\]

whereas:

\[
\operatorname{Var}(X_{\text{bin}})
=np(1-p).
\]

When \(n/N\) is small, the finite population correction factor is close to 1, so the variances are close to each other. If the sampling fraction is large, the binomial distribution can overestimate dispersion compared to the hypergeometric.

### 6.3. Example

A warehouse has \(N=1000\) products, of which \(K=200\) are defective. Randomly select \(n=20\) products without replacement and count the number of defective products \(X\).

Exact model:

\[
X\sim\operatorname{Hypergeometric}(1000,200,20).
\]

Defect proportion:

\[
p=\frac{200}{1000}=0.2.
\]

Sampling fraction:

\[
\frac{20}{1000}=0.02=2\%.
\]

Because the sampling fraction is small, we can approximate:

\[
X\approx\operatorname{Binomial}(20,0.2).
\]

Both have expected value:

\[
E[X]=20\cdot0.2=4.
\]

Binomial variance is:

\[
20\cdot0.2\cdot0.8=3.2.
\]

Hypergeometric variance is:

\[
3.2\cdot\frac{980}{999}\approx3.139.
\]

The two variances are quite close, consistent with using binomial as a preliminary approximation.

## 7. Approximating hypergeometric by normal

When expected counts are sufficiently large, one can directly approximate the hypergeometric distribution by a normal distribution with the same expected value and variance:

\[
\boxed{
X\approx N\left(
np,\ np(1-p)\frac{N-n}{N-1}
\right).
}
\]

Where \(p=K/N\). One must check that the distribution is not too skewed and both the number of target-type elements and non-target elements in the sample are sufficiently large. A preliminary check is:

\[
np\ge5,\qquad n(1-p)\ge5,
\]

while also considering the finite population correction and the location of the probability to compute.

Because a hypergeometric variable takes integer values, when using normal one should apply continuity correction as with binomial.

If the sampling fraction is large, do not drop the factor:

\[
\frac{N-n}{N-1}.
\]

If \(n=N\), the entire population is selected and the number of counted elements equals \(K\) with certainty; the variance equals 0. The normal approximation is then inappropriate.

## 8. Summary table of approximation relationships

| Original distribution | Approximating distribution | Typical conditions | Approximating parameters |
|---|---|---|---|
| Binomial \(\operatorname{Bin}(n,p)\) | Poisson | \(n\) large, \(p\) small, \(np\) finite | \(\lambda=np\) |
| Binomial \(\operatorname{Bin}(n,p)\) | Normal | \(np\) and \(n(1-p)\) sufficiently large | \(\mu=np,\ \sigma^2=np(1-p)\) |
| Poisson \(\operatorname{Pois}(\lambda)\) | Normal | \(\lambda\) large | \(\mu=\lambda,\ \sigma^2=\lambda\) |
| Hypergeometric \(\operatorname{Hyper}(N,K,n)\) | Binomial | Large population, small sampling fraction | \(n,\ p=K/N\) |
| Hypergeometric \(\operatorname{Hyper}(N,K,n)\) | Normal | Both expected counts sufficiently large, not too skewed | \(\mu=np,\ \sigma^2=np(1-p)(N-n)/(N-1)\) |

The thresholds in the table are practical guidelines. They do not replace checking error for a specific problem.

## 9. How to choose an approximation model

The following procedure can be used:

1. **Identify the data-generating mechanism.** Are trials independent? Is sampling with or without replacement? Is the variable counting successes or events in an interval?
2. **Write the exact distribution first.** For example, binomial, hypergeometric, or Poisson.
3. **Compute key parameters.** For binomial, compute \(np\) and \(n(1-p)\); for hypergeometric, compute \(n/N\); for Poisson, examine \(\lambda\).
4. **Choose the appropriate approximation.** Rare events suggest Poisson; sufficiently large success and failure counts suggest normal; small sampling fraction suggests binomial instead of hypergeometric.
5. **Use continuity correction** when converting a discrete variable to normal.
6. **Verify results.** Probabilities must lie in \([0,1]\), cumulative probabilities must be non-decreasing, and mean/variance parameters must be reasonable.
7. **Compare with the exact model** if possible, especially when results affect critical decisions.

One should not choose a distribution solely because its formula is easy to compute. The approximating model must reflect the true mechanism of the trial.

## 10. Errors and limitations of approximations

### 10.1. An approximation good in the center is not necessarily good in the tail

A normal distribution may describe the region around the mean of a binomial distribution fairly well yet still be significantly wrong for extremely rare probabilities. This matters in reliability, safety, and incident detection problems.

### 10.2. Approximations do not preserve every feature

Two distributions with the same expected value and variance can still have different shapes, especially regarding skewness, domain of values, and tail probabilities. For example:

- Binomial only takes values from 0 to \(n\).
- Poisson takes non-negative integers unbounded above.
- Normal can take any real value, including negative values.

Therefore, a normal approximation for a count variable may assign some probability mass to negative values or outside the valid domain. When that probability mass is significant, the approximation is inappropriate.

### 10.3. Continuity correction cannot fix every error

The \(0.5\) correction adjusts for the difference between discrete and continuous domains, but cannot fix large skewness or overly small parameters.

### 10.4. Use the exact formula when needed

If \(n\) is not large, one can compute the PMF or CDF directly. For large parameters, log-gamma functions, numerically stable algorithms, or validated statistical libraries should be used to avoid overflow and rounding errors.

## 11. Example choosing between Poisson and normal for binomial

Suppose there are \(n=200\) independent trials.

**Case A:** \(p=0.01\).

\[
np=2,\qquad n(1-p)=198.
\]

The expected number of successes is small and the distribution is right-skewed. A Poisson approximation with \(\lambda=2\) is usually more appropriate than a simple normal approximation.

**Case B:** \(p=0.5\).

\[
np=100,\qquad n(1-p)=100.
\]

Both expected counts are large; the normal approximation:

\[
N(100,50)
\]

is a natural choice. When computing probabilities on integers, use continuity correction.

**Case C:** \(p=0.98\).

\[
np=196,\qquad n(1-p)=4.
\]

The expected number of failures is small. The normal approximation can be poor because the distribution is skewed toward the upper boundary. One can consider the number of failures \(Y=n-X\), where \(Y\sim\operatorname{Binomial}(200,0.02)\), and then use a Poisson approximation with parameter \(4\) if the required accuracy permits.

This example shows why both sides \(np\) and \(n(1-p)\) must be checked, not just looking at \(n\).

## 12. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using Poisson for binomial just because \(n\) is large | Also requires small \(p\) and appropriate \(\lambda=np\) | Check all of \(n,p,np\) |
| Using normal for binomial just because \(n\) is large | If \(p\) is near 0 or 1, the distribution can be strongly skewed | Check \(np\) and \(n(1-p)\) |
| Forgetting continuity correction | A discrete variable is replaced by a continuous variable | Adjust bounds by adding or subtracting 0.5 |
| Using Poisson with the wrong parameter | Poisson approximating binomial uses \(\lambda=np\) | Compute the product \(np\) accurately |
| Approximating hypergeometric by binomial when sample is large | Dependence from non-replacement is significant | Check fraction \(n/N\) and the correction factor |
| Dropping finite population correction in hypergeometric variance | Misestimates dispersion | Keep \((N-n)/(N-1)\) when using normal |
| Assuming equal mean and variance means identical distribution | Shape and tails can still differ | Examine domain, skewness, and target error |
| Using central approximation for extremely rare probabilities | Relative error in tails can be large | Use exact formula or specialized tail methods |
| Treating thresholds 5, 10, or 100 as laws | These are rules of thumb | Evaluate according to required accuracy |
| Ignoring the sampling mechanism | With and without replacement create different dependencies | Model the mechanism before choosing a distribution |

## 13. Self-check exercises

**Question 1.** When can \(\operatorname{Binomial}(n,p)\) be approximated by \(\operatorname{Poisson}(\lambda)\)? What does the parameter \(\lambda\) equal?

**Question 2.** A system executes 500 independent trials, each with failure probability 0.004. Choose an approximating distribution to model the number of failures and determine its parameter.

**Question 3.** State the rule-of-thumb condition for approximating binomial by normal and write the mean and variance of the approximating normal distribution.

**Question 4.** If \(X\) is a binomial variable, write the continuity-corrected approximation for \(P(X\le k)\).

**Question 5.** When can the hypergeometric distribution be approximated by the binomial distribution? Explain the role of \(n/N\).

**Question 6.** Write the exact variance of the hypergeometric distribution and compare it with the approximating binomial variance.

**Question 7.** A Poisson variable has parameter \(\lambda=64\). Write the approximating normal distribution and standard deviation.

**Question 8.** Why might the normal approximation be inappropriate when \(p\) is very close to 0?

### Suggested answers

1. When \(n\) is large, \(p\) is small, and \(np\) is finite; \(\lambda=np\).
2. \(n=500,p=0.004\), so \(\lambda=np=2\). \(\operatorname{Poisson}(2)\) can be used as an approximation.
3. Check \(np\ge5\) and \(n(1-p)\ge5\) (a threshold of 10 is more conservative); use \(N(np,np(1-p))\).
4. \(P(X\le k)\approx P(Y\le k+0.5)\), with \(Y\sim N(np,np(1-p))\).
5. When the population is large and the sampling fraction \(n/N\) is small; non-replacement then introduces only weak dependence.
6. \(\operatorname{Var}(X)=np(1-p)(N-n)/(N-1)\); the binomial variance is \(np(1-p)\), which is larger because it omits the finite population correction.
7. \(Y\approx N(64,64)\), standard deviation \(\sigma=8\).
8. The expected number of successes \(np\) may be too small, making the distribution right-skewed and concentrated near 0; a symmetric normal distribution may assign significant probability to negative values.

## Conclusion

Common approximation relationships include binomial to Poisson when \(n\) is large and \(p\) is small, binomial to normal when both \(np\) and \(n(1-p)\) are sufficiently large, Poisson to normal when \(\lambda\) is large, and hypergeometric to binomial when the sampling fraction from the population is small. When using normal for discrete variables, continuity correction generally improves results. Parameter thresholds are only guidelines; one must consider the sampling mechanism, skewness, target probability region, and acceptable error. When accuracy matters or probabilities lie in the tail, cross-check against the exact distribution or numerically stable methods.