# Base cases and progress toward smaller subproblems

A recursive algorithm solves a problem by calling itself on smaller inputs. This idea forms a valid solution only when two things are guaranteed: simple cases are handled directly, and each recursive step genuinely moves closer to one of those simple cases. If a base case is missing, or a subcall is not smaller than the current problem, the program may keep calling forever without returning a result.

In the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, we evaluate correctness along with time, memory, data movement, and operation count. This lesson focuses on the proof structure of recursive algorithms: defining the input domain, stating base cases, choosing a progress measure, proving termination, and using induction to prove the result. The same principles also apply to loops and algorithms processing finite data structures.

## 1. Problem specification and function contract

Before writing recursion, it is necessary to describe precisely what the function must do. A specification typically has three components:

- **Precondition**: the condition the input must satisfy before calling the function.
- **Postcondition**: the condition the result must satisfy when the function finishes normally.
- **Input domain**: the set of all inputs allowed by the precondition.

The contract of a function can be written as:

\[
\{P(x)\}\quad F(x)\quad \{Q(x,F(x))\},
\]

where \(P\) is the precondition and \(Q\) is the postcondition. The goal is to prove that for every \(x\) satisfying \(P\), the function terminates and the returned result satisfies \(Q\).

For example, the factorial function may have the specification:

- Precondition: \(n\) is a non-negative integer.
- Postcondition: the result equals \(n!=1\cdot2\cdots n\), with \(0!=1\).

The precondition is crucial. If we prove the function correct for \(n\ge0\), yet the program is called with \(n=-1\), that proof does not apply. Similarly, if a binary search function assumes a sorted array, its postcondition is not guaranteed when that precondition is violated.

A specification also helps distinguish two questions:

1. **Partial correctness:** if the function terminates, does the result satisfy the postcondition?
2. **Termination:** is the function guaranteed to terminate for every valid input?

A function can always return a correct result whenever it returns, yet still not be a complete algorithm if some valid inputs cause it to run forever. Total correctness requires both conditions.

## 2. Role of base cases

A base case is a case that the function can answer directly without calling itself. It creates a stopping point for the decomposition process.

For factorial:

\[
0!=1.
\]

Therefore, the recursive function can be written:

~~~text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

When \(n=0\), the function returns immediately. When \(n>0\), the function transitions to \(n-1\), which will eventually reach 0 if each call decreases by exact one unit.

Base cases must satisfy three requirements:

1. **Cover the required stopping points.** Every decomposition chain from a valid input must have a way to reach at least one base case.
2. **Answer that case correctly.** The returned value must satisfy the specification for that exact base input.
3. **Do not make unnecessary recursive calls.** The base branch must finish before executing the recursive step.

A problem may need multiple base cases. For example, the Fibonacci sequence commonly uses:

\[
F(0)=0,\qquad F(1)=1.
\]

Corresponding recursive function:

~~~text
fib(n):
    if n == 0:
        return 0
    if n == 1:
        return 1
    return fib(n - 1) + fib(n - 2)
~~~

Two base values are necessary because the recursive branch stops when the index reaches 0 or 1. If only \(n=0\) were handled, the call \(fib(1)\) would continue calling \(fib(0)\) and \(fib(-1)\); the input domain would no longer be handled properly.

### 2.1. Base cases must match the input domain

Suppose a function takes non-negative integers. If it only stops at \(n=1\), input \(n=0\) is not handled. Conversely, if the precondition is \(n\ge1\), base case \(n=1\) can be appropriate.

For arrays, a function processing the half-open interval \([l,r)\) usually has base case \(l\ge r\), i.e., an empty segment. If the problem requires handling a single element separately, condition \(r-l\le1\) can be used. Which condition to choose depends on how the problem is split and how the result is defined.

A base case should not be chosen merely because it makes the program stop in one example. It must accurately cover the smallest cases that can appear under the precondition and chosen decomposition.

## 3. Progress measure toward smaller subproblems

To prove recursion terminates, we need a quantity showing that the problem is moving closer to a stopping point. That quantity is called a **progress measure**, **variant function**, or *ranking function*.

Let \(\mu(x)\) be the measure of state \(x\). A common choice is a non-negative integer:

\[
\mu(x)\in\mathbb{N}.
\]

For every state that is not yet a base case, each recursive call must produce a child state \(x'\) such that:

\[
\mu(x')<\mu(x).
\]

Because there is no infinite decreasing chain of non-negative integers, the recursion cannot continue forever. It is forced to reach a state that no longer generates subcalls, namely a base case.

For example, with factorial, choose \(\mu(n)=n\). When \(n>0\), the subcall uses \(n-1\), and:

\[
\mu(n-1)=n-1<n=\mu(n).
\]

This measure is both non-negative on the input domain and strictly decreasing at each step. Those two conditions form a termination proof.

### 3.1. Strict decrease matters more than feeling “smaller”

A call that looks simpler in source code does not necessarily have a smaller input under a valid measure. Example:

~~~text
solve(n):
    if n == 0:
        return
    solve(n)
~~~

The function does not terminate for \(n>0\), because the new state still has the same value \(n\). There is no progress.

Another mistake:

~~~text
solve(n):
    if n == 0:
        return
    solve(n + 1)
~~~

The input gets larger after each call. The base case exists yet can never be reached from \(n>0\).

With integer division, boundary values must be checked. For instance, \(n/2\) under floor division is smaller than \(n\) only when \(n>1\). If the base case is only \(n=0\), input \(n=1\) will further call \(solve(0)\), which terminates after one step; whereas if the formula uses \(\lceil n/2\rceil\), input 1 will remain 1. Base cases and division must be examined together.

### 3.2. Measures do not have to be numeric sizes

A measure can be:

- Number of elements left to process.
- Length of a subsegment or number of bits of an integer.
- Number of unvisited vertices in a finite graph.
- Number of elements not yet placed in their right positions.
- Number of remaining steps in a state.
- A tuple of values compared lexicographically.

For example, in DFS on a finite graph, each new call is made for an unmarked vertex. By marking a vertex before recursing on adjacent vertices, the number of unvisited vertices decreases after each new discovery. Since the number of vertices is finite, infinitely many new vertices cannot be discovered.

For Euclid's algorithm, a suitable measure is the remainder or the second component of the argument pair. We will prove this concretely in the examples section.

### 3.3. Well-founded orders

The core condition is not merely “the value decreases”, but that states are ordered by a relation with no infinite descending chains. Such a relation is called a well-founded order.

The non-negative integers with the usual less-than relation are one example. Some problems require a more complex measure, such as a pair \((a,b)\) compared lexicographically:

- \((a',b')\) is smaller than \((a,b)\) if \(a'<a\); or
- \(a'=a\) and \(b'<b\).

If both components are non-negative integers and each step decreases under lexicographical order, we can still prove no infinite descending chain exists. This type of measure is useful when an algorithm has multiple phases: the main phase decreases \(a\), while within the same phase it decreases \(b\).

In most basic exercises, choosing a single non-negative integer such as segment length or remaining element count suffices. However, when a simple measure does not decrease on every branch, a more suitable relation or tuple measure may be needed.

## 4. Termination proofs and correctness proofs

These two proofs are related yet do not replace each other.

A **termination proof** answers: do the calls stop after finitely many steps? We exhibit a measure always belonging to a well-founded set and strictly decreasing after every non-base call.

A **correctness proof** answers: when the function terminates, does the returned result match the specification? We usually use induction on the measure or the structure of the input.

A proof template for a recursive function \(F(x)\) is as follows:

1. Identify the input domain \(D\), precondition \(P(x)\), and postcondition \(Q(x,F(x))\).
2. Prove every base case in \(D\) returns a result satisfying \(Q\).
3. For a non-base state, prove the recursive arguments still belong to the valid domain and have a smaller measure.
4. Assume calls on smaller states return correctly according to the specification.
5. Based on the inductive hypothesis and the combining step, prove the result in the current state satisfies \(Q\).
6. Combine the inductive proof with the termination proof to conclude the function is totally correct.

In step 4, one must not arbitrarily assume that subcalls are correct. That assumption must be tied to a smaller measure and justified by the chosen induction principle.

## 5. Example 1: Factorial

Consider the function:

~~~text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

### Specification

- Input domain: \(n\in\mathbb{N}\).
- Postcondition: the result equals \(n!\), where \(0!=1\) and \(n!=n\cdot(n-1)!\) when \(n>0\).

### Termination proof

Choose \(\mu(n)=n\). For \(n=0\), the function finishes immediately. For \(n>0\), the subcall receives \(n-1\), a non-negative integer smaller than \(n\). Hence the measure strictly decreases and cannot decrease infinitely. The function terminates for all \(n\in\mathbb{N}\).

### Correctness proof by induction

- **Base case:** For \(n=0\), the function returns 1. By definition, \(0!=1\), so the result is correct.
- **Inductive step:** Assume the function returns \((n-1)!\) when the input is \(n-1\), with \(n>0\). The function returns \(n\cdot factorial(n-1)\). By the inductive hypothesis, this value is \(n\cdot(n-1)!=n!\). Hence the result is correct for \(n\).

Thus the function terminates and returns \(n!\) for every non-negative integer.

### Recursion depth and cost

Each call decreases \(n\) by one unit, so there are about \(n+1\) calls from input \(n\) down to the base case. If each call performs a constant number of operations, the time is \(\Theta(n)\). If each call creates a stack frame, the stack depth is \(\Theta(n)\). Proving progress therefore also helps us understand the memory limits of a recursive implementation.

## 6. Example 2: Binary search on a half-open interval

Given array \(A\) sorted in non-decreasing order and target value \(x\). We represent the search region by the half-open interval \([l,r)\), consisting of indices \(l,l+1,\ldots,r-1\).

~~~text
binarySearch(A, x, l, r):
    if l == r:
        return NOT_FOUND

    mid = l + floor((r - l) / 2)

    if A[mid] == x:
        return mid
    if x < A[mid]:
        return binarySearch(A, x, l, mid)
    return binarySearch(A, x, mid + 1, r)
~~~

The initial call uses \([0,n)\), where \(n\) is the number of elements.

### Specification

- Precondition: \(A\) is sorted in non-decreasing order and \(0\le l\le r\le n\).
- Postcondition: if an index \(k\) is returned, then \(l\le k<r\) and \(A[k]=x\); if NOT_FOUND is returned, no index in the original interval contains \(x\).

### Base case

When \(l=r\), the search interval is empty. No elements remain to check, so returning NOT_FOUND is correct.

### Progress measure

Choose the interval length:

\[
\mu(l,r)=r-l.
\]

If the interval is non-empty then \(r-l\ge1\). Set \(mid=l+\lfloor(r-l)/2\rfloor\).

- The left branch calls on \([l,mid)\). The new length is \(mid-l=\lfloor(r-l)/2\rfloor\), smaller than the old length.
- The right branch calls on \([mid+1,r)\). The new length is \(r-mid-1\), also smaller than the old length.

Hence, every recursive call has a shorter interval. Length is a non-negative integer, so the function terminates.

### Correctness proof

If \(A[mid]=x\), the function returns an index containing \(x\), satisfying the postcondition.

If \(x<A[mid]\), because the array is sorted, all elements from \(mid\) onward are greater than or equal to \(A[mid]\), so they cannot equal \(x\). If \(x\) is in the current interval, it must lie in \([l,mid)\). The recursive call preserves the exact region that can contain \(x\).

If \(x>A[mid]\), all elements from \(l\) to \(mid\) are less than or equal to \(A[mid]\), so they cannot equal \(x\). If \(x\) is in the current interval, it must lie in \([mid+1,r)\). The recursive call also preserves the exact region that can contain \(x\).

Because the subcall terminates and is correct by the inductive hypothesis on the shorter interval, its result is also correct for the current interval. When the interval is empty, no element satisfies the condition. Thus the function returns a valid position if found, and returns NOT_FOUND only when the value does not exist.

### Why use a half-open interval?

The interval \([l,r)\) has exact length \(r-l\), an empty interval is represented by \(l=r\), and the two subintervals do not overlap:

\[
[l,mid)\quad\text{and}\quad[mid+1,r)
\]

once the middle element has been checked. This convention makes the base case and progress measure clear, while reducing off-by-one errors.

## 7. Example 3: Euclid's algorithm for greatest common divisor

For two non-negative integers \(a,b\), Euclid's algorithm uses the property:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\qquad b>0.
\]

Recursive function:

~~~text
gcd(a, b):
    if b == 0:
        return a
    return gcd(b, a mod b)
~~~

### Specification and base case

The precondition is \(a\ge0\) and \(b\ge0\). The postcondition is that the function returns the non-negative greatest common divisor of \(a,b\). When \(b=0\), every positive integer divides 0, and the greatest common divisor of \(a\) and 0 is \(a\). Therefore, returning \(a\) is correct.

### Progress

When \(b>0\), the remainder \(r=a\bmod b\) satisfies:

\[
0\le r<b.
\]

The next call is \(gcd(b,r)\). Choose the second component as the measure, \(\mu(a,b)=b\). After the call, the new measure is \(r\), smaller than \(b\) and still non-negative. Hence the algorithm terminates.

### Correctness

For \(b>0\), a number divides both \(a\) and \(b\) if and only if it divides both \(b\) and \(a\bmod b\). Therefore the two pairs have the same set of common divisors and:

\[
\gcd(a,b)=\gcd(b,a\bmod b).
\]

By the inductive hypothesis, the smaller call returns \(\gcd(b,a\bmod b)\), which equals \(\gcd(a,b)\). The case \(b=0\) has already been handled correctly. Therefore the function returns the right result for every pair of non-negative integers.

This example shows that the progress measure does not have to be the first argument. Looking only at \(a\), its value can increase from \(a\) to \(b\). It is the second component that strictly decreases.

## 8. When a step creates multiple subproblems

Many divide-and-conquer algorithms make more than one subcall. For instance, Merge Sort splits a segment into two smaller segments, sorts each segment, and merges the results.

For a segment of length \(n\):

- If \(n\le1\), the segment is already sorted and is a base case.
- If \(n>1\), split into two segments of lengths \(\lfloor n/2\rfloor\) and \(\lceil n/2\rceil\).
- Both lengths are smaller than \(n\), so each subcall makes progress.

Choose \(\mu(n)=n\). Every branch in the recursion tree has a strictly decreasing measure. Because each call makes finitely many subcalls and every branch has finite depth, the recursion tree has finitely many nodes.

To prove correctness, use induction on segment length:

1. A segment with at most one element is already sorted.
2. Assume the two subcalls correctly sort the two smaller segments.
3. The merge step takes two sorted segments and produces a segment containing the exact original elements in non-decreasing order.
4. Therefore, the resulting segment is properly sorted.

The condition “both subcalls are smaller” proves that the decomposition process terminates; the property of the merge operation proves that the produced result is correct. The two arguments take on two different roles.

If an algorithm creates \(k\) subcalls, we must verify that **all** branches have a smaller measure and belong to the valid domain. Proving only one branch decreases is insufficient if another branch can repeat an old state.

## 9. Progress in iterative algorithms

A loop does not call itself via a function call, yet it also needs a quantity proving that it will stop. This quantity is usually called a loop variant.

A loop termination proof typically has three parts:

1. The variant takes values in a well-founded set, usually the non-negative integers.
2. If the loop condition still holds, each iteration strictly decreases the variant.
3. When the variant can no longer decrease while staying in the value domain, the loop condition must become false.

Example:

~~~text
while n > 0:
    n = n - 1
~~~

Choose variant \(\mu=n\). For \(n>0\), each iteration decreases \(n\) by 1. Since \(n\) is a non-negative integer, the loop stops at \(n=0\).

To prove the loop returns the right result, we usually also need a **loop invariant**: a proposition true before the loop, maintained after each iteration, and combined with the exit condition to deduce the postcondition. The variant proves termination; the invariant proves computational content. The two concepts mirror the roles of progress and induction in recursion.

## 10. Common mistakes and how to detect them

| Mistake | Consequence | How to check |
|---|---|---|
| Missing base case | May recurse infinitely | Check the smallest input in the valid domain |
| Base case does not cover domain | Some inputs never reach a stopping branch | List boundary values and decomposition branches |
| Base case returns wrong result | Algorithm fails right at small subproblems | Compare directly against the specification |
| Subcall is not smaller | Cannot prove termination | Compute the measure before and after the call |
| Measure can become negative or decrease infinitely | Termination argument is invalid | Prove the value domain is well-founded |
| Only one branch decreases | Another branch may fail to terminate | Check every recursive subcall |
| Inductive hypothesis too weak | Insufficient information to prove combining step | Use strong induction if needed |
| Not checking preconditions | Conclusions applied outside proved domain | Explicitly record input domain and data assumptions |

A helpful debugging technique is tracing a few small inputs by hand. For example, for \(n=0,1,2\), write down the call sequence and measure at each step. This often reveals stopping-condition bugs or off-by-one indexing errors. However, testing a few cases does not replace a proof for all valid inputs.

## 11. Relationship between progress and complexity

A progress measure often indicates the maximum depth of a call chain, yet does not by itself determine total running time.

- If each step reduces \(n\) to \(n-1\), depth can be \(\Theta(n)\).
- If each step reduces \(n\) to \(\lfloor n/2\rfloor\), depth is usually \(\Theta(\log n)\).
- If each call creates two subproblems of size near \(n/2\), depth is \(\Theta(\log n)\), yet total number of calls can be \(\Theta(n)\).

Therefore, one must distinguish **recursion depth** from **total number of calls**. Depth usually relates to the call stack and critical path; total number of nodes in the recursion tree usually relates to total work. A tree with many branches can have small depth yet large total work.

Progress measures also help spot certain performance issues. If each step only reduces size by a constant amount, depth can be linear. If the problem can be halved, depth can be logarithmic. Still, the choice of decomposition must also preserve correctness and acceptable combining cost.

## 12. Reusable proof template

When writing a proof for a recursive function, it can be presented using the following template:

**Specification**

- Input domain: ...
- Precondition: ...
- Postcondition: ...

**Base cases**

- Stopping condition: ...
- Return value: ...
- Why that value satisfies the postcondition: ...

**Progress and termination**

- Measure: \(\mu(x)=...\).
- Value domain of the measure: ...
- For every non-base call, the new measure is ...
- Prove the new measure is strictly smaller and the decreasing relation has no infinite chains.

**Correctness**

- Inductive base: ...
- Inductive hypothesis on smaller inputs: ...
- Argument for the combining step: ...
- Conclude the postcondition holds for the current input.

**Resources**

- Recursion depth or iteration count: ...
- Total number of calls or work: ...
- Auxiliary memory and simultaneously live data regions: ...

This template does not replace concrete reasoning. Each blank must be filled with a condition, an inequality, or a reason tied to the algorithm under consideration.

## 13. Self-check

**Question 1.** A function takes a non-negative integer \(n\), stops when \(n=0\), and calls itself with \(n-1\) when \(n>0\). Which measure proves the function terminates?

**Answer:** \(\mu(n)=n\). It is a non-negative integer and decreases by exact one unit after each non-base call.

**Question 2.** Why is merely writing a branch if n == 0: return insufficient to prove a recursive function terminates?

**Answer:** One must prove that every call from a valid input reaches that branch. If a subcall fails to decrease or increases the measure, the base condition may never be reached.

**Question 3.** In binary search on interval \([l,r)\), what is the natural measure?

**Answer:** The length \(r-l\). Each branch retains a subinterval whose length is smaller than the current interval.

**Question 4.** Can a termination proof replace a correctness proof?

**Answer:** No. Termination only guarantees the function returns in finitely many steps. We must still prove the returned value satisfies the postcondition, usually by induction.

**Question 5.** A recursive call creates three subcalls. What must be checked about the measure?

**Answer:** Each subcall must lie within the valid domain and have a strictly smaller measure under a well-founded order. A single non-progressing branch can prevent the entire algorithm from terminating.

**Question 6.** In a loop, what roles do the variant and the invariant play?

**Answer:** The variant decreases to prove the loop terminates. The invariant is maintained across iterations and helps deduce the postcondition when the loop stops.

---

A reliable recursive algorithm needs proper stopping points, a progressing decomposition step, and a combining step that preserves the specification. Define the input domain first, choose a measure that decreases over a well-founded order, prove every branch makes progress, and use induction to confirm the result. This reasoning both establishes total correctness and provides information about recursion depth, call count, and memory needed by the algorithm.
