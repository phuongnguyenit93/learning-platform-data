# Lower bound for one algorithm versus lower bound for all algorithms

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and space of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Lower Bounds** chapter. When analyzing an algorithm, we often prove that a specific implementation requires at least a certain amount of operations. However, that conclusion differs from proving that **all algorithms** solving the same problem cannot be faster than a certain threshold.

A lower bound for one algorithm describes the limit of that algorithm itself. A lower bound for a problem describes the limit of all correct algorithms within a specified computation model. Distinguishing these two types of bounds helps us avoid mistakenly concluding that a slow algorithm means the problem is inherently hard.

For example, one version of Bubble Sort has worst-case time Θ(n²), but comparison-based sorting only requires Θ(n log n) time and there are algorithms that achieve that bound, such as Merge Sort. Bubble Sort's Ω(n²) lower bound is not a lower bound for all sorting algorithms.

Conversely, proving that every comparison-based sorting algorithm requires Ω(n log n) comparisons is a result about the problem itself in the comparison-based model. This result applies to every algorithm in the model, regardless of how the algorithm is implemented.

## 1. What does a lower bound measure?

A lower bound is a statement that cost cannot be smaller than a certain growth rate, under the stated conditions and model.

In asymptotic analysis, the notation:

\[
T(n)=\Omega(f(n))
\]

means that there exist constants c > 0 and n₀ such that:

\[
T(n)\geq c f(n),\qquad \forall n\geq n_0
\]

A lower bound can apply to many quantities:

- Running time or number of operations.
- Number of comparisons or number of queries.
- Required memory.
- Number of data reads/writes.
- Number of communication rounds or messages in distributed algorithms.
- Computational depth or number of sequential steps.

A lower bound is only meaningful when it clearly specifies the measured quantity, input class, computation model, and correctness criterion of the problem.

### 1.1. A lower bound is not an algorithm

A lower bound does not provide a way to solve the problem. It proves that any solution within the considered scope must pay at least a certain cost.

For example, proving that Ω(n) data reads are needed does not say which algorithm should be used. It only tells us that no correct algorithm in that model can read less than linear order on all inputs.

### 1.2. A lower bound may not be tight

If we prove:

\[
T(n)=\Omega(n)
\]

yet the algorithm actually runs in Θ(n²), the statement is still true. The lower bound Ω(n) is simply a weaker limit than the actual capability.

A lower bound is called tight for a function f when we have both a lower bound Ω(f(n)) and an upper bound O(f(n)), hence:

\[
T(n)=\Theta(f(n))
\]

Therefore, a lower bound alone is not enough to determine the exact complexity.

## 2. Lower bound for a specific algorithm

First, fix an algorithm A solving problem P. Let \(I_n\) be the set of valid inputs of size n and \(cost_A(x)\) be the cost A must pay on input x.

The worst-case time complexity of A:

\[
T_A(n)=\max_{x\in I_n}cost_A(x)
\]

We say algorithm A has a worst-case lower bound Ω(f(n)) if:

\[
T_A(n)=\Omega(f(n))
\]

That is, there exists a family of inputs that forces A itself to perform at least on the order of f(n) operations.

### 2.1. Quantifiers of an algorithm lower bound

The worst-case lower bound statement for A has the form:

- Choose a specific algorithm A.
- For each sufficiently large size n, consider the worst input in \(I_n\).
- The worst-case cost of A is at least c f(n).

This can be written as:

\[
\exists c>0,\exists n_0,\forall n\geq n_0:
\max_{x\in I_n}cost_A(x)\geq cf(n)
\]

This lower bound says nothing about another algorithm B, even if B also solves problem P.

### 2.2. Example: Bubble Sort

Consider Bubble Sort scanning an array from left to right, swapping two adjacent elements if they are out of order and shrinking the unsorted region after each pass.

~~~text
BUBBLE-SORT(A):
    n = length(A)

    for pass = 0 to n - 2:
        for j = 0 to n - pass - 2:
            if A[j] > A[j + 1]:
                swap(A[j], A[j + 1])
~~~

On a reverse-ordered array, the passes still require n−1, n−2, ..., 1 comparisons respectively. The total number of comparisons is:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2
\]

Therefore:

\[
T_{\mathrm{Bubble}}(n)=\Omega(n^2)
\]

With this implementation, the number of comparisons also does not exceed the sum above, so the worst-case complexity is Θ(n²).

This is a lower bound for a fixed algorithm: Bubble Sort. It does not prove that every sorting algorithm requires n² operations.

### 2.3. Example: linear search

The linear search algorithm checks elements one by one until the key is found or the array ends.

On an input where the key is at the last position or does not appear, the algorithm must check n elements. Thus:

\[
T_{\mathrm{LinearSearch}}(n)=\Omega(n)
\]

This is a lower bound for the linear search implementation in the worst case. To conclude that searching in an unsorted array also has an Ω(n) lower bound for all algorithms, we need a separate argument about the information any algorithm must inspect.

## 3. Lower bound for a problem: every algorithm must pay the cost

Now do not fix an algorithm. We fix:

- Problem P to solve.
- Set of valid inputs.
- Correctness criterion.
- Computation model M.
- Cost metric to minimize.

Let \(\mathcal A(P,M)\) be the set of correct algorithms solving P in model M. For each A, \(T_{A,M}(n)\) is the worst-case cost of A on inputs of size n.

The optimal complexity of the problem in that model can be described as:

\[
T^*_{P,M}(n)
=\inf_{A\in\mathcal A(P,M)}T_{A,M}(n)
\]

A lower bound of the problem is a proof that:

\[
T^*_{P,M}(n)=\Omega(f(n))
\]

In other words, every correct algorithm in model M must pay at least on the order of f(n) worst-case cost, according to the chosen measure.

### 3.1. Quantifiers of a problem lower bound

A problem lower bound proof must cover all algorithms in scope:

- Do not pick specifically Bubble Sort or Merge Sort.
- Do not depend on a specific data structure unless that structure is an assumption of the model.
- Consider every correct algorithm in the declared model.
- Show a limit that no algorithm in scope can surpass.

This is why a problem lower bound is harder to prove than a lower bound for a specific program.

### 3.2. The computation model is part of the statement

We should not say "sorting requires Ω(n log n)" while omitting the model. A standard statement is:

"In the comparison-based sorting model, every correct algorithm requires Ω(n log n) comparisons in the worst case."

If an algorithm is allowed to exploit integer representations, counting tables, or word-level operations, the comparison-based lower bound does not necessarily apply.

### 3.3. A problem lower bound may also not be tight

Suppose it is proved that every algorithm solving P requires Ω(n) operations, but the best known algorithm runs in O(n log n). Then the gap has not been closed.

The lower bound only confirms that one cannot do better than linear in the model. It neither proves there is a linear algorithm, nor proves O(n log n) is optimal.

## 4. Example lower bound for all comparison-based sorting algorithms

Consider the problem of sorting n distinct keys. An algorithm can only learn the relationship between keys through comparing two keys.

We prove that every comparison-based algorithm requires Ω(n log n) comparisons in the worst case.

### 4.1. Comparison decision tree

A comparison-based sorting algorithm can be described by a decision tree:

- Each internal node is a comparison of two keys.
- Each branch corresponds to a comparison outcome.
- Each leaf represents a final outcome and the order that the algorithm outputs.

With distinct keys, each comparison has two possible outcomes: less than or greater than. Therefore the tree is a binary tree.

A correct algorithm must distinguish all input permutations. There are:

\[
n!
\]

permutations of n distinct keys. Each permutation must lead to a leaf corresponding to the determined input order; one leaf cannot represent two different permutations that the algorithm fails to distinguish, because the same output would be wrong for at least one permutation.

Therefore the decision tree needs at least n! leaves.

### 4.2. Number of leaves and tree height

A binary tree of height h has at most:

\[
2^h
\]

leaves. Because at least n! leaves are needed:

\[
2^h\geq n!
\]

Taking base-2 logarithm:

\[
h\geq\log_2(n!)
\]

The tree height is the maximum number of comparisons on a path, i.e., the number of comparisons in the worst case. Therefore:

\[
T_{\mathrm{sort}}(n)\geq\log_2(n!)
\]

### 4.3. Stirling's approximation

By Stirling's formula:

\[
n!\approx\sqrt{2\pi n}\left(\frac ne\right)^n
\]

Taking the logarithm:

\[
\log_2(n!)
=n\log_2n-(\log_2e)n+O(\log n)
\]

Hence:

\[
\log_2(n!)=\Omega(n\log n)
\]

Thus:

\[
\boxed{
T_{\mathrm{comparison\ sort}}(n)=\Omega(n\log n)
}
\]

This is a lower bound for all comparison-based sorting algorithms, not just one specific implementation.

### 4.4. When does a lower bound become the optimal complexity?

Merge Sort takes O(n log n) time in the comparison model. Combined with the lower bound just proved:

\[
\Omega(n\log n)\leq T^*(n)\leq O(n\log n)
\]

Therefore the optimal complexity of comparison-based sorting is:

\[
\boxed{\Theta(n\log n)}
\]

We have both the lower bound of the problem and the upper bound of an algorithm achieving that bound.

## 5. Another example: finding the maximum element

Given an array of n elements, return the element with the largest value. We consider a model that only uses comparisons between elements.

### 5.1. The Ω(n) lower bound

Every non-maximum element must be proved smaller than at least one other element. In one comparison, at most one element can be eliminated from being a candidate maximum: the loser.

Initially all n elements can be the maximum. To leave only one candidate, at least n−1 elements must be eliminated. Since each comparison eliminates at most one candidate, every correct algorithm needs at least:

\[
n-1
\]

comparisons in the worst case.

Therefore the problem lower bound is:

\[
T^*_{\max}(n)=\Omega(n)
\]

### 5.2. An algorithm matching the bound

Scan the array once, keeping the largest element seen so far and comparing with the next element:

~~~text
FIND-MAX(A):
    best = A[0]

    for i = 1 to n - 1:
        if A[i] > best:
            best = A[i]

    return best
~~~

The algorithm performs n−1 comparisons, so it has an O(n) upper bound. Combined with the Ω(n) lower bound:

\[
T^*_{\max}(n)=\Theta(n)
\]

This is an example where the problem lower bound and a specific algorithm match exactly.

### 5.3. Why does the "read every element" argument need conditions?

If the input can vary and the algorithm has no preprocessing information, an unchecked element could be larger than all elements seen so far. Therefore an algorithm cannot be sure to answer correctly if it skips that element.

If the data has already been preprocessed, has an index, or has additional constraints, query cost can be lower. A lower bound must accurately reflect the model and whether preprocessing cost is counted or not.

## 6. Another example: searching in an unsorted array

Given an unsorted array of n elements and a key x. The problem requires returning the position of x if it exists, or reporting that x is absent.

### 6.1. Lower bound for all algorithms in the access model

Suppose the algorithm can read the element at a position and has no preprocessing information. In the case where x does not exist, if the algorithm has not read some position, the value at that position could still be x. Then two inputs that are identical at every read position but differ at the unread position lead to the same observed behavior.

The algorithm cannot distinguish those two inputs and may answer wrongly. Therefore in the case where x is absent, the algorithm must check all n elements:

\[
T^*_{\mathrm{search}}(n)=\Omega(n)
\]

Linear search has an O(n) upper bound, so searching in an unsorted array has worst-case complexity Θ(n) in this model.

### 6.2. Constraints change the problem

If the array is already sorted, binary search solves the problem in O(log n) comparisons. There is no contradiction: the sorted-input assumption provides extra structure that the unsorted problem does not have.

If the cost of sorting beforehand must also be counted, total time may be O(n log n) and then O(log n) per query. If there are many queries, preprocessing can be amortized across multiple searches. A lower bound needs to specify clearly whether preprocessing cost falls within the measurement scope.

## 7. Direct comparison of the two types of bounds

| Question | Lower bound for an algorithm | Lower bound for a problem |
|---|---|---|
| Fixed object | One algorithm A | Problem P and model M |
| Scope | Behavior of A on inputs | Every correct algorithm in M |
| Typical argument | Loop analysis, worst path, operation count of A | Adversary, decision tree, input information, reduction |
| Conclusion | A cannot be faster than the proved bound | No algorithm in M can be faster than the bound |
| Example | Bubble Sort has worst-case Ω(n²) | Comparison sorting has worst-case Ω(n log n) |
| Purpose | Understand limits of an implementation | Evaluate inherent difficulty and optimality of a problem |

### 7.1. Logical relationship

If we have proved a problem P lower bound of Ω(f(n)) in model M, then every algorithm A solving P in M must also satisfy that bound, because A is a member of the set of algorithms under consideration.

However, the converse does not hold: an Ω(g(n)) lower bound for one algorithm A does not imply that every other algorithm needs Ω(g(n)).

One algorithm can be much worse than the optimal limit of the problem.

### 7.2. Example: Bubble Sort and comparison-based sorting

- Bubble Sort: worst-case lower bound Ω(n²), upper bound O(n²), so the algorithm has worst-case Θ(n²).
- Comparison-based sorting problem: lower bound Ω(n log n).
- Merge Sort: upper bound O(n log n).
- Conclusion: Merge Sort achieves asymptotic optimality in the comparison-based model; Bubble Sort is not optimal for general inputs.

There is no contradiction between the two bounds because they talk about two different objects.

## 8. Techniques for proving lower bounds

A lower bound for a specific algorithm can often be derived from its loops or data structures. A lower bound for a problem needs to prove a limit that applies to every algorithm in the model. Some common techniques are:

### 8.1. Adversary argument

We imagine an adversary answering the algorithm's queries in a way that keeps as many input possibilities open as possible, as long as it remains consistent with a valid input.

The goal is to prove that the algorithm is forced to ask sufficiently many questions before it can determine the answer.

For example, searching in an unsorted array: the adversary can answer "not x" for every checked position. If one unread position remains, x can still be there. The algorithm cannot yet conclude that x does not appear.

The adversary does not have to be a real program running concurrently; it is an argument technique about the amount of information the algorithm must gather.

### 8.2. Decision trees and counting possibilities

Each comparison or query creates a branch. If the algorithm must distinguish N different input cases, the decision tree needs at least N leaves.

For a binary tree of height h:

\[
N\leq2^h
\]

so:

\[
h\geq\log_2N
\]

This technique fits comparison-based sorting, order finding, configuration identification, or problems where each query has a bounded number of outcomes.

If each query has at most b outcomes, a tree of depth h has at most \(b^h\) leaves, hence:

\[
h\geq\log_bN
\]

### 8.3. Reduction

To prove that problem P has a lower bound, we can reduce a problem Q known to be hard to P.

If there is a low-cost way to transform an input of Q into an input of P, and then use an algorithm for P to solve Q, then an overly fast algorithm for P would yield an overly fast algorithm for Q.

Example argument pattern:

1. Suppose P has an algorithm faster than the bound we want to prove.
2. Use an input transformation to convert an instance of Q into an instance of P.
3. Run the algorithm for P and convert the result back to a solution for Q.
4. Compute the total cost of the transformation and the call to P.
5. If the total cost contradicts the known lower bound of Q, the initial assumption is false.

The transformation cost must be included. A reduction whose cost exceeds the bound being proved does not produce a useful contradiction.

### 8.4. Input-size and output-size lower bounds

If an algorithm must read n elements without a way to access a summary, receiving the input already requires Ω(n) read operations. If it must explicitly output n elements, writing the output also requires Ω(n) write operations in a model where each item is output at constant cost.

This bound is often simple, but one must check whether the problem actually requires reading or outputting the entire data. If only a single index or a short certificate needs to be returned, the output bound can be lower.

### 8.5. Information arguments

If the input has N possibilities that the algorithm must distinguish, it needs to gather enough information to identify one of the N cases. A query with at most b outcomes provides at most \(\log_2 b\) bits of information in the ideal case.

Therefore the number of queries requires at least on the order of:

\[
\Omega(\log_bN)
\]

Decision trees are a way to formalize this information argument.

## 9. Lower bounds depend on the computation model

There is no meaningful time lower bound without stating what operations the model allows the algorithm to perform and what the cost of those operations is.

### 9.1. Comparison model

The algorithm may only learn key order through comparisons. The Ω(n log n) sorting lower bound applies to this model.

### 9.2. Word-RAM

A word-RAM machine operates on w-bit words using operations assumed to cost O(1), such as addition, subtraction, bit shifting, or array indexing, within the machine word limit.

Algorithms can exploit integer representations and bit operations. Therefore a lower bound based on the number of comparisons does not necessarily apply to word-RAM.

### 9.3. Example: Counting Sort

If n keys are integers in a small range from 0 to k, Counting Sort can count the frequency of each value and then construct the output in:

\[
O(n+k)
\]

If k = O(n), the time is O(n), faster than the Ω(n log n) bound of comparison sorting. This does not break the lower bound because Counting Sort does not belong to the comparison-only model; it exploits the integer value range and counting array access.

A valid lower bound must be tied to the right assumptions. If model assumptions are dropped, two seemingly contradictory results may actually talk about two different computational problems.

### 9.4. Bit model and encoding size

If input integers can be very large, the cost of reading or operating on a number is not necessarily O(1). The bit model counts cost by the number of bits of the data.

For example, adding two b-bit numbers takes at least Ω(b) time if all bits must be read in an appropriate sequential model. An analysis using only n elements while ignoring bit length can underestimate cost when input values are large.

### 9.5. External-memory I/O model

When data is larger than RAM, the cost of transferring blocks between external memory and RAM can dominate. An algorithm with few CPU operations can still be slow if it must read/write many blocks.

I/O lower bounds usually count block transfers and depend on block size, internal memory, and how data is stored. RAM time lower bounds do not automatically reflect I/O lower bounds.

## 10. Lower bounds for randomized algorithms

For randomized algorithms, cost also depends on random bits generated during execution. One must clearly state whether worst-case, expected, or high-probability is being measured.

### 10.1. Worst-case over inputs, expected over randomness

For a fixed input x and randomness source R, set:

\[
T_A(x)=\mathbb E_R[cost(A,x;R)]
\]

Worst-case expected cost is:

\[
T_A^{\mathrm{exp-worst}}(n)
=\max_{x\in I_n}\mathbb E_R[cost(A,x;R)]
\]

A lower bound for a randomized algorithm may state that there exists an input x making the expectation over random bits at least Ω(f(n)), or that every input has expectation at least c f(n), depending on the specific statement.

### 10.2. Average-case lower bound over an input distribution

If the input is drawn from a distribution D, we can consider:

\[
\mathbb E_{x\sim D,R}[cost(A,x;R)]
\]

This is the average cost over both the input and the random choices. It differs from worst-case expected cost.

An average-case lower bound must state the distribution D. One cannot use a convenient distribution to conclude for all input distributions.

### 10.3. Yao's principle

Yao's principle is an important tool for proving lower bounds for randomized algorithms. The idea is to choose a hard input distribution D, then prove that every deterministic algorithm has high expected cost under D. A minimax result allows deducing a lower bound for the worst-case expected cost of every corresponding randomized algorithm.

When using Yao's principle, clearly state:

- Input space and distribution D.
- Deterministic algorithm model considered.
- Cost metric and how expectation is taken.
- Lower bound under distribution D.
- Conditions for applying the minimax theorem.

One should not simplify it to "random inputs so randomized algorithms are also hard." A quantitative proof is required.

### 10.4. High-probability lower bound

A high-probability lower bound may state that with probability at least \(1-\delta\), the cost is not smaller than a threshold. This is a stronger or different statement than an expected lower bound, depending on the distribution structure.

One must distinguish:

- Worst-case lower bound: there exists an input causing large cost.
- Expected lower bound: average cost over the randomness source is large.
- High-probability lower bound: most runs have cost at least a threshold.

These three forms cannot be automatically deduced from one another without additional assumptions.

## 11. Problem lower bounds and optimal algorithms

Lower bounds help evaluate the best possible algorithm in a model. To prove an algorithm A is asymptotically optimal, we usually need two sides:

1. **Upper bound:** prove A solves the problem with O(f(n)) cost.
2. **Lower bound:** prove every correct algorithm in the model requires Ω(f(n)).

Then:

\[
T_A(n)=\Theta(f(n))
\]

and no algorithm in the model can improve the asymptotic order.

### 11.1. Table of examples

| Problem and model | Problem lower bound | Algorithm achieving upper bound | Conclusion |
|---|---:|---|---|
| Comparison-based sorting | \(\Omega(n\log n)\) | Merge Sort \(O(n\log n)\) | \(\Theta(n\log n)\) |
| Finding maximum by comparison | \(\Omega(n)\) | Linear scan \(O(n)\) | \(\Theta(n)\) |
| Searching a key in an unsorted array, no preprocessing | \(\Omega(n)\) worst-case | Linear Search \(O(n)\) | \(\Theta(n)\) |
| Explicitly reading all n elements | \(\Omega(n)\) read operations | One scan \(O(n)\) | \(\Theta(n)\) for the read task |

The table holds only under the stated models and assumptions. With preprocessing, restricted key domain, approximate queries, or different input structure, bounds may change.

### 11.2. When no algorithm yet matches the lower bound

If the lower bound is Ω(n log n) yet the best known algorithm runs in O(n log² n), asymptotic optimality is not yet known. There may still be a gap between the theoretical limit and existing algorithms.

One should not call an algorithm optimal merely because it is the best currently known. A corresponding lower bound is needed to prove no faster algorithm can exist in the model.

### 11.3. A lower bound does not mean practical difficulty

A problem with an Ω(n log n) lower bound can still be solved fast for small n, structured data, or suitable hardware. Asymptotic bounds describe trends as n grows and within the chosen model; they do not replace empirical measurement or constant-factor analysis.

## 12. Common mistakes

**Using the lower bound of one algorithm to conclude about all algorithms.** Bubble Sort's Ω(n²) lower bound does not prove every sorting algorithm needs n².

**Omitting the computation model.** Comparison sorting's lower bound does not apply unchanged to Counting Sort or algorithms exploiting integer operations.

**Confusing a lower bound with a tight bound.** Ω(f(n)) does not mean Θ(f(n)); an O(f(n)) upper bound is also needed.

**Only giving a slow input example without specifying quantifiers.** For a worst-case lower bound of an algorithm, one must prove there is a bad input for each sufficiently large size. For a problem lower bound, one must prove the limit for all algorithms in the model.

**Forgetting correctness conditions.** An algorithm that answers wrongly can be very fast; a problem lower bound only considers algorithms that correctly solve the requirement.

**Ignoring preprocessing.** If an algorithm is allowed to build an index before queries, construction cost must be counted or explicitly declared outside scope.

**Confusing random inputs with randomized algorithms.** Input distribution and the algorithm's random bits are two different sources of randomness.

**Applying a RAM-model lower bound to an I/O model.** CPU cost and block reads/writes are different quantities.

**Using a reduction while omitting conversion cost.** Input or output transformation must be counted in the argument.

**Claiming no algorithm is faster without restricting the model.** A lower bound is always based on a model, a set of operations, and assumptions.

**Using an average-case lower bound to conclude worst-case.** The input distribution and how expectation is taken must be specified.

**Assuming every lower bound must be Ω(n).** A problem might require only Ω(1) queries in a structured model, or have a much larger lower bound; the bound depends on the problem nature and model.

## 13. Procedure for proving and using lower bounds

When evaluating the limits of an algorithm or problem, follow these steps:

1. **Identify the target:** a specific algorithm or the entire problem?
2. **State the problem and correctness criterion:** exact, approximate, decision, or optimization result?
3. **Choose the model:** comparison, word-RAM, bit model, query, I/O, or another model.
4. **Choose the cost metric:** time, comparisons, memory, queries, or I/O.
5. **State the analysis type:** worst-case, best-case, average-case, expected, or high-probability.
6. **If it is an algorithm bound:** analyze its structure and find a family of inputs forcing the algorithm to pay the cost.
7. **If it is a problem bound:** use adversary, decision tree, information, reduction, or input-size arguments.
8. **Check quantifiers:** does the bound apply to one A or all A in the model?
9. **Check constants and n₀:** ensure the Ω statement matches the definition.
10. **Compare with upper bounds:** find an algorithm achieving O(f(n)) if concluding optimality.
11. **Check auxiliary assumptions:** key domain, preprocessing, randomness, and input format.
12. **Write a scoped conclusion:** do not extend the result beyond the proved model.

### 13.1. Sentence templates for the two types of bounds

**Lower bound for an algorithm:**

"For algorithm A and cost measure C, there exists an input of size n causing A to perform at least c f(n) operations when n is sufficiently large. Therefore the worst-case complexity of A is Ω(f(n))."

**Lower bound for a problem:**

"In model M, every correct algorithm solving P requires at least c f(n) operations in the worst case when n is sufficiently large. Therefore the lower bound of problem P in M is Ω(f(n))."

The two templates differ in the scope of quantifiers. That is the core distinction to preserve when writing solutions.

## 14. Self-check exercises

**Exercise 1.** Distinguish the lower bound of one algorithm from the lower bound of a problem.

**Exercise 2.** Bubble Sort has worst-case Ω(n²). Why can we not conclude that all sorting algorithms require Ω(n²)?

**Exercise 3.** State the comparison-based sorting lower bound and the applicable model.

**Exercise 4.** Why does a sorting decision tree need at least n! leaves for n distinct keys?

**Exercise 5.** At most how many leaves does a binary tree of height h have? From this, derive a height bound for the sorting decision tree.

**Exercise 6.** Prove that every comparison-based algorithm for finding the maximum element requires at least n−1 comparisons.

**Exercise 7.** Why does searching in an unsorted array require Ω(n) checks in the worst case without preprocessing?

**Exercise 8.** Counting Sort takes O(n+k) time. Why does this result not contradict Ω(n log n) of comparison sorting?

**Exercise 9.** State the role of the computation model when stating a lower bound.

**Exercise 10.** A problem has lower bound Ω(n log n), and algorithm A has upper bound O(n log n). What can we conclude?

**Exercise 11.** Distinguish worst-case lower bounds and expected lower bounds for randomized algorithms.

**Exercise 12.** When using a reduction to prove a lower bound, why must input transformation cost be counted?

### Suggested answers

1. An algorithm lower bound applies to one specific A; a problem lower bound applies to all correct algorithms in a stated model.
2. Because Bubble Sort's bound only describes that algorithm itself. Merge Sort solves comparison-based sorting in O(n log n).
3. Every comparison-based algorithm requires Ω(n log n) comparisons in the worst case on n distinct keys.
4. Each input permutation must be distinguished to output the correct order; one leaf cannot represent two different permutations.
5. At most \(2^h\) leaves. Since n! leaves are needed, \(h\geq\log_2(n!)=\Omega(n\log n)\).
6. Each comparison eliminates at most one maximum candidate. Since n−1 elements must be eliminated, at least n−1 comparisons are required.
7. If an unread position is skipped, the element there could still be the target key; the algorithm cannot conclude accurately in the absent case.
8. Counting Sort exploits integer value ranges and a counting array, rather than using only comparisons. The two bounds belong to different models.
9. The model specifies permitted operations and their costs; the lower bound applies only within that scope.
10. The asymptotic optimal complexity in the model is Θ(n log n), provided the lower bound applies to the exact same problem and cost metric.
11. Worst-case considers adverse inputs or execution paths; expected bounds take the average over random bits or a clearly stated input distribution.
12. Because if the transformation is too expensive, a fast algorithm for the target problem may not yield a fast algorithm for the source problem; the contradiction disappears.

## Conclusion

A lower bound for one algorithm and a lower bound for all algorithms answer two different questions. An algorithm's bound describes the limit of one specific solution; a problem's bound proves that no correct algorithm in the chosen model can do better.

Bubble Sort has worst-case Θ(n²), yet comparison-based sorting only has an Ω(n log n) lower bound and Merge Sort achieves O(n log n), so the problem has optimal complexity Θ(n log n) in that model. To prove a universal lower bound, one must state the model, cost metric, analysis type, and quantifiers applying to all algorithms. Only when pairing a problem's lower bound with an upper bound of an algorithm achieving it do we have grounds to conclude asymptotic optimality.
