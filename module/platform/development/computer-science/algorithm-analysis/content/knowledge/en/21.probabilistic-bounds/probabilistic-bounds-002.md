# Markov's inequality for non-negative random variables

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also includes lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Probabilistic Bounds** chapter. When analyzing a randomized algorithm, we often know or prove the expectation of the running time, number of comparisons, number of collisions, or amount of memory used. However, expectation does not directly tell us the probability that a single run exceeds a specific threshold.

Markov's inequality turns an expectation bound into a probability bound for the tail of a non-negative random variable:

\[
\boxed{P(X\geq a)\leq\frac{\mathbb E[X]}a,\qquad a>0}
\]

The formula is very simple, does not require variables to be independent, and only requires finite expectation. In return, the bound is often quite loose. It is especially useful when we only know the expectation and do not yet have information about variance, the full distribution, or an independence structure.

In algorithm analysis, Markov helps answer questions such as: if the expected running time does not exceed g(n), what is the probability that a run takes at least k·g(n)? If the expected number of errors is small, how is the probability of having many errors at once bounded? This lesson presents the conditions, proof, threshold selection, examples, and limitations of the inequality.

## 1. Non-negative random variables and expectation

Markov's inequality applies to a random variable X satisfying:

\[
X\geq0
\]

with probability 1, and having finite expectation:

\[
\mathbb E[X]<\infty
\]

In algorithms, common naturally non-negative quantities include:

- Running time or number of steps executed.
- Number of comparisons, swaps, or collisions.
- Number of vertices, edges, or elements visited.
- Number of allocations or I/O operations.
- Amount of memory used.
- Number of delayed tasks or unfinished requests.

These quantities cannot be negative, so they usually fit Markov directly.

### 1.1. Finite expectation

For a discrete non-negative random variable:

\[
\mathbb E[X]=\sum_x xP(X=x)
\]

If this sum is finite, we can use Markov. If the expectation is infinite, the formula only gives a useless bound.

For example, if X is the number of comparisons of an algorithm on a fixed input but with random choices, we take expectation over the algorithm's random choices. If X is the running time on a random input, we take expectation over the input distribution. The source of randomness being considered must be stated clearly.

### 1.2. Threshold must be positive

The threshold a in the formula must satisfy \(a>0\). If a = 0, division is undefined and the event \(X\geq0\) occurs with probability 1, so no Markov bound is needed.

If \(a\) is very small compared to the expectation, the ratio \(\mathbb E[X]/a\) can be greater than 1. Since a probability never exceeds 1, we can write a more useful bound:

\[
P(X\geq a)\leq
\min\left(1,\frac{\mathbb E[X]}a\right)
\]

### 1.3. Units must be consistent

If X is measured in milliseconds, a must also be in milliseconds. If X is the number of comparisons, a is a threshold on the number of comparisons. The ratio in Markov is dimensionless.

One cannot divide an expected time by a threshold measured in bytes or vertices without a meaningful conversion.

## 2. Statement of Markov's inequality

**Markov's inequality.** Let X be a non-negative random variable with finite expectation. For all \(a>0\):

\[
\boxed{
P(X\geq a)\leq\frac{\mathbb E[X]}a
}
\]

Meaning: the probability that X reaches or exceeds threshold a cannot be larger than the expectation of X divided by that threshold.

If the expectation equals μ, choosing threshold \(a=k\mu\) with k > 0 gives:

\[
P(X\geq k\mu)\leq\frac1k
\]

When the threshold is 10 times the expectation, the exceedance probability is at most 1/10. When the threshold is 100 times the expectation, that probability is at most 1/100.

### 2.1. Form using an upper-bounded expectation

In algorithm analysis, we often only prove:

\[
\mathbb E[X]\leq g(n)
\]

Then:

\[
P(X\geq a)\leq\frac{g(n)}a
\]

With \(0<\delta<1\), choosing:

\[
a=\frac{g(n)}{\delta}
\]

gives:

\[
\boxed{
P\left(X\geq\frac{g(n)}{\delta}\right)\leq\delta
}
\]

Equivalently, with probability at least \(1-\delta\), X is smaller than \(g(n)/\delta\).

This is how an expectation bound is turned into a probabilistic guarantee. The factor \(1/\delta\) is the price paid for wanting a smaller failure probability.

### 2.2. Form for non-negative integer variables

If X is a non-negative integer number of steps or errors, the threshold a may not be an integer. Since X takes integer values:

\[
P(X\geq a)=P(X\geq\lceil a\rceil)
\]

We can apply Markov with an integer threshold k > 0:

\[
P(X\geq k)\leq\frac{\mathbb E[X]}k
\]

There is no need to round inside the formula if a is already a meaningful real threshold.

### 2.3. Markov does not require independence

Markov applies to a single random variable X. X can be formed from many mutually dependent components. It only requires that X is non-negative and has finite expectation.

For example, the total number of collisions in a hash table can be a sum of dependent collision indicators. We can still apply Markov to that sum after computing or bounding its expectation.

## 3. Proof using an indicator variable

Define the indicator variable of the event \(X\geq a\):

\[
I=
\begin{cases}
1,&X\geq a\\
0,&X<a
\end{cases}
\]

Since X is non-negative, on every outcome:

\[
X\geq aI
\]

Indeed:

- If X ≥ a, I = 1 so \(aI=a\leq X\).
- If X < a, I = 0 so \(aI=0\leq X\).

Taking expectations on both sides:

\[
\mathbb E[X]\geq a\mathbb E[I]
\]

The expectation of an indicator variable equals the probability of the event:

\[
\mathbb E[I]=P(X\geq a)
\]

Therefore:

\[
\mathbb E[X]\geq aP(X\geq a)
\]

Dividing both sides by a > 0:

\[
\boxed{
P(X\geq a)\leq\frac{\mathbb E[X]}a
}
\]

That is the proof of Markov.

### 3.1. Proof by splitting the expectation sum

For discrete non-negative X, we can also split the expectation into two regions:

\[
\mathbb E[X]
=\sum_{x<a}xP(X=x)+
\sum_{x\geq a}xP(X=x)
\]

The first term is non-negative. In the second term, every x is at least a, so:

\[
\mathbb E[X]\geq
a\sum_{x\geq a}P(X=x)
\]

The sum of probabilities on the right-hand side is \(P(X\geq a)\). This yields the same formula.

### 3.2. Geometric intuition

If a significant portion of probability lies at very large values, those values contribute heavily to the expectation. Because the expectation is bounded, the probability of the region exceeding the threshold cannot be too large.

Markov does not need to know how the remaining probability is distributed. It only uses a single summary piece of information—the average area of X—and therefore generally cannot take advantage of the detailed shape of the distribution.

## 4. When is Markov's bound tight?

Markov can achieve equality. Consider the random variable:

\[
X=
\begin{cases}
a,&\text{with probability }p\\
0,&\text{with probability }1-p
\end{cases}
\]

Then:

\[
\mathbb E[X]=ap
\]

and:

\[
P(X\geq a)=p
\]

Therefore:

\[
P(X\geq a)=\frac{\mathbb E[X]}a
\]

Thus Markov's bound cannot be improved if we only know that X is non-negative and its expectation; further information about the distribution or moments is needed.

### 4.1. Example of a loose bound

Suppose X equals 1 with probability 0.99 and equals 100 with probability 0.01. Then:

\[
\mathbb E[X]=0.99+1=1.99
\]

With threshold a = 10, Markov gives:

\[
P(X\geq10)\leq\frac{1.99}{10}=0.199
\]

The actual probability is 0.01. The bound 0.199 is correct but loose by nearly a factor of 20.

Markov only knows the expectation 1.99. It does not know that the specific distribution places 99% of the probability at value 1.

### 4.2. Capping probability at 1

If a is smaller than the expectation, \(\mathbb E[X]/a\) can exceed 1. For example, if X is always 5 and a = 2, Markov gives bound 2, whereas the actual probability is 1.

We can write:

\[
P(X\geq a)\leq
\min\left(1,\frac{\mathbb E[X]}a\right)
\]

When the ratio exceeds 1, the bound of 1 merely reflects a basic property of probability.

## 5. Choosing thresholds for probabilistic guarantees

A common usage is setting the threshold to a multiple of the expectation. If \(\mu=\mathbb E[X]\), then:

\[
P(X\geq k\mu)\leq\frac1k
\]

The following table illustrates thresholds:

| Threshold | Exceedance probability by Markov |
|---:|---:|
| \(2\mu\) | ≤ 1/2 |
| \(5\mu\) | ≤ 1/5 |
| \(10\mu\) | ≤ 1/10 |
| \(100\mu\) | ≤ 1/100 |
| \(\mu/\delta\) | ≤ \(\delta\) |

If μ = 0 and X is non-negative, X = 0 almost surely; then the probability of exceeding any positive threshold is 0.

### 5.1. Numerical example

An algorithm has an expected number of comparisons of at most 120. We want to bound the probability of performing at least 600 comparisons:

\[
P(C\geq600)
\leq\frac{120}{600}
=0.2
\]

By Markov, this probability does not exceed 20%.

If we need a probability of at most 5%, choose threshold:

\[
a=\frac{120}{0.05}=2400
\]

Then:

\[
P(C\geq2400)\leq0.05
\]

The bound does not say that 2400 comparisons is a typical level; it only provides a guarantee based on the expectation.

### 5.2. From O(f(n)) expectation to a probabilistic guarantee

Suppose for all sufficiently large n:

\[
\mathbb E[T_n]\leq C f(n)
\]

where C is a constant and \(f(n)>0\). With threshold \(a(n)=k f(n)\):

\[
P(T_n\geq kf(n))
\leq\frac{C}{k}
\]

If we want the failure probability to be at most δ, choose k ≥ C/δ:

\[
P\left(T_n\geq\frac{C}{\delta}f(n)\right)
\leq\delta
\]

Therefore, O(f(n)) expectation implies \(T_n=O(f(n)/\delta)\) with probability at least \(1-\delta\), phrased with appropriate constants.

If δ is a constant, this is an O(f(n)) bound with probability at least a constant. If δ decreases with n, the factor \(1/\delta\) can grow with n and weaken the probabilistic bound.

### 5.3. High-probability and the price of Markov

A "with high probability" statement usually requires a small failure probability, such as \(\delta=n^{-c}\) with c > 0. Markov then only gives the threshold:

\[
a(n)=C n^c f(n)
\]

to have a failure probability of at most \(n^{-c}\).

In other words, from O(f(n)) expectation alone, Markov does not automatically imply an O(f(n)) bound with probability \(1-n^{-c}\). It typically needs a threshold larger by a factor of \(n^c\). To get a stronger tail bound, we need additional information such as variance, higher moments, independence, or an appropriate dependence structure.

## 6. Application: running time of randomized algorithms

Let T_n be the number of steps executed by the algorithm on an input of size n. If T_n is non-negative and:

\[
\mathbb E[T_n]\leq C f(n)
\]

then for all a > 0:

\[
P(T_n\geq a)\leq\frac{C f(n)}a
\]

This is how an expectation analysis result is converted into a probabilistic guarantee for running time.

### 6.1. Example: linear expected time

Suppose a randomized algorithm has:

\[
\mathbb E[T_n]\leq 8n
\]

We want to bound the probability that the running time is at least 80n:

\[
P(T_n\geq80n)
\leq\frac{8n}{80n}
=0.1
\]

Thus, with probability at least 90%, the running time is less than 80n in the chosen cost units.

This bound does not tell us the worst-case. Some runs can still exceed 80n, but their probability does not exceed 10%.

### 6.2. Example: randomized Quicksort

For n distinct keys, the expected number of comparisons of randomized Quicksort is Θ(n log n). Suppose:

\[
\mathbb E[C_n]\leq c n\log n
\]

for an appropriate constant c. Applying Markov at threshold n²:

\[
P(C_n\geq n^2)
\leq\frac{c n\log n}{n^2}
=O\left(\frac{\log n}{n}\right)
\]

Therefore, the probability that the number of comparisons reaches quadratic level decreases to 0 as n grows.

This conclusion is useful, but it does not prove that the time is always O(n log n) with probability \(1-n^{-c}\). It only rules out the n² threshold with an error probability of O(log n/n).

### 6.3. Distinguishing fixed input and random input

If the input is fixed and the algorithm chooses pivots randomly, expectations and probabilities are taken over the algorithm's random choices.

If the algorithm is deterministic but the input is drawn randomly, expectations are taken over the input distribution.

Markov applies to both models as long as the cost variable is non-negative and has finite expectation. However, the statement must clearly specify which source of randomness the probability is computed over.

## 7. Application: errors, collisions, and resources

Markov is not only for running time. Any non-negative quantity with finite expectation can be plugged into the inequality.

### 7.1. Number of errors in a run

Let X be the number of errors or failed tasks in a run. If:

\[
\mathbb E[X]\leq 0.2
\]

then the probability of having at least one error is:

\[
P(X\geq1)\leq0.2
\]

Therefore the probability of having no errors is at least 0.8. This bound can be loose, but it does not need to know whether the errors are independent.

### 7.2. Number of colliding pairs in a hash table

Let C be the number of pairs of keys that fall into the same bucket. If it has been proved that:

\[
\mathbb E[C]\leq\frac{n(n-1)}{2m}
\]

then:

\[
P(C\geq a)
\leq\frac{n(n-1)}{2ma}
\]

For threshold a, this is a bound on the probability of having many colliding pairs. Pairwise collision indicators do not need to be independent to apply Markov to the total C.

### 7.3. Randomized memory

Let M be the amount of auxiliary memory an algorithm uses in one run. If:

\[
\mathbb E[M]\leq g(n)
\]

then:

\[
P(M\geq a)\leq\frac{g(n)}a
\]

For example, if expected auxiliary memory is at most 50 MB, the probability of using at least 500 MB does not exceed 10% by Markov.

One must ensure M is non-negative and units of measurement are consistent. If peak memory differs from time-averaged memory, define the exact quantity being measured.

### 7.4. Worker workload

Suppose L is the number of tasks assigned to a random worker and its expectation is at most μ. Then:

\[
P(L\geq k\mu)\leq\frac1k
\]

This is a simple bound for one worker. If we need the probability that at least one worker is overloaded among p workers, we can apply the union bound:

\[
P(\text{some worker overloaded})
\leq\sum_{j=1}^{p}P(L_j\geq a)
\]

If each worker has the same expectation at most μ, we get a bound of at most \(p\mu/a\). The loads L_j do not need to be independent to use the union bound.

## 8. Conditional Markov and combining multiple events

Markov can be applied after conditioning on an event or state.

Suppose A is an event with positive probability and X is non-negative. Then, under the conditional distribution given A:

\[
P(X\geq a\mid A)
\leq\frac{\mathbb E[X\mid A]}a
\]

The condition is that the conditional expectation is finite. This is useful when an algorithm's cost depends on an observed state, such as the size of a connected component or the result of a sampling step.

### 8.1. Applying the union bound

If there are non-negative variables \(X_1,\ldots,X_p\) and positive thresholds \(a_1,\ldots,a_p\), we have:

\[
P\left(\bigcup_{j=1}^{p}\{X_j\geq a_j\}\right)
\leq\sum_{j=1}^{p}P(X_j\geq a_j)
\]

Applying Markov to each variable:

\[
\boxed{
P\left(\exists j:X_j\geq a_j\right)
\leq\sum_{j=1}^{p}\frac{\mathbb E[X_j]}{a_j}
}
\]

If every expectation is at most μ and every threshold equals a:

\[
P\left(\max_jX_j\geq a\right)
\leq\frac{p\mu}{a}
\]

This bound can be loose when p is large. To prove that the maximum load across many workers is close to the average, one usually needs independence assumptions or stronger concentration bounds.

### 8.2. A note on conditional probability

One must not replace \(\mathbb E[X\mid A]\) with \(\mathbb E[X]\) without justification. When conditioning on A, the distribution of X can change.

Conditional Markov still holds because it is applied to the distribution of X given A; the expectation must be the expectation within that same distribution.

## 9. Extending Markov with higher moments

If we know not only the expectation of X but also the expectation of powers of X, we can apply Markov to \(X^r\).

For non-negative X, r > 0, and a > 0:

\[
P(X\geq a)
=P(X^r\geq a^r)
\leq\frac{\mathbb E[X^r]}{a^r}
\]

This is the \(r\)-th moment form of Markov.

### 9.1. Example with the second moment

If it is known that:

\[
\mathbb E[X^2]\leq M_2
\]

then:

\[
P(X\geq a)\leq\frac{M_2}{a^2}
\]

When \(M_2\) is significantly smaller than a², the bound can be better than Markov using the first moment.

However, raising the power does not automatically give a better bound. One needs a useful bound on the higher moment; \(\mathbb E[X^r]\) can grow rapidly with r.

### 9.2. Connection to Chebyshev

Let X have expectation μ and finite variance. Applying Markov to the non-negative variable \((X-\mu)^2\):

\[
P(|X-\mu|\geq t)
=P((X-\mu)^2\geq t^2)
\leq\frac{\mathbb E[(X-\mu)^2]}{t^2}
\]

Because the expected squared deviation is the variance:

\[
\boxed{
P(|X-\mu|\geq t)
\leq\frac{\operatorname{Var}(X)}{t^2}
}
\]

This is Chebyshev's inequality. It is an application of Markov to the squared deviation, giving a two-sided bound around the expectation.

Chebyshev requires finite variance; basic Markov only requires finite expectation of a non-negative variable.

### 9.3. When higher moments are available

Moment inequalities can be used to bound tail probabilities when \(\mathbb E[X^r]\) is known. In algorithm analysis, we can find moments from independence structure, recurrences, or moment-generating functions.

One must not claim a stronger moment bound without having proved the corresponding limit. A probabilistic bound is only as strong as its input information.

## 10. Limitations of Markov and choosing stronger bounds

Markov is very general but often loose because it only uses the expectation. If more distribution structure is known, we can use a more suitable tool.

| Tool | Additional information needed | Typical form of conclusion |
|---|---|---|
| Markov | X non-negative, finite expectation | \(P(X\geq a)\leq E[X]/a\) |
| \(r\)-th moment Markov | Bound on \(E[X^r]\) | \(P(X\geq a)\leq E[X^r]/a^r\) |
| Chebyshev | Finite variance | \(P(|X-\mu|\geq t)\leq Var(X)/t^2\) |
| Chernoff | Usually sum of independent Bernoulli variables or corresponding conditions | Exponentially decaying tail bound |
| Hoeffding | Independent variables bounded in a specified interval | Concentration bound around expectation |

### 10.1. Markov does not need independence

If X is a sum of dependent indicators, we can still compute the expectation by linearity and then apply Markov. Independence between indicators is not needed.

For example, the number of colliding pairs in a hash table: compute the total expectation via pairwise probabilities, then use Markov to bound the probability that the number of pairs exceeds a threshold.

### 10.2. Chernoff cannot be substituted just by saying "the variables are nearly independent"

Standard Chernoff forms generally require mutual independence or explicitly stated special dependence assumptions. Pairwise independence is in general not sufficient to use every Chernoff bound.

If only expectation is known, Markov is the safe choice. If variance is known, Chebyshev may be better. If there is a sum of independent bounded variables, Chernoff or Hoeffding usually gives a stronger bound.

### 10.3. Markov may be the only provable bound

In a general analysis, we may only know the expectation of cost without knowing the variance or distribution. Then Markov gives a valid result without requiring extra assumptions.

A loose but correct bound can be more useful than a strong bound derived from an assumption that does not hold for the algorithm.

## 11. Common mistakes

**Applying Markov to a variable that can be negative.** The basic condition is that X is almost surely non-negative. If X can be negative, consider \(|X|\) or the positive part \(X_+=\max(X,0)\), depending on the event to bound.

**Using threshold a = 0.** The formula requires a > 0.

**Forgetting the finite expectation condition.** If expectation is infinite, the bound gives no useful information.

**Writing \(P(X\geq a)\leq E[X]/a\) without defining X.** One must state whether X measures time, number of steps, number of errors, or which resource, and over which source of randomness the probability is taken.

**Using a bound greater than 1 without simplifying.** One can use \(\min(1,E[X]/a)\).

**Inferring worst-case from expectation.** Markov only bounds the exceedance probability; it does not completely eliminate slow runs.

**Inferring high-probability of the same order as expectation.** Markov requires a threshold larger than expectation by a factor of 1/δ to get error probability δ.

**Mistaking independence as a condition of Markov.** Markov does not require independence; it only needs the sum variable X to be non-negative and have finite expectation.

**Using Markov to bound joint probabilities by multiplying marginal probabilities.** Multiplying probabilities requires independence; otherwise, use the union bound or an appropriate dependence model.

**Ignoring units.** Expectation and threshold must be the same quantity and in the same units.

**Using Chebyshev without having variance.** Chebyshev is Markov applied to the squared deviation, so it requires finite variance.

**Using Chernoff merely because variables are pairwise independent.** Check the exact assumptions of the Chernoff version being applied.

## 12. Procedure for applying Markov's inequality

When needing to convert an expectation bound into a probability bound, carry out:

1. **Define the random variable X:** specify the cost or count quantity being measured.
2. **Check non-negativity:** confirm X ≥ 0 almost surely.
3. **Check expectation:** prove or use a finite bound \(E[X]\leq\mu\).
4. **Identify the source of randomness:** input, pivot, hash, sampling, or task assignment.
5. **Choose threshold a > 0:** the threshold must have the same units as X.
6. **Apply Markov:** \(P(X\geq a)\leq\mu/a\).
7. **Cap probability:** if needed, take the min with 1.
8. **Choose threshold by δ:** set \(a=\mu/\delta\) to get exceedance probability at most δ.
9. **Interpret correctly:** state a probability, do not turn it into worst-case.
10. **Assess looseness:** check whether variance, higher moments, or independence are available to use a stronger bound.
11. **Include all necessary costs:** if X is running time, ensure it includes the operations that need to be measured.
12. **State limitations:** conclude only within the model and assumptions used.

### 12.1. Solution presentation template

A concise solution can be written:

- Let T be the number of steps of the algorithm; T is non-negative.
- It has been proved that \(\mathbb E[T]\leq g(n)\).
- For threshold a > 0, applying Markov gives:
  \[
  P(T\geq a)\leq\frac{\mathbb E[T]}a
  \leq\frac{g(n)}a
  \]
- If we choose \(a=g(n)/\delta\), the exceedance probability is at most δ.
- Conclude that this is a probabilistic guarantee over the stated source of randomness, not a worst-case bound.

## 13. Self-check exercises

**Exercise 1.** State Markov's inequality and name the two main conditions on the random variable X.

**Exercise 2.** If \(E[X]=12\), bound \(P(X\geq60)\).

**Exercise 3.** An algorithm has expected running time at most 40 ms. Use Markov to bound the probability that running time is at least 400 ms.

**Exercise 4.** To keep the probability that X exceeds the threshold at most 0.02, choose the threshold in terms of expectation μ.

**Exercise 5.** Let X equal a with probability p and 0 with probability 1−p. Prove Markov achieves equality at threshold a.

**Exercise 6.** Why cannot Markov be applied directly to a random variable that can be negative?

**Exercise 7.** An algorithm has \(E[T_n]\leq 5n\log n\). Bound the probability \(T_n\geq n^2\).

**Exercise 8.** A non-negative error count has expectation 0.1. Bound the probability of having at least one error if X is an integer number of errors.

**Exercise 9.** Why does Markov not require component indicators to be independent?

**Exercise 10.** If finite variance is known, which inequality can be derived by applying Markov to the squared deviation?

**Exercise 11.** A system has p workers, each with non-negative load of expectation at most μ. Use Markov and the union bound to bound the probability that some worker has load at least a.

**Exercise 12.** Why does O(f(n)) expectation not automatically imply an O(f(n)) bound with probability \(1-n^{-3}\) via Markov?

### Suggested answers

1. For X ≥ 0 almost surely, \(E[X]<\infty\), and a > 0: \(P(X\geq a)\leq E[X]/a\).
2. \(P(X\geq60)\leq12/60=0.2\).
3. \(P(T\geq400)\leq40/400=0.1\), at most 10%.
4. Choose \(a=\mu/0.02=50\mu\), then the exceedance probability is at most 0.02.
5. \(E[X]=ap\) and \(P(X\geq a)=p=E[X]/a\).
6. The proof step uses \(X\geq aI_{\{X\geq a\}}\). If X can be negative, this inequality no longer holds on all outcomes.
7. \(P(T_n\geq n^2)\leq5n\log n/n^2=5\log n/n\).
8. \(P(X\geq1)\leq E[X]/1=0.1\).
9. Markov applies to the non-negative sum X; it only needs the expectation of the sum. The expectation of a sum can be computed by linearity without needing independence.
10. Chebyshev: \(P(|X-\mu|\geq t)\leq Var(X)/t^2\).
11. \(P(\exists j:L_j\geq a)\leq\sum_jP(L_j\geq a)\leq p\mu/a\).
12. Setting δ = n⁻³ makes Markov require a threshold of order \(n^3 f(n)\), not just f(n). Additional distributional information is needed for a stronger tail bound.

## Conclusion

Markov's inequality for a non-negative random variable with finite expectation:

\[
P(X\geq a)\leq\frac{\mathbb E[X]}a,\qquad a>0
\]

The proof relies on the indicator variable of the exceedance event being bounded by X/a. The inequality does not require independence, can achieve equality, and is a general tool for turning an expectation bound into a probability bound.

In algorithm analysis, Markov can bound the probability that running time, number of comparisons, number of errors, number of collisions, or memory exceeds a threshold. However, the bound is often loose: if only O(f(n)) expectation is known, to get failure probability δ, the Markov threshold typically has to increase to O(f(n)/δ). To get a high-probability guarantee closer to the expectation, additional information is needed such as variance, higher moments, independence, or an appropriate dependence structure. Always state the variable, threshold, source of randomness, and conditions before drawing conclusions.
