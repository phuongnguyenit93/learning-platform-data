# Nested loops with independent iteration counts

Nested loops appear in many algorithms: traversing matrices, comparing every element of two lists, generating all candidate pairs, or processing index combinations. When one loop lies inside another loop, the number of times the inner loop body executes usually depends on the outer loop's iteration count. If the two iteration counts are independent, we can count the total number of executions by multiplication. This is one of the most fundamental rules in running-time analysis, though one must properly identify the parameters, stopping conditions, and loop body cost.

This lesson belongs to the **Loops** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module teaches how to analyze algorithm correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. Evaluation also combines lower bounds, problem hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on nested loops whose iteration counts are determined by independent input parameters, thereby constructing time expressions and identifying cases where direct multiplication is not permitted.

## 1. What is a nested loop?

A nested loop is a loop whose body contains another loop. The outer loop controls how many times the inner loop is started. Example:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        xu_ly(i, j)
~~~

The outer loop runs \(n\) iterations. For each iteration of the outer loop, the inner loop runs \(m\) iterations. Provided there are no early-exit statements and the bounds do not change during execution, the body xu_ly is called:

\[
n\cdot m
\]

times.

The key point is that \(n\) and \(m\) are two parameters that can be independent. \(m\) is not derived from \(i\), and every entry into the inner loop has the same number of iterations. Therefore, the total number of iterations is the product of the two iteration counts.

### 1.1. "Independent" in the context of loops

In this lesson, two iteration counts being independent means:

- The number of outer loop iterations is determined by parameter \(n\).
- The number of inner loop iterations is determined by parameter \(m\).
- The bound \(m\) does not depend on the outer loop's index \(i\).
- Each time the inner loop is started, it executes the same number of iterations according to the given bound.

The two parameters do not need to be statistically or probabilistically independent. They are simply two separate input dimensions in the analysis model. For instance, a matrix has \(n\) rows and \(m\) columns; the numbers of rows and columns may differ.

### 1.2. Cost model

We assume assignments, counter increments, condition checks, and basic operations on a machine integer have cost \(O(1)\). This is the basic RAM model commonly used for loop analysis.

If the loop body performs a fixed number of operations, the cost per iteration is \(\Theta(1)\). If the body calls another algorithm, the cost per iteration may depend on \(n\), \(m\), or the data; in that case, the call cost must be included in the calculation.

## 2. Counting loop body executions

Consider the pseudocode:

~~~text
for i = 0; i < n; i = i + 1:
    for j = 0; j < m; j = j + 1:
        thao_tac()
~~~

Assume \(n,m\) are positive integers.

The outer loop takes the values:

\[
i=0,1,2,\ldots,n-1,
\]

so there are exactly \(n\) iterations.

In each iteration \(i\), the inner loop takes the values:

\[
j=0,1,2,\ldots,m-1,
\]

so there are exactly \(m\) iterations. Because the inner loop restarts from the beginning for each outer iteration, the number of calls to thao_tac is:

\[
\underbrace{m+m+\cdots+m}_{n\text{ times}}=nm.
\]

If thao_tac has cost \(\Theta(1)\), the total time for the body is:

\[
T(n,m)=\Theta(nm).
\]

Initialization, condition checking, and counter update operations must also be counted. For \(n,m\geq1\), the number of control operations is \(O(nm+n)\), and \(nm\geq n\), so they do not change the \(\Theta(nm)\) class.

**Basic conclusion:** two nested loops with independent iteration counts \(n\) and \(m\), and a constant-cost body, yield \(\Theta(nm)\) time when \(n,m\geq1\).

## 3. Why not always write \(O(n^2)\)?

When both loops run \(n\) times, the product is \(n^2\). But if the outer loop runs \(n\) times and the inner loop runs \(m\) times, the general result is \(nm\).

Example:

~~~text
for hang = 0 to so_hang - 1:
    for cot = 0 to so_cot - 1:
        doc_o(hang, cot)
~~~

Let \(n=\text{so\_hang}\) and \(m=\text{so\_cot}\). The number of cells read is \(nm\), so the time is \(\Theta(nm)\) if each cell read has constant cost in the model under consideration.

Only with an additional assumption \(m=\Theta(n)\) do we get:

\[
nm=\Theta(n^2).
\]

If \(m\) is much smaller than \(n\), or much larger than \(n\), writing \(n^2\) can misrepresent the growth rate.

| Relationship between the two sizes | Time |
|---|---|
| \(m=\Theta(1)\) | \(\Theta(n)\) |
| \(m=\Theta(n)\) | \(\Theta(n^2)\) |
| \(m=\Theta(\log n)\) | \(\Theta(n\log n)\) |
| \(m=\Theta(n^2)\) | \(\Theta(n^3)\) |
| No known relationship between \(n,m\) | Keep \(\Theta(nm)\) |

When an input has multiple parameters, keep them in the result until the problem provides a relationship between them.

## 4. Example 1: traversing an entire rectangular matrix

Given a matrix \(A\) with \(n\) rows and \(m\) columns, we want to compute the sum of all elements:

~~~text
tong = 0
for i = 0 to n - 1:
    for j = 0 to m - 1:
        tong = tong + A[i][j]
return tong
~~~

Each index pair \((i,j)\) corresponds to exactly one cell. There are \(n\) choices for \(i\) and \(m\) choices for \(j\), so the number of accessed cells is:

\[
|\{(i,j):0\leq i<n,\ 0\leq j<m\}|=nm.
\]

Each iteration reading a cell and adding to the sum has constant cost. Therefore:

\[
T(n,m)=\Theta(nm).
\]

If the matrix is already stored, the algorithm uses \(O(1)\) extra memory beyond the matrix, since it only needs the sum variable and two indices. If memory for storing the matrix is included, the input size is \(\Theta(nm)\); input memory must be distinguished from the algorithm's auxiliary memory.

If the matrix is square \(n\times n\), the time becomes \(\Theta(n^2)\). For a rectangular matrix, keeping both parameters expresses the number of cells to process more accurately.

## 5. Example 2: generating all pairs between two lists

Given two lists \(A\) of \(n\) elements and \(B\) of \(m\) elements, we want to generate all pairs \((A[i],B[j])\):

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        xuat(A[i], B[j])
~~~

Each element of \(A\) is paired with every element of \(B\). The number of pairs is:

\[
n\cdot m.
\]

If outputting a pair takes constant time, the time to produce the result is \(\Theta(nm)\). If all pairs must be stored, the memory for the output is also \(\Theta(nm)\).

This is also an output-driven lower bound: the algorithm must produce and output \(nm\) distinct pairs. In a model where outputting each pair has constant cost, it is impossible to output the entire result in \(o(nm)\) time.

This example shows that sometimes high complexity is a consequence of the problem specification. If the specification requires every pair, reducing time to linear in \(n+m\) is impossible if all \(nm\) results must still be output.

## 6. Example 3: comparing every element of two datasets

Suppose we need to count the number of pairs \((a,b)\) satisfying a condition:

~~~text
dem = 0
for i = 0 to n - 1:
    for j = 0 to m - 1:
        if hop_le(A[i], B[j]):
            dem = dem + 1
return dem
~~~

If hop_le runs in \(\Theta(1)\), each pair is checked once and the total time is \(\Theta(nm)\).

If hop_le needs to compare two strings of maximum length \(L\), the cost per call can be \(O(L)\). Then:

\[
T(n,m,L)=O(nmL).
\]

If each comparison always reads \(\Theta(L)\) characters, the tight bound for the comparison part is \(\Theta(nmL)\). If comparisons frequently stop early at the first differing character, actual time may be lower, yet a worst-case bound still needs to consider two strings sharing a long common prefix.

Key point to remember: the number of pairs examined is \(nm\), while the total time also depends on the cost of processing a single pair.

## 7. Three loops with independent iteration counts

The rule extends naturally to three loops:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        for k = 0 to p - 1:
            thao_tac()
~~~

For each pair \((i,j)\), the innermost loop runs \(p\) iterations. There are \(nm\) pairs \((i,j)\), so the total number of iterations is:

\[
n\cdot m\cdot p.
\]

If the body has cost \(\Theta(1)\), the time is:

\[
T(n,m,p)=\Theta(nmp)
\]

for positive parameters.

In general, for \(k\) nested loops with independent iteration counts \(n_1,n_2,\ldots,n_k\), the number of body executions is:

\[
\prod_{r=1}^{k}n_r.
\]

If \(k\) is fixed and the body has constant cost, the time belongs to:

\[
\Theta\left(\prod_{r=1}^{k}n_r\right).
\]

If the number of loops or parameters grows with the input size, one must model the number of dimensions and control costs separately; do not treat the number of loops as constant when it is not fixed.

## 8. Example 4: standard matrix multiplication

Given a matrix \(A\) of size \(n\times m\) and a matrix \(B\) of size \(m\times p\), the direct-formula matrix multiplication algorithm is:

~~~text
for i = 0 to n - 1:
    for j = 0 to p - 1:
        C[i][j] = 0
        for k = 0 to m - 1:
            C[i][j] = C[i][j] + A[i][k] * B[k][j]
~~~

The three independent iteration counts are \(n\), \(p\), and \(m\) respectively. Arithmetic multiplication and addition in each iteration are treated as \(O(1)\) under the fixed-size number arithmetic model. The exact number of multiplications and additions is:

\[
npm.
\]

Therefore, the time of the direct algorithm is:

\[
T(n,m,p)=\Theta(nmp).
\]

Initializing \(C\) requires \(np\) operations. The full sum has the form \(\Theta(np+nmp)\); for \(m\geq1\), this expression is \(\Theta(nmp)\).

If all three matrices are square of size \(n\times n\), we set \(m=p=n\), obtaining \(\Theta(n^3)\). If the dimensions are unequal, the result \(nmp\) retains information about each dimension.

## 9. General formula when the loop body has non-constant cost

Suppose two loops have \(n\) and \(m\) independent iterations. Let \(C(i,j)\) be the cost when the body executes at index pair \((i,j)\). The total cost of the body is:

\[
T_{\mathrm{body}}(n,m)
=\sum_{i=0}^{n-1}\sum_{j=0}^{m-1}C(i,j).
\]

If there exist constants \(c_1,c_2>0\) such that:

\[
c_1\leq C(i,j)\leq c_2
\]

for all index pairs, then:

\[
T_{\mathrm{body}}(n,m)=\Theta(nm).
\]

If we only know \(C(i,j)\leq c_2\), we can only conclude an upper bound \(O(nm)\) for the body. If the cost per iteration can depend on the indices or data, the double sum must be evaluated instead of defaulting to \(\Theta(nm)\).

### 9.1. Cost depending on the outer index

Example:

~~~text
for i = 1 to n:
    for j = 1 to m:
        xu_ly_mat_i_buoc()
~~~

Suppose the operation at iteration \(i\) has cost \(\Theta(i)\). For each \(i\), there are \(m\) inner iterations. The total time is:

\[
T(n,m)=\Theta\left(
\sum_{i=1}^{n}\sum_{j=1}^{m}i
\right)
=\Theta\left(m\sum_{i=1}^{n}i\right).
\]

Since:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}=\Theta(n^2),
\]

we get:

\[
T(n,m)=\Theta(mn^2).
\]

The number of body executions is still \(nm\), but the body cost is no longer constant. This is why iteration count and per-iteration cost must be separated.

### 9.2. Cost depending on both indices

If the cost at pair \((i,j)\) is \(\Theta(i+j+1)\), the sum is:

\[
T(n,m)=\Theta\left(
\sum_{i=0}^{n-1}\sum_{j=0}^{m-1}(i+j+1)
\right).
\]

Splitting the sum:

\[
T(n,m)=\Theta\left(
m\sum_{i=0}^{n-1}i
\;+\;n\sum_{j=0}^{m-1}j
\;+\;nm
\right).
\]

It follows that:

\[
T(n,m)=\Theta(mn^2+nm^2+nm).
\]

For \(n,m\geq1\), this simplifies to:

\[
T(n,m)=\Theta(nm(n+m)).
\]

The product \(nm\) only counts the number of body calls; the additional sum describes the varying amount of work in each call.

## 10. Control cost and the zero-size case

In asymptotic analysis, sizes \(n,m\) are usually assumed positive. However, when writing real programs, one dimension may be 0.

For two standard for loops:

~~~text
for i = 0; i < n; i++:
    for j = 0; j < m; j++:
        thao_tac()
~~~

the number of body executions is still exactly \(nm\). Yet the outer loop and inner loop condition also incur control cost:

- If \(n=0\), the outer loop does not enter its body and only needs the initial condition check.
- If \(n>0,m=0\), the outer loop runs \(n\) iterations; each iteration initializes and checks the inner loop once without executing the inner body.
- If \(n,m>0\), the body is called \(nm\) times and control cost does not exceed the same order.

A general bound including control can be written:

\[
O(1+n+nm)=O(1+n(m+1)).
\]

For \(n,m\geq1\), this expression simplifies to \(O(nm)\). If the body has at least one constant operation in each iteration, the total time is \(\Theta(nm)\) in the positive domain.

Stating the parameter domain clearly helps avoid claiming \(\Theta(nm)\) for the \(m=0\) case, when the product is 0 yet the program may still run the outer loop.

## 11. Steps and bounds not starting from 0

Not every loop increments its counter by 1. Consider:

~~~text
for i = a; i < b; i = i + s:
    thao_tac()
~~~

with \(s>0\). The iteration count is:

\[
\max\left(0,\left\lceil\frac{b-a}{s}\right\rceil\right)
\]

when \(a,b,s\) are values compatible with the loop condition. If \(a,b,s\) are determined by the input, the iteration count must be expressed in terms of them, not automatically taken as \(b\).

For two loops:

~~~text
for i = a; i < b; i += s:
    for j = c; j < d; j += t:
        thao_tac()
~~~

the number of body executions is the product of each loop's iteration count:

\[
\max\left(0,\left\lceil\frac{b-a}{s}\right\rceil\right)
\cdot
\max\left(0,\left\lceil\frac{d-c}{t}\right\rceil\right).
\]

If \(s,t\) are positive constants and the intervals have lengths \(\Theta(n)\) and \(\Theta(m)\) respectively, the result is still \(\Theta(nm)\). If the step size depends on the input, keep it in the expression.

## 12. Swapping the order of two loops

For two loops with independent bounds and no early-exit statements:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        xu_ly(i, j)
~~~

and:

~~~text
for j = 0 to m - 1:
    for i = 0 to n - 1:
        xu_ly(i, j)
~~~

both execute the exact same set of \(nm\) index pairs. Therefore the number of body calls does not change and asymptotic time remains \(\Theta(nm)\) if each call has constant cost.

However, memory access order can affect actual running time. For a row-major matrix, iterating over columns in the inner loop may access locations farther apart than iterating over rows in the inner loop. This affects caching and locality, even though the number of accesses remains \(nm\).

For basic asymptotic analysis, we count iterations. To optimize real programs, one must also examine data layout, cache lines, paging, and memory access costs.

## 13. Independent loops and parallelism

If each index pair \((i,j)\) is processed independently, the iterations of the two loops can be executed in parallel. For example, each matrix cell is computed without depending on the result of another cell.

The total work is still:

\[
W(n,m)=\Theta(nm).
\]

If there are \(p\) processors, total work imposes a lower bound \(\Omega(nm/p)\) on parallel time. Furthermore, letting \(D\) be the length of the critical path — the longest chain of dependencies — the time must also satisfy:

\[
T_p(n,m)\geq\max\left(\frac{W(n,m)}{p},D\right).
\]

With truly independent iterations, the critical path can be short, yet actual running time still incurs scheduling, synchronization, communication, and load-imbalance overhead. In an ideal model with even partitioning, time can approach \(W/p\) when the critical path does not dominate; one cannot infer that speedup merely from having two loops.

Not every loop with two indices is safe to parallelize. If iterations write to the same shared variable, read data being updated by another iteration, or have ordering dependencies, dependencies and synchronization must be handled. Analyzing the iteration count \(\Theta(nm)\) analyzes total work, not automatically parallel running time.

## 14. Loops with break or data-dependent stopping conditions

The \(nm\) multiplication rule assumes the inner loop runs all \(m\) iterations for each outer iteration. If there is a break, return, or data-dependent stopping condition, the actual iteration count can be smaller.

Example:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        if tim_thay_muc_tieu(i, j):
            break
~~~

In each outer iteration, the inner loop may stop immediately at the first iteration or run all \(m\) iterations. Then:

- Best case may perform only \(\Theta(n)\) checks if every inner loop stops immediately.
- Worst case may perform \(\Theta(nm)\) checks if the target is not found.
- Average time depends on the distribution of target positions and stopping probability.

If return exits the entire algorithm when the target is found, the iteration count can be bounded even further by where it is found. One must correctly identify the exit scope: exiting the inner loop, the outer loop, or the whole function.

## 15. Distinguishing products of counts from improperly conditioned products of bounds

If an algorithm has \(n\) function calls and each call has upper bound \(O(m)\), the total time is \(O(nm)\) when the \(O(m)\) bound applies to every call. This is the product rule for upper bounds.

If a call has best-case cost \(O(1)\) but worst-case cost \(O(m)\), one cannot use the best-case bound to conclude the worst-case total is \(O(n)\). The bound must match the case being analyzed.

Similarly, if each call has a different subproblem size \(m_i\), the sum is:

\[
T(n)=\sum_{i=1}^{n}T_i(m_i),
\]

which is not necessarily \(n\) multiplied by one value \(T(m)\). Only when there is a uniform bound \(T_i(m_i)\leq C(m)\) for all \(i\) can we conclude a total upper bound \(O(nC(m))\).

## 16. Summary table of loop forms

Assume positive parameters and a body with cost \(\Theta(1)\):

| Structure | Body executions | Time |
|---|---:|---:|
| One loop of \(n\) iterations | \(n\) | \(\Theta(n)\) |
| Two independent loops of \(n,m\) iterations | \(nm\) | \(\Theta(nm)\) |
| Three independent loops of \(n,m,p\) iterations | \(nmp\) | \(\Theta(nmp)\) |
| \(k\) independent loops, \(k\) fixed | \(\prod_{r=1}^{k}n_r\) | \(\Theta(\prod_{r=1}^{k}n_r)\) |
| Two loops, inner runs \(i\) iterations | \(\sum_{i=1}^{n}i\) | \(\Theta(n^2)\) |
| Two loops, inner runs \(n-i+1\) iterations | \(\sum_{i=1}^{n}(n-i+1)\) | \(\Theta(n^2)\) |
| Two independent loops, body costs \(\Theta(L)\) | \(nm\) iterations, each \(L\) | \(\Theta(nmL)\) |

This table is for quick structure recognition. When loop conditions are complex or body cost varies, return to exact counting.

## 17. Procedure for analyzing a pair of nested loops

When encountering two loops, analyze them in order:

1. **Identify input parameters:** which quantity does the outer loop depend on, and which does the inner loop depend on?
2. **Write counter values explicitly:** determine starting point, stopping condition, and step size.
3. **Count iterations of each loop:** do not just look at bound values; calculate the number of counter values actually traversed.
4. **Check independence:** does the inner loop's iteration count vary with the outer loop's index?
5. **Count body executions:** if the two counts are independent, multiply them; if they depend on each other, write a summation.
6. **Evaluate body cost:** constant, dependent on \(n,m\), string length, or data structure?
7. **Add control and initialization costs:** especially when a parameter can be 0.
8. **Check early exits:** break, return, or data conditions can change the iteration count.
9. **Choose analysis case:** best, worst, average, or expected.
10. **Keep parameters independent:** replace \(nm\) with \(n^2\) only when an appropriate relationship assumption between \(n\) and \(m\) is given.

## 18. Common errors

- **Automatically squaring \(n\):** outer \(n\) and inner \(m\) give \(nm\), not \(n^2\) unless \(m=\Theta(n)\) is known.
- **Counting the inner loop only once:** the inner loop is restarted for each outer iteration.
- **Multiplying when counts depend on the outer index:** if the inner loop runs \(i\) iterations, \(\sum_i i\) must be computed.
- **Ignoring body cost:** \(nm\) calls to a function costing \(L\) operations can produce \(O(nmL)\), not \(O(nm)\).
- **Forgetting boundary conditions:** when \(m=0\), the inner body does not run, yet the outer loop may still iterate.
- **Confusing condition checks with body executions:** the two numbers differ by an amount depending on the number of loops, though usually of the same order when parameters are positive.
- **Ignoring break or return:** exit statements can change iteration counts and differ between best and worst cases.
- **Merging unrelated parameters:** \(n\) and \(m\) must be kept separate if the input does not constrain them.
- **Assuming swapping loop order never matters:** the operation count may stay the same, yet memory locality and actual running time can differ.
- **Equating total work with parallel time:** \(\Theta(nm)\) is total work; parallel running time also depends on processors, data dependencies, and coordination overhead.

## 19. Self-check

**Question 1.** The outer loop runs \(n\) iterations, and the inner loop runs \(m\) iterations in each outer iteration. How many times does the inner body execute?

**Answer:** \(nm\) times, because the inner loop is started \(n\) times and runs \(m\) iterations each time.

**Question 2.** If the loop body has cost \(\Theta(1)\), with \(n,m\geq1\), what is the time?

**Answer:** \(\Theta(nm)\), because the body executes \(nm\) times and each execution has tight constant cost.

**Question 3.** When can \(\Theta(nm)\) be written as \(\Theta(n^2)\)?

**Answer:** When there is an additional assumption \(m=\Theta(n)\), meaning the two sizes have the same growth rate.

**Question 4.** The outer loop runs \(n\) times; the inner loop runs \(i\) times on the \(i\)-th outer iteration, for \(i=1,\ldots,n\). What is the total number of iterations?

**Answer:** \(\sum_{i=1}^{n}i=n(n+1)/2=\Theta(n^2)\). The inner iteration count depends on the outer index so a sum must be computed.

**Question 5.** If each loop body execution processes two strings of maximum length \(L\) using an \(O(L)\) comparison, what is the time of two independent loops?

**Answer:** \(O(nmL)\), because there are \(nm\) comparisons and each has upper bound \(O(L)\).

**Question 6.** Does swapping two independent loops change the number of body executions?

**Answer:** No, if the bounds do not change, there is no early exit, and every index pair is still visited once. The iteration count remains \(nm\), although memory access order may affect actual running time.

**Question 7.** If the inner loop has a break when an element is found, can we always conclude the time is \(\Theta(nm)\)?

**Answer:** No. The iteration count depends on where it is found. The best case can be \(\Theta(n)\), while the worst case can be \(\Theta(nm)\), depending on exit scope.

**Question 8.** For three independent loops with \(n,m,p\) iterations respectively and a constant-cost body, what is the time?

**Answer:** \(\Theta(nmp)\), because each combination of the three indices is processed once.

## Conclusion

For two nested loops with independent iteration counts \(n\) and \(m\), each outer iteration starts the inner loop for \(m\) iterations, so the body executes \(nm\) times. If the body has constant cost and positive sizes, the time is \(\Theta(nm)\); if the body has data-dependent cost, that cost must be multiplied or summed across iterations. Keeping parameters separate accurately analyzes rectangular matrices and multi-dimensional problems. When the inner iteration count depends on the outer index, has early exits, or has data dependence, compute a summation or analyze cases separately instead of mechanically applying multiplication.
