# Bounding time for one operation versus an entire sequence

In randomized algorithm analysis, an individual operation may run fast with very high probability, but that alone is not enough to conclude that every operation in a sequence runs fast with the same probability. As the number of operations grows, the chance of encountering at least one rare case also grows. Therefore, one must distinguish a **probabilistic bound for one operation** from a **simultaneous probabilistic guarantee for an entire sequence**.

Suppose the \(i\)-th operation has random cost \(C_i\). If:

\[
\Pr(C_i>b_i)\leq\delta_i,
\]

then operation \(i\) exceeds threshold \(b_i\) with probability at most \(\delta_i\). For a sequence of \(m\) operations, the union bound gives:

\[
\boxed{
\Pr(\exists i\leq m:C_i>b_i)
\leq\sum_{i=1}^{m}\delta_i.
}
\]

Therefore, to guarantee that all operations stay within their thresholds with probability at least \(1-\delta\), one must allocate error budgets so that the sum of the \(\delta_i\) does not exceed \(\delta\). If using the same budget for every operation, a simple choice is \(\delta_i=\delta/m\).

Total time analysis also has another aspect: the expectation of a sum equals the sum of expectations without needing an independence assumption. However, to get a strong concentration bound for the sum, additional information on independence, bounds, or dependence structure is usually required. This lesson presents how to separate guarantee levels, sum error probabilities properly, and apply them to fixed, adaptive, or random-length operation sequences.

This lesson belongs to the **Probabilistic Bounds** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. The focus here is the difference between a local probabilistic statement and a global guarantee for an entire execution sequence.

## 1. Cost model of a sequence of operations

Consider an algorithm executing at most \(m\) operations:

\[
\sigma_1,\sigma_2,\ldots,\sigma_m.
\]

Let \(C_i\) be the actual cost of the \(i\)-th operation. Cost can be measured in:

- Number of comparisons or assignments.
- Number of data structure accesses.
- Number of CPU steps.
- Number of block reads/writes.
- Running time in an empirical model.

The total cost of the sequence is:

\[
T_m=\sum_{i=1}^{m}C_i.
\]

The maximum cost of an operation in the sequence is:

\[
M_m=\max_{1\leq i\leq m}C_i.
\]

The two quantities answer two different questions:

- \(M_m\) tells us the most expensive operation in the sequence.
- \(T_m\) tells us how much work the entire sequence consumed.

If every operation has cost at most \(b\), then:

\[
T_m\leq mb.
\]

However, if only the expected cost of each operation is known, one cannot automatically infer a certain bound for an individual run. Appropriate probabilistic tools must be used.

## 2. Bound for a single operation

A probabilistic statement for one operation has the form:

\[
\Pr(C_i\leq b_i)\geq1-\delta_i.
\]

Equivalently:

\[
\Pr(C_i>b_i)\leq\delta_i.
\]

Here:

- \(b_i\) is the cost threshold.
- \(\delta_i\) is the probability that the operation exceeds the threshold.
- \(1-\delta_i\) is the probability that the operation stays within the threshold.

If \(b_i=O(f(n))\) and \(\delta_i=n^{-c}\), we can say the \(i\)-th operation has cost \(O(f(n))\) with probability at least \(1-n^{-c}\), in the terminology "with high probability."

This statement speaks only about the operation under consideration. It does not automatically state that every other operation in the program also satisfies the same limit.

If operations have different distributions, each operation may need its own threshold \(b_i\) and error budget \(\delta_i\).

## 3. Bound for the whole sequence is a simultaneous statement

For \(m\) operations, the statement "every operation is fast" has the form:

\[
\Pr\left(
\forall i\in\{1,\ldots,m\},\ C_i\leq b_i
\right)\geq1-\delta.
\]

This is a simultaneous guarantee. It is stronger than the individual statement:

\[
\Pr(C_i\leq b_i)\geq1-\delta
\]

for each \(i\), because the simultaneous statement requires all conditions to hold in the same run.

The bad event of operation \(i\) is:

\[
E_i=\{C_i>b_i\}.
\]

The event that at least one operation exceeds the threshold is:

\[
E=\bigcup_{i=1}^{m}E_i.
\]

Therefore:

\[
\Pr(\text{all operations meet threshold})
=1-\Pr(E).
\]

To bound the probability of \(E\), we need to consider all operations in the sequence.

## 4. Union bound

For any events \(E_1,\ldots,E_m\), the union bound gives:

\[
\boxed{
\Pr\left(\bigcup_{i=1}^{m}E_i\right)
\leq\sum_{i=1}^{m}\Pr(E_i).
}
\]

The events do not need to be independent. They can be completely dependent on one another.

Applying to threshold-exceeding operation events:

\[
\Pr(\exists i:C_i>b_i)
\leq\sum_{i=1}^{m}\Pr(C_i>b_i).
\]

If each operation has error bound \(\delta_i\):

\[
\boxed{
\Pr(\exists i:C_i>b_i)
\leq\sum_{i=1}^{m}\delta_i.
}
\]

It follows that:

\[
\boxed{
\Pr(\forall i:C_i\leq b_i)
\geq1-\sum_{i=1}^{m}\delta_i.
}
\]

This is how a collection of local bounds is turned into a global guarantee.

## 5. Why might a per-operation bound not be enough?

Suppose there are \(m=100\) operations. Each individual operation exceeds the threshold with probability at most:

\[
\delta_i=0.01.
\]

Each operation meets the threshold with probability at least 99%. But the union bound only gives:

\[
\Pr(\text{at least one operation exceeds threshold})
\leq100\cdot0.01=1.
\]

This bound provides no positive guarantee for the probability that all operations meet the threshold.

If the bad events are independent and have probability exactly 0.01, the probability that all operations are good is:

\[
(1-0.01)^{100}\approx0.366.
\]

Thus, even though each operation has a 99% chance of being good, the probability that all 100 operations are good is only about 36.6% in this independent example.

The difference arises because there are many opportunities for a rare event to happen. As the number of operations grows, one must shrink the per-operation error budget or use additional probabilistic structure to analyze the entire sequence.

## 6. Error-budget allocation

Suppose the goal is:

\[
\Pr(\exists i:C_i>b_i)\leq\delta.
\]

A simple way is to split the budget evenly:

\[
\delta_i=\frac{\delta}{m}.
\]

If each operation satisfies:

\[
\Pr(C_i>b_i)\leq\frac{\delta}{m},
\]

then:

\[
\Pr(\exists i:C_i>b_i)
\leq\sum_{i=1}^{m}\frac{\delta}{m}
=\delta.
\]

Therefore:

\[
\boxed{
\Pr(\forall i:C_i\leq b_i)\geq1-\delta.
}
\]

This is a common error-allocation rule in randomized algorithm proofs.

Splitting evenly is not mandatory. One can choose different \(\delta_i\) as long as:

\[
\sum_{i=1}^{m}\delta_i\leq\delta.
\]

For example, critical or high-cost operations can be allocated a smaller error budget. Cheap or low-impact operations can be allocated a larger budget, depending on design goals.

## 7. Error allocation when operation count depends on input size

In asymptotic analysis, the number of operations is often a function of input size:

\[
m=m(n).
\]

Suppose:

\[
m(n)\leq n^d
\]

for a constant \(d>0\). We want the whole sequence to have error probability at most:

\[
\delta(n)=n^{-c}.
\]

Splitting the budget evenly across at most \(n^d\) operations:

\[
\delta_i=n^{-(c+d)}.
\]

Then:

\[
\sum_{i=1}^{m(n)}\delta_i
\leq n^d n^{-(c+d)}
=n^{-c}.
\]

Therefore, if each operation has error bound \(n^{-(c+d)}\), the entire sequence has error bound \(n^{-c}\).

### Example

Suppose an algorithm performs at most \(n^3\) operations and wants the probability of any operation exceeding the threshold to be at most \(n^{-2}\). One can require each operation to have exceedance probability at most:

\[
\delta_i=n^{-5}.
\]

Then:

\[
\Pr(\text{some operation exceeds threshold})
\leq n^3\cdot n^{-5}
=n^{-2}.
\]

If we only prove each operation has error probability \(n^{-2}\), we only obtain a bound of \(n\), which is completely insufficient for the global goal.

## 8. High-probability bounds for one operation and for the entire sequence

In algorithms, the phrase "with high probability" usually means failure probability decays polynomially in input size:

\[
\Pr(\text{statement fails})\leq n^{-c}
\]

for a constant \(c>0\).

If an operation has:

\[
\Pr(C_i>af(n))\leq n^{-c},
\]

then that operation has cost \(O(f(n))\) with high probability.

If there are \(m(n)\leq n^d\) operations and we want the whole sequence to achieve the bound with probability \(1-n^{-c_0}\), a sufficient way is to prove:

\[
\Pr(C_i>af(n))
\leq n^{-(c_0+d)}
\]

for all \(i\).

Then:

\[
\Pr(\exists i:C_i>af(n))
\leq n^{-c_0}.
\]

If every operation is at most \(af(n)\), the total time does not exceed:

\[
T_m\leq ma f(n).
\]

With \(m(n)\leq n^d\), we obtain:

\[
\boxed{
T_m=O(n^d f(n))
\quad\text{with probability at least }1-n^{-c_0}.
}
\]

This is one way to derive a total-time bound from per-operation bounds.

## 9. Distinguishing bounds for one operation, the maximum, and the sum

Three quantities are often confused:

**Per-operation bound**

\[
\Pr(C_i>b_i)\leq\delta_i.
\]

**Bound for the most expensive operation**

\[
\Pr\left(\max_i C_i>\max_i b_i\right)
\leq\sum_i\delta_i.
\]

If the thresholds are equal \(b_i=b\), the expression simplifies to:

\[
\Pr(M_m>b)\leq\sum_i\delta_i.
\]

**Bound for total cost**

\[
T_m=\sum_i C_i.
\]

If all \(C_i\leq b_i\), then:

\[
T_m\leq\sum_i b_i.
\]

Thus, the same union bound lets us bound the sum by bounding each component simultaneously. However, the bound on the sum can be improved if more is known about expectation, variance, or independence among costs.

## 10. Expectation of a sum does not need independence

Suppose each cost \(C_i\) has finite expectation. Total time:

\[
T_m=\sum_{i=1}^{m}C_i.
\]

Linearity of expectation gives:

\[
\boxed{
\mathbb E[T_m]
=\sum_{i=1}^{m}\mathbb E[C_i].
}
\]

This equality holds even if the \(C_i\) depend on one another.

If:

\[
\mathbb E[C_i]\leq\mu_i,
\]

then:

\[
\mathbb E[T_m]\leq\sum_{i=1}^{m}\mu_i.
\]

If every operation has expectation at most \(\mu\):

\[
\mathbb E[T_m]\leq m\mu.
\]

This differs from a high-probability bound. An expectation bound does not automatically say that total time is always close to the expected value in an individual run.

## 11. Using Markov to turn an expectation bound into a probability bound

For a non-negative random variable \(X\), Markov's inequality gives:

\[
\Pr(X\geq a)\leq\frac{\mathbb E[X]}a
\]

for \(a>0\).

Applying to total time \(T_m\):

\[
\Pr\left(
T_m\geq\frac{\mathbb E[T_m]}{\delta}
\right)\leq\delta.
\]

If:

\[
\mathbb E[T_m]\leq M,
\]

then:

\[
\boxed{
\Pr(T_m\geq M/\delta)\leq\delta.
}
\]

Markov does not require independence between operations. However, the bound is often quite loose. If \(\delta=n^{-c}\), the threshold can be larger than the expectation by a factor of \(n^c\).

Therefore, Markov is a general tool to obtain a probability bound from expectation; to get a stronger concentration bound, additional assumptions or distribution information are needed.

## 12. Example: expectation of sum and Markov bound

Suppose an algorithm has \(m=n^2\) operations and:

\[
\mathbb E[C_i]\leq5.
\]

Without needing independence, we have:

\[
\mathbb E[T_m]\leq5n^2.
\]

To keep the probability that total time exceeds the threshold at most \(0.01\), Markov gives:

\[
\Pr(T_m\geq500n^2)\leq0.01.
\]

Conclusion: total time does not exceed \(500n^2\) with probability at least 99%, by Markov's bound.

This is a valid bound, though with a rather large factor. If the costs are independent, have small variance, or are bounded, concentration inequalities can give a sharper bound.

## 13. When is independence needed?

The union bound does not need independence. Linearity of expectation also does not need independence.

Independence is usually used to prove concentration bounds for sums, such as Chernoff or Hoeffding. These tools exploit the fact that random variables do not conspire in a way that makes the sum fluctuate too wildly.

For bad events \(E_i\):

- If independent, the probability that all are good can be computed as the product of good probabilities.
- If dependent, that product is generally wrong.
- Regardless of how they depend, the union bound still holds.

One should not add an independence assumption simply because one wants to use a familiar formula. That assumption must be proved from how the algorithm generates randomness and updates state.

## 14. Comparing the union bound with exact probability under independence

Suppose the bad events are independent and:

\[
\Pr(E_i)=\delta_i.
\]

Then the probability of no error:

\[
\Pr\left(\bigcap_i E_i^c\right)
=\prod_{i=1}^{m}(1-\delta_i).
\]

The probability of at least one error:

\[
\boxed{
\Pr\left(\bigcup_iE_i\right)
=1-\prod_{i=1}^{m}(1-\delta_i).
}
\]

The union bound gives:

\[
1-\prod_i(1-\delta_i)\leq\sum_i\delta_i.
\]

This is a simple upper bound, which may not be tight.

If every \(\delta_i=\delta_0\), the probability of at least one error is:

\[
1-(1-\delta_0)^m.
\]

For small \(\delta_0\) and moderate \(m\delta_0\):

\[
1-(1-\delta_0)^m\approx m\delta_0.
\]

This approximation explains the intuition that the total error budget grows roughly linearly with the number of operations when the per-operation error probability is small.

## 15. Dependence can make the union bound loose or tight

Consider two cases:

**Case of completely overlapping errors.** If:

\[
E_1=E_2=\cdots=E_m
\]

and each event has probability \(\delta\), then the probability of at least one error is only \(\delta\), not \(m\delta\). The union bound remains valid but can be loose.

**Case of nearly disjoint errors.** If rare events overlap very little, the union probability can be close to the sum of individual probabilities. Then the union bound can be quite sharp.

Therefore, dependence does not invalidate the union bound. It only affects the tightness of the bound. If the dependence structure is known, additional tools such as Bonferroni inequalities, event partitioning, or martingales can be used.

## 16. History-adaptive operations

In many algorithms, the next operation depends on previous random outcomes. For example:

- A search chooses the next branch based on observed data.
- A retry algorithm eliminates failed candidates.
- A scheduler picks work based on queue state.
- A hash structure changes positions or size after a collision.

Then \(C_i\) can depend on the entire history before operation \(i\). One should not assume the costs are independent.

We can define \(H_{i-1}\) as the random history before the \(i\)-th operation. If we prove a conditional bound:

\[
\Pr(C_i>b_i\mid H_{i-1})\leq\delta_i
\]

for all valid histories (or almost surely), then taking expectations on both sides gives:

\[
\Pr(C_i>b_i)\leq\delta_i.
\]

Then applying the union bound:

\[
\Pr(\exists i:C_i>b_i)\leq\sum_i\delta_i.
\]

This is how adaptive operations are handled without assuming independence.

## 17. Conditional bounds must hold after every relevant history

A statement like:

\[
\Pr(C_i>b_i)\leq\delta_i
\]

is only a marginal bound. It suffices for the union bound if it has been proved under the true distribution of the entire algorithm.

However, if we want to use an iterative argument after each state, a conditional bound is usually stronger and safer:

\[
\Pr(C_i>b_i\mid H_{i-1})\leq\delta_i.
\]

This condition must hold for every possible history, not just an average history or a favorable state.

For example, the collision probability of a hash operation may be small when the table is sparse, but increase sharply when the table is nearly full. A bound computed at the initial state does not necessarily remain valid after many insertions.

## 18. Random number of operations

Not every algorithm executes exactly \(m\) operations. The number of operations may be a random variable \(N_{\mathrm{ops}}\), such as an algorithm stopping when a solution is found.

If we know for sure:

\[
N_{\mathrm{ops}}\leq M,
\]

we can apply the union bound over at most \(M\) operation slots, treating the event at an unexecuted slot as empty.

If there is no hard bound but the operation count is a stopping time, one must carefully handle whether the \(i\)-th operation is executed.

Suppose before each step we know whether that step will be started, and for every history before step \(i\):

\[
\Pr(\text{step }i\text{ is bad}\mid H_{i-1},
\text{ step }i\text{ is executed})
\leq\delta.
\]

Then:

\[
\Pr(\text{step }i\text{ is executed and bad})
\leq\delta\Pr(N_{\mathrm{ops}}\geq i).
\]

Summing over \(i\):

\[
\Pr(\text{at least one bad step})
\leq
\delta\sum_{i\geq1}\Pr(N_{\mathrm{ops}}\geq i).
\]

For a non-negative integer step count:

\[
\sum_{i\geq1}\Pr(N_{\mathrm{ops}}\geq i)
=\mathbb E[N_{\mathrm{ops}}].
\]

Therefore, under the predictability condition stated above:

\[
\boxed{
\Pr(\text{a bad step occurs})
\leq\delta\,\mathbb E[N_{\mathrm{ops}}].
}
\]

If the number of operations does not have finite expectation, this bound is not useful. In practice, one can set a limit \(M\) and use \(M\delta\), or prove another bound for the step count.

## 19. Example: retry loop

Suppose an algorithm performs at most \(m\) attempts. Each attempt can have an unusually high cost, such as exceeding \(b\), with conditional probability at most \(\delta_0\) after every prior history.

We do not need to assume the attempts are independent. For each \(i\):

\[
\Pr(E_i)\leq\delta_0.
\]

The union bound gives:

\[
\Pr(\text{some attempt exceeds }b)
\leq m\delta_0.
\]

If we want the probability of any attempt exceeding the threshold to be at most \(\delta\), choose:

\[
\delta_0\leq\frac{\delta}{m}.
\]

If attempts have error probabilities changing with history, use separate \(\delta_i\) for each step and require:

\[
\sum_{i=1}^{m}\delta_i\leq\delta.
\]

## 20. Example: randomized operations on a hash table

Suppose an algorithm performs \(m\) insertions into a hash table. Each insertion has cost \(C_i\), depending on the number of probes or comparisons.

If for every state before operation \(i\), we prove:

\[
\Pr(C_i>c\log n\mid H_{i-1})
\leq n^{-5},
\]

and the number of operations does not exceed \(n^3\), then:

\[
\Pr(\exists i:C_i>c\log n)
\leq n^3n^{-5}
=n^{-2}.
\]

Thus with probability at least \(1-n^{-2}\), every insertion has cost at most \(c\log n\). The total cost of \(n^3\) insertions then does not exceed:

\[
O(n^3\log n).
\]

The crucial condition is that the conditional bound must still hold as the table changes after each insertion. If it was only proved for an initial random table, we do not yet have a guarantee for the entire update sequence.

## 21. Using Markov for each operation and then combining

Suppose each operation has non-negative cost and:

\[
\mathbb E[C_i]\leq\mu_i.
\]

Markov gives:

\[
\Pr(C_i>\mu_i/\delta_i)\leq\delta_i.
\]

If we allocate:

\[
\sum_i\delta_i\leq\delta,
\]

then with probability at least \(1-\delta\), simultaneously:

\[
C_i\leq\frac{\mu_i}{\delta_i}
\quad\text{for all }i.
\]

Therefore:

\[
\boxed{
T_m\leq\sum_{i=1}^{m}\frac{\mu_i}{\delta_i}
\quad\text{with probability at least }1-\delta.
}
\]

If splitting evenly \(\delta_i=\delta/m\), we obtain:

\[
T_m\leq\frac m\delta\sum_i\mu_i
\]

with probability at least \(1-\delta\). This bound is usually weaker than applying Markov directly to the sum:

\[
\Pr\left(T_m>\frac{\sum_i\mu_i}{\delta}\right)
\leq\delta.
\]

The reason is that direct Markov only needs to bound the expectation of the sum, whereas per-operation Markov plus the union bound imposes an individual threshold on each component.

## 22. Using Chernoff for a sum of independent Bernoulli variables

In some algorithms, cost can be expressed by the number of events occurring, such as the number of collisions, retries, or times an element is chosen.

Suppose \(X_1,\ldots,X_m\) are independent Bernoulli variables, with:

\[
\Pr(X_i=1)=p_i.
\]

Let:

\[
X=\sum_{i=1}^{m}X_i,
\qquad
\mu=\mathbb E[X]=\sum_i p_i.
\]

For \(\varepsilon>0\), one form of the Chernoff bound is:

\[
\Pr(X\geq(1+\varepsilon)\mu)
\leq
\left(
\frac{e^\varepsilon}{(1+\varepsilon)^{1+\varepsilon}}
\right)^\mu.
\]

For \(0<\varepsilon\leq1\), there is the simple bound:

\[
\boxed{
\Pr(X\geq(1+\varepsilon)\mu)
\leq e^{-\varepsilon^2\mu/3}.
}
\]

Chernoff can give a better bound on the sum than the union bound if the Bernoulli variables are independent and we care about the total error count, rather than requiring every operation to be good.

One must not use this formula for arbitrarily dependent variables. When operations are adaptive, a Chernoff form for martingales or another tool with corresponding conditions may be needed.

## 23. Using Hoeffding for a sum of independent bounded costs

Suppose \(C_1,\ldots,C_m\) are independent and:

\[
a_i\leq C_i\leq b_i.
\]

Let:

\[
T_m=\sum_i C_i.
\]

Hoeffding's inequality gives:

\[
\boxed{
\Pr(T_m-\mathbb E[T_m]\geq t)
\leq
\exp\left(
-\frac{2t^2}{\sum_i(b_i-a_i)^2}
\right).
}
\]

This bound controls the sum directly. It does not require analyzing each operation exceeding a separate threshold.

If operations have the same value interval \([0,B]\), then:

\[
\Pr(T_m-\mathbb E[T_m]\geq t)
\leq
\exp\left(-\frac{2t^2}{mB^2}\right).
\]

To keep the deviation probability at most \(\delta\), one can choose:

\[
t\geq B\sqrt{\frac m2\ln\frac1\delta}.
\]

The independence and bounded-value conditions are essential. If costs are heavy-tailed or strongly dependent, a different inequality must be chosen.

## 24. Per-operation bounds do not always give the best bound for the sum

The union bound is a general way to guarantee that all operations meet their thresholds. However, sometimes the goal is only total time, without needing every operation to be fast.

For example, a few operations can be very expensive while the sum remains controlled by a concentration bound. In that case, forcing every operation below the same threshold may be too strong.

We should distinguish:

- If latency of every individual request needs limiting, maximum analysis or the union bound is suitable.
- If total throughput or total time of the whole batch is needed, sum analysis may be more suitable.
- If the probability that any operation exceeds a threshold needs limiting, use the union bound or direct maximum analysis.

Choose the quantity to guarantee before choosing the probabilistic tool.

## 25. An example comparing three proof approaches

Suppose there are \(m\) operations and:

\[
\mathbb E[C_i]\leq1.
\]

**Approach 1: using only per-operation expectation.**

\[
\mathbb E[T_m]\leq m.
\]

This is an expectation bound for the sum, not the probability that all operations are small.

**Approach 2: using Markov for the sum.**

\[
\Pr(T_m\geq m/\delta)\leq\delta.
\]

We get a probability bound for the sum, though the threshold grows with \(1/\delta\).

**Approach 3: using Markov for each operation.**

Choose \(\delta_i=\delta/m\):

\[
\Pr(C_i>m/\delta)\leq\delta/m.
\]

The union bound gives probability at least \(1-\delta\) that all operations do not exceed \(m/\delta\). Then:

\[
T_m\leq m^2/\delta.
\]

Approach 3 is much weaker for the sum, even though it also gives a bound on the maximum of each operation. If the goal is only the sum, Approach 2 or a stronger concentration bound should be used.

## 26. Bound for the maximum operation using tail distribution

If a common tail bound is known:

\[
\Pr(C_i>t)\leq g(t)
\]

for all \(i\), the union bound gives:

\[
\boxed{
\Pr(M_m>t)\leq m g(t).
}
\]

To keep the probability that the maximum exceeds \(t\) at most \(\delta\), it suffices to choose \(t\) such that:

\[
g(t)\leq\frac{\delta}{m}.
\]

For example, if:

\[
g(t)\leq e^{-\lambda t},
\]

then choose:

\[
t\geq\frac1\lambda\ln\frac m\delta.
\]

Then:

\[
\Pr(M_m>t)\leq\delta.
\]

The \(\ln m\) term appears due to having to guarantee \(m\) operations simultaneously. This is a form of correction for the number of opportunities for a bad event to occur.

## 27. Difference between average probability and guarantee for every input

A randomized algorithm may have the bound:

\[
\Pr(C_i>b)\leq\delta
\]

on average over the algorithm's random choices with a fixed input.

That is a guarantee over the algorithm's internal randomness.

If the input is also drawn from a distribution \(\mathcal D\), we may be examining:

\[
\Pr_{x\sim\mathcal D,\,R}(C_i(x,R)>b)\leq\delta.
\]

This statement averages over both input and randomness. It does not necessarily guarantee:

\[
\Pr_R(C_i(x,R)>b)\leq\delta
\]

for every input \(x\).

When analyzing the entire sequence, one must identify which source of randomness the probability is taken over and whether the bound holds for every input or only on average over an input distribution.

## 28. When inputs adapt to the algorithm

In some models, the next input or query is chosen after observing earlier random outcomes. This is a stronger environment than a fixed input.

A probability bound proved for a fixed input does not automatically apply to an adaptive input. For example, if an adversary observes earlier hash locations or pivot outcomes and then chooses the next key, the distribution of later operations can be altered.

To have a guarantee for an adaptive environment, one must prove a conditional bound given history:

\[
\Pr(E_i\mid H_{i-1})\leq\delta_i
\]

for every history the adversary can produce, or use an adversarial model and prove accordingly.

Then the union bound still turns conditional bounds into a whole-sequence bound. The difficulty lies in proving the local bound remains valid after every history, not in the union bound itself.

## 29. Using martingales when dependence is structured

A sequence of random variables can be dependent yet still have structure controlled through conditional expectations.

A martingale is a sequence \(Z_0,Z_1,\ldots,Z_m\) satisfying:

\[
\mathbb E[Z_i\mid H_{i-1}]=Z_{i-1}.
\]

Inequalities such as Azuma-Hoeffding can bound the probability that a martingale deviates from its initial value if the step increments are bounded.

In algorithm analysis:

- \(Z_i\) can be a normalized total cost or a progress quantity.
- The difference \(Z_i-Z_{i-1}\) expresses the fluctuation at step \(i\).
- If the differences have appropriate bounds, a tail bound for the sum can be derived even when the steps are not independent.

Not every sequence of dependent operations forms a martingale. One must define the history filtration and prove the conditional expectation equality before applying the theorem.

## 30. A probabilistic bound for an operation is not synonymous with amortized time

Amortized analysis and probabilistic analysis can appear together, yet measure different things.

Amortized analysis typically gives:

\[
\sum_i c_i\leq\sum_i\widehat c_i+\Phi(D_0)-\Phi(D_m).
\]

This is a relation for the total cost over every valid operation sequence, if the potential conditions are satisfied.

Probabilistic analysis typically gives:

\[
\Pr(T_m>b)\leq\delta.
\]

This is a probabilistic guarantee over random choices.

If the cost of each operation is both random and accounted for via amortization, we must clearly state which quantity's probability is being taken and prove whether the potential bound holds for every random outcome or only in expectation.

One must not call an expected bound a high-probability bound, or use a deterministic amortized proof to ignore an uncontrolled random event.

## 31. Pseudocode for controlling the error budget

~~~text
RUN-SEQUENCE(m, delta):
    for i = 1 to m:
        delta_i = delta / m
        result = RUN-OPERATION(i, delta_i)
        if result violates its allocated bound:
            report exceptional execution

    return results
~~~

The snippet only illustrates how error budgets are allocated in a proof. A practical algorithm cannot always ask an operation to accept a parameter \(\delta_i\); one may have to change the iteration count, threshold, sample size, or internal repetition count to achieve the allocated error bound.

If the \(i\)-th operation needs the bound:

\[
\Pr(C_i>b_i(\delta_i))\leq\delta_i,
\]

then choosing \(\delta_i\) affects the threshold \(b_i\). The corresponding thresholds must be summed to obtain the total bound:

\[
T_m\leq\sum_i b_i(\delta_i)
\]

on the event that all operations meet their thresholds.

## 32. Choosing a better budget allocation than equal splitting

Equal splitting \(\delta_i=\delta/m\) is easy to apply, though not always optimal.

Suppose the operation bound has the form:

\[
\Pr(C_i>b_i)\leq g_i(b_i),
\]

where \(g_i\) decreases as \(b_i\) increases. We want to choose \(b_i\) such that:

\[
\sum_i g_i(b_i)\leq\delta
\]

and the sum of thresholds:

\[
\sum_i b_i
\]

is minimized.

This is an error-budget allocation problem. Operations with heavy distribution tails may need larger thresholds or different error budgets. Cheap, tightly concentrated operations can be given smaller thresholds.

If the analytic costs of operations are identical, equal splitting is a simple choice. If they differ significantly, one can optimize according to the tail functions \(g_i\).

## 33. Example of uneven error allocation

Suppose a sequence has two groups:

- 10 heavy operations.
- 990 light operations.

The total error probability target is \(\delta=0.01\).

A possible allocation is:

\[
\delta_i=0.0005
\]

for each heavy operation and:

\[
\delta_i=\frac{0.005}{990}
\]

for each light operation.

Total budget:

\[
10(0.0005)+990\left(\frac{0.005}{990}\right)
=0.005+0.005=0.01.
\]

This allocation is only useful if the thresholds \(b_i(\delta_i)\) are computed accordingly. One cannot simply change the symbol \(\delta_i\) without proving each operation's tail bound.

## 34. Bound for an operation with multiple internal repetitions

A high-level operation may consist of many small trials. If the \(i\)-th high-level operation has at most \(r_i\) trials and each trial has error probability \(\epsilon_{ij}\), the probability of at least one failing trial does not exceed:

\[
\sum_{j=1}^{r_i}\epsilon_{ij}.
\]

This is the union bound inside a single operation. Then, if there are \(m\) high-level operations, the union bound can be applied again:

\[
\Pr(\text{error in any trial})
\leq
\sum_{i=1}^{m}\sum_{j=1}^{r_i}\epsilon_{ij}.
\]

One can combine all trials into a single list of events. The hierarchical structure simply helps organize the proof and allocate budgets modularly.

## 35. Expected time of the whole sequence and time with high probability

Two conclusions:

\[
\mathbb E[T_m]=O(f(n))
\]

and:

\[
\Pr(T_m=O(f(n)))\geq1-n^{-c}
\]

are not equivalent.

A random variable can have a small expectation while having a very low probability of taking an extremely large value. Conversely, a high-probability bound can overlook a rare event with huge cost, causing the expectation to rise sharply.

For example, the random variable \(X\) equals 1 with probability \(1-1/n\) and equals \(n^3\) with probability \(1/n\). Then:

\[
\Pr(X=1)=1-\frac1n,
\]

but:

\[
\mathbb E[X]
=1-\frac1n+n^2.
\]

With high probability \(X=1\), yet the expectation is of order \(n^2\). This is why one must state clearly which kind of guarantee is being proved.

## 36. Procedure for analyzing bounds for one operation and the whole sequence

When reading or designing a proof:

1. **Identify the operation unit:** is an operation a query, a loop iteration, an attempt, or an update step?
2. **Define the random variable:** what exact cost does \(C_i\) measure?
3. **Determine the target:** do we need to bound each \(C_i\), the maximum \(M_m\), or the total \(T_m\)?
4. **State the local error probability:** prove \(\Pr(C_i>b_i)\leq\delta_i\).
5. **Check uniformity:** does the bound hold for all indices and all prior histories?
6. **Count the operations:** determine whether \(m\) is fixed, bounded, or random.
7. **Allocate the budget:** choose \(\delta_i\) so that the sum does not exceed \(\delta\).
8. **Apply the union bound:** deduce the probability of any bad operation.
9. **Convert to the sum:** on the event that all operations are good, sum the thresholds \(b_i\).
10. **Consider expectation separately:** use linearity if the goal is \(\mathbb E[T_m]\).
11. **Examine concentration tools:** if there is independence, boundedness, or a martingale, consider Chernoff, Hoeffding, Azuma.
12. **Account for adaptive state:** if later steps depend on earlier steps, use conditional bounds.
13. **Keep input probability clear:** distinguish internal randomness from input distribution.
14. **Check auxiliary costs:** memory, I/O, verification, and synchronization can also have bad events.

## 37. Common mistakes

- **Inferring from a single operation to the whole sequence without summing error probabilities:** the union bound or another global proof is required.
- **Using the same \(\delta\) for every operation:** if there are \(m\) operations, total error can reach \(m\delta\).
- **Thinking the union bound requires independence:** the union bound holds even for dependent events.
- **Using the product of good probabilities when operations are dependent:** the product formula requires appropriate independence.
- **Confusing a maximum bound with a sum bound:** bounding \(M_m\) by \(b\) gives total \(mb\), not \(b\).
- **Confusing expectation with high probability:** \(\mathbb E[T]\) is not a bound for an individual run.
- **Using per-operation Markov and summing overly large thresholds:** if only the sum is needed, direct Markov on the sum may be better.
- **Applying Chernoff to arbitrarily dependent variables:** independence or a theorem for the corresponding dependence structure is needed.
- **Ignoring operation count growing with \(n\):** if \(m(n)\) is polynomial, the exponent of the local error budget must be increased.
- **Proving the upper bound only at the initial state:** adaptive operations need conditional bounds after valid histories.
- **Forgetting random operation counts:** a hard bound or handling of stopping times and expected step count is needed.
- **Not distinguishing per-input probability from average probability:** an average bound over an input distribution is not a bound for every input.
- **Ignoring rare but very large costs:** small probability does not mean small contribution to expectation.
- **Summing error budgets beyond the target:** one must verify \(\sum_i\delta_i\leq\delta\).

## 38. Self-check

**Question 1.** What form does a probability bound for a single operation have?

**Answer:** \(\Pr(C_i>b_i)\leq\delta_i\), equivalently the operation meets the threshold with probability at least \(1-\delta_i\).

**Question 2.** To ensure all operations among \(m\) operations meet their thresholds with probability at least \(1-\delta\), what is the sufficient condition by the union bound?

**Answer:** \(\sum_{i=1}^{m}\delta_i\leq\delta\).

**Question 3.** If the error budget is split evenly across \(m\) operations, each operation needs an error probability of at most what?

**Answer:** \(\delta/m\).

**Question 4.** Does the union bound require error events to be independent?

**Answer:** No. It holds under any dependence structure.

**Question 5.** Is independence needed for \(\mathbb E[\sum_i C_i]=\sum_i\mathbb E[C_i]\)?

**Answer:** No. Linearity of expectation does not require independence.

**Question 6.** When is Chernoff usually used to bound a sum?

**Answer:** When the sum consists of suitably independent random variables, typically Bernoulli variables or variables with value-range conditions.

**Question 7.** If each operation has error probability \(n^{-5}\) and there are at most \(n^3\) operations, the probability of at least one error does not exceed what by the union bound?

**Answer:** \(n^3n^{-5}=n^{-2}\).

**Question 8.** Why are conditional bounds useful for adaptive algorithms?

**Answer:** They ensure the probability bound still holds after every prior history, so they can be applied to operations depending on earlier random outcomes without assuming independence.

## Conclusion

A probability bound for one operation and a guarantee for an entire sequence are two different statements. If operation \(i\) exceeds the threshold with probability \(\delta_i\), the union bound gives that the probability of at least one bad operation does not exceed \(\sum_i\delta_i\), regardless of whether the operations are independent or dependent. Therefore, to keep the entire sequence's error probability at most \(\delta\), one must allocate a total error budget not exceeding \(\delta\), commonly using \(\delta/m\) per operation. The expectation of a sum always equals the sum of expectations when expectations are finite, without needing independence; meanwhile, strong concentration bounds such as Chernoff and Hoeffding require additional conditions. For adaptive operations, history-conditional bounds preserve guarantees across steps. A proper analysis must specify clearly whether it bounds one operation, the maximum operation, or total cost, while distinguishing expectation from high probability and per-input probability from average probability.
