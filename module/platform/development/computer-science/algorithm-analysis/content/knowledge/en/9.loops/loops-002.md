# Sequential loops and the addition rule for costs

When reading a program with multiple loops, a common analytical mistake is seeing several loop statements and multiplying their iteration counts together. Multiplication is only appropriate when one loop executes inside another loop. If the loops run one after another, with the next starting only after the previous finishes, the total work is calculated by adding the costs of each part.

This rule is the foundation for analyzing programs consisting of multiple phases: reading data, preprocessing, traversing, sorting, searching, and outputting results. In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we use it to build time functions from control structures, then express the results using asymptotic notation. This lesson explains how to count sequential loops, distinguish addition from multiplication, handle differing loop bounds and data-dependent costs, and shows why time, memory, and I/O need to be analyzed separately.

## 1. Cost model of a program segment

Let \(n\) be the input size. We denote \(T(n)\) as the number of steps or computation time under a chosen model. To analyze a loop, we first need to determine:

- How many iterations the loop runs.
- How much work the loop body performs in each iteration.
- The cost of condition checking, counter updates, and loop control.
- Whether function calls or data operations inside the loop body have input-dependent costs.

In the basic operation model, an assignment, comparison, or arithmetic operation on a machine word can be counted as \(O(1)\). This is a modeling assumption, not a rule for all data types. Comparing two strings of length \(L\) can take \(O(L)\); reading a block from disk has a very different cost from addition in RAM.

When only the asymptotic order is needed, we often ignore fixed constant costs, yet we must still accurately count the number of executions of operations that depend on \(n\).

## 2. The addition rule for sequential segments

Suppose a program executes segment A and then segment B. If their costs are \(T_A(n)\) and \(T_B(n)\) respectively, the total cost is:

\[
T(n)=T_A(n)+T_B(n)+O(1),
\]

where \(O(1)\) may represent control transfer or fixed initialization cost.

If there is a fixed number \(k\) of sequential segments:

\[
T(n)=\sum_{i=1}^{k}T_i(n)+O(1).
\]

This is the addition rule for costs. All segments must run, so the total number of steps is the sum of the steps of each segment.

### 2.1. Example of two sequential loops

~~~text
for i = 0 to n - 1:
    processA(i)

for j = 0 to n - 1:
    processB(j)
~~~

Suppose each call to processA and processB has constant cost. The first loop runs \(n\) times, so it has cost \(\Theta(n)\). The second loop also runs \(n\) times, so it has cost \(\Theta(n)\).

Total time:

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(2n)=\Theta(n).
\]

Two sequential loops do not produce \(n^2\) iterations. The program performs a first pass, then a second pass; the total number of iterations across the two loops is \(2n\).

### 2.2. Example of loops with different bounds

~~~text
for i = 0 to n - 1:
    readItem(i)

for j = 0 to m - 1:
    validateItem(j)
~~~

If each loop body has constant cost:

\[
T(n,m)=\Theta(n)+\Theta(m)=\Theta(n+m).
\]

Keeping the two parameters \(n,m\) separate accurately describes cases where the number of items to read differs from the number of items to validate. If we set \(n=m\), we get \(\Theta(2n)=\Theta(n)\). If we only know \(n,m\ge0\), we can also use \(O(\max(n,m))\) because:

\[
\max(n,m)\le n+m\le2\max(n,m),
\]

except when both are 0, which does not affect asymptotic behavior as sizes grow. However, \(n+m\) usually preserves information about the two input scales more clearly.

## 3. Why adding bounds of the same order keeps the same order

For a fixed number \(k\) and non-negative functions:

\[
T_i(n)=O(f(n))\quad\text{for all }i=1,\ldots,k,
\]

then:

\[
\sum_{i=1}^{k}T_i(n)=O(kf(n))=O(f(n)).
\]

Because \(k\) is constant, the factor \(k\) is absorbed in Big O notation. If at least one component has lower bound \(\Omega(f(n))\) and the sum of components is non-negative, the sum also has that lower bound; in this case the sum can be \(\Theta(f(n))\).

Example:

\[
T(n)=4n+7n+12=11n+12=\Theta(n).
\]

Similarly:

\[
T(n)=n^2+3n\log n+5n=\Theta(n^2),
\]

because the quadratic term dominates the remaining terms.

Do not use the "drop everything except the largest term" rule when terms can be negative and cancel out. Execution costs are non-negative, but intermediate algebraic expressions may contain subtraction; simplify before concluding.

## 4. Distinguishing sequential loops from nested loops

Two sequential loops:

~~~text
for i = 0 to n - 1:
    workA(i)

for j = 0 to n - 1:
    workB(j)
~~~

have a total number of loop body iterations of \(n+n=2n\), so the time is \(\Theta(n)\) if each iteration has constant cost.

Two nested loops:

~~~text
for i = 0 to n - 1:
    for j = 0 to n - 1:
        work(i, j)
~~~

have \(n\) outer iterations and \(n\) inner iterations for each outer iteration. The total number of inner body iterations is:

\[
\sum_{i=0}^{n-1}n=n\cdot n=n^2.
\]

The time is \(\Theta(n^2)\) if work has constant cost.

The distinguishing feature is not how many loop keywords there are, but the control relationship: is the inner loop re-executed for each iteration of the outer loop, or does it run only once after the previous loop finishes?

## 5. Adding costs of loops of different orders

Consider the program:

~~~text
for i = 0 to n - 1:
    scan(i)

for j = 0 to n - 1:
    for k = 0 to n - 1:
        compare(j, k)
~~~

The first loop has cost \(\Theta(n)\). The nested loop block has cost \(\Theta(n^2)\). The two blocks run sequentially, so:

\[
T(n)=\Theta(n)+\Theta(n^2)=\Theta(n^2).
\]

For a finite number of non-negative cost components, the component with the largest growth rate dominates the sum. However, each segment must be analyzed before applying this conclusion.

Another example:

~~~text
for i = 0 to n - 1:
    update(i)

for j = 1 to n:
    x = j
    while x > 1:
        x = floor(x / 2)
~~~

The first segment has \(\Theta(n)\) iterations. In the second segment, for each value \(j\), the while loop halves \(x\) until it is no longer greater than 1. The total number of steps in the second segment is:

\[
\sum_{j=1}^{n}\Theta(\log j)=\Theta(n\log n).
\]

The two sequential segments give:

\[
T(n)=\Theta(n)+\Theta(n\log n)=\Theta(n\log n).
\]

In this example, the while loop sits inside the second for loop, so it runs again for each value \(j\). Summing \(\log j\) over all iterations produces the sum \(n\log n\) asymptotically.

## 6. When the cost per iteration is not uniform

Not every loop body has constant cost. If the \(i\)-th iteration has cost \(c_i\), the total cost is:

\[
T(n)=\sum_{i=1}^{n}c_i.
\]

This is the most general form for analyzing a loop. The iteration count only tells how many times it repeats; to find the time, one must also calculate the work inside each iteration.

### 6.1. Cost increasing with the index

~~~text
for i = 1 to n:
    process i items
~~~

If iteration \(i\) processes \(i\) elements and each element takes constant time:

\[
T(n)=\sum_{i=1}^{n}\Theta(i)
=\Theta\left(\frac{n(n+1)}2\right)
=\Theta(n^2).
\]

The outer loop only has \(n\) iterations, yet the total work is quadratic because each iteration becomes more expensive.

### 6.2. Cost decreasing with the index

~~~text
for i = 1 to n:
    process approximately n / i items
~~~

If the number of processed elements is an integer quantity approximately \(n/i\), the total work relates to the harmonic sum:

\[
T(n)=\Theta\left(\sum_{i=1}^{n}\frac ni\right)
=\Theta(nH_n)
=\Theta(n\log n).
\]

Here \(H_n=\sum_{i=1}^{n}1/i=\Theta(\log n)\). This example shows why costs must be summed per iteration rather than simply multiplying the iteration count by the cost of the first or last iteration.

### 6.3. Cost of a function call in the body

~~~text
for i = 0 to n - 1:
    binarySearch(sortedArray, query[i])
~~~

If each binary search on an array of \(n\) elements takes \(O(\log n)\), and there are \(n\) queries, the total time is:

\[
T(n)=n\cdot O(\log n)=O(n\log n).
\]

Here multiplication appears because an operation costing \(O(\log n)\) is called \(n\) times. If the queries have varying lengths or costs, the actual cost of each call must be summed.

## 7. State-dependent loop bounds

A subsequent loop may use a result produced by a previous loop. In that case, costs are still added in execution order, yet the cost function of the later segment may depend on the new state.

Example:

~~~text
for i = 0 to n - 1:
    insertItem(i)

for j = 0 to currentSize - 1:
    inspectItem(j)
~~~

If each insertion increases currentSize by one element and the initial size is \(s\), the second loop runs \(s+n\) iterations. The total time is:

\[
T(n,s)=T_{\mathrm{insert}}(n)+\Theta(s+n).
\]

If each insertion has constant cost, we obtain:

\[
T(n,s)=\Theta(n)+\Theta(s+n)=\Theta(s+n).
\]

If each insertion can trigger an array resize and copy many elements, the total insertion cost must be analyzed separately, possibly using amortized analysis. One cannot assume every call has constant cost simply because the loop body looks short.

Another case is when the second loop runs over a list generated by the first loop. Then the number of elements after the generation step must be determined. If the first loop produces \(n^2\) records and the next loop traverses all records, the total cost can be \(\Theta(n^2)\), even though the second loop's bound is not written directly as \(n^2\).

## 8. Loops with early stopping conditions

A loop with break, return, or a data-dependent condition may not run all of its maximum iterations. One must specify whether best-case, worst-case, average-case, or expected analysis is being considered.

Example of finding the first element satisfying a condition:

~~~text
for i = 0 to n - 1:
    if matches(A[i]):
        return i
return NOT_FOUND
~~~

If the first element matches, the number of iterations is 1. If only the last element matches or no element matches, the number of iterations can be \(n\). Therefore:

\[
T_{\mathrm{best}}(n)=\Theta(1),\qquad
T_{\mathrm{worst}}(n)=\Theta(n),
\]

assuming matches has constant cost.

If each element independently satisfies the condition with probability \(p>0\), the expected number of checks before finding a matching element can be modeled with a geometric distribution, whose expectation is unbounded by \(n\) and truncated at \(n\). As \(n\) grows large, the expected number of checks approaches \(1/p\), though this conclusion depends on the independence assumption and fixed probability \(p\). It must not be used for arbitrary data without a probabilistic model.

## 9. Data-dependent iteration counts

For a loop whose stopping condition depends on values, find a measure or expression describing the number of iterations.

### 9.1. Exponential growth

~~~text
i = 1
while i < n:
    process(i)
    i = 2 * i
~~~

After \(t\) iterations, \(i=2^t\). The loop stops when \(2^t\ge n\), so the number of iterations is \(\lceil\log_2 n\rceil\), and the time is \(\Theta(\log n)\) if the body has constant cost.

### 9.2. Exponential decay

~~~text
while n > 1:
    n = floor(n / 2)
~~~

Each iteration reduces the size by roughly half. The number of iterations is \(\Theta(\log n)\). If each iteration has non-constant cost, one must multiply or add according to that exact cost.

### 9.3. Two sequential while loops

~~~text
i = 1
while i < n:
    i = 2 * i

j = n
while j > 1:
    j = floor(j / 2)
~~~

The first loop has \(\Theta(\log n)\) iterations; the second loop also has \(\Theta(\log n)\) iterations. Because they are sequential:

\[
T(n)=\Theta(\log n)+\Theta(\log n)=\Theta(\log n).
\]

It is not \(\Theta((\log n)^2)\), because the second loop does not run inside the first loop.

## 10. Many sequential segments with the number of segments depending on \(n\)

The rule "a finite sum of functions of the same order keeps the same order" applies directly when the number of segments is constant. If the number of segments grows with \(n\), the summation term must be kept or the number of segments included in the calculation.

For example, if there are \(n\) phases, each costing \(O(n)\), the total cost is:

\[
T(n)=\sum_{i=1}^{n}O(n)=O(n^2).
\]

If there are \(k(n)\) phases, each having cost \(f(n)\), then:

\[
T(n)=O(k(n)f(n)).
\]

For instance, \(n\) data scans, each scanning \(n\) elements, have a total cost of \(O(n^2)\). Even though the scans occur sequentially, the number of scans is also a quantity growing with \(n\), so it cannot be absorbed as a constant.

## 11. The addition rule for time, memory, and I/O

The same addition operation should not be applied to every type of resource without examining how that resource is used.

### 11.1. Time

For sequential segments, execution times add up:

\[
T_{\mathrm{total}}(n)=T_1(n)+T_2(n)+\cdots+T_k(n).
\]

This is the direct addition rule for computation time, assuming all segments execute.

### 11.2. Peak memory

Peak memory depends on which memory regions remain alive simultaneously. If segment A allocates a memory region and frees it before segment B allocates another region, the peak auxiliary memory can be:

\[
S_{\mathrm{peak}}(n)=\max(S_A(n),S_B(n)).
\]

If A's memory is still retained while B runs, the total simultaneous memory can be:

\[
S_{\mathrm{peak}}(n)=S_A(n)+S_B(n).
\]

Therefore, times of sequential segments usually add, whereas peak memory requires examining allocation and deallocation lifetimes.

### 11.3. I/O and data transfer

If both phases read or write data, the total bytes transferred and total number of accesses usually add:

\[
Q_{\mathrm{total}}(n)=Q_A(n)+Q_B(n).
\]

Total I/O time also depends on sequential versus random access, caching, bandwidth, and the possibility of overlapping I/O with computation. If two phases run sequentially, their wait times add; if the system can perform them asynchronously or in parallel, the model needs to reflect the overlap.

## 12. Combining loops with conditional branches

If the program executes only one of two branches:

~~~text
if condition:
    loopA()
else:
    loopB()
~~~

the time of a single run is the cost of the chosen branch plus the cost of testing the condition. For worst-case analysis:

\[
T_{\mathrm{worst}}(n)
=O(\max(T_A(n),T_B(n))).
\]

We do not add \(T_A+T_B\) because the two branches do not run together in one execution. For average-case analysis, we need the probability of selecting each branch:

\[
T_{\mathrm{avg}}(n)
=p(n)T_A(n)+(1-p(n))T_B(n)+O(1).
\]

If one branch contains two sequential loops, the cost inside that branch is still the sum of the two loops' costs. One must distinguish a conditional selection structure from a sequential execution structure.

## 13. Procedure for analyzing a program with multiple loops

When reading source code or pseudocode, proceed step by step:

1. Divide the program into sequential execution segments, conditional branches, and nested blocks.
2. For each loop, determine its bounds, maximum iteration count, and early stopping conditions.
3. Determine the loop body cost; if there are function calls, use the cost of those functions.
4. If the cost per iteration varies, write the sum \(\sum_i c_i\) instead of assuming a fixed cost.
5. For nested loops, count the inner loop iterations for each outer iteration.
6. For sequential segments, add the cost functions.
7. If the number of segments depends on \(n\), keep the segment count parameter in the sum.
8. Simplify sums using appropriate summation formulas or asymptotic relations.
9. Clearly state whether best-case, worst-case, average-case, or expected analysis is being considered if the iteration count depends on data or randomness.
10. Analyze peak memory and I/O separately if they are important resources.

## 14. Comprehensive example

Consider the program:

~~~text
for i = 0 to n - 1:
    read(A[i])

for i = 0 to n - 1:
    for j = 0 to i:
        compare(A[i], A[j])

for i = 0 to n - 1:
    write(A[i])
~~~

Suppose each read, comparison, or write has constant cost in the model being used.

**Phase 1:** reads an array of \(n\) elements, so the cost is \(\Theta(n)\).

**Phase 2:** the outer loop runs \(n\) iterations; for index \(i\), the inner loop runs \(i+1\) iterations. The total number of comparisons is:

\[
\sum_{i=0}^{n-1}(i+1)
=1+2+\cdots+n
=\frac{n(n+1)}2
=\Theta(n^2).
\]

**Phase 3:** writes \(n\) elements, so the cost is \(\Theta(n)\).

The three phases are sequential, so:

\[
T(n)=\Theta(n)+\Theta(n^2)+\Theta(n)
=\Theta(n^2).
\]

The result is not \(\Theta(n^3)\). Only the middle phase has two nested loops; the read and write phases run once outside that block.

If the data resides on disk, the number of block reads and writes must also be counted. If compare compares strings of maximum length \(L\), the middle phase's cost can reach \(O(n^2L)\) in the worst case. The constant-operation model is only appropriate when each key has constant comparison cost.

## 15. Common errors

- **Multiplying the iteration counts of two sequential loops.** Multiply only when one loop runs inside another; sequential segments have additive costs.
- **Treating every loop body as constant cost.** Function calls, string comparisons, or data structure operations may depend on size.
- **Counting only the outer loop.** The inner loop may run a different number of iterations depending on the outer index; a summation is needed.
- **Ignoring check and update costs.** These costs usually do not change the order, yet must be counted when deriving exact formulas.
- **Applying the largest-term rule when the number of segments grows with \(n\).** The number of segments is no longer constant; a summation must be computed.
- **Adding the costs of both if-else branches.** A single run executes only one branch; worst-case analysis takes the more expensive branch.
- **Confusing time with peak memory.** Sequential times add, whereas memory depends on whether regions exist simultaneously.
- **Ignoring I/O.** Two file scans can take significant time even if the number of CPU operations is only linear.
- **Failing to state the case type.** Loops with early stopping or data dependence can have different best-case, worst-case, and average-case costs.

## 16. Self-check

**Question 1.** Two sequential loops each run \(n\) times with constant-cost bodies. What is the order of the total time?

**Answer:** \(\Theta(n)+\Theta(n)=\Theta(n)\), not \(\Theta(n^2)\).

**Question 2.** Two nested loops each run \(n\) times with a constant-cost inner body. What is the order of the total time?

**Answer:** \(\Theta(n^2)\), because the inner body runs \(n\) times for each of the \(n\) outer iterations.

**Question 3.** A loop has \(n\) iterations, and the \(i\)-th iteration costs \(\Theta(i)\). What is the total cost?

**Answer:** \(\Theta(\sum_{i=1}^{n}i)=\Theta(n^2)\).

**Question 4.** One segment costs \(\Theta(n)\), and the next segment costs \(\Theta(n^2)\). What is the total sequential time?

**Answer:** \(\Theta(n+n^2)=\Theta(n^2)\).

**Question 5.** If two if-else branches cost \(T_A(n)\) and \(T_B(n)\) respectively, how is the worst-case time calculated?

**Answer:** \(O(\max(T_A(n),T_B(n)))\), plus the cost of checking the condition. The two branches do not run together in a single execution.

**Question 6.** Why is the peak memory of two sequential segments not necessarily the sum of both segments' memory?

**Answer:** If the previous segment's memory is freed before the next segment allocates, they do not exist simultaneously; peak memory can be the larger of the two usages.

---

When analyzing multiple loops, read the control relationships properly before calculating. Sequential segments form a sum of costs; nested loops produce a sum of iterations over each outer iteration; conditional branches execute only one path in each run. Only after determining the cost of each part should you simplify using asymptotic notation. This approach avoids confusing addition and multiplication, and builds the foundation for analyzing memory, I/O, and multi-phase programs.
