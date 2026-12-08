# Proving Loop Invariants and Verifying with Test Cases

> **Chapter:** Fundamentals Practice  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS  
> **Context:** Practice computational thinking and logic to turn an algorithm into a verifiable argument. Examples use arrays, loops, searching, and sorting, then connect to data structures, complexity, and how real programs operate.

## Learning Objectives

After this practice lesson, you will be able to:

1. Distinguish **precondition**, **postcondition**, **loop invariant**, and **termination condition**.
2. Write proofs in three steps: **initialization – maintenance – termination**.
3. Use a **decreasing quantity** (loop variant) to prove that a loop actually terminates.
4. Detect off-by-one indexing errors, mishandled empty data, skipped elements, and faulty boundary updates.
5. Design test cases for normal paths, edge cases, duplicate elements, and precondition-violating inputs.
6. Use differential testing against a simple baseline to increase confidence while understanding why testing does not replace proof.

**Deliverables:** an input/output specification, a well-explained invariant, a correctness and termination proof, and a test-case table sufficient to catch typical bugs.

## 1. Why Is "Passing a Few Runs" Not a Proof?

Suppose you write a loop to find the smallest element in a sequence. You test `[4,2,7]` and `[5,1,3]`, and the program returns the right answers. But on `[2,2,1]`, `[]`, or sequences with many duplicate elements, does it still satisfy **the exact requirement**?

A few test runs check **specific executions**. An algorithm proof makes a claim about **all inputs satisfying the stated assumptions**. The two complement each other:

- **Proof** tells us what must hold at every step, and under what conditions.
- **Testing** uncovers bugs in coding, assumptions, edge cases, or even in the author's reasoning itself.

In computer science, we often describe a function using a **contract**:

| Component | Question |
|---|---|
| Precondition | What must the inputs satisfy before execution? |
| Postcondition | If the function returns normally, what must be true? |
| Invariant | Throughout the loop iterations, what is always preserved at a specific point? |
| Decreasing quantity (*loop variant / ranking function*) | What decreases on each iteration and cannot decrease forever, guaranteeing termination? |

For example, for a function finding the position of the smallest element, we can set the precondition "array is non-empty" and postcondition "return the first index holding the minimum value". Without specifying **first**, two implementations finding the same minimum value yet returning different indices could both be deemed correct.

### 1.1. Partial Correctness and Total Correctness

Distinguish:

- **Partial correctness:** if the program terminates, its output satisfies the postcondition.
- **Termination:** the program terminates on every input satisfying the precondition.
- **Total correctness:** combines partial correctness and termination.

An infinite loop may never return a wrong result, yet it still fails to solve the problem. Therefore this practice lesson always checks both the **invariant** and a **decreasing quantity**.

### 1.2. Do Not State Vague Invariants

A sentence like "earlier elements have been processed properly" is too vague because it does not say what "properly" means. An invariant should state precisely:

- **At what point?** E.g., immediately before each evaluation of the `while` condition.
- **Which variables are involved?** E.g., `i`, `total`, and array `a`.
- **Which portion of data is processed?** E.g., the prefix `a[0:i]`, meaning indices 0 through `i-1`.
- **What relation must always hold?** E.g., `total = sum(a[0:i])`.

A good invariant is strong enough to imply the postcondition when the loop terminates, yet precise enough to prove step by step.

## 2. Standard Proof Framework for a Loop

Consider the template:

```text
initialize state
while condition:
    perform updates
return result
```

Let `I` be the invariant, `B` the loop continuation condition, and `Q` the postcondition. The proof consists of:

1. **Initialization:** from the precondition and initial state, deduce `I` holds before the first iteration.
2. **Maintenance:** assuming `I` holds at the start of an iteration and `B` holds, prove that after executing the loop body, `I` still holds at the start of the next iteration.
3. **Termination:** when the loop exits, `B` is false. From `I` and `¬B`, deduce `Q`.

Written concisely in logic:

\[
\text{Pre} \Rightarrow I,\qquad
\{I\land B\}\ \text{Body}\ \{I\},\qquad
I\land\neg B\Rightarrow Q.
\]

To prove termination, find a non-negative integer quantity `V` such that on every iteration that executes:

\[
V\ge 0,\qquad V_{\text{after}} < V_{\text{before}}.
\]

We must also ensure each step inside the loop body completes without out-of-contract errors. For arrays, proving indices stay within bounds is usually an essential part of the argument.

**Reasoning diagram:**

```mermaid
flowchart TD
    A[Define inputs and outputs] --> B[Write precondition and postcondition]
    B --> C[Choose invariant at loop head]
    C --> D[Prove initialization]
    D --> E[Prove maintenance]
    E --> F[Choose decreasing quantity and prove termination]
    F --> G[Deduce result from invariant and exit condition]
    G --> H[Write boundary and differential tests]
```

## 3. Example A — Summing an Array with a Loop

### 3.1. Specification and Implementation

**Input:** sequence `a` of `n ≥ 0` integers.  
**Output:** sum `a[0]+a[1]+\dots+a[n-1]`.  
**Edge case:** an empty array has sum 0.

```python
def sum_array(a: list[int]) -> int:
    n = len(a)
    i = 0
    total = 0

    while i < n:
        total += a[i]
        i += 1

    return total
```

This specification uses Python integers, so addition does not overflow fixed 32-bit limits. When porting to a language with bounded integer types, choose an appropriate input domain and accumulator type.

### 3.2. Finding the Invariant from Variable Meaning

When `i=0`, no element has been added. When `i=2`, we expect `total=a[0]+a[1]`. In general:

\[
I:\quad 0\le i\le n
\quad\land\quad
\text{total}=\sum_{j=0}^{i-1}a[j].
\]

By convention, the sum over an empty index set is 0. The invariant states that **immediately before each `while` condition check**, `total` equals the sum of the exact first `i` elements.

### 3.3. Three-Step Proof

**Initialization:** `i=0`, `total=0`. The sum has 0 elements, hence equals 0. Also `0≤i≤n` since `n≥0`. Thus `I` holds.

**Maintenance:** assume `I` holds at the start of the iteration and `i<n`. The loop body first adds `a[i]`, yielding:

\[
\text{total}_{\text{new}}
=\sum_{j=0}^{i}a[j].
\]

Then `i` increments to `i+1`. The new sum equals the sum of the exact first `i+1` elements, so `I` continues to hold. Since `i<n` before the access, `a[i]` is a valid element.

**Termination:** the loop exits when `i≥n`. Combining with `i≤n` from the invariant gives `i=n`. Then:

\[
\text{total}=\sum_{j=0}^{n-1}a[j],
\]

which is the postcondition.

**Termination guarantee:** the quantity `V=n-i` is a non-negative integer while the loop runs; each iteration increments `i` by 1 so `V` decreases by 1. The loop ends after `n` iterations.

### 3.4. Trace and Test Cases

For `a=[4,-1,2]`:

| Moment just before `while` check | `i` | `total` | Processed prefix |
|---|---:|---:|---|
| Initially | 0 | 0 | `[]` |
| After iteration 1 | 1 | 4 | `[4]` |
| After iteration 2 | 2 | 3 | `[4,-1]` |
| After iteration 3 | 3 | 5 | `[4,-1,2]` |

Required test cases:

| Input | Expected | Purpose |
|---|---:|---|
| `[]` | 0 | No element access when data is empty |
| `[7]` | 7 | Loop executes exactly once |
| `[4,-1,2]` | 5 | Addition with negative numbers |
| `[0,0,0]` | 0 | Multiple iterations with unchanged sum |
| `[-2,-3]` | -5 | Sum can be negative |

**Takeaway:** defining `i` as **the count of processed elements** produces a natural invariant and clarifies both the stopping condition and array access indices.

## 4. Example B — Finding the First Occurrence of the Minimum Value

This example adds an easily forgotten constraint: when multiple equal minimum values exist, return the **index of the first occurrence**.

### 4.1. Specification

**Precondition:** array `a` contains at least one integer.  
**Postcondition:** the function returns an index `best` satisfying:

\[
0\le \text{best}<n,\quad
a[\text{best}]\le a[j]\ \forall j,
\]

and if multiple indices achieve the minimum value, `best` is the smallest such index.

For an empty array, we explicitly raise `ValueError` instead of returning a non-existent index.

```python
def first_min_index(a: list[int]) -> int:
    if not a:
        raise ValueError("Array must have at least one element")

    n = len(a)
    best = 0
    i = 1

    while i < n:
        if a[i] < a[best]:
            best = i
        i += 1

    return best
```

The comparison uses **strict** `<`, not `<=`, so an equal minimum does not overwrite the first index.

### 4.2. Choosing the Invariant

At the start of each iteration:

\[
I:\quad
1\le i\le n
\]

and `best` is **the first index holding the minimum value in the prefix** `a[0:i]`.

Written more precisely:

\[
0\le\text{best}<i,
\quad a[\text{best}]\le a[j]\ \forall\,0\le j<i,
\]

together with the requirement that no index `j<best` satisfies `a[j]=a[best]`.

**Initialization:** at `i=1`, the prefix has only `a[0]`; `best=0` is necessarily the first index of the minimum value.

**Maintenance:** assume `best` is right for `a[0:i]`. When inspecting `a[i]`:

- If `a[i]<a[best]`, the new element is a strictly new minimum, so set `best=i`.
- If `a[i]≥a[best]`, the minimum value and its first index do not change, so keep `best`.

After incrementing `i`, the invariant holds for the new prefix `a[0:i]`.

**Termination:** when `i=n`, the processed prefix is the whole array; by the invariant, the returned index satisfies the specification.

**Termination guarantee:** `V=n-i` decreases by 1 each iteration. Accessing `a[i]` is valid because the loop condition is `i<n`, and `a[best]` is valid by the invariant.

### 4.3. A Tiny Bug That Changes Specification Semantics

If you write:

```python
if a[i] <= a[best]:
    best = i
```

then for `a=[2,2,1,1]` the function returns index `3`, whereas the specification requires index `2`. The value at the returned index is still the minimum, so **tests checking only the value** would miss the bug; tests must check **the index**.

Useful test cases:

| Array | Expected Index | Reason |
|---|---:|---|
| `[5]` | 0 | Single element |
| `[3,1,4]` | 1 | Minimum in middle |
| `[1,2,3]` | 0 | Minimum at start |
| `[5,4,1]` | 2 | Minimum at end |
| `[2,2,1,1]` | 2 | Two equal minimums |
| `[-3,-3]` | 0 | Preserves first occurrence |
| `[]` | `ValueError` | Violates precondition |

## 5. Example C — Proving Loops in Insertion Sort

Sorting loops are harder because the state to prove is not a single scalar variable: we must show both which elements are ordered and that original elements are neither lost nor duplicated.

### 5.1. Insertion Sort Algorithm

Idea: the front of the sequence is already sorted; take the next element as `key`, shift elements greater than it to the right, and insert `key` into the resulting slot.

```python
def insertion_sort_in_place(a: list[int]) -> None:
    n = len(a)
    i = 1

    while i < n:
        key = a[i]
        j = i - 1

        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1

        a[j + 1] = key
        i += 1
```

The function mutates `a` in place without copying and returns `None`. Empty arrays and single-element arrays skip the outer loop, which is right because they are already sorted.

### 5.2. Outer Loop Invariant

Immediately before checking `while i<n`:

1. `1≤i≤n` when `n≥1` (when `n=0` the loop does not run; empty case handled separately).
2. Prefix `a[0:i]` **is sorted in non-decreasing order**.
3. Prefix `a[0:i]` contains **the exact same elements, including multiplicities**, as the first `i` elements of the original array.
4. Positions `a[i:n]` still match the corresponding positions of the original array.

Both properties 2 and 3 are necessary. Knowing only "the prefix is ordered" is insufficient: a buggy algorithm could delete one element and duplicate another while leaving the prefix sorted.

**Initialization:** for `n≥1`, `i=1`, a one-element prefix is trivially sorted, contains the exact original first element, and the suffix is untouched.

**Maintenance:** assume `a[0:i]` is sorted. Set `key=a[i]`. The inner loop shifts elements greater than `key` one slot right while keeping `key` in a local variable. When the inner loop finishes, `key` is inserted at `j+1`:

- Every element left of the insertion point is at most `key`.
- Every element shifted right is strictly greater than `key` and retains its prior relative order.
- Each element in `a[0:i+1]` occurs the same number of times as before insertion; `key` is placed back into the array.
- Positions `i+1` onward are untouched.

Hence `a[0:i+1]` is sorted and has the same multiset of elements as the original prefix. After incrementing `i`, the outer loop invariant is preserved.

**Termination:** when `i=n`, the full array `a[0:n]` is sorted and holds the exact original elements. That is the postcondition.

**Termination guarantee:** the outer loop has `n-i` decreasing by 1 per iteration. The inner loop has `j+1` decreasing by 1 per iteration because `j-=1`. The guard `j≥0` ensures `a[j]` never reads before index 0.

**Stability:** the shift condition is `a[j]>key`, so equal elements keep their original relative order in this insertion sort. Changing it to `>=` can break stability.

### 5.3. Trace Example

For `a=[4,2,2,3]`:

| Outer iteration | `key` | Sorted prefix after iteration | Whole array after iteration |
|---|---:|---|---|
| `i=1` | 2 | `[2,4]` | `[2,4,2,3]` |
| `i=2` | 2 | `[2,2,4]` | `[2,2,4,3]` |
| `i=3` | 3 | `[2,2,3,4]` | `[2,2,3,4]` |

**Complexity:** best-case time `O(n)` when already non-decreasing; worst-case and average-case `O(n²)` comparisons/shifts. Auxiliary memory for this in-place algorithm is `O(1)`, excluding the input array.

## 6. Example D — Two-Boundary Invariant in Binary Search

A common bug in binary search is choosing the wrong invariant for the two boundaries, especially when the array has duplicate elements or lacks the target value.

Consider the concrete problem **`lower_bound(a, x)`**:

> Given an array `a` sorted in non-decreasing order, find the first index where `a[i]≥x`. If no such index exists, return `len(a)`.

This is a **first-index-satisfying-condition** problem, distinct from finding just any index equal to `x`.

### 6.1. Half-Open Interval Implementation

```python
def lower_bound(a: list[int], x: int) -> int:
    lo = 0
    hi = len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo
```

**Precondition:** `a` is sorted in non-decreasing order. The algorithm does not verify this precondition itself.

**Postcondition:** returns `p` in `[0,n]` such that every `j<p` has `a[j]<x` and every `j≥p` has `a[j]≥x`.

### 6.2. Choosing the Two-Boundary Invariant

At the start of each iteration, simultaneously maintain:

\[
0\le lo\le hi\le n,
\]

\[
\forall j<lo:\quad a[j]<x,
\]

\[
\forall j\ge hi\text{ with }j<n:\quad a[j]\ge x.
\]

Meaning: everything **to the left of `lo`** is strictly below the threshold; everything **from `hi` onward** already meets the threshold. The answer still lies within `[lo,hi]`.

**Initialization:** `lo=0`, `hi=n`. Both confirmed regions are empty, so the "for all elements in the region" clauses hold vacuously.

**Maintenance:** while `lo<hi`, `mid=lo+(hi-lo)//2` always lies in `[lo,hi)`, so `a[mid]` is safe to access.

- If `a[mid]<x`, since `a` is sorted, all positions from `lo` through `mid` are strictly less than `x`. Setting `lo=mid+1` cannot skip the answer.
- If `a[mid]≥x`, all positions from `mid` up to `hi` are at least `x`. Setting `hi=mid` cannot skip the first qualifying index.

Both confirmed regions expand or keep their property, preserving the invariant.

**Termination:** when `lo=hi=p`, every position `<p` has value `<x` and every position `≥p` has value `≥x`. Thus `p` is the first qualifying index, or `n` if none exists.

**Termination guarantee:** `V=hi-lo` is a non-negative integer. When the loop runs, `lo≤mid<hi`. Setting `lo=mid+1` increases `lo`; setting `hi=mid` decreases `hi`. In both branches, `V` strictly decreases.

### 6.3. Mandatory Test Cases

| `a` | `x` | Result | What Is Checked |
|---|---:|---:|---|
| `[]` | 5 | 0 | Empty array |
| `[2]` | 2 | 0 | Equal right at first element |
| `[2]` | 3 | 1 | No element meets threshold |
| `[1,2,2,2,5]` | 2 | 1 | Returns **first** index among duplicates |
| `[1,2,2,2,5]` | 3 | 4 | Target absent, larger element exists |
| `[1,2,2,2,5]` | 0 | 0 | Threshold smaller than all elements |
| `[1,2,2,2,5]` | 9 | 5 | Threshold larger than all elements |

**Counterexample bug:** replacing `a[mid]<x` with `a[mid]≤x` skips past values equal to `x` and returns **the first position strictly greater than `x`**. For `a=[2,2,2]`, `x=2`, the buggy result is 3 instead of 0.

**Complexity:** `O(log(n+1))` comparisons and `O(1)` auxiliary space. In fixed-width integer languages, `mid=lo+(hi-lo)//2` prevents overflow from `lo+hi`.

## 7. Deriving Test Cases Directly from the Invariant

Tests are high-value when each case targets an assumption the proof relies on or a likely coding mistake. Use this table to design tests:

| Part of Proof | Recommended Test Cases | Bugs Typically Caught |
|---|---|---|
| Initialization | Empty array, single-element array | Accessing uninitialized data; wrong initial state |
| Maintenance | Negatives, equal values, increasing/decreasing | Wrong variable update; missing branch |
| Termination | Answer at start/end boundary or absent | `<` vs `<=` bugs, skipping the last element |
| Precondition | Invalid inputs if API specifies handling | Missing validation, meaningless output |
| Decreasing quantity | Bounds differing by 1; long sequences | Infinite loop, interval failing to shrink |
| Data preservation | Arrays with duplicates during sorting | Duplicating, dropping elements, losing stability |
| Scalability | Large `n` within allowed limits | Excessive slowness, overflow, or OOM |

**Small counterexamples** are remarkably effective: `[]`, `[x]`, `[x,x]`, or `[x,y,x]` isolate bugs far faster than a random array of thousands of elements.

### 7.1. Checking Invariants at Runtime

During learning or debugging, you can turn invariants into `assert` checks:

```python
def sum_array_checked(a: list[int]) -> int:
    n = len(a)
    i = 0
    total = 0

    while i < n:
        assert 0 <= i <= n
        assert total == sum(a[:i])  # Check invariant

        total += a[i]
        i += 1

    assert i == n
    assert total == sum(a)
    return total
```

This is a **runtime checking tool**, not a proof. A test checks only the specific path executed. Moreover, `sum(a[:i])` slices and re-sums prefixes, inflating cost; such checks belong in debugging rather than benchmarking the original algorithm. In Python, `assert` statements can also be stripped under optimization mode `-O`; never rely on them for mandatory input validation.

### 7.2. Differential Testing Against a Known Baseline

For binary search, an easy-to-verify baseline is a left-to-right linear scan:

```python
def linear_lower_bound(a: list[int], x: int) -> int:
    for i, value in enumerate(a):
        if value >= x:
            return i
    return len(a)
```

Although `O(n)`, the baseline is trivial to verify against the invariant. We can generate all short arrays over a small value domain, **sorting before calling `lower_bound`** since that is its precondition:

```python
from itertools import product

values = (-2, -1, 0, 1, 2)

for n in range(6):
    for sample in product(values, repeat=n):
        a = list(sample)

        # Verify sum against standard library.
        assert sum_array(a) == sum(a)

        # Verify sorting and element preservation.
        work = a.copy()
        insertion_sort_in_place(work)
        assert work == sorted(a)

        # Verify first index of minimum value.
        if a:
            expected = min(range(n), key=lambda i: a[i])
            assert first_min_index(a) == expected
        else:
            try:
                first_min_index(a)
            except ValueError:
                pass
            else:
                raise AssertionError("Empty array must raise ValueError")

        # Verify lower_bound only on sorted arrays.
        ordered = sorted(a)
        for x in range(-3, 4):
            assert lower_bound(ordered, x) == linear_lower_bound(ordered, x)
```

This is **exhaustive testing over a chosen small domain**, not a proof for all integers or all lengths. Yet it is very effective at catching off-by-one errors and duplicate handling bugs.

### 7.3. Limitations of Testing

- Testing cannot prove correctness on **all** inputs; it provides evidence only for the tested inputs and environment.
- If both the baseline and optimized function share the same false assumption, differential testing will still agree. Write an independent specification and check additional properties.
- Code can still fail due to overflow, indexing errors, concurrent mutation of inputs, or language details even when the math on paper is sound.
- Performance tests must separate algorithmic cost from file I/O, networking, memory allocation, and environment setup.

## 8. Hands-On Practice

### Exercise 1 — Counting Positive Elements

Write `count_positive(a)` returning the count of elements strictly greater than 0 in an integer array, including empty arrays.

Submission requirements:

1. Pseudocode or program using a single `while` loop.
2. Invariant at the start of each iteration, specifying exactly how many elements have been examined and how many positive elements counted.
3. Three proof steps and a decreasing quantity.
4. At least six test cases, covering `[]`, negative indices, all negatives, all zeros, all positives, and mixed values.

**Invariant hint:** at loop head, `0≤i≤n` and `count` equals the number of indices `j` in `[0,i)` satisfying `a[j]>0`.

### Exercise 2 — Checking Palindromes with Two Pointers

A string is a palindrome if reading left-to-right and right-to-left yields the exact same characters. In this exercise, **preserve letter case and whitespace**, without stripping accents or normalizing text.

Write `is_palindrome(s)` with `left=0` and `right=len(s)-1`. While `left<right`, compare characters at both ends. If they differ, return `False`; if equal, move both ends inward. If the loop terminates, return `True`.

Prove the invariant:

> At the start of each iteration still running, all symmetric character pairs outside `[left,right]` have been checked and are equal.

Identify a decreasing quantity, test `""`, `"a"`, `"aa"`, `"aba"`, `"abba"`, `"abca"`, `"Aa"`, and explain why returning `False` early is valid.

### Exercise 3 — Fixing a Broken Binary Search

The code below is advertised as finding the first index `≥x` in a sorted array:

```python
def broken_lower_bound(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] <= x:
            lo = mid + 1
        else:
            hi = mid

    return lo
```

Do the following:

1. Provide at least **two counterexamples** with their actual wrong outputs.
2. Fix exactly **one comparison**.
3. Write the invariant for the two excluded regions.
4. Prove `hi-lo` decreases and no out-of-bounds access occurs.
5. Write test cases with multiple elements equal to `x` and with `x` absent.

### Exercise 4 — Checking Element Preservation in Sorting

Suppose a student writes only the invariant "`a[0:i]` is sorted". Give an erroneous update that keeps the prefix ordered while **changing the frequencies of values**. Then add the condition "preserves the multiset of elements" and explain why the strengthened invariant rules out that buggy update.

Bonus reflection: if `a[j] >= key` is used to shift elements in insertion sort, is the value ordering still correct? How does stability change? How can you test that when elements share the same key yet carry distinct auxiliary data?

### Self-Assessment Rubric

| Criterion | Completed When |
|---|---|
| Contract | Preconditions, postconditions, and boundary rules are stated |
| Invariant | Stated precisely at **one location** in the loop with clear index ranges |
| Initialization | State verified prior to the first iteration |
| Maintenance | All update branches and index bounds analyzed |
| Termination | Result deduced from invariant and exit condition |
| Stopping | Non-negative integer quantity shown to decrease strictly |
| Testing | Includes normal, empty, single-element, duplicate, and counterexample cases |
| Trade-offs | States time, space, and limitations of runtime checks |

## 9. Connections to Operating Systems, Networks, and Databases

Loop invariants are not limited to algorithm exercises.

**Reading files or network streams:** when reading a message of length `L` in chunks, a useful invariant is `0≤received≤L` and `buffer` holds the exact first `received` bytes of the message. Every read must inspect the actual byte count returned, handle zero-byte reads or connection errors, and guarantee progress. Never assume a single read returns all `L` bytes.

**Data pagination:** when fetching result pages sequentially from an API or database, an invariant might be "`output` contains exactly the records from confirmed pages, with no duplicates from reprocessing". If underlying data mutates during pagination, a naive `offset` can skip or duplicate records; the specification must state the ordering and consistency guarantees required.

**Transactional data updates:** before and after every transaction, data constraints must hold. For instance, in a simple transfer model without fees or money creation/destruction, total balance must remain constant. Correctness of a computation loop **does not automatically ensure** correctness under concurrent updates; transactions and consistency isolation are needed.

**Testing and performance:** runtime `assert` invariant checks consume time and memory. In optimized code, use proofs to pick the right structure, tests to catch implementation bugs, and retain runtime checks only where they enhance system safety.

## 10. Mistakes to Avoid

- **Saying "everything is processed correctly" without defining what correct means.** You cannot prove or test vague statements.
- **Proving an invariant while forgetting preconditions.** Binary search fails on unsorted arrays; finding a minimum needs a rule for empty arrays.
- **Choosing an overly weak invariant.** "Prefix is sorted" is insufficient for sorting correctness if elements can vanish.
- **Choosing the wrong point in the loop.** The invariant at the loop head differs from a statement about intermediate state between two assignments.
- **Forgetting to prove termination.** A loop can preserve a property forever without ever reaching an answer.
- **Testing only random inputs.** Empty inputs, single-element arrays, duplicates, and boundary answers catch bugs faster.
- **Treating test runs as a proof.** Passing a million inputs does not rule out a bug on an untested input.
- **Ignoring numeric type semantics.** Mathematical sums can overflow program integer types; specify value domains and representations.

## Practice Conclusion

A loop invariant answers: **"After each step, what do we know for sure?"**. The **initialization – maintenance – termination** proof explains why the final state satisfies the requirement; the **decreasing quantity** explains why the loop reaches that state. Test cases derived from the invariant clauses uncover implementation mistakes, especially at boundaries, duplicates, and comparisons.

This is a foundational skill in computer science: using logic to keep algorithms correct, using data structures and complexity analysis to make them efficient, and using tests to verify concrete programs in practical settings.
