# Proving Recursive Algorithms by Induction

A recursive function calls itself to solve a smaller problem. When a function returns the right result on a few examples, we still do not know whether it works for **all valid inputs**. In particular, a bug in the stopping condition or problem-size reduction may surface only on large inputs or boundary cases.

**Mathematical induction** provides a systematic proof method: establish the result in the base case, assume calls on smaller problems are right, and then prove the current call is also right. To prove a recursive algorithm **totally correct**, we must also show that the recursion **actually terminates**.

This lesson belongs to the **Program Correctness** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Its content connects computational thinking, logic, algorithms, data structures, and complexity to program behavior on operating systems, networks, and databases. The focus is **how to reason about correctness**, not merely how to write recursive syntax.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **partial correctness**, **termination**, and **total correctness**.
2. Write a **function contract** with input domain, preconditions, postconditions, and algorithmic assumptions.
3. Apply **weak/ordinary induction**, **strong induction**, and **structural induction** to different types of recursion.
4. Prove that every recursive call applies to a problem **smaller under a clearly defined measure**.
5. Prove correctness of recursive algorithms such as factorial, summation, binary search, merge sort, and Euclid's algorithm.
6. Distinguish **correctness proofs** from **time/space analysis** and from **testing on a finite dataset**.
7. Recognize common reasoning mistakes: overly weak inductive hypotheses, missing base cases, failing to shrink size, and ignoring mutated data.

## 2. Recursion Viewed Through Program Contracts

Consider the factorial function:

```python
def factorial(n: int) -> int:
    if n == 0:
        return 1
    return n * factorial(n - 1)
```

For `n = 4`, the function executes calls `factorial(4)`, `factorial(3)`, `factorial(2)`, `factorial(1)`, `factorial(0)` and returns results back up. Intuition suggests `4! = 24`. Yet to prove the function **correct**, we must specify:

- **Valid input:** `n` is a non-negative integer.
- **Desired output:** `factorial(n) = n!`, with `0! = 1`.
- **Stopping condition:** case `n = 0` makes no further recursive calls.
- **Progress condition:** when `n > 0`, the sub-call receives `n - 1`, smaller than n.

If `n = -1` were allowed without checking, the call sequence `-1, -2, -3, ...` would never reach `n = 0`. Therefore, a proof valid only on `n ≥ 0` **does not** prove the program right for all integers.

### 2.1. Preconditions and Postconditions

A **precondition** describes the input state allowed to be assumed. A **postcondition** states what must hold when the program completes per contract.

Example:

```text
Function: factorial(n)
Precondition: n is an integer, n >= 0
Postcondition: returns n!
Termination: for every valid n, the number of calls is finite
```

This can be written in a form reminiscent of a **Hoare triple**:

```text
{ n is a non-negative integer }  factorial(n)  { result = n! }
```

This notation does not by itself prove the program right. It clarifies **what must be proven**; reasoning about computation steps and termination is still needed.

### 2.2. Recursive Calls Are Proven as a Conditional Hypothesis

In a proof, we do not say “the function calls itself so it must be right”. We say:

> Suppose calls on **smaller and valid problems** return the right result. Then, do the remaining steps of the current call produce the right result?

The inductive hypothesis **must not be applied arbitrarily** to calls of the same size, larger size, or outside the precondition domain. This is the single most important rule of reasoning about recursion.

## 3. Partial Correctness Differs from Total Correctness

These two statements are not equivalent:

1. **Partial correctness:** if the program terminates normally, its result satisfies the postcondition.
2. **Termination:** the program actually terminates on every input satisfying the precondition.

**Total correctness = partial correctness + termination** within the stated execution model and contract.

Example:

```python
def bad_factorial(n: int) -> int:
    if n == 0:
        return 1
    return n * bad_factorial(n)
```

If `n > 0`, the function calls itself **with n unchanged**. We cannot apply the inductive hypothesis to `n - 1` because the source code does not make that call. On any positive input, the function does not terminate normally in an ideal recursion model; in real Python, it hits the recursion depth limit and raises an exception.

A partial-correctness statement can become **vacuously true** when a program never returns a result. Thus a trustworthy proof must not omit termination.

### 3.1. “Termination” in Mathematics and in Execution Environments

A mathematical proof may show an algorithm takes **finitely many steps** on every valid input. That does not guarantee the program runs successfully in an environment with:

- **Stack depth** limits.
- **Memory** or time limits.
- **Fixed-width** integer types and overflow risk.
- I/O, network, OS errors, or concurrently mutated data.

When proving, state the **computation model** clearly (such as non-overflowing mathematical integers, sufficient resources, immutable input data). Only then evaluate additional implementation-level guarantees.

## 4. Review of Mathematical Induction

### 4.1. Ordinary / Weak Induction

To prove proposition `P(n)` holds for all integers `n ≥ n₀`, perform:

**Base step:** prove `P(n₀)` holds.

**Inductive step:** for an arbitrary `n ≥ n₀`, **assume `P(n)` holds** and prove `P(n+1)` holds.

Example, prove:

```text
1 + 2 + ... + n = n(n+1)/2 for n >= 0
```

- Base `n = 0`: the empty sum equals 0; the formula also gives 0.
- Assume the formula holds at n.
- At `n+1`:

```text
1 + 2 + ... + n + (n+1)
= n(n+1)/2 + (n+1)
= (n+1)(n+2)/2.
```

Thus the formula holds for all `n ≥ 0`. In algorithm proofs, analogous reasoning transitions from **right on sub-calls** to **right on the parent call**.

### 4.2. Strong Induction

With strong induction, to prove `P(n)`, we may assume:

```text
P(n₀), P(n₀+1), ..., P(n-1) all hold.
```

This is useful when a call at size n does not necessarily invoke size `n - 1` alone, and instead can invoke **multiple smaller sizes**, such as two halves in merge sort or `n - 1` and `n - 2` in Fibonacci.

Weak and strong induction have equal proving power on natural numbers when used properly. Strong induction simply lets us **write hypotheses better suited** to divide-and-conquer or multi-branch algorithms.

### 4.3. Structural Induction

Not all recursive data is best described by a single number n. Lists, binary trees, and syntax expressions have **structure built from substructures**.

For example, a binary tree can be:

```text
Tree = Empty
     | Node(value, left_tree, right_tree)
```

To prove a property for every finite tree:

1. Prove the property holds for `Empty`.
2. Assume it holds for `left_tree` and `right_tree`.
3. Prove it holds for `Node(value, left_tree, right_tree)`.

This is **induction along data construction**. It fits tree traversals, node counting, and height computation very naturally.

## 5. Relationship Between Recursive Calls and Inductive Steps

Code and proof elements can be placed side by side:

| In a recursive algorithm | In the proof |
| --- | --- |
| Base case with no recursive call | **Base step** |
| Call on smaller input | **Inductive hypothesis** applied to child input |
| Combining sub-call results | **Inductive step** |
| Size decreasing toward a well-ordered domain | **Termination proof** |
| Validating input eligibility | **Precondition** for every call |
| Checking or returning desired value | **Postcondition** |

A reasoning diagram:

```mermaid
flowchart TD
    A["Problem of size n"] --> B{"Is it a base case?"}
    B -->|Yes| C["Compute directly and prove right"]
    B -->|No| D["Generate smaller subproblems"]
    D --> E["Apply inductive hypothesis to sub-calls"]
    E --> F["Combine results; prove postcondition"]
    F --> G["Prove measure decreases and no infinite recursion"]
```

The diagram emphasizes two independent obligations: **result is right if sub-calls are right**, and **call chains must reach a base case**.

## 6. Template for Proving a Recursive Algorithm

A reusable presentation structure:

### 6.1. Define the Statement to Prove

State `P(x)` explicitly: “For valid input x, the function returns a result satisfying specification S(x)”.

If x is an array, state clearly whether the array may be empty, whether it may be modified in place, and whether relative order of equal elements must be preserved.

### 6.2. Choose a Decreasing Measure

Define `μ(x)` as a **measure** (*ranking function/variant*), typically a non-negative integer:

```text
μ(x) >= 0.
Every sub-call x' satisfies μ(x') < μ(x).
```

Examples:

- Factorial: `μ(n) = n`.
- Binary search: `μ(lo, hi) = hi - lo`.
- Merge sort: `μ(a) = len(a)`.
- Counting tree nodes: `μ(tree) = node count`.
- Euclid: when `b > 0`, `μ(a,b) = b`, since remainder is smaller than b.

Since no infinite descending chain exists in non-negative integers, recursion will reach a base case provided each step does finite work.

### 6.3. Prove Base Cases

Inspect the code on every input that can halt directly. For instance, if a function has two base branches `n = 0` and `n = 1`, prove **both**; missing one branch can leave a hole.

### 6.4. State the Domain-Accurate Inductive Hypothesis

Assume the function is **right for smaller sub-inputs** satisfying the precondition. If the program makes a sub-call with wrong type, out of range, or the exact same size, that hypothesis may not be used.

### 6.5. Prove the Inductive Step

Analyze every branch:

- Which **subproblems** does the algorithm create?
- By the hypothesis, what properties do sub-call results have?
- How do the remaining steps **turn sub-results into the right result for the original problem**?
- Is any element omitted, double-counted, or unintentionally mutated?

### 6.6. Complete the Termination Proof and Conclude

Show the measure decreases, stays non-negative, and every call chain reaches a base case. Conclude **total** correctness within the stated input range, arithmetic model, and resources.

## 7. Example 1: Proving the Factorial Function

**Problem:** for non-negative integer `n`, compute `n!`:

```text
0! = 1
n! = n × (n-1)! if n >= 1
```

Implementation with input validation:

```python
def factorial(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")

    if n == 0:
        return 1
    return n * factorial(n - 1)


assert factorial(0) == 1
assert factorial(1) == 1
assert factorial(4) == 24
assert factorial(6) == 720
```

### 7.1. Inductive Statement

`P(n)`: “`factorial(n)` returns exact `n!` for `n ≥ 0`”.

**Base `n = 0`:** the function returns 1, which equals `0!`.

**Inductive hypothesis:** for `n ≥ 1`, assume `factorial(n-1) = (n-1)!`. Sub-input `n-1` is a non-negative integer, hence valid.

**Inductive step:** the function returns:

```text
n × factorial(n-1)
= n × (n-1)!        (inductive hypothesis)
= n!                (definition of factorial)
```

Therefore `P(n)` holds if `P(n-1)` holds. Combined with the base case, `P(n)` holds for all `n ≥ 0`.

### 7.2. Termination Proof

For `n > 0`, the sub-call receives `n-1`. The sequence:

```text
n, n-1, n-2, ..., 1, 0
```

strictly decreases and consists of non-negative integers. After exactly n decrements, we reach `n=0`, a base branch making no further calls. Thus the function halts in a model with sufficient resources.

### 7.3. Algorithm Cost

From the code:

```text
T(0) = O(1)
T(n) = T(n-1) + O(1), for n >= 1
```

If each multiplication is viewed as a constant-cost operation, `T(n) = O(n)` and recursion stack is `O(n)`. **That is complexity analysis**, separate from proving it returns exact `n!`.

For very large integers, multiplication cost depends on bit count; total bit-level cost is no longer simply `O(n)`. In Python, large n can also hit the recursion limit, even though the mathematical formula holds.

## 8. Example 2: Summing from 1 to n

We want to compute:

```text
S(n) = 1 + 2 + ... + n, for n >= 0.
S(0) = 0.
```

Recursive function:

```python
def sum_to(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n == 0:
        return 0
    return n + sum_to(n - 1)


assert sum_to(0) == 0
assert sum_to(1) == 1
assert sum_to(5) == 15
```

We want to prove a **stronger postcondition**:

```text
sum_to(n) = n(n+1)/2.
```

**Base:** `sum_to(0) = 0 = 0×1/2`.

**Inductive step:** assume `sum_to(n-1) = (n-1)n/2` for `n ≥ 1`. Then:

```text
sum_to(n)
= n + sum_to(n-1)
= n + (n-1)n/2
= n(n+1)/2.
```

**Termination:** measure n decreases by 1 down to 0. Hence the function returns the exact formula for all valid inputs.

### 8.1. Why State the Inductive Statement Explicitly?

If we only state “`sum_to(n)` returns **an integer**”, that hypothesis is too weak to prove the sum formula. The inductive hypothesis must be **strong enough to imply the postcondition** of the parent step.

When proving multiple properties at once, we may need to **strengthen the statement** by additionally proving an invariant or auxiliary property. This is a common skill shared between recursion proofs and loop-invariant proofs.

## 9. Example 3: Recursive Binary Search

**Problem:** given an array `a` **sorted non-decreasingly** and a value `target`, return **an index** with `a[index] = target`, or `None` if absent.

We use the **half-open** interval `[lo, hi)`: including lo and excluding hi.

### 9.1. Implementation

```python
from collections.abc import Sequence


def binary_search(a: Sequence[int], target: int) -> int | None:
    """Requires a non-decreasing; returns an index or None."""
    def search(lo: int, hi: int) -> int | None:
        if lo >= hi:
            return None

        mid = lo + (hi - lo) // 2
        if a[mid] == target:
            return mid
        if a[mid] < target:
            return search(mid + 1, hi)
        return search(lo, mid)

    return search(0, len(a))


assert binary_search([], 7) is None
assert binary_search([1, 3, 5, 7, 9], 5) == 2
assert binary_search([1, 3, 5, 7, 9], 4) is None
assert binary_search([2], 2) == 0

duplicates = [1, 2, 2, 2, 4]
index = binary_search(duplicates, 2)
assert index is not None and duplicates[index] == 2
```

This algorithm **finds an index**, not guaranteeing the first occurrence among duplicates. The function also **does not self-check** the sorted precondition; calling it on an unsorted array invalidates the proof basis.

### 9.2. Subproblem Invariant

For call `search(lo, hi)`, we need the proposition:

> In a sorted array, `search(lo, hi)` returns an index j in `[lo, hi)` with `a[j]=target` if one exists; otherwise it returns `None`.

This statement is **stronger** than merely saying the outermost call works: it applies to **every valid sub-interval**. That lets us invoke it when recursing into the left or right half.

### 9.3. Strong Induction on Interval Length

Let `k = hi - lo`.

**Base `k = 0`:** the interval is empty, so no target index exists; the function returns `None`, right.

**Inductive step:** consider an interval with `k > 0` and assume the proposition holds for all intervals of length smaller than k.

Pick `mid` inside the interval.

- If `a[mid] == target`, return mid; the result is clearly a valid index.
- If `a[mid] < target`, since the array is non-decreasing, for all `j ≤ mid` in the interval, `a[j] ≤ a[mid] < target`. No solution exists in the left half or at mid. The remaining subproblem is exactly `[mid+1, hi)`.
- If `a[mid] > target`, for all `j ≥ mid` in the interval, `a[j] ≥ a[mid] > target`. No solution exists at mid or in the right half. The remaining subproblem is exactly `[lo, mid)`.

Both sub-intervals have length **smaller than k**, so by the inductive hypothesis, the sub-call returns the right index or `None` matching that interval's contents.

Because discarded portions **definitely do not contain target**, the sub-call's result is also the right result for the parent call. Thus the proposition holds for k.

### 9.4. Termination Proof and Complexity

For `lo < hi`:

```text
mid = lo + floor((hi-lo)/2).
```

When calling the left half `[lo,mid)`, length is smaller than `hi-lo`. When calling the right half `[mid+1,hi)`, length is also smaller. Measure `k≥0` strictly decreases, so recursion terminates.

Interval length shrinks by roughly half at each step. With constant-time array access and comparison:

```text
T(n) = T(floor(n/2)) + O(1) = O(log n)
```

Stack depth is also `O(log n)`. Do not confuse **the function is right because discarding elements is proven safe** with **the function is fast because interval size roughly halves**: those are two separate arguments.

## 10. Example 4: Merge Sort and Two Properties to Prove

**Merge sort** splits an array into two parts, recursively sorts each part, and merges the two sorted parts.

A proof **only stating the output is ascending** is **insufficient**: an algorithm returning an empty array for every input is also “sorted” yet loses data!

A complete postcondition requires at least:

1. **Sorted:** output is non-decreasing.
2. **Permutation:** output is a **multiset permutation** of the input; no elements lost, added, or duplicated.

### 10.1. Merging Two Sorted Sequences

```python
from collections.abc import Sequence


def merge(left: Sequence[int], right: Sequence[int]) -> list[int]:
    """Precondition: left, right are non-decreasing."""
    i, j = 0, 0
    result: list[int] = []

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


def merge_sort(values: Sequence[int]) -> list[int]:
    if len(values) <= 1:
        return list(values)

    mid = len(values) // 2
    left = merge_sort(values[:mid])
    right = merge_sort(values[mid:])
    return merge(left, right)


assert merge_sort([]) == []
assert merge_sort([4]) == [4]
assert merge_sort([5, 1, 4, 1, 3]) == [1, 1, 3, 4, 5]
assert merge_sort([9, 7, 5, 3, 1]) == [1, 3, 5, 7, 9]
```

### 10.2. Supporting Proof: `merge` Is Right

Given two sorted sequences `L` and `R`, we prove `merge(L,R)` creates a non-decreasing sequence containing all elements of both sequences.

A **loop invariant** in `merge`:

> After each iteration, `result` contains the first `i` elements of L and first `j` elements of R in non-decreasing order; every unpicked remaining element is no smaller than the last element of result (if result is non-empty).

**Initialization:** `result=[]` and `i=j=0`; invariant holds.

**Maintenance:** since both L and R are sorted, the two first unpicked elements are the two smallest candidates among remaining elements. Pick the smaller-or-equal one, append to result, and increment exactly one index. Invariant stays true.

**Termination:** when one sequence runs out, the remainder of the other sequence is already sorted and no smaller than the last element of result. Appending the tail yields an ordered result; every input element is taken exactly once.

Thus `merge` is right for two sorted inputs. This is the **lemma** needed inside the inductive proof of `merge_sort`.

### 10.3. Strong Induction on Size n

Let `P(n)`: “For every array `values` of length n, `merge_sort(values)` returns a non-decreasing sequence that is a permutation of `values`”.

**Base `n=0`, `n=1`:** the function returns a copy of the input. Empty or one-element sequences are already sorted; no element changes.

**Inductive step:** consider `n≥2`, assuming `P(k)` holds for all `k<n`.

The array is split at `mid = floor(n/2)`. The two halves have lengths:

```text
floor(n/2) and ceil(n/2).
```

Since `n≥2`, both lengths are **strictly smaller than n**. By the hypothesis, sub-calls return two sorted sequences preserving occurrence counts of each element within each half.

By the `merge` lemma, merging them gives a non-decreasing sequence containing the exact elements from both halves. Since the two halves partition the original array, the output also contains the exact original elements with the same multiplicities.

Thus `P(n)` holds.

### 10.4. Termination Proof

The measure is `n=len(values)`. At `n≤1`, there are no sub-calls. At `n≥2`, both sub-calls have non-negative integer lengths **strictly smaller than n**. Every recursive branch halts, and the number of branches is finite. Thus the entire algorithm terminates.

### 10.5. Stability and Cost

The rule `left[i] <= right[j]` prefers the left half when **keys are equal**. If elements have sort keys and distinct identities, left-preference **preserves relative order** of equal-key elements, i.e., **stability** (*stable sort*), provided sub-calls are also stable.

In example code containing only integers, we observe value occurrence counts; testing stability requires elements carrying **key and identifier**.

With constant-cost comparisons, the time recurrence:

```text
T(n) = T(floor(n/2)) + T(ceil(n/2)) + O(n)
     = O(n log n).
```

Auxiliary memory of this implementation using intermediate arrays and slices reaches `O(n)` peak storage, with recursion stack `O(log n)`; slice-copying cost also contributes to total time. One must not take formulas of an **in-place** variant and assign them verbatim to every merge sort implementation.

## 11. Example 5: Euclid's Algorithm for Greatest Common Divisor

**Problem:** given two integers `a,b≥0`, not both 0, compute the **greatest common divisor** `gcd(a,b)`.

Euclid's algorithm uses the rules:

```text
gcd(a, 0) = a, for a > 0.
gcd(a, b) = gcd(b, a mod b), for b > 0.
```

### 11.1. Implementation

```python
def gcd_euclid(a: int, b: int) -> int:
    if (
        isinstance(a, bool) or isinstance(b, bool)
        or not isinstance(a, int) or not isinstance(b, int)
        or a < 0 or b < 0 or (a == 0 and b == 0)
    ):
        raise ValueError("a,b must be non-negative integers, not both 0")

    if b == 0:
        return a
    return gcd_euclid(b, a % b)


assert gcd_euclid(48, 18) == 6
assert gcd_euclid(18, 48) == 6
assert gcd_euclid(0, 7) == 7
assert gcd_euclid(13, 13) == 13
```

### 11.2. Core Lemma

For `b>0`, write division with remainder:

```text
a = qb + r, with 0 <= r < b.
```

A positive integer d is a **common divisor** of a and b if and only if **a is divisible by d and b is divisible by d**. Because:

```text
r = a - qb
a = qb + r
```

if both a and b are divisible by d, then r is also divisible by d; conversely, if both b and r are divisible by d, then a is also divisible by d. Therefore, the **set of positive common divisors** of `(a,b)` and `(b,r)` are equal. Both pairs share the same greatest common divisor:

```text
gcd(a,b) = gcd(b, a mod b).
```

This is the key to proving **correctness**; one cannot just say “recurse until b equals 0” while skipping why the answer is preserved.

### 11.3. Induction and Termination

We can use strong induction on `b` for `b≥0`.

**Base `b=0`:** since inputs are not both 0, `a>0`, and the function returns a, which equals `gcd(a,0)`.

**Inductive step `b>0`:** let `r=a mod b`, so `0≤r<b`. Assume the function is right for input pairs with second argument smaller than b. Then call `gcd_euclid(b,r)` returns `gcd(b,r)`; by the lemma, this equals `gcd(a,b)`. Thus the current step returns the right value.

**Termination:** the second argument forms a strictly decreasing sequence of non-negative integers while positive:

```text
b > r >= 0.
```

After finitely many steps, the second argument equals 0. Hence the function terminates.

Example:

```text
gcd(48,18)
→ gcd(18,12)
→ gcd(12,6)
→ gcd(6,0)
→ 6.
```

Euclid's modulo-division step count has a logarithmic bound in input size in a model counting each division as one operation; **bit complexity** of dividing large integers requires separate analysis.

## 12. Structural Induction: Counting Nodes in a Binary Tree

Many algorithms operate on **recursive data structures**: syntax trees, directory trees, expression trees, binary search trees.

Define a finite binary tree consisting of:

- `Empty`: empty tree.
- `Node(v, L, R)`: node holding v with left subtree L and right subtree R.

Define node count:

```text
size(Empty) = 0
size(Node(v,L,R)) = 1 + size(L) + size(R)
```

### 12.1. Python Implementation

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    value: int
    left: "Node | None" = None
    right: "Node | None" = None


def tree_size(root: Node | None) -> int:
    if root is None:
        return 0
    return 1 + tree_size(root.left) + tree_size(root.right)


tree = Node(10, Node(5), Node(20, Node(15), None))
assert tree_size(None) == 0
assert tree_size(tree) == 4
```

### 12.2. Structural Proof

Proposition: for every **finite, acyclic** binary tree, `tree_size` returns the exact node count.

**Base:** tree `None` has 0 nodes and the function returns 0.

**Structural hypothesis:** both subtrees L, R are already counted rightly.

**Structural step:** the newly rooted tree consists of **one root node** plus all nodes of L and R. Because a true tree shares no nodes between its two subtrees, total nodes equal `1+size(L)+size(R)`. The function returns this exact sum using the hypothesis for the two sub-calls.

**Termination:** every proper subtree has **fewer nodes** than the parent tree. Any descending chain of finite subtrees eventually hits `None`; thus the function halts in an unbounded-stack model.

### 12.3. An Important Assumption: Trees Are Not Arbitrary Graphs

If an object can reference back to **itself** or an ancestor, the structure has a **cycle** and the recursive function above can run forever. If two branches point to **a shared node**, we are handling a **directed graph** rather than a tree under the “each node appears in exactly one place” model; the function may count the same node multiple times.

To count **distinct nodes** of a graph, define a different problem and likely use a `visited` set. **Never take a tree proof and apply it to graphs with cycles or shared nodes.**

## 13. Multi-Call Recursion: Fibonacci and Strong Induction

Consider the Fibonacci sequence:

```text
F(0) = 0
F(1) = 1
F(n) = F(n-1) + F(n-2), for n >= 2.
```

Direct recursive function:

```python
def fib(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)


assert fib(0) == 0
assert fib(1) == 1
assert fib(7) == 13
```

### 13.1. Correctness Proof

Let `P(n)`: “`fib(n)` returns `F(n)`”.

**Two base cases:** `n=0` and `n=1` rightly return 0 and 1.

**Strong inductive step:** for `n≥2`, assume every `fib(k)` is right when `0≤k<n`. Both calls `fib(n-1)` and `fib(n-2)` have valid inputs smaller than n, so they return `F(n-1)` and `F(n-2)`. The function adds them, obtaining `F(n)` by definition.

**Termination:** in every non-base call, both `n-1` and `n-2` are smaller than n and non-negative; branches eventually reach n equal to 0 or 1. Because each node spawns at most two calls and depth is bounded by n, the call tree is finite.

### 13.2. Right Yet Potentially Very Slow

This naive function recomputes many values:

```text
fib(5)
├── fib(4)
│   ├── fib(3)
│   └── fib(2)
└── fib(3)
    ├── fib(2)
    └── fib(1)
```

`fib(3)` is computed repeatedly. The time recurrence:

```text
T(n) = T(n-1) + T(n-2) + O(1)
```

yields **exponential** growth (roughly `Θ(φ^n)` with `φ=(1+√5)/2` in a constant-cost operation model). Stack along a deepest branch uses `O(n)`.

Using **memoization** can cut computed subproblems from exponentially many down to n+1, giving `O(n)` time in a constant-cost addition model and requiring memory to store results. Yet caching is a **performance optimization**; correctness still rests on the recurrence relation and inductive hypothesis.

## 14. Choosing a Decreasing Measure When Recursion Is Not Simple

Not every algorithm has a parameter n decreasing directly by 1 unit. What must be proven is **no infinite descending call chain** under a **well-founded relation**.

### 14.1. Structural Length

For recursion over lists:

```text
solve([head] + tail) calls solve(tail).
```

The length of tail is one less than the original list.

For recursion over finite trees, **node count of a subtree** is strictly smaller than that of the parent tree, provided it is a tree under the defined structure.

### 14.2. An Index Interval

For binary search, `target` need not decrease; the search interval `hi-lo` decreases. That is why defining `[lo,hi)` cleanly makes the proof easier.

### 14.3. Multi-Component Measure

Some algorithms modify two variables where **neither decreases on every step**, yet lexicographic order can be used:

```text
μ(state) = (a, b), with a,b non-negative integers.
```

Each step must satisfy:

- `a' < a`; or
- `a' = a` and `b' < b`.

Then the pair decreases under lexicographic order on `ℕ×ℕ`, a relation with no infinite descending chains. Saying “overall it seems to progress” is insufficient; state the **exact ordering and measure**.

### 14.4. Mutual Recursion

Sometimes function A calls B and B calls A. One can prove **two propositions simultaneously** by induction.

Example:

```python
def is_even_rec(n: int) -> bool:
    if n == 0:
        return True
    return is_odd_rec(n - 1)


def is_odd_rec(n: int) -> bool:
    if n == 0:
        return False
    return is_even_rec(n - 1)
```

With **precondition n non-negative integer** on both functions, we prove simultaneously:

```text
E(n): is_even_rec(n) is True iff n is even.
O(n): is_odd_rec(n) is True iff n is odd.
```

Both base cases at `n=0` hold. For `n>0`, each function calls the other with `n-1`, using hypotheses for both E and O at smaller size. Measure n decreases, so both call chains halt. Proving E alone without knowing anything about O leaves the inductive step ungrounded.

## 15. Distinguishing Proof, Testing, and Empirical Evaluation

Three activities complement rather than replace each other:

| Activity | What does it prove or check? | Limitations |
| --- | --- | --- |
| **Mathematical proof** | A proposition holds for **all inputs in the assumed domain**, if reasoning is valid | Can fail if model does not mirror real program/infrastructure |
| **Testing** | Program executes rightly on **the run cases** | Does not automatically prove all inputs work |
| **Benchmarking** | Observed time, memory, and operation counts in an environment | Does not automatically prove correctness or worst-case bounds |

### 15.1. Test Cases Suited to Recursion

For a recursive function, check:

1. **Base cases** and cases right after base cases.
2. **Empty input**, single element, and special domain boundaries.
3. **Invalid inputs** per specified error policy.
4. **Large depth** to observe resource risks.
5. **Skewed structures** such as single-branch trees, or duplicates in sorting.
6. **General properties**: sorting loses no elements; search result points to right value; gcd divides both inputs.

### 15.2. Property-Based Testing

Certain invariants can be tested across many automatically generated inputs.

Example with merge sort:

```python
from collections import Counter


def verify_sort(values: list[int]) -> None:
    result = merge_sort(values)
    assert all(result[i] <= result[i + 1]
               for i in range(len(result) - 1))
    assert Counter(result) == Counter(values)


verify_sort([])
verify_sort([5, 1, 5, -2, 0])
verify_sort([1, 2, 3, 4])
```

These are **necessary conditions** on output. Even if tests pass on thousands of arrays, a recursive proof still needs to explain why **every** sub-call is right and why combining preserves those conditions.

### 15.3. Testing Must Not Silently Change Preconditions

If binary search demands a sorted array and a test passes an unsorted array, a wrong result is not a counterexample to the **stated theorem**; it is an input **outside the precondition**.

In real products, decide explicitly whether the function **rejects** unsorted data, **sorts first** before searching, or **requires the caller to guarantee** sortedness. Whichever option the proof applies to, contract and code must reflect that option.

## 16. Common Mistakes in Inductive Proofs for Recursion

| Mistake | Why invalid? | Fix |
| --- | --- | --- |
| “Function is right because I tested n=0..10.” | Only verifies finitely many cases. | State `P(n)`, prove base and inductive step. |
| Ignoring negative inputs when calls still allow them. | Recursion may never halt. | Set preconditions and handle bad inputs. |
| Assuming sub-calls are right for **all** inputs without proof. | Circular reasoning. | Assume right only on **valid smaller** inputs. |
| Failing to prove size decreases. | May recurse on same state infinitely. | Pick a strictly decreasing non-negative measure. |
| Proving only that function “returns a number”. | Postcondition too weak. | Prove **exact value or desired property**. |
| Proving only that output is sorted. | Function may drop or duplicate elements. | Prove both sorted and permutation. |
| Omitting a conditional branch. | Unanalyzed branch could be wrong. | Check all branches and all base cases. |
| Applying hypothesis to a subproblem failing precondition. | Inductive hypothesis does not apply. | Prove sub-inputs remain valid. |
| Confusing partial correctness proof with termination proof. | Program may never return a result. | Argue separately using a decreasing measure. |
| Applying a tree proof to cyclic graphs. | May loop infinitely or double-count. | Identify true data structure; add `visited` when needed. |
| Using mathematical integers when implementation overflows. | Model and program diverge. | Specify numeric types, check ranges/overflow risk. |
| Checking only return value while ignoring mutated state. | Program may cause out-of-contract side effects. | Add postconditions on state and input immutability. |

## 17. Extension: Do Sub-Calls Share Mutable State?

In many basic recursive functions, we assume each call receives its own data or read-only data. Yet some algorithms **mutate state in place**, such as backtracking, graph traversal with a `visited` set, or sorting an array slice directly.

Then, the inductive statement must fully express **pre-state and post-state**.

For example, an in-place sorting function must prove:

```text
Before call: slice a[lo:hi] holds a multiset of elements X.
After call:  that slice is non-decreasing,
             holds exact multiset X,
             elements outside the slice are unchanged.
```

If we prove only that the slice gets sorted, recursive calls could **overwrite external data** and violate the whole-function contract. In backtracking recursion, one must also prove **all temporary changes are undone** before returning to the parent call, except results intentionally saved separately.

### 17.1. Contract Scope and Correctness in Multi-Process Systems

A proof for a pure function on an immutable list **does not automatically guarantee** the result stays right if another process mutates the list while the function runs.

In systems with **databases or networks**, one must also specify:

- Is input read from a **consistent snapshot** or changing over time?
- Where is output written, and is writing **atomic**?
- If a request is retried due to a lost response, is the operation **idempotent**?
- Are I/O errors and exceptions covered in the **contract**?
- If the function needs unbounded resources in the mathematical model yet resources are finite in reality, how does the system handle it?

Recursive proofs are part of **program correctness**, yet a real service also needs specifications and verification at integration boundaries.

## 18. Practice Proof Exercises with Guided Answers

### Exercise 1 — Proving an Exponentiation Function

**Prompt:** Given integer `x` and `n≥0`, consider:

```python
def power(x: int, n: int) -> int:
    if n == 0:
        return 1
    return x * power(x, n - 1)
```

Prove correctness and termination.

**Hint:** `P(n)`: “`power(x,n) = x^n` for all integers x”. Base `n=0` returns 1; inductive step from `power(x,n-1)=x^(n-1)` gives `x×x^(n-1)=x^n`. Measure n decreases to 0. Note `0^0` follows the **integer exponentiation convention in the program**: if the contract rejects this case, add preconditions or error rules; the sample function currently returns 1.

### Exercise 2 — Finding a Non-Terminating Recursion Bug

**Prompt:** Function:

```python
def count_down(n: int) -> int:
    if n == 0:
        return 0
    return 1 + count_down(n)
```

can it be proven to halt for `n>0`?

**Answer:** No, because the argument does not decrease. Fix the call to `count_down(n-1)`, define domain `n≥0`, then prove by measure n. Also continue checking the desired postcondition (e.g., returning n) rather than proving halting alone.

### Exercise 3 — Sufficiently Strong Inductive Hypothesis

**Prompt:** To prove merge sort right, is proving `sorted(result)` alone enough?

**Answer:** No. A program could return `[]` for every input and satisfy sortedness. One must also prove **size and element occurrence counts are preserved** (permutation), and that the merge step preserves both properties.

### Exercise 4 — Is Pruning a Branch in Binary Search Safe?

**Prompt:** On a non-decreasing array, `a[mid] < target`. Why can indices `lo..mid` be discarded?

**Answer:** For every `j≤mid`, `a[j]≤a[mid]<target`; no element in that range equals target. Thus we need only search `[mid+1,hi)`. If the array is unsorted, the argument no longer holds.

### Exercise 5 — Strong Induction for Fibonacci

**Prompt:** Why does `fib(n)` need two base cases and typically use strong induction?

**Answer:** The recurrence at `n≥2` depends simultaneously on `n-1` and `n-2`. The two base cases are `F(0)=0`, `F(1)=1`. Strong induction allows assuming results are right at both smaller sizes before proving at n.

### Exercise 6 — Tree Structure and Cycles

**Prompt:** Function `tree_size` is right for finite binary trees. Can it be used verbatim on a node where `root.left` points back to `root`?

**Answer:** No. The tree model requires acyclicity. Call `tree_size(root.left)` returns to the same node, so the “subtree” node-count measure does not decrease; the termination proof breaks. If the problem is a graph, design a traversal with `visited` and clearly define distinct node counting.

### Exercise 7 — Proving Euclid's Algorithm

**Prompt:** For `a=119`, `b=34`, list Euclid's steps and identify the termination measure.

**Answer:**

```text
gcd(119,34) → gcd(34,17) → gcd(17,0) → 17.
```

Measure is the second argument b when b>0. Each step produces remainder r satisfying `0≤r<b`. The common-divisor-set lemma guarantees `gcd(a,b)=gcd(b,r)`.

### Exercise 8 — Distinguishing Mathematical Rightness from Runtime Limits

**Prompt:** Given `factorial(n)=n!` is proven for all non-negative integers n. Why does that not guarantee Python can compute `factorial(10^6)` using the recursive version in this lesson?

**Answer:** The inductive proof covers the algorithm under a mathematical model with unbounded stack, whereas Python has a **recursion depth limit** and finite resources. Very large inputs can raise `RecursionError` or exhaust resources. To handle that scale, use iteration or suitable techniques and re-prove for the new implementation.

### Exercise 9 — Invariants with Mutable State

**Prompt:** Function `reverse_in_place(a,lo,hi)` reverses an array slice in place by swapping both ends and recursing inward. Is the postcondition “the slice is reversed” sufficient?

**Answer:** More specificity is needed: upon completion, each position in the slice holds the value originally at its symmetric position before the call; **all elements outside the slice are unchanged**. Measure can be slice length `hi-lo`, decreasing by 2 whenever at least two elements remain. Base cases must handle length 0 or 1. Without stating “outside slice unchanged”, the program could accidentally corrupt disallowed data.

## 19. Reusable Proof Presentation Template

```text
1. Problem and contract
   - Inputs, valid domain, edge cases.
   - Output and all permitted side effects.
   - Arithmetic and resource model (if needed).

2. Proposition to prove
   - P(x): returned result satisfies which postcondition?
   - Is a stronger statement needed for all subproblems?

3. Induction / termination measure
   - μ(x) lies in a well-ordered domain.
   - Every sub-call x' satisfies μ(x') < μ(x).

4. Base cases
   - List completely all non-recursive branches.
   - Check each branch against postcondition.

5. Inductive hypothesis
   - Assume sub-calls are right on smaller, valid inputs.
   - Never assume what is being proven at x itself.

6. Inductive step
   - Examine all branches and sub-calls.
   - Prove conditions to apply the hypothesis.
   - Prove combining or updating produces the right result.
   - If mutable state exists, prove side effects.

7. Termination proof
   - Measure decreases strictly and cannot decrease infinitely.
   - Each step and branch count is finite.

8. Conclusion
   - Partial correctness + termination => total correctness,
     within stated preconditions/model.

9. Cost analysis (separate)
   - Time recurrence, stack space.
   - Operation complexity on large data if relevant.
```

This template does not force every proof to be long. Simple functions can be proven in a few paragraphs; algorithms with multiple branches, shared state, or non-tree structures require tighter phrasing.

## 20. Key Takeaways

| Topic | Core rule |
| --- | --- |
| **Partial correctness** | If program terminates per contract, result is right. |
| **Termination** | Every valid call eventually reaches a base case. |
| **Total correctness** | Partial correctness **and** termination. |
| **Base step** | Directly prove inputs that no longer recurse. |
| **Inductive hypothesis** | Use only for **smaller and valid** subproblems. |
| **Inductive step** | Use sub-results to prove parent call result. |
| **Strong induction** | Allows using correctness for all smaller sizes. |
| **Structural induction** | Fits trees, lists, recursively structured expressions. |
| **Termination measure** | Non-negative or in well-ordered relation; decreases every call. |
| **Merge sort** | Must prove both **sorting** and **element preservation**. |
| **Binary search** | Correctness rests on **sorted precondition**. |
| **Euclid** | Uses common-divisor-set preservation lemma and decreasing remainder. |
| **Testing** | Aids bug detection; does not replace proofs for all inputs. |

## 21. Conclusion

Proving recursive algorithms by induction connects a chain of “smaller problem” calls into a correctness guarantee for **every problem within the stated scope**. Every proof needs three pillars: **right base cases**, **valid inductive step**, and **a decreasing measure ensuring termination**.

Through examples of factorial, summation, binary search, merge sort, Euclid, trees, and Fibonacci, we see **the inductive hypothesis must match the function's true contract**. Some algorithms need only prove the return value; others must simultaneously prove ordering, data preservation, invariants, or post-call state. Correctness proofs and complexity analysis complement each other yet **answer two different questions**.

In real software, trustworthy mathematical reasoning must also pair with explicitly stated assumptions about **data types, resource limits, inputs, shared state, and external effects**. Knowing how to state contracts, pick decreasing measures, and prove combining steps gives learners the foundation to evaluate and design increasingly complex recursive algorithms.
