# Loop Invariants: Initialization, Maintenance, and Conclusion

> **Chapter:** Program Correctness  
> **Scope:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting how programs operate across operating systems, networks, databases, and practical problems.

When looking at a loop, we often test a few examples and conclude: “The program returns the right result”. Yet a loop may run **millions of times**, stop at the wrong moment, skip the last element, loop infinitely, or silently corrupt an intermediate result. How do we explain **why an algorithm works for all inputs satisfying its assumptions**, not just for test data?

A key tool is the **loop invariant**: a proposition describing what always holds at a **specific point in each loop iteration**, usually right before checking the loop condition. Proving correctness with an invariant consists of three tightly linked steps: **initialization → maintenance → conclusion**. An invariant bridges what we know before running with what must be guaranteed after finishing. To prove the loop **definitely terminates**, we also need a progress argument or a **loop variant / ranking function**.

This lesson builds that reasoning from simple examples to binary search, sorting, and Euclid's algorithm; it also highlights the boundaries between mathematical proof, code testing, and runtime correctness in real environments.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **specification**, **precondition**, **postcondition**, **invariant**, and **termination condition**.
2. State accurately the three proof obligations: invariant holds before the loop, is preserved across the loop body, and together with the exit condition implies the result.
3. Distinguish **partial correctness** from **total correctness**.
4. Write and prove invariants for summation, finding maximum, linear search, binary search, selection sort, and Euclid's algorithm.
5. Use a **non-negative, strictly decreasing variant function** to prove loop termination.
6. Detect off-by-one bugs, overly weak invariants, wrong observation points, missing empty-data handling, and implicit assumptions about numeric types.
7. Use invariants to design algorithms, inspect code, and analyze risks when state mutates via I/O or concurrent processes.

## 2. What Is a Loop Invariant?

### 2.1. A Proposition About Program State

Suppose a program traverses list `a` of `n` elements and uses variable `i` to count how many elements have been processed. The proposition

\[
0\le i\le n
\]

can be part of an invariant. Yet if the goal is computing a sum, knowing only the bounds of `i` **is not enough** to conclude the result variable holds the exact sum. A more useful invariant is:

\[
0\le i\le n
\quad\land\quad
\texttt{total}=\sum_{k=0}^{i-1}a_k.
\]

It states: **exactly i elements have been processed and `total` equals the sum of the first i elements**. When i = 0, the sum over an empty index set is 0 by convention; when i = n, the sum is the answer for the whole list.

An invariant must be evaluated at a **specific point**. In this lesson, unless stated otherwise, “invariant holds at the top of the loop” means right **before each condition check**. An invariant may **temporarily fail to hold in the middle of the loop body** if statements must execute in sequence to restore it before the next check.

### 2.2. Three Steps: Initialization, Maintenance, Conclusion

Given an idealized loop:

~~~text
precondition P
initialize state
while B:
    body S
postcondition Q
~~~

Let **I** be the invariant, **B** the loop continuation condition:

1. **Initialization:** after initialization, before the first check of B, **I holds**.
2. **Maintenance:** assuming **I holds and B holds** before running body S; after S completes normally, **I still holds** for the next check.
3. **Conclusion:** when the loop terminates normally, **I holds and B is false**; from these two facts **Q** must follow, i.e., the result per specification.

~~~mermaid
flowchart TD
    A["Input satisfies P"] --> C["Initialize"]
    C --> D["Prove I holds"]
    D --> E{"Condition B?"}
    E -->|"True"| F["Execute body S"]
    F --> G["Prove I is maintained"]
    G --> E
    E -->|"False"| H["I and NOT B"]
    H --> K["Deduce postcondition Q"]
~~~

**Important:** step 3 says what is deduced *if the loop terminates normally*. Those three obligations alone **do not prove the loop definitely halts**; termination proof requires an independent argument.

### 2.3. Invariant Differs from Loop Condition

| Concept | Question answered | Summation example |
| --- | --- | --- |
| Precondition **P** | What is assumed about data before running? | `a` is a finite list of integers |
| Loop condition **B** | When does the body keep executing? | `i < n` |
| Invariant **I** | What always holds at the start of each iteration? | `total == sum(a[:i])`, `0 <= i <= n` |
| Postcondition **Q** | What must be guaranteed upon completion? | `total == sum(a)` |
| Variant function **V** | Why is the iteration count finite? | `n - i` decreases toward 0 |

The loop condition is **not** an invariant: in `while i < n`, `i < n` becomes **false upon exit**; conversely, the invariant must still hold at the top of the loop during the final check. A property true only after exit is not an invariant if it does not hold before and during looping.

## 3. Proof Language: Hoare Triples and Two Levels of Correctness

### 3.1. Expressing in Program Logic

A **Hoare triple** has the form:

\[
\{P\}\;C\;\{Q\}.
\]

Meaning under **partial correctness**: if execution of statement/program C **starts in a state satisfying P** and **terminates normally**, then the final state satisfies Q. It does not by itself promise C always terminates.

For loop `while B: S`, the proof rule is typically expressed as:

\[
\{I\land B\}\;S\;\{I\}
\quad\Longrightarrow\quad
\{I\}\;\texttt{while B do S}\;\{I\land\neg B\}.
\]

Additionally, one must prove initialization establishes I, and:

\[
I\land\neg B\Longrightarrow Q.
\]

If C contains `break`, `return`, `throw`, or abnormal exit paths, conditions must be added for **those exits**; one must not mechanically apply \(\neg B\) to a loop exited via `break`.

### 3.2. Partial Correctness and Total Correctness

Two conclusions differ in strength:

- **Partial correctness:** if the program terminates normally, the result is right.
- **Total correctness:** for every input satisfying the precondition, the program **terminates** and returns the right result.

Example:

~~~python
def wait_forever() -> int:
    while True:
        pass
    return 42
~~~

There is no normal termination path on any input. A claim like “if the function returns, the return value is 42” may hold vacuously, yet **does not prove the function is useful or halts**. Total correctness requires proving **liveness/termination** separately.

### 3.3. Conditions Needed for Reasoning to Apply to Real Programs

A mathematical proof may assume:

- Integer additions do not overflow and follow defined semantics.
- The list stays unchanged during traversal; only the program under study modifies relevant state.
- Index accesses are valid; operations terminate and throw no unexpected exceptions.
- No hardware failures, no mid-execution OS termination.

When translating to an implementation, those assumptions must be **met or handled**. For instance, Python has arbitrary-precision integers bounded by memory, whereas 32-bit integers in some environments can overflow. A loop proven right on mathematical integers **does not automatically guarantee** equivalence if the program runs with different overflow rules.

## 4. Foundational Example: Summing a List

### 4.1. Specification and Algorithm

**Input:** list `a` of n integers, n may be 0.  
**Output:** sum of values in the list; sum of an empty list is 0 by convention.

~~~python
def sum_loop(a: list[int]) -> int:
    n = len(a)
    i = 0
    total = 0

    while i < n:
        total += a[i]
        i += 1

    return total


assert sum_loop([]) == 0
assert sum_loop([4]) == 4
assert sum_loop([3, -2, 7]) == 8
~~~

### 4.2. Invariant to Prove

Choose:

\[
I:\quad 0\le i\le n
\quad\land\quad
\texttt{total}=\sum_{k=0}^{i-1}a_k.
\]

This invariant contains both **index bounds** and the **meaning of `total`**. Writing only “`total` is an integer” would still hold yet be **too weak** to deduce the final sum.

### 4.3. Initialization

Before the first check of `i < n`:

- `i = 0`; for n ≥ 0, we have \(0\le i\le n\).
- `total = 0`; the sum of **zero elements** is 0.

Thus I holds. This also covers `a = []` with n = 0: the loop runs zero times, yet the invariant already holds from the start.

### 4.4. Maintenance

Suppose I holds at the top of an iteration and `i < n` holds. Then `a[i]` is a valid element. Loop body:

~~~python
total += a[i]
i += 1
~~~

Denote old values by \(i_{\mathrm{old}}\) and \(\texttt{total}_{\mathrm{old}}\). After the first statement:

\[
\texttt{total}_{\mathrm{new}}
=\texttt{total}_{\mathrm{old}}+a_{i_{\mathrm{old}}}
=\sum_{k=0}^{i_{\mathrm{old}}} a_k.
\]

After incrementing i, \(\;i_{\mathrm{new}}=i_{\mathrm{old}}+1\). Since \(i_{\mathrm{old}}<n\), we have \(i_{\mathrm{new}}\le n\). The new sum equals the sum of the **first i_new elements**, so I is restored before the next iteration.

Statement order matters: incrementing i first and then reading `a[i]` without adjusting formulas can skip `a[0]` and read out of bounds at the end.

### 4.5. Conclusion

Upon exiting because `i < n` is false, we have \(i\ge n\). Combined with invariant \(i\le n\), we deduce **i = n**. Substituting into the invariant:

\[
\texttt{total}=\sum_{k=0}^{n-1}a_k,
\]

which equals the required sum. This is **deduction from I and the negated loop condition**, not guessing from “the program finished running through”.

### 4.6. Proving the Loop Halts

Set \(V=n-i\). While the loop condition holds, \(V\) is a positive integer. Each body execution increments i by exactly 1, so \(V\) decreases by exactly 1. A sequence of non-negative integers **cannot strictly decrease infinitely many times**. Hence the loop halts after exactly n body executions (0 times if n = 0).

Combining **partial correctness + termination**, we get **total correctness** under the stated assumptions.

### 4.7. Tracing an Input

With `a = [3, -2, 7]`:

| Point before condition check | i | total | `a[:i]` | Prefix sum | `i < 3` |
| --- | ---: | ---: | --- | ---: | --- |
| Initial | 0 | 0 | `[]` | 0 | True |
| After iteration 1 | 1 | 3 | `[3]` | 3 | True |
| After iteration 2 | 2 | 1 | `[3, -2]` | 1 | True |
| After iteration 3 | 3 | 8 | `[3, -2, 7]` | 8 | False |

Each row checks I at the **same point in control flow**. A trace table helps catch implementation bugs; the proof above guarantees the result for **every finite list of integers**, not just the three tested elements.

## 5. Example: Finding Maximum Without Skipping Empty Data

### 5.1. Specification and Precondition Choice

Problem: given a finite **non-empty** list of integers, return the maximum value. An empty set **has no maximum element**, so an explicit policy must be chosen: reject empty lists with `ValueError` or return another result type such as `None`. The illustration below raises an error.

~~~python
def maximum_loop(a: list[int]) -> int:
    if not a:
        raise ValueError("List must be non-empty")

    n = len(a)
    best = a[0]
    i = 1

    while i < n:
        if a[i] > best:
            best = a[i]
        i += 1

    return best


assert maximum_loop([-8]) == -8
assert maximum_loop([-7, -3, -12]) == -3
assert maximum_loop([5, 2, 5, 1]) == 5
~~~

### 5.2. Invariant Meaning “Already Processed”

Choose:

\[
I:\quad 1\le i\le n
\quad\land\quad
\texttt{best}=\max(a_0,\ldots,a_{i-1}).
\]

**Initialization:** when `i = 1`, `best = a[0]` is indeed the maximum of the one-element prefix. Precondition \(n\ge1\) ensures accessing `a[0]` is valid.

**Maintenance:** assume `best` is the max among the first i processed elements. New element `a[i]` is either greater than `best` and replaces it, or not greater and leaves it unchanged; in both cases, `best` is the maximum of the **first i + 1 elements**. After incrementing i, the invariant is preserved.

**Conclusion:** at exit, `i >= n` and the invariant gives `i <= n`, so i = n; `best` is the maximum of the entire list.

**Termination:** variant \(n-i\) is a non-negative integer and decreases each iteration. The problem uses ordinary ordering on **integers**. If inputs allow `NaN`, arguments like “every element is either greater or not greater” must be revisited regarding **what max means on domains with NaN**; one should not blindly copy integer specifications to floats containing NaN.

### 5.3. Why Initializing `best = 0` Is Wrong

A familiar bug:

~~~python
best = 0
for item in a:
    if item > best:
        best = item
~~~

With `a = [-7, -3, -12]`, the code returns 0, even though **0 is not in the list** and the maximum must be -3. The invariant “best equals max of examined elements” **fails right at initialization** if `best = 0` with zero elements examined. Initializing with `a[0]` after confirming n ≥ 1 avoids the hidden assumption that all data is non-negative.

## 6. Example: Linear Search and Exclusion Invariants

### 6.1. Specification

Given integer list `a` and value `target`; return the **first occurrence index** of target or `None` if absent. This differs from “return any index” because we must prove **no earlier position exists**.

~~~python
def first_index_linear(a: list[int], target: int) -> int | None:
    i = 0
    n = len(a)

    while i < n and a[i] != target:
        i += 1

    return i if i < n else None


assert first_index_linear([], 4) is None
assert first_index_linear([2, 5, 2], 2) == 0
assert first_index_linear([2, 5, 2], 5) == 1
assert first_index_linear([2, 5, 2], 9) is None
~~~

### 6.2. Invariant “All Positions Before i Are Not the Answer”

\[
I:\quad 0\le i\le n
\quad\land\quad
\forall k\in\{0,\ldots,i-1\},\ a_k\ne\texttt{target}.
\]

**Initialization:** i = 0, no index is smaller than i, so “every element before i differs from target” holds vacuously over the empty set.

**Maintenance:** upon entering the loop body, `i < n and a[i] != target` holds. Hence the i-th element **is not target**; incrementing i by 1 extends the excluded set of positions while preserving the invariant.

**Conclusion:** upon exit, the loop continuation condition is false. There are two cases:

- **i = n:** every valid index has been excluded by the invariant, so no element equals target; return `None`.
- **i < n:** since i < n, `a[i] != target` must be false, i.e., `a[i] == target`. The invariant says no position k < i equals target; thus i is the **first occurrence**.

**Termination:** each body execution increments i by 1 without exceeding n, so \(n-i\) decreases. This is an example of an **“all candidates before pointer are excluded”** invariant. This idea also appears in data filtering, log scanning, and many two-pointer algorithms.

### 6.3. Role of Short-Circuit Evaluation

In Python, `and` evaluates left to right and **short-circuits**. Thus when `i == n`, `a[i] != target` **is not evaluated**, avoiding out-of-bounds access. If reversed to:

~~~python
# Wrong for empty lists or when i == n.
# while a[i] != target and i < n:
#     i += 1
~~~

the program can raise `IndexError` before checking bounds. In two-valued propositional logic, conjunction operands commute without changing truth tables; in code with **an access valid only when i < n**, evaluation order is part of correctness.

## 7. Core Example: Binary Search with Half-Open Intervals

### 7.1. Defining the Lower Bound Problem

Given integer list `a` sorted in **non-decreasing** order:

\[
a_0\le a_1\le\cdots\le a_{n-1}.
\]

For an integer `x`, find the **smallest index p such that `a[p] >= x`**. If every element is smaller than x, return **n**. The answer lies in \([0,n]\) and is also called **lower bound**.

Examples:

| a | x | p | Reason |
| --- | ---: | ---: | --- |
| `[]` | 7 | 0 | No elements; insertion position is 0 |
| `[1,2,2,4,7]` | 2 | 1 | First element ≥ 2 is at index 1 |
| `[1,2,2,4,7]` | 3 | 3 | First element ≥ 3 is 4 |
| `[1,2,2,4,7]` | 10 | 5 | All elements smaller than 10 |
| `[1,2,2,4,7]` | -5 | 0 | First element is already ≥ -5 |

### 7.2. Implementation with Bounds [lo, hi)

~~~python
def lower_bound(a: list[int], x: int) -> int:
    # Precondition: a is sorted non-decreasingly.
    lo = 0
    hi = len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo


assert lower_bound([], 7) == 0
assert lower_bound([1, 2, 2, 4, 7], 2) == 1
assert lower_bound([1, 2, 2, 4, 7], 3) == 3
assert lower_bound([1, 2, 2, 4, 7], 10) == 5
assert lower_bound([1, 2, 2, 4, 7], -5) == 0
~~~

Interval `[lo, hi)` is **half-open**: includes lo but excludes hi. `hi = n` is valid even though `a[n]` does not exist; the program **never accesses `a[hi]`**. When `lo < hi`, midpoint calculation `mid` guarantees `lo <= mid < hi`, so accessing `a[mid]` is valid.

### 7.3. An Invariant Strong Enough to Prove the Answer

Choose:

\[
\begin{aligned}
I:\quad &0\le lo\le hi\le n,\\
&\forall k<lo,\quad a_k<x,\\
&\forall k\ge hi\text{ with }k<n,\quad a_k\ge x.
\end{aligned}
\]

In words: **every position left of lo is strictly too small**, **every position from hi onward is large enough**, and **only positions in [lo, hi) remain to be considered**.

**Initialization:** `lo=0`, `hi=n`, so both excluded regions are empty; both quantified propositions hold. We have \(0\le lo\le hi\le n\).

**Maintenance:** assume I holds and `lo < hi`; set `mid=lo+(hi-lo)//2`.

- If `a[mid] < x`: since the array is non-decreasing, all positions \(k\le mid\) also satisfy `a[k] < x`. Setting `lo = mid + 1` expands the left region known to be small; the right region is unchanged.
- If `a[mid] >= x`: since the array is non-decreasing, all positions \(k\ge mid\) satisfy `a[k] >= x`. Setting `hi = mid` expands the right region known to be large enough; the left region is unchanged.

Both branches preserve \(0\le lo\le hi\le n\) and known conditions. Hence I is preserved.

**Conclusion:** when `lo < hi` is false, I implies **lo = hi = p**. The invariant states all positions `k < p` have `a[k] < x`, and all positions `k >= p` (if any) have `a[k] >= x`. Thus p is the **first position satisfying `>= x`**, or n if none exists.

**Termination:** choose variant \(V=hi-lo\), a non-negative integer. When `lo < hi`, we have `lo <= mid < hi`. The first branch moves lo to `mid+1` (increasing by at least 1); the second moves hi to `mid` (decreasing by at least 1). Hence V strictly decreases each iteration; the algorithm halts. Interval size shrinks by roughly at least half each iteration, so time is \(O(\log(n+1))\) and auxiliary memory is \(O(1)\) under a constant-cost integer operation model.

### 7.4. Tracing with Duplicate Elements

With `a=[1,2,2,4,7]`, `x=2`:

| Loop start | lo | hi | mid | a[mid] | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 5 | 2 | 2 | `hi=2` |
| 2 | 0 | 2 | 1 | 2 | `hi=1` |
| 3 | 0 | 1 | 0 | 1 | `lo=1` |
| Exit | 1 | 1 | — | — | Return 1 |

Using `a[mid] <= x` instead of `a[mid] < x` would find the first position **greater than x** (*upper bound*), no longer lower bound; with multiple 2s, the two results differ.

### 7.5. Sorted Precondition Is Mandatory

For an unsorted array, the reasoning “a[mid] < x implies all elements to the left are < x” is false. Code may still halt and return an index, yet that index is **not guaranteed** to be the lower bound.

**An invariant is proven only under its precondition.** When writing public functions, ensure data is sorted per comparison rules, or validate input/handle errors per policy; do not treat a comment saying “already sorted” as proof that data actually satisfies it.

## 8. Nested Loops: Proving Selection Sort

### 8.1. Specification and Algorithm

Given integer list `a`, produce a **new list** containing the same values (including occurrence counts), sorted **non-decreasingly**. For example, `[4,1,3,1]` becomes `[1,1,3,4]`.

~~~python
def selection_sort(values: list[int]) -> list[int]:
    a = values.copy()
    n = len(a)

    for i in range(n):
        min_index = i
        for j in range(i + 1, n):
            if a[j] < a[min_index]:
                min_index = j

        a[i], a[min_index] = a[min_index], a[i]

    return a


assert selection_sort([]) == []
assert selection_sort([9]) == [9]
assert selection_sort([4, 1, 3, 1]) == [1, 1, 3, 4]
assert selection_sort([-1, 3, -1]) == [-1, -1, 3]
~~~

To prove “properly sorted”, two **independent** properties are needed:

1. **Order:** \(a_0\le a_1\le\cdots\le a_{n-1}\).
2. **Data preservation:** the output list is a **multiset permutation** of the input: each value appears the exact same number of times.

Seeing an ascending sequence alone is not enough. An algorithm always returning `[0,0,0]` produces sorted output yet **does not preserve data**. In selection sort, swapping automatically preserves the multiset of values, so the rest of the proof focuses on order.

### 8.2. Outer Loop Invariant

At the top of the outer loop with index i, choose:

> **I_outer:** slice `a[0:i]` consists of the **i smallest elements of the input multiset**, sorted non-decreasingly; every value in the prefix is no greater than any value in suffix `a[i:n]`. Furthermore, the entire `a` is always a permutation of the input.

Briefly: **the prefix of length i is placed in its final right positions**.

**Initialization:** i = 0, prefix is empty; all conditions on “elements in the prefix” hold vacuously. `a = values.copy()` preserves the input multiset.

**Maintenance:** assume the first i elements are already right. The inner loop finds the **smallest element of suffix** `a[i:n]` and swaps it with `a[i]`. Since all elements fixed in the prefix are no greater than suffix elements, placing the suffix minimum at position i extends the sorted prefix to i+1 elements. Swapping neither adds nor removes values. Thus I_outer holds for the next iteration.

**Conclusion:** when the outer loop completes `n` iterations over `range(n)`, prefix `a[0:n]` is the entire array, sorted and preserving the data multiset.

Here `for i in range(n)` has a finite iteration count so it terminates. Note that the **outer invariant is evaluated at the start of each iteration and right after the last iteration**; it does not necessarily hold mid-swap inside the loop body.

### 8.3. Inner Loop Invariant

At the top of the inner loop with index j (\(i+1\le j\le n\)):

\[
I_{\mathrm{inner}}:
\quad i\le\texttt{min\_index}<j\le n
\]

and `a[min_index]` is the **minimum value** in slice `a[i:j]`. If equal minimum values exist, `min_index` need only point to **one position** achieving the minimum.

**Initialization:** before starting, j = i+1 and `min_index = i`. Slice `a[i:i+1]` has only one element, so the element at i is the minimum.

**Maintenance:** upon examining new element `a[j]`, if smaller than `a[min_index]`, update `min_index=j`; otherwise keep unchanged. In both cases, the selected index points to the minimum value in `a[i:j+1]`.

**Conclusion:** when j = n, `min_index` points to the minimum element of the entire suffix `a[i:n]`, exactly what the outer loop needs.

**Termination:** for each i, the inner loop examines exactly n−i−1 elements; the outer loop runs n iterations. Total comparisons:

\[
\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Extra memory beyond the input copy is \(O(1)\); including `a=values.copy()`, extra memory relative to input is **\(O(n)\)**. Selection sort itself can operate in place without copying. For elements with **equal keys yet different auxiliary data**, swap-based selection sort is **not necessarily stable**; stability is a separate requirement beyond “sorted”.

### 8.4. Combining the Two Proofs

~~~mermaid
flowchart TD
    A["Outer loop start: prefix a[:i] is right"] --> B["min_index = i"]
    B --> C["Inner loop finds min of a[i:n]"]
    C --> D["Swap a[i] with remaining minimum element"]
    D --> E["Next outer loop start: a[:i+1] is right"]
    E --> F{"Processed all n positions?"}
    F -->|"No"| A
    F -->|"Yes"| G["Entire list ordered and multiset preserved"]
~~~

The **inner loop** proof explains why the chosen element is the minimum of the suffix; the **outer loop** proof explains why placing it at position i fixes one more part of the answer. Proving only the outer loop while omitting whether `min_index` is selected rightly leaves a gap in the argument.

## 9. Example: Euclid's Algorithm and Quantity-Preserving Invariants

### 9.1. Problem and Source Code

Given two **non-negative** integers a and b, not both 0, find the **greatest common divisor** \(\gcd(a,b)\). Euclid's algorithm relies on the identity:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\quad b>0.
\]

~~~python
def gcd_euclid(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Requires non-negative integers, not both 0")

    while b != 0:
        a, b = b, a % b

    return a


assert gcd_euclid(18, 12) == 6
assert gcd_euclid(0, 7) == 7
assert gcd_euclid(7, 0) == 7
assert gcd_euclid(1071, 462) == 21
~~~

Denote by **A, B** the **initial input values** of a and b, to distinguish them from the two variables a and b changing during iteration.

### 9.2. Invariant

\[
I:\quad
\gcd(a,b)=\gcd(A,B)
\quad\land\quad
a\ge0,\ b\ge0.
\]

**Initialization:** a = A, b = B, so \(\gcd(a,b)=\gcd(A,B)\) holds immediately; preconditions ensure a,b are non-negative.

**Maintenance:** with `b != 0`, since b is non-negative, b > 0. After Python's simultaneous assignment, the two new values are \((b_{\mathrm{old}},a_{\mathrm{old}}\bmod b_{\mathrm{old}})\). By Euclid's property:

\[
\gcd(a_{\mathrm{new}},b_{\mathrm{new}})
=\gcd(b_{\mathrm{old}},a_{\mathrm{old}}\bmod b_{\mathrm{old}})
=\gcd(a_{\mathrm{old}},b_{\mathrm{old}})
=\gcd(A,B).
\]

Modulo division with non-negative dividend and positive divisor yields \(\;0\le a\bmod b<b\), so non-negativity continues to be preserved.

**Conclusion:** when `b == 0`, the invariant gives:

\[
\gcd(a,0)=a=\gcd(A,B)
\]

with non-negative a. Thus returning `a` is right.

### 9.3. Proving Termination

Choose **V = b**. While the loop continues, b > 0; after the body, \(b_{\mathrm{new}}=a_{\mathrm{old}}\bmod b_{\mathrm{old}}\) lies in \([0,b_{\mathrm{old}})\). Hence **V is a non-negative integer and strictly decreases** at every step. The loop must halt.

Trace for (1071,462):

| Before iteration | a | b | a mod b | After iteration |
| --- | ---: | ---: | ---: | --- |
| 1 | 1071 | 462 | 147 | (462, 147) |
| 2 | 462 | 147 | 21 | (147, 21) |
| 3 | 147 | 21 | 0 | (21, 0) |
| Exit | 21 | 0 | — | Return 21 |

In this example, the invariant **does not say “a prefix has been processed”**, but rather states a **mathematical quantity preserved as state changes**. This pattern is very useful for arithmetic algorithms, state transformations, graphs, and symbolic computation.

### 9.4. Scope of Proof

The version above takes **non-negative integer** inputs and rejects \((0,0)\) as a specification decision. Some libraries define \(\gcd(0,0)=0\); that **does not make** this version wrong, provided input policy is stated clearly. If extending to negative integers or floats, one must redefine conditions and check remainder rules. One should not transfer a proof for the non-negative domain directly to arbitrary arithmetic domains.

## 10. Loop Variants: Why Rightness Does Not Automatically Mean Halting

### 10.1. An Invariant Is Not Enough to Prove Termination

Consider the program:

~~~python
def never_finish(n: int) -> None:
    i = 0
    while i < n:
        # Missing statement updating i.
        pass
~~~

Proposition \(0\le i\le n\) holds at every check if n is positive, yet the program still fails to halt. **Invariant maintenance** only proves that if execution reaches the next check, I still holds; it does not guarantee progress toward the exit.

### 10.2. Conditions for a Ranking Function

A standard way to prove termination is finding a function **V** from loop state to **non-negative integers** such that:

1. Whenever invariant I and loop condition B hold, \(V\ge0\).
2. After **each completed body execution with another condition check remaining**, V **strictly decreases**.
3. Loop body steps themselves complete normally within preconditions.

Because no infinite strictly decreasing sequence of non-negative integers exists, the loop cannot execute infinitely many iterations. Typically we choose V as **remaining elements**, **search interval length**, **distance to threshold**, or **unconsumed finite resources**.

| Algorithm | Typical invariant | Variant V |
| --- | --- | --- |
| Summation | `total = sum(a[:i])` | `n - i` |
| Linear search | All `a[:i]` differ from target | `n - i` |
| Lower bound | Left region `< x`, right region `>= x` | `hi - lo` |
| Min-selection loop in selection sort | `min_index` is min in `a[i:j]` | `n - j` |
| Euclid | \(\gcd(a,b)=\gcd(A,B)\) | `b` |

Not every algorithm has a simple ranking function into natural numbers. For complex programs, one can use **multi-component variant tuples** with lexicographic order, or another **well-founded** relation. For instance, a two-phase process may not decrease one counter on every step, yet a pair **(remaining phases, remaining steps in phase)** decreases under an appropriate lexicographic order.

### 10.3. “Decreasing” Must Be Over a Domain Without Infinite Chains

Saying “a positive real number keeps decreasing” is insufficient:

\[
1,\frac12,\frac14,\frac18,\ldots
\]

is an infinite strictly decreasing sequence of positive reals. To deduce halting, one must specify a **well-founded domain**, such as non-negative integers under less-than, or a decrease by at least a **positive minimum step** under suitable conditions.

With floating-point numbers, rounding must also be considered: an update like `x = x / 2` may reach 0, whereas `x = x + tiny_step` might **not change the bit representation** when the step is too small relative to x's magnitude. Thus an argument on ideal real numbers does not guarantee a float-based loop progresses as expected.

### 10.4. Execution Steps May Fail to Complete

If the loop body calls `read_from_network()` and that call can block indefinitely, counting `n-i` still does not guarantee termination: the algorithm may **get stuck inside one body execution**, never reaching the step that decreases V. Total-correctness proofs require preconditions or suitable timeout/cancellation mechanisms for blocking operations, and must state the policy when no data arrives.

## 11. How to Derive Invariants Instead of Guessing

A good invariant is usually **designed from the postcondition specification**, not randomly hunted for in already-written code. One can apply a six-step process.

### Step 1 — Write Postcondition Q Concretely

For summation: \(\texttt{total}=\sum_{k=0}^{n-1}a_k\). Linear search: return first index matching target, or None if absent. Sorting: **non-decreasing sequence preserving the original multiset**.

A postcondition saying merely “output is right” provides no structure to reason from.

### Step 2 — Identify Which Portion of Work Is Complete

Many loops operate over a **growing completed portion**:

- Computed result on prefix `a[:i]`.
- Excluded positions `[0,i)`.
- Fixed positions `[0,i)` in sorting.
- Narrowed candidate space to `[lo,hi)`.

Take the postcondition on the **entire dataset** and replace it with an analogous condition on the **processed portion**. This is “generalizing the postcondition into an invariant”.

Examples:

| Q upon completion | Candidate statement for I inside loop |
| --- | --- |
| `total = sum(a)` | `total = sum(a[:i])` |
| `best = max(a)` | `best = max(a[:i])` with i ≥ 1 |
| `a` is sorted | `a[:i]` is in right position and order |
| p is lower bound | Regions before lo and from hi onward relate properly to x |

### Step 3 — Attach Index Bounds and Stability Assumptions

A content property alone may not ensure valid accesses. Add conditions such as:

\[
0\le i\le n,\qquad
0\le lo\le hi\le n.
\]

If logic relies on data **not being mutated**, state that as a **problem assumption or frame condition**. For a read-only loop, concurrent modification of the list by other code while running can break the invariant even if the loop itself does not write to it.

### Step 4 — Check Initialization Using Smallest Cases

Ask: before running the first time, does the invariant hold? Test inputs:

- Empty if domain permits.
- Single element.
- All negative or zero elements.
- All duplicate elements.

If the invariant requires \(\max(a[:0])\) yet max on an empty set is undefined, adjust initialization or the range of i. Do not mask a specification issue with an arbitrary default value.

### Step 5 — Maintain by Substituting Old/New Values

For `i += 1`, use \(i_{\mathrm{old}}\) and \(i_{\mathrm{new}}\) in reasoning to avoid confusion. For swaps, separate **fixed positions** from **modifiable positions**.

A useful technique is asking: “After the loop body finishes, what does the invariant want to say about the new index?”. From there, work backward to what the body must do to guarantee it. This is **invariant-driven code design** rather than using invariants only to explain existing code.

### Step 6 — Use the Exit Condition to Check Strength

Even if I always holds, the conclusion may **fail to deduce Q**. For instance, `0 <= i <= n` is maintained in summation, yet at exit i = n it **says nothing about `total`**. One must add `total = sum(a[:i])`.

If \(\;I\land\neg B\Rightarrow Q\;\) cannot be deduced yet, examine **what information the invariant lacks**. The invariant need not describe every line of code, yet must suffice to reach the postcondition.

## 12. Common Invariant Patterns

### 12.1. Processed Prefix Pattern

**Form:** `answer` holds for `a[:i]`, while `a[i:]` is unexamined.

Examples: summation, counting elements satisfying a condition, finding extrema. In a counting problem:

~~~python
def count_positive(a: list[int]) -> int:
    i = 0
    count = 0
    while i < len(a):
        if a[i] > 0:
            count += 1
        i += 1
    return count
~~~

Invariant:

\[
0\le i\le n,\quad
\texttt{count}
=\left|\{k\mid 0\le k<i\;\land\;a_k>0\}\right|.
\]

At exit i = n, count is the number of positive elements in the whole list. Variant n−i ensures termination.

### 12.2. Preserved Quantity Pattern

**Form:** a mathematical value stays unchanged even as representations/states change.

- Euclid: \(\gcd(a,b)=\gcd(A,B)\).
- Reversing/sorting an array: **element multiset** stays unchanged.
- Graph problems: total allocated weight/quantity must be accounted for consistently, if required by algorithm and specification.

Do not prove only “element count stays unchanged” when **exact values and occurrence counts** are required. A program turning `[1,2]` into `[3,4]` keeps the same length yet loses data.

### 12.3. Remaining Candidate Set Pattern

**Form:** all uneliminated potential answers lie within a shrinking set/interval.

In binary search lower bound, `[lo,hi)` is unknown; outside is already classified. In linear search, indices before i are proven **not** to be the answer.

This pattern suits **divide and conquer** and interval-narrowing algorithms. The proof must show **why discarding a portion of data each time never discards the sought answer**.

### 12.4. Two-Pointer Symmetric Boundary Pattern

Consider **reversing a list in place**:

~~~python
def reverse_in_place(a: list[int]) -> list[int]:
    left = 0
    right = len(a) - 1
    while left < right:
        a[left], a[right] = a[right], a[left]
        left += 1
        right -= 1
    return a


assert reverse_in_place([]) == []
assert reverse_in_place([5]) == [5]
assert reverse_in_place([1, 2, 3, 4]) == [4, 3, 2, 1]
assert reverse_in_place([1, 2, 3]) == [3, 2, 1]
~~~

Let `original` be a snapshot of **the list's value at function entry** (a “ghost variable” for proof purposes, needing no allocation in code). Invariant at loop start:

- Positions `k < left` already hold `original[n-1-k]`.
- Positions `k > right` also already hold `original[n-1-k]`.
- **Unprocessed** positions in `[left, right]` still hold `original` values at the same indices.
- Boundaries move symmetrically: `left` increments from 0 and `right` decrements from n−1 by the same step count.

**Initialization:** no position lies outside `[0,n-1]` when n > 0, so completed parts are empty; the middle stays unchanged. For n = 0, `left=0, right=-1`, the loop is skipped and the empty result matches specification.

**Maintenance:** when `left < right`, position `left` holds `original[left]` and position `right` holds `original[right]`; swapping puts them into their final symmetric positions. After moving both boundaries inward by one cell, the completed parts expand and the middle remains unchanged.

**Conclusion:** when `left >= right`, no unprocessed symmetric pair remains. If n is odd, only the middle element remains, mapping to itself under reversal; if n is even, the pointers have crossed. Every position holds `original[n-1-k]`. **Termination:** each iteration decreases `right-left` by 2; while the loop condition holds, distance is a positive integer. Auxiliary memory is O(1) and time is O(n).

### 12.5. State-and-History Relation Pattern

In streaming algorithms where data arrives incrementally, an invariant can relate current variables to **all received events**. For instance, `processed_count` equals the number of successfully processed records, or `running_hash` is the hash of the byte prefix read so far under the chosen rule.

One must clarify whether “processed” means **read**, **verified**, **durably written**, or **acknowledged**. Those milestones differ in faulty systems; an invariant true in process memory does not automatically guarantee data was safely written to disk.

## 13. Typical Proof Mistakes and Counterexamples

### 13.1. Invariant Holds Yet Is Too Weak

A summation program can maintain `i >= 0` and `total` as an integer, yet at termination those facts **do not imply `total = sum(a)`**. The mistake lies in the **conclusion step**, not necessarily maintenance.

**Fix:** relate the accumulator variable to the **processed portion of data**, e.g., `total=sum(a[:i])`.

### 13.2. Chosen Invariant Holds Only After the First Iteration

If the loop has not processed any elements yet, “best is max of the i-element prefix” is undefined for i = 0 unless the empty case is defined. The loop might run rightly on many inputs, yet the invariant **fails initialization**.

**Fix:** initialize `best=a[0], i=1` when n ≥ 1, or choose a separate “no best yet” state representation for the empty case.

### 13.3. Loop Body Restores Only Part of the Invariant

Consider a summation bug:

~~~python
# Wrong: skips first element and goes out of bounds.
# i = 0
# total = 0
# while i < n:
#     i += 1
#     total += a[i]
~~~

Suppose I holds at loop start. After incrementing i, `total` still equals the sum of **i_old elements**, not **i_new elements**. On the last access, `a[n]` is out of bounds. Checking **right between statements** immediately catches the bug.

### 13.4. Failing to Use the Right Exit Condition

A program may have `while i < n:` and a `break` statement in the body. If exited via `break`, condition `i < n` may **still be true**. One cannot argue every exit satisfies `i >= n`.

Example:

~~~python
def contains_value(a: list[int], x: int) -> bool:
    for value in a:
        if value == x:
            return True
    return False
~~~

The function has **two return paths**: seeing x executes `return True`, finishing the scan executes `return False`. Each path must be proven with its corresponding condition. The invariant “all scanned elements differ from x” suffices only for the final exit; the `return True` path needs the condition right at branch `value == x`.

### 13.5. Pruning Based on Unproven Assumptions

In subset-sum search, the rule “if current sum exceeds target, prune branch” is safe only when unexamined elements **cannot reduce the sum enough to reach target**, e.g., all are non-negative in an add-only algorithm. With `[6,-5]` and target 1, pruning after picking 6 loses solution `6 + (-5) = 1`.

An invariant permitting **candidate pruning** is trustworthy only when the exclusion rationale is proven over the exact data domain. Random test inputs cannot substitute for that precondition.

### 13.6. Invariant Fails at the Chosen Observation Point

In a sorting loop, an array variable may **temporarily become unsorted** between two swap steps yet be restored by iteration end. Claiming “the whole array is always sorted at **all times**” is false. Specify clearly that the invariant holds **before the condition check** or **after body completion**; if a property must hold at every statement, one must prove a stronger and possibly differently worded invariant.

## 14. Testing Invariants in Code: Useful Yet Not a Substitute for Proof

### 14.1. Using Assertions to Observe an Invariant

During development, checks can be inserted at loop entry and after the loop body runs:

~~~python
def sum_with_debug_checks(a: list[int]) -> int:
    n = len(a)
    total = 0
    i = 0

    while True:
        assert 0 <= i <= n
        assert total == sum(a[:i])

        if not (i < n):
            break

        total += a[i]
        i += 1

    return total
~~~

The `assert` statements directly express the invariant from Section 4. If code accidentally increments i twice, skips an element, or miscomputes the sum, they can catch it at the very first violated check.

Yet limits must be understood:

- **Assertions only run on executed paths.** An untested input can still break the invariant.
- **Assertions can be disabled** in some execution modes, e.g., Python with optimization `-O`; never use assertions for **security verification or mandatory input validation**.
- Recomputing `sum(a[:i])` from scratch on every iteration takes \(O(i)\); the checked function can take \(O(n^2)\) instead of \(O(n)\). This is acceptable for **small debug builds**, not necessarily on high-performance paths.
- If the invariant is wrong and the assertion code shares the exact same mistake, assertions will still miss the bug.

**Proof** requires reasoning across all reachable states under preconditions; **runtime assertion** merely checks concrete states at specific moments.

### 14.2. Comparing Against Reference Functions

For small inputs, custom algorithms can be compared against widely used library functions:

~~~python
from bisect import bisect_left
from itertools import product
from math import gcd


for n in range(7):
    for values in product((-1, 0, 1), repeat=n):
        a = list(values)
        assert sum_loop(a) == sum(a)
        assert selection_sort(a) == sorted(a)
        if a:
            assert maximum_loop(a) == max(a)

        ordered = sorted(a)
        for target in (-2, -1, 0, 1, 2):
            assert lower_bound(ordered, target) == bisect_left(
                ordered, target
            )
            assert first_index_linear(a, target) == next(
                (i for i, x in enumerate(a) if x == target),
                None,
            )


for a in range(20):
    for b in range(20):
        if a != 0 or b != 0:
            assert gcd_euclid(a, b) == gcd(a, b)
~~~

This is a **suggested test suite** for learners to run; it is not proof that every problem was tested on all integers. It only exhaustively checks arrays of length 0–6 over element domain \(\{-1,0,1\}\), with the listed target values; and tests non-negative Euclid pairs below 20.

Comparing against libraries also does not replace specifications: `bisect_left` requires properly sorted data, and `max([])` has no value unless a default is supplied. Compare outputs only when **preconditions and semantics align**.

### 14.3. Property-Based Testing and Counterexample Inputs

In property-based testing, one generates diverse inputs and checks:

- **Summation:** `sum_loop(a + b) == sum_loop(a) + sum_loop(b)` for integer sequences and list concatenation.
- **Reversal:** reversing twice yields the original list.
- **Sorting:** output is non-decreasing, preserves occurrence counts of every value, and sorting again changes nothing.
- **Search:** if `first_index_linear(a, x)` returns i, `a[i] == x` and all k < i have `a[k] != x`.
- **Lower bound:** returns p in \([0,n]\), all k < p have `a[k] < x` and all k ≥ p have `a[k] >= x`, under the sorted array precondition.
- **Euclid:** result d divides both a and b; combined with a suitable oracle/bound to verify d is the **greatest common divisor**, not merely a common divisor.

These properties form **partial oracles** and help detect bugs. Yet checking that output satisfies one property does not mean checking the entire postcondition. For instance, **1 is a common divisor of every pair of positive integers**, yet not always the **greatest common divisor**.

When a bug appears, try to **shrink the counterexample**: remove elements, reduce number magnitudes, drop unrelated steps. Short inputs like `[]` or `[-5,-2]` often expose initialization errors much more clearly than thousand-element random data.

### 14.4. Distinguishing Review, Static Analysis, and Formal Proof

| Technique | What can it provide? | Common limitations |
| --- | --- | --- |
| **Code review** | Catches logic bugs, missing preconditions, unreadable code | Depends on reviewer, hard to cover all states |
| **Unit test** | Verifies concrete cases and regressions | Does not prove all inputs |
| **Property-based test** | Checks broad scenarios, helps find counterexamples | Depends on generator and property quality |
| **Assertion** | Monitors a condition at execution time | Can be disabled, adds overhead, sees only executed states |
| **Static analysis** | Analyzes code without running; can prove/warn on certain properties | Model limits, false negatives or false positives |
| **Formal verification** | Proves properties in a defined model and assumptions | Modeling and maintaining proofs is costly; does not verify hardware/I/O assumptions itself |

A complete proof checks not merely code shape, but also **semantics of operations and state**. When code changes, proofs may need review. A test suite that PASSED on an old version does not guarantee the new version preserves the same invariant.

## 15. Invariants in Real Systems: State, Transactions, and Concurrency

### 15.1. Loop Invariants Differ from Business Invariants

A **loop invariant** is maintained at a specific point in each iteration. A **data/business invariant** can be a rule protected across transactions, such as:

\[
\texttt{stock}\ge0,
\]

or total debits and credits in a ledger transaction balancing per business model.

Both concepts share the idea of **a condition preserved by state transformations**, yet differ in scope and observation timing. One must not assume a proof for a **single-threaded loop over fixed data** guarantees safety for a **multi-process** system.

### 15.2. Check-Then-Update Can Break Invariants

Suppose inventory has exactly 1 unit left. Two requests run concurrently:

~~~python
# Pseudocode intentionally unsafe under multiple concurrent processes.
stock = database.read_stock(product_id)
if stock > 0:
    database.write_stock(product_id, stock - 1)
    database.create_order(product_id, customer_id)
~~~

Two processes can both read `stock=1`, both pass the check, and both create orders, even though only one unit exists. Even if each process keeps the local invariant “do not order when read stock <= 0”, the whole system can **oversell inventory** because read/write steps are not coordinated atomically.

An approach worth considering is a **conditional update inside a transaction**:

~~~sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = :product_id
  AND stock > 0;
~~~

The application must check the **number of rows actually updated** and handle order creation in a transaction with an appropriate guarantee level, combined with necessary data constraints. One cannot conclude from a single SQL statement that the entire behavior is safe across all isolation levels; the specific DBMS and business flow must be examined.

### 15.3. Event-Processing Loops and Abnormal Exits

A queue-processing worker may use a loop:

~~~text
while active:
    receive message
    validate
    update database
    send acknowledgment
~~~

A useful invariant could be “every acknowledged message corresponds to a durable update”, yet stating this accurately requires:

- **Retry** rules when update succeeds yet sending acknowledgment fails.
- **Idempotency** semantics if a message is redelivered.
- Distinguishing **received**, **processing**, **committed**, and **acked** states.
- Transaction boundaries, possible crash points, and recovery mechanisms.

If the loop is canceled mid-way, the conclusion “all messages processed” **no longer holds**. Separate postconditions are needed for **success, error, and cancellation paths**. Reasoning on an ideal loop becomes a system guarantee only when assumptions about I/O, faults, atomicity, and storage are stated explicitly.

### 15.4. Resource Limits and Arithmetic Guarantees

- **Integers:** arithmetic in proofs may assume mathematical integers; real programs can overflow if using fixed-width types.
- **Floating-point numbers:** do not satisfy all algebraic identities of reals; `NaN`, infinity, and rounding can break condition assumptions.
- **Memory:** allocations can fail; unboundedly growing lists can exhaust RAM.
- **Time:** a loop terminating in mathematically finite steps can still exceed real deadlines.
- **Network and disk:** operations can time out or fail; “will write” differs from “durably written”.

These factors do not make invariants worthless. They force us to **define precisely the model** in which the invariant is proven, and extend the model when building production systems.

## 16. Guided Practice Exercises

### Exercise 1 — Counting Even Elements

**Prompt:** Write a loop taking an integer list and returning the number of elements divisible by 2. State I, prove the three steps, and find V.

One implementation:

~~~python
def count_even(a: list[int]) -> int:
    i = 0
    count = 0
    while i < len(a):
        if a[i] % 2 == 0:
            count += 1
        i += 1
    return count


assert count_even([]) == 0
assert count_even([1, 2, 4, 7, 8]) == 3
~~~

**Hint:**

\[
I:\quad 0\le i\le n
\quad\land\quad
\texttt{count}
=\left|\{k\mid0\le k<i,\ a_k\bmod2=0\}\right|.
\]

Initialize with empty prefix; maintain by incrementing count **iff** the new element is even; conclude with i = n; variant n−i.

### Exercise 2 — Proving a Factorial Loop

**Prompt:** For integer n ≥ 0, compute \(n!=1\cdot2\cdots n\), with \(0!=1\). Prove the following code:

~~~python
def factorial_loop(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    i = 0
    result = 1
    while i < n:
        i += 1
        result *= i
    return result


assert factorial_loop(0) == 1
assert factorial_loop(5) == 120
~~~

**Hint:** at the top of the loop, choose \(0\le i\le n\) and \(\texttt{result}=i!\). Initially i = 0 and result = 1. After incrementing i to i+1 and multiplying result by the new i, we get \((i_{\mathrm{old}}+1)!\). At exit i = n, returning n!. V = n−i decreases by 1.

**Follow-up question:** if we swap the two body statements to “multiply first, increment after”, does the invariant still hold? Try n = 1 and n = 2 to find a counterexample.

### Exercise 3 — Fibonacci with a Two-Variable Invariant

**Prompt:** Given \(F_0=0,\ F_1=1,\ F_{k+2}=F_{k+1}+F_k\). Prove:

~~~python
def fibonacci(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    a, b = 0, 1
    i = 0
    while i < n:
        a, b = b, a + b
        i += 1
    return a


assert fibonacci(0) == 0
assert fibonacci(1) == 1
assert fibonacci(7) == 13
~~~

**Hint:** invariant \(a=F_i\) and \(b=F_{i+1}\) with \(0\le i\le n\). Initialization holds at i = 0; simultaneous assignment transitions \((F_i,F_{i+1})\) to \((F_{i+1},F_{i+2})\); incrementing i preserves the invariant. When i = n, a = F_n. V = n−i.

**Note:** simultaneous assignment is crucial. Replacing it with `a=b; b=a+b` in two separate statements alters the a used to compute b, breaking the recurrence.

### Exercise 4 — Finding the Bug in a Prefix-Sum Loop

**Prompt:** A student wrote:

~~~python
def incorrect_sum(a: list[int]) -> int:
    i = 0
    total = 0
    while i < len(a):
        i += 1
        total += a[i]
    return total
~~~

Point out the bug in the **maintenance step** of invariant \(\texttt{total}=\sum_{k=0}^{i-1}a_k\), give a counterexample, and fix the code.

**Hint:** for `a=[7]`, the loop increments i from 0 to 1 and accesses `a[1]`, raising `IndexError`. One must add `a[i]` **before incrementing i**, or redesign indices and invariant compatibly. Reordering two statements is **not merely stylistic**.

### Exercise 5 — Lower Bound and Repeated Elements

**Prompt:** For array `[1,2,2,2,4,9]`, trace `lower_bound(a,2)` and `lower_bound(a,3)` yourself. Why cannot `a[mid] < x` be replaced with `a[mid] <= x` while keeping the old postcondition?

**Hint:** lower bound of 2 is 1, of 3 is 4. Changing the comparison finds the first position **greater than x**; for x = 2, it returns 4 instead of 1. When changing a branch condition, **invariant and specification** must be updated accordingly.

### Exercise 6 — Two Invariants of Selection Sort

**Prompt:** Given `a=[5,1,4,1]`. Trace each iteration i:

1. What prefix `a[:i]` is fixed?
2. Which position is `min_index` found in the suffix?
3. After swapping, does the outer invariant hold?
4. Why must we prove the final array preserves the **occurrence count** of value 1?

**Hint:** after the first iteration, the smallest element 1 is moved to index 0. After the next iteration, the remaining 1 is moved to index 1. Swaps do not change the data multiset. Do not check only ascending order while ignoring value preservation.

### Exercise 7 — Euclid and a Non-Progressing Loop

**Prompt:** Compare:

~~~python
# Correct way:
# while b != 0:
#     a, b = b, a % b

# Wrong way:
# while b != 0:
#     a = b
#     b = a % b
~~~

**Hint:** in the wrong way, after `a = b`, `a % b` equals 0 whenever b > 0, so the function can return the **initial b** instead of gcd. On (18,12), it returns 12 instead of 6. Bugs need not cause infinite loops: they can **halt with wrong results**. The invariant \(\gcd(a,b)=\gcd(A,B)\) is broken because the update used the new value of a.

### Exercise 8 — Variant on a Two-Pointer Loop

**Prompt:** Prove `reverse_in_place` in Section 12 halts and reverses the list rightly. Do n = 0, 1, 2, 3 separately and the general n case.

**Hint:** regions outside `[left,right]` already hold the right reversed values; the two unprocessed endpoints are swapped into place. When `left<right`, distance \(right-left>0\) and decreases by 2 each iteration. If the pointers meet, the middle element in an odd-length list maps to itself.

### Exercise 9 — Designing an Invariant from a Postcondition

**Prompt:** Given a list of integers, return `True` if **all elements are non-negative**, otherwise `False`. Write a `while`-based algorithm yourself; choose an invariant on examined elements and explain exit paths.

**Hint:** one way is:

~~~python
def all_nonnegative(a: list[int]) -> bool:
    i = 0
    while i < len(a) and a[i] >= 0:
        i += 1
    return i == len(a)


assert all_nonnegative([]) is True
assert all_nonnegative([0, 4, 2]) is True
assert all_nonnegative([0, -1, 2]) is False
~~~

Invariant: \(0\le i\le n\) and for all k < i, \(a_k\ge0\). At exit, either i = n so every element satisfies the condition, or i < n and a[i] < 0 providing a counterexample. An empty list returns True per the **universal quantifier over an empty set**, not a bug. If business logic requires non-empty lists, add a precondition or separate rule.

## 17. Self-Check Questions and Answers

**1. What are the three proof obligations of an invariant?**  
**Answer:** initialization holds I before the first iteration; if I and the loop condition hold, the body maintains I; upon normal exit, I combined with the negated loop condition implies the postcondition.

**2. Must an invariant hold after every single statement inside the loop body?**  
**Answer:** not necessarily. The observation point must be stated clearly; typically it is before each condition check. An invariant can be temporarily broken mid-body and restored before the next check.

**3. Is the three-step proof enough to prove total correctness?**  
**Answer:** no. One must also prove the loop halts and body operations do not get stuck or fail outside assumptions.

**4. Why is `0 <= i <= n` not enough to prove the summation function correct?**  
**Answer:** it only bounds the index without relating `total` to the summed elements. One must add `total = sum(a[:i])`.

**5. Can we choose invariant `i < n` in `while i < n`?**  
**Answer:** not a meaningful invariant at every check, because upon exit this condition becomes false. Use `0 <= i <= n` or another proposition that remains true at exit.

**6. From `i < n` being false alone, can we deduce `i = n`?**  
**Answer:** not yet. It must combine with invariant `i <= n` (and an appropriate numeric/order domain); only then do `i >= n` and `i <= n` give i = n.

**7. Why does binary search using `[lo,hi)` allow `hi = n`?**  
**Answer:** hi is an **exclusive right bound**; we only access mid when `lo <= mid < hi <= n`, so `a[n]` is never read.

**8. What conditions must a variant function satisfy?**  
**Answer:** while the loop continues, it stays in a suitable well-founded domain (usually non-negative integers) and strictly decreases each iteration; body completion under assumptions must also be ensured.

**9. Why does selection sort need proofs of both ordering and multiset preservation?**  
**Answer:** an array could be ordered yet drop, duplicate, or alter input values. Swaps preserve the multiset, while the invariant proves ordering.

**10. In Euclid, which invariant matters more than whether a or b decreases?**  
**Answer:** \(\gcd(a,b)=\gcd(A,B)\) preserves the answer; **b decreasing** is the basis for the termination proof, not a replacement for correctness of the result.

**11. Why is `assert` PASSING across 10,000 runs not a proof?**  
**Answer:** that is a finite set of execution paths; many untested inputs/branches remain, and the check itself might be flawed. Proof must cover every reachable state under the stated model and preconditions.

**12. When a loop exits via `break`, does it always follow that the `while` condition is False?**  
**Answer:** no. The `break` exit path must be analyzed separately from exiting because the loop condition became false.

**13. If an invariant always holds on a single-threaded machine, is it guaranteed to hold under two concurrent database transactions?**  
**Answer:** not automatically. Processes can interleave state observations and updates; appropriate transactions, locks, constraints, and consistency models are required.

**14. If a loop always halts, is it guaranteed to return the right answer?**  
**Answer:** no. Termination and partial correctness are two distinct obligations; both are required to conclude total correctness.

## 18. Summary: Thinking Formula for Proving Loops

When reading or writing a loop algorithm, follow this sequence:

1. **Identify P and Q:** which inputs are valid and what must the output satisfy?
2. **Choose observation point:** is the invariant checked at the top or bottom of each iteration?
3. **Find a meaningful I:** do variables represent a processed prefix, remaining candidates, a preserved quantity, or a fixed result segment?
4. **Prove initialization:** does I hold **before the first check**?
5. **Prove maintenance:** from \(I\land B\), do all body branches return to I?
6. **Prove conclusion:** from \(I\land\neg B\), does Q follow? Are there `break`/`return` exits requiring separate analysis?
7. **Prove termination:** is there a variant decreasing over a well-founded domain, and do internal operations complete?
8. **Compare code with model:** do indices, numeric types, empty data, I/O errors, shared state, and resources match assumptions?

The three steps **initialization — maintenance — conclusion** turn the intuition “this loop looks right” into verifiable reasoning. Combined with proving **termination**, we gain a method to prove total correctness for many fundamental algorithms. This mindset goes beyond exercises: it helps design data structures, analyze algorithms, build safe updates, and recognize limitations when programs run in real operating systems, networks, or databases.
