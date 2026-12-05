# Expectation and linearity without requiring independence

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also includes lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Probability in Analysis** chapter. When an algorithm has random behavior, we often cannot predict the exact number of comparisons, collisions, or steps a single run will perform. Instead, we model the cost using a random variable and compute the expectation.

A particularly useful property is **linearity of expectation**:

\[
\mathbb E[X_1+X_2+\cdots+X_n]
=\mathbb E[X_1]+\mathbb E[X_2]+\cdots+\mathbb E[X_n]
\]

This property holds even when the random variables depend on one another. We do not need to assume independence to add expectations. This makes analyzing many algorithms significantly easier: one can split the total cost into small indicators or components, compute the expectation of each part, and sum them up.

However, one must not generalize this property to every probability operation. To compute the expectation of a product, the probability of the intersection of two events, the variance, or concentration bounds, dependence relationships can be very important. This lesson will clarify this boundary with proofs, numerical examples, and applications in algorithm analysis.

## 1. Expectation of a random variable

A random variable is a numerical quantity determined by the outcome of a random experiment or process. In algorithm analysis, common quantities are:

- Number of comparisons in a run.
- Number of collisions of a hash function.
- Number of vertices visited.
- Number of times a specific operation occurs.
- Time or number of steps of a randomized algorithm.

The expectation is the probability-weighted average value of a random variable. It describes the long-run average over many executions under the same probability model.

### 1.1. Discrete random variables

If X takes discrete values x with probability \(P(X=x)\), the expectation is:

\[
\mathbb E[X]=\sum_x x\,P(X=x)
\]

The sum is taken over all possible values. For a non-negative random variable, the expectation can be finite or infinite; in typical running-time analysis, we usually need a finite expectation to obtain a useful bound.

For example, flip a fair coin and set X = 1 if heads appears, and X = 0 if tails appears. Then:

\[
P(X=1)=P(X=0)=\frac12
\]

and:

\[
\mathbb E[X]=1\cdot\frac12+0\cdot\frac12=\frac12
\]

### 1.2. Continuous random variables

If X has probability density f(x), the expectation is computed by the integral:

\[
\mathbb E[X]=\int_{-\infty}^{\infty}x f(x)\,dx
\]

provided the integral is properly defined and the expectation exists. The integral formula is the continuous version of the weighted sum.

In many algorithm analyses, the number of comparisons or steps is a non-negative integer, so a discrete model is usually sufficient.

### 1.3. Expectation does not have to be a possible outcome value

A random variable may take only integer values while its expectation is a real number. For example, the number of heads in one coin flip can be 0 or 1, yet the expectation is 0.5.

Expectation should not be interpreted as a prediction that a specific run will take an exact number of steps equal to the expectation. It is an average quantity over the distribution.

## 2. Linearity of expectation

For two random variables X and Y with finite expectations:

\[
\boxed{\mathbb E[X+Y]=\mathbb E[X]+\mathbb E[Y]}
\]

In general, for a finite number of random variables \(X_1,\ldots,X_n\) with finite expectations:

\[
\boxed{
\mathbb E\left[\sum_{i=1}^{n}X_i\right]
=\sum_{i=1}^{n}\mathbb E[X_i]
}
\]

If \(a_1,\ldots,a_n\) are constants:

\[
\mathbb E\left[\sum_{i=1}^{n}a_iX_i\right]
=\sum_{i=1}^{n}a_i\mathbb E[X_i]
\]

This is linearity: expectation distributes over addition and multiplication by constants.

### 2.1. Proof for two discrete variables

Suppose X and Y have joint distribution \(P(X=x,Y=y)\). We have:

\[
\begin{aligned}
\mathbb E[X+Y]
&=\sum_x\sum_y(x+y)P(X=x,Y=y)\\
&=\sum_x\sum_y xP(X=x,Y=y)
+\sum_x\sum_y yP(X=x,Y=y)\\
&=\sum_x xP(X=x)+\sum_y yP(Y=y)\\
&=\mathbb E[X]+\mathbb E[Y]
\end{aligned}
\]

The key step is using the marginal distributions:

\[
\sum_yP(X=x,Y=y)=P(X=x)
\]

and:

\[
\sum_xP(X=x,Y=y)=P(Y=y)
\]

We never factored the joint probability into a product:

\[
P(X=x,Y=y)\neq P(X=x)P(Y=y)
\]

in the general case. Such factoring is allowed only when X and Y are independent. The proof of linearity does not require that step.

### 2.2. General proof by summing over outcomes

Each random outcome \(\omega\) simultaneously determines the values \(X_1(\omega),\ldots,X_n(\omega)\). For a discrete distribution:

\[
\begin{aligned}
\mathbb E\left[\sum_iX_i\right]
&=\sum_\omega P(\omega)\sum_iX_i(\omega)\\
&=\sum_i\sum_\omega P(\omega)X_i(\omega)\\
&=\sum_i\mathbb E[X_i]
\end{aligned}
\]

We merely swapped the order of two finite sums. There is no independence assumption among the \(X_i\).

### 2.3. Case with coefficients

If the cost of component i is \(c_iX_i\), where \(c_i\) is a constant, then:

\[
\mathbb E[c_iX_i]=c_i\mathbb E[X_i]
\]

Therefore, if the total cost is:

\[
T=\sum_i c_iX_i
\]

we have:

\[
\mathbb E[T]=\sum_i c_i\mathbb E[X_i]
\]

This is how operations with different costs are handled. For example, an external memory access may be more expensive than a comparison in RAM; we assign the corresponding cost weights and add the expectations.

## 3. Independence and dependence: what changes?

Two random variables X and Y are independent if knowing the value of X does not change the probability distribution of Y. If they are dependent, the outcome of one variable provides information about the other.

Linearity of expectation holds in both cases. Independence is not a requirement for the expectation addition formula.

### 3.1. Two completely dependent variables

Flip a fair coin once. Set:

- X = 1 if the outcome is heads, otherwise X = 0.
- Y = 1 if that same outcome is heads, otherwise Y = 0.

Because X and Y are determined by the same flip, they are completely dependent; in fact X = Y on every outcome.

We have:

\[
\mathbb E[X]=\mathbb E[Y]=\frac12
\]

and:

\[
\mathbb E[X+Y]=
0\cdot\frac12+2\cdot\frac12=1
\]

At the same time:

\[
\mathbb E[X]+\mathbb E[Y]=\frac12+\frac12=1
\]

The linearity formula still holds even though the two variables are not independent.

### 3.2. Two negatively dependent variables

Flip a fair coin and set X = 1 if the outcome is heads, Y = 1 if the outcome is tails. Then exactly one variable is always equal to 1:

\[
X+Y=1
\]

X and Y are dependent because knowing X = 1 implies Y = 0 with certainty. We still have:

\[
\mathbb E[X+Y]=1
=\frac12+\frac12
\]

This example shows that dependence can make variables vary in opposite directions; linearity remains unchanged.

### 3.3. Comparison with two independent coins

If we flip two independent coins and let X, Y be the heads indicators of each coin, we also have:

\[
\mathbb E[X+Y]=\frac12+\frac12=1
\]

The distribution of the sum in the independent case differs from the case where the two variables are identical or always complement each other. However, the expectation of the sum is still 1.

In other words, dependence can change the distribution of the sum, the variance, and the probabilities of attaining specific values, but it does not change the expectation of the sum.

### 3.4. What conditions are actually required

For a finite sum, the standard condition is that the variables have finite existing expectations. They do not need to be independent, do not need to have the same distribution, and do not need to have the same expectation.

The variables may:

- Have different distributions.
- Have different variances.
- Be positively or negatively dependent.
- Be defined from the same source of randomness.
- Be strongly correlated.

As long as the necessary expectations exist, we can still add the expectations.

## 4. Indicator variables

An indicator variable is a very useful tool for applying linearity. For an event A, define:

\[
I_A=
\begin{cases}
1,&\text{if A occurs}\\
0,&\text{if A does not occur}
\end{cases}
\]

The expectation of an indicator variable is:

\[
\begin{aligned}
\mathbb E[I_A]
&=1\cdot P(A)+0\cdot P(\overline A)\\
&=\boxed{P(A)}
\end{aligned}
\]

Because of this, the expectation of a counting quantity can be computed by summing the probabilities of the individual events.

### 4.1. Counting the number of occurring events

Suppose there are n events \(A_1,\ldots,A_n\). Let N be the number of events that occur:

\[
N=\sum_{i=1}^{n}I_{A_i}
\]

Applying linearity:

\[
\begin{aligned}
\mathbb E[N]
&=\mathbb E\left[\sum_{i=1}^{n}I_{A_i}\right]\\
&=\sum_{i=1}^{n}\mathbb E[I_{A_i}]\\
&=\boxed{\sum_{i=1}^{n}P(A_i)}
\end{aligned}
\]

The events \(A_i\) do not need to be independent. This is one of the most important applications of linearity.

### 4.2. Example: number of heads

Flip a fair coin n times. Let \(A_i\) be the event that the i-th flip is heads and \(I_i\) be the corresponding indicator.

Number of heads:

\[
H=\sum_{i=1}^{n}I_i
\]

Each flip has probability 1/2 of heads, so:

\[
\mathbb E[H]=\sum_{i=1}^{n}\frac12=\frac n2
\]

In this example the flips are independent, but the proof of expectation n/2 uses only the marginal probability of each flip and linearity.

If the outcomes were dependent while each flip still had probability 1/2 of heads, the expected number of heads would still be n/2.

### 4.3. Example: number of isolated vertices in a random graph

Consider a random graph \(G(n,p)\): each edge between a pair of distinct vertices is included independently with probability p.

Set \(I_v=1\) if vertex v is isolated, meaning no edge connects v to another vertex. For a vertex v, there are n−1 potential edges incident to it. The probability all of them are absent is:

\[
P(I_v=1)=(1-p)^{n-1}
\]

Let Z be the total number of isolated vertices:

\[
Z=\sum_{v\in V}I_v
\]

It follows that:

\[
\boxed{\mathbb E[Z]=n(1-p)^{n-1}}
\]

The isolation indicators are not independent: the event that u is isolated and the event that v is isolated both depend on whether the edge \(\{u,v\}\) exists. Even so, we still sum the expectation of each indicator without needing the joint distribution.

This is a classic example of computing the expectation of a global quantity from mutually dependent local components.

## 5. Application: expected number of used bins

Suppose n items are placed randomly into m bins. Each item independently chooses a bin and all bins have equal probability of being chosen.

We want to compute the expected number of bins that have at least one item.

For each bin j, define:

\[
I_j=
\begin{cases}
1,&\text{if bin j has at least one item}\\
0,&\text{if bin j is empty}
\end{cases}
\]

The number of used bins is:

\[
U=\sum_{j=1}^{m}I_j
\]

A bin is empty if none of the n items choose it. The probability an item does not choose bin j is \(1-1/m\), so:

\[
P(I_j=1)=1-\left(1-\frac1m\right)^n
\]

From linearity:

\[
\boxed{
\mathbb E[U]
=m\left[1-\left(1-\frac1m\right)^n\right]
}
\]

The indicators \(I_j\) depend on each other because the total number of items placed is n. If one bin receives many items, the remaining bins have fewer opportunities to receive items. Yet we do not need to compute the dependence to find the expected number of used bins.

### 5.1. Limit when the number of items is large

When n and m are large, the ratio n/m can determine the expected number of used bins. Using the approximation:

\[
\left(1-\frac1m\right)^n\approx e^{-n/m}
\]

we have:

\[
\mathbb E[U]\approx m(1-e^{-n/m})
\]

If n is much smaller than m, the number of used bins is approximately n. If n is much larger than m, the number of used bins approaches m.

### 5.2. Connection to hashing

In a hash table, multiple keys mapping to the same slot or bucket create collisions. Indicators can be used to count:

- The number of non-empty buckets.
- The number of buckets containing at least two keys.
- The number of colliding pairs of keys.
- The number of buckets whose length exceeds a threshold.

For each counting quantity, we write it as a sum of indicators and then add the probabilities of the individual events. There is no need to assume the indicators are independent to compute the total expectation.

## 6. Application: expected number of colliding pairs

Suppose n keys are hashed independently and uniformly into m buckets. For each pair of keys i, j, set \(C_{ij}=1\) if the two keys land in the same bucket.

The probability pair i, j collides is:

\[
P(C_{ij}=1)=\frac1m
\]

Total number of colliding pairs:

\[
C=\sum_{1\leq i<j\leq n}C_{ij}
\]

There are \(\binom n2\) pairs of keys. By linearity:

\[
\begin{aligned}
\mathbb E[C]
&=\sum_{1\leq i<j\leq n}\mathbb E[C_{ij}]\\
&=\binom n2\frac1m\\
&=\boxed{\frac{n(n-1)}{2m}}
\end{aligned}
\]

### 6.1. Collision indicators are mutually dependent

Consider three keys a, b, c. The event that a collides with b and the event that a collides with c both depend on the bucket assigned to key a. Thus the pair indicators are not independent in general.

However, the expected total number of colliding pairs is still the sum of the expectations of each indicator. We do not need to compute the joint probability of two pairs colliding simultaneously to obtain the result above.

### 6.2. Expected number of colliding pairs does not give the maximum bucket length

Two hash tables can have the same expected number of colliding pairs yet different collision distributions. One table might have many evenly spread collisions; another might have one very long bucket.

The total expectation is a useful average quantity, but it does not automatically describe the probability of an overloaded bucket or the maximum length. To obtain probabilistic guarantees, one must analyze variance or tail bounds further.

## 7. Applications in randomized algorithm analysis

A randomized algorithm often has a total cost that is the sum of many events: whether a comparison occurs, whether a branch is taken, or whether an element is sampled.

Splitting the cost into indicator variables avoids having to describe the full joint distribution of all steps.

### 7.1. Counting comparisons

Suppose an algorithm may compare pairs of elements i, j. Set \(I_{ij}=1\) if that pair is compared during the run, and 0 otherwise.

Total number of comparisons:

\[
C=\sum_{i<j}I_{ij}
\]

Therefore:

\[
\mathbb E[C]=\sum_{i<j}P(I_{ij}=1)
\]

Comparison events can be strongly dependent because the same pivot or recursive branch affects multiple pairs. Linearity still applies.

For example, in a randomized Quicksort model on distinct keys, if two keys with ranks i < j are compared with probability \(2/(j-i+1)\), we can sum the probabilities over all pairs to obtain the expected total number of comparisons. The fact that pair indicators depend on each other does not prevent summing expectations.

### 7.2. Counting loop iterations

Suppose an algorithm has at most M possible iterations. Set \(I_t=1\) if iteration t is actually executed, and 0 otherwise. Number of iterations:

\[
L=\sum_{t=1}^{M}I_t
\]

It follows that:

\[
\mathbb E[L]=\sum_{t=1}^{M}P(I_t=1)
\]

Later iterations often depend on the state produced by earlier iterations. The formula still holds.

If each iteration has a fixed cost c_t, total cost:

\[
T=\sum_{t=1}^{M}c_tI_t
\]

and:

\[
\mathbb E[T]=\sum_{t=1}^{M}c_tP(I_t=1)
\]

This is a general model for operations with non-uniform costs.

### 7.3. Running time when the number of steps has no fixed bound

Some algorithms have a random number of steps without a fixed bound M. When each step's cost is non-negative, we can write:

\[
T=\sum_{t=1}^{\infty}I_t
\]

where I_t indicates whether step t occurs. For non-negative variables, the monotone convergence theorem allows exchanging expectation and summation under appropriate conditions:

\[
\mathbb E[T]=\sum_{t=1}^{\infty}\mathbb E[I_t]
=\sum_{t=1}^{\infty}P(I_t=1)
\]

If each step has a non-negative cost c_t, replace I_t with \(c_tI_t\). One must check that the sum of expectations converges; otherwise, the expected time could be infinite.

## 8. Why does linearity not need independence while other calculations do?

Linearity involves only the expectation of a sum. Several other quantities depend on how variables vary together or occur together.

### 8.1. Expectation of a product

In general:

\[
\mathbb E[XY]\neq\mathbb E[X]\mathbb E[Y]
\]

If X and Y are independent and the integrable expectations are appropriate, we can write:

\[
\mathbb E[XY]=\mathbb E[X]\mathbb E[Y]
\]

But if they are dependent, the equality can be false.

For example, let X = Y be the heads indicator of a fair coin. Then X² = X, so:

\[
\mathbb E[XY]=\mathbb E[X^2]=\frac12
\]

whereas:

\[
\mathbb E[X]\mathbb E[Y]=\frac14
\]

### 8.2. Variance of a sum

Variance measures fluctuation around the expectation. For two variables:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
\]

Where:

\[
\operatorname{Cov}(X,Y)
=\mathbb E[XY]-\mathbb E[X]\mathbb E[Y]
\]

If X and Y are independent, the covariance is 0. If not independent, the covariance term can be positive or negative.

For n variables:

\[
\operatorname{Var}\left(\sum_iX_i\right)
=\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\]

Therefore, adding variances as if the variables were independent can lead to wrong results.

### 8.3. Probability of intersection

To compute the probability that two events occur together, we need:

\[
P(A\cap B)
\]

Only when A and B are independent can this be replaced by:

\[
P(A\cap B)=P(A)P(B)
\]

Linearity of expectation does not provide this formula. If we need to analyze the probability that an algorithm simultaneously encounters two conditions, we must examine the dependence relationship or use an appropriate bound.

### 8.4. Concentration bounds

Inequalities such as Chernoff usually require independence or specially structured dependence conditions. Markov only needs a non-negative variable and a finite expectation:

\[
P(X\geq a)\leq\frac{\mathbb E[X]}a
\]

with a > 0. However, the Markov bound can be quite loose.

Thus, expectation is the first step in describing average cost; to conclude that a run stays close to the expectation with high probability, we need additional information about the distribution, variance, independence, or dependence structure.

## 9. Expectation is not a guarantee for a single run

Suppose an algorithm has running time T and:

\[
\mathbb E[T]=100
\]

That does not mean every run takes about 100 steps. Most runs might be very fast while a few runs are extremely slow; or the running time might be concentrated around 100. Both situations can have the same expectation.

To evaluate an algorithm, we must distinguish:

- **Expectation:** average cost under the probability model.
- **Worst-case:** largest cost over all inputs or random choices considered.
- **High probability:** a bound holding with probability at least \(1-\delta\).
- **Quantile:** a value that a specified fraction of runs do not exceed.
- **Variance:** level of fluctuation around the expectation.

### 9.1. Example of low expectation with a long tail

Suppose T equals 1 with probability 0.99 and equals 100 with probability 0.01. Then:

\[
\mathbb E[T]=0.99(1)+0.01(100)=1.99
\]

The expectation is less than 2, yet 1% of runs still cost 100 units. If an application has a p99 latency requirement or cannot exceed a threshold, reporting only the expectation is insufficient.

### 9.2. Markov gives a simple probabilistic guarantee

For non-negative T with finite expectation:

\[
P(T\geq a)\leq\frac{\mathbb E[T]}a
\]

For example, if \(\mathbb E[T]=100\), we only deduce:

\[
P(T\geq1000)\leq0.1
\]

This bound is valid but can be loose. To get a better bound, we usually need additional information such as variance or independence.

## 10. Workflow for applying linearity of expectation

When analyzing a randomized algorithm, perform these steps:

1. **Identify the target variable:** number of comparisons, number of collisions, number of visited vertices, or total time?
2. **Write the target variable as a sum:** decompose it into components or indicator variables that are easy to analyze.
3. **Define the events:** describe precisely when each indicator equals 1.
4. **Compute marginal probabilities:** find \(P(I_i=1)\) for each component.
5. **Sum expectations:** use \(\mathbb E[\sum I_i]=\sum P(I_i=1)\).
6. **Do not assume independence unnecessarily:** no joint distribution is needed if only computing the total expectation.
7. **Include cost coefficients:** if component i has cost c_i, use \(c_iI_i\).
8. **Check finite expectations:** for finite sums, check each component; for infinite sums, ensure appropriate convergence conditions.
9. **Distinguish objectives:** expectation does not by itself yield worst-case or high-probability guarantees.
10. **If variance is needed:** compute the covariances; drop them only when justified.
11. **If joint probabilities are needed:** check independence or model the dependence.
12. **State the random model clearly:** random input, random choices of the algorithm, or both.

### 10.1. Solution presentation template

A concise and rigorous solution can follow this template:

- Let \(I_i\) be the indicator for event i.
- Write the target quantity \(X=\sum_i I_i\).
- Compute \(\mathbb E[I_i]=P(A_i)\).
- Apply linearity:
  \[
  \mathbb E[X]=\sum_iP(A_i)
  \]
- Conclude and state the assumptions of the probability model.

If the indicators are dependent, one can note explicitly that linearity does not require independence. This sentence avoids an unnecessary proof step or an invalid assumption.

## 11. Common mistakes

**Thinking independence is required to add expectations.** This is a common misconception. Linearity holds for variables with finite expectations even when dependent.

**Splitting a joint probability into a product without independence.** One must not write \(P(A\cap B)=P(A)P(B)\) without proving A and B are independent.

**Assuming indicators are always independent.** Events such as two vertices both being isolated, two pairs of keys colliding, or two slots being occupied can depend on each other.

**Adding variances just like adding expectations.** The variance of a sum contains covariance terms. Ignoring them when variables are dependent can be wrong.

**Using expectation to conclude worst-case.** Expectation describes the average over a distribution and does not bound every run without additional reasoning.

**Thinking expectation must be a possible outcome value.** Expectation can be a real number like 0.5 even if the variable only takes 0 or 1.

**Forgetting marginal probabilities.** To use indicator variables, one needs the exact event probability of each component, not the joint distribution of all indicators.

**Ignoring cost weights.** If operations have different costs, the total number of operations does not necessarily equal the total time. Use the sum \(c_iI_i\).

**Using finite-sum formulas for infinite series without conditions.** For infinite sums, one must ensure non-negativity or integrability conditions that allow exchanging sum and expectation.

**Confusing independence with uncorrelatedness.** Independence implies zero covariance when moments exist, but zero covariance does not necessarily imply independence.

**Inferring concentration bounds solely from expectation.** Obtaining high-probability guarantees requires additional inequalities and appropriate assumptions.

## 12. Self-check exercises

**Exercise 1.** State linearity of expectation for two random variables X and Y.

**Exercise 2.** Does linearity require X and Y to be independent? Explain briefly.

**Exercise 3.** Flip a fair coin once. Set both X and Y equal to 1 if heads appears, and 0 otherwise. Compute \(\mathbb E[X+Y]\).

**Exercise 4.** Flip a fair coin. Let X be the heads indicator and Y be the tails indicator. Compute the expectation of the sum and explain the dependence relationship.

**Exercise 5.** Given n events \(A_i\) with probabilities \(p_i\). Write the expected number of occurring events.

**Exercise 6.** In a random graph G(n,p), compute the expected number of isolated vertices.

**Exercise 7.** Place n keys independently and uniformly into m buckets. Compute the expected number of colliding pairs of keys.

**Exercise 8.** Why do we not need to assume bucket indicators are independent to compute the expected number of used buckets?

**Exercise 9.** An algorithm has total cost \(T=\sum_i c_iI_i\). Write the formula for the expectation of T.

**Exercise 10.** State the variance formula for X+Y and indicate which quantity reflects dependence.

**Exercise 11.** If \(\mathbb E[T]=100\) with T non-negative, use Markov to bound \(P(T\geq500)\).

**Exercise 12.** Why does \(O(n)\) expectation not by itself prove that the running time is \(O(n)\) with high probability?

### Suggested answers

1. \(\mathbb E[X+Y]=\mathbb E[X]+\mathbb E[Y]\), if the expectations exist finitely.
2. No. The proof uses marginal distributions or summing over outcomes; it does not factor joint probabilities into products.
3. X = Y is the heads indicator, so \(\mathbb E[X+Y]=2(1/2)=1\).
4. X+Y always equals 1, so the expectation is 1. The two variables are dependent because if X=1 then Y=0 and vice versa.
5. If \(N=\sum_i I_{A_i}\), then \(\mathbb E[N]=\sum_i p_i\), without needing the events to be independent.
6. Each vertex is isolated with probability \((1-p)^{n-1}\), so the expectation is \(n(1-p)^{n-1}\).
7. There are \(\binom n2\) pairs, each colliding with probability 1/m. The expectation is \(n(n-1)/(2m)\).
8. Write the number of used buckets as a sum of indicators. Linearity adds the expectation of each indicator without needing an independence relation.
9. \(\mathbb E[T]=\sum_i c_i\mathbb E[I_i]=\sum_i c_iP(I_i=1)\).
10. \(\operatorname{Var}(X+Y)=\operatorname{Var}(X)+\operatorname{Var}(Y)+2\operatorname{Cov}(X,Y)\). Covariance captures linear dependence.
11. \(P(T\geq500)\leq100/500=0.2\).
12. Expectation controls only the mean. Obtaining a high-probability bound requires more information about variance, distribution tails, independence, or dependence structure.

## Conclusion

Linearity of expectation allows splitting a total quantity into simple components and adding their expectations:

\[
\mathbb E\left[\sum_iX_i\right]=\sum_i\mathbb E[X_i]
\]

The independence condition is not required. Thus, we can use indicator variables to compute the expected number of occurring events, used bins, colliding pairs, isolated vertices, or comparisons even when the events depend on each other.

What requires caution is not transferring this property to multiplication, variance, intersection probabilities, or concentration bounds. Those quantities can depend on the correlation structure. When analyzing an algorithm, express the total cost as component variables, compute marginal probabilities, sum expectations, and state clearly when additional independence assumptions are needed to go beyond expectation.
