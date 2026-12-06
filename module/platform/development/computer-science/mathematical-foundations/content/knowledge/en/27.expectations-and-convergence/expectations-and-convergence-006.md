# Variance of sums and the role of independence

When a quantity is formed from multiple random variables, we often want to know how strongly that sum fluctuates. For example, the total processing time of multiple tasks, the total number of successful requests across a group of servers, or the combined error from multiple measurements all depend on the variability of each component and the relationships among them.

The variance of a sum is not always equal to the sum of the variances. The general formula also contains **covariances**, which measure how two random variables change together. The independence assumption makes covariances equal to 0 and allows variances to be added directly. Understanding this condition helps avoid misestimating uncertainty in probability, statistics, and algorithm analysis.

## 1. Variance and covariance

For a random variable \(X\) with finite expectation and finite second moment, variance is defined as:

\[
\operatorname{Var}(X)
=\mathbb{E}\left[(X-\mathbb{E}[X])^2\right].
\]

Variance measures the dispersion of X around its expectation. Expanding the square gives the equivalent formula:

\[
\boxed{
\operatorname{Var}(X)
=\mathbb{E}[X^2]-(\mathbb{E}[X])^2
}.
\]

For two random variables \(X,Y\) with finite second moments, **covariance** is defined as:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb{E}\left[
(X-\mathbb{E}[X])(Y-\mathbb{E}[Y])
\right]
}.
\]

Expanding the expression:

\[
\operatorname{Cov}(X,Y)
=\mathbb{E}[XY]-\mathbb{E}[X]\mathbb{E}[Y].
\]

Covariance indicates the tendency of joint variation:

- \(\operatorname{Cov}(X,Y)>0\): when X is above average, Y tends to also be above average.
- \(\operatorname{Cov}(X,Y)<0\): when X is above average, Y tends to be below average.
- \(\operatorname{Cov}(X,Y)=0\): X and Y have no linear relationship in the covariance sense; this is not enough to conclude that they are independent.

Covariance depends on the measurement units of the two variables. The correlation coefficient standardizes covariance to the interval \([-1,1]\) when both variances are positive:

\[
\rho_{X,Y}
=\frac{\operatorname{Cov}(X,Y)}
{\sqrt{\operatorname{Var}(X)\operatorname{Var}(Y)}}.
\]

## 2. Variance of the sum of two variables

For two random variables \(X,Y\), we have:

\[
\operatorname{Var}(X+Y)
=\mathbb{E}\left[
((X-\mathbb{E}[X])+(Y-\mathbb{E}[Y]))^2
\right].
\]

Expanding the square:

\[
\begin{aligned}
\operatorname{Var}(X+Y)
={}&\mathbb{E}[(X-\mathbb{E}[X])^2]\\
&+\mathbb{E}[(Y-\mathbb{E}[Y])^2]\\
&+2\mathbb{E}[(X-\mathbb{E}[X])(Y-\mathbb{E}[Y])].
\end{aligned}
\]

Recognizing the components as the variance of X, the variance of Y, and the covariance respectively:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
}.
\]

This is the most important formula when analyzing the variance of a sum. The two individual variances alone are not enough to determine the variance of the sum; we also need to know whether X and Y vary together.

### Sum and difference

Since \(\operatorname{Cov}(X,-Y)=-\operatorname{Cov}(X,Y)\), we have:

\[
\boxed{
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y)
}.
\]

If X and Y have positive covariance, their difference can vary less than their sum. If covariance is negative, the difference can vary more strongly.

## 3. General formula for multiple variables

Let \(X_1,X_2,\ldots,X_n\) have finite second moments and set:

\[
S=X_1+X_2+\cdots+X_n.
\]

Expanding the square of the sum of deviations:

\[
\left(\sum_{i=1}^{n}(X_i-\mathbb{E}[X_i])\right)^2.
\]

Each individual square produces one variance; each distinct pair produces twice the covariance. Therefore:

\[
\boxed{
\operatorname{Var}(S)
=\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{1\leq i<j\leq n}
\operatorname{Cov}(X_i,X_j)
}.
\]

The second sum runs over all index pairs \(i<j\), because each pair is counted once before multiplying by 2.

If the sum has coefficients:

\[
S=a_1X_1+\cdots+a_nX_n,
\]

then:

\[
\boxed{
\operatorname{Var}(S)
=\sum_{i=1}^{n}a_i^2\operatorname{Var}(X_i)
+2\sum_{1\leq i<j\leq n}
a_i a_j\operatorname{Cov}(X_i,X_j)
}.
\]

The coefficient of each variance is squared, while the coefficient of each covariance is the product of the two corresponding coefficients.

## 4. Independence makes covariance equal to 0

Two random variables X and Y are called independent if information about the value of one variable does not change the distribution of the other. When X and Y are independent and have finite second moments:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y].
\]

Therefore:

\[
\boxed{\operatorname{Cov}(X,Y)=0}.
\]

Substituting into the variance of a sum formula:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
}
\]

when X and Y are independent, with finite variances.

If \(X_1,\ldots,X_n\) are pairwise independent and have finite variances, every covariance between two distinct variables equals 0. Then:

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\sum_{i=1}^{n}\operatorname{Var}(X_i)
}.
\]

Mutual independence is a stronger assumption than pairwise independence. To add variances, pairwise independence is already sufficient; mutual independence is not required.

## 5. Non-independence does not mean covariance is always nonzero

The implication “independence implies zero covariance” holds when the expectations exist. The converse is not true in general:

\[
\operatorname{Cov}(X,Y)=0
\quad\centernot\Longrightarrow\quad
X,Y\text{ independent}.
\]

Two linearly uncorrelated variables can still be dependent through a nonlinear relationship.

For example, let X take one of the three values \(-1,0,1\) uniformly, and set \(Y=X^2\). Then:

\[
\mathbb{E}[X]=0,\qquad
\mathbb{E}[Y]=\frac23,\qquad
\mathbb{E}[XY]=\mathbb{E}[X^3]=0.
\]

It follows that:

\[
\operatorname{Cov}(X,Y)
=0-0\cdot\frac23=0.
\]

However, Y is completely determined by X: if \(X=0\) is known then certainly \(Y=0\), whereas if \(X=-1\) or \(X=1\) is known then \(Y=1\). Therefore X and Y are dependent.

The exact condition for the variance of a sum to equal the sum of variances is that the sum of pairwise covariances equals 0:

\[
\sum_{i<j}\operatorname{Cov}(X_i,X_j)=0.
\]

A simple and commonly used sufficient condition is that the variables are pairwise uncorrelated, meaning every covariance equals 0. Pairwise independence is a stronger condition that guarantees this.

## 6. Example: Two independent Bernoulli variables

Let \(X_1,X_2\) be two independent indicator variables, each taking:

\[
P(X_i=1)=p,\qquad P(X_i=0)=1-p.
\]

Each variable has:

\[
\mathbb{E}[X_i]=p,\qquad
\operatorname{Var}(X_i)=p(1-p).
\]

Set \(S=X_1+X_2\), which is the total number of successes in two trials. Since the two variables are independent:

\[
\operatorname{Var}(S)
=p(1-p)+p(1-p)
=2p(1-p).
\]

For \(p=0.5\):

\[
\operatorname{Var}(S)=2\cdot0.5\cdot0.5=0.5.
\]

The distribution of S is:

| Value of S | Probability |
|---:|---:|
| 0 | \(1/4\) |
| 1 | \(1/2\) |
| 2 | \(1/4\) |

This result can also be verified directly using the formula \(\mathbb{E}[S^2]-(\mathbb{E}[S])^2\).

## 7. Example: Two completely dependent variables

Keep the same indicator variable X with success probability \(p\), but set:

\[
X_1=X_2=X.
\]

The two variables have the same variance \(p(1-p)\), yet they are not independent. The covariance is:

\[
\operatorname{Cov}(X_1,X_2)
=\operatorname{Cov}(X,X)
=\operatorname{Var}(X)
=p(1-p).
\]

The sum is \(S=X_1+X_2=2X\), so:

\[
\operatorname{Var}(S)=4\operatorname{Var}(X)=4p(1-p).
\]

If we omit the covariance and only add the two individual variances, we obtain \(2p(1-p)\), which is less than half the true value. With \(p=0.5\), the true variance is 1, while the incorrect addition gives 0.5.

The example shows that components sharing a random factor can fluctuate simultaneously. Then the sum has greater variability than predicted from the individual variances.

## 8. Example: Sampling without replacement creates negative covariance

A box contains \(N=4\) items, of which \(K=2\) items are marked. Randomly select two items sequentially, without replacement. Let \(I_1,I_2\) equal 1 if the item at the corresponding draw is marked, and 0 otherwise.

The probability that a single draw yields a marked item is:

\[
p=\frac{K}{N}=\frac12.
\]

Therefore:

\[
\operatorname{Var}(I_1)=\operatorname{Var}(I_2)
=p(1-p)=\frac14.
\]

If the first draw already yielded a marked item, among the three remaining items only one item is marked. Hence:

\[
P(I_2=1\mid I_1=1)=\frac13.
\]

It follows that:

\[
\begin{aligned}
\mathbb{E}[I_1I_2]
&=P(I_1=1,I_2=1)\\
&=P(I_1=1)P(I_2=1\mid I_1=1)\\
&=\frac12\cdot\frac13=\frac16.
\end{aligned}
\]

Covariance:

\[
\operatorname{Cov}(I_1,I_2)
=\frac16-\frac12\cdot\frac12
=-\frac1{12}.
\]

Let \(S=I_1+I_2\), the number of marked items in the sample. Then:

\[
\begin{aligned}
\operatorname{Var}(S)
&=\frac14+\frac14+2\left(-\frac1{12}\right)\\
&=\boxed{\frac13}.
\end{aligned}
\]

If we wrongly assume the two draws are independent, we would compute the variance as \(1/2\), which is larger than the true value \(1/3\). Sampling without replacement makes the two indicators negatively dependent: drawing a marked item on the first draw reduces the chance of drawing a marked item on the next draw.

In general, if \(n\) items are selected from a population of \(N\) items containing \(K\) marked items without replacement, the number of marked items \(S\) follows a hypergeometric distribution and:

\[
\boxed{
\operatorname{Var}(S)
=n p(1-p)\frac{N-n}{N-1},
\qquad p=\frac{K}{N}
}
\]

for \(N>1\). The factor \((N-n)/(N-1)\) reflects the effect of sampling without replacement. When \(n=N\), the entire population is selected so the number of marked items is no longer random and the variance equals 0.

## 9. Weighted sums and the sample mean

In many problems, random variables have different weights. With:

\[
S=a_1X_1+\cdots+a_nX_n,
\]

the variance is:

\[
\operatorname{Var}(S)
=\sum_i a_i^2\operatorname{Var}(X_i)
+2\sum_{i<j}a_i a_j\operatorname{Cov}(X_i,X_j).
\]

If the variables are pairwise independent:

\[
\operatorname{Var}(S)
=\sum_i a_i^2\operatorname{Var}(X_i).
\]

In particular, for \(n\) independent and identically distributed variables with expectation \(\mu\) and variance \(\sigma^2\), the sample mean:

\[
\overline{X}
=\frac{X_1+\cdots+X_n}{n}
\]

has:

\[
\mathbb{E}[\overline{X}]=\mu,\qquad
\boxed{\operatorname{Var}(\overline{X})=\frac{\sigma^2}{n}}.
\]

The expectation of the sample mean remains equal to the expectation of each observation, while the variance decreases as \(1/n\). The standard deviation of the sample mean decreases as \(1/\sqrt{n}\).

If the variables are correlated, the variance of the sample mean must keep the covariance components:

\[
\operatorname{Var}(\overline{X})
=\frac{1}{n^2}
\left(
\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Therefore, increasing the number of observations does not automatically make the variance of the mean decrease as \(1/n\); the dependence structure among observations also matters.

## 10. Connection to convergence in probability

The variance of a sum explains why the independence assumption often appears in convergence theorems.

Suppose \(X_1,\ldots,X_n\) are independent and identically distributed with expectation \(\mu\) and finite variance \(\sigma^2\). For the sample mean:

\[
\overline{X}_n=\frac1n\sum_{i=1}^{n}X_i,
\]

we already have:

\[
\mathbb{E}[\overline{X}_n]=\mu,\qquad
\operatorname{Var}(\overline{X}_n)=\frac{\sigma^2}{n}.
\]

By Chebyshev's inequality, for every \(\varepsilon>0\):

\[
\begin{aligned}
P(|\overline{X}_n-\mu|\geq\varepsilon)
&\leq
\frac{\operatorname{Var}(\overline{X}_n)}{\varepsilon^2}\\
&=\frac{\sigma^2}{n\varepsilon^2}.
\end{aligned}
\]

As \(n\to\infty\), the right-hand side approaches 0. Therefore:

\[
\boxed{\overline{X}_n\xrightarrow{P}\mu}.
\]

This notation means that the sample mean converges in probability to the expectation \(\mu\): for any fixed positive error, the probability that the sample mean deviates from \(\mu\) by at least that error approaches 0.

The argument above is a proof of the weak law of large numbers in the case of independent and identically distributed variables with finite variance. In fact, the condition of pairwise independence together with the same expectation and finite variance is also sufficient for this Chebyshev argument, since it already guarantees that the total variance adds directly.

If the variables are strongly positively correlated, the covariance components can prevent the variance of the mean from decreasing to 0. In that case, the argument above cannot be used directly without analyzing the dependence structure.

## 11. Computing the variance of a sum programmatically

When the variance of each variable and the covariance matrix are known, we can compute the variance of a weighted sum. Letting \(a\) be the coefficient vector and \(\Sigma\) be the covariance matrix, the matrix formula is:

\[
\boxed{\operatorname{Var}(a^T X)=a^T\Sigma a}.
\]

Here the entry \(\Sigma_{ij}\) is \(\operatorname{Cov}(X_i,X_j)\), while the main diagonal contains the variances.

Python example:

~~~python
def variance_of_weighted_sum(weights, covariance):
    n = len(weights)
    if len(covariance) != n or any(len(row) != n for row in covariance):
        raise ValueError("Covariance matrix must be square and match weights")

    total = 0.0
    for i in range(n):
        for j in range(n):
            total += weights[i] * covariance[i][j] * weights[j]
    return total


variances_and_covariances = [
    [0.25, 0.0],
    [0.0, 0.25],
]

print(variance_of_weighted_sum(
    [1, 1], variances_and_covariances
))  # 0.5
~~~

The matrix in the example represents two variables with variance \(0.25\) and zero covariance, so the total variance is \(0.5\). When inputting real data, the covariance matrix must be symmetric and consistent with the variances on the diagonal. A valid matrix must also be positive semidefinite; if estimated data produce a matrix that does not satisfy this condition, one should check the computation method or the data.

## 12. Problem-solving procedure

When needing to compute the variance of a sum:

1. Write the sum in the form \(S=\sum_i a_iX_i\).
2. Determine the variance of each variable and check that they are finite.
3. Determine whether pairs of variables are independent or at least uncorrelated.
4. If dependence information is present, compute the pairwise covariances.
5. Substitute into the general formula, paying attention to the coefficient \(a_i a_j\) and the factor of 2 before the pairwise sum.
6. Check that the result is nonnegative and consistent with the units and special cases.

If the problem states that the variables are independent, the covariances can be omitted. If the problem only states that the variables have the same distribution or the same expectation, there is not enough basis to omit these components.

## 13. Common mistakes

- **Always adding the variances:** that formula holds only when pairwise covariances equal 0.
- **Treating uncorrelatedness as independence:** zero covariance only rules out linear relationship, not every form of dependence.
- **Requiring mutual independence as a mandatory condition:** pairwise independence is already enough for the variance of a sum to equal the sum of variances.
- **Forgetting the factor of 2:** in the general formula, each covariance appears twice when expanding the square.
- **Ignoring the signs of coefficients:** for weighted sums, the covariance term carries coefficient \(2a_i a_j\), which can be negative if the two coefficients have opposite signs.
- **Confusing expectation and variance:** expectation adds linearly even without independence; variance of a sum requires considering covariance.
- **Assuming sampling without replacement is independent:** draws depend on one another because the population composition changes.
- **Concluding convergence from sample size alone:** one must check the variance of the sample mean or the conditions of the corresponding convergence theorem.

## 14. Self-check exercises

**Exercise 1.** Given \(\operatorname{Var}(X)=4\), \(\operatorname{Var}(Y)=9\), and \(\operatorname{Cov}(X,Y)=2\). Compute \(\operatorname{Var}(X+Y)\).

**Answer:**

\[
\operatorname{Var}(X+Y)=4+9+2\cdot2=17.
\]

**Exercise 2.** X and Y are independent, each with variance 5. Compute the variance of \(3X-2Y\).

**Answer:** Due to independence, the covariance equals 0:

\[
\operatorname{Var}(3X-2Y)
=3^2\cdot5+(-2)^2\cdot5=65.
\]

**Exercise 3.** Given \(X_1=X_2=X\) and \(\operatorname{Var}(X)=0.25\). Compute the variance of \(X_1+X_2\).

**Answer:** The two variables are identical, so the covariance equals \(0.25\):

\[
\operatorname{Var}(X_1+X_2)
=0.25+0.25+2(0.25)=1.
\]

**Exercise 4.** If \(\operatorname{Cov}(X,Y)=0\), can we conclude that X and Y are independent?

**Answer:** No. For example, \(Y=X^2\) with X uniformly taking the values \(-1,0,1\) gives zero covariance, yet Y depends completely on X.

**Exercise 5.** There are 10 independent variables each with variance 4. Compute the variance of their sum and the variance of their mean.

**Answer:**

\[
\operatorname{Var}\left(\sum_{i=1}^{10}X_i\right)
=10\cdot4=40,
\]

\[
\operatorname{Var}\left(\frac1{10}\sum_{i=1}^{10}X_i\right)
=\frac{40}{100}=0.4.
\]

**Exercise 6.** In a sample without replacement, two indicators \(I_1,I_2\) each have variance \(1/4\) and covariance \(-1/12\). Compute the variance of their sum.

**Answer:**

\[
\operatorname{Var}(I_1+I_2)
=\frac14+\frac14+2\left(-\frac1{12}\right)
=\frac13.
\]

**Exercise 7.** Independent and identically distributed variables have variance \(\sigma^2=9\). Use Chebyshev's inequality to bound the probability that the mean of 100 variables deviates from the expectation by at least 0.5.

**Answer:**

\[
P(|\overline{X}_{100}-\mu|\geq0.5)
\leq\frac{9}{100\cdot0.5^2}
=0.36.
\]

The variance of a sum reflects both the individual variability of each component and the relationships among them. The independence assumption allows eliminating the covariances, but when variables are dependent, those components must be retained and analyzed before drawing conclusions about variability or convergence.
