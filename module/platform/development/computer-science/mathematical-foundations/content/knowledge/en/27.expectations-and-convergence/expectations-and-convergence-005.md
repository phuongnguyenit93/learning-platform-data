# Covariance, correlation, and dependence

Expectation describes the average value of a random variable, while variance describes how much that variable fluctuates around its expectation. However, in many problems, we need to know **how two random variables change together**. For instance, does increasing network load tend to accompany increasing latency, is the number of incoming requests related to the number of errors, or do the runtimes of two components fluctuate in the same direction?

**Covariance** measures the direction of joint linear variation of two variables. The **correlation coefficient** standardizes covariance to obtain a unitless scale, making comparisons convenient. Both provide information about the relationship, but neither describes every form of dependence. In particular, zero correlation is not sufficient to conclude that two variables are independent.

This lesson belongs to the **Expectation and Convergence** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners develop the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures.

After this lesson, learners can:

- Define covariance and compute covariance from expectations or joint distributions.
- Explain the meaning of positive, negative, and zero covariance.
- Use linearity properties to compute the covariance of combinations of variables.
- Compute the variance of a sum of multiple variables taking covariance terms into account.
- Standardize covariance into the Pearson correlation coefficient.
- Apply the Cauchy–Schwarz inequality to prove that the correlation coefficient lies in \([-1,1]\).
- Distinguish independence, uncorrelatedness, and dependence.
- Explain why correlation does not prove causality.
- Use conditional covariance and covariance matrices in multi-variable models.
- Compute sample covariance and sample correlation from observed data.

## 1. Why measure joint variation?

Given two random variables \(X,Y\) with finite expectations. We are interested in whether large values of \(X\) tend to occur together with large values of \(Y\), or whether one variable tends to decrease when the other increases.

One way to view this is to examine deviations from the expectation:

\[
X-E[X],\qquad Y-E[Y].
\]

- If both tend to be greater than their expectations or both smaller than their expectations together, the product of the two deviations is typically positive.
- If one variable tends to be greater than its expectation while the other is smaller than its expectation, the product of the two deviations is typically negative.
- If positive and negative products balance out in expectation, the covariance can be 0.

Covariance takes the expectation of the product of these two deviations. Therefore, it measures the direction of joint linear variation.

### 1.1. Intuitive example

Suppose \(X\) is the number of requests arriving at a server in one second and \(Y\) is the response latency:

- If high load tends to accompany high latency, we expect positive covariance.
- If high load tends to accompany low latency because the system distributes load more effectively, covariance can be negative.
- If there is no clear linear relationship, covariance can be close to 0.

This is only a statistical interpretation. To conclude a relationship between two quantities, one must examine the data-generating mechanism, hidden variables, sampling method, and nonlinear forms of dependence.

## 2. Definition of covariance

For two random variables \(X,Y\) with finite expectations and integrable product of deviations, **covariance** is defined as:

\[
\boxed{
\operatorname{Cov}(X,Y)
=
E[(X-E[X])(Y-E[Y])].
}
\]

Set:

\[
\mu_X=E[X],\qquad \mu_Y=E[Y].
\]

We also write:

\[
\operatorname{Cov}(X,Y)
=E[(X-\mu_X)(Y-\mu_Y)].
\]

To use the variance and correlation formulas in this lesson, we typically assume \(X,Y\) have finite second moments:

\[
E[X^2]<\infty,\qquad E[Y^2]<\infty.
\]

Then covariance is finite.

### 2.1. Convenient computation formula

Expanding the product:

\[
\begin{aligned}
\operatorname{Cov}(X,Y)
&=E[(X-\mu_X)(Y-\mu_Y)]\\
&=E[XY-\mu_XY-\mu_YX+\mu_X\mu_Y]\\
&=E[XY]-\mu_XE[Y]-\mu_YE[X]+\mu_X\mu_Y\\
&=E[XY]-\mu_X\mu_Y.
\end{aligned}
\]

Therefore:

\[
\boxed{
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y].
}
\]

This formula is often easy to use when the joint distribution is known or \(E[XY]\) can be computed.

### 2.2. Covariance of a variable with itself

Let \(Y=X\):

\[
\begin{aligned}
\operatorname{Cov}(X,X)
&=E[(X-E[X])^2]\\
&=\operatorname{Var}(X).
\end{aligned}
\]

Hence:

\[
\boxed{\operatorname{Cov}(X,X)=\operatorname{Var}(X).}
\]

Variance is a special case of covariance when the two variables are the same.

### 2.3. Symmetry

From the definition:

\[
\begin{aligned}
\operatorname{Cov}(X,Y)
&=E[(X-E[X])(Y-E[Y])]\\
&=E[(Y-E[Y])(X-E[X])]\\
&=\operatorname{Cov}(Y,X).
\end{aligned}
\]

Thus:

\[
\boxed{\operatorname{Cov}(X,Y)=\operatorname{Cov}(Y,X).}
\]

The order of the two variables does not change the covariance.

## 3. Meaning of the sign of covariance

Covariance can be positive, negative, or equal to 0.

### 3.1. Positive covariance

If:

\[
\operatorname{Cov}(X,Y)>0,
\]

the two variables tend to vary in the same direction in the linear sense: when \(X\) is higher than its expectation, \(Y\) also tends to be higher than its expectation; when \(X\) is lower than its expectation, \(Y\) also tends to be lower than its expectation.

For example, the number of requests and total processing time can have positive covariance.

### 3.2. Negative covariance

If:

\[
\operatorname{Cov}(X,Y)<0,
\]

the two variables tend to vary in opposite directions: high values of one variable tend to go with low values of the other.

For example, if increasing the number of worker machines reduces waiting time, the number of worker machines and waiting time can have negative covariance within the operating range considered.

### 3.3. Zero covariance

If:

\[
\operatorname{Cov}(X,Y)=0,
\]

we say \(X,Y\) are **uncorrelated in the covariance sense** or linearly uncorrelated.

This does not confirm that the two variables are independent. They can still be related by a nonlinear rule.

Important example:

- \(X\) uniformly takes the values \(-1,0,1\).
- \(Y=X^2\).

Then \(Y\) is completely determined by \(X\), so the two variables are dependent. Yet the covariance is 0; we will compute it explicitly in a later section.

### 3.4. Units of covariance

If \(X\) is measured in seconds and \(Y\) is measured in number of requests, covariance has units of seconds times number of requests.

If the units of measurement change, the covariance value changes by the conversion factors. Therefore, the absolute magnitude of covariance is difficult to compare across pairs of variables with different units. The correlation coefficient resolves this scaling issue by standardizing.

## 4. Computing covariance from the joint distribution

If \(X,Y\) are discrete variables with a joint distribution, we compute:

\[
E[XY]=\sum_x\sum_y xy\,P(X=x,Y=y).
\]

Then:

\[
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y].
\]

For continuous variables with joint density \(f_{X,Y}(x,y)\):

\[
E[XY]=
\int_{-\infty}^{\infty}
\int_{-\infty}^{\infty}
xy f_{X,Y}(x,y)\,dx\,dy,
\]

if the integral exists.

### 4.1. Example from a joint distribution table

Suppose \(X,Y\) are two indicator variables taking value 0 or 1, with joint distribution:

| \(X\) | \(Y\) | Probability |
|---:|---:|---:|
| 1 | 1 | 0.30 |
| 1 | 0 | 0.10 |
| 0 | 1 | 0.20 |
| 0 | 0 | 0.40 |

The probabilities sum to 1.

Expectation of \(X\):

\[
E[X]=1(0.30)+1(0.10)=0.40.
\]

Expectation of \(Y\):

\[
E[Y]=1(0.30)+1(0.20)=0.50.
\]

The product \(XY\) equals 1 only when \(X=Y=1\), so:

\[
E[XY]=0.30.
\]

Therefore:

\[
\begin{aligned}
\operatorname{Cov}(X,Y)
&=E[XY]-E[X]E[Y]\\
&=0.30-(0.40)(0.50)\\
&=0.10.
\end{aligned}
\]

Positive covariance shows that the two events tend to occur together more often than suggested by the product of their marginal probabilities.

### 4.2. Checking via intersection probability

For two indicator variables:

\[
X=\mathbf{1}_A,\qquad Y=\mathbf{1}_B,
\]

we have:

\[
E[X]=P(A),\quad E[Y]=P(B),\quad E[XY]=P(A\cap B).
\]

Therefore:

\[
\boxed{
\operatorname{Cov}(\mathbf{1}_A,\mathbf{1}_B)
=P(A\cap B)-P(A)P(B).
}
\]

If \(A,B\) are independent then \(P(A\cap B)=P(A)P(B)\), so the covariance is 0.

## 5. Algebraic properties of covariance

Covariance has properties that help simplify calculations.

### 5.1. Additivity in each argument

For variables with suitable moments:

\[
\boxed{
\operatorname{Cov}(X+Y,Z)
=\operatorname{Cov}(X,Z)+\operatorname{Cov}(Y,Z).
}
\]

More generally:

\[
\operatorname{Cov}\left(\sum_{i=1}^{m}X_i,
\sum_{j=1}^{n}Y_j\right)
=
\sum_{i=1}^{m}\sum_{j=1}^{n}
\operatorname{Cov}(X_i,Y_j).
\]

### 5.2. Multiplying by constants and adding constants

For constants \(a,b,c,d\):

\[
\boxed{
\operatorname{Cov}(aX+b,cY+d)
=ac\,\operatorname{Cov}(X,Y).
}
\]

Adding a constant does not change covariance because deviations around the expectation remain unchanged. Multiplying by constants scales covariance by the product of the two coefficients.

Corollary:

\[
\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X).
\]

### 5.3. Covariance with a sum

Example:

\[
\operatorname{Cov}(X+Y,X)
=\operatorname{Var}(X)+\operatorname{Cov}(Y,X).
\]

This formula shows that when a quantity is a sum of multiple components, the relationship of the sum with a variable depends on both the variance of that variable and the relevant covariances.

### 5.4. Covariance is not always nonnegative

Unlike variance, covariance need not be nonnegative:

\[
\operatorname{Var}(X)\geq0,
\]

whereas:

\[
\operatorname{Cov}(X,Y)
\]

can be negative, positive, or equal to 0.

This is a point to keep in mind when manipulating expressions containing covariance.

## 6. Variance of sums and the role of dependence

For two variables \(X,Y\):

\[
\begin{aligned}
\operatorname{Var}(X+Y)
&=E[((X-E[X])+(Y-E[Y]))^2]\\
&=\operatorname{Var}(X)+\operatorname{Var}(Y)\\
&\quad+2\operatorname{Cov}(X,Y).
\end{aligned}
\]

Hence:

\[
\boxed{
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
}
\]

For the difference:

\[
\boxed{
\operatorname{Var}(X-Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
}
\]

### 6.1. Example

Suppose:

\[
\operatorname{Var}(X)=4,\quad
\operatorname{Var}(Y)=9,\quad
\operatorname{Cov}(X,Y)=2.
\]

Then:

\[
\operatorname{Var}(X+Y)=4+9+2(2)=17.
\]

If we omit covariance, we would compute 13 and underestimate the variance of the sum.

For the difference:

\[
\operatorname{Var}(X-Y)=4+9-2(2)=9.
\]

### 6.2. Sum of multiple variables

For \(X_1,\ldots,X_n\):

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=
\sum_{i=1}^{n}\operatorname{Var}(X_i)
+
2\sum_{1\leq i<j\leq n}
\operatorname{Cov}(X_i,X_j).
}
\]

If the variables are pairwise independent and have finite variances, the covariances between pairs equal 0. Then:

\[
\operatorname{Var}\left(\sum_iX_i\right)
=\sum_i\operatorname{Var}(X_i).
\]

This is why independence is very useful in analyzing sums of multiple random variables.

### 6.3. Example with independent variables

If \(X,Y\) are independent with variances 4 and 9 respectively, then:

\[
\operatorname{Cov}(X,Y)=0
\]

and:

\[
\operatorname{Var}(X+Y)=4+9=13.
\]

If they are dependent and have positive covariance 2, the variance of the sum increases to 17 as in the previous example.

## 7. Independence and uncorrelatedness

Two random variables \(X,Y\) are **independent** if for all measurable sets \(A,B\):

\[
P(X\in A,Y\in B)=P(X\in A)P(Y\in B).
\]

Independence is a strong condition: knowing the value of one variable does not change the distribution of the other.

If \(X,Y\) are independent and have suitable first moments, we have:

\[
E[XY]=E[X]E[Y].
\]

Therefore:

\[
\boxed{
X,Y\text{ independent}
\Longrightarrow
\operatorname{Cov}(X,Y)=0.
}
\]

If the variances are finite, this corollary applies directly.

### 7.1. The converse is not true

Uncorrelatedness does not guarantee independence. Covariance only measures the average linear relationship, so it can miss a completely deterministic nonlinear relationship.

Consider:

\[
P(X=-1)=P(X=0)=P(X=1)=\frac13
\]

and:

\[
Y=X^2.
\]

Then:

\[
E[X]=\frac{-1+0+1}{3}=0,
\]

\[
E[Y]=\frac{1+0+1}{3}=\frac23.
\]

On the other hand:

\[
E[XY]=E[X^3]
=\frac{-1+0+1}{3}=0.
\]

Therefore:

\[
\operatorname{Cov}(X,Y)
=0-\left(0\cdot\frac23\right)=0.
\]

However, \(Y\) is completely determined by \(X\). For example, if \(X=0\) is known, certainly \(Y=0\); if \(X=1\) is known, certainly \(Y=1\). The two variables are clearly dependent.

### 7.2. Pairwise independence and mutual independence

For three or more variables, pairwise independence also does not guarantee mutual independence.

For example, let \(X,Y\) be two fair, independent Bernoulli bits, and set:

\[
Z=X\oplus Y,
\]

where \(\oplus\) is the XOR operation.

Every pair among \((X,Y),(X,Z),(Y,Z)\) is pairwise independent. Yet knowing \(X,Y\) determines \(Z\) exactly, so the triple is not mutually independent.

This reminds us that:

- Pairwise independence is a local condition for each pair of variables.
- Mutual independence is a stronger condition for the entire collection of variables.
- Formulas that only need zero covariance can use pairwise independence; conclusions requiring full independence must check the stronger condition.

## 8. Pearson correlation coefficient

Covariance depends on measurement units. To standardize it, we divide covariance by the product of the standard deviations.

If:

\[
\operatorname{Var}(X)>0,\qquad
\operatorname{Var}(Y)>0,
\]

the Pearson correlation coefficient is:

\[
\boxed{
\rho_{X,Y}
=
\frac{\operatorname{Cov}(X,Y)}
{\sigma_X\sigma_Y}
}
\]

where:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)},\qquad
\sigma_Y=\sqrt{\operatorname{Var}(Y)}.
\]

The correlation coefficient is unitless and lies between \(-1\) and \(1\).

### 8.1. Why does correlation lie in \([-1,1]\)?

By the Cauchy–Schwarz inequality:

\[
|E[UV]|^2\leq E[U^2]E[V^2].
\]

Choose:

\[
U=X-E[X],\qquad V=Y-E[Y].
\]

We have:

\[
|E[UV]|^2
\leq
\operatorname{Var}(X)\operatorname{Var}(Y).
\]

Taking square roots of both sides:

\[
|\operatorname{Cov}(X,Y)|
\leq\sigma_X\sigma_Y.
\]

Dividing by \(\sigma_X\sigma_Y>0\):

\[
\boxed{-1\leq\rho_{X,Y}\leq1.}
\]

### 8.2. Interpreting the correlation coefficient

- \(\rho\) close to \(+1\): strong positive linear relationship.
- \(\rho\) close to \(-1\): strong negative linear relationship.
- \(\rho\) close to \(0\): weak or unclear linear relationship; nonlinear dependence may still exist.
- \(\rho=+1\): perfect positive linear relationship almost surely.
- \(\rho=-1\): perfect negative linear relationship almost surely.

The correlation coefficient should not be interpreted as the percentage of one variable explained by the other. It is a standardized measure of linear association.

### 8.3. When correlation is undefined

If a variable has variance equal to 0, that variable is almost surely constant. Then its standard deviation is 0 and the denominator in the correlation formula is 0.

Therefore, the Pearson correlation coefficient is undefined if either variable has zero variance.

## 9. Perfect linear relationship

By the equality condition in the Cauchy–Schwarz inequality, if two variables have positive variance then:

\[
\rho_{X,Y}=1
\]

if and only if there exist constants \(a>0,b\) such that:

\[
Y=aX+b
\]

almost surely.

Similarly:

\[
\rho_{X,Y}=-1
\]

if and only if there exist \(a<0,b\) such that:

\[
Y=aX+b
\]

almost surely.

If \(|\rho|=1\), all data points lie on a straight line in the \((X,Y)\)-plane, ignoring outcome sets of probability 0.

### 9.1. Example of perfect positive correlation

Given:

\[
Y=3X+5.
\]

If \(\operatorname{Var}(X)>0\), we have:

\[
\operatorname{Cov}(X,Y)
=\operatorname{Cov}(X,3X+5)
=3\operatorname{Var}(X).
\]

The standard deviation of \(Y\) is:

\[
\sigma_Y=3\sigma_X.
\]

Therefore:

\[
\rho_{X,Y}
=\frac{3\operatorname{Var}(X)}
{\sigma_X(3\sigma_X)}
=1.
\]

### 9.2. Example of perfect negative correlation

Given:

\[
Y=-2X+7.
\]

Then:

\[
\operatorname{Cov}(X,Y)=-2\operatorname{Var}(X)
\]

and:

\[
\sigma_Y=2\sigma_X.
\]

It follows that:

\[
\rho_{X,Y}=-1.
\]

## 10. Properties of the correlation coefficient

### 10.1. Unchanged when adding constants

For \(a,c\ne0\):

\[
\rho_{X+b,Y+d}=\rho_{X,Y}.
\]

Shifting the origin of measurement does not affect correlation.

### 10.2. Sign flip when reversing the sign of one variable

For \(a,c\ne0\):

\[
\boxed{
\rho_{aX+b,cY+d}
=
\operatorname{sgn}(ac)\rho_{X,Y}.
}
\]

- Multiplying both variables by positive coefficients preserves the correlation.
- Multiplying one variable by a negative coefficient flips the sign of the correlation.
- Multiplying both variables by negative coefficients preserves the sign of the correlation.

### 10.3. Unit independence

If time is converted from seconds to milliseconds, the variable is multiplied by 1000. The standard deviation is also multiplied by 1000, so the correlation coefficient does not change.

This is an advantage over covariance, which changes with measurement units.

### 10.4. Correlation does not measure every form of relationship

The Pearson correlation coefficient measures linear relationships. A curved relationship can be very tight while the correlation coefficient equals 0.

The example \(Y=X^2\) with \(X\) symmetric around 0 is such a case. To detect nonlinear forms of dependence, one should examine scatter plots, independence tests, mutual information, or other measures.

## 11. Conditional covariance and decomposition by a third variable

Sometimes the relationship between \(X,Y\) changes across a variable \(Z\), such as user group, device type, or load state.

Conditional covariance is defined as:

\[
\operatorname{Cov}(X,Y\mid Z)
=
E[(X-E[X\mid Z])(Y-E[Y\mid Z])\mid Z].
\]

This is a random quantity depending on the value of \(Z\).

An important formula is the **law of total covariance**:

\[
\boxed{
\operatorname{Cov}(X,Y)
=
E[\operatorname{Cov}(X,Y\mid Z)]
+
\operatorname{Cov}(E[X\mid Z],E[Y\mid Z]).
}
\]

The formula splits the overall covariance into two parts:

1. The average joint variation within each group determined by \(Z\).
2. The relationship between the group expectations of \(X\) and \(Y\).

### 11.1. Interpretation

Suppose \(Z\) is the server type:

- Within each server type, load and latency may be nearly uncorrelated.
- Yet server types with high average load may also have high average latency.

When data from all server types are pooled, the overall covariance can be positive even though the covariance within each group is close to 0.

Conversely, trends within individual groups can be masked when groups are pooled. Therefore, when analyzing data, grouping variables and confounding variables must be considered.

### 11.2. Connection to causality

If two variables are correlated, there may exist a third variable that affects both. For example, peak hours can simultaneously increase both request count and latency.

Observing that load and latency increase together is not enough to conclude that higher load is the sole cause of higher latency. To argue causality, experimental design, causal models, or additional assumptions are needed.

## 12. Covariance matrix

For a random vector:

\[
\mathbf{X}=
\begin{bmatrix}
X_1\\X_2\\\vdots\\X_n
\end{bmatrix},
\]

let the expectation vector be:

\[
\boldsymbol{\mu}=E[\mathbf{X}].
\]

The **covariance matrix** is:

\[
\boxed{
\Sigma
=
E[(\mathbf{X}-\boldsymbol{\mu})
(\mathbf{X}-\boldsymbol{\mu})^T].
}
\]

The entry in row \(i\), column \(j\) is:

\[
\Sigma_{ij}=\operatorname{Cov}(X_i,X_j).
\]

The diagonal entries are variances:

\[
\Sigma_{ii}=\operatorname{Var}(X_i).
\]

By symmetry of covariance:

\[
\Sigma_{ij}=\Sigma_{ji},
\]

so \(\Sigma\) is a symmetric matrix.

### 12.1. The covariance matrix is always positive semidefinite

For every constant vector \(\mathbf{a}\):

\[
\begin{aligned}
\mathbf{a}^T\Sigma\mathbf{a}
&=
E[\mathbf{a}^T(\mathbf{X}-\boldsymbol{\mu})
(\mathbf{X}-\boldsymbol{\mu})^T\mathbf{a}]\\
&=
E[(\mathbf{a}^T(\mathbf{X}-\boldsymbol{\mu}))^2]\\
&=
\operatorname{Var}(\mathbf{a}^T\mathbf{X})\\
&\geq0.
\end{aligned}
\]

Therefore:

\[
\boxed{\mathbf{a}^T\Sigma\mathbf{a}\geq0}
\]

for all \(\mathbf{a}\). We say \(\Sigma\) is a positive semidefinite matrix.

This property is a useful mathematical check: a matrix claimed to be a valid covariance matrix must be symmetric and positive semidefinite.

### 12.2. Correlation matrix

If every variable has positive variance, we can standardize each entry:

\[
R_{ij}
=
\frac{\operatorname{Cov}(X_i,X_j)}
{\sigma_i\sigma_j}.
\]

The matrix \(R\) is called the **correlation matrix**. All diagonal entries equal 1, and off-diagonal entries lie in \([-1,1]\).

The correlation matrix is convenient for comparing relationships across variables with different measurement units.

## 13. Sample covariance and sample correlation

In practice, we often do not know the population distribution and only have observed data:

\[
(x_1,y_1),\ldots,(x_n,y_n).
\]

Sample means:

\[
\bar{x}=\frac1n\sum_{i=1}^{n}x_i,\qquad
\bar{y}=\frac1n\sum_{i=1}^{n}y_i.
\]

**Sample covariance** commonly uses the unbiased estimator:

\[
\boxed{
s_{XY}
=
\frac1{n-1}
\sum_{i=1}^{n}(x_i-\bar{x})(y_i-\bar{y}).
}
\]

The denominator \(n-1\) appears because the population means are replaced by sample means estimated from the same data. For independent and identically distributed observation pairs with finite second moments, this is an unbiased estimator of the population covariance.

Sample standard deviations:

\[
s_X=
\sqrt{\frac1{n-1}\sum_i(x_i-\bar{x})^2},
\]

\[
s_Y=
\sqrt{\frac1{n-1}\sum_i(y_i-\bar{y})^2}.
\]

Pearson sample correlation coefficient:

\[
\boxed{
r_{XY}=\frac{s_{XY}}{s_Xs_Y}.
}
\]

If either sample variable has no variation, the sample correlation coefficient is undefined.

### 13.1. Example calculation from three data pairs

Given data:

\[
(1,2),\quad(2,4),\quad(3,3).
\]

We have:

\[
\bar{x}=\frac{1+2+3}{3}=2,
\]

\[
\bar{y}=\frac{2+4+3}{3}=3.
\]

Deviation table:

| Observation | \(x_i-\bar{x}\) | \(y_i-\bar{y}\) | Product |
|---:|---:|---:|---:|
| 1 | -1 | -1 | 1 |
| 2 | 0 | 1 | 0 |
| 3 | 1 | 0 | 0 |

The sum of deviation products is 1, so:

\[
s_{XY}=\frac{1}{3-1}=0.5.
\]

We also have:

\[
s_X=\sqrt{\frac{1+0+1}{2}}=1,
\]

\[
s_Y=\sqrt{\frac{1+1+0}{2}}=1.
\]

Therefore:

\[
r_{XY}=\frac{0.5}{1\cdot1}=0.5.
\]

The sample data exhibit a moderate positive linear association on the Pearson scale. With only three observations, the result has large uncertainty and is not enough to establish a relationship in the population.

### 13.2. Python implementation

~~~python
from math import sqrt


def sample_covariance(xs, ys):
    if len(xs) != len(ys):
        raise ValueError("xs and ys must have equal length")
    if len(xs) < 2:
        raise ValueError("at least two observations are required")

    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n

    return sum(
        (x - mean_x) * (y - mean_y)
        for x, y in zip(xs, ys)
    ) / (n - 1)


def sample_correlation(xs, ys):
    cov = sample_covariance(xs, ys)
    n = len(xs)

    mean_x = sum(xs) / n
    mean_y = sum(ys) / n

    var_x = sum((x - mean_x) ** 2 for x in xs) / (n - 1)
    var_y = sum((y - mean_y) ** 2 for y in ys) / (n - 1)

    if var_x == 0 or var_y == 0:
        raise ValueError("correlation is undefined for a constant sample")

    return cov / sqrt(var_x * var_y)


xs = [1, 2, 3]
ys = [2, 4, 3]

print(sample_covariance(xs, ys))  # 0.5
print(sample_correlation(xs, ys))  # 0.5
~~~

The code uses denominator \(n-1\) for both sample covariance and sample variance. Therefore, the correlation coefficient is standardized consistently.

## 14. When to use covariance, and when to use correlation?

| Criterion | Covariance | Pearson correlation |
|---|---|---|
| Meaning | Direction of joint linear variation | Standardized direction and strength of linear association |
| Range | Not bounded by a fixed interval | \([-1,1]\) |
| Units | Product of the units of the two variables | Unitless |
| Scale dependence | Yes | No, under linear unit changes |
| Equal to 0 | No linear covariance | No linear correlation |
| Independence | Independence implies zero covariance when moments are suitable | Independence implies zero correlation if variances are finite and positive |
| Converse | Not true in general | Not true in general |

Use covariance when you need to construct the variance of a sum, analyze joint variation in original units, or form a covariance matrix.

Use correlation when you need to compare the strength of linear association across pairs of variables with different scales.

Do not use either quantity alone to conclude independence or causality.

## 15. Common mistakes

**Confusing covariance with variance.** Variance measures variation of a single variable; covariance measures joint variation of two variables. Variance is always nonnegative, whereas covariance can be negative.

**Forgetting to subtract the product of the two expectations.** The simplified formula is \(E[XY]-E[X]E[Y]\), not just \(E[XY]\).

**Assuming positive covariance means every pair of values increases together.** Covariance only reflects the average tendency of the product of deviations, without requiring every observation to move in the same direction.

**Comparing covariance magnitudes across different units.** Its value depends on scale. To standardize, use the correlation coefficient.

**Assuming zero covariance means independence.** Nonlinear relationships can still exist, such as \(Y=X^2\) with \(X\) symmetric around 0.

**Assuming pairwise independence means mutual independence.** For three or more variables, the two concepts are different.

**Forgetting the covariance term when computing the variance of a sum.** The variance formula for \(X+Y\) includes \(2\operatorname{Cov}(X,Y)\).

**Using correlation when one variable does not vary.** If a variable has zero variance, the denominator is 0 and correlation is undefined.

**Interpreting \(\rho=0.8\) as 80% causality.** The Pearson coefficient is neither a causal proportion nor a percentage of impact.

**Concluding causality from observational data.** A third variable may affect both variables under consideration.

**Ignoring outliers and nonlinear relationships.** A few extreme observations can strongly alter Pearson correlation; a curved relationship can have correlation near 0. One should inspect scatter plots and data context.

**Confusing population covariance with sample covariance.** Population covariance uses expectations; the unbiased sample estimator commonly divides by \(n-1\), not \(n\).

## 16. Self-check exercises

**Exercise 1 — Definition.** Write the definition of the covariance of \(X,Y\) in terms of the expectation of the product of deviations and in terms of \(E[XY]\).

**Exercise 2 — Computing covariance.** Given \(E[X]=2\), \(E[Y]=3\), \(E[XY]=8\). Compute \(\operatorname{Cov}(X,Y)\).

**Exercise 3 — Sign.** If \(\operatorname{Cov}(X,Y)<0\), interpret the joint variation trend in the linear sense.

**Exercise 4 — Linear transformation.** Given \(\operatorname{Cov}(X,Y)=4\). Compute \(\operatorname{Cov}(2X+3,-Y+5)\).

**Exercise 5 — Variance of sum.** Given \(\operatorname{Var}(X)=4\), \(\operatorname{Var}(Y)=9\), \(\operatorname{Cov}(X,Y)=2\). Compute \(\operatorname{Var}(X+Y)\) and \(\operatorname{Var}(X-Y)\).

**Exercise 6 — Independence.** If \(X,Y\) are independent and have finite second moments, what is their covariance? Why?

**Exercise 7 — Dependent yet uncorrelated.** Let \(X\) uniformly take the values \(-1,0,1\), and \(Y=X^2\). Compute the covariance and explain why the two variables are still dependent.

**Exercise 8 — Correlation.** Given \(\operatorname{Cov}(X,Y)=6\), \(\sigma_X=2\), \(\sigma_Y=5\). Compute the Pearson correlation coefficient.

**Exercise 9 — Perfect correlation.** If \(Y=-3X+4\) and \(\operatorname{Var}(X)>0\), what is the correlation coefficient?

**Exercise 10 — Pairwise independence.** Explain using the XOR example why three variables can be pairwise independent yet not mutually independent.

**Exercise 11 — Sample covariance.** For the data pairs \((1,2),(2,4),(3,3)\), compute the sample covariance using denominator \(n-1\).

**Exercise 12 — Interpretation.** A system records a positive correlation between load and latency. State two reasons why this result alone is not enough to prove that high load causes high latency.

**Suggested answers:**

1. \(\operatorname{Cov}(X,Y)=E[(X-E[X])(Y-E[Y])]=E[XY]-E[X]E[Y]\).
2. \(8-(2)(3)=2\).
3. The two variables tend to vary in opposite directions around their expectations, in terms of average linear relationship.
4. \(2\cdot(-1)\cdot4=-8\).
5. \(\operatorname{Var}(X+Y)=4+9+4=17\); \(\operatorname{Var}(X-Y)=4+9-4=9\).
6. Equal to 0 because independence gives \(E[XY]=E[X]E[Y]\).
7. \(E[X]=0\), \(E[Y]=2/3\), \(E[XY]=E[X^3]=0\), so covariance equals 0. However, \(Y\) is completely determined by \(X\).
8. \(\rho=6/(2\cdot5)=0.6\).
9. \(\rho=-1\), because the linear relationship has a negative slope and is nondegenerate.
10. Let \(X,Y\) be two independent fair bits and \(Z=X\oplus Y\). Every pair is independent, yet knowing \(X,Y\) determines \(Z\), so the triple is dependent.
11. The sample means are \(\bar{x}=2,\bar{y}=3\); the sum of deviation products equals 1, so \(s_{XY}=1/(3-1)=0.5\).
12. There may be a third variable such as peak hours affecting both load and latency; or observational data do not control for configuration, resource, and routing factors.

## 17. Learning takeaways

Covariance measures how two random variables vary together around their expectations:

\[
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y].
\]

The sign of covariance indicates a same-direction or opposite-direction linear trend. Covariance is also a necessary component when computing the variance of a sum of dependent variables:

\[
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
\]

The Pearson correlation coefficient standardizes covariance:

\[
\rho_{X,Y}
=
\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y},
\]

and always lies in \([-1,1]\) when both variances are positive. Independence implies uncorrelatedness if the required moments exist, but uncorrelatedness does not imply independence. Nonlinear relationships, hidden variables, and data grouping can produce results that a single correlation coefficient cannot fully describe.

In computer science, covariance and correlation support the analysis of load, latency, errors, resources, and fluctuations of components within the same system. When interpreting them, one must clearly state the scale, distributional assumptions, dependence structure, and the boundary between correlation and causality.
