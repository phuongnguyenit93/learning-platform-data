# Decision trees and the number of outcomes to distinguish

## Decision trees and the number of outcomes to distinguish

An algorithm must gather enough information to choose the right result. If there are many different inputs requiring different outputs, the algorithm needs to perform tests to distinguish them. A **decision tree** models this process: each internal node represents a test, each branch represents a possible outcome, and each leaf represents the conclusion the algorithm returns.

From the required number of leaves, we derive a lower bound on the number of tests in the worst case. If each test has at most b outcomes and the algorithm must distinguish k cases, then the maximum depth h of the tree must satisfy:

\[
b^h\ge k
\quad\Longrightarrow\quad
\boxed{h\ge\lceil\log_b k\rceil}
\]

This is the information-counting principle: one test only provides a finite amount of information. A decision tree cannot have enough leaves to distinguish all cases if its depth is too small.

This lesson belongs to the **Lower Bounds** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also studies lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Decision trees help prove that some time limits come not merely from implementation choices, but from the minimum amount of information the problem forces the algorithm to gather.

After this lesson, the learner can:

- Model deterministic algorithms using decision trees.
- Distinguish test nodes, outcome branches, leaves, and tree depth.
- Determine the number of input cases that actually need to be distinguished.
- Prove the \(\lceil\log_b k\rceil\) lower bound from the number of leaves.
- Apply decision trees to comparison-based searching and sorting.
- Derive the \(\Omega(n\log n)\) lower bound for comparison sorting.
- Distinguish worst-case bounds from average-case bounds.
- Use entropy and Kraft's inequality to bound the expected number of tests.
- Recognize when leaf-counting arguments are weak and require additional test structure.
- Understand the limits of lower bounds in the comparison model and when algorithms use other operations.
- Clearly present the input set, test model, and proved conclusion.

## 1. Why are lower bounds needed?

Complexity analysis usually seeks an upper bound: at most how many operations or how much memory an algorithm needs. A lower bound answers a different question: every algorithm belonging to a given computation model must spend at least how much resource on that problem?

A lower bound is meaningful when it applies to all algorithms in the model, not just to one specific implementation.

For example:

- If an algorithm must distinguish k outcomes and each test has at most two outcomes, at least \(\lceil\log_2 k\rceil\) tests are needed in the worst case.
- If n distinct keys must be sorted by pairwise key comparisons, \(\Omega(n\log n)\) comparisons are needed in the worst case.
- If a key must be searched in a sorted array and is known not to duplicate any element, at least \(\lceil\log_2(n+1)\rceil\) comparisons are needed in the worst case.

Lower bounds help assess whether an algorithm is already near optimal or still has room for improvement.

### 1.1. Lower bounds depend on the model

There is no lower bound independent of the computation model. The \(\Omega(n\log n)\) bound for sorting applies to the comparison-based sorting model. If keys are integers in a small range and the algorithm is allowed to use array access by key value, counting sort can run in O(n+U), where U is the value range size.

Therefore, when stating a lower bound, one must specify:

- The set of inputs considered.
- Which result must be returned.
- Which operations or tests the algorithm is permitted to use.
- Which cost metric is being measured.
- Whether the bound applies to the worst case, average case, or a specific distribution.

### 1.2. A lower bound is not exact running time

If \(T(n)=\Omega(n\log n)\) is proved, that states every algorithm in the model requires at least an amount of work growing as n log n, up to a constant factor and from a sufficiently large input size onward.

It does not assert that an algorithm needs exactly n log n operations. An algorithm might need \(2n\log n\), \(10n\log n\), or a larger expression and still be consistent with the lower bound.

## 2. The decision tree model

A decision tree is a directed tree used to describe the sequence of tests an algorithm performs.

- **Internal node:** a test or question about the input.
- **Branch:** a possible outcome of the test.
- **Leaf:** the conclusion or output the algorithm returns.
- **Depth of a leaf:** the number of tests on the path from the root to that leaf.
- **Height of the tree:** the maximum depth of all leaves, corresponding to the maximum number of tests in the worst case.

For a deterministic algorithm, the path is determined by the input. Two inputs producing the same sequence of test outcomes reach the same leaf.

### 2.1. Simple binary tree example

Suppose an algorithm needs to determine whether a bit x is 0 or 1. It asks:

    x == 0?

If the result is true, the algorithm returns 0; if false, the algorithm returns 1.

Decision tree:

    ask: x == 0?
       /       \
     true      false
      |          |
    return 0  return 1

There are two leaves, each corresponding to one outcome that must be distinguished. One binary test suffices to distinguish the two cases.

### 2.2. Tests with multiple outcomes

A general comparison between two values can return:

- Less than.
- Equal to.
- Greater than.

This is a test with at most three branches. If the problem only considers distinct keys, the equality outcome cannot occur, so comparing two keys has two possible outcomes.

One should not automatically pick b = 2 or b = 3 without examining the specific test and input set.

### 2.3. Algorithms can stop early

Not all paths have the same length. Some inputs can be determined after few tests, while other inputs need more.

A decision tree represents this by having leaves at different depths. Tree height measures the maximum number of tests; expected leaf depth measures average cost under an input distribution.

## 3. Which inputs must lead to different leaves?

To count the required number of leaves, one must first identify which inputs demand different conclusions.

Let X be the set of valid inputs. Two inputs x and y need to be distinguished if the correct answer of the problem on x differs from the correct answer on y.

If two inputs always have the same answer and the algorithm does not need to provide extra information to separate them, they can be viewed as belonging to the same equivalence class with respect to the problem.

The decision tree must have enough leaves to distinguish the input classes that have different outcomes.

### 3.1. A leaf must determine one correct answer

Suppose two inputs x and y reach the same leaf. Because the algorithm is deterministic and a leaf contains a fixed conclusion, the algorithm will return the same answer for both inputs.

If the correct answers on x and y differ, at least one of the two runs will be wrong. Therefore, two such inputs cannot reach the same leaf in the tree of a correct algorithm.

### 3.2. Number of classes to distinguish

Let k be the number of input classes such that each class requires a different result. Then the tree must have at least k leaves.

For example:

- Classifying one bit has two outcomes to distinguish, so k = 2.
- Finding the position of an element among n positions, if the element is guaranteed to exist and every position can be the answer, gives k = n.
- Finding the insertion position of a key not appearing in a sorted array of n elements has n+1 insertion intervals, so k = n+1.
- Sorting n records with distinct keys requires distinguishing n! input orders.

One must not mechanically take the number of input encodings as k. One must count the possibilities that genuinely demand different outputs.

## 4. Leaf counting and worst-case depth bound

Suppose each internal node has at most b branches, with b ≥ 2. A tree of height h has at most:

\[
1+b+b^2+\cdots+b^h
\]

nodes if counting all levels. However, the number of leaves at depth at most h can be bounded more simply by \(b^h\): if every shorter path is extended with dummy branches to depth h, the maximum number of leaf positions is \(b^h\).

If the tree needs at least k leaves:

\[
k\le b^h
\]

Taking base-b logarithm:

\[
\log_b k\le h
\]

Since h is an integer:

\[
\boxed{h\ge\lceil\log_b k\rceil}
\]

This is the lower bound from the number of possibilities to distinguish.

### 4.1. Example

An algorithm needs to identify one of 1,000 outcomes and each test has at most two outcomes. Then:

\[
h\ge\lceil\log_2 1000\rceil=10
\]

At least one input requires 10 tests or more.

If each test has at most b = 4 outcomes:

\[
h\ge\lceil\log_4 1000\rceil=5
\]

This bound relies only on the maximum branching factor. It does not account for the fact that some tests may not split the cases evenly.

### 4.2. Unbalanced trees

A tree can have many leaves at small depth and some very deep leaves. That does not violate the bound: the height must still be large enough to accommodate all required leaves.

For example, a binary tree with one branch ending right at the root can allocate the remaining branch to many other outcomes. If many cases must be distinguished in the remaining branch, the longest path must grow accordingly.

### 4.3. When is the bound achieved?

If k is a power of b and cases can be split evenly at every node, a full tree can achieve height \(\log_b k\).

When k is not a power of b, a nearly balanced tree can achieve height \(\lceil\log_b k\rceil\) if the tests allow partitioning the classes appropriately.

The leaf-counting bound is a necessary bound. It does not guarantee that a specific problem has an algorithm achieving that bound, because the allowed questions may be restricted.

## 5. Binary decision trees and amount of information

A binary test has at most two outcomes. It can provide at most one bit of information in the ideal case, when the two branches are balanced.

To distinguish k equiprobable cases, at least:

\[
\log_2 k
\]

bits of information are needed. Since each binary test provides at most one bit, at least \(\log_2 k\) tests are needed in the worst case.

This is the information-theoretic interpretation of the leaf-counting bound.

### 5.1. Example of guessing a value

Suppose a secret value can be one of 16 equiprobable possibilities. A yes/no question can split the candidate set into two groups.

If each question splits evenly, after one question at most 8 possibilities remain; after two questions at most 4; after four questions one possibility remains.

Hence at least:

\[
\log_2 16=4
\]

binary questions are required in the worst case.

If a question always creates one branch with 15 possibilities and one branch with 1 possibility, we may need more questions. The maximum branching factor alone does not guarantee that actual questions can split evenly.

### 5.2. Multi-way tests

If a test has at most b outcomes, the maximum information in the balanced case is \(\log_2 b\) bits. Thus the bound on the number of tests can be written as:

\[
h\ge\frac{\log_2 k}{\log_2 b}=\log_b k
\]

This perspective is useful when comparing test models with different numbers of outcomes.

## 6. Application: searching in a sorted array

Given an array:

\[
A[0],A[1],\ldots,A[n-1]
\]

sorted in strictly increasing order. Consider querying a key x guaranteed not to equal any element in the array.

Key x can lie in one of n+1 intervals:

\[
(-\infty,A[0]),\ (A[0],A[1]),\ldots,
(A[n-2],A[n-1]),\ (A[n-1],+\infty)
\]

Each interval corresponds to a different insertion position. The algorithm needs to determine the exact interval containing x.

### 6.1. Lower bound

A comparison between x and an element A[i] has two possible outcomes because x does not equal A[i]:

- x is less than A[i].
- x is greater than A[i].

The decision tree has at most two branches at each node and needs at least n+1 leaves. Therefore:

\[
h\ge\lceil\log_2(n+1)\rceil
\]

Thus every deterministic comparison algorithm finding the insertion position requires at least \(\lceil\log_2(n+1)\rceil\) comparisons in the worst case.

### 6.2. Binary search achieves optimal order

Binary search repeatedly picks the middle element of the candidate range. Each comparison eliminates roughly half of the remaining positions.

The worst-case number of comparisons is O(log n), and the lower bound is \(\Omega(\log n)\). Therefore binary search is asymptotically optimal in the comparison model.

### 6.3. If the key can appear in the array

If x can equal an element, a three-way comparison can return less than, equal to, or greater than. The equality branch can terminate immediately.

The general leaf-counting bound with three branches gives a looser bound. To get a tight bound for each search variant, one must accurately model the outcomes to return and the structure of the less-than/greater-than branches. The lesson uses the absent-key case to provide a clear binary model.

## 7. Major application: comparison sorting lower bound

Consider the problem of sorting n records with distinct keys. The algorithm is only permitted to gather order information by comparing two keys.

Each comparison between two distinct keys has two outcomes:

- The first key is smaller than the second key.
- The first key is larger than the second key.

Therefore, the algorithm is modeled by a binary decision tree.

### 7.1. How many input orders are there?

For n distinct keys, there are:

\[
n!
\]

possible input permutations.

Each permutation produces a different relative order. To sort correctly, the algorithm must identify which permutation is present, because each permutation requires a different output ordering of indices.

Hence the decision tree must have at least n! leaves.

### 7.2. Comparison count bound

Let h be the maximum number of comparisons in the worst case. A binary tree of height h has at most \(2^h\) leaves. Because at least n! leaves are needed:

\[
2^h\ge n!
\]

Taking base-2 logarithm:

\[
\boxed{h\ge\lceil\log_2(n!)\rceil}
\]

This is the worst-case comparison lower bound for every comparison-based sorting algorithm.

### 7.3. Using Stirling's formula

Stirling's formula states:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n
\]

Taking base-2 logarithm:

\[
\log_2(n!)
=n\log_2 n-(\log_2 e)n
+\frac12\log_2(2\pi n)+o(1)
\]

The dominant term is \(n\log_2 n\). Therefore:

\[
\boxed{\log_2(n!)=\Theta(n\log n)}
\]

Hence:

\[
\boxed{\text{Worst-case number of comparisons}
=\Omega(n\log n)}
\]

### 7.4. Combining the lower bound and specific algorithms

Merge sort and heapsort use O(n log n) comparisons in the worst case. The lower bound states that every comparison algorithm requires \(\Omega(n\log n)\) comparisons.

Therefore, these algorithms achieve asymptotic optimality in the comparison model:

\[
\Theta(n\log n)
\]

This conclusion is stronger than merely observing one algorithm running fast; it proves no general comparison sorting algorithm can have o(n log n) worst-case comparisons.

### 7.5. Why do distinct keys matter?

If keys repeat, the number of input permutations might not produce as many distinct output orderings correspondingly. The proof uses the input subset having n distinct keys. If the problem allows all inputs, this subset still lies in the valid domain, so the worst-case bound still applies.

## 8. Lower bounds for the average case

Decision trees also help analyze the average number of tests, but the input distribution must be known.

Let the leaves be \(L_1,\ldots,L_k\). Set:

- \(p_i\): probability that an input reaches leaf \(L_i\).
- \(d_i\): depth of leaf \(L_i\).

The expected number of tests is:

\[
E[D]=\sum_{i=1}^{k}p_id_i
\]

A binary decision tree has root-to-leaf paths forming a prefix code: no path is a prefix of another path, because a leaf cannot be an ancestor of another leaf.

### 8.1. Kraft's inequality

For leaf depths \(d_i\) of a binary tree:

\[
\boxed{\sum_{i=1}^{k}2^{-d_i}\le1}
\]

This is Kraft's inequality for binary prefix codes.

It limits how many leaves can be placed at various depths. Putting all leaves at shallow depths consumes much "code space"; to have many leaves, some paths must be longer.

### 8.2. Entropy bound

The entropy of the leaf distribution is:

\[
H(P)=\sum_{i=1}^{k}p_i\log_2\frac1{p_i}
\]

For every binary decision tree:

\[
\boxed{E[D]\ge H(P)}
\]

This bound can be seen from Kraft's inequality. Set:

\[
K=\sum_i2^{-d_i}\le1,
\qquad
q_i=\frac{2^{-d_i}}{K}
\]

The q_i form a probability distribution. Using nonnegativity of the Kullback–Leibler divergence:

\[
\sum_i p_i\log_2\frac{p_i}{q_i}\ge0
\]

we have:

\[
\begin{aligned}
E[D]
&=\sum_i p_id_i\\
&=-\sum_i p_i\log_2(2^{-d_i})\\
&=-\log_2K+\sum_i p_i\log_2\frac1{q_i}\\
&\ge H(P)
\end{aligned}
\]

because \(-\log_2K\ge0\) and entropy is no greater than cross-entropy. Thus, the expected depth of the tree cannot be smaller than the entropy of the outcome distribution.

One can understand this as: to distinguish outcomes having probabilities p_i, the algorithm needs on average at least H(P) bits of information. Each binary test provides at most one bit.

### 8.3. Equiprobable case

If k outcomes have equal probability, \(p_i=1/k\), then:

\[
H(P)=\sum_{i=1}^{k}\frac1k\log_2 k
=\log_2 k
\]

Therefore:

\[
E[D]\ge\log_2 k
\]

For sorting n distinct keys with uniform input permutations:

\[
E[D]\ge\log_2(n!)=\Omega(n\log n)
\]

This is the lower bound on the average number of comparisons under the uniform permutation distribution.

### 8.4. Non-uniform distributions

If one outcome has very high probability and others are very small, the algorithm can place the leaf corresponding to the common outcome at shallow depth. The average cost can be lower than the log k bound based on the number of outcomes.

In that case, entropy H(P) reflects the average amount of information needed to distinguish. The number of outcomes k alone is not enough to determine the average bound.

### 8.5. Distinguishing distribution-average from worst-case

- The worst-case bound depends on leaf count and tree height.
- The average-case bound depends on the probability of reaching each leaf.
- An algorithm can be very fast on common inputs yet slow on rare inputs.
- A good average bound under one distribution is not automatically a good bound for all distributions.

## 9. b-ary trees and base-b entropy

If each node has at most b branches, the paths form a b-ary prefix code. Generalized Kraft's inequality:

\[
\sum_i b^{-d_i}\le1
\]

Define base-b entropy:

\[
H_b(P)=\sum_i p_i\log_b\frac1{p_i}
\]

Then the expected number of tests satisfies:

\[
E[D]\ge H_b(P)
\]

For k equiprobable outcomes:

\[
E[D]\ge\log_b k
\]

In the worst case, we also have:

\[
h\ge\lceil\log_b k\rceil
\]

### 9.1. Three-outcome test example

A general comparison has three outcomes. If an algorithm must distinguish 81 cases and each test has at most three branches:

\[
h\ge\log_3 81=4
\]

At least one input requires four comparisons or more.

### 9.2. Maximum branching factor is not always achievable branching factor

A test may syntactically have three outcomes, yet on a specific input set only one or two outcomes can occur. Then the effective branching factor is lower.

The bound should use the maximum number of possible outcomes over the input domain under consideration. If a branch cannot occur, it must not be counted as a real possibility.

## 10. Leaf counting and test structure

The \(\log_b k\) bound is a general information bound. It may not be strong enough if the permitted tests are too restricted.

A tree might mathematically have enough leaves, yet no valid sequence of questions exists to partition the inputs in the required manner.

### 10.1. Example: searching in an unsorted array

Suppose there are n unsorted elements and we must determine whether a key x appears. Each test may only ask "Does A[i] equal x?".

There are n+1 outcomes to distinguish: x is at one of n positions, or does not appear. Leaf counting gives an \(\Omega(\log n)\) bound, but this bound does not capture the actual difficulty.

In the case where x does not appear, an adversary can answer "not equal" for each checked position. If the algorithm stops before checking one element, the input having x at the unchecked element has not been ruled out. Thus, in the absent case, all n elements must be checked.

The worst-case bound is n comparisons, achieved by linear search.

### 10.2. Finding the maximum value problem

There are n distinct elements and the maximum element must be identified. The number of possible answers is n, so leaf counting gives the bound:

\[
\Omega(\log n)
\]

Yet a stronger bound is n-1 comparisons.

Each comparison between two elements can prove that at least one of the two is not the maximum. To identify one element as the maximum, all n-1 other elements must be eliminated from candidacy as maximum. One comparison eliminates at most one maximum candidate, so at least n-1 comparisons are required.

### 10.3. Lesson from the examples

The number of leaves indicates the minimum amount of information to gather, while the structure of the questions determines whether that bound is achievable.

When the leaf-counting bound is too weak, one can use:

- Adversary arguments.
- An invariant on the number of uneliminated candidates.
- Counting mandatory comparisons.
- Analyzing the structure of valid branches.
- Stronger entropy or combinatorial bounds.

## 11. Adversary arguments in decision trees

An adversary argument describes how to choose answers to tests so that the algorithm must keep working, while maintaining at least one valid input consistent with the received answers.

The adversary does not have to be a real program. It is a way to prove that the algorithm cannot stop early and still be correct.

### 11.1. Maintaining the candidate set

An adversary strategy typically consists of:

1. Start with the entire set of valid inputs.
2. When the algorithm asks a question, choose an answer outcome.
3. Discard inputs inconsistent with that answer.
4. Choose the answer so that sufficiently many possible inputs remain.
5. Continue until the algorithm is forced to distinguish the answer.

If after a small number of tests there still remain two inputs demanding different outcomes yet producing the same answer history, the algorithm cannot yet stop correctly.

### 11.2. Adversary for linear search

When searching for x in an unsorted array, the adversary answers "not equal" for each checked position. After n-1 such answers, there still remains the possibility that the last unchecked element equals x.

The algorithm cannot yet conclude x does not exist. It must check the last element or have other information ruling out that possibility.

### 11.3. The adversary and consistency

The adversary's answers must be consistent with at least one valid input. One cannot choose contradictory answers leaving no matching input and then use that state for a proof.

A good adversary proof explicitly states the remaining candidate set and proves it is nonempty after each answer.

## 12. Sorting lower bound: interpretation via information

Sorting n distinct keys must identify one of n! relative orders. The required amount of information is:

\[
\log_2(n!)
\]

By Stirling's formula, the information grows as n log n.

One binary comparison provides at most one bit. Therefore, at least n log n comparisons are needed asymptotically.

### 12.1. Example n = 4

There are:

\[
4!=24
\]

input orders to distinguish. A binary tree of height h needs:

\[
2^h\ge24
\]

Hence:

\[
h\ge\lceil\log_2 24\rceil=5
\]

Every comparison sorting algorithm with four distinct keys requires at least five comparisons in the worst case.

### 12.2. Why cannot one leaf represent multiple permutations?

If two different permutations reach the same leaf, the algorithm has the same comparison outcomes on both inputs. It must output the same output order.

But two different permutations have different orders of records. The same output cannot be correct for both. Therefore each permutation needs a separate leaf.

### 12.3. The lower bound does not forbid all faster sorting algorithms

The \(\Omega(n\log n)\) bound applies to algorithms using only comparisons to gather order information. Counting sort, radix sort, or bucket sort use extra assumptions about key domain, numeric representation, or data distribution. They lie outside the basic comparison model or require accounting for other parameters.

## 13. Average-case bound via entropy: sorting example

Suppose all permutations of n distinct keys are equally likely. Each permutation needs a separate leaf in the binary decision tree.

Probability of each leaf:

\[
p_i=\frac1{n!}
\]

Entropy:

\[
\begin{aligned}
H(P)
&=\sum_{i=1}^{n!}\frac1{n!}
\log_2(n!)\\
&=\log_2(n!)
\end{aligned}
\]

Since expected comparison count is at least entropy:

\[
E[D]\ge\log_2(n!)=\Omega(n\log n)
\]

Thus even the average number of comparisons under the uniform permutation distribution has a lower bound of order n log n.

### 13.1. Other input distributions

If some orderings appear more frequently, an algorithm can design shorter paths for those cases. The average bound then depends on the entropy of the distribution, not just the number of permutations.

### 13.2. Best case

An algorithm can stop quickly on some special inputs. For example, a sorting algorithm can detect an already-ordered array after a few auxiliary operations. This does not contradict the worst-case bound or the average-case bound under the uniform distribution.

One must distinguish:

- Best case: smallest cost on an input.
- Worst case: largest cost across inputs of the same size.
- Average case: expectation under a specific input distribution.

## 14. Decision trees for deterministic and randomized algorithms

Basic decision trees describe deterministic algorithms: with the same input, the sequence of test outcomes and path are always the same.

Randomized algorithms also have internal choices. One can fix all random choices to obtain a corresponding deterministic algorithm, but the lower bound must be stated according to the proper model and quantification.

### 14.1. Bound for every deterministic tree

If for every fixing of randomness, the algorithm must be correct on all inputs and the corresponding decision tree has at least k leaves, leaf counting applies to that tree.

However, for Monte Carlo algorithms allowed to err with small probability, a fixed tree may not be correct on all inputs. One cannot directly use the exact-tree proof while ignoring error probability.

### 14.2. Bound for randomized algorithms

To prove lower bounds for randomized algorithms, one usually needs an input-distribution or adversary argument. A common tool is Yao's principle: choose an appropriate input distribution, then prove every deterministic algorithm has large expected cost under that distribution. The result can yield a bound for randomized algorithms in the corresponding model.

It is not necessary to apply Yao's principle to every problem; the key point is distinguishing bounds for deterministic algorithms from bounds for randomized strategies.

### 14.3. Upper and lower bounds must use the same model

If a lower bound is proved for the comparison model while an upper bound uses counting sort with a bounded key range, the two results do not contradict: they talk about two different models.

## 15. From number of tests to running time

Decision trees directly count the number of tests. To derive a time bound, one must relate test cost to the machine model.

If each test has O(1) cost and every algorithm must perform at least h tests in the worst case, then time also has lower bound \(\Omega(h)\).

If a test has cost depending on n, that cost must be counted separately. Decision trees do not automatically count:

- Memory access cost.
- Data movement cost.
- I/O cost.
- Computation cost inside a test.
- Data structure initialization cost.

### 15.1. Comparison sorting

In the standard RAM model, a key comparison costs O(1). The \(\Omega(n\log n)\) comparison bound therefore gives an \(\Omega(n\log n)\) time bound in that model.

If keys are long strings or multi-word integers, a comparison may no longer be O(1). Then the comparison count still has a lower bound, but bit time or execution time requires further analysis.

### 15.2. Memory

The number of leaves does not directly give a memory lower bound of the algorithm. Decision trees describe gathered information and number of tests. To prove a memory bound, one needs a separate argument about the amount of state that must be stored or information that must be kept.

### 15.3. Parallel algorithms

A sequential decision tree measures the number of tests on a single path. For parallel algorithms, many tests can happen simultaneously. One must distinguish:

- Work: total number of operations.
- Depth/span: critical path length or number of sequential dependency rounds.
- Processor count: number of processors.

A bound on test count can bound work, but does not automatically give the same bound for span if many tests can be parallelized.

## 16. Template for proving a lower bound via decision trees

A clear proof can follow this sequence:

1. Specify the algorithm model and permitted test types.
2. Specify the set of valid inputs.
3. Identify which inputs require different results.
4. Prove each outcome class requires a separate leaf.
5. Count the minimum number of leaves k.
6. Determine the maximum branching factor b of each node.
7. Let h be the maximum number of tests on a path.
8. Use \(k\le b^h\).
9. Deduce \(h\ge\lceil\log_b k\rceil\).
10. If a time bound is needed, relate test cost to the machine model.
11. Clearly state the scope: worst-case, average-case, deterministic, or randomized.

### 16.1. Proof template for sorting

- Choose the input set consisting of n distinct keys.
- There are n! distinct permutations.
- Each comparison has at most two outcomes.
- One leaf cannot represent two distinct permutations because the output orders must differ.
- The tree needs at least n! leaves.
- If height is h, the number of leaves does not exceed \(2^h\).
- Therefore \(2^h\ge n!\).
- Deduce \(h\ge\log_2(n!)=\Omega(n\log n)\).

## 17. Common mistakes

1. **Counting all inputs instead of distinguishable outcomes.** Only input classes demanding different answers must have separate leaves.
2. **Forgetting to state the test model.** Branching factor depends on the question and input domain.
3. **Using b = 3 for all comparisons.** For distinct keys, comparing two keys has only two possible outcomes.
4. **Using b = 2 when a test genuinely has three possible outcomes.** The branching factor must be modeled accurately.
5. **Confusing leaf count with height.** One needs the relation \(k\le b^h\), not h = k.
6. **Assuming the tree must be balanced.** The worst-case bound still holds for unbalanced trees.
7. **Using the leaf-counting bound as a tight bound for every problem.** Test structure can make the actual bound stronger.
8. **Confusing worst-case bounds with average-case bounds.** Average case requires a probability distribution over leaves.
9. **Using entropy without stating a distribution.** Entropy depends on input probabilities.
10. **Confusing independence with equiprobability.** A set of equiprobable outcomes is not automatically independent events.
11. **Applying the comparison sorting bound to counting sort.** The two algorithms belong to different models.
12. **Forgetting the distinct-keys condition.** The number of input permutations and distinguishable orders change when duplicate keys exist.
13. **Using a comparison-count bound to conclude a memory bound.** A separate argument is needed for memory.
14. **Applying a sequential tree to parallel time without distinguishing work and span.** Many tests can run concurrently.
15. **Applying a deterministic bound directly to Monte Carlo algorithms.** One must handle error probability or use an argument like Yao's principle.
16. **Failing to prove one leaf cannot represent multiple answers.** This is the crucial step of leaf counting.

## 18. Self-check exercises

### Exercise 1: Binary bound

An algorithm must distinguish 64 outcomes and each test has at most two branches. What is the worst-case lower bound on the number of tests?

**Answer:**

\[
h\ge\lceil\log_2 64\rceil=6
\]

### Exercise 2: Three-branch bound

A decision tree has at most three branches per node and must distinguish 100 possibilities. What is the height lower bound?

**Answer:**

\[
h\ge\lceil\log_3 100\rceil=5
\]

because \(3^4=81<100\) and \(3^5=243\).

### Exercise 3: Leaf count of sorting

There are 5 distinct keys. At least how many leaves does the sorting decision tree need?

**Answer:**

\[
5!=120
\]

Each permutation requires a different output order.

### Exercise 4: Sorting comparison bound

With 5 distinct keys, what is the worst-case comparison lower bound from leaf counting?

**Answer:**

\[
h\ge\lceil\log_2 120\rceil=7
\]

### Exercise 5: Input size growth

Why is \(\log_2(n!)=\Theta(n\log n)\)?

**Answer:**

By Stirling's formula:

\[
\log_2(n!)=
n\log_2n-(\log_2e)n+O(\log n)
\]

The dominant term is \(n\log n\).

### Exercise 6: Insertion positions

A sorted array has n distinct elements. A query key is guaranteed not to appear. How many possible insertion positions are there?

**Answer:**

There are n+1 insertion intervals, from before the first element to after the last element.

### Exercise 7: Binary search bound

Using a binary tree, what is the worst-case comparison lower bound to find the insertion position in a sorted array?

**Answer:**

\[
h\ge\lceil\log_2(n+1)\rceil
\]

### Exercise 8: Weak leaf bound

The problem of finding the maximum element among n elements has n candidates that can be the maximum. What bound does leaf counting give?

**Answer:**

\[
h\ge\lceil\log_2 n\rceil
\]

This is a valid bound, yet weaker than the n-1 bound from the candidate-elimination argument.

### Exercise 9: Finding the maximum

Why are at least n-1 comparisons needed to find the maximum element among n distinct elements?

**Answer:**

Each comparison eliminates at most one element from candidacy as the maximum. n-1 non-maximum elements must be eliminated, so at least n-1 comparisons are required.

### Exercise 10: Uniform entropy

There are 8 equiprobable outcomes in a binary tree. What is the lower bound on the expected number of tests?

**Answer:**

\[
H=\log_2 8=3
\]

Therefore the expected number of tests is at least 3.

### Exercise 11: Non-uniform entropy

One outcome has probability 1/2 and the remaining two outcomes have probability 1/4 each. Compute the entropy.

**Answer:**

\[
H=\frac12\log_2 2+
2\cdot\frac14\log_2 4
=\frac12+\frac12+\frac12=1.5
\]

The expected number of tests of a binary tree is at least 1.5.

### Exercise 12: Does leaf counting require independence?

When using leaf count to bound decision tree height, is it necessary for input outcomes to be independent?

**Answer:**

No. This is a combinatorial argument about the number of input classes to distinguish and the branching factor of tests, not a probabilistic independence assumption.

### Exercise 13: Counting sort

Does the \(\Omega(n\log n)\) bound of comparison sorting apply directly to counting sort?

**Answer:**

No. Counting sort uses assumptions about key domain and access by key value, lying outside the model that only compares two keys.

### Exercise 14: Work and span

A parallel algorithm performs 1,000 independent tests simultaneously. Which quantity does a sequential decision tree directly indicate?

**Answer:**

It describes the number of tests on a single path and the overall dependency structure of the decision process. Separate analysis is needed to derive span if tests can be executed in parallel.

## 19. Conclusion on decision trees and the number of outcomes to distinguish

Decision trees model deterministic algorithms using test nodes, outcome branches, and conclusion leaves. If each test has at most b outcomes and the problem must distinguish k input classes, the tree must have at least k leaves. With height h, the number of leaves does not exceed \(b^h\), so:

\[
h\ge\lceil\log_b k\rceil
\]

This argument yields a worst-case lower bound. With a known input distribution, Kraft's inequality and entropy give an average-case bound:

\[
E[D]\ge H(P)
\]

A prominent application is comparison sorting. n distinct keys have n! input orders to distinguish, each comparison has two outcomes, so the worst-case number of comparisons is at least \(\log_2(n!)=\Omega(n\log n)\). Binary search also achieves the \(\Theta(\log n)\) bound for finding the insertion position in a sorted array.

Leaf-counting bounds can be weak if test structure is not exploited. Linear search on an unsorted array and finding the maximum are examples requiring additional adversary arguments or counting eliminated candidates. Therefore, a good lower bound proof must clearly state the model, identify the outcomes that genuinely need to be distinguished, prove the minimum number of leaves, and explain the limits of permitted tests.

Decision trees are foundational for understanding why certain problems have insurmountable information limits within a computation model. When combined with the upper bound of a specific algorithm, they help determine whether a solution is already asymptotically optimal.
