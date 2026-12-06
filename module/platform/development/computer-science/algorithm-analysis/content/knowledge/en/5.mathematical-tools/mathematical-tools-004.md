# Arithmetic series and geometric series

When analyzing an algorithm, we often have to sum the cost of many loop iterations or many recursive calls. If the number of executions grows uniformly, the total cost usually forms an **arithmetic series**. If the number of executions grows or shrinks by a fixed ratio, the total cost usually forms a **geometric series**. Recognizing these two forms of sums helps us turn a piece of code or a recursion tree into a cost function and determine its asymptotic growth rate.

This lesson belongs to the **Mathematical Tools** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. Within this scope, arithmetic and geometric series are fundamental tools for counting operations, summing level-by-level costs, and explaining why an algorithm runs in linear, logarithmic, \(n\log n\), or exponential time.

## Learning Objectives

After this lesson, you can:

- Identify a sequence of terms forming an arithmetic progression or a geometric progression.
- Write finite sum formulas and correctly identify the first term, common difference, common ratio, and number of terms.
- Use arithmetic series to analyze loops with linearly growing bounds.
- Use geometric series to analyze multiplicative loops, search-space halving, and recursion trees.
- Convert sum formulas into \(O\), \(\Omega\), or \(\Theta\) bounds.
- Avoid common mistakes regarding indices, iteration counts, and termination conditions.

## 1. Summation Notation

Summation notation allows writing the addition of many terms compactly. For example:

\[
\sum_{i=1}^{n} i = 1+2+\cdots+n
\]

In this expression:

- \(\sum\) is the summation symbol.
- \(i\) is the index running over integer values.
- \(1\) is the lower bound of the index.
- \(n\) is the upper bound.
- \(i\) is the term added at each step.

The sum has \(n\) terms if the index runs from 1 to \(n\), inclusive of both endpoints. If the index runs from 0 to \(n-1\), the sum also has \(n\) terms. One should count the number of terms before applying a formula, because being off by one can make the exact result wrong even if it sometimes does not change the asymptotic class.

Some useful rules:

### Splitting a sum

\[
\sum_{i=1}^{n}(a_i+b_i)
=\sum_{i=1}^{n}a_i+\sum_{i=1}^{n}b_i
\]

### Factoring out a constant

\[
\sum_{i=1}^{n}c\,a_i
=c\sum_{i=1}^{n}a_i
\]

### Sum of a constant

\[
\sum_{i=1}^{n}c=cn
\]

The last rule appears very frequently in algorithm analysis: if each iteration performs \(c\) operations and the loop runs \(n\) times, the total number of operations is \(cn=\Theta(n)\).

## 2. Arithmetic Series

A sequence \(a_1,a_2,\ldots,a_n\) is an arithmetic progression if the difference between any two consecutive terms is always a constant \(d\), called the **common difference**:

\[
a_{i+1}-a_i=d
\]

The general form of the \(i\)-th term is:

\[
a_i=a_1+(i-1)d
\]

For example, the sequence \(3,7,11,15,19\) has first term \(a_1=3\) and common difference \(d=4\). The fifth term is:

\[
a_5=3+(5-1)\cdot4=19
\]

### Arithmetic series sum formula

The sum of the first \(n\) terms:

\[
S_n=a_1+a_2+\cdots+a_n
\]

Pairing the first term with the last term, the second term with the second-to-last term, we see each pair sums to \(a_1+a_n\). We can write:

\[
2S_n=n(a_1+a_n)
\]

Therefore:

\[
\boxed{S_n=\frac{n(a_1+a_n)}{2}}
\]

Since \(a_n=a_1+(n-1)d\), an equivalent form is:

\[
\boxed{S_n=\frac{n}{2}\left(2a_1+(n-1)d\right)}
\]

Both formulas apply to positive, zero, and negative common differences. What matters is that the sequence has terms evenly spaced by a fixed common difference.

### Familiar sums

Let \(n\) be a non-negative integer:

\[
1+2+\cdots+n
=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\]

If the index starts from 0:

\[
\sum_{i=0}^{n-1}i
=0+1+\cdots+(n-1)
=\frac{n(n-1)}{2}
\]

Sum of the first odd numbers:

\[
1+3+5+\cdots+(2n-1)
=\sum_{i=1}^{n}(2i-1)
=n^2
\]

Sum of the first even numbers:

\[
2+4+\cdots+2n
=\sum_{i=1}^{n}2i
=n(n+1)
\]

These formulas often appear when the iteration count of an inner loop grows or shrinks uniformly with the outer loop index.

## 3. Using Arithmetic Series to Analyze Loops

### Nested loops with growing bounds

~~~text
for i = 1 to n:
    for j = 1 to i:
        do_constant_work()
~~~

For \(i=1\), the inner loop runs once. For \(i=2\), the inner loop runs twice. Continuing like this, the total number of operation calls is:

\[
T(n)=1+2+\cdots+n
=\frac{n(n+1)}{2}
\]

Expanding:

\[
T(n)=\frac{n^2+n}{2}
\]

The highest-order term is \(n^2\), so:

\[
T(n)\in\Theta(n^2)
\]

This is an important example showing that two nested loops do not necessarily run exactly \(n^2\) times. We need to sum the inner loop's execution count for each value of the outer loop.

### Nested loops with another linear bound

~~~text
for i = 1 to n:
    for j = 1 to 2 * i:
        do_constant_work()
~~~

On the \(i\)-th outer iteration, the inner loop runs \(2i\) times. Total number of executions:

\[
T(n)=\sum_{i=1}^{n}2i
=2\cdot\frac{n(n+1)}{2}
=n(n+1)
\]

Hence \(T(n)=\Theta(n^2)\).

If the inner loop runs from \(i\) to \(n\), the number of runs on the \(i\)-th outer iteration is \(n-i+1\):

\[
T(n)=\sum_{i=1}^{n}(n-i+1)
=n+(n-1)+\cdots+1
=\frac{n(n+1)}{2}
\]

The result is still \(\Theta(n^2)\).

### Generalization

If the \(i\)-th iteration performs \(a+di\) operations, the total cost has the form:

\[
T(n)=\sum_{i=1}^{n}(a+di)
=an+d\frac{n(n+1)}{2}
\]

If \(d>0\) is a constant, the quadratic term dominates and the sum is \(\Theta(n^2)\). If \(d=0\), the sum reduces to \(\Theta(n)\), assuming \(a\) is a positive constant.

## 4. Geometric Series

A sequence \(a_1,a_2,\ldots,a_n\) is a geometric progression if the ratio between any two consecutive terms is always a constant \(r\), called the **common ratio**:

\[
\frac{a_{i+1}}{a_i}=r
\]

When \(a_1\) is nonzero, the \(i\)-th term is:

\[
a_i=a_1r^{i-1}
\]

For example, the sequence \(2,6,18,54\) has first term \(a_1=2\) and common ratio \(r=3\).

### Finite geometric series sum formula

Let:

\[
S_n=a_1+a_1r+a_1r^2+\cdots+a_1r^{n-1}
\]

Multiply both sides by \(r\):

\[
rS_n=a_1r+a_1r^2+\cdots+a_1r^n
\]

Subtracting \(S_n-rS_n\), the middle terms cancel out:

\[
(1-r)S_n=a_1(1-r^n)
\]

For \(r\ne1\):

\[
\boxed{S_n=a_1\frac{1-r^n}{1-r}}
\]

An equivalent form commonly used when \(r>1\):

\[
S_n=a_1\frac{r^n-1}{r-1}
\]

If \(r=1\), every term equals \(a_1\), so:

\[
\boxed{S_n=na_1}
\]

### Example

Sum of the first five terms of the sequence \(2,6,18,54,162\):

\[
S_5=2\frac{1-3^5}{1-3}
=2\frac{-242}{-2}
=242
\]

Direct check: \(2+6+18+54+162=242\).

## 5. Growth Rate of Geometric Series

In algorithm analysis, we not only need to compute exact sums, but also know what asymptotic order the sum grows at. Suppose \(a_1>0\) and the common ratio \(r>0\) is a constant.

### Case \(r>1\)

The terms grow geometrically. The sum is dominated by the last term:

\[
S_n=a_1\frac{r^n-1}{r-1}
\]

Since \(a_1\) and \(r\) are constants, we have:

\[
S_n\in\Theta(r^n)
\]

For example:

\[
1+2+4+\cdots+2^k=2^{k+1}-1
\]

This sum is in \(\Theta(2^k)\). The last term is larger than the sum of the preceding terms up to a constant factor.

### Case \(r=1\)

All terms are equal:

\[
S_n=na_1\in\Theta(n)
\]

### Case \(0<r<1\)

The terms decrease. For every \(n\):

\[
S_n=a_1\frac{1-r^n}{1-r}
<\frac{a_1}{1-r}
\]

The sum is bounded above by a constant independent of \(n\). Thus, if \(a_1\) and \(r\) are fixed, the sum is \(O(1)\). If the sum has at least a positive first term, it also has a positive constant lower bound, so it is \(\Theta(1)\).

When analyzing an algorithm, these cases help distinguish sums that grow rapidly, grow linearly, or remain bounded.

## 6. Using Geometric Series to Analyze Loops

### Loop multiplying the counter

~~~text
i = 1
while i < n:
    do_constant_work()
    i = 2 * i
~~~

After each iteration, \(i\) is doubled. After \(k\) iterations, \(i=2^k\). The loop stops when:

\[
2^k\geq n
\]

Taking the base-2 logarithm:

\[
k\geq\log_2 n
\]

The number of iterations is \(\lceil\log_2 n\rceil\) with the initialization and condition above when \(n>1\). Hence the running time is:

\[
T(n)\in\Theta(\log n)
\]

Point to note: the iteration count of this loop is logarithmic because the variable's value grows geometrically, not because the loop body has only one statement.

### Loop halving the counter

~~~text
i = n
while i > 1:
    do_constant_work()
    i = floor(i / 2)
~~~

After \(k\) iterations, the value of \(i\) is approximately \(n/2^k\). The loop stops when the value becomes no greater than 1, so the number of iterations is \(\Theta(\log n)\).

### Loop whose execution count grows by powers

~~~text
for i = 1; i <= n; i = i * 2:
    for j = 1; j <= i; j = j + 1:
        do_constant_work()
~~~

The values of \(i\) are \(1,2,4,\ldots,2^k\), where \(2^k\leq n<2^{k+1}\). The total number of executions of the inner loop body is:

\[
T(n)=1+2+4+\cdots+2^k
=2^{k+1}-1
\]

Because \(2^k\leq n<2^{k+1}\), this sum is bounded above by a constant times \(n\), while its last term is greater than \(n/2\). Therefore:

\[
T(n)\in\Theta(n)
\]

This is an example showing that an outer loop may run only \(\Theta(\log n)\) times while the total number of inner-loop operations can be \(\Theta(n)\).

## 7. Sums in Recursion Trees

Arithmetic and geometric series also appear when summing costs across the levels of a recursion tree.

### Tree whose node count doubles at each level

Suppose each node spawns two child nodes and the processing cost at each node is constant. At depth:

- Level 0 has \(1\) node.
- Level 1 has \(2\) nodes.
- Level 2 has \(4\) nodes.
- Level \(i\) has \(2^i\) nodes.

If the tree has \(h+1\) levels, the total number of nodes is:

\[
1+2+4+\cdots+2^h
=2^{h+1}-1
\]

Thus the total cost by node count is \(\Theta(2^h)\). If each node takes \(c\) operations, the total cost is \(c(2^{h+1}-1)\), which is still in \(\Theta(2^h)\).

### Merge sort: linear total cost per level

Merge sort splits the array into two halves, recursively solves the two halves, and merges the results. At each level of the recursion tree, the total size of the subarrays to merge is \(n\), so the cost of one level is \(\Theta(n)\).

Since each step halves the size, the number of levels before reaching single-element subarrays is \(\Theta(\log n)\). Therefore the total cost is:

\[
T(n)=
\underbrace{\Theta(n)+\Theta(n)+\cdots+\Theta(n)}_
{\Theta(\log n)\text{ levels}}
=\Theta(n\log n)
\]

Here we are summing an arithmetic progression of equal terms, i.e., the sum of \(\Theta(\log n)\) values of \(\Theta(n)\). The recursion-tree perspective directly explains the result of the recurrence \(T(n)=2T(n/2)+\Theta(n)\).

### When the cost per level decreases by half

Suppose \(n=2^k\), and some algorithms have level costs respectively:

\[
n+\frac{n}{2}+\frac{n}{4}+\cdots+1
\]

This is a geometric series with common ratio \(1/2\), so:

\[
S=n\frac{1-(1/2)^{k+1}}{1-1/2}<2n
\]

The sum is bounded by \(2n\), and has first term \(n\), so \(S\in\Theta(n)\). If \(n\) is not a power of 2, the number of levels and the last term change due to rounding, but the sum is still bounded above by \(2n\) and below by \(n\), so it remains \(\Theta(n)\). Many algorithms whose cost shrinks by size at each level still have a linear overall total.

## 8. Upper and Lower Bounds When Using Sum Formulas

In asymptotic analysis, an exact formula is sometimes unnecessary. We can bound a sum with simpler expressions.

### Bounding a linearly growing sum

For \(1\leq i\leq n\):

\[
1+2+\cdots+n=\frac{n(n+1)}{2}
\]

Since:

\[
\frac{n^2}{2}\leq\frac{n(n+1)}{2}\leq n^2
\quad\text{for } n\geq1
\]

the sum is \(\Theta(n^2)\).

### Bounding a doubling sum

For \(k\geq0\):

\[
2^k\leq1+2+\cdots+2^k<2^{k+1}
\]

Hence the sum is \(\Theta(2^k)\). We do not need to add each term individually.

### Bounding a geometrically decreasing sum

For \(0<r<1\):

\[
a+ar+ar^2+\cdots+ar^k
<\frac{a}{1-r}
\]

If \(a\) and \(r\) are constants, the sum does not exceed a constant. This is how to prove that a geometrically decreasing cost sequence has a bounded finite sum.

## 9. How to Choose the Right Formula

When encountering a sum, follow these steps:

1. Write out the first few terms to see the pattern.
2. Identify the first term and the number of terms.
3. Compute the difference between two consecutive terms. If the difference is constant, it is an arithmetic progression.
4. If the previous term is nonzero, compute the ratio between two consecutive terms. If the ratio is constant, it is a geometric progression.
5. Identify the common difference \(d\) or common ratio \(r\).
6. Apply the finite sum formula with the exact index bounds.
7. If Big-O or Theta is needed, identify the dominant term when \(n\) is large.
8. Check by substituting a small size to see if the formula matches direct addition.

Not every sum is an arithmetic or geometric series. If both the difference and the ratio vary, another sum formula, a bounding technique, or a comparison with a known sum may be needed. One should not force a sum into a formula just because the first few terms look similar.

## 10. Common Mistakes

- **Miscounting the number of terms:** a sum from 0 to \(n\) has \(n+1\) terms, whereas from 0 to \(n-1\) has \(n\) terms.
- **Confusing common difference with common ratio:** an arithmetic progression has a constant difference; a geometric progression has a constant ratio.
- **Using the geometric formula when \(r=1\):** the formula has denominator \(1-r\), so the case \(r=1\) must be handled separately.
- **Dropping the first term:** the sum formula depends on \(a_1\); not every geometric progression starts with 1.
- **Forgetting the variable's condition:** when converting \(2^k\leq n<2^{k+1}\) to a sum in terms of \(n\), both inequalities must be used to establish bounds.
- **Miscounting levels:** a tree with level 0 through level \(h\) has \(h+1\) levels.
- **Summing per-level costs incorrectly:** merge sort has \(\Theta(n)\) work at each level and \(\Theta(\log n)\) levels; it does not have only \(\Theta(\log n)\) operations.
- **Assuming a logarithmic outer loop makes the whole algorithm logarithmic:** one must sum the inner loop's execution count across each outer iteration.
- **Ignoring costs outside the sum:** sorting, allocation, or input processing can add a term to the total cost function.
- **Using the right formula but concluding the wrong asymptotic class:** after obtaining the sum, one must still simplify and identify the dominant growth order.

## 11. Synthesis Example: Analyzing Two Code Snippets

Consider the following two code snippets.

**Snippet A:**

~~~text
for i = 1 to n:
    for j = 1 to i:
        work()
~~~

Number of operation calls:

\[
T_A(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\in\Theta(n^2)
\]

**Snippet B:**

~~~text
i = 1
while i <= n:
    work()
    i = 2 * i
~~~

The values of \(i\) are \(1,2,4,\ldots,2^k\), with \(2^k\leq n<2^{k+1}\). The number of operation calls is \(k+1=\lfloor\log_2 n\rfloor+1\), so:

\[
T_B(n)\in\Theta(\log n)
\]

Snippet A uses an arithmetic series because the inner iteration count increases by one unit. Snippet B uses a logarithmic argument because the control variable is doubled. Both examples show that writing the sum or determining the exponent of the control variable is an essential step before concluding the complexity.

## Conclusion

An arithmetic series describes the sum of terms that increase or decrease uniformly; the basic formula is \(S_n=n(a_1+a_n)/2\). A geometric series describes terms that change by a fixed ratio; for \(r\ne1\), the formula is \(S_n=a_1(1-r^n)/(1-r)\), while \(r=1\) gives the sum \(na_1\).

In algorithm analysis, arithmetic series often appear in loops with linear bounds and produce quadratic sums. Geometric series appear in loops that multiply or divide the control variable, recursion trees, and costs that shrink by level. By correctly identifying the terms, indices, and common difference or common ratio, we can compute sums, establish bounds, and systematically translate results into asymptotic notation.
