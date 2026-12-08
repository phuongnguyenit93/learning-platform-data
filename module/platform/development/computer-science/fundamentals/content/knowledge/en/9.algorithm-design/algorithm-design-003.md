# Divide and Conquer and Combining Subproblem Solutions

A dataset with one million records can be hard to handle if you try to solve everything in a single pass. Yet if you split it into smaller pieces, solve each piece, and merge the results, the problem can become easier to understand, easier to prove, and sometimes significantly faster. That is the core idea of **divide and conquer**, an algorithm design technique appearing in sorting, searching, large-integer multiplication, image processing, computational geometry, and many data-processing systems.

What matters is not just **splitting the problem**. A complete solution must answer: *By what criterion do we divide? Does each subproblem share the same nature as the original? When do we stop? How are sub-solutions combined to produce the right answer? Do divide and combine costs erase the benefit of splitting?*

Within the **Algorithm Design** chapter, this lesson focuses on three core steps: **divide – conquer – combine**. Arguments connect to logic, induction, complexity, data structures, and computer system contexts such as large-scale data processing, memory, and networking.

## 1. What Is Divide and Conquer?

**Divide and conquer** is a strategy that solves a problem by:

1. **Divide:** decomposing the input into a number of smaller subproblems.
2. **Conquer:** solving the subproblems, typically by applying the same strategy recursively; when a subproblem is small enough, solve it directly.
3. **Combine:** merging or selecting the subproblem results to obtain a solution for the original problem.

Conceptual template:

~~~text
SOLVE(problem):
    if problem is in base case:
        return direct solution

    subproblems = DIVIDE(problem)
    results = []

    for each subproblem:
        results.append(SOLVE(subproblem))

    return COMBINE(results, problem)
~~~

In practice, the **divide** step might only compute a midpoint index, or it might spend effort copying data. The **combine** step might simply return one branch's result, or it might traverse the entire input.

### 1.1. Call Tree Structure

Suppose we split an eight-element sequence into two halves at each level:

~~~text
                    [8 elements]
                    /          \
              [4 elements]    [4 elements]
               /     \          /     \
             [2]     [2]      [2]     [2]
             / \     / \      / \     / \
           [1] [1] [1] [1]  [1] [1] [1] [1]

Leaf nodes: solved directly.
Internal nodes: combine results of the two child branches.
~~~

With balanced halving, the number of **division levels** is roughly \(\log_2 n\). Yet **number of levels** is not **total work**: if each level processes a total of \(n\) elements, overall time can still be \(\Theta(n\log n)\).

### 1.2. Three Questions to Keep Distinct

| Question | Meaning | Example |
| --- | --- | --- |
| **How to divide?** | Determine which parts must be solved and what information each part receives | Split an array at its midpoint index. |
| **How to combine?** | Construct the parent problem's answer from sub-solutions per spec | Merge two sorted sequences into one sorted sequence. |
| **Is there progress?** | Is every subcall smaller and guaranteed to reach a base case? | Size \(n\) decreases toward 1. |

An algorithm that merely “calls itself” without shrinking size, or lacks a sound way to combine sub-answers, is **not yet a valid divide-and-conquer solution**.

## 2. Conditions for Applying Divide and Conquer Effectively

Not every problem benefits from splitting. Examine four properties.

### 2.1. Subproblems Preserve the Structure of the Original Problem

For example, “sort an array” splits into “sort the left half” and “sort the right half.” Both subproblems are still **sorting problems**. Similarly, counting lessons in a tree leaves each subtree as a **tree to count**.

This self-similarity lets us reuse one recursive rule instead of designing a completely different algorithm at every level.

### 2.2. Exact Base Cases Exist

Sorting an array of 0 or 1 element needs no further splitting: it is already ordered. If a recursive algorithm keeps splitting an empty array without stopping, the program will suffer a stack error.

Base cases must fit the **entire input domain**. If an algorithm computes the maximum **non-empty** subarray sum, an empty input should be rejected or separately specified—never silently treated as returning 0 if the contract forbids it.

### 2.3. A Correct Combine Step Exists

Solving both halves independently is **not always enough**. For example:

- Sorting: both halves are ordered, yet the whole sequence is **not yet** ordered; they must be merged.
- Maximum contiguous subarray sum: the best subarray may **cross the boundary** between the two halves; the crossing case must also be checked.
- Maximum element of a set: the overall answer is the larger of the two sub-answers; combining is trivial.

The combine step determines whether splitting **preserves the information needed** to recover the global answer.

### 2.4. Divide and Combine Costs Are Acceptable

If dividing or merging takes too much work per step, the algorithm can perform worse than a direct method. Divide and conquer typically pays off when:

- Subproblems are substantially smaller and solved uniformly.
- Combining is sufficiently efficient.
- Subproblems do not repeatedly recompute the exact same state.
- Copying, allocation, memory access, and network transfer costs do not outweigh the algorithmic gain.

At real-world scale, a strategy with **fewer calls but expensive merging** can run slower than a simple iterative algorithm.

## 3. Central Example: Merge Sort

Suppose we want to sort the sequence:

~~~text
[8, 3, 5, 1, 6, 2]
~~~

Instead of searching for the final spot of each element across the entire sequence, **merge sort** uses three steps:

1. Split the sequence into two nearly equal halves.
2. Recursively sort each half.
3. **Merge** the two sorted halves into one ordered sequence.

### 3.1. Trace of Splitting and Combining

~~~text
Divide:
                [8, 3, 5, 1, 6, 2]
                    /          \
              [8, 3, 5]      [1, 6, 2]
              /     \         /     \
            [8]    [3, 5]   [1]    [6, 2]
                   /   \            /   \
                 [3]   [5]        [6]   [2]

Combine (bottom-up):
                 [3] + [5]       -> [3, 5]
                 [6] + [2]       -> [2, 6]
                 [8] + [3, 5]    -> [3, 5, 8]
                 [1] + [2, 6]    -> [1, 2, 6]
          [3, 5, 8] + [1, 2, 6]  -> [1, 2, 3, 5, 6, 8]
~~~

The **subproblem** is “sort a sequence.” The **base case** is length at most 1. The **combine** step is merging two sorted sequences.

### 3.2. Merging Two Sorted Sequences

Assume `left` and `right` are both sorted non-decreasingly. Use two pointers `i` and `j`:

~~~text
MERGE(left, right):
    i = 0; j = 0
    result = []

    while i < length(left) AND j < length(right):
        if left[i] <= right[j]:
            append left[i] to result
            increment i
        else:
            append right[j] to result
            increment j

    append all remaining elements of left to result
    append all remaining elements of right to result
    return result
~~~

**Why pick the smaller element at the front of one of the two sequences?** Because each subsequence is sorted, its smallest unused element sits right at its pointer. The smaller of those two front elements is the smallest among **all remaining elements**.

Example:

~~~text
left  = [3, 5, 8]
right = [1, 2, 6]

Pick 1 (right)  -> [1]
Pick 2 (right)  -> [1, 2]
Pick 3 (left)   -> [1, 2, 3]
Pick 5 (left)   -> [1, 2, 3, 5]
Pick 6 (right)  -> [1, 2, 3, 5, 6]
Copy 8          -> [1, 2, 3, 5, 6, 8]
~~~

### 3.3. Python Implementation

~~~python
def merge(left, right):
    """Merge two non-decreasingly sorted lists into a new list."""
    i = j = 0
    result = []

    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1

    result.extend(left[i:])
    result.extend(right[j:])
    return result


def merge_sort(values):
    """Return a new sorted list without mutating values."""
    n = len(values)
    if n <= 1:
        return values.copy()

    mid = n // 2
    left_sorted = merge_sort(values[:mid])
    right_sorted = merge_sort(values[mid:])
    return merge(left_sorted, right_sorted)


assert merge_sort([]) == []
assert merge_sort([7]) == [7]
assert merge_sort([8, 3, 5, 1, 6, 2]) == [1, 2, 3, 5, 6, 8]
assert merge_sort([4, 2, 4, -1]) == [-1, 2, 4, 4]
~~~

In this example, `merge_sort` uses list slices to build subproblems and returns a **new list**. This version prioritizes readability over minimizing allocations.

### 3.4. Order Stability

A **stable** sorting algorithm preserves the relative order of elements with **equal comparison keys**. In `merge`, when two values are equal we choose **the element from the left list first** via `<=`. That preserves relative order of equal elements across every merge, assuming both halves were also stably sorted.

Example of lessons sharing the same priority:

~~~text
Before sorting:
(2, "A"), (1, "X"), (2, "B")

Stable sort by priority field:
(1, "X"), (2, "A"), (2, "B")
~~~

The `merge` code above compares elements directly, suitable for numbers and types with a proper total order. If sorting objects by a `priority` field, change the comparison to use the **key** rather than comparing whole objects. Stability is especially important in multi-key sorting.

## 4. Why Is Merge Sort Correct? Induction and Invariants

Specification: for any finite list of elements with a consistent ordering relation, the function returns a list that:

1. Is sorted **non-decreasingly**.
2. Contains **the exact same input elements with the same multiplicities**.
3. Under the chosen stable merge, preserves the relative order of equal-key elements.

Proving this requires **two levels**: is `MERGE` correct, and is `MERGE_SORT` built upon it correct?

### 4.1. Invariant of the Merge Step

Assume `left` and `right` are already sorted. Before each loop iteration of `merge`, we maintain:

- `result` is sorted non-decreasingly.
- `result` contains exactly the elements taken from the prefixes `left[:i]` and `right[:j]`.
- Every element in `result` is no larger than any **untaken** element; if both lists still have elements, the smallest untaken element sits at `left[i]` or `right[j]`.

**Initialization:** `result` is empty; all three conditions hold.

**Maintenance:** we pick the smaller front element from the two remaining parts. Because both parts are sorted, this element is no larger than any remaining untaken element. Appending it to `result` preserves sorted order and neither drops nor duplicates elements.

**Termination:** once one list is exhausted, the remainder of the other list is already sorted. Since all previously picked elements are no larger than the remaining elements, appending the tail preserves order. Every element enters the output exactly once.

Because either `i` or `j` advances on every iteration, the count of unprocessed elements shrinks. Merging terminates after finitely many steps.

### 4.2. Proving Merge Sort by Strong Induction on Length

Let \(P(n)\): “`merge_sort` returns a correctly sorted version of every list of length \(n\).”

**Base case:** for \(n=0\) or \(n=1\), the list is already sorted and `values.copy()` preserves its elements.

**Inductive step:** consider \(n\ge2\). Splitting creates two halves of lengths \(\lfloor n/2\rfloor\) and \(\lceil n/2\rceil\), both strictly less than \(n\). By the strong inductive hypothesis, both subcalls return correctly sorted lists preserving the elements of their respective halves.

By the correctness proof of `merge`, merging those two results produces a sorted list containing all elements from both halves—that is, the exact multiset of the original list. Hence \(P(n)\) holds.

**Termination:** every call with \(n>1\) creates subproblems of strictly smaller length. Length is a non-negative integer and eventually reaches 0 or 1. Thus the algorithm terminates for every finite list.

This proof shows that the **combine step is the logical bridge** between “every subproblem is correct” and “the parent problem is correct.”

## 5. Time and Memory Analysis of Merge Sort

Let \(T(n)\) be the runtime cost on an \(n\)-element sequence under the model:

- Comparing two elements and accessing an element take constant cost.
- Merging two sequences totaling \(n\) elements takes \(\Theta(n)\).
- Splitting into nearly balanced halves; creating Python slices also takes time proportional to the copied slice length.

We obtain the standard recurrence:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n),
\qquad n\ge2,
\]

with \(T(0),T(1)=\Theta(1)\).

Assuming \(n\) is a power of 2 for concise presentation:

\[
T(n)=2T(n/2)+\Theta(n).
\]

### 5.1. Counting Work Level by Level

At the top level, merging processes \(n\) elements. At the next level, two merges run on halves of size \(n/2\), still totaling roughly \(n\) work. Continuing, at every level:

\[
\text{number of subproblems}\times\text{work per subproblem}
\approx n.
\]

There are roughly \(\log_2 n\) levels with significant merge work, so:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

Crucially, **do not** conclude \(\Theta(\log n)\) merely because the call tree has depth \(\log n\). At every depth, multiple branches perform work simultaneously.

### 5.2. Auxiliary Memory and Copy Cost

For the Python version using `values[:mid]`, `values[mid:]`, and creating new result lists, peak extra memory is **\(O(n)\)** overall, accounting for live slices and result lists. Call stack depth is **\(O(\log n)\)** under balanced halving.

Merge sort implementations that reuse a single auxiliary buffer avoid creating repeated slices. Still, most array-based merge sort implementations need **\(O(n)\)** auxiliary space for merging. With linked lists and pointer relinking, memory organization can differ.

**Time \(O(n\log n)\)** does not mean **memory \(O(\log n)\)**: you must count auxiliary data used for combining, not only recursion depth.

## 6. Binary Search: When Only One Subproblem Needs Solving

Divide and conquer does not always have to solve **both halves**. If a sequence is sorted, searching for a target can eliminate half the space after a single comparison.

~~~python
def binary_search(sorted_values, target):
    lo, hi = 0, len(sorted_values)  # Interval [lo, hi)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if sorted_values[mid] < target:
            lo = mid + 1
        elif sorted_values[mid] > target:
            hi = mid
        else:
            return mid

    return -1


assert binary_search([], 3) == -1
assert binary_search([1, 3, 5, 8], 5) == 2
assert binary_search([1, 3, 5, 8], 6) == -1
~~~

In this version, **the output is the index of any occurrence**, not guaranteed to be the **first occurrence** if duplicates exist. If the specification demands the first position, use a left-boundary variant.

### 6.1. Role of the Three Steps

| Step | Binary Search |
| --- | --- |
| Divide | Compute `mid` and distinguish left/right halves. |
| Conquer | Search **the one half that can contain target**, or return immediately on match. |
| Combine | No merging of two answers needed: return the found index or not-found directly. |

For the recursive formulation, cost follows:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1),
\]

yielding \(\Theta(\log n)\) worst-case time for \(n\ge2\), assuming \(O(1)\) array access and comparison. The iterative version uses **\(O(1)\)** auxiliary memory; a typical recursive version adds **\(O(\log n)\)** stack space.

In taxonomy, some texts classify algorithms that keep only one subproblem per step as **decrease and conquer**, while others view binary search as a degenerate divide-and-conquer example. The naming distinction does not change the essence: **sortedness lets us discard the unnecessary half**.

### 6.2. The Condition Determining Correctness

If the sequence is unsorted, a middle element smaller than target does **not** prove every element to its left is smaller than target. The justification for discarding a half breaks down. Thus, the **precondition** is a mandatory part of the design, not an optional comment.

## 7. Harder Combine: Maximum Contiguous Subarray Sum

The **maximum subarray** problem asks: given a **non-empty** list of integers, find a **non-empty contiguous subarray** with the largest sum.

Example:

~~~text
Sequence:   [-2, 1, -3, 4, -1, 2, 1, -5, 4]
Chosen:                [4, -1, 2, 1]
Sum:                   4 - 1 + 2 + 1 = 6
~~~

We can split the sequence at the midpoint into a left half and a right half. The optimal subarray of the entire sequence falls into **one of three cases**:

1. Lies **entirely in the left half**.
2. Lies **entirely in the right half**.
3. **Crosses the boundary** between the two halves.

Taking only the larger answer from the two halves would miss the third case.

### 7.1. Finding the Best Crossing Subarray

Let `mid` be the first index of the right half in \([lo,hi)\). A **boundary-crossing** subarray must:

- End its left portion at index `mid-1`.
- Start its right portion at index `mid`.

Therefore, its sum is the sum of:

- A **maximum non-empty suffix** of the left half.
- A **maximum non-empty prefix** of the right half.

Scan backward from `mid-1` down to `lo` to find the maximum-sum suffix; scan forward from `mid` to `hi-1` to find the maximum-sum prefix. Adding those two yields the best crossing subarray sum.

This demonstrates **combining sub-solutions with extra information**: the best sum inside each half alone is not enough; crossing candidates must also be computed.

### 7.2. Reference Implementation

~~~python
def max_subarray_divide_conquer(values):
    """Return (max_sum, start, end) for slice [start, end).

    Precondition: values is a non-empty list of integers.
    """
    if not values:
        raise ValueError("Subarray must be non-empty")

    def solve(lo, hi):
        if hi - lo == 1:
            return (values[lo], lo, hi)

        mid = lo + (hi - lo) // 2
        best_left = solve(lo, mid)
        best_right = solve(mid, hi)

        running = 0
        left_sum = float("-inf")
        left_start = mid - 1
        for i in range(mid - 1, lo - 1, -1):
            running += values[i]
            if running > left_sum:
                left_sum = running
                left_start = i

        running = 0
        right_sum = float("-inf")
        right_end = mid + 1
        for j in range(mid, hi):
            running += values[j]
            if running > right_sum:
                right_sum = running
                right_end = j + 1

        crossing = (left_sum + right_sum, left_start, right_end)
        return max((best_left, best_right, crossing),
                   key=lambda item: item[0])

    return solve(0, len(values))


assert max_subarray_divide_conquer(
    [-2, 1, -3, 4, -1, 2, 1, -5, 4]
) == (6, 3, 7)
assert max_subarray_divide_conquer([-4, -2, -9]) == (-2, 1, 2)
assert max_subarray_divide_conquer([7]) == (7, 0, 1)
~~~

**Note on negative numbers:** when a **non-empty** subarray is required, the best subarray of an all-negative array has a negative sum. Never arbitrarily initialize a global best sum to 0 and return an empty slice.

For ties with equal sums, this implementation selects the first encountered in the order `best_left`, `best_right`, `crossing`. If a specific tie-breaker is needed—such as “shortest subarray” or “smallest start index”—specify it and adjust the comparison key.

### 7.3. Correctness Proof

Proof by induction on the length of \([lo,hi)\):

**Base case:** a segment of length 1 has exactly one non-empty subarray, so returning that single element is correct.

**Inductive step:** assume the recursive calls on the left and right halves find the best subarray in each half. Every contiguous subarray of the whole interval either lies wholly within one half or contains both `mid-1` and `mid`. The first two types are covered by the two subcalls; the last type is covered by summing the maximum left suffix and maximum right prefix. Taking the maximum over these three candidates produces the global optimum for the interval.

**Termination:** whenever length \(n>1\), both subintervals are strictly shorter; eventually length equals 1.

### 7.4. Cost and a Better Alternative

Each call spawns two subcalls of size roughly \(n/2\). Finding the left suffix and right prefix takes \(\Theta(n)\), so:

\[
T(n)=2T(n/2)+\Theta(n)=\Theta(n\log n).
\]

The function passes indices `lo,hi` without slicing; auxiliary space beyond input data is mainly the **\(O(\log n)\) recursion stack** and constant locals per frame.

However, this problem also admits **Kadane's algorithm** via linear state tracking, running in **\(O(n)\)** time and \(O(1)\) auxiliary memory for value and indices with suitable updates. Thus, this example excels at teaching **how to combine sub-answers**, without implying divide and conquer is always the fastest design for every problem.

## 8. Smart Combining to Reduce Subproblems: Karatsuba Multiplication

Combining sub-solutions does not always mean merging lists. Sometimes an **algebraic transformation in the combine step** reduces the number of recursive multiplications significantly.

For two large non-negative integers \(x,y\), choose a base \(B\ge2\) and digit split \(m\) so that:

\[
x=x_1B^m+x_0,\qquad
y=y_1B^m+y_0.
\]

Standard expansion gives:

\[
xy=x_1y_1B^{2m}+(x_1y_0+x_0y_1)B^m+x_0y_0.
\]

This appears to require **four** half-size multiplications:

\[
x_1y_1,\quad x_1y_0,\quad x_0y_1,\quad x_0y_0.
\]

**Karatsuba's idea** needs only **three** sub-multiplications:

\[
z_2=x_1y_1,\qquad z_0=x_0y_0,
\]

\[
z_s=(x_1+x_0)(y_1+y_0).
\]

Then:

\[
x_1y_0+x_0y_1=z_s-z_2-z_0.
\]

Therefore:

\[
\boxed{xy=z_2B^{2m}+(z_s-z_2-z_0)B^m+z_0.}
\]

### 8.1. Small-Number Example

Take \(B=10\), \(m=1\), \(x=12\), \(y=34\):

~~~text
x1=1, x0=2
y1=3, y0=4

z2 = 1*3 = 3
z0 = 2*4 = 8
zs = (1+2)*(3+4) = 21
middle = 21-3-8 = 10

xy = 3*100 + 10*10 + 8 = 408
~~~

### 8.2. Analysis

With \(n\) digits in the inputs and \(O(n)\) cost for additions, subtractions, and shifts/splits on \(n\)-digit numbers, Karatsuba satisfies the typical recurrence:

\[
T(n)=3T(n/2)+\Theta(n).
\]

Hence:

\[
T(n)=\Theta(n^{\log_2 3})
\approx\Theta(n^{1{,}585}).
\]

This improves asymptotically over standard grade-school digit-by-digit multiplication costing \(\Theta(n^2)\). Yet for small numbers, constant factors and call overhead make direct multiplication faster. Production big-integer libraries already implement tuned internal algorithms; never hand-roll Karatsuba and assume it beats the language's built-in multiplication.

**Design lesson:** sometimes the **combine** step does more than assemble existing outputs—it lets us **redefine the subproblems** to save work.

## 9. Recurrence Relations: Describing Divide–Conquer–Combine Cost

A common template for **balanced** subproblems is:

\[
\boxed{T(n)=aT(n/b)+f(n),}
\]

where:

- \(n\): original problem size.
- \(a\): number of recursive subcalls per step (usually constant).
- \(n/b\): approximate size of each subproblem, with \(b>1\).
- \(f(n)\): cost of **dividing, combining, and work outside the subcalls**.
- \(T(1)\): base-case cost.

When \(n\) is not divisible by \(b\), actual recurrences use floor/ceiling rounding. Asymptotic bounds generally still hold when rounding perturbations satisfy the theorem's assumptions.

### 9.1. Distinguish Value Recurrences from Runtime Recurrences

For instance, `sum(n) = n + sum(n-1)` describes the **value** of a sum. To find runtime, we write:

\[
T(n)=T(n-1)+\Theta(1).
\]

Similarly, merge sort does not “return a value” equal to \(2T(n/2)+n\). That equation describes **execution cost**, not the sorted list.

### 9.2. Recursion Tree and Per-Level Work

For:

\[
T(n)=aT(n/b)+f(n),
\]

at level \(i\) there are roughly \(a^i\) subproblems, each of size \(n/b^i\). Work **outside the subcalls** at that level is approximately:

\[
a^i f(n/b^i).
\]

Depth down to size 1 is about \(\log_b n\). Thus, to estimate total time, sum the work **across all levels**, including leaf costs.

Examples:

| Recurrence | Typical Work Pattern | Runtime |
| --- | --- | --- |
| \(T(n)=T(n/2)+\Theta(1)\) | Single branch, constant work/level | \(\Theta(\log n)\) |
| \(T(n)=2T(n/2)+\Theta(1)\) | About \(n\) nodes/leaves | \(\Theta(n)\) |
| \(T(n)=2T(n/2)+\Theta(n)\) | About \(n\) work per level | \(\Theta(n\log n)\) |
| \(T(n)=3T(n/2)+\Theta(n)\) | Leaf count grows faster than one merge level | \(\Theta(n^{\log_2 3})\) |
| \(T(n)=2T(n/2)+\Theta(n^2)\) | Root-level work dominates | \(\Theta(n^2)\) |

These results assume the recurrences accurately model the algorithm, input sizes are valid, and \(T(1)=\Theta(1)\).

## 10. The Master Theorem: A Tool for Balanced Recurrences

The **Master Theorem** solves many recurrences of the form \(T(n)=aT(n/b)+f(n)\). Set:

\[
c=\log_b a.
\]

The term \(n^c\) represents the cost scale arising from the **branching structure** of the recursion tree. Compare \(f(n)\) against \(n^c\).

### 10.1. Case 1 — Leaf Work Dominates

If there exists \(\varepsilon>0\) such that:

\[
f(n)=O(n^{c-\varepsilon}),
\]

then under standard assumptions:

\[
T(n)=\Theta(n^c).
\]

Example:

\[
T(n)=4T(n/2)+\Theta(n).
\]

Here \(c=\log_2 4=2\), while \(f(n)=\Theta(n)\) is polynomially smaller than \(n^2\). Hence \(T(n)=\Theta(n^2)\).

### 10.2. Case 2 — Work Across Levels Is Balanced

When:

\[
f(n)=\Theta(n^c),
\]

we have:

\[
T(n)=\Theta(n^c\log n).
\]

Merge sort example:

\[
T(n)=2T(n/2)+\Theta(n).
\]

With \(a=b=2\), \(c=1\), and \(f(n)=\Theta(n^1)\), it follows that:

\[
T(n)=\Theta(n\log n).
\]

A common extension: if \(f(n)=\Theta(n^c\log^k n)\) with \(k\ge0\), we obtain \(\Theta(n^c\log^{k+1} n)\) under the theorem's polylogarithmic extension.

### 10.3. Case 3 — Root-Level Work Dominates

If there exists \(\varepsilon>0\) such that:

\[
f(n)=\Omega(n^{c+\varepsilon}),
\]

and the **regularity condition** holds—for instance, there is a constant \(0<q<1\) such that \(a f(n/b)\le q f(n)\) for sufficiently large \(n\)—then:

\[
T(n)=\Theta(f(n)).
\]

Example:

\[
T(n)=2T(n/2)+\Theta(n^2)
\]

has \(c=1\), \(f(n)=\Theta(n^2)\), and \(2(n/2)^2=n^2/2\) satisfies regularity. Thus \(T(n)=\Theta(n^2)\).

### 10.4. Limits of the Master Theorem

Do not apply the Master Theorem mechanically when:

- Subproblems have **unequal or non-uniform ratios**, such as \(T(n/3)+T(2n/3)+\Theta(n)\).
- Subcall counts or split ratios **depend on \(n\)** in a non-standard way.
- \(f(n)\) falls between the theorem's cases or fails the regularity condition.
- There are **overlapping subproblems** and caching changes execution counts completely from the naive call tree.
- I/O, synchronization, or network transfer costs dominate so \(f(n)\) no longer reflects critical cost.

In those cases, use **recursion trees, substitution, induction, or another theorem**. The vital skill is not memorizing formulas, but **writing an accurate recurrence from algorithm behavior**.

## 11. Balanced Splitting and Combination Cost

Splitting a problem into two parts does not automatically yield a balanced tree.

### 11.1. Skewed Splits Can Slow an Algorithm Down

Suppose at each step an algorithm creates parts of size \(1\) and \(n-1\), plus \(\Theta(n)\) work. Then:

\[
T(n)=T(n-1)+T(1)+\Theta(n)
=T(n-1)+\Theta(n).
\]

Total cost:

\[
\Theta(n+(n-1)+\cdots+1)=\Theta(n^2).
\]

By contrast, splitting roughly in half with \(\Theta(n)\) combining usually gives \(\Theta(n\log n)\).

**Quicksort** is a prime example: after **partitioning**, the two part sizes depend on the pivot position. If splits are consistently skewed, worst-case runtime can reach \(\Theta(n^2)\). With appropriate randomized pivot selection and standard assumptions, **expected** runtime is \(\Theta(n\log n)\).

Quicksort does not need a **merge of two sorted arrays** like merge sort: positioning elements relative to the pivot happens during **partitioning**, and once both subarrays are sorted, the overall order is already in place.

### 11.2. Cost of Constructing Sub-Inputs

Two ways to split the same elements can incur different costs:

~~~python
# Easy to read, but allocates new lists
left = values[:mid]
right = values[mid:]

# Passes index bounds only, without copying elements
def solve_range(values, lo, hi):
    # Operates on [lo, hi) of the same array
    ...
~~~

Python `list` slicing copies the sliced region, spending time and memory proportional to slice length. Passing two indices transfers only small metadata, though it requires care with **interval conventions** and shared data mutation.

The trade-off depends on your goals: **readability, fewer index bugs, lower allocation, or enabling parallel execution**.

### 11.3. Combining Can Be the Bottleneck

In merge sort, every merge reads almost all elements of both halves, so combine cost is \(\Theta(n)\). In finding the maximum element, combining is just one `max` call, taking \(\Theta(1)\) once both sub-answers return.

If sub-solutions carry insufficient information, combining may force **rescanning data** or expensive recomputation. Sometimes returning a richer summary reduces work:

- Maximum subarray can simultaneously return **(total sum, best prefix, best suffix, best subarray)** so two halves combine in constant time.
- A search tree can store **subtree sizes** to answer order-statistic queries fast, at the cost of updating metadata on tree edits.

The common principle is choosing **sufficient summary information to combine**, rather than keeping every detail or omitting vital pieces.

## 12. Distinguishing Recursion, Divide and Conquer, and Dynamic Programming

These three concepts are related but not synonymous.

### 12.1. Recursion Is a Way to Express a Rule

A recursive function calls itself:

~~~python
def factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

This reduces \(n\) to \(n-1\); it is not a canonical example of splitting into **multiple independent parts**. Recursion is an implementation mechanism; divide and conquer is a design strategy that can be written recursively or iteratively / bottom-up.

### 12.2. Divide and Conquer Usually Targets Disjoint Parts

In merge sort, the two halves share no elements. We solve them separately and merge. Those subcalls do not repeatedly solve the exact same state the way naive Fibonacci does.

### 12.3. Dynamic Programming Handles Overlapping Subproblems

Consider Fibonacci:

\[
F(n)=F(n-1)+F(n-2).
\]

Called recursively directly, `F(n-2)` appears across multiple branches. The call tree has **overlapping subproblems**, recomputing the same values repeatedly:

~~~text
F(5)
├── F(4)
│   ├── F(3)
│   └── F(2)
└── F(3)   <- F(3) is computed again
~~~

**Memoization** caches computed `F(k)` values for lookup. Computing each distinct state once cuts actual subproblem evaluations from exponential down to \(O(n)\) under constant-cost addition. For very large \(n\), multi-digit integer addition cost must also be counted under bit-level analysis.

| Concept | Core Question |
| --- | --- |
| **Recursion** | How is the solution defined in terms of smaller calls? |
| **Divide and conquer** | Into which subproblems do we split, and how do we combine answers? |
| **Dynamic programming** | Which subproblem states repeat, and how do we store/reuse results? |

Never assume **every multi-branch recursion** is efficient divide and conquer. Check whether subproblems are disjoint or overlapping and compute the total work.

## 13. Divide and Conquer in Real-World Data Systems

Splitting and combining work well beyond in-RAM arrays, though the **execution environment changes the costs**.

### 13.1. External Merge Sort

When data exceeds RAM:

1. Read chunks small enough to sort in memory.
2. Sort each chunk into sorted **runs** and write them to storage.
3. Merge sorted runs into larger runs, possibly across multiple passes.
4. Obtain a final sorted sequence.

This follows the **divide – conquer – combine** spirit, yet dominant costs lie in **disk reads/writes**, pass count, and buffer sizing rather than CPU comparisons alone. Multiway merging typically uses a priority queue to pick the smallest front element across runs.

### 13.2. Distributed Statistics: Never Combine Semantics Wrongly

Suppose machines process **disjoint** data shards, each computing its sum and record count:

~~~text
Machine A: 10 records, sum = 50, mean = 5
Machine B: 100 records, sum = 900, mean = 9
~~~

If you merely take the **average of the two means**:

\[
\frac{5+9}{2}=7,
\]

you get the **wrong** result for the 110 records, because the two shards have different sizes.

To combine accurately, each sub-solution should return **(sum, count)**:

\[
(S_1,N_1)\oplus(S_2,N_2)
=(S_1+S_2,N_1+N_2).
\]

After merging:

\[
\overline x=\frac{S_1+S_2}{N_1+N_2}
=\frac{50+900}{10+100}
=\frac{950}{110}\approx8{,}636.
\]

~~~python
def combine_stats(left, right):
    sum_left, count_left = left
    sum_right, count_right = right
    return (sum_left + sum_right,
            count_left + count_right)


total, count = combine_stats((50, 10), (900, 100))
assert (total, count) == (950, 110)
assert abs(total / count - 950 / 110) < 1e-12
~~~

When shards are disjoint, cover the data completely, and contain no duplicates, combining `(sum, count)` pairs is **associative** in ideal arithmetic:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

This allows combining partials in any tree shape. However, finite floating-point numbers suffer rounding error, so summation order **can** cause minor final differences. When high precision is required, specify the numeric model or use compensated summation.

**Key takeaway:** before distributing work across machines, define **sufficient summary state to combine accurately**.

### 13.3. Splitting Data Incurs Network Cost

In a distributed system, splitting can increase:

- Cost of **shipping data partitions** to workers.
- Cost of **synchronization** and waiting for the slowest straggler.
- Cost of **retries** when a branch fails.
- Cost of **merging results**, especially if large payloads cross the network.
- Risk of duplicate/missing results under at-least-once event delivery.

Hence an algorithm with great single-machine CPU time may not deliver low end-to-end distributed latency. Account for **bandwidth, network latency, memory capacity, data consistency, and partition sizes**.

### 13.4. Databases and Query Processing

A database engine can split work by scanning partitions, computing partial aggregates, and merging them. That relies on **operator properties**:

- Sum, count: combinable via addition if partitions are disjoint.
- Average: requires keeping **sum and count**, not just per-partition averages.
- Maximum: combinable via `max`.
- Distinct / deduplication: may need key sets or equivalent structures; you cannot simply add per-partition distinct counts if values overlap across partitions.

An SQL expression may specify only the **desired output**; the query optimizer decides partitioning, index usage, and combination. Storage-layer algorithms must be evaluated on both I/O and system resources.

## 14. Divide and Conquer and Parallel Execution

Two independent subcalls can **run concurrently** on multiple threads or machines. Yet having two branches does not automatically guarantee speedup.

Distinguish:

- **Work \(W\):** total operations if all work is summed sequentially.
- **Span \(S\)** (or *critical-path length*): length of the longest dependency chain—work that cannot be shortened simply by running independent branches concurrently.
- **Processor count \(p\):** resources available to run independent tasks.

In an ideal parallel model:

\[
T_p\ge\max(W/p,S).
\]

This is a **lower bound**, not a guaranteed runtime. Task creation, allocation, data transfer, and synchronization overhead can make actual runtime much higher.

### 14.1. Tree-Based Parallel Sum Example

Split a sequence in half, sum both halves in parallel, then add the two results:

~~~text
sum([a,b,c,d,e,f,g,h])
          /                \
sum([a,b,c,d])       sum([e,f,g,h])
     /    \               /    \
sum(a,b)  sum(c,d)     sum(e,f) sum(g,h)
~~~

With enough processors, constant-time addition, and negligible partitioning overhead, **total work** is \(\Theta(n)\) while the **span** of the balanced sum tree is \(\Theta(\log n)\). Yet on one machine with small input, task-spawning overhead can make sequential summation faster.

### 14.2. Parallel Merge Sort Has a Combine Bottleneck

In basic merge sort, the two sorting branches can run in parallel, yet the final **sequential merge** takes \(\Theta(n)\). Thus, the critical path still has a linear step at the root. Improving span further requires a **parallel merge algorithm** or a different design, not just spawning threads for the two subcalls.

**Design rule:** clearly identify what is independent, what must wait, and whether the combine step itself can be parallelized.

## 15. Common Pitfalls in Divide-and-Conquer Design

| Mistake | Symptom | Consequence | Fix |
| --- | --- | --- | --- |
| **Splitting without shrinking size** | Recursing on the exact same \([lo,hi)\) | May never terminate | Prove size metric decreases on every branch. |
| **Missing base case** | Splitting empty or 1-element arrays forever | Stack overflow / infinite recursion | Define smallest inputs and direct answers clearly. |
| **Combine omits cases** | Checking only best subarray in left and right halves | Misses optimal boundary-crossing subarray | Partition all solution types before writing combine. |
| **Wrong merge rule** | Picking larger element first when building ascending output | Unsorted result | Prove merge invariant and test duplicates/boundaries. |
| **Overly skewed splits** | One branch size \(n-1\), other size 1 | Deep tree and \(\Theta(n^2)\) time | Choose a balanced partitioning strategy and analyze worst case. |
| **Confusing depth with total work** | Tree depth \(\log n\) claimed as \(O(\log n)\) runtime | Ignores work across all branches | Sum work per level or solve the recurrence. |
| **Ignoring slice copy costs** | Slicing every call while counting divide cost as 0 | Underestimates time/memory | Count partitioning, allocation, merging, and stack costs. |
| **Recomputing identical states** | Naive recursive Fibonacci | Exponential call-tree blowup | Consider memoization or dynamic programming. |
| **Semantically invalid combining** | Averaging averages of unequal-sized shards | Wrong statistics | Return sufficient summaries, e.g. `(sum, count)`. |
| **Unspecified tie-breaking** | Two equal maximum subarrays exist | Different implementations return different slices | Specify selection rules when multiple answers are valid. |
| **Assuming parallelism is always faster** | Spawning thousands of tiny tasks | High scheduling/sync overhead | Set a sequential threshold and benchmark empirically. |
| **Ignoring data consistency** | Branches mutate shared state concurrently | Race conditions and non-determinism | Use disjoint partitions, controlled combining, and synchronization when needed. |

### 15.1. Example of a Partitioning Bug

In a recursive algorithm on half-open intervals \([lo,hi)\), if `mid=lo+(hi-lo)//2` and \(hi-lo=1\), recursing on \([lo,mid)\) and \([mid,hi)\) yields one empty half and one half of **length 1—identical to the input**. Without a base case for \(n\le1\), one branch never shrinks.

**Fix:** place the base case before splitting and prove every recursive call receives a **strictly smaller** size.

### 15.2. When to Stop Dividing Early?

Production sorting libraries often switch to a simpler method on tiny segments, such as insertion sort, because recursion overhead and auxiliary allocations outweigh benefits at small sizes.

The switching threshold is a **measurement-driven design choice**, not a universal constant across all languages, CPUs, data types, and environments.

## 16. Checklist for Designing a Divide-and-Conquer Solution

When facing a new problem, follow these steps in order:

**Step 1 — Specification.** Define inputs, outputs, preconditions, no-solution cases, and tie-breaking rules.

**Step 2 — Splitting strategy.** Does each piece have the same problem type? Are pieces balanced? Is there overlap or shared data?

**Step 3 — Base cases.** How are empty, single-element, or threshold-sized inputs handled directly?

**Step 4 — Subproblem return shape.** Is a single value enough to combine? Do we also need boundaries, total sum, prefix, suffix, or count?

**Step 5 — Prove the combine step.** Classify **every** possible solution form for the parent problem, then show the combine function covers all of them.

**Step 6 — Prove termination.** Identify a non-negative metric that strictly decreases on every branch, such as segment length \(n\), subtree node count, or search space size.

**Step 7 — Build the recurrence.** Write subproblem count, subproblem sizes, and non-recursive work. Distinguish disjoint work from memoized state reuse.

**Step 8 — Analyze memory and system costs.** Include stack frames, slices/copies, merge buffers, I/O, network transfer, and synchronization where relevant.

**Step 9 — Test and compare.** Test small, empty, duplicate, boundary, skewed, all-negative, and edge inputs; cross-check against a simple reference solution.

**Step 10 — Benchmark in context.** After verifying correctness, compare performance on representative data and environments. Never assume divide and conquer beats every alternative.

## 17. Practice Exercises with Analytical Solutions

### Exercise 1 — Identify the Three Steps in Merge Sort

**Prompt:** For `[9, 1, 7, 2]`, describe divide, conquer, and combine.

**Solution guide:** divide into `[9,1]` and `[7,2]`; continue down to single elements; merge into `[1,9]` and `[2,7]`; finally merge into `[1,2,7,9]`. Sorting both halves **without merging** leaves the full list unsorted.

### Exercise 2 — Why Does Merging Need Two Pointers?

**Prompt:** Two sorted lists `[1,4,8]` and `[2,4,9]` are given. Give the merged result and explain how stability is maintained.

**Solution guide:** result `[1,2,4,4,8,9]`. Keep a pointer at the smallest unused element of each list, picking the smaller element. On equal keys, take from the **left list first** to preserve relative order of equal-key items.

### Exercise 3 — Recursion Tree

**Prompt:** Given \(T(n)=2T(n/2)+\Theta(1)\), \(T(1)=\Theta(1)\), with \(n\) a power of 2. What is the cost?

**Solution guide:** there are about \(n\) leaves, each node pays constant cost, and total nodes equal \(2n-1\). Hence \(T(n)=\Theta(n)\), **not** \(\Theta(\log n)\) despite the tree depth being \(\log_2 n\).

### Exercise 4 — One Branch vs. Two Branches

**Prompt:** Compare \(T_1(n)=T_1(n/2)+\Theta(1)\) and \(T_2(n)=2T_2(n/2)+\Theta(1)\).

**Solution guide:** \(T_1(n)=\Theta(\log n)\) because it follows only **one branch**; \(T_2(n)=\Theta(n)\) because it solves **two branches**, making the total tree node count grow as \(n\). The number of branches solved changes runtime even when subproblem size halves in both.

### Exercise 5 — Optimal Subarray Crossing the Boundary

**Prompt:** For `[4,-1,2,-3]`, split in the middle into `[4,-1]` and `[2,-3]`. Can we simply take the better answer from each half?

**Solution guide:** no. The left half's best subarray is `[4]` with sum 4; the right half's is `[2]` with sum 2. Yet `[4,-1,2]` **crosses the boundary** with sum 5, beating both. We must compute the best left suffix and best right prefix.

### Exercise 6 — Compute Karatsuba's Complexity

**Prompt:** Solve \(T(n)=3T(n/2)+\Theta(n)\) and compare with \(\Theta(n^2)\).

**Solution guide:** \(a=3,b=2,c=\log_2 3\approx1{,}585\). Because \(f(n)=\Theta(n)\) is polynomially smaller than \(n^c\), \(T(n)=\Theta(n^c)\), growing asymptotically slower than \(n^2\). This does not guarantee it is faster on every small input.

### Exercise 7 — Combining Means of Two Groups

**Prompt:** Group A has 2 values averaging 10; group B has 8 values averaging 5. What is the overall mean? Why can't we compute \((10+5)/2\)?

**Solution guide:** A's sum is 20, B's sum is 40, total sum 60 across 10 values, so the overall mean is **6**. Averaging the two means gives 7.5, **wrong** because group sizes differ. Combine **(sum, count)** pairs and divide at the end.

### Exercise 8 — Skewed Splits

**Prompt:** An algorithm splits \(n\) elements into 1 element and \(n-1\) elements, spending \(\Theta(n)\) extra work per step. Estimate the runtime.

**Solution guide:** \(T(n)=T(n-1)+\Theta(n)\); summing \(n+(n-1)+\cdots+1\) yields \(\Theta(n^2)\). Splitting **does not guarantee** speed if the call tree is badly skewed.

### Exercise 9 — Choosing a Design for Large Data

**Prompt:** A 100 GB dataset must be sorted, but RAM only holds a small fraction at a time. Should we load everything into RAM to run in-memory merge sort?

**Solution guide:** unsuitable for the memory constraint. Instead create sorted runs on disk and perform **external merge sort**. Analysis must consider disk I/O passes and buffer sizes, not just comparisons.

### Exercise 10 — Proving a Combine Step

**Prompt:** A binary tree stores a value at each node. A recursive function finds the maximum in the left and right subtrees and returns the maximum among three values: root, left, right. What must be proved?

**Solution guide:** base case is a leaf node returning its own value. For internal nodes, assume each subtree's maximum is correct; every node in the tree is either the root or in one of the two subtrees, so taking `max` over the three covers all cases. If subtrees can be empty, define how empty branches are skipped or use an appropriate identity element; never arbitrarily use 0 when all values may be negative.

## 18. Summary Reference Frame

~~~text
DIVIDE AND CONQUER
    |
    +--> DIVIDE: Which subproblems do we split into?
    |        Does size shrink? Balanced? Any copying?
    |
    +--> CONQUER: How is each subproblem solved?
    |        Base case? Recursion? Overlapping states?
    |
    +--> COMBINE: Which answers merge to solve the parent?
    |        Are crossing cases handled?
    |        Is summary data sufficient?
    |
    +--> VERIFY: Base case sound? Induction sound? Terminates?
    |
    +--> ANALYZE: T(n), memory, I/O, network, parallelism?
    |
    +--> TEST: Boundaries, duplicates, skew, negatives, errors?
~~~

**Conclusion:** Divide and conquer is not “chop up a problem and hope each piece works out.” It is a structured design: **define valid subproblems, solve them with guaranteed progress, and combine their results to ensure global correctness**. Merge sort highlights the power of merging; binary search shows that one branch can sometimes be pruned; maximum subarray shows why boundary-crossing cases matter; Karatsuba shows algebraic combining can cut subproblem counts.

Paired with **inductive proofs, invariants, complexity recurrences, and memory accounting**, divide and conquer becomes a foundational tool for building verifiable algorithms. Applied to **operating systems, networks, and databases**, engineers must also factor in partitioning, synchronization, and merge overhead; the ultimate goal remains **correct results within resource budgets suited to real-world constraints**.
