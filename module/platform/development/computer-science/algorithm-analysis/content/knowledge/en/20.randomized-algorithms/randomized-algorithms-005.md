# Expected recurrence for randomized partitioning

In the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Randomized Algorithms** chapter. When an algorithm partitions data by choosing a random pivot, the sizes of the subproblems are not fixed. Therefore, we cannot write a single deterministic recurrence as in the case of always splitting in half. Instead, we condition on the outcome of the random choice, set up a recurrence for the expected cost, and then solve that recurrence.

Randomized Quicksort is the classic example. With n distinct keys, the pivot is chosen uniformly from the n current elements. If the pivot has rank k, the remaining two regions have sizes k and n−1−k. Each rank has probability 1/n, so the expected cost must be averaged over all possible pivot ranks.

The key result is the expected number of comparisons of randomized Quicksort:

\[
\mathbb E[C_n]=2(n+1)H_n-4n
\]

where \(H_n=1+1/2+\cdots+1/n\) is the harmonic number. Since \(H_n=\Theta(\log n)\), the expected number of comparisons is \(\Theta(n\log n)\), even though the worst-case is still \(\Theta(n^2)\).

## 1. Randomized partitioning algorithm

Given an array A of n distinct keys. Randomized Quicksort randomly chooses an index in the current subarray, uses the element at that position as the pivot, partitions the remaining elements into regions smaller than and larger than the pivot, and recursively sorts the two regions.

General pseudocode:

~~~text
RANDOMIZED-QUICKSORT(A, low, high):
    if low >= high:
        return

    r = RANDOM-INDEX(low, high)
    swap A[r], A[high]

    p = PARTITION(A, low, high)
    RANDOMIZED-QUICKSORT(A, low, p - 1)
    RANDOMIZED-QUICKSORT(A, p + 1, high)
~~~

Suppose RANDOM-INDEX chooses each index in the range with equal probability. The function PARTITION has linear cost in the length of the subarray and places the pivot at its final position.

### 1.1. Why choose a random pivot?

If the first or last element is always chosen as the pivot, an input with a special order can cause partitions to be repeatedly skewed. Choosing randomly makes the pivot's rank independent of the initial position of the key in the array.

For a fixed input with distinct keys, each key has the same probability of becoming the pivot in a call. Therefore, the input order does not force the algorithm to always choose the smallest or largest pivot.

Randomization improves the expected guarantee, without eliminating every bad choice sequence. A specific run can still repeatedly choose pivots near the extremes.

### 1.2. Assumptions of the analysis model

The recurrence result in this lesson uses the following assumptions:

- There are n distinct keys, so each pivot rank uniquely determines a key.
- In each call, the pivot is chosen uniformly from the elements in the current subarray.
- New random choices are generated independently of previous random bits, conditioned on the current subarray.
- Partitioning a subarray of m elements performs exactly m−1 key comparisons with the pivot.
- The non-comparison cost of a partition is O(m), so it does not change the expected asymptotic order.

If the data has duplicate keys, one must clearly specify how to partition and how to handle the region equal to the pivot. The exact rank-based formula in the later section is presented for distinct keys.

## 2. From pivot rank to the sizes of two subproblems

Consider a Quicksort call on a subarray with n distinct elements. Sort the keys in ascending order of value and number the ranks from 0 to n−1.

Let R be the rank of the chosen pivot. Since the pivot is chosen uniformly from n elements:

\[
P(R=k)=\frac1n,\qquad 0\leq k\leq n-1
\]

If R = k:

- There are k keys smaller than the pivot.
- There are n−1−k keys larger than the pivot.
- Partitioning performs n−1 comparisons.
- The two recursive calls process subarrays of sizes k and n−1−k.

Therefore, the subproblem sizes are random variables depending on the pivot rank.

### 2.1. The case n = 4

The four pivot ranks have equal probability:

| Pivot rank k | Left size | Right size | Elements after partitioning |
|---:|---:|---:|---:|
| 0 | 0 | 3 | 3 |
| 1 | 1 | 2 | 3 |
| 2 | 2 | 1 | 3 |
| 3 | 3 | 0 | 3 |

Even though the pivot is always chosen from four elements, the sizes of the two subarrays can be (0,3), (1,2), (2,1), or (3,0). There is no basis to assume every partition splits into two halves.

### 2.2. Conditional cost given the pivot

Let \(C_n\) be the random variable representing the total number of comparisons of Quicksort on n keys. Set:

\[
c_n=\mathbb E[C_n]
\]

Conditioned on R = k, the number of comparisons at the current level is n−1. The expected costs in the two child calls are \(c_k\) and \(c_{n-1-k}\), because each call continues choosing pivots randomly according to the same rule.

Therefore:

\[
\mathbb E[C_n\mid R=k]
=n-1+c_k+c_{n-1-k}
\]

This is the key step: first fix the random outcome of the pivot, then write the cost of the resulting sub-tasks.

## 3. Setting up the expected recurrence via total expectation

Since R takes each value k from 0 to n−1 with probability 1/n, use the law of total expectation:

\[
\mathbb E[C_n]
=\sum_{k=0}^{n-1}P(R=k)\mathbb E[C_n\mid R=k]
\]

Substitute the probability and conditional cost:

\[
c_n=\frac1n\sum_{k=0}^{n-1}
(n-1+c_k+c_{n-1-k})
\]

Split the sum:

\[
c_n=n-1+\frac1n
\sum_{k=0}^{n-1}(c_k+c_{n-1-k})
\]

The two sub-sums are symmetric. As k runs from 0 to n−1, the index n−1−k also runs through the exact same values from n−1 down to 0. Therefore:

\[
\sum_{k=0}^{n-1}c_{n-1-k}
=\sum_{k=0}^{n-1}c_k
\]

We deduce the expected recurrence:

\[
\boxed{
c_n=n-1+\frac2n\sum_{k=0}^{n-1}c_k
}
\]

with base cases:

\[
c_0=c_1=0
\]

This is a prefix-sum recurrence. It differs from the halving recurrence \(2c_{n/2}+\Theta(n)\), because the subproblem sizes vary with the pivot rank and are averaged.

### 3.1. Two-branch sum form of the recurrence

One can keep the unsimplified form:

\[
c_n=n-1+\frac1n\sum_{k=0}^{n-1}
(c_k+c_{n-1-k})
\]

This form clearly shows the probabilistic origin: averaging the cost of the two child calls over all pivot ranks. The simplified form makes solving the recurrence more convenient.

### 3.2. Why add the expectations of the two child calls?

The total cost of a single run is the sum:

\[
C_n=(n-1)+C_{\mathrm{left}}+C_{\mathrm{right}}
\]

The expectation of a sum equals the sum of expectations:

\[
\mathbb E[C_n]=(n-1)+
\mathbb E[C_{\mathrm{left}}]+
\mathbb E[C_{\mathrm{right}}]
\]

Linearity of expectation does not require the two recursive costs to be independent. They can depend on the root pivot through the subarray sizes; we already handled that dependence by conditioning on R and then averaging.

What must hold is that once the subarray size is known, the pivot selection rule inside the subarray continues to have the same distribution consistent with the assumed model.

## 4. Solving the recurrence for an exact formula

We have:

\[
c_n=n-1+\frac2n\sum_{k=0}^{n-1}c_k
\]

with \(c_0=c_1=0\).

Multiply both sides by n:

\[
nc_n=n(n-1)+2\sum_{k=0}^{n-1}c_k
\]

Write the recurrence at n−1:

\[
(n-1)c_{n-1}
=(n-1)(n-2)+2\sum_{k=0}^{n-2}c_k
\]

Subtract the second equation from the first equation. The common sums cancel, leaving:

\[
nc_n-(n-1)c_{n-1}
=2(n-1)+2c_{n-1}
\]

Rearrange:

\[
nc_n=(n+1)c_{n-1}+2(n-1)
\]

Divide by n(n+1):

\[
\frac{c_n}{n+1}
=\frac{c_{n-1}}n+
\frac{2(n-1)}{n(n+1)}
\]

This is a convenient form for telescoping.

### 4.1. Expanding the sum

Sum both sides over indices from 2 to n:

\[
\frac{c_n}{n+1}
=\sum_{j=2}^{n}\frac{2(j-1)}{j(j+1)}
\]

Partial fraction decomposition:

\[
\frac{2(j-1)}{j(j+1)}
=-\frac2j+\frac4{j+1}
\]

Therefore:

\[
\begin{aligned}
\frac{c_n}{n+1}
&=-2\sum_{j=2}^{n}\frac1j
+4\sum_{j=2}^{n}\frac1{j+1}\\
&=-2(H_n-1)+4(H_{n+1}-H_2)
\end{aligned}
\]

Since \(H_2=3/2\) and \(H_{n+1}=H_n+1/(n+1)\), we simplify to:

\[
\frac{c_n}{n+1}=2H_n-4+\frac4{n+1}
\]

Multiply by n+1:

\[
\boxed{c_n=2(n+1)H_n-4n}
\]

The formula holds for n ≥ 0 if we adopt the convention \(H_0=0\). For n = 0 or 1, the result equals 0 respectively.

## 5. Deriving the asymptotic order

The n-th harmonic number is:

\[
H_n=\sum_{i=1}^{n}\frac1i
\]

We know:

\[
H_n=\ln n+\gamma+O(1/n)
\]

where \(\gamma\) is the Euler–Mascheroni constant. Substituting into the exact formula:

\[
c_n=2(n+1)H_n-4n
\]

we get:

\[
c_n=2n\ln n+O(n)
\]

Therefore:

\[
\boxed{\mathbb E[C_n]=\Theta(n\log n)}
\]

The leading coefficient of the expected number of comparisons is about \(2n\ln n\) if using the natural logarithm, or \(2\ln 2\cdot n\log_2n\) if using the base-2 logarithm.

### 5.1. Checking with some small values

| n | \(H_n\) | \(c_n=2(n+1)H_n-4n\) | Approximation |
|---:|---:|---:|---:|
| 1 | 1 | 0 | 0 |
| 2 | 3/2 | 1 | 1 |
| 3 | 11/6 | 8/3 | 2.667 |
| 4 | 25/12 | 29/6 | 4.833 |
| 5 | 137/60 | 37/5 | 7.4 |

The number of comparisons in a single run is always an integer, but the expectation can be a real number.

### 5.2. Why is the result not Θ(n)?

Each partition level has linear total cost if the subarrays at that level cover most of the elements. However, the recursion tree does not have constant height. The expected number of levels is logarithmic in order, and the cumulative total work forms n log n.

Not every branch needs to be balanced for this result to hold. The recurrence averages over all pivot ranks and already accounts for skewed partitions.

## 6. Viewpoint via the probability a pair of keys is compared

There is another way to understand the expected result. Consider two keys with ranks i and j, with i < j in ascending order.

Two keys are compared with each other when the first element chosen as pivot in the rank interval from i to j is one of the two keys at the ends. If a key strictly between i and j is chosen first, the two keys go into two different recursive regions and are not compared directly.

There are j−i+1 keys in that interval. Each key has an equal probability of becoming the first pivot, so:

\[
P(\text{i and j are compared})
=\frac2{j-i+1}
\]

Let \(I_{ij}\) be the indicator that keys i and j are compared. Total number of comparisons:

\[
C_n=\sum_{1\leq i<j\leq n}I_{ij}
\]

Using linearity of expectation:

\[
\mathbb E[C_n]
=\sum_{1\leq i<j\leq n}
\frac2{j-i+1}
\]

This sum simplifies to:

\[
\mathbb E[C_n]=2(n+1)H_n-4n
\]

The result matches the expected recurrence.

### 6.1. Why do the indicators not need to be independent?

The events “pair i,j is compared” and “pair r,s is compared” can be dependent because both are influenced by the pivots. However, to compute the expectation of the total number of comparisons, we only need the marginal probability of each pair and linearity of expectation.

We do not need to assume the indicators \(I_{ij}\) are independent. If we want to compute the variance of the total number of comparisons or the probability of exceeding a threshold, then the dependence between the indicators becomes important.

## 7. General expected recurrence for randomized partitioning

The idea does not apply only to Quicksort. Suppose an algorithm processes a problem of size n by:

1. Paying cost c(n) at the current step.
2. Generating subproblems of random sizes \(S_1,\ldots,S_r\).
3. Solving each subproblem using the same algorithm.

If \(T(n)\) is the random variable representing the cost, the expected recurrence has the form:

\[
\mathbb E[T(n)]
=c(n)+\mathbb E\left[
\sum_{i=1}^{r}T(S_i)
\right]
\]

Using linearity:

\[
\mathbb E[T(n)]
=c(n)+\sum_{i=1}^{r}\mathbb E[T(S_i)]
\]

If size \(S_i\) takes value k with probability \(p_{i,k}\), we have:

\[
\mathbb E[T(S_i)]
=\sum_k p_{i,k}\,\mathbb E[T(k)]
\]

Therefore, the expected recurrence can be written as a weighted sum according to the subproblem-size distribution.

### 7.1. Case of partitioning into two parts

If a random pivot creates two regions of sizes K and n−1−K, where K has distribution \(p_k\), then:

\[
t_n=c(n)+
\sum_{k=0}^{n-1}p_k(t_k+t_{n-1-k})
\]

In Quicksort with uniform pivot selection, \(p_k=1/n\) and c(n)=n−1 comparisons. If the algorithm chooses the pivot according to a different distribution, the weights change and the recurrence also changes.

### 7.2. Sampled pivot

Some variants choose the pivot by sampling a few elements and picking the median of the sample. Then the pivot tends to be closer to the median compared to choosing a single element.

We still set up the recurrence by finding the pivot rank distribution:

\[
p_k=P(\text{pivot has rank }k)
\]

Then:

\[
t_n=c(n)+\sum_kp_k(t_k+t_{n-1-k})
\]

The difficulty shifts to computing the probabilities \(p_k\), while the structure of the expected recurrence remains the same.

### 7.3. Multiple subproblems or random number of subproblems

If the number of subproblems is also a random variable, one can write the sum over all spawned subproblems. When the number is not fixed but costs are non-negative and expectations are finite, one must ensure that interchanging the order of summation and expectation is valid.

In many finite recursive algorithms, we can condition on the full partition outcome at the current node, add the conditional costs of the child calls, and then take the expectation over that outcome.

## 8. Expectation, worst-case, and high probability are three different conclusions

For randomized Quicksort on n distinct keys:

- Best-case: \(\Theta(n\log n)\) if the partitions are balanced.
- Expected comparisons: \(\Theta(n\log n)\).
- Worst-case over a pivot sequence: \(\Theta(n^2)\).

The expected result is computed over random pivot choices, for any fixed input with distinct keys. It does not mean every run performs O(n log n) comparisons.

### 8.1. A bad pivot sequence still has positive probability

If the pivot is repeatedly the smallest or largest element of the subarray, the recurrence of that run is:

\[
T(n)=T(n-1)+\Theta(n)
\]

and the total cost is Θ(n²). The probability of a specific extreme sequence can be very small, but it is not zero in the uniform selection model.

### 8.2. Expectation does not automatically yield a high-probability bound

From \(\mathbb E[C_n]=O(n\log n)\) one cannot automatically conclude that:

\[
P(C_n\leq K n\log n)\geq 1-\delta
\]

for arbitrary K, δ. To obtain a high-probability bound, additional probabilistic analysis is needed, such as Markov, Chernoff, martingales, or an argument tailored to Quicksort's structure.

Markov gives a simple bound because C_n is non-negative:

\[
P(C_n\geq a)\leq\frac{\mathbb E[C_n]}a
\]

This bound is usually loose. Better tail bounds require additional information about the distribution or dependence structure.

### 8.3. Guarantees for fixed input and random input

Analysis of randomized Quicksort usually fixes the input array and takes expectation over the pivot choices. This is a guarantee for a randomized algorithm.

Another model is a deterministic algorithm running on a random input permutation. The two approaches can be equivalent in the distribution of the number of comparisons under certain conditions, but the source of randomness must be stated clearly. Do not confuse “random input” with “randomized algorithm”.

## 9. Duplicate keys and limits of rank-based recurrences

The formulas in previous sections assume all keys are distinct. When there are duplicate keys, multiple elements have the same value and the partitioning rule decides which region they are placed into.

If two-way partitioning is used and all elements equal to the pivot are placed on one side, data consisting entirely of equal elements can repeatedly create a sub-region of size n−1. Then, randomizing the pivot index helps little because all elements have the same key.

### 9.1. Three-way partitioning

Three-way partitioning divides the array into:

- Elements smaller than the pivot.
- Elements equal to the pivot.
- Elements larger than the pivot.

Only the smaller and larger regions are processed recursively. If all elements equal the pivot, a single Θ(n) scan gathers everything into the middle region and there are no child calls.

### 9.2. The recurrence must reflect the count of each group

With duplicate keys, the sizes of the left, middle, and right regions depend on the distribution of values in the subarray and the pivot. If L, EQUAL, R are the random sizes:

\[
L+EQUAL+R=n
\]

The expected cost recurrence has the form:

\[
t_n=c(n)+
\mathbb E[t_L+t_R]
\]

The region equal to the pivot is not called recursively, so there is no \(t_{EQUAL}\) term. To solve the recurrence, one needs to model the distribution of L and R appropriately for the pivot selection method and input data.

Do not mechanically apply the formula \(2(n+1)H_n-4n\) to every array with duplicate keys. That exact formula was derived from the unique pivot rank of n distinct keys and two-way partitioning.

## 10. Stack memory and expected recursion depth

A time recurrence does not automatically describe memory completely. Quicksort uses a recursive call stack to store subarrays waiting to be processed.

If partitions are balanced, the stack depth is O(log n). With a random pivot, the expected depth is of order O(log n), but a skewed pivot sequence can still create O(n) depth.

One can bound the stack by always recursing on the smaller region and using a loop to process the larger region. This technique guarantees O(log n) stack depth even when partitions are skewed, but it does not reduce the Θ(n²) worst-case time.

### 10.1. Distinguishing data memory and recursion memory

- The array is partitioned in place: the main data part does not need two new subarrays.
- Temporary variables and partition indices: O(1) per call.
- Recursion stack: depends on the height of the partition tree.
- If copying each sub-region into a new array: larger additional memory may be incurred, depending on the implementation.

When reporting space complexity, clearly state whether you are counting the auxiliary memory of the in-place algorithm or also buffers allocated for copying.

## 11. Workflow for setting up and solving an expected recurrence

When an algorithm partitions randomly, follow these steps:

1. **Define the cost variable:** number of comparisons, number of swaps, time, or number of steps.
2. **Identify the current state:** usually size n and related properties.
3. **Identify the random choice:** pivot, sample, bucket, or branch.
4. **Find the outcome distribution:** compute the probability of each rank or each subproblem size.
5. **Condition:** write the cost once the choice outcome at the current node is known.
6. **Add child costs:** use the sum of costs of the recursive calls.
7. **Take total expectation:** average according to the random outcome distribution.
8. **Simplify the recurrence:** exploit symmetry or prefix sums if present.
9. **Solve the recurrence:** use algebraic manipulation, harmonic sums, recursion trees, or the substitution method.
10. **Check base cases:** handle n = 0, n = 1, and small subarrays.
11. **Verify the asymptotic order:** use sums, integrals, or appropriate approximations.
12. **Separate expected and worst-case:** clearly state whether the random variable is in the input or in the algorithm.

### 11.1. Formula template for two branches

If the pivot creates left size K and right size n−1−K, with probability \(p_k=P(K=k)\), and the current cost is c(n), start from:

\[
t_n=c(n)+
\sum_{k=0}^{n-1}p_k(t_k+t_{n-1-k})
\]

Only then substitute the specific distribution. This avoids the mistake of assuming the two branches are always equal.

## 12. Common mistakes

**Writing a halving recurrence for a random pivot.** A random pivot can have any rank; one must average over subproblem sizes.

**Forgetting the 1/n probability of each pivot rank.** If chosen uniformly from n distinct keys, each rank has probability 1/n.

**Adding the two child calls while omitting the partition cost.** Each partition still requires Θ(n) work, specifically n−1 comparisons in the standard model.

**Multiplying the expectations of two branches as if they were independent.** The recurrence only needs to add costs and take expectation; linearity does not require the two branches to be independent.

**Using the exact formula for duplicate keys.** The standard harmonic formula assumes distinct keys and two-way partitioning.

**Equating expected with worst-case.** Expectation Θ(n log n) does not eliminate a Θ(n²) run.

**Assuming a random pivot makes every partition balanced.** The pivot has uniform rank; very skewed partitions can still occur.

**Forgetting to condition on the pivot.** The correct recurrence starts from the conditional cost when the pivot rank is known, then takes total expectation.

**Using O(n²) as the expectation just because the worst-case is O(n²).** An expected bound requires solving the probabilistic recurrence, not taking the worst-case bound directly as the average result.

**Ignoring the source of randomness.** Must clearly state whether expectation is taken over random pivots on a fixed input or over a random input.

**Using an expected bound to conclude high probability.** Obtaining high-probability requires an additional inequality and appropriate assumptions.

## 13. Self-check exercises

**Exercise 1.** In a subarray with n distinct keys, if the pivot is chosen uniformly, what is the probability that the pivot has rank k (0-indexed)?

**Exercise 2.** If the pivot has rank k, what are the sizes of the two subarrays of Quicksort?

**Exercise 3.** Write the expected recurrence for the number of comparisons of randomized Quicksort with distinct keys.

**Exercise 4.** Why can the sum of the two expected terms of the subarrays be simplified to twice the prefix sum?

**Exercise 5.** With base cases c0 = c1 = 0, what is the exact formula for c_n?

**Exercise 6.** What is the asymptotic order of the expected number of comparisons?

**Exercise 7.** Why can a specific run still take Θ(n²) even though the expectation is Θ(n log n)?

**Exercise 8.** Compute c4 from the harmonic formula. Is the result an integer?

**Exercise 9.** Why does linearity of expectation allow adding the costs of the two branches without requiring independence?

**Exercise 10.** With three-way partitioning and duplicate keys, how must the recurrence change?

**Exercise 11.** Distinguish expectation over random pivots from an input that is a random permutation.

**Exercise 12.** How to limit Quicksort's stack to O(log n) even when partitions are skewed?

### Answer hints

1. \(1/n\), because every key has an equal probability of being chosen as the pivot.
2. k and n−1−k.
3. \(c_n=n-1+\frac1n\sum_{k=0}^{n-1}(c_k+c_{n-1-k})\), or \(c_n=n-1+\frac2n\sum_{k=0}^{n-1}c_k\).
4. As k runs from 0 to n−1, the index n−1−k also runs through the exact same set of indices in reverse order.
5. \(c_n=2(n+1)H_n-4n\).
6. \(\Theta(n\log n)\), because \(H_n=\Theta(\log n)\).
7. A sequence of pivots repeatedly near the extremes has positive probability and creates the recurrence \(T(n)=T(n-1)+\Theta(n)\).
8. \(c_4=2\cdot5\cdot25/12-16=29/6\), which is a real number because this is an expectation; each run has an integer number of comparisons.
9. Expectation is linear over addition for variables with finite expectation, without needing an independence assumption.
10. Use random sizes L and R of the smaller/larger regions; the region equal to the pivot does not recurse, so \(t_n=c(n)+\mathbb E[t_L+t_R]\).
11. The first model fixes the input and places randomness in pivot selection; the second model fixes the algorithm and places randomness in the input ordering.
12. Always recurse on the smaller region and process the larger region using a loop.

## Conclusion

The expected recurrence of randomized partitioning is set up by conditioning on the choice outcome at the current node. For randomized Quicksort on n distinct keys, the pivot has rank k with probability 1/n and creates two subarrays of sizes k and n−1−k. Therefore:

\[
c_n=n-1+\frac2n\sum_{k=0}^{n-1}c_k
\]

Solving the recurrence with \(c_0=c_1=0\) gives:

\[
c_n=2(n+1)H_n-4n=\Theta(n\log n)
\]

This expected result holds for any fixed input with distinct keys when the pivot is chosen uniformly in each subarray. The worst-case of a pivot sequence is still Θ(n²). When there are duplicate keys or a different partitioning method, one must re-establish the subarray size distribution and the corresponding recurrence; do not mechanically apply the standard harmonic formula.
