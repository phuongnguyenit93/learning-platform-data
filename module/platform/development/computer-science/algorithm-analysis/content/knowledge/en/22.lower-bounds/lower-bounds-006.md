# Comparison lower bound for sorting distinct keys from n! permutations

## Learning objectives

After this lesson, you can:

- Explain why \(n\) distinct keys have \(n!\) input orders that must be distinguished.
- Model a comparison-based sorting algorithm using a binary decision tree.
- Prove the decision tree must have at least \(n!\) leaves.
- Derive the worst-case lower bound \(\lceil\log_2(n!)\rceil\) comparisons.
- Use Stirling's formula to prove the lower bound is \(\Omega(n\log n)\).
- Distinguish the worst-case lower bound from the average-case lower bound on uniform permutations.
- Understand why randomization does not eliminate the lower bound in the exact comparison model.
- Identify the scope of applicability and cases where non-comparison algorithms can achieve linear time.

## 1. The problem of sorting distinct keys

Given \(n\) elements with pairwise distinct keys:

\[
x_1,x_2,\ldots,x_n.
\]

The goal is to output the elements in ascending key order. We assume the algorithm can only learn relationships between keys through pairwise element comparisons, such as:

\[
compare(x_i,x_j).
\]

Because the keys are distinct, the comparison outcome has only two possibilities:

\[
x_i<x_j
\qquad\text{or}\qquad
x_i>x_j.
\]

There is no equality case.

This model is called the **comparison sorting model**. Algorithms such as mergesort, heapsort, insertion sort, and Quicksort belong to this model.

The model's lower bound answers the question: no matter how cleverly we design an algorithm, at least how many comparisons are needed in the worst case?

The central result is:

\[
\boxed{
C_{\text{worst}}(n)\geq
\left\lceil\log_2(n!)\right\rceil
}
\]

and hence:

\[
\boxed{
C_{\text{worst}}(n)=\Omega(n\log n).
}
\]

This lower bound does not depend on how source code is organized or on auxiliary data structures. It stems from the number of input possibilities the algorithm must distinguish.

## 2. Why are there \(n!\) input orders?

View the elements as objects with distinct labels. Before knowing the key order, each element can appear at any position in the ascending order.

The number of ways to arrange \(n\) distinct elements is:

\[
n!=n(n-1)(n-2)\cdots2\cdot1.
\]

One can count position by position:

- The first position has \(n\) choices.
- The second position has \(n-1\) remaining choices.
- The third position has \(n-2\) remaining choices.
- Continue until the last position has one remaining choice.

By the product rule, the total number of permutations is \(n!\).

For example, with three elements \(a,b,c\), the six possible input orders are:

\[
abc,\ acb,\ bac,\ bca,\ cab,\ cba.
\]

Each order represents a different order relation among the elements. A correct sorting algorithm must identify which permutation is occurring in order to output the correct ascending order.

Importantly, the algorithm does not necessarily have to inspect every pair of elements. It only needs to perform enough comparisons to determine one of the \(n!\) possibilities.

## 3. Comparison decision trees

We represent the execution of a comparison-based sorting algorithm by a decision tree.

- Each internal node represents a comparison between two keys.
- Each outgoing edge represents an outcome of the comparison.
- Each leaf represents an execution outcome where the order has been determined and the result is output.

With distinct keys, each comparison has two outcomes, so each node has at most two branches.

An abstract tree can be illustrated as follows:

~~~text
                    compare(a, b)
                    /           \
                 a < b           a > b
                  /                 \
           compare(a, c)        compare(b, c)
             /      \              /      \
           ...      ...          ...      ...
            \        |            |       /
                 các lá kết quả
~~~

This is a conceptual diagram. The real tree depends on the algorithm and earlier comparison outcomes.

The tree may be unbalanced:

- Some inputs lead to a leaf at shallow depth.
- Some inputs require more comparisons and lead to a deep leaf.
- The depth of a leaf equals the number of comparisons performed on the path from root to leaf.

Therefore, the tree height is the maximum number of comparisons of the algorithm over the inputs represented by the tree.

## 4. Each leaf can represent only one permutation

This is the crucial step of the proof.

Suppose two inputs have different relative orders yet the algorithm reaches the same leaf. Then the entire sequence of comparison outcomes on both inputs is identical.

At the leaf, the algorithm has the same observable information and must therefore produce the same output order.

Yet two inputs with different relative orders demand two different output orders. One fixed output cannot correctly sort both of those orders.

This contradicts the requirement that the algorithm be correct on all inputs.

Therefore, each input permutation needs to be distinguished by a separate leaf. If there are \(n!\) permutations, the decision tree must have at least:

\[
L\geq n!
\]

reachable leaves.

A leaf can correspond to a specific comparison path. The algorithm does not need to know the exact numeric value of each key; it must know enough order relations to determine the output order.

## 5. How many leaves does a binary tree have?

A binary tree of height \(h\) has at most:

\[
2^h
\]

leaves.

The reason is that at depth \(d\), the maximum number of nodes is \(2^d\). If all leaves are at level \(h\), the maximum number of leaves reaches \(2^h\). If the tree is incomplete, the number of leaves cannot exceed that limit.

Because the decision tree needs at least \(n!\) leaves:

\[
2^h\geq n!.
\]

Taking base-2 logarithm of both sides:

\[
h\geq\log_2(n!).
\]

The number of comparisons is an integer, so:

\[
\boxed{
h\geq\left\lceil\log_2(n!)\right\rceil.
}
\]

This is the worst-case lower bound for every sorting algorithm based on comparing distinct keys.

This bound does not say every input needs that many comparisons. It says there must exist at least one input with a path of length at least that bound.

## 6. Examples with three and four elements

### Three elements

For \(n=3\):

\[
3!=6.
\]

Therefore:

\[
C_{\text{worst}}(3)
\geq\lceil\log_2 6\rceil
=3.
\]

An algorithm sorting three elements cannot guarantee always finishing in just two comparisons, because a binary tree of height 2 has at most four leaves, fewer than the six permutations needing to be distinguished.

### Four elements

For \(n=4\):

\[
4!=24.
\]

We have:

\[
2^4=16<24\leq32=2^5.
\]

Thus:

\[
C_{\text{worst}}(4)\geq5.
\]

A tree of height 4 cannot have enough for 24 leaves; height at least 5 is required.

### Some small values

| Number of elements \(n\) | Number of permutations \(n!\) | \(\lceil\log_2(n!)\rceil\) |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 1 |
| 3 | 6 | 3 |
| 4 | 24 | 5 |
| 5 | 120 | 7 |
| 6 | 720 | 10 |
| 7 | 5.040 | 13 |
| 8 | 40.320 | 16 |

The table shows the minimum number of comparisons grows rapidly with \(n\). This is still only a lower bound; the comparison count of a specific algorithm may be larger.

## 7. From \(\log_2(n!)\) to \(n\log n\)

To understand the asymptotic growth rate, we use Stirling's formula:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Taking base-2 logarithm:

\[
\begin{aligned}
\log_2(n!)
&=\log_2\left(
\sqrt{2\pi n}\left(\frac ne\right)^n
\right)+o(1)\\
&=\frac12\log_2(2\pi n)
+n\log_2 n
-n\log_2 e
+o(1).
\end{aligned}
\]

Therefore:

\[
\log_2(n!)
=
n\log_2n
-(\log_2e)n
+\frac12\log_2(2\pi n)
+O(1/n).
\]

The dominant term is:

\[
n\log_2n.
\]

The remaining terms have smaller growth rates. Hence:

\[
\log_2(n!)=\Theta(n\log n).
\]

Combined with the decision tree bound:

\[
\boxed{
C_{\text{worst}}(n)=\Omega(n\log n).
}
\]

In other words, every comparison-based sorting algorithm requires at least a number of comparisons proportional to \(n\log n\) in the worst case.

## 8. Meaning of the \(\Omega\) notation

The notation:

\[
C(n)=\Omega(n\log n)
\]

means there exist constants \(c>0\) and \(n_0\) such that for all \(n\geq n_0\):

\[
C(n)\geq c\,n\log n.
\]

This is an asymptotic lower bound. It neither asserts that the comparison count equals exactly \(n\log n\), nor points to a specific algorithm.

One must distinguish:

- **Lower bound:** every algorithm in the considered model must spend at least this level in the stated case.
- **Upper bound:** a specific algorithm can finish with no more than this level.
- **Tight bound:** the lower bound and upper bound have the same growth order.

For comparison-based sorting, the \(\Omega(n\log n)\) lower bound combined with algorithms like mergesort or heapsort having an \(O(n\log n)\) upper bound shows the optimal worst-case time order is:

\[
\Theta(n\log n).
\]

## 9. Average-case lower bound on uniform permutations

The decision tree bound does not only restrict the longest path. It also yields a lower bound on the average number of comparisons if all input permutations are equally likely.

For a deterministic decision tree in the comparison model, each input permutation generates exactly one path because all comparison outcomes are determined by the relative order of the keys. Two different permutations must go to two different leaves. Therefore, when counting only reachable leaves, the tree has exactly \(n!\) leaves. Let the depth of the leaf corresponding to permutation \(\pi\) be \(d_\pi\).

Kraft's theorem for binary trees:

\[
\sum_{\pi}2^{-d_\pi}\leq1.
\]

If the input is uniformly distributed over permutations, the expected number of comparisons is:

\[
E[C]=\frac1{n!}\sum_{\pi}d_\pi
\]

because each permutation has probability \(1/n!\).

The function \(f(x)=2^{-x}\) is convex. By Jensen's inequality:

\[
2^{-E[C]}
\leq
\frac1{n!}\sum_{\pi}2^{-d_\pi}
\leq\frac1{n!}.
\]

Hence:

\[
E[C]\geq\log_2(n!).
\]

Therefore, under the uniform distribution over \(n!\) permutations:

\[
\boxed{
E[C]\geq\log_2(n!)=\Omega(n\log n).
}
\]

This average-case bound applies to the uniform distribution. If inputs come from a different distribution, the average number of comparisons may differ; then one must examine the entropy of the input order distribution.

## 10. Information-theoretic interpretation

There is an intuitive explanation for the same proof.

Initially, the algorithm must distinguish \(n!\) possibilities. If permutations are equally likely, the amount of information to determine is:

\[
H=\log_2(n!)\text{ bits}.
\]

One comparison between two distinct keys has at most two outcomes. Thus, it provides at most one bit of information.

To fully determine the order, the algorithm needs to gather at least \(\log_2(n!)\) bits of information. Hence, it needs at least \(\log_2(n!)\) comparisons in the information bound.

This interpretation is useful when analyzing other problems: determine the number of possible states or answers, then compute the minimum amount of information needed to distinguish them.

However, remember that one comparison might not provide a full bit in a specific state. "At most one bit" is only an upper bound on how much information each comparison can reveal.

## 11. Decision trees need not be balanced

An algorithm can perform few comparisons on many inputs and more on some other inputs.

For example, if a tree has 8 leaves, a balanced tree can have all leaves at depth 3. A skewed tree can have leaves at depth 1, 2, 3, or larger.

For the worst-case bound, we care about the maximum depth:

\[
h=\max_i d_i.
\]

For the uniform average-case bound, we care about:

\[
\frac1{n!}\sum_{\pi} d_{\pi}.
\]

A skewed tree can be optimal for some frequently occurring inputs, yet cannot reduce the average bound below \(\log_2(n!)\) if all permutations are equally likely.

This explains why an adaptive algorithm can be faster on nearly sorted data, yet still cannot avoid the \(\Omega(n\log n)\) lower bound in the worst case over all permutations.

## 12. Why does randomization not eliminate the lower bound?

A randomized sorting algorithm can use random bits to choose pivots, shuffle data, or decide comparison order.

Randomization can change the algorithm's execution path, yet random bits themselves reveal nothing about the true order of the keys. Information about order must still come from comparisons.

For Las Vegas algorithms, the result is always correct and only running time is random. If the sequence of random choices is fixed, we obtain a deterministic comparison algorithm. Its decision tree must still distinguish all input permutations.

With the uniform distribution over permutations, averaging over inputs and internal randomness still yields the bound:

\[
E[C]\geq\log_2(n!).
\]

Therefore, there exists at least one input whose expected number of comparisons is no smaller than this bound.

Randomization can improve expected time over a poor deterministic algorithm, or simplify design, yet cannot turn exact comparison sorting into a linear-time algorithm for all permutations.

If the algorithm is allowed to answer wrongly with positive probability (Monte Carlo), the exact leaf-counting proof needs adjustment for the error level. One should not apply the always-correct algorithm argument unchanged without considering error probability.

## 13. Comparison with sorting algorithms

The lower bound shows the limit of the entire model. We can compare familiar algorithms against that limit:

| Algorithm | Comparison count guarantee | Compared to lower bound |
|---|---:|---|
| Insertion sort | \(\Theta(n^2)\) | Larger than lower bound |
| Selection sort | \(\Theta(n^2)\) | Larger than lower bound |
| Mergesort | \(\Theta(n\log n)\) | Achieves asymptotic optimality |
| Heapsort | \(O(n\log n)\) | Achieves asymptotic optimality |
| Quicksort with repeated bad pivots | \(\Theta(n^2)\) | Worst-case does not match tight bound |
| Randomized Quicksort | \(O(n\log n)\) expected; \(O(n^2)\) worst-case | Asymptotically optimal in expectation |

The lower bound does not require every algorithm to have the same comparison count. It only tells us no comparison algorithm can have \(o(n\log n)\) worst-case across all distinct permutations.

Mergesort and heapsort achieve the \(O(n\log n)\) upper bound, so combining with the lower bound we have the optimal order \(\Theta(n\log n)\).

## 14. The lower bound is not the exact comparison count for every \(n\)

The formula:

\[
\left\lceil\log_2(n!)\right\rceil
\]

is an information lower bound. It is not necessarily the minimum achievable number of comparisons for every value of \(n\).

An actual sorting decision tree must respect the structure of comparisons between keys. Not every binary tree with \(n!\) leaves corresponds to a valid sorting algorithm.

Therefore:

- The lower bound tells us the comparison count cannot be lower.
- Algorithm design tells us how close to the lower bound one can get.
- Analysis of a specific algorithm tells us the actual cost of the implementation.

One should not conclude that an algorithm achieves exactly \(\lceil\log_2(n!)\rceil\) comparisons merely from the leaf-count proof.

## 15. Scope of the comparison model

The \(\Omega(n\log n)\) bound rests on the assumption that the algorithm gathers key information only through pairwise comparisons.

If keys have special structure, we can use other operations to exploit that structure.

For example:

### Counting sort

If keys are integers in a small range \(0,\ldots,K\), counting sort counts occurrences of each value. Time is typically:

\[
O(n+K).
\]

When \(K=O(n)\), time can be \(O(n)\).

### Radix sort

If keys have a representation of \(d\) digits or characters in a fixed base, radix sort processes each position using a stable algorithm. Time can be:

\[
O(d(n+K))
\]

where \(K\) is the digit domain size.

These algorithms do not contradict the comparison bound, because they use information about value domain and key representation beyond pairwise comparison outcomes.

If keys are fixed-width integers, direct access to digits or counting tables can reveal information that the comparison model does not permit.

## 16. Duplicate keys and number of orders to distinguish

This lesson considers distinct keys. If there are duplicate keys, the number of distinct value orders can be smaller than \(n!\).

For example, if there are \(n\) elements yet all keys are equal, there is only one value order. If there are duplicate key groups of sizes \(m_1,m_2,\ldots,m_r\), the number of value-distinct permutations is:

\[
\frac{n!}{m_1!m_2!\cdots m_r!}.
\]

However, if elements carry distinct identities and the algorithm must preserve the relative order of equal elements (stable sort), the output requirement also depends on stability.

For the \(\Omega(n\log n)\) lower bound of the general comparison model, it suffices to consider the special case where all keys are distinct. Every general algorithm correct even on duplicate data must also handle this distinct case.

## 17. Comparison count and running time

The lower bound is stated first in terms of comparison count.

If each comparison costs \(O(1)\), comparison count is a component of running time. Then:

\[
T(n)=\Omega(n\log n)
\]

in the worst-case comparison model.

If comparisons do not have constant cost, such as comparing two long strings or two large integers of variable representation length, actual time also depends on the cost of each comparison.

We can model:

\[
T(n)=C(n)\cdot c_{\text{compare}}+T_{\text{other}}(n),
\]

where \(C(n)\) is the number of comparisons, \(c_{\text{compare}}\) is the average cost or cost bound of one comparison, and \(T_{\text{other}}\) is the cost of data movement, allocation, and management.

The comparison-count lower bound remains true, yet deriving a specific time bound requires stating the cost model.

## 18. Lower bounds for adaptive algorithms

Some algorithms can run faster on structured inputs, for instance nearly sorted arrays.

The worst-case \(\Omega(n\log n)\) bound does not mean every input needs \(n\log n\) comparisons. It states that across the entire set of permutations, there still exists an input needing many comparisons.

If the input is restricted to a subset having \(M\) possible orders, the decision tree argument gives the bound:

\[
C_{\text{worst}}\geq\lceil\log_2 M\rceil.
\]

If inputs are known beforehand to have few inversions or belong to a narrow structural class, the number of possible orders can be smaller than \(n!\). An adaptive algorithm can exploit that information.

This is an important generalization: lower bounds come from the number of input states the algorithm actually needs to distinguish, not necessarily always \(n!\).

## 19. Generalization via number of possibilities and entropy

Suppose a problem has \(M\) input cases to distinguish, and each query has at most \(b\) outcomes.

A decision tree of height \(h\) has at most:

\[
b^h
\]

leaves. Hence:

\[
b^h\geq M
\]

and:

\[
\boxed{
h\geq\lceil\log_b M\rceil.
}
\]

For comparison sorting of distinct keys:

- Number of cases to distinguish: \(M=n!\).
- Number of outcomes per comparison: \(b=2\).

Hence:

\[
h\ge\lceil\log_2(n!)\rceil.
\]

If cases have non-uniform probabilities, the average bound is usually expressed via entropy:

\[
H=-\sum_{i=1}^{M}p_i\log_2p_i.
\]

One binary comparison provides at most one bit of information, so the average number of comparisons must be at least the entropy of the input order distribution in the corresponding decision model.

Under the uniform distribution over \(n!\) permutations:

\[
H=\log_2(n!).
\]

## 20. Procedure for proving a lower bound via decision trees

When needing to prove a lower bound for a comparison-based algorithm, follow these steps:

1. Identify the exact computation model and permitted comparison types.
2. List the input cases that must be distinguished.
3. Prove two different cases cannot reach the same leaf if the algorithm must always be correct.
4. Deduce the minimum number of leaves of the decision tree.
5. Determine the maximum branching factor of each node.
6. Use the leaf limit by height to derive the worst-case comparison count.
7. If an asymptotic bound is needed, use Stirling's formula or a simple bound for \(n!\).
8. If an average bound is needed, examine leaf depths and the input probability distribution.
9. Check whether the algorithm uses information outside comparisons.
10. Compare the lower bound with an algorithm having a good upper bound to determine optimality.

The most important part is step 3: one must prove that the input cases genuinely need to be distinguished. If one leaf can answer correctly for multiple cases, the required number of leaves may be lower than the initial number of cases.

## 21. Common mistakes

- **Counting \(n\) elements instead of \(n!\) orders.** Input permutations must be distinguished, not merely element counts.
- **Forgetting the distinct-keys assumption.** With duplicate keys, the number of value orders to distinguish can change.
- **Assuming every comparison has three outcomes.** With two distinct keys, the equality outcome cannot occur.
- **Using \(2^h\) as the exact leaf count.** This is the maximum number of leaves of a binary tree of height \(h\).
- **Confusing height with average depth.** Worst-case uses maximum depth; average-case uses expected depth.
- **Concluding an exact bound from the information bound.** \(\lceil\log_2(n!)\rceil\) is a lower bound, not automatic proof that an algorithm achieves that exact number.
- **Skipping Stirling's formula.** One must convert \(\log_2(n!)\) into \(\Theta(n\log n)\) for an asymptotic conclusion.
- **Assuming randomization breaks the lower bound.** Random bits do not reveal key order.
- **Applying the bound to counting sort or radix sort.** These algorithms exploit value domains and do not belong to the pure comparison model.
- **Confusing comparison-count bounds with actual running-time bounds.** Cost per comparison and other operations must be considered.
- **Using infeasible cases.** Count only inputs that can actually occur under the problem model.

## 22. Self-check

### Question 1

Why are there \(n!\) input orders when sorting \(n\) distinct keys?

**Answer:** Because the first element has \(n\) choices, the second element has \(n-1\) choices, and so on. By the product rule, the number of permutations is \(n!\).

### Question 2

Why does the decision tree of a comparison sorting algorithm need at least \(n!\) leaves?

**Answer:** Each leaf produces a fixed output order. Two different input permutations require two different output orders; if they reach the same leaf, the algorithm cannot distinguish them and will err on at least one input.

### Question 3

If a binary decision tree has height \(h\), what is the maximum number of leaves?

**Answer:**

\[
2^h.
\]

### Question 4

What is the worst-case lower bound for the number of comparisons?

**Answer:**

\[
\left\lceil\log_2(n!)\right\rceil.
\]

### Question 5

Why is this bound equivalent to \(\Omega(n\log n)\)?

**Answer:** By Stirling's formula, \(\log_2(n!)=n\log_2n-(\log_2e)n+O(\log n)\), in which the dominant term is \(n\log n\).

### Question 6

Does counting sort contradict the \(\Omega(n\log n)\) bound?

**Answer:** No. The bound applies only to algorithms gathering key information via pairwise comparisons. Counting sort uses a bounded integer value domain and direct counting operations.

## Conclusion

With \(n\) distinct keys, there are \(n!\) input orders that must be identified. A comparison-based sorting algorithm can be represented by a binary decision tree, in which each leaf determines an output order. Because each permutation needs a separate leaf and a tree of height \(h\) has at most \(2^h\) leaves, we derive the worst-case lower bound \(\lceil\log_2(n!)\rceil\). Stirling's formula converts this bound into \(\Omega(n\log n)\). The lower bound also applies to the average number of comparisons under the uniform distribution of permutations, and randomization does not remove the information limit of the exact model. Algorithms such as mergesort and heapsort achieve \(O(n\log n)\), so comparison sorting has optimal worst-case time order \(\Theta(n\log n)\). Counting sort and radix sort do not contradict the result because they exploit key-domain structure beyond comparisons.
