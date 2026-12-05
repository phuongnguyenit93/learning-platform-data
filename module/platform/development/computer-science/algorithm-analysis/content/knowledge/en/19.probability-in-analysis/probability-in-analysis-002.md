# Discrete random variables and random cost functions

*Chapter: Probability in Analysis*

When an algorithm has random choices or its input is drawn from a probability distribution, the number of operations the algorithm performs can vary between runs. Instead of assigning the algorithm a single cost number, we model the cost using a **random variable**.

For input size \(n\), let \(C_n\) be the random variable representing the cost of the algorithm. Each random outcome \(\omega\) produces a value \(C_n(\omega)\), such as the number of comparisons, number of memory accesses, or execution time under a chosen model. The distribution of \(C_n\) indicates the possible cost levels and their corresponding probabilities.

The expectation:

\[
\mathbb E[C_n]=\sum_c c\,\Pr(C_n=c)
\]

is the average cost under the probabilistic model. However, knowing only the expectation does not fully describe the variability or the probability of a very expensive run occurring. Therefore, probabilistic analysis often also examines variance, standard deviation, and tail probabilities.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability, while also combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Discrete random variables are the fundamental tool for representing costs that vary with the input or with internal random choices of the algorithm.

## 1. From a single run to a sample space

A random experiment can produce multiple outcomes. The set of all possible outcomes is called the **sample space**, denoted \(\Omega\).

Examples:

- Flipping a coin: \(\Omega=\{H,T\}\).
- Choosing an integer uniformly from 1 to 6: \(\Omega=\{1,2,3,4,5,6\}\).
- Choosing a random pivot in an array of \(n\) elements: the outcome can be one of \(n\) positions.
- Running a randomized algorithm: the outcome can include the entire sequence of random bits the algorithm uses.

An event \(A\) is a subset of \(\Omega\). The probability \(\Pr(A)\) measures the likelihood that the outcome falls in that subset, with:

\[
0\le \Pr(A)\le1.
\]

If the outcomes are finitely enumerable and equiprobable, the probability of an event equals the number of favorable outcomes divided by the total number of outcomes. In the general case, each outcome may have a different probability.

## 2. Discrete random variables

A **discrete random variable** is a function that assigns a numerical value to each outcome in the sample space:

\[
X:\Omega\to\mathbb R.
\]

The variable \(X\) is discrete if the set of values it can take is finite or countable.

For example, when flipping two coins, let \(X\) be the number of heads:

| Outcome | Value \(X\) |
|---|---:|
| HH | 2 |
| HT | 1 |
| TH | 1 |
| TT | 0 |

If the coin is fair and the two flips are independent:

\[
\Pr(X=0)=\frac14,\quad
\Pr(X=1)=\frac12,\quad
\Pr(X=2)=\frac14.
\]

In algorithm analysis, random variables commonly represent the number of comparisons, number of swaps, number of accesses to a memory region, number of collisions in a hash table, or total time under a cost model.

## 3. Probability mass function (PMF)

For a discrete random variable \(X\), the **probability mass function** (PMF) is defined as:

\[
p_X(x)=\Pr(X=x).
\]

A PMF must satisfy two conditions:

\[
p_X(x)\ge0
\]

and:

\[
\sum_{x\in\mathcal X}p_X(x)=1,
\]

where \(\mathcal X\) is the set of possible values of \(X\).

Example with the number of heads when flipping two fair coins:

| \(x\) | \(p_X(x)\) |
|---:|---:|
| 0 | \(1/4\) |
| 1 | \(1/2\) |
| 2 | \(1/4\) |

Total probability:

\[
\frac14+\frac12+\frac14=1.
\]

The PMF gives the probability of each cost level. If \(C_n\) is the number of comparisons, the PMF can tell us the probability that the algorithm performs exactly \(c\) comparisons.

## 4. Cumulative distribution function (CDF)

The **cumulative distribution function** (CDF) of \(X\) is:

\[
F_X(x)=\Pr(X\le x).
\]

For a discrete variable:

\[
F_X(x)=\sum_{t\le x}p_X(t).
\]

The CDF is non-decreasing in \(x\), lies in the interval \([0,1]\), and approaches 1 when \(x\) exceeds all possible values.

Example of the number of heads when flipping two coins:

| \(x\) | \(F_X(x)=\Pr(X\le x)\) |
|---:|---:|
| \(x<0\) | 0 |
| \(0\le x<1\) | \(1/4\) |
| \(1\le x<2\) | \(3/4\) |
| \(x\ge2\) | 1 |

In cost analysis, the CDF answers questions such as: what is the probability that the number of comparisons does not exceed \(c\)? From there we can characterize a cost threshold instead of only an average value.

## 5. Cost random variable of an algorithm

Suppose an algorithm receives an input of size \(n\). The execution result depends on a random factor \(\omega\), such as:

- The input is drawn from a distribution.
- The algorithm chooses a random pivot.
- The algorithm uses a random hash function.
- The algorithm samples or flips coins to decide processing branches.

We define:

\[
C_n(\omega)=\text{cost of the run corresponding to }\omega.
\]

To define a cost random variable accurately, one must state:

1. **Quantity counted:** comparisons, writes, steps, bytes accessed, or time.
2. **Source of randomness:** the input, the algorithm's random bits, or both.
3. **Probability model:** what probabilities the outcomes have, and whether they are independent.
4. **Input size:** \(n\) or other parameters affecting the cost.

An algorithm may have multiple different cost random variables. For example, the number of comparisons and the number of memory allocations are two different quantities; they should not be combined without defining a conversion rule.

## 6. Expectation of a discrete random variable

The expectation (expected value) is the probability-weighted average:

\[
\boxed{
\mathbb E[X]=\sum_{x\in\mathcal X}x\Pr(X=x).
}
\]

If \(X\) takes only the values \(x_1,\ldots,x_r\), the formula becomes:

\[
\mathbb E[X]=\sum_{i=1}^{r}x_i p_X(x_i).
\]

For example, with the number of heads \(X\) when flipping two coins:

\[
\begin{aligned}
\mathbb E[X]
&=0\cdot\frac14+1\cdot\frac12+2\cdot\frac14\\
&=1.
\end{aligned}
\]

The expectation does not have to be a value that the random variable can actually take. It is the long-run average under the probability distribution.

## 7. Expected cost function by input size

For the cost variable \(C_n\), we define the expected cost function:

\[
\boxed{T_{\mathrm{exp}}(n)=\mathbb E[C_n].}
\]

This is a function of the input size \(n\). We can analyze its growth rate using asymptotic notation:

- \(T_{\mathrm{exp}}(n)=O(n)\): the expected cost grows no faster than linearly.
- \(T_{\mathrm{exp}}(n)=O(n\log n)\): the expected cost has an upper bound of the form \(n\log n\).
- \(T_{\mathrm{exp}}(n)=\Theta(n^2)\): the expected cost grows quadratically.

When writing \(O(n)\) for a randomized algorithm, one must specify whether it is a bound on the expectation, a high-probability bound, or a worst-case bound. These three statements are not equivalent.

## 8. Example: linear search with a random target position

Given an array of \(n\) distinct elements. A target key is guaranteed to be in the array, and the key's position is chosen uniformly among the \(n\) positions. Linear search checks from left to right and stops when it encounters the key.

Let \(X\) be the number of comparisons. If the key is at position \(i\), with \(1\le i\le n\), the algorithm performs exactly \(i\) comparisons.

Since the position is chosen uniformly:

\[
\Pr(X=i)=\frac1n.
\]

Expectation:

\[
\begin{aligned}
\mathbb E[X]
&=\sum_{i=1}^{n}i\cdot\frac1n\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\boxed{\frac{n+1}{2}}.
\end{aligned}
\]

Therefore the expected cost is \(\Theta(n)\). The worst-case is still \(n\) comparisons. In this example, the position distribution enables computing the exact expectation but does not change the asymptotic order.

If the key is not in the array, the algorithm performs \(n\) comparisons. In that case \(X=n\) with probability 1 if the query is always an absent key.

## 9. Variance and standard deviation

The expectation only tells us the center of the distribution. To describe the degree of fluctuation around the expectation, we use **variance**:

\[
\boxed{
\operatorname{Var}(X)=
\mathbb E[(X-\mathbb E[X])^2].
}
\]

An equivalent formula:

\[
\operatorname{Var}(X)=\mathbb E[X^2]-(\mathbb E[X])^2.
\]

The standard deviation is the square root of the variance:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)}.
\]

A small variance means values are usually concentrated near the expectation. A large variance indicates the cost can fluctuate more strongly.

For linear search with a successful position uniformly distributed from 1 to \(n\), \(X\) is a discrete uniform variable on \(\{1,\ldots,n\}\). We have:

\[
\mathbb E[X]=\frac{n+1}{2}
\]

and:

\[
\operatorname{Var}(X)=\frac{n^2-1}{12}.
\]

The standard deviation grows as \(\Theta(n)\). Thus, even though the expectation is around \(n/2\), the number of comparisons of an individual query can still range from 1 to \(n\).

## 10. Indicator variables

A particularly useful random variable is the **indicator variable** of an event \(A\):

\[
I_A=
\begin{cases}
1,&\text{if }A\text{ occurs},\\
0,&\text{if }A\text{ does not occur}.
\end{cases}
\]

The expectation of an indicator variable is very simple:

\[
\boxed{\mathbb E[I_A]=\Pr(A).}
\]

Indicator variables turn a complex counting problem into a sum of 0/1 variables.

For example, to count the number of collisions between pairs of keys in a hash table, for each pair of keys we define an indicator variable equal to 1 if the two keys map to the same bucket, and 0 otherwise.

## 11. Linearity of expectation

For random variables \(X_1,\ldots,X_m\), linearity of expectation states:

\[
\boxed{
\mathbb E\left[\sum_{i=1}^{m}X_i\right]
=\sum_{i=1}^{m}\mathbb E[X_i].
}
\]

This property holds even when the variables are not independent.

This is a very powerful tool in algorithm analysis. If the total cost is expressed as a sum of indicator variables, we can compute the expectation of each variable and add them up, without needing to find the full distribution of the sum.

### 11.1. Example: number of colliding pairs in a hash table

Suppose \(n\) keys are hashed independently and uniformly into \(M\) buckets. For each pair of keys \(i<j\), let:

\[
I_{ij}=
\begin{cases}
1,&h(k_i)=h(k_j),\\
0,&h(k_i)\ne h(k_j).
\end{cases}
\]

Because the two hash values are independent and uniform over \(M\) buckets:

\[
\Pr(I_{ij}=1)=\frac1M.
\]

Let \(X\) be the total number of colliding pairs:

\[
X=\sum_{1\le i<j\le n}I_{ij}.
\]

Using linearity of expectation:

\[
\begin{aligned}
\mathbb E[X]
&=\sum_{i<j}\mathbb E[I_{ij}]\\
&=\binom n2\frac1M\\
&=\boxed{\frac{n(n-1)}{2M}}.
\end{aligned}
\]

We do not need to assume the pairwise collision indicator variables are independent. They can depend on each other; linearity of expectation still holds.

This result counts the number of colliding **pairs** of keys. It is not directly equal to the number of occupied buckets, the number of buckets with collisions, or the maximum bucket chain length.

## 12. Sum of component costs

A single run may perform multiple types of work. Let:

- \(C_{\mathrm{cmp}}\): number of comparisons.
- \(C_{\mathrm{write}}\): number of writes.
- \(C_{\mathrm{alloc}}\): number of allocations.

If the total cost model specifies corresponding weights \(a,b,d\), we have:

\[
C=aC_{\mathrm{cmp}}+
bC_{\mathrm{write}}+
dC_{\mathrm{alloc}}.
\]

Using linearity:

\[
\mathbb E[C]
=a\mathbb E[C_{\mathrm{cmp}}]
+b\mathbb E[C_{\mathrm{write}}]
+d\mathbb E[C_{\mathrm{alloc}}].
\]

The weights should reflect the cost model being used. If only comparisons are counted, one cannot automatically conclude about actual running time when allocation or I/O costs dominate.

## 13. Input randomness and internal randomness

There are two common sources of randomness:

**Input randomness:** the algorithm is deterministic, but the input is drawn from a distribution. For example, QuickSort chooses the first pivot deterministically, but the input is a random permutation.

**Internal randomness:** the algorithm uses random bits itself. For example, QuickSort chooses a pivot uniformly in the current segment, regardless of the initial input order.

We can denote:

- \(X\): random input variable.
- \(R\): internal random choices.
- \(C(X,R)\): cost when receiving input \(X\) and using choices \(R\).

If only the input is random:

\[
\mathbb E_X[C(X)].
\]

If the algorithm is randomized on a fixed input \(x\):

\[
\mathbb E_R[C(x,R)].
\]

If both are random:

\[
\mathbb E_{X,R}[C(X,R)].
\]

One must specify which source of randomness the expectation is taken over. An algorithm with good expectation over an input distribution does not necessarily have good expectation for every fixed input.

## 14. Per-input expectation and average over a distribution

For a randomized algorithm, there are two different guarantees:

1. **Expectation over internal choices for each input:** there exists a bound \(g(n)\) such that for every input \(x\) of size \(n\),

\[
\mathbb E_R[C(x,R)]\le g(n).
\]

2. **Expectation over an input distribution:** if \(X\) has a given distribution,

\[
\mathbb E_X[C(X)]\le g(n).
\]

The first case is stronger because it bounds the algorithm's expectation on every fixed input. The second case can hide some very unfavorable inputs that have small probability.

For example, QuickSort using a random pivot has expected cost \(O(n\log n)\) on every fixed input. QuickSort using the fixed first pivot can have \(O(n\log n)\) expected time on a random permutation, yet have \(\Theta(n^2)\) time on an already sorted input.

## 15. Example: expected cost of randomized QuickSort

Assume keys are distinct. QuickSort chooses a pivot uniformly in the current segment, partitions, and recurses on both sides.

Let \(C_n\) be the number of comparisons. If the pivot has rank \(k+1\), the two subproblems have sizes \(k\) and \(n-1-k\), and partitioning uses \(n-1\) comparisons. Because the pivot is chosen uniformly:

\[
\mathbb E[C_n]
=n-1+\frac1n\sum_{k=0}^{n-1}
\left(\mathbb E[C_k]+\mathbb E[C_{n-1-k}]\right).
\]

Setting \(T(n)=\mathbb E[C_n]\), we obtain:

\[
T(n)=n-1+\frac2n\sum_{k=0}^{n-1}T(k),
\qquad T(0)=T(1)=0.
\]

Solving this recurrence yields:

\[
T(n)=2(n+1)H_n-4n,
\]

where:

\[
H_n=\sum_{i=1}^{n}\frac1i
=\Theta(\log n)
\]

is the \(n\)-th harmonic number. Therefore:

\[
\boxed{\mathbb E[C_n]=\Theta(n\log n).}
\]

The result is the expectation over the random pivot choices, with a fixed input having distinct keys. The worst case of a pivot sequence can still yield \(\Theta(n^2)\) time.

## 16. Tail probabilities and limitations of expectation

Expectation does not directly tell us the probability that cost exceeds a threshold. For a non-negative random variable \(X\), Markov's inequality gives:

\[
\boxed{
\Pr(X\ge a)\le\frac{\mathbb E[X]}a
}
\qquad(a>0).
\]

For example, if the expected cost does not exceed \(10n\), then:

\[
\Pr(C_n\ge100n)\le\frac{10n}{100n}=0.1.
\]

This is a general bound and can be quite loose. It does not claim the actual probability equals 10%.

If the variance is also known, Chebyshev's inequality gives:

\[
\Pr(|X-\mathbb E[X]|\ge t)
\le\frac{\operatorname{Var}(X)}{t^2}.
\]

Tail bounds help answer questions about the likelihood of an expensive run occurring, which expectation alone cannot fully describe.

## 17. Independence and what does not require independence

A common mistake is thinking that to add the expectations of indicator variables, they must be independent. That is false:

\[
\mathbb E[X+Y]=\mathbb E[X]+\mathbb E[Y]
\]

always holds when the expectations exist, even when \(X\) and \(Y\) are dependent.

However, when computing the variance of a sum:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
\]

Only when the covariance is 0, such as for two independent variables with finite variance, can we drop the covariance term.

In the example of colliding pairs in a hash table, the pairwise indicator variables do not need to be independent to compute the total expectation, but computing the variance of the number of colliding pairs requires examining the dependence between pairs.

## 18. Estimating expectation empirically

When no analytical formula is available, we can run the algorithm multiple times with independent random choices and record the costs:

\[
C_1,C_2,\ldots,C_s.
\]

The sample mean:

\[
\overline C=\frac1s\sum_{i=1}^{s}C_i
\]

is an estimate of the expectation. The sample variance indicates the variability across runs.

For measurements to be meaningful:

- Keep the input size and distribution well-defined.
- Record the source of randomness and seed if reproducibility is needed.
- Run enough trials to observe variability.
- Separate initialization time from algorithm time if the model requires it.
- Also measure quantiles and the observed maximum, not just the mean.
- Do not treat a finite sample mean as a worst-case proof or high-probability bound.

If the runs are not independent or the environment changes over time, the sample mean can be biased relative to the expectation we wish to estimate.

## 19. Workflow for constructing a random cost variable

When analyzing an algorithm with a probabilistic element:

1. **Identify the experiment.** What is chosen randomly: input, pivot, bucket, or random bits?
2. **Describe the sample space.** List the possible outcomes and their probabilities.
3. **Define the cost variable.** Clearly choose the number of comparisons, writes, or another quantity.
4. **Construct the PMF or CDF.** If the full distribution is not needed, indicator variables can be used to compute the expectation.
5. **Compute the expectation.** Use the weighted sum or linearity of expectation.
6. **Examine the variance.** Assess variability if the question requires it.
7. **Examine tail probabilities.** Use Markov, Chebyshev, or a stronger bound when assumptions suffice.
8. **Separate sources of randomness.** Distinguish random input from internal random choices.
9. **State the quantification.** Does the expectation hold for each input or only on average over a distribution?
10. **Derive the complexity.** Specify whether it is expected \(O\), worst-case, or a high-probability bound.
11. **Cross-check the cost model.** Do comparisons represent actual running time?
12. **Benchmark when needed.** Compare theory with the empirical mean, variance, and quantiles.

## 20. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Calling the operation count a random variable without stating the source of randomness | The distribution is undefined | State clearly whether the input or internal choices create the randomness |
| Computing only expectation and concluding every run is near the expectation | Expectation does not bound the tail | Examine variance or threshold-exceedance probability |
| Treating expected time as worst-case time | They are two different quantities | State the guarantee type clearly |
| Thinking variables must be independent to add expectations | Linearity of expectation does not require independence | Use the independence assumption only when computing variance or probabilities that need it |
| Confusing PMF with CDF | PMF gives probability at a single value; CDF gives probability not exceeding a threshold | Write the definitions accurately |
| Not normalizing the sum of probabilities | A PMF is invalid if its sum differs from 1 | Check \(\sum_x p_X(x)=1\) |
| Mixing input randomness and internal randomness | The expectation may be taken over two different sample spaces | Write \(E_X\), \(E_R\), or \(E_{X,R}\) separately |
| Inferring maximum bucket length directly from the number of colliding pairs | The two quantities are not equivalent | Define the exact variable to be analyzed |
| Treating a sample mean as a proof | Finite samples have error and may miss rare events | State empirical limitations and use probabilistic proofs when needed |

## 21. Self-check exercises

### Exercise 1

A random variable \(X\) takes values 0, 1, 2 with probabilities \(1/4,1/2,1/4\), respectively. Compute the expectation.

**Answer:**

\[
\mathbb E[X]=0\cdot\frac14+1\cdot\frac12+2\cdot\frac14=1.
\]

### Exercise 2

A PMF has three probability values \(0.2,0.3,p\). Find \(p\).

**Answer:** The total probability equals 1, so \(p=1-0.2-0.3=0.5\).

### Exercise 3

A target key in an array of \(n\) distinct elements lies uniformly at one of the \(n\) positions. What is the expected number of comparisons of linear search?

**Answer:**

\[
\mathbb E[X]=\frac1n\sum_{i=1}^{n}i=\frac{n+1}{2}.
\]

### Exercise 4

There are \(n\) keys hashed independently and uniformly into \(M\) buckets. What is the expected number of colliding pairs?

**Answer:**

\[
\mathbb E[X]=\binom n2\frac1M=\frac{n(n-1)}{2M}.
\]

### Exercise 5

To compute the expected sum \(X_1+\cdots+X_m\), do the variables need to be independent?

**Answer:** No. Linearity of expectation holds even when the variables are dependent, provided the expectations exist.

### Exercise 6

If \(\mathbb E[X]=20\) and \(X\ge0\), use Markov's inequality to bound \(\Pr(X\ge100)\).

**Answer:**

\[
\Pr(X\ge100)\le\frac{20}{100}=0.2.
\]

### Exercise 7

QuickSort with a random pivot has \(O(n\log n)\) expectation on a fixed input. Does that mean every run is \(O(n\log n)\)?

**Answer:** No. An unfavorable sequence of pivot choices can still lead to \(\Theta(n^2)\). The expected bound averages over the random pivot choices.

## 22. Conclusion

A discrete random variable maps the outcome of a random experiment to a numerical value. The PMF describes the probability at each value, the CDF describes the probability of not exceeding a threshold, the expectation gives the average cost under the distribution, and the variance and tail probabilities describe the degree of variability.

In algorithm analysis, we define \(C_n\) as the cost random variable of a run of size \(n\), then compute \(\mathbb E[C_n]\) using the PMF or using indicator variables and linearity of expectation. One must distinguish input randomness from internal randomness, per-input expectation from average over a distribution, and expected cost from worst-case. Expectation is an important tool, but it does not by itself describe the probability of very expensive runs; when needed, analyze variance, tail probabilities, and empirical data as well.
