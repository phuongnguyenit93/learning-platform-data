# Normal distribution and standardization

## 1. Why is the normal distribution important?

Many measured quantities in science and engineering tend to cluster around a central level, while very low or very high values appear less frequently. Examples include measurement errors, fluctuations in processing time when a system operates stably, or the heights of a group of people in a relatively homogeneous population. In appropriate models, the normal distribution describes this form of variation using two parameters: the mean and the standard deviation.

The normal distribution is also important because it appears in many results in probability and statistics, especially the central limit theorem. Standardization brings any normal variable onto the same standard scale, allowing us to use a single common probability table to compute probabilities, compare values, and find thresholds.

Not all bell-shaped data follows a normal distribution, and not all measured quantities fit this model. One must understand the assumptions before using the formulas.

## 2. Definition of the normal distribution

A continuous random variable \(X\) has a **normal distribution** with mean \(\mu\) and variance \(\sigma^2\), denoted

\[
X\sim\mathcal N(\mu,\sigma^2),
\]

if its probability density is

\[
\boxed{
f_X(x)=\frac{1}{\sigma\sqrt{2\pi}}
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right),
\quad -\infty<x<\infty
}
\]

where \(\mu\in\mathbb R\) and \(\sigma>0\). The standard deviation is \(\sigma\), which is the square root of the variance.

The two parameters play different roles:

- \(\mu\) determines the center position of the curve.
- \(\sigma\) determines the dispersion: the larger \(\sigma\) is, the wider and lower the curve becomes; the smaller \(\sigma\) is, the more concentrated the curve is around \(\mu\).

### 2.1. Shape and properties

The normal density curve has the following characteristics:

1. Symmetric about the line \(x=\mu\).
2. Attains its maximum at \(x=\mu\), where the mean, median, and mode all equal \(\mu\).
3. Total area under the curve equals 1.
4. Both tails extend infinitely in both directions; the density approaches 0 but does not touch the horizontal axis at any finite value.
5. Inflection points lie at \(\mu-\sigma\) and \(\mu+\sigma\).

Because \(X\) is a continuous variable, the probability at a single point equals 0:

\[
P(X=\mu)=0.
\]

Probability is computed as the area under the curve over an interval. For example:

\[
P(a\le X\le b)=\int_a^b f_X(x)\,dx.
\]

For a continuous distribution, using less-than or less-than-or-equal signs at the endpoints does not change the probability.

### 2.2. Roles of the two parameters

Two normal distributions with the same \(\mu\) but different standard deviations have the same center, yet different levels of dispersion. Two distributions with the same \(\sigma\) but different \(\mu\) have the same shape and width, but lie at different positions.

For example, if processing time \(X\sim\mathcal N(100,10^2)\) milliseconds, then the mean is 100 ms and the standard deviation is 10 ms. If another system has time \(Y\sim\mathcal N(100,20^2)\), both have the same mean level, but \(Y\) varies more widely.

## 3. Standard normal distribution

A special case of the normal distribution is the **standard normal distribution**, having mean 0 and variance 1:

\[
\boxed{Z\sim\mathcal N(0,1).}
\]

The density of \(Z\) is

\[
\phi(z)=\frac{1}{\sqrt{2\pi}}e^{-z^2/2}.
\]

The standard normal cumulative distribution function is denoted \(\Phi(z)\):

\[
\boxed{
\Phi(z)=P(Z\le z)
=\frac{1}{\sqrt{2\pi}}\int_{-\infty}^{z}e^{-t^2/2}\,dt
}.
\]

There is no simple elementary expression for this integral. In practice, we look up a standard normal table or use a calculator and statistical software.

By symmetry around 0:

\[
\boxed{\Phi(-z)=1-\Phi(z).}
\]

Some commonly used values:

| \(z\) | \(\Phi(z)=P(Z\le z)\) |
|---:|---:|
| \(-2\) | 0.0228 |
| \(-1.96\) | 0.0250 |
| \(-1\) | 0.1587 |
| \(0\) | 0.5000 |
| \(1\) | 0.8413 |
| \(1.645\) | 0.9500 |
| \(1.96\) | 0.9750 |
| \(2\) | 0.9772 |
| \(3\) | 0.9987 |

The values in the table are rounded. When high precision is needed, computational tools with appropriate precision should be used.

## 4. Standardizing a random variable

### 4.1. Standardization formula

Suppose

\[
X\sim\mathcal N(\mu,\sigma^2).
\]

We define the standardized variable:

\[
\boxed{Z=\frac{X-\mu}{\sigma}.}
\]

Then

\[
\boxed{Z\sim\mathcal N(0,1).}
\]

The transformation performs two operations:

1. Subtract \(\mu\) to shift the center of the distribution to 0.
2. Divide by \(\sigma\) to measure distance in units of standard deviation.

The value \(z\) indicates how many standard deviations an observation \(x\) lies away from the mean:

\[
z=\frac{x-\mu}{\sigma}.
\]

- \(z>0\): the value lies above the mean.
- \(z<0\): the value lies below the mean.
- \(z=0\): the value is exactly equal to the mean.

For example, \(z=2\) means the value is two standard deviations above the mean; \(z=-1.5\) means it is 1.5 standard deviations below the mean.

### 4.2. Why are the mean and variance after standardization 0 and 1?

From the linearity of expectation:

\[
E[Z]=E\left[\frac{X-\mu}{\sigma}\right]
=\frac{E[X]-\mu}{\sigma}=0.
\]

When a variable is multiplied by a constant \(c\), its variance is multiplied by \(c^2\). Therefore:

\[
\operatorname{Var}(Z)
=\operatorname{Var}\left(\frac{X-\mu}{\sigma}\right)
=\frac{\operatorname{Var}(X)}{\sigma^2}
=\frac{\sigma^2}{\sigma^2}=1.
\]

Because \(X\) is normally distributed and the transformation is linear, \(Z\) remains normally distributed. Combining mean 0 and variance 1 yields \(Z\sim\mathcal N(0,1)\).

Note: for any arbitrary random variable with mean \(\mu\) and standard deviation \(\sigma>0\), standardization still produces a variable with mean 0 and variance 1. However, the standardized variable is **not necessarily normally distributed**. The standard normal conclusion holds only when the original variable has a normal distribution.

### 4.3. Standardization and units of measurement

The standardized value is dimensionless because the numerator and denominator carry the same unit. Therefore we can compare two observations belonging to different measurement scales via the number of standard deviations they lie away from their means.

For example, a response time of 130 ms in a system with mean 100 ms and standard deviation 15 ms has a standardized score of:

\[
z=\frac{130-100}{15}=2.
\]

If another metric also has \(z=2\), its value also lies two standard deviations above its mean, even though the original units and scales may differ.

## 5. Computing probabilities using the standard normal table

When \(X\sim\mathcal N(\mu,\sigma^2)\), standardize the thresholds to \(Z\sim\mathcal N(0,1)\). For any \(a<b\):

\[
\boxed{
P(a\le X\le b)
=\Phi\left(\frac{b-\mu}{\sigma}\right)
-\Phi\left(\frac{a-\mu}{\sigma}\right)
}.
\]

Common cases:

\[
P(X\le a)=\Phi\left(\frac{a-\mu}{\sigma}\right),
\]

\[
P(X>a)=1-\Phi\left(\frac{a-\mu}{\sigma}\right),
\]

\[
P(X<a)=P(X\le a)
\]

due to the distribution being continuous.

### 5.1. Example: probability of exceeding a threshold

Suppose the response time \(X\) of a service is modeled by

\[
X\sim\mathcal N(100,15^2)\text{ ms}.
\]

We need to compute the probability that a request takes more than 130 ms. Standardize the threshold:

\[
z=\frac{130-100}{15}=2.
\]

Therefore:

\[
\begin{aligned}
P(X>130)
&=P(Z>2)\\
&=1-\Phi(2)\\
&\approx1-0.9772\\
&=\boxed{0.0228}.
\end{aligned}
\]

The probability is approximately 2.28%. This is the probability that an individual request exceeds 130 ms under the assumed model.

### 5.2. Example: probability of falling within an interval

Still with \(X\sim\mathcal N(100,15^2)\), compute the probability that the response time lies between 85 ms and 115 ms:

\[
z_1=\frac{85-100}{15}=-1,\qquad
z_2=\frac{115-100}{15}=1.
\]

Thus:

\[
\begin{aligned}
P(85\le X\le115)
&=\Phi(1)-\Phi(-1)\\
&\approx0.8413-0.1587\\
&=\boxed{0.6826}.
\end{aligned}
\]

Using commonly rounded values, this probability is approximately 68.27%.

### 5.3. Example: probability below a threshold

With the same distribution, the probability that the response time is less than 70 ms is:

\[
z=\frac{70-100}{15}=-2.
\]

Therefore:

\[
P(X<70)=\Phi(-2)\approx0.0228.
\]

The symmetry of the normal distribution shows that the probability of being two standard deviations below the mean equals the probability of being two standard deviations above the mean.

## 6. The 68–95–99.7 rule

For a normal distribution, a useful approximate rule is:

| Interval around the mean | Approximate probability |
|---|---:|
| \(\mu-\sigma\le X\le\mu+\sigma\) | 68% |
| \(\mu-2\sigma\le X\le\mu+2\sigma\) | 95% |
| \(\mu-3\sigma\le X\le\mu+3\sigma\) | 99.7% |

This rule is often called the empirical 68–95–99.7 rule. More exact probabilities are approximately 68.27%, 95.45%, and 99.73%, respectively.

For the response time example with \(\mu=100\) ms and \(\sigma=15\) ms:

- One standard deviation interval: 85–115 ms.
- Two standard deviation interval: 70–130 ms.
- Three standard deviation interval: 55–145 ms.

Under the normal model, about 95% of requests have response times in the range 70–130 ms. This is a probabilistic description according to the model; it does not mean every finite data sample must have exactly 95% of observations falling within this range.

## 7. Finding a threshold from a probability

Sometimes we know the target probability and want to find the corresponding threshold. If \(X\sim\mathcal N(\mu,\sigma^2)\) and we need to find the \(p\)-th quantile, we find \(z_p\) satisfying

\[
\Phi(z_p)=p.
\]

Then the quantile of \(X\) is

\[
\boxed{x_p=\mu+\sigma z_p.}
\]

For example, the 95% quantile of response time \(X\sim\mathcal N(100,15^2)\) is:

\[
x_{0.95}=100+15(1.645)\approx124.675\text{ ms}.
\]

Under the model, about 95% of response times do not exceed approximately 124.7 ms; about 5% exceed that threshold.

If the problem asks for the threshold such that only 5% of values lie **below** the threshold, we use \(z_{0.05}\approx-1.645\), not \(+1.645\). One must clearly identify whether the probability lies on the left or on the right before looking up the table.

## 8. Linear transformation of a normal variable

If

\[
X\sim\mathcal N(\mu,\sigma^2)
\]

and \(a,b\) are constants with \(a\ne0\), then

\[
\boxed{aX+b\sim\mathcal N(a\mu+b,a^2\sigma^2).}
\]

The new standard deviation is \(|a|\sigma\). If \(a<0\), the transformation also reverses the value axis, yet the distribution remains normal.

Standardization is a special case with \(a=1/\sigma\), \(b=-\mu/\sigma\). Linear transformations are also useful when converting units or computing weighted sums of a normal variable.

If \(X_1,\ldots,X_n\) are independent and each variable follows a normal distribution, the weighted sum

\[
S=\sum_{i=1}^{n}a_iX_i+b
\]

also follows a normal distribution, with

\[
E[S]=\sum_{i=1}^{n}a_i\mu_i+b,
\qquad
\operatorname{Var}(S)=\sum_{i=1}^{n}a_i^2\sigma_i^2.
\]

The independence condition ensures the variance of the sum has no covariance terms. If the variables are dependent, one must add the terms \(2a_ia_j\operatorname{Cov}(X_i,X_j)\); the sum remains normal in certain multivariate normal models, but it cannot be concluded solely from each individual variable being normally distributed.

## 9. The normal distribution and the central limit theorem

One reason the normal distribution appears frequently is the central limit theorem. In its basic form, if \(X_1,\ldots,X_n\) are independent, identically distributed, with expected value \(\mu\) and finite variance \(\sigma^2>0\), then when \(n\) is sufficiently large, the distribution of the sample mean

\[
\overline X_n=\frac{1}{n}\sum_{i=1}^{n}X_i
\]

after standardization

\[
\frac{\overline X_n-\mu}{\sigma/\sqrt n}
\]

approximates the standard normal distribution.

This theorem speaks about the approximate distribution of a sum or average when the number of independent variables is sufficiently large under appropriate conditions. It does not say that the raw data itself must be normally distributed. The accuracy of the approximation depends on the original distribution, sample size, and applicable conditions.

One should not use the central limit theorem as a reason to claim every quantity in a system is normal, especially when data is heavily skewed, heavy-tailed, dependent, or has too many outliers.

## 10. When is the normal model appropriate?

Before applying the normal distribution, consider:

1. Can the quantity take values on an appropriate continuous domain? The normal model has support over the entire real line, so it is not directly suitable for non-negative quantities if the probability assigned to negative regions is significant.
2. Does the data have a nearly symmetric, unimodal shape clustered around the mean?
3. Are the mean and standard deviation stable across the group of data under consideration?
4. Are the observations independent or satisfying the dependence assumptions required by the model?
5. Is there a data-generating mechanism or theoretical basis supporting the normality assumption?

In computer science, response times are often right-skewed because most requests are fast while a few requests are very slow. In that case, the normal distribution may not describe the tail well. One may need to consider log-normal, gamma, or other models depending on the data.

A histogram, Q–Q plot, and residual check can assist in evaluating the shape of a distribution. One should not rely solely on the mean and standard deviation to decide whether data is normal.

## 11. Procedure for solving normal distribution problems

When encountering a problem with \(X\sim\mathcal N(\mu,\sigma^2)\), follow this sequence:

1. Clearly write \(\mu\), \(\sigma^2\), and derive \(\sigma=\sqrt{\sigma^2}\). Avoid confusing variance with standard deviation.
2. Identify whether the question asks for a left probability, right probability, interval probability, or a quantile.
3. Standardize each threshold using \(z=(x-\mu)/\sigma\).
4. Use \(\Phi(z)\), the symmetry property \(\Phi(-z)=1-\Phi(z)\), or the difference of two CDF values to compute the probability.
5. Check that the result lies in \([0,1]\) and has the right direction: right-tail probability is the complement of the left CDF.
6. Interpret the result in the units and context of the problem.
7. Consider whether the normal distribution assumption is reasonable for the quantity being modeled.

## 12. Self-check exercises

**Exercise 1.** Given \(X\sim\mathcal N(50,4^2)\). Standardize the value \(x=58\).

We have

\[
z=\frac{58-50}{4}=2.
\]

The value 58 is two standard deviations above the mean.

**Exercise 2.** Given \(Z\sim\mathcal N(0,1)\). Compute \(P(Z\le1)\) and \(P(Z>1)\).

Looking up the table: \(\Phi(1)\approx0.8413\). Therefore

\[
P(Z\le1)=0.8413,\qquad
P(Z>1)=1-0.8413=0.1587.
\]

**Exercise 3.** Processing time \(X\sim\mathcal N(200,20^2)\) ms. Compute the probability that the time lies in the range 180–220 ms.

Standardize the two endpoints:

\[
z_1=\frac{180-200}{20}=-1,\qquad
z_2=\frac{220-200}{20}=1.
\]

Thus

\[
P(180\le X\le220)
=\Phi(1)-\Phi(-1)
\approx0.8413-0.1587=0.6826.
\]

The probability is approximately 68.27%.

**Exercise 4.** A normal variable has mean 80 and standard deviation 5. Find the 95% quantile threshold, given \(z_{0.95}\approx1.645\).

\[
x_{0.95}=80+5(1.645)=88.225.
\]

About 95% of values do not exceed 88.225 under the model.

**Exercise 5.** If \(X\) has mean 10 and standard deviation 2 but is not normally distributed, is the variable \(Z=(X-10)/2\) guaranteed to be standard normal?

No. Standardization guarantees \(E[Z]=0\) and \(\operatorname{Var}(Z)=1\), but the shape of the distribution does not automatically become normal. One needs to additionally know that \(X\) has a normal distribution to conclude \(Z\sim\mathcal N(0,1)\).

The exercises test how to standardize, read the CDF, compute interval probabilities, find quantiles, and understand the limits of standardization.