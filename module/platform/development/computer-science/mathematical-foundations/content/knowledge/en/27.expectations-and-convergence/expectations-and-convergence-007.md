# Moments and probability generating functions

In **Computer Science Mathematical Foundations**, many quantities in computer systems are random variables taking countable values: the number of requests arriving at a server, the number of lost packets, the number of retries, the number of errors in a run, or the number of nodes generated in an algorithm. Expectation describes the average value, but sometimes we need to know the dispersion, skewness, the probability of large values occurring, and how to combine multiple independent counting variables.

**Moments** are the expectations of powers or functions of a random variable. They summarize important features of a distribution such as location, dispersion, and shape. For a non-negative integer-valued random variable, the **probability generating function** (PGF) packs the entire probability distribution into a power series. Derivatives of the PGF at 1 give the factorial moments, from which expectation, variance, and higher-order moments follow.

This lesson presents raw moments, central moments, and factorial moments; constructs the PGF, shows how to obtain probabilities and moments from derivatives; connects the PGF to sums of independent variables; and then introduces the moment generating function (MGF), the cumulant generating function, and their use in analyzing systems and randomized algorithms.

## 1. Moments of a random variable

Let \(X\) be a random variable. For an integer \(r\geq1\), the **\(r\)-th moment about the origin** (raw moment) is defined as:

\[
\boxed{\mu'_r=E[X^r]}.
\]

The first few moments:

\[
\mu'_1=E[X],
\qquad
\mu'_2=E[X^2],
\qquad
\mu'_3=E[X^3].
\]

The first moment is the expectation. The second moment helps compute the variance, while higher-order moments contain information about the shape and tail of the distribution.

A moment is considered finite only when the corresponding expectation exists. A commonly used condition for the \(r\)-th moment to exist finitely is:

\[
E[|X|^r]<\infty.
\]

For a non-negative variable, this condition is equivalent to \(E[X^r]<\infty\). For a variable that can take negative values, using the absolute value avoids spurious cancellation between positive and negative parts in a sum or integral that does not converge absolutely.

## 2. Central moments

A **central moment** measures deviation around the expectation:

\[
\boxed{\mu_r=E[(X-E[X])^r]}.
\]

Set \(\mu=E[X]\). Then:

- The 1st central moment is always 0:
  \[
  \mu_1=E[X-\mu]=0.
  \]
- The 2nd central moment is the variance:
  \[
  \boxed{\mu_2=\operatorname{Var}(X)=E[(X-\mu)^2]}.
  \]
- The 3rd central moment reflects asymmetry.
- The 4th central moment relates to peakedness and tail heaviness.

The variance can also be computed from the first two moments about the origin:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2}.
\]

This formula applies when \(E[X^2]\) is finite. It is often more convenient than computing \(E[(X-\mu)^2]\) directly.

## 3. Skewness and kurtosis

When the variance is positive and the necessary moments exist, we can standardize central moments to describe the shape of a distribution.

**Skewness** is:

\[
\boxed{
\gamma_1=
\frac{E[(X-\mu)^3]}{\sigma^3}
}
\]

where \(\sigma=\sqrt{\operatorname{Var}(X)}\).

- \(\gamma_1>0\): the distribution tends to have a tail extending to the right.
- \(\gamma_1<0\): the distribution tends to have a tail extending to the left.
- \(\gamma_1=0\): the third central moment is 0; that alone does not prove the distribution is symmetric.

**Kurtosis** is:

\[
\boxed{
\gamma_2=
\frac{E[(X-\mu)^4]}{\sigma^4}
}.
\]

Some references use **excess kurtosis**:

\[
\gamma_2-3.
\]

For a normal distribution, the kurtosis is 3 and the excess kurtosis is 0. Kurtosis is strongly influenced by values far from the mean, so it is useful when caring about rare events or tails.

Skewness or kurtosis alone should not be interpreted as a complete description of a distribution. Two different distributions can still share the same first several moments.

## 4. Factorial moments

For a non-negative integer-valued counting variable, besides the powers \(X^r\), we often use **factorial moments**.

Define the falling factorial of order \(r\):

\[
(X)_r=X(X-1)(X-2)\cdots(X-r+1),
\]

with the convention:

\[
(X)_0=1.
\]

The \(r\)-th factorial moment is:

\[
\boxed{E[(X)_r]}.
\]

A few cases:

\[
E[(X)_1]=E[X],
\]

\[
E[(X)_2]=E[X(X-1)],
\]

\[
E[(X)_3]=E[X(X-1)(X-2)].
\]

Factorial moments are particularly suited to counting variables because they arise naturally when differentiating the probability generating function. For instance, for the number of events occurring in an interval, \(E[X(X-1)]\) relates to the number of ordered pairs of two distinct events.

Factorial moments and raw moments can be converted between each other using Stirling numbers. For low orders:

\[
E[X^2]=E[(X)_2]+E[X],
\]

\[
E[X^3]=E[(X)_3]+3E[(X)_2]+E[X].
\]

## 5. Probability generating function (PGF)

Let \(X\) be a random variable taking non-negative integer values:

\[
X\in\{0,1,2,\ldots\}.
\]

The **probability generating function** (PGF) of \(X\) is defined as:

\[
\boxed{
G_X(z)=E[z^X]
=\sum_{k=0}^{\infty}P(X=k)z^k
}.
\]

Here \(z\) is a formal variable or a complex variable. If we set \(p_k=P(X=k)\), we have:

\[
G_X(z)=p_0+p_1z+p_2z^2+\cdots.
\]

The coefficient of \(z^k\) is precisely the probability \(P(X=k)\). Thus the PGF stores the entire distribution of the counting variable, not just a few moments.

### Domain of convergence and basic properties

Since \(\sum_{k=0}^{\infty}p_k=1\), the PGF series converges absolutely when \(|z|\leq1\). The radius of convergence of the power series is at least 1.

Important properties:

\[
G_X(1)=\sum_{k=0}^{\infty}p_k=1,
\]

\[
G_X(0)=p_0=P(X=0).
\]

The value at \(z=1\) represents total probability equal to 1; the value at \(z=0\) gives the probability that the counting variable equals 0.

If the PGF is differentiable at 0, the probability coefficients can be recovered by:

\[
\boxed{
P(X=k)=\frac{G_X^{(k)}(0)}{k!}
}.
\]

Therefore, two non-negative integer-valued variables that have the same PGF on its domain have the same distribution.

## 6. Derivatives of the PGF and factorial moments

Differentiating the PGF series:

\[
G_X'(z)
=
\sum_{k=1}^{\infty}kp_kz^{k-1}.
\]

If the first moment is finite, letting \(z\) approach 1 from inside the domain of convergence:

\[
\boxed{G_X'(1)=E[X]}.
\]

Taking the second derivative:

\[
G_X''(z)
=
\sum_{k=2}^{\infty}k(k-1)p_kz^{k-2}.
\]

Therefore, if the second factorial moment is finite:

\[
\boxed{G_X''(1)=E[X(X-1)]}.
\]

In general, for \(r\geq1\):

\[
\boxed{
G_X^{(r)}(1)=E[(X)_r]
}
\]

when the corresponding factorial moment is finite. If the moment is not finite, the derivative at 1 may diverge; one must not assume every derivative at 1 exists finitely.

### Deriving the variance

From:

\[
X^2=X(X-1)+X,
\]

we have:

\[
E[X^2]=G_X''(1)+G_X'(1).
\]

Therefore:

\[
\boxed{
\operatorname{Var}(X)
=
G_X''(1)+G_X'(1)-[G_X'(1)]^2
}.
\]

The PGF allows computing the expectation and variance of a counting variable directly without tabulating probabilities for every single value again.

## 7. Raw moments from factorial moments

Raw moments can be expressed in terms of factorial moments via **Stirling numbers of the second kind** \(S(r,j)\):

\[
X^r=\sum_{j=0}^{r}S(r,j)(X)_j.
\]

Taking the expectation:

\[
\boxed{
E[X^r]
=
\sum_{j=0}^{r}S(r,j)G_X^{(j)}(1)
}.
\]

For \(r\geq1\), the \(j=0\) term is 0 because \(S(r,0)=0\).

A few formulas:

\[
E[X]=G'(1),
\]

\[
E[X^2]=G''(1)+G'(1),
\]

\[
E[X^3]=G'''(1)+3G''(1)+G'(1).
\]

The general formula helps obtain higher-order moments using derivatives of the PGF. In practice, we usually only need the first few moments to compute variance, skewness, or tail probability bounds.

## 8. PGF of a sum of independent variables

A very useful property of the PGF is its ability to represent sums of independent counting variables.

If \(X,Y\) are independent and both non-negative integer-valued, set:

\[
S=X+Y.
\]

Then:

\[
\begin{aligned}
G_S(z)
&=E[z^{X+Y}]\\
&=E[z^Xz^Y]\\
&=E[z^X]E[z^Y].
\end{aligned}
\]

Hence:

\[
\boxed{G_{X+Y}(z)=G_X(z)G_Y(z)}.
\]

In general, if \(X_1,\ldots,X_n\) are independent:

\[
\boxed{
G_{\sum_{i=1}^{n}X_i}(z)
=
\prod_{i=1}^{n}G_{X_i}(z)
}.
\]

This property helps find the distribution of a sum by multiplying functions and then extracting the coefficient of \(z^k\). It is often simpler than enumerating all possible combinations of values.

If the variables are dependent, one must not automatically multiply the marginal PGFs. In that case, the joint distribution or appropriate conditional information is required.

## 9. Example: PGF of the Bernoulli distribution

Let \(X\sim\operatorname{Bernoulli}(p)\), meaning:

\[
P(X=0)=1-p,\qquad P(X=1)=p.
\]

The PGF is:

\[
\boxed{G_X(z)=1-p+pz}.
\]

Derivatives:

\[
G_X'(z)=p,\qquad G_X''(z)=0.
\]

Hence:

\[
E[X]=G_X'(1)=p,
\]

\[
\operatorname{Var}(X)
=0+p-p^2=p(1-p).
\]

For example, if an independent request has failure probability \(p=0.02\), the failure indicator variable has expectation 0.02 and variance \(0.02\cdot0.98\).

## 10. Example: PGF of the binomial distribution

Let \(X\sim\operatorname{Binomial}(n,p)\), representing the number of successes in \(n\) independent Bernoulli trials.

The PGF of a single trial is \(1-p+pz\). Since a sum of independent indicator variables has a PGF equal to the product of their PGFs:

\[
\boxed{
G_X(z)=(1-p+pz)^n
}.
\]

Differentiating:

\[
G_X'(z)=np(1-p+pz)^{n-1}.
\]

Therefore:

\[
E[X]=G_X'(1)=np.
\]

Second derivative:

\[
G_X''(1)=n(n-1)p^2.
\]

Hence:

\[
\begin{aligned}
\operatorname{Var}(X)
&=n(n-1)p^2+np-(np)^2\\
&=np(1-p).
\end{aligned}
\]

For example, if 100 independent packets are sent and the probability that each packet is lost is \(p=0.01\), the number of lost packets follows a binomial distribution with expectation 1 and variance 0.99.

## 11. Example: PGF of the Poisson distribution

Let \(X\sim\operatorname{Poisson}(\lambda)\), with:

\[
P(X=k)=e^{-\lambda}\frac{\lambda^k}{k!},
\qquad k=0,1,2,\ldots.
\]

PGF:

\[
\begin{aligned}
G_X(z)
&=\sum_{k=0}^{\infty}
e^{-\lambda}\frac{\lambda^k}{k!}z^k\\
&=e^{-\lambda}
\sum_{k=0}^{\infty}\frac{(\lambda z)^k}{k!}\\
&=\boxed{e^{\lambda(z-1)}}.
\end{aligned}
\]

Derivatives:

\[
G_X'(z)=\lambda e^{\lambda(z-1)},
\]

\[
G_X''(z)=\lambda^2e^{\lambda(z-1)}.
\]

At \(z=1\):

\[
E[X]=\lambda,\qquad G_X''(1)=\lambda^2.
\]

Variance:

\[
\operatorname{Var}(X)
=\lambda^2+\lambda-\lambda^2
=\boxed{\lambda}.
\]

If the number of arriving requests in a time interval follows a Poisson model with average rate \(\lambda\), the PGF gives both the probability of zero requests and the moments of the number of requests.

## 12. Example: PGF of the geometric distribution

Adopt the convention that \(X\) is the number of failures before the first success, with success probability \(p\), \(q=1-p\). Then:

\[
P(X=k)=pq^k,\qquad k=0,1,2,\ldots.
\]

The PGF is a geometric series:

\[
\begin{aligned}
G_X(z)
&=\sum_{k=0}^{\infty}pq^kz^k\\
&=p\sum_{k=0}^{\infty}(qz)^k\\
&=\boxed{\frac{p}{1-qz}},
\end{aligned}
\]

for \(|qz|<1\).

Derivatives:

\[
G_X'(z)=\frac{pq}{(1-qz)^2},
\]

\[
G_X''(z)=\frac{2pq^2}{(1-qz)^3}.
\]

At \(z=1\), since \(1-q=p\):

\[
E[X]=\frac{q}{p},
\]

\[
E[X(X-1)]=\frac{2q^2}{p^2}.
\]

Hence:

\[
\boxed{\operatorname{Var}(X)=\frac{q}{p^2}}.
\]

One must state the convention of the geometric distribution clearly. Some references define the variable as the number of trials until the first success, taking values starting from 1; in that case, the PGF has an extra factor of \(z\), the expectation increases by 1, while the variance stays the same.

## 13. Moment generating function (MGF)

The PGF is suited to non-negative integer-valued variables. For a general random variable, we often use the **moment generating function** (MGF):

\[
\boxed{M_X(t)=E[e^{tX}]}.
\]

The MGF is said to exist in a neighborhood of \(t=0\) if this expectation is finite for all \(t\) sufficiently close to 0. When the MGF is finite on an open interval containing 0, we can differentiate at 0 to find the moments:

\[
\boxed{M_X^{(r)}(0)=E[X^r]}.
\]

In particular:

\[
M_X(0)=1,\qquad M_X'(0)=E[X],
\]

\[
M_X''(0)=E[X^2],
\]

and:

\[
\operatorname{Var}(X)=M_X''(0)-[M_X'(0)]^2.
\]

The condition of existence around 0 is very important. Not every random variable has a finite MGF in an open interval around 0. If the MGF does not exist, one must not use derivatives of the MGF as if the moments automatically exist.

### Relationship between MGF and PGF

If \(X\) is non-negative integer-valued and the PGF is finite at \(e^t\), then:

\[
\boxed{M_X(t)=G_X(e^t)}.
\]

Indeed:

\[
E[e^{tX}]=E[(e^t)^X].
\]

Thus the PGF is a natural tool for counting variables, while the MGF applies to both continuous variables and variables taking negative values when the convergence condition is satisfied.

## 14. MGF of the Poisson distribution

For \(X\sim\operatorname{Poisson}(\lambda)\), substituting \(z=e^t\) into the PGF:

\[
\begin{aligned}
M_X(t)
&=G_X(e^t)\\
&=e^{\lambda(e^t-1)}.
\end{aligned}
\]

Therefore:

\[
\boxed{M_X(t)=e^{\lambda(e^t-1)}}.
\]

Differentiating:

\[
M_X'(t)=\lambda e^t e^{\lambda(e^t-1)}.
\]

At \(t=0\):

\[
E[X]=M_X'(0)=\lambda.
\]

The second derivative at 0 gives:

\[
E[X^2]=\lambda^2+\lambda.
\]

Therefore:

\[
\operatorname{Var}(X)=E[X^2]-E[X]^2=\lambda.
\]

This example shows that the PGF and MGF lead to the same result; the MGF also extends the approach to non-counting variables.

## 15. Cumulant generating function

A related function is the **cumulant generating function** (CGF):

\[
\boxed{K_X(t)=\ln M_X(t)}
\]

when the MGF exists and is positive in a neighborhood of 0.

Derivatives at 0 produce the cumulants:

\[
K_X'(0)=E[X],
\]

\[
K_X''(0)=\operatorname{Var}(X).
\]

Higher-order cumulants describe additional shape features of the distribution. Cumulants have the advantage of being additive when adding independent variables.

If \(X,Y\) are independent:

\[
M_{X+Y}(t)=M_X(t)M_Y(t).
\]

Taking the logarithm:

\[
\boxed{K_{X+Y}(t)=K_X(t)+K_Y(t)}.
\]

Therefore, when analyzing the sum of many independent components, the CGF often helps express cumulative quantities more compactly.

## 16. How do PGF, MGF, and CDF differ?

| Function | Definition | Main purpose |
|---|---|---|
| PGF | \(G_X(z)=E[z^X]\) | Non-negative integer variables; coefficients give probabilities of individual values |
| MGF | \(M_X(t)=E[e^{tX}]\) | Generates moments about the origin when existing near 0 |
| CGF | \(K_X(t)=\ln M_X(t)\) | Generates cumulants; additive for independent variables |
| CDF | \(F_X(x)=P(X\leq x)\) | Describes the distribution in general, always defined for real random variables |

The PGF and MGF are related via \(M_X(t)=G_X(e^t)\) when \(X\) is non-negative integer-valued and the expressions are finite. The CDF does not require assuming moments exist; thus it still describes heavy-tailed distributions whose MGF is not finite around 0.

Note: if the MGF exists in an open interval around 0, it uniquely determines the distribution. Knowing only finitely many moments is usually not enough to uniquely determine the distribution.

## 17. Using moments to bound tail probabilities

Moments do not just describe the shape of a distribution; they also produce probability bounds.

For \(X\geq0\) and \(a>0\), Markov's inequality:

\[
\boxed{P(X\geq a)\leq\frac{E[X]}{a}}
\]

uses the first moment to bound the probability that a counting variable exceeds a threshold.

If \(X\) has expectation \(\mu\) and finite variance, Chebyshev's inequality:

\[
\boxed{
P(|X-\mu|\geq a)
\leq
\frac{\operatorname{Var}(X)}{a^2}
}.
\]

Chebyshev uses the second central moment to control the probability of deviating far from the mean. Higher-order moments can produce tighter bounds in some situations, but one must check whether they exist finitely.

For example, if the number of requests in an interval has expectation 100 and variance 100, Chebyshev gives:

\[
P(|X-100|\geq20)\leq\frac{100}{20^2}=\frac14.
\]

This is a guaranteed bound from two moments; the true probability may be considerably smaller.

## 18. Applications in computer science

### Number of requests arriving at a system

The PGF of the number of requests gives the probability of zero requests \(G(0)\), the expected number of requests \(G'(1)\), and the variance via the second derivative. For independent request sources, the PGF of the total equals the product of the component PGFs.

### Number of retries

If each retry is independent with a fixed success probability, the counting variable of the number of failures can be modeled by a geometric distribution. The PGF helps compute the probability of having to retry exactly \(k\) times and the expected number of failures.

### Number of errors across multiple tasks

If each task has an independent Bernoulli error indicator, the total number of errors follows a binomial distribution. If the error probability is small and the number of tasks is large under appropriate approximation conditions, the Poisson distribution can serve as an approximate model.

### Analysis of randomized algorithms

The number of comparisons, recursive calls, or generated nodes are counting variables. Their moments indicate average cost and variability; the PGF can describe the entire distribution of step counts when a suitable recursive structure exists.

### Queueing networks and branching processes

The PGF is used to describe the number of arriving customers, departing customers, or children of a node in a branching process. In branching models, the PGF helps study the probability that the process eventually becomes extinct and the expected number of generations.

## 19. Workflow for choosing and using generating functions

1. **Identify the value domain:** if the variable takes non-negative integer values, the PGF is usually the natural choice.
2. **Check the moments needed:** determine whether the expectation, variance, or higher-order moments are finite.
3. **Construct the function:** use the probability sum \(G(z)=\sum_k p_kz^k\), or \(M(t)=E[e^{tX}]\) when the MGF exists.
4. **Check normalization:** the PGF must satisfy \(G(1)=1\); the MGF must satisfy \(M(0)=1\).
5. **Differentiate at the right point:** evaluate the PGF at \(z=1\) for factorial moments; evaluate the MGF at \(t=0\) for raw moments.
6. **Convert moments:** use the variance formula or Stirling numbers to convert factorial moments to raw moments.
7. **Combine independent variables:** multiply PGFs or MGFs; for CGFs, add them.
8. **Interpret results:** connect expectations, variances, and probability bounds to actual system quantities.

## 20. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Equating the second moment with variance | \(E[X^2]\) is the raw moment; variance is \(E[X^2]-(E[X])^2\). |
| Forgetting the moment existence condition | The derivative at the point of interest may be infinite or not exist. |
| Using the PGF for variables taking negative values without checking | The standard PGF is for non-negative integer variables; the MGF is more generally suitable if it converges. |
| Differentiating the PGF at 0 to find the expectation | Derivatives at 0 give probability coefficients; derivatives at 1 give factorial moments. |
| Confusing \(G''(1)\) with \(E[X^2]\) | \(G''(1)=E[X(X-1)]\), so \(E[X^2]=G''(1)+G'(1)\). |
| Forgetting to square the expectation when computing variance | \(\operatorname{Var}(X)=G''(1)+G'(1)-[G'(1)]^2\). |
| Multiplying PGFs of two dependent variables | The product property applies only when the variables are independent. |
| Assuming the MGF always exists | Some distributions do not have a finite MGF in a neighborhood of 0. |
| Thinking finitely many moments uniquely determine the distribution | In general that is not enough; an MGF existing around 0 guarantees uniqueness. |
| Confusing the two conventions of the geometric distribution | One must state clearly whether the variable counts failures or trials until success. |
| Treating Markov or Chebyshev bounds as exact probabilities | These are guaranteed upper bounds, not true probability values. |

## 21. Self-check

**Question 1.** How is the \(r\)-th raw moment of \(X\) defined?

**Hint:** \(E[X^r]\), if this expectation exists.

**Question 2.** Which quantity is the second central moment?

**Hint:** The variance \(\operatorname{Var}(X)\).

**Question 3.** What is the PGF of a non-negative integer-valued variable \(X\)?

**Hint:** \(G_X(z)=E[z^X]=\sum_{k\geq0}P(X=k)z^k\).

**Question 4.** What are the meanings of \(G_X(0)\) and \(G_X(1)\)?

**Hint:** \(G_X(0)=P(X=0)\), while \(G_X(1)=1\).

**Question 5.** What does the first derivative of the PGF at 1 give?

**Hint:** \(G_X'(1)=E[X]\), if the expectation is finite.

**Question 6.** Why is \(G_X''(1)\) not directly equal to the second raw moment?

**Hint:** It equals \(E[X(X-1)]\); one must add \(E[X]\) to obtain \(E[X^2]\).

**Question 7.** How is the PGF of the sum of two independent variables related to the PGFs of the individual variables?

**Hint:** It equals the product of the two PGFs.

**Question 8.** At which point does the MGF generate moments, and what condition is required?

**Hint:** Differentiate at \(t=0\); the MGF must be finite in a neighborhood of 0 to use the standard result.

**Question 9.** Does independence imply zero covariance?

**Hint:** Yes, if the relevant second moments are finite; the converse is not true in general.

## 22. Connection to upcoming topics

Moments summarize the characteristics of a distribution: the first moment gives the expectation, the second central moment gives the variance, and higher-order moments describe further shape features. For non-negative integer-valued counting variables, the PGF encodes the entire distribution and turns factorial moment calculations into differentiation. The MGF extends the moment-generating idea to general variables when it converges around 0.

In computer science, these tools support the analysis of request counts, error counts, retry counts, algorithm step counts, and counting processes. When using them, check the value domain and convergence conditions first, distinguish raw moments from central moments, and multiply generating functions only when the independence assumption holds.