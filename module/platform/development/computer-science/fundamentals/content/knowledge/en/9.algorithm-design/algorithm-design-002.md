# Reducing Problem Size and Advancing Toward the Base Case

A list of one million elements can make the problem “find a value” look huge. Yet if after each comparison we discard roughly half the list, the problem shrinks rapidly: from 1,000,000 down to around 500,000, 250,000, 125,000, and onward until no elements remain to inspect. Conversely, when sorting a list, we can first handle 1 element, then 2, 3, … until the entire list is sorted.

Both approaches share a common idea: **transform the problem into a smaller problem clearly related to the original**, then repeat that rule until reaching a case simple enough to solve directly. This is the core idea of **decrease and conquer** and **advancing toward the base case**.

In the *Algorithm Design* chapter of computer science fundamentals, this method bridges computational thinking with correctness proofs, data structures, complexity analysis, and how programs behave in real environments. This lesson examines both recursive and iterative implementations, because **decreasing problem size is a problem-solving strategy, not another name for recursion**.

## 1. From a Large Problem to a Smaller Problem

Suppose we need to solve a problem on an input of **size** \(n\), such as array length, vertex count in a graph, or the number of digits of an integer. A decrease-and-conquer design usually has four parts:

1. **Identify the base case:** when is the problem small enough to return an answer directly without reducing further?
2. **Define the reduction rule:** from the current input, how do we produce a smaller problem instance?
3. **Preserve necessary equivalence:** why does the solution to the smaller problem suffice to deduce the solution to the original problem?
4. **Prove progress:** after finitely many steps, is the process guaranteed to hit the base case?

For example, compute the sum of elements of array \(a\) by solving the problem on a prefix:

\[
S(n)=
\begin{cases}
0, & n=0,\\
S(n-1)+a[n-1], & n>0.
\end{cases}
\]

We do not have to solve multiple independent subproblems simultaneously: we only need **one** subproblem—the sum of \(n-1\) elements—and then add the last element to get the sum of \(n\) elements.

**Note on size:** \(n\) here is the **number of elements**, not the sum of value magnitudes. If an element has value one billion, it is still just one element. Choosing the wrong size measure can lead to flawed algorithm descriptions or proofs.

### Mental Model Diagram

```mermaid
flowchart TD
    A["Problem P of size n"] --> B{"At base case?"}
    B -- "Yes" --> C["Solve directly and return result"]
    B -- "No" --> D["Reduce to one smaller problem P'"]
    D --> E["Solve P' by the same principle"]
    E --> F["Combine small result with processed part"]
    F --> G["Return result of P"]
    E -. "Continue toward base case" .-> B
```

The diagram shows two distinct phases: **going down** by reducing the problem and **coming up** by reconstructing or combining the result. Not every algorithm needs complex reconstruction; binary search often just forwards the found index from the smaller subproblem.

## 2. What Is a Base Case?

A **base case** consists of inputs whose solution can be determined directly, without invoking the same strategy on a smaller input.

| Problem | Base Case | Direct Result |
| --- | --- | --- |
| Sum of first \(n\) elements | \(n=0\) | \(0\) |
| Factorial \(n!\), with \(n\ge0\) | \(n=0\) | \(1\) |
| Search for an element in an index range | Empty search range | Not found |
| Greatest common divisor via Euclid | Second number equals \(0\) | Return non-negative first number |
| Insertion sort of a prefix | Prefix has \(0\) or \(1\) element | Already ordered |

The base case must satisfy the **postcondition of the problem**, not merely be “small enough to stop running.” If a sum function returns \(1\) on an empty array, the algorithm may terminate, yet the result is wrong.

A problem may require **multiple base cases**. For instance, searching an empty range returns failure, while immediately hitting the target element returns success; both terminate that branch of execution.

### The Base Case Must Be Reachable

Faulty example:

```python
def bad_sum(n: int) -> int:
    if n == 0:
        return 0
    return n + bad_sum(n - 1)
```

For \(n=3\), the function steps down toward \(0\) and terminates. But if called with \(n=-1\), subsequent calls are \(-2,-3,\ldots\), moving farther away from \(0\). The function lacks a condition guaranteeing termination for negative inputs.

We must **restrict the input domain** to \(n\ge0\), or add handling for \(n<0\). In real programs, input validation is inseparable from termination arguments.

## 3. Three Important Types of Size Reduction

Not all reduction methods shrink the problem by the same amount. Three typical forms:

| Strategy Form | Problem Size After Reduction | Examples | Intuition on Levels |
| --- | --- | --- | --- |
| **Decrease by a constant** | \(n-c\), often \(n-1\) | Prefix sum, inserting into a sorted prefix | Around \(n/c\) levels |
| **Decrease by a constant factor** | Roughly \(n/c\), \(c>1\) | Binary search discarding the half without target | Around \(\log_c n\) levels |
| **Variable-size decrease** | \(g(n)<n\), data-dependent | Euclid's algorithm, certain structure-pruning steps | Depends on reduction rule |

These describe **problem size**, not time complexity yet. If each reduction step also scans an array in \(O(n)\), total cost differs from when each step performs only \(O(1)\) comparisons.

### Decrease \(n\) by One

For factorial:

\[
n!=
\begin{cases}
1, & n=0,\\
n\cdot(n-1)!, & n>0.
\end{cases}
\]

Each step leaves a factorial problem for a number smaller by 1.

### Decrease \(n\) by Roughly Half

In a **sorted array**, comparing with the middle element lets us discard a large block of positions that cannot contain the target. If the current range has \(n\) elements, the next range usually has at most \(\lfloor n/2\rfloor\) elements.

### Variable-Size Decrease

For Euclid's algorithm:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\quad b>0.
\]

The second quantity drops from \(b\) to \(a\bmod b\), shrinking little or much depending on the inputs, yet always lying in \(0\le a\bmod b<b\).

## 4. Recursion and Iteration: Two Ways to Express the Same Idea

**Recursion** is when a function solves a problem by calling itself with a smaller input. **Iteration** is when the problem state is updated across loop passes, such as with `for` or `while`.

Do not conflate them:

- **Decrease-and-conquer strategy:** *why* are we allowed to move to a smaller problem and still solve correctly?
- **Recursion:** *how calls are organized* to execute the strategy.
- **Iteration:** *how state transitions are organized* to execute the strategy.

Example computing factorial for \(n\ge0\):

```python
def factorial_recursive(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n == 0:
        return 1
    return n * factorial_recursive(n - 1)


def factorial_iterative(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    result = 1
    for k in range(2, n + 1):
        result *= k
    return result


print(factorial_recursive(5))  # 120
print(factorial_iterative(5))  # 120
```

Mathematically, both compute:

\[
5!=5\cdot4\cdot3\cdot2\cdot1=120.
\]

However, memory behavior differs:

- The recursive version must hold pending calls waiting for results; call depth is \(O(n)\).
- The iterative version holds a few control variables; auxiliary memory for those variables is \(O(1)\), **excluding the bits needed to store the value of \(n!\)**.

In Python, integers have arbitrary precision, but recursion depth is bounded in practice. This recursive function can raise `RecursionError` for large enough \(n\) even though the mathematical formula is right. Python does not guarantee tail-call optimization; for simple linear reductions, an iterative version is often more suitable.

## 5. Workflow for Designing a Decrease-and-Conquer Solution

A repeatable practical workflow:

1. **State the required output:** is it a value, index, structure, or state?
2. **Choose a progress measure:** is \(n\) the list length, interval width, number of unprocessed vertices, or another quantity?
3. **Determine the base case:** at what value can the answer be returned immediately?
4. **Construct the reduction:** from \(P(n)\) produce a smaller problem \(P(n')\) with \(n'<n\) or another strictly decreasing measure.
5. **Prove the relation:** how do we deduce the result of \(P(n)\) from that of \(P(n')\)?
6. **Check termination:** can the reduction loop or leave data unchanged in edge cases?
7. **Analyze cost:** how much does one reduction step cost, and how many steps occur?
8. **Test small counterexamples:** empty array, one element, duplicates, out-of-precondition data, and large sizes.

With recursive organization, the conceptual template is:

```text
solve(problem):
    if is_base_case(problem):
        return direct_answer(problem)

    smaller, saved_context = reduce(problem)
    answer_for_smaller = solve(smaller)
    return reconstruct(saved_context, answer_for_smaller)
```

There is not always an explicit `reconstruct` step. In binary search, once the unsuitable half is discarded, we simply continue searching the remaining half. When inserting an element into a sorted sequence, we need a step that **inserts the new element into the solution for the smaller prefix**.

### Four Core Questions

Whenever examining a recursive or iterative solution, ask: **What shrinks? Why is no solution lost? When does it stop? How is the result reconstructed?** If any question is unclear, the algorithm lacks an essential specification or proof step.

## 6. Constant-Decrease Example: Prefix Sum

Given integer array \(a=[4,7,-2,5]\). Define \(S(k)\) as the sum of the first \(k\) elements:

\[
S(0)=0,\qquad S(k)=S(k-1)+a[k-1]\quad(k>0).
\]

By stepping down:

\[
\begin{aligned}
S(4)&=S(3)+5\\
    &=(S(2)-2)+5\\
    &=((S(1)+7)-2)+5\\
    &=(((S(0)+4)+7)-2)+5\\
    &=14.
\end{aligned}
\]

The additions and subtractions here reflect the concrete array values. **The number of elements to process decreases by one at each step**, while the total sum is built back up from the base case.

### Recursive Implementation Using a Prefix Index

```python
def prefix_sum(a: list[int], k: int) -> int:
    if not 0 <= k <= len(a):
        raise ValueError("k must be in [0, len(a)]")
    if k == 0:
        return 0
    return prefix_sum(a, k - 1) + a[k - 1]


print(prefix_sum([4, 7, -2, 5], 4))  # 14
print(prefix_sum([], 0))             # 0
```

**Precondition:** the array holds integers and \(0\le k\le len(a)\). **Postcondition:** returns \(\sum_{i=0}^{k-1}a[i]\) without mutating the array.

**Proof by induction on \(k\):** for \(k=0\), returning 0 is correct. Assume correctness for \(k-1\). For \(k>0\), the function obtains the exact sum of the first \(k-1\) elements and adds \(a[k-1]\), returning the exact sum of \(k\) elements.

**Termination:** each call decreases \(k\) by exactly 1 and no call reaches \(k<0\) from valid inputs; eventually \(k=0\) is reached.

**Complexity:** assuming constant-cost addition, \(T(k)=T(k-1)+O(1)=O(k)\). Recursion stack depth is \(O(k)\). This can be replaced with an accumulating `for` loop to use \(O(1)\) auxiliary variables.

## 7. Halving Example: Binary Search

Given a **non-decreasingly sorted** array \(a\) and a value `target`. Return an index containing `target`, or \(-1\) if absent.

When comparing `target` with the middle element at `mid`:

- If equal, we already have the answer.
- If `target < a[mid]`, the target cannot lie at or to the right of `mid` within the current range.
- If `target > a[mid]`, the target cannot lie from the start of the range up through `mid`.

Discarding half the range is valid only because **the array is sorted**. If unsorted, there is no justification for eliminating the uninspected half.

### Using Half-Open Interval \([left,right)\)

```python
def binary_search(a: list[int], target: int) -> int:
    """a must be sorted non-decreasingly; returns a valid index or -1."""
    left, right = 0, len(a)

    while left < right:
        mid = left + (right - left) // 2
        if a[mid] == target:
            return mid
        elif a[mid] < target:
            left = mid + 1
        else:
            right = mid

    return -1


print(binary_search([2, 4, 4, 7, 9, 12, 15], 9))  # 4
print(binary_search([2, 4, 4, 7, 9, 12, 15], 5))  # -1
print(binary_search([], 10))                       # -1
```

The function **does not promise to return the first occurrence** when duplicates exist. For `[2,4,4,7]` and `target=4`, either index 1 or index 2 is valid under this contract.

### Tracing an Example

Searching for `9` in `[2,4,4,7,9,12,15]`:

| Iteration | Interval \([left,right)\) | `mid` | `a[mid]` | Decision |
| ---: | --- | ---: | ---: | --- |
| 1 | \([0,7)\) | 3 | 7 | \(7<9\), discard \([0,4)\); set `left=4` |
| 2 | \([4,7)\) | 5 | 12 | \(12>9\), set `right=5` |
| 3 | \([4,5)\) | 4 | 9 | Found, return 4 |

Instead of scanning sequentially from 0 to 6, the algorithm continuously narrows the candidate interval.

### Invariant and Correctness Proof

At the start of each iteration, we maintain:

1. \(0\le left\le right\le n\).
2. No position **outside** \([left,right)\) contains `target`.

**Initialization:** \([left,right)=[0,n)\) covers the entire array; the region outside is empty.

**Maintenance:** suppose `a[mid] < target`. Because the array is non-decreasing, no element before or at `mid` in the interval can equal `target`. Discarding them via `left=mid+1` is valid. A symmetric argument holds when `a[mid] > target`. When equal, the returned index satisfies the postcondition.

**Termination when not found:** if `left=right`, the candidate interval is empty. The invariant guarantees no position holds `target`, so returning \(-1\) is right.

**Progress:** \(right-left\) is a non-negative integer; each non-returning iteration strictly decreases it. Therefore the loop terminates.

### Number of Reductions and Cost

For a range of size \(n\), after one non-matching step, the new size is at most roughly \(n/2\). After \(k\) steps, the size is at most roughly \(n/2^k\). Once \(2^k\ge n\), the range becomes empty or the target has been found.

Thus, with \(O(1)\) array access and comparisons, runtime is:

\[
T(n)=T(\lfloor n/2\rfloor)+O(1)=O(\log(n+1)).
\]

The iterative version uses \(O(1)\) auxiliary memory. Computing `mid = left + (right-left)//2` also avoids integer overflow from adding `left+right` directly in languages with fixed-width integers.

**Common trap:** asymmetrically writing `right=mid` and `left=mid` can keep the interval **from shrinking** when one element remains. Stay consistent with closed/open interval conventions and ensure every pass eliminates at least one position.

## 8. Variable-Decrease Example: Euclid's Algorithm for GCD

For two integers \(a,b\), the **greatest common divisor (GCD)** is the largest non-negative integer dividing both numbers. By convention, `gcd(0,0)=0` in this example; if another specification rejects \((0,0)\), state so explicitly.

Euclid's algorithm relies on the identity:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\qquad b>0.
\]

Reason: any number dividing both \(a\) and \(b\) also divides \(a-qb\), the remainder of \(a\) divided by \(b\). Conversely, if it divides \(b\) and the remainder, it also divides \(a=qb+r\). Thus both pairs share the exact same common divisors.

### Iterative Implementation

```python
def gcd_euclid(a: int, b: int) -> int:
    a, b = abs(a), abs(b)
    while b != 0:
        a, b = b, a % b
    return a


print(gcd_euclid(48, 18))     # 6
print(gcd_euclid(-48, 18))    # 6
print(gcd_euclid(0, 5))       # 5
print(gcd_euclid(0, 0))       # 0 by this lesson's convention
```

Trace:

| Iteration | \(a\) | \(b\) | \(a\bmod b\) |
| ---: | ---: | ---: | ---: |
| 1 | 48 | 18 | 12 |
| 2 | 18 | 12 | 6 |
| 3 | 12 | 6 | 0 |
| End | 6 | 0 | Not executed |

**Invariant:** `gcd(a,b)` stays unchanged across each pair replacement. **Progress:** when `b>0`, the remainder `a%b` lies in \([0,b)\), so the second number strictly decreases. Hence the algorithm must reach `b=0`.

Notice the reduction amount is **not fixed**: from 18 to 12, then 12 to 6, then 0. Even though it does not always halve in a single step, Euclid's algorithm still needs \(O(\log(\min(|a|,|b|)+1))\) modulo divisions in the standard case for non-zero inputs under step-count analysis; the bit cost of each division further depends on operand size.

**The base case** is `b=0`, where `gcd(a,0)=a` for `a>=0`. Never execute `a % b` there, as division by zero is undefined.

## 9. Decrease by One Then Reconstruct: Insertion Sort

Given an array \(a\) of \(n\) numbers to sort non-decreasingly. Consider the structure:

1. Sort the first \(n-1\) elements.
2. Insert the \(n\)-th element into its proper place in the sorted prefix.

This is **decrease by one**: given a solution for the smaller prefix, we reconstruct the solution for the larger list via insertion.

### Iterative Implementation, Equivalent to Growing the Sorted Prefix

```python
def insertion_sort_inplace(a: list[int]) -> None:
    for k in range(1, len(a)):
        key = a[k]
        j = k - 1
        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = key


values = [8, 3, 5, 2]
insertion_sort_inplace(values)
print(values)  # [2, 3, 5, 8]
```

This iterative version uses no recursion yet applies the exact same relation: **a prefix of \(k\) elements is sorted, then extended to \(k+1\) elements**.

### Outer Loop Invariant

Before each pass with index `k`:

> The prefix `a[0:k]` is sorted non-decreasingly and contains the exact multiset of elements originally at positions `0` through `k-1`.

**Initialization:** a single-element prefix is already sorted. **Maintenance:** `key=a[k]` is placed into its exact position in the sorted prefix by shifting larger elements rightward. **Termination:** when `k=len(a)`, the sorted prefix is the entire array.

Because the shift condition is `a[j] > key` rather than `>=`, elements equal to `key` are not shifted past the new element. This preserves **stability**: equal elements retain their relative order with respect to the sort key.

### Complexity

When inserting the \((k+1)\)-th element, we may have to shift up to \(k\) elements. Therefore:

\[
T(n)=T(n-1)+O(n)
=O(1+2+\cdots+n)
=O(n^2)
\]

in the worst case, such as when the input is sorted in descending order. If the array is already sorted ascending, the inner loop shifts nothing, giving \(\Theta(n)\) runtime for this implementation. Auxiliary space is \(O(1)\) because sorting happens in place.

**Base case:** an empty or single-element array is already sorted. **Termination:** outer index `k` advances up to `n`; within each pass, `j` decreases on every inner loop body execution, so the inner loop also terminates.

## 10. How Does Decrease and Conquer Differ from Divide and Conquer?

Both strategies break a problem down, yet they differ:

| Feature | Decrease and Conquer | Divide and Conquer |
| --- | --- | --- |
| Primary subproblems solved per step | **One** smaller problem | Often **multiple** subproblems |
| Examples | Binary search; Euclid; inserting into sorted prefix | Merge sort; many tree algorithms |
| Combination cost | May be minimal or require insertion/update | May require merging multiple results |
| Typical recurrence form | \(T(n)=T(g(n))+f(n)\) | \(T(n)=aT(n/b)+f(n)\) with \(a>1\) in many examples |

**Binary search** is often viewed as decrease-by-a-factor because it only descends into **one** half of the array, rather than solving both halves and merging. Conversely, **merge sort** sorts **both halves** and merges them, making it divide and conquer.

```mermaid
flowchart TD
    A["Problem of size n"] --> B{"Strategy?"}
    B --> C["Decrease and conquer"]
    B --> D["Divide and conquer"]
    C --> E["Select one smaller subproblem"]
    E --> F["Solve and reconstruct result"]
    D --> G["Solve multiple subproblems"]
    G --> H["Combine sub-solutions"]
```

**Recursion** is only an implementation technique, not a classification rule. Either strategy can be written recursively or with loops and explicit data structures.

### Distinguishing from Dynamic Programming

**Dynamic programming** stores or reuses solutions of **overlapping** subproblems to avoid recomputing the same result multiple times. A recursive algorithm may invoke multiple smaller problems that do **not** reduce to a single branch as above.

For example, naive recursive Fibonacci:

\[
F(n)=F(n-1)+F(n-2).
\]

Every non-base call spawns **two** child calls, and subproblems like \(F(n-3)\) appear repeatedly. Saving intermediate results via memoization or building a bottom-up table avoids duplicate work. Do not infer from “it has a base case” that an algorithm is single-branch decrease and conquer; inspect **how many subproblems are solved and their dependency graph**.

## 11. From Reduction Rules to Complexity Recurrences

We commonly use a **time recurrence relation** to describe work:

\[
T(n)=T(g(n))+f(n),
\]

where \(g(n)\) is the reduced size and \(f(n)\) is the cost of reducing and reconstructing, excluding the cost of the subcall itself.

| Algorithm | Reduced Size | Cost per Level | Total Cost (unit-op assumption) |
| --- | --- | --- | --- |
| Element-by-element sum / factorial | \(n-1\) | \(O(1)\) | \(O(n)\) |
| Binary search | At most roughly \(n/2\) | \(O(1)\) | \(O(\log(n+1))\) |
| Insertion sort | Prefix \(n-1\) | Up to \(O(n)\) shifts/insert | \(O(n^2)\) worst case |
| Euclid | \((a,b)\) to \((b,a\bmod b)\) | One modulo division | \(O(\log(\min(a,b)+1))\) divisions in standard positive-input cases |

Decreasing by a constant factor does not automatically mean \(O(\log n)\) time. If at each level we scan the entire remaining segment, we may get:

\[
T(n)=T(n/2)+O(n)=O(n)
\]

since \(n+n/2+n/4+\cdots<2n\). Likewise, decreasing by one is not automatically \(O(n)\): if each level performs \(O(n)\) work, the total cost can be \(O(n^2)\).

**Specify cost units clearly.** When \(n\) is array length and adding small integers takes constant time, the table above fits. For huge integers, multiplication/division cost grows with bit length; when data lives on another server, a query call carries network latency and cannot be treated as one CPU instruction.

## 12. Proving Termination with a Decreasing Measure

Merely observing that “the input looks smaller” is not enough to guarantee an algorithm never loops forever. You need a **progress measure (ranking function / variant)** with these properties:

1. Takes values in a **well-ordered** set for proof purposes, typically non-negative integers.
2. Strictly **decreases** on every recursive call or non-exiting loop iteration.
3. Cannot decrease forever in the value set; eventually it must hit the base case or exit the loop.

Examples:

| Algorithm | Usable Measure | Why Does It Decrease? |
| --- | --- | --- |
| Prefix sum | \(k\) | Each call uses \(k-1\) |
| Binary search | \(right-left\) | Each step removes at least one index unless found |
| Euclid | Value of \(b\) at loop start | Remainder lies in \([0,b)\) when \(b>0\) |
| Insertion sort, outer loop | Unprocessed count \(n-k\) | Each pass increments \(k\) |
| Insertion sort, inner loop | \(j+1\) | Each shift decrements \(j\) by 1 |

### Why “Decreasing” Is Not Enough Without a Lower Bound

A real-valued variable `x` updated via `x = x / 2` forever can strictly decrease yet **never reach exact 0** in the infinite real-number model if starting at 1. If the stopping condition is `x == 0`, there is no termination proof based solely on “`x` is decreasing.”

Conversely, a non-negative integer measure decreasing by at least 1 per step cannot decrease indefinitely. Thus, when writing a termination proof, state both the **value set and its lower bound**, not merely the direction of change.

### Example of a Flawed Reduction Rule

```python
# Deliberately buggy Python pseudocode: should not be called with n < 0.
def bad_reduce(n: int) -> int:
    if n == 0:
        return 0
    return bad_reduce(n // 2)
```

For \(n=1\), `n // 2` equals 0, so it terminates. But if a language defines integer division differently or allows negative inputs, the stopping check `n==0` may be insufficient. In Python, \(n=-1\) gives `-1 // 2 == -1`, so the input **does not decrease in \(|n|\) at all**; the call repeats infinitely until hitting the recursion limit.

One contract fix is to **accept only \(n\ge0\)** and validate before recursing. Then every \(n>0\) shrinks under `n // 2` and reaches 0.

## 13. Correctness Arguments: Stopping Alone Is Not Enough

An algorithm can terminate very quickly and still return the wrong answer. For example, a “search” function that always returns \(-1\) runs in \(O(1)\) time, yet fails whenever the target appears in the array.

Correctness proofs for decrease-and-conquer typically split into:

- **Base case:** for the smallest instance, the direct result satisfies the specification.
- **Inductive / maintenance step:** assuming the smaller problem is solved correctly, prove the reduction and reconstruction preserve the valid answer for the current problem.
- **Termination:** a decreasing measure guarantees reaching the base case.

With recursion, the argument resembles **mathematical induction**. With loops, we use a **loop invariant**: after every step, the solved portion and remaining portion maintain the right relationship.

### Failure Example When Reduction Does Not Preserve the Solution

Someone proposes: “To find the maximum element in an array, just drop the first element until one element remains; that one is the maximum.”

This method **decreases size** and certainly terminates, yet gives no reason why the dropped element is smaller than the remaining ones.

Counterexample: `[9,2]`. Dropping 9 leaves 2 and returns 2, while the true maximum is 9.

To fix it, we must **retain the needed information**: either compare the dropped element against the maximum of the rest:

\[
\operatorname{max}(a[0:n])=
\begin{cases}
a[0], & n=1,\\
\max(a[n-1],\operatorname{max}(a[0:n-1])), & n>1,
\end{cases}
\]

or maintain a variable `best` while scanning elements.

A rule that “just drops elements” is insufficient; there must be a **preservation lemma** explaining why no information altering the answer is lost.

### Strength of the Base Case

In a maximum-finding function, an empty array **has no maximum** unless a fallback value is specified. You can:

- require a precondition “non-empty array” and raise an error if violated;
- or widen the return type to “value / no value,” such as `None`.

Setting a base case `n=0` that arbitrarily returns `0` fails when the array contains only negative numbers. **The base case is a specification decision, not just a syntax detail.**

## 14. During Implementation: Call Stack, Large Data, and Runtime Environment

In theory, a recursive function can be stated concisely. On a real machine, each call usually allocates a **stack frame** holding return address, parameters, and local variables.

### Recursion Depth

- Prefix sum and factorial decreasing by \(n-1\) have **depth \(O(n)\)**.
- Recursive binary search has **depth \(O(\log n)\)**.
- An algorithm on a long linked list or heavily skewed tree can reach depth close to the node count.

For large inputs, **stack overflow** or recursion limits can occur before computation finishes. If the problem only walks element by element without holding multiple pending branches, a loop reduces memory and avoids recursion limits.

### Input Size Differs from Result Size

The factorial algorithm uses \(O(n)\) multiplications in the atomic-operation model, but the value \(n!\) grows in bit length with \(n\), so multiplication and storage cannot remain \(O(1)\) forever. For large \(n\), integer results can overflow fixed-width types even though the number of reduction levels is indeed \(n\).

When analyzing performance, separate:

1. **Number of reduction levels / loop iterations**.
2. **Cost per level** (slicing arrays, copying, comparing, memory accesses, big-integer arithmetic).
3. **Intermediate data held** and auxiliary memory footprint.
4. **I/O or network cost** if data does not already reside in memory.

For instance, writing binary search by **slicing the array to create a new copy** at each step incurs copying cost, unlike updating just two indices `left` and `right`. Both shrink the remaining element count, yet have different memory and operational costs.

## 15. Applying Work Reduction in Real Systems

The idea “handle one part, reduce the remainder” extends beyond array algorithms. It is useful when designing large-data pipelines and resource-constrained systems.

### 15.1. Keyset Pagination When Reading Database Records

Suppose a service needs to process 100,000 records without loading them all into RAM. We can process batches of `batch_size` records.

With data having an increasing key and a **consistent snapshot of the target record set**, keyset pagination looks like:

```sql
SELECT id, payload
FROM jobs
WHERE id > :last_seen_id
ORDER BY id
LIMIT :batch_size;
```

After each batch, the program records `last_seen_id` as the largest key processed and continues. On a finite set with unique keys and stable ordering, the count of unprocessed records strictly decreases.

**Assumptions to state clearly:** `id` is comparable and unique, `ORDER BY` ordering is consistent, data does not mutate outside the chosen model (or appropriate snapshot/synchronization exists), and per-record processing has a clear contract. If records are inserted or modified during the scan, “seeing no new batch” and “having processed all data” may diverge. A pagination loop may need a **termination watermark** or a strategy for continuously arriving records.

Reducing batch size alone **does not automatically solve** duplicates, missed rows, or cross-batch transactions. Yet it illustrates breaking a large task into memory-sized pieces and advancing via a clear progress measure.

### 15.2. Streaming Reads and Releasing Processed Parts

When reading a large file or data stream, a program can:

1. Read at most one chunk of data.
2. Process and write out the corresponding results.
3. Advance the read pointer or processed byte count.
4. Continue until hitting end-of-stream.

Here, the **remaining data** shrinks if the file is finite and unchanged. If the source is an unbounded event stream, there is no “natural base case” of an empty stream; the program needs an explicit stop or cancellation rule.

### 15.3. Bounded Retries on Network Errors

A request may fail transiently; the program retries at most \(K\) times. A progress measure can be:

\[
\text{remainingAttempts}=K-\text{attempts}.
\]

Each attempt increments `attempts`, reducing remaining attempts, and the loop ends upon success, permanent failure, or exhausted retries.

```text
attempts = 0
while attempts < max_attempts:
    attempts = attempts + 1
    result = call_with_timeout()
    if result is success:
        return result
    if result is permanent_failure:
        return error
return retry_exhausted
```

The pseudocode assumes each `call_with_timeout()` returns or errors within finite time. If a network call can hang forever, capping the retry count alone is **insufficient** to guarantee overall termination.

Moreover, retrying **side-effecting operations** like “create order” can create duplicates if the server succeeded before the response was lost. The system needs idempotency keys, request IDs, or state lookup; a bounded loop alone does not ensure business correctness.

### 15.4. Graph Algorithms and Processed State

In graph traversal, you can track visited vertices and pending vertices. If each vertex is marked visited once, the **number of unvisited vertices** on a finite graph is a useful measure. However, when expanding a vertex, the queue may **grow temporarily** by adding neighbors. Hence queue length is not always monotonically decreasing.

This example reminds us that a progress measure must correspond to the algorithm's **actual invariants and structure**. “The queue will eventually empty” is not a complete proof unless you explain why vertices are not re-enqueued and re-processed endlessly.

## 16. Testing Decrease-and-Conquer Strategies

An algorithm that looks right on ordinary inputs can still fail in **base cases**, at the boundary with one element left, or when the reduction rule fails to shrink the input. Tests should be organized around the algorithm's structure.

### Test Case Categories

| Category | Examples | What to Verify |
| --- | --- | --- |
| Smallest base case | Sum of empty array; search in empty array | Returns base value without out-of-bounds access |
| One step above base | Single element; \(n=1\) | Reduction and reconstruction work properly |
| Even / odd sizes | Searching arrays of length 4 and 5 | New interval boundaries are accurate |
| Missing target | Searching for target absent from array | Terminates and returns “not found” |
| Duplicates | Sorted array with repeated values | Whether postcondition allows any matching index |
| Violated precondition | Binary search on unsorted array | Clarify out-of-contract vs. error handling |
| Extreme scale | Long prefixes, huge integers | Stack depth, RAM, and numeric types suffice |
| Special stop condition | GCD with second number 0 | Never performs division by zero |

### Cross-Checking Against a Reference Solution

You can test binary search against a simple linear search on **sorted** arrays. To avoid depending on which duplicate index is chosen, check *properties* rather than demanding a single hardcoded index.

```python
def check_binary_search_contract(a: list[int], target: int) -> None:
    # Call only with non-decreasingly sorted a.
    original = a.copy()
    result = binary_search(a, target)

    assert a == original
    if result == -1:
        assert target not in a
    else:
        assert 0 <= result < len(a)
        assert a[result] == target


for a in ([], [3], [2, 4, 4, 7], [-5, 0, 0, 9]):
    for target in (-5, 0, 2, 3, 4, 7, 9, 99):
        check_binary_search_contract(a, target)
```

These are finite checks; they catch practical bugs yet **do not replace a proof** for all sorted arrays. Property-based testing libraries can generate more cases and shrink failing counterexamples.

### Testing Invariants and Progress

If a loop risks failing to shrink problem size, in development builds you can record the measure at the start of an iteration and assert it decreased by the next:

```text
old_measure = measure(current_state)
perform_one_reduction()
new_measure = measure(next_state)
assert new_measure < old_measure
```

Adding such checks catches bugs early, though they must be scoped properly: if an algorithm has an immediate return branch, check decrease only on branches that **continue**. Furthermore, runtime assertions do not prove all inputs; they support verifying the design.

## 17. Self-Practice Exercises

Try answering before checking the hints. For each exercise, identify the **base case**, **reduction**, **reconstruction**, and **reason for termination**.

**Exercise 1 — Factorial.** Write out the reduction steps from \(5!\) down to base case \(0!\). If the input is \(-1\) and the function only checks \(n=0\), what can happen?

**Exercise 2 — Binary search.** Given `[1,3,5,7,9]`, search for `target=7` using half-open interval \([left,right)\). Record `left`, `right`, and `mid` at each pass.

**Exercise 3 — Insertion sort.** Sort `[4,1,3]` by maintaining a sorted prefix. After each outer iteration `k`, what does the prefix look like?

**Exercise 4 — Euclid.** Use modulo division to compute `gcd(252,105)`. Which quantity decreases, and what is the base case?

**Exercise 5 — Counterexample.** Someone proposes finding the maximum element by repeatedly dropping the first element until one remains. Give the smallest array disproving correctness.

**Exercise 6 — Time recurrences.** Compare:

\[
T_1(n)=T_1(n-1)+O(1),
\qquad
T_2(n)=T_2(\lfloor n/2\rfloor)+O(n).
\]

Assuming \(O(1)\) base cases, give upper bounds for both functions and explain why \(T_2\) is not \(O(\log n)\).

**Exercise 7 — Search interval bug.** In half-open binary search, someone writes `left=mid` when `a[mid]<target`. Find a tiny interval where execution fails to make progress. How do you fix it?

**Exercise 8 — Recursion and memory.** Two ways to sum 100,000 elements: a recursive function decreasing \(n-1\), or a `for` loop. Assuming both inspect each element once, compare step counts and auxiliary stack depth; which fits better when the runtime caps recursion depth?

**Exercise 9 — Paginated data.** A fixed finite dataset has 100 records, read in batches of at most 25 records. Using keyset pagination and stopping only when a query returns an empty batch, how many queries might run? What conditions confirm all records were processed?

**Exercise 10 — Loop termination.** Starting with real number \(x=1\), does the loop `x=x/2` while `x != 0` necessarily terminate in the mathematical real-number model? Propose a proper stopping condition if you only need \(x<10^{-6}\).

**Exercise 11 — Strategy classification.** Why is binary search decrease-by-a-factor, whereas merge sort is divide-and-conquer? Can both use recursion?

**Exercise 12 — Correctness of reconstruction.** When finding the maximum by decreasing by one element, write the formula combining the subproblem result with the removed element. Why is it correct?

### Hints and Answers

**Exercise 1.** \(5!=5\cdot4\cdot3\cdot2\cdot1\cdot0!=120\), with \(0!=1\). A negative input causes calls to \(-2,-3,\ldots\) without ever hitting 0; constrain or check \(n\ge0\).

**Exercise 2.** Start \([0,5)\), `mid=2` has value 5, so set `left=3`. Next \([3,5)\), `mid=4` has value 9, so `right=4`. Finally \([3,4)\), `mid=3` has value 7, returning index **3**.

**Exercise 3.** After inserting `a[1]=1` into prefix `[4]`, the array becomes `[1,4,3]`, with a two-element sorted prefix. Next, inserting 3 yields `[1,3,4]`. The base case is a single-element prefix.

**Exercise 4.** `252%105=42`; `105%42=21`; `42%21=0`, so GCD is **21**. The second number decreases in every Euclidean step until 0.

**Exercise 5.** Array `[9,2]`. Dropping the first element 9 and returning 2 is wrong. The reduction terminates but fails to preserve information needed for the solution.

**Exercise 6.** \(T_1(n)=O(n)\) because there are \(n\) levels with constant cost. \(T_2(n)=O(n)\) because total cost across levels is bounded by a geometric series \(n+n/2+n/4+\cdots<2n\), not just \(O(1)\) work per level.

**Exercise 7.** With `left=0,right=2`, `mid=1`, if `a[1]<target` and you set `left=mid=1`, the next pass still has `left=1,right=2,mid=1`; state repeats endlessly. You must set `left=mid+1` once `mid` itself is ruled out.

**Exercise 8.** Both examine \(O(n)\) elements. Decreasing-by-one recursion can require \(O(n)\) stack frames; iteration keeps \(O(1)\) auxiliary state variables, excluding bit length of the sum. With 100,000 elements, iteration is generally safer regarding call-depth limits.

**Exercise 9.** Four non-empty batches of 25 records each, plus possibly a **fifth query returning empty** to detect completion if no total count or end watermark is known. Requires unique key ordering, accurate filtering, a fixed dataset or consistent snapshot, and per-record processing rules.

**Exercise 10.** In exact real arithmetic, \(1,1/2,1/4,\ldots\) approaches 0 without hitting 0 in finitely many steps. For the given threshold, use `while x >= 1e-6` (for \(x\ge0\)) or a step cap, accounting for floating-point representation error on machines.

**Exercise 11.** Binary search follows only **one** half that could hold the result; merge sort sorts **both** halves and merges them. Both can be written recursively or iteratively; recursion is an implementation technique.

**Exercise 12.** For a non-empty array with \(n>1\):

\[
\operatorname{max}(a[0:n])
=\max\big(\operatorname{max}(a[0:n-1]),\,a[n-1]\big).
\]

Every element lies either in the prefix or at the last index. The overall maximum is therefore the larger of those two quantities.

## 18. Self-Check List When Designing a Decrease-and-Conquer Algorithm

Before deploying an algorithm, ask yourself:

1. **What exact problem am I solving?** Are inputs, outputs, and preconditions clear?
2. **What is the size / progress measure?** Does it genuinely decrease on every continuing branch?
3. **Are base cases complete?** Do they cover empty data, single elements, and needed boundaries?
4. **Does the reduction preserve the solution?** When discarding part of the data, do we retain enough information so no answer is lost?
5. **How are results combined?** Is there a proof that the smaller problem's solution yields a correct solution for the original problem?
6. **Is termination guaranteed?** Is the progress measure well-ordered / bounded below and strictly decreasing?
7. **How much does one reduction step cost?** Does each step copy arrays, scan data, or call the network/database?
8. **How many reduction levels occur?** Constant, constant-factor, or data-dependent?
9. **Does recursion fit the runtime environment?** Could it exceed stack, memory, or numeric limits?
10. **Have counterexamples been tested?** Including base cases, one step past base, duplicates, not-found cases, and contract violations?
11. **Are there side effects or concurrent data?** When paginating, retrying, or updating state, what consistency constraints are needed?

**Decrease and conquer** turns a hard problem into a smaller one while preserving a sound relation between solutions. **Base cases** allow termination at a direct answer; a **progress measure** proves we get there; and **invariants plus reconstruction** explain why the final result is right. From binary search, Euclid, and insertion sort to pagination and stream processing, the essential skill is always stating clearly: *what shrinks, what is preserved, and how we know we are done?*
