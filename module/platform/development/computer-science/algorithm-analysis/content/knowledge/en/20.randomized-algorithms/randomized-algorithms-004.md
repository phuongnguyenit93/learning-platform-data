# Analyzing randomized Quicksort by counting compared pairs

Randomized Quicksort chooses a pivot randomly in each subarray being processed, partitions the elements smaller than and larger than the pivot to two sides, and then recursively sorts the two sides. A single partition can compare the pivot with many elements, so directly counting the number of comparisons across recursive calls is sometimes rather messy. A cleaner way to analyze is to ask: **for any two keys, what is the probability that they are compared with each other?**

Suppose the keys are distinct and ordered in ascending rank z_1 < z_2 < ... < z_n. The pair z_i and z_j, with i < j, is compared only if one of the two endpoints becomes the first pivot chosen in the rank interval from i to j. Since the pivot is chosen uniformly, the probability that the pair is compared is 2/(j-i+1). Summing the probabilities over all pairs gives the exact expected number of comparisons:

~~~text
E[C_n] = 2(n + 1)H_n - 4n
~~~

Where H_n = 1 + 1/2 + ... + 1/n is the n-th harmonic number. Since H_n = ln(n) + O(1), the expected number of comparisons is Theta(n log n), even though the worst case of quicksort is still Theta(n^2).

This lesson belongs to the **Randomized Algorithms** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on how to use indicator variables and the number of compared pairs to analyze the expected running time of a randomized algorithm.

## Learning objectives

After this lesson, you can:

- Describe how randomized quicksort chooses a pivot and partitions.
- Define an indicator variable for the event that two keys are compared.
- Prove that the probability a pair of keys is compared is 2/(j-i+1).
- Use linearity of expectation to compute the total expected number of comparisons.
- Derive the exact formula and the Theta(n log n) asymptotic bound.
- Distinguish the expected number of comparisons from the worst case and recursion depth.
- Recognize the assumptions about distinct keys, how pivots are chosen, and the comparison-counting model.

## 1. How does randomized quicksort work?

Quicksort sorts a sequence by choosing an element as the pivot, partitioning the sequence into elements smaller than the pivot and larger than the pivot, and then recursively sorting the two parts.

Randomized quicksort chooses the pivot by uniform sampling from the current subarray. Each recursive call may choose a different pivot, depending on the random outcome.

~~~text
randomized_quicksort(A, low, high):
    if low >= high:
        return

    p = uniformly_random_index(low, high)
    swap(A[p], A[high])

    q = partition(A, low, high)
    randomized_quicksort(A, low, q - 1)
    randomized_quicksort(A, q + 1, high)
~~~

The pseudocode assumes `partition` places the pivot at its final position q and divides the remaining elements according to their keys. Partitioning a subarray of k elements typically performs k-1 comparisons between the pivot and the remaining elements.

### Why choose a random pivot?

If the first or last element is always chosen as the pivot, an input that is already in ascending or descending order can produce very skewed partitions. Then one side has (n-1) elements, the other side is empty, and the total number of comparisons can be:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2
=\Theta(n^2)
\]

Choosing a random pivot ensures that a fixed input order no longer directly determines the pivot at each step. It provides a good expected guarantee for every fixed input with distinct keys.

### The analyzed model

In this lesson, we assume:

- There are n distinct keys.
- Each call to quicksort on a non-empty subarray uniformly chooses a pivot in that subarray.
- Partitioning compares the pivot with each other element in the subarray exactly once.
- The cost being counted is the number of comparisons between keys.

These assumptions allow expressing the total number of comparisons as a sum of pairwise indicator variables. Implementations that handle duplicate keys or use a different partitioning scheme need to adjust the counting model.

## 2. Ranking keys for analysis

We do not need to know the concrete values of the keys. We only need to order them in ascending order:

\[
z_1<z_2<\cdots<z_n
\]

The index i is the rank of key (z_i). For example, with the input:

~~~text
[42, 17, 31, 8, 25]
~~~

The ascending order is:

~~~text
z1=8, z2=17, z3=25, z4=31, z5=42
~~~

Quicksort can receive the values in any initial order. However, when analyzing the number of compared pairs, we label each key by its rank and care only about the order relation.

There are:

\[
\binom n2=\frac{n(n-1)}2
\]

pairs of distinct keys. Each pair can be compared at most once in standard quicksort: after two keys are separated into two different partitions, they are no longer in the same recursive call.

## 3. When are two keys compared?

Consider the pair (z_i,z_j) with (i<j). Look at the rank interval:

\[
I_{ij}=\{z_i,z_{i+1},\ldots,z_j\}
\]

During quicksort, the keys in this interval initially remain in the same subarray until a pivot belonging to the interval (I_{ij}) is chosen.

There are three possibilities:

1. The first element chosen as pivot in (I_{ij}) is (z_i).
2. The first element chosen as pivot in (I_{ij}) is (z_j).
3. The first element chosen as pivot in (I_{ij}) is a key strictly between (z_i) and (z_j).

If case 1 occurs, the pivot is (z_i). Since (z_j>z_i), both are in the same subarray before partitioning, and partitioning compares the pivot (z_i) with (z_j). The pair is compared.

If case 2 occurs, the pivot is (z_j). Similarly, (z_i) is compared with the pivot (z_j).

If case 3 occurs, the pivot is (z_k) with (i<k<j). Partitioning puts (z_i) on one side and (z_j) on the other side. Thereafter they belong to two different recursive calls, so they are never compared with each other.

Therefore:

\[
\boxed{z_i\text{ and }z_j\text{ are compared}
\iff
\text{the first pivot chosen in }I_{ij}
\text{ is }z_i\text{ or }z_j}
\]

### Illustration with a pair

Suppose we consider (z_2) and (z_5). The relevant interval is:

~~~text
z2, z3, z4, z5
~~~

- If z3 or z4 is chosen first, the two keys z2 and z5 are separated onto two sides, so they are not compared with each other.
- If z2 is chosen first, partitioning compares z2 with z5.
- If z5 is chosen first, partitioning compares z5 with z2.

Therefore, the probability this pair is compared is (2/4=1/2).

## 4. Probability that a pair is compared

The interval I_ij has exactly j-i+1 keys. Because each pivot is chosen uniformly in the current subarray, the first element chosen as pivot in the set I_ij is uniform over the keys of this set. There are two favorable outcomes for the pair z_i and z_j to be compared: choosing z_i first or choosing z_j first.

We can justify uniformity by assigning each key an independent, identically distributed continuous random priority. In a current subarray, the element with the smallest priority is chosen as the pivot. When a pivot outside I_ij is chosen, it does not separate the keys in I_ij; all of those keys continue to lie in the same subarray.

Consider only the priorities of the keys in I_ij. Because they are independent and identically distributed continuously, each key has the same probability of having the smallest priority. Since there are j-i+1 keys, the probability that each key is the first element chosen in this set equals 1/(j-i+1). Adding the two endpoint cases gives probability 2/(j-i+1).

Therefore, the probability that this pair is compared is:

~~~text
P(z_i và z_j được so sánh) = 2 / (j - i + 1)
~~~

This probability depends only on the rank distance j-i. Two keys that are close together have a higher probability of being compared than two keys that are far apart.

### Examples of probability by distance

| Distance j-i | Number of keys in interval I_ij | Probability of being compared |
| ---: | ---: | ---: |
| 1 | 2 | 2/2 = 1 |
| 2 | 3 | 2/3 |
| 3 | 4 | 2/4 = 1/2 |
| 4 | 5 | 2/5 |
| n-1 | n | 2/n |

Two keys with adjacent ranks are always compared: there is no key between them that could act as a pivot to separate them earlier. For the two keys at the two ends of the sequence, there is only a 2/n probability that they are compared.

## 5. Indicator variables for each pair

To sum the number of comparisons, we define an indicator variable for each pair of keys.

For 1 ≤ i < j ≤ n, set:

~~~text
X_ij = 1, nếu z_i và z_j được so sánh
X_ij = 0, nếu không được so sánh
~~~

Each indicator variable takes only the two values 0 and 1. The total number of comparisons between keys is:

~~~text
C_n = sum(X_ij), với mọi cặp 1 ≤ i < j ≤ n
~~~

Since each pair is compared at most once, this sum counts the exact number of comparisons of quicksort under the stated model.

The expectation of an indicator variable equals the probability that the variable takes value 1:

~~~text
E[X_ij] = P(X_ij = 1) = 2 / (j - i + 1)
~~~

### Linearity of expectation

Taking the expectation of both sides of the sum of indicator variables:

~~~text
E[C_n] = E[sum(X_ij)] = sum(E[X_ij])
~~~

We are allowed to interchange the expectation of a sum into the sum of expectations thanks to linearity of expectation. The variables X_ij do not need to be independent of each other. In quicksort, comparison events between different pairs often depend on each other, but that does not affect adding expectations.

Substituting the probability formula:

~~~text
E[C_n] = sum over 1 ≤ i < j ≤ n of 2 / (j - i + 1)
~~~

This is the general expression before simplifying with harmonic numbers.

## 6. Summing by rank distance

We already have one term for each pair. Many pairs have the same rank distance d = j-i and therefore have the same probability of being compared.

For distance d, the pairs are (z_1,z_(1+d)), (z_2,z_(2+d)), ..., (z_(n-d),z_n). There are exactly n-d pairs.

Since each pair at distance d is compared with probability 2/(d+1), the expected contribution of all pairs at that distance is:

~~~text
(n - d) * 2/(d + 1)
~~~

Summing over all distances d from 1 to n-1:

~~~text
E[C_n] = 2 * sum_{d=1}^{n-1} (n - d)/(d + 1)
~~~

Set r = d+1. As d runs from 1 to n-1, r runs from 2 to n:

~~~text
E[C_n] = 2 * sum_{r=2}^{n} (n + 1 - r)/r

     = 2 * [(n + 1) * sum_{r=2}^{n} 1/r - sum_{r=2}^{n} 1]

     = 2 * [(n + 1) * (H_n - 1) - (n - 1)]

     = 2(n + 1)H_n - 4n
~~~

Where H_n is the harmonic number:

~~~text
H_n = 1 + 1/2 + 1/3 + ... + 1/n
~~~

Thus the exact expected number of comparisons of randomized quicksort on n distinct keys, under the stated model, is:

~~~text
E[C_n] = 2(n + 1)H_n - 4n
~~~

## 7. From harmonic numbers to the asymptotic bound

The harmonic number has the approximation:

~~~text
H_n = ln(n) + gamma + O(1/n)
~~~

Where gamma is the Euler–Mascheroni constant. Substituting into the expectation formula:

~~~text
E[C_n] = 2(n + 1)H_n - 4n
       = 2n ln(n) + O(n)
       = Theta(n log n)
~~~

If base-2 logarithm is used, the coefficient of the leading term is 2 ln(2):

~~~text
E[C_n] = 2 ln(2) * n * log_2(n) + O(n)
       ≈ 1.386 * n * log_2(n) + O(n)
~~~

This result tells us that the expected number of comparisons grows as n log n. It also gives the concrete leading coefficient in the pair-counting model, which is useful when comparing with empirical measurements.

## 8. Checking the result using a recurrence relation

The same result can be derived by considering the position of the first pivot. Let c_n = E[C_n] be the expected number of comparisons on n distinct keys, with c_0 = c_1 = 0.

The first partition compares the pivot with the remaining n-1 keys. Since the pivot is chosen uniformly, the number of keys on the left can be r with probability 1/n, where r runs from 0 to n-1. On the right there are n-1-r keys.

Therefore:

~~~text
c_n = (n - 1) + (1/n) *
      sum_{r=0}^{n-1} (c_r + c_(n-1-r))
~~~

The two sub-sums have the same index range, so:

~~~text
c_n = (n - 1) + (2/n) * sum_{r=0}^{n-1} c_r
~~~

Solving this recurrence with c_0 = c_1 = 0 yields:

~~~text
c_n = 2(n + 1)H_n - 4n
~~~

The pairwise method and the recurrence method are two different viewpoints:

- Pairwise analysis explains why a particular pair has a specific probability of being compared.
- The recurrence relation splits the problem by the sizes of the two partitions after the pivot.

Both give the same formula, helping verify the result and deepen understanding of quicksort's structure.

## 9. Hand-computed examples for small n

### Two keys

For n=2, there is only one pair (z_1,z_2). The two keys are always compared because the first pivot must be one of the two keys:

~~~text
P(X_12 = 1) = 2/2 = 1
E[C_2] = 1
~~~

The harmonic number formula also gives:

~~~text
2(2 + 1)H_2 - 4*2 = 6*(3/2) - 8 = 1
~~~

### Three keys

For n=3:

- The two adjacent pairs (z_1,z_2) and (z_2,z_3) are each compared with certainty.
- The pair (z_1,z_3) has probability 2/3 of being compared.

Therefore:

~~~text
E[C_3] = 1 + 1 + 2/3 = 8/3
~~~

We can check using the first pivot: if the pivot is z_2, there are only 2 comparisons; if the pivot is z_1 or z_3, there are 3 comparisons. Each case has probability 1/3:

~~~text
E[C_3] = (2 + 3 + 3)/3 = 8/3
~~~

### Four keys

For n=4, there are three adjacent pairs, two pairs at distance two steps, and one pair at the two ends:

~~~text
E[C_4] = 3*(1) + 2*(2/3) + 1*(1/2)
       = 29/6
       ≈ 4.833
~~~

This example shows that not every pair has the same probability of being compared. The farther apart a pair is in rank, the smaller the probability.

## 10. Good expectation does not eliminate the worst case

The formula 2(n+1)H_n - 4n is the expectation over random pivot choices. It is not the number of comparisons in every run.

If consecutive pivots are all the smallest or largest element of the current subarray, partitioning is always skewed. One branch has n-1 elements, and the other branch is empty. Then the number of comparisons is:

~~~text
C_worst(n) = (n - 1) + (n - 2) + ... + 1
           = n(n - 1)/2
           = Theta(n^2)
~~~

This outcome can still occur with randomized quicksort; it is just that sequences of pivot choices producing extremely skewed partitions have low probability. Therefore, we must distinguish:

- **Worst-case:** the largest number of comparisons over all possible random outcomes, which is Theta(n^2).
- **Expected:** the average over random pivot choices, which is Theta(n log n).
- **Best-case:** when pivots split nearly evenly at each level, the number of comparisons is Theta(n log n).

Randomized quicksort should not be described as having O(n log n) time in every run. The standard guarantee is expected O(n log n) for the number of comparisons on a fixed input with distinct keys.

## 11. Fixed input and source of randomness

Suppose the input is fixed before the algorithm generates the pivot choices. Because each subarray uniformly chooses a pivot, the rank of the first pivot in any subset that still shares a subarray is uniform. Therefore, the expectation formula does not depend on the initial ordering of the distinct keys.

This differs from using deterministic quicksort, which always chooses a fixed position as the pivot, and then assuming the input is a random permutation. The two approaches can yield similar expected analyses in some models, but the source of randomness is different:

- Randomized quicksort: the input can be fixed; the algorithm randomizes the pivot choice.
- Deterministic quicksort on a random permutation: the algorithm is fixed; the input ordering is assumed to be drawn randomly.

If an adversary knows all random outcomes in advance and can choose the input adaptively based on them, the analysis model can differ. The usual guarantee considers a fixed input or an adversary that does not know future random choices in advance.

### Is pivot selection truly uniform?

To use the probability 2/(j-i+1), the pivot must be chosen uniformly within the current subarray. If the random number generator is biased, only samples from a subset, or reuses a fixed position, the probabilities of individual keys are no longer equal and the formula must be adjusted.

A useful way to model this is to assign each key an independent random priority, and treat the key with the smallest priority in the current subarray as the pivot. Uniform random priorities produce a pivot order equivalent to choosing uniformly in each recursive call.

## 12. Duplicate keys and limits of the pairwise formula

The exact formula above assumes all keys are distinct. When there are duplicate keys, the notion of unique ranks z_1 < ... < z_n no longer applies directly to individual elements.

If a two-way partition is used and all elements equal to the pivot are placed on the same side, an input consisting entirely of equal keys can create an almost completely skewed partition. Then the number of comparisons can be Theta(n^2), even though the pivot is chosen uniformly by position.

An approach suitable for data with many duplicates is **three-way partition**: dividing the subarray into three regions smaller than the pivot, equal to the pivot, and larger than the pivot. The region equal to the pivot is finished immediately and does not need further recursion. This avoids repeating work on a group of equal keys.

If one wants to use a rank-based argument, one can attach a unique identifier to each element to create a total order. However, one is then analyzing comparisons on pairs of composite keys (value, identifier), rather than the model that compares only the original values. The equality condition and partition rules must be clearly specified before applying the formula.

## 13. Number of comparisons, running time, and recursion depth

The number of comparisons is an important cost metric, but running time also includes other operations:

- Choosing the pivot index and swapping the pivot into a convenient position.
- Scanning the subarray and moving elements during partitioning.
- Making recursive calls and managing stack frames.
- Handling base cases and empty subregions.

In standard partitioning, the number of scans and moves is typically of the same order as the number of elements processed. Therefore, when the cost of each comparison and each move is constant, the expected total time remains Theta(n log n). If key comparisons have a cost depending on key length, that cost must be multiplied or analyzed separately.

### Recursion depth

The number of comparisons and recursion depth are two different quantities. A recursion tree can have a large total number of nodes or total work yet small height; conversely, a sequence of skewed partitions produces large height.

With independent and uniform random pivots, the expected recursion depth is O(log n), but the worst case is still O(n). Thus, the expected recursion stack memory is typically O(log n), while the worst-case can be O(n).

An implementation technique is to recurse on the smaller partition and use a loop to process the larger partition. This technique bounds the explicit stack depth at O(log n), even when a partition is very skewed, provided the loop is written correctly. It does not reduce the worst-case number of comparisons of the algorithm.

### Auxiliary memory

Besides the input array, quicksort typically needs memory for the recursion stack. Partitioning itself can be done in place, so it does not require an auxiliary array of size n like merge sort. However, “in-place” does not mean zero auxiliary memory: the recursion stack still needs to be accounted for.

## 14. Empirical measurement of the number of comparisons

The expected result can be checked by running quicksort many times with different seeds and counting the number of key comparisons. A single measurement is not enough to verify the expectation because each seed produces a different partition tree.

### Measurement design

1. Create a sequence of n distinct keys and keep the original sequence unchanged across all runs.
2. For each run, copy the original sequence and run quicksort with a different random seed.
3. Increment the counter precisely at the place where the algorithm performs a key comparison.
4. Repeat sufficiently many times to compute the sample mean.
5. Compare the sample mean with the theoretical value 2(n+1)H_n - 4n.
6. Increase n across multiple levels to observe a growth rate close to n log n.

Do not change the input sequence between runs if the goal is to isolate the effect of pivot selection. Also clearly define whether the counter includes comparisons in partition checks, duplicate-key comparisons, or auxiliary comparisons in the code.

### Table of results to record

| Quantity | Meaning |
| --- | --- |
| n | Number of distinct keys |
| Seed | State of the random number generator |
| Comparisons | Number of key comparisons in a single run |
| Sample mean | Average number of comparisons across runs |
| Theoretical mean | 2(n+1)H_n - 4n |
| Maximum observed | Largest number of comparisons observed in the sample |
| Runtime | Execution time, measured separately from the counter if the counter causes overhead |

The sample mean does not necessarily equal the theoretical expectation exactly. The discrepancy shrinks as the number of runs increases, though the amount of fluctuation still depends on n and the sample size. Maximum observed is only the maximum among the measured runs, not the mathematical worst-case.

### Comparison with fixed-pivot quicksort

One can additionally run quicksort that always picks the last element as pivot on the same ascending sequence, descending sequence, and shuffled sequence. This experiment illustrates that a deterministic algorithm can be sensitive to input order, whereas randomized quicksort has an expected number of comparisons independent of the fixed order of distinct keys.

## 15. Common mistakes in analysis

- **Counting every pair with the same probability:** a pair at rank distance d has probability 2/(d+1), not the same probability for every pair.
- **Using 2/n for every pair:** the probability 2/n applies only to the pair at the two ends of the entire sequence; for the pair z_i,z_j one must use 2/(j-i+1).
- **Adding the number of pairs instead of adding expectations:** the total number of pairs is n(n-1)/2, but not all pairs are compared.
- **Requiring indicator variables to be independent:** linearity of expectation does not require the independence assumption.
- **Forgetting the number of pairs at each distance:** at distance d there are n-d pairs, not n pairs.
- **Confusing expectation with worst-case:** the expectation is Theta(n log n), while the worst-case is still Theta(n^2).
- **Ignoring the distinct-keys assumption:** duplicate keys can make two-way partitioning unbalanced; separate analysis or three-way partitioning is needed.
- **Failing to specify the partition scheme:** the pair-counting formula is based on the model where each pivot is compared with every other key in the subarray exactly once.
- **Equating the number of comparisons with all costs:** actual running time also includes swaps, memory accesses, recursive calls, and random number generator cost.
- **Concluding that a single run must be close to the expectation:** a single seed can produce a much higher number of comparisons; expectation describes the average over random choices.

## 16. Workflow for analysis by counting pairs

When applying this technique to another randomized algorithm, follow these steps:

1. Identify the objects or pairs of objects that can interact during execution.
2. Define an indicator variable for the event that a pair interacts or is compared.
3. Find the necessary and sufficient condition for the event to occur.
4. Compute the probability of the event based on the random choices.
5. Express the total cost as a sum of indicator variables.
6. Use linearity of expectation to convert the expectation of the sum into the sum of expectations.
7. Group equivalent terms and simplify the sum.
8. Use an appropriate asymptotic bound to interpret the result.
9. State clearly the assumptions, edge cases, and type of guarantee being proved.

For quicksort, the interacting objects are pairs of keys; the event is that the pair is compared; the condition for occurrence is that one endpoint is chosen as the first pivot in the rank interval between the two keys. This structure leads directly to the probability formula and the harmonic sum.

## Conclusion

Analyzing randomized quicksort by the number of compared pairs turns a complex recursive process into a sum of simple events. For two keys with ranks i and j, they are compared when one of the two is the first pivot chosen in the interval from i to j. That probability equals 2/(j-i+1).

Using indicator variables and linearity of expectation, we obtain the exact expected number of comparisons 2(n+1)H_n - 4n, i.e., Theta(n log n). This result does not require the indicator variables to be independent, but relies on the assumptions of distinct keys, uniformly chosen pivots, and the stated partition model.

Randomized quicksort still has a worst-case of Theta(n^2), even though the expectation is Theta(n log n). When reading or designing a randomized analysis, always distinguish the type of guarantee, identify the source of randomness, state the cost model, and check assumptions about the data.
