# Why knowing expectation alone cannot rule out a slow run

The expected running time tells us the probability-weighted average cost over random choices, but it does not fully describe the possibility of a single run being very slow. An algorithm with a small expected running time can still have some rare but extremely expensive runs. To claim that an algorithm finishes within a threshold with high probability, we need tail bound analysis, that is, the probability that time or cost exceeds the threshold.

Markov's inequality turns an expectation bound into a general probability bound. However, this bound typically decreases only inversely with the threshold factor. To obtain an exponentially decaying failure probability or a stronger guarantee, we usually need additional information such as variance, independence, or the moment-generating function. Chebyshev, Chernoff, and the union bound provide such tools under their respective conditions.

This lesson belongs to the **Probabilistic Bounds** chapter of the course on analyzing correctness, time, and memory of algorithms. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability, while also examining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, learners can:

- Explain why expectation is not a guarantee for an individual run.
- Use Markov to bound the probability of exceeding a threshold from the expectation.
- Use Chebyshev when variance is known.
- Use Chernoff for sums of independent Bernoulli variables and suitable variables.
- Combine multiple bad events using the union bound.
- Distinguish probabilistic bounds, expected bounds, and worst-case bounds.
- Correctly interpret the phrase "with high probability" in algorithm analysis.

## 1. What does expectation describe?

Let \(T\) be the running time of a randomized algorithm on a fixed input. \(T\) is a non-negative random variable. If time takes discrete values:

\[
\mathbb E[T]=\sum_t t\Pr(T=t)
\]

Expectation is a probability-weighted average. Very slow runs still contribute to the expectation, but their impact depends on how likely they are to occur.

For example, an algorithm might run:

- In 1 unit of time with probability \(0.99\).
- In 101 units of time with probability \(0.01\).

The expectation is:

\[
\mathbb E[T]=0.99\cdot1+0.01\cdot101=2
\]

An expectation of 2 does not mean every run finishes within 2 units of time. One percent of runs take 101 units.

### 1.1. Expectation is not a quantile

The following quantities answer different questions:

- **Expectation:** the probability-weighted average of the running time.
- **Median:** a threshold such that at least half of the probability lies on each side.
- **99th percentile:** a threshold such that the probability of time not exceeding it reaches at least 99%.
- **Worst-case bound:** a limit for all valid runs.
- **Probabilistic bound:** a claim that the probability of exceeding a threshold is no larger than a given value.

An interactive application might care about the 99th or 99.9th percentile, because a small number of slow runs still affects the experience. An algorithm analysis must state clearly which type of guarantee it is providing.

## 2. A small expectation can still come with a heavy tail

Consider the random variable:

\[
T=
\begin{cases}
0,&\text{with probability }1-\frac{\mu}{M}\\
M,&\text{with probability }\frac{\mu}{M}
\end{cases}
\]

with \(M\geq\mu>0\). Then:

\[
\mathbb E[T]
=0\left(1-\frac{\mu}{M}\right)
+M\frac{\mu}{M}
=\mu
\]

The expectation is always \(\mu\), even though we can choose \(M\) very large. The probability of encountering cost \(M\) is \(\mu/M\), which decreases as \(M\) grows.

This example shows that knowing only the expectation does not determine how severe a slow run can be. If we want to assert the probability that time exceeds a specific threshold, we need to use a probabilistic inequality or know more about the distribution structure.

### 2.1. Guarantees that cannot be inferred from expectation

From \(\mathbb E[T]\leq\mu\), we cannot automatically conclude:

- Every run has \(T\leq c\mu\) for a fixed constant \(c\).
- The probability of a slow run decays exponentially in the input size.
- The 99th percentile lies below a constant times the expectation.
- Two independent runs have the same running time.

Each conclusion requires additional assumptions or a separate proof.

## 3. "With high probability" must be tied to a threshold and a probability

A useful probabilistic statement has the form:

\[
\Pr(T(n)>g(n))\leq\delta(n)
\]

Where:

- \(g(n)\) is the time or cost threshold.
- \(\delta(n)\) is the exceedance probability.

We say \(T(n)\leq g(n)\) with high probability if \(\delta(n)\) is sufficiently small according to the problem's convention. In algorithm analysis, a common form is: for a chosen constant \(d>0\), there exists \(n_0\) such that:

\[
\Pr(T(n)>g(n))\leq n^{-d}
\]

for all \(n\geq n_0\). Then the exceedance probability decays at least as an inverse polynomial \(n^{-d}\). If we want a guarantee for all exponents \(d\), we usually have to allow the constant in the threshold \(g_d(n)\) to depend on \(d\), instead of assuming the same fixed threshold satisfies every probability level.

Another way of writing this uses \(1-n^{-c}\) as the probability that the algorithm meets the threshold. One must carefully check whether the described event is "exceeding the threshold" or "not exceeding the threshold" to avoid flipping the sign.

There is no single definition of the phrase "high probability" in all contexts. Therefore, a report should state the function \(\delta(n)\) explicitly, rather than only using this phrase.

## 4. Markov's inequality

Markov is the most basic tool for turning expectation into a probability bound.

**Statement:** If \(T\geq0\) and \(a>0\), then:

\[
\boxed{\Pr(T\geq a)\leq\frac{\mathbb E[T]}a}
\]

If we know \(\mathbb E[T]\leq\mu\), we have:

\[
\Pr(T\geq a)\leq\frac{\mu}{a}
\]

### 4.1. Proof of Markov

Because \(T\) is non-negative, on the event \(T\geq a\), the value of \(T\) is at least \(a\). Therefore:

\[
T\geq a\cdot\mathbf 1_{\{T\geq a\}}
\]

Where \(\mathbf 1_A\) is the indicator variable equal to 1 if event \(A\) occurs and 0 otherwise.

Taking the expectation of both sides:

\[
\mathbb E[T]
\geq a\,\mathbb E[\mathbf 1_{\{T\geq a\}}]
\]

And the expectation of an indicator variable is the probability of the event:

\[
\mathbb E[\mathbf 1_{\{T\geq a\}}]
=\Pr(T\geq a)
\]

It follows that:

\[
\mathbb E[T]\geq a\Pr(T\geq a)
\]

and dividing both sides by \(a\) yields Markov's inequality.

### 4.2. Using a threshold multiplier

Setting \(a=k\mu\), with \(k>0\), we have:

\[
\boxed{\Pr(T\geq k\mu)\leq\frac1k}
\]

If the expected time does not exceed \(10\) milliseconds, Markov gives:

- The probability that time is at least 100 ms does not exceed \(10/100=0.1\).
- The probability that time is at least 1,000 ms does not exceed \(10/1000=0.01\).

This is an upper bound, not the actual probability. The algorithm may be much better than the Markov bound.

### 4.3. Applying to an expectation bound by input size

Suppose for every input of size \(n\):

\[
\mathbb E[T(n)]\leq c f(n)
\]

Then:

\[
\Pr(T(n)\geq kf(n))\leq\frac ck
\]

To make the exceedance probability at most \(n^{-d}\), one can choose \(k=cn^d\), leading to the threshold:

\[
T(n)<c n^d f(n)
\]

with probability at least \(1-n^{-d}\), by Markov's bound. This can be a much larger threshold than \(f(n)\). Markov is usually not sufficient to prove running time \(O(f(n))\) with high probability.

## 5. How tight can Markov be?

For the random variable in Section 2, choose \(a=M\) and \(\mathbb E[T]=\mu\):

\[
\Pr(T\geq M)=\frac{\mu}{M}
=\frac{\mathbb E[T]}M
\]

Markov achieves equality. Therefore, if we only know that the variable is non-negative and its expectation, we cannot hope for a general bound better than Markov for all distributions.

To obtain a tighter bound, we must exploit additional information, such as:

- Variance or higher moments.
- Independent components.
- Bounded component variables.
- A controllable moment-generating function.
- Specific structure of the algorithm and how random choices affect cost.

## 6. Chebyshev's inequality

Markov only uses non-negativity and expectation. If we also know the variance, we can bound the probability of deviating from the expectation.

Let:

\[
\mu=\mathbb E[T],\qquad
\sigma^2=\operatorname{Var}(T)
=\mathbb E[(T-\mu)^2]
\]

Chebyshev states:

\[
\boxed{
\Pr(|T-\mu|\geq a)
\leq\frac{\sigma^2}{a^2}
}
\]

with \(a>0\).

### 6.1. Proof from Markov

The random variable \((T-\mu)^2\) is non-negative. Applying Markov:

\[
\Pr((T-\mu)^2\geq a^2)
\leq\frac{\mathbb E[(T-\mu)^2]}{a^2}
\]

By the definition of variance:

\[
\Pr(|T-\mu|\geq a)
\leq\frac{\sigma^2}{a^2}
\]

### 6.2. Interpretation in terms of standard deviations

Choosing \(a=k\sigma\):

\[
\Pr(|T-\mu|\geq k\sigma)\leq\frac1{k^2}
\]

For example, the probability of deviating from the expectation by at least 5 standard deviations does not exceed:

\[
\frac1{25}=0.04
\]

This bound does not require a normal distribution and does not require independent trials. In return, it is often looser than bounds for strongly structured distributions.

### 6.3. Limitations of Chebyshev

Chebyshev bounds two sides: both cases smaller than the expectation and larger than the expectation. If we only care about running time exceeding a threshold, we can use a one-sided inequality such as Cantelli's:

\[
\Pr(T-\mu\geq a)
\leq\frac{\sigma^2}{\sigma^2+a^2}
\]

However, Chebyshev is usually sufficient for an introductory step. Remember that knowing the expectation without knowing the variance does not allow applying Chebyshev's bound usefully.

## 7. Sums of independent random variables

Many algorithms have a total cost consisting of many contributing parts:

\[
X=X_1+X_2+\cdots+X_n
\]

For example:

- \(X_i=1\) if the \(i\)-th element has a randomly chosen property, and 0 otherwise.
- \(X_i\) is the number of times a specific operation occurs during the \(i\)-th step.
- \(X_i\) is the cost of processing a data item, in a model where choices are independent.

Expectation always has linearity:

\[
\mathbb E[X]=\sum_i\mathbb E[X_i]
\]

Linearity of expectation does not require independence.

The variance of a sum has the form:

\[
\operatorname{Var}(X)
=\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\]

If the variables are pairwise independent, the covariances are 0 and:

\[
\operatorname{Var}(X)=\sum_i\operatorname{Var}(X_i)
\]

Independence helps control the spread of the sum. However, to get strong tail bounds like Chernoff, we generally need specific independence and boundedness conditions.

## 8. Chernoff bounds

Chernoff is often used to bound the tail of a sum of independent Bernoulli variables.

Suppose \(X_1,\ldots,X_n\) are independent, each taking the value 0 or 1. Let:

\[
X=\sum_{i=1}^nX_i,\qquad
\mu=\mathbb E[X]
=\sum_{i=1}^n\Pr(X_i=1)
\]

For \(\delta>0\), one form of the upper Chernoff bound is:

\[
\boxed{
\Pr(X\geq(1+\delta)\mu)
\leq
\left(\frac{e^\delta}{(1+\delta)^{1+\delta}}\right)^\mu
}
\]

A simpler form:

\[
\Pr(X\geq(1+\delta)\mu)
\leq
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

For \(0<\delta\leq1\), we have the familiar bound:

\[
\Pr(X\geq(1+\delta)\mu)
\leq\exp\left(-\frac{\mu\delta^2}{3}\right)
\]

For \(0<\delta<1\), a lower bound is:

\[
\Pr(X\leq(1-\delta)\mu)
\leq\exp\left(-\frac{\mu\delta^2}{2}\right)
\]

What is notable is that the probability decays exponentially in \(\mu\delta^2\), which is stronger than Markov's inverse bound when the assumptions are satisfied.

## 9. Coin-flipping example

Flip a fair coin \(n=10\,000\) times; let \(X_i=1\) if the \(i\)-th flip comes up heads and 0 if tails. The variables are independent and:

\[
\mu=\mathbb E[X]=10\,000\cdot\frac12=5\,000
\]

We want to bound the probability that the number of heads exceeds 5,500:

\[
5\,500=(1+0.1)\cdot5\,000
\]

Since \(\delta=0.1\leq1\), Chernoff gives:

\[
\Pr(X\geq5\,500)
\leq\exp\left(
-\frac{5\,000\cdot0.1^2}{3}
\right)
\]

\[
=\exp(-16.666\ldots)
\]

This bound is very small. It shows that the sum of many bounded independent variables usually concentrates around the expectation.

Markov only gives:

\[
\Pr(X\geq5\,500)\leq\frac{5\,000}{5\,500}
\]

The Markov bound is greater than 0.9 and is virtually useless in this example. Chernoff exploits independence and the Bernoulli structure to obtain a much stronger bound.

## 10. Why does independence matter?

One cannot apply Chernoff just because a variable is written as a sum:

\[
X=X_1+\cdots+X_n
\]

If the variables are strongly dependent, the sum can fluctuate widely even if each component has a small expectation.

For example, take one Bernoulli variable \(Z\) with probability \(1/2\), and set:

\[
X_1=X_2=\cdots=X_n=Z
\]

Each variable has expectation \(1/2\), so:

\[
\mathbb E[X]=n/2
\]

But \(X\) only takes 0 or \(n\), each with probability \(1/2\). The probability that \(X\) reaches \(n\) is \(1/2\), which does not decay exponentially in \(n\).

The variables are completely dependent because they all take their value from \(Z\). The Chernoff bound for a sum of independent Bernoullis does not apply in this case.

If the algorithm creates dependent variables, one must prove another suitable form of concentration, or restructure the analysis to find independent groups or martingale conditions.

## 11. Moment-generating function and the idea behind Chernoff

For a random variable \(X\) and \(\lambda>0\), applying Markov to \(e^{\lambda X}\):

\[
\Pr(X\geq a)
=\Pr(e^{\lambda X}\geq e^{\lambda a})
\leq e^{-\lambda a}\mathbb E[e^{\lambda X}]
\]

Therefore:

\[
\boxed{
\Pr(X\geq a)
\leq
\inf_{\lambda>0}
e^{-\lambda a}\mathbb E[e^{\lambda X}]
}
\]

The function:

\[
M_X(\lambda)=\mathbb E[e^{\lambda X}]
\]

is called the moment-generating function when it exists in the domain under consideration.

If \(X\) is a sum of independent variables:

\[
X=\sum_iX_i
\]

then:

\[
\mathbb E[e^{\lambda X}]
=\prod_i\mathbb E[e^{\lambda X_i}]
\]

This product is easier to control than the expectation of an arbitrarily dependent sum. Choosing an appropriate \(\lambda\) and optimizing the bound yields the Chernoff forms.

It is not necessary to re-derive Chernoff in every problem. What matters is understanding the origin of the bound: Markov applied to the exponential of the sum variable, while independence allows factoring the moment-generating function into a product.

## 12. Union bound: combining multiple bad events

Suppose an algorithm has \(n\) bad events \(A_1,\ldots,A_n\), and we want the probability that at least one event occurs. The union bound gives:

\[
\boxed{
\Pr\left(\bigcup_{i=1}^{n}A_i\right)
\leq\sum_{i=1}^{n}\Pr(A_i)
}
\]

The events do not need to be independent.

If each event has:

\[
\Pr(A_i)\leq\frac{\delta}{n}
\]

then:

\[
\Pr(\text{at least one bad event})
\leq\delta
\]

This is a common way to turn a guarantee for one element or one step into a guarantee for the entire algorithm.

### 12.1. Example of checking multiple conditions

An algorithm processes \(n\) objects. For each object \(i\), the probability that it exceeds its individual budget is at most \(1/n^3\). Let \(A_i\) be the event that object \(i\) exceeds its budget.

Without needing to assume the \(A_i\) are independent:

\[
\Pr(\exists i:A_i)
\leq\sum_{i=1}^n\Pr(A_i)
\leq n\cdot\frac1{n^3}
=\frac1{n^2}
\]

Thus the probability that no object exceeds its budget is at least \(1-1/n^2\).

The union bound can be loose if the events overlap heavily, but it is always a valid bound.

## 13. From per-step bounds to a whole-algorithm bound

Suppose the algorithm has \(n\) loop iterations and in iteration \(i\), the probability of a bad event occurring is \(\delta_i\). Let \(A_i\) be the bad event in that iteration. The probability of at least one bad iteration is:

\[
\Pr\left(\bigcup_{i=1}^nA_i\right)
\leq\sum_{i=1}^n\delta_i
\]

If we want the total error probability not to exceed \(\delta\), we can allocate the budget:

\[
\sum_{i=1}^n\delta_i\leq\delta
\]

A simple choice is \(\delta_i=\delta/n\), though it can be allocated unevenly if steps have different levels of risk.

In algorithm analysis, this approach is useful when:

- Each iteration draws a random sample.
- Each element has a probability of collision or exceeding a threshold.
- Each trial has a small probability of failure.
- Many substructures must simultaneously satisfy a property.

## 14. Applying to algorithm running time

Let \(T(n)\) be the randomized running time on an input of size \(n\). If we only know:

\[
\mathbb E[T(n)]=O(n\log n)
\]

then Markov gives a bound of the form:

\[
\Pr(T(n)\geq k n\log n)=O(1/k)
\]

To prove:

\[
\Pr(T(n)>c n\log n)\leq n^{-d}
\]

for fixed \(c\), Markov is generally not enough. We need to analyze the randomized structure of the algorithm, such as:

- Expressing time as a sum of indicator variables.
- Proving the variables are independent or have controlled dependence.
- Using Chernoff, Hoeffding, or an appropriate inequality.
- Bounding bad events per step and then using the union bound.
- Using a martingale if choices depend on history but have controlled conditional expectation.

### 14.1. Example with independent trials

Suppose an algorithm performs \(n\) independent trials. Each trial succeeds with probability \(p\), and \(X\) is the number of successes:

\[
X=\sum_{i=1}^nX_i,\qquad
\mathbb E[X]=np
\]

If processing time is proportional to the number of successes or recorded events, Chernoff can bound the probability that the total number of events deviates far from the expectation.

If the time per trial has a variable cost, that cost variable must be modeled; one cannot automatically apply Chernoff to a sum of arbitrary costs just because the trials are independent.

## 15. Distinguishing three classes of guarantees

| Guarantee type | Statement | Required knowledge |
|---|---|---|
| Expectation | \(\mathbb E[T]\leq\mu\) | Distribution or expectation bound |
| Threshold exceedance probability | \(\Pr(T\geq a)\leq\delta\) | Markov, variance, independence, or other structure |
| Worst-case | \(T\leq B\) for all runs | Proof for all valid choices |

These guarantees do not replace one another:

- A worst-case bound \(B\) gives us a certain limit.
- An expectation bound describes the average cost over randomness.
- A probabilistic bound describes the likelihood of exceeding a specific threshold.

An algorithm may have a good expected bound but a very large worst-case bound. Another algorithm may have a moderate worst-case bound while its expectation is close to that bound. Choosing an algorithm depends on requirements for throughput, latency, and acceptable risk level.

## 16. An example comparing Markov and Chernoff

Suppose \(X\) is the number of failed requests among \(n=10\,000\) independent requests, each failing with probability \(p=0.01\). Then:

\[
\mu=\mathbb E[X]=np=100
\]

We want to bound the probability of having at least 150 failures. Since:

\[
150=(1+0.5)\mu
\]

Markov gives:

\[
\Pr(X\geq150)\leq\frac{100}{150}=\frac23
\]

Chernoff with \(\delta=0.5\) gives:

\[
\Pr(X\geq150)
\leq\exp\left(-\frac{100\cdot0.5^2}{3}\right)
=\exp(-8.333\ldots)
\]

The Chernoff bound is substantially smaller. The reason is that \(X\) is a sum of independent Bernoulli variables; this assumption provides information that Markov does not use.

## 17. Choosing the appropriate probabilistic tool

| Available information | Appropriate tool | Typical bound |
|---|---|---|
| Only \(T\geq0\) and \(\mathbb E[T]\) known | Markov | \(\Pr(T\geq a)\leq\mathbb E[T]/a\) |
| Expectation and variance known | Chebyshev | \(\Pr(|T-\mu|\geq a)\leq\sigma^2/a^2\) |
| Sum of independent Bernoulli variables | Chernoff | Exponentially decaying tail |
| Multiple bad events, no independence needed | Union bound | Probability of union does not exceed sum of probabilities |
| Moment-generating function known | Chernoff/MGF | Optimize over parameter \(\lambda\) |
| Dependent steps with controlled conditional expectation | Martingale bounds | Requires corresponding conditions and inequalities |

One should not choose an inequality simply because it gives a nice result. First verify whether the assumptions of the inequality hold for the algorithm's random variable.

## 18. Procedure for proving a tail bound

When wanting to prove an algorithm runs below threshold \(g(n)\) with probability at least \(1-\delta(n)\), follow these steps:

1. Clearly define the random variable to bound: time, number of comparisons, number of collisions, or number of errors.
2. Fix the input or state the input distribution if any.
3. Identify which choices the randomness comes from.
4. Compute the expectation and additional quantities such as variance.
5. If using Chernoff, prove the component variables are independent and bounded as required.
6. Choose the threshold \(g(n)\) and the parameters of the inequality.
7. If there are multiple bad events, use the union bound to sum probabilities.
8. Check whether the final bound actually achieves the desired \(\delta(n)\).
9. Separate the probabilistic bound from the worst-case bound of a single run.
10. Clearly state any remaining assumptions about the random generator, adversary, and cost model.

A good proof does not just name Markov or Chernoff. It must show which variable is plugged into the inequality and why all assumptions are satisfied.

## 19. Common mistakes

- **Inferring that every run is close to the expectation.** Expectation does not directly limit a specific run.
- **Using Markov as an exponential bound.** Markov only gives an inverse bound in the threshold.
- **Applying Chebyshev without knowing the variance.** A bound on \(\operatorname{Var}(T)\) is needed.
- **Applying Chernoff to dependent variables.** A sum of strongly dependent variables can have a heavy tail.
- **Confusing linearity of expectation with independence.** The expectation of a sum always equals the sum of expectations, but variance and Chernoff bounds need extra conditions.
- **Forgetting the union bound when there are multiple steps.** A small bound for each step is not automatically a small bound for the whole algorithm.
- **Reversing the direction of the event.** \(\Pr(T\geq a)\) and \(\Pr(T\leq a)\) are two different statements.
- **Saying "with high probability" without stating the error probability.** One must write \(\delta(n)\) or a specific value.
- **Equating an expectation bound with a quantile.** A quantile requires a probabilistic bound.
- **Ignoring the input model.** Expectation over random bits on a fixed input differs from expectation over an input distribution.

## 20. Practice exercises

**Exercise 1.** A non-negative random variable has expectation at most 20. Use Markov to bound the probability that this variable reaches at least 200.

**Suggested answer:**

\[
\Pr(T\geq200)\leq\frac{20}{200}=0.1
\]

The bound states that the probability does not exceed 10%; it does not claim the actual probability equals 10%.

**Exercise 2.** A random variable has variance at most 9. Use Chebyshev to bound the probability of deviating from the expectation by at least 6 units.

**Suggested answer:**

\[
\Pr(|T-\mu|\geq6)\leq\frac9{6^2}=\frac14
\]

**Exercise 3.** There are 1,000 events, each occurring with probability at most \(10^{-6}\). Use the union bound to bound the probability that at least one event occurs.

**Suggested answer:**

\[
\Pr\left(\bigcup_{i=1}^{1000}A_i\right)
\leq1000\cdot10^{-6}=10^{-3}
\]

No independence assumption on the events is needed.

**Exercise 4.** A sum \(X\) of independent Bernoulli variables has expectation \(\mu=400\). Use the simple Chernoff bound with \(\delta=0.5\) to bound \(\Pr(X\geq600)\).

**Suggested answer:**

\[
600=(1+0.5)\cdot400
\]

Because \(0<\delta\leq1\):

\[
\Pr(X\geq600)
\leq\exp\left(-\frac{400\cdot0.5^2}{3}\right)
=\exp(-33.333\ldots)
\]

This is a Chernoff upper bound; the true probability may be smaller.

## Conclusion

Expectation tells us the probability-weighted average cost but does not automatically guarantee that an individual run will be fast. Markov converts expectation into a general probability bound, Chebyshev additionally exploits variance, Chernoff provides strong tail bounds for sums of suitable variables such as independent Bernoullis, and the union bound combines multiple bad events without requiring independence. When analyzing algorithms, one must define the random variable, clearly state the input and source of randomness, check the assumptions of the inequality, and then state the threshold together with the specific exceedance probability. Only with that step can one move from "small expected time" to a clear probabilistic guarantee for a run.
