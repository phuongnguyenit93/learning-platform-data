# Best Case, Worst Case, and Average Case

Two runs of the same algorithm on two inputs of the **same size** do not necessarily take the same time. Finding an element at the beginning of a list may require only one comparison; searching for an absent element may require inspecting the entire list. In sorting, an already ordered sequence is often easier to process than a reversed sequence. To understand and predict costs, computer science distinguishes **best case**, **worst case**, and **average case**.

These three concepts are part of **algorithm cost analysis**. They allow us to answer three different questions: "How fast can the algorithm possibly be?", "At most how much can it cost under the stated conditions?", and "If inputs occur according to a specific distribution, what is the expected cost?". The answer depends not only on source code: it also depends on **input size, data structures, cost model, and probability assumptions**.

Within the computer science fundamentals module, this lesson connects discrete mathematics and probability with algorithms, data structures, complexity, program correctness, and practical decisions on operating systems, networks, and databases. Learners will be able to compute these quantities, prove basic results, and avoid misusing the term "average" when no distribution model exists.

## 1. Learning Objectives and Questions to Distinguish

After this lesson, learners will be able to:

1. Identify **input size** \(n\) and the basic operation for measuring cost.
2. State \(T_{\mathrm{best}}(n)\), \(T_{\mathrm{worst}}(n)\), and \(T_{\mathrm{avg}}(n)\) accurately.
3. Compute the comparison counts of linear search in all three cases, including both found and not-found outcomes.
4. Explain why the **average case strictly depends on an input distribution**.
5. Compare binary search, insertion sort, quicksort, and hash tables under appropriate conditions.
6. Distinguish **average-case** analysis, **expected cost of a randomized algorithm**, and **amortized cost**.
7. Use analysis results to choose algorithms or data structures for real systems, while understanding the limits of translating Big-O into measured latency.

The three cases are not three "execution modes" selected by a user. They are three ways of **aggregating costs across valid inputs or executions** permitted by the model.

## 2. Defining Cost Before Comparing

### 2.1. Input Size \(n\)

In many problems, \(n\) is the number of elements in an array or list. Yet not every problem has a single size variable:

- For graphs: both \(V\) (number of vertices) and \(E\) (number of edges) may be needed.
- For strings: character length, byte count, or Unicode code point count may be used, depending on the operation.
- For operations on very large integers: **bit** length may matter more than numeric value.
- For database queries: row count, selectivity, disk page count, and indexes can all have an effect.
- For networks: message count, data volume, exchange rounds, and per-round latency may be independent parameters.

One cannot meaningfully conclude "this algorithm is \(O(n)\)" without knowing **what n represents**.

### 2.2. Choosing a Cost Model

To analyze an algorithm, we commonly assign constant cost to a primitive operation: comparing two small numbers, assigning a variable, accessing an array cell, or incrementing an index. From there, the cost \(T(x)\) is the total cost of steps when running on a specific input \(x\).

For example, when searching an array, we can use **number of key comparisons** as the metric, since each iteration performs one key comparison. This is an abstract model, not milliseconds.

When comparing long strings, a comparison operation may take time proportional to the common prefix length. When data resides on disk or is fetched over a network, reading one element is not necessarily \(O(1)\) in real time. In such cases, the model must be revised or I/O cost must be added.

### 2.3. Distinguishing Execution Cost from Asymptotic Complexity

For a specific input \(x\) of size \(n\), let \(T_A(x)\) denote the operation count or modeled cost of algorithm A. Functions like \(T_{\mathrm{worst}}(n)\) aggregate cost across **all inputs of the same size**, whereas \(O\), \(\Omega\), and \(\Theta\) describe the **growth rate of a function in n**.

For example:
- \(T_{\mathrm{worst}}(n)=3n+5\) is a cost formula in a specific model.
- \(T_{\mathrm{worst}}(n)\in O(n)\) is an **asymptotic upper bound**.
- \(T_{\mathrm{worst}}(n)\in\Theta(n)\) is an **asymptotically tight bound**, having both linear upper and lower bounds.

Do not use "worst case" as a synonym for "Big-O", or "best case" as a synonym for \(\Omega\). The **case** specifies how inputs are aggregated; **asymptotic notation** specifies how the chosen cost function is bounded.

## 3. Mathematical Definitions of the Three Cases

Let \(X_n\) be the set of valid inputs of size \(n\), assumed non-empty, with cost \(T_A(x)\) defined. First consider a **deterministic** algorithm.

### 3.1. Best Case

\[
T_{\mathrm{best}}(n)=\min_{x\in X_n}T_A(x).
\]

This is the **smallest achievable** cost among valid inputs of size n. For example, linear search finds the target at the very first element.

The best case shows a **favorable limit**, not a guarantee that real inputs are usually favorable. A best-case \(O(1)\) result is insufficient to promise fast system response.

### 3.2. Worst Case

\[
T_{\mathrm{worst}}(n)=\max_{x\in X_n}T_A(x).
\]

This is the **largest cost within the stated model and input domain**. For example, when linear search does not find the target, the program may have to compare against all n elements.

The worst case matters when guaranteeing per-call cost, allocating resources, handling real-time workloads, or mitigating adversarial inputs. However, "worst" does not mean "always happens", nor does it guarantee millisecond latency if the model ignores CPU scheduling, I/O, caches, or environmental faults.

### 3.3. Average Case

For an average to be meaningful, we must assign probability \(p_n(x)\) to each input \(x\in X_n\), with:

\[
p_n(x)\geq0,\qquad \sum_{x\in X_n}p_n(x)=1.
\]

Then:

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{x\sim p_n}[T_A(x)]
=\sum_{x\in X_n}p_n(x)T_A(x).
\]

For continuous inputs, the sum is replaced by an integral under an appropriate distribution. The core point is that **the distribution must be stated explicitly**.

A common assumption is that all inputs of size n are equally likely. Yet a **uniform** assumption does not hold automatically in every application. Real search data may concentrate on a few popular keys, be nearly sorted, or be intentionally crafted by users.

### 3.4. Relationship Between the Three Quantities

For a deterministic algorithm with all costs defined and a distribution placing weight only on valid inputs, we always have:

\[
T_{\mathrm{best}}(n)
\leq T_{\mathrm{avg}}(n)
\leq T_{\mathrm{worst}}(n).
\]

Reason: each value \(T_A(x)\) lies between min and max, and expectation is a **non-negative weighted average whose weights sum to 1**. This does not mean:

\[
T_{\mathrm{avg}}(n)
=\frac{T_{\mathrm{best}}(n)+T_{\mathrm{worst}}(n)}2.
\]

"Taking the midpoint of the two extremes" looks simple yet is usually **wrong**. Expectation depends on the probability of each case and the cost of **every** input, not just the two extreme values.

### 3.5. A Small Example of Weighted Average

Suppose a program has three input types of the same size, costing 1, 2, and 10 operations respectively. If the three types have probabilities 0.7, 0.2, and 0.1, then:

\[
T_{\mathrm{avg}}=0.7\cdot1+0.2\cdot2+0.1\cdot10=2.1.
\]

Best = 1, worst = 10, yet the average is **not** \((1+10)/2=5.5\). Changing the input distribution changes the average, even though best and worst stay the same.

If cost can be very large in rare cases, the average also does not reveal **variance, 95th/99th percentiles, or spike latency risks**.

## 4. Foundational Example: Linear Search

Given an array \(A\) of n elements and a search key \(x\). **Linear search** scans from left to right until it finds x or reaches the end of the array.

~~~python
def linear_search(a: list[int], target: int) -> int:
    for i, value in enumerate(a):
        if value == target:
            return i
    return -1


assert linear_search([5, 9, 2], 5) == 0
assert linear_search([5, 9, 2], 2) == 2
assert linear_search([5, 9, 2], 7) == -1
~~~

The specification is to return the **first occurrence index** or -1 if absent. The array does not need to be sorted. We measure cost by **the number of comparisons `value == target`**; loop initialization and return costs are temporarily omitted.

### 4.1. Best Case

For \(n\geq1\), if the first element equals x, the algorithm performs exact 1 comparison:

\[
C_{\mathrm{best}}(n)=1\in\Theta(1).
\]

For n=0, the loop does not run and there are 0 comparisons. In asymptotic analysis, conclusions typically consider sufficiently large n, so the empty case should be noted separately without altering the \(\Theta(1)\) best-case order for n≥1.

### 4.2. Worst Case

If x is not in the array or its first occurrence is at the last position, we perform n comparisons:

\[
C_{\mathrm{worst}}(n)=n\in\Theta(n).
\]

Distinguish "not found" from "found at the end": both take the same n comparisons, but the outputs are -1 and n-1, respectively.

### 4.3. Average Case When Guaranteed to Be Found

Suppose \(n\geq1\), x is **guaranteed to be in the array**, and its first occurrence at each position \(0,1,\ldots,n-1\) has equal probability \(1/n\). If the first position is i (0-indexed), the program compares \(i+1\) times. Therefore:

\[
\begin{aligned}
\mathbb E[C\mid\text{found}]
 &=\frac1n\sum_{i=0}^{n-1}(i+1)\\
 &=\frac{1+2+\cdots+n}{n}\\
 &=\frac{n+1}{2}
 \in\Theta(n).
\end{aligned}
\]

Assuming **uniformly distributed first-match position** is a specific model. If the array contains duplicate values or users search for some keys more often, the first position may not be uniform. In that case, you cannot use this formula without checking the assumption.

### 4.4. Mixing Found and Not-Found Queries

Suppose the probability of a query succeeding is \(q\), with \(0\leq q\leq1\). When found, the first position is uniform as above; when not found, the algorithm always scans n elements. By the **law of total expectation**:

\[
\begin{aligned}
\mathbb E[C]
 &=q\cdot\mathbb E[C\mid\text{found}]
 +(1-q)\cdot\mathbb E[C\mid\text{not found}]\\
 &=q\frac{n+1}{2}+(1-q)n.
\end{aligned}
\]

For example, n=5, q=0.6: when found, average comparisons are 3; when not found, 5. Hence:

\[
\mathbb E[C]=0.6\cdot3+0.4\cdot5=3.8.
\]

| Condition | Number of comparisons |
| --- | ---: |
| Found at index 0 | 1 |
| Found at index 1 | 2 |
| Found at index 2 | 3 |
| Found at index 3 | 4 |
| Found at index 4 | 5 |
| Not found | 5 |
| Average when found at uniform position | 3 |
| Average with q=0.6 | 3.8 |

If q is any constant between 0 and 1 and successful positions are uniform, the expectation remains \(\Theta(n)\): it lies between \((n+1)/2\) and n. Yet if the probability of finding at the very front of the array is nearly 1, a different distribution can yield a much smaller average cost.

### 4.5. Counting Comparisons in Code

~~~python
def linear_search_with_count(a: list[int], target: int) -> tuple[int, int]:
    comparisons = 0
    for i, value in enumerate(a):
        comparisons += 1
        if value == target:
            return i, comparisons
    return -1, comparisons


assert linear_search_with_count([8, 3, 9], 8) == (0, 1)
assert linear_search_with_count([8, 3, 9], 9) == (2, 3)
assert linear_search_with_count([8, 3, 9], 7) == (-1, 3)
assert linear_search_with_count([], 7) == (-1, 0)
~~~

This function **does not measure wall-clock time**, but counts comparisons under the chosen model. Comparing outputs against the formula checks part of the reasoning, though running a few examples does not prove the formula for all n.

**Key takeaway:** Instead of saying "linear search takes \(n/2\) comparisons on average", state it more precisely: for **queries guaranteed to succeed with uniformly distributed first occurrence**, the expectation is \((n+1)/2\). If there are failing queries or a different position distribution, the result changes.

## 5. Input Distribution Determines the Average Case

The average-case result is not a fixed property of an algorithm detached from its usage environment. We must answer **which inputs can appear** and **with what probabilities they appear**.

### 5.1. The Average Case Can Change Growth Order

Consider linear search over n elements, assuming queries always succeed. If the first occurrence position \(J\) is 1-indexed, the comparison count is C=J.

- **Uniform distribution:** \(P(J=j)=1/n\), giving \(\mathbb E[C]=(n+1)/2=\Theta(n)\).
- **90% found at front, 10% at end:** \(\mathbb E[C]=0.9\cdot1+0.1\cdot n=\Theta(n)\) as n grows, though for moderate n the system may be very fast.
- **For n≥2, probability \(1-1/n\) at front, \(1/n\) at end:** \(\mathbb E[C]=(1-1/n)\cdot1+(1/n)\cdot n=2-1/n=\Theta(1)\).

These three models use the **same algorithm** and the same n yet have different expected growth orders. There is no contradiction: the **assumed distributions differ and can depend on n**.

Note that the last model is a mathematical example illustrating dependence on distribution; it is not a reasonable default for real applications. If a business says "90% of lookups hit the first element", 10% may still scan n elements; as n grows, the expectation remains linear.

### 5.2. Conditional Probabilities Must Be Separated

Suppose an ID-lookup system has:

- \(q=P(\text{ID exists})\).
- \(P(J=j\mid\text{ID exists})=p_j\), for \(j=1,\ldots,n\).
- If absent, linear lookup takes n comparisons.

Then a more accurate formula is:

\[
\mathbb E[C]
=q\sum_{j=1}^n j\,p_j+(1-q)n.
\]

Only when \(p_j=1/n\) do we obtain \(\frac{q(n+1)}2+(1-q)n\).

If an ID can appear multiple times, \(J\) must be the position of its **first occurrence** because the code stops there. Using "position of a random occurrence" instead of "first occurrence" can distort the expectation.

### 5.3. An Average Does Not Capture All Risk

Two algorithms can have the same expectation yet different latency distributions. For example:

- A always takes 20 units.
- B takes 1 unit with probability 0.9 and 191 units with probability 0.1.

Both have expectation 20, since \(0.9\cdot1+0.1\cdot191=20\). However, B can cause severe delays on some runs. For interactive apps, critical transactions, or real-time tasks, one must also inspect **exceedance probabilities**, percentiles (p95/p99), maximum limits, load levels, and recovery capability.

The **median** is the level with at least half the probability on each side by convention; it does not necessarily equal the expectation. In example B, the median is 1 while the expectation is 20.

### 5.4. Production Metrics Differ from Paper Assumptions

From logs, we can estimate query success rates, match position distributions, and actual latencies. Yet logs do not automatically guarantee representativeness for tomorrow: user behavior changes, caches make hot queries differ from cold ones, data grows, and attackers can craft adversarial inputs.

Distinguish:

1. **Theoretical average:** expectation under a stated probability model.
2. **Empirical average:** total observed cost divided by number of observed runs.
3. **Guarantee for all inputs:** worst-case bound under model assumptions.

These three metrics can support one another, but do not replace one another.

## 6. Binary Search: Three Cases in Another Algorithm

On an **array sorted in ascending order** supporting random access, binary search eliminates half of the candidate interval each step. For a variant that **finds any matching key position** (not necessarily the first when duplicates exist):

~~~python
def binary_search(a: list[int], target: int) -> int:
    lo = 0
    hi = len(a) - 1

    while lo <= hi:
        mid = lo + (hi - lo) // 2

        if a[mid] == target:
            return mid
        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1

    return -1


assert binary_search([1, 3, 5, 7, 9, 11, 13], 7) == 3
assert binary_search([1, 3, 5, 7, 9, 11, 13], 4) == -1
~~~

We count **the number of `mid` positions checked**, not the number of Python comparison expressions: one iteration may perform both equality and less-than comparisons.

### 6.1. Best Case: Hit on the First Check

For \(n\geq1\), if `target` equals the element at the initial `mid`, the algorithm returns after **one check**:

\[
C_{\mathrm{best}}(n)=1\in\Theta(1).
\]

With the 7-number sequence above, `target=7` is the best case. This applies only to the variant **allowed to return immediately on equality**. An algorithm finding the **first position with element ≥ x (lower bound)** often keeps narrowing the range even after seeing x; do not copy this variant's best-case formula to a different algorithm.

### 6.2. Worst Case: Check Count Grows Logarithmically

Each miss shrinks the search interval by roughly half. After k splits, the remaining size is about \(n/2^k\); to have at most one candidate left, k needs to be of order \(\log_2 n\).

For n≥1, the worst-case number of checks for the variant above can be bounded by an order of \(\lfloor\log_2 n\rfloor+1\). Hence:

\[
C_{\mathrm{worst}}(n)\in\Theta(\log(n+1)).
\]

We use \(\log(n+1)\) to express the n=0 boundary cleanly in asymptotic formulas; for an empty sequence the code performs zero checks. Exact formulas depend on operation-counting conventions and how `mid` is computed, but the logarithmic order is the main point.

### 6.3. Average Case Under Uniform Position Model

Consider an array of n=7 distinct sorted keys; suppose every key is chosen as `target` with probability \(1/7\). The decision tree of the variant above looks like:

~~~text
                  pos 3          (1st check)
                 /     \
             pos 1     pos 5     (2nd)
             /   \     /   \
          pos 0 pos 2 pos 4 pos 6 (3rd)
~~~

One key is found after 1 check, two keys after 2 checks, and four keys after 3 checks:

\[
\mathbb E[C\mid n=7,\text{success, uniform}]
=\frac{1\cdot1+2\cdot2+4\cdot3}{7}
=\frac{17}{7}\approx2.43.
\]

For large sizes and a **uniform distribution over successful key positions**, the average depth of the binary search tree is also \(\Theta(\log n)\). Yet if users mostly look up the exact middle key first, the expectation can be much lower. For failing queries, one must model the **gaps between keys** and the probabilities of falling into each gap.

**Key point:** Binary search typically has both logarithmic worst case and average case in the familiar model, yet this requires **a sorted array and suitable random-access cost**. On a linked list, reaching the "middle element" can require many traversal steps; actual runtime is no longer equivalent to array search.

## 7. Insertion Sort: Sorted Inputs and Inversions

**Insertion sort** maintains an ordered prefix of the array. Each time it picks a new element, it shifts larger elements to the right to make room for insertion.

~~~python
def insertion_sort(a: list[int]) -> list[int]:
    result = a.copy()

    for i in range(1, len(result)):
        key = result[i]
        j = i - 1

        while j >= 0 and result[j] > key:
            result[j + 1] = result[j]
            j -= 1

        result[j + 1] = key

    return result


assert insertion_sort([5, 2, 4, 1]) == [1, 2, 4, 5]
assert insertion_sort([1, 2, 3]) == [1, 2, 3]
~~~

This version makes a **copy** of the input array to avoid mutating the caller's array. If sorting **in-place on the input array**, the auxiliary space for insertion sort can be \(O(1)\). Because of the copy operation, **this Python function** uses \(O(n)\) extra space for the copy, even though the sorting core is in-place insertion. Distinguishing the core algorithm from function-interface choices prevents wrong space conclusions.

### 7.1. Best Case: Ascending Array

If every new element is no smaller than the preceding element, the inner condition `result[j] > key` is false on its very first check. Each outer iteration needs only one key comparison and zero shifts:

\[
C_{\mathrm{best}}(n)=n-1\in\Theta(n)\quad (n\geq1).
\]

The outer loop still iterates roughly n times, so best case is not \(\Theta(1)\). For n=0 or n=1, zero key comparisons occur.

### 7.2. Worst Case: Descending Array

If the array consists of distinct keys sorted strictly descending, on outer iteration i (for i from 1 to n-1), the new element is smaller than all i preceding elements. It is shifted past all i elements:

\[
\begin{aligned}
\text{shifts}
 &=1+2+\cdots+(n-1)\\
 &=\frac{n(n-1)}2
 \in\Theta(n^2).
\end{aligned}
\]

The number of key comparisons is also \(\frac{n(n-1)}2\) in the loop version above, if counting only evaluations of `result[j] > key` and excluding the check j≥0.

### 7.3. Average Case via Inversions

For an array of n **distinct** keys uniformly distributed over all \(n!\) permutations, define an **inversion** as a pair of indices \(i<j\) with \(a_i>a_j\).

For every pair of two distinct values, in a uniform random permutation, the probability they appear in reversed order is \(1/2\). There are \(\binom n2=n(n-1)/2\) pairs, so by **linearity of expectation**:

\[
\mathbb E[\text{inversions}]
=\binom n2\cdot\frac12
=\frac{n(n-1)}4.
\]

Each shift of an element larger than `key` in insertion sort removes exact one inversion among the already-processed elements. Hence the **number of shifts** equals the initial number of inversions, and:

\[
\mathbb E[\text{shifts}]
=\frac{n(n-1)}4\in\Theta(n^2).
\]

In the loop version, the number of key comparisons differs from shifts by at most n-1, because each insertion may have one final comparison that does not trigger a shift. Thus average comparisons are also \(\Theta(n^2)\).

| Input / assumption | Dominant comparisons/shifts | Time order |
| --- | --- | --- |
| Sorted ascending | 0 shifts; ~n comparisons | \(\Theta(n)\) |
| Descending, distinct keys | \(n(n-1)/2\) shifts | \(\Theta(n^2)\) |
| Uniform permutation, distinct keys | Expected \(n(n-1)/4\) shifts | \(\Theta(n^2)\) |

If data is **nearly sorted**, the small number of inversions can make insertion sort very effective despite its quadratic worst case. Yet if the input distribution is not uniform over permutations, one cannot claim the average formula \(\frac{n(n-1)}4\) still holds.

### 7.4. Measuring Comparisons and Shifts

~~~python
def insertion_sort_with_counts(a: list[int]) -> tuple[list[int], int, int]:
    b = a.copy()
    comparisons = 0
    shifts = 0

    for i in range(1, len(b)):
        key = b[i]
        j = i - 1

        while j >= 0:
            comparisons += 1  # Compare b[j] with key.
            if b[j] <= key:
                break
            b[j + 1] = b[j]
            shifts += 1
            j -= 1

        b[j + 1] = key

    return b, comparisons, shifts


assert insertion_sort_with_counts([1, 2, 3])[1:] == (2, 0)
assert insertion_sort_with_counts([3, 2, 1])[1:] == (3, 3)
~~~

The code counts one **key–key** comparison per actual check of `b[j]` against `key`, excluding the `j >= 0` check. This aligns the analytical formulas with the program's measurements.

## 8. Quicksort: Quadratic Worst Case, Typically n log n Expected

**Quicksort** selects an element as a **pivot**, partitions the array into smaller/larger elements according to the chosen rule, and recursively sorts the parts. With distinct keys and linear partitioning, partitioning n elements typically takes \(\Theta(n)\) operations.

Suppose the pivot has rank k among n keys (k keys are smaller than the pivot). Then the two subproblems have sizes k and n-k-1. Recurrence for dominant comparisons:

\[
C(n)=C(k)+C(n-k-1)+(n-1).
\]

The value k determines the best, worst, and average cases.

### 8.1. Completely Skewed Partition: Worst Case

If the pivot is always the smallest or largest element, the subparts have sizes 0 and n-1:

\[
C_{\mathrm{worst}}(n)
=C_{\mathrm{worst}}(n-1)+(n-1).
\]

Hence:

\[
C_{\mathrm{worst}}(n)
=\sum_{i=1}^{n-1}i
=\frac{n(n-1)}2
\in\Theta(n^2).
\]

For instance, a quicksort that always picks the **last** element as pivot can suffer skewed partitions when the input is already ascending or descending, depending on the partitioning scheme. This is why pivot selection must not be omitted from analysis.

### 8.2. Balanced Partition: Very Favorable Case

If at every level the two subparts are nearly equal in size:

\[
C(n)\approx2C(n/2)+\Theta(n).
\]

There are roughly \(\log_2 n\) levels, each processing a total of order n elements, giving \(\Theta(n\log n)\) cost. For standard comparison quicksort on distinct keys with linear partitioning, this is also the **typical best order for this kind of quicksort procedure**; it does not drop to \(\Theta(n)\) merely because pivots are well chosen.

### 8.3. Expectation Under Random Pivot Assumption

If at each recursive call the pivot is chosen **uniformly among current elements**, independently in a manner compatible with the analysis, then for n distinct keys the expected comparison count of classical quicksort is:

\[
\mathbb E[C(n)]
=2(n+1)H_n-4n
\in\Theta(n\log n),
\]

where \(H_n=\sum_{i=1}^n\frac1i\) is the harmonic number and \(H_n\in\Theta(\log n)\).

Subtle point: this expectation formula can be proved **for any fixed set of n distinct keys**, averaging over **random pivot choices**, without requiring user inputs to be uniformly distributed.

Still, on an extremely unlucky sequence of pivot choices, the randomized algorithm can still perform \(\Theta(n^2)\) comparisons. **A good expectation does not imply a good worst-case bound for every run.**

### 8.4. Specify the Quicksort Variant

When there are many duplicate keys, choosing two-way vs. three-way partitioning can strongly affect step counts. Stack space also depends on balance: a naive recursive version can reach \(O(n)\) stack depth under skewed partitions, while balanced partitions use \(O(\log n)\) levels. Some implementations process the smaller branch first or eliminate tail recursion to reduce worst-case stack.

Do not apply exact analyses of **distinct-key, uniform-pivot** quicksort to code handling duplicates differently without verifying.

## 9. Hash Tables: Near-Constant Expectation Is Not an Absolute Guarantee

A **hash table** uses a hash function to map keys to storage slots, so search, insert, and delete operations are typically very fast. A common claim is "hash table lookup takes \(O(1)\) time". This statement lacks conditions unless we specify **which case** and **what assumptions on the hash function, table load, and collision resolution**.

### 9.1. Chaining Model with Linked Lists per Bucket

Suppose the table has m buckets containing n keys; keys in the same bucket are stored in a chain. Let:

\[
\alpha=\frac{n}{m}
\]

be the **load factor**. If the hash function distributes keys nearly uniformly and queries follow a suitable probability model, average bucket length is around \(\alpha\). When \(\alpha=O(1)\), the expected cost to check a key is usually \(O(1)\), aside from hashing and key comparison costs.

Important assumptions:

- The hash function must distribute keys sufficiently evenly for the key set in use.
- The table must resize or manage load so \(\alpha\) does not grow unchecked.
- Hashing and key comparison costs must be counted; for long strings, they may not be constant in key length.
- Operation type (successful lookup, failed lookup, insert, delete) and collision policy affect expectation formulas.

### 9.2. Worst Case Due to Collisions

If all n keys land in the same bucket and the bucket is a linear list, searching for a key at the end or absent from the bucket can take n comparisons:

\[
T_{\mathrm{worst}}(n)\in\Theta(n)
\]

for the stated collision handling. In some implementations using different bucket structures or collision-attack protections, worst-case bounds may differ; do not assign one conclusion to all hash tables.

Hash tables are a classic example of the gap between **good practical expectation** and **worst-case cost under adverse conditions**. When accepting keys from untrusted sources, an attacker may induce collisions to inflate processing time. Choosing appropriate hash mechanisms, seeds, request limits, and degradation defenses may be necessary.

### 9.3. "Best", "Worst", and "Average" Lookup

| Case | Illustrative condition | Cost in linear-bucket model |
| --- | --- | --- |
| Best | Bucket empty or key at head of bucket | \(\Theta(1)\) |
| Worst | Bucket holds n keys, entire bucket scanned | \(\Theta(n)\) |
| Average/expected | Suitable hash distribution, load \(\alpha=O(1)\) | \(O(1)\) expected, assuming constant key cost |

When designing systems, also consider auxiliary resources: to keep \(\alpha\) small, the table needs **memory for buckets**. The trade-off between RAM and lookup time is an important part of cost analysis.

## 10. Average Over Inputs vs. Expectation from Internal Randomness

A **deterministic** algorithm has fixed output and execution trace once input and environment are fixed. When taking an average, the random variable comes from the **input** under distribution \(D_n\):

\[
T_{\mathrm{avg}}(n)=\mathbb E_{x\sim D_n}[T_A(x)].
\]

By contrast, a **randomized algorithm** uses random choices during execution, such as picking a random pivot. Then, even if input x is held fixed, step count is a random variable depending on choices \(R\):

\[
\mathbb E_R[T_A(x,R)].
\]

This is **expected runtime over internal randomness**. It differs from saying users supply uniformly distributed arrays.

### 10.1. Two Levels of Expectation

One can simultaneously consider random inputs and random internal choices:

\[
\mathbb E_{x\sim D_n,R}[T_A(x,R)].
\]

A stronger and more useful guarantee for a randomized algorithm is:

\[
\max_{x\in X_n}\mathbb E_R[T_A(x,R)]
\in O(n\log n).
\]

This statement means: **for every valid input of size n**, the expected number of steps over the algorithm's random choices is bounded by order \(n\log n\). It does not mean every individual run achieves that bound.

Conversely, the worst-case bound over both inputs and choice sequences:

\[
\max_{x\in X_n,\ r\in\mathcal R}T_A(x,r)
\]

can be much higher. For example, randomized quicksort has \(O(n\log n)\) expectation for any fixed set of n distinct keys yet still has pivot sequences causing \(\Theta(n^2)\) comparisons.

### 10.2. Randomized Algorithms Do Not Necessarily Return Random Outputs

An algorithm may use randomness to decide **how to search**, while always returning the **correct answer** if it terminates; only the cost is random. This is the spirit of **Las Vegas** algorithms. Randomized quicksort is an example where sorting output is always correct under the defined operations, while comparisons vary with pivot choices.

Another type, often called **Monte Carlo**, has runtime bounded by design yet may accept a small error probability under a specific verification mechanism. Which type an algorithm belongs to depends on the problem and implementation; never conclude "uses randomness means inaccurate results".

### 10.3. Does a Small Expectation Guarantee No Very Slow Cases?

No. **Expectation** is the mean of the cost distribution, not an upper bound on every sample. A general inequality for a nonnegative cost variable X is **Markov's inequality**:

\[
P(X\geq a)\leq\frac{\mathbb E[X]}{a},\qquad a>0.
\]

It provides a simple probability bound, though it can be quite loose. If you must guarantee "no more than 100 ms for 99.9% of requests", you must examine distributions, percentiles, empirical measurements, and, where needed, algorithm- and environment-specific tail bounds.

In adversarial environments, weak or predictable randomness can undermine the anti-adversarial benefits of certain designs. Evaluate algorithms alongside threat models, not merely expectations under ideal conditions.

## 11. Amortized Cost Is Not Average Case

**Amortized analysis** analyzes **a sequence of operations**, distributing rare expensive operations across many cheap ones. It **does not require** assuming inputs or operations are randomly drawn from a distribution.

Three analysis types to keep separate:

| Analysis type | Averaged over what? | Needs probability assumptions? |
| --- | --- | --- |
| Best/worst-case of one operation | Min/max over valid inputs | No |
| Average-case | Inputs under a chosen distribution | Yes |
| Amortized | Cost of a **whole sequence** of operations, divided or charged per operation | Not necessarily |

### 11.1. Example: Self-Expanding Dynamic Array

Suppose a dynamic array starts with capacity 1. Each insertion:

- If space remains: write one new element, cost 1.
- If full: allocate a new region of **double** capacity, copy old elements, then write the new element.

An insertion right when full can require copying \(k\) elements, so the **worst-case of one append operation** is \(\Theta(k)\), where k is the current element count. Yet across n insertions starting from an empty array, total copies are bounded by a geometric sum:

\[
1+2+4+\cdots+2^j<2n
\]

for the expansions occurring within n operations under the capacity-doubling model. Writing n new elements costs n. Thus total cost for n appends:

\[
T_{\mathrm{sequence}}(n)<3n+O(1)\in O(n).
\]

The **amortized cost per append** is \(O(1)\), even though an individual append can cost \(\Theta(n)\).

The conclusion does not rely on assuming "every append is equally likely" or "random input". It rests on a **deterministic** property of the capacity-expansion schedule.

### 11.2. Three Familiar Methods

1. **Aggregate method:** Directly bound the total cost of n operations and divide by n.
2. **Accounting method:** Charge extra "credit" on cheap operations to pay for future expensive operations.
3. **Potential method:** Associate a nonnegative potential function with the data structure's state and analyze potential differences across each operation.

In the potential method, the amortized cost of operation i can be defined as:

\[
\widehat c_i
=c_i+\Phi(D_i)-\Phi(D_{i-1}),
\]

where \(c_i\) is the actual cost, \(D_i\) is the structure state after the operation, and \(\Phi\) is the potential function. Summing over n operations, potential terms telescope:

\[
\sum_{i=1}^{n}\widehat c_i
=\sum_{i=1}^{n}c_i+\Phi(D_n)-\Phi(D_0).
\]

If \(\Phi(D_0)=0\) and \(\Phi(D_n)\geq0\), total actual cost does not exceed total amortized cost. This method gives a guarantee for **the whole operation sequence**, not the probability of a random operation.

### 11.3. Implementation Implications

An append with \(O(1)\) amortized cost can still cause a **latency spike** upon expansion. If a system requires strict deadlines for **every single operation**, an amortized bound is insufficient; pre-allocation, incremental resizing, size limits, or structures with suitable worst-case bounds may be required.

This is a very practical distinction: batch data-processing systems may prioritize average throughput, whereas real-time control systems care heavily about every anomalous delay.

## 12. Space Complexity Also Has Best, Worst, and Average Cases

Case analysis does not apply only to time. We can define \(S_A(x)\) as the maximum auxiliary bytes or memory cells used by the algorithm when running on input x, then take min/max or expectation under a distribution:

\[
S_{\mathrm{best}}(n)=\min_{x\in X_n}S_A(x),\quad
S_{\mathrm{worst}}(n)=\max_{x\in X_n}S_A(x).
\]

Given a distribution \(p_n\):

\[
S_{\mathrm{avg}}(n)=\mathbb E_{x\sim p_n}[S_A(x)].
\]

Here \(S_A(x)\) is the **peak auxiliary memory of a single run**, so \(\mathbb E[\max_t S_t]\) is not the same as \(\max_t\mathbb E[S_t]\) in general. Be clear whether you are analyzing **peak** memory, memory **at a point in time**, or **total allocations**.

### 12.1. Recursive Quicksort Example

If quicksort recurses naively on both branches:

- Under balanced partitions, call-stack depth is \(O(\log n)\).
- Under heavily skewed partitions, depth can reach \(O(n)\).
- With a random pivot in an appropriate model, expected stack depth is typically logarithmic, though very deep runs can still occur.

If a quicksort implementation allocates **new subarrays at every step**, actual memory can be much larger than stack alone. Read the actual implementation rather than applying memory bounds of **in-place** quicksort to code creating many copies.

### 12.2. Separating Input, Output, and Auxiliary Memory

In a sorting function:

- Input array of n elements occupies \(\Theta(n)\) memory cells.
- If the function creates a new result array, that output also occupies \(\Theta(n)\).
- Auxiliary memory for counters, buffers, or stack can be accounted for separately by convention.

A program having **\(O(1)\) auxiliary space** does not mean total process memory is constant. When comparing two algorithms, use the **same memory-accounting convention**.

### 12.3. Trading Resources for Performance

Hash tables typically use extra memory to support fast lookups; recursive algorithms can be easy to read yet use stack space; memoization uses memory to avoid recomputation. Time and space complexity are two independent dimensions; never assume optimizing one automatically optimizes the other.

In real systems, caches, paging, garbage collection, allocation, and deallocation can cause runtime to vary sharply. Hence operation-count cost models must be complemented by measurement when making operational decisions.

## 13. Summary Table of Examples, with Proper Assumptions

| Algorithm / operation | Best-case | Worst-case | Average-case / conditional expectation |
| --- | --- | --- | --- |
| Linear search in array n≥1 | \(\Theta(1)\) | \(\Theta(n)\) | \(\Theta(n)\) if successful position uniform; formula changes with q |
| Binary search, returning any matching key | \(\Theta(1)\) | \(\Theta(\log n)\) | \(\Theta(\log n)\) when uniformly picking among n distinct keys |
| Insertion sort | \(\Theta(n)\) | \(\Theta(n^2)\) | \(\Theta(n^2)\) if distinct-key permutations are uniform |
| Classical quicksort, linear partition | \(\Theta(n\log n)\) with balanced split | \(\Theta(n^2)\) | \(\Theta(n\log n)\) with uniform pivot or suitable permutation assumption |
| Linear-bucket hash table | \(\Theta(1)\) | \(\Theta(n)\) | \(O(1)\) expected if hash distributes well, load bounded, constant key cost |
| Append to doubling dynamic array | \(O(1)\) for non-expanding step | \(\Theta(n)\) for step copying n elements | **Amortized** \(O(1)\) per append over operation sequence, not average-case |

The table is an orientation guide, not a replacement for technical specifications. For n=0 or n=1, some operations have cost 0; asymptotic notations apply as n grows large. A different algorithm variant may have a different best case or memory cost.

**Important:** Do not infer that "best-case \(O(1)\)" for linear search means large arrays need no index; nor that "hash average \(O(1)\)" guarantees every query is fast, or "quicksort average \(O(n\log n)\)" ensures every pivot choice is balanced.

## 14. Bringing the Three Cases into System Design Decisions

### 14.1. User-List Lookup

Suppose a service needs to find a user ID in a list of n records:

- If data is unsorted and each list holds only a few dozen records, **linear scan** can be simple, maintainable, and fast enough.
- If data is sorted in an **array**, binary search has \(O(\log n)\) worst-case accesses/comparisons in the RAM model.
- If frequent key lookups are needed, a **hash table** can offer near-\(O(1)\) expectation with suitable load and hash function, at the expense of extra memory and collision handling.
- If **range or order queries** are also needed, a hash table alone does not directly provide ordered operations; search trees, B-trees, or DB indexes may be better suited.

The decision does not rest solely on the complexity of **one lookup**. If n records must first be sorted at \(O(n\log n)\) cost and only one lookup follows, total cost can exceed linear scan. If millions of lookups occur on rarely changing data, index-construction cost can be amortized across many queries.

### 14.2. Databases: Average Case of Queries

A query may use an index or scan many rows. Two queries on the same n-row table can have different costs due to:

- **Selectivity:** How many rows match the condition?
- **Key distribution:** Are values uniform or skewed toward a few groups?
- **Index structure:** B-tree, hash index, composite index, data coverage.
- **Cache:** Is data already in RAM or must it be read from storage?
- **Contention:** Are there locks, I/O waits, or other queries consuming resources?
- **Execution plan:** The optimizer may choose a different strategy based on statistics.

Thus, "DB query has Big-O \(O(\log n)\)" is usually oversimplified. Specify **query type, index, result row count, data size, and I/O cost model**. Measuring real runtimes and inspecting execution plans are necessary supplements to algorithm analysis.

### 14.3. Systems with Deadlines: Look at Worst Case and Tail Latency

A signal-processing task that must finish before a deadline may not tolerate an algorithm that occasionally runs 100 times slower despite a small expectation. In real-time environments, an upper bound on **worst-case execution time** on defined hardware and environment (WCET) is needed, accounting for scheduling, I/O, interrupts, caches, and resources.

Worst-case Big-O of **operation counts** is a starting point, not WCET itself. An \(O(n)\) algorithm can still miss deadlines if each step waits on disk or network with unbounded latency. Conversely, a \(\Theta(n\log n)\) algorithm can execute more predictably than one heavily dependent on unpredictable data and allocations.

### 14.4. Networks and Retries: Finite Expectation, Unbounded Worst Case

A service retries sending a request until it succeeds. Suppose **each attempt is independent**, with fixed success probability \(p\in(0,1]\), and each attempt has equal modeled cost. The number of attempts \(N\) follows a geometric distribution:

\[
P(N=k)=(1-p)^{k-1}p,\qquad k=1,2,\ldots
\]

and:

\[
\mathbb E[N]=\frac1p.
\]

If \(p=0.5\), the average number of attempts is 2. **Best case** is 1 attempt; yet if unlimited retries are permitted, **there is no finite bound on attempts across all runs**, because arbitrarily long consecutive failures remain possible.

This clearly illustrates the difference between **finite expectation** and **finite worst-case guarantee**. In real systems, attempts may **not be independent** and success probability is not fixed (a server may be down), so \(1/p\) must not be applied mechanically. Consider retry limits, timeouts, backoff, idempotency keys, and policies for ambiguous outcomes.

### 14.5. Time and Space Analysis Are Two Separate Criteria

If a solution is fast yet uses lots of RAM, it can trigger paging and become slower in deployment. If a solution uses little memory yet rescans data repeatedly, CPU and I/O can rise. Cost depends on the environment:

~~~text
Specification + input domain
          |
          v
Choose algorithm + data structure
          |
          v
Best / worst / average under cost model
          |
          v
Check RAM, I/O, network, concurrency, numeric limits
          |
          v
Measure real time, tail latency, throughput
          |
          v
Decide within system requirements
~~~

Do not pick an algorithm just because a cell in a Big-O table looks smallest. **Engineering value** lies in understanding which assumptions produced that cell and how far they apply.

## 15. Procedure for Analyzing Any Algorithm

When encountering a new problem, you can follow this procedure:

**Step 1 — Write a clear specification.** What are valid inputs? Are duplicates allowed, must the array be sorted, what is returned when not found?

**Step 2 — Define size.** Use n elements, \(|V|+|E|\) for graphs, bit length, or data size in bytes? When multiple parameters matter, do not force everything into one letter n.

**Step 3 — Choose a consistent metric.** Count key comparisons, iterations, writes, I/O steps, or peak memory. Do not directly compare A's comparison count with B's I/O latency.

**Step 4 — Find the most favorable input.** For fixed n, construct the minimum-cost case and prove it cannot be smaller under the model. Do not just give one favorable example without knowing if an even better case exists.

**Step 5 — Find the most adverse input.** Construct the worst case and prove an upper bound. To conclude \(\Theta(f(n))\), you need both an example achieving \(\Omega(f(n))\) and an \(O(f(n))\) upper bound.

**Step 6 — Choose a distribution for the average case.** Define probabilities of inputs or variables of interest. State conditions such as "key guaranteed in array", "uniform permutation", "uniform pivot", or "well-distributed hash".

**Step 7 — Compute expectation.** Use \(\sum p_i c_i\), conditional expectation, indicator variables, or suitable recurrences. Verify that expectation lies between best and worst when using the same metric on a deterministic algorithm.

**Step 8 — Perform asymptotic analysis.** Only after obtaining formulas, use \(O,\Omega,\Theta\) to express growth rates. Retain multiple parameters when formulas depend on them.

**Step 9 — Analyze additional resources.** Auxiliary space, stack depth, allocations, I/O operations, network messages, and data-preparation costs can change algorithm choice.

**Step 10 — Verify and report assumptions.** Use boundary tests, measure costs, compare against analysis, and report scope of applicability. If measurements diverge from theory, check the cost model, input data, and implementation bugs before assuming the math is wrong.

### 15.1. Short Analysis Template

~~~text
Algorithm:
Problem:
Preconditions:
Input size n:
Cost model:
Cost function for specific input T(x):

Best-case:
  Input achieving best:
  Formula:
  Complexity:

Worst-case:
  Input achieving worst:
  Formula:
  Complexity:

Average-case / expected:
  Source of randomness (input or algorithm):
  Distribution or probabilities:
  Expectation formula:
  Complexity:

Auxiliary space:
Environment assumptions:
Limitations and edge cases:
Supporting evidence / tests:
~~~

This template prevents omitting distributions and avoids mixing operation counts, complexity, and actual runtime.

## 16. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "Best, worst, average correspond to \(\Omega,O,\Theta\)" | Asymptotic notations do not dictate case type | Any of \(O,\Omega,\Theta\) can be used for **any** best/worst/average function |
| "Average = (best + worst) / 2" | Ignores probabilities and intermediate costs | Compute expectation according to distribution |
| "Average always means uniform distribution" | Real data is often skewed | State assumptions or estimate from data |
| "Worst-case is the input with largest n" | Best/worst must first compare on **the same n** | Fix n, then take min/max over inputs of size n |
| "Quicksort averages \(O(n\log n)\) so it is never \(n^2\)" | Expectation is not a per-run bound | Very bad pivot sequences still exist |
| "Hash lookup is \(O(1)\) in all cases" | Collisions and load can raise cost | State expectation and hash assumptions |
| "Amortized \(O(1)\) means every call is \(O(1)\)" | One array resize can copy many elements | Amortized bound applies to a sequence of operations |
| "Low average-case means low p99" | Mean does not fully describe distribution tail | Also analyze percentiles and exceedance probabilities |
| "Counting loops measures exact milliseconds" | One iteration may incur I/O, long comparisons, or waits | State cost model and measure empirically |
| "Recursive and iterative versions use the same RAM" | Recursion stack can grow with call count | Count auxiliary space and stack |
| "One bad input suffices for worst-case \(\Theta(n^2)\)" | An example only proves a lower bound | An upper bound is also needed |
| "A few tests prove average-case" | Test samples may not represent the distribution | Define distribution, sampling method, uncertainty |

## 17. Self-Practice Exercises and Solutions

### Exercise 1 — Average of Successful Linear Search

Given n=8, linear search assuming the key definitely exists and its first occurrence is uniformly distributed. Find the best, worst, and average number of comparisons.

**Answer:** Best = 1, worst = 8, average = \((8+1)/2=4.5\) comparisons. The average is not \((1+8)/2\) "by coincidence"; here the two values coincide because costs 1,2,...,8 are uniformly distributed. Changing the distribution changes the formula.

### Exercise 2 — Including Not-Found Queries

Still n=8, success probability is \(q=0.25\). When found, position is uniform; when failing, 8 comparisons occur. Compute the expectation.

**Answer:**

\[
\mathbb E[C]
=0.25\cdot4.5+0.75\cdot8
=1.125+6
=7.125.
\]

Even at the same n, the average is higher than the always-succeeding case due to the high failure probability.

### Exercise 3 — Does a Skewed Distribution Change Big-O?

In a sequence of n≥2 elements, the key always exists. 90% of queries have their first occurrence at index 0; 10% at index n-1. Compute the expectation and growth order as n becomes large.

**Answer:** \(\mathbb E[C]=0.9+0.1n\in\Theta(n)\). Fast queries make up the majority, yet a fixed 10% probability of scanning the full sequence keeps the expectation linear in n.

### Exercise 4 — Number of Inversions

An array consists of n=6 distinct keys, with input order chosen uniformly among permutations. Compute the expected number of inversions and worst-case shifts of insertion sort.

**Answer:** Expected \(6\cdot5/4=7.5\) inversions/shifts. Worst-case \(6\cdot5/2=15\) shifts when reversed. Expected inversions can be non-integer because it is an **average over many permutations**, even though every individual array has an integer inversion count.

### Exercise 5 — Randomized Quicksort

A quicksort chooses a pivot uniformly at each partition. Can we claim every run uses \(O(n\log n)\) comparisons?

**Answer:** No. For distinct keys, there is an \(O(n\log n)\) expectation guarantee over suitable random choices, yet consecutive skewed pivot sequences still produce \(\Theta(n^2)\) cost. If a per-run worst-case bound is required, a strategy with corresponding guarantees must be used or added.

### Exercise 6 — Doubling Dynamic Array

A dynamic array starts with capacity 1, empty, and has 8 elements appended; writing a new element costs 1, copying an old element also costs 1; ignore allocation cost. How many elements are copied during expansions? What is the total cost?

**Answer:** Expansions occur at 1, 2, and 4 elements; copied elements are 1, 2, 4, totaling 7. There are 8 new element writes, so total cost is 15 units. Although an expansion step costs more, the total for 8 steps remains linear. If appending continues, amortized cost per append stays \(O(1)\).

### Exercise 7 — Distinguishing Upper Bound from Tight Bound

Someone proves \(T_{\mathrm{worst}}(n)\leq 4n^2+5\) for n≥1 and concludes \(T_{\mathrm{worst}}(n)\in\Theta(n^2)\). Is the conclusion justified?

**Answer:** Not yet. The inequality only gives an upper bound \(O(n^2)\). One must also prove that for sufficiently large n, worst-case cost reaches at least \(c n^2\) for some constant \(c>0\). If worst case actually grows only like n, the \(O(n^2)\) upper bound is still true yet not tight.

### Exercise 8 — Request Retry System

Each independent request attempt succeeds with probability \(p=0.2\), retrying until success with unlimited attempts. Compute the expected attempts, best case, and worst case.

**Answer:** \(\mathbb E[N]=1/p=5\), best = 1. There is no finite worst-case bound across all attempt outcomes: failures can occur consecutively arbitrarily many times. In practice, retry caps and timeouts are needed to bound resources/delays, alongside clarifying that a remote transaction may have succeeded even if the caller received no response.

### Exercise 9 — Choosing a Data Structure

An application stores 2 million product IDs, serving many **exact-ID** queries with rare insertions/deletions. Compare linear scan, binary search on a sorted array, and a hash table. State what is still missing before claiming "hash is best".

**Hint:** Linear scan worst case \(O(n)\); binary search worst case \(O(\log n)\) with sorted array and random access; hash table has near-\(O(1)\) expected lookup under good assumptions, while worst case can grow due to collisions. One needs to know RAM, key type and hashing cost, query frequency, trustworthiness of key sources, caches, range-query needs, index-creation cost, implementation, and importance of tail latency. Data is insufficient to declare one structure universally optimal.

## 18. Summary

For a given input size n, the **best case** is the smallest cost among valid inputs; the **worst case** is the largest cost; the **average case** is the expectation under a **clearly stated distribution**. The three quantities answer three different questions and must use the same cost-counting method when compared.

Linear search shows that best case can be \(\Theta(1)\), worst case \(\Theta(n)\), and average case distribution-dependent. Binary search exploits order to reduce worst-case cost to logarithmic. Insertion sort has a linear best case yet typically quadratic average and worst cases in familiar models. Quicksort shows that **good expectation does not mean every run is good**; hash tables show the importance of distribution conditions and collisions; dynamic arrays show that **amortization is a form of analysis distinct from probabilistic averaging**.

When applying this to real programs and systems, keep three levels of reasoning separate: **cost formula in the model**, **asymptotic complexity**, and **latency/resources measured in the operating environment**. A valuable conclusion does not merely say "\(O(n)\)" or "average \(O(1)\)", but explains **over which input domain, under which distribution, using which operations, and with what limitations**. That is the foundation for choosing algorithms aligned with a system's performance, reliability, and resource needs.
