# Representing the Same Algorithm Across Multiple Languages or Models

An algorithm is not a piece of source code written in a specific language. It is a **method for solving a class of problems**, consisting of well-defined steps, applicability conditions, and required outputs. The exact same method can be expressed in prose, pseudocode, flowcharts, recurrence equations, state-transition systems, or Python, JavaScript, and C++ programs. The representation changes, yet the core properties of the algorithm must remain intact.

In the **Algorithm Foundations** chapter, we will use searching on a sorted sequence as a running example, then use Euclid's algorithm to compare iterative and recursive models. The goal is not merely "translating syntax," but learning to describe clearly **inputs, outputs, invariants, termination, boundary conditions, and computational cost**. This skill connects mathematical logic, data structures, and complexity to writing programs running across different runtimes, operating systems, and environments.

## 1. Distinguishing Problem, Algorithm, Representation, and Program

Four concepts are often used interchangeably yet are not synonymous:

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Problem** | What must be computed, on which input domain? | Find the first position with value ≥ target in a sorted sequence |
| **Algorithm** | Which procedure solves it? | Binary search by narrowing a candidate interval |
| **Algorithm representation** | In what notation is that procedure described? | Pseudocode, flowchart, equations, state transitions |
| **Program implementation** | On what platform does it run and how is concrete data handled? | Python, JavaScript, C++ function using arrays and assignments |

A **specification** must state precisely the required result. From a specification, we may choose multiple valid algorithms. From one algorithm, we may write multiple implementations. And an implementation may include technical details absent from the abstract algorithm: type checking, memory, exceptions, encoding, integer ranges, or how data is read.

For example, both linear scan and binary search can return the same target index. They **solve the same problem**, yet are not "the same algorithm" in the sense of the same method: the number of inspected elements and step structure differ. Meanwhile, two binary search functions sharing the same interval-update rules and differing only in loop syntax can be viewed as two implementations of the same algorithm.

### 1.1. Multiple Levels of "Sameness"

When saying two programs are equivalent, clarify the criterion:

1. **Output equivalence:** For all valid inputs, they produce the same output per specification.
2. **Observable behavior equivalence:** Beyond output, they share important behavior such as exceptions, data mutations, side effects, return order, or interaction protocol.
3. **Abstract computational equivalence:** They implement the same algorithmic idea, even if split into different micro-steps.
4. **Cost equivalence:** They share the same complexity under the chosen model; this is **not automatically implied** by the first three.

Two programs both returning 42 on one example do not prove equivalence on all inputs. Two programs both having \(O(\log n)\) complexity do not prove they compute the same function. And two implementations of the same algorithm can differ in RAM usage, function-call overhead, compiler optimization, or real-machine latency.

### 1.2. What Must Be Preserved When Changing Representation Language

A faithful translation must agree on:

- **Input domain and preconditions:** What data types, can it be empty, must it be sorted?
- **Output and postconditions:** Is the result a value, index, result set, or error? Are indices 0-based or 1-based?
- **Decision rules:** Which conditional branch leads to which step?
- **State and updates:** Which variables represent what information; when do they change?
- **Termination:** Under what conditions does the loop/recursion end?
- **Invariants:** What must be preserved across every step?
- **Execution limits:** Integers, memory, stack, comparison semantics, error handling, and underlying libraries.

If changing languages alters any of the above, the new version may no longer be equivalent.

## 2. Running Problem: Finding the First Position Not Less Than Target

Given an integer sequence \(A=[a_0,a_1,\ldots,a_{n-1}]\) sorted in **non-decreasing** order:

\[
a_0\leq a_1\leq\cdots\leq a_{n-1}.
\]

Given a target integer \(x\). Find the smallest index \(i\) such that \(a_i\geq x\). If no element satisfies this, return \(n\). Elements are 0-indexed.

Written concisely:

\[
\operatorname{lowerBound}(A,x)
=\min\bigl(\{i\mid 0\leq i<n,\ a_i\geq x\}\cup\{n\}\bigr).
\]

This is the standard **lower bound** convention. It differs from "where does `x` appear?": lower bound returns the position **where `x` can be inserted before** while maintaining non-decreasing order, even when `x` is absent from the sequence.

### 2.1. Cases to Distinguish

| Sequence A | x | Result | Explanation |
| --- | ---: | ---: | --- |
| [] | 4 | 0 | Empty sequence, \(n=0\) |
| [2, 4, 4, 7] | 4 | 1 | Takes first position of the two 4s |
| [2, 4, 4, 7] | 5 | 3 | Position of 7, first element \(\geq5\) |
| [2, 4, 4, 7] | 1 | 0 | Every element is \(\geq1\) |
| [2, 4, 4, 7] | 9 | 4 | No element \(\geq9\), returns \(n=4\) |
| [3, 3, 3] | 3 | 0 | Always takes smallest index |
| [3, 3, 3] | 4 | 3 | All elements are smaller than target |

**Preconditions:** `A` is an indexable sequence from 0 to \(n-1\), each element is comparable with `x` under the same total order, the sequence is non-decreasing and not mutated during search. In the example we restrict to integers, avoiding cases such as `NaN` or objects with inconsistent comparators.

**Postcondition:** Returns an index \(i\) satisfying \(0\leq i\leq n\), with:

\[
\left(\forall j<i,\ a_j<x\right)
\land
\left(\forall j,\ i\leq j<n\Rightarrow a_j\geq x\right).
\]

Quantifiers over empty ranges are considered true. Thus the specification naturally covers \(i=0\) and \(i=n\) without mathematical special cases.

### 2.2. Why Choose Binary Search?

We could scan from the start and return the index upon seeing the first value \(\geq x\). That is a simple algorithm taking \(O(n)\) worst-case time.

Since `A` is sorted, fewer steps suffice: inspect the middle element and discard **half the candidate interval** after each comparison. This is the binary search idea, taking \(O(\log(n+1))\) time and \(O(1)\) auxiliary space in iterative form. Crucially, the algorithm exploits the **sorted-sequence precondition**. If `A` is unsorted, discarding half the interval has no justification.

## 3. Representation in Prose and Pseudocode

### 3.1. Natural-Language Description

Initialize two bounds: left bound to 0, right bound to element count. The interval of indices that could still be the answer is represented as the half-open interval \([lo,hi)\), though right bound `hi` may take value `n`, representing the trailing insertion position.

While the left bound is less than the right bound, take the middle index of the interval. If the element at the middle index is **less than** the target, all indices from left bound through middle index are too small; move left bound just past middle index. Otherwise, the middle element is already large enough, so keep it and positions to its left as candidates; move right bound to middle index. When the two bounds meet, return the left bound.

Prose helps convey the idea, yet can be vague in phrases like "take the middle," "discard right half," or "keep middle element." **Pseudocode** locks down conditions and assignment rules without being tied to a specific language's syntax.

### 3.2. Unified Pseudocode

~~~text
ALGORITHM LOWER_BOUND(A, x)
    # Precondition: A has n elements and is sorted non-decreasingly.
    n <- LENGTH(A)
    lo <- 0
    hi <- n

    WHILE lo < hi DO
        mid <- lo + FLOOR((hi - lo) / 2)

        IF A[mid] < x THEN
            lo <- mid + 1
        ELSE
            hi <- mid
        END IF
    END WHILE

    RETURN lo
~~~

Several **deliberate** choices:

- Search interval uses two bounds \(lo,hi\), with right bound **exclusive** (half-open interval).
- Loop condition is \(lo<hi\), not \(lo\leq hi\).
- If \(A[mid]=x\), we take branch **hi = mid**, rather than returning `mid` immediately, because earlier duplicates of `x` might exist to the left.
- `mid` is \(lo+\lfloor(hi-lo)/2\rfloor\); this reduces overflow risk from adding two indices in languages with fixed-width integers.
- Returns `lo`, which can equal `n`; does not assume the element is always found.

Those details belong to the **algorithm**, not merely presentation style.

## 4. Representation as a Decision Flowchart

The same steps can be drawn as a flowchart to clarify loops and branches. A compact diagram:

~~~text
              +---------------------+
              | Start, lo=0, hi=n   |
              +----------+----------+
                         |
                         v
                  +-------------+
                  | lo < hi ?   |
                  +------+------+ 
                   yes    | no
                    |     +-----------------> Return lo and exit
                    v
             mid = lo + floor((hi-lo)/2)
                    |
                    v
             +--------------+
             | A[mid] < x ? |
             +------+-------+
               yes  | no
                |   |
                v   v
         lo=mid+1   hi=mid
                |   |
                +---+
                  |
                  +--------------------> Check lo < hi
~~~

Flowcharts emphasize conditions and loop-back paths; pseudocode is handier for reading data structures, formulas, and detailed execution steps. If a flowchart omits the equality branch or writes \(hi=mid-1\), it may already be **representing a different algorithm** that fails when the sequence has duplicate elements.

### 4.1. Verifying the Diagram with an Example

Take \(A=[2,4,4,7]\), \(x=4\).

| Pass | lo | hi | mid | A[mid] | Branch and New Interval |
| --- | ---: | ---: | ---: | ---: | --- |
| Start | 0 | 4 | — | — | \([0,4)\) |
| 1 | 0 | 4 | 2 | 4 | hi = 2, \([0,2)\) |
| 2 | 0 | 2 | 1 | 4 | hi = 1, \([0,1)\) |
| 3 | 0 | 1 | 0 | 2 | lo = 1, \([1,1)\) |

After pass 3, \(lo=hi=1\); returns 1. Replacing it with binary search that "returns immediately upon seeing 4" might return 2, violating the "first position" specification.

Execution traces help cross-check **pseudocode, flowchart, and program** at the exact same decision points.

## 5. Representation as a Python Program

Python stays close to pseudocode, convenient for studying the translation step. Below is an iterative version tracking every variable of the algorithm:

~~~python
from collections.abc import Sequence


def lower_bound(a: Sequence[int], x: int) -> int:
    """First index i with a[i] >= x, or len(a)."""
    lo = 0
    hi = len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo


assert lower_bound([], 4) == 0
assert lower_bound([2, 4, 4, 7], 4) == 1
assert lower_bound([2, 4, 4, 7], 5) == 3
assert lower_bound([2, 4, 4, 7], 9) == 4
assert lower_bound([3, 3, 3], 3) == 0
~~~

Inputs are **assumed sorted**; the function does not verify that precondition itself. Type annotation `Sequence[int]` communicates intended data types without forcing Python to verify sortedness or element types at runtime.

An element at index `mid` is read only when \(lo<hi\). With \(0\leq lo<hi\leq n\), we have \(lo\leq mid<hi\leq n\), so `mid` is a valid index even when `hi` equals `n`. An empty sequence has `lo=hi=0`, never entering the loop and never accessing any element.

**Standard library equivalent:** Python provides `bisect_left` for sorted sequences:

~~~python
from bisect import bisect_left

a = [2, 4, 4, 7]
assert bisect_left(a, 4) == lower_bound(a, 4) == 1
~~~

The library function does not make an unsorted list valid, and must not be used on a sequence mutated concurrently during search. When solving real problems, using a tested library is usually the right choice, yet understanding the algorithm remains vital for getting preconditions, insertion positions, and duplicate cases right.

## 6. Representation in JavaScript: Same Rules, Different Numeric Semantics

A corresponding implementation in JavaScript:

~~~javascript
function lowerBound(a, x) {
  let lo = 0;
  let hi = a.length;

  while (lo < hi) {
    const mid = lo + Math.floor((hi - lo) / 2);

    if (a[mid] < x) {
      lo = mid + 1;
    } else {
      hi = mid;
    }
  }

  return lo;
}

console.assert(lowerBound([], 4) === 0);
console.assert(lowerBound([2, 4, 4, 7], 4) === 1);
console.assert(lowerBound([2, 4, 4, 7], 5) === 3);
console.assert(lowerBound([2, 4, 4, 7], 9) === 4);
console.assert(lowerBound([3, 3, 3], 3) === 0);
~~~

We can map them side by side:

| Algorithmic Role | Pseudocode | Python | JavaScript |
| --- | --- | --- | --- |
| Sequence length | LENGTH(A) | len(a) | a.length |
| Initialization | lo = 0, hi = n | lo = 0; hi = len(a) | let lo = 0; let hi = a.length |
| Loop condition | lo < hi | while lo < hi: | while (lo < hi) |
| Floor division | FLOOR(...) | // 2 | Math.floor(... / 2) |
| Comparison | A[mid] < x | a[mid] < x | a[mid] < x |
| Narrow left | lo = mid + 1 | lo = mid + 1 | lo = mid + 1 |
| Narrow right | hi = mid | hi = mid | hi = mid |
| Output | RETURN lo | return lo | return lo |

These are **syntactic and library-operation translations**; candidate-interval update rules stay unchanged.

### 6.1. Important Differences in Numbers

Python has arbitrary-precision integers within available memory. JavaScript's `Number` type uses 64-bit binary floating point; integers are represented exactly in the safe-integer range from \(-(2^{53}-1)\) to \(2^{53}-1\). If an application compares integer codes beyond that range, `Number` can lose precision. JavaScript also has `BigInt`, yet `BigInt` cannot be mixed with `Number` in many arithmetic operations.

The code above preserves algorithmic intent within **an appropriate input domain**: array immutable during search; values are finite integers, consistently comparable, free of `NaN`; array indices within exact `Number` range. Never claim "identical comparison syntax guarantees identical results" across all values of all types.

**Do not mechanically use bit shifts to compute `mid`.** In JavaScript, bitwise operators on `Number` typically convert operands to 32-bit integers; expressions like right-shift can fail on large indices. `Math.floor` on division accurately expresses floor division in the index domain considered.

### 6.2. Preserving Error Contracts

Neither the Python nor JavaScript version above **validates inputs itself**, to keep focus on the algorithm. If a production API requires rejecting unsorted arrays, `null`, `NaN`, or non-numeric items, an explicit validation layer must be designed. Python may raise `TypeError` when comparing incompatible types; JavaScript may perform implicit coercion. Hence, "same algorithm" is not enough to claim "same error behavior" without adding a shared input contract and tests.

## 7. Representation in C++: Indices, Types, and Memory Boundaries

C++ expresses the same rules while requiring explicit attention to index types and memory bounds:

~~~cpp
#include <cstddef>
#include <vector>

std::size_t lower_bound_index(
    const std::vector<long long>& a,
    long long x
) {
    std::size_t lo = 0;
    std::size_t hi = a.size();

    while (lo < hi) {
        std::size_t mid = lo + (hi - lo) / 2;

        if (a[mid] < x) {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }

    return lo;
}
~~~

In this code:

- `std::size_t` is an unsigned integer type suited for object sizes.
- The vector is passed by `const` reference, preventing the function from modifying contents through that reference (does not by itself solve concurrent modification by another thread).
- Using `lo + (hi - lo) / 2` avoids `lo + hi` potentially overflowing.
- Since \(0\leq lo\leq hi\), unsigned subtraction never goes negative in valid states.
- Returning `a.size()` indicates "no qualifying position," differing from the `-1` convention of some search APIs.

The C++ standard library provides `std::lower_bound`:

~~~cpp
#include <algorithm>
#include <cstddef>
#include <vector>

std::vector<long long> a{2, 4, 4, 7};
auto it = std::lower_bound(a.begin(), a.end(), 4LL);
std::size_t index = static_cast<std::size_t>(it - a.begin());
// index equals 1
~~~

The library returns an **iterator** rather than an integer index directly; iterator subtraction works only for appropriate iterator categories such as `vector` iterators. For other containers, distance calculation and operation cost can differ. Never assume all iterators provide random access or all iterator subtractions are \(O(1)\).

Comparing C++ against Python/JavaScript demands special care:

- **Numeric types:** `long long` has a finite range, while Python `int` has no such fixed ceiling.
- **Indices:** `size_t` is unsigned; evaluating `hi - 1` when `hi = 0` produces unintended wraparound.
- **Preconditions:** `std::lower_bound` likewise requires the range to be partitioned with respect to the search comparison condition; ascending sort is a simple, safe precondition in this lesson.
- **Mutable state:** Under multithreading, unsynchronized reading and writing of a vector causes data races and severe consequences, not merely "occasionally wrong searches."

### 7.1. Comparison of Versions

| Aspect | Python | JavaScript | C++ |
| --- | --- | --- | --- |
| Variables `lo, hi` | `int` | `Number` | `std::size_t` |
| Non-negative difference integer division | `//` | `Math.floor(... / 2)` | `/` on integers |
| Element access | `a[mid]` | `a[mid]` | `a[mid]` |
| Non-mutation | By function contract | By function contract | `const` reference protects via reference |
| Related library function | `bisect_left` | No direct standard array equivalent across all JS runtimes | `std::lower_bound` |
| Points to verify | Runtime data types, sortedness | `Number`, `NaN`, type coercion, integer bounds | Overflow, unsigned indices, iterators, lifetime |
| Iterative version complexity | \(O(\log(n+1))\), \(O(1)\) aux | \(O(\log(n+1))\), \(O(1)\) aux | \(O(\log(n+1))\), \(O(1)\) aux |

These complexities assume **a model where each access and comparison has constant cost**, on a random-access sequence. A very expensive comparison or data stored on disk/network can make real-world time differ dramatically.

## 8. Expressing the Same Algorithm as a State-Transition System

Pseudocode and code describe "how," while a **state-transition system** writes steps as mathematical relations. With `A` and `x` fixed, the state can be:

\[
s=(lo,hi),
\quad 0\leq lo\leq hi\leq n.
\]

Initial state \(s_0=(0,n)\). Let:

\[
m=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor.
\]

Transition rule while \(lo<hi\):

\[
(lo,hi)\longrightarrow
\begin{cases}
(m+1,hi),&\text{if }a_m<x,\\
(lo,m),&\text{if }a_m\geq x.
\end{cases}
\]

If \(lo=hi\), it is a terminal state and the result is \(lo\). On inputs satisfying the precondition, every looping state has **exactly one** next state. This system is a **deterministic** model at the chosen abstraction level.

### 8.1. Keeping Core Steps, Dropping Syntax

The state-transition model never mentions Python colons, JavaScript/C++ braces, variable sizes, or `while` mechanics. It preserves only:

1. Two candidate bounds.
2. Middle index computed by a definite rule.
3. One comparison.
4. One boundary update.
5. Termination condition.

A program running on real hardware performs many smaller steps: reading elements, loading registers, subtracting, comparing, conditional branching. **One abstract transition step is not automatically one CPU instruction.** The goal of this model is analyzing invariants and iteration complexity, not simulating an entire processor.

### 8.2. Execution Traces and Multiple Granularities

For \(A=[2,4,4,7]\), \(x=4\), the boundary trace is:

\[
(0,4)\to(0,2)\to(0,1)\to(1,1).
\]

We can "zoom in" on each step into states carrying a program counter:

~~~text
(CHECK, 0,4) -> (MID,0,4)
(MID,0,4)   -> (COMPARE,0,4,2)
(COMPARE,0,4,2) -> (UPDATE_HI,0,4,2)
(UPDATE_HI,0,4,2) -> (CHECK,0,2)
...
~~~

The two representations have different step counts yet describe the same procedure at two abstraction levels. When comparing traces, compare at **corresponding checkpoints**, such as after each loop iteration, rather than demanding equal machine-instruction counts.

## 9. Proving Correctness Independent of Programming Syntax

If all three programs are built from the same pseudocode, we have grounds to trust they match. Yet a more rigorous way is **proving on the abstract algorithm**, then verifying each implementation against those rules.

### 9.1. Binary Search Invariant

At the start of each iteration, we use three assertions:

\[
0\leq lo\leq hi\leq n,
\]

\[
\forall j<lo,\quad a_j<x,
\]

\[
\forall j\geq hi\ \text{with }j<n,\quad a_j\geq x.
\]

The second states that **every index left of `lo` was excluded as too small**. The third states that **every index from `hi` to the end is confirmed large enough**. The target position always belongs to the closed interval of insertion positions from `lo` to `hi`.

**Initialization:** With `lo=0` and `hi=n`, both regions "left of `lo`" and "from `hi` to `n-1`" are empty. The assertions hold; \(0\leq0\leq n\leq n\).

**Maintenance in branch `a[mid] < x`:** Since `A` is non-decreasing, for all \(j\leq mid\), \(a_j\leq a_{mid}<x\). Setting `lo=mid+1` still keeps all elements before `lo` less than `x`. `hi` is unchanged, so the right condition holds. `mid` lies in \([lo,hi)\), so bounds do not cross.

**Maintenance in branch `a[mid] >= x`:** Since `A` is non-decreasing, for all \(j\geq mid\), \(a_j\geq a_{mid}\geq x\). Setting `hi=mid` preserves the right condition. `lo` is unchanged, so the left condition holds.

**Termination:** Loop stops when `lo=hi=k`. From the invariant:

\[
\forall j<k,\ a_j<x
\quad\text{and}\quad
\forall j\geq k,\ a_j\geq x
\]

over valid indices. Thus \(k\) is exactly the first index with value not less than `x`, or equal to `n` if no such index exists.

This proof mentions neither Python, JavaScript, nor C++; it rests on **the specification, ordering of `A`, and update rules**. Any implementation obeying those steps on valid inputs inherits the correctness proof.

### 9.2. Proving Termination via a Variant Function

Let \(V=hi-lo\). While looping, \(V\) is a positive integer.

- If `a[mid] < x`, update `lo'=mid+1`. Since \(mid\geq lo\), \(hi-lo'<hi-lo\).
- If `a[mid] >= x`, update `hi'=mid`. Since \(mid<hi\), \(hi'-lo<hi-lo\).

Since \(V\) is non-negative and strictly decreases after each pass, the loop **must terminate**. Dropping `+ 1` in the `lo` update branch causes `V` to stay unchanged when the interval has one element and `mid=lo`: a classic source of infinite loops.

### 9.3. Iteration Count Analysis

With \(L=hi-lo>0\), after one step the new interval length is at most \(\lceil L/2\rceil\) under certain countings, and can be bounded even more tightly by exact branch counting. The core point is that the candidate interval shrinks by roughly half. After \(k\) steps, length drops exponentially, so worst-case step count has order:

\[
T(n)=O(\log(n+1)).
\]

Each step performs one `A[mid]` access, one comparison, and a few integer operations. On **an array with constant-cost random access** and constant-cost comparisons, time is \(O(\log(n+1))\) and auxiliary space is \(O(1)\).

The data-structure assumption matters: if `A` is a singly linked list supporting only sequential access, reaching element `mid` can cost \(O(n)\) traversal steps. Then code simulating indexed access will not achieve the expected performance even though comparison count is still \(O(\log n)\).

### 9.4. Counterexamples When Translating One Line Wrong

| Wrong Change | Counterexample Input | Result or Risk |
| --- | --- | --- |
| Return `mid` immediately on `a[mid] == x` | `[2,4,4,7]`, `x=4` | May return 2 instead of 1 |
| Assign `lo=mid` in `a[mid] < x` branch | `[2]`, `x=3` | Can loop infinitely |
| Assign `hi=mid-1` in `a[mid] >= x` branch | `[2,4,7]`, `x=4` | Skips index 1, returns wrong answer |
| Loop only while `lo+1 < hi` without adjusting return | `[2]`, `x=3` | May return 0 instead of 1 |
| Return `-1` when `a[mid] == x` not found | `[2,4,7]`, `x=5` | Breaks lower-bound contract: must return 2 |
| Drop sorted precondition | `[7,2,4]`, `x=5` | Cannot validly discard half the interval |

This is the difference between **translating syntax** and **preserving an algorithm**: a single comparison sign or update expression can break the specification.

## 10. Iteration, Recursion, and Functional Style: Same Rules, Different Memory

We can express lower bound recursively on interval \([lo,hi)\):

~~~python
from collections.abc import Sequence


def lower_bound_recursive(a: Sequence[int], x: int) -> int:
    def search(lo: int, hi: int) -> int:
        if lo == hi:
            return lo

        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            return search(mid + 1, hi)
        return search(lo, mid)

    return search(0, len(a))


assert lower_bound_recursive([2, 4, 4, 7], 4) == 1
assert lower_bound_recursive([], 5) == 0
~~~

At the abstract algorithm level, each `search` call corresponds to **one interval-narrowing step** of the iterative version. The invariant and correctness proof stay identical.

However, the recursive version holds calls on the **call stack**, typically needing \(O(\log(n+1))\) stack frames in standard models rather than \(O(1)\) auxiliary variables in the iterative version. Some languages or compilers can optimize tail calls, yet that optimization must not be assumed present across all runtimes. Python does not guarantee tail-call elimination.

### 10.1. "Pure Function" Style and State

For the same inputs `A, x`, a function that only reads `A` and returns an index can be designed without side effects. A loop with `lo, hi` mutates **internal local state**, yet can still be viewed as "observably pure" if it never mutates external data, uses no hidden state, and always returns the same output for the same input.

Conversely, a recursive implementation is not automatically a pure function: if it mutates global variables, writes files, or calls external services, it still has side effects. What decides purity is **interface and behavior**, not whether `while` or `return` is used.

### 10.2. Writing as a Recurrence Over State

We can define the result function \(B(lo,hi)\) by the equation:

\[
B(lo,hi)=
\begin{cases}
lo,&lo=hi,\\
B(mid+1,hi),&lo<hi\land a_{mid}<x,\\
B(lo,mid),&lo<hi\land a_{mid}\geq x,
\end{cases}
\]

with \(mid=lo+\lfloor(hi-lo)/2\rfloor\).

This representation is concise and close to recursion while describing the exact same interval narrowing. A state-transition trace expresses each step of the rule, whereas a recurrence equation expresses the return value via sub-calls.

## 11. Second Example: Euclid's Algorithm in Multiple Forms

Lower bound exploits sortedness of a sequence. To see algorithm language-independence even more clearly, consider a classic arithmetic procedure: **finding the greatest common divisor (GCD)** by modulo division.

Given two **non-negative** integers \(a,b\), not both 0, find the largest positive integer dividing both `a` and `b`. We choose domain \(a,b\geq0\), \(a+b>0\) to avoid debate over how \(\gcd(0,0)\) is defined in some contexts.

Core property:

\[
\gcd(a,b)=\gcd(b,a\bmod b)\qquad (b>0).
\]

When \(b=0\), the result is \(a>0\). This gives rise to multiple representations of **the same Euclid's algorithm**.

### 11.1. In Prose

Repeat while the second number is nonzero: compute the remainder when dividing the first number by the second; make the second number the new first number and the remainder the new second number. When the second number becomes 0, return the first number.

### 11.2. Pseudocode

~~~text
ALGORITHM GCD(a, b)
    # a, b are non-negative integers and a+b>0.
    WHILE b != 0 DO
        r <- a MOD b
        a <- b
        b <- r
    END WHILE
    RETURN a
~~~

Note that the last two assignments rely on the remainder computed from the **old values** of `a,b`. Writing it in a way that overwrites `a` before computing the remainder without a temporary variable computes a different expression from the original algorithm.

### 11.3. Python: Iterative and Recursive

~~~python
def gcd_iterative(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Require a,b >= 0 and a+b > 0")
    while b:
        a, b = b, a % b
    return a


def gcd_recursive(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Require a,b >= 0 and a+b > 0")
    if b == 0:
        return a
    return gcd_recursive(b, a % b)


assert gcd_iterative(48, 18) == 6
assert gcd_recursive(48, 18) == 6
assert gcd_iterative(0, 7) == 7
~~~

Python's simultaneous assignment `a,b = b,a%b` evaluates all right-hand expressions before updating variables; that is why it preserves the pair transformation \((a,b)\to(b,a\bmod b)\).

### 11.4. JavaScript: Same Transition Rule

~~~javascript
function gcd(a, b) {
  if (!Number.isSafeInteger(a) || !Number.isSafeInteger(b)
      || a < 0 || b < 0 || (a === 0 && b === 0)) {
    throw new RangeError("Require two safe, non-negative integers not both 0");
  }

  while (b !== 0) {
    const r = a % b;
    a = b;
    b = r;
  }
  return a;
}

console.assert(gcd(48, 18) === 6);
console.assert(gcd(0, 7) === 7);
~~~

The JavaScript version uses `Number.isSafeInteger` to avoid accepting numbers that already lost precision beyond safe integers. If GCD for huge integers is needed, `BigInt` can be used consistently, yet **never mix `Number` and `BigInt`**. The Python version uses arbitrary-length integers subject to program resource limits.

### 11.5. State-Transition System and Trace

The minimal configuration is pair \((a,b)\). For \(b>0\), define:

\[
(a,b)\longrightarrow(b,a\bmod b).
\]

Terminal states are all valid pairs \((a,0)\); result is `a`. For \((48,18)\):

\[
(48,18)\to(18,12)\to(12,6)\to(6,0).
\]

**Invariant:** Value \(\gcd(a,b)\) is unchanged across every transition, since every common divisor of `a,b` is also a common divisor of `b` and the remainder, and vice versa. **Termination:** When `b>0`, remainder `r` satisfies \(0\leq r<b\). The second component strictly decreases in non-negative integers, so transitions cannot continue forever. At state \((g,0)\), the invariant gives \(\gcd(a_{\mathrm{initial}},b_{\mathrm{initial}})=g\).

This proof establishes the algorithm mathematically before choosing language constructs. If a piece of code updates \((a,b)\) to \((a,a\bmod b)\) instead of \((b,a\bmod b)\), it **is no longer this Euclidean algorithm**, even though it looks similar.

### 11.6. Do Not Widen Input Domain While Forgetting Modulo Semantics

Across languages, the `%` operator on negative numbers can follow **dividend-sign remainder** or other conventions. Python and JavaScript do not always give the same `%` result for negative operands. Here we avoid ambiguity via the **non-negative** precondition and ensuring `b>0` when taking remainder. To support negative numbers, normalization and boundary cases must be handled carefully; for example, in some fixed-width integer languages, taking the absolute value of the smallest negative integer can overflow.

A lesson on multiple languages is not just writing matching syntax; it also requires comparing **operator semantics** at boundary cases.

## 12. When Expressed as a Declarative Query, Is It Still "The Same Algorithm"?

In imperative programming, we write **execution steps**. In some models like SQL, we describe **the desired result**, while the system picks an execution plan. Both can solve the same problem yet are not necessarily the same algorithm.

Suppose a database has a table of `(position,value)` pairs. Column `position` stores consecutive integers from 0 to \(n-1\), and values are sorted non-decreasingly by `position`. Then the lower-bound intent can be written in SQL:

~~~sql
SELECT COALESCE(MIN(position), :n) AS lower_bound
FROM sorted_items
WHERE value >= :target;
~~~

In this sample query, `:n` and `:target` are parameters passed through a parameterized query API; one must ensure `:n` equals the exact row count of the dataset and `position` is truly contiguous, unique, and 0-based. If no row matches, `MIN` returns `NULL` and `COALESCE` returns `n`. With matching rows, `MIN(position)` selects the smallest index.

**Crucial point:** SQL does not guarantee physical row order without an appropriate sort specification. Never treat "which row number the DB read out" as a stable index. Here `position` is data **explicitly stored and constrained by the system**, not an implicit record offset on disk.

The query above returns **the same mathematical result** as lower bound when model conditions hold, yet the DB optimizer may choose a table scan, index lookup, or another plan. There is no basis to conclude the DB actually executes the exact binary search pseudocode from Section 3. Speed also depends on data, indexes, statistics, transactions, I/O latency, and server configuration.

### 12.1. Same Result Does Not Mean Same Complexity

| Approach | Characteristics | Typical Cost in Simple Model |
| --- | --- | --- |
| Left-to-right scan on sorted array | Inspects elements sequentially | \(O(n)\) time, \(O(1)\) auxiliary space |
| Array binary search | Picks middle, discards half interval | \(O(\log(n+1))\) time, \(O(1)\) auxiliary space |
| Recursive binary search | Same half-interval elimination | \(O(\log(n+1))\) time, \(O(\log(n+1))\) stack |
| SQL query taking qualifying `MIN(position)` | Declares result to compute | No single fixed cost; plan-dependent |
| B-tree index in DB | Organizes access via tree structure | Typically reduces lookup steps, though concrete cost is system-dependent |

These assessments assume constant-cost comparison and array access. When data resides on disk, random access can be costlier than sequential reads. An algorithm with fewer comparisons need not have lower actual latency across all environments.

### 12.2. Data-Model Representation Is Also a Design Decision

An array keeps explicit order via index; a set has no element order; a hash table checks key existence very fast on average yet does not directly support ordered "first index"; a balanced search tree can find the smallest element ≥ target without a contiguous array.

Changing data structures may require changing both the algorithm and **the interface specification**. For instance, a search tree returns a **node or value** rather than a 0-based index; that is the same ordered threshold-lookup idea, yet not naturally identical to an array insertion-position function.

## 13. Verifying Whether Representations Agree

A single test checks only one case. To increase confidence, combine **invariant proofs**, **boundary testing**, **property-based testing**, and **cross-checking multiple implementations**.

### 13.1. Building a Shared Test Dataset

A simple test suite can be stored conceptually as input and expected-output pairs:

~~~json
[
  {"a": [],              "x": 4, "expected": 0},
  {"a": [2, 4, 4, 7],    "x": 4, "expected": 1},
  {"a": [2, 4, 4, 7],    "x": 5, "expected": 3},
  {"a": [2, 4, 4, 7],    "x": 9, "expected": 4},
  {"a": [2, 4, 4, 7],    "x": 1, "expected": 0},
  {"a": [3, 3, 3],       "x": 3, "expected": 0},
  {"a": [-5, -1, 2, 2],  "x": -2, "expected": 1}
]
~~~

Python, JavaScript, and C++ can all run against **the same inputs and expected outputs**. When passing test data via JSON, mind JavaScript's `Number` limits for large integers. If using a test dataset containing numbers exceeding \(2^{53}-1\), specify string-number conventions, `BigInt`, or an adequately precise format; otherwise discrepancies may stem from data interchange rather than the algorithm.

### 13.2. Differential Testing Against an Easy-to-Understand Independent Reference

A reference implementation using linear search has simple logic:

~~~python
def reference_lower_bound(a: list[int], x: int) -> int:
    for index, value in enumerate(a):
        if value >= x:
            return index
    return len(a)


def test_lower_bound() -> None:
    samples = [
        [],
        [2],
        [2, 2, 2],
        [-5, -1, 2, 2, 8],
        [0, 1, 1, 1, 9, 11],
    ]

    for a in samples:
        for x in range(-7, 14):
            actual = lower_bound(a, x)
            expected = reference_lower_bound(a, x)
            assert actual == expected, (a, x, actual, expected)


test_lower_bound()
~~~

Here `lower_bound` is the Python function defined in Section 5. The suite checks many targets and duplicate patterns. Using a scanning algorithm as reference is better than comparing only two binary-search implementations that risk repeating **the same logic bug**.

Even so, finite testing does not prove correctness for all integers and all sequences. The invariant and termination proofs in Section 9 provide more general evidence under the stated preconditions.

### 13.3. Property-Based Testing

Beyond comparing against fixed expected outputs, we can check **mandatory properties**:

1. Result `i` lies within \(0\leq i\leq n\).
2. Every element before `i` is strictly less than `x`.
3. Every element from `i` to the end is not less than `x`.
4. Increasing `x` while holding `A` fixed **cannot move** lower bound leftward.
5. When `A` is unchanged, repeating the search returns the same result.
6. For any elements equal to `x`, the result must be their **first** position in the sequence.

Example checking the two core conditions in Python:

~~~python
def check_lower_bound_properties(a: list[int], x: int) -> None:
    i = lower_bound(a, x)
    assert 0 <= i <= len(a)
    assert all(value < x for value in a[:i])
    assert all(value >= x for value in a[i:])


check_lower_bound_properties([1, 2, 2, 2, 5], 2)
check_lower_bound_properties([1, 2, 2, 2, 5], 4)
check_lower_bound_properties([], 4)
~~~

In automated data generation tests, one must **generate sorted sequences**, rather than generating arbitrary sequences and calling binary search's output a bug when wrong. To test behavior on precondition-violating inputs, define an explicit policy (reject, check then sort, or no output guarantee).

### 13.4. Using Traces to Diagnose Discrepancies

When two implementations produce different results, log tuples step by step:

~~~text
(iteration, lo_before, hi_before, mid, a_mid,
 branch, lo_after, hi_after)
~~~

Compare at **each matching iteration**, rather than comparing individual machine instructions. If one version branches differently on iteration two, check how `mid` is computed, the comparison, and the update rules. If an implementation passes on small numbers yet fails on large inputs, examine overflow, type coercion, indexing, and data structures.

In production systems, avoid logging sensitive data directly. Use trace identifiers, summary values, or data protected according to application policy.

## 14. Process for Porting an Algorithm Across Models

Porting should proceed systematically rather than starting by swapping keywords one by one:

**Step 1 — Lock down a language-independent specification.** Write input domain, output, boundary conditions, no-match rules, and side-effect requirements. For instance, lower bound returns indices 0 to `n`, not `-1`.

**Step 2 — Write concise pseudocode.** Identify state variables, stopping conditions, and every branch. If phrases like "keep the left half" are vague, clarify with indices and open/closed intervals.

**Step 3 — Choose other representations suited to the purpose.** Flowcharts aid discussing control flow; state-transition systems suit step analysis; recurrence equations suit recursion; code is where runtime is examined.

**Step 4 — Prove in the abstract model.** State invariants, prove initialization–maintenance–termination, and give a decreasing function. For problems with multiple valid steps, clarify nondeterminism and requirements over all traces.

**Step 5 — Pick data types with adequate value ranges.** Check negative integers, integer division, modulo, `NaN`, overflow, array length, and comparison types. Never assume all languages apply an operator under the same convention.

**Step 6 — Map each key operation.** `lo`, `hi`, `mid`, comparisons, and both updates in code must match pseudocode. Input validation can be added without altering valid-input outputs, provided the new API contract is documented.

**Step 7 — Run shared tests and counterexamples.** Include empty, single-element, all-equal, out-of-range low/high, negative numbers, and large data. Compare both results and traces when needed.

**Step 8 — Re-evaluate resources in the new environment.** Recursion has stack; C++ has fixed-width numeric types; JavaScript has `Number`; DB data has I/O cost; compilation and OS execution also affect performance.

**Step 9 — Document what is preserved.** Separate three claims: same outputs on valid inputs; same abstract procedure; measured performance under stated conditions. Never deduce the third claim from the first two.

## 15. Common Misconceptions and Algorithm-Translation Bugs

| Misconception | Issue | Fix |
| --- | --- | --- |
| Same function name means same algorithm | Names do not dictate conditions and outputs | Read specification, invariants, and rules |
| Same output on one example means equivalence | Misses boundary inputs and other branches | Use diverse tests and proofs |
| Translating integer division as `/` in every language | Many languages produce floating-point results | Use floor/integer division per language rules |
| Returning immediately upon seeing target | Fails to return first position on duplicates | Keep `hi=mid` branch for lower bound |
| Converting `while` to recursion keeps memory unchanged | Recursion holds calls on call stack | Count stack space too |
| Same Big-O means identical real-world speed | Differs in constants, cache, runtime, I/O, representation | Benchmark in the target environment |
| Running on one machine means right on all platforms | Numeric types, compilers, libraries, and permissions differ | Document and test across environments |
| Invalid input is an "algorithm bug" | May violate published preconditions | Distinguish caller API error, data error, and algorithm bug |
| SQL `MIN` definitely runs binary search | SQL declares output; DB chooses execution plan | Inspect actual query plan and indexes |
| Two implementations failing the same way proves rightness | Cross-testing can share the same false assumption | Use independent oracles and mathematical invariants |

## 16. Guided Practice Exercises

### Exercise 1 — Reading Another Implementation

Given code:

~~~python
def search(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] <= x:
            lo = mid + 1
        else:
            hi = mid
    return lo
~~~

**Question:** Is this the lower bound from this lesson? If not, state the specification it implements and give a distinguishing example.

**Hint:** This is **upper bound** under a non-decreasingly sorted sequence: the first index with an element **strictly greater than** `x`, or `n`. For `A=[2,4,4,7]`, `x=4`, lower bound is 1 whereas this code returns 3. Changing `<` to `<=` changed the algorithm's postcondition.

### Exercise 2 — Proving Termination

Someone writes an iterative version with two branches: if `a[mid] < x` then `lo=mid`, else `hi=mid`. Find an example where it fails to terminate.

**Hint:** `A=[2]`, `x=3`, initially `lo=0,hi=1,mid=0`. Since `2<3`, `lo` stays 0, making no progress. Variant `hi-lo` fails to decrease. Must change to `lo=mid+1`.

### Exercise 3 — Comparing Three Python Versions

There are three methods: linear scan, iterative binary search, and recursive binary search. Fill in time/auxiliary-space complexities on a random-access array and state when each has a practical advantage.

**Hint:** Linear scan \(O(n)\)/\(O(1)\); iterative binary \(O(\log(n+1))\)/\(O(1)\); recursive binary \(O(\log(n+1))\)/\(O(\log(n+1))\) stack. For small data, scanning is simple and fast enough; large sorted data with many queries usually benefits from binary search. Do not guess real runtime from Big-O alone.

### Exercise 4 — Computing a Transition Trace

For `A=[1,3,3,6,9]` and `x=4`, list the pairs `(lo,hi)` after each step in the Section 8 model.

**Answer:** Start `(0,5)`, `mid=2`, `a[2]=3<4` so `(3,5)`; `mid=4`, `a[4]=9>=4` so `(3,4)`; `mid=3`, `a[3]=6>=4` so `(3,3)`. Returns 3.

### Exercise 5 — GCD and Boundary Conditions

Write the recursive version of Euclid's algorithm on two non-negative integers not both 0. List the trace for `(1071,462)` and explain why the algorithm terminates.

**Answer:** `(1071,462)` → `(462,147)` → `(147,21)` → `(21,0)`, returns 21. Each new remainder is strictly smaller than the preceding positive divisor; the second component is a non-negative integer strictly decreasing.

### Exercise 6 — Choosing Representations

A development team needs to: (a) explain an idea to beginners, (b) prove a loop never exceeds array bounds, (c) test differences between Python and JavaScript, (d) query ordered positions on a database table.

**Hint:** (a) use prose and flowcharts; (b) use pseudocode, invariants, transition systems; (c) use a shared test suite and numeric type limits; (d) use SQL or appropriate index-backed algorithms. Each tool answers a different question, without necessarily sharing the same computational method.

## 17. Summary

**An algorithm is the idea and rules solving a problem; a programming language is merely one way to express and implement those rules.** To move the same algorithm across pseudocode, flowcharts, programming languages, and state-transition systems, preconditions, postconditions, state, branches, boundary cases, and termination must remain consistent.

Lower-bound binary search shows how a single comparison operator can turn an algorithm finding the first position \(\geq x\) into one finding the first position \(>x\). Euclid's algorithm shows how a pair-transformation rule can be written via loops, recursion, or state transitions while preserving the exact mathematical invariant. And SQL representation highlights a key boundary: **same output does not mean same execution algorithm**.

In practice, correctness checks must accompany evaluation of data models, numeric types, memory, runtime, operating system, and data-access costs. This mindset helps learners read algorithms beyond one specific language, distinguish correctness from performance, and translate designs from abstract models into verifiable programs.
