# Recurrences reducing by a constant versus by a factor

*Chapter: Recursion and Recurrences*

When an algorithm calls itself on a smaller input, running time is often described by a recurrence relation. Two very common size-reduction patterns are:

- **Reduction by one unit:** a problem of size \(n\) calls a problem of size \(n-1\).
- **Reduction by a factor:** a problem of size \(n\) calls a problem of size approximately \(n/b\), with constant \(b>1\).

Both patterns create only one subproblem at each recursion level. However, recursion depth and the way costs add across levels differ markedly. Reducing by one unit usually creates around \(n\) levels; reducing by a factor usually creates only around \(\log_b n\) levels.

This lesson belongs to the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies correctness, time, and memory of algorithms via asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while combining lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale. Analyzing these two recurrence types helps turn recursive call structures into verifiable time and memory bounds.

## 1. What does a recurrence relation describe?

A recurrence relation expresses a quantity in terms of itself at smaller sizes. In algorithm analysis, the quantity is usually running time \(T(n)\), though it can also be operation count, recursive node count, or memory.

A time recurrence typically has two components:

1. Cost executed at the current call, excluding the recursive call.
2. Cost of the subproblem being called.

If each call creates only one subproblem, the two basic forms are:

\[
T(n)=T(n-1)+f(n)
\]

and:

\[
T(n)=T(\lceil n/b\rceil)+f(n),\qquad b>1.
\]

Here \(f(n)\) is the cost at the current call. It can be constant, linear, logarithmic, or another function depending on operations before and after the recursive call.

A recurrence must be accompanied by base conditions. Example:

\[
T(n)=
\begin{cases}
c_0,&n\le1,\\
T(n-1)+f(n),&n>1.
\end{cases}
\]

Without a base condition or a proof that size decreases to that condition, we have not proved that the algorithm terminates.

## 2. Identifying problem size before setting up a recurrence

Parameter \(n\) must measure a quantity that decreases across calls. Depending on the problem, it can be:

- Number of elements left to process.
- Length of the search segment.
- Number of remaining digits or bits.
- Number of vertices or edges in a substructure.
- Integer value of a parameter, if the algorithm directly reduces that value.

The numerical value of an input is not always the appropriate measure. For instance, an integer \(N\) encoded in binary requires \(\Theta(\log N)\) bits. An algorithm reducing value \(N\) by 1 may have \(N\) recursion levels, whereas an algorithm halving value \(N\) has around \(\log N\) levels. When measured by representation length \(L=\Theta(\log N)\), both conclusions must be restated in terms of \(L\).

When analyzing, clearly state whether \(n\) is the number of elements, numeric value, or encoding length. This avoids confusing polynomial time in the value with polynomial time in the actual input size.

## 3. Recurrence reducing by one unit

Consider:

\[
T(n)=T(n-1)+f(n),\qquad n>1,
\]

with \(T(1)=\Theta(1)\).

Unrolling a few steps:

\[
\begin{aligned}
T(n)&=T(n-1)+f(n)\\
&=T(n-2)+f(n-1)+f(n)\\
&=T(n-3)+f(n-2)+f(n-1)+f(n)\\
&\ \ \vdots\\
&=T(1)+\sum_{i=2}^{n}f(i).
\end{aligned}
\]

Thus, solving a recurrence that reduces by one unit is equivalent to summing the cost across all sizes from 2 to \(n\):

\[
\boxed{T(n)=\Theta(1)+\sum_{i=2}^{n}f(i).}
\]

If \(f(i)\) is non-negative and the sum's bounds are determined, we can use familiar summation formulas to deduce the growth rate.

### 3.1. Constant cost per level

If:

\[
T(n)=T(n-1)+\Theta(1),
\]

then there are \(n-1\) non-base recursion levels, each taking constant cost:

\[
T(n)=\Theta(1)+\sum_{i=2}^{n}\Theta(1)
=\Theta(n).
\]

For example, summing elements recursively:

~~~python
def tong(a, n):
    if n == 0:
        return 0
    return tong(a, n - 1) + a[n - 1]
~~~

Each call processes one element and calls the problem of size smaller by 1. If array access and addition take constant cost, running time is \(\Theta(n)\).

### 3.2. Linear cost per level in size

If:

\[
T(n)=T(n-1)+\Theta(n),
\]

then:

\[
T(n)=\Theta(1)+\sum_{i=2}^{n}\Theta(i)
=\Theta\left(\frac{n(n+1)}2\right)
=\Theta(n^2).
\]

This is the recurrence form of insertion sort in the worst case: when inserting a new element, the algorithm may have to shift a number of elements proportional to the size of the sorted part.

~~~python
def insertion_sort(a):
    for i in range(1, len(a)):
        x = a[i]
        j = i - 1
        while j >= 0 and a[j] > x:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = x
~~~

In the pass processing the \(i\)-th element, the number of comparisons and shifts in the worst case is \(O(i)\). Summing over the passes gives:

\[
\sum_{i=1}^{n-1}O(i)=O(n^2).
\]

For a reversed input, the number of shifts has a lower bound of the same order, so worst-case time is \(\Theta(n^2)\).

### 3.3. Logarithmic cost per level

If:

\[
T(n)=T(n-1)+\Theta(\log n),
\]

then:

\[
T(n)=\Theta\left(\sum_{i=2}^{n}\log i\right)
=\Theta(n\log n).
\]

Because each term does not exceed \(\log n\), the sum has upper bound \(O(n\log n)\). Since at least half of the indices \(i\) lie in the interval from \(n/2\) to \(n\), each having value \(\Omega(\log n)\), the sum also has lower bound \(\Omega(n\log n)\).

### 3.4. Power-law cost per level

For a constant \(k\ge0\):

\[
T(n)=T(n-1)+\Theta(n^k)
\]

yields:

\[
T(n)=\Theta\left(\sum_{i=1}^{n}i^k\right)
=\Theta(n^{k+1}).
\]

Examples:

| Cost per level \(f(n)\) | Sum over \(n\) levels | Running time |
|---|---|---|
| \(\Theta(1)\) | \(\sum 1\) | \(\Theta(n)\) |
| \(\Theta(n)\) | \(\sum i\) | \(\Theta(n^2)\) |
| \(\Theta(n^2)\) | \(\sum i^2\) | \(\Theta(n^3)\) |
| \(\Theta(n^k)\), \(k\ge0\) | \(\sum i^k\) | \(\Theta(n^{k+1})\) |

### 3.5. Reciprocal cost per level

If:

\[
T(n)=T(n-1)+\Theta(1/n),
\]

then:

\[
T(n)=\Theta\left(\sum_{i=1}^{n}\frac1i\right)
=\Theta(\log n).
\]

The sum \(\sum_{i=1}^{n}1/i\) is the harmonic number. This example shows that reducing by one unit does not necessarily lead to linear time; the result depends on the sum of costs across levels.

## 4. Recurrence reducing by a factor

Consider:

\[
T(n)=T(\lceil n/b\rceil)+f(n),\qquad b>1,
\]

with constant \(b\) and a base condition when \(n\) is sufficiently small.

The base threshold must be chosen so that every size larger than the threshold strictly decreases after one call. For instance, with ceiling rounding, when \(n\) is small \(\lceil n/b\rceil\) could equal \(n\) if \(b\) is close to 1. Choose a constant threshold large enough to ensure \(\lceil n/b\rceil<n\) at every non-base step.

After one call, size decreases to approximately \(n/b\). After two calls, around \(n/b^2\) remains. After \(j\) calls:

\[
n_j\approx\frac{n}{b^j}.
\]

The process stops when:

\[
\frac{n}{b^j}\le1.
\]

Hence:

\[
j\ge\log_b n.
\]

Therefore recursion depth is \(\Theta(\log_b n)=\Theta(\log n)\), when \(b>1\) is fixed.

Unrolling the recurrence gives:

\[
T(n)=f(n)+f(n/b)+f(n/b^2)+\cdots+\Theta(1),
\]

written ignoring rounding to make the trend clear. Exact bounds use \(\lceil n/b\rceil\) or \(\lfloor n/b\rfloor\), yet the number of levels remains logarithmic.

Key point to remember: there is only **one** subproblem at each level, so we sum level costs. Do not multiply each level's cost by a branching factor as in multi-branch divide-and-conquer recurrences.

## 5. Constant cost per level: logarithmic

If:

\[
T(n)=T(\lceil n/b\rceil)+\Theta(1),
\]

then there are \(\Theta(\log_b n)\) levels, each costing a constant:

\[
T(n)=\Theta(\log_b n)=\Theta(\log n).
\]

A classic example is binary search. Each step compares the middle element and eliminates half of the search range:

~~~python
def binary_search(a, x):
    left = 0
    right = len(a) - 1
    while left <= right:
        mid = (left + right) // 2
        if a[mid] == x:
            return mid
        if a[mid] < x:
            left = mid + 1
        else:
            right = mid - 1
    return -1
~~~

Each step retains at most half of the candidate elements. If \(n\) is the initial number of elements, the worst-case number of steps is \(O(\log_2 n)\). A lower bound of the same order is achieved when the algorithm keeps halving until the range is empty or down to one element, so worst-case time is \(\Theta(\log n)\).

## 6. Linear cost per level: geometric sum

An important recurrence is:

\[
T(n)=T(n/b)+\Theta(n).
\]

Unrolling:

\[
T(n)=\Theta(n)+\Theta(n/b)+\Theta(n/b^2)+\cdots+\Theta(1).
\]

The costs form a geometric progression with common ratio \(1/b<1\). Sum:

\[
n+\frac nb+\frac n{b^2}+\cdots
\le n\left(1+\frac1b+\frac1{b^2}+\cdots\right).
\]

For \(b>1\):

\[
1+\frac1b+\frac1{b^2}+\cdots
=\frac{1}{1-1/b}
=\frac b{b-1}.
\]

Therefore the sum does not exceed a constant times \(n\). Since the first level already costs \(\Theta(n)\), we have:

\[
\boxed{T(n)=\Theta(n).}
\]

This is an important example: despite having \(\Theta(\log n)\) levels of recursion, the total cost is not \(n\log n\), because the cost per level decreases geometrically.

## 7. Other cost forms in factor-reducing recurrences

For:

\[
T(n)=T(n/b)+f(n),
\]

sum \(f\) over the sizes \(n,n/b,n/b^2,\ldots\).

### 7.1. \(f(n)=\Theta(1)\)

\[
T(n)=\Theta(1)+\Theta(1)+\cdots
\]

There are \(\Theta(\log n)\) levels, so:

\[
T(n)=\Theta(\log n).
\]

### 7.2. \(f(n)=\Theta(n^k)\), with \(k>0\)

\[
T(n)=\Theta(n^k)+\Theta((n/b)^k)+\cdots.
\]

The sum is a geometric series with common ratio \(1/b^k<1\), so the first level dominates:

\[
T(n)=\Theta(n^k).
\]

### 7.3. \(f(n)=\Theta(\log n)\)

At level \(j\), the size is approximately \(n/b^j\), so the cost is:

\[
\log(n/b^j)=\log n-j\log b.
\]

The costs decrease roughly as:

\[
\log n,\ \log n-\log b,\ \log n-2\log b,\ldots, O(1).
\]

There are \(\Theta(\log n)\) levels and the average value of the terms has order \(\Theta(\log n)\). Thus:

\[
T(n)=\Theta((\log n)^2).
\]

### 7.4. Summary table

| Recurrence | Summation behavior | Result |
|---|---|---|
| \(T(n)=T(n/b)+\Theta(1)\) | Constant across \(\log n\) levels | \(\Theta(\log n)\) |
| \(T(n)=T(n/b)+\Theta(\log n)\) | Sum decreasing linearly with level count | \(\Theta((\log n)^2)\) |
| \(T(n)=T(n/b)+\Theta(n)\) | Geometric sum \(n+n/b+\cdots\) | \(\Theta(n)\) |
| \(T(n)=T(n/b)+\Theta(n^k)\), \(k>0\) | Geometric sum dominated by first level | \(\Theta(n^k)\) |

These results assume fixed \(b>1\), only one recursive call per level, and constant base-case cost.

## 8. Example: fast exponentiation

Suppose \(n\) is a non-negative integer. To compute \(a^n\), simple repeated multiplication requires up to \(n-1\) multiplications. The exponent can be reduced by a factor using repeated squaring:

\[
a^n=
\begin{cases}
(a^{n/2})^2,&n\text{ is even},\\
a(a^{(n-1)/2})^2,&n\text{ is odd}.
\end{cases}
\]

Pseudocode:

~~~python
def power(a, n):
    if n == 0:
        return 1
    half = power(a, n // 2)
    if n % 2 == 0:
        return half * half
    return a * half * half
~~~

Each call creates exactly one recursive call with exponent reduced to \(\lfloor n/2\rfloor\), then performs a constant number of multiplications. Therefore:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1)
=\Theta(\log n)
\]

in number of multiplications under a constant-cost arithmetic model.

If \(n\) is a large exponent value, depth is \(O(\log n)\). If the input represents \(n\) in binary with \(L=\Theta(\log n)\) bits, the number of multiplications is \(O(L)\).

Note: when \(a\) is a large integer or exact fraction, intermediate numbers can grow in size. Then multiplication no longer has constant cost; one must combine the number of multiplications with the cost of multiplying \(B\)-bit numbers.

## 9. Example: recursive binary search

The recursive version of binary search can be written as:

~~~python
def binary_search_recursive(a, x, left, right):
    if left > right:
        return -1

    mid = (left + right) // 2
    if a[mid] == x:
        return mid
    if a[mid] < x:
        return binary_search_recursive(a, x, mid + 1, right)
    return binary_search_recursive(a, x, left, mid - 1)
~~~

At each call, the algorithm continues on only half of the segment. In the worst case:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1).
\]

It follows that \(T(n)=\Theta(\log n)\). Recursion stack depth is also \(O(\log n)\), since each call has only one child call and the call chain length equals the number of halvings.

If an iterative version is used, time remains \(O(\log n)\) while auxiliary space can be \(O(1)\), requiring no recursion stack.

## 10. Comparing reduction by one unit versus reduction by a factor

Two recurrences have the same constant cost per call:

\[
T_1(n)=T_1(n-1)+\Theta(1)
\]

and:

\[
T_2(n)=T_2(n/2)+\Theta(1).
\]

Yet the number of levels differs:

- \(T_1\) has \(\Theta(n)\) levels, so \(T_1(n)=\Theta(n)\).
- \(T_2\) has \(\Theta(\log n)\) levels, so \(T_2(n)=\Theta(\log n)\).

| Characteristic | Reduction by one unit | Reduction by a factor |
|---|---|---|
| Subproblem size | \(n-1\) | \(n/b\) or \(\lceil n/b\rceil\) |
| Number of levels | \(\Theta(n)\) | \(\Theta(\log n)\) |
| Total cost if each level is \(O(1)\) | \(\Theta(n)\) | \(\Theta(\log n)\) |
| Example | Recursive element-by-element sum | Binary search |
| Stack without tail optimization | \(O(n)\) | \(O(\log n)\) |

One cannot simply see “one recursive call” and conclude linear or logarithmic time. One must examine how much the size shrinks after each call and the cost at each level.

## 11. Reducing by a fixed amount greater than 1

A variant of reducing by one unit is:

\[
T(n)=T(n-d)+f(n),
\]

where \(d\ge1\) is a constant. The number of levels is approximately \(n/d\), so it remains \(\Theta(n)\) when \(d\) is fixed.

If \(f(n)=\Theta(1)\), running time is \(\Theta(n)\). If \(f(n)=\Theta(n^k)\) with \(k\ge0\), total cost has order \(\Theta(n^{k+1})\), just like reducing by one unit.

The base case needs to handle remaining values within an interval of length at most \(d\). If \(n\) is not divisible by \(d\), the sequence of sizes will pass through a specific residue class; that does not change the asymptotic order when \(d\) is fixed.

## 12. Rounding and integer sizes

Problem sizes are usually integers, so factor-reducing recurrences may use:

\[
T(n)=T(\lfloor n/b\rfloor)+f(n)
\]

or:

\[
T(n)=T(\lceil n/b\rceil)+f(n).
\]

These two forms have the same order of level count when \(b>1\) is constant. Rounding may change a few final levels and constants in bounds, but does not alter the \(\Theta(\log n)\) levels.

To avoid non-integer \(n/b\) issues, set a base condition \(n\le n_0\), with \(n_0\) a sufficiently large constant. Then smaller integer values are handled directly.

### 12.1. Bounding level count with inequalities

For the recurrence \(n_{j+1}=\lfloor n_j/b\rfloor\), we have \(n_j\le n/b^j\). Choosing \(j=\lceil\log_b n\rceil\), we get \(n/b^j\le1\), so the size has reached the base case. Hence the number of levels does not exceed \(O(\log_b n)\).

Conversely, while \(n_j\) remains larger than a constant, each step decreases by only a fixed factor, so \(\Omega(\log n)\) steps are needed to go from \(n\) down to a constant. Thus depth is \(\Theta(\log n)\).

## 13. Single-branch recurrences differ from multi-branch divide and conquer

Do not confuse:

\[
T(n)=T(n/2)+\Theta(n)
\]

with:

\[
T(n)=2T(n/2)+\Theta(n).
\]

In the first recurrence, each level has only one subproblem. The cost is:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n).
\]

In the second recurrence, each level has two subproblems. The total work at each level is \(\Theta(n)\), and there are \(\Theta(\log n)\) levels:

\[
T(n)=\Theta(n\log n).
\]

This is the difference between a single chain of recursive calls and a branching recursion tree. The coefficient in front of \(T(n/b)\) represents the number of subproblems; if the coefficient is 2, it cannot be dropped when unrolling.

### 13.1. Merge sort example

Merge sort splits the array into two halves, sorts both halves, and merges the results:

\[
T(n)=2T(n/2)+\Theta(n)=\Theta(n\log n).
\]

Binary search keeps only one half that may contain the target:

\[
T(n)=T(n/2)+\Theta(1)=\Theta(\log n).
\]

Both algorithms reduce each subproblem's size by a factor of 2, yet the number of subproblems differs, so total running time differs.

## 14. Recursion depth and stack memory

If each call creates exactly one child call and call frames stay alive until the child call returns, stack memory is proportional to recursion depth.

- Reduction by 1: depth \(\Theta(n)\), so stack is typically \(O(n)\).
- Reduction by factor \(b>1\): depth \(\Theta(\log n)\), so stack is typically \(O(\log n)\).

This is memory for call frames, excluding input arrays, buffers, or other allocations.

Some languages or compilers perform tail-call optimization. If guaranteed and applied, a tail-recursive form can use constant stack space. Do not assume this optimization exists if the execution environment does not guarantee it.

For example, a recursive sum version can keep an accumulator variable:

~~~python
def tong_duoi(a, n, acc=0):
    if n == 0:
        return acc
    return tong_duoi(a, n - 1, acc + a[n - 1])
~~~

This is structurally tail-recursive, yet Python does not optimize tail calls; depth and stack memory remain \(O(n)\).

## 15. Method for solving recurrences by summing costs

For single-branch recurrences, a unified procedure can be used:

1. **Identify size.** State clearly what \(n\) measures and whether it is an integer.
2. **Identify base cases.** State the stopping threshold and its cost.
3. **Write subproblem size.** Is it \(n-1\), \(n-d\), \(\lfloor n/b\rfloor\), or \(\lceil n/b\rceil\)?
4. **Count calls.** Find the number of levels before reaching the base case.
5. **Compute cost per level.** Determine \(f(n_i)\) at size \(n_i\).
6. **Unroll the recurrence.** Let \(n_0=n\) be the initial size and \(n_1,n_2,\ldots,n_L\) be the sizes after each call, where \(n_L\) has reached the base case. Then write \(T(n)=f(n_0)+f(n_1)+\cdots+f(n_{L-1})+T(n_L)\).
7. **Evaluate the sum.** Use arithmetic series, power sums, geometric series, or harmonic numbers.
8. **Check the lower bound.** To conclude \(\Theta\), prove the sum is not only upper-bounded but also has a lower bound of the same order.
9. **Analyze the stack.** Use recursion depth; do not automatically equate it with total running time.
10. **Check the operation model.** If operations on big numbers or strings grow in cost with size, include that cost in \(f(n)\).

## 16. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Seeing one recursive call and concluding \(O(n)\) | Level count also depends on how size decreases | Compute depth and total cost |
| For \(T(n)=T(n-1)+f(n)\), taking only \(f(n)\) | Ignores costs of all prior calls | Unroll into \(\sum_{i=1}^{n}f(i)\) |
| For \(T(n)=T(n/2)+n\), concluding \(O(n\log n)\) | Multiplied first-level cost by level count even though cost shrinks geometrically | Sum \(n+n/2+n/4+\cdots=\Theta(n)\) |
| For \(T(n)=2T(n/2)+n\), dropping the factor 2 | Loses a recursive branch | Keep the subproblem count when building the recursion tree |
| Forgetting base cases | Fails to prove the call chain terminates | State stopping threshold and prove size reaches it |
| Dropping floor/ceil without explanation | May leave the size domain poorly defined | State that rounding does not change order for a fixed factor |
| Equating time with stack memory | Total cost and depth are different quantities | Sum \(f(n_i)\) and compute depth separately |
| Assuming tail recursion always uses \(O(1)\) stack | Many runtimes do not optimize tail calls | Rely on language guarantees or analyze actual stack |
| Treating big-integer multiplication as \(O(1)\) | Cost depends on operand bit length | Switch to bit-complexity model when needed |

## 17. Self-check exercises

### Exercise 1

Solve the recurrence:

\[
T(n)=T(n-1)+3,\qquad T(1)=2.
\]

**Answer:** There are \(n-1\) steps adding 3, so \(T(n)=2+3(n-1)=\Theta(n)\).

### Exercise 2

Solve the recurrence:

\[
T(n)=T(n-1)+n,\qquad T(1)=1.
\]

**Answer:** \(T(n)=1+\sum_{i=2}^{n}i=\Theta(n^2)\).

### Exercise 3

Solve the recurrence:

\[
T(n)=T(\lfloor n/2\rfloor)+1,\qquad T(1)=1.
\]

**Answer:** Size halves at each level, there are \(\Theta(\log n)\) levels, and each level costs a constant. Thus \(T(n)=\Theta(\log n)\).

### Exercise 4

Solve the recurrence:

\[
T(n)=T(n/2)+n,\qquad T(1)=1.
\]

**Answer:** Total cost is \(n+n/2+n/4+\cdots=\Theta(n)\), so \(T(n)=\Theta(n)\).

### Exercise 5

An algorithm has recurrence \(T(n)=2T(n/2)+n\). Why does its result differ from \(T(n)=T(n/2)+n\)?

**Answer:** The first recurrence has two subproblems at each level; the second has only one. Total work per level in the first is \(\Theta(n)\) across \(\Theta(\log n)\) levels, giving \(\Theta(n\log n)\). The second has a geometric sum of \(\Theta(n)\).

### Exercise 6

A recursive call reduces size from \(n\) to \(\lfloor n/3\rfloor\), and each call uses \(O(\log n)\) time outside child calls. What is the time bound?

**Answer:** There are \(\Theta(\log n)\) levels. Level \(j\) costs \(O(\log(n/3^j))\), decreasing roughly linearly in \(j\). Total is \(O((\log n)^2)\); if each level actually takes \(\Theta(\log n_j)\), the sum has a matching lower bound and is \(\Theta((\log n)^2)\).

## 18. Conclusion

Recurrences reducing by one unit produce a sequence of sizes \(n,n-1,\ldots\), so running time is the sum of costs across roughly \(n\) levels. If each level costs a constant, the result is \(\Theta(n)\); if each level costs \(\Theta(n^k)\), the sum has order \(\Theta(n^{k+1})\) for \(k\ge0\).

Recurrences reducing by a factor produce a sequence of sizes \(n,n/b,n/b^2,\ldots\), so there are \(\Theta(\log n)\) levels. Total time depends on how per-level cost varies: constant cost gives \(\Theta(\log n)\), linear cost creates a geometric sum \(\Theta(n)\), and logarithmic cost gives \(\Theta((\log n)^2)\). Always distinguish one subproblem from multiple subproblems, include per-level costs, and analyze stack depth separately from running time.
