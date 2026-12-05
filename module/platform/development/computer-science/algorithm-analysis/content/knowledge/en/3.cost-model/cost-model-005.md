# Comparison-only models

When analyzing an algorithm, we need to state clearly what kind of resource will be counted. For sorting or searching algorithms, a useful approach is to treat **comparing two keys** as the primitive operation and count how many times the algorithm performs that operation. This model is called the *comparison-only model* (comparison model).

In this model, the algorithm learns the order relation between keys only through comparisons such as \(a<b\), \(a=b\), or \(a>b\). It is not allowed to directly exploit the encoding or numerical value of keys to deduce order. Thanks to that information restriction, we can prove lower bounds that apply to an entire class of algorithms, rather than analyzing only a specific implementation.

This lesson belongs to **Computer Science Algorithm Analysis**, focusing on analyzing algorithm correctness, time, and memory with respect to input scale. We will build the model, represent algorithms using decision trees, prove lower bounds for sorting and searching, and compare those bounds against algorithms that achieve them.

## 1. What is the comparison-only model?

Suppose the input consists of \(n\) keys:

\[
x_1,x_2,\ldots,x_n.
\]

We assume the keys belong to a totally ordered domain. The algorithm can pick two keys and invoke the comparison operation:

\[
\operatorname{compare}(x_i,x_j).
\]

The result reveals one of three relations:

- \(x_i<x_j\);
- \(x_i=x_j\);
- \(x_i>x_j\).

The algorithm uses that result to decide the next comparison, update state, and finally output a result. For inputs consisting of pairwise distinct keys, the equality outcome cannot occur; each comparison then has two possibilities: less than or greater than.

**The primary cost of the model is the number of key comparisons.** We usually examine the worst-case number of comparisons, i.e., the maximum number of comparisons over all inputs of size \(n\). Average-case comparison counts can be studied if an input distribution is clearly specified.

### What the model counts and does not count

| Component | Handling in the model |
|---|---|
| Comparing two keys | Counted; this is the operation providing ordering information |
| Updating indices, control variables | Usually treated as auxiliary cost outside the model's focus |
| Swapping or moving elements | Not directly reflected by comparison count; a different cost model is needed if these operations are significant |
| Arithmetic operations on key values | Not allowed to deduce order if staying strictly within the comparison model |
| Memory and data accesses | Not directly measured; requires separate analysis |
| Actual running time | Approximated by comparison count only when each comparison has relatively stable cost and other costs do not dominate |

For example, if keys are objects that only expose a comparison function, this model naturally describes the information the algorithm receives. If keys are small integers and the algorithm can use key values as array indices, the algorithm can exploit additional information outside the model.

The assumption that a comparison has constant cost must also be understood properly. Comparing two fixed-width integers is usually treated as a constant-time operation in common machine models. Comparing two variable-length strings may have to read many characters; in that case, counting calls to the comparison operation does not fully reflect the number of characters processed.

## 2. Why can decision trees be used?

A comparison algorithm is adaptive: the outcome of the current comparison determines the next comparison. We represent this process using a **decision tree**.

- Each internal node represents a comparison between two keys.
- Each branch represents a possible outcome of the comparison.
- Each leaf represents a conclusion the algorithm outputs after the sequence of outcomes received.

With a three-outcome comparison, a node has at most three branches. When inputs consist of pairwise distinct keys, the equality branch does not occur on the inputs under consideration, so each node along those paths has at most two branches.

The path from the root to a leaf records all information the algorithm obtains for an input instance. The path length is the number of comparisons performed on that instance. Therefore, the maximum depth of the decision tree equals the worst-case number of comparisons.

~~~text
              [So sánh x1 với x2]
                  /          \
                <              >
              /                  \
       [So sánh tiếp]       [So sánh tiếp]
           /   \                /   \
         ...   ...            ...   ...
           \   /                \   /
             [Lá]                [Lá]
~~~

The diagram only illustrates the branching structure. In a real algorithm, the comparison at the next node can differ depending on the branch taken.

### Lower bound from leaf count

Suppose a decision tree has at most \(r\) branches at each node and maximum depth \(h\). Then the maximum number of leaves does not exceed:

\[
r^h.
\]

If the problem forces the algorithm to distinguish at least \(L\) different outcomes, the tree needs at least \(L\) leaves. Hence:

\[
r^h\geq L
\quad\Longrightarrow\quad
h\geq \log_r L.
\]

This is the fundamental principle for proving comparison-count lower bounds. We must determine precisely how many different outcomes the problem must distinguish, then use the branching factor of the tree to deduce the minimum depth.

This lower bound does not depend on how the algorithm chooses comparisons. It applies to every algorithm conforming to the stated model.

## 3. Lower bound for the sorting problem

Consider the problem of sorting \(n\) pairwise distinct keys in ascending order. The algorithm must return the correct ordering of the elements, regardless of their initial order.

There are:

\[
n!=n(n-1)(n-2)\cdots 2\cdot 1
\]

possible input orderings. Because the keys are all distinct, each input ordering requires a corresponding output permutation. One leaf of the decision tree cannot represent two different input orderings if the algorithm must sort both correctly: after the same sequence of comparison outcomes, the algorithm would output the same element ordering, and that ordering cannot simultaneously be correct for two different input permutations.

Therefore, the decision tree must have at least \(n!\) leaves.

On inputs consisting of distinct keys, each comparison has two possible outcomes. If the maximum depth is \(h\), the binary tree has at most \(2^h\) leaves. It follows that:

\[
2^h\geq n!,
\]

or:

\[
h\geq \log_2(n!).
\]

Using Stirling's approximation:

\[
n!\approx \sqrt{2\pi n}\left(\frac{n}{e}\right)^n,
\]

we obtain:

\[
\log_2(n!)=\Theta(n\log n).
\]

Therefore, every comparison-based sorting algorithm requires:

\[
\boxed{\Omega(n\log n)}
\]

comparisons in the worst case.

This conclusion is very strong: if a general sorting algorithm obtains ordering information solely from key comparisons, it cannot have a worst-case guarantee of \(o(n\log n)\) over all inputs of distinct keys.

### Why is a lower bound not an upper bound?

The lower bound \(\Omega(n\log n)\) says that an algorithm cannot use less than that growth rate in the worst case. It does not by itself prove that a specific algorithm performs \(O(n\log n)\) comparisons.

To prove an algorithm achieves asymptotic optimality, we need both sides:

\[
\Omega(n\log n)
\quad\text{and}\quad
O(n\log n).
\]

When the two bounds match, the comparison count has order:

\[
\Theta(n\log n).
\]

## 4. Sorting algorithms achieving the lower bound

Merge sort is a canonical example. The algorithm splits the array into two halves, recursively sorts each half, and merges the two ordered halves.

In the step merging two sorted sequences with a total of \(n\) elements, we can pick the smaller element at the front of the two sequences to place into the result. Each comparison removes at least one element from the front of one sequence. Therefore, the merge step needs at most \(n-1\) comparisons when both sequences are non-empty.

For \(n\) a power of two, the comparison count \(C(n)\) satisfies the bound:

\[
C(n)\leq 2C(n/2)+(n-1),
\]

with \(C(1)=0\).

At each recursion level, the total number of elements merged is \(n\), so the number of comparisons at one level does not exceed \(n\). The number of halving levels is \(\log_2 n\). Therefore:

\[
C(n)=O(n\log n).
\]

Combined with the lower bound proved for all comparison-based sorting algorithms:

\[
C(n)=\Theta(n\log n)
\]

in the worst case. Merge sort thus achieves the asymptotic lower bound on comparison count in this model.

Heap sort also has a worst-case bound of \(O(n\log n)\) comparisons, so it likewise achieves asymptotic optimality under this criterion. Other algorithms can behave differently depending on input cases; for instance, quicksort typically has expected time \(O(n\log n)\) under appropriate pivot-selection assumptions, yet the worst case of a basic implementation can be \(O(n^2)\).

### What the lower bound tells us when choosing an algorithm

If the goal is general sorting of keys with only an order relation, finding an algorithm with \(O(n\log n)\) worst-case comparisons already achieves the best possible asymptotic order. Then, other factors such as auxiliary space, stability, sequential access behavior, and implementation constants can decide the choice among algorithms of the same order.

## 5. Lower bound for searching in a sorted array

Consider an array of \(n\) keys sorted in ascending order. We need to find the position of query key \(x\), or determine the position where \(x\) should be inserted if it is not in the array.

There are \(n\) possibilities of finding the key at one of the positions and \(n+1\) intervals where the key can be inserted when not found. In total there are:

\[
n+(n+1)=2n+1
\]

outcomes to distinguish.

A comparison between \(x\) and an array element has at most three outcomes: less than, equal to, or greater than. Therefore, the decision tree has at most three branches at each node. If maximum depth is \(h\), the number of leaves does not exceed \(3^h\). Because \(2n+1\) outcomes must be distinguished:

\[
3^h\geq 2n+1,
\]

which implies:

\[
h\geq \log_3(2n+1)=\Omega(\log n).
\]

Hence, a general comparison algorithm needs at least \(\Omega(\log n)\) comparisons in the worst case to determine the found index or insertion position.

Binary search achieves the upper bound \(O(\log n)\): each comparison eliminates roughly half of the remaining region that could contain the result. Combining both sides, the worst-case number of comparisons is:

\[
\boxed{\Theta(\log n).}
\]

The lower bound above is tied to the requirement of determining the exact position or insertion interval. If the problem only requires a simpler output, such as only answering yes or no, the distinguishable outputs must be restated and a bound matching that requirement must be derived.

## 6. A simple lower-bound example: finding the maximum element

For \(n\) pairwise distinct and unordered elements, to find the maximum element using comparisons, we need at least \(n-1\) comparisons.

The reason is that every non-maximum element must lose at least one comparison. If an element has never lost any comparison, it could still be the maximum element. Each comparison can turn only one of the two elements into a defeated candidate. Since \(n-1\) elements must be eliminated from being the maximum, at least \(n-1\) comparisons are needed.

A linear-scan algorithm achieves exactly \(n-1\) comparisons: keep a current maximum candidate, then compare the candidate with each remaining element.

Therefore, the optimal number of comparisons for this problem is:

\[
\boxed{n-1=\Theta(n).}
\]

This example shows that not every problem has an \(n\log n\) lower bound. The lower bound depends on the amount of information the problem requires the algorithm to determine.

## 7. Why does counting sort not contradict the sorting lower bound?

You may have encountered counting sort, radix sort, or bucket sort and seen some implementations take linear time under suitable assumptions. That does not contradict the \(\Omega(n\log n)\) lower bound, because the lower bound proved above applies only to **sorting algorithms based purely on comparisons**.

Counting sort directly exploits integer key values within a small range to count occurrences. The algorithm can use keys as indices in a counting array, thereby obtaining information that the comparison model does not allow using.

For example, if \(n\) integers lie in the range from \(0\) to \(k\), counting sort can run in:

\[
O(n+k)
\]

time and use \(O(n+k)\) memory in the standard stable implementation. When \(k=O(n)\), the time is \(O(n)\). The algorithm achieves this rate thanks to the bounded key-range assumption and indexed access by key value.

| Algorithm | Information exploited | Typical time bound |
|---|---|---|
| Merge sort | Only comparison relation between keys | \(O(n\log n)\) |
| Heap sort | Only comparison relation between keys | \(O(n\log n)\) in worst case |
| Counting sort | Integer key values in a small range | \(O(n+k)\) |
| Radix sort | Digits or bit groups of keys in a chosen base | Depends on number of passes and size of each digit |

When comparing algorithms, check assumptions about key domain, data types, and allowed operations. A faster algorithm may be solving the problem under stronger input conditions or using a different computational model.

## 8. When is the comparison model useful and when is it insufficient?

The comparison model is especially useful when:

- Keys are general objects that can only be compared for order.
- We need lower bounds applying to all order-based sorting or searching algorithms.
- We want to know whether an algorithm has achieved asymptotic optimality in comparison count.
- We want to separate limits imposed by the information provided in the input from details of a specific implementation.

This model is insufficient when the main cost lies in other operations:

- **Variable-length keys:** comparing strings or large integers can take time depending on length.
- **Bounded key domain:** an algorithm can directly exploit key values via counting arrays or indexed access.
- **Data does not fit in memory:** the number of block reads and writes may matter more than the number of comparisons.
- **Memory and data movement:** two algorithms with the same comparison count can differ in swaps, allocations, and memory accesses.
- **Parallelism:** total comparison count does not fully indicate critical-path length or communication overhead among processors.

Therefore, the comparison model is a purposeful analytical tool. It answers a precise question about how many times an algorithm must gather ordering information. To evaluate actual running time, we may also need the RAM model, I/O model, parallel model, and empirical measurements.

## 9. Procedure for applying the comparison model

When analyzing an algorithm, follow this sequence:

1. **Identify keys and ordering:** which elements are compared, what order relation is assumed, and can keys be duplicated?
2. **Identify the output:** must the algorithm sort all elements, find an index, determine an insertion position, or only answer yes/no?
3. **Identify allowed operations:** does information about keys come solely from comparisons, or can the algorithm also use key values in computations?
4. **Choose the measure:** worst-case comparison count, average-case comparison count, or another quantity?
5. **Analyze a specific algorithm:** count comparisons to obtain an upper bound.
6. **Find a lower bound:** use the number of distinguishable outcomes and decision-tree branching factor, or a candidate-elimination argument.
7. **Compare both bounds:** if the upper bound and lower bound have the same order, the algorithm achieves asymptotic optimality under the model.
8. **Check model limits:** see whether keys, memory, I/O, and execution environment require another model.

When presenting results, always state clearly which problem, model, input type, and analysis case the bound applies to. A lower bound for comparison sorting does not automatically apply to every sorting algorithm over every data domain.

## 10. Self-check exercises

### Exercise 1 — Decision tree

A comparison algorithm has a binary decision tree of maximum depth \(h\). At most how many distinct output outcomes can be distinguished?

**Hint:** A binary tree of depth \(h\) has at most \(2^h\) leaves.

### Exercise 2 — Sorting lower bound

Why does sorting \(n\) distinct keys by comparison require at least \(\log_2(n!)\) comparisons in the worst case? Explain the role of the number of input permutations and the number of decision-tree leaves.

**Hint:** Each permutation requires a distinct output order; a binary tree of depth \(h\) has at most \(2^h\) leaves.

### Exercise 3 — Achieving the lower bound

Merge sort has the comparison-count recurrence:

\[
C(n)\leq 2C(n/2)+n-1.
\]

Explain why this recurrence gives an \(O(n\log n)\) upper bound, then combine with the comparison-sorting lower bound to conclude the optimal order.

**Hint:** Each recursion level has total subarray size \(n\), and there are \(O(\log n)\) levels.

### Exercise 4 — Searching

A sorted array has \(n\) distinct elements. If the algorithm must return the index of the found element or the insertion position when not found, count the possible outcomes and derive a lower bound on comparison count.

**Hint:** There are \(n\) found positions and \(n+1\) insertion intervals. A comparison has at most three outcomes.

### Exercise 5 — Identifying the model

Counting sort can run in \(O(n+k)\) when keys are integers in the range \(0\) to \(k\). Why does this result not violate the \(\Omega(n\log n)\) lower bound of comparison sorting?

**Hint:** Counting sort exploits key values to index into a counting array, rather than receiving ordering information solely from comparisons.

### Exercise 6 — Limits of the measure

Two sorting algorithms have the same number of comparisons yet different actual running times. State three causes that can explain the difference.

**Hint:** Consider swap counts, memory accesses, cache, allocations, key size, and the execution cost of each comparison.

## 11. Lesson completion criteria

You have mastered the comparison-only model when you can:

- State the primitive operation and assumptions of the model.
- Distinguish comparison count from total running time and memory usage.
- Represent a comparison algorithm using a decision tree.
- Explain how leaf count and branching factor produce a lower bound.
- Prove the \(\Omega(n\log n)\) lower bound for comparison sorting.
- Explain why merge sort and heap sort achieve the optimal order in worst-case comparison count.
- Construct lower bounds for positional search or finding the maximum element.
- Recognize that algorithms exploiting key domains such as counting sort lie outside the comparison model.
- Choose supplementary models when I/O, memory, key length, or parallelism become important.

The comparison-only model helps us understand the information limits an algorithm must gather to produce a correct result. Decision trees turn that limit into a quantitative argument: the more outcomes must be distinguished, the deeper paths in the tree must be. When an algorithm has an upper bound matching the lower bound, we can conclude it is asymptotically optimal under the specified model and assumptions.
