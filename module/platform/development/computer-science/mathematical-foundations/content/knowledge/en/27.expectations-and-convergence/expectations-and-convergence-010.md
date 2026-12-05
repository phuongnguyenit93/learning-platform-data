# Chebyshev's inequality and variance-based bounds

Expectation describes the average value of a random variable, while variance measures the degree of dispersion around the expectation. When only these two quantities are known without knowing the full distribution, we can still bound the probability that the random variable deviates far from its average value using **Chebyshev's inequality**. This is an important tool for proving that a sequence of random variables converges in probability and for deriving the weak law of large numbers.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Chebyshev's inequality helps quantify the reliability of sample means, analyze errors in randomized algorithms, and prove that results stabilize as the number of trials increases.

## 1. Expectation, variance, and deviation from the mean

Let \(X\) be a random variable with finite expectation:

\[
\mu=E[X].
\]

The variance of \(X\) is defined as:

\[
\boxed{\operatorname{Var}(X)=E[(X-\mu)^2].}
\]

If the variance is finite, the standard deviation is:

\[
\sigma=\sqrt{\operatorname{Var}(X)}.
\]

Expectation indicates the central location in the sense of an average; variance indicates the average squared deviation around that location. Variance is always nonnegative.

For a discrete variable:

\[
\operatorname{Var}(X)
=\sum_x (x-\mu)^2P(X=x).
\]

For a continuous variable with density \(f_X\):

\[
\operatorname{Var}(X)
=\int_{-\infty}^{\infty}(x-\mu)^2f_X(x)\,dx.
\]

When \(E[X^2]\) is finite, we also have the formula:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2.}
\]

Chebyshev uses variance to control the probability of the event that \(X\) is far from \(\mu\). Notably, we do not need to know whether \(X\) follows a normal, binomial, or any other specific distribution.

## 2. Markov's inequality

The first step in proving Chebyshev's inequality is Markov's inequality.

**Markov's inequality:** If \(Z\) is a nonnegative random variable and \(a>0\), then:

\[
\boxed{P(Z\geq a)\leq\frac{E[Z]}{a}.}
\]

### Proof

Since \(Z\geq0\), on the event \(Z\geq a\), the value of \(Z\) is at least \(a\). Therefore:

\[
Z\geq a\,\mathbf 1_{\{Z\geq a\}},
\]

where \(\mathbf 1_A\) is the indicator variable, equal to 1 if event \(A\) occurs and 0 otherwise.

Taking expectations of both sides:

\[
E[Z]\geq aE[\mathbf 1_{\{Z\geq a\}}].
\]

Since the expectation of an indicator variable equals the probability of the event:

\[
E[\mathbf 1_{\{Z\geq a\}}]=P(Z\geq a).
\]

It follows that:

\[
E[Z]\geq aP(Z\geq a),
\]

or:

\[
P(Z\geq a)\leq\frac{E[Z]}{a}.
\]

### Markov example

Suppose \(Z\) is the number of errors in a processing batch, \(Z\geq0\), and \(E[Z]=4\). Markov gives:

\[
P(Z\geq20)\leq\frac{4}{20}=0.2.
\]

We only know that the average is 4, yet we can still conclude that the probability of having at least 20 errors does not exceed 0.2. This bound may not be tight, but it requires no assumption about the distribution of \(Z\).

## 3. Chebyshev's inequality

**Chebyshev's inequality:** If \(X\) has expectation \(\mu\) and finite variance \(\sigma^2\), then for every \(a>0\):

\[
\boxed{
P(|X-\mu|\geq a)
\leq\frac{\sigma^2}{a^2}.
}
\]

This statement bounds the probability that \(X\) deviates from its expectation by at least \(a\) units.

### Proof from Markov

Consider the random variable:

\[
Z=(X-\mu)^2.
\]

We have \(Z\geq0\) and:

\[
E[Z]=E[(X-\mu)^2]=\sigma^2.
\]

For \(a>0\):

\[
\begin{aligned}
P(|X-\mu|\geq a)
&=P((X-\mu)^2\geq a^2)\\
&\leq\frac{E[(X-\mu)^2]}{a^2}\\
&=\frac{\sigma^2}{a^2}.
\end{aligned}
\]

The last inequality is Markov applied to \(Z=(X-\mu)^2\) with threshold \(a^2\). Thus Chebyshev is proved.

### Standardized form in terms of standard deviation

If \(\sigma>0\), set \(a=k\sigma\), with \(k>0\). Then:

\[
\boxed{
P(|X-\mu|\geq k\sigma)\leq\frac{1}{k^2}.
}
\]

This can be interpreted as saying that the probability of lying outside \(k\) standard deviations around the expectation does not exceed \(1/k^2\).

If \(\sigma=0\), then \(E[(X-\mu)^2]=0\), which implies \(X=\mu\) almost surely. In that case \(X\) equals its expectation with probability 1.

### Probability-within-interval form

Taking the complementary event:

\[
\boxed{
P(|X-\mu|<a)\geq1-\frac{\sigma^2}{a^2}.
}
\]

The right-hand side can be negative if \(a<\sigma\), in which case the bound provides no useful information; probabilities are always nonnegative. A way of writing this that is meaningful in all cases is:

\[
P(|X-\mu|<a)
\geq\max\left(0,1-\frac{\sigma^2}{a^2}\right).
\]

## 4. Reading and interpreting Chebyshev bounds

Suppose a random variable has standard deviation \(\sigma\). Some commonly used bounds are:

| Interval around the expectation | Upper bound on outside probability | Lower bound on inside probability |
|---|---:|---:|
| \(2\sigma\) | \(\leq 1/4=25\%\) | \(\geq 3/4=75\%\) |
| \(3\sigma\) | \(\leq 1/9\approx11.11\%\) | \(\geq 8/9\approx88.89\%\) |
| \(4\sigma\) | \(\leq 1/16=6.25\%\) | \(\geq 15/16=93.75\%\) |
| \(5\sigma\) | \(\leq 1/25=4\%\) | \(\geq 24/25=96\%\) |

For example, for every distribution with finite variance, at least 75% of the probability lies in the open interval within \(2\sigma\) of the expectation, according to Chebyshev's bound.

These numbers are **guaranteed bounds**, not exact probabilities. A specific distribution may be much more concentrated.

### Comparison with the 68–95–99.7 rule

For a normal distribution, intervals of one, two, and three standard deviations around the mean contain approximately 68%, 95%, and 99.7% of the probability, respectively. These proportions are based on the shape of the normal distribution.

Chebyshev only requires finite variance, so it applies to many more distributions, though the bound is usually looser. For instance, at the \(2\sigma\) interval, Chebyshev only guarantees at least 75%, not 95%, without a normal distribution assumption.

## 5. Examples of computing bounds from expectation and variance

### Example 1: processing time

The processing time of a request is a random variable \(T\), with:

\[
E[T]=50\text{ ms},\qquad
\operatorname{Var}(T)=16\text{ ms}^2.
\]

Find an upper bound for the probability that the time deviates from 50 ms by at least 10 ms.

We have:

\[
\begin{aligned}
P(|T-50|\geq10)
&\leq\frac{16}{10^2}\\
&=0.16.
\end{aligned}
\]

Thus this probability does not exceed 16%. Equivalently:

\[
P(40<T<60)\geq0.84.
\]

The conclusion is a guarantee from the first two moments; the true probability may be lower than 16%.

### Example 2: number of errors in a batch

The number of errors \(X\) in a batch has expectation 12 and variance 9. The standard deviation is:

\[
\sigma=\sqrt9=3.
\]

The probability that the number of errors deviates from 12 by at least 6 is bounded by:

\[
P(|X-12|\geq6)
\leq\frac{9}{36}=\frac14.
\]

Therefore:

\[
P(6<X<18)\geq0.75.
\]

If \(X\) only takes integer values, the event inside this interval is equivalent to \(X\in\{7,8,\ldots,17\}\).

### Example 3: choosing a threshold to achieve confidence

Suppose we want to guarantee:

\[
P(|X-\mu|\geq a)\leq0.05
\]

and we know \(\sigma^2=25\). We need to choose \(a\) such that:

\[
\frac{25}{a^2}\leq0.05.
\]

This implies:

\[
a^2\geq500,\qquad a\geq\sqrt{500}\approx22.36.
\]

Therefore, choosing \(a\geq22.36\) guarantees that the probability of deviating by at least \(a\) does not exceed 5%.

## 6. Why does small variance make a random variable concentrate?

From Chebyshev:

\[
P(|X-\mu|\geq\varepsilon)
\leq\frac{\operatorname{Var}(X)}{\varepsilon^2}.
\]

For a fixed deviation threshold \(\varepsilon>0\), the smaller the variance, the smaller the bound on the probability of falling outside the interval around the expectation.

Suppose we have a sequence of random variables \(X_n\), each with the same expectation \(\mu\), and:

\[
\operatorname{Var}(X_n)\longrightarrow0.
\]

For every \(\varepsilon>0\):

\[
\begin{aligned}
P(|X_n-\mu|\geq\varepsilon)
&\leq
\frac{\operatorname{Var}(X_n)}{\varepsilon^2}\\
&\longrightarrow0.
\end{aligned}
\]

This is the fundamental mechanism for deriving convergence in probability.

### Example of a sequence of random variables

Let \(X_n\) have:

\[
E[X_n]=7,\qquad
\operatorname{Var}(X_n)=\frac{4}{n}.
\]

With \(\varepsilon=0.5\):

\[
\begin{aligned}
P(|X_n-7|\geq0.5)
&\leq\frac{4/n}{0.5^2}\\
&=\frac{16}{n}.
\end{aligned}
\]

As \(n\to\infty\), the bound tends to 0. Hence \(X_n\) converges in probability to 7.

Note: the bound \(16/n\) can be greater than 1 for small \(n\); true probabilities never exceed 1. The bound only becomes useful when \(n\) is sufficiently large.

## 7. Convergence in probability

A sequence of random variables \(X_n\) **converges in probability** to a constant \(a\), denoted:

\[
X_n\xrightarrow{P}a,
\]

if for every \(\varepsilon>0\):

\[
\boxed{
\lim_{n\to\infty}P(|X_n-a|\geq\varepsilon)=0.
}
\]

Meaning: as \(n\) increases, the probability that \(X_n\) differs from \(a\) by at least any fixed error tends to 0.

### Theorem using variance to prove convergence

Suppose:

\[
E[X_n]=\mu_n,\qquad
\operatorname{Var}(X_n)=\sigma_n^2,
\]

and:

\[
\mu_n\to a,\qquad \sigma_n^2\to0.
\]

Then:

\[
\boxed{X_n\xrightarrow{P}a.}
\]

### Proof

Take an arbitrary \(\varepsilon>0\). Since \(\mu_n\to a\), there exists \(N\) such that for all \(n\geq N\):

\[
|\mu_n-a|<\frac{\varepsilon}{2}.
\]

By the triangle inequality:

\[
|X_n-a|
\leq|X_n-\mu_n|+|\mu_n-a|.
\]

Therefore, if \(|X_n-a|\geq\varepsilon\), then:

\[
|X_n-\mu_n|>\frac{\varepsilon}{2}.
\]

This implies the event inclusion:

\[
\{|X_n-a|\geq\varepsilon\}
\subseteq
\left\{|X_n-\mu_n|\geq\frac{\varepsilon}{2}\right\}.
\]

Applying Chebyshev:

\[
\begin{aligned}
P(|X_n-a|\geq\varepsilon)
&\leq
P\left(|X_n-\mu_n|\geq\frac{\varepsilon}{2}\right)\\
&\leq\frac{4\sigma_n^2}{\varepsilon^2}.
\end{aligned}
\]

Since \(\sigma_n^2\to0\), the right-hand side tends to 0. Thus:

\[
P(|X_n-a|\geq\varepsilon)\to0.
\]

This holds for every \(\varepsilon>0\), so \(X_n\xrightarrow{P}a\).

### Case of constant expectation

If \(E[X_n]=a\) for all \(n\), we only need the condition:

\[
\operatorname{Var}(X_n)\to0
\]

to deduce \(X_n\xrightarrow{P}a\). This is a common case when an unbiased estimator has variance decreasing with sample size.

## 8. Weak law of large numbers

The weak law of large numbers (WLLN) states that the sample mean of independent, identically distributed trials with finite expectation and variance converges in probability to the common expectation.

Let \(X_1,X_2,\ldots\) be independent and identically distributed, with:

\[
E[X_i]=\mu,\qquad
\operatorname{Var}(X_i)=\sigma^2<\infty.
\]

Define the sample mean:

\[
\overline X_n=\frac{X_1+\cdots+X_n}{n}.
\]

Then:

\[
\boxed{\overline X_n\xrightarrow{P}\mu.}
\]

### Proof using Chebyshev

First, use the linearity of expectation:

\[
E[\overline X_n]
=\frac1n\sum_{i=1}^{n}E[X_i]
=\mu.
\]

Since the variables are independent, the variance of the sum equals the sum of the variances:

\[
\begin{aligned}
\operatorname{Var}(\overline X_n)
&=\operatorname{Var}\left(
\frac1n\sum_{i=1}^{n}X_i\right)\\
&=\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)\\
&=\frac{n\sigma^2}{n^2}\\
&=\frac{\sigma^2}{n}.
\end{aligned}
\]

Applying Chebyshev for every \(\varepsilon>0\):

\[
\begin{aligned}
P(|\overline X_n-\mu|\geq\varepsilon)
&\leq
\frac{\operatorname{Var}(\overline X_n)}{\varepsilon^2}\\
&=\frac{\sigma^2}{n\varepsilon^2}.
\end{aligned}
\]

Since \(\sigma^2\) and \(\varepsilon\) are fixed:

\[
\frac{\sigma^2}{n\varepsilon^2}\to0.
\]

Therefore:

\[
\boxed{\overline X_n\xrightarrow{P}\mu.}
\]

### Role of the assumptions

- **Independence:** ensures the covariances between the \(X_i\) are 0, allowing the variance of the mean to decrease at rate \(1/n\).
- **Identically distributed:** ensures all variables have the same expectation \(\mu\) and variance \(\sigma^2\).
- **Finite variance:** allows using Chebyshev and the variance formula.

There are versions of the weak law of large numbers with more general assumptions. The proof here only requires the conditions of independence, identical distribution, and finite variance.

## 9. Example: empirical frequency converges to probability

Consider independent Bernoulli trials, each succeeding with probability \(p\). Set:

\[
X_i=
\begin{cases}
1,&\text{if trial }i\text{ succeeds},\\
0,&\text{if trial }i\text{ fails}.
\end{cases}
\]

Then:

\[
E[X_i]=p,\qquad
\operatorname{Var}(X_i)=p(1-p).
\]

The frequency of success after \(n\) trials is:

\[
\widehat p_n=\frac1n\sum_{i=1}^{n}X_i.
\]

By the weak law of large numbers:

\[
\boxed{\widehat p_n\xrightarrow{P}p.}
\]

We also have the error bound:

\[
\boxed{
P(|\widehat p_n-p|\geq\varepsilon)
\leq\frac{p(1-p)}{n\varepsilon^2}.
}
\]

Since \(p(1-p)\leq1/4\), without knowing \(p\) in advance we still have the bound:

\[
P(|\widehat p_n-p|\geq\varepsilon)
\leq\frac{1}{4n\varepsilon^2}.
\]

For example, if we want the probability of a deviation of at least \(0.05\) not to exceed \(0.05\), we can choose \(n\) satisfying:

\[
\frac{1}{4n(0.05)^2}\leq0.05.
\]

This gives:

\[
n\geq2000.
\]

This is a sample size sufficient to achieve the guarantee under the Chebyshev bound in the worst case of the Bernoulli model. A sharper analysis may yield a smaller sample size, but requires additional information or other inequalities.

## 10. Average of independent non-identically distributed variables

It is not strictly necessary for all variables to share the same distribution for the variance of the average to decrease to 0.

Suppose \(X_1,\ldots,X_n\) are independent, with:

\[
E[X_i]=\mu_i,\qquad
\operatorname{Var}(X_i)=\sigma_i^2<\infty.
\]

The sample mean:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i
\]

has:

\[
E[\overline X_n]=\frac1n\sum_{i=1}^{n}\mu_i
\]

and:

\[
\operatorname{Var}(\overline X_n)
=\frac1{n^2}\sum_{i=1}^{n}\sigma_i^2.
\]

If:

\[
\frac1n\sum_{i=1}^{n}\mu_i\to a
\quad\text{and}\quad
\frac1{n^2}\sum_{i=1}^{n}\sigma_i^2\to0,
\]

then the theorem in section 7 gives:

\[
\overline X_n\xrightarrow{P}a.
\]

This is a form of sufficient condition for deriving convergence from means and variances. If the variables are dependent, the covariances must also be included:

\[
\operatorname{Var}(\overline X_n)
=\frac1{n^2}
\left(
\sum_{i=1}^{n}\sigma_i^2
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Covariance terms cannot be omitted without an assumption of independence or uncorrelatedness.

## 11. Applications in computer science

### Estimating probabilities via simulation

A Monte Carlo algorithm can run \(n\) independent times and record success or failure. The success proportion is the average of Bernoulli indicator variables. The weak law of large numbers states that this proportion converges in probability to the true success probability as the number of runs increases.

Chebyshev provides the bound:

\[
P(|\widehat p_n-p|\geq\varepsilon)
\leq\frac{p(1-p)}{n\varepsilon^2}.
\]

This makes it possible to relate the number of simulations to the probability error that needs to be controlled.

### Measuring runtime

Suppose the runtimes of independent executions have expectation \(\mu\) and finite variance \(\sigma^2\). The average time of \(n\) measurements has variance \(\sigma^2/n\). Therefore, the measured average tends to concentrate around \(\mu\) as the number of measurements increases.

In practice, measurements may not be independent due to caching, CPU temperature, background load, or system state. Experiments should be designed to reduce sources of dependence before applying an independent model.

### Randomized testing

A randomized data-generating program can record the number of cases satisfying a property. The observed proportion is an estimate of the probability that the property holds under the data-generating distribution. Chebyshev gives a simple error guarantee when the samples are independent and identically distributed.

### Analysis of randomized algorithms

If the cost \(C_n\) of an algorithm has expectation \(\mu_n\) and variance decreasing with \(n\), Chebyshev can prove that the actual cost concentrates around the expectation. This complements expectation analysis by providing a probability bound for runs that deviate far.

## 12. What does Chebyshev guarantee and what does it not guarantee?

Chebyshev is a general bound based on the first two moments:

- Does not require knowing the shape of the distribution.
- Applies to random variables with finite variance.
- Controls the probability of deviating from the expectation by at least a threshold.
- Can be used to prove convergence in probability when the variance tends to 0.

However, Chebyshev does not give exact tail probabilities. The bound can be quite loose if the distribution is strongly concentrated around the expectation.

If additional distributional structure or special independence conditions are known, other inequalities such as Hoeffding, Chernoff, or Bernstein can be used to obtain tighter tail bounds under their respective conditions. Those bounds should not be applied without verifying their assumptions.

Chebyshev also does not by itself prove almost sure convergence. Convergence in probability and almost sure convergence are two distinct concepts; additional arguments are needed to strengthen the mode of convergence.

## 13. Common mistakes

- **Using variance instead of standard deviation:** if the threshold is \(a\) units, the denominator in Chebyshev is \(a^2\), not \(a\).
- **Forgetting to square the threshold:** the correct formula is \(\sigma^2/a^2\).
- **Applying Markov directly to a variable that can be negative:** Markov requires a nonnegative variable; when proving Chebyshev, we use the squared deviation.
- **Treating the bound as an exact probability:** Chebyshev only provides an upper bound on the tail probability.
- **Claiming a normal distribution:** Chebyshev does not require a normal distribution.
- **Forgetting the finite-variance condition:** if the variance is infinite or does not exist, the formula cannot be applied in this way.
- **Seeing only that variance decreases while ignoring changing expectation:** to converge to \(a\), the expectation must tend to \(a\) or another condition must control the deviation of the expectation.
- **Computing the variance of a mean as if variables were always independent:** for dependent variables, covariances must be added.
- **Confusing convergence in probability with almost sure convergence:** Chebyshev together with variance tending to 0 yields convergence in probability.
- **Using a bound greater than 1 as a probability:** probabilities never exceed 1; a Chebyshev bound greater than 1 is simply an uninformative bound.

## 14. Self-check exercises

**Exercise 1.** A random variable \(X\) has expectation 20 and variance 25. Use Chebyshev to find an upper bound for \(P(|X-20|\geq10)\).

**Exercise 2.** For \(X\) with standard deviation \(\sigma\), find an upper bound for the probability that \(X\) deviates from its expectation by at least \(4\sigma\).

**Exercise 3.** A nonnegative random variable has expectation 6. Use Markov to find an upper bound for the probability that the variable is at least 30.

**Exercise 4.** A sequence \(X_n\) has \(E[X_n]=3\) and \(\operatorname{Var}(X_n)=9/n\). Prove that \(X_n\) converges in probability to 3.

**Exercise 5.** Variables \(X_i\) are independent and identically distributed, with expectation 5 and variance 16. Compute the expectation and variance of the sample mean \(\overline X_n\).

**Exercise 6.** For Exercise 5, use Chebyshev to find an upper bound for \(P(|\overline X_n-5|\geq0.5)\) when \(n=100\).

**Exercise 7.** Flip a coin independently \(n\) times, with probability of heads \(p\). Write the Chebyshev bound for the deviation between the empirical proportion of heads and \(p\).

**Exercise 8.** Why cannot we conclude that the sample mean has variance \(\sigma^2/n\) without knowing that the measurements are independent or uncorrelated?

**Exercise 9.** If \(E[X_n]\to4\) and \(\operatorname{Var}(X_n)\to0\), state the conclusion about convergence in probability.

### Suggested answers

1. \(P(|X-20|\geq10)\leq25/100=0.25\).
2. \(P(|X-\mu|\geq4\sigma)\leq1/16=0.0625\).
3. \(P(X\geq30)\leq6/30=0.2\).
4. For every \(\varepsilon>0\), \(P(|X_n-3|\geq\varepsilon)\leq9/(n\varepsilon^2)\to0\), so \(X_n\xrightarrow{P}3\).
5. \(E[\overline X_n]=5\), \(\operatorname{Var}(\overline X_n)=16/n\).
6. The bound is \((16/100)/(0.5)^2=0.64\).
7. If \(\widehat p_n\) is the proportion of heads, then \(P(|\widehat p_n-p|\geq\varepsilon)\leq p(1-p)/(n\varepsilon^2)\leq1/(4n\varepsilon^2)\).
8. The general variance also contains covariances between measurements. Only when the variables are independent, or at least pairwise uncorrelated, are those terms equal to 0.
9. \(X_n\xrightarrow{P}4\), by the theorem using convergence of expectation and variance.

## Conclusion

Chebyshev's inequality gives an upper bound \(\sigma^2/a^2\) for the probability that a random variable deviates from its expectation by at least \(a\). It is derived directly from Markov by considering the squared deviation. When the variance tends to 0 and the expectation tends to a constant, the random variable converges in probability to that constant. Applying this result to the average of independent, identically distributed variables with finite variance yields the weak law of large numbers. In computational applications, Chebyshev provides a general error guarantee; one must check the assumptions of independence and finite variance, and distinguish probability bounds from exact probabilities.
