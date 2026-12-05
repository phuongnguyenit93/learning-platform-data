# Linear search and target position distribution

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. We also examine lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Searching and Sorting** chapter. Linear search is a way to find a value by checking elements sequentially from the beginning of the sequence until the target element is encountered or the sequence ends. The approach is very simple, does not require sorted data, and typically needs only constant auxiliary memory.

However, actual running time does not depend only on the number of elements n. It also depends on **the position of the first occurrence of the target element** and the probability that each position is queried. If the element usually lies near the beginning of the sequence, the expected number of comparisons can be small; if positions are uniformly distributed, the average number of comparisons grows linearly with n; if the element is frequently absent or near the end, the algorithm usually has to scan almost the entire sequence.

Therefore, when analyzing linear search, three questions need to be separated: the cost for a specific position, the worst-case cost, and the expected cost under a clearly stated distribution model.

## 1. Problem model and algorithm

Given an unsorted sequence:

\[
A[0],A[1],\ldots,A[n-1]
\]

and a target value x. We want to return the index of the first occurrence of x; if x does not appear, return -1.

Pseudocode:

~~~text
LINEAR-SEARCH(A, n, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return -1
~~~

The algorithm checks each element in order from left to right. When a comparison succeeds, it stops immediately. If no element matches, the loop goes through all n elements.

### 1.1. Invariant and correctness

At the start of each iteration with index i, we have the invariant:

**Every position from 0 to i−1 does not contain x.**

- Before the first iteration, the checked segment is empty, so the invariant holds.
- If A[i] differs from x, after this iteration every position from 0 to i does not contain x; the invariant is maintained for the next iteration.
- If A[i] equals x, since every position before i has already been checked and is not equal to x, i is indeed the position of the first occurrence of x. Returning i is correct.
- If the loop terminates, every position in the sequence has been checked and is not equal to x; returning -1 is correct.

Therefore, the algorithm returns the index of the first occurrence if present, and returns -1 if absent.

### 1.2. Number of comparisons as the primary metric

In the basic model, each check A[i] == x is counted as one comparison with O(1) cost. The number of comparisons depends on the search outcome:

- If x is at the first position, only 1 comparison is needed.
- If x is at position k using 1-based indexing, k comparisons are needed.
- If x is not in the sequence, n comparisons are needed.

Analyzing by comparison count helps us separate algorithmic behavior from auxiliary costs of the language, allocation, or system. If comparing objects has a high cost, the number of comparisons must be multiplied by its actual cost.

## 2. Cost by position of occurrence

Using indices from 1 to n makes expressing positions easier. Let K be the position of the first occurrence of x.

If x appears at position K, the algorithm performs exactly K comparisons:

\[
C(n\mid K=k)=k,\qquad 1\leq k\leq n
\]

If x does not appear, set \(K=\bot\), in which case:

\[
C(n\mid K=\bot)=n
\]

This is the exact cost formula by position, assuming each comparison has equal cost.

### 2.1. Best case

The best case occurs when the target element is at the first position:

\[
C_{\mathrm{best}}(n)=1=\Theta(1)
\]

If n can be 0, an empty sequence requires 0 comparisons. For n at least 1, the best bound is one comparison.

### 2.2. Worst case

The worst case occurs when x is at the last position or does not appear:

\[
C_{\mathrm{worst}}(n)=n=\Theta(n)
\]

There is no way to be certain x is not at an unchecked position without additional information about the sequence. For an unsorted sequence with only ordinary access/comparison operations, the algorithm must be able to check up to the last element.

### 2.3. The average case has no fixed value unless a distribution is specified

One cannot conclude the average number of comparisons from n alone. We must know or assume the probability that x appears at each position and the probability that x is absent.

For example, if x is always present and each position has equal probability, the expected number of comparisons is \((n+1)/2\). But if x always appears at the beginning of the sequence, the expectation is only 1. If x is frequently absent, the expectation can be close to n.

Therefore, the “average case” always requires a distribution model or an input set with a clear selection rule.

## 3. Probability model for the target position

Suppose we have a random query. Let:

- \(p_k\) be the probability that the first occurrence position of x is k, for \(1\leq k\leq n\).
- \(p_{\bot}\) be the probability that x does not appear in the sequence.

The probabilities satisfy:

\[
\sum_{k=1}^{n}p_k+p_{\bot}=1
\]

The expected number of comparisons is:

\[
\boxed{
\mathbb E[C]
=\sum_{k=1}^{n}k\,p_k+n\,p_{\bot}
}
\]

This is the general formula for linear search on an unsorted sequence. It shows that each position contributes according to its cost k, while unfound queries contribute n comparisons.

If probabilities change over time or by query type, one must use the distribution corresponding to the workload being analyzed. A uniform distribution must not be assumed without reason.

### 3.1. Element is always present and position is uniformly distributed

Suppose x always appears exactly once and each position from 1 to n has probability \(1/n\):

\[
p_k=\frac1n,\qquad p_{\bot}=0
\]

Then:

\[
\begin{aligned}
\mathbb E[C]
&=\sum_{k=1}^{n}k\frac1n\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}
\end{aligned}
\]

Hence:

\[
\mathbb E[C]=\Theta(n)
\]

This is the result commonly called the average cost of linear search when the target position is uniformly distributed and the element is guaranteed to exist.

### 3.2. With probability of an unfound query

Suppose the probability that x is absent is q. With probability \(1-q\), x is present and its position is uniformly distributed among the n positions.

The conditional expectation when x is present is \((n+1)/2\); when x is absent, it is n. By the law of total expectation:

\[
\begin{aligned}
\mathbb E[C]
&=(1-q)\frac{n+1}{2}+qn\\
&=\frac{n+1+q(n-1)}2
\end{aligned}
\]

Some cases:

- q = 0: \((n+1)/2\) comparisons.
- q = 1: n comparisons.
- q is a positive constant: the expectation is still \(\Theta(n)\).

The rate of failed queries can increase the constant factor of the linear cost, even if it does not necessarily change the asymptotic order.

### 3.3. Example of computing expectation under a non-uniform distribution

Suppose n = 4, the element is always present, and the probabilities of the first occurrence position are:

\[
p_1=\frac12,\quad
p_2=\frac14,\quad
p_3=\frac18,\quad
p_4=\frac18
\]

We have:

\[
\begin{aligned}
\mathbb E[C]
&=1\cdot\frac12
+2\cdot\frac14
+3\cdot\frac18
+4\cdot\frac18\\
&=\frac{15}{8}=1.875
\end{aligned}
\]

If the position were uniformly distributed across the four positions, the expectation would be 2.5 comparisons. In this example, the element usually appears near the beginning, so the expectation is lower.

This does not change the worst-case bound: there can still be a query requiring 4 comparisons.

## 4. A front-concentrated distribution can yield constant expectation

Suppose the probability of the first occurrence position decreases geometrically:

\[
p_k=2^{-k},\quad 1\leq k<n
\]

and:

\[
p_n=2^{-(n-1)}
\]

The probabilities sum to 1. The expected number of comparisons is:

\[
\mathbb E[C]
=\sum_{k=1}^{n-1}\frac{k}{2^k}
+\frac{n}{2^{n-1}}
\]

Using the summation formula:

\[
\sum_{k=1}^{m}\frac{k}{2^k}
=2-\frac{m+2}{2^m}
\]

with m = n−1, we obtain:

\[
\mathbb E[C]=2-\frac1{2^{n-1}}
\]

Therefore:

\[
\mathbb E[C]<2
\]

and the expectation is \(O(1)\), even though the worst case is still \(\Theta(n)\).

This example shows that the following two statements can be simultaneously true:

- The worst case of linear search is linear.
- Under a position distribution strongly concentrated near the front, the expected number of comparisons is constant.

The constant-expectation conclusion holds only under the stated probability model. If the workload changes and elements appear near the end more often, the expectation will increase.

### 4.1. Do not generalize from one distribution to all inputs

Expected-value analysis does not guarantee that every query is fast. It only describes a probability-weighted average.

A system may process most queries very quickly while still having some queries that must scan the entire sequence. If slow queries affect maximum latency commitments, one must also examine the worst-case bound or time percentiles, not just the expectation.

### 4.2. Expected number of comparisons and actual running time

If each comparison has cost c and the loop has a fixed overhead h, a simple model is:

\[
T\approx h+cC
\]

Then:

\[
\mathbb E[T]\approx h+c\mathbb E[C]
\]

In practice, the cost per iteration may not be identical due to cache, paging, branching, and data location. The expectation formula on the comparison model remains a starting point for understanding algorithmic behavior; benchmarks need to measure additional system factors.

## 5. From position probabilities to storage order

If there are many queries and it is known which elements are searched more often, the order of elements in the sequence can affect the total number of comparisons.

Suppose keys are distinct, key i is queried with probability \(p_i\), and every query succeeds. If key i is placed at position \(r_i\), the expected number of comparisons is:

\[
\mathbb E[C]=\sum_i p_i r_i
\]

To reduce the expectation, keys with high query probabilities should be placed at small positions.

### 5.1. Exchange argument

Consider two keys A and B with query probabilities \(p_A\) and \(p_B\), respectively, with \(p_A\geq p_B\). Suppose A precedes B at two consecutive positions r and r+1.

The cost contribution of the two keys when keeping the order A, B is:

\[
p_A r+p_B(r+1)
\]

If swapped to B, A:

\[
p_B r+p_A(r+1)
\]

The difference between the old cost and the new cost is:

\[
p_B-p_A\leq 0
\]

Therefore, placing the key with higher query probability earlier does not increase the expectation. Repeating the swap shows that ordering keys in non-increasing order of query probability minimizes the total number of comparisons in this model.

### 5.2. Example

There are three keys A, B, C with query probabilities:

\[
p_A=0.6,\quad p_B=0.3,\quad p_C=0.1
\]

If stored in the order A, B, C:

\[
\mathbb E[C]=0.6(1)+0.3(2)+0.1(3)=1.5
\]

If stored in the order C, B, A:

\[
\mathbb E[C]=0.1(1)+0.3(2)+0.6(3)=2.5
\]

The two orders have the same number of elements and the same worst-case bound, but their expectations differ significantly.

### 5.3. When is reordering allowed?

Sorting elements by query frequency is suitable only if the original order does not carry meaning that must be preserved. If the sequence represents history, priority order, data with fixed indices, or results that must preserve the input order, elements cannot be arbitrarily swapped.

One can maintain a secondary index by frequency, use a hash table, or use another search structure. In that case, one must account for the construction, update, memory, and lookup costs of the new structure. One cannot compare only the comparison count of linear search against the query cost of a structure built for free.

## 6. Adaptive linear search: move-to-front

When the same sequence is queried many times and the order can change, one adaptive strategy is move-to-front: after finding an element, move it to the front of the sequence.

Conceptual pseudocode:

~~~text
MOVE-TO-FRONT-SEARCH(list, x):
    previous = null
    current = list.head

    while current != null:
        if current.value == x:
            if previous != null:
                unlink current
                insert current at list.head
            return current

        previous = current
        current = current.next

    return NOT_FOUND
~~~

The cost of a query is still equal to the current position of the found element; a failed query still has to traverse the entire list. However, frequently queried elements tend to migrate toward the front, reducing the cost of subsequent queries.

This strategy is useful when query frequencies are unknown in advance but are stable over time. It does not guarantee O(1) for every query, and an infrequently queried element can still remain near the end of the list.

### 6.1. Cost of updating the order

Move-to-front adds the cost of updating links after finding the element. For a linked list, if a pointer to the previous node is already kept, unlinking and inserting at the head can be O(1). For an array, moving an element to the front usually requires shifting the preceding elements, which can cost O(n).

Therefore, when evaluating an adaptive strategy, one must account for all of the following:

- The number of comparisons to find the element.
- The cost of changing position.
- The effect on subsequent queries.
- The cost of maintaining the order or a secondary index.

### 6.2. Failed queries do not move any element

If x is not in the list, move-to-front has no element to bring to the front. The cost is still n comparisons and the order remains unchanged. If the failed query rate is high, the benefit of this strategy can be small.

## 7. Linear search on arrays and linked lists

The number of comparisons can be the same, yet memory access costs differ.

### 7.1. Arrays

With an array, elements are stored contiguously in memory. Sequential traversal usually takes good advantage of CPU cache and prefetching. Accessing A[i] in each iteration has constant cost in the RAM model.

The auxiliary memory of the algorithm is O(1). If only the first position needs to be found, no auxiliary structure is needed.

### 7.2. Linked lists

With a singly linked list, each iteration steps from the current node to the next node. The number of comparisons is still k if the first target element is at the k-th node, but the nodes may be scattered in memory.

Traversing a list can incur more cache misses than an array. Accessing by the k-th index is also not O(1); one must traverse the preceding nodes. Linear search already traverses sequentially so it does not require random access, yet locality can still differ.

### 7.3. Comparison

| Characteristic | Array | Singly linked list |
|---|---|---|
| Number of comparisons when finding position k | k | k |
| Accessing the next element | O(1) | O(1) via link |
| Memory contiguity | Usually high | Not guaranteed |
| Auxiliary memory of search | O(1) | O(1) |
| Retrieving element by arbitrary index | O(1) | O(n) |
| Cache cost during scan | Usually favorable | Depends on node allocation |

Asymptotic notation describes the number of operations in terms of n. It does not fully describe memory latency, locality, or I/O cost. For data larger than cache, empirical measurement can show substantial differences even when the number of comparisons is identical.

## 8. Linear search with early termination in a sorted sequence

This lesson focuses on unsorted sequences, but a common variant should be distinguished. If the sequence is sorted in ascending order, we can stop when A[i] is greater than x:

~~~text
LINEAR-SEARCH-SORTED(A, n, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
        if A[i] > x:
            return -1
    return -1
~~~

If x is absent, the algorithm only needs to advance to the insertion position of x and stop, rather than always scanning all n elements. The cost depends on the insertion position.

However, if many queries are needed on sorted data, binary search usually reduces the number of comparisons to O(log n). The initial sorting cost must also be included if the data is not yet sorted.

One must not apply the formula “a failed query costs n comparisons” to the early-termination variant on a sorted sequence. That formula belongs to linear search on an unsorted sequence.

## 9. Lower bound and when linear search is appropriate

For an unsorted sequence, without an index or additional information, an exact search algorithm in the worst case must inspect n elements.

Reason: if the algorithm stops after inspecting fewer than n elements and has not found x, there is still at least one uninspected element. The input can be completed so that this uninspected element is precisely x. The algorithm cannot distinguish that input from an input not containing x based on the comparisons already performed.

Therefore, the worst-case lower bound is:

\[
\Omega(n)
\]

Linear search uses O(n) comparisons in the worst case, so it achieves the optimal bound:

\[
T_{\mathrm{worst}}(n)=\Theta(n)
\]

This lower bound assumes the sequence is unsorted, there is no auxiliary index, and the algorithm can gather information about elements only by inspecting them. If an auxiliary data structure has been built in advance, the problem model is different.

### 9.1. When linear search is a good choice

- Small sequence, few elements.
- Only a few queries, so the cost of building an index is not worthwhile.
- Data is unsorted and cannot be sorted because order must be preserved.
- Elements usually appear near the front and the query distribution can take advantage of that.
- Data arrives as a stream and needs sequential processing.
- The data structure supports sequential traversal but does not support random access.

### 9.2. When to consider another structure

If there are many queries on the same data, it may be worthwhile to build a hash table, a search tree, or sort the sequence and then use binary search.

A simple comparison:

| Approach | Preprocessing | One query | Notes |
|---|---:|---:|---|
| Linear search | O(1) | O(n) worst case | No sorting needed |
| Sort then binary search | Usually O(n log n) | O(log n) | Must preserve mapping if original indices must be returned |
| Hash table | Usually O(n) expected to build | O(1) expected | Depends on hash function and collision handling |
| Balanced search tree | O(n log n) to build from n keys depending on method | O(log n) | Supports ordered updates |

If there are Q queries, the total cost of linear search is approximately O(Qn) in the worst case. Sorting once and then performing Q binary search queries typically costs O(n log n + Q log n), not counting the cost of retaining original indices. A hash table has its own expected construction and query costs.

One should not compare a single query against a structure preprocessed for free. Compute the total cost over the lifetime of data usage.

## 10. Empirical measurement by position distribution

Benchmarking linear search must reflect the actual query distribution. Measuring only a random array and a random value is not enough if the production workload has a different hit rate or position distribution.

One should construct test groups:

1. Found at the beginning of the sequence.
2. Found in the middle of the sequence.
3. Found at the end of the sequence.
4. Not found.
5. Uniformly distributed positions.
6. Front-concentrated distribution.
7. Non-uniform distribution by query frequency.
8. Empty sequence or single-element sequence.

Record the number of comparisons alongside running time. Comparison count helps verify the theoretical model; actual running time is also affected by cache, branching, allocation, and the environment.

### 10.1. Distinguishing mean metrics from percentiles

A workload where most queries are fast but a few queries are very slow can have a relatively low expectation while p95 or p99 latency remains high.

If the system has deadline-based response requirements, also measure:

- Mean number of comparisons.
- Median and time percentiles.
- Failed query rate.
- Element position when found.
- Sequence size.
- Hotness of the data in cache.

Do not replace the worst-case bound with an average benchmark.

## 11. Common mistakes

**Saying linear search always needs n comparisons.** If the element appears early, the algorithm stops immediately. n is the worst-case bound, not the cost of every query.

**Saying the average cost is (n+1)/2 without stating assumptions.** This formula assumes the element is guaranteed to be present and positions are uniformly distributed. Failed queries or skewed distributions change the expectation.

**Ignoring the probability of not finding the element.** If the element is absent, linear search on an unsorted sequence must inspect all n elements.

**Using key probabilities in place of position probabilities without mapping.** The probability of querying a key determines cost only when knowing which position that key is at. If the order changes, the position distribution also changes.

**Confusing expectation with a guarantee for individual queries.** Low expectation does not prevent a specific query from having to scan the whole sequence.

**Comparing with binary search on unsorted data while ignoring sorting cost.** To use binary search, the data must be ordered or have a structure supporting order.

**Ignoring update cost when using move-to-front.** Search may reduce comparisons in the future, but moving elements also has a cost.

**Treating arrays and lists as having identical actual running time.** The number of comparisons may be the same, but locality and cache misses can differ.

**Concluding O(1) from one favorable distribution for all workloads.** Expected O(1) applies only when position probabilities are concentrated as assumed by the model.

**Forgetting to handle duplicate elements.** If required to return the first occurrence, the cost is determined by the first duplicate position, not an arbitrary occurrence.

## 12. Workflow for analyzing linear search

When analyzing a linear search problem, follow these steps:

1. **Identify the data structure:** is the sequence sorted, is it an array or a list?
2. **Identify the stopping condition:** return the first occurrence, any occurrence, or just check existence?
3. **Count cost by position:** how many comparisons does an element at position k require?
4. **Determine cost when absent:** must it scan the entire sequence, or can it stop early due to ordering?
5. **State the distribution:** what are the probability of each position and the probability of a failed query?
6. **Compute the expectation:** use the weighted sum according to the distribution, do not default to uniform.
7. **Separate best, expected, and worst:** do not use one result in place of all three.
8. **Consider multiple queries:** add preprocessing, update, and all Q queries' costs.
9. **Consider memory and locality:** does the algorithm create auxiliary structures, is the data contiguous?
10. **Cross-check with benchmarks:** does the measured workload reflect the actual query distribution?

Formulas to remember:

\[
\mathbb E[C]
=\sum_{k=1}^{n}k\,p_k+n\,p_{\bot}
\]

and in the case where successful positions are uniformly distributed and the element is always present:

\[
\mathbb E[C]=\frac{n+1}{2}
\]

## 13. Self-check exercises

**Exercise 1.** A sequence has n elements. If x is at the k-th position using 1-based indexing, how many comparisons does linear search perform?

**Exercise 2.** If x is guaranteed to be present and its position is uniformly distributed, compute the expected number of comparisons.

**Exercise 3.** If x is absent with probability q and when present its position is uniformly distributed, write the expectation formula.

**Exercise 4.** With n = 4 and position distribution \(p=(1/2,1/4,1/8,1/8)\), compute the expected number of comparisons.

**Exercise 5.** A workload has position distribution \(p_k=2^{-k}\) for k from 1 to n−1 and \(p_n=2^{-(n-1)}\). What value does the expected number of comparisons approach as n increases?

**Exercise 6.** Why does O(1) expectation under a front-concentrated distribution not contradict the Θ(n) worst-case bound?

**Exercise 7.** There are three keys A, B, C with query probabilities 0.6, 0.3, 0.1 respectively. Compute the expectation when storing A-B-C and when storing C-B-A.

**Exercise 8.** Why can linear search on a sorted list stop before reaching the end when x is not found?

**Exercise 9.** If there are Q queries on the same unsorted sequence, what is the worst-case bound on the total number of comparisons of linear search?

**Exercise 10.** When can move-to-front reduce average cost, and why do failed queries not benefit directly?

### Suggested answers

1. k comparisons, because the algorithm checks from the beginning up to position k.
2. \((1+2+\cdots+n)/n=(n+1)/2\).
3. \(\mathbb E[C]=(1-q)(n+1)/2+qn=(n+1+q(n-1))/2\).
4. \(1(1/2)+2(1/4)+3(1/8)+4(1/8)=15/8=1.875\).
5. The expectation is \(2-2^{-(n-1)}\), which approaches 2.
6. The worst-case bound considers the most unfavorable position, whereas the expectation is weighted by the distribution. Trailing positions still exist, but with very small probability.
7. A-B-C: \(0.6+0.6+0.3=1.5\). C-B-A: \(0.1+0.6+1.8=2.5\).
8. When A[i] is greater than x, all subsequent elements are also greater than x, so no match can exist in the remainder.
9. \(O(Qn)\), and it can reach \(\Theta(Qn)\) if all queries are absent or at the end.
10. When frequently queried elements tend to be brought to the front, subsequent searches require fewer comparisons. Failed queries do not find a node to move and still must scan the entire list.

## Conclusion

Linear search has a cost equal precisely to the position of the first occurrence of the target element; if the element is absent in an unsorted sequence, the algorithm must check all n elements. Therefore, the best case is \(\Theta(1)\), the worst case is \(\Theta(n)\), and the expected cost depends on the position distribution and the failed query rate.

Use a clear probability model to compute the expectation, distinguish average results from worst-case guarantees, and include preprocessing costs when comparing against other data structures. If query frequencies are concentrated on certain keys and the order can change, sorting by probability or move-to-front can reduce the expected number of comparisons. Every conclusion must state the conditions on the data, ordering, and workload.
