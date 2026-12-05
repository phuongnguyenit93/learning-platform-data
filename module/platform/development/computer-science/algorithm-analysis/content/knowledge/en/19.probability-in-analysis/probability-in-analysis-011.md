# Expectation of a sum versus expectation of a product

## Expectation of a sum differs from expectation of a product

When analyzing a randomized algorithm, we often encounter multiple random quantities at once: number of comparisons, number of collisions, number of processing steps, cost of each phase, or size of an intermediate result. To compute the expected cost of the entire algorithm, we must know how expectation interacts with addition and multiplication.

A very powerful property is **linearity of expectation**:

\[
\mathbb{E}[X+Y]=\mathbb{E}[X]+\mathbb{E}[Y]
\]

This property holds even when X and Y depend on each other, provided the necessary expectations exist. Conversely, for multiplication, in general:

\[
\mathbb{E}[XY]\ne\mathbb{E}[X]\mathbb{E}[Y]
\]

The equality on the right can be used when X and Y are independent and the product has finite expectation; it may also hold in some special dependent cases, yet must not be assumed automatically.

This lesson belongs to the **Probability in Analysis** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability, while also combining lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. In that context, linearity helps add expected costs across multiple steps, while product analysis and dependence help avoid false conclusions about quantities appearing together in an execution path.

After this lesson, learners will be able to:

- Distinguish the expectation of a sum from the sum of expectations.
- Explain why linearity of expectation does not require an independence assumption.
- Distinguish the expectation of a product from the product of expectations.
- Use conditional probability and covariance to describe relationships between two random variables.
- Recognize that independence is a sufficient condition to split the expectation of a product into the product of expectations.
- Understand that uncorrelatedness does not imply independence.
- Extend linearity to weighted finite sums and sums of indicator variables.
- Analyze collision counts, comparison counts, and total cost in algorithms.
- Identify when a product of cost quantities can have its expectation factored and when it cannot.
- Present probabilistic assumptions, dependence, and expectation existence conditions in a proof.

## 1. Random variables and expectation

A random variable is a function that assigns a numerical value to each outcome of a random experiment. In algorithm analysis, a random variable usually describes operation count, running time, memory usage, collision count, or an internal choice.

Examples:

- X is the number of comparisons when searching for a key.
- Y is the number of times a bucket receives an additional element in a hash table.
- T is the total number of steps of an algorithm.
- M is the amount of memory allocated.
- I is an indicator variable, taking 1 if an event occurs and 0 otherwise.

The expectation of a random variable is the probability-weighted average value of the outcomes. For a discrete variable X:

\[
\mathbb{E}[X]=\sum_x xP(X=x)
\]

If X takes values x1,...,xk with corresponding probabilities p1,...,pk, then:

\[
\mathbb{E}[X]=x_1p_1+x_2p_2+\cdots+x_kp_k
\]

with the probabilities summing to 1.

For a continuous random variable with probability density f_X:

\[
\mathbb{E}[X]=\int_{-\infty}^{\infty}x f_X(x)\,dx
\]

if the expectation integral exists in the appropriate sense.

### 1.1. Expectation is an average under a model

Expectation is not necessarily a value we typically observe in a single run. It is the theoretical average when repeating the experiment under the exact specified distribution.

For example, an algorithm randomly chooses one of the numbers 1 and 9 with equal probability. The expectation is:

\[
\mathbb{E}[X]=1\cdot\frac12+9\cdot\frac12=5
\]

Yet X never takes the value 5. Expectation can be a value that does not appear in any individual run.

### 1.2. Expectation of cost

If T is the number of operations an algorithm performs, \(\mathbb{E}[T]\) is the average number of operations under the probability model.

State the source of randomness clearly:

- If input is drawn from distribution P, expectation is taken over input data.
- If input is fixed while the algorithm chooses pivots randomly, expectation is taken over internal choices.
- If both are random, expectation is taken over the joint distribution or under stated conditions.

Expectation has meaning only after the probability model is specified. The same algorithm can have different expectations under different input distributions.

## 2. Expectation of a sum and linearity

For two random variables X and Y with finite expectations, we have:

\[
\boxed{\mathbb{E}[X+Y]=\mathbb{E}[X]+\mathbb{E}[Y]}
\]

This is linearity of expectation. The property does not require X and Y to be independent.

### 2.1. Intuition

Each outcome of the experiment produces a pair of values (X,Y). The sum X+Y is the sum of the two components on that same outcome. When taking a weighted average, the contributions of X and Y can be summed separately and then added.

For example, an algorithm has two phases:

- Phase 1 uses X comparisons.
- Phase 2 uses Y comparisons.

Total number of comparisons is T = X+Y. Even if Phase 2 cost depends on the outcome of Phase 1, we still have:

\[
\mathbb{E}[T]=\mathbb{E}[X]+\mathbb{E}[Y]
\]

We do not need to know the two phases are independent. We only need expectations to exist and both variables to be defined on the same probability model.

### 2.2. Proof for a finite sample space

Suppose the finite sample space is \(\Omega\), and each outcome \(\omega\) has probability \(P(\omega)\). Then:

\[
\begin{aligned}
\mathbb{E}[X+Y]
&=\sum_{\omega\in\Omega}(X(\omega)+Y(\omega))P(\omega)\\
&=\sum_{\omega\in\Omega}X(\omega)P(\omega)
+\sum_{\omega\in\Omega}Y(\omega)P(\omega)\\
&=\mathbb{E}[X]+\mathbb{E}[Y]
\end{aligned}
\]

The second step uses only the distributivity of multiplication over addition and finite-sum properties. No step needs an assumption that the joint probability factors into a product of two separate probabilities.

### 2.3. Numerical example

Suppose the costs of two phases have three possible outcomes:

| Outcome | X | Y | X + Y | Probability |
|---|---:|---:|---:|---:|
| \(\omega_1\) | 1 | 5 | 6 | 1/4 |
| \(\omega_2\) | 3 | 2 | 5 | 1/2 |
| \(\omega_3\) | 7 | 1 | 8 | 1/4 |

We compute:

\[
\mathbb{E}[X]
=1\cdot\frac14+3\cdot\frac12+7\cdot\frac14
=\frac72
\]

\[
\mathbb{E}[Y]
=5\cdot\frac14+2\cdot\frac12+1\cdot\frac14
=\frac52
\]

Therefore:

\[
\mathbb{E}[X]+\mathbb{E}[Y]=\frac72+\frac52=6
\]

Computing directly from the sum:

\[
\mathbb{E}[X+Y]
=6\cdot\frac14+5\cdot\frac12+8\cdot\frac14=6
\]

Both methods give the same result.

### 2.4. Weighted sums and constants

Linearity extends to any constant coefficients a,b and constant c:

\[
\mathbb{E}[aX+bY+c]
=a\mathbb{E}[X]+b\mathbb{E}[Y]+c
\]

For example, if each comparison has cost a and each allocation has cost b, total cost can be modeled as:

\[
T=aX+bY+c
\]

Then:

\[
\mathbb{E}[T]
=a\mathbb{E}[X]+b\mathbb{E}[Y]+c
\]

Coefficients a,b,c must be constants in the model. If a coefficient is also a random variable, the expression becomes a product and requires dependence analysis.

## 3. Sums of multiple random variables

For random variables \(X_1,\ldots,X_n\) with finite expectations:

\[
\boxed{
\mathbb{E}\left[\sum_{i=1}^{n}X_i\right]
=\sum_{i=1}^{n}\mathbb{E}[X_i]
}
\]

This property holds even when the variables are pairwise dependent or mutually dependent.

### 3.1. Sum of step costs

Suppose an algorithm performs n steps and the cost of step i is \(C_i\). Total cost:

\[
T=\sum_{i=1}^{n}C_i
\]

Then:

\[
\mathbb{E}[T]=\sum_{i=1}^{n}\mathbb{E}[C_i]
\]

A later step's cost may depend on the state generated by an earlier step. For example, the number of comparisons at step i may depend on a pivot chosen earlier. Linearity still applies.

### 3.2. Random number of steps

If an algorithm has a random number of steps N, one cannot always write immediately:

\[
\mathbb{E}\left[\sum_{i=1}^{N}C_i\right]
=\sum_{i=1}^{\mathbb{E}[N]}\mathbb{E}[C_i]
\]

This right-hand side is generally false because the number of summed terms is random and may depend on per-step costs.

For a sum with a fixed number of terms n, linearity applies directly. For a stopped sum or a sum with a random number of terms, additional reasoning is needed, such as using indicator variables \(I_i\) for whether step i is executed:

\[
T=\sum_{i\ge1} I_iC_i
\]

When appropriate convergence and integrability conditions hold, we can use linearity:

\[
\mathbb{E}[T]=\sum_{i\ge1}\mathbb{E}[I_iC_i]
\]

One must not replace \(\mathbb{E}[I_iC_i]\) with \(\mathbb{E}[I_i]\mathbb{E}[C_i]\) without an independence condition or another proof.

### 3.3. Infinite sums

For infinite sums of non-negative variables, the monotone convergence theorem / Tonelli allows exchanging expectation and summation under suitable conditions:

\[
\mathbb{E}\left[\sum_{i=1}^{\infty}X_i\right]
=\sum_{i=1}^{\infty}\mathbb{E}[X_i]
\]

when \(X_i\ge0\). For variables that can be negative, appropriate integrability conditions are needed to avoid undefined expressions of the form infinity minus infinity.

In basic algorithm analyses, we usually work with finite step counts or non-negative costs, yet one should still state conditions when passing from finite sums to infinite sums.

## 4. Expectation of a product versus product of expectations

For two random variables X and Y, there are two different quantities:

- Expectation of the product: \(\mathbb{E}[XY]\).
- Product of the expectations: \(\mathbb{E}[X]\mathbb{E}[Y]\).

In general:

\[
\boxed{\mathbb{E}[XY]\ne\mathbb{E}[X]\mathbb{E}[Y]}
\]

The reason is that values of X and Y can vary together across outcomes of the experiment. If large X often goes with large Y, the product XY tends to be larger than the product of the two means. If large X often goes with small Y, the product XY can be smaller.

### 4.1. Example of positive dependence

Flip a fair coin. Set:

- X = 1 if the outcome is heads, otherwise X = 0.
- Y = 1 if the outcome is heads, otherwise Y = 0.

The two variables are in fact identical: X = Y.

We have:

\[
\mathbb{E}[X]=\mathbb{E}[Y]=\frac12
\]

Since X and Y both equal 1 on heads:

\[
XY=X
\]

so:

\[
\mathbb{E}[XY]=\frac12
\]

Whereas:

\[
\mathbb{E}[X]\mathbb{E}[Y]
=\frac12\cdot\frac12=\frac14
\]

Therefore:

\[
\mathbb{E}[XY]=\frac12\ne\frac14
\]

The discrepancy arises because X and Y are completely dependent.

### 4.2. Example of negative dependence

Choose uniformly one of the two outcomes 0 and 1. Let X be the chosen outcome and Y = 1-X.

Then:

- If X = 0 then Y = 1.
- If X = 1 then Y = 0.

We have:

\[
\mathbb{E}[X]=\mathbb{E}[Y]=\frac12
\]

Yet XY always equals 0, so:

\[
\mathbb{E}[XY]=0
\]

Whereas:

\[
\mathbb{E}[X]\mathbb{E}[Y]=\frac14
\]

Here X and Y are negatively dependent: when one variable increases, the other decreases.

### 4.3. Comparison table

| Quantity | How computed | Meaning |
|---|---|---|
| \(\mathbb{E}[X+Y]\) | \(\mathbb{E}[X]+\mathbb{E}[Y]\) | Expectation of the sum |
| \(\mathbb{E}[XY]\) | Average of products over each outcome | Expectation of the product |
| \(\mathbb{E}[X]\mathbb{E}[Y]\) | Multiply two individual expectation values | Product of two means |

Do not turn \(\mathbb{E}[XY]\) into \(\mathbb{E}[X]\mathbb{E}[Y]\) merely because the expression contains multiplication.

## 5. Independence is a sufficient condition to factor the expectation of a product

If X and Y are independent and the necessary expectations exist, then:

\[
\boxed{
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]
}
\]

For independent discrete random variables:

\[
P(X=x,Y=y)=P(X=x)P(Y=y)
\]

Therefore:

\[
\begin{aligned}
\mathbb{E}[XY]
&=\sum_x\sum_y xyP(X=x,Y=y)\\
&=\sum_x\sum_y xyP(X=x)P(Y=y)\\
&=\left(\sum_x xP(X=x)\right)
  \left(\sum_y yP(Y=y)\right)\\
&=\mathbb{E}[X]\mathbb{E}[Y]
\end{aligned}
\]

For independent continuous variables, the joint density factors into the product of marginal densities; the double integral also splits into the product of two integrals when appropriate integrability conditions hold.

### 5.1. Independence must belong to the actual model

One cannot conclude X and Y are independent merely because they describe two different phases or two different components of a program.

Examples:

- The number of steps in phase two depends on data produced by phase one.
- Two draws sampled without replacement depend on each other.
- Collision counts of pairs of keys may share the same keys.
- The number of comparisons and recursion depth of the same quicksort run both depend on the pivot sequence.

In these cases, one must model the joint distribution or use conditional probability.

### 5.2. Independence is not a necessary condition

The equality \(\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]\) sometimes still holds when X and Y are dependent. Hence, equality of the product expectation does not prove two variables are independent.

For example, let X take values -1, 0, 1 uniformly and set Y = X². Y is completely determined by X so the two variables are dependent. We have:

\[
\mathbb{E}[X]=0,\quad
\mathbb{E}[Y]=\frac23,\quad
\mathbb{E}[XY]=\mathbb{E}[X^3]=0
\]

Therefore:

\[
\mathbb{E}[XY]=0
=\mathbb{E}[X]\mathbb{E}[Y]
\]

The equality holds yet X and Y are not independent.

## 6. Covariance explains the difference

Covariance measures the tendency of two random variables to increase together or vary in opposite directions.

Definition:

\[
\operatorname{Cov}(X,Y)
=\mathbb{E}[(X-\mathbb{E}[X])(Y-\mathbb{E}[Y])]
\]

When the relevant expectations and product exist, expanding the expression gives:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb{E}[XY]-\mathbb{E}[X]\mathbb{E}[Y]
}
\]

Or equivalently:

\[
\boxed{
\mathbb{E}[XY]
=\mathbb{E}[X]\mathbb{E}[Y]
+\operatorname{Cov}(X,Y)
}
\]

This is the general formula that determines exactly when the expectation of a product can be factored.

### 6.1. Positive covariance

If X and Y tend to be large together or small together, covariance tends to be positive.

Then:

\[
\mathbb{E}[XY]>
\mathbb{E}[X]\mathbb{E}[Y]
\]

For example, X = Y is the fair Bernoulli variable from earlier:

\[
\operatorname{Cov}(X,Y)=\frac12-\frac14=\frac14
\]

### 6.2. Negative covariance

If X tends to be large when Y is small, covariance tends to be negative.

For example, Y = 1-X with X a fair Bernoulli variable:

\[
\operatorname{Cov}(X,Y)=0-\frac14=-\frac14
\]

### 6.3. Zero covariance

If:

\[
\operatorname{Cov}(X,Y)=0
\]

then:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]
\]

Two variables are then called uncorrelated, provided the necessary moments exist.

Uncorrelatedness is weaker than independence. Independence implies zero covariance when moments are finite, but the converse does not always hold.

### 6.4. Correlation coefficient

If X and Y have positive variance, Pearson's correlation coefficient is:

\[
\rho_{X,Y}
=\frac{\operatorname{Cov}(X,Y)}
{\sqrt{\operatorname{Var}(X)\operatorname{Var}(Y)}}
\]

The coefficient lies in the interval [-1,1]. It normalizes covariance to make comparing the degree of linear association easier.

A correlation coefficient of 0 states only that there is no linear correlation; it does not prove independence. For example, X and Y = X² in the symmetric model above can be uncorrelated yet still dependent.

## 7. Indicator variables: a key tool for computing expectation

The indicator variable of event A is defined as:

\[
I_A=
\begin{cases}
1 & \text{if A occurs}\\
0 & \text{if A does not occur}
\end{cases}
\]

The expectation of an indicator variable is:

\[
\boxed{\mathbb{E}[I_A]=P(A)}
\]

Therefore, if we need to count how many times events occur, we can express the count as a sum of indicator variables and apply linearity.

### 7.1. Number of occurring events

Suppose there are n events \(A_1,\ldots,A_n\). Set:

\[
X=\sum_{i=1}^{n}I_{A_i}
\]

X is the number of events that occur. Then:

\[
\mathbb{E}[X]
=\sum_{i=1}^{n}\mathbb{E}[I_{A_i}]
=\sum_{i=1}^{n}P(A_i)
\]

The result holds even if the events depend on each other.

### 7.2. Number of events differs from probability of at least one event

If X is the number of events that occur, then:

\[
\mathbb{E}[X]=\sum_iP(A_i)
\]

Whereas the probability of having at least one event is:

\[
P\left(\bigcup_i A_i\right)
\]

These two quantities are different. If multiple events can occur simultaneously, the sum of probabilities can exceed 1 because it is the expected number of events, not the probability of the union.

For example, two events A and B always occur simultaneously with probability 1/2. Then:

\[
\mathbb{E}[I_A+I_B]=\frac12+\frac12=1
\]

yet:

\[
P(A\cup B)=\frac12
\]

The expected number of events equals 1 because when the event occurs, two indicator variables both equal 1.

### 7.3. Product of two indicator variables

For two events A and B:

\[
I_AI_B=I_{A\cap B}
\]

Because the product equals 1 only when both A and B occur together:

\[
\mathbb{E}[I_AI_B]=P(A\cap B)
\]

Whereas:

\[
\mathbb{E}[I_A]\mathbb{E}[I_B]=P(A)P(B)
\]

The two expressions are equal when A and B are independent. This is a direct view of the relationship between product expectation and independence.

## 8. Algorithm example: collisions in a hash table

Suppose N keys are mapped independently and uniformly to B buckets. Consider each pair of distinct keys i,j.

Set the indicator variable:

\[
I_{ij}=
\begin{cases}
1 & \text{if keys i and j are in the same bucket}\\
0 & \text{if not}
\end{cases}
\]

The probability two specific keys collide is:

\[
\mathbb{E}[I_{ij}]
=P(I_{ij}=1)=\frac1B
\]

The number of colliding pairs is:

\[
X=\sum_{1\le i<j\le N}I_{ij}
\]

There are \(\binom{N}{2}\) pairs. By linearity:

\[
\begin{aligned}
\mathbb{E}[X]
&=\sum_{1\le i<j\le N}\mathbb{E}[I_{ij}]\\
&=\binom{N}{2}\frac1B\\
&=\frac{N(N-1)}{2B}
\end{aligned}
\]

Key point: we do not need to assume all collision indicator variables \(I_{ij}\) are independent to compute the expected total number of colliding pairs. Many pairs share a key so the indicator variables can be dependent, yet linearity still holds.

### 8.1. Why can probabilities not be multiplied arbitrarily?

Suppose we want to compute the probability that three keys land in the same bucket. We can consider two events:

- A: key 1 and key 2 are in the same bucket.
- B: key 1 and key 3 are in the same bucket.

In the independent hashing model, A and B are in fact conditionally independent given key 1's bucket and also have joint probability \(1/B^2\). Yet for other events, such as A being “keys 1 and 2 collide” and C being “keys 2 and 3 collide”, one must analyze the exact relationship; multiplication should not be applied merely because the pairs look different.

The safe approach is to determine the joint distribution or use conditional probability.

### 8.2. Number of occupied buckets

We can define indicator variable J_b equal to 1 if bucket b has at least one key. The number of occupied buckets is:

\[
Y=\sum_{b=1}^{B}J_b
\]

The probability bucket b is empty is \((1-1/B)^N\), since each key is independent and avoids bucket b with probability \(1-1/B\). Therefore:

\[
\mathbb{E}[J_b]=1-\left(1-\frac1B\right)^N
\]

Linearity gives:

\[
\mathbb{E}[Y]
=B\left[1-\left(1-\frac1B\right)^N\right]
\]

The indicator variables J_b are not independent because the total number of keys distributed across buckets is fixed, yet we can still compute the total expectation by summing the expectations of individual variables.

## 9. Algorithm example: comparisons of randomized quicksort

Consider randomized quicksort on n distinct keys, choosing a pivot uniformly in each subsegment. We want to compute the expected number of comparisons.

Order the keys by rank:

\[
z_1<z_2<\cdots<z_n
\]

For each pair i < j, define:

\[
I_{ij}=
\begin{cases}
1 & \text{if }z_i\text{ and }z_j\text{ are compared}\\
0 & \text{if not}
\end{cases}
\]

Total number of comparisons is:

\[
C=\sum_{1\le i<j\le n}I_{ij}
\]

By linearity:

\[
\mathbb{E}[C]
=\sum_{1\le i<j\le n}\mathbb{E}[I_{ij}]
=\sum_{1\le i<j\le n}P(I_{ij}=1)
\]

### 9.1. Probability a pair is compared

Two keys \(z_i,z_j\) are compared if and only if one of the two is the first pivot chosen in the rank range from i to j.

If a key with rank between i and j is chosen as pivot first, the two keys i and j fall into two different partitions and will never be compared directly.

The range consists of j-i+1 keys. Each key has equal probability of being chosen first. Only the two endpoints i and j cause the pair to be compared. Therefore:

\[
P(I_{ij}=1)=\frac{2}{j-i+1}
\]

### 9.2. Summing the probabilities

Substituting into the expected sum:

\[
\mathbb{E}[C]
=\sum_{1\le i<j\le n}\frac{2}{j-i+1}
\]

Group pairs by distance d = j-i:

\[
\mathbb{E}[C]
=2\sum_{d=1}^{n-1}\frac{n-d}{d+1}
\]

Transform the sum:

\[
\begin{aligned}
\mathbb{E}[C]
&=2\left((n+1)\sum_{k=2}^{n}\frac1k-(n-1)\right)\\
&=2\left((n+1)(H_n-1)-(n-1)\right)\\
&=2(n+1)H_n-4n
\end{aligned}
\]

Where:

\[
H_n=\sum_{k=1}^{n}\frac1k
\]

is the n-th harmonic number. Since \(H_n=\Theta(\log n)\), we have:

\[
\mathbb{E}[C]=\Theta(n\log n)
\]

### 9.3. Why is independence not needed?

The indicator variables \(I_{ij}\) and \(I_{kl}\) can be dependent because they are determined by the same sequence of pivot choices. Even so, the expected total number of comparisons still equals the sum of the probabilities that each pair is compared.

This is an important application: linearity allows computing the expectation of a sum by analyzing individual simple events, avoiding having to find the joint distribution of the entire recursion tree.

## 10. When products appear in algorithm costs

Not every cost is a simple sum. Some quantities have a product form.

Examples:

- Number of active threads multiplied by average cost per thread.
- Number of processed elements multiplied by average size of each element.
- Number of queries multiplied by cost per query.
- Number of trials multiplied by success probability of one trial in a specific model.

If both factors are random variables, do not automatically write:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]
\]

One must check independence or compute covariance.

### 10.1. Example: number of queries and cost per query

Suppose X is the number of queries in a time interval, and Y is the average processing cost per query. Total cost is approximated by XY.

If high load often accompanies more complex queries, X and Y can be positively correlated. Then the product of the two expectations can underestimate the expected total cost.

Conversely, if high load causes the system to switch to a lighter processing mode, X and Y can be negatively correlated. Then the product of the two expectations can overestimate.

To compute accurately, one needs the joint distribution or covariance:

\[
\mathbb{E}[XY]
=\mathbb{E}[X]\mathbb{E}[Y]+\operatorname{Cov}(X,Y)
\]

### 10.2. If cost per query varies across queries

The model XY is appropriate only when Y is a meaningful representative cost and total cost actually equals that product. Usually, it is better to model directly:

\[
T=\sum_{i=1}^{X}C_i
\]

where \(C_i\) is the cost of query i. When X is random, indicator variables can be used to write:

\[
T=\sum_{i\ge1}I_iC_i
\]

where \(I_i=1\) if query i exists in the interval under consideration. Then analyze \(\mathbb{E}[I_iC_i]\) with appropriate dependence conditions.

One should not replace actual total cost with number of queries times average cost without specifying how the average is taken and the relationship between query count and query complexity.

## 11. Sum of products and product of sums

The following two expressions must also be distinguished:

\[
\mathbb{E}\left[\sum_i X_iY_i\right]
\]

and:

\[
\mathbb{E}\left[\left(\sum_iX_i\right)
\left(\sum_jY_j\right)\right]
\]

For a finite sum with existing expectations:

\[
\mathbb{E}\left[\sum_i X_iY_i\right]
=\sum_i\mathbb{E}[X_iY_i]
\]

This is linearity applied to the variables \(X_iY_i\). Each product expectation still needs to be computed from the joint distribution of the corresponding pair of variables.

Meanwhile, the product of two sums expands into many cross products:

\[
\left(\sum_iX_i\right)\left(\sum_jY_j\right)
=\sum_i\sum_jX_iY_j
\]

Therefore:

\[
\mathbb{E}\left[
\left(\sum_iX_i\right)\left(\sum_jY_j\right)
\right]
=\sum_i\sum_j\mathbb{E}[X_iY_j]
\]

One cannot automatically replace each \(\mathbb{E}[X_iY_j]\) with \(\mathbb{E}[X_i]\mathbb{E}[Y_j]\). One must examine the dependence of each pair.

### 11.1. Example in counter statistics

Suppose X_i is an indicator variable that a request belongs to group i and Y_j is an indicator variable that a request belongs to group j. Total number of requests and total number of errors can both depend on load.

If we need to compute the expectation of the product between total requests and total errors, we must expand cross products and examine joint probabilities. Linearity handles sums; dependence governs each product expectation.

## 12. Variance of a sum and the role of covariance

The expectation of a sum is always linear, yet the variance of a sum does not always equal the sum of variances.

For two variables with finite variance:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
\]

If X and Y are independent, covariance equals 0, hence:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
\]

If dependent, the covariance term must be retained.

### 12.1. Why is this distinction important?

In algorithm analysis:

- Expected total work can be computed by summing expected work of each part.
- Variability of total work also depends on whether parts increase together or offset one another.
- A system with low expectation can still have a probability of very high latency.
- To evaluate tail latency or threshold-exceedance probability, knowing only expectation is usually insufficient.

For example, two phases might often be slow together because both are affected by cache misses. Then positive covariance makes the total variance larger than the sum of the two individual variances.

### 12.2. Sum of multiple variables

For variables \(X_1,\ldots,X_n\):

\[
\operatorname{Var}\left(\sum_iX_i\right)
=\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\]

The formula shows why independence is useful when analyzing variance, even though it is not needed for linearity of expectation.

## 13. Computing expectation via conditioning

When variables depend on each other, a useful tool is conditional expectation.

Conditional expectation \(\mathbb{E}[Y\mid X]\) describes the average of Y when X is known. The law of total expectation states:

\[
\mathbb{E}[Y]
=\mathbb{E}[\mathbb{E}[Y\mid X]]
\]

For a product:

\[
\mathbb{E}[XY]
=\mathbb{E}[X\mathbb{E}[Y\mid X]]
\]

when appropriate integrability conditions hold.

### 13.1. How to use it

If X is known, we can compute the conditional expectation of Y given state X. Then take the expectation of the conditional result.

For example, the amount of processing in phase two Y depends on partition size X produced by phase one. Instead of assuming X and Y are independent, we compute:

\[
\mathbb{E}[Y\mid X=x]
\]

for each size x, then average over the distribution of X.

### 13.2. Example: drawing cards without replacement

A box has two red cards and one blue card. Draw two cards without replacement.

Set X = 1 if the first card is red, otherwise X = 0. Set Y = 1 if the second card is red.

We have:

\[
P(X=1)=\frac23,\quad P(X=0)=\frac13
\]

If X = 1, one red card and one blue card remain:

\[
\mathbb{E}[Y\mid X=1]=\frac12
\]

If X = 0, both remaining cards are red:

\[
\mathbb{E}[Y\mid X=0]=1
\]

Therefore:

\[
\mathbb{E}[Y]
=\frac23\cdot\frac12+\frac13\cdot1
=\frac23
\]

To compute the product:

\[
\mathbb{E}[XY]
=\mathbb{E}[X\mathbb{E}[Y\mid X]]
\]

Since X takes only 0 or 1:

\[
\mathbb{E}[XY]
=\frac23\cdot1\cdot\frac12
+\frac13\cdot0\cdot1
=\frac13
\]

Whereas:

\[
\mathbb{E}[X]\mathbb{E}[Y]
=\frac23\cdot\frac23=\frac49
\]

The two results differ because the two draws are not independent.

## 14. Linearity in probabilistic analysis of algorithms

In algorithm analysis, a common approach is expressing a counting quantity as a sum of indicator variables.

Examples:

- Total number of colliding pairs.
- Total number of comparisons.
- Total number of times an element is accessed.
- Total number of completed tasks.
- Total number of memory pages touched.
- Total number of requests exceeding a threshold.

If \(X=\sum_iI_i\), then:

\[
\mathbb{E}[X]=\sum_iP(I_i=1)
\]

We only need the probability of each individual event, not the joint distribution of all indicator variables.

### 14.1. Why does this approach reduce difficulty?

The distribution of a sum can be very complex. Finding the probability X takes each value may require considering many combinations of simultaneous events.

Yet if the goal is only expectation, linearity allows ignoring most of the dependence structure. We compute the probability of each event and add.

This is one of the most useful techniques of probabilistic analysis in algorithms.

### 14.2. When do we need to know dependence?

Dependence must be analyzed when computing:

- \(\mathbb{E}[XY]\) for two co-varying quantities.
- Variance of a sum.
- Probability that all or none of the events occur.
- Probability that at least one event occurs when events are not independent.
- Threshold-exceedance probabilities or tail bounds.
- Full distribution of a sum or product.

The expectation of a sum is simpler than many of these quantities.

## 15. Contrasting example: with replacement and without replacement

An algorithm draws two indices from a set of n elements. Compare two methods:

- With replacement: after the first choice, the index is returned to the set before the second choice.
- Without replacement: the chosen index is removed from the set.

Suppose S is a set of k marked indices.

Set X = 1 if the first choice belongs to S and Y = 1 if the second choice belongs to S.

### 15.1. Choosing with replacement

The two choices are independent and uniform:

\[
\mathbb{E}[X]=\frac{k}{n},\quad
\mathbb{E}[Y]=\frac{k}{n}
\]

Because of independence:

\[
\mathbb{E}[XY]
=\frac{k^2}{n^2}
\]

This is also the probability that both choices belong to S.

### 15.2. Choosing without replacement

Probability both choices belong to S:

\[
\mathbb{E}[XY]
=P(X=1,Y=1)
=\frac{k}{n}\cdot\frac{k-1}{n-1}
\]

Whereas the product of marginal expectations is still:

\[
\mathbb{E}[X]\mathbb{E}[Y]
=\frac{k^2}{n^2}
\]

With 0 < k < n and n > 1, the two values generally differ. Choosing an element in S reduces the number of remaining elements in S, so the two indicator variables are negatively dependent.

### 15.3. Implications for algorithms

When analyzing sampling, shuffling, or subset selection, one must determine whether the operation is with or without replacement. Two models can have the same marginal expectation per draw yet different product expectations and joint probabilities.

## 16. Safe inference rules

The following rules can be used when expectation existence conditions are satisfied:

| Expression | Conclusion | Condition |
|---|---|---|
| \(\mathbb{E}[X+Y]\) | \(\mathbb{E}[X]+\mathbb{E}[Y]\) | Expectations exist finitely |
| \(\mathbb{E}[aX+b]\) | \(a\mathbb{E}[X]+b\) | Expectation of X exists |
| \(\mathbb{E}[\sum_iX_i]\) | \(\sum_i\mathbb{E}[X_i]\) | Finite sum, component expectations exist |
| \(\mathbb{E}[XY]\) | \(\mathbb{E}[X]\mathbb{E}[Y]\) | Independent and integrable product; or another condition proving zero covariance |
| \(\mathbb{E}[I_AI_B]\) | \(P(A\cap B)\) | I are indicator variables of A and B |
| \(\mathbb{E}[I_A]\) | \(P(A)\) | I is the indicator variable of A |

### 16.1. Checklist before transforming

1. Identify what X and Y represent.
2. Write the original expression before transforming.
3. If there is addition, apply linearity when expectations exist.
4. If there is multiplication, check independence or compute covariance.
5. If there are multiple dependent steps, consider using conditional expectation.
6. If the quantity is an event count, try expressing it as a sum of indicator variables.
7. State the probabilistic assumptions clearly in the conclusion.

## 17. Common mistakes

1. **Assuming every operation passes through expectation.** Expectation is linear with respect to addition, yet does not distribute directly over multiplication.
2. **Confusing \(\mathbb{E}[XY]\) with \(\mathbb{E}[X]\mathbb{E}[Y]\).** The two quantities are equal only under appropriate conditions.
3. **Thinking linearity requires independence.** It does not; dependence does not affect the expectation-of-sum formula.
4. **Thinking uncorrelatedness is independence.** Zero covariance is not enough to conclude independence.
5. **Multiplying probabilities of dependent events.** Conditional probability must be used.
6. **Confusing expected number of events with probability of at least one event.** A sum of indicators counts events and can exceed 1.
7. **Using finite-sum formulas for sums with a random number of terms without proof.** One must use indicator variables or an appropriate theorem.
8. **Ignoring expectation existence conditions.** A random variable may have infinite or undefined expectation.
9. **Factoring a cost product without checking the relationship between factors.** Load and cost per request can depend on each other.
10. **Treating program phases as independent because they run sequentially.** Execution order does not determine independence.
11. **Using expectation to deduce variance.** The variance of a sum also includes covariance.
12. **Concluding threshold-exceedance probability from expectation.** Expectation alone does not describe the full distribution.
13. **Assuming collision indicator variables are independent.** That assumption may not even be needed to compute total expectation.
14. **Forgetting that sums and products have different unit meanings.** Check quantities and units before interpreting.

## 18. Self-check exercises

### Exercise 1: Basic linearity

Given \(\mathbb{E}[X]=4\) and \(\mathbb{E}[Y]=7\). Compute \(\mathbb{E}[X+Y]\).

**Answer:**

\[
\mathbb{E}[X+Y]=4+7=11
\]

No independence assumption on X and Y is needed.

### Exercise 2: Weighted sum

Given \(\mathbb{E}[X]=3\), \(\mathbb{E}[Y]=5\). Compute \(\mathbb{E}[2X-3Y+4]\).

**Answer:**

\[
2\cdot3-3\cdot5+4=-5
\]

### Exercise 3: Expectation of a product

Let X = Y be a Bernoulli variable with success probability 1/2. Compute \(\mathbb{E}[XY]\) and \(\mathbb{E}[X]\mathbb{E}[Y]\).

**Answer:**

Since X = Y and X takes only 0 or 1, \(XY=X\). Hence \(\mathbb{E}[XY]=1/2\), while the product of the two expectations is \(1/4\). The two variables are dependent so the product cannot be factored.

### Exercise 4: Product of two independent variables

X and Y are independent, \(\mathbb{E}[X]=2\), \(\mathbb{E}[Y]=6\). Compute \(\mathbb{E}[XY]\), assuming the product is integrable.

**Answer:**

\[
\mathbb{E}[XY]=2\cdot6=12
\]

### Exercise 5: Covariance

Given \(\mathbb{E}[XY]=15\), \(\mathbb{E}[X]=3\), \(\mathbb{E}[Y]=4\). Compute the covariance.

**Answer:**

\[
\operatorname{Cov}(X,Y)=15-3\cdot4=3
\]

The covariance is positive.

### Exercise 6: Indicator variable

A is an event with probability 0.3. I_A is the indicator variable of A. Compute the expectation and variance of I_A.

**Answer:**

\[
\mathbb{E}[I_A]=0.3
\]

\[
\operatorname{Var}(I_A)=0.3(1-0.3)=0.21
\]

### Exercise 7: Number of events

There are three events with probabilities 0.2, 0.4, and 0.5 respectively. X is the number of events that occur. Compute \(\mathbb{E}[X]\).

**Answer:**

\[
\mathbb{E}[X]=0.2+0.4+0.5=1.1
\]

A result greater than 1 is valid because X counts the number of occurring events, not the indicator of the union.

### Exercise 8: Probability of at least one event

Still with the three events in Exercise 7. Can we compute the probability that at least one event occurs solely from the three marginal probabilities?

**Answer:**

Not in general. We need to know the intersections or have an independence assumption. The sum of marginal probabilities gives only the expected number of events.

### Exercise 9: Two draws without replacement

A box has two red cards and one blue card. X and Y are the indicator variables that the first and second draws are red, respectively. Compute \(\mathbb{E}[XY]\).

**Answer:**

\[
\mathbb{E}[XY]=P(\text{both red})
=\frac23\cdot\frac12=\frac13
\]

### Exercise 10: Two draws with replacement

With the same box, if the card is replaced after the first draw, what is the probability both draws are red?

**Answer:**

The two draws are independent:

\[
\mathbb{E}[XY]=\frac23\cdot\frac23=\frac49
\]

### Exercise 11: Number of colliding pairs

N keys are hashed independently and uniformly into B buckets. What is the expected number of colliding pairs?

**Answer:**

There are \(\binom N2\) pairs, each colliding with probability 1/B. By linearity:

\[
\mathbb{E}[X]=\binom N2/B
\]

There is no need to assume all pair indicator variables are independent.

### Exercise 12: Randomized quicksort

For a pair of keys with ranks i < j, what is the probability they are compared in randomized quicksort?

**Answer:**

\[
P(I_{ij}=1)=\frac{2}{j-i+1}
\]

because one of the two endpoints must be the first pivot chosen in the range from i to j.

### Exercise 13: Uncorrelatedness

X takes -1, 0, 1 uniformly and Y = X². Are X and Y independent? Can we have \(\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]\)?

**Answer:**

Not independent because Y is determined by X. However \(\mathbb{E}[X]=0\), \(\mathbb{E}[XY]=\mathbb{E}[X^3]=0\), so the product of the two expectations also equals 0. This is an example of dependent yet uncorrelated variables.

### Exercise 14: Variance of a sum

Given Var(X)=4, Var(Y)=9 and Cov(X,Y)=2. Compute Var(X+Y).

**Answer:**

\[
4+9+2\cdot2=17
\]

If covariance is omitted, one would wrongly calculate 13.

## 19. Workflow for solving expectation problems

When analyzing an algorithm with multiple random quantities, proceed through the steps:

1. Identify the sample space and source of randomness.
2. Define each random variable clearly.
3. Write the total cost or measured quantity as a sum, product, or other function.
4. If it is a finite sum, use linearity to split the expectation.
5. If it is a product, determine the joint distribution or check independence.
6. If the variables are dependent, use covariance or conditional expectation.
7. If counting events is needed, express via indicator variables.
8. If the number of steps is random, handle stopping and integrability conditions carefully.
9. If variance or threshold-exceedance probability is needed, analyze covariance and distribution further.
10. State clearly which assumptions the result depends on and which model it applies to.

### 19.1. Solution presentation template

A clear solution can be presented as:

- Let \(X_i\) be the cost or indicator variable of step i.
- Write the target sum \(T=\sum_iX_i\).
- Apply \(\mathbb{E}[T]=\sum_i\mathbb{E}[X_i]\).
- Compute each component expectation from the corresponding probability.
- If a product \(XY\) appears, write \(\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]+\operatorname{Cov}(X,Y)\).
- Set covariance to 0 only after proving independence or uncorrelatedness.
- Conclude the asymptotic order after simplifying the expression.

## 20. Conclusion on expectation of a sum versus expectation of a product

The expectation of a sum equals the sum of expectations because taking a weighted average distributes over addition. This property is linear and does not require the random variables to be independent. It allows analyzing total cost by splitting an algorithm into steps or counting events via indicator variables, even when steps depend on each other.

The expectation of a product is a different matter. In general, \(\mathbb{E}[XY]\) differs from \(\mathbb{E}[X]\mathbb{E}[Y]\). The covariance formula explains the difference:

\[
\mathbb{E}[XY]
=\mathbb{E}[X]\mathbb{E}[Y]+\operatorname{Cov}(X,Y)
\]

Independence is a sufficient condition for zero covariance when the necessary moments exist, yet uncorrelatedness does not imply independence. When variables are dependent, the joint distribution or conditional expectation can be used to compute accurately.

In algorithm analysis, take advantage of linearity to compute expected total comparisons, collisions, and total cost. When an expression contains a product of random quantities, check dependence before factoring expectation. Keeping this distinction clear ensures conclusions about performance and probability rest on a sound mathematical foundation.
