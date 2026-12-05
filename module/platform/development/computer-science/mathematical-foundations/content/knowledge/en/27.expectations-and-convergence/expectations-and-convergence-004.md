# Variance, standard deviation, and linear transformations

## 1. Measuring variation around the expectation

The expectation \(E[X]\) describes the central value in the average sense of a random variable. However, two variables with the same expectation can still vary very differently. For example, two services both have an average response time of 100 ms, yet the first service usually stays close to 100 ms, while the second service is sometimes very fast and sometimes very slow.

To describe dispersion, we use **variance** and **standard deviation**. Variance measures the squared deviation around the expectation; standard deviation is the square root of variance, so it has the same unit as the original variable.

These quantities are used to compare stability, analyze risk, evaluate measurement error, study data, and compute the variability of sums or averages in random systems.

## 2. Variance

### 2.1. Definition

Let \(X\) be a random variable with finite expectation \(\mu=E[X]\) and finite second moment \(E[X^2]<\infty\). The **variance** of \(X\) is defined as

\[
\boxed{\operatorname{Var}(X)=E[(X-\mu)^2].}
\]

We also commonly denote variance by \(\sigma_X^2\) or \(\sigma^2\), when the variable under consideration is clear.

The expression \((X-\mu)^2\) measures the squared distance between the random value and the expectation. Squaring eliminates negative signs, so deviations below and above both contribute positively to dispersion.

### 2.2. Convenient computation formula

Expanding the square:

\[
\begin{aligned}
\operatorname{Var}(X)
&=E[(X-\mu)^2]\\
&=E[X^2-2\mu X+\mu^2]\\
&=E[X^2]-2\mu E[X]+\mu^2\\
&=E[X^2]-\mu^2.
\end{aligned}
\]

Therefore:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2.}
\]

This formula is often easier to compute when the distribution of \(X\) is known. Distinguish \(E[X^2]\) from \((E[X])^2\): one quantity is the expectation of the square, and the other is the square of the expectation.

### 2.3. Computing from the distribution

If \(X\) is a discrete variable taking values \(x_i\) with probabilities \(p_i\), then

\[
\operatorname{Var}(X)
=\sum_i (x_i-\mu)^2p_i
=\sum_i x_i^2p_i-\mu^2.
\]

If \(X\) is a continuous variable with density \(f_X(x)\), then

\[
\operatorname{Var}(X)
=\int_{-\infty}^{\infty}(x-\mu)^2f_X(x)\,dx.
\]

These formulas require a finite second moment. If \(E[X^2]\) is infinite, the variance is not finite and the usual algebraic manipulations of variance cannot be applied as in the finite case.

### 2.4. Example of computing variance

Suppose \(X\) takes three values:

| Value \(x\) | 1 | 2 | 3 |
|---|---:|---:|---:|
| Probability \(P(X=x)\) | 0.2 | 0.5 | 0.3 |

First, compute the expectation:

\[
E[X]=1(0.2)+2(0.5)+3(0.3)=2.1.
\]

Next:

\[
E[X^2]=1^2(0.2)+2^2(0.5)+3^2(0.3)=4.9.
\]

Thus:

\[
\operatorname{Var}(X)=4.9-(2.1)^2
=4.9-4.41=\boxed{0.49}.
\]

The variance equals \(0.49\) squared units. The standard deviation will equal \(0.7\) units.

## 3. Standard deviation

The **standard deviation** is the nonnegative square root of the variance:

\[
\boxed{\sigma_X=\sqrt{\operatorname{Var}(X)}.}
\]

For the example above:

\[
\sigma_X=\sqrt{0.49}=0.7.
\]

Variance has squared units. If \(X\) measures time in milliseconds, variance has units of milliseconds squared; standard deviation still has units of milliseconds. Therefore, standard deviation is often more convenient when interpreting in a practical context.

Some properties:

- Variance and standard deviation are always nonnegative.
- Variance equals 0 if and only if \(X=E[X]\) with probability 1, meaning \(X\) does not vary outside a set of probability 0.
- Larger variance indicates greater squared dispersion around the expectation, but does not tell us the shape of the distribution.
- Standard deviation is not the maximum distance from a value to the expectation; some distributions can have values very far from the expectation.

Standard deviation should not be interpreted as a bound within which every observation must lie. To know the probability of lying in an interval around the expectation, we need additional information about the distribution or appropriate probability inequalities.

## 4. Basic properties of variance

### 4.1. Adding a constant does not change variance

For a constant \(b\):

\[
\begin{aligned}
\operatorname{Var}(X+b)
&=E[((X+b)-E[X+b])^2]\\
&=E[(X+b-(E[X]+b))^2]\\
&=E[(X-E[X])^2]\\
&=\operatorname{Var}(X).
\end{aligned}
\]

Hence, shifting all values up or down by the same amount only changes the central location, not the degree of variation.

### 4.2. Multiplying by a constant

For a constant \(a\):

\[
\begin{aligned}
\operatorname{Var}(aX)
&=E[(aX-aE[X])^2]\\
&=E[a^2(X-E[X])^2]\\
&=a^2\operatorname{Var}(X).
\end{aligned}
\]

Therefore:

\[
\boxed{\operatorname{Var}(aX)=a^2\operatorname{Var}(X).}
\]

Standard deviation transforms by the absolute value:

\[
\boxed{\sigma_{aX}=|a|\sigma_X.}
\]

If we convert units from seconds to milliseconds, we multiply values by 1000; the variance is multiplied by \(1000^2\), while the standard deviation is multiplied by 1000.

### 4.3. Linear transformation of one variable

Combining the two properties above, for constants \(a,b\):

\[
\boxed{\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X)}
\]

and

\[
\boxed{\operatorname{SD}(aX+b)=|a|\operatorname{SD}(X).}
\]

The constant \(b\) does not affect the variance; the coefficient \(a\) scales the standard deviation by \(|a|\), and scales the variance by \(a^2\).

### 4.4. Example of rescaling

For the variable \(X\) in the example of section 2, we have \(E[X]=2.1\), \(\operatorname{Var}(X)=0.49\), \(\sigma_X=0.7\). Let \(Y=3X-4\). Then:

\[
E[Y]=3E[X]-4=3(2.1)-4=2.3,
\]

\[
\operatorname{Var}(Y)=3^2(0.49)=4.41,
\]

\[
\sigma_Y=|3|(0.7)=2.1.
\]

The transformation changes the center from 2.1 to 2.3 and triples the standard deviation. The term \(-4\) only shifts location without changing dispersion.

## 5. Covariance: degree of joint variation

Variance describes a single variable. When we have two variables \(X,Y\), we need to know whether they tend to vary together or in opposite directions. The quantity used to measure this linear relationship is **covariance**.

For two variables with finite second moments, covariance is defined as:

\[
\boxed{
\operatorname{Cov}(X,Y)
=E[(X-E[X])(Y-E[Y])].
}
\]

Expanding gives the formula:

\[
\boxed{
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y].
}
\]

Interpreting the sign:

- Positive covariance: the two variables tend to deviate on the same side relative to their expectations.
- Negative covariance: when one variable deviates upward, the other tends to deviate downward.
- Zero covariance: there is no linear relationship measured by covariance.

Covariance depends on the measurement units of both variables. Therefore, its magnitude is not convenient for comparing across pairs of quantities with different scales. The correlation coefficient standardizes covariance and lies in the interval \([-1,1]\), but the focus of this lesson is using covariance to compute the variance of combinations of variables.

### 5.1. Some properties of covariance

For constants \(a,b,c,d\):

\[
\operatorname{Cov}(X,Y)=\operatorname{Cov}(Y,X),
\]

\[
\operatorname{Cov}(X,X)=\operatorname{Var}(X),
\]

\[
\operatorname{Cov}(aX+b,cY+d)
=ac\operatorname{Cov}(X,Y).
\]

In particular, if \(X,Y\) are independent then \(\operatorname{Cov}(X,Y)=0\), provided the required moments are finite. The converse is not true in general: zero covariance is not enough to conclude that two variables are independent.

## 6. Variance of the sum and difference of two variables

### 6.1. Sum formula

Consider the sum \(X+Y\). We have:

\[
\begin{aligned}
\operatorname{Var}(X+Y)
&=E[((X-E[X])+(Y-E[Y]))^2]\\
&=E[(X-E[X])^2]\\
&\quad+E[(Y-E[Y])^2]\\
&\quad+2E[(X-E[X])(Y-E[Y])].
\end{aligned}
\]

It follows that:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
}
\]

The variance of the sum depends on both the individual variability of each variable and the degree to which they vary together.

### 6.2. Difference formula

Replacing \(Y\) with \(-Y\), we get:

\[
\boxed{
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
}
\]

If two variables have positive covariance, their sum can vary more strongly because they increase or decrease together; their difference can be more stable. If the covariance is negative, the roles of the two expressions reverse.

### 6.3. Independent case

If \(X,Y\) are independent and have finite variances, the covariance equals 0. Then:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
}
\]

and

\[
\boxed{
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y).
}
\]

Independence is not required to apply the general formula; we simply use the formula with covariance. Independence is a convenient sufficient condition to drop the covariance term.

### 6.4. Example with dependence

Suppose two variables have:

\[
\operatorname{Var}(X)=4,\qquad
\operatorname{Var}(Y)=9,\qquad
\operatorname{Cov}(X,Y)=2.
\]

Then:

\[
\operatorname{Var}(X+Y)=4+9+2(2)=17,
\]

\[
\operatorname{Var}(X-Y)=4+9-2(2)=9.
\]

If we mistakenly assume the two variables are independent and omit the covariance, we would compute both variances as 13, leading to an incorrect result.

## 7. Variance of a linear combination of multiple variables

Let \(X_1,\ldots,X_n\) have finite variances and covariances, and let the coefficients \(a_1,\ldots,a_n,b\) be constants. Consider:

\[
S=\sum_{i=1}^{n}a_iX_i+b.
\]

The expectation of \(S\) is

\[
\boxed{E[S]=\sum_{i=1}^{n}a_iE[X_i]+b.}
\]

The variance of \(S\) is

\[
\boxed{
\operatorname{Var}(S)
=\sum_{i=1}^{n}a_i^2\operatorname{Var}(X_i)
+2\sum_{1\le i<j\le n}
a_ia_j\operatorname{Cov}(X_i,X_j).
}
\]

The term \(b\) does not appear because adding a constant does not change variance. The first sum describes the individual variation of each component; the second sum describes the contribution from pairs of components varying together.

If the variables are pairwise independent, all covariances between distinct pairs equal 0. Then:

\[
\boxed{
\operatorname{Var}(S)
=\sum_{i=1}^{n}a_i^2\operatorname{Var}(X_i).
}
\]

For the variance of a sum, pairwise independence is already sufficient to eliminate the covariance terms; mutual independence of the entire family of variables is not needed.

### 7.1. Example of total load of three components

Suppose the total load is \(S=2X_1+X_2-X_3\), with:

\[
\begin{aligned}
&\operatorname{Var}(X_1)=1,\quad
\operatorname{Var}(X_2)=4,\quad
\operatorname{Var}(X_3)=1,\\
&\operatorname{Cov}(X_1,X_2)=0.5,\quad
\operatorname{Cov}(X_1,X_3)=0,\\
&\operatorname{Cov}(X_2,X_3)=-0.25.
\end{aligned}
\]

Applying the formula with coefficients \((2,1,-1)\):

\[
\begin{aligned}
\operatorname{Var}(S)
&=2^2(1)+1^2(4)+(-1)^2(1)\\
&\quad+2(2)(1)(0.5)\\
&\quad+2(2)(-1)(0)\\
&\quad+2(1)(-1)(-0.25)\\
&=4+4+1+2+0+0.5\\
&=\boxed{11.5}.
\end{aligned}
\]

This example shows that it is necessary to keep the correct signs of the coefficients when computing the covariance terms.

## 8. Vector and matrix representation

For a random vector

\[
\mathbf X=(X_1,\ldots,X_n)^T,
\]

let \(\boldsymbol\mu=E[\mathbf X]\) and let \(\Sigma\) be the covariance matrix, where

\[
\Sigma_{ij}=\operatorname{Cov}(X_i,X_j).
\]

Given a constant matrix \(A\) and a constant vector \(b\), set

\[
\mathbf Y=A\mathbf X+b.
\]

Then:

\[
\boxed{E[\mathbf Y]=A\boldsymbol\mu+b}
\]

and

\[
\boxed{\operatorname{Cov}(\mathbf Y)=A\Sigma A^T.}
\]

If \(\mathbf Y\) has only one component \(S=a^T\mathbf X+b\), the matrix formula simplifies to

\[
\boxed{\operatorname{Var}(S)=a^T\Sigma a.}
\]

Expanding this expression yields the exact formula for the variance of a linear combination from the previous section. Matrix notation is useful when data have many features or when a system produces multiple outputs from the same input vector.

The covariance matrix is symmetric and positive semidefinite. Positive semidefiniteness means that for every coefficient vector \(a\):

\[
a^T\Sigma a\ge0,
\]

because this expression is precisely the variance of \(a^T\mathbf X\), and variance is nonnegative.

## 9. Variance of the sample mean

Suppose \(X_1,\ldots,X_n\) are independent and identically distributed with expectation \(\mu\) and variance \(\sigma^2<\infty\). The sample mean is

\[
\overline X=\frac{X_1+\cdots+X_n}{n}.
\]

By linearity of expectation:

\[
E[\overline X]=\frac{n\mu}{n}=\mu.
\]

Because the variables are independent, the variance of the sum equals the sum of variances:

\[
\begin{aligned}
\operatorname{Var}(\overline X)
&=\frac{1}{n^2}
\operatorname{Var}(X_1+\cdots+X_n)\\
&=\frac{1}{n^2}(n\sigma^2)\\
&=\boxed{\frac{\sigma^2}{n}}.
\end{aligned}
\]

The standard deviation of the sample mean, also called the standard error in this case, is

\[
\boxed{\operatorname{SD}(\overline X)=\frac{\sigma}{\sqrt n}.}
\]

As the number of observations increases, the variability of the sample mean decreases at rate \(1/\sqrt n\). For instance, quadrupling the sample size halves the standard deviation of the sample mean, provided the assumptions of independence and equal variance still hold.

If the observations are dependent, the formula \(\sigma^2/n\) is no longer automatically valid; the covariances between observations must be included.

## 10. Population variance and sample variance

In a probability model, \(\operatorname{Var}(X)\) is the variance of the population distribution. When only sample data \(x_1,\ldots,x_n\) are available, we often use the sample variance to estimate the population variance.

The data sample mean is

\[
\overline x=\frac1n\sum_{i=1}^{n}x_i.
\]

The direct descriptive variance of the dataset, using denominator \(n\), is

\[
s_n^2=\frac1n\sum_{i=1}^{n}(x_i-\overline x)^2.
\]

If the observations are an independent and identically distributed sample from a population with variance \(\sigma^2\), the common unbiased estimator is

\[
\boxed{s^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\overline x)^2.}
\]

The denominator \(n-1\) is Bessel's correction. When the population mean is unknown and estimated by \(\overline x\), one degree of freedom has been used to estimate the mean. Under the assumption of independent and identically distributed sampling and finite variance, \(E[s^2]=\sigma^2\).

The two formulas serve two different purposes: dividing by \(n\) describes the dispersion of the observed dataset itself; dividing by \(n-1\) produces an unbiased estimator of the population variance under the sampling model stated above.

## 11. Applications in computer science

### 11.1. Stability of response time

Two versions of a service have the same average response time but different variances. The version with the smaller standard deviation generally gives more consistent response times around the mean. However, if the distribution is skewed or heavy-tailed, one must also inspect high percentiles such as p95, p99 and the distribution plot; variance alone may not fully reflect the tail experience.

### 11.2. Total time of multiple stages

If the total time of a request is \(T=X_1+X_2+\cdots+X_n\), the total variance depends on the variance of each stage and the covariance between them. Assuming the stages are independent can simplify the calculation, but if they are jointly affected by system load, the times may be dependent and the covariance terms must be kept.

### 11.3. Combining multiple metrics

A composite metric may be \(S=a_1X_1+\cdots+a_nX_n\), where the coefficients represent importance weights or unit conversions. The variance formula for a linear combination shows how the choice of weights and the dependence between metrics affect the variability of the result.

Smaller variance should not always be equated with a better system. One must consider the measurement objective, the average level, acceptable bounds, and the cost of extreme cases.

## 12. Procedure for solving variance and linear transformation problems

When encountering a problem, follow this sequence:

1. Identify the random variable and check whether the expectation and second moment are finite.
2. Compute \(E[X]\) and \(E[X^2]\), then use \(\operatorname{Var}(X)=E[X^2]-(E[X])^2\).
3. Take the square root to find the standard deviation; check the units of variance and standard deviation.
4. If the variable is transformed to \(aX+b\), use \(\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X)\).
5. If the variance of a sum or difference is needed, determine the covariance before simplifying.
6. Drop covariance terms only when justified, such as by independence or uncorrelatedness.
7. For multiple variables, use the weighted sum formula or the matrix form \(a^T\Sigma a\).
8. Distinguish the variance of a distribution from the variance computed on a data sample.

## 13. Self-check exercises

**Exercise 1.** A random variable \(X\) takes values 0 and 2, each with probability \(1/2\). Compute its expectation, variance, and standard deviation.

We have

\[
E[X]=0\left(\frac12\right)+2\left(\frac12\right)=1,
\]

\[
E[X^2]=0^2\left(\frac12\right)+2^2\left(\frac12\right)=2.
\]

Therefore

\[
\operatorname{Var}(X)=2-1^2=1,\qquad \sigma_X=1.
\]

**Exercise 2.** Given \(\operatorname{Var}(X)=5\). Compute the variance and standard deviation of \(Y=-2X+7\).

\[
\operatorname{Var}(Y)=(-2)^2(5)=20,
\qquad \sigma_Y=\sqrt{20}=2\sqrt5.
\]

**Exercise 3.** Given \(\operatorname{Var}(X)=4\), \(\operatorname{Var}(Y)=9\), \(\operatorname{Cov}(X,Y)=-1\). Compute \(\operatorname{Var}(X+Y)\) and \(\operatorname{Var}(X-Y)\).

\[
\operatorname{Var}(X+Y)=4+9+2(-1)=11,
\]

\[
\operatorname{Var}(X-Y)=4+9-2(-1)=15.
\]

**Exercise 4.** Three pairwise independent variables have variances 1, 4, and 9, respectively. Compute the variance of \(S=2X_1-X_2+3X_3+5\).

Because the variables are pairwise independent, the covariances equal 0:

\[
\operatorname{Var}(S)
=2^2(1)+(-1)^2(4)+3^2(9)
=4+4+81=89.
\]

**Exercise 5.** A sample consists of \(n=25\) independent and identically distributed observations, each with population variance equal to 100. Compute the variance and standard deviation of the sample mean.

\[
\operatorname{Var}(\overline X)=\frac{100}{25}=4,
\qquad
\operatorname{SD}(\overline X)=\sqrt4=2.
\]

These exercises test the moment formula, linear transformations, the role of covariance, the variance of a multi-variable combination, and the variance of the sample mean.
