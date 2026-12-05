# Non-backtracking pointers and counting total advances

*Chapter: Loops*

A program segment can contain nested loops yet not necessarily run in quadratic time. What decides the complexity is the total number of times the inner loop body actually executes. If a pointer only moves forward and never moves back, the total number of times it advances throughout the entire program is bounded by the data length. Thanks to this, many two-pointer or sliding-window algorithms need only linear time despite having a while loop inside a for loop.

This technique is often called **counting total advances** or the **monotonic pointer argument**. Instead of multiplying the outer loop iteration count by the maximum step count of the inner loop, we count how many times a position can be crossed over the entire process.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies algorithm correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, problem hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. The monotonic pointer argument is an important operation-counting technique when analyzing mutually dependent loops.

## 1. Core idea: a position is crossed only finitely many times

Suppose an array has \(n\) elements and pointer \(j\) starts at position 0. During processing, \(j\) only increases:

\[
0\le j_0\le j_1\le\cdots\le j_t\le n.
\]

Because \(j\) never decreases and does not exceed \(n\), its total number of increments cannot exceed \(n-j_0\), and therefore cannot exceed \(n\).

This remains true even if each increment happens inside a while loop invoked from multiple outer iterations. Each time the outer loop enters, the pointer can continue from its old position rather than restarting from the beginning. The entire program has at most \(n\) pointer increments.

Example:

~~~python
j = 0
for i in range(n):
    while j < n and dieu_kien(i, j):
        j += 1
~~~

The for loop runs \(n\) times. Looking at a single run of while in isolation, it can increment \(j\) up to \(n\), i.e., at most \(O(n)\) times. Yet it cannot happen across \(n\) outer iterations that each while run increments \(j\) another \(n\) times, because \(j\) is not reset to 0. The total number of while body executions across the entire program is at most \(n\).

If each condition check and each processing step has \(O(1)\) cost, total time is \(O(n)\), not \(O(n^2)\).

## 2. Modeling monotonic pointers

A monotonic pointer is an index or position satisfying:

- It starts at a defined position.
- At each update, it moves in only one direction.
- It does not return to old positions.
- Its movement range is bounded by the data size or another limit.

For an increasing pointer, we usually have:

\[
j_{\mathrm{start}}\le j_{\mathrm{end}}\le n.
\]

For a pointer decreasing from the end of the array, we usually have:

\[
0\le j_{\mathrm{end}}\le j_{\mathrm{start}}.
\]

If a pointer only increases from 0 to \(n\), the maximum number of increments is \(n\). If it only decreases from \(n-1\) down to \(-1\), the maximum number of decrements is also \(n\).

Each step does not have to move by exactly one cell. If the pointer jumps forward, the number of updates can be even smaller. What matters is that the total distance along the movement direction is bounded, or the number of updates is directly bounded.

### 2.1. Counting updates and condition checks

A while loop usually checks the condition one last time when the condition becomes false:

~~~python
while j < n and dieu_kien(j):
    j += 1
~~~

If the loop body runs \(r\) times, the condition is usually evaluated \(r+1\) times, unless the process terminates due to short-circuiting on one component of the condition. Since \(r\le n\), the number of checks is also \(O(n)\).

If the while loop is placed inside a for loop running \(n\) times, there are at most \(n\) failed checks at the end of each outer entry, plus at most \(n\) successful checks corresponding to pointer increments. Total checks are \(O(n)\).

Therefore, when counting cost, do not count only loop body executions; count condition checks, initializations, and updates as well. Those components still have the same linear order.

## 3. Proving a linear bound by summation

Consider the code:

~~~python
j = 0
for i in range(n):
    while j < n and a[j] < nguong(i):
        j += 1
    xu_ly(i, j)
~~~

Suppose:

- nguong(i) is computed in \(O(1)\).
- Each check a[j] < nguong(i) costs \(O(1)\).
- xu_ly(i, j) costs \(O(1)\).
- Pointer j is never reassigned inside the for loop, only incremented.

Let \(r_i\) be the number of times the while body runs while processing value \(i\). The total number of pointer increments is:

\[
R=\sum_{i=0}^{n-1}r_i.
\]

Each increment increases \(j\) by 1. Initially \(j=0\), and throughout the process \(j\le n\). Therefore:

\[
\sum_{i=0}^{n-1}r_i=j_{\mathrm{end}}-j_{\mathrm{start}}\le n.
\]

The for loop has \(n\) iterations. Each has fixed cost outside the while loop; the number of while condition checks does not exceed the number of increments plus the number of outer loop entries. Hence:

\[
T(n)=O(n)+O(R)=O(n).
\]

This is a global upper-bound proof. It does not require each \(r_i\) to be small; one outer iteration may advance the pointer many times, as long as subsequent iterations do not force it back.

## 4. Example 1: merging two sorted arrays

Given two non-decreasing arrays \(A\) and \(B\), of lengths \(n\) and \(m\) respectively, we want to build array \(C\) containing all elements of both arrays in non-decreasing order.

~~~python
def tron(A, B):
    i = 0
    j = 0
    C = []

    while i < len(A) and j < len(B):
        if A[i] <= B[j]:
            C.append(A[i])
            i += 1
        else:
            C.append(B[j])
            j += 1

    while i < len(A):
        C.append(A[i])
        i += 1

    while j < len(B):
        C.append(B[j])
        j += 1

    return C
~~~

### 4.1. Counting advances

Pointer \(i\) only increases and does not exceed \(n\), so it increases at most \(n\) times. Pointer \(j\) only increases and does not exceed \(m\), so it increases at most \(m\) times.

Each iteration of the main loop performs exactly one of two actions: incrementing \(i\) or incrementing \(j\). When the main loop stops, at least one array is exhausted. The final two loops simply append the remainder of the non-exhausted array to the result.

The total number of increments of both pointers is:

\[
R_i+R_j\le n+m.
\]

Each element is appended to \(C\) exactly once, so there are exactly \(n+m\) appends. Total time:

\[
T(n,m)=O(n+m).
\]

### 4.2. Why not O(nm)?

No operation ever goes back to compare an element already taken from the front of an array. Each main loop iteration consumes one element from \(A\) or \(B\). Despite having two pointers and a loop, the total number of advances is bounded by the total number of elements.

If \(n=m\), the time is \(O(n)\). If the two lengths are independent, writing \(O(n+m)\) is more accurate.

## 5. Example 2: finding two numbers summing to a target

Given a sorted increasing array \(a\) of \(n\) elements, we need to find two distinct positions \(i,j\) such that:

\[
a[i]+a[j]=x.
\]

Two pointers at the two ends can be used:

~~~python
def tim_cap(a, x):
    trai = 0
    phai = len(a) - 1

    while trai < phai:
        tong = a[trai] + a[phai]
        if tong == x:
            return trai, phai
        if tong < x:
            trai += 1
        else:
            phai -= 1

    return None
~~~

### 5.1. Correctness argument

Because the array is increasing:

- If \(a[trai]+a[phai]<x\), then with the current phai position, any pair using \(a[trai]\) and an element to its right has sum no larger than the sum just checked. Since the current sum is already less than \(x\), position trai can be eliminated.
- If \(a[trai]+a[phai]>x\), then with the current trai position, any pair using \(a[phai]\) and an element to its left has sum at least equal to the sum just checked. Since the current sum is already greater than \(x\), position phai can be eliminated.
- If the sum equals \(x\), we have found a valid pair.

Each step eliminates at least one position without discarding a needed solution. When the two pointers meet, no pair of two distinct positions remains in the interval under consideration.

### 5.2. Counting time

Pointer trai only increases, at most \(n-1\) times. Pointer phai only decreases, at most \(n-1\) times. Each while iteration moves at least one of the two pointers, so the number of iterations does not exceed the total number of moves plus a constant.

Therefore:

\[
T(n)=O(n).
\]

Auxiliary memory is \(O(1)\), excluding the storage for the input array.

The algorithm requires the assumption that the array is already sorted. If the array must be sorted first, total time also includes the sorting cost, typically \(O(n\log n)\).

## 6. Example 3: sliding window on a non-negative sequence

Given an array \(a\) of non-negative numbers and a threshold \(K\ge0\), we want to find the longest contiguous subarray with sum not exceeding \(K\).

~~~python
def doan_dai_nhat(a, K):
    trai = 0
    tong = 0
    tot_nhat = 0

    for phai in range(len(a)):
        tong += a[phai]

        while trai <= phai and tong > K:
            tong -= a[trai]
            trai += 1

        if tong <= K:
            tot_nhat = max(tot_nhat, phai - trai + 1)

    return tot_nhat
~~~

### 6.1. Role of the two window endpoints

Pointer phai moves from left to right across the array. Each element enters the window exactly once.

When the window sum exceeds \(K\), we increment trai to remove elements from the start of the window until the sum does not exceed \(K\), or the window becomes empty.

Because all elements are non-negative, incrementing trai never increases the window sum. Therefore, if a window starting at position trai already has sum greater than \(K\), extending the right endpoint further cannot make the sum smaller. Those left starting positions can be permanently discarded.

### 6.2. Counting total advances

Pointer phai increases exactly \(n\) times through the for loop. Pointer trai starts at 0, only increases, and never exceeds \(n\), so the total number of while body executions does not exceed \(n\).

Hence the total number of window updates is \(O(n)\). Each update and each check has constant cost, so:

\[
T(n)=O(n).
\]

### 6.3. Why is the non-negative condition important?

If the array contains negative numbers, expanding the window to the right can decrease the sum. Then a current window with sum exceeding \(K\) is not guaranteed to make every extended window invalid. Permanently discarding the left endpoint can miss solutions.

The pointers could still move monotonically and time could still be linear, yet algorithm correctness is no longer guaranteed. This is an important distinction: **counting pointer moves proves the time bound; data properties and invariants prove the algorithm returns the right answer**.

## 7. Invariants explain why pointers do not backtrack

An invariant is a statement that must hold at specified points during execution. For two-pointer algorithms, invariants typically describe:

- Data already traversed has been processed.
- Every discarded element cannot form a missing solution.
- The segment between the two pointers contains all uneliminated candidates.
- The sum or counter state matches the exact current window.

For example, in finding a pair summing to \(x\), after each increment of trai or decrement of phai, the skipped positions have been proven unable to participate in a still-feasible solution with the remaining unexamined portion.

In the sliding window with non-negative elements, after the while loop ends, the window is empty or has sum at most \(K\). Because elements are non-negative, every starting position smaller than trai already cannot form a valid longer window with the current right endpoint or any subsequent right endpoints.

The invariant explains why the algorithm is allowed to skip the already traversed portion. Pointer monotonicity explains why the number of moves is bounded.

## 8. Analyzing nested loops by total iteration count

A common pattern is:

~~~python
j = 0
for i in range(n):
    while j < m and dieu_kien(i, j):
        j += 1
~~~

Suppose:

- The outer loop runs \(n\) times.
- j starts at 0.
- j only increases, never decreases or resets.
- j does not exceed \(m\).
- Each check and update has \(O(1)\) cost.

Let \(r_i\) be the number of times the while loop runs on the \(i\)-th outer iteration. Then:

\[
\sum_{i=0}^{n-1}r_i\le m.
\]

In addition, each outer iteration has at most one final failed while check. Therefore the total number of condition evaluations is at most \(m+n\), plus a constant number of initialization operations.

\[
T(n,m)=O(n+m).
\]

This conclusion holds even when one outer iteration increments j many times and several subsequent outer iterations do not increment j at all.

### 8.1. A concrete counting example

Suppose \(n=5\), \(m=7\). The number of advances of j per outer iteration could be:

| Iteration i | Advances of j in iteration | Value of j after iteration |
|---:|---:|---:|
| 0 | 2 | 2 |
| 1 | 0 | 2 |
| 2 | 3 | 5 |
| 3 | 1 | 6 |
| 4 | 1 | 7 |
| **Total** | **7** | |

Outer iterations do not have to contribute equal numbers of advances. Yet the total never exceeds 7 because j only travels from 0 to 7.

## 9. Generalization: each element enters and leaves at most once

The monotonic pointer argument is a special case of counting total events. An object may be processed multiple times in different operations, yet if each object enters and leaves a structure a constant number of times, the total number of operations can be linear.

For instance, in the sliding window algorithm:

- Each element is added to the window once when phai passes it.
- Each element is removed from the window at most once when trai passes it.

Thus the total number of additions and removals is at most \(2n\), not \(n\) full window scans.

This is a form of aggregate analysis: sum the cost of all operations across the entire process and divide or bound by the maximum number of events. Each individual operation does not need to be cheap; what needs proof is that the total number of expensive operations is bounded.

## 10. Example 4: monotonic stack

A monotonic stack maintains elements in increasing or decreasing order. When adding a new element, we may pop multiple elements from the top of the stack until the ordering invariant is restored.

Example: finding the nearest greater element to the right:

~~~python
def lon_hon_gan_nhat_ben_phai(a):
    n = len(a)
    ket_qua = [-1] * n
    ngan_xep = []

    for i in range(n):
        while ngan_xep and a[ngan_xep[-1]] < a[i]:
            j = ngan_xep.pop()
            ket_qua[j] = a[i]
        ngan_xep.append(i)

    return ket_qua
~~~

The stack stores indices that have not yet found a greater element to their right. When the new element \(a[i]\) is greater than the top element, we know \(a[i]\) is the nearest greater element to the right of the index at the top, because every position between that index and \(i\) has already been processed and did not eliminate it earlier.

### 10.1. Counting operations

- Each index is pushed onto the stack exactly once.
- Each index is popped from the stack at most once.
- Each while iteration pops one index.

Hence the total number of pushes is \(n\), total pops do not exceed \(n\), and stack-top checks are also \(O(n)\). Overall time is \(O(n)\), even though a single for iteration can cause many pops.

The stack can hold at most \(n\) indices, so auxiliary memory is \(O(n)\); the result array also needs \(O(n)\) output cells.

This is the same principle of counting total advances: each element experiences only a bounded number of events. There does not need to be a single array pointer; objects pushed into and removed from a structure also have a finite lifecycle.

## 11. Multiple pointers and multiple limits

If an algorithm has \(p\) pointers, and each pointer \(q\) moves only monotonically within a domain of length at most \(n_q\), then the total number of pointer updates is bounded by:

\[
R\le\sum_{q=1}^{p}n_q.
\]

If the number of pointers \(p\) is constant and each domain has length \(O(n)\), total updates are \(O(n)\).

If \(p\) is also an input parameter, keep \(p\) in the expression. For example, if there are \(p\) pointers, each traversing at most \(n\) positions, a simple bound is \(O(pn)\), not automatically \(O(n)\).

If a pointer is reset back to an earlier position at most \(c\) times, each reset can force it to re-traverse at most \(n\) positions. Then total forward and backward moves can be bounded by \(O((c+1)n)\), if each pass is bounded within a domain of length \(n\). If \(c\) is a constant independent of \(n\), this bound remains \(O(n)\); if \(c\) grows with \(n\), keep \(c\) in the expression. If the number of backtracks is unbounded, the simple monotonic argument no longer applies.

## 12. When is the monotonic pointer argument invalid?

Merely seeing an index variable in a while loop is not enough to conclude the total iteration count is linear. One must inspect how it is updated and bounded.

### 12.1. Pointer is reset in the outer loop

~~~python
for i in range(n):
    j = 0
    while j < n:
        xu_ly(i, j)
        j += 1
~~~

Here j is reset to 0 after every outer iteration. Each iteration runs \(n\) times, for a total of \(n^2\). The pointer is monotonic within each individual pass, yet not monotonic across the entire algorithm run.

### 12.2. Pointer backtracks

~~~python
j = n - 1
for i in range(n):
    while j > 0 and dieu_kien(i, j):
        j -= 1
    j = n - 1
~~~

Each outer iteration can decrement j nearly \(n\) times, then reset it to the end. Total decrements can be \(\Theta(n^2)\).

### 12.3. Inner loop does not advance a bounded pointer

~~~python
for i in range(n):
    while dieu_kien(i):
        xu_ly(i)
~~~

If the condition does not change or there is no state guaranteeing termination, the algorithm may loop forever. To use a total-advances argument, one must show which state variable changes, its direction of change, and its bound.

### 12.4. A single step does heavy work

Even if a pointer advances only \(O(n)\) times, if each time it calls an \(O(n)\) procedure, total time can still be \(O(n^2)\). Counting advances only bounds the number of calls; one must multiply by the cost per call if that cost is not \(O(1)\).

### 12.5. Other nested loops exist

One monotonic pointer does not make every other part of the program linear. If on each pointer advance the code scans another array of length \(n\), that cost can still be \(O(n^2)\). Inventory every operation and loop construct separately.

## 13. Time complexity and memory are two separate questions

The monotonic pointer argument primarily proves the number of updates and running time. Memory must be analyzed separately.

Examples:

- Two pointers on a given array typically need only \(O(1)\) auxiliary variables.
- Merging two arrays creates a result array of size \(n+m\), so it needs \(O(n+m)\) output memory.
- A sliding window keeps only two indices and the current sum, so auxiliary memory is \(O(1)\).
- A monotonic stack can hold up to \(n\) indices, so auxiliary memory is \(O(n)\).

An algorithm with \(O(n)\) time does not necessarily have \(O(1)\) memory. Conversely, using little memory does not guarantee linear time.

## 14. How to prove a two-pointer loop is O(n)

When writing a solution or analysis, one can use this template:

**Step 1 — Identify each pointer's domain.** For example \(0\le i\le n\), \(0\le j\le m\).

**Step 2 — State movement directions.** Clearly state which pointer only increases and which only decreases.

**Step 3 — Prove no backtracking.** Check the entire code, including assignments in the outer loop, conditional branches, and helper function calls.

**Step 4 — Count total updates.** If \(i\) increases at most \(n\) times and \(j\) increases at most \(m\) times, total updates are \(O(n+m)\).

**Step 5 — Count condition checks.** Each while loop ends with at most one failed check per entry; combined with updates, the sum usually has the same order.

**Step 6 — Compute cost per operation.** If body operations are \(O(1)\), total time has the order of total updates. If operations have another cost, multiply or add the corresponding cost.

**Step 7 — Analyze memory separately.** Count variables, output regions, auxiliary structures, and stacks.

**Step 8 — Prove correctness separately.** Write an invariant or element-elimination argument explaining why backtracking is unnecessary.

A concise yet complete proof can be written as: "Pointer \(j\) starts at 0, only increases, and does not exceed \(m\), so the entire while loop executes its body at most \(m\) times. The outer loop runs \(n\) times, each iteration having \(O(1)\) extra work and at most one terminating check. Hence total time is \(O(n+m)\)."

## 15. Connection to amortized analysis

The monotonic pointer argument is close to amortized analysis in that both examine the total cost of a sequence of operations rather than looking only at a single operation in isolation.

In amortized analysis, one operation can be expensive, yet expensive operations occur sparsely enough that the average cost across the sequence is bounded. With monotonic pointers, one outer iteration may advance the pointer many times, yet the total number of advances over the entire sequence is bounded by the data length.

For instance, in a monotonic stack, a single element insertion can cause many elements to be popped. Yet each element is popped only once across the entire algorithm. Therefore the total number of pops is \(O(n)\), even though an individual insertion can trigger many operations.

This is a simple aggregate argument: add all actual costs and use how many times each element can participate to bound the sum. No probabilistic averaging is needed; the total bound is proven directly.

## 16. Self-check exercises

### Exercise 1

A for loop runs \(n\) times. Inside it is a while loop advancing pointer j from 0 up to at most m, and j is never reset. Each check and increment has constant cost. What is the time bound?

**Answer:** \(O(n+m)\). The outer loop contributes \(O(n)\); the total number of times j increments across the entire algorithm does not exceed m.

### Exercise 2

Why does code that sets j = 0 at the start of each for iteration not have an \(O(n+m)\) bound by the monotonic pointer argument?

**Answer:** Because the pointer is reset, so it is not monotonic across the entire execution. Each outer iteration can re-scan m positions, giving \(O(nm)\) total.

### Exercise 3

In the algorithm merging two arrays of lengths \(n\) and \(m\), each main loop iteration advances one of the two pointers. What is the maximum total number of increments across both pointers?

**Answer:** At most \(n+m\), because the first pointer traverses at most \(n\) elements and the second traverses at most \(m\) elements.

### Exercise 4

In the sliding window finding a subarray with sum at most \(K\), why is the condition that elements are non-negative important?

**Answer:** Because when expanding the right endpoint, the sum never decreases; when advancing the left endpoint, the sum never increases. Hence discarded left positions cannot become better choices later. With negative numbers, sum monotonicity is lost and the elimination argument no longer holds.

### Exercise 5

An algorithm has a pointer increasing at most \(n\) times, yet each increment calls an \(O(\log n)\) processing function. What is the time bound of that processing part?

**Answer:** \(O(n\log n)\), because there are at most \(n\) calls and each costs \(O(\log n)\).

### Exercise 6

In a monotonic stack, each element is pushed once and popped at most once. Why is the total number of pops \(O(n)\)?

**Answer:** A popped index is no longer in the stack and is never pushed again. There are \(n\) elements, so total pops cannot exceed \(n\).

## 17. Conclusion

When a pointer moves in only one direction and is bounded by data size, the total number of times it advances across the entire algorithm is bounded, even if the advances are distributed unevenly across outer iterations. Thus, a while loop nested inside a for loop can contribute only \(O(n)\) or \(O(n+m)\) instead of \(O(n^2)\) or \(O(nm)\).

To apply this argument correctly, verify that the pointer truly is never reset or moved backward, count condition checks as well, and account for the cost of inner operations. At the same time, prove invariants and data conditions to explain why skipping already traversed parts still preserves correctness. Counting total advances is a time-analysis tool; it works alongside correctness proofs and memory analysis to yield a complete evaluation of an algorithm.
