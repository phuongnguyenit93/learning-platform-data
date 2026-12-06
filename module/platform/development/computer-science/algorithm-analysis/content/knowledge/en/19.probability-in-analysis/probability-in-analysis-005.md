# Conditional probability and the law of total expectation

*Chapter: Probability in Analysis*

In algorithm analysis, the cost of a run can depend on the input type, data structure state, outcome of a random choice, or events that have occurred earlier. Once such information is known, the probability distribution of the remainder may change. **Conditional probability** describes that change; **conditional expectation** describes the average cost in that known context.

The law of total expectation allows combining conditional cases into an overall expectation. If \(A_1,\ldots,A_r\) is a partition of the sample space, then:

\[
\boxed{
\mathbb E[X]=\sum_{i=1}^{r}\Pr(A_i)\mathbb E[X\mid A_i].
}
\]

We can split a run into cases of input type, pivot rank, memory state, or algorithm branch; compute the expected cost in each case; and then take a weighted average according to the probability of each case occurring. This is a core technique when setting up an expectation recurrence for a randomized algorithm.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability, while also combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Conditional probability and total expectation help model cost case by case instead of lumping every situation into an ungrounded average assumption.

## 1. Conditional probability

Given two events \(A\) and \(B\). If \(\Pr(B)>0\), the probability of \(A\) given that \(B\) has occurred is defined as:

\[
\boxed{
\Pr(A\mid B)=\frac{\Pr(A\cap B)}{\Pr(B)}.
}
\]

We consider only those outcomes belonging to \(B\), and then measure the fraction among them that also belong to \(A\).

For example, roll a fair die. Let:

- \(A\): the outcome is an even number.
- \(B\): the outcome is greater than 3.

We have:

\[
B=\{4,5,6\},\qquad A\cap B=\{4,6\}.
\]

Therefore:

\[
\Pr(A\mid B)=\frac{2/6}{3/6}=\frac23.
\]

Conditional probability is not the multiplication of two arbitrary probabilities. It changes the sample of outcomes under consideration based on the information \(B\).

## 2. Multiplication rule and Bayes' formula

From the definition of conditional probability:

\[
\boxed{\Pr(A\cap B)=\Pr(A\mid B)\Pr(B).}
\]

If \(\Pr(A)>0\), we also have:

\[
\Pr(A\cap B)=\Pr(B\mid A)\Pr(A).
\]

Equating the two expressions and dividing by \(\Pr(B)>0\), we obtain Bayes' formula:

\[
\boxed{
\Pr(A\mid B)=
\frac{\Pr(B\mid A)\Pr(A)}{\Pr(B)}.
}
\]

Bayes' formula allows reversing the conditioning direction: from the probability of observing \(B\) if \(A\) is true, we deduce the probability of \(A\) after observing \(B\).

In algorithm analysis, Bayes' formula can be useful when we observe a signal about cost and want to infer the likelihood that the algorithm is in a specific state. For example, we might care about the probability that a run used a bad pivot given that the measured time exceeded a threshold. To compute that probability, one needs a probabilistic model for the pivot state and corresponding cost.

## 3. Distinguishing joint probability and conditional probability

The following three quantities have different meanings:

| Quantity | Meaning |
|---|---|
| \(\Pr(A)\) | Probability of event \(A\) |
| \(\Pr(A\cap B)\) | Probability that both \(A\) and \(B\) occur together |
| \(\Pr(A\mid B)\) | Probability of \(A\) in cases where \(B\) is known to have occurred |

For example, if a pivot is chosen uniformly and event \(B\) is “the pivot lies in the first half of the array”, while \(A\) is “the pivot lies in a value region below a threshold”, then \(\Pr(A\mid B)\) considers only pivot positions in the first half. It cannot be replaced by \(\Pr(A)\) unless an appropriate independence condition holds.

A quick check is to rewrite the definition:

\[
\Pr(A\mid B)\Pr(B)=\Pr(A\cap B).
\]

If the quantities being used do not satisfy this relation, joint probability and conditional probability may have been confused.

## 4. Independence and conditioning

Two events \(A\) and \(B\) are independent if:

\[
\Pr(A\cap B)=\Pr(A)\Pr(B).
\]

When \(\Pr(B)>0\), this is equivalent to:

\[
\Pr(A\mid B)=\Pr(A).
\]

In other words, knowing that \(B\) occurred does not change the probability of \(A\).

In algorithms, one must not assume events are independent without justification. Examples:

- Two sample selections may be dependent if drawn without replacement.
- Collision indicator variables between pairs of keys may be dependent because they share keys.
- The sizes of the two subproblems in Quicksort are related to the rank of the same pivot.
- The state of a data structure after an operation depends on previous operations.

If independence is needed to apply a formula, that assumption must be stated and proven from the algorithm model or input model.

## 5. Conditional random variables

Given a discrete random variable \(X\) and an event \(B\) with positive probability. The distribution of \(X\) given \(B\) is described by:

\[
\boxed{
\Pr(X=x\mid B)=
\frac{\Pr(\{X=x\}\cap B)}{\Pr(B)}.
}
\]

This is the conditional PMF. The sum of probabilities over all possible values of \(X\) still equals 1:

\[
\sum_x\Pr(X=x\mid B)=1.
\]

For example, roll a fair die and learn that the outcome is greater than 3. Then the die outcome variable \(X\) has a conditional distribution uniform on \(\{4,5,6\}\), no longer uniform on \(\{1,2,3,4,5,6\}\).

In algorithm analysis, \(X\) can be the number of comparisons, number of writes, number of loop iterations, or total cost. Condition \(B\) can be that the input belongs to a certain class, the pivot has rank in an interval, or a processing branch is taken.

## 6. Conditional expectation

For a discrete random variable \(X\), the conditional expectation given event \(B\), when \(\Pr(B)>0\), is:

\[
\boxed{
\mathbb E[X\mid B]
=\sum_x x\Pr(X=x\mid B).
}
\]

This is the average of \(X\) in those cases where \(B\) occurs.

For example, roll a fair die and learn that the outcome is greater than 3. The expectation of the outcome is then:

\[
\begin{aligned}
\mathbb E[X\mid X>3]
&=4\cdot\frac13+5\cdot\frac13+6\cdot\frac13\\
&=5.
\end{aligned}
\]

The unconditional expectation is:

\[
\mathbb E[X]=\frac{1+2+3+4+5+6}{6}=3.5.
\]

The two values differ because we are averaging over two different sets of outcomes.

## 7. Law of total expectation

Suppose events \(A_1,\ldots,A_r\) form a partition of the sample space:

- They are pairwise disjoint: \(A_i\cap A_j=\varnothing\) when \(i\ne j\).
- Their union is the entire sample space:

\[
\bigcup_{i=1}^{r}A_i=\Omega.
\]

Then, for a random variable \(X\) with finite expectation:

\[
\boxed{
\mathbb E[X]=
\sum_{i=1}^{r}\Pr(A_i)\mathbb E[X\mid A_i].
}
\]

This is the **law of total expectation**.

We divide the sample space into non-overlapping, exhaustive cases. Within each case, we compute the separate expectation. The overall expectation is a weighted average, where the weight of case \(A_i\) is its probability \(\Pr(A_i)\).

## 8. Proof of the law of total expectation

For each value \(x\) of \(X\), the events:

\[
\{X=x\}\cap A_1,\ldots,\{X=x\}\cap A_r
\]

are pairwise disjoint and their union is \(\{X=x\}\). Therefore:

\[
\Pr(X=x)=
\sum_{i=1}^{r}\Pr(X=x,A_i).
\]

By the multiplication rule:

\[
\Pr(X=x,A_i)=\Pr(A_i)\Pr(X=x\mid A_i).
\]

Substituting:

\[
\Pr(X=x)=
\sum_{i=1}^{r}\Pr(A_i)\Pr(X=x\mid A_i).
\]

Multiplying both sides by \(x\), then summing over all values \(x\):

\[
\begin{aligned}
\mathbb E[X]
&=\sum_x x\Pr(X=x)\\
&=\sum_x x\sum_{i=1}^{r}
\Pr(A_i)\Pr(X=x\mid A_i)\\
&=\sum_{i=1}^{r}\Pr(A_i)
\sum_x x\Pr(X=x\mid A_i)\\
&=\sum_{i=1}^{r}\Pr(A_i)\mathbb E[X\mid A_i].
\end{aligned}
\]

We exchange the order of the two sums because the expectations exist and the sum can be manipulated validly. The result is precisely the law of total expectation.

## 9. Simple example: expectation across two types of cases

A program processes requests. With probability \(0.7\), a request is of the fast type and takes 2 ms on average. With probability \(0.3\), a request is of the slow type and takes 8 ms on average.

Let:

- \(F\): the request is of the fast type.
- \(S\): the request is of the slow type.
- \(C\): the processing time.

The two events \(F,S\) form a partition. Total expectation:

\[
\begin{aligned}
\mathbb E[C]
&=\Pr(F)\mathbb E[C\mid F]
+\Pr(S)\mathbb E[C\mid S]\\
&=0.7\cdot2+0.3\cdot8\\
&=3.8\text{ ms}.
\end{aligned}
\]

We must not take the simple average \((2+8)/2=5\) ms because the two types of requests do not have equal probability.

## 10. Partitioning by input type

In algorithm analysis, an input distribution can be partitioned into classes:

- Already ordered inputs.
- Nearly ordered inputs.
- Uniformly random inputs.
- Inputs with many duplicate elements.
- Adversarial or specially structured inputs.

Let \(A_i\) be the event that the input belongs to class \(i\), and \(C_n\) be the cost of the algorithm on an input of size \(n\). When the classes form a partition:

\[
\mathbb E[C_n]
=\sum_i\Pr(A_i)\mathbb E[C_n\mid A_i].
\]

For example, if a sorting algorithm takes linear time on already ordered inputs but quadratic time on reversed inputs, the expectation under an input distribution depends on the probability of each class. Expected time cannot be concluded solely from best-case and worst-case without knowing the probability weights.

## 11. Example: linear search when the key is known to be in one half of the array

Given an array of \(n\) distinct elements. The key is guaranteed to be in the array and its position is chosen uniformly from \(1\) to \(n\). Let \(X\) be the number of comparisons of left-to-right linear search. When the key is at position \(i\), \(X=i\).

Unconditional expectation:

\[
\mathbb E[X]=\frac1n\sum_{i=1}^{n}i=\frac{n+1}{2}.
\]

Suppose \(n=2r\) and we additionally know event \(A\): the key lies in the first half, i.e., positions 1 through \(r\). Then:

\[
\Pr(A)=\frac12.
\]

The conditional distribution of the position is uniform on \(\{1,\ldots,r\}\), so:

\[
\mathbb E[X\mid A]=\frac{r+1}{2}.
\]

For the event \(A^c\), the key lies in the second half, positions uniform on \(\{r+1,\ldots,2r\}\):

\[
\mathbb E[X\mid A^c]=\frac{3r+1}{2}.
\]

Applying the law of total expectation:

\[
\begin{aligned}
\mathbb E[X]
&=\frac12\cdot\frac{r+1}{2}
+\frac12\cdot\frac{3r+1}{2}\\
&=\frac{4r+2}{4}\\
&=r+\frac12\\
&=\frac{n+1}{2}.
\end{aligned}
\]

The result matches the direct calculation. Partitioning allows computing expectation using conditional position classes.

## 12. The tower law of expectation

If \(Y\) is a discrete random variable, we can partition the sample space according to the values of \(Y\). The law of total expectation becomes:

\[
\boxed{
\mathbb E[X]=
\sum_y\Pr(Y=y)\mathbb E[X\mid Y=y].
}
\]

The right-hand side is often written concisely:

\[
\boxed{\mathbb E[X]=\mathbb E[\mathbb E[X\mid Y]].}
\]

This is the **tower property** or law of iterated expectation. We can condition on an intermediate variable, compute the inner expectation given that variable, and then take the expectation again to return to the original expectation.

In randomized algorithms, \(Y\) can be the rank of the pivot, the size of a subproblem, the type of branch chosen, or the state of a data structure after one step.

## 13. Central example: expected recurrence of randomized Quicksort

Consider Quicksort on \(n\) distinct keys. The algorithm chooses a pivot uniformly among the \(n\) keys, partitions, and recursively sorts both sides.

Let \(C_n\) be the number of comparisons of Quicksort. Let \(K\) be the number of elements smaller than the pivot. Because the pivot is chosen uniformly, \(K\) is uniformly distributed on:

\[
0,1,\ldots,n-1.
\]

Given \(K=k\):

- Partitioning uses \(n-1\) comparisons in the standard model.
- The left subproblem has \(k\) elements.
- The right subproblem has \(n-1-k\) elements.

Therefore:

\[
\mathbb E[C_n\mid K=k]
=n-1+\mathbb E[C_k]+\mathbb E[C_{n-1-k}].
\]

Set \(T(n)=\mathbb E[C_n]\); applying total expectation over the values of \(K\):

\[
\begin{aligned}
T(n)
&=\sum_{k=0}^{n-1}\Pr(K=k)\mathbb E[C_n\mid K=k]\\
&=\frac1n\sum_{k=0}^{n-1}
\left(n-1+T(k)+T(n-1-k)\right).
\end{aligned}
\]

Simplifying:

\[
T(n)=n-1+\frac1n
\sum_{k=0}^{n-1}\left(T(k)+T(n-1-k)\right).
\]

The two sums have the same terms after reindexing, so:

\[
\boxed{
T(n)=n-1+\frac2n\sum_{k=0}^{n-1}T(k).
}
\]

Initial conditions:

\[
T(0)=T(1)=0.
\]

This recurrence is constructed directly by conditioning on the pivot rank. It is not necessary to assume the costs of the two subproblems are independent to add expectations; linearity of expectation is enough.

## 14. Why must we condition on the pivot rank?

If one simply writes:

\[
T(n)=T(n/2)+O(n),
\]

one has implicitly assumed the pivot always splits the array near the middle. Randomized QuickSort does not guarantee that on every run. The pivot rank can be any value from 0 to \(n-1\).

Conditioning on \(K=k\) accounts for every possibility:

- Pivot at the beginning: one subproblem is empty, the remaining subproblem has \(n-1\) elements.
- Pivot near the middle: the two subproblems have nearly equal sizes.
- Pivot at the end: symmetric to the pivot at the beginning.

Then, the probability \(1/n\) of each rank is used as the weight in the law of total expectation. This is the exact way to set up the recurrence instead of replacing a subproblem size with its average value and assuming the recurrence remains the same.

## 15. Conditional expectation given the input

For a randomized algorithm, let \(X\) be the input and \(R\) be the internal random bits. The cost has the form:

\[
C=C(X,R).
\]

When fixing the input \(X=x\), the expectation over internal choices is:

\[
\mathbb E_R[C(x,R)].
\]

If the input is also drawn from a distribution, we have:

\[
\mathbb E_{X,R}[C(X,R)]
=\mathbb E_X\left[\mathbb E_R[C(X,R)\mid X]\right].
\]

This is the tower law. We can:

1. Fix an input \(x\).
2. Analyze the expectation over internal random choices.
3. Average the result over the input distribution.

We must distinguish:

- A bound \(\mathbb E_R[C(x,R)]\le g(n)\) holding for every input \(x\) of size \(n\).
- A bound \(\mathbb E_{X,R}[C(X,R)]\le g(n)\) stating only the average over the chosen input distribution.

The first bound is stronger because it holds for every fixed input. The second bound can be dominated by common inputs and hide rare but expensive inputs.

## 16. Law of total variance

Besides expectation, we can decompose variance using an intermediate variable \(Y\):

\[
\boxed{
\operatorname{Var}(X)
=\mathbb E[\operatorname{Var}(X\mid Y)]
+\operatorname{Var}(\mathbb E[X\mid Y]).
}
\]

The two components mean:

- \(\mathbb E[\operatorname{Var}(X\mid Y)]\): the average variation within each group when \(Y\) is known.
- \(\operatorname{Var}(\mathbb E[X\mid Y])\): the variation between the expectations of different groups.

For example, if \(Y\) is the fast/slow input type and \(X\) is the running time, the total variance consists of the time variation within each type and the variation between the average times of the two types.

This formula is useful when expectation alone is not enough to describe cost stability. Two algorithms with the same expected time but different variances can produce very different latency experiences.

## 17. Conditions to check when using total expectation

Before applying the formula, check:

1. Do the cases cover the entire sample space?
2. Are the cases pairwise disjoint?
3. Has the probability of each case been determined accurately?
4. Do the conditional expectations exist and are they finite?
5. Does the cost variable have the same unit of measurement across all cases?
6. Does conditioning change the subproblem size or state as expected?

A partition must not omit any case. If events overlap, the same outcome may be counted multiple times. If a case is omitted, the sum of probability weights may be less than 1 and the formula no longer applies as written.

If \(\Pr(A_i)=0\), the conditional expression given \(A_i\) is undefined by the basic formula. In a finite partition, zero-probability cases can be omitted from the sum.

## 18. Do not replace the expectation of a function with the function of the expectation

In general:

\[
\mathbb E[f(X)]\ne f(\mathbb E[X]).
\]

For example, if \(X\) takes 0 and 2 with equal probability:

\[
\mathbb E[X]=1.
\]

With \(f(x)=x^2\):

\[
\mathbb E[X^2]=\frac12\cdot0^2+\frac12\cdot2^2=2,
\]

whereas:

\[
(\mathbb E[X])^2=1.
\]

In algorithm analysis, if the cost depends nonlinearly on the subproblem size, one cannot generally replace the random size with the expected size and then compute the cost. One must compute the expectation of the cost across each possible size:

\[
\mathbb E[f(K)]=\sum_k\Pr(K=k)f(k).
\]

This is precisely why the Quicksort recurrence requires summing over all pivot ranks.

## 19. Distinguishing the law of total expectation from linearity of expectation

These two properties are often used together but are not the same:

**Linearity of expectation:**

\[
\mathbb E[X+Y]=\mathbb E[X]+\mathbb E[Y].
\]

This property does not require \(X,Y\) to be independent.

**Law of total expectation:**

\[
\mathbb E[X]=\sum_i\Pr(A_i)\mathbb E[X\mid A_i].
\]

This formula splits the sample space into conditional cases.

In Quicksort, we use total expectation to split by pivot rank, and then use linearity of expectation to add the partitioning cost and the two subproblems. We do not need to prove the costs of the two subproblems are independent to perform that addition.

## 20. Example analysis by data structure state

Suppose a query operation has cost \(C\) depending on the state of a hash table:

- \(A_1\): the queried bucket has length 1.
- \(A_2\): the bucket has length from 2 to 4.
- \(A_3\): the bucket has length greater than 4.

If the classes form a partition and we know:

\[
\Pr(A_1)=0.6,\quad
\Pr(A_2)=0.3,\quad
\Pr(A_3)=0.1,
\]

with conditional expected costs of 1, 3, and 8 comparisons respectively, then:

\[
\begin{aligned}
\mathbb E[C]
&=0.6\cdot1+0.3\cdot3+0.1\cdot8\\
&=2.3.
\end{aligned}
\]

This is an illustrative model. In an actual hash table, bucket length probabilities depend on the hash function, number of keys, number of buckets, and collision-handling method. One must derive or measure those probabilities from the specific model rather than assuming them arbitrarily.

## 21. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Confusing \(\Pr(A\cap B)\) with \(\Pr(A\mid B)\) | One probability considers the entire sample, the other considers the conditioned sample | Use the definition and multiplication rule |
| Using Bayes' formula without the denominator | Posterior probability must be normalized | Compute \(\Pr(B)\) or the total probability sum |
| Cases do not form a partition | Outcomes may be double-counted or omitted | Check disjointness and that union equals \(\Omega\) |
| Taking an unweighted average | Cases may have different probabilities | Multiply conditional expectations by case probabilities |
| Assuming variables are independent to add expectations | Linearity of expectation does not need independence | Distinguish adding expectations from computing variance |
| Replacing a random size with the expected size | The cost function may be nonlinear | Compute \(\mathbb E[f(K)]\) value by value |
| Not stating the source of randomness | Unclear whether expectation is over input or random bits | State the events and sample space explicitly |
| Using a balanced recurrence for a random pivot | The pivot can have any rank | Condition on pivot rank and sum probabilities |
| Confusing expectation over input with expectation over algorithm | Two quantifications give different guarantees | Write \(\mathbb E_X\) and \(\mathbb E_R\) separately |
| Ignoring zero-probability cases | Conditional expectation may be undefined by basic formula | Omit zero-probability cases from a finite partition |

## 22. Workflow for conditional expectation analysis

When analyzing a randomized algorithm, perform these steps:

1. **Define the cost variable.** State clearly whether counting comparisons, writes, processing steps, or time.
2. **Identify the source of randomness.** Input, pivot, sampling, or other internal choices.
3. **Choose the conditioning variable.** Select a quantity that explains the cost structure, such as pivot rank or input type.
4. **List the values/cases.** Ensure they form a complete partition or distribution.
5. **Compute case probabilities.** Do not assume uniformity if the model does not justify it.
6. **Compute conditional expectations.** Determine subproblem sizes and cost in each case.
7. **Apply total expectation.** Take the probability-weighted sum.
8. **Use linearity of expectation.** Add cost components without requiring independence when unnecessary.
9. **Solve the recurrence or simplify the sum.** State initial conditions and parameters.
10. **State the guarantee clearly.** Expected over internal choices, over an input distribution, or worst-case.
11. **Check the model.** Cost units and distributional assumptions must match the algorithm.
12. **Verify with small examples.** Compute a few cases directly to check weights and indices.

## 23. Self-check exercises

### Exercise 1

Given \(\Pr(A)=0.4\), \(\Pr(B)=0.5\), \(\Pr(A\cap B)=0.2\). Compute \(\Pr(A\mid B)\).

**Answer:**

\[
\Pr(A\mid B)=\frac{0.2}{0.5}=0.4.
\]

### Exercise 2

An event \(A\) has probability 0.25. The expected cost when \(A\) occurs is 12; when \(A^c\) occurs it is 4. Compute the overall expected cost.

**Answer:**

\[
\mathbb E[C]=0.25\cdot12+0.75\cdot4=6.
\]

### Exercise 3

A fair die gives outcome \(X\). Compute \(\mathbb E[X\mid X>3]\).

**Answer:**

\[
\frac{4+5+6}{3}=5.
\]

### Exercise 4

In randomized Quicksort with \(n\) distinct keys, variable \(K\) is the number of keys smaller than the pivot. What is \(\Pr(K=k)\)?

**Answer:** The pivot can be any rank with probability \(1/n\), so \(\Pr(K=k)=1/n\) for \(k=0,\ldots,n-1\).

### Exercise 5

Why must we sum over all pivot ranks when computing the expected cost of Quicksort?

**Answer:** The sizes of the two subproblems depend on the pivot rank. Total expectation requires averaging the conditional cost for each rank weighted by the probability of that rank.

### Exercise 6

Do the costs of the two Quicksort subproblems need to be independent to write the expectation of their sum as the sum of their expectations?

**Answer:** No. Linearity of expectation holds even when variables are dependent.

### Exercise 7

If \(K\) is a random variable and the subproblem cost is \(K^2\), can we replace \(\mathbb E[K^2]\) with \((\mathbb E[K])^2\)?

**Answer:** Not in general. The general identity is \(\mathbb E[K^2]=\operatorname{Var}(K)+(\mathbb E[K])^2\), so the two values are equal only when the variance is 0.

## 24. Conclusion

Conditional probability describes the distribution after learning that an event occurred. Conditional expectation is the average cost in that case. When events form a partition, the law of total expectation combines the cases into an overall expectation:

\[
\mathbb E[X]=\sum_i\Pr(A_i)\mathbb E[X\mid A_i].
\]

In algorithm analysis, we often condition on input type, state, or the rank of a random choice. The Quicksort example illustrates how to use pivot rank as the conditioning variable to set up an accurate expectation recurrence. Be sure to define the sample space clearly, ensure cases form a partition, use proper probability weights, and distinguish expectation over the input from expectation over internal randomness. These steps turn a probabilistic argument into a verifiable and provable cost analysis.
