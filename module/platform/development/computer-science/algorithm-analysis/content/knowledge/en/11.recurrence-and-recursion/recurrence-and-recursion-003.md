# Base cases and their impact on recurrence solutions

A recursive algorithm solves a large problem by calling itself on smaller problems. For that process to stop, there must be a case where the algorithm returns an answer directly instead of continuing to recurse. This case is called the **base case**. In time analysis, the base case provides initial values for the recurrence relation; in correctness proofs, it is the starting point of induction; in memory analysis, it determines when the call stack stops growing.

A recurrence relation is not merely a formula describing the cost of the recursive step. It requires a domain of applicability, base conditions, and a cost model for each step. Without base cases, a unique solution is often undetermined; choosing the wrong condition can cause the algorithm not to terminate or to return an incorrect result. This lesson presents how to design base cases, how they enter recurrence solutions, and how to evaluate their impact on running time, memory, and correctness of an algorithm.

In the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, recurrence relations are used alongside loop analysis, asymptotic notation, amortized analysis, and probability to evaluate algorithms by input scale. Therefore, we will distinguish base values from base costs, examine the number of base calls in a recursion tree, handle stopping thresholds and sizes that are not powers of two, and connect the results to stack depth and experiments.

## 1. Base cases in recursive algorithms

A base case is the smallest case that an algorithm can solve directly. For example, with factorial:

~~~text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

The base case is \(n=0\), with result \(0!=1\). Every other call transitions the problem from \(n\) to \(n-1\). When \(n\) is a non-negative integer, after exactly \(n\) decrements, the algorithm reaches the base case.

A base case must satisfy three requirements:

1. **Cover the smallest valid input domain.** The algorithm must have an answer for every small case allowed.
2. **Guarantee progress toward the stopping point.** Every recursive call must decrease an appropriate measure or move closer to a base case.
3. **Return the correct result for the base case.** This is the starting point for proving that larger calls are also correct.

The base case is not a minor detail just to avoid stack overflow errors. It is part of the algorithm's definition and of the mathematical problem described by the recurrence relation.

## 2. Recurrence relations require base cases

A recurrence relation expresses a function's value in terms of its values at smaller arguments. For example:

\[
T(n)=T(n-1)+c,\qquad n>0.
\]

This formula alone does not determine a unique function \(T\). We also need an initial value, such as:

\[
T(0)=d.
\]

Then:

\[
\begin{aligned}
T(1)&=d+c,\\
T(2)&=d+2c,\\
T(3)&=d+3c.
\end{aligned}
\]

It follows that:

\[
T(n)=d+cn.
\]

If \(c>0\) and \(d\) is constant, then \(T(n)=\Theta(n)\). Changing the base value \(d\) changes the constant term of the solution, without changing the order of growth in this example.

### 2.1. Why can a recurrence have multiple solutions?

If we only know:

\[
T(n)=T(n-1)+1,
\]

then the functions \(T(n)=n\), \(T(n)=n+5\), and \(T(n)=n-20\) all satisfy the formula above on the appropriate domain. The base value distinguishes these solutions.

In general, to determine a solution, we need:

- The index domain \(n\) and valid input values.
- The threshold from which the recurrence formula applies.
- One or more corresponding base values.
- Rounding conventions if problem size is divided into non-integer parts.

For a recurrence of order \(k\), \(k\) independent initial conditions are usually needed to determine the solution, depending on the recurrence form and the domain considered.

## 3. Distinguishing base values from base costs

When analyzing algorithms, the notation \(T(n)\) usually stands for running time. If the algorithm handles the base case directly, the time of that case must also be described.

We can write a piecewise recurrence:

\[
T(n)=
\begin{cases}
g(n),&0\le n\le n_0,\\
F(T(n_1),\ldots,T(n_k))+h(n),&n>n_0.
\end{cases}
\]

Where:

- \(n_0\) is the stopping threshold.
- \(g(n)\) is the cost of direct handling in the base case.
- \(n_1,\ldots,n_k\) are the sizes of the subproblems.
- \(F\) describes how the recursive costs are combined.
- \(h(n)\) is the cost outside the recursive calls, such as splitting data or combining results.

A **base value** is the initial data needed to determine the solution, e.g. \(T(1)=3\). A **base cost** is the amount of work actually performed when the algorithm hits the stopping case, e.g. a comparison or directly processing at most \(n_0\) elements.

In some problems, both values are constants. Yet they should not be conflated: a base case may process a small array using a quadratic algorithm; if the threshold \(n_0\) is fixed, that cost remains constant with respect to \(n\), whereas if the threshold varies with \(n\), it can affect the asymptotic order.

## 4. Example 1: Recursion decreasing by one unit

Consider a function counting the number of calls:

~~~text
countDown(n):
    if n <= 0:
        return
    countDown(n - 1)
~~~

Suppose each call has constant cost \(c\), including the base call. We have:

\[
T(n)=
\begin{cases}
d,&n\le0,\\
T(n-1)+c,&n>0.
\end{cases}
\]

Unrolling:

\[
\begin{aligned}
T(n)
&=T(n-1)+c\\
&=T(n-2)+2c\\
&=\cdots\\
&=T(0)+nc\\
&=d+nc.
\end{aligned}
\]

Therefore:

\[
T(n)=\Theta(n).
\]

Recursion depth is also \(\Theta(n)\), because there is a chain of about \(n+1\) calls waiting on one another. If each stack frame uses \(O(1)\) memory, stack memory is \(\Theta(n)\).

The value \(d\) affects the fixed time at the stopping point. For \(c>0\), changing \(d\) does not alter the order \(\Theta(n)\).

## 5. Example 2: Halving recursion

Consider a function that reduces problem size by half:

~~~text
halve(n):
    if n <= 1:
        return
    halve(floor(n / 2))
~~~

If each call has constant cost:

\[
T(n)=
\begin{cases}
d,&n\le1,\\
T(\lfloor n/2\rfloor)+c,&n>1.
\end{cases}
\]

After \(k\) halvings, the size is at most \(n/2^k\). To reach a size no greater than 1, we need:

\[
\frac{n}{2^k}\le1
\quad\Longleftrightarrow\quad
k\ge\log_2 n.
\]

The number of recursion levels is \(\Theta(\log n)\), so:

\[
T(n)=\Theta(\log n).
\]

Stack depth is also \(\Theta(\log n)\). If each frame uses constant memory, stack memory is \(\Theta(\log n)\).

The base condition \(n\le1\) guarantees termination for both \(n=0\) and \(n=1\). If it only checked \(n=1\), input \(n=0\) might continue making calls with a value that never reaches 1; thus the input domain and stopping condition must match.

## 6. Base cases can change constants or asymptotic order

In many recurrences, changing a finite base value changes only a constant in the solution. However, the cost of base cases is repeated across many leaves of the recursion tree. Total cost at the leaf level can depend on the number of subproblems, and therefore can have a significant order of growth.

### 6.1. One recursive branch, leaf count equal to one

With:

\[
T(n)=T(n/2)+1,\qquad T(1)=d,
\]

there is only one subproblem per level. There are \(\Theta(\log n)\) levels and one leaf:

\[
T(n)=d+\Theta(\log n)=\Theta(\log n).
\]

The base cost \(d\) is paid only once.

### 6.2. Two recursive branches, leaf count growing as \(n\)

Consider:

\[
T(n)=2T(n/2),\qquad T(1)=d,
\]

where \(n\) is a power of 2. At each level, the number of subproblems doubles. The tree has \(n\) leaves, each costing \(d\), so:

\[
T(n)=dn=\Theta(n)
\]

if \(d>0\). Here there is no combining cost at internal nodes, so all work comes from handling the base cases. Although the base value is constant per leaf, there are \(\Theta(n)\) leaves.

This shows that the statement “base cost is constant so it does not affect complexity” is false if the number of times the base case is hit grows with \(n\). One must multiply the cost per leaf by the number of leaves, or sum at the leaf level of the recursion tree.

### 6.3. With combining cost at each level

Consider:

\[
T(n)=2T(n/2)+n,\qquad T(1)=d.
\]

For \(n=2^k\), at depth \(i\):

- There are \(2^i\) subproblems.
- Each subproblem has size \(n/2^i\).
- Non-recursive cost at each node is proportional to the subproblem size.

Total cost of a level is:

\[
2^i\cdot\frac{n}{2^i}=n.
\]

There are \(\log_2 n\) internal levels, so the combining cost is \(\Theta(n\log n)\). The leaf level has \(n\) base cases, with total leaf cost \(\Theta(n)\). Thus:

\[
T(n)=\Theta(n\log n)+\Theta(n)=\Theta(n\log n).
\]

In this example, base cost still contributes linearly, but the combining cost across levels is larger and dominates the sum.

## 7. Stopping thresholds greater than one

An algorithm does not have to recurse all the way down to size 1. It can switch to direct handling when \(n\le n_0\), where \(n_0\) is a fixed threshold.

For example, a divide-and-conquer algorithm can use insertion sort for small arrays:

~~~text
hybridSort(A):
    n = length(A)
    if n <= threshold:
        insertionSort(A)
        return
    split A into two parts
    hybridSort(left)
    hybridSort(right)
    merge(left, right)
~~~

With a fixed threshold \(n_0\), the cost of insertion sort at each leaf is bounded by a constant with respect to \(n\), specifically at most proportional to \(n_0^2\). Because \(n_0\) does not grow with the input, the cost at each leaf is \(O(1)\) in asymptotic analysis with respect to \(n\).

However, the number of leaves can grow with \(n\). If the tree halves until segments have size approximately \(n_0\), the number of leaves is \(\Theta(n/n_0)=\Theta(n)\) when \(n_0\) is fixed. Total base cost can then be \(\Theta(n)\), even though each leaf processes only a small segment.

If the threshold is chosen as a function \(n_0(n)\) that grows with input size, direct handling cost at the leaves is no longer constant. Then the threshold and leaf processing cost must be included in the recurrence.

## 8. Base threshold and number of recursion levels

For a dividing recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

suppose recursion stops when the size does not exceed a fixed threshold \(n_0\). Depth \(L\) is approximately the solution to:

\[
\frac{n}{b^L}\le n_0.
\]

It follows that:

\[
L\ge\log_b\left(\frac{n}{n_0}\right).
\]

With \(b>1\) and fixed \(n_0\):

\[
L=\Theta(\log n).
\]

Changing the threshold from 1 to 16 or 32 reduces a few levels of recursion and changes constants, but does not change the order \(\Theta(\log n)\). In practical implementations, the threshold can significantly affect running time due to function call overhead, cache behavior, and the efficiency of the small-segment algorithm.

If \(n_0\) grows with \(n\), the conclusion can differ. For instance, \(n_0=n/2\) makes the number of levels constant; however, then each base case processes a problem whose size grows with \(n\), so the base cost cannot be treated as constant.

## 9. Base cases and correctness proofs by induction

Recursion is commonly proved correct by induction on input size or a decreasing measure.

A proof has two parts:

1. **Base case of induction:** the algorithm returns the correct result for all inputs in the base case.
2. **Inductive step:** assume calls on smaller problems return the correct results; prove that combining those results produces the correct answer for the current problem.

Example with factorial:

\[
0!=1,\qquad n!=n\cdot(n-1)!\quad(n>0).
\]

At base \(n=0\), the function returns 1, which is correct by definition. Assume the function returns \((n-1)!\) correctly for input \(n-1\). Then the function returns:

\[
n\cdot(n-1)!=n!,
\]

correct by the definition of factorial.

If the base case returns an incorrect value, even a valid inductive step only proves that the algorithm propagates an incorrect result. Therefore, the base case is the foundation of the correctness proof, not merely a termination mechanism.

## 10. Base cases and termination

To prove that a recursive algorithm stops, we usually construct a measuring function (variant) taking values in a well-ordered set, such as non-negative integers. Each call must decrease the measured value and eventually reach the base domain.

Example:

~~~text
gcd(a, b):
    if b == 0:
        return a
    return gcd(b, a mod b)
~~~

With \(a,b\) being non-negative integers and \(b>0\), the next call has second argument \(a\bmod b\), satisfying:

\[
0\le a\bmod b<b.
\]

Thus the second argument decreases strictly. When it equals 0, the algorithm reaches the base case and stops.

If the base condition were only \(b=1\), input \((a,0)\) would not be handled directly. The call might fail to progress as intended or return an incorrect result. Choose the input domain and base condition to be compatible with the state transition.

## 11. Multiple base cases

An algorithm may need multiple base cases. For example, Fibonacci recursion:

~~~text
fib(n):
    if n == 0:
        return 0
    if n == 1:
        return 1
    return fib(n - 1) + fib(n - 2)
~~~

The two initial values:

\[
F(0)=0,\qquad F(1)=1
\]

are used to define the Fibonacci sequence:

\[
F(n)=F(n-1)+F(n-2),\qquad n\ge2.
\]

For analyzing the call count of the direct recursive implementation, we have:

\[
C(n)=
\begin{cases}
1,&n\le1,\\
C(n-1)+C(n-2)+1,&n\ge2.
\end{cases}
\]

The number of calls grows exponentially, of order \(\Theta(\varphi^n)\), with \(\varphi=(1+\sqrt5)/2\). Base cases make the recursion tree terminate, but do not automatically make the algorithm efficient. Implementations using memoization or iteration can reduce time to \(\Theta(n)\).

This example shows we must distinguish:

- The recurrence defining the **result value** \(F(n)\).
- The recurrence defining the **execution cost** \(C(n)\).

The two recurrences are related but not identical. Fibonacci values grow exponentially with \(n\), whereas an algorithm computing them via dynamic programming can run in linear time.

## 12. Base cases with non-constant cost

Not every algorithm solves its base case with a few operations. If for \(n\le n_0\) the algorithm directly sorts a segment, solves a small system, or scans all remaining data, the base cost is \(g(n)\).

For a fixed threshold \(n_0\), \(g(n)\) is evaluated only on the finite domain \(0\le n\le n_0\). If the cost is finite on this domain, it can be bounded by a constant with respect to \(n\). However, total base cost still must be multiplied by the number of leaves.

If the threshold changes with problem size, such as:

\[
n_0(n)=\sqrt n,
\]

then directly handling a base problem can take \(\Theta(n)\) if the base algorithm is quadratic on \(\sqrt n\) elements. In that case, base cost cannot be replaced with \(O(1)\).

Write the full recurrence:

\[
T(n)=
\begin{cases}
\Theta(g(n)),&n\le n_0(n),\\
\text{recursive and combining cost},&n>n_0(n).
\end{cases}
\]

Then compute the number of problems reaching the threshold and the total cost at the base level.

## 13. Sizes that are not powers of the division base

Many recurrence-solving formulas are first presented with \(n\) as a power of 2. Real programs can receive any positive integer size. Base cases must handle odd sizes and divisions with rounding.

Example:

\[
T(n)=T(\lfloor n/2\rfloor)+c,\qquad T(n)=d\text{ when }n\le1.
\]

After \(k\) integer halvings, size drops to 0 or 1. The number of divisions is still \(\Theta(\log n)\), so:

\[
T(n)=\Theta(\log n).
\]

For a recurrence splitting into two parts:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+n,
\]

the base condition \(T(n)=\Theta(1)\) for \(n\le1\) ensures both child sizes are strictly smaller than \(n\) whenever \(n>1\). Using floor and ceiling makes the two parts cover all \(n\) elements:

\[
\lfloor n/2\rfloor+\lceil n/2\rceil=n.
\]

If rounding is omitted without stating the assumption that \(n\) is a power of 2, the solution can be inaccurate at odd sizes. Often we can prove asymptotic bounds by comparing with the nearest power-of-two sizes, yet the base condition must still hold for all valid sizes.

## 14. Base cases and stack memory

Each active recursive call may require a stack frame holding parameters, local variables, return address, and bookkeeping info. If each frame uses \(O(1)\) memory, stack memory is proportional to maximum recursion depth.

- Recursion \(T(n)=T(n-1)+O(1)\) usually has depth \(\Theta(n)\), so the stack needs \(\Theta(n)\) memory.
- Recursion \(T(n)=T(n/2)+O(1)\) has depth \(\Theta(\log n)\), so the stack needs \(\Theta(\log n)\) memory.
- Recursion branching into two halves can have a large total call count yet depth only \(\Theta(\log n)\), if size halves at each level. Call count and stack depth are two different quantities.

A larger base threshold can reduce depth by a constant amount if the threshold is fixed. If each call also holds a size-dependent array or buffer, stack memory is no longer simply depth times a constant; one must sum the live memory regions along the recursion path.

## 15. Base cases in the recursion tree

For divide-and-conquer algorithms, calls can be represented as a tree:

- An internal node is a call that continues dividing the problem.
- A leaf node is a call reaching the base case.
- Node cost includes checking, splitting the problem, and combining results.

Total time is the sum of costs of all nodes:

\[
T(n)=\sum_{\text{node }v}c(v).
\]

If each leaf has cost \(d\), and the tree has \(L(n)\) leaves, total base cost is:

\[
T_{\mathrm{base}}(n)=d\,L(n).
\]

If each leaf's cost varies with remaining size, use:

\[
T_{\mathrm{base}}(n)=\sum_{\text{leaf }v}g(n_v).
\]

This is the clearest way to see how base cases affect the solution: the cost at each leaf may be small, yet the number of leaves can be large.

## 16. Comparing several recurrence forms

| Recurrence and base condition | Interpretation | Asymptotic solution |
|---|---|---|
| \(T(n)=T(n-1)+c,\ T(0)=d\) | One branch decreasing by one | \(\Theta(n)\) |
| \(T(n)=T(n/2)+c,\ T(1)=d\) | One halving branch | \(\Theta(\log n)\) |
| \(T(n)=2T(n/2),\ T(1)=d>0\) | Two branches, no combining cost | \(\Theta(n)\) |
| \(T(n)=2T(n/2)+n,\ T(1)=d\) | Two branches and linear cost per level | \(\Theta(n\log n)\) |
| \(T(n)=2T(n/2)+1,\ T(1)=d\) | Two branches and constant cost per node | \(\Theta(n)\) |

The table assumes convenient halving sizes, positive cost constants, and constant base cost per leaf. For general sizes, use floor/ceiling and prove the corresponding bounds.

## 17. How to solve a recurrence problem with base cases

A practical procedure:

1. **Define the function to analyze.** Distinguish the result-value function from the time or memory function.
2. **Determine the input domain.** For example \(n\in\mathbb N\), \(n\ge0\), or the size of a data structure.
3. **Write complete base conditions.** State every value or threshold that the algorithm handles directly.
4. **Write the recursive formula.** Identify the size of each subproblem and the cost outside calls.
5. **Check progress.** Prove that size or the measure decreases and eventually reaches the base domain.
6. **Unroll or build the recursion tree.** Count levels, nodes, and leaves.
7. **Compute base cost.** Multiply cost per leaf by leaf count, or sum by each leaf's size.
8. **Sum level costs.** Identify which levels dominate the sum.
9. **Analyze memory separately.** Compute stack depth and concurrently live memory regions.
10. **Check odd sizes and stopping thresholds.** Ensure the recurrence applies to every valid input.

## 18. Common mistakes

- **Writing a recurrence without base cases.** The recursive formula may have multiple solutions and leaves the concrete cost undetermined.
- **Confusing base value with base cost.** An initial value is used to solve the equation; base cost is the work executed at the stopping point.
- **Assuming constant base cost is always negligible.** Leaf count can grow with \(n\), making total base cost linear or larger.
- **Setting base conditions that fail to cover the input domain.** Values like 0, 1, or odd sizes may go unhandled.
- **Failing to prove calls approach the stopping point.** Recursion may not terminate if size does not decrease.
- **Ignoring direct handling cost at a threshold.** A hybrid algorithm may run a different algorithm on small problems.
- **Treating call count as stack depth.** A tree with multiple branches can have very many nodes yet small depth.
- **Solving only the time recurrence while forgetting memory.** Recursion depth and data retained per frame can create significant memory costs.
- **Assuming \(n\) is always divisible by the base.** Handle floor, ceiling, or compare against the nearest power-of-base sizes.
- **Using the solution of a value recurrence for a cost recurrence.** Set up the right function to analyze before solving.

## 19. Self-check

**Question 1.** Why does the relation \(T(n)=T(n-1)+c\) not uniquely determine a function?

**Answer:** Because at least one initial value, such as \(T(0)=d\), is needed to select a specific solution among the many functions satisfying the recurrence formula.

**Question 2.** For \(T(n)=T(n-1)+c\), \(T(0)=d\), what is the solution?

**Answer:** \(T(n)=d+cn\). If \(c>0\) and \(d\) is constant then \(T(n)=\Theta(n)\).

**Question 3.** Why does \(T(n)=2T(n/2)\), \(T(1)=d>0\), have solution \(\Theta(n)\)?

**Answer:** The tree has \(n\) leaves when \(n\) is a power of 2. Each leaf costs \(d\), so total leaf cost is \(dn=\Theta(n)\).

**Question 4.** What role does the base condition \(n\le1\) play in a halving recurrence?

**Answer:** It covers the smallest valid sizes and ensures the halving process eventually stops, even for sizes that are not powers of 2.

**Question 5.** A recursion tree has \(n\) leaves, each costing \(O(1)\). What can the total cost at the leaves be?

**Answer:** It can be \(O(n)\); if each leaf's cost is lower-bounded by a positive constant, it is \(\Theta(n)\).

**Question 6.** Recursion has \(2^h\) calls at the last level but depth only \(h\). Must stack memory necessarily be \(O(2^h)\)?

**Answer:** No. Under normal sequential recursive execution, the number of concurrent frames is usually proportional to depth \(h\), even though total calls across the whole tree are \(2^h\).

---

Base cases determine where recursion stops, provide initial data for recurrence solutions, and form the foundation for correctness proofs. When solving a recurrence, do not look only at the cost of a single base handling: count the leaves and total cost at the leaf level. Also check the input domain, progress toward the stopping point, stack depth, and direct handling cost at thresholds. That way, the recurrence solution will fully reflect both the time and memory of the algorithm.
