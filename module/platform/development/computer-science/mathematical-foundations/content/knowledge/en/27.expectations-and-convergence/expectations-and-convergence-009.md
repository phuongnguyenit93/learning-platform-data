# Markov's inequality and expectation-based bounds

Expectation describes the average value of a random variable, but sometimes we need to know the probability that the variable exceeds a large threshold. For example: the probability that processing time exceeds 1 second, the probability that the number of errors in a batch of requests reaches at least 10, or the probability that queue length exceeds an operational limit.

**Markov's inequality** allows converting the expectation of a non-negative random variable into an upper bound on the probability that it reaches or exceeds a positive threshold. This tool does not require knowing the entire distribution and does not require independent trials. From Markov, we can derive higher-moment bounds, Chebyshev's inequality, and convergence in probability results.

## 1. The problem of needing a probability bound

### 1.1. Expectation does not describe the entire distribution

For a random variable \(X\) with finite expectation, \(E[X]\) is a probability-weighted average. Two random variables can have the same expectation yet very different distributions.

For example:

- System A always takes 100 ms to process.
- System B takes 0 ms with probability 0,9 and 1.000 ms with probability 0,1.

Both have an expectation of 100 ms, yet the likelihood of encountering a very slow processing event differs markedly.

Therefore, knowing only the expectation is not enough to determine the exact probability of exceeding a threshold. Nevertheless, we can still find a safe upper bound.

### 1.2. Tail-distribution questions

For a threshold \(a>0\), we often want to bound:

\[
P(X\geq a).
\]

This is the probability of the distribution's tail lying at a or above. If X represents time, cost, or error count, this probability measures threshold-exceedance risk.

### 1.3. Assumption on the value domain

Basic Markov's inequality requires:

\[
X\geq0\quad\text{almost surely}.
\]

This means the probability that X takes a negative value is 0. We also need \(E[X]\) to be finite and the threshold \(a\) to be positive.

Quantities such as time, error counts, workload, number of queued requests, and non-negative costs usually fit directly.

If the variable can be negative, Markov must not be applied directly to X. We can use \(|X|\), \(X^+=\max(X,0)\), or an appropriate non-negative function depending on the question.

## 2. Statement of Markov's inequality

### 2.1. Formula

Let \(X\) be a random variable satisfying:

\[
X\geq0,\qquad E[X]<\infty.
\]

For every \(a>0\):

\[
\boxed{
P(X\geq a)\leq\frac{E[X]}{a}.
}
\]

Since a probability cannot be greater than 1, one can write a more useful bound:

\[
\boxed{
P(X\geq a)\leq
\min\left(1,\frac{E[X]}{a}\right).
}
\]

### 2.2. Interpretation

If the expectation is small compared to the threshold a, the variable can hardly take values greater than or equal to a frequently. Specifically, when \(E[X]=10\) and \(a=100\):

\[
P(X\geq100)\leq0.1.
\]

We only conclude the probability does not exceed 10%; we cannot conclude the probability is exactly 10% or 0.

### 2.3. Form with strict inequality

We also have:

\[
P(X>a)\leq\frac{E[X]}{a}
\]

under the same assumptions. The difference between \(X\geq a\) and \(X>a\) can matter when X has probability mass concentrated right at the threshold a. The standard formula is usually stated with \(X\geq a\).

## 3. Proof of Markov's inequality

### 3.1. Outcome-by-outcome comparison

Consider the indicator variable of the event \(X\geq a\):

\[
I_{\{X\geq a\}}=
\begin{cases}
1,&X\geq a,\\
0,&X<a.
\end{cases}
\]

Since \(X\) is non-negative:

- If \(X\geq a\), we have \(X\geq a\cdot1\).
- If \(X<a\), the right-hand side is \(a\cdot0=0\), while \(X\geq0\).

Therefore, for every outcome:

\[
\boxed{X\geq aI_{\{X\geq a\}}.}
\]

### 3.2. Taking expectations

Monotonicity of expectation gives:

\[
E[X]\geq aE[I_{\{X\geq a\}}].
\]

The expectation of an indicator variable equals the probability of the event:

\[
E[I_{\{X\geq a\}}]=P(X\geq a).
\]

Hence:

\[
E[X]\geq aP(X\geq a).
\]

Dividing both sides by \(a>0\):

\[
\boxed{P(X\geq a)\leq\frac{E[X]}{a}.}
\]

### 3.3. Core idea

On the event that X reaches the threshold a, X contributes at least a to its value. If this event occurred too frequently, the average of X would have to be sufficiently large. Markov reverses that reasoning to limit how frequently the event can occur.

## 4. Tightness of Markov's bound

### 4.1. Case where equality holds

Suppose \(0\leq\mu\leq a\). Consider the random variable:

\[
X=
\begin{cases}
a,&\text{with probability }\mu/a,\\
0,&\text{with probability }1-\mu/a.
\end{cases}
\]

Then:

\[
E[X]=a\cdot\frac{\mu}{a}=\mu
\]

and:

\[
P(X\geq a)=\frac{\mu}{a}
=\frac{E[X]}{a}.
\]

Therefore, given only that X is non-negative and has expectation \(\mu\), Markov's bound is sharp: it cannot be replaced by a smaller bound that always holds for every distribution.

### 4.2. When the bound exceeds 1

If \(E[X]\geq a\), the expression \(E[X]/a\) is at least 1 and provides no better information than the maximum probability of 1. In that case the actual bound is:

\[
P(X\geq a)\leq1.
\]

Markov is most useful when the threshold is larger than the expectation.

### 4.3. A bound is not an exact prediction

If Markov gives:

\[
P(X\geq a)\leq0.2,
\]

then the true probability could be 0, 0.01, 0.1, or 0.2. Computing the exact value requires more information about the distribution, or at least additional moments and structural assumptions.

## 5. Choosing a threshold from a desired risk level

### 5.1. Inverting the formula

Suppose we want the probability of exceeding the threshold to be at most \(\varepsilon\), with \(0<\varepsilon<1\). From:

\[
P(X\geq a)\leq\frac{E[X]}{a},
\]

we choose:

\[
\boxed{
a=\frac{E[X]}{\varepsilon}.
}
\]

Then:

\[
P\left(X\geq\frac{E[X]}{\varepsilon}\right)
\leq\varepsilon.
\]

This is a way to turn a probability target into a quantitative threshold.

### 5.2. Example

A task has a non-negative processing time with expectation 40 ms. To guarantee a bound of at most 5% on exceeding the threshold, choose:

\[
a=\frac{40}{0.05}=800\text{ ms}.
\]

Markov gives:

\[
P(X\geq800\text{ ms})\leq0.05.
\]

Conclusion: the probability that processing time reaches at least 800 ms is at most 5% under the given model and expectation.

### 5.3. Case of zero expectation

If \(X\geq0\) and \(E[X]=0\), then:

\[
X=0\quad\text{almost surely}.
\]

Because a non-negative variable with expectation 0 cannot take positive values with positive probability. Then for every \(a>0\):

\[
P(X\geq a)=0.
\]

## 6. Application to the number of events

### 6.1. Sum of indicator variables

Let \(A_1,\ldots,A_n\) be events and:

\[
N=\sum_{i=1}^{n}I_{A_i}
\]

be the number of events that occur. N is always non-negative and:

\[
E[N]=\sum_{i=1}^{n}P(A_i).
\]

Applying Markov, for an integer \(k\geq1\):

\[
\boxed{
P(N\geq k)
\leq\frac{\sum_{i=1}^{n}P(A_i)}{k}.
}
\]

### 6.2. No independence of events required

Computing the expectation of a sum of indicator variables does not require independence. Therefore the upper bound remains valid even when the events may be dependent.

This is a major advantage when errors, incidents, or rare events are related to each other but we only know the individual probability of each event.

### 6.3. Connection to the union bound

The event that at least one \(A_i\) occurs is equivalent to \(N\geq1\). Therefore:

\[
\begin{aligned}
P\left(\bigcup_{i=1}^{n}A_i\right)
&=P(N\geq1)\\
&\leq E[N]\\
&=\sum_{i=1}^{n}P(A_i).
\end{aligned}
\]

We obtain the union bound. Thus, the union bound is the special case of Markov applied to the number of occurring events at threshold 1.

### 6.4. Example: number of errors in a batch of requests

A batch has 200 requests. The probability that the i-th request fails is \(p_i\). Suppose:

\[
\sum_{i=1}^{200}p_i=2.5.
\]

Let N be the number of failed requests. Then:

\[
E[N]=2.5.
\]

Probability of having at least 10 errors:

\[
\boxed{
P(N\geq10)\leq\frac{2.5}{10}=0.25.
}
\]

This conclusion does not require assuming that failures across the 200 requests are independent.

## 7. Examples in computer systems

### 7.1. Processing time

Let T be the processing time of a request, in milliseconds. Suppose:

\[
T\geq0,\qquad E[T]=75.
\]

With a threshold of 500 ms:

\[
P(T\geq500)\leq\frac{75}{500}=0.15.
\]

Markov gives a 15% bound on the probability that processing time is at least 500 ms.

### 7.2. Queue length

Let Q be the number of requests in the queue at a point in time. If:

\[
E[Q]=6,
\]

then:

\[
P(Q\geq30)\leq\frac6{30}=0.2.
\]

Since Q is a non-negative integer, the event \(Q\geq30\) means the queue has at least 30 requests.

### 7.3. Number of test violations

In a test run, let N be the number of violated constraints. If the expected number of violations is 0,4:

\[
P(N\geq5)\leq\frac{0.4}{5}=0.08.
\]

This bound can be used to set an initial risk limit. For a tighter bound, more information about the distribution or the dependence structure among violations is needed.

### 7.4. Resource cost

Let M be the amount of auxiliary memory used by a task, with \(E[M]=120\) MB. Then:

\[
P(M\geq600\text{ MB})\leq0.2.
\]

The result is meaningful only if M is truly non-negative and the expectation is computed over the exact workload distribution of interest.

## 8. Generalized Markov via a non-negative function

### 8.1. Transformation idea

Markov does not apply only to X. If \(g(X)\geq0\), we can apply it to the variable \(g(X)\):

\[
P(g(X)\geq b)\leq\frac{E[g(X)]}{b},
\qquad b>0.
\]

This technique is useful when an event about X implies a large non-negative quantity.

### 8.2. Moment of order r

For \(X\geq0\), \(a>0\), \(r>0\), and \(E[X^r]<\infty\), on the event \(X\geq a\) we have:

\[
X^r\geq a^r.
\]

Applying Markov to \(X^r\):

\[
\boxed{
P(X\geq a)\leq\frac{E[X^r]}{a^r}.
}
\]

This is the \(r\)-th moment bound.

### 8.3. Variables that can be negative

For a random variable Y that can take negative values:

\[
|Y|\geq0.
\]

Therefore:

\[
\boxed{
P(|Y|\geq a)\leq\frac{E[|Y|]}{a}.
}
\]

In general:

\[
P(|Y|\geq a)\leq\frac{E[|Y|^r]}{a^r}.
\]

Do not apply Markov directly to Y if Y can be negative, because negative values can pull down the expectation even when the positive tail is very large.

### 8.4. Choosing a suitable function

The goal is to find a non-negative function that takes a large value when the event to be bounded occurs. Some choices:

- \(g(X)=X\) to bound the tail of a non-negative variable.
- \(g(X)=X^2\) to bound absolute deviations.
- \(g(X)=e^{tX}\) with \(t>0\) to produce exponential bounds.

The better the function reflects the event being bounded, the more useful the bound can be, provided the expectation of that function can also be computed or estimated.

## 9. Deriving Chebyshev's inequality

### 9.1. Deviation from the expectation

Let X have expectation:

\[
\mu=E[X]
\]

and finite variance:

\[
\sigma^2=\operatorname{Var}(X).
\]

We want to bound the probability that X deviates from the mean by at least an amount \(\varepsilon>0\):

\[
P(|X-\mu|\geq\varepsilon).
\]

### 9.2. Applying Markov to squared deviation

The variable:

\[
Z=(X-\mu)^2
\]

is non-negative and:

\[
E[Z]=\operatorname{Var}(X)=\sigma^2.
\]

The event:

\[
|X-\mu|\geq\varepsilon
\]

is equivalent to:

\[
Z\geq\varepsilon^2.
\]

Applying Markov:

\[
\begin{aligned}
P(|X-\mu|\geq\varepsilon)
&=P((X-\mu)^2\geq\varepsilon^2)\\
&\leq\frac{E[(X-\mu)^2]}{\varepsilon^2}\\
&=\frac{\sigma^2}{\varepsilon^2}.
\end{aligned}
\]

Therefore:

\[
\boxed{
P(|X-\mu|\geq\varepsilon)
\leq\frac{\operatorname{Var}(X)}{\varepsilon^2}.
}
\]

This is Chebyshev's inequality.

### 9.3. Interpretation

Chebyshev uses the variance to bound the probability of deviating far from the mean. The smaller the variance is relative to the squared threshold, the better the bound.

For example, if the standard deviation is 3 and we want to bound the probability of deviating by at least 10 units:

\[
P(|X-\mu|\geq10)
\leq\frac{3^2}{10^2}=0.09.
\]

Thus the probability of deviating by at least 10 is at most 9%.

### 9.4. Bound on staying near the mean

Taking the complementary event:

\[
\boxed{
P(|X-\mu|<\varepsilon)
\geq1-\frac{\sigma^2}{\varepsilon^2}.
}
\]

If the right-hand side is negative, we only obtain the trivial bound 0. We can write:

\[
P(|X-\mu|<\varepsilon)
\geq\max\left(0,1-\frac{\sigma^2}{\varepsilon^2}\right).
\]

## 10. One-sided Cantelli bound

### 10.1. When only the upper tail matters

Chebyshev bounds both sides:

\[
P(|X-\mu|\geq a).
\]

If we only care about X exceeding the mean by at least a, we can use Cantelli's inequality:

\[
\boxed{
P(X-\mu\geq a)
\leq\frac{\sigma^2}{\sigma^2+a^2},
\qquad a>0.
}
\]

This is a one-sided bound, usually better than the corresponding Chebyshev bound \(\sigma^2/a^2\).

### 10.2. Derivation from Markov

Set \(Y=X-\mu\), so \(E[Y]=0\) and \(E[Y^2]=\sigma^2\). For any \(c\geq0\), if \(Y\geq a\) then:

\[
(Y+c)^2\geq(a+c)^2.
\]

Therefore:

\[
P(Y\geq a)
\leq\frac{E[(Y+c)^2]}{(a+c)^2}.
\]

Expanding the expectation:

\[
E[(Y+c)^2]
=E[Y^2]+2cE[Y]+c^2
=\sigma^2+c^2.
\]

Hence:

\[
P(Y\geq a)
\leq\frac{\sigma^2+c^2}{(a+c)^2}.
\]

Choosing \(c=\sigma^2/a\), we obtain:

\[
P(Y\geq a)
\leq\frac{\sigma^2}{\sigma^2+a^2}.
\]

Substituting \(Y=X-\mu\) gives Cantelli's formula.

### 10.3. When to use which bound?

- Only expectation is known and X is non-negative: use Markov.
- Expectation and variance are known, need a two-sided deviation bound: use Chebyshev.
- Variance is known, only the upper or lower tail matters: consider Cantelli.
- Exponential moments or independence structure are available: exponential bounds such as Chernoff can be used for tighter results.

## 11. Exponential Chernoff bound from Markov

### 11.1. Exponential transformation

For \(t>0\), the exponential function is increasing, so:

\[
X\geq a
\Longleftrightarrow
e^{tX}\geq e^{ta}.
\]

Applying Markov to the non-negative variable \(e^{tX}\):

\[
\boxed{
P(X\geq a)
\leq e^{-ta}E[e^{tX}].
}
\]

This formula holds when the exponential expectation is finite.

### 11.2. Parameter optimization

Each \(t>0\) gives a bound. We can choose t to make:

\[
e^{-ta}E[e^{tX}]
\]

as small as possible. Optimization usually uses the moment generating function:

\[
M_X(t)=E[e^{tX}].
\]

If the distribution structure or independent component variables are known, we can compute or bound \(M_X(t)\) and then optimize.

### 11.3. Comparison with basic Markov

Basic Markov uses only \(E[X]\). The Chernoff bound uses the expectation of an exponential function, which carries stronger information about the tail of the distribution. In return, additional assumptions or calculations are required.

One cannot automatically claim that the Chernoff bound always yields a better result if t cannot be chosen effectively and no useful bound on the moment generating function is available.

## 12. Markov and convergence in probability

### 12.1. Definition of convergence in probability

A sequence of random variables \(X_n\) converges in probability to X if for every \(\varepsilon>0\):

\[
\boxed{
P(|X_n-X|\geq\varepsilon)\longrightarrow0
\quad\text{as }n\to\infty.
}
\]

Meaning: the probability of deviating by at least a fixed amount \(\varepsilon\) approaches 0.

### 12.2. Expected absolute error approaching 0

Suppose:

\[
E[|X_n-X|]\longrightarrow0.
\]

Since \(|X_n-X|\) is non-negative, applying Markov:

\[
\begin{aligned}
P(|X_n-X|\geq\varepsilon)
&\leq\frac{E[|X_n-X|]}{\varepsilon}\\
&\longrightarrow0.
\end{aligned}
\]

Thus:

\[
\boxed{
E[|X_n-X|]\to0
\quad\Longrightarrow\quad
X_n\to X\text{ in probability}.
}
\]

### 12.3. Expected squared error approaching 0

If:

\[
E[(X_n-X)^2]\longrightarrow0,
\]

applying Markov to \((X_n-X)^2\):

\[
\begin{aligned}
P(|X_n-X|\geq\varepsilon)
&=P((X_n-X)^2\geq\varepsilon^2)\\
&\leq\frac{E[(X_n-X)^2]}{\varepsilon^2}\\
&\longrightarrow0.
\end{aligned}
\]

Therefore mean-square convergence implies convergence in probability.

### 12.4. The converse does not automatically hold

Convergence in probability does not automatically imply that the expected absolute error approaches 0 without additional conditions controlling the tail. A very small amount of probability can be attached to a very large error value and still keep the expectation from being small.

To deduce convergence in expectation from convergence in probability, extra conditions such as uniform integrability or a suitable bounding assumption are usually needed.

## 13. Examples of convergence of a sequence of random variables

### 13.1. Non-negative error sequence

Suppose \(X_n\geq0\) and:

\[
E[X_n]=\frac{3}{n}.
\]

For every \(\varepsilon>0\), Markov gives:

\[
P(X_n\geq\varepsilon)
\leq\frac{3}{n\varepsilon}.
\]

As \(n\to\infty\):

\[
\frac{3}{n\varepsilon}\to0.
\]

Therefore \(X_n\to0\) in probability.

### 13.2. Estimation error of an algorithm

Suppose an algorithm produces an estimator \(\widehat{\theta}_n\) for parameter \(\theta\), and we prove:

\[
E[|\widehat{\theta}_n-\theta|]\leq\frac{C}{n}
\]

for a constant \(C>0\). Then:

\[
P(|\widehat{\theta}_n-\theta|\geq\varepsilon)
\leq\frac{C}{n\varepsilon}\to0.
\]

The estimator converges in probability to \(\theta\). The result does not tell us the rate of almost sure convergence, but it suffices to prove that the probability of error exceeding a fixed threshold approaches 0.

### 13.3. Why knowing only the expectation may not be enough

If \(X_n\) can be negative, the condition:

\[
E[X_n]\to0
\]

does not guarantee \(X_n\to0\) in probability. For example, X always equals 1 or -1 with equal probability, so the expectation is 0 while its magnitude is always 1.

We need a non-negative quantity such as \(E[|X_n|]\), \(E[X_n^2]\), or the assumption \(X_n\geq0\) when using Markov directly.

## 14. Comparison of common bounds

| Bound | Required information | Typical result |
|---|---|---|
| Markov | \(X\geq0\), finite expectation | \(P(X\geq a)\leq E[X]/a\) |
| Moment Markov | \(X\geq0\), finite \(r\)-th moment | \(P(X\geq a)\leq E[X^r]/a^r\) |
| Chebyshev | Finite expectation and variance | \(P(|X-\mu|\geq a)\leq\sigma^2/a^2\) |
| Cantelli | Finite expectation and variance | \(P(X-\mu\geq a)\leq\sigma^2/(\sigma^2+a^2)\) |
| Chernoff | Finite exponential moment for some \(t>0\) | \(P(X\geq a)\leq e^{-ta}E[e^{tX}]\) |

The bounds use different amounts of information. One should not compare them solely by the form of the formula; one must check the assumptions and see which bound can actually be computed from the available data.

## 15. Workflow for applying Markov

When needing to bound the probability of a large quantity:

1. **Define the random variable:** which quantity is being measured?
2. **Check non-negativity:** is the variable always non-negative? If not, choose \(|X|\), squared deviation, or a suitable transformation.
3. **Find the expectation:** determine \(E[X]\) from the model, data, or a previously proved bound.
4. **Choose the threshold:** specify the event to be bounded as \(X\geq a\) with \(a>0\).
5. **Apply the formula:** compute \(E[X]/a\), then take the minimum of this bound and 1.
6. **Check units:** the expectation and threshold must have the same units.
7. **Interpret:** state that this is an upper bound, not an exact probability.
8. **Look for additional information:** if the bound is too loose, consider variance, higher moments, independence, or the moment generating function.

If the goal is to prove convergence, apply Markov to the absolute error or squared error and show that the corresponding expectation approaches 0.

## 16. Common mistakes

- **Applying Markov to a variable that can be negative:** expectations can cancel between negative and positive parts.
- **Using a non-positive threshold:** the standard formula requires \(a>0\).
- **Forgetting the expectation must be finite:** if \(E[X]=\infty\), the bound provides no finite information.
- **Treating the bound as an exact probability:** Markov only guarantees the probability does not exceed the bound value.
- **Not capping the bound at 1:** probabilities are never greater than 1.
- **Confusing the expectation with the maximum value:** \(E[X]\) is not an upper bound on X.
- **Assuming independence when not needed:** Markov does not require independence.
- **Using Chebyshev without finite variance:** \(E[(X-\mu)^2]<\infty\) is required.
- **Confusing convergence in probability with almost sure convergence:** Markov directly gives convergence in probability; stronger conclusions require additional arguments.
- **Deducing convergence from signed expectation:** \(E[X_n]\to0\) is not sufficient if X_n can be negative.
- **Forgetting units:** one cannot divide an expectation in milliseconds by a threshold in seconds without converting units.
- **Ignoring looseness of the bound:** if \(E[X]/a\) is close to 1, Markov may not yield a practical conclusion.

## 17. Self-check

1. What assumptions does Markov's inequality require?
2. State Markov's formula with threshold a.
3. Why is \(X\geq aI_{\{X\geq a\}}\)?
4. When does Markov's bound achieve equality?
5. If \(E[X]=4\), bound \(P(X\geq20)\).
6. Why does Markov apply to error counts without needing to assume errors are independent?
7. What is the relationship between Markov and the union bound?
8. Write the \(r\)-th moment Markov bound.
9. Derive Chebyshev's inequality from Markov.
10. State Cantelli's bound for the upper tail.
11. What does the condition \(E[|X_n-X|]\to0\) allow us to conclude?
12. Why is \(E[X_n]\to0\) not enough to conclude convergence in probability if X_n can be negative?

**Answer hints:**

1. \(X\geq0\) almost surely, \(E[X]\) finite, and threshold \(a>0\).
2. \(P(X\geq a)\leq E[X]/a\).
3. When X reaches the threshold, the indicator is 1 and X is at least a; when it does not, the right-hand side is 0 and X is non-negative.
4. For example, X takes only 0 and a, with probability of taking a equal to \(E[X]/a\), when \(E[X]\leq a\).
5. \(P(X\geq20)\leq4/20=0.2\).
6. The expectation of a sum of indicators equals the sum of individual probabilities without requiring independence; then Markov is applied to the sum.
7. The union bound is Markov applied to the number of occurring events at threshold 1.
8. \(P(X\geq a)\leq E[X^r]/a^r\), with \(X\geq0,r>0\).
9. Apply Markov to \((X-E[X])^2\) at threshold \(\varepsilon^2\).
10. \(P(X-\mu\geq a)\leq\sigma^2/(\sigma^2+a^2)\).
11. \(X_n\) converges in probability to X.
12. Positive and negative values can cancel in the expectation even if the variable's magnitude does not decrease.

## 18. Connection to upcoming topics

Markov's inequality converts the expectation of a non-negative quantity into an upper bound on the probability of exceeding a threshold. The proof relies on indicator variables and monotonicity of expectation, so it requires neither knowing the entire distribution nor assuming independence.

When additional information on variance, higher moments, or exponential moments is available, we obtain stronger bounds such as Chebyshev, Cantelli, and Chernoff. When applied to the error of a sequence of random variables, Markov enables proving convergence in probability from the convergence of the expected absolute error or squared error. Always verify the non-negativity assumption, finiteness of expectation, and the difference between an upper bound and the actual probability.