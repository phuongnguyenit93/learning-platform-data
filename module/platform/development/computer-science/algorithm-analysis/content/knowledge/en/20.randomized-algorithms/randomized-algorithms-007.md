# Finding extrema in random order and record update counts

When scanning a sequence to find the maximum value, we only need to change the **best** variable when encountering an element greater than all elements seen previously. Such an element is called a **record maximum** (new high record). If the order of the elements is a uniformly random permutation of distinct keys, the probability that the \(i\)-th position creates a new record maximum is:

\[
P(\text{position }i\text{ is a record})=\frac{1}{i}.
\]

Therefore, the number of updates to the maximum value has an expectation equal to the harmonic sum:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
=\Theta(\log n).
\]

A similar result holds for finding the minimum value. If we track both the minimum and the maximum, each position after the first has probability \(2/i\) of changing one of the two extrema; the expected number of updates of both variables is \(2(H_n-1)\), not counting the two initializations at the first element.

The important point is to distinguish the **number of comparisons** from the **number of record updates**. The algorithm still must read the entire sequence and perform \(\Theta(n)\) comparisons. Random order reduces the number of times the extremum value is recorded to \(O(\log n)\) in expectation; it does not turn exact extremum finding into an algorithm that reads only \(O(\log n)\) elements.

This lesson belongs to the **Randomized Algorithms** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. The content below uses ranks in a random permutation to model record updates, computes expectation and variance, and explains the limits of the results when the input order is not random.

## 1. The problem and the random model

Given a sequence of \(n\) distinct keys:

\[
A=(a_1,a_2,\ldots,a_n).
\]

We scan the sequence from left to right and want to find the maximum value. After reading the first \(i\) elements, let:

\[
M_i=\max(a_1,a_2,\ldots,a_i).
\]

Position \(i\) is a **new record maximum** if:

\[
a_i>M_{i-1},
\]

with the convention that the first position is always a record because there are no preceding elements.

Similarly, position \(i\) is a **new record minimum** if:

\[
a_i<\min(a_1,\ldots,a_{i-1}).
\]

We analyze the number of records when the order of the elements is a uniformly random permutation of \(n\) keys. This can arise in two ways:

- The input is naturally generated in uniformly random order.
- The algorithm actively shuffles the input using a uniform shuffle before scanning.

In both cases, each of the \(n!\) permutations has probability \(1/n!\).

### 1.1. Why assume distinct keys?

When keys are distinct, among the first \(i\) elements there is always exactly one largest element and one smallest element. If the order is uniformly random, each element is equally likely to occupy the largest or smallest position in the prefix.

If there are duplicate keys, the result depends on how a record is defined:

- Using strict comparison \(>\), an element equal to the current maximum does not create a new record.
- Using \(\ge\), a repeated value may be counted as a new record.
- Ties can be broken using a unique index to form a total order, though in that case the tie-breaking rule must be stated explicitly.

To keep the formulas in this lesson simple, we assume distinct keys. For data with duplicates, one must adjust the model or use an appropriate tie-breaking order.

### 1.2. Three quantities to keep separate

When analyzing an extremum-scanning algorithm, distinguish:

1. **Number of elements read:** always \(n\).
2. **Number of comparisons:** for simple maximum finding, exactly \(n-1\).
3. **Number of record updates:** depends on the order; can range from 1 to \(n\), and has expectation \(H_n\) for a random permutation.

The third quantity is the random variable we focus on studying.

## 2. The maximum-scanning algorithm

Pseudocode for finding the maximum value:

~~~text
FIND_MAX(A):
    best = A[1]
    record_count = 1

    for i = 2 to n:
        if A[i] > best:
            best = A[i]
            record_count = record_count + 1

    return best, record_count
~~~

The algorithm is correct for every input order. After processing position \(i\), the variable **best** equals the maximum value in the prefix \(A[1..i]\).

### 2.1. Loop invariant

Before starting the iteration at position \(i\), the invariant is:

\[
best=\max(a_1,\ldots,a_{i-1}).
\]

When processing \(a_i\):

- If \(a_i>best\), the new element is larger than all preceding elements; update **best = A[i]**.
- If \(a_i<best\), the maximum of the prefix does not change.

After the iteration, we have:

\[
best=\max(a_1,\ldots,a_i).
\]

The invariant holds at the initial step because **best = A[1]**. By induction, after the last iteration, **best** is the maximum of the entire sequence.

### 2.2. Cost in the operation model

For \(n\ge1\):

- Reading the first element and initializing **best**: once.
- Performing exactly \(n-1\) comparisons between the new element and the current maximum.
- Overwriting **best** exactly \(R_n-1\) times, where \(R_n\) is the number of record maxima including the first element.
- Using \(O(1)\) auxiliary memory if only the maximum and the counter are stored.

Therefore, the total time remains \(\Theta(n)\). The probabilistic result will show that the expected number of times **best** is overwritten is \(\Theta(\log n)\).

## 3. Probability that a position is a record maximum

Consider the first \(i\) elements:

\[
a_1,a_2,\ldots,a_i.
\]

Because the order is a uniformly random permutation and the keys are distinct, the largest element among the first \(i\) elements is equally likely to be at any position in \(1,\ldots,i\).

Since there is only one largest element, the probability that it lies at position \(i\) is:

\[
\boxed{
P(a_i=\max(a_1,\ldots,a_i))=\frac1i.
}
\]

This is precisely the probability that position \(i\) creates a new record maximum:

\[
P(I_i=1)=\frac1i,
\]

where \(I_i\) is the indicator variable:

\[
I_i=
\begin{cases}
1,&\text{if position }i\text{ is a record maximum},\\
0,&\text{otherwise.}
\end{cases}
\]

For \(i=1\), we have \(P(I_1=1)=1\), consistent with \(1/i=1\).

### 3.1. Example with four elements

Suppose the four keys are \(2,5,8,11\), but the order is shuffled uniformly at random. At the third position, the three possible ranks among the first three elements occupy the last position symmetrically. The third element is the largest among the first three elements with probability:

\[
P(I_3=1)=\frac13.
\]

We do not need to know which specific values appear; what matters is that its rank within the prefix is uniformly distributed.

### 3.2. Probability that position i does not create a record

Taking the complementary event:

\[
P(I_i=0)=1-\frac1i=\frac{i-1}{i}.
\]

The later the position, the smaller the probability of creating a new record. An element at a late position must exceed many preceding elements, so its chance of becoming a new maximum decreases as \(1/i\).

## 4. Expected number of record maxima

Let the total number of record maxima in the sequence be:

\[
R_n=\sum_{i=1}^{n}I_i.
\]

Using linearity of expectation:

\[
E[R_n]
=
E\left[\sum_{i=1}^{n}I_i\right]
=
\sum_{i=1}^{n}E[I_i].
\]

Because \(I_i\) is an indicator variable, \(E[I_i]=P(I_i=1)=1/i\). Therefore:

\[
\boxed{
E[R_n]
=
\sum_{i=1}^{n}\frac1i
=
H_n.
}
\]

This is the \(n\)-th harmonic number.

### 4.1. Asymptotic approximation

The harmonic number has the expansion:

\[
H_n
=
\ln n+\gamma+\frac{1}{2n}
-\frac{1}{12n^2}
+O\left(\frac1{n^4}\right),
\]

where \(\gamma\) is the Euler–Mascheroni constant, approximately \(0.57721\).

Therefore:

\[
\boxed{E[R_n]=\Theta(\log n).}
\]

If an exact constant is not needed, an integral bound shows:

\[
\ln(n+1)\le H_n\le1+\ln n.
\]

Thus, the expected number of maximum updates grows very slowly with input size.

### 4.2. Number of maximum overwrites

The first element initializes **best**, rather than overwriting an existing value. If we count only updates after initialization, denoted \(U_n\), then:

\[
U_n=R_n-1.
\]

Hence:

\[
\boxed{
E[U_n]=H_n-1=\Theta(\log n).
}
\]

It is important to state clearly whether we are counting records including the first element or only changes to the maximum value after initialization. The two quantities differ by exactly one.

## 5. Expected number of record minima

A similar argument applies to the minimum.

Let \(J_i=1\) if the element at position \(i\) is smaller than all preceding elements, and \(J_i=0\) otherwise. Among the first \(i\) elements, the smallest element has probability \(1/i\) of being in the last position:

\[
P(J_i=1)=\frac1i.
\]

Let \(L_n\) be the number of record minima, including the first element. Then:

\[
\boxed{
E[L_n]=H_n.
}
\]

If counting only updates to the minimum variable after initialization:

\[
E[\text{number of min updates}]=H_n-1.
\]

The maximum and the minimum have the same expected number of records, by rank symmetry in a random permutation.

## 6. Tracking both maximum and minimum

We can simultaneously find:

\[
M_i=\max(a_1,\ldots,a_i),
\qquad
m_i=\min(a_1,\ldots,a_i).
\]

Initialize both with the first element. For each subsequent element:

- If it is greater than \(M_{i-1}\), update the maximum.
- If it is less than \(m_{i-1}\), update the minimum.

Because the keys are distinct, at any position \(i\ge2\), a new element cannot be simultaneously greater than the old maximum and less than the old minimum. The two update events are mutually exclusive.

The probability of updating the maximum is \(1/i\), and the probability of updating the minimum is also \(1/i\). Therefore, the probability of updating at least one of the two extrema is:

\[
P(\text{an update occurs at }i)=\frac2i,
\qquad i\ge2.
\]

Let \(U_i^{\text{both}}\) be the indicator variable for whether the maximum or minimum is updated at position \(i\). The total number of updates after initialization is:

\[
U_n^{\text{both}}=\sum_{i=2}^{n}U_i^{\text{both}}.
\]

It follows that:

\[
\begin{aligned}
E[U_n^{\text{both}}]
&=\sum_{i=2}^{n}\frac2i\\
&=2(H_n-1).
\end{aligned}
\]

Thus:

\[
\boxed{
E[U_n^{\text{both}}]=2(H_n-1)=\Theta(\log n).
}
\]

If we count the two initial assignments **min = A[1]** and **max = A[1]** as two initializations, the total number of assignments to the two variables has expectation:

\[
2+2(H_n-1)=2H_n.
\]

If we count the number of positions that create an extremum record, where the first position is counted only once even though it initializes both variables, the expectation is:

\[
1+2(H_n-1)=2H_n-1.
\]

These three counts differ by convention, so the quantity must be specified before reporting results.

## 7. Variance and independence of record maxima

Expectation describes the average number of records. We can describe fluctuation using variance.

For a uniformly random permutation of distinct keys, the record-maximum indicator variables:

\[
I_1,I_2,\ldots,I_n
\]

are independent Bernoulli random variables with:

\[
P(I_i=1)=\frac1i.
\]

One way to see this is to look at the relative rank of the \(i\)-th element within the prefix \(1,\ldots,i\). This rank is uniformly distributed over \(1,\ldots,i\), and the sequence of relative ranks across positions can be viewed as independent choices from sets of the corresponding sizes. A record maximum occurs precisely when the relative rank is the largest.

### 7.1. Variance of the number of record maxima

Since:

\[
R_n=\sum_{i=1}^{n}I_i
\]

and the \(I_i\) are independent:

\[
\operatorname{Var}(R_n)
=
\sum_{i=1}^{n}\operatorname{Var}(I_i).
\]

A Bernoulli variable has variance \(p(1-p)\). Therefore:

\[
\begin{aligned}
\operatorname{Var}(R_n)
&=\sum_{i=1}^{n}
\frac1i\left(1-\frac1i\right)\\
&=\sum_{i=1}^{n}\left(\frac1i-\frac1{i^2}\right).
\end{aligned}
\]

It follows that:

\[
\boxed{
\operatorname{Var}(R_n)
=
H_n-H_n^{(2)},
}
\]

where:

\[
H_n^{(2)}=\sum_{i=1}^{n}\frac1{i^2}.
\]

When \(n\) is large, \(H_n\sim\ln n+\gamma\) and \(H_n^{(2)}\) approaches \(\pi^2/6\). Therefore:

\[
\operatorname{Var}(R_n)=\ln n+O(1).
\]

The standard deviation has order:

\[
\sigma(R_n)=\Theta(\sqrt{\log n}).
\]

### 7.2. Why is independence useful?

Linearity of expectation does not require independence. Knowing only the probability that each position creates a record is enough to deduce \(E[R_n]=H_n\).

However, when computing variance as the sum of individual variances, we need to control covariances. The independence of the record-maximum indicators makes all covariances 0, allowing the variance formula to simplify to the sum:

\[
\sum_i\frac1i\left(1-\frac1i\right).
\]

One should not infer that all events involving record maxima and minima are independent of one another. The independence stated above applies to the sequence of record-maximum indicators; the high and low indicators at the same position are mutually exclusive.

## 8. Distribution of the number of record maxima

Because the indicators are independent and \(I_i\sim\operatorname{Bernoulli}(1/i)\), the probability generating function of \(R_n\) is:

\[
\begin{aligned}
E[z^{R_n}]
&=E\left[z^{\sum_i I_i}\right]\\
&=\prod_{i=1}^{n}E[z^{I_i}]\\
&=\prod_{i=1}^{n}
\left(1-\frac1i+\frac zi\right)\\
&=\prod_{i=1}^{n}\left(1+\frac{z-1}{i}\right).
\end{aligned}
\]

Therefore:

\[
\boxed{
E[z^{R_n}]
=
\frac{z(z+1)(z+2)\cdots(z+n-1)}{n!}.
}
\]

The coefficients of this polynomial are related to the unsigned Stirling numbers of the first kind. Specifically:

\[
P(R_n=r)=\frac{c(n,r)}{n!},
\]

where \(c(n,r)\) is the number of permutations of \(n\) elements with exactly \(r\) cycles, which also equals the number of permutations with exactly \(r\) left-to-right records.

Stirling numbers are not needed to prove the expectation, but they give the full distribution of the number of records, not just the mean.

### 8.1. Probability of having exactly one record maximum

There is exactly one record maximum when the first element is the maximum of the entire sequence. In a uniform permutation, each element has probability \(1/n\) of being the largest and its position is uniformly distributed. Thus:

\[
P(R_n=1)=\frac1n.
\]

This can also be deduced from independence:

\[
\begin{aligned}
P(R_n=1)
&=\prod_{i=2}^{n}\left(1-\frac1i\right)\\
&=\prod_{i=2}^{n}\frac{i-1}{i}\\
&=\frac1n.
\end{aligned}
\]

### 8.2. Probability of having many records

The generating function allows computing the probabilities \(P(R_n=r)\) by expanding the polynomial. In practice, we usually only need the expectation and variance; the full distribution is useful when evaluating the probability that a single run exceeds a specific threshold number of updates.

## 9. Concrete example: scanning a permutation

Consider the sequence:

\[
(4,1,7,3,9,2,8,6,10,5).
\]

The record maxima are, in order:

- Position 1: value 4, the first record.
- Position 3: value 7, greater than the previous maximum of 4.
- Position 5: value 9, greater than the previous maximum of 7.
- Position 9: value 10, greater than the previous maximum of 9.

Thus, the number of record maxima including the first element is:

\[
R_{10}=4.
\]

The number of times the maximum variable is overwritten after initialization is 3.

The record minima are:

- Position 1: value 4.
- Position 2: value 1.

Hence \(L_{10}=2\), and there is only one minimum update after initialization.

This example only illustrates how to count. Not every permutation of 10 elements has exactly 4 record maxima; the expected value is:

\[
E[R_{10}]=H_{10}\approx2.929.
\]

The number of records in a single run can be larger or smaller than the expectation.

## 10. Example computing expectation for a specific n

For \(n=5\):

\[
H_5=1+\frac12+\frac13+\frac14+\frac15
=\frac{137}{60}
\approx2.2833.
\]

Therefore:

- Expected number of record maxima, including the first element: about 2.2833.
- Expected number of maximum updates after initialization: about 1.2833.
- Expected number of record minima: about 2.2833.
- Expected number of minimum updates after initialization: about 1.2833.
- Expected total number of min and max updates after initialization: about 2.5667.

The count is an integer variable in each run; the expectation can be a decimal because it is a weighted average over many permutations.

## 11. Comparison cost and update cost

This is the most easily misunderstood point of the problem.

### 11.1. Finding the maximum

The maximum-finding algorithm performs one comparison at each position from 2 to \(n\). Therefore:

\[
C_{\text{compare}}=n-1.
\]

The number of updates after initialization is \(R_n-1\), so:

\[
E[C_{\text{update}}]=H_n-1.
\]

If a comparison and a write have different costs, we can model:

\[
C_{\text{total}}
=
c_{\text{cmp}}(n-1)
+
c_{\text{write}}(R_n-1)
+
c_{\text{read}}n.
\]

Taking expectation:

\[
E[C_{\text{total}}]
=
c_{\text{cmp}}(n-1)
+
c_{\text{write}}(H_n-1)
+
c_{\text{read}}n.
\]

If reads and comparisons both have positive constant costs, the linear term dominates and the total time remains \(\Theta(n)\).

### 11.2. Finding both min and max with two checks

Pseudocode:

~~~text
FIND_MIN_MAX(A):
    min_value = A[1]
    max_value = A[1]

    min_updates = 0
    max_updates = 0

    for i = 2 to n:
        if A[i] > max_value:
            max_value = A[i]
            max_updates = max_updates + 1

        if A[i] < min_value:
            min_value = A[i]
            min_updates = min_updates + 1

    return min_value, max_value, min_updates, max_updates
~~~

This implementation always performs two comparisons at each position after the first element, so there are \(2(n-1)\) comparisons. The expected number of updates to the two variables is:

\[
2(H_n-1).
\]

### 11.3. Finding both min and max with an if/else branch

With distinct keys, if the new element is greater than the maximum, it is certainly not less than the minimum. We can write:

~~~text
for i = 2 to n:
    if A[i] > max_value:
        max_value = A[i]
    else if A[i] < min_value:
        min_value = A[i]
~~~

At position \(i\):

- If it is a record maximum, only one comparison is needed.
- If it is not a record maximum, an additional comparison with the minimum is performed.

The probability of being a record maximum is \(1/i\). Therefore, the expected number of comparisons at position \(i\) is:

\[
1\cdot\frac1i+2\cdot\left(1-\frac1i\right)
=2-\frac1i.
\]

Total expected number of comparisons:

\[
\begin{aligned}
E[C_{\text{compare}}]
&=\sum_{i=2}^{n}\left(2-\frac1i\right)\\
&=2(n-1)-(H_n-1)\\
&=2n-1-H_n.
\end{aligned}
\]

This is the analysis for the exact if/else code snippet above, not an optimal lower bound for all algorithms finding min and max simultaneously. Pairwise element comparison can be used to reduce the number of comparisons in the general case.

### 11.4. Summary of quantities

| Algorithm and quantity | Value or expectation |
|---|---:|
| Find max: number of comparisons | \(n-1\) |
| Find max: records including first element | \(H_n\) |
| Find max: updates after initialization | \(H_n-1\) |
| Find min: records including first element | \(H_n\) |
| Find min: updates after initialization | \(H_n-1\) |
| Find both min and max: updates after initialization | \(2(H_n-1)\) |
| Min/max with two separate ifs: comparisons | \(2(n-1)\) |
| Min/max with stated if/else: expected comparisons | \(2n-1-H_n\) |

## 12. Why does random order reduce the number of updates?

An element at position \(i\) creates a record maximum only if it is the largest in the entire prefix of length \(i\). In a uniformly random permutation, each element in the prefix has an equal chance of being the maximum. Therefore, the probability that the last position is the maximum decreases as \(1/i\).

These probabilities form the sequence:

\[
1,\frac12,\frac13,\ldots,\frac1n.
\]

Summing them yields the harmonic sum, which grows as \(\log n\). Consequently, the further along the sequence, the smaller the chance of having to record a new maximum.

This is a result about **relative rank**, independent of the arithmetic spacing between values. A sequence with very large or very small values still has the same distribution of record counts if the rank order is a uniform permutation.

## 13. What happens if the order is not random?

The expected bound \(H_n\) depends on the uniform permutation assumption. For an arbitrary order, the number of records can differ substantially.

### 13.1. Increasing sequence

If:

\[
a_1<a_2<\cdots<a_n,
\]

every element is a record maximum. Then:

\[
R_n=n.
\]

The algorithm updates the maximum \(n-1\) times after initialization.

### 13.2. Decreasing sequence

If:

\[
a_1>a_2>\cdots>a_n,
\]

only the first element is a record maximum:

\[
R_n=1.
\]

The algorithm never updates the maximum after initialization.

Conversely, every element is a record minimum.

### 13.3. Adversarially chosen input

If the input is deliberately chosen to trigger many updates, an adversary can supply an increasing sequence and force the algorithm to update the maximum at every position.

Therefore:

- The worst-case bound on max updates is \(n-1\).
- The expectation \(H_n-1\) holds only when the order is uniformly random according to the model.
- One must not report the expected bound as a guarantee for every input.

## 14. Shuffling the input to create random order

If the input sequence is fixed and may be chosen adversely, the algorithm can shuffle the sequence before scanning.

A Fisher–Yates shuffle produces a uniform permutation:

~~~text
FISHER_YATES(A):
    for i = n downto 2:
        j = random_integer(1, i)
        swap A[i], A[j]
~~~

At each step, uniformly pick a position in the unfixed portion. With a uniform random number generator, every permutation is equally likely.

After shuffling, the expected number of record maxima is \(H_n\), regardless of the initial order of the distinct keys.

### 14.1. Cost of shuffling

Fisher–Yates performs \(n-1\) index selections and at most \(n-1\) swaps, so it takes \(\Theta(n)\) time and \(O(1)\) auxiliary memory if performed in place.

If the goal is solely exact maximum finding, shuffling and then scanning still takes \(\Theta(n)\) time. The expected number of updates drops, but the cost of shuffling and reading every element remains.

Shuffling is useful when:

- It is necessary to reduce writes or state updates that are more expensive than reads.
- Subsequent algorithms also benefit from random order.
- One wants to analyze expected behavior independent of the initial input order.
- One needs to avoid special orderings that cause many updates.

One should not shuffle merely to claim asymptotically faster extremum finding if reading and comparison costs still dominate.

### 14.2. Avoiding biased shuffles

One should not independently pick a random position from the entire array and swap with each position arbitrarily; some permutations may have more ways to be generated than others.

Fisher–Yates requires that at step \(i\), the choice be uniform over the exact unfixed segment. If the random number generator has modulo bias, index selection can also skew the permutation distribution. When a probabilistic proof is needed, the assumption that the generator produces uniform integers over the required range must be stated explicitly.

## 15. Record distribution and probability bounds

The expectation \(H_n\) does not mean every run has close to \(H_n\) records. We can use the variance:

\[
\operatorname{Var}(R_n)=H_n-H_n^{(2)}=O(\log n).
\]

By Chebyshev's inequality, for \(t>0\):

\[
P(|R_n-H_n|\ge t)
\le
\frac{\operatorname{Var}(R_n)}{t^2}.
\]

Hence:

\[
P(|R_n-H_n|\ge t)
\le
\frac{H_n-H_n^{(2)}}{t^2}.
\]

For example, choosing \(t=\sqrt{c\log n}\) with \(c>0\) yields a probability bound of the form of a constant divided by \(c\), because the variance is on the order of \(\log n\).

Chebyshev's bound is often quite loose. Because \(R_n\) is a sum of independent Bernoulli variables with different probabilities, concentration inequalities for sums of Bernoulli variables can be used to obtain exponential tail bounds around the expectation. For instance, for \(0<\varepsilon\le1\), a Chernoff bound for sums of Bernoulli variables gives:

\[
P(R_n\ge(1+\varepsilon)H_n)
\le
\exp\left(-\frac{\varepsilon^2H_n}{3}\right).
\]

Similarly:

\[
P(R_n\le(1-\varepsilon)H_n)
\le
\exp\left(-\frac{\varepsilon^2H_n}{2}\right).
\]

These bounds show that the number of records concentrates around its expected value on the \(\log n\) scale. When applying concentration bounds, one must maintain the assumption that the record-maximum indicators are independent in a uniformly random permutation.

## 16. Variant: finding extrema in a prefix or segment

Scanning does not have to start from the first position. Consider positions from \(a\) to \(b\), and ask how many times the element at position \(i\) exceeds all elements before it in the entire sequence.

If we consider relative records solely within the segment \(A[a..b]\), we have:

\[
P(\text{position }i\text{ is a segment record})
=\frac{1}{i-a+1}.
\]

Therefore, the expected number of record maxima in a segment of length \(m=b-a+1\) is:

\[
H_m.
\]

If we still compare against the entire prefix starting from position 1, the probability at position \(i\) is \(1/i\), not \(1/(i-a+1)\). One must specify the set of elements used as the comparison baseline.

## 17. Variant: random ranks and tie breaking

For duplicate keys, one can attach a random index or a unique identifier to create a total order. When the total order of the \(n\) elements is a uniform permutation, the record formulas apply to the tie-broken order.

However, if the problem cares only about the maximum value and uses strict comparison, elements matching the maximum value do not trigger updates. In that case, the number of updates can be lower than in the distinct-keys model. One should not apply \(1/i\) without an appropriate symmetry assumption on ranks.

One way to analyze this is to group equal values and consider the probability that the largest value in the prefix appears for the first time at the current position. This probability depends on the multiplicity of each value, so it is no longer simply \(1/i\).

## 18. Simulation to check record counts

Simulation can be used to observe update counts over random permutations.

~~~text
COUNT_RECORDS(A):
    best = A[1]
    records = 1

    for i = 2 to n:
        if A[i] > best:
            best = A[i]
            records = records + 1

    return records

EXPERIMENT(n, repetitions):
    total = 0

    repeat repetitions times:
        A = [1, 2, ..., n]
        shuffle_uniformly(A)
        total = total + COUNT_RECORDS(A)

    return total / repetitions
~~~

The simulation average should approach:

\[
H_n.
\]

One can check each position \(i\) individually: the fraction of trials in which that position is a record maximum should be close to \(1/i\).

Simulation does not replace a probabilistic proof. With a finite number of repetitions, the sample mean has error; empirical results serve only as an independent check on the theoretical formula and implementation.

## 19. How to present a complete record analysis

When solving a similar problem, one can follow this procedure:

1. **Identify the random order:** is the input uniformly permuted or does the algorithm shuffle it itself?
2. **Identify the keys:** are the keys distinct? If duplicates exist, what is the tie-breaking rule?
3. **Define the record:** record maximum, record minimum, or both?
4. **Define indicator variables:** \(I_i=1\) when position \(i\) creates a record.
5. **Compute per-position probability:** use rank symmetry to deduce \(P(I_i=1)=1/i\).
6. **Sum expectations:** use linearity to obtain \(H_n\).
7. **Separate initialization and updates:** decide whether the first element counts as a record.
8. **If variance is needed:** check independence of indicators or compute covariances.
9. **Separate costs:** comparisons, reads, writes, shuffling, and memory.
10. **State limitations:** an expected bound is not a worst-case bound for every order.

## 20. Common mistakes

- **Confusing record probability with the probability that a fixed value is the largest.** At position \(i\), the probability that the last element is the largest in the prefix equals \(1/i\) by rank symmetry.
- **Forgetting the uniformly random permutation condition.** If the order is biased or chosen by an adversary, the expectation \(H_n\) may fail to hold.
- **Computing \(H_n\) without stating whether the first element is included.** Records including the first element total \(H_n\); updates after initialization total \(H_n-1\).
- **Concluding total time is \(O(\log n)\).** The algorithm still must read and compare \(\Theta(n)\) elements.
- **Assuming record maxima and minima are independent at the same position.** For distinct keys and \(i\ge2\), the two events are mutually exclusive.
- **Using independence without justification or stating its scope.** Record-maximum indicators are independent in a random permutation; one cannot arbitrarily extend this to all extremum events.
- **Confusing expectation with the update count in every run.** A specific permutation can have anywhere from 1 to \(n\) record maxima.
- **Ignoring shuffling cost.** Randomizing the input also takes \(\Theta(n)\) time.
- **Using a biased shuffle.** If the permutation is not uniform, the probability \(1/i\) may no longer hold.
- **Ignoring duplicate keys.** Strict comparison rules and tie-breaking affect the number of updates.
- **Double-counting the first element when finding both min and max.** One must distinguish the number of positions creating a record from the number of assignments to the two variables.
- **Using variance while forgetting covariance.** The sum-of-variances formula simplifies as above only when the record-maximum indicators are independent.

## 21. Self-check exercises

1. For a random permutation of \(n\) distinct keys, what is the probability that position \(i\) is a record maximum?
2. Why does the largest element among the first \(i\) elements have probability \(1/i\) of being in the last position?
3. What is the expected number of record maxima, including the first element?
4. What is the expected number of maximum updates after initialization?
5. What is the expected number of record minima?
6. If tracking both min and max, what is the expected number of updates after initialization?
7. How many comparisons does finding the max make regardless of input order?
8. Why does an \(O(\log n)\) expected number of updates not make total time for finding the max \(O(\log n)\)?
9. Write the formula for the variance of the number of record maxima.
10. What is the probability of having exactly one record maximum?
11. If the sequence is increasing, what is the number of record maxima?
12. If the sequence is decreasing, what is the number of record maxima?
13. Over what range must Fisher–Yates select an index at step \(i\)?
14. For a segment of length \(m\), what is the expected number of record maxima when considering only inside the segment?
15. Why can we not automatically use probability \(1/i\) when there are many duplicate keys?

**Suggested answers**

1. \(1/i\).
2. Because of a uniform permutation, each of the \(i\) elements is equally likely to be the largest element; there is only one largest element.
3. \(H_n=\sum_{i=1}^n1/i\).
4. \(H_n-1\).
5. \(H_n\).
6. \(2(H_n-1)\), if counting updates after the two initializations.
7. Exactly \(n-1\) comparisons with a sequential scan.
8. Because the algorithm still reads \(n\) elements and performs \(n-1\) comparisons; only the number of extremum overwrites has logarithmic expectation.
9. \(H_n-H_n^{(2)}\), with \(H_n^{(2)}=\sum_{i=1}^n1/i^2\).
10. \(1/n\), because the first element must be the maximum of the whole sequence.
11. \(n\).
12. \(1\).
13. Uniformly choose \(j\) in \(1,\ldots,i\) when processing position \(i\) in the backward-iterating variant.
14. \(H_m\).
15. Because the probability that the last element is the extremum depends on multiplicities and the rule for handling ties; ranks are no longer symmetric in the same way as for distinct keys.

## 22. Key takeaways

In a uniformly random permutation of \(n\) distinct keys, the element at position \(i\) is a record maximum with probability \(1/i\). Thus, the expected number of record maxima is:

\[
E[R_n]=H_n=\Theta(\log n).
\]

The expected number of maximum updates after initialization is \(H_n-1\). For the minimum, the result is analogous; if tracking both extrema, the expected number of updates after initialization is \(2(H_n-1)\).

These results describe the number of times the record value changes. A scanning algorithm still needs \(\Theta(n)\) reads and comparisons to guarantee finding the true extremum. When applying these results, clearly state the uniform permutation assumption, how duplicate keys are handled, the convention for counting the first element, and the shuffling cost if the algorithm creates random order itself.
