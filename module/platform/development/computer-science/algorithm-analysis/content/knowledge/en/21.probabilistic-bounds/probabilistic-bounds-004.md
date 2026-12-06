# Chernoff bounds and appropriate independence conditions

## Learning objectives

After this lesson, you can:

- Model the number of times an event occurs using a sum of Bernoulli variables.
- State Chernoff bounds for upper tail, lower tail, and two-sided deviations.
- Derive the bound from the moment-generating function and Markov's inequality.
- Explain the role of mutual independence and why pairwise independence is not enough.
- Distinguish independent Bernoulli variables, conditionally independent variables, and dependent variables.
- Use the union bound to control multiple events without needing those events to be independent of one another.
- Apply Chernoff bounds to success counts, bin loads, sampling, and randomized algorithm analysis.
- Choose an alternative probabilistic tool when Chernoff conditions are not satisfied.

## 1. Why are Chernoff bounds needed?

In algorithm analysis, many quantities are sums of small random outcomes. For example:

- The number of times an experiment succeeds in \(n\) trials.
- The number of elements falling into a bin under random assignment.
- The number of edges appearing in a random graph.
- The number of requests assigned to a machine in a load-balancing system.
- The number of samples satisfying a property under independent sampling.

Expectation gives the average value of the quantity, but does not fully describe the likelihood of large deviations. Two random variables with the same expectation can have very different probabilities of deviating far from the expectation.

Chernoff bounds provide a way to control tail probabilities. For a sum of independent Bernoulli variables, the probability of relative deviation from expectation typically decays exponentially in the expectation and the deviation level.

This is especially useful when proving that a bad event is very rare, or when multiple conditions must simultaneously hold with high probability.

## 2. Sum of Bernoulli variables model

A Bernoulli random variable \(X_i\) takes only two values:

\[
X_i=
\begin{cases}
1, & \text{if trial }i\text{ succeeds},\\
0, & \text{if trial }i\text{ fails}.
\end{cases}
\]

Let:

\[
Pr(X_i=1)=p_i,\qquad Pr(X_i=0)=1-p_i.
\]

The total number of successes in \(n\) trials is:

\[
X=\sum_{i=1}^{n}X_i.
\]

The expectation of the sum always equals the sum of expectations:

\[
\mu=E[X]=\sum_{i=1}^{n}p_i.
\]

This equality does not require independence. However, the standard Chernoff bounds below use the assumption that the \(X_i\) are mutually independent.

If every trial has the same success probability \(p\), then \(X\) has a binomial distribution \(Binomial(n,p)\) and:

\[
\mu=np.
\]

If the probabilities differ, \(X\) has a Poisson-binomial distribution. Chernoff bounds still apply as long as the Bernoulli variables are independent.

## 3. Commonly used forms of Chernoff bounds

Suppose \(X_1,\ldots,X_n\) are independent Bernoulli variables and:

\[
X=\sum_iX_i,\qquad \mu=E[X].
\]

The formulas with parameter \(\delta\) below are understood with \(\mu>0\). If \(\mu=0\), all \(X_i\) equal 0 almost surely and \(X=0\); in that case examine the queried event directly, because the threshold \((1+\delta)\mu\) is also 0.

For \(\delta>0\), the upper-tail bound is:

\[
Pr(X\geq(1+\delta)\mu)
\leq
\left(\frac{e^\delta}{(1+\delta)^{1+\delta}}\right)^\mu.
\]

A simpler, commonly used form is:

\[
\boxed{
Pr(X\geq(1+\delta)\mu)
\leq
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
}
\]

For \(0<\delta<1\), the lower-tail bound is:

\[
Pr(X\leq(1-\delta)\mu)
\leq
\left(\frac{e^{-\delta}}{(1-\delta)^{1-\delta}}\right)^\mu.
\]

The familiar exponential form:

\[
\boxed{
Pr(X\leq(1-\delta)\mu)
\leq
\exp\left(-\frac{\mu\delta^2}{2}\right)
}
\]

Combining two sides, for \(0<\delta<1\):

\[
\boxed{
Pr(|X-\mu|\geq\delta\mu)
\leq
2\exp\left(-\frac{\mu\delta^2}{3}\right)
}
\]

The two-sided bound is formed by adding the upper-tail and lower-tail probabilities. The factor of 2 appears because there are two deviation events to control.

## 4. Meaning of the parameters

In the formulas above:

- \(X\) is the total number of successes.
- \(\mu\) is the expected number of successes.
- \(\delta\) is the relative deviation level from the expectation.
- \(e\) is the base of the natural logarithm.

For example:

- \(\delta=0.1\): upper-tail threshold is \(1.1\mu\), 10% above expectation.
- \(\delta=0.5\): threshold is \(1.5\mu\), 50% above expectation.
- \(\delta=1\): threshold is \(2\mu\), double the expectation.

The bound becomes smaller when:

- The expectation \(\mu\) increases.
- The relative deviation level \(\delta\) increases, within the applicable range.
- Independent trials provide many small contributions rather than a single variable dominating the sum.

One must distinguish a probability bound from an exact probability. Chernoff usually gives an easily computed upper bound, which may be larger than the true probability. If the bound equals \(10^{-6}\), we know the probability does not exceed that level; it does not mean the probability is exactly \(10^{-6}\).

## 5. Moment-generating function

The main tool in proving Chernoff is the moment-generating function:

\[
M_X(\lambda)=E[e^{\lambda X}].
\]

For the sum \(X=\sum_iX_i\), if the variables are independent then:

\[
\begin{aligned}
M_X(\lambda)
&=E\left[e^{\lambda\sum_iX_i}\right]\\
&=E\left[\prod_i e^{\lambda X_i}\right]\\
&=\prod_iE[e^{\lambda X_i}].
\end{aligned}
\]

The last step uses mutual independence. This is where the independence assumption enters the proof.

For one Bernoulli variable:

\[
\begin{aligned}
E[e^{\lambda X_i}]
&=(1-p_i)e^0+p_ie^\lambda\\
&=1-p_i+p_ie^\lambda\\
&=1+p_i(e^\lambda-1).
\end{aligned}
\]

Using the inequality:

\[
1+z\leq e^z
\]

with \(z=p_i(e^\lambda-1)\), we have:

\[
E[e^{\lambda X_i}]
\leq
\exp(p_i(e^\lambda-1)).
\]

Multiplying the expressions and using \(\sum_i p_i=\mu\):

\[
\boxed{
E[e^{\lambda X}]
\leq
\exp(\mu(e^\lambda-1))
}
\]

This moment-generating bound holds for all real \(\lambda\). To prove the upper tail, choose \(\lambda>0\); to prove the lower tail, use the moment-generating function with a negative parameter or equivalently use \(e^{-tX}\) with \(t>0\).

## 6. Deriving the upper-tail bound

Consider the event:

\[
X\geq(1+\delta)\mu,\qquad \delta>0.
\]

For \(\lambda>0\), the function \(e^{\lambda X}\) increases with \(X\). Therefore:

\[
X\geq(1+\delta)\mu
\implies
e^{\lambda X}\geq e^{\lambda(1+\delta)\mu}.
\]

Applying Markov's inequality to the non-negative variable \(e^{\lambda X}\):

\[
\begin{aligned}
Pr(X\geq(1+\delta)\mu)
&\leq
\frac{E[e^{\lambda X}]}
{e^{\lambda(1+\delta)\mu}}\\
&\leq
\exp\left(
\mu(e^\lambda-1)-\lambda(1+\delta)\mu
\right).
\end{aligned}
\]

We are free to choose \(\lambda\) to minimize the bound. Take:

\[
\lambda=\ln(1+\delta).
\]

Then \(e^\lambda=1+\delta\), and:

\[
\begin{aligned}
Pr(X\geq(1+\delta)\mu)
&\leq
\exp\left(
\mu\delta-\mu(1+\delta)\ln(1+\delta)
\right)\\
&=
\left(
\frac{e^\delta}{(1+\delta)^{1+\delta}}
\right)^\mu.
\end{aligned}
\]

This is the commonly used exact Chernoff form for the upper tail. From the analytic inequality:

\[
(1+\delta)\ln(1+\delta)-\delta
\geq\frac{\delta^2}{2+\delta},
\]

the simplified form follows:

\[
Pr(X\geq(1+\delta)\mu)
\leq
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right).
\]

## 7. Deriving the lower-tail bound

Consider:

\[
X\leq(1-\delta)\mu,\qquad 0<\delta<1.
\]

Choose \(t>0\). When \(X\) is small, \(e^{-tX}\) is large. Specifically:

\[
X\leq(1-\delta)\mu
\implies
e^{-tX}\geq e^{-t(1-\delta)\mu}.
\]

Applying Markov:

\[
Pr(X\leq(1-\delta)\mu)
\leq
e^{t(1-\delta)\mu}E[e^{-tX}].
\]

From the moment-generating bound with \(\lambda=-t\):

\[
E[e^{-tX}]
\leq
\exp(\mu(e^{-t}-1)).
\]

Therefore:

\[
Pr(X\leq(1-\delta)\mu)
\leq
\exp\left(
\mu[t(1-\delta)+e^{-t}-1]
\right).
\]

Choose:

\[
t=-\ln(1-\delta).
\]

Then \(e^{-t}=1-\delta\), so:

\[
Pr(X\leq(1-\delta)\mu)
\leq
\exp\left(
-\mu[\delta+(1-\delta)\ln(1-\delta)]
\right).
\]

Using the inequality:

\[
\delta+(1-\delta)\ln(1-\delta)
\geq\frac{\delta^2}{2},
\]

we obtain:

\[
Pr(X\leq(1-\delta)\mu)
\leq
\exp\left(-\frac{\mu\delta^2}{2}\right).
\]

The condition \(\delta<1\) ensures the lower threshold \((1-\delta)\mu\) is non-negative. When \(\delta=1\), one can examine the event \(X=0\) separately, with bound \(Pr(X=0)\leq e^{-\mu}\), stronger than \(e^{-\mu/2}\).

## 8. Additive deviation bounds

Sometimes a problem gives an absolute deviation \(t\), rather than a relative deviation \(\delta\).

Set:

\[
t=\delta\mu,\qquad \delta=\frac{t}{\mu}.
\]

Substituting into the upper-tail bound:

\[
\boxed{
Pr(X\geq\mu+t)
\leq
\exp\left(-\frac{t^2}{2\mu+t}\right)
}
\]

For \(0<t<\mu\), the lower-tail bound becomes:

\[
\boxed{
Pr(X\leq\mu-t)
\leq
\exp\left(-\frac{t^2}{2\mu}\right)
}
\]

These two formulas are useful when needing to bound the number of successes above or below the expectation by a fixed amount.

If \(t\) is large relative to \(\mu\), the upper-tail bound still works. The lower tail is only meaningful while the threshold \(\mu-t\) is non-negative.

## 9. Example: number of successes in 1000 trials

Suppose there are 1000 independent trials, each succeeding with probability \(p=0.1\).

Let \(X\) be the number of successes. Then:

\[
X\sim Binomial(1000,0.1),
\qquad \mu=100.
\]

We want to bound the probability of having at least 150 successes.

Because:

\[
150=(1+0.5)\cdot100,
\]

we have \(\delta=0.5\).

Using the simplified Chernoff form:

\[
\begin{aligned}
Pr(X\geq150)
&\leq
\exp\left(-\frac{100(0.5)^2}{2+0.5}\right)\\
&=\exp(-10)\\
&\approx4.54\times10^{-5}.
\end{aligned}
\]

Using the tighter form:

\[
Pr(X\geq150)
\leq
\exp\left(
-100[1.5\ln(1.5)-0.5]
\right),
\]

approximately \(1.99\times10^{-5}\).

Both results are upper bounds. The tighter form gives a sharper bound, while the simplified form is convenient for calculation and proofs.

## 10. Example: probability of an unusually low number of successes

Still considering 1000 independent trials with \(p=0.1\), so \(\mu=100\).

We want to bound the probability of having at most 80 successes:

\[
80=(1-0.2)\cdot100.
\]

Therefore \(\delta=0.2\). Using the lower-tail bound:

\[
\begin{aligned}
Pr(X\leq80)
&\leq
\exp\left(-\frac{100(0.2)^2}{2}\right)\\
&=\exp(-2)\\
&\approx0.1353.
\end{aligned}
\]

This bound is not yet very small, but it still gives a provable limit. If the number of trials increases while the success probability stays the same, the expectation grows and the bound for the same relative deviation decays exponentially.

This example also shows one should not look only at \(\delta\). Tail probability depends on both \(\mu\) and \(\delta\).

## 11. What level of independence is needed?

The standard Chernoff formula for a sum of Bernoullis uses the equality:

\[
E\left[\prod_i e^{\lambda X_i}\right]
=
\prod_iE[e^{\lambda X_i}].
\]

This equality is guaranteed by **mutual independence**, meaning the joint distribution of every subset of variables factors into the product of marginal distributions.

The variables do not need to have the same success probability. We can have:

\[
p_1\ne p_2\ne\cdots\ne p_n.
\]

What matters is independence between variables, not their identical distribution.

One must distinguish:

- **Mutual independence:** sufficient for the standard Chernoff derivation.
- **Pairwise independence:** every pair of variables is independent, but subsets of three or more variables can be dependent.
- **Conditional independence:** variables are independent once a certain piece of information or state is fixed; conditional bounds must be applied and conditional expectations controlled.
- **Negative or positive dependence:** special dependence structures; corresponding tail theorems may exist, but exact conditions must be verified.

One must not replace "mutual independence" with "pairwise independence" when invoking a standard Chernoff bound.

## 12. Counterexample: pairwise independence is not enough

We construct an example showing that Bernoulli variables can be pairwise independent while their sum still has a much heavier tail than the independent Chernoff bound.

Take a finite field \(\mathbb{F}_q\), with \(q\) prime. Choose two values \(a,b\) independently and uniformly in \(\mathbb{F}_q\). For each \(i\in\mathbb{F}_q\), define:

\[
X_i=
\begin{cases}
1, & ai+b=0,\\
0, & ai+b\ne0.
\end{cases}
\]

For each \(i\), the equation \(ai+b=0\) has probability \(1/q\), so:

\[
E[X_i]=\frac1q.
\]

For two distinct indices \(i\ne j\), the system:

\[
ai+b=0,\qquad aj+b=0
\]

only has the solution \(a=b=0\). Because \(a,b\) are chosen uniformly among \(q^2\) pairs, we have:

\[
Pr(X_i=1,X_j=1)=\frac1{q^2}
=Pr(X_i=1)Pr(X_j=1).
\]

The variables are pairwise independent.

However, the sum:

\[
X=\sum_{i\in\mathbb{F}_q}X_i
\]

has special behavior:

- If \(a=b=0\), all \(X_i=1\), so \(X=q\).
- If \(a=0,b\ne0\), all \(X_i=0\), so \(X=0\).
- If \(a\ne0\), the equation \(ai+b=0\) has exactly one solution, so \(X=1\).

The event \(X=q\) occurs with probability:

\[
Pr(X=q)=\frac1{q^2}.
\]

Meanwhile:

\[
E[X]=q\cdot\frac1q=1.
\]

For mutually independent variables with the same total expectation of 1, the Chernoff bound for \(X=q\) decays exponentially in \(q\), much smaller than \(1/q^2\) when \(q\) is large enough. This example proves pairwise independence is insufficient to deduce standard exponential tail bounds.

Specifically, if we assumed the variables were independent and used the simple bound for threshold \(q=(1+\delta)\mu\), then \(\mu=1\), \(\delta=q-1\) gives:

\[
Pr(X\geq q)
\leq
\exp\left(-\frac{(q-1)^2}{q+1}\right).
\]

The right-hand side decays exponentially in \(q\), whereas the actual probability in the example is \(1/q^2\). For sufficiently large \(q\), the actual probability is far larger than this bound that assumes independence.

Pairwise independence is still useful: it makes covariances 0, so the variance of the sum can be computed as the sum of variances. From there Chebyshev can be used, though the bound is typically weaker than Chernoff.

## 13. When trials are conditionally independent

In some randomized algorithms, later outcomes depend on the state created by earlier steps. Then the indicator variables may not be unconditionally independent.

One analysis approach is to fix or condition on an initial state \(Z\). If after knowing \(Z\), the variables \(X_i\) are independent and have conditional expectation:

\[
\mu_Z=E[X\mid Z],
\]

then conditional Chernoff can be applied:

\[
Pr(X\geq(1+\delta)\mu_Z\mid Z)
\leq
\exp\left(-\frac{\mu_Z\delta^2}{2+\delta}\right).
\]

To derive an unconditional bound, take expectations on both sides over \(Z\). If \(\mu_Z\) varies strongly with the state, one cannot arbitrarily replace \(\mu_Z\) with \(E[X]\) inside the exponent. One needs an appropriate lower or upper bound for \(\mu_Z\), or to analyze states separately.

If only marginal probabilities are known without a dependence structure, standard Chernoff does not apply automatically.

## 14. Negative dependence and extended forms

Some systems produce dependent variables that do not tend to increase together. For example, when each item is placed into exactly one bin, counts in different bins are constrained by the total number of items.

In such models, indicator variables may satisfy **negative association**. Some extended Chernoff theorems allow obtaining similar tail bounds under appropriate negative dependence conditions.

However, one must use the right theorem for the right type of variables and the right tail. One should not infer that every collection of variables with non-positive covariances satisfies Chernoff. Pairwise covariance does not fully describe all higher-order dependencies.

A safe procedure is:

1. Identify the exact dependence relationship.
2. Check the definition of negative association or structural property required by the theorem.
3. Check whether the variables are indicators or bounded in some interval.
4. Choose the corresponding bound version.
5. State the conditions clearly in the conclusion.

## 15. When to use martingales instead of independent Chernoff?

If a process is adaptive—later outcomes depend on history—a martingale model may be more appropriate.

A sequence \(M_0,M_1,\ldots,M_n\) is a martingale with respect to history \(\mathcal{F}_i\) if:

\[
E[M_i\mid\mathcal{F}_{i-1}]=M_{i-1}.
\]

Define the differences:

\[
D_i=M_i-M_{i-1}.
\]

If the differences have conditional expectation 0 and are bounded:

\[
|D_i|\leq c_i,
\]

then the Azuma-Hoeffding inequality gives:

\[
Pr(M_n-M_0\geq t)
\leq
\exp\left(
-\frac{t^2}{2\sum_i c_i^2}
\right).
\]

This bound controls the total deviation of a history-dependent process. It is not an independent Chernoff bound, but can be the right tool when steps are executed sequentially and depend on prior state.

If conditional variances and bounds on each difference are also known, Freedman's inequality can give a tighter bound in some problems.

## 16. Comparison with Markov and Chebyshev

Basic probability inequalities have different requirements:

| Tool | Required information | Typical bound form |
|---|---|---|
| Markov | Non-negative variable and expectation | \(Pr(X\geq a)\leq E[X]/a\) |
| Chebyshev | Finite expectation and variance | \(Pr(|X-\mu|\geq t)\leq Var(X)/t^2\) |
| Chernoff | Usually sum of independent Bernoulli variables or model with extension theorem | Exponentially decaying tail |
| Azuma-Hoeffding | Martingale with bounded differences | Exponential tail in \(t^2/\sum c_i^2\) |

Markov can be used for any non-negative variable but usually gives a weak bound. Chebyshev leverages variance and can be used when variables are pairwise independent, because the variance of the sum is easy to compute then. Chernoff exploits the moment-generating function and independence structure for a stronger bound.

There is no single inequality suitable for every model. Choose the tool according to the information genuinely known about the random variable.

## 17. Union bound: many events without needing independence

Suppose we need to guarantee that events \(A_1,\ldots,A_m\) all do not occur. The union bound gives:

\[
Pr\left(\bigcup_{j=1}^{m}A_j\right)
\leq
\sum_{j=1}^{m}Pr(A_j).
\]

Therefore, if each event has probability at most \(\varepsilon/m\), then:

\[
Pr(\text{at least one bad event})
\leq\varepsilon.
\]

The union bound does not require the events \(A_j\) to be independent. This is important when applying Chernoff to multiple bins, multiple machines, or multiple vertices in the same graph.

Common procedure:

1. Identify a bad event for each object.
2. Use Chernoff to bound the probability of each event.
3. Sum the bounds using the union bound.
4. Choose parameters so the total probability does not exceed the desired error budget.

One must distinguish the independence within each application of Chernoff from independence among the events combined by the union bound.

## 18. Example: bin loads in the balls-into-bins problem

Suppose there are \(n\) balls. Each ball is placed independently and uniformly into one of \(m\) bins.

Consider a fixed bin \(j\). For each ball \(i\), set:

\[
X_{i,j}=
\begin{cases}
1, & \text{if ball }i\text{ goes into bin }j,\\
0, & \text{otherwise.}
\end{cases}
\]

For fixed bin \(j\), the variables \(X_{1,j},\ldots,X_{n,j}\) are independent because each ball's decision is independent. The success probability of each variable is \(1/m\).

The load of bin \(j\):

\[
L_j=\sum_{i=1}^{n}X_{i,j}
\]

has expectation:

\[
\mu=\frac nm.
\]

Applying Chernoff:

\[
Pr(L_j\geq(1+\delta)n/m)
\leq
\exp\left(
-\frac{(n/m)\delta^2}{2+\delta}
\right).
\]

To control the maximum load across all \(m\) bins, let bad event \(A_j\) be that bin \(j\) exceeds the threshold. Using the union bound:

\[
\boxed{
Pr\left(\max_jL_j\geq(1+\delta)\frac nm\right)
\leq
m\exp\left(
-\frac{(n/m)\delta^2}{2+\delta}
\right)
}
\]

The loads \(L_1,\ldots,L_m\) are not independent, because the total load always equals \(n\). However, we do not need to assume they are independent: Chernoff is applied separately to each bin, where the indicators over balls are independent; then the union bound combines the events.

This is a recurring analysis pattern in load balancing and hash tables.

## 19. Choosing parameters for small error probability

Suppose we want:

\[
Pr(X\geq(1+\delta)\mu)\leq\varepsilon.
\]

Using the simplified Chernoff bound, it suffices to ensure:

\[
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\leq\varepsilon.
\]

Taking logarithms:

\[
\frac{\mu\delta^2}{2+\delta}
\geq\ln\frac1\varepsilon.
\]

This is a design condition. It shows that:

- For fixed \(\delta\), \(\mu\) must grow as \(\ln(1/\varepsilon)\) to reduce the error probability.
- For fixed \(\mu\), wanting a very small error probability requires increasing the threshold, i.e., increasing \(\delta\).
- When there are \(m\) events and the union bound is used, setting \(\varepsilon/m\) per event makes the log term \(\ln(m/\varepsilon)\).

In applications, solve the inequality for the system parameter to be chosen: sample count, capacity, load threshold, or number of trials.

## 20. High-probability bounds in randomized algorithms

An algorithm may have a randomized running time \(T\). Expectation analysis gives \(E[T]\), while a high-probability bound characterizes the likelihood that time exceeds a threshold.

For example, if an algorithm performs \(n\) independent trials and each trial generates one unit of work with probability \(p\), the total number of units \(X\) can be bounded with Chernoff.

In distributed algorithms:

- \(X_i\) can represent whether a task to process is assigned to machine \(i\).
- The sum \(X\) is the number of tasks or collisions.
- Upper-tail bounds control overload.
- The union bound controls the possibility that any machine is overloaded.

In sampling algorithms:

- \(X_i\) represents whether the \(i\)-th sample satisfies a property.
- \(\mu\) is the expected number of successful samples.
- Lower-tail bounds control the risk of having too few successful samples.
- Two-sided bounds show that the observed frequency is close to the expected value.

When applying these, check whether the individual indicators are genuinely independent or merely have the same expectation.

## 21. Chernoff for estimating a proportion from samples

Suppose a property occurs independently with probability \(p>0\) in each sample. Draw \(n\) independent samples and set:

\[
\widehat p=\frac Xn,
\qquad E[X]=np.
\]

The two-sided Chernoff bound for \(0<\delta<1\):

\[
Pr(|X-np|\geq\delta np)
\leq
2e^{-np\delta^2/3}.
\]

Dividing by \(n\), we have:

\[
Pr(|\widehat p-p|\geq\delta p)
\leq
2e^{-np\delta^2/3}.
\]

To keep the relative error probability at most \(\varepsilon\), it suffices that:

\[
n\geq
\frac{3}{p\delta^2}\ln\frac{2}{\varepsilon}.
\]

This is a bound for relative deviation from \(p\). If \(p\) is very small, the required number of samples can be large. If an absolute deviation is needed, one can use Hoeffding or bounds suited to the sample range.

## 22. Assumptions to record in a proof

A clear Chernoff proof should state:

1. The variables \(X_i\) take Bernoulli values 0 or 1.
2. The variables are mutually independent, or the dependence model satisfies a cited extension theorem.
3. The total expectation \(\mu=\sum_i p_i\).
4. Whether the event is upper-tail or lower-tail.
5. The valid domain of parameter \(\delta\).
6. Whether the exact form or simplified form of the bound is being used.
7. If combining multiple events, whether the union bound is used.
8. Whether the final probability is computed over the randomness of the algorithm, the data, or both.

If the input is fixed while the algorithm makes random choices, probabilities are usually taken only over the algorithm's random choices. If the input is also random, one must state clearly over which source of randomness expectations and probabilities are taken.

## 23. Common mistakes

- **Using Chernoff just because expectation is known.** Expectation alone is not enough; independence or a proven dependence structure is needed.
- **Confusing pairwise independence with mutual independence.** The two conditions are not equivalent.
- **Assuming variables must be identically distributed.** Identical distribution is not required; independent Bernoullis can have different \(p_i\).
- **Confusing upper tail and lower tail.** Formulas and parameter domains differ.
- **Using \(\delta\geq1\) for the lower-tail bound.** The threshold \((1-\delta)\mu\) is no longer a positive threshold.
- **Forgetting the factor of 2 in the two-sided bound.** One must add the probabilities of both tails.
- **Using an upper bound as an exact probability.** Chernoff only guarantees the probability does not exceed the computed value.
- **Assuming bin loads are independent.** They are usually dependent due to fixed total load; apply Chernoff to each bin separately and then use the union bound.
- **Summing probabilities without checking the number of events.** The union bound requires multiplying by the number of events or summing individual bounds.
- **Arbitrarily replacing conditional expectation with unconditional expectation.** One must control how expectation varies across states.
- **Ignoring the cost or bias of the random generator.** The probability model must match the implementation.
- **Interpreting a high-probability bound as an absolute guarantee.** A very small probability is still nonzero.

## 24. Procedure for applying Chernoff bounds

When analyzing a randomized algorithm or system, perform the following:

1. Identify the quantity to bound, such as number of successes or load of a bin.
2. Write the quantity as a sum of Bernoulli indicator variables.
3. Compute the total expectation \(\mu\).
4. Check mutual independence; if absent, identify the dependence structure.
5. Choose the upper, lower, or two-sided bound.
6. Rewrite the problem's threshold into \((1+\delta)\mu\), \((1-\delta)\mu\), or \(\mu\pm t\).
7. Substitute into the formula and simplify the exponent.
8. If there are multiple objects, use the union bound and count the number of events.
9. Solve the inequality to find the required sample count, capacity, or threshold.
10. If independence does not hold, consider Chebyshev, Azuma-Hoeffding, Freedman, or a theorem for negative association.
11. State the source of randomness and input conditions clearly.
12. Distinguish expectation results, probabilistic bounds, and worst-case guarantees.

## 25. Self-check

### Question 1

Given \(X=\sum_iX_i\), where the \(X_i\) are independent Bernoullis with success probabilities \(p_i\). What is the expectation of \(X\)?

**Answer:**

\[
E[X]=\sum_i p_i.
\]

The variables do not need to have the same success probability.

### Question 2

What is the simplified bound for the probability \(X\geq(1+\delta)\mu\)?

**Answer:** For \(\delta>0\):

\[
Pr(X\geq(1+\delta)\mu)
\leq
e^{-\mu\delta^2/(2+\delta)}.
\]

### Question 3

Why does mutual independence appear in the moment-generating proof?

**Answer:** It allows factoring the expectation of a product into the product of individual expectations:

\[
E\left[\prod_i e^{\lambda X_i}\right]
=\prod_iE[e^{\lambda X_i}].
\]

With only pairwise independence, this equality is not guaranteed for the product of many variables.

### Question 4

Do pairwise independent Bernoulli variables always satisfy the standard Chernoff bound?

**Answer:** No. Pairwise independence does not eliminate higher-order dependencies. The finite-field example shows a sum can have polynomial probability at an extreme value, whereas the independent Chernoff bound predicts an exponentially decaying tail.

### Question 5

When analyzing the maximum load of \(m\) bins, do the bin loads need to be independent to use the union bound?

**Answer:** No. One can apply Chernoff to the load of each bin if individual balls' choices are independent, then use the union bound. The union bound does not require overload events across bins to be independent.

### Question 6

If the steps of an algorithm depend on previous history, which tool may be more suitable than independent Chernoff?

**Answer:** If there is a martingale structure with bounded differences, Azuma-Hoeffding can control deviations. If conditional variance is also known, Freedman may be appropriate. One must check the exact assumptions of each inequality.

## Conclusion

Chernoff bounds control the probability that a sum of Bernoulli variables deviates far from expectation exponentially. Standard proofs use the moment-generating function and require mutual independence to factor the expectation of a product. The variables do not need to be identically distributed, but pairwise independence is insufficient to guarantee exponential tails. In multi-bin or multi-machine applications, Chernoff can be applied separately to each object followed by the union bound, which does not require those events to be independent of one another. When a process has history-based dependence, one must model conditional independence or switch to tools such as Azuma-Hoeffding and Freedman. A proper analysis must state the random variable, expectation, dependence structure, tail type, and source of randomness over which probabilities are taken.
