# Random vectors and relationships between components

## 1. When multiple random quantities occur at the same time

In a computer system, response time, CPU usage, memory usage, and the number of waiting requests can all vary. If we study each quantity only individually, we do not yet know how they change together. For instance, does high CPU load often go along with long response times? Is memory usage related to the number of requests currently being processed?

We describe multiple random quantities on the same experiment using a **random vector**. This vector allows studying the joint distribution, marginal distributions of each component, dependence, covariance, and correlation between quantities.

## 2. Definition of a random vector

Given a probability space \((\Omega,\mathcal F,P)\). A \(d\)-dimensional random vector is a mapping

\[
\mathbf X=(X_1,X_2,\ldots,X_d):\Omega\rightarrow\mathbb R^d,
\]

where each \(X_i\) is a real random variable. For each outcome \(\omega\in\Omega\), the vector takes the value

\[
\mathbf X(\omega)=
(X_1(\omega),X_2(\omega),\ldots,X_d(\omega)).
\]

The components are determined together from a single outcome of the experiment, so they can be dependent on one another. The random vector groups the components into one object to describe them simultaneously.

For example, in a single request-processing run, one can set

\[
\mathbf X=(X_1,X_2,X_3)
=(\text{response time},\text{CPU},\text{memory}).
\]

Each component has its own units and range of values. When computing, one must keep units clear: time may be in milliseconds, CPU in percent, memory in megabytes.

## 3. Joint distribution

### 3.1. Joint cumulative distribution function

The joint cumulative distribution function of the vector \(\mathbf X=(X_1,\ldots,X_d)\) is defined by

\[
F_{\mathbf X}(x_1,\ldots,x_d)
=P(X_1\le x_1,\ldots,X_d\le x_d).
\]

This function describes the probability that all components simultaneously do not exceed their respective thresholds. For two components:

\[
F_{X,Y}(x,y)=P(X\le x,\ Y\le y).
\]

Unlike knowing \(F_X\) and \(F_Y\) separately, the joint distribution function also contains information about the relationship between \(X\) and \(Y\).

### 3.2. Discrete case

If the components take discrete values, we use the **joint probability mass function**:

\[
p_{\mathbf X}(x_1,\ldots,x_d)
=P(X_1=x_1,\ldots,X_d=x_d).
\]

These probabilities are non-negative and their sum over all possible tuples of values equals 1:

\[
\sum_{x_1}\cdots\sum_{x_d}
p_{\mathbf X}(x_1,\ldots,x_d)=1.
\]

For two discrete random variables \(X,Y\), the joint distribution can be represented by a table:

| \(X\backslash Y\) | \(y_1\) | \(y_2\) | Row total |
|---|---:|---:|---:|
| \(x_1\) | \(p_{11}\) | \(p_{12}\) | \(P(X=x_1)\) |
| \(x_2\) | \(p_{21}\) | \(p_{22}\) | \(P(X=x_2)\) |
| Column total | \(P(Y=y_1)\) | \(P(Y=y_2)\) | 1 |

Each cell is the probability that the two variables together take a pair of values; row totals and column totals give the marginal distributions.

### 3.3. Continuous case

If the vector has a joint probability density \(f_{\mathbf X}\), then for a region \(D\subseteq\mathbb R^d\):

\[
P(\mathbf X\in D)=\int_D f_{\mathbf X}(\mathbf x)\,d\mathbf x.
\]

The density is non-negative and its integral over all of \(\mathbb R^d\) equals 1. For two continuous variables:

\[
P(a<X\le b,\ c<Y\le d)
=\int_a^b\int_c^d f_{X,Y}(x,y)\,dy\,dx.
\]

The value of the density at a point is not the probability at that point. For continuous distributions, the probability that a variable takes an exact single value is usually 0; probability is computed over an interval or region.

## 4. Marginal distributions and conditional distributions

### 4.1. Obtaining marginal distributions from the joint distribution

The marginal distribution of a component is found by eliminating the remaining components from the joint description.

For two discrete variables:

\[
P(X=x)=\sum_y P(X=x,Y=y),
\]

\[
P(Y=y)=\sum_x P(X=x,Y=y).
\]

For two continuous variables with a joint density:

\[
f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy,
\]

\[
f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx.
\]

The operation of summing or integrating to obtain a marginal distribution is usually called *marginalization*.

### 4.2. Conditional distributions

If \(P(Y=y)>0\), in the discrete case:

\[
P(X=x\mid Y=y)
=\frac{P(X=x,Y=y)}{P(Y=y)}.
\]

For continuous densities, at values \(y\) where \(f_Y(y)>0\), the conditional density is written:

\[
f_{X\mid Y}(x\mid y)
=\frac{f_{X,Y}(x,y)}{f_Y(y)}.
\]

The conditional distribution answers the question: if one component is known to take a certain value, how does the distribution of the remaining component change?

## 5. Independence between components

### 5.1. Independence of two random variables

Two random variables \(X,Y\) are independent if for all measurable sets \(A,B\):

\[
P(X\in A,\ Y\in B)=P(X\in A)P(Y\in B).
\]

In the discrete case, the equivalent condition is

\[
\boxed{P(X=x,Y=y)=P(X=x)P(Y=y)}
\]

for all pairs of values \(x,y\).

If a joint density exists, the two variables are independent if and only if

\[
f_{X,Y}(x,y)=f_X(x)f_Y(y)
\]

almost everywhere on the domain of definition.

Independence means that knowing the value of one variable provides no additional probabilistic information about the other. Knowing only the two marginal distributions is not enough to conclude independence; the joint distribution or an equivalent argument is needed.

### 5.2. Independence of multiple components

The variables \(X_1,\ldots,X_d\) are mutually independent if for all measurable sets \(A_1,\ldots,A_d\):

\[
P(X_1\in A_1,\ldots,X_d\in A_d)
=\prod_{i=1}^{d}P(X_i\in A_i).
\]

In the discrete case, this can be checked by factoring the joint probability mass function into a product:

\[
p_{\mathbf X}(x_1,\ldots,x_d)
=\prod_{i=1}^{d}p_{X_i}(x_i).
\]

Mutual independence is stronger than pairwise independence. With three or more variables, each pair being independent does not guarantee that the entire group is mutually independent.

### 5.3. Example of two independent components

Toss a fair coin twice. Set \(X=1\) if the first toss lands heads, \(X=0\) if it lands tails; \(Y\) is defined similarly for the second toss. The four pairs of values have probabilities:

| \((X,Y)\) | Probability |
|---|---:|
| \((0,0)\) | \(1/4\) |
| \((0,1)\) | \(1/4\) |
| \((1,0)\) | \(1/4\) |
| \((1,1)\) | \(1/4\) |

We have \(P(X=1)=P(Y=1)=1/2\). For all \(x,y\in\{0,1\}\), the joint probability equals the product of the two marginal probabilities. Therefore \(X,Y\) are independent.

## 6. Expectation of a random vector

If the expectations exist, the expectation of a vector is defined componentwise:

\[
\boxed{
E[\mathbf X]
=\boldsymbol\mu
=(E[X_1],E[X_2],\ldots,E[X_d])^T.
}
\]

The expectation is a deterministic vector, not necessarily a value that the random vector can take in a single trial.

For a linear combination \(a_1X_1+\cdots+a_dX_d\), linearity of expectation gives:

\[
E\left[\sum_{i=1}^{d}a_iX_i+b\right]
=\sum_{i=1}^{d}a_iE[X_i]+b.
\]

One does not need to assume that the components are independent to use this linearity property, provided the relevant expectations exist.

## 7. Covariance and correlation

### 7.1. Covariance

For two variables with finite expectation and finite variance, covariance is defined as:

\[
\boxed{
\operatorname{Cov}(X,Y)
=E[(X-E[X])(Y-E[Y])]
}.
\]

An equivalent computational form is

\[
\operatorname{Cov}(X,Y)=E[XY]-E[X]E[Y].
\]

Sign interpretation:

- Positive covariance: the two variables tend to increase together or decrease together relative to their mean values.
- Negative covariance: when one variable is above its mean, the other tends to be below its mean.
- Zero covariance: no linear relationship as measured by covariance.

Covariance depends on units of measurement. If converting milliseconds to seconds, the covariance value changes by the unit conversion factor.

### 7.2. Correlation coefficient

To standardize covariance, we use the Pearson correlation coefficient:

\[
\boxed{
\rho_{X,Y}
=\frac{\operatorname{Cov}(X,Y)}
{\sigma_X\sigma_Y}
}
\]

when both standard deviations are positive. The correlation coefficient is dimensionless and always lies in the interval \([-1,1]\).

- \(\rho=1\): perfect increasing linear relationship.
- \(\rho=-1\): perfect decreasing linear relationship.
- \(\rho=0\): no linear correlation.

Zero correlation does not mean the two variables are independent. Correlation only measures the degree of linear association; nonlinear relationships can still exist.

### 7.3. Independence implies zero covariance

If \(X,Y\) are independent and the necessary expectations and expectation of the product are finite, then

\[
E[XY]=E[X]E[Y].
\]

Hence

\[
\boxed{\operatorname{Cov}(X,Y)=0.}
\]

The converse is not true in general: zero covariance is not enough to conclude independence.

### 7.4. Example: uncorrelated yet dependent

Let \(X\) uniformly take the three values \(-1,0,1\), and set \(Y=X^2\). Then:

\[
E[X]=\frac{-1+0+1}{3}=0,
\qquad E[Y]=\frac{1+0+1}{3}=\frac23.
\]

Because \(XY=X^3\), we have

\[
E[XY]=\frac{-1+0+1}{3}=0.
\]

Therefore

\[
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y]=0.
\]

However, \(Y\) is completely determined by \(X\): if \(X=0\) then \(Y=0\), while if \(X=-1\) or \(X=1\) then \(Y=1\). The two variables are clearly dependent even though the covariance equals 0. This example shows one should not replace checking independence with checking correlation.

## 8. Covariance matrix

For a random vector \(\mathbf X=(X_1,\ldots,X_d)^T\), the covariance matrix is

\[
\boxed{
\Sigma=\operatorname{Cov}(\mathbf X)
=E[(\mathbf X-\boldsymbol\mu)
(\mathbf X-\boldsymbol\mu)^T]
}.
\]

The entry in row \(i\), column \(j\) is

\[
\Sigma_{ij}=\operatorname{Cov}(X_i,X_j).
\]

For three components, the matrix has the form

\[
\Sigma=
\begin{bmatrix}
\operatorname{Var}(X_1)&\operatorname{Cov}(X_1,X_2)&\operatorname{Cov}(X_1,X_3)\\
\operatorname{Cov}(X_2,X_1)&\operatorname{Var}(X_2)&\operatorname{Cov}(X_2,X_3)\\
\operatorname{Cov}(X_3,X_1)&\operatorname{Cov}(X_3,X_2)&\operatorname{Var}(X_3)
\end{bmatrix}.
\]

Important properties:

1. \(\Sigma\) is symmetric because \(\operatorname{Cov}(X_i,X_j)=\operatorname{Cov}(X_j,X_i)\).
2. The diagonal entries are variances, always non-negative.
3. \(\Sigma\) is positive semidefinite: for every constant vector \(a\in\mathbb R^d\), \(a^T\Sigma a\ge0\). Indeed, this expression is precisely the variance of the linear combination \(a^T\mathbf X\).
4. If the components are pairwise independent and have finite variance, all off-diagonal entries equal 0.

A covariance matrix being diagonal does not automatically prove the components are independent. It only indicates that each pair is uncorrelated. For a vector with a multivariate normal distribution, uncorrelated components are independent; this special conclusion requires the normal distribution assumption.

### 8.1. Linear transformation

Given a constant matrix \(A\) and a constant vector \(b\), set

\[
\mathbf Z=A\mathbf X+b.
\]

Then

\[
E[\mathbf Z]=A\boldsymbol\mu+b,
\qquad
\boxed{\operatorname{Cov}(\mathbf Z)=A\Sigma A^T.}
\]

Linear transformations are often used when combining or changing coordinate systems of features. For example, the total load of two services is \(Z=X_1+X_2\), in which case

\[
\operatorname{Var}(Z)
=\operatorname{Var}(X_1)+\operatorname{Var}(X_2)
+2\operatorname{Cov}(X_1,X_2).
\]

Only when the two components are uncorrelated does the covariance term equal 0; if independent with finite variances, this definitely holds.

## 9. Combined example: two attributes of a single die roll

Roll a fair die. Set:

- \(X=1\) if the outcome is even, \(X=0\) if the outcome is odd.
- \(Y=1\) if the outcome is greater than 3, \(Y=0\) if the outcome is not greater than 3.

Outcome table of the six faces:

| Outcome | \(X\) | \(Y\) | Probability |
|---:|---:|---:|---:|
| 1 | 0 | 0 | \(1/6\) |
| 2 | 1 | 0 | \(1/6\) |
| 3 | 0 | 0 | \(1/6\) |
| 4 | 1 | 1 | \(1/6\) |
| 5 | 0 | 1 | \(1/6\) |
| 6 | 1 | 1 | \(1/6\) |

Grouping outcomes with the same pair \((X,Y)\), we obtain the joint distribution:

| \(X\backslash Y\) | \(Y=0\) | \(Y=1\) | Total |
|---|---:|---:|---:|
| \(X=0\) | \(2/6\) | \(1/6\) | \(1/2\) |
| \(X=1\) | \(1/6\) | \(2/6\) | \(1/2\) |
| Total | \(1/2\) | \(1/2\) | 1 |

We have \(P(X=1)=P(Y=1)=1/2\). If independent, then

\[
P(X=1,Y=1)=\frac12\cdot\frac12=\frac14.
\]

But from the table, the joint probability is \(2/6=1/3\). Therefore \(X,Y\) are dependent.

Because \(X,Y\) are indicator variables, \(E[X]=E[Y]=1/2\) and \(XY=1\) only at the two outcomes 4 and 6. Hence

\[
E[XY]=\frac26=\frac13,
\qquad
\operatorname{Cov}(X,Y)=\frac13-\frac14=\frac1{12}.
\]

Each variable has variance \(1/4\), so the correlation coefficient is

\[
\rho_{X,Y}
=\frac{1/12}{\sqrt{(1/4)(1/4)}}
=\frac13.
\]

The result shows that the two attributes computed from the same roll have a positive association: even numbers tend to go along with outcomes greater than 3 in this model.

## 10. Applications in computer science

### 10.1. System load analysis

One can construct the vector

\[
\mathbf X=(\text{CPU},\text{RAM},\text{latency},\text{number of waiting requests}).
\]

Marginal distributions tell what values each metric usually takes. The joint distribution describes which combinations of states can occur. Covariance and correlation help detect metrics that tend to vary together, thereby forming hypotheses about performance bottlenecks.

Correlation does not prove causality. For example, CPU and latency increasing together may be caused by a third background load; experimental design or additional analysis is needed to determine the cause.

### 10.2. Multi-feature data

A data record can contain multiple random features such as session age, number of visits, duration, and data size. A random vector describes the entire record; the covariance matrix summarizes linear relationships between pairs of features.

In data processing, this matrix is used for standardization, detecting features with redundant information, principal component analysis, and building statistical models. Features being uncorrelated does not mean they are completely unrelated.

### 10.3. Simulation and risk assessment

When simulating a system consisting of multiple sources of randomness, the independence assumption directly affects the result. If processing time and waiting time are dependent, simulating two independent quantities can misestimate overload probability or completion time.

Therefore, one must clearly specify the joint model or test the independence assumption before generating samples separately for each component.

## 11. Procedure for analyzing a random vector

When encountering a problem with multiple random quantities, one can follow the sequence:

1. Identify the components \(X_1,\ldots,X_d\), and the meaning and units of each variable.
2. Describe the joint distribution, via a probability table, probability mass function, density, or cumulative distribution function.
3. Obtain marginal distributions by summing or integrating over the remaining components.
4. If the effect of one component needs to be known, compute the conditional distribution.
5. Check independence by comparing the joint distribution with the product of the marginal distributions.
6. Compute expectation, variance, covariance, and correlation coefficient when the necessary moments exist.
7. Use the covariance matrix to examine relationships of the entire vector; do not infer independence solely from off-diagonal entries being 0.
8. Check model assumptions using data or experimental design, especially when applying to real systems.

## 12. Self-check exercises

**Exercise 1.** A random vector has two components \(X,Y\) with distribution table:

| \(X\backslash Y\) | 0 | 1 |
|---|---:|---:|
| 0 | \(1/4\) | \(1/4\) |
| 1 | \(1/4\) | \(1/4\) |

Are the two components independent?

Row totals and column totals all equal \(1/2\). Each cell equals \(1/4=(1/2)(1/2)\), so \(X,Y\) are independent.

**Exercise 2.** Using the table in Exercise 1, compute \(E[X]\), \(E[Y]\), \(E[XY]\), and \(\operatorname{Cov}(X,Y)\).

We have \(E[X]=E[Y]=1/2\). Only the cell \((1,1)\) contributes to \(XY\), so \(E[XY]=1/4\). Therefore

\[
\operatorname{Cov}(X,Y)=\frac14-\frac12\cdot\frac12=0.
\]

**Exercise 3.** Given \(Y=X^2\), where \(X\) uniformly takes the values \(-1,0,1\). Why are \(X,Y\) not independent even though covariance equals 0?

Because \(Y\) is completely determined by \(X\), knowing \(X\) determines \(Y\). We computed \(\operatorname{Cov}(X,Y)=0\), but that only tells there is no linear correlation; it does not guarantee independence.

**Exercise 4.** If \(\mathbf Z=A\mathbf X+b\), what is the formula for the covariance matrix of \(\mathbf Z\)?

With \(A,b\) being constants and the covariance matrix of \(\mathbf X\) being \(\Sigma\), we have

\[
\operatorname{Cov}(\mathbf Z)=A\Sigma A^T.
\]

The exercises test the ability to read joint distributions, compute moments, distinguish uncorrelated from independent, and apply linear transformations.
