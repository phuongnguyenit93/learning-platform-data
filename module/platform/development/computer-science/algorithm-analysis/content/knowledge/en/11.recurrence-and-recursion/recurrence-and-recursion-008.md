# Handling odd n, floor functions, and ceiling functions

When dividing a problem of \(n\) elements into subproblems, size \(n\) is not always divisible by the number of branches. If \(n\) is odd, the two parts typically differ in size by one unit. In source code, this difference is expressed using integer division, the floor function \(\lfloor x\rfloor\), and the ceiling function \(\lceil x\rceil\).

Rounding may appear minor, yet it affects how recurrence relations are written, how base cases are determined, how we prove the algorithm omits no data, and how recursion depth is computed. In a sound analysis, we must describe each subproblem's size accurately first, and only then simplify to asymptotic order. One should not ignore leftover elements or assume by default that all branches have equal size if the actual algorithm splits unevenly.

This lesson belongs to the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, where learners analyze correctness, time, and space using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. The learning scope also combines lower bounds, computational hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale. This lesson focuses on how to express and solve recurrences with floor and ceiling functions when the input size is an integer.

## 1. Floor and ceiling functions

For a real number \(x\):

- \(\lfloor x\rfloor\) is the greatest integer not exceeding \(x\).
- \(\lceil x\rceil\) is the smallest integer not less than \(x\).

Examples:

\[
\lfloor 4.2\rfloor=4,\qquad
\lceil 4.2\rceil=5.
\]

If \(x\) is an integer then:

\[
\lfloor x\rfloor=\lceil x\rceil=x.
\]

For a non-negative integer input size \(n\):

\[
\left\lfloor\frac n2\right\rfloor
\]

is the size of the smaller half, while:

\[
\left\lceil\frac n2\right\rceil
\]

is the size of the larger half when dividing \(n\) elements into two parts differing in size by at most one.

### 1.1. Formulas by parity

If \(n=2k\) is even:

\[
\left\lfloor\frac n2\right\rfloor
=
\left\lceil\frac n2\right\rceil
=k.
\]

If \(n=2k+1\) is odd:

\[
\left\lfloor\frac n2\right\rfloor=k,
\qquad
\left\lceil\frac n2\right\rceil=k+1.
\]

Therefore, for every non-negative integer \(n\):

\[
\left\lfloor\frac n2\right\rfloor+
\left\lceil\frac n2\right\rceil=n
\]

and:

\[
0\le
\left\lceil\frac n2\right\rceil-
\left\lfloor\frac n2\right\rfloor
\le1.
\]

These two identities are the foundation when splitting an array into two disjoint segments without omitting any element.

### 1.2. Example with an odd size

Let \(n=9\):

\[
\left\lfloor\frac92\right\rfloor=4,
\qquad
\left\lceil\frac92\right\rceil=5.
\]

The two subproblems have 4 and 5 elements. Total size remains 9, and the two parts differ by only one element.

If split into two parts both having 4 elements, only 8 elements are processed. The ninth element must be handled separately or placed into one of the two parts. Otherwise, the algorithm may drop data.

## 2. Splitting an array into two subproblems

Suppose an array has \(n\) elements, using a half-open interval \([l,r)\), where:

\[
n=r-l.
\]

Choose the midpoint:

\[
m=l+\left\lfloor\frac{r-l}{2}\right\rfloor.
\]

Split the array into two segments:

- Left half: \([l,m)\), containing \(m-l=\lfloor n/2\rfloor\) elements.
- Right half: \([m,r)\), containing \(r-m=\lceil n/2\rceil\) elements.

The two segments are disjoint and together equal the original segment:

\[
[l,m)\cup[m,r)=[l,r).
\]

In particular, if \(n\) is odd then the right half has one more element than the left half.

### 2.1. Pseudocode for splitting a segment

~~~text
DIVIDE(A, left, right):
    n = right - left

    if n <= 1:
        solve directly
        return

    mid = left + floor(n / 2)

    DIVIDE(A, left, mid)
    DIVIDE(A, mid, right)

    COMBINE(A, left, mid, right)
~~~

Writing with half-open intervals handles empty arrays, single-element arrays, and odd-sized arrays consistently.

For example, for the segment \([0,9)\):

\[
m=0+\lfloor9/2\rfloor=4.
\]

The two calls process \([0,4)\) and \([4,9)\), having 4 and 5 elements respectively.

### 2.2. Proving no elements are lost or duplicated

Before splitting, the current segment contains every element with index from \(l\) to \(r-1\).

After splitting:

- The left half contains indices \(l,\ldots,m-1\).
- The right half contains indices \(m,\ldots,r-1\).

Every index in the original segment belongs to exactly one of the two intervals. Since the two intervals are disjoint and their union is the entire original segment, each element goes into exactly one subproblem.

This is part of the correctness proof, not just an implementation detail. If the recurrence sizes do not match the actual partitioning, time analysis may be describing a different algorithm from the source code.

## 3. Why do subproblem sizes have floor and ceil?

When size \(n\) is odd, a set of \(n\) elements cannot be split into two disjoint sets of equal size. At least one branch must take an extra element.

With a balanced split, the sizes of the two branches are:

\[
n_1=\left\lfloor\frac n2\right\rfloor,
\qquad
n_2=\left\lceil\frac n2\right\rceil.
\]

A general recurrence relation can be:

\[
T(n)=
T\left(\left\lfloor\frac n2\right\rfloor\right)
+
T\left(\left\lceil\frac n2\right\rceil\right)
+g(n),
\]

where \(g(n)\) is the cost of splitting, combining, or processing at the current node.

This formula fits when the algorithm genuinely creates two subproblems whose sizes sum to \(n\), and then incurs additional cost \(g(n)\).

Not every algorithm has two branches. If it only continues on the larger half, the recurrence can be:

\[
T(n)=T\left(\left\lceil\frac n2\right\rceil\right)+g(n).
\]

If it picks the smaller branch, it can be:

\[
T(n)=T\left(\left\lfloor\frac n2\right\rfloor\right)+g(n).
\]

Derive the recurrence from the actual recursive calls rather than choosing floor or ceil out of habit.

## 4. Example: Merge Sort with odd n

Merge Sort divides the array into two halves, sorts each half, and merges the two sorted results.

For an array of \(n\) elements, the sizes of the two halves are:

\[
\left\lfloor\frac n2\right\rfloor
\quad\text{and}\quad
\left\lceil\frac n2\right\rceil.
\]

The merge step takes linear time in the total number of elements. Therefore:

\[
T(n)=
T\left(\left\lfloor\frac n2\right\rfloor\right)
+
T\left(\left\lceil\frac n2\right\rceil\right)
+\Theta(n),
\]

with \(T(0),T(1)=\Theta(1)\) depending on implementation convention.

### 4.1. Example n = 9

The first split creates two subarrays of sizes 4 and 5:

\[
T(9)=T(4)+T(5)+\Theta(9).
\]

Continuing:

- A 4-element array splits into 2 and 2.
- A 5-element array splits into 2 and 3.
- A 3-element array splits into 1 and 2.

Branches may stop at depths differing by one level, yet all branches shrink in size and eventually reach base cases.

### 4.2. Recursion tree depth

At each balanced split, the largest subproblem size is:

\[
\left\lceil\frac n2\right\rceil.
\]

After \(h\) levels, the largest size does not exceed:

\[
\left\lceil\frac{n}{2^h}\right\rceil.
\]

Choosing \(h\) approximately \(\log_2 n\), the largest size drops to 1. Thus, recursion tree depth is:

\[
\Theta(\log n).
\]

Using ceil lets the largest branch keep one extra element when \(n\) is odd, without changing the order of depth.

### 4.3. Cost per level

At a given level of the tree, subproblems are disjoint segments whose total size does not exceed \(n\). Since merge cost at a node of size \(s\) is \(\Theta(s)\), total merge cost at one level does not exceed \(O(n)\).

In levels before segments reach size 1, total size of segments being merged is \(n\), so cost per level is \(\Theta(n)\). There are \(\Theta(\log n)\) such levels.

Hence:

\[
T(n)=\Theta(n\log n).
\]

The fact that some branches are smaller by one unit does not change the asymptotic result.

## 5. Example: binary search and the largest branch

Binary search checks the middle element and then continues in at most half of the remainder.

If the search segment has \(n\) elements and the middle element is chosen, after removing the middle element, the two remaining segments have sizes:

\[
\left\lfloor\frac{n-1}{2}\right\rfloor
\quad\text{and}\quad
\left\lceil\frac{n-1}{2}\right\rceil.
\]

The algorithm continues on only one segment, so the subproblem size in the worst case is:

\[
\left\lceil\frac{n-1}{2}\right\rceil
=\left\lfloor\frac n2\right\rfloor.
\]

Thus, the worst-case recurrence can be written:

\[
T(n)=T\left(\left\lfloor\frac n2\right\rfloor\right)+\Theta(1),
\]

with base cases \(T(0),T(1)=\Theta(1)\).

Each step reduces size by at least roughly half. After \(O(\log n)\) steps, the search segment is empty or has one element left. Since each step has constant cost:

\[
T(n)=\Theta(\log n).
\]

Note that the recurrence uses the largest branch size because we are considering the worst case. If analyzing average step count under a key-position distribution, a different model is needed.

## 6. Solving recurrences with floor and ceil via bounding

Many recurrences can be solved by comparing subproblem sizes with half of \(n\), then using induction or a recursion tree.

For non-negative integer \(n\):

\[
\frac n2-\frac12
<
\left\lfloor\frac n2\right\rfloor
\le
\frac n2
\]

and:

\[
\frac n2
\le
\left\lceil\frac n2\right\rceil
<
\frac n2+\frac12.
\]

Thus both floor and ceil approximate \(n/2\) within an error of at most one half.

In many asymptotic analyses, this constant difference does not alter the order of growth. However, this must be proved for the specific recurrence, especially when there are multiple branches or size-sensitive cost functions.

### 6.1. Upper and lower bounds for a single-branch recurrence

Consider:

\[
T(n)=T(\lceil n/2\rceil)+\Theta(1),
\qquad T(1)=\Theta(1).
\]

Since:

\[
\lceil n/2\rceil\le(n+1)/2,
\]

size shrinks by nearly half. After \(O(\log n)\) steps, the recurrence reaches the base case. Each step costs \(\Theta(1)\), so \(T(n)=O(\log n)\).

On the other hand, for \(n\ge2\), size after each step cannot shrink faster than by a factor of roughly 2. It takes \(\Omega(\log n)\) divisions to go from \(n\) down to a constant. Each step has positive constant cost, so \(T(n)=\Omega(\log n)\).

Combining both sides:

\[
T(n)=\Theta(\log n).
\]

A similar argument applies to the recurrence using \(\lfloor n/2\rfloor\), provided base cases and the domain of \(n\) are specified appropriately.

### 6.2. Bounding a two-branch recurrence

Consider:

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)+\Theta(n).
\]

At each level, the total size of subsegments being processed does not exceed \(n\). Hence cumulative cost at a level is \(O(n)\). Tree depth is \(O(\log n)\), so:

\[
T(n)=O(n\log n).
\]

For a lower bound, with balanced splitting and linear combining cost on nodes of size at least 2, there are \(\Theta(\log n)\) levels where total node size at that level is \(\Theta(n)\). Each level costs \(\Theta(n)\), implying:

\[
T(n)=\Omega(n\log n).
\]

Thus:

\[
T(n)=\Theta(n\log n).
\]

This is the recursion-tree explanation. If cost \(g(n)\) is non-linear, recalculate the total cost at each level.

## 7. Do not arbitrarily replace two branches with twice floor

A common mistake is writing:

\[
T(n)=2T(\lfloor n/2\rfloor)+g(n)
\]

for all \(n\), even though the algorithm splits all \(n\) elements into two disjoint segments.

If \(n=2k+1\), the two branches have sizes \(k\) and \(k+1\), not \(k\) and \(k\). Writing twice floor describes \(2k=n-1\) elements in total, dropping one element unless there is a separate handling step.

Three situations must be distinguished:

1. **Exact partition:** use floor and ceil so that the sizes of the two branches sum to \(n\).
2. **Remainder handled separately:** the two branches can both use floor, but the cost of handling the leftover element must appear in \(g(n)\) or another call.
3. **Overlapping subproblems or copied elements:** total subproblem size can exceed \(n\); the recurrence must reflect that repeated work.

Use \(2T(\lfloor n/2\rfloor)\) only if the source code and specification actually create two such subproblems, or when using a proved upper bound.

## 8. When can floor and ceil not be ignored?

In some recurrences, a difference of one unit can affect correctness, base cases, or exact values, even if it does not affect asymptotic order.

### 8.1. Sizes equal to 0 or 1

For \(n=0\), both floor and ceil of \(n/2\) equal 0. If the recurrence calls itself with size 0 without a base case, the algorithm may fail to terminate.

For \(n=1\):

\[
\lfloor1/2\rfloor=0,\qquad
\lceil1/2\rceil=1.
\]

A recurrence using ceil can call the problem with the same size 1 again. Therefore, the stopping condition usually must be \(n\le1\), or there must be another splitting scheme guaranteeing strict size reduction.

### 8.2. Recurrences with only one branch reducing

Consider:

\[
T(n)=T(\lceil n/2\rceil)+1.
\]

Size shrinks geometrically so there are \(\Theta(\log n)\) levels.

Yet if the recurrence is:

\[
T(n)=T(\lfloor n/2\rfloor)+n,
\]

then cost per level decreases with the current size:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n).
\]

One cannot conclude solely from the number of levels; one must sum costs at each level.

### 8.3. Cost functions with thresholds or discontinuities

If \(g(n)\) changes sharply at specific sizes, replacing floor/ceil with \(n/2\) can distort detailed analysis. For instance, an algorithm whose cost differs when size is a power of 2, or that needs to allocate blocks with capacities rounded up.

In such cases, keep floor/ceil in the recurrence until a valid bounding step is established.

## 9. Handling multiple branches and uneven partitions

Not every algorithm splits into two halves. One may divide a problem into \(a\) parts differing in size by at most one unit.

Set:

\[
q=\left\lfloor\frac na\right\rfloor,
\qquad
r=n\bmod a.
\]

Then:

- There are \(r\) parts of size \(q+1\).
- There are \(a-r\) parts of size \(q\).

Total size:

\[
r(q+1)+(a-r)q=aq+r=n.
\]

This distributes the remainder evenly across branches.

For example, dividing 11 elements into 3 groups:

\[
q=\lfloor11/3\rfloor=3,\qquad r=2.
\]

There are two groups of 4 elements and one group of 3 elements. Total remains 11.

A recurrence can be written:

\[
T(n)=
rT(q+1)+(a-r)T(q)+g(n),
\]

if the branches are of the same kind and their costs can be summed that way. If branch count or sizes depend on data, a fuller description is required.

## 10. Safely implementing floor/ceil in source code

For integer \(n\ge0\), integer division in many programming languages rounds down:

\[
n//2=\lfloor n/2\rfloor.
\]

To compute ceil of \(n/2\), a common expression is:

\[
(n+1)//2.
\]

However, if \(n\) is near the maximum value of the integer type, adding \(n+1\) can overflow. For non-negative integers with floor-rounding integer division, one can use:

\[
n//2+n\bmod2.
\]

Pseudocode:

~~~text
floor_half = n / 2
ceil_half = n / 2 + n % 2
~~~

This formulation assumes division on non-negative integers returns the integer quotient and modulo returns 0 or 1.

### 10.1. Computing midpoint without overflow

For an index segment \([left,right)\), do not always compute:

~~~text
mid = (left + right) / 2
~~~

if **left + right** can exceed the representable range of the integer type.

A safer way is:

~~~text
mid = left + (right - left) / 2
~~~

Since \(right\ge left\), the difference **right-left** is non-negative and usually less than or equal to the size of the valid index region.

### 10.2. Division semantics for negative numbers

The mathematical floor function and a programming language's integer division can differ for negative numbers. Some languages truncate the fractional part toward 0 instead of rounding down toward negative infinity.

Example:

\[
\lfloor-3/2\rfloor=-2,
\]

but integer division truncating toward 0 may return \(-1\).

In problem size analysis, \(n\) is usually non-negative so this difference does not arise. Yet if formulas use signed numbers or negative coordinates, verify the exact semantics of the language.

## 11. Proving the recurrence by induction

Consider the recurrence:

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)+cn,
\]

with \(T(1)=d\), \(c,d>0\), and \(n=0\) handled separately if the input domain permits it. We will prove \(T(n)=O(n\log n)\) by strong induction.

Set:

\[
a=\lfloor n/2\rfloor,\qquad
b=\lceil n/2\rceil.
\]

For \(n\ge3\), both \(a,b\) lie in the range from 1 to \(n-1\), and \(a+b=n\). Since neither exceeds \(\lceil n/2\rceil\), we have:

\[
\begin{aligned}
a\log_2 a+b\log_2 b
&\le n\log_2((n+1)/2)\\
&=n\log_2 n-n+n\log_2(1+1/n)\\
&\le n\log_2 n-n+\frac{1}{\ln 2}.
\end{aligned}
\]

The last inequality uses \(\ln(1+x)\le x\) for \(x\ge0\).

Choose constants \(A,B>0\) such that \(A\ge2c\), and \(B\) is large enough for the desired bound to hold at base cases \(n=1,2\). Assume by strong induction that for all \(1\le k<n\):

\[
T(k)\le A k\log_2 k+B k.
\]

Then:

\[
\begin{aligned}
T(n)
&=T(a)+T(b)+cn\\
&\le A(a\log_2 a+b\log_2 b)+Bn+cn\\
&\le A n\log_2 n+Bn-(A-c)n+\frac{A}{\ln 2}.
\end{aligned}
\]

Since \(A\ge2c\), we have \(A-c\ge A/2\). For \(n\ge3\), \((A-c)n\ge3A/2>A/\ln2\), so the last term does not exceed the bound \(A n\log_2 n+Bn\). The inductive step is proved. Combining with base cases yields:

\[
T(n)=O(n\log n).
\]

The lower bound \(\Omega(n\log n)\) can be obtained from the recursion tree in Section 6.2 when combining cost is linear at all non-leaf nodes. Therefore, in that model \(T(n)=\Theta(n\log n)\). This proof shows it is necessary to exploit both the relation \(a+b=n\) and the at-most-one-element difference between the two branches; merely replacing each branch by \(n/2\) without argument misses controlling the linear term.

## 12. Summary table of common recurrences

Assume \(T(0)\) and \(T(1)\) are defined so the algorithm stops; the results below apply for sufficiently large \(n\).

| Recurrence | Interpretation | Typical order |
|---|---|---|
| \(T(n)=T(\lfloor n/2\rfloor)+\Theta(1)\) | One branch shrinking by nearly half | \(\Theta(\log n)\) |
| \(T(n)=T(\lceil n/2\rceil)+\Theta(1)\) | One largest branch shrinking by nearly half | \(\Theta(\log n)\), with proper stopping base |
| \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(1)\) | Two partitioned parts, constant work per node | \(\Theta(n)\) |
| \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n)\) | Two partitioned parts, linear combine | \(\Theta(n\log n)\) |
| \(T(n)=T(\lfloor n/2\rfloor)+\Theta(n)\) | One branch, linear work per level | \(\Theta(n)\) |
| \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n^2)\) | Two parts, quadratic work per node | \(\Theta(n^2)\) |

This table does not replace specifying base cases and how the algorithm forms subproblems. If a branch fails to decrease size, a remainder element is handled separately, or subproblems overlap, re-analyze from the source code.

## 13. Common mistakes

- **Splitting odd \(n\) into twice floor.** Without handling the remainder, one element may be omitted.
- **Using twice ceil for a disjoint partition.** Total size can exceed \(n\), leading to duplicated data or misdescribing the algorithm.
- **Not specifying whether index segments are closed or half-open.** This easily causes off-by-one errors at boundaries.
- **Omitting base cases.** With ceil, \(n=1\) may fail to shrink if not stopped in time.
- **Applying the Master theorem mechanically.** The standard form \(aT(n/b)+f(n)\) cannot directly replace every multi-branch recurrence with differing sizes without proving conditions.
- **Examining only depth while forgetting cost per level.** A tree with \(O(\log n)\) levels is not enough to conclude total time is \(O(\log n)\).
- **Confusing upper bounds with tight bounds.** Proving \(O(n\log n)\) does not automatically give \(\Theta(n\log n)\).
- **Using additions that can overflow.** The formula \((n+1)/2\) can overflow at integer-type limits.
- **Confusing integer division with floor on negative numbers.** Semantics depend on the language.
- **Not accounting for remainders in multi-branch algorithms.** When splitting \(n\) elements into \(a\) groups, all \(r=n\bmod a\) remainder elements must be distributed.

## 14. Procedure for analyzing recurrences with floor and ceil

When encountering a recursive algorithm that divides a problem on integer sizes, follow these steps:

1. **Identify parameter \(n\).** State clearly whether it is element count, character count, bit count, or another quantity.
2. **Record base cases.** Explicitly specify \(n=0\), \(n=1\), or other small sizes.
3. **Describe the partitioning scheme.** Use index intervals or element sets to determine each branch's size.
4. **Check total size.** For disjoint partitions, branch sizes must sum to \(n\).
5. **Write the exact recurrence.** Retain floor/ceil and add non-recursive cost.
6. **Check progress.** Every recursive call must decrease in an appropriate measure to eventually reach a base case.
7. **Bound branch sizes.** Use floor/ceil inequalities to determine depth and total work.
8. **Sum costs by level.** Do not just count levels; compute total node work at each level.
9. **Prove required bounds.** Use induction or recursion trees for upper and lower bounds if concluding \(\Theta\).
10. **Cross-check with source code.** Ensure remainders, boundary indices, and integer division are handled properly.

## 15. Self-check exercises

1. Compute \(\lfloor n/2\rfloor\) and \(\lceil n/2\rceil\) when \(n=13\). What is the sum of the two sizes?
2. Why, when splitting an array of 9 elements into two balanced disjoint segments, must the sizes be 4 and 5?
3. For the half-open segment \([l,r)\), if \(n=r-l\), what sizes do the two segments created by midpoint \(m=l+\lfloor n/2\rfloor\) have?
4. Write the recurrence of Merge Sort when \(n\) may be odd.
5. Why does the recurrence of binary search have only one recursive call?
6. Explain why \(T(n)=T(\lceil n/2\rceil)+\Theta(1)\) has order \(\Theta(\log n)\) given an appropriate base case.
7. An algorithm splits \(n\) elements into 3 nearly equal groups. If \(n=14\), what are the sizes of the groups?
8. Why can one not always replace \(T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)\) by \(2T(n/2)\) in an exact proof?
9. If a recursion tree has \(\Theta(\log n)\) levels and each level costs \(\Theta(n)\), what is total time?
10. Why can \((n+1)/2\) be unsafe for very large integers?

**Suggested answers**

1. \(\lfloor13/2\rfloor=6\), \(\lceil13/2\rceil=7\); the sum equals 13.
2. Because the two segments must be disjoint, cover all 9 elements, and differ in size by at most one.
3. The left half has \(\lfloor n/2\rfloor\) elements; the right half has \(\lceil n/2\rceil\) elements.
4. \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n)\), with base cases \(T(0),T(1)=\Theta(1)\).
5. After checking the middle element, at most one of the two halves can still contain the key; the algorithm continues only on that half.
6. Each step shrinks size by nearly half, so \(\Theta(\log n)\) steps are needed to reach the base case; each step costs a constant.
7. \(q=\lfloor14/3\rfloor=4\), \(r=14\bmod3=2\); two groups have 5 elements and one group has 4 elements.
8. Because the two branches can differ in size by one unit; replacing with \(n/2\) is only an approximation that must be proved not to change order in the recurrence under study.
9. \(\Theta(n\log n)\), because there are \(\Theta(\log n)\) levels and each level has total cost \(\Theta(n)\).
10. Because the addition \(n+1\) can exceed the maximum value of the integer type before division is performed.

## 16. Takeaways

When \(n\) is odd, a balanced split into two disjoint parts requires one branch to have \(\lfloor n/2\rfloor\) elements and the other to have \(\lceil n/2\rceil\) elements. The two sizes sum to \(n\) and differ by at most one. Floor and ceiling functions accurately describe rounding on the integer domain, helping write recurrences true to how the algorithm actually partitions data.

In asymptotic analysis, a one-unit difference usually does not alter the order of growth, yet it must not be ignored when proving correctness, determining base cases, or checking that the algorithm makes progress. Keep floor/ceil in the initial recurrence, determine each branch's size and cost per level, and only then simplify via bounding or recursion trees.
